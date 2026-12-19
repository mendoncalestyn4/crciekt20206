"""Player ratings and team Elo, kept separately for every section.

Player rating
    Each innings gets points: batting = runs, adjusted for scoring speed in
    limited-overs cricket (runs x strike rate / the section's strike rate);
    bowling = wickets x the section's runs-per-wicket plus runs saved against
    the section's economy.  A rating is a weighted average of a player's
    innings with the most recent counting most (each older innings counts
    DECAY times the one after it), scaled so that 500 is the average of the
    better half of the section's regulars and 1000 is twice that.

Team Elo
    Every team starts at 1500.  After each match the winner takes points from
    the loser: more for beating a stronger side, fewer for beating a weaker
    one.  A draw or tie moves the two ratings towards each other.  Points
    are only swapped, never created, so the average stays 1500.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import Scope, player_tables

DECAY = 0.9
MIN_INNINGS = 5
ELO_START, ELO_K, ELO_K_KNOCKOUT = 1500.0, 20.0, 32.0


def _weighted(values: np.ndarray) -> float:
    w = DECAY ** np.arange(len(values) - 1, -1, -1)  # newest innings weight 1
    return float((values * w).sum() / w.sum())


def _scale(raw: pd.Series) -> float:
    """What a rating of 500 stands for: the average of the better half of the
    qualified players (the specialists), so tail-enders' batting doesn't set the bar."""
    raw = raw.dropna()
    if raw.empty:
        return np.nan
    return float(raw[raw >= raw.median()].mean())


def innings_points(career, section: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Points for every batting innings and every bowling spell in a section."""
    ids = Scope(sections=[section]).match_ids(career.matches)
    _, _, _, base = player_tables(career, Scope(sections=[section]))
    dates = career.matches.set_index("match_id").date
    bat = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat].copy()
    if base.kind == "multi" or not np.isfinite(base.strike_rate) or base.strike_rate == 0:
        bat["points"] = bat.runs.astype(float)
    else:
        sr = np.where(bat.balls > 0, bat.runs / bat.balls.replace(0, np.nan) * 100, base.strike_rate)
        bat["points"] = bat.runs * np.clip(sr / base.strike_rate, 0.5, 2.0)
    bowl = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)].copy()
    wicket = base.bowl_average if np.isfinite(base.bowl_average) else 25.0
    econ = base.economy if np.isfinite(base.economy) else 6.0
    bowl["points"] = bowl.wickets * wicket + (bowl.balls * econ / 6 - bowl.runs)
    for d in (bat, bowl):
        d["date"] = d.match_id.map(dates)
    return bat.sort_values(["date", "innings_no"]), bowl.sort_values(["date", "innings_no"])


def player_ratings(career, section: str, min_innings: int = MIN_INNINGS) -> pd.DataFrame:
    """Current batting, bowling and all-round rating for every player with
    `min_innings` or more innings (batting or bowling) in the section."""
    bat, bowl = innings_points(career, section)
    rows: dict[str, dict] = {}
    for kind, d in (("batting", bat), ("bowling", bowl)):
        for p, g in d.groupby("player"):
            if len(g) >= min_innings:
                r = rows.setdefault(p, {"player": p, "team": g.team.iloc[-1]})
                r[f"{kind}_raw"] = _weighted(g.points.to_numpy(float))
                r[f"{kind}_innings"] = len(g)
                r["team"] = g.team.iloc[-1]
    t = pd.DataFrame(list(rows.values()))
    cols = ["player", "team", "batting", "bowling", "all_round", "batting_innings", "bowling_innings"]
    if t.empty:
        return pd.DataFrame(columns=cols)
    for kind in ("batting", "bowling"):
        if f"{kind}_raw" not in t:
            t[f"{kind}_raw"], t[f"{kind}_innings"] = np.nan, 0
        mean = _scale(t[f"{kind}_raw"])
        t[kind] = (t[f"{kind}_raw"] / mean * 500).clip(lower=0).round() if mean and mean > 0 else np.nan
    t["all_round"] = (t.batting * t.bowling / 1000).round()
    t[["batting_innings", "bowling_innings"]] = t[["batting_innings", "bowling_innings"]].fillna(0).astype(int)
    return t[cols]


def rating_history(career, section: str, players: list[str], kind: str = "batting") -> pd.DataFrame:
    """A player's rating after each innings (unscaled points average, then scaled
    by the section's current mean so it lines up with the table)."""
    bat, bowl = innings_points(career, section)
    d = bat if kind == "batting" else bowl
    # the same scale as the table: rating = raw / (mean raw of the qualified players) * 500
    pts = d.groupby("player").points.apply(lambda s: _weighted(s.to_numpy(float)) if len(s) >= MIN_INNINGS else np.nan)
    raw_mean = _scale(pts) if pts.notna().any() else None
    rows = []
    for p in players:
        g = d[d.player == p]
        for i in range(1, len(g) + 1):
            v = _weighted(g.points.to_numpy(float)[:i])
            rows.append(dict(player=p, innings=i, date=g.date.iloc[i - 1],
                             rating=max(0.0, v / raw_mean * 500) if raw_mean else np.nan))
    return pd.DataFrame(rows, columns=["player", "innings", "date", "rating"])


def team_elo(career, section: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(current table, history).  History has one row per team per match. Worked out once per career (kept until its
    matches change); each caller gets its own copy, so changing one never changes the next."""
    from .keep import on_career
    table, hist = on_career(career, ("team_elo", section), lambda: _team_elo(career, section))
    return table.copy(), hist.copy()


def _team_elo(career, section: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = career.matches[career.matches.section == section].sort_values(["date", "match_id"])
    rating: dict[str, float] = {}
    peak: dict[str, float] = {}
    played: dict[str, int] = {}
    hist = []
    for r in m.itertuples():
        if r.result_type == "no result":
            continue
        a, b = r.home, r.away
        ra, rb = rating.get(a, ELO_START), rating.get(b, ELO_START)
        ea = 1 / (1 + 10 ** ((rb - ra) / 400))
        sa = 1.0 if r.winner == a else 0.0 if r.winner == b else 0.5
        k = ELO_K_KNOCKOUT if r.knockout else ELO_K
        delta = k * (sa - ea)
        rating[a], rating[b] = ra + delta, rb - delta
        for t, before in ((a, ra), (b, rb)):
            played[t] = played.get(t, 0) + 1
            peak[t] = max(peak.get(t, ELO_START), rating[t])
            hist.append(dict(match_id=r.match_id, date=r.date, team=t, before=before, after=rating[t],
                             opponent=b if t == a else a, result=r.result))
    table = pd.DataFrame([dict(team=t, elo=v, played=played[t], peak=peak[t]) for t, v in rating.items()],
                         columns=["team", "elo", "played", "peak"]).sort_values("elo", ascending=False).reset_index(drop=True)
    table.index = table.index + 1
    return table, pd.DataFrame(hist, columns=["match_id", "date", "team", "before", "after", "opponent", "result"])


# --------------------------------------------------------------------------- honest chances (18 December)
# How far to trust the team ratings' chances in each competition, from how well they have predicted results there in
# this career. Checked on the owner's saves (18 December), in games where one side was rated 100 or more above the
# other: internationals, the ratings said 71% and the favourite won 70-72%; domestic, said 67% and won 74-79%;
# franchise leagues, said 65-67% and won only 40-50% (resetting the ratings each season didn't help). So each
# competition's chances are weighed by its own record: the rating gap is multiplied by `scale` before it becomes a
# chance (1: as the ratings say; 0: a toss-up; above 1: stronger than the ratings alone).
CAL_MIN = 100                                      # games with a winner before a record decides the weighing
CAL_GRID = np.round(np.arange(0.0, 1.5001, 0.05), 2)   # never more than half as strong again as the ratings say
KIND_WORDS = {"International": "international cricket", "Franchise": "franchise leagues",
              "Domestic": "domestic competitions", "Tour": "tour matches"}


def win_chance(ra: float, rb: float, scale: float = 1.0) -> float:
    """The chance (0-1) that the side rated `ra` beats the side rated `rb`, the gap weighed by `scale`. Every chance
    the site gives from the team ratings comes from here (the ratings' own update in _team_elo aside)."""
    return 1 / (1 + 10 ** (-scale * (ra - rb) / 400))


def _rated_games(career, section: str) -> pd.DataFrame:
    """Every game in the section with a winner: its date, the gap between the two ratings before it (the first-named
    side's minus the other's) and whether the first-named side won."""
    from .keep import on_career

    def make():
        _, h = team_elo(career, section)
        cols = ["date", "gap", "won"]
        if h.empty:
            return pd.DataFrame(columns=cols)
        m = career.matches.set_index("match_id")
        h = h[h.match_id.map(m.result_type) == "win"]
        a = h.drop_duplicates("match_id", keep="first").set_index("match_id")
        b = h.drop_duplicates("match_id", keep="last").set_index("match_id").reindex(a.index)
        ok = a.team.to_numpy() != b.team.to_numpy()
        a, b = a[ok], b[ok]
        won = (a.index.map(m.winner) == a.team.to_numpy())
        return pd.DataFrame(dict(date=a.date.to_numpy(), gap=(a.before - b.before).to_numpy(dtype=float),
                                 won=np.asarray(won, dtype=float)), columns=cols)
    return on_career(career, ("rated_games", section), make)


def _fit_scale(gap: np.ndarray, won: np.ndarray) -> float:
    """The weighing that makes the chances match what happened most closely (the most likely, tried in steps of
    0.05 from 0 to 1.5). Every step is tried at once (19 December: one step at a time was most of a slow page)."""
    gap, won = np.asarray(gap, dtype=float), np.asarray(won, dtype=float)
    p = np.clip(1 / (1 + 10 ** (-CAL_GRID[:, None] * gap[None, :] / 400)), 1e-9, 1 - 1e-9)
    lls = np.sum(won * np.log(p) + (1 - won) * np.log(1 - p), axis=1)
    best_s, best = 1.0, -np.inf
    for s, ll in zip(CAL_GRID, lls):   # (the first step as good as the best, as before)
        if ll > best + 1e-9:
            best, best_s = float(ll), float(s)
    return best_s


def _section_kinds(career) -> dict:
    """Every competition's level (kind_of_section), worked out once for the career."""
    from .keep import on_career

    def make():
        lv = career.matches[["section", "level"]]
        return {sec: str(g.mode().iloc[0]) for sec, g in lv.groupby("section", sort=False)["level"]}
    return on_career(career, ("section_kinds",), make)


def kind_of_section(career, section: str) -> str:
    """International, Franchise, Domestic or Tour: the level its matches are played at."""
    return _section_kinds(career).get(section, "")


def _pooled_games(career, secs: tuple) -> pd.DataFrame:
    """These competitions' rated games together, oldest first (kept: a chance weighed "as it stood then" cuts it at a
    date, one cut for each match: 19 December, the same games were put together again for each one)."""
    from .keep import on_career

    def make():
        parts = [_rated_games(career, s_) for s_ in secs]
        parts = [x for x in parts if len(x)]
        g = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["date", "gap", "won"])
        return g.sort_values("date", kind="stable").reset_index(drop=True)
    return on_career(career, ("pooled_games", secs), make)


def chance_scale(career, section: str, before=None) -> dict:
    """How far to trust the team ratings' chances in this competition: {scale, games, fav_won, basis, kind, section}.
    The weighing is fitted on the games with a winner in this career: the competition's own once it has CAL_MIN of
    them ("own"), else every competition of its kind together (the kind's name), else none ("few": scale 1).
    `fav_won`: how often the side rated higher won those games (%). `before`: from the games before that date only,
    as the chance would have been worked out then."""
    from .keep import on_career
    cut = None if before is None else pd.Timestamp(before).normalize()

    def make():
        kind = kind_of_section(career, section)

        def games(secs):
            g = _pooled_games(career, tuple(secs))
            return g if cut is None else g.iloc[:int(np.searchsorted(g.date.to_numpy(), np.datetime64(cut), side="left"))]
        own = games([section])
        kinds = _section_kinds(career)
        same = [s_ for s_ in career.matches.section.unique() if kinds.get(s_) == kind] if kind else [section]
        pool = games(same)

        def fav_of(g):
            gap, won = g.gap.to_numpy(dtype=float), g.won.to_numpy(dtype=float)
            called = gap != 0
            return float(np.mean(np.where(gap[called] > 0, won[called], 1 - won[called])) * 100) if called.any() else np.nan

        def fit(g):
            return _fit_scale(g.gap.to_numpy(dtype=float), g.won.to_numpy(dtype=float))
        if len(own) >= CAL_MIN:
            # its own record, leaning on its kind's until it has plenty of games (182 Ranji Trophy games alone asked
            # for chances twice as strong as the ratings': the owner's save, 18 December)
            s_own = fit(own)
            s = s_own if len(pool) <= len(own) else (len(own) * s_own + CAL_MIN * fit(pool)) / (len(own) + CAL_MIN)
            return dict(scale=round(float(s), 2), games=int(len(own)), fav_won=fav_of(own), basis="own", kind=kind,
                        section=section)
        if len(pool) >= CAL_MIN:
            return dict(scale=fit(pool), games=int(len(pool)), fav_won=fav_of(pool), basis=kind, kind=kind,
                        section=section)
        return dict(scale=1.0, games=int(len(own)), fav_won=fav_of(own), basis="few", kind=kind, section=section)
    return on_career(career, ("chance_scale", section, cut), make)


def chance_line(career, section: str) -> str:
    """The plain line beside a chance from the ratings: how well the ratings have predicted results here, and so how
    their chances are used."""
    c = chance_scale(career, section)
    if c["basis"] == "few":
        return (f"Too few games with a winner in {section} yet ({c['games']} of the {CAL_MIN} needed) to check how well "
                "the team ratings predict results there: their chances are used as they are.")
    where = section if c["basis"] == "own" else KIND_WORDS.get(c["kind"], "these competitions") + " together"
    said = f"In {where}, the side rated higher has won {c['fav_won']:.0f}% of the {c['games']:,} games with a winner in your career"
    if c["scale"] < 0.8:
        return said + ", so the chances here are pulled toward 50–50."
    if c["scale"] > 1.2:
        return said + ", more often than the ratings alone say, so the chances here are a little stronger."
    return said + ", so the ratings' chances are used as they are."


# --------------------------------------------------------------------------- every team by runs and wickets
TOTAL_COLUMNS = ["team", "matches", "runs", "wickets", "runs_per_match", "wickets_per_match", "runs_rank", "wickets_rank"]


def team_totals(career, ids, upto=None) -> pd.DataFrame:
    """Every team in these matches (up to a date, that day included, when given): matches played, runs scored off the
    bat (extras are no one's, as in every share on the site), wickets taken (every wicket that fell to them, run-outs
    included), each per match, and the rank by each (1 the most; equal totals share a rank)."""
    m = career.matches[career.matches.match_id.isin(ids)]
    if upto is not None:
        m = m[m.date <= pd.Timestamp(upto)]
    if m.empty:
        return pd.DataFrame(columns=TOTAL_COLUMNS)
    mids = set(m.match_id)
    played = pd.concat([m.home, m.away]).value_counts()
    b = career.batting[career.batting.match_id.isin(mids) & career.batting.did_bat]
    runs = b.groupby("team").runs.sum()
    inn = career.innings[career.innings.match_id.isin(mids)]
    wkts = inn.groupby("opposition").wickets.sum()      # the wickets each side took: its opponents' innings
    d = pd.DataFrame({"team": played.index, "matches": played.values.astype(int)})
    d["runs"] = d.team.map(runs).fillna(0).astype(int)
    d["wickets"] = d.team.map(wkts).fillna(0).astype(int)
    d["runs_per_match"] = d.runs / d.matches
    d["wickets_per_match"] = d.wickets / d.matches
    d["runs_rank"] = d.runs.rank(method="min", ascending=False).astype(int)
    d["wickets_rank"] = d.wickets.rank(method="min", ascending=False).astype(int)
    return d.sort_values(["runs", "team"], ascending=[False, True]).reset_index(drop=True)[TOTAL_COLUMNS]

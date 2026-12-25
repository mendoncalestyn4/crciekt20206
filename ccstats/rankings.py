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
    one, more for a big win than for a scrape (win_sizes), and up to double in
    a side's first twenty games, when nothing much is known of it.  A draw or
    tie moves the two ratings towards each other.  Points are only swapped,
    never created, so the average stays 1500.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import Scope, player_tables

DECAY = 0.9
MIN_INNINGS = 5
ELO_START, ELO_K, ELO_K_KNOCKOUT = 1500.0, 20.0, 32.0
# the size of a win (the owner, 23 December: "very realistic result"; tried on the owner's 5,365 matches, design/ratings/README.md: it says better who wins next; home
# ground, a pull back to 1500 between seasons and other step sizes made it worse or no better)
# (PLAIN: the size whose points move as they always did, a 15-run win in a T20; a usual win is a little bigger)
BY_SIZE, PLAIN, SIZE_RUNS = 0.7, 0.6, {"t20": 25.0, "one": 60.0, "multi": 130.0}
NEW_GAMES, NEW_TIMES = 20, 2.0          # a side's first games count up to double, less and less over its first twenty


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
    return bat.sort_values(["date", "match_id", "innings_no"]), bowl.sort_values(["date", "match_id", "innings_no"])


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


def win_sizes(career, m: pd.DataFrame) -> dict[str, float]:
    """{match_id: how big the win was}, 0 (a scrape, or nobody won) to 2 (an innings, or by a street), alike in every format: runs over SIZE_RUNS; wickets over
    6 in cricket over several days; in white-ball cricket the wickets in hand over 10 and four times the share of the balls left (a chase won with four wickets and five overs
    to spare was no closer than one with eight wickets and none)."""
    from .matchstory import BALLS
    from .stats import KIND
    last = career.innings[career.innings.match_id.isin(set(m.match_id))].sort_values("innings_no", kind="stable").groupby("match_id").balls.last()
    kind, quota, won = m.format.map(KIND).fillna("one"), m.format.map(BALLS).astype(float), m.winner.fillna("") != ""
    left = ((quota - m.match_id.map(last)).clip(lower=0) / quota).fillna(0)
    by_wickets = np.where((kind != "multi") & quota.notna() & ~m.rain.fillna(False).astype(bool), m.margin_wickets / 10 + 4 * left, m.margin_wickets / 6)
    size = np.where(m.innings_win.fillna(False).astype(bool), 2.0, np.where(m.margin_runs.notna(), m.margin_runs / kind.map(SIZE_RUNS), by_wickets).astype(float))
    return dict(zip(m.match_id, np.where(won, np.clip(np.nan_to_num(size), 0, 2), 0.0)))


def season_ends(career, section: str) -> list[tuple[str, pd.Timestamp]]:
    """[(season, the day of its last match)], in the order they ended."""
    m = career.matches[career.matches.section == section]
    return [(str(s), d) for s, d in m.groupby("season").date.max().sort_values(kind="stable").items()]


def in_order(rating: dict[str, float]) -> list[str]:
    """The sides from the best rating down; two that are level stand in the order of their names, today as at the end of any season."""
    return sorted(rating, key=lambda t: (-round(rating[t], 6), t))


def standings(career, section: str, days) -> list[dict]:
    """The ratings table at the end of each of these days: {team: (place, rating)}, every side rated by then."""
    _, hist = team_elo(career, section)
    h = hist.sort_values("date", kind="stable")
    out = []
    for d in days:
        now = h[h.date <= d].groupby("team").after.last().to_dict()
        out.append({t: (i + 1, float(now[t])) for i, t in enumerate(in_order(now))})
    return out


def _team_elo(career, section: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = career.matches[career.matches.section == section].sort_values(["date", "match_id"])
    rating: dict[str, float] = {}
    peak: dict[str, float] = {}
    played: dict[str, int] = {}
    hist = []
    sizes = win_sizes(career, m)
    for r in m.itertuples():
        if r.result_type == "no result":
            continue
        a, b = r.home, r.away
        ra, rb = rating.get(a, ELO_START), rating.get(b, ELO_START)
        ea = 1 / (1 + 10 ** ((rb - ra) / 400))
        sa = 1.0 if r.winner == a else 0.0 if r.winner == b else 0.5
        # a big win moves the points more than a scrape, and a side's first games more than its hundredth (nothing is known of it yet)
        new = max(0.0, 1 - min(played.get(a, 0), played.get(b, 0)) / NEW_GAMES)
        k = (ELO_K_KNOCKOUT if r.knockout else ELO_K) * (1 + BY_SIZE * (sizes.get(r.match_id, 0.0) - PLAIN)) * (1 + (NEW_TIMES - 1) * new)
        delta = k * (sa - ea)
        rating[a], rating[b] = ra + delta, rb - delta
        for t, before in ((a, ra), (b, rb)):
            played[t] = played.get(t, 0) + 1
            peak[t] = max(peak.get(t, ELO_START), rating[t])
            hist.append(dict(match_id=r.match_id, date=r.date, team=t, before=before, after=rating[t],
                             opponent=b if t == a else a, result=r.result))
    table = pd.DataFrame([dict(team=t, elo=rating[t], played=played[t], peak=peak[t]) for t in in_order(rating)], columns=["team", "elo", "played", "peak"])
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
    side's minus the other's) and whether the first-named side won. Kept under the competition's own matches: every chance of its kind of cricket goes by these."""
    from .keep import by_matches, on_career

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
    return on_career(career, ("rated_games", section), lambda: by_matches(
        career, "rated_games", career.matches.match_id[career.matches.section == section], make, ("ccstats.rankings",), extra=(section,)))


def _best_step(lls: np.ndarray) -> float:
    """The step of CAL_GRID with the likeliest results (`lls`: how likely under each): the first as good as the best."""
    best_s, best = 1.0, -np.inf
    for s, ll in zip(CAL_GRID, lls):
        if ll > best + 1e-9:
            best, best_s = float(ll), float(s)
    return best_s


def _fit_scale(gap: np.ndarray, won: np.ndarray) -> float:
    """The weighing that makes the chances match what happened most closely (the most likely, tried in steps of
    0.05 from 0 to 1.5). Every step is tried at once (19 December: one step at a time was most of a slow page)."""
    return _best_step(np.sum(_likely(gap, won), axis=1))


def _likely(gap, won) -> np.ndarray:
    """How likely each game's result was (its logarithm) with the ratings weighed by each step of CAL_GRID: a row a step."""
    gap, won = np.asarray(gap, dtype=float), np.asarray(won, dtype=float)
    p = np.clip(1 / (1 + 10 ** (-CAL_GRID[:, None] * gap[None, :] / 400)), 1e-9, 1 - 1e-9)
    return won * np.log(p) + (1 - won) * np.log(1 - p)


def _running(career, secs: tuple) -> dict:
    """These competitions' rated games, oldest first, as running sums: `lls[:, k]` how likely the first k results were with each step,
    `called` and `fav` how many had a favourite and how often it won. So "as it stood before this date" is one look-up (24
    December: fitted afresh for each of a side's 500 matches it took seconds)."""
    from .keep import on_career

    def make():
        g = _pooled_games(career, secs)
        gap, won = g.gap.to_numpy(dtype=float), g.won.to_numpy(dtype=float)
        run = lambda x: np.concatenate([np.zeros((*x.shape[:-1], 1)), np.cumsum(x, axis=-1)], axis=-1)   # noqa: E731
        return dict(date=g.date.to_numpy(), lls=run(_likely(gap, won)), called=run((gap != 0).astype(float)),
                    fav=run(np.where(gap > 0, won, 1 - won) * (gap != 0)))
    return on_career(career, ("running_games", secs), make)


def _section_kinds(career) -> dict:
    """Every competition's level (kind_of_section), worked out once for the career."""
    from .keep import on_career

    def make():
        lv = career.matches[["section", "level"]]
        return {sec: str(g.mode().iloc[0]) for sec, g in lv.groupby("section", sort=False)["level"]}
    return on_career(career, ("section_kinds",), make)


def _same_kind(career, kind: str) -> list[str]:
    """The competitions of this level, in the order they first come in the career (asked for with every chance worked out: found once)."""
    from .keep import on_career

    def make():
        out: dict = {}
        kinds = _section_kinds(career)
        for s in career.matches.section.unique():
            out.setdefault(kinds.get(s), []).append(s)
        return out
    return on_career(career, ("sections_of_kind",), make)[kind]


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
        same = _same_kind(career, kind) if kind else [section]

        def games(secs):
            r = _running(career, tuple(secs))
            return r, len(r["date"]) if cut is None else int(np.searchsorted(r["date"], np.datetime64(cut), side="left"))
        (own, n), (pool, n_pool) = games([section]), games(same)
        fav_of = lambda r, k: float(r["fav"][k] / r["called"][k] * 100) if r["called"][k] else np.nan   # noqa: E731
        fit = lambda r, k: _best_step(r["lls"][:, k])   # noqa: E731
        if n >= CAL_MIN:
            # its own record, leaning on its kind's until it has plenty of games (182 Ranji Trophy games alone asked
            # for chances twice as strong as the ratings': the owner's save, 18 December)
            s_own = fit(own, n)
            s = s_own if n_pool <= n else (n * s_own + CAL_MIN * fit(pool, n_pool)) / (n + CAL_MIN)
            return dict(scale=round(float(s), 2), games=n, fav_won=fav_of(own, n), basis="own", kind=kind, section=section)
        if n_pool >= CAL_MIN:
            return dict(scale=fit(pool, n_pool), games=n_pool, fav_won=fav_of(pool, n_pool), basis=kind, kind=kind, section=section)
        return dict(scale=1.0, games=n, fav_won=fav_of(own, n), basis="few", kind=kind, section=section)
    return on_career(career, ("chance_scale", section, cut), make)


def learnt_beside(career) -> dict[str, str]:
    """{competition: a fingerprint of what its chances take from the others of its kind}: how far the ratings are trusted there now (chance_scale), and every rated
    game of the kind from before its own last match, which "as it stood then" is worked out from. A page about it is the same only while this is too (24
    December: a page carried over a new match of another competition)."""
    from .keep import on_career

    def make():
        import hashlib
        last = career.matches.groupby("section").date.max()
        out: dict = {}
        for section in last.index:
            kind = kind_of_section(career, section)
            same = _same_kind(career, kind) if kind else [section]
            now = chance_scale(career, section)
            h = hashlib.sha1(repr((now["scale"], now["basis"])).encode())
            if len(same) > 1:
                g = _pooled_games(career, tuple(same))
                day = g.date.to_numpy()
                n = int(np.searchsorted(day, np.datetime64(last[section]), side="left"))
                for x in (day, g.gap.to_numpy(dtype=float), g.won.to_numpy(dtype=float)):
                    h.update(x[:n].tobytes())
            out[section] = h.hexdigest()[:16]
        return out
    return on_career(career, ("learnt_beside",), make)


# Form, head to head and home ground used to move every chance by a fixed amount. Tried on 5,135 games of the owner's career,
# each judged only from the games before it (23 December), they made the chances worse in every kind of cricket: too sure of
# the favourite, which won 73% of the games it was given 85% or more in. The ratings already hold most of what they say. So
# each counts for as much of its full nudge as it has added to the ratings in this career's own results, and starts from nothing.
NUDGES = ("form", "met", "ground")
FORM_STEP, FORM_CAP = 0.015, 0.06      # a win more than the other side in the last 5; at most
MET_STEP, MET_CAP, MET_MIN = 0.1, 0.05, 3   # all the past meetings won rather than half; at most; meetings needed
GROUND_CAP = 0.06                      # home ground: half of how far home sides are from winning every other game; at most
TRUST_GRID = np.round(np.arange(0.0, 1.5001, 0.05), 2)
TRUST_LEAST = 0.05                     # less than this of a nudge is nothing
TRUST_EVERY = CAL_MIN                  # games of a kind of cricket between one learning of it and the next
TRUST_PULL = 0.5                       # how far from nothing a nudge's trust may well be before its games are looked at


def form_nudge(mine: int, theirs: int) -> float:
    """The full nudge for wins in each side's last 5."""
    return float(np.clip((mine - theirs) * FORM_STEP, -FORM_CAP, FORM_CAP))


def met_nudge(won: int, decided: int) -> float:
    """The full nudge for the past meetings: how many of those with a winner were won. (The chance is of winning when somebody does,
    the draw is taken off after: a drawn meeting says nothing for either side. Counted as not won, it pulled both down.)"""
    return float(np.clip((won / decided - 0.5) * MET_STEP, -MET_CAP, MET_CAP)) if decided >= MET_MIN else 0.0


def ground_nudge(home_won: int, decided: int, venue: str) -> float:
    """The full nudge for the ground: from how many of the games with a winner the home side won here, for the side at home or away.
    (Drawn games counted as home games not won until 24 December: 37% in a Ranji Trophy where home sides win 100 and lose 82, a
    handicap for being at home.)"""
    if venue not in ("home", "away") or not decided:
        return 0.0
    return float(np.clip((home_won / decided - 0.5) * 0.5 * (1 if venue == "home" else -1), -GROUND_CAP, GROUND_CAP))


def _nudge_games(career, section: str) -> pd.DataFrame:
    """Every game of the competition with a winner: its date, the gap between the two ratings before it (the first row's side
    minus the other), the three full nudges from the games played before it, and whether that side won."""
    from .keep import on_career

    def make():
        from . import teamplay as TP
        from .records import by_played
        cols = ["date", "gap", *NUDGES, "won"]
        g = by_played(career, TP.games(career, career.matches[career.matches.section == section].match_id))
        _, h = team_elo(career, section)
        if g.empty or h.empty:
            return pd.DataFrame(columns=cols)
        rated = dict(zip(zip(h.match_id, h.team), h.before))
        last: dict = {}
        met: dict = {}
        home_won = home_decided = 0
        flip = {"W": "L", "L": "W"}
        rows, seen = [], set()
        for mid, team, opp, out, venue, date in zip(g.match_id, g.team, g.opponent, g.outcome, g.venue, g.date):
            if mid in seen:
                continue
            seen.add(mid)
            a, b = last.setdefault(team, []), last.setdefault(opp, [])
            w, d = met.get((team, opp), (0, 0))
            if out in ("W", "L"):
                rows.append((date, float(rated.get((mid, team), 1500.0)) - float(rated.get((mid, opp), 1500.0)),
                             form_nudge(a[-5:].count("W"), b[-5:].count("W")), met_nudge(w, d), ground_nudge(home_won, home_decided, venue),
                             float(out == "W")))
            a.append(out)
            b.append(flip.get(out, out))
            if out in ("W", "L"):
                met[(team, opp)] = (w + (out == "W"), d + 1)
                w2, d2 = met.get((opp, team), (0, 0))
                met[(opp, team)] = (w2 + (out == "L"), d2 + 1)
                if venue in ("home", "away"):
                    home_decided += 1
                    home_won += out == ("W" if venue == "home" else "L")
        return pd.DataFrame(rows, columns=cols).sort_values("date", kind="stable").reset_index(drop=True)
    return on_career(career, ("nudge_games", section), make)


def _fit_trust(g: pd.DataFrame, scale: float) -> np.ndarray:
    """How much of each full nudge makes the chances match what happened most closely, each pulled towards nothing (a nudge has
    to earn its place): one after the other, three times round."""
    won = g.won.to_numpy(dtype=float)
    p0 = win_chance(g.gap.to_numpy(dtype=float), 0.0, scale)
    N = [g[c].to_numpy(dtype=float) for c in NUDGES]
    k = np.zeros(len(NUDGES))
    for _ in range(3):
        for i, n in enumerate(N):
            if not n.any():
                k[i] = 0.0
                continue
            rest = p0 + sum(k[j] * N[j] for j in range(len(N)) if j != i)
            p = np.clip(rest[None, :] + TRUST_GRID[:, None] * n[None, :], 0.03, 0.97)
            lls = np.sum(won * np.log(p) + (1 - won) * np.log(1 - p), axis=1) - TRUST_GRID ** 2 / (2 * TRUST_PULL ** 2)
            k[i] = TRUST_GRID[int(np.argmax(np.round(lls, 9)))]      # (the smallest that does as well as the best)
    return k


def nudge_trust(career, section: str, before=None) -> dict:
    """How far form, head to head and home ground are trusted beside the ratings here: {form, met, ground: 0 (nothing) to 1 (the
    full nudge) or a little more, games, basis}. Fitted like chance_scale, on the games with a winner in this career: the
    competition's own leaning on its kind's, or its kind's while it has fewer than CAL_MIN, or nothing at all while they have
    too few as well ("few"). `before`: from the games before that date only.

    Learnt again after every TRUST_EVERY games of its kind of cricket, not after each one: so the chance "as it stood before a
    match" is the very number the site gave then, for every match of a career, without learning it a thousand times over."""
    from .keep import on_career
    kind = kind_of_section(career, section)
    secs = _same_kind(career, kind) if kind else [section]

    def pooled():
        parts = [x.assign(own=s_ == section) for s_ in secs if len(x := _nudge_games(career, s_))]
        g = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["date", "gap", *NUDGES, "won", "own"])
        return g, np.sort(g.date.to_numpy())
    every, days = on_career(career, ("nudge_pool", section), pooled)
    n = len(days) if before is None else int(np.searchsorted(days, np.datetime64(pd.Timestamp(before).normalize()), side="left"))
    learnt = n - n % TRUST_EVERY
    if not learnt:
        return dict(zip(NUDGES, (0.0,) * len(NUDGES)), games=n, basis="few")
    last = pd.Timestamp(days[learnt - 1])             # (the day of the last game learnt from, every game of that day with it)

    def make():
        pool = every[every.date <= last]
        own = pool[pool.own.astype(bool)]
        scale = chance_scale(career, section, before=last + pd.Timedelta(days=1))["scale"]
        if len(own) >= CAL_MIN:
            k = _fit_trust(own, scale)
            if len(pool) > len(own):
                k = (len(own) * k + CAL_MIN * _fit_trust(pool, scale)) / (len(own) + CAL_MIN)
            basis = "own"
        elif len(pool) >= CAL_MIN:
            k, basis = _fit_trust(pool, scale), kind
        else:
            k, basis = np.zeros(len(NUDGES)), "few"
        # (under a twentieth of its weight a step says "not counted": then it isn't)
        return dict(zip(NUDGES, (round(float(v), 2) if v >= TRUST_LEAST else 0.0 for v in k)), games=int(len(own if basis == "own" else pool)), basis=basis)
    return on_career(career, ("nudge_trust", section, str(last.date())), make)


def trust_said(trust: float, basis: str = "own") -> str:
    """What a step says of how much it counted, after its figures."""
    if basis == "few":
        return f"; not counted yet: fewer than {CAL_MIN} games to learn from"
    if trust < TRUST_LEAST:
        return "; not counted: here it has told nothing the ratings don't already"
    if trust < 0.95:
        return f"; counted at {trust * 100:.0f}% of its full weight, what it has been worth here"
    return ""


def trust_line(career, section: str) -> str:
    """The plain line about the three nudges: which count here, and why."""
    t = nudge_trust(career, section)
    if t["basis"] == "few":
        return f"Form, head to head and home ground aren't counted until there are {CAL_MIN} games to show whether they add anything to the ratings."
    names = dict(form="form", met="head to head", ground="home ground")
    on = [f"{names[k]} ({t[k] * 100:.0f}% of its full weight)" for k in NUDGES if t[k] >= TRUST_LEAST]
    off = [names[k] for k in NUDGES if t[k] < TRUST_LEAST]
    say = lambda x: x[0] if len(x) == 1 else ", ".join(x[:-1]) + " and " + x[-1]   # noqa: E731
    head = "Form, head to head and home ground count only as far as they have added something to the ratings in your career's own results"
    if not on:
        return f"{head}: here, tried on {t['games']:,} games, none of them has."
    return f"{head}: here {say(on)}" + (f"; {say(off)} {'has' if len(off) == 1 else 'have'} added nothing." if off else ".")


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

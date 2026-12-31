"""How teams win: batting first or chasing, close games, targets, knockouts,
opponents, the league race, starts, timing, bouncing back, revenge, series
situations and Test-match innings.

Everything works on a set of match ids (one section, usually) and gives each
team's figures next to the average of all teams in the same matches.  Win % in
limited-overs cricket leaves ties and no-results out (won / (won + lost)); in
multi-day cricket draws count (won / (won + drawn + lost)), and the W/D/L are
always shown alongside.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import begun_in, KIND, a_an, average, bars_for, series_winners, win_pct

GAME_COLUMNS = ["match_id", "date", "section", "event", "season", "format", "kind", "knockout", "stage", "series_id",
                "team", "opponent", "venue", "outcome", "batted_first", "batted_second", "first_score", "target", "own_first",
                "margin_runs", "margin_wickets", "close", "super_over"]
BOOL_COLUMNS = ("knockout", "batted_first", "batted_second", "close", "super_over", "first", "decider", "dead", "complete",
                "series_won", "series_lost", "series_drawn")


def _typed(d: pd.DataFrame) -> pd.DataFrame:
    """Yes/no columns as real booleans, so filtering an empty frame still picks rows."""
    return d.astype({c: bool for c in BOOL_COLUMNS if c in d.columns})


OUTCOME_WORD = {"W": "won", "L": "lost", "D": "drawn", "T": "tied", "NR": "no result"}


def _first_of(pairs) -> dict:
    out: dict = {}
    for k, v in pairs:
        out.setdefault(k, v)
    return out


def games(career, ids) -> pd.DataFrame:
    """`_games` kept for this career and these matches (My team asks for the same ones many times over): a copy each
    time, so a caller changing it never changes the kept one."""
    from .keep import ids_key, on_career
    if not hasattr(career, "matches"):
        return _games(career, ids)
    return on_career(career, ("games", ids_key(ids)), lambda: _games(career, ids)).copy()


def _games(career, ids) -> pd.DataFrame:
    """One row per team per match: who they played, where, the result from their
    side, whether they batted first or second (neither in a match without a ball bowled:
    until 31 December both sides of it had "chased"), the first-innings score (and the target in a
    one-innings game), and whether it was a close game (won by under 10 runs or by
    1-2 wickets, or tied).  In a game shortened by rain the first-innings score and
    target are left blank: they weren't made over the full overs, so they don't
    compare with other totals (lowest total defended, chasing by target size)."""
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return _typed(pd.DataFrame(columns=GAME_COLUMNS))
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)]
    first = inn[inn.innings_no == 1].set_index("match_id")
    own_first = inn[inn.team_innings == 1].set_index(["match_id", "team"]).runs
    # (looked up as plain dictionaries: the first of any repeated key, as a table's .get would give a Series)
    first_team = _first_of(zip(first.index, first.team))
    first_runs = _first_of(zip(first.index, first.runs))
    own_first = _first_of(zip(own_first.index, own_first))
    rows = []
    for r in m.itertuples():
        kind = KIND.get(r.format, "t20")
        bat1 = first_team.get(r.match_id)
        score1 = np.nan if getattr(r, "rain", False) else first_runs.get(r.match_id, np.nan)
        close_runs = bars_for(kind)["close_runs"]  # under 10 runs in a T20, 20 in one-day, 50 in a Test
        close = bool(r.result_type == "tie" or (pd.notna(r.margin_runs) and r.margin_runs < close_runs and not r.innings_win)
                     or (pd.notna(r.margin_wickets) and r.margin_wickets <= 2))
        for team, opp in ((r.home, r.away), (r.away, r.home)):
            venue = "neutral" if r.neutral else ("home" if team == r.home else "away")
            if r.winner == team:
                out = "W"
            elif r.winner == opp:
                out = "L"
            elif r.result_type == "draw":
                out = "D"
            elif r.result_type == "tie":
                out = "T"
            else:
                out = "NR"
            rows.append((r.match_id, r.date, r.section, r.event, r.season, r.format, kind, bool(r.knockout), r.stage,
                         r.series_id, team, opp, venue, out, bat1 == team, bat1 == opp, score1,
                         score1 + 1 if kind != "multi" and pd.notna(score1) else np.nan,
                         own_first.get((r.match_id, team), np.nan), r.margin_runs, r.margin_wickets,
                         close and out in ("W", "L", "T"), r.super_over != ""))
    return _typed(pd.DataFrame(rows, columns=GAME_COLUMNS)).sort_values(["date", "match_id", "team"]).reset_index(drop=True)


def record(g: pd.DataFrame) -> dict:
    """Played, W, D, L, T, NR and win % (see the module note) for some rows of `games`."""
    c = g.outcome.value_counts()
    w, lo, d, t, nr = (int(c.get(k, 0)) for k in ("W", "L", "D", "T", "NR"))
    # (a draw is a game played out and not won; only multi-day cricket has them, so with several formats together each game
    # counts by its own: before 23 December the draws counted or not by which format had the more games)
    return dict(played=len(g), won=w, lost=lo, drawn=d, tied=t, no_result=nr, win_pct=win_pct(w, lo, d), decided=w + lo + d)


def wdl(rec: dict, draws: bool | None = None) -> str:
    """'5–3' or '5–2–3' (W–D–L) with ties and no-results added when there are any; `draws` True writes W–D–L even with
    none, so two records side by side read alike ('0–1–4' next to '2–0–3', never '2–3')."""
    s = f"{rec['won']}–{rec['drawn']}–{rec['lost']}" if (rec["drawn"] if draws is None else draws) else f"{rec['won']}–{rec['lost']}"
    return s + nothing(rec)


def nothing(rec: dict) -> str:
    """' (1 tied, 2 NR)': the matches no win % counts, said after a record; nothing when there are none. ("15/22" stood beside 71%: one was tied, 31 December.)"""
    extra = [f"{rec[k]} {word}" for k, word in (("tied", "tied"), ("no_result", "NR")) if rec[k]]
    return f" ({', '.join(extra)})" if extra else ""


def records(recs) -> list[str]:
    """`wdl` for every row of one table (dicts or rows): all of them with the draws in, or none, so they read alike under each other."""
    recs = [r if isinstance(r, dict) else r._asdict() for r in recs]
    draws = any(r["drawn"] for r in recs)
    return [wdl(r, draws) for r in recs]


def is_multi(g: pd.DataFrame) -> bool:
    return bool(len(g)) and (g.kind == "multi").mean() > 0.5


# --------------------------------------------------------------------------- #
# 1 · batting first or chasing
# --------------------------------------------------------------------------- #


def bat_first_table(career, ids, venue: str = "all") -> tuple[pd.DataFrame, dict]:
    """(one row per team: record batting first and batting second, and the
    competition's average: how often the side batting first wins). `venue`: each side's own games at home, away or on neutral grounds only."""
    g = games(career, ids)
    if venue != "all":
        g = g[g.venue == venue]
    rows = []
    for team, t in g.groupby("team"):
        a, b = record(t[t.batted_first]), record(t[t.batted_second])
        rows.append(dict(team=team, **{f"bf_{k}": v for k, v in a.items()}, **{f"ch_{k}": v for k, v in b.items()}))
    cols = ["team"] + [f"{p}_{k}" for p in ("bf", "ch") for k in ("played", "won", "lost", "drawn", "tied", "no_result",
                                                                  "win_pct", "decided")]
    t = pd.DataFrame(rows, columns=cols)
    first = g[g.batted_first]
    return t, dict(first=record(first), second=record(g[g.batted_second]), multi=is_multi(g))


# --------------------------------------------------------------------------- #
# 2 · close games · 3 · targets · 5 · league v knockout · 6 · opponents
# --------------------------------------------------------------------------- #


def close_games(career, ids, team: str) -> dict:
    g = games(career, ids)
    t = g[g.team == team]
    return dict(close=record(t[t.close]), other=record(t[~t.close]), rows=t[t.close])


TARGET_EDGES = {"T20": [140, 160, 180, 200], "T20I": [140, 160, 180, 200], "The Hundred": [120, 140, 160, 180],
                "ODI": [220, 260, 300, 340], "List A": [220, 260, 300, 340]}
MULTI_EDGES = [150, 250, 350]


def _bucket(v: float, edges: list[int]) -> str:
    if pd.isna(v):
        return ""
    if v < edges[0]:
        return f"Under {edges[0]}"
    for a, b in zip(edges, edges[1:]):
        if a <= v < b:
            return f"{a}–{b - 1}"
    return f"{edges[-1]}+"


def target_buckets(career, ids, team: str = "") -> pd.DataFrame:
    """Chasing and defending by the size of the total.  One-innings games: the
    first-innings total.  Multi-day games: the target set in the fourth innings
    (chasing = batting last).  One row per bucket: chasing and defending records
    for `team` (or every team when empty)."""
    g = games(career, ids)
    if g.empty:
        return pd.DataFrame()
    multi = is_multi(g)
    if multi:
        inn = begun_in(career)[begun_in(career).match_id.isin(g.match_id)]
        last = inn[inn.innings_no == 4].set_index("match_id")
        before = inn[inn.innings_no < 4].groupby(["match_id", "team"]).runs.sum()
        rows = []
        for r in g.itertuples():
            if r.match_id not in last.index:
                continue
            chaser = last.team[r.match_id]
            opp = r.opponent if chaser == r.team else r.team
            target = before.get((r.match_id, opp), 0) - before.get((r.match_id, chaser), 0) + 1
            rows.append((r.Index, chaser == r.team, target))
        side = pd.DataFrame(rows, columns=["i", "chasing", "size"]).set_index("i")
        g = g.loc[side.index].assign(chasing=side.chasing.astype(bool), size=side["size"].astype(float))         # (no fourth innings at all: still a yes or a no, not an error)
        edges = MULTI_EDGES
    else:
        g = g.assign(chasing=g.batted_second, size=g.first_score)
        fmt = g.format.mode().iloc[0]
        edges = TARGET_EDGES.get(fmt, [140, 160, 180, 200])
    if team:
        g = g[g.team == team]
    g = g.assign(bucket=[_bucket(v, edges) for v in g["size"]])
    order = [f"Under {edges[0]}"] + [f"{a}–{b - 1}" for a, b in zip(edges, edges[1:])] + [f"{edges[-1]}+"]
    out = []
    for b in order:
        x = g[g.bucket == b]
        c, d = record(x[x.chasing]), record(x[~x.chasing])
        out.append(dict(bucket=b, chase_played=c["played"], chase_won=c["won"], chase_lost=c["lost"],
                        chase_drawn=c["drawn"], chase_none=nothing(c), chase_pct=c["win_pct"], defend_played=d["played"], defend_won=d["won"],
                        defend_lost=d["lost"], defend_drawn=d["drawn"], defend_none=nothing(d), defend_pct=d["win_pct"]))
    return pd.DataFrame(out)


def stage_record(career, ids, team: str) -> pd.DataFrame:
    """League games, knockouts, and finals."""
    g = games(career, ids)
    t = g[g.team == team]
    rows = []
    for label, x in (("League games", t[~t.knockout]), ("Knockouts (all)", t[t.knockout]),
                     ("Finals", t[t.knockout & (t.stage == "Final")])):
        rows.append(dict(stage=label, **record(x)))
    return pd.DataFrame(rows)


def opponents(career, ids, team: str, min_games: int = 2) -> pd.DataFrame:
    """Record against every opponent (most games first); `favourite` and `bogey`
    mark the best and worst record among those met at least `min_games` times."""
    g = games(career, ids)
    t = g[g.team == team]
    rows = [dict(opponent=o, **record(x), last=x.date.max()) for o, x in t.groupby("opponent")]
    d = pd.DataFrame(rows, columns=["opponent", "played", "won", "lost", "drawn", "tied", "no_result", "win_pct",
                                    "decided", "last"])
    d["favourite"] = False
    d["bogey"] = False
    q = d[(d.played >= min_games) & (d.decided > 0)]
    if len(q) >= 2:
        best = q.sort_values(["win_pct", "won"], ascending=[False, False]).index[0]
        worst = q.sort_values(["win_pct", "lost"], ascending=[True, False]).index[0]
        if d.win_pct[best] > d.win_pct[worst]:
            d.loc[best, "favourite"] = True
            d.loc[worst, "bogey"] = True
    return d.sort_values(["played", "win_pct"], ascending=[False, False]).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 7 · the league race
# --------------------------------------------------------------------------- #


def position_race(career, ids) -> pd.DataFrame:
    """League position after each match day, for every team in each group of one
    league competition and season (`ids` should be one competition and season).
    The groups are the season's final ones; the order is the league table's:
    points (or wins), then net run rate where there is one, then fewest defeats. A second group stage (a World Cup's Super Eight) has tables of its own, first;
    a Super Six's start from the points its sides brought along."""
    from .shapes import split
    from .tables import BILATERAL, LIMITED, draw_leads, points_rule, side_points
    from .analysis import nrr_innings
    cols = ["date", "round", "group", "team", "position", "points", "played"]
    m = career.matches[career.matches.match_id.isin(ids) & ~career.matches.knockout].sort_values(["date", "match_id"])
    if m.empty or m.competition.iloc[0] in BILATERAL:
        return pd.DataFrame(columns=cols)
    comp, fmt = m.competition.iloc[0], m.format.iloc[0]
    _, pts = points_rule(comp, fmt)
    limited = fmt in LIMITED
    leads = draw_leads(career, m.match_id)
    by_match = {k: x for k, x in nrr_innings(career, m.match_id).groupby("match_id")}  # as net run rate counts them
    rows = []
    for g_ in split(career, m):
        label, gm, members = g_.label, g_.games, g_.members
        tally = {t: dict(points=0.0, won=0, lost=0, played=0, rf=0, bf=0, ra=0, ba=0) for t in members}
        early = gm.match_id.isin(g_.brought)
        days = sorted(gm.date[~early].unique())
        for i, day in enumerate(days, start=1):
            for r in gm[(gm.date == day) & ~early | early & (i == 1)].itertuples():
                x = by_match.get(r.match_id)
                for team, opp in ((r.home, r.away), (r.away, r.home)):
                    if team not in tally:
                        continue
                    t = tally[team]
                    t["played"] += 1
                    so = limited and r.result_type == "tie" and r.tiebreak_winner != ""
                    win = r.winner == team or (so and r.tiebreak_winner == team)
                    loss = r.winner == opp or (so and r.tiebreak_winner == opp)
                    t["won"] += win
                    t["lost"] += loss
                    t["points"] += side_points(r, team, pts, limited, leads)
                    if x is not None and limited and r.match_id not in g_.brought:
                        for inn_r in x.itertuples():
                            balls = inn_r.balls
                            if inn_r.team == team:
                                t["rf"] += inn_r.runs
                                t["bf"] += balls
                            elif inn_r.team == opp:
                                t["ra"] += inn_r.runs
                                t["ba"] += balls
            table = []
            for team, t in tally.items():
                if not t["played"]:
                    continue
                nrr = (t["rf"] / t["bf"] - t["ra"] / t["ba"]) * 6 if limited and t["bf"] and t["ba"] else 0.0
                table.append((team, t["points"] if pts else t["won"], t["won"], nrr, t["lost"], t["played"]))
            table.sort(key=lambda z: (-z[1], -z[2], -z[3], z[4], z[0]))
            for pos, z in enumerate(table, start=1):
                rows.append((pd.Timestamp(day), i, label, z[0], pos, z[1], z[5]))
    return pd.DataFrame(rows, columns=cols)


# --------------------------------------------------------------------------- #
# 23 · openers' start · 29 · early v late season · 30 · bounce back · 31 · revenge
# --------------------------------------------------------------------------- #


def opening_starts(career, ids) -> pd.DataFrame:
    """Each team's first innings of each match with its opening stand, and the result."""
    from . import partnerships as P
    g = games(career, ids)
    inn = begun_in(career)[begun_in(career).match_id.isin(ids) & (begun_in(career).team_innings == 1)]
    s = P.stands(career, ids)
    open_ = s[s.wicket == 1].set_index(["match_id", "innings_no"]).runs
    inn = inn.assign(opening=[open_.get((a, b), np.nan) for a, b in zip(inn.match_id, inn.innings_no)])
    return g.merge(inn[["match_id", "team", "opening"]], on=["match_id", "team"], how="inner")


def start_split(career, ids, team: str = "", good: int | None = None, bad: int | None = None) -> dict:
    """Win % when the opening stand reached `good` and when the first wicket fell under `bad`
    (by default the format's bars: 50/15 in T20, 60/20 one-day, 100/25 in Tests)."""
    from .players import kind_of_ids
    b = bars_for(kind_of_ids(career, ids))
    good = b["good_start"] if good is None else good
    bad = b["bad_start"] if bad is None else bad
    o = opening_starts(career, ids)
    if team:
        o = o[o.team == team]
    return dict(good=record(o[o.opening >= good]), bad=record(o[o.opening < bad]),
                middle=record(o[(o.opening >= bad) & (o.opening < good)]), all=record(o), good_bar=good, bad_bar=bad)


def season_halves(career, ids, team: str) -> pd.DataFrame:
    """Record in the first and second half of each season's league games (and in all seasons together)."""
    g = games(career, ids)
    t = g[(g.team == team) & ~g.knockout]
    rows = []
    early, late = [], []
    for season, x in t.groupby("season"):
        x = x.sort_values("date", kind="stable")
        h = len(x) // 2
        e, lt = x.iloc[:len(x) - h], x.iloc[len(x) - h:]
        early.append(e)
        late.append(lt)
        rows.append(dict(season=season, early=record(e), late=record(lt)))
    total = dict(season="All seasons", early=record(pd.concat(early)) if early else record(t.iloc[:0]),
                 late=record(pd.concat(late)) if late else record(t.iloc[:0]))
    return pd.DataFrame(rows + [total]) if rows else pd.DataFrame(columns=["season", "early", "late"])


def after_result(career, ids, team: str = "", venue: str = "all") -> pd.DataFrame:
    """Record in the next game after a win, a loss and a draw (one section's games in date order); with `venue`
    (home / away), only next games played there."""
    g = games(career, ids)
    rows = []
    for tm, x in g.groupby("team"):
        if team and tm != team:
            continue
        x = x.sort_values(["date", "match_id"])
        prev = x.outcome.shift(1)
        rows.append(x.assign(prev=prev).iloc[1:])
    if not rows:
        return pd.DataFrame(columns=["after", "played", "won", "lost", "drawn", "tied", "no_result", "win_pct", "decided"])
    y = pd.concat(rows)
    if venue != "all":
        y = y[y.venue == venue]
    return pd.DataFrame([dict(after=f"After {_after(OUTCOME_WORD[k])}",
                              **record(y[y.prev == k])) for k in ("W", "L", "D") if (y.prev == k).any()],
                        columns=["after", "played", "won", "lost", "drawn", "tied", "no_result", "win_pct", "decided"])



def _after(word: str) -> str:
    """'a win', 'a loss', 'a draw': an outcome word ('won', 'lost', 'drawn') as a noun, with its article."""
    noun = word.replace("won", "win").replace("lost", "loss").replace("drawn", "draw")
    return f"{a_an(noun)} {noun}"


def revenge(career, ids, team: str, venue: str = "all") -> dict:
    """Games against a side that beat them the last time they met, against the rest; with `venue` (home / away),
    only the games played there (the last meeting before each counts wherever it was)."""
    g = games(career, ids)
    t = g[g.team == team].sort_values(["date", "match_id"])
    last: dict[str, str] = {}
    flags = []
    for r in t.itertuples():
        flags.append(last.get(r.opponent) == "L")
        last[r.opponent] = r.outcome
    t = t.assign(revenge=flags)
    if venue != "all":
        t = t[t.venue == venue]
    return dict(revenge=record(t[t.revenge]), other=record(t[~t.revenge]), rows=t[t.revenge])


# --------------------------------------------------------------------------- #
# 32-34 · series: first blood, deciders, dead rubbers
# --------------------------------------------------------------------------- #


def series_games(career, ids) -> pd.DataFrame:
    """Each team's bilateral-series games with the series situation going in (_series_games), worked out from these
    matches only: kept under their exact contents (keep.by_matches); a copy each time."""
    from .keep import by_matches
    return by_matches(career, "series_games", ids, lambda: _series_games(career, ids), ("ccstats.teamplay",)).copy()


def _series_games(career, ids) -> pd.DataFrame:
    """Each team's bilateral-series games with the series situation going in:
    match number, the score in the series before it, whether it was the first
    match, a decider (level with one to play, or the last match with the series
    still open) or a dead rubber (the series already won), and how the series ended."""
    g = games(career, ids)
    # sorted once (each series' rows then come in date order: the same as sorting each series on its own)
    g = g[g.series_id != ""].sort_values(["date", "match_id"])
    series_length = dict(zip(career.matches.match_id, career.matches.series_length))
    counts_for = dict(zip(career.matches.match_id, series_winners(career.matches)))   # (a super-over win counts)
    by_series: dict = {}
    for r in g.itertuples(index=False):     # (one pass: each series' rows, in date order)
        if pd.notna(r.series_id):
            by_series.setdefault(r.series_id, []).append(r)
    rows = []
    for sid in sorted(by_series):
        x = by_series[sid]
        mids = list(dict.fromkeys(r.match_id for r in x))
        length = series_length.get(mids[0])
        length = int(length) if pd.notna(length) else len(mids)
        teams = sorted({r.team for r in x})
        if len(teams) != 2:
            continue
        wins = {t: 0 for t in teams}
        complete = len(mids) >= length
        # (one pass over the series' rows: each side's row in each match, and who won it)
        first_row: dict = {}
        won: set = set()
        final_w = {t: 0 for t in teams}
        for r in x:
            first_row.setdefault((r.match_id, r.team), r)
            if counts_for.get(r.match_id) == r.team:
                won.add((r.match_id, r.team))
                final_w[r.team] += 1
        series_winner = "" if final_w[teams[0]] == final_w[teams[1]] else max(teams, key=final_w.get)
        for no, mid in enumerate(mids, start=1):
            left = length - no + 1  # games left including this one
            for t in teams:
                o = teams[1] if t == teams[0] else teams[0]
                # dead: one side can't be caught even by winning every game left (this one included)
                dead = wins[t] > wins[o] + left or wins[o] > wins[t] + left
                decider = not dead and left == 1 and wins[t] == wins[o] and length > 1  # level, one to play
                row = first_row[(mid, t)]
                counts = "W" if (mid, t) in won else "L" if (mid, o) in won else row.outcome   # (in the series' score)
                rows.append(dict(series_id=sid, match_id=mid, no=no, length=length, team=t, opponent=o,
                                 outcome=row.outcome, counts=counts, kind=row.kind, score_before=f"{wins[t]}–{wins[o]}",
                                 first=no == 1, decider=decider, dead=bool(dead), complete=complete,
                                 series_won=series_winner == t, series_lost=series_winner == o,
                                 series_drawn=complete and series_winner == "", date=row.date))
            for t in teams:
                if (mid, t) in won:
                    wins[t] += 1
    return _typed(pd.DataFrame(rows, columns=["series_id", "match_id", "no", "length", "team", "opponent", "outcome",
                                              "counts", "kind", "score_before", "first", "decider", "dead", "complete",
                                              "series_won", "series_lost", "series_drawn", "date"]))


def first_blood(career, ids, team: str = "") -> pd.DataFrame:
    """Finished series of 2+ matches: how the series went after winning, losing or drawing the first match."""
    s = series_games(career, ids)
    s = s[s["first"] & s.complete & (s.length > 1)]   # by name: .first is a pandas method before pandas 3
    if team:
        s = s[s.team == team]
    rows = []
    for k, label in (("W", "Won the first match"), ("L", "Lost the first match"), ("D", "Drew the first match")):
        x = s[s.counts == k]
        if len(x):
            rows.append(dict(start=label, series=len(x), won=int(x.series_won.sum()), drawn=int(x.series_drawn.sum()),
                             lost=int(x.series_lost.sum()),
                             win_pct=float(x.series_won.mean() * 100)))
    return pd.DataFrame(rows, columns=["start", "series", "won", "drawn", "lost", "win_pct"])


def situations(career, ids, team: str) -> pd.DataFrame:
    """Record in deciders, dead rubbers and live games (series games only)."""
    s = series_games(career, ids)
    s = s[s.team == team]
    rows = []
    for label, x in (("Deciders", s[s.decider]), ("Dead rubbers", s[s.dead]), ("Other live games", s[~s.decider & ~s.dead])):
        rows.append(dict(situation=label, **record(x)))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# 35-36 · Tests: innings by innings, follow-on and declarations
# --------------------------------------------------------------------------- #


def innings_by_number(career, ids) -> pd.DataFrame:
    """Runs per wicket, average total and run rate in the 1st, 2nd, 3rd and 4th innings (multi-day games)."""
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)]
    m = career.matches[career.matches.match_id.isin(ids)]
    multi = m[m.format.map(KIND) == "multi"].match_id
    inn = inn[inn.match_id.isin(multi)]
    rows = []
    for no in (1, 2, 3, 4):
        x = inn[inn.innings_no == no]
        if x.empty:
            continue
        rows.append(dict(innings=no, innings_played=len(x), runs_per_wicket=average(x.runs.sum(), x.wickets.sum()),
                         average_total=x.runs.mean(), run_rate=x.runs.sum() / max(x.balls.sum(), 1) * 6,
                         all_out_pct=x.all_out.mean() * 100))
    return pd.DataFrame(rows, columns=["innings", "innings_played", "runs_per_wicket", "average_total", "run_rate",
                                       "all_out_pct"])


def follow_on_and_declarations(career, ids, team: str = "") -> pd.DataFrame:
    """Results when a side enforced the follow-on, and when a side declared (by innings)."""
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)].sort_values(["match_id", "innings_no"])
    g = games(career, ids).set_index(["match_id", "team"]).outcome
    rows = []
    for mid, x in inn.groupby("match_id"):
        order = list(x.team)
        if len(order) >= 3 and order[1] == order[2]:  # the side batting second batted again straight away
            enforcer = order[0]
            if not team or team == enforcer:
                rows.append(("Enforced the follow-on", g.get((mid, enforcer), "NR")))
            if not team or team == order[1]:
                rows.append(("Made to follow on", g.get((mid, order[1]), "NR")))
        for r in x[x.declared].itertuples():
            if not team or team == r.team:
                label = {1: "Declared in the 1st innings", 2: "Declared in the 2nd innings",
                         3: "Declared in the 3rd innings"}.get(r.innings_no, "Declared in the 4th innings")
                rows.append((label, g.get((mid, r.team), "NR")))
    d = pd.DataFrame(rows, columns=["situation", "outcome"])
    out = []
    for label, x in d.groupby("situation", sort=False):
        c = x.outcome.value_counts()
        n = len(x)
        out.append(dict(situation=label, times=n, won=int(c.get("W", 0)), drawn=int(c.get("D", 0)),
                        lost=int(c.get("L", 0)), win_pct=win_pct(int(c.get("W", 0)), int(c.get("L", 0)), int(c.get("D", 0)))))
    return pd.DataFrame(out, columns=["situation", "times", "won", "drawn", "lost", "win_pct"])


# --------------------------------------------------------------------------- #
# 52 · what is this score worth?
# --------------------------------------------------------------------------- #

BAND = {"t20": 10, "one": 20, "multi": 40}


def score_chances(career, ids, score: int, team: str = "") -> dict:
    """With a first-innings score near `score` (within a band either side): how
    often the side that batted first and made it won, and how often the side
    that kept them to it and chased (bowled first) won.  Ties, no-results (and,
    in one-innings games, nothing else) are left out, so in limited-overs cricket
    the two add up to 100%.  Multi-day games show won/drawn/lost for each side.
    With a team: only that team's games on each side."""
    g = games(career, ids)
    if g.empty:
        return dict(band=0, n=0)
    kind = "multi" if is_multi(g) else g.kind.mode().iloc[0]
    band = BAND[kind]
    near = g[(g.first_score - score).abs() <= band]
    first = near[near.batted_first]
    second = near[near.batted_second]
    if team:
        first, second = first[first.team == team], second[second.team == team]
    a, b = record(first), record(second)
    return dict(band=band, kind=kind, low=score - band, high=score + band, batting_first=a, bowling_first=b,
                matches=int(near.match_id.nunique()))


# --------------------------------------------------------------------------- #
# 58 · qualification scenarios
# --------------------------------------------------------------------------- #


def has_knockouts(career, event: str) -> bool:
    """Does this competition end in knockouts (so there's something to qualify for)?
    Yes if any season here had one; otherwise as the game plays it (ccstats/shapes.py), and a limited-overs league the site doesn't know has them."""
    from .shapes import known
    from .tables import LIMITED
    m = career.matches[career.matches.event == event]
    if m.empty or m.knockout.any():
        return bool(len(m))
    game = known(event, m.competition.iloc[0])
    return game.knockouts if game else bool(m.format.isin(list(LIMITED)).all() and m.competition.iloc[0] not in ("Test", "ODI", "T20I"))


def qualification_defaults(career, event: str, season: str) -> dict:
    """A league's shape (ccstats/shapes.py) for the stage being played: league games per team, places that go through
    from each group, how many of the best next-placed sides also go through (`extra`: the Blast's two best thirds), the
    number of its tables, and the names of this stage and of the group stage that follows ("" when it's the groups, and when the knockouts follow)."""
    from .shapes import seconds, shape, split, way
    m = career.matches[(career.matches.event == event) & (career.matches.season == season) & ~career.matches.knockout]
    s = shape(career, event, season)
    tables = split(career, m)
    if len(m) and seconds(m).any():
        now = [g for g in tables if g.stage]
        w = way(now[0].stage) or (0, len(now), max(len(g.members) for g in now) - 1, 2 if len(now) > 1 else 4)
        return dict(games=w[2], places=w[3], extra=0, groups=len(now), stage=now[0].stage, onto="")
    sizes = [len(g.members) for g in tables] or [0]
    per = pd.concat([m.home, m.away]).value_counts()
    whole = sorted(sizes) == sorted([*s.sizes, *([s.plate] if s.plate else [])])
    # (more sides or games than the shape says: this season is bigger than the one it comes from)
    games = max(s.games, int(per.max()) if len(per) else 0)
    places = s.places if whole or not s.sizes else min(s.places, max(max(sizes), max(s.sizes)) - 1)
    return dict(games=games, places=max(places, 1), extra=s.extra if len(tables) > 1 else 0, groups=len(tables) or 1, stage="", onto=s.second)


def qualification(career, event: str, season: str, games: int, places: int) -> pd.DataFrame:
    """Where every team stands in the race for the `places` qualifying spots of
    each group, with `games` league games each: through, out, or what they need.
    Ties on points could still go either way on net run rate, so 'through' and
    'out' are only given when points alone settle it. The stage being played: a World Cup's Super Eight once it has begun."""
    from .shapes import PLATE, is_second, knocked, over, split
    from .tables import BILATERAL, points_rule
    m = career.matches[(career.matches.event == event) & (career.matches.season == season)]
    race = position_race(career, m.match_id)
    if race.empty or m.competition.iloc[0] in BILATERAL:
        return pd.DataFrame(columns=["group", "position", "team", "played", "points", "left", "max_points", "status", "need"])
    _, pts = points_rule(m.competition.iloc[0], m.format.iloc[0])
    win = pts.get("win", 1) if pts else 1
    most = pts.get("bonus_win", win) if pts else 1          # (the most one game can bring: 7 in the Ranji Trophy, for a win by an innings or ten wickets)
    last = race[race["round"] == race.groupby("group")["round"].transform("max")]
    rows, asked = [], games
    done, on = over(career, event, season), knocked(m)
    if on:       # (who is in the knockouts went through, however many points; not when other places are asked for)
        d = qualification_defaults(career, event, season)
        on = on if places in (d["places"], d["places"] + bool(d["extra"])) and len(on) >= d["places"] * d["groups"] + d["extra"] else set()
    size = {g.label: len(g.members) for g in split(career, m[~m.knockout])}
    for grp, g in last.groupby("group", sort=False):
        if is_second(grp) != is_second(last.group.iloc[0]):
            continue
        games = size[grp] - 1 if grp == PLATE else asked       # (the smaller plate group plays fewer games)
        g = g.sort_values("position", kind="stable")
        cut_rate = None
        if len(g) > places:
            q = g.iloc[places - 1]  # the team in the last qualifying place now
            cut_rate = q.points / q.played if q.played else 0
        for r in g.itertuples():
            left_ = 0 if done else max(games - r.played, 0)
            mx = r.points + left_ * most
            others = g[g.team != r.team]
            can_catch = int((others.points + (games - others.played).clip(lower=0) * most >= r.points).sum())
            ahead_for_sure = int((others.points > mx).sum())
            finished = done or bool((g.played >= games).all())  # every game played, or the season over: the table is final
            if finished:
                status, need = ("Through", "") if (r.team in on if on and grp != PLATE else r.position <= places) else ("Out", "")
            elif len(g) <= places or can_catch < places:
                status, need = "Through", ""
            elif ahead_for_sure >= places:
                status, need = "Out", ""
            else:
                status = "Alive"
                cut = cut_rate * games if cut_rate is not None else r.points
                wins = int(np.ceil(max(cut - r.points, 0) / win))
                need = "already on course" if left_ and not wins else (f"about {wins} win{'s' if wins != 1 else ''} from {left_}" if wins <= left_ else
                        ("a win" if left_ == 1 else f"all {left_} wins") + " and help from others") if left_ else "needs others to slip up"
            rows.append(dict(group=grp, position=int(r.position), team=r.team, played=int(r.played), points=r.points,
                             left=left_, max_points=mx, status=status, need=need))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- chase comfort (your request of 1 December)
LAST_OVER = {"The Hundred": 5}      # balls in the last "over": the Hundred's sets are 5 balls; 6 everywhere else
COMFORT = 30                        # five overs (30 balls) or more to spare is a comfortable chase


def chase_comfort(career, ids) -> pd.DataFrame:
    """Every team's winning chases in one-day and T20 cricket: how many, the average balls to spare and wickets in hand,
    how many came in the last over (or the Hundred's last five balls) and how many with five overs or more to spare.
    The balls to spare are the format's full allowance less the balls the chase took; a chase cut short by rain is
    left out (the cards don't print its shortened overs), as is a tie won in a super over (a tie, not a chase won)."""
    from .loader import QUOTA
    m = career.matches[career.matches.match_id.isin(pd.Index(ids))]
    m = m[m.format.isin(QUOTA) & (m.result_type == "win") & m.margin_wickets.notna() & ~m.rain.astype(bool)]
    cols = ["team", "chases", "balls_spare", "wickets_in_hand", "last_over", "comfortable", "avg_balls_spare",
            "avg_wickets_in_hand"]
    if m.empty:
        return pd.DataFrame(columns=cols)
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)].set_index(["match_id", "team"])
    rows = []
    for r in m.itertuples():
        balls = inn.balls.get((r.match_id, r.winner))
        if balls is None or pd.isna(balls):
            continue
        spare = QUOTA[r.format] - int(balls)
        rows.append(dict(team=r.winner, spare=spare, wkts=int(r.margin_wickets),
                         last=spare <= LAST_OVER.get(r.format, 6), comfy=spare >= COMFORT))
    if not rows:
        return pd.DataFrame(columns=cols)
    d = pd.DataFrame(rows)
    g = d.groupby("team").agg(chases=("spare", "size"), balls_spare=("spare", "sum"), wickets_in_hand=("wkts", "sum"),
                              last_over=("last", "sum"), comfortable=("comfy", "sum")).reset_index()
    g["avg_balls_spare"] = g.balls_spare / g.chases
    g["avg_wickets_in_hand"] = g.wickets_in_hand / g.chases
    for c in ("chases", "balls_spare", "wickets_in_hand", "last_over", "comfortable"):
        g[c] = g[c].astype(int)
    return g[cols].sort_values(["avg_balls_spare", "chases", "team"], ascending=[False, False, True], kind="stable") \
        .reset_index(drop=True)

"""The selection review (stage 5, your answers of 26 November), a tab on My team: every XI the team picked, straight
from the scorecards, competition by competition.

- Dropped after a good score: 50+ in Tests and one-day games, 40+ in T20s, or 4+ wickets in a match (5+ in a
  multi-day game), then not in the side for the team's next match in that competition.
- Kept through a poor run: 5 innings in a row under 15 (under 10 in T20s), or 5 bowling matches in a row without a
  wicket, and still picked for the next match.
- How often the side changes: players in who weren't in the previous match's XI, per match, against the other teams in
  the same competition."""

from __future__ import annotations

import pandas as pd

from .bygroup import rows_of
from .stats import KIND, in_named_eleven, named_eleven, often, on_usual

GOOD_RUNS = {"multi": 50, "one": 50, "t20": 40}
GOOD_WKTS = {"multi": 5, "one": 4, "t20": 4}
POOR_RUNS = {"multi": 15, "one": 15, "t20": 10}
RUN = 5


def _xis(career, ids, team: str) -> list[tuple[str, pd.Timestamp, set]]:
    """The team's XI in each of these matches, in the order played: (match_id, date, players)."""
    ids = ids if isinstance(ids, (pd.Series, tuple, frozenset)) else tuple(ids)
    m = pd.concat([rows_of(career, career.matches, side, team, ids) for side in ("home", "away")]).sort_values(["date", "match_id"])
    bat, by = named_eleven(career, rows_of(career, career.batting, "team", team, ids)), {}
    for mid, p in zip(bat.match_id.tolist(), bat.player.tolist()):
        by.setdefault(mid, set()).add(p)
    return [(mid, d, by[mid]) for mid, d in zip(m.match_id, m.date) if mid in by]


def changes(career, ids, team: str) -> float | None:
    """Average players brought in per match (against the previous match's XI)."""
    xis = _xis(career, ids, team)
    if len(xis) < 2:
        return None
    return sum(len(b[2] - a[2]) for a, b in zip(xis, xis[1:])) / (len(xis) - 1)


def review(career, team: str, section: str) -> dict:
    m = career.matches[career.matches.section == section]
    kind = KIND.get(m.format.iloc[0], "one") if len(m) else "one"
    xis = _xis(career, m.match_id, team)
    out: dict = dict(section=section, dropped=[], kept=[], changes=None, others=None, matches=len(xis))
    if len(xis) < 2:
        return out
    order = {mid: i for i, (mid, _, _) in enumerate(xis)}
    bat, bowl = (rows_of(career, t, "team", team, m.match_id) for t in (career.batting, career.bowling))
    bat, bowl = bat[bat.match_id.isin(order)], bowl[bowl.match_id.isin(order)]
    runs = bat.groupby(["match_id", "player"]).runs.max()          # their best innings in the match
    wkts = bowl.groupby(["match_id", "player"]).wickets.sum()
    # dropped straight after a good score
    for i, (mid, d, xi) in enumerate(xis[:-1]):
        nxt_mid, nxt_d, nxt = xis[i + 1]
        for p in sorted(xi - nxt):
            r, w = int(runs.get((mid, p), 0)), int(wkts.get((mid, p), 0))
            if r >= GOOD_RUNS[kind] or w >= GOOD_WKTS[kind]:
                what = f"{r} runs" if r >= GOOD_RUNS[kind] else f"{w} wickets"
                if r >= GOOD_RUNS[kind] and w >= GOOD_WKTS[kind]:
                    what = f"{r} runs and {w} wickets"
                out["dropped"].append(dict(player=p, did=what, date=d, match_id=mid, left_out=nxt_d, next_id=nxt_mid))
    # kept through a poor run: the run's last innings (or match), and he played the next match
    did = bat[bat.did_bat.astype(bool)].assign(o=lambda x: x.match_id.map(order)).sort_values(["o", "innings_no"])
    for p, g in did.groupby("player"):
        low = 0
        runs_so_far: list[int] = []
        for r in g.itertuples():
            if not r.out and r.runs < POOR_RUNS[kind]:                # (a small score unbeaten is no failure, and ends no poor run either)
                continue
            runs_so_far.append(int(r.runs))
            low = low + 1 if r.runs < POOR_RUNS[kind] else 0
            if low == RUN and r.o + 1 < len(xis) and p in xis[r.o + 1][2]:
                scores = runs_so_far[-RUN:]                           # the run itself, innings by innings
                out["kept"].append(dict(player=p, did=f"out {often(RUN)} in a row for under {POOR_RUNS[kind]} ({', '.join(map(str, scores))})",
                                        date=xis[r.o][1], match_id=r.match_id, kept_for=xis[r.o + 1][1], next_id=xis[r.o + 1][0]))
    bw = bowl.assign(o=lambda x: x.match_id.map(order)).groupby(["player", "o"]).wickets.sum().reset_index().sort_values("o", kind="stable")
    for p, g in bw.groupby("player"):
        dry = 0
        for r in g.itertuples():
            dry = dry + 1 if r.wickets == 0 else 0
            if dry == RUN and r.o + 1 < len(xis) and p in xis[r.o + 1][2]:
                out["kept"].append(dict(player=p, did=f"{RUN} bowling matches in a row without a wicket", date=xis[r.o][1],
                                        match_id=xis[r.o][0], kept_for=xis[r.o + 1][1], next_id=xis[r.o + 1][0]))
    out["dropped"].sort(key=lambda x: x["date"], reverse=True)
    out["kept"].sort(key=lambda x: x["date"], reverse=True)
    out["changes"] = changes(career, m.match_id, team)
    teams = sorted((set(m.home) | set(m.away)) - {team})
    others = [c for c in (changes(career, m.match_id, t) for t in teams) if c is not None]
    out["others"] = sum(others) / len(others) if others else None
    return out


# --------------------------------------------------------------------------- recalls (round 8, idea 24)
RECALL_GAP = 3       # the side's games missed before coming back counts as a recall
RECALL_GAMES = 3     # their first games back, set against their usual


def _recalls(career) -> pd.DataFrame:
    """Every recall in the career: a player back in a side after missing RECALL_GAP or more of its games in a
    competition, with their batting in their first RECALL_GAMES games back (runs, outs) and everywhere else for that
    side there (the usual). One row per recall."""
    from .records import by_played
    cols = ["team", "section", "player", "match_id", "missed", "back_runs", "back_outs", "back_inns", "usual_runs",
            "usual_outs", "usual_inns", "back_wkts", "back_conceded", "back_games", "usual_wkts", "usual_games"]
    m = career.matches
    b = career.batting
    if b.empty:
        return pd.DataFrame(columns=cols)
    order = by_played(career, m[["match_id"]].copy()).match_id.tolist()
    pos = {mid: i for i, mid in enumerate(order)}
    sec = m.set_index("match_id").section
    xi = b[["match_id", "team", "player"]].drop_duplicates().assign(section=lambda d: d.match_id.map(sec),
                                                                   o=lambda d: d.match_id.map(pos))
    # the side's own games in each competition, numbered in the order played
    games = xi[["team", "section", "match_id", "o"]].drop_duplicates(["team", "match_id"]).sort_values("o", kind="stable")
    # (a match whose card names only the side's bowlers, given up before it batted, says who played for some and nothing of the others: nobody missed it)
    full = in_named_eleven(career, games)
    games["named"] = 1 if full is None else full.astype(int)
    games["n"] = games.groupby(["team", "section"]).named.cumsum()
    xi = xi.merge(games[["team", "match_id", "n", "named"]], on=["team", "match_id"]).sort_values(["team", "section", "player", "o"])
    g = xi.groupby(["team", "section", "player"])
    xi["missed"] = (xi.n - xi.named - g.n.shift(1)).fillna(-1).astype(int)
    xi["k"] = g.cumcount()
    back = xi[xi.missed >= RECALL_GAP]
    if back.empty:
        return pd.DataFrame(columns=cols)
    bat = b[b.did_bat].groupby(["match_id", "team", "player"]).agg(runs=("runs", "sum"), outs=("out", "sum"),
                                                                   inns=("runs", "size"))
    bowl = career.bowling.groupby(["match_id", "team", "player"]).agg(wkts=("wickets", "sum"), conceded=("runs", "sum"))
    xi = xi.join(bat, on=["match_id", "team", "player"]).join(bowl, on=["match_id", "team", "player"]).fillna(
        {"runs": 0, "outs": 0, "inns": 0, "wkts": 0, "conceded": 0})
    # each appearance's recall (the latest one in its run of appearances) and how many games after it, all at once:
    # the first RECALL_GAMES games back are those 0 to RECALL_GAMES - 1 after it
    keys = ["team", "section", "player"]
    xi["rid"] = (xi.missed >= RECALL_GAP).cumsum().where(xi.missed >= RECALL_GAP)
    xi["rid"] = xi.groupby(keys).rid.ffill()
    xi["after"] = xi.k - xi.groupby(["rid"]).k.transform("min")
    first = xi[xi.rid.notna() & (xi.after < RECALL_GAMES)]
    agg = first.groupby("rid").agg(back_runs=("runs", "sum"), back_outs=("outs", "sum"), back_inns=("inns", "sum"),
                                   back_wkts=("wkts", "sum"), back_conceded=("conceded", "sum"),
                                   back_games=("match_id", "size"))
    tot = xi.assign(games=1).groupby(keys)[["runs", "outs", "inns", "wkts", "games"]].sum()
    d = xi[xi.missed >= RECALL_GAP][keys + ["match_id", "missed", "rid"]].join(agg, on="rid").join(tot, on=keys)
    d["usual_runs"] = d.runs - d.back_runs
    d["usual_outs"] = d.outs - d.back_outs
    d["usual_inns"] = d.inns - d.back_inns
    d["usual_wkts"] = d.wkts - d.back_wkts
    d["usual_games"] = d.games - d.back_games
    for c in cols[4:]:
        d[c] = d[c].astype(int)
    return d[cols].reset_index(drop=True)


def recalls(career) -> pd.DataFrame:
    """_recalls, kept with the career until its matches change."""
    from .keep import on_career
    return on_career(career, ("recalls",), lambda: _recalls(career)).copy()


def recall_line(career) -> str:
    """The career's line: batters brought back average X in their first games back against Y usually."""
    d = recalls(career)
    d = d[(d.back_inns > 0) & (d.usual_outs > 0)]
    if d.back_outs.sum() == 0 or len(d) < 10:
        return ""
    back = d.back_runs.sum() / d.back_outs.sum()
    usual = d.usual_runs.sum() / d.usual_outs.sum()
    diff = (back - usual) / usual * 100
    return (f"Across the career, {len(d):,} batters brought back after missing {RECALL_GAP} or more of their side's "
            f"games averaged {back:.1f} in their first {RECALL_GAMES} games back, against {usual:.1f} usually "
            f"({on_usual(diff)}).")

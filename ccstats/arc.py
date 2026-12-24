"""Career arc (stage 5, your answers of 26 November): how players usually develop season by season of their career in
one competition, and each player against that usual curve.

The measure is the breakouts' one: runs above average per innings batting, runs saved per innings bowling, each season
against that season's own average (so a high-scoring year doesn't flatter everyone). A season counts for a player when
they have `LEAST` innings in it.

The usual curve is worked out the fair way, from each player's change between one season and their next (not from the
level of the players still playing in their 5th season, which would only show the ones good enough to last): the
average change from the 1st season to the 2nd, the 2nd to the 3rd, and so on, added up from 0 at the 1st season. A
step needs `MIN_PLAYERS` players behind it, or the curve stops there.

A player already there in the competition's first season may have played for years before it, so their "1st season"
isn't known. They get a curve of their own: players there from the start, counted by seasons since then. A player
who first appears later is measured against the curve of new players."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import KIND, Scope, player_tables

LEAST = 5            # innings in a season for it to count
MIN_PLAYERS = 3      # players behind a step of the curve
MARGIN = {"bat": {"t20": 2.5, "one": 4.0, "multi": 5.0}, "bowl": {"t20": 2.0, "one": 3.0, "multi": 4.0}}   # ahead/behind
JOBS = (("bat", "runs_above_average"), ("bowl", "runs_saved"))


def seasons(career, section: str) -> pd.DataFrame:
    """One row per player, job and season played here: n (their 1st, 2nd... season here), innings, value per innings,
    whether they were there from the start, and their teams that season."""
    m = career.matches[career.matches.section == section]
    cols = ["player", "job", "season", "n", "innings", "value", "from_start", "teams"]
    if m.empty:
        return pd.DataFrame(columns=cols)
    order = sorted(m.season.unique())
    rows = []
    for s in order:
        b, w, _, _ = player_tables(career, Scope(sections=[section], seasons=[s]))
        for job, col, t in (("bat", "runs_above_average", b), ("bowl", "runs_saved", w)):
            t = t[t.innings > 0]
            rows.append(pd.DataFrame({"player": t.player, "job": job, "season": s, "innings": t.innings.astype(int),
                                      "value": t[col] / t.innings, "teams": t.teams}))
    d = pd.concat(rows, ignore_index=True)
    # seasons a player appeared in at all (batting or bowling), counted 1, 2, 3...
    seen = d[["player", "season"]].drop_duplicates().sort_values(["player", "season"])
    seen["n"] = seen.groupby("player").cumcount() + 1
    first = seen.groupby("player").season.min()
    d = d.merge(seen, on=["player", "season"])
    d["from_start"] = d.player.map(first) == order[0]
    return d[cols].sort_values(["player", "job", "n"]).reset_index(drop=True)


def curve(per: pd.DataFrame, job: str, from_start: bool, least: int = LEAST) -> pd.DataFrame:
    """The usual change since the 1st season, season by season: n, change (0 at n=1), players (behind the step to n)."""
    q = per[(per.job == job) & (per.from_start == from_start) & (per.innings >= least)]
    steps = []
    theirs: dict = {}                    # {a player: {their 1st, 2nd ... season: (what it was worth, innings)}}
    for p, n, v, inns in zip(q.player.tolist(), q.n.tolist(), q.value.tolist(), q.innings.tolist()):
        theirs.setdefault(p, {})[n] = (v, inns)
    for p in sorted(theirs):
        g = theirs[p]
        for n, (v, inns) in g.items():
            if n + 1 in g:
                w, more = g[n + 1]
                steps.append((n, w - v, 2 / (1 / inns + 1 / more)))   # weighted by both seasons' innings
    out = [dict(n=1, change=0.0, players=int(q[q.n == 1].player.nunique()))]
    if steps:
        s = pd.DataFrame(steps, columns=["n", "change", "w"])
        level = 0.0
        for n in range(1, int(s.n.max()) + 1):
            g = s[s.n == n]
            if len(g) < MIN_PLAYERS:
                break
            level += float(np.average(g.change, weights=g.w))
            out.append(dict(n=n + 1, change=level, players=len(g)))
    return pd.DataFrame(out)


def verdicts(career, section: str, per: pd.DataFrame | None = None, least: int = LEAST) -> pd.DataFrame:
    """Each player with two or more counted seasons in a job, against the usual curve: from their first counted season
    to their latest, their own change and the usual change over the same seasons (ahead, on or behind it)."""
    per = seasons(career, section) if per is None else per
    cols = ["player", "job", "from_start", "first_n", "last_n", "seasons", "own", "usual", "diff", "verdict", "teams",
            "last_season", "last_value"]
    m = career.matches[career.matches.section == section]
    several = "cut" in per                # (several competitions together: togetherwhole.arc_seasons says what's clear for each player)
    if per.empty or (m.empty and not several):
        return pd.DataFrame(columns=cols)
    kind = None if several else KIND.get(m.format.iloc[0], "one")
    curves = {(job, fs): dict(zip(c.n.tolist(), c.change.tolist())) for job, _ in JOBS for fs in (True, False) for c in (curve(per, job, fs, least),)}
    rows = []
    q = per[per.innings >= least].sort_values(["player", "job", "n"], kind="stable")
    theirs: dict = {}
    for p, job, *x in zip(*(q[c].tolist() for c in ("player", "job", "n", "value", "from_start", "teams", "season")), q.cut.tolist() if several else [None] * len(q)):
        theirs.setdefault((p, job), []).append(x)
    for (p, job), g in theirs.items():                 # (each of their seasons: n, value, from_start, teams, season, cut)
        if len(g) < 2:
            continue
        fs = bool(g[0][2])
        c = curves[(job, fs)]
        k, last = int(g[0][0]), int(g[-1][0])
        top = int(max(c))
        if k >= top:                        # the usual curve doesn't reach past their first counted season
            continue
        upto = min(last, top)               # beyond the curve's end, compared up to where it stops
        own = float([x[1] for x in g if x[0] <= upto][-1] - g[0][1])
        usual = float(c[upto] - c[k])
        diff = own - usual
        cut = float(np.mean([x[5] for x in g])) if several else MARGIN[job][kind]
        rows.append((p, job, fs, k, upto, len(g), own, usual, diff,
                     "ahead" if diff >= cut else "behind" if diff <= -cut else "on", g[-1][3], g[-1][4], float(g[-1][1])))
    return pd.DataFrame(rows, columns=cols).sort_values("diff", ascending=False).reset_index(drop=True)


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def sentence(r, section: str, several: bool = False) -> str:
    """One player's arc in words: "Batting in Tests: 6.2 more runs above average an innings in their 4th season here than in their 1st;
    players usually gain 2.1 over the same seasons, so ahead of the usual curve." `several`: competitions counted together, where a figure
    is a share of a usual innings."""
    what, bat = ("Batting", True) if r.job == "bat" else ("Bowling", False)
    size = (lambda v: f"{abs(round(v))}%") if several else (lambda v: f"{abs(v):.1f}")
    level = lambda v: round(v, 0 if several else 1) == 0                             # noqa: E731
    more = "more" if r.own > 0 else "fewer" if not several else "less"
    unit = f"of a usual innings {'above average' if bat else 'saved'}" if several else f"runs {'above average' if bat else 'saved'} an innings"
    moved = (f"the same {'share ' if several else ''}{unit}" if level(r.own) else f"{size(r.own)} {more} {unit}")
    than = "as" if level(r.own) else "than"
    when = (f"in their {ordinal(r.last_n)} season here {than} in their {ordinal(r.first_n)}" if not r.from_start else
            f"in the {ordinal(r.last_n)} season of this career here {than} in the {ordinal(r.first_n)} (they were already playing when it began)")
    usual = "stay level" if level(r.usual) else f"{'gain' if r.usual > 0 else 'lose'} {size(r.usual)}"
    word = {"ahead": "ahead of the usual curve", "on": "on the usual curve", "behind": "behind the usual curve"}[r.verdict]
    return f"{what} in {section}: {moved} {when}; players usually {usual} over the same seasons, so {word}."

"""Team X-ray (round 9, N4; the owner's pick of 23 December): every job in a side ranked against every other side's, so the
one that needs a new player shows, and not only "batting" or "bowling".

The jobs are ccstats/jobs.py's: the openers, no. 3, nos. 4–5, nos. 6–7 and the tail; the new ball, first change and the
rest. A batting job is judged on the average, and in one-day and T20 cricket on the strike rate too; a bowling job on the
average and the economy. The place counts both together, in runs: what the job is worth to the side against the usual
side's, a wicket at what one is worth there (batorball.COST). Checked on the owner's save (last two seasons, T20Is): the
openers the fastest of all 12, the nos. 4–5 the slowest."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import jobs as J
from .batorball import COST
from .stats import KIND

SIDE_MIN = 8         # matches in the period for a side to be compared
SIDE_FEW = 3         # and when fewer than four sides have that many
SEASONS = 2          # the last seasons it opens on
WEAK = 2 / 3         # a place in the last third is a weak job


def periods(career, section: str) -> tuple[list[str], list[str]]:
    """(every season here, the latest first; the last SEASONS, which it opens on)."""
    m = career.matches[career.matches.section == section]
    s = sorted(map(str, m.season.unique()), reverse=True)
    return s, s[:SEASONS]


def table(career, ids) -> pd.DataFrame:
    """One row per side and job: team, job, side ("bat"/"bowl"), average, rate (strike rate or economy), worth (runs a match
    against the usual side), place, of, average_place, rate_place, innings, matches. Only sides with enough matches."""
    cols = ["team", "job", "side", "average", "rate", "worth", "place", "of", "average_place", "rate_place", "innings", "matches"]
    ids = set(ids)
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return pd.DataFrame(columns=cols)
    kind = KIND.get(m.format.mode().iloc[0], "one")
    played = pd.concat([m.home, m.away]).value_counts()
    sides = set(played[played >= SIDE_MIN].index)
    if len(sides) < 4:
        sides = set(played[played >= SIDE_FEW].index)
    if len(sides) < 2:
        return pd.DataFrame(columns=cols)
    b, w = J.batting(career, ids), J.bowling(career, ids)
    b, w = b[b.team.isin(sides)], w[w.team.isin(sides)]
    rows = []
    for side, d, out in (("bat", b, "out"), ("bowl", w, "wickets")):
        g = d.assign(_o=d[out].astype(int)).groupby(["job", "team"]).agg(r=("runs", "sum"), b=("balls", "sum"), o=("_o", "sum"), innings=("runs", "size")).reset_index()
        for job, x in g.groupby("job"):
            x = x.assign(n=x.team.map(played))
            R, B, O = x.r.sum(), x.b.sum(), x.o.sum()
            if not B or not O:
                continue
            sign = 1 if side == "bat" else -1
            if kind == "multi":
                worth = sign * (x.r - x.o * R / O) / x.n
            else:
                worth = sign * ((x.r - x.b * R / B) - (x.o - x.b * O / B) * COST[kind]) / x.n
            avg, rate = x.r / x.o.replace(0, np.nan), x.r / x.b.replace(0, np.nan) * (100 if side == "bat" else 6)
            up = side == "bat"
            x = x.assign(job=job, side=side, average=avg, rate=rate, worth=worth, matches=x.n, of=len(x),
                         place=worth.round(6).rank(ascending=False, method="min").astype(int),
                         average_place=avg.round(4).rank(ascending=not up, method="min"), rate_place=rate.round(4).rank(ascending=not up, method="min"))
            rows.append(x)
    if not rows:
        return pd.DataFrame(columns=cols)
    d = pd.concat(rows, ignore_index=True)
    d["_j"] = d.job.map({j: i for i, j in enumerate(J.JOBS)})
    d = d.sort_values(["_j", "place", "team"]).reset_index(drop=True)
    d.attrs.update(kind=kind, sides=len(sides))
    return d[cols]


def who(career, ids, team: str, job: str, top: int = 3) -> list[dict]:
    """Who has done a job for the side in these matches, the most used first: {player, innings, average, rate}."""
    d = J.batting(career, ids) if J.SIDE[job] == "bat" else J.bowling(career, ids)
    d = d[(d.team == team) & (d.job == job)]
    out = []
    for p, g in d.groupby("player"):
        o = int(g.out.sum()) if J.SIDE[job] == "bat" else int(g.wickets.sum())
        balls, runs = int(g.balls.sum()), int(g.runs.sum())
        out.append(dict(player=p, innings=len(g), average=runs / o if o else None,
                        rate=runs / balls * (100 if J.SIDE[job] == "bat" else 6) if balls else None))
    return sorted(out, key=lambda r: (-r["innings"], r["player"]))[:top]


def verdict(d: pd.DataFrame, team: str) -> dict:
    """{weakest, strongest (rows as dicts, or None), weak: [jobs in the last third]} for a side."""
    x = d[d.team == team]
    if x.empty:
        return dict(weakest=None, strongest=None, weak=[])
    x = x.assign(_r=x.place / x.of)
    worst, best = x.sort_values(["_r", "worth"], ascending=[False, True]).iloc[0], x.sort_values(["_r", "worth"], ascending=[True, False]).iloc[0]
    return dict(weakest=worst.to_dict(), strongest=best.to_dict(), weak=[r.job for r in x.itertuples() if r.place / r.of > WEAK])

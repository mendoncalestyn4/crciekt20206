"""How far each player is from their next landmark in a competition (the owner's pick of 22 December, 13D): every 500 runs
or every 50 wickets, and about how many innings away that is at what's to be expected of them in each (ahead.innings: this
season's rate with their own usual mixed in, as every projection goes by; for somebody who hasn't played there this season
their whole record in it, with fewer than SETTLED innings the missing ones counted at the usual rate there, so one big game
doesn't promise too much). Only players who have played there in the last year of the competition."""

from __future__ import annotations

import math

import pandas as pd

from .ahead import innings

EVERY = {"runs": 500, "wickets": 50}
SETTLED = 10        # innings before a player's own rate stands alone
COLS = ["player", "team", "total", "innings", "start", "landmark", "need", "inns", "last"]


def next_landmarks(career, ids, what: str) -> pd.DataFrame:
    """One row a player: the total, the innings it took, the landmark behind (`start`) and the next one, how many more
    they need, and the innings that should take. Most first; equal totals by the fewer innings, then by name."""
    ids = set(ids)
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return pd.DataFrame(columns=COLS)
    date = m.set_index("match_id").date
    if what == "runs":
        t = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat.astype(bool)]
        t = t.assign(v=t.runs)
    else:
        t = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
        t = t.assign(v=t.wickets)
    if t.empty:
        return pd.DataFrame(columns=COLS)
    t = t.assign(date=t.match_id.map(date)).sort_values(["date", "match_id"], kind="stable")
    g = t.groupby("player")
    # (their last game there may be one they neither batted nor bowled in)
    seen = career.batting[career.batting.match_id.isin(ids)]
    last = seen.assign(date=seen.match_id.map(date)).groupby("player").date.max()
    d = pd.DataFrame(dict(team=g.team.last(), total=g.v.sum(), innings=g.size())).reset_index()
    d["last"] = d.player.map(last)
    d = d[(d["last"] >= m.date.max() - pd.Timedelta(days=365)) & (d.total > 0)]
    step = EVERY[what]
    d["start"] = (d.total // step * step).astype(int)
    d["landmark"] = d.start + step
    d["need"] = (d.landmark - d.total).astype(int)
    usual = float(t.v.sum()) / len(t)
    more = (SETTLED - d.innings).clip(lower=0)
    now = d.player.map(innings(career, list(m.section.unique()), what))
    rate = now.where(now > 0, (d.total + more * usual) / (d.innings + more))
    d["inns"] = [math.ceil(round(n / r, 9)) for n, r in zip(d.need, rate)]
    d["total"] = d.total.astype(int)
    return d.sort_values(["total", "innings", "player"], ascending=[False, True, True])[COLS].reset_index(drop=True)

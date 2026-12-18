"""Milestone races (round 8, idea 20; the owner's pick of 18 December): two or more players closing on the same
landmark in the same competition, and who gets there first at their usual pace ("Race to 15,000 Test runs: M Gates
14,770 v M Armstrong 13,338").

A landmark is a round thousand of runs (from 1,000) or a round fifty of wickets (from 50), and a rare one here: fewer
than RARE players have reached it in this competition so far (1,000 County Championship runs is no race; 15,000 Test
runs is). A player is in a race when they've played here in the last year of this competition and are within
RACE_WITHIN of the landmark; a race needs two or more, and its best placed RUNNERS are named. The pace is their runs (or wickets) a match over their last PACE_GAMES matches here, so "about 4 more
matches" is at the rate they're going now."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

RACE_WITHIN = 0.15     # within 15% of the landmark
PACE_GAMES = 20        # the matches their pace is worked out from
CLOSE_GAMES = 3        # a race is close when its first two need this many matches or fewer
RARE = 5               # a landmark fewer than this many players have reached here
RUNNERS = 3            # the runners named
STEP = {"runs": 1000, "wickets": 50}
UNIT = {"runs": "runs", "wickets": "wickets"}


def _tallies(career, ids) -> dict[str, pd.DataFrame]:
    """{what: one row per player: total, matches, pace (a match, recent), team (latest), last (date)}."""
    m = career.matches[career.matches.match_id.isin(set(ids))]
    date = m.set_index("match_id").date
    b = career.batting[career.batting.match_id.isin(set(ids))]
    w = career.bowling[career.bowling.match_id.isin(set(ids))]
    per_bat = b.groupby(["player", "match_id"]).agg(v=("runs", "sum"), team=("team", "first")).reset_index()
    per_bowl = w.groupby(["player", "match_id"]).agg(v=("wickets", "sum"), team=("team", "first")).reset_index()
    out = {}
    for what, per in (("runs", per_bat), ("wickets", per_bowl)):
        if per.empty:
            out[what] = pd.DataFrame(columns=["player", "total", "matches", "pace", "team", "last"])
            continue
        per = per.assign(date=per.match_id.map(date)).sort_values(["player", "date", "match_id"])
        g = per.groupby("player")
        recent = g.tail(PACE_GAMES).groupby("player").v.mean()
        out[what] = pd.DataFrame(dict(total=g.v.sum(), matches=g.size(), pace=recent, team=g.team.last(),
                                      last=g.date.max())).reset_index()
    return out


def races(career, ids, label: str = "") -> pd.DataFrame:
    """Every race here: what (runs / wickets), landmark, and its runners best placed first (player, team, total,
    need, games: matches needed at their pace), leader (the one there first at their pace), close (the first two
    within CLOSE_GAMES matches). `label`: the competition's name for the words ("Test", "IPL")."""
    cols = ["what", "landmark", "runners", "leader", "close", "text"]
    m = career.matches[career.matches.match_id.isin(set(ids))]
    if m.empty:
        return pd.DataFrame(columns=cols)
    recent = m.date.max() - pd.Timedelta(days=365)
    rows = []
    for what, every in _tallies(career, ids).items():
        t = every[(every["last"] >= recent) & (every.total > 0)]
        if t.empty:
            continue
        nxt = ((t.total // STEP[what]) + 1) * STEP[what]
        t = t.assign(landmark=nxt.astype(int), need=(nxt - t.total).astype(int))
        t = t[(t.need <= RACE_WITHIN * t.landmark) & (t.landmark >= STEP[what])]
        for lm, g in t.groupby("landmark"):
            if len(g) < 2 or int((every.total >= lm).sum()) >= RARE:
                continue
            g = g.assign(games=[math.ceil(n / p) if p and p > 0 else np.inf for n, p in zip(g.need, g.pace)])
            g = g.sort_values(["games", "need"]).head(RUNNERS).reset_index(drop=True)
            first, second = g.iloc[0], g.iloc[1]
            close = bool(np.isfinite(second.games) and second.games <= CLOSE_GAMES)
            name = f"{int(lm):,} {(label + ' ') if label else ''}{UNIT[what]}"
            runners = " v ".join(f"{r.player} {int(r.total):,}" for r in g.itertuples())
            pace = "; ".join(f"{r.player} about {int(r.games)} more match{'es' if r.games != 1 else ''}"
                             if np.isfinite(r.games) else f"{r.player} no recent {UNIT[what]}" for r in g.itertuples())
            rows.append(dict(what=what, landmark=int(lm), leader=first.player, close=close,
                             runners=[dict(player=r.player, team=r.team, total=int(r.total), need=int(r.need),
                                           games=None if not np.isfinite(r.games) else int(r.games))
                                      for r in g.itertuples()],
                             text=f"Race to {name}: {runners}. At their usual pace ({pace}), {first.player} gets there "
                                  "first."))
    d = pd.DataFrame(rows, columns=cols)
    if d.empty:
        return d
    d["_n"] = d.runners.map(lambda r: r[0]["games"] if r[0]["games"] is not None else 10 ** 6)
    return d.sort_values(["_n", "landmark"], ascending=[True, False]).drop(columns="_n").reset_index(drop=True)


def won_now(career, ids, match_id: str, label: str = "") -> list[str]:
    """Races won in one match: a player passes a landmark here while another active player was within RACE_WITHIN of
    it before the match. ['M Gates wins the race to 15,000 Test runs (M Armstrong is on 13,950)']."""
    m = career.matches[career.matches.match_id.isin(set(ids))].sort_values(["date", "match_id"])
    order = list(m.match_id)
    if match_id not in order:
        return []
    upto = order[:order.index(match_id) + 1]
    before = _tallies(career, upto[:-1])
    after = _tallies(career, upto)
    day = m.set_index("match_id").date[match_id]
    out = []
    for what in ("runs", "wickets"):
        a = after[what].set_index("player").total
        b = before[what].set_index("player")
        for p in a.index:
            was = int(b.total.get(p, 0)) if p in b.index else 0
            now = int(a[p])
            lm = ((was // STEP[what]) + 1) * STEP[what]
            if not (was < lm <= now) or int((b.total >= lm).sum()) >= RARE:
                continue
            rivals = b[(b.index != p) & (b["last"] >= day - pd.Timedelta(days=365))
                       & (b.total < lm) & (b.total >= (1 - RACE_WITHIN) * lm)]
            if len(rivals):
                r = rivals.sort_values("total", ascending=False).iloc[0]
                out.append(f"{p} wins the race to {lm:,} {(label + ' ') if label else ''}{UNIT[what]} "
                           f"({r.name} is on {int(r.total):,})")
    return out

"""Milestone races (round 8, idea 20; the owner's pick of 18 December): two or more players closing on the same
landmark in the same competition, and who gets there first at their usual pace ("Race to 15,000 Test runs: M Gates
14,770 v M Armstrong 13,338").

A landmark is a round thousand of runs (from 1,000) or a round fifty of wickets (from 50), and a rare one here: fewer
than RARE players have reached it in this competition so far (1,000 County Championship runs is no race; 15,000 Test
runs is). A player is in a race when they've played here in the last year of this competition and are within
RACE_WITHIN of the landmark; a race needs two or more, and its best placed RUNNERS are named. "About 4 more matches" is by what to
expect of them in each match of their side (ahead.rates, as every projection: this season's rate with their own usual mixed in, and how
often they're picked); for somebody who hasn't played here this season, their runs (or wickets) a match over their last PACE_GAMES
matches here. For a side with a schedule, the match of it they'd get there in is said too."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

RACE_WITHIN = 0.15     # within 15% of the landmark
PACE_GAMES = 20        # the matches the pace of somebody who hasn't played here this season is worked out from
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


def races(career, ids, label: str = "", ups: dict | None = None) -> pd.DataFrame:
    """Every race here: what (runs / wickets), landmark, and its runners best placed first (player, team, total,
    need, games: matches needed at their pace, when: the match of their side's schedule that is, "" without one), leader (the one there
    first at their pace), close (the first two within CLOSE_GAMES matches). `label`: the competition's name for the words ("Test", "IPL");
    `ups`: the matches still to come in your schedule (ahead.schedules)."""
    from . import ahead as AH
    cols = ["what", "landmark", "runners", "leader", "close", "text"]
    m = career.matches[career.matches.match_id.isin(set(ids))]
    if m.empty:
        return pd.DataFrame(columns=cols)
    recent = m.date.max() - pd.Timedelta(days=365)
    sec = m.section.iloc[0] if m.section.nunique() == 1 else None
    now = AH.rates(career, sec).set_index(["player", "team"]) if sec else None
    rows = []
    for what, every in _tallies(career, ids).items():
        t = every[(every["last"] >= recent) & (every.total > 0)]
        if t.empty:
            continue
        if now is not None:
            each = now[f"{what}_each"].reindex(pd.MultiIndex.from_frame(t[["player", "team"]])).to_numpy()
            t = t.assign(pace=np.where(np.nan_to_num(each) > 0, each, t.pace))
        nxt = ((t.total // STEP[what]) + 1) * STEP[what]
        t = t.assign(landmark=nxt.astype(int), need=(nxt - t.total).astype(int))
        t = t[(t.need <= RACE_WITHIN * t.landmark) & (t.landmark >= STEP[what])]
        for lm, g in t.groupby("landmark"):
            if len(g) < 2 or int((every.total >= lm).sum()) >= RARE:
                continue
            g = g.assign(games=[math.ceil(round(n / p, 6)) if p and p > 0 else np.inf for n, p in zip(g.need, g.pace)])
            g = g.sort_values(["games", "need"]).head(RUNNERS).reset_index(drop=True)
            first, second = g.iloc[0], g.iloc[1]
            close = bool(np.isfinite(second.games) and second.games <= CLOSE_GAMES)
            level = bool(np.isfinite(first.games)) and first.games == second.games          # (47 wickets each and "about 1 more match" for both: nobody gets there first, 30 December)
            name = f"{int(lm):,} {(label + ' ') if label else ''}{UNIT[what]}"
            runners = " v ".join(f"{r.player} {int(r.total):,}" for r in g.itertuples())
            pace = "; ".join(f"{r.player} about {int(r.games)} more match{'es' if r.games != 1 else ''}"
                             if np.isfinite(r.games) else f"{r.player} no recent {UNIT[what]}" for r in g.itertuples())
            rows.append(dict(what=what, landmark=int(lm), leader="" if level else first.player, close=close,
                             runners=[dict(player=r.player, team=r.team, total=int(r.total), need=int(r.need),
                                           games=None if not np.isfinite(r.games) else int(r.games),
                                           when=AH.when_said(AH.when(career, ups, r.team, r.player, [sec], what, r.need)) if sec else "")
                                      for r in g.itertuples()],
                             text=f"Race to {name}: {runners}. At their usual pace ({pace}), "
                                  + ("there's nothing between them." if level else f"{first.player} gets there first.")))
    d = pd.DataFrame(rows, columns=cols)
    if d.empty:
        return d
    d["_n"] = d.runners.map(lambda r: r[0]["games"] if r[0]["games"] is not None else 10 ** 6)
    return d.sort_values(["_n", "landmark"], ascending=[True, False]).drop(columns="_n").reset_index(drop=True)


def won_now(career, ids, match_id: str, label: str = "") -> list[str]:
    """Races won in one match: a player passes a landmark here while another active player was within RACE_WITHIN of
    it before the match. ['M Gates wins the race to 15,000 Test runs (M Armstrong is on 13,950)']."""
    return won_in(career, ids, [match_id], label)[match_id]


def won_in(career, ids, which, label: str = "") -> dict[str, list[str]]:
    """The races won in each of these matches (won_now), everybody's sums gone through once for them all: a batch of 233 new matches asked for them 233 times over
    (24 December)."""
    m = career.matches[career.matches.match_id.isin(set(ids))].sort_values(["date", "match_id"])
    at, day = {x: i for i, x in enumerate(m.match_id)}, dict(zip(m.match_id, m.date))
    out: dict[str, list[str]] = {x: [] for x in which}
    for what, t in (("runs", career.batting), ("wickets", career.bowling)):
        per = t[t.match_id.isin(at)].groupby(["player", "match_id"])[what].sum().reset_index(name="v")
        if per.empty:
            continue
        per = per.assign(o=per.match_id.map(at).astype(int)).sort_values(["player", "o"])
        per["now"] = per.groupby("player").v.cumsum()
        here = per[per.match_id.isin([x for x in out if x in at])]
        for mid, p, v, now, o in zip(*(here[c].tolist() for c in ("match_id", "player", "v", "now", "o"))):
            was = int(now - v)
            lm = ((was // STEP[what]) + 1) * STEP[what]
            if not (was < lm <= int(now)):
                continue
            # (few get here: where everybody stood before this match)
            before = per[per.o < o]
            g = before.assign(date=before.match_id.map(day)).groupby("player")
            b = pd.DataFrame(dict(total=g.v.sum(), last=g.date.max()))
            if int((b.total >= lm).sum()) >= RARE:
                continue
            rivals = b[(b.index != p) & (b["last"] >= day[mid] - pd.Timedelta(days=365)) & (b.total < lm) & (b.total >= (1 - RACE_WITHIN) * lm)]
            if len(rivals):
                r = rivals.sort_values("total", ascending=False, kind="stable").iloc[0]
                out[mid].append(f"{p} wins the race to {lm:,} {(label + ' ') if label else ''}{UNIT[what]} "
                                f"({r.name} is on {int(r.total):,})")
    return out

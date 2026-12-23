"""What usually happens next after a slump, or after a purple patch (round 9, B2; the owner's pick of 23 December): every
one in the career's history of a competition, and what the same batter's next ten innings brought, so nobody is dropped (or
picked) on ten innings alone.

A batter's usual is their average over everything before their last ten innings. A slump: those ten averaged under 60% of
it; a purple patch: over 150% of it. Only batters who usually bat in the top seven, and only once they have 20 innings
behind those ten. Two never share an innings: the next is looked for after this one's ten. Checked on the owner's save:
264 slumps in Tests, the next ten innings 91% of the usual."""

from __future__ import annotations

import numpy as np
import pandas as pd

LAST = 10            # innings that make the slump, and that are then looked at
BEFORE = 20          # innings before them that say what's usual
REGULAR = 40         # innings here before a batter's history is read
SLUMP, PATCH = 0.60, 1.50
BACK = 0.85          # "back to normal": the next ten at this share of the usual or more
MIN_KNOWN = 10       # slumps before anything is said
STAY = 80            # % of their usual in the next ten from which staying with a player is the thing to do
STILL = 365          # days since their last innings here: still playing


def _ordered(career, ids) -> pd.DataFrame:
    from .records import by_played
    b = career.batting
    b = b[b.match_id.isin(set(ids)) & b.did_bat]
    return by_played(career, b.sort_values("innings_no", kind="stable"))


def _avg(runs, outs) -> float:
    return runs / max(outs, 1)


def history(career, ids) -> pd.DataFrame:
    """Every slump and purple patch with ten innings after it: player, kind ("slump"/"patch"), usual, then, after
    (averages), share (after ÷ usual), depth (then ÷ usual)."""
    rows = []
    for p, g in _ordered(career, ids).groupby("player", sort=False):
        if len(g) < REGULAR or g.position.median() > 7:
            continue
        r = np.concatenate([[0], np.cumsum(g.runs.to_numpy(float))])
        o = np.concatenate([[0], np.cumsum(g.out.to_numpy(bool).astype(float))])
        i, n = BEFORE + LAST, len(g)
        while i + LAST <= n:
            usual = _avg(r[i - LAST], o[i - LAST])
            then = _avg(r[i] - r[i - LAST], o[i] - o[i - LAST])
            after = _avg(r[i + LAST] - r[i], o[i + LAST] - o[i])
            if usual > 0 and (then < SLUMP * usual or then > PATCH * usual):
                rows.append(dict(player=p, kind="slump" if then < SLUMP * usual else "patch", usual=usual, then=then,
                                 after=after, share=after / usual, depth=then / usual))
                i += LAST
            else:
                i += 1
    return pd.DataFrame(rows, columns=["player", "kind", "usual", "then", "after", "share", "depth"])


def usual_next(d: pd.DataFrame, kind: str = "slump") -> dict | None:
    """What came next after every one of them: {n, share (the middle one, %), back, part, still (% of them)}; None with
    fewer than MIN_KNOWN. For a patch: still = 150% again, back = back within 115% of the usual or under."""
    q = d[d.kind == kind]
    if len(q) < MIN_KNOWN:
        return None
    s = q.share
    if kind == "slump":
        back, still = float((s >= BACK).mean()), float((s < SLUMP).mean())
    else:
        back, still = float((s <= 1.15).mean()), float((s > PATCH).mean())
    return dict(n=len(q), share=float(s.median() * 100), back=back * 100, still=still * 100, part=max(0.0, 100 - back * 100 - still * 100))


def now(career, ids, players=None) -> pd.DataFrame:
    """Who is in one now, of those still playing here (an innings in the last STILL days): player, team, kind, usual, then
    (their last ten), depth, innings; the deepest slump first. `players`: only these."""
    rows = []
    b = _ordered(career, ids)
    when = b.match_id.map(career.matches.set_index("match_id").date)
    last = when.groupby(b.player).max()
    b = b[b.player.isin(set(last[last >= career.matches.date.max() - pd.Timedelta(days=STILL)].index))]
    if players is not None:
        b = b[b.player.isin(set(players))]
    for p, g in b.groupby("player", sort=False):
        if len(g) < BEFORE + LAST or g.position.median() > 7:
            continue
        old, ten = g.iloc[:-LAST], g.iloc[-LAST:]
        usual, then = _avg(old.runs.sum(), old.out.sum()), _avg(ten.runs.sum(), ten.out.sum())
        if usual <= 0 or SLUMP * usual <= then <= PATCH * usual:
            continue
        rows.append(dict(player=p, team=g.team.iloc[-1], kind="slump" if then < SLUMP * usual else "patch", usual=float(usual),
                         then=float(then), depth=float(then / usual), innings=len(g), last_match=str(g.match_id.iloc[-1])))
    d = pd.DataFrame(rows, columns=["player", "team", "kind", "usual", "then", "depth", "innings", "last_match"])
    return d.sort_values(["depth", "player"]).reset_index(drop=True)


def advice(nx: dict | None) -> str:
    """What to do about a slump, by what has usually followed one ("" when nothing is known)."""
    if not nx:
        return ""
    return "So stay with a proven player for ten more." if nx["share"] >= STAY else "So a slump here usually lasts: think about a change."


def line(nx: dict | None, what: str) -> str:
    """"After 264 slumps like this in Tests, the next 10 innings were 91% of the batter's usual: 56% were back to normal,
    15% were still in it." ("" when there haven't been enough to say.) `what`: the competition's name."""
    if not nx:
        return ""
    return (f"After {nx['n']} slumps like this in {what}, the next {LAST} innings were {nx['share']:.0f}% of the batter's "
            f"usual: {nx['back']:.0f}% were back to normal, {nx['still']:.0f}% were still in it.")

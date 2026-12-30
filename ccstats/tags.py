"""What kind of batter and bowler a player is (the owner's request of 15 December: "each bowler and batsman in the
player card to have a tag about how they are"), beyond the role tags (analysis.role_labels): each tag with the one
line that earned it, from their own innings and spells in the competitions picked. A tag needs enough games to mean
something (5 innings or spells; 10 wickets for the wicket tags)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bygroup import got_out, of_player
from .keep import on_career
from .stats import begun_in

MIN = 5            # innings (or spells) before a tag is given
MIN_WKTS = 10      # wickets before a wicket tag is given
FINISHER = 5       # chases seen home (stats.finished_chase) for the Finisher tag


def player_tags(career, ids, player: str, kind: str, job: str = "both") -> list[dict]:
    """[{tag, why}] for this player in these matches (kind: multi / one / t20). `job`: what they're in a side for
    (ccstats/whatfor.py): a bowler ("bowl") gets bowling tags only, a batter ("bat") batting ones."""
    out: list[dict] = []
    b = of_player(career, "batting", player, ids, only="did_bat")
    if len(b) >= MIN and job != "bowl":
        n = len(b)
        good = 25 if kind == "multi" else 20
        steady = (b.runs >= good).mean()
        if steady >= 0.6:
            out.append(dict(tag="Consistent", why=f"{steady:.0%} of their {n} innings reached {good}"))
        low, big = ((b.runs < 10) & b.out.astype(bool)).mean(), (b.runs >= 50).mean()
        if low >= 0.3 and big >= 0.15:
            out.append(dict(tag="Boom or bust", why=f"out for single figures in {low:.0%} of innings, 50 or more in {big:.0%}"))
        fifties, hundreds = int(((b.runs >= 50) & (b.runs < 100)).sum()), int((b.runs >= 100).sum())
        if fifties + hundreds >= 5 and hundreds / (fifties + hundreds) >= 0.4:
            out.append(dict(tag="Converts", why=f"{hundreds} of their {fifties + hundreds} fifties went on to a hundred"))
        if kind != "multi":
            i = begun_in(career)
            inn = on_career(career, ("batted_first_at",), lambda: {(m, n): f == True for m, n, f in zip(i.match_id.tolist(), i.innings_no.tolist(), i.batting_first.tolist())})   # noqa: E712
            first = np.array([inn.get(k, False) for k in zip(b.match_id.tolist(), b.innings_no.tolist())], dtype=bool)
            a1, a2 = _avg(b[first]), _avg(b[~first])
            if (first.sum() >= 4 and (~first).sum() >= 4 and a1 and a2 and a2 >= 1.25 * a1):
                out.append(dict(tag="Chaser", why=f"averages {a2:.1f} chasing against {a1:.1f} batting first"))
            # round 8, idea 13: chases seen home with real runs of their own
            from .stats import FINISH_RUNS, finished_chase
            done = int(finished_chase(career, b).sum())
            if done >= FINISHER:
                out.append(dict(tag="Finisher", why=f"saw {done} won chases home, not out at the end with "
                                                    f"{FINISH_RUNS[kind]} or more"))
        # round 8, idea 4: strike rotation against the regulars here (from ROTATION_MIN balls that weren't 4s or 6s)
        rot = _rotation_tag(career, ids, player)
        if rot:
            out.append(rot)
    me = _in_order(career, player, ids)
    if len(me) >= MIN and job != "bat":
        opened = (me.order <= 2).mean()
        if opened >= 0.6:
            out.append(dict(tag="New-ball bowler", why=f"opened the bowling in {opened:.0%} of their {len(me)} spells"))
        elif opened <= 0.2:
            out.append(dict(tag="Comes on later", why=f"opened the bowling in only {opened:.0%} of their {len(me)} spells" if opened else f"never opened the bowling in their {len(me)} spells"))
        got = got_out(career, player, ids)
        if len(got) >= MIN_WKTS:
            top, tail = (got.position <= 3).mean(), (got.position >= 8).mean()
            if top >= 0.45:
                out.append(dict(tag="Top-order hunter", why=f"{top:.0%} of the {len(got)} wickets the scorecards name them for were nos. 1 to 3"))
            elif tail >= 0.45:
                out.append(dict(tag="Cleans up the tail", why=f"{tail:.0%} of their {len(got)} wickets were nos. 8 to 11"))
        if getattr(career, "fow", None) is not None:
            from .breakers import broken
            br = broken(career, ids)
            mine = br[br.bowler == player] if len(br) else br
            games = me.match_id.nunique()
            if len(mine) >= 3 and len(mine) / games >= 0.2:
                out.append(dict(tag="Partnership breaker", why=f"ended {len(mine)} stands of 50 or more in {games} matches"))
    return out


def _in_order(career, player: str, ids) -> pd.DataFrame:
    """A bowler's spells in these matches with `order`: whether they were the 1st, 2nd, 3rd ... to come on in the innings."""
    from .bygroup import rows_of
    from .keep import on_career

    def make():
        w = career.bowling[career.bowling.balls > 0]
        return w.assign(order=w.groupby(["match_id", "innings_no"]).cumcount() + 1)
    return rows_of(career, on_career(career, ("spells_in_order",), make), "player", player, ids)


def _rotation_tag(career, ids, player: str) -> dict | None:
    """'Busy runner' for the top quarter of the regulars here by strike rotation (runs per 100 balls that weren't
    fours or sixes), 'Stuck between boundaries' for the bottom quarter; regulars have ROTATION_MIN such balls."""
    from .keep import ids_key, on_career
    from .stats import ROTATION_MIN

    def everybody():       # (once for these matches: every player's page here is set beside it)
        b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
        d = pd.DataFrame(dict(player=b.player, ob=(b.balls - b.fours - b.sixes).clip(lower=0),
                              orr=(b.runs - 4 * b.fours - 6 * b.sixes).clip(lower=0))).groupby("player").sum()
        return d[d.ob >= ROTATION_MIN]
    d = on_career(career, ("rotation_of_the_regulars", ids_key(ids)), everybody)
    if player not in d.index or len(d) < 8:
        return None
    rot = d.orr / d.ob * 100
    me, hi, lo = rot[player], rot.quantile(0.75), rot.quantile(0.25)
    if me >= hi:
        return dict(tag="Busy runner", why=f"{me:.0f} runs per 100 balls that weren't fours or sixes, in the top quarter "
                                           f"of the {len(d)} regulars here (usual {rot.median():.0f})")
    if me <= lo:
        return dict(tag="Stuck between boundaries", why=f"{me:.0f} runs per 100 balls that weren't fours or sixes, in the "
                                                        f"bottom quarter of the {len(d)} regulars here (usual {rot.median():.0f})")
    return None


def _avg(b: pd.DataFrame) -> float | None:
    outs = int(b.out.sum())
    return float(b.runs.sum() / outs) if outs else None

"""What kind of batter and bowler a player is (the owner's request of 15 December: "each bowler and batsman in the
player card to have a tag about how they are"), beyond the role tags (analysis.role_labels): each tag with the one
line that earned it, from their own innings and spells in the competitions picked. A tag needs enough games to mean
something (5 innings or spells; 10 wickets for the wicket tags)."""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN = 5            # innings (or spells) before a tag is given
MIN_WKTS = 10      # wickets before a wicket tag is given


def player_tags(career, ids, player: str, kind: str) -> list[dict]:
    """[{tag, why}] for this player in these matches (kind: multi / one / t20)."""
    ids = set(ids)
    out: list[dict] = []
    b = career.batting[career.batting.match_id.isin(ids) & (career.batting.player == player) & career.batting.did_bat]
    if len(b) >= MIN:
        n = len(b)
        good = 25 if kind == "multi" else 20
        steady = (b.runs >= good).mean()
        if steady >= 0.6:
            out.append(dict(tag="Consistent", why=f"{steady:.0%} of their {n} innings reached {good}"))
        low, big = (b.runs < 10).mean(), (b.runs >= 50).mean()
        if low >= 0.3 and big >= 0.15:
            out.append(dict(tag="Boom or bust", why=f"single figures in {low:.0%} of innings, 50 or more in {big:.0%}"))
        fifties, hundreds = int(((b.runs >= 50) & (b.runs < 100)).sum()), int((b.runs >= 100).sum())
        if fifties + hundreds >= 5 and hundreds / (fifties + hundreds) >= 0.4:
            out.append(dict(tag="Converts", why=f"{hundreds} of their {fifties + hundreds} fifties went on to a hundred"))
        if kind != "multi":
            inn = career.innings.set_index(["match_id", "innings_no"]).batting_first
            first = inn.reindex(pd.MultiIndex.from_frame(b[["match_id", "innings_no"]])).fillna(False).astype(bool).to_numpy()
            a1, a2 = _avg(b[first]), _avg(b[~first])
            if (first.sum() >= 4 and (~first).sum() >= 4 and a1 and a2 and a2 >= 1.25 * a1):
                out.append(dict(tag="Chaser", why=f"averages {a2:.1f} chasing against {a1:.1f} batting first"))
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
    w = w.assign(order=w.groupby(["match_id", "innings_no"]).cumcount() + 1)
    me = w[w.player == player]
    if len(me) >= MIN:
        opened = (me.order <= 2).mean()
        if opened >= 0.6:
            out.append(dict(tag="New-ball bowler", why=f"opened the bowling in {opened:.0%} of their {len(me)} spells"))
        elif opened <= 0.2:
            out.append(dict(tag="Comes on later", why=f"opened the bowling in only {opened:.0%} of their {len(me)} spells"))
        got = career.batting[career.batting.match_id.isin(ids) & career.batting.out & (career.batting.bowler == player)]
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


def _avg(b: pd.DataFrame) -> float | None:
    outs = int(b.out.sum())
    return float(b.runs.sum() / outs) if outs else None

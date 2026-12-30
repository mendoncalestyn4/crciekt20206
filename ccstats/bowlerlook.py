"""A bowler's picked charts, the sums (the owner's picks of 30 December: 61E to 61H, 62A, 62D, 70A, 70B; the words are server/bowlerlook.py's).

"The usual bowler" of a competition: what a wicket cost, the runs an over and the ways the wickets came are everybody's bowling there, as everywhere on the site; the wickets an
innings, and how often one brings two or more, are those of the innings by players in a side to bowl (whatfor.who), or a batter's odd over would make every bowler look good. Several
competitions together: each of the bowler's innings beside its own competition's usual, then added up."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import whatfor as WF
from .batterlook import beyond_chance
from .form import LAST, table as going
from .keep import each_section, ids_key, matches_of, on_career

WAYS = ("caught", "bowled", "lbw", "stumped")
MOST = 5                  # one wicket or more, two or more … five or more
ENOUGH = 400              # innings bowled in a season (or any pick of matches) before they have a usual of their own
SEASON = 40               # wickets in a season of a competition before that season has a usual cost of its own
PLACES = (("top", 1, 3), ("middle", 4, 7), ("tail", 8, 11))


def every(career, section: str) -> pd.DataFrame:
    """Every innings bowled in a competition: match_id, player, balls, runs, wickets, and whether the player is in a side to bowl there."""
    def make():
        w = career.bowling
        w = w[w.match_id.isin(set(matches_of(career, section))) & (w.balls > 0)][["match_id", "player", "balls", "runs", "wickets"]]
        return w.assign(real=w.player.isin(WF.who(career, section, "bowl"))).reset_index(drop=True)
    return on_career(career, ("every_spell", section), make)


def taken(career, section: str) -> pd.DataFrame:
    """Every wicket a bowler got in a competition: match_id, bowler, how_out, position."""
    def make():
        b = career.batting
        b = b[b.match_id.isin(set(matches_of(career, section))) & b.out.astype(bool) & b.bowler.fillna("").ne("")]
        return b[["match_id", "bowler", "how_out", "position"]].reset_index(drop=True)
    return on_career(career, ("every_wicket", section), make)


def usual(career, section: str, ids=None) -> dict:
    """The usual bowler of a competition (or of those of its matches in `ids`, when they hold enough bowling): average, economy, wickets (an innings), reach (the share of innings with
    one or more, two or more …) and ways (the share of the wickets that came each way)."""
    def make():
        d, k = every(career, section), taken(career, section)
        if ids is not None:
            some = set(ids)
            now = d[d.match_id.isin(some)]
            if len(now) >= ENOUGH:
                d, k = now, k[k.match_id.isin(some)]
        real = d[d.real] if d.real.any() else d
        w, n = real.wickets.to_numpy(), max(len(real), 1)
        kinds = k.how_out.value_counts()
        return dict(average=float(d.runs.sum() / d.wickets.sum()) if d.wickets.sum() else None, economy=float(d.runs.sum() / d.balls.sum() * 6) if len(d) else None,
                    wickets=float(w.sum() / n), reach=[float((w >= i).sum() / n) for i in range(1, MOST + 1)], ways={h: float(v / len(k)) for h, v in kinds.items()})
    return on_career(career, ("usual_bowler", section, None if ids is None else ids_key(ids)), make)


def _spread(d: pd.DataFrame, of: dict, what: str, by: str) -> float | None:
    """What `of` ({competition: figures}) comes to for these innings, each innings by its own competition, weighted by its `by` (by its balls when there are none of those)."""
    w = d[by].to_numpy(dtype=float) if by != "one" else np.ones(len(d))
    w = w if w.sum() > 0 else d.balls.to_numpy(dtype=float)
    v = np.array([np.nan if (x := of.get(s, {}).get(what)) is None else x for s in d.section], dtype=float)
    ok = ~np.isnan(v) & (w > 0)
    return float((v[ok] * w[ok]).sum() / w[ok].sum()) if ok.any() else None


def figures(d: pd.DataFrame) -> dict:
    """Wickets an innings, runs a wicket (None without one) and runs an over of these innings bowled."""
    r, w, b = float(d.runs.sum()), float(d.wickets.sum()), float(d.balls.sum())
    return dict(wickets=w / len(d) if len(d) else None, average=r / w if w else None, economy=r / b * 6 if b else None)


def beside(d: pd.DataFrame, of: dict) -> dict:
    """The same three figures as `of` ({competition: figures}) would have them for these innings: as many innings, as many wickets and as many balls in each competition."""
    return dict(wickets=_spread(d, of, "wickets", "one"), average=_spread(d, of, "average", "wickets"), economy=_spread(d, of, "economy", "balls"))


def usuals(career, secs, ids=None) -> dict:
    """{competition: its usual bowler}, from the matches on the page (`ids`) where they hold enough bowling."""
    return {s: usual(career, s, some) for s, some in each_section(career, secs, ids)}


# --------------------------------------------------------------------------- 61E · now against their usual
def now(career, secs, player: str, spells: pd.DataFrame, ids=None) -> dict:
    """The last five innings bowled beside everything shown and beside the usual bowler, and how far from their own usual they are (form.py's rule, which goes by the wickets)."""
    five = spells.tail(LAST)
    whole = figures(spells)
    own = {s: {k: whole[k] if v is None else v for k, v in figures(g).items()} for s, g in spells.groupby("section")}
    # (how much wickets come and go is everybody's in these matches, as for the arrows: from this bowler's own matches alone it was another figure, and another word: 30 December)
    here = ids if ids is not None else [i for s in secs for i in matches_of(career, s)]
    z = going(career, here, "bowl", players=[player]).get(player) if len(spells) > LAST else None
    return dict(five=five, n=len(spells), now=figures(five), own=beside(five, own) if len(spells) > LAST else None, usual=beside(five, usuals(career, secs, ids)), z=z)


# --------------------------------------------------------------------------- 61G · what kind of spell was it?
def kinds(career, secs, spells: pd.DataFrame, ids=None) -> pd.DataFrame:
    """Each innings bowled with `need` (the wickets that are more than the usual innings brings in its competition), `up` (their wickets less that) and `cost` (runs an over ÷ the usual)."""
    us = usuals(career, secs, ids)
    need = spells.section.map({s: int(np.floor(u["wickets"] + 1e-9)) + 1 for s, u in us.items()})
    econ = spells.runs / spells.balls * 6
    return spells.assign(need=need, up=spells.wickets - need, economy=econ, cost=econ / spells.section.map({s: u["economy"] or np.nan for s, u in us.items()}).astype(float))


# --------------------------------------------------------------------------- 61H · what a spell brings
def reach(career, secs, spells: pd.DataFrame, ids=None) -> list[dict]:
    us, w = usuals(career, secs, ids), spells.wickets.to_numpy()
    n, ten = len(w), w[-10:]
    out = []
    for i in range(1, MOST + 1):
        k = int((w >= i).sum())
        u = float(np.mean([us[s]["reach"][i - 1] for s in spells.section]))
        out.append(dict(at=i, n=k, share=k / n, usual=u, last=int((ten >= i).sum()), state=beyond_chance(k, n, u)))
    return out


# --------------------------------------------------------------------------- 62A and 62D · how they take wickets, and whose
def gone(career, secs, player: str, ids) -> pd.DataFrame:
    """The wickets the cards give to this bowler in these matches: section, how_out, position."""
    some = set(ids)
    return pd.concat([k[(k.bowler == player) & k.match_id.isin(some)].assign(section=s) for s in secs for k in [taken(career, s)]], ignore_index=True)


def ways(career, secs, mine: pd.DataFrame, ids=None) -> list[dict]:
    """How many came each way, beside the usual bowler's share: the four ways always, any other when it has happened."""
    us, n = usuals(career, secs, ids), len(mine)
    each = mine.section.value_counts()
    rows = []
    for w in [*WAYS, *[h for h in mine.how_out.value_counts().index if h not in WAYS]]:
        k = int((mine.how_out == w).sum())
        u = float(sum(us[s]["ways"].get(w, 0.0) * c for s, c in each.items()) / n)
        rows.append(dict(way=w, n=k, share=k / n, usual=u, state=beyond_chance(k, n, u)))
    return rows


def whose(mine: pd.DataFrame) -> dict:
    """{(part of the order, way): wickets}."""
    pos = mine.position.astype(float)
    part = np.select([pos <= 3, pos <= 7], ["top", "middle"], "tail")
    return pd.Series(1, index=mine.index).groupby([part, mine.how_out.to_numpy()]).sum().to_dict()


# --------------------------------------------------------------------------- 70A and 70B · season by season
def season_costs(career, section: str, label=None) -> dict:
    """{season: what a wicket cost everybody there in it} for the seasons with enough wickets; "" for the whole competition. `label`: {match: the season's name on the page}."""
    d = every(career, section)
    name = d.match_id.map(label if label is not None else career.matches.set_index("match_id").season)
    g = d.groupby(name.to_numpy())[["runs", "wickets"]].sum()
    g = g[g.wickets >= SEASON]
    whole = usual(career, section)["average"]
    return {**(g.runs / g.wickets).to_dict(), **({"": whole} if whole else {})}


def seasons(career, secs, spells: pd.DataFrame, label=None) -> list[dict]:
    """Each season they bowled in, oldest first: matches, wickets, what each cost, what one cost the usual bowler that season (as many in each competition), and their best innings."""
    cost = {s: season_costs(career, s, label) for s in secs}
    out = []
    for name, g in spells.groupby("season", sort=True):
        of = {s: dict(average=c.get(name, c.get(""))) for s, c in cost.items()}
        top = g.assign(_k=g.wickets * 1000 - g.runs).sort_values("_k", kind="stable").iloc[-1]
        f = figures(g)
        out.append(dict(season=str(name), matches=int(g.match_id.nunique()), innings=len(g), wickets=int(g.wickets.sum()), runs=int(g.runs.sum()), average=f["average"], economy=f["economy"],
                        usual=_spread(g, of, "average", "wickets"), best=dict(w=int(top.wickets), runs=int(top.runs), opp=top.opposition, id=str(top.match_id))))
    return out

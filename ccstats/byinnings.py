"""A player's figures innings by innings (asked for 31 October). In Tests and first-class cricket the match's 1st, 2nd,
3rd and 4th innings apart, the 4th split into chasing to win and batting to save the match; in one-day and T20 cricket
batting (or bowling) first against second. Each slot is set against the player's own other innings and against the
usual there, and settled before a best or weakest slot is named, so a handful of innings can't decide it.

The scorecards don't say how much time was left when the 4th innings began, so it's worked out from the overs: the
target against the overs left in a match of the competition's usual length (the length of its longest games). Needing
3 an over or more counts as batting to save; in the owner's saves sides chasing at that rate won about 1 in 9, and under
2 an over about 3 in 4. A side that got there was chasing, whatever the rate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .keep import ids_key, on_career
from .parser import balls_to_overs
from .players import SHRINK

SAVE_RATE = 3.0          # runs an over needed in the time left from which the 4th innings is batting to save
TEST_OVERS = 450         # five days of 90 overs
DAYS = (288, 384, 450)   # three, four and five days: the lengths a first-class match can have
LENGTH_FROM = 20         # four-innings games a competition needs before its own length is used
SMALL = 5                # fewer innings than this in a slot: "only a few", and never named the best or weakest
SAME = 10                # best and weakest within this many % of each other: about the same in every innings
ECON_SETTLE_BALLS = 60   # T20 economy: 10 overs at the usual rate added before comparing
MAIN_SHARE = 0.10        # a main bowler bowls a tenth of the innings' balls or more on average; the rest are part-timers

MULTI = ["1", "2", "3", "4c", "4s"]
LIMITED = ["1", "2"]
BAT_LABEL = {"1": "1st innings", "2": "2nd innings", "3": "3rd innings", "4c": "4th innings, chasing",
             "4s": "4th innings, batting to save"}
BOWL_LABEL = {**BAT_LABEL, "4c": "4th innings, defending a total", "4s": "4th innings, bowling to win"}
BAT_LABEL_LIMITED = {"1": "Batting first", "2": "Chasing"}
BOWL_LABEL_LIMITED = {"1": "Bowling first", "2": "Bowling second"}


def order(kind: str) -> list[str]:
    return MULTI if kind == "multi" else LIMITED


def label(kind: str, slot: str, bowling: bool) -> str:
    if kind == "multi":
        return (BOWL_LABEL if bowling else BAT_LABEL)[slot]
    return (BOWL_LABEL_LIMITED if bowling else BAT_LABEL_LIMITED)[slot]


def others(kind: str, slot: str) -> list[str]:
    """The player's other innings for a slot: in a Test the other three innings of the match (both kinds of 4th innings
    count as the 4th), in one-day cricket the other side."""
    if kind != "multi":
        return [s for s in LIMITED if s != slot]
    if slot in ("4c", "4s"):
        return ["1", "2", "3"]
    return [s for s in MULTI if s != slot]


def match_length(career, section: str) -> float:
    """The overs in a full match of this competition: its longest games (99th percentile) once it has 20 four-innings
    games. Before that, five days for a Test, and otherwise the shortest of three, four or five days that its longest
    game fits in (tour matches are often three-day games, the county and Ranji games four)."""
    m = career.matches[career.matches.section == section]
    inn = career.innings[career.innings.match_id.isin(m.match_id)]
    if inn.empty:
        return float(DAYS[1])
    by = inn.groupby("match_id")
    overs = by.balls.sum() / 6
    if int((by.innings_no.max() == 4).sum()) >= LENGTH_FROM:
        return float(overs.quantile(0.99))
    if m.format.mode().iloc[0] == "Test":
        return float(TEST_OVERS)
    return float(next((d for d in DAYS if overs.max() <= d), DAYS[-1]))


def slots(career, ids, kind: str) -> pd.DataFrame:
    """Every innings in these matches with its slot: match_id, innings_no, slot, and for a 4th innings the target, the
    overs left and the rate needed."""
    inn = career.innings[career.innings.match_id.isin(set(ids))]
    cols = ["match_id", "innings_no", "slot", "target", "left", "rate"]
    if kind != "multi":
        inn = inn[inn.innings_no.isin([1, 2])]
        return inn.assign(slot=inn.innings_no.astype(str), target=np.nan, left=np.nan, rate=np.nan)[cols]
    inn = inn[inn.innings_no.between(1, 4)]
    out = inn.assign(slot=inn.innings_no.astype(str), target=np.nan, left=np.nan, rate=np.nan)
    fourth = inn[inn.innings_no == 4].set_index("match_id")
    if fourth.empty:
        return out[cols]
    before = inn[(inn.innings_no < 4) & inn.match_id.isin(fourth.index)]
    own = before.team.values == fourth.team.reindex(before.match_id).values
    target = (before.runs.where(~own, 0).groupby(before.match_id).sum()
              - before.runs.where(own, 0).groupby(before.match_id).sum() + 1).reindex(fourth.index)
    used = (before.balls.groupby(before.match_id).sum() / 6).reindex(fourth.index)
    m = career.matches.set_index("match_id").reindex(fourth.index)
    length = m.section.map({s: match_length(career, s) for s in m.section.unique()})
    # never shorter than this match itself went (a longer knockout, say)
    length = np.maximum(length, (inn[inn.match_id.isin(fourth.index)].groupby("match_id").balls.sum() / 6).reindex(fourth.index))
    left = length - used
    rate = (target / left.where(left > 0)).fillna(np.inf)
    chase = (m.winner == fourth.team) | (rate < SAVE_RATE)
    is4 = out.innings_no == 4
    mids = out.loc[is4, "match_id"]
    out.loc[is4, "slot"] = np.where(chase.reindex(mids).values, "4c", "4s")
    out.loc[is4, "target"] = target.reindex(mids).values
    out.loc[is4, "left"] = left.reindex(mids).values
    out.loc[is4, "rate"] = rate.reindex(mids).values
    return out[cols]


def _avg(runs, outs):
    return runs / outs if outs else np.nan


def batting(career, ids, name: str, kind: str, sl: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row a slot the player batted in (in order): innings, not outs, runs, balls, high (text), average, strike
    rate, fifties, hundreds; their average and strike rate in their other innings; the usual average and strike rate
    for a batter at the positions they batted at in that slot; settled edge on the usual (for naming the best)."""
    def everybody():         # (once for these matches: every player's page is set beside the same usual)
        s = slots(career, ids, kind) if sl is None else sl
        b = career.batting[career.batting.match_id.isin(set(ids)) & career.batting.did_bat]
        b = b.merge(s[["match_id", "innings_no", "slot"]], on=["match_id", "innings_no"])
        pool = b.groupby(["slot", "position"]).agg(runs=("runs", "sum"), outs=("out", "sum"), balls=("balls", "sum"))
        return b, pool.runs / pool.outs.replace(0, np.nan), pool.runs / pool.balls.replace(0, np.nan) * 100
    b, pool_avg, pool_sr = on_career(career, ("batting_by_slot", ids_key(ids), kind), everybody)
    me = b[b.player == name]
    k = SHRINK[kind]
    rows = []
    for slot in order(kind):
        g = me[me.slot == slot]
        if g.empty:
            continue
        o = me[me.slot.isin(others(kind, slot))]
        n = g.position.value_counts()
        ua = pool_avg.reindex(pd.MultiIndex.from_product([[slot], n.index])).values
        us = pool_sr.reindex(pd.MultiIndex.from_product([[slot], n.index])).values
        w = n.values.astype(float)
        usual = np.nansum(ua * w) / w[~np.isnan(ua)].sum() if (~np.isnan(ua)).any() else np.nan
        usual_sr = np.nansum(us * w) / w[~np.isnan(us)].sum() if (~np.isnan(us)).any() else np.nan
        runs, outs, balls = int(g.runs.sum()), int(g.out.sum()), int(g.balls.sum())
        top = g.loc[g.assign(_k=g.runs * 2 + ~g.out.astype(bool))._k.idxmax()]
        settled = (runs + k * usual) / (outs + k) if np.isfinite(usual) else np.nan
        rows.append(dict(slot=slot, label=label(kind, slot, False), innings=len(g), not_outs=len(g) - outs, runs=runs,
                         balls=balls, high=f"{int(top.runs)}{'' if top.out else '*'}", average=_avg(runs, outs),
                         strike_rate=runs / balls * 100 if balls else np.nan,
                         fifties=int(((g.runs >= 50) & (g.runs < 100)).sum()), hundreds=int((g.runs >= 100).sum()),
                         other_innings=len(o), other_average=_avg(o.runs.sum(), o.out.sum()),
                         other_sr=o.runs.sum() / o.balls.sum() * 100 if o.balls.sum() else np.nan,
                         usual_average=usual, usual_sr=usual_sr,
                         edge=(settled - usual) / usual * 100 if np.isfinite(settled) and usual else np.nan))
    return _mark(pd.DataFrame(rows))


def spells(career, ids, sl: pd.DataFrame) -> pd.DataFrame:
    """Every spell in these matches with its slot; `order`, the order the bowler came on (the scorecard lists them that
    way: in the owner's saves an early first wicket went to the 1st or 2nd bowler listed 99-100% of the time); `share`,
    their share of the innings' balls; `main`, a bowler who bowls a tenth of the balls or more on average here (the
    rest are part-timers, left out of the usual)."""
    w = career.bowling[career.bowling.match_id.isin(set(ids))]
    w = w.assign(order=w.groupby(["match_id", "innings_no"]).cumcount() + 1)
    w = w[w.balls > 0].merge(sl[["match_id", "innings_no", "slot"]], on=["match_id", "innings_no"])
    balls = career.innings.set_index(["match_id", "innings_no"]).balls.replace(0, np.nan)
    w["share"] = w.balls.values / balls.reindex(pd.MultiIndex.from_frame(w[["match_id", "innings_no"]])).values
    w["main"] = w.player.map(w.groupby("player").share.mean() >= MAIN_SHARE).fillna(False).astype(bool)
    return w


def _figs(g: pd.DataFrame) -> dict:
    runs, wkts, balls = int(g.runs.sum()), int(g.wickets.sum()), int(g.balls.sum())
    return dict(innings=len(g), balls=balls, overs=balls_to_overs(balls), runs=runs, wickets=wkts,
                average=runs / wkts if wkts else np.nan, economy=runs / balls * 6 if balls else np.nan)


def bowling(career, ids, name: str, kind: str, sl: pd.DataFrame | None = None, w: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row a slot the player bowled in (in order): innings, balls, overs (text), runs, wickets, bbi (best, text),
    average, economy, strike rate (balls a wicket), hauls (5 wickets in an innings in first-class cricket, 4 or more in
    one-day and T20); their average and economy in their other innings; the usual average and economy there (main
    bowlers only); settled edge on the usual (economy in T20 cricket, average otherwise; + is better)."""
    sl = slots(career, ids, kind) if sl is None else sl
    w = spells(career, ids, sl) if w is None else w
    me = w[w.player == name]
    pool = w[w.main].groupby("slot").agg(runs=("runs", "sum"), wickets=("wickets", "sum"), balls=("balls", "sum"))
    k = SHRINK[kind]
    haul = 5 if kind == "multi" else 4
    rows = []
    for slot in order(kind):
        g = me[me.slot == slot]
        if g.empty:
            continue
        o = me[me.slot.isin(others(kind, slot))]
        p = pool.loc[slot] if slot in pool.index else pd.Series(dict(runs=0, wickets=0, balls=0))
        u_avg = p.runs / p.wickets if p.wickets else np.nan
        u_econ = p.runs / p.balls * 6 if p.balls else np.nan
        runs, wkts, balls = int(g.runs.sum()), int(g.wickets.sum()), int(g.balls.sum())
        bb = g.loc[g.assign(_k=g.wickets * 1000 - g.runs)._k.idxmax()]
        if kind == "t20":
            settled = (runs + ECON_SETTLE_BALLS * u_econ / 6) / (balls + ECON_SETTLE_BALLS) * 6
            edge = (u_econ - settled) / u_econ * 100 if u_econ else np.nan
        else:
            settled = (runs + k * u_avg) / (wkts + k) if np.isfinite(u_avg) else np.nan
            edge = (u_avg - settled) / u_avg * 100 if np.isfinite(settled) and u_avg else np.nan
        rows.append(dict(slot=slot, label=label(kind, slot, True), innings=len(g), balls=balls, overs=balls_to_overs(balls),
                         runs=runs, wickets=wkts, bbi=f"{int(bb.wickets)}/{int(bb.runs)}", average=_avg(runs, wkts),
                         economy=runs / balls * 6, strike_rate=balls / wkts if wkts else np.nan,
                         hauls=int((g.wickets >= haul).sum()), other_innings=len(o),
                         other_average=_avg(o.runs.sum(), o.wickets.sum()),
                         other_economy=o.runs.sum() / o.balls.sum() * 6 if o.balls.sum() else np.nan,
                         usual_average=u_avg, usual_economy=u_econ, edge=edge))
    return _mark(pd.DataFrame(rows))


def pitches(career, ids, name: str, kind: str, sl: pd.DataFrame | None = None, w: pd.DataFrame | None = None) -> pd.DataFrame:
    """Against the bowlers on the same pitches: a row a slot, then every innings together (slot "all"): their average
    and economy; their team-mates' in those very innings (the same pitch, the same day, the same batters); and the
    other side's bowlers' in those matches."""
    sl = slots(career, ids, kind) if sl is None else sl
    w = spells(career, ids, sl) if w is None else w
    me = w[w.player == name]
    rows = []
    for slot in order(kind) + ["all"]:
        g = me if slot == "all" else me[me.slot == slot]
        if g.empty:
            continue
        mates = w.merge(g[["match_id", "innings_no", "team"]].drop_duplicates(), on=["match_id", "innings_no", "team"])
        mates = mates[mates.player != name]
        opp = w.merge(g[["match_id", "team"]].drop_duplicates().rename(columns={"team": "his"}), on="match_id")
        opp = opp[(opp.team != opp.his) & (opp.player != name)]   # never themselves (a same-named player on both sides)
        f, fm, fo = _figs(g), _figs(mates), _figs(opp)
        rows.append(dict(slot=slot, label="Every innings" if slot == "all" else label(kind, slot, True), innings=f["innings"],
                         wickets=f["wickets"], average=f["average"], economy=f["economy"], mates_average=fm["average"],
                         mates_economy=fm["economy"], opp_average=fo["average"], opp_economy=fo["economy"]))
    d = pd.DataFrame(rows)
    if len(d):
        d["small"] = d.innings < SMALL
    return d


def over_match(career, ids, name: str, sl: pd.DataFrame | None = None, w: pd.DataFrame | None = None) -> dict:
    """Tests and first-class: do they get better as the match goes on? Their average in each innings (the 4th
    together) and the usual (main bowlers), each as % better (+) or worse than in the 1st innings; then early (1st and
    2nd innings) against late (3rd and 4th): how much better they are late, against how much better the usual is."""
    sl = slots(career, ids, "multi") if sl is None else sl
    w = spells(career, ids, sl) if w is None else w
    w = w.assign(n=w.slot.str[0])
    me, main = w[w.player == name], w[w.main]
    first, ufirst = _figs(me[me.n == "1"])["average"], _figs(main[main.n == "1"])["average"]
    gain = lambda a, b: (a - b) / a * 100 if np.isfinite(a) and np.isfinite(b) and a else np.nan   # noqa: E731
    rows = []
    for n in "1234":
        g = me[me.n == n]
        if g.empty:
            continue
        f, u = _figs(g), _figs(main[main.n == n])["average"]
        rows.append(dict(slot=n, label=f"{n}{['st', 'nd', 'rd', 'th'][int(n) - 1]} innings", innings=f["innings"],
                         wickets=f["wickets"], average=f["average"], vs_first=gain(first, f["average"]) if n != "1" else np.nan,
                         usual_average=u, usual_vs_first=gain(ufirst, u) if n != "1" else np.nan, small=f["innings"] < SMALL))
    early, late = me[me.n.isin(["1", "2"])], me[me.n.isin(["3", "4"])]
    ue, ul = main[main.n.isin(["1", "2"])], main[main.n.isin(["3", "4"])]
    fe, fl = _figs(early), _figs(late)
    out = dict(rows=pd.DataFrame(rows), early=fe["average"], late=fl["average"], early_innings=fe["innings"],
               late_innings=fl["innings"], gain=gain(fe["average"], fl["average"]),
               usual_early=_figs(ue)["average"], usual_late=_figs(ul)["average"],
               usual_gain=gain(_figs(ue)["average"], _figs(ul)["average"]))
    out["enough"] = bool(fe["innings"] >= SMALL and fl["innings"] >= SMALL and fe["wickets"] and fl["wickets"]
                         and np.isfinite(out["usual_gain"]))
    diff = out["gain"] - out["usual_gain"] if out["enough"] else np.nan
    out["verdict"] = "" if not out["enough"] else "later" if diff > SAME else "earlier" if diff < -SAME else "same"
    return out


def new_ball(career, ids, name: str, kind: str, sl: pd.DataFrame | None = None, w: pd.DataFrame | None = None) -> pd.DataFrame:
    """With the new ball (the 1st or 2nd bowler on in the innings) or later on: their figures and the usual for main
    bowlers in that job here."""
    sl = slots(career, ids, kind) if sl is None else sl
    w = spells(career, ids, sl) if w is None else w
    me, main = w[w.player == name], w[w.main]
    # who they got out in each innings (for the share of top-order wickets: nos. 1 to 3)
    got = career.batting[career.batting.match_id.isin(set(ids)) & career.batting.out & (career.batting.bowler == name)]
    top_at = got.assign(top=got.position <= 3).groupby(["match_id", "innings_no"]).top.sum()
    rows = []
    for key, lab, pick in (("new", "Opening the bowling", lambda d: d.order <= 2), ("later", "Later on", lambda d: d.order > 2)):
        g = me[pick(me)]
        if g.empty:
            continue
        f, u = _figs(g), _figs(main[pick(main)])
        top = int(top_at.reindex(pd.MultiIndex.from_frame(g[["match_id", "innings_no"]])).fillna(0).sum())
        rows.append(dict(slot=key, label=lab, innings=f["innings"], overs=f["overs"], wickets=f["wickets"],
                         average=f["average"], economy=f["economy"], usual_average=u["average"], usual_economy=u["economy"],
                         strike_rate=f["balls"] / f["wickets"] if f["wickets"] else np.nan,
                         per_innings=f["wickets"] / f["innings"] if f["innings"] else np.nan,
                         top_pct=100 * top / f["wickets"] if f["wickets"] else np.nan,
                         small=f["innings"] < SMALL))
    return pd.DataFrame(rows)


def new_ball_verdict(nb: pd.DataFrame, t20: bool) -> str:
    """One line: are they a new-ball bowler, better later, or the same either way (the owner, 15 December). Judged on
    the average (economy in T20), each against the usual for that job, from enough innings both ways."""
    if nb.empty:
        return ""
    by = nb.set_index("slot")
    lead, usual = ("economy", "usual_economy") if t20 else ("average", "usual_average")
    if "new" not in by.index:
        return "Verdict: they have only come on later so far; never tried with the new ball here."
    if "later" not in by.index:
        return "Verdict: a new-ball bowler; they have always opened the bowling here."
    n, l = by.loc["new"], by.loc["later"]
    if n.small or l.small or pd.isna(n[lead]) or pd.isna(l[lead]):
        return f"Verdict: not enough innings both ways yet ({SMALL} or more each, with wickets)."
    rel_n, rel_l = (n[usual] - n[lead]) / n[usual], (l[usual] - l[lead]) / l[usual]   # + is better than the usual
    if rel_n - rel_l >= 0.1:
        return "Verdict: give them the new ball; they're better opening the bowling than coming on later."
    if rel_l - rel_n >= 0.1:
        return "Verdict: bring them on later; they're better first change or after than with the new ball."
    return "Verdict: as good either way; use them where the side needs them."


def dots(career, ids, name: str, kind: str, sl: pd.DataFrame | None = None, w: pd.DataFrame | None = None) -> pd.DataFrame:
    """T20 cricket (its cards print dot balls instead of maidens): their dot-ball % bowling first and second, on the
    other side, and the usual for main bowlers there."""
    sl = slots(career, ids, kind) if sl is None else sl
    w = spells(career, ids, sl) if w is None else w
    w = w[w.dots.notna()]
    me, main = w[w.player == name], w[w.main]
    pct = lambda g: g.dots.sum() / g.balls.sum() * 100 if g.balls.sum() else np.nan   # noqa: E731
    rows = []
    for slot in order(kind):
        g = me[me.slot == slot]
        if g.empty:
            continue
        o = me[me.slot.isin(others(kind, slot))]
        rows.append(dict(slot=slot, label=label(kind, slot, True), innings=len(g), dots=int(g.dots.sum()), pct=pct(g),
                         other_innings=len(o), other_pct=pct(o) if len(o) else np.nan,
                         usual_pct=pct(main[main.slot == slot]), small=len(g) < SMALL))
    return pd.DataFrame(rows)


def _mark(d: pd.DataFrame) -> pd.DataFrame:
    """`small` (under 5 innings), and `best` / `weakest`: the biggest and smallest settled edge among the slots with 5+
    innings, when there are two such slots and they're more than 10% apart (`same` when they aren't)."""
    if d.empty:
        return d
    d["small"] = d.innings < SMALL
    d["best"] = d["weakest"] = d["same"] = False
    ok = d[~d.small & d.edge.notna()]
    if len(ok) >= 2:
        hi, lo = ok.edge.idxmax(), ok.edge.idxmin()
        if ok.edge[hi] - ok.edge[lo] > SAME:
            d.loc[hi, "best"] = True
            d.loc[lo, "weakest"] = True
        else:
            d.loc[ok.index, "same"] = True
    return d


def squad(career, ids, team: str, kind: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A side's players innings by innings (asked for 15 December, the Team page's Squad tab): batting, one row a player
    with innings, runs, average and strike rate in each innings of the match (batting first and second in one-day and
    T20 cricket, the 1st to the 4th in Tests), their usual and best batting position, and the innings they do best in
    (settled against the usual there, named only from SMALL innings in two innings or more); bowling the same with
    wickets, average and economy. Most innings first."""
    from .attributes import BEST_FROM
    nums = [1, 2, 3, 4] if kind == "multi" else [1, 2]
    k = SHRINK[kind]
    ids = set(ids)
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat & career.batting.innings_no.isin(nums)]
    pool = b.groupby("innings_no").agg(runs=("runs", "sum"), outs=("out", "sum"))
    usual = pool.runs / pool.outs.replace(0, np.nan)
    pos_pool = b.groupby("position").agg(runs=("runs", "sum"), outs=("out", "sum"))
    pos_usual = pos_pool.runs / pos_pool.outs.replace(0, np.nan)
    me = b[b.team == team]
    rows = []
    for player, g in me.groupby("player", sort=False):
        r = dict(player=player, innings=len(g), runs=int(g.runs.sum()))
        edges = {}
        for n in nums:
            s = g[g.innings_no == n]
            runs, outs, balls = int(s.runs.sum()), int(s.out.sum()), int(s.balls.sum())
            r[f"inns{n}"], r[f"runs{n}"] = len(s), runs
            r[f"avg{n}"] = _avg(runs, outs)
            r[f"sr{n}"] = runs / balls * 100 if balls else np.nan
            u = usual.get(n, np.nan)
            if len(s) >= SMALL and np.isfinite(u) and u:
                edges[n] = ((runs + k * u) / (outs + k) - u) / u
        r["best"] = max(edges, key=edges.get) if len(edges) >= 2 else None
        pos = g.groupby("position").agg(n=("runs", "size"), runs=("runs", "sum"), outs=("out", "sum"))
        r["usual_position"] = int(pos.n.idxmax())
        ok = pos[pos.n >= BEST_FROM]
        if len(ok) >= 2:
            u = pos_usual.reindex(ok.index)
            edge = ((ok.runs + k * u) / (ok.outs + k) - u) / u
            r["best_position"] = int(edge.idxmax()) if edge.notna().any() else None
        else:
            r["best_position"] = None
        rows.append(r)
    bat = pd.DataFrame(rows)
    if len(bat):
        bat = bat.sort_values(["innings", "runs"], ascending=False, kind="stable").reset_index(drop=True)

    w = career.bowling[career.bowling.match_id.isin(ids) & career.bowling.innings_no.isin(nums) & (career.bowling.balls > 0)]
    wp = w.groupby("innings_no").agg(runs=("runs", "sum"), wickets=("wickets", "sum"), balls=("balls", "sum"))
    w_avg = wp.runs / wp.wickets.replace(0, np.nan)
    w_econ = wp.runs / wp.balls.replace(0, np.nan) * 6
    rows = []
    for player, g in w[w.team == team].groupby("player", sort=False):
        r = dict(player=player, innings=len(g), wickets=int(g.wickets.sum()))
        edges = {}
        for n in nums:
            s = g[g.innings_no == n]
            runs, wkts, balls = int(s.runs.sum()), int(s.wickets.sum()), int(s.balls.sum())
            r[f"inns{n}"], r[f"wkts{n}"] = len(s), wkts
            r[f"avg{n}"] = _avg(runs, wkts)
            r[f"econ{n}"] = runs / balls * 6 if balls else np.nan
            if len(s) >= SMALL:
                if kind == "t20":
                    u = w_econ.get(n, np.nan)
                    if np.isfinite(u) and u:
                        edges[n] = (u - (runs + ECON_SETTLE_BALLS * u / 6) / (balls + ECON_SETTLE_BALLS) * 6) / u
                else:
                    u = w_avg.get(n, np.nan)
                    if np.isfinite(u) and u:
                        edges[n] = (u - (runs + k * u) / (wkts + k)) / u
        r["best"] = max(edges, key=edges.get) if len(edges) >= 2 else None
        rows.append(r)
    bowl = pd.DataFrame(rows)
    if len(bowl):
        bowl = bowl.sort_values(["innings", "wickets"], ascending=False, kind="stable").reset_index(drop=True)
    return bat, bowl

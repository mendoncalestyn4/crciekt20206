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

from collections import Counter, namedtuple

import numpy as np
import pandas as pd

from .bygroup import got_out, rows_of
from .keep import ids_key, on_career
from .parser import balls_to_overs
from .players import SHRINK
from .stats import begun_in, best_and_worst, places_together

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
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)]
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
    inn = begun_in(career)[begun_in(career).match_id.isin(set(ids))]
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
    b, pool_avg, pool_sr = _bat_usual(career, ids, kind, sl)
    me = rows_of(career, b, "player", name)
    return _bat_rows(me, pool_avg, pool_sr, kind)


def _bat_usual(career, ids, kind: str, sl: pd.DataFrame | None = None) -> tuple:
    """Every innings batted in these matches with its slot, and the usual average and strike rate of each place in the order in each slot."""
    def everybody():         # (once for these matches: every player's page is set beside the same usual)
        s = slots(career, ids, kind) if sl is None else sl
        b = career.batting[career.batting.match_id.isin(set(ids)) & career.batting.did_bat]
        b = b.merge(s[["match_id", "innings_no", "slot"]], on=["match_id", "innings_no"])
        pool = b.groupby(["slot", "position"]).agg(runs=("runs", "sum"), outs=("out", "sum"), balls=("balls", "sum"))
        # (a place few have been out at in that innings goes with its neighbours, as everywhere: the usual no. 8 of a new competition's 4th innings was one innings, often the player's own, until 25 December)
        avg, sr = {}, {}
        for slot, p in pool.groupby(level="slot"):
            sums = np.zeros((3, 13))
            for (_, at), r, o, n in zip(p.index, p.runs, p.outs, p.balls):
                sums[:, min(int(at), 12)] += (r, o, n)
            of = places_together(sums[1])
            for at in range(1, 13):
                r, o, n = sums[:, of == of[at]].sum(axis=1)
                avg[slot, at], sr[slot, at] = (r / o if o else np.nan), (r / n * 100 if n else np.nan)
        return b, avg, sr
    return on_career(career, ("batting_by_slot", ids_key(ids), kind), everybody)


def _bat_rows(me: pd.DataFrame, pool_avg: dict, pool_sr: dict, kind: str) -> pd.DataFrame:
    """batting()'s table for these innings of one player."""
    mine: dict = {}                 # {slot: their innings in it: (place in the order, runs, out, balls)}
    for slot, *x in zip(*(me[c].tolist() for c in ("slot", "position", "runs", "out", "balls"))):
        mine.setdefault(slot, []).append(x)
    k = SHRINK[kind]
    rows = []
    for slot in order(kind):
        g = mine.get(slot)
        if not g:
            continue
        o = [x for y in others(kind, slot) for x in mine.get(y, ())]
        n = Counter(x[0] for x in g).most_common()
        w = np.array([v for _, v in n], dtype=float)
        ua, us = (np.array([p.get((slot, x), np.nan) for x, _ in n], dtype=float) for p in (pool_avg, pool_sr))
        usual = np.nansum(ua * w) / w[~np.isnan(ua)].sum() if (~np.isnan(ua)).any() else np.nan
        usual_sr = np.nansum(us * w) / w[~np.isnan(us)].sum() if (~np.isnan(us)).any() else np.nan
        runs, outs, balls = (int(sum(x[i] for x in g)) for i in (1, 2, 3))
        o_runs, o_outs, o_balls = (int(sum(x[i] for x in o)) for i in (1, 2, 3))
        top = max(g, key=lambda x: x[1] * 2 + (not x[2]))
        settled = (runs + k * usual) / (outs + k) if np.isfinite(usual) else np.nan
        rows.append(dict(slot=slot, label=label(kind, slot, False), innings=len(g), not_outs=len(g) - outs, runs=runs,
                         balls=balls, high=f"{int(top[1])}{'' if top[2] else '*'}", average=_avg(runs, outs),
                         strike_rate=runs / balls * 100 if balls else np.nan,
                         fifties=sum(50 <= x[1] < 100 for x in g), hundreds=sum(x[1] >= 100 for x in g),
                         other_innings=len(o), other_average=_avg(o_runs, o_outs),
                         other_sr=o_runs / o_balls * 100 if o_balls else np.nan,
                         usual_average=usual, usual_sr=usual_sr,
                         edge=(settled - usual) / usual * 100 if np.isfinite(settled) and usual else np.nan,
                         plain=(_avg(runs, outs) - usual) / usual * 100 if np.isfinite(usual) and usual and outs else np.nan))
    return _mark(pd.DataFrame(rows))


def spells(career, ids, sl: pd.DataFrame) -> pd.DataFrame:
    """Every spell in these matches with its slot; `order`, the order the bowler came on (the scorecard lists them that
    way: in the owner's saves an early first wicket went to the 1st or 2nd bowler listed 99-100% of the time); `share`,
    their share of the innings' balls; `main`, a bowler who bowls a tenth of the balls or more on average here (the
    rest are part-timers, left out of the usual)."""
    w = career.bowling[career.bowling.match_id.isin(set(ids))]
    w = w.assign(order=w.groupby(["match_id", "innings_no"]).cumcount() + 1)
    w = w[w.balls > 0].merge(sl[["match_id", "innings_no", "slot"]], on=["match_id", "innings_no"])
    balls = begun_in(career).set_index(["match_id", "innings_no"]).balls.replace(0, np.nan)
    # (exactly a tenth on average is a tenth, however the last digit of the sum falls: it falls differently from one Python to the next, 25 December)
    w["share"] = w.balls.values / balls.reindex(pd.MultiIndex.from_frame(w[["match_id", "innings_no"]])).values
    w["main"] = w.player.map(w.groupby("player").share.mean() >= MAIN_SHARE - 1e-9).fillna(False).astype(bool)
    return w


Spell = namedtuple("Spell", "match innings team player slot order main runs wickets balls dots")


class _Book:
    """Everybody's spells (`spells`' table) looked up once: each player's own, those of each match, and what the main bowlers' come to."""

    def __init__(self, w: pd.DataFrame):
        self.w = w                   # (held, so no other table can take its place in memory)
        self.of: dict = {}
        self.match: dict = {}
        self._usual: dict = {}
        self.every = [Spell(*x) for x in zip(*(w[c].tolist() for c in ("match_id", "innings_no", "team", "player", "slot", "order", "main", "runs", "wickets", "balls", "dots")))]
        for x in self.every:
            self.of.setdefault(x.player, []).append(x)
            self.match.setdefault(x.match, []).append(x)

    def usual(self, what: str, which) -> dict:
        """The figures of the main bowlers' spells for which `which(spell)`; `what`: a name for it."""
        if what not in self._usual:
            self._usual[what] = _figs([x for x in self.every if x.main and which(x)])
        return self._usual[what]


def _book(career, w: pd.DataFrame) -> _Book:
    return on_career(career, ("spell_book", id(w)), lambda: _Book(w))


def _figs(g: list) -> dict:
    """The figures of these spells."""
    runs, wkts, balls = (int(sum(getattr(x, c) for x in g)) for c in ("runs", "wickets", "balls"))
    return dict(innings=len(g), balls=balls, overs=balls_to_overs(balls), runs=runs, wickets=wkts,
                average=runs / wkts if wkts else np.nan, economy=runs / balls * 6 if balls else np.nan)


def bowling(career, ids, name: str, kind: str, sl: pd.DataFrame | None = None, w: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row a slot the player bowled in (in order): innings, balls, overs (text), runs, wickets, bbi (best, text),
    average, economy, strike rate (balls a wicket), hauls (5 wickets in an innings in first-class cricket, 4 or more in
    one-day and T20); their average and economy in their other innings; the usual average and economy there (main
    bowlers only); settled edge on the usual (economy in T20 cricket, average otherwise; + is better)."""
    sl = slots(career, ids, kind) if sl is None else sl
    w = spells(career, ids, sl) if w is None else w
    book = _book(career, w)
    return _bowl_rows(book.of.get(name, []), book, kind)


def _bowl_rows(me: list, book: _Book, kind: str) -> pd.DataFrame:
    """bowling()'s table for these spells of one player."""
    k = SHRINK[kind]
    haul = 5 if kind == "multi" else 4
    rows = []
    for slot in order(kind):
        g = [x for x in me if x.slot == slot]
        if not g:
            continue
        rest = others(kind, slot)
        o = _figs([x for x in me if x.slot in rest])
        u = book.usual(f"slot {slot}", lambda x, slot=slot: x.slot == slot)
        u_avg, u_econ = u["average"], u["economy"]
        f = _figs(g)
        runs, wkts, balls = f["runs"], f["wickets"], f["balls"]
        bb = max(g, key=lambda x: x.wickets * 1000 - x.runs)
        if kind == "t20":
            settled = (runs + ECON_SETTLE_BALLS * u_econ / 6) / (balls + ECON_SETTLE_BALLS) * 6
            edge = (u_econ - settled) / u_econ * 100 if u_econ else np.nan
            plain = (u_econ - runs / balls * 6) / u_econ * 100 if u_econ else np.nan
        else:
            settled = (runs + k * u_avg) / (wkts + k) if np.isfinite(u_avg) else np.nan
            edge = (u_avg - settled) / u_avg * 100 if np.isfinite(settled) and u_avg else np.nan
            plain = (u_avg - runs / wkts) / u_avg * 100 if np.isfinite(settled) and u_avg and wkts else np.nan if runs == 0 else -np.inf
        rows.append(dict(slot=slot, label=label(kind, slot, True), innings=len(g), balls=balls, overs=balls_to_overs(balls),
                         runs=runs, wickets=wkts, bbi=f"{int(bb.wickets)}/{int(bb.runs)}", average=_avg(runs, wkts),
                         economy=runs / balls * 6, strike_rate=balls / wkts if wkts else np.nan,
                         hauls=sum(x.wickets >= haul for x in g), other_innings=o["innings"],
                         other_average=o["average"], other_economy=o["economy"],
                         usual_average=u_avg, usual_economy=u_econ, edge=edge, plain=plain))
    return _mark(pd.DataFrame(rows))


def pitches(career, ids, name: str, kind: str, sl: pd.DataFrame | None = None, w: pd.DataFrame | None = None) -> pd.DataFrame:
    """Against the bowlers on the same pitches: a row a slot, then every innings together (slot "all"): their average
    and economy; their team-mates' in those very innings (the same pitch, the same day, the same batters); and the
    other side's bowlers' in those matches."""
    sl = slots(career, ids, kind) if sl is None else sl
    w = spells(career, ids, sl) if w is None else w
    book = _book(career, w)
    me = book.of.get(name, [])
    rows = []
    for slot in order(kind) + ["all"]:
        g = me if slot == "all" else [x for x in me if x.slot == slot]
        if not g:
            continue
        # (never themselves: a same-named player on both sides)
        mates = [x for m, i, t in dict.fromkeys((x.match, x.innings, x.team) for x in g) for x in book.match[m] if x.innings == i and x.team == t and x.player != name]
        opp = [x for m, t in dict.fromkeys((x.match, x.team) for x in g) for x in book.match[m] if x.team != t and x.player != name]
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
    book = _book(career, w)
    me = book.of.get(name, [])
    first, ufirst = _figs([x for x in me if x.slot[0] == "1"])["average"], book.usual("innings 1", lambda x: x.slot[0] == "1")["average"]
    gain = lambda a, b: (a - b) / a * 100 if np.isfinite(a) and np.isfinite(b) and a else np.nan   # noqa: E731
    rows = []
    for n in "1234":
        g = [x for x in me if x.slot[0] == n]
        if not g:
            continue
        f, u = _figs(g), book.usual(f"innings {n}", lambda x, n=n: x.slot[0] == n)["average"]
        rows.append(dict(slot=n, label=f"{n}{['st', 'nd', 'rd', 'th'][int(n) - 1]} innings", innings=f["innings"],
                         wickets=f["wickets"], average=f["average"], vs_first=gain(first, f["average"]) if n != "1" else np.nan,
                         usual_average=u, usual_vs_first=gain(ufirst, u) if n != "1" else np.nan, small=f["innings"] < SMALL))
    fe, fl = _figs([x for x in me if x.slot[0] in "12"]), _figs([x for x in me if x.slot[0] in "34"])
    ue, ul = book.usual("early", lambda x: x.slot[0] in "12"), book.usual("late", lambda x: x.slot[0] in "34")
    out = dict(rows=pd.DataFrame(rows), early=fe["average"], late=fl["average"], early_innings=fe["innings"],
               late_innings=fl["innings"], gain=gain(fe["average"], fl["average"]),
               usual_early=ue["average"], usual_late=ul["average"], usual_gain=gain(ue["average"], ul["average"]))
    out["enough"] = bool(min(fe["innings"], fl["innings"], fe["wickets"], fl["wickets"]) >= SMALL
                         and np.isfinite(out["usual_gain"]))
    diff = out["gain"] - out["usual_gain"] if out["enough"] else np.nan
    out["verdict"] = "" if not out["enough"] else "later" if diff > SAME else "earlier" if diff < -SAME else "same"
    return out


def new_ball(career, ids, name: str, kind: str, sl: pd.DataFrame | None = None, w: pd.DataFrame | None = None) -> pd.DataFrame:
    """With the new ball (the 1st or 2nd bowler on in the innings) or later on: their figures and the usual for main
    bowlers in that job here."""
    sl = slots(career, ids, kind) if sl is None else sl
    w = spells(career, ids, sl) if w is None else w
    book = _book(career, w)
    me = book.of.get(name, [])
    # who they got out in each innings (for the share of top-order wickets: nos. 1 to 3)
    got = got_out(career, name, ids)
    top_at = Counter((m, i) for m, i, p in zip(got.match_id.tolist(), got.innings_no.tolist(), got.position.tolist()) if p <= 3)
    rows = []
    for key, lab, pick in (("new", "Opening the bowling", lambda x: x.order <= 2), ("later", "Later on", lambda x: x.order > 2)):
        g = [x for x in me if pick(x)]
        if not g:
            continue
        f, u = _figs(g), book.usual(key, pick)
        top = sum(top_at.get((x.match, x.innings), 0) for x in g)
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
    book = _book(career, w)
    has = lambda x: x.dots == x.dots and x.dots is not None   # noqa: E731
    me = [x for x in book.of.get(name, []) if has(x)]

    def pct(g: list) -> float:
        balls = sum(x.balls for x in g)
        return sum(x.dots for x in g) / balls * 100 if balls else np.nan
    if "dots" not in book._usual:          # (with the book itself: kept under the table's place in memory it could be another table's, once that one was gone: 24 December)
        book._usual["dots"] = {slot: pct([x for x in book.every if x.main and has(x) and x.slot == slot]) for slot in order(kind)}
    usual = book._usual["dots"]
    rows = []
    for slot in order(kind):
        g = [x for x in me if x.slot == slot]
        if not g:
            continue
        rest = others(kind, slot)
        o = [x for x in me if x.slot in rest]
        rows.append(dict(slot=slot, label=label(kind, slot, True), innings=len(g), dots=int(sum(x.dots for x in g)), pct=pct(g),
                         other_innings=len(o), other_pct=pct(o) if len(o) else np.nan,
                         usual_pct=usual[slot], small=len(g) < SMALL))
    return pd.DataFrame(rows)


def _mark(d: pd.DataFrame) -> pd.DataFrame:
    """`small` (under 5 innings), and `best` / `weakest` among the slots with 5+ innings (stats.best_and_worst: settled, and ahead as it is too), when there are two such slots and they're
    more than 10% apart (`same` when they aren't; none of the three when it hangs on how few innings one of them has)."""
    if d.empty:
        return d
    d["small"] = d.innings < SMALL
    d["best"] = d["weakest"] = d["same"] = False
    ok = d[~d.small & d.edge.notna()]
    if len(ok) >= 2:
        ends = best_and_worst(dict(zip(ok.index, zip(ok.edge, ok.plain))), SAME)
        if ends:
            d.loc[ends[0], "best"] = True
            d.loc[ends[1], "weakest"] = True
        elif ok.edge.max() - ok.edge.min() <= SAME:
            d.loc[ok.index, "same"] = True
    return d


def _best_slot(rows: list) -> str | None:
    """The slot named the best on their own page, by its label; `rows`: a table like batting's or bowling's for each competition. Several of a kind together: each is set
    against its own usual, and how far over or under it they are is added up by their innings (the owner, 23 December: any formats, everywhere)."""
    if len(rows) == 1:
        t = rows[0]
    else:
        every = pd.concat(rows, ignore_index=True)
        every = every[every.edge.notna()]
        if every.empty:
            return None
        n = every.innings.astype(float)
        g = every.assign(edge=every.edge * n, plain=every.plain * n).groupby("slot", sort=False)
        t = pd.DataFrame(dict(label=g.label.first(), innings=g.innings.sum()))
        t["edge"], t["plain"] = g.edge.sum() / t.innings, g.plain.sum(min_count=1) / t.innings
        t = _mark(t.reset_index())
    return next(iter(t.label[t.best]), None)


def squad(career, ids, team: str, kind: str, own=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A side's players innings by innings (asked for 15 December, the Team page's Squad tab): batting, one row a player
    with innings, runs, average and strike rate in each innings of the match (batting first and second in one-day and
    T20 cricket, the 1st to the 4th in Tests), their usual and best batting position, and the innings they do best in, by its name; bowling the same with
    wickets, average and economy. Most innings first. The best ones are found exactly as on the player's own page (batting(), bowling(), attributes.best_position): until 30 December
    this table had sums of its own, against a usual number of any place in the order, and named a best where their page said about the same. `own`: only the side's innings in these of the matches (home or away picked); the usual is everybody's in all of them."""
    from .attributes import best_of, positions_of
    nums = [1, 2, 3, 4] if kind == "multi" else [1, 2]
    m = career.matches[career.matches.match_id.isin(set(ids))]
    parts = [(x, slots(career, x, kind)) for x in (list(g.match_id) for _, g in m.groupby("section", sort=False))]
    usual = [_bat_usual(career, x, kind, sl) for x, sl in parts]
    here = set(ids if own is None else own)
    b = [u[0][(u[0].team == team) & u[0].match_id.isin(here)] for u in usual]
    of = [dict(list(d.groupby("player", sort=False))) for d in b]
    rows = []
    for player, g in (pd.concat(b, ignore_index=True) if b else pd.DataFrame(columns=["player"])).groupby("player", sort=False):
        r = dict(player=player, innings=len(g), runs=int(g.runs.sum()))
        for n in nums:
            s = g[g.innings_no == n]
            runs, outs, balls = int(s.runs.sum()), int(s.out.sum()), int(s.balls.sum())
            r[f"inns{n}"], r[f"runs{n}"] = len(s), runs
            r[f"avg{n}"] = _avg(runs, outs)
            r[f"sr{n}"] = runs / balls * 100 if balls else np.nan
        mine = [(i, d[player]) for i, d in enumerate(of) if player in d]
        r["best"] = _best_slot([_bat_rows(d, usual[i][1], usual[i][2], kind) for i, d in mine])
        r["usual_position"] = int(g.groupby("position").size().idxmax())
        top = best_of(positions_of(career, [(parts[i][0], d) for i, d in mine]))
        r["best_position"] = top["position"] if top else None
        rows.append(r)
    bat = pd.DataFrame(rows)
    if len(bat):
        bat = bat.sort_values(["innings", "runs"], ascending=False, kind="stable").reset_index(drop=True)

    books = [_book(career, spells(career, x, sl)) for x, sl in parts]
    rows = []
    for player in dict.fromkeys(x.player for book in books for x in book.every if x.team == team):
        mine = [(book, [x for x in book.of[player] if x.team == team and x.match in here]) for book in books if player in book.of]
        mine = [(book, x) for book, x in mine if x]
        g = [x for _, xs in mine for x in xs]
        if not g:
            continue
        r = dict(player=player, innings=len(g), wickets=int(sum(x.wickets for x in g)))
        for n in nums:
            f = _figs([x for x in g if x.innings == n])
            r[f"inns{n}"], r[f"wkts{n}"], r[f"avg{n}"], r[f"econ{n}"] = f["innings"], f["wickets"], f["average"], f["economy"]
        r["best"] = _best_slot([_bowl_rows(x, book, kind) for book, x in mine])
        rows.append(r)
    bowl = pd.DataFrame(rows)
    if len(bowl):
        bowl = bowl.sort_values(["innings", "wickets"], ascending=False, kind="stable").reset_index(drop=True)
    return bat, bowl

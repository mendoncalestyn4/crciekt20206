"""Leaders and Records, the picked charts in words (the owner's picks of 23 December, design/chart-ideas/README.md): how many, and how good (46D), four
boxes (46E), the figure from every innings (46F), who held the throne (47A) and what it would take (48B). The sums are
ccstats/leaderlook.py's."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ccstats import leaderlook as LL
from ccstats import whatfor as WF
from ccstats.stats import counted, many_times, often, on_usual, ordinal, signed_num, signed_pct

from . import styleguide as SG
from . import whoteams as WT

LIST, ROWS, BEST = 10, 12, 4


def _figure(two: LL.Two, v: float, fair: bool) -> str:
    # (runs added are a share of a usual innings, not so many times one: +240% was "3.4× of a usual innings", 30 December)
    return "none" if np.isposinf(v) else "–" if not np.isfinite(v) else (signed_pct(v) if two.top in LL.FLAT else on_usual(v)) if fair else signed_num(v, two.dec) if two.top in LL.FLAT else f"{v:,.{two.dec}f}{'%' if two.pct else ''}"


def _low(words: str) -> str:
    return words[:1].lower() + words[1:]


def look(career, scope, disc: str, b, best: bool, mine: list[str], where: str, find: str = "") -> dict:
    """The three charts of a stat, for everybody who qualifies. Batting is about batters and all-rounders, bowling about bowlers and
    all-rounders (whatfor): nobody is placed by the half of the game they aren't picked for."""
    ticked = list(scope.sections)
    several = len(ticked) > 1
    two, d, avg = LL.two_ways(career, scope, disc, b.raw.id, b.pool, several)
    can = WF.who(career, ticked, "bat" if disc == "Batting" else "bowl")
    d = d[d.player.isin(can)]
    if len(d) < 3:
        return dict(none=f"Fewer than three {'batters' if disc == 'Batting' else 'bowlers'} qualify with these picks: how many and how good, the four boxes and the figure from every innings need three.")
    fair, flat = several, two.top in LL.FLAT
    lot, some = LL.enough(d.n)
    team = WT.lookup(career)
    noun = "batters" if disc == "Batting" else "bowlers"
    own = set(mine)

    def many(v) -> str:
        return signed_num(v) if flat else f"{v:,.0f}"

    def total(v) -> str:            # "4,539 runs", "+774 runs added"
        return f"{signed_num(v)} {two.unit[abs(round(v)) != 1]}" if flat else counted(int(v), *two.unit) if round(v) else f"no {two.unit[1]}"

    def words(v) -> str:            # the figure in a sentence: "48.0 an innings", "+87% on the usual", "+12% of a usual innings"
        return "as good as usual" if flat and np.isfinite(v) and _figure(two, v, fair) in ("0", "0%") else f"{_figure(two, v, True)} of a usual innings" if fair and flat else "level with the usual" if fair and np.isfinite(v) and _figure(two, v, True) == "0%" else f"{1 + v / 100:,.1f} times the usual" if fair and np.isfinite(v) and many_times(v) else f"{_figure(two, v, True)} on the usual" if fair else f"no {two.unit[0]} yet" if np.isposinf(v) else two.said.format(_figure(two, v, False))

    def row(r, **kw) -> dict:
        side = WT.team_of(team, r.player, ticked)
        return dict(player=r.player, team=side, innings=int(r.n), many=many(r.many), good=_figure(two, r.good, fair), value=float(r.good) if np.isfinite(r.good) else None, mine=side in own, find=r.player == find, **kw)
    good_name = two.good if best else two.bad
    long = d.sort_values(["many", "up", "player"], ascending=[False, False, True], kind="stable").head(LIST)
    tried = d[d.n >= some]
    order = tried.sort_values(["up", "many" if best else "n", "player"], ascending=[not best, False, True], kind="stable")      # (of those with none at all, the longest without one is the worst)
    short = order.head(LIST)
    on_right = set(short.player)
    both = [p for p in long.player if p in on_right]
    where_ = {k: i + 1 for i, k in enumerate(short.player)}
    at = {k: i + 1 for i, k in enumerate(long.player)}
    top, first = long.iloc[0], short.iloc[0]
    if len(both) == 1:
        p = both[0]
        tell = f"Only one name is on both: {p}, {ordinal(at[p])} on the left and {ordinal(where_[p])} on the right."
    elif both:
        tell = f"{SG.listed(both)} are on both."
    else:
        rank = int((order.player.to_numpy() == top.player).argmax()) + 1 if top.player in set(order.player) else 0
        tell = f"Nobody is on both. {top.player}, first on the left, " + (f"is {ordinal(rank)} of {len(order):,} on the right." if rank else "hasn't enough to be on the right.")
    lists = dict(innings=two.many != "innings", left=dict(name=two.most, rows=[row(r) for r in long.itertuples()]), right=dict(name=good_name, rows=[row(r) for r in short.itertuples()]), both=both, tell=tell,
                 **SG.lines(f"Two lists of the same {noun} in {where}. On the left: {_low(two.most)}. On the right: {_low(good_name)} (from {counted(some, 'innings', 'innings')})"
                            + (", against the usual in each competition, added up" if fair else "") + ". A line joins anybody who's on both: " + ("good" if best else "poor") + ", and for long.",
                            f"{top.player}, {total(top.many)}; {first.player}, {words(first.good)}", f"Who has done the most, and who has done it {'best' if best else 'worst'}: seldom the same names.", best_label="Top of each" if best else "First on each"))
    # ---- four boxes: played a lot or not, better than average or not
    old, up = d.n >= lot, d.beat
    boxes = []
    for key, name, said, x, by in (("new", "The new stars", f"under {lot} innings, better than average", d[~old & up], ["up", "many"]), ("great", "The greats", f"{lot} innings or more, better than average", d[old & up], ["many", "up"]),
                                   ("learn", "Still learning", f"under {lot} innings, below average", d[~old & ~up], ["many", "up"]), ("serve", "The long servants", f"{lot} innings or more, below average", d[old & ~up], ["n", "many"])):
        names = x[x.n >= some] if key == "new" and (x.n >= some).sum() >= BEST else x
        names = names.sort_values(by + ["player"], ascending=[False, False, True], kind="stable").head(BEST)
        boxes.append(dict(key=key, name=name, said=said, count=len(x), rows=[row(r, line=f"{total(r.many)}, {words(r.good)}" if np.isfinite(r.good) else f"{words(r.good)}, {counted(int(r.n), 'innings', 'innings')}") for r in names.itertuples()]))
    usual = f"the usual{' in each competition' if fair else ''} ({_low(two.each)})" if fair or flat else f"the average, {_figure(two, avg, False)} ({_low(two.each)})"
    n = {x["key"]: x["count"] for x in boxes}
    share = (n["new"] + n["great"]) / len(d) * 100
    four = dict(boxes=boxes, noun=noun, lot=lot, tell=f"{n['great']:,} of the {len(d):,} have played {lot} innings and are still better than average." if n["great"] else f"Nobody with {lot} innings is better than average.",
                **SG.lines(f"All {len(d):,} {noun} who qualify in {where}, in four boxes: played a lot or not yet ({lot} innings), and better or worse than {usual}. Each box says how many are in it and names four.",
                           f"{share:.0f}% are better than average", "Tells the great from the merely new: a high figure over a few innings isn't one over a hundred.", best_label="On the better side"))
    # ---- the figure from every innings, for those who've played a lot
    need, drawn = lot, order[np.isfinite(order.good)]
    lasted = drawn[drawn.n >= need]
    while len(lasted) < 3 and need > 1:
        need = max([r for r in LL.ROUND if r < need] or [1])
        lasted = drawn[drawn.n >= need]
    without = int(((order.n >= need) & ~np.isfinite(order.good)).sum())
    show = lasted.head(ROWS)
    lead = show.iloc[0] if len(show) else None
    each = dict(rows=[row(r, said=(f"{total(r.many)} in " if two.many != "innings" else "") + counted(int(r.n), "innings", "innings")) for r in show.itertuples()], average=0.0 if fair else (float(avg) if np.isfinite(avg) else None),
                average_text="the usual in each" if fair else f"the usual {noun[:-1]}" if flat else f"the average {noun[:-1]}, {_figure(two, avg, False)}", title=two.each, low=two.low and not fair, noun=noun, least=need, fair=fair,
                tell=(f"{lead.player} {'leads' if best else 'is last'} with {words(lead.good)}, over {lead.n:,} innings." + (f" {counted(without, noun[:-1], noun)} with as many {'has' if without == 1 else 'have'} none at all, so no bar." if without else "") if lead is not None else ""),
                **(SG.lines(f"{two.each}, for the {counted(len(lasted), noun[:-1], noun) if len(lasted) != 1 else f'only {noun[:-1]}'} with {need} innings or more in {where}, the {'best' if best else 'worst'} first"
                            + (": against the usual in each competition, added up" if fair else "") + ". The dashed line is the average" + (", and less is better: the shorter the bar, the better" if two.low and not fair else "") + ". What it rests on is at the end.",
                            f"{lead.player}, {words(lead.good)}", "Who does it innings after innings, for a long time.", best_label="Best" if best else "Worst") if lead is not None else {}))
    return SG.clean(dict(lists=lists, four=four, each=each))


# --------------------------------------------------------------------------- 47A · who held the throne
def throne(steps: pd.DataFrame, end, mine: list[str]) -> dict:
    """Each time the record stood, as a reign: who held it, with what, and for how long. `steps`: seasonal.record_timeline's of one record, `end`: today (the career's
    latest day), or a picked season's last."""
    days = [(s.until if pd.notna(s.until) else end) - s.date for s in steps.itertuples()]
    big = [str(s.value).split(" (", 1) for s in steps.itertuples()]                 # "846 (20 inns, 2036)": the figure, and what it came from
    reigns = [dict(n=int(s.step) + 1, holder=str(s.holder), team=str(s.team), value=v[0], more=f"({v[1]}" if len(v) > 1 else "", start=s.date, until=s.until if pd.notna(s.until) else None, days=max(int(d.days), 0), long=_long(max(int(d.days), 0)), id=s.match_id,
                   player=str(s.holder) != str(s.team), mine=str(s.team) in set(mine)) for s, d, v in zip(steps.itertuples(), days, big)]
    most, now = max(reigns, key=lambda r: r["days"]), reigns[-1]
    held = {}
    for r in reigns:
        held[r["holder"]] = held.get(r["holder"], 0) + 1
    many = max(held, key=held.get)
    tell = (f"{now['value']} by {now['holder']} has stood for {now['long']}, never beaten." if len(reigns) == 1 else
            f"It has been beaten {often(len(reigns) - 1)}. {now['value']} by {now['holder']} has stood for {now['long']}"
            + (", longer than any before it." if most is now else f"; the longest was {most['value']} by {most['holder']}, {most['long']}.") + (f" {many} set it {often(held[many])}." if held[many] > 1 else ""))
    return dict(reigns=reigns, tell=tell, start=steps.date.iloc[0], end=end)


def _long(days: int) -> str:
    """How long a reign lasted: "8 days", "5 months", "10.8 years"."""
    years = f"{days / 365.25:.1f}"
    return counted(days, "day") if days < 60 else counted(round(days / 30.44), "month") if days < 700 else f"{years[:-2] if years.endswith('.0') else years} years"


# --------------------------------------------------------------------------- 48B · what it would take
def _word(chance: float) -> tuple[str, str]:
    chance = round(chance)          # (by the figure as it's printed: "very unlikely, 3%" and "nobody has as much as a 3% chance", of 2.7%, 30 December)
    return ("on course", "good") if chance >= 50 else ("within reach", "near") if chance >= 20 else ("a long shot", "far") if chance >= 3 else ("very unlikely", "no")


def takes(career, section: str, ups: dict | None, rows: int = 8) -> list[dict]:
    """A chart for runs and one for wickets: what each player usually does in a match, and what they'd need in every one left to break the season's record."""
    t = LL.it_would_take(career, section, ups, rows)
    out = []
    for what, x in t.items():
        if x.empty:
            out.append(dict(what=what, rows=[], none=f"Nobody has played enough yet to say, or there's no {what} record to break."))
            continue
        dec = 0 if what == "runs" else 1
        rec = int(x.record.iloc[0])
        holder = ", ".join(str(x.record_holder.iloc[0])[:-1].rsplit(" (", 1))          # "C Green, 2027" (a name of two sides keeps its own: "K Starc (Yorkshire), 2027", 30 December)
        said = []
        for r in x.itertuples():
            word, tone = _word(r.chance)
            said.append(dict(player=r.player, team=r.team, usual=float(r.usual), need=float(r.need), chance=float(r.chance), word=word, tone=tone, says=_pc(r.chance), now=int(r.so_far), left=int(r.left), matches=int(r.matches), projected=int(r.projected), by=r.by))
        a = x.iloc[0]
        tell = f"{a.player} has the best chance, {_pc(a.chance)}: {a.need:.{dec}f} a match needed where {a.usual:.{dec}f} is usual."
        if a.chance >= 99.95:
            tell = f"{a.player} has already broken it, with {counted(int(a.so_far), what[:-1])}."
        elif not any(round(c) >= 3 for c in x.chance):
            tell = f"The record looks safe: nobody has as much as a 3% chance. {a.player} comes closest, needing {a.need:.{dec}f} a match where {a.usual:.{dec}f} is usual."
        out.append(dict(what=what, dec=dec, rows=said, record=rec, holder=holder, tell=tell, best=f"{a.player}, {_pc(a.chance)} (now {int(a.so_far):,}, on course for {counted(int(a.projected), what[:-1])})"))
    return out


def takes_lines(blocks: list[dict]) -> dict:
    """The three lines for all of them: said once, however many competitions are ticked."""
    best = [(b["section"] + ": " if len(blocks) > 1 else "") + "; ".join(p["best"] for p in b["parts"] if p.get("best")) for b in blocks if any(p.get("best") for p in b["parts"])]
    return SG.lines("For each player likeliest to beat the season's record: what they usually do in a match of their side's (blue), and what they'd need in every one still to come (the red outline). The more the outline sticks "
                    "out past the bar, the harder it is.", ". ".join(best), "Whether a season's record can fall, and who could do it.", best_label="Best chance")


def _pc(v: float) -> str:
    return "under 1%" if v < 0.95 else "over 99%" if v > 99 else f"{v:.0f}%"

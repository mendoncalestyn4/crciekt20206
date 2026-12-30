"""A bowler's picked charts in words (the owner's picks of 30 December, design/chart-ideas/README.md): now against their usual (61E), series by series (61F), how they take wickets
(62A) and a card for each season (70A) on the player page; what kind of spell was it (61G), what a spell brings (61H), who they get, and how (62D) and against the season's usual
(70B) in Insights, A player up close. The sums are ccstats/bowlerlook.py's; "the usual bowler" is always the usual one in the same competitions."""

from __future__ import annotations

import pandas as pd

from ccstats import bowlerlook as BO
from ccstats import form as F
from ccstats.bygroup import at_matches
from ccstats.marks import series_key
from ccstats.stats import as_word, counted, often, plain

from . import styleguide as SG
from .playerlook import pct
from ccstats.stats import on_day

f1, f2 = plain, lambda v: plain(v, 2)
LEANS = 0.6            # this far from their usual, in the size of luck, is going well (or quietly) though not yet in form (or out of it)
STATES = {"hot": "In form", "well": "Going well", "same": "About as usual", "quiet": "Going quietly", "cold": "Out of form", "early": "Early days"}
WORD = {"caught": "caught", "bowled": "bowled", "lbw": "lbw", "stumped": "stumped"}
PARTS = (("top", "Top order", "1 to 3"), ("middle", "Middle order", "4 to 7"), ("tail", "The tail", "8 to 11"))
KINDS = (("winner", "Match-winner", "wickets, and tight"), ("dear", "Dear, but strikes", "wickets, and runs"), ("quiet", "Keeps it quiet", "tight, without the wickets"),
         ("bad", "A day to forget", "dear, without the wickets"))


def usual_word(secs) -> str:
    return f"the usual {as_word(secs[0])} bowler" if len(secs) == 1 else "the usual bowler of each competition"


def _bar(better: str, now, own, usual) -> dict:
    """Where the marks stand on a line from worse (0) to better (100): every mark on it, the usual a little left of the middle."""
    known = [v for v in (now, own, usual) if v is not None]
    if not known:
        return dict(lo=0.0, hi=1.0)
    u = usual if usual else max(known)
    if better == "more":
        return dict(lo=0.0, hi=max(2.4 * u, 1.12 * max(known), 0.5))
    return dict(lo=max(1.38 * u, 1.06 * max(known)), hi=min(0.35 * u, 0.9 * min(known)))


# --------------------------------------------------------------------------- 61E · now against their usual
def against_usual(career, secs, player: str, spells: pd.DataFrame, ids=None) -> dict:
    got = BO.now(career, secs, player, spells, ids)
    five, now, own, us, z = got["five"], got["now"], got["own"], got["usual"], got["z"]
    n, k = got["n"], len(five)
    state = "early" if z is None else "hot" if F.arrow(z) == F.UP else "cold" if F.arrow(z) == F.DOWN else "well" if z >= LEANS else "quiet" if z <= -LEANS else "same"
    rows = []
    for key, name, better, dec in (("wickets", "Wickets an innings", "more", 1), ("average", "Runs for each wicket", "fewer", 1), ("economy", "Runs an over", "fewer", 2)):
        v, o, u = now[key], own and own[key], us[key]
        first = o if o is not None else u
        good = None if v is None or first is None or round(v, dec) == round(first, dec) else (v > first) == (better == "more")
        rows.append(dict(key=key, name=name, better=better, dec=dec, now=v, own=o, usual=u, good=good, **_bar(better, v, o, u)))
    over = "their last five innings" if k == 5 and n > 5 else f"the {counted(n, 'innings')} they've bowled" if n > 1 else "the one innings they've bowled"
    w, a, e = (rows[i]["now"] for i in range(3))
    has = f"{f1(w)} wickets an innings" + ("" if a is None else f", {f1(a)} runs each") + f" and {f2(e)} an over"
    beside_ = "" if own is None else f", where {f1(own['wickets'])}" + ("" if own["average"] is None else f", {f1(own['average'])}") + f" and {f2(own['economy'])} are their own usual"
    luck = {"hot": "Among the best tenth of what five innings of theirs give: more than a good run of luck.", "cold": "Among the worst tenth of what five innings of theirs give.",
            "well": "Better than their usual, but five innings can do that by luck.", "quiet": "Below their usual, but five innings can do that by luck.", "same": "Nothing out of the ordinary for them.",
            "early": f"Too few innings before them in the same competition to say whether that's form ({F.EARLIER} are needed)." if n > 5 else "From the sixth innings on their last five stand beside the rest."}[state]
    top = max(five.itertuples(), key=lambda r: (r.wickets, -r.runs))
    return dict(state=state, word=STATES[state], n=n, last=[dict(w=int(r.wickets), runs=int(r.runs), opp=r.opposition, date=f"{r.date:%Y-%m-%d}", id=str(r.match_id), section=r.section) for r in five.iloc[::-1].itertuples()],
                rows=rows, tell=f"{over[0].upper() + over[1:]}: {has}{beside_}. {luck}",
                **SG.lines(f"Three lines, each from worse to better. The gold mark is {over}" + ("" if own is None else ", the white one all of their bowling here") + f", the grey one {usual_word(secs)}"
                           + (" (each innings by its own competition)" if len(secs) > 1 else "") + ".",
                           f"{int(top.wickets)}/{int(top.runs)} v {top.opposition}, {on_day(top.date)}", "Whether they're taking wickets right now. In form or out of it goes by the wickets, as the arrows everywhere on the site do.",
                           best_label="Best of these", best_id=top.match_id))


# --------------------------------------------------------------------------- 61F · series by series
def series(career, secs, player: str, spells: pd.DataFrame) -> dict:
    """Every series they bowled in, or a league's season: a column an innings and a ball for each wicket; under it the wickets and what each cost, beside all of their bowling in the same competitions."""
    m = career.matches.iloc[at_matches(career, spells.match_id)]
    keys = series_key(m).to_numpy()
    own = {s: BO.figures(g) for s, g in spells.groupby("section")}
    rows = []
    for key, g in spells.groupby(pd.Series(keys, index=spells.index), sort=False):
        x = m.iloc[spells.index.get_loc(g.index[0])]
        one = bool(x.series_id)
        w, r = int(g.wickets.sum()), int(g.runs.sum())
        mine = BO.beside(g, own)["average"]
        cost = r / w if w else None
        rows.append(dict(name=g.opposition.iloc[0] if one else x.event, team=g.opposition.iloc[0] if one else "", comp="" if one else x.event, year=str(g.date.iloc[0].year) if one else str(x.season),
                         section=x.section if len(secs) > 1 and one else "", innings=[dict(w=int(q.wickets), runs=int(q.runs), opp=q.opposition, id=str(q.match_id)) for q in g.itertuples()],
                         wickets=w, runs=r, average=cost, own=mine, good=None if mine is None or (cost is None and r <= mine) or (cost is not None and round(cost, 1) == round(mine, 1)) else cost is not None and cost < mine))
    said = lambda q: f"{counted(q['wickets'], 'wicket')}" + (f" at {f1(q['average'])}" if q["average"] is not None else "") + f" {'against' if q['team'] else 'in' if q['name'].startswith('The ') else 'in the'} {q['name']}{' in' if q['team'] else ''} {q['year']}"   # noqa: E731
    real = [q for q in rows if q["wickets"] >= 3]
    best = min(real, key=lambda q: (q["average"] / (q["own"] or 1), -q["wickets"]), default=None)
    last = rows[-1]
    tell = "" if len(rows) < 2 or best is None else f"The latest was the best of them: {said(last)}." if best is last else f"The best was {said(best)}; the latest, {said(last)}."
    whole = BO.figures(spells)["average"]
    return dict(rows=rows, own=whole, tell=tell,
                **SG.lines("Every series they bowled in, and every season of a league or a cup: a column for each innings and a ball for each wicket (gold: four or more). Under it the wickets and what each one cost: green is cheaper than "
                           + ("their own " + (f1(whole) if whole is not None else "usual") + " here" if len(secs) == 1 else "their own usual in the same competition") + ", red dearer.",
                           said(best) if best else "", "Which series they won you, and which got away.", best_label="Best series"))


# --------------------------------------------------------------------------- 62A · four ways, against the usual
def ways(career, secs, player: str, ids) -> dict | None:
    mine = BO.gone(career, secs, player, ids)
    if mine.empty:
        return None
    rows, n = BO.ways(career, secs, mine, ids), len(mine)
    top = max(rows, key=lambda r: r["n"])
    far = sorted((r for r in rows if r["state"] != "same" and r["way"] in WORD), key=lambda r: (r["state"].startswith("bit"), -abs(r["share"] - r["usual"])))
    more = next((r for r in far if r["state"].endswith("more")), None)
    advice = {"caught": "They get batters to hit it in the air: give them slips and a full ring.", "bowled": "They hit the stumps: a straight field, and attack.", "lbw": "They hit the pads: a straight field, and attack.",
              "stumped": "They beat batters down the pitch: keep the wicketkeeper up."}
    big = more or (far[0] if far else None)
    fact = "" if big is None else f"{'More' if big is more else 'Fewer'} {WORD[big['way']]} than usual: {pct(big['share'])}, where {pct(big['usual'])} is usual"
    tell = "About the usual mix." if big is None else f"{fact}, but luck alone could give that." if big["state"].startswith("bit") else f"{fact}, more than luck would give." + (f" {advice[more['way']]}" if more else "")
    return dict(rows=[dict(way=r["way"], n=r["n"], share=100 * r["share"], usual=100 * r["usual"], state=r["state"]) for r in rows], n=n, tell=tell,
                **SG.lines(f"Their wickets by kind, each with the share {usual_word(secs)} gets that way (the white mark): green when they get more of them so, red when fewer.",
                           f"{WORD.get(top['way'], top['way'])}: {top['n']:,} of {n:,} ({top['n'] / n * 100:.0f}%)", "How they get batters out, and so the field to set for them.", best_label="Most often"))


# --------------------------------------------------------------------------- 70A and 70B · season by season
def _seasons(career, secs, spells, label) -> list[dict]:
    rows = BO.seasons(career, secs, spells, label)
    for r in rows:
        # (as far from the usual as the two figures as printed are)
        a, u = r["average"], r["usual"]
        r["off"] = None if a is None or not u else round((round(a, 1) / round(u, 1) - 1) * 100)
        r["text"] = f"{r['best']['w']}/{r['best']['runs']}"
    return rows


def _far(off: int) -> str:
    return "level with the usual" if off == 0 else f"{abs(off)}% cheaper" if off < 0 else f"{off / 100 + 1:.1f}× the cost" if off >= 150 else f"{off}% dearer"


def season_cards(career, secs, spells: pd.DataFrame, label=None) -> dict:
    rows = _seasons(career, secs, spells, label)
    known = [r for r in rows if r["off"] is not None]
    up, best = [r for r in known if r["off"] < 0], min((r for r in known if r["wickets"] >= 3), key=lambda r: (r["off"], -r["wickets"]), default=None)
    tell = "" if not known else ((f"{'Cheaper' if up else 'Not cheaper'} than the usual bowler in their one season here" if len(known) == 1 else "Cheaper than the usual bowler every season" if len(up) == len(known) else
                                  "Cheaper than the usual bowler in none of their seasons here" if not up else
                                  f"Cheaper than the usual bowler in {len(up)} of {len(known)} seasons") + "."
                                 + (f" {best['season']} is the {'best so far against' if best['off'] < 0 else 'closest to'} the usual: {counted(best['wickets'], 'wicket')} at {f1(best['average'])}" + (", from one match only." if best["matches"] == 1 else ".") if best and len(known) > 1 else ""))
    top = max(rows, key=lambda r: (r["wickets"], -r["runs"]))
    return dict(rows=[dict(r, said="no wicket yet" if r["off"] is None else _far(r["off"])) for r in rows], tell=tell,
                **SG.lines(f"A card for each season: a ball for every wicket, what each one cost, and what one cost {usual_word(secs)} that season.",
                           f"{top['season']}: {counted(top['wickets'], 'wicket')} at {f1(top['average'])}" if top["wickets"] else "none taken yet", "Whether they're getting better or fading, with a season of high scores allowed for.",
                           best_label="Most wickets"))


def season_usual(career, secs, spells: pd.DataFrame, label=None) -> dict | None:
    rows = [r for r in _seasons(career, secs, spells, label) if r["off"] is not None][::-1]
    if not rows:
        return None
    up, best, worst = [r for r in rows if r["off"] < 0], min(rows, key=lambda r: r["off"]), max(rows, key=lambda r: r["off"])
    tell = (f"{_far(rows[0]['off'])[0].upper() + _far(rows[0]['off'])[1:]}{'' if rows[0]['off'] == 0 else ' than the usual bowler'}." if len(rows) == 1 and rows[0]["off"] < 150 else
            f"Better than the usual bowler every season, and by the most in {best['season']}." if len(up) == len(rows) else
            f"Dearer than the usual bowler every season, the least so in {best['season']}." if not up and best["off"] > 0 else
            f"Better than the usual bowler in {len(up)} of {len(rows)} seasons: the furthest ahead in {best['season']}, the furthest behind in {worst['season']}.")
    return dict(rows=rows, tell=tell, **SG.lines(f"What a wicket cost them each season (the coloured bar) beside what it cost {usual_word(secs)} that season (grey), the latest first. Shorter is better.",
                                                 f"{best['season']}: {f1(best['average'])} runs a wicket, {f1(best['usual'])} usually", "How good a season really was: thirty runs a wicket is a fine one when everybody pays forty.", best_label="Best against the usual"))


# --------------------------------------------------------------------------- 61G · what kind of spell was it?
def spell_kinds(career, secs, player: str, spells: pd.DataFrame, ids=None) -> dict:
    d = BO.kinds(career, secs, spells, ids).reset_index(drop=True)
    tight, hit = d.cost <= 1, d.up >= 0
    which = pd.Series("bad", index=d.index).mask(tight & ~hit, "quiet").mask(~tight & hit, "dear").mask(tight & hit, "winner")
    n = len(d)
    count = {k: int((which == k).sum()) for k, _, _ in KINDS}
    five = which.tail(5)
    most = max(KINDS, key=lambda k: count[k[0]])
    alone = sum(v == count[most[0]] for v in count.values()) == 1
    is_the = {"winner": "a match-winner's spell", "dear": "dear, but with the wickets", "quiet": "tight, without the wickets", "bad": "a day to forget"}
    tell = f"{count[most[0]]:,} of {n:,} {'was' if count[most[0]] == 1 else 'were'} {is_the[most[0]]}{', the most of the four' if alone else ''}" + (f"; of the last five, {int((five == most[0]).sum()) or 'none'}." if n > 5 else ".")
    u, one = BO.usuals(career, secs, ids)[secs[0]], len(secs) == 1
    need = int(d.need.iloc[0]) if one else None
    best = d.assign(_k=d.wickets * 1000 - d.runs)[which == "winner"].sort_values("_k", kind="stable")
    top = None if best.empty else best.iloc[-1]
    return dict(rows=[dict(w=int(r.wickets), runs=int(r.runs), economy=float(r.economy), cost=None if pd.isna(r.cost) else float(r.cost), up=int(r.up), kind=k, opp=r.opposition, date=f"{r.date:%Y-%m-%d}", id=str(r.match_id))
                      for r, k in zip(d.itertuples(), which)],
                kinds=[dict(key=k, name=s, what=w, n=count[k]) for k, s, w in KINDS], n=n, need=need, economy=u["economy"] if one else None, usual=u["wickets"] if one else None, tell=tell,
                **SG.lines("Every innings they bowled, by the wickets it brought (up) and the runs it cost an over (across, tight on the left). Gold are the last five, 1 the newest. "
                           + (f"The lines are {usual_word(secs)}: {need} {'wicket' if need == 1 else 'wickets'} or more is better than the usual innings ({f1(u['wickets'])}), and {f2(u['economy'])} an over is the usual cost." if one else
                              "The lines are the usual bowler, each innings by its own competition."),
                           "" if top is None else f"{int(top.wickets)}/{int(top.runs)} v {top.opposition}, {on_day(top.date)}", "What to expect when they come on: wickets, a quiet end, or a gamble.",
                           best_label="Best of the match-winners", best_id=None if top is None else top.match_id))


# --------------------------------------------------------------------------- 61H · what a spell brings
def spell_brings(career, secs, player: str, spells: pd.DataFrame, ids=None) -> dict:
    rows = BO.reach(career, secs, spells, ids)
    n, a, b = len(spells), rows[0], rows[1]
    tell = (f"{'Count on a wicket' if a['share'] >= a['usual'] and a['share'] >= 0.6 else 'A wicket often' if a['share'] >= 0.6 else 'Not one to count on for a wicket' if a['share'] < 0.4 else 'A wicket about every other time'}: "
            f"{pct(a['share'])} of their innings bring one (usually {pct(a['usual'])}), and {pct(b['share'])} two or more (usually {pct(b['usual'])}).")
    big = next((r for r in reversed(rows) if r["n"]), None)
    return dict(rows=[dict(r, share=100 * r["share"], usual=100 * r["usual"]) for r in rows], n=n, last=min(n, 10), tell=tell,
                **SG.lines(f"How often an innings brings them at least one wicket, two, three and so on. The white line is {usual_word(secs)}" + ("" if n <= 10 else "; under each, the same over their last ten") + ".",
                           f"{big['at']} or more: {often(big['n'])} in {counted(n, 'innings')}" if big else "", "How many wickets you can count on when they're picked.", best_label="Biggest hauls"))


# --------------------------------------------------------------------------- 62D · who they get, and how
def whose(career, secs, player: str, ids) -> dict | None:
    mine = BO.gone(career, secs, player, ids)
    if mine.empty:
        return None
    by, n = BO.whose(mine), len(mine)
    ways_ = [*BO.WAYS, *[h for h in mine.how_out.value_counts().index if h not in BO.WAYS]]
    rows = [dict(key=k, name=s, where=w, cells=[int(by.get((k, h), 0)) for h in ways_], n=sum(int(by.get((k, h), 0)) for h in ways_)) for k, s, w in PARTS]
    real = rows[0]["n"] + rows[1]["n"]
    k, h = max(by, key=lambda x: (by[x], x))
    where = {"top": "the top order", "middle": "the middle order", "tail": "the tail"}
    return dict(ways=ways_, rows=rows, all=[sum(r["cells"][i] for r in rows) for i in range(len(ways_))], n=n, tell=f"{real:,} of {n:,} {'is a real batter' if real == 1 and n == 1 else 'are real batters'} (1 to 7), {rows[2]['n']} from the tail.",
                **SG.lines("Across: how they got them. Down: where the batter bats. The brighter the box, the more wickets.", f"{where[k]}, {WORD.get(h, h)}: {by[(k, h)]}", "Whether their wickets are the ones that matter, and how each part of the order falls to them.", best_label="Most often"))


def up_close(career, secs, player: str, spells: pd.DataFrame, ids, label=None) -> dict:
    """The four in Insights."""
    return dict(kinds=spell_kinds(career, secs, player, spells, ids), brings=spell_brings(career, secs, player, spells, ids), whose=whose(career, secs, player, ids),
                seasons=season_usual(career, secs, spells, label))

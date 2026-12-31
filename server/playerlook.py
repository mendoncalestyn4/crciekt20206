"""The player page's picked charts in words (the owner's picks of 23 December, design/chart-ideas/README.md): the ground (22A),
five ways to go (23A), runs, average and hundreds in one (24B), four questions about every innings and who finishes the job
(25E, 25H), head to head, four times (26D), where they batted, and how it went (27B), four scoreboards (28E), favourites and
nightmares (29A); and, in Insights, the bowler's plan (23D), every situation, every format (28G) and the wheel of opponents
(29D); and the career's story: in three acts (30E), impact and rank in one (30F), the five greatest matches (30G). The sums are ccstats/batterlook.py's and storylook.py's. "The usual batter" is always the usual one in the same places in the order in the
same competitions, so any competitions can be ticked together."""

from __future__ import annotations

import pandas as pd

from ccstats import batterlook as BL
from ccstats import matchstory as MS
from ccstats import storylook as SL
from ccstats import walkin as WK
from ccstats import whatfor as WF
from ccstats.stats import average, counted, plain

from . import styleguide as SG
from ccstats.stats import on_day

USUAL = "the usual batter in the same places in the order"
FEW_PLACE = 5         # a season at a place in the order with fewer innings than this is drawn grey
WORDS = {2: "two", 3: "three", 4: "four", 5: "five"}
SAY = {"caught": "caught", "bowled": "bowled", "lbw": "lbw", "run out": "run out", "stumped": "stumped"}


def f1(v) -> str:
    return plain(v)


def pct(v, d: int = 0) -> str:
    return "–" if v is None or pd.isna(v) else f"{100 * v:.{d}f}%"


def hundred(parts: list[float]) -> list[int]:
    """Shares in whole numbers that still add up to 100 (the ones cut furthest get the odd points back)."""
    low = [int(p) for p in parts]
    for i in sorted(range(len(parts)), key=lambda i: low[i] - parts[i])[:100 - sum(low)]:
        low[i] += 1
    return low


def score(runs: int, out: bool) -> str:
    return f"{runs}{'' if out else '*'}"


def mine_of(career, secs, player: str, ids) -> pd.DataFrame:
    """The player's own innings in these matches, as every innings of their competitions is kept (ccstats/luckgroups.py)."""
    return BL.of_theirs(career, secs, player, ids)


def pool(career, secs, ids, least: int = 400):
    """The matches the usual batter is worked out from: those on the page when there's enough cricket in them, else every
    season of these competitions (None)."""
    if ids is None:
        return None
    return ids if BL.how_many(career, secs, ids) >= least * len(secs) else None


# --------------------------------------------------------------------------- 22A · the ground
def ground(career, secs, player: str, ids) -> dict:
    d = mine_of(career, secs, player, ids)
    got = BL.runs_from(career, secs, d, pool(career, secs, ids))
    n4, n6 = int(d.fours.sum()), int(d.sixes.sum())
    out = dict(fours=n4 * 4, sixes=n6 * 6, running=int(d.runs.sum()) - n4 * 4 - n6 * 6, n4=n4, n6=n6)
    if got is None:
        return dict(out, empty=True, for_="How they score: a boundary hitter, or someone who works the ones and twos.")
    w4, w6, wr = hundred([got["four"], got["six"], got["run"]])
    out.update(share=dict(four=got["four"], six=got["six"], run=got["run"]), whole=dict(four=w4, six=w6, run=wr), usual=got["usual"])
    part = max((("fours", out["fours"], w4), ("sixes", out["sixes"], w6), ("running", out["running"], wr)), key=lambda x: x[1])
    u = got["usual"]
    gap = {} if u is None else {"in fours": got["four"] - u["four"], "in sixes": got["six"] - u["six"], "run between the wickets": got["run"] - u["run"]}
    big = sorted((k for k in gap if abs(gap[k]) >= 3), key=lambda k: -abs(gap[k]))
    tell = "" if u is None else (f"About the usual mix: {w4}% in fours, {w6}% in sixes and {wr}% run." if not big else
                                 f"{'More' if gap[big[0]] > 0 else 'Less'} {big[0]} than usual: { {'in fours': w4, 'in sixes': w6}.get(big[0], wr)}% of their runs, against "
                                 f"{u[{'in fours': 'four', 'in sixes': 'six'}.get(big[0], 'run')]:.0f}%.")
    return dict(out, tell=tell, is_="The ground is all of their runs: the middle is what they ran, the outfield fours and beyond the rope sixes, each part as big as "
                f"its share. Beside it, {USUAL}.",
                best_label="Most runs from", best=f"{part[0]}: {part[1]:,} ({part[2]}%)",
                for_="How they score: a boundary hitter, or someone who works the ones and twos.")


# --------------------------------------------------------------------------- 23A · five ways to go
def ways(career, secs, player: str, ids) -> dict | None:
    d = mine_of(career, secs, player, ids)
    rows = BL.ways_out(career, secs, d, pool(career, secs, ids))
    if not rows:
        return None
    n = sum(r["n"] for r in rows)
    top = max(rows, key=lambda r: r["n"])
    diff = [r for r in rows if r["state"] != "same" and r["usual"] is not None]
    diff.sort(key=lambda r: (r["state"].startswith("bit"), -abs(r["share"] - r["usual"])))
    say_ = lambda r: f"{SAY.get(r['way'], r['way'])} {'a bit ' if r['state'].startswith('bit') else ''}{'more' if r['state'].endswith('more') else 'less'} than usual ({pct(r['share'])}, usually {pct(r['usual'])})"   # noqa: E731
    sure, maybe = [say_(r) for r in diff if not r["state"].startswith("bit")], [say_(r) for r in diff if r["state"].startswith("bit")]
    tell = ("Nothing stands out: every way is about as usual." if not diff else
            "; ".join(sure[:2]) + ", more than luck would give." if sure else
            "Nothing for sure: " + " and ".join(maybe[:2]) + ", but that could be luck.")
    return dict(rows=[dict(way=r["way"], n=r["n"], share=100 * r["share"], usual=None if r["usual"] is None else 100 * r["usual"], state=r["state"]) for r in rows],
                n=n, tell=tell[0].upper() + tell[1:] + ("" if tell.endswith(".") else "."),
                is_=f"How they've been out: a picture for each way, how many times and what share, and how often {USUAL} goes that way.",
                best_label="Most often", best=f"{SAY.get(top['way'], top['way'])}: {top['n']:,} of {n:,} ({top['n'] / n * 100:.0f}%)",
                for_="How bowlers get them out: a weakness to work on with your own players, or to attack in an opponent. In colour: more than luck would give; "
                     "in grey with an arrow: a bit more or less, which could be luck.")


# --------------------------------------------------------------------------- 24B · season by season
def seasons(career, secs, player: str, ids, label) -> dict:
    """`label`: {match id: the season's name on the page}."""
    d = mine_of(career, secs, player, ids)
    rows = BL.seasons(career, secs, d, d.match_id.map(label))
    kinds = {WK.kind(career, s) for s in secs}
    star = "fifty" if kinds == {"t20"} else "hundred" if "t20" not in kinds else "hundred (fifty in the T20s)"
    known = [r for r in rows if r["average"] is not None and r["usual"] is not None]
    up = [r for r in known if r["average"] > r["usual"] + 1e-9]
    top = max(rows, key=lambda r: (r["runs"], r["season"]))
    tell = ("" if not known else f"Better than the usual batter in {len(up)} of {counted(len(known), 'season')}." if len(known) > 1 else
            f"{'Better' if up else 'Not better'} than the usual batter in their one season here.")
    return dict(rows=rows, star=star, tell=tell,
                is_=f"Each season's runs as a bar with a star for every {star}, and the average above it: green over what {USUAL} averaged that season (the small line), red under it.",
                best_label="Best season", best="no runs yet" if not top["runs"] else f"{top['season']}: {counted(top['runs'], 'run')}" + (f", average {f1(top['average'])}" if top["average"] is not None else ", never out"),
                for_="Shows whether they are getting better or fading, season by season.")


# --------------------------------------------------------------------------- 25E and 25H · conversion
def _marks(career, secs) -> tuple[list[tuple[int, ...]], list[tuple[int, int]]]:
    ks = list(dict.fromkeys(WK.kind(career, s) for s in secs))
    return [BL.MARKS[k] for k in ks], [BL.FINISH[k] for k in ks]


def _each(vals) -> str:
    """"50", or "50 (30 in the T20s)" when the competitions' own marks differ (the T20 one is always the smaller)."""
    vals = list(dict.fromkeys(vals))
    return str(vals[0]) if len(vals) == 1 else f"{max(vals)} ({min(vals)} in the T20s)"


def _step(pairs) -> tuple[str, str]:
    """"20 becomes 50", and "T20s: 10 becomes 30" when the competitions' own marks differ."""
    ps = sorted(dict.fromkeys(pairs), reverse=True)
    return f"{ps[0][0]} becomes {ps[0][1]}", f"T20s: {ps[-1][0]} becomes {ps[-1][1]}" if len(ps) > 1 else ""


def convert(career, secs, player: str, ids) -> dict | None:
    d = mine_of(career, secs, player, ids)
    if d.empty:
        return None
    marks, fin = _marks(career, secs)
    qs = BL.questions(career, secs, d, pool(career, secs, ids))
    first = sorted({x[0] for x in marks}, reverse=True)
    asked = [("Do they get in?", (f"reach {first[0]}", f"T20s: reach {first[-1]}" if len(first) > 1 else ""))] + [
        (q, _step((x[i], x[i + 1]) for x in marks)) for i, q in enumerate(("Do they go on?", "Do they finish it?", "Do they go big?"))]
    rows = [dict(ask=a, what=w, t20=t, could=q["could"], did=q["did"], share=None if q["share"] is None else 100 * q["share"], usual=None if q["usual"] is None else 100 * q["usual"],
                 least=None if q["usual"] is None or not q["could"] else 100 * (q["usual"] * (1 - q["usual"]) / q["could"]) ** .5)
            for (a, (w, t)), q in zip(asked, qs)]
    known = [(r, r["share"] - r["usual"]) for r in rows if r["share"] is not None and r["usual"] is not None and r["could"] >= 5]
    edge = max(known, key=lambda x: abs(x[1])) if known else None
    word = {0: "getting in", 1: "going on", 2: "finishing it", 3: "going big"}
    best = "too few innings to say yet" if edge is None else (f"{word[rows.index(edge[0])]}: {counted(edge[0]['share'], 'time')} in 100, usually {edge[0]['usual']:.0f}")
    out = dict(rows=rows, is_=f"Four questions about every innings: how many times in 100 they take each step, out of the times they could, beside {USUAL}.",
               best_label="Biggest gap", best=best, for_="Shows whether they turn starts into big scores, and where they stop.")
    g = BL.finishers(career, secs, ids)
    least = BL.finish_least(g)
    listed = g[g.chances >= least].reset_index(drop=True)
    place = listed.gap.round(9).rank(method="min", ascending=False).astype(int) if len(listed) else listed.gap      # (level ones share the place)
    me = listed.index[listed.player == player]
    own = g[g.player == player]
    a, b = _each(k[0] for k in fin), _each(k[1] for k in fin)
    single = len(secs) == 1
    row = lambda i, r: dict(place=int(place[i]), player=r.player, team=str(r.team), chances=int(r.chances), done=int(r.done), share=100 * float(r.share), usual=100 * float(r.usual), me=r.player == player)   # noqa: E731
    keep = [] if listed.empty else sorted({*range(min(8, len(listed))), *(int(i) for i in me), *range(max(0, len(listed) - 2), len(listed))})
    out["finish"] = None if listed.empty else dict(
        rows=[row(i, listed.loc[i]) for i in keep], of=len(listed), least=least, start=a, end=b, mine=None if len(me) or own.empty else dict(chances=int(own.chances.iloc[0]), done=int(own.done.iloc[0])),
        usual=100 * float(listed.expect.sum() / listed.chances.sum()), single=single,
        is_=f"Everybody who has made {least} or more scores of {a} here, by how often they turn one into {b}"
            + ("" if single else ", each competition against its own usual") + ". The gold part of a bar is the ones they finished.",
        best_label="Who finishes most",
        best=(lambda r: f"{r.player}, {pct(r.share)} ({int(r.done)} of {int(r.chances)})")(listed.loc[0]) + (
            "" if not len(me) or me[0] == 0 else f" · {player} {SG._ordinal(int(place[me[0]]))} of {len(listed)}, {pct(listed.share[me[0]])}"),
        for_="Who to trust to make a start count.")
    return out


# --------------------------------------------------------------------------- 27B · where they batted, and how it went
def places(career, secs, player: str, ids, label) -> list[dict]:
    d = mine_of(career, secs, player, ids)
    return BL.places(career, secs, d, d.match_id.map(label))


# --------------------------------------------------------------------------- 28E · four scoreboards
def walked_into(career, secs, player: str, ids) -> dict:
    d = mine_of(career, secs, player, ids)
    got = BL.walked_into(career, secs, d, pool(career, secs, ids))
    kinds = [WK.kind(career, s) for s in secs]
    stars = "fifties" if set(kinds) == {"t20"} else "hundreds" if "t20" not in kinds else "big scores"
    # what each board means, at the wicket its own score is told for, in each competition ticked (three at most are said)
    said = [[] if b is None else [dict(section=s, words=w) for s in secs[:3] if (w := WK.words(career, s, b["down"])[i])] for i, b in enumerate(got["boards"])]
    boards = [None if b is None else dict(name=WK.QUARTERS[i], n=b["n"], average=b["average"], usual=b["usual"], at=f"{b['at']:.0f}/{b['down']}", stars=b["stars"], runs=b["runs"],
                                          outs=b["outs"], least=None if b["usual"] is None or not b["outs"] else b["usual"] / b["outs"] ** .5, best=dict(score=score(b["best"]["runs"], b["best"]["out"]), at=f"{b['best']['at']}/{b['best']['down']}", opp=b["best"]["opp"], id=b["best"]["id"]),
                                          means=said[i]) for i, b in enumerate(got["boards"])]
    live = [b for b in boards if b and b["average"] is not None and b["usual"] is not None and b["n"] >= 5]
    best = max(live, key=lambda b: b["average"] - b["usual"]) if live else None
    tell = ""
    if len(live) >= 2:
        worst = min(live, key=lambda b: b["average"] - b["usual"])
        gap = lambda b: b["average"] - b["usual"]   # noqa: E731
        side = lambda b: b["name"].lower()   # noqa: E731
        line = lambda b: f"{f1(b['average'])}, others {f1(b['usual'])}"   # noqa: E731
        if gap(best) <= 0:
            tell = f"Below the others in their place whatever the position: closest when the side is {side(best)} ({line(best)}), furthest when it's {side(worst)} ({line(worst)})."
        else:
            tell = (f"Most use when the side is {side(best)}: {f1(best['average'])}, where others average {f1(best['usual'])}. "
                    + (f"Least when it's {side(worst)}: {f1(worst['average'])} against {f1(worst['usual'])}." if gap(best) - gap(worst) >= 3 else "There's little between the four."))
    op = got["opening"]
    # (the one the sentence names too, and only out of two with innings enough: "Best when the side is on top: 54.0 in 1 innings", under "Most use when the side is behind", until 30 December)
    top, only = best if len(live) >= 2 else None, live[0] if len(live) == 1 and (not op or live[0]["n"] > op["n"]) else None
    if op:
        op = dict(op, least=op["usual"] / op["outs"] ** .5 if op["usual"] is not None and op["outs"] else None)
    if op and not tell:
        tell = f"They open, so they walk in with nothing on the board: {f1(op['average'])}" + (f", where others who open average {f1(op['usual'])}." if op["usual"] is not None else " on average.") if op["average"] is not None else ""
    return dict(boards=boards, opening=op, unknown=got["unknown"], stars=stars, tell=tell,
                is_="What they average when they walk in with the side in trouble, behind, ahead or on top. What's good and what's bad is worked out for each competition: every score at the "
                    "fall of that wicket, cut into four equal quarters.",
                best_label="Best when the side is" if top or only or not op or op["average"] is None else "Opening the innings",
                best=(f"{top['name'].lower()}: {f1(top['average'])} in {top['n']} innings, others {f1(top['usual'])}" if top else
                      f"{f1(op['average'])} in {op['n']} innings, others who open {f1(op['usual'])}".removesuffix(", others who open –") if op and op["average"] is not None and not only else
                      f"too early to say: 5 innings only when it's {only['name'].lower()} so far ({f1(only['average'])}, others {f1(only['usual'])})" if only else
                      "too early to say (under 5 innings coming in at each)"),
                best_name=None if top is None else top["name"],
                for_="Shows whether they handle pressure. Others are the usual batter in the same place in the order from the same position; the score comes from the fall of wickets "
                     "(the number 5 walks in when the 3rd wicket falls).")


def situations(career, secs, player: str, ids=None) -> list[dict]:
    """28G: a row for each competition: coming in with the side in trouble (its worst quarter), about level (the middle two) and
    on top (its best quarter)."""
    out = []
    for s in secs:
        d = mine_of(career, [s], player, ids)
        if d.empty:
            continue
        b = BL.walked_into(career, [s], d, None)["boards"]
        cells = []
        for name, qs in (("In trouble", (0,)), ("About level", (1, 2)), ("On top", (3,))):
            got = [b[q] for q in qs if b[q] is not None]
            n, runs, outs = sum(x["n"] for x in got), sum(x["runs"] for x in got), sum(x["outs"] for x in got)
            known = [(x["usual"], x["n"]) for x in got if x["usual"] is not None]
            big = max(got, key=lambda x: x["n"]) if got else None
            cells.append(dict(name=name, n=n, average=runs / outs if outs else None, usual=(u := sum(u * k for u, k in known) / sum(k for _, k in known) if known else None),
                              least=u / outs ** .5 if u is not None and outs else None, at=None if big is None else f"{big['at']:.0f}/{big['down']}"))
        out.append(dict(section=s, cells=cells))
    return out


# --------------------------------------------------------------------------- 29A · favourites and nightmares
def against(career, secs, player: str, ids) -> dict:
    d = mine_of(career, secs, player, ids)
    rows = BL.opponents(d)
    own = average(d.runs.sum(), d.out.sum())
    own, single = None if own != own else own, len(secs) == 1
    there = BL.level(career, secs, d)
    met = d.section.map(there).groupby(d.opposition.astype(str)).mean() if len(d) else {}
    rows = [dict(r, level=(lambda x: None if x is None or x != x else float(x))(met.get(r["team"]))) for r in rows]
    rows = [dict(r, shelf=BL.shelf(r["ratio"], r["average"], r["level"])) for r in rows]
    names = [n for _, n in BL.SHELVES]
    low = there.get(secs[0]) if single else None          # (a nightmare is under the usual batter's average too)
    known = [r for r in rows if r["average"] is not None]
    dec = 2 if own is not None and own < 2 else 1          # (a number eleven who averages 0.54 had a shelf for "0.5 to 0.5", 30 December)
    f1 = lambda v: plain(v, dec)      # noqa: E731

    def said(e: float) -> str:          # (an average just under an edge that rounds to the same figure isn't "9.0, under 9.0": the edge is said a tenth higher, 30 December)
        v = round(e, dec)
        return f1(v + 10 ** -dec if any(r["average"] < e - 1e-9 and round(r["average"], dec) >= v for r in known) and not any(r["average"] >= e - 1e-9 and round(r["average"], dec) <= v for r in known) else v)
    edge = [said(min(own * lo, low) if lo == 0.87 and low is not None else own * lo) if own is not None else "" for lo, _ in BL.SHELVES]
    says = ([f"{edge[0]} and more", f"{edge[1]} to {edge[0]}", f"{edge[2]} to {edge[1]}", f"under {edge[2]}"] if single and own is not None else
            ["a quarter better or more", "better than usual", "about their usual", "worse, and under the usual batter"])
    enough = next((x for x in ([r for r in known if r["innings"] >= n] for n in (BL.FEW, 3, 2)) if x), [])
    hi = max(enough, key=lambda r: (r["ratio"], r["team"])) if len(enough) > 1 or len(known) == 1 and enough else None          # (the only side met often enough isn't the best one: 62.4, with 87.2 over them all, 30 December)
    lo = min(enough, key=lambda r: (r["ratio"], r["team"])) if len(enough) > 1 else None
    line = lambda r: f"{r['team']}, {f1(r['average'])} in {r['innings']} innings"   # noqa: E731
    return dict(rows=rows, shelves=[dict(name=n, says=s) for n, s in zip(names, says)], own=own, dec=dec, few=BL.FEW, single=single,
                is_="Every side on a shelf by their average against it, " + ("once they've been out" if own is None else f"beside their usual {f1(own)}") + (" (each competition against its own usual)" if not single else "")
                    + f". A nightmare is a side they average 13% less against or worse, and less than {USUAL} does. A pale one is fewer than {BL.FEW} innings.",
                best_label="Best against", best=("nobody has got them out yet" if not known else "too early to say: only one side met more than twice" if enough else "nobody yet: only once against each") if hi is None else line(hi), best_team=None if hi is None else hi["team"],
                tell="" if lo is None or hi is None or lo is hi else f"The hardest{'' if lo['innings'] >= BL.FEW else ' so far'}: {line(lo)}{'' if lo['innings'] >= BL.FEW else ', too few to be sure'}.",
                for_="Shows which opponents they like and which ones keep them quiet.")


# --------------------------------------------------------------------------- 23D · the bowler's plan
def plan(career, secs, player: str, ids=None) -> dict | None:
    d = mine_of(career, secs, player, ids)
    if d.empty:
        return None
    got = BL.stages(career, secs, d, None)
    ks = list(dict.fromkeys(WK.kind(career, s) for s in secs))
    lo, hi = _each(BL.STAGES[k][1] for k in ks), _each(BL.STAGES[k][2] for k in ks)
    spans = [f"before {lo}", f"{lo} to {hi}" if len(ks) > 1 else f"{lo} to {int(hi) - 1}", f"{hi} and more"]
    cards = []
    for name, span, s in zip(("New at the crease", "Getting set", "Well set"), spans, got):
        w = s["best"]
        real = bool(w and w["n"] >= 3 and w["surprise"] >= 2)
        cards.append(dict(name=name, span=span, reached=s["reached"], out=s["out"], past=s["past"], past_usual=s["past_usual"],
                          way=None if w is None else dict(way=w["way"], n=w["n"], share=100 * w["share"], usual=100 * w["usual"], real=real)))
    real = [c for c in cards if c["way"] and c["way"]["real"]]
    first = cards[0]
    tell = (f"They get past {lo} in {pct(first['past'])} of their innings (usually {pct(first['past_usual'])}). " if first["past"] is not None and first["past_usual"] is not None else "")
    tell += ("What works on them more than luck can explain: " + SG.listed([f"{SAY[c['way']['way']]} when {c['name'].lower()} ({c['way']['n']:,} of {c['out']:,})" for c in real]) + "." if real else
             "Nothing works on them more than it does on others: the ways out here could all be luck.")
    return dict(cards=cards, tell=tell, is_="Three stages of an innings: how often they get there, how often they're out in it, and the way out that works on them more than on other top-order batters.",
                best_label="The best way in", best=(lambda c: f"{SAY[c['way']['way']]} when {c['name'].lower()}: {c['way']['n']:,} of {c['out']:,}, usually {c['way']['usual']:.0f}%")(
                    max(real, key=lambda c: c["way"]["share"] - c["way"]["usual"])) if real else "nothing stands out yet" if any(c["out"] for c in cards) else "nobody has got them out yet",
                for_="A plan for bowling at this batter, stage by stage (or what to work on, when the batter is yours).")


# --------------------------------------------------------------------------- 30E, 30F, 30G · the career's story
KEEPS = {"bat": ("run-scorers", "a usual batter's match"), "bowl": ("wicket-takers", "a usual bowler's match"), "both": ("all-round players", "a usual all-rounder's match")}
ACT = {"arrival": "The arrival", "since": "Since then"}


def story(career, secs, player: str, ids, label, whole: bool) -> dict | None:
    """What each match was worth, told three ways. `label`: every match's season here; `whole`: the page is on every season."""
    job = WF.jobs(career, secs if len(secs) > 1 else secs[0]).get(player, "both")
    several = len(secs) > 1
    rows = SL.seasons(career, secs, player, ids, label, job)
    if not rows:
        return None
    world = set(secs) <= {"Tests", "ODIs", "T20Is"}
    who, usual_said = KEEPS[job]
    here = "in the world" if world else "here"
    unit = "of a usual match" if several else "impact a match"
    val = lambda v: plain(v, 0) + ("%" if several else "")   # noqa: E731
    all_n = sum(r["matches"] for r in rows)
    average = sum(r["value"] * r["matches"] for r in rows) / all_n
    usual = sum(r["usual"] * r["matches"] for r in rows) / all_n
    five = SL.greatest(career, secs, player, ids)
    out: dict = dict(rows=rows, several=several, unit=unit, usual=usual, average=average, matches=all_n, who=who, here=here, usual_said=usual_said, acts=None)
    # 30F: impact and rank in one
    big = max(rows, key=lambda r: (r["matches"] >= 3, r["value"]))
    first = [r for r in rows if r["place"] == 1]
    placed = [r for r in rows if r["place"]]
    peak = min(placed, key=lambda r: (r["place"], -r["value"])) if placed else None
    under = [r["season"] for r in rows if r["value"] < r["usual"]]
    tell = f"{'Above' if average >= usual else 'Below'} the usual over the whole time: {val(average)} {unit}, usually {val(usual)}." if not several else \
        f"A match by {player} has been worth {val(average)} of {usual_said}."
    if len(rows) > 1:
        tell += (" Every season was above the usual." if not under else " No season was above the usual." if len(under) == len(rows) else
                 f" Below it in {SG.listed(under)}." if len(under) <= 4 else f" Below it in {len(under)} of {counted(len(rows), 'season')}.")
    out["rank"] = dict(tell=tell, **SG.lines(
        f"A column for each season: {'what a match by them was worth, as a share of ' + usual_said if several else 'the average impact of a match by them'}; on it, their place among all the {who} {here} that season"
        + (" (by the impact)" if job == "both" else "") + ". The dashed line is the usual one.",
        f"{big['season']}, {val(big['value'])} {unit}" + ("" if not peak else f"; the highest place: number one in {SG.listed([r['season'] for r in first])}" if first and len(first) <= 4 else
                                                           f"; number one in {counted(len(first), 'season')}" if first else f"; the highest place: {SG._ordinal(peak['place'])} of {peak['of']}, {peak['season']}"),
        f"Shows when they peaked, and whether big seasons with the {'ball' if job == 'bowl' else 'bat' if job == 'bat' else 'bat and the ball'} also won matches.", best_label="Biggest season"))
    # 30E: three acts
    a = SL.acts(rows) if whole else None
    if a:
        w = SL.worth(career, secs)
        w = w[(w.player == player) & w.match_id.isin(set(ids))]
        w = w.assign(season=w.match_id.map(label).astype(str), opp=[_opp(career, i, t) for i, t in zip(w.match_id, w.team)])
        top_said = {3: "the top three", 10: "the top ten", 25: "the top 25"}[a["top"]]
        name = lambda k: ACT.get(k) or {3: "At the top", 10: "Among the best", 25: "In the top 25"}[a["top"]]   # noqa: E731
        got = []
        for x in a["acts"]:
            ss = [rows[i] for i in x["seasons"]]
            g = w[w.season.isin({r["season"] for r in ss})]
            top = g.sort_values(["of" if several else "points", "match_id"], ascending=[False, True]).iloc[0]
            n = sum(r["matches"] for r in ss)
            got.append(dict(act=x["act"], name=name(x["act"]), seasons=x["seasons"], at_top=x["at_top"], matches=n, value=sum(r["value"] * r["matches"] for r in ss) / n,
                            best=dict(value=float(top.of * 100 if several else top.points), opp=top.opp, id=str(top.match_id), section=top.section)))
        mid = next(x for x in got if x["act"] == "top")
        say = []
        for x in got:
            n = counted(len(x["seasons"]), "season") if not say else str(len(x["seasons"]))
            say.append(f"{n} to get there" if x["act"] == "arrival" else f"{n} since" if x["act"] == "since" else f"{n} in {top_said}" if x["at_top"] == len(x["seasons"]) else
                       f"{n} {name('top').lower()} ({x['at_top']} of them in {top_said})")
        last = next((x for x in got if x["act"] == "since"), None)
        after = "" if last is None or not rows[-1]["place"] else f" Now {SG._ordinal(rows[-1]['place'])} of {rows[-1]['of']}."
        out["acts"] = dict(acts=got, top=a["top"], top_said=top_said, tell=SG.listed(say)[0].upper() + SG.listed(say)[1:] + "." + after, **SG.lines(
            f"The career cut where it changes: before the first season in {top_said} {who} {here}, from it to the last of them, and since. Each column is a season: {'a match as a share of ' + usual_said if several else 'the average impact of a match'}, with the place on top.",
            f"{rows[mid['seasons'][0]]['season']}" + (f" to {rows[mid['seasons'][-1]]['season']}" if len(mid["seasons"]) > 1 else "") + f", {val(mid['value'])} {unit}, " + (f"{mid['at_top']} of {counted(len(mid['seasons']), 'season')} in {top_said}" if mid["at_top"] < len(mid["seasons"]) else f"{'every season' if len(mid['seasons']) > 1 else 'that season'} in {top_said}"),
            "The whole career at a glance: how long it took, how long it lasted, and what's come since.", best_label="The best years"))
    # 30G: the five greatest matches
    if len(five):
        cards = [dict(id=str(r.match_id), value=float(r.points), times=None if pd.isna(r.of) else float(r.of), opp=r.away if r.team == r.home else r.home, section=r.section, date=SG.clean(r.date),
                      did=MS.did(career, r.match_id, player, job), outcome="W" if r.winner == r.team else "L" if r.winner else {"draw": "D", "tie": "T"}.get(r.result_type, "NR"), result=r.result) for r in five.itertuples()]
        won = sum(c["outcome"] == "W" for c in cards)
        t = cards[0]
        n = len(cards)
        out["five"] = dict(cards=cards, tell=("" if n < 2 else f"{'All' if n > 2 else 'Both'} {WORDS.get(n, n) if n > 2 else ''}{' ' if n > 2 else ''}were wins." if won == n else "None of them was a win." if not won else f"{won} of the {n} {'was' if won == 1 else 'were'} won."), **SG.lines(
            f"Their {WORDS.get(n, n) if n > 1 else ''}{' ' if n > 1 else ''}best {'matches' if n > 1 else 'match'} by {'what it was worth against ' + usual_said + ' in the same format' if several else 'impact'}, the biggest first: against whom, what they did, and how many usual matches it was worth.",
            (f"{t['times']:.1f} times a usual match, " if several and t["times"] else f"{t['value']:.0f} ") + f"v {t['opp']}, {on_day(t['date'])}" + f" ({t['did']})", "The days to remember, whatever the format.", best_label="The greatest"))
    return out


def _opp(career, mid, team) -> str:
    from ccstats.keep import on_career
    two = on_career(career, ("two_sides",), lambda: {i: (h, a) for i, h, a in zip(career.matches.match_id, career.matches.home, career.matches.away)})[mid]
    return two[1] if two[0] == team else two[0]

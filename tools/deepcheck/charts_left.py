"""The last figures no other check had looked at (unread.py's list of 25 December), counted again (see charts.py): My team's honours board, the tables and the best eleven of one series, every
earlier meeting's card, the four boxes, name against name, the shelves of opponents, the season lines on their wall, runs of results, style maps' families."""

from __future__ import annotations

import re
from collections import defaultdict

import charts_players as CP
from charts import BIG, check, per
from charts_comps import said
from charts_rest3 import by_day

HAUL = {"t20": 4}


def num(v):
    return None if v in (None, "", "–") else float(str(v).replace(",", "").replace("−", "-").replace("+", "").rstrip("*%"))


def played(ms, team: str | None = None) -> tuple[dict, dict]:
    """({batter: [(innings, match)]}, {bowler: [(spell, match)]}), first to last, for a side (or everybody)."""
    bat, bowl = defaultdict(list), defaultdict(list)
    for m in by_day(ms):
        for i in m.listed:
            for b in i.bat:
                if b.batted and team in (None, i.team):
                    bat[b.player].append((b, m))
            for w in i.bowl:
                if w.balls and team in (None, w.team):
                    bowl[w.player].append((w, m))
    return bat, bowl


@check("My team: the honours board", "pages", "/api/myteam")
def board(look, got):
    b = got.get("block") or {}
    d, team = b.get("honours"), got.get("team")
    if look.path != "/api/myteam" or not d or len(got.get("ticked") or []) != 1 or not b.get("season"):
        return
    ms = [m for m in look.t.pick(section=b["section"], season=b["season"]) if team in m.teams]
    bat, bowl = played(ms, team)
    runs, wkts = {p: sum(x.runs for x, _ in v) for p, v in bat.items()}, {p: sum(x.wkts for x, _ in v) for p, v in bowl.items()}
    for name, rows, mine in (("bat", d["bat"], runs), ("ball", d["bowl"], wkts)):
        look.eq(f"the {name}: the most", [r["runs" if name == "bat" else "wickets"] for r in rows], sorted((v for v in mine.values() if v > 0), reverse=True)[:6])
    for r in d["bat"]:
        v = bat[r["player"]]
        out, balls = sum(x.out for x, _ in v), sum(x.balls for x, _ in v)
        look.eq(f"{r['player']} runs and innings", (r["runs"], r["innings"]), (runs.get(r["player"]), len(v)))
        look.eq(f"{r['player']} average", r["average"], per(runs[r["player"]], out))
        look.eq(f"{r['player']} rate", r["rate"], per(runs[r["player"]], balls, 100))
        look.eq(f"{r['player']} big ones", r["big"], sum(x.runs >= BIG[m.kind] for x, m in v))
        look.eq(f"{r['player']} last five", [tuple(x) for x in r["last"]], [(x.runs, not x.out, 2 if x.runs >= BIG[m.kind] else int(x.runs >= (30 if m.kind == "t20" else 50))) for x, m in v[-5:]])
    for r in d["bowl"]:
        v = bowl[r["player"]]
        given, balls, w = sum(x.runs for x, _ in v), sum(x.balls for x, _ in v), wkts.get(r["player"])
        look.eq(f"{r['player']} wickets and innings", (r["wickets"], r["innings"]), (w, len(v)))
        look.eq(f"{r['player']} average", r["average"], per(given, w))
        look.eq(f"{r['player']} rate", r["rate"], per(given, balls, 6))
        look.eq(f"{r['player']} hauls", r["big"], sum(x.wkts >= HAUL.get(m.kind, 5) for x, m in v))
        look.eq(f"{r['player']} last five", [(x[0], x[2]) for x in r["last"]], [(x.wkts, 2 if x.wkts >= HAUL.get(m.kind, 5) else int(x.wkts >= 3)) for x, m in v[-5:]])


@check("Competitions: one series, its bowling, pairs and best eleven", "comps", "/api/competition")
def series_one(look, got):
    s = got.get("series_one") or {}
    d, lad = s.get("tournament") or {}, s.get("ladder") or {}
    ms = [look.t.by_id[x["id"]] for x in lad.get("matches") or [] if x.get("id") in look.t.by_id]
    if not ms or not d.get("bowling"):
        return
    bat, bowl = played(ms)
    kind, white = ms[0].kind, ms[0].kind != "multi"
    tb = d["bowling"]
    look.eq("everybody who bowled", len(tb["rows"]) in (len(bowl), min(len(bowl), 50)) or len(tb["rows"]) <= len(bowl), True)
    for r in tb["rows"]:
        q, v = dict(zip(tb["cols"], r)), [x for x, _ in bowl[r[0]]]
        w, given, balls = sum(x.wkts for x in v), sum(x.runs for x in v), sum(x.balls for x in v)
        look.eq(f"{r[0]} bowling", (int(q["Inns"]), int(num(q["Runs"])), int(q["Wkts"])), (len(v), given, w))
        over = 5 if ms[0].format == "The Hundred" else 6
        look.eq(f"{r[0]} overs", str(q["Overs"]) in (f"{balls // over}" + (f".{balls % over}" if balls % over else ""), str(balls)), True)
        best = max(v, key=lambda x: (x.wkts, -x.runs))
        look.eq(f"{r[0]} best", q["Best"], f"{best.wkts}/{best.runs}")
        look.text(f"{r[0]} average", q["Avg"], per(given, w), 2)
        look.text(f"{r[0]} economy", q["Econ"], per(given, balls, 6), 2)
        look.text(f"{r[0]} balls a wicket", q["SR"], per(balls, w), 1)
        look.eq(f"{r[0]} hauls", (int(q["4w"]), int(q["5w"])), (sum(x.wkts == 4 for x in v), sum(x.wkts >= 5 for x in v)))
    for r in (s.get("xi") or {}).get("rows") or []:
        who, why = r[2], str(r[4])
        b, w = [x for x, _ in bat[who]], [x for x, _ in bowl[who]]
        if g := re.match(r"([\d,]+) runs at ([\d.]+) in (\d+) inns", why):
            look.eq(f"the eleven, {who}: runs and innings", (int(g[1].replace(",", "")), int(g[3])), (sum(x.runs for x in b), len(b)))
            look.text(f"the eleven, {who}: average", g[2], per(sum(x.runs for x in b), sum(x.out for x in b)) or float(sum(x.runs for x in b)), 1)
        if g := re.search(r"(\d+) wkts? at ([\d.]+)", why):
            look.eq(f"the eleven, {who}: wickets", int(g[1]), sum(x.wkts for x in w))
            look.text(f"the eleven, {who}: runs a wicket", g[2], per(sum(x.runs for x in w), sum(x.wkts for x in w)), 1)
        if g := re.search(r"(an?|\d+) five-fors?", why):
            look.eq(f"the eleven, {who}: five-fors", 1 if g[1] in ("a", "an") else int(g[1]), sum(x.wkts >= 5 for x in w))
        if white and (g := re.search(r"econ(?:omy)? ([\d.]+)", why)):
            look.text(f"the eleven, {who}: economy", g[1], per(sum(x.runs for x in w), sum(x.balls for x in w), 6), 2)
    del kind


@check("Preview: every earlier meeting's card", "pages", "/api/preview")
def meetings(look, got):
    for c in ((got.get("body") or {}).get("h2h") or {}).get("cards") or []:
        m = look.t.by_id.get(c["id"])
        if not m:
            look.eq("a match of the career", c["id"], None)
            continue
        look.eq(f"{m.id} the two sides", sorted(s["team"] for s in c["sides"]), sorted(m.teams))
        bat = defaultdict(list)
        bowl = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        for i in m.inns:
            bat[i.team] += [(b.runs, b.player, b.out) for b in i.bat if b.batted]
            for w in i.bowl:
                if w.balls:
                    v = bowl[w.team][w.player]
                    v[0] += w.wkts
                    v[1] += w.runs
        for s in c["sides"]:
            t = s["team"]
            look.eq(f"{m.id} {t}'s score", s["score"], said(m, t))
            top = max((r for r, _, _ in bat[t]), default=None)
            g = re.match(r"(.+) (\d+)(\*?)$", s["top_bat"])
            look.eq(f"{m.id} {t}'s top score", (g and int(g[2]), bool(g) and (int(g[2]), g[1], not g[3]) in bat[t]) if top is not None else s["top_bat"], (top, True) if top is not None else "–")
            most = max(((v[0], -v[1]) for v in bowl[t].values()), default=None)
            g = re.match(r"(.+) (\d+)/(\d+)$", s["top_bowl"])
            look.eq(f"{m.id} {t}'s best bowling", (g and (int(g[2]), -int(g[3])), bool(g) and bowl[t].get(g[1]) == [int(g[2]), int(g[3])]) if most else s["top_bowl"], (most, True) if most else "–")


@check("Stat by stat: the four boxes", "pages", "/api/statbystat")
def four(look, got):
    d = (got.get("look") or {}).get("four")
    if not d:
        return
    for b in d["boxes"]:
        g = re.search(r"(under )?(\d+) innings( or more)?, (better than|below) average", b["said"])
        look.eq(f"{b['name']}: what it says", bool(g), True)
        look.eq(f"{b['name']}: no more than there are", len(b["rows"]) <= b["count"], True)
        for r in b["rows"]:
            look.eq(f"{r['player']} in {b['name']}", r["innings"] < int(g[2]) if g[1] else r["innings"] >= int(g[2]), True)
            look.eq(f"{r['player']}'s line says both figures", str(r["good"]).replace("×", " times") in r["line"] or r["good"] == "none" and "yet" in r["line"] or r["good"] in ("0%", "–") and ("level with" in r["line"] or "as good as usual" in r["line"]), True)


@check("Team v team: name against name", "pages", "/api/teamvteam")
def duels(look, got):
    d = ((got.get("page") or {}).get("body") or {}).get("duels")
    p = got.get("page") or {}
    secs = p.get("ticked") or got.get("ticked") or []
    if not d or len(secs) != 1 or (got.get("season") or p.get("season")) not in (None, "", "All seasons") or not d.get("bat"):
        return
    a, b = p.get("a") or got.get("a"), p.get("b") or got.get("b")
    if p.get("ground") not in (None, "", "all"):
        return
    ms = [m for m in look.t.pick(section=secs[0]) if p.get("which") == "any" or {a, b} == set(m.teams)]
    of = {t: played([m for m in ms if t in m.teams], t) for t in (a, b) if t}
    won = [0, 0]
    for pair in d["bat"]:
        for t, x in zip((a, b), pair):
            if not x or t not in of:
                continue
            v = of[t][0].get(x["player"], [])
            runs, outs, balls = sum(i.runs for i, _ in v), sum(i.out for i, _ in v), sum(i.balls for i, _ in v)
            look.eq(f"{x['player']} for {t}: runs", x["value"], runs)
            look.text(f"{x['player']} for {t}: average", x["avg"], per(runs, outs), 1)
            look.text(f"{x['player']} for {t}: strike rate", x["rate"], per(runs, balls, 100), 0)
            if g := re.match(r"(\d+|an?|no) hundreds?, strike rate (\d+)(?:, never out)?$", x["sub"]):
                look.eq(f"{x['player']} for {t}: hundreds", {"a": 1, "an": 1, "no": 0}.get(g[1]) if not g[1].isdigit() else int(g[1]), sum(i.runs >= 100 for i, _ in v))
        won[0] += bool(pair[0] and pair[0].get("avg_won"))
        won[1] += bool(len(pair) > 1 and pair[1] and pair[1].get("avg_won"))
        if len(pair) > 1 and pair[0] and pair[1] and num(pair[0]["avg"]) is not None and num(pair[1]["avg"]) is not None and num(pair[0]["avg"]) != num(pair[1]["avg"]):
            look.eq(f"{pair[0]['player']} v {pair[1]['player']}: the better average is lit", (pair[0]["avg_won"], pair[1]["avg_won"]), (num(pair[0]["avg"]) > num(pair[1]["avg"]), num(pair[1]["avg"]) > num(pair[0]["avg"])))


@check("A player up close: the shelves of opponents", "close", "/api/insights")
def shelves(look, got):
    d, player = (got.get("up") or {}).get("against"), (got.get("up") or {}).get("player")
    secs = got.get("ticked") or [got.get("section")]
    if not d or not player or len(secs) != 1 or d.get("own") is None:
        return
    v = [(b, m, i.team) for m in look.t.pick(section=secs[0]) for i in m.listed for b in i.bat if b.batted and b.player == player]
    own = per(sum(b.runs for b, *_ in v), sum(b.out for b, *_ in v))
    look.eq("their own average", d["own"], own)
    low = CP.mean(CP.usual(look.t, secs[0], "24", CP.SEASON, lambda q: q.runs, lambda q: q.out, 10)(i) for i in CP.innings(look.t)[1].get(player, []) if i.section == secs[0])
    cut = [own * 1.25, own, own * 0.87 if low is None else min(own * 0.87, low)]          # (a nightmare is under the usual batter there too)
    met = [per(sum(b.runs for b in x), sum(b.out for b in x)) for x in ([b for b, m, t in v if m.other(t) == r["team"]] for r in d["rows"])]
    look.eq("the shelves' edges", [s["says"] for s in d["shelves"]], CP.edges(own, low, [a for a in met if a is not None], [s["says"] for s in d["shelves"]]))
    for r in d["rows"]:
        x = [b for b, m, t in v if m.other(t) == r["team"]]
        avg = per(sum(b.runs for b in x), sum(b.out for b in x))
        look.eq(f"v {r['team']}", (r["innings"], r["runs"], r["hundreds"], r["high"]), (len(x), sum(b.runs for b in x), sum(b.runs >= 100 for b in x), max((b.runs for b in x), default=0)))
        look.eq(f"v {r['team']}: average", r["average"], avg)
        want = None if avg is None else 2 if abs(avg - own) < 1e-9 else next((k for k, c in enumerate(cut) if avg >= c - 1e-9), 3)
        look.eq(f"v {r['team']}: the shelf", r["shelf"], want)


@check("Season by season: the lines on the wall", "pages", "/api/insights")
def wall(look, got):
    charts = {c["id"]: [(p["season"], p["v"], p["text"], p["matches"]) for p in c["points"]] for c in got.get("charts") or [] if isinstance(c, dict) and "points" in c}
    for c in (got.get("wall") or {}).get("cards") or []:
        look.eq(f"{c['label']}: the same as its chart", [(p["season"], p["v"], p["text"], p["matches"]) for p in c["points"]], charts.get(c["id"]))


@check("Records: runs of results, one by one", "pages", "/api/records")
def results(look, got):
    d = got.get("streaks") or {}
    rs, runs = d.get("results") or [], d.get("streaks") or []
    o = [r.get("outcome") for r in rs]
    want = []                       # [(result, its first match, its last, how many)]: a match without a result is skipped
    for k, r in enumerate(o):
        if r != "NR":
            want = [*want[:-1], (r, want[-1][1], k, want[-1][3] + 1)] if want and want[-1][0] == r else [*want, (r, k, k, 1)]
    if runs:
        least = min(r["n"] for r in runs)
        look.eq("every run of results as long as those shown", sorted((r["o"], r["start"], r["end"]) for r in runs), sorted(w[:3] for w in want if w[3] >= least and w[0] in {r["o"] for r in runs}))
        look.eq("every run's length", {(r["o"], r["start"]): r["n"] for r in runs}, {(w[0], w[1]): w[3] for w in want if w[3] >= least and w[0] in {r["o"] for r in runs}})


@check("Style maps: the families", "pages", "/api/analytics")
def families(look, got):
    for k in ("bat", "bowl"):
        d = got.get(k)
        if not isinstance(d, dict) or not d.get("points") or "fam" not in d["points"][0]:
            continue
        of = defaultdict(set)
        for p in d["points"]:
            of[p["fam"]].add(p["style"])
        look.eq(f"{k}: a family is one style", all(len(v) == 1 for v in of.values()) and len({next(iter(v)) for v in of.values()}) == len(of), True)
        for n, b in enumerate(d.get("boxes") or []):
            look.eq(f"{k}: {b['name']}", b["count"], sum(p["fam"] == n for p in d["points"]))

"""The picks of 30 December for Insights and Analytics counted again (see charts.py): the four boxes of batters (72A), rising, holding and fading (75E), how safe a score is and against whom it's enough
(77A, 77D). (The luck columns and the dial are with luck's own count, charts_analytics.py.)"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from charts import april, check, per
from charts_analytics import BOOM, kind_of, on
from charts_insights import first
from charts_players import innings
from charts_whole import at, each_season
from ccstats import whatfor

SIZE = {"t20": 20, "one": 40, "multi": 100}


def middle(v: list) -> float:
    v = sorted(v)
    return (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2


@check("what kind of batter", "pages", "/api/analytics")
def boxes(look, got):
    secs, t = on(look, got, "Boom or bust"), look.t
    if not secs or not got.get("boom"):
        return
    bats, by = whatfor.who((t.of or t).career, [s for s in secs if s in {m.section for m in t.matches}], "bat"), defaultdict(lambda: defaultdict(list))
    for s in secs:
        for i in innings(t)[0][s]:
            if i.p in bats:
                by[i.p][s].append((i.runs < 10 and bool(i.out), i.runs >= BOOM[kind_of(t, s)]))
    share = lambda v, k: sum(x[k] for x in v) / len(v) * 100          # noqa: E731
    usual = {}
    for s in secs:
        there = [v[s] for v in by.values() if v.get(s)]
        enough = [v for v in there if len(v) >= 8] or [[x for v in there for x in v]]
        if there:
            usual[s] = [middle([share(v, k) for v in enough]) for k in (0, 1)]
    several, want = len(usual) > 1, {}
    for p, v in by.items():
        n = sum(map(len, v.values()))
        if n >= 8:
            own = [sum(x[k] for q in v.values() for x in q) / n * 100 for k in (0, 1)]
            want[p] = n, *own, *(own[k] - sum(len(q) * usual[s][k] for s, q in v.items()) / n for k in (0, 1))
    seen = [r["player"] for b in got["boom"]["boxes"] for r in b["rows"]]
    look.eq("everybody with 8 innings, once", (len(seen), set(seen)), (len(want), set(want)))
    for b in got["boom"]["boxes"]:
        look.eq(f"{b['name']}: how many", b["n"], len(b["rows"]))
        fails, big = {"Reliable and big": (False, True), "Boom or bust": (True, True), "Steady, rarely big": (False, False), "Struggling": (True, False)}[b["name"]]
        for r in b["rows"]:
            n, low, high, lo, hi = want[r["player"]]
            look.eq(f"{r['player']} in {b['name']}", (r["innings"], abs(lo) < 1e-6 or (lo > 0) == fails, abs(hi) < 1e-6 or (hi > 0) == big), (n, True, True))
            look.text(f"{r['player']} under 10", r["low"], low, 0, "%")
            look.text(f"{r['player']} big", r["big"], high, 0, "%")
            look.text(f"{r['player']}: what it's for", re.sub(r"^\d+\+ in |^fails ", "", r["text"]), (hi if big else lo) if several else high if big else low, 0, "" if several else "%")


@check("how safe a score is, and against whom", "pages", "/api/insights")
def flags(look, got):
    secs, t = at(look, got, "Is this total enough?"), look.t
    if not secs or not got.get("flags"):
        return
    goals = {(x["name"], r["section"]): r for x in (got.get("goals") or {}).get("boards", []) for r in x["rows"]}
    every = []
    for q in got["flags"]["strips"]:
        s = q["section"]
        f = [x for x in first(t, [s]) if x[1] != "tied"]
        look.eq(f"{s}: every score and how it went", sorted(map(tuple, q["dots"])), sorted((x[0], x[1][0].upper()) for x in f))
        said, top = {k: v for k, v in zip(("even", "three", "nine"), ("An even game", "Well placed", "Nearly home"))}, max(x[0] for x in f)
        for g in q["flags"]:
            look.eq(f"{s}: the {g['word']} flag", g["runs"], int(re.sub(r"\D", "", str(goals[said[g["key"]], s]["value"]))) if (said[g["key"]], s) in goals else None)
        look.eq(f"{s}: a flag for every total somebody has made", len(q["flags"]), sum(0 < goals[v, s]["value"] <= top and not goals[v, s]["beyond"] for v in said.values() if (v, s) in goals))
        past = next((w for v, w in zip(said.values(), ("Five in ten", "Three in four", "Nine in ten")) if (v, s) in goals and goals[v, s]["beyond"]), "")
        look.eq(f"{s}: which of them nobody has reached", next((w for w in ("Five in ten", "Three in four", "Nine in ten") if w.lower() + " takes more" in q["tell"].lower()), ""), past)
        at_ = {g["key"]: g["runs"] for g in q["flags"]}
        n = lambda v: f"{sum(x[1] == 'won' for x in v)} of {len(v)}"          # noqa: E731
        if "even" in at_ and any(x[0] < at_["even"] for x in f):
            look.eq(f"{s}: under it", n([x for x in f if x[0] < at_["even"]]) in q["tell"], True)
        if "three" in at_:
            look.eq(f"{s}: well placed or better", n([x for x in f if x[0] >= at_["three"]]) in q["tell"], True)
        lost = [x[0] for x in f if x[1] == "lost"]
        look.eq(f"{s}: the highest that lost", f"has lost is {max(lost):,}." in q["tell"] if lost else "has lost" not in q["tell"], True)
    look.eq("every competition with a finished match", [q["section"] for q in got["flags"]["strips"] if not any(x[1] != "tied" for x in first(t, [q["section"]]))], [])
    if not got.get("against"):
        return
    for s in secs:
        ms = list(t.pick(section=s))
        won, played = Counter(m.winner for m in ms if m.how == "win"), Counter(x for m in ms for x in m.teams)
        strong = {x: (won[x] + 2) / (n + 4) for x, n in played.items()}
        f = first(t, [s])
        usual = sum(x[0] for x in f) / len(f) if f else 0
        mid = middle(list(strong.values())) if strong else 0
        for runs, how, m in f:
            if how != "tied":
                opp = next(x for x in m.teams if x != m.inns[0].team)
                every.append((runs if len(secs) == 1 or not usual else runs / usual * 100, how, strong[opp] > mid + 1e-12))
    size = 20 if len(secs) > 1 else SIZE[first(t, secs)[0][2].kind]
    seen = 0
    for r in got["against"]["rows"]:
        lo = int(re.match(r"\d+", r["band"].replace(",", ""))[0])
        for k, strong_ in (("strong", True), ("weak", False)):
            v = [x[1] for x in every if lo <= x[0] < lo + size and x[2] == strong_]
            look.eq(f"{r['band']} {k}: matches", r[k]["n"], len(v))
            if v:
                look.text(f"{r['band']} {k}: won", r[k]["text"], per(v.count("won"), len(v), 100), 0, "%")
            seen += len(v)
    look.eq("every match is somewhere", seen, len(every))


@check("rising, holding, fading", "pages", "/api/insights")
def phases(look, got):
    secs = at(look, got, "Career arc")
    if not secs or not got.get("phases"):
        return
    t, several, d = look.t.of or look.t, len(secs) > 1, got["phases"]
    of = april(t, frozenset(secs)) if several else None
    year = lambda m: str(of[m.id] if several else m.season)          # noqa: E731
    # still in the side: in it for a match here in its latest season
    last = defaultdict(str)
    for s in secs:
        for m in t.pick(section=s):
            for x in m.teams:
                last[x] = max(last[x], year(m))
    data, seen = {bat: each_season(t, secs, bat)[0] for bat in (True, False)}, 0
    look.eq("the seasons", d["seasons"], sorted({year(m) for s in secs for m in t.pick(section=s)}))
    for r in d["rows"]:
        bat, p = r["job"] == "bat", r["player"]
        look.eq(f"{p}: there for it", p in whatfor.who(t.career, secs, "bat" if bat else "bowl"), True)
        v = {str(y): (sum(x[1] for x in q), sum(x[2] for x in q), sum(x[1] * x[3] ** 2 for x in q)) for y, q in data[bat][p].items()}
        v = {y: q for y, q in v.items() if q[0] >= 5}
        ys = sorted(v)
        k = 2 if len(ys) > 2 else 1
        look.eq(f"{p} {r['job']} seasons", (r["seasons"], r["last"], [y for y, b in zip(d["seasons"], r["bars"]) if b is not None]), (len(ys), k, ys))
        for y, b in zip(d["seasons"], r["bars"]):
            if b is not None:
                look.eq(f"{p} {r['job']} in {y}", b, v[y][1] / v[y][0], by=0.051)
        worth = lambda z: sum(v[y][1] for y in z) / sum(v[y][0] for y in z)          # noqa: E731, B023
        now, was = worth(ys[-k:]), worth(ys[:-k])
        look.text(f"{p} {r['job']} now", r["now"], now, 0 if several else 1, "%" if several else "")
        look.text(f"{p} {r['job']} before", r["was"], was, 0 if several else 1, "%" if several else "")
        off = lambda z: sum(v[y][2] for y in z) / sum(v[y][0] for y in z) ** 2          # noqa: E731, B023
        luck = math.sqrt(off(ys[-k:]) + off(ys[:-k]))
        look.eq(f"{p} {r['job']} is {r['phase']}", r["phase"] == ("rising" if now - was > luck else "fading" if was - now > luck else "holding") or abs(abs(now - was) - luck) < 0.02 * max(1, luck), True)
        seen += 1
    look.eq("the biggest rise first", [r["player"] for r in d["rows"] if r["phase"] == "rising"], [r["player"] for r in sorted((r for r in d["rows"] if r["phase"] == "rising"), key=lambda r: -r["move"])])
    if not d["rows"]:
        look.eq("why there's nobody", bool(d["none"]), True)

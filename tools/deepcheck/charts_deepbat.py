"""How deep the batting goes, and the free runs given away (69E, 69F, 69G, 71A on the team page; 71B in Insights, A side up close), counted again from the scorecards with code of their own."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from truth import BEFORE
from charts import check, overview, per
from charts_close import side_of


def _sides(t, sec):
    """Every innings of a side at the ground picked: [(match, innings)]."""
    return [(m, x) for m in t.pick(section=sec) for x in m.inns if t.counts(m, x.team)]


@check("Team, Overview: how deep the batting goes", "pages teams", "/api/team")
def deep(look, got):
    o = overview(look, got)
    if not o:
        return
    b, team, secs = o
    root, v = look.t.of or look.t, got["page"]["venue"]        # (one season has too few of its own now and then: then it's every season's)
    here, whole, free = ({s: _sides(t, s) for s in secs} for t in (look.t, root.view(secs, [], "" if v in ("", "all") else v), root))
    man_by_man(look, b.get("order"), team, secs, here, whole)
    first_three(look, b.get("fail"), team, secs, here, whole, free)
    sides(look, b.get("deepest"), team, secs, here)
    given_away(look, b.get("free"), team, secs)


def man_by_man(look, d, team, secs, here, whole):
    if not d:
        return
    use = {}
    for s in secs:
        x = here[s] if sum(1 for _, i in here[s] if any(p.pos == 1 and p.batted for p in i.bat)) >= 20 else whole[s]
        by = defaultdict(list)
        for _, i in x:
            for p in i.bat:
                if p.batted and p.pos <= 11:
                    by[p.pos].append(p.runs)
        use[s] = ({k: sum(v) / len(v) for k, v in by.items()}, per(sum(sum(v) for k, v in by.items() if k <= 7), sum(len(v) for k, v in by.items() if k <= 7)))
    ours = [(s, m, i) for s in secs for m in look.t.pick(section=s) if look.t.counts(m, team) for i in m.card if i.team == team and i.bat and not m.no_ball()]     # (one washed out has no eleven, or nobody who played)
    s0, m0, _ = max(ours, key=lambda q: (q[1].date, q[1].id))
    i0 = next(i for i in m0.card if i.team == team)
    look.eq("the last eleven", [(r["place"], r["player"]) for r in d["rows"]], sorted((p.pos, p.player) for p in i0.bat if p.pos <= 11))
    look.eq("of which match", (d["id"], d["opp"]), (m0.id, m0.other(team)))
    lines, runs = [], []
    for r in d["rows"]:
        mine = [(s, p.runs) for s, _, i in ours for p in i.bat if p.player == r["player"] and p.batted and p.pos <= 11]
        w = Counter(s for s, _ in mine) or Counter({s0: 1})
        u = sum(use[s][0].get(r["place"], 0) * k for s, k in w.items()) / sum(w.values())
        look.eq(f"{r['player']}: innings", r["n"], len(mine))
        look.eq(f"{r['player']}: the usual there", r["usual"], u, 0.0051)
        lines.append(sum(use[s][1] * k for s, k in w.items()) / sum(w.values()) / 2)
        a = per(sum(v for _, v in mine), len(mine)) if mine else None
        look.eq(f"{r['player']}: runs an innings", r["runs"], a, 0.0051)
        runs.append(u if a is None else a)
        if a is not None:
            look.eq(f"{r['player']}: the difference as printed", r["diff"], round(a) - round(u))
            look.eq(f"{r['player']}: green, red or neither", r["state"], "same" if abs(round(a) - round(u)) < 2 else "up" if a > u else "down")
    enough = [a >= x for a, x in zip(runs, lines)]
    deepest = 0
    for k, ok in enumerate(enough):
        if ok:
            deepest = d["rows"][k]["place"]
        elif k + 1 < len(enough) and not enough[k + 1]:
            break
    look.eq("how far down it goes", d["deep"], deepest)
    g = re.search(r"goes down to no\. (\d+)", d["tell"])
    look.eq("the sentence says the same", int(g[1]) if g else None, deepest if 0 < deepest < d["rows"][-1]["place"] else None)


def _three(m, i):
    f = [p for p in i.bat if p.batted and p.pos <= 3]
    return sum(p.runs for p in f), sum(bool(p.out) for p in f)


def _groups(rows, low, high):
    out = defaultdict(list)
    for m, i in rows:
        o = m.side(i.team)
        if o not in "WLD" or not any(p.batted for p in i.bat):
            continue
        r, gone = _three(m, i)
        g = "fail" if r < low else "job" if r < high else "shine"
        if g != "fail" or gone == 3:
            out[g].append((m, i, r, o))
    return out


def first_three(look, d, team, secs, here, whole, free):
    if not d:
        return
    five = lambda v: 5 * int(v / 5 + 0.5)        # noqa: E731
    at = {}
    for s in secs:
        x = [_three(m, i)[0] for m, i in free[s] if m.side(i.team) in "WLD" and any(p.batted for p in i.bat)]
        u = sum(x) / len(x) if x else 0
        low = max(5, five(u * 2 / 3))
        at[s] = (low, max(low + 5, five(u)))
    if len(secs) == 1:
        look.eq("the two lines", [int(v) for r in d["rows"][:1] + d["rows"][2:] for v in re.findall(r"\d+", r["word"])], list(at[secs[0]]))
    G = {s: [_groups(x[s], *at[s]) for x in (here, whole, free)] for s in secs}
    total = 0
    for r in d["rows"]:
        k, mine, us = r["key"], [], []
        for s in secs:
            q = [z for z in G[s][0][k] if z[1].team == team]
            mine += q
            u = next((g[k] for g in G[s] if len(g[k]) >= 10), G[s][2][k])
            us.append((len(q), u))
        total += len(mine)
        if not mine:
            us = [(1, u) for _, u in us]
        us = [(n, u) for n, u in us if n and u]
        look.eq(f"{k}: innings", (r["n"], r["won"]), (len(mine), sum(z[3] == "W" for z in mine)))
        look.eq(f"{k}: their total", r["total"], per(sum(z[1].runs for z in mine), len(mine)) if mine else None, 0.0051)
        n = sum(q for q, _ in us)
        look.eq(f"{k}: how often the usual side wins", r["usual_win"], sum(q * per(sum(z[3] == "W" for z in u), len(u), 100) for q, u in us) / n if n else None, 0.0051)
        look.eq(f"{k}: the usual side's total", r["usual_total"], sum(q * per(sum(z[1].runs for z in u), len(u)) for q, u in us) / n if n else None, 0.0051)
        mine.sort(key=lambda z: (z[0].date, z[0].id, z[0].inns.index(z[1])), reverse=True)
        look.eq(f"{k}: one by one", [(q["id"], q["o"], q["first"], q["total"]) for q in r["innings"]], [(m.id, o, f, i.runs) for m, i, f, o in mine[:8]])
    look.eq("innings in all", d["n"], total)


def sides(look, d, team, secs, here):
    if not d:
        return
    use, by = {}, defaultdict(lambda: defaultdict(float))
    for s in secs:
        x = [(i.team, _three(m, i)[0], sum(p.runs for p in i.bat if p.batted and 4 <= p.pos <= 7), sum(p.runs for p in i.bat if p.batted and p.pos >= 8)) for m, i in here[s] if any(p.batted and p.pos > 3 for p in i.bat)]
        if x:
            use[s] = (per(sum(q[2] + q[3] for q in x), len(x)), per(sum(q[1] for q in x), len(x)))
        for t, f, a, z in x:
            c = by[t]
            c["n"] += 1
            c["first"] += f
            c["mid"] += a
            c["tail"] += z
            c["due"] += use[s][0]
            c["due1"] += use[s][1]
    one = len(use) == 1
    look.eq("one competition or several", d["one"], one)
    show = {t: c for t, c in by.items() if c["n"] >= 3 or t == team}
    look.eq("every side with three innings or more", sorted(r["team"] for r in d["rows"]), sorted(show))
    far = {t: per(c["mid"] + c["tail"], c["n"] if one else c["due"], 1 if one else 100) for t, c in show.items()}
    last = None
    for r in d["rows"]:
        c = by[r["team"]]
        by_ = (c["n"], c["n"]) if one else (c["due"] / 100, c["due1"] / 100)
        look.eq(f"{r['team']}: innings", r["n"], int(c["n"]))
        for k, v in (("mid", c["mid"] / by_[0]), ("tail", c["tail"] / by_[0]), ("first", c["first"] / by_[1]), ("after", far[r["team"]])):
            look.eq(f"{r['team']}: {k}", r[k], v, 0.0051)
        look.eq(f"{r['team']}: its place", r["place"], 1 + sum(v > far[r["team"]] + 1e-6 for v in far.values()))
        look.eq(f"{r['team']}: the most first", last is None or far[r["team"]] <= last + 1e-6, True)
        last = far[r["team"]]
    if one:
        look.eq("the usual side", d["usual"], next(iter(use.values()))[0], 0.0051)


def given_away(look, d, team, secs):
    if not d or not d["rows"]:
        return
    by, few = defaultdict(Counter), {}
    for s in secs:
        x = [(m, q) for m in look.t.pick(section=s) for q in m.teams if look.t.counts(m, q) and any(i.team != q for i in m.inns)]
        w = sum((i.parts or {}).get(k, 0) for m, q in x for i in m.inns if i.team != q for k in ("w", "nb"))
        few[s] = per(w, len(x)) if x else 0
        for m, q in x:
            by[q]["n"] += 1
            by[q]["due"] += few[s]
            for i in m.inns:
                if i.team != q:
                    for k in ("w", "nb"):
                        by[q][k] += (i.parts or {}).get(k, 0)
    one = d["one"]
    rate = {t: per(c["w"] + c["nb"], c["n"] if one else c["due"], 1 if one else 100) for t, c in by.items() if c["n"] >= 3 or t == team}
    look.eq("every side that has bowled in three matches or more", sorted(r["team"] for r in d["rows"]), sorted(rate))
    for r in d["rows"]:
        c = by[r["team"]]
        look.eq(f"{r['team']}: wides and no-balls", (r["gave_w"], r["gave_n"], r["n"]), (c["w"], c["nb"], c["n"]))
        look.eq(f"{r['team']}: free runs", r["value"], rate[r["team"]], 0.0051)
        look.eq(f"{r['team']}: the wides of them", r["wides"], per(c["w"], c["n"] if one else c["due"], 1 if one else 100), 0.0051)
        look.eq(f"{r['team']}: its place", r["place"], 1 + sum(q < rate[r["team"]] - 1e-6 for q in rate.values()))
    if one:
        look.eq("the usual side gives away", d["usual"], next(f for f in few.values() if f), 0.0051)


@check("A side up close: given and got", "pages close", "/api/insights?tab=A%20side")
def given_and_got(look, got):
    o = side_of(look, got)
    d = o and o[0].get("given")
    if not d:
        return
    _, secs, season, team, _ = o
    ms = sorted((m for m in look.t.matches if m.section in secs and team in m.teams and (BEFORE or not m.no_ball()) and (not season or m.season == season)), key=lambda m: (m.date, m.id), reverse=True)
    want = [(m.id, m.other(team), m.side(team).replace("N", "NR"), sum((i.parts or {}).get(k, 0) for i in m.inns if i.team != team for k in ("w", "nb")), sum((i.parts or {}).get(k, 0) for i in m.inns if i.team == team for k in ("w", "nb"))) for m in ms if m.inns]
    look.eq("every match, the latest first", [(r["id"], r["opp"], r["o"], r["gave"], r["got"]) for r in d["rows"]], want)
    look.eq("all together", (d["gave"], d["got"]), (sum(w[3] for w in want), sum(w[4] for w in want)))

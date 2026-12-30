"""The Team page's figures nothing else counts (see charts.py): who carries the team, the biggest stands with who made them, the usual score as each wicket falls, extras given away, who makes up a
stand's best pair, runs from the top, the middle and the tail beside the average side's; and Squad's innings by innings (its best ones are the player's own page's, counted there too)."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from statistics import median

from charts import check, everywhere, mine_in, overview, per, picked, stands_of
from charts_players import ave, innings, spells
from truth import together

BANDS = (("Top order (1–3)", 1, 3), ("Middle order (4–7)", 4, 7), ("Tail (8–11)", 8, 99))


def num(s) -> float | None:
    s = str(s).replace(",", "").replace("−", "-").replace("+", "").rstrip("%")
    return None if s in ("–", "") else float(s)


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


@check("Team, Overview: who carries it, the biggest stands, wicket by wicket", "pages teams", "")
def rest(look, got):
    o = overview(look, got)
    if not o:
        return
    b, team, secs = o
    ms = mine_in(look.t, secs, team)
    inns = [x for m in ms for x in m.inns]
    mine, theirs = [x for x in inns if x.team == team], [x for x in inns if x.team != team]
    carry(look, b.get("carry"), team, ms, mine, theirs)
    stands(look, b, team, mine)
    usual(look, b.get("usual"), team, mine, theirs, len(secs) == 1)
    depth(look, b.get("depth"), team, secs, mine)


def carry(look, d, team, ms, mine, theirs):
    if not d:
        return
    runs, wkts = Counter(), Counter()
    for x in mine:
        for q in x.bat:
            runs[q.player] += q.runs
    for x in theirs:
        for q in x.bowl:
            wkts[q.player] += q.wkts
    R, W = sum(runs.values()), sum(wkts.values())
    load = {p: per(runs[p], R, 100) * (R > 0) + (per(wkts[p], W, 100) if W else 0) if R else per(wkts[p], W, 100) for p in {*runs, *wkts}}
    last = None
    for r in d["rows"]:
        p = r[0]
        rs, ws = per(runs[p], R, 100) or 0, per(wkts[p], W, 100) or 0
        if r[2] != "–":
            look.eq(f"carry {p}: runs", num(r[2]), runs[p])
            look.eq(f"carry {p}: share of the runs", num(r[3]), rs, 0.0501)
        if r[4] != "–":
            look.eq(f"carry {p}: wickets", num(r[4]), wkts[p])
            look.eq(f"carry {p}: share of the wickets", num(r[5]), ws, 0.0501)
        look.eq(f"carry {p}: the biggest load first", last is None or load[p] <= last + 1e-9, True)
        last = load[p]
    big = [p for p in load if (per(runs[p], R, 100) or 0) >= 5 or (per(wkts[p], W, 100) or 0) >= 5]
    if big:
        look.eq("carry: everybody with a twentieth of either", len(d["rows"]), min(12, len(big)))
    g = re.search(r"(.+?) makes (\d+)% of .+? runs, and the top three batters (\d+)% between them\.", d["shows"])
    if R:
        top = sorted(runs.values(), reverse=True)
        look.eq("carry: the top scorer", bool(g) and (runs[g[1]], abs(float(g[2]) - top[0] / R * 100) <= 0.5001, abs(float(g[3]) - sum(top[:3]) / R * 100) <= 0.5001), (top[0], True, True))
    g = re.search(r"(?:^|\. )([^.]+?(?:\. ?[^.]+?)?) takes (\d+)% of the wickets\.", d["shows"])
    if W and max(wkts.values()) and g:
        look.eq("carry: the top wicket-taker", abs(float(g[2]) - max(wkts.values()) / W * 100) <= 0.5001, True)
    g = re.search(r"\(([\d,]+) here: extras are no one's\).*?took \(([\d,]+)\)", d["for_"])
    look.eq("carry: the side's own runs and wickets", bool(g) and (num(g[1]), num(g[2])), (R, W))


def stands(look, b, team, mine):
    d = b.get("big_stands")
    every = []            # (wicket, runs, unbroken, who, the innings)
    for x in mine:
        for (k, r, open_), w in zip(stands_of(x), together(x)):
            every.append((k, r, open_, w, x))
    if d:
        order = sorted((r for _, r, *_ in every), reverse=True)
        look.eq("the biggest stands, how big", [int(r[3].rstrip("*")) for r in d["rows"]], order[:len(d["rows"])])
        for r, id_ in zip(d["rows"], d["links"]):
            of = [e for e in every if e[4].match.id == id_ and f"{e[1]}{'*' if e[2] else ''}" == r[3] and ordinal(e[0]) == r[2]]
            look.eq(f"stand {r[3]} v {r[1]}: it was made", bool(of), True)
            if of:
                x = of[0][4]
                look.eq(f"stand {r[3]}: against whom, and when", (r[1], r[0]), (x.opp, f"{x.match.date:%d %b %y}"))
                # (both innings of a match can have had a third-wicket stand of 63; a side can be called "Trinidad & Tobago Stars")
                if all(e[3] for e in of) and "scorecard" not in r[4]:
                    look.eq(f"stand {r[3]} v {r[1]}: who", r[4].lstrip("≈ ") in {p for e in of for p in (" & ".join(e[3]), " & ".join(e[3][::-1]))}, True)
    for r in (b.get("stands") or {}).get("rows") or []:
        p = r.get("pair")
        if not p:
            continue
        of = [e for e in every if e[0] == r["wicket"] and e[3] and sorted(e[3]) == sorted((p["a"], p["b"]))]
        look.eq(f"wicket {r['wicket']}, {p['a']} & {p['b']}: their stands", p["stands"] >= len(of) and p["runs"] >= sum(e[1] for e in of), True)
        if len(of) == p["stands"]:
            top = max(of, key=lambda e: (e[1], e[2]))
            look.eq(f"wicket {r['wicket']}, {p['a']} & {p['b']}: runs and best", (p["runs"], p["best"]), (sum(e[1] for e in of), f"{top[1]}{'*' if top[2] else ''}"))


def whole(v: float) -> int:
    return math.floor(v + 0.5)


def usual_falls(innings: list[list[int]]) -> dict:
    """{wicket: the usual score when it falls}, from the scores at each innings' falls: the first wicket's middle score, then for each one the step between the middle scores of the innings that lost
    both."""
    out, at = {}, 0.0
    for k in range(1, 11):
        both = [f for f in innings if len(f) >= k]
        if not both:
            break
        at += median(f[k - 1] for f in both) - (median(f[k - 2] for f in both) if k > 1 else 0)
        out[k] = at
    return out


def usual(look, d, team, mine, theirs, one):
    if not d:
        return
    at, op = defaultdict(list), defaultdict(list)
    for box, xs in ((at, mine), (op, theirs)):
        for x in xs:
            for k, (_, s) in enumerate(x.falls, start=1):
                box[k].append(s)
    n, us, them = len(mine), *(usual_falls([[s for _, s in x.falls] for x in xs]) for xs in (mine, theirs))
    want = [k for k in sorted(at) if len(at[k]) >= 0.3 * n]
    stop = next((i for i, k in enumerate(want) if not min(at[k]) <= us[k] <= max(at[k])), len(want))          # (no usual that's higher than their highest)
    want = want[:stop]
    look.eq("wicket by wicket: which", [r[0] for r in d["rows"]], [f"{ordinal(k)} wicket" for k in want])
    gaps = {}
    for r, k in zip(d["rows"], want):
        u, v = whole(us[k]), whole(them[k]) if op[k] else None
        look.eq(f"wicket {k} usually falls at", (num(r[1]), num(r[2]), num(r[4]), num(r[5]), num(r[6])), (u, v, max(at[k]), min(at[k]), len(at[k])))
        look.eq(f"wicket {k}: beside theirs", num(r[3]), None if v is None else u - v)
        if v is not None:
            gaps[k] = u - v
    for word, k, best in (("ahead", *(max(gaps.items(), key=lambda z: z[1]) if gaps else (0, 0))), ("behind", *(min(gaps.items(), key=lambda z: z[1]) if gaps else (0, 0)))):
        g = re.search(rf"furthest {word} at the (\d+)\w\w wicket \(([+−]\d+)\)", d["shows"])
        real = best > 0 if word == "ahead" else best < 0
        look.eq(f"furthest {word}", g and (gaps.get(int(g[1])), num(g[2])), (best, best) if real else None)


def depth(look, d, team, secs, mine):
    if not d:
        return
    R = sum(q.runs for x in mine for q in x.bat)
    for r, (label, a, z) in zip(d["rows"], BANDS):
        own = sum(q.runs for x in mine for q in x.bat if a <= q.pos <= z)
        look.eq(f"{label}: runs", (r["label"], r["runs"]), (label, own))
        look.eq(f"{label}: share", r["value"], per(own, R, 100), 0.0051)
        if len(secs) == 1:
            by = defaultdict(lambda: [0, 0])
            for m in look.t.pick(section=secs[0]):
                for x in m.inns:
                    if look.t.counts(m, x.team):
                        for q in x.bat:
                            by[x.team][0] += q.runs * (a <= q.pos <= z)
                            by[x.team][1] += q.runs
            sh = [v[0] / v[1] * 100 for v in by.values() if v[1]]
            look.eq(f"{label}: the average team", r["ref"], sum(sh) / len(sh), 0.0051)
            look.eq(f"{label}: as it's said", r["note"], f"{own:,} run{'s' * (own != 1)} · average team {sum(sh) / len(sh):.0f}%") if abs(sum(sh) / len(sh) % 1 - 0.5) > 1e-6 else None


@check("Team, Overview: extras given away", "pages teams", "")
def extras(look, got):
    o = overview(look, got)
    d = o and o[0].get("discipline")
    if not d or len(o[2]) != 1 or not d["rows"]:
        return
    if d["every"]:                    # (it says it goes by every game, wherever it was)
        look.t = everywhere(look.t, got["page"])
    by, kinds = defaultdict(list), defaultdict(Counter)
    for m in look.t.pick(section=o[2][0]):
        for s in m.teams:
            if look.t.counts(m, s):
                x = [x for x in m.inns if x.team != s]
                if not x:          # (never bowled: no game to give extras away in)
                    continue
                by[s].append(sum(i.extras or 0 for i in x))
                for i in x:
                    kinds[s].update(i.parts or {})
    rate = {s: sum(v) / len(v) for s, v in by.items()}
    order = sorted(rate.values())
    for r in d["rows"]:
        s = r["player"]
        look.eq(f"{s}: extras a match", r["extras"], rate[s], 0.0051)
        look.eq(f"{s}: its place", r["place"], 1 + sum(v < rate[s] - 1e-9 for v in order))
        g = re.match(r"wides ([\d.]+) · no-balls ([\d.]+) · byes ([\d.]+) · leg byes ([\d.]+) per match", r["note"])
        if kinds[s] and g:
            k = kinds[s]
            for said, key in zip(g.groups(), ("w", "nb", "b", "lb")):
                if key in k:
                    look.eq(f"{s}: {key} a match", float(said), k[key] / len(by[s]), 0.0501)


@check("Squad: innings by innings", "pages teams", "/api/team")
def squad(look, got):
    pg = got.get("page") or {}
    b = pg.get("body")
    if look.path != "/api/team" or pg.get("tab") != "Squad" or not b:
        return
    t, team, secs = picked(look.t, pg), pg["team"], pg["ticked"]
    ids = {m.id for m in mine_in(t, secs, team)}
    for key, bat in (("by_innings_bat", True), ("by_innings_bowl", False)):
        d = b.get(key)
        if not d or not d.get("rows"):
            continue
        by = defaultdict(list)
        for s in secs:
            for q in (innings(look.t.of or look.t)[0][s] if bat else spells(look.t.of or look.t)[0][s]):
                m, x = (q.m, q.x) if bat else (q[1], q[2])
                if m.id in ids and (q.team if bat else q[0].team) == team and x.no <= 4:
                    by[q.p if bat else q[0].player].append((x.no, q if bat else q[0]))
        c = {h: i for i, h in enumerate(d["cols"])}
        n0 = None
        for r in d["rows"]:
            g = by[r[0]]
            at = f"{key} {r[0]}"
            look.eq(f"{at}: innings", r[c["Inns"]], len(g))
            look.eq(f"{at}: the most first", n0 is None or len(g) <= n0, True)
            n0 = len(g)
            if bat:
                pos = Counter(q.pos for _, q in g)
                look.eq(f"{at}: usual spot", pos[int(r[c["Usual spot"]][4:])], max(pos.values()))
            else:
                look.eq(f"{at}: wickets", r[c["Wkts"]], sum(q.wkts for _, q in g))
            for h, i in c.items():
                z = re.match(r"(?:(?:Bat|Bowl) )?(\d)(?:st|nd|rd|th)(?: inns)? (avg|SR|econ)$", h)
                if not z:
                    continue
                v = [q for n, q in g if n == int(z[1])]
                if not v:
                    look.eq(f"{at}: {h}", r[i], "–")
                elif bat:
                    look.text(f"{at}: {h}", r[i], ave(v) if z[2] == "avg" else per(sum(q.runs for q in v), sum(q.balls for q in v), 100), 1)
                else:
                    look.text(f"{at}: {h}", r[i], per(sum(q.runs for q in v), sum(q.wkts for q in v)) if z[2] == "avg" else per(sum(q.runs for q in v), sum(q.balls for q in v), 6), 1 if z[2] == "avg" else 2)

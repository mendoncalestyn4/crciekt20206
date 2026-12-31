"""Check 63: the attributes out of 20 and the scout's report, worked out again by separate code (see charts.py), from what the site says about them: where a player
ranks in the competition among everybody in a side for the same job with enough cricket there, each short record settled first, the overall weighed by what wins that kind of
cricket, and the report's verdict, strengths and weaknesses from those."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from statistics import median

from charts import check
from charts_player2 import taker
from charts_story import job_table

BAR = {"multi": (50, 100, 5), "one": (30, 50, 4), "t20": (20, 50, 3)}                      # a decent score, a big one, a haul
ENOUGH = {"multi": (8, 600), "one": (5, 180), "t20": (5, 90)}                              # innings batted, balls bowled
PULL = {"t20": 8, "one": 6, "multi": 5}
WEIGHTS = {"bat": {"multi": (40, 5, 5, 15, 15, 20), "one": (30, 25, 5, 15, 10, 15), "t20": (25, 30, 10, 15, 5, 15)},
           "bowl": {"multi": (35, 20, 5, 10, 10, 20), "one": (25, 35, 10, 5, 10, 15), "t20": (25, 30, 15, 5, 10, 15)}}
NAMES = {"bat": ["Run-scoring", "Tempo", "Boundary hitting", "Consistency", "Big scores", "Against the best"],
         "bowl": ["Wicket-taking", "Control", "Pressure", "Top-order hunter", "Match-winning spells", "Against the best"]}


def out_of_20(values: dict, low: bool) -> dict:
    """{player: 1 to 20} by place among them (level ones in the middle of their places), 20 the best."""
    values = {p: round(x, 9) for p, x in values.items()}
    v, n = sorted(values.values()), len(values)
    lo, hi = {}, {}
    for i, x in enumerate(v):
        lo.setdefault(x, i + 1)
        hi[x] = i + 1
    out = {}
    for p, x in values.items():
        place = (lo[x] + hi[x]) / 2                 # (from the lowest)
        if low:
            place = n + 1 - place
        out[p] = min(20, max(1, math.ceil(round(place / n * 20, 9))))
    return out


def sheet(t, sec: str) -> dict:
    """Everybody's attributes in one competition: {"bat": {player: {...}}, "bowl": {...}, "kind", "dots"}."""
    if not hasattr(t, "_scout"):
        t._scout = {}
    if sec in t._scout:
        return t._scout[sec]
    ms = [m for m in t.pick(section=sec)]
    kind = Counter(m.kind for m in ms).most_common(1)[0][0]
    decent, big, haul = BAR[kind]
    k, job = PULL[kind], job_table(t, sec)
    played, won = Counter(), Counter()
    for m in ms:
        for side in m.teams:
            played[side] += 1
            won[side] += m.how == "win" and m.winner == side
    level = {s: (won[s] + 2) / (n + 4) for s, n in played.items()}
    mid = median(level.values())
    best = {s for s, v in level.items() if v > mid}
    b, w = defaultdict(Counter), defaultdict(Counter)
    printed = Counter()
    for m in ms:
        if m.no_ball():
            continue
        for x in m.listed:
            for q in x.bat:
                if q.batted:
                    d = b[q.player]
                    d.update(inns=1, runs=q.runs, outs=int(bool(q.out)), balls=q.balls, edge=4 * q.fours + 6 * q.sixes, decent=int(q.runs >= decent), big=int(q.runs >= big))
                    if m.other(x.team) in best:
                        d.update(met=1, sr=q.runs, so=int(bool(q.out)))
                    if q.out and q.pos <= 3:
                        who = taker(x, q)
                        if who:
                            w[who]["top"] += 1
            for q in x.bowl:
                if q.balls:
                    printed[q.kind] += 1
                    d = w[q.player]
                    d.update(inns=1, runs=q.runs, balls=q.balls, wkts=q.wkts, hauls=int(q.wkts >= haul), second=int(q.second or 0))
                    if x.team in best:
                        d.update(met=1, sr=q.runs, sw=q.wkts)
    dots = printed["D"] > sum(printed.values()) / 2
    out = dict(kind=kind, dots=dots)
    a = {p: d for p, d in b.items() if d["inns"] >= ENOUGH[kind][0] and job.get(p) != "bowl"}
    tot = Counter()
    for d in a.values():
        tot.update(d)
    if a:
        avg, savg = tot["runs"] / max(tot["outs"], 1), tot["sr"] / max(tot["so"], 1)
        share, on = tot["decent"] / max(tot["inns"], 1e-9), tot["big"] / max(tot["decent"], 1e-9)
        v = [{p: (d["runs"] + k * avg) / (d["outs"] + k) for p, d in a.items()}, {p: d["runs"] / d["balls"] * 100 if d["balls"] else 0 for p, d in a.items()},
             {p: d["edge"] / d["balls"] * 100 if d["balls"] else 0 for p, d in a.items()}, {p: (d["decent"] + 5 * share) / (d["inns"] + 5) for p, d in a.items()},
             {p: (d["big"] + 3 * on) / (d["decent"] + 3) for p, d in a.items()}, {p: (d["sr"] + k * savg) / (d["so"] + k) for p, d in a.items()}]
        s = [out_of_20(x, False) for x in v]
        out["bat"] = {p: dict(d=d, marks=[None if i == 4 and d["decent"] < 2 or i == 5 and not d["met"] else s[i][p] for i in range(6)]) for p, d in a.items()}
    a = {p: d for p, d in w.items() if d["balls"] >= ENOUGH[kind][1] and job.get(p) != "bat"}
    tot = Counter()
    for d in a.values():
        tot.update(d)
    if a:
        bpw, savg = tot["balls"] / max(tot["wkts"], 1), tot["sr"] / max(tot["sw"], 1)
        top, hauls = tot["top"] / max(tot["wkts"], 1e-9), tot["hauls"] / max(tot["inns"], 1e-9)
        v = [({p: (d["balls"] + k * bpw) / (d["wkts"] + k) for p, d in a.items()}, True), ({p: d["runs"] / d["balls"] for p, d in a.items()}, True),
             ({p: d["second"] / d["balls"] for p, d in a.items()}, False), ({p: (d["top"] + 5 * top) / (d["wkts"] + 5) for p, d in a.items()}, False),
             ({p: (d["hauls"] + 5 * hauls) / (d["inns"] + 5) for p, d in a.items()}, False), ({p: (d["sr"] + k * savg) / (d["sw"] + k) for p, d in a.items()}, True)]
        s = [out_of_20(x, low) for x, low in v]
        out["bowl"] = {p: dict(d=d, marks=[None if i == 3 and d["wkts"] < 3 or i == 5 and not d["met"] else s[i][p] for i in range(6)]) for p, d in a.items()}
    for j in ("bat", "bowl"):
        out.setdefault(j, {})
        for r in out[j].values():
            on = [(m, x) for m, x in zip(r["marks"], WEIGHTS[j][kind]) if m is not None]
            r["all"] = sum(m * x for m, x in on) / sum(x for _, x in on)
        alls = [r["all"] for r in out[j].values()]
        for r in out[j].values():
            r["place"] = (1 + sum(v > r["all"] + 1e-9 for v in alls)) / len(alls)
    out["raw"] = (b, w)
    t._scout[sec] = out
    return out


def behind(j: str, name: str, d: Counter, s: dict) -> list:
    """The figures in the words beside an attribute: [(figure, decimals)], or None for "never out", "no wicket yet"."""
    decent, big, haul = BAR[s["kind"]]
    div = lambda a, b: a / b if b else None                  # noqa: E731
    return {("bat", "Run-scoring"): [(div(d["runs"], d["outs"]), 1)], ("bat", "Tempo"): [(div(100 * d["runs"], d["balls"]), 0)], ("bat", "Boundary hitting"): [(div(100 * d["edge"], d["balls"]), 0), (100, 0)],
            ("bat", "Consistency"): [(decent, 0), (100 * d["decent"] / max(d["inns"], 1), 0)],
            ("bat", "Big scores"): [(d["big"], 0), (d["decent"], 0), (decent, 0), (big, 0)][0 if d["decent"] > 1 else 2:] if d["decent"] else [(decent, 0)],
            ("bat", "Against the best"): [(div(d["sr"], d["so"]), 1)],
            ("bowl", "Wicket-taking"): [(div(d["balls"], d["wkts"]), 0)], ("bowl", "Control"): [(6 * d["runs"] / max(d["balls"], 1), 2)],
            ("bowl", "Pressure"): [(100 * d["second"] / max(d["balls"], 1), 0)] if s["dots"] else [(600 * d["second"] / max(d["balls"], 1), 0), (100, 0)],
            ("bowl", "Top-order hunter"): [(d["top"], 0)] * bool(d["top"]) + [(d["wkts"], 0)] if d["wkts"] > 1 else [], ("bowl", "Match-winning spells"): [(haul, 0), (d["hauls"], 0), (d["inns"], 0)],
            ("bowl", "Against the best"): [(div(d["sr"], d["sw"]), 1)]}[j, name]


@check("Player: attributes and the scout's report", "pages players", "/api/player")
def scout(look, got):
    x = got.get("profile")
    if look.path != "/api/player" or not isinstance(x, dict) or not x.get("attributes"):
        return
    t, a, rep, p = look.t, x["attributes"], x["report"], got["player"]
    s = sheet(t, a["section"])
    for j in ("bat", "bowl"):
        look.eq(f"how many {j} are ranked", a["pool"][j], len(s[j]))
        mine = s[j].get(p)
        look.eq(f"rated with {j}", bool(a[j]), mine is not None)
        if not mine or not a[j]:
            n = s["raw"][j == "bowl"].get(p, Counter())
            have, need = (n["inns"], ENOUGH[s["kind"]][0]) if j == "bat" else (n["balls"], ENOUGH[s["kind"]][1])
            unit = 1 if j == "bat" else 6
            if a["short"].get(j):
                look.eq(f"what's missing with {j}", [int(q) for q in re.findall(r"\d+", a["short"][j])], [have // unit, need // unit])
            else:
                look.eq(f"nothing said of {j}", have == 0 or have >= need, True)
            continue
        for row, name, mark in zip(a[j], NAMES[j], mine["marks"]):
            look.eq(f"{j} {name}", (row["name"], row["score"]), (name, mark))
            said = [float(q.replace(",", "")) for q in re.findall(r"[\d,]*\d(?:\.\d+)?", row["text"])]
            fig = behind(j, name, mine["d"], s)
            if any(v is None for v, _ in fig):
                look.eq(f"{j} {name}: said without a number", said, [])
            else:
                look.eq(f"{j} {name}: the figures behind it", len(said) == len(fig) and all(abs(q - v) <= 0.5 * 10 ** -dec + 1e-6 for q, (v, dec) in zip(said, fig)) or (said, fig), True)
        look.eq(f"{j} overall", a[f"{j}_overall"], mine["all"], by=0.0501)
    jobs = [j for j in ("bat", "bowl") if p in s[j]]
    if rep.get("none"):
        look.eq("no report", jobs, [])
        return
    main = max(jobs, key=lambda j: round(s[j][p]["all"], 1))
    place, over = s[main][p]["place"], s[main][p]["all"]
    who = {"bat": "batter", "bowl": "bowler"}[main]
    if len(jobs) == 2 and abs(round(s["bat"][p]["all"], 1) - round(s["bowl"][p]["all"], 1)) >= 8:         # (far better at one: judged at that one, the other said)
        look.eq("the other job said", re.search(r"; (bowls|bats) too \(([\d.]+) out of 20\)", rep["verdict"]).groups(), ("bowls" if main == "bat" else "bats", f"{round(s['bowl' if main == 'bat' else 'bat'][p]['all'], 1):g}"))
    elif len(jobs) == 2:
        who, two = "all-rounder", {q: (s["bat"][q]["all"] + s["bowl"][q]["all"]) / 2 for q in s["bat"] if q in s["bowl"]}
        over = two[p]
        place = 0 if over >= max(two.values()) - 1e-9 else (1 + sum(v > over + 1e-9 for v in two.values())) / len(two)
    look.eq("the report's overall", rep["overall"], over, by=0.0501)
    place = max(place, 0.4 if over >= 7 else 0.8) if round(over, 1) < 10 else place
    want = "One of the best" if place <= 0.1 else "A good, reliable" if place <= 0.4 else "A squad" if place <= 0.8 else "Struggling as"
    look.eq("the verdict", (rep["verdict"].startswith(want), who in rep["verdict"]), (True, True))
    short = all(s[j][p]["d"]["inns"] < 2 * ENOUGH[s["kind"]][0] if j == "bat" else s[j][p]["d"]["balls"] < 2 * ENOUGH[s["kind"]][1] for j in jobs)
    look.eq("a short record said", "short record" in rep["verdict"], short)
    marks = [(j, n, v) for j in jobs for n, v in zip(NAMES[j], s[j][p]["marks"]) if v is not None]
    score = lambda rows: sorted((int(re.search(r"(\d+)/20\)$", q)[1]) for q in rows), reverse=True)          # noqa: E731
    look.eq("the strengths", score(rep["strengths"]), sorted((v for _, _, v in marks if v >= 15), reverse=True)[:3])
    look.eq("the weaknesses", sorted(score(rep["weaknesses"])), sorted(v for j, _, v in marks if v <= 6 and (j == main or who == "all-rounder"))[:2])

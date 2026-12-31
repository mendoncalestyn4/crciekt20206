"""The planner's pages that stand on what a player is worth, counted again (see charts.py) from worthwhile.py's separate count: the XI lab (every player's worth, the swaps and what they'd change), Knocking
on the door (each change's figures, what it would add, who was left out), who bowls when, and the players who move a predicted result most."""

from __future__ import annotations

import math
import re

from charts import check, per
from charts_rest3 import by_day
from worthwhile import MAIN, Worth, a_run

NUM = lambda s: float(str(s).replace(",", "").replace("−", "-").replace("+", "").rstrip("%"))      # noqa: E731


def worth(t):
    """The separate count of what everybody is worth, once a career: (Worth, {competition: levels})."""
    if not hasattr(t, "_worth"):
        from ccstats.scouting import countries
        d = countries(t.career)
        t._worth = (Worth(t, set(d[d.shared].player) if len(d) else set()), {})
    return t._worth


def levels(t, sec: str) -> tuple:
    w, kept = worth(t)
    if sec not in kept:
        kept[sec] = w.levels(sec)
    return w, kept[sec]


def moved(p: float, runs: float, a_run: float) -> float:
    """A chance (0 to 1) moved by so many runs a match, each worth `a_run` points of chance in an even game."""
    p = min(max(p, .01), .99)
    return 1 / (1 + math.exp(-(math.log(p / (1 - p)) + a_run / 25 * runs)))


def a_run_in(t, sec: str) -> float:
    kept = t.__dict__.setdefault("_a_run", {})
    if sec not in kept:
        kept[sec] = a_run(worth(t)[0], sec)
    return kept[sec]


def said(w, sec, x: dict, job: str) -> str:
    bat = f"average {x['avg']:.1f}" + ("" if w.kind[sec] == "multi" else f", strike rate {x['rpb'] * 100:.0f}")
    bowl = f"bowling average {x['bowl_avg']:.1f}" + ("" if w.kind[sec] == "multi" else f", economy {x['bowl_rpb'] * 6:.2f}")
    return bat if job == "bat" else bowl if job == "bowl" else f"{bat}; {bowl}"


def alike(look, what: str, page: str, mine: str) -> None:
    """The same words, each figure within its last decimal (a half falls either way)."""
    f = r"\d+(?:\.\d+)?"
    a, b = re.findall(f, page), re.findall(f, mine)
    ok = re.sub(f, "#", page) == re.sub(f, "#", mine) and len(a) == len(b) and all(abs(float(x) - float(y)) <= 10 ** -len(x.partition(".")[2]) + 1e-9 for x, y in zip(a, b))
    look.eq(what, page if not ok else True, mine if not ok else True)


def job_of(w, sec, x: dict) -> str:
    """What they're in a side for: a regular bowler who bats high and well enough is judged on both."""
    if not x["bowls"]:
        return "bat"
    top = sum(s[0] for s in w.us[sec]["slot"][:7]) / 7
    return "both" if x["place"] <= 7.5 and x["avg"] >= .6 * top else "bowl"


@check("XI lab", "pages", "/api/planner")
def lab(look, got):
    b = (got.get("body") or {}).get("lab")
    if got.get("tab") != "XI lab" or not b or b.get("none") or not b.get("rows"):
        return
    sec, team = b["section"], b["team"]
    w, L = levels(look.t, sec)
    near = lambda what, a, z: look.eq(what, a, z, by=.0101)      # noqa: E731
    p, d = b["chance"]["win"] / (b["chance"]["win"] + b["chance"]["lose"]), (b["chance"].get("draw") or 0) / 100
    one = a_run_in(look.t, sec)
    points = lambda runs: (moved(p, runs, one) - p) * (1 - d) * 100      # noqa: E731
    xi = [r["player"] for r in b["rows"]]
    look.eq("in the order they bat", xi, sorted(xi, key=lambda n: (L[n]["place"] if n in L else 8.0, n)))
    main = sorted((n for n in xi if n in L and L[n]["bowls"]), key=lambda n: (-L[n]["load"], -L[n]["bowl_all"], n))[:MAIN[w.kind[sec]][0]]
    near("the eleven's strength", b["strength"]["mine"], w.eleven(sec, L, xi))
    near("theirs", b["strength"]["theirs"], w.eleven(sec, L, [r["player"] for r in b["their"]]))

    def who(r, at):
        x = L.get(r["player"])
        if x is None:
            look.eq(f"{at} nothing to go by", (r["games"], r["worth"]), (0, 0))
            return None
        job = job_of(w, sec, x)
        look.eq(f"{at} what for", r["job"], job)
        alike(look, f"{at} what to expect", r["expect"], said(w, sec, x, job))
        look.eq(f"{at} matches here, elsewhere, new", (r["games"], r["other"], r["new"]), (x["games"], int(x["other"]), x["new"]))
        return x
    for side, rows, sign in (("yours", b["rows"], 1), ("theirs", b["their"], -1)):
        bowl = main if sign > 0 else sorted((r["player"] for r in rows if r["player"] in L and L[r["player"]]["bowls"]), key=lambda n: (-L[n]["load"], -L[n]["bowl_all"], n))[:MAIN[w.kind[sec]][0]]
        for k, r in enumerate(rows, 1):
            at = f"{side}, {r['player']}"
            x = who(r, at)
            bat, ball = (w.bat(sec, x, k), x["bowl_all"] if r["player"] in bowl else 0.0) if x else (0.0, 0.0)
            look.eq(f"{at} place", r["slot"], k)
            near(f"{at} with the bat", r["bat"], bat)
            near(f"{at} with the ball", r["bowl"], ball)
            near(f"{at} together", r["worth"], bat + ball)
            near(f"{at} points", r["points"], points(bat + ball) * sign)
            if "without" in r:
                near(f"{at} without them", r["without"], -points(-(bat + ball)))
    base = w.eleven(sec, L, xi)
    for r in b["swaps"]:
        at = f"{r['player']} for {r['out']}"
        who(r, at)
        gain = w.eleven(sec, L, [r["player"] if n == r["out"] else n for n in xi]) - base
        near(f"{at}: runs", r["runs"], gain)
        look.eq(f"{at}: points", r["points"], points(gain), by=.0101)          # (from the chance as it's shown, to a tenth)
        look.eq(f"{at}: bat and ball", r["bat"] + r["bowl"], gain, by=.0101)
    for r in b["bench"]:
        x = who(r, f"bench, {r['player']}")
        if x:
            near(f"bench, {r['player']} worth", r["worth"], x["bat_all"] if r["job"] == "bat" else x["bowl_all"] if r["job"] == "bowl" else x["bat_all"] + x["bowl_all"])
    near("how much it moved", b["moved"], b["chance"]["win"] - b["was"]["win"])


@check("Knocking on the door", "pages", "/api/planner")
def door(look, got):
    b = (got.get("body") or {}).get("door")
    if got.get("tab") != "Knocking on the door" or not b or not b.get("changes"):
        return
    sec, team = got["section"], got["team"]
    t, (w, L) = look.t, levels(look.t, sec)
    games = by_day(list(t.pick(section=sec, team=team)))
    last_two = list(dict.fromkeys(m.season for m in reversed(games)))[:2]
    lately = [m for m in games if m.season in last_two]
    in_ = lambda n: sum(any(z.player == n for x in m.listed if x.team == team for z in x.bat) for m in lately if not m.no_ball())      # noqa: E731
    words = lambda n: ("the last match" if in_(n) else "not in the last match") if len(lately) == 1 else f"{in_(n)} of the last {len(lately)} match{'es' if len(lately) != 1 else ''}" if in_(n) < len(lately) else f"all of the last {len(lately)} match{'es' if len(lately) != 1 else ''}"      # noqa: E731
    share = MAIN[w.kind[sec]]
    ball = w.us[sec]["balls"]
    was, before = None, None
    for c in b["changes"]:
        new = c["swap"].split("|")
        old = [c["player"] if n == c["into"]["player"] else n for n in new]
        was = was or old
        look.eq(f"{c['player']} out: the same eleven each time", old, was)
        figure = {"Average": lambda x: x["avg"], "Batting average": lambda x: x["avg"], "Strike rate": lambda x: x["rpb"] * 100, "Wickets a match": lambda x: x["wpb"] * ball, "Runs given away a match": lambda x: x["bowl_rpb"] * ball,
                  "Bowling average": lambda x: x["bowl_avg"], "Economy": lambda x: x["bowl_rpb"] * 6}
        for r in c["tape"]:
            for side, n in (("out", c["player"]), ("into", c["into"]["player"])):
                look.eq(f"{n}: {r['label']}", NUM(r[side]), figure[r["label"]](L[n]), by=.51 * 10 ** -len(r[side].partition(".")[2]) + 1e-9)
        look.eq(f"{c['player']}: how often lately", c["lately"], words(c["player"]))
        a, z = w.parts(sec, L, old), w.parts(sec, L, new)
        gain = {"bat": z[0] - a[0], "bowl": z[1] - a[1], "both": sum(z) - sum(a)}
        for v, unit in re.findall(r"([\d.]+)(?: more)?(?: runs)? (with the bat|with the ball)", c["gain"]) or []:
            look.eq(f"{c['into']['player']} for {c['player']}, {unit}", float(v), abs(gain["bat" if "bat" in unit else "bowl"]), by=.0501)
        q = re.fullmatch(r"(add|save) ([\d.]+) runs a match", c["gain"])
        if q:
            look.eq(f"{c['into']['player']} for {c['player']}", float(q[2]), gain["bat" if q[1] == "add" else "bowl"], by=.0501)
        now = gain[c["job"]]
        look.eq(f"{c['player']}: the most to gain first", before is None or now <= before + 1e-6, True)
        before = now
        for r in c["others"]:
            y = w.parts(sec, L, [r["player"] if n == c["player"] else n for n in old])
            g = {"bat": y[0] - a[0], "bowl": y[1] - a[1], "both": sum(y) - sum(a)}
            # (somebody who bowls in a batter's place, in an eleven short of bowlers: judged on both)
            fills = L[r["player"]]["bowls"] and not L[c["player"]]["bowls"] and sum(n in L and L[n]["bowls"] for n in old) < w.us[sec]["main"]
            look.eq(f"{r['player']} for {c['player']}", r["gain"], g["both"] if fills else g[c["job"]], by=.0501)
    _ = share


@check("Who bowls when", "pages", "/api/planner")
def plan(look, got):
    b = (got.get("body") or {}).get("real_plan")
    if not b or not b.get("rows"):
        return
    sec = got["section"]
    w, L = levels(look.t, sec)
    several = w.kind[sec] == "multi"
    total = [0.0, 0.0, 0]
    rows = []
    for r in b["rows"]:
        x = L[r["player"]]
        balls = int(re.match(r"\d+", r["overs"])[0]) * (1 if "ball" in r["overs"] else 6)
        rows.append((r, x, balls))
        total[0], total[1], total[2] = total[0] + x["bowl_rpb"] * balls, total[1] + x["wpb"] * balls, total[2] + balls
        look.eq(f"{r['player']} economy", r["economy"], x["bowl_rpb"] * 6, by=.0051)
        look.eq(f"{r['player']} average", r["average"], x["bowl_avg"], by=.0051)
        look.eq(f"{r['player']} new, spells", (r["new"], r["spells"]), (x["new"], x["spells"]))
    full = total[1] <= 10 and not b["total"].endswith(" all out")          # (an attack that would take more than ten has them out sooner: its runs come down with it)
    if full:
        for r, x, balls in rows:
            look.eq(f"{r['player']} runs", r["runs"], x["bowl_rpb"] * balls, by=.5001)
            look.eq(f"{r['player']} wickets", r["wickets"], x["wpb"] * balls, by=.0501)
        g = re.fullmatch(r"([\d,]+) for (\d+)", b["total"])
        look.eq("in all", int(g[1].replace(",", "")), total[0], by=.5001)
        look.eq("in all, wickets", int(g[2]), total[1], by=.5001)
        u = sum(z.wr for z in w.all[sec].values()) / sum(z.wb for z in w.all[sec].values()) * total[2]
        look.eq("the usual attack", b["usual"], u, by=.5001)
    names = [r["player"] for r, *_ in rows]
    best = sorted([*names, *(r["player"] for r in b["others"])], key=lambda n: (-L[n]["bowl_all"], n))
    look.eq("the five best", set(best[:5]), set(names))
    for r in b["others"]:
        look.eq(f"{r['player']}, not needed", (round(r["economy"], 2), round(r["average"], 2)), (round(L[r["player"]]["bowl_rpb"] * 6, 2), round(L[r["player"]]["bowl_avg"], 2)))
    if b.get("order") and not several:
        look.eq("nobody twice running", all(a != z for a, z in zip(b["order"], b["order"][1:]) if a), True)
        for r, _, balls in rows:
            look.eq(f"{r['player']} bowls as often as it says", b["order"].count(r["player"]) * (5 if b["unit"] == "five balls" else 6), balls)


_ = per

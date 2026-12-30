"""The player page's charts counted again (see charts.py): Batting (22A, 23A, 24B, 25E, 25H, 26D, 27B, 28E, 29A and the older ones beside them) and Bowling."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from charts import check, per
from truth import BEFORE

WAY = {"c": "caught", "b": "bowled", "lbw": "lbw", "run": "run out", "st": "stumped", "hit": "hit wicket"}
MARKS = {"multi": (20, 50, 100, 150), "one": (20, 50, 100, 150), "t20": (10, 30, 50, 100)}
FINISH = {"multi": (50, 100), "one": (50, 100), "t20": (30, 50)}
STAR = {"multi": 100, "one": 100, "t20": 50}


class In:
    """One innings of one batter."""

    __slots__ = ("p", "m", "x", "pos", "runs", "balls", "fours", "sixes", "out", "way", "opp", "team", "score", "down", "season", "section", "kind", "q", "by")


def innings(t) -> dict:
    """{competition: every innings batted in it, the first played first}, and {player: theirs}."""
    if hasattr(t, "_innings"):
        return t._innings
    by, who = defaultdict(list), defaultdict(list)
    for m in t.matches:
        if m.no_ball():
            continue
        for x in m.inns:
            fall = [s for _, s in x.falls]
            for b in x.bat:
                if not b.batted:
                    continue
                i = In()
                i.p, i.m, i.x, i.pos, i.runs, i.balls, i.fours, i.sixes, i.out, i.opp, i.team = b.player, m, x, b.pos, b.runs, b.balls, b.fours, b.sixes, b.out, x.opp, x.team
                w = b.how.lower().split(" ")[0]
                i.way = None if not b.out else WAY.get("c" if w in ("c&b", "c.&") else w, "out, how not printed" if w.startswith(("rtrd", "ret")) else w)
                i.down = b.pos - 2 if b.pos > 2 else None
                i.score = fall[i.down - 1] if i.down and len(fall) >= i.down else None
                i.season, i.section, i.kind, i.q = m.season, m.section, m.kind, None
                by[m.section].append(i)
                who[b.player].append(i)
    t._innings = by, who
    return t._innings


def quantile(v: list, q: float) -> float:
    v = sorted(v)
    k = (len(v) - 1) * q
    a = int(math.floor(k))
    return v[a] + (v[min(a + 1, len(v) - 1)] - v[a]) * (k - a)


def cuts(t, section: str) -> dict:
    if not hasattr(t, "_cuts"):
        t._cuts = {}
    if section not in t._cuts:
        at = defaultdict(list)
        for m in t.pick(section=section):
            for x in m.inns:
                for w, s in x.falls:
                    at[w].append(s)
        t._cuts[section] = {w: [quantile(v, q) for q in (.25, .5, .75)] for w, v in at.items() if len(v) >= 8}
    return t._cuts[section]


def quarter(t, i) -> int:
    if i.q is None:
        c = cuts(t, i.section).get(i.down) if i.down and i.score is not None else None
        i.q = -1 if c is None else sum(i.score >= z for z in c)
    return i.q


WIDEN: list = []        # (the keys that end in the place in the order, where the next one asks for no place at all)


class Usual:
    """What everybody comes to with the same values of the first of these keys that has at least `least` of the denominator."""

    def __init__(self, rows, keys, num, den, least):
        self.keys, self.tab = keys, []
        for k in keys:
            a, b = defaultdict(float), defaultdict(float)
            for r in rows:
                kk = k(r)
                a[kk] += num(r)
                b[kk] += den(r)
            tab = {x: a[x] / b[x] for x in b if b[x] >= least and b[x]}
            if not BEFORE and k in WIDEN:           # (a place few have batted at: with those nearest to it, one further each way until there are enough)
                for x in [x for x in b if x not in tab]:
                    put = (lambda v, x=x: v) if not isinstance(x, tuple) else (lambda v, x=x: (*x[:-1], v))
                    at = x[-1] if isinstance(x, tuple) else x
                    for far in range(1, 12):
                        some = [put(v) for v in range(at - far, at + far + 1) if put(v) in b]
                        if sum(b[z] for z in some) >= max(least, 1e-9):
                            tab[x] = sum(a[z] for z in some) / sum(b[z] for z in some)
                            break
            self.tab.append(tab)

    def __call__(self, r):
        for k, t in zip(self.keys, self.tab):
            v = t.get(k(r))
            if v is not None:
                return v
        return None


PLACE = (lambda r: r.pos, lambda r: 0)
SEASON = (lambda r: (r.season, r.pos), PLACE[0], lambda r: 0)
WALKED = (lambda r: (r.q, r.pos), lambda r: r.q, lambda r: 0)
WIDEN += [PLACE[0], WALKED[0]]


def usual(t, section, name, keys, num, den, least):
    if not hasattr(t, "_usual"):
        t._usual = {}
    k = (section, name)
    if k not in t._usual:
        t._usual[k] = Usual(innings(t)[0][section], keys, num, den, least)
    return t._usual[k]


def mean(vals, weights=None):
    vals = list(vals)
    weights = [1] * len(vals) if weights is None else list(weights)
    ok = [(v, w) for v, w in zip(vals, weights) if v is not None and w > 0]
    return sum(v * w for v, w in ok) / sum(w for _, w in ok) if ok else None


def tail(k: int, n: int, u: float, up: bool) -> float:
    """The chance of k or more (or k or fewer) of n when each has the chance u."""
    ks = range(k, n + 1) if up else range(0, k + 1)
    return sum(math.exp(math.log(math.comb(n, i)) + i * math.log(u) + (n - i) * math.log(1 - u)) for i in ks)


def state(k, n, u):
    if u is None or not n:
        return "same"
    gap = k / n - u
    if abs(gap) < 0.03 - 1e-9:
        return "same"
    if u <= 0 or u >= 1:
        return "same" if n < 10 else "bit_more" if gap > 0 else "bit_less"
    word = "more" if gap > 0 else "less"
    if tail(k, n, u, gap > 0) <= 0.025 + 1e-12:
        return word
    return "bit_" + word if abs(gap) >= math.sqrt(max(u * (1 - u), 0.01) / n) - 1e-9 and (gap < 0 or k >= 3) else "same"


def picked(look, got):
    """(player, competitions ticked, season, their innings here) of a player's page."""
    if look.path != "/api/player" or not got.get("player"):
        return None
    secs, season = got.get("ticked") or [], got.get("season")
    if not secs:
        return None
    label = None
    if season not in ("", None, "All seasons"):
        return None         # (a season's own page: looked at by hand below)
    mine = [i for i in innings(look.t)[1].get(got["player"], []) if i.section in secs]
    return got["player"], secs, label, mine


def high(rows) -> str:
    if not rows:
        return "–"
    x = max(rows, key=lambda i: (i.runs, not i.out))
    return f"{x.runs}{'' if x.out else '*'}"


def ave(rows):
    o = sum(i.out for i in rows)
    return sum(i.runs for i in rows) / o if o else None


def said_ave(rows):
    """An average as a page says it: never out, none (until 25 December some pages said the runs themselves)."""
    return sum(i.runs for i in rows) / max(sum(i.out for i in rows), 1) if BEFORE and rows else ave(rows)


@check("a batter's figures", "players pages", "")
def bat_figures(look, got):
    o = picked(look, got)
    if not o or not got.get("batting"):
        return
    p, secs, _, mine = o
    b, k = got["batting"], got["batting"]["kpis"]
    runs, outs, balls = sum(i.runs for i in mine), sum(i.out for i in mine), sum(i.balls for i in mine)
    look.eq("innings", (k["innings"], k["runs"], k["outs"], k["balls"]), (len(mine), runs, outs, balls))
    look.eq("average", k["average"], per(runs, outs))
    look.eq("strike rate", k["strike_rate"], per(runs, balls, 100))
    look.eq("highest", k["high_score"], high(mine))
    look.eq("fifties and hundreds", (k["fifties"], k["hundreds"]), (sum(50 <= i.runs < 100 for i in mine), sum(i.runs >= 100 for i in mine)))
    f = b["form"]
    look.eq("every innings", f["values"], [i.runs for i in mine])
    look.eq("every innings' match", f["ids"], [i.m.id for i in mine])
    w = f["window"]
    look.eq("the window", w, 10 if len(mine) >= 20 else 5)
    want = [None if n < w else said_ave(mine[n - w:n]) for n in range(1, len(mine) + 1)]
    look.eq("the line over the last ones", all((a is None) == (z is None) and (a is None or abs(a - z) <= 0.0501) for a, z in zip(f["rolling"], want)) and len(want) == len(f["rolling"]), True)
    look.eq("the dashed line", f["overall"], said_ave(mine), by=0.0501)
    n50, n100 = sum(i.runs >= 50 for i in mine), sum(i.runs >= 100 for i in mine)
    big = ([f"{n50 - n100} {'fifty' if n50 - n100 == 1 else 'fifties'}"] if n50 > n100 else []) + ([f"{n100} hundred{'' if n100 == 1 else 's'}"] if n100 else [])
    look.eq("the skyline's sentence", f["tell"].split(" in ")[0], " and ".join(big) if big else "No fifties yet")
    n = min(f["window"], len(mine))
    last = mine[-n:]
    if outs and len(mine) > n and said_ave(last) is None:
        look.eq("not out in the last ten", re.search(r"Not out in any of the last (\d+), against an average of ([\d.]+)", f["tell"]).groups(), (str(n), f"{runs / outs:.1f}"))
    elif outs and len(mine) > n:
        look.eq("the last ten", re.search(r"The last (\d+) average ([\d.]+), against ([\d.]+)", f["tell"]).groups(), (str(n), f"{said_ave(last):.1f}", f"{runs / outs:.1f}"))
    best = max(mine, key=lambda i: (i.runs, not i.out))
    look.eq("the best innings", f["best"].split(" off ")[0], f"{best.runs}{'' if best.out else '*'}")
    for r in b["season_table"]["rows"]:
        g = [i for i in mine if i.season == r["season"]] if len(secs) == 1 else None
        if g is None:
            continue
        look.eq(f"{r['season']} innings", (r["Inns"], r["Runs"].replace(",", ""), r["HS"]), (str(len(g)), str(sum(i.runs for i in g)), high(g)))
        look.text(f"{r['season']} average", r["Avg"], ave(g), 2)
        look.text(f"{r['season']} strike rate", r["SR"], per(sum(i.runs for i in g), sum(i.balls for i in g), 100), 1)
        look.eq(f"{r['season']} the rest", (r["50"], r["100"], r["0"], r["4s"], r["6s"], r["BF"].replace(",", ""), r["NO"]),
                tuple(str(x) for x in (sum(50 <= i.runs < 100 for i in g), sum(i.runs >= 100 for i in g), sum(i.runs == 0 and i.out for i in g), sum(i.fours for i in g), sum(i.sixes for i in g),
                                       sum(i.balls for i in g), sum(not i.out for i in g))))


@check("22A the ground", "players pages", "")
def c22(look, got):
    o = picked(look, got)
    if not o or not (got.get("batting") or {}).get("runs_from") or got["batting"]["runs_from"].get("empty"):
        return
    p, secs, _, mine = o
    d = got["batting"]["runs_from"]
    runs, n4, n6 = sum(i.runs for i in mine), sum(i.fours for i in mine), sum(i.sixes for i in mine)
    four, six, run = n4 * 4, n6 * 6, runs - n4 * 4 - n6 * 6
    look.eq("runs", (d["fours"], d["sixes"], d["running"], d["n4"], d["n6"]), (four, six, run, n4, n6))
    share = {"four": per(four, runs, 100), "six": per(six, runs, 100), "run": per(run, runs, 100)}
    for k, v in share.items():
        look.eq(f"share {k}", d["share"][k], v)
        look.eq(f"whole {k}", abs(d["whole"][k] - v) < 1, True)
    look.eq("whole numbers add up", sum(d["whole"].values()), 100)
    if d["usual"]:
        u = {}
        for k, f in (("four", lambda r: r.fours * 4), ("six", lambda r: r.sixes * 6)):
            u[k] = 100 * mean((usual(look.t, i.section, "22" + k, PLACE, f, lambda r: r.runs, 200)(i) for i in mine), (i.runs for i in mine))
        u["run"] = 100 - u["four"] - u["six"]
        for k, v in u.items():
            look.eq(f"usual {k}", d["usual"][k], v)
        gap = {"in fours": ("four", share["four"] - u["four"]), "in sixes": ("six", share["six"] - u["six"]), "run": ("run", share["run"] - u["run"])}
        most = max(abs(g) for _, g in gap.values())
        if most >= 3.01:
            word, what = re.match(r"(More|Less) (in fours|in sixes|run)(?: between the wickets)? than usual", d["tell"]).groups()
            k, g = gap[what]
            look.eq("the sentence", (word, abs(abs(g) - most) < 1e-6), ("More" if g > 0 else "Less", True))            # (the biggest gap there is; two as big: either)
            a, b = map(int, re.findall(r"(\d+)%", d["tell"]))
            look.eq("the sentence's numbers", (a, abs(b - u[k]) <= 0.5 + 1e-6), (d["whole"][k], True))                # (theirs as the ground above it says it)
    # the same share said twice on the chart must be the same number
    said = re.search(r"\((\d+)%\)", d["best"])
    part = {"fours": "four", "sixes": "six", "running": "run"}[d["best"].split(":")[0]]
    look.eq("the share in the line and on the ground", int(said[1]), d["whole"][part])
    for k, w in (("four", "in fours"), ("six", "in sixes"), ("run", "of their runs")):
        pass


@check("23A five ways to go", "players pages", "")
def c23(look, got):
    o = picked(look, got)
    if not o or not (got.get("batting") or {}).get("how_out"):
        return
    p, secs, _, mine = o
    d = got["batting"]["how_out"]
    gone = [i for i in mine if i.out]
    look.eq("how many", d["n"], len(gone))
    n = Counter(i.way for i in gone)
    look.eq("every way is there", sum(r["n"] for r in d["rows"]), len(gone))
    for r in d["rows"]:
        w = r["way"]
        look.eq(w, (r["n"], round(r["share"], 2)), (n[w], round(100 * n[w] / len(gone), 2)), 0.011)
        u = mean(usual(look.t, i.section, "23" + w, PLACE, lambda q, w=w: q.way == w, lambda q: q.out, 40)(i) for i in gone)
        if u is None:
            look.eq(f"{w} usual", r["usual"], None)
            continue
        look.eq(f"{w} usual", r["usual"], 100 * u)
        look.eq(f"{w} said", r["state"], state(n[w], len(gone), u))


@check("24B season by season", "players pages", "")
def c24(look, got):
    o = picked(look, got)
    if not o or not (got.get("batting") or {}).get("seasons"):
        return
    p, secs, _, mine = o
    d = got["batting"]["seasons"]
    if len(secs) > 1:       # (April-to-March years when several are ticked: only the sums)
        look.eq("innings, runs", (sum(r["innings"] for r in d["rows"]), sum(r["runs"] for r in d["rows"]), sum(r["outs"] for r in d["rows"])), (len(mine), sum(i.runs for i in mine), sum(i.out for i in mine)))
        look.eq("stars", sum(r["stars"] for r in d["rows"]), sum(i.runs >= STAR[i.kind] for i in mine))
        return
    look.eq("the seasons", [r["season"] for r in d["rows"]], sorted({i.season for i in mine}))
    better = known = 0
    for r in d["rows"]:
        g = [i for i in mine if i.season == r["season"]]
        look.eq(f"{r['season']}", (r["innings"], r["runs"], r["outs"], r["stars"], r["hundreds"], r["fifties"]),
                (len(g), sum(i.runs for i in g), sum(i.out for i in g), sum(i.runs >= STAR[i.kind] for i in g), sum(i.runs >= 100 for i in g), sum(50 <= i.runs < 100 for i in g)))
        a, u = ave(g), mean(usual(look.t, i.section, "24", SEASON, lambda q: q.runs, lambda q: q.out, 10)(i) for i in g)
        look.eq(f"{r['season']} average", r["average"], a)
        look.eq(f"{r['season']} usual", r["usual"], u)
        if a is not None and u is not None:
            known, better = known + 1, better + (a > u + 1e-9)
    if known > 1:
        look.eq("the sentence", d["tell"], f"Better than the usual batter in {better} of {known} seasons.")


@check("25 conversion", "players pages", "")
def c25(look, got):
    o = picked(look, got)
    if not o or not (got.get("batting") or {}).get("convert"):
        return
    p, secs, _, mine = o
    d = got["batting"]["convert"]
    for j, r in enumerate(d["rows"]):
        lo = lambda i, j=j: 0 if j == 0 else MARKS[i.kind][j - 1]      # noqa: E731
        could = [i for i in mine if i.runs >= lo(i)]
        did = [i for i in could if i.runs >= MARKS[i.kind][j]]
        look.eq(r["ask"], (r["could"], r["did"]), (len(could), len(did)))
        look.eq(r["ask"] + " share", r["share"], per(len(did), len(could), 100))
        u = mean(usual(look.t, i.section, f"25{j}", PLACE, lambda q, j=j: q.runs >= MARKS[q.kind][j], lambda q, lo=lo: q.runs >= lo(q), 40)(i) for i in could)
        look.eq(r["ask"] + " usual", r["usual"], None if u is None else 100 * u)
    f = d.get("finish")
    if f:
        g = defaultdict(lambda: [0, 0, 0.0])
        for s in secs:
            every = innings(look.t)[0][s]
            start = [i for i in every if i.runs >= FINISH[i.kind][0]]
            top = [i for i in start if i.pos <= 7]
            u = sum(i.runs >= FINISH[i.kind][1] for i in top) / len(top) if top else 0.0
            for i in start:
                g[i.p][0] += 1
                g[i.p][1] += i.runs >= FINISH[i.kind][1]
                g[i.p][2] += u
        counts = sorted((v[0] for v in g.values()), reverse=True)
        least = max(5, min(25, counts[11] if len(counts) > 11 else counts[-1] if counts else 5))
        look.eq("how many starts put them on the list", f["least"], least)
        gap = {q: round(v[1] / v[0] - v[2] / v[0], 7) for q, v in g.items() if v[0] >= least}
        on = sorted(gap, key=lambda q: (-gap[q], -g[q][0], q))
        look.eq("how many are on the list", f["of"], len(on))
        for r in f["rows"]:
            v = g[r["player"]]
            look.eq(f"finish {r['player']}", (r["chances"], r["done"], r["place"]), (v[0], v[1], 1 + sum(x > gap[r["player"]] for x in gap.values())))
            look.eq(f"finish {r['player']} share", r["share"], 100 * v[1] / v[0])
        look.eq("who's marked as them", [r["player"] for r in f["rows"] if r["me"]], [p] if p in on else [])


@check("26D head to head, four times", "players pages", "")
def c26(look, got):
    o = picked(look, got)
    if not o or not (got.get("batting") or {}).get("splits"):
        return
    p, secs, _, mine = o
    d = got["batting"]["splits"]
    look.eq("overall", d["overall"], ave(mine))
    for s in d["rows"]:
        if s["by"] == "first":
            g = {"Batting first": [i for i in mine if i.m.inns[0].team == i.team], "Chasing": [i for i in mine if i.m.inns[0].team != i.team]}
        elif s["by"] == "outcome":
            say = {"W": "Won", "L": "Lost", "D": "Drawn", "T": "Tied", "N": "No result"}
            g = defaultdict(list)
            for i in mine:
                g[say[i.m.side(i.team)]].append(i)
            g = {k.lower(): v for k, v in g.items()}
        elif s["by"] == "venue":
            g = defaultdict(list)
            for i in mine:
                g[i.m.where(i.team)].append(i)
        else:
            look.eq("every innings is against somebody stronger or weaker", sum(r["n"] for r in s["rows"]) <= len(mine), True)
            continue
        for r in s["rows"]:
            v = g.get(r["label"]) or g.get(r["label"].lower())
            if v is None:
                alias = {"in wins": "won", "in defeats": "lost", "wins": "won", "defeats": "lost", "draws": "drawn", "ties": "tied", "home": "home", "away": "away", "neutral": "neutral", "at home": "home"}
                v = g.get(alias.get(r["label"].lower(), ""), [])
            look.eq(f"{s['by']} {r['label']}", (r["n"], r["runs"]), (len(v), sum(i.runs for i in v)))
            look.eq(f"{s['by']} {r['label']} average", r["value"], ave(v))


@check("27B where they batted", "players pages", "")
def c27(look, got):
    o = picked(look, got)
    if not o or not (got.get("batting") or {}).get("positions"):
        return
    p, secs, _, mine = o
    d = got["batting"]["positions"]
    for r in d["table"]:
        g = [i for i in mine if i.pos == r["position"]]
        look.eq(f"no. {r['position']}", (r["innings"], r["runs"], r["not_outs"], r["fifties"], r["hundreds"]),
                (len(g), sum(i.runs for i in g), sum(not i.out for i in g), sum(50 <= i.runs < 100 for i in g), sum(i.runs >= 100 for i in g)))
        look.eq(f"no. {r['position']} highest", r["high"], high(g))
        look.eq(f"no. {r['position']} average", r["average"], ave(g))
        look.eq(f"no. {r['position']} strike rate", r["strike_rate"], per(sum(i.runs for i in g), sum(i.balls for i in g), 100))
        if len(secs) == 1:
            all_ = [i for i in innings(look.t)[0][secs[0]] if i.pos == r["position"]]
            look.eq(f"no. {r['position']} everybody", r["all_average"], ave(all_))
    if len(secs) == 1:
        for y in d["years"]:
            g = [i for i in mine if i.season == y["season"]]
            c = Counter(i.pos for i in g)
            look.eq(f"{y['season']} usual place", y["usual"], min(k for k, v in c.items() if v == max(c.values())))
            look.eq(f"{y['season']} places", sorted(x["position"] for x in y["dots"]), sorted(c))
            for x in y["dots"]:
                h = [i for i in g if i.pos == x["position"]]
                look.eq(f"{y['season']} no. {x['position']}", (x["innings"], x["runs"], x["outs"]), (len(h), sum(i.runs for i in h), sum(i.out for i in h)))
                look.eq(f"{y['season']} no. {x['position']} average", x["average"], ave(h))
                look.eq(f"{y['season']} no. {x['position']} usual", x["usual"], mean(usual(look.t, i.section, "24", SEASON, lambda q: q.runs, lambda q: q.out, 10)(i) for i in h))


@check("28E four scoreboards", "players pages", "")
def c28(look, got):
    o = picked(look, got)
    if not o or not (got.get("batting") or {}).get("came_in"):
        return
    p, secs, _, mine = o
    t, d = look.t, got["batting"]["came_in"]
    for i in mine:
        quarter(t, i)
    for j, b in enumerate(d["boards"]):
        g = [i for i in mine if i.q == j]
        if b is None:
            look.eq(f"board {j}", 0, len(g))
            continue
        look.eq(b["name"], (b["n"], b["runs"], b["outs"], b["stars"]), (len(g), sum(i.runs for i in g), sum(i.out for i in g), sum(i.runs >= STAR[i.kind] for i in g)))
        look.eq(b["name"] + " average", b["average"], ave(g))
        for s in secs:
            for i in innings(t)[0][s]:
                quarter(t, i)
        u = mean(usual(t, i.section, "28", WALKED, lambda r: r.runs, lambda r: r.out, 15)(i) for i in g)
        look.eq(b["name"] + " usual", b["usual"], u)
        best = max(g, key=lambda i: (i.runs, not i.out))
        look.eq(b["name"] + " best", b["best"]["score"], f"{best.runs}{'' if best.out else '*'}")
        c = Counter(i.down for i in g)
        dn = min(k for k, v in c.items() if v == max(c.values()))
        med = sorted(i.score for i in g if i.down == dn)
        mid = (med[(len(med) - 1) // 2] + med[len(med) // 2]) / 2
        a, w = b["at"].split("/")
        look.eq(b["name"] + " when", (abs(int(a) - mid) <= 0.5, int(w)), (True, dn))
        for x in b["means"]:
            z = cuts(t, x["section"]).get(dn)
            if z:
                up = [math.ceil(q) for q in z]
                want = [f"under {up[0]}/{dn}", None, None, f"{up[2]}/{dn} or more"][j]
                if want:
                    look.eq(f"{b['name']} means in {x['section']}", x["words"], want)
    op = [i for i in mine if i.pos <= 2]
    look.eq("opening", (d["opening"] or {}).get("n", 0), len(op))
    if op:
        look.eq("opening", (d["opening"]["runs"], d["opening"]["outs"]), (sum(i.runs for i in op), sum(i.out for i in op)))
        look.eq("opening usual", d["opening"]["usual"], mean(usual(t, i.section, "28o", PLACE, lambda r: r.runs, lambda r: r.out, 15)(i) for i in op))
    look.eq("not known", d["unknown"], sum(i.q == -1 and i.pos > 2 for i in mine))
    look.eq("every innings is somewhere", sum(b["n"] for b in d["boards"] if b) + (d["opening"] or {}).get("n", 0) + d["unknown"], len(mine))


def edges(own: float, low, averages: list, said: list | None = None) -> list:
    """What the four shelves say: a quarter better, their usual, and the lower of 13% worse and the usual batter there; an edge that an average just under it rounds to is said a tenth higher."""
    if said is not None:          # (11.85 worked out in another order may be a hair under or over: both are right)
        ways = [edges(own + a, None if low is None else low + b, averages) for a in (0, 1e-12, -1e-12) for b in (0, 1e-12, -1e-12)]
        return said if said in ways else ways[0]
    out, dec = [], 2 if own < 2 else 1          # (a tail-ender's edges are hundredths apart)
    for e in (own * 1.25, own, own * 0.87 if low is None else min(own * 0.87, low)):
        v = round(e, dec)
        under, over = [a for a in averages if a < e - 1e-9 and round(a, dec) >= v], [a for a in averages if a >= e - 1e-9 and round(a, dec) <= v]
        out.append(f"{v + 10 ** -dec if under and not over else v:,.{dec}f}")
    return [f"{out[0]} and more", f"{out[1]} to {out[0]}", f"{out[2]} to {out[1]}", f"under {out[2]}"]


@check("29A favourites and nightmares", "players pages", "")
def c29(look, got):
    o = picked(look, got)
    if not o or not (got.get("batting") or {}).get("against"):
        return
    p, secs, _, mine = o
    d = got["batting"]["against"]
    own = {s: ave([i for i in mine if i.section == s]) for s in secs}
    whole = sum(i.runs for i in mine) / max(sum(i.out for i in mine), 1)
    others = {s: mean(usual(look.t, s, "24", SEASON, lambda q: q.runs, lambda q: q.out, 10)(i) for i in mine if i.section == s) for s in {i.section for i in mine}}
    look.eq("their own", d["own"], said_ave(mine))
    look.eq("the sides", sorted(r["team"] for r in d["rows"]), sorted({i.opp for i in mine}))
    for r in d["rows"]:
        g = [i for i in mine if i.opp == r["team"]]
        outs = [i for i in g if i.out]
        look.eq(r["team"], (r["innings"], r["runs"], r["outs"], r["hundreds"], r["fifties"], r["high"]),
                (len(g), sum(i.runs for i in g), len(outs), sum(i.runs >= 100 for i in g), sum(50 <= i.runs < 100 for i in g), max(i.runs for i in g)))
        a, u = ave(g), mean((own[i.section] if own[i.section] is not None else whole) for i in (outs or g))
        look.eq(r["team"] + " average", r["average"], a)
        u = whole if a and not u else u
        look.eq(r["team"] + " their usual", r["own"], u)
        q = None if a is None else a / u if u else 1
        look.eq(r["team"] + " ratio", r["ratio"], q)
        lev = mean(others[i.section] for i in g)
        look.eq(r["team"] + " the usual batter", r["level"], lev)
        fair = q is not None and q < 0.87 - 1e-9 and lev is not None and a >= lev - 1e-9          # (still as good as the usual batter: no nightmare)
        if len(secs) == 1 and r is d["rows"][-1] and ave(mine) is not None:
            look.eq("the shelves' edges", [s["says"] for s in d["shelves"]], edges(ave(mine), others.get(secs[0]), [ave([i for i in mine if i.opp == q["team"]]) for q in d["rows"] if q["average"] is not None], [s["says"] for s in d["shelves"]]))
        look.eq(r["team"] + " shelf", r["shelf"], None if q is None else 2 if fair else 0 if q >= 1.25 - 1e-9 else 1 if q > 1 + (-1e-9 if BEFORE else 1e-9) else 2 if q >= 0.87 - 1e-9 else 3)


@check("a batter's older charts", "players pages", "")
def older(look, got):
    o = picked(look, got)
    if not o or not got.get("batting"):
        return
    p, secs, _, mine = o
    b = got["batting"]
    if b.get("nemesis"):
        n = Counter()
        for i in mine:
            if i.out and i.way in ("caught", "bowled", "lbw", "stumped", "hit wicket"):
                n[i.m.id, i.x.no, i.pos] += 1
        look.eq("nemesis in order", [r["value"] for r in b["nemesis"]["rows"]], sorted((r["value"] for r in b["nemesis"]["rows"]), reverse=True))
        beaten_by(look.t)
        by = Counter(i.by for i in mine if i.out and i.way in ("caught", "bowled", "lbw", "stumped", "hit wicket"))
        # (reprinted "rtrd ht" while the bowlers' figures count them out: somebody got them, the card doesn't say who: the site works it out from the figures)
        if not by[""] and not any(i.out and i.way == "out, how not printed" for i in mine):                       # (every wicket of theirs has one bowler it can be)
            for r in b["nemesis"]["rows"]:
                look.eq(f"out to {r['label']}", r["value"], by[r["label"]])
            look.eq("the ones who got them most", [r["value"] for r in b["nemesis"]["rows"]], sorted(by.values(), reverse=True)[:len(b["nemesis"]["rows"])])
        look.eq("no more than they were out to bowlers", sum(r["value"] for r in b["nemesis"]["rows"]) <= sum(n.values()), True)
    if len(secs) > 1:
        return
    every = innings(look.t)[0][secs[0]]
    if b.get("danger"):
        d = b["danger"]
        gone = [i for i in mine if i.out]
        al = [i for i in every if i.out]
        look.eq("danger dismissals", d["dismissals"], len(gone))
        for r in d["rows"]:
            a, _, z = r["label"].replace("+", "–99999").partition("–")
            inside = lambda i, a=int(a), z=int(z or a): a <= i.runs <= z      # noqa: E731
            look.eq(f"danger {r['label']}", r["me"], per(sum(map(inside, gone)), len(gone), 100))
            look.eq(f"danger {r['label']} everybody", r["all"], per(sum(map(inside, al)), len(al), 100))
    if b.get("funnel"):
        for r in b["funnel"]["rows"]:
            look.eq(f"funnel {r['mark']}", r["pct"], per(sum(i.runs >= r["mark"] for i in mine), len(mine), 100))
            look.eq(f"funnel {r['mark']} everybody", r["all_pct"], per(sum(i.runs >= r["mark"] for i in every), len(every), 100))
    c = b.get("consistency")
    if c:
        look.eq("past the bar", c["past_bar_pct"], per(sum(i.runs >= c["bar"] for i in mine), len(mine), 100))
        look.eq("single figures", c["single_figures_pct"], per(sum(i.runs < 10 and i.out for i in mine), len(mine), 100))
        look.eq("golden ducks", c["golden_ducks"], sum(i.runs == 0 and i.out and i.balls == 1 for i in mine))
    if b.get("compare"):
        look.eq("the pool", b["compare"]["pool"], sum(v >= 3 for v in Counter(i.p for i in every).values()))


# ------------------------------------------------------------------ bowling
def spells(t):
    if hasattr(t, "_spells"):
        return t._spells
    by, who = defaultdict(list), defaultdict(list)
    for m in t.matches:
        if m.no_ball():
            continue
        for x in m.inns:
            for w in x.bowl:
                if w.balls:
                    w_ = (w, m, x)
                    by[m.section].append(w_)
                    who[w.player].append(w_)
    t._spells = by, who
    return t._spells


@check("a bowler's figures", "players pages", "")
def bowl_figures(look, got):
    o = picked(look, got)
    if not o or not got.get("bowling"):
        return
    p, secs, _, _ = o
    mine = [w for w in spells(look.t)[1].get(p, []) if w[1].section in secs]
    b, k = got["bowling"], got["bowling"]["kpis"]
    runs, wk, balls = sum(w.runs for w, _, _ in mine), sum(w.wkts for w, _, _ in mine), sum(w.balls for w, _, _ in mine)
    look.eq("spells", (k["innings"], k["wickets"], k["runs"], k["balls"]), (len(mine), wk, runs, balls))
    look.eq("average", k["average"], per(runs, wk))
    look.eq("economy", k["economy"], per(runs, balls, 6))
    look.eq("strike rate", k["strike_rate"], per(balls, wk))
    best = max(mine, key=lambda w: (w[0].wkts, -w[0].runs))[0]
    look.eq("best", k["best"], f"{best.wkts}/{best.runs}")
    if len(secs) == 1:
        for r in b["season_table"]["rows"]:
            g = [w for w, m, _ in mine if m.season == r["season"]]
            look.eq(f"{r['season']} wickets", (r["Inns"], r["Wkts"], r["Runs"].replace(",", "")), (str(len(g)), str(sum(w.wkts for w in g)), str(sum(w.runs for w in g))))
            look.text(f"{r['season']} average", r["Avg"], per(sum(w.runs for w in g), sum(w.wkts for w in g)), 2)
            look.text(f"{r['season']} economy", r["Econ"], per(sum(w.runs for w in g), sum(w.balls for w in g), 6), 2)


@check("every competition's table on a player's page", "players", "")
def tables(look, got):
    if look.path != "/api/player" or not got.get("player"):
        return
    p = got["player"]
    mine, balls = innings(look.t)[1].get(p, []), spells(look.t)[1].get(p, [])
    if got.get("bat_table"):
        for r in got["bat_table"]["rows"]:
            g = [i for i in mine if i.section == r["section"]]
            if r["Inns"] == "0":
                look.eq(r["section"] + " never batted", 0, len(g))
                continue
            look.eq(r["section"], (r["Inns"], r["Runs"].replace(",", ""), r["HS"], r["NO"], r["50"], r["100"], r["0"]),
                    (str(len(g)), str(sum(i.runs for i in g)), high(g), str(sum(not i.out for i in g)), str(sum(50 <= i.runs < 100 for i in g)), str(sum(i.runs >= 100 for i in g)), str(sum(i.runs == 0 and i.out for i in g))))
            look.text(r["section"] + " average", r["Avg"], ave(g), 2)
        look.eq("every competition they batted in", sorted(r["section"] for r in got["bat_table"]["rows"] if r["Inns"] != "0"), sorted({i.section for i in mine}))
    if got.get("bowl_table"):
        for r in got["bowl_table"]["rows"]:
            g = [w for w, m, _ in balls if m.section == r["section"]]
            if not g:
                continue
            b = max(g, key=lambda w: (w.wkts, -w.runs))
            look.eq(r["section"] + " with the ball", (r["Inns"], r["Wkts"], r["Runs"].replace(",", ""), r["BBI"]), (str(len(g)), str(sum(w.wkts for w in g)), str(sum(w.runs for w in g)), f"{b.wkts}/{b.runs}"))
            look.text(r["section"] + " economy", r["Econ"], per(sum(w.runs for w in g), sum(w.balls for w in g), 6), 2)
    c = got.get("card")
    if c:
        look.eq("the card", (c["runs"], c["wickets"], c["sections"]), (sum(i.runs for i in mine), sum(w.wkts for w, _, _ in balls), len({m.section for m in look.t.matches if any(p in s for s in _played(m).values())})))


def _played(m):
    from charts_story import sides
    return sides(m)


def bare(name: str) -> str:
    """A name as the card prints it, without the side or the number the site puts after two of the same name."""
    return re.sub(r" \([^)]*\)$", "", name)


def got_out_by(x) -> dict:
    """{place in the order: the bowler the card gives the wicket to} for an innings: "b Khan" is the bowler whose surname it is, whole ("Hasan" is A Hasan before H Al Hasan); where two bowl with it, the one
    way to share the wickets out that gives everybody as many as the card says, if there is only one."""
    want, may = Counter(), {}
    for w in x.bowl:
        want[w.player] += w.wkts
    for b in x.bat:
        q = re.search(r"(?:^|\s)b (.+)$", b.how) if b.out else None
        if not q:
            continue
        last = q[1].strip().lower()
        names = [(w.player, bare(w.player).lower().split(" ")) for w in x.bowl]
        whole = [p for p, n in names if " ".join(n) == last or " ".join(n[1:]) == last]
        may[b.pos] = sorted(set(whole or [p for p, n in names if " ".join(n).endswith(" " + last)]))
    sure = {k: v[0] for k, v in may.items() if len(v) == 1}
    open_ = [k for k, v in may.items() if len(v) > 1]
    if open_:
        left = want - Counter(sure.values())
        ways = []

        def go(i, box, left):
            if len(ways) > 200:
                return
            if i == len(open_):
                ways.append(dict(box))
                return
            for p in may[open_[i]]:
                if left[p] > 0:
                    left[p] -= 1
                    box[open_[i]] = p
                    go(i + 1, box, left)
                    left[p] += 1
        go(0, {}, Counter(left))
        for k in open_:
            who = {w[k] for w in ways}
            if len(who) == 1:
                sure[k] = who.pop()
    return sure


def beaten_by(t):
    """`innings` with, on each, the bowler who got them out (`by`; "" for none, a run out, or a card that doesn't say which of two)."""
    if not hasattr(t, "_by_done"):
        t._by_done = True
        seen: dict = {}
        for v in innings(t)[0].values():
            for i in v:
                k = (i.m.id, i.x.no)
                if k not in seen:
                    seen[k] = got_out_by(i.x)
                i.by = seen[k].get(i.pos, "") if i.out else ""
    return innings(t)

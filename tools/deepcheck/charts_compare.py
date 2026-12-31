"""Compare counted again (see charts.py): the fight card (31A), the start, the peak and now (32F), whose is it? (32H) and "plays like"."""

from __future__ import annotations

import math
import statistics
from collections import defaultdict

from charts import check
from charts_players import innings, spells

SEEN = {"t20": 20, "one": 30}
BIG_HAUL = {"t20": 4, "one": 5, "multi": 5}
WICKET = {"t20": 8, "one": 14}


def div(a, b):
    return a / b if b else None


class Bat:
    """What a batter (or everybody) did, added up."""

    def __init__(self):
        self.n = self.runs = self.balls = self.outs = self.fours = self.sixes = self.fifty = self.ducks = self.seen = 0

    def add(self, i):
        self.n += 1
        self.runs += i.runs
        self.balls += i.balls
        self.outs += i.out
        self.fours += i.fours
        self.sixes += i.sixes
        self.fifty += i.runs >= 50
        self.ducks += i.runs == 0 and i.out
        m = i.m
        self.seen += bool(i.kind in SEEN and not i.out and i.runs >= SEEN[i.kind] and m.how == "win" and m.winner == i.team and i.x.last and i.x.no >= 2)

    @property
    def bdry(self):
        return 4 * self.fours + 6 * self.sixes

    @property
    def hits(self):
        return self.fours + self.sixes


class Bowl:
    def __init__(self):
        self.n = self.runs = self.balls = self.wkts = self.four = self.dots = self.dot_balls = self.maidens = self.maiden_balls = 0

    def add(self, s):
        self.n += 1
        self.runs += s.runs
        self.balls += s.balls
        self.wkts += s.wkts
        self.four += s.wkts >= 4
        if s.kind == "D":
            self.dots += s.second or 0
            self.dot_balls += s.balls
        elif s.kind == "M":
            self.maidens += s.second or 0
            self.maiden_balls += s.balls


# (the figure, what it is out of, decimals, whether less is better)
RATES = {"Batting": {"average": (lambda c: (c.runs, c.outs), 1, 1), "strike_rate": (lambda c: (c.runs, c.balls), 100, 1), "boundary_pct": (lambda c: (c.bdry, c.runs), 100, 1),
                     "bdry_balls_pct": (lambda c: (c.hits, c.balls), 100, 1), "balls_per_out": (lambda c: (c.balls, c.outs), 1, 1),
                     "rotation": (lambda c: (max(c.runs - c.bdry, 0), max(c.balls - c.hits, 0)), 100, 1)},
         "Bowling": {"economy": (lambda c: (c.runs, c.balls), 6, 2), "strike_rate": (lambda c: (c.balls, c.wkts), 1, 1), "average": (lambda c: (c.runs, c.wkts), 1, 1),
                     "dot_pct": (lambda c: (c.dots, c.dot_balls), 100, 1)}}
COUNTS = {"Batting": {"runs": lambda c: c.runs, "fifty_plus": lambda c: c.fifty, "sixes": lambda c: c.sixes, "ducks": lambda c: c.ducks, "chases_finished": lambda c: c.seen},
          "Bowling": {"wickets": lambda c: c.wkts, "hauls": lambda c: c.four, "maidens": lambda c: c.maidens}}
LESS = {"economy", "strike_rate:Bowling", "average:Bowling", "ducks"}


def book(t, section: str, disc: str) -> dict:
    """{player: what they did, "": everybody together} in a whole competition."""
    if not hasattr(t, "_book"):
        t._book = {}
    if (section, disc) not in t._book:
        out = defaultdict(Bat if disc == "Batting" else Bowl)
        for p, i in ([(i.p, i) for i in innings(t)[0][section]] if disc == "Batting" else [(w.player, w) for w, _, _ in spells(t)[0][section]]):
            out[p].add(i)
            out[""].add(i)
        t._book[section, disc] = out
    return t._book[section, disc]


def fair(t, secs, disc, k, p):
    """A rate against the usual in each competition, added up by what it's out of; more is always better."""
    get, _, _ = RATES[disc][k]
    num = den = 0.0
    for s in secs:
        b = book(t, s, disc)
        if p not in b:
            continue
        a, n = get(b[p])
        A, N = get(b[""])
        if disc == "Bowling" and k in ("strike_rate", "average"):       # (a bowler's by the wickets: for as many balls, for as many runs)
            a, n, A, N = n, a, N, A
        if not n or not N or not A:
            continue
        mine, usual = a / n, A / N
        if k == "economy":
            if not mine:
                continue
            ratio = usual / mine
        else:
            ratio = mine / usual
        num, den = num + ratio * n, den + n
    return (num / den - 1) * 100 if den else None


def number(text):
    if str(text).endswith("×"):                          # ("6.4×": so many times the usual)
        return float(text[:-1].replace(",", "")) * 100 - 100
    return None if text in ("–", "") else float(text.strip("%").replace(",", "").replace("−", "-").replace(" in all", ""))


@check("31A the fight card", "pages", "")
def fight(look, got):
    if look.path != "/api/compare" or not got.get("fight"):
        return
    f, disc, secs, names = got["fight"], got["disc"], got["ticked"], got["players"]
    one = len(secs) == 1
    score = [0] * len(names)
    for r in f["rows"]:
        k = r["id"]
        vals = []
        for p in names:
            if k in COUNTS[disc]:
                vals.append(sum(COUNTS[disc][k](book(look.t, s, disc)[p]) for s in secs))
            elif k in RATES[disc] and one:
                get, by, _ = RATES[disc][k]
                a, n = get(book(look.t, secs[0], disc)[p])
                vals.append(div(a * by, n))
            elif k in RATES[disc]:
                vals.append(fair(look.t, secs, disc, k, p))
            else:
                vals.append(None)
        if k in COUNTS[disc]:
            for p, v, txt in zip(names, vals, r["values"]):
                look.eq(f"{p} {k}", number(txt), v)
        elif k in RATES[disc]:
            dec = RATES[disc][k][2]
            for p, v, txt in zip(names, vals, r["values"]):
                if one:
                    look.text(f"{p} {k}", txt, v, dec)
                else:
                    look.fair(f"{p} {k}", txt, v)
                    a = n = 0
                    for s in secs:
                        x, y = RATES[disc][k][0](book(look.t, s, disc)[p])
                        a, n = a + x, n + y
                    look.text(f"{p} {k} plain", r["small"][names.index(p)], div(a * RATES[disc][k][1], n), dec)
            if one:
                a, n = RATES[disc][k][0](book(look.t, secs[0], disc)[""])
                look.eq(f"usual {k}", number(r["usual"].replace("usual ", "")), a / n * RATES[disc][k][1], by=0.5 * 10 ** -max(dec, 1) + 1e-6)
        # who takes the round, by the numbers as they're printed
        shown = [number(x) for x in r["values"]]
        have = [v for v in shown if v is not None]
        if len(have) > 1:
            low = one and (k in LESS or f"{k}:{disc}" in LESS) or k == "ducks"
            best = (min if low else max)(have)
            w = [v == best for v in shown]
            look.eq(f"{k} who takes it", r["won"], [False] * len(w) if all(x for x, v in zip(w, shown) if v is not None) else w)          # (level, all who have one: nobody's)
        if sum(r["won"]) == 1:
            score[r["won"].index(True)] += 1
    look.eq("the score", f["score"], score)
    look.eq("innings", f["innings"], [sum(book(look.t, s, disc)[p].n for s in secs) for p in names])


STRETCH = (50, 40, 30, 25, 20, 15, 10, 5)
MARKS = {"Batting": (10000, 7500, 5000, 2500, 1000, 500, 250), "Bowling": (500, 400, 300, 200, 100, 50, 25)}


def own(t, secs, disc, p):
    """[(made, cost, what's due, match, kind, not out)] of a player's innings here, the oldest first."""
    out = []
    if disc == "Batting":
        for i in innings(t)[1][p]:
            if i.section in secs:
                b = book(t, i.section, disc)[""]
                out.append((i.runs, int(i.out), int(i.out) * b.runs / b.outs, i.m, i.kind, not i.out, i.x.no, i.balls))
    else:
        for w, m, x in spells(t)[1][p]:
            if m.section in secs:
                b = book(t, m.section, disc)[""]
                out.append((w.wkts, w.runs, w.wkts * b.runs / b.wkts, m, m.kind, False, x.no, w.balls))
    return sorted(out, key=lambda x: (x[3].date, x[3].id, x[6]))


def avg(rows, disc, several):
    made, cost, due = (sum(r[k] for r in rows) for k in (0, 1, 2))
    if disc == "Batting":
        return None if not cost else made / due * 100 if several else made / cost
    if several:
        return due / cost * 100 if cost and made else None
    return cost / made if made else None


@check("32F the start, the peak and now", "pages", "")
def rounds(look, got):
    if look.path != "/api/compare" or not got.get("rounds"):
        return
    d, disc, secs = got["rounds"], got["disc"], got["ticked"]
    several = len(secs) > 1
    each = {p: own(look.t, secs, disc, p) for p in d["players"]}
    least = min(map(len, each.values()))
    n = next(x for x in STRETCH if least >= 2 * x)
    look.eq("how many innings", d["n"], n)
    up = disc == "Batting" or several
    look.eq("more is better", d["up"], up)
    score = [0] * len(each)
    for r, name in zip(d["rows"], ("start", "peak", "now")):
        shown = []
        for k, (p, v) in enumerate(each.items()):
            if name == "peak":
                best = None
                for a in range(len(v) - n + 1):
                    x = avg(v[a:a + n], disc, several)
                    if x is not None and (best is None or (x > best[0] + 1e-9 if up else x < best[0] - 1e-9)):
                        best = (x, a)
                val, part = (best[0], v[best[1]:best[1] + n]) if best else (None, [])
            else:
                part = v[:n] if name == "start" else v[-n:]
                val = avg(part, disc, several)
            look.eq(f"{name} {p}", r["values"][k], val, by=0.0051)
            look.text(f"{name} {p} shown", r["shown"][k], val, 0 if several else 1, "%" if several else "")
            y0, y1 = (part[0][3].date.year, part[-1][3].date.year) if part else (0, 0)
            look.eq(f"{name} {p} when", r["when"][k], "") if val is None else look.eq(f"{name} {p} when", r["when"][k], f"since {y0}" if name == "now" else str(y0) if y0 == y1 else f"{y0} to {y1}")
            shown.append(number(r["shown"][k]))
        best = (max if up else min)([v for v in shown if v is not None], default=None)
        w = [(None not in shown or disc != "Batting" and sum(v is not None for v in shown) > 1) and v == best for v in shown]              # (a bowler without a wicket in it is behind; a batter never out in it can't be placed)
        w = [False] * len(w) if all(w) else w
        look.eq(f"{name} won", r["won"], w)
        if sum(w) == 1:
            score[w.index(True)] += 1
    look.eq("the score", d["score"], score)


@check("32H whose is it", "pages", "")
def things(look, got):
    if look.path != "/api/compare" or not got.get("things"):
        return
    d, disc, secs = got["things"], got["disc"], got["ticked"]
    several = len(secs) > 1
    each = {p: own(look.t, secs, disc, p) for p in d["players"]}
    kinds = {r[4] for v in each.values() for r in v}
    seasons = {}
    for p, v in each.items():
        s = defaultdict(int)
        for r in v:
            s[r[3].season] += r[0]
        seasons[p] = s
    both = set.intersection(*(set(s) for s in seasons.values()))
    least = min(map(len, each.values()))
    n = next((x for x in STRETCH if least >= 2 * x), 0)
    mark = next((x for x in MARKS[disc] if all(sum(r[0] for r in v) >= x for v in each.values())), None)

    def to_mark(v):
        s = 0
        for k, r in enumerate(v, start=1):
            s += r[0]
            if s >= mark:
                return k
    big = 1000 if "multi" in kinds else 500
    bigw = 50 if "multi" in kinds else 25
    fn = {"Runs": lambda p, v: sum(r[0] for r in v), "Wickets": lambda p, v: sum(r[0] for r in v), "Average": lambda p, v: avg(v, disc, several), "Average, against the usual": lambda p, v: avg(v, disc, several),
          "Hundreds": lambda p, v: sum(r[0] >= 100 for r in v), "Doubles": lambda p, v: sum(r[0] >= 200 for r in v), "Highest score": lambda p, v: max(r[0] for r in v), "Fifties": lambda p, v: sum(50 <= r[0] < 100 for r in v),
          "Strike rate": lambda p, v: div(sum(r[0] for r in v) * 100, sum(r[7] for r in v)), "Economy": lambda p, v: div(sum(r[1] for r in v) * 6, sum(r[7] for r in v)),
          "Balls a wicket": lambda p, v: div(sum(r[7] for r in v), sum(r[0] for r in v)), "Four-fors": lambda p, v: sum(r[0] >= BIG_HAUL[r[4]] for r in v), "Five-fors": lambda p, v: sum(r[0] >= BIG_HAUL[r[4]] for r in v),
          "Big hauls": lambda p, v: sum(r[0] >= BIG_HAUL[r[4]] for r in v), "Best season": lambda p, v: max(seasons[p].values()),
          "Seasons with more runs": lambda p, v: sum(all(seasons[p][s] > seasons[q][s] for q in each if q != p) for s in both),
          "Seasons with more wickets": lambda p, v: sum(all(seasons[p][s] > seasons[q][s] for q in each if q != p) for s in both),
          f"Average, last {n}": lambda p, v: avg(v[-n:], disc, several), f"{big:,} in a season": lambda p, v: sum(x >= big for x in seasons[p].values()), f"{bigw} in a season": lambda p, v: sum(x >= bigw for x in seasons[p].values()),
          "Ducks, fewer": lambda p, v: sum(r[0] == 0 and not r[5] for r in v), f"Innings to {mark or 0:,}": lambda p, v: to_mark(v)}

    def ten(p, v):
        g = defaultdict(int)
        for r in v:
            g[r[3].id] += r[0]
        return sum(x >= 10 for x in g.values())
    fn["Ten in a match"] = ten
    count = [0] * len(each)
    for c in d["cards"]:
        if c["name"] not in fn:
            look.eq("a thing I don't know", c["name"], "?")
            continue
        vals = [fn[c["name"]](p, v) for p, v in each.items()]
        shown = [number(x) for x in c["values"]]
        if several and c["name"].startswith("Average"):          # (said against the usual: "+46%", "6.3×")
            vals = [None if b is None else b - 100 for b in vals]
        if c["name"] == "Average, against the usual":          # (the fight card's own sum, 31 December: 146% stood under its +48%)
            for p, x in zip(each, c["values"]):
                look.fair(f"{p} {c['name']}", x, fair(look.t, secs, disc, "average", p))
        for p, a, b, x in zip(each, shown, vals, c["values"]) if c["name"] != "Average, against the usual" else ():
            look.eq(f"{p} {c['name']}", a, b, by=5.01 if str(x).endswith("×") else 0 if isinstance(b, int) else 0.5001 if several else 0.00501 if c["name"] == "Economy" else 0.0501)
        less = c["name"] in ("Economy", "Balls a wicket", "Ducks, fewer") or c["name"].startswith("Innings to") or (disc == "Bowling" and not several and c["name"].startswith("Average"))
        best = (min if less else max)(shown)
        w = [v == best for v in shown]
        w = [False] * len(w) if all(w) else w
        look.eq(f"{c['name']} whose", c["own"], w)
        if sum(w) == 1:
            count[w.index(True)] += 1
    top = max(count)
    look.eq("who has the most", d["best"], f"{top} each" if count.count(top) > 1 else f"{list(each)[count.index(top)]}, {top} of the {len(d['cards'])} things")


@check("plays like", "pages", "")
def like(look, got):
    d = got.get("like") if look.path == "/api/compare" else None
    if not d:
        return
    if look.path == "/api/compare":
        disc, sec, p = got["disc"], d["section"], d["player"]
    n = defaultdict(int)
    for sec_ in ([i.section for i in innings(look.t)[1][p]] if disc == "Batting" else [m.section for _, m, _ in spells(look.t)[1][p]]):
        if sec_ in got["ticked"]:
            n[sec_] += 1
    look.eq("where they have played the most", n[sec], max(n.values()))
    pool = {}
    if disc == "Batting":
        at = defaultdict(list)
        for i in innings(look.t)[0][sec]:
            at[i.p].append(i.pos)
        for q, c in book(look.t, sec, disc).items():
            if q and c.outs >= 3 and c.balls and c.runs:
                pool[q] = (c.runs / c.outs, c.runs / c.balls * 100, c.bdry / c.runs * 100, statistics.median(at[q]))
    else:
        at = defaultdict(list)
        for m in look.t.pick(section=sec):
            for x in m.inns:
                for k, w in enumerate(x.bowl, start=1):
                    if w.balls:
                        at[w.player].append(k)
        for q, c in book(look.t, sec, disc).items():
            if q and c.wkts >= 3:
                pool[q] = (c.runs / c.wkts, c.runs / c.balls * 6, c.balls / c.wkts, statistics.median(at[q]))
    if p not in pool:
        look.eq("not enough to say", d["rows"], [])
        return
    sd = [statistics.pstdev([v[k] for v in pool.values()]) for k in range(4)]
    alike = {q: 100 * math.exp(-sum(((v[k] - pool[p][k]) / sd[k]) ** 2 if sd[k] else 0 for k in range(4)) / 4 / 2) for q, v in pool.items() if q != p}
    best = sorted(alike.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    look.eq("who", [r["player"] for r in d["rows"]], [q for q, _ in best])
    for r, (q, v) in zip(d["rows"], best):
        look.text(f"{q} alike", r["alike"], v if v == 100 else min(v, 99), 0, "%")          # (100% is only for the very same figures)
    said = lambda v: (f"Avg {v[0]:.1f} · SR {v[1]:.1f} · Bdry runs % {v[2]:.1f} · Usual position {v[3]:.0f}" if disc == "Batting" else   # noqa: E731
                      f"Avg {v[0]:.1f} · Econ {v[1]:.2f} · SR {v[2]:.1f} · Usual bowling order {v[3]:.0f}")
    look.eq("their figures", d["own"], said(pool[p]))

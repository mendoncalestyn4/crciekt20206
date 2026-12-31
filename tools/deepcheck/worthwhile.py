"""Check 63: what a player is worth to a side (ccstats/worth.py), worked out again by separate code from the scorecards, in plain Python, the way its own opening words describe it. The XI lab,
the predicted result, the bowling plan and Knocking on the door all stand on it.

    python tools/deepcheck/worthwhile.py HOME [--sections=6]

For every competition: what to expect of everybody who has played that kind of cricket, what each is worth a match with the bat and with the ball, what a run a match is worth in the chance of
winning, how strong every eleven was on the day, and random elevens put together. Only two things are taken as the site has them, both checked elsewhere: the names that are surely two men
(scouting.countries) and the team ratings with the chances they give."""

from __future__ import annotations

import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]

BALLS = {"multi": 60, "one": 24, "t20": 9}                        # a match, that make somebody a regular bowler
SETTLE = {"multi": (25, 500, 50, 600), "one": (25, 500, 25, 600), "t20": (20, 400, 20, 500)}       # times out, balls faced, wickets, balls bowled
CARRY = {"multi": (.06, .59, .04, .80), "one": (.03, .21, .01, .46), "t20": (.12, .12, .23, .48)}
FULL, NEED = (15, 400, 25, 600), (8, 120, 12, 200)
START = {"multi": .91, "one": .93, "t20": .85}
MAIN = {"multi": (4, .24), "one": (5, .20), "t20": (5, .20)}
PARTS = ((1, 5), (6, 7), (8, 11))


def clip(v, lo, hi):
    return max(lo, min(hi, v))


def over(a, b):
    return a / b if b else None


class Player:
    __slots__ = ("r", "b", "o", "inns", "wr", "wb", "ww", "spells", "games", "at")

    def __init__(self):
        self.r = self.b = self.o = self.inns = self.wr = self.wb = self.ww = 0
        self.spells, self.games, self.at = set(), set(), []

    @property
    def place(self):
        return median(self.at[-15:]) if self.at else None


def filled(vals: list) -> list:
    """Places nobody has filled yet, like their neighbours (in a straight line between two that are known)."""
    known = [k for k, v in enumerate(vals) if v is not None]
    if not known:
        return vals
    out = []
    for k, v in enumerate(vals):
        lo, hi = max((i for i in known if i <= k), default=None), min((i for i in known if i >= k), default=None)
        out.append(v if v is not None else vals[hi] if lo is None else vals[lo] if hi is None else vals[lo] + (vals[hi] - vals[lo]) * (k - lo) / (hi - lo))
    return out


class Worth:
    def __init__(self, t, shared: set):
        from ccstats.batorball import COST
        self.t, self.shared, self.cost = t, shared, COST
        self.ms = defaultdict(list)            # (a match without a ball bowled is nobody's: its elevens are listed, and that's all)
        for m in t.matches:
            if not m.no_ball():
                self.ms[m.section].append(m)
        self.kind = {s: t.pick(section=s).__next__().kind for s in dict.fromkeys(m.section for m in t.matches)}
        self.all = {s: self.totals(s) for s in self.kind}
        self.us, self.gaps = {s: self.usual(s) for s in self.kind}, {}
        for s in self.kind:
            self.gaps[s] = self.gap(s)

    def totals(self, sec) -> dict:
        out = defaultdict(Player)
        for m in self.ms[sec]:
            for x in m.listed:
                for b in x.bat:
                    p = out[b.player]
                    p.games.add(m.id)
                    if b.pos is not None:
                        p.at.append(b.pos)
                    if b.batted:
                        p.r, p.b, p.o, p.inns = p.r + b.runs, p.b + b.balls, p.o + b.out, p.inns + 1
                for w in x.bowl:
                    if w.balls:
                        p = out[w.player]
                        p.wr, p.wb, p.ww = p.wr + w.runs, p.wb + w.balls, p.ww + w.wkts
                        p.spells.add(m.id)
        return dict(out)

    def regular(self, sec, p: Player) -> bool:
        return p.wb >= BALLS[self.kind[sec]] * max(len(p.games), 1)

    def usual(self, sec) -> dict:
        ms, kind = list(self.t.pick(section=sec)), self.kind[sec]
        sides, by = 2 * len(ms), [[0, 0, 0, 0] for _ in range(12)]
        for m in ms:
            for x in m.listed:
                for b in x.bat:
                    if b.batted and 1 <= b.pos <= 11:
                        q = by[b.pos]
                        q[0], q[1], q[2], q[3] = q[0] + b.runs, q[1] + b.balls, q[2] + b.out, q[3] + 1
        ps = self.all[sec]
        r, n, o = (sum(getattr(p, k) for p in ps.values()) for k in ("r", "b", "o"))
        plain = (r / max(o, 1), r / max(n, 1), o / max(n, 1))
        slot = list(zip(*[[plain[k] if v is None else v for v in filled([f(q) for q in by[1:]])] for k, f in enumerate((lambda q: over(q[0], q[2]), lambda q: over(q[0], q[1]), lambda q: over(q[2], q[1])))],
                        *[[0 if v is None else v for v in filled([q[k] / sides if q[3] else None for q in by[1:]])] for k in (1, 2)]))
        pl = [[0, 0, 0] for _ in range(12)]
        for p in ps.values():
            if p.at:
                q = pl[int(clip(round(p.place), 1, 11))]
                q[0], q[1], q[2] = q[0] + p.r, q[1] + p.b, q[2] + p.o
        for q, (avg, rate, *_) in zip(pl[1:], slot):          # (leaning on what's made at the place: 300 times out of it)
            if avg and avg > 0 and rate and rate > 0:
                q[0], q[1], q[2] = q[0] + 300 * avg, q[1] + 300 * avg / rate, q[2] + 300
        raw = [filled([f(q) for q in pl[1:]]) for f in (lambda q: over(q[0], q[2]), lambda q: over(q[0], q[1]), lambda q: over(q[2], q[1]))]
        place = [tuple(plain[k] if raw[k][i] is None else raw[k][i] for k in range(3)) for i in range(11)]

        def ball(g) -> list:
            runs, sent, wk = sum(p.wr for p in g), sum(p.wb for p in g), sum(p.ww for p in g)
            return [over(runs, wk), over(runs, sent), over(wk, sent), sent]
        reg, part = [p for p in ps.values() if self.regular(sec, p)], [p for p in ps.values() if p.spells and not self.regular(sec, p)]
        every, regs, parts = ball(ps.values()), ball(reg), ball(part)
        if not every[0]:
            pace = every[1] or 1.0
            every = [30.0, pace, pace / 30, every[3]]
        if regs[3] < 600 or not regs[0]:
            regs = every
        a, e = regs[0] * 1.25, regs[1] * 1.10
        if parts[3] >= 600 and parts[0] is not None:
            a, e = max(a, parts[0]), max(e, parts[1])
        band = []
        for lo, hi in PARTS:
            g = [p for p in reg if lo <= (int(clip(round(p.place), 1, 11)) if p.at else 8) <= hi]
            wk, sent = 150, 150 / regs[2]
            ba, br = (sum(p.wr for p in g) + wk * regs[0]) / (sum(p.ww for p in g) + wk), (sum(p.wr for p in g) + sent * regs[1]) / (sum(p.wb for p in g) + sent)
            at = lambda p: int(clip(round(p.place), 1, 11)) - 1 if p.at else 7      # noqa: E731
            outs, runs = sum(p.o for p in g), sum(p.r for p in g)
            want, quick = sum(p.o * raw[0][at(p)] for p in g if raw[0][at(p)] is not None), sum(p.b * raw[1][at(p)] for p in g if raw[1][at(p)] is not None)
            here = [k for k in range(lo - 1, hi)]
            avgs, rates = [raw[0][k] for k in here if raw[0][k] is not None], [raw[1][k] for k in here if raw[1][k] is not None]
            stays = [raw[0][k] / raw[1][k] for k in here if raw[0][k] is not None and raw[1][k]]
            mean = lambda v: sum(v) / len(v) if v else float("nan")      # noqa: E731
            top, fast = 100 * mean(avgs), 100 * (mean(stays) if stays else 0) * mean(rates)
            band.append((ba, br, br / ba, (runs + top) / (want + top) if outs and want + top > 0 else 1.0, (runs + fast) / (quick + fast) if outs and quick + fast > 0 else 1.0))
        main, share = MAIN[kind]
        wk = sum(p.ww for p in ps.values())
        return dict(slot=slot, place=place, regular=regs, part=(a, e, e / a), band=[band[0 if k < 6 else 1 if k < 8 else 2] for k in range(1, 12)], main=main, balls=every[3] / sides * share,
                    wickets=wk / sides * share)

    def from_(self, sec, at: float, reg: bool) -> tuple:
        """What somebody who bats there starts from: average, runs a ball, bowling average, runs a ball given, wickets a ball."""
        u, k = self.us[sec], int(clip(round(at), 1, 11)) - 1
        b = u["band"][k]
        return (u["place"][k][0] * (b[3] if reg else 1), u["place"][k][1] * (b[4] if reg else 1), *(b[:3] if reg else u["part"]))

    def gap(self, sec) -> dict:
        out = {}
        for name, p in self.all[sec].items():
            if not p.at:
                continue
            a, s, ba, br, _ = self.from_(sec, p.place, self.regular(sec, p))
            out[name] = (p.r - p.o * a, p.o, p.r - p.b * s, p.b, p.ww * ba - p.wr, p.ww, p.wb * br - p.wr, p.wb, len(p.games), p.place * len(p.games), len(p.spells))
        return out

    def elsewhere(self, sec) -> dict:
        out = defaultdict(lambda: [0.0] * 11)
        for s, g in self.gaps.items():
            if s != sec and self.kind[s] == self.kind[sec]:
                for name, v in g.items():
                    if name not in self.shared:
                        out[name] = [a + b for a, b in zip(out[name], v)]
        return dict(out)

    def carried(self, sec, there: dict) -> list:
        """How much of a gap from the usual in other cricket of the kind shows up here, for the four things."""
        here, out = self.gaps[sec], []
        for k in range(4):
            rows = [(there[n][2 * k] / there[n][2 * k + 1], here[n][2 * k] / here[n][2 * k + 1], min(there[n][2 * k + 1], here[n][2 * k + 1])) for n in here
                    if n in there and here[n][2 * k + 1] >= NEED[k] and there[n][2 * k + 1] >= NEED[k]]
            share = CARRY[self.kind[sec]][k]
            if len(rows) >= 30:
                w = sum(z for *_, z in rows)
                mx, my = sum(x * z for x, _, z in rows) / w, sum(y * z for _, y, z in rows) / w
                vx = sum(z * (x - mx) ** 2 for x, _, z in rows)
                if vx > 0:
                    share = (len(rows) * sum(z * (x - mx) * (y - my) for x, y, z in rows) / vx + 30 * share) / (len(rows) + 30)
            out.append(clip(share, 0, 1))
        return out

    def beginning(self, sec) -> float:
        """How a new batter's first ten innings go against the usual at their places."""
        ms = list(self.t.pick(section=sec))
        day0, first, ms = min(m.date for m in ms), {}, self.ms[sec]
        for m in ms:
            for x in m.listed:
                for b in x.bat:
                    first.setdefault(b.player, m.date)
        n, runs, want, seen = 0, 0, 0.0, Counter()
        for m in ms:
            for x in m.listed:
                for b in x.bat:
                    if b.batted and b.pos <= 7 and (first[b.player] - day0).days > 600:
                        seen[b.player] += 1
                        if seen[b.player] <= 10:
                            n, runs, want = n + 1, runs + b.runs, want + b.out * self.us[sec]["slot"][b.pos - 1][0]
        base = START[self.kind[sec]]
        return base if n < 200 or not want else clip((n * runs / want + 200 * base) / (n + 200), .6, 1.1)

    def levels(self, sec) -> dict:
        """What to expect of everybody who has played this kind of cricket, and what it's worth a match."""
        kind, u, there = self.kind[sec], self.us[sec], self.elsewhere(sec)
        outs, faced, wk, bowled = SETTLE[kind]
        share, slow_ = self.carried(sec, there), self.beginning(sec)
        day0, late, seen = min((m.date for m in self.t.pick(section=sec)), default=None), set(), set()          # (who came in after the first 600 days)
        for m in self.ms[sec]:
            for x in m.listed:
                for b in x.bat:
                    if b.player not in seen:
                        seen.add(b.player)
                        if (m.date - day0).days > 600:
                            late.add(b.player)
        rest = defaultdict(lambda: [0.0, 0])
        for s, ps in self.all.items():
            if s != sec:
                for n, p in ps.items():
                    rest[n][0], rest[n][1] = rest[n][0] + p.wb / BALLS[self.kind[s]], rest[n][1] + len(p.games)
        out = {}
        for n in {*self.all[sec], *there}:
            p, e = self.all[sec].get(n) or Player(), there.get(n) or [0.0] * 11
            place = p.place if p.at else e[9] / e[8] if e[8] else 8.0
            games, r = len(p.games), rest.get(n) if n not in self.shared and rest.get(n, (0, 0))[1] else None
            much = (p.wb / BALLS[kind] + (2 * r[0] / r[1] if r else 0)) / max(games + (2 if r else 0), 1)
            bowls = much >= 1 or place >= 8 and games + e[8] <= 2 and p.wb + e[7] == 0 and not (r and r[0])
            a, s, ba, br, bw = self.from_(sec, place, bowls)

            def moved(k):
                v, m = e[2 * k], e[2 * k + 1]
                return clip(v / m * share[k] * m / (m + FULL[k]) * 2, -abs(v / m), abs(v / m)) if m else 0.0
            slow = 1 - (1 - slow_) * (1 - min(p.inns / 15, 1)) if not games or n in late else 1.0
            q0 = u["place"][int(clip(round(place), 1, 11)) - 1][2] / slow
            avg, rpb = (p.r + outs * (a * slow + moved(0))) / (p.o + outs), (p.r + faced * max(s + moved(1), .05)) / (p.b + faced)
            opb = (p.o + outs) / (p.b + (outs / q0 if q0 else math.inf))
            bavg, brpb = (p.wr + wk * (ba - moved(2))) / (p.ww + wk), (p.wr + bowled * max(br - moved(3), .1)) / (p.wb + bowled)
            wpb = (p.ww + wk) / (p.wb + wk / bw)
            x = dict(avg=avg, rpb=rpb, opb=opb, bowl_avg=bavg, bowl_rpb=brpb, wpb=wpb, place=place, bowls=bowls, load=p.wb / games if games else e[7] / e[8] if e[8] else 0.0, games=games, inns=p.inns,
                     spells=len(p.spells), other=e[8], new=games == 0)
            x["bat_all"], x["bowl_all"] = self.bat(sec, x, int(clip(round(place), 1, 11))), self.bowl(sec, x)
            out[n] = x
        return out

    def bat(self, sec, x: dict, slot: int) -> float:
        a, s, o, balls, outs = self.us[sec]["slot"][slot - 1]
        return (x["avg"] - a) * outs if self.kind[sec] == "multi" else ((x["rpb"] - s) - (x["opb"] - o) * self.cost[self.kind[sec]]) * balls

    def bowl(self, sec, x: dict) -> float:
        u = self.us[sec]
        return self.saved(sec, x["bowl_avg"], x["bowl_rpb"], x["wpb"], u)

    def saved(self, sec, avg, rpb, wpb, u) -> float:
        w = u["regular"]
        return (w[0] - avg) * u["wickets"] if self.kind[sec] == "multi" else ((w[1] - rpb) + (wpb - w[2]) * self.cost[self.kind[sec]]) * u["balls"]

    def eleven(self, sec, L: dict, names: list) -> float:
        return sum(self.parts(sec, L, names))

    def parts(self, sec, L: dict, names: list) -> tuple[float, float]:
        """What an eleven is worth with the bat, and with the ball."""
        xi = sorted(names, key=lambda n: (L[n]["place"] if n in L else 8.0, n))
        got = sum(self.bat(sec, L[n], k) for k, n in enumerate(xi, 1) if n in L)
        can = sorted((n for n in xi if n in L and L[n]["bowls"]), key=lambda n: (-L[n]["load"], -L[n]["bowl_all"], n))[:self.us[sec]["main"]]
        return got, sum(L[n]["bowl_all"] for n in can) + (self.us[sec]["main"] - len(can)) * self.saved(sec, *self.us[sec]["part"], self.us[sec])

    def on_the_day(self, sec) -> dict:
        """How strong each side's eleven was on the day of each match, by what everybody had done before it, and the elevens before it."""
        kind, u, had, out, seen = self.kind[sec], self.us[sec], defaultdict(lambda: [0] * 6), {}, defaultdict(list)
        outs, faced, wk, bowled = SETTLE[kind]
        w = u["regular"]
        for m in sorted(self.ms[sec], key=lambda m: (m.date, m.id)):
            did = defaultdict(lambda: [0] * 6)
            for team in m.teams:
                xi, last = {}, {}
                for x in [] if m.no_ball() else m.card:
                    if x.team == team:
                        for b in x.bat:
                            xi.setdefault(b.player, b.pos)
                if not xi:
                    continue
                for slot, n in enumerate(sorted(xi, key=lambda n: xi[n]), 1):
                    if slot > 11:
                        break
                    r, b, o, wr, wb, ww = had[n]
                    a, s, q, balls, times = u["slot"][slot - 1]
                    if kind == "multi":
                        bat, bowl = ((r + outs * a) / (o + outs) - a) * times, (w[0] - (wr + wk * w[0]) / (ww + wk)) * u["wickets"]
                    else:
                        bat = (((r + faced * s) / (b + faced) - s) - ((o + outs) / (b + (outs / q if q else math.inf)) - q) * self.cost[kind]) * balls
                        bowl = ((w[1] - (wr + bowled * w[1]) / (wb + bowled)) + ((ww + wk) / (wb + wk / w[2]) - w[2]) * self.cost[kind]) * u["balls"]
                    last[n] = (bat, bowl, wb, slot)
                top = sorted(last.values(), key=lambda v: (-v[2], v[3]))[:u["main"]]
                now = sum(v[0] for v in last.values()) + sum(v[1] for v in top)
                h = seen[team][-15:]
                wts = [.5 + .5 * k / (len(h) - 1) for k in range(len(h))] if len(h) > 1 else [.5]
                out[m.id, team] = (now, sum(a * b for a, b in zip(h, wts)) / sum(wts) if len(h) >= 5 else None)
                seen[team].append(now)
            for x in m.listed:
                for b in x.bat:
                    if b.batted:
                        d = did[b.player]
                        d[0], d[1], d[2] = d[0] + b.runs, d[1] + b.balls, d[2] + b.out
                for z in x.bowl:
                    if z.balls:
                        d = did[z.player]
                        d[3], d[4], d[5] = d[3] + z.runs, d[4] + z.balls, d[5] + z.wkts
            for n, v in did.items():
                had[n] = [a + b for a, b in zip(had[n], v)]
        return out


SPREAD = {"multi": 250.0, "one": 80.0, "t20": 54.0}


def a_run(w: Worth, sec: str) -> float:
    """Points of chance one more run a match is worth in an even game: from how far apart the sides finish, leaning on what a stronger or weaker eleven than usual has really been worth in the results,
    beside the ratings and the ground (a logistic fit of its own). The margins and the ratings are the site's (batorball.py, rankings.py: checked elsewhere)."""
    from ccstats.batorball import table
    from ccstats.rankings import chance_scale, team_elo
    c, base = w.t.career, SPREAD[w.kind[sec]]
    d = table(c, [m.id for m in w.t.pick(section=sec)])
    both = [float(a + b) for a, b, won in zip(d.bat, d.bowl, d.won) if won] if len(d) else []
    n = 2 * len(both)
    spread = clip(math.sqrt(2 * sum(v * v for v in both) / (n - 1)), base * .6, base * 1.6) if len(both) >= 60 else base           # (each match seen from both sides: even on average)
    bell = 100 * .3989 / spread / 25
    _, h = team_elo(c, sec)
    v, won = w.on_the_day(sec), [m for m in w.t.pick(section=sec) if m.how == "win"]
    if h.empty or len(won) < 150:
        return bell * 25
    rated, scale, rows = {(a, b): float(e) for a, b, e in zip(h.match_id, h.team, h.before)}, chance_scale(c, sec)["scale"], []
    for m in won:
        a, b = v.get((m.id, m.home)), v.get((m.id, m.away))
        if a and b and a[1] is not None and b[1] is not None:
            rows.append((m.winner == m.home, scale * (rated.get((m.id, m.home), 1500) - rated.get((m.id, m.away), 1500)) * math.log(10) / 400, 0.0 if m.neutral else 1.0, a[0] - a[1] - b[0] + b[1]))
    if len(rows) < 150:
        return bell * 25
    x = y = 0.0
    for _ in range(40):
        g1 = g2 = 0.0
        aa, ab, bb = 1e-6, 0.0, 1e-6
        for y_, off, home, s in rows:
            p = 1 / (1 + math.exp(-(x * home + y * s + off)))
            q = p * (1 - p)
            g1, g2, aa, ab, bb = g1 + home * (p - y_), g2 + s * (p - y_), aa + q * home * home, ab + q * home * s, bb + q * s * s
        g1, g2, det = g1 + 1e-6 * x, g2 + 1e-6 * y, aa * bb - ab * ab
        x, y = x - (bb * g1 - ab * g2) / det, y - (aa * g2 - ab * g1) / det
    se2, prior2 = aa / det, (bell / 2) ** 2
    return max((y / se2 + bell / prior2) / (1 / se2 + 1 / prior2), 0.0) * 25


def compare(t, sections: int = 0, seed: int = 1, log=print) -> tuple[int, list]:
    """(how many figures, those that are different)."""
    from ccstats import worth as WO
    from ccstats.scouting import countries
    c = t.career
    d = countries(c)
    w = Worth(t, set(d[d.shared].player) if len(d) else set())
    n, wrong, r = 0, [], random.Random(seed)
    near = lambda a, b: a is b or a == b or isinstance(a, (int, float)) and isinstance(b, (int, float)) and (abs(a - b) <= 1e-6 * max(1, abs(a), abs(b)) or a != a and b != b)      # noqa: E731
    secs = sorted(w.kind, key=lambda s: -len(list(t.pick(section=s))))
    for sec in secs[:sections or None]:
        L, site = w.levels(sec), WO.levels(c, sec)
        if set(L) != set(site.index):
            wrong.append((sec, "who", sorted(set(site.index) - set(L))[:5], sorted(set(L) - set(site.index))[:5]))
        for x in site.itertuples():
            for k, v in (L.get(x.Index) or {}).items():
                n += 1
                if not near(float(getattr(x, k)), float(v)):
                    wrong.append((sec, x.Index, k, getattr(x, k), v))
        bk, names = WO.book(c, sec), sorted(L)
        for _ in range(60):
            xi = r.sample(names, min(11, len(names)))
            n += 2
            a, b = WO.eleven(bk, xi)["strength"], w.eleven(sec, L, xi)
            if not near(float(a), b):
                wrong.append((sec, "an eleven", xi, a, b))
            if len(xi) == 11:
                a = sum(WO.with_each(bk, xi[:10], xi[10:])[xi[10]])
                if not near(float(a), b):
                    wrong.append((sec, "the eleventh put in", xi, a, b))
        n += 1
        if abs(WO.points_a_run(c, sec) - a_run(w, sec)) > 1e-4:
            wrong.append((sec, "points a run", WO.points_a_run(c, sec), a_run(w, sec)))
        want, got = w.on_the_day(sec), WO.before(c, sec)
        if set(want) != set(got):
            wrong.append((sec, "which elevens", len(got), len(want)))
        for k, v in got.items():
            n += 2
            q = want.get(k, (None, None))
            if not all(a is b or a is not None and b is not None and near(float(a), float(b)) for a, b in zip(v, q)):
                wrong.append((sec, "on the day", k, v, q))
    return n, wrong


def main() -> None:
    from truth import read
    opts = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--"))
    home = next(a for a in sys.argv[1:] if not a.startswith("--"))
    n, wrong = compare(read(home, opts.get("name", "")), int(opts.get("sections", 0)))
    print(f"{n:,} figures, {len(wrong)} different")
    for x in wrong[:int(opts.get("most", 20))]:
        print("  ", str(x)[:300])
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()

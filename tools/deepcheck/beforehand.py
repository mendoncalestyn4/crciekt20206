"""The chance before a match, worked out again by separate code (deep checks 17 and 63), step by step: the two ratings, weighed by how well ratings have told results in this competition; the last five
matches, the meetings so far and the home ground, each only as far as it has added something to the ratings in this career's own results; and the two elevens on the day (worthwhile.py). No numpy, no
pandas, none of the site's code. `charts_before.py` sets it beside every page that shows a chance."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from charts_close import rated

GRID = [round(.05 * k, 2) for k in range(31)]
ENOUGH, EVERY = 100, 100                   # games with a winner before a record decides, and between one learning and the next


def clip(v, lo, hi):
    return max(lo, min(hi, v))


def chance(gap: float, scale: float = 1.0) -> float:
    return 1 / (1 + 10 ** (-scale * gap / 400))


def form(a: int, b: int) -> float:
    return clip((a - b) * .015, -.06, .06)


def met(won: int, n: int) -> float:
    return clip((won / n - .5) * .1, -.05, .05) if n >= 3 else 0.0


def ground(home_won: int, n: int, where: str) -> float:
    return clip((home_won / n - .5) * .5 * (1 if where == "home" else -1), -.06, .06) if n and where in ("home", "away") else 0.0


class Before:
    def __init__(self, t):
        self.t = t
        self.level = {s: Counter(m.level for m in t.pick(section=s)) for s in dict.fromkeys(m.section for m in t.matches)}
        self.level = {s: min(c, key=lambda k: (-c[k], k)) for s, c in self.level.items()}           # (level ones: by name)
        from ccstats.records import by_played
        self.at = {i: k for k, i in enumerate(by_played(t.career, t.career.matches).match_id)}         # (the order they were played in, as the site reads it from the cards' times: two on one day)
        self.games = {s: self.of(s) for s in self.level}
        self.kept: dict = {}

    def of(self, sec: str) -> list[dict]:
        """Every match of a competition in the order played, with what was known before it."""
        r, last, pair, home = defaultdict(lambda: 1500.0), defaultdict(list), defaultdict(lambda: [0, 0]), [0, 0]
        after = {m.id: (x, y) for m, _, x, _, y in rated(self.t, sec)}
        out = []
        for m in sorted(self.t.pick(section=sec), key=lambda m: self.at[m.id]):
            a, b = m.home, m.away
            g = dict(m=m, a=a, b=b, gap=r[a] - r[b], won=1.0 if m.winner == a else 0.0, win=m.how == "win",
                     form=form(sum(x == "W" for x in last[a][-5:]), sum(x == "W" for x in last[b][-5:])), met=met(*pair[a, b]), ground=0.0 if m.neutral else ground(*home, "home"))
            out.append(g)
            for team, other in ((a, b), (b, a)):
                last[team].append(m.side(team))
                if m.how == "win":
                    pair[team, other][0] += m.winner == team
                    pair[team, other][1] += 1
            if m.how == "win" and not m.neutral:
                home[0], home[1] = home[0] + (m.winner == a), home[1] + 1
            if m.id in after:
                r[a], r[b] = after[m.id]
        return out

    def rows(self, secs, until=None) -> list[dict]:
        return sorted((g for s in secs for g in self.games[s] if g["win"] and (until is None or g["m"].date <= until)), key=lambda g: g["m"].date)

    @staticmethod
    def likeliest(rows) -> float:
        best, at = -math.inf, 1.0
        for s in GRID:
            ll = 0.0
            for g in rows:
                p = clip(chance(g["gap"], s), 1e-9, 1 - 1e-9)
                ll += math.log(p if g["won"] else 1 - p)
            if ll > best + 1e-9:
                best, at = ll, s
        return at

    def kind(self, sec) -> list[str]:
        return [s for s in self.level if self.level[s] == self.level[sec]]

    def scale(self, sec, until=None) -> float:
        """How far the ratings' chances are trusted there."""
        key = ("scale", sec, until)
        if key not in self.kept:
            own, pool = self.rows([sec], until), self.rows(self.kind(sec), until)
            if len(own) >= ENOUGH:
                s = self.likeliest(own)
                s = s if len(pool) <= len(own) else (len(own) * s + ENOUGH * self.likeliest(pool)) / (len(own) + ENOUGH)
                self.kept[key] = round(s, 2)
            else:
                self.kept[key] = self.likeliest(pool) if len(pool) >= ENOUGH else 1.0
        return self.kept[key]

    @staticmethod
    def worth_of(rows, scale) -> list[float]:
        """How much of the form, the meetings and the ground makes the chances match what happened: each pulled towards nothing."""
        p0, k, names = [chance(g["gap"], scale) for g in rows], [0.0, 0.0, 0.0], ("form", "met", "ground")
        for _ in range(3):
            for i, n in enumerate(names):
                if not any(g[n] for g in rows):
                    k[i] = 0.0
                    continue
                rest = [p + sum(k[j] * g[names[j]] for j in range(3) if j != i) for p, g in zip(p0, rows)]
                best, at = -math.inf, 0.0
                for q in GRID:
                    ll = -q * q / (2 * .25)
                    for r, g in zip(rest, rows):
                        p = clip(r + q * g[n], .03, .97)
                        ll += math.log(p if g["won"] else 1 - p)
                    ll = round(ll, 9)
                    if ll > best:
                        best, at = ll, q
                k[i] = at
        return k

    def trust(self, sec, until=None) -> dict:
        pool = self.rows(self.kind(sec), until)
        n = len(pool) - len(pool) % EVERY
        if not n:
            return dict(form=0.0, met=0.0, ground=0.0, basis="few")
        last = pool[n - 1]["m"].date
        key = ("trust", sec, last)
        if key not in self.kept:
            pool = [g for g in pool if g["m"].date <= last] if until is None or last < until else self.rows(self.kind(sec), last)
            own = [g for g in pool if g["m"].section == sec]
            s = self.scale(sec, last)
            if len(own) >= ENOUGH:
                k, basis = self.worth_of(own, s), "own"
                if len(pool) > len(own):
                    k = [(len(own) * a + ENOUGH * b) / (len(own) + ENOUGH) for a, b in zip(k, self.worth_of(pool, s))]
            elif len(pool) >= ENOUGH:
                k, basis = self.worth_of(pool, s), "kind"
            else:
                k, basis = [0.0] * 3, "few"
            self.kept[key] = dict(zip(("form", "met", "ground"), (round(v, 2) if v >= .05 else 0.0 for v in k)), basis=basis)
        return self.kept[key]

    def now(self, sec, mine: str, opp: str, where: str) -> dict:
        """The chance of `mine` against `opp` as things stand, before the elevens: {p (of winning when somebody does), draw, steps}."""
        gs = self.games[sec]
        r, last, w, n, home = {}, defaultdict(list), 0, 0, [0, 0]
        for m, a, x, b, y in rated(self.t, sec):
            r[a], r[b] = x, y
        rec, played = Counter(), 0
        for g in gs:
            m = g["m"]
            for x in m.teams:
                last[x].append(m.side(x))
            if {mine, opp} == set(m.teams):
                played += 1
                rec[m.side(mine)] += 1
                n, w = n + (m.how == "win"), w + (m.winner == mine)
            if m.how == "win" and not m.neutral:
                home = [home[0] + (m.winner == m.home), home[1] + 1]
        s, k = self.scale(sec), self.trust(sec)
        ra, rb = r.get(mine, 1500.0), r.get(opp, 1500.0)
        p = chance(ra - rb, s)
        steps = [("Ratings", p * 100)]
        wa, wb = (sum(x == "W" for x in last[t][-5:]) for t in (mine, opp))

        def nudge(name, key, full):
            nonlocal p
            was, p = p, clip(p + full * k[key], .03, .97)
            steps.append((name, (p - was) * 100))
        nudge("Form", "form", form(wa, wb))
        if n >= 3:
            nudge("Head to head", "met", met(w, n))
        if where in ("home", "away"):
            nudge("Venue", "ground", ground(*home, where))
        return dict(p=p, steps=steps, elo=(ra, rb), form=(wa, len(last[mine][-5:]), wb, len(last[opp][-5:])), met=(rec, played), home=home, trust=k, scale=s, draw=self.drawn(sec))

    def drawn(self, sec) -> float:
        ms = [m for m in self.t.pick(section=sec) if m.how != "no result"]
        if not ms or ms[0].kind != "multi":
            return 0.0
        day, formats = max(m.date for m in ms), {m.format for m in self.t.pick(section=sec)}
        every = [m for m in self.t.matches if m.format in formats and m.how != "no result" and m.date <= day]
        usual = (sum(m.how == "draw" for m in every) + 1) / (len(every) + 10)
        return (sum(m.how == "draw" for m in ms) + 20 * usual) / (len(ms) + 20)

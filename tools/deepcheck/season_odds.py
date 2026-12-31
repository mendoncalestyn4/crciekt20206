"""Checks 17 and 18: are the season chances (the title race, "through", the Super Eight, the title) right, and honest?

    python3 tools/deepcheck/season_odds.py again HOME [K/N]    the same season, on some of its days, played out again by separate plain code: every chance within luck of the site's
    python3 tools/deepcheck/season_odds.py made A-B [K/N]      the same on made-up careers, a seed each
    python3 tools/deepcheck/season_odds.py honest HOME [K/N]   every chance the site gave after every match day of every finished season against what happened: of the sides at 80% did
                                                               80 in 100 make it (as the title race's line has it, and as it stood for somebody in the middle of that season)

What the separate code takes from the site: the two sides' ratings on the day and how well they predict (checked by themselves: 13 and 14), and the names of the groups. The points, the tables, the
ties, the second stages, what a Super Six brings along and who meets whom in the knock-outs are written here again from the rules."""

from __future__ import annotations

import copy
import itertools
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
RUNS = 1500


def seasons_of(career):
    from ccstats.tables import BILATERAL
    m = career.matches
    got = [k for k, g in m[~m.competition.isin(BILATERAL)].groupby(["event", "season"]) if len(g) >= 12]
    return got


def pair(rnd, power, a, b):
    """The winner of a game that must have one."""
    return a if rnd.random() < 1 / (1 + 10 ** ((power[b] - power[a]) / 400)) else b


def cup(rnd, power, fields, way):
    """The champion, from the sides that got there, best first, one list per table."""
    p = lambda a, b: pair(rnd, power, a, b)       # noqa: E731
    if way == "one":
        return fields[0][0]
    if way == "final":
        return p(fields[0][0], fields[0][1])
    if way == "winners":
        return p(fields[0][0], fields[1][0])
    if way == "three":
        return p(fields[0][0], p(fields[0][1], fields[0][2]))
    if way == "page":
        a, b, c, d = fields[0][:4]
        w = p(a, b)
        return p(w, p(b if w == a else a, p(c, d)))
    if way == "four":
        a, b, c, d = fields[0][:4]
        return p(p(a, d), p(b, c))
    if way == "cross":
        (a1, a2), (b1, b2) = fields[0][:2], fields[1][:2]
        return p(p(a1, b2), p(b1, a2))
    if way == "waits":
        (a1, a2, a3), (b1, b2, b3) = fields[0][:3], fields[1][:3]
        return p(p(a1, p(a2, b3)), p(b1, p(b2, a3)))
    if way == "pairs":
        order = [0, 1, 2, 3]
        j = rnd.choice([1, 2, 3])
        order = [0, j] + [i for i in (1, 2, 3) if i != j]
        w, x, y, z = (fields[i] for i in order)
        return p(p(p(w[0], x[1]), p(y[0], z[1])), p(p(z[0], y[1]), p(x[0], w[1])))
    raise ValueError(way)


class Season:
    def __init__(self, t, event, season):
        from ccstats import shapes
        self.t, self.c = t, t.career
        self.ms = sorted((m for m in t.matches if m.event == event and m.season == season), key=lambda m: (m.date, m.id))
        self.league = [m for m in self.ms if not m.knockout]
        self.white = self.ms[0].kind != "multi"
        self.event, self.season = event, season
        x = self.c.matches
        self.groups = [sorted(g.members) for g in shapes.split(self.c, x[(x.event == event) & (x.season == season) & ~x.knockout]) if not g.stage]
        self.plate = {t_ for m in self.ms if m.stage == "Plate Final" for t_ in m.teams}
        two = [m for m in self.league if m.stage.lower().startswith("super")]
        self.name = two[0].stage if two else ""
        self.two = two
        self.ko = [m for m in self.ms if m.knockout and m.stage != "Plate Final"]
        from charts_comps import points_by
        from ccstats.tables import points_rule
        self.points = points_by(points_rule(x[(x.event == event)].competition.iloc[0], self.ms[0].format)[0])
        every = [m for m in t.matches if m.section == self.ms[0].section]
        self.none = sum(m.how == ("no result" if self.white else "draw") for m in every) / len(every)
        ended = [m for m in every if m.how == "win"]
        ranji = self.ms[0].format == "First-class" and "Ranji" in event                 # (its points: 7 for a win by an innings or ten wickets, 3 and 1 in a draw)
        self.huge = sum(m.innings_win or (m.by == "wickets" and m.margin == 10) for m in ended) / len(ended) if ranji and ended else 0.0
        self.lead = 2.0 if ranji else 0.0
        self.by = []
        if self.white:
            from charts_comps import for_rate
            for m in every:
                r = for_rate(m) if m.winner and m.how == "win" else {}
                if len(r) == 2 and all(b for _, b in r.values()):
                    a, b = r[m.winner], r[next(s for s in r if s != m.winner)]
                    self.by.append(max(a[0] / a[1] - b[0] / b[1], 0) * 6)
        if len(self.by) < 30:
            self.by = []

    def worth(self, m, side):
        return self.points(m, side) if self.points else float(m.winner == side and m.how == "win")

    def rate_of(self, m, side):
        from charts_comps import for_rate
        r = for_rate(m) if self.white else {}
        return r if side in r and len(r) == 2 else None

    def chances(self, day, seed=7):
        """Every side's (gets out of this table, reaches the knock-outs, wins it) after the games before `day`, in % of RUNS seasons played out."""
        from ccstats import odds as OD
        from ccstats.rankings import chance_scale, team_elo
        import pandas as pd
        d = pd.Timestamp(day)
        sec = self.ms[0].section
        r, w = OD._rating_at(self.c, sec, d, team_elo(self.c, sec)), chance_scale(self.c, sec, before=d)["scale"]
        rnd = random.Random(seed)
        done, later = [m for m in self.league if m.date < day], [m for m in self.league if m.date >= day]
        second = bool(self.two) and self.two[0].date < day
        now = [m for m in done if m in set(self.two)] if second else done
        todo = [m for m in later if (m in set(self.two)) == second]
        tables = self.groups if not second else self.supers()
        out = defaultdict(lambda: [0, 0, 0])
        many = {"Super Four": 2, "Super Eight": 2, "Super League": 2, "Super Six": 3}.get(self.name, 0)
        won = lambda m, s: s in m.teams and (m.winner == s or self.white and m.how == "tie" and m.tiebreak == s)     # noqa: E731
        carried = [m for m in done if m not in set(self.two) and second and self.name == "Super Six" and all(any(s in g for g in self.supers()) for s in m.teams)]
        base = {}
        for g in tables:
            for s in g:
                mine = [m for m in now if s in m.teams and m not in carried]
                f = [x for m in mine if (x := self.rate_of(m, s))]
                fr, fb = sum(x[s][0] for x in f), sum(x[s][1] for x in f)
                ar, ab = (sum(v[k] for x in f for t_, v in x.items() if t_ != s) for k in (0, 1))
                both = mine + [m for m in carried if s in m.teams]
                base[s] = (sum(self.worth(m, s) for m in both), sum(won(m, s) for m in both), sum(1 for m in both if m.how in ("win", "tie") and not won(m, s) and (m.how == "win" or m.tiebreak)),
                           (fr / fb - ar / ab) * 6 if fb and ab else 0.0, len(f))
        win, none = self.reward()
        for _ in range(RUNS):
            power = {s: 1500 + w * (r.get(s, 1500) - 1500) + rnd.gauss(0, OD.SPREAD) for g in self.groups for s in g}
            has = {s: list(v) for s, v in base.items()}
            took = defaultdict(float)
            for s_, v in has.items():
                v[3] *= v[4]

            def game(a, b, box):
                u, pa = rnd.random(), (1 - self.none) / (1 + 10 ** ((power[b] - power[a]) / 400))
                who = a if u < pa else b if u < 1 - self.none else None
                ahead = (a if rnd.random() < pa / (1 - self.none) else b) if self.lead else None
                huge = self.lead and rnd.random() < self.huge
                for x in (a, b):
                    got = win + (1 if huge else 0) if x == who else none + (self.lead if x == ahead else 0) if who is None else 0
                    box[x][0] += got
                    took[x, b if x == a else a] += got
                    took["won", x, b if x == a else a] += x == who
                if who:
                    lose = b if who == a else a
                    box[who][1] += 1
                    box[lose][2] += 1
                    if self.white:
                        by = rnd.choice(self.by) if self.by else abs(rnd.gauss(1.0, 0.7))
                        box[who][3] += by
                        box[lose][3] -= by
                        box[who][4] += 1
                        box[lose][4] += 1

            def ranked(g, box):
                return sorted(g, key=lambda s: (-box[s][0], -box[s][1], -(box[s][3] / box[s][4] if box[s][4] else 0) if self.white else 0, box[s][2], rnd.random()))
            for m in todo:
                game(m.home, m.away, has)
            order = [ranked(g, has) for g in tables]
            if not todo and not second and self.two:         # (every game of the groups played: who went through is on the cards, whatever a table level to the last run says)
                there = {s for m in self.two for s in m.teams}
                if len(there) >= many * len([o for o in order if not (self.plate and self.plate <= set(o))]):
                    order = [sorted(o, key=lambda s: s not in there) for o in order]
            elite = [o for o in order if not (self.plate and self.plate <= set(o))]
            if self.plate and not second:
                for s in next(o for o in order if self.plate <= set(o))[:2]:
                    out[s][0] += 1
                    out[s][1] += 1
            if self.name and not second:
                fields, into = self.next_stage(rnd, elite, many)
                for s in into:
                    out[s][0] += 1
                box = {s: [0, 0, 0, 0.0, 0] for s in into}
                pairs = [(a, b) for f in fields for a, b in itertools.combinations(f, 2)]
                if self.name == "Super Six":
                    same = {frozenset((a, b)) for o in elite for a, b in itertools.combinations(o[:many], 2)}
                    pairs = [p for p in pairs if frozenset(p) not in same]
                    for a, b in (tuple(x) for x in same):
                        for x, y in ((a, b), (b, a)):
                            ms = [m for m in done if x in m.teams and y in m.teams]
                            box[x][0] += sum(self.worth(m, x) for m in ms) + took[x, y]
                            box[x][1] += sum(won(m, x) for m in ms) + took["won", x, y]
                for a, b in pairs:
                    game(a, b, box)
                order, elite = None, [ranked(f, box) for f in fields]
            stage = self.name if self.name else ""
            n, extra, how = self.last(elite, stage)
            thirds = []
            if extra:
                thirds = sorted((o[n] for o in elite), key=lambda s: (-has[s][0], -has[s][1], -(has[s][3] / has[s][4] if has[s][4] else 0), has[s][2]))[:extra]
            for s in [x for o in elite for x in o[:n]] + thirds:
                out[s][1] += 1
                out[s][0] += not (self.name and not second)
            if how == "none":
                out[elite[0][0]][2] += 1
            elif how != "seeds":
                out[cup(rnd, power, [o[:n] for o in elite], how)][2] += 1
        return {s: tuple(100 * v / RUNS for v in out[s]) for g in tables for s in g}

    def supers(self):
        got: list[set] = []
        for m in self.two:
            hit = [g for g in got if g & set(m.teams)]
            new = set(m.teams).union(*hit)
            got = [g for g in got if g not in hit] + [new]
        return [sorted(g) for g in got]

    def next_stage(self, rnd, elite, many):
        """(the tables of the second stage, everybody in them)."""
        into = [o[:many] for o in elite]
        if len(into) == 2:
            return [into[0] + into[1]], into[0] + into[1]
        at = {s: i for i, o in enumerate(elite) for s in o}
        real = next((g for g in self.supers() if any(at[s] == 0 for s in g)), None)       # (which two groups' winners go together, as it really was drawn)
        final = [[s for s in o if s in {x for m in self.two for x in m.teams}] for o in self.really()]
        side = next(g for g in self.supers() if final[0][0] in g)
        j = next((i for i in (1, 2, 3) if final[i][0] in side), None) or rnd.choice((1, 2, 3))          # (no two winners together: the scorecards don't say how the pairs go)
        del real
        a = [into[i][0] if i in (0, j) else into[i][1] for i in range(4)]
        b = [into[i][1] if i in (0, j) else into[i][0] for i in range(4)]
        return [a, b], a + b

    def really(self):
        """The groups as they finished, best first (the plate's left out)."""
        from charts_comps import standing
        ms = [m for m in self.league if m not in set(self.two)]
        return [standing([m for m in ms if set(m.teams) <= set(g)], g, self.points, self.white, False) for g in self.groups if not (self.plate and self.plate <= set(g))]

    def reward(self):
        class M:
            innings_win, how, by, margin, tiebreak, kind, inns = False, "win", "runs", 1, "", "multi", ()
            winner, teams = "a", ("a", "b")

            def side(self, s):
                return {"win": "W" if s == "a" else "L", "draw": "D", "no result": "N"}[self.how]
        m = M()
        if not self.points:
            return 1.0, 0.0
        win = self.points(m, "a")
        m.how, m.winner = "no result" if self.white else "draw", ""
        return win, self.points(m, "b")

    def last(self, elite, stage):
        """(how many from each table, the best next ones, how the knock-outs go) as this season really had them."""
        from ccstats.shapes import known
        if stage:
            return {"Super Four": (2, 0, "final"), "Super Six": (4, 0, "four"), "Super Eight": (2, 0, "cross"), "Super League": (1, 0, "winners")}[stage]
        into = {s for m in self.ko for s in m.teams}
        if not into:
            assert not known(self.event) or not known(self.event).knockouts, self.event
            return 1, 0, "none"
        n = len(into) // len(elite)
        extra = len(into) - n * len(elite)
        how = {(1, 2): "final", (1, 3): "three", (1, 4): "page", (2, 2): "cross", (2, 3): "waits", (4, 2): "pairs"}.get((len(elite), n), "seeds") if not extra else "seeds"
        return n, extra, how


def again(home: str, part: str) -> int:
    from truth import read
    from ccstats import odds as OD
    import pandas as pd
    t0, t = time.time(), read(home)
    k, n = map(int, part.split("/"))
    seen = wrong = 0
    worst = []
    for e, s in seasons_of(t.career)[k - 1::n]:
        S = Season(t, e, s)
        days = sorted({m.date for m in S.league})
        if len(S.groups) == 0 or len(days) < 4 or not S.ko and s == max(m.season for m in t.matches if m.event == e):       # (a league without a final, its latest season: it may still be going on)
            continue
        O = OD._Season(t.career, e, s, None, None)
        for part_ in (0.3, 0.65, 0.93):
            day = days[int(len(days) * part_)]
            got = OD.season_odds(t.career, e, s, before=pd.Timestamp(day), _s=O, sims=4000)["table"].set_index("team")
            mine = S.chances(day)
            for side, (a, b, c) in mine.items():
                x = got.loc[side]
                trio = ((x.next if x.next == x.next else x.playoffs, a, "gets out of the table"), (x.playoffs, b, "the knock-outs"), (x.title, c, "the title"))
                for site, own, what in trio:
                    if site != site or (what == "the title" and S.last([1] * 1 if S.name else [g for g in S.groups if not (S.plate and S.plate <= set(g))], S.name)[2] == "seeds"):
                        continue
                    p = min(max((site + own) / 200, 0.002), 0.998)
                    off = abs(site - own) / 100 / (p * (1 - p) * (1 / RUNS + 1 / 4000)) ** 0.5
                    seen += 1
                    worst.append((off, e, s, f"{day.day} {day:%b}", side, what, round(site, 1), round(own, 1)))
        if time.time() - t0 > 900:
            print("stopped at", e, s)
            break
    worst.sort(reverse=True)
    wrong = [w for w in worst if w[0] > 4.5]
    print(f"{seen} chances worked out again, {len(wrong)} further off than luck; {sum(w[0] > 3 for w in worst)} beyond 3 (about {seen * 0.0027:.0f} expected); {time.time() - t0:.0f} s")
    for w in worst[:12 if wrong else 4]:
        print("  ", w)
    return len(wrong)


def cut(career, day):
    """The career as it was on that evening."""
    m = career.matches
    keep, x = set(m.match_id[m.date <= day]), copy.copy(career)
    for a in ("matches", "innings", "batting", "bowling", "fielding", "fow"):
        d = getattr(career, a)
        object.__setattr__(x, a, d[d.match_id.isin(keep)].reset_index(drop=True))
    object.__setattr__(x, "_on_career", None)
    return x


BANDS = ((0, 2), (2, 5), (5, 10), (10, 20), (20, 30), (30, 40), (40, 50), (50, 60), (60, 70), (70, 80), (80, 90), (90, 98), (98, 100.1))


def bands(rows) -> tuple[str, float]:
    """rows: (chance in %, did it happen, which season). In words, and the furthest any band is off in its own spread (seasons move together, so the spread is over seasons)."""
    out, far = [], 0.0
    for lo, hi in BANDS:
        g = [r for r in rows if lo <= r[0] < hi]
        by = defaultdict(float)
        for p, y, k in g:
            by[k] += y - p / 100
        if len(g) < 40 or len(by) < 12:
            continue
        z = sum(by.values()) / max(sum(v * v for v in by.values()) ** 0.5, 1e-9)
        far = max(far, abs(z))
        out.append(f"{sum(r[0] for r in g) / len(g):.0f}→{100 * sum(r[1] for r in g) / len(g):.0f} ({len(g)}, {z:+.1f})")
    return "  ".join(out), far


def honest(home: str, part: str) -> int:
    from truth import read
    from ccstats import odds as OD
    from ccstats.tables import league_tables
    t0, t = time.time(), read(home)
    c, (k, n) = t.career, map(int, part.split("/"))
    m, line, live, sure = c.matches, defaultdict(list), defaultdict(list), []
    for e, s in seasons_of(c)[k - 1::n]:
        g = m[(m.event == e) & (m.season == s)]
        ko, f = g[g.knockout.astype(bool)], g[g.stage == "Final"]
        champ = (f.winner.iloc[-1] or f.tiebreak_winner.iloc[-1]) if len(f) else league_tables(c, g.match_id)[0][1].team.iloc[0]
        into = set(ko.home) | set(ko.away)
        lg = g[~g.knockout.astype(bool)]
        days = sorted(lg.date.unique())
        S = OD._Season(c, e, s, None, None)
        for i, d in enumerate(days[:-1]):
            tb = OD.season_odds(c, e, s, before=days[i + 1], _s=S, sims=1500)["table"]
            for r in tb.itertuples():
                line["title"].append((r.title, r.team == champ, (e, s)))
                if into:
                    line["knock-outs"].append((r.playoffs, r.team in into, (e, s)))
                    if (r.playoffs > 99.99 and r.team not in into) or (r.playoffs < 0.01 and r.team in into):
                        sure.append((e, s))
        for i in sorted({0, 1, len(days) // 8, len(days) // 4, len(days) // 2, 3 * len(days) // 4}):
            tb = OD.season_odds(cut(c, days[i]), e, s, sims=2000)["table"]
            for r in tb.itertuples():
                live["title"].append((r.title, r.team == champ, (e, s)))
                if into:
                    live["knock-outs"].append((r.playoffs, r.team in into, (e, s)))
    far = 0.0
    for lab, got in (("the title race's line", line), ("in the middle of the season", live)):
        for what, rows in got.items():
            words, z = bands(rows)
            far = max(far, z)
            print(f"{lab} · {what}: {words}")
    print("said certain and wasn't:", {k: sure.count(k) for k in set(sure)})
    print(f"the furthest band {far:.1f} of its own spread; {time.time() - t0:.0f} s")
    return int(far > 4)


def made(seeds: str, part: str) -> int:
    """`again` on made-up careers, each with the game's own tournaments."""
    import tempfile

    import counted
    a, b = map(int, seeds.split("-"))
    k, n = map(int, part.split("/"))
    bad = 0
    for seed in range(a, b + 1)[k - 1::n]:
        with tempfile.TemporaryDirectory() as d:
            print("seed", seed, flush=True)
            bad += again(str(counted.made(Path(d), seed, 4, 0.4)), "1/1")
    return bad


if __name__ == "__main__":
    if sys.argv[1] == "made":
        sys.exit(1 if made(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "1/1") else 0)
    what, home, part = sys.argv[1], sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "1/1")
    sys.exit(1 if (again if what == "again" else honest)(home, part) else 0)

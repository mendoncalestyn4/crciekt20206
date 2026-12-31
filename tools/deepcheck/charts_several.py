"""charts_several.py: Player stories with several formats ticked together (deep checks 7 and 63), counted again: what can be added up is added up, and a figure set beside another one is set beside the same player's
own figure in the same competitions, weighed to where the first one came from (the owner's rule of 23 December)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from ccstats.stats import two_of
from charts import check, per
from charts_players import innings, spells
from charts_stories import NUM, a2, as_pct, rows, series_of
from charts_story import FIFTY, HAUL, big_ones, team_in

BRIEF = {"Tests": "Test", "ODIs": "ODI", "T20Is": "T20I"}


def several(look, got, tab: str):
    """The competitions ticked, when there are two or more and this is the tab; the career narrowed to the season picked is look.t."""
    if look.path != "/api/stories" or got.get("tab") != tab or len(got.get("ticked") or []) < 2:
        return None
    s = got.get("season")
    if s and s != "All seasons":            # (a season only one of them was played in is that one's own page)
        from charts import april
        whole, secs = look.t.of or look.t, frozenset(got["ticked"])
        of = april(whole, secs)
        if len({m.section for m in whole.matches if m.section in secs and of.get(m.id) == s}) < 2:
            return None
    return got["ticked"]


def bats(t, p, secs):
    return [i for i in innings(t)[1].get(p, []) if i.section in secs]


def balls_(t, p, secs):
    """[(match, competition, wickets, runs, balls)] of a bowler, spell by spell, in the order bowled."""
    return [(m, m.section, w.wkts, w.runs, w.balls) for w, m, _ in spells(t)[1].get(p, []) if m.section in secs and w.balls]


def matches_with_the_ball(v):
    """The spells of a bowler match by match."""
    by: dict = {}
    for m, s, w, r, b in v:
        q = by.setdefault(m.id, [m, s, 0, 0, 0])
        q[2], q[3], q[4] = q[2] + w, q[3] + r, q[4] + b
    return [tuple(q) for q in by.values()]


def beside(on: list, off: list) -> tuple:
    """`on`, `off`: [(competition, what's added up, what it's out of)]. (rows of the first, their figure, the figure of the others weighed to the same mix): only competitions with both."""
    a, b = defaultdict(lambda: [0, 0, 0]), defaultdict(lambda: [0, 0, 0])
    for box, v in ((a, on), (b, off)):
        for s, x, y in v:
            q = box[s]
            q[0], q[1], q[2] = q[0] + 1, q[1] + x, q[2] + y
    both = [s for s in a if s in b]
    n, x, y = (sum(a[s][k] for s in both) for k in (0, 1, 2))
    u, v = (sum(a[s][0] * b[s][k] / b[s][0] for s in both) for k in (1, 2))
    return n, x / y if y else None, u / v if v else None


@check("several formats: Player stories, a figure beside the rest", "pages", "/api/stories")
def two_figures(look, got):
    t = look.t
    if secs := several(look, got, "Form guide"):
        for r in rows(got.get("bat")):
            g = bats(t, r["Player"], secs)
            last = g[-5:]
            look.eq(f"{r['Player']} last five", r["Last 5"], ", ".join(f"{i.runs}{'' if i.out else '*'} {BRIEF.get(i.section, i.section)}" for i in last)) if all(i.section in BRIEF for i in last) else None
            a2(look, f"{r['Player']} average in them", r["Avg last 5"], per(sum(i.runs for i in last), sum(i.out for i in last)))
            # (beside the last five stands what they did before them, each in the competition it was made in: 31 December)
            was = [[i for i in g[:-5] if i.section == z.section] for z in last]
            made, outs = (sum(f(w) / len(w) for w in was if w) for f in (lambda w: sum(i.runs for i in w), lambda w: max(sum(i.out for i in w), 1)))
            a2(look, f"{r['Player']} average before them", r["Avg before"], per(made, outs))
        for r in rows(got.get("bowl")):
            g = balls_(t, r["Player"], secs)
            last = g[-5:]
            a2(look, f"{r['Player']} wickets a spell", r["Wkts/inns last 5"], sum(x[2] for x in last) / len(last))
            was = [w for w in ([x[2] for x in g[:-5] if x[1] == z[1]] for z in last) if w]
            a2(look, f"{r['Player']} wickets before them", r["Wkts/inns before"], per(sum(sum(w) / len(w) for w in was), len(was)))
            a2(look, f"{r['Player']} economy", r["Econ last 5"], per(sum(x[3] for x in last), sum(x[4] for x in last), 6), 2)
    if secs := several(look, got, "After a hundred"):
        for r in rows(got.get("after")):
            g = bats(t, r["Player"], secs)
            nxt = [b for a, b in zip(g, g[1:]) if a.runs >= 100]
            look.eq(f"{r['Player']} hundreds and what came next", (r["Hundreds"], r["Next innings"]), (sum(i.runs >= 100 for i in g), ", ".join(f"{i.runs}{'' if i.out else '*'}" for i in nxt)))
            f = lambda v: [(i.section, i.runs, bool(i.out)) for i in v]      # noqa: E731
            _, a, b = beside(f(nxt), f(g))
            a2(look, f"{r['Player']} average next", r["Avg next innings"], a)
            a2(look, f"{r['Player']} average in the same formats", r["Avg overall"], b)
    if secs := several(look, got, "Win when they fire"):
        for k, part in enumerate(got["parts"]):
            for r in rows(part.get("table")):
                q, yes, no = r["Player"], defaultdict(Counter), defaultdict(Counter)
                n = 0
                for m in t.pick(section=secs):
                    side = team_in(m, q)
                    if side is None or m.no_ball():
                        continue
                    if k == 0:
                        hot = any(b.player == q and b.batted and b.runs >= FIFTY[m.kind] for x in m.listed for b in x.bat)
                    else:
                        hot = any(w.player == q and w.wkts >= HAUL[m.kind] for x in m.inns for w in x.bowl)
                    n += hot
                    (yes if hot else no)[m.section][m.side(side)] += 1
                c = lambda x: x["W"] + x["L"] + x["D"]      # noqa: E731
                w1, n1 = sum(x["W"] for x in yes.values()), sum(c(x) for x in yes.values())
                both = [s for s in yes if c(no[s])]
                e, m_ = sum(c(yes[s]) * no[s]["W"] / c(no[s]) for s in both), sum(c(yes[s]) for s in both)
                look.eq(f"{q} times", r["Times"], n)
                look.text(f"{q} then", r["Win % then"], per(w1, n1, 100), 0, "%")
                look.text(f"{q} otherwise, in the same mix", r["Win % otherwise"], per(e, m_, 100), 0, "%")


@check("several formats: Player stories, the four patterns and big games", "pages", "/api/stories")
def patterns(look, got):
    t = look.t
    tab = got.get("tab")
    secs = several(look, got, tab) if tab in ("Series starters", "Settling in", "Early and late", "Under pressure") else None
    if not secs:
        return
    of, first_of = series_of(t.of or t), {}
    whole = t.of or t
    order: dict = {}
    for s in secs:
        order[s] = sorted({m.season for m in whole.pick(section=s)}, key=lambda y: min(m.date for m in whole.pick(section=s, season=y)))      # noqa: B023
    half = {}
    if tab == "Early and late":
        games = defaultdict(list)
        for m in whole.pick(section=secs):
            if not m.knockout:
                for x in m.teams:
                    games[x, m.section, m.season].append(m)
        for (x, *_), v in games.items():
            for k, m in enumerate(sorted(v, key=lambda m: (m.date, m.id))):
                half[m.id, x] = k < (len(v) + 1) // 2

    def split(who, g, mid, sec, side, season, failed):
        """(the rows it's about, the ones they're set beside)."""
        if tab == "Under pressure":              # after a failure, beside all of them
            return [b for a, b in zip(g, g[1:]) if failed(a)], g
        if tab == "Series starters":
            by = defaultdict(list)
            for x in g:
                by[of[mid(x)]].append(x)
            on, off = [], []
            for v in by.values():
                ids = list(dict.fromkeys(map(mid, v)))
                if len(ids) >= 2:
                    on += [x for x in v if mid(x) == ids[0]]
                    off += [x for x in v if mid(x) != ids[0]]
            return on, off
        if tab == "Settling in":
            on, off = [], []
            for s in secs:
                v = [x for x in g if sec(x) == s]
                # (their first season is the first they were in a side, whether or not they got to bat or bowl)
                was = {m.season for m in whole.pick(section=s) if any(b.player == who for x in m.listed for b in x.bat) or any(w.player == who for x in m.inns for w in x.bowl)}
                first = min(was, key=order[s].index, default=None)
                if first != order[s][0]:
                    a, b = [x for x in v if season(x) == first], [x for x in v if season(x) != first]
                    on, off = on + (a if b else []), off + (b if a else [])
            return on, off
        return [x for x in g if half.get((mid(x), side(x))) is True], [x for x in g if half.get((mid(x), side(x))) is False]
    b = (got.get("bounce") or {}) if tab == "Under pressure" else got
    cols = {"Series starters": ("Avg in a first match", "Avg later"), "Settling in": ("Avg first season", "Avg after"), "Early and late": ("Avg first half", "Avg second half"),
            "Under pressure": ("Avg after a failure", "Avg usually")}[tab]
    for r in rows(b.get("bat")):
        on, off = split(r["Player"], bats(t, r["Player"], secs), lambda i: i.m.id, lambda i: i.section, lambda i: i.team, lambda i: i.season, lambda i: bool(i.out) and i.runs < 10)
        f = lambda v: [(i.section, i.runs, bool(i.out)) for i in v]      # noqa: E731
        n, x, y = beside(f(on), f(off))
        look.eq(f"{r['Player']} {tab}", r["Inns"], n)
        a2(look, f"{r['Player']} {cols[0]}", r[cols[0]], x)
        a2(look, f"{r['Player']} {cols[1]}", r[cols[1]], y)
    for r in rows(b.get("bowl")):
        g = matches_with_the_ball(balls_(t, r["Player"], secs))
        on, off = split(r["Player"], g, lambda q: q[0].id, lambda q: q[1], lambda q: team_in(q[0], r["Player"]), lambda q: q[0].season, lambda q: q[2] == 0)      # noqa: B023
        f = lambda v: [(q[1], q[3], q[2]) for q in v]      # noqa: E731
        n, x, y = beside(f(on), f(off))
        look.eq(f"{r['Player']} {tab} with the ball", r["Mat"], n)
        a2(look, f"{r['Player']} {cols[0]} with the ball", r[cols[0]], x)
        a2(look, f"{r['Player']} {cols[1]} with the ball", r[cols[1]], y)
    del first_of
    if tab == "Under pressure":
        c = got.get("clutch") or {}
        big = {i for s in secs for i in big_ones(t, s)}
        for r in rows(c.get("bat")):
            x, y = NUM(r["Avg then"]), NUM(r["Avg otherwise"])
            on, off = [], []
            for i in bats(t, r["Batter"], secs):
                (on if i.m.id in big or i.kind == "multi" and i.x.no == 4 else off).append((i.section, i.runs, bool(i.out)))
            n, u, v = beside(on, off)
            look.eq(f"{r['Batter']} has as many innings", r["Big-game inns"], n)
            a2(look, f"{r['Batter']} then", r["Avg then"], u, 1)
            a2(look, f"{r['Batter']} otherwise", r["Avg otherwise"], v, 1)
            if x is not None and y:
                look.eq(f"{r['Batter']} lift", abs(as_pct(r["Lift"]) - (x / y - 1) * 100) <= 0.06 / y * (1 + x / y) * 100 + (5.1 if "×" in r["Lift"] else 0.51), True)
        one = got.get("carried") or {}
        for r in rows(one.get("one")):
            look.eq(f"{r['Player']} {r['Runs']} of {r['Team total']}", r["Share"], f"{per(int(str(r['Runs']).rstrip('*')), int(str(r['Team total']).replace(',', '')), 100):.0f}%")


@check("several formats: Player stories, the rarest first", "pages", "/api/stories")
def rare(look, got):
    t = look.t
    if secs := several(look, got, "Heroes in defeat"):
        every = {s: sorted((-(i.runs * 10000 - i.balls) for i in innings(t)[0][s])) for s in secs}
        spell = {s: sorted((-(w.wkts * 1000 - w.runs) for w, _, _ in spells(t)[0][s] if w.balls)) for s in secs}
        from bisect import bisect_right
        for name, tb, pool in (("bat", got.get("bat"), every), ("bowl", got.get("bowl"), spell)):
            last = 0
            for r, mid in zip(rows(tb), (tb or {}).get("links", [])):
                s, m = r["Competition"], t.by_id[mid]
                p = r["Player"]
                if name == "bat":
                    q = re.match(r"(\d+)\*? \((\d+)\)", r["Score"])
                    k = -(int(q[1]) * 10000 - int(q[2]))
                    ok = any(b.player == p and b.batted and (b.runs, b.balls) == (int(q[1]), int(q[2])) for x in m.listed for b in x.bat)
                else:
                    a, b_ = map(int, r["Figures"].split("/"))
                    k, ok = -(a * 1000 - b_), any(w.player == p and (w.wkts, w.runs) == (a, b_) for x in m.inns for w in x.bowl)
                look.eq(f"{p} in {mid}: on the card, in a defeat", (ok, m.side(r["For"])), (True, "L"))
                share = bisect_right(pool[s], k) / len(pool[s])
                look.eq(f"{p} in {mid}: how rare", r["How rare"], f"1 in {max(1, round(1 / share)):,}")
                look.eq(f"{p} in {mid}: the rarest first", share >= last - 1e-12, True)
                last = share
    if secs := several(look, got, "Quirks"):
        by = {}
        for r in rows(got.get("nineties")):
            v = [str(i.runs) for i in bats(t, r["Player"], secs) if i.out and 90 <= i.runs <= 99]
            look.eq(f"{r['Player']} nineties", (r["Times"], r["Scores"]), (len(v), ", ".join(v)))
        for r in rows(got.get("not_outs")):
            v = bats(t, r["Player"], secs)
            look.eq(f"{r['Player']} not outs", (r["Not out"], r["Inns"]), (sum(not i.out for i in v), len(v)))
            look.text(f"{r['Player']} not out share", r["%"], per(sum(not i.out for i in v), len(v), 100), 0, "%")
        del by
    if secs := several(look, got, "Fastest to"):
        for f in got.get("fast") or []:
            q = re.match(r"Fastest to ([\d,]+) (runs|wickets)", f["title"])
            goal, took = int(q[1].replace(",", "")), {}
            here = [f["title"].split(" · ", 1)[1]] if " · " in f["title"] else secs           # (each competition has a list of its own)
            by_match = any("match" in r["Took"] for r in rows(f["table"]))             # (several days a match: counted in matches they played)
            seen = defaultdict(list)
            if by_match:
                for m in t.pick(section=here):
                    if not m.no_ball():
                        for p in {b.player for x in m.listed for b in x.bat} | {w.player for x in m.inns for w in x.bowl}:
                            seen[p].append(sum(b.runs for x in m.listed for b in x.bat if b.player == p and b.batted) if q[2] == "runs" else sum(w.wkts for x in m.inns for w in x.bowl if w.player == p))
            for p in {r["Player"] for r in rows(f["table"])} | set(innings(t)[1] if q[2] == "runs" else spells(t)[1]):
                s = 0
                for n, v in enumerate(seen[p] if by_match else (i.runs for i in bats(t, p, here)) if q[2] == "runs" else (x[2] for x in balls_(t, p, here)), start=1):
                    s += v
                    if s >= goal:
                        took[p] = n
                        break
            look.eq(f"{f['title']}, how many", int(re.match(r"([\d,]+)", f["right"])[1].replace(",", "")), len(took))
            for r in rows(f["table"]):
                n = int(r["Took"].split()[0])
                look.eq(f"{f['title']} {r['Player']}", (n, r["#"]), (took[r["Player"]], 1 + sum(v < took[r["Player"]] for v in took.values())))


@check("several formats: Player stories, pairs", "pages", "/api/stories")
def pairs(look, got):
    t = look.t
    if secs := several(look, got, "Pairs"):
        usual = {}
        for s in secs:
            v = [w for w, _, _ in spells(t)[0][s] if w.balls]
            usual[s] = (sum(w.wkts for w in v), sum(w.balls for w in v))
        for r in rows(got.get("bowl")):
            a, b = two_of(r["Pair"])
            w = runs = balls = n = 0
            due = 0.0
            for m in t.pick(section=secs):
                for x in m.inns:
                    if x.opp != r["Team"]:
                        continue
                    two = [z for z in x.bowl if z.player in (a, b) and z.balls]
                    if len({z.player for z in two}) == 2:
                        n += 1
                        w, runs, balls = w + sum(z.wkts for z in two), runs + sum(z.runs for z in two), balls + sum(z.balls for z in two)
                        due += sum(z.balls for z in two) * usual[m.section][0] / usual[m.section][1]
            look.eq(f"{r['Pair']} together", (r["Inns"], r["Wkts"]), (n, w))
            a2(look, f"{r['Pair']} wickets an innings", r["Wkts/inns"], per(w, n))
            a2(look, f"{r['Pair']} economy", r["Econ"], per(runs, balls, 6), 2)

"""Insights: a side up close (17B, 17D, 19C, 20D, 21H, 22E) and a player up close (23D, 28G, 29D), counted again (see charts.py)."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from charts import check, ordinal, per
from charts_players import PLACE, WALKED, Usual, ave, innings, mean, quarter, said_ave, spells, usual
from truth import BEFORE

WORDS = {"W": ("win", "wins"), "L": ("defeat", "defeats")}


def ones(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def side_of(look, got):
    """(side, competitions, season or "", its matches with a result, the first first) of a side up close."""
    d = got.get("side")
    if look.path != "/api/insights" or got.get("tab") != "A side up close" or not d:
        return None
    secs, season, team = got["ticked"], "" if d["season"] == "all" else d["season"], d["team"]
    if len(secs) > 1 and season:          # (April-to-March years when several are ticked)
        return None
    ms = [m for m in look.t.matches if m.section in secs and team in m.teams and (not season or m.season == season)]
    return d, secs, season, team, [m for m in ms if m.side(team) != "N"]


def runs_of(o: str, least: int) -> list[tuple[str, int, int]]:
    out, i = [], 0
    while i < len(o):
        j = i
        while j < len(o) and o[j] == o[i]:
            j += 1
        if o[i] in "WL" and j - i >= least:
            out.append((o[i], i, j))
        i = j
    return out


@check("17B one result after another", "pages close", "")
def chains(look, got):
    s = side_of(look, got)
    if not s:
        return
    d, secs, season, team, ms = s
    o = "".join(m.side(team) for m in ms)
    all_ = runs_of(o, 2)
    c = d.get("chains")
    look.eq("there are runs", bool(c), bool(all_))
    if not c:
        return
    look.eq("how many runs", c["of"], len(all_))
    keep = sorted(all_, key=lambda r: (r[1] - r[2], -r[1]))[:12]
    for k in "WL":                      # (the longest run of each kind is always there)
        if any(r[0] == k for r in all_) and not any(r[0] == k and r[2] - r[1] == max(x[2] - x[1] for x in all_ if x[0] == k) for r in keep):
            keep.append(max((r for r in all_ if r[0] == k), key=lambda r: (r[2] - r[1], r[1])))         # (of two as long, the later)
    keep = sorted(keep, key=lambda r: r[1])
    look.eq("the runs", [(r["o"], r["n"], [m["id"] for m in r["matches"]]) for r in c["rows"]], [(k, b - a, [m.id for m in ms[a:b]]) for k, a, b in keep])
    look.eq("what ended them", [(r["by"] or {}).get("id") for r in c["rows"]], [ms[b].id if b < len(ms) else None for _, _, b in keep])
    look.eq("who they were against", [[(m["opp"], m["o"], m["date"]) for m in r["matches"]] for r in c["rows"]], [[(m.other(team), k, str(m.date)[:10]) for m in ms[a:b]] for k, a, b in keep])
    say = []
    for k in "WL":
        r = max((x for x in all_ if x[0] == k), key=lambda x: x[2] - x[1], default=None)
        if r:
            longest = [x for x in all_ if x[0] == k and x[2] - x[1] == r[2] - r[1]]
            ends = set()
            for _, a, b in longest:
                end = "it's still going" if b == len(ms) else ("ended by " if k == "W" and o[b] == "L" else "ended against ") + ms[b].other(team)
                ends.add(f"The longest run of {WORDS[k][1]} is {b - a}, " + ("and " if b == len(ms) else "") + end + ".")
            say.append(ends)
    # (of two as long, either may be the one that's said)
    at = c["tell"]
    look.eq("the sentence", all(any(q in at for q in x) for x in say), True)
    look.eq("nothing else in the sentence", at.count("The longest"), len(say))
    top = max(b - a for _, a, b in all_)
    look.eq("the longest", c["best"] in {f"{top} {WORDS[k][1]} in a row" for k, a, b in all_ if b - a == top}, True)


@check("17D what happens next", "pages close", "")
def next_(look, got):
    s = side_of(look, got)
    if not s or not s[0].get("next"):
        return
    d, secs, season, team, ms = s
    o = "".join(m.side(team) for m in ms)
    n = d["next"]
    won, times = {}, {}
    for x in n["sides"]:
        k = x["o"]
        after = [i for i in range(1, len(o)) if o[i - 1] == k]
        same = sum(o[i] == k for i in after)
        clear = sum(BEFORE or o[i] != "T" for i in after)           # (a tie is neither won nor lost)
        look.eq(f"after {k}", (x["n"], x["same"]), (clear, same))
        look.eq(f"after {k} %", x["pct"], per(same, clear, 100), by=0.0051)
        c = Counter(o[i] for i in after)
        look.eq(f"after {k} by result", x["tally"], [c["W"], c["D"] + c["T"], c["L"]])
        last = Counter(min(b - a, 5) for q, a, b in runs_of(o, 1) if q == k)
        look.eq(f"how long the runs of {k} lasted", x["lasted"], [last[j] for j in range(1, 6)])
        look.eq(f"after {k}, each match", sorted(m["id"] for m in x["matches"]), sorted(ms[i].id for i in after) if len(after) <= 30 else [])
        won[k], times[k] = c["W"], clear
    a, b = times["W"], times["L"]
    look.eq("won overall", n["tell"].split(". ")[0].startswith(f"They've won {o.count('W') / max(len(o) - (0 if BEFORE else o.count('T')), 1) * 100:.0f}% of {'all' if BEFORE else 'their'}") if not (a and b) else True, True)
    if a and b:
        p, q = won["W"] / a * 100, won["L"] / b * 100
        look.eq("after a win, after a defeat", n["tell"].startswith(f"After a win they win {p:.0f}% of the time, after a defeat {q:.0f}%."), True)
        m = (won["W"] + won["L"]) / (a + b)
        se = 100 * math.sqrt(m * (1 - m) * (1 / a + 1 / b))
        real = se > 0 and abs(p - q) >= 2 * se
        look.eq("luck or not", ("come in spells" in n["tell"], "bounce back" in n["tell"]), (real and p > q, real and p < q))
    look.eq("the line", n["best"], f"won the next {won['W']} of {ones(a, 'time')} after a win, {won['L']} of {b} after a defeat" if a and b else f"won the next {won['W']} of {ones(a, 'time')} after a win, no game after a defeat yet" if a
            else f"no game after a win yet, won the next {won['L']} of {ones(b, 'time')} after a defeat")


@check("19C one player or the whole team", "pages close", "")
def heroes(look, got):
    s = side_of(look, got)
    if not s:
        return
    from truth import award
    d, secs, season, team, ms = s
    wins = [m for m in ms if m.side(team) == "W"]
    by = Counter(a[1] for a in map(award, wins) if a and a[0] == team)
    h = d.get("heroes")
    look.eq("there's something to share", bool(h), bool(by) and len(wins) >= 2)
    if not h:
        return
    n = sum(by.values())
    look.eq("wins", (h["wins"], h["others"], h["heroes"]), (len(wins), len(wins) - n, len(by)))
    rank = sorted(by, key=lambda p: (-by[p], p))
    look.eq("who", [(p["player"], p["n"]) for p in h["players"]], [(p, by[p]) for p in rank[:10]])
    look.eq("and the rest", (h["more"], h["rest"]), (max(0, len(by) - 10), sum(by[p] for p in rank[10:])))
    look.eq("how shared", h["even"], sum(1 for i, a in enumerate(rank) for b in rank[:i] for _ in range(by[a] * by[b])) / (n * (n - 1) / 2) if n > 1 else 0.0, by=0.0051)
    look.eq("the most by one", h["top"], per(by[rank[0]], len(wins), 100), by=0.0051)


# ------------------------------------------------------------------ the rating, match by match, as the Team ratings page says it's done
SIZE = {"t20": 25, "one": 60, "multi": 130}
QUOTA = {"ODI": 300, "List A": 300, "T20": 120, "T20I": 120, "The Hundred": 100, "Hundred": 100, "100-ball": 100}


def rated(t, section: str) -> list[tuple]:
    """[(match, {side: its rating after it})]."""
    if not hasattr(t, "_rated"):
        t._rated = {}
    if section not in t._rated:
        r, n, out = defaultdict(lambda: 1500.0), Counter(), []
        for m in sorted(t.pick(section=section), key=lambda m: (m.date, m.id)):
            if m.how == "no result":
                continue
            a, b = m.home, m.away
            s = 0.5 if m.how != "win" else 1.0 if m.winner == a else 0.0
            size = 0.0
            if m.how == "win":
                if m.innings_win:
                    size = 2.0
                elif m.by == "runs":
                    size = m.margin / SIZE[m.kind]
                elif m.kind != "multi" and not m.rain and m.format in QUOTA:
                    size = m.margin / 10 + 4 * max(0, QUOTA[m.format] - m.inns[-1].balls) / QUOTA[m.format]
                else:
                    size = m.margin / 6
                size = max(0.0, min(size, 2.0))
            fresh = max(0.0, 1 - min(n[a], n[b]) / 20)
            k = (32 if m.knockout else 20) * (1 + 0.7 * (size - 0.6)) * (1 + fresh)
            d = k * (s - 1 / (1 + 10 ** ((r[b] - r[a]) / 400)))
            r[a], r[b] = r[a] + d, r[b] - d
            n[a], n[b] = n[a] + 1, n[b] + 1
            out.append((m, a, r[a], b, r[b]))
        t._rated[section] = out
    return t._rated[section]


def table_at(t, section: str, day=None) -> list[tuple[str, float]]:
    r = {}
    for m, a, x, b, y in rated(t, section):
        if day is None or m.date <= day:
            r[a], r[b] = x, y
    return sorted(r.items(), key=lambda q: (-round(q[1], 6), q[0]))         # (level: by name)


@check("20D the place season by season", "pages close", "")
def places(look, got):
    d = got.get("side")
    if look.path != "/api/insights" or got.get("tab") != "A side up close" or not d or not d.get("places"):
        return
    team = d["team"]
    for c in d["places"]["cards"]:
        sec = c["section"]
        end = {}
        for m in look.t.pick(section=sec):
            end[m.season] = max(end.get(m.season, m.date), m.date)
        ends = sorted(end, key=lambda s: end[s])
        look.eq(f"{sec} the seasons", [r["season"] for r in c["rows"]], ends)
        for r in c["rows"]:
            tab = table_at(look.t, sec, None if r["season"] == ends[-1] else end[r["season"]])
            names = [n for n, _ in tab]
            look.eq(f"{sec} after {r['season']}", (r["place"], r["of"]), (names.index(team) + 1 if team in names else None, len(names)))
        tab = table_at(look.t, sec)
        names = [n for n, _ in tab]
        k = names.index(team)
        look.eq(f"{sec} now", (c["place"], c["of"]), (k + 1, len(tab)))
        for w, j in (("above", k - 1), ("below", k + 1)):
            want = None if not 0 <= j < len(tab) else dict(team=names[j], points=abs(round(tab[j][1]) - round(tab[k][1])))
            look.eq(f"{sec} {w}", c[w], want)
        first = [r["season"] for r in c["rows"] if r["place"] == 1]
        if len(d["places"]["cards"]) <= 4:
            look.eq(f"{sec} the sentence", (f"number one after" in d["places"]["tell"].split(sec + ": ")[1].split(";")[0], f"{ordinal(k + 1)} now" in d["places"]["tell"]), (bool(first), True))


@check("21H this season and last", "pages close", "")
def pairs(look, got):
    d = got.get("side")
    if look.path != "/api/insights" or got.get("tab") != "A side up close" or not d or not d.get("pairs") or len(got["ticked"]) > 1:
        return
    p, team, sec = d["pairs"], d["team"], got["ticked"][0]
    seasons = sorted({m.season for m in look.t.pick(section=sec, team=team) if True}, key=lambda s: max(m.date for m in look.t.pick(section=sec, season=s)), reverse=True)
    at = seasons.index(p["now"]) + 1
    if not look.eq("the season before", p["before"], seasons[at] if at < len(seasons) else None):
        return
    for part in p["parts"]:
        tot = {p["now"]: defaultdict(lambda: [0, 0]), p["before"]: defaultdict(lambda: [0, 0])}
        rows = [(i.p, i.runs, i.season, i.team) for i in innings(look.t)[0][sec]] if part["what"] == "runs" else [(w.player, w.wkts, m.season, w.team) for w, m, _ in spells(look.t)[0][sec]]
        for who, v, s, tm in rows:
            if tm == team and s in tot:
                tot[s][who][0] += v
                tot[s][who][1] += 1
        now, was = tot[p["now"]], tot[p["before"]]
        for r in part["rows"]:
            q = r["player"]
            look.eq(f"{q} {part['what']}", (r["now"], r["innings"], r["before"], r["innings_before"]), (*now[q], *was.get(q, [0, 0])))
            look.eq(f"{q} the change", (r["change"], r["new"]), (now[q][0] - was.get(q, [0, 0])[0], q not in was))
        if not BEFORE and (g := re.search(r"(?:^|; )([^;]+?) took the biggest step up with the " + ("bat" if part["what"] == "runs" else "ball"), p["tell"], re.I)):
            up = {q["player"]: q["change"] for q in part["rows"] if q["innings_before"] and q["now"] / q["innings"] > q["before"] / q["innings_before"]}
            look.eq(f"the biggest step up, {part['what']}", up.get(g[1]), max(up.values(), default=None))
        vals = [r["now"] for r in part["rows"]]
        look.eq(f"the most {part['what']} first", vals, sorted(vals, reverse=True))
        # nobody with more is left out, unless they're there for the other job (a bowler's runs, a batter's wickets)
        low = min(vals, default=0) if len(vals) == 6 else -1
        left = [q for q, v in now.items() if v[0] > low and q not in {r["player"] for r in part["rows"]}]
        from ccstats import whatfor
        job = whatfor.jobs(look.t.career, [sec])
        look.eq(f"nobody with more {part['what']} is left out", [q for q in left if job.get(q) in (("bat" if part["what"] == "runs" else "bowl"), "both")], [])


@check("22E the eleven steps", "pages close", "")
def steps(look, got):
    s = side_of(look, got)
    if not s or not s[0].get("steps"):
        return
    d, secs, season, team, _ = s
    st = d["steps"]
    own, usual_, w, avg, due, outs = Counter(), defaultdict(float), 0.0, Counter(), defaultdict(float), Counter()
    n, played = Counter(), set()            # (played: the ticked competitions they have batted in)
    for sec in secs:
        by = defaultdict(Counter)
        every, gone = Counter(), Counter()
        for i in innings(look.t)[0][sec]:
            if season and i.season != season or not 1 <= i.pos <= 11:
                continue
            by[i.team][i.pos] += i.runs
            every[i.pos] += i.runs
            gone[i.pos] += i.out
            if i.team == team:
                played.add(sec)
                own[i.pos] += i.runs
                outs[i.pos] += i.out
                n[i.pos] += 1
        if team not in by:
            continue
        made = sum(by[team].values())
        full = {t: sum(v.values()) for t, v in by.items() if sum(v.values()) > 0}
        for p in range(1, 12):
            usual_[p] += made * 100 * sum(by[t][p] / full[t] for t in full) / len(full)
        w += made
        mine = Counter(i.pos for i in innings(look.t)[0][sec] if i.team == team and i.out and (not season or i.season == season))
        for p in range(1, 12):
            if gone[p]:
                due[p] += mine[p] * every[p] / gone[p]
    total = sum(own.values())
    for r in st["rows"]:
        p = r["position"]
        look.eq(f"no. {p} share", r["share"], 100 * own[p] / total, by=0.0051)
        look.eq(f"no. {p} usual", r["usual"], usual_[p] / w, by=0.0051)
        look.eq(f"no. {p} innings", r["innings"], n[p])
        if len(played) == 1:
            look.text(f"no. {p} average", r["says"].replace("avg ", ""), per(own[p], outs[p]), 0)
        else:
            look.text(f"no. {p} of the usual", r["says"].replace(" of usual", ""), per(own[p], due[p], 100) if due[p] else None, 0, "%")
    for g in st["groups"]:
        ps = range(g["start"], g["end"] + 1)
        look.eq(g["name"], (g["share"], g["usual"]), (sum(100 * own[p] / total for p in ps), sum(usual_[p] / w for p in ps)) if abs(g["share"] - sum(100 * own[p] / total for p in ps)) > 0.0051 or abs(g["usual"] - sum(usual_[p] / w for p in ps)) > 0.0051 else (g["share"], g["usual"]))
    look.eq("every run is on a step", sum(r["share"] for r in st["rows"]), 100, by=0.06)


# ------------------------------------------------------------------ a player up close
def up_close(look, got):
    d = got.get("up")
    if look.path != "/api/insights" or got.get("tab") != "A player up close" or not d or not d.get("player"):
        return None
    secs = got["ticked"]
    return d, secs, d["player"], [i for i in innings(look.t)[1].get(d["player"], []) if i.section in secs]


STAGE = {"multi": (10, 50), "one": (10, 50), "t20": (10, 30)}


def stage(i) -> int:
    return sum(i.runs >= x for x in STAGE[i.kind])


@check("23D the bowler's plan", "pages close", "")
def plan(look, got):
    u = up_close(look, got)
    if not u or not u[0].get("plan"):
        return
    d, secs, who, mine = u
    t = look.t
    if not hasattr(t, "_stage"):
        t._stage = {}
    for s in secs:
        if s in t._stage:
            continue
        every = innings(t)[0][s]
        past = [Usual(every, PLACE, lambda r, k=k: stage(r) > k, lambda r, k=k: stage(r) >= k, 40) for k in range(3)]
        tot, way = Counter(), Counter()
        for r in every:
            if r.out and r.pos <= 7:
                tot[stage(r)] += 1
                way[stage(r), r.way] += 1
        t._stage[s] = past, tot, way
    for k, c in enumerate(d["plan"]["cards"]):
        there, gone = [i for i in mine if stage(i) >= k], [i for i in mine if stage(i) == k and i.out]
        look.eq(f"{c['name']} reached, out", (c["reached"], c["out"]), (len(there), len(gone)))
        look.eq(f"{c['name']} past", c["past"], per(sum(stage(i) > k for i in there), len(there)), by=0.0051)
        look.eq(f"{c['name']} past, usually", c["past_usual"], mean(t._stage[i.section][0][k](i) for i in there), by=0.0051)
        ways = Counter(i.way for i in gone)
        got_ = []
        for w in ("caught", "bowled", "lbw", "run out", "stumped"):
            us = mean((t._stage[i.section][2][k, w] / t._stage[i.section][1][k] if t._stage[i.section][1][k] >= 20 else None) for i in gone)
            if us is not None:
                n = len(gone)
                got_.append((w, ways[w], ways[w] / n, us, (ways[w] / n - us) / math.sqrt(max(us * (1 - us), 0.01) / n)))
        w = c["way"]
        if w is None:
            look.eq(f"{c['name']} no way in", max((x[1] for x in got_), default=0) == 0 or not any(x[1] and x[2] >= 0.1 for x in got_), True)
            continue
        x = next(q for q in got_ if q[0] == w["way"])
        look.eq(f"{c['name']} the way in", w["n"], x[1])
        look.eq(f"{c['name']} the way in %", w["share"], 100 * x[2], by=0.006)
        look.eq(f"{c['name']} the way in, usually", w["usual"], 100 * x[3], by=0.006)
        look.eq(f"{c['name']} more than luck", w["real"], x[1] >= 3 and x[4] >= 2)
        sure = [q for q in got_ if q[1] >= 3 and q[4] >= 2]
        pool = sure or [q for q in got_ if q[1] and q[2] >= 0.1] or got_
        look.eq(f"{c['name']} it's the most surprising one", x[4] >= max(q[4] for q in pool) - 1e-9, True)


@check("28G every situation in every format", "pages close", "")
def situations(look, got):
    u = up_close(look, got)
    if not u or not u[0].get("situations"):
        return
    d, secs, who, mine = u
    for r in d["situations"]["rows"]:
        s = r["section"]
        g = [i for i in mine if i.section == s]
        for i in innings(look.t)[0][s]:
            quarter(look.t, i)
        f = lambda i: usual(look.t, i.section, "28", WALKED, lambda r: r.runs, lambda r: r.out, 15)(i)      # noqa: E731
        for c, qs in zip(r["cells"], ((0,), (1, 2), (3,))):
            h = [i for i in g if i.q in qs]
            look.eq(f"{s} {c['name']}", c["n"], len(h))
            look.eq(f"{s} {c['name']} average", c["average"], ave(h), by=0.0051)
            parts = [(mean(f(i) for i in h if i.q == q), sum(i.q == q for i in h)) for q in qs]
            parts = [(a, n) for a, n in parts if a is not None and n]
            us = sum(a * n for a, n in parts) / sum(n for _, n in parts) if parts else None
            look.eq(f"{s} {c['name']} usual", c["usual"], us, by=0.0051)
            o = sum(i.out for i in h)
            look.eq(f"{s} {c['name']} enough to say", c["least"], us / math.sqrt(o) if us is not None and o else None, by=0.0051)


@check("29D the wheel of opponents", "pages close", "")
def wheel(look, got):
    u = up_close(look, got)
    if not u or not u[0].get("against"):
        return
    d, secs, who, mine = u
    a = d["against"]
    own = {s: ave([i for i in mine if i.section == s]) for s in secs}
    whole = sum(i.runs for i in mine) / max(sum(i.out for i in mine), 1)
    look.eq("their own", a["own"], said_ave(mine), by=0.0051)
    look.eq("the sides", sorted(r["team"] for r in a["rows"]), sorted({i.opp for i in mine}))
    for r in a["rows"]:
        g = [i for i in mine if i.opp == r["team"]]
        outs = [i for i in g if i.out]
        look.eq(r["team"], (r["innings"], r["runs"], r["outs"], r["hundreds"], r["fifties"], r["high"]),
                (len(g), sum(i.runs for i in g), len(outs), sum(i.runs >= 100 for i in g), sum(50 <= i.runs < 100 for i in g), max(i.runs for i in g)))
        us = mean((own[i.section] if own[i.section] is not None else whole) for i in (outs or g))
        look.eq(r["team"] + " average", r["average"], ave(g), by=0.0051)
        look.eq(r["team"] + " ratio", r["ratio"], None if ave(g) is None or not us else ave(g) / us, by=0.0051)

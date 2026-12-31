"""The toss, and who they beat, counted again (see charts.py): win the toss, bat or bowl (80A), you and the usual side (80D), giants, equals and small fry (79C), did they do what they should (79B)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import timedelta

from beforehand import Before, chance, clip
from charts import check
from charts_analytics import on
from charts_close import rated
from charts_insights import one_of

NEAR, APART, FEW = 60, 10, 5


def pc(c: Counter) -> float | None:
    n = c["W"] + c["L"] + c["D"]
    return c["W"] / n * 100 if n else None


def each_way(ms, team=None) -> tuple[Counter, Counter]:
    """How the matches went for the side batting first and the side batting second: `team`'s own, or everybody's."""
    out = Counter(), Counter()
    for m in ms:
        if not m.inns:
            continue
        first = m.inns[0].team
        for k, q in enumerate((first, m.other(first))):
            if team in (None, q):
                out[k][m.side(q)] += 1
    return out


def ended(m, team: str) -> str:
    """How it ended for one side, from the card's own line: "by 23 runs"."""
    line = re.sub(r"\s+", " ", m.result).replace(" (DLS)", "")
    return line.split(" won ", 1)[1] if m.side(team) in ("W", "L") and " won " in line else {"W": "won", "L": "lost", "T": "tied", "D": "drawn"}.get(m.side(team), "no result")


def told(look, m, how: str) -> str:
    """The page's words without what it adds itself: how a tie was settled, and "(DLS)" (the card's own line hasn't it) after a match the rain got into."""
    if "(DLS)" in how:
        look.eq(f"{m.id}: DLS only after rain", bool(m.rain), True)
    return how.split(",")[0].replace(" (DLS)", "")


def newest_first(t, ms) -> list:
    if not hasattr(t, "_order"):
        from ccstats.records import by_played
        t._order = {i: k for k, i in enumerate(by_played(t.career, t.career.matches).match_id)}
    return sorted(ms, key=lambda m: -t._order[m.id])


def said_toss(first: tuple, second: tuple) -> tuple[str, str]:
    (a, n), (b, k) = first, second
    if not n or not k:
        return "Too few to say", ""
    p, q = a / n * 100, b / k * 100
    if abs(p - q) < APART:
        return "Either", ""
    luck = 50 * (1 / n + 1 / k) ** .5
    how = "only a lean" if min(n, k) < FEW or abs(p - q) < 1.3 * luck else "a slight edge" if abs(p - q) < 2 * luck else "a clear difference"
    return ("Bat first" if p > q else "Bowl first"), how


@check("win the toss: bat or bowl", "pages", "/api/insights")
def rings(look, got):
    sec, d, t = one_of(look, got, "Score to aim for", "/api/insights"), got.get("rings"), look.t
    if not sec or not d:
        return
    team, ms = got["team"], [m for m in t.pick(section=sec) if m.how != "no result" and m.inns]
    look.eq("whose", d["who"], team)
    own, every = each_way(ms, team), each_way(ms)
    multi = ms[0].kind == "multi"
    for k, h in enumerate(d["halves"]):
        c, name = own[k], h["name"]
        n = c["W"] + c["L"] + c["D"]
        look.eq(f"{name}: matches", (h["n"], h["record"]), (n, f"{c['W']}–{c['D']}–{c['L']}" if multi or c["D"] else f"{c['W']}–{c['L']}"))
        look.eq(f"{name}: won, %", h["pct"], pc(c), by=0.051)
        look.eq(f"{name}: the usual side", h["usual"], pc(every[k]), by=0.051)
        mine = newest_first(t, [m for m in ms if team in m.teams and (m.inns[0].team == team) == (k == 0)])
        look.eq(f"{name}: every match, the latest first", [r["id"] for r in h["rows"]], [m.id for m in mine])
        for r, m in zip(h["rows"], mine):
            total = m.inns[0].runs + (k == 1 and not multi and not m.rain)
            look.eq(f"{m.id}: side, day, how it went, the total", (r["opp"], r["date"], r["o"], r["total"]), (m.other(team), f"{m.date:%Y-%m-%d}", m.side(team), total))
            w = ended(m, team)
            look.eq(f"{m.id}: in words", told(look, m, r["how"]), ("won " if m.side(team) == "W" else "lost ") + w if w.startswith("by ") else w)
        facts = {f["label"]: f["score"] for f in h["facts"]}
        dry = [m for m in mine if not m.rain and m.how != "no result"]
        for label, how, top in ((("Lowest total defended", "W", min), ("Highest total they lost with", "L", max)) if k == 0 else (("Highest total chased down", "W", max), ("Lowest total they failed to chase", "L", min))):
            v = [m.inns[0].runs for m in dry if m.side(team) == how]
            look.eq(label, facts.get(label), top(v) if v and not multi else None)
    do, how = said_toss(*((c["W"], c["W"] + c["L"] + c["D"]) for c in own))
    look.eq("what to do", (d["tell"].startswith(do), "if anything" in d["tell"]), (True, how == "only a lean"))
    u, w = pc(every[0]), pc(every[1])
    if u is not None and w is not None:
        look.eq("the usual side", ("as well either way" in d["tell"], "usual side does better batting first" in d["tell"]), (round(u) == round(w), round(u) > round(w)))


@check("you and the usual side", "pages", "/api/analytics")
def beside(look, got):
    secs, d, t = on(look, got, "Bat or bowl first?"), got.get("beside"), look.t
    if not secs or not d:
        return
    team, parts = d["team"], []
    for s in secs:
        ms = [m for m in t.pick(section=s) if m.how != "no result" and m.inns]
        a, b = each_way(ms, team), each_way(ms)
        if any(pc(c) is not None for c in a):
            parts.append((a, b))
    everyone = {q for s in secs for m in t.pick(section=s) if m.inns for q in m.teams}
    look.eq("the sides to pick from", set(d["teams"]) <= everyone and team in d["teams"], True)
    tally = lambda c: c["W"] + c["L"] + c["D"]          # noqa: E731
    for k, h in enumerate(d["halves"]):
        look.eq(f"{h['name']}: won, and of how many", (h["won"], h["of"]), (sum(a[k]["W"] for a, _ in parts), sum(tally(a[k]) for a, _ in parts)))
        look.eq(f"{h['name']}: %", h["pct"], h["won"] / h["of"] * 100 if h["of"] else None, by=0.051)
        pairs = [(pc(b[k]), tally(a[k]) if len(parts) > 1 else 1) for a, b in parts]
        n = sum(w for v, w in pairs if v is not None)
        look.eq(f"{h['name']}: the usual side", h["usual"], sum(v * w for v, w in pairs if v is not None) / n if n else None, by=0.051)
    do, how = said_toss(*((h["won"], h["of"]) for h in d["halves"]))
    look.eq("what to do at the toss, and how sure", (d["verdict"]["do"], d["verdict"]["sure"].split(":")[0] if how else ""), (do, how))


@check("giants, equals and small fry", "pages", "/api/insights")
def groups(look, got):
    sec, d, t = one_of(look, got, "Score to aim for", "/api/insights"), got.get("groups"), look.t
    if not sec or not d:
        return
    team, now, want = got["team"], defaultdict(lambda: 1500.0), defaultdict(list)
    gaps = {}
    for m, a, x, b, y in rated(t, sec):
        if team in (a, b):
            gaps[m.id] = round(now[b if a == team else a]) - round(now[team])
        now[a], now[b] = x, y
    for m in newest_first(t, [m for m in t.pick(section=sec, team=team) if m.id in gaps]):
        want["strong" if gaps[m.id] > 0 else "weak" if gaps[m.id] < -NEAR else "even"].append(m)
    drawn = any(m.side(team) == "D" for ms in want.values() for m in ms)
    for g in d["groups"]:
        ms = want[g["key"]]
        c = Counter(m.side(team) for m in ms)
        near = any(abs(r["gap"] - e) <= 1 for r in g["rows"] for e in (0, -NEAR))          # (a rating within a hair of a half may be rounded either way)
        if not near or [r["id"] for r in g["rows"]] == [m.id for m in ms]:
            look.eq(f"{g['name']}: every match, the latest first", [r["id"] for r in g["rows"]], [m.id for m in ms])
            look.eq(f"{g['name']}: won, lost, drawn", (g["won"], g["lost"], g["drawn"], g["n"]), (c["W"], c["L"], c["D"], len(ms)))
            look.eq(f"{g['name']}: the record", g["record"], "–" if not ms else f"{c['W']}–{c['D']}–{c['L']}" if drawn else f"{c['W']}–{c['L']}")
        for r in g["rows"]:
            m = t.by_id[r["id"]]
            look.eq(f"{r['id']}: how far apart", r["gap"], gaps[r["id"]], by=1.01)
            look.eq(f"{r['id']}: side, how it went", (r["opp"], r["o"], told(look, m, r["how"])), (m.other(team), m.side(team), ended(m, team)))
        if g["n"]:
            n = c["W"] + c["L"] + c["D"]          # (a tie and a match without a result are in no win figure)
            look.eq(f"{g['name']}: said", f"{g['won']} of {n} against " in d["tell"], n > 0) if g["n"] == len(ms) else None


@check("did they do what they should", "pages", "/api/rankings")
def should(look, got):
    d, t = got.get("should"), look.t
    if not d or got.get("tab") != "Team ratings":
        return
    sec, team = got["ticked"][0], got["team"]
    if not hasattr(t, "_before"):
        t._before = Before(t)
    b, day = t._before, timedelta(days=1)
    n = drew = 0
    formats, newest, want = set(), None, {}
    for g in b.games[sec]:
        m = g["m"]
        if m.how == "no result":
            continue
        if team in m.teams:
            until = m.date - day
            k = b.trust(sec, until)
            p = chance(g["gap"], b.scale(sec, until))
            for x in ("form", "met", "ground"):
                p = clip(p + g[x] * k[x], .03, .97)
            dr = 0.0
            if m.kind == "multi" and n:
                every = [x for x in t.matches if x.format in formats and x.how != "no result" and x.date <= newest]
                dr = (drew + 20 * (sum(x.how == "draw" for x in every) + 1) / (len(every) + 10)) / (n + 20)
            want[m.id] = ((p if g["a"] == team else 1 - p) * (1 - dr) * 100, dr * 100)
        n, drew, newest = n + 1, drew + (m.how == "draw"), m.date
        formats.add(m.format)
    ms = newest_first(t, [t.by_id[i] for i in want])
    look.eq("every match, the latest first", [r["id"] for r in d["rows"]], [m.id for m in ms])
    for r, m in zip(d["rows"], ms):
        w, dr = want[m.id]
        look.eq(f"{m.id}: the chance before it", r["win"], w, by=0.06)
        look.eq(f"{m.id}: the chance of a draw", r["draw"], dr, by=0.06)
        look.eq(f"{m.id}: side, day, how it went", (r["opp"], r["date"], r["o"], told(look, m, r["how"])), (m.other(team), f"{m.date:%Y-%m-%d}", m.side(team), ended(m, team)))
        lose = 100 - w - dr
        if abs(abs(w - lose) - 15) > 1.1:        # (a favourite is fifteen points ahead before the match, 31 December)
            look.eq(f"{m.id}: a let-down or a good one", r["tag"], "a let-down" if w - lose > 15 and r["o"] == "L" else "a good one" if lose - w > 15 and r["o"] == "W" else "")
    look.eq("the wins to expect", float(d["due"]), sum(w for w, _ in want.values()) / 100, by=0.056)
    look.eq("the wins", d["won"], sum(m.side(team) == "W" for m in ms))
    if best := re.match(r"(\d+)% v ", d["best"]):
        look.eq("the least likely win", int(best[1]), min(want[m.id][0] for m in ms if m.side(team) == "W"), by=0.56)

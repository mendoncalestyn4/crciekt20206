"""Season, Fixtures and Review counted again (see charts.py): every side's runs and wickets this season, every series, the World Test Championship table, the season's story and its poster, and
the year in review."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime

from charts import check, on_top, per
from charts_myteam import year
from charts_story import points, sides


def april(t) -> dict:
    """{match: the April-to-March year it counts in}, a series or a tournament whole (by its middle match, everybody's matches of it)."""
    if not hasattr(t, "_april"):
        sid = dict(zip(t.career.matches.match_id.astype(str), t.career.matches.series_id.fillna("")))
        by = defaultdict(list)
        for m in t.matches:
            by[("s", sid[m.id]) if sid[m.id] else ("e", m.event, m.season)].append(m)
        t._april = {m.id: year(sorted(x.date for x in g)[len(g) // 2]) for g in by.values() for m in g}
        t._sid = sid
    return t._april


@check("Season: every side's runs and wickets", "pages", "/api/season")
def ranks(look, got):
    r = got.get("ranks")
    if look.path != "/api/season" or not r or not r.get("rows"):
        return
    y, t, team = int(r["season"][:4]), look.t, got["team"]
    of = april(t)
    for x in r["rows"]:
        runs, w, n, who = Counter(), Counter(), Counter(), set()
        for m in t.pick(section=x["section"]):
            if of[m.id] != y:
                continue
            who |= set(m.teams)
            for s in m.teams:
                n[s] += 1
            for i in m.inns:
                runs[i.team] += sum(b.runs for b in i.bat if b.batted)
                w[i.opp] += i.wkts
        look.eq(f"{x['section']}", (x["teams"], x["matches"], x["runs"], x["wickets"]), (len(who), n[team], runs[team], w[team]))
        look.eq(f"{x['section']} places", (x["runs_rank"], x["wickets_rank"]), (1 + sum(runs[s] > runs[team] for s in who), 1 + sum(w[s] > w[team] for s in who)))
        look.eq(f"{x['section']} the best", (runs[x["runs_top"]], w[x["wickets_top"]]), (max(runs[s] for s in who), max(w[s] for s in who)))


@check("Season: every series", "pages", "/api/season")
def done(look, got):
    if look.path != "/api/season" or not (got.get("series") or {}).get("done"):
        return
    d = got["series"]["done"]
    t, team = look.t, got["team"]
    april(t)
    by = defaultdict(list)
    for m in t.matches:
        if t._sid[m.id] and (team in m.teams or team == "All teams"):
            by[t._sid[m.id]].append(m)
    start = {}
    for g in by.values():
        start[f"{(min(m.date for m in g)).day} {min(m.date for m in g):%b %Y}", frozenset(g[0].teams), g[0].section] = g
    for r in d["rows"]:
        a, b = r[2].split(" v ")
        g = start.get((r[0], frozenset((a, b)), r[1]))
        if g is None:
            look.eq(f"{r[0]} {r[2]}", "a series", None)
            continue
        c = Counter(m.winner or m.tiebreak for m in g)
        q = re.match(r"(.+?) (\d+)–(\d+) (.+?)(?: \(|$)", r[3])
        look.eq(f"{r[0]} {r[2]} score", (int(q[2]), int(q[3])), (c[q[1]], c[q[4]]))
        top = "" if c[a] == c[b] else max((a, b), key=lambda s: c[s])
        look.eq(f"{r[0]} {r[2]} result", r[4], f"{top} won the series" if top else "Series drawn")
        runs, wk = Counter(), Counter()
        for m in g:
            for x in m.listed:
                for p in x.bat:
                    runs[p.player] += p.runs if p.batted else 0
                for z in x.bowl:
                    wk[z.player] += z.wkts
        for col, k in ((5, runs), (6, wk)):
            q = re.match(r"(.+) \(([\d,]+)\)$", r[col])
            if q:
                look.eq(f"{r[0]} {r[2]} {'runs' if col == 5 else 'wickets'}", (int(q[2].replace(",", "")), q[1]), (max(k.values()), on_top(p for p, v in k.items() if v == max(k.values()))))


@check("Fixtures: the World Test Championship", "pages", "/api/fixtures")
def wtc(look, got):
    b = got.get("body")
    if look.path != "/api/fixtures" or got.get("tab") != "WTC race" or not b or not b.get("table"):
        return
    a = re.search(r"(\d{4})–(\d\d)", b["title"])
    lo, hi = datetime(int(a[1]), 6, 1), datetime(int(a[1]) + 2, 6, 1)
    c = defaultdict(Counter)
    nine = {r[1] for r in b["table"]["rows"]}         # (its nine sides: a Test against Afghanistan, Ireland or Zimbabwe isn't one of the championship's)
    real = {"Australia", "Bangladesh", "England", "India", "New Zealand", "Pakistan", "South Africa", "Sri Lanka", "West Indies"}
    look.eq("its sides", nine, {x for m in look.t.pick(section="Tests") if set(m.teams) <= real and lo <= m.date < hi and not m.knockout for x in m.teams})
    for m in look.t.pick(section="Tests"):
        if lo <= m.date < hi and not m.knockout and "Final" not in str(m.stage) and not m.no_ball() and set(m.teams) <= nine:
            for s in m.teams:
                c[s][m.side(s)] += 1
    num = lambda v: float(str(v).replace(",", ""))      # noqa: E731
    pts = {s: 12 * x["W"] + 4 * x["D"] + 6 * x["T"] for s, x in c.items()}
    rows = b["table"]["rows"]
    col = {n: i for i, n in enumerate(b["table"]["cols"])}
    look.eq("the sides", {r[1] for r in rows} <= set(c), True)
    for r in rows:
        s = r[1]
        n = sum(c[s][k] for k in "WLDT")
        look.eq(s, tuple(num(r[col[k]]) for k in ("P", "W", "L", "D", "Pts")), (n, c[s]["W"], c[s]["L"], c[s]["D"], pts[s]))
        look.eq(f"{s} PCT", num(r[col["PCT %"]]), per(pts[s], 12 * n, 100), by=0.051)
    look.eq("in order", [num(r[col["PCT %"]]) for r in rows], sorted((num(r[col["PCT %"]]) for r in rows), reverse=True))


def scope(t, w: dict) -> list:
    return [m for m in t.pick(section=w["section"], season=w["season"], team=w["team"])]


@check("Review: the season's story", "comps pages", "/api/review")
def wrapped(look, got):
    w = (got.get("wrapped") or {}).get("wrapped")
    if look.path != "/api/review" or not w or w.get("none") or w.get("view") or len(w["ticked"]) != 1:
        return
    t, team = look.t, w["team"]
    ms = scope(t, w)
    c = Counter(m.side(team) for m in ms)
    runs, wk, inn, worth_ = defaultdict(list), defaultdict(list), [], Counter()
    for m in ms:
        for (s, p), v in points(t, w["section"]).get(m.id, {}).items():
            if s == team:
                worth_[p] += v
        for x in m.inns:
            if x.team == team:
                inn.append(x)
                for b in x.bat:
                    if b.batted:
                        runs[b.player].append(b)
            else:
                for z in x.bowl:
                    if z.balls:
                        wk[z.player].append(z)
    p = w["poster"]
    r = p["record"]
    look.eq("the record", (r["played"], r["won"], r["lost"], r["drawn"], r["tied"], r["no_result"]), (len(ms), c["W"], c["L"], c["D"], c["T"], c["N"]))
    s = {x["key"]: x for x in w["slides"]}
    look.eq("played", int(s["record"]["big"]), len(ms))
    tot = {q: sum(b.runs for b in v) for q, v in runs.items()}
    k = {q: sum(z.wkts for z in v) for q, v in wk.items()}
    if "runs" in s:
        q = s["runs"]["head"]
        look.eq("most runs", (int(s["runs"]["big"].replace(",", "")), tot.get(q)), (max(tot.values()), max(tot.values())))
        look.eq("their innings", s["runs"]["lines"][0].split(" innings")[0], str(len(runs[q])))
    if "wickets" in s:
        q = s["wickets"]["head"]
        look.eq("most wickets", (int(s["wickets"]["big"]), k.get(q)), (max(k.values()), max(k.values())))
    q = p["star"]["player"] if p.get("star") else None
    if q:
        look.eq("the player of the season", round(worth_[q], 3), round(max(worth_.values()), 3))
        look.eq("their points", int(re.match(r"([\d,]+)", p["star"]["points"])[1].replace(",", "")), worth_[q], by=0.5 + 1e-6)
    look.eq("the matches", [x["id"] for x in p["matches"]], [m.id for m in ms])


@check("Review: the year", "comps pages", "/api/review")
def the_year(look, got):
    y = (got.get("year") or {}).get("year")
    if look.path != "/api/review" or not y or not y.get("counts"):
        return
    t, s = look.t, got["season"]
    for x in y["counts"]:
        look.eq(f"{x['label']} played", x["value"], sum(1 for _ in t.pick(section=x["label"], season=s)))
    for f in y["formats"]:
        sec = {"Test": "Tests", "ODI": "ODIs", "T20I": "T20Is"}.get(f["format"])
        if not sec:
            continue
        runs, wk = Counter(), Counter()
        for m in t.pick(section=sec, season=s):
            for x in m.listed:
                for b in x.bat:
                    runs[b.player] += b.runs if b.batted else 0
                for z in x.bowl:
                    wk[z.player] += z.wkts
        q = re.match(r"Most runs: (.+) ([\d,]+) · Most wickets: (.+) (\d+)$", f["most"])
        look.eq(f"{sec} the most", (int(q[2].replace(",", "")), int(q[4])), (max(runs.values()), max(wk.values()))) if q else None
        if q:
            level = [p for p, v in wk.items() if v == max(wk.values())]
            look.eq(f"{sec} who has the most", (q[1], q[3] in level or q[3] == on_top(level) or set(re.split(", | and ", q[3])) < set(level)), (on_top(p for p, v in runs.items() if v == max(runs.values())), True))
    assert sides

"""charts_whole.py: the questions about whole competitions on Insights, counted again with several of them ticked together, and the career arc (deep checks 7 and 63). Every competition is set against its own
usual and only then added up; a season of several is an April-to-March year."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from charts import april, check, per
from charts_analytics import kind_of
from charts_insights import first, season_row
from charts_players import innings, spells
from charts_statby import added_each, mode_kind
from charts_stories import NUM, rows

WOBBLE = {True: {"t20": 10.2, "one": 16.0, "multi": 34.3}, False: {"t20": 14.6, "one": 23.0, "multi": 49.2}}       # (how much an innings goes up and down before a career says so itself)


def at(look, got, tab: str, most: int = 99, least: int = 1):
    if look.path != "/api/insights" or got.get("tab") != tab or not least <= len(got.get("ticked") or []) <= most:
        return None
    return got["ticked"]


@check("is this total enough, several formats", "pages", "/api/insights")
def total(look, got):
    secs = at(look, got, "Is this total enough?", least=2)
    if not secs or not got.get("board"):
        return
    t, every = look.t, []
    usual = {}
    for s in secs:
        f = first(t, [s])
        if f and sum(x[0] for x in f):
            usual[s] = sum(x[0] for x in f) / len(f)
            every += [(x[0] / usual[s] * 100, x[1], s) for x in f]
    for r in rows(got["means"]):
        s = r["Competition"]
        look.text(f"{s} the usual total", r["The usual total"], usual[s], 0)
        look.eq(f"{s} matches", int(NUM(r["Mat"])), sum(x[2] == s for x in every))
    done = [x for x in every if x[1] != "tied"]
    a, b = [x for x in done if x[0] >= got["score"]], [x for x in done if x[0] < got["score"]]
    n = lambda v: f"{sum(x[1] == 'won' for x in v)} of {len(v)}"      # noqa: E731
    look.eq("won with it", (f"({n(a)})" if a else "Nobody has made") in got["board"]["line"].replace(",", ""), True)
    look.text("won with it %", got["board"]["pct"], per(sum(x[1] == "won" for x in a), len(a), 100), 0, "%")
    look.eq("won with less", (n(b) if b else "Nobody has made") in got["board"]["res"].replace(",", ""), True)
    seen = 0
    for r in got["bands"]["rows"]:
        lo = int(r["label"].split("–")[0])
        g = Counter(x[1] for x in done if lo <= x[0] < lo + 10)
        k = sum(g.values())
        look.eq(f"{r['label']} %", r["value"], per(g["won"], k, 100), by=0.051)
        look.eq(f"{r['label']} says", f"won {g['won']} of {k}" in r["text"].replace(",", ""), True)
        seen += k
    look.eq("every match is in a band", seen, len(done))


@check("season by season, several formats", "pages", "/api/insights")
def seasons(look, got):
    secs = at(look, got, "Season by season", least=2)
    if not secs:
        return
    t = look.t.of or look.t
    of = april(t, frozenset(secs))
    by = defaultdict(lambda: defaultdict(list))
    for m in t.pick(section=secs):
        by[of[m.id]][m.section].append(m)
    whole = {s: season_row(list(t.pick(section=s))) for s in secs if any(True for _ in t.pick(section=s))}
    for c in got["charts"]:
        k = c["id"]
        for p in c["points"]:
            parts = by[p["season"]]
            if k == "bat_first_win_pct":
                f = [m.side(m.inns[0].team) for v in parts.values() for m in v if m.how != "no result" and not m.rain and m.inns]
                want = per(f.count("W"), f.count("W") + f.count("L"), 100)
            else:
                q = [(len(v), season_row(v)[k], whole[s][k]) for s, v in parts.items()]
                q = [(n, a / b) for n, a, b in q if a is not None and b]
                want = sum(n * x for n, x in q) / sum(n for n, _ in q) * 100 if q else None
            look.eq(f"{k} {p['season']}", p["v"], want, by=0.0051)
            look.eq(f"{k} {p['season']} matches", p["matches"], sum(len(v) for v in parts.values()))


def each_season(t, secs, bat: bool) -> tuple[dict, dict]:
    """({player: {year: [(competition, innings, what they were worth, in runs or in % of a usual innings)]}}, {competition: how much one innings goes up and down})."""
    several = len(secs) > 1
    of = april(t, frozenset(secs)) if several else None
    out: dict = defaultdict(lambda: defaultdict(list))
    wob: dict = {}
    for s in secs:
        every = [(i, i.m, i.x, i.team, i.opp, i.p) for i in innings(t)[0][s]] if bat else [(w, m, x, w.team, w.opp, w.player) for w, m, x in spells(t)[0][s] if w.balls]
        if not every:
            continue
        kind = kind_of(t, s)
        v = defaultdict(list)
        for x, worth in added_each(every, every, next(m.kind for m in t.pick(section=s)), bat):
            v[x[-1]].append(worth if worth == worth else 0.0)
        off = sum((a - sum(q) / len(q)) ** 2 for q in v.values() for a in q)
        n = sum(len(q) for q in v.values())
        wob[s] = round(math.sqrt((off + 100 * WOBBLE[bat][next(m.kind for m in t.pick(section=s))] ** 2) / (n - len(v) + 100)), 2)
        years = defaultdict(list)
        for x in every:
            years[of[x[1].id] if several else x[1].season].append(x)
        for y, own in years.items():
            ms = [m for m in t.pick(section=s) if (of[m.id] if several else m.season) == y]
            usual = sum(x[0].runs for x in own) / len(own) / 100 if several else 1.0
            if not usual:
                continue
            q = defaultdict(lambda: [0, 0.0])
            for x in own:
                q[x[-1]][0] += 1
            for x, worth in added_each(own, own, mode_kind(ms), bat):
                q[x[-1]][1] += worth if worth == worth else 0.0
            for p, (k, w) in q.items():
                out[p][y].append((s, k, w / usual, wob[s] / usual))
        del kind
    return out, wob


@check("breakouts, several formats", "pages", "/api/insights")
def breakouts(look, got):
    secs = at(look, got, "Breakout players", least=2)
    if not secs or not got.get("parts"):
        return
    t, year = look.t.of or look.t, got["season"]
    for part, bat in zip(got["parts"], (True, False)):
        every, _ = each_season(t, secs, bat)
        for r in part.get("rows", []):
            p = r["label"]
            now, was = defaultdict(lambda: [0, 0.0]), defaultdict(lambda: [0, 0.0])
            for y, v in every[p].items():
                for s, n, w, _ in v:
                    if y <= year:
                        q = (now if y == year else was)[s]
                        q[0], q[1] = q[0] + n, q[1] + w
            both = [s for s in now if s in was]
            n = sum(now[s][0] for s in both)
            a = sum(now[s][1] for s in both) / n
            b = sum(now[s][0] * was[s][1] / was[s][0] for s in both) / n
            q = re.search(r": (\S+)% \((\d+) inns\) · before: (\S+)% \((\d+) inns\)", r["note"])
            look.eq(f"{p} rise", r["value"], a - b, by=0.0051)
            look.eq(f"{p} innings", (int(q[2]), int(q[4])), (n, sum(was[s][0] for s in both)))
            look.text(f"{p} now", q[1], a, 0)
            look.text(f"{p} before", q[3], b, 0)


@check("the career arc", "pages", "/api/insights")
def arc(look, got):
    secs = at(look, got, "Career arc")
    if not secs or not got.get("arc_charts"):
        return
    t, several = look.t.of or look.t, len(secs) > 1
    from ccstats import whatfor
    of = april(t, frozenset(secs)) if several else None
    data = {bat: each_season(t, secs, bat)[0] for bat in (True, False)}
    # everybody's 1st, 2nd ... season, batting or bowling, and whether they were there when a competition's first season was played
    theirs = {p: sorted(set(data[True].get(p, {})) | set(data[False].get(p, {}))) for p in set(data[True]) | set(data[False])}
    opening = {s: min((of[m.id] if several else m.season) for m in t.pick(section=s)) for s in secs if any(True for _ in t.pick(section=s))}

    def from_start(p):
        y = theirs[p][0]
        most = Counter()
        for bat in (True, False):
            for s, n, *_ in data[bat].get(p, {}).get(y, []):
                most[s] = max(most[s], n)
        top = max(most.values())
        return any(y == opening[s] for s, n in most.items() if n == top), all(y == opening[s] for s, n in most.items() if n == top)
    for ch, bat in zip(got["arc_charts"], (True, False)):
        does = whatfor.who(t.career, secs, "bat" if bat else "bowl")        # (a batter by the batting, a bowler by the bowling)
        val = {}
        for p, ys in data[bat].items():
            if p not in does:
                continue
            for y, v in ys.items():
                n = sum(x[1] for x in v)
                val[p, theirs[p].index(y) + 1] = (sum(x[2] for x in v) / n, n, sum(x[1] * x[3] ** 2 for x in v) / n ** 2)
        unsure = any(a != b for a, b in map(from_start, theirs))
        for line in ch["lines"]:
            old = line["name"].startswith("Already")
            level, k = 0.0, 1
            pts = {q["n"]: q for q in line["points"]}
            while k + 1 in pts:
                steps = [(b[0] - a[0], 2 / (1 / a[1] + 1 / b[1])) for p in theirs if from_start(p)[0] == old and (a := val.get((p, k))) and (b := val.get((p, k + 1))) and a[1] >= 5 and b[1] >= 5]
                if unsure or not steps:
                    break
                level += sum(a * w for a, w in steps) / sum(w for _, w in steps)
                look.eq(f"{ch['id']} {line['name']} season {k + 1}", (round(pts[k + 1]["v"], 1), pts[k + 1]["players"]), (round(level, 1), len(steps))) if abs(abs(level * 10) % 1 - 0.5) > 0.06 else None
                k += 1
    for r in (got.get("arc_mine") or {}).get("rows", []) + (got.get("arc_top") or {}).get("rows", []):
        bat, p = r["what"] == "batting", r["player"]
        v = [(theirs[p].index(y) + 1, sum(x[2] for x in q) / sum(x[1] for x in q)) for y, q in sorted(data[bat][p].items()) if sum(x[1] for x in q) >= 5]
        look.eq(f"{p} {r['what']} seasons", r["seasons"], len(v))
        own = NUM(r["own"].rstrip("%"))
        look.eq(f"{p} {r['what']} change", any(abs(own - (b - v[0][1])) <= (0.51 if several else 0.051) for _, b in v[1:]), True)


@check("the next landmark, several formats", "pages", "/api/insights")
def landmark(look, got):
    secs = at(look, got, "Next landmark", least=2)
    if not secs:
        return
    t = look.t
    for r in got.get("landmarks") or []:
        p = r["player"]
        v = [i.runs for i in innings(t)[1].get(p, []) if i.section in secs] if got["what_"] == "runs" else [w.wkts for w, m, _ in spells(t)[1].get(p, []) if m.section in secs and w.balls]
        look.eq(f"{p}", (r["total"], r["innings"], r["need"]), (sum(v), len(v), r["landmark"] - sum(v)))
        look.eq(f"{p} the next one", r["landmark"], (sum(v) // got["step"] + 1) * got["step"])


@check("the prediction record", "pages", "/api/insights")
def predictions(look, got):
    from charts_close import rated
    secs = at(look, got, "Prediction record")
    if not secs or not got["tiles"][0].get("table"):
        return
    n = 0
    for s in secs:
        n += sum(m.how == "win" for m, *_ in rated(look.t, s))
    look.eq("every match with a winner, once", sum(int(NUM(r["Mat"])) for r in rows(got["tiles"][0]["table"])), n)
    for r in rows(got["tiles"][0]["table"]):
        lo, hi = (*map(int, re.findall(r"\d+", r["The favourite's chance"])), 100)[:2]
        look.eq(f"{lo}–{hi} said within it", lo - 0.5 <= NUM(r["Said (on average)"].rstrip("%")) <= hi + 0.5, True)


@check("rain games, several formats", "pages", "/api/insights")
def rain(look, got):
    secs = at(look, got, "Rain games", least=2)
    if not secs or not got["tiles"][0].get("lines"):
        return
    ms = [m for m in look.t.pick(section=secs)]
    g = [m for m in ms if m.rain]
    q = re.match(r"([\d,]+) of the games in .+? \((\d+)%\) were hit by rain: ([\d,]+) still had a winner .*? ([\d,]+) had no result", got["tiles"][0]["lines"][0])
    if q:
        num = lambda v: int(v.replace(",", ""))      # noqa: E731
        look.eq("rain games", (num(q[1]), num(q[3]), num(q[4])), (len(g), sum(bool(m.winner) for m in g), sum(m.how == "no result" for m in g)))
        look.text("their share", q[2], per(len(g), len(ms), 100), 0)

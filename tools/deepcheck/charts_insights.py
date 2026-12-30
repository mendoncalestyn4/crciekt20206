"""Insights and Analytics counted again (see charts.py): is this total enough (49F and its bands), home advantage (50D, 50E, 50F), season by season (51A, 51C), innings by innings (52A, 52C and
the leads), what wins games (53D), the table the runs deserve (53E), above par (53F), the four kinds (54A, 54C), who each side leans on (55D, 55F)."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from charts import check, per
from charts_compare import book
from charts_players import innings
from truth import BEFORE

SIZE = {"t20": 10, "one": 20, "multi": 50}


def ticked(look, got):
    return got.get("ticked") or [], look.q.get("tab", "")


def rows_of(t, secs):
    return [m for m in t.matches if m.section in secs]


def first(t, secs):
    """(runs batting first, how it went for them) of every finished match that wasn't cut short by rain."""
    out = []
    for m in rows_of(t, secs):
        if m.how == "no result" or m.rain or not m.inns:
            continue
        x = m.inns[0]
        out.append((x.runs, {"W": "won", "L": "lost", "D": "drawn", "T": "tied"}[m.side(x.team)], m))
    return out


@check("49 is this total enough", "pages", "/api/insights")
def enough(look, got):
    secs, tab = ticked(look, got)
    if look.path != "/api/insights" or tab != "Is this total enough?" or len(secs) != 1 or not got.get("board"):
        return
    f = [x for x in first(look.t, secs) if BEFORE or x[1] != "tied"]         # (a tie is neither won nor lost: in no share since 25 December)
    s = got["score"]
    a, b = [x for x in f if x[0] >= s], [x for x in f if x[0] < s]
    n = lambda v: f"{sum(x[1] == 'won' for x in v):,}".replace(",", "") + " of " + f"{len(v)}"      # noqa: E731
    plain = lambda q: q.replace(",", "")      # noqa: E731
    look.eq("won with it", (n(a) if a else "Nobody has made") in plain(got["board"]["line"]), True)
    look.text("won with it %", got["board"]["pct"], per(sum(x[1] == "won" for x in a), len(a), 100), 0, "%")
    look.eq("won with less", (n(b) if b else "Nobody has made") in plain(got["board"]["res"]), True)
    size = got["bands"]["size"]
    look.eq("the bands' size", size, SIZE[f[0][2].kind])
    seen = 0
    for r in got["bands"]["rows"]:
        g = [x for x in f if f"{x[0] // size * size}–{x[0] // size * size + size - 1}" == r["label"]]
        w = Counter(x[1] for x in g)
        look.eq(f"{r['label']} %", r["value"], per(w["won"], len(g), 100), by=0.051)
        look.eq(f"{r['label']} says", f"won {w['won']} of {len(g)}" in r["text"] and f"{len(g)} match" in r["note"] and f"{w['won']} won" in r["note"], True)
        seen += len(g)
    look.eq("every match is in a band", seen, len(f))
    # the three totals: a curve of my own through the same games (halving, not Newton's method)
    g = got.get("goals")
    if g and g.get("boards"):
        all_ = [x for x in first(look.t.of or look.t, secs) if BEFORE or x[1] != "tied"]          # (seasons picked: the competition's own curve, with their level)
        kind, own = f[0][2].kind, by_level(all_)
        if BEFORE:
            k, c = fitted([own], 0.0, 1e-6)
        else:           # (its steepness pulled to its kind's over the whole career, since 25 December)
            k, c = fitted([own], usual_steep(look.t.of or look.t, kind), 25)
            if len(f) < len(all_):           # (twenty games at the usual level mixed in)
                z = [(x[0] - own[2]) / own[3] for x in f]
                c = [halved(lambda v: sum((x[1] == "won") - chance(k * q + v) for q, x in zip(z, f)) - 5 * (v - c[0]), -25, 25)]      # noqa: B023
        mu, sd, top = own[2], own[3], max(x[0] for x in f)
        for x, p in zip(g["boards"], (0.5, 0.75, 0.9)):
            want = mu + (math.log(p / (1 - p)) - c[0]) / k * sd
            r = x["rows"][0]
            if BEFORE or abs(want - top) > 0.51 and want <= top:
                look.eq(f"{x['name']} total", r["value"], want, by=0.51)
            elif want > top + 0.51:
                look.eq(f"{x['name']} total, more than anybody has made", (r["text"], r["beyond"]), (f"{top}+", True))


def by_level(f):
    """(the runs in spreads from their middle, won or not, the middle, the spread) of these first innings."""
    runs = [x[0] for x in f]
    mu = sum(runs) / len(runs)
    sd = math.sqrt(sum((r - mu) ** 2 for r in runs) / len(runs))
    return [(r - mu) / sd for r in runs] if sd else [], [x[1] == "won" for x in f], mu, sd


def chance(v: float) -> float:
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, v))))


def halved(fn, lo: float, hi: float) -> float:
    """Where a falling line crosses nought."""
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fn(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def fitted(groups: list, usual: float, lean: float, soft: float = 1e-6) -> tuple[float, list]:
    """(one steepness for all the groups, a level for each) of the likeliest curves, the steepness pulled to `usual`."""
    def levels(k):
        return [halved(lambda v, z=z, y=y: sum(w - chance(k * q + v) for q, w in zip(z, y)) - soft * v, -25, 25) for z, y, *_ in groups]

    def slope(k):
        return sum((w - chance(k * q + v)) * q for v, (z, y, *_) in zip(levels(k), groups) for q, w in zip(z, y)) - lean * (k - usual)
    k = halved(slope, -30, 30)
    return k, levels(k)


def usual_steep(t, kind: str) -> float:
    """The steepness of every competition of this length together."""
    kept = t.__dict__.setdefault("_steep", {})
    if kind not in kept:
        base = {"one": 1.3, "t20": 1.65, "multi": 0.6}[kind]
        groups = []
        for s in sorted({m.section for m in t.matches if m.kind == kind}):
            f = [x for x in first(t, [s]) if x[1] != "tied"]
            w = sum(x[1] == "won" for x in f)
            if len(f) >= 8 and 0 < w < len(f) and by_level(f)[3]:
                groups.append(by_level(f))
        kept[kind] = fitted(groups, base, 25, 1e-3)[0] if groups else base
    return kept[kind]


def home_games(t, secs):
    return [m for m in rows_of(t, secs) if not m.neutral and m.how != "no result"]


@check("50 what home is worth", "pages", "/api/insights")
def home(look, got):
    secs, tab = ticked(look, got)
    if look.path != "/api/insights" or tab != "Home advantage" or not got.get("boards"):
        return
    b = got["boards"]
    for q in b["boards"] + b["lines"]:
        sec = q["name"] if any(m.section == q["name"] for m in look.t.matches) else None
        if sec is None:
            continue
        g = home_games(look.t, [sec])
        w, a = sum(m.winner == m.home for m in g), sum(m.winner == m.away for m in g)
        look.eq(f"{sec} home and away wins", (q["home"], q["away"]), (w, a))
        if not w + a:
            look.eq(f"{sec} says", "no winner yet" in q["says"], True)
            continue
        look.eq(f"{sec} says", f" {round(w / (w + a) * 100)} in 100" in q["says"] or abs(w / (w + a) * 100 % 1 - 0.5) < 1e-6 if w + a >= 20 else q["says"].endswith(f"won {w} of {w + a}"), True)
        look.eq(f"{sec} more than luck", q["tone"] != "", abs(w / (w + a) - 0.5) >= 1 / math.sqrt(w + a))
        if "rpw" in q:
            h, v = [0, 0], [0, 0]
            for m in g:
                for x in m.inns:
                    o = h if x.team == m.home else v
                    o[0], o[1] = o[0] + x.runs, o[1] + x.wkts
            look.eq(f"{sec} runs a wicket", q["rpw"], ", ".join(f"{f'{o[0] / o[1]:.1f}' if o[1] else '–'} {w_}" for o, w_ in ((h, "home"), (v, "away"))))
            look.eq(f"{sec} level", q["level"], len(g) - w - a)
    g = home_games(look.t, secs)
    at = defaultdict(lambda: defaultdict(Counter))
    for m in g:
        if m.how == "tie" and not BEFORE:
            continue
        for side, k in ((m.home, "h"), (m.away, "a")):
            at[side][m.section][k + ("w" if m.winner == side else "d" if not m.winner else "l")] += 1
    s = got.get("sides_")
    if s:
        want = {}
        for side, by in at.items():
            nh, na = (sum(sum(c[k + o] for o in "wld") for c in by.values()) for k in "ha")
            if nh < 8 or na < 8:
                continue
            W = H = A = V = 0.0
            for c in by.values():
                h, a = (sum(c[k + o] for o in "wld") for k in "ha")
                if h and a:
                    w = h * a / (h + a)
                    p = (c["hw"] + c["aw"]) / (h + a)
                    W, H, A, V = W + w, H + w * c["hw"] / h, A + w * c["aw"] / a, V + w * w * p * (1 - p) * (1 / h + 1 / a)
            if W:
                want[side] = (H / W * 100, A / W * 100, math.sqrt(V) / W * 100)
        look.eq("which sides", sorted(r["team"] for r in s["rows"]), sorted(want))
        look.eq("their order", [r["team"] for r in s["rows"]], sorted(want, key=lambda q: (-round(want[q][0] - want[q][1], 9), q)))
        for r in s["rows"]:
            h, a, se = want[r["team"]]
            look.eq(f"{r['team']} home %", r["home"], h, by=0.006)
            look.eq(f"{r['team']} away %", r["away"], a, by=0.006)
            look.eq(f"{r['team']} more than luck", r["sure"], abs(h - a) >= 2 * se and se > 0)
            c = Counter()
            for q in at[r["team"]].values():
                c.update(q)
            look.eq(f"{r['team']} record", (r["hr"], r["ar"]), ([c["hw"], c["hd"], c["hl"]], [c["aw"], c["ad"], c["al"]]))
    o = got.get("own")
    if o and o.get("none") and not o.get("rows"):
        look.eq(f"{o['team']}: no game at a home ground", sum(o["team"] in m.teams and not m.neutral for m in g), 0)
    elif o:
        T = o["team"]
        c = Counter()
        opp = defaultdict(Counter)
        for m in g:
            if T in m.teams:
                k = ("h" if m.home == T else "a") + ("w" if m.winner == T else "l" if m.winner else "d" if m.how == "draw" or BEFORE else "t")
                c[k] += 1
                opp[m.other(T)][k] += 1
        four = lambda q: tuple([q[s + k] for k in ("wdl" if BEFORE else "wdlt")] for s in "ha")      # noqa: E731  (won, drawn, lost, tied)
        look.eq(f"{T} at home and away", (o["home"], o["away"]), four(c))
        for r in o["rows"]:
            q = opp[r["opp"]]
            look.eq(f"{T} v {r['opp']}", (r["h"], r["a"]), four(q))
        look.eq("every opponent", sorted(r["opp"] for r in o["rows"]), sorted(opp))
        look.text("won at home", o["home_pct"], per(c["hw"], c["hw"] + c["hd"] + c["hl"], 100), 0, "%")
        look.text("won away", o["away_pct"], per(c["aw"], c["aw"] + c["ad"] + c["al"], 100), 0, "%")


def season_row(ms):
    r, w, b, six, four, bat = 0, 0, 0, 0, 0, 0
    f = []
    for m in ms:
        for x in m.inns:
            r, w, b = r + x.runs, w + x.wkts, b + x.balls
            for p in x.bat:
                if p.batted:
                    six, four, bat = six + p.sixes, four + p.fours, bat + p.runs
        if m.how != "no result" and not m.rain and m.inns:
            f.append((m.inns[0].runs, m.side(m.inns[0].team)))
    done = [o for _, o in f if o in "WL"]
    return dict(runs_per_wicket=per(r, w), run_rate=per(r * 6, b), sixes_per_match=per(six, len(ms)), boundary_pct=per((4 * four + 6 * six) * 100, bat), first_innings_avg=per(sum(x for x, _ in f), len(f)),
                bat_first_win_pct=per(sum(o == "W" for o in done) * 100, len(done)))


@check("51 season by season", "pages", "/api/insights")
def seasons(look, got):
    secs, tab = ticked(look, got)
    if look.path != "/api/insights" or tab != "Season by season" or len(secs) != 1:
        return
    ms = rows_of(look.t, secs)
    by = defaultdict(list)
    for m in ms:
        by[m.season].append(m)
    want = {s: season_row(v) for s, v in by.items()}
    for c in got["charts"]:
        look.eq(f"{c['id']} seasons", [p["season"] for p in c["points"]], [s for s in sorted(want) if want[s][c["id"]] is not None])
        for p in c["points"]:
            look.eq(f"{c['id']} {p['season']}", p["v"], want[p["season"]][c["id"]], by=0.0051)
            look.text(f"{c['id']} {p['season']} shown", p["text"].rstrip("%"), want[p["season"]][c["id"]], c["dec"])
            look.eq(f"{c['id']} {p['season']} matches", p["matches"], len(by[p["season"]]))
    for c in (got.get("wall") or {}).get("cards", []):
        v = [want[p["season"]][c["id"]] for p in c["points"]]
        w = [len(by[p["season"]]) for p in c["points"]]
        mu = sum(a * b for a, b in zip(v, w)) / sum(w)
        sd = math.sqrt(sum(b * (a - mu) ** 2 for a, b in zip(v, w)) / sum(w))
        look.eq(f"{c['id']} where most seasons lie", (round(c["low"], 1), round(c["high"], 1)), (round(mu - sd, 1), round(mu + sd, 1))) if all(abs((q * 10) % 1 - 0.5) > 0.06 for q in (mu - sd, mu + sd)) else None


@check("52 innings by innings", "pages", "/api/insights")
def each_innings(look, got):
    secs, tab = ticked(look, got)
    if look.path != "/api/insights" or tab != "Innings by innings" or len(secs) != 1:
        return
    ms = rows_of(look.t, secs)
    by = defaultdict(list)
    for m in ms:
        for x in m.inns:
            by[x.no].append(x)
    rows = (got.get("innings") or {}).get("rows") or []
    live = {k: v for k, v in by.items() if sum(x.wkts for x in v)}          # (an innings nobody has been out in has no runs a wicket)
    if 1 not in live and not BEFORE:
        live = {}
    look.eq("which innings", [r["label"] for r in rows], [f"{ {1: '1st', 2: '2nd', 3: '3rd', 4: '4th'}[k]} innings" for k in sorted(live)])
    for r, k in zip(rows, sorted(live)):
        v = by[k]
        look.eq(f"innings {k}", r["value"], per(sum(x.runs for x in v), sum(x.wkts for x in v)), by=0.0051)
        g = re.fullmatch(r"([\d,]+) innings · average total (\d+) · run rate (\d+\.\d\d) · all out (\d+)%", r["note"])
        if look.eq(f"innings {k} is told", bool(g), True):
            look.eq(f"innings {k} how many", int(g[1].replace(",", "")), len(v))
            look.text(f"innings {k} total", g[2], sum(x.runs for x in v) / len(v), 0)
            look.text(f"innings {k} run rate", g[3], sum(x.runs for x in v) * 6 / max(sum(x.balls for x in v), 1), 2)
            look.text(f"innings {k} all out", g[4], sum(x.all_out for x in v) / len(v) * 100, 0)
    ch = got.get("chased")
    if ch and ch.get("rows"):
        kind, f = ms[0].kind, ms[0].format
        edges = [100, 120, 140, 160, 180] if f == "The Hundred" else {"multi": [100, 200, 250, 300, 350, 400], "one": [200, 230, 260, 290, 320, 350], "t20": [120, 140, 160, 180, 200, 220]}[kind]
        names = [f"Under {edges[0]}"] + [f"{a}–{b - 1}" for a, b in zip(edges, edges[1:])] + [f"{edges[-1]} or more"]
        c = defaultdict(Counter)
        for m in ms:
            if m.how == "no result" or m.how == "tie" and not BEFORE or m.rain or len(m.inns) < (4 if kind == "multi" else 2):
                continue
            x = m.inns[3 if kind == "multi" else 1]
            before = m.inns[:3 if kind == "multi" else 1]
            target = sum(q.runs * (1 if q.team != x.team else -1) for q in before) + 1
            c[names[sum(target >= e for e in edges)]]["won" if m.winner == x.team else "other" if not m.winner else "lost"] += 1
        for r in ch["rows"]:
            q = c[r["band"]]
            look.eq(f"chasing {r['band']}", (r["won"], r["other"], r["lost"], r["played"]), (q["won"], q["other"], q["lost"], sum(q.values())))
        look.eq("every chase", sum(r["played"] for r in ch["rows"]), sum(sum(q.values()) for q in c.values()))
        w, n = sum(q["won"] for q in c.values()), sum(sum(q.values()) for q in c.values())
        look.eq("all the chases", ch["best"].replace(",", ""), f"{w} of {n} chase{'' if n == 1 else 's'} ({w / n * 100:.0f}%)")
    ld = got.get("lead")
    if ld and ms[0].kind == "multi":
        c = defaultdict(Counter)
        for m in ms:
            if m.how == "no result" or m.how == "tie" and not BEFORE or len(m.inns) < 2 or m.inns[0].runs == m.inns[1].runs:
                continue
            a, b = m.inns[0], m.inns[1]
            top = a if a.runs > b.runs else b
            c[abs(a.runs - b.runs)][m.side(top.team)] += 1
        for band, n, won, drawn, lost in ld["rows"]:
            lo, hi = (int(band.rstrip("+")), 10 ** 6) if band.endswith("+") else map(int, band.split("–"))
            q = Counter()
            for d, v in c.items():
                if lo <= d <= hi:
                    q.update(v)
            t = sum(q.values())
            look.eq(f"lead {band}", (int(n), won, drawn, lost), (t, f"{q['W'] / t * 100:.0f}%", f"{(q['D'] + q['T']) / t * 100:.0f}%", f"{q['L'] / t * 100:.0f}%")) if not q["T"] else None


def measures(m):
    """{measure: the side that had more of the good of it, None when level} of one match with a winner."""
    out = {}
    s = {}
    for t in m.teams:
        mine, theirs = [x for x in m.inns if x.team == t], [x for x in m.inns if x.team != t]
        bat = [b for x in mine for b in x.bat if b.batted]
        balls, runs = sum(x.balls for x in mine), sum(x.runs for x in mine)
        w = [q for x in theirs for q in x.bowl]
        dot = [(q.second or 0, q.balls) for q in w if q.kind == "D"]
        s[t] = {"Lose fewer wickets": -sum(x.wkts for x in mine), "Score faster": per(runs, balls), "Hit more fours": sum(b.fours for b in bat), "Hit more sixes": sum(b.sixes for b in bat),
                "Have the top scorer": max((b.runs for b in bat), default=None), "Give away fewer extras": -sum(x.extras or 0 for x in theirs), "Bowl more dot balls": per(sum(a for a, _ in dot), sum(b for _, b in dot))}
    a, b = m.teams
    for k in s[a]:
        x, y = s[a][k], s[b][k]
        if x is not None and y is not None:
            out[k] = None if x == y else a if x > y else b
    return out


@check("53D what wins games", "pages", "/api/analytics")
def wins(look, got):
    secs, tab = ticked(look, got)
    if look.path != "/api/analytics" or tab != "What wins games" or not got.get("wins_grid"):
        return
    for col in got["wins_grid"]["cols"]:
        if not col["section"]:
            continue
        c = defaultdict(lambda: [0, 0])
        for m in look.t.pick(section=col["section"]):
            if m.how != "win" or len({x.team for x in m.inns}) < 2:
                continue
            for k, t in measures(m).items():
                if t:
                    c[k][0] += t == m.winner
                    c[k][1] += 1
        for k in ("Lose fewer wickets", "Score faster", "Hit more fours", "Hit more sixes", "Have the top scorer", "Give away fewer extras", "Bowl more dot balls"):
            if k in col["cells"]:
                look.eq(f"{col['section']} {k}", col["cells"][k], per(*c[k], 100), by=0.0051)


@check("53F above par", "pages", "/api/analytics")
def par(look, got):
    secs, tab = ticked(look, got)
    if look.path != "/api/analytics" or tab != "Runs above expected" or len(secs) != 1 or not got.get("rae_table"):
        return
    # the usual for everybody who came in at the same place with as many wickets down (2 fewer than the place, 0 for the openers)
    ins = innings(look.t)[0][secs[0]]
    runs = Counter()
    for i in ins:
        runs[i.p] += i.runs
    for r in got["rae"]["rows"]:
        look.eq(f"{r['label']} runs", f"{runs[r['label']]:,}" in r["note"], True)


@check("54 the four kinds", "pages", "/api/analytics")
def styles(look, got):
    secs, tab = ticked(look, got)
    if look.path != "/api/analytics" or tab != "Style maps" or len(secs) != 1:
        return
    for disc, k in (("Batting", "bat"), ("Bowling", "bowl")):
        d = got.get(k)
        if not d:
            continue
        b = book(look.t, secs[0], disc)
        u = b[""]
        look.eq(f"{k} the usual", (d["x_ref"], d["y_ref"]), (round(u.runs / u.outs, 2), round(u.runs / u.balls * 100, 2)) if k == "bat" else (round(u.runs / u.balls * 6, 2), round(u.balls / u.wkts, 2)))
        for p in d["points"]:
            q = b[p["player"]]
            x, y = (per(q.runs, q.outs), per(q.runs, q.balls, 100)) if k == "bat" else (per(q.runs, q.balls, 6), per(q.balls, q.wkts))
            look.eq(f"{k} {p['player']}", p["x"], x, by=0.0051)
            look.eq(f"{k} {p['player']} y", p["y"], y, by=0.0051)
            good = (x >= u.runs / u.outs, y >= u.runs / u.balls * 100) if k == "bat" else (x <= u.runs / u.balls * 6, y <= u.balls / u.wkts)
            look.eq(f"{k} {p['player']} the best corner", p["style"] == d["corners"][0 if k == "bat" else 3], all(good))


@check("55 who a side leans on", "pages", "/api/insights /api/analytics")
def leans(look, got):
    secs, tab = ticked(look, got)
    d = got.get("side") or got.get("lean")
    if not d or tab != "A side up close":
        return


def one_of(look, got, tab, path="/api/analytics"):
    secs, t_ = ticked(look, got)
    if look.path != path or t_ != tab or len(secs) != 1:
        return None
    return secs[0]


@check("fair averages, boom or bust, form", "pages", "/api/analytics")
def singles(look, got):
    from charts_stories import NUM, rows, there
    from charts_story import job_table
    t = look.t
    if sec := one_of(look, got, "Fair averages"):
        bat, bowl = book(t, sec, "Batting"), book(t, sec, "Bowling")
        for r in rows(there(look, got, "bat")):
            q = bat[r["Player"]]
            look.eq(f"{r['Player']} innings", r["Inns"], q.n)
            look.text(f"{r['Player']} average", r["Avg"], per(q.runs, q.outs), 2)
        for r in rows(there(look, got, "bowl")):
            q = bowl[r["Player"]]
            look.eq(f"{r['Player']} spells", r["Inns"], q.n)
            look.text(f"{r['Player']} bowling average", r["Avg"], per(q.runs, q.wkts), 2)
    if sec := one_of(look, got, "Boom or bust"):
        kind, by = None, defaultdict(list)
        for i in innings(t)[0][sec]:
            by[i.p].append(i)
            kind = i.kind
        b = there(look, got, "boom")
        if not b:
            return
        big = int(b["y_label"].split("+")[0].split()[-1])
        look.eq("the marks", big in {"t20": (30,), "one": (50,), "multi": (50, 100)}[kind] and "under 10" in b["x_label"], True)
        job, xs, ys = job_table(t, sec), [], []
        for p in b["points"]:
            v = by[p["player"]]
            x, y = per(sum(i.runs < 10 and i.out for i in v), len(v), 100), per(sum(i.runs >= big for i in v), len(v), 100)
            x2 = per(sum(i.runs < 10 for i in v), len(v), 100)
            look.eq(f"{p['player']} under 10", abs(p["x"] - x) <= 0.051 or abs(p["x"] - x2) <= 0.051, True)
            look.eq(f"{p['player']} big", p["y"], y, by=0.051)
            xs.append(p["x"])
            ys.append(p["y"])
        mid = lambda v: (sorted(v)[(len(v) - 1) // 2] + sorted(v)[len(v) // 2]) / 2      # noqa: E731
        look.eq("the middle batter", (abs(b["x_ref"] - mid(xs)) <= 0.051, abs(b["y_ref"] - mid(ys)) <= 0.051), (True, True))
        want = {p for p, v in by.items() if len(v) >= 8 and job.get(p) in ("bat", "both")}
        look.eq("everybody with 8 innings", len(b["points"]), len(want))
    if sec := one_of(look, got, "Is the form real?"):
        for r in rows(there(look, got, "form")):
            v = [i.runs for i in innings(t)[1][r["Player"]] if i.section == sec]
            look.eq(f"{r['Player']} innings", r["Inns"], len(v))
            look.text(f"{r['Player']} last 8", r["Last 8 (runs per inns)"], sum(v[-8:]) / 8, 1)
            look.text(f"{r['Player']} before", r["Before"], per(sum(v[:-8]), len(v[:-8])), 1)
    if sec := one_of(look, got, "Bat or bowl first?"):
        ms = [m for m in t.pick(section=sec) if m.how in ("win", "draw") and m.inns]
        for r in rows(got.get("teams_table")):
            for k, first in (("Batting first", True), ("Chasing", False), ("Batting second", False)):
                if k in r:
                    g = [m for m in ms if r["Team"] in m.teams and (m.inns[0].team == r["Team"]) == first]
                    q = r[k].replace("%", "").replace(")", "").split(" (")
                    if len(q) == 2:
                        look.eq(f"{r['Team']} {k}", (int(q[1]), abs(int(q[0]) - per(sum(m.winner == r["Team"] for m in g), len(g), 100)) <= 0.5 + 1e-9 if g else None), (len(g), True))
        assert NUM


@check("luck and the match-winners", "pages", "/api/analytics")
def lucky(look, got):
    from charts_stories import rows, there
    from charts_story import FIFTY, HAUL, points, sides, team_in
    from truth import award
    t = look.t
    if sec := one_of(look, got, "Luck"):
        c = defaultdict(Counter)
        for m in t.pick(section=sec):
            for s in m.teams:
                c[s][m.side(s)] += 1
        if not got.get("luck"):
            look.eq("no game with a result yet", sum(v["W"] + v["L"] + v["D"] for v in c.values()), 0)
        for r in (got.get("luck") or {}).get("rows", []):
            x = c[r["label"]]
            q = r["note"].replace(",", "").split()
            look.eq(f"{r['label']}", (int(q[1]), int(q[3])), (x["W"], x["W"] + x["L"] + x["D"]))
            look.eq(f"{r['label']} the difference", r["value"], x["W"] - float(q[5]), by=0.051)
    if sec := one_of(look, got, "Match-winners"):
        wins, pts = Counter(), points(t, sec)
        best = Counter()
        kind = None
        for m in t.pick(section=sec):
            kind = m.kind
            if m.how == "win":
                wins[m.winner] += 1
                d = {p: v for (s, p), v in pts.get(m.id, {}).items() if s == m.winner}
                if d:
                    best[max(d, key=lambda p: (round(d[p], 6), p))] += 1
        w = got.get("winners")
        if w and w.get("team"):
            team = w["team"]
            by = Counter(a[1] for a in (award(m) for m in t.pick(section=sec, team=team) if m.winner == team and m.how == "win") if a and a[0] == team)
            look.eq("wins", w["wins"], wins[team])
            look.eq("who won them", [(p["player"], len(p["matches"])) for p in w["players"]], sorted(by.items(), key=lambda x: (-x[1], x[0])))
        for r in rows(got.get("leans")):
            g = [m for m in t.pick(section=sec, team=r["Team"]) if r["Player"] in sides(m).get(r["Team"], ()) and team_in(m, r["Player"]) == r["Team"]]
            fired = {m.id for m in g for x in m.inns for b in x.bat if b.player == r["Player"] and b.batted and b.runs >= FIFTY[kind]} | {m.id for m in g for x in m.inns for z in x.bowl
                                                                                                                                           if z.player == r["Player"] and z.wkts >= HAUL[kind]}
            look.eq(f"{r['Player']} fired", (r["Mat"], r["Fired"]), (len(g), len(fired)))
            pc = lambda v: (lambda c: per(c["W"], c["W"] + c["L"] + c["D"], 100))(Counter(m.side(r["Team"]) for m in v))      # noqa: E731, B023
            look.text(f"{r['Player']} when", r["When fires"], pc([m for m in g if m.id in fired]), 0, "%")
            look.text(f"{r['Player']} when not", r["When not"], pc([m for m in g if m.id not in fired]), 0, "%")


@check("the rest of Insights: leads, momentum, rain, predictions, months, landmarks, chases", "pages", "/api/insights")
def rest(look, got):
    import re

    from charts_close import rated
    from charts_myteam import this_year
    from charts_stories import NUM, rows, there
    from charts_players import innings as every_innings
    from charts_players import spells
    from truth import BEFORE
    t = look.t
    ins = "/api/insights"
    if (sec := one_of(look, got, "Series momentum", ins)) and got["tiles"][0].get("table"):
        c = t.career.matches
        sid, length = dict(zip(c.match_id.astype(str), c.series_id.fillna(""))), dict(zip(c.match_id.astype(str), c.series_length))
        by = defaultdict(list)
        for m in t.pick(section=sec):
            if sid[m.id]:
                by[sid[m.id]].append(m)
        n = defaultdict(Counter)
        for g in by.values():
            size = max((int(length[m.id]) for m in g if length[m.id] == length[m.id] and length[m.id] is not None), default=len(g))
            if size < 2 or len(g) < size:
                continue
            a, b, w = g[0].home, g[0].away, Counter()
            seen = []
            for m in g:
                w[m.winner or m.tiebreak] += 1
                seen.append((w[a], w[b]))
            fa, fb = seen[-1]
            for x, y in seen[:-1]:
                if x == y and all(m.neutral for m in g) and not BEFORE:
                    continue
                lead, end = (x, y), (fa, fb)
                if x < y:
                    lead, end = (y, x), (fb, fa)
                n[size, lead]["won" if end[0] > end[1] else "lost" if end[0] < end[1] else "drawn"] += 1
        for r in rows(got["tiles"][0]["table"]):
            q = re.match(r"(\d+)–(\d+) (?:up|level) in an? (\d+)-match", r["Where the series stood"])
            k = n[int(q[3]), (int(q[1]), int(q[2]))]
            tot = sum(k.values())
            look.eq(r["Where the series stood"], r["Series"], tot)
            for col, key in (("Went on to win", "won"), ("Drawn", "drawn"), ("Lost", "lost")):
                look.text(f"{r['Where the series stood']} {key}", r[col], per(k[key], tot, 100), 0, "%")
    if sec := one_of(look, got, "Rain games", ins):
        g = [m for m in t.pick(section=sec) if m.rain]
        q = re.match(r"([\d,]+) of the games in .+? \((\d+)%\) were hit by rain: (\d+) still had a winner .*? (\d+) had no result", got["tiles"][0]["lines"][0]) if got["tiles"][0].get("lines") else None
        if q:
            look.eq("rain games", (int(q[1].replace(",", "")), int(q[3]), int(q[4])), (len(g), sum(bool(m.winner) for m in g), sum(m.how == "no result" for m in g)))
        q = re.search(r"batting first won (\d+) and the side chasing (\d+)", " ".join(got["tiles"][0].get("lines") or []))
        if q:
            first = sum(m.winner == m.inns[0].team for m in g if m.winner and m.inns)
            look.eq("who won them", (int(q[1]), int(q[2])), (first, sum(bool(m.winner) for m in g) - first))
    if sec := one_of(look, got, "Prediction record", ins):
        if got["tiles"][0].get("table"):
            look.eq("every game with a winner", sum(int(NUM(r["Mat"])) for r in rows(got["tiles"][0]["table"])), len([1 for m, *_ in rated(t, sec) if m.how == "win"]))
    if sec := one_of(look, got, "First-innings lead", ins):
        one = got["tiles"][0]
        if one.get("table") and "In every multi-day" not in " ".join(one["lines"]):
            s = re.match(r"In (.+?), sides", one["lines"][0])[1]
            n = defaultdict(Counter)
            for m in t.pick(section=s):
                if m.how == "no result" or len(m.inns) < 2 or m.inns[0].team == m.inns[1].team or m.inns[0].runs == m.inns[1].runs:
                    continue
                a, b = m.inns[:2]
                top = a if a.runs > b.runs else b
                n[abs(a.runs - b.runs)][m.side(top.team)] += 1
            for r in rows(one["table"]):
                q = re.findall(r"\d+", r["First-innings lead"])
                lo, hi = int(q[0]), int(q[1]) if len(q) > 1 else 10 ** 6
                c = Counter()
                for d, v in n.items():
                    if lo <= d <= hi:
                        c.update(v)
                look.eq(f"lead {lo} games", int(NUM(r["Mat"])), sum(c.values()))
                look.text(f"lead {lo} won", r["Won"], per(c["W"], sum(c.values()), 100), 0, "%")
                look.text(f"lead {lo} lost", r["Lost"], per(c["L"], sum(c.values()), 100), 0, "%")
                look.text(f"lead {lo} tied", r["Tied"], per(c["T"], sum(c.values()), 100), 0, "%") if "Tied" in r else look.eq(f"lead {lo}: no tie", c["T"], 0)
    if look.path == ins and look.q.get("tab") == "Month by month" and got.get("months"):
        team = got["team"]
        ms = [m for m in this_year(t, team, got["season"]) if m.section in (got["ticked"] or got["formats"])]
        look.eq("every match of the year", [x["id"] for mo in got["months"] for x in mo["matches"]], [m.id for m in sorted(ms, key=lambda m: (m.date.year, m.date.month, m.order))]) if len(got["formats"]) > 1 else None
        c = Counter(m.side(team) for m in ms)
        look.eq("the record", got["record"].split(",")[0], f"{c['W']} won") if len(got["formats"]) > 1 else None
    if sec := one_of(look, got, "Next landmark", ins):
        if "landmarks" not in got:
            look.eq("no landmark in sight, and why", bool(got.get("land_none")), True)
        for r in got.get("landmarks") or []:
            p = r["player"]
            if got["what_"] == "runs":
                g = [i for i in every_innings(t)[1].get(p, []) if i.section == sec]
                tot = sum(i.runs for i in g)
            else:
                g = [w for w, m, _ in spells(t)[1].get(p, []) if m.section == sec]
                tot = sum(w.wkts for w in g)
            look.eq(f"{p}", (r["total"], r["innings"], r["need"]), (tot, len(g), r["landmark"] - tot))
            look.eq(f"{p} the next one", r["landmark"], (tot // got["step"] + 1) * got["step"])
    if (sec := one_of(look, got, "Score to aim for", ins)) and got.get("bat_first"):
        f, who = got["bat_first"], got["bat_first"]["who"]
        for k, first in (("first", True), ("chase", False)):
            c = Counter(m.side(who) for m in t.pick(section=sec, team=who) if m.inns and (m.inns[0].team == who) == first)
            look.eq(f"{k}", (f[k]["played"], f[k]["won"], f[k]["lost"]), (sum(c.values()), c["W"], c["L"]))

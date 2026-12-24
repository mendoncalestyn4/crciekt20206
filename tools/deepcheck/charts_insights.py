"""Insights and Analytics counted again (see charts.py): is this total enough (49F and its bands), home advantage (50D, 50E, 50F), season by season (51A, 51C), innings by innings (52A, 52C and
the leads), what wins games (53D), the table the runs deserve (53E), above par (53F), the four kinds (54A, 54C), who each side leans on (55D, 55F)."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from charts import check, per
from charts_compare import book
from charts_players import innings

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
    if look.path != "/api/insights" or tab != "Is this total enough?" or look.q.get("season") or len(secs) != 1 or not got.get("board"):
        return
    f = first(look.t, secs)
    s = got["score"]
    a, b = [x for x in f if x[0] >= s], [x for x in f if x[0] < s]
    n = lambda v: f"{sum(x[1] == 'won' for x in v):,}".replace(",", "") + " of " + f"{len(v)}"      # noqa: E731
    plain = lambda q: q.replace(",", "")      # noqa: E731
    look.eq("won with it", n(a) in plain(got["board"]["line"]), True)
    look.text("won with it %", got["board"]["pct"], per(sum(x[1] == "won" for x in a), len(a), 100), 0, "%")
    look.eq("won with less", n(b) in plain(got["board"]["res"]), True)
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
    # the three totals: a curve of my own through the same games (climbed step by step, not by Newton's method)
    g = got.get("goals")
    if g and g.get("boards"):
        runs = [x[0] for x in f]
        mu = sum(runs) / len(runs)
        sd = math.sqrt(sum((r - mu) ** 2 for r in runs) / len(runs))
        z, y = [(r - mu) / sd for r in runs], [x[1] == "won" for x in f]
        k, c = 0.0, 0.0
        for _ in range(4000):
            gk = gc = 0.0
            for q, w in zip(z, y):
                p = 1 / (1 + math.exp(-(k * q + c)))
                gk, gc = gk + (w - p) * q, gc + (w - p)
            dk, dc = gk / len(z) * 4, gc / len(z) * 4
            k, c = k + dk, c + dc
            if abs(dk) + abs(dc) < 1e-7:
                break
        for x, p in zip(g["boards"], (0.5, 0.75, 0.9)):
            want = mu + (math.log(p / (1 - p)) - c) / k * sd
            look.eq(f"{x['name']} total", x["rows"][0]["value"], want, by=0.51)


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
        look.eq(f"{sec} says", f" {round(w / (w + a) * 100)} in 100" in q["says"] or abs(w / (w + a) * 100 % 1 - 0.5) < 1e-6, True)
        look.eq(f"{sec} more than luck", q["tone"] != "", abs(w / (w + a) - 0.5) >= 1 / math.sqrt(w + a))
        if "rpw" in q:
            h, v = [0, 0], [0, 0]
            for m in g:
                for x in m.inns:
                    o = h if x.team == m.home else v
                    o[0], o[1] = o[0] + x.runs, o[1] + x.wkts
            look.eq(f"{sec} runs a wicket", q["rpw"], f"{h[0] / h[1]:.1f} home, {v[0] / v[1]:.1f} away")
            look.eq(f"{sec} level", q["level"], len(g) - w - a)
    g = home_games(look.t, secs)
    at = defaultdict(lambda: defaultdict(Counter))
    for m in g:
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
    if o:
        T = o["team"]
        c = Counter()
        opp = defaultdict(Counter)
        for m in g:
            if T in m.teams:
                k = ("h" if m.home == T else "a") + ("w" if m.winner == T else "d" if not m.winner else "l")
                c[k] += 1
                opp[m.other(T)][k] += 1
        look.eq(f"{T} at home and away", (o["home"], o["away"]), ([c["hw"], c["hd"], c["hl"]], [c["aw"], c["ad"], c["al"]]))
        for r in o["rows"]:
            q = opp[r["opp"]]
            look.eq(f"{T} v {r['opp']}", (r["h"], r["a"]), ([q["hw"], q["hd"], q["hl"]], [q["aw"], q["ad"], q["al"]]))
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
    look.eq("how many innings", len(rows), len(by))
    rpw = {k: per(sum(x.runs for x in v), sum(x.wkts for x in v)) for k, v in by.items()}
    for k, r in enumerate(rows, start=1):
        v = by[k]
        look.eq(f"innings {k}", r["value"], rpw[k], by=0.0051)
        look.eq(f"innings {k} says", r["note"], f"{len(v)} innings · average total {sum(x.runs for x in v) / len(v):.0f} · run rate {sum(x.runs for x in v) * 6 / sum(x.balls for x in v):.2f} · all out "
                                                f"{sum(x.all_out for x in v) / len(v) * 100:.0f}%")
    ch = got.get("chased")
    if ch and ch.get("rows"):
        kind, f = ms[0].kind, ms[0].format
        edges = [100, 120, 140, 160, 180] if f == "The Hundred" else {"multi": [100, 200, 250, 300, 350, 400], "one": [200, 230, 260, 290, 320, 350], "t20": [120, 140, 160, 180, 200, 220]}[kind]
        names = [f"Under {edges[0]}"] + [f"{a}–{b - 1}" for a, b in zip(edges, edges[1:])] + [f"{edges[-1]} or more"]
        c = defaultdict(Counter)
        for m in ms:
            if m.how == "no result" or m.rain or len(m.inns) < (4 if kind == "multi" else 2):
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
        look.eq("all the chases", ch["best"].replace(",", ""), f"{w} of {n} chases ({w / n * 100:.0f}%)")
    ld = got.get("lead")
    if ld and ms[0].kind == "multi":
        c = defaultdict(Counter)
        for m in ms:
            if m.how == "no result" or len(m.inns) < 2 or m.inns[0].runs == m.inns[1].runs:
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
    if look.path != "/api/analytics" or tab != "What wins games" or look.q.get("season") or not got.get("wins_grid"):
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
    if look.path != "/api/analytics" or tab != "Runs above expected" or look.q.get("season") or len(secs) != 1 or not got.get("rae_table"):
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
    if look.path != "/api/analytics" or tab != "Style maps" or look.q.get("season") or len(secs) != 1:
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

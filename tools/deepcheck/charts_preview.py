"""Opponent preview counted again (see charts.py): their record batting first and chasing, home and away, every meeting, who has got whom out, how they win, the big days, side by side, the key
men, the totals and the toss, and your squad against them (41D and the tabs around it)."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from charts import check, per
from charts_close import table_at
from charts_players import ave, high, innings, spells
from charts_story import big as _big  # noqa: F401 - (the deciders' rule is there)
from charts_story import deciders, team_in
from truth import BEFORE

DECENT = {"t20": 20, "one": 30, "multi": 50}


def pv(look, got):
    """(body, me, them, competition, its matches) of a preview on one competition: the one the page says it's about, whatever was asked for."""
    if look.path != "/api/preview" or not got.get("body"):
        return None
    sec, me, opp = got["section"], None if got["mine"] == "—" else got["mine"], got["opp"]
    sec = got["format"] if sec == "Internationals" else sec
    ms = [m for m in look.t.matches if m.section == sec]
    return (got["body"], me, opp, sec, ms) if ms else None


def rec(ms, team, ties=True) -> str:
    """"29–60", "21–44 (1 tied, 1 NR)", "3–1–2" (won, drawn, lost)."""
    c = Counter(m.side(team) for m in ms)
    s = f"{c['W']}–{c['D']}–{c['L']}" if c["D"] else f"{c['W']}–{c['L']}"
    more = [x for x in (f"{c['T']} tied" if c["T"] else "", f"{c['N']} NR" if c["N"] else "") if x]
    return s + (f" ({', '.join(more)})" if more else "")


def pct(ms, team) -> float | None:
    c = Counter(m.side(team) for m in ms)
    return per(c["W"], c["W"] + c["L"] + c["D"], 100)


def said(look, what, row, ms, team):
    """A row of a small table: a record and its win %."""
    a, d = rec(ms, team), rec([m for m in ms], team)
    w = Counter(m.side(team) for m in ms)
    alt = f"{w['W']}–{w['D']}–{w['L']}" + d[len(d.split(" (")[0]):]
    look.eq(f"{what} record", row[1] in (a, alt), True)
    look.text(f"{what} win %", row[-1], pct(ms, team), 0, "%")


@check("Preview: head to head", "pages", "/api/preview")
def h2h(look, got):
    o = pv(look, got)
    if not o or not o[0].get("h2h"):
        return
    b, me, opp, sec, ms = o
    f = b.get("bat_first")
    theirs = [m for m in ms if opp in m.teams]
    if f:
        one = [m for m in theirs if m.inns and m.inns[0].team == opp]
        two = [m for m in theirs if m.inns and m.inns[0].team != opp]
        for k, g in (("first", one), ("chase", two)):
            c = Counter(m.side(opp) for m in g)
            look.eq(f"{k}", (f[k]["played"], f[k]["won"], f[k]["lost"]), (len(g), c["W"], c["L"]))
        if not f["multi"]:
            dry = lambda g, r: [m for m in g if m.side(opp) == r and not m.rain and len(m.inns) > 1]      # noqa: E731
            for key, g, who, fn in (("lowest_defended", dry(one, "W"), 0, min), ("highest_lost", dry(one, "L"), 0, max), ("highest_chased", dry(two, "W"), 0, max), ("lowest_missed", dry(two, "L"), 0, min)):
                if f.get(key):
                    look.eq(key, f[key]["score"], fn(m.inns[who].runs for m in g))
    met = [m for m in theirs if me in m.teams]
    h = b["h2h"]
    if h["never"]:
        look.eq("never met", len(met), 0)
        return
    k = {x["k"]: x["v"] for x in h["kpis"]}
    look.eq("meetings", int(k["Meetings"].replace(",", "")), len(met))
    look.eq("the record", k[f"{me} record"], rec(met, me))
    look.text("won", k["Win %"], pct(met, me), 0, "%")
    look.eq("the last five", h["last5"], [{"N": "NR"}.get(m.side(me), m.side(me)) for m in met[-5:]])
    w = Counter((m.winner, m.inns[0].team == m.winner) for m in met if m.how == "win" and m.inns)
    ways = lambda t: " and ".join([f"{w[t, True]} batting first"] * bool(w[t, True]) + [f"{w[t, False]} {'chasing' if 'chasing' in h['how'] else 'batting second'}"] * bool(w[t, False])) or "none yet"   # noqa: E731
    look.eq("how they were won", h["how"], f"How the games were won: {me} {ways(me)}; {opp} {ways(opp)}.")
    look.eq("the latest meetings", [c["id"] for c in h["cards"]], [m.id for m in met[::-1][:len(h["cards"])]])
    ids = {m.id for m in met}
    for x, side in zip(h["keys"], (me, opp)):
        bat = defaultdict(list)
        for i in innings(look.t)[0][sec]:
            if i.m.id in ids and i.team == side:
                bat[i.p].append(i)
        wk, by = Counter(), defaultdict(list)
        for w, m, _ in spells(look.t)[0][sec]:
            if m.id in ids and w.team == side:
                wk[w.player] += w.wkts
                by[w.player].append(w)
        r = [q for q in x["rows"] if " run" in q[1]]
        look.eq(f"{side} most runs", [int(q[1].split()[0].replace(",", "")) for q in r], sorted((sum(i.runs for i in v) for v in bat.values()), reverse=True)[:len(r)])
        for q in r:
            look.eq(f"{side} {q[0]}", q[2].split(" inn")[0], str(len(bat[q[0]])))
            look.eq(f"{side} {q[0]} best", int(re.search(r"best (\d+)", q[2])[1]), max(i.runs for i in bat[q[0]]))
        r = [q for q in x["rows"] if " wkt" in q[1]]
        look.eq(f"{side} most wickets", [int(q[1].split()[0]) for q in r], sorted(wk.values(), reverse=True)[:len(r)])
        for q in r:
            v = by[q[0]]
            look.text(f"{side} {q[0]} economy", q[2].replace("economy ", ""), per(sum(w.runs for w in v), sum(w.balls for w in v), 6), 2)
    every = bool(got.get("mu"))                   # (every game these players faced each other in, whoever for, is asked for)
    pool = look.t.matches if every else met
    for x, (bowls, bats) in zip(b.get("matchups") or [], ((opp, me), (me, opp))):
        for r in (x.get("rows") or [])[:4]:
            bowler, batter = r[0], r[1]
            last = lambda n: re.sub(r" \(.*\)$", "", n).split(" ", 1)[-1]      # noqa: E731
            n = sum(1 for m in pool for y in m.inns if every or y.team == bats for q in y.bat if q.player == batter and q.out and any(w.player == bowler and w.balls for w in y.bowl)
                    and re.search(rf"\bb {re.escape(last(bowler)[:1])}", q.how))
            look.eq(f"{bowler} got {batter} out no more often than the cards allow", r[2] <= n, True)
            meet = sum(1 for m in pool for y in m.inns if (every or y.team == bats) and any(q.player == batter and q.batted for q in y.bat) and any(w.player == bowler and w.balls for w in y.bowl))
            look.eq(f"{bowler} and {batter} met", r[4], meet)


@check("Preview: about them", "pages", "/api/preview")
def about(look, got):
    o = pv(look, got)
    if not o or not o[0].get("chase"):
        return
    b, me, opp, sec, ms = o
    t = look.t
    theirs = [m for m in ms if opp in m.teams]
    one, two = [m for m in theirs if m.inns and m.inns[0].team == opp], [m for m in theirs if m.inns and m.inns[0].team != opp]
    for r, g in zip(b["chase"]["rows"], (one, two)):
        said(look, r[0], r, g, opp)
    v = b.get("venues")
    if v:
        g = {"Home games": "home", "Away games": "away", "Neutral games": "neutral"}
        for r in next(iter(v.values()))["rows"]:
            said(look, r[0], r, [m for m in theirs if m.where(opp) == g[r[0]]], opp)
    if (b.get("big") or {}).get("rows"):
        dec = deciders(t, sec)
        for r in b["big"]["rows"]:
            said(look, r[0], r, [m for m in theirs if (m.knockout if r[0] == "Knockouts" else m.knockout and re.search(r"\bfinal\b", str(m.stage), re.I) and not re.search("semi|quarter", str(m.stage), re.I) if r[0] == "Finals" else m.id in dec)], opp)
    tr = b.get("trend")
    if tr:
        o_ = [m.side(opp) for m in theirs]
        look.eq("the last five", tr["last"], [{"N": "NR"}.get(x, x) for x in o_[-5:]])
        q = re.search(r"Win % last 5: (\S+) \(before that (\S+)\)", tr["line"])
        if q:
            look.text("the last five won", q[1], pct(theirs[-5:], opp), 0, "%")
            look.text("before that", q[2].rstrip(")"), pct(theirs[:-5], opp), 0, "%")
        q = re.search(r"rating (\d+) .*?, (\d+) of (\d+) here", tr["line"])
        if q:
            tab = table_at(t, sec)
            at = [n for n, _ in tab].index(opp)
            look.eq("the rating", tuple(map(int, q.groups())), (round(tab[at][1]), at + 1, len(tab)))
    mine = [i for i in innings(t)[0][sec] if i.team == opp]
    if b.get("how_out"):
        c = Counter(i.way for i in mine if i.out)
        n = sum(c.values())
        look.eq("how many were out", b["how_out"]["outs"], n)
        for r in b["how_out"]["rows"]:
            k = {"lbw": "lbw"}.get(r["label"].lower(), r["label"].lower())
            look.eq(f"out {k}", (r["n"], round(r["value"], 1)), (c[k], round(100 * c[k] / n, 1)) if abs(100 * c[k] / n * 10 % 1 - 0.5) > 0.02 else (r["n"], round(r["value"], 1)))
    if b.get("depth"):
        tot = sum(i.runs for i in mine)
        for r in b["depth"]["rows"]:
            lo, hi = map(int, re.search(r"\((\d+)[-–](\d+)\)", r["label"]).groups())
            x = sum(i.runs for i in mine if lo <= i.pos <= hi)
            look.eq(r["label"], r["runs"], x)
            look.eq(r["label"] + " share", r["value"], per(x, tot, 100), by=0.051)
    k = b.get("key_wicket")
    if k and k.get("rows"):
        kind, res = ms[0].kind, {m.id: m.side(opp) for m in theirs}
        each = defaultdict(Counter)
        for i in mine:
            each[i.p][i.m.id] += i.runs
        for r in k["rows"]:
            x = each[r[0]]
            w = lambda ids: per(sum(res[i] == "W" for i in ids), sum(res[i] in "WLD" for i in ids), 100)      # noqa: E731
            a, z = w([i for i, v in x.items() if v >= DECENT[kind]]), w([i for i, v in x.items() if v < DECENT[kind]])
            look.eq(f"{r[0]} matches", r[1], len(x))
            look.text(f"{r[0]} when", r[2], a, 0, "%")
            look.text(f"{r[0]} when not", r[3], z, 0, "%")
    a = b.get("attack")
    if a and a.get("rows"):
        by = defaultdict(list)
        for w, m, _ in spells(t)[0][sec]:
            if w.team == opp:
                by[w.player].append(w)
        for r in a["rows"]:
            v = by[r[0]]
            look.eq(f"{r[0]}", (r[1], r[2]), (len(v), sum(w.wkts for w in v)))
            look.text(f"{r[0]} economy", r[3], per(sum(w.runs for w in v), sum(w.balls for w in v), 6), 2)
            look.text(f"{r[0]} average", r[4], per(sum(w.runs for w in v), sum(w.wkts for w in v)), 1)
    g = b.get("big_players")
    if g and g.get("rows"):
        ids = {m.id for m in ms if m.knockout} | deciders(t, sec)
        for r in g["rows"]:
            p = r[0]
            look.eq(f"{p} big games", r[1], sum(m.id in ids and team_in(m, p) == opp for m in theirs))
            for on, col in ((True, 2), (False, 3)):
                x = [i for i in mine if i.p == p and (i.m.id in ids) == on]
                if r[col] != "–":
                    s = sum(i.runs for i in x)
                    look.eq(f"{p} {'big' if on else 'other'} runs", r[col].replace(",", "") if BEFORE else r[col], (f"{s} at " if BEFORE else f"{s:,} at ") + f"{ave(x):.1f}" if ave(x) is not None else f"{s} at –" if BEFORE else f"{s:,}, never out")


@check("Preview: side by side and your squad", "pages", "/api/preview")
def side(look, got):
    o = pv(look, got)
    if not o:
        return
    b, me, opp, sec, ms = o
    t = look.t
    s = b.get("sbs")
    if s and s.get("rows"):
        from charts import sides_in
        a = [sides_in(t, sec).get(x) for x in s["cols"][1:3]]          # (None: a side that hasn't played there yet)
        num = lambda v: v.replace("✓ ", "")      # noqa: E731
        for r in s["rows"]:
            f = {"Win %": ("win_pct", 0, "%"), "Runs per wicket (batting)": ("rpw_for", 1, ""), "Runs per wicket conceded": ("rpw_against", 1, ""), "Run rate": ("rr_for", 2, ""), "Economy": ("rr_against", 2, "")}.get(r[0])
            if f:
                for x, name, v in zip(a, s["cols"][1:3], r[1:3]):
                    look.text(f"{r[0]} {name}", num(v), x.measures()[f[0]][0] if x else None, f[1], f[2])
            elif r[0] in ("Win % batting first", "Win % chasing", "Win % batting second"):
                for x, v in zip(s["cols"][1:3], r[1:3]):
                    look.text(f"{r[0]} {x}", num(v), pct([m for m in ms if x in m.teams and m.inns and (m.inns[0].team == x) == (r[0] == "Win % batting first")], x), 0, "%")
            elif r[0] == "Wins in the last 5":
                for x, v in zip(s["cols"][1:3], r[1:3]):
                    look.eq(f"{r[0]} {x}", int(num(v)), sum(m.side(x) == "W" for m in [m for m in ms if x in m.teams][-5:]))
            elif r[0] == "Elo rating":
                tab = dict(table_at(t, sec))
                for x, v in zip(s["cols"][1:3], r[1:3]):
                    look.eq(f"{r[0]} {x}", int(num(v)), round(tab[x]))
    x = b.get("xi")
    if x and x.get("bat"):
        for r in x["bat"]["rows"]:
            every = [i for i in innings(t)[1].get(r[0], []) if i.section == sec]
            v = [i for i in every if i.opp == opp]
            look.eq(f"{r[0]} v them", (r[1], r[2]), (len(v), sum(i.runs for i in v)))
            c = {n: k for k, n in enumerate(x["bat"]["cols"])}
            look.text(f"{r[0]} average v them", r[c["Avg v them"]], ave(v), 1)
            look.text(f"{r[0]} average", r[c["Avg overall"]], ave(every), 1)
            if "SR overall" in c:
                look.text(f"{r[0]} rate v them", r[c["SR v them"]], per(sum(i.runs for i in v), sum(i.balls for i in v), 100), 0)
                look.text(f"{r[0]} rate", r[c["SR overall"]], per(sum(i.runs for i in every), sum(i.balls for i in every), 100), 0)
            m_ = lambda g: per(sum(i.runs for i in g), max(sum(i.out for i in g), 1)) * (1 if every[0].kind == "multi" else (per(sum(i.runs for i in g), sum(i.balls for i in g)) if any(i.balls for i in g) else math.nan))      # noqa: E731, B023
            look.fair(f"{r[0]} change", r[c["Change"]], (m_(v) / m_(every) - 1) * 100 if m_(every) else None)
    if x and x.get("bowl"):
        for r in x["bowl"]["rows"]:
            every = [w for w, m, _ in spells(t)[1].get(r[0], []) if m.section == sec]
            v = [w for w in every if w.opp == opp]
            look.eq(f"{r[0]} with the ball v them", (r[1], r[2]), (len(v), sum(w.wkts for w in v)))
            c = {n: k for k, n in enumerate(x["bowl"]["cols"])}
            look.text(f"{r[0]} bowling average v them", r[c["Avg v them"]], per(sum(w.runs for w in v), sum(w.wkts for w in v)), 1)
            look.text(f"{r[0]} bowling average", r[c["Avg overall"]], per(sum(w.runs for w in every), sum(w.wkts for w in every)), 1)
            if "Econ overall" in c:
                look.text(f"{r[0]} economy v them", r[c["Econ v them"]], per(sum(w.runs for w in v), sum(w.balls for w in v), 6), 2)
                look.text(f"{r[0]} economy", r[c["Econ overall"]], per(sum(w.runs for w in every), sum(w.balls for w in every), 6), 2)
            m_ = lambda g: per(sum(w.runs for w in g), sum(w.wkts for w in g)) and per(sum(w.runs for w in g), sum(w.wkts for w in g)) * (sum(w.runs for w in g) / max(sum(w.balls for w in g), 1) if "Econ overall" in c else 1)      # noqa: E731, B023
            look.fair(f"{r[0]} change with the ball", r[c["Change"]], (m_(v) / m_(every) - 1) * 100 if m_(every) and m_(v) is not None else None)


@check("Preview: the plan's records", "pages", "/api/preview")
def plan(look, got):
    o = pv(look, got)
    if not o or not o[0].get("toss"):
        return
    b, me, opp, sec, ms = o
    t = look.t
    host = t.career.matches.set_index(t.career.matches.match_id.astype(str)).hosted_in.fillna("").to_dict() if "hosted_in" in t.career.matches else {}
    at = {"Home": lambda m: not m.neutral and m.home == me, "Away": lambda m: not m.neutral and m.home == opp, "Neutral": lambda m: m.neutral}
    kind = {"Home": ("home", "away"), "Away": ("away", "home"), "Neutral": ("neutral", "neutral")}           # (your home is an away game for them)
    words = {"home": "at home", "away": "away from home", "neutral": "on neutral grounds"}
    multi = ms[0].kind == "multi"
    done = [m for m in ms if m.how in (("win", "draw", "tie") if BEFORE else ("win", "draw")) and not m.rain and m.inns]          # (a tie is neither won nor lost)
    if "venues" not in b["toss"]:
        return look.eq("no toss to call", bool(b["toss"].get("none")), True)
    for v, x in b["toss"]["venues"].items():
        for line in x["lines"]:
            q = re.match(r"(.+?) ((?:in|on|at|away from) .+?): (?:no games yet|batting first (?:won (\d+) of (\d+) \((\d+)%\)|no games yet)(?:, (?:chasing|batting second) (?:won (\d+) of (\d+) \((\d+)%\)|no games yet))?)", line)
            if not q:
                look.eq(f"{v}: a line read", line.startswith("No games "), True)
                if len(x["lines"]) == 1:             # (nobody has played there: said once)
                    look.eq(f"{v}: nobody has played there", [m.id for m in done if at[v](m) or (me in m.teams and m.where(me) == kind[v][0]) or (opp in m.teams and m.where(opp) == kind[v][1])], [])
                continue
            n = lambda i: int(q[i] or 0)      # noqa: E731
            if q[1] == "Every side":
                here = [m for m in done if at[v](m)]
                look.eq(f"{v}: every side", (n(3), n(4)), (sum(m.winner == m.inns[0].team for m in here), len(here)))
            elif q[1] in (me, opp):
                w = kind[v][q[1] == opp and me != opp]
                here = [m for m in done if q[1] in m.teams and m.where(q[1]) == w]
                f, s = [m for m in here if m.inns[0].team == q[1]], [m for m in here if m.inns[0].team != q[1]]
                look.eq(f"{v}: {q[1]} batting first and second", (n(3), n(4), n(6), n(7)), (sum(m.winner == q[1] for m in f), len(f), sum(m.winner == q[1] for m in s), len(s)))
                if not BEFORE:
                    look.eq(f"{v}: {q[1]}, the words say which games", q[2], words[w])
    k = (b.get("key_batters") or {}).get("key")
    for r in (k or {}).get("rows", []):
        g = [i for i in innings(t)[1].get(r[0], []) if i.section == sec]
        look.eq(f"{r[0]}", (r[2], r[3]), (len(g), sum(i.runs for i in g)))
        look.text(f"{r[0]} average", r[4], ave(g), 1)
        look.eq(f"{r[0]} last five", r[6 if not multi else 5], " ".join(f"{i.runs}{'' if i.out else '*'}" for i in g[-5:]))
    tt = b.get("their_totals")
    if tt and not multi:
        full = [m for m in ms if m.how in ("win", "draw", "tie") and not m.rain and m.inns]          # (a tie's totals are totals like any other)
        for v, x in tt["venues"].items():
            here = [m for m in full if opp in m.teams and (v == "All" or m.where(opp) == kind[v][1])]
            for line in x["lines"]:
                q = re.search(r"(Batting|Bowling) first they (?:make|keep sides to) ([\d,]+) \((\d+) game", line)
                if q:
                    g = [m.inns[0].runs for m in here if (m.inns[0].team == opp) == (q[1] == "Batting")]
                    look.eq(f"{v}: {q[1].lower()} first", (abs(int(q[2].replace(',', '')) - sum(g) / len(g)) <= 0.5 if g else None, int(q[3])), (True, len(g)))
    assert high and host is not None


@check("Preview: head to head, home and away", "pages", "/api/preview")
def where(look, got):
    o = pv(look, got)
    if not o or not o[0].get("where"):
        return
    b, me, opp, sec, ms = o
    for w in ("home", "away", "neutral"):
        c = Counter(m.side(opp) for m in ms if opp in m.teams and m.where(opp) == w)
        r = b["where"][w]
        look.eq(f"{opp} {w}", (r["played"], r["won"], r["lost"], r["drawn"], r["other"]), (sum(c.values()), c["W"], c["L"], c["D"], c["T"] + c["N"]))

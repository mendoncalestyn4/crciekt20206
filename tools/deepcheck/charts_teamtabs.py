"""The Team page's other tabs counted again (see charts.py): how they win (batting first or chasing, the recipe, close games, starts, targets, thrashings, comfortable chases), opponents and
stages (stages, after a win and after a defeat, every opponent, home fortresses, revenge, the map), the halves of a season, series (first blood, deciders, second innings, follow-ons and
declarations), the results, and the eras' own figures. Each by what the page itself says it counts: its bars are read off its own labels."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import check, mine_in, per, picked
from charts_preview import rec
from truth import BEFORE

MULTI = "multi"


def tab(look, got, name: str):
    """(the tab's body, team, its competition's matches, the side's own) of one competition, whole career, any ground; None otherwise."""
    pg = got.get("page") or {}
    if look.path != "/api/team" or pg.get("tab") != name or len(pg.get("ticked") or []) != 1 or not pg.get("body"):
        return None
    look.t = picked(look.t, pg)
    sec, team = pg["ticked"][0], pg["team"]
    return pg["body"], team, [m for m in look.t.matches if m.section == sec], mine_in(look.t, [sec], team)


def told(ms, team, draws: bool) -> str:
    """The record as a row says it: with the draws in it when any row of the table has one."""
    c = Counter(m.side(team) for m in ms)
    s = f"{c['W']}–{c['D']}–{c['L']}" if draws else f"{c['W']}–{c['L']}"
    more = [f"{c[k]} {w}" for k, w in (("T", "tied"), ("N", "NR")) if c[k]]
    return s + (f" ({', '.join(more)})" if more else "")


def won(ms, team):
    c = Counter(m.side(team) for m in ms)
    return per(c["W"], c["W"] + c["L"] + c["D"], 100)


def rows_as(look, what: str, tb, groups: list, team, at: dict):
    """A table of records: `groups` (label, matches) in its order; `at`: which column has the record, the win % and how many there were."""
    if not tb:
        return
    draws = any(m.side(team) == "D" for _, g in groups for m in g)
    look.eq(f"{what}: the rows", [r[0] for r in tb["rows"]], [g for g, _ in groups])
    for r, (label, g) in zip(tb["rows"], groups):
        if "n" in at:
            look.eq(f"{what} {label} played", int(str(r[at["n"]]).replace(",", "")), len(g))
        if "rec" in at:
            look.eq(f"{what} {label} record", r[at["rec"]], told(g, team, draws))
        if "pct" in at:
            look.text(f"{what} {label} win %", r[at["pct"]], won(g, team), 0, "%")


def firsts(m) -> dict:
    """{side: its first innings of the match}."""
    out = {}
    for x in m.inns:
        out.setdefault(x.team, x)
    return out


def opening(x) -> int | None:
    """The opening stand of an innings: to the first wicket, or the whole of it when none fell."""
    return x.falls[0][1] if x.falls else x.runs if x.balls or x.runs else None


@check("Team: batting first or chasing, close games, starts", "pages teams", "")
def wins(look, got):
    o = tab(look, got, "How they win")
    if not o:
        return
    b, team, every, mine = o
    kind = every[0].kind
    bf = b.get("bat_first")
    if bf and bf.get("rows"):
        r = bf["rows"][0]
        bat = lambda ms, t, first: [m for m in ms if m.inns and (m.inns[0].team == t) == first]      # noqa: E731
        for k, first in (("first", True), ("second", False)):
            g = bat(mine, team, first)
            c = Counter(m.side(team) for m in g)
            look.eq(f"{k} record", (r[k]["won"], r[k]["lost"], r[k]["drawn"], r[k]["decided"]), (c["W"], c["L"], c["D"], c["W"] + c["L"] + c["D"]))
            look.eq(f"{k} %", r[k]["pct"], won(g, team), 0.0051)
            e = Counter(m.side(t) for m in every if m.inns for t in m.teams if (m.inns[0].team == t) == first)
            look.eq(f"{k} every side", r[k]["every"], per(e["W"], e["W"] + e["L"] + e["D"], 100), 0.0051)
        rows_as(look, "batting first", bf.get("table"), [(q[0], bat(mine, team, q[0] == "Batting first")) for q in bf["table"]["rows"]], team, dict(rec=2, pct=3))
    c = b.get("close")
    if c and c.get("rows"):
        top = int(re.search(r"under (\d+) runs", c["right"])[1])
        near = [m for m in mine if m.how == "tie" or (m.how == "win" and m.by == "runs" and m.margin is not None and m.margin < top and not m.innings_win) or
                (m.how == "win" and m.by == "wickets" and m.margin is not None and m.margin <= 2)]
        ids = {m.id for m in near}
        rows_as(look, "close", c, [("Close games", near), ("Other games", [m for m in mine if m.id not in ids])], team, dict(rec=1, pct=2))
        if c.get("games"):
            want = [m.id for m in near[::-1]][:len(c["games"]["rows"])]
            look.eq("the latest close ones", sorted(c["games"]["links"]), sorted(want)) if len({m.date for m in near}) == len(near) else None
    s = b.get("start")
    if s and s.get("rows"):
        lab = [q[0] for q in s["rows"]]
        hi = next((int(re.search(r"\d+", q)[0]) for q in lab if "or more" in q), None)
        lo = next((int(re.search(r"\d+", q)[0]) for q in lab if q.startswith("under")), None)
        if hi and lo:
            first = {m.id: opening(firsts(m)[team]) for m in mine if team in firsts(m)}
            pick = lambda f: [m for m in mine if first.get(m.id) is not None and f(first[m.id])]      # noqa: E731
            groups = [(f"at {hi} or more", pick(lambda v: v >= hi)), (f"between {lo} and {hi - 1}", pick(lambda v: lo <= v < hi)), (f"under {lo}", pick(lambda v: v < lo))]
            rows_as(look, "start", s, groups, team, dict(rec=1, pct=2))
            e = {}
            for f, key in ((lambda v: v >= hi, "or more"), (lambda v: lo <= v < hi, "between"), (lambda v: v < lo, "under")):
                n = Counter(m.side(t) for m in every for t, x in firsts(m).items() if (v := opening(x)) is not None and f(v))
                e[key] = per(n["W"], n["W"] + n["L"] + n["D"], 100)
            for q in s["rows"]:
                look.text(f"start, every side, {q[0]}", q[3], next(v for k, v in e.items() if k in q[0]), 0, "%")
    t = b.get("targets")
    if t and t.get("rows"):
        def target(m):
            if m.how == "no result" or m.rain:
                return None
            if kind == MULTI:
                x = [y for y in m.inns if y.no == 4]
                return None if not x else (sum(y.runs for y in m.inns if y.team != x[0].team) - sum(y.runs for y in m.inns if y.team == x[0].team and y.no < 4) + 1, x[0].team)
            return (m.inns[0].runs, m.inns[1].team) if len(m.inns) > 1 else None
        band = lambda s_: (0, int(re.search(r"\d+", s_)[0]) - 1) if s_.startswith("Under") else (int(s_[:-1]), 10 ** 6) if s_.endswith("+") else tuple(map(int, s_.split("–")))      # noqa: E731
        for q in t["rows"]:
            lo, hi = band(q[0])
            here = [(m, w) for m in every if (z := target(m)) and lo <= z[0] <= hi for w in [z[1]]]
            for k, (col, chasing) in enumerate(((1, True), (4, False))):
                g = [m for m, w in here if team in m.teams and (w == team) == chasing and look.t.counts(m, team)]
                c = Counter(m.side(team) for m in g)
                look.eq(f"{'chasing' if chasing else 'defending'} {q[0]}", q[col], (f"{c['W']}/{len(g)}" + (f" ({c['T']} tied)" if c["T"] else "")) if g else "–")
                look.text(f"{'chasing' if chasing else 'defending'} {q[0]} %", q[col + 1], won(g, team), 0, "%")
                n = Counter(m.side(w if chasing else m.other(w)) for m, w in here)
                look.text(f"{'chasing' if chasing else 'defending'} {q[0]}, every side", q[col + 2], per(n["W"], n["W"] + n["L"] + n["D"], 100), 0, "%")
    d = b.get("dominance")
    if d and d.get("rows"):
        c = Counter(m.side(team) for m in mine)
        extra = Counter(("W" if m.tiebreak == team else "L") for m in mine if m.how == "tie" and m.tiebreak) if BEFORE else Counter()
        look.eq("the wins and the defeats", (sum(d["rows"][0][1:]), sum(d["rows"][1][1:])), (c["W"] + extra["W"], c["L"] + extra["L"]))
        bar = [int(x) for x in re.findall(r"(\d+)\+ runs|under (\d+) runs", d["note"]) for x in x if x]
        if kind == MULTI and len(bar) == 2:
            wk = int(re.search(r"(\d+)\+ wickets", d["note"])[1])
            size = lambda m: ("thrash" if m.innings_win or (m.by == "runs" and m.margin >= bar[0]) or (m.by == "wickets" and m.margin >= wk) else      # noqa: E731
                              "scrape" if (m.by == "runs" and m.margin < bar[1]) or (m.by == "wickets" and m.margin <= 2) else "fine")
            for row, k in zip(d["rows"], "WL"):
                n = Counter(size(m) for m in mine if m.side(team) == k)
                look.eq(f"{row[0]} by size", row[1:], [n["thrash"], n["fine"], n["scrape"]])
    ch = b.get("chases")
    if ch and ch.get("rows"):
        balls = {"The Hundred": 100, "Hundred": 100}.get(every[0].format, {"t20": 120, "one": 300}.get(kind))
        last = 5 if balls == 100 else 6
        win = [(m, balls - m.inns[-1].balls, m.margin) for m in every if m.how == "win" and m.by == "wickets" and not m.rain and m.inns and m.inns[-1].balls]
        for k, g in ((1, [x for x in win if x[0].winner == team and look.t.counts(x[0], team)]), (2, win)):
            col = [r[k] for r in ch["rows"]]
            n = len(g)
            look.eq(f"chases won ({k})", col[0], f"{n:,}")
            if n:
                look.text(f"balls to spare ({k})", col[1], sum(x[1] for x in g) / n, 1)
                look.text(f"wickets in hand ({k})", col[2], sum(x[2] for x in g) / n, 1)
                a = sum(x[1] <= last for x in g)
                look.eq(f"in the last over ({k})", col[3], f"{a} ({a / n * 100:.0f}%)")


@check("Team: the winning recipe", "pages teams", "")
def recipe(look, got):
    o = tab(look, got, "How they win")
    if not o or not (o[0].get("recipe") or {}).get("rows"):
        return
    b, team, every, mine = o
    fine = [m for m in mine if m.how in (("win", "draw", "tie") if BEFORE else ("win", "draw"))]
    all_first = sorted(x.runs for m in every for x in firsts(m).values())
    mid = lambda v: (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2      # noqa: E731
    par, given = mid(all_first), mid(sorted(x.extras for m in every for x in m.inns if x.extras is not None))
    for r in b["recipe"]["rows"]:
        s = r[0]
        n = int(re.search(r"\d+", s)[0]) if re.search(r"\d+", s) else 0
        f = (lambda m: team in firsts(m) and (opening(firsts(m)[team]) or 0) >= n) if s.startswith("An opening") else \
            (lambda m: any(p.runs >= n for x in m.listed if x.team == team for p in x.bat if p.batted)) if s.startswith("A batter") else \
            (lambda m: any(w.wkts >= n for x in m.inns if x.opp == team or x.team != team for w in x.bowl)) if s.startswith("A bowler") else \
            (lambda m: team in firsts(m) and firsts(m)[team].runs > par) if s.startswith("A first-innings") else \
            (lambda m: m.other(team) in firsts(m) and firsts(m)[m.other(team)].runs < par) if s.startswith("Keeping") else \
            (lambda m: any(x.team != team for x in m.inns) and sum(x.extras or 0 for x in m.inns if x.team != team) < given) if s.startswith("Giving") else \
            (lambda m: bool(m.inns) and m.inns[0].team == team)
        yes, no = [m for m in fine if f(m)], [m for m in fine if not f(m)]
        p = lambda g: per(sum(m.winner == team for m in g), len(g), 100)      # noqa: E731
        look.eq(f"{s}: games with it and without", (r[2], r[4]), (len(yes), len(no)))
        look.text(f"{s}: won with it", r[1], p(yes), 0, "%")
        look.text(f"{s}: won without", r[3], p(no), 0, "%")
        if yes and no:
            look.eq(f"{s}: difference", abs(int(re.search(r"\d+", r[5])[0]) - abs(p(yes) - p(no))) <= 0.5 + 1e-9, True)
    d = [abs(int(re.search(r"\d+", r[5])[0])) for r in b["recipe"]["rows"]]
    look.eq("the biggest difference first", d, sorted(d, reverse=True))


@check("Team: opponents, stages, after a win, the map", "pages teams", "")
def opponents(look, got):
    o = tab(look, got, "Opponents and stages")
    if not o:
        return
    b, team, every, mine = o
    st = b.get("stages")
    if st and st.get("rows"):
        name = {"League games": lambda m: not m.knockout, "Knockouts (all)": lambda m: m.knockout, "Finals": lambda m: m.stage == "Final", "Semi-finals": lambda m: m.stage == "Semi-final"}
        for r in st["rows"]:
            if r[0] in name:
                g = [m for m in mine if name[r[0]](m)]
                look.eq(f"{r[0]} played", r[1], len(g))
                look.text(f"{r[0]} win %", r[3], won(g, team), 0, "%")
    bo = b.get("bounce")
    if bo and bo.get("rows"):
        after = defaultdict(list)
        real = [m for m in every if team in m.teams]                # (the game before it may have been on any ground)
        for a, z in zip(real, real[1:]):
            if look.t.counts(z, team):
                after[a.side(team)].append(z)
        for r in bo["rows"]:
            g = after[{"After a win": "W", "After a loss": "L", "After a draw": "D"}[r[0]]]
            look.eq(f"{r[0]} played", r[1], len(g))
            look.text(f"{r[0]} win %", r[3], won(g, team), 0, "%")
    op = b.get("opponents")
    if op and op.get("rows"):
        by = defaultdict(list)
        for m in mine:
            by[m.other(team)].append(m)
        look.eq("every opponent", sorted(r[0] for r in op["rows"]), sorted(by))
        draws = any(m.side(team) == "D" for m in mine)
        for r in op["rows"]:
            g = by[r[0]]
            look.eq(f"v {r[0]}", (r[1], r[2], r[4]), (len(g), told(g, team, draws), f"{(max(m.date for m in g)).day} {max(m.date for m in g):%b %Y}"))
            look.text(f"v {r[0]} win %", r[3], won(g, team), 0, "%")
    f = b.get("fortress")
    if f and f.get("none") and not f["none"].startswith("No home games"):
        look.eq("no home game with a result", any(m.how in ("win", "draw") for m in every if not m.neutral), False)
    if f and f.get("rows"):
        home = defaultdict(list)
        for m in every:
            if not m.neutral:
                home[m.home].append(m)
        n = Counter(m.side(m.home) for g in home.values() for m in g)
        usual = per(n["W"], n["W"] + n["L"] + n["D"], 100)
        look.eq("the average home side", int(re.search(r"wins (\d+)%", f["note"])[1]), round(usual - 1e-9), 1)
        for r in f["rows"]:
            g = home[r[0]]
            look.eq(f"{r[0]} at home", r[1], told(g, r[0], any(x["D"] for x in [n])))
            look.text(f"{r[0]} at home %", r[2], won(g, r[0]), 0, "%")
    rv = b.get("revenge")
    if rv and rv.get("rows"):
        last, a, z = {}, [], []
        for m in every:
            if team in m.teams:
                if look.t.counts(m, team):
                    (a if last.get(m.other(team)) == "L" else z).append(m)
                last[m.other(team)] = m.side(team)
        rows_as(look, "revenge", rv, [("Revenge games", a), ("Every other game", z)], team, dict(rec=1, pct=2))
    mp = b.get("map")
    if mp:
        places = [*mp["places"], *([mp["nowhere"]] if mp.get("nowhere") else [])]
        look.eq("every match is on the map", sorted(g["id"] for p in places for g in p["games"]), sorted(m.id for m in mine))
        for p in places:
            g = [look.t.by_id[x["id"]] for x in p["games"]]
            c = Counter(m.side(team) for m in g)
            look.eq(f"{p['place'] or 'nowhere'}", (p["played"], p["won"], p["lost"], p["drawn"], p["tied"], p["no_result"]), (len(g), c["W"], c["L"], c["D"], c["T"], c["N"]))
            look.eq(f"{p['place'] or 'nowhere'} %", p["pct"], per(c["W"], c["W"] + c["L"] + (0 if BEFORE else c["D"]), 100), 0.0051)


@check("Team: the halves of a season, series, results", "pages teams", "")
def seasons(look, got):
    if o := tab(look, got, "Season"):
        b, team, every, mine = o
        h = b.get("halves")
        if h and h.get("rows"):
            by = defaultdict(list)
            for m in mine:
                if not m.knockout:
                    by[m.season].append(m)
            whole = [[], []]
            draws = any(m.side(team) == "D" for g in by.values() for m in g)
            for r in h["rows"]:
                if r[0] in by:
                    g = by[r[0]]
                    k = (len(g) + 1) // 2                    # (the first half has the odd game)
                    one, two = g[:k], g[k:]
                    whole[0] += one
                    whole[1] += two
                else:
                    one, two = whole
                look.eq(f"{r[0]} halves", (r[1], r[3]), (told(one, team, draws), told(two, team, draws)))
                look.text(f"{r[0]} first half %", r[2], won(one, team), 0, "%")
                look.text(f"{r[0]} second half %", r[4], won(two, team), 0, "%")
    if o := tab(look, got, "Results"):
        b, team, every, mine = o
        r = b.get("results")
        if r and r.get("rows"):
            look.eq("every result, the latest first", r["links"], [m.id for m in mine[::-1]])
            for row, m in zip(r["rows"], mine[::-1]):
                q = dict(zip(r["cols"], row))
                look.eq(f"{m.id}", (q["Date"], q["Opponent"], q["Venue"], q["Batted"], q[""]), (f"{m.date.day} {m.date:%b %Y}", m.other(team), m.where(team).capitalize(),
                                                                  "–" if not m.inns else "Batted first" if m.inns[0].team == team else ("Batting second", "Chasing")[m.kind != MULTI] if BEFORE else ("Batted second", "Chased")[m.kind != MULTI],
                                                                  {"N": "NR"}.get(m.side(team), m.side(team))))
    if o := tab(look, got, "Series and Tests"):
        b, team, every, mine = o
        c = look.t.career.matches
        sid, length = dict(zip(c.match_id.astype(str), c.series_id.fillna(""))), dict(zip(c.match_id.astype(str), c.series_length))
        by = defaultdict(list)
        for m in every:
            if sid[m.id]:
                by[sid[m.id]].append(m)
        size = lambda g: int(length[g[0].id]) if length[g[0].id] == length[g[0].id] and length[g[0].id] is not None else len(g)      # noqa: E731
        got_ = lambda m, t: "W" if (m.winner or m.tiebreak) == t else "L" if (m.winner or m.tiebreak) else m.side(t)      # noqa: E731  (a super-over win counts in a series)

        def score(g, t):
            return sum(got_(m, t) == "W" for m in g), sum(got_(m, t) == "L" for m in g)

        def blood(t_, k):
            n = Counter()
            for g in by.values():
                if len({x for m in g for x in m.teams}) != 2:
                    continue
                for t in g[0].teams if t_ is None else [t_]:
                    if t_ is not None and not look.t.counts(g[0], t):          # (home or away picked: the series begun there)
                        continue
                    if t in g[0].teams and size(g) > 1 and len(g) >= size(g) and got_(g[0], t) == k:
                        w, lo = score(g, t)
                        n["won" if w > lo else "lost" if w < lo else "drawn"] += 1
            return n
        fb = b.get("first_blood")
        for r in (fb or {}).get("rows", []):
            k = {"Won the first match": "W", "Lost the first match": "L", "Drew the first match": "D"}[r[0]]
            n, e = blood(team, k), blood(None, k)
            look.eq(r[0], (r[1], r[2]), (sum(n.values()), f"{n['won']}–{n['drawn']}–{n['lost']}"))
            look.text(f"{r[0]} series won", r[3], per(n["won"], sum(n.values()), 100), 0, "%")
            look.text(f"{r[0]} series won, every side", r[4], per(e["won"], sum(e.values()), 100), 0, "%")
        de = b.get("deciders")
        if de and de.get("rows"):
            groups = defaultdict(list)
            for g in by.values():
                if team not in g[0].teams or len({x for m in g for x in m.teams}) != 2:
                    continue
                w = lo = 0
                for k, m in enumerate(g):
                    left = size(g) - k                      # (this one counted)
                    what = "Dead rubbers" if abs(w - lo) > left else "Deciders" if left == 1 and w == lo and size(g) > 1 else "Other live games"
                    if look.t.counts(m, team):
                        groups[what].append(m)
                    w, lo = w + (got_(m, team) == "W"), lo + (got_(m, team) == "L")
            for r in de["rows"]:
                look.eq(f"{r[0]} played", r[1], len(groups[r[0]]))
                look.text(f"{r[0]} win %", r[3], won(groups[r[0]], team), 0, "%")
        si = b.get("second_innings")
        for r in (si or {}).get("rows", []):
            sec = [x for m in every for x in m.inns if x.team == r[0] and sum(y.team == r[0] for y in m.inns[:m.inns.index(x)]) == 1]
            four = [m for m in every if len(m.inns) > 3 and m.inns[3].team == r[0]]
            n = Counter(m.side(r[0]) for m in four)
            look.eq(f"{r[0]} second innings", (r[1], r[3], r[4], r[5]), (len(sec), sum(x.all_out and x.runs < 200 for x in sec), len(four), f"{n['W']}–{n['D']}–{n['L']}"))
            look.text(f"{r[0]} second innings, on average", r[2], per(sum(x.runs for x in sec), len(sec)), 0)
        fo = b.get("follow_on")
        if fo and fo.get("rows"):
            what = defaultdict(list)
            for m in mine:
                order = [x.team for x in m.inns]
                if len(order) > 2 and order[1] == order[2]:
                    what["Enforced the follow-on" if order[0] == team else "Made to follow on"].append(m)
                for k, x in enumerate(m.inns, start=1):
                    if x.declared and x.team == team:
                        what[f"Declared in the {['1st', '2nd', '3rd', '4th'][k - 1]} innings"].append(m)
            look.eq("follow-ons and declarations", sorted(r[0] for r in fo["rows"]), sorted(what))
            for r in fo["rows"]:
                g = what[r[0]]
                n = Counter(m.side(team) for m in g)
                look.eq(r[0], (r[1], r[2]), (len(g), f"{n['W']}–{n['D']}–{n['L']}"))
                look.text(f"{r[0]} win %", r[3], per(n["W"], len(g) if BEFORE else n["W"] + n["L"] + n["D"], 100), 0, "%")


@check("Team: the eras", "pages teams", "")
def eras(look, got):
    o = tab(look, got, "Eras")
    if not o or not (o[0].get("eras") or {}).get("blocks"):
        return
    b, team, _, _ = o
    mine = mine_in(look.t.of, got["page"]["ticked"], team)                 # (the eras are of the whole career, on every ground)
    for bl in b["eras"]["blocks"]:
        for e in bl["eras"]:
            g = [m for m in mine if m.season in e["seasons"]]
            c = Counter(m.side(team) for m in g)
            look.eq(f"{e['name']} record", (e["matches"], e["won"], e["lost"]), (len(g), c["W"], c["L"]))
            if not BEFORE:
                look.eq(f"{e['name']} adds up", e["won"] + e["lost"] + e["drawn"] + e["tied"] + e["no_result"], e["matches"])
            look.eq(f"{e['name']} %", e["win_pct"], per(c["W"], c["W"] + c["L"] + c["D"] + (c["T"] if BEFORE else 0), 100), 0.0501)
            runs, wk = Counter(), Counter()
            for m in g:
                for x in m.listed:
                    for p in x.bat:
                        if p.batted and x.team == team:
                            runs[p.player] += p.runs
                    for w in x.bowl:
                        if w.team == team:
                            wk[w.player] += w.wkts
            for k, n in (("runs", runs), ("wickets", wk)):
                look.eq(f"{e['name']} most {k}", [x["value"] for x in e[k]], sorted((v for v in n.values() if v), reverse=True)[:len(e[k])])
                look.eq(f"{e['name']} who has the most {k}", all(n[x["player"]] == x["value"] for x in e[k]), True)
            q = re.match(r"(\d+)% in their other seasons here \(([\d,]+) game", e["outside"] or "")
            if q:
                z = [m for m in mine if m.season not in e["seasons"] and m.how in (("win", "draw", "tie") if BEFORE else ("win", "draw"))]
                look.eq(f"{e['name']} otherwise", int(q[2].replace(",", "")), len(z))
                look.eq(f"{e['name']} otherwise %", abs(int(q[1]) - per(sum(m.winner == team for m in z), len(z), 100)) <= 0.5 + 1e-9, True)

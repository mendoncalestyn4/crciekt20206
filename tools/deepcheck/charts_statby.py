"""Stat by stat counted again, every choice of it (see charts.py): each of its figures for everybody, over the seasons, competitions, teams, opponents, venues, results, innings and places in the
order that are picked; who qualifies, the places, the figure each is set against, each competition (or season) against its own average, and the last season's change."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from math import ceil

from charts import check
from charts_compare import COUNTS, RATES, WICKET, Bat, Bowl
from charts_players import innings, spells
from truth import BEFORE

GROUPS = {"Openers (1–2)": {1, 2}, "No. 3": {3}, "4 and 5": {4, 5}, "6 and 7": {6, 7}, "8 to 11": {8, 9, 10, 11}}
FIRST = {"Batting": {"t20": [0, 20, 30, 60, 100], "one": [0, 40, 60, 120, 200], "multi": [0, 60, 100, 200, 400]},
         "Bowling": {"t20": [0, 20, 36, 60, 120], "one": [0, 30, 60, 120, 240], "multi": [0, 60, 120, 240, 480]}}
ROUND = [1, 2, 3, 4, 5, 8, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 400, 500]
LESS = {"Batting": {"ducks"}, "Bowling": {"economy", "strike_rate", "average"}}
ADDED = {"Batting": "runs_above_average", "Bowling": "runs_saved"}
PER = {"sixes": "balls", "wickets": "balls", "maidens": "maiden_balls"}      # what a count is for every so many of (the others: every innings)


def lines(t, got, secs=None, seasons=None):
    """(everybody's rows the average is made of, the rows that count) under the page's picks: a batter's innings or a bowler's spell with its match."""
    secs, bat = secs or got["ticked"], got["disc"] == "Batting"
    seasons = seasons or got["picked_seasons"]
    where = {v.lower() for v in got["picked_venues"]}
    at = {p for g in got["picked_groups"] for p in GROUPS[g]} | set(got["picked_single"])
    nos = {int(x) for x in got["picked_innings"]}
    every = []
    for s in secs:
        for r in (((i, i.m, i.x, i.team, i.opp, i.p) for i in innings(t)[0][s]) if bat else ((w, m, x, w.team, w.opp, w.player) for w, m, x in spells(t)[0][s])):
            one, m, x, team, opp, p = r
            if (seasons and m.season not in seasons or got["picked_events"] and m.event not in got["picked_events"] or where and m.where(team) not in where or nos and x.no not in nos
                    or at and bat and one.pos not in at):
                continue
            every.append(r)

    def own(r):
        one, m, x, team, opp, p = r
        if got["picked_teams"] and team not in got["picked_teams"] or got["picked_opps"] and opp not in got["picked_opps"]:
            return False
        res = got["result"]
        return not res or (m.how == "win" and (m.winner == team) == (res == "won") if res in ("won", "lost") else m.inns[0].team != team)
    return every, [r for r in every if own(r)]


def tally(rows, bat: bool) -> dict:
    out = defaultdict(Bat if bat else Bowl)
    for r in rows:
        out[r[-1]].add(r[0])
        out[""].add(r[0])
    return out


def together(outs: Counter) -> dict:
    """{place: the places it goes with}: one with 20 times out by itself, a thinner one with the next, the last ones with those before."""
    groups, now, n = [], [], 0
    for p in range(1, 13):
        now.append(p)
        n += outs[p]
        if n >= 20:
            groups.append(now)
            now, n = [], 0
    if now:
        if groups:
            groups[-1] = groups[-1] + now
        else:
            groups.append(now)
    return {p: tuple(g) for g in groups for p in g}


def added(every, rows, kind: str, bat: bool) -> dict:
    """{player: the runs they added (or saved)} against the usual at their place in the order (or the usual bowler)."""
    out = defaultdict(float)
    for x, v in added_each(every, rows, kind, bat):
        out[x[-1]] += v
    return out


def added_each(every, rows, kind: str, bat: bool) -> list:
    """[(the innings or the spell, the runs it added or saved)]."""
    out = []
    if not bat:
        b, r, w = (sum(getattr(x[0], k) for x in every) for k in ("balls", "runs", "wkts"))
        for x in rows:
            if x[0].balls:
                s = x[0]
                out.append((x, s.wkts * r / w - s.runs if kind == "multi" and w else (s.balls * r / b - s.runs) + (s.wkts - s.balls * w / b) * WICKET[kind] if kind != "multi" else 0.0))
        return out
    outs = Counter()
    for x in every:
        outs[min(x[0].pos, 12)] += bool(x[0].out)
    where, tot = together(outs), defaultdict(lambda: [0, 0, 0])
    for x in every:
        q = tot[where[min(x[0].pos, 12)]]
        q[0], q[1], q[2] = q[0] + x[0].runs, q[1] + x[0].balls, q[2] + bool(x[0].out)
    for x in rows:
        i = x[0]
        r, b, o = tot[where[min(i.pos, 12)]]
        if kind == "multi":
            if o:
                out.append((x, i.runs - bool(i.out) * r / o))
        elif b:
            out.append((x, i.runs - i.balls * r / b + (i.balls * o / b - bool(i.out)) * WICKET[kind]))
        else:                      # (nobody has faced a ball there: nothing is usual, so nobody's added anything to it)
            out.append((x, float("nan")))
    return out


def mode_kind(ms) -> str:
    """The length most of these matches have (by format: of two as many, the first by name)."""
    c = Counter(m.format for m in ms)
    top = max(c.values())
    f = min(k for k, v in c.items() if v == top)
    return next(m.kind for m in ms if m.format == f)


def matches_in(t, got, secs, seasons=None):
    seasons = seasons or got["picked_seasons"]
    return [m for m in t.matches if m.section in secs and (not seasons or m.season in seasons) and (not got["picked_events"] or m.event in got["picked_events"])]


def stands_broken(t, got, secs, seasons, everybody: bool = False) -> Counter:
    """{bowler: stands of 50 and more they ended} under every pick (`everybody`: without the teams, opponents and results: what's usual there)."""
    from charts_marks import enders
    out, where, nos = Counter(), {v.lower() for v in got["picked_venues"]}, {int(x) for x in got["picked_innings"]}
    for m in matches_in(t, got, secs, seasons):
        for x in m.inns:
            if where and m.where(x.opp) not in where or nos and x.no not in nos:
                continue
            res = got["result"]
            if not everybody and (got["picked_teams"] and x.opp not in got["picked_teams"] or got["picked_opps"] and x.team not in got["picked_opps"]
                                  or res in ("won", "lost") and not (m.how == "win" and (m.winner == x.opp) == (res == "won")) or res == "chasing" and m.inns[0].team == x.opp):
                continue
            for p, _ in enders(x):
                out[p] += 1
    return out


def figures(t, got, stat: str, secs, seasons=None) -> tuple[dict, dict, dict]:
    """({player: the figure}, {player: balls}, {player: what they did}) under the picks, everybody ticked thrown together."""
    bat = got["disc"] == "Batting"
    every, rows = lines(t, got, secs, seasons)
    who = tally(rows, bat)
    ms = matches_in(t, got, secs, seasons)
    balls = {p: q.balls for p, q in who.items() if p}
    if stat == ADDED[got["disc"]]:
        v = defaultdict(float)
        for s in secs:
            own = matches_in(t, got, [s], seasons)
            if own:
                for p, x in added([r for r in every if r[1].section == s], [r for r in rows if r[1].section == s], mode_kind(own), bat).items():
                    v[p] += x
        return {p: v[p] for p in balls}, balls, who
    if stat in RATES[got["disc"]]:
        get, of, _ = RATES[got["disc"]][stat]
        out = {}
        for p in balls:
            a, n = get(who[p])
            if n:
                out[p] = a / n * of
        return out, balls, who
    if stat == "stands_broken":
        n = stands_broken(t, got, secs, seasons)
        return {p: n[p] for p in balls}, balls, who
    return {p: COUNTS[got["disc"]][stat](who[p]) for p in balls}, balls, who if ms else who


def fairly(t, got, stat: str, by: str) -> dict:
    """{player: how much better than the usual, %}, each competition (or season) against its own average, added up by what the figure is out of. A count is for every innings."""
    bat, disc = got["disc"] == "Batting", got["disc"]
    parts = [([s], None) for s in got["ticked"]] if by == "section" else [([s], [x]) for s in got["ticked"] for x in sorted({m.season for m in matches_in(t, got, [s])})]
    num, den = defaultdict(float), defaultdict(float)
    for secs, seasons in parts:
        every, rows = lines(t, got, secs, seasons)
        if not rows:
            continue
        usual, who = tally(every, bat)[""], tally(rows, bat)
        less = stat in LESS[disc]
        if stat in RATES[disc]:
            get = RATES[disc][stat][0]
        elif stat == "stands_broken":
            mine, all_ = stands_broken(t, got, secs, seasons), stands_broken(t, got, secs, seasons, True)
            of = {id(c): mine[p] for p, c in who.items()} | {id(usual): sum(all_.values())}
            get = lambda c: (of[id(c)], c.n)      # noqa: E731, B023
        else:
            get = lambda c: (COUNTS[disc][stat](c), getattr(c, PER.get(stat, "n")))      # noqa: E731, B023
        # (a bowler's strike rate and average by the wickets they took: for as many balls, for as many runs)
        flip = disc == "Bowling" and stat in ("strike_rate", "average")
        A, N = get(usual)
        A, N = (N, A) if flip else (A, N)
        if not A or not N:
            continue
        for p, c in who.items():
            a, n = get(c)
            a, n = (n, a) if flip else (a, n)
            if not p or not n:
                continue
            r = a / n / (A / N)
            if less and not flip:
                if not a:
                    continue
                r = 1 / r
            num[p] += r * n
            den[p] += n
    return {p: (num[p] / den[p] - 1) * 100 for p in num}


def opens_with(who: dict, balls: dict, kind: str, disc: str) -> tuple[list, int]:
    """The minimums to pick from and the one the page opens with: as many balls as the innings that say something take here."""
    base = FIRST[disc][kind]
    n = lambda v: sum(b >= v for b in balls.values())      # noqa: E731
    options = base + [v for v in (250, 500, 1000, 2000, 3000, 5000, 10000) if v > base[-1] and n(v) >= 12]
    played = sorted(who[p].n for p in balls if who[p].n)
    if not played:
        return options, options[0]
    k = (len(played) - 1) * .83
    want = played[int(k)] + (played[min(int(k) + 1, len(played) - 1)] - played[int(k)]) * (k - int(k))
    lot = max([r for r in ROUND if r <= want] or [1])
    some = max([r for r in ROUND if r <= lot * .34] or [1])
    need = max(some * sum(balls.values()) / sum(played), base[1])
    return options, max([v for v in options if v <= need + 1e-9 and n(v) >= 12] or [options[0]])


@check("stat by stat, whatever is picked", "pages choices", "/api/statbystat")
def picked(look, got):
    if look.path != "/api/statbystat" or not got.get("ticked") or not got.get("stats") or BEFORE:
        return
    t, disc, stat, by = look.t, got["disc"], got["stat"], got["measure"]
    raw, balls, who = figures(t, got, stat, got["ticked"])
    kind = mode_kind(matches_in(t, got, got["ticked"]))
    options, first = opens_with(who, balls, kind, disc)
    look.eq("the minimums", [o["v"] for o in got["minimum"]["options"]], options)
    if not look.q.get("min"):
        look.eq("the minimum it opens with", got["minimum"]["value"], first)
    several = len(got["ticked"]) > 1
    if not look.q.get("measure"):
        look.eq("what it's set against", by, "section" if several and stat in RATES[disc] else "all")
    v = raw if by == "all" or stat == ADDED[disc] and by == "section" else added_by_season(t, got) if stat == ADDED[disc] else fairly(t, got, stat, by)
    least = got["minimum"]["value"]
    pool = {p: x for p, x in v.items() if x == x and balls[p] >= least and (not got["only"] or p in got["only"])}
    look.eq("how many qualify", int(re.search(r": ([\d,]+) players? qualif", got["statdef"]["note"])[1].replace(",", "")), len(pool))
    if not pool:
        return look.eq("nobody does", bool(got.get("none")), True)
    fair = by != "all" and stat != ADDED[disc]
    better = (stat not in LESS[disc] or fair)
    down = better == (got["view"] == "Best")
    # (level ones: more of it in fewer balls, or as little over more of them)
    order = sorted(pool, key=lambda p: ((-1 if down else 1) * round(pool[p], 9), (1 if better == (got["view"] == "Best") else -1) * balls[p], p))
    dec = 0 if fair or stat not in RATES[disc] else RATES[disc][stat][2]
    rows = got["bars"]["rows"]
    top = {"10": 10, "20": 20, "50": 50, "all": 10 ** 6}[got["top"]]
    look.eq("how many are shown", len(rows), min(top, len(pool)))
    look.eq("who, in order", [r["player"] for r in rows], order[:top])
    for r, p in zip(rows, order):
        if r["player"] in pool:
            (look.fair if fair else lambda w, a, b: look.text(w, a, b, dec))(f"{r['player']} {stat}", r["text"], pool[r["player"]])
    shown = [round(1 + pool[p] / 100, 1) * 1000 if fair and round(pool[p]) >= 150 else round(pool[p] + 0.0, dec) for p in order]
    want = []
    for i, x in enumerate(shown[:len(rows)]):
        want.append(want[-1] if i and x == shown[i - 1] else i + 1)
    look.eq("the places", [r["place"] for r in rows], want) if len(set(want)) == len(want) else look.eq("the places, some level", all(abs(r["place"] - w) <= 1 or r["place"] <= w for r, w in zip(rows, want)), True)
    table(look, got, who, balls, pool, raw, better, dec)
    three(look, got, who, raw, balls, pool)


def in_sides(t, got, season: str | None, count: bool = False):
    """Everybody in a side (at the places picked) in that season (or the seasons picked) under the picks, whether they batted or not: a count of theirs is 0, not missing. `count`: {player: matches}."""
    g = {**got, "picked_seasons": [season] if season else got["picked_seasons"]}
    out, where = defaultdict(set), {v.lower() for v in got["picked_venues"]}
    at, nos = {p for x in got["picked_groups"] for p in GROUPS[x]} | set(got["picked_single"]), {int(x) for x in got["picked_innings"]}
    for m in matches_in(t, g, got["ticked"]):
        if count and m.no_ball():                    # (a game without a ball isn't one they've played)
            continue
        for x in m.listed:
            if where and m.where(x.team) not in where or nos and x.no not in nos or got["picked_teams"] and x.team not in got["picked_teams"] or got["picked_opps"] and x.opp not in got["picked_opps"]:
                continue
            res = got["result"]
            if res in ("won", "lost") and not (m.how == "win" and (m.winner == x.team) == (res == "won")) or res == "chasing" and (not m.inns or m.inns[0].team == x.team):
                continue
            for b in x.bat:
                if not at or b.pos in at:
                    out[b.player].add(m.id)
    return {p: len(v) for p, v in out.items()} if count else set(out)


def added_by_season(t, got) -> dict:
    bat, out = got["disc"] == "Batting", defaultdict(float)
    for s in got["ticked"]:
        for x in sorted({m.season for m in matches_in(t, got, [s])}):
            every, rows = lines(t, got, [s], [x])
            for p, v in added(every, rows, mode_kind(matches_in(t, got, [s], [x])), bat).items():
                out[p] += v
    return out


def table(look, got, who, balls, pool, raw, better, dec):
    """The full figures under it, where each stands among those who qualify, and the change since the season before."""
    tb = got.get("table")
    if not tb:
        return
    t, disc, stat = look.t, got["disc"], got["stat"]
    c = {n: i for i, n in reversed(list(enumerate(tb["cols"])))}
    v = {p: round(x, 9) for p, x in pool.items()}
    for r in tb["rows"]:
        over = sum((x > v[r[0]]) == better and x != v[r[0]] for x in v.values()) if r[0] in v else 0
        level = sum(x == v.get(r[0]) for x in v.values())
        n, first, last = len(v), over + 1, over + level
        mid = (first + last) / 2
        want = "top 50%" if mid == (n + 1) / 2 else f"top {max(1, ceil(round(first / n * 100, 9)))}%" if mid < (n + 1) / 2 else f"bottom {max(1, ceil(round((n - last + 1) / n * 100, 9)))}%"
        look.eq(f"{r[0]} among everybody", r[c["Rank %"]], want if n > 1 else "–")
    one, prev = got["picked_seasons"], [x for x in c if x.startswith("v ") and x[2:].strip()[:2] == "20"]
    if len(one) == 1 and got["measure"] == "all":
        earlier = sorted({m.season for m in t.matches if m.section in got["ticked"] and m.season < one[0]})
        look.eq("the season before", prev, [f"v {earlier[-1]}"] if earlier else [])
        if earlier and prev:
            old, was, _ = figures(t, got, stat, got["ticked"], [earlier[-1]])
            there = in_sides(t, got, earlier[-1]) if disc == "Batting" and (stat in COUNTS[disc] or stat == ADDED[disc]) else set() if stat in RATES[disc] else set(was)
            for r in tb["rows"]:
                p, said = r[0], r[c[prev[0]]]
                a, b = raw.get(p), old.get(p, 0 if p in there else None)
                if a is None or b is None:
                    look.eq(f"{p} since {earlier[-1]}", said, "–")
                    continue
                d = a - b
                if abs(d) < 1e-9:
                    look.eq(f"{p} since {earlier[-1]}", said, "▬ 0")
                    continue
                look.eq(f"{p} up or down since {earlier[-1]}", said[0], "▲" if (d > 0) == better else "▼")
                look.text(f"{p} since {earlier[-1]}", said[2:], d, dec)
    val = lambda x: None if str(x) in ("–", "") else float(re.sub(r"[,%*]", "", str(x)).replace("−", "-"))      # noqa: E731
    _, own = lines(t, got)
    of = defaultdict(list)
    for x in own:
        of[x[-1]].append(x)
    games = in_sides(t, got, None, True) if disc == "Batting" else {}
    for r in tb["rows"]:
        q, mine_ = who[r[0]], of[r[0]]
        if got["disc"] == "Batting":
            top = max((x[0] for x in mine_), key=lambda i: (i.runs, not i.out))
            look.eq(f"{r[0]} highest", r[c["HS"]], f"{top.runs}{'' if top.out else '*'}")
            want = {"Mat": games[r[0]], "100": sum(x[0].runs >= 100 for x in mine_), "50": sum(50 <= x[0].runs < 100 for x in mine_), "Inns": q.n, "NO": q.n - q.outs, "Runs": q.runs, "BF": q.balls, "0": q.ducks, "4s": q.fours, "6s": q.sixes, "Avg": (q.runs / q.outs if q.outs else None, 1),
                    "SR": (q.runs / q.balls * 100 if q.balls else None, 1), "Bdry runs %": (q.bdry / q.runs * 100 if q.runs else None, 1)}
        else:
            top = max((x[0] for x in mine_), key=lambda w: (w.wkts, -w.runs))
            look.eq(f"{r[0]} best", r[c["BBI"]], f"{top.wkts}/{top.runs}")
            both = defaultdict(lambda: [0, 0])
            for x in mine_:
                both[x[1].id][0] += x[0].wkts
                both[x[1].id][1] -= x[0].runs
            if "BBM" in c:
                look.eq(f"{r[0]} best match", r[c["BBM"]], "{}/{}".format(*map(abs, max(both.values()))))
            look.eq(f"{r[0]} overs", str(r[c["Overs"]]), f"{q.balls // 6}{f'.{q.balls % 6}' if q.balls % 6 else ''}") if not mine_[0][1].format.endswith("Hundred") else None
            want = {"Inns": q.n, "Runs": q.runs, "Wkts": q.wkts, "4w+": q.four, "5w": sum(x[0].wkts >= 5 for x in mine_), "Avg": (q.runs / q.wkts if q.wkts else None, 1), "Econ": (q.runs / q.balls * 6 if q.balls else None, 2),
                    "SR": (q.balls / q.wkts if q.wkts else None, 1)}
            if len(got["ticked"]) == 1 and "Dot %" in c:
                want["Dot %"] = (q.dots / q.dot_balls * 100 if q.dot_balls else None, 1)
        for k, v in want.items():
            if k not in c:
                continue
            if isinstance(v, tuple):
                look.text(f"{r[0]} {k}", str(r[c[k]]), v[0], v[1])
            else:
                look.eq(f"{r[0]} {k}", val(r[c[k]]), v)


# ------------------------------------------------------------------ 46D, 46E, 46F: how many and how good, four boxes, the figure from every innings
def two_sums(got, stat: str, who: dict, raw: dict) -> dict:
    """{player: (how many of it, what the figure is made of, out of what)}, and how it's put together."""
    many = {}
    for p, q in who.items():
        if not p:
            continue
        if got["disc"] == "Batting":
            rest, of = max(q.runs - q.bdry, 0), max(q.balls - q.hits, 0)
            x = {"runs": (q.runs, q.runs, q.n), "average": (q.runs, q.runs, q.outs), "strike_rate": (q.runs, q.runs, q.balls), "fifty_plus": (q.fifty, q.fifty, q.n), "sixes": (q.sixes, q.balls, q.sixes),
                 "boundary_pct": (q.bdry, q.bdry, q.runs), "bdry_balls_pct": (q.hits, q.hits, q.balls), "balls_per_out": (q.balls, q.balls, q.outs), "rotation": (rest, rest, of),
                 "chases_finished": (q.seen, q.seen, q.n), "ducks": (q.n, q.ducks, q.n)}
        else:
            x = {"wickets": (q.wkts, q.balls, q.wkts), "economy": (q.balls, q.runs, q.balls), "strike_rate": (q.wkts, q.balls, q.wkts), "average": (q.wkts, q.runs, q.wkts), "dot_pct": (q.dots, q.dots, q.dot_balls),
                 "maidens": (q.maidens, q.maiden_balls / 6, q.maidens), "hauls": (q.four, q.four, q.n)}
            if stat == "stands_broken":
                x[stat] = (raw.get(p, 0), q.n, raw.get(p, 0))
        many[p] = x[stat] if stat in x else (raw.get(p, 0.0), raw.get(p, 0.0), q.n)
    return many


SAID = {"Batting": {"strike_rate": (100, 1), "fifty_plus": (100, 0), "boundary_pct": (100, 1), "bdry_balls_pct": (100, 1), "rotation": (100, 1), "chases_finished": (100, 0), "ducks": (100, 1)},
        "Bowling": {"economy": (6, 2), "dot_pct": (100, 1), "hauls": (100, 0)}}
LOW = {"Batting": {"sixes", "ducks"}, "Bowling": {"wickets", "economy", "strike_rate", "average", "maidens", "stands_broken"}}


def an_innings(t, got) -> dict:
    """{player: runs added (or saved) as a share of a usual innings, %}, each competition's own added up."""
    bat = got["disc"] == "Batting"
    a, b = defaultdict(float), defaultdict(float)
    for s in got["ticked"]:
        every, rows = lines(t, got, [s])
        own = matches_in(t, got, [s])
        n = [r for r in every if bat or r[0].balls]
        if not own or not n:
            continue
        one = sum(r[0].runs for r in every) / len(n)
        v = added(every, rows, mode_kind(own), bat)
        who = tally(rows, bat)
        for p, q in who.items():
            if p and q.n and one:
                a[p] += v.get(p, 0.0)
                b[p] += q.n * one / 100
    return {p: a[p] / b[p] for p in a if b[p]}


def three(look, got, who, raw, balls, pool):
    d, t, disc, stat = got.get("look"), look.t, got["disc"], got["stat"]
    if not d and not got.get("look_missing"):
        return look.eq("the three charts", d, "there")
    from ccstats import whatfor
    bat, several, best, inf = disc == "Batting", len(got["ticked"]) > 1, got["view"] == "Best", float("inf")
    there, low, flat = whatfor.who(t.career, got["ticked"], "bat" if bat else "bowl"), stat in LOW[disc], stat == ADDED[disc]
    sums, (times, dec) = two_sums(got, stat, who, raw), SAID[disc].get(stat, (1, 1))
    if several:
        fair = an_innings(t, got) if flat else fairly(t, got, stat, "section")
        good, up = dict(fair), dict(fair)
    else:
        good = {p: sums[p][1] / sums[p][2] * times if sums[p][2] else inf if low and sums[p][1] else None for p in pool}
        up = {p: None if v is None else -v if low else v for p, v in good.items()}
    top, whole = sum(sums[p][1] for p in pool), sum(sums[p][2] for p in pool)
    avg = 0.0 if several or flat else top / whole * times if whole else None
    line = avg if several or not low or avg is None else -avg
    every = [p for p in pool if p in there and good.get(p) is not None]
    if len(every) < 3:
        return look.eq("too few to say", bool(d.get("none")), True)
    n, many = {p: who[p].n for p in every}, {p: sums[p][0] for p in every}
    beat = {p: line is not None and round(up[p], 9) > round(line, 9) for p in every}
    k = (len(every) - 1) * .83
    v = sorted(n.values())
    want = v[int(k)] + (v[min(int(k) + 1, len(v) - 1)] - v[int(k)]) * (k - int(k))
    lot = max([r for r in ROUND[1:] if r <= want] or [1])
    some = max([r for r in ROUND[1:] if r <= lot * .34] or [1])

    def rows(name, page, mine):
        look.eq(f"{name}: who", [r["player"] for r in page], mine)
        for r in page:
            p = r["player"]
            if p not in n:
                continue
            look.eq(f"{name}: {p} innings", r["innings"], n[p])
            look.text(f"{name}: {p} how many", r["many"], many[p], 0)
            if good[p] == inf:
                look.eq(f"{name}: {p} how good", (r["good"], r["value"]), ("none", None))
            else:
                look.eq(f"{name}: {p} the figure", r["value"], good[p], by=.0051)
                if several and not flat:
                    look.fair(f"{name}: {p} how good", r["good"], good[p])
                else:
                    look.text(f"{name}: {p} how good", r["good"].rstrip("%"), good[p], 0 if several else 1 if flat else dec)
    R = lambda x: round(x, 9) if x not in (inf, -inf) else x      # noqa: E731
    rows("the longer list", d["lists"]["left"]["rows"], sorted(every, key=lambda p: (-R(many[p]), -R(up[p]), p))[:10])
    tried = sorted((p for p in every if n[p] >= some), key=lambda p: (-R(up[p]) if best else R(up[p]), -(R(many[p]) if best else n[p]), p))
    rows("the best list", d["lists"]["right"]["rows"], tried[:10])
    boxes = {"new": [p for p in every if n[p] < lot and beat[p]], "great": [p for p in every if n[p] >= lot and beat[p]], "learn": [p for p in every if n[p] < lot and not beat[p]],
             "serve": [p for p in every if n[p] >= lot and not beat[p]]}
    look.eq("the four boxes", {b["key"]: b["count"] for b in d["four"]["boxes"]}, {b: len(x) for b, x in boxes.items()})
    look.eq("a lot of innings", d["four"]["lot"], lot)
    if sum(n[p] >= some for p in boxes["new"]) >= 4:
        boxes["new"] = [p for p in boxes["new"] if n[p] >= some]
    by = {"new": lambda p: (-R(up[p]), -R(many[p]), p), "great": lambda p: (-R(many[p]), -R(up[p]), p), "learn": lambda p: (-R(many[p]), -R(up[p]), p), "serve": lambda p: (-n[p], -R(many[p]), p)}
    for b in d["four"]["boxes"]:
        rows(f"box {b['key']}", b["rows"], sorted(boxes[b["key"]], key=by[b["key"]])[:4])
    drawn, need = [p for p in tried if good[p] != inf], lot
    while sum(n[p] >= need for p in drawn) < 3 and need > 1:
        need = max([r for r in ROUND[1:] if r < need] or [1])
    rows("the figure from every innings", d["each"]["rows"], [p for p in drawn if n[p] >= need][:12])
    look.eq("the line across it", d["each"]["average"], avg, by=.0051)

"""charts_analytics.py: the deeper numbers of Analytics counted again, for one competition and for several together (deep checks 7 and 63): what was expected of a batter, the averages made fair, what wins
games, luck, boom or bust, whether form is real, and who won the matches."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import check, per
from charts_compare import book
from charts_players import innings, spells
from charts_statby import mode_kind
from charts_stories import NUM, rows
from truth import BEFORE
from charts_story import FIFTY, HAUL, points, sides, team_in

ADD, SURE = {"t20": 8, "one": 6, "multi": 5}, {"t20": 15, "one": 12, "multi": 10}
BOOM, STAND = {"t20": 30, "one": 50, "multi": 100}, {"t20": 50, "one": 50, "multi": 100}


def on(look, got, tab: str):
    """(competitions ticked, their matches) on this tab of Analytics; None on another."""
    if look.path != "/api/analytics" or got.get("tab") != tab or not got.get("ticked"):
        return None
    s = got.get("season")
    if s and s != "All seasons" and len(got["ticked"]) > 1:        # (a season only one of them was played in is that one's own page)
        there = {m.section for m in look.t.matches}
        return [x for x in got["ticked"] if x in there] if len(there & set(got["ticked"])) == 1 else got["ticked"]
    return got["ticked"]


def kind_of(t, sec: str) -> str:
    ms = list(t.pick(section=sec))
    return mode_kind(ms) if ms else "t20"


@check("runs above expected, place by place", "pages", "/api/analytics")
def expected(look, got):
    secs, t = on(look, got, "Runs above expected"), look.t
    if not secs or not got.get("rae_table"):
        return
    who = defaultdict(lambda: [0, 0, 0.0, 0.0])
    for s in secs:
        ins = innings(t)[0][s]
        if not ins:
            continue
        spot = lambda i: (i.pos, min(max(i.pos - 2, 0), 5) if max(i.pos - 2, 0) not in (3, 4) else 3)      # noqa: E731
        tot = defaultdict(lambda: [0, 0])
        for i in ins:
            q = tot[spot(i)]
            q[0], q[1] = q[0] + i.runs, q[1] + 1
        each = sum(i.runs for i in ins) / len(ins)
        for i in ins:
            q, (r, n) = who[i.p], tot[spot(i)]
            q[0], q[1], q[2] = q[0] + 1, q[1] + i.runs, q[2] + r / n
            q[3] += (i.runs - r / n) / each if each else 0.0
    for r in rows(got["rae_table"]):
        n, runs, due, worth = who[r["Player"]]
        look.eq(f"{r['Player']} innings and runs", (r["Inns"], r["Runs"]), (n, runs))
        look.text(f"{r['Player']} expected", r["Expected"], due, 0)
        look.text(f"{r['Player']} above", r["Above"], runs - due, 0)
        look.text(f"{r['Player']} an innings", r["Per inns"], (runs - due) / n, 1)
        if len(secs) > 1:
            look.text(f"{r['Player']} in average innings", r["In average innings"], worth, 1)
    for r in got["rae"]["rows"]:
        n, runs, due, worth = who[r["label"]]
        look.eq(f"{r['label']} bar", r["value"], worth if len(secs) > 1 else runs - due, by=0.051)


@check("the averages made fair", "pages", "/api/analytics")
def fair_averages(look, got):
    secs, t = on(look, got, "Fair averages"), look.t
    if not secs:
        return
    for name, bat in (("bat", True), ("bowl", False)):
        if not got.get(name):
            continue
        q = defaultdict(lambda: defaultdict(float))
        for s in secs:
            v = [(i.p, i.opp, i.runs, bool(i.out)) for i in innings(t)[0][s]] if bat else [(w.player, w.opp, w.runs, w.wkts) for w, _, _ in spells(t)[0][s] if w.balls]
            if not v:
                continue
            kind = kind_of(t, s)
            tot = defaultdict(lambda: [0, 0])
            for m in t.pick(section=s):
                for x in m.inns:
                    for k in (x.opp if bat else x.team, ""):
                        tot[k][0], tot[k][1] = tot[k][0] + x.runs, tot[k][1] + x.wkts
            usual = tot[""][0] / max(tot[""][1], 1)
            side = lambda o: (tot[o][0] / tot[o][1] if tot[o][1] else usual) or usual      # noqa: E731, B023
            base = sum(x[2] for x in v) / max(sum(x[3] for x in v), 1)
            for p, o, r, out in v:
                z = q[p]
                z["n"], z["runs"], z["outs"] = z["n"] + 1, z["runs"] + r, z["outs"] + out
                z["met"] += r * usual / side(o) / (1 if len(secs) == 1 else base)
                z["own"] += r / (1 if len(secs) == 1 else base)
                z["k"] += ADD[kind]
                z["rely"] += out / SURE[kind]
                z["base"] = base
        title = "v attacks faced" if bat else "v batting faced"
        for r in rows(got[name]):
            z = q[r["Player"]]
            unit, dec, of = ("", 1, 1) if len(secs) == 1 else ("%", 0, 100)
            k = z["k"] / z["n"]
            look.eq(f"{r['Player']} {name} innings", r["Inns"], int(z["n"]))
            look.text(f"{r['Player']} {name} average", r["Avg"], per(z["runs"], z["outs"]), 2)
            look.text(f"{r['Player']} {title}", r[title], per(z["met"], z["outs"], of), dec, unit)
            look.text(f"{r['Player']} {name} settled", r["Settled"], (z["own"] + k * (z["base"] if len(secs) == 1 else 1)) / (z["outs"] + k) * of, dec, unit)
            look.eq(f"{r['Player']} {name} reliable", "reliable" in r[""], z["rely"] >= 1 - 1e-9)
        s = [NUM(r["Settled"]) for r in rows(got[name])]
        look.eq(f"{name}: the best settled first", s, sorted(s, reverse=bat))


def more_of(m, kind: str) -> dict:
    """{what: (how much of it the winners had, the losers), } of a match somebody won; a thing that is better with less of it is turned round."""
    a, b = m.winner, m.other(m.winner)
    own = {s: [x for x in m.inns if x.team == s] for s in (a, b)}
    vs = {s: [x for x in m.inns if x.opp == s] for s in (a, b)}
    both = lambda f: (f(a), f(b))      # noqa: E731
    bats = lambda s: [z for x in own[s] for z in x.bat if z.batted]      # noqa: E731
    balls = lambda s: [w for x in vs[s] for w in x.bowl if w.balls]      # noqa: E731

    def rate(s):
        n = sum(x.balls for x in own[s])
        return sum(x.runs for x in own[s]) / n if n else 0

    def stands(s):
        from charts import stands_of
        return sum(r >= STAND[kind] for x in own[s] for _, r, _ in stands_of(x))

    def dots(s):
        v = [w for w in balls(s) if w.kind == "D" and w.second is not None]
        return sum(w.second for w in v) / sum(w.balls for w in v) if v else 0
    big = "More big stands" if kind is None else f"More {STAND[kind]}+ stands"
    return {"Higher run rate": both(rate), "More fours": both(lambda s: sum(z.fours for z in bats(s))), "More sixes": both(lambda s: sum(z.sixes for z in bats(s))),
            "Higher top score (one batter)": both(lambda s: max((z.runs for z in bats(s)), default=0)), big: both(stands),
            "Best bowling figures (most wickets by one bowler)": both(lambda s: max((w.wkts for w in balls(s)), default=0)),
            "Fewer extras given away": both(lambda s: -sum(x.extras or 0 for x in vs[s])), "More dot balls bowled (share)": both(dots),
            "Fewer wickets lost": both(lambda s: -sum(x.wkts for x in own[s]))}


@check("what wins games, thing by thing", "pages", "/api/analytics")
def what_wins(look, got):
    secs, t = on(look, got, "What wins games"), look.t
    if not secs or not got.get("wins"):
        return
    n, won = Counter(), Counter()
    for s in secs:
        kind = kind_of(t, s)
        for m in t.pick(section=s):
            w = m.winner if m.how == "win" else ""
            if not w:
                continue
            for k, (a, b) in more_of(m, kind).items():
                k = "More big stands" if len(secs) > 1 and k.endswith("+ stands") else k
                if a != b:
                    n[k] += 1
                    won[k] += a > b
    for r in got["wins"]["rows"]:
        k = r["label"]
        if k == "More dot balls bowled (share)" and not n[k]:
            continue
        look.eq(f"{k}: games", int(r["note"].split(" ")[0].replace(",", "")), n[k])
        look.eq(f"{k}: won", r["value"], per(won[k], n[k], 100), by=0.051)


@check("luck: the wins the runs pointed to", "pages", "/api/analytics")
def luck(look, got):
    secs, t = on(look, got, "Luck"), look.t
    if not secs or not got.get("luck"):
        return
    due, had, of = defaultdict(float), Counter(), Counter()
    for s in secs:
        ms = list(t.pick(section=s))
        multi = sum(m.kind == "multi" for m in ms) > len(ms) / 2
        row = {}
        for side in {x for m in ms for x in m.teams}:
            mine = [m for m in ms if side in m.teams]
            c = Counter(m.side(side) for m in mine)
            f, a = [0, 0], [0, 0]
            for m in mine:
                if not multi and not (BEFORE or m.how == "win"):        # (runs in a game nobody won say nothing of who was due it: an innings before the rain has no reply)
                    continue
                for x in m.inns:
                    box = f if x.team == side else a
                    box[0], box[1] = box[0] + x.runs, box[1] + x.wkts
            if multi:
                f[0], a[0] = f[0] / max(f[1], 1), a[0] / max(a[1], 1)
            d = c["W"] + c["L"] + (c["D"] if BEFORE else 0)          # (a draw is nobody's to win)
            if d and a[0] > 0:
                row[side] = (f[0] / a[0], c["W"] / d * 100, d, c["W"])
        best = None
        for k in range(2, 41):
            p = k / 2
            e = sum((r ** p / (1 + r ** p) * 100 - pct) ** 2 * d for r, pct, d, _ in row.values())
            if best is None or e < best[0] * (1 - 1e-12):
                best = (e, p)
        for side, (r, _, d, w) in row.items():
            due[side] += r ** best[1] / (1 + r ** best[1]) * d
            had[side] += w
            of[side] += d
    x = got["luck"]
    rows_ = x["lucky"] + x["even"] + x["unlucky"]
    # (one side's good luck is another's bad: over a whole competition it evens out, whatever the way of counting)
    look.eq("luck evens out", abs(sum(r["won"] - float(r["due"].replace(",", "")) for r in rows_)) <= max(3, 0.05 * sum(r["of"] for r in rows_) / 2), True)
    a = got.get("answers") or {}
    for r in a.get("luck") or []:
        look.eq(f"{r['team']}: the answers' luck", (r["won"], round(r["due"], 1), round(r["luck"], 1)), (had[r["team"]], round(due[r["team"]], 1), round(had[r["team"]] - due[r["team"]], 1)), by=0.051)
    look.eq("every side with a result, once", sorted(r["team"] for r in rows_), sorted(due))
    for r in rows_:
        s = r["team"]
        look.text(f"{s} luck", r["text"], had[s] - due[s], 1)
        look.eq(f"{s} won", (r["won"], r["of"]), (had[s], of[s]))
        look.text(f"{s} deserved", r["due"], due[s], 1)
    near = lambda v, a: abs(v - a) < 0.051          # noqa: E731
    for k, ok in (("lucky", lambda v: v > 1 or near(v, 1)), ("even", lambda v: abs(v) < 1.051), ("unlucky", lambda v: v < -1 or near(v, -1))):
        look.eq(f"{k}: the right column", [r["team"] for r in x[k] if not ok(had[r["team"]] - due[r["team"]])], [])
    d, solid = got["dial"], sorted((had[s] - due[s] for s in due if of[s] >= 6 or not any(v >= 6 for v in of.values()) or abs(had[s] - due[s]) > 1.05))
    for k, n, best in (("top", 1, [v for v in reversed(solid) if v > 0.05][:4]), ("low", -1, [v for v in solid if v < -0.05][:4])):
        look.eq(f"the dial, {k}: the furthest", len(d[k]) >= len(best) and all(abs(had[r["team"]] - due[r["team"]]) >= abs(v) - 0.051 for r, v in zip(d[k], best)), True)
    look.eq("the side on the dial", (d["me"]["won"], d["me"]["of"], d["me"]["team"]), (had[d["team"]], of[d["team"]], d["team"]))
    look.text("on the dial", d["me"]["text"], had[d["team"]] - due[d["team"]], 1)
    look.eq("the dial is wide enough", d["span"] >= max(abs(had[s] - due[s]) for s in due) - 0.051, True)


@check("boom or bust, whoever it is", "pages", "/api/analytics")
def boom(look, got):
    secs, t = on(look, got, "Boom or bust"), look.t
    if not secs or not got.get("boom_table") or len(secs) < 2:
        return
    from ccstats import whatfor
    bats = whatfor.who((t.of or t).career, [s for s in secs if s in {m.section for m in t.matches}], "bat")          # (only those with a match in what's picked)
    by, usual = defaultdict(lambda: defaultdict(list)), {}
    for s in secs:
        for i in innings(t)[0][s]:
            if i.p in bats:
                by[i.p][s].append(i)
    mid = lambda v: (sorted(v)[(len(v) - 1) // 2] + sorted(v)[len(v) // 2]) / 2      # noqa: E731
    for s in secs:
        bar = BOOM[kind_of(t, s)]
        ps = [v[s] for v in by.values() if v.get(s)]
        lo, hi = (lambda v: sum(i.runs < 10 and bool(i.out) for i in v) / len(v)), (lambda v, bar=bar: sum(i.runs >= bar for i in v) / len(v))
        enough = [v for v in ps if len(v) >= 8]
        every = [i for v in ps for i in v]
        if every:
            usual[s] = (mid([lo(v) for v in enough]), mid([hi(v) for v in enough])) if enough else (lo(every), hi(every))
    for r in rows(got["boom_table"]):
        v = by[r["Player"]]
        n = sum(len(x) for x in v.values())
        low = sum(i.runs < 10 and bool(i.out) for x in v.values() for i in x) / n * 100
        big = sum(i.runs >= BOOM[kind_of(t, s)] for s, x in v.items() for i in x) / n * 100
        look.eq(f"{r['Player']} innings", r["Inns"], n)
        look.text(f"{r['Player']} runs an innings", r["Runs per inns"], sum(i.runs for x in v.values() for i in x) / n, 1)
        look.text(f"{r['Player']} under 10", r["Under 10"], low, 0, "%")
        look.text(f"{r['Player']} big", r["Big scores"], big, 0, "%")
        look.text(f"{r['Player']} under 10 against the usual", r["Under 10 v usual"], low - sum(len(x) * usual[s][0] for s, x in v.items()) / n * 100, 0)
        look.text(f"{r['Player']} big against the usual", r["Big v usual"], big - sum(len(x) * usual[s][1] for s, x in v.items()) / n * 100, 0)


@check("the main player of every win", "pages", "/api/analytics")
def main_player(look, got):
    secs, t = on(look, got, "Match-winners"), look.t
    if not secs or not got.get("table"):
        return
    best, wins, level = Counter(), Counter(), set()
    whole = t.of or t
    for s in secs:
        pts = points(whole, s)
        for m in t.pick(section=s):
            if m.how != "win":
                continue
            wins[m.winner] += 1
            d = {p: v for (side, p), v in pts.get(m.id, {}).items() if side == m.winner}
            if d:
                top = max(d.values())
                who = [p for p in d if abs(d[p] - top) < 1e-6]
                level |= {(p, m.winner) for p in who} if len(who) > 1 else set()
                best[min(who), m.winner] += 1
    for r in rows(got["table"]):
        k = r["Player"], r["Team"]
        if k not in level:
            look.eq(f"{k} main player", r["Wins"], best[k])
            look.text(f"{k} share", r["Share of team's wins"], per(best[k], wins[k[1]], 100), 0, "%")


@check("who a side leans on, several formats", "pages", "/api/analytics")
def leans(look, got):
    secs, t = on(look, got, "Match-winners"), look.t
    if not secs or len(secs) < 2:
        return
    for r in rows(got.get("leans")):
        yes, no = defaultdict(Counter), defaultdict(Counter)
        for m in t.pick(section=secs, team=r["Team"]):
            if m.no_ball() or r["Player"] not in sides(m).get(r["Team"], ()) or team_in(m, r["Player"]) != r["Team"]:
                continue
            hot = any(b.player == r["Player"] and b.batted and b.runs >= FIFTY[m.kind] for x in m.listed for b in x.bat) or any(
                w.player == r["Player"] and w.wkts >= HAUL[m.kind] for x in m.inns for w in x.bowl)
            (yes if hot else no)[m.section][m.side(r["Team"])] += 1
        c = lambda x: x["W"] + x["L"] + x["D"]      # noqa: E731
        n = lambda d: sum(sum(x.values()) for x in d.values())      # noqa: E731
        look.eq(f"{r['Player']} matches and good days", (r["Mat"], r["Fired"]), (n(yes) + n(no), n(yes)))
        look.text(f"{r['Player']} when they fire", r["When fires"], per(sum(x["W"] for x in yes.values()), sum(c(x) for x in yes.values()), 100), 0, "%")
        both = [s for s in yes if c(no[s])]
        look.text(f"{r['Player']} when not", r["When not"], per(sum(c(yes[s]) * no[s]["W"] / c(no[s]) for s in both), sum(c(yes[s]) for s in both), 100), 0, "%")


@check("the four kinds, several formats", "pages", "/api/analytics")
def kinds(look, got):
    secs, t = on(look, got, "Style maps"), look.t
    if not secs or len(secs) < 2:
        return
    for disc, k in (("Batting", "bat"), ("Bowling", "bowl")):
        for p in (got.get(k) or {}).get("points", []):
            a = b = c = d = 0.0
            for s in secs:
                every = book(t, s, disc)
                q, u = every.get(p["player"]), every[""]
                if q is None or not q.n:
                    continue
                if k == "bat":
                    a, b, c, d = a + q.runs, b + q.outs * u.runs / u.outs, c + q.runs, d + q.balls * u.runs / u.balls
                else:
                    a, b, c, d = a + q.runs, b + q.balls * u.runs / u.balls, c + q.balls * u.wkts / u.balls, d + q.wkts
            look.eq(f"{k} {p['player']} across", p["x"], per(a, b, 100), by=0.051)
            look.eq(f"{k} {p['player']} up", p["y"], per(c, d, 100), by=0.051)


@check("bat or bowl first, side by side", "pages", "/api/analytics")
def toss(look, got):
    secs, t = on(look, got, "Bat or bowl first?"), look.t
    if not secs:
        return
    done = lambda s: [m for m in t.pick(section=s) if m.how in ("win", "draw") and m.inns]      # noqa: E731
    for r in rows(got.get("comps_table")):
        g = done(r["Competition"])
        first = sum(m.winner == m.inns[0].team for m in g if m.how == "win")
        won = sum(m.how == "win" for m in g)
        look.eq(f"{r['Competition']} matches", int(str(r["Mat"]).replace(",", "")), len(g))
        look.text(f"{r['Competition']} batting first", r["Batting first won"], per(first, len(g), 100), 0, "%")
        look.text(f"{r['Competition']} batting second", r["Batting second won"], per(won - first, len(g), 100), 0, "%")
    if len(secs) > 1:
        for r in rows(got.get("teams_table")):
            for k, first in (("Batting first", True), ("Batting second", False)):
                g = [m for s in secs for m in done(s) if r["Team"] in m.teams and (m.inns[0].team == r["Team"]) == first]
                q = re.match(r"(\d+)% \((\d[\d,]*)\)", r[k])
                if q:
                    look.eq(f"{r['Team']} {k}: games", int(q[2].replace(",", "")), len(g))

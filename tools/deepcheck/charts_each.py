"""A player's page, the last of what no counter had looked at (tools/deepcheck/unread.py, 25 December), counted again (see charts.py): each ticked format's own piece beside the others (by the very checks
that look at it when that format is picked alone), the four situations' other rows, a strike bowler or a container, the first and the second innings of a match, the bowling splits, how often anybody
turns a start into a big score, how often a bowler would usually have got a batter out, and the series to pick from."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

import charts_player2 as P2
import charts_players as P1
import charts_story as PS
from charts import check, per
from charts_scout import scout
from charts_stories import bowled, mine, series_of
from truth import BEFORE

NONE = ("–", "", None)

#: where the piece stands on the page, and the checks that know it there
OWN = {("", "bat_innings"): [P2.by_innings], ("", "bowl_innings"): [P2.by_innings], ("", "profile"): [scout],
       ("batting", "streaks"): [P2.in_a_row], ("bowling", "streaks"): [P2.in_a_row],
       ("batting", "danger"): [P1.older], ("batting", "funnel"): [P1.older], ("batting", "consistency"): [P1.older],
       ("story", "milestones"): [PS.milestones], ("story", "fires"): [PS.fires], ("story", "compare"): [PS.two]}


@check("each format's own piece, beside the others", "pages players", "/api/player")
def each(look, got):
    if look.path != "/api/player" or not got.get("player") or len(got.get("ticked") or []) < 2:
        return
    for where in ("", "batting", "bowling", "story"):
        for name, blocks in ((got if not where else got.get(where) or {}).get("each") or {}).items():
            for b in blocks or []:
                if not b.get("data"):
                    continue
                one = dict(player=got["player"], season=got.get("season"), ticked=[b["section"]], section=b["section"])
                one |= {where: {name: b["data"]}} if where else {name: b["data"]}
                for fn in OWN.get((where, name), []) + [bowling_kinds]:
                    fn(look, one)


@check("a strike bowler or a container, the two innings of a match", "pages players", "/api/player")
def bowling_kinds(look, got):
    o = P2.page(look, got)
    if not o or len(o[1]) != 1 or not o[3]:
        return
    balls, b = o[3], got.get("bowling") or {}
    w = b.get("with_without")
    if w:
        for r, g in zip(w["rows"], ([z for z in balls if z[0].wkts], [z for z in balls if not z[0].wkts])):
            n, wk, runs, sent = len(g), sum(z[0].wkts for z in g), sum(z[0].runs for z in g), sum(z[0].balls for z in g)
            look.eq(f"{r['label']}", (r["spells"], r["wickets"]), (n, wk))
            look.eq(f"{r['label']} parts", tuple(r["parts"][k] for k in ("bruns", "bballs", "wkts", "binns")), (runs, sent, wk, n))
            look.text(f"{r['label']} economy", r["economy"], per(runs, sent, 6), 2)
            if r["maidens"] not in NONE:            # (every ten overs)
                look.text(f"{r['label']} maidens", r["maidens"], per(sum(z[0].second or 0 for z in g), sent, 60), 1)
    q = b.get("match_pattern")
    if q and balls[0][1].kind == "multi":          # (the matches they bowled in both innings of: the first against the second, and how often both brought a wicket)
        by = defaultdict(list)
        for z in sorted(balls, key=lambda z: z[2].no):
            by[z[1].id].append(z[0])
        two = [v for v in by.values() if len(v) > 1]
        look.eq("bowled in both innings of a match, or not yet", bool(q.get("none")), not two)
        if not two:
            return
        for k, name in enumerate(("first", "second")):
            look.text(f"the {name} innings", q[name], per(sum(v[k].runs for v in two), sum(v[k].wkts for v in two)), 1)
        both = [v for v in two if v[0].wkts and v[1].wkts]
        z = re.fullmatch(r"(\d+)% of ([\d,]+) match(?:es)?", q["both"])
        if z:
            look.eq("struck in both innings: of how many", int(z[2].replace(",", "")), len(two))
            look.text("struck in both innings", z[1], per(len(both), len(two), 100), 0)
        best = max(((sum(x.wkts for x in v), -sum(x.runs for x in v)) for v in by.values()), default=None)
        look.eq("the best match", q["best"], f"{best[0]}/{-best[1]}")


@check("the four situations, every row", "pages players", "/api/player")
def situations(look, got):
    if look.path != "/api/player" or not got.get("player") or got.get("season") not in ("", None, "All seasons"):
        return
    t, p = look.t, got["player"]
    of = series_of(t)
    for q in got.get("patterns") or []:
        sec = q["section"]
        games = defaultdict(list)
        for m in t.pick(section=sec):
            if not m.knockout:
                for s in m.teams:
                    games[s, m.season].append(m)
        half = {(m.id, s): k < (len(v) + 1) // 2 for (s, _), v in games.items() for k, m in enumerate(v)}
        for side in ("bat", "bowl"):
            if not q.get(side):
                continue
            g = [(i, i.m, i.team) for i in mine(t, p, sec)] if side == "bat" else [(w, m, w.team) for w, m, _ in bowled(t, p, sec)]
            by, first, later = defaultdict(list), [], []
            for x in g:
                by[of[x[1].id]].append(x)
            for v in by.values():
                ids = list(dict.fromkeys(x[1].id for x in v))
                if len(ids) >= 2:
                    first += [x for x in v if x[1].id == ids[0]]
                    later += [x for x in v if x[1].id != ids[0]]
            s0 = g[0][1].season if g else ""
            if side == "bat":
                fail = [g[k + 1] for k, x in enumerate(g[:-1]) if x[0].out and x[0].runs < 10]
            else:
                ids = list(dict.fromkeys(x[1].id for x in g))
                dry = {b for a, b in zip(ids, ids[1:]) if not any(x[0].wkts for x in g if x[1].id == a)}
                fail = [x for x in g if x[1].id in dry]
            want = {"After a failure": fail, "Every innings": g, "Every match": g, "First match of a series": first, "Later matches of those series": later,
                    "First season here": [x for x in g if x[1].season == s0], "The seasons after": [x for x in g if x[1].season != s0],
                    "First half of a season": [x for x in g if half.get((x[1].id, x[2])) is True], "Second half of a season": [x for x in g if half.get((x[1].id, x[2])) is False]}
            for r, pt in zip(q[side]["rows"], q[side]["parts"]):
                at = f"{sec}, {side}, {r[0]}"
                if not look.eq(f"{at} is known", r[0] in want, True):
                    continue
                h = [x[0] for x in want[r[0]]]
                runs = sum(x.runs for x in h)
                if side == "bat":
                    outs, bf = sum(x.out for x in h), sum(x.balls for x in h)
                    look.eq(at, (r[1], r[2]), (len(h), runs))
                    look.text(f"{at} average", r[3], per(runs, outs), 2)
                    look.text(f"{at} strike rate", r[4], per(runs, bf, 100), 1)
                    look.eq(f"{at} parts", tuple(pt[k] for k in ("runs", "outs", "bf", "inns")), (runs, outs, bf, len(h)))
                else:
                    n, wk, sent = len({x[1].id for x in want[r[0]]}), sum(x.wkts for x in h), sum(x.balls for x in h)
                    look.eq(at, (r[1], r[2], r[3]), (n, wk, runs))
                    look.text(f"{at} average", r[4], per(runs, wk), 2)
                    look.text(f"{at} economy", r[5], per(runs, sent, 6), 2)
                    look.eq(f"{at} parts", tuple(pt[k] for k in ("bruns", "wkts", "bballs", "binns")), (runs, wk, sent, n))


@check("the bowling splits", "pages players", "/api/player")
def bowl_splits(look, got):
    o = P2.page(look, got)
    s = ((got.get("bowling") or {}).get("splits") or {}) if o else {}
    if not s.get("rows"):
        return
    balls = o[3]
    look.eq("overall", s["overall"], per(sum(w.runs for w, _, _ in balls), sum(w.balls for w, _, _ in balls), 6), by=0.0051)
    for block in s["rows"]:
        if block["title"] == "Bowling first or second":
            continue
        ways = {"Against each team": lambda w, m, x: x.team, "Home or away": lambda w, m, x: m.where(w.team).capitalize()}
        if not look.eq(f"{block['title']} is known", block["title"] in ways, True):
            continue
        by = defaultdict(list)
        for z in balls:
            by[ways[block["title"]](*z)].append(z[0])
        for r in block["rows"]:
            g = by[r["label"]]
            wk, runs, sent = sum(w.wkts for w in g), sum(w.runs for w in g), sum(w.balls for w in g)
            look.eq(f"{r['label']}: economy", r["value"], per(runs, sent, 6), by=0.0051)
            look.eq(f"{r['label']}: words", r["note"].split(",")[0], f"{wk:,} wicket{'' if wk == 1 else 's'}" if wk else "no wickets")
            z = re.search(r"average ([\d.,]+)", r["note"])
            if z:
                look.text(f"{r['label']}: average", z[1], per(runs, wk), 1)


@check("what a start usually becomes", "pages players", "/api/player")
def usual_finish(look, got):
    """Of the scores past the start by the first seven in the order here, the share that went on to the end of it."""
    o = P1.picked(look, got)
    f = ((got.get("batting") or {}).get("convert") or {}).get("finish") if o else None
    if not f or not f.get("single") or len(o[1]) != 1:
        return
    a, z = int(re.sub(r"\D", "", f["start"])), int(re.sub(r"\D", "", f["end"]))
    every = [i for i in P1.innings(look.t)[0][o[1][0]] if i.runs >= a and i.pos <= 7]
    want = per(sum(i.runs >= z for i in every), len(every), 100)
    look.eq("the usual share", f["usual"], want, by=0.0051)
    for r in f["rows"]:
        look.eq(f"{r['player']}: the usual beside it", r["usual"], want, by=0.0051)


def dues(t, secs=None) -> dict:
    """{(batter, bowler): {(match, innings): the times out to expect}} over every innings of these competitions (all of them when left out): the bowler's balls that day at how often they take a
    wicket in that competition (600 usual balls beside their own), shared among all who batted as wickets were shared in these matches, and how easily that batter gets out to bowlers (five times
    beside their own)."""
    key = tuple(sorted(secs or P1.beaten_by(t)[0]))
    kept = t.__dict__.setdefault("_dues", {})
    if key in kept:
        return kept[key]
    every, hits, due = [], 0, 0.0
    for sec in key:
        inns = defaultdict(list)
        for i in P1.beaten_by(t)[0].get(sec, []):
            inns[i.m.id, i.x.no].append(i)
        sp = P1.spells(t)[0].get(sec, [])
        balls, took = Counter(), Counter()
        for w, _, _ in sp:
            balls[w.player] += w.balls
            took[w.player] += w.wkts
        usual = sum(took.values()) / max(sum(balls.values()), 1)
        rate = {p: (took[p] + 600 * usual) / (balls[p] + 600) for p in balls}
        for k, v in inns.items():
            bowl = {w.player: w.balls * rate[w.player] for w in v[0].x.bowl if w.balls}
            due += sum(bowl.values()) * len(v)
            hits += sum(bool(i.out) and i.by in bowl for i in v)
            every.append((k, v, bowl))
    share = hits / due if due else 0.0
    owed, out = Counter(), Counter()
    for _, v, bowl in every:
        for i in v:
            owed[i.p] += sum(bowl.values()) * share
            out[i.p] += bool(i.out) and i.by in bowl
    res: dict = defaultdict(dict)
    for k, v, bowl in every:
        for i in v:
            for w, e in bowl.items():
                res[i.p, w][k] = e * share * (out[i.p] + 5) / (owed[i.p] + 5)
    kept[key] = res
    return res


@check("who gets whom out: the usual beside it", "pages close", "")
def usual_out(look, got):
    """The preview's two tables (every match of the career says how often each of them takes a wicket or gets out; the meetings are the ones asked about) and Batter v bowler."""
    if look.path == "/api/preview":
        sides, me, opp = (got.get("body") or {}).get("matchups") or [], got.get("mine") or got.get("me"), got.get("opp")
        on = {"Tests", "ODIs", "T20Is"} if got.get("format") == "All" else {got.get("format") or got.get("section")}
        for s in sides if me and opp else []:
            if "Usual" not in s.get("cols", []):
                continue
            col = {c: j for j, c in enumerate(s["cols"])}
            for r in s["rows"]:
                v = dues(look.t).get((r[col["Batter"]], r[col["Bowler"]]), {})
                ours = lambda m: {me, opp} == set(m.teams) and m.section in on      # noqa: E731, B023
                look.eq(f"{r[col['Bowler']]} v {r[col['Batter']]}: the usual", float(r[col["Usual"]]), sum(e for k, e in v.items() if got.get("mu") or ours(look.t.by_id[k[0]])), by=0.0501)
    if look.path == "/api/stories" and got.get("tab") == "Batter v bowler" and got.get("one") and "Usual" in got["one"]["cols"]:
        g, bat = got["one"], got.get("batter")
        for r in g["rows"]:
            pair = (bat, r[0]) if bat else (r[0], got.get("bowler"))
            look.eq(f"{pair[1]} v {pair[0]}: the usual", float(r[g["cols"].index("Usual")]), sum(dues(look.t, got["ticked"]).get(pair, {}).values()), by=0.0501)


@check("how often it would usually have been", "pages players", "/api/player")
def usual_duels(look, got):
    """Beside a batter's nemesis: how often that bowler would usually have got them out. Every time both were in the same innings, a wicket falls to the bowlers in the measure each takes them there, so the
    hint's own meetings and times are counted; and no bowler's usual is more than the meetings."""
    n = ((got.get("batting") or {}).get("nemesis") or {}) if P1.picked(look, got) else {}
    if not n.get("lucks"):
        return
    p, secs, _, mine_ = P1.picked(look, got)
    ins = {(i.m.id, i.x.no): i for i in mine_}
    for r, u, k in zip(n["rows"], n["usual"], n["lucks"]):
        who = r["label"]
        met = [z for z in P1.spells(look.t)[1].get(who, []) if (z[1].id, z[2].no) in ins and z[0].team != ins[z[1].id, z[2].no].team]
        q = re.search(r"(never|once|twice|\d+ times) in (\d+) meetings?", k["tip"])
        if look.eq(f"{who}: the hint says how often, and in how many meetings", bool(q), True):
            times = {"never": 0, "once": 1, "twice": 2}.get(q[1]) if q[1] in ("never", "once", "twice") else int(q[1].split()[0])
            look.eq(f"{who}: the hint's meetings", int(q[2]), len(met))
            look.eq(f"{who}: the hint's times", times, r["value"])
        look.eq(f"{who}: the usual isn't more than the meetings", 0 <= u <= len(met), True)
        look.eq(f"{who}: the usual", u, sum(dues(look.t, secs).get((p, who), {}).values()), by=0.0501)


@check("the series to pick from", "pages players", "/api/player")
def series_to_pick(look, got):
    f = got.get("filters")
    if look.path != "/api/player" or not f or not f.get("series"):
        return
    t, p, sid = look.t, got["player"], {}
    ms = [m for m in t.matches if any(p == b.player for x in m.listed for b in x.bat) or any(p == w.player for x in m.inns for w in x.bowl)]
    c = t.career.matches
    sid = dict(zip(c.match_id.astype(str), c.series_id.fillna("")))
    by = Counter(sid[m.id] for m in ms if sid[m.id])
    for r in f["series"]:
        if r["key"].startswith("s:"):
            look.eq(f"{r['label']}: their matches in it", r["matches"] >= by[r["key"][2:]] > 0, True)


_ = BEFORE

"""A player's Story tab and the pieces around it, counted again (see charts.py): match impact, the career in three acts, impact and rank, the five greatest matches (30E, 30F, 30G), the
milestones, the firsts, when they fire, the odd ones, two seasons side by side, the journey, their share of the side, every format, the matches they won, bouncing back, big days, where they
played and the four situations."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from charts import check, per
from charts_players import ave, high, innings, said_ave, spells
from truth import BEFORE, award, played_by, worth

GOALS = {"t20": dict(runs=(500, 1000, 2000), wickets=(25, 50, 100)), "one": dict(runs=(1000, 2000, 5000), wickets=(50, 100, 150)),
         "multi": dict(runs=(1000, 2000, 5000, 10000), wickets=(50, 100, 200, 300))}
FIFTY, HAUL = {"t20": 50, "one": 50, "multi": 100}, {"t20": 3, "one": 4, "multi": 5}


def sides(m) -> dict:
    """played_by(m), kept with the match itself (a career that grows splits a shared name later on: kept by the match's id, the names were the old ones)."""
    if not hasattr(m, "_sides"):
        m._sides = played_by(m)
    return m._sides


def team_in(m, p: str) -> str | None:
    return next((t for t, ps in sides(m).items() if p in ps), None)


def points(t, section: str) -> dict:
    """{match: {(side, player): points}} in a whole competition, by its usual pace."""
    if not hasattr(t, "_points"):
        t._points = {}
    if section not in t._points:
        ms = [m for m in t.pick(section=section) if not m.no_ball()]
        r = b = c = n = 0
        for m in ms:
            for x in m.inns:
                r, b = r + sum(q.runs for q in x.bat if q.batted), b + sum(q.balls for q in x.bat if q.batted)
                c, n = c + sum(w.runs for w in x.bowl), n + sum(w.balls for w in x.bowl)
        pace = (r / max(b, 1), c / max(n, 1))
        t._points[section] = {m.id: worth(m, pace) for m in ms}
    return t._points[section]


def job_table(t, section: str) -> dict:
    from ccstats import whatfor
    if not hasattr(t, "_jobs"):
        t._jobs = {}
    if section not in t._jobs:
        t._jobs[section] = whatfor.jobs(t.career, section)
    return t._jobs[section]


def usual(t, section: str) -> dict:
    """{job: a match by somebody there for it, on average}."""
    if not hasattr(t, "_usualp"):
        t._usualp = {}
    if section not in t._usualp:
        g, job = defaultdict(list), job_table(t, section)
        for d in points(t, section).values():
            for (_, p), v in d.items():
                g[job.get(p, "bat")].append(v)
        t._usualp[section] = {k: sum(v) / len(v) for k, v in g.items()}
    return t._usualp[section]


def who(look, got):
    """(player, competition) of a player's page on one competition, every season."""
    if look.path != "/api/player" or not got.get("player") or len(got.get("ticked") or []) != 1 or got.get("season") not in ("", None, "All seasons"):
        return None
    return got["player"], got["ticked"][0]


def mine_of(t, p, sec):
    return [m for m in t.pick(section=sec) if p in {q for ps in sides(m).values() for q in ps}]


@check("match by match, what it was worth", "players pages", "")
def impact(look, got):
    o = who(look, got)
    if not o or not (got.get("story") or {}).get("impact"):
        return
    p, sec = o
    d, pts = got["story"]["impact"], points(look.t, sec)
    ms = [(m, k[0], v) for m in look.t.pick(section=sec) for k, v in pts.get(m.id, {}).items() if k[1] == p]
    look.eq("which matches", [r["id"] for r in d["rows"]], [m.id for m, _, _ in ms])
    for r, (m, team, v) in zip(d["rows"], ms):
        look.eq(f"{r['label']} worth", r["value"], v, by=0.5 + 1e-6)
        look.eq(f"{r['label']} won", r["won"], m.winner == team and m.how == "win")
    all_ = defaultdict(list)
    for x in pts.values():
        for (_, q), v in x.items():
            all_[q].append(v)
    own = sum(v for *_, v in ms) / len(ms)
    need = min(3, len(ms))
    pool = {q: sum(v) / len(v) for q, v in all_.items() if len(v) >= need}
    g = re.match(r"Average ([−-]?[\d,]+) a match, number ([\d,]+) of the ([\d,]+) players? here with (\d+)\+ match", d["shows"])
    look.eq("the sentence is there", bool(g), True)
    if g:
        a, b, c, e = (int(x.replace(",", "").replace("−", "-")) for x in g.groups())
        look.eq("average", a, own, by=0.5 + 1e-6)
        look.eq("number", (b, c, e), (1 + sum(v > own + 1e-9 for v in pool.values()), len(pool), need))
    top = max(v for *_, v in ms)
    look.eq("best", d["best_id"] in {m.id for m, _, v in ms if v >= top - 1e-6}, True)


@check("30E 30F 30G the career's story", "players pages", "")
def story(look, got):
    o = who(look, got)
    if not o or not (got.get("story") or {}).get("look"):
        return
    p, sec = o
    t, d = look.t, got["story"]["look"]
    job = job_table(t, sec).get(p, "both")
    key = {"bat": "runs", "bowl": "wickets"}.get(job, "points")
    if not hasattr(t, "_season_tot"):
        t._season_tot = {}
    if sec not in t._season_tot:
        tot = defaultdict(lambda: defaultdict(Counter))
        for m in t.pick(section=sec):
            for (_, q), v in points(t, sec).get(m.id, {}).items():
                tot["points"][m.season][q] += v
            if not m.no_ball():
                for x in m.listed:
                    for b in x.bat:
                        if b.batted:
                            tot["runs"][m.season][b.player] += b.runs
                    for w in x.bowl:
                        tot["wickets"][m.season][w.player] += w.wkts
        t._season_tot[sec] = tot
    tot = t._season_tot[sec][key]
    ms = [(m, k[0], v) for m in t.pick(section=sec) for k, v in points(t, sec).get(m.id, {}).items() if k[1] == p]
    by = defaultdict(list)
    for m, team, v in ms:
        by[m.season].append((m, team, v))
    look.eq("the seasons", [r["season"] for r in d["rows"]], sorted(by))
    us = usual(t, sec)[job_table(t, sec).get(p, "bat")]
    places = []
    for r in d["rows"]:
        g, s = by[r["season"]], r["season"]
        own = tot[s][p]
        pos = [v for v in tot[s].values() if v > 1e-9]
        place = 1 + sum(v > own + 1e-9 for v in pos) if own > 1e-9 else None
        places.append(place)
        look.eq(f"{s} matches, won", (r["matches"], r["won"]), (len(g), sum(m.winner == tm and m.how == "win" for m, tm, _ in g)))
        look.eq(f"{s} worth", r["value"], sum(v for *_, v in g) / len(g), by=0.0051)
        look.eq(f"{s} usual", r["usual"], us, by=0.0051)
        look.eq(f"{s} place", (r["place"], r["of"]), (place, len(pos)))
    look.eq("the whole time", (d["matches"], round(d["average"], 1)), (len(ms), round(sum(v for *_, v in ms) / len(ms), 1)) if abs(d["average"] - sum(v for *_, v in ms) / len(ms)) > 0.0051 else (len(ms), round(d["average"], 1)))
    a = d.get("acts")
    known = [x for x in places if x]
    want = len(places) >= 3 and known and min(known) <= 25
    look.eq("three acts or not", bool(a), bool(want))
    if a and want:
        top = next(k for k in (3, 10, 25) if min(known) <= k)
        at = [i for i, x in enumerate(places) if x and x <= top]
        cut = [list(range(at[0])), list(range(at[0], at[-1] + 1)), list(range(at[-1] + 1, len(places)))]
        look.eq("the company", a["top"], top)
        look.eq("where it's cut", [(x["seasons"], x["at_top"]) for x in a["acts"]], [(c, sum(i in at for i in c)) for c in cut if c])
        ss = [r["season"] for r in d["rows"]]
        for x in a["acts"]:
            g = [v for i in x["seasons"] for v in by[ss[i]]]
            look.eq(f"{x['name']} worth", (x["matches"]), len(g))
            look.eq(f"{x['name']} a match", x["value"], sum(v for *_, v in g) / len(g), by=0.0051)
            look.eq(f"{x['name']} best", x["best"]["value"], max(v for *_, v in g), by=0.0051)
    f = (d.get("five") or {}).get("cards") or []
    good = sorted((x for x in ms if x[2] > 1e-9), key=lambda x: (-round(x[2], 6), x[0].date, x[0].id))[:5]
    look.eq("the five greatest", [c["id"] for c in f], [m.id for m, _, _ in good])
    for c, (m, team, v) in zip(f, good):
        look.eq(f"{c['id']}", (c["opp"], c["outcome"]), (m.other(team), {"N": "NR", **({"T": "D"} if BEFORE else {})}.get(m.side(team), m.side(team))))
        look.eq(f"{c['id']} worth", c["value"], v, by=0.0051)
        look.eq(f"{c['id']} times", c["times"], v / us if us > 0 else None, by=0.0051)       # (a usual match worth nothing, or less, has no "so many times" of it)


@check("the milestones", "players pages", "")
def milestones(look, got):
    o = who(look, got)
    if not o or not (got.get("story") or {}).get("milestones"):
        return
    p, sec = o
    t, d = look.t, got["story"]["milestones"]
    if not hasattr(t, "_miles"):
        t._miles = {}
    if sec not in t._miles:
        ms = [m for m in t.pick(section=sec)]
        kind = ms[0].kind
        got_ = {}
        seq = defaultdict(lambda: defaultdict(list))         # {what: {player: [(match, how many)]}}
        if kind == "multi":
            for m in ms:
                r, w = Counter(), Counter()
                for x in m.listed:
                    for b in x.bat:
                        r[b.player] += b.runs if b.batted else 0
                    for z in x.bowl:
                        w[z.player] += z.wkts
                for ps in sides(m).values():
                    for q in ps:
                        seq["runs"][q].append((m, r[q]))
                        seq["wickets"][q].append((m, w[q]))
        else:
            for i in innings(t)[0][sec]:
                seq["runs"][i.p].append((i.m, i.runs))
            for w, m, _ in spells(t)[0][sec]:
                seq["wickets"][w.player].append((m, w.wkts))
        for what, by in seq.items():
            for goal in GOALS[kind][what]:
                for q, v in by.items():
                    s = 0
                    for n, (m, k) in enumerate(v, start=1):
                        s += k
                        if s >= goal:
                            got_.setdefault((what, goal), {})[q] = (n, str(m.date)[:10])
                            break
        t._miles[sec] = kind, got_
    kind, all_ = t._miles[sec]
    unit = "matches" if kind == "multi" else "innings"
    look.eq("counted in", d["unit"], unit)
    want = []
    for what in ("runs", "wickets"):
        for goal in GOALS[kind][what]:
            g = all_.get((what, goal), {})
            if p in g:
                want.append((f"{goal:,} {what}", f"{g[p][0]} {unit}", f"{1 + sum(v[0] < g[p][0] for v in g.values())} of {len(g)}", g[p][1]))
    look.eq("the milestones", sorted((r["milestone"], r["took"], r["fastest"].replace(",", ""), r["date"]) for r in d["rows"]), sorted(want))


@check("the firsts", "players", "")
def firsts(look, got):
    f = (got.get("story") or {}).get("firsts")
    if look.path != "/api/player" or not f:
        return
    p, t = got["player"], look.t
    mine = [m for m in t.matches if p in {q for ps in sides(m).values() for q in ps}]
    bat, ball = innings(t)[1].get(p, []), [(m, w) for w, m, _ in spells(t)[1].get(p, [])]
    first = lambda v, ok: next((x for x in v if ok(x)), None)      # noqa: E731
    want = {"First match": mine[0].id if mine else None}
    for what, lo in (("First run", 1), ("First fifty", 50), ("First hundred", 100), ("First 150", 150), ("First double hundred", 200)):
        x = first(bat, lambda i, lo=lo: i.runs >= lo)
        want[what] = x.m.id if x else None
        r = next((r for r in f if r["what"] == what), None)
        if r and x and lo >= 50:
            look.eq(f"{what} says", r["detail"], f"{x.runs}{'' if x.out else '*'} ({x.balls} balls)")
    for what, lo in (("First wicket", 1), ("First three-for", 3), ("First five-for", 5)):
        x = first(ball, lambda q, lo=lo: q[1].wkts >= lo)
        want[what] = x[0].id if x else None
        r = next((r for r in f if r["what"] == what), None)
        if r and x:
            look.eq(f"{what} says", r["detail"], f"{x[1].wkts}/{x[1].runs}")
    x = first(mine, lambda m: (award(m) or ("", ""))[1] == p)
    want["First Player of the Match"] = x.id if x else None
    have = {r["what"]: r["id"] for r in f}
    for what, i in want.items():
        if what in have or i is None:
            look.eq(what, have.get(what), i)
        else:       # (a bowler's first run and a batter's first wicket aren't said)
            look.eq(what + " is left out", what in ("First run", "First wicket"), True)
    seen = {}
    for m in mine:
        seen.setdefault((team_in(m, p), m.section), m.id)
    for r in f:
        if r["what"].startswith("First match in "):
            look.eq(r["what"] + r["detail"], r["id"], seen.get((r["detail"][4:], r["what"][15:])))
    look.eq("every side in every competition", sum(r["what"].startswith("First match in ") for r in f), len([1 for i in seen.values() if i != mine[0].id]))
    look.eq("in order", [r["date"] for r in f], sorted(r["date"] for r in f))
    look.eq("nothing before the first match", all(r["date"] >= str(mine[0].date)[:10] for r in f), True)


@check("when they fire", "players pages", "")
def fires(look, got):
    o = who(look, got)
    if not o or not (got.get("story") or {}).get("fires"):
        return
    p, sec = o
    t = look.t
    ms = mine_of(t, p, sec)
    if not ms:
        return
    kind = ms[0].kind
    job = job_table(t, sec).get(p, "both")
    big = {i.m.id for i in innings(t)[1].get(p, []) if i.section == sec and i.runs >= FIFTY[kind]}
    haul = {m.id for w, m, _ in spells(t)[1].get(p, []) if m.section == sec and w.wkts >= HAUL[kind]}

    def won(g):
        c = Counter(m.side(team_in(m, p)) for m in g)
        n = c["W"] + c["L"] + (c["D"] if kind == "multi" else 0)
        return per(c["W"], n, 100)
    want = []
    for ids, label, not_ in ((big, f"{FIFTY[kind]}+ with the bat", "bowl"), (haul, f"{HAUL[kind]}+ wickets", "bat")):
        if ids and job != not_:
            a, b = [m for m in ms if m.id in ids], [m for m in ms if m.id not in ids]
            want.append((label, len(a), won(a), won(b)))
    rows = got["story"]["fires"]["rows"]
    look.eq("what they did", [(r["label"], r["times"]) for r in rows], [w[:2] for w in want])
    for r, w in zip(rows, want):
        look.text(f"{r['label']} won when", r["when"], w[2], 0, "%") if w[2] is not None else look.eq(r["label"], r["when"], "–%")
        look.text(f"{r['label']} won otherwise", r["other"], w[3], 0, "%") if w[3] is not None else look.eq(r["label"], r["other"], "–%")


@check("the odd ones", "players pages", "")
def quirks(look, got):
    o = who(look, got)
    if not o or (got.get("story") or {}).get("quirks") is None:
        return
    p, sec = o
    t = look.t
    say = got["story"]["quirks"]
    if job_table(t, sec).get(p, "both") == "bowl":
        look.eq("nothing odd about a bowler's batting", say, [])
        return
    mine = [i for i in innings(t)[1].get(p, []) if i.section == sec]
    find = lambda s: next((x for x in say if s in x), None)      # noqa: E731
    n = [str(i.runs) for i in mine if i.out and 90 <= i.runs <= 99]
    x = find("nineties")
    look.eq("nineties", x.split(": ")[1].rstrip(".") if x else "", ", ".join(n))
    d = Counter(i.m.id for i in mine if i.runs == 0 and i.out)
    x = find("out for 0 in both")
    look.eq("pairs", int(re.search(r"(\d+) pair", x)[1]) if x else 0, sum(v >= 2 for v in d.values()))
    k = sum(not i.out for i in mine)
    x = find("Not out in")
    look.eq("not outs", tuple(map(int, re.search(r"in (\d+) of (\d+) innings \((\d+)%", x).groups())) if x else (0,), (k, len(mine), round(100 * k / len(mine) - 1e-9)) if k else (0,), 1) if not x or not k else \
        look.eq("not outs", x.split("Not out in ")[1], f"{k} of {len(mine)} innings ({k / len(mine) * 100:.0f}%).")
    r, tot = sum(i.runs for i in mine if i.x.runs > 0), sum(i.x.runs for i in mine if i.x.runs > 0)
    x = find("of their team's runs")
    look.eq("their share", x.split("Makes ")[1].split("%")[0] if x else None, f"{r / tot * 100:.1f}" if tot else None)
    nxt = [mine[j + 1] for j, i in enumerate(mine[:-1]) if i.runs >= 100]
    x = find("After a hundred")
    look.eq("after a hundred", x.split("hundred: ")[1].split(" (")[0] if x else "", ", ".join(f"{i.runs}{'' if i.out else '*'}" for i in nxt))
    if x and nxt:
        g = re.search(r"average ([\d.,]+) against ([\d.,–]+) overall", x) or re.search(r"(not out in any of them)(?:; averages ([\d.,]+) overall)?", x)
        look.text("after a hundred, on average", g[1] if g[1][0] != "n" else "–", said_ave(nxt), 1)
        look.text("overall", g[2] or "–", said_ave(mine), 1)


@check("two seasons side by side", "players", "")
def two(look, got):
    o = who(look, got)
    if not o or not (got.get("story") or {}).get("compare"):
        return
    p, sec = o
    t, d = look.t, got["story"]["compare"]
    ms = mine_of(t, p, sec)
    look.eq("the seasons", d["seasons"], sorted({m.season for m in ms}, reverse=True))
    bat, ball = [i for i in innings(t)[1].get(p, []) if i.section == sec], [(m, w) for w, m, _ in spells(t)[1].get(p, []) if m.section == sec]
    for s, c in d["per"].items():
        g, h = [i for i in bat if i.season == s], [w for m, w in ball if m.season == s]
        n = sum(m.season == s for m in ms)
        r, outs, balls = sum(i.runs for i in g), sum(i.out for i in g), sum(i.balls for i in g)
        want = {"Batting Mat": (n, 0), "Matches": (n, 0), "Batting Inns": (len(g), 0), "Batting Runs": (r, 0), "Batting Avg": (per(r, outs), 2), "Batting SR": (per(r, balls, 100), 1),
                "Batting 100": (sum(i.runs >= 100 for i in g), 0), "Batting 50": (sum(50 <= i.runs < 100 for i in g), 0)}
        gave, took, sent = sum(w.runs for w in h), sum(w.wkts for w in h), sum(w.balls for w in h)
        want |= {"Bowling Wkts": (took, 0), "Bowling Avg": (per(gave, took), 2), "Bowling Econ": (per(gave, sent, 6), 2), "Bowling SR": (per(sent, took), 1)}
        for k, v in c.items():
            if k not in want:
                look.eq(f"{s} {k} is known", False, True)
                continue
            m_, dec = want[k]
            if v["v"] is None:           # (nothing done that season)
                look.eq(f"{s} {k}", 0 if not m_ else m_, 0)
            else:
                look.text(f"{s} {k}", v["text"], m_, dec)


@check("the journey, stop by stop", "players", "")
def journey(look, got):
    if look.path != "/api/player" or not got.get("journey"):
        return
    p, t = got["player"], look.t
    stop = defaultdict(list)
    for m in t.matches:
        tm = team_in(m, p)
        if tm:
            stop[tm, m.event, m.season].append(m)
    look.eq("the stops", sorted((r["team"], r["section"], r["season"]) for r in got["journey"]), sorted(stop))
    runs, wk = Counter(), Counter()
    for i in innings(t)[1].get(p, []):
        runs[i.m.id] += i.runs
    for w, m, _ in spells(t)[1].get(p, []):
        wk[m.id] += w.wkts
    for r in got["journey"]:
        g = stop.get((r["team"], r["section"], r["season"]), [])
        if g:
            look.eq(f"{r['section']} {r['season']} {r['team']}", (r["matches"], r["runs"], r["wickets"], r["first"], r["last"]),
                    (len(g), sum(runs[m.id] for m in g), sum(wk[m.id] for m in g), min(str(m.date)[:10] for m in g), max(str(m.date)[:10] for m in g)))
    look.eq("in order", [r["first"] for r in got["journey"]], sorted(r["first"] for r in got["journey"]))


@check("their share of the side", "players", "")
def share(look, got):
    if look.path != "/api/player" or not got.get("share"):
        return
    p, t = got["player"], look.t
    if not hasattr(t, "_side_tot"):
        t._side_tot = defaultdict(Counter)
        for m in t.matches:
            for tm in m.teams:
                t._side_tot[m.section, m.season, tm]["games"] += 1
            for x in m.inns:
                if m.no_ball():
                    continue
                t._side_tot[m.section, m.season, x.team]["runs"] += sum(b.runs for b in x.bat if b.batted)
                t._side_tot[m.section, m.season, x.opp]["wkts"] += sum(w.wkts for w in x.bowl)
    g = defaultdict(Counter)
    for m in t.matches:
        tm = team_in(m, p)
        if tm:
            g[m.section, m.season, tm]["games"] += 1
    for i in innings(t)[1].get(p, []):
        g[i.section, i.season, i.team]["runs"] += i.runs
    for w, m, _ in spells(t)[1].get(p, []):
        g[m.section, m.season, w.team]["wkts"] += w.wkts
    look.eq("the rows", sorted((r["section"], r["season"], r["team"]) for r in got["share"]), sorted(g))
    for r in got["share"]:
        k = (r["section"], r["season"], r["team"])
        a, b = g[k], t._side_tot[k]
        look.eq(f"{k}", (r["matches"], r["team_matches"], r["runs"], r["team_runs"], r["wickets"], r["team_wickets"]), (a["games"], b["games"], a["runs"], b["runs"], a["wkts"], b["wkts"]))
        look.eq(f"{k} share", r["run_share"], per(a["runs"], b["runs"], 100), by=0.0051)
        look.eq(f"{k} share of the wickets", r["wicket_share"], per(a["wkts"], b["wkts"], 100), by=0.0051)


@check("every format against its own usual", "players", "")
def formats(look, got):
    if look.path != "/api/player" or not got.get("formats"):
        return
    p, t = got["player"], look.t
    if not hasattr(t, "_base"):
        t._base = {}
    for r in got["formats"]["rows"]:
        s = r["section"]
        if s not in t._base:
            a, w = innings(t)[0][s], [z for z, _, _ in spells(t)[0][s]]
            runs = sum(i.runs for i in a)
            t._base[s] = (per(runs, sum(i.out for i in a)), per(runs, sum(i.balls for i in a), 100), per(sum(z.runs for z in w), sum(z.wkts for z in w)))
        av, sr, bv = t._base[s]
        g, h = [i for i in innings(t)[1].get(p, []) if i.section == s], [w for w, m, _ in spells(t)[1].get(p, []) if m.section == s]
        rs, balls = sum(i.runs for i in g), sum(i.balls for i in g)
        a, q, b = ave(g), per(rs, balls, 100), per(sum(w.runs for w in h), sum(w.wkts for w in h))
        look.eq(f"{s}", (r["matches"], r["runs"], r["wickets"]), (len(mine_of(t, p, s)), rs, sum(w.wkts for w in h)))
        for k, v, u in (("average", a, None), ("strike_rate", q, None), ("bowl_average", b, None), ("bat_vs", a, av), ("sr_vs", q, sr)):
            look.eq(f"{s} {k}", r[k], None if v is None or (k.endswith("_vs") and not u) else v if u is None else (v / u - 1) * 100, by=0.0051)
        look.eq(f"{s} bowl_vs", r["bowl_vs"], (bv / b - 1) * 100 if b and bv else None, by=0.0051)
    look.eq("every competition", sorted(r["section"] for r in got["formats"]["rows"]), sorted({m.section for m in t.matches if team_in(m, p)}))


@check("the matches they won", "players", "")
def won(look, got):
    w = got.get("winners")
    if look.path != "/api/player" or not w:
        return
    p, t = got["player"], look.t
    mine = [m for m in t.matches if team_in(m, p)]
    won_ = [m for m in mine if m.how == "win" and m.winner == team_in(m, p)]
    best = [m for m in won_ if (award(m) or ("", ""))[1] == p]
    look.eq("wins their side had", w["wins"], len(won_))
    look.eq("the ones they won", sorted(x["id"] for q in w["players"] for x in q["matches"]), sorted(m.id for m in best))
    if won_:
        one = {0: "Their side won once in the games they played: somebody else was the player of the match.", 1: "Player of the match in the only win their side had in the games they played."}[len(best[:1])]
        look.eq("the sentence", w["line"], one if len(won_) == 1 else f"Player of the match in {f'{len(best):,}' if best else 'none'} of the {len(won_):,} wins their side had in the games they played" + (f" ({len(best) / len(won_) * 100:.0f}%)." if best else "."))


def figures(g) -> str:
    r = sum(i.runs for i in g)
    return f"{r:,} run{'' if r == 1 else 's'}" + (f" at {r / sum(i.out for i in g):.1f}" if any(i.out for i in g) else ", never out")


def spell_figures(g) -> str:
    k = sum(w.wkts for w in g)
    return f"{k:,} wicket{'' if k == 1 else 's'} at {sum(w.runs for w in g) / k:.1f}" if k else "no wickets"


@check("bouncing back", "players", "")
def bounce(look, got):
    o = who(look, got)
    if not o or not got.get("bounce"):
        return
    p, sec = o
    t = look.t
    bat, ball = [i for i in innings(t)[1].get(p, []) if i.section == sec], [(m, w) for w, m, _ in spells(t)[1].get(p, []) if m.section == sec]

    def after(rows, mid, poor):
        """The innings of the next match played after each match with a poor one."""
        games = list(dict.fromkeys(mid(r) for r in rows))
        bad = {mid(r) for r in rows if poor(r)}
        nxt = {games[k + 1] for k, g in enumerate(games[:-1]) if g in bad}
        return sum(poor(r) for r in rows), [r for r in rows if mid(r) in nxt], len(nxt)
    for side, rows, mid, poor, say in (("bat", bat, lambda i: i.m.id, lambda i: i.out and i.runs < 10, lambda g: figures(g)),
                                       ("bowl", ball, lambda x: x[0].id, lambda x: x[1].wkts == 0 and x[1].runs >= 30, lambda g: spell_figures([w for _, w in g]))):
        d = got["bounce"].get(side)
        n, then, games = after(rows, mid, poor)
        look.eq(f"{side} poor ones", d["poor"] if d else 0, n)
        if d:
            look.eq(f"{side} followed", d["followed"], games)
            look.eq(f"{side} what came next", d["after"], say(then) if then else "–")
            look.eq(f"{side} their usual", d["usual"], say(rows))


@check("where they played", "players", "")
def countries(look, got):
    o = who(look, got)
    if not o or not got.get("countries"):
        return
    p, sec = o
    t, c = look.t, got["countries"]
    host = t.career.matches.set_index(t.career.matches.match_id.astype(str)).hosted_in.fillna("").to_dict() if "hosted_in" in t.career.matches else {}
    at = lambda m: (host.get(m.id, "") if m.neutral else m.home)      # noqa: E731
    by = defaultdict(lambda: ([], [], []))
    for m in mine_of(t, p, sec):
        by[at(m), team_in(m, p)][0].append(m)
    for i in innings(t)[1].get(p, []):
        if i.section == sec:
            by[at(i.m), i.team][1].append(i)
    for w, m, _ in spells(t)[1].get(p, []):
        if m.section == sec:
            by[at(m), w.team][2].append(w)
    look.eq("how many places", len(c["rows"]), len(by))
    want = []
    for (h, tm), (g, b, w) in by.items():
        r, balls, k, gave, sent = sum(i.runs for i in b), sum(i.balls for i in b), sum(x.wkts for x in w), sum(x.runs for x in w), sum(x.balls for x in w)
        f = lambda v, dec: "–" if v is None else f"{v:,.{dec}f}"      # noqa: E731
        want.append((len(g), r, f(ave(b), 1), f(per(r, balls, 100), 1), k, f(per(gave, k), 1), f(per(gave, sent, 6), 2)))
    look.eq("the figures", sorted(map(str, (tuple(r[1:]) for r in c["rows"]))), sorted(map(str, want)))


@check("the four situations", "players", "")
def patterns(look, got):
    o = who(look, got)
    if not o or not got.get("patterns"):
        return
    p, sec = o
    t = look.t
    for q in got["patterns"]:
        if q["section"] != sec:
            continue
        if q.get("bat"):
            mine = [i for i in innings(t)[1].get(p, []) if i.section == sec]
            fail = [mine[k + 1] for k, i in enumerate(mine[:-1]) if i.out and i.runs < 10]
            rows = {r[0]: r for r in q["bat"]["rows"]}
            for name, g in (("After a failure", fail), ("Every innings", mine)):
                if name in rows:
                    r = rows[name]
                    look.eq(f"bat {name}", (r[1], r[2]), (len(g), sum(i.runs for i in g)))
                    look.text(f"bat {name} average", r[3], ave(g), 2)
        if q.get("bowl"):
            g = defaultdict(lambda: [0, 0, 0])
            for w, m, _ in spells(t)[1].get(p, []):
                if m.section == sec:
                    for k, v in enumerate((w.wkts, w.runs, w.balls)):
                        g[m.id][k] += v
            v = list(g.values())
            fail = [v[k + 1] for k, x in enumerate(v[:-1]) if x[0] == 0]
            rows = {r[0]: r for r in q["bowl"]["rows"]}
            for name, h in (("After a failure", fail), ("Every match", v)):
                if name in rows:
                    r = rows[name]
                    look.eq(f"bowl {name}", (r[1], r[2], r[3]), (len(h), sum(x[0] for x in h), sum(x[1] for x in h)))
        # the halves: league games of their side, the first half has the odd one
        for side, name in (("bat", ("First half", "Second half")),):
            pass


@check("big days", "players", "")
def big(look, got):
    o = who(look, got)
    if not o or not (got.get("big") or {}).get("rows"):
        return
    p, sec = o
    t = look.t
    if not hasattr(t, "_big"):
        t._big = {}
    if sec not in t._big:
        t._big[sec] = {m.id for m in t.pick(section=sec) if m.knockout} | deciders(t, sec)
    ids = t._big[sec]
    for r in got["big"]["rows"]:
        ms = [m for m in mine_of(t, p, sec) if team_in(m, p) == r["team"]]
        look.eq(f"{r['team']} big games", (r["big"], r["ordinary"]), (sum(m.id in ids for m in ms), sum(m.id not in ids for m in ms)))
        for k, on in (("big", True), ("ord", False)):
            b = [i for i in innings(t)[1].get(p, []) if i.section == sec and i.team == r["team"] and (i.m.id in ids) == on]
            w = [x for x, m, _ in spells(t)[1].get(p, []) if m.section == sec and x.team == r["team"] and (m.id in ids) == on]
            look.eq(f"{r['team']} {k} bat", r[f"{k}_bat"], figures(b) if b else "–")
            look.eq(f"{r['team']} {k} bowl", r[f"{k}_bowl"], spell_figures(w) if w else "–")


def big_ones(t, sec) -> set:
    """The matches that mattered most in a competition: knockouts, series deciders, and the close ones: a tie, or won by a wicket or two, or by under 10 runs (T20), 20
    (one-day) or 50 (over several days)."""
    near = {"t20": 10, "one": 20, "multi": 50}
    return deciders(t, sec) | {m.id for m in t.pick(section=sec) if m.knockout or m.how == "tie" or m.how == "win" and (
        m.by == "wickets" and m.margin <= 2 or m.by == "runs" and not m.innings_win and m.margin < near[m.kind])}


def deciders(t, sec) -> set:
    """The last match of a series that was level with one to play."""
    c = t.career.matches
    c = c[c.section == sec]
    out, by, length = set(), defaultdict(list), dict(zip(c.match_id.astype(str), c.series_length))
    sid = dict(zip(c.match_id.astype(str), c.series_id.fillna("")))
    for m in t.pick(section=sec):
        if sid.get(m.id):
            by[sid[m.id]].append(m)
    for g in by.values():
        n = length[g[0].id]
        n = int(n) if n == n and n is not None else len(g)
        if n < 2 or len(g) < n:
            continue
        w = Counter((m.winner or m.tiebreak) for m in g[:n - 1])
        a, b = g[0].teams
        if w[a] == w[b]:
            out.add(g[n - 1].id)
    return out

"""What no counter had looked at yet (tools/deepcheck/unread.py, 25 December), counted again (see charts.py): a league table match day by match day, the halves of a season, every team's rating after every
match, its place at the end of every season, how strong each opponent was, the batting and bowling ratings of the teams, the list of matches, the players' own list and your squads, who came in and went
out from one series to the next, and how exciting a match was."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from charts import check, mine_in, per, picked
from charts_close import rated
from charts_comps import got_, points_by, standing
from charts_leaders import mine as on_page
from charts_teamtabs import tab, told, won


def league_note(t, ms) -> str:
    """The points rule of a competition as the site's league table says it (points_by reads it)."""
    from ccstats.tables import points_rule
    if not hasattr(t, "_comp"):
        m = t.career.matches
        t._comp = dict(zip(m.match_id, zip(m.competition, m.format)))
    return points_rule(*t._comp[ms[0].id])[0] or ""


def the_table(look, r, team: str) -> None:
    """60B and 60D: a table after every match day of it (the group stage's, whose sides met nobody of another group; a second stage's from the results its sides brought along)."""
    t = look.t
    sides, stage = {x["team"] for x in r["teams"]}, r["picked"].count(" · ") and r["picked"].rsplit(" · ", 1)[1].startswith("Super")
    league = r["picked"].rsplit(" · ", 1)[0] if stage else r["picked"]
    ms = [m for m in t.matches if f"{m.event} {m.season}" == league and not m.knockout and set(m.teams) & sides]
    if stage:
        # (the second stage's own games are the ones of its sides after the last game of anybody who didn't get there: a side with more games than the fewest did)
        every = [m for m in t.matches if f"{m.event} {m.season}" == league and not m.knockout]
        games = Counter(x for m in every for x in m.teams)
        rest = [m.date for m in every if any(games[x] == min(games.values()) for x in m.teams)]
        own = [m for m in ms if set(m.teams) <= sides and {g["id"] for x in r["teams"] for g in x["games"]} >= {m.id}]
        brought = {m.id for m in own if rest and m.date <= max(rest)}
        days = sorted({m.date for m in own if m.id not in brought})
        day = {m.id: 1 if m.id in brought else days.index(m.date) + 1 for m in own}
        ms = sorted(own, key=lambda m: (day[m.id], m.date, m.id))
    else:
        ms, brought = sorted(ms, key=lambda m: (m.date, m.id)), set()
        if not all(set(m.teams) <= sides for m in ms):
            return
        days = sorted({m.date for m in ms})
        day = {m.id: days.index(m.date) + 1 for m in ms}
    pts, white = points_by(league_note(t, ms)), ms[0].kind != "multi"
    look.eq("the match days", r["days"], [f"{d:%Y-%m-%d}" for d in days])
    look.eq("whose table it is", [x["team"] for x in r["teams"] if x["mine"]], [team])
    for x in r["teams"]:
        mine = [m for m in ms if x["team"] in m.teams]
        look.eq(f"{x['team']}'s games", sorted((g["day"], g["id"], g["o"], g["opp"]) for g in x["games"]), sorted((day[m.id], m.id, {"N": "NR"}.get(q := got_(m, x["team"]), q), m.other(x["team"])) for m in mine))
        look.eq(f"{x['team']}'s games in all", x["of"] >= len(mine) if not r["done"] else x["of"], True if not r["done"] else len(mine))
    for i, _ in enumerate(days, start=1):
        so = [m for m in ms if day[m.id] <= i]
        had = {x for m in so for x in m.teams}
        look.eq(f"day {i}: who has played", {x["team"] for x in r["teams"] if x["places"][i - 1] is not None}, had & sides)
        if stage:                   # (its run rates are the second stage's own: the points only)
            for x in r["teams"]:
                if x["team"] in had:
                    look.eq(f"day {i} {x['team']} points", x["points"][i - 1], sum(pts(m, x["team"]) for m in so if x["team"] in m.teams) if pts else sum(got_(m, x["team"]) == "W" for m in so if x["team"] in m.teams), by=0.001)
            continue
        order = standing(so, sorted(had), pts, white, False)
        at = {x["team"]: x for x in r["teams"]}
        for pos, x in enumerate(order, start=1):
            if x in at and at[x]["places"][i - 1] is not None:
                look.eq(f"day {i} {x}", at[x]["places"][i - 1], pos)
                look.eq(f"day {i} {x} points", at[x]["points"][i - 1], sum(pts(m, x) for m in so if x in m.teams) if pts else sum(got_(m, x) == "W" for m in so if x in m.teams), by=0.001)
    if q := re.search(r"([^.;]+?) were top the longest, after (\d+) of the (\d+) match days", r["tell"]):
        lead = Counter(next(x["team"] for x in r["teams"] if x["places"][k] == 1) for k in range(len(days)))
        look.eq("who was top the longest", (lead[q[1].strip()], int(q[3])), (int(q[2]), len(days)))
        look.eq("nobody longer", max(lead.values()), int(q[2]))
    if q := re.search(r"among the top (\d+) the longest, after (\d+) of", r["tell"]):
        look.eq("among those who go through the longest", int(q[2]), max(sum(p is not None and p <= int(q[1]) for p in x["places"]) for x in r["teams"]))


@check("My team: where everyone stood", "pages", "/api/myteam")
def stood(look, got):
    t = (got.get("block") or {}).get("stood")
    if look.path == "/api/myteam" and t:
        the_table(look, t, got["team"])


@check("Season: the table match day by match day, and the halves", "pages teams", "/api/team")
def season(look, got):
    pg = got.get("page") or {}
    if pg.get("tab") != "Season" or not pg.get("body"):
        return
    body, team = pg["body"], pg["team"]
    r = body.get("race")
    if r and r.get("teams") and len(pg.get("ticked") or []) == 1:
        the_table(look, r, team)
    h = body.get("halves")
    if h and len(pg.get("ticked") or []) == 1:
        mine = mine_in(picked(look.t, pg), pg["ticked"], team)
        by = defaultdict(list)
        for m in sorted((m for m in mine if not m.knockout), key=lambda m: m.date):
            by[m.season].append(m)
        cut = {s: (g[:len(g) - len(g) // 2], g[len(g) - len(g) // 2:]) for s, g in sorted(by.items())}
        cut["All seasons"] = tuple([m for s in list(by) for m in cut[s][k]] for k in (0, 1))
        draws = any(m.how == "draw" for g in by.values() for m in g)
        look.eq("halves: the seasons", [x[0] for x in h["rows"]], list(cut))
        for s, a, x, b, y in h["rows"]:
            for what, said, pc, g in (("first", a, x, cut[s][0]), ("second", b, y, cut[s][1])):
                look.eq(f"halves {s} {what}", said, told(g, team, draws))
                look.text(f"halves {s} {what} win %", pc, won(g, team), 0, "%")


@check("Team ratings: after every match, every season, against whom", "pages", "/api/rankings")
def ratings(look, got):
    if not on_page(look, got, "/api/rankings", "Team ratings") or not got.get("board"):
        return
    sec = got["section"]
    all_ = rated(look.t, sec)
    line, before, now = defaultdict(list), {}, defaultdict(lambda: 1500.0)
    for m, a, x, b, y in all_:
        before[m.id] = {a: now[a], b: now[b]}
        now[a], now[b] = x, y
        for q in (a, b):
            line[q].append((str(m.date)[:10], now[q], m.id))
    b = got["board"]
    order = sorted(line, key=lambda q: (-round(line[q][-1][1], 6), q))
    look.eq("the strength board: every side, in order", [r["team"] for r in b["rows"]], order)
    for k, r in enumerate(b["rows"], start=1):
        q, mine = r["team"], line[r["team"]]
        look.eq(f"{q}: place, matches", (r["rank"], r["played"]), (k, len(mine)))
        look.eq(f"{q}: rating", r["elo"], mine[-1][1], by=0.051)
        look.eq(f"{q}: the highest it has been", r["peak"], max(1500.0, *(v for _, v, _ in mine)), by=0.051)
        road = ([1500.0] if len(mine) <= b["games"] else []) + [v for _, v, _ in mine][-b["games"]:]
        look.eq(f"{q}'s road", len(r["road"]) == len(road) and all(abs(x - y) <= 0.051 for x, y in zip(r["road"], road)), True)
        look.eq(f"{q}'s last five", (r["ids"], r["last"]), ([i for *_, i in mine[-5:]], [look.t.by_id[i].side(q) for *_, i in mine[-5:]]))
    if g := re.search(r"(?:the last defeat|defeats in the last (\d+)) cost them (\d+)", b["tell"]):
        q, n = b["own"], int(g[1] or 1)
        mine = [1500.0] + [v for _, v, _ in line[q]]
        look.eq("what the defeats cost", int(g[2]), round(mine[-1 - n]) - round(mine[-1]), by=1)
        look.eq("defeats running", [look.t.by_id[i].side(q) for *_, i in line[q][-n:]], ["L"] * n)
    st = got.get("strength")
    if st and st.get("rows"):
        who = got["team"]
        want = [m for m in sorted(look.t.pick(section=sec, team=who), key=lambda m: (m.date, m.id)) if m.how != "no result"]
        look.eq("strength: every match", sorted(r["id"] for r in st["rows"]), sorted(m.id for m in want))
        for r in st["rows"]:
            m, w = look.t.by_id[r["id"]], before[r["id"]]
            me, them = w[who], w[m.other(who)]
            look.eq(f"strength {r['id']}", (r["opp"], r["outcome"]), (m.other(who), m.side(who)))
            look.eq(f"strength {r['id']} mine", r["me"], me, by=0.5 + 1e-6)
            look.eq(f"strength {r['id']} theirs", r["them"], them, by=0.5 + 1e-6)
            look.eq(f"strength {r['id']} the gap", r["gap"], r["them"] - r["me"])
    ra = got.get("race")
    if ra and ra.get("teams") and ra.get("by") == "season":
        end = {}
        for m in look.t.pick(section=sec):
            end[m.season] = max(end.get(m.season, m.date), m.date)
        for k, s in enumerate(ra["labels"]):
            if s not in end:
                continue
            at = {}
            for m, a, x, b, y in all_:
                if m.date <= end[s]:
                    at[a], at[b] = x, y
            order = sorted(at, key=lambda q: (-round(at[q], 6), q))
            for q in ra["teams"]:
                look.eq(f"{q['team']} at the end of {s}", q["ranks"][k], order.index(q["team"]) + 1 if q["team"] in at else None)
                if q["team"] in at:
                    look.eq(f"{q['team']}'s rating at the end of {s}", q["ratings"][k], at[q["team"]], by=0.5 + 1e-6)
    un = got.get("units")
    if un and un.get("rows"):
        units(look, un, sec)


def units(look, un, sec: str) -> None:
    ms = sorted(look.t.pick(section=sec), key=lambda m: (m.date, m.id))
    kind = Counter(m.kind for m in ms).most_common(1)[0][0]
    each = []                 # (side, opponent, runs, wickets, balls) of every match it batted in
    for m in ms:
        for q in sorted(m.teams):
            x = [i for i in m.inns if i.team == q]
            r, w, b = (sum(getattr(i, k) or 0 for i in x) for k in ("runs", "wkts", "balls"))
            if x and (r or b):
                each.append((q, m.other(q), r, w, b))
    made, gave = defaultdict(lambda: [0, 0, 0]), defaultdict(lambda: [0, 0, 0])
    for q, o, *v in each:
        for k in range(3):
            made[q][k] += v[k]
            gave[o][k] += v[k]
    bat, bowl = defaultdict(list), defaultdict(list)          # (a row a match: the runs, a wicket's usual price and how many fell, a ball's usual runs and how many were bowled)
    for q, o, r, w, b in each:
        bat[q].append((r, gave[o][0] / max(gave[o][1], 1), w, gave[o][0] / max(gave[o][2], 1), b))
        bowl[o].append((r, made[q][0] / max(made[q][1], 1), w, made[q][0] / max(made[q][2], 1), b))
    from ccstats.teamdeep import DECAY

    def lately(rows, batting):
        w = [DECAY ** k for k in range(len(rows))][::-1]
        runs = sum(x * r[0] for x, r in zip(w, rows))
        usual = [sum(x * r[1] * r[2] for x, r in zip(w, rows)) or (sum(r[1] for r in rows) / len(rows) if rows and not any(r[2] for r in rows) else 0)]
        if kind != "multi" and any(r[4] for r in rows):
            usual.append(sum(x * r[3] * r[4] for x, r in zip(w, rows)))
        return 1000 * sum(runs / u if batting else u / runs for u in usual) / len(usual) if runs and all(usual) else None
    mine = {q: (lately(bat[q], True), lately(bowl[q], False), len(bat[q])) for q in bat}
    mine = {q: v for q, v in mine.items() if v[0] is not None and v[1] is not None}
    look.eq("units: the teams", sorted(r[0] for r in un["rows"]), sorted(mine))
    for q, a, ra, b, rb, n in un["rows"]:
        if q in mine:
            look.text(f"units {q} batting", a, mine[q][0], 0)
            look.text(f"units {q} bowling", b, mine[q][1], 0)
            look.eq(f"units {q} matches and places", (int(n), int(ra), int(rb)), (mine[q][2], *(1 + sum(v[k] > mine[q][k] + 1e-9 for v in mine.values()) for k in (0, 1))))


@check("Matches: the whole list", "pages", "/api/matches")
def listed(look, got):
    if look.path != "/api/matches":
        return
    secs, team, t = set(got.get("ticked") or []), got.get("team"), look.t
    seasons = set(got.get("picked_seasons") or [])
    every = [m for m in t.matches if (not secs or m.section in secs) and (not team or team == "All teams" or team in m.teams) and (not seasons or m.season in seasons)]
    rows = got.get("matches") or (got.get("scores") or {}).get("results") or []
    if any("–" in s for s in seasons) or not rows:
        return
    look.eq("every match, once, no other", sorted(r["id"] for r in rows), sorted(m.id for m in every))
    ids = [r["id"] for r in rows]
    dates = [str(t.by_id[i].date)[:10] for i in ids if i in t.by_id]
    look.eq("in the order played, the latest first or last", dates in (sorted(dates), sorted(dates, reverse=True)), True)


@check("Players: everybody, and your squads", "pages", "/api/players")
def everybody(look, got):
    if look.path != "/api/players" or not got.get("players"):
        return
    t = look.t
    games, secs, teams = Counter(), defaultdict(set), defaultdict(set)
    for m in t.matches:
        if m.no_ball():                          # (abandoned without a ball: by the official rule nobody played it)
            continue
        for x in {(b.player, i.team) for i in m.inns for b in i.bat} | {(w.player, w.team) for i in m.inns for w in i.bowl}:
            teams[x[0]].add(x[1])
        for p in {b.player for i in m.inns for b in i.bat} | {w.player for i in m.inns for w in i.bowl}:
            games[p] += 1
            secs[p].add(m.section)
    look.eq("everybody, once", sorted(r["player"] for r in got["players"]), sorted(games))
    for r in got["players"]:
        p = r["player"]
        look.eq(f"{p}", (r["matches"], set(r["sections"]), set(r["teams"])), (games[p], secs[p], teams[p]))
    for s in got.get("squads") or []:
        ms = [m for m in t.pick(section=s["section"], team=s["team"], season=s["season"]) if not m.no_ball()]
        last = list(t.pick(team=s["team"]))[-1]
        look.eq(f"{s['team']}: the latest", (s["section"], s["season"]), (last.section, last.season))
        bats, balls = defaultdict(list), defaultdict(list)
        for m in ms:
            for i in m.inns:
                for b in i.bat:
                    if i.team == s["team"]:
                        bats[b.player].append((m.id, b))
                for w in i.bowl:
                    if w.team == s["team"] and w.balls:
                        balls[w.player].append(w)
        look.eq(f"{s['team']}: who", sorted(r["player"] for r in s["players"]), sorted(set(bats) | set(balls)))
        for r in s["players"]:
            p = r["player"]
            b, w = [x for _, x in bats[p] if x.batted], balls[p]
            q = dict(runs=sum(x.runs for x in b), outs=sum(bool(x.out) for x in b), inns=len(b), bruns=sum(x.runs for x in w), bballs=sum(x.balls for x in w), wkts=sum(x.wkts for x in w), binns=len(w))
            look.eq(f"{p} in {s['team']}", r["parts"], q)
            look.eq(f"{p} games", r["games"], len({i for i, _ in bats[p]}))
            look.eq(f"{p} average", r["average"], per(q["runs"], q["outs"]), by=0.0051)
            look.eq(f"{p} economy", r["economy"], per(q["bruns"], q["bballs"], 6), by=0.0051)
            look.eq(f"{p} bowled", (r["bowled"], r["wickets"], r["runs"]), (q["bballs"] > 0, q["wkts"], q["runs"]))


@check("Squad: who came in and who went out", "pages teams", "/api/team")
def squad(look, got):
    b = tab(look, got, "Squad")
    if not b or not b[0].get("changes") or not b[0]["changes"].get("steps"):
        return
    body, team, _, mine = b
    # (a series, or a side's run in one season of a tournament, after another)
    runs, order = defaultdict(list), []
    intl = all(m.level == "International" for m in mine)
    for m in sorted(mine, key=lambda m: m.date):
        k = series_key(look.t, m) if intl else m.season                # (a league side's: one season after another)
        if k not in runs:
            order.append(k)
        runs[k].append(m)
    def figures(ms) -> dict:
        out = defaultdict(lambda: [set(), 0, 0])
        for m in ms:
            for i in m.inns if not m.no_ball() else ():          # (nobody plays in a game abandoned without a ball)
                for x in i.bat:
                    if i.team == team:
                        out[x.player][0].add(m.id)
                        out[x.player][1] += x.runs or 0
                for w in i.bowl:
                    if w.team == team:
                        out[w.player][2] += w.wkts
        return {p: (len(v[0]), v[1], v[2]) for p, v in out.items()}
    # each step is two runs of matches one after the other: found by who changed and their figures
    each = {k: figures(runs[k]) for k in order}
    pairs = [(each[a], each[b_]) for a, b_ in zip(order, order[1:])]
    changed = [({p: b_[p] for p in b_ if p not in a}, {p: a[p] for p in a if p not in b_}) for a, b_ in pairs]
    look.eq("squad changes: as many steps", len(body["changes"]["steps"]), sum(bool(a or b_) for a, b_ in changed))
    # (a bowler is said in wickets, a batter in runs: what isn't said is a dash)
    like = lambda said, true: set(said) == set(true) and all(a in (b, None) for p in said for a, b in zip(said[p], true[p]))      # noqa: E731
    for s in body["changes"]["steps"]:
        said = []
        for k in ("ins", "outs"):
            tb = s.get(k) or {}
            cols = tb.get("cols") or []
            said.append({r[0]: tuple(None if (v := str(dict(zip(cols, r))[c]).replace(",", "")) in ("–", "") else int(v) for c in ("Mat", "Runs", "Wkts")) for r in tb.get("rows") or []})
        look.eq(f"squad change {s['title'][:60]}", any(like(said[0], a) and like(said[1], b_) for a, b_ in changed), True)


def series_key(t, m) -> tuple:
    """What a side's matches are in one after another: a series (by the site's own label of it), else a competition's season."""
    if not hasattr(t, "_series"):
        x = t.career.matches
        t._series = dict(zip(x.match_id, x.series_id))
    return ("s", t._series[m.id]) if t._series.get(m.id) else ("c", m.event, m.season)


# ------------------------------------------------------------------ how exciting a match was
HALF_RUNS = {"t20": 12, "one": 22, "multi": 45}
BY_WICKETS = {"multi": [0, 1.0, 0.85, 0.6, 0.4, 0.22, 0.1], "one": [0, 1.0, 0.8, 0.5, 0.28, 0.12], "t20": [0, 1.0, 0.8, 0.5, 0.28, 0.12]}
LEFT_WITH = [None, 1, 1, 0.97, 0.92, 0.8, 0.65, 0.5, 0.38, 0.28, 0.2]
FULL_OVERS = {"T20": 120, "T20I": 120, "The Hundred": 100, "ODI": 300, "List A": 300}
HAUL = {"t20": 4, "one": 5, "multi": 5}


def to_win(m) -> int:
    last = m.inns[-1].team
    return sum(x.runs if x.team != last else -x.runs for x in m.inns[:-1]) + 1


def chased(m) -> bool:
    return not m.rain and (len(m.inns) == 2 if m.kind != "multi" else len(m.inns) == 4 and not m.innings_win)


def finish_of(m, overs) -> float:
    """How tight the end was (0 to 1.15), as the rating's note tells it."""
    k = m.kind
    if m.super:
        return 1.15
    if m.how == "tie":
        return 1.05
    if m.innings_win:
        return 0.0
    if m.how == "win" and m.by == "runs":
        return 1 / (1 + ((max(m.margin, 1) - 1) / HALF_RUNS[k]) ** 2)
    if m.how == "win" and m.by == "wickets":
        n = m.margin
        tight = BY_WICKETS[k][n] if n < len(BY_WICKETS[k]) else 0.0
        late = 0.0
        if chased(m):
            if k != "multi" and m.format in FULL_OVERS:
                left = max(FULL_OVERS[m.format] - m.inns[-1].balls, 0)
                late = LEFT_WITH[n] / (1 + (left / (7 if k == "t20" else 15)) ** 1.7)
            elif k == "multi" and overs is not None:
                late = 0.8 / (1 + (max(overs, 0) / 6) ** 2)
            fell = {w: s for w, s in enumerate((f if isinstance(f, int) else f[1] for f in m.inns[-1].falls), start=1)}
            if tight and 10 - n in fell:
                full = {"t20": 12, "one": 20, "multi": 30}[k]
                tight *= 0.5 + 0.5 * min(1.0, max(to_win(m) - fell[10 - n], 0) / full)
        return 1 - (1 - tight) * (1 - late)
    if m.how == "draw" and len(m.inns) >= 3:
        x = m.inns[-1]
        four, short, f = len(m.inns) == 4, to_win(m) - x.runs, {9: 1.0, 8: 0.8, 7: 0.55, 6: 0.35, 5: 0.2}.get(x.wkts, 0.0)
        if not four and 1 - short >= 80:
            return 0.0
        if four and x.wkts >= 4 and x.balls / 6 >= 90:
            f = 1 - (1 - f) * (1 - min(0.45, (x.balls / 6 - 60) / 160))
        if four and 0 < short <= 60:
            f = max(f, 1 / (1 + ((short - 1) / 25) ** 2))
        return f
    return 0.0


def races_in(t, section: str) -> set:
    """The league games near the end between two sides both within one win of the last place that goes through (or of the top, with no knockouts)."""
    from ccstats.shapes import shape, split, way
    from ccstats.tables import BILATERAL
    x = t.career.matches
    comp = dict(zip(x.match_id, x.competition))
    by, out = defaultdict(list), set()
    for m in t.pick(section=section):
        if not m.knockout and comp[m.id] not in BILATERAL:
            by[m.event, m.season].append(m)
    for (event, year), _ in by.items():
        ms = sorted((m for m in t.matches if m.event == event and m.season == year and not m.knockout), key=lambda m: (m.date, m.id))
        pts, d = points_by(league_note(t, ms)), shape(t.career, event, year)
        win = max(pts(m, m.winner) for m in ms if m.how == "win" and not m.innings_win and m.margin != 10) if pts and any(m.how == "win" and not m.innings_win and m.margin != 10 for m in ms) else 1.0
        cup = any(m.knockout for m in t.matches if m.event == event) or bool(d.knockouts)         # (a World Cup still in its groups ends in knockouts too, though no card shows one yet)
        tables, all_ = split(t.career, x[x.match_id.isin([m.id for m in ms])]), ms           # (who is in which group: the site's own reading of the cards)
        for two in (False, True):
            here = [g for g in tables if bool(g.stage) == two]
            if not here:
                continue
            group = {s: set(g.members) for g in here for s in g.members}
            brought = {i for g in here for i in g.brought}
            ms = [m for m in all_ if m.stage.lower().startswith("super") == two or m.id in brought]
            size = {s: len(g.members) - 1 for g in here if g.label == "Plate Group" for s in g.members}
            each, n = (way(here[0].stage)[2:] if two else (d.games, d.places))
            out |= _late_games(ms, section, group, brought, size, each, n, cup, pts, win)
    return out


def _late_games(ms, section, group, brought, size, each, places, cup, pts, win) -> set:
    """The race games among one stage's (`ms`, first to last): group: {side: its table's sides}; brought: the games only brought along; size: a plate group's games each."""
    out, games = set(), Counter(s for m in ms for s in m.teams)
    whole = {s: max(size.get(s, int(each)), games[s]) for s in group}
    late = min(3, max(1, math.ceil(max(whole.values(), default=0) / 4)))
    for m in ms:
        a, b = m.home, m.away
        if m.id in brought or m.section != section or a not in group or b not in group or group[a] != group[b]:
            continue
        so = [q for q in ms if q.date < m.date]
        if max(whole[s] - sum(s in q.teams for q in so) for s in (a, b)) > late:
            continue
        has = {s: sum((pts(q, s) if pts else float(q.winner == s and q.how == "win")) for q in so if s in q.teams) for s in group[a]}
        order = sorted(has.values(), reverse=True)
        n = min(int(places), len(order)) if cup else 0
        if cup and n >= len(order):
            continue
        line = (order[n - 1] + order[n]) / 2 if cup else order[0]
        if all(abs(has[s] - line) <= win for s in (a, b)):
            out.add(m.id)
    return out


def riding(t, m, races: set, series: dict) -> float:
    if m.knockout:
        return 1.0 if m.stage == "Final" else 0.7 if m.stage in ("Semi-final", "Qualifier 1", "Qualifier 2", "Eliminator") else 0.5
    s = 0.0
    no, of, g = series.get(m.id, (None, None, ()))
    if of and of > 1:
        to = lambda q: q.winner if q.how == "win" else q.tiebreak if q.how == "tie" else ""        # noqa: E731
        c = Counter(to(q) for q in g if series[q.id][0] < no)
        a, b = c[m.home], c[m.away]
        if no == of and a == b:
            s = 1.0
        elif (to(m) == m.home and a + 1 == b) or (to(m) == m.away and b + 1 == a):
            s = 0.5
    return max(s, 0.7 if m.id in races else 0.0)


def excitement(t, section: str) -> dict:
    """{match: (rating, the six parts)} of a competition. The win chances themselves (winmodel) and how well its ratings predict (chance_scale) are the site's; everything made of them is worked out here."""
    if not hasattr(t, "_excite"):
        t._excite = {}
    if section in t._excite:
        return t._excite[section]
    from ccstats import timeleft
    from ccstats import winmodel
    from ccstats.excitement import weighing
    ms = [m for m in t.pick(section=section) if m.inns]
    kind = Counter(m.kind for m in t.pick(section=section)).most_common(1)[0][0]
    line, won = defaultdict(list), {}
    for r in winmodel.model(t.career)["points"].itertuples():
        if not r.rain:
            line[r.match_id].append((r.win if r.first else r.lose) + r.draw / 2)
            won.setdefault(r.match_id, r.result)                      # (of the side batting first)
    x = t.career.matches
    sid = {i: (s, n, o) for i, s, n, o in zip(x.match_id, x.series_id, x.series_match_no, x.series_length) if s}
    groups = defaultdict(list)
    for m in t.pick(section=section):
        if m.id in sid:
            groups[sid[m.id][0]].append(m)
    series = {m.id: (sid[m.id][1], sid[m.id][2] if sid[m.id][2] == sid[m.id][2] else None, g) for g in groups.values() for m in g}
    races, scale, over = races_in(t, section), weighing(t.career, section), timeleft.length(t.career, section)["overs"] if kind == "multi" else None
    before, now = {}, defaultdict(lambda: 1500.0)
    for m, a, p, b, q in rated(t, section):
        before[m.id] = {a: now[a], b: now[b]}
        now[a], now[b] = p, q
    out = {}
    for m in ms:
        f = finish_of(m, None if over is None else over - sum(i.balls for i in m.inns) / 6)
        v = line.get(m.id)
        turn = back = 0.0
        if v:
            res = won[m.id]
            y = [*v, {"W": 100.0, "L": 0.0}.get(res, 50.0)]
            side = [1 if q > 55 else -1 for q in y if q > 55 or q < 45]
            flips = sum(a != b for a, b in zip(side, side[1:]))
            turn = min(1.0, 0.7 * sum(abs(a - b) for a, b in zip(y, y[1:])) / 330 + 0.3 * min(1, flips / 5))
            if res in ("W", "L"):
                low = min(v if res == "W" else [100 - q for q in v])
                xs, ys = [3, 10, 20, 30, 40], [1.0, 0.78, 0.42, 0.15, 0.0]
                k = next((j for j, a in enumerate(xs) if low <= a), None)
                back = 0.0 if k is None else ys[0] if k == 0 else ys[k - 1] + (ys[k] - ys[k - 1]) * (low - xs[k - 1]) / (xs[k] - xs[k - 1])
        if v and m.kind == "multi" and len(m.inns) == 4 and m.how == "win" and m.inns[1].team == m.inns[2].team == m.winner and won[m.id] in ("W", "L"):
            back = 1.0                                               # (won after following on)
        big = [any((b.runs or 0) >= 100 for i in m.inns for b in i.bat if b.batted), any(w.wkts >= HAUL[kind] for i in m.inns for w in i.bowl),
               kind != "multi" and len(m.inns) == 2 and min(i.runs for i in m.inns) >= {"t20": 180, "one": 320}[kind] if kind != "multi" else False,
               m.how == "win" and chased(m) and m.inns[-1].team == m.winner and to_win(m) - 1 >= {"t20": 200, "one": 320, "multi": 300}[kind]]
        show = min(1.0, sum(big) / 2)
        shock = 0.0
        if m.how == "win" and m.id in before:
            p = 1 / (1 + 10 ** (scale * (before[m.id][m.other(m.winner)] - before[m.id][m.winner]) / 400))
            shock = 0.0 if round(p * 100) >= 35 else min(1.0, (0.35 - p) / 0.20)
        keep = [1 - 0.74 * f, 1 - 0.5 * turn, 1 - 0.62 * back]
        drama = 9.2 * (1 - keep[0] * keep[1] * keep[2])
        logs = [-math.log(max(q, 1e-9)) for q in keep]
        parts = [drama * q / sum(logs) if sum(logs) else 0.0 for q in logs] + [riding(t, m, races, series), 0.5 * show, 0.5 * shock]
        total = 1 + sum(parts)
        if total > 9:
            top = min(10.0, 9 + (total - 9) * 0.6)
            parts = [q * (top - 1) / (total - 1) for q in parts]
            total = top
        out[m.id] = (total, parts)
    t._excite[section] = out
    return out


@check("How exciting it was", "pages matches", "/api/match")
def exciting(look, got):
    if look.path == "/api/matches/best":
        rows = got.get("rows") or []
    else:
        e = got.get("excitement") or {}
        rows = [dict(e, id=got.get("id") or look.path.rsplit("/", 1)[-1])] if e.get("rating") is not None else []
    for r in rows:
        m = look.t.by_id.get(r["id"])
        if m is None:
            continue
        ex = excitement(look.t, m.section)
        total, parts = ex[m.id]
        look.eq(f"{m.id} rating", r["rating"], total, by=0.0501)
        for k, v in zip(("finish", "twists", "comeback", "stakes", "show", "shock"), parts):
            if k in r:
                look.eq(f"{m.id} {k}", r[k], v, by=0.0101)
        if "rank" in r:
            tens = Counter(math.floor(v * 10 + 0.5 + 1e-9) for v, _ in ex.values())
            mine = math.floor(total * 10 + 0.5 + 1e-9)
            look.eq(f"{m.id} place", (r["rank"], r["of"]), (1 + sum(n for v, n in tens.items() if v > mine), len(ex)))


# ------------------------------------------------------------------ the captain's handbook, its other rules
def quant(v: list, q: float) -> float:
    v = sorted(v)
    k = (len(v) - 1) * q
    a = math.floor(k)
    return v[a] + (v[min(a + 1, len(v) - 1)] - v[a]) * (k - a)


def shares(look, key, say: str, want: list) -> None:
    """The percentages a sentence says, in its order (a half may be rounded either way)."""
    import re
    said = [int(x) for x in re.findall(r"(\d+)%", say)]
    look.eq(f"{key}: how many shares", len(said), len(want))
    for k, (a, b) in enumerate(zip(said, want)):
        look.eq(f"{key}: share {k + 1}", a, b, by=0.5 + 1e-6)


@check("Insights: the captain's handbook, the rest", "pages", "/api/insights")
def handbook(look, got):
    if look.path != "/api/insights" or got.get("tab") != "The captain's handbook" or not got.get("handbook"):
        return
    import re
    from charts_insights import first
    t, sec = look.t.of or look.t, got["ticked"][0]
    ms = sorted(t.pick(section=sec), key=lambda m: (m.date, m.id))
    r = {x["key"]: x for x in got["handbook"]["rules"]}
    nums = lambda s: [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", s)]        # noqa: E731
    look.eq("proved and waiting", (got["handbook"]["proved"], got["handbook"]["waiting"]), (sum(not x["need"] for x in r.values()), sum(bool(x["need"]) for x in r.values())))
    # the total that is enough
    x = r.get("total")
    if x:
        f = [(a, b) for a, b, _ in first(t, [sec]) if b != "tied"]
        look.eq("total: out of", x["n"], len(f))
        for low, w, n in re.findall(r"[Ff]rom (\d+)[^(]*\(([\d,]+) of ([\d,]+)\)", x["say"]):
            g = [b for a, b in f if a >= int(low)]
            look.eq(f"total from {low}", (nums(w)[0], nums(n)[0]), (g.count("won"), len(g)))
    # what a first-innings lead is worth
    x = r.get("lead")
    if x and not x["need"]:
        def leads(games):
            out = []
            for m in games:
                if m.how in ("win", "draw", "tie") and len(m.inns) > 1 and m.inns[0].team != m.inns[1].team and m.inns[0].runs != m.inns[1].runs:
                    a, b = m.inns[0], m.inns[1]
                    up = a.team if a.runs > b.runs else b.team
                    out.append((abs(a.runs - b.runs), m.side(up)))
            return out
        d = leads(ms)
        if len(d) != x["n"]:
            d = leads([m for m in t.matches if m.kind == "multi"])            # (too few here: every multi-day match)
        look.eq("lead: out of", x["n"], len(d))
        for band, n, w, dr, lo, *tie in x["rows"]:
            a = nums(band)
            g = [o for q, o in d if a[0] <= q <= (a[1] if len(a) > 1 else 10 ** 6)]
            look.eq(f"lead {band}", n, len(g))
            for k, v in (("W", w), ("D", dr), ("L", lo), *[("T", z) for z in tie]):
                look.text(f"lead {band} {k}", v, per(g.count(k), len(g), 100), 0, "%")
    # how long a side takes to bowl out
    x = r.get("bowl out")
    if x and not x["need"]:
        def last(games):
            return [m.inns[3].balls / 6 for m in games if m.kind == "multi" and len(m.inns) == 4 and not m.rain and m.inns[3].all_out and m.inns[3].balls and m.how in ("win", "draw")]        # (a last innings is won, lost or drawn: a tie is none of them)
        q = last(ms)
        if len(q) != x["n"]:
            q = last(t.matches)
        if look.eq("bowled out: out of", x["n"], len(q)):
            for a, p in zip(nums(x["say"].split("innings were gone")[1])[:3], (0.5, 0.75, 0.9)):
                look.eq(f"bowled out: {p}", a, quant(q, p), by=0.5 + 1e-6)
    # how often the better side wins
    x = r.get("favourites")
    if x:
        now, g = defaultdict(lambda: 1500.0), []
        for m, a, p, b, q in rated(t, sec):
            if m.how == "win" and abs(now[a] - now[b]) > 1e-9:
                g.append((now[a] - now[b], m.winner == a))
            now[a], now[b] = p, q
        look.eq("favourites: out of", x["n"], len(g))
        if not x["need"] and g:
            big = [(d, w) for d, w in g if abs(d) >= 100]
            shares(look, "favourites", x["say"], [100 * sum((d > 0) == w for d, w in v) / len(v) for v in (g, *([big] if len(big) >= 10 else []))])
    # the first match of a series
    x = r.get("series")
    if x:
        t2 = t.career.matches
        if not hasattr(t, "_sid_len"):
            t._sid_len = {i: (s, o if o == o else 0) for i, s, o in zip(t2.match_id, t2.series_id, t2.series_length) if s}
        by = defaultdict(list)
        for m in ms:
            if m.id in t._sid_len:
                by[t._sid_len[m.id][0]].append(m)
        end = []
        for s, g in by.items():
            of = int(max(t._sid_len[m.id][1] or 0 for m in g)) or len(g)
            if of < 3 or len(g) < of:
                continue
            to = [m.winner if m.how == "win" else m.tiebreak if m.how == "tie" else "" for m in g]
            if to[0]:
                a, b = to.count(to[0]), sum(w not in ("", to[0]) for w in to)
                end.append("W" if a > b else "L" if b > a else "D")
        look.eq("series: out of", x["n"], len(end))
        if not x["need"]:
            shares(look, "series", x["say"], [100 * end.count("W") / len(end), 100 * end.count("L") / len(end)])
    # how new batters start
    x = r.get("newcomers")
    if x:
        began, start = {}, min(m.date for m in ms)
        ins, usual = [], defaultdict(lambda: [0, 0])
        for m in ms:
            for i in m.inns:
                for b in i.bat:
                    began.setdefault(b.player, m.date)
        for m in ms:
            for i in m.inns:
                for b in i.bat:
                    if b.batted:
                        ins.append((m, i, b))
                        usual[b.pos][0] += b.runs
                        usual[b.pos][1] += bool(b.out)
        new = {p for p, d in began.items() if (d - start).days > 600}
        k, q = Counter(), []
        for m, i, b in sorted(ins, key=lambda z: (z[0].date, z[0].id, z[1].no)):
            if b.player in new and b.pos <= 7:
                k[b.player] += 1
                if k[b.player] <= 10:
                    q.append((b.runs, bool(b.out), usual[b.pos][0] / max(usual[b.pos][1], 1)))
        if not x["need"]:
            look.eq("newcomers: out of", x["n"], len(q))
            share = 100 * sum(a for a, _, _ in q) / sum(u for _, o, u in q if o)
            if "%" in x["say"]:
                shares(look, "newcomers", x["say"], [abs(100 - share)])

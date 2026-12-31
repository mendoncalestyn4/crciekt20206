"""The figures unread.py still listed on 30 December, counted again (see charts.py): the words and the best sides beside a team's charts, how far apart two sides stood before a match, why each of the
best eleven is in it, who has done each job lately, the stars and the paces of My team, the best and the worst of a match, what an opponent's players have done, the meetings in one line, the leaning
on one batter, the best of the Stat by stat list."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import DEC, MORE, against, check, everywhere, ordinal, overview, per, sides_in
from charts_close import rated
from charts_left import num, played
from charts_rest3 import by_day
from charts_teamtabs import tab
from truth import played_by

JOBS = {"Openers": ("bat", (1, 2), 2), "No. 3": ("bat", (3,), 1), "Nos. 4–5": ("bat", (4, 5), 2), "Nos. 6–7": ("bat", (6, 7), 2), "New ball": ("bowl", (1, 2), 2), "First change": ("bowl", (3, 4), 2)}


def avg(rows) -> float | None:
    return per(sum(b.runs for b, _ in rows), sum(b.out for b, _ in rows))


def econ(rows) -> float | None:
    return per(sum(w.runs for w, _ in rows), sum(w.balls for w, _ in rows), 6)


def runs_text(b) -> str:
    return f"{b.runs}{'' if b.out else '*'}"


# --------------------------------------------------------------------------- the team pages
@check("Overview: the best side of each measure, the gaps before the matches, the words", "pages teams", "/api/team")
def beside(look, got):
    o = overview(look, got)
    if not o:
        return
    b, team, secs = o
    v = b.get("vs_average")
    if v and v.get("rows") and len(secs) == 1:
        for r in v["rows"]:
            k = r["id"]
            x = against(look.t, secs, k, "measures")
            order = sorted(x.items(), key=lambda q: -round(q[1][2], 9))
            if order:
                look.text(f"{k}: the best side's figure", r["best"]["text"], order[0][1][0], *DEC[k])
                look.eq(f"{k}: the best side", r["best"]["team"] in {q for q, y in order if round(y[2], 9) == round(order[0][1][2], 9)} | {team}, True)
                look.eq(f"{k}: mine again", r["mine_step"], r["mine"])
        for x in v.get("tickets") or []:
            row = next((r for r in v["rows"] if r["label"] == x["label"]), None)
            if row and x["section"] == secs[0]:
                look.eq(f"{x['label']}: the ticket", x["text"], row["mine"])
        for f in v.get("formats") or []:
            for k, c in f["cells"].items():
                p = round(c["pct"])
                look.eq(f"{f['section']} {k} said", c["says"].replace("level", "0% better").split("%")[0].split("×")[0].split(" ")[0].isdigit() or "×" in c["says"] or "times" in c["says"] or "level" in c["says"], True)
                if re.match(r"\d+% (better|worse)$", c["says"]):
                    # (the answer's own figure is rounded already: 12.5 may be 12.46, said as 12)
                    n, side = c["says"].split("% ")
                    look.eq(f"{f['section']} {k} said how much", (abs(int(n) - abs(c["pct"])) <= 0.5 + 0.051, side), (True, "better" if c["pct"] > 0 else "worse"))
    h = b.get("how_they_play")
    if h and h.get("ways") and len(secs) == 1:
        t = everywhere(look.t, got["page"]) if h["every"] else look.t
        for r in h["ways"] + (h.get("card") or []):
            me = against(t, secs, r["id"], "style").get(team)
            if me:
                look.eq(f"{r['id']}: the figure itself", r["value"], me[0], by=0.006)
                look.eq(f"{r['id']}: the usual itself", r["average"], me[1], by=0.006)
                look.text(f"{r['id']}: on the card", r["mine"], me[0], *DEC[r["id"]])
                look.text(f"{r['id']}: the usual on the card", r["usual"], me[1], *DEC[r["id"]])
    s = b.get("strength")
    if s and s.get("groups"):
        before = {}
        for sec in secs:
            r = defaultdict(lambda: 1500.0)
            for m, a, ra, c, rc in rated((look.t.of or look.t), sec):
                before[m.id] = {a: r[a], c: r[c]}
                r[a], r[c] = ra, rc
        for g in s["groups"]:
            look.eq(f"{g['key']}: the wins to expect", g["expect"], sum(x["win"] for x in g["matches"]) / 100, by=0.012) if g["matches"] else None
            for x in g["matches"]:
                if x["id"] in before:
                    a = before[x["id"]]
                    look.eq(f"{x['id']}: how far apart", x["gap"], a[x["opp"]] - a[team], by=1.01)          # (each rounded on its own, as they're shown)
                    look.eq(f"{x['id']}: in the right group", g["key"], "up" if x["gap"] > 0 else "down" if x["gap"] < 0 else "level")
        n = re.search(r"All together (?:(\d+) wins?|no win) where ([\d.]+) w\w+ to be expected: (?:([\d.]+) (more|fewer)|just)", s["tell"])
        won, due = sum(g["won"] for g in s["groups"]), sum(g["expect"] for g in s["groups"])
        level = re.search(r"That counts ([\d,]+) match\w* against sides level with them \((?:(\d+)|none|all|it) ?won\)", s["tell"])          # (those have no group of their own)
        if not level:
            look.eq("the sentence: won", int(n[1] or 0) if n else None, won)
            look.eq("the sentence: expected", float(n[2]) if n else None, due, by=0.07)
        if n and n[3] and not level:
            look.eq("the sentence: how many off", float(n[3]), abs(won - due), by=0.07)
            look.eq("the sentence: which way", n[4], "more" if won > due else "fewer")


@check("Squad: why each of the best eleven is in it", "pages teams", "/api/team")
def eleven(look, got):
    x = tab(look, got, "Squad")
    if not x:
        return
    b, team, ms, mine = x
    d = b.get("best_xi")
    if not d or not d.get("rows"):
        return
    bat, bowl = played(mine, team)
    for r in d["rows"]:
        who, why = r[2], r[3]
        g = re.match(r"([\d,]+) runs(?: at ([\d.]+)|, never out| never out)?, SR (\d+) in (\d+) inns", why)
        if g:
            i = bat[who]
            look.eq(f"{who}: runs and innings", (num(g[1]), int(g[4])), (sum(b.runs for b, _ in i), len(i)))
            look.text(f"{who}: average", g[2] or "–", avg(i), 1)
            look.text(f"{who}: strike rate", g[3], per(sum(b.runs for b, _ in i), sum(b.balls for b, _ in i), 100), 0)
        g = re.search(r"(\d+) wkts?, econ ([\d.]+)(?:, avg ([\d.]+))?", why)
        if g:
            w = bowl[who]
            k = sum(z.wkts for z, _ in w)
            look.eq(f"{who}: wickets", int(g[1]), k)
            look.text(f"{who}: economy", g[2], econ(w), 2)
            look.text(f"{who}: bowling average", g[3] or "–", per(sum(z.runs for z, _ in w), k), 1)
        g = re.match(r"([\d,]+) runs \(([\d.]+) an inns\)", why)
        if g:
            i = bat[who]
            look.eq(f"{who}: runs", num(g[1]), sum(b.runs for b, _ in i))
            look.text(f"{who}: an innings", g[2], per(sum(b.runs for b, _ in i), len(i)), 1)


# --------------------------------------------------------------------------- My team
@check("My team: who does each job, the stars, the paces", "pages", "/api/myteam")
def since_the_cup(look, got):
    b, team = got.get("block") or {}, got.get("team")
    if len(got.get("ticked") or []) != 1 or not b.get("season"):
        return
    sec = got["ticked"][0]
    s = b.get("since_cup")
    every = by_day([m for m in look.t.pick(section=sec) if team in m.teams])
    if s and s.get("jobs"):
        ms = every[-s["played"]:] if s["label"] else every
        look.eq("matches since", s["played"], len(ms))
        look.eq("every opponent", sorted((r["opponent"], r["played"], r["won"], r["lost"], r["drawn"], r["tied"], r["no_result"]) for r in s["rows"]),
                sorted((o, len(g), *(sum(m.side(team) == k for m in g) for k in "WLDTN")) for o in {m.other(team) for m in ms} for g in [[m for m in ms if m.other(team) == o]]))
        did = {}
        for m in ms:                              # (each side's first innings with the bat, and with the ball)
            for kind, x in (("bat", next((i for i in m.card if i.team == team and not m.no_ball()), None)), ("bowl", next((i for i in m.inns if i.team != team), None))):
                rows = [] if x is None else [(b_.player, b_.pos) for b_ in x.bat] if kind == "bat" else [(w.player, k) for k, w in enumerate(x.bowl, start=1)]
                did[m.id, kind] = rows
        last = ms[-s["counted"]:]
        for j in s["jobs"]:
            kind, places, n = JOBS[j["job"]]
            used = Counter(p for m in last for p in {p for p, k in did[m.id, kind] if k in places})
            of = sum(any(k in places for _, k in did[m.id, kind]) for m in last)
            look.eq(f"{j['job']}: matches", (j["of"], j["places"]), (of, n))
            look.eq(f"{j['job']}: tried", j["tried"], len({p for m in ms for p, k in did[m.id, kind] if k in places}))
            look.eq(f"{j['job']}: how often", [p["games"] for p in j["players"]], sorted(used.values(), reverse=True)[:n])
            look.eq(f"{j['job']}: those players", all(used[p["player"]] == p["games"] for p in j["players"]), True)
            share = min(sorted(used.values(), reverse=True)[:n], default=0) / of * 100 if of and len(used) >= n else 0
            look.eq(f"{j['job']}: how settled", j["share"], share, by=0.06)
    here = [m for m in every if m.season == b["season"]]
    bat, bowl = played(here, team)
    for x in (b.get("stars") or {}).get("bat") or []:
        i = bat[x["player"]]
        look.eq(f"{x['player']}: runs", x["runs"], sum(z.runs for z, _ in i))
        look.eq(f"{x['player']}: average", x["average"], avg(i), by=0.051)
    for x in (b.get("stars") or {}).get("bowl") or []:
        w = bowl[x["player"]]
        look.eq(f"{x['player']}: wickets", x["wickets"], sum(z.wkts for z, _ in w))
        look.eq(f"{x['player']}: economy", x["economy"], econ(w), by=0.0051)
    for x in (b.get("projections") or {}).get("rows") or []:
        if x.get("section"):
            continue
        i, w = bat[x["player"]], bowl[x["player"]]
        have = sum(z.runs for z, _ in i) if x["what"] == "runs" else sum(z.wkts for z, _ in w)
        look.eq(f"{x['player']}: {x['what']} so far", x["so_far"], have)
        look.eq(f"{x['player']}: heading for no less", x["projected"] >= x["so_far"], True)


# --------------------------------------------------------------------------- a match
@check("A match: the best and the worst of each side, the line's own scores", "matches", "/api/match")
def sides(look, got):
    head = got.get("match") or {}
    m = next((m for m in look.t.matches if m.id == (got.get("id") or head.get("id"))), None)
    if m is None:
        return
    bat, bowl = defaultdict(list), defaultdict(list)
    for x in m.listed:
        for b in x.bat:
            if b.batted:
                bat[b.player, x.team] += [f"{runs_text(b)} ({b.balls})"] if b.balls or b.runs else []
        for w in x.bowl:
            if w.balls:
                bowl[w.player, w.team].append(w)
    for s in got.get("sides") or []:
        for x in s["best"] + s["worst"]:
            who = x["player"], s["team"]
            spells = [f"{w.wkts}/{w.runs} ({w.balls // 6}{f'.{w.balls % 6}' if w.balls % 6 else ''} ov)" for w in bowl[who]]
            look.eq(f"{x['player']}'s match", x["figures"], " · ".join(y for y in (" & ".join(bat[who]), " & ".join(spells)) if y) or "did not bat or bowl")
    for x in got.get("best_bowling") or []:
        w = bowl[x["player"], x["team"]]
        look.eq(f"{x['player']} bowled", any(x["figures"] == f"{z.wkts}/{z.runs}" and x["overs"].split(" ")[0] in (str(z.balls // 6), f"{z.balls // 6}.{z.balls % 6}", str(z.balls)) for z in w), True)
    falls = [f"{s}/{k}" for x in m.inns for k, s in x.falls]
    line = [p["at"] for p in (got.get("win") or {}).get("points") or []]
    look.eq("the win line stands where wickets fell", [a for a in line if re.match(r"\d+/\d+$", a) and a not in falls + [f"{x.runs}/{x.wkts}" for x in m.inns]], [])


# --------------------------------------------------------------------------- the opponent
@check("Preview: their batters and bowlers, one by one", "pages", "/api/preview")
def their_men(look, got):
    b, opp, sec = got.get("body") or {}, got.get("opp"), got.get("section")
    fmt = got.get("format")
    ids = [m for m in look.t.matches if opp in m.teams and (m.section == sec or sec == "Internationals" and m.section == fmt)]
    if not ids or got.get("tab") != "About them":
        return
    bat, bowl = played(ids, opp)
    for r in (b.get("styles") or {}).get("rows") or []:
        i = bat[r[0]]
        look.eq(f"{r[0]}: runs", num(r[1]), sum(z.runs for z, _ in i))
        look.text(f"{r[0]}: average", r[2], avg(i), 1)
        look.text(f"{r[0]}: strike rate", r[3], per(sum(z.runs for z, _ in i), sum(z.balls for z, _ in i), 100), 1)
    for r in (b.get("attack") or {}).get("rows") or []:
        w = bowl[r[0]]
        look.eq(f"{r[0]}: spells and wickets", (num(r[1]), num(r[2])), (len(w), sum(z.wkts for z, _ in w)))
        look.text(f"{r[0]}: economy", r[3], econ(w), 2)
    d = b.get("danger") or {}
    here = [m for m in ids if m.season == d.get("season")]
    bat, bowl = played([m for m in ids if here and m.date <= max(x.date for x in here)], opp)          # (their points are the season's, their last five innings whenever they were)
    for x in d.get("men") or []:
        i, w = bat[x["player"]], bowl[x["player"]]
        look.eq(f"{x['player']}: matches", x["matches"], len({m.id for z in (i, w) for _, m in z if m in here} | {m.id for m in here for y in m.listed for q in y.bat if y.team == opp and q.player == x["player"]}))
        look.eq(f"{x['player']}: the last innings", [z["text"] for z in x["innings"]], [f"{runs_text(z)} ({z.balls})" for z, _ in i[-len(x["innings"]):]] if x["innings"] else [])
        look.eq(f"{x['player']}: the last spells", [z["text"] for z in x["spells"]], [f"{z.wkts}/{z.runs}" for z, _ in w[-len(x["spells"]):]] if x["spells"] else [])
        look.eq(f"{x['player']}: the points add up", round(x["points"]), round(x["batting"] + x["bowling"]), by=1.01)


# --------------------------------------------------------------------------- the stories, Stat by stat
@check("Stories: the one each side leans on", "pages", "/api/stories")
def leans(look, got):
    c = (got.get("carried") or {}).get("leans") or {}
    if not c.get("cards") or got.get("tab") != "Under pressure" or len(got.get("ticked") or []) != 1:
        return
    ms = look.games(got)
    if "over the last two seasons" in c.get("right", ""):            # (and the one under way: while it has had fewer matches than the one before)
        n = Counter(m.season for m in ms)
        s = sorted(n)
        ms = [m for m in ms if m.season in s[-3 if len(s) > 1 and n[s[-1]] < n[s[-2]] and (ms[0].event == ms[0].section and not any(m.stage == "Final" for m in ms if m.season == s[-1]) or ms[0].section in ("Tests", "ODIs", "T20Is")) else -2:]]
    for x in c["cards"]:
        mine = [i for m in ms for i in m.inns if i.team == x["team"] and i.runs]          # (an innings of 0/0 when the match ended has no runs to have a share of)
        his = [(b, i) for i in mine for b in i.bat if b.player == x["player"] and b.batted]
        look.eq(f"{x['team']}: innings of {x['player']}", x["innings"], len(his)) if "innings" in x else None
        look.eq(f"{x['team']}: the share", x["share"], per(sum(b.runs for b, _ in his), sum(i.runs for _, i in his), 100), by=0.051)


@check("Stat by stat: the list, its places and the words", "pages", "/api/statbystat")
def list_(look, got):
    r = (got.get("bars") or {}).get("rows") or []
    if not r:
        return
    first = r[0]["value"]
    for x in r:
        if x.get("behind") is not None:
            b = x["behind"] or "0"
            gap, by = (num(b[:-1]) * 100, 10.1) if b.endswith("×") else (num(b.rstrip("%")), 10.1 if b == "0" and "×" in x["text"] else 6.05 if b.endswith("%") and "×" in r[0]["text"] + x["text"] else 1.01 if num(b.rstrip("%")) == int(num(b.rstrip("%"))) else 0.11)
            look.eq(f"{x['player']}: how far behind", gap, abs(num(first) - num(x["value"])), by=by)          # (each rounded on its own first)
            look.eq(f"{x['player']}: level or not", x["behind"] == "", x["text"] == r[0]["text"])
            look.eq(f"{x['player']}: the gap in the leader's own words", b == "0" or b.endswith("×") == r[0]["text"].endswith("×"), True)
    shown = got["bars"].get("shows") or ""
    if g := re.match(r"Top: (.+?) with (.+?)\. ([\d,]+) players qualify", shown):
        look.eq("the words: who is top", g[1] in {x["player"] for x in r if x["value"] == first} or "," in g[1] or " and " in g[1], True)
        look.eq("the words: with how much", g[2].replace("*", "").split(" ")[0].rstrip(",") in {x["text"].split(" ")[0].replace("*", "") for x in r if x["value"] == first}, True)


# --------------------------------------------------------------------------- the second lot
def both(look, ms, team, who, r, runs=None, average=None, rate=None):
    """A batter's runs, average and strike rate for a side in these matches."""
    i = played(ms, team)[0][who]
    if runs is not None:
        look.eq(f"{who}: runs", num(r[runs]), sum(b.runs for b, _ in i))
    if average is not None:
        look.text(f"{who}: average", r[average], avg(i), 1)
    if rate is not None:
        look.text(f"{who}: strike rate", r[rate], per(sum(b.runs for b, _ in i), sum(b.balls for b, _ in i), 100), 1)


def since(matches, team) -> set:
    """Who has played for this side and, later, for another in a competition it plays in (never internationals)."""
    club = [m for m in matches if m.section not in ("Tests", "ODIs", "T20Is")]
    secs, last = {m.section for m in club if team in m.teams}, defaultdict(dict)
    for m in by_day([m for m in club if m.section in secs]):
        for side, names in played_by(m).items():
            for p in names:
                last[p][side] = m.date
    return {p for p, q in last.items() if team in q and max(q.values()) > q[team]}


@check("Match plan: their best and worst bowlers, the new faces, last time, the plans kept count of", "pages", "/api/preview")
def plan(look, got):
    b, opp, me, sec, fmt = got.get("body") or {}, got.get("opp"), got.get("mine"), got.get("section"), got.get("format")
    ids = [m for m in look.t.matches if opp in m.teams and (m.section == sec or sec == "Internationals" and m.section == fmt)]
    if not ids or got.get("tab") != "Match plan":
        return
    # (a player's whole record here, whichever side it was for: a batter's 13 innings of 24 were counted, the ones in this side's matches)
    bat, bowl = played([m for m in look.t.matches if m.section == sec or sec == "Internationals" and m.section == fmt])
    left = since(look.t.matches, opp)
    for t in ("best_bowl", "weak_bowl"):
        for r in ((b.get("best_worst") or {}).get(t) or {}).get("rows") or []:
            w = bowl[r[0]]
            look.eq(f"{r[0]}: still theirs", r[0] in left, False)
            k = sum(z.wkts for z, _ in w)
            look.eq(f"{r[0]}: spells and wickets", (r[1], r[2]), (len(w), k))
            look.text(f"{r[0]}: average", r[3], per(sum(z.runs for z, _ in w), k), 1)
            look.text(f"{r[0]}: economy", r[4], econ(w), 2)
            look.eq(f"{r[0]}: the last five", dict(zip(b["best_worst"][t]["cols"], r))["Last 5"], " ".join(f"{z.wkts}/{z.runs}" for z, _ in w[-5:]))
    for r in ((b.get("key_batters") or {}).get("weak") or {}).get("rows") or []:
        i = bat[r[0]]
        look.eq(f"{r[0]}: still theirs", r[0] in left, False)
        look.eq(f"{r[0]}: innings and runs", (r[2], num(r[3])), (len(i), sum(z.runs for z, _ in i)))
        look.text(f"{r[0]}: average", r[4], avg(i), 1)
    f = b.get("new_faces") or {}
    if f.get("last_id"):
        met = next((m for m in ids if m.id == f["last_id"]), None)
        after = [m for m in by_day(ids) if met and (m.date, m.id) > (met.date, met.id)]
        for x in f.get("new") or []:
            on = lambda m: any(z.player == x["player"] for y in m.listed for z in (y.bat if y.team == opp else y.bowl))      # noqa: E731, B023
            look.eq(f"{x['player']}: how many of them", x["games"] <= x["of"] <= max(f["games"], 1), True)
            look.eq(f"{x['player']}: in the side since", x["games"], sum(on(m) for m in (after[-f["games"]:] or by_day(ids)[-f["games"]:])))
    lt = b.get("last_time") or {}
    ms = [m for m in look.t.matches if m.id in set(lt.get("games") or [])]
    look.eq("last time: a game without a result is said", "without a result" in lt.get("how", ""), 0 < sum(m.how == "no result" for m in ms) < len(ms)) if lt else None
    ms = [m for m in ms if m.how != "no result"]                    # (nobody is marked in those)
    for side, rows in ((me, lt.get("yours")), (opp, lt.get("theirs"))):
        ob, ow = played(ms, side)
        for x in rows or []:
            i, w = ob[x["player"]], ow[x["player"]]
            for part in x["did"].split(" · "):
                if g := re.match(r"([\d,]+) runs?\b", part):
                    look.eq(f"{x['player']} last time: runs", num(g[1]), sum(z.runs for z, _ in i))
                elif g := re.match(r"(\d+)/(\d+)$", part):
                    look.eq(f"{x['player']} last time: figures", (int(g[1]), int(g[2])), (sum(z.wkts for z, _ in w), sum(z.runs for z, _ in w)))
    pr = b.get("plans_record") or {}
    for g in pr.get("games") or []:
        look.eq(f"plan v {g['opp']} {g['date']}", (g["hits"], g["judged"]), (len(g["worked"]), len(g["worked"]) + len(g["failed"])))
        m = next(m for m in look.t.matches if m.id == g["match_id"])
        look.eq(f"plan v {g['opp']} {g['date']}: the result", g["result"], {"W": "won", "L": "lost", "D": "drawn", "T": "tied"}.get(m.side(me), g["result"]))


@check("Team v team: the bars of the tape, each duel's own figures", "pages", "/api/teamvteam")
def tape(look, got):
    pg = got.get("page") or {}
    b = pg.get("body") or {}
    for r in (b.get("tape") or {}).get("rows") or []:
        x, y = num(r["at"].rstrip("%×")), num(r["bt"].rstrip("%×"))
        if x is None or y is None or r["a"] == r["b"] == 1 and x != y:          # (several formats: each side against its own usual, the bars level)
            continue
        top = max(abs(x), abs(y))
        if top and min(x, y) >= 0:
            look.eq(f"{r['label']}: the two bars", (round(r["a"], 1), round(r["b"], 1)), (round(x / top, 1), round(y / top, 1))) if abs(r["a"] - x / top) > 0.03 or abs(r["b"] - y / top) > 0.03 else look.eq(f"{r['label']}: the two bars", True, True)
    d = b.get("duels") or {}
    sides = [pg.get("team"), pg.get("opp")] if pg.get("opp") else [got.get("team"), got.get("opp")]
    secs = pg.get("ticked") or got.get("ticked") or []
    if len(secs) != 1 or not all(sides):
        return
    ms = [m for m in look.t.matches if m.section == secs[0]]
    each = [played([m for m in ms if s in m.teams], s) for s in sides]
    for kind, k in (("bat", 0), ("ball", 1)):
        for pair in d.get(kind) or []:
            for n, x in enumerate(pair):
                if not x:
                    continue
                rows = each[n][k][x["player"]]
                if kind == "bat":
                    look.eq(f"{x['player']}: runs", x["value"], sum(z.runs for z, _ in rows))
                    look.text(f"{x['player']}: average", x["avg"], avg(rows), 1)
                    look.text(f"{x['player']}: strike rate", x["rate"], per(sum(z.runs for z, _ in rows), sum(z.balls for z, _ in rows), 100), 0)
                else:
                    wk = sum(z.wkts for z, _ in rows)
                    look.eq(f"{x['player']}: wickets", x["value"], wk)
                    look.text(f"{x['player']}: average", x["avg"], per(sum(z.runs for z, _ in rows), wk), 1)
                    look.text(f"{x['player']}: economy", x["rate"], econ(rows), 2)
                    if g := re.match(r"a wicket every ([\d.]+) balls", x["sub"]):
                        look.text(f"{x['player']}: balls a wicket", g[1], per(sum(z.balls for z, _ in rows), wk), 0)
            if pair and all(pair):
                look.eq("one of the two wins the average", sum(bool(x["avg_won"]) for x in pair) <= 1, True)


@check("Stories: the big games and the partners, the last sums", "pages", "/api/stories")
def sums(look, got):
    for name, part in (("clutch", (got.get("clutch") or {}).get("bat")), ("clutch", (got.get("clutch") or {}).get("bowl")), ("pressure", got.get("pressure"))):
        cols = (part or {}).get("cols") or []
        last = next((c for c in ("Lift", "Effect") if c in cols), None)
        if not last:
            continue
        for r in part["rows"]:
            q = dict(zip(cols, r))
            then = num(q[cols[3]] if name == "clutch" else q["Partners' SR with them"])
            other = num(next(q[c] for c in cols if c.lower().endswith("otherwise")))
            if then is None or not other:
                continue
            more, said = (then / other - 1) * 100, q[last]
            ok = abs(num(said.rstrip("×")) - then / other) < 0.12 * then / other if said.endswith("×") else abs(num(said.rstrip("%")) - more) <= 1.6 + abs(more) * 0.012 + 100 * (0.0051 / other) * (1 + then / other) * (min(then, other) < 3)
            look.eq(f"{name} {r[0]}: {last.lower()} {said} of {then} and {other}", ok, True)


@check("How they win, several formats: batting first and second", "pages teams", "/api/team")
def ways(look, got):
    pg = got.get("page") or {}
    b = pg.get("body") or {}
    if pg.get("tab") != "How they win" or not (b.get("bat_first") or {}).get("rows"):
        return
    from charts import picked
    t, team = picked(look.t, pg), pg["team"]
    for r in b["bat_first"]["rows"]:
        ms = [m for m in t.pick(section=r["section"]) if team in m.teams and t.counts(m, team) and m.inns]
        every = [m for m in everywhere(look.t, pg).pick(section=r["section"]) if m.inns]
        for k, first in (("first", True), ("second", False)):
            g = [m for m in ms if (m.inns[0].team == team) == first and m.how in ("win", "draw")]
            w, d_ = sum(m.side(team) == "W" for m in g), sum(m.side(team) == "D" for m in g)
            look.eq(f"{r['section']} batting {k}", (r[k]["won"], r[k]["drawn"], r[k]["lost"], r[k]["decided"]), (w, d_, len(g) - w - d_, len(g)))
            if g:
                look.eq(f"{r['section']} batting {k} %", r[k]["pct"], w / len(g) * 100, by=0.006)
            a = [m for m in every if m.how in ("win", "draw")]
            if a:
                look.eq(f"{r['section']} batting {k}, every side", r[k]["every"], sum(m.how == "win" and (m.winner == m.inns[0].team) == first for m in a) / len(a) * 100, by=0.006)
        whole = [m for m in ms if not m.rain and m.how in ("win", "draw", "tie", "no result")]
        firsts = [m.inns[0].runs for m in whole if m.inns[0].team == team and m.how != "no result"]
        for f in r["facts"]:
            if f["label"] == "Average score batting first" and firsts:
                look.eq(f"{r['section']}: the average batting first", f["score"], sum(firsts) / len(firsts), by=0.51)
            elif f.get("opp") and not r["multi"]:
                m = next((m for m in whole if str(m.date)[:10] == f["date"] and f["opp"] in m.teams), None)
                look.eq(f"{r['section']}: {f['label']}", m is not None and f["score"] in [x.runs for x in m.inns], True)
                if m is not None:
                    want = {"Lowest total defended": (True, "W", min), "Highest total lost with": (True, "L", max), "Highest total chased down": (False, "W", max), "Lowest total not chased": (False, "L", min)}.get(f["label"])
                    if want:
                        mine_first, res, pick = want
                        all_ = [q.inns[0].runs for q in whole if (q.inns[0].team == team) == mine_first and q.side(team) == res]
                        look.eq(f"{r['section']}: {f['label']}, of them all", f["score"], pick(all_) if all_ else None)


assert MORE        # (kept with the measures: which way is better)

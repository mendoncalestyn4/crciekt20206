"""The third part of what no counter had looked at yet (tools/deepcheck/unread.py, 25 December), counted again (see charts.py): a side's then and now, its opponents, how hard it is to beat at home, the
wins it came back for, its eras, every chase by the size of the target, rescues, pairs and what they usually make, the firsts of a career, awards in the big games, rain games, the calendar's months, the
eleven of the year, and the players around a place in the order."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from ccstats.stats import two_of
from charts import check, mine_in, per, picked, stands_of
from charts_close import rated, table_at
from charts_leaders import mine as on_page
from charts_rest2 import by_day, day, num
from charts_teamtabs import told, won
from truth import award, played_by, together


def body_of(look, got, name: str):
    pg = got.get("page") or {}
    return (pg["body"], pg["team"], pg["ticked"], picked(look.t, pg)) if look.path == "/api/team" and pg.get("tab") == name and pg.get("body") else None


@check("Teams: then and now", "pages teams", "/api/team")
def then_now(look, got):
    o = body_of(look, got, "Then and now")
    if not o or not (o[0].get("then_now") or {}).get("blocks"):
        return
    team, t = o[1], look.t

    def year(sec, s) -> tuple[dict, dict]:
        ms = [m for m in t.pick(section=sec, team=team, season=s)]
        c = Counter(m.side(team) for m in ms)
        bats, balls, games = defaultdict(int), defaultdict(int), defaultdict(set)
        f, a, big, best = [0, 0], [0, 0], [0, 0, 0], []
        for m in ms:
            for p in played_by(m).get(team, ()):
                games[p].add(m.id)
            for i in m.inns:
                v = f if i.team == team else a
                v[0] += i.runs
                v[1] += i.wkts
                if i.team == team:
                    best.append(i.runs)
                    for b in i.bat:
                        if b.batted:
                            bats[b.player] += b.runs
                            big[0] += b.runs >= 100
                            big[1] += 50 <= b.runs < 100
                for w in i.bowl:
                    if w.team == team:
                        balls[w.player] += w.wkts
                        big[2] += w.wkts >= 5
        none = len(ms) - c["W"] - c["L"] - c["D"] - c["T"]
        extra = ", ".join([f"{c['T']} tied"] * bool(c["T"]) + [f"{none} NR"] * bool(none))
        return dict(matches=len(ms), drawn=c["D"], record=lambda draws: f"{c['W']}" + (f"–{c['D']}" if draws else "") + f"–{c['L']}" + (f" ({extra})" if extra else ""), pct=per(c["W"], c["W"] + c["L"] + c["D"], 100), bat=per(*f), bowl=per(*a), top=max(best, default=None),
                    big=big, runs=bats, wkts=balls), {p: len(v) for p, v in games.items()}
    for b in o[0]["then_now"]["blocks"]:
        for c in b["comps"]:
            (a, ga), (z, gz) = year(b["section"], c["then"]), year(b["section"], c["now"])
            at = f"{b['section']} {c['then']} and {c['now']}"
            for r in c["rows"]:
                w = r["what"]
                for said, y in ((r["then"], a), (r["now"], z)):
                    if w == "Matches":
                        look.eq(f"{at} matches", int(num(said)), y["matches"])
                    elif w.startswith("Won–"):
                        draws = bool(a["drawn"] or z["drawn"])
                        look.eq(f"{at} record", (w, said), ("Won–drawn–lost" if draws else "Won–lost", y["record"](draws)))
                    elif w == "Win %":
                        look.text(f"{at} win %", str(said), y["pct"], 0)
                    elif w == "Runs per wicket batting":
                        look.text(f"{at} batting", str(said), y["bat"], 1)
                    elif w == "Runs per wicket bowling":
                        look.text(f"{at} bowling", str(said), y["bowl"], 1)
                    elif w == "Highest total" and y["top"]:
                        look.eq(f"{at} highest", int(num(said)), y["top"])
                    elif w in ("Hundreds", "Fifties", "Five-wicket hauls"):
                        look.eq(f"{at} {w}", int(num(said)), y["big"][("Hundreds", "Fifties", "Five-wicket hauls").index(w)])
                    elif w in ("Most runs", "Most wickets") and said not in ("–", ""):
                        d = y["runs" if w == "Most runs" else "wkts"]
                        say = [(p, int(v.replace(",", ""))) for p, v in re.findall(r"([^,]+?) ([\d,]*\d)(?:, |$)", said)]
                        look.eq(f"{at} {w}", (all(d.get(p) == v for p, v in say), [v for _, v in say]), (True, sorted((v for v in d.values() if v), reverse=True)[:3]))
            look.eq(f"{at}: who came in", {x["player"]: x["games"] for x in c["came_in"]}, {p: n for p, n in gz.items() if p not in ga})
            look.eq(f"{at}: who went out", {x["player"]: x["games"] for x in c["went_out"]}, {p: n for p, n in ga.items() if p not in gz})
            look.eq(f"{at}: who stayed", {x["player"]: (x["then"], x["now"]) for x in c["stayed"]}, {p: (ga[p], gz[p]) for p in ga if p in gz})


@check("Teams: every opponent, home fortresses, wins they came back for, eras", "pages teams", "/api/team")
def the_rest(look, got):
    o = body_of(look, got, "Opponents and stages")
    if o:
        body, team, secs, t = o
        mine = [m for m in t.matches if m.section in secs and team in m.teams and t.counts(m, team)]
        tb = body.get("opponents")
        if tb and tb.get("rows"):
            by = defaultdict(list)
            for m in mine:
                by[m.other(team)].append(m)
            look.eq("opponents: all of them", {r[0] for r in tb["rows"]} <= set(by), True)
            draws = any(m.side(team) == "D" for m in mine)
            for who, n, rec, pc, last in tb["rows"]:
                g = by[who]
                look.eq(f"v {who} played and last met", (int(num(n)), last), (len(g), day(max(m.date for m in g))))
                look.eq(f"v {who} record", rec in (told(g, team, draws), told(g, team, any(m.side(team) == "D" for m in g))), True)
                look.text(f"v {who} win %", str(pc), won(g, team), 0, "%")
        tb = body.get("fortress")
        if tb and tb.get("rows") and len(secs) == 1:
            home = defaultdict(list)
            for m in t.matches:
                if m.section in secs and not m.neutral:
                    home[m.home].append(m)
            for who, rec, pc, _ in tb["rows"]:
                g = home[who]
                look.eq(f"fortress {who}", rec in (told(g, who, True), told(g, who, False)), True)
                look.text(f"fortress {who} win %", str(pc), won(g, who), 0, "%")
    o = body_of(look, got, "How they win")
    if o and (o[0].get("comebacks") or {}).get("rows"):
        body, team, secs, t = o
        from ccstats import winmodel
        if not hasattr(look.t, "_low"):
            low = defaultdict(list)
            for r in winmodel.model(look.t.career)["points"].itertuples():
                if not r.rain:
                    low[r.match_id].append((r.win, r.lose) if r.first else (r.lose, r.win))          # (the side batting first's chance to win, the other's)
            look.t._low = low
        for r in body["comebacks"]["rows"]:
            when, who, least, _, res = r[:5]
            g = [m for m in t.matches if m.section in secs and team in m.teams and day(m.date) == when and m.other(team) == who]
            look.eq(f"comeback {when}", bool(g) and all(m.winner == team for m in g) and any(m.result in (res, f"{team} won {res}") for m in g), True)          # (how it was won: whose win it is stands over the table)
            if g and look.t._low.get(g[0].id):
                v = look.t._low[g[0].id]
                x = min(q[g[0].inns[0].team != team] for q in v)
                look.eq(f"comeback {when}: the lowest chance", num(least), max(x, 1), by=0.5 + 1e-6)
    o = body_of(look, got, "Eras")
    if o and (o[0].get("eras") or {}).get("blocks"):
        body, team, secs, t = o
        for b in body["eras"]["blocks"]:
            sec, end = b["section"], {}
            for m in look.t.pick(section=sec):
                end[m.season] = max(end.get(m.season, m.date), m.date)
            for e in b["eras"]:
                ms = [m for m in look.t.pick(section=sec, team=team) if m.season in e["seasons"]]
                for r in e["ranks"]:
                    there = {q for m in look.t.pick(section=sec, season=r["season"]) if m.how != "no result" for q in m.teams}                 # (among the sides that played that season)
                    tab = [x for x in table_at(look.t, sec, end[r["season"]]) if x[0] in there]
                    names = [n for n, _ in tab]
                    look.eq(f"{e['name']} {r['season']}", (r["rank"], r["teams"]), (1 + sum(v > dict(tab)[team] + 1e-6 for _, v in tab), len(names)))          # (level ones share the place)
                    look.eq(f"{e['name']} {r['season']} rating", r["rating"], dict(tab)[team], by=0.5 + 1e-6)
                runs, wk = Counter(), Counter()
                for m in ms:
                    for i in m.listed:
                        for x in i.bat:
                            if i.team == team and x.batted:
                                runs[x.player] += x.runs
                        for w in i.bowl:
                            if w.team == team:
                                wk[w.player] += w.wkts
                for k, d in (("runs", runs), ("wickets", wk)):
                    look.eq(f"{e['name']} {k}", (all(d[x["player"]] == x["value"] for x in e[k]), [x["value"] for x in e[k]]), (True, [v for _, v in d.most_common(len(e[k]))]))
                if "matches" in e:
                    look.eq(f"{e['name']} matches", e["matches"], len(ms))


@check("Every chase by the size of the target", "pages", "/api/insights")
def chases(look, got):
    ch = got.get("chased")
    if look.path != "/api/insights" or not ch or not ch.get("rows") or len(got.get("ticked") or []) != 1:
        return
    ms = [m for m in look.t.pick(section=got["ticked"][0])]
    multi = Counter(m.kind for m in ms).most_common(1)[0][0] == "multi"
    n = 0
    all_ = []
    for m in ms:
        if m.rain or m.how == "no result" or len(m.inns) != (4 if multi else 2) or m.innings_win:
            continue
        last = m.inns[-1].team
        need = sum(i.runs if i.team != last else -i.runs for i in m.inns[:-1]) + 1
        if need > 0 and m.how != "tie":                         # (a tie is neither got there nor fell short)
            all_.append((need, m.side(last)))
    for r in ch["rows"]:
        q = [int(x) for x in re.findall(r"\d+", r["band"])]
        lo, hi = (0, q[0] - 1) if r["band"].startswith("Under") else (q[0], 10 ** 6) if len(q) == 1 else (q[0], q[1])
        c = Counter(s for v, s in all_ if lo <= v <= hi)
        look.eq(f"chases {r['band']}", (r["won"], r["lost"], r["other"], r["played"]), (c["W"], c["L"], c["D"], sum(c.values())))
        n += sum(c.values())
        if r.get("pct") is not None:
            look.eq(f"chases {r['band']} %", r["pct"], per(c["W"], c["W"] + c["L"] + c["D"], 100), by=0.0051)
    look.eq("every chase is in a band", n, len(all_))


@check("Stories: rescues, and what pairs usually make", "pages", "/api/stories")
def stories(look, got):
    if look.path != "/api/stories" or not got.get("ticked"):
        return
    secs = set(got["ticked"])
    tb = got.get("rescues")
    if tb and tb.get("rows"):
        for r in tb["rows"]:
            q = dict(zip(tb["cols"], r))
            sc = re.match(r"(\d+)(\*?) \((\d+)\)", q["Score"])
            hit = False
            for m in look.t.matches:
                if m.section in secs and q["Team"] in m.teams and day(m.date) == q["Date"] and m.other(q["Team"]) == q["Against"]:
                    for i in m.inns:
                        for k, b in enumerate(x for x in i.bat if x.batted):
                            if i.team == q["Team"] and b.player == q["Player"] and (b.runs, bool(b.out), b.balls) == (int(sc[1]), not sc[2], int(sc[3])):
                                at = "0/0" if k < 2 else f"{i.falls[k - 2][1]}/{k - 1}" if k - 2 < len(i.falls) else "?"
                                hit |= at == q["Came in at"] and {"won": "W", "lost": "L", "drawn": "D", "tied": "T"}.get(q["Result"], "N") == m.side(q["Team"])
            look.eq(f"rescue {q['Player']} {q['Date']}", hit, True)
    tb = got.get("chem")
    if tb and tb.get("rows") and len(secs) == 1:
        by, usual = defaultdict(list), defaultdict(list)
        for m in look.t.matches:
            if m.section in secs:
                for i in m.inns:
                    for (k, r_, o_), w in zip(stands_of(i), together(i)):
                        usual[k].append((r_, o_))
                        if w:
                            by[frozenset(w), i.team].append((k, r_, o_))
        mean = {k: per(sum(a for a, _ in v), len(v)) for k, v in usual.items()}
        for r in tb["rows"]:
            q = dict(zip(tb["cols"], r))
            g = by[frozenset(two_of(q["Pair"])), q["Team"]]
            look.eq(f"{q['Pair']} stands", int(num(q["Stands"])), len(g))
            if g:
                look.text(f"{q['Pair']} average stand", str(q["Runs a stand"]), sum(x[1] for x in g) / len(g), 1)
                look.text(f"{q['Pair']} usual stand", str(q["Usual there"]), sum(mean[x[0]] for x in g) / len(g), 1)


@check("Hall: the firsts", "pages", "/api/hall")
def firsts(look, got):
    if not on_page(look, got, "/api/hall", "Firsts") or not got.get("events") or not got.get("team"):
        return
    team = got["team"]
    order = {m.id: k for k, m in enumerate(look.t.matches)}
    mine = sorted((m for m in look.t.matches if team in m.teams), key=lambda m: order[m.id])
    if not mine:
        return
    secs = {m.section for m in mine if m.level == next(x.level for x in mine if x.id == got["events"][0]["id"])} if got["events"][0].get("id") else set()

    def one(m):
        """What happened in a match, for the firsts that one match decides."""
        out = set()
        for k, i in enumerate(m.inns):
            if i.team == team:
                for b in i.bat:
                    if b.batted:
                        out |= {("run", x) for x in (50, 100, 150, 200, 250, 300) if b.runs >= x}
                out |= {("stand", x) for _, r_, _ in stands_of(i) for x in (100, 150, 200, 250, 300, 350, 400) if r_ >= x}
                out |= {("total", m.kind, x) for x in range(100, 1001, 50) if i.runs >= x}
            else:
                if i.all_out:
                    out |= {("out for under", x) for x in (50, 60, 70, 80, 100, 150) if i.runs < x}
                out |= {("haul", 5) for w in i.bowl if w.team == team and w.wkts >= 5}
        if m.side(team) == "W":
            out |= {("won", ""), ("won against", m.other(team)), ("won in", m.section)}
            if m.by == "runs" and not m.innings_win:
                out |= {("won by runs", x) for x in (50, 100, 150, 200, 300) if m.margin >= x}
            if m.by == "wickets" and m.margin == 10:
                out.add(("won by wickets", 10))
        out.add(("match in", m.section))
        return out
    seen, at = set(), {}
    for m in mine:
        for x in one(m) - seen:
            at[x] = m.id
            seen.add(x)
    said = Counter()
    for e in got["events"]:
        w = e["what"]
        n = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", w)]
        kind = "multi" if "Tests" in w else "one" if "one-day" in w else "t20"
        key = (("run", 50) if w == "First fifty" else ("run", 100) if w == "First hundred" else ("run", n[0]) if re.fullmatch(r"First \d+", w) else ("stand", n[0]) if w.endswith("partnership") and n else
               ("haul", 5) if w == "First five-for" else ("total", kind, n[0]) if w.startswith("First total of") else ("out for under", n[0]) if w.startswith("First time bowling a side out") else
               ("won against", w[len("First win against "):]) if w.startswith("First win against ") else ("won in", w[len("First win in "):]) if w.startswith("First win in ") else
               ("match in", w[len("First match in "):]) if w.startswith("First match in ") else ("won by runs", n[0]) if re.fullmatch(r"First win by \d+ runs or more", w) else
               ("won by wickets", 10) if w == "First win by 10 wickets" else None)
        if key is None:
            continue
        said[key[0]] += 1
        look.eq(f"{w} ({e['who'][:40]})", (e["id"], e["date"]), (at.get(key), day(look.t.by_id[at[key]].date) if key in at else None))
    _ = secs


@check("Hall: awards in the big games", "pages", "/api/hall")
def awards(look, got):
    if not on_page(look, got, "/api/hall", "Player of the Match"):
        return
    n, big, games = Counter(), defaultdict(Counter), defaultdict(int)
    for m in look.games(got):
        a = award(m)
        if a:
            n[a[1]] += 1
            big[a[1]]["k"] += m.knockout
            big[a[1]]["f"] += m.stage == "Final"
        for p in {b.player for i in m.listed for b in i.bat} if not m.no_ball() else ():       # (a match without a ball has no player of the match)
            games[p] += 1
    for r in (got.get("big") or {}).get("rows") or []:
        look.eq(f"{r[0]} in the big games", (int(r[2]), int(r[3])), (big[r[0]]["k"], big[r[0]]["f"]))
    for r in (got.get("bars") or {}).get("rows") or []:
        look.eq(f"{r['player']} awards", r["value"], n[r["player"]])
        look.text(f"{r['player']} share of games", r["sub"].split("%")[0], per(n[r["player"]], games[r["player"]], 100), 0)


@check("Rain games", "pages", "/api/insights")
def rain(look, got):
    if look.path != "/api/insights" or got.get("tab") != "Rain games" or not got.get("tiles") or len(got.get("ticked") or []) != 1:
        return
    ms = [m for m in look.t.pick(section=got["ticked"][0])]
    for t_ in got["tiles"]:
        for r in (t_.get("table") or {}).get("rows") or []:
            q = dict(zip(t_["table"]["cols"], r))
            look.eq(f"rain {q['Date']}", any(day(m.date) == q["Date"] and m.how == "tie" and q["Result"].startswith("Match tied") or day(m.date) == q["Date"] and re.sub(r" \((?:DLS|D/L|VJD)[^)]*\)", "", q["Result"]) == re.sub(r" \((?:DLS|D/L|VJD)[^)]*\)", "", m.result) and (m.rain or m.how in ("no result", "draw", "win", "tie")) for m in ms), True)


@check("Calendars: the months", "pages", "")
def calendar(look, got):
    g = ((got.get("calendar") or {}) if look.path == "/api/season" else (got.get("body") or {}) if look.path == "/api/fixtures" else {}).get("grid")
    team = got.get("team") or (got.get("calendar") or {}).get("team")
    if not g or not team or team.startswith("All") or got.get("tab") != "Calendar":
        return
    for mo in g:
        ids = [c["id"] for v in mo["days"].values() for c in v if c.get("id")] + [c["id"] for c in mo.get("extra", []) if c.get("id")]
        c = Counter(look.t.by_id[i].side(team) for i in ids if i in look.t.by_id)
        look.eq(f"{mo['year']}-{mo['month']}", (mo["won"], mo["lost"], mo["drawn"], mo["played"]), (c["W"], c["L"], c["D"], sum(c.values())))
        for d, v in mo["days"].items():
            for x in v:
                if x.get("id") in look.t.by_id:
                    m = look.t.by_id[x["id"]]
                    look.eq(f"{mo['year']}-{mo['month']}-{d} is its day", (m.date.year, m.date.month, m.date.day), (mo["year"], mo["month"], int(d)))


@check("Competitions: the tables of one tournament or series", "comps pages", "/api/competition")
def one_event(look, got):
    s = got.get("series_one") or {}
    for d in (s.get("tournament"), got.get("tournament")):
        if not d or not (d.get("batting") or {}).get("rows"):
            continue
        cols = d["batting"]["cols"]
        if "Runs" not in cols or "Inns" not in cols:
            continue
        # (the matches it's about: found by the players' own sums, any season or series of the event that gives them all)
        ev = [m for m in look.t.matches if m.event == got.get("event")]
        groups = defaultdict(list)
        sid = {i: k for i, k in zip(look.t.career.matches.match_id, look.t.career.matches.series_id)}
        for m in ev:
            groups[m.season].append(m)
            if sid.get(m.id):
                groups[sid[m.id]].append(m)
        ok = False
        for g in groups.values():
            tot = defaultdict(lambda: [0, 0, 0, 0, 0, 0, 0])
            for m in g:
                for i in m.listed:
                    for b in i.bat:
                        if b.batted:
                            v = tot[b.player]
                            for k, x in enumerate((1, not b.out, b.runs, b.balls, 50 <= b.runs < 100, b.runs >= 100, b.fours or 0)):
                                v[k] += x
            good = True
            for r in d["batting"]["rows"]:
                q, v = dict(zip(cols, r)), tot.get(r[0])
                good &= bool(v) and all(c not in q or int(num(q[c]) or 0) == v[k] for c, k in (("Inns", 0), ("NO", 1), ("Runs", 2), ("50", 4), ("100", 5), ("4s", 6)))
                if not good:
                    break
            ok |= good
        look.eq("the batting table is one tournament's or series'", ok, True)


__all__ = ["by_day", "rated", "mine_in"]


@check("Stories: early and late in a season, the first season and after", "pages", "/api/stories")
def halves(look, got):
    tab = got.get("tab")
    if look.path != "/api/stories" or tab not in ("Early and late", "Settling in") or len(got.get("ticked") or []) != 1 or got.get("season") not in (None, "", "All seasons"):
        return
    t, sec = look.t, got["ticked"][0]
    ms = sorted(t.pick(section=sec), key=lambda m: (m.date, m.id))
    half = {}
    by = defaultdict(list)
    for m in ms:
        if not m.knockout:
            for s in m.teams:
                by[m.season, s].append(m)
    for (_, s), g in by.items():
        for k, m in enumerate(g):
            half[m.id, s] = k < len(g) - len(g) // 2
    first: dict = {}                     # (a player's first season here: only of those who came in after the career's first one)
    for m in ms:
        for i in m.listed:
            for b in i.bat:
                first.setdefault(b.player, m.season)
            for w in i.bowl:                 # (a side washed out before it batted is only known by its bowlers)
                first.setdefault(w.player, m.season)
    one, a0, a1 = {}, defaultdict(lambda: [0, 0, 0]), defaultdict(lambda: [0, 0, 0])
    w0, w1 = defaultdict(lambda: [0, 0, set()]), defaultdict(lambda: [0, 0, set()])
    for m in ms:
        for i in m.listed:
            for b in i.bat:
                if b.batted:
                    k = half.get((m.id, i.team)) if tab == "Early and late" else first[b.player] == m.season
                    if k is not None:
                        v = (a0 if k else a1)[b.player]
                        v[0], v[1], v[2] = v[0] + b.runs, v[1] + bool(b.out), v[2] + 1
            for w in i.bowl:
                if w.balls:
                    k = half.get((m.id, w.team)) if tab == "Early and late" else first.get(w.player) == m.season
                    if k is not None:
                        v = (w0 if k else w1)[w.player]
                        v[0], v[1] = v[0] + w.runs, v[1] + w.wkts
                        v[2].add(m.id)
    _ = one
    for key, x, y in (("bat", a0, a1), ("bowl", w0, w1)):
        tb = got.get(key)
        if not tb or not tb.get("rows"):
            continue
        for r in tb["rows"]:
            p, n, u, v = r[0], r[2], r[3], r[4]
            k = x[p][2] if key == "bat" else len(x[p][2])
            look.eq(f"{tab} {key} {p} times", int(num(n)) in (k, k + (y[p][2] if key == "bat" else len(y[p][2]))), True)
            look.text(f"{tab} {key} {p} first", str(u), per(x[p][0], x[p][1]), 1)
            look.text(f"{tab} {key} {p} after", str(v), per(y[p][0], y[p][1]), 1)


@check("Review: the international year", "comps pages", "/api/review")
def the_year(look, got):
    y = (got.get("year") or {}).get("year") or {}
    if look.path != "/api/review" or not y.get("formats") or not (g := re.search(r"\b(\d{4})\b", y.get("title", ""))):
        return
    secs = {"Test": "Tests", "ODI": "ODIs", "T20I": "T20Is"}
    ms = [m for m in look.t.matches if m.section in secs.values() and m.date.year == int(g[1]) or m.section in secs.values() and m.season == g[1]]
    by_year = [m for m in ms if m.season == g[1]]
    for c in y["counts"]:
        look.eq(f"year {c['label']}", c["value"], sum(m.section == c["label"] for m in by_year))

    def sums(games):
        runs, wk, n = Counter(), Counter(), defaultdict(set)
        for m in games:
            for i in m.listed:
                for b in i.bat:
                    n[b.player, i.team].add(m.id)
                    if b.batted:
                        runs[b.player, i.team] += b.runs
                for w in i.bowl:
                    wk[w.player, w.team] += w.wkts
                    n[w.player, w.team].add(m.id)
        return runs, wk, n
    runs, wk, n = sums(by_year)
    for r in (y.get("cricketer") or {}).get("rows") or []:
        _, p, s, _, a, b, k, _ = r
        look.eq(f"year {p}", (a in ("–", runs[p, s]), b in ("–", wk[p, s]), k), (True, True, len(n[p, s])))
    for f in y["formats"]:
        g = [m for m in by_year if m.section == secs[f["format"]]]
        runs, wk, n = sums(g)
        look.eq(f"year {f['format']} matches", f["matches"], len(g))
        for _, p, s, _, a, b in (f.get("player") or {}).get("rows") or []:
            look.eq(f"year {f['format']} {p}", (a in ("–", runs[p, s]), b in ("–", wk[p, s])), (True, True))
        if q := re.match(r"Most runs: (.+?) ([\d,]+) · Most wickets: (.+?) ([\d,]+)$", f.get("most") or ""):
            look.eq(f"year {f['format']} most", (int(num(q[2])), int(num(q[4]))), (max(runs.values()), max(wk.values())))
        for r in (f.get("xi") or {}).get("rows") or []:
            p, s, why = r[2], r[3], r[4]
            if q := re.match(r"([\d,]+) runs? at ([\d.]+) in (\d+) inns", why):
                ins = [b for m in g for i in m.listed if i.team == s for b in i.bat if b.player == p and b.batted]
                look.eq(f"eleven of the year {f['format']} {p}", (int(num(q[1])), int(q[3])), (sum(b.runs for b in ins), len(ins)))
                look.text(f"eleven of the year {f['format']} {p} average", q[2], per(sum(b.runs for b in ins), max(sum(bool(b.out) for b in ins), 1)), 1)


@check("Milestones within reach", "pages", "/api/stories")
def miles(look, got):
    if look.path != "/api/stories" or got.get("tab") != "Milestones and records" or not (got.get("miles") or {}).get("rows"):
        return
    secs = set(got["ticked"])
    runs, wk, tons, n = Counter(), Counter(), Counter(), defaultdict(set)
    for m in (look.t.of or look.t).matches:
        if m.section in secs and not m.no_ball():           # (abandoned without a ball: nobody played it)
            for i in m.listed:
                for b in i.bat:
                    n[b.player].add(m.id)
                    if b.batted:
                        runs[b.player] += b.runs
                        tons[b.player] += b.runs >= 100
                for w in i.bowl:
                    wk[w.player] += w.wkts
    for p, _, what, now, needs in got["miles"]["rows"]:
        to, unit = what.split(" ", 1)
        have = {"runs": runs, "wickets": wk, "hundreds": tons}.get(unit)
        have = have[p] if have is not None else len(n[p]) if unit.startswith("match") else None
        if have is not None:
            look.eq(f"{p} {what}", (int(num(now)), int(num(needs))), (have, int(num(to)) - have))

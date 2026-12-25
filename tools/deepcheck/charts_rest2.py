"""More of what no counter had looked at yet (tools/deepcheck/unread.py, 25 December), counted again (see charts.py): months, the record each way of the toss, how strong each opponent was wherever it's shown,
winning and losing runs, the biggest stands, collapses, opening pairs, the table of every team, who was player of each series, the last meetings of two sides, who gets whom out, players country by country,
batting pairs and bowling pairs, the bowling plan's figures, boom or bust, and a side's then and now."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from ccstats.stats import two_of
from charts import april, check, mine_in, overview, per, stands_of
from charts_close import rated
from charts_leaders import mine as on_page
from charts_preview import pv
from charts_shapes import dicts
from truth import together


def day(d) -> str:
    return f"{d:%d %b %Y}"


def num(s) -> float | None:
    s = str(s).replace(",", "").replace("−", "-").strip("%*")
    try:
        return float(s)
    except ValueError:
        return None


def by_day(ms) -> list:
    return sorted(ms, key=lambda m: (m.date, m.id))


@check("Month by month", "pages", "/api/insights")
def months(look, got):
    if look.path != "/api/insights" or got.get("tab") != "Month by month" or not got.get("months"):
        return
    t, team = look.t, got["team"]
    secs = frozenset(m.section for m in t.matches)
    of = april(t, secs)
    want = [m for m in t.pick(team=team) if of[m.id] == got["season"] and (not got["ticked"] or m.section in got["ticked"])]
    by = defaultdict(list)
    for m in want:
        by[f"{m.date:%Y-%m}"].append(m)
    look.eq("the months", [x["month"] for x in got["months"] if x["matches"]], sorted(by))
    for x in got["months"]:
        g = by[x["month"]]
        look.eq(f"{x['month']} its matches", sorted(r["id"] for r in x["matches"]), sorted(m.id for m in g))
        c = Counter(m.side(team) for m in g)
        for k, w in (("W", "won"), ("L", "lost"), ("D", "drawn")):
            q = re.search(rf"(\d+) {w}", x["said"])
            look.eq(f"{x['month']} {w}", int(q[1]) if q else 0, c[k])


@check("The record each way of the toss, and how strong they were, wherever they stand", "pages teams", "")
def each_way(look, got):
    if look.path not in ("/api/insights", "/api/rankings", "/api/myteam"):
        return
    secs = got.get("ticked") or [got.get("section")]
    for at, d in dicts(got):
        if at.endswith("/bat_first") and isinstance(d.get("first"), dict) and "played" in d["first"] and d.get("who"):
            team = d["who"]
            mine = [m for s in secs for m in look.t.pick(section=s, team=team) if m.inns]
            for k, g in (("first", [m for m in mine if m.inns[0].team == team]), ("chase", [m for m in mine if m.inns[0].team != team])):
                c = Counter(m.side(team) for m in g)
                look.eq(f"{k}", (d[k]["played"], d[k]["won"], d[k]["lost"], d[k]["drawn"]), (len(g), c["W"], c["L"], c["D"]))
            if not d.get("multi"):
                dry = [m for m in mine if not m.rain and m.how != "no result"]
                one, two = [m for m in dry if m.inns[0].team == team], [m for m in dry if m.inns[0].team != team]
                for key, g, how, top in (("lowest_defended", one, "W", min), ("highest_lost", one, "L", max), ("highest_chased", two, "W", max), ("lowest_missed", two, "L", min)):
                    v = [m.inns[0].runs for m in g if m.side(team) == how]
                    look.eq(key, d[key]["score"] if d.get(key) else None, top(v) if v else None)
        elif at.endswith("/strength") and d.get("rows") and "gap" in d["rows"][0] and look.path == "/api/insights" and got.get("team"):
            team = got["team"]
            for s in {r["section"] for r in d["rows"]}:
                now, before = defaultdict(lambda: 1500.0), {}
                for m, a, x, b, y in rated(look.t.of or look.t, s):
                    before[m.id] = {a: now[a], b: now[b]}
                    now[a], now[b] = x, y
                for r in d["rows"]:
                    if r["section"] == s:
                        m = look.t.by_id[r["id"]]
                        look.eq(f"{r['id']} both ratings", (abs(r["me"] - before[m.id][team]) <= 0.5 + 1e-6, abs(r["them"] - before[m.id][m.other(team)]) <= 0.5 + 1e-6, r["gap"]), (True, True, r["them"] - r["me"]))


@check("Score to aim for: the totals in the games won, drawn and lost", "pages", "/api/insights")
def aim(look, got):
    if look.path != "/api/insights" or got.get("tab") != "Score to aim for" or got.get("kind") != "multi" or not (got.get("aim") or {}).get("rows"):
        return
    team, sec = got["team"], got["ticked"][0]
    for opp, where, *said, n in got["aim"]["rows"]:
        at = "home" if where.endswith("at home") else "away" if where.endswith("away") else "neutral"
        g = [m for m in look.t.pick(section=sec, team=team) if m.other(team) == opp and m.where(team) == at]
        tot = defaultdict(list)
        for m in g:
            i = next((x for x in m.inns if x.team == team), None)
            if i is not None:
                tot[m.side(team)].append(i.runs)
        look.eq(f"v {opp} {at}: matches", int(n), sum(len(v) for k, v in tot.items() if k in "WDLT"))
        for k, s in zip("WDL", said):
            v = sorted(tot[k])
            if not v:
                look.eq(f"v {opp} {at} {k}", s, "–")
                continue
            mid = (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2
            q = re.match(r"([\d,]+) \((\d+)\)$", s)
            look.eq(f"v {opp} {at} {k}", (abs(num(q[1]) - mid) <= 0.5, int(q[2])) if q else s, (True, len(v)))


@check("Records: runs of wins, the biggest stands", "pages", "/api/records")
def runs_and_stands(look, got):
    if look.path != "/api/records" or not got.get("ticked"):
        return
    ms = by_day(look.games(got))
    r = got.get("runs")
    if r and r.get("rows") and len(got["ticked"]) == 1:
        order = {m.id: k for k, m in enumerate(look.t.matches)}
        cols = r["cols"]
        for row in r["rows"]:
            team = row[0]
            g = sorted((m for m in ms if team in m.teams), key=lambda m: order[m.id])
            c = Counter(m.side(team) for m in g)
            look.eq(f"runs {team}", tuple(row[1:4]), (len(g), c["W"], c["L"]))
            for k, at in (("W", cols.index("Longest winning run")), ("L", cols.index("Longest losing run"))):
                best, where, n, start = 0, None, 0, None
                for m in g:
                    if m.side(team) == k:
                        start = m if n == 0 else start
                        n += 1
                        if n > best:
                            best, where = n, (start, m)
                    else:
                        n = 0
                look.eq(f"runs {team} longest {k}", (row[at], row[at + 1]), (best, f"{day(where[0].date)} – {day(where[1].date)}" if best > 1 else day(where[0].date) if best else "–"))
            now, last = 0, None
            for m in reversed(g):
                if last is None:
                    last = m.side(team)
                if m.side(team) != last:
                    break
                now += 1
            word = {"W": "won", "L": "lost"}.get(last)
            if word:
                look.eq(f"runs {team} now", row[-1], f"{now} {word}")
    for w in got.get("stands") or []:
        if not w.get("rows"):
            continue
        all_ = sorted((-r_, open_) for m in ms for x in m.inns for k, r_, open_ in stands_of(x) if k == w["wicket"])
        want = [-a for a, _ in all_[:len(w["rows"])]]
        look.eq(f"stands for the {w['wicket']}", [int(num(x["runs"])) for x in w["rows"]], want)
        for x in w["rows"]:
            m = look.t.by_id[x["id"]]
            hit = [(p, i.team) for i in m.inns for (k, r_, open_), p in zip(stands_of(i), together(i)) if k == w["wicket"] and r_ == int(num(x["runs"])) and i.team == x["team"]]
            look.eq(f"stand {x['runs']} for the {w['wicket']}", bool(hit), True)
            if hit and all(p for p, _ in hit) and "&" in x["who"]:
                look.eq(f"who put on {x['runs']}", any(set(p) == set(two_of(x["who"])) for p, _ in hit), True)
            look.eq(f"stand {x['runs']} where", (x["against"], x["date"]), (m.other(x["team"]), day(m.date)))


@check("Teams, Overview: collapses, opening pairs, every team", "pages teams", "/api/team")
def over(look, got):
    o = overview(look, got)
    if not o:
        return
    b, team, secs = o
    mine = mine_in(look.t, secs, team)
    c = b.get("collapses")
    if c and c.get("rows"):
        cols = c["cols"]
        for r in c["rows"]:
            q = dict(zip(cols, r))
            a, z = (tuple(map(int, x.split("/"))) for x in q["Slide"].replace("\xa0", " ").split(" → "))
            n, given = map(int, q["Lost"].split(" for "))
            look.eq(f"collapse {q['Slide']}: sums", (z[1] - a[1], z[0] - a[0]), (n, given))
            hit = [i for m in mine for i in m.inns if i.team == team and m.other(team) == q["Against"] and f"{m.date:%d %b %y}" == q["Date"]
                   and str(q["Total"]).split("/")[0].replace(",", "").rstrip("d ") == str(i.runs) and z[1] <= len(i.falls) and all((k == 0 or i.falls[k - 1][1] == s) if k == z[1] else (k == 0 or s >= i.falls[k - 1][1]) for s, k in (a, z))]
            look.eq(f"collapse {q['Slide']} v {q['Against']}", bool(hit), True)
    p = b.get("openers")
    if p and p.get("rows"):
        pairs = defaultdict(list)
        for m in mine:
            for i in m.inns:
                if i.team == team:
                    s, w = stands_of(i), [x.player for x in i.bat if x.batted][:2]                   # (whoever goes in first and second: the first stand is theirs)
                    if s and len(w) == 2:
                        pairs[frozenset(w)].append((s[0][1], s[0][2]))
        for who, n, runs, avg, best in p["rows"]:
            g = pairs[frozenset(two_of(who))]
            look.eq(f"openers {who}", (int(num(n)), int(num(runs))), (len(g), sum(a for a, _ in g)))
            look.text(f"openers {who} average", "–" if avg is None else str(avg), per(sum(a for a, _ in g), sum(not o_ for _, o_ in g)), 1)
            top = max(g)[0] if g else None
            look.eq(f"openers {who} best", int(num(best)), top)
    e = b.get("every_team")
    if e and e.get("rows"):
        sides = defaultdict(lambda: [Counter(), [0, 0, 0], [0, 0, 0]])
        for m in look.t.matches:
            if m.section in secs:
                for s in m.teams:
                    if look.t.counts(m, s):
                        v = sides[s]
                        v[0][m.side(s)] += 1
                        for i in m.inns:
                            for k, x in enumerate((i.runs, i.wkts, i.balls)):
                                v[1 if i.team == s else 2][k] += x
        look.eq("every team: the sides", sorted(r[0] for r in e["rows"]), sorted(sides))
        for r in e["rows"]:
            q, v = dict(zip(e["cols"], r)), sides[r[0]]
            k = v[0]
            for col, want in (("P", sum(k.values())), ("W", k["W"]), ("L", k["L"]), ("D", k["D"]), ("T", k["T"])):
                if col in q:
                    look.eq(f"every team {r[0]} {col}", int(num(q[col])), want)
            look.text(f"every team {r[0]} win %", str(q["Win %"]), per(k["W"], k["W"] + k["L"] + k["D"], 100), 0)
            if len(secs) == 1:
                for col, a, b_, of in (("Runs/wkt", v[1][0], v[1][1], 1), ("Conceded/wkt", v[2][0], v[2][1], 1), ("Run rate", v[1][0], v[1][2], 6), ("Econ", v[2][0], v[2][2], 6)):
                    if col in q:
                        look.text(f"every team {r[0]} {col}", str(q[col]), per(a, b_, of), 2)


@check("Preview: every meeting, who gets whom, country by country", "pages", "/api/preview")
def before_them(look, got):
    if look.path != "/api/preview":
        return
    b = got.get("body") or {}
    t = look.t
    for c in (b.get("h2h") or {}).get("cards") or []:
        m = t.by_id[c["id"]]
        for s in c["sides"]:
            i = [x for x in m.inns if x.team == s["team"]]
            bats = [x for q in i for x in q.bat if x.batted]
            balls = defaultdict(lambda: [0, 0])
            for q in m.inns:
                for w in q.bowl:
                    if w.team == s["team"] and w.balls:
                        balls[w.player][0] += w.wkts
                        balls[w.player][1] += w.runs
            if bats and s.get("top_bat"):
                p, r = s["top_bat"].rsplit(" ", 1)
                look.eq(f"{c['id']} {s['team']} top bat", (int(r.rstrip("*")), any(x.player == p and f"{x.runs}{'' if x.out else '*'}" == r for x in bats)), (max(x.runs for x in bats), True))
            if balls and s.get("top_bowl"):
                p, r = s["top_bowl"].rsplit(" ", 1)
                w, g = map(int, r.split("/"))
                if m.kind != "multi":
                    look.eq(f"{c['id']} {s['team']} top bowling", (w, balls[p] == [w, g]), (max(v[0] for v in balls.values()), True))
    cc = (b.get("by_country") or {}).get("venues")
    x = pv(look, got)
    if cc and x:
        # (with you at home it's your country they play in, away theirs: whose game it was, and where a neutral one was played, hosts.py)
        from ccstats.moments import host_of
        him, me = got["opp"], x[1]
        if not hasattr(t, "_host"):
            t._host = host_of(t.career)
        ids = [m for m in x[4] if him in m.teams and not m.no_ball()]
        in_ = lambda m, side: any(p in str(t._host.get(m.id) or "").split(" & ") for p in str(side).split(" & "))        # noqa: E731
        for v, tb in cc.items():
            g = [m for m in ids if in_(m, me if v == "Home" else him)] if v != "Neutral" else []
            if v == "Neutral":
                continue
            for r in (tb or {}).get("rows") or []:
                p = r[0]
                bt = [x for m in g for i in m.inns if i.team == him for x in i.bat if x.player == p and x.batted]
                bw = [w for m in g for i in m.inns for w in i.bowl if w.team == him and w.player == p and w.balls]
                n = len({m.id for m in g for i in m.inns if (i.team == him and any(x.player == p for x in i.bat)) or any(w.team == him and w.player == p for w in i.bowl)})
                look.eq(f"{p} {v} matches", int(num(r[1])), n)
                runs, outs, faced = sum(x.runs for x in bt), sum(bool(x.out) for x in bt), sum(x.balls for x in bt)
                wk, given, sent = sum(w.wkts for w in bw), sum(w.runs for w in bw), sum(w.balls for w in bw)
                if r[2] != "–":
                    look.eq(f"{p} {v} runs", int(num(r[2])), runs)
                    look.text(f"{p} {v} average", str(r[3]), per(runs, outs), 1)
                    look.text(f"{p} {v} strike rate", str(r[4]), per(runs, faced, 100), 1)
                if r[5] != "–":
                    look.eq(f"{p} {v} wickets", int(num(r[5])), wk)
                    look.text(f"{p} {v} bowling average", str(r[6]), per(given, wk), 1)
                    look.text(f"{p} {v} economy", str(r[7]), per(given, sent, 6), 2)


@check("Planner: pairs and the bowling plan", "pages", "/api/planner")
def planner(look, got):
    if look.path != "/api/planner" or not got.get("body") or len(got.get("ticked") or [got.get("section")]) != 1:
        return
    b, team = got["body"], got.get("team")
    ms = [m for m in look.games(got) if team in m.teams]
    if got.get("tab") == "Partnerships":
        pairs = defaultdict(list)
        for m in ms:
            for i in m.inns:
                if i.team == team:
                    for (k, r, open_), w in zip(stands_of(i), together(i)):
                        if w:
                            pairs[frozenset(w)].append((r, open_))
        tb = b.get("batting")
        if tb and tb.get("rows"):
            big = int(tb["cols"][5].rstrip("+"))
            for who, n, runs, avg, best, big_ in tb["rows"]:
                g = pairs[frozenset(two_of(who))]
                look.eq(f"{who} together", (int(num(n)), int(num(runs)), int(num(best)), int(num(big_))), (len(g), sum(a for a, _ in g), max((a for a, _ in g), default=0), sum(a >= big for a, _ in g)))
                look.text(f"{who} average stand", str(avg), per(sum(a for a, _ in g), sum(not o for _, o in g)), 1)
        for x in (b.get("expected") or {}).get("rows") or []:
            g = pairs[frozenset((x["a"], x["b"]))]
            if x["stands"]:
                look.eq(f"{x['a']} & {x['b']} expected: their own", (x["stands"], x["runs"], x["best"]), (len(g), sum(a for a, _ in g), max((a for a, _ in g), default=0)))
        tb = b.get("bowling")
        if tb and tb.get("rows"):
            two = defaultdict(lambda: [0, 0, 0, 0])
            for m in ms:
                for i in m.inns:
                    w = [x for x in i.bowl if x.team == team and x.balls]
                    for a in range(len(w)):
                        for c in range(a + 1, len(w)):
                            v = two[frozenset((w[a].player, w[c].player))]
                            v[0] += 1
                            v[1] += w[a].wkts + w[c].wkts
                            v[2] += w[a].runs + w[c].runs
                            v[3] += w[a].balls + w[c].balls
            for who, n, wk, each, ec in tb["rows"]:
                v = two[frozenset(two_of(who))]
                look.eq(f"{who} bowling", (int(num(n)), int(num(wk))), (v[0], v[1]))
                look.text(f"{who} wickets an innings", str(each), per(v[1], v[0]), 1)
                look.text(f"{who} economy", str(ec), per(v[2], v[3], 6), 2)
    if got.get("tab") == "Bowling plan" and (b.get("plan") or {}).get("rows"):
        tb = b["plan"]
        for r in tb["rows"]:
            q = dict(zip(tb["cols"], r))
            p = q["Bowler"]
            w = [x for m in ms for i in m.inns for x in i.bowl if x.team == team and x.player == p and x.balls]
            wk, given, sent = sum(x.wkts for x in w), sum(x.runs for x in w), sum(x.balls for x in w)
            look.eq(f"{p} plan", (int(num(q["Inns"])), int(num(q["Wkts"]))), (len(w), wk))
            look.eq(f"{p} plan, by who it was", sum(int(num(q[c])) for c in ("Top 3", "4–7", "8–11")) <= wk, True)
            look.text(f"{p} plan strike rate", str(q["SR"]), per(sent, wk), 1)
            if "Econ" in q:
                look.text(f"{p} plan economy", str(q["Econ"]), per(given, sent, 6), 2)
            else:
                look.text(f"{p} plan average", str(q["Avg"]), per(given, wk), 1)


@check("Boom or bust: the table", "pages", "/api/analytics")
def boom(look, got):
    if look.path != "/api/analytics" or got.get("tab") != "Boom or bust" or not (got.get("boom_table") or {}).get("rows") or len(got.get("ticked") or []) != 1:
        return
    tb, sec = got["boom_table"], got["ticked"][0]
    ins = defaultdict(list)
    for m in look.t.pick(section=sec):
        for i in m.inns:
            for x in i.bat:
                if x.batted:
                    ins[x.player].append(x)
    for r in tb["rows"]:
        q = dict(zip(tb["cols"], r))
        g = ins[q["Player"]]
        runs = [x.runs for x in g]
        mean = sum(runs) / len(runs) if runs else None
        look.eq(f"{q['Player']} innings", int(num(q["Inns"])), len(g))
        look.text(f"{q['Player']} an innings", str(q["Runs per inns"]), mean, 1)
        for c in tb["cols"]:
            if c.startswith("Under "):
                look.text(f"{q['Player']} {c}", str(q[c]), per(sum(x.out and x.runs < int(c[6:]) for x in g), len(g), 100), 0, "%")
            elif re.fullmatch(r"\d+\+", c):
                look.text(f"{q['Player']} {c}", str(q[c]), per(sum(v >= int(c[:-1]) for v in runs), len(g), 100), 0, "%")
        if mean and len(runs) > 1:
            sd = math.sqrt(sum((v - mean) ** 2 for v in runs) / len(runs))
            look.text(f"{q['Player']} spread", str(q["Spread"]), sd / mean, 2)


@check("Player of the Series: every row", "pages", "/api/stories")
def of_the_series(look, got):
    if look.path != "/api/stories" or got.get("tab") != "Player of the Series" or not (got.get("series") or {}).get("rows"):
        return
    x = look.t.career.matches
    sid = {i: s for i, s in zip(x.match_id, x.series_id) if s}
    by = defaultdict(list)
    secs = set(got["ticked"])
    for m in look.t.matches:
        if m.section in secs and m.id in sid:
            by[sid[m.id]].append(m)
    at = defaultdict(list)
    for g in by.values():
        g = by_day(g)
        at[f"{g[0].date:%b %Y}", g[0].home, g[0].away].append(g)
        at[f"{g[0].date:%b %Y}", g[0].away, g[0].home].append(g)
    for r in got["series"]["rows"]:
        q = dict(zip(got["series"]["cols"], r))
        a, _, b = q["Series"].partition(" v ")
        runs = wk = None
        ok = False
        for g in at[q["Started"], a, b]:
            if "Competition" in q and g[0].section != q["Competition"]:
                continue
            runs = sum(z.runs for m in g for i in m.inns if i.team == q["For"] for z in i.bat if z.player == q["Player"] and z.batted)
            wk = sum(w.wkts for m in g for i in m.inns for w in i.bowl if w.team == q["For"] and w.player == q["Player"])
            ok |= (q["Runs"] in ("–", None) or num(q["Runs"]) == runs) and (q["Wkts"] in ("–", None) or num(q["Wkts"]) == wk)
        look.eq(f"{q['Started']} {q['Series']} {q['Player']}", ok, True)


@check("Matches: the record at the top, and what stands on a filtered page", "pages", "/api/matches")
def top_line(look, got):
    s = (got.get("scores") or {}).get("summary")
    if look.path != "/api/matches" or not s or not got.get("team") or got["team"] == "All teams":
        return
    c = Counter(r["outcome"] for r in got["scores"]["results"])
    if len(got["scores"]["results"]) == s.get("played"):
        look.eq("the record", (s["won"], s["lost"], s["drawn"]), (c["W"], c["L"], c["D"]))


@check("Hall: batting duos, and stands of every size", "pages", "/api/hall")
def duos(look, got):
    if not on_page(look, got, "/api/hall", "Batting duos") or not (got.get("table") or {}).get("rows"):
        return
    pairs = defaultdict(list)
    for m in look.games(got):
        for i in m.inns:
            if got.get("team") in (None, "", "All teams", i.team):
                for (k, r, open_), w in zip(stands_of(i), together(i)):
                    if w:
                        pairs[frozenset(w), i.team].append((r, open_))
    for r in got["table"]["rows"]:
        q = dict(zip(got["table"]["cols"], r))
        who = frozenset(two_of(str(q.get("Pair") or r[0])))
        g = pairs.get((who, q.get("Team"))) or [x for (p, _), v in pairs.items() if p == who for x in v]
        look.eq(f"{r[0]} stands and runs", (int(num(q["Stands"])), int(num(q["Runs"]))), (len(g), sum(a for a, _ in g)))
        look.text(f"{r[0]} average", str(q["Avg"]), per(sum(a for a, _ in g), sum(not o for _, o in g)), 2)
        look.eq(f"{r[0]} best and big ones", tuple(int(num(q[c])) for c in ("Best", "50+", "100+")), (max(a for a, _ in g) if g else 0, sum(a >= 50 for a, _ in g), sum(a >= 100 for a, _ in g)))

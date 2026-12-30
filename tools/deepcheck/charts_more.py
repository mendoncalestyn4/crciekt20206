"""charts_more.py: Honours, the Hall's inductions, Rivalries and the pages the random clicks had never seen counted (reach.txt, 25 December), worked out from the cards by the rules the pages state."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import check, on_top, per
from charts_comps import games_in, points_by, standing, super_
from charts_leaders import day
from charts_stories import rows
from charts_story import team_in
from truth import award

INTERNATIONAL = {"Tests", "ODIs", "T20Is"}
HALL = {"t20": (1500, 75, 10), "one": (2500, 100, None), "multi": (4000, 150, None)}


def bilateral(m) -> bool:
    return "bilateral" in str(m.event) or "World XI" in str(m.event) or "Tour" in str(m.event)


def totals(ms) -> tuple[Counter, dict]:
    """Everybody's runs, and wickets with what they cost, in these matches."""
    runs, w = Counter(), defaultdict(lambda: [0, 0])
    for m in ms:
        for x in m.inns:
            for b in x.bat:
                runs[b.player] += b.runs if b.batted else 0
            for z in x.bowl:
                if z.balls:
                    w[z.player][0] += z.wkts
                    w[z.player][1] += z.runs
    return runs, w


def champion(t, event: str, season: str):
    """(who won it, who came second, how) from the cards; None while it isn't decided."""
    if not hasattr(t, "_events"):
        t._events = defaultdict(list)
        for m in t.matches:
            t._events[m.event].append(m)
    ms = [m for m in t._events[event] if m.season == season]
    final = [m for m in ms if m.stage == "Final"]
    if len(final) == 1:
        f = final[0]
        win = f.winner if f.how == "win" else f.tiebreak
        if win:
            return win, f.other(win), "won the final"
        return (f"{f.home} and {f.away}", "", "final drawn: title shared") if f.format == "Test" and f.how in ("draw", "tie") else None
    if final or any(m.knockout for m in t._events[event]):
        return None
    from ccstats import tables as T
    got = T.league_tables(t.career, [m.id for m in ms])          # (only for the words of its rule: how many points a win is worth)
    if len(got) != 1:
        return None
    order = standing(ms, {x for m in ms for x in m.teams}, points_by(got[0][2]), ms[0].kind != "multi", False)
    return (order[0], order[1], "") if len(order) > 1 else None


@check("the honours board and the cabinets", "pages", "/api/honours")
def honours(look, got):
    if look.path != "/api/honours" or got.get("none"):
        return
    t = look.t
    ticked = got["ticked"]
    here = {(m.event, m.season) for m in t.matches if m.event in ticked}
    won = {k: c for k in here if (c := champion(t, *k))}
    if got["tab"] == "Honours board":
        for b in got["boards"]:
            ev = b["title"]
            look.eq(f"{ev}: every season with a champion", sorted(r["Season"] for r in rows(b)), sorted(s for e, s in won if e == ev))
            for r in rows(b):
                if (ev, r["Season"]) not in won:
                    continue
                who, second, how = won[ev, r["Season"]]
                at = f"{ev} {r['Season']}"
                look.eq(f"{at} champions", r["Champions"], who)
                look.eq(f"{at} runners-up", r["Runners-up"], second)
                if how:
                    look.eq(f"{at} how", r["How"], how)
                ms = [m for m in t.matches if m.event == ev and m.season == r["Season"]]
                runs, w = totals(ms)
                q = re.match(r"(.+) \((\d+)\)$", re.sub(r"(?<=\d),(?=\d)", "", r["Most runs"]))
                top = max(runs.values(), default=0)
                look.eq(f"{at} most runs", int(q[2]) if q else r["Most runs"], top if q else "")
                look.eq(f"{at} most runs, everybody level", q[1] if q else "", on_top(p for p, v in runs.items() if v == top) if q else "")
                q = re.match(r"(.+) \((\d+)\)$", r["Most wickets"])
                best = min(((-a, b_ / a) for a, b_ in w.values() if a), default=None)
                look.eq(f"{at} most wickets", (q[1], int(q[2])) if q else r["Most wickets"], (on_top(p for p, (a, b_) in w.items() if a and (-a, b_ / a) == best), -best[0]) if best else "")
                f = [m for m in ms if m.stage == "Final"]
                a = award(f[0]) if f else None
                look.eq(f"{at} player of the final", r["Player of the final"], a[1] if a else "")
    elif got.get("cabinet"):
        n, what = Counter(), defaultdict(list)
        latest = {e: max(s for x, s in here if x == e) for e in ticked}
        for (e, s), (who, _, how) in won.items():
            if not how and s == latest[e]:
                full = [r for r in rows(got["cabinet"]) if f"{e} {s}" in r["Won"]]
                if not full:                 # (a league still being played has a leader and no champion)
                    continue
            for x in who.split(" and ") if "shared" in how else [who]:
                n[x] += 1
                what[x].append(f"{e} {s}" + (" (shared)" if "shared" in how else ""))
        look.eq("every side with a title", {r["Team"]: r["Titles"] for r in rows(got["cabinet"])}, dict(n))
        for r in rows(got["cabinet"]):
            look.eq(f"{r['Team']}: which", sorted(r["Won"].split(", ")), sorted(what[r["Team"]]))


@check("the Hall: inductions, plaques and who is next", "pages", "/api/hall")
def inducted(look, got):
    if look.path != "/api/hall" or got.get("tab") != "Inductions" or not got.get("ticked"):
        return
    t = look.t
    want, now = {}, {}
    for sec in got["ticked"]:
        ms = list(t.pick(section=sec))
        if not ms:
            continue
        need = HALL[ms[0].kind]
        have = defaultdict(lambda: [0, 0, 0, 0])
        for m in ms:
            if m.no_ball():
                continue
            a = award(m)
            mine = defaultdict(lambda: [0, 0])
            for x in m.inns:
                for b in x.bat:
                    mine[b.player][0] += b.runs if b.batted else 0
                for z in x.bowl:
                    mine[z.player][1] += z.wkts
            for p in mine:
                h = have[p]
                h[0], h[1], h[2], h[3] = h[0] + mine[p][0], h[1] + mine[p][1], h[2] + (a is not None and a[1] == p), h[3] + 1
                if (sec, p) not in want and (h[0] >= need[0] or h[1] >= need[1] or need[2] and h[2] >= need[2] or h[0] >= 1000 and h[1] >= 50):
                    want[sec, p] = m
        now.update({(sec, p): (h, need) for p, h in have.items()})
    several = len(got["ticked"]) > 1
    key = lambda x: (x["section"] if several else got["ticked"][0], x["player"])      # noqa: E731
    seen = {key(x): x for x in got["plaques"]}
    if len(got["plaques"]) < 90:
        look.eq("everybody who's in", sorted(seen), sorted(want))
    else:
        look.eq("how many are in", int(re.search(r"newest of (\d+)", got["rule"])[1]) if "newest of" in got["rule"] else len(seen), len(want))
    for k, x in seen.items():
        if k not in want:
            continue
        h = now[k][0]
        look.eq(f"{k} went in with", (x["id"], x["date"]), (want[k].id, day(want[k].date)))
        q = x["figures"]
        look.eq(f"{k} matches", int(q.split(" match")[0].replace(",", "")), h[3])
        for i, pat in ((0, r"([\d,]+) runs?"), (1, r"([\d,]+) wickets?"), (2, r"(\d+) Player of the Match")):
            g = re.search(pat, q)
            if g:
                look.eq(f"{k} {pat[-8:]}", int(g[1].replace(",", "")), h[i])
        ms = [m for m in t.pick(section=k[0]) if team_in(m, k[1])]
        best = sorted(((b.runs, not b.out) for m in ms for z in m.inns for b in z.bat if b.player == k[1] and b.batted), reverse=True)[:3]
        spells = sorted(((-z.wkts, z.runs) for m in ms for y in m.inns for z in y.bowl if z.player == k[1] and z.balls))[:2]
        said = [y["what"].split(" v ")[0] for y in x["moments"]]
        look.eq(f"{k} plaque", sorted(said), sorted([f"{a}{'*' if b else ''}" for a, b in best if a] + [f"{-a}/{b}" for a, b in spells if a]))
    left = []
    for k, (h, need) in now.items():
        if k not in want:
            left.append((max(h[0] / need[0], h[1] / need[1], h[2] / need[2] if need[2] else 0, min(h[0] / 1000, h[1] / 50)), k))
    left.sort(key=lambda x: (-x[0], x[1][1]))
    nxt = got.get("next") or []
    look.eq("how near the next ones are", [r["share"] for r in nxt[:8]], [round(v * 100) for v, _ in left[:len(nxt[:8])]], by=1)
    for r in nxt:
        k = key(r)
        h, need = now[k]
        a = [f"{need[0] - h[0]:,} runs", f"{need[1] - h[1]:,} wickets", f"{(need[2] or 0) - h[2]} Player of the Match awards"]
        first = r["needs"].split(" (for")[0].split(" and ")[0]
        both = "(for" in r["needs"]
        want_ = {f"{1000 - h[0]:,} runs", f"{50 - h[1]:,} wickets"} if both else set(a)
        ok = lambda v: re.sub(r"^1 (run|wicket|Player of the Match award)s$", r"1 \1", v)      # noqa: E731
        look.eq(f"{k} needs", first in {ok(v) for v in want_}, True)


@check("Rivalries: every pair, their runs and who made them", "pages", "/api/rivalries")
def rivalries(look, got):
    if look.path != "/api/rivalries" or got.get("none") or not got.get("table"):
        return
    t = look.t
    ms = look.games(got)
    pairs = defaultdict(list)
    for m in ms:
        pairs[tuple(sorted(m.teams))].append(m)

    def runs(g, a, b):
        now, best = ["", 0], ("", 0, None, None)
        start = None
        for m in g:
            if m.how == "no result":
                continue
            if m.how != "win":
                now = ["", 0]
                continue
            if m.winner == now[0]:
                now[1] += 1
            else:
                now, start = [m.winner, 1], m.date
            if now[1] > best[1]:
                best = (now[0], now[1], start, m.date)
        return now, best
    look.eq("how many pairs have met", len(got["pairs"]), len(pairs))
    look.eq("the most often first", [r["Played"] for r in rows(got["table"])], sorted((len(g) for g in pairs.values()), reverse=True)[:len(got["table"]["rows"])])
    for r in rows(got["table"]):
        a, b = r["Rivalry"].split(" v ") if r["Rivalry"].count(" v ") == 1 else (None, None)
        g = pairs.get((a, b))
        if not g:
            look.eq(f"{r['Rivalry']} is a pair", False, True)
            continue
        wa, wb = sum(m.winner == a for m in g), sum(m.winner == b for m in g)
        look.eq(f"{a} v {b} won", r["Won"], f"{wa} – {wb}" + (f" ({len(g) - wa - wb} other)" if len(g) > wa + wb else ""))
        look.eq(f"{a} v {b} last five", r["Last 5 (oldest first)"], " ".join("◀" if m.winner == a else "▶" if m.winner == b else "·" for m in g[-5:]))
        now, best = runs(g, a, b)
        say = lambda x: f"{x[0]} {x[1]}" if x[1] else "–"      # noqa: E731
        look.eq(f"{a} v {b} now", r["Run now"], say(now))
        look.eq(f"{a} v {b} longest", r["Longest run"], say(best))
        look.eq(f"{a} v {b} last met", r["Last met"], day(max(m.date for m in g)))
    a, b = got["pick"].split("|")
    g = pairs[a, b]
    c = got["close"]
    if c.get("meetings"):
        look.eq("their meetings", sorted(c["meetings"]["links"]), sorted(m.id for m in g))
    runs_, w = totals(g)
    if c.get("runs"):
        look.eq("most runs between them", [r["runs"] for r in c["runs"]["rows"]], sorted(runs_.values(), reverse=True)[:len(c["runs"]["rows"])])
        for r in c["runs"]["rows"]:
            v = [z for m in g for x in m.inns for z in x.bat if z.player == r["player"] and z.batted]
            q = re.match(r"(\d+) innings · (?:average (\S+)|never out)", r["note"])
            look.eq(f"{r['player']} runs between them", (r["runs"], int(q[1])), (sum(z.runs for z in v), len(v)))
            look.text(f"{r['player']} average between them", q[2] or "–", per(sum(z.runs for z in v), sum(z.out for z in v)), 1)
        q = re.search(r", (\d+)% of the ([\d,]+) scored", c["runs"]["shows"])
        every = sum(runs_.values())
        look.eq("all their runs", int(q[2].replace(",", "")), every)
        look.text("the first one's share", q[1], per(c["runs"]["rows"][0]["runs"], every, 100), 0)
    if c.get("wickets"):
        look.eq("most wickets between them", [r["wickets"] for r in c["wickets"]["rows"]], sorted((v[0] for v in w.values()), reverse=True)[:len(c["wickets"]["rows"])])
        for r in c["wickets"]["rows"]:
            v = [z for m in g for x in m.inns for z in x.bowl if z.player == r["player"] and z.balls]
            q = re.match(r"average (\S+) · ([\d,]+) balls?", r["note"])
            look.eq(f"{r['player']} wickets between them", (r["wickets"], int(q[2].replace(",", ""))), (sum(z.wkts for z in v), sum(z.balls for z in v)))
            look.text(f"{r['player']} bowling average between them", q[1], per(sum(z.runs for z in v), sum(z.wkts for z in v)), 1)


BIG = {"t20": 50, "one": 50, "multi": 100}


def badges_of(t, sec: str) -> Counter:
    """Every badge earned in a competition: {(badge, match, player, what it says): how many}."""
    from charts_players import innings, spells
    kept = t.__dict__.setdefault("_badges", {})
    if sec in kept:
        return kept[sec]
    out: Counter = Counter()
    ms = sorted(t.pick(section=sec), key=lambda m: (m.date, m.id))
    bat, ball = defaultdict(list), defaultdict(list)
    for i in innings(t)[0][sec]:
        bat[i.m.id, i.p].append(i)
    for w, m, x in spells(t)[0][sec]:
        if w.balls:
            ball[m.id, w.player].append((w, x))
    said = lambda i: f"{i.runs}{'' if i.out else '*'}"      # noqa: E731
    for (mid, p), v in bat.items():
        m, kind = v[0].m, v[0].kind
        for i in v:
            if kind == "t20":
                full = f"{said(i)} ({i.balls})"
                out["Fifty off 20 balls or fewer", mid, p, full] += i.runs >= 50 and i.balls <= 20
                out["T20 hundred", mid, p, full] += i.runs >= 100
                out["Hundred at a strike rate of 200+", mid, p, full] += i.runs >= 100 and i.balls <= 50
            if kind == "one":
                out["150 in a one-day game", mid, p, said(i)] += i.runs >= 150
                out["One-day double hundred", mid, p, said(i)] += i.runs >= 200
            if kind == "multi":
                out["Double hundred", mid, p, said(i)] += i.runs >= 200
                out["Triple hundred", mid, p, said(i)] += i.runs >= 300
            if kind != "t20" and i.pos <= 2 and not i.out and i.x.all_out:
                out["Carried the bat", mid, p, f"{i.runs}* of {i.x.runs}"] += 1
            if m.stage == "Final" and i.runs >= 100:
                out["Hundred in a final", mid, p, said(i)] += 1
        if kind == "multi" and len(v) >= 2:
            out["Hundred in both innings", mid, p, " & ".join(str(i.runs) for i in v)] += sum(i.runs >= 100 for i in v) >= 2
            out["Pair", mid, p, "0 & 0"] += sum(i.runs == 0 and bool(i.out) for i in v) >= 2
        if any(i.runs >= 100 for i in v) and any(w.wkts >= 5 for w, _ in ball.get((mid, p), [])):
            out["Hundred and five-for in the same match", mid, p, ""] += 1
    for (mid, p), v in ball.items():
        kind = t.by_id[mid].kind
        for w, _ in v:
            name, bar = {"t20": ("5-for in a T20", 5), "one": ("One-day five-for", 5), "multi": ("Seven in an innings", 7)}[kind]
            out[name, mid, p, f"{w.wkts}/{w.runs}"] += w.wkts >= bar
        if kind == "multi":
            out["Ten in a match", mid, p, f"{sum(w.wkts for w, _ in v)}/{sum(w.runs for w, _ in v)}"] += sum(w.wkts for w, _ in v) >= 10
            out["Five-for in both innings", mid, p, " & ".join(f"{w.wkts}/{w.runs}" for w, _ in v)] += sum(w.wkts >= 5 for w, _ in v) >= 2
    # a debut: their first match for a side here, when the side had played on three days or more before it
    met, days = set(), defaultdict(list)
    for m in ms:
        for side in m.teams:
            here = {b.player for x in m.inns if x.team == side for b in x.bat} | {w.player for x in m.inns if x.opp == side for w in x.bowl}
            for p in here - {q for s, q in met if s == side}:
                met.add((side, p))
                v = [i for i in bat.get((m.id, p), []) if i.runs >= 100 and i.team == side]
                if v and sum(d < m.date for d in days[side]) >= 3:
                    out["Hundred on debut", m.id, p, said(max(v, key=lambda i: (i.runs, -i.x.no)))] += 1
            if here:
                days[side].append(m.date)
        if m.stage == "Final" and (a := award(m)):
            out["Player of the Match in a final", m.id, a[1], ""] += 1
    runs: Counter = Counter()
    bar = BIG[ms[0].kind] if ms else 50
    for m in ms:
        for x in m.inns:
            for b in x.bat:
                if b.batted:
                    runs[b.player] = runs[b.player] + 1 if b.runs >= bar else 0
                    if runs[b.player] == 3:
                        out[f"Three {bar}s in a row", m.id, b.player, sec] += 1
    kept[sec] = Counter({k: v for k, v in out.items() if v > 0})
    return kept[sec]


@check("Stories: the badges", "pages", "/api/stories")
def badges(look, got):
    if look.path != "/api/stories" or got.get("tab") != "Badges" or not got.get("ticked"):
        return
    t = look.t
    want: Counter = Counter()
    for sec in got["ticked"]:
        want += badges_of(t, sec)
    n: Counter = Counter()
    for (badge, *_), v in want.items():
        n[badge] += v
    page = {r["Badge"]: r["Times"] for r in rows(got.get("common"))}
    look.eq("how many of each", {k: v for k, v in page.items() if n[k] != v}, {k: v for k, v in n.items() if page.get(k) != v})
    b = got.get("badges")
    if not b:
        return look.eq("no badge", sum(n.values()), 0)
    of = Counter((k[0], k[1], k[2]) for k, v in want.items() for _ in range(v))
    words = {k for k in want}
    for r, mid in zip(rows(b), b["links"]):
        badge = r["Badge"].split(" ", 1)[1]
        look.eq(f"{badge} {r['Player']} {r['Match']}", (badge, mid, r["Player"]) in of and r["Match"] == day(t.by_id[mid].date), True)
        what = r.get("", "")
        if badge == "Player of the Match in a final":            # (what they did in it, as every match's line says it)
            from charts_shapes import did_fits, side_did
            m = t.by_id[mid]
            look.eq(f"{badge} {r['Player']} what they did", any(k[:3] == (badge, mid, r["Player"]) for k in words) and any(did_fits(str(what), side_did(m, x, r["Player"])) for x in m.teams), True)
            continue
        look.eq(f"{badge} {r['Player']} what it was", any(k[:3] == (badge, mid, r["Player"]) and sorted(k[3].split(" & ")) == sorted(str(what).split(" & ")) for k in words), True)
    look.eq("the newest first", [r["Match"] for r in rows(b)], [day(d) for d in sorted((t.by_id[k[1]].date for k, v in want.items() for _ in range(v)), reverse=True)[:len(rows(b))]])


@check("Stories: a batter and a bowler", "pages", "/api/stories")
def duel(look, got):
    if look.path != "/api/stories" or got.get("tab") != "Batter v bowler" or not got.get("ticked"):
        return
    t, bat, ball = look.t, got.get("batter"), got.get("bowler")
    met = defaultdict(list)
    from charts_players import beaten_by
    innings = beaten_by
    for sec in got["ticked"]:
        for i in (innings(t)[1].get(bat, []) if bat else innings(t)[0][sec]):
            if i.section != sec:
                continue
            for w in i.x.bowl:
                if w.balls and (not ball or w.player == ball):
                    met[w.player if bat else i.p].append((i, w))
    outs = lambda v: sum(bool(i.out) and i.by == w.player for i, w in v)      # noqa: E731
    if bat and ball:
        v = met.get(ball, [])
        if got.get("both_none"):
            return look.eq("they have never met", len(v), 0)
        k = {x["k"]: x["v"] for x in got["kpis"]}
        look.eq("innings met", int(k["Innings met"]), len(v))
        look.eq("got them out", int(k[f"{ball.split()[-1]} got them out"]), outs(v))
        look.eq("runs in those innings", int(k["Batter's runs in those innings"]), sum(i.runs for i, _ in v))
        look.text("average", k["Average v this bowler"], per(sum(i.runs for i, w in v if i.out and i.by == ball), outs(v)), 1)
        look.eq("the scores", [r["Batter's score"] for r in rows(got["meetings"])], [f"{i.runs}{'' if i.out else '*'} ({i.balls})" for i, _ in sorted(v, key=lambda z: z[0].m.date)])
    elif (bat or ball) and got.get("one"):
        for r in rows(got["one"]):
            who = r[got["one"]["cols"][0]]
            v = met.get(who, [])
            look.eq(f"{who} met", (r["Innings met"], r["Got out" if bat else "Got them out"], r["Batter's runs in those innings"]), (len(v), outs(v), sum(i.runs for i, _ in v)))
        look.eq("most often first", [r["Got out" if bat else "Got them out"] for r in rows(got["one"])], sorted((outs(v) for v in met.values()), reverse=True)[:len(rows(got["one"]))])


@check("Insights: the breakouts", "pages", "/api/insights")
def breakouts(look, got):
    if look.path != "/api/insights" or got.get("tab") != "Breakout players" or not got.get("parts") or len(got["ticked"]) > 1:
        return
    from charts_players import innings, spells
    from charts_statby import added, mode_kind
    from charts_story import job_table
    t, sec, year = look.t.of or look.t, got["ticked"][0], got["season"]
    job = job_table(t, sec)
    for part, bat in zip(got["parts"], (True, False)):
        now, was = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0])
        every = [(i, i.m, i.x, i.team, i.opp, i.p) for i in innings(t)[0][sec]] if bat else [(w, m, x, w.team, w.opp, w.player) for w, m, x in spells(t)[0][sec]]
        for s in {r[1].season for r in every}:
            if s > year:
                continue
            own = [r for r in every if r[1].season == s]
            v = added(own, own, mode_kind([m for m in t.pick(section=sec) if m.season == s]), bat)
            for r in own:
                if bat or r[0].balls:
                    (now if s == year else was)[r[-1]][1] += 1
            for p, x in v.items():
                (now if s == year else was)[p][0] += x
        jump = {p: now[p][0] / now[p][1] - was[p][0] / was[p][1] for p in now if p in was and min(now[p][1], was[p][1]) >= got["min"] and job.get(p) in ("both", "bat" if bat else "bowl")}
        up = sorted((v for v in jump.values() if v > 0), reverse=True)
        look.eq(f"{part['title']}: how much", [r["value"] for r in part.get("rows", [])], [round(v, 2) for v in up[:10]]) if [r["value"] for r in part.get("rows", [])] != [round(v, 2) for v in up[:10]] and max((abs(a - b) for a, b in zip([r["value"] for r in part.get("rows", [])], up)), default=1) > 0.0101 and len(up) == len(set(round(v, 2) for v in up)) else None
        for r in part.get("rows", []):
            p = r["label"]
            q = re.search(r": (\S+) \((\d+) inns\) · before: (\S+) \((\d+) inns\)", r["note"])
            look.eq(f"{p} rise", r["value"], jump.get(p), by=0.0051)
            look.eq(f"{p} innings", (int(q[2]), int(q[4])), (now[p][1], was[p][1]))
            look.text(f"{p} now", q[1], now[p][0] / now[p][1], 1)
            look.text(f"{p} before", q[3], was[p][0] / was[p][1], 1)


def elevens(t, team: str, sec: str) -> list:
    """[(match, everybody on the side's batting list)] in the order played; a match the side's list isn't on the card of is left out."""
    out = []
    for m in sorted(t.pick(section=sec, team=team), key=lambda m: (m.date, m.id)):
        xi = {b.player for x in m.inns if x.team == team for b in x.bat}
        if xi and not m.no_ball():          # (nobody plays in a match without a ball)
            out.append((m, xi))
    return out


def did_in(m, team: str) -> tuple[dict, dict, dict]:
    """({player: their best innings}, {player: wickets in the match}, {player: every innings batted}) for a side's players in a match; the wickets only of those who bowled."""
    best, w, each = {}, {}, defaultdict(list)
    for x in m.inns:
        for b in x.bat:
            if x.team == team:
                best[b.player] = max(best.get(b.player, 0), b.runs if b.batted else 0)
                if b.batted:
                    each[b.player].append(b)
        for z in x.bowl:
            if x.opp == team:
                w[z.player] = w.get(z.player, 0) + z.wkts
    return best, w, each


@check("My team: the selection review", "pages", "/api/selection")
def selection(look, got):
    if look.path != "/api/selection" or not got.get("sections"):
        return
    t, team = look.t, got["team"]
    for s in got["sections"]:
        sec = s["section"]
        xis = elevens(t, team, sec)
        look.eq(f"{sec} matches", s["matches"], len(xis))
        if len(xis) < 2:
            continue
        kind = xis[0][0].kind
        good, wk, poor = (40 if kind == "t20" else 50), (5 if kind == "multi" else 4), (10 if kind == "t20" else 15)
        dropped, kept = [], []
        for (m, xi), (n, nxt) in zip(xis, xis[1:]):
            best, w, _ = did_in(m, team)
            for p in xi - nxt:
                a, b = best.get(p, 0) >= good, w.get(p, 0) >= wk
                if a or b:
                    dropped.append((m.date, p, f"{best[p]} runs and {w[p]} wickets" if a and b else f"{best[p]} runs" if a else f"{w[p]} wickets", m.id, n.id))
        low, dry, scores = Counter(), Counter(), defaultdict(list)
        for k, (m, xi) in enumerate(xis):
            _, w, each = did_in(m, team)
            nxt = xis[k + 1] if k + 1 < len(xis) else None
            for p, v in each.items():
                for b in v:
                    if b.runs < poor and not b.out:                  # (a small score unbeaten is no failure, and ends no poor run either)
                        continue
                    scores[p].append(b.runs)
                    low[p] = low[p] + 1 if b.runs < poor else 0
                    if low[p] == 5 and nxt and p in nxt[1]:
                        kept.append((m.date, p, f"out 5 times in a row for under {poor} ({', '.join(map(str, scores[p][-5:]))})", m.id, nxt[0].id))
            for p, v in w.items():
                dry[p] = 0 if v else dry[p] + 1
                if dry[p] == 5 and nxt and p in nxt[1]:
                    kept.append((m.date, p, "5 bowling matches in a row without a wicket", m.id, nxt[0].id))
        for name, mine in (("dropped", dropped), ("kept", kept)):
            look.eq(f"{sec} {name}: how many", len(s[name]) + s[f"more_{name}"], len(mine))
            look.eq(f"{sec} {name}: the newest", [x["date"][:10] for x in s[name]], [f"{d:%Y-%m-%d}" for d in sorted((x[0] for x in mine), reverse=True)[:12]])
            have = {x[1:] for x in mine}
            for x in s[name]:
                look.eq(f"{sec} {name} {x['player']}", (x["player"], x["did"], x["id"], x["next_id"]) in have, True)
        new = lambda v: sum(len(b[1] - a[1]) for a, b in zip(v, v[1:])) / (len(v) - 1) if len(v) > 1 else None      # noqa: E731
        others = [c for o in {q for m in t.pick(section=sec) for q in m.teams} - {team} if (c := new(elevens(t, o, sec))) is not None]
        q = re.search(r"bring in (\S+) new players? a match on average here(?:; the other teams (\S+?))?(?:[.:])(?:$| )", s["changes"])
        look.text(f"{sec} changes a match", q[1], new(xis), 1)
        if others:
            look.text(f"{sec} the others'", q[2], sum(others) / len(others), 1)
        for r in s["recalls"]:
            at = next(k for k, (m, _) in enumerate(xis) if m.id == r["id"])
            was = max((k for k in range(at) if r["player"] in xis[k][1]), default=-1)
            look.eq(f"{sec} {r['player']} missed", r["missed"], at - was - 1)


@check("Planner: who goes through", "pages", "/api/planner")
def through(look, got):
    q = ((got.get("body") or {}).get("qualification") or {}) if look.path == "/api/planner" else {}
    if not q.get("table"):
        return
    t = look.t
    if not hasattr(t, "_events"):
        champion(t, "", "")
    ev, season = q["event"].rsplit(" ", 1)
    ms = [m for m in t._events[ev] if m.season == season and not m.knockout]
    from ccstats import tables as T
    rule = T.league_tables(t.career, [m.id for m in ms])[0][2]
    pts, g, places = points_by(rule), q["games"], q["places"]
    if pts is None:
        return look.eq("a table without points", rule != "", True)
    win = int(re.search(r"(\d+) points? for a win", rule)[1])
    r = rows(q["table"])
    teams = [x["Team"] for x in r]
    # (a tournament's second stage has a table of its own: the Super Eight's games alone, a Super Six's with those brought along)
    own, along = games_in(ms, next((m.stage for m in ms if super_(m.stage)), ""), teams)
    league = ms
    plate = False
    brought, ms = {m.id for m in along}, sorted(own + along, key=lambda m: (m.date, m.id))
    if len(teams) == 6 and ev in ("Ranji Trophy", "Vijay Hazare Trophy", "Syed Mushtaq Ali Trophy"):       # (India's smaller plate group plays fewer: once every group is whole, or by its final)
        met: dict = {}
        for m in league:
            one = met.get(m.home, {m.home}) | met.get(m.away, {m.away})
            met.update(dict.fromkeys(one, one))
        last = [m for m in t._events[ev] if m.season == season and m.stage == "Plate Final"]
        if sorted(len(x) for x in {frozenset(v) for v in met.values()}) == [6, 8, 8, 8, 8] or last and set(last[0].teams) <= set(teams):
            g, plate = 5, True
    mine = {x: [m for m in ms if x in m.teams] for x in teams}
    have = {x: sum(pts(m, x) for m in mine[x]) for x in teams}
    num = lambda v: float(str(v).replace(",", ""))      # noqa: E731
    look.eq("the order", teams, standing(ms, set(teams), pts, ms[0].kind != "multi", False, brought))
    # (a season with its knockouts begun, or the next one, has nothing left to play; who is in the knockouts went through, whatever the cards that are here add up to)
    ko = [m for m in t._events[ev] if m.season == season and m.knockout and m.stage != "Plate Final"]
    done = any(m.knockout for m in t._events[ev] if m.season == season) or any(m.season > season for m in t._events[ev])
    into = {x for m in ko for x in m.teams}
    whole = len(into & set(teams)) >= min(places, len(teams)) or all(set(m.teams) <= set(teams) for m in league) and len(into) >= places          # (one of them may have no league game among the cards)
    into = into if places == q["default_places"] and into and whole and not plate else set()
    over = done or all(len(mine[x]) >= g for x in teams)
    cut = have[teams[places - 1]] / max(len(mine[teams[places - 1]]), 1) * g if len(teams) > places else None
    for k, x in enumerate(r):
        a = x["Team"]
        left = 0 if done else max(g - len(mine[a]), 0)
        look.eq(f"{a} so far", (x["#"], x["Played"], num(x["Points"]), x["Left"], num(x["Most possible"])), (k + 1, len(mine[a]), have[a], left, have[a] + left * win))
        rest = [b for b in teams if b != a]
        catch = sum(have[b] + max(g - len(mine[b]), 0) * win >= have[a] for b in rest)
        gone = sum(have[b] > have[a] + left * win for b in rest)
        want = ("Through" if (a in into if into else k < places) else "Out") if over else "Through" if len(teams) <= places or catch < places else "Out" if gone >= places else "Alive"
        look.eq(f"{a} state", x["Status"].split(" ")[1], want)
        if want == "Alive":
            need = max(cut - have[a], 0) / win
            need = int(need) + (need > int(need) + 1e-9)
            look.eq(f"{a} needs", x["Needs"], ("already on course" if left and not need else f"about {need} win{'s' if need != 1 else ''} from {left}" if need <= left else ("a win" if left == 1 else f"all {left} wins") + " and help from others") if left else "needs others to slip up")


@check("Scouting: who is struggling, and the ones suggested", "pages", "/api/scouting")
def scouting(look, got):
    if look.path != "/api/scouting" or not got.get("sections"):
        return
    t = look.t
    for s in got["sections"]:
        for a in s.get("advice") or []:
            look.eq(f"{s['section']} {a.get('player')} is in the career", any(team_in(m, a["player"]) for m in t.matches), True) if a.get("player") else None


@check("Insights: the captain's handbook", "pages", "/api/insights")
def handbook(look, got):
    if look.path != "/api/insights" or got.get("tab") != "The captain's handbook" or not got.get("handbook"):
        return
    from charts_statby import mode_kind
    t, sec = look.t.of or look.t, got["ticked"][0]
    ms = list(t.pick(section=sec))
    kind = mode_kind(ms)
    look.eq("how many matches", got["handbook"]["matches"], len(ms))
    done = [m for m in ms if m.how in ("win", "draw")]
    r = {x["key"]: x for x in got["handbook"]["rules"]}
    said = lambda k, a, n: look.eq(f"{k}: out of", r[k]["n"], n) and (r[k]["need"] or look.eq(f"{k}: the share", f" {per(a, n, 100):.0f}%" in r[k]["say"] or abs(per(a, n, 100) % 1 - 0.5) < 1e-6, True))      # noqa: E731
    least, big = {"t20": 4, "one": 4, "multi": 5}[kind], {"t20": 50, "one": 100, "multi": 150}[kind]
    hauls = {(m.id, x.opp): m.winner == x.opp for m in done for x in m.inns for w in x.bowl if w.balls and w.wkts >= least}
    tons = {(m.id, x.team): m.winner == x.team for m in done for x in m.inns for b in x.bat if b.batted and b.runs >= big}
    said("haul", sum(hauls.values()), len(hauls))
    said("big", sum(tons.values()), len(tons))
    won = [m for m in ms if m.how == "win"]
    at_home = [m for m in won if not m.neutral]
    said("home", sum(m.winner == m.home for m in at_home), len(at_home))
    if "toss" in r:
        said("toss", sum(m.winner == m.inns[0].team for m in won if m.inns), len(won))
    if kind == "multi":
        def fo(games):
            on, off = [], []
            for m in games:
                i = [x for x in m.inns]
                if m.how not in ("win", "draw") or len(i) < 3 or i[0].team == i[1].team or i[0].runs - i[1].runs < (200 if m.format == "Test" else 150):
                    continue
                (on if i[2].team == i[1].team else off).append(m.side(i[0].team))
            return on, off
        on, off = fo(ms)
        if min(len(on), len(off)) < 10:
            on, off = fo([m for m in t.matches if m.kind == "multi"])
        x = r["follow-on"]
        if x["need"]:
            look.eq("follow-ons still too few", min(len(on), len(off)) < 10, True)
        else:
            look.eq("the follow-on", x["rows"], [["Made them follow on", len(on), on.count("W"), on.count("D"), on.count("L")], ["Batted again", len(off), off.count("W"), off.count("D"), off.count("L")]])


COST = {"t20": 5.6, "one": 8.8}
JOBS = [("Openers", {1, 2}), ("No. 3", {3}), ("Nos. 4–5", {4, 5}), ("Nos. 6–7", {6, 7}), ("The tail", {8, 9, 10, 11})]


def jobs_done(ms) -> tuple[dict, Counter]:
    """({(job, side): [runs, balls, out or wickets, innings, {player: [innings, runs, balls, out]}]}, {side: matches}) in these matches: a batting job by the place in the order, a bowling job by when they
    came on (the first two are the new ball, the third and fourth first change)."""
    out: dict = defaultdict(lambda: [0, 0, 0, 0, defaultdict(lambda: [0, 0, 0, 0])])

    def add(job, team, p, r, b, o):
        g = out[job, team]
        for i, v in enumerate((r, b, o, 1)):
            g[i] += v
        q = g[4][p]
        for i, v in enumerate((1, r, b, o)):
            q[i] += v
    played: Counter = Counter()
    for m in ms:
        for side in m.teams:
            played[side] += 1
        for x in m.inns:
            for b in x.bat:
                job = next((j for j, at in JOBS if b.pos in at), None)
                if b.batted and job:
                    add(job, x.team, b.player, b.runs, b.balls, bool(b.out))
            for k, w in enumerate([w for w in x.bowl if w.balls]):
                add("New ball" if k < 2 else "First change" if k < 4 else "The rest", x.opp, w.player, w.runs, w.balls, w.wkts)
    return out, played


@check("My team: the x-ray", "pages", "/api/xray")
def xray(look, got):
    if look.path != "/api/xray" or not got.get("rows"):
        return
    xray_of(look, got, look.q["team"])


@check("The x-ray where it stands on other pages", "pages teams", "")
def xray_elsewhere(look, got):
    b = (got.get("block") or {}).get("xray") if look.path == "/api/myteam" else ((got.get("page") or {}).get("body") or {}).get("xray") if look.path == "/api/team" else None
    team = got.get("team") if look.path == "/api/myteam" else (got.get("page") or {}).get("team")
    for x in b if isinstance(b, list) else [b] if b else []:
        if x.get("rows") and x.get("section") and x.get("shown") and team:
            xray_of(look, x, team)


def xray_of(look, got, team: str) -> None:
    """The jobs of a side in the seasons shown (`got`: rows, section, shown), whichever page has them."""
    t = look.t.of or look.t
    secs = [s for s in got["section"].split("|")]
    from charts import april
    of = april(t, frozenset(secs)) if len(secs) > 1 else None
    here_ = {sec: [m for m in t.pick(section=sec) if (of[m.id] if of else m.season) in got["shown"]] for sec in secs}
    secs = [s for s in secs if here_[s]]            # (seasons only one of them was played in: that one's own figures)
    parts, whole = [], []            # (who does a job: in everything ticked, a competition with too few sides to compare too)
    for sec in secs:
        ms = here_[sec]
        if ms:
            d, played = jobs_done(ms)
            whole.append(d)
            sides = {s for s, n in played.items() if n >= 8}
            if len(sides) < 4:
                sides = {s for s, n in played.items() if n >= 3}
            if len(sides) > 1:
                parts.append((ms, d, played, sides, sum(x.runs for m in ms for x in m.inns) / max(2 * len({m.id for m in ms if m.inns}), 1)))
    if not parts:
        return
    bat_jobs = [j for j, _ in JOBS]
    for r in got["rows"]:
        job, bat = r["job"], r["job"] in bat_jobs
        sign = 1 if bat else -1
        worth, ave, rate = defaultdict(float), defaultdict(lambda: [0.0, 0.0]), defaultdict(lambda: [0.0, 0.0])
        n: Counter = Counter()
        usual = (100.0, 100.0)
        for ms, d, played, sides, per_ in parts:
            here = {s: d[job, s] for s in sides if (job, s) in d}
            R, B, O = (sum(g[i] for g in here.values()) for i in (0, 1, 2))
            if not B or not O or len(parts) > 1 and not per_:
                continue
            usual = usual if len(secs) > 1 else (R / O, R / B * (100 if bat else 6))
            for s, (a, b, o, *_) in here.items():
                v = sign * (a - o * R / O if ms[0].kind == "multi" else (a - b * R / B) - (o - b * O / B) * COST[ms[0].kind])
                worth[s] += v / per_ * 100 if len(secs) > 1 else v
                n[s] += played[s]
                ave[s][0], ave[s][1] = ave[s][0] + a, ave[s][1] + (o * R / O if len(secs) > 1 else o)
                rate[s][0], rate[s][1] = rate[s][0] + a, rate[s][1] + (b * R / B if len(secs) > 1 else b)
        worth = {s: v / n[s] for s, v in worth.items()}
        of100, of_rate = 100 if len(secs) > 1 else 1, 100 if len(secs) > 1 or bat else 6
        a = {s: v[0] / v[1] * of100 for s, v in ave.items() if v[1]}
        q = {s: v[0] / v[1] * of_rate for s, v in rate.items() if v[1]}
        look.eq(f"{job} worth", r["worth"], worth.get(team), by=0.0051)
        look.eq(f"{job} the usual average", r["usual_average"], usual[0], by=0.0051)
        look.eq(f"{job} the usual rate", r["usual_rate"], usual[1], by=0.0051)
        look.eq(f"{job} place", (r["place"], r["of"]), (1 + sum(round(v, 6) > round(worth[team], 6) for v in worth.values()), len(worth)))
        look.eq(f"{job} average", r["average"], a.get(team), by=0.0051)
        look.eq(f"{job} average's place", r["average_place"], 1 + sum((round(v, 4) > round(a[team], 4)) if bat else (round(v, 4) < round(a[team], 4)) for v in a.values()) if team in a else None)
        if r["rate"] is not None:
            look.eq(f"{job} rate", r["rate"], q.get(team), by=0.0051)
            look.eq(f"{job} rate's place", r["rate_place"], 1 + sum((round(v, 4) > round(q[team], 4)) if bat else (round(v, 4) < round(q[team], 4)) for v in q.values()))
        look.eq(f"{job} every side", sorted(x["worth"] for x in r["dots"]), sorted(round(v, 2) for v in worth.values())) if len(secs) == 1 else None
        who = defaultdict(lambda: [0, 0, 0, 0])
        for d in whole:
            for p, v in (d[job, team][4] if (job, team) in d else {}).items():
                who[p] = [x + y for x, y in zip(who[p], v)]
        top = sorted(who.items(), key=lambda z: (-z[1][0], z[0]))[:3]
        look.eq(f"{job}: who", [(x["player"], x["innings"]) for x in r["who"]], [(p, v[0]) for p, v in top])
        for x in r["who"]:
            v = who[x["player"]]
            look.eq(f"{job} {x['player']}", x["average"], v[1] / v[3] if v[3] else None, by=0.0051)
            look.eq(f"{job} {x['player']} rate", x["rate"], v[1] / v[2] * (100 if bat else 6) if v[2] else None, by=0.0051)

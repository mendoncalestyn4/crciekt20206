"""The best of the best, counted again from the scorecards: the medal shelf (74A), what won a player their awards (74C), the runs table and the wickets table (78E), the podium (82E) and the
breakouts of the season (83B, 83D). The site's own are in server/winnerslook.py."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from charts import check, per
from charts_story import points, sides, team_in
from charts_whole import each_season
from ccstats import whatfor
from truth import award

LUCK = 1.64         # how many times luck's own size a change must be to be more than luck


def places(v: dict) -> dict:
    return {k: 1 + sum(x > y for x in v.values()) for k, y in v.items()}


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


@check("the medal shelf", "pages", "/api/hall")
def shelf(look, got):
    if look.path != "/api/hall" or got.get("tab") != "Player of the Match" or not got.get("shelf"):
        return
    games, s = look.games(got), got["shelf"]
    n, played = Counter(a[1] for a in map(award, games) if a), Counter(p for m in games for ps in sides(m).values() for p in ps)
    look.eq("how many have won one", s["of"], len(n))
    want = sorted(((v, v / played[p]) for p, v in n.items()), reverse=True)
    look.eq("the most first, and level ones by how often", [(r["awards"], r["matches"]) for r in s["rows"]], [(v, round(v / q)) for v, q in want[:len(s["rows"])]])
    for r in s["rows"]:
        p = r["player"]
        look.eq(p, (r["awards"], r["matches"], abs(r["rate"] - 100 * n[p] / played[p]) <= 0.5 + 1e-9), (n[p], played[p], True))
        look.eq(f"{p}'s place", r["place"], 1 + sum(x > (n[p], n[p] / played[p]) and not (x[0] == n[p] and abs(x[1] - n[p] / played[p]) < 1e-9) for x in want))
    top = [p for p, v in n.items() if v == want[0][0]]
    if want[0][0] > 1:
        look.eq("the most", all(p in s["tell"] for p in top[:1]) if len(top) == 1 else any(p in s["tell"] for p in top), True)
        fit = {p: n[p] / played[p] for p in n if n[p] >= 2 and played[p] >= 5}
        if fit:
            best = max(fit.values())
            look.eq("the most often", any(f"{n[p]} in {played[p]} match" in s["tell"] and p in s["tell"] for p, v in fit.items() if abs(v - best) < 1e-9), True)


@check("what won them their awards", "players pages", "")
def awards(look, got):
    st = got.get("story") or {}
    if look.path != "/api/player" or not got.get("player") or not got.get("ticked") or got.get("season") not in ("", None, "All seasons") or got.get("series_picked") or got.get("opps_picked") or look.q.get("series") or look.q.get("opps") or "awards" not in st:
        return
    p, a = got["player"], st["awards"]
    mine = sorted((m for m in look.t.matches if m.section in got["ticked"] and (award(m) or (0, 0))[1] == p), key=lambda m: (m.date, m.id), reverse=True)
    look.eq("how many", len(a["rows"]) if a else 0, len(mine))
    if not a:
        return
    look.eq("the latest first", [r["id"] for r in a["rows"]], [m.id for m in mine])
    kinds = Counter()
    for r, m in zip(a["rows"], mine):
        side = team_in(m, p)
        b = [x for i in m.listed for x in i.bat if x.player == p and x.batted and i.team == side]
        w = [x for i in m.inns for x in i.bowl if x.player == p and x.balls and i.opp == side]
        runs, wk = sum(x.runs for x in b), sum(x.wkts for x in w)
        look.eq(f"{r['id']} against", r["opp"], m.other(side))
        look.eq(f"{r['id']} with the bat", r["bat"], " & ".join(f"{x.runs}{'' if x.out else '*'}" for x in b))
        look.eq(f"{r['id']} with the ball", r["ball"], f"{wk}/{sum(x.runs for x in w)}" if w else "")
        worth = per(sum(i.runs for i in m.inns), sum(i.wkts for i in m.inns)) or sum(i.runs for i in m.inns)
        how = "both" if b and w and runs >= 30 and wk >= 2 else "bat" if b and runs >= wk * worth else "ball" if wk else ""
        kinds[how] += 1
        look.eq(f"{r['id']} won by", r["how"], how)
    for k, w in (("bat", "with the bat"), ("ball", "with the ball"), ("both", "with bat and ball")):
        if len([1 for v in kinds if kinds[v]]) > 1 and kinds[k]:
            look.eq(f"{w}, in words", f"{kinds[k]} {w}" in a["tell"], True)


@check("the runs table and the wickets table", "pages", "/api/rankings")
def two_tables(look, got):
    if look.path != "/api/rankings" or got.get("tab") != "Teams by runs and wickets" or not got.get("two"):
        return
    d, secs = got["two"], got["ticked"]
    r, w, n = (defaultdict(Counter) for _ in range(3))
    for m in look.games(got):
        if str(m.date)[:10] <= got["date"]:
            for s in m.teams:
                n[m.section][s] += 1
            for x in m.inns:
                r[m.section][x.team] += sum(b.runs for b in x.bat if b.batted)
                w[m.section][x.opp] += x.wkts
    allof = sum(n.values(), Counter())
    look.eq("several", d["several"], len([s for s in secs if n[s]]) > 1)
    beside = {}
    for name, v in (("runs", r), ("wickets", w)):
        tot = {s: sum(v[x][s] for x in v) for s in allof}
        at = places(tot)
        if d["several"]:
            exp = {s: sum(n[x][s] * sum(v[x].values()) / sum(n[x].values()) for x in n if n[x][s]) for s in allof}
            beside[name] = {s: (tot[s] / exp[s] - 1) * 100 if exp[s] else 0.0 for s in allof}
        else:
            beside[name] = {s: tot[s] / allof[s] for s in allof}
        look.eq(f"{name}: in order", [x["value"] for x in d[name]], sorted(tot.values(), reverse=True))
        for x in d[name]:
            s = x["team"]
            look.eq(f"{name}: {s}", (x["value"], x["matches"], x["place"]), (tot[s], allof[s], at[s]))
            look.text(f"{name}: {s} beside", x["per"], beside[name][s], 0 if d["several"] else 1, "%" if d["several"] else "")
    own = next((x["team"] for x in d["runs"] if x["mine"]), None)
    if own and len(allof) > 2 and f"{own} are" in d["tell"]:
        look.eq("yours, in words", f"they're {ordinal(1 + sum(x > beside['runs'][own] + 1e-9 for x in beside['runs'].values()))} of {len(allof)}" in d["tell"], True)


def halves(t, sec: str) -> dict:
    """{match: {(side, player): what they did with the bat}} by the points rule, the competition's own pace."""
    if not hasattr(t, "_bat_half"):
        t._bat_half = {}
    if sec not in t._bat_half:
        ms = [m for m in t.pick(section=sec) if not m.no_ball()]
        bats = {m.id: [(x.team, b) for x in m.listed for b in x.bat if b.batted] for m in ms}
        pace = sum(b.runs for v in bats.values() for _, b in v) / max(1, sum(b.balls for v in bats.values() for _, b in v))
        out = {}
        for m in ms:
            q = out[m.id] = defaultdict(float)
            for s, b in bats[m.id]:
                q[s, b.player] += b.runs + 10 * (b.runs >= 50) + 10 * (b.runs >= 100) + (0 if m.kind == "multi" else 0.5) * (b.runs - b.balls * pace)
        t._bat_half[sec] = out
    return t._bat_half[sec]


@check("the podium", "pages", "/api/stories")
def podium(look, got):
    if look.path != "/api/stories" or got.get("tab") != "Match impact" or not got.get("per"):
        return
    d, whole = got["per"], look.t.of or look.t
    here = {m.id for m in look.t.matches}
    secs = [s for s in got["ticked"] if any(True for _ in look.t.pick(section=s))]
    look.eq("several", d["several"], len(secs) > 1)
    each, every = defaultdict(list), []
    for s in secs:
        pts, bat = {k: v for k, v in points(whole, s).items() if k in here}, halves(whole, s)
        vals = [v for x in pts.values() for v in x.values()]
        mean = sum(vals) / len(vals) if vals else 0
        by = mean if d["several"] else 1.0
        for k, x in pts.items():
            for who, v in x.items():
                b = bat[k].get(who, 0.0)
                each[who[1]].append((v / by if by else 0, b / by if by else 0, (v - b) / by if by else 0))
        every += vals
    n = sorted(len(v) for v in each.values())
    k = (len(n) - 1) / 2
    least = max(3, int((n[math.floor(k)] + n[math.ceil(k)]) / 2)) if n else 3
    look.eq("the regulars", (d["least"], d["regulars"]), (least, sum(x >= least for x in n)))
    usual = 1.0 if d["several"] else sum(every) / len(every)
    if not d["several"]:
        look.text("the usual player", d["usual"], usual, 0)
    a = {p: tuple(sum(q[i] for q in v) / len(v) for i in range(3)) for p, v in each.items() if len(v) >= least}
    look.eq("the best first", all(abs(x["value"] - v) < 0.0051 for x, v in zip(d["rows"], sorted((v[0] for v in a.values()), reverse=True))), True)
    for x in d["rows"]:
        p = x["player"]
        look.text(f"{p} a match", x["text"], a[p][0], 1 if d["several"] else 0, "×" if d["several"] else "")
        look.eq(f"{p} bat and ball", (abs(x["bat"] - a[p][1]) < 0.0051, abs(x["ball"] - a[p][2]) < 0.0051, x["matches"]), (True, True, len(each[p])))
        if usual > 0:
            look.text(f"{p} beside the usual", x["times"], a[p][0] / usual, 1)
        b, w = max(a[p][1], 0), max(a[p][2], 0)
        if abs(min(b, w) - (b + w) / 3) > 1e-6 and abs(b - w) > 1e-6:
            look.eq(f"{p} did it", x["how"], "with bat and ball" if min(b, w) >= (b + w) / 3 and b + w > 0 else "with the bat" if b >= w else "with the ball")


@check("the breakouts of the season", "pages", "/api/insights")
def breakouts(look, got):
    if look.path != "/api/insights" or got.get("tab") != "Breakout players" or not (got.get("improved") or got.get("improved_none")):
        return
    t, year, secs = look.t.of or look.t, got["season"], got["ticked"]
    several, seen, more = len(secs) > 1, 0, 0
    for name, bat in (("bat", True), ("ball", False)):
        every, _ = each_season(t, secs, bat)
        job, does = whatfor.jobs(t.career, secs), ("both", "bat" if bat else "bowl")          # (over the competitions ticked together)
        out = {}
        for p, years in every.items():
            now, was = defaultdict(lambda: [0, 0.0, 0.0]), defaultdict(lambda: [0, 0.0])
            for y, v in years.items():
                for s, n, w, wob in v:
                    if y == year:
                        now[s] = [now[s][0] + n, now[s][1] + w, wob]
                    elif y < year:
                        was[s] = [was[s][0] + n, was[s][1] + w]
            both = [s for s in now if s in was and job.get(p) in does]
            n, m = sum(now[s][0] for s in both), sum(was[s][0] for s in both)
            if n < got["min"] or m < got["min"]:
                continue
            a, b = sum(now[s][1] for s in both) / n, sum(now[s][0] * was[s][1] / was[s][0] for s in both) / n
            fade = LUCK * math.sqrt(sum(now[s][2] ** 2 * (now[s][0] + now[s][0] ** 2 / was[s][0]) for s in both)) / n
            out[p] = (a - b, a, b, n, m, fade)
        up = sorted((v[0] for v in out.values() if v[0] > 1e-9), reverse=True)
        rows = (got.get("improved") or {}).get(name, [])
        look.eq(f"{name}: how many and how much", len(rows) == min(10, len(up)) and all(abs(r["value"] - v) <= 0.0051 for r, v in zip(rows, up)), True)
        for r in rows:
            p = r["player"]
            if p not in out:
                look.eq(f"{name}: {p}", "on the page", "not among them")
                continue
            j, a, b, n, m, fade = out[p]
            look.eq(f"{name}: {p}", (r["now_n"], r["before_n"], abs(r["now_v"] - a) <= 0.0051, abs(r["before_v"] - b) <= 0.0051), (n, m, True, True))
            for k, v in (("jump", j), ("now", a), ("before", b)):
                look.text(f"{name}: {p} {k}", r[k], v, 0 if several else 1, "%" if several else "")
            if abs(j - fade) > 0.02:
                look.eq(f"{name}: {p} more than luck", r["sure"], j >= fade)
        seen, more = seen + len(rows), more + sum(r["sure"] for r in rows)
        cards = [c for c in (got.get("stars") or {}).get("cards", []) if c["job"] == ("batter" if bat else "bowler")]
        look.eq(f"{name}: the two drawn", [(c["player"], c["jump"], c["now"], c["before"]) for c in cards], [(r["player"], r["jump"], r["now"], r["before"]) for r in rows[:2]])
    if got.get("improved") and seen > 1:
        look.eq("in words", ("Nobody has" if not more else f"{more} of the {seen} ha") in got["improved"]["tell"], True)



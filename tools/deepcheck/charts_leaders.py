"""Leaders and Records counted again (see charts.py): every record list, who held each record and for how long (47A), stat by stat with its three charts (46D, 46E, 46F), the great race, the
team ratings with the place season by season, runs and wickets by team, the Hall's awards and pairs, and the team leaders."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import check, per
from charts_close import rated, table_at
from charts_compare import book
from charts_players import innings, spells
from charts_story import job_table, sides, team_in
from truth import award


def mine(look, got, path, tab=None):
    if look.path != path or not got.get("ticked") or (tab is not None and got.get("tab") != tab) or look.q.get("season") or look.q.get("seasons"):
        return None
    return got["ticked"]


def day(d) -> str:
    return f"{d:%d %b %Y}"


def lists(t, secs) -> dict:
    """{record: [(number to rank by, more is better, who, team, date, match)]} of everything that could be in it."""
    out = defaultdict(list)
    runs, wk = defaultdict(lambda: [0, 0, None, None, None]), defaultdict(lambda: [0, 0, None, None, None])
    match_list = any(m.kind == "multi" for m in t.matches if m.section in secs)         # (with a competition of two innings a side among them, every match counts)
    for m in t.matches:
        if m.section not in secs:
            continue
        for x in m.inns:
            out["Highest team totals"].append((x.runs, x.team, x.team, m))
            if x.all_out:
                out["Lowest completed totals"].append((-x.runs, x.team, x.team, m))
        if m.how == "win" and m.by == "runs":
            out["Innings wins" if m.innings_win else "Biggest wins by runs"].append((m.margin, m.winner, m.winner, m))
        elif m.how == "win" and m.innings_win:
            out["Innings wins"].append((m.margin, m.winner, m.winner, m))
        if m.no_ball():
            continue
        both = defaultdict(lambda: [0, 0, None])
        for x in m.inns:
            for b in x.bat:
                if b.batted:
                    out["Highest individual scores"].append((b.runs, b.player, x.team, m, not b.out))
                    if b.sixes:
                        out["Most sixes in an innings"].append((b.sixes, b.player, x.team, m))
                    r = runs[b.player, m.season]
                    r[0], r[1], r[2], r[3] = r[0] + b.runs, r[1] + 1, x.team, m
            for w in x.bowl:
                if w.balls:
                    out["Best bowling in an innings"].append(((w.wkts, -w.runs), w.player, w.team, m))
                    q = both[w.player]
                    q[0], q[1], q[2] = q[0] + w.wkts, q[1] + w.runs, w.team
                    r = wk[w.player, m.season]
                    r[0], r[1], r[2], r[3] = r[0] + w.wkts, r[1] + w.runs, w.team, m
        if match_list:
            for p, (a, b, tm) in both.items():
                out["Best bowling in a match"].append(((a, -b), p, tm, m))
    for (p, s), r in runs.items():
        out["Most runs in a season"].append((r[0], p, r[2], r[3], r[1], s))
    for (p, s), r in wk.items():
        out["Most wickets in a season"].append((r[0], p, r[2], r[3], r[1], s))
    return out


def number(name: str, said: str):
    """The number a list is ranked by, from the words in it."""
    s = said.replace(",", "")
    a = [int(x) for x in re.findall(r"\d+", s)]
    if name in ("Best bowling in an innings", "Best bowling in a match"):
        return a[0], -a[1]
    return -a[0] if name.startswith("Lowest") else a[0]


@check("the record books", "pages", "/api/records")
def records(look, got):
    secs = mine(look, got, "/api/records")
    if not secs:
        return
    every = lists(look.t, set(secs))
    for g in got["groups"]:
        for tb in g["tables"]:
            name = tb["title"]
            if name in ("Highest partnerships", "Most chases finished"):
                continue
            want = sorted(every[name], key=lambda x: x[0], reverse=True)
            nums = [x[0] for x in want]
            page = [number(name, r[2]) for r in tb["rows"]]
            look.eq(f"{name}: the numbers", page, nums[:len(page)])
            if len(page) < 10:
                look.eq(f"{name}: how many", len(page), min(10, len(nums)))
            by_n = [n if not isinstance(n, tuple) else n for n in nums]
            look.eq(f"{name}: the places", [int(r[0]) for r in tb["rows"]], [1 + sum(q > n for q in by_n) for n in page])
            can = defaultdict(set)
            for x in want:
                if x[0] >= nums[min(len(nums), 10) - 1]:
                    can[x[0]].add(x[1])
            look.eq(f"{name}: who", all(r[1].replace(" 🆕", "") in can[n] for r, n in zip(tb["rows"], page)), True)
            if len(tb["cols"]) > 3:
                look.eq(f"{name}: when and against whom", all(any(x[0] == n and x[1] == r[1].replace(" 🆕", "") and day(x[3].date) == r[4] and (r[3] == x[3].other(x[2])) for x in want) for r, n in zip(tb["rows"], page)), True)


@check("who held the record", "pages", "/api/records")
def throne(look, got):
    secs = mine(look, got, "/api/records")
    tl = got.get("timeline")
    if not secs or not tl or not tl.get("throne"):
        return
    every = lists(look.t, set(secs))[tl["pick"]]
    if not every:
        return
    best, want = None, []
    by_day = defaultdict(list)
    for x in every:
        by_day[x[3].date].append(x)
    for d in sorted(by_day):
        top = {}                            # (a match at a time, in the order played: the best of it is what stands after it)
        for x in by_day[d]:
            if x[3].order not in top or x[0] > top[x[3].order][0]:
                top[x[3].order] = x
        for x in (top[k] for k in sorted(top)):
            if best is None or x[0] > best:
                best = x[0]
                want.append((x[0], x[1], str(d)[:10]))
    r = tl["throne"]["reigns"]
    look.eq(f"{tl['pick']}: every reign", [(number(tl["pick"], q["value"]), q["holder"], q["start"]) for q in r], want)
    look.eq(f"{tl['pick']}: each ends when the next begins", [q["until"] for q in r], [w[2] for w in want[1:]] + [None])


# ------------------------------------------------------------------ stat by stat
BATS = {"Mat": None, "Inns": lambda b: b.n, "NO": lambda b: b.n - b.outs, "Runs": lambda b: b.runs, "BF": lambda b: b.balls}


@check("stat by stat, the figures", "pages", "/api/statbystat")
def stats(look, got):
    secs = mine(look, got, "/api/statbystat")
    if not secs or not got.get("table") or got.get("season"):
        return
    disc, t, tb = got["disc"], look.t, got["table"]
    c = {n: i for i, n in reversed(list(enumerate(tb["cols"])))}
    val = lambda x: float(str(x).replace(",", "").replace("−", "-").rstrip("%*")) if str(x) not in ("–", "") else None      # noqa: E731
    for r in tb["rows"]:
        p = r[0]
        if disc == "Batting":
            g = [i for i in innings(t)[1].get(p, []) if i.section in secs]
            want = {"Inns": len(g), "NO": sum(not i.out for i in g), "Runs": sum(i.runs for i in g), "BF": sum(i.balls for i in g), "100": sum(i.runs >= 100 for i in g), "50": sum(50 <= i.runs < 100 for i in g),
                    "0": sum(i.runs == 0 and i.out for i in g), "4s": sum(i.fours for i in g), "6s": sum(i.sixes for i in g), "HS": max((i.runs for i in g), default=None)}
            if len(secs) == 1:
                want |= {"Avg": per(want["Runs"], sum(i.out for i in g)), "SR": per(want["Runs"], want["BF"], 100)}
        else:
            g = [w for w, m, _ in spells(t)[1].get(p, []) if m.section in secs]
            want = {"Inns": len(g), "Runs": sum(w.runs for w in g), "Wkts": sum(w.wkts for w in g), "Balls": sum(w.balls for w in g)}
            if len(secs) == 1:
                want |= {"Avg": per(want["Runs"], want["Wkts"]), "Econ": per(want["Runs"], want["Balls"], 6), "SR": per(want["Balls"], want["Wkts"])}
        want["Mat"] = sum(m.section in secs and p in {q for ps in sides(m).values() for q in ps} for m in t.matches)
        for k, v in want.items():
            if k in c:
                look.eq(f"{p} {k}", val(r[c[k]]), v, by=0.0501 if k in ("Avg", "SR") else 0.0051)


@check("46D 46E 46F how many, and how good", "pages", "/api/statbystat")
def look46(look, got):
    secs = mine(look, got, "/api/statbystat")
    d = got.get("look")
    if not secs or not d or d.get("none") or len(secs) != 1 or got["stat"] not in ("runs", "wickets"):
        return
    t, sec, disc = look.t, secs[0], got["disc"]
    bat = disc == "Batting"
    job = job_table(t, sec)
    b, least = book(t, sec, disc), got["minimum"]["value"]
    pool = {p: q for p, q in b.items() if p and (q.balls >= least) and job.get(p) in ("bat" if bat else "bowl", "both")}
    many = {p: (q.runs if bat else q.wkts) for p, q in pool.items()}
    good = {p: (per(q.runs, q.n) if bat else (q.balls / q.wkts if q.wkts else float("inf"))) for p, q in pool.items()}
    f = d["four"]
    lot = f["lot"]
    whole = [q for p, q in b.items() if p and q.balls >= least]
    avg = per(sum(q.runs for q in whole), sum(q.n for q in whole)) if bat else per(sum(q.balls for q in whole), sum(q.wkts for q in whole))
    better = {p: (v > avg if bat else v < avg) for p, v in good.items()}
    want = {"new": sum(better[p] and pool[p].n < lot for p in pool), "great": sum(better[p] and pool[p].n >= lot for p in pool), "learn": sum(not better[p] and pool[p].n < lot for p in pool),
            "serve": sum(not better[p] and pool[p].n >= lot for p in pool)}
    look.eq("the four boxes", {x["key"]: x["count"] for x in f["boxes"]}, want)
    left = d["lists"]["left"]["rows"]
    top = sorted(many.values(), reverse=True)[:10]
    look.eq("the longer list", [many.get(r["player"]) for r in left], top)
    look.eq("as it's printed", [int(r["many"].replace(",", "")) for r in left], top)
    some = int(re.search(r"\(from (\d+) innings\)", d["lists"]["is_"])[1])
    ok = sorted((p for p in pool if pool[p].n >= some), key=lambda p: (good[p] if not bat else -good[p]))
    look.eq("the best list", [round(good.get(r["player"], -1), 2) for r in d["lists"]["right"]["rows"]], [round(good[p], 2) for p in ok[:10]])
    look.eq("on both", sorted(d["lists"]["both"]), sorted({r["player"] for r in left} & {r["player"] for r in d["lists"]["right"]["rows"]}))
    e = d["each"]
    last = sorted((p for p in ok if pool[p].n >= e["least"] and good[p] != float("inf")), key=lambda p: good[p] if not bat else -good[p])
    look.eq("the figure from every innings", [round(r["value"], 2) for r in e["rows"]], [round(good[p], 2) for p in last[:12]])
    look.eq("the average", e["average"], avg, by=0.0051)


@check("the great race", "pages", "/api/rankings")
def race(look, got):
    secs = mine(look, got, "/api/rankings", "The great race")
    r = got.get("race9")
    if not secs or not r or r.get("none") or len(secs) != 1 or r["by"] != "season":
        return
    t, team = look.t, "" if r["team"] == "Everyone" else r["team"]
    tot, first = defaultdict(Counter), {}
    for i in innings(t)[0][secs[0]]:
        if not team or i.team == team:
            tot[i.season][i.p] += i.runs
    for m in t.pick(section=secs[0]):
        first[m.season] = min(first.get(m.season, m.date), m.date)
    steps = sorted(first, key=lambda s: first[s])
    look.eq("the steps", r["steps"], steps)
    run, sums = Counter(), []
    for s in steps:
        run.update(tot[s])
        sums.append(dict(run))
    for p in r["players"]:
        look.eq(p["player"], p["v"], [x.get(p["player"], 0) for x in sums])
    for k, (names, x) in enumerate(zip(r["places"], sums)):
        v = sorted((n for n in x.values() if n > 0), reverse=True)[:r["top"]]
        look.eq(f"the first {r['top']} after {steps[k]}", [x.get(n, 0) for n in names if n], v)


@check("the team ratings, season by season", "pages", "/api/rankings")
def ratings(look, got):
    secs = mine(look, got, "/api/rankings", "Team ratings")
    if not secs or len(secs) != 1 or not got.get("elo"):
        return
    t, sec = look.t, secs[0]
    tab = table_at(t, sec)
    look.eq("the ladder", [x["team"] for x in got["elo"]["ladder"]], [n for n, _ in tab])
    for x, (n, v) in zip(got["elo"]["ladder"], tab):
        look.eq(f"{n}", x["elo"], v, by=0.006)
        seq = [(a_ if a == n else b_) for m, a, a_, b, b_ in rated(t, sec) if n in (a, b)]
        look.eq(f"{n} best and how many", (int(re.search(r"best (\d+)", x["note"])[1]), int(re.search(r"(\d+) match", x["note"])[1])), (round(max(1500.0, *seq)), len(seq)))
    r = got.get("race")
    if r and r["by"] == "season":
        end = {}
        for m in t.pick(section=sec):
            end[m.season] = max(end.get(m.season, m.date), m.date)
        ends = sorted(end, key=lambda s: end[s])
        look.eq("the seasons", r["labels"], ends)
        for k, s in enumerate(ends):
            order = [n for n, _ in table_at(t, sec, None if k == len(ends) - 1 else end[s])]
            for x in r["teams"]:
                look.eq(f"{x['team']} after {s}", x["ranks"][k], order.index(x["team"]) + 1 if x["team"] in order else None)
    s = got.get("strength")
    if s and s.get("rows"):
        seen = defaultdict(lambda: 1500.0)
        before = {}
        for m, a, x, b, y in rated(t, sec):
            before[m.id] = {a: seen[a], b: seen[b]}
            seen[a], seen[b] = x, y
        for q in s["rows"]:
            w = before[q["id"]]
            look.eq(f"strength {q['id']}", (q["me"], q["them"]), (round(w[got["team"]]), round(w[q["opp"]])) if abs(w[got["team"]] % 1 - 0.5) > 0.01 and abs(w[q["opp"]] % 1 - 0.5) > 0.01 else (q["me"], q["them"]))


@check("runs and wickets by team", "pages", "/api/rankings")
def totals(look, got):
    secs = mine(look, got, "/api/rankings", "Teams by runs and wickets")
    if not secs or not got.get("table") or got.get("picked_seasons"):
        return
    r, w, n = Counter(), Counter(), Counter()
    for m in look.t.matches:
        if m.section in secs:
            for s in m.teams:
                n[s] += 1
            for x in m.inns:
                r[x.team] += sum(b.runs for b in x.bat if b.batted)
                w[x.opp] += x.wkts
    rows = got["table"]["rows"]
    look.eq("every side", sorted(x[1] for x in rows), sorted(n))
    for x in rows:
        s = x[1]
        num = lambda v: float(str(v).replace(",", ""))      # noqa: E731
        look.eq(f"{s}", (num(x[2]), num(x[3]), num(x[6])), (n[s], r[s], w[s]))
        look.eq(f"{s} places", (int(x[0]), int(x[5])), (1 + sum(v > r[s] for v in r.values()), 1 + sum(v > w[s] for v in w.values())))
        look.eq(f"{s} a match", (num(x[4]), num(x[7])), (round(r[s] / n[s], 1), round(w[s] / n[s], 1))) if abs(r[s] / n[s] * 10 % 1 - 0.5) > 1e-6 and abs(w[s] / n[s] * 10 % 1 - 0.5) > 1e-6 else None


@check("the Hall: awards and pairs", "pages", "/api/hall")
def hall(look, got):
    if look.path != "/api/hall" or not got.get("ticked") or got.get("season"):
        return
    secs, t, tab = got["ticked"], look.t, look.q.get("tab")
    if tab == "Player of the Match" and got.get("bars"):
        n, games = Counter(), Counter()
        for m in t.matches:
            if m.section in secs:
                a = award(m)
                n[a[1] if a else None] += 1
        n.pop(None, None)
        rows = got["bars"]["rows"]
        look.eq("the numbers", [r["value"] for r in rows], sorted(n.values(), reverse=True)[:len(rows)])
        look.eq("whose", [n[r["player"]] for r in rows], [r["value"] for r in rows])
        for r in rows[:5]:
            g = sum(m.section in secs and team_in(m, r["player"]) is not None for m in t.matches)
            look.eq(f"{r['player']} share", r["sub"], f"{n[r['player']] / g * 100:.0f}% of games")
    if tab == "Batting duos" and got.get("table"):
        num = lambda v: float(str(v).replace(",", "").rstrip("*"))      # noqa: E731
        look.eq("the most runs first", [num(r[3]) for r in got["table"]["rows"]], sorted((num(r[3]) for r in got["table"]["rows"]), reverse=True))
    if tab == "All-round matches" and got.get("bars"):
        for r in got["bars"]["rows"]:
            m = t.by_id[r["id"]]
            p = r["player"].split(" v ")[0]
            bat = sum(b.runs for x in m.inns for b in x.bat if b.player == p and b.batted)
            w = [z for x in m.inns for z in x.bowl if z.player == p and z.balls]
            q = re.match(r"([\d,]+)\*? runs? & (\d+)/(\d+)", r["text"])
            if q:
                look.eq(f"{r['player']}", (int(q[1]), int(q[2]), int(q[3])), (bat, sum(z.wkts for z in w), sum(z.runs for z in w)))


@check("the team leaders", "pages", "/api/teamleaders")
def leaders(look, got):
    if look.path != "/api/teamleaders" or not got.get("blocks") or got.get("season") or got.get("picked_seasons"):
        return
    secs, t = got["ticked"], look.t
    for b in got["blocks"]:
        team = b["team"]
        r, w, played = Counter(), Counter(), Counter()
        games = 0
        for m in t.matches:
            if m.section in secs and team in m.teams:
                games += 1
                for p in sides(m).get(team, ()):
                    played[p] += 1
                if m.no_ball():
                    continue
                for x in m.inns:
                    for q in x.bat:
                        if x.team == team and q.batted:
                            r[q.player] += q.runs
                    for z in x.bowl:
                        if z.team == team:
                            w[z.player] += z.wkts
        look.eq(f"{team} in all", (b["matches"], b["team_runs"], b["team_wickets"]), (games, sum(r.values()), sum(w.values())))
        for key, c in (("runs", r), ("wickets", w)):
            rows = b[key]
            look.eq(f"{team} {key}", [x["value"] for x in rows], sorted((v for v in c.values() if v), reverse=True)[:len(rows)])
            for x in rows:
                look.eq(f"{team} {x['player']}", (x["value"], x["matches"], x["share"]), (c[x["player"]], played[x["player"]], f"{c[x['player']] / sum(c.values()) * 100:.1f}%"))

"""The charts the owner picked on 30 December (57 to 83, design/chart-ideas/README.md), counted again from the cards (see charts.py): each by code of its own, against the answer the page draws."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from beforehand import Before, chance
from charts import april, check
from charts_close import rated
from charts_fixtures import ahead, all_ways
from charts_marks import BEFORE, NEED, needs_of, ranked_days, rankings, together_days
from charts_rest3 import by_day


def rec(ms, team) -> dict:
    """W, D, L, T, N of a side over some matches, with the share won and how it's written."""
    c = Counter(m.side(team) for m in ms)
    n = c["W"] + c["L"] + c["D"]
    said = (f"{c['W']}–{c['D']}–{c['L']}" if c["D"] else f"{c['W']}–{c['L']}")
    more = [x for x in (f"{c['T']} tied" if c["T"] else "", f"{c['N']} NR" if c["N"] else "") if x]
    return dict(won=c["W"], drawn=c["D"], lost=c["L"], tied=c["T"], no_result=c["N"], played=len(ms), pct=100 * c["W"] / n if n else None, said=said + (f" ({', '.join(more)})" if more else ""))


def same_record(look, what: str, page: dict, mine: dict) -> None:
    for k in ("won", "drawn", "lost", "tied", "no_result", "played", "said"):
        look.eq(f"{what}: {k}", page[k], mine[k])
    look.eq(f"{what}: the share won", page["pct"] is None, mine["pct"] is None)
    if mine["pct"] is not None and page["pct"] is not None:
        look.eq(f"{what}: the share won, %", page["pct"], mine["pct"], by=0.051)


def undated(r) -> bool:
    return r.anchor != r.anchor or r.anchor is None or r.anchor.year >= 2200


def left_in(look, team: str, y: int) -> list:
    """The matches to come in an April-to-March year (one with no month yet belongs to the year being played)."""
    a = ahead(look, team)
    now = max(m.date for m in look.t.matches)
    this = now.year if now.month >= 4 else now.year - 1
    inside = lambda d: (y, 4) <= (d.year, d.month) < (y + 1, 4)   # noqa: E731
    return [r for r in (a[1] if a else []) if (y == this if undated(r) else inside(r.anchor))]


# --------------------------------------------------------------------------- 57C and 57A, 58A and 58D
@check("My team: a scoreboard for each format", "pages", "/api/myteam")
def boards(look, got):
    b = got.get("boards")
    if not b or look.path != "/api/myteam":
        return
    team, y = got["team"], got["season"]["year"]
    mine = [m for m in look.t.matches if team in m.teams]
    of, on = april(look.t, frozenset(m.section for m in mine)), set(got["season_formats"]["on"])
    label = lambda k: f"{k}–{(k + 1) % 100:02d}"   # noqa: E731
    now, was = ([m for m in mine if of[m.id] == label(k) and (not on or m.section in on)] for k in (y, y - 1))
    left = [r for r in left_in(look, team, y) if not on or r.section in on]
    look.eq("which boards", {r["section"] for r in b["rows"]}, {m.section for m in now} | {r.section for r in left} - {""})
    for r in b["rows"]:
        s = r["section"]
        same_record(look, s, r, rec([m for m in now if m.section == s], team))
        look.eq(f"{s}: left", r["left"], sum(x.section == s for x in left))
        before = [m for m in was if m.section == s]
        look.eq(f"{s}: any last season", bool(r["last"]), bool(before))
        if before and r["last"]:
            same_record(look, f"{s} last season", r["last"], rec(before, team))
    same_record(look, "the season", b, rec(now, team))
    if was and b["last"]:
        same_record(look, "last season", b["last"], rec(was, team))
    if q := re.search(r"last season(?: in (.+?))?: (\d+)% won, (\d+)% then", b["tell"]):
        r = next((x for x in b["rows"] if x["section"] == q[1]), b["rows"][0])
        look.eq("the sentence", (int(q[2]), int(q[3])), (round(r["pct"]), round(r["last"]["pct"])))
        gaps = [abs(round(x["pct"]) - round(x["last"]["pct"])) for x in b["rows"] if x["last"] and None not in (x["pct"], x["last"]["pct"]) and min(z["won"] + z["lost"] + z["drawn"] for z in (x, x["last"])) >= 3]
        look.eq("the furthest", abs(int(q[2]) - int(q[3])), max(gaps))


@check("A side up close: every match a ball, and the matches left in three boxes", "pages", "/api/insights")
def balls(look, got):
    s = got.get("side")
    if not s or got.get("tab") != "A side up close":
        return
    team, ticked, b = s["team"], got["ticked"], s.get("balls")
    here = by_day([m for m in look.t.matches if m.section in set(ticked) and team in m.teams])
    of = april(look.t, frozenset(ticked)) if len(ticked) > 1 else {m.id: m.season for m in here}
    if b:
        for r in b["rows"]:
            want = [m for m in here if (of[m.id] == r["name"] if b["every"] else m.section == r["name"] and of[m.id] == s["season"])]
            look.eq(f"{r['name']}: the balls", [(x["id"], x["o"], x["opp"]) for x in r["balls"] if x["o"]], [(m.id, {"N": "NR"}.get(m.side(team), m.side(team)), m.other(team)) for m in want])
            same_record(look, r["name"], r, rec(want, team))
        soon = [x for r in b["rows"] for x in r["balls"] if not x["o"]]
        look.eq("how many are left", b["left"], len(soon))
        now = b["now"]
        same_record(look, "now", now, rec([m for m in here if of[m.id] == now["name"]], team))
        if soon and b["head"]:
            a = ahead(look, team)
            by = {(r.opponent, r.section, round(r.win, 1)): r for r in a[1]} if a else {}
            if by:
                rows = [by.get((x["opp"], x["section"], round(x["win"], 1))) for x in soon]
                look.eq("the matches left are the schedule's", None in rows, False)
                if None not in rows:
                    w, d, lo = (now[k] + sum(getattr(r, c) for r in rows) / 100 for k, c in (("won", "win"), ("drawn", "draw"), ("lost", "lose")))
                    n = [int(x) for x in b["head"]["said"].split("–")]
                    for what, page, v in zip(("won", "drawn", "lost"), n if len(n) == 3 else [n[0], 0, n[1]], (w, d, lo)):
                        look.eq(f"heading for: {what}", page, v, by=0.501)
    x = s.get("left")
    a = ahead(look, team)
    if a is None:
        return
    rows = [r for r in a[1] if r.section in set(ticked)]
    look.eq("matches left to put in boxes", bool(x), bool(rows))
    if x:
        y = int(x["season"][:4])
        rows = [r for r in rows if undated(r) or (y, 4) <= (r.anchor.year, r.anchor.month) < (y + 1, 4)]
        look.eq("matches left", x["n"], len(rows))
        group = defaultdict(list)
        for r in rows:
            group[r.series, r.opponent, r.format].append(r)
        lev = Counter()
        for g in group.values():
            w, lo = (sum(getattr(r, c) for r in g) / len(g) for c in ("win", "lose"))
            share = 100 * w / (w + lo) if w + lo else 50
            lev["easy" if share >= 60 else "hard" if share <= 40 else "even"] += len(g)
        look.eq("easy, even and hard", {b_["level"]: b_["n"] for b_ in x["boxes"]}, {k: lev[k] for k in ("easy", "even", "hard")})
        look.eq("wins expected", sum(b_["expect"] for b_ in x["boxes"]), sum(r.win for r in rows) / 100, by=0.03)


@check("Fixtures: the road ahead", "pages", "/api/fixtures")
def road(look, got):
    if look.path != "/api/fixtures" or got.get("tab") != "Schedule" or not ((got.get("body") or {}).get("outlook") or {}).get("road"):
        return
    o, team = got["body"]["outlook"], got["team"]
    r, y = o["road"], int(re.search(r"(\d{4})–", o["title"])[1])
    inside = lambda d: (y, 4) <= (d.year, d.month) < (y + 1, 4)   # noqa: E731
    now = Counter(m.side(team) for m in look.t.matches if team in m.teams and inside(m.date))
    a = ahead(look, team)
    if a is None:
        return
    rows = left_in(look, team, y)
    look.eq("left", int(re.match(r"\d+", o["left"])[0]), len(rows))
    say = lambda w, d, lo: [w, d, lo] if r["drawn"] else [w, lo]   # noqa: E731
    look.eq("the record now", [int(x) for x in r["now"].split("–")], say(now["W"], now["D"], now["L"]))
    look.eq("without a winner", r["other"], now["T"] + now["N"])
    want = [now[x] + sum(getattr(z, c) for z in rows) / 100 for x, c in (("W", "win"), ("D", "draw"), ("L", "lose"))]
    look.eq("draws said", r["drawn"], round(want[1]) > 0)
    for what, page, v in zip(say("won", "drawn", "lost"), [int(x) for x in r["heading"].split("–")], say(*want)):
        look.eq(f"heading for: {what}", page, v, by=0.501)
    ways = all_ways(rows, {0: 1.0}, lambda s, k: s + (k == "W"))
    upto = lambda x: sum(p for s, p in ways.items() if s <= x)      # noqa: E731
    look.eq("likely wins", (r["low"], r["high"]), tuple(min(x for x in range(len(rows) + 1) if upto(x) >= z - 1e-12) + now["W"] for z in (0.1, 0.9)))
    group = defaultdict(list)
    for z in rows:
        group[z.series, z.opponent, z.format].append(z)
    mine = []
    for (_, opp, fmt), g in group.items():
        dated = [z.anchor for z in g if not undated(z)]
        w, lo = (sum(getattr(z, c) for z in g) / len(g) for c in ("win", "lose"))
        share = 100 * w / (w + lo) if w + lo else 50
        mine.append((f"{min(dated):%Y-%m}" if dated else "", opp, fmt, len(g), round(w, 1), "easy" if share >= 60 else "hard" if share <= 40 else "even"))
    look.eq("every series", sorted((m["key"], s["opponent"], s["format"], s["n"], round(s["win"], 1), s["level"]) for m in r["months"] for s in m["series"]), sorted(mine))
    by_month = Counter(f"{z.anchor:%Y-%m}" for z in rows if not undated(z))
    look.eq("the matches of each month", {m["key"]: m["games"] for m in r["months"] if m["key"] and m["games"]}, dict(by_month))
    if q := re.search(r"(\w+) is the busiest month: (\d+) of the (\d+)", r["tell"]):
        look.eq("the busiest month", (int(q[2]), int(q[3])), (max(by_month.values()), len(rows)))
    for q in re.findall(r"against (.+?) \((\d+)%", r["tell"]):
        look.eq(f"{q[0]}: the chance said", int(q[1]) in {round(x[4]) for x in mine if x[1] == q[0]}, True)


# --------------------------------------------------------------------------- 59D and 68C
@check("My team: your players among the best", "pages", "/api/myteam")
def among(look, got):
    b = (got.get("block") or {}).get("among")
    if not b or look.path != "/api/myteam" or BEFORE:
        return
    team, secs = got["team"], got["block"].get("sections") or [got["block"]["section"]]
    from ccstats import whatfor           # (the career's own word for what each is in a side for: checked by itself)
    job = whatfor.jobs(look.t.career, secs)
    for h in b["halves"]:
        what = h["what"]
        days = together_days(look.t, secs, what) if len(secs) > 1 else ranked_days(look.t, secs[0], what)
        for_it = lambda p, no="bowl" if what == "batting" else "bat": job.get(p, "both") != no   # noqa: E731  (a bowler among the bowlers only, a batter among the batters)
        every = days[-1][1] if days else []
        g = [r for r in every if for_it(r["player"])]
        mine = [r for r in g[10:] if r["side"] == team][:3]
        want = {r["player"]: (r["rank"], f"{r['rating']:.2f}") for r in g[:10] + mine}
        look.eq(f"{what}: who, and where they stand", {r["player"]: (r["rank"], r["text"]) for r in h["rows"] if "rank" in r}, want)
        look.eq(f"{what}: yours in gold", {r["player"] for r in h["rows"] if r["mine"] and "rank" in r}, {r["player"] for r in g[:10] + mine if r["side"] == team})
        near = [r for r in h["rows"] if r.get("needs")]
        if len(secs) == 1:
            lists = rankings(look.t, secs[0])[what]
            need = NEED[next(m.kind for m in look.t.matches if m.section == secs[0])]
            own = sorted((r for r in lists[max(lists)] if not r["ranked"] and r["inns"] >= 0.6 * need and r["side"] == team and for_it(r["player"])), key=lambda r: -r["rating"])[:4] if lists else []
            look.eq(f"{what}: nearly ranked", [(r["text"], r["needs"], r["would"]) for r in near], [(f"{r['rating']:.2f}", needs_of(r, need, what), 1 + sum(x["rating"] > r["rating"] for x in every)) for r in own])
        look.eq(f"{what}: from the best down", [r["value"] for r in h["rows"]], sorted((r["value"] for r in h["rows"]), reverse=True))


@check("A side up close: your chance against each of them", "pages", "/api/insights")
def against(look, got):
    c = (got.get("side") or {}).get("chance") if isinstance(got.get("side"), dict) else None
    if not c or look.path != "/api/insights":
        return
    team = got["side"]["team"]
    if not hasattr(look.t, "_before"):
        look.t._before = Before(look.t)
    for x in c["sections"]:
        now: dict = {}
        for _, a, p, b, q in rated(look.t, x["section"]):
            now[a], now[b] = p, q
        s = look.t._before.scale(x["section"])
        look.eq(f"{x['section']}: every other side", {r["team"] for r in x["rows"]}, set(now) - {team})
        for r in x["rows"]:
            look.eq(f"{x['section']}: the chance against {r['team']}", r["pct"], 100 * chance(now[team] - now[r["team"]], s), by=0.051)
            look.eq(f"{x['section']}: {r['team']}'s rating", r["elo"], now[r["team"]], by=0.501)
        look.eq(f"{x['section']}: harder, and level", (x["harder"], x["level"]), (sum(round(r["pct"]) < 50 for r in x["rows"]), sum(round(r["pct"]) == 50 for r in x["rows"])))

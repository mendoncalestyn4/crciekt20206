"""The planner's stands to expect, counted again (see charts.py): who the side is now, the usual stand for every wicket, what each batter adds with anybody, how much pairs really differ beyond that
(the spread between them that luck doesn't explain), and the best twenty pairs for the job."""

from __future__ import annotations

from collections import defaultdict
from statistics import mean, median, variance

from charts import check, stands_of
from truth import together

SETTLE, LEAST, OTHERS, MIN_PAIRS = 20, 8, 40, 30


def side_now(t, ms: list, team: str) -> dict:
    """{player: their usual place in the order}: everybody of the side's last series here (with the one before when it has a single game so far), or of its last five games in a league."""
    x = t.career.matches
    series = t.__dict__.setdefault("_series_ids", {i: s for i, s in zip(x.match_id, x.series_id) if isinstance(s, str) and s})
    mine = sorted((m for m in ms if team in m.teams), key=lambda m: (m.date, m.id))
    mine = [m for m in mine if (mine[-1].date - m.date).days <= 730]                                     # (never from years ago)
    mine = [m for m in mine if any(i.team == team and i.bat for i in m.listed)] or mine                    # (nor from a match nobody played in)
    if not mine:
        return {}
    if mine[-1].id in series:
        of = lambda m: series.get(m.id) or (m.event, m.season)          # noqa: E731 - (a World Cup is one, all of it)
        order = list(dict.fromkeys(of(m) for m in reversed(mine)))
        take = [m for m in mine if of(m) == order[0]]
        if len(take) < 2 and len(order) > 1:
            take += [m for m in mine if of(m) == order[1]]
    else:
        take = mine[-5:]
    at = defaultdict(list)
    for m in take:
        for i in [] if m.no_ball() else m.card:
            if i.team == team:
                for k, b in enumerate(i.bat, start=1):
                    at[b.player].append(k)
    return {p: median(v) for p, v in at.items()}


def every_stand(ms: list) -> list[tuple]:
    """(wicket, runs, unbroken, team, one, the other) of every stand whose two batters the card settles."""
    return [(k, r, open_, i.team, *sorted(w)) for m in ms for i in m.inns for (k, r, open_), w in zip(stands_of(i), together(i)) if w]


def known_about(ms: list) -> dict:
    """What a competition's stands say: the usual for each wicket, what everybody adds, and how much a pair's own record can be believed."""
    st = every_stand(ms)
    by = defaultdict(list)
    for k, r, *_ in st:
        by[k].append(r)
    usual = {k: mean(v) for k, v in by.items()}
    every = [r for _, r, *_ in st]
    spread = {k: variance(v) if len(v) > 1 else (variance(every) if len(every) > 1 else 0.0) for k, v in by.items()}
    one, two = defaultdict(lambda: [0.0, 0, 0.0]), defaultdict(lambda: [0.0, 0, 0.0])
    for k, r, _, team, a, b in st:
        for box in (one[a], one[b], two[team, a, b]):
            box[0] += r - usual[k]
            box[1] += 1
            box[2] += spread[k]
    top = max(spread.values(), default=0.0)
    pairs, judged = {}, []
    for (team, a, b), (s, n, v) in two.items():
        over, unsure, sides = s / n, v / n ** 2, []
        for p in (a, b):
            left = one[p][1] - n
            sides.append(left)
            over -= (one[p][0] - s) / left if left else 0.0
            unsure += (one[p][2] - v) / left ** 2 if left else top
        pairs[team, a, b] = (over, unsure)
        if n >= LEAST and min(sides) >= OTHERS and unsure > 0:
            judged.append((over, unsure))
    differ = 0.0
    if len(judged) >= MIN_PAIRS:
        u = [1 / v for _, v in judged]
        m = sum(x * o for x, (o, _) in zip(u, judged)) / sum(u)
        differ = max(0.0, (sum(x * (o - m) ** 2 for x, (o, _) in zip(u, judged)) - (len(judged) - 1)) / (sum(u) - sum(x * x for x in u) / sum(u)))
    return dict(usual=usual, adds={p: s / (n + SETTLE) for p, (s, n, _) in one.items()}, pairs=pairs, differ=differ, judged=len(judged), stands=st)


@check("Planner: the stands to expect", "pages", "/api/planner")
def expected(look, got):
    d = (got.get("body") or {}).get("expected") if got.get("tab") == "Partnerships" else None
    if not d or len(got.get("ticked") or [got.get("section")]) != 1:
        return
    team, ms = got["team"], look.games(got)
    k = known_about(ms)
    from charts_ahead import gone
    now = {p: at for p, at in side_now(look.t, ms, team).items() if at <= 7 and p not in gone(look.t, team)}               # (with another side since: nobody of theirs)
    if not d.get("rows"):
        look.eq("nobody to pair", bool(now) and len(now) > 1 and bool(k["usual"]), False)
        return
    names, rows = sorted(now, key=lambda p: (now[p], p)), []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            low = max(round(now[a]), round(now[b]))
            w, key = min(10, max(1, low - 1)), (team, *sorted((a, b)))
            own = 0.0
            if key in k["pairs"] and k["differ"] > 0:
                over, unsure = k["pairs"][key]
                own = over * k["differ"] / (k["differ"] + unsure)
            usual = k["usual"].get(w)
            say = max((usual if usual is not None else mean(k["usual"].values())) + k["adds"].get(a, 0) + k["adds"].get(b, 0) + own, 0)
            rows.append((a, b, w, say, usual))
    rows.sort(key=lambda r: (round(-(r[3] - r[4]), 9) if r[4] is not None else float("inf"), round(-r[3], 9), f"{r[0]} & {r[1]}"))
    top = rows[:20]
    look.eq("the pairs, best for the job first", [(r["a"], r["b"]) for r in d["rows"]], [(a, b) for a, b, *_ in top])
    most = max(max(r[3] for r in top), 1)
    for r, (a, b, w, say, usual) in zip(d["rows"], top):
        look.eq(f"{a} & {b}: the wicket", r["wicket"], w)
        look.eq(f"{a} & {b}: the stand to expect", r["expect"], say)
        look.eq(f"{a} & {b}: the usual one", r["usual"], usual)
        look.eq(f"{a} & {b}: more than the usual", r["over"], None if usual is None else say - usual)
        look.eq(f"{a} & {b}: the bar", r["share"], say / most * 100)
        mine = [(n, open_) for _, n, open_, tm, x, y in k["stands"] if tm == team and {x, y} == {a, b}]
        look.eq(f"{a} & {b}: together so far", (r["stands"], r["runs"], r["best"]), (len(mine), sum(n for n, _ in mine), max((n for n, _ in mine), default=0)))
        out = sum(not o for _, o in mine)
        look.eq(f"{a} & {b}: their average", r["average"], sum(n for n, _ in mine) / out if out else None)
        look.eq(f"{a} & {b}: both have batted here", r["known"], a in k["adds"] and b in k["adds"])

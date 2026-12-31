"""Check 19: every best eleven picked again (see charts.py), from the rules written under it: a series', a tournament's, a side's in one season and of all time, a format's team of the year.

Two openers and the middle order on their average (times the strike rate where overs are limited), a finisher in T20s, somebody who has kept wicket, an all-rounder and four bowlers; only those with
a third of the most matches anybody played, two at least; when there aren't enough for a job, the best of those left."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from charts import check
from charts_rest3 import by_day
from truth import KINDS

SLOTS = {"t20": [("Opener", 2), ("Middle order", 2), ("Finisher", 1), ("Keeper", 1), ("All-rounder", 1), ("Bowler", 4)]}
SLOTS["one"] = SLOTS["multi"] = [("Opener", 2), ("Middle order", 3), ("Keeper", 1), ("All-rounder", 1), ("Bowler", 4)]


def ranks(v: list[float]) -> list[float]:
    """Where each stands among them, 0 to 1, level ones in the middle of their places."""
    return [(sum(y < x for y in v) + (sum(y == x for y in v) + 1) / 2) / len(v) for x in v]


def pick(t, ms: list, team: str = "", every: list | None = None) -> list[tuple[str, str]]:
    """[(job, player)] of the best eleven of these matches (for one side, or everybody); `every`: all the matches the usual player is taken from (else these)."""
    kinds = Counter(m.format for m in ms)                 # (the format played most; as many of two: the first by name)
    kind = KINDS.get(min((f for f, n in kinds.items() if n == max(kinds.values())), default=""), "t20")
    multi, ids = kind == "multi", {m.id for m in ms}
    bat, ball, games, at = defaultdict(list), defaultdict(list), defaultdict(set), defaultdict(list)
    # (the usual pace and economy are everybody's there, not only of this side's games)
    all_bat = [b for m in every or ms for i in m.listed for b in i.bat if b.batted]
    all_ball = [w for m in every or ms for i in m.inns for w in i.bowl if w.balls]
    for m in by_day(ms):
        for i in m.listed:
            for k, b in enumerate(i.bat, start=1):
                if not team or i.team == team:
                    games[b.player].add(m.id)
                if b.batted:
                    if not team or i.team == team:
                        bat[b.player].append(b)
                        at[b.player].append(k)
            for w in i.bowl:
                if w.balls:
                    if not team or w.team == team:
                        ball[w.player].append(w)
    if not games or not all_bat:
        return []
    several = len({m.section for m in ms}) > 1
    f = t.career.fielding
    f = f[f.match_id.isin(ids) & f.resolved & (f.kind == "stumped")]
    stumped = Counter(f.player[f.team == team] if team else f.player)
    s = lambda v, k: sum(getattr(x, k) or 0 for x in v)      # noqa: E731
    avg0, sr0 = s(all_bat, "runs") / max(sum(x.out for x in all_bat), 1), s(all_bat, "runs") / max(s(all_bat, "balls"), 1) * 100
    wk0, gave0, balls0 = s(all_ball, "wkts"), s(all_ball, "runs"), s(all_ball, "balls")
    econ0 = gave0 / max(balls0, 1)
    rpi0 = s(all_bat, "runs") / len(all_bat) * (1 if multi else sr0 / 100)
    spell0 = (wk0 + 2 * sum(w.wkts >= 5 for w in all_ball) if multi else 16 * wk0 + 20 * sum(w.wkts >= 4 for w in all_ball)) / max(len(all_ball), 1)
    del avg0
    P = {}
    for p in games:
        b, w = bat[p], ball[p]
        runs, balls, outs, wk, gave, sent = s(b, "runs"), s(b, "balls"), sum(x.out for x in b), s(w, "wkts"), s(w, "runs"), s(w, "balls")
        fast = 1 if multi else (runs / balls if balls else 0)
        usual = min(k for k, n in Counter(at[p]).items() if n == max(Counter(at[p]).values())) if at[p] else None
        bowl = (0.0 if not wk else wk * min(3, (gave0 / max(wk0, 1) / (gave / wk) + balls0 / max(wk0, 1) / (sent / wk)) / 2 if gave else 3) + 2 * sum(x.wkts >= 5 for x in w)) if multi else \
            16 * wk + 20 * sum(x.wkts >= 4 for x in w) + sent * econ0 - gave
        P[p] = dict(games=len(games[p]), inns=len(b), spells=len(w), wk=wk, runs=runs, balls=balls, usual=usual, first=sum(k <= 2 for k in at[p]) / len(at[p]) if at[p] else 0,
                    score=runs / max(outs, 1) * fast, each=runs / len(b) * fast if b else 0.0, bowl=bowl)
    if several:              # competitions together: each figure beside the usual of the one it was made in, then added up
        rpi0 = spell0 = 1.0
        for p, x in beside(every or ms, team).items():
            P[p].update(x)
    need = max(2, math.ceil(max(x["games"] for x in P.values()) / 3))
    taken, out = [], []

    def take(who, by, job, n):
        order = sorted((p for p in who if p not in taken), key=lambda p: (*(-round(v, 9) for v in by(P[p])), p))[:n]
        for p in order:
            taken.append(p)
            out.append([job, p])
        return len(order)
    bats, bowls = [p for p in P if P[p]["inns"] >= need], [p for p in P if P[p]["spells"] >= need]
    best, low, high = (lambda x: (x["score"], x["runs"])), 3, 5 if kind == "t20" else 6
    for job, n in SLOTS[kind]:
        if job == "Opener":
            got = take([p for p in bats if P[p]["first"] >= 0.5], best, job, n)
        elif job == "Middle order":
            got = take([p for p in bats if low <= P[p]["usual"] <= high], best, job, n)
        elif job == "Finisher":
            got = take([p for p in bats if 5 <= P[p]["usual"] <= 7 and P[p]["balls"] >= 6 * need], lambda x: (x["each"], x["runs"]), job, n)
        elif job == "Keeper":
            keep = [p for p in P if stumped[p]]
            in_ = next((x for x in out if x[1] in keep), None)
            if in_:
                in_[0] += " · keeper"
                got = take([p for p in bats if P[p]["usual"] <= high], best, "Extra batter", n)
            else:
                got = take([p for p in keep if P[p]["games"] >= need] or keep, lambda x: (x["score"],), job, n) if len({P[p]["score"] for p in keep}) == len(keep) else None
                if got is None:
                    return []            # (two keepers level: the one with more stumpings, which nobody is shown)
        elif job == "All-rounder":
            got = take([p for p in bats if p in bowls and P[p]["wk"] and P[p]["usual"] <= 8],
                       lambda x: (max(x["each"] / rpi0, 0) * max(x["bowl"] / x["spells"] / spell0, 0), x["wk"]), job, n)
        else:
            got = take([p for p in bowls if P[p]["wk"]], lambda x: (x["bowl"], x["wk"]), job, n)
        if got < n:
            rest = [p for p in P if p not in taken]
            if job == "Bowler":
                take([p for p in rest if P[p]["spells"]], lambda x: (x["bowl"], x["wk"]), job + " (best available)", n - got)
            elif job == "All-rounder":
                rest = [p for p in rest if P[p]["inns"] and P[p]["spells"]]
                a, b = ranks([P[p]["each"] for p in rest]), ranks([P[p]["bowl"] for p in rest])
                for p, x, y in zip(rest, a, b):
                    P[p]["both"] = x + y
                take(rest, lambda x: (x["both"], x["games"]), job + " (best available)", n - got)
            else:
                take([p for p in rest if P[p]["inns"]], lambda x: (x["each"], x["runs"]), job + " (best available)", n - got)
    return [tuple(x) for x in out]


def beside(ms: list, team: str) -> dict:
    """{player: score, each, bowl} over matches of several competitions: against what the usual player of each would have made of the same dismissals, balls, innings and spells."""
    by = defaultdict(list)
    for m in ms:
        by[m.section].append(m)
    made, spells = defaultdict(lambda: defaultdict(float)), defaultdict(float)
    for games in by.values():
        kinds = Counter(m.kind for m in games)
        limited = kinds.most_common(1)[0][0] != "multi"
        bat = [b for m in games for i in m.listed for b in i.bat if b.batted]
        ball = [w for m in games for i in m.inns for w in i.bowl if w.balls]
        runs, outs, balls = sum(b.runs for b in bat), max(sum(b.out for b in bat), 1), max(sum(b.balls or 0 for b in bat), 1)
        for m in games:
            for i in m.listed:
                for b in i.bat:
                    if b.batted and (not team or i.team == team):
                        d = made[b.player]
                        d["runs"] += b.runs
                        d["n"] += 1
                        d["outs"] += b.out * runs / outs
                        d["inns"] += runs / len(bat)
                        if limited:
                            d["quick"] += b.runs
                            d["balls"] += (b.balls or 0) * runs / balls
                            d["limited"] += 1
        wk, gave, sent = max(sum(w.wkts for w in ball), 1), sum(w.runs for w in ball), max(sum(w.balls for w in ball), 1)

        def worth(v):
            k, r, n = sum(w.wkts for w in v), sum(w.runs for w in v), sum(w.balls for w in v)
            if limited:
                return 16 * k + 20 * sum(w.wkts >= 4 for w in v) + n * gave / sent - r
            return k * min(3, (gave / wk / (r / k) + sent / wk / (n / k)) / 2 if r else 3) + 2 * sum(w.wkts >= 5 for w in v) if k else 0.0
        usual = (16 * sum(w.wkts for w in ball) + 20 * sum(w.wkts >= 4 for w in ball) if limited else sum(w.wkts for w in ball) + 2 * sum(w.wkts >= 5 for w in ball)) / max(len(ball), 1)
        mine = defaultdict(list)
        for w in ball:
            if not team or w.team == team:
                mine[w.player].append(w)
        for p, v in mine.items():
            spells[p] += worth(v) / usual if usual else 0.0
    out = {}
    for p in {*made, *spells}:
        d, x = made.get(p) or defaultdict(float), dict(score=0.0, each=0.0, bowl=spells.get(p, 0.0))
        if d["n"]:
            pace = (d["quick"] / d["balls"] if d["balls"] else 1.0) ** (d["limited"] / d["n"])
            x["score"] = d["runs"] / (d["outs"] or d["inns"] / d["n"]) * pace
            x["each"] = d["runs"] / d["inns"] * pace if d["inns"] else 0.0
        out[p] = x
    return out


def same(look, what: str, x: dict, ms: list, team: str = "", every: list | None = None) -> None:
    if not x or not x.get("rows") or not ms:
        return
    want = pick(look.t, ms, team, every)
    if want:
        look.eq(what, [(r[1], r[2]) for r in x["rows"]], want)


@check("Every best eleven, picked again", "pages teams comps", "")
def elevens(look, got):
    t = look.t
    if look.path == "/api/competition":
        s = got.get("series_one") or {}
        same(look, "the series' eleven", s.get("xi"), [t.by_id[x["id"]] for x in (s.get("ladder") or {}).get("matches") or [] if x.get("id") in t.by_id])
        same(look, "the tournament's eleven", got.get("xi"), [m for m in t.matches if m.event == got.get("event") and m.season == got.get("season")])
    elif look.path == "/api/team":
        p = got.get("page") or {}
        b = p.get("body") or {}
        if not b.get("best_xi") or p.get("venue") not in (None, "", "all"):
            return
        secs = p.get("ticked") or [p.get("section")]
        ses = p.get("season")
        every = [m for s in secs for m in t.pick(section=s) if ses in (None, "", "All seasons") or m.season == ses]
        same(look, "the side's eleven", b["best_xi"], [m for m in every if p.get("team") in m.teams], p.get("team"), every)
    elif look.path == "/api/review":
        for f in ((got.get("year") or {}).get("year") or {}).get("formats") or []:
            g = str((f.get("xi") or {}).get("title", "")).split(" Team of the Year ")
            if len(g) == 2:
                same(look, f"the {g[0]} team of {g[1]}", f["xi"], [m for m in t.matches if m.level == "International" and m.section == f"{g[0]}s" and m.season == g[1]])

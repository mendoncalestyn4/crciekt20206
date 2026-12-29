"""Round 9 (the owner's 19 picks of 23 December): every new number counted a second way, by plain loops over the scorecards
and never with the engine's own sums, on two made-up seasons of every kind of cricket (1,278 matches): national sides, two
franchise leagues and domestic cricket."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import allrace, batorball, jobs, newfaces, sincecup, slumps, stands, stretches, trouble, whatfor, wheremap, xray
from ccstats.loader import Career
from ccstats.records import by_played
from ccstats.stats import KIND
from fakecareer import Book

NAT, FRA, DOM = "ODIs", "Indian Premier League", "Ranji Trophy"
ALL = ["Tests", "ODIs", "T20Is", FRA, DOM]


@pytest.fixture(scope="module")
def two():
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def many(n: int = 260, sides=("A", "B", "C", "D"), section: str = "ODIs", fmt: str = "ODI", seed: int = 3, start: str = "2026-01-05", every: int = 4):
    """A long, simple career: `n` matches between a few sides with the same players all the way through, the runs, balls and
    wickets drawn at random, each player good or bad in their own way."""
    rng = np.random.default_rng(seed)
    b, multi = Book(), KIND[fmt] == "multi"
    skill = {f"{t}{k}": max(4.0, rng.normal({1: 38, 2: 36, 3: 40, 4: 38, 5: 34, 6: 30, 7: 24}.get(k, 12), 7)) for t in sides for k in range(1, 12)}
    day = pd.Timestamp(start)
    pairs = [(x, y) for x in sides for y in sides if x != y]
    for i in range(n):
        home, away = pairs[i % len(pairs)]
        d = str((day + pd.Timedelta(days=every * i)).date())
        totals = {}
        b.match(f"m{i}", d, home, away, section=section, fmt=fmt, season=d[:4], winner=home)
        for no in range(1, 5 if multi else 3):
            bat, bowl = (home, away) if no % 2 else (away, home)
            r = [int(rng.exponential(skill[f"{bat}{k}"])) for k in range(1, 12)]
            out = [bool(rng.random() < (0.86 if k < 9 else 0.6)) for k in range(1, 12)]
            b.inns(f"m{i}", no, bat, bowl, [(f"{bat}{k}", x, max(1, int(x * rng.uniform(.8, 1.6))) + 1, o) for k, x, o in zip(range(1, 12), r, out)], extras=5)
            b.bowl(f"m{i}", no, bowl, bat, [(f"{bowl}{k}", 60 if not multi else 96, int(rng.normal(52, 14)), int(rng.poisson(1.5))) for k in (10, 11, 9, 8, 7)])
            totals[bat] = totals.get(bat, 0) + sum(r)
        b.m[-1]["winner"], b.m[-1]["loser"] = (home, away) if totals[home] >= totals[away] else (away, home)
    c = b.career()
    c.batting["bowler"] = ""
    c.innings["balls"] = 300 if not multi else 540
    return c


@pytest.fixture(scope="module")
def long_():
    return many()


def ids(c, sec) -> list[str]:
    return list(c.matches[c.matches.section == sec].match_id)


def played(c, sec) -> list:
    """The matches of a competition in the order they were played."""
    return list(by_played(c, c.matches[c.matches.section == sec].sort_values(["date", "match_id"])).itertuples())


def near(a, b, tol=1e-9) -> bool:
    if a is None or b is None or (isinstance(a, float) and math.isnan(a)) or (isinstance(b, float) and math.isnan(b)):
        return (a is None or a != a) and (b is None or b != b)
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


# --------------------------------------------------------------------------- N4 · Team X-ray
JOB_OF_PLACE = {1: "Openers", 2: "Openers", 3: "No. 3", 4: "Nos. 4–5", 5: "Nos. 4–5", 6: "Nos. 6–7", 7: "Nos. 6–7"}


@pytest.mark.parametrize("sec", ALL)
def test_xray_every_job_counted_again(two, sec):
    m = {r.match_id: r for r in two.matches[two.matches.section == sec].itertuples()}
    sides = Counter(t for r in m.values() for t in (r.home, r.away))
    enough = {t for t, n in sides.items() if n >= 8}
    if len(enough) < 4:
        enough = {t for t, n in sides.items() if n >= 3}
    tot = defaultdict(lambda: [0, 0, 0])            # (job, team): runs, balls, wickets
    for r in two.batting.itertuples():
        if r.match_id in m and r.did_bat and r.team in enough:
            k = tot[(JOB_OF_PLACE.get(r.position, "The tail"), r.team)]
            k[0] += r.runs; k[1] += r.balls; k[2] += bool(r.out)
    on = Counter()
    for r in two.bowling.itertuples():
        if r.match_id not in m:
            continue
        on[(r.match_id, r.innings_no)] += 1
        n = on[(r.match_id, r.innings_no)]
        if r.balls > 0 and r.team in enough:
            k = tot[("New ball" if n <= 2 else "First change" if n <= 4 else "The rest", r.team)]
            k[0] += r.runs; k[1] += r.balls; k[2] += r.wickets
    kind = KIND[next(iter(m.values())).format]
    cost = {"t20": 5.6, "one": 8.8}
    d = xray.table(two, ids(two, sec))
    assert len(d) == len(tot) and set(zip(d.job, d.team)) == set(tot)
    for job, g in d.groupby("job"):
        R, B, O = (sum(v[i] for k, v in tot.items() if k[0] == job) for i in range(3))
        up = 1 if job in ("Openers", "No. 3", "Nos. 4–5", "Nos. 6–7", "The tail") else -1
        worth = {}
        for r in g.itertuples():
            runs, balls, out = tot[(job, r.team)]
            assert near(r.average, runs / out if out else math.nan) and near(r.rate, runs / balls * (100 if up > 0 else 6))
            above = runs - out * R / O if kind == "multi" else (runs - balls * R / B) - (out - balls * O / B) * cost[kind]
            worth[r.team] = up * above / sides[r.team]
            assert near(r.usual_average, R / O) and near(r.usual_rate, R / B * (100 if up > 0 else 6)), "the usual is what the worth is measured against"
            assert kind != "multi" or math.isnan(r.average) or (r.worth > 1e-9) <= (up * (r.average - r.usual_average) > -1e-9), "above the usual and yet worth less"
            assert near(r.worth, worth[r.team], 1e-7) and r.of == len(g) and r.matches == sides[r.team]
        for r in g.itertuples():
            assert r.place == 1 + sum(v > worth[r.team] + 1e-6 for v in worth.values())
    # what's said of a side: its worst place and its best, by the share of the sides ahead of it
    for team in sorted(enough)[:4]:
        v, x = xray.verdict(d, team), d[d.team == team]
        assert v["weakest"]["place"] / v["weakest"]["of"] == max(x.place / x.of) and v["strongest"]["place"] / v["strongest"]["of"] == min(x.place / x.of)
        who = xray.who(two, ids(two, sec), team, "Openers")
        got = Counter(r.player for r in two.batting.itertuples() if r.match_id in m and r.did_bat and r.team == team and r.position <= 2)
        assert [(w["player"], w["innings"]) for w in who] == sorted(got.items(), key=lambda x: (-x[1], x[0]))[:3]


# --------------------------------------------------------------------------- N7 · bat or ball
@pytest.mark.parametrize("sec", ALL)
def test_bat_or_ball_counted_again(two, sec):
    m = {r.match_id: r for r in two.matches[two.matches.section == sec].itertuples()}
    year = {k: r.date.year if r.date.month >= 4 else r.date.year - 1 for k, r in m.items()}
    kind = KIND[next(iter(m.values())).format]
    cost = {"t20": 5.6, "one": 8.8}
    inn = [r for r in two.innings.itertuples() if r.match_id in m and r.balls > 0]
    pools = defaultdict(list)
    for r in inn:
        if m[r.match_id].result_type != "no result":
            pools[year[r.match_id]].append(r)
    whole = [r for v in pools.values() for r in v]

    def usual(y):
        v = pools[y] if len(pools[y]) >= 20 else whole
        return [sum(getattr(r, c) for r in v) for c in ("runs", "wickets", "balls")]
    worth = defaultdict(float)
    for r in inn:
        R, W, B = usual(year[r.match_id])
        worth[(r.match_id, r.team)] += r.runs - r.wickets * R / W if kind == "multi" else r.runs - r.balls * R / B - (r.wickets - r.balls * W / B) * cost[kind]
    d = batorball.table(two, ids(two, sec))
    won = [r for r in m.values() if r.result_type == "win"]
    assert len(d) == 2 * len(won) > 20
    for r in d.itertuples():
        other = worth[(r.match_id, r.opposition)]
        assert near(r.bat, worth[(r.match_id, r.team)], 1e-6) and near(r.bowl, -other, 1e-6) and r.won == (m[r.match_id].winner == r.team)
        a, b = r.bat, r.bowl
        assert r.mainly == (("bat" if a > b else "ball") if r.won else ("bat" if a < b else "ball"))
        assert r.near == (abs(a - b) < {"t20": 5, "one": 8, "multi": 20}[kind])
    s = batorball.shares(d)
    assert s["lost"]["n"] == s["won"]["n"] == len(won) and all(s[k]["bat"] + s[k]["ball"] == s[k]["n"] for k in s)
    # the winner of a match always comes out ahead of the loser on the two together: more runs for the balls and wickets
    if kind != "multi":
        ahead = sum(r.bat + r.bowl > 0 for r in d.itertuples() if r.won)
        assert ahead / len(won) > 0.9


def test_bat_or_ball_says_the_weaker_side_of_a_defeat(two):
    for r in batorball.table(two, ids(two, NAT)).head(60).itertuples():
        said = batorball.line(r)
        assert said.startswith(f"{r.team} {'won it' if r.won else 'lost it'}, ") and ("a little more the" if r.near else "mainly the") in said
        first = "batting" if r.mainly == "bat" else "bowling"
        assert f"the {first}: worth" in said
        v = r.bat if r.mainly == "bat" else r.bowl
        k = int(round(v))
        assert (f"{abs(k)} run" in said if k else "level with the usual" in said)


# --------------------------------------------------------------------------- N10 · best stretches
def _in_order(c, sec, side):
    """{player: their innings that count, in the order played}: (runs, out, balls, date, id) or (runs, wickets, balls, ...)."""
    pos = {r.match_id: i for i, r in enumerate(played(c, sec))}
    rows = defaultdict(list)
    when = dict(zip(c.matches.match_id, c.matches.date))
    if side == "bat":
        for r in c.batting.itertuples():
            if r.match_id in pos and r.did_bat and r.position <= 7:
                rows[r.player].append((pos[r.match_id], r.innings_no, r.runs, int(r.out), r.balls, when[r.match_id], r.match_id))
    else:
        for r in c.bowling.itertuples():
            if r.match_id in pos and r.balls >= 12:
                rows[r.player].append((pos[r.match_id], r.innings_no, r.runs, r.wickets, r.balls, when[r.match_id], r.match_id))
    return {p: sorted(v, key=lambda x: x[:2]) for p, v in rows.items()}


@pytest.mark.parametrize("sec, side, n", [("T20Is", "bat", 20), ("ODIs", "bat", 20), ("Tests", "bat", 20), ("Tests", "bowl", 20), ("ODIs", "bowl", 20), (FRA, "bat", 20), (DOM, "bowl", 20)])
def test_best_stretches_counted_again(two, sec, side, n):
    d = stretches.best(two, ids(two, sec), n, side)
    every = _in_order(two, sec, side)
    long_ = {p: v for p, v in every.items() if len(v) >= n}
    assert stretches.longest(two, ids(two, sec), side) == max(len(v) for v in every.values())
    assert set(d.player) <= set(long_) and (side == "bowl" or set(d.player) == set(long_))
    if d.empty:
        assert not long_
        return
    t20 = KIND[two.matches[two.matches.section == sec].format.iloc[0]] == "t20"
    best = {}
    for p, v in long_.items():
        got = []
        for i in range(len(v) - n + 1):
            w = v[i:i + n]
            runs, k, balls = (sum(x[j] for x in w) for j in (2, 3, 4))
            if side == "bat":
                avg = runs / max(k, 1)
                got.append((-(avg * (runs / balls * 100 if balls else 0) / 100 if t20 else avg), i))
            elif k:
                got.append((runs / k, i))
        if got:
            best[p] = min(got, key=lambda g: (round(g[0], 9), g[1]))
    assert set(best) == set(d.player)
    for r in d.itertuples():
        v, i = best[r.player]
        assert near(r.value, -v if side == "bat" else v, 1e-7), (r.player, r.value, v)
        w = every[r.player][i:i + n]
        assert (r.runs, r.balls) == (sum(x[2] for x in w), sum(x[4] for x in w)) and (r.first_id, r.last_id) == (w[0][6], w[-1][6])
        assert (r.start, r.end) == (w[0][5], w[-1][5])
        assert r.rank == 1 + sum((-x[0] > -v + 5e-7) if side == "bat" else (x[0] < v - 5e-7) for x in best.values())


# --------------------------------------------------------------------------- N16 · the great race
@pytest.mark.parametrize("sec, what, team", [("ODIs", "runs", ""), ("T20Is", "wickets", ""), (FRA, "runs", "Mumbai Indians"), (DOM, "runs", ""), ("Tests", "wickets", "India")])
def test_the_great_race_counted_again(two, sec, what, team):
    d = allrace.race(two, sec, what, team)
    m = {r.match_id: r for r in two.matches[two.matches.section == sec].itertuples()}
    seasons = sorted({str(r.season) for r in m.values()}, key=lambda s: min(r.date for r in m.values() if str(r.season) == s))
    assert d["by"] == "season" and d["steps"] == seasons and len(seasons) >= 2
    table = two.batting[two.batting.did_bat] if what == "runs" else two.bowling
    got = defaultdict(lambda: [0] * len(seasons))
    for r in table.itertuples():
        if r.match_id in m and (not team or r.team == team):
            got[r.player][seasons.index(str(m[r.match_id].season))] += getattr(r, what)
    total = {p: list(np.cumsum(v)) for p, v in got.items()}
    for p in d["players"]:
        assert p["v"] == total[p["player"]]
    shown = {p["player"] for p in d["players"]}
    lead = None
    for k in range(len(seasons)):
        now = sorted((v[k] for v in total.values() if v[k] > 0), reverse=True)
        top = [total[p][k] for p in d["places"][k]]
        assert top == now[:d["top"]] and set(d["places"][k]) <= shown        # everybody in the first ten of any season is on it, in order
        if d["places"][k] and d["places"][k][0] != lead:
            x = next(y for y in d["leaders"] if y["step"] == k)
            assert x["player"] == d["places"][k][0] and x["value"] == now[0] and x["passed"] == (lead or "")
            lead = d["places"][k][0]
    assert [p["v"][-1] for p in d["players"]] == sorted((p["v"][-1] for p in d["players"]), reverse=True)


# --------------------------------------------------------------------------- N15 · the map
@pytest.mark.parametrize("sec, team", [("Tests", "India"), ("ODIs", "England"), (FRA, "Mumbai Indians"), (DOM, "Kaveri")])
def test_the_map_counted_again(two, sec, team):
    d = wheremap.record(two, ids(two, sec), team)
    mine = [r for r in two.matches.itertuples() if r.section == sec and team in (r.home, r.away)]
    rows = d["places"] + ([d["nowhere"]] if d["nowhere"] else [])
    assert sum(r["played"] for r in rows) == len(mine) > 5
    assert sum(r["won"] for r in rows) == sum(r.winner == team for r in mine) and sum(r["lost"] for r in rows) == sum(bool(r.winner) and r.winner != team for r in mine)
    assert sum(r["drawn"] for r in rows) == sum(r.result_type == "draw" for r in mine)
    for r in rows:
        assert r["played"] == r["won"] + r["lost"] + r["drawn"] + r["tied"] + r["no_result"] == len(r["games"])
        assert near(r["pct"], r["won"] / (r["won"] + r["lost"]) * 100 if r["won"] + r["lost"] else None)
        assert [g["date"] for g in r["games"]] == sorted((g["date"] for g in r["games"]), reverse=True)
    national = sec in ("Tests", "ODIs")
    assert d["map"] == ("world" if national else "India")
    home = next(r for r in d["places"] if r["own"])
    assert home["played"] == sum(r.home == team and not r.neutral for r in mine)
    # every ground of a national side is on the map; a made-up county's town may not be known, and then says so by having no place
    if national:
        assert all(r["lat"] is not None and -90 <= r["lat"] <= 90 and -180 <= r["lon"] <= 180 for r in d["places"])


# --------------------------------------------------------------------------- N14 · since the last World Cup
@pytest.mark.parametrize("sec, team", [("Tests", "India"), ("ODIs", "England"), ("T20Is", "Australia"), (FRA, "Mumbai Indians"), (DOM, "Kaveri")])
def test_since_the_last_big_day_counted_again(two, sec, team):
    d = sincecup.since(two, sec, team)
    mine = [r for r in played(two, sec) if team in (r.home, r.away)]
    g = [r for r in mine if d["date"] is None or r.date > d["date"]]
    assert d["played"] == len(g) > 0
    if d["date"] is not None:            # the last one they've played since, and no later one is passed over in silence
        later = [x for x in sincecup.big_days(two, sec) if x["date"] > d["date"]]
        assert not any(r.date > x["date"] for x in later for r in mine) and bool(later) == bool(d["waiting"])
    rec = d["record"]
    assert (rec["won"], rec["lost"], rec["drawn"]) == (sum(r.winner == team and r.result_type == "win" for r in g), sum(bool(r.winner) and r.winner != team and r.result_type == "win" for r in g),
                                                     sum(r.result_type == "draw" for r in g))
    assert rec["played"] == rec["won"] + rec["lost"] + rec["drawn"] + rec["tied"] + rec["no_result"]
    for c in ("played", "won", "lost", "drawn", "tied", "no_result"):
        assert sum(r[c] for r in d["rows"]) == rec[c]
    # who has had each job in the last ten, counted from the cards: the first innings of the side in each match
    last = [r.match_id for r in g][-10:]
    first = {}
    for r in two.batting[two.batting.match_id.isin(last) & (two.batting.team == team)].itertuples():
        first[r.match_id] = min(first.get(r.match_id, 9), r.innings_no)
    where = {"Openers": (1, 2), "No. 3": (3,), "Nos. 4–5": (4, 5), "Nos. 6–7": (6, 7)}
    for j in d["jobs"]:
        if j["job"] not in where:
            continue
        use = Counter(r.player for r in two.batting[two.batting.match_id.isin(last) & (two.batting.team == team)].itertuples()
                      if r.innings_no == first[r.match_id] and r.position in where[j["job"]])
        assert j["of"] == len(last) and all(use[p["player"]] == p["games"] for p in j["players"])
        top = sorted(use.values(), reverse=True)[:j["places"]]
        assert [p["games"] for p in j["players"]] == top
        share = min(top) / len(last) if len(top) == j["places"] else 0
        assert near(j["share"], share * 100) and j["state"] == ("early" if len(last) < 4 else "settled" if share >= .7 else "nearly" if share >= .5 else "open")


# --------------------------------------------------------------------------- N11 · new faces
@pytest.mark.parametrize("sec, me, opp", [("Tests", "India", "England"), ("ODIs", "India", "Australia"), (FRA, "Mumbai Indians", "Chennai Super Kings"), (DOM, "Kaveri", "Gomti")])
def test_new_faces_counted_again(two, sec, me, opp):
    order = [r for r in played(two, sec) if opp in (r.home, r.away)]
    met = [i for i, r in enumerate(order) if me in (r.home, r.away)]
    d = newfaces.since(two, ids(two, sec), me, opp)
    if not met:
        assert d is None
        return
    last = order[met[-1]]
    old = [r for r in order if me in (r.home, r.away) and r.series_id == last.series_id] if last.series_id else [last]
    now = order[met[-1] + 1:][-5:]
    assert d["last_id"] == last.match_id and d["games_since"] == len(order) - met[-1] - 1 and d["now_games"] == len(now)

    def eleven(ms):
        c = Counter()
        for r in ms:
            c.update({p for p in two.batting[(two.batting.match_id == r.match_id) & (two.batting.team == opp)].player})
        return c
    a, b = eleven(old), eleven(now)
    if not now:
        assert not d["new"] and not d["gone"]
        return
    assert {x["player"]: x["games"] for x in d["new"]} == {p: n for p, n in b.items() if p not in a}
    assert {x["player"]: x["games"] for x in d["gone"]} == {p: n for p, n in a.items() if p not in b} and d["stayed"] == len(set(a) & set(b))
    here = set(ids(two, sec))
    for x in d["new"] + d["gone"]:
        mine = two.batting[two.batting.match_id.isin(here) & (two.batting.player == x["player"]) & (two.batting.team == opp) & two.batting.did_bat]
        assert x["innings"] == len(mine) and x["runs"] == sum(mine.runs) and near(x["average"], sum(mine.runs) / sum(mine.out) if sum(mine.out) else math.nan)
        assert (x["verdict"] == "early days") or max(x["innings"], x["spells"]) >= 5


# --------------------------------------------------------------------------- B2 · after a slump
def test_every_slump_counted_again(two, long_):
    """Innings by innings, as the definition says it: ten in a row under 60% (or over 150%) of everything before them, twenty
    innings or more behind those ten, the next ten looked at, and no innings used twice."""
    n = 0
    for career, sec in ((two, "ODIs"), (two, FRA), (two, "Tests"), (long_, "ODIs")):
        pos = {r.match_id: i for i, r in enumerate(played(career, sec))}
        whole = defaultdict(list)
        for r in career.batting.itertuples():
            if r.match_id in pos and r.did_bat:
                whole[r.player].append((pos[r.match_id], r.innings_no, r.runs, int(r.out), r.position))
        want = []
        for p, v in whole.items():
            v = sorted(v)
            if len(v) < 40 or np.median([x[4] for x in v]) > 7:
                continue
            i = 30
            while i + 10 <= len(v):
                a = lambda q: sum(x[2] for x in q) / max(sum(x[3] for x in q), 1)   # noqa: E731
                usual, ten, nxt = a(v[:i - 10]), a(v[i - 10:i]), a(v[i:i + 10])
                if usual > 0 and (ten < .6 * usual or ten > 1.5 * usual):
                    want.append((p, "slump" if ten < .6 * usual else "patch", round(usual, 6), round(ten, 6), round(nxt, 6)))
                    i += 10
                else:
                    i += 1
        h = slumps.history(career, ids(career, sec))
        got = [(r.player, r.kind, round(r.usual, 6), round(r.then, 6), round(r.after, 6)) for r in h.itertuples()]
        assert sorted(got) == sorted(want), sec
        n += len(got)
        for kind in ("slump", "patch"):
            nx = slumps.usual_next(h, kind)
            q = [x for x in want if x[1] == kind]
            assert (nx is None) == (len(q) < 10)
            if nx:
                share = sorted(x[4] / x[2] for x in q)
                assert nx["n"] == len(q) and near(nx["share"], float(np.median(share)) * 100, 1e-6) and near(nx["back"] + nx["part"] + nx["still"], 100.0)
    assert n > 60


def test_who_is_in_a_slump_now(two, long_):
    n = 0
    for career, sec in ((two, "ODIs"), (long_, "ODIs")):
        d = slumps.now(career, ids(career, sec))
        when = dict(zip(career.matches.match_id, career.matches.date))
        order = {r.match_id: i for i, r in enumerate(played(career, sec))}
        a = lambda q: sum(x[2] for x in q) / max(sum(x[3] for x in q), 1)   # noqa: E731
        whole = defaultdict(list)
        for x in career.batting.itertuples():
            if x.match_id in order and x.did_bat:
                whole[x.player].append((order[x.match_id], x.innings_no, x.runs, int(x.out), when[x.match_id], x.position))
        want = {}
        for p, v in whole.items():
            v.sort()
            if len(v) >= 30 and np.median([x[5] for x in v]) <= 7 and (career.matches.date.max() - v[-1][4]).days <= 365 and a(v[:-10]) > 0:
                usual, ten = a(v[:-10]), a(v[-10:])
                if ten < .6 * usual or ten > 1.5 * usual:
                    want[p] = ("slump" if ten < .6 * usual else "patch", usual, ten, len(v))
        assert {r.player for r in d.itertuples()} == set(want)
        for r in d.itertuples():
            k, usual, ten, inns = want[r.player]
            assert r.kind == k and near(r.usual, usual) and near(r.then, ten) and r.innings == inns
        assert list(d.depth) == sorted(d.depth)
        n += len(d)
    assert n >= 3


# --------------------------------------------------------------------------- B11 · in trouble
@pytest.mark.parametrize("sec", ALL)
def test_innings_in_trouble_counted_again(two, sec):
    here = set(ids(two, sec))
    fall = {(r.match_id, r.innings_no, r.wicket): r.score for r in two.fow.itertuples() if r.match_id in here}
    low = {w: float(np.quantile(v, .25)) for w in range(1, 11) if len(v := [v for k, v in fall.items() if k[2] == w]) >= 8}      # (the lowest quarter of the scores at that wicket)
    got = defaultdict(lambda: dict(i=[], o=[]))
    for r in two.batting.itertuples():
        if r.match_id in here and r.did_bat and 4 <= r.position <= 8:
            at = fall.get((r.match_id, r.innings_no, r.position - 2))
            if at is not None and r.position - 2 in low:
                got[r.player]["i" if at < low[r.position - 2] else "o"].append((r.runs, bool(r.out), r.match_id, at))
    t = trouble.table(two, list(here))
    bats = whatfor.who(two, [sec], "bat")      # (the list judges batting: only those in a side to bat)
    assert set(t.player) == {p for p, v in got.items() if len(v["i"]) >= 5 and p in bats} and len(t) > 0
    avg = lambda v: sum(x[0] for x in v) / sum(x[1] for x in v) if sum(x[1] for x in v) else math.nan   # noqa: E731
    for r in t.itertuples():
        i, o = got[r.player]["i"], got[r.player]["o"]
        assert (r.inns, r.runs, r.outs, r.other_inns) == (len(i), sum(x[0] for x in i), sum(x[1] for x in i), len(o))
        assert near(r.average, avg(i)) and near(r.otherwise, avg(o))
        hi = max(x[0] for x in i)
        assert r.best.rstrip("*") == str(hi)
    assert list(t.expect) == sorted(t.expect, reverse=True) and (t.expect >= 0).all()
    # the best rescue innings: the biggest scores of the ones begun in trouble, with how that match ended for their side
    res = trouble.rescues(two, list(here))
    every = sorted((x[0] for v in got.values() for x in v["i"]), reverse=True)
    assert [int(x) for x in res.runs] == every[:len(res)] and len(res) == 12
    win = {r.match_id: (r.winner, r.result_type) for r in two.matches.itertuples()}
    for r in res.itertuples():
        w, k = win[r.match_id]
        assert r.result == ("won" if w == r.team else "lost" if w else {"draw": "drawn", "tie": "tied"}.get(k, k))


def test_in_trouble_is_the_same_everywhere(two):
    """24 December (the owner: "wherever it's based on when they come did u fix the format wise numbers"): three pages had three rules for a side in trouble. Now it's the
    lowest quarter of the scores at that wicket in that competition, everywhere: the first scoreboard on a player's page, their best rescue innings, and Under pressure."""
    from ccstats import walkin as WK
    from server import playerpage as PP
    seen = 0
    for secs in (["Tests"], ["T20Is"], ["Tests", "ODIs", "T20Is"]):
        here = [i for s in secs for i in ids(two, s)]
        b = trouble.innings(two, here)
        assert (b.trouble == (WK.quarter(two, b.assign(came_in_wickets=b.down, came_in_score=b["at"])) == 0)).all() and b.position.between(4, 8).all()
        res = trouble.rescues(two, here)
        for p in list(dict.fromkeys(res.player))[:4]:
            page = PP.page(two, p, "|".join(secs), "")["batting"]["came_in"]
            mine = b[(b.player == p) & b.trouble]
            assert [r["score"].rstrip("*") for r in page["rescue"]] == [str(x) for x in sorted(mine.runs.astype(int), reverse=True)[:5]]
            on = {(r.match_id, f"{int(r.runs)}{'' if r.out else '*'}") for r in res[res.player == p].itertuples()}
            assert len(on) > 5 or on <= {(r["id"], r["score"]) for r in page["rescue"]}
            low = [i for i in mine.itertuples() if i.position > 2]
            assert (page["boards"][0] or dict(n=0))["n"] >= len(low)
            seen += 1
    assert seen >= 9


# --------------------------------------------------------------------------- B4 · pairs
def test_the_stand_to_expect_counted_again(two):
    from ccstats.partnerships import stands as every_stand
    for sec in ("ODIs", FRA):
        s = [r for r in every_stand(two, ids(two, sec)).itertuples() if r.known]
        by = defaultdict(list)
        for r in s:
            by[r.wicket].append(r.runs)
        mean = {w: sum(v) / len(v) for w, v in by.items()}
        over = defaultdict(list)
        for r in s:
            for p in (r.batter1, r.batter2):
                over[p].append(r.runs - mean[r.wicket])
        fx = stands.effects(two, ids(two, sec))
        assert all(near(fx["usual"][w], mean[w]) for w in mean) and set(fx["adds"]) == set(over)
        assert all(near(fx["adds"][p], sum(v) / (len(v) + 20), 1e-7) and fx["n"][p] == len(v) for p, v in over.items())
        team = "India" if sec == "ODIs" else "Mumbai Indians"
        d = stands.pairs(two, ids(two, sec), team)
        n = len({*d.a, *d.b})
        assert len(d) == n * (n - 1) // 2 and len(d) > 10            # every two of them, once
        mine = Counter(tuple(sorted((r.batter1, r.batter2))) for r in s if r.team == team)
        runs = defaultdict(int)
        for r in s:
            if r.team == team:
                runs[tuple(sorted((r.batter1, r.batter2)))] += r.runs
        for r in d.itertuples():
            k = tuple(sorted((r.a, r.b)))
            assert r.stands == mine[k] and r.runs == runs[k]
            assert near(r.expect, max(mean.get(r.wicket, np.mean(list(mean.values()))) + fx["adds"].get(r.a, 0) + fx["adds"].get(r.b, 0) + r.own, 0), 1e-7)
            assert not (r.stands == 0 and r.own)                     # a pair never seen together gets nothing for being a pair


# --------------------------------------------------------------------------- jobs
def test_who_did_each_job_counted_again(two):
    for sec, team in (("Tests", "India"), (FRA, "Mumbai Indians")):
        got = Counter((r.job, r.player) for r in jobs.holders(two, ids(two, sec), team).itertuples())
        want = Counter()
        for mid in ids(two, sec):
            b = [r for r in two.batting[(two.batting.match_id == mid) & (two.batting.team == team)].itertuples()]
            if not b:
                continue
            first = min(r.innings_no for r in b)
            for r in b:
                if r.innings_no == first and r.position in range(1, 12):
                    want[(JOB_OF_PLACE.get(r.position, "The tail"), r.player)] += 1
            w = [r for r in two.bowling[(two.bowling.match_id == mid) & (two.bowling.team == team)].itertuples()]
            if w:
                first = min(r.innings_no for r in w)
                for k, r in enumerate([r for r in w if r.innings_no == first], 1):
                    want[("New ball" if k <= 2 else "First change" if k <= 4 else "The rest", r.player)] += 1
        assert got == want and len(got) > 20

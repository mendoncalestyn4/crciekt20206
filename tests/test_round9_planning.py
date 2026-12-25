"""Round 9: the features that plan a match (the XI lab, Knocking on the door, the bowling plan, the chase with the time left, the
captain's handbook, scouting that checks itself), counted a second way and tried at their edges, on two made-up seasons of
every kind of cricket."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import bowlplan as BP
from ccstats import handbook as HB
from ccstats import knocking as KN
from ccstats import matchplan as MP
from ccstats import scoutcheck as CK
from ccstats import scouting as SC
from ccstats import stillplaying as SP
from ccstats import timeleft as TL
from ccstats import winprob as WP
from ccstats import worth as W
from ccstats.loader import Career
from ccstats.records import by_played
from ccstats.stats import KIND

SIDES = [("Tests", "India"), ("ODIs", "England"), ("T20Is", "Australia"), ("Indian Premier League", "Mumbai Indians"), ("Ranji Trophy", "Kaveri")]


@pytest.fixture(scope="module")
def two():
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def ids(c, sec):
    return list(c.matches[c.matches.section == sec].match_id)


# --------------------------------------------------------------------------- what a player is worth
@pytest.mark.parametrize("sec", ["Tests", "ODIs", "T20Is", "Indian Premier League"])
def test_the_usual_player_counted_again(two, sec):
    here, u = set(ids(two, sec)), W.usual(two, sec)
    b = [r for r in two.batting.itertuples() if r.match_id in here and r.did_bat]
    for slot in range(1, 12):
        q = [r for r in b if r.position == slot]
        runs, balls, outs = (sum(getattr(r, c) for r in q) for c in ("runs", "balls", "out"))
        s = u["slot"].loc[slot]
        if outs and balls:
            assert s.avg == pytest.approx(runs / outs) and s.rpb == pytest.approx(runs / balls) and s.opb == pytest.approx(outs / balls)
        assert s.balls == pytest.approx(balls / (2 * len(here))) and s.outs == pytest.approx(outs / (2 * len(here)))
    w = [r for r in two.bowling.itertuples() if r.match_id in here and r.balls > 0]
    assert u["bowl"]["avg"] == pytest.approx(sum(r.runs for r in w) / sum(r.wickets for r in w)) and u["bowl"]["rpb"] == pytest.approx(sum(r.runs for r in w) / sum(r.balls for r in w))


def test_the_usual_player_before_any_bowler_has_a_wicket():
    """Found on 23 December (a warning in the tests' own log): a competition whose bowlers have no wicket yet divided by nothing, so every player's
    worth there was no number. Every competition of the test scorecards, each on its own first match, and one with its wickets taken away."""
    from serverkit import FIXTURES
    c = Career.build("First matches", [(f.name, f.read_bytes()) for f in FIXTURES])
    for sec, g in c.matches.sort_values("date").groupby("section"):
        first = Career.build("One", [(n, t.encode()) for n, t in c.texts.items() if n in set(c.matches[c.matches.match_id == g.match_id.iloc[0]].source)])
        for none_yet in (False, True):
            if none_yet:
                first = Career.build("One", [(n, t.encode()) for n, t in first.texts.items()])
                first.bowling["wickets"] = 0
            with np.errstate(all="raise"):
                u = W.usual(first, sec)
            assert all(np.isfinite(u["regular"][k]) for k in ("avg", "rpb", "wpb")) and np.isfinite(u["bowls"].to_numpy(dtype=float)).all(), (sec, none_yet)


@pytest.mark.parametrize("sec, team", SIDES)
def test_an_elevens_strength_is_the_sum_of_its_players(two, sec, team):
    bk = W.book(two, sec)
    xi = W.xis(two, sec, team, 1)[-1]
    e = W.eleven(bk, xi)
    assert len(e["rows"]) == 11 and {r["player"] for r in e["rows"]} == set(xi) and [r["slot"] for r in e["rows"]] == list(range(1, 12))
    assert e["strength"] == pytest.approx(sum(r["bat"] + r["bowl"] for r in e["rows"]) + e["short"]) == pytest.approx(e["batting"] + e["bowling"])
    main = [r for r in e["rows"] if r["main"]]
    assert len(main) == min(e["bowlers"], bk["u"]["main"]) and all(bk["rows"][r["player"]].bowls for r in main) and all(r["bowl"] == 0 for r in e["rows"] if not r["main"])
    # worked out by hand for the batters: what they'd score above the usual one in that place, off the balls it gets
    cost = {"t20": 5.6, "one": 8.8}
    for r in e["rows"]:
        p, s = bk["rows"][r["player"]], bk["u"]["slot"].loc[r["slot"]]
        want = (p.avg - s.avg) * s.outs if bk["u"]["kind"] == "multi" else ((p.rpb - s.rpb) - (p.opb - s.opb) * cost[bk["u"]["kind"]]) * s.balls
        assert r["bat"] == pytest.approx(want)
    # nobody in for nobody: an eleven of usual players is worth nothing more or less
    assert W.eleven(bk, [f"Nobody {k}" for k in range(11)])["batting"] == 0


def test_a_short_record_is_pulled_towards_the_usual_and_a_long_one_hardly(two):
    sec = "T20Is"
    L, k = W.levels(two, sec), W.SETTLE["t20"]
    own = two.batting[two.batting.match_id.isin(ids(two, sec)) & two.batting.did_bat].groupby("player").agg(r=("runs", "sum"), o=("out", "sum"))
    place = W.usual(two, sec)["place"].avg
    seen = 0
    for p, x in own[own.o > 0].iterrows():
        a, plain, usual = L.avg[p], x.r / x.o, place.loc[int(min(max(round(L.place[p]), 1), 11))]
        start = (a * (x.o + k["outs"]) - x.r) / k["outs"]           # what they started from
        assert 0.4 * usual < start < 1.5 * usual, (p, start, usual)
        assert min(plain, start) - 1e-9 <= a <= max(plain, start) + 1e-9
        assert abs(a - start) == pytest.approx(abs(plain - start) * x.o / (x.o + k["outs"]))
        seen += 1
    assert seen > 60


def test_a_chance_moved_by_runs_stays_a_chance():
    for p in (0.03, 0.2, 0.5, 0.8, 0.97):
        last = 0.0
        for runs in range(-60, 61, 5):
            q = W.shifted(p, runs, 0.66)
            assert 0 < q < 1 and q > last
            last = q
        assert W.shifted(p, 0, 0.66) == pytest.approx(p)
    assert W.shifted(.5, 1, .66) - .5 == pytest.approx(.0066, rel=.01)


@pytest.mark.parametrize("sec, team", SIDES)
def test_the_chance_knows_your_eleven_and_names_who_moves_it(two, sec, team):
    m = two.matches[two.matches.section == sec]
    opp = next(t for t in sorted(set(m.home)) if t != team)
    now = WP.predict(two, m.match_id, team, opp, "home")
    st = now["elevens"]
    assert now["steps"][-1][0] == "The two elevens" and now["win"] + now["draw"] + now["lose"] == pytest.approx(100)
    # twelve elevens picked at random: the stronger one always has the better chance
    bk, last = W.book(two, sec), W.xis(two, sec, team, 1)[-1]
    rng, names = np.random.default_rng(1), sorted(p for p in bk["rows"] if bk["rows"][p].games)
    some = [list(rng.choice(names, 11, replace=False)) for _ in range(12)]
    got = sorted((W.eleven(bk, x)["strength"], WP.predict(two, m.match_id, team, opp, "home", xi=x)["win"]) for x in some)
    assert all(b >= a - 1e-9 for (_, a), (_, b) in zip(got, got[1:])) and got[-1][1] > got[0][1]
    same = WP.predict(two, m.match_id, team, opp, "home", xi=list(last))
    assert same["win"] == pytest.approx(now["win"])
    mv = now["movers"]
    for mine in (True, False):
        g = [x for x in mv if x["mine"] == mine]
        assert len(g) == 3 and [abs(x["points"]) for x in g] == sorted((abs(x["points"]) for x in g), reverse=True)
        worth = {r["player"]: r["worth"] for r in st["mine" if mine else "theirs"]["rows"]}
        assert {x["player"] for x in g} <= set(worth)
        for x in g:         # a player worth more than usual helps their own side, never the other
            assert x["points"] * worth[x["player"]] * (1 if mine else -1) >= 0


def test_how_well_the_elevens_have_done_counted_again(two):
    sec = "Indian Premier League"
    got = W.tested(two, sec, skip=40)
    v = W.before(two, sec)
    m = two.matches[two.matches.section == sec].sort_values(["date", "match_id"]).reset_index(drop=True)
    n = right = 0
    for i, r in enumerate(m.itertuples()):
        if i >= 40 and r.result_type == "win" and v.get((r.match_id, r.home)) and v.get((r.match_id, r.away)):
            gap = v[(r.match_id, r.home)][0] - v[(r.match_id, r.away)][0]
            if gap:
                n, right = n + 1, right + ((gap > 0) == (r.winner == r.home))
    assert got["games"] == n >= 50 and got["right"] == pytest.approx(100 * right / n)


@pytest.mark.parametrize("sec, team", SIDES)
def test_everybody_put_in_every_place_at_once_is_the_same_as_one_eleven_at_a_time(two, sec, team):
    bk, xi = W.book(two, sec), W.xis(two, sec, team, 1)[-1]
    names = sorted(p for p in bk["rows"] if p not in xi)[::7] + ["Nobody At All"]
    for k in range(11):
        ten = xi[:k] + xi[k + 1:]
        got = W.with_each(bk, ten, names)
        assert set(got) == set(names)
        for p in names:
            e = W.eleven(bk, ten + [p])
            assert got[p] == pytest.approx((e["batting"], e["bowling"])), (xi[k], p)
    # short of bowlers too (a side of batters), and an eleven with places still empty
    bats = [p for p in names[:-1] if not bk["rows"][p].bowls][:7]
    for p, (a, b) in W.with_each(bk, bats, names[:40]).items():
        if p not in bats:
            e = W.eleven(bk, bats + [p])
            assert (a, b) == pytest.approx((e["batting"], e["bowling"]))


# --------------------------------------------------------------------------- who is still playing
def test_still_playing_counted_again(two):
    for sec, team in SIDES:
        m = two.matches
        here = m[(m.section == sec) & ((m.home == team) | (m.away == team))]
        day = here.date.max()
        when = dict(zip(m.match_id, m.date))
        last, side = {}, defaultdict(lambda: pd.Timestamp.min)
        for r in two.batting.itertuples():
            d = when[r.match_id]
            side[r.team] = max(side[r.team], d)
            if r.player not in last or (d, r.match_id) >= last[r.player][:2]:
                last[r.player] = (d, r.match_id, r.team)
        want = {p for p, (d, _, t) in last.items() if (day - d).days <= 365 or ((day - d).days <= 730 and (side[t] - d).days <= 120)}
        assert SP.playing(two, sec, team) == want and len(want) > 50
        # (one who hasn't played for their side in its last months, while it went on without them, isn't playing)
        gone = [p for p, (d, _, t) in last.items() if (day - d).days > 365 and (side[t] - d).days > 120]
        assert not set(gone) & SP.playing(two, sec, team)


# --------------------------------------------------------------------------- knocking on the door
@pytest.mark.parametrize("sec, team", SIDES + [("ODIs", "India"), ("T20Is", "New Zealand"), ("Indian Premier League", "Chennai Super Kings")])
def test_knocking_every_change_is_one_worth_making(two, sec, team):
    """Out: only somebody in the last eleven, once. In: only somebody outside it who still plays, once, at the same job and better
    at it; the eleven stronger for it; and with it a keeper and as many bowlers as before."""
    got = KN.look(two, team, sec)
    last = W.xis(two, sec, team, 1)[-1]
    bk, playing = W.book(two, sec), SP.playing(two, sec, team)
    own, away = KN.pool(two, sec, team)
    was = W.eleven(bk, last)
    outs, ins, least = [], [], KN.LEVEL[bk["u"]["kind"]]
    for x in got["places"]:
        assert x["player"] in last
        outs.append(x["player"])
        ins.append(x["best"])
        assert x["rows"][0]["player"] == x["best"]
        for r in x["rows"]:
            assert r["player"] not in last and (r["player"] in own or r["player"] in away) and r["player"] in playing
            new = W.eleven(bk, [r["player"] if p == x["player"] else p for p in last])
            bat, bowl = new["batting"] - was["batting"], new["bowling"] - was["bowling"]
            assert r["bat"] == pytest.approx(bat) and r["bowl"] == pytest.approx(bowl) and new["strength"] - was["strength"] == pytest.approx(r["gain"]) and r["gain"] >= least
            # said (and put in order) at the job of the place alone: a bowler's by bowling, a batter's by batting
            if x["job"] == "bowl":
                assert r["own"] == pytest.approx(bowl) and bowl >= least and bk["rows"][r["player"]].bowls
            elif x["job"] == "bat":
                assert r["own"] == pytest.approx(bat) and bat >= least
            else:
                assert r["own"] == pytest.approx(bat + bowl)
            assert new["bowlers"] >= min(was["bowlers"], bk["u"]["main"])
        rest = [r["own"] for r in x["rows"][1:]]
        assert rest == sorted(rest, reverse=True)
    assert len(set(outs)) == len(outs) and len(set(ins)) == len(ins)
    first = [x["rows"][0]["own"] for x in got["places"]]
    assert first == sorted(first, reverse=True)
    keep = SC._keepers(two)
    if set(last) & keep:
        for x in got["places"]:
            assert ({x["best"] if p == x["player"] else p for p in last}) & keep


def test_knocking_and_the_lab_give_the_same_answer(two):
    from server import xilab
    n = 0
    for sec, team in SIDES:
        teams = sorted(set(two.matches[two.matches.section == sec].home))
        lab = xilab.lab(two, sec, team, {}, teams)
        door = {(x["player"], x["best"]) for x in KN.look(two, team, sec)["places"]}
        swaps = {(s["out"], s["player"]) for s in lab["swaps"]}
        assert swaps <= door and len(door) - len(swaps) <= 2, (sec, team, door, swaps)       # (the lab leaves out what moves the chance by nothing)
        n += len(swaps)
        assert lab["same"] and lab["moved"] == pytest.approx(0) and len(lab["rows"]) == 11
        assert not {b["player"] for b in lab["bench"]} & set(lab["xi"])
    assert n >= 3


def test_the_strongest_eleven_is_never_weaker_and_keeps_its_shape(two):
    for sec, team in SIDES:
        bk, last = W.book(two, sec), W.xis(two, sec, team, 1)[-1]
        own, away = KN.pool(two, sec, team)
        best = KN.strongest(two, sec, team, last, list(own) + list(away))
        a, b = W.eleven(bk, last), W.eleven(bk, best)
        assert len(set(best)) == 11 and b["strength"] >= a["strength"] - 1e-9 and b["bowlers"] >= min(a["bowlers"], bk["u"]["main"])
        assert not KN.changes(two, sec, team, best, [p for p in [*own, *away] if p not in best])        # nothing left that helps


# --------------------------------------------------------------------------- the XI lab
def test_the_lab_at_its_edges(two):
    from server import xilab
    sec, team = "ODIs", "India"
    teams = sorted(set(two.matches[two.matches.section == sec].home))
    last = W.xis(two, sec, team, 1)[-1]
    bat = [p for p in last if not W.book(two, sec)["rows"][p].bowls]
    lab = xilab.lab(two, sec, team, dict(xi="|".join(bat)), teams)
    assert len(lab["rows"]) == len(bat) < 11 and any("pick" in w for w in lab["warn"]) and any("bowler" in w for w in lab["warn"]) and lab["add"]
    assert [x["runs"] for x in lab["add"]] == sorted((x["runs"] for x in lab["add"]), reverse=True)
    # a name typed that nobody has, one given twice, more than eleven, an opponent that isn't here: none of them breaks it
    odd = xilab.lab(two, sec, team, dict(xi="|".join([*last, "Nobody At All", last[0], "Another One"]), opp="Atlantis", at="on the moon", start="somehow"), teams)
    assert odd["xi"] and set(odd["xi"]) == set(last) and odd["opp"] in teams and odd["venue"] in ("home", "away", "neutral") and odd["start"] == "last"
    for w in xilab.find(two, sec, team, last[0][:4]):
        assert last[0][:4].lower() in w["player"].lower()
    assert xilab.find(two, sec, team, "x") == [] and xilab.find(two, sec, team, "") == []
    # the best swap for every place is worth the points it says
    full = xilab.lab(two, sec, team, {}, teams)
    m = two.matches[two.matches.section == sec]
    for s in full["swaps"]:
        p = WP.predict(two, m.match_id, team, full["opp"], full["venue"], xi=[s["player"] if x == s["out"] else x for x in full["xi"]])
        assert p["win"] - full["chance"]["win"] == pytest.approx(s["points"], abs=0.35), s


# --------------------------------------------------------------------------- the bowling plan
@pytest.mark.parametrize("sec, team", SIDES)
def test_the_bowling_plan_can_be_bowled(two, sec, team):
    d = BP.plan(two, sec, team)
    if d["none"]:
        assert not d["bowlers"]
        return
    names = [b["player"] for b in d["bowlers"]]
    bk = W.book(two, sec)
    side = {r.player for r in MP.current_side(two, set(ids(two, sec)), team).itertuples()}
    assert set(names) <= side and len(set(names)) == len(names) <= 5 and all(bk["rows"][p].bowls for p in names)
    # the five best of the side as it is now
    can = sorted((p for p in side if p in bk["rows"] and bk["rows"][p].bowls), key=lambda p: -bk["rows"][p].bowl_all)
    assert set(names) == set(can[:5]) and {o["player"] for o in d["others"]} == set(can[5:])
    if d["order"]:
        n = {"one": 50, "t20": 20}[d["kind"]]
        assert len(d["order"]) == n and all(a != b or not a for a, b in zip(d["order"], d["order"][1:])), "nobody twice running"
        if len(names) == 5:
            assert max(Counter(d["order"]).values()) == n // 5 and "" not in d["order"]
            assert {d["order"][0], d["order"][1]} == set(names[:2])                 # the new-ball pair starts
        for b in d["bowlers"]:
            assert b["balls"] == d["order"].count(b["player"]) * 6
    # (never more than ten wickets: an attack that would take more has them all out sooner)
    part = min(1.0, 10 / sum(bk["rows"][b["player"]].wpb * b["balls"] for b in d["bowlers"])) if d["kind"] != "multi" else 1.0
    for b in d["bowlers"]:
        r = bk["rows"][b["player"]]
        assert b["runs"] == pytest.approx(r.bowl_rpb * b["balls"] * part) and b["wickets"] == pytest.approx(r.wpb * b["balls"] * part)
    assert d["wickets"] <= 10
    assert d["runs"] == pytest.approx(sum(b["runs"] for b in d["bowlers"])) and d["balls"] == sum(b["balls"] for b in d["bowlers"])


@pytest.mark.parametrize("name", ["9_sep_2026-eng_v_pak_3rd_tst.txt", "16_may_2026-ban_v_pak_2nd_tst.txt", "10_jul_2026-wrc_v_glc_blast_-_s.txt"])
def test_a_bowling_plan_never_takes_more_than_ten_wickets(name):
    """24 December, a career of one match: "About 249 for 11 for an innings". An attack that would take more than ten has them all out sooner: fewer overs in
    a multi-day match, and the runs until then."""
    from serverkit import FIXTURES
    f = next(p for p in FIXTURES if p.name == name)
    c = Career.build("one", [(f.name, f.read_bytes())])
    m = c.matches.iloc[0]
    for team in (m.home, m.away):
        d = BP.plan(c, m.section, team)
        if d["none"]:
            continue
        rows = W.book(c, m.section)["rows"]
        all_ = sum(rows[b["player"]].wpb * b["balls"] for b in d["bowlers"])
        assert d["wickets"] <= 10 and d["wickets"] == pytest.approx(sum(b["wickets"] for b in d["bowlers"])), (team, d["wickets"])
        assert d["runs"] == pytest.approx(sum(b["runs"] for b in d["bowlers"])) and all(b["balls"] % 6 == 0 and b["overs"] == b["balls"] / 6 for b in d["bowlers"])
        if d["kind"] == "multi":
            assert all_ <= 11.5, "the overs are cut to about as many as ten wickets take"


def test_the_over_by_over_orders_are_full_spells_with_nobody_twice_running():
    for order, n in ((BP.T20_ORDER, 20), (BP.ONE_ORDER, 50)):
        assert len(order) == n and set(Counter(order).values()) == {n // 5} and all(a != b for a, b in zip(order, order[1:]))


# --------------------------------------------------------------------------- the chase with the time left
@pytest.fixture(scope="module")
def chase(two):
    return TL.model(two, "Tests")


def test_every_last_innings_counted_again(two):
    m = {r.match_id: r for r in two.matches.itertuples() if KIND[r.format] == "multi" and not r.rain and r.result_type in ("win", "draw")}
    inns = defaultdict(list)
    for r in two.innings.sort_values("innings_no").itertuples():
        if r.match_id in m:
            inns[r.match_id].append(r)
    d = TL.last_innings(two)
    want = {}
    for mid, v in inns.items():
        if len(v) == 4 and v[3].balls > 0:
            chaser = v[3].team
            target = sum(r.runs for r in v[:3] if r.team != chaser) - sum(r.runs for r in v[:3] if r.team == chaser) + 1
            if target >= 1:
                want[mid] = (target, v[3].runs, "chased" if m[mid].winner == chaser else "held" if m[mid].result_type == "draw" else "bowled out")
    assert {r.match_id: (r.target, r.runs, r.result) for r in d.itertuples()} == want and len(want) > 50
    for r in d.itertuples():
        assert r.result != "chased" or r.runs >= r.target
        assert r.left >= r.overs - 1e-9 and len(r.falls) <= 10


def test_more_runs_less_time_or_fewer_wickets_never_make_winning_likelier(chase):
    for down in (0, 3, 6, 9):
        for left in (10, 40, 90, 150):
            wins = [TL.chase(chase, need, down, left)["win"] for need in range(5, 500, 15)]
            assert all(b <= a + 1e-6 for a, b in zip(wins, wins[1:])), (down, left)
    for need in (40, 150, 300):
        for down in (0, 4, 8):
            wins = [TL.chase(chase, need, down, left)["win"] for left in range(1, 160, 6)]
            assert all(b >= a - 1e-6 for a, b in zip(wins, wins[1:])), (need, down)
        for left in (30, 100):
            wins = [TL.chase(chase, need, down, left)["win"] for down in range(10)]
            assert all(b <= a + 1e-6 for a, b in zip(wins, wins[1:])), (need, left)


def test_a_chase_always_adds_up_and_ends_where_it_must(chase):
    for need in (1, 7, 80, 240, 600):
        for down in range(10):
            for left in (0, 1, 15, 60, 140):
                p = TL.chase(chase, need, down, left)
                assert sum(p.values()) == pytest.approx(100) and all(-1e-9 <= v <= 100 + 1e-9 for v in p.values())
    assert TL.chase(chase, 0, 5, 20) == dict(win=100.0, draw=0.0, lose=0.0) and TL.chase(chase, 50, 5, 0) == dict(win=0.0, draw=100.0, lose=0.0)
    assert TL.chase(chase, 6, 1, 60)["win"] > 90 and TL.chase(chase, 500, 8, 60)["win"] < 3
    near = TL.alike(chase, 200, 3, 60)
    assert near["n"] == near["won"] + near["drawn"] + near["lost"] <= TL.ALIKE


def test_how_long_a_match_lasts_counted_again(two):
    for sec in ("Tests", "Ranji Trophy", "County Championship · Division 1"):
        m = two.matches[(two.matches.section == sec) & ~two.matches.rain.astype(bool) & (two.matches.result_type != "no result")]
        tot = [g.balls.sum() for _, g in two.innings[two.innings.match_id.isin(m.match_id)].groupby("match_id") if len(g) == 4]
        d = TL.length(two, sec)
        if len(tot) >= TL.LENGTH_FROM:
            assert d["own"] and d["matches"] == len(tot) and d["overs"] == int(round(np.percentile(tot, 99) / 6))
        assert 250 < d["overs"] < 500


# --------------------------------------------------------------------------- the captain's handbook
@pytest.mark.parametrize("sec", ["Tests", "ODIs", "T20Is", "Indian Premier League", "Ranji Trophy"])
def test_the_handbooks_rules_counted_again(two, sec):
    d = HB.rules(two, sec)
    r = {x["key"]: x for x in d["rules"]}
    m = two.matches[two.matches.section == sec]
    win = m[m.result_type == "win"]
    assert d["matches"] == len(m) and [bool(x["need"]) for x in d["rules"]] == sorted(bool(x["need"]) for x in d["rules"])
    for x in d["rules"]:
        assert (x["say"] and x["sure"] in ("very sure", "fairly sure", "a hint") and not x["need"]) or (x["need"] >= 1 and x["needs"] and not x["say"]), x
        assert "nan" not in x["say"].lower() and "None" not in x["say"]
    at_home = win[~win.neutral.astype(bool)]
    if not r["home"]["need"]:
        k = int((at_home.winner == at_home.home).sum())
        assert r["home"]["n"] == len(at_home) and f"won {k / len(at_home) * 100:.0f}% of" in r["home"]["say"]
    least, winner = HB.HAUL[d["kind"]], dict(zip(win.match_id, win.winner))
    winner |= dict.fromkeys(m.match_id[m.result_type == "draw"], "")          # (a draw is a match not won)
    hauls = {(w.match_id, w.team) for w in two.bowling.itertuples() if w.match_id in winner and w.wickets >= least}
    assert r["haul"]["n"] == len(hauls)
    if not r["haul"]["need"]:
        assert f"wins {sum(winner[a] == t for a, t in hauls) / len(hauls) * 100:.0f}% of the time" in r["haul"]["say"]
    big = {(b.match_id, b.team) for b in two.batting.itertuples() if b.match_id in winner and b.runs >= HB.BIG[d["kind"]]}
    assert r["big"]["n"] == len(big)
    if d["kind"] != "multi" and not r["toss"]["need"]:
        first = {}
        for i in two.innings.sort_values("innings_no").itertuples():
            first.setdefault(i.match_id, i.team)
        k = sum(first[a] == w for a, w in winner.items())
        assert r["toss"]["n"] == len(winner) and f"won {k / len(winner) * 100:.0f}% of" in r["toss"]["say"]


def test_how_sure_a_rule_is_goes_by_how_many_matches():
    assert HB.how_sure(10, 20) == "a hint" and HB.how_sure(60, 120) == "fairly sure" and HB.how_sure(600, 1200) == "very sure"
    # a share that could be half is never called an edge, and one close to half for sure doesn't matter
    assert HB._edge(11, 20, "no", "yes").startswith("too few") and HB._edge(1010, 2000, "no", "yes") == "no" and HB._edge(1200, 2000, "no", "yes") == "yes"


# --------------------------------------------------------------------------- scouting that checks itself
def test_what_scouting_makes_of_an_average_is_its_own_conversion(two):
    for sec, team in (("Tests", "India"), ("Indian Premier League", "Mumbai Indians")):
        for c in CK.conversions(two, team, sec):
            k = SC.conversion(two, sec, c["feeder"])
            assert c["fifty"] == pytest.approx(50 * (1 - k["bat"])) and c["thirty"] == pytest.approx(30 * (1 + k["bowl"])) and c["feeder"] != sec


def test_every_call_up_counted_again(two):
    n = 0
    for sec in ("Tests", "ODIs", "T20Is"):
        d = CK.call_ups(two, sec)
        m = two.matches.set_index("match_id")
        order = {x: i for i, x in enumerate(two.matches.sort_values(["date", "match_id"]).match_id)}
        for r in d[d.job == "bat"].itertuples():
            q = sorted(((order[b.match_id], b.innings_no, b.runs, int(b.out)) for b in two.batting.itertuples() if b.player == r.player and b.did_bat and b.position <= 7 and m.section[b.match_id] == sec))[:15]
            assert r.inns == len(q) >= 5 and r.did == pytest.approx(sum(x[2] for x in q) / sum(x[3] for x in q))
            assert r.ratio == pytest.approx(r.did / r.expected) and r.verdict == ("as expected" if abs(r.ratio - 1) <= .15 else "better" if r.ratio > 1 else "worse")
            n += 1
        for job in ("bat", "bowl"):
            s, x = CK.score(d, job), d[(d.job == job) & d.ratio.notna()]
            assert (s is None) == (len(x) < 3)
            if s:
                assert s["n"] == s["better"] + s["as_expected"] + s["worse"] == len(x)
    assert n >= 0


# --------------------------------------------------------------------------- the pages say what the engines say
def test_every_side_of_every_competition_gets_its_planner_and_lab(two):
    """National, franchise and domestic: no part of the planner fails for anybody, and nothing says nan or None."""
    import json
    from server import plannerpage as PP
    seen = 0
    for sec in two.matches.section.unique():
        for team in sorted(set(two.matches[two.matches.section == sec].home))[:3]:
            for tab in ("Bowling plan", "Knocking on the door", "Partnerships", "XI lab"):
                d = PP.page(two, dict(section=sec, team=team, tab=tab), [])
                text = json.dumps(d["body"], ensure_ascii=False)
                assert not d["body"]["missing"], (sec, team, tab, d["body"]["missing"])
                assert " nan" not in text and "NaN" not in text and " None" not in text and "inf" not in text.replace("infor", "").replace("inform", ""), (sec, team, tab)
                seen += 1
    assert seen > 100


def test_the_side_is_the_one_playing_now_whatever_the_order_of_the_scorecards(two):
    last = W.xis(two, "ODIs", "India", 1)[-1]
    m = by_played(two, two.matches[(two.matches.section == "ODIs") & ((two.matches.home == "India") | (two.matches.away == "India"))].sort_values(["date", "match_id"])).iloc[-1]
    assert set(last) == set(two.batting[(two.batting.match_id == m.match_id) & (two.batting.team == "India")].player)
    assert math.isfinite(W.points_a_run(two, "ODIs")) and W.points_a_run(two, "ODIs") >= 0

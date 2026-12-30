"""The picked charts about a player and about two (24 December: 22A to 32H), their sums counted again another way: by hand on small made-up careers, and
from the tables of two made-up seasons."""

from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import batterlook as BL
from ccstats import comparelook as CL
from ccstats import points as PT
from ccstats import storylook as SL
from ccstats import walkin as WK
from ccstats import whatfor as WF
from ccstats.loader import Career
from ccstats.stats import KIND
from fakecareer import Book
from server import playerlook as PLK
from server import playerpage as PP


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons of every kind of cricket (1,278 matches)."""
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def _own(career, secs, player):
    d = BL.everybody(career, secs)
    return d[d.player == player]


def _busy(career, sec, n=6, job="bat") -> list[str]:
    """The batters (or all-rounders) with the most innings in a competition."""
    d = BL.everybody(career, [sec])
    can = WF.who(career, [sec], job)
    return list(d[d.player.isin(can)].player.value_counts().index[:n])


# --------------------------------------------------------------------------- the usual, in the same places
def test_the_usual_is_the_same_place_in_the_same_competition(two):
    """For an innings at number four in the Tests, everybody's at number four in the Tests; one competition never leaks into another."""
    al = BL.everybody(two, ["Tests", "T20Is"]).assign(o=lambda d: d.out.astype(int))
    mine = al[(al.position == 4)].drop_duplicates("section")
    every = BL.everybodys(two, ["Tests", "T20Is"], None, "outs", BL.PLACE, BL._outs)
    u = BL.usual(every, mine, "runs", "o", 10)
    for r, got in zip(mine.itertuples(), u):
        x = al[(al.section == r.section) & (al.position == 4)]
        assert got == pytest.approx(x.runs.sum() / x.o.sum())
    # too few in that place: with the places next to it, as many as it takes; not enough in the whole competition: nobody's
    u = BL.usual(every, mine, "runs", "o", 10 ** 6)
    assert np.isnan(u).all()
    u = BL.usual(every, mine, "runs", "o", int(al[(al.section == "Tests") & (al.position == 4)].o.sum()) + 1)
    x = al[(al.section == "Tests") & al.position.between(3, 5)]
    assert u[list(mine.section).index("Tests")] == pytest.approx(x.runs.sum() / x.o.sum())


def test_a_word_for_more_than_usual_needs_more_than_luck():
    """`beyond_chance` against the plain binomial sum."""
    from math import comb
    for k, n, u in ((8, 20, 0.2), (1, 20, 0.01), (12, 20, 0.5), (0, 40, 0.15), (5, 200, 0.06), (30, 100, 0.2), (2, 3, 0.1)):
        over = sum(comb(n, i) * u ** i * (1 - u) ** (n - i) for i in range(k, n + 1))
        under = sum(comb(n, i) * u ** i * (1 - u) ** (n - i) for i in range(k + 1))
        word, gap = BL.beyond_chance(k, n, u), k / n - u
        if abs(gap) < 0.03:
            assert word == "same"
        elif (over if gap > 0 else under) <= 0.025:
            assert word == ("more" if gap > 0 else "less"), (k, n, u, word)
        else:
            assert word in ("same", f"bit_{'more' if gap > 0 else 'less'}"), (k, n, u, word)
    assert BL.beyond_chance(3, 0, 0.2) == BL.beyond_chance(3, 5, None) == "same"
    assert BL.beyond_chance(900, 2000, 0.3) == "more"      # (big numbers never overflow)
    # exactly one standard error: 0 of 6 against 1 in 7, however the sixteenth decimal fell ("as usual" one time, "a bit less" the next: 29 December)
    assert {BL.beyond_chance(0, 6, u) for u in (1 / 7, 0.14285714285714282, 0.14285714285714285, 0.1428571428571429)} == {"bit_less"}


# --------------------------------------------------------------------------- 22A, 23A · where the runs come from, how they get out
def test_the_ground_and_the_ways_out(two):
    seen = 0
    for secs in (["Tests"], ["T20Is"], ["Tests", "ODIs", "T20Is"], ["Indian Premier League"]):
        for p in _busy(two, secs[0]):
            d = _own(two, secs, p)
            g = PLK.ground(two, secs, p, None)
            assert g["fours"] + g["sixes"] + g["running"] == d.runs.sum() and (g["n4"], g["n6"]) == (d.fours.sum(), d.sixes.sum())
            if d.runs.sum():
                assert sum(g["whole"].values()) == 100 and sum(g["share"].values()) == pytest.approx(100) and sum(g["usual"].values()) == pytest.approx(100)
                assert g["share"]["four"] == pytest.approx(d.fours.sum() * 400 / d.runs.sum())
                # (the shares in its sentences are the ones on the ground: 46.502% was 46% on it and 47% in the line under it; 24 December)
                part = {"fours": "four", "sixes": "six", "running": "run"}[g["best"].split(":")[0]]
                assert g["best"].endswith(f"({g['whole'][part]}%)")
                own = re.match(r"(?:More|Less) (in fours|in sixes|run between the wickets) than usual: (\d+)% of their runs", g["tell"])
                if own:
                    assert int(own[2]) == g["whole"][{"in fours": "four", "in sixes": "six", "run between the wickets": "run"}[own[1]]]
                else:
                    assert re.findall(r"(\d+)%", g["tell"]) == [str(g["whole"][k]) for k in ("four", "six", "run")]
            w = PLK.ways(two, secs, p, None)
            if w is None:
                assert not d.out.any()
                continue
            assert sum(r["n"] for r in w["rows"]) == w["n"] == d.out.sum() and sum(r["share"] for r in w["rows"]) == pytest.approx(100)
            assert sum(r["usual"] for r in w["rows"] if r["way"] in BL.WAYS) <= 100 + 1e-6
            assert all(r["n"] == (d.how_out[d.out.astype(bool)] == r["way"]).sum() for r in w["rows"])
            seen += 1
    assert seen >= 20 and PLK.hundred([33.4, 33.3, 33.3]) == [34, 33, 33] and PLK.hundred([99.6, 0.4, 0.0]) == [100, 0, 0]


# --------------------------------------------------------------------------- 24B, 25E, 25H · season by season, conversion
def test_the_seasons_and_the_four_questions(two):
    m = two.matches.set_index("match_id").season.astype(str)
    for secs in (["Tests"], ["T20Is"], ["ODIs", "T20Is"]):
        marks = {s: BL.MARKS[WK.kind(two, s)] for s in secs}
        for p in _busy(two, secs[0]):
            d = _own(two, secs, p)
            s = PLK.seasons(two, secs, p, None, m)
            assert sum(r["runs"] for r in s["rows"]) == d.runs.sum() and sum(r["innings"] for r in s["rows"]) == len(d)
            assert sum(r["stars"] for r in s["rows"]) == sum(r.runs >= BL.BIG[WK.kind(two, r.section)] for r in d.itertuples())
            q = PLK.convert(two, secs, p, None)["rows"]
            reached = [len(d)] + [sum(r.runs >= marks[r.section][i] for r in d.itertuples()) for i in range(4)]
            assert [(r["could"], r["did"]) for r in q] == list(zip(reached, reached[1:])), p
            assert all(r["share"] == pytest.approx(100 * r["did"] / r["could"]) for r in q if r["could"])


def test_who_finishes_the_job_counted_again(two):
    for secs in (["Tests"], ["T20Is"], ["Tests", "T20Is"]):
        d = BL.everybody(two, secs)
        ks = {s: BL.FINISH[WK.kind(two, s)] for s in secs}
        g = BL.finishers(two, secs)
        rate = {}
        for s, (lo, hi) in ks.items():
            x = d[(d.section == s) & (d.position <= BL.ORDER_TOP) & (d.runs >= lo)]
            rate[s] = (x.runs >= hi).mean()
        for r in g.head(30).itertuples():
            x = [(q.section, q.runs) for q in d[d.player == r.player].itertuples() if q.runs >= ks[q.section][0]]
            assert (r.chances, r.done) == (len(x), sum(v >= ks[s][1] for s, v in x)) and r.expect == pytest.approx(sum(rate[s] for s, _ in x))
        assert list(g.gap) == sorted(g.gap, reverse=True) and g.chances.sum() == sum(int(((d.section == s) & (d.runs >= k[0])).sum()) for s, k in ks.items())
    few = pd.DataFrame(dict(chances=[30, 28, 26, 9, 8, 7, 6, 6, 5, 5, 4, 3, 2]))
    assert BL.finish_least(few) == 5 and BL.finish_least(pd.DataFrame(dict(chances=[40] * 20))) == 25


# --------------------------------------------------------------------------- 28E, 28G · the position they walk into
def test_what_is_a_good_position_is_each_formats_own(two):
    """Every score at the fall of a wicket in four equal quarters, format by format (the owner: "what is a good or bad position varies with format")."""
    m = two.matches.set_index("match_id").section
    for sec in ("Tests", "ODIs", "T20Is", "Ranji Trophy"):
        f = two.fow[two.fow.match_id.map(m) == sec].drop_duplicates(["match_id", "innings_no", "wicket"])
        c = WK.cuts(two, sec)
        for w in (1, 3, 6):
            x = f.score[f.wicket == w]
            assert c[w] == pytest.approx(tuple(np.percentile(x, [25, 50, 75])))
            q = np.searchsorted(c[w], x, side="right")
            assert np.bincount(q, minlength=4).max() <= len(x) / 4 + max(4, len(x) * 0.12)        # (as good as equal)
            # the words cover every score once, and say the quarter it's in
            said = WK.words(two, sec, w)
            for v, k in zip(x.astype(int), q):
                a, b, d = (int(np.ceil(t)) for t in c[w])
                assert k == (0 if v < a else 1 if v < b else 2 if v < d else 3)
            assert said[0].startswith("under ") and said[3].endswith("or more") and len(said) == 4
    assert WK.cuts(two, "Tests")[2][1] != WK.cuts(two, "T20Is")[2][1]


def test_the_four_boards_hold_every_innings_once(two):
    for secs in (["Tests"], ["Tests", "ODIs", "T20Is"]):
        for p in _busy(two, "Tests"):
            d = _own(two, secs, p)
            w = PLK.walked_into(two, secs, p, None)
            n = sum(b["n"] for b in w["boards"] if b) + (w["opening"]["n"] if w["opening"] else 0) + w["unknown"]
            assert n == len(d), p
            for i, b in enumerate(w["boards"]):
                if b:
                    x = d[WK.quarter(two, d) == i]
                    assert (b["n"], b["runs"], b["outs"]) == (len(x), x.runs.sum(), x.out.sum())
                    assert b["average"] == (pytest.approx(x.runs.sum() / x.out.sum()) if x.out.sum() else None)
            cells = [c for r in PLK.situations(two, secs, p) for c in r["cells"]]
            assert sum(c["n"] for c in cells) == sum(b["n"] for b in w["boards"] if b)


# --------------------------------------------------------------------------- 27B, 29A · where they batted, each opponent
def test_only_noughts_in_a_competition_is_a_usual_too():
    """30 December: out once for 0 in T20Is, ODIs and T20Is ticked: nought over nought was no figure, and the whole Batting tab was "couldn't be worked out"."""
    rows = [dict(runs=r, out=o, opposition=opp, section=s) for r, o, opp, s in ((40, True, "A", "ODIs"), (20, True, "B", "ODIs"), (0, True, "C", "T20Is"), (30, False, "D", "ODIs"), (0, True, "D", "T20Is"))]
    got = {r["team"]: r for r in BL.opponents(pd.DataFrame(rows))}
    assert (got["C"]["average"], got["C"]["own"], got["C"]["ratio"], BL.shelf(got["C"]["ratio"])) == (0, 0, 1, 2)
    assert got["D"]["average"] == 30 and got["D"]["own"] == 90 / 4 and all(r["ratio"] is not None for r in got.values() if r["average"] is not None)


def test_the_places_and_the_opponents(two):
    m = two.matches.set_index("match_id").season.astype(str)
    for secs in (["Tests"], ["Tests", "ODIs"]):
        for p in _busy(two, "Tests"):
            d = _own(two, secs, p)
            pl = BL.places(two, secs, d, d.match_id.map(m))
            assert sum(r["innings"] for r in pl) == len(d) and sum(r["runs"] for r in pl) == d.runs.sum()
            ag = PLK.against(two, secs, p, None)
            assert sum(r["innings"] for r in ag["rows"]) == len(d) and sum(r["runs"] for r in ag["rows"]) == d.runs.sum()
            by = d.groupby("section")
            own = by.runs.sum() / by.out.sum()
            for r in ag["rows"]:
                x = d[(d.opposition == r["team"]) & d.out.astype(bool)]
                if len(x):      # (against their own usual, each competition's own for every time out there)
                    assert r["own"] == pytest.approx(x.section.map(own).mean())
                    assert r["shelf"] == (2 if r["ratio"] == pytest.approx(1) else next(i for i, lo in enumerate((1.25, 1.0, 0.87, 0.0)) if r["ratio"] >= lo)) or (r["shelf"] == 2 and r["ratio"] < 0.87 and r["average"] >= r["level"] - 1e-9)
                else:
                    assert r["shelf"] is None and r["average"] is None
            assert ag["best"]
    assert [BL.shelf(x) for x in (None, 1.25, 1.24, 1.01, 1.0, 0.99, 0.87, 0.86, 0)] == [None, 0, 1, 1, 2, 2, 2, 3, 3]
    assert [BL.shelf(56 / 71.6, 56, x) for x in (38, 56, 60, None)] == [2, 2, 3, 3]          # (no nightmare while it's as much as the usual batter averages)
    assert BL.shelf(56 / 71.6) == 3       # (exactly their usual: as usual)


def test_somebody_never_out_still_has_all_three_lines():
    b = Book()
    b.match("g1", "2026-01-01", "A", "B", section="Tests", fmt="Test", winner="A").inns("g1", 1, "A", "B", [("A1", 65, 100, False), ("A2", 10, 30, True)]).inns("g1", 2, "B", "A", [("B1", 5, 20, True)])
    b.bowl("g1", 1, "B", "A", [("B1", 130, 75, 1)]).bowl("g1", 2, "A", "B", [("A2", 20, 5, 1)])
    ag = PLK.against(b.career(), ["Tests"], "A1", None)
    assert ag["best"] == "nobody has got them out yet" and ag["rows"][0]["average"] is None


# --------------------------------------------------------------------------- 23D · the bowler's plan
def test_the_three_stages_of_an_innings(two):
    for sec in ("Tests", "T20Is"):
        lo, hi = BL.STAGES[WK.kind(two, sec)][1:]
        for p in _busy(two, sec):
            d = _own(two, [sec], p)
            plan = PLK.plan(two, [sec], p)
            out = d[d.out.astype(bool)]
            for c, (a, z) in zip(plan["cards"], ((0, lo), (lo, hi), (hi, 10 ** 6))):
                assert (c["reached"], c["out"]) == (int((d.runs >= a).sum()), int(((out.runs >= a) & (out.runs < z)).sum()))
                if c["way"]:
                    x = out[(out.runs >= a) & (out.runs < z)]
                    assert c["way"]["n"] == (x.how_out == c["way"]["way"]).sum() and c["way"]["share"] == pytest.approx(100 * c["way"]["n"] / len(x))
            assert "in 100%" not in plan["tell"] or plan["cards"][0]["past"] == 1


# --------------------------------------------------------------------------- 30 · the career's story
def test_what_a_match_is_worth_and_the_usual_one(two):
    """Each match by the site's one points rule; the usual is the mean of everybody in a side for the same job there."""
    for sec in ("Tests", "T20Is"):
        w = SL.worth(two, [sec])
        d = PT.by_match(two, two.matches.match_id[two.matches.section == sec])
        jobs = WF.jobs(two, sec)
        job = d.player.map(jobs).fillna("bat")
        for j in ("bat", "bowl", "both"):
            assert (w.usual[(w.player.map(jobs).fillna("bat") == j)] - d.points[job == j].mean()).abs().max() < 1e-9
        assert w.points.sum() == pytest.approx(d.points.sum())


def test_the_career_cut_where_it_changes():
    row = lambda p: dict(place=p)   # noqa: E731
    a = SL.acts([row(p) for p in (40, 12, 3, 8, 1, 15, None)])
    assert a["top"] == 3 and [(x["act"], x["seasons"], x["at_top"]) for x in a["acts"]] == [("arrival", [0, 1], 0), ("top", [2, 3, 4], 2), ("since", [5, 6], 0)]
    assert SL.acts([row(9), row(20), row(30)])["top"] == 10 and SL.acts([row(30), row(40), row(50)]) is None and SL.acts([row(1), row(1)]) is None
    a = SL.acts([row(1), row(2), row(3)])
    assert [x["act"] for x in a["acts"]] == ["top"] and a["acts"][0]["seasons"] == [0, 1, 2]


def test_the_story_counted_from_the_matches(two):
    label = two.matches.set_index("match_id").season.astype(str)
    seen = 0
    for secs in (["Tests"], ["Tests", "ODIs", "T20Is"]):
        ids = two.matches.match_id[two.matches.section.isin(secs)]
        w = SL.worth(two, secs)
        jobs = WF.jobs(two, secs if len(secs) > 1 else secs[0])
        win = two.matches.set_index("match_id").winner
        for p in [*_busy(two, "Tests", 4), *_busy(two, "Tests", 4, "bowl")]:
            st = PLK.story(two, secs, p, ids, label, True)
            mine = w[w.player == p]
            assert sum(r["matches"] for r in st["rows"]) == len(mine) and sum(r["won"] for r in st["rows"]) == (mine.match_id.map(win) == mine.team).sum()
            value = mine.of.mean() * 100 if len(secs) > 1 else mine.points.mean()
            assert st["average"] == pytest.approx(value)
            key = {"bat": "runs", "bowl": "wickets"}.get(jobs.get(p), "points")
            for r in st["rows"]:          # (the place: among everybody that season, a bowler by wickets, a batter by runs)
                t = w[w.match_id.map(label) == r["season"]].groupby("player")[key].sum()
                assert r["place"] == (1 + int((t > t[p]).sum()) if t[p] > 0 else None), (p, r)
            five = st["five"]["cards"]
            best = mine[mine.points > 0].sort_values(["of" if len(secs) > 1 else "points"], ascending=False)
            assert [c["value"] for c in five] == pytest.approx(list(best.points.head(5)))
            assert all((("wicket" in c["did"]) or ("/" in c["did"]) or (" for " in c["did"])) for c in five) if jobs.get(p) == "bowl" else True
            seen += 1
    assert seen == 16


# --------------------------------------------------------------------------- 31A, 32F, 32H · two players
def test_the_start_the_peak_and_now(two):
    for side in ("bat", "bowl"):
        ps = _busy(two, "Tests", 3, side)
        ids = two.matches.match_id[two.matches.section == "Tests"]
        each = {p: CL.innings(two, ["Tests"], ids, p, side) for p in ps}
        r = CL.rounds(each, side, False)
        n = r["n"]
        assert n in CL.STRETCH and min(len(d) for d in each.values()) >= 2 * n and not any(min(len(d) for d in each.values()) >= 2 * x for x in CL.STRETCH if x > n)
        for p, d in each.items():
            made, cost = d.made.to_numpy(float), d.cost.to_numpy(float)
            of = lambda a, b: (a.sum() / b.sum() if b.sum() else None) if side == "bat" else (b.sum() / a.sum() if a.sum() else None)   # noqa: E731
            assert r["rounds"]["start"][p][0] == pytest.approx(of(made[:n], cost[:n])) and r["rounds"]["now"][p][0] == pytest.approx(of(made[-n:], cost[-n:]))
            runs = [v for i in range(len(d) - n + 1) if (v := of(made[i:i + n], cost[i:i + n])) is not None]
            assert r["rounds"]["peak"][p][0] == pytest.approx(max(runs) if side == "bat" else min(runs))
    assert CL.rounds({"a": each[ps[0]].head(9), "b": each[ps[1]]}, "bowl", False) is None


def test_a_rate_over_several_formats_is_against_each_ones_usual():
    """A1 is exactly the usual batter in both formats, but has played far more of the slow one: 100% of the usual, whatever the mix."""
    b, k = Book(), 0
    for sec, fmt, n, runs in (("Tests", "Test", 6, 40), ("T20Is", "T20I", 2, 20)):
        for _ in range(n):
            k += 1
            b.match(f"g{k}", f"2026-01-{k:02d}", "A", "B", section=sec, fmt=fmt, winner="A")
            b.inns(f"g{k}", 1, "A", "B", [("A1", runs, 30, True), ("A2", runs, 30, True)]).inns(f"g{k}", 2, "B", "A", [("B1", runs, 30, True), ("B2", runs, 30, True)])
    c = b.career()
    d = CL.innings(c, ["Tests", "T20Is"], c.matches.match_id, "A1", "bat")
    assert CL.rate(d, "bat", True) == pytest.approx(100) and CL.rate(d, "bat", False) == pytest.approx(280 / 8)


def test_whose_is_it_counted_again(two):
    ids = two.matches.match_id[two.matches.section == "Tests"]
    ps = _busy(two, "Tests", 2)
    each = {p: CL.innings(two, ["Tests"], ids, p, "bat") for p in ps}
    got = {t["id"]: t for t in CL.things(each, "bat", False, 10, True)}
    for p, d in each.items():
        b = two.batting[two.batting.match_id.isin(set(ids)) & two.batting.did_bat & (two.batting.player == p)]
        assert got["total"]["values"][p] == b.runs.sum() and got["high"]["values"][p] == b.runs.max() and got["hundreds"]["values"][p] == (b.runs >= 100).sum()
        assert got["average"]["values"][p] == pytest.approx(b.runs.sum() / b.out.sum()) and got["ducks"]["values"][p] == ((b.runs == 0) & b.out.astype(bool)).sum()
        assert got["fifties"]["values"][p] == ((b.runs >= 50) & (b.runs < 100)).sum() and got["lately"]["values"][p] == pytest.approx(d.made.tail(10).sum() / d.cost.tail(10).sum())
    assert got["ducks"]["low"] and not got["total"]["low"]
    assert CL.owners({"a": 10.04, "b": 10.0}, 1, False) == [] and CL.owners({"a": 10.06, "b": 10.0}, 1, False) == ["a"]        # (as the page prints them)
    assert CL.owners({"a": 3, "b": 5, "c": 3}, 0, True) == ["a", "c"] and CL.owners({"a": 3}, 0, False) == []


# --------------------------------------------------------------------------- every picked chart of a player, on the page
def test_the_player_pages_picked_charts_say_the_same_with_one_format_or_several(two):
    """Runs, innings and times out add up from one format to three, on every chart."""
    secs = ["Tests", "ODIs", "T20Is"]
    for p in [x for x in _busy(two, "Tests", 12) if len(_own(two, ["ODIs"], x)) and len(_own(two, ["T20Is"], x))][:4]:
        one = [PP.page(two, p, s)["batting"] for s in secs]
        all_ = PP.page(two, p, "|".join(secs))["batting"]
        assert all_["runs_from"]["fours"] == sum(b["runs_from"]["fours"] for b in one)
        assert all_["how_out"]["n"] == sum(b["how_out"]["n"] for b in one if b["how_out"])
        assert sum(r["runs"] for r in all_["against"]["rows"]) == sum(r["runs"] for b in one for r in b["against"]["rows"])
        assert [r["did"] for r in all_["convert"]["rows"]] == [sum(b["convert"]["rows"][i]["did"] for b in one) for i in range(4)]
        n = lambda b: sum(x["n"] for x in b["came_in"]["boards"] if x)   # noqa: E731
        assert n(all_) == sum(n(b) for b in one)
    assert math.isfinite(sum(KIND[f] != "" for f in two.matches.format))

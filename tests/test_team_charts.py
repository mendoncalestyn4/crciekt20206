"""The picked charts about a side and about two sides (24 December: 33E to 37G, 21E, 38C to 40E), their sums counted again another way: on made-up
careers whose numbers are worked out by hand, and on the test scorecards straight from the tables."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import partnerships as PS
from ccstats import rankings as R
from ccstats import teamlook as TL
from ccstats import teamplay as TP
from ccstats import versuslook as VL
from ccstats import winprob as WP
from ccstats.loader import Career
from ccstats.records import by_played
from ccstats.stats import WICKET_VALUE
from fakecareer import Book, side
from server import styleguide as SG
from server import teampage as TPG
from server import teamlook as TLK
from server import versuslook as VLK
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons of every kind of cricket (1,278 matches)."""
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def _sides(career, least: int = 3) -> list[tuple[str, str]]:
    m = career.matches
    n = pd.concat([m[["section", "home"]].set_axis(["s", "t"], axis=1), m[["section", "away"]].set_axis(["s", "t"], axis=1)]).value_counts()
    return [k for k, v in n.items() if v >= least]


# --------------------------------------------------------------------------- 34B · the chance before every match, quickly
@pytest.mark.parametrize("sec", ["Tests", "T20Is", "Indian Premier League", "County Championship · Division 1"])
def test_the_quick_chances_are_the_full_sum(two, sec):
    """`chances_before` keeps the counts up as the games go by; `_chance`, given only the games before a match, is the sum itself (what every page shows
    before a match): the two agree to the last decimal in every match."""
    team = two.matches.home[two.matches.section == sec].value_counts().index[0]
    got = WP.chances_before(two, team).set_index("match_id")
    m, checked = two.matches, 0
    for sec in got.section.unique():
        g = by_played(two, TP.games(two, m[m.section == sec].match_id)).reset_index(drop=True)
        order, start = list(dict.fromkeys(g.match_id)), {}
        for i, mid in enumerate(g.match_id):
            start.setdefault(mid, i)
        before = R.team_elo(two, sec)[1].set_index(["match_id", "team"]).before
        for mid in got.index[got.section == sec]:
            r = got.loc[mid]
            slow = WP._chance(two, order[:order.index(mid)], g.iloc[:start[mid]], float(before[(mid, team)]), float(before[(mid, r.opponent)]), team, r.opponent, r.venue,
                              R.chance_scale(two, sec, before=r.date)["scale"], R.nudge_trust(two, sec, before=r.date))
            assert (r.win, r.draw, r.lose) == (pytest.approx(slow["win"], abs=1e-9), pytest.approx(slow["draw"], abs=1e-9), pytest.approx(slow["lose"], abs=1e-9)), (sec, mid)
            checked += 1
    assert checked >= 15


def test_the_wins_to_expect_are_the_chances_added_up(two):
    team = "England"
    rs = SG.in_played_order(two, SG.results(two, team))
    order = list(dict.fromkeys(two.matches.section))
    d = TLK.expected(two, team, SG.strength(two, team, rs), "everywhere", order)
    c = WP.chances_before(two, team).set_index("match_id")
    rated = [r for r in SG.strength(two, team, rs) if r["id"] in c.index]
    for key, ok in (("up", lambda g: g > 0), ("down", lambda g: g < 0)):
        want = [r for r in rated if ok(r["gap"])]
        g = next(x for x in d["groups"] if x["key"] == key)
        assert (g["played"], g["won"]) == (len(want), sum(r["outcome"] == "W" for r in want))
        assert g["expect"] == pytest.approx(sum(c.win[r["id"]] for r in want) / 100)
        assert g["played"] == g["won"] + g["lost"] + g["drawn"] + g["other"]
        assert sum(b["played"] for b in g["by"]) == g["played"] and sum(b["expect"] for b in g["by"]) == pytest.approx(g["expect"])
        assert sum(s["played"] for s in g["sides"]) == (g["played"] if g["sides"] else 0) and bool(g["sides"]) != bool(g["matches"])


# --------------------------------------------------------------------------- 33 · against the average side
def _table(rows, value="rpw_for", out_of="lost_wkts"):
    return pd.DataFrame([{"team": t, value: v, out_of: n} for t, v, n in rows])


def test_a_side_as_good_as_the_average_in_every_format_reads_level_in_any_mix_of_them():
    """24 December: with Tests and T20Is ticked together an ordinary side read 9% better than the average with the bat, because its own figure was added up by
    wickets and the average side's by matches."""
    tests = _table([("Steady", 30.0, 400), ("Good", 36.0, 100), ("Poor", 24.0, 100)])                 # (the average side: 30)
    quick = _table([("Steady", 20.0, 10), ("Good", 22.0, 300), ("Poor", 18.0, 300)])                  # (the average side: 20)
    d = TL.against([tests, quick], "rpw_for", "lost_wkts")
    assert d.pct["Steady"] == pytest.approx(0) and d.value["Steady"] == pytest.approx(d.usual["Steady"])
    # by hand: Good made 36 for 100 wickets and 22 for 300; the average side would have made 30 and 20 for the same
    assert d.value["Good"] == pytest.approx((36 * 100 + 22 * 300) / 400) and d.usual["Good"] == pytest.approx((30 * 100 + 20 * 300) / 400)
    assert d.pct["Good"] == pytest.approx((25.5 / 22.5 - 1) * 100) and list(d.index) == ["Good", "Steady", "Poor"]
    assert list(d.place) == [1, 2, 3] and list(d["last"]) == [3, 2, 1] and set(d.of) == {3}
    # where less is better the sign is turned round; two sides that are level share a place
    d = TL.against([_table([("A", 5.0, 60), ("B", 5.0, 60), ("C", 8.0, 60)], "rr_against", "bowled")], "rr_against", "bowled", more=False)
    assert d.pct["A"] == pytest.approx(100 / 6) and list(d.place) == [1, 1, 3] and d.pct["C"] < 0
    # a side with nothing to go by in one of them is judged by the other only
    d = TL.against([_table([("A", np.nan, 0), ("B", 10.0, 5), ("C", 20.0, 5)]), _table([("A", 12.0, 8), ("B", 12.0, 8)])], "rpw_for", "lost_wkts")
    assert d.value["A"] == 12.0 and d.pct["A"] == pytest.approx(0)
    assert TL.against([], "rpw_for", "lost_wkts").empty


def test_the_thirds_are_as_many_strong_as_weak():
    assert [TL.third(p, 12) for p in (1, 4, 5, 8, 9, 12)] == ["strong", "strong", "middle", "middle", "weak", "weak"]
    assert TL.third(1, 1) == "" and [TL.third(p, 2) for p in (1, 2)] == ["strong", "weak"]
    for of in range(2, 40):
        z = [TL.third(p, of) for p in range(1, of + 1)]
        assert z.count("strong") == z.count("weak") >= 1 and z == sorted(z, key=["strong", "middle", "weak"].index)
        assert abs(z.count("strong") - of / 3) <= 1


def test_the_four_pictures_of_a_side_against_the_average(career):
    """33E to 33H on every side with three matches in a competition: each figure is the engine's own, the average the plain mean of the sides', the margin what
    the two printed figures say, and the score what the rounds say."""
    seen = 0
    for sec, team in _sides(career):
        ids = career.matches[career.matches.section == sec].match_id
        t = TPG.A.team_table(career, ids).set_index("team")
        d = TLK.average_side(career, team, [(sec, t.reset_index())], f"in {sec}")
        if not d["rows"]:
            assert len(t) < 2 and d["none"]
            continue
        for r in d["rows"]:
            _, _, dec, unit = TLK.NAMES[r["id"]]
            v = t[r["id"]].dropna()
            more = next(m for c, _, m in TL.MEASURES if c == r["id"])
            assert r["mine"] == f"{v[team]:.{dec}f}{unit}" and r["usual"] == f"{v.mean():.{dec}f}{unit}", (team, r)
            assert r["pct"] == pytest.approx((v[team] / v.mean() - 1) * 100 * (1 if more else -1))
            better = (v > v[team] + 1e-9) if more else (v < v[team] - 1e-9)
            assert (r["place"], r["of"]) == (1 + int(better.sum()), len(v)) and len(r["sides"]) == len(v)
            assert r["won"] == ("mine" if r["pct"] >= TLK.LEVEL else "usual" if r["pct"] <= -TLK.LEVEL else "")
            assert r["above"] == int(((v / v.mean() - 1) * (1 if more else -1) > 1e-12).sum())
        assert d["score"] == [sum(r["won"] == w for r in d["rows"]) for w in ("mine", "usual", "")]
        assert sorted(q["zone"] for q in d["tickets"]) == sorted(r["zone"] for r in d["rows"]) and "table" not in d
        seen += 1
    assert seen >= 10


# --------------------------------------------------------------------------- 21E · the honours board
def test_the_honours_board_counted_from_the_scorecards(career):
    when = career.matches.set_index("match_id").date
    seen = 0
    for sec, team in _sides(career)[:14]:
        ids = career.matches[career.matches.section == sec].match_id
        h = TL.honours(career, ids, team)
        b = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team) & career.batting.did_bat]
        w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.team == team) & (career.bowling.balls > 0)]
        assert (h["runs"], h["wickets"]) == (b.runs.sum(), w.wickets.sum())
        assert [r["runs"] for r in h["bat"]] == [v for v in sorted(b.groupby("player").runs.sum(), reverse=True)[:6] if v]
        assert [r["wickets"] for r in h["bowl"]] == [v for v in sorted(w.groupby("player").wickets.sum(), reverse=True)[:6] if v]
        gold, blue = TL.BIG, TL.GOOD
        kind = TL.kinds_of(career, ids).iloc[0]
        for r in h["bat"]:
            x = b[b.player == r["player"]].assign(when=lambda d: d.match_id.map(when)).sort_values(["when", "match_id", "innings_no"])
            assert [q[0] for q in r["last"]] == list(x.runs.tail(5)) and [q[1] for q in r["last"]] == [not o for o in x.out.tail(5)]
            assert [q[2] for q in r["last"]] == [2 if v >= gold[kind] else 1 if v >= blue[kind] else 0 for v in x.runs.tail(5)]
            assert r["big"] == int((x.runs >= gold[kind]).sum())
        seen += 1
    assert seen >= 10


# --------------------------------------------------------------------------- 35E · the innings, stand by stand
def test_the_stands_of_a_side_and_the_usual_ones(career):
    seen = 0
    for sec, team in _sides(career)[:12]:
        ids = career.matches[career.matches.section == sec].match_id
        s = PS.stands(career, ids)
        for r in TL.stand_by_stand(career, [ids], team):
            mine, every = s[(s.wicket == r["wicket"]) & (s.team == team)], s[s.wicket == r["wicket"]]
            avg = lambda x: x.runs.sum() / len(x)   # noqa: E731
            assert r["average"] <= mine.runs.max()          # (four stands worth 519, one of them broken, were "519 on average": 29 December)
            assert (r["average"], r["usual"], r["stands"]) == (pytest.approx(avg(mine)), pytest.approx(avg(every)), len(mine))
            assert int(r["best"].rstrip("*")) == mine.runs.max()
            if r["pair"]:
                together = mine[mine.known.astype(bool)].groupby(["batter1", "batter2"]).runs.sum()
                assert r["pair"]["runs"] == together.max() == together[(r["pair"]["a"], r["pair"]["b"])]
            seen += 1
    assert seen >= 60


def test_so_many_times_the_average_side_is_said_as_that():
    """29 December: a side winning 75% where the usual is 25% was "200% better" on the team page, and "3.0×" everywhere else."""
    from server import teamlook as LOOK
    assert [LOOK.over(x) for x in (200.0, 150.0, 149.4, 12.2, 0.4, -40.0)] == ["3.0 times as good", "2.5 times as good", "149% better", "12% better", "level", "40% worse"]
    assert [LOOK.step(x) for x in (200.0, 14.0, -3.0, 0.0)] == ["3.0×", "+14%", "−3%", "0%"]


def test_one_or_two_stands_are_never_the_strength_or_the_hole():
    """A 5th wicket that fell once for nought was "the hole, 43 short", and the tail is never the hole (the owner, 15 December)."""
    from server import teamlook as LOOK
    rows = [dict(wicket=w, average=a, usual=40.0, stands=n, best="60", pair=None) for w, a, n in ((1, 60.0, 5), (2, 30.0, 4), (3, 90.0, 2), (4, 0.0, 1), (8, 5.0, 3))]
    old, TL.stand_by_stand = TL.stand_by_stand, lambda *a: [dict(r) for r in rows]
    try:
        got = LOOK.innings(None, [], "A", "here", "all")
        assert got["tell"] == "The 1st wicket is the strength, 20 better than usual. The 2nd is the hole, 10 short."
        assert [r["tone"] for r in got["rows"]] == ["up", "down", "", "", "down"] and got["best"].startswith("the 1st wicket, 60.0")
        del rows[:2], rows[-1]
        got = LOOK.innings(None, [], "A", "here", "all")
        assert got["tell"] == "" and got["best"].startswith("the 3rd wicket")
    finally:
        TL.stand_by_stand = old


def test_the_usual_stand_over_two_competitions_goes_by_the_sides_own_stands(career):
    """Each competition's usual, by how many stands the side had there: a side average for every wicket in both is level."""
    m = career.matches
    done = 0
    for team in ("England", "India", "Australia", "Pakistan"):
        secs = [s for s in ("Tests", "ODIs", "T20Is") if ((m.section == s) & ((m.home == team) | (m.away == team))).any()][:2]
        if len(secs) < 2:
            continue
        groups = [list(m.match_id[m.section == s]) for s in secs]
        for r in TL.stand_by_stand(career, groups, team):
            top = n = 0.0
            for ids in groups:
                s = PS.stands(career, ids)
                s = s[s.wicket == r["wicket"]]
                k = int((s.team == team).sum())
                if k:
                    top, n = top + k * s.runs.sum() / len(s), n + k
            assert r["usual"] == pytest.approx(top / n), (team, r)
            done += 1
    assert done >= 15


# --------------------------------------------------------------------------- 36F · who did the side's work
def _work_book():
    """Two T20s of A's: A1 makes 60 and 40, A2 20 and 0, and A3 takes all three wickets of the first and two of the four of the second."""
    b = Book()
    for k, (runs, other, took) in enumerate((([60, 20], [30, 30], [3, 0]), ([40, 0], [50, 10], [2, 2])), start=1):
        b.match(f"g{k}", f"2026-05-0{k}", "A", "B", section="Lg", fmt="T20", level="Franchise", winner="A")
        b.inns(f"g{k}", 1, "A", "B", [("A1", runs[0], 30, True), ("A2", runs[1], 20, True), ("A3", 0, 0, False)]).bowl(f"g{k}", 1, "B", "A", [("B1", 50, sum(runs), 2)])
        b.inns(f"g{k}", 2, "B", "A", [("B1", other[0], 30, True), ("B2", other[1], 20, True), ("B3", 0, 5, took[0] + took[1] > 2), ("B4", 0, 5, took[0] + took[1] > 3)])
        b.bowl(f"g{k}", 2, "A", "B", [("A3", 24, 30, took[0]), ("A1", 24, 30, took[1])])
    return b.career()


def test_the_work_of_a_side_by_hand():
    c = _work_book()
    ids = list(c.matches.match_id)
    d, price = TL.work(c, [(ids, ids)], "A")
    cost = (80 + 60 + 40 + 60) / (2 + 3 + 2 + 4)                  # every run in these games over every wicket
    assert price == {0: pytest.approx(cost)}
    made = {"A1": 100 + 2 * cost, "A2": 20, "A3": 5 * cost}
    share = d.set_index("player").share
    for p, v in made.items():
        assert share[p] == pytest.approx(v / sum(made.values()) * 100), p
    assert d.share.sum() == pytest.approx(100) and list(d.share) == sorted(d.share, reverse=True)
    assert d.set_index("player").bat.to_dict() == {"A1": True, "A2": True, "A3": False}
    # two competitions: every match counts the same, whatever a wicket costs there
    b, price = TL.work(c, [(ids[:1], ids[:1]), (ids[1:], ids[1:])], "A")
    c1, c2 = 140 / 5, 100 / 6
    a1 = (60 / (80 + 3 * c1) + (40 + 2 * c2) / (40 + 4 * c2)) / 2 * 100
    assert price == {0: pytest.approx(c1), 1: pytest.approx(c2)} and b.set_index("player").share["A1"] == pytest.approx(a1) and b.share.sum() == pytest.approx(100)


def test_the_shelves_hold_everybody_once(career):
    for sec, team in _sides(career)[:12]:
        m = career.matches
        ids = list(m.match_id[m.section == sec])
        own = list(m.match_id[(m.section == sec) & ((m.home == team) | (m.away == team))])
        d = TLK.shelves(career, [(ids, own)], [sec], team, f"in {sec}")
        assert sum(r["share"] for r in d["rows"]) == pytest.approx(100) and d["even"] == pytest.approx(100 / len(d["rows"]))
        n = {k: [r["share"] for r in d["rows"] if r["shelf"] == k] for k in ("carried", "helped", "seen")}
        assert sum(n["carried"]) >= 100 / 3 - 1e-9 > sum(n["carried"][:-1])                    # (the fewest who did a third)
        assert sum(n["carried"]) + sum(n["helped"]) >= 90 - 1e-9 or not n["seen"]
        for r in d["rows"]:          # (a bowler is said in wickets, a batter in runs)
            assert ("wicket" in r["did"]) if r["job"] == "bowl" else ("run" in r["did"]), r


# --------------------------------------------------------------------------- 37 · how they play
def test_the_ways_say_more_or_fewer_as_the_figures_do(career):
    from ccstats.extras import team_style
    seen = 0
    for sec, team in _sides(career)[:12]:
        ids = career.matches[career.matches.section == sec].match_id
        t = team_style(career, ids).set_index("team")
        d = TLK.identity(career, team, [(sec, t.reset_index())], f"in {sec}")
        for w in d["ways"]:
            v = t[w["id"]].dropna()
            assert w["value"] == pytest.approx(v[team]) and w["average"] == pytest.approx(v.mean())
            assert w["z"] == pytest.approx((v[team] - v.mean()) / v.std(ddof=0)) if v.std(ddof=0) > 1e-6 else w["z"] == 0
            n = 1 + int((v > v[team] + 1e-9).sum()) if w["z"] > 0 else 1 + int((v < v[team] - 1e-9).sum())
            assert w["place"].startswith("the most" if n == 1 and w["z"] > 0 else "the fewest" if n == 1 else SG._ordinal(n)), (team, w)
            assert w["plain"] == (abs(w["z"]) < TLK.PLAIN_WAY) == (w["called"] == "Like most sides")
            seen += 1
        assert [abs(w["z"]) for w in d["card"]] == sorted((abs(w["z"]) for w in d["card"]), reverse=True)
    assert seen >= 60


# --------------------------------------------------------------------------- 38C · bat or bowl?
def _toss_book(first: tuple[int, int], second: tuple[int, int], drawn: int = 0, fmt: str = "T20"):
    """A won and lost so many batting first, and batting second; and drew so many batting first."""
    b, k = Book(), 0
    for bat, results in ((True, "W" * first[0] + "L" * first[1] + "D" * drawn), (False, "W" * second[0] + "L" * second[1])):
        for o in results:
            k += 1
            one, other = ("A", "B") if bat else ("B", "A")
            b.match(f"g{k:03d}", str((pd.Timestamp("2026-01-01") + pd.Timedelta(days=k)).date()), "A", "B", section="Lg", fmt=fmt, winner={"W": "A", "L": "B", "D": ""}[o], result="draw" if o == "D" else "win")
            b.inns(f"g{k:03d}", 1, one, other, side(one, [40])).inns(f"g{k:03d}", 2, other, one, side(other, [30]))
    return b.career()


def test_bat_or_bowl_by_hand():
    def call(*a, **k):
        c = _toss_book(*a, **k)
        ids = list(c.matches.match_id)
        return VL.both_ways(c, [("Lg", ids, ids)], "A")[0]
    r = call((8, 2), (2, 8))
    assert (r["first"]["won"], r["first"]["decided"], r["first"]["pct"]) == (8, 10, 80) and (r["second"]["won"], r["second"]["pct"]) == (2, 20) and r["call"] == "first"
    assert call((2, 8), (8, 2))["call"] == "second"
    assert call((5, 5), (6, 4))["call"] == ""                              # 50% and 60%: luck alone moves it as far
    assert call((4, 0), (0, 9))["call"] == "few"                           # four games batting first: too few to say
    r = call((5, 0), (5, 0), drawn=5, fmt="Test")                          # a draw is a game not won
    assert (r["first"]["pct"], r["first"]["drawn"], r["first"]["decided"]) == (50, 5, 10) and r["multi"]
    # how often every side there wins that way: the other side's games are the same ones turned round
    r = call((8, 2), (2, 8))
    assert (r["first"]["every"], r["second"]["every"]) == (80, 20)
    # the page's words say the same
    c = _toss_book((8, 2), (2, 8))
    ids = list(c.matches.match_id)
    d = VLK.toss(c, "A", [("Lg", ids, ids)], "in Lg")
    assert d["tell"] == "Bat first: 80% against 20%." and d["best"] == "batting first: won 8 of 10 (80%), chasing 2 of 10 (20%)"


# --------------------------------------------------------------------------- 39 · bat against bat, ball against ball
def test_two_sides_name_against_name(career):
    from server import tvtpage as TV
    from ccstats import whatfor as WF
    seen = 0
    for sec in ("Indian Premier League", "ODIs", "Tests"):
        m = career.matches[career.matches.section == sec]
        a, b_ = next((a, b) for a in sorted(set(m.home)) for b in sorted(set(m.home) | set(m.away)) if a != b and "body" in TV.page(career, sec, "", a, b, "any", "", []))
        p = TV.page(career, sec, "", a, b_, "any", "", [])
        d = p["body"]["duels"]
        can = {k: WF.who(career, [sec], k) for k in ("bat", "bowl")}
        ids = set(career.matches[career.matches.section == sec].match_id)
        for side_, team in enumerate((p["a"], p["b"])):
            b = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team) & career.batting.did_bat & career.batting.player.isin(can["bat"])]
            runs = b.groupby("player").agg(runs=("runs", "sum"), outs=("out", "sum"))
            got = [x[side_] for x in d["bat"] if x[side_]]
            assert [x["value"] for x in got] == [v for v in sorted(runs.runs, reverse=True)[:7] if v]
            for x in got:
                r = runs.loc[x["player"]]
                assert x["avg"] == (f"{r.runs / r.outs:.1f}" if r.outs else "–")
            w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.team == team) & career.bowling.player.isin(can["bowl"])]
            took = w.groupby("player").agg(wickets=("wickets", "sum"), runs=("runs", "sum"))
            got = [x[side_] for x in d["ball"] if x[side_]]
            assert [x["value"] for x in got] == [v for v in sorted(took.wickets, reverse=True)[:5] if v]
            for x in got:
                assert x["avg"] == f"{took.runs[x['player']] / took.wickets[x['player']]:.1f}"
        # the box that's lit is the better of the two figures as they're printed; two that read the same are level
        for rows, low, score in ((d["bat"], False, d["score_bat"]), (d["ball"], True, d["score_ball"])):
            won = [0, 0]
            for x, y in rows:
                if not x or not y:
                    continue
                if "–" in (x["avg"], y["avg"]):          # (never out: no average, but at least their runs, so they win when that beats the other's)
                    p, q = (x, y) if x["avg"] == "–" else (y, x)
                    if q["avg"] != "–":
                        assert (p["avg_won"], q["avg_won"]) == (p["value"] > float(q["avg"]), False) and "never out" in p["sub"], (p, q)
                    continue
                u, v = float(x["avg"]), float(y["avg"])
                assert (x["avg_won"], y["avg_won"]) == ((u < v, v < u) if low else (u > v, v > u)), (x, y)
            for x, y in rows:
                won[0] += bool(x and x["avg_won"])
                won[1] += bool(y and y["avg_won"])
            assert won == score
            seen += len(rows)
    assert seen >= 30


# --------------------------------------------------------------------------- 40 · what every player added
def test_what_a_player_added_by_hand():
    """A Test: the usual is 30 runs a wicket at every place (too few times out in any place for a usual of its own). A1 makes 90 and is out once: 60 more than the
    usual. A one-day game: the speed and the wicket count."""
    b = Book()
    b.match("t", "2026-01-01", "A", "B", section="Tests", fmt="Test", winner="A")
    b.inns("t", 1, "A", "B", [("A1", 90, 100, True), ("A2", 30, 100, True)]).inns("t", 2, "B", "A", [("B1", 0, 20, True), ("B2", 0, 20, True)])
    b.bowl("t", 1, "B", "A", [("B1", 200, 120, 2)]).bowl("t", 2, "A", "B", [("A2", 40, 0, 2)])
    c = b.career()
    d = VL.added(c, [(["t"], ["t"])], "A").set_index("player")
    usual = 120 / 4                                         # 120 runs off the bat, four times out
    assert d.bat["A1"] == pytest.approx(90 - usual) and d.bat["A2"] == pytest.approx(0)
    assert d.ball["A2"] == pytest.approx(2 * (120 / 4) - 0) and not d.bowled["A1"] and d.both["A2"] == pytest.approx(60)
    # the same card as a one-day game
    b = Book()
    b.match("o", "2026-01-01", "A", "B", section="ODIs", fmt="ODI", winner="A")
    b.inns("o", 1, "A", "B", [("A1", 90, 100, True), ("A2", 30, 100, True)]).inns("o", 2, "B", "A", [("B1", 0, 20, True), ("B2", 0, 20, True)])
    b.bowl("o", 1, "B", "A", [("B1", 200, 120, 2)]).bowl("o", 2, "A", "B", [("A2", 40, 0, 2)])
    d = VL.added(b.career(), [(["o"], ["o"])], "A").set_index("player")
    pace, out, wk = 120 / 240, 4 / 240, WICKET_VALUE["one"]
    assert d.bat["A1"] == pytest.approx(90 - 100 * pace + (100 * out - 1) * wk) and d.bat["A2"] == pytest.approx(30 - 100 * pace + (100 * out - 1) * wk)
    assert d.ball["A2"] == pytest.approx(40 * pace - 0 + (2 - 40 * out) * wk)


@pytest.mark.parametrize("sec", ["Indian Premier League", "Tests", "ODIs"])
def test_what_everybody_added_comes_to_nothing_over_a_whole_competition(two, sec):
    """Against the usual of the same place in the order, all the batters together are level, and so are all the bowlers: nothing is made up."""
    m = two.matches
    if not (m.section == sec).any():
        pytest.skip("not played in this made-up career")
    ids = list(m.match_id[m.section == sec])
    teams = sorted(set(m.home[m.section == sec]) | set(m.away[m.section == sec]))
    d = pd.concat([VL.added(two, [(ids, ids)], t) for t in teams])
    size = d.bat.abs().sum()
    assert abs(d.bat.sum()) < 0.02 * size and abs(d.ball.sum()) < 0.02 * d.ball.abs().sum(), (d.bat.sum(), d.ball.sum())

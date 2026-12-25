"""Tournaments with a second group stage (25 December: both stages were counted in one table, so a World Cup's places, races and chances were wrong; a side at 0% won an Asia
Trophy), the plate group, and the odds as they stand on the first days of a season, when only some sides have played."""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest

from ccstats import excitement as EX
from ccstats import goals as GL
from ccstats import odds as OD
from ccstats import planning as PLN
from ccstats import seasonal as SN
from ccstats import shapes as SH
from ccstats import tables as TB
from ccstats import teamplay as TP
from fakecareer import Book


class Cup:
    """A tournament played out from its results: who beats whom is the caller's, the margin too (runs)."""

    def __init__(self, event: str, fmt: str, season: str = "2030", section: str = "", level: str = "International"):
        self.b, self.k, self.day = Book(), 0, pd.Timestamp(f"{season[:4]}-02-01")
        self.event, self.fmt, self.season, self.section, self.level = event, fmt, season, section or event, level

    def play(self, home: str, away: str, winner: str, stage: str = "Group", by: int = 10, days: int = 0):
        self.k += 1
        self.day += pd.Timedelta(days=days)
        mid, top = f"{self.season}-{self.k:03}", 200
        self.b.match(mid, f"{self.day:%Y-%m-%d}", home, away, section=self.section, event=self.event, competition=self.event, season=self.season, fmt=self.fmt, stage=stage,
                     level=self.level, winner=winner, result="win" if winner else "no result", neutral=True)
        self.b.m[-1]["knockout"] = stage in ("Semi-final", "Final", "Quarter-final", "Plate Final")
        if winner:
            for no, (t, o) in enumerate(((home, away), (away, home)), start=1):
                r = top if t == winner else top - by
                self.b.inns(mid, no, t, o, [(f"{t} {q}", r // 10, 12, False) for q in range(1, 11)], extras=r % 10)
                self.b.bowl(mid, no, o, t, [(f"{o} {q}", 24, r // 5, 0) for q in range(7, 12)])
        return self

    def groups(self, groups: list[list[str]], by: int = 10):
        """Every group once round, the side named first always the better one, a day for each round of games."""
        games = [list(itertools.combinations(g, 2)) for g in groups]
        for row in itertools.zip_longest(*games):
            for g in row:
                if g:
                    self.play(g[0], g[1], g[0], by=by)
            self.day += pd.Timedelta(days=1)
        return self

    def career(self):
        return self.b.career()


def world_cup(upto: str = "all", season: str = "2030", cup: Cup | None = None):
    """A T20 World Cup of twenty sides, A1 to D5, the lower number always better; in the Super Eight A1 and D1 win their tables."""
    c = cup or Cup("T20 World Cup", "T20I", season, "T20Is")
    c.groups([[f"{g}{i}" for i in range(1, 6)] for g in "ABCD"])
    if upto == "groups":
        return c
    one, two = ["A1", "B2", "C1", "D2"], ["D1", "A2", "B1", "C2"]
    for r in ((0, 1, 2, 3), (0, 2, 1, 3), (0, 3, 1, 2)):
        for t in (one, two):
            c.play(t[r[0]], t[r[1]], t[r[0]], "Super Eight").play(t[r[2]], t[r[3]], t[r[2]], "Super Eight")
        c.day += pd.Timedelta(days=1)
        if upto == "one day":
            return c
    if upto == "eights":
        return c
    c.play("A1", "A2", "A1", "Semi-final", days=1).play("D1", "B2", "D1", "Semi-final", days=1).play("A1", "D1", "A1", "Final", days=1)
    return c


# --------------------------------------------------------------------------- the tables
def test_a_super_eight_has_tables_of_its_own():
    c = world_cup().career()
    got = TB.league_tables(c, c.matches.match_id)
    assert [x[0] for x in got] == ["Super Eight · Group 1", "Super Eight · Group 2", "Group A", "Group B", "Group C", "Group D"]
    first = {x[0]: x[1] for x in got}
    assert sorted(map(sorted, (first["Super Eight · Group 1"].team, first["Super Eight · Group 2"].team))) == [["A1", "B2", "C1", "D2"], ["A2", "B1", "C2", "D1"]]
    for label, t, rule in got:
        assert (t.played == (3 if "Super" in label else 4)).all() and ("only the Super Eight's games count" in rule) == ("Super" in label)
        assert list(t.points) == ([6, 4, 2, 0] if "Super" in label else [8, 6, 4, 2, 0])
    assert [x[0] for x in TB.current(got)] == ["Super Eight · Group 1", "Super Eight · Group 2"]
    # a side's place is in the stage it is in; one that went out keeps its group's
    ids = c.matches.match_id
    assert SN.table_position(c, ids, "D1") == (1, 4, next(x for x in first if "D1" in set(first[x].team) and "Super" in x))
    assert SN.table_position(c, ids, "D4") == (4, 5, "Group D")
    # what stands beside each side is from its own table's games
    x = SN.table_extras(c, ids, first["Group A"], "Group A").set_index("team")
    assert x.form["A2"] == "L W W W" and x.form["A5"] == "L L L L"
    t = next(first[k] for k in first if "Super" in k and "A2" in set(first[k].team))
    y = SN.table_extras(c, ids, t, "Super Eight").set_index("team")
    assert len(y.form["A2"].split()) == 3 and not y.moved.isna().any()


def six(upto: int = 99):
    """An ODI World Cup of two groups of seven, X1 to Y7. In their group X3 beat X1 and X2 (the points worth most later) and lost to X4; X1 beat X2. In the Super Six
    every X beats every Y, by little; Y1 beat Y2 and Y3, Y2 beat Y3."""
    c = Cup("ODI World Cup", "ODI", "2031", "ODIs")
    for g in "XY":
        for a, b in itertools.combinations(range(1, 8), 2):
            w = a
            if g == "X" and (a, b) in ((1, 3), (2, 3), (3, 4), (4, 5)):
                w = b
            c.play(f"{g}{a}", f"{g}{b}", f"{g}{w}", by=100 if (g, a, b) == ("Y", 1, 2) else 10)
        c.day += pd.Timedelta(days=1)
    for k, (x, y) in enumerate((i, (i + j) % 3) for j in range(3) for i in range(3)):
        if k >= upto:
            break
        c.play(f"X{x + 1}", f"Y{y + 1}", f"X{x + 1}", "Super Six", by=20 - 5 * x, days=int(k % 3 == 0))
    return c


def test_a_super_six_brings_its_points_along():
    c = six().career()
    label, t, rule = TB.league_tables(c, c.matches.match_id)[0]
    t = t.set_index("team")
    assert label == "Super Six" and "brings along the points" in rule and "net run rate is from the Super Six's games alone" in rule
    # three wins each for the X's, and what they took from each other in the group: X3 beat both, X1 beat X2
    assert t.points.to_dict() == dict(X3=10, X1=8, X2=6, Y1=4, Y2=2, Y3=0) and list(t.index) == ["X3", "X1", "X2", "Y1", "Y2", "Y3"]
    assert (t.played == 5).all()
    # Y1's hundred-run win over Y2 was in the group: no part of the rate, which is -(20 + 15 + 10) runs in three games of fifty overs
    assert t.nrr["Y1"] == pytest.approx(-(20 + 15 + 10) / 150 * 300 / 120) or t.nrr["Y1"] < 0
    own = c.matches[c.matches.stage == "Super Six"]
    from ccstats.analysis import team_table
    assert t.nrr["Y1"] == pytest.approx(team_table(c, own.match_id).set_index("team").nrr["Y1"])
    # after its first day (one game each) every point brought along already stands, also against one that hasn't played in it yet
    day = six(2).career()
    label, t, _ = TB.league_tables(day, day.matches.match_id)[0]
    t = t.set_index("team")
    assert label == "Super Six" and t.points.to_dict() == dict(X1=4, X2=2, Y1=4, Y2=2) and (t.played == 3).all()


def test_the_place_after_every_day_is_a_race_of_its_own_stage():
    c = six().career()
    r = TP.position_race(c, c.matches.match_id)
    s = r[r.group == "Super Six"]
    assert r.group.iloc[0] == "Super Six" and s["round"].max() == 3 and sorted(s.team.unique()) == ["X1", "X2", "X3", "Y1", "Y2", "Y3"]
    end = s[s["round"] == 3].sort_values("position")
    assert list(end.team) == ["X3", "X1", "X2", "Y1", "Y2", "Y3"] and list(end.points) == [10, 8, 6, 4, 2, 0]
    d = TP.qualification_defaults(c, "ODI World Cup", "2031")
    assert (d["games"], d["places"], d["groups"], d["stage"], d["onto"]) == (5, 4, 1, "Super Six", "")
    q = TP.qualification(c, "ODI World Cup", "2031", d["games"], d["places"]).set_index("team")
    assert q.status.to_dict() == dict(X3="Through", X1="Through", X2="Through", Y1="Through", Y2="Out", Y3="Out")


def test_the_draw_is_told_apart_as_soon_as_it_can_be():
    through = [("A1", "A2"), ("B1", "B2"), ("C1", "C2"), ("D1", "D2")]
    every = SH.halves(through, [])
    assert len(every) == 3 and all(len(a) == len(b) == 4 and a | b == {x for p in through for x in p} for a, b in every)
    assert all(sum(x.endswith("1") for x in a) == 2 for a, _ in every)
    assert SH.halves(through, [("A1", "B2"), ("A1", "C1")]) == [({"A1", "C1", "B2", "D2"}, {"A2", "C2", "B1", "D1"})]
    # after one day of a Super Eight (every side has played once) the results leave one way only
    c = world_cup("one day").career()
    got = TB.current(TB.league_tables(c, c.matches.match_id))
    assert sorted(sorted(t.team) for _, t, _ in got) in ([["A1", "B2", "C1", "D2"], ["A2", "B1", "C2", "D1"]], [sorted(f"{g}{i}" for g in "ABCD" for i in (1, 2))])


# --------------------------------------------------------------------------- the chances
def test_the_chances_go_through_every_stage():
    c = world_cup("groups").career()
    d = OD.season_odds(c, "T20 World Cup", "2030")
    t = d["table"].set_index("team")
    assert d["state"] == "open" and d["onto"] == "Super Eight" and len(t) == 20
    # the groups are over: who is in the Super Eight is certain, the rest isn't
    assert (t.next == [100.0 if x[1] in "12" else 0.0 for x in t.index]).all()
    assert t.title.sum() == pytest.approx(100) and t.playoffs.sum() == pytest.approx(400) and (t.title <= t.playoffs).all() and (t.playoffs <= t.next).all()
    assert (t.title[[x for x in t.index if x[1] in "12"]] > 0).all() and (t.title[[x for x in t.index if x[1] not in "12"]] == 0).all()
    # and in the Super Eight its own tables count: A1 is through after three wins, D2, beaten three times, is out
    c = world_cup("eights").career()
    d = OD.season_odds(c, "T20 World Cup", "2030")
    t = d["table"].set_index("team")
    assert len(t) == 8 and d["onto"] == "" and d["stage"] == "Super Eight" and d["places"] == 2 and d["groups"] == 2
    assert t.playoffs.to_dict() == {x: 100.0 if x in ("A1", "B2", "D1", "A2") else 0.0 for x in t.index} and t.title.sum() == pytest.approx(100)
    # half way: the same as it stood then in a tournament long over
    over, day = world_cup().career(), world_cup("one day").career()
    then = OD.season_odds(over, "T20 World Cup", "2030", before=day.matches.date.max() + pd.Timedelta(days=1))["table"].set_index("team")
    now = OD.season_odds(day, "T20 World Cup", "2030")["table"].set_index("team")
    assert set(then.index) == set(now.index) and then.points.to_dict() == now.points.to_dict() and (now.left == 2).all()
    assert abs(then.title - now.title.reindex(then.index)).max() < 6


def test_a_super_six_is_played_out_with_the_points_it_brings():
    c = six(0).career()       # (the groups over, no Super Six game yet)
    t = OD.season_odds(c, "ODI World Cup", "2031")["table"].set_index("team")
    assert set(t.index[t.next == 100]) == {"X1", "X2", "X3", "Y1", "Y2", "Y3"} and t.playoffs.sum() == pytest.approx(400)
    assert t.playoffs["Y1"] > t.playoffs["Y2"] + 8 > t.playoffs["Y3"] + 16          # (four, two and no points brought along)
    c = six().career()
    t = OD.season_odds(c, "ODI World Cup", "2031")["table"].set_index("team")
    assert t.playoffs.to_dict() == dict(X3=100, X1=100, X2=100, Y1=100, Y2=0, Y3=0)


def test_semi_finals_not_page_playoffs():
    """1st v 4th and 2nd v 3rd: with the 1st and the 4th unbeatable in turn, the title is theirs, and a first place has no second chance."""
    order = [(np.array([[0, 1, 2, 3, 4, 5]] * 200), np.zeros((200, 6)))]
    rng = np.random.default_rng(1)
    elo = np.array([3000.0, 1500, 1500, 9000, 1500, 1500])
    assert (OD._title(rng, elo, order, 4, semis=True) == 3).all()
    # the One-Day Cup: a group's winner waits for the game of its own group's runner-up v the other's third
    a, b = (np.array([[0, 1, 2]] * 400), np.zeros((400, 3))), (np.array([[3, 4, 5]] * 400), np.zeros((400, 3)))
    elo = np.array([1500.0, 1500, 9000, 8000, 1500, 1500])
    assert (OD._title(rng, elo, [a, b], 3) == 2).all()


def test_the_first_days_of_a_season_give_nobody_the_title():
    """One game played: until 25 December its two sides had the whole league to themselves."""
    c = Cup("Indian Premier League", "T20", "2030", level="Franchise").play("Team 1", "Team 2", "Team 1").career()
    d = OD.season_odds(c, "Indian Premier League", "2030")
    t = d["table"].set_index("team")
    assert d["unseen"] == 8 and list(t.index) == ["Team 1", "Team 2"] and 5 < t.title.min() <= t.title.max() < 25 and t.playoffs.max() < 70 and t.left.to_dict() == {"Team 1": 13, "Team 2": 13}
    # the sides still to come are last season's, with what they're worth: a much stronger one takes its share
    b = Cup("T20 World Cup", "T20I", "2028", "T20Is")
    world_cup(cup=b)
    b.season, b.k, b.day = "2030", 0, pd.Timestamp("2030-02-01")
    b.play("A1", "A5", "A1").play("B4", "B5", "B4")
    d = OD.season_odds(b.career(), "T20 World Cup", "2030")
    t = d["table"].set_index("team")
    assert d["unseen"] == 16 and t.title.sum() < 60 and t.title["A1"] > t.title["B5"] and t.next.max() < 100
    d = OD.season_odds(b.career(), "T20 World Cup", "2030", known=[("A1", "D1")])       # (your schedule names another side)
    assert d["unseen"] == 16 or d["unseen"] == 15


def test_a_table_that_is_over_is_certain():
    """A group whose games are all played has its places fixed, while the others go on (the net run rate still wandered until 25 December)."""
    c = Cup("Pakistan Cup", "List A", "2030", level="Domestic")
    for a, b in itertools.combinations(range(1, 6), 2):
        c.play(f"P{a}", f"P{b}", f"P{b}" if (a, b) == (2, 3) else f"P{a}", by=11 if a == 2 else 10)
        c.day += pd.Timedelta(days=1)
    # P2 and P3 level on points and wins, P3's rate a touch lower or higher: whoever leads now stays
    c.play("Q1", "Q2", "Q1").play("Q3", "Q4", "Q3").play("Q1", "Q3", "Q1").play("Q2", "Q5", "Q2")
    x = c.career()
    t = OD.season_odds(x, "Pakistan Cup", "2030")["table"].set_index("team")
    assert set(t.playoffs[[f"P{i}" for i in range(1, 6)]]) == {0.0, 100.0}
    assert set(t.index[t.playoffs == 100]) == set(next(q for n, q, _ in TB.league_tables(x, x.matches.match_id) if "P1" in set(q.team)).team[:2])


def test_a_plate_group_plays_for_the_plate():
    c = Cup("Ranji Trophy", "First-class", "2030/31", level="Domestic")
    elite = [[f"{g}{i}" for i in range(1, 9)] for g in "EFGH"]
    c.groups([*elite[:1], [f"P{i}" for i in range(1, 7)], *elite[1:]])
    x = c.career()
    x.matches["section"] = "Ranji Trophy"
    names = [n for n, _, _ in TB.league_tables(x, x.matches.match_id)]
    assert names == ["Group A", "Group B", "Group C", "Group D", "Plate Group"]
    d = OD.season_odds(x, "Ranji Trophy", "2030/31")
    t = d["table"].set_index("team")
    assert (t.title[[f"P{i}" for i in range(1, 7)]] == 0).all() and t.title.sum() == pytest.approx(100) and t.title["E1"] > 0
    assert set(t.index[t.playoffs == 100]) == {f"{g}{i}" for g in "EFGHP" for i in (1, 2)}
    c.play("P1", "P2", "P1", "Plate Final", days=1)
    x = c.career()
    assert TB.league_tables(x, x.matches.match_id)[-1][1].played.max() == 5, "the Plate Final is a final, not a league game"
    assert OD.season_odds(x, "Ranji Trophy", "2030/31")["state"] != "none"


# --------------------------------------------------------------------------- everything that goes by them
def test_a_goal_ends_when_the_side_is_out():
    """A tournament is a goal under its own name (until 25 December "win the T20Is 2030" counted every T20I of the year), and it's over once the side can't go on."""
    c = world_cup("one day").career()
    where = dict(section="T20 World Cup", season="2030")
    for t, want in (("A4", True), ("A1", False)):
        for go, more in ((GL._title, {}), (GL._top, dict(n=0))):
            g = go(c, dict(team=t, **where, **more))
            assert (g["status"] == "missed") == want, (t, g)
            assert go(c, dict(team=t, section="T20Is", season="2030", **more)) == g          # (one set the old way)
    assert "didn't reach the Super Eight" in GL._title(c, dict(team="A4", **where))["text"]
    assert "chance of winning it" in GL._title(c, dict(team="A1", **where))["text"]
    ch = GL.choices(c, "A1")
    assert ch["leagues"] == ["T20 World Cup"] and ch["seasons"]["T20 World Cup"] == ["2030"]
    assert [(g["kind"], g["section"]) for g in GL.suggested(c, "A1", []) if g["kind"] in ("title", "top")] == [("title", "T20 World Cup"), ("top", "T20 World Cup")]
    assert not [g for g in GL.suggested(c, "A4", []) if g["kind"] in ("title", "top")]
    over = world_cup().career()
    assert GL._title(over, dict(team="A1", **where))["status"] == "achieved" and GL._title(over, dict(team="D1", **where))["text"] == "Not won: A1 won it."
    assert GL._top(over, dict(team="B2", n=0, **where))["status"] == "achieved" and GL._top(over, dict(team="B1", n=0, **where))["status"] == "missed"
    p = PLN.tournament_path(world_cup("groups").career(), "A1", "T20 World Cup", "2030")
    assert p["onto"] == "Super Eight" and p["next"] == 100 and p["playoffs"] < 100


def test_a_late_super_eight_game_is_a_race():
    c = world_cup("eights").career()
    got = EX.league_race(c, c.matches)
    words = {w for _, w in got.values()}
    assert any("Super Eight" in w for w in words) and all("league" not in w for w in words), words


def test_a_series_in_the_schedule_is_no_world_cup_game():
    from ccstats import ahead as AH
    c = world_cup("one day").career()
    ups = {"A1": pd.DataFrame([dict(section="T20Is", format="T20I", opponent="B2", prep="around", name="", said="", when=c.matches.date.max(), year=2030, venue="home")])}
    assert AH.known_games(c, ups, "T20 World Cup", "2030") == []


def test_games_between_the_groups_are_played_too():
    """The Blast: six sides a group, everyone twice in its own group and two games against the others' sides (until 25 December those were taken for more games in the group)."""
    groups = [[f"{g}{i}" for i in range(1, 7)] for g in "NMS"]
    left = {t: 2 for g in groups for t in g}
    got = OD._cross_left(groups, left, {}, [("N1", "S1"), ("N1", "N2")])
    assert got[0] == ("N1", "S1") and len(got) == 18 and all(a[0] != b[0] for a, b in got)
    assert all(sum(t in p for p in got) == 2 for t in left) and len({frozenset(p) for p in got}) >= 16
    c = Cup("T20 Blast", "T20", "2030", level="Domestic")
    for g in groups:
        for a, b in itertools.combinations(g, 2):
            c.play(a, b, a, {"N": "North Group", "M": "Mid & West", "S": "South Group"}[g[0][0]], days=1)
    x = c.career()
    d = OD.season_odds(x, "T20 Blast", "2030")
    assert (d["games"], d["places"], d["extra"], d["groups"]) == (12, 2, 2, 3) and set(d["table"].left) == {7}
    S = OD._Season(x, "T20 Blast", "2030", None, None)
    fx = S.to_play([(g.label, sorted(g.members), False) for g in S.first], {t: 5 for g in groups for t in g}, 12, {}, [], S.league, None)
    assert sum(a[0] != b[0] for a, b in fx) == 18 and sum(a[0] == b[0] for a, b in fx) == 45
    assert d["table"].title.sum() == pytest.approx(100) and d["table"].playoffs.sum() == pytest.approx(800)


def test_a_game_washed_out_without_a_card_is_not_played_again():
    """A league long over where one game has no scorecard: as it stood then, its two sides had only the games that followed (they were given another until 25 December)."""
    c = Cup("Some League", "T20", "2030", level="Domestic")
    for a, b in itertools.combinations("ABCDEF", 2):
        if (a, b) != ("A", "B"):
            c.play(a, b, a, "", days=1)
    c.play("A", "B", "A", "Final", days=2)
    x = c.career()
    m = x.matches[~x.matches.knockout.astype(bool)]
    day = sorted(m.date.unique())[8]
    t = OD.season_odds(x, "Some League", "2030", before=pd.Timestamp(day))["table"].set_index("team")
    later = m[m.date >= day]
    assert all(t.left[s] == int(((later.home == s) | (later.away == s)).sum()) for s in "ABCDEF") and t.left["A"] + t.played["A"] == 4

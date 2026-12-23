"""Round 8 (the owner's picks of 18 December): each piece's own tests, and a check for its whole kind."""

from __future__ import annotations

import math
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ccstats import excitement as EX
from ccstats import rankings as R
from ccstats import winprob as WP
from fakecareer import Book

ROOT = Path(__file__).parent.parent


# --------------------------------------------------------------------------- fix 1 · honest chances
def _league(book: Book, section: str, level: str, n: int, predictive: bool, seed: int, start: str = "2026-01-01"):
    """`n` games between 8 sides: results that follow the sides' strength (predictive) or a coin toss."""
    rng = np.random.default_rng(seed)
    teams = [f"{section[:4]}{i}" for i in range(8)]
    day = pd.Timestamp(start)
    for k in range(n):
        a, b = (str(x) for x in rng.choice(teams, 2, replace=False))
        pa = R.win_chance(teams.index(a) * 60, teams.index(b) * 60) if predictive else 0.5
        book.match(f"{section}-{k}", str((day + pd.Timedelta(days=k)).date()), a, b, section=section, fmt="T20",
                   level=level, winner=a if rng.random() < pa else b)
    return book


def _career(book: Book):
    c = book.career()
    c.matches["result"] = ""
    c.count_fielding = False
    return c


def test_chances_are_weighed_by_how_well_the_ratings_have_predicted_results_there():
    """18 December, the owner's saves: where the ratings predict results (internationals) their chances stand; where
    results are close to a coin toss (franchise leagues: the side rated higher won 40-50%) the chances are pulled
    toward 50-50, and the line beside them says so."""
    b = Book()
    _league(b, "Real", "International", 500, True, 1)
    _league(b, "Toss", "Franchise", 500, False, 2)
    c = _career(b)
    real, toss = R.chance_scale(c, "Real"), R.chance_scale(c, "Toss")
    assert real["basis"] == "own" and real["scale"] >= 0.6, real
    assert toss["basis"] == "own" and toss["scale"] <= 0.45, toss
    assert "pulled toward 50–50" in R.chance_line(c, "Toss")
    assert "pulled toward" not in R.chance_line(c, "Real")
    # the predicted result's first step uses it: the two sides furthest apart in the coin-toss league stay near 50-50
    table, _ = R.team_elo(c, "Toss")
    top, bottom = table.team.iloc[0], table.team.iloc[-1]
    raw = R.win_chance(table.elo.iloc[0], table.elo.iloc[-1])
    no_games = pd.DataFrame(columns=["match_id", "team", "opponent", "outcome", "venue", "format"])
    first = WP._chance(c, [], no_games, table.elo.iloc[0], table.elo.iloc[-1], top, bottom, "neutral",
                       toss["scale"])["steps"][0]
    assert abs(first[2] - 50) < abs(raw * 100 - 50) and "weighed" in first[1], (first, raw)


def test_few_games_borrow_their_kind_and_otherwise_stand_as_they_are():
    """A competition with under 100 games with a winner uses every competition of its kind together; with too few
    of those as well, the ratings' chances are used as they are, and the line says why."""
    b = Book()
    _league(b, "LgA", "Franchise", 60, False, 3)
    _league(b, "LgB", "Franchise", 60, False, 4, start="2027-01-01")
    _league(b, "Tiny", "Domestic", 30, True, 5)
    c = _career(b)
    a = R.chance_scale(c, "LgA")
    assert a["basis"] == "Franchise" and a["games"] == 120, a
    tiny = R.chance_scale(c, "Tiny")
    assert tiny["basis"] == "few" and tiny["scale"] == 1.0, tiny
    assert "Too few games" in R.chance_line(c, "Tiny")
    # as it stood before a date: only the games before it count (a chance worked out then can't know later results)
    early = R.chance_scale(c, "LgA", before="2026-01-20")
    assert early["basis"] == "few", early


def test_every_chance_from_the_ratings_goes_through_the_weighing():
    """The whole kind: no page or sum turns a rating gap into a chance on its own (it would skip the weighing for
    the competition). The ratings' own update, the weighing itself and its fit are the only places allowed."""
    allowed = {("ccstats/rankings.py", 3)}
    found = []
    for f in list((ROOT / "ccstats").glob("*.py")) + list((ROOT / "server").glob("*.py")):
        n = len(re.findall(r"10 \*\* \(", f.read_text(encoding="utf-8")))
        if n:
            found.append((str(f.relative_to(ROOT)).replace("\\", "/"), n))
    assert set(found) == allowed, found
    assert R.win_chance(1500, 1500, 0.7) == 0.5 and R.win_chance(1800, 1500, 0.0) == 0.5


# --------------------------------------------------------------------------- the match rating from the whole match
def _fin(**kw):
    base = dict(super_over="", result_type="win", innings_win=False, margin_runs=float("nan"),
                margin_wickets=float("nan"), winner="B", format="T20", rain=False)
    return SimpleNamespace(**{**base, **kw})


def _chase_card(chased: int, balls: int, at_nine: int):
    """A T20 chase of 161 won by 1 wicket: (innings, falls of wickets), the 9th wicket down at `at_nine`."""
    inn = pd.DataFrame([dict(innings_no=1, team="A", runs=160, wickets=7, balls=120),
                        dict(innings_no=2, team="B", runs=chased, wickets=9, balls=balls)])
    fow = pd.DataFrame([dict(innings_no=2, wicket=w, score=s) for w, s in
                        zip(range(1, 10), [10, 20, 30, 40, 50, 60, 70, 80, at_nine])])
    return inn, fow


def test_a_win_by_wickets_counts_by_what_the_last_pair_had_to_make():
    """18 December, the owner's pick (idea C): a last pair making 20 is a thriller with overs to spare; one needing 1
    isn't, off the last over or not. A 1-wicket T20 win with 20 balls left: the last pair making 12 or more is the
    full finish, making 1 a little over half."""
    inn, fow = _chase_card(161, 100, 141)                           # needed 20 at 141/9
    f, words = EX.finish(_fin(margin_wickets=1), inn, "t20", fow)
    assert f == pytest.approx(1.0) and words == "won by 1 wicket, the last pair making 20"
    inn, fow = _chase_card(161, 100, 160)                           # needed 1 at 160/9
    f, words = EX.finish(_fin(margin_wickets=1), inn, "t20", fow)
    bl = math.exp(-20 / 6)
    assert f == pytest.approx(1 - (1 - (0.5 + 0.5 / 12)) * (1 - bl)) and words == "won by 1 wicket"
    # without the falls of wickets (an old caller) the finish is the wickets' and balls' alone
    assert EX.finish(_fin(margin_wickets=1), inn, "t20")[0] == pytest.approx(1.0)


def test_a_super_over_is_the_top_finish_there_is():
    """18 December: with the finish worth 5 of the 10, a tie and a super over has to stay above every other finish
    (under the first draft it fell to 5th). The whole kind: every result a T20, one-day game or Test can have."""
    so, _ = EX.finish(_fin(super_over="B", result_type="tie", winner=""), pd.DataFrame(), "t20")
    assert so == EX.SUPER_OVER > 1
    top = 0.0
    for kind, fmt, balls in (("t20", "T20", 120), ("one", "ODI", 300), ("multi", "First-class", 0)):
        for runs in range(1, 300, 3):
            top = max(top, EX.finish(_fin(margin_runs=runs, winner="A", format=fmt), pd.DataFrame(), kind)[0])
        for w in range(1, 11):
            for left in range(0, max(balls, 1), 7):
                inn, fow = _chase_card(161, (balls or 300) - left, 141)
                top = max(top, EX.finish(_fin(margin_wickets=w, format=fmt), inn, kind, fow)[0])
    assert top <= 1.0 < so


def test_twists_and_turns_from_the_win_chance_line():
    """How far the chances moved in all (half the summed changes, in points) and how often the favourite changed,
    counting only the points the model judged from enough matches."""
    n = EX.W.MIN_GAMES
    line = pd.DataFrame(dict(W=[50, 80, 30, 70, 20, 90], D=0, L=[50, 20, 70, 30, 80, 10], T=0, n=n))
    swing = (30 + 50 + 40 + 50 + 70)            # each step moves W and L by the same, so half the sum is W's move
    # (level at the start, so the first side named is the favourite there: it changes 4 times after)
    t, words = EX.twists(line, "t20")
    assert t == pytest.approx(min(1.0, 0.65 * swing / 200 + 0.35 * min(1.0, 4 / 6)))
    assert words == "the favourite changed 4 times"
    t, words = EX.twists(line.head(3), "t20")   # 50-50, 80-20, 30-70: 80 points moved, the favourite changed once
    assert t == pytest.approx(0.65 * 80 / 200 + 0.35 / 6) and words == "the win chance swung 80 points"
    assert EX.twists(line.assign(n=n - 1), "t20") == (0.0, "")     # judged from too few matches: nothing


def test_a_shock_result_from_the_winners_chance_before_the_game():
    """Under 35% a shock (judged on the chance as shown), 15% or less the full half point; the words say the chance
    as it's shown and never contradict the line."""
    assert EX.shock(None) == (0.0, "") and EX.shock(0.5) == (0.0, "")
    assert EX.shock(0.349) == (0.0, "")             # shows as 35%: not under 35%
    k, words = EX.shock(0.25)
    assert k == pytest.approx(0.5) and words == "a shock result (the winners had a 25% chance before it)"
    k, words = EX.shock(0.11)
    assert k == 1.0 and words == "a shock result (the winners had an 11% chance before it)"


def _round_robin(book: Book, results: dict):
    """Six sides, one round each day, each pair once: `results` maps each game to its winner."""
    rounds = [("A-F", "B-E", "C-D"), ("A-E", "F-D", "B-C"), ("A-D", "E-C", "F-B"), ("A-C", "D-B", "E-F"),
              ("A-B", "C-F", "D-E")]
    for i, games in enumerate(rounds, start=1):
        for g in games:
            home, away = g.split("-")
            book.match(f"lg-{g}", f"2026-04-0{i}", home, away, section="Lg", fmt="T20", level="Franchise",
                       competition="Lg", event="Lg", season="2026", winner=results.get(g, min(home, away)))
    return book


def test_late_league_games_in_the_race_to_go_through():
    """A league game in its last rounds between two sides both within one win of the last place that goes through
    counts for the stakes as much as a semi-final, from the points table before it. Six sides, five rounds, four go
    through, the side earlier in the alphabet always wins: before round 4 the table is A 6, B 6, C 4, D 2, E 0, F 0
    (the line for 4th place at 1 point), so only E v F is a race game; before round 5 it's A 8, B 8, C 4, D 2, E 2,
    F 0 (the line at 2), so C v F and D v E are."""
    c = _career(_round_robin(Book(), {}))
    race = EX.league_race(c, c.matches)
    assert set(race) == {"lg-E-F", "lg-C-F", "lg-D-E"}, race
    assert race["lg-E-F"] == (0.7, "a late league game in the race to go through")
    # the same games as a bilateral series aren't a league
    b = _round_robin(Book(), {})
    for x in b.m:
        x["competition"] = "T20I"
    assert EX.league_race(_career(b), _career(b).matches) == {}


def test_every_a_or_an_before_a_changing_word_is_worked_out():
    """18 December: the match rating said "a eliminator" and "a 8-wicket haul". The whole kind: no sentence on the
    engine, the server or the pages puts a fixed "a" or "an" before a word or number that changes; each goes through
    a_an (aAn on the pages), and the two say the same."""
    from ccstats.stats import a_an
    found = []
    for f in list((ROOT / "ccstats").glob("*.py")) + list((ROOT / "server").glob("*.py")):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), start=1):
            if re.search(r"f[\"'].*\b[aA]n? \{", line):
                found.append(f"{f.name}:{i}")
    for f in (ROOT / "web" / "src").rglob("*.ts*"):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), start=1):
            if re.search(r"\b[aA]n? \$\{", line):
                found.append(f"{f.name}:{i}")
    assert not found, found
    said = {8: "an", 11: "an", 18: "an", 80: "an", 86: "an", 800: "an", 8000: "an", 11000: "an", 1: "a", 12: "a",
            100: "a", 1000: "a", 81: "an", "eliminator": "an", "Eliminator": "an", "opener": "an", "all-rounder": "an",
            "one-day game": "a", "batter": "a", "hour": "an", "qualifier 2": "a", "8-wicket": "an", "Extras": "an"}
    assert {w: a_an(w) for w in said} == said
    ts = (ROOT / "web" / "src" / "format.ts").read_text(encoding="utf-8")
    py = (ROOT / "ccstats" / "stats.py").read_text(encoding="utf-8")
    for words in ("one|once|uni|use|usu|eu|ufo|uk", "hour|honest|honour|heir"):
        assert words in ts and all(f'"{w}"' in py for w in words.split("|")), words


# --------------------------------------------------------------------------- World Cup hosts (the owner's request)
def _world_cup(book: Book, year: int = 2027):
    """A made-up ODI World Cup: five games on neutral grounds, South Africa named second in one of theirs."""
    games = [("wc1", "England", "India", "England"), ("wc2", "Australia", "South Africa", "South Africa"),
             ("wc3", "South Africa", "England", "England"), ("wc4", "India", "Australia", "India"),
             ("wc5", "South Africa", "India", "South Africa")]
    for i, (mid, home, away, winner) in enumerate(games, start=1):
        book.match(mid, f"{year}-10-0{i}", home, away, section="ODIs", fmt="ODI", level="International",
                   competition="ODI World Cup", event="ODI World Cup", season=str(year), winner=winner, neutral=True,
                   stage="Final" if mid == "wc5" else "")
        book.inns(mid, 1, home, away, [("a", 200, 200, True)])
        book.inns(mid, 2, away, home, [("b", 150, 200, True)])
    book.match("bi1", f"{year}-12-01", "South Africa", "England", section="ODIs", fmt="ODI", level="International",
               competition="ODI", winner="South Africa")
    book.inns("bi1", 1, "South Africa", "England", [("a", 250, 250, True)])
    return book


def _wc_career():
    c = _career(_world_cup(Book()))
    c.matches["tiebreak_winner"] = ""
    c.innings["home"] = [t == c.matches.set_index("match_id").home[mid] and not c.matches.set_index("match_id").neutral[mid]
                         for mid, t in zip(c.innings.match_id, c.innings.team)]
    return c


def test_the_hosts_games_count_as_home_and_every_game_as_played_there():
    """18 December, the owner: World Cups are neutral, but they have hosts. With South Africa picked for the 2027
    ODI World Cup: their games are at home (the host named first), the others stay neutral but were played in South
    Africa, the career as read is never changed, and without hosts nothing is copied."""
    from ccstats import hosts as HO
    from ccstats import moments as MO
    c = _wc_career()
    assert list(HO.hostable(c).competition) == ["ODI World Cup"]          # the bilateral ODI has a home side
    assert HO.with_hosts(c, {}) is c and HO.with_hosts(c, {"ODI World Cup|2026": ["India"]}) is c
    h = HO.with_hosts(c, {"ODI World Cup|2027": ["South Africa", "", "South Africa"]})
    m = h.matches.set_index("match_id")
    assert (m.home["wc2"], m.away["wc2"], bool(m.neutral["wc2"])) == ("South Africa", "Australia", False)
    assert not m.neutral["wc3"] and not m.neutral["wc5"] and m.neutral["wc1"] and m.neutral["wc4"]
    assert set(m.hosted_in[m.competition == "ODI World Cup"]) == {"South Africa"} and m.hosted_in["bi1"] == ""
    inn = h.innings
    assert set(inn[inn.home & inn.match_id.str.startswith("wc")].team) == {"South Africa"}
    assert "hosted_in" not in c.matches and c.matches.set_index("match_id").neutral["wc2"]   # the base as it was
    where = MO.host_of(h)
    assert where["wc1"] == "South Africa" and where["bi1"] == "South Africa" and MO.host_of(c)["wc1"] == ""
    assert HO.hosts_of(h, "ODI World Cup", "2027") == ["South Africa"]
    rec = HO.host_record(h)
    assert rec.iloc[0][["host", "games", "won", "lost", "finish"]].tolist() == ["South Africa", 3, 2, 1, "champions"]


def test_hosts_are_saved_with_the_career_from_the_tournament_page_and_the_schedule():
    """The tournament's page saves (and clears) its hosts; adding a tournament in Fixtures with its hosts keeps them
    under its name and the year it starts, so the games count as home when their scorecards arrive."""
    from server import comppage as CP
    from server import fixturespage as FP
    s = SimpleNamespace(hosts={})
    assert CP.set_hosts(s, dict(competition="ODI World Cup", year=2027, hosts=["South Africa", "Zimbabwe"])) == \
        "ODI World Cup 2027: hosted in South Africa & Zimbabwe"
    assert s.hosts == {"ODI World Cup|2027": ["South Africa", "Zimbabwe"]}
    CP.set_hosts(s, dict(competition="ODI World Cup", year=2027, hosts=[]))
    assert s.hosts == {}
    FP._save_hosts(s, dict(name="T20 World Cup", month="2028-02", hosts=["Australia"]))
    assert s.hosts == {"T20 World Cup|2028": ["Australia"]}
    with pytest.raises(ValueError):
        CP.set_hosts(s, dict(competition="ODI World Cup", year="", hosts=["India"]))


def test_every_copy_of_a_career_starts_without_the_old_copys_answers():
    """Found building the hosts (18 December): a career copied with new home and away kept the old copy's saved
    answers' stamp, so it could have shown the answers worked out before the change. The whole kind: every copy is
    made by keep.copy_with, which carries none of them."""
    from ccstats.keep import copy_with
    c = _wc_career()
    c._disk_stamp, c._kept, c._on_career, c._scouting = "old", {"x": 1}, {"y": 2}, {"z": 3}
    c2 = copy_with(c, matches=c.matches.copy())
    assert not [k for k in vars(c2) if k.startswith("_")] and c2.matches is not c.matches and c2.batting is c.batting
    found = []
    for f in list((ROOT / "ccstats").glob("*.py")) + list((ROOT / "server").glob("*.py")):
        text = f.read_text(encoding="utf-8")
        if re.search(r"copy\.copy\((career|c|c2|self\.career)\)", text) and f.name != "keep.py":
            found.append(f.name)
    assert not found, found


# --------------------------------------------------------------------------- Last time v them (the owner's request)
def test_last_time_v_them_marks_everyone_from_the_last_series_and_their_best_three():
    """18 December, the owner: "when I faced them last time who played the best, to choose them". The last series
    between the sides here (or the last tournament meetings): each of your players by their mark out of 10 (the
    Series marks page's), best first, those not in your last 5 games here marked; their best three. Nothing when the
    sides haven't met."""
    from ccstats import marks as MK
    from ccstats import preview as PV
    from ccstats.loader import Career
    from serverkit import FIXTURES
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    m = c.matches
    s = m[m.series_id != ""].sort_values("date").iloc[-1]
    ids = m[m.section == s.section].match_id
    t = PV.last_time(c, ids, s.home, s.away)
    marks = MK.series_marks(c)
    mine = marks[(marks.series == s.series_id) & (marks.team == s.home)]
    assert [r["player"] for r in t["yours"]] == list(mine.sort_values(["mark", "player"], ascending=[False, True]).player)
    assert [r["mark"] for r in t["yours"]] == sorted((r["mark"] for r in t["yours"]), reverse=True)
    assert len(t["theirs"]) <= 3 and all(r["mark"] <= 10 for r in t["theirs"])
    now = PV.recent_xi(c, ids, s.home, games=PV.LAST_TIME_NOW)
    assert all(r["gone"] == (r["player"] not in now) for r in t["yours"])
    assert set(t["games"]) == set(m[m.series_id == s.series_id].match_id)
    assert PV.last_time(c, ids, s.home, "Nobody") is None


# --------------------------------------------------------------------------- 13 finishers · 4 strike rotation
def _chases():
    """Two won chases: a T20 (the chasers' no. 4 25*, no. 9 5*) and an ODI (25* is short of the one-day 30), a T20
    lost chasing, and a Test won in the 4th innings."""
    b = Book()
    for mid, fmt_, sec in (("t1", "T20", "Blast"), ("o1", "List A", "Cup"), ("t2", "T20", "Blast")):
        b.match(mid, "2026-05-01" if mid != "t2" else "2026-05-08", "A", "B", section=sec, fmt=fmt_, level="Domestic",
                winner="B" if mid != "t2" else "A")
        b.inns(mid, 1, "A", "B", [("a1", 150, 120, True)])
        b.inns(mid, 2, "B", "A", [("b1", 40, 30, True), ("b4", 25, 20, False), ("b9", 5, 4, False)])
    b.match("x1", "2026-06-01", "A", "B", section="Shield", fmt="First-class", level="Domestic", winner="B")
    for no, (team, opp) in enumerate((("A", "B"), ("B", "A"), ("A", "B"), ("B", "A")), start=1):
        b.inns("x1", no, team, opp, [(f"{team}{no}", 100, 200, no != 4)])
    return _career(b)


def test_a_chase_seen_home_needs_real_runs_and_each_format_keeps_its_own_bar():
    """18 December, the owner: finishers "only if they get enough runs". Not out at the end of a won white-ball chase
    with 20+ in T20 (30+ one-day): the no. 4 on 25* in the T20 counts, the no. 9 on 5* doesn't; 25* in the one-day
    game is short; a lost chase and a Test never count. The whole kind: each row by its own match's format, so T20s
    and one-day games ticked together each keep their own bar."""
    from ccstats import stats as ST
    c = _chases()
    bat = c.batting.assign(did_bat=True)
    got = bat[ST.finished_chase(c, bat)]
    assert list(zip(got.match_id, got.player)) == [("t1", "b4")]
    assert not ST.finished_chase(c, bat[bat.match_id == "x1"]).any()


def test_strike_rotation_and_chases_finished_in_every_batting_table():
    """Runs off the balls that weren't fours or sixes per 100 such balls, and the chases finished, in the batting
    table every page reads (Stat by stat, Compare players), the same as worked out by hand from the scorecards."""
    from ccstats import stats as ST
    from ccstats.loader import Career
    from serverkit import FIXTURES
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    for sec in ("ODIs", "T20 Blast", "Tests"):
        b, _, _, base = ST.player_tables(c, ST.Scope(sections=[sec]))
        raw = c.batting[c.batting.match_id.isin(c.matches[c.matches.section == sec].match_id) & c.batting.did_bat]
        r = b.sort_values("runs").iloc[-1]
        mine = raw[raw.player == r.player]
        other = (mine.runs - 4 * mine.fours - 6 * mine.sixes).sum() / (mine.balls - mine.fours - mine.sixes).sum() * 100
        assert r.rotation == pytest.approx(other)
        assert int(b.chases_finished.sum()) == int(ST.finished_chase(c, raw).sum())
        assert (b.chases_finished.sum() == 0) == (sec == "Tests")
        assert any(s.id == "rotation" for s in ST.stat_definitions(base)["bat"])
        assert any(s.id == "chases_finished" for s in ST.stat_definitions(base)["bat"]) == (sec != "Tests")


# --------------------------------------------------------------------------- 22 dry spells
def test_dry_spells_count_the_wait_and_the_longest_ever():
    """The innings (or spells) since the last landmark and the longest wait ever, the one going on now included;
    said in plain words, the longest ever right now only from 5."""
    from ccstats import dryspells as DS
    assert DS._run([True, False, False, True, False]) == (1, 2, 3)
    assert DS._run([False] * 6) == (6, 6, -1)
    assert DS._run([False, False, False, True]) == (0, 3, 3)
    r = dict(what="Innings since a fifty", noun="a fifty", now=7, longest=19, unit="innings", never=False, record=False)
    assert DS.line(r) == "7 innings since a fifty (their longest wait: 19)."
    assert DS.line(dict(r, now=19, record=True)) == "19 innings since a fifty: their longest wait ever, right now."
    assert DS.line(dict(r, now=0, longest=1, unit="spells", noun="a wicket")) == \
        "A wicket in their latest spell (their longest wait: 1 spell)."
    assert DS.line(dict(r, never=True, now=8)) == "No fifty yet in 8 innings."


# --------------------------------------------------------------------------- 20 milestone races
def _race_book(n: int = 10, last: int | None = None) -> Book:
    b = Book()
    for k in range(n):
        mid = f"r{k}"
        b.match(mid, f"2030-0{1 + k // 28}-{1 + k % 28:02d}", "Eng", "Ind", winner="Eng")
        b.inns(mid, 1, "Eng", "Ind", [("A1", 95, 150, True), ("A2", 90, 140, True)])
        b.inns(mid, 2, "Ind", "Eng", [("B1", 30, 60, True)])
    if last is not None:
        b.match("rz", "2030-03-01", "Eng", "Ind", winner="Eng")
        b.inns("rz", 1, "Eng", "Ind", [("A1", last, 90, True), ("A2", 0, 3, True)])
        b.inns("rz", 2, "Ind", "Eng", [("B1", 30, 60, True)])
    return b


def test_a_milestone_race_and_who_gets_there_first_at_their_pace():
    """Two players closing on a landmark nobody has reached here (A1 950, A2 900 Test runs, 95 and 90 a match in every one of the
    ten Tests of the season, and nothing else to go by: 92.5 at their place in the order is mixed in, 12 matches' worth, and they're
    picked 10.5 times in 11): A1 needs 1 more match, A2 2, so it's close; a third far off isn't in it. Then A1 passes 1,000 with
    A2 on 900: the race is won, and said so."""
    from ccstats import races as RA
    c = _career(_race_book())
    d = RA.races(c, c.matches.match_id, "Test")
    assert len(d) == 1 and d.iloc[0].landmark == 1000 and d.iloc[0].leader == "A1" and d.iloc[0].close
    assert [(x["player"], x["total"], x["need"], x["games"]) for x in d.iloc[0].runners] == \
        [("A1", 950, 50, 1), ("A2", 900, 100, 2)]
    assert d.iloc[0].text == ("Race to 1,000 Test runs: A1 950 v A2 900. At their usual pace (A1 about 1 more match; "
                              "A2 about 2 more matches), A1 gets there first.")
    c = _career(_race_book(last=60))
    assert RA.won_now(c, c.matches.match_id, "rz", "Test") == ["A1 wins the race to 1,000 Test runs (A2 is on 900)"]
    assert RA.won_now(c, c.matches.match_id, "r3", "Test") == []


def test_no_race_to_a_landmark_many_have_reached():
    """1,000 County Championship runs is no race: a landmark RARE or more players have reached here isn't one."""
    from ccstats import races as RA
    b = _race_book()
    for k, p in enumerate(["C1", "C2", "C3", "C4", "C5"]):
        b.match(f"old{k}", f"2029-06-{k + 1:02d}", "Eng", "Ind", winner="Eng")
        b.inns(f"old{k}", 1, "Ind", "Eng", [(p, 1200, 1500, True)])
    c = _career(b)
    assert RA.races(c, c.matches.match_id, "Test").empty


# --------------------------------------------------------------------------- 24 recalls
def test_a_recall_is_a_return_after_missing_three_of_the_sides_games():
    """R plays the first 2 games, misses 3, comes back for 4: a recall after 3 missed, their first 3 games back
    (60 runs, out 3 times: 20.0) against the rest (80 in 2 games and 40 in the last: 40.0). S plays every game: no
    recall. A gap of 2 games isn't one."""
    from ccstats import selection as SEL
    b = Book()
    r_runs = {0: 40, 1: 40, 5: 10, 6: 20, 7: 30, 8: 40}
    for k in range(9):
        mid = f"g{k}"
        b.match(mid, f"2030-01-{k + 1:02d}", "Eng", "Ind", winner="Eng")
        bats = [("S", 25, 40, True)] + ([("R", r_runs[k], 50, True)] if k in r_runs else [("T", 5, 9, True)])
        b.inns(mid, 1, "Eng", "Ind", bats)
        b.inns(mid, 2, "Ind", "Eng", [("I1", 30, 60, True)])
    c = _career(b)
    d = SEL.recalls(c)
    mine = d[(d.team == "Eng") & (d.player == "R")]
    assert len(mine) == 1 and mine.iloc[0].missed == 3 and mine.iloc[0].match_id == "g5"
    assert (mine.iloc[0].back_runs, mine.iloc[0].back_outs, mine.iloc[0].usual_runs, mine.iloc[0].usual_outs) == (60, 3, 120, 3)
    assert d[d.player == "S"].empty
    # T played g2-g4 only and once before? no: T's games are g2, g3, g4: no gap of 3 between them
    assert d[d.player == "T"].empty



def test_a_recall_is_judged_on_what_the_player_does_for_the_side():
    """Found on the owner's save (18 December): a bowler who also makes a few runs was judged on his runs alone. B bats
    20 a time and takes 2 wickets a game, misses 3 games, comes back making 30 but taking none: both shown, one above
    and one below their usual."""
    from server import myteam as MT
    b = Book()
    for k in range(9):
        mid = f"g{k}"
        b.match(mid, f"2030-01-{k + 1:02d}", "Eng", "Ind", winner="Eng")
        plays = k not in (2, 3, 4)
        b.inns(mid, 1, "Eng", "Ind", [("S", 25, 40, True)] + ([("B", 30 if k >= 5 else 20, 30, True)] if plays else [("T", 5, 9, True)]))
        b.inns(mid, 2, "Ind", "Eng", [("I1", 30, 60, True)])
        b.bowl(mid, 2, "Eng", "Ind", [("B", 60, 30, 0 if k >= 5 else 2)] if plays else [("T", 60, 30, 1)])
    c = _career(b)
    (row,) = [r for r in MT._recalls(c, "Eng", "Tests") if r["player"] == "B"]
    assert "runs at" in row["did"] and "wicket" in row["did"] and row["better"] == "mixed", row


# --------------------------------------------------------------------------- 15 the Inbox tidy-up
def test_the_inbox_puts_this_seasons_news_first_and_folds_the_rest():
    """News from before the career's last 12 months, or about a team that hasn't played in them, is Earlier (and not
    counted as new)."""
    from ccstats import alerts as AL
    b = Book()
    b.match("a", "2030-01-01", "Old", "Eng", winner="Eng")
    b.match("b", "2031-06-01", "Eng", "Ind", winner="Eng")
    c = _career(b)
    msgs = [dict(id="1", team="Eng", date="2031-05-01"), dict(id="2", team="Eng", date="2030-03-01"),
            dict(id="3", team="Old", date="2031-05-01")]
    got, since = AL.this_season(c, msgs)
    assert [m["earlier"] for m in got] == [False, True, True] and since == "02 Jun 2030"


# --------------------------------------------------------------------------- 12 first-innings lead · 6 series momentum · 11 rain · 5 predictions
def test_what_a_first_innings_lead_is_worth():
    """Each multi-day game with both first innings: the side ahead and how it ended for them, by the size of the lead
    (under LEAD_MIN games here, every multi-day game in the career together)."""
    from ccstats import bigpicture as BP
    b = Book()
    for mid, (x, y), winner, res in (("m1", (300, 150), "A", "win"), ("m2", (200, 260), "", "draw"),
                                     ("m3", (250, 20), "B", "win")):
        b.match(mid, f"2030-0{mid[1]}-01", "A", "B", section="Shield", fmt="First-class", level="Domestic", winner=winner,
                result=res)
        b.inns(mid, 1, "A", "B", [("a", x, 400, True)])
        b.inns(mid, 2, "B", "A", [("b", y, 400, True)])
    c = _career(b)
    t = BP.lead_table(c, c.matches.match_id)
    assert t["pooled"] and t["games"] == 3
    assert [(r["band"], r["games"], r["won"], r["drawn"], r["lost"]) for r in t["rows"]] == [
        ("50–99", 1, 0.0, 100.0, 0.0), ("100–199", 1, 100.0, 0.0, 0.0), ("200 or more", 1, 0.0, 0.0, 100.0)]


def test_series_momentum_from_where_finished_series_stood():
    """Five 3-match series won 2–1 by the side that won the first game: 1–0 up went on to win all 5; level at 1–1, the
    side named first won all 5. A series not played to the end isn't counted."""
    from ccstats import bigpicture as BP
    b = Book()
    for k in range(5):
        for no, w in enumerate(("A", "B", "A"), start=1):
            b.match(f"s{k}g{no}", f"203{k}-01-0{no}", "A", "B", section="ODIs", fmt="ODI", series=f"s{k}", no=no,
                    length=3, winner=w)
    b.match("open1", "2040-01-01", "A", "B", section="ODIs", fmt="ODI", series="open", no=1, length=3, winner="B")
    c = _career(b)
    rows = BP.momentum_table(c, c.matches.match_id)
    assert [(r["state"], r["series"], r["won"]) for r in rows] == [("1–0 up in a 3-match series", 5, 100.0),
                                                                    ("1–1 level in a 3-match series", 5, 100.0)]
    assert BP.momentum_line(c, c.matches.match_id, 3, 1, 0, "A") == \
        "Sides 1–0 up in a 3-match series here have gone on to win 100% of 5 series (good news for A)."
    assert BP.momentum_line(c, c.matches.match_id, 3, 0, 1, "B").endswith("(so B have it to do).")
    assert BP.momentum_line(c, c.matches.match_id, 3, 1, 1, "A") == ""


def test_rain_games_and_the_prediction_record():
    """Rain games: how many, decided by the rain rule, who won them, your record; the prediction record: the
    favourite's chance said against what happened, each worked out before the game."""
    from ccstats import bigpicture as BP
    b = Book()
    rows = [("r1", "A", "win", True, "A won by 20 runs (DLS)"), ("r2", "", "no result", True, "No result"),
            ("r3", "B", "win", False, "B won by 5 wickets")]
    for mid, w, res, rain, txt in rows:
        b.match(mid, f"2031-02-0{mid[1]}", "A", "B", section="T20Is", fmt="T20I", winner=w, result=res, rain=rain)
    c = _career(b)
    c.matches["result"] = [r[4] for r in rows]
    c.matches["batted_first"] = "A"
    r = BP.rain_games(c, c.matches.match_id, ["A"])
    assert (r["games"], r["decided"], r["rule"], r["first"], r["second"], r["no_result"]) == (2, 1, 1, 1, 0, 1)
    assert r["yours"] == {"A": dict(W=1, L=0, NR=1)}
    _league(Book(), "x", "International", 1, True, 1)   # (the helper builds; a real league below)
    lb = _league(Book(), "Real", "International", 400, True, 7)
    lc = _career(lb)
    p = BP.prediction_bands(lc, "Real")
    assert p["games"] > 300 and 50 <= p["right"] <= 100
    assert sum(x["games"] for x in p["rows"]) == p["games"]
    assert all(50 <= x["said"] <= 100 for x in p["rows"])


# --------------------------------------------------------------------------- 7 debut classes
def test_debut_classes_count_every_player_once_by_their_first_season():
    """Every player here is in exactly one class (the season of their first match here); the first season in the
    career is the already-playing one; still playing means played in the latest season."""
    from ccstats import debuts as DB
    from ccstats.loader import Career
    from serverkit import FIXTURES
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    for sec in c.matches.section.unique():
        rows = DB.classes(c, sec)
        ids = c.matches[c.matches.section == sec].match_id
        assert sum(r["debuts"] for r in rows) == c.batting[c.batting.match_id.isin(ids)].player.nunique()
        assert [r["first"] for r in rows].count(True) == 1 and rows[-1]["first"]
        latest = c.matches[c.matches.section == sec].season.astype(str).max()
        now = set(c.batting[c.batting.match_id.isin(c.matches[(c.matches.section == sec)
                                                              & (c.matches.season.astype(str) == latest)].match_id)].player)
        assert all(set(r["still"]) <= now for r in rows)


# --------------------------------------------------------------------------- 14 the winning recipe
def test_the_winning_recipe_splits_every_game_by_each_ingredient(monkeypatch):
    """Each ingredient splits the team's games with a result into with and without (every game on one side), the
    win % of each worked out by hand, biggest difference first."""
    from ccstats import recipe as RC
    from ccstats.loader import Career
    from serverkit import FIXTURES
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    monkeypatch.setattr(RC, "RECIPE_MIN", 1)
    ids = c.matches[c.matches.section == "ODIs"].match_id
    team = c.matches[c.matches.section == "ODIs"][["home", "away"]].stack().value_counts().index[0]
    d = RC.ingredients(c, ids, team)
    rows = RC.recipe(c, ids, team)
    assert rows and [abs(r["diff"]) for r in rows] == sorted((abs(r["diff"]) for r in rows), reverse=True)
    for r in rows:
        col = d[r["key"]]
        assert r["with_n"] + r["without_n"] == len(d)
        assert r["with_won"] == pytest.approx(d[col].won.mean() * 100)
        assert r["without_won"] == pytest.approx(d[~col].won.mean() * 100)
    assert RC.line(rows, team, "ODIs").startswith(f"{team}'s winning recipe in ODIs: ")


# --------------------------------------------------------------------------- 8 career wrapped
def test_career_wrapped_covers_every_match_of_the_team():
    """Your career, wrapped: the season slides over every match the team has played (one competition, or every one),
    plus the best season and the best series, each worked out by hand from the same matches."""
    from ccstats import wrapped as WR
    from ccstats.loader import Career
    from serverkit import FIXTURES
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    m = c.matches
    team = m[["home", "away"]].stack().value_counts().index[0]
    mine = m[(m.home == team) | (m.away == team)]
    w = WR.career_wrapped(c, team)
    assert w["matches"] == len(mine) and w["record"]["played"] == len(mine)
    one = mine.section.value_counts().index[0]
    w1 = WR.career_wrapped(c, team, one)
    assert w1["matches"] == int((mine.section == one).sum())
    if w.get("best_series"):
        assert int(w["best_series"]["score"].split("–")[0]) > int(w["best_series"]["score"].split("–")[1])

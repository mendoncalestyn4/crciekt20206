"""What counting a career of twelve real seasons from its scorecards and looking at its pages found (design/deepcheck/finds.md, from 417 on; 30 December), each with a test of its own."""

from __future__ import annotations

import pandas as pd
import pytest

from ccstats import records as RC
from fakecareer import Book
from server import deepbat as DB
from server import playerpage as PP
from server import teamlook as TK


@pytest.fixture(scope="module")
def career():
    from pathlib import Path

    from ccstats.loader import Career
    new = Path(__file__).parent / "fixtures_2026" / "new_playthrough.zip"
    return Career.build("2026", [(new.name, new.read_bytes())])


def _times(c, order, step=1) -> dict:
    """The files' times: the matches of `order` saved one after another, `step` seconds apart."""
    return dict(zip(c.matches.set_index("match_id").source[list(order)], range(1_790_000_000, 1_790_000_000 + step * len(order), step) if step else [1_790_000_000] * len(order)))


def _named_by_day(n: int = 40) -> Book:
    """`n` matches, one every nine days, each named after its day as the game names its files ("1 Apr 2031", "10 Apr 2031"): the order of the names isn't the order of the days."""
    b = Book()
    for i in range(n):
        d = pd.Timestamp("2031-04-01") + pd.Timedelta(days=9 * i)
        b.match(f"{d.day} {d:%b} {d.year}", str(d.date()), "A", "B", winner="A")
        b.inns(f"{d.day} {d:%b} {d.year}", 1, "A", "B", [(f"A{q}", 10 + i, 20, True) for q in range(1, 12)])
    return b


def test_a_folder_that_lost_its_times_is_read_by_date():
    """Find 417: scorecards copied or unpacked by a program get the time of the copying, in the order of their names: the last five, every run of wins and the ratings followed the alphabet."""
    c = _named_by_day().career()
    by_date = list(c.matches.sort_values("date").match_id)
    names = sorted(by_date)
    assert names != by_date
    c.times = _times(c, names)                      # (stamped one after another as they were unpacked)
    assert list(RC.played_order(c).match_id) == by_date


def test_the_games_own_times_still_say_what_was_played_last():
    """The other way round: a scorecard the game dates months ahead (a tour match) was still played when it was saved, and a folder all of one time goes by date."""
    c = _named_by_day().career()
    by_date = list(c.matches.sort_values("date").match_id)
    played = [m for m in by_date if m != by_date[30]]
    played.insert(3, by_date[30])
    c.times = _times(c, played, 3600)
    assert list(RC.played_order(c).match_id) == played
    c.times = _times(c, by_date, 0)
    assert list(RC.played_order(c).match_id) == by_date


def test_few_matches_go_by_the_times_they_have():
    """Under twenty matches nothing can be told from the times' order, so they're believed, as ever."""
    c = _named_by_day(6).career()
    names = sorted(c.matches.match_id)
    c.times = _times(c, names)
    assert list(RC.played_order(c).match_id) == names


def test_the_last_ten_innings_are_in_the_order_they_were_played():
    """Find 418: two matches of one day (a name the game gives to two players) stood the wrong way round in "Last 10 innings", which went by date and innings alone."""
    b = Book()
    for i, runs in enumerate((11, 22, 33)):
        b.match(f"m{i}", f"2031-05-0{i + 1}", "A", "B", winner="A")
        b.inns(f"m{i}", 1, "A", "B", [("Two Sides", runs, 20, True)] + [(f"A{q}", 5, 9, True) for q in range(2, 12)])
    for mid, no, runs in (("z", 1, 44), ("a", 2, 55)):                                 # (played z first, then a, both on 9 May; z has its innings first too, a second)
        b.match(mid, "2031-05-09", "A", "B", winner="A")
        b.inns(mid, no, "A", "B", [("Two Sides", runs, 20, no == 1)] + [(f"A{q}", 5, 9, True) for q in range(2, 12)])
    c = b.career()
    for order, last in ((["m0", "m1", "m2", "z", "a"], ["44", "55*"]), (["m0", "m1", "m2", "a", "z"], ["55*", "44"])):
        c.times = _times(c, order, 60)
        mine = c.batting[c.batting.player == "Two Sides"]
        card = PP._card(c, "Two Sides", c.matches, mine, c.bowling.iloc[0:0])
        assert card["last10_said"] == ["11", "22", "33", *last]


def test_a_thousand_in_a_sentence_has_its_comma():
    """Find 419: "Best at home: 24.1 in 1204 overs", "were given 1012 in 90 matches"."""
    t = pd.DataFrame(dict(where=["home", "away"], average=[24.1, 31.0], overs=[1204.0, 1100.0], innings=[100, 90]))
    said = PP.split_shows(t, "where", "average", 27.0, "overs", low_better=True)
    assert "in 1,204 overs" in said and "in 1,100" in said
    import inspect
    assert "were given {b:,} in" in inspect.getsource(DB)


@pytest.mark.parametrize("pct", [0.0, 1e-13, -1e-13])
def test_exactly_average_is_said_the_same_whatever_the_last_digit(monkeypatch, pct):
    """Find 420: a side exactly at the average was "the most of 12" or "the fewest of 12" by the last digit of a sum."""
    sides = pd.DataFrame(dict(value=[5.0, 6.0, 4.0], usual=[5.0] * 3, pct=[pct, 20.0, -20.0], place=[2, 1, 3], last=[2, 3, 1], of=[3] * 3), index=["A", "B", "C"])
    monkeypatch.setattr(TK.TL, "against", lambda *a, **k: sides)
    ways = TK._ways([None], "A")
    assert ways and all(w["z"] == 0.0 and w["called"] == "Like most sides" and w["place"] == "2nd fewest of 3" for w in ways), [w["place"] for w in ways]


def test_a_race_between_two_as_near_as_each_other_has_no_leader():
    """Find 427: "N Roy about 1 more match; O Ghosh about 1 more match, N Roy gets there first", with 47 wickets each."""
    from ccstats import races as RA
    b = Book()
    for k in range(10):
        b.match(f"r{k}", f"2030-01-{1 + k:02d}", "Eng", "Ind", winner="Eng")
        b.inns(f"r{k}", 1, "Eng", "Ind", [("A1", 95, 150, True), ("A2", 95, 150, True)])
        b.inns(f"r{k}", 2, "Ind", "Eng", [("B1", 30, 60, True)])
    c = b.career()
    r = RA.races(c, c.matches.match_id, "Test").iloc[0]
    assert r.leader == "" and r.close and r.text.endswith("there's nothing between them.") and [x["games"] for x in r.runners] == [1, 1], r.text


@pytest.mark.parametrize("held", [True, False])
def test_a_ranking_one_match_old(held):
    """Find 426: "was number one for 1 of the 1 match"."""
    from server import ranklook as RK
    day = pd.Timestamp("2031-04-01")
    said = RK.thrones([dict(players=["P One"], matches=1, start=day, to=day)], {"P One": "A"}, {"P One": 1} if held else {}, "batting", "Tests")["tell"]
    assert said.startswith("P One was number one after the only match with a ranking.") and " 1 " not in said and ("Nobody" in said) is not held, said


def test_a_gap_that_went_the_other_way_is_never_called_real():
    """Find 429: Player stories, Win when they fire: "✔ Real" beside a side that won 18 points less often when the player made 50, as what is to be expected is that it wins more."""
    from ccstats import realluck as RL
    t = dict(own={}, pooled=0.25, mean={"yes": 0.2}, se={"yes": 0.01}, tau2=0.0001)
    there = lambda won: RL.judge(t, "P", "yes", 20, 20.0, 20 * won, 60, 60.0, 0.0)      # noqa: E731
    up, down = there(0.15), there(-0.12)
    assert up["gap"] > 0 and up["state"] == RL.REAL
    assert down["gap"] < 0 < down["expect"] and down["state"] == RL.LUCK


def test_the_word_for_a_chance_goes_by_the_figure_beside_it():
    """Find 430: "very unlikely, 3%" under "nobody has as much as a 3% chance" (2.7%)."""
    from server import leaderlook as LL
    for c in (0.3, 1.2, 2.4, 2.6, 2.99, 3.4, 19.4, 19.6, 49.4, 49.7, 80.0):
        shown = 0 if LL._pc(c).startswith("under") else int(LL._pc(c).rstrip("%"))
        assert LL._word(c)[0] == ("on course" if shown >= 50 else "within reach" if shown >= 20 else "a long shot" if shown >= 3 else "very unlikely"), c


def test_nobody_who_still_needs_something_is_100_percent_there(monkeypatch):
    """Find 431: Hall of fame, Next in: "100%, still needs 4 runs" (1,496 of 1,500)."""
    import inspect
    from server import leaderspage as LP
    assert 'min(round(float(r.share) * 100), 99)' in inspect.getsource(LP)


def test_a_first_innings_lead_is_worth_the_same_on_both_pages():
    """Find 432: Innings by innings left the ties out and First-innings lead counted them: a lead of 1–49 won 47% of 64 on the one and 46% of 65 on the other."""
    from ccstats import bigpicture as BP
    from ccstats import winprob as WP
    b = Book()
    for i in range(24):
        how = "tie" if i % 8 == 0 else "win"
        b.match(f"t{i}", f"2030-0{1 + i // 12}-{1 + 2 * (i % 12):02d}", "A", "B", winner="" if how == "tie" else "AB"[i % 3 == 0], result=how)
        for no, (t, runs) in enumerate((("A", 300 + i), ("B", 280 - 9 * i), ("A", 200), ("B", 150)), start=1):
            b.inns(f"t{i}", no, t, "B" if t == "A" else "A", [(f"{t}{q}", runs // 10 if q > 1 else runs - 9 * (runs // 10), 30, True) for q in range(1, 11)])
    c = b.career()
    ids = c.matches.match_id
    one, two = WP.first_innings_lead(c, ids), BP.lead_table(c, ids)
    mine = {r.band: r for r in one.itertuples() if r.matches}
    same = [r for r in two["rows"] if r["band"] in mine]
    assert two["ties"] and len(same) >= 2 and int(one.matches.sum()) == two["games"]
    for r in same:
        m = mine[r["band"]]
        assert (m.matches, m.won, m.drawn, m.lost, m.tied) == pytest.approx((r["games"], r["won"], r["drawn"], r["lost"], r["tied"]))


def test_a_batter_never_out_wins_their_duel():
    """Find 434: 115 runs without being out ("–" for the average) lost the duel to an average of 25.2."""
    from server.versuslook import _pairs
    man = lambda name, runs, avg: dict(player=name, value=runs, avg="–" if avg is None else f"{avg:.1f}", rate="1", _avg=float("nan") if avg is None else avg,  # noqa: E731
                                       _least=float(runs) if avg is None else float("nan"), _rate=1.0)
    won = lambda p, q: tuple(x["avg_won"] for x in _pairs([p], [q], 7)[0][0])  # noqa: E731
    assert won(man("A", 115, None), man("B", 126, 25.2)) == (True, False) and won(man("B", 126, 25.2), man("A", 115, None)) == (False, True)
    assert won(man("A", 12, None), man("B", 126, 25.2)) == (False, False)          # (12 not out: nobody can say yet)
    assert won(man("A", 115, None), man("B", 90, None)) == (False, False) and won(man("A", 90, 30.0), man("B", 80, 20.0)) == (True, False)


def test_every_close_game_is_listed():
    """Find 435: "Close games 8–1" with the newest eight of the nine under it."""
    from server import teampage
    import inspect
    b = Book()
    for i in range(14):
        b.match(f"t{i}", f"2030-01-{1 + 2 * i:02d}", "A", "B", section="T20Is", winner="A", result="win")
        for no, (t, runs) in enumerate((("A", 150), ("B", 145)), start=1):
            b.inns(f"t{i}", no, t, "B" if t == "A" else "A", [(f"{t}{q}", runs // 10, 12, True) for q in range(1, 11)])
    from ccstats import teamplay as TP
    c = b.career()
    assert TP.close_games(c, c.matches.match_id, "A")["close"]["played"] == len(TP.close_games(c, c.matches.match_id, "A")["rows"])
    assert ".head(" not in inspect.getsource(teampage).split("def close():")[1].split("P(\"close\"")[0]


def test_the_wtc_race_lights_your_own_side(tmp_path):
    """Find 439: the row's place was given where a yes or no for each row belongs, so the first side was lit whichever was yours. No table does that."""
    import re
    from pathlib import Path
    for f in Path("server").glob("*.py"):
        assert not re.search(r"\bhi=\[(\w+) for \1, \w+ in enumerate", f.read_text(encoding="utf-8")), f.name


def test_a_slide_from_nothing_is_said_so():
    """Find 440: "after sliding from 0/0 to 28/4"."""
    from ccstats import winprob as WP
    b = Book()
    b.match("m", "2030-01-01", "A", "B", section="T20Is", winner="B", result="win")
    b.inns("m", 1, "A", "B", [(f"A{q}", 5 if q < 5 else 40, 20, True) for q in range(1, 9)])
    b.inns("m", 2, "B", "A", [(f"B{q}", 60, 30, False) for q in range(1, 5)])
    c = b.career()
    c.fow = pd.DataFrame([dict(match_id="m", innings_no=1, team="A", wicket=k, score=v) for k, v in enumerate((5, 10, 15, 20, 60, 100, 140, 180), start=1)])
    said = WP.match_report(c, "m")
    assert "after sliding to " in said and "from 0/0" not in said, said


def test_a_tail_enders_shelves_are_apart_as_they_read(career):
    """30 December: a number eleven who averages 0.54 had the shelves "0.5 to 0.8" and "0.5 to 0.5". Under an average of two the edges and the averages are said to a hundredth."""
    import re

    from server import playerlook as LOOK
    seen = 0
    ids = career.matches.match_id
    for (p, s), g in career.batting[career.batting.did_bat.astype(bool)].assign(s=lambda b: b.match_id.map(career.matches.set_index("match_id").section)).groupby(["player", "s"]):
        outs = int(g.out.sum())
        if not outs or not 0 < g.runs.sum() / outs < 2:
            continue
        a = LOOK.against(career, [s], p, ids)
        lo, hi = (float(x) for x in re.findall(r"[\d.]+", a["shelves"][1]["says"]))
        assert a["dec"] == 2 and lo < hi, a["shelves"]
        seen += 1
        if seen == 12:
            break
    assert seen >= 3


def test_the_verdict_goes_by_the_overall_as_its_shown(monkeypatch):
    """30 December: the best all-rounder there, an overall of 9.97, was "10.0" and judged as under 10: "a good, reliable" one in place of "one of the best"."""
    from ccstats import attributes as AT
    import inspect
    body = inspect.getsource(AT)
    at = body.index("if ov < FOR_BEST")
    assert "ov = round(ov, 1)" in body[at - 200:at]


def test_an_arrow_in_a_sentence_stays_with_the_words_before_it():
    """30 December: "Planner / → Knocking on the door" at the end of a line. Wherever a page sends you somewhere else, the arrow is tied to the word before it."""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    loose = [f"{f.name}: {x[:80]}" for d in ("server", "ccstats") for f in sorted((root / d).glob("*.py"))
             for x in re.findall(r'(?<!")"(?!")[^"\n]*\w → [A-Z][^"\n]*"', re.sub(r'""".*?"""|#[^\n"]*$', "", f.read_text(encoding="utf-8"), flags=re.S | re.M))]
    loose += [f"{f.name}: {x[:80]}" for f in sorted((root / "web" / "src").rglob("*.tsx")) for x in re.findall(r"\w → [A-Z][^\n]*", re.sub(r"/\*.*?\*/|//[^\n]*", "", f.read_text(encoding="utf-8"), flags=re.S))]
    assert not loose, loose


def test_a_part_with_nothing_to_say_leaves_no_label():
    """The bowler's page had "What it's for:" with nothing after it, for as long as there were too few spells to judge (find 455)."""
    import re
    with open("web/src/kit/base.tsx", encoding="utf-8") as f:
        box = f.read().split("export function Explain", 1)[1].split("\n}\n", 1)[0]
    for label in ("What it is:", "What it's for:"):
        assert re.search(r"\{\w+ \? <div><b>" + label, box), label


def test_few_spells_still_say_what_the_box_is_for(career):
    seen = 0
    for sec in ("Tests", "ODIs"):
        ids = set(career.matches[career.matches.section == sec].match_id)
        spells = career.bowling[career.bowling.match_id.isin(ids)]
        for who in spells.player.value_counts().tail(6).index.tolist() + spells.player.value_counts().head(3).index.tolist():
            box = PP._bowl_rules(career, who, sec, "All seasons", ids, spells[spells.player == who], "multi" if sec == "Tests" else "one")["with_without"]
            assert not box["shows"] or box["for_"], (sec, who)
            seen += bool(box["shows"].startswith("Too few"))
    assert seen


def test_the_strength_board_has_the_ladders_ratings(monkeypatch):
    """1452.51 stood as 1452 on the board (through "1452.5") and as 1453 on the ladder beside it (find 457)."""
    from ccstats import rankings as R
    from server import ranklook as RL
    b = Book()
    for i in range(12):
        home, away = ("Kent", "Essex", "Surrey")[i % 3], ("Essex", "Surrey", "Kent")[i % 3]
        b.match(str(i), f"2026-0{1 + i // 4}-{1 + i % 4 * 7:02d}", home, away, winner=home)
    c = b.career()
    elo, hist = R.team_elo(c, "Tests")
    elo = elo.assign(elo=[1452.51, 1500.49, 1547.0][:len(elo)])
    monkeypatch.setattr(RL.R, "team_elo", lambda *a: (elo, hist))
    rows = {r["team"]: r["elo"] for r in RL.strength_board(c, "Tests", [])["rows"]}
    assert {t: round(v) for t, v in rows.items()} == {t: round(v) for t, v in zip(elo.team, elo.elo)}


def test_the_luck_in_words_is_the_cards_figure(monkeypatch):
    """"Sri Lanka have won 2 more games than their runs deserved" stood under "+1.5" (find 458)."""
    from server import insightlook as IK
    for luck, words in ((1.5, "have won 1.5 more games than"), (1.04, "have won 1 more game than"), (2.0, "have won 2 more games than")):
        monkeypatch.setattr(IK.TG, "apart", lambda *a: [("Tests", ["1"])])
        monkeypatch.setattr(IK.TG, "what_wins", lambda *a: pd.DataFrame(columns=["measure", "won_pct", "games"]))
        monkeypatch.setattr(IK.TG, "expected_wins", lambda *a: pd.DataFrame([dict(team="Kent", won=9, expected=9 - luck, luck=luck)]))
        monkeypatch.setattr(IK.TG, "runs_above_expected", lambda *a: pd.DataFrame())
        assert words in IK.three_answers(None, ["1"], "Tests")["tell"], luck


def test_no_page_has_the_browsers_own_date_box():
    """It writes the day the computer's way ("12/24/2029"), and opens on today's real date, years from the game's (find 459)."""
    import glob
    for f in glob.glob("web/src/**/*.tsx", recursive=True):
        with open(f, encoding="utf-8") as fh:
            assert 'type="date"' not in fh.read(), f


def test_the_best_place_is_the_one_with_the_better_figure():
    """"Over a longer run, no. 5 (−62%) … no. 2: −61%": of two that are level to a tenth, the shown figure chose the other (find 460)."""
    from ccstats import attributes as AT
    row = lambda p, inns, runs, edge: dict(position=p, innings=inns, runs=runs, average=10.0, all_average=30.0, edge=edge)   # noqa: E731
    out = AT.best_of(pd.DataFrame([row(1, 2, 36, -57.4), row(2, 6, 87, -61.49), row(5, 6, 105, -61.51)]))
    assert (out["position"], out["proven"]["position"]) == (1, 2)
    level = AT.best_of(pd.DataFrame([row(3, 7, 100, 12.4), row(4, 9, 90, 11.8)]))
    assert level["position"] == 4, "level as they're shown: the place with more innings"


def test_nothing_is_nobodys_record():
    """"Most wickets in a season" began with a bowler's 0, from the only game they had (find 461)."""
    b = Book()
    for i, w in enumerate((0, 3, 0)):
        b.match(str(i), f"2026-0{i + 1}-01", "Kent", "Essex", winner="Kent")
        b.inns(str(i), 1, "Kent", "Essex", [(f"Batter {i}", 10 * w, 60, True)])
        b.bowl(str(i), 1, "Essex", "Kent", [(f"Bowler {i}", 60, 30, w)])
    c = b.career()
    for lists in (RC.steps(c, c.matches.match_id), RC.records(c, c.matches.match_id)):
        assert list(lists["Most wickets in a season"].holder) == ["Bowler 1"]
        assert "Batter 0" not in set(lists["Highest individual scores"].holder) | set(lists["Most runs in a season"].holder)


def test_the_gap_to_the_leader_is_in_the_leaders_words():
    """"113 behind" stood under "+117%" with a leader on "3.3×" (find 462): "1.1× behind" there, "42% behind" between two per cents, nothing when level."""
    import re
    with open("web/src/kit/leadercharts.tsx", encoding="utf-8") as f:
        assert '{r.behind ? `${r.behind} behind` : "level with the leader"}' in f.read()
    with open("server/leaderspage.py", encoding="utf-8") as f:
        gap = re.search(r"gap = (lambda b: .+?)\s+# noqa", f.read()).group(1)
    from server.leaderspage import _value, as_read, many_times
    from types import SimpleNamespace as N
    said = lambda v0, back, fair, dec=0: eval(gap, dict(_value=_value, as_read=as_read, many_times=many_times, v0=v0, fair=fair, stat=N(decimals=dec)))(back)   # noqa: E731,S307
    assert (said(225.0, 113.0, True), said(117.0, 42.0, True), said(225.0, 0, True), said(1200, 300, False), said(48.2, 1.5, False, 1)) == ("1.1×", "42%", "", "300", "1.5")


def test_several_competitions_are_those_with_a_match_by_that_day():
    from server import winnerslook as WN
    one = pd.DataFrame([dict(team="Kent", matches=2, runs=400, wickets=12, runs_rank=1, wickets_rank=1, runs_per_match=200.0, wickets_per_match=6.0),
                        dict(team="Essex", matches=2, runs=300, wickets=10, runs_rank=2, wickets_rank=2, runs_per_match=150.0, wickets_per_match=5.0)])
    d = WN.two_tables([one, one.head(0)], one, "both", "1 May 2026", [])
    assert not d["several"] and d["runs"][0]["per"] == "200.0"


def test_runs_added_are_a_share_of_a_usual_innings():
    """+240% of a usual innings was "3.4× of a usual innings", as if it were so many times one (find 464); and nought of a thing is none of it (465)."""
    from ccstats import leaderlook as LL
    from server import leaderlook as LK
    flat, plain_ = next(t for t in LL.BAT.values() if t.top in LL.FLAT), next(t for t in LL.BAT.values() if t.top not in LL.FLAT)
    assert LK._figure(flat, 240.3, True) == "+240%" and LK._figure(plain_, 240.3, True) == "3.4×"


def test_a_comeback_starts_at_the_last_of_the_lowest_points():
    """Two points level at 1%: "1% at 7/2" under the chart and "a comeback from 1% at 76/3" beside it, and on Windows another again (find 466)."""
    import numpy as np
    from ccstats import winprob as W
    assert W.last_low([47.5, 1.0, 1.0 + 1e-14, 21.0]) == 2 and W.last_low([47.5, 1.0 - 1e-14, 1.0, 21.0]) == 2
    assert W.last_low([np.nan, 30.0, 20.0, np.nan]) == 2


def test_a_finalist_was_never_out_before_the_final():
    """A scorecard missing from the table: Somerset "out" on 6 July, and in the final on the 9th (find 467)."""
    from ccstats import odds
    b = Book()
    sides = ["Kent", "Essex", "Surrey", "Somerset"]
    games = [(h, a) for i, h in enumerate(sides) for a in sides[i + 1:]]
    for i, (h, a) in enumerate(games):
        b.match(f"g{i}", f"2026-07-{i + 1:02d}", h, a, section="One-Day Cup", fmt="List A", level="Domestic", winner=h, stage="")
    b.match("f", "2026-07-20", "Kent", "Somerset", section="One-Day Cup", fmt="List A", level="Domestic", winner="Kent", stage="Final")
    c = b.career()
    h = odds.odds_history(c, "One-Day Cup", "2026", 3, 2, sims=200)
    if h.empty:
        pytest.skip("this kind of season has no race")
    mine = h[(h.team == "Somerset") & (h.date < "2026-07-20")]
    assert len(mine) and not mine.out.any() and (mine.title > 0).all()


def test_a_washed_out_match_neither_ends_a_run_nor_adds_to_one():
    """The season's story said "no two wins in a row yet" for W, no result, W, and the Inbox, the fixtures, the goals and the rivalries counted two: one rule on every page (find 469)."""
    from ccstats import analysis as A
    from ccstats import goals as G
    from ccstats import leaders as L
    from ccstats import planning as PLN
    from ccstats import wrapped as W
    from ccstats.stats import longest_run, result_runs
    from server import styleguide as SG
    o = ["L", "W", "NR", "W", "NR", "T", "NR"]
    runs = result_runs(o)
    assert [(r["o"], r["start"], r["end"], r["n"]) for r in runs] == [("L", 0, 0, 1), ("W", 1, 3, 2), ("T", 5, 5, 1)] and longest_run(runs, "W")["n"] == 2 and longest_run(runs, "D") is None
    assert result_runs(["NR", "NR"]) == [] and A.streaks(["NR"])["current"] == (None, 0)
    b = Book()
    for i, w in enumerate(("Essex", "Kent", None, "Kent", "Essex", "Kent", "Kent", None)):
        b.match(f"m{i}", f"2026-05-{i + 1:02d}", "Kent", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", winner=w or "", result="win" if w else "no result")
    c = b.career()
    ids = c.matches.match_id
    t = L.longest_runs(c, ids).set_index("team")
    assert (t.win_run["Kent"], t.now_run["Kent"], t.now_outcome["Kent"], t.lose_run["Essex"], str(t.win_from["Kent"])[:10], str(t.win_to["Kent"])[:10]) == (2, 2, "W", 2, "2026-05-02", "2026-05-04")
    rs = SG.in_played_order(c, SG.results(c, "Kent", ids))
    said = [r["outcome"] for r in rs]
    assert A.streaks(said)["longest_win"] == G._runs(said)[0] == 2 and A.streaks(said)["current"] == ("W", 2) and G._runs(said)[1] == PLN._run(said, lambda x: x == "W") == 2
    assert SG.run_said(rs, longest_run(result_runs(said), "W")) == "2 in a row, 2 May 2026 to 4 May 2026"
    assert W.career_wrapped(c, "Kent")["streak"]["wins"] == 2


def test_nobody_is_a_breakout_who_got_worse(monkeypatch):
    """"Breakout batter: −5.3 runs added an innings (was −3.2)", and a bowler could be one with the bat (find 468)."""
    from ccstats import insights as I
    from ccstats import seasonal as SN
    from ccstats import whatfor as WF
    b = Book()
    for i, (h, a) in enumerate((("Kent", "Essex"), ("Essex", "Kent"))):
        b.match(f"m{i}", f"202{6 + i}-05-01", h, a, section="One-Day Cup", fmt="List A", level="Domestic", winner=h)
        for no, (t, o) in enumerate(((h, a), (a, h)), start=1):
            b.inns(f"m{i}", no, t, o, [(f"{t}{q}", 10 + q, 20, True) for q in range(1, 12)])
            b.bowl(f"m{i}", no, o, t, [(f"{o}{q}", 60, 40, 2) for q in range(7, 12)])
    c = b.career()
    row = lambda p, jump: dict(player=p, now_innings=6, now=-5.3, before_innings=6, before=-5.3 - jump, jump=jump, fade=9.0, teams="Kent")   # noqa: E731
    monkeypatch.setattr(WF, "only", lambda career, secs, side, d: d[~d.player.isin(["A bowler"] if side == "bat" else ["A batter"])].reset_index(drop=True))
    said = lambda *rows: (monkeypatch.setattr(I, "breakouts", lambda *a, **k: (pd.DataFrame(rows), pd.DataFrame(rows))), SN.season_review(c, "One-Day Cup", "2027"))[1]   # noqa: E731
    worse = said(row("A batter", -2.1), row("A bowler", -3.0))
    assert not len(worse["breakout_bat"]) and not len(worse["breakout_bowl"])
    better = said(row("A bowler", 4.0), row("A batter", 2.0))
    assert list(better["breakout_bat"].player) == ["A batter"] and list(better["breakout_bowl"].player) == ["A bowler"]


def _old_and_new() -> Book:
    """Kent v Essex, fifteen matches in 2026 with an old hand on each side, fifteen in 2031 without them; one of Kent's of 2031 plays for Surrey since."""
    b = Book()
    for y, old in ((2026, True), (2031, False)):
        for i in range(15):
            mid, first, second = f"m{y}{i:02d}", ("Kent" if i % 2 else "Essex"), ("Essex" if i % 2 else "Kent")
            b.match(mid, f"{y}-05-{i + 1:02d}", first, second, section="One-Day Cup", fmt="List A", level="Domestic", winner="Kent" if i % 4 else "Essex")
            for no, (t, o) in enumerate(((first, second), (second, first)), start=1):
                names = lambda s: [f"{s[0]} Old", *(f"{s[0]} P{q}" for q in range(2, 12))] if old else [f"{s[0]} New", *(f"{s[0]} P{q}" for q in range(2, 12))]      # noqa: E731
                bats = [(p, (80 if (q == 0 and i % 3) else 12 + q + i), 40, q != 10) for q, p in enumerate(names(t))]
                b.inns(mid, no, t, o, bats)
                b.bowl(mid, no, o, t, [(p, 60, 30 + 9 * q, 2) for q, p in enumerate([names(o)[0], *names(o)[6:]][:6])])
    b.match("x", "2031-06-20", "Surrey", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", winner="Essex")
    b.inns("x", 1, "Surrey", "Essex", [("K P2", 50, 60, True), *((f"S P{q}", 10, 20, True) for q in range(2, 11))])
    b.inns("x", 2, "Essex", "Surrey", [("E New", 90, 60, True), *((f"E P{q}", 20, 20, q < 9) for q in range(2, 11))])
    return b


def test_a_plan_for_the_next_match_names_only_players_who_are_still_there(monkeypatch):
    """Twelve seasons in, "Key wicket" and "Go after" named players eight to thirteen years gone, the danger man had stopped nine years before, and the best pairs of today were
    history (find 470)."""
    from ccstats import matchplan as MP
    from ccstats import oppolook as OL
    from ccstats import preview as PV
    from ccstats import scouting as SC
    from ccstats import stillplaying as SP
    from server import plannerpage as PG
    c = _old_and_new().career()
    ids = set(c.matches.match_id)
    now = SP.theirs(c, ids, "Kent")
    assert "K New" in now and "K P3" in now and not {"K Old", "K P2"} & now, "somebody years gone, or with another side since, is no part of the side now"
    then = set(c.matches.match_id[c.matches.season == "2026"])
    assert {"K Old", "K P2"} <= SP.theirs(c, then, "Kent"), "a page on an old season keeps the side of that season"
    for f in (PV.key_wicket, PV.attack_to_target, PV.batting_strip):
        assert len(d := f(c, ids, "Essex")) and "E Old" not in set(d.player), f.__name__
        assert "K P2" not in set(f(c, ids, "Kent").player), f.__name__
    mu = PV.matchups(c, ids, "Kent", "Essex", now=True)
    assert not {"K Old", "E Old", "K P2"} & {p for d in mu.values() for x in (d.bowler, d.player) for p in x}
    op = MP.openers(c, ids, "Essex")
    assert "Old" not in str(op["pair"]) and "E Old" not in [x["player"] for x in op["new_ball"]]
    assert not {"E Old"} & {p for r in OL.parts_of(c, [("One-Day Cup", tuple(ids))], "Essex")["rows"] for p, _ in r["who"]}
    assert "K Old" not in SC.own_numbers(c, "Kent", "One-Day Cup").index and "K P2" not in SC.own_numbers(c, "Kent", "One-Day Cup").index
    t = PG._bowling(c, ids, "Kent", "One-Day Cup", False)["plan"]
    grey = [r[0] for r, d in zip(t["rows"], t["dim"]) if d]
    assert "K Old" in grey and t["dim"] == sorted(t["dim"]) and "Greyed out" in t["note"]
    pairs = pd.DataFrame([dict(pair=p, team="Kent", stands=5, runs=300 - i, best=80, broken=5, big_stands=1, average=60.0) for i, p in
                          enumerate(["K Old & K P3", "K New & K P2", "K New & K P3", *(f"K P{q} & K P{q + 1}" for q in range(3, 11))])])
    monkeypatch.setattr(PG.PL, "batting_pairs", lambda *a, **k: pairs)
    for k in ("batting", "bowling"):
        t = PG._pairs(c, ids, "Kent", "One-Day Cup", False)[k]
        assert t["dim"] == sorted(t["dim"]) and all(d == bool({"K Old", "K P2"} & set(r[0].split(" & "))) for r, d in zip(t["rows"], t["dim"])), k


def test_two_good_days_make_nobody_the_key_wicket():
    """"Key wicket: West Indies win 100% when they make 50+": in two matches of ten, above somebody with 66 of 99 (find 471)."""
    from ccstats import preview as PV
    b = Book()
    for i in range(40):
        won = i % 2 == 0
        b.match(f"m{i:02d}", f"2026-{4 + i // 28:02d}-{i % 28 + 1:02d}", "Kent", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", winner="Kent" if won else "Essex")
        bats = [("Steady", 60 if (won or i % 8 == 1) else 5, 50, True), ("Usual", 10, 20, True)]
        if i < 9:
            bats.append(("Brief", 70 if i in (0, 2) else 3, 30, True))
        b.inns(f"m{i:02d}", 1, "Kent", "Essex", bats)
        b.inns(f"m{i:02d}", 2, "Essex", "Kent", [("Other", 20, 30, True)])
    c = b.career()
    kw = PV.key_wicket(c, set(c.matches.match_id), "Kent")
    assert list(kw.player) == ["Steady"] and kw.good.tolist() == [25], "two good days are too early to say anything of (31 December)"
    assert "Key wicket: Steady" in " ".join(PV.game_plan(c, set(c.matches.match_id), "Essex", "Kent"))


def test_a_stand_that_is_level_is_no_soft_spot():
    """"Their softest stand is the 2nd wicket, 0% on every team's here" (find 471)."""
    from server import previewpage as PP_
    c = _old_and_new().career()
    ids = tuple(c.matches.match_id)
    from ccstats import extras as E
    from ccstats import preview as PV
    pv = E.opponent_preview(c, ids, "Essex")
    real = PV.weak_spot
    for vs, say in ((-0.3, "No soft spot: the least strong stand is the 2nd wicket, level with every team's here."), (-12.0, "Their softest stand is the 2nd wicket, −12% on every team's here."),
                    (6.0, "No soft spot: every stand is better than other sides'")):
        PV.weak_spot = lambda *a, vs=vs: pd.DataFrame([dict(wicket=1, average=40.0, stands=8, all=30.0, vs=33.0), dict(wicket=2, average=30.0, stands=8, all=30.0, vs=vs)])
        try:
            t = PP_._team_talk(c, ids, "Essex", pv)
        finally:
            PV.weak_spot = real
        assert t["tell"].startswith(say), t["tell"]
        assert "E Old" not in [x["player"] for x in t["batters"] + t["bowlers"]]


def test_an_opening_stand_has_one_average_on_every_page(career):
    """The match plan took the runs a stand and About them the runs over the stands that were broken: the same opening stand averaged 38 on one tab and 41 on the next (find 473)."""
    from ccstats import matchplan as MP
    from ccstats import partnerships as P
    from ccstats import preview as PV
    seen = 0
    for sec, m in career.matches.groupby("section"):
        ids = set(m.match_id)
        s = P.stands(career, ids)
        if s.empty:
            continue
        for team in sorted(set(m.home) | set(m.away)):
            op, ws = MP.openers(career, ids, team), PV.weak_spot(career, ids, team).set_index("wicket")
            if 1 in ws.index:
                seen += 1
                assert (op["stand"], op["stand_all"]) == pytest.approx((ws.average[1], ws["all"][1])), (sec, team)
            for x in MP.best_pairs(career, ids, team)["opening"]:
                a, b = x["pair"].split(" & ")
                mine = s[(s.wicket == 1) & (s.team == team) & s.batter1.isin([a, b]) & s.batter2.isin([a, b])]
                want = P.by_wicket(mine).average.iloc[0]
                assert x["average"] == pytest.approx(want) if want == want else x["average"] is None, (sec, team, x)
    assert seen
    never = pd.DataFrame([dict(runs=40, unbroken=True), dict(runs=20, unbroken=True)])
    assert MP._stand_avg(never) is None and MP._stand_avg(never.assign(unbroken=[True, False])) == 60 and MP._stand_avg(never.iloc[:0]) is None


def test_a_draw_is_nobodys_bad_luck():
    """Expected wins were out of the drawn matches too: with 20 of 62 drawn, all six sides of a Sheffield Shield "won fewer than they deserve" (find 474). One side's luck is another's: it evens out."""
    from ccstats import players as PL
    b, sides, n = Book(), ["Kent", "Essex", "Surrey", "Sussex"], 0
    for a in range(4):
        for z in range(a + 1, 4):
            for k in range(4):
                n += 1
                drawn = k % 2 == 1
                b.match(f"m{n:02d}", f"2026-{4 + n // 28:02d}-{n % 28 + 1:02d}", sides[a], sides[z], section="County Championship", fmt="First-class", level="Domestic",
                        winner="" if drawn else sides[a] if k == 0 else sides[z], result="Match drawn" if drawn else "won")
                for no, t, o in ((1, sides[a], sides[z]), (2, sides[z], sides[a]), (3, sides[a], sides[z]), (4, sides[z], sides[a])):
                    b.inns(f"m{n:02d}", no, t, o, [(f"{t} P{q}", 25 + (k == 0 and t == sides[a]) * 5 + (k == 2 and t == sides[z]) * 5, 60, True) for q in range(1, 11)])
    c = b.career()
    e = PL.expected_wins(c, set(c.matches.match_id)).set_index("team")
    assert list(e.decided) == [6] * 4 and e.won.sum() == 12, "12 of the 24 matches had a winner"
    assert abs(e.luck.sum()) < 0.5 and e.luck.max() >= 0, e.luck.to_dict()


def test_a_step_up_is_doing_more_each_time(monkeypatch):
    """"M Harvey took the biggest step up with the bat, 65 runs to 143": from 4 innings and then from 12, 16 a time and then 12 (find 475)."""
    from server import upclose as US
    row = lambda p, now, n, before, m: dict(player=p, now=now, before=before, innings=n, innings_before=m)          # noqa: E731
    got = dict(bat=[row("More Goes", 143, 12, 65, 4), row("Better", 120, 6, 80, 6), row("New", 300, 9, 0, 0)], bowl=[row("Slower", 12, 9, 10, 5)])
    monkeypatch.setattr(US.UC, "two_seasons", lambda *a: got)
    monkeypatch.setattr(US, "_played", lambda c, t, s, team: list(range(10)))
    tell = lambda: US._pairs(None, ["One-Day Cup"], "Kent", "2027", ["2027", "2026"], "")["tell"]          # noqa: E731
    assert tell() == "Better took the biggest step up with the bat, 80 runs to 120."
    got["bat"] = got["bat"][:1]
    assert tell() == "Those with more than the season before have had more innings for it: nobody is doing more each time."
    got["bat"], got["bowl"] = [row("Down", 40, 6, 80, 6)], []
    assert tell() == "Nobody has done more than the season before."


def test_every_list_of_competitions_has_the_agreed_order():
    """Tests, ODIs, T20Is, then franchise leagues, then domestic, on My team's banner too (it went by the games of the season, find 480)."""
    from server import myteam as MY
    from server import styleguide as SG
    b, n = Book(), 0
    for sec, fmt, many in (("Tests", "Test", 1), ("ODIs", "ODI", 3), ("T20Is", "T20I", 5)):
        for _ in range(many):
            n += 1
            b.match(f"m{n}", f"2026-05-{n:02d}", "India", "England", section=sec, fmt=fmt, winner="India")
            for no, t, o in ((1, "India", "England"), (2, "England", "India")):
                b.inns(f"m{n}", no, t, o, [(f"{t} P{q}", 25, 30, True) for q in range(1, 11)])
    c = b.career()
    assert [t["section"] for t in MY.banner(c, "India", SG.calendar(c, "India"))["tiles"]] == ["Tests", "ODIs", "T20Is"]


def test_runs_before_the_rain_are_nobodys_luck():
    """270 made before the rain, with no reply, were runs for and none against: the side was "due" more wins than it could have won (31 December, a career full of matches given up at half way)."""
    from ccstats import players as PL
    b = Book()

    def one(mid, day, home, away, a, z, rain=False):
        b.match(mid, day, home, away, section="ODIs", fmt="ODI", winner="" if rain else home if a > z else away, result="no result" if rain else "win", rain=rain)
        b.inns(mid, 1, home, away, [(f"{home} {q}", a // 5, 30, True) for q in range(5)])
        if not rain:
            b.inns(mid, 2, away, home, [(f"{away} {q}", z // 5, 30, True) for q in range(5)])
    for i in range(6):
        one(f"m{i}", f"2027-05-{i + 1:02d}", "India", "England", 250 if i % 2 else 200, 225)
    dry = PL.expected_wins(b.career(), {f"m{i}" for i in range(6)}).set_index("team")
    for i in range(3):
        one(f"r{i}", f"2027-06-{i + 1:02d}", "India", "England", 300, 0, rain=True)
    wet = PL.expected_wins(b.career(), {r["match_id"] for r in b.m}).set_index("team")
    assert dry.expected.to_dict() == wet.expected.to_dict() and dry.won.to_dict() == wet.won.to_dict()
    assert wet.expected.sum() == pytest.approx(6)


def test_two_finals_in_a_season_name_no_champion():
    """The files of two playthroughs: Honours names nobody, while the title race said "Sydney won it" by the later final and the road to the cup hung one final under the other (31 December)."""
    from server import comppage as CP, cuplook as CUPL
    b = Book()
    for i, (day, home, away, stage, won) in enumerate([("2028-01-01", "Perth", "Sydney", "", "Perth"), ("2028-01-02", "Hobart", "Sydney", "", "Hobart"), ("2028-01-05", "Perth", "Hobart", "Final", "Perth"),
                                                       ("2028-03-01", "Perth", "Sydney", "", "Sydney"), ("2028-03-05", "Sydney", "Hobart", "Final", "Sydney")]):
        b.match(f"m{i}", day, home, away, section="Big Bash League", fmt="T20", level="Domestic", winner=won, stage=stage)
        b.inns(f"m{i}", 1, home, away, [(f"{home} {q}", 30, 20, True) for q in range(5)])
        b.inns(f"m{i}", 2, away, home, [(f"{away} {q}", 31, 20, True) for q in range(5)])
    c = b.career()
    assert CUPL.two_finals(c.matches) and not CUPL.two_finals(c.matches[c.matches.date < "2028-02-01"])
    import inspect
    assert inspect.getsource(CP).count("CUPL.two_finals(") == 2            # the race and the road both ask it


def test_how_often_it_was_right_is_said_from_ten_games_on():
    """Find 498: "it would have called 100% of the 1 finished games in T20 Blast right"."""
    from ccstats import aim as A
    a = dict(games=1, right=100.0, right_alone=0.0)
    assert A.right_so_far(a, "T20 Blast") == "Only 1 finished game in T20 Blast so far: too early to say how often this comes true."
    assert "%" not in A.right_so_far(dict(a, games=9), "T20 Blast")
    assert A.right_so_far(dict(games=1204, right=71.4, right_alone=66.6), "The Hundred") == (
        "Judged from all the others, it would have called 71% of the 1,204 finished games in The Hundred right (going by the total alone: 67%).")


def test_a_record_stands_till_today():
    """Find 499: a Test total set in June 2027 "has stood for 0 days" in a career that had got to December 2028 (it was counted to the last Test, not to today)."""
    from fakecareer import Book
    from server import leaderspage as LP
    b = Book()
    for mid, day, sec, fmt, runs in (("t1", "2027-03-05", "Tests", "Test", 200), ("t2", "2027-06-16", "Tests", "Test", 300), ("o1", "2028-12-20", "ODIs", "ODI", 150)):
        b.match(mid, day, "India", "Zimbabwe", section=sec, fmt=fmt, winner="India")
        b.inns(mid, 1, "India", "Zimbabwe", [("A One", runs, 200, False), ("B Two", 0, 1, False)])
        b.inns(mid, 2, "Zimbabwe", "India", [("C Three", 50, 100, True)])
    c = b.career()
    said = lambda **q: LP.records_page(c, {"section": "Tests", "record": "Highest team totals", **q}, [], [])["timeline"]["throne"]      # noqa: E731
    assert said()["reigns"][-1]["long"] == "18 months" == said(season="")["reigns"][-1]["long"] and said()["reigns"][0]["days"] == 103
    assert said()["tell"].endswith("300/0 by India has stood for 18 months, longer than any before it. India set it twice.")
    assert said(season="2027")["reigns"][-1]["days"] <= 1          # (one season that's over: till its last match)

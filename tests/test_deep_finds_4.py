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

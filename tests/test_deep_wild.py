"""25 December (deep check 8): what careers with wild innings on purpose (all out for 0, 1,383 in an innings, sides that never win) found wrong. Every number stays one a person
can use: no target below nought, no "about -0", and what two pages say of one figure is the same."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import pytest

from ccstats import aim as AIM
from ccstats import marks as MK
from ccstats import planning as PLN
from ccstats import seasonal as SE
from ccstats import stats as ST
from fakecareer import Book


def test_a_target_nobody_can_set_is_said_so():
    """"Keep them under 130 for an even chase, -37 for a 70% chance": a side that hardly ever wins a chase."""
    assert AIM.to_make(180, 210) == "180 for an even game, 210 for a 70% chance"
    assert AIM.to_make(-20, 1040, " · ") == "any total for an even game · 1,040 for a 70% chance"
    assert AIM.to_keep(180, 150) == "under 180 for an even chase, 150 for a 70% chance"
    assert AIM.to_keep(130, -37, "a 70% chance of chasing it") == "under 130 for an even chase; no total is low enough for a 70% chance of chasing it"
    assert AIM.to_keep(-5, -60) == "to as few as you can: no total is low enough for an even chase"
    for a in range(-40, 40, 3):
        for b in (a - 25, a + 25):
            assert "-" not in AIM.to_make(a, b) + AIM.to_keep(a, b)


def test_a_side_without_a_win_is_on_course_for_none_not_minus_none():
    """"0 of 13 wins; on course for about -0": one draw and two defeats came to a hair under no chance of a win."""
    b = Book()
    for k, won in enumerate(("Z", "", "Z")):
        b.match(f"m{k}", f"2026-01-{k + 1:02d}", "A", "Z", section="Tests", fmt="Test", winner=won, result="win" if won else "draw")
        b.inns(f"m{k}", 1, "A", "Z", [("A A", 10, 20, True)]).inns(f"m{k}", 2, "Z", "A", [("Z A", 50, 20, True)])
    c = b.career()
    t = pd.DataFrame([dict(team="A", status="to come", opponent="", format="Test", venue="neutral", anchor=pd.Timestamp("2026-06-01"), games_left=3.0, series="Cup", no=1, series_id="x")])
    got = PLN.coming(c, t, "A", "Test")
    assert len(got) == 3 and (got.win == 0).all() and f"{0 + float(got.win.sum()) / 100:.0f}" == "0"
    assert np.allclose(got.win + got.draw + got.lose, 100)


def test_marks_where_nobody_has_made_a_run():
    """Every total nought: there was nothing to save, and every mark of the match hung on a division by nothing."""
    b = Book()
    b.match("m", "2026-01-01", "A", "Z", section="ODIs", fmt="ODI", winner="", result="tie")
    b.inns("m", 1, "A", "Z", [(f"A {x}", 0, 2, True) for x in "BCDEFGHIJK"]).inns("m", 2, "Z", "A", [(f"Z {x}", 0, 2, True) for x in "BCDEFGHIJK"])
    b.bowl("m", 1, "Z", "A", [("Z K", 20, 0, 10)]).bowl("m", 2, "A", "Z", [("A K", 20, 0, 10)])
    c = b.career()
    d = MK.match_values(c)
    assert len(d) == 20 and np.isfinite(d[["bat", "bowl", "bat_fair", "bowl_fair", "value"]].to_numpy(dtype=float)).all()
    m = MK.series_marks(c)
    assert m.mark.between(0, 10).all() and m.set_index("player").mark["Z K"] == m.set_index("player").mark["A K"]


def test_a_gap_is_said_the_same_way_in_a_box_and_in_its_sentence():
    """A figure 149.6% above the usual was "2.5×" in its box and "2.5× on the usual" in the sentence, which asked before the figure was rounded."""
    for pct in np.arange(140, 160, .1):
        many = "×" in ST.on_usual(pct)
        assert many is ST.many_times(pct) is ("times" in ST.beside_usual(1 + pct / 100, 1.0)) and (ST.as_read(pct) != round(pct)) in (many, False)
    from pathlib import Path
    root = Path(ST.__file__).parent.parent
    asks = [f.name for d in ("ccstats", "server") for f in (root / d).glob("*.py") if re.search(r"\bMANY_TIMES\b", f.read_text(encoding="utf-8"))]
    assert asks == ["stats.py"], f"these decide for themselves when a gap is so many times the usual: {asks}"


def test_level_is_level_when_the_best_of_those_left_is_picked(monkeypatch):
    """Two level on the sum of their places (.6 + .7 and .5 + .8) went by the sixteenth decimal, not by who has played more."""
    names = [f"P {chr(65 + k)}" for k in range(10)]
    d = pd.DataFrame(dict(player=names, team="A", games=[4] * 5 + [9] + [4] * 4, inns=1, spells=1, wkts=0, pos=9.0, top=0.0, bat_score=0.0, runs=[1] * 10, balls=10, stumpings=0, catches=0, rpi=1.0,
                          avg=1.0, outs=1, sr=50.0, econ=6.0, conceded=30, bowl_avg=np.nan, fivefor=0, bowl_sr=np.nan))
    d["bat_rpi"] = np.arange(1.0, 11.0)
    d["bowl_score"] = [1.0, 2.0, 9.0, 8.0, 7.0, 6.0, 5.0, 4.0, 3.0, 0.5]
    monkeypatch.setattr(SE, "player_pool", lambda *a: (d, dict(kind="one", bat_rpi=1.0, bowl_per_spell=1.0)))
    monkeypatch.setitem(SE.SHAPE, "one", [("All-rounder", 1)])
    c = Book().match("m", "2026-01-01", "A", "Z", section="ODIs", fmt="ODI", winner="A").career()
    x = SE.best_xi(c, ["m"])
    raw = d.bat_rpi.rank(pct=True) + d.bowl_score.rank(pct=True)
    level = raw.round(9) == raw.round(9).max()
    assert level.sum() > 2 and raw[level].nunique() > 1 and raw[5] < raw.max()
    assert x.player.iloc[0] == "P F"              # (level with the others, and nine games to their three or four)


def test_nobody_leads_by_fewer_than_nought(monkeypatch):
    """"J Khanna leads, -48 runs more than the average batter": a career so young that nobody is above it."""
    from ccstats import together as TG
    from server import insightlook as IL
    c = Book().match("m", "2026-01-01", "A", "Z", section="Tests", fmt="Test", winner="A").career()
    for above, want in ((-48.2, "Nobody has made more than the average batter would have in the same spots: J K is the nearest, 48 runs short."),
                        (0.2, "Nobody has made more than the average batter would have in the same spots: J K is the nearest, level with it."),
                        (48.2, "J K leads, 48 runs more than the average batter would have made in the same spots.")):
        d = pd.DataFrame([dict(player="J K", team="A", above=above, expected=100.0, runs=100, worth=above / 25)])
        monkeypatch.setattr(TG, "runs_above_expected", lambda *a, d=d: d)
        assert IL.above_par(c, ["m"], ["Tests"], "Tests", [])["tell"] == want


@pytest.mark.parametrize("lead,score,want", [(0, 1177, "all out for 1,177"), (-1151, 232, "all out, 1,151 behind")])
def test_a_total_of_a_thousand_has_its_comma(lead, score, want):
    from types import SimpleNamespace as N
    from ccstats import winprob as WP
    x = N(wickets=10, lead=lead, innings_no=1 if not lead else 3, kind="multi", score=score, more=0.0, over_left=0.0)
    assert WP._stood(x).startswith(want)


def _sided(b, mid, day, winner, runs=None):
    b.match(mid, day, "A", "Z", section="Tests", fmt="Test", winner=winner)
    b.inns(mid, 1, "A", "Z", [("A K", (runs or [20])[0], 40, True), ("A B", 5, 9, True)]).inns(mid, 2, "Z", "A", [("Z A", 10, 20, True)])
    if runs and len(runs) > 1:
        b.inns(mid, 3, "A", "Z", [("A K", runs[1], 40, True), ("A B", 5, 9, True)])
    return b


def test_matches_that_come_together_take_a_run_past_its_mark():
    """25 December (check 70): two wins arriving at once took a side from 2 in a row to 4: neither is a number the alert waits for (3, 5, 10), so nothing was ever said of it."""
    from ccstats import alerts as AL
    b = Book()
    for k in range(1, 9):
        _sided(b, f"m{k}", f"2026-01-{k:02d}", "Z" if k == 1 else "A")
    whole = b.career()

    def told(upto: int, new: list[int], seen):
        c = Book.career(b)
        for t in ("matches", "innings", "batting"):
            d = getattr(whole, t)
            setattr(c, t, d[d.match_id.isin([f"m{k}" for k in range(1, upto + 1)])].reset_index(drop=True))
        c.matches = c.matches.assign(source=c.matches.match_id)
        got, seen = AL.check(c, [f"m{k}" for k in new], ["A"], [], seen)
        return [x["text"] for x in got if x["title"] == "On a roll"], seen
    first, seen = told(3, [3], None)
    assert first == []                                                     # (the first look only notes where things stand)
    both, seen = told(5, [4, 5], seen)
    assert both == ["A have won 4 Tests in a row."]
    assert told(5, [4, 5], seen)[0] == [], "the same matches again say nothing"
    more, seen = told(8, [6, 7, 8], seen)
    assert more == ["A have won 7 Tests in a row."]


def test_two_hundreds_in_a_match_may_pass_a_landmark():
    """Their fourth to their sixth hundred in one Test: the fifth is a landmark, and wasn't said."""
    from ccstats.players import milestones_reached
    b = Book()
    for k in range(1, 5):
        _sided(b, f"m{k}", f"2026-01-{k:02d}", "A", [101])
    c = _sided(b, "m5", "2026-01-05", "A", [120, 130]).career()
    assert "A K makes hundred number 5" in milestones_reached(c, c.matches.match_id, "m5")
    b = Book()
    for k in range(1, 4):
        _sided(b, f"m{k}", f"2026-01-{k:02d}", "A", [101, 3] if k > 1 else [101, 102])
    c = _sided(b, "m4", "2026-01-04", "A", [120, 130]).career()
    assert [x for x in milestones_reached(c, c.matches.match_id, "m4") if "hundred" in x] == ["A K makes hundred number 5"]


def test_two_players_of_one_name_told_apart_by_a_team_with_an_and_in_it():
    """"J Khan (Trinidad & Tobago) & B Roy" was cut into three names: Player stories' Pairs fell over, and the names drawn on a match's stands were halves of names."""
    assert ST.two_of("A Khan & B Roy") == ["A Khan", "B Roy"]
    assert ST.two_of("J Khan (Trinidad & Tobago) & B Roy") == ["J Khan (Trinidad & Tobago)", "B Roy"]
    assert ST.two_of("A Roy & J Khan (Trinidad & Tobago)") == ["A Roy", "J Khan (Trinidad & Tobago)"]
    from pathlib import Path
    root = Path(ST.__file__).parent.parent
    alone = [f"{f.name}: {x.strip()[:90]}" for d in ("ccstats", "server") for f in (root / d).glob("*.py") for x in f.read_text(encoding="utf-8").split("\n") if re.search(r'pair[\w.\])]*\.split\(" & "\)', x)]
    assert not alone, f"a pair is cut by stats.two_of: {alone}"
    cut = re.search(r"const BETWEEN = /(.*)/;", (root / "web" / "src" / "kit" / "measure.ts").read_text(encoding="utf-8"))[1]
    assert [x for x in re.split(cut, "≈ J Khan (Trinidad & Tobago) & B Roy") if x] == ["≈ ", "J Khan (Trinidad & Tobago)", " & ", "B Roy"]


def test_a_competition_without_a_run_or_a_wicket_yet_still_counts_its_matches():
    """Who did the work: everybody of the side was said to have played one match fewer than they had, the one in which the side made 0 and took nothing."""
    from ccstats import teamlook as TL
    b = Book()
    for mid, sec, fmt, runs in (("m", "Tests", "Test", 40), ("n", "ODIs", "ODI", 0)):
        b.match(mid, "2026-01-01" if mid == "m" else "2026-02-01", "A", "Z", section=sec, fmt=fmt, winner="Z")
        b.inns(mid, 1, "A", "Z", [("A K", runs, 20, True), ("A B", runs, 20, True)]).inns(mid, 2, "Z", "A", [("Z A", 90, 40, False)])
        b.bowl(mid, 1, "Z", "A", [("Z K", 40, 80, 2)])
    d, price = TL.work(b.career(), [(["m"], ["m"]), (["n"], ["n"])], "A")
    assert dict(zip(d.player, d.matches)) == {"A K": 2, "A B": 2} and d.share.sum() == pytest.approx(100) and list(price) == [0]
    none = TL.work(b.career(), [(["n"], ["n"])], "A")[0]
    assert none.empty


def test_a_total_that_tells_nothing_gives_no_target():
    """In a career with a handful of games the total may say nothing about who wins: "7,618,391,576,861,538 for an even game"."""
    b = Book()
    # (the bigger total wins one time in two, and by a hair more often)
    for k, (runs, won) in enumerate([(200, "A"), (201, "Z"), (202, "A"), (203, "Z"), (200, "Z"), (201, "A"), (203, "A"), (202, "Z"), (203.0, "A"), (200, "Z")]):
        b.match(f"m{k}", f"2026-01-{k + 1:02d}", "A", "Z", section="ODIs", fmt="ODI", winner=won)
        b.inns(f"m{k}", 1, "A", "Z", [("A K", int(runs), 200, True)]).inns(f"m{k}", 2, "Z", "A", [("Z A", 150, 200, True)])
        b.bowl(f"m{k}", 1, "Z", "A", [("Z K", 200, int(runs), 1)]).bowl(f"m{k}", 2, "A", "Z", [("A B", 200, 150, 1)])
    c = b.career()
    f = AIM._model(c, "one")
    assert f is None or f["w"][0] >= AIM.TELLS
    a = AIM.score_to_aim(c, c.matches.match_id, "A", "Z")
    assert a["none"].startswith("Too few finished games") or all(0 < abs(v[k]) < 2000 for v in a["venues"].values() for k in ("even", "seventy"))


def test_extras_with_a_letter_wrong_are_said():
    """"Extras: (#2) 2" for "(w2)": the total was right and the two wides were nowhere, without a word."""
    from ccstats.parser import Innings, _extras
    a, b, c = (Innings("A", 1, 1) for _ in range(3))
    _extras("Extras: (w2)          2", a)
    _extras("Extras: (#2)          2", b)
    _extras("Extras:               2", c)
    assert (a.wides, a.extras, a.itemised) == (2, 2, True) and (b.wides, b.extras, b.itemised) == (0, 2, True) and (c.extras, c.itemised) == (2, False)


def test_everybody_named_for_a_place_is_judged_the_same_way(monkeypatch):
    """Knocking on the door, a side short of bowlers: the one named for a batter's place bowls, so the place was judged on both, and an all-rounder worth 21.6 runs a match stood under
    them as 11.9, for the batting alone. Whoever is named first is worth at least as much as everybody under them."""
    from types import SimpleNamespace as N
    from ccstats import knocking as KN
    rows = {p: N(bowls=p in ("In B", "In C", "Bow 1", "Bow 2"), Index=p) for p in ("Out", "Bow 1", "Bow 2", "In A", "In B", "In C")}
    worth = {"In A": (13.0, 0.0), "In B": (12.0, 9.6), "In C": (2.0, 12.5)}
    monkeypatch.setattr(KN.W, "book", lambda c, s: dict(u=dict(main=5, kind="one"), rows=rows))
    monkeypatch.setattr(KN.SC, "keepers_for", lambda c, t: {"Out K"})
    monkeypatch.setattr(KN.SC, "_spinners", lambda c: set())
    monkeypatch.setattr(KN, "role_of", lambda u, r: {"Out": "Middle order", "In A": "Middle order", "In B": "All-rounder", "In C": "Bowler"}.get(r.Index, "Bowler"))
    monkeypatch.setattr(KN, "known", lambda r, role: True)
    monkeypatch.setattr(KN.W, "eleven", lambda bk, xi: dict(batting=0.0, bowling=0.0, bowlers=2))
    monkeypatch.setattr(KN.W, "with_each", lambda bk, others, can: {p: worth[p] if "Out" not in others else (-50.0, -50.0) for p in can})
    out = KN.changes(None, "ODIs", "A", ["Out", "Bow 1", "Bow 2"], list(worth))
    place = next(x for x in out if x["player"] == "Out")
    best = next(r for r in place["rows"] if r["player"] == place["best"])
    assert place["job"] == "both" and place["best"] == "In B" and best["own"] == pytest.approx(21.6)
    assert all(r["own"] == pytest.approx(r["gain"]) and r["own"] <= best["own"] for r in place["rows"])


def test_bat_or_ball_notices_the_matches_its_usual_comes_from():
    """A competition with four games and a washed-out one goes by all cricket of its kind; the washed-out one's innings made it look like enough of its own, so what was kept stayed as it was
    when matches of another competition came in."""
    from ccstats import batorball as BB
    from ccstats import keep as K
    b = Book()

    def game(mid, day, sec, x, y, res="win"):
        b.match(mid, day, "A", "Z", section=sec, fmt="T20", level="Domestic", country="England", winner="A" if res == "win" else "", result=res)
        b.inns(mid, 1, "A", "Z", [("A K", x, 60, True), ("A B", 0, 60, True)]).inns(mid, 2, "Z", "A", [("Z K", y, 60, True), ("Z B", 0, 60, True)])
    for k in range(4):
        game(f"b{k}", f"2026-06-0{k + 1}", "T20 Blast", 150 + k, 120)
    game("b9", "2026-06-09", "T20 Blast", 10, 5, "no result")
    for k in range(3):
        game(f"s{k}", f"2026-01-0{k + 1}", "SA20", 150, 140)
    seen = []
    real = K.by_matches
    try:
        K.by_matches = lambda career, name, ids, *a, **kw: (seen.append(set(ids)), real(career, name, ids, *a, **kw))[1]
        c = b.career()
        BB.table(c, c.matches.match_id[c.matches.section == "T20 Blast"])
    finally:
        K.by_matches = real
    assert seen and seen[0] == set(c.matches.match_id), "kept under every match its usual comes from"


def test_the_cricketer_of_the_years_matches_are_all_theirs():
    """Five Tests and an ODI in which they did nothing at all: "5 matches"."""
    b = Book()
    _sided(b, "m1", "2026-01-01", "A", [80, 40])
    b.match("m2", "2026-03-01", "A", "Z", section="ODIs", fmt="ODI", winner="A")
    b.inns("m2", 1, "A", "Z", [("A B", 60, 50, False), ("A K", 0, 0, False)]).inns("m2", 2, "Z", "A", [("Z A", 10, 20, True)])
    c = b.career()
    c.batting.loc[(c.batting.match_id == "m2") & (c.batting.player == "A K"), "did_bat"] = False
    r = SE.year_review(c, "2026")["cricketer"].set_index("player")
    assert r.matches["A K"] == c.batting[c.batting.player == "A K"].match_id.nunique() == 2


def test_a_letter_wrong_in_how_somebody_got_out_is_no_new_player():
    """"S Bavuma        lbX b Pandey": a player called S Bavuma lbX was made of it, bowled by D Pandey, and nothing was said (deep check 20)."""
    from ccstats import parser as P
    e = P._batting_row("S Bavuma        lbX b Pandey              27   32   3   -", ["r", "b", "4s", "6s"], 5)
    assert (e.player, e.dismissal, e.how_out, e.runs, e.balls) == ("S Bavuma", "lbX b Pandey", "other", 27, 32)          # ("other": the card's own check says so)
    for line, who, how in (("W ten Doeschate c van der Merwe b Thakur  7    23   -   -", "W ten Doeschate", "caught"), ("L Lion-Cachet   st Rathnayake b Viyaskanth38   53   6   -", "L Lion-Cachet", "stumped"),
                           ("O D'Arcy        not out                   30   24   4   -", "O D'Arcy", "not out"), ("D van der Merwe ", "D van der Merwe", "dnb")):
        e = P._batting_row(line, ["r", "b", "4s", "6s"], 5)
        assert (e.player, e.how_out) == (who, how)

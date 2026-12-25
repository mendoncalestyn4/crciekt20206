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

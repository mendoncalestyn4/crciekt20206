"""Stage 3, Rankings (your answers 21, 24, 25, 28, 29): ranked on the Player page's marks out of 10, recent series
counting more, three lists, who is ranked, peaks, time at No. 1, movement, several formats combined, and every team
by runs and wickets up to any date. Each figure is counted again another way."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ccstats import demo_league as DL
from ccstats import marks as MK
from ccstats import ranking as RK
from ccstats import rankings as R
from ccstats.loader import Career
from server import leaderspage as LP
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def league():
    """Three IPL-style seasons, enough for players to be ranked."""
    files = DL.generate((2026, 2027, 2028))
    c = Career.build("Demo", [(n, t.encode() if isinstance(t, str) else t) for n, t in files])
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def career():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False
    return c


@pytest.mark.parametrize("which", ["league", "career"])
def test_the_marks_are_the_player_pages(which, request):
    """A finished series' batting (or bowling) mark is the Player page's mark wherever he only batted (or bowled)."""
    c = request.getfixturevalue(which)
    fin = RK.states(c).groupby(["series", "team", "player"]).tail(1).set_index(["series", "team", "player"])
    sm = MK.series_marks(c).set_index(["series", "team", "player"])
    bat = fin[fin.bowl_mark.isna() & fin.bat_mark.notna()].join(sm.mark, how="inner")
    bowl = fin[fin.bat_mark.isna() & fin.bowl_mark.notna()].join(sm.mark, how="inner")
    assert len(bat) > 20 and (bat.bat_mark == bat.mark).all()
    assert (bowl.bowl_mark == bowl.mark).all()


def test_each_rating_counted_again_from_its_series(league):
    sec = league.matches.section.iloc[0]
    for what in RK.KINDS:
        b = RK.board(league, sec, what)
        assert len(b["table"]) > 5, what
        for r in b["table"].head(15).itertuples():
            parts, val = RK.breakdown(league, sec, r.player, what)
            assert val == pytest.approx(r.rating), (what, r.player)
            if what != "all-round":   # a weighted average of marks out of 10
                k = "bat" if what == "batting" else "bowl"
                marks = [p[k] for p in parts if p[k] is not None]
                assert min(marks) <= r.rating <= max(marks)
            else:                     # ranked on batting × bowling, shown as its square root
                bat = RK.breakdown(league, sec, r.player, "batting")[1]
                bowl = RK.breakdown(league, sec, r.player, "bowling")[1]
                assert r.rating == pytest.approx((bat * bowl) ** 0.5)
        ratings = list(b["table"].rating)
        assert ratings == sorted(ratings, reverse=True)


def test_who_is_ranked(league):
    """At least 10 innings (T20) in the last two seasons, from both seasons in a league played once a season; those
    close to it are listed with what they still need."""
    sec = league.matches.section.iloc[0]
    st = RK.states(league)
    last_two = sorted(league.matches.season.unique())[-2:]
    for what, col in (("batting", "bat_inns"), ("bowling", "bowl_inns")):
        b = RK.board(league, sec, what)
        here = st[(st.section == sec) & st.season.isin(last_two)]
        inns = here.groupby(["series", "team", "player"]).tail(1).groupby("player")[col].sum()
        seasons = here.groupby("player").season.nunique()
        for r in b["table"].itertuples():
            assert inns[r.player] == r.inns >= 10 and seasons[r.player] == 2
        for r in b["near"].itertuples():
            assert r.needs and (r.inns < 10 or seasons[r.player] < 2)


def test_recent_series_count_more(league):
    """A series that ended a year before the latest match counts half (by games)."""
    sec = league.matches.section.iloc[0]
    r = RK.board(league, sec, "batting")["table"].iloc[0]
    parts, _ = RK.breakdown(league, sec, r.player, "batting")
    assert len(parts) == 2
    old, new = sorted(parts, key=lambda p: p["weight"] / p["games"])
    assert new["weight"] > 0.95 * new["games"]                     # the latest season: (almost) full weight
    assert 0.3 < old["weight"] / old["games"] < 0.7               # the season before: about half


def test_peaks_number_ones_and_movement_counted_again(league):
    sec = league.matches.section.iloc[0]
    b = RK.board(league, sec, "batting")
    h = RK.history(league, sec, "batting")
    days = sorted(h.date.unique())
    prev = h[h.date == days[-2]].set_index("player")["rank"]
    for r in b["table"].itertuples():
        mine = h[h.player == r.player]
        assert r.peak == pytest.approx(mine.rating.max())
        assert r.at_one == int(mine[mine["rank"] == 1].matches.sum())
        if r.player in prev.index:
            assert r.moved == prev[r.player] - r.rank
    assert sum(x["matches"] for x in b["reigns"]) == int(h[h["rank"] == 1].drop_duplicates("date").matches.sum())


def test_several_formats_combine_by_innings(league):
    sec = league.matches.section.iloc[0]
    c = RK.combined(league, [sec], "batting")
    one = RK.board(league, sec, "batting")["table"]
    assert list(c.player) == list(one.player) and np.allclose(c.rating, one.rating)


def test_every_team_by_runs_and_wickets_counted_again(career):
    m = career.matches
    secs = ["ODIs", "T20Is"]
    upto = m[m.section.isin(secs)].date.sort_values().iloc[len(m[m.section.isin(secs)]) // 2]
    d = LP.rankings_page(career, dict(tab="Teams by runs and wickets", section="|".join(secs), date=f"{upto:%Y-%m-%d}"), [])
    ids = set(m[m.section.isin(secs) & (m.date <= upto)].match_id)
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
    cols = d["table"]["cols"]
    for row in d["table"]["rows"]:
        x = dict(zip(cols, row))
        assert int(x["Runs"].replace(",", "")) == b[b.team == x["Team"]].runs.sum()
        played = ((m.match_id.isin(ids)) & ((m.home == x["Team"]) | (m.away == x["Team"]))).sum()
        assert x["Mat"] == played
    assert d["date"] == f"{upto:%Y-%m-%d}" and d["ends"][0]["date"] == d["last"]
    assert R.team_totals(career, list(ids)).runs.sum() == b.runs.sum()


@pytest.mark.parametrize("q", [dict(tab="junk"), dict(what="fielding"), dict(tab="Teams by runs and wickets", date="zz"),
                               dict(tab="Rankings history", players="Nobody|<b>"), dict(tab="Team ratings", teams="x", team="y"),
                               dict(section="junk|ODIs")])
def test_junk_in_the_address_gives_the_normal_page(career, q):
    d = LP.rankings_page(career, q, [])
    assert d["tab"] in d["tabs"] and d["what"] in ("batting", "bowling", "all-round") and d["ticked"]


@pytest.mark.parametrize("which", ["league", "career"])
def test_the_rankings_history_in_one_pass_is_the_day_by_day_one(which, request):
    """The rankings after every match day are worked out in one pass (on the owner's save, asking the table day by day
    took three minutes for one Hall of fame tab): every competition's lists are exactly the day-by-day ones."""
    c = request.getfixturevalue(which)
    secs = sorted(RK.states(c).section.unique())
    assert secs
    for sec in secs:
        fast, slow = RK._history(c, sec), RK._history_by_day(c, sec)
        for what in RK.KINDS:
            pd.testing.assert_frame_equal(fast[what], slow[what], check_exact=True, obj=f"{sec} {what}")


def _these(st):
    """`RK.states` answering from these rows: every competition's, or the one asked for."""
    return lambda career, section=None: st if section is None else st[st.section == section].reset_index(drop=True)


def test_the_rankings_history_with_a_series_across_two_seasons(league, monkeypatch):
    """A series whose games fall in two seasons (a tour over the new year, on the owner's save) keeps its last game in
    the two-season window, as the day-by-day table does, however the window moves."""
    st = RK.states(league).copy()
    sec = st.groupby("section").season.nunique().idxmax()
    here = st[st.section == sec]
    seasons = sorted(here.season.unique())
    assert len(seasons) >= 3, seasons
    moved = 0
    for s_old, s_new in zip(seasons, seasons[1:]):
        ser = here[here.season == s_old].series.iloc[-1]          # the season's last series runs into the next
        rows = here[(here.series == ser)].index[-max(1, len(here[here.series == ser]) // 3):]
        st.loc[rows, "season"] = s_new
        moved += len(rows)
    assert moved
    monkeypatch.setattr(RK, "states", _these(st))
    fast, slow = RK._history(league, sec), RK._history_by_day(league, sec)
    for what in RK.KINDS:
        pd.testing.assert_frame_equal(fast[what], slow[what], check_exact=True, obj=what)
    assert len(fast["batting"])


@pytest.mark.parametrize("which", ["league", "career"])
def test_how_a_rating_is_worked_out_names_each_series_as_the_marks_do(which, request):
    """Found on the owner's save (9 December): a player who missed the start of a series saw it named from his own
    first match ("5 Tests · Jan 2038" for a series begun in November 2037). Each series in "how it's worked out" now
    carries the name the Player page's marks give it, whichever of its matches he played."""
    c = request.getfixturevalue(which)
    marks = MK.series_marks(c)
    named = marks.groupby(["player", "series"]).label.agg(set)
    checked = 0
    for sec in c.matches.section.unique():
        here, _ = RK._window(c, sec)
        if here is None:
            continue
        for p in sorted(here.player.unique())[:80]:
            parts, _ = RK.breakdown(c, sec, p, "batting")
            mine = here[here.player == p].drop_duplicates(["series", "team"])
            assert len(parts) == len(mine)
            for part, sid in zip(parts, mine.groupby(["series", "team"]).tail(1).series):
                assert part["series"] in named[(p, sid)], (sec, p, part["series"], named[(p, sid)])
                checked += 1
    assert checked


def test_a_series_is_named_from_its_own_start_for_a_player_who_missed_the_first_match():
    # the series ODI-9 begun in September (its first card moved from 1 October); A Auguste played only the second
    first, second = (FIXTURES[0].parent / n for n in ("1_oct_2026-ind_v_wi_1st_odi.txt", "3_oct_2026-ind_v_wi_2nd_odi.txt"))
    c = Career.build("Late", [("28_sep_2026-ind_v_wi_1st_odi.txt", first.read_bytes().replace(b"1 Oct 2026", b"28 Sep 2026")),
                              (second.name, second.read_bytes())])
    c.count_fielding = False
    assert "A Auguste" not in set(c.batting[c.batting.match_id == c.matches.sort_values("date").match_id.iloc[0]].player)
    parts, _ = RK.breakdown(c, "ODIs", "A Auguste", "batting")
    assert [p["series"] for p in parts] == ["v India away · 3 ODIs · Sep 2026"]


def test_the_history_follows_the_dates_when_play_order_does_not(league, monkeypatch):
    """Found on the owner's two saves together (9 December): the rankings history walked the match days assuming the
    rows (in the order the matches were played, by file times) were in date order; with a season played after a later
    one (a season replayed, files saved out of order) days came out empty and Rankings broke. It now equals the
    day-by-day count however the play order runs."""
    sec = league.matches.section.iloc[0]
    st = RK.states(league)
    seasons = sorted(st.season.unique())
    # the last season's rows first, then the rest: play order no longer follows the dates
    moved = pd.concat([st[st.season == seasons[-1]], st[st.season != seasons[-1]]], ignore_index=True)
    monkeypatch.setattr(RK, "states", _these(moved))
    one, by_day = RK._history(league, sec), RK._history_by_day(league, sec)
    for what in RK.KINDS:
        x, y = one[what].reset_index(drop=True), by_day[what].reset_index(drop=True)
        x["date"], y["date"] = pd.to_datetime(x.date), pd.to_datetime(y.date)
        assert len(x) > 20 or what == "all-round"
        pd.testing.assert_frame_equal(x, y, check_dtype=False)

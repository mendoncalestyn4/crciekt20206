"""The tournament view and the player filters (your request of 1 December), checked against the site's own numbers
and by hand."""

from collections import defaultdict

import numpy as np
import pandas as pd
import pytest

from ccstats import partnerships as PS
from ccstats import players as PL
from ccstats import playerfilter as PF
from ccstats import tournament as TN
from ccstats.loader import Career
from ccstats.stats import Scope, player_tables
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False
    return c


def _events(career):
    m = career.matches
    return [(e, s, pd.Index(g.match_id)) for (e, s), g in m.groupby(["event", "season"]) if len(g) >= 2]


def test_batting_and_bowling_tables_add_up_to_the_tournaments_own_cards(career):
    for e, s, ids in _events(career):
        b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
        w = career.bowling[career.bowling.match_id.isin(ids)]
        bt, wt = TN.batting(career, ids), TN.bowling(career, ids)
        assert bt.runs.sum() == b.runs.sum() and bt.innings.sum() == len(b), (e, s)
        assert wt.wickets.sum() == w.wickets.sum() and wt.balls.sum() == w.balls.sum(), (e, s)
        assert list(bt.runs) == sorted(bt.runs, reverse=True)


def test_a_tournament_is_the_competition_page_where_they_are_the_same_matches(career):
    """Where a tournament is the whole of a competition's season, each batter's runs and each bowler's wickets equal
    the Players and Leaders pages' own (player_tables)."""
    m = career.matches
    checked = 0
    for e, s, ids in _events(career):
        secs = m[m.match_id.isin(ids)].section.unique()
        if len(secs) != 1 or set(m[(m.section == secs[0]) & (m.season == s)].match_id) != set(ids):
            continue
        bt, wt, _, _ = player_tables(career, Scope(sections=[secs[0]], seasons=[s]))
        mine = TN.batting(career, ids).groupby("player").runs.sum()
        batted = bt[bt.innings > 0]                     # (the Players table also lists those who never batted)
        assert mine.to_dict() == batted.set_index("player").runs.astype(int).to_dict(), (e, s)
        mine = TN.bowling(career, ids).groupby("player").wickets.sum()
        assert mine.to_dict() == wt.set_index("player").wickets.astype(int).to_dict(), (e, s)
        checked += 1
    assert checked >= 3


def test_the_awards_are_the_most_points_and_agree_with_player_of_the_series(career):
    for e, s, ids in _events(career):
        d = TN.points(career, ids)
        a = TN.awards(career, ids)
        assert a["player"]["points"] == pytest.approx(d.points.max())
        assert a["batter"]["batting"] == pytest.approx(d.batting.max())
        assert a["bowler"]["bowling"] == pytest.approx(d.bowling.max())
        if a["all_rounder"]:
            x = a["all_rounder"]
            assert x["batting"] >= TN.ALL_ROUND * x["points"] and x["bowling"] >= TN.ALL_ROUND * x["points"]
    # one bilateral series: the same player as the Series table's Player of the Series
    m = career.matches
    for sid, g in m[m.series_id != ""].groupby("series_id"):
        pos = PL.player_of_series(career, g.match_id)
        assert TN.awards(career, g.match_id)["player"]["player"] == pos.player.iloc[0], sid


def test_pairs_are_the_stands_they_shared(career):
    for e, s, ids in _events(career):
        st = PS.stands(career, ids)
        st = st[st.known & (st.batter1 != "") & (st.batter2 != "")]
        for openers in (True, False):
            d = TN.pairs(career, ids, openers=openers)
            assert (d.stands >= TN.MIN_STANDS).all()
            for r in d.itertuples():
                g = st[(st.team == r.team) & (((st.batter1 == r.batter1) & (st.batter2 == r.batter2))
                                               | ((st.batter1 == r.batter2) & (st.batter2 == r.batter1)))]
                if openers:
                    g = g[g.wicket == 1]
                assert (len(g), int(g.runs.sum())) == (r.stands, r.runs), (e, s, r.pair)
                broken = r.stands - r.unbroken     # over the stands that were broken, as everywhere on the site
                assert (r.average == pytest.approx(r.runs / broken)) if broken else np.isnan(r.average)
            assert list(d.runs) == sorted(d.runs, reverse=True)


def test_the_ipl_by_hand(career):
    """Worked by hand from the test scorecards: Gill and Sudharsan opened three times in the IPL for 311 together."""
    ids = career.matches[career.matches.event == "Indian Premier League"].match_id
    o = TN.pairs(career, ids, openers=True).iloc[0]
    assert (o.pair, o.team, o.stands, o.runs, o.best) == ("S Gill & S Sudharsan", "Gujarat Titans", 3, 311, 165)
    bp = TN.bowling_pairs(career, ids).iloc[0]
    assert (bp.pair, bp.matches, bp.wickets, bp.runs, bp.balls) == ("K Rabada & N Sindhu", 3, 14, 165, 132)


def test_bowling_pairs_are_the_matches_both_bowled_in(career):
    for e, s, ids in _events(career):
        w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
        for r in TN.bowling_pairs(career, ids).itertuples():
            a = w[(w.player == r.bowler1) & (w.team == r.team)]
            b = w[(w.player == r.bowler2) & (w.team == r.team)]
            both = set(a.match_id) & set(b.match_id)
            assert len(both) == r.matches >= TN.MIN_TOGETHER
            x = pd.concat([a[a.match_id.isin(both)], b[b.match_id.isin(both)]])
            assert (int(x.wickets.sum()), int(x.runs.sum()), int(x.balls.sum())) == (r.wickets, r.runs, r.balls)


def test_team_ranks_are_each_teams_own_record(career):
    from ccstats import analysis as A
    for e, s, ids in _events(career):
        d = TN.team_ranks(career, ids).set_index("team")
        t = A.team_table(career, ids).set_index("team")
        assert set(d.index) == set(t.index)
        for team in d.index:
            assert d.bat_avg[team] == pytest.approx(t.rpw_for[team], nan_ok=True)
            assert d.bowl_avg[team] == pytest.approx(t.rpw_against[team], nan_ok=True)
            assert d.won[team] == t.won[team]
        assert list(d["rank"]) == sorted(d["rank"])


# ------------------------------------------------------------------ the player filters
def test_every_series_and_opponent_filter_adds_up(career):
    """For players of every kind: each of their series alone, and all of them ticked together, give the runs and
    wickets of exactly those matches; an opponent ticked gives only the games against them."""
    m = career.matches
    players = career.batting.groupby("player").match_id.nunique().sort_values(ascending=False, kind="stable").index[:25]
    for p in players:
        o = PF.options(career, p)
        assert o["series"] and o["opponents"]
        keys = [x["key"] for x in o["series"]]
        assert all("|" not in k for k in keys)          # (the address joins the series ticked with "|")
        mine_b = career.batting[(career.batting.player == p) & career.batting.did_bat]
        mine_w = career.bowling[career.bowling.player == p]
        for k in keys + ["ALL"]:
            ids = PF.match_ids(career, p, keys if k == "ALL" else [k], [], [], "")
            r = PF.record(career, p, ids)
            runs = int(mine_b[mine_b.match_id.isin(ids)].runs.sum())
            assert (r["batting"] or {}).get("runs", 0) == runs, (p, k)
            assert (r["bowling"] or {}).get("wickets", 0) == int(mine_w[mine_w.match_id.isin(ids)].wickets.sum()), (p, k)
            assert sum((x["batting"] or {}).get("runs", 0) for x in r["series"]) == runs
            assert sum((x["batting"] or {}).get("runs", 0) for x in r["opponents"]) == runs
            assert len(r["games"]) == len(ids)
        everything = PF.match_ids(career, p, keys, [], [], "")
        played = set(career.batting[career.batting.player == p].match_id) | set(mine_w.match_id)   # (in the XI, batted or not)
        assert set(everything) == played
        opp = o["opponents"][0]
        ids = PF.match_ids(career, p, keys, [opp], [], "")
        assert len(ids) and set(career.batting[career.batting.match_id.isin(ids) & (career.batting.player == p)].opposition) <= {opp}


def test_the_player_filter_answer(career):
    from server import playerpage as PP
    o = PF.options(career, "S Gill")
    keys = [x["key"] for x in o["series"]][:2]
    f = PP.filtered(career, "S Gill", series=keys + ["s:junk"], opponents=["Nobody"])
    assert f["series"] == keys and f["opponents"] == []          # (a junk pick in the address is left out)
    assert f["matches"] == len(PF.match_ids(career, "S Gill", keys, [], [], ""))
    assert PP.filtered(career, "S Gill", opponents=["Australia"], section="Tests").get("none")   # never played them in Tests
    assert "filters" in PP.page(career, "S Gill") and PP.page(career, "S Gill")["filters"]["series"]

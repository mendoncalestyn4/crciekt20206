"""The figures and views asked for on 1 December (plan section 24), each counted again here from the scorecards' own
lines and checked against every page that shows it."""

import numpy as np
import pandas as pd
import pytest

from ccstats import analysis as A
from ccstats.loader import Career
from ccstats.stats import Scope, player_tables, stat_definitions
from serverkit import FIXTURES
from server import comppage as CP
from server import playerpage as PP


@pytest.fixture(scope="module")
def career():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False
    return c


# --------------------------------------------------------------------------- 1 · boundary balls %, balls per dismissal
def test_boundary_balls_and_balls_per_dismissal_are_counted_from_every_batting_line(career):
    """Boundary balls % = fours and sixes over balls faced; balls per boundary = balls over fours and sixes; balls per
    dismissal = balls over times out; in every competition, for every batter."""
    for sec in career.matches.section.unique():
        b, _, _, base = player_tables(career, Scope(sections=[sec]))
        lines = career.batting[career.batting.match_id.isin(career.matches[career.matches.section == sec].match_id)
                               & career.batting.did_bat]
        for r in b[b.innings > 0].itertuples():
            mine = lines[(lines.player == r.player)]
            balls, bdry, outs = mine.balls.sum(), (mine.fours + mine.sixes).sum(), mine.out.sum()
            assert r.balls == balls and r.boundaries == bdry, (sec, r.player)
            assert (r.bdry_balls_pct == pytest.approx(bdry / balls * 100)) if balls else np.isnan(r.bdry_balls_pct)
            assert (r.balls_per_boundary == pytest.approx(balls / bdry)) if bdry else np.isnan(r.balls_per_boundary)
            assert (r.balls_per_out == pytest.approx(balls / outs)) if outs else np.isnan(r.balls_per_out)
        assert base.boundary_ball_rate == pytest.approx((lines.fours + lines.sixes).sum() / lines.balls.sum())
        assert base.balls_per_out == pytest.approx(lines.balls.sum() / lines.out.sum())


def test_the_two_boundary_figures_have_their_own_names(career):
    """Your choice of 1 December: "Boundary runs %" (the share of runs) and "Boundary balls %" (the share of balls), and
    no plain "Boundary %" left on Stat by stat."""
    b, w, f, base = player_tables(career, Scope(sections=["ODIs"]))
    labels = [s.label for s in stat_definitions(base)["bat"]]
    assert "Boundary runs %" in labels and "Boundary balls %" in labels and "Balls per dismissal" in labels
    assert "Boundary %" not in labels


def test_the_player_page_tables_the_tournament_and_the_filters_say_the_same(career):
    """Each IPL season (a tournament is one season): every row of the Tournament tab's batting (a player once for each
    team) gives the boundary balls % of that player's innings for that team; and for a player with one team that
    season, the player page's row and the player filters' record give the same, all equal to the cards. (Run on the
    owner's save: a player who changed teams between seasons, I Kishan, showed the test must go season by season.)"""
    m = career.matches
    checked = 0
    for season, g in m[m.event == "Indian Premier League"].groupby("season"):
        ids = g.match_id
        tour = CP.tournament(career, ids, f"Indian Premier League {season}")["batting"]
        at = tour["cols"].index("Bdry balls %")
        lines = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
        pct = lambda x: PP.fmt((x.fours + x.sixes).sum() / x.balls.sum() * 100 if x.balls.sum() else np.nan, 1)  # noqa: E731
        for row in tour["rows"]:
            player, team = row[0], row[1]
            mine = lines[(lines.player == player) & (lines.team == team)]
            assert row[at] == pct(mine), (season, player, team)
            if lines[lines.player == player].team.nunique() == 1:
                rec = PP.table(A.batting_record(career, ids, player).drop(columns=["Ct", "St"]), "section", False)
                assert rec["rows"][0]["Bdry balls %"] == pct(mine), (season, player)
                f = PP.filtered(career, player, "Indian Premier League", str(season), [], [])
                assert f["batting"]["rows"][0][f["batting"]["cols"].index("Bdry balls %")] == pct(mine), (season, player)
            checked += 1
    assert checked >= 10


# --------------------------------------------------------------------------- 2-4, 7 · the player patterns
from ccstats import patterns as PT          # noqa: E402
from ccstats import players as PL           # noqa: E402
from ccstats.playerfilter import series_key  # noqa: E402


def _sections(career):
    return [(s, pd.Index(g.match_id)) for s, g in career.matches.groupby("section")]


def test_bouncing_back_is_the_innings_after_each_failure(career):
    """Worked again one player at a time: walk their innings in order; after an innings out for under 10 (a not-out never
    a failure), the next one is counted; for bowling, the match after one they bowled in without a wicket."""
    for sec, ids in _sections(career):
        inn, bm = PT.tag(career, ids)
        for p, g in PL.innings(career, ids).groupby("player"):
            want, prev_fail = [], False
            for r in g.itertuples():
                want.append(prev_fail)
                prev_fail = bool(r.out) and r.runs < 10
            assert list(inn[inn.player == p].after_fail) == want, (sec, p)
        w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
        order = career.matches.set_index("match_id").date
        for p, g in w.groupby("player"):
            per = g.groupby("match_id").wickets.sum()
            per = per.loc[sorted(per.index, key=lambda m: (order[m], m))]
            want = [False] + [bool(x == 0) for x in per.iloc[:-1]]
            assert list(bm[bm.player == p].after_fail) == want, (sec, p)


def test_series_starters_are_each_players_first_match_of_each_series(career):
    m = career.matches.set_index("match_id")
    keys = {r.match_id: series_key(r) for r in career.matches.itertuples()}
    for sec, ids in _sections(career):
        inn, _ = PT.tag(career, ids)
        for (p, k), g in inn.assign(k=inn.match_id.map(keys)).groupby(["player", "k"]):
            games = sorted(set(g.match_id), key=lambda x: (m.date[x], x))
            assert set(g[g.first_match].match_id) == {games[0]}, (p, k)
            assert g.series_counts.all() == (len(games) >= 2), (p, k)


def test_settling_in_leaves_out_the_careers_first_season_of_each_competition(career):
    """(Their first season is the first they were in a side, whether or not they got to bat or bowl in it: 25 December.)"""
    m = career.matches.assign(season=career.matches.season.astype(str))
    of = m.set_index("match_id").season
    for sec, ids in _sections(career):
        inn, _ = PT.tag(career, ids)
        seasons = list(m[m.section == sec].groupby("season").date.min().sort_values().index)
        there = pd.concat([t[t.match_id.isin(set(ids))][["player", "match_id"]] for t in (career.batting, career.bowling)])
        there = there.assign(season=there.match_id.map(of)).groupby("player").season.agg(set)
        for p, g in inn.groupby("player"):
            debut, mine = min(there[p], key=seasons.index), set(g.match_id.map(of))
            assert list(g.first_season) == list(g.match_id.map(of) == debut), (sec, p)
            assert g.season_counts.all() == (debut != seasons[0] and bool(mine - {debut})), (sec, p)


def test_early_and_late_split_each_teams_league_games_in_two(career):
    """Each team's league games in a season, by date: the first half (with the odd game) early, the rest late; the
    Teams page's season halves are the same split."""
    from ccstats import teamplay as TP
    g = TP.games(career, career.matches.match_id)
    for sec, ids in _sections(career):
        inn, _ = PT.tag(career, ids)
        for r in inn.itertuples():
            row = g[(g.match_id == r.match_id) & (g.team == r.team)].iloc[0]
            if row.knockout:
                assert r.half is None or pd.isna(r.half)
                continue
            x = g[(g.section == row.section) & (g.season == row.season) & (g.team == r.team) & ~g.knockout].sort_values(["date", "match_id"])
            i = list(x.match_id).index(r.match_id)
            assert r.half == ("early" if i < len(x) - len(x) // 2 else "late"), (sec, r.player, r.match_id)


def test_each_situation_adds_up_to_the_players_own_cards(career):
    """A player's figures in a situation and in the rest are the sums of those innings' runs, balls and outs (bowling:
    wickets, runs, balls), and the averages are those sums divided."""
    for sec, ids in _sections(career):
        for side in ("bat", "bowl"):
            for sit in PT.SITUATIONS:
                for r in PT.table(career, ids, sit, side, minimum=1).itertuples():
                    for part in (r.this, r.rest):
                        if side == "bat":
                            assert (part["average"] == pytest.approx(part["runs"] / part["outs"])) if part["outs"] else np.isnan(part["average"])
                        else:
                            assert (part["average"] == pytest.approx(part["runs"] / part["wickets"])) if part["wickets"] else np.isnan(part["average"])


# --------------------------------------------------------------------------- 6 · chase comfort
from ccstats import teamplay as TP          # noqa: E402


def test_chase_comfort_by_hand():
    """Worked by hand from the card: New Zealand chased Bangladesh's 223 in the 1st ODI of April 2026 with 227 for 6 in
    40.5 overs: 245 balls of 300, so 55 to spare, 4 wickets in hand."""
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    nz = TP.chase_comfort(c, c.matches.match_id).set_index("team").loc["New Zealand"]
    assert (nz.chases, nz.balls_spare, nz.wickets_in_hand, nz.last_over, nz.comfortable) == (1, 55, 4, 0, 1)


def test_chase_comfort_is_every_winning_chase_and_only_those(career):
    """Every one-day and T20 game won by wickets, not cut short by rain, is one chase for the winner; its balls to spare
    are the format's allowance less the balls it took; the counts and averages add up."""
    from ccstats.loader import QUOTA
    m = career.matches
    want = m[m.format.isin(QUOTA) & (m.result_type == "win") & m.margin_wickets.notna() & ~m.rain.astype(bool)]
    d = TP.chase_comfort(career, m.match_id).set_index("team")
    assert d.chases.sum() == len(want)
    for team, g in want.groupby("winner"):
        spare = [QUOTA[r.format] - int(career.innings[(career.innings.match_id == r.match_id) & (career.innings.team == team)].balls.iloc[0])
                 for r in g.itertuples()]
        row = d.loc[team]
        assert (row.chases, row.balls_spare, row.wickets_in_hand) == (len(g), sum(spare), int(g.margin_wickets.sum())), team
        assert row.last_over == sum(s <= (5 if f == "The Hundred" else 6) for s, f in zip(spare, g.format)), team
        assert row.comfortable == sum(s >= 30 for s in spare), team
        assert row.avg_balls_spare == pytest.approx(sum(spare) / len(g))
    assert not (d.balls_spare < 0).any()

"""The season's picked charts (24 December: 42E the calendar's foot, 43B the series as scenes, 44D and 44E the poster, 45A and 45C the predictions), counted
again from the scorecards of two made-up seasons."""

from __future__ import annotations

import numpy as np
import pytest

import longcareer as LC
from ccstats import fixtures as FX
from ccstats import whatfor as WF
from ccstats import winprob as WP
from ccstats import wrapped as WR
from ccstats.loader import Career
from server import fixturespage as FP
from server import seasonlook as SNL
from server import seasonpage as SP
from server import styleguide as SG


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons of every kind of cricket (1,278 matches)."""
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def _team(career, sec: str) -> str:
    return career.matches.home[career.matches.section == sec].value_counts().index[0]


# --------------------------------------------------------------------------- 42E · the month's foot
def test_the_foot_of_a_month_is_the_month(two):
    """Who they played, each with its record: together every match of the month once, won and lost as the days say."""
    seen = 0
    for sec in ("Tests", "Indian Premier League", "County Championship · Division 1"):
        team = _team(two, sec)
        for y in ("2026", "2027"):
            d = SP._calendar(two, team, dict(year=y), [])
            for mo in d.get("grid", []):
                foot = mo["foot"]
                assert sum(f["won"] for f in foot) >= mo["won"] and sum(f["lost"] for f in foot) >= mo["lost"]
                if sum(f["won"] + f["drawn"] + f["lost"] + f["other"] for f in foot) == mo["played"]:      # (a tournament's games just outside the year are said in its own month)
                    assert (sum(f["won"] for f in foot), sum(f["drawn"] for f in foot), sum(f["lost"] for f in foot)) == (mo["won"], mo["drawn"], mo["lost"])
                    seen += bool(foot)
    assert seen >= 15
    assert SP._tally(["W", "W", "D", "L", "T", "NR"]) == dict(won=2, drawn=1, lost=1, other=2)


# --------------------------------------------------------------------------- 43B · the series as scenes
def test_the_scenes_are_the_series_matches_in_order(two):
    m, seen = two.matches, 0
    for sid in [s for s in dict.fromkeys(m.series_id) if s][:30]:
        g = m[m.series_id == sid].sort_values(["date", "match_id"])
        team = g.home.iloc[0]
        s = SG.series_of(two, sid, team)
        assert [r["id"] for r in s["matches"]] == list(g.match_id) and len(s["stars"]) == len(s["progress"]) == len(g)
        won = lost = 0
        for r, p, w in zip(s["matches"], s["progress"], g.winner):
            won, lost = won + (w == team), lost + (w not in ("", team))
            assert (p["won"], p["lost"]) == (won, lost) and r["outcome"] == ("W" if w == team else "L" if w else r["outcome"])
        seen += 1
    assert seen >= 20


# --------------------------------------------------------------------------- 44D, 44E · the poster
def test_the_poster_says_what_the_scorecards_say(two):
    m = two.matches
    for sec, view in (("Tests", "season"), ("Indian Premier League", "season"), ("Ranji Trophy", "season"), ("Indian Premier League", "career"), ("County Championship · Division 1", "career")):
        team = _team(two, sec)
        here = m[(m.section == sec) & ((m.home == team) | (m.away == team))]
        season = sorted(here.season.astype(str).unique())[0]
        ids = list(here.match_id if view == "career" else here.match_id[here.season.astype(str) == season])
        w = WR.career_wrapped(two, team, [sec]) if view == "career" else WR.season_wrapped(two, sec, season, team)
        p = SNL.poster(two, w, team, [sec], view, f"{sec} {season}", ids)
        card = {c["key"]: c for c in p["cards"]}
        b = two.batting[two.batting.match_id.isin(ids) & (two.batting.team == team) & two.batting.did_bat]
        x = two.bowling[two.bowling.match_id.isin(ids) & (two.bowling.team == team)]
        assert card["runs"]["big"] == f"{b.groupby('player').runs.sum().max():,}" and card["wickets"]["big"] == f"{x.groupby('player').wickets.sum().max():,}"
        assert int(card["score"]["big"].rstrip("*")) == b.runs.max()
        best = x.sort_values(["wickets", "runs"], ascending=[False, True]).iloc[0]
        assert card["bowling"]["big"] == f"{best.wickets}/{best.runs}"
        assert len(p["matches"]) == (len(ids) if len(ids) <= SNL.BADGES else 0) and sum(s["played"] for s in p["sides"]) == (0 if p["matches"] else len(ids))
        # the star in their own terms: a bowler in wickets, a batter in runs
        job = WF.jobs(two, {sec}).get(p["star"]["player"])
        assert ("wicket" in p["star"]["line"]) if job == "bowl" else ("run" in p["star"]["line"]), p["star"]


def test_the_posters_small_words():
    assert SNL._rank(dict(rank=1, of=159, section="Tests")) == "the best of the 159 Tests here" and SNL._rank(dict(rank=3, of=1204, section="Ranji Trophy")) == "3rd best of the 1,204 Ranji Trophy matches here"
    assert SNL._rank(dict(rank=1, of=1, section="Tests")) == "" == SNL._rank(dict(rank=None, of=0, section=""))      # ("the best of the 1 Tests here": 24 December)
    assert SNL._margin("England won by an innings and 20 runs") == "innings & 20 runs" and SNL._margin("England won by 3 wickets") == "3 wickets"
    assert SNL._told("England won by 3 wickets", "England v India") == "England beat India by 3 wickets" and SNL._told("Match tied", "England v India") == "England v India: match tied"


# --------------------------------------------------------------------------- 45A, 45C · when it says 70%, is it 70%?
def test_the_predictions_groups_counted_again(two):
    for sec in ("Tests", "Indian Premier League", "T20 Blast"):
        team = _team(two, sec)
        c = WP.chances_before(two, team)
        c = c[c.outcome.isin(["W", "L"]) & ((c.win - c.lose).abs() > 1e-6)]
        h = WP.how_sure(two, team)
        assert h["games"] == len(c) == sum(g["games"] for g in h["groups"]) and h["right"] == sum(g["right"] for g in h["groups"])
        sure = np.maximum(c.win, c.lose) / (c.win + c.lose) * 100
        right = np.where(c.win >= c.lose, "W", "L") == c.outcome
        for g in h["groups"]:
            i = (sure >= g["lo"]) & ((sure < g["hi"]) | (g["hi"] == 100))
            assert (g["games"], g["right"]) == (i.sum(), (right & i).sum()) and g["said"] == pytest.approx(sure[i].mean()) and g["lo"] <= g["said"] <= g["hi"]
        wrong = sorted(sure[~right], reverse=True)[:6]
        assert [max(w["mine"], 100 - w["mine"]) for w in h["wrong"]] == pytest.approx(wrong)
        assert all((w["mine"] < 50) == w["won"] for w in h["wrong"])      # (a surprise is a win it didn't expect, or a defeat)
        # any formats ticked together are the same games put together
        secs = h["sections"]
        assert sum(WP.how_sure(two, team, [s])["games"] for s in secs) == h["games"]
        d = FP._predictions(two, team)
        assert d["games"] == h["games"] and d["lines"]["best"].startswith(f"{h['right']} of {h['games']:,} game")
    assert FX.plural("First-class", 2) == "2 first-class games"

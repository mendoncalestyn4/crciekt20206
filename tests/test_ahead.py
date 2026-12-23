"""Every projection counts the matches still to come in the schedule (the owner, 23 December: "All the projection and stuff uses data of the
matches I have in store for the year aswell"): the matches themselves, what a player brings to each of them, and each countdown, goal and
chance that goes by them, counted again by hand."""

from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from ccstats import ahead as AH  # noqa: E402
from ccstats import extras as E  # noqa: E402
from ccstats import fixtures as FX  # noqa: E402
from ccstats import goals as GL  # noqa: E402
from ccstats import landmarks as LM  # noqa: E402
from ccstats import odds as OD  # noqa: E402
from ccstats import planning as PLN  # noqa: E402
from ccstats import races as RA  # noqa: E402
from ccstats import seasonal as SN  # noqa: E402
from ccstats import winprob as WP  # noqa: E402
from ccstats.loader import Career  # noqa: E402

FIXTURES = sorted((HERE / "fixtures").glob("*.txt"))
IPL = "Indian Premier League"


@pytest.fixture(scope="module")
def career():
    return Career.build("ahead", [(f.name, f.read_bytes()) for f in FIXTURES])


@pytest.fixture(scope="module")
def league():
    """The demo league of two seasons, the second one stopped a third of the way through."""
    from ccstats.demo_league import generate
    whole = Career.build("league", [(n, t.encode() if isinstance(t, str) else t) for n, t in generate((2026, 2027))])
    m = whole.matches
    days = sorted(m[m.season == "2027"].date.unique())
    cut = days[len(days) // 3]
    part = Career.build("part", [], existing={s: t for s, t in whole.texts.items() if s in set(m[m.date < cut].source)})
    return whole, part


# --------------------------------------------------------------------------- the matches to come
def test_the_matches_to_come_are_the_ones_in_the_schedule(career):
    """A series of three (one of them played already isn't in it), a tournament of five matches as five, soonest first, each named as a landmark
    names it, in the competition it counts in; another side's never mixed in."""
    team = "England"
    sched = (FX.make_series(team, "Australia", "ODI", 3, "away", "2031-03") + FX.make_series(team, "India", "Test", 2, "home", "2031-01")
             + FX.make_series(team, "Sri Lanka", "T20I", 1, "home", "2031-02") + FX.make_tournament(team, "T20 World Cup 2031", "T20I", "2031-06", games=5)
             + FX.make_series("India", "Pakistan", "Test", 4, "home", "2031-01"))
    ups = AH.schedules(career, sched)
    up = ups[team]
    assert list(up.section) == ["Tests"] * 2 + ["T20Is"] + ["ODIs"] * 3 + ["T20Is"] * 5
    assert list(up.said) == ["around the 1st Test v India", "around the 2nd Test v India", "around the T20I v Sri Lanka", "around the 1st ODI v Australia",
                             "around the 2nd ODI v Australia", "around the 3rd ODI v Australia"] + ["in the T20 World Cup"] * 5
    assert up.when.is_monotonic_increasing and set(up.year) == {2031} and list(up.venue[:6]) == ["home", "home", "home", "away", "away", "away"]
    # (India's own four, and the rest of the ODI series their scorecards say is still being played)
    assert list(ups["India"].opponent[ups["India"].section == "Tests"]) == ["Pakistan"] * 4 and set(ups["India"].opponent) == {"Pakistan", "West Indies"}
    assert AH.schedules(career, []) == {} and AH.schedules(career, None) == {}
    # what's been played already isn't still to come: England v Pakistan, three Tests in August 2026
    done = AH.schedules(career, FX.make_series(team, "Pakistan", "Test", 3, "home", "2026-08"))[team]
    assert not len(done)


def test_a_league_game_counts_in_its_own_competition(career, league):
    """A county's or a franchise's match in the schedule belongs to the competition those two last met in, or to the one of its name."""
    whole, part = league
    team = sorted(set(part.matches.home))[0]
    others = sorted(set(part.matches.home) - {team})
    up = AH.schedules(part, FX.make_series(team, others[0], "T20", 1, "home", "2027-05") + FX.make_tournament(team, "IPL 2027", "T20", "2027-05", games=20))[team]
    assert set(up.section) == {IPL}
    m = career.matches
    for fmt in ("First-class", "List A", "T20"):
        for t in sorted(set(m[m.format == fmt].home))[:6]:
            mine = m[(m.format == fmt) & ((m.home == t) | (m.away == t))].sort_values(["date", "match_id"])
            last = mine.iloc[-1]
            opp = last.away if last.home == t else last.home
            got = AH.schedules(career, FX.make_series(t, opp, fmt, 1, "home", "2031-05"))[t]
            assert list(got.section) == [last.section], (t, opp, fmt)


def test_how_many_are_left(league):
    """The schedule's own for the season being played; with none there, as many as last season."""
    whole, part = league
    m = part.matches
    team = sorted(set(m.home))[0]
    of = lambda s: m[(m.season == s) & ((m.home == team) | (m.away == team)) & (m.section == IPL)]   # noqa: E731
    a = AH.left(part, {}, team, IPL)
    assert (a["by"], a["played"], a["n"]) == ("last season", len(of("2027")), len(of("2026")) - len(of("2027")))
    other = sorted(set(m.home))[1]
    sched = FX.make_series(team, other, "T20", 2, "home", f"{of('2027').date.max() + pd.Timedelta(days=80):%Y-%m}")
    b = AH.left(part, AH.schedules(part, sched), team, IPL)
    assert (b["by"], b["n"], b["played"]) == ("schedule", 2, len(of("2027"))) and list(b["rows"].opponent) == [other] * 2
    # next year's matches aren't this season's
    c = AH.left(part, AH.schedules(part, FX.make_series(team, other, "T20", 2, "home", "2029-04")), team, IPL)
    assert c["by"] == "last season"
    assert AH.to_come("schedule", 1) == "1 match still to come in your schedule" and AH.to_come("last season", 4).startswith("4 more matches if it's as many as last season")


# --------------------------------------------------------------------------- what a player brings to each
def by_hand(career, section, team, player, kind):
    """What to expect of a player in a match they play, and how often they're picked, one match at a time."""
    m = career.matches[career.matches.section == section].sort_values(["date", "match_id"])
    cur = sorted(m.season.unique())[-1]
    games = [r for r in m.itertuples() if team in (r.home, r.away)]
    first = next(i for i, r in enumerate(games) if r.season == cur)
    now, before = games[first:], games[max(0, first - AH.PAST):first]

    def brought(r, t, p):
        b = career.batting[(career.batting.match_id == r.match_id) & (career.batting.team == t) & (career.batting.player == p)]
        w = career.bowling[(career.bowling.match_id == r.match_id) & (career.bowling.team == t) & (career.bowling.player == p) & (career.bowling.balls > 0)]
        if b.empty:
            return None
        return float(b.position.median()), dict(
            runs=b.runs.sum(), bat=int(b.did_bat.astype(bool).sum()), outs=int(b.out.astype(bool).sum()), hundreds=int((b.runs >= 100).sum()),
            wickets=w.wickets.sum(), bowl=len(w), given=w.runs.sum(), fivefors=int((w.wickets >= 5).sum()))[kind]
    mine = [x for x in (brought(r, team, player) for r in now) if x]
    old = [x for x in (brought(r, team, player) for r in before) if x]
    place = round(float(np.median([p for p, _ in mine])))
    # the usual for that place in the order: everybody who has batted there in this competition, every season
    every = [brought(r, t, p) for r in m.itertuples() for t in (r.home, r.away)
             for p in career.batting[(career.batting.match_id == r.match_id) & (career.batting.team == t)].player.unique()]
    there = [v for p, v in every if round(p) == place]
    usual = sum(there) / len(there)
    own = (sum(v for _, v in old) + AH.PLACE * usual) / (len(old) + AH.PLACE)
    each = (sum(v for _, v in mine) + AH.OWN * own) / (len(mine) + AH.OWN)
    return each, (len(mine) + 0.5) / (len(now) + 1)


@pytest.mark.parametrize("section", ["Tests", "ODIs", IPL])
def test_what_a_player_brings_to_a_match(career, section):
    d = AH.rates(career, section)
    assert len(d) and set(AH.KINDS) <= set(d.columns)
    pick = pd.concat([d.nlargest(1, "runs"), d.nlargest(1, "wickets"), d.sample(1, random_state=3)])
    for r in pick.itertuples():
        for kind in ("runs", "wickets", "outs") if r.Index != pick.index[0] else AH.KINDS:
            each, picked = by_hand(career, section, r.team, r.player, kind)
            assert getattr(r, f"{kind}_in") == pytest.approx(each), (r.player, kind)
            assert r.picked == pytest.approx(picked) and getattr(r, f"{kind}_each") == pytest.approx(each * picked)
        assert r.matches_each == pytest.approx(r.picked)


def test_the_match_a_number_is_reached_in():
    up = pd.DataFrame(dict(section=["ODIs", "Tests", "Tests", "ODIs"], said=list("abcd"), when=pd.NaT))
    r, k = AH.reach(up, dict(ODIs=30.0, Tests=50.0), 80)
    assert r.said == "b" and k == 2                       # 30, then 80: there exactly
    r, k = AH.reach(up, dict(ODIs=30.0, Tests=50.0), 81)
    assert r.said == "c" and k == 3
    r, k = AH.reach(up, dict(ODIs=30.0, Tests=50.0), 200)   # 160 from the four scheduled, 40 a match: one more
    assert r is None and k == 5
    assert AH.reach(up, dict(ODIs=0.0), 10) == (None, None)
    assert AH.when_said(None) == "" and AH.when_said(dict(said="", day=pd.NaT, games=5, of=4)) == "after the 4 matches scheduled"
    assert AH.when_said(dict(said="", day=pd.NaT, games=5, of=1)) == "after the one match scheduled"
    assert AH.when_said(dict(said="around the 2nd Test v India", day=pd.Timestamp("2039-07-09"), games=2, of=4)) == "around the 2nd Test v India (Jul 2039)"


# --------------------------------------------------------------------------- the season's projections
def test_on_course_for_is_so_far_plus_the_matches_to_come(league):
    whole, part = league
    team = sorted(set(part.matches.home))[0]
    other = sorted(set(part.matches.home))[1]
    soon = lambda c: f"{c.matches.date.max() + pd.Timedelta(days=80):%Y-%m}"   # noqa: E731
    ups = AH.schedules(part, FX.make_series(team, other, "T20", 3, "home", soon(part)))
    p = E.on_pace(part, IPL, ups=ups)
    each = AH.rates(part, IPL).set_index(["player", "team"])
    assert set(p[p.team == team].left) == {3} and set(p[p.team == team].by) == {"schedule"} and set(p[p.team != team].by) == {"last season"}
    for r in p.itertuples():
        assert r.projected == round(r.so_far + r.left * each.loc[(r.player, r.team), f"{r.what}_each"])
        assert r.so_far == each.loc[(r.player, r.team), r.what]
    # a season that looks over goes on when the schedule says so
    assert E.on_pace(whole, IPL).empty
    more = FX.make_series(team, other, "T20", 2, "home", soon(whole))
    q = E.on_pace(whole, IPL, ups=AH.schedules(whole, more))
    assert set(q.team) == {team} and set(q.left) == {2}


def test_a_seasons_record_so_far_and_what_is_to_come(career):
    """My record: each match by its chance, a tournament's matches with no opponent yet at the side's usual in the format."""
    team = "England"
    sched = FX.make_series(team, "India", "ODI", 2, "home", "2028-06") + FX.make_tournament(team, "ODI World Cup 2028", "ODI", "2028-10", games=4)
    t = FX.tracked(career, sched, (team,))
    d = PLN.coming(career, t, team, "ODI")
    outs = [o for o in PLN.team_games(career, team, "ODI").outcome if o != "NR"][-PLN.USUAL:]
    w, x = outs.count("W") / len(outs) * 100, outs.count("T") / len(outs) * 50
    assert list(d.opponent) == ["India", "India", "", "", "", ""] and list(d.known) == [True] * 2 + [False] * 4
    assert d.win.iloc[-1] == pytest.approx(w + x) and np.allclose(d.win + d.draw + d.lose, 100)
    ids = FX.format_ids(career, team, "ODI")
    assert d.win.iloc[0] == pytest.approx(WP.predict(career, ids, team, "India", "home")["win"])
    pr = PLN.projection(career, t, team, pd.Timestamp("2028-04-01"), pd.Timestamp("2029-04-01"))
    assert pr["left"] == 2 and pr["unknown"] == 4 and pr["exp_won"] == pytest.approx(pr["now"]["W"] + d.win.sum() / 100)
    assert pr["by_format"]["ODI"]["left"] == 6


# --------------------------------------------------------------------------- landmarks, milestones, races
def test_the_next_landmark_says_which_match(career):
    from server import insightspage as IP
    team = IP.insights_page(career, dict(tab="Next landmark", section="ODIs"), [])["landmarks"][0]["team"]
    sched = FX.make_series(team, "Nepal", "ODI", 12, "home", "2031-01")
    ups = AH.schedules(career, sched)
    d = IP.insights_page(career, dict(tab="Next landmark", section="ODIs"), [team], sched)
    rows = [r for r in d["landmarks"] if r["team"] == team]
    assert rows and all(r["when"] for r in rows) and all(not r["when"] for r in d["landmarks"] if r["team"] != team)
    for r in rows:
        each = AH.each_match(career, team, r["player"], ["ODIs"], "runs")["ODIs"]
        k = math.ceil(round(r["need"] / each, 6)) if each else 999          # (somebody who hasn't played there this season)
        up = ups[team][ups[team].section == "ODIs"]
        assert r["when"] == (f"{up.said.iloc[k - 1]} ({up.when.iloc[k - 1]:%b %Y})" if k <= len(up) else f"after the {len(up)} matches scheduled")
    plain = IP.insights_page(career, dict(tab="Next landmark", section="ODIs"), [team], [])
    assert all(r["when"] == "" for r in plain["landmarks"]) and "your schedule" not in plain["is_"] and "your schedule" in d["is_"]


def test_about_how_many_innings(career):
    """An innings' worth of a player: their match's worth over the innings they bat in one, over the competitions ticked together."""
    ids = career.matches[career.matches.section.isin(["ODIs", "Tests"])].match_id
    d = LM.next_landmarks(career, ids, "runs")
    a, b = (AH.rates(career, s).set_index("player") for s in ("ODIs", "Tests"))
    done = 0
    for r in d.head(12).itertuples():
        parts = [x.loc[r.player] for x in (a, b) if r.player in x.index]
        if not parts:
            continue
        rate = sum(p.runs_in * p.app for p in parts) / sum(p.bat_in * p.app for p in parts)
        assert r.inns == math.ceil(round(r.need / rate, 9)), r.player
        done += 1
    assert done >= 5


def test_a_race_by_what_to_expect_of_each(career):
    for sec in ("Tests", "ODIs", IPL):
        ids = career.matches[career.matches.section == sec].match_id
        rates = AH.rates(career, sec).set_index(["player", "team"])
        for r in RA.races(career, ids, "").itertuples():
            for x in r.runners:
                assert x["when"] == ""
                if (x["player"], x["team"]) in rates.index:
                    each = rates.loc[(x["player"], x["team"]), f"{r.what}_each"]
                    assert x["games"] == math.ceil(round(x["need"] / each, 6))


# --------------------------------------------------------------------------- goals
def track(career, sched, team):
    return FX.tracked(career, sched, (team,))


def test_a_players_goal_with_the_matches_left(career):
    """J Root's runs: so far, and in which match of the schedule they get there; one year's goal only by that year's matches."""
    team, p = "England", "J Root"
    m = career.matches
    tests = m[m.format == "Test"].match_id
    now = int(career.batting[career.batting.match_id.isin(tests) & (career.batting.player == p)].runs.sum())
    t = track(career, FX.make_series(team, "India", "Test", 5, "home", "2031-06"), team)
    each = AH.each_match(career, team, p, ["Tests"], "runs")["Tests"]
    assert each > 0
    g = dict(kind="player", team=team, player=p, format="Test", what="runs", target=now + round(each * 2.5))
    got = FX.goal_progress(career, t, g)
    assert got["status"] == "on course" and got["text"] == f"{now:,} of {g['target']:,} runs; on course to get there around the 3rd Test v India (Jun 2031)"
    far = FX.goal_progress(career, t, dict(g, target=now + 5000))
    assert far["status"] == "under way" and f"about {round(now + 5 * each):,} with the 5 Tests left in your schedule" in far["text"]
    year = FX.goal_progress(career, t, dict(g, target=round(each * 9), year="2031"))
    assert year["status"] == "at risk" and year["text"] == f"0 of {round(each * 9):,} runs in 2031; on course for about {round(5 * each):,} with the 5 Tests left in your schedule in 2031"
    assert FX.goal_progress(career, t, dict(g, target=100000, year="2026"))["status"] == "missed"          # (that year is over)
    assert FX.goal_progress(career, t, dict(g, target=1))["status"] == "achieved"
    assert FX.goal_progress(career, None, g)["status"] == "under way"                                        # (nothing scheduled: only what's been played)


def test_a_number_of_wins_by_each_matchs_chance(career):
    team = "England"
    sched = FX.make_series(team, "India", "ODI", 3, "away", "2031-02") + FX.make_series(team, "Nepal", "ODI", 2, "home", "2031-05")
    t = track(career, sched, team)
    ids = FX.format_ids(career, team, "ODI")
    want = 3 * WP.predict(career, ids, team, "India", "away")["win"] / 100 + 2 * WP.predict(career, ids, team, "Nepal", "home")["win"] / 100
    g = FX.goal_progress(career, t, dict(kind="wins", team=team, format="ODI", target=4, year="2031"))
    assert g["text"] == f"0 of 4 ODI wins in 2031; on course for about {want:.0f}: needs 4 from the 5 ODIs left in your schedule in 2031"
    assert g["status"] == ("on course" if want >= 3.5 else "at risk")
    g = FX.goal_progress(career, t, dict(kind="wins", team=team, format="ODI", target=9, year="2031"))
    assert g["status"] == "at risk" and g["text"].endswith("the 5 ODIs left in your schedule in 2031 are not enough to get there")


def ways(ps):
    """Every way matches with these (win, draw, lose) chances could go: (results, its chance)."""
    for x in itertools.product("WDL", repeat=len(ps)):
        yield x, math.prod(p["WDL".index(k)] for k, p in zip(x, ps))


def test_team_goals_by_every_way_the_matches_could_go(career):
    """Unbeaten at home, ahead of a rival, a run of wins, an away series: each counted again over every way the matches left could go."""
    team, y = "England", 2030
    sched = (FX.make_series(team, "India", "Test", 3, "home", "2030-06") + FX.make_series(team, "Sri Lanka", "Test", 2, "away", "2030-11")
             + FX.make_series(team, "India", "Test", 1, "away", "2031-02") + FX.make_series(team, "India", "Test", 5, "home", "2031-07"))
    t = track(career, sched, team)
    ids = FX.format_ids(career, team, "Test")
    ch = lambda o, v: tuple(WP.predict(career, ids, team, o, v)[k] / 100 for k in ("win", "draw", "lose"))   # noqa: E731
    home, away, one = ch("India", "home"), ch("Sri Lanka", "away"), ch("India", "away")
    pc = lambda v: GL._pc(v * 100)   # noqa: E731
    sea = dict(team=team, format="Test", season=str(y))
    g = FX.goal_progress(career, t, dict(sea, kind="home"))
    want = sum(p for x, p in ways([home] * 3) if "L" not in x)
    assert g["status"] == "to come" and g["text"] == f"No home games yet; 3 home Tests left in your schedule: chance of staying unbeaten {pc(want)}."
    g = FX.goal_progress(career, t, dict(sea, kind="rival", opponent="India"))
    want = sum(p for x, p in ways([home] * 3 + [one]) if x.count("W") > x.count("L"))
    assert g["text"] == f"Not played India yet; 4 Tests left in your schedule: chance of finishing ahead {pc(want)}." and g["done"] == pytest.approx(want)
    g = FX.goal_progress(career, t, dict(sea, kind="streak", target=2))
    want = sum(p for x, p in ways([home] * 3 + [away] * 2 + [one]) if "WW" in "".join(x))
    assert g["text"].endswith(f"6 Tests left in your schedule: chance of 2 in a row {pc(want)}.")
    g = FX.goal_progress(career, t, dict(sea, kind="away"))
    want = sum(p for x, p in ways([away] * 2) if x.count("W") > x.count("L"))
    assert g["text"] == f"Chance of winning one {pc(want)}: Sri Lanka in Nov 2030 ({pc(want)})." and g["status"] == "to come"


def test_a_run_going_on_counts():
    ps = [0.6, 0.3, 0.8]
    for need in (1, 2, 3, 4):
        for now in range(need):
            want = 0.0
            for x in itertools.product((1, 0), repeat=3):
                run, ok = now, False
                for w in x:
                    run = run + 1 if w else 0
                    ok |= run >= need
                want += ok * math.prod(p if w else 1 - p for w, p in zip(x, ps))
            assert GL._run_chance(ps, need, now) == pytest.approx(want * 100)
    assert GL._at_least(0, 0.4) == 100 and GL._at_least(1, 0.4) == pytest.approx(100 * (1 - math.exp(-0.4)))
    assert GL._at_least(2, 1.5) == pytest.approx(100 * (1 - math.exp(-1.5) * 2.5))


def test_a_players_season_goals_with_the_matches_left(career):
    """Hundreds, an average, the top run-scorer: what to expect of them in the matches the side has left that season."""
    team = "England"
    m = career.matches
    last = m[(m.format == "Test") & ((m.home == team) | (m.away == team))].sort_values("date").iloc[-1]
    y = SN.april_year(m.date.max())
    d = AH.rates(career, "Tests")
    p = d[d.team == team].nlargest(1, "runs").iloc[0]
    sched = FX.make_series(team, "India", "Test", 4, "home", f"{pd.Timestamp(year=y + 1, month=2, day=1):%Y-%m}")
    t = track(career, sched, team)
    up = AH.rows(career, t, team)
    assert len(up) == 4 and last.format == "Test"
    ids = GL._ids(career, "Test", y)
    b = career.batting[career.batting.match_id.isin(ids) & (career.batting.player == p.player) & career.batting.did_bat]
    n100 = int((b.runs >= 100).sum())
    g = FX.goal_progress(career, t, dict(kind="hauls", team=team, player=p.player, format="Test", season=str(y), what="hundreds", target=n100 + 2))
    assert g["text"] == (f"{n100} hundred{'s' if n100 != 1 else ''} of {n100 + 2} so far; 4 Tests left in your schedule: chance of getting there "
                         f"{GL._pc(GL._at_least(2, 4 * p.hundreds_each))}.")
    if len(b):
        end = (b.runs.sum() + 4 * p.runs_each) / (b.out.astype(bool).sum() + 4 * p.outs_each)
        g = FX.goal_progress(career, t, dict(kind="average", team=team, player=p.player, format="Test", season=str(y), what="batting", target=round(end) - 1))
        assert f"on course to finish on about {end:.1f} with the 4 Tests left in your schedule" in g["text"] and g["status"] == "on course"


def test_the_top_scorer_goal_looks_at_where_everybody_would_finish(league):
    _, part = league
    final = E.on_pace(part, IPL, 1).query("what == 'runs'").set_index("player").projected
    tot = part.batting[part.batting.match_id.isin(part.matches[part.matches.season == "2027"].match_id)].groupby("player").runs.sum()
    best = final.idxmax()
    t = track(part, [], sorted(set(part.matches.home))[0])
    for p in [best, tot.idxmax(), final.index[4]]:
        g = FX.goal_progress(part, t, dict(kind="topscorer", team="x", player=p, section=IPL, season="2027", what="runs"))
        assert f"on course for about {final[p]:,.0f} if their sides play as many as last season" in g["text"], g
        rest = final.drop(p)
        assert f"{rest[rest == rest.max()].index.max()} about {rest.max():,.0f}" in g["text"]
        assert g["status"] == ("on course" if final[p] >= rest.max() else "at risk")


# --------------------------------------------------------------------------- the title race and the WTC race
def test_the_title_race_plays_out_your_schedule_first(league):
    _, part = league
    sides = sorted(set(part.matches.home))
    team, others = sides[0], sides[1:]
    assert OD._fixtures_left(["A", "B", "C", "D"], dict(A=1, B=1, C=1, D=1), 3, {}, [("A", "B"), ("A", "B"), ("A", "C")])[:2] == [("A", "B"), ("A", "B")]
    fx = OD._fixtures_left(["A", "B", "C", "D"], dict(A=1, B=1, C=1, D=1), 3, {}, [("A", "B"), ("A", "B"), ("A", "C")])
    assert all(sum(t in f for f in fx) == 2 for t in "ABCD")                       # (never more games than the season has)
    soon = f"{part.matches.date.max() + pd.Timedelta(days=80):%Y-%m}"
    sched = [x for o in others[:4] for x in FX.make_series(team, o, "T20", 1, "home", soon)]
    known = AH.known_games(part, AH.schedules(part, sched), IPL, "2027")
    assert sorted(known) == sorted(tuple(sorted((team, o))) for o in others[:4])
    r = OD.season_odds(part, IPL, "2027", known=known)
    assert r["state"] == "open" and all(sum(v) == pytest.approx(100) for v in r["finish"].values())
    top4 = r["table"].set_index("team").playoffs
    assert all(sum(r["finish"][t][:4]) == pytest.approx(top4[t]) for t in top4.index)
    # the knockouts and a place in the top so many, as goals: the same chances
    t = track(part, sched, team)
    g = FX.goal_progress(part, t, dict(kind="top", team=team, section=IPL, season="2027", n=0))
    assert g["text"].endswith(f"chance of the knockouts {GL._pc(top4[team])}.") and g["done"] == pytest.approx(top4[team] / 100)
    g = FX.goal_progress(part, t, dict(kind="top", team=team, section=IPL, season="2027", n=2))
    assert g["text"].endswith(f"chance of finishing in the top 2 {GL._pc(sum(r['finish'][team][:2]))}.")
    # a game in both sides' schedules is one game
    both = AH.schedules(part, sched + FX.make_series(others[0], team, "T20", 1, "away", soon))
    assert len(AH.known_games(part, both, IPL, "2027")) == 4
    # only the season being played has games to come: not the one before it, and none of next year's
    assert AH.known_games(part, both, IPL, "2026") == []
    assert AH.known_games(part, AH.schedules(part, FX.make_series(team, others[0], "T20", 1, "home", "2028-04")), IPL, "2027") == []


def test_the_title_race_page_says_whose_games_it_counts(league):
    from server import comppage as CP
    _, part = league
    sides = sorted(set(part.matches.home))
    team = sides[0]
    soon = f"{part.matches.date.max() + pd.Timedelta(days=80):%Y-%m}"
    q = dict(event=IPL, season="2027", tab="Title race")
    sched = FX.make_series(team, sides[1], "T20", 1, "home", soon) + FX.make_series(team, sides[2], "T20", 1, "away", soon)
    with_, without = CP.page(part, q, [team], sched), CP.page(part, q, [team], [])
    for d in (with_, without):
        assert d["race"]["missing"] == {}, d["race"]["missing"]
    assert "2 games left are in your schedule and are played out against the sides it names" in with_["race"]["race"]["note"]
    assert "add yours in Fixtures" in without["race"]["race"]["note"]
    # a season long over has no games left, whatever is scheduled now (found on the owner's save: IPL 2030 with five of 2039's in it)
    old = CP.page(part, dict(q, season="2026"), [team], sched)["race"]["race"]["note"]
    assert "in your schedule" not in old and "the ones that really followed" in old


def test_a_past_days_odds_know_the_fixtures_that_followed(league):
    """As it stood on a day: the games that followed were on the fixture list already (their results weren't known), so every side's games left are the
    ones it really played."""
    whole, _ = league
    m = whole.matches[(whole.matches.season == "2026") & ~whole.matches.knockout].sort_values("date")
    day = sorted(m.date.unique())[len(m.date.unique()) // 2]
    later = m[m.date >= day]
    r = OD.season_odds(whole, IPL, "2026", before=pd.Timestamp(day), sims=200)["table"].set_index("team")
    for t in r.index:
        assert r.left[t] == int(((later.home == t) | (later.away == t)).sum())


def test_the_wtc_race_counts_what_your_results_do_to_the_others(career):
    """Every way three Tests could go, one by one: the points each side ends with, the percentages, and whether India are in the top two."""
    team = "India"
    sched = FX.make_series(team, "England", "Test", 2, "home", "2026-12") + FX.make_series(team, "Pakistan", "Test", 1, "away", "2027-01")
    t = track(career, sched, team)
    r = FX.wtc_race(career, t, team)
    table = SN.wtc_table(career, r["cycle"]).set_index("team")
    ids = FX.format_ids(career, team, "Test")
    games = [("England", "home")] * 2 + [("Pakistan", "away")]
    ps = [tuple(WP.predict(career, ids, team, o, v)[k] / 100 for k in ("win", "draw", "lose")) for o, v in games]
    got = {x: (int(table.points.get(x, 0)), int(table.played.get(x, 0))) for x in set(table.index) | {team, "England", "Pakistan"}}
    chance, by_wins = 0.0, {}
    for x, p in ways(ps):
        pts = {k: list(v) for k, v in got.items()}
        for (o, _), k in zip(games, x):
            pts[team][0] += dict(W=12, D=4, L=0)[k]
            pts[o][0] += dict(W=0, D=4, L=12)[k]
            pts[team][1] += 1
            pts[o][1] += 1
        pct = {k: (a / (12 * n) * 100 if n else 0.0) for k, (a, n) in pts.items()}
        ok = pct[team] > sorted((v for k, v in pct.items() if k != team), reverse=True)[1]
        chance += p * ok
        if "D" not in x:
            by_wins.setdefault(x.count("W"), []).append(ok)
    assert r["remaining"] == 3 and r["chance"] == pytest.approx(chance * 100)
    assert r["need"] == next((k for k in sorted(by_wins) if all(by_wins[k])), None)


def test_the_wtc_goal_is_reached_only_when_the_final_is():
    """Found on the owner's save (23 December): "reach the final" was ticked off with the cycle still going, because no Tests of theirs were left
    in it. Now: on course while the others still play, reached when they're in the final (or the cycle ends with them in the top two)."""
    from fakecareer import Book

    def book():
        b = Book()
        for k, (h, a, w) in enumerate([("England", "India", "England"), ("Australia", "India", "Australia"), ("Pakistan", "England", "England")]):
            b.match(f"t{k}", f"2030-0{k + 1}-10", h, a, competition="Test", winner=w, series=f"s{k}", no=1, length=1)
            b.inns(f"t{k}", 1, h, a, [("P1", 100, 100, True)]).inns(f"t{k}", 2, a, h, [("Q1", 50, 100, True)])
        return b
    goal = dict(kind="wtc", team="England")
    c = book().career()
    g = FX.goal_progress(c, FX.track(c, []), goal)
    assert g["status"] == "on course" and "none of your Tests left in your schedule for the 2029–31 cycle (to May 2031)" in g["text"]
    assert FX.goal_progress(c, FX.track(c, []), dict(goal, team="India"))["status"] == "at risk"
    b = book().match("f", "2031-06-08", "England", "Australia", competition="World Test Championship", stage="Final", winner="Australia", neutral=True)
    c = b.inns("f", 1, "England", "Australia", [("P1", 10, 10, True)]).inns("f", 2, "Australia", "England", [("Q1", 50, 100, True)]).career()
    assert FX.goal_progress(c, FX.track(c, []), goal) == dict(done=1.0, status="achieved", text="Played the 2029–31 final.")
    g = FX.goal_progress(c, FX.track(c, []), dict(goal, team="India"))
    assert g["status"] == "missed" and g["text"] == "Not in the 2029–31 final: England v Australia."


def test_a_player_no_longer_in_the_side_promises_nothing():
    """A goal for somebody who hasn't played this season says so instead of carrying their old numbers on."""
    from fakecareer import Book
    b = Book()
    for k, (y, who) in enumerate([(2029, "Old"), (2029, "Old"), (2030, "New"), (2030, "New")]):
        b.match(f"t{k}", f"{y}-0{k + 1}-10", "England", "India", winner="England")
        b.inns(f"t{k}", 1, "England", "India", [(who, 100, 100, True), ("P2", 40, 60, True)]).inns(f"t{k}", 2, "India", "England", [("Q1", 50, 100, True)])
    c = b.career()
    t = FX.track(c, FX.make_series("England", "India", "Test", 2, "home", "2031-06"))
    goal = dict(kind="player", team="England", format="Test", what="runs", target=300)
    g = FX.goal_progress(c, t, dict(goal, player="Old"))
    assert g == dict(done=pytest.approx(2 / 3), status="at risk", text="200 of 300 runs; not in England's Test side this season, so nothing to count on from the "
                                                                        "2 matches left in your schedule")
    g = FX.goal_progress(c, t, dict(goal, player="New"))
    assert g["status"] == "on course" and g["text"].endswith("around the 2nd Test v India (Jun 2031)")


def test_seasons_in_a_line():
    """Fourteen seasons one after the other are a span, not a list over two lines; the competitions stand in the agreed order."""
    from ccstats import tables as TB
    assert TB.spans(range(2026, 2040)) == "2026–39" and TB.spans(["2027", "2030"]) == "2027, 2030" and TB.spans(["2027/28", "2030/31"]) == "2027/28, 2030/31"
    assert TB.spans([2026, 2027, 2028, 2030, 2031]) == "2026–28, 2030, 2031" and TB.spans(["2026", "2026/27", "2027", "2028"]) == "2026/27, 2026–28"

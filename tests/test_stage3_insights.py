"""Stage 3, Insights (your answers 7 and 14 of 13 November): every number the page shows equals the current site's for
the same career (the same engine sums, views/insights.py), and each is counted again here a second way, straight from
the scorecards: the board and the bands from the first innings, home advantage from the results, season by season from
the innings, innings by innings, the first-innings lead, breakouts from each season's own tables, the chase calculator's
similar games, and the new score to aim for against every side (the same targets as Opponent preview; in multi-day
cricket the totals that won, drew and lost). Odd addresses never break it, and there's no fielding."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from ccstats import aim as AIM
from ccstats import demo_league as DL
from ccstats import insights as I
from ccstats import teamplay as TP
from ccstats import winprob as WP
from ccstats.loader import Career
from ccstats.stats import Scope, as_word, counted, kind_of, player_tables
from server import insightspage as IP
from server.teampage import choices
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def league():
    files = DL.generate((2026, 2027, 2028))
    c = Career.build("Demo", [(n, t.encode() if isinstance(t, str) else t) for n, t in files])
    c.count_fielding = False
    return c


def page(c, **q):
    return IP.insights_page(c, {k: str(v) for k, v in q.items()}, ["India"])


def first_innings_by_hand(c, ids):
    """Each finished, rain-free match's first innings and whether that side won, from the innings and the results."""
    m = c.matches[c.matches.match_id.isin(set(ids)) & (c.matches.result_type != "no result")]
    if "rain" in m:
        m = m[~m.rain.astype(bool)]
    out = []
    for r in m.itertuples():
        inn = c.innings[(c.innings.match_id == r.match_id) & (c.innings.innings_no == 1)]
        if inn.empty:
            continue
        t = inn.iloc[0]
        out.append((int(t.runs), r.winner == t.team, r.winner not in ("", t.team), r.result_type == "draw"))
    return out


def test_tabs_competitions_in_order_and_together(career):
    d = page(career)
    order = [x["section"] for x in choices(career)]
    assert d["tabs"] == IP.TABS and d["options"] == order and d["section"] == order[0]
    # several asked for are counted together, in the agreed order (the owner's rule of 23 December); only what plans one match is one
    # competition at a time, and the page says why
    for tab in IP.TABS:
        d = page(career, tab=tab, section="T20Is|ODIs")
        if tab in IP.ONE_ONLY:
            assert d["ticked"] == ["T20Is"] and d["one_only"].startswith("One competition at a time"), tab
        elif tab == "Month by month":
            assert "ticked" in d and "section" not in d
        elif tab in ("Innings by innings", "First-innings lead"):      # (multi-day cricket only)
            assert not set(d["ticked"]) & {"ODIs", "T20Is"}, tab
        elif tab == "Series momentum":
            assert set(d["ticked"]) <= {"ODIs", "T20Is"}
        else:
            assert d["section"] == "ODIs|T20Is" and d["ticked"] == ["ODIs", "T20Is"] and not d["one_only"], tab
    d = page(career, tab="Innings by innings")
    multi = [s for s in order if kind_of(career.matches[career.matches.section == s]) == "multi"]
    assert d["options"] == multi and d["section"] == multi[0]


@pytest.mark.parametrize("sec", ["ODIs", "T20Is", "Indian Premier League", "Tests"])
def test_total_enough_counted_again(career, sec):
    ids = career.matches[career.matches.section == sec].match_id
    rows = first_innings_by_hand(career, ids)
    for score in (0, 150, 250, 316, 2000):
        d = page(career, section=sec, score=score)
        score = min(score, 1500)
        hi = [r for r in rows if r[0] >= score]
        lo = [r for r in rows if r[0] < score]
        won_hi, won_lo = sum(r[1] for r in hi), sum(r[1] for r in lo)
        assert d["score"] == score
        want = f"{won_hi / len(hi) * 100:.0f}%" if hi else "–"
        assert d["board"]["line"] == (f"{want} won with {score:,} or more ({won_hi} of {len(hi)})" if hi else f"Nobody has made {score:,} or more batting first yet")
        assert d["board"]["pct"] == want
        assert d["board"]["res"].startswith(f"With less than {score:,}: won {won_lo} of {len(lo)}" if lo else f"Nobody has made less than {score:,}")
    # the bands: every first innings in one band, its wins counted again (and the old site's own sums, equal)
    d = page(career, section=sec)
    size = d["bands"]["size"]
    table, size_old = I.total_enough(career, ids)
    assert size == size_old == {"t20": 10, "one": 20, "multi": 50}[kind_of(career.matches[career.matches.section == sec])]
    assert len(d["bands"]["rows"]) == len(table)
    for bar in d["bands"]["rows"]:
        lo_ = int(bar["label"].split("–")[0])
        x = [r for r in rows if lo_ <= r[0] < lo_ + size]
        assert bar["text"] == f"{sum(r[1] for r in x) / len(x) * 100:.0f}% · won {sum(r[1] for r in x)} of {len(x)}"
    # highest band at the top
    lows = [int(b["label"].split("–")[0]) for b in d["bands"]["rows"]]
    assert lows == sorted(lows, reverse=True)
    # the default score is the middle first-innings score, as on the current site
    assert d["default"] == int(np.median([r[0] for r in rows]))


def test_score_chances_and_good_side_equal_the_current_site(career):
    ids = career.matches[career.matches.section == "ODIs"].match_id
    for team in ("Every team", "India", "England"):
        d = page(career, section="ODIs", score=280, team=team)
        sc = TP.score_chances(career, ids, 280, "" if team == "Every team" else team)
        for side, key in zip(d["sides"], ("batting_first", "bowling_first")):
            r = sc[key]
            if not r["played"]:
                assert side["none"]
            else:
                assert side["value"] == (f"{r['win_pct']:.0f}%" if r["decided"] else "–")
                assert f"Won {r['won']} of {r['decided']}" in side["note"]
    # the default team is yours when you play here
    assert page(career, section="ODIs")["team"] == "India"
    pbs = I.par_by_strength(career, ids)
    d = page(career, section="ODIs")
    assert [r[0] for r in d["strong"]["rows"]] == list(pbs.band)


def test_score_to_aim_equals_opponent_preview_and_its_own_fit(career, league):
    """Every opponent's targets equal Opponent preview's (the same sums), and putting the even total back into the fit
    gives a 50% chance and the 70% total 70% (counted the other way round)."""
    for c, sec, me in ((career, "T20Is", "India"), (career, "ODIs", "India"), (league, None, None)):
        if sec is None:
            sec = next(s for s in c.matches.section.unique() if kind_of(c.matches[c.matches.section == s]) != "multi")
            m = c.matches[c.matches.section == sec]
            me = sorted(set(m.home) | set(m.away))[0]
        d = page(c, tab="Score to aim for", section=sec, team=me)
        assert d["team"] == me and d["kind"] == "limited"
        ids = list(c.matches[c.matches.section == sec].match_id)
        a = AIM.aim_table(c, sec, me)
        length = AIM.LENGTH.get(c.matches[c.matches.section == sec].format.mode().iloc[0], "t20")
        fit = AIM.model(c, length)
        for r in a["rows"]:
            pv = AIM.score_to_aim(c, ids, me, r["opp"])
            for v in a["venues"]:
                assert (r[v]["even"], r[v]["seventy"]) == (pv["venues"][v]["even"], pv["venues"][v]["seventy"])
                t = AIM.targets(fit, sec, me, r["opp"], v)
                st = fit["st"][sec]
                bowl, bat = st["bowl"].get(me, (0.0, 0))[0], st["bat"].get(r["opp"], (0.0, 0))[0]
                side = 1 if v == "home" else -1 if v == "away" else 0
                for total, want in ((t["even"], 0.5), (t["seventy"], 0.7)):
                    z = (total - bowl - bat + side * st["home"] - st["usual"]) / fit["sd"]
                    p = 1 / (1 + math.exp(-(fit["w"][0] * z + fit["w"][1 + fit["secs"][sec]])))
                    assert p == pytest.approx(want, abs=1e-9)
        # the table on the page: one row per opponent, each venue's two totals (said once where playing at home is worth nothing: every place has the same two)
        assert len(d["aim"]["rows"]) == len(a["rows"])
        same = len(a["venues"]) > 1 and all(r[v][k] == r[a["venues"][0]][k] for r in a["rows"] for v in a["venues"] for k in ("even", "seventy"))
        shown = a["venues"][:1] if same else a["venues"]
        assert d["aim"]["cols"][1:1 + 2 * len(shown)] == (["Even game", "70% chance"] if same else [f"{v.capitalize()} {w}" for v in shown for w in ("even", "70%")])
        assert ("the same at home, away and on neutral grounds" in d["aim"]["note"]) == same
        for row, r in zip(d["aim"]["rows"], a["rows"]):
            assert row[0] == r["opp"]
            got = [str(x).rstrip("†") for x in row[1:1 + 2 * len(shown)]]
            assert got == [str(r[v][k]) for v in shown for k in ("even", "seventy")]
            assert row[-2:] == [r["met"], "few games" if r["few"] else ""]


def test_score_to_aim_multi_day_counted_again(career):
    """In Tests: each opponent's typical first-innings totals in wins, draws and defeats, from the innings."""
    m = career.matches[career.matches.section == "Tests"]
    for me in sorted(set(m.home) | set(m.away)):
        d = page(career, tab="Score to aim for", section="Tests", team=me)
        assert d["kind"] == "multi"
        rows = d["aim"]["rows"] if d.get("aim") else []
        want = {}
        for r in m.itertuples():
            if me not in (r.home, r.away) or r.result_type == "no result":
                continue
            opp = r.away if r.home == me else r.home
            venue = "neutral" if r.neutral else "home" if r.home == me else "away"
            inn = career.innings[(career.innings.match_id == r.match_id) & (career.innings.team == me) & (career.innings.team_innings == 1)]
            if inn.empty:
                continue
            res = "won" if r.winner == me else "lost" if r.winner == opp else "drawn" if r.result_type == "draw" else "tied"
            want.setdefault((opp, venue), {}).setdefault(res, []).append(int(inn.iloc[0].runs))
        words = {"home": f"{me} at home", "away": f"{me} away", "neutral": "Neutral ground"}
        got = {(r[0], r[1]): r for r in rows}
        assert len(got) == len(want)
        for (opp, venue), res in want.items():
            row = got[(opp, words[venue])]
            for i, k in enumerate(("won", "drawn", "lost")):
                xs = res.get(k, [])
                assert row[2 + i] == (f"{int(round(float(np.median(xs))))} ({len(xs)})" if xs else "–")
            assert row[5] == sum(len(x) for x in res.values())


def test_bat_first_and_strength_for_the_team_picked(career):
    d = page(career, tab="Score to aim for", section="ODIs", team="India")
    bf = d["bat_first"]
    g = TP.games(career, career.matches[career.matches.section == "ODIs"].match_id)
    t = g[g.team == "India"]
    assert bf["first"]["played"] == int(t.batted_first.sum()) and bf["chase"]["played"] == int((~t.batted_first).sum())
    assert bf["first"]["won"] == int(((t.outcome == "W") & t.batted_first).sum())
    assert all(k in bf for k in ("is_", "best", "for_"))
    s = d["strength"]
    assert s and {r["opp"] for r in s["rows"]} <= set(career.matches.home) | set(career.matches.away)
    assert all(r["gap"] == r["them"] - r["me"] for r in s["rows"])


@pytest.mark.parametrize("sec", ["ODIs", "T20Is"])
def test_chase_calculator_counted_again(career, sec):
    """The chance is the win model's own (the same one the match pages draw), and the real chases beside it are counted here from the scorecards: every full
    2nd innings that stood that many down, needing within a fifth (or 5 runs) of the same."""
    from ccstats import winmodel as WM
    m = career.matches[(career.matches.section == sec) & ~career.matches.rain & career.matches.winner.ne("")]
    kind = kind_of(career.matches[career.matches.section == sec])
    tot = career.innings[career.innings.match_id.isin(m.match_id)].set_index(["match_id", "innings_no"])
    falls = career.fow[(career.fow.innings_no == 2) & career.fow.match_id.isin(m.match_id)]

    def real(need, down):
        lo, hi = max(1, math.ceil(min(need * 0.8, need - 5))), int(max(need * 1.2, need + 5))
        n = won = 0
        for r in m.itertuples():
            f = falls[(falls.match_id == r.match_id) & (falls.wicket == down)].score
            if (r.match_id, 2) not in tot.index or (down and f.empty):
                continue
            to_get = tot.runs[(r.match_id, 1)] + 1 - (int(f.iloc[0]) if down else 0)
            if lo <= to_get <= hi:
                n, won = n + 1, won + (r.winner == tot.team[(r.match_id, 2)])
        return n, won
    for target, now, down in ((181, 60, 3), (300, 150, 5), (250, 80, 0), (150, 139, 9)):
        d = page(career, tab="Chase calculator", section=sec, target=target, now=now, down=down)
        win = WM.chase(career, sec, kind, target, now, down)
        assert [k["v"] for k in d["kpis"]] == [f"{win:.0f}%", f"{100 - win:.0f}%"] or abs(win % 1 - 0.5) < 1e-6
        assert f"Needing {target - now} with {counted(10 - down, 'wicket')} left, chasing {target}." in d["line"]
        assert [r[0] for r in d["table"]["rows"]] == [f"{w} down" for w in sorted({max(0, down - 1), down, min(9, down + 1)})]
        for row in d["table"]["rows"]:
            w = int(row[0].split()[0])
            n, won = real(target - now, w)
            assert row[1] == f"{WM.chase(career, sec, kind, target, now, w):.0f}%" and row[2] == (f"{won} of {n}" if n else "–"), (sec, target, now, w)
        n, won = real(target - now, down)
        assert ("real" in d["line"]) == (n >= 5) and (n < 5 or f"In the {n:,} real" in d["line"])
    assert page(career, tab="Chase calculator", section=sec, target=100, now=100, down=2)["won"]
    d = page(career, tab="Chase calculator", section=sec)
    assert (d["target"], d["now"], d["down"]) == ({**IP.CHASE_DEFAULTS}[kind] + (3,))


def test_a_match_page_and_the_calculator_say_the_same_chance(career):
    """One chance for one spot: a chase as it stood at a wicket has the match page's figure (but for what that match itself taught)."""
    from ccstats import winmodel as WM
    for sec in ("ODIs", "T20Is"):
        kind = kind_of(career.matches[career.matches.section == sec])
        d = WM.model(career)["points"]
        d = d[(d.section == sec) & (d.innings_no == 2) & (d.wickets < 10) & ~d.rain & (d.lead <= 0)]
        gap = [abs(WM.chase(career, sec, kind, int(1 - x.before), int(x.score), int(x.wickets)) - x.win) for x in d.itertuples()]
        assert len(gap) > 30 and np.mean(gap) < 3.0 and max(gap) < 12.0, (sec, np.mean(gap), max(gap))      # (one of only seven to fourteen matches here)


def test_chase_calculator_over_several_days_is_the_chase_with_the_time_left(career):
    from ccstats import timeleft as TL
    d = page(career, tab="Chase calculator", section="Tests", target=250, now=80, down=3)
    c = TL.chase(TL.model(career, "Tests"), 170, 3, d["chase"]["left"])
    assert [k["k"] for k in d["kpis"]] == ["Chasers win", "Draw", "Defenders win"] or len(d["kpis"]) >= 3
    assert d["kpis"][0]["v"] == f"{c['win']:.0f}%" and d["chase"] and "table" not in d


def test_home_advantage_counted_again(career):
    d = page(career, tab="Home advantage")
    order = [x["section"] for x in choices(career)]
    assert d["home"]["rows"][0]["label"].startswith("All together (") and d["home"]["rows"][0]["section"] == ""
    every = career.matches[~career.matches.neutral.astype(bool) & career.matches.result_type.isin(["win", "draw"])]         # (a tie is neither won nor lost)
    assert d["home"]["rows"][0]["home_text"] == f"{int((every.winner == every.home).sum())} of {len(every)}"
    rows = d["home"]["rows"][1:]
    secs = [r["section"] for r in rows]
    assert secs == [s for s in order if s in set(secs)]
    one = page(career, tab="Home advantage", section=secs[0])["home"]["rows"]
    assert [r["section"] for r in one] == [secs[0]] and one[0] == rows[0]       # (one picked: only that one, the same figures)
    for r in rows:
        g = career.matches[(career.matches.section == r["section"]) & ~career.matches.neutral.astype(bool)
                           & career.matches.result_type.isin(["win", "draw"])]
        hw, aw = int((g.winner == g.home).sum()), int((g.winner == g.away).sum())
        assert r["label"] == f"{r['section']} ({len(g)})"
        assert r["home"] == pytest.approx(hw / len(g) * 100, abs=0.05) and r["away"] == pytest.approx(aw / len(g) * 100, abs=0.05)
        assert r["home"] + r["away"] + r["other"] == pytest.approx(100, abs=0.1)


@pytest.mark.parametrize("which", ["career", "league"])
def test_season_by_season_counted_again(career, league, which):
    c = career if which == "career" else league
    for sec in c.matches.section.unique():
        d = page(c, tab="Season by season", section=sec)
        charts = {x["id"]: x for x in d["charts"]}
        assert list(charts) == [m[1] for m in IP.SEASON_MEASURES]
        for p in charts["runs_per_wicket"]["points"]:
            ids = c.matches[(c.matches.section == sec) & (c.matches.season.astype(str) == p["season"])].match_id
            inn = c.innings[c.innings.match_id.isin(ids)]
            assert p["v"] == pytest.approx(inn.runs.sum() / inn.wickets.sum(), abs=0.0051)   # sent to 2 decimals (a half rounds up)
        for p in charts["sixes_per_match"]["points"]:
            ids = c.matches[(c.matches.section == sec) & (c.matches.season.astype(str) == p["season"])].match_id
            b = c.batting[c.batting.match_id.isin(ids) & c.batting.did_bat]
            assert p["v"] == pytest.approx(b.sixes.sum() / len(ids), abs=0.0051) and p["matches"] == len(ids)


def test_breakouts_counted_again(league):
    sec = league.matches.section.iloc[0]
    seasons = sorted(map(str, league.matches[league.matches.section == sec].season.unique()))
    d = page(league, tab="Breakout players", section=sec, season=seasons[-1], min=3)
    assert d["earlier"] and d["season"] == seasons[-1]
    bats = d["parts"][0]
    assert bats.get("rows"), "the made-up league has improved batters"
    real = {str(s): s for s in league.matches.season.unique()}
    for bar in bats["rows"][:3]:
        p = bar["label"]
        now = player_tables(league, Scope(sections=[sec], seasons=[real[seasons[-1]]]))[0].set_index("player").loc[p]
        before_r = before_i = 0.0
        for s in seasons[:-1]:
            b = player_tables(league, Scope(sections=[sec], seasons=[real[s]]))[0].set_index("player")
            if p in b.index:
                before_r += b.loc[p].runs_above_average
                before_i += b.loc[p].innings
        jump = now.runs_above_average / now.innings - before_r / before_i
        assert bar["value"] == pytest.approx(jump, abs=0.01)
    # the first season has nothing before it
    d = page(league, tab="Breakout players", section=sec, season=seasons[0])
    assert d["first"] and not d["earlier"]


def test_innings_by_innings_counted_again(career):
    d = page(career, tab="Innings by innings", section="Tests")
    ids = career.matches[career.matches.section == "Tests"].match_id
    for i, bar in enumerate(d["innings"]["rows"]):
        inn = career.innings[career.innings.match_id.isin(ids) & (career.innings.innings_no == i + 1)]
        assert bar["value"] == pytest.approx(inn.runs.sum() / max(inn.wickets.sum(), 1), abs=0.005)
    fl = WP.first_innings_lead(career, ids)
    assert [r[0] for r in d["lead"]["rows"]] == list(fl[fl.matches > 0].band)
    fo = TP.follow_on_and_declarations(career, ids)
    assert (d.get("follow") is None) == fo.empty


@pytest.mark.parametrize("q", [dict(tab="junk"), dict(section="No such cup"), dict(score="abc"), dict(score="-40"),
                               dict(score="1e9"), dict(tab="Chase calculator", target="-5", now="x", down="99"),
                               dict(tab="Breakout players", season="1999", min="7"), dict(tab="Score to aim for", team="Nobody"),
                               dict(tab="Innings by innings", section="T20Is"), dict(tab="Is this total enough?", team="Nobody", season="x")])
def test_odd_addresses_never_break_it(career, q):
    d = page(career, **q)
    assert d["tab"] in IP.TABS and json.dumps(d)
    if "score" in q:
        assert 0 <= d["score"] <= 1500
    if q.get("tab") == "Chase calculator":
        assert 1 <= d["target"] <= 1000 and 0 <= d["now"] <= 1000 and 0 <= d["down"] <= 9


def test_no_fielding_and_empty_career():
    empty = Career.build("Empty", [])
    d = IP.insights_page(empty, {}, [])
    assert d["none"] and d["choices"] == []


def test_no_fielding_words(career):
    for tab in IP.TABS:
        # ("catch up", as in a side behind having to bat twice to catch up, isn't fielding: found on the owner's save)
        text = json.dumps(page(career, tab=tab)).lower().replace("catch up", "")
        # (a batter can be out caught: a way out, on the bowler's plan, isn't a fielder's figure)
        assert not any(w in text for w in ("catch", *(() if tab == "A player up close" else ("caught",)), "stumping", "run-out credit")), tab


def test_batting_first_line_matches_its_chart(career):
    """Found in the stage 3 screenshots: the chart said "won 60%" (21 of 35 played, two drawn) and the line under it
    "64% won" (draws left out). Both now count out of the games played, as the Teams page does."""
    for sec in ("Tests", "ODIs"):
        for team in sorted(set(career.matches[career.matches.section == sec].home))[:4]:
            bf = page(career, tab="Score to aim for", section=sec, team=team).get("bat_first")
            if not bf:
                continue
            for key, word in (("first", "batting first"), ("chase", "batting second" if bf["multi"] else "chasing")):
                r = bf[key]
                if r["played"] and word in bf["best"]:
                    n = r["won"] + r["lost"] + r["drawn"]
                    assert f"{r['won']} of {n}" in bf["best"] and (bf["best"].startswith(("too few", "only")) or "level" in bf["best"] or f"({r['won'] / n * 100:.0f}%)" in bf["best"]), (team, bf["best"], r)

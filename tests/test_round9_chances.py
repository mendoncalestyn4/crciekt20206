"""Round 9, found by drawing the prediction chart (23 December): the chance before a match was too sure of itself, a
drawn tour match made the next one "100% a draw", and one first-class game was "right 100%". Each fix's own tests, and
checks for the whole kind: no chance before a match may know anything that came after it, and form, head to head and home
ground may never make the chances worse than the team ratings alone."""

from __future__ import annotations

import copy
import math
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import rankings as R
from ccstats import teamplay as TP
from ccstats import winprob as WP
from ccstats.loader import Career
from ccstats.records import by_played
from fakecareer import Book


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons of every kind of cricket (1,278 matches)."""
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def upto(career, day) -> SimpleNamespace:
    """The career as it was at the end of that day: nothing later in any of its tables."""
    m = career.matches[career.matches.date <= pd.Timestamp(day)]
    ids = set(m.match_id)
    out = SimpleNamespace(name=career.name, matches=m.reset_index(drop=True), count_fielding=False,
                          times={k: v for k, v in (getattr(career, "times", None) or {}).items() if k in set(m.source)})
    for t in ("innings", "batting", "bowling", "fielding", "fow"):
        d = getattr(career, t)
        setattr(out, t, d[d.match_id.isin(ids)].reset_index(drop=True))
    for k, v in vars(career).items():
        if not hasattr(out, k) and not k.startswith("_"):
            setattr(out, k, copy.copy(v))
    return out


def loss(p, won) -> float:
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    won = np.asarray(won, dtype=float)
    return float(-(won * np.log(p) + (1 - won) * np.log(1 - p)).mean())


# --------------------------------------------------------------------------- how often a match is drawn
def _tour(n_drawn: int, n_won: int, start="2026-01-01", section="Tour Match", fmt="First-class", book=None):
    b = book or Book()
    day = pd.Timestamp(start)
    for k in range(n_drawn + n_won):
        d = str((day + pd.Timedelta(days=7 * k)).date())
        drawn = k < n_drawn
        b.match(f"{section}-{k}", d, "A", "B", section=section, fmt=fmt, level="Tour", winner="" if drawn else "A", result="draw" if drawn else "win")
    return b


def test_one_drawn_match_never_makes_the_next_a_certain_draw():
    """One tour match, drawn: the next was said to be "0% win, 100% draw, 0% defeat". Now the share starts from the usual
    for the format (itself starting from 1 in 10) and moves with what happens."""
    c = _tour(1, 0).career()
    ids = c.matches.match_id
    usual = (1 + 1) / (1 + 10)
    assert WP.draw_rate(c, ids) == pytest.approx((1 + 20 * usual) / 21)
    assert 0.15 < WP.draw_rate(c, ids) < 0.35
    got = WP.predict(c, ids, "A", "B", elevens=False)
    assert got["draw"] < 35 and got["win"] > 25 and got["win"] + got["draw"] + got["lose"] == pytest.approx(100)
    # plenty of matches: what has happened there decides, within a few points
    c = _tour(60, 140).career()
    assert abs(WP.draw_rate(c, c.matches.match_id) - 0.30) < 0.01
    assert WP.draw_rate(c, []) == 0.0


def test_the_usual_share_of_draws_is_the_formats_own_and_knows_nothing_later():
    b = _tour(1, 0)                                                         # one first-class tour match, drawn
    _tour(0, 50, start="2025-01-01", section="Ranji Trophy", book=b)         # fifty won before it, in the same format
    b.match("t20", "2025-06-01", "C", "D", section="T20 Blast", fmt="T20", winner="C")
    c = b.career()
    tour = c.matches[c.matches.section == "Tour Match"].match_id
    usual = (1 + 1) / (51 + 10)
    assert WP.draw_rate(c, tour) == pytest.approx((1 + 20 * usual) / 21)
    _tour(200, 0, start="2027-01-01", section="Ranji Trophy later", book=b)  # two hundred draws after it change nothing
    later = b.career()
    assert WP.draw_rate(later, tour) == pytest.approx(WP.draw_rate(c, tour))


# --------------------------------------------------------------------------- form, head to head, home ground
def _simulated(n: int, seed: int, form=0.0, met=0.0, ground=0.0, scale=1.0) -> pd.DataFrame:
    """Games whose results follow the ratings, and each nudge only as far as asked."""
    rng = np.random.default_rng(seed)
    g = pd.DataFrame(dict(date=pd.Timestamp("2026-01-01") + pd.to_timedelta(np.arange(n), unit="D"), gap=rng.normal(0, 120, n),
                          form=np.clip(rng.integers(-5, 6, n) * R.FORM_STEP, -R.FORM_CAP, R.FORM_CAP),
                          met=np.clip(rng.normal(0, 0.04, n), -R.MET_CAP, R.MET_CAP), ground=rng.choice([-R.GROUND_CAP, 0.0, R.GROUND_CAP], n)))
    p = np.clip(R.win_chance(g.gap, 0.0, scale) + form * g.form + met * g.met + ground * g.ground, 0.03, 0.97)
    return g.assign(won=(rng.random(n) < p).astype(float))


def test_a_nudge_counts_only_when_it_has_really_added_something():
    """Results that follow the ratings alone: each nudge ends near nothing (over 12 made-up careers, on average under a
    fifth of its full weight). Results that really follow one of them: that one is found, the others stay near nothing."""
    none = np.array([R._fit_trust(_simulated(3000, s), 1.0) for s in range(12)])
    assert (none.mean(axis=0) < 0.2).all(), none.mean(axis=0)
    home = np.array([R._fit_trust(_simulated(3000, s, ground=1.0), 1.0) for s in range(12)])
    assert home[:, 2].mean() > 0.6 and (home[:, :2].mean(axis=0) < 0.2).all(), home.mean(axis=0)
    form = np.array([R._fit_trust(_simulated(3000, s, form=1.0), 1.0) for s in range(12)])
    assert form[:, 0].mean() > 0.5 and (form[:, 1:].mean(axis=0) < 0.2).all(), form.mean(axis=0)


def test_few_games_count_no_nudge_and_the_step_says_why():
    b = Book()
    for k in range(30):
        b.match(f"g{k}", str((pd.Timestamp("2026-01-01") + pd.Timedelta(days=k)).date()), "A", "B", section="Lg", fmt="T20", level="Franchise", winner="A")
    c = b.career()
    t = R.nudge_trust(c, "Lg")
    assert t["basis"] == "few" and [t[k] for k in R.NUDGES] == [0, 0, 0]
    got = WP.predict(c, c.matches.match_id, "A", "B", "home", elevens=False)
    names = [s[0] for s in got["steps"]]
    assert names == ["Ratings", "Form", "Head to head", "Venue"]
    assert all(s[2] == 0 and "not counted yet: fewer than 100 games to learn from" in s[1] for s in got["steps"][1:]), got["steps"]
    # the ratings' chance is the whole chance, then
    assert got["win"] / (got["win"] + got["lose"]) * 100 == pytest.approx(got["steps"][0][2])


def test_a_step_said_not_to_count_moves_nothing(two):
    """A trust of 3% was said to be "not counted" and still moved the chance by a hair."""
    for sec in two.matches.section.unique():
        t = R.nudge_trust(two, sec)
        assert all(t[k] == 0 or t[k] >= R.TRUST_LEAST for k in R.NUDGES), (sec, t)


def test_what_a_step_says_matches_what_it_counted():
    assert "not counted: here it has told nothing" in R.trust_said(0.0) and "not counted yet" in R.trust_said(0.0, "few")
    assert "counted at 30% of its full weight" in R.trust_said(0.3)
    assert R.trust_said(1.0) == "" and R.trust_said(1.2) == ""


def test_the_past_games_behind_each_nudge_counted_again(two):
    """Last 5, past meetings and home wins before every game of a league, counted again game by game from the matches."""
    for sec in ("Indian Premier League", "Tests"):
        m = two.matches[two.matches.section == sec]
        order = list(dict.fromkeys(by_played(two, m[["match_id"]]).match_id))
        m = m.set_index("match_id").loc[order]
        got = R._nudge_games(two, sec)
        first = TP.games(two, m.index).drop_duplicates("match_id").set_index("match_id").team      # (the side its row speaks of)
        past, rows = [], []
        for mid, r in m.iterrows():
            if r.result_type == "no result":
                continue
            me = first[mid]
            them = r.away if r.home == me else r.home

            def last5(t):
                x = [p for p in past if t in (p.home, p.away)][-5:]
                return sum(p.winner == t for p in x)
            meetings = [p for p in past if {p.home, p.away} == {me, them} and (p.winner or (p.result_type == "draw" and sec == "Tests"))]
            grounds = [p for p in past if not p.neutral and (p.winner or (p.result_type == "draw" and sec == "Tests"))]
            if r.winner:
                form = np.clip((last5(me) - last5(them)) * 0.015, -0.06, 0.06)
                met = np.clip((sum(p.winner == me for p in meetings) / len(meetings) - 0.5) * 0.1, -0.05, 0.05) if len(meetings) >= 3 else 0.0
                at = 0 if r.neutral else 1 if me == r.home else -1
                ground = np.clip((sum(p.winner == p.home for p in grounds) / len(grounds) - 0.5) * 0.5, -0.06, 0.06) * at if grounds and at else 0.0
                rows.append((r.date, form, met, ground, float(r.winner == me)))
            past.append(r)
        want = pd.DataFrame(rows, columns=["date", "form", "met", "ground", "won"]).sort_values("date", kind="stable").reset_index(drop=True)
        assert len(got) == len(want) > 30
        for c in ("form", "met", "ground", "won"):
            assert np.allclose(got[c].to_numpy(float), want[c].to_numpy(float)), (sec, c, np.flatnonzero(~np.isclose(got[c].to_numpy(float), want[c].to_numpy(float)))[:5])


# --------------------------------------------------------------------------- the whole kind
def test_no_chance_before_a_match_knows_anything_that_came_after(two):
    """Every chance "as it stood before the match" is the same number when the career ends on that day (the ratings, the
    weighing, form, meetings, home ground, the share of draws): three teams, a national, a league and a domestic side."""
    day = "2027-07-01"
    cut = upto(two, day)
    for team in ("India", "Mumbai Indians", "Kestrel Vale"):
        whole, then = WP.chances_before(two, team), WP.chances_before(cut, team)
        whole = whole[whole.date <= pd.Timestamp(day)].reset_index(drop=True)
        assert len(then) == len(whole) > 15 and list(then.match_id) == list(whole.match_id)
        for c in ("win", "draw", "lose"):
            assert np.allclose(whole[c].to_numpy(float), then[c].to_numpy(float)), (team, c)
    for sec in ("Tests", "Indian Premier League", "Ranji Trophy"):
        assert R.nudge_trust(two, sec, before=day) == R.nudge_trust(upto(two, "2027-06-30"), sec), sec


def test_the_chances_are_never_worse_than_the_ratings_alone(two):
    """Form, head to head and home ground made the chances worse in every kind of cricket on the owner's career. Every
    side's chances before its matches, against the ratings' own: never worse by more than a hair."""
    n = 0
    for level in ("International", "Franchise", "Domestic"):
        secs = two.matches[two.matches.level == level].section.unique()
        teams = sorted(set(two.matches[two.matches.level == level].home))
        rows = []
        for team in teams:
            c = WP.chances_before(two, team)
            rows.append(c[c.outcome.isin(["W", "L"]) & c.section.isin(secs)].assign(team=team))
        c = pd.concat(rows, ignore_index=True)
        elo = {}
        for sec in secs:
            _, h = R.team_elo(two, sec)
            elo.update({(m_, t): b for m_, t, b in zip(h.match_id, h.team, h.before)})
        alone = [R.win_chance(elo[(x.match_id, x.team)], elo[(x.match_id, x.opponent)], R.chance_scale(two, x.section, before=x.date)["scale"]) for x in c.itertuples()]
        won = (c.outcome == "W").astype(float)
        full = loss(c.win / (c.win + c.lose), won)
        assert full <= loss(alone, won) + 0.003, (level, full, loss(alone, won))
        n += len(c)
    assert n > 1500


def test_the_steps_add_up_to_the_chance(two):
    """What the page lists (the ratings' chance, then each step's points) adds up to the chance of winning a game that isn't
    drawn, for sides at home, away and at a neutral ground."""
    seen = 0
    for sec, a, b in (("Tests", "India", "England"), ("Indian Premier League", "Mumbai Indians", "Chennai Super Kings"), ("Ranji Trophy", "Kaveri", "Gomti")):
        ids = two.matches[two.matches.section == sec].match_id
        for venue in ("home", "away", "neutral"):
            p = WP.predict(two, ids, a, b, venue, elevens=False)
            assert sum(s[2] for s in p["steps"]) == pytest.approx(100 * p["win"] / (p["win"] + p["lose"]), abs=1e-6), (sec, venue)
            assert p["win"] + p["draw"] + p["lose"] == pytest.approx(100)
            assert ([s[0] for s in p["steps"]][-1] == "Venue") == (venue != "neutral"), (sec, venue)
            seen += 1
    assert seen == 9


# --------------------------------------------------------------------------- the pages
def test_a_format_needs_games_to_be_named_the_best_predicted(monkeypatch):
    """One first-class game, right: "Most often right: First-class, right 100% of 1 game" (now said in the sentence beside the chart)."""
    from server import fixturespage as FP
    rows = [dict(format="Test", games=60, right=43, pct=71.7, sure=80.0, sure_n=20, upsets=17), dict(format="ODI", games=110, right=70, pct=63.6, sure=70.0, sure_n=30, upsets=40),
            dict(format="First-class", games=1, right=1, pct=100.0, sure=math.nan, sure_n=0, upsets=0)]
    total = dict(games=171, right=114, pct=66.7)
    monkeypatch.setattr(FP, "kept", lambda career, key, make: make())
    monkeypatch.setattr(FP.WP, "prediction_record", lambda career, team: dict(rows=rows, total=total))
    monkeypatch.setattr(FP.WP, "how_sure", lambda career, team, ticked=None: dict(sections=["Tests"], groups=[], wrong=[], games=0, right=0))
    monkeypatch.setattr(FP, "in_order", lambda matches, sections: list(sections))
    none = SimpleNamespace(matches=None)
    assert FP._predictions(none, "India")["summary"].endswith("most often in Tests, 72% of 60.")
    monkeypatch.setattr(FP.WP, "prediction_record", lambda career, team: dict(rows=rows[2:], total=dict(games=1, right=1, pct=100.0)))
    assert FP._predictions(none, "India")["summary"].endswith("most often in first-class games, 100% of 1."), "with nothing else, the format there is"


def test_no_weak_spot_is_said_when_every_stand_is_better_than_usual(two, monkeypatch):
    """"Weakest stand: the 3rd wicket, +4%" named a strength as the weak spot (now said on the team talk's board: 41D)."""
    from server import previewpage as PP
    ws = pd.DataFrame(dict(wicket=[1, 2, 3], stands=[9, 9, 9], average=[50.0, 60.0, 44.0], all=[40.0, 41.0, 42.0], vs=[25.0, 46.3, 4.8]))
    monkeypatch.setattr(PP.PV, "weak_spot", lambda career, ids, opp: ws)
    got = _part(PP, two, "talk")
    assert got["tell"] == "No soft spot: every stand is better than other sides', and the least strong is the 3rd wicket, +5%.", got["tell"]
    monkeypatch.setattr(PP.PV, "weak_spot", lambda career, ids, opp: ws.assign(vs=[25.0, 46.3, -12.0], average=[50.0, 60.0, 37.0]))
    got = _part(PP, two, "talk")
    assert got["worst"] == 3 and got["tell"] == "Their softest stand is the 3rd wicket, -12% on every team's here.", got["tell"]


def _part(PP, career, name: str) -> dict:
    ids = career.matches[career.matches.section == "ODIs"].match_id
    return PP.about_them(career, ids, "India", "England", "", {}, {})[name]


# --------------------------------------------------------------------------- the suggested eleven, and an eleven's worth
def test_an_eleven_is_worth_the_same_whatever_order_its_names_come_in(two):
    """Found on the owner's save: the same eleven, given in batting order and as last picked, was 0.07 points apart (two
    who bat in the same place were put in the order they were given in)."""
    from ccstats import worth as W
    rng = np.random.default_rng(5)
    for sec, team in (("ODIs", "India"), ("Ranji Trophy", "Kaveri"), ("Indian Premier League", "Punjab Kings")):
        bk, xi = W.book(two, sec), W.xis(two, sec, team, 1)[-1]
        first = W.eleven(bk, xi)
        for _ in range(20):
            again = W.eleven(bk, list(rng.permutation(xi)))
            assert again["strength"] == pytest.approx(first["strength"], abs=1e-9) and [r["player"] for r in again["rows"]] == [r["player"] for r in first["rows"]]


def test_the_suggested_eleven_is_never_weaker_than_the_last(two):
    """The old rule (everybody's plain record) suggested an eleven 3.4 points of chance worse than the last one, by the
    site's own numbers. Every side of every competition: the suggestion is the last eleven with changes that help, each
    from the side as it is now, and with none it is the last eleven."""
    from ccstats import matchplan as MP
    from ccstats import worth as W
    sides = 0
    for sec in two.matches.section.unique():
        m = two.matches[two.matches.section == sec]
        bk = W.book(two, sec)
        for team in sorted(set(m.home))[:6]:
            x = MP.suggested_xi(two, list(m.match_id), team)
            names, last = [r["player"] for r in x["xi"]], W.xis(two, sec, team, 1)[-1]
            assert len(set(names)) == 11 and [r["no"] for r in x["xi"]] == list(range(1, 12))
            ins, outs = {b for _, b in x["changes"]}, {a for a, _ in x["changes"]}
            assert (set(last) - outs) | ins == set(names) and not ins & set(last)
            assert ins <= set(MP.current_side(two, list(m.match_id), team).player)
            new, old = W.eleven(bk, names)["strength"], W.eleven(bk, last)["strength"]
            assert new > old if ins else new == pytest.approx(old), (sec, team, new, old)
            assert x["openers"] == names[:2] and all(r["role"].startswith("opener") for r in x["xi"][:2])
            assert {n["player"] for n in x["new_ball"]} <= set(names)
            sides += 1
    assert sides > 60


def test_a_suggestion_for_a_match_already_played_knows_nothing_later(two):
    """"How the plan went" says what the site would have suggested before that match: worked out from the career as it was."""
    from ccstats import asof
    from ccstats import matchplan as MP
    m = two.matches[(two.matches.section == "T20Is") & ((two.matches.home == "India") | (two.matches.away == "India"))].sort_values("date")
    r = m.iloc[-4]
    ids = list(two.matches[(two.matches.section == "T20Is") & (two.matches.date < r.date)].match_id)
    was = MP.suggested_xi(two, ids, "India", day=r.date)
    then = asof.before(two, r.date)
    assert then.matches.date.max() < r.date and set(then.batting.match_id) <= set(then.matches.match_id) and len(then.matches) > 500
    assert was == MP.suggested_xi(then, ids, "India")
    review = MP.plan_review(two, r.match_id, "India")
    said = next(p for p in review["points"] if p["what"] == "Suggested XI")
    assert said["said"] == ", ".join(x["player"] for x in was["xi"]) + "."

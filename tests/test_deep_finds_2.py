"""What the random clicks on hundreds of made-up careers found (design/deepcheck/finds.md, 66 to 76), each with a test of its own and one for its whole kind. The clicks themselves: tests/test_clicks.py."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ccstats import fixtures as FX
from ccstats import seasonal as SN
from ccstats import tables as TB
from ccstats import teamplay as TP
from fakecareer import Book
from server import analyticspage as AN
from server import insightspage as IN
from server import seasonpage as SEA
from server import storiespage as ST
from server import teampage as TPG
from server import tvtpage as TVT
from test_deep_finds import _cup

FAILED = ("couldn't be worked out", "couldn’t be worked out")


def _words(x):
    if isinstance(x, dict):
        for k, v in x.items():
            assert k != "look_missing", v
            yield from _words(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _words(v)
    elif isinstance(x, str):
        yield x


def _whole(got, at):
    """An answer that says everything it has to say: no "nan", nothing that couldn't be worked out."""
    for w in _words(got):
        assert not any(f in w for f in FAILED) and "nan" not in w.replace("–", " ").split() and "nan%" not in w and "(nan" not in w, (at, w)


def _every_tab(c, sec: str, team: str, season: str = ""):
    for path, tabs, ask in (("team", TPG.TABS, lambda t: TPG.page(c, sec, season, team, "", t)), ("stories", ST.TABS, lambda t: ST.stories_page(c, dict(tab=t, section=sec, season=season), [team])),
                            ("insights", IN.TABS, lambda t: IN.insights_page(c, dict(tab=t, section=sec, team=team, season=season), [team])),
                            ("analytics", AN.TABS, lambda t: AN.analytics_page(c, dict(tab=t, section=sec, team=team, season=season), [team]))):
        for t in tabs:
            _whole(ask(t), (path, t, sec, season))


# --------------------------------------------------------------------------- 71, 74, 75, 76 · competitions with next to nothing in them
def _hardly_begun(how: str):
    """A Test ruined by rain, as the only match: `how` far it got."""
    b = Book()
    b.match("m1", "2026-01-05", "A", "B", winner="", result="draw", rain=True)
    if how == "no wicket":            # one innings without a wicket: a stand, nobody out
        b.inns("m1", 1, "A", "B", [("A1", 40, 80, False), ("A2", 30, 70, False)]).bowl("m1", 1, "B", "A", [("B9", 90, 40, 0), ("B10", 60, 30, 0)])
    elif how == "nobody named":       # two wickets of three batters who can't be told apart: no stand with its batters' names
        b.inns("m1", 1, "A", "B", [("A1", 0, 3, True), ("A2", 0, 5, True), ("A3", 0, 1, False)]).bowl("m1", 1, "B", "A", [("B9", 9, 0, 2)])
    elif how == "three innings":      # everything but a last innings
        for no, (t, o) in enumerate((("A", "B"), ("B", "A"), ("A", "B")), start=1):
            b.inns("m1", no, t, o, [(f"{t}{q}", 21, 40, True) for q in range(1, 11)] + [(f"{t}11", 0, 0, False)])
            b.bowl("m1", no, o, t, [(f"{o}{q}", 80, 42, 2) for q in range(7, 12)])
    c = b.career()
    return c


@pytest.mark.parametrize("how", ["no wicket", "nobody named", "three innings", "never began"])
def test_every_page_of_a_competition_that_hardly_began(how):
    """The captain's handbook, Teams → How they win and Stories → Pairs were errors: a table made without rows had no yes/no columns (tools/deepcheck/tripwire.py, on in every test)."""
    _every_tab(_hardly_begun(how), "Tests", "A")


def test_a_table_without_rows_keeps_its_types():
    """The kind of it: the tables that are picked by their yes/no columns have them with no rows too."""
    from ccstats import partnerships as P
    from ccstats import timeleft as TL
    c = _hardly_begun("never began")
    from ccstats import stillplaying as SP
    c.batting = c.batting.iloc[:0]
    assert SP.seen(c).date.dtype.kind == SP.seen(c).side.dtype.kind == "M" and SP.playing(c, "Tests", "A") == frozenset()
    for d, yes in ((P.stands(c, ["m1"]), ("known", "unbroken")), (TL.last_innings(c), ("all_out", "declared")), (TP.games(c, []), ("batted_first", "knockout"))):
        assert d.empty and all(d[k].dtype == bool for k in yes), (yes, d.dtypes)


def test_the_tripwire_goes_off():
    with pytest.raises(TypeError, match="give the table its types"):
        d = pd.DataFrame([], columns=["flag", "x"])
        d[d.flag]


# --------------------------------------------------------------------------- 76 · nobody has anything to expect yet
def test_a_side_with_nothing_but_washouts_isnt_lucky():
    c = _cup()
    m = c.matches
    m.loc[(m.home == "D") | (m.away == "D"), ["winner", "loser", "result_type", "tiebreak_winner"]] = ["", "", "no result", ""]
    d = AN.analytics_page(c, dict(tab="Luck", section="Some League", team="A"), [])
    assert sorted(r["team"] for k in ("lucky", "even", "unlucky") for r in d["luck"][k]) == ["A", "B", "C"]
    _whole(d, "Luck")
    c = _cup()
    c.matches.loc[:, ["winner", "loser", "result_type", "tiebreak_winner"]] = ["", "", "no result", ""]
    assert AN.analytics_page(c, dict(tab="Luck", section="Some League", team="A"), [])["luck_none"] == "No games with a result yet."


# --------------------------------------------------------------------------- 70 · several ticked, a season only one of them was played in
def test_a_season_only_one_of_those_ticked_was_played_in():
    c = _cup()
    m = c.matches
    m.loc[m.section == "ODIs", "season"] = "2027"
    m.loc[m.section == "ODIs", "date"] += pd.DateOffset(years=1)
    for season in ("2027", "2026", ""):
        _every_tab(c, "Some League|ODIs|Some Shield", "A", season)


# --------------------------------------------------------------------------- 69 · a super over's winner has tied the match, and won it only in a series or a table
def test_the_calendar_has_the_record_the_team_page_has():
    c = _cup()
    supers = c.matches[c.matches.tiebreak_winner != ""]
    assert len(supers)
    for r in supers.itertuples():
        assert [FX._outcome(r, t) for t in (r.home, r.away)] == ["T", "T"] and sorted(FX._counted(r, t) for t in (r.home, r.away)) == ["L", "W"]
    for team in "ABCD":
        t = FX.track(c, [], auto=[team])
        t = t[t.status == "played"].assign(section=lambda x: x.match_id.map(c.matches.set_index("match_id").section))
        for sec, x in t.groupby("section"):
            g = TP.games(c, set(c.matches.match_id[c.matches.section == sec]))
            assert Counter(x.outcome) == Counter(g.outcome[g.team == team]), (team, sec)
        d = SEA.page(c, dict(team=team, tab="Calendar", season="2026"), [team], [])
        assert len(d["calendar"]["bar"]["sections"]) == 3
        for x in d["calendar"]["bar"]["sections"]:
            r = TP.record(TP.games(c, set(c.matches.match_id[c.matches.section == x["section"]])).query("team == @team"))
            assert (x["won"], x["drawn"], x["lost"], x["other"]) == (r["won"], r["drawn"], r["lost"], r["tied"] + r["no_result"]), (team, x, r)


# --------------------------------------------------------------------------- 68 · places moved, a few games into a season
def test_a_side_is_new_in_a_table_only_when_it_is():
    """A, B and C have played each other, and so have D, E and F; then A plays D: the earlier games make two groups of who had met whom, and until 25 December everybody was "new" in the table after it."""
    b = Book()
    for k, (h, a, w) in enumerate((("A", "B", "A"), ("D", "E", "D"), ("B", "C", "B"), ("E", "F", "F"), ("C", "A", "A"), ("F", "D", "D"), ("A", "D", "D")), start=1):
        b.match(f"m{k}", f"2026-04-0{k}", h, a, section="Some League", fmt="T20", level="Franchise", winner=w)
        for no, (t, o, r) in enumerate(((h, a, 150 if w == h else 140), (a, h, 150 if w == a else 140)), start=1):
            b.inns(f"m{k}", no, t, o, [(f"{t}{q}", r // 10, 12, q < 7) for q in range(1, 11)] + [(f"{t}11", 0, 0, False)])
            b.bowl(f"m{k}", no, o, t, [(f"{o}{q}", 24, r // 5, 1) for q in range(7, 12)])
    c = b.career()
    every = [f"m{k}" for k in range(1, 8)]
    assert len(TB.league_tables(c, every[:-1])) == 2 and len(TB.league_tables(c, every)) == 1, "the case itself"
    (label, t, _), = TB.league_tables(c, every)
    x = SN.table_extras(c, every, t, label).set_index("team")
    assert not x.moved.astype(str).str.contains("new").any(), x.moved
    before = [r for _, r, _ in TB.league_tables(c, every[:-1], ((label, frozenset("ABCDEF")),))]
    assert len(before) == 1 and sorted(before[0].team) == list("ABCDEF")


# --------------------------------------------------------------------------- 67 · the words of a best XI
def test_the_words_of_a_best_eleven():
    bat = dict(runs=43, avg=43.0, sr=120.0, inns=1, pos=4, outs=0)
    assert SN._bat_why(SimpleNamespace(**bat), "t20") == "43 runs without being out, SR 120 in 1 inns (usually no. 4)"
    assert SN._bat_why(SimpleNamespace(**{**bat, "outs": 1}), "t20").startswith("43 runs at 43.0, SR 120")
    assert SN._bowl_why(SimpleNamespace(wkts=0, conceded=51, fivefor=0, bowl_avg=np.nan, bowl_sr=np.nan, econ=3.4), "multi") == "no wicket yet, 51 runs given away"


# --------------------------------------------------------------------------- 66 · the tale of the tape, on the ground that's picked
def test_batting_first_and_chasing_go_by_the_ground_picked():
    c = _cup()
    ids = set(c.matches.match_id[c.matches.section == "ODIs"])
    g = TP.games(c, ids)
    all_, home = TP.bat_first_table(c, ids)[0].set_index("team"), TP.bat_first_table(c, ids, "home")[0].set_index("team")
    for team in "ABCD":
        h = g[(g.team == team) & (g.venue == "home")]
        assert home.bf_decided[team] + home.ch_decided[team] == h.outcome.isin(["W", "L", "D"]).sum() < all_.bf_decided[team] + all_.ch_decided[team]
    # (and on the page itself: several formats together, at home, isn't what it is on every ground)
    got = {v: TVT.page(c, "Some League|ODIs", "", "A", "B", "any", v, ["A"]) for v in ("all", "a_home")}
    for d in got.values():
        _whole(d, "Team v team")
    rows = {v: {r["label"]: r for r in _tape(d)} for v, d in got.items()}
    both = [k for k in rows["all"] if k.startswith("Win %") and k != "Win %"]
    assert len(both) == 2 and all(rows["all"][k] != rows["a_home"].get(k) for k in both), rows


def _tape(d) -> list[dict]:
    out = []

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("label"), str) and x["label"].startswith("Win %"):
                out.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(d)
    return out


# --------------------------------------------------------------------------- 72 · two that read alike are level
def test_two_that_read_alike_are_level():
    from ccstats.comparelook import owners
    from ccstats.stats import as_read, on_usual
    a, b = 151.0, 154.0                    # (both "2.5×")
    assert on_usual(a) == on_usual(b)
    assert len(owners({"x": a, "y": b}, 0, False)) == 1 and owners({"x": as_read(a), "y": as_read(b)}, 0, False) == []          # (nobody has the best of it)


# --------------------------------------------------------------------------- 73 · a washout has no work in it
def test_a_washout_does_not_weigh_in_who_did_the_work():
    from ccstats import teamlook as TK
    c = _cup()
    secs = ["Some League", "ODIs"]
    m = c.matches
    m.loc[(m.section == "ODIs") & (m.home == "A"), "result_type"] = "no result"                    # (A's home ODIs rained off without a ball: a competition with half its games gone)
    gone = set(m.match_id[(m.section == "ODIs") & (m.home == "A")])
    for t in ("innings", "batting", "bowling"):
        d = getattr(c, t)
        setattr(c, t, d[~d.match_id.isin(gone)].reset_index(drop=True))
    ours = (m.home == "A") | (m.away == "A")
    with_, without = ([(list(m.match_id[(m.section == s) & k]), list(m.match_id[(m.section == s) & ours & k])) for s in secs] for k in (m.match_id != "", m.result_type != "no result"))
    assert sum(len(b) for _, b in with_) >= sum(len(b) for _, b in without) + 3
    pd.testing.assert_frame_equal(TK.work(c, with_, "A")[0], TK.work(c, without, "A")[0])


# --------------------------------------------------------------------------- 80 · somebody who has played for both sides of a rivalry
def test_a_player_for_both_sides_is_one_player():
    from ccstats import extras as E
    b = Book()
    for k, (star, runs) in enumerate((("A", 80), ("B", 82)), start=1):          # (for A in the first, for B in the second)
        b.match(f"m{k}", f"202{k}-01-01", "A", "B", section="Some League", fmt="T20", level="Franchise", winner="A")
        for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
            b.inns(f"m{k}", no, t, o, [("Star" if t == star else f"{t}1", runs if t == star else 90, 50, True)] + [(f"{t}{q}", 5, 5, True) for q in range(2, 12)])
            b.bowl(f"m{k}", no, o, t, [("Star" if o == star else f"{o}9", 24, 20, k)] + [(f"{o}{q}", 24, 20, 0) for q in range(10, 12)])
    runs, wkts = E.rivalry_players(b.career(), ["m1", "m2"], "A", "B")
    top = runs.iloc[0]
    assert (top.player, top.team, top.runs, top.innings) == ("Star", "B / A", 162, 2) and runs.player.is_unique and wkts.player.is_unique
    assert wkts.set_index("player").wickets["Star"] == 3


# --------------------------------------------------------------------------- 78 · who is on top goes by what is usual, and by luck
def test_the_verdict_on_two_players_agrees_with_the_mark_beside_it(monkeypatch):
    from server import round9 as R9
    c = _cup()
    c.batting["bowler"] = [f"{o}7" if out else "" for o, out in zip(c.batting.opposition, c.batting.out)]
    ask = lambda: ST.stories_page(c, dict(tab="Batter v bowler", section="Some League", batter="A1", bowler="B7"), [])["verdict"]      # noqa: E731
    from server import cache as KEPT
    for state, expected, says in (("real", 0.4, "bowler on top"), ("real", 9.0, "batter on top"), ("luck", 0.4, "even so far"), ("early", 0.4, "too early to say")):
        monkeypatch.setattr(R9, "duel_mark", lambda *a, state=state, expected=expected, **k: dict(state=state, tip="", expected=expected))
        KEPT.clear() if hasattr(KEPT, "clear") else None
        c = _cup()
        c.batting["bowler"] = [f"{o}7" if out else "" for o, out in zip(c.batting.opposition, c.batting.out)]
        assert f"Verdict: {says}" in ask() and f"{expected:.1f} would be usual" in ask()


# --------------------------------------------------------------------------- 79 · a draw is a match not won, in the handbook too
def test_a_haul_in_a_draw_did_not_win_it():
    from ccstats import handbook as HB
    b = Book()
    for k in range(1, 41):
        won = k % 2
        b.match(f"m{k:02d}", f"2026-{1 + k // 28:02d}-{1 + k % 28:02d}", "A", "B", winner="A" if won else "", result="win" if won else "draw")
        for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
            b.inns(f"m{k:02d}", no, t, o, [(f"{t}{q}", 160 if t == "A" and q == 1 else 10, 20, True) for q in range(1, 12)])
            b.bowl(f"m{k:02d}", no, o, t, [(f"{o}9", 90, 100, 6 if o == "A" else 2), (f"{o}10", 90, 100, 2)])
    r = {x["key"]: x for x in HB.rules(b.career(), "Tests")["rules"]}
    assert (r["haul"]["n"], r["big"]["n"]) == (40, 40) and "wins 50% of the time" in r["haul"]["say"] and "wins 50% of the time" in r["big"]["say"]


# --------------------------------------------------------------------------- 83 · a player's record in a competition is every side's they've been in
def test_the_match_plan_counts_what_a_player_did_for_the_side_before():
    """Star made 60 and took 3 for C, then 30 and 1 for A: the plan's record of them here is both; and who came on when goes by the whole innings."""
    from ccstats import matchplan as MP
    b = Book()
    for k, (star, runs, wk) in enumerate((("C", 60, 3), ("A", 30, 1)), start=1):
        b.match(f"m{k}", f"202{k}-01-01", star, "B", section="Some League", fmt="T20", level="Franchise", winner=star)
        for no, (t, o) in enumerate(((star, "B"), ("B", star)), start=1):
            b.inns(f"m{k}", no, t, o, [("Star" if t == star else f"{t}1", runs if t == star else 40, 30, True)] + [(f"{t}{q}", 5, 5, True) for q in range(2, 12)])
            b.bowl(f"m{k}", no, o, t, [(f"{o}10", 24, 20, 0), (f"{o}11", 24, 20, 0), ("Star" if o == star else f"{o}9", 24, 20, wk)])
    c = b.career()
    bat, bowl = MP.batters(c, ("m1", "m2"), "A", ["Star"]).iloc[0], MP.bowlers(c, ("m1", "m2"), "A", ["Star"]).iloc[0]
    assert (bat.innings, bat.runs, bat["last"]) == (2, 90, "60 30")
    assert (bowl.spells, bowl.wickets, bowl.new_ball) == (2, 4, 0)                       # (third on both times)
    assert MP.batters(c, ("m1", "m2"), "A").set_index("player").runs["Star"] == 30        # (a side's own list is still that side's)


# --------------------------------------------------------------------------- 84 · everybody level at the top is named
def test_everybody_level_at_the_top_is_named():
    from ccstats import extras as E
    from ccstats.stats import on_top
    assert [on_top(x) for x in (["B"], ["C", "B"], ["C", "A", "B"], list("ABCD"))] == ["B", "B and C", "A, B and C", "4 players"]
    b = Book()
    b.match("m1", "2024-01-01", "A", "B", section="Some League", fmt="T20", level="Franchise", winner="A", series="s1", length=1)
    for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
        b.inns("m1", no, t, o, [(f"{t}1", 56, 30, True)] + [(f"{t}{q}", 5, 5, True) for q in range(2, 12)])
        b.bowl("m1", no, o, t, [(f"{o}9", 24, 20, 2), (f"{o}10", 24, 20 if o == "A" else 25, 2)])
    c = b.career()
    m = c.matches.iloc[0]
    assert E._event_tops(c)[m.section, m.competition, m.season] == ("A1 and B1 (56)", "A10, A9 and B9 (2)")          # (level on wickets and on average; B10's cost more)
    s = TB.series_table(c, ["m1"]).iloc[0]
    assert (s.top_runs, s.top_wickets) == ("A1 and B1 (56)", "4 players (2)")


# --------------------------------------------------------------------------- 85 · two said alike are written alike
def test_a_change_is_written_the_way_it_is_ranked():
    from ccstats.stats import as_read, on_usual
    for x in np.arange(140, 160, 0.01):
        assert ("×" in on_usual(x)) == (as_read(x) % 10 == 0 and round(x) >= 150), x
    said = {}
    for x in np.arange(-80, 400, 0.05):                                        # (as_read says level exactly when the page's words are the same)
        assert said.setdefault(on_usual(x), as_read(x)) == as_read(x), x


# --------------------------------------------------------------------------- 86 · who bats like them goes by where they've batted
def test_plays_like_is_looked_for_where_they_batted_most():
    from server import comparepage as CP
    b, eleven = Book(), lambda t: [(f"{t}{q}", 20 + q, 20, True) for q in range(1, 12)]
    n = 0
    for sec, fmt, games, batted in (("Some League", "T20", 7, 3), ("Some Cup", "List A", 5, 5)):
        for g in range(games):
            n += 1
            b.match(f"m{n}", f"2024-0{1 + n // 28}-{1 + n % 28:02d}", "A", "B", section=sec, fmt=fmt, level="Franchise" if fmt == "T20" else "Domestic", winner="A")
            for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
                x = eleven(t)
                b.inns(f"m{n}", no, t, o, x if g < batted or t == "B" else x[:6])
                b.bowl(f"m{n}", no, o, t, [(f"{o}{q}", 24, 20, 1) for q in range(7, 12)])
                if g >= batted and t == "A":                                    # (on the card, not needed to bat)
                    b.b += [dict(b.b[-1], player=f"A{q}", position=q, did_bat=False, runs=0, balls=0, fours=0, sixes=0, out=False) for q in range(7, 12)]
    got = CP.compare_page(b.career(), {"players": "A7|A1", "section": "Some League|Some Cup", "disc": "Batting"}, ["A"])
    assert got["like"]["player"] == "A7" and got["like"]["section"] == "Some Cup"


# --------------------------------------------------------------------------- 88, 89 · an average that has too few matches to count
def test_an_average_goal_that_cant_count_any_more_isnt_on_course():
    from ccstats import fixtures as FX
    from ccstats import goals as GL
    b = Book()
    for k in range(3):
        b.match(f"m{k}", f"2024-05-{10 + k}", "England", "India", section="T20Is", fmt="T20I", winner="England")
        for no, (t, o) in enumerate((("England", "India"), ("India", "England")), start=1):
            b.inns(f"m{k}", no, t, o, [(f"{t}{q}", 20, 15, True) for q in range(1, 12)])
            b.bowl(f"m{k}", no, o, t, [(f"{o}{q}", 24, 20, 2) for q in range(7, 12)])
    c = b.career()
    aim = lambda season=2024: dict(kind="average", team="England", player="England9", format="T20I", season=season, what="bowling", target=30)      # noqa: E731
    for n, status in ((1, "at risk"), (2, "on course")):                            # (three played: two more make it count, one doesn't)
        sched = FX.make_series("England", "India", "T20I", n, "home", "2024-07")
        got = GL.progress(c, aim(), FX.tracked(c, sched, ("England",)))
        assert got["status"] == status and "; needs 2 more matches to count" in got["text"], got
    b.match("m9", "2025-06-01", "England", "India", section="T20Is", fmt="T20I", winner="England")
    b.bowl("m9", 1, "England", "India", [("England9", 24, 20, 2)])
    b.bowl("m9", 2, "England", "India", [("England9", 24, 20, 2)])
    got = GL.progress(b.career(), aim())
    assert got["status"] == "missed" and got["text"].endswith("; too few to count (it takes 5 matches).")
    got = GL.progress(b.career(), aim(2025))
    assert "; needs 4 more matches to count" in got["text"]


# --------------------------------------------------------------------------- 90 · a stretch within one month
def test_the_toughest_run_says_its_month_once():
    import inspect

    from server import fixturespage as FP
    src = inspect.getsource(FP)
    assert "{rr.when.iloc[0]} to {rr.when.iloc[-1]}" not in src


def test_an_answer_keeps_the_career_it_was_worked_out_on(tmp_path, monkeypatch):
    """25 December (deep check 24): while you switched careers, an answer still on its way got the other career's teams
    beside its players' names: they were looked up on whichever career was open by the time it was sent."""
    from pathlib import Path

    import server.app as A
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "tools" / "deepcheck"))
    import makecareer as MC
    from ccstats.local import CareerStore, Watcher
    from serverkit import Live
    store = CareerStore(tmp_path / "home")
    for k, name in enumerate(("One", "Two")):
        MC.make(910 + k, tmp_path / name, years=1, scale=0.2)
        Watcher(store).create(name, tmp_path / name)
    live = Live(A.create_app(store))
    try:
        live.post("/api/careers/current", dict(name="One"))
        seen, real, sent = [], A.whoteams.annotate, A._json

        def looked_up(data, career, where):
            seen.append((where, career.name))
            return real(data, career, where)

        def sent_late(data, status=200):          # (the other career is opened between the answer and its sending)
            req = A.REQUEST.get()
            if req and not req[3] and req[0].startswith("/api/players") and req[2].current() == "One":          # (ours, not the one asked for while the site gets ready: on a busy machine that one came first)
                req[2].select("Two")
            return sent(data, status)
        monkeypatch.setattr(A.whoteams, "annotate", looked_up)
        monkeypatch.setattr(A, "_json", sent_late)
        live.json("/api/players")
        assert live.json("/api/careers")["current"] == "Two"
        assert [c for w, c in seen if w.startswith("/api/players")] == ["One"]
    finally:
        live.stop()


def test_every_text_file_is_read_and_written_as_utf8():
    """25 December: the clicks' finds were written on Windows in Windows' own letters and couldn't be read back. The site, the program and the tools say utf-8
    wherever a text file is opened (Windows takes another one when nothing is said)."""
    import ast
    from pathlib import Path
    root, wrong = Path(__file__).parents[1], []
    files = [f for d in ("ccstats", "server", "desktop", "tools") for f in sorted((root / d).rglob("*.py")) if "deeptest" not in f.parts]          # (tools/deeptest: the scripts of October, never run again)
    for f in files:
        for x in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not isinstance(x, ast.Call) or any(k.arg in ("encoding", None) for k in x.keywords):
                continue
            called = x.func.attr if isinstance(x.func, ast.Attribute) else x.func.id if isinstance(x.func, ast.Name) else ""
            modes = [a.value for a in [*x.args, *(k.value for k in x.keywords if k.arg == "mode")] if isinstance(a, ast.Constant) and isinstance(a.value, str) and re.fullmatch(r"[rwax][bt+]*", a.value)]
            mine = isinstance(x.func, ast.Name) and called == "open" and not any("b" in m for m in modes) or called == "write_text" and len(x.args) < 2 or called == "read_text" and not x.args
            if mine and not ("/proc/" in ast.unparse(x)):
                wrong.append(f"{f.relative_to(root)}:{x.lineno} {ast.unparse(x)[:90]}")
    assert len(files) > 100 and not wrong, "\n".join(wrong)


def test_who_goes_past_the_record_holds_it():
    """25 December (deep check 52): a player who had gone past the best season there was still "chased" it, and needed −83 more."""
    from ccstats import players as PL
    b = Book()
    for k, (date, runs) in enumerate([("2027-05-01", (100, 60, 10)), ("2027-05-10", (100, 50, 10)), ("2027-05-20", (0, 0, 0)), ("2027-05-30", (0, 0, 0)),
                                      ("2028-05-01", (5, 150, 120)), ("2028-05-10", (5, 133, 120))]):
        b.match(f"m{k}", date, "Kent", "Essex", section="T20 Blast", fmt="T20", level="Domestic", winner="Kent")
        b.inns(f"m{k}", 1, "Kent", "Essex", [(p, r, 60, True) for p, r in zip(("A One", "B Two", "C Three"), runs)])
        b.bowl(f"m{k}", 1, "Essex", "Kent", [("D Four", 24, 30, 1)])
    got = PL.record_watch(b.career(), "T20 Blast")
    got = got[got.record == "Runs in a season"]
    assert (got.needed > 0).all() and list(zip(got.holder, got.record_value, got.chaser, got.needed)) == [("B Two (2028)", 283, "C Three", 44)]


def test_a_series_record_only_when_it_is_there_to_be_broken(monkeypatch):
    """25 December: "Most runs in a Test series: 1008. E Dutta would need about 1008 a game over 1 to beat it": the record of a long series isn't there to be
    broken in one match; and it takes one more than the record."""
    from ccstats import planning as PLN
    b = Book()
    for k in range(4):
        b.match(f"m{k}", f"2028-01-{10 + k}", "Kent", "Essex", section="ODIs", fmt="ODI", series="s", no=k + 1, length=4, winner="Kent")
        b.inns(f"m{k}", 1, "Kent", "Essex", [("A One", 150, 90, True), ("B Two", 20, 30, True)])
        b.bowl(f"m{k}", 1, "Essex", "Kent", [("D Four", 60, 50, 2)])
    monkeypatch.setattr(PLN.FX, "players_to_watch", lambda *a, **k: dict(bat=pd.DataFrame({"x": [1]}, index=["B Two"]), bowl=pd.DataFrame({"x": [1]}, index=["D Four"])))
    said = lambda n: " ".join(PLN.series_records(b.career(), "Kent", "Essex", "ODI", n))       # noqa: E731
    assert "600 by A One" in said(1) and "would need" not in said(1) and "would need" not in said(4)      # (601 in one; 150.25 a game: nobody has made more than 150)
    assert "B Two would need about 120 a game over the 5 games to beat it" in said(5) and "D Four would need about 1.8 a game over the 5 games to beat it" in said(5)


def test_figures_as_they_are_read():
    """25 December: "−0 impact a match", "B Gaikwad (1022)"."""
    from ccstats.stats import plain
    assert [plain(v, d) for v, d in ((-0.3, 0), (1078.4, 0), (-12.4, 0), (-0.04, 1), (1234.56, 1))] == ["0", "1,078", "−12", "0.0", "1,234.6"]


def _scores(runs: list, player: str = "A One", section: str = "ODIs", fmt: str = "ODI"):
    """A career of one batter's innings: (runs, out), a match each."""
    b = Book()
    for k, (r, out) in enumerate(runs):
        b.match(f"m{k}", str(pd.Timestamp("2028-01-01") + pd.Timedelta(days=7 * k))[:10], "Kent", "Essex", section=section, fmt=fmt, winner="Kent")
        b.inns(f"m{k}", 1, "Kent", "Essex", [(player, r, max(r, 1), out), ("B Two", 30, 40, True)])
        b.bowl(f"m{k}", 1, "Essex", "Kent", [("D Four", 60, 40, 2)])
    return b.career()


def test_a_small_score_unbeaten_is_no_failure():
    """25 December (deep check 77): "% of innings under 10" counted an unbeaten 6 in a won chase as a failure: in Boom or bust, the "Boom or bust" tag, the lean spells and the poor runs. A failure
    is being out for it, as everywhere else on the site; and it ends no lean spell either."""
    from ccstats import players as PL
    from ccstats import selection as SL
    from ccstats import tags as TG
    from ccstats import together as TT
    c = _scores([(5, True), (6, False), (60, True), (3, True), (8, False), (70, True), (2, True), (9, False)])
    ids = c.matches.match_id
    row = PL.boom_or_bust(c, ids).set_index("player").loc["A One"]
    assert (row.innings, round(row.low_pct, 1)) == (8, 37.5)
    assert round(TT.boom_or_bust(c, ids).set_index("player").loc["A One"].low_pct, 1) == 37.5
    why = [x["why"] for x in TG.player_tags(c, ids, "A One", "one") if x["tag"] == "Boom or bust"]
    assert not why or "out for single figures in 38%" in why[0]
    c = _scores([(5, True), (6, False), (3, True), (8, False), (2, True), (4, True), (1, True), (9, True), (7, True), (0, True)])
    kept = [x["did"] for x in SL.review(c, "Kent", "ODIs")["kept"] if x["player"] == "A One"]
    assert kept and all("times in a row for under" in x and "6" not in x and "8" not in x for x in kept), kept


def test_a_date_from_outside_is_a_day_or_nothing():
    """25 December (deep check 21): "?date=NaN" on Teams by runs and wickets was an error in place of the page: pandas reads "NaN" as a date."""
    from ccstats.stats import a_day
    assert [str(a_day(x)) for x in ("2030-05-06", "2030-01-01T09:30Z")] == ["2030-05-06 00:00:00", "2030-01-01 00:00:00"]
    assert [a_day(x) for x in ("NaN", "NaT", "", None, "0001-01-01", "99999-01-01", "=1+1")] == [None] * 7
    from server import leaderspage as LD
    c = _scores([(5, True), (60, True)])
    want = LD._rank_totals(c, ["ODIs"], "", [])
    assert all(LD._rank_totals(c, ["ODIs"], x, []) == want for x in ("NaN", "0001-01-01", "rubbish", "2030-01-01T00:00Z"))


def test_an_innings_that_never_began_has_no_openers():
    """25 December (deep check 12): "D Knowles & K Thaw, 35 innings": one of them was an innings without a ball."""
    from ccstats import analysis as A
    b = Book()
    for k, bats in enumerate(([("A One", 10, 12, True), ("B Two", 5, 6, False)], [("A One", 0, 0, False), ("B Two", 0, 0, False)])):
        b.match(f"m{k}", f"2028-01-0{k + 1}", "Kent", "Essex", section="ODIs", fmt="ODI", result="win" if not k else "no result", winner="Kent" if not k else "")
        b.inns(f"m{k}", 1, "Kent", "Essex", bats)
    c = b.career()
    assert len(A.opening_partnerships(c, c.matches.match_id, "Kent")) == 1


def test_two_series_with_one_name_are_two_steps():
    """25 December: who came in and who went out, series by series: two series against the same side in one month have the same name, and were put together as one."""
    from ccstats import teamdeep as TD
    b = Book()
    for k, (s, who) in enumerate([("s1", "A One"), ("s2", "C Three"), ("s3", "E Five")]):
        b.match(f"m{k}", f"2028-01-{10 + k}", "Kent", "Essex", section="ODIs", fmt="ODI", series=s, winner="Kent")
        b.inns(f"m{k}", 1, "Kent", "Essex", [(who, 10, 12, True), ("B Two", 5, 6, False)])
    c = b.career()
    d = TD.squad_changes(c, c.matches.match_id, "Kent")
    assert [(int(s), g[g.change == "in"].player.tolist(), g[g.change == "out"].player.tolist()) for s, g in d.groupby("step")] == [(0, ["C Three"], ["A One"]), (1, ["E Five"], ["C Three"])]


def test_no_page_asks_for_a_hook_after_it_may_have_returned():
    """25 December: a `useMemo` put under "if (!f.data) return …" broke the whole Matches page the moment its answer came (React counts them: error 310). In
    every component of the site, nothing named use… is called below its first return."""
    import re
    from pathlib import Path
    bad = []
    for f in sorted((Path(__file__).parent.parent / "web" / "src").rglob("*.tsx")) + sorted((Path(__file__).parent.parent / "web" / "src").rglob("*.ts")):
        left = False
        for n, line in enumerate(f.read_text(encoding="utf-8").split("\n"), start=1):
            if re.match(r"(export )?(default )?(function|const) ", line) or line.startswith("}"):
                left = False                      # (the next component, or the end of this one)
            elif left and re.match(r"  (const|let) .*\buse[A-Z]\w*(<[^>]*>)?\(|  use[A-Z]\w*\(", line):
                bad.append(f"{f.name}:{n}: {line.strip()[:90]}")
            elif re.match(r"  (if \(.*\) )?return\b", line):
                left = True
    assert bad == []


@pytest.mark.parametrize("winner, best, shows", [
    ("", "1500$", r"Nothing between them yet: every side is on 1500\."),
    ("Kent", r"Kent, 15\d\d \(\+\d+\)$", r"Kent lead on 15\d\d \(\+\d+\); Essex are lowest on 14\d\d \(−\d+\)\.")])
def test_a_side_still_on_its_starting_rating(winner, best, shows):
    """25 December: Rankings, Team ratings said "Surrey, 1500 (0)", and of two sides level after a draw that one led and the other was lowest."""
    from server import leaderspage as LP
    b = Book().match("m0", "2028-01-10", "Kent", "Essex", winner=winner, result="win" if winner else "draw")
    b.inns("m0", 1, "Kent", "Essex", [("A One", 100, 120, True)]).inns("m0", 2, "Essex", "Kent", [("B Two", 50, 60, True)])
    d = LP._rank_teams(b.career(), "Tests", [], None, [])
    assert re.search(best, d["elo"]["best"]) and re.fullmatch(shows, d["elo"]["shows"])
    assert all(bool(winner) != ("level on the 1500" in r["note"]) for r in d["elo"]["ladder"])
    assert not [s for s in _words(d) if re.search(r"\(0\)|, 0 on the 1500", s)]


def test_a_goal_follows_its_player_through_a_join_and_a_split():
    """25 December (deep check 22): after "T Vyas" was joined with "T Vyass", the goal set for T Vyas stayed on the page under the old name and never moved again."""
    from pathlib import Path

    from ccstats import goals as GL
    from ccstats.loader import Career, Fixes
    files = [(f.name, f.read_bytes()) for f in sorted((Path(__file__).parent / "fixtures").glob("*.txt"))]
    c = Career.build("c", files)
    b = c.batting[c.batting.did_bat.astype(bool)].groupby(["player", "team"]).runs.sum()
    apart = lambda x, y: not set(c.batting[c.batting.player == x].match_id) & set(c.batting[c.batting.player == y].match_id)      # noqa: E731
    old, team = next(k for k, v in b.items() if v > 0 and "(" not in k[0])
    new = next(p for p, _ in b.index if p != old and "(" not in p and apart(old, p))
    goal = dict(id="g", kind="player", team=team, player=old, format="", what="runs", target=10 ** 6, year="")
    assert GL.as_named_now(c, [goal]) == [goal]
    joined = Career.build("c", files, Fixes(merges={old: new}))
    now, = GL.as_named_now(joined, [goal])
    assert now["player"] == new and goal["player"] == old and old not in GL.label(now)
    split = Career.build("c", files, Fixes(splits=[dict(player=old, team=team, new_name=f"{old} (his own)")]))
    assert GL.as_named_now(split, [goal])[0]["player"] == f"{old} (his own)"
    assert GL.as_named_now(split, [dict(goal, team="Nowhere")])[0]["player"] == old


def test_a_side_is_judged_by_the_competition_it_plays_in_now():
    """25 December: a county that had spent most of its seasons in Division 1 and was relegated had every chance worked out in Division 1, where its opponents have no record."""
    b = Book()
    for k in range(6):
        b.match(f"a{k}", f"2027-05-{k + 1:02d}", "Kent", "Essex", section="CC D1", fmt="First-class", level="Domestic", season="2027", winner="Essex")
    for k in range(3):
        b.match(f"b{k}", f"2028-05-{k + 1:02d}", "Kent", "Durham", section="CC D2", fmt="First-class", level="Domestic", season="2028", winner="Kent")
    b.match("tour", "2028-06-01", "Kent", "India A", section="Tour matches", fmt="First-class", level="Tour", season="2028 tour", winner="Kent")
    c = b.career()
    assert set(FX.format_ids(c, "Kent", "First-class")) == {"b0", "b1", "b2"}
    assert set(FX.format_ids(c, "Essex", "First-class")) == {f"a{k}" for k in range(6)}
    assert set(FX.format_ids(c, "India A", "First-class")) == {"tour"}


def test_no_predicted_result_for_several_formats_together():
    """25 December: with every format ticked, Opponent preview said "Elo 1500 v 1500" of two sides whose ratings were nowhere near it, and gave a chance from that."""
    from ccstats import winprob as WP
    from server import previewpage as PV
    b = Book().match("m0", "2028-01-10", "Kent", "Essex", winner="Kent").match("m1", "2028-02-10", "Kent", "Essex", section="ODIs", fmt="ODI", winner="Kent")
    for k in (0, 1):
        b.inns(f"m{k}", 1, "Kent", "Essex", [("A One", 100, 120, True)]).inns(f"m{k}", 2, "Essex", "Kent", [("B Two", 50, 60, True)])
    c = b.career()
    with pytest.raises(ValueError, match="one competition at a time"):
        WP.predict(c, c.matches.match_id, "Kent", "Essex")
    h = PV._head(c, c.matches.match_id, "Kent", "Essex", "all", "Home")
    assert h["predicted"] is None and h["missing"]["predicted"].startswith("Pick one format")


def test_nothing_is_called_best_from_a_match_or_two():
    """29 December, on small careers: "Home sides win most: ODIs, 100 in 100" (one match), "Better at: chasing, 100% won" (two), "make more big stands and you win 100 times in 100" (seven)."""
    from ccstats.stats import better_way, beside_usual, times_won
    assert better_way([("batting first", 3, 8), ("chasing", 7, 9)]) == "chasing: won 7 of 9 (78%), batting first 3 of 8 (38%)"
    assert better_way([("batting first", 3, 8), ("chasing", 1, 1)]) == "too few to say: won batting first 3 of 8, chasing 1 of 1"
    assert better_way([("at home", 4, 8), ("away", 3, 6)]) == "level: won 4 of 8 at home, 3 of 6 away (50% each)"
    assert better_way([("at home", 2, 2), ("away", 0, 0)]) == "only at home so far: won 2 of 2" and better_way([("at home", 5, 8), ("away", 0, 0)]).endswith("5 of 8 (62%)")
    assert better_way([("at home", 0, 0)], "") == "" and [times_won(100, 7), times_won(64.3, 28)] == ["7 of 7", "64 in 100"]
    assert beside_usual(35.0, 35.05, "the average no. 4") == "level with the average no. 4" and beside_usual(35.0, 35.05) == "0%"


def test_a_few_games_against_the_chance_are_not_too_sure(monkeypatch):
    """29 December: "When it said 60–65%, the favourite won 0 of 2 (0%): too sure there". Two games against a chance of 62% go wrong one time in seven: nothing to say from."""
    from ccstats import winprob as WP

    def chance(right: int, of: int, sure: float = 62.0) -> float:
        rows = [dict(match_id=str(i), date=pd.Timestamp("2027-01-01"), section="ODIs", opponent="B", win=sure, lose=100 - sure, draw=0.0, outcome="W" if i < right else "L") for i in range(of)]
        monkeypatch.setattr(WP, "chances_before", lambda c, t: pd.DataFrame(rows))
        return WP.how_sure(None, "A")["groups"][0]["luck"]
    assert abs(chance(0, 2) - 0.38 ** 2) < 1e-9 and chance(62, 100) > 0.9 and chance(40, 100) < 0.001 and 0.012 < chance(13, 30) < 0.13


def test_the_sentence_about_one_thing_is_about_one_thing():
    """29 December: "In the 1 innings they bowled in … in those innings", "0 wins of the 1 win their side had", "1 of their 1 wicket are the top three"."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "deepcheck"))
    import words
    for s in ("In the 1 innings they bowled in: average 19.0", "0 wins of the 1 win their side had", "0 of their 1 scores of 50+ went on to 100", "player of the match in 1 of South Africa's 1 win", "everybody in Kent's last 1 match here",
              "won 1 of 2 after a win, 0 of 0 after a defeat"):
        assert "only one of them" in [n for n, _ in words.wrong(s)], s
    for s in ("the 1 April match", "County Championship · Division 1 matches", "First hundred in County Championship · Division 1 S Salt", "Group 1 leaders", "the 1st wicket", "position 1 of the order"):
        assert "only one of them" not in [n for n, _ in words.wrong(s)], s


def test_a_split_with_no_best_says_the_right_reason():
    """30 December: "Not enough yet to name one (no average: never out in these innings)" under a bowler's figures, and under those of a batter out every time."""
    from server.playerpage import split_best
    a = pd.DataFrame({"r": ["Won", "Lost"], "average": [36.0, 11.0], "innings": [1, 2], "economy": [7.5, 9.0], "overs": [4.0, 3.0]})
    assert split_best(a, "r", "average") == "Not enough yet to name one (too few innings in each)."
    assert split_best(a, "r", "economy", True, 2, "overs") == "Not enough yet to name one (too few overs in each)."
    assert split_best(a.assign(average=float("nan")), "r", "average") == "Not enough yet to name one (no average: never out in these innings)."


# --------------------------------------------------------------------------- 301 · "Best at no. 8: 1 run in 2 innings at 0.5": mixing the usual in lifts somebody who's under it
def test_the_place_tried_least_isnt_the_best_for_being_tried_least():
    from ccstats import attributes as AT
    from ccstats.stats import best_and_worst, fair_edge
    assert fair_edge(-23.5, -93.9) == -93.9 and fair_edge(28.0, 250.0) == 28.0 and fair_edge(3.0, float("nan")) == 3.0
    # (settled the one with two innings is nearer the usual, as it is it's far worse)
    assert best_and_worst({7: (-26.6, -49.0), 8: (-23.5, -93.9)}) is None
    assert best_and_worst({1: (20.0, 24.0), 2: (-15.0, -18.0)}, 10) == (1, 2) and best_and_worst({1: (4.0, 5.0), 2: (-3.0, -4.0)}, 10) is None
    # (both over the usual: the one behind as it is isn't "the weakest" for having fewer innings either way round)
    assert best_and_worst({"a": (15.0, 60.0), "b": (41.0, 50.0)}, 10) is None
    t = pd.DataFrame(dict(position=[7, 8], innings=[7, 2], runs=[53, 1], outs=[7, 2], balls=[109, 21], average=[53 / 7, 0.5], all_average=[14.95, 8.18],
                          settled=[0.0, 0.0], edge=fair_edge([-26.6, -23.5], [-49.4, -93.9]), raw_edge=[-49.4, -93.9]))
    assert AT.best_of(t)["position"] == 7


# --------------------------------------------------------------------------- 306 to 318 · 30 December: what a figure of nought, of one, or of nothing is called
def test_one_none_and_all_are_said_in_words():
    """"in the last 1 match" (335 places on 24 careers), "won 0 of the last 5", "won 0 and lost 7", "3 wickets at –"."""
    from ccstats import stats as ST
    assert (ST.of_them(1, "match"), ST.of_them(3, "match"), ST.of_them(1.0, "win")) == ("match", "3 matches", "win")
    assert [ST.so_many(k, 5) for k in (0, 2, 5)] == ["none of the last 5", "2 of the last 5", "all of the last 5"] and ST.so_many(1, 1) == "the only one so far" and ST.so_many(0, 1) == "none so far, one played"
    assert ST.only_these((0, "won"), (7, "lost")) == "7 lost" and ST.only_these((3, "won"), (1, "lost"), (2, "drawn")) == "3 won, 1 lost and 2 drawn" and ST.only_these((0, "won")) == ""
    assert ST.left_out(0, 0) == "" and ST.left_out(1, 0) == " 1 tied left out." and ST.left_out(1, 2) == " 1 tied and 2 with no result left out."
    nan = float("nan")
    assert (ST.averaging(34.51), ST.averaging(nan), ST.averaging(None, bat=False)) == ("average 34.5", "never out", "no wickets")
    assert (ST.made_at(55, 27.5), ST.made_at(55, nan), ST.made_at(3, 20.12, False), ST.made_at(0, nan, False)) == ("55 runs at 27.5", "55 runs, never out", "3 wickets at 20.1", "no wickets")


def test_the_top_order_hunters_figures_for_few_wickets():
    """"0 of their 0 wickets are the top three" (30 December, Windows), "1 of their 1 wicket are"."""
    from ccstats import attributes as AT
    for top, wkts, said in ((0, 0, "no wicket yet"), (1, 1, "their only wicket is one of the top three"), (0, 1, "their only wicket is not one of the top three"), (0, 6, "none of their 6 wickets is one of the top three"),
                            (1, 6, "1 of their 6 wickets is one of the top three"), (4, 6, "4 of their 6 wickets are the top three")):
        assert AT._text("Top-order hunter", SimpleNamespace(top3=top, wickets=wkts), dict(bars=dict(haul=3), dots=True)) == said


def test_no_game_won_or_lost_isnt_won_0_of_0():
    """"Won 0 of 0 (first-innings scores from 133 to 153). 1 tied left out." on Score to aim for and Is this total enough? (30 December)."""
    src = Path(IN.__file__).read_text(encoding="utf-8")
    assert src.count('if not r["decided"]:') == 2 == src.count("of {r['decided']:,} (")


def test_the_last_few_games_of_two_sides_in_words():
    """"won 0 of their last 5 v 2 of 5", "won 1 of their last 1 v 0 of 0" in the steps of every predicted match; the counter of the deep checks reads them back."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "deepcheck"))
    from charts_before import last_few
    from ccstats.winprob import lately
    assert lately((3, 5), (0, 5)) == "won 3 of their last 5 v none of 5" and lately((3, 3), (1, 1)) == "won all of their last 3 v won their only game" and lately((0, 0), (2, 4)) == "no game yet v won 2 of their last 4"
    for a, b in ((x, y) for x in ((0, 0), (0, 1), (1, 1), (0, 3), (2, 5), (4, 4)) for y in ((0, 0), (0, 1), (1, 1), (0, 5), (3, 5), (5, 5))):
        assert last_few(lately(a, b) + "; not counted yet: fewer than 20 games") == (*a, *b), (a, b)


def test_what_is_said_where_there_is_none():
    """"South Africa 1 win, Bangladesh 0 wins in 1 meeting", "need **0 wins from 2** Tests", "0/25, 0 of the 0 wickets London Lions took" (30 December)."""
    from server.fixturespage import wtc_need
    from server.matchplanpage import met_line
    said = [met_line("SA", "B", *x) for x in ((1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1), (0, 0, 0, 1), (3, 1, 1, 5), (1, 0, 0, 2), (0, 0, 2, 2))]
    assert said == ["SA won the only meeting.", "B won the only meeting.", "The only meeting was drawn.", "The only meeting had no winner.", "SA 3 wins, B 1 win, 1 drawn in 5 meetings.",
                    "SA 1 win, B no win, 1 without a winner in 2 meetings.", "No winner yet in 2 meetings, 2 drawn."]
    assert [wtc_need("SA", *x) for x in ((0, 2), (0, 1), (1, 1), (2, 3), (3, 3))] == [
        "SA need **no more wins**, even if they lose both Tests they have left", "SA need **no more wins**, even if they lose the only Test they have left", "SA need to **win the only Test** they have left",
        "SA need **2 wins from 3** Tests, whichever they are", "SA need to **win all 3 Tests** they have left"]


def test_not_out_twice_without_a_run_is_no_best_place():
    from ccstats import attributes as AT
    t = pd.DataFrame(dict(position=[9, 10, 11], innings=[2, 2, 2], runs=[12, 6, 0], average=[6.0, 6.0, np.nan], all_average=[7.58, 8.02, 3.78], edge=[-20.8, -25.2, 0.0]))
    assert AT.best_of(t)["position"] == 9 and AT.best_of(t.assign(runs=[12, 6, 3]))["position"] == 11

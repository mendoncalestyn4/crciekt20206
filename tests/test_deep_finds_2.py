"""What the random clicks on hundreds of made-up careers found (design/deepcheck/finds.md, 66 to 76), each with a test of its own and one for its whole kind. The clicks themselves: tests/test_clicks.py."""

from __future__ import annotations

from collections import Counter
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
    assert sorted(r["label"] for r in d["luck"]["rows"]) == ["A", "B", "C"]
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
    assert SN._bat_why(SimpleNamespace(**bat), "t20") == "43 runs without being out, SR 120 in 1 inns (usually #4)"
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

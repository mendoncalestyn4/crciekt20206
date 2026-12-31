"""What looking at every page's picture with my own eyes found (design/deepcheck/finds.md, from 323 on; 30 December), each with a test of its own."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ccstats import attributes as AT
from ccstats import excitement as X
from ccstats import fixtures as FX
from ccstats import goals as GL
from ccstats import tags as TG
from ccstats import thenandnow as TN
from ccstats import worth as WO
from fakecareer import Book
from server import insightlook as IL
from server import matchplanpage as MPP
from server import round9 as R9
from server import styleguide as SG


def _league(n: int = 24, third=lambda t, k: 14, **who) -> Book:
    """`n` matches of a T20 league between four sides; `third`: what each side's no. 3 makes in its k-th match."""
    b, sides, k_ = Book(), "ABCD", dict.fromkeys("ABCD", 0)
    pairs = [(x, y) for x in sides for y in sides if x != y]
    for i in range(n):
        x, y = pairs[i % len(pairs)]
        b.match(f"m{i:02d}", f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}", x, y, section="Some League", fmt="T20", level="Franchise", winner=(x, y)[i % 2])
        for no, (t, o) in enumerate(((x, y), (y, x)), start=1):
            name, runs = f"{t}3", 14
            got = third(t, k_[t])
            if isinstance(got, tuple):
                name, runs = got
            else:
                runs = got
            k_[t] += 1
            order = [f"{t}1", f"{t}2", name, *(f"{t}{q}" for q in range(4, 12) if f"{t}{q}" != name)]
            order += [f"{t}3"] if name != f"{t}3" and len(order) < 11 else []
            b.inns(f"m{i:02d}", no, t, o, [(p, runs if q == 2 else 20 if q < 7 else 6, max(runs * 5 // 7, 4) if q == 2 else 15 if q < 7 else 6, q < 8) for q, p in enumerate(order)])
            b.bowl(f"m{i:02d}", no, o, t, [(f"{o}{q}", 24, 32, 1) for q in range(7, 12)])
    return b


# --------------------------------------------------------------------------- what a player is worth: one usual for a place in the order
def test_a_good_batter_at_a_place_isnt_said_to_cost_runs():
    """A small competition where the players who usually bat at 3 had done badly and the others who came in there well: somebody averaging 52 there "cost 2.6 runs", because what to expect started at
    the first figure and was set against the second."""
    def third(t, k):
        if k % 3 == 2:                               # (every third match the usual no. 6 comes in at 3, and makes plenty)
            return f"{t}6", 60
        return 52 if t == "A" else 12
    c = _league(24, third).career()
    u, L = WO.usual(c, "Some League"), WO.levels(c, "Some League")
    raw = 12.0
    assert u["slot"].avg[3] > 2 * raw                # (the two figures lie far apart)
    assert L.bat_all["A3"] > 0 > L.bat_all["B3"], L.bat_all[["A3", "B3"]]


def test_somebody_nobody_knows_is_worth_about_nothing_in_their_own_place():
    """What everybody starts from at a place is what's made there, with little behind it: so a player without a record is worth about nothing, wherever they bat."""
    c = _league(12, lambda t, k: (f"{t}6", 70) if k % 2 else 5).career()
    u = WO.usual(c, "Some League")
    for k in range(1, 9):                            # (nobody is out below that in these)
        a, b = u["place"].loc[k], u["slot"].loc[k]
        assert abs(a.avg - b.avg) <= .15 * b.avg and abs(a.rpb - b.rpb) <= .15 * b.rpb, k


def test_nobody_is_new_in_a_career_that_has_only_begun():
    """A new batter is expected to start slowly; but in a career's first season everybody has few innings here, and they aren't new."""
    c = _league(24).career()
    assert WO.came_later(c, "Some League") == set()
    L, u = WO.levels(c, "Some League"), WO.usual(c, "Some League")
    assert abs(L.avg["B1"] / u["slot"].avg[1] - 1) < .03
    b = _league(24)
    b.match("late", "2028-01-01", "A", "B", section="Some League", fmt="T20", level="Franchise", winner="A")
    b.inns("late", 1, "A", "B", [("Fresh Face", 20, 15, True), ("A2", 20, 15, True)])
    late = b.career()
    assert WO.came_later(late, "Some League") == {"Fresh Face"}
    assert WO.levels(late, "Some League").avg["Fresh Face"] < WO.levels(late, "Some League").avg["B1"]


# --------------------------------------------------------------------------- the scout's verdict
def _rated(monkeypatch, bat: dict, bowl: dict, name: str) -> dict:
    """The report of `name` where these are the overalls out of 20 of everybody rated there."""
    from ccstats import whatfor as WF
    attrs = [*dict.fromkeys(AT.BAT + AT.BOWL)]
    frame = lambda d, col: pd.DataFrame({"overall": d, "place": pd.Series(d, dtype=float).rank(ascending=False, pct=True), col: 200, "s_n": 0, **dict.fromkeys(attrs, 10)})      # noqa: E731
    t = {"bat": frame(bat, "innings"), "bowl": frame(bowl, "balls"), "kind": "t20"}
    t["bowl"]["innings"] = 200
    t["bat"]["balls"] = 5000
    t["bowl"]["balls"] = 5000
    monkeypatch.setattr(AT, "table", lambda c, s: t)
    one = lambda d: round(float(d[name]), 1) if name in d else None      # noqa: E731
    monkeypatch.setattr(AT, "player", lambda c, s, n: dict(bat=[dict(name="Average", score=10, text="")] if name in bat else [], bowl=[dict(name="Wickets", score=10, text="")] if name in bowl else [],
                                                          bat_overall=one(bat), bowl_overall=one(bowl), kind="t20", pool={}, short={}))
    monkeypatch.setattr(AT, "role_labels", lambda *a, **k: pd.DataFrame({"player": [], "role": []}))
    assert WF
    return AT.scout_report(_league(2).career(), "Some League", name)


def test_the_scouts_verdict_goes_by_the_job_a_player_is_best_at(monkeypatch):
    others = {f"P{k}": 4.0 + k for k in range(12)}
    got = _rated(monkeypatch, {**others, "Lyon": 18.0}, {**others, "Lyon": 3.1}, "Lyon")["verdict"]      # (an average of 69: was "a squad all-rounder: does a job")
    assert got.startswith("One of the best batters") and got.endswith("; bowls too (3.1 out of 20)."), got
    got = _rated(monkeypatch, {**others, "Both": 17.0}, {**others, "Both": 16.0}, "Both")["verdict"]
    assert got.startswith("One of the best all-rounders"), got


def test_nobody_is_one_of_the_best_below_the_middle(monkeypatch):
    got = _rated(monkeypatch, {"Only": 2.8, "X": 12.0}, {"Only": 8.7, "Y": 12.0}, "Only")["verdict"]
    assert got.startswith("A squad"), got
    got = _rated(monkeypatch, {"Only": 8.0, "X": 12.0}, {"Only": 9.0, "Y": 12.0}, "Only")["verdict"]
    assert got.startswith("A good, reliable"), got


# --------------------------------------------------------------------------- the words
def test_nobody_opens_the_bowling_in_only_nought_per_cent():
    c = _league(24).career()
    said = [t["why"] for p in ("A7", "A8", "A9", "A10", "A11") for t in TG.player_tags(c, list(c.matches.match_id), p, "t20", "bowl")]
    assert any(re.fullmatch(r"never opened the bowling in their \d+ spells", x) for x in said), said
    assert not [x for x in said if "only 0%" in x]


def test_a_side_ten_down_is_all_out(monkeypatch):
    plan = dict(none="", unit="over", bowlers=[dict(player="A7", job="bowl", overs=4, balls=24, runs=30, wickets=2.0, economy=7.5, average=15.0, new=True, spells=[])], kind="one", runs=268.0, wickets=9.8, usual=250.0, order=[], others=[],
                short="", used=[])
    seen = []
    monkeypatch.setattr(R9.BP, "plan", lambda *a: plan)
    for w in (9.8, 8.0):
        plan["wickets"] = w
        try:
            seen.append(R9.bowling_plan(None, "ODIs", "A")["total"])
        except KeyError as why:
            pytest.fail(f"the plan's shape has changed: {why}")
    assert seen == ["268 all out", "268 for 8"]
    b = Book()
    b.match("m", "2026-01-01", "A", "B", section="ODIs", fmt="ODI", winner="A")
    assert X.comeback(20.0, "A 266 all out")[1] == "a comeback from 20% at A 266 all out"


def test_goals_are_said_in_whole_sentences():
    b = Book()
    for k in range(3):
        b.match(f"m{k}", f"2024-05-{10 + k}", "England", "India", section="T20Is", fmt="T20I", winner="India")
        for no, (t, o) in enumerate((("England", "India"), ("India", "England")), start=1):
            b.inns(f"m{k}", no, t, o, [(f"{t}{q}", 20, 15, True) for q in range(1, 12)])
            b.bowl(f"m{k}", no, o, t, [(f"{o}{q}", 24, 20, 2) for q in range(7, 12)])
    c = b.career()
    none = FX.tracked(c, [], ("England",))
    say = lambda **g: FX.goal_progress(c, none, dict(team="England", format="T20I", id="g", **g))["text"]      # noqa: E731
    tons = [say(kind="hauls", player="England1", what="hundreds", target=n, season=2024) for n in (4, 1)]
    assert tons[0].startswith("0 of 4 hundreds") and tons[1].startswith("No hundred"), tons
    streak = say(kind="streak", what="wins", target=5, season=2024)
    assert "Best run that season: 0" not in streak, streak
    for text in (*tons, streak):
        assert text.endswith(".") and not text.endswith(".."), text
    assert GL


def test_then_and_now_counts_the_games_without_a_result():
    b = _league(12)
    b.match("wet", "2026-03-01", "A", "B", section="Some League", fmt="T20", level="Franchise", result="no result")
    d = TN.season(b.career(), "Some League", "A", "2026")
    assert d["no_result"] == 1 and d["matches"] == d["won"] + d["lost"] + d["drawn"] + d["tied"] + d["no_result"]


def test_the_best_place_isnt_one_where_nobody_ever_won():
    b = Book()
    for k in range(7):
        b.match(f"m{k}", f"2026-05-{10 + k}", "England", "India", section="Tests", winner="England", country="England")
    c = b.career()
    out = SG.venues(SG.results(c, "India", list(c.matches.match_id)), "India")
    assert out["host_lines"]["best"] == "no win anywhere yet"


def test_a_toss_at_a_place_nobody_has_played_at_is_said_once():
    c = _league(24).career()
    p = MPP.match_plan(c, list(c.matches.match_id), "A", "B", "the league", True, False)
    lines = p["toss"]["venues"]["Neutral"]["lines"]
    assert lines == ["No games on neutral grounds yet."]
    assert all(len(p["toss"]["venues"][v]["lines"]) == 3 for v in ("Home", "Away"))


def test_two_seasons_are_too_few_to_be_going_anywhere():
    """"Nothing is really going anywhere: it's the same game it was in 2027" stood over a card that said +86%."""
    chart = lambda n: [dict(id="rpo", label="Runs an over", dec=2, points=[dict(season=str(2027 + k), v=7 + 3.0 * k, matches=10) for k in range(n)])]      # noqa: E731
    few, many = IL.trends(chart(2)), IL.trends(chart(6))
    assert few["wall"]["tell"].startswith("Too early to say") and few["wall"]["cards"][0]["says"] == "too early"
    assert many["wall"]["cards"][0]["says"] == "going up" and "Too early" not in many["wall"]["tell"]


def test_a_gap_that_is_only_luck_is_said_to_be_luck():
    from ccstats import arc
    r = SimpleNamespace(job="bowl", own=-7.8, usual=4.2, diff=-12.0, verdict="on", from_start=False, first_n=1, last_n=3)
    assert arc.sentence(r, "Tests").endswith("over the same seasons: a gap no bigger than luck makes in so few innings, so on the usual curve.")
    near = SimpleNamespace(**{**vars(r), "own": 4.0, "diff": -.2})
    assert "luck" not in arc.sentence(near, "Tests")


# --------------------------------------------------------------------------- the second round of pictures
def test_no_chart_takes_another_charts_style_by_its_name():
    """The road of Next landmark was called "way" like the cards of How they get out, whose style squeezed it to nothing: every player's marker stood on the same spot, without a road. A class that is
    laid out on its own (`.x { … }`) isn't laid out again inside another block (`.y .x { display … }`), unless it's one of those that are meant to be."""
    rules: dict = {}
    for name in ("styles.css", "picks.css"):
        css = re.sub(r"/\*.*?\*/", "", (Path(__file__).parents[1] / "web" / "src" / name).read_text(encoding="utf-8"), flags=re.S)
        for heads, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            for one in heads.split(","):
                parts = re.split(r"[\s>+~]+", one.strip())
                if m := re.fullmatch(r"\.([\w-]+)", parts[-1]):
                    rules.setdefault(m[1], []).append((len(parts) > 1, body))
    both = {c for c, rs in rules.items()
            if any(not inner and re.search(r"(^|;)\s*(display|padding|justify-items|place-items|align-items|width|height|position|background)\b", b) for inner, b in rs)
            and any(inner and re.search(r"(^|;)\s*display:", b) for inner, b in rs)}
    # (nor a name for a measure that the charts' shared colours have: "--one", a width here and a colour there, made the greatest match the narrowest card)
    shared = set(re.findall(r'\["(--[\w-]+)" as string\]', (Path(__file__).parents[1] / "web" / "src" / "kit" / "boards.tsx").read_text(encoding="utf-8")))
    ours = set().union(*(re.findall(r"(?:^|[;{\s])(--[\w-]+)\s*:", (Path(__file__).parents[1] / "web" / "src" / n).read_text(encoding="utf-8")) for n in ("styles.css", "picks.css")))
    assert len(shared) > 10 and not shared & ours, shared & ours
    assert both <= {"mark", "bar", "sq", "cell", "savepic", "bd-in", "tl", "bd", "evn"}, both          # ("tl": a title that runs on in its line; "bd": four boards that share their rows; "evn": a column of words in the middle where one is on two lines)


def test_a_leap_is_said_the_same_way_in_every_message():
    """"2.7× at this level" in one message, "170% better than T Williamson" in the next."""
    from ccstats.depth import _better
    assert (_better(35), _better(170.4)) == ("35% better than", "2.7 times as good as")


def test_a_tie_for_the_most_is_said_of_each():
    assert SG.best_line([("A", 1), ("B", 1), ("C", 0)], fmt=lambda v: f"{v:.0f} win") == "A and B, 1 win each"
    assert SG.best_line([("A", 2), ("B", 1)]) == "A, 2"


def test_a_run_of_one_isnt_a_run():
    rs = [dict(date="2027-10-18"), dict(date="2027-10-20")]
    assert SG.run_said(rs, dict(start=0, end=0, n=1)) == "one win, 18 Oct 2027" and SG.run_said(rs, dict(start=0, end=1, n=2)) == "2 in a row, 18 Oct 2027 to 20 Oct 2027"


def test_what_wins_games_names_two_different_things():
    """"Make more big stands: the side that did has won 3 of 3 so far; make more big stands, 3 of 3." """
    from ccstats.loader import Career
    c, seen = Career.build("c", [(f.name, f.read_bytes()) for f in sorted((Path(__file__).parent / "fixtures").glob("*.txt"))]), 0
    for sec, g in c.matches.groupby("section"):
        got = IL.wins(c, list(g.match_id), [sec], sec)
        if got and "; " in got["tell"]:
            first, second = got["tell"].rstrip(".").split("; ")
            assert first.split(":")[0].split(" and you")[0].lower() != second.split(",")[0].lower(), got["tell"]
            seen += 1
    assert seen


def test_everybody_level_is_named():
    """Bengal, Kerala and Vidarbha had all won both their matches at Mumbai, and the first two were named."""
    b = Book()
    for k, opp in enumerate(("Bengal", "Kerala", "Vidarbha")):
        for j in range(2):
            b.match(f"{opp}{j}", f"2026-01-{1 + 2 * k + j:02d}", "Mumbai", opp, section="Some Shield", fmt="First-class", level="Domestic", winner=opp)
    tell = IL.own_home(b.career(), ["Some Shield"], "Mumbai", ["Mumbai"], "Some Shield")["tell"]
    assert tell.startswith("At home, Bengal (0–2), Kerala (0–2) and Vidarbha (0–2) have the better of them"), tell


def test_the_calendar_says_what_its_own_letters_stand_for():
    from server.seasonpage import _letters
    day = lambda *f: pd.DataFrame({"format": f})      # noqa: E731
    assert _letters(day("First-class", "T20"), None) == " FC = first-class, 20 = T20." and _letters(day("Test"), day("List A")) == " T = Test, LA = one-day (List A)."


def test_a_side_is_told_how_many_matches_it_really_needs():
    """England had played six and were told they "need 3 matches"."""
    c = _league(24).career()
    from ccstats import xray as XR
    assert XR.needed(c, list(c.matches.match_id), "A") == (8, 12) and XR.needed(c, ["m00", "m01"], "D") == (3, 0)
    said = R9.xray(c, "A", "Some League", ["1999"])["none"]
    assert said == ""
    few = _league(3).career()
    assert "it takes 3 matches in 2026" in R9.xray(few, "D", "Some League")["none"]


def test_a_batter_got_out_isnt_never_out(monkeypatch):
    """"Never out here yet · got here 4 times, out here 3", and "the best way in: run out" where no way stood out."""
    from server import playerlook as PLK
    stage = lambda out, way=None: dict(reached=8, out=out, past=80.0, past_usual=74.0, best=way)      # noqa: E731
    monkeypatch.setattr(PLK, "mine_of", lambda *a: pd.DataFrame({"runs": [1]}))
    monkeypatch.setattr(PLK.WK, "kind", lambda *a: "multi")
    luck = dict(way="run out", n=1, share=.33, usual=.07, surprise=1.0)
    monkeypatch.setattr(PLK.BL, "stages", lambda *a: [stage(0), stage(3, luck), stage(3)])
    p = PLK.plan(None, ["Tests"], "X")
    assert p["best"] == "nothing stands out yet" and "could all be luck" in p["tell"]
    monkeypatch.setattr(PLK.BL, "stages", lambda *a: [stage(0), stage(6, dict(luck, n=4, share=.67, surprise=3.0)), stage(3)])
    assert "4 of 6" in PLK.plan(None, ["Tests"], "X")["best"]


def test_a_fall_that_ends_nothing_isnt_a_rescue():
    from ccstats import trouble as TR
    assert (TR.rescues(_league(24).career(), [f"m{i:02d}" for i in range(24)]).runs >= TR.RESCUE_LEAST).all()


def test_a_bowlers_best_match_isnt_the_one_where_the_side_took_fewest():
    """2/64 of a side's 4 wickets was a better day than 2/36 of its 10."""
    from ccstats import marks as MK
    b = Book()
    for k, (wk, conceded) in enumerate(((10, 36), (4, 64))):
        b.match(f"m{k}", f"2026-01-{1 + k:02d}", "A", "B", section="ODIs", fmt="ODI", winner="A", series="s", no=k + 1, length=2)
        b.inns(f"m{k}", 1, "B", "A", [(f"B{q}", 24, 30, q <= wk) for q in range(1, 12)], balls=300)
        b.bowl(f"m{k}", 1, "A", "B", [("A7", 60, conceded, 2), ("A8", 240, 264 - conceded, wk - 2)])
        b.inns(f"m{k}", 2, "A", "B", [(f"A{q}", 24, 24, q <= 7) for q in range(1, 12)], balls=264)
        b.bowl(f"m{k}", 2, "B", "A", [(f"B{q}", 66, 66, 1) for q in range(8, 12)])
    s = MK.series_marks(b.career())
    assert s[s.player == "A7"].best.iloc[0].startswith("2/36, 2 of the 10 wickets")


def test_two_innings_of_a_match_are_never_said_as_one():
    """The best of a Test read "218 (346)" for 142 and 76, and "0/97 (21.0 ov)"."""
    from ccstats import teamreport as TRP
    b = Book()
    b.match("m", "2026-01-01", "A", "B", winner="A")
    for no, (t, o, k) in enumerate((("A", "B", 142), ("B", "A", 20), ("A", "B", 76), ("B", "A", 20)), start=1):
        b.inns("m", no, t, o, [(f"{t}{q}", k if q == 1 else 10, 30, q < 11) for q in range(1, 12)])
        b.bowl("m", no, o, t, [(f"{o}{q}", 30 + 2 * q, 40, 2) for q in range(7, 12)])
    best = dict((p, f) for p, f, _ in TRP.match_card(b.career(), "m", "A")["best"])
    assert best["A1"] == "142 (30) & 76 (30)"
    worst = {f for _, f, _ in TRP.match_card(b.career(), "m", "A", top=11)["best"]}
    assert "10 (30) & 10 (30) · 2/40 (7.2 ov) & 2/40 (7.2 ov)" in worst, worst


def test_a_side_level_both_ways_isnt_better_one_way():
    """"Mumbai win more often batting first", from 1 of 3 each way."""
    from server import teampage as TPG
    b = _league(24)
    c = b.career()
    note = TPG.page(c, "Some League", "", "A", "", "How they win")["body"]["bat_first"]["table"]["note"]
    rec = c.matches[(c.matches.home == "A") | (c.matches.away == "A")]
    first = c.innings[(c.innings.innings_no == 1) & c.innings.match_id.isin(rec.match_id)].set_index("match_id").team
    won = rec.set_index("match_id").winner == "A"
    one, two = won[first == "A"], won[first != "A"]
    assert ("more often" in note) == (min(len(one), len(two)) >= 5 and round(one.mean() * 100) != round(two.mean() * 100)), note


def test_the_average_team_away_is_of_sides_away():
    """With Away picked, "average team 7%" for the tail came from everybody's games everywhere; away sides' tails made 4%."""
    from server import teampage as TPG
    from ccstats import analysis as AN
    c = _league(24).career()
    m = c.matches
    got = TPG.page(c, "Some League", "", "A", "away", "Overview")["body"]["deepest"]["shares"]
    each = [AN.batting_depth(c, m[(m.away == t) & ~m.neutral].match_id, t).set_index("group").share for t in sorted(set(m.home) | set(m.away))]
    for r in got:
        assert abs(r["ref"] - sum(x[r["label"]] for x in each) / len(each)) < 0.01


def test_a_tie_is_a_game_with_a_lead_too():
    """What a first-innings lead is worth left tied games out: "won 73% of 15 games" of 16, one of them a tie."""
    from ccstats import bigpicture as BP
    from fakecareer import Book
    from server import insightspage as IP
    from test_round8 import _career
    b = Book()
    for k, (winner, res) in enumerate((("A", "win"), ("", "tie"), ("", "draw"), ("A", "win"))):
        b.match(f"m{k}", f"2030-01-0{k + 1}", "A", "B", section="Shield", fmt="First-class", level="Domestic", winner=winner, result=res)
        b.inns(f"m{k}", 1, "A", "B", [("a", 300, 400, True)])
        b.inns(f"m{k}", 2, "B", "A", [("b", 150, 400, True)])
    c = _career(b)
    t = BP.lead_table(c, c.matches.match_id)
    r = t["rows"][0]
    assert t["ties"] and (r["games"], r["won"], r["drawn"], r["lost"], r["tied"]) == (4, 50.0, 25.0, 0.0, 25.0)
    shown = IP._lead(c, ["Shield"], [])["tiles"][0]["table"]
    assert shown["cols"][-1] == "Tied" and shown["rows"][0][-1] == "25%"


def test_an_average_nobody_has_is_never_said():
    """"averages – overall" after a hundred, "where others who open average –", for somebody never out or a career with one opener."""
    import re
    from pathlib import Path
    for f, a, need in (("playerpage.py", "averages {fmt(ah.average.iloc[0])} overall", "== ah.average.iloc[0]"), ("playerlook.py", "where others who open average", 'op["usual"] is not None')):
        line = next(x for x in Path(__file__).parent.parent.joinpath("server", f).read_text(encoding="utf-8").splitlines() if a in x)
        assert need in line, re.sub(r"\s+", " ", line)[:200]


def test_the_usual_score_at_a_wicket_is_one_they_have_had():
    """"Usually 178/8", highest 156: of six innings only the two poorest lost eight. The list ends before such a wicket."""
    from ccstats import aim as AIM
    from fakecareer import Book
    from test_round8 import _career
    b = Book()
    good, poor = [40, 90, 150, 170, 180], [10, 30, 60, 80, 100, 110, 120]
    for k, falls in enumerate((good, good, good, good, poor, poor)):
        b.match(f"m{k}", f"2030-01-0{k + 1}", "A", "B", section="ODIs", fmt="ODI", winner="A")
        b.inns(f"m{k}", 1, "A", "B", [("a", falls[-1], 100, True)])
        b.inns(f"m{k}", 2, "B", "A", [("b", 100, 100, True)])
    c = _career(b)
    c.fow = pd.DataFrame([dict(match_id=f"m{k}", innings_no=1, team="A", opposition="B", wicket=w, score=s) for k, falls in enumerate((good, good, good, good, poor, poor)) for w, s in enumerate(falls, 1)])
    u = AIM.usual_by_wicket(c, set(c.matches.match_id), "A")
    assert len(u) and (u.usual <= u.best).all() and (u.usual >= u.worst).all(), u
    assert int(u.wicket.max()) < 7


def test_every_meaningful_colour_has_one_for_words_that_can_be_read():
    """Deep check 43 (30 December): "won" in green and "lost" in red were 3.1 to 1 on every light page: a bar's colour, never deep enough for words. Each has its own for words: 4.5 to 1 on every ground of
    all 32 looks; and a word is never written in a mark's colour."""
    from ccstats.colours import TEAM_COLOURS, contrast
    from server.theme import tokens
    for nation in (None, *TEAM_COLOURS):
        t = tokens(nation)
        for k in ("win_t", "loss_t", "blue_t", "orange_t", "warm_t", "grey_t", "gold_t", "led", "ink", "soft", "dim"):
            assert min(contrast(t[k], t[g]) for g in ("page", "tile", "tile2")) >= 4.5, (nation, k)
    src = Path(__file__).parents[1] / "web" / "src"
    marks = "win|loss|blue|orange|warm|grey|gold"
    css = [f"{n}: {m[0]}" for n in ("styles.css", "picks.css") for m in re.finditer(rf"[^;{{}}]*(?<![-\w])color: var\(--({marks})\)", (src / n).read_text(encoding="utf-8"))]
    assert not css, css
    drawn = [f"{f.name}: {m[0]}" for f in src.rglob("*.tsx") for m in re.finditer(rf"(?:Style: \{{ ?)?(?<![-\w])color: (?!alpha|inkOn|asWords)[^,}}]*\bt\.({marks})\b[^,}}]*", f.read_text(encoding="utf-8"))
             if not re.search(r"(item|line|area)Style: \{[^}]*$", f.read_text(encoding="utf-8")[max(0, m.start() - 60):m.start() + 12])]
    assert not drawn, drawn


def test_the_readable_check_tells_a_faint_word():
    """The check itself (tools/deepcheck/readable.py): grey on white found, black on white not; a half see-through word by what's left of it; big words by their own measure."""
    import sys
    sys.path.insert(0, str(Path(__file__).parents[1] / "tools" / "deepcheck"))
    import readable as R
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (400, 200), "#ffffff")
    ImageDraw.Draw(img).rectangle((10, 10, 60, 20), fill="#999999")
    word = lambda c, o=1, px=14: [[10, 8, 100, 20, c, o, px, 400, "x", "word", ""]]  # noqa: E731
    assert [f["what"] for f in R.judge(word("rgb(153, 153, 153)"), img)] == ["faint"]
    assert not R.judge(word("rgb(0, 0, 0)"), img) and [f["what"] for f in R.judge(word("rgb(0, 0, 0)", 0.3), img)] == ["faint"]
    assert not R.judge(word("rgb(130, 130, 130)", 1, 30), img) and [f["what"] for f in R.judge(word("rgb(0, 0, 0)", 1, 11), img)] == ["small"]


def test_the_likeliest_shape_is_the_likeliest():
    """A chase won from where nobody wins (30 December): every step of the search was held short after it, a short step gains little, and the search took that for the top: chances 0.6% off."""
    from ccstats import winmodel as WM
    worst = 0.0
    for seed, pull in ((9, 3.0), (1, 3.0), (6, 30.0), (9, 30.0)):                 # (where the search as it was stopped 0.3% short)
        rnd = np.random.default_rng(seed)
        x = np.column_stack([rnd.normal(0, 0.5 if seed != 1 else 1.2, 300), rnd.uniform(0, 1, 300), rnd.normal(0, 0.3, 300)])
        start = WM.SHAPE["one", 2]
        y = (rnd.uniform(0, 1, 300) > WM._chasing(start, x)[:, 0]).astype(int)
        x[:20], y[:20] = np.column_stack([rnd.uniform(-8, -3, 20), rnd.uniform(0, 1, 20), rnd.normal(0, 0.5, 20)]), 0      # (won from nowhere)
        p, _ = WM.learn(WM._chasing, x, y, start, pull)
        cost = lambda q: -WM.EACH * np.log(np.maximum(WM._chasing(q, x)[np.arange(300), y], 1e-9)).sum() + pull / 2 * ((q - start) ** 2).sum()  # noqa: E731,B023
        slope = np.array([(cost(p + h) - cost(p - h)) / 2e-5 for h in np.eye(len(p)) * 1e-5])
        worst = max(worst, float(np.abs(slope).max()))
    assert worst < 0.05, worst


def test_no_mark_against_sides_never_met():
    """The Hundred, 30 December: 15 out of 20 "against the best" beside "no innings against the stronger half yet"."""
    from ccstats import attributes as AT
    from fakecareer import Book
    from test_round8 import _career
    b, k = Book(), 0
    # (A and B, the stronger half, meet C and D; C's new batter plays only D)
    for a, z in (("A", "C"), ("B", "D"), ("A", "D"), ("B", "C"), ("C", "D"), ("D", "C"), ("C", "D"), ("D", "C"), ("C", "D"), ("D", "C"), ("C", "D")):
        k += 1
        b.match(f"m{k}", f"2030-01-{k:02d}", a, z, section="T20Is", fmt="T20I", winner=a)
        for no, (t, o) in enumerate(((a, z), (z, a)), 1):
            who = [("new", 30 + k, 20, True)] if t == "C" and o == "D" else []
            b.inns(f"m{k}", no, t, o, [*who, (f"{t}1", 25 + k, 20, True), (f"{t}2", 10 + 2 * k, 15, True)])
            b.bowl(f"m{k}", no, o, t, [(f"{o}3", 24, 30, 2)])
    t = AT.table(_career(b), "T20Is")
    bt = t["bat"]
    assert "new" in bt.index and bt.loc["new", "s_n"] == 0
    assert bt.loc[bt.s_n == 0, "Against the best"].isna().all() and bt.loc[bt.s_n > 0, "Against the best"].notna().all()


def test_an_edge_reads_right_beside_the_averages():
    """"Under 9.0" over a side they average 9.0 against (9.0 and 9.05, 30 December): the edge is said a tenth higher."""
    from fakecareer import Book
    from server import playerlook as PL
    from test_round8 import _career
    b = Book()
    # (117 for 11.25... : own 10.4 = 104 for 10; 9.0 against C)
    for k, (opp, runs, out) in enumerate([("C", 9, True), ("C", 9, True), ("B", 11, True), ("B", 11, True), ("B", 11, True), ("B", 11, True), ("B", 11, True), ("B", 11, True), ("B", 10, True), ("B", 10, True)]):
        b.match(f"m{k}", f"2030-01-{k + 1:02d}", "A", opp, section="ODIs", fmt="ODI", winner="A")
        b.inns(f"m{k}", 1, "A", opp, [("me", runs, 20, out), ("other", 60, 60, True)])
        b.inns(f"m{k}", 2, opp, "A", [("x", 50, 60, True)])
    d = PL.against(_career(b), ("ODIs",), "me", None)
    r = next(q for q in d["rows"] if q["team"] == "C")
    edge = float(d["shelves"][3]["says"].split()[-1])
    assert abs(d["own"] - 10.4) < 0.01 and r["average"] == 9.0
    assert (r["shelf"] == 3) == (9.0 < edge), (r, d["shelves"])


def test_a_record_holders_name_keeps_its_brackets(monkeypatch):
    """A name that plays for two sides is written with its side: the record said "K Starc, Yorkshire), 2027" (30 December)."""
    from server import leaderlook as LK
    row = dict(record=177, usual=25.0, need=137.0, chance=0.4, so_far=41, left=1, matches=3, projected=66, by=1, player="A Conway", team="Kent")
    for said, want in (("K Starc (Yorkshire) (2027)", "K Starc (Yorkshire), 2027"), ("C Green (2027)", "C Green, 2027"), ("C Green (2027–28)", "C Green, 2027–28")):
        monkeypatch.setattr(LK.LL, "it_would_take", lambda *a, said=said: {"runs": pd.DataFrame([dict(row, record_holder=said)])})
        assert LK.takes(None, "ODIs", None)[0]["holder"] == want


def test_two_averages_written_alike_are_level():
    """"Under the average batter wherever they've batted so far; closest at no. 9: at 6.0, against 6.0 ... counted as −1%" (30 December): level with it."""
    from server import playerpage as PG
    for mine, usual, edge, want in ((6.0, 6.03, -0.56, "Best at no. 9"), (6.0, 6.4, -6.3, "Under the average batter"), (6.0, 5.9, 1.7, "Best at no. 9")):
        said = PG.best_words(dict(position=9, runs=6, innings=2, average=mine, all_average=usual, edge=edge, small=True), [])
        assert said.startswith(want), said
        assert ("level with it" in said) == (mine == 6.0 and usual == 6.03), said



# --------------------------------------------------------------------------- what the runs of 30 December found (careers 64850 to 64889)
def test_two_places_exactly_as_good_are_told_apart_by_what_they_rest_on():
    """20.0 against 28.57 and 22.5 against 32.14: 0.7 of the usual both times, and the one "best" was so by three thousandths of a per cent."""
    t = pd.DataFrame([dict(position=2, innings=2, runs=40, average=20.0, all_average=200 / 7, edge=-30.0), dict(position=3, innings=3, runs=45, average=15.0, all_average=150 / 7, edge=-30.004),
                      dict(position=5, innings=2, runs=40, average=20.0, all_average=200 / 7, edge=-29.99)])
    for order in ([0, 1, 2], [2, 1, 0], [1, 2, 0]):
        assert AT.best_of(t.iloc[order])["position"] == 3                # (three innings against two)
        assert AT.best_of(t.iloc[[k for k in order if k != 1]])["position"] == 2


def _moved() -> Book:
    """Two seasons of a county league: `gone` plays for A in the first and for B in the second; A's last matches are all of the first."""
    b = Book()
    def match(k, day, x, y, sec="County League", level="Domestic", first="gone", second="b1"):
        b.match(f"g{k:02d}", day, x, y, section=sec, fmt="List A", level=level, winner=x, season=day[:4])
        for no, (t, o, one) in enumerate(((x, y, first), (y, x, second)), start=1):
            b.inns(f"g{k:02d}", no, t, o, [(one, 40, 40, True), *((f"{t}{q}", 20, 20, True) for q in range(2, 12))])
            b.bowl(f"g{k:02d}", no, o, t, [(f"{o}{q}", 60, 50, 2) for q in range(7, 12)])
    for k in range(6):
        match(k, f"2030-05-{k + 1:02d}", "A", "B" if k % 2 else "C")
    for k in range(6, 10):
        match(k, f"2031-05-{k:02d}", "B", "C", first="gone", second="c1")
    match(20, "2031-06-01", "A", "Z", sec="Winter Bash", level="Franchise", first="stays", second="z1")
    return b


def test_a_player_who_has_changed_sides_isnt_still_theirs():
    """Yorkshire's "players they pick now" had a batter who'd been Somerset's for a season, with their runs for Somerset."""
    from ccstats import matchplan as MP
    from ccstats import preview as PV
    from ccstats import scouting as SC
    from ccstats import stillplaying as SP
    from server import previewpage as PP
    c = _moved().career()
    ids = list(c.matches[c.matches.section == "County League"].match_id)
    assert SP.gone(c, "A", ids) == {"gone"} and not SP.gone(c, "B", ids)
    assert "gone" not in set(MP.current_side(c, ids, "A").player) and "A2" in set(MP.current_side(c, ids, "A").player)
    assert "gone" not in PV.recent_xi(c, ids, "A", games=5) and "gone" not in PP._current(c, ids, "A") and "gone" not in SC._latest_side(c, "A", "County League")[1]
    assert "gone" in set(MP.current_side(c, ids, "B").player)
    # (as it would have looked before they moved)
    then = list(c.matches[(c.matches.section == "County League") & (c.matches.season == "2030")].match_id)
    assert "gone" in set(MP.current_side(c, then, "A").player)


def test_nobody_changes_country():
    """Two with the same printed name, one for each country: neither has left."""
    from ccstats import stillplaying as SP
    b = Book()
    for k, (x, y) in enumerate((("India", "England"), ("England", "Kenya"))):
        b.match(f"i{k}", f"2030-0{k + 1}-01", x, y, section="ODIs", fmt="ODI", level="International", winner=x)
        for no, (t, o) in enumerate(((x, y), (y, x)), start=1):
            b.inns(f"i{k}", no, t, o, [("J Singh" if t == x else f"{t}1", 40, 40, True), *((f"{t}{q}", 20, 20, True) for q in range(2, 12))])
            b.bowl(f"i{k}", no, o, t, [(f"{o}{q}", 60, 50, 2) for q in range(7, 12)])
    assert not SP.gone(b.career(), "India")


def test_a_winning_score_wins_more_than_half():
    """"From 170–179 upwards the side batting first wins more often than not: 50% (2 of 4) in that band"."""
    from ccstats import insights as I
    t = pd.DataFrame([dict(band=f"{lo}–{lo + 9}", low=lo, matches=n, won=w, win_pct=w / n * 100) for lo, n, w in ((150, 4, 3), (160, 5, 1), (170, 4, 2), (180, 8, 7), (190, 2, 1), (200, 10, 9))])
    got = I.winning_from(t)
    assert (got["row"].low, got["matches"], got["won"]) == (180, 20, 17) and got["pct"] == 85
    assert I.winning_from(t[t.low < 180]) is None                       # (170 to 179 is the highest, and wins only half)
    s = t.assign(stronger_n=t.matches, stronger_pct=t.win_pct)
    assert I.winning_from(s, "stronger_pct", "stronger_n", None)["row"].low == 180


def test_one_ball_is_a_ball():
    """"0/6 (1 balls)" in The Hundred's records."""
    from ccstats import records as RC
    b = Book()
    b.match("h1", "2030-08-01", "A", "B", section="The Hundred", fmt="The Hundred", level="Franchise", winner="A")
    for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
        b.inns("h1", no, t, o, [(f"{t}{q}", 12, 9, True) for q in range(1, 12)])
        b.bowl("h1", no, o, t, [(f"{o}1", 1, 6, 1), (f"{o}2", 20, 20, 1), (f"{o}3", 20, 30, 0)])
    c = b.career()
    c.innings["counted_in_balls"] = True
    c.bowling["counted_in_balls"] = True
    said = list(RC.records(c, ["h1"])["Best bowling in an innings"]["value"])
    assert said == ["1/6 (1 ball)"] * 2 + ["1/20 (20 balls)"] * 2         # (and 0/30 is nobody's best bowling: find 461)


def test_a_date_is_written_one_way_on_every_page():
    """Find 392: half the pages said "08 Nov 2027" and the charts beside them "8 Nov 2027". One helper writes them all now, and nothing else may."""
    import datetime as dt
    import pathlib
    import re

    import pandas as pd

    from ccstats.stats import on_day
    assert on_day(pd.Timestamp("2027-11-08")) == on_day("2027-11-08") == on_day(dt.date(2027, 11, 8)) == "8 Nov 2027" and on_day("2027-11-28", "%b") == "28 Nov"
    assert on_day(pd.NaT) == ""
    root = pathlib.Path(__file__).resolve().parents[1]
    loose = [(f.name, n, line.strip()[:120]) for d in ("server", "ccstats") for f in sorted((root / d).glob("*.py")) for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), start=1)
             if re.search(r"%d %[bB]", line) and not re.search(r"lstrip\(.0.\)|replace\(. 0., . ., 1\)", line)]
    assert not loose, loose

"""What the deep checks found (design/deepcheck/finds.md), each with a test of its own and, where there can be more of its kind, one for the kind."""

from __future__ import annotations

import re
from types import SimpleNamespace

import pandas as pd
import pytest

import longcareer as LC
from ccstats import extras as E
from ccstats import hall as H
from ccstats import partnerships as PS
from ccstats import winprob as WP
from ccstats.loader import Career
from ccstats.stats import high_text, plain, signed_num, signed_pct
from fakecareer import Book, side
from server import comparepage as CPg
from server import leaderspage as LP
from server import playerpage as PP
from server import teampage as TPG
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def cards():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons of every kind of cricket (1,278 matches)."""
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


# --------------------------------------------------------------------------- 3 and 4 · sides that play different mixes of formats
def _three_sides():
    """Three sides as good as each other in both formats: A plays T20Is and Tests, B T20Is only, C Tests only. Every T20I innings 150/5 off 120 with 5 extras, every Test one 300/10 with 20."""
    b, n = Book(), 0
    for x, y, fmt, sec, games in (("A", "B", "T20I", "T20Is", 6), ("B", "D", "T20I", "T20Is", 6), ("A", "C", "Test", "Tests", 4), ("C", "D", "Test", "Tests", 4)):
        for g in range(games):
            n += 1
            mid, win = f"m{n:02d}", (x, y)[g % 2]
            b.match(mid, f"2026-{1 + n % 12:02d}-{1 + n % 27:02d}", x, y, section=sec, fmt=fmt, winner=win)
            for no, (t, o) in enumerate(((x, y), (y, x)) * (2 if fmt == "Test" else 1), start=1):
                extra = 5 if fmt == "T20I" else 20
                w, runs = (5, 145) if fmt == "T20I" else (10, 280)
                bats = [(f"{t}{k}", runs // 11 + (runs % 11 if k == 1 else 0), 120 // 11 + 1 if fmt == "T20I" else 40, k <= w) for k in range(1, 12)]
                b.inns(mid, no, t, o, bats, extras=extra)
                b.bowl(mid, no, o, t, [(f"{o}{k}", 24 if fmt == "T20I" else 88, (runs + extra) // 5, w // 5) for k in range(7, 12)])
    c = b.career()
    c.innings["extras"] = c.innings.match_id.map(lambda i: 5 if c.matches.set_index("match_id").format[i] == "T20I" else 20)
    c.innings["wides"] = c.innings.extras
    return c


def test_sides_as_good_as_each_other_read_level_whatever_mix_they_play():
    c = _three_sides()
    for team in ("A", "B", "C"):
        d = TPG.page(c, "T20Is|Tests", "", team, "", "Overview")
        body = d["body"]
        disc = body["discipline"]
        assert disc["share"] and {round(r["extras"], 6) for r in disc["rows"]} == {100.0} and {r["place"] for r in disc["rows"]} == {1}, disc
        t = body["every_team"]
        at = [t["cols"].index(x) for x in ("Runs/wkt", "Conceded/wkt", "Run rate", "Econ")]
        assert {r[i] for r in t["rows"] for i in at} == {"0%"} and "same competitions" in t["note"], t["rows"]
    # one format by itself: the plain figures
    d = TPG.page(c, "Tests", "", "A", "", "Overview")
    body = d["body"]
    assert not body["discipline"]["share"] and {r["extras"] for r in body["discipline"]["rows"]} == {40.0}          # (two innings of 20 a match)


def test_your_side_is_always_among_the_twelve():
    """Fourteen sides, the last of them the one that gives most away: its own page's list of twelve has it, with its place."""
    b, sides, n = Book(), [f"Side {k:02d}" for k in range(1, 15)], 0
    for gap in (1, 3, 5):
        for k, x in enumerate(sides):
            y, n = sides[(k + gap) % 14], n + 1
            mid = f"d{n:02d}"
            b.match(mid, f"2030-{1 + n // 28:02d}-{1 + n % 28:02d}", x, y, section="T20 Blast", fmt="T20", winner=x)
            for no, (t, o) in enumerate(((x, y), (y, x)), start=1):
                b.inns(mid, no, t, o, [(f"{t} {q}", 12, 11, q < 7) for q in range(1, 12)], extras=int(o[-2:]))
                b.bowl(mid, no, o, t, [(f"{o} {q}", 24, 28, 1) for q in range(7, 12)])
    c = b.career()
    c.innings["extras"] = c.innings["wides"] = c.innings.opposition.str[-2:].astype(int)
    table = E.discipline(c, list(c.matches.match_id))
    assert len(table) == 14 and table.team.iloc[-1] == "Side 14"
    rows = TPG.page(c, "T20 Blast", "", "Side 14", "", "Overview")["body"]["discipline"]["rows"]
    assert len(rows) == 12 and rows[-1]["team"] == "Side 14" and rows[-1]["place"] == 14, rows


# --------------------------------------------------------------------------- 6 · no stand of nobody
def test_every_stand_had_two_batters_in_it(cards, two):
    """A wicket with the last ball of an innings leaves one batter: the next stand never was. Every stand on the site has two who could have batted in it, in every innings there is."""
    for c in (cards, two):
        s = PS.stands(c, c.matches.match_id)
        last = s.sort_values("wicket").groupby(["match_id", "innings_no"]).tail(1).set_index(["match_id", "innings_no"])
        b = c.batting[c.batting.did_bat]
        n = b.groupby(["match_id", "innings_no"]).agg(batted=("player", "size"), out=("out", "sum"))
        x = last.join(n)
        none = x[x.unbroken.astype(bool) & (x.runs == 0) & (x.batted - x.out < 2)]
        assert none.empty, none.head()
        assert (x.wicket <= x.batted).all()


def test_no_stand_after_a_wicket_with_the_last_ball():
    def book(last_two_in: bool):
        b = Book()
        b.match("t", "2026-01-01", "A", "B", section="T20Is", fmt="T20I", winner="A")
        # 40 for the first wicket, 30 for the second; the third falls with the last ball of the innings, at 90
        bats = [("A1", 25, 30, True), ("A2", 35, 40, True), ("A3", 20, 30, True), ("A4", 10, 20, False)] + ([("A5", 0, 0, False)] if last_two_in else [])
        b.inns("t", 1, "A", "B", bats).inns("t", 2, "B", "A", [("B1", 10, 20, False), ("B2", 10, 20, False)])
        c = b.career()
        c.fow = pd.DataFrame([dict(match_id="t", innings_no=1, team="A", wicket=w, score=s) for w, s in ((1, 40), (2, 70), (3, 90))])
        return PS.stands(c, ["t"])
    a, z = book(False), book(True)
    a, z = a[a.team == "A"], z[z.team == "A"]
    assert list(a.wicket) == [1, 2, 3] and list(a.runs) == [40, 30, 20]
    assert list(z.wicket) == [1, 2, 3, 4] and list(z.runs) == [40, 30, 20, 0] and bool(z.unbroken.iloc[-1])


# --------------------------------------------------------------------------- 7 and 8 · whose colour, whose logo
def test_the_fight_card_knows_which_player_is_yours(two):
    d = CPg.compare_page(two, dict(section="T20Is"), ["India"])
    assert len(d["yours"]) == len(d["players"]) and d["yours"] == [t == "India" for t in d["fight"]["teams"]]
    names = list(dict.fromkeys(two.batting[two.batting.team == "India"].player))[:1] + list(dict.fromkeys(two.batting[two.batting.team == "Australia"].player))[:1]
    d = CPg.compare_page(two, dict(section="T20Is", players="|".join(names)), ["India"])
    assert d["yours"] == [True, False]


def test_the_holders_of_a_teams_record_have_their_logo(two):
    ids = list(two.matches.match_id[two.matches.section == "ODIs"])
    d = LP._timeline(two, ids, "", ["ODIs"], "", ["India"])
    sides = set(two.matches.home) | set(two.matches.away)
    seen = set()
    for name in d["names"]:
        t = LP._timeline(two, ids, name, ["ODIs"], "", ["India"])["table"]
        team = all(r[1] in sides for r in t["rows"])
        assert ("Team" in t["cols"]) == (not team) and (1 in t["badges"]) == team and all(len(r) == len(t["cols"]) for r in t["rows"]), name
        seen.add(team)
    assert seen == {True, False}


# --------------------------------------------------------------------------- 16 · a highest score with its star
def test_a_highest_score_made_out_and_not_out_has_its_star(two):
    assert high_text([34, 12, 34], [True, True, False]) == "34*" and high_text([34, 12], [True, False]) == "34"
    b = two.batting[two.batting.did_bat]
    b = b.assign(section=b.match_id.map(two.matches.set_index("match_id").section))
    top = b[b.runs == b.groupby(["section", "player", "position"]).runs.transform("max")]
    both = top.groupby(["section", "player", "position"]).out.nunique()
    both = both[both > 1].reset_index()                  # (a best score at a place made once out and once not out)
    assert len(both) > 3
    for sec, p in list(dict.fromkeys(zip(both.section, both.player)))[:12]:
        mine = b[(b.player == p) & (b.section == sec)]
        for r in PP.page(two, p, sec, "")["batting"]["positions"]["table"]:
            g = mine[mine.position == r["position"]]
            assert r["high"] == f"{int(g.runs.max())}{'' if g[g.runs == g.runs.max()].out.all() else '*'}", (sec, p, r["position"])


# --------------------------------------------------------------------------- 17 · all out
def test_the_win_chance_says_all_out_when_they_are(cards, two):
    """It said "heading for about nan" when the side batting first was all out (more than half of all matches), and "28 needed with 0 wickets in hand"."""
    seen = {"for": 0, "short": 0, "ahead": 0, "behind": 0}
    for c, ids in ((cards, list(cards.matches.match_id)), (two, list(two.matches.match_id[::9]))):
        for mid in ids:
            d = WP.match_line(c, mid)
            for r in d.itertuples():
                assert "nan" not in r.note and " 0 wickets in hand" not in r.note, (mid, r.note)
                assert (r.wickets >= 10) == r.note.startswith("all out"), (mid, r.label, r.note)
                for k in seen:
                    seen[k] += r.wickets >= 10 and bool(re.search(rf"\b{k}\b", r.note))
    assert min(seen.values()) > 3, seen
    inn = cards.innings.set_index(["match_id", "innings_no"]).runs
    for mid in cards.matches.match_id:
        for r in WP.match_line(cards, mid).itertuples():
            if r.innings_no == 1 and r.wickets >= 10:
                assert r.note.startswith(f"all out for {inn[mid, 1]}")


# --------------------------------------------------------------------------- 18 · numbers as they're read
def test_a_figure_has_one_sign_and_never_minus_nought():
    assert [plain(x) for x in (-0.04, -1.55, 24, None, float("nan"))] == ["0.0", "−1.6", "24.0", "–", "–"] and plain(-7.4, 0) == "−7"
    assert [signed_num(x) for x in (0.4, -0.4, 1234.6, -1234.6)] == ["0", "0", "+1,235", "−1,235"] and signed_num(-0.04, 1) == "0"
    assert [signed_pct(x) for x in (0.4, -0.4, 12, -12)] == ["0%", "0%", "+12%", "−12%"]


def test_what_somebody_still_needs_is_said_right_for_one():
    """ "1 wickets" on the way into the Hall of fame."""
    b = Book()
    need = next(v for _, r in H.routes("t20") for k, v in r.items() if k == "wickets")
    games = need - 1
    for g in range(games):
        mid = f"g{g:03d}"
        b.match(mid, f"20{26 + g // 300}-{1 + g // 28 % 12:02d}-{1 + g % 28:02d}", "A", "B", section="T20Is", fmt="T20I", winner="A")
        b.inns(mid, 1, "A", "B", side("A", [40, 60])).inns(mid, 2, "B", "A", side("B", [20, 60]))
        b.bowl(mid, 2, "A", "B", [("A9", 24, 20, 1)]).bowl(mid, 1, "B", "A", [("B9", 24, 40, 1)])
    d = H.next_in(b.career(), "T20Is")
    assert d.set_index("player").needs["A9"].startswith("1 wicket") and not d.needs.str.contains(r"\b1 (?:runs|wickets|Player of the Match awards)").any()


# --------------------------------------------------------------------------- every count goes through the shared words
def test_numbers_in_the_middle_of_a_sentence_have_their_comma(two):
    for tab in ("Overview",):
        d = TPG.page(two, "Tests|ODIs|T20Is", "", "India", "", tab)
        text = d["body"]["carry"]["for_"]
        got = [int(x.replace(",", "")) for x in re.findall(r"\(([\d,]+)", text)]
        b = two.batting[two.batting.did_bat & (two.batting.team == "India") & two.batting.match_id.isin(two.matches.match_id[two.matches.section.isin(["Tests", "ODIs", "T20Is"])])]
        assert got[0] == b.runs.sum() and f"{got[0]:,}" in text



# --------------------------------------------------------------------------- 20 · a side up close, every season: "the average side" was only the side's own opponents
def test_the_average_side_is_the_same_whichever_side_is_looked_at(two):
    """In one competition, every season picked: what the average side gets from each place in the order can't depend on whose page it is."""
    from server import upclose as UP
    for sec in ("ODIs", "Ranji Trophy"):
        m = two.matches[two.matches.section == sec]
        teams = sorted(set(m.home) | set(m.away))[:6]
        got = {t: UP.side(two, [sec], t, "all", [])["steps"]["rows"] for t in teams}
        for t in teams[1:]:
            assert [(r["position"], round(r["usual"], 6)) for r in got[t]] == [(r["position"], round(r["usual"], 6)) for r in got[teams[0]]], (sec, t)


def test_a_side_is_set_beside_a_season_it_played_in(two):
    """The seasons to pick from are the side's own: a side in only one of the seasons used to be set beside a season without a match ("2034 had 0")."""
    from server import teampage as TP
    from server import upclose as UP
    m = two.matches
    for sec in m.section.unique():
        here = m[m.section == sec]
        for t in sorted(set(here.home) | set(here.away))[:4]:
            own = sorted({str(s) for s, h, a in zip(here.season, here.home, here.away) if t in (h, a)}, reverse=True)
            assert TP.seasons_of(two, sec, t) == own
            p = UP.side(two, [sec], t, "all", []).get("pairs")
            assert p is None or {p["now"], p["before"]} <= set(own)


def test_the_longest_run_of_defeats_is_said_for_a_side_that_wins_nearly_always():
    """Thirteen runs of five wins and one of two defeats: the twelve longest runs are all of wins, and the sentence left the defeats out."""
    from server import upclose as UP
    rs, n = [], 0
    for k in range(13):
        for o in "W" * 5 + ("LL" if k == 6 else "D"):
            n += 1
            rs.append(dict(id=f"m{n:03d}", opp="Others", outcome=o, section="ODIs", date=f"2026-{1 + n // 28:02d}-{1 + n % 28:02d}", headline="", result=""))
    c = UP._chains(rs, "Side", "ODIs", True)
    assert c["of"] == 14 and len(c["rows"]) == 13 and [r["n"] for r in c["rows"] if r["o"] == "L"] == [2]
    assert "The longest run of wins is 5" in c["tell"] and "The longest run of defeats is 2" in c["tell"] and "the longest run of defeats)" in c["is_"]
    assert [r["start"] for r in c["rows"]] == sorted(r["start"] for r in c["rows"])


# --------------------------------------------------------------------------- 23 · bouncing back: the whole of the next game
def test_the_next_game_after_a_poor_one_is_all_of_it():
    """A Test with a duck in it, then one with 40 and 60: "their next game brought 100 runs", not 40. Two poor innings in one match are one poor game."""
    from ccstats import moments as MO
    b = Book()
    for n, (first, second) in enumerate((((0, True), (4, True)), ((40, True), (60, True)), ((9, True), (70, True)), ((10, True), (3, False)), ((5, True), (80, True)), ((20, True), (30, False))), start=1):
        b.match(f"m{n}", f"2026-0{n}-01", "A", "B", section="Tests", fmt="Test", winner="A")
        for no, (r, o) in ((1, first), (3, second)):
            b.inns(f"m{n}", no, "A", "B", [("A1", r, 50, o), *[(f"A{k}", 20, 40, True) for k in range(2, 12)]])
            b.inns(f"m{n}", no + 1, "B", "A", [(f"B{k}", 15, 40, True) for k in range(1, 12)])
    c = b.career()
    x = MO.bounce_back(c, set(c.matches.match_id), "A1")["bat"]
    assert (x["poor"], x["followed"], x["shown"]) == (4, 3, True)
    assert (x["after"]["runs"], x["after"]["innings"]) == (40 + 60 + 10 + 3 + 20 + 30, 6)


# --------------------------------------------------------------------------- 24 · "Win %" said two ways: out of every match played, and out of those won, lost or drawn
def test_a_win_percentage_is_the_same_wherever_it_is_said():
    """5 won, 3 lost, a tie and a match without a result: 63% (5 of 8), on a side's tile, in the table of every side, in its seasons, then and now."""
    from ccstats import analysis as A
    from ccstats import myteam as MT
    from ccstats import teamplay as TP
    from ccstats import thenandnow as TN
    b = Book()
    for n, how in enumerate("WWLWTLWNLW", start=1):
        b.match(f"m{n:02d}", f"2026-0{1 + n // 4}-{1 + n:02d}", "A", "B", section="ODIs", fmt="ODI", winner=dict(W="A", L="B").get(how, ""), result=dict(T="tie", N="no result").get(how, "win"))
        for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
            b.inns(f"m{n:02d}", no, t, o, [(f"{t}{k}", 20, 25, k < 8) for k in range(1, 12)])
            b.bowl(f"m{n:02d}", no, o, t, [(f"{o}{k}", 60, 40, 1) for k in range(7, 12)])
    c = b.career()
    m = c.matches
    ids = m.match_id
    want = 5 / 8 * 100
    t = A.team_table(c, ids).set_index("team").loc["A"]
    assert (int(t.played), int(t.decided), t.win_pct) == (10, 8, want)
    assert A.team_record(A.team_matches(c, ids, "A"))["win_pct"] == want
    assert TP.record(TP.games(c, ids).query("team == 'A'"))["win_pct"] == want
    assert TN.season(c, "ODIs", "A", m.season.iloc[0])["win_pct"] == want
    assert set(MT.history(c, "A").win_pct) == {want}


def test_a_side_without_a_result_has_no_percentage():
    from ccstats.stats import win_pct
    assert win_pct(0, 0, 0) != win_pct(0, 0, 0) and win_pct(3, 1) == 75 and win_pct(1, 0, 3) == 25


# --------------------------------------------------------------------------- 25 · a near miss in the wrong unit
def test_every_near_miss_is_counted_in_what_the_record_counts():
    """"Most chases finished: 17 · closest: 16 by A Kureshi (1 run short)": it's one chase. Every record list has its own unit, a new one too."""
    import inspect

    from ccstats import records as RC
    from ccstats import seasonal as SN
    names = set(re.findall(r'finish\("([^"]+)"', inspect.getsource(RC)))
    assert len(names) >= 12
    own = {"Highest individual scores", "Best bowling in an innings", "Best bowling in a match", "Most wickets in a season", "Lowest completed totals"}         # (said in their own way: wickets and runs)
    assert names - own == set(SN.NEAR_UNIT)
    word = {"Most chases finished": "chase", "Most sixes in an innings": "six"}
    for name in names - own:
        t = pd.DataFrame(dict(rank=[1, 2], holder=["A", "B"], value=["17", "16"], sort=[17.0, 16.0]))
        assert SN.near_miss(name, t) == f"closest: 16 by B (1 {word.get(name, 'run')} short)"


# --------------------------------------------------------------------------- 26 and 27 · the match plan: which games a record is counted over, and whose innings against them
@pytest.fixture(scope="module")
def league():
    """Four sides, home and away: A1 played for C in the first season and plays for A in the second."""
    b, n = Book(), 0
    for season in ("2026", "2027"):
        for x in "ABCD":
            for y in "ABCD":
                if x == y:
                    continue
                n += 1
                b.match(f"m{n:02d}", f"{season}-{1 + n % 24 // 2:02d}-{1 + n:02d}", x, y, section="Indian Premier League", fmt="T20", level="Franchise", winner=(x, y)[n % 3 == 0], season=season)
                for no, (t, o) in enumerate(((x, y), (y, x)) if (n + (season == "2027")) % 2 else ((y, x), (x, y)), start=1):
                    who = [f"{t}{k}" for k in range(1, 12)]
                    if season == "2026" and t in "AC":            # (the same man at C, then at A)
                        who[0] = "A1" if t == "C" else "Old A"
                    b.inns(f"m{n:02d}", no, t, o, [(p, 10 * (k + 1) if p == "A1" else 14, 12, k < 7) for k, p in enumerate(who)])
                    b.bowl(f"m{n:02d}", no, o, t, [(f"{o}{k}", 24, 30, 1) for k in range(7, 12)])
    return b.career()


def test_the_plan_says_which_games_each_record_is_counted_over(league):
    """"West Indies in England: batting first won 10 of 29" were their away games in every country. Each line's numbers are the games its words say."""
    from server import matchplanpage as MPP
    m = league.matches
    ids = list(m.match_id)
    p = MPP.match_plan(league, ids, "A", "B", "the league", True, False)
    seen = 0
    for v, x in p["toss"]["venues"].items():
        for line in x["lines"]:
            q = re.match(r"(A|B|Every side) (at home|away from home|on neutral grounds|at .+? ground): batting first won (\d+) of (\d+) \(\d+%\)(?:, chasing won (\d+) of (\d+))?", line)
            if q is None:
                assert "no games yet" in line or line.startswith("No games"), line
                continue
            seen += 1
            g = m[~m.neutral.astype(bool)]
            g = g[g.home == q[2][3:].split("'")[0]] if q[1] == "Every side" else g[(g.home if q[2] == "at home" else g.away) == q[1]]
            first = g if q[1] == "Every side" else g[g.batted_first == q[1]]
            won = (first.winner == first.batted_first).sum()
            assert (int(q[3]), int(q[4])) == (won, len(first)), line
            if q[5]:
                other = g[g.batted_first != q[1]]
                assert (int(q[5]), int(q[6])) == ((other.winner == q[1]).sum(), len(other)), line
    assert seen >= 6
    assert [p["their_totals"]["venues"][v]["where"] for v in ("Home", "Away", "Neutral", "All")] == ["away from home", "at home", "on neutral grounds", "everywhere"]


def test_a_players_record_against_them_counts_their_earlier_side(league):
    from ccstats import seasonal as SN
    bat, _ = SN.picks_against(league, list(league.matches.match_id), "A", "B")
    r = bat.set_index("player").loc["A1"]
    b = league.batting[(league.batting.player == "A1") & (league.batting.opposition == "B")]
    assert set(b.team) == {"A", "C"} and (r.inns_vs, r.runs_vs) == (len(b), b.runs.sum()) == (4, 40)


# --------------------------------------------------------------------------- 28 · "level at 1–1, the side named first won 55%"
def test_a_level_series_is_said_for_the_side_at_home():
    """Whose 55%? The home side's; a level series on neutral grounds isn't counted for anybody."""
    from ccstats import bigpicture as BP
    from server import insightspage as IP
    b = Book()
    for k in range(8):
        for no, w in enumerate(("A", "B", "A" if k < 5 else "B"), start=1):
            b.match(f"s{k}g{no}", f"203{k}-01-0{no}", "A", "B", section="ODIs", fmt="ODI", series=f"s{k}", no=no, length=3, winner=w, neutral=k == 7)
    c = b.career()
    level = next(r for r in BP.momentum_table(c, c.matches.match_id) if r["up"] == r["down"])
    assert (level["series"], round(level["won"], 1), round(level["lost"], 1)) == (7, round(500 / 7, 1), round(200 / 7, 1))
    said = " ".join(IP._momentum(c, ["ODIs"], [])["tiles"][0]["lines"])
    assert "Level at 1–1 in a 3-match series, the home side won 71% of 7 series and lost 29%." in said and "named first" not in str(IP._momentum(c, ["ODIs"], []))


# --------------------------------------------------------------------------- 29 · a batter never out "averaged" the runs themselves
def _never_out():
    """A bats for a side in five games and is never out; the others are always out."""
    b = Book()
    for k in range(8):
        mid = f"n{k}"
        b.match(mid, f"2030-01-{k + 1:02d}", "A", "B", section="ODIs", fmt="ODI", winner="A" if k % 2 else "B")
        for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
            b.inns(mid, no, t, o, [(f"{t}{x}", 20 + x, 30, not (t == "A" and x == 1)) for x in range(1, 12)])
            b.bowl(mid, no, o, t, [(f"{o}{x}", 60, 50, 1 if x > 9 else 0) for x in range(7, 12)])
    return b.career()


def test_somebody_never_out_has_no_average_anywhere():
    from ccstats import players as PL
    from ccstats import seasonal as SN
    from ccstats import stats as ST
    from ccstats import together as TG
    from server import playerlook as LOOK
    c = _never_out()
    ids = tuple(c.matches.match_id)
    none = lambda v: v != v                                      # noqa: E731
    assert none(ST.average(74, 0)) and ST.average(74, 2) == 37.0
    bat, _ = SN.picks_against(c, ids, "A", "B")
    r = bat.set_index("player").loc["A1"]
    assert none(r.avg_vs) and none(r.avg) and r.runs_vs == 21 * 8
    assert bat.set_index("player").loc["A2"].avg_vs == 22.0
    for guide in (PL.form_guide(c, ids)[0], TG.form_guide(c, ids)[0]):
        assert none(guide.set_index("player").loc["A1"].recent_avg) and guide.set_index("player").loc["A2"].recent_avg == 22.0
    form = PP._form([21] * 8, [0] * 8)
    assert form["overall"] is None and form["rolling"] == [None] * 8 and PP._form([21] * 8, [1] * 8)["overall"] == 21.0
    shelf = LOOK.against(c, ["ODIs"], "A1", ids)
    assert shelf["own"] is None and "21" not in shelf["is_"] and all(s["says"] for s in shelf["shelves"])


# --------------------------------------------------------------------------- 30 · "averages 121.5 in big games, 12.6 otherwise: +864%", over three innings
def test_a_list_asks_for_enough_innings_by_the_careers_own_numbers():
    from ccstats.stats import enough
    assert enough([]) == 3 and enough([3, 3, 4]) == 3 and enough([40] * 30) == 12 and enough([9] * 15 + [3] * 200) == 9 and enough([50, 40, 8]) == 8


def test_a_big_gap_is_said_so_a_reader_can_picture_it():
    from ccstats.stats import beside_usual
    assert beside_usual(45.2, 34.5, "their 34.5") == "+31% on their 34.5" and beside_usual(20.0, 40.0) == "−50%"
    assert beside_usual(294.0, 45.5, "their 45.5") == "6.5 times their 45.5" and beside_usual(81.0, 14.7) == "5.5 times as many"


def test_a_best_and_a_worst_have_innings_behind_them():
    """"Best drawn: 294.0 (+546% on their 45.5 overall)", from two innings (463 lines on a third of the owner's players)."""
    t = pd.DataFrame(dict(s=["Won", "Lost", "Drawn"], innings=[40, 31, 2], average=[52.0, 38.8, 294.0]))
    assert PP.split_shows(t, "s", "average", 45.5, "innings") == "Best won: 52.0 in 40 innings (+14% on their 45.5 overall); worst lost: 38.8 in 31 (−15%)."
    assert PP.split_best(t, "s", "average").startswith("Won") and PP.split_top(t, "s", "average") == "Won"
    small = t.assign(innings=[3, 2, 1])                          # (hardly anything yet: the ones with two or more)
    assert PP.split_top(small, "s", "average") == "Won" and "294" not in PP.split_shows(small, "s", "average", 45.5, "innings")


def test_a_pick_is_more_than_luck_on_both_pages(two):
    from ccstats import realluck as RL
    from server import round9 as R9
    m = two.matches[two.matches.section == "Indian Premier League"]
    ids, seen = list(m.match_id), 0
    for team in sorted(set(m.home))[:3]:
        for opp in sorted(set(m.home) - {team})[:4]:
            for d, n in zip(R9.picks(two, ids, team, opp), ("inns_vs", "spells_vs")):
                for r in d.itertuples():
                    seen += 1
                    assert (r.mark != "") == (r.luck is not None and r.luck["state"] == RL.REAL) and (r.mark == "" or getattr(r, n) >= 5)
                    assert r.verdict.startswith("Pick") == (r.mark == "pick") and r.verdict.startswith("Think") == (r.mark == "think"), r
    assert seen > 50


def test_nobody_leads_a_list_on_a_handful_of_innings(two):
    """Every list of players set against themselves (Player stories): whoever is on it has as many innings each way as the list says, and it's never the three it was."""
    from server import storiespage as SP
    m, seen = two.matches, 0
    ids = tuple(m[m.section == "T20Is"].match_id)
    hi = lambda teams: [False] * len(teams)                      # noqa: E731
    for page, count in ((SP._pattern(two, ids, "starters", hi, ["T20Is"]), 2), (SP._pattern(two, ids, "bounce", hi, ["T20Is"]), 2), (SP._clutch(two, ids, hi, ["T20Is"]), 2),
                        (dict(enumerate(x["table"] for x in SP._fire(two, ids, hi, ["T20Is"])["parts"] if "table" in x)), 2)):
        for t in page.values():
            if isinstance(t, dict) and t.get("rows"):
                least = int(re.search(r"(\d+) (?:times|innings|matches)", t["note"][t["note"].rfind(".", 0, -1) + 1:] or t["note"])[1])
                assert min(r[count] for r in t["rows"]) >= least >= 3, (t["cols"], least)
                seen += least > 3
    assert seen >= 3


# --------------------------------------------------------------------------- 31 · a new competition's number eleven was set beside the average batter of all places
def test_a_place_few_have_batted_at_goes_with_its_neighbours():
    import numpy as np
    from ccstats.stats import _SLOTS, UsualBatter, places_together
    outs = np.zeros(_SLOTS)
    outs[1:12] = [30, 25, 40, 19, 3, 22, 21, 20, 8, 7, 4]
    at = places_together(outs).tolist()
    assert at[1:4] == [1, 2, 3] and at[4] == at[5] == 4 and at[6:9] == [6, 7, 8] and at[9] == at[10] == at[11] == at[8]      # (19 and 3 together; 8, 7 and 4 aren't 20 between them: with the one before)
    assert set(places_together(np.array([0.0, 5, 4, 3] + [0] * 9))[1:].tolist()) == {1}                                          # (hardly anybody out yet: all together)
    # openers who make 40 and a tail that makes 4, twelve times out at each place: nobody's marked up or down for where they bat
    pos = np.repeat(np.arange(1, 12), 12)
    runs = np.where(pos <= 3, 40, np.where(pos <= 7, 22, 4))
    got = UsualBatter("multi", pos, runs, runs * 2, np.ones(len(pos))).added(pos - 1, 11, pos, runs, runs * 2, np.ones(len(pos)))
    assert abs(got.sum()) < 1e-6 and abs(got[10]) < 12 * 4 and abs(got[0]) < 1e-6, got
    whole = 12 * (4 - runs.mean())
    assert got[10] > whole / 2                                   # (against everybody at once: 12 × 16 runs short)


def test_the_usual_batter_of_a_thin_place_is_its_neighbours():
    from ccstats import batterlook as BL
    d = pd.DataFrame(dict(section="ODIs", position=[1] * 30 + [2] * 30 + [9] * 5 + [10] * 6 + [11] * 4, runs=[50] * 60 + [10] * 5 + [6] * 6 + [2] * 4, o=1))
    e = BL.Every(BL.PLACE, [d.groupby(k)[["runs", "o"]].sum() for k in BL.PLACE])
    mine = pd.DataFrame(dict(section="ODIs", position=[1, 11, 10]))
    top, last, ten = BL.usual(e, mine, "runs", "o", 10).tolist()
    assert top == 50.0 and last == pytest.approx((36 + 8) / 10) and ten == pytest.approx((50 + 36 + 8) / 15)


# --------------------------------------------------------------------------- 31 to 36 · a tie in a win percentage, and records that don't add up
def _tables(x, at: str = ""):
    if isinstance(x, dict):
        if isinstance(x.get("cols"), list) and isinstance(x.get("rows"), list) and x["rows"] and isinstance(x["rows"][0], list):
            yield at, x
        for k, v in x.items():
            yield from _tables(v, f"{at}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _tables(v, f"{at}[{i}]")


def _shares_won(x, at: str = "", out: dict | None = None) -> dict:
    """Every share of matches won an answer says: a table's column about winning, a figure under a name about it, a sentence with a % and a win in it."""
    top, out = out is None, {} if out is None else out
    if top:
        for where, t in _tables(x):
            for j, h in enumerate(t["cols"]):
                if re.search(r"win ?%|won ?%|% won|% then|otherwise", str(h), re.I):
                    out.update({f"{where} · {r[0]} · {h}": r[j] for r in t["rows"]})
    said = lambda v: isinstance(v, str) and re.search(r"\d%", v) and re.search(r"\b(won|wins?)\b", v)      # noqa: E731
    items = x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()
    for k, v in items:
        if isinstance(v, (int, float)) and not isinstance(v, bool) and re.search(r"(^|_)pct$|win_", str(k)) or said(v):
            out[f"{at}/{k}"] = v
        else:
            _shares_won(v, f"{at}/{k}", out)
    return out


def _with(c, ids, how: str):
    """The career with these matches ended this way instead."""
    import copy
    d, m, w = copy.copy(c), c.matches.copy(), c.matches.match_id.isin(ids)
    d.__dict__ = {k: v for k, v in c.__dict__.items() if not k.startswith("_")}
    m.loc[w, "result_type"], m.loc[w, "result"] = how, {"tie": "Match tied", "no result": "No result"}[how]
    m.loc[w, ["winner", "loser", "tiebreak_winner"]] = ""
    m.loc[w, ["margin_runs", "margin_wickets"]] = float("nan")
    m.loc[w, "innings_win"] = False
    d.matches = m
    return d


@pytest.mark.parametrize("sec", ["Indian Premier League", "ODIs"])
def test_a_tie_is_in_no_win_percentage_on_any_page(two, sec):
    """Four matches tied, and the same four without a result: a win percentage leaves out both (stats.win_pct), so every share of matches won on the Team page, Insights and Analytics is the same
    either way. (Found this way on 25 December: home advantage, the chases, the recipe, the map, the toss, what happens next, the eras.)"""
    from server import analyticspage as AN
    from server import insightspage as IN
    m = two.matches
    g = m[m.section == sec]
    team = g.home.value_counts().index[0]
    ids = set(g[((g.home == team) | (g.away == team)) & ~g.knockout & (g.result_type == "win")].match_id.iloc[[1, 3, 4, 7]])
    tied, none = _with(two, ids, "tie"), _with(two, ids, "no result")
    asks = {f"team, {t}": lambda c, t=t: TPG.page(c, sec, "", team, "", t) for t in TPG.TABS}
    asks |= {f"insights, {t}": lambda c, t=t: IN.insights_page(c, dict(tab=t, section=sec, team=team), [team]) for t in IN.TABS}
    asks |= {f"analytics, {t}": lambda c, t=t: AN.analytics_page(c, dict(tab=t, section=sec, team=team), [team]) for t in AN.TABS}
    # (what isn't a share of these matches: an average that takes in a tied match's runs, the totals to aim for beside the usual one, and what the ratings, which do go by a tie, said beforehand)
    other = re.compile(r"first_innings_avg|vs_average/rows/3/|/board/res|/goals|Prediction record|favourites|rated higher|favourite|comebacks|chance")
    seen, wrong = 0, []
    plain = lambda v: re.sub(r", \d+ tied| \(ties left out\)", "", v) if isinstance(v, str) else v      # noqa: E731  (the ties are said beside a record, never counted in its share)
    for name, ask in asks.items():
        a, b = ({k: plain(v) for k, v in _shares_won(ask(c)).items()} for c in (tied, none))
        for k in sorted(set(a) | set(b)):
            if other.search(k) or other.search(f"{a.get(k)} {b.get(k)}"):
                continue
            seen += 1
            if a.get(k) != b.get(k):
                wrong.append((name, k, a.get(k), b.get(k)))
    assert not wrong, wrong[:6]
    assert seen > 100, seen


def _cup():
    """Four sides in a T20 league and in bilateral ODIs, with a tie settled by a super over, one that wasn't, a washout, and draws in a championship."""
    b, n = Book(), 0
    sides = ["A", "B", "C", "D"]
    ends = ["home", "away", "tie", "home", "washout", "super", "away", "home", "home", "away", "away", "home"]
    for comp, fmt, level in (("Some League", "T20", "Franchise"), ("ODIs", "ODI", "International"), ("Some Shield", "First-class", "Domestic")):
        for k, (h, a) in enumerate((h, a) for h in sides for a in sides if h != a):
            n += 1
            mid, end = f"m{n:03d}", ends[k] if fmt != "First-class" else {"washout": "draw", "super": "tie", "tie": "draw"}.get(ends[k], ends[k])
            b.match(mid, f"2026-{1 + n // 28:02d}-{1 + n % 28:02d}", h, a, section=comp, fmt=fmt, level=level, competition="ODI" if comp == "ODIs" else comp,
                    winner=h if end == "home" else a if end == "away" else "", result={"tie": "tie", "super": "tie", "washout": "no result", "draw": "draw"}.get(end, "win"))
            if end == "super":
                b.m[-1]["tiebreak_winner"] = a
            if end == "washout":
                continue
            top, two_ = (150, 140) if end == "home" else (140, 150) if end == "away" else (150, 150)
            for no, (t, o, runs) in enumerate(((h, a, top), (a, h, two_)), start=1):
                b.inns(mid, no, t, o, [(f"{t}{q}", runs // 10, 12, q < 7) for q in range(1, 11)] + [(f"{t}11", 0, 0, False)])
                b.bowl(mid, no, o, t, [(f"{o}{q}", 24, runs // 5, 1) for q in range(7, 12)])
    return b.career()


def test_a_league_tables_rows_add_up():
    """Played = won + lost + drawn + tied + no result; the wins batting first and second add up to the wins, and the games they're out of to those with a result (a super-over win was in neither,
    and a washout counted as a chase, until 25 December)."""
    from ccstats import tables as TB
    from ccstats import tournament as TT
    c, seen = _cup(), 0
    for sec, own in c.matches.groupby("section").match_id:
        for _, t, _rule in TB.league_tables(c, own):
            for r in t.itertuples():
                assert r.played == r.won + r.lost + r.drawn + r.tied + r.no_result == 6, r
                assert (r.first_won + r.second_won, r.first_n + r.second_n) == (r.won, r.played - r.no_result), r
                seen += 1
        d = TT.team_ranks(c, own)
        assert (d.played == d.won + d.lost + d.drawn + d.tied + d.no_result).all()
        league = pd.concat([t for _, t, _r in TB.league_tables(c, own)]).set_index("team")
        assert all((r.won, r.lost, r.tied, r.no_result) == tuple(league.loc[r.team, ["won", "lost", "tied", "no_result"]]) for r in d.itertuples()), "the same record on the page's two tabs"
    assert seen == 12
    assert TB.league_tables(c, c.matches.match_id[c.matches.section == "Some League"])[0][1].tied.sum() == 2 and (c.matches.tiebreak_winner != "").sum() == 2


def test_a_list_of_records_goes_by_the_words_under_it():
    """"Ordered by wins, then fewest defeats": two sides with a win each, one beaten twice, the other never, whatever their net run rates."""
    from ccstats import tables as TB
    b = Book()
    for k, (h, a, w, x, y) in enumerate((("A", "C", "A", 300, 100), ("A", "B", "B", 200, 201), ("A", "D", "D", 200, 201), ("C", "D", "", 200, 200)), start=1):
        b.match(f"m{k}", f"2026-01-0{k}", h, a, section="ODIs", fmt="ODI", competition="ODI", winner=w, result="win" if w else "no result")
        for no, (t, o, r) in enumerate(((h, a, x), (a, h, y)), start=1):
            b.inns(f"m{k}", no, t, o, [(f"{t}{q}", r // 10, 30, False) for q in range(1, 11)], extras=r % 10)
            b.bowl(f"m{k}", no, o, t, [(f"{o}{q}", 60, r // 5, 0) for q in range(7, 12)])
    _, t, rule = TB.league_tables(b.career(), ["m1", "m2", "m3", "m4"])[0]
    assert "ordered by wins, then fewest defeats, then net run rate" in rule
    assert list(t.team)[2] == "A" and t.set_index("team").nrr["A"] == max(t.nrr) and set(t.team[:2]) == {"B", "D"}      # (one win each; A has the best rate and two defeats)


def test_an_eras_record_adds_up():
    """Won, drawn, lost, tied and without a result come to the matches (it said won, lost and "the rest", and the rest left out the washouts: 38 of 39)."""
    from ccstats import eras as ER
    c = _cup()
    for sec in ("ODIs", "Some League", "Some Shield"):
        run = [SimpleNamespace(season="2026", rank=1, teams=4, rating=1500.0)]
        e = ER._era(c, sec, "A", run)
        t = c.matches[(c.matches.section == sec) & ((c.matches.home == "A") | (c.matches.away == "A"))]
        assert e["matches"] == len(t) == e["won"] + e["lost"] + e["drawn"] + e["tied"] + e["no_result"], e
        assert (e["drawn"], e["tied"], e["no_result"]) == tuple(int((t.result_type == x).sum()) for x in ("draw", "tie", "no result"))
        assert e["win_pct"] == round(e["won"] / (e["won"] + e["lost"] + e["drawn"]) * 100, 1)


# --------------------------------------------------------------------------- 37 · the stands before somebody left hurt
def test_the_stands_before_somebody_left_hurt_have_their_names():
    """The seventh in left hurt: a stand from then on can have had three batters in it, but those before are as any innings' (until 25 December none of the innings' stands had names)."""
    b = Book()
    b.match("m1", "2026-01-01", "A", "B", section="ODIs", fmt="ODI", winner="A")
    bats = [("A1", 45, 60, True), ("A2", 10, 20, True), ("A3", 5, 10, True), ("A4", 105, 90, True), ("A5", 60, 50, True), ("A6", 8, 20, False), ("A7", 12, 20, False), ("A8", 0, 0, False)]
    b.inns("m1", 1, "A", "B", bats)
    b.inns("m1", 2, "B", "A", [(f"B{k}", 5, 20, True) for k in range(1, 11)] + [("B11", 0, 1, False)])
    c = b.career()
    c.batting.loc[c.batting.player == "A7", "how_out"] = "retired hurt"
    c.fow = pd.DataFrame([dict(match_id="m1", innings_no=1, team="A", wicket=k, score=s) for k, s in enumerate((30, 40, 140, 190, 230), start=1)])
    s = PS.stands(c, ["m1"])
    s = s[s.innings_no == 1].set_index("wicket")
    assert [bool(k) for k in s.known] == [True] * 5 + [False], s[["runs", "batter1", "batter2", "known"]]
    both = [{s.batter1[k], s.batter2[k]} for k in range(1, 6)]
    assert both == [{"A1", "A2"}, {"A1", "A3"}, {"A1", "A4"}, {"A4", "A5"}, {"A5", "A6"}], both

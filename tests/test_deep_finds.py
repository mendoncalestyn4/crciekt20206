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
        disc = body["free"]
        assert not disc["one"] and {round(r["value"], 6) for r in disc["rows"]} == {100.0} and {r["place"] for r in disc["rows"]} == {1}, disc
        t = body["every_team"]
        at = [t["cols"].index(x) for x in ("Runs/wkt", "Conceded/wkt", "Run rate", "Econ")]
        assert {r[i] for r in t["rows"] for i in at} == {"0%"} and "same competitions" in t["note"], t["rows"]
    # one format by itself: the plain figures
    d = TPG.page(c, "Tests", "", "A", "", "Overview")
    body = d["body"]
    assert body["free"]["one"] and {r["value"] for r in body["free"]["rows"]} == {40.0}          # (two innings of 20 a match)


def test_your_side_is_always_on_the_list():
    """Fourteen sides, the last of them the one that gives most away: its own page's list has it, with its place."""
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
    rows = TPG.page(c, "T20 Blast", "", "Side 14", "", "Overview")["body"]["free"]["rows"]
    assert len(rows) == 14 and rows[-1]["team"] == "Side 14" and rows[-1]["place"] == 14 and rows[-1]["mine"], rows          # (all of them are sent; the page starts with twelve, this side always one of them: kit/deepbat.tsx)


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
    d = LP._timeline(two, ids, "", ["ODIs"], "", ["India"], two.matches.date.max())
    sides = set(two.matches.home) | set(two.matches.away)
    seen = set()
    for name in d["names"]:
        t = LP._timeline(two, ids, name, ["ODIs"], "", ["India"], two.matches.date.max())["table"]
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
        assert SN.near_miss(name, t) == f"😬 Near miss · 16 by B (1 {word.get(name, 'run')} short)"
    # (whatever the gap, it was a "near miss": "458 by Essex (198 runs short)", until 30 December)
    far = pd.DataFrame(dict(rank=[1, 2], holder=["A", "B"], value=["656/6d", "458"], sort=[656.0, 458.0]))
    assert SN.near_miss("Highest team totals", far) == "Next best · 458 by B (198 runs short)"
    assert SN.near_miss("Highest team totals", far.assign(sort=[656.0, 591.0])).startswith("😬 Near miss · ")
    two = pd.DataFrame(dict(rank=[1, 1], holder=["A", "B"], value=["4", "4"], sort=[4.0, 4.0]))
    assert SN.near_miss("Most sixes in an innings", two) == "🤝 shared by 2: A, B"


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
    assert PP.split_shows(t, "s", "average", 45.5, "innings") == "Best in wins: 52.0 in 40 innings (+14% on their 45.5 overall); worst in defeats: 38.8 in 31 (−15%)."
    assert PP.split_best(t, "s", "average").startswith("In wins") and PP.split_top(t, "s", "average") == "Won"
    few = pd.DataFrame(dict(opposition=["Kent", "Essex", "Surrey"], econ=[6.0, 9.0, 7.2], overs=[3.0, 12.0, 5.0]))        # (three overs are never a best: 29 December)
    lead = dict(overall=8.0, what="overs", low_better=True, dec=2)
    assert PP.split_shows(few, "opposition", "econ", **lead) == "Best against Surrey: 7.20 in 5 overs (−10% on their 8.00 overall); worst against Essex: 9.00 in 12 (+12%)."
    assert PP.split_shows(few.assign(overs=[3.0, 12.0, 4.0]), "opposition", "econ", **lead) == "Too few overs in each to say yet." and PP.split_top(few.assign(overs=[3.0, 12.0, 4.0]), "opposition", "econ", count="overs") is None
    assert PP.split_shows(few[:1], "opposition", "econ", **lead) == "Only against Kent so far (6.00): nothing to compare it with yet."
    assert PP.split_best(few[:1], "opposition", "econ", low_better=True, dec=2, count="overs") == "Only against Kent so far, 6.00"
    small = t.assign(innings=[3, 2, 1])                          # (hardly anything yet: the ones with two or more)
    assert PP.split_top(small, "s", "average") == "Won" and "294" not in PP.split_shows(small, "s", "average", 45.5, "innings")
    never = t[:2].assign(average=[52.0, float("nan")])           # (never out in the other: the 40 innings aren't the only ones played)
    assert PP.split_shows(never, "s", "average", 45.5, "innings") == "An average only in wins so far (52.0): nothing to compare it with yet."
    assert PP.split_best(never, "s", "average") == "An average only in wins so far, 52.0" and PP.split_top(never, "s", "average") is None
    assert PP.split_shows(t[:2].assign(innings=[40, 1]), "s", "average", 45.5, "innings") == "Too few innings in each to say yet."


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
    other = re.compile(r"first_innings_avg|vs_average/rows/3/|/board/(?:res|line)|/goals|Prediction record|favourites|rated higher|favourite|comebacks|chance")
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


# --------------------------------------------------------------------------- 39 to 41 · a surname printed whole, a not-out among the last ten, small scores in a headline
def test_a_surname_is_matched_whole_before_in_part():
    """The game prints "b Al Hasan" for H Al Hasan, so "b Hasan" beside him is A Hasan; only when A Hasan's own line has no wicket left can it be the other one."""
    from ccstats.parser import BattingEntry, BowlingEntry, Innings, _assign_bowlers, resolve_candidates
    assert resolve_candidates("Hasan", ["H Al Hasan", "A Hasan"]) == ["A Hasan"] and resolve_candidates("Al Hasan", ["H Al Hasan", "A Hasan"]) == ["H Al Hasan"]
    assert resolve_candidates("Hasan", ["H Al Hasan", "T Shahid"]) == ["H Al Hasan"] and resolve_candidates("Khan", ["A Afzal Khan", "S Khan", "U Khan"]) == ["S Khan", "U Khan"]

    def out(names, wickets):
        inn = Innings("A", 1, 1)
        inn.batting = [BattingEntry(f"A{k}", k, dismissal=f"b {n}", how_out="bowled", bowler=n, did_bat=True) for k, n in enumerate(names, start=1)]
        inn.bowling = [BowlingEntry(p, 60, 30, w) for p, w in wickets.items()]
        _assign_bowlers(inn)
        return [e.bowler for e in inn.batting]
    assert out(["Hasan", "Al Hasan", "Hasan"], {"H Al Hasan": 1, "A Hasan": 2}) == ["A Hasan", "H Al Hasan", "A Hasan"]
    assert out(["Hasan"], {"H Al Hasan": 1, "A Hasan": 0}) == ["H Al Hasan"]


def test_the_best_of_the_last_ten_has_its_star(two):
    """Every player's card: the best of the last ten innings, the not-out one of two as big, with its *."""
    from ccstats.records import played_order
    at = {i: k for k, i in enumerate(played_order(two).match_id)}
    b = two.batting[two.batting.did_bat].assign(at=lambda d: d.match_id.map(at)).sort_values(["at", "innings_no"], kind="stable")
    tops = {p: max(list(zip(g.runs.tolist(), g.out.tolist()))[-10:], key=lambda x: (x[0], not x[1])) for p, g in b.groupby("player")}
    star, plain_ = [p for p, t in tops.items() if not t[1]], [p for p, t in tops.items() if t[1]]
    assert len(star) > 20
    for p in star[::max(1, len(star) // 6)] + plain_[::max(1, len(plain_) // 3)]:
        assert PP.page(two, p)["card"]["last10_best"] == f"{tops[p][0]}{'' if tops[p][1] else '*'}", (p, tops[p])


def test_a_headline_leaves_a_small_second_score_out():
    """"J Smith's 129 sets up England's 15-run win", never "129 and 5 set up"."""
    from ccstats import matchstory as MS
    for scores, words in (((129, 5), "P's 129 sets up A's"), ((5, 129), "P's 129 sets up A's"), ((60, 45), "P's 60 and 45 set up A's"), ((12, 15), "P's 12 and 15 set up A's")):
        b = Book()
        b.match("m1", "2026-01-01", "A", "B", winner="A")
        b.m[-1].update(player_of_match="P", margin_runs=15.0)
        for no, (t, o) in enumerate((("A", "B"), ("B", "A")) * 2, start=1):
            first = [("P", scores[no // 2], 100, True)] if t == "A" else [("Q", 30, 50, True)]
            b.inns("m1", no, t, o, first + [(f"{t}{k}", 20, 40, True) for k in range(2, 11)])
        assert MS.pom_headline(b.career(), "m1").startswith(words), MS.pom_headline(b.career(), "m1")


# --------------------------------------------------------------------------- 42 to 45 · a mark said in what it was made on, and a tie among the days to remember
def test_a_player_is_marked_on_what_they_are_in_the_side_for():
    """A bowler on the bowling and a batter on the batting; the other half only when they did nothing else, or when it was good (well above the middle) and better. An all-rounder on the better."""
    import numpy as np
    from ccstats import marks as MK
    none = -9.0
    rows = [("bowl", 0.4, -1.5, False), ("bowl", 1.2, -0.3, True), ("bowl", 0.9, 1.1, False), ("bowl", -0.2, none, True), ("bowl", none, 0.3, False),
            ("bat", -1.0, 0.4, True), ("bat", -1.0, 1.3, False), ("bat", none, -0.6, False), ("bat", 0.1, none, True), ("both", 0.2, 0.1, True), ("both", -0.2, 0.1, False)]
    job, bat, bowl, want = (np.array(x) for x in zip(*rows))
    assert MK._marked_on(job, bat, bowl).tolist() == want.tolist()
    assert [MK._said_in(j, o) for j, o in (("bowl", False), ("bowl", True), ("bat", True), ("bat", False), ("both", True), ("both", False))] == ["bowl", "both", "bat", "both", "both", "both"]


def test_a_mark_is_said_in_what_it_was_made_on(two):
    """Every series of two seasons: a bowler's best match is a bowling one and a batter's a batting one, unless the line says the other half too (then that is what was marked); never an empty line."""
    from ccstats import marks as MK
    from ccstats.whatfor import table as what_for
    s = MK.series_marks(two)
    sec = s.best_match.map(two.matches.set_index("match_id").section)
    job = what_for(two).job.reindex(pd.MultiIndex.from_arrays([sec, s.player])).fillna("both").to_numpy()
    ball = s.best.str.match(r"\d+/\d+, (?:\d+ of the|none of the|the only wicket|not in on the only wicket|.+ took no wicket) ")
    runs, wkts = s.line.str.contains(r"\d runs?\b"), s.line.str.contains(r"\d wkts? |\d/\d")
    assert (runs | wkts).all(), s[~(runs | wkts)].line.unique()[:5]
    a, b = s[(job == "bowl") & ~ball & ~runs], s[(job == "bat") & ball & ~wkts]
    assert a.empty and b.empty, (a[["player", "line", "best"]].head(4).values.tolist(), b[["player", "line", "best"]].head(4).values.tolist())
    assert ((job == "bowl") & ball).sum() > 300 and ((job == "bat") & ~ball).sum() > 300
    # and what is said of that match is what they did there
    bw = two.bowling.groupby(["match_id", "team", "player"])[["wickets", "runs"]].sum()
    bt = two.batting[two.batting.did_bat].groupby(["match_id", "team", "player"]).runs.sum()
    for r in s.iloc[::97].itertuples():
        g = re.match(r"(\d+)/(\d+), ", r.best)
        if g:
            assert (int(g[1]), int(g[2])) == tuple(bw.loc[(r.best_match, r.team, r.player)]), r
        else:
            assert int(re.match(r"(\d+) ", r.best)[1]) == bt[(r.best_match, r.team, r.player)], r


def test_a_day_to_remember_that_was_tied_is_a_tie(two):
    """The five greatest matches of a player's story (30G): a tied one says T, never D."""
    m = two.matches[two.matches.section == "ODIs"]
    b = two.batting[two.batting.match_id.isin(m.match_id) & two.batting.did_bat]
    p = b.groupby("player").runs.sum().idxmax()
    ask = lambda c: PP.page(c, p, "ODIs")["story"]["look"]["five"]["cards"]      # noqa: E731
    cards = ask(two)
    tied = ask(_with(two, {cards[0]["id"]}, "tie"))
    got = {c["id"]: c["outcome"] for c in tied}
    assert got.get(cards[0]["id"]) == "T", (cards[0], got)


# --------------------------------------------------------------------------- 46 · the rankings when a new season begins
def test_a_new_season_does_not_empty_the_rankings():
    """Two seasons are two years: on the opening day of a league's third season everybody ranked the day before still is (only the two sides who had played were), and on 2 January nobody
    goes from an international list just for the date (the owner's career went from about 170 ranked in ODIs to 57)."""
    from ccstats import demo_league as DL
    from ccstats import ranking as RK
    c = Career.build("Demo", [(n, t.encode() if isinstance(t, str) else t) for n, t in DL.generate((2026, 2027, 2028))])
    c.count_fielding = False
    sec = c.matches.section.iloc[0]
    first = sorted(c.matches[c.matches.season == c.matches.season.max()].date)[0]
    for what in RK.KINDS:
        h = RK.history(c, sec, what)
        before = set(h[h.date == h[h.date < first].date.max()].player)
        assert len(before) > 5 and before <= set(h[h.date == first].player), what
    # two sides playing two ODI series of three a year, the same elevens all along: ranked from their eighth match on, every day after it (each 2 January they had seven in "two seasons")
    b, n = Book(), 0
    for year in (2026, 2027, 2028, 2029):
        for s_, month in enumerate((1, 7), start=1):
            for g in range(3):
                n += 1
                mid = f"m{n:03d}"
                b.match(mid, f"{year}-{month:02d}-{2 + 3 * g:02d}", "A", "B", section="ODIs", fmt="ODI", winner="A" if n % 2 else "B")
                b.m[-1].update(season=str(year), series_id=f"S{year}{s_}", series_match_no=g + 1, series_length=3, competition="ODI")
                for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
                    b.inns(mid, no, t, o, [(f"{t}{k}", 10 * k + n % 7, 30, k < 9) for k in range(1, 12)])
                    b.bowl(mid, no, o, t, [(f"{o}{k}", 60, 50, 1) for k in range(7, 12)])
    d = b.career()
    h = RK.history(d, "ODIs", "batting")
    per_day = h.groupby("date").size()
    assert per_day.index[0] == pd.Timestamp("2027-01-05") and (per_day == 22).all() and len(per_day) == 5 + 6 + 6, per_day.to_dict()


def test_every_place_that_rates_a_player_goes_by_the_same_window(two):
    """The table, how a rating is worked out and the history: the same series in all three, whatever the day (ranking._inside)."""
    from ccstats import ranking as RK
    for sec in ("Indian Premier League", "ODIs", "Tests"):
        st = RK.states(two, sec)
        days = sorted(st.date.unique())
        h = RK.history(two, sec, "batting")
        for d in days[len(days) // 2::max(1, len(days) // 5)]:
            t = RK.table_at(st, sec, d, "batting")
            t = t[t.qualified]
            assert t[["player", "rating", "rank"]].values.tolist() == h[h.date == d][["player", "rating", "rank"]].values.tolist(), (sec, d)
            for r in t.head(4).itertuples():
                parts, val = RK.breakdown(two, sec, r.player, "batting", d)
                assert val == pytest.approx(r.rating, abs=1e-8) and len(parts) == r.series, (sec, d, r.player)


# --------------------------------------------------------------------------- 47, 48 · a fourth innings nobody was out in, and a drawn final that has a champion
def test_an_innings_nobody_was_out_in_breaks_nothing(two):
    """A career's only Test, won by ten wickets: no "runs a wicket" in the fourth innings, so it's left out and said (the page couldn't be worked out). And several together never call it 0%."""
    from ccstats import togetherwhole as TW
    from server import insightspage as IN
    b = Book()
    b.match("m1", "2026-01-01", "A", "B", section="Tests", fmt="Test", winner="B")
    for no, (t, o, runs, out) in enumerate((("A", "B", 200, 10), ("B", "A", 300, 10), ("A", "B", 180, 10), ("B", "A", 81, 0)), start=1):
        b.inns("m1", no, t, o, [(f"{t}{k}", runs // 10, 30, k <= out) for k in range(1, 12 if out else 3)])
        b.bowl("m1", no, o, t, [(f"{o}{k}", 120, runs // 5, out // 5) for k in range(7, 12)])
    d = IN._innings(b.career(), ["Tests"])
    assert [r["label"] for r in d["innings"]["rows"]] == ["1st innings", "2nd innings", "3rd innings"] and "Nobody has been out in a 4th innings yet." in d["innings"]["wear"]["tell"]
    assert "Only 1 innings to go by" in d["innings"]["wear"]["tell"]
    b.match("m2", "2026-02-01", "A", "B", section="Ranji Trophy", fmt="First-class", level="Domestic", competition="Ranji Trophy", result="draw", winner="")
    b.inns("m2", 1, "A", "B", [("A1", 60, 90, False), ("A2", 40, 80, False)]).bowl("m2", 1, "B", "A", [("B7", 90, 100, 0)])
    t = TW.innings_by_number(b.career(), ["m1", "m2"]).set_index("innings")
    assert pd.isna(t.runs_per_wicket[4]) and t.runs_per_wicket[1] > 0
    assert IN._innings(b.career(), ["Ranji Trophy"])["innings_none"].startswith("No wicket has fallen")


def test_a_drawn_final_has_its_champion_everywhere():
    """A drawn final over several days goes to the side with the higher run rate ("Knights won on higher run-rate": one in the owner's career): a draw in the records, and a title everywhere a title is
    said (stats.went_to)."""
    from ccstats import alerts as AL
    from ccstats import sincecup as SC
    from ccstats.stats import went_to
    b = Book()
    for n, (mid, day, result, winner) in enumerate((("m1", "2026-01-01", "win", "A"), ("m2", "2026-01-11", "win", "B"), ("f1", "2026-02-01", "draw", ""), ("m3", "2027-01-01", "win", "A"))):
        b.match(mid, day, "A", "B", section="Some Shield", fmt="First-class", level="Domestic", competition="Some Shield", winner=winner, result=result)
        b.m[-1].update(event="Some Shield", season="2026" if n < 3 else "2027")
        if mid == "f1":
            b.m[-1].update(stage="Final", knockout=True, tiebreak_winner="B", result="B won on higher run-rate")
        for no, (t, o) in enumerate((("A", "B"), ("B", "A")), start=1):
            b.inns(mid, no, t, o, [(f"{t}{k}", 20 + k, 40, k < 9) for k in range(1, 12)])
            b.bowl(mid, no, o, t, [(f"{o}{k}", 60, 50, 1) for k in range(7, 12)])
    c = b.career()
    assert went_to("", "B") == "B" and went_to("A", "") == "A" and went_to("", "") == ""
    assert [(d["match"], d["winner"]) for d in SC.big_days(c, "Some Shield")] == [("f1", "B")]
    from ccstats.extras import honours
    h = honours(c)
    assert h[h.season == "2026"].champions.tolist() == ["B"]
    first = H.firsts(c, "B").what
    assert "First drawn final won on run rate" in set(first) and not first.str.contains("super-over").any()
    src = str(c.matches.set_index("match_id").source["f1"])
    for team, won in (("B", True), ("A", False)):
        said, _ = AL.check(c, [src], [team], [], {"started": True})
        assert any(x["title"] == "Title won!" for x in said) == won, (team, [x["title"] for x in said])


# --------------------------------------------------------------------------- 11, 12, 15 · the finds of the first night that had no test of their own yet
def test_about_the_same_share_is_beyond_luck_in_every_format(two):
    """How far somebody has to fall to be "fading" comes from how much one innings goes up and down in that competition (arc.wobble), so it's no harder or easier in Tests than in T20Is: with fixed
    bars 34% of the Test bowlers were fading and 4.5% of the one-day batters. (Here: the size of a usual season's move in luck's own measure.)"""
    import numpy as np
    from ccstats import arc as ARC
    seen = {}
    for sec in ("Tests", "ODIs", "T20Is", "Indian Premier League"):
        w = ARC.wobble(two, sec)
        ids = two.matches.match_id[two.matches.section == sec]
        assert w["bat"] > 3 and w["bowl"] > 3, (sec, w)
        per = ARC.seasons(two, sec)
        for job in ("bat", "bowl"):
            x = per[(per.job == job) & (per.innings >= 5)].sort_values(["player", "n"])
            step = x.groupby("player").value.diff() / np.sqrt(x.luck + x.groupby("player").luck.shift())
            step = step.dropna()
            if len(step) >= 25:
                seen[sec, job] = float((step.abs() > 1.65).mean())
        assert len(ids)
    assert len(seen) >= 5 and max(seen.values()) < 0.35, seen


def test_somebody_past_the_end_of_the_curve_is_measured_where_it_ends():
    """Sixty players rising by 2 a season for five seasons, and two of them playing three more, far better: the usual curve ends at the 5th season (three players are needed for a step), so the two
    are set beside it there (level with it), never their 8th season against the curve's 5th (30 runs an innings "ahead")."""
    from ccstats import arc as ARC
    rows = [dict(player=f"P{k:02d}", job="bat", season=str(2020 + n), n=n, innings=12, value=20.0 + 2 * n if n <= 5 else 60.0, luck=1.0, from_start=True, teams="A")
            for k in range(60) for n in range(1, 6 if k < 58 else 9)]
    per = pd.DataFrame(rows)
    assert int(ARC.curve(per, "bat", True).n.max()) == 5
    v = ARC.verdicts(None, "ODIs", per).set_index("player")
    for p in ("P58", "P59", "P00"):
        assert (v.last_n[p], v.verdict[p]) == (5, "on") and v["diff"][p] == pytest.approx(0) and v.own[p] == pytest.approx(8), v.loc[p]
    assert v.last_season["P58"] == "2028"


def test_the_clearest_round_is_a_gap_and_not_a_figure_near_nought(two):
    """Compare's fight card: "the clearest round" is the one with the biggest gap for its size, never a signed figure round nought ("+2% to +0%" was always the clearest)."""
    from server import comparelook as CLK
    m = two.matches[two.matches.section == "ODIs"]
    b = two.batting[two.batting.match_id.isin(m.match_id) & two.batting.did_bat]
    top = b.groupby("player").runs.sum().sort_values(ascending=False).index[:6]
    n = 0
    for x, y in ((top[0], top[1]), (top[2], top[3]), (top[4], top[5])):
        d = CPg.compare_page(two, dict(section="ODIs", a=x, b=y, disc="Batting"), [])
        f = d.get("fight") or d.get("look", {}).get("fight")
        if not f or "The clearest round" not in f.get("tell", ""):
            continue
        n += 1
        name = re.search(r"The clearest round: (.+?), ", f["tell"])[1]
        r = next(r for r in f["rows"] if CLK._low(r["label"]) == name)
        assert not re.match(r"[+−]", str(r["values"][0])), r
    assert n


# --------------------------------------------------------------------------- 303 and 304 · one best in both places
def test_the_squads_best_innings_and_spot_are_their_own_pages(two):
    """The Squad table had a sum of its own: "Best innings: Chasing" where the player's own page said "about the same in each" (30 December)."""
    from ccstats import attributes as AT
    from ccstats import byinnings as BI
    m, named = two.matches, 0
    for sec in ("ODIs", "Tests", "Indian Premier League"):
        x = m[m.section == sec]
        ids, kind = tuple(x.match_id), TPG.kind_of(x)
        sl = BI.slots(two, ids, kind)
        for team in sorted(set(x.home))[:3]:
            for side, t in zip((BI.batting, BI.bowling), BI.squad(two, ids, team, kind)):
                for r in t.itertuples():
                    p = side(two, ids, r.player, kind, sl)
                    if int(p.innings.sum()) != r.innings:          # (they played for another side here too)
                        continue
                    best = next(iter(p.label[p.best]), None)
                    assert best == (r.best if isinstance(r.best, str) else None), (sec, team, r.player)
                    if side is BI.batting:
                        spot = AT.best_position(two, ids, r.player)
                        assert (spot["position"] if spot else None) == (r.best_position if r.best_position == r.best_position else None), (sec, team, r.player)
                    named += best is not None
    assert named >= 10


def test_the_scoreboard_named_the_best_is_the_one_the_sentence_names(two):
    """"Most use when the side is behind", and under it "Best when the side is on top: 54.0 in 1 innings": the one had the biggest gap over the usual, the other the highest average (30 December)."""
    from server import playerlook as LOOK
    m, said = two.matches, 0
    for sec in ("Tests", "ODIs"):
        ids = list(m[m.section == sec].match_id)
        for p in two.batting[two.batting.match_id.isin(ids) & two.batting.did_bat].player.value_counts().index[:150]:
            w = LOOK.walked_into(two, [sec], p, ids)
            if not w["best_label"].startswith("Best when"):
                continue
            fair = {b["name"].lower(): b for b in w["boards"] if b and b["average"] is not None and b["n"] >= 5}
            if len(fair) < 2:
                assert w["best"].startswith("too early to say") and "innings, others" not in w["best"], (sec, p, w["best"])
                continue
            name = w["best"].split(":")[0]
            assert fair[name]["average"] - fair[name]["usual"] == max(b["average"] - b["usual"] for b in fair.values()), (sec, p)
            assert f"side is {name}" in w["tell"] and f"in {fair[name]['n']} innings" in w["best"], (sec, p, w["tell"])
            said += 1
    assert said >= 20

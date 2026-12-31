"""An innings the scorecard lists though not a ball of it was bowled (an abandoned game prints "0 wkts, 0 overs"). Found
looking at the 15 new charts on the owner's save, 23 December (29 such games): the side "replied with 0/0", it had a
partnership of 0* that "can't tell who" and lost the partnerships 1-0, and the race drew it a line along the floor."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ccstats import partnerships as PT
from ccstats.loader import Career
from server import matchpage as MP

SEP, RULE = "*" * 60, "-" * 60
CARD = Path(__file__).parent / "fixtures" / "16_may_2026-klk_v_gjt_ipl.txt"


def unbegun(team: str, xi: list[str]) -> list[str]:
    """A side's innings as the game prints it when it never began."""
    return [f"{team} - 1st Innings              R    B    4s  6s", RULE, *[f"{p:<16}" for p in xi], RULE,
            "Extras:                                   0", "TOTAL: (0 wkts, 0 overs)                  0", "", SEP, "",
            "                O      D     R      W     Econ", RULE, RULE, "Fall of Wickets:", "", "", "", SEP]


XI = ["A Rahane", "S Narine", "R Raghuvanshi", "R Ravindra", "A Roy", "R Singh", "R Powell", "V Arora", "U Malik", "V C'avarthy", "H Rana"]


@pytest.fixture(scope="module")
def one_side():
    """Gujarat batted, then the rain came: Kolkata's innings is on the card, not a ball of it bowled."""
    lines = CARD.read_text(encoding="utf-8").splitlines()
    cut = lines.index(SEP, 30)                       # after Gujarat's innings and Kolkata's bowling
    text = "\n".join([*lines[:cut], SEP, SEP, "", *unbegun("Kolkata Knight Riders", XI), "Match abandoned", SEP, ""])
    return Career.build("Rain", [("rain.txt", text.encode())])


@pytest.fixture(scope="module")
def nobody():
    """Abandoned before a ball was bowled."""
    text = "\n".join([SEP, "Gujarat Titans v Kolkata Knight Riders", "Indian Premier League - 20 May 2026", SEP, "",
                      *unbegun("Gujarat Titans", XI), "Match abandoned", SEP, ""])
    return Career.build("No ball", [("noball.txt", text.encode())])


def page(c):
    mid = c.matches.match_id.iloc[0]
    d = MP.page(c, mid, ["Kolkata Knight Riders"], {})
    return mid, d, json.loads(json.dumps(d, default=str))


def test_a_side_that_never_batted_has_no_stand_and_no_reply(one_side):
    mid, d, _ = page(one_side)
    assert len(one_side.innings) == 2 and one_side.innings.balls.min() == 0
    st = PT.stands(one_side, [mid])
    assert set(st.team) == {"Gujarat Titans"} and len(st) >= 2
    said = d["report"]
    assert "Kolkata Knight Riders never got to bat." in said and "replied" not in said and "0/0" not in said
    two = d["two_sides"]["1"]
    for part in ("face", "race"):
        assert two[part]["best"].endswith("; Kolkata Knight Riders never got to bat"), two[part]
        assert "0/0" not in two[part]["best"] and " won " not in two[part]["best"]
    assert two["fell"]["best"].endswith("Gujarat Titans")
    # the race has a line for Gujarat only (the page leaves out an innings without a stand)
    steps = {i["team"]: len(i["steps"]) for i in d["wickets"]["innings"]}
    assert steps["Kolkata Knight Riders"] == 0 and steps["Gujarat Titans"] >= 2


def test_a_game_without_a_ball_says_so(nobody):
    mid, d, _ = page(nobody)
    assert PT.stands(nobody, [mid]).empty
    assert d["report"].startswith("Not a ball was bowled. ") and "0/0" not in d["report"]
    two = d["two_sides"]["1"]
    assert two["face"]["best"] == two["race"]["best"] == "not a ball was bowled" and two["fell"]["best"] == "nobody was out"
    assert not any(i["steps"] for i in d["wickets"]["innings"]) and d["wickets"]["best"] == ""
    # (and its page has no tables of nothing but headings, nor "the players' runs and wickets count as normal", find 500)
    assert d["top_scores"] == d["best_bowling"] == [] and "nobody played in it" in MP._rain(nobody.matches.assign(rain=True).iloc[0], True)
    src = (Path(__file__).resolve().parent.parent / "web" / "src" / "pages" / "Matches.tsx").read_text(encoding="utf-8")
    assert "{d.top_scores.length > 0 && <Tile" in src and "{d.best_bowling.length > 0 && <Tile" in src


def as_printed(team: str, xi: list[str]) -> list[str]:
    """The same with its two openers as the game prints them when they had walked out: "not out", 0 off 0."""
    out = unbegun(team, xi)
    for k, p in enumerate(xi[:2]):
        out[2 + k] = f"{p:<16}{'not out':<26}" + "   0    0    0   0"
    return out


@pytest.fixture(scope="module")
def cut_short():
    """Gujarat batted and the rain came, twice on the card: Kolkata's innings listed with its openers "not out 0", and not on the card at all."""
    lines = CARD.read_text(encoding="utf-8").splitlines()
    head = lines[:lines.index(SEP, 30)]
    listed = "\n".join([*head, SEP, SEP, "", *as_printed("Kolkata Knight Riders", XI), "Match abandoned", SEP, ""])
    absent = "\n".join([*head, SEP, SEP, "", "Match abandoned", SEP, ""])
    return listed, absent


def test_two_openers_who_never_faced_a_ball_had_no_innings(cut_short):
    """Every batter's innings and "not out" counted the two of a side that never got to bat (31 December; the site's own second count did too)."""
    from ccstats import secondcount as SC
    c = Career.build("Rain", [("rain.txt", cut_short[0].encode())])
    b = c.batting[c.batting.team == "Kolkata Knight Riders"]
    assert len(b) == 11 and not b.did_bat.any() and not b.out.any() and set(b.how_out) == {"dnb"}
    theirs = [i for i in SC.parse(cut_short[0])["innings"] if i["team"] == "Kolkata Knight Riders"]
    assert len(theirs) == 1 and len(theirs[0]["bat"]) == 11 and not any(x["batted"] or x["out"] for x in theirs[0]["bat"])


def test_a_side_that_never_batted_still_bowled(cut_short):
    """Its bowlers' wickets counted nowhere in the marks when its own innings never began (31 December: 8 shown for 11 on the cards)."""
    from ccstats import marks as MK
    whole = CARD.read_text(encoding="utf-8")
    c = Career.build("Drawn", [("rain.txt", cut_short[0].encode()), (CARD.name, whole.replace("16 May 2026", "17 May 2026").encode())])
    c.matches["result_type"] = c.matches.result_type.replace("no result", "draw")          # (a draw is marked; a match without a result isn't)
    w = c.bowling[(c.bowling.team == "Kolkata Knight Riders") & (c.bowling.wickets > 0)]
    v = MK.match_values(c).set_index(["match_id", "player"])
    assert w.match_id.nunique() == 2 and all((v.bowl if "bowl" in v else v.bowling).get((r.match_id, r.player), 0) > 0 for r in w.itertuples())


@pytest.mark.parametrize("how", [0, 1], ids=["its innings listed", "no innings on the card"])
def test_a_side_that_never_batted_has_no_score_and_nobody_a_lead(cut_short, how):
    """"0/0" stood as its score in the results, the meetings and the competition's table (31 December)."""
    from ccstats import preview as PV
    from server import comppage as CP
    from server import styleguide as SG
    c = Career.build("Rain", [("rain.txt", cut_short[how].encode())])
    mid, k, g = c.matches.match_id.iloc[0], "Kolkata Knight Riders", "Gujarat Titans"
    assert SG.score_of(c, mid, k) == "" != SG.score_of(c, mid, g) and PV._score_text(c, mid, k) == "–" == CP._score(c.innings, mid, k)
    assert SG.results(c, k)[0]["us"] == "" == SG.results(c, g)[0]["them"]


def test_only_the_bowlers_of_a_side_are_not_its_eleven(cut_short):
    """A side with no innings on the card is known by its bowlers: its "last eleven" was those five or six, and everybody else was "left out" after the match before and "back" after
    this one (31 December, a career with every seventh match given up at half way)."""
    from ccstats import deepbat as DB
    from ccstats import selection as SL
    from ccstats import worth as W
    whole = CARD.read_text(encoding="utf-8")
    c = Career.build("Rain", [(CARD.name, whole.replace("16 May 2026", "10 May 2026").encode()), ("rain.txt", cut_short[1].encode())])
    k, m = "Kolkata Knight Riders", c.matches.sort_values("date")
    first, rained = m.match_id
    assert 0 < len(c.batting[(c.batting.match_id == rained) & (c.batting.team == k)]) < 11
    sec = m.section.iloc[0]
    xi = W.xis(c, sec, k)
    assert [len(x) for x in xi] == [11]
    assert [x[0] for x in SL._xis(c, m.match_id, k)] == [first]
    d = DB.men(c, [(sec, list(m.match_id))], k)
    assert d["match"].match_id == first and len(d["men"]) == 11


def test_where_a_side_that_never_batted_would_have_batted_is_told_nowhere(cut_short):
    """Find 497 (31 December): those bowlers stand at the foot of the order on the site's own list, and eleven places took that for where they bat. V Arora bats at no. 8 on the one card that says so;
    in five games only his bowling is known. Every page that asks where he bats, what he's there for or how often still says what the one card says."""
    from ccstats import newfaces as NF
    from ccstats import oppolook as OL
    from ccstats import whatfor as WF
    from ccstats.stats import Scope, named_eleven, player_tables
    whole = CARD.read_text(encoding="utf-8")
    files = [(CARD.name, whole.replace("16 May 2026", "1 May 2026").encode())]
    files += [(f"rain{d}.txt", cut_short[1].replace("16 May 2026", f"{d} May 2026").encode()) for d in range(3, 8)]
    c = Career.build("Rain", files)
    k, g, m = "Kolkata Knight Riders", "Gujarat Titans", c.matches.sort_values("date")
    ids, sec = list(m.match_id), m.section.iloc[0]
    known = c.batting[(c.batting.match_id == ids[0]) & (c.batting.team == k)].set_index("player").position
    bowled = sorted(c.batting[(c.batting.match_id == ids[1]) & (c.batting.team == k)].player)
    assert len(ids) == 6 and 0 < len(bowled) < 11 and set(bowled) <= set(known.index)
    rows = named_eleven(c, c.batting[c.batting.team == k])
    assert set(rows.match_id) == {ids[0]}
    t = WF.table(c).loc[sec]
    assert {p: t.place[p] for p in bowled} == {p: known[p] for p in bowled}
    met, them = OL.eleven(c, [(sec, ids)], k)
    assert met.match_id == ids[0] and [p for _, p in them] == list(known.sort_values().index)
    faces = NF.since(c, ids, g, k)
    assert all(p["position"] != p["position"] for p in faces["new"] + faces["gone"] if p["player"] in bowled) if faces else True
    # picked by a place in the order: only the match whose card says it (played: once, not six times)
    who = bowled[0]
    at = lambda *p: player_tables(c, Scope(sections=[sec], positions=list(p)))[0].set_index("player")      # noqa: E731
    assert at(known[who]).matches[who] == 1 and who not in at(*[p for p in range(1, 12) if p != known[who]]).index
    # and one seen only like that is there to bowl, with no place at all
    only = Career.build("Rain", files[1:])
    t = WF.table(only).loc[sec]
    assert all(t.job[p] == "bowl" and t.place[p] != t.place[p] for p in bowled)


def test_nobody_batted_first_or_chased_in_a_match_without_a_ball(nobody, one_side):
    """Both sides had "chased" in a washed-out match, and it stood in their records batting first and chasing (31 December)."""
    from ccstats import teamplay as TP
    from server import teampage as TE
    g = TP.games(nobody, nobody.matches.match_id)
    assert len(g) == 2 and not g.batted_first.any() and not g.batted_second.any()
    t = TE.results_tab(nobody, nobody.matches.section.iloc[0], "All seasons", "Gujarat Titans", "all")["results"]
    assert t["rows"][0][t["cols"].index("Batted")] == "–"
    g = TP.games(one_side, one_side.matches.match_id).set_index("team")
    assert g.batted_first["Gujarat Titans"] and g.batted_second["Kolkata Knight Riders"] and g.batted_first.sum() == g.batted_second.sum() == 1


def test_what_counted_most_reads_as_the_meter_does(one_side):
    """The meter said "+0.25" for a part under one point, the line under it "0.2 of the 0.3"."""
    from pathlib import Path as P
    src = (P(__file__).resolve().parent.parent / "server" / "matchpage.py").read_text(encoding="utf-8")
    assert "{v:.1f} of the" in src
    ts = (P(__file__).resolve().parent.parent / "web" / "src" / "kit" / "matchcharts.tsx").read_text(encoding="utf-8")
    assert "tenths(" in src and "tenths(" not in ts          # (in tenths that add up since 30 December, worked out by the server since the 31st: the words and the meter read the same ones)
    # and the parts add up to the rating with the 1 every match starts at, which the meter shows too (24 December)
    from ccstats.excitement import START
    assert START == 1 and '"Every match starts at"' in ts and "start=X.START" in src


def test_nothing_that_counts_reads_an_innings_that_never_began(one_side, nobody):
    """It counted as a match with the ball ("41 wides in 11 matches", from seven), among the innings a usual score is worked out from, and as one of the matches rated for excitement: found
    in five places on 30 December, once more after 23 and 25 December. Every count goes by `stats.begun_in`; only a match's own page reads the list as the card has it."""
    import re

    from ccstats.stats import begun_in
    assert len(begun_in(one_side)) == 1 and begun_in(nobody).empty and len(nobody.innings) == 1
    assert begun_in(one_side) is begun_in(one_side)                     # (worked out once)
    whole = Career.build("Whole", [(CARD.name, CARD.read_bytes())])
    assert begun_in(whole) is whole.innings                             # (every innings began: the table itself)
    root = Path(__file__).resolve().parent.parent
    own = {"stats.py", "matchstory.py", "loader.py", "hosts.py", "fixtures.py"}        # (the table's own files; two that change who was at home in it; a match's own page)
    reads = {p.name: n for d in ("ccstats", "server") for p in sorted((root / d).glob("*.py")) if (n := len(re.findall(r"\bcareer\.innings\b", p.read_text(encoding="utf-8"))))}
    assert set(reads) <= own and reads.get("fixtures.py", 0) == 1, reads


def test_a_washed_out_match_leaves_every_count_as_it_was():
    """The same season with and without two matches abandoned before a ball, and one after the first innings: the usual scores, the extras, the ratings, how they play."""
    from ccstats import excitement as EX
    from ccstats import extras as E
    from ccstats import howtheyplay as HP
    from fakecareer import Book

    def season(rain: bool):
        b = Book()
        for i in range(6):
            mid = f"m{i}"
            b.match(mid, f"2026-05-{i + 1:02d}", "Kent", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", winner="Kent" if i % 2 else "Essex")
            for no, (t, o) in enumerate((("Kent", "Essex"), ("Essex", "Kent")), start=1):
                b.inns(mid, no, t, o, [(f"{t}{q}", 12 + q + i, 20, q < 9) for q in range(1, 12)], extras=4)
                b.bowl(mid, no, o, t, [(f"{o}{q}", 60, 40 + q, 2) for q in range(7, 12)])
        for i in range(3 if rain else 0):
            b.match(f"r{i}", f"2026-06-{i + 1:02d}", "Kent", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", result="no result", rain=True)
            b.inns(f"r{i}", 1, "Kent", "Essex", [])
        return b.career()
    dry, wet = season(False), season(True)
    ids = [set(c.matches.match_id) for c in (dry, wet)]
    d = [E.discipline(c, x).set_index("team") for c, x in zip((dry, wet), ids)]
    assert d[0].matches.to_dict() == d[1].matches.to_dict() == {"Kent": 6, "Essex": 6} and d[0].extras_per_match.to_dict() == d[1].extras_per_match.to_dict()
    assert len(EX.rate(wet, ids[1])) == len(EX.rate(dry, ids[0])) == 6
    h = [HP.how_they_play(c, x, "Essex") for c, x in zip((dry, wet), ids)]
    assert h[0]["bowling"]["innings"] == h[1]["bowling"]["innings"] == 6 and h[0]["batting"]["usual"] == h[1]["batting"]["usual"]

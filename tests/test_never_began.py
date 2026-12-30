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


def test_what_counted_most_reads_as_the_meter_does(one_side):
    """The meter said "+0.25" for a part under one point, the line under it "0.2 of the 0.3"."""
    from pathlib import Path as P
    src = (P(__file__).resolve().parent.parent / "server" / "matchpage.py").read_text(encoding="utf-8")
    assert "{v:.1f} of the" in src
    ts = (P(__file__).resolve().parent.parent / "web" / "src" / "kit" / "matchcharts.tsx").read_text(encoding="utf-8")
    assert "tenth = tenths(parts.map((p) => p.v), ex.rating)" in ts          # (both in tenths since 30 December, and the tenths add up)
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

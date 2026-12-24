"""Two players the card prints the same way (deep checks, 25 December, finds 21 and 22): whose bowling line is it when only one of them bowled, and whose award is it?"""

from __future__ import annotations

from pathlib import Path

import pytest

from ccstats import secondcount as SC
from ccstats.loader import Career

CARD = Path(__file__).parent / "fixtures" / "10_jul_2026-wrc_v_glc_blast_-_s.txt"
# Worcestershire won: R Edavalath (1st) 66, A Hose (4th) 21 off 9, G Roderick (7th) 14*, F Singh (10th) 3/27, H Darley (11th) 2/38; Gloucestershire: J Bracey 51


def build(*names, award=""):
    """The card with some players' names swapped for others' ((full name, printed surname) -> the other's), and the award given to somebody."""
    t = CARD.read_text()
    for (old, short), (new, new_short) in names:
        t = t.replace(old.ljust(16), new.ljust(16)).replace(f"b {short}", f"b {new_short}")
    if award:
        t = t.replace("Man of the match: R Edavalath", f"Man of the match: {award}")
    c = Career.build("alike", [("card.txt", t.encode())])
    c.count_fielding = False
    return c, t


def line(c, who):
    w = c.bowling[c.bowling.player == who]
    return int(w.balls.sum()), int(w.wickets.sum()), int(w.runs.sum())


def test_the_only_line_with_a_shared_name_is_the_one_lower_in_the_order():
    """The opener and the number eleven are both R Edavalath: the four overs are the number eleven's (they used to go to the opener), and so are his wickets."""
    c, t = build((("H Darley", "Darley"), ("R Edavalath", "Edavalath")))
    bat = c.batting[c.batting.team == "Worcestershire"].set_index("position").player
    assert (bat[1], bat[11]) == ("R Edavalath", "R Edavalath (2)")
    assert line(c, "R Edavalath (2)") == (24, 2, 38) and line(c, "R Edavalath") == (0, 0, 0)
    out = c.batting[c.batting.dismissal.str.contains("b Edavalath")]
    assert len(out) == 2 and (out.bowler == "R Edavalath (2)").all()
    # (the award: 66 off 36, not two wickets)
    assert c.matches.player_of_match.iloc[0] == "R Edavalath"


def test_two_lines_with_a_shared_name_stay_as_they_were():
    """Both bowled: the one who bowled more bats lower (here as many balls each: the later line on the card)."""
    c, t = build((("H Darley", "Darley"), ("T Taylor", "Taylor")))
    assert line(c, "T Taylor") == (24, 1, 31) and line(c, "T Taylor (2)") == (24, 2, 38)


def test_the_award_goes_to_the_one_who_did_it():
    """The number seven (14 not out) and the number ten (3 for 27) are both G Roderick: the award is the number ten's."""
    c, t = build((("F Singh", "Singh"), ("G Roderick", "Roderick")), award="G Roderick")
    assert line(c, "G Roderick (2)") == (24, 3, 27)
    assert c.matches.player_of_match.iloc[0] == "G Roderick (2)"


@pytest.mark.parametrize("award, side", [("A Hose", "Gloucestershire"), ("R Edavalath", "Worcestershire")])
def test_the_award_finds_its_side(award, side):
    """One in each side: A Hose made 21 for the winners, and the other A Hose 51 for the losers; R Edavalath 66, and another's 51."""
    c, t = build((("J Bracey", "Bracey"), (award, award.split()[1])), award=award)
    b = c.batting[c.batting.player == c.matches.player_of_match.iloc[0]]
    assert list(b.team.unique()) == [side]


def test_nobody_named_in_an_award_is_missing_from_the_match():
    for names, award in (((), ""), (((("J Bracey", "Bracey"), ("A Hose", "Hose")),), "A Hose"), (((("F Singh", "Singh"), ("G Roderick", "Roderick")),), "G Roderick")):
        c, _ = build(*names, award=award)
        assert set(c.matches.player_of_match) <= set(c.batting.player)


def test_the_second_counter_gives_them_out_the_same_way():
    """The site's own check of its numbers reads the cards by itself (secondcount.py): the same line must be the same player's there."""
    for swap in ((("H Darley", "Darley"), ("R Edavalath", "Edavalath")), (("H Darley", "Darley"), ("T Taylor", "Taylor")), (("F Singh", "Singh"), ("G Roderick", "Roderick"))):
        c, t = build(swap)
        card = SC.parse(t)
        xi = SC.elevens(card)
        mine = {}
        for x in card["innings"]:
            other = next(s for s in (card["home"], card["away"]) if s != x["team"])
            for w, who in zip(x["bowl"], SC.suffixed_bowling(x, xi.get(other))):
                mine[who] = (w["balls"], w["wkts"], w["runs"])
        assert mine == {p: line(c, p) for p in c.bowling.player}


def test_every_award_of_the_test_cards_is_somebody_who_played():
    from serverkit import FIXTURES
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    played = set(zip(c.batting.match_id, c.batting.player))
    m = c.matches[c.matches.player_of_match != ""]
    assert [(i, p) for i, p in zip(m.match_id, m.player_of_match) if (i, p) not in played] == []

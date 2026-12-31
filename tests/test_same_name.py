"""Two players of one side printed the same way, in the matches only one of them plays (find of 31 December: a no. 10 bowler with the hundreds of the number three who came after
him; ccstats/samename.py). The card (R Edavalath opens and gets 66; H Darley, no. 11, bowls 2/38) is made into matches of a side whose opener and number eleven share a name."""

from __future__ import annotations

import datetime as dt
import random
import re
from pathlib import Path

import pytest

from ccstats import datacheck as DC
from ccstats import samename as SN
from ccstats import secondcount as SC
from ccstats.loader import Career, from_scratch

CARD = Path(__file__).parent / "fixtures" / "10_jul_2026-wrc_v_glc_blast_-_s.txt"
TWO, OPENER, ELEVEN = "R Edavalath", "R Edavalath", "R Edavalath (2)"


def card(day: dt.date, who: str) -> tuple[str, bytes]:
    """The match on that day with "both" of them, only the "opener" or only the no. "eleven" (somebody else in the other's place)."""
    t = CARD.read_text()
    if who in ("both", "eleven"):
        t = t.replace("R Edavalath".ljust(16), "Z Opener".ljust(16) if who == "eleven" else "R Edavalath".ljust(16)).replace("H Darley".ljust(16), "R Edavalath".ljust(16)).replace("b Darley", "b Edavalath")
        t = t.replace("Man of the match: R Edavalath", "Man of the match: Z Opener") if who == "eleven" else t
    was = re.search(r"10(th)? Jul\w* 2026", t)[0]
    t = t.replace(was, f"{day.day}{'th' if 'th' in was else ''} {day:%B %Y}" if "July" in was else f"{day.day} {day:%b %Y}")
    return f"{day.day}_{day:%b_%Y}-wrc_v_glc_blast_-_s.txt".lower(), t.encode()


def season(plan: str, year: int = 2026) -> list[tuple[str, bytes]]:
    """One match a week: b = both, o = the opener alone, e = the number eleven alone."""
    return [card(dt.date(year, 5, 1) + dt.timedelta(days=7 * i), dict(b="both", o="opener", e="eleven")[x]) for i, x in enumerate(plan)]


def told(c) -> str:
    """The plan again, by what the career has (the second of them bats last)."""
    out = ""
    b = c.batting[c.batting.team == "Worcestershire"]
    for mid in c.matches.sort_values("date").match_id:
        names = set(b.player[b.match_id == mid])
        out += "b" if {OPENER, ELEVEN} <= names else "o" if OPENER in names else "e" if ELEVEN in names else "-"
    return out


PLAN = "beeoobeeeooe"


def test_the_matches_of_one_alone_go_to_the_one_who_played():
    c = Career.build("two", season(PLAN))
    assert told(c) == PLAN
    w = c.bowling[c.bowling.player.isin([OPENER, ELEVEN])]
    assert set(w.player) == {ELEVEN} and len(w) == PLAN.count("b") + PLAN.count("e") and (w.wickets == 2).all()
    b = c.batting[(c.batting.player == OPENER) & c.batting.did_bat]
    assert len(b) == PLAN.count("b") + PLAN.count("o") and (b.runs == 66).all()
    # a wicket "b Edavalath" is the number eleven's too, and the award the opener's
    assert set(c.batting.bowler[c.batting.bowler.str.contains("Edavalath")]) == {ELEVEN}
    assert (c.matches.player_of_match == OPENER).sum() == PLAN.count("b") + PLAN.count("o")


def test_the_same_whatever_order_the_matches_come_in():
    files = season(PLAN)
    whole = Career.build("two", files)
    random.Random(5).shuffle(files)
    grown = None
    for k in range(3, len(files) + 1, 3):
        grown = Career.build("two", files[:k])
    with from_scratch():
        afresh = Career.build("two", files)
    for t in ("batting", "bowling", "matches", "lone_names"):
        a, *others = [getattr(x, t).reset_index(drop=True).drop(columns=[]) for x in (whole, grown, afresh)]
        assert all(a.equals(o) for o in others), t


def test_the_matches_before_the_first_with_both_are_told_too():
    assert told(Career.build("two", season("ooeeoobe"))) == "ooeeoobe"


def test_a_name_never_printed_twice_stays_one_player():
    c = Career.build("one", season("ooooee"))
    assert told(c) == "oooooo" and c.lone_names.empty and not DC.same_side(c)


def test_two_who_cannot_be_told_apart_are_left_as_the_card_has_them():
    """Both bat third or fourth and neither bowls: nothing says who a lone one is, so nothing is moved."""
    day = lambda i: dt.date(2026, 1, 1).toordinal() + 7 * i   # noqa: E731
    games = [("t20", day(i), ((3.0, 0.0), (4.0, 0.0)) if i % 5 == 0 else ((3.0 + i % 2, 0.0),)) for i in range(30)]
    got = SN.told(games)
    assert not any(second for second, _ in got) and sum(not sure for _, sure in got) == 24


def test_one_player_at_two_places_is_not_cut_in_two():
    """A number four in one-day games who bats seventh in Tests, and one Test in ten years' cricket with a second of the name: all but that match are one player's."""
    day = lambda i: dt.date(2030, 1, 1).toordinal() + 9 * i   # noqa: E731
    games = [("multi", day(i), ((7.0, 0.1),)) if i % 3 == 0 else ("one", day(i), ((4.0, 0.1),)) for i in range(200)]
    games.append(("one", day(200), ((4.0, 0.0), (6.0, 0.0))))
    assert not any(second for second, _ in SN.told(games))


def test_a_newcomer_with_an_old_name():
    """A bowler at no. 10 for seven years; then a number three of the same name, one match with both, and the number three plays on (as on the owner's career)."""
    day = lambda y, i: dt.date(y, 1, 1).toordinal() + 9 * i   # noqa: E731
    games = [("one", day(y, i), ((10.0, 0.9),)) for y in range(2031, 2038) for i in range(6)]
    games.append(("one", day(2038, 0), ((3.0, 0.0), (10.0, 1.0))))
    games += [("one", day(2038, i), ((3.0, 0.0),)) for i in range(1, 12)] + [("multi", day(2038, 13 + i), ((4.0, 0.0),)) for i in range(5)]
    got = [second for second, _ in SN.told(games)]
    assert got == [True] * 42 + [False] * 17


def test_the_counters_follow():
    """The site's own number check and the deep checks read each card again: with the names told apart, everybody's figures are the same as the site's."""
    c = Career.build("two", season(PLAN))
    lone = SC.lone_seconds(c)
    assert sum(len(x) for x in lone.values()) == PLAN.count("e")
    for r in c.matches.itertuples():
        k = SC.with_seconds(SC.parse(c.texts[r.source]), lone.get(r.match_id))
        x = next(i for i in k["innings"] if i["team"] == "Worcestershire")
        assert SC.suffixed_batting(x) == c.batting[(c.batting.match_id == r.match_id) & (c.batting.team == "Worcestershire")].sort_values("position").player.tolist()
        y = next(i for i in k["innings"] if i["team"] != "Worcestershire")
        assert SC.suffixed_bowling(y, SC.elevens(k).get("Worcestershire")) == c.bowling[(c.bowling.match_id == r.match_id) & (c.bowling.team == "Worcestershire")].player.tolist()


def test_data_check_lists_them_and_can_give_them_all_back():
    files = season(PLAN)
    c = Career.build("two", files)
    (x,) = DC.same_side(c)
    assert (x["team"], x["first"], x["second"], x["both"], x["first_alone"], x["second_alone"], x["unsure"]) == ("Worcestershire", OPENER, ELEVEN, 2, 4, 6, 0)
    assert x["does"] == ["bats 1, hardly bowls", "bats 11, bowls 4 overs an innings"]
    pv = DC.preview(c, "first_always", dict(team="Worcestershire", player=TWO))
    assert [r["matches"] for r in pv["before"]] == [6, 8] and [r["matches"] for r in pv["after"]] == [12, 2]
    fixes, said = DC.change(c, "first_always", dict(team="Worcestershire", player=TWO))
    after = Career.build("two", files, fixes)
    assert told(after) == PLAN.replace("e", "o") and not DC.same_side(after)
    n = lambda who: after.batting[after.batting.player == who].match_id.nunique()   # noqa: E731
    assert [n(OPENER), n(ELEVEN)] == [r["matches"] for r in pv["after"]]
    (mine,) = [y for y in DC.your_changes(after) if y["kind"] == "first_always"]
    back, _ = DC.change(after, "undo", dict(kind="first_always", key=mine["key"]))
    assert told(Career.build("two", files, back)) == PLAN
    with pytest.raises(DC.Refused):
        DC.change(after, "first_always", dict(team="Worcestershire", player=TWO))


def test_the_award_goes_to_the_one_who_played_alone():
    """The number eleven, alone in the side, player of the match: the award went to the opener who wasn't there (GitHub's count of 31 December; his first match was before his debut)."""
    cards = [(n, t.replace(b"Man of the match: Z Opener", b"Man of the match: R Edavalath")) for n, t in season(PLAN)]
    c = Career.build("two", cards)
    assert told(c) == PLAN
    who = dict(zip(c.matches.sort_values("date").match_id, PLAN))
    got = dict(zip(c.matches.match_id, c.matches.player_of_match))
    assert {got[m] for m, x in who.items() if x == "e"} == {ELEVEN} and {got[m] for m, x in who.items() if x != "e"} == {OPENER}

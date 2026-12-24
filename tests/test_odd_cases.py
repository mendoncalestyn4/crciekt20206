"""The odd-cases library (your picks of 14 November): every rare way of getting out read right and counted right (hit
wicket, obstructing the field, handled the ball, hit the ball twice, timed out, retired out, retired hurt, absent hurt),
and an alarm for anything the site doesn't know (a dismissal it can't read, a line it doesn't understand). Each case is
a real scorecard with one line changed, so the rest of the card still adds up."""

from pathlib import Path

import pytest

from ccstats.loader import Career
from ccstats.parser import RUN_OUTS, parse_scorecard, validate_match

CARD = Path(__file__).parent / "fixtures" / "11_mar_2026-aus_v_ind_wc20_-_f.txt"
TEXT = CARD.read_text(errors="replace")
RUN_OUT = "T Head          run out                   3    6    -   -"
LBW = "K Yadav         lbw b Bell                20   9    3   1"


def card(old: str, new: str):
    assert old in TEXT
    return parse_scorecard(TEXT.replace(old, new), CARD.name)


def entry(m, player):
    return next(b for i in m.innings for b in i.batting if b.player == player)


def test_the_card_itself_is_clean():
    assert validate_match(parse_scorecard(TEXT, CARD.name)) == []


def test_hit_wicket_is_the_bowlers_wicket():
    m = card(LBW, "K Yadav         hit wicket b Bell         20   9    3   1")
    e = entry(m, "K Yadav")
    assert (e.how_out, e.bowler, e.not_out, e.did_bat) == ("hit wicket", "G Bell", False, True)   # the full name
    assert validate_match(m) == []          # still Bell's wicket, so the bowling still adds up


@pytest.mark.parametrize("text,kind", [("obstructing the field", "obstructing"), ("handled the ball", "obstructing"),
                                       ("hit the ball twice", "obstructing"), ("timed out", "timed out"),
                                       ("retired out", "retired out")])
def test_outs_that_are_not_the_bowlers(text, kind):
    """Like a run-out: a wicket for the side, none for any bowler (so it swaps cleanly for the card's run-out)."""
    m = card(RUN_OUT, f"T Head          {text:<26}3    6    -   -")
    e = entry(m, "T Head")
    assert (e.how_out, e.bowler, e.not_out) == (kind, "", False)
    assert kind in RUN_OUTS and validate_match(m) == []


def test_retired_hurt_is_not_out_and_not_a_wicket():
    """Swapped for a run-out, the innings has one wicket fewer than the card says, and the check says so: a retired
    hurt batter is not out."""
    m = card(RUN_OUT, "T Head          retired hurt              3    6    -   -")
    e = entry(m, "T Head")
    assert (e.how_out, e.not_out, e.did_bat) == ("retired hurt", True, True)
    assert any("dismissals do not match the wickets" in p for p in validate_match(m))


def test_absent_hurt_did_not_bat():
    """A batter who didn't bat, printed instead as absent hurt: no innings, and the card still adds up."""
    for f in sorted(CARD.parent.glob("*.txt")):
        text = f.read_text(errors="replace")
        m = parse_scorecard(text, f.name)
        dnb = next((b for i in m.innings for b in i.batting if not b.did_bat), None)
        line = next((l for l in text.splitlines() if dnb and l.strip() == dnb.player), None)
        if line:
            break
    else:
        pytest.skip("no batter who didn't bat in the test set")
    m = parse_scorecard(text.replace(line, f"{dnb.player:<16}absent hurt", 1), f.name)
    e = entry(m, dnb.player)
    assert (e.how_out, e.did_bat) == ("absent", False) and validate_match(m) == []


def test_a_dismissal_the_site_doesnt_know_raises_the_alarm():
    m = card(LBW, "K Yadav         stood on the stumps       20   9    3   1")
    problems = validate_match(m)
    assert any("is not one the site knows" in p for p in problems), problems


def test_a_line_the_site_doesnt_understand_raises_the_alarm():
    m = card(RUN_OUT, RUN_OUT + "\nA line from a newer version of the game")
    problems = validate_match(m)
    assert any("a line not understood" in p and "newer version" in p for p in problems), problems


def test_every_rare_dismissal_reaches_the_numbers():
    """Read into a career: hit wicket counts as the bowler's wicket, obstructing as the side's wicket only, and
    absent hurt is no innings at all."""
    t = TEXT.replace(LBW, "K Yadav         hit wicket b Bell         20   9    3   1").replace(
        RUN_OUT, "T Head          obstructing the field     3    6    -   -")
    c = Career.build("Odd cases", [(CARD.name, t.encode())])
    bat = c.batting.set_index("player")
    assert bat.loc["K Yadav"].how_out == "hit wicket" and bool(bat.loc["K Yadav"].out)
    assert bat.loc["T Head"].how_out == "obstructing" and bool(bat.loc["T Head"].out)
    assert c.problems.empty


# ------------------------------------------------------------------ shortened names (your pick of 14 November)
from ccstats.parser import BattingEntry, BowlingEntry, Innings, _assign_bowlers, resolve_candidates  # noqa: E402


def test_the_games_short_forms_match_one_player():
    assert resolve_candidates("L'-Cachet", ["K Klein", "Z Lion-Cachet", "S Snater"]) == ["Z Lion-Cachet"]
    assert resolve_candidates("K'r Reddy", ["N Kumar Reddy", "K Reddy Singh"]) == ["N Kumar Reddy"]
    assert resolve_candidates("G'sworthy", ["L Goldsworthy", "G Worthy"]) == ["L Goldsworthy"]
    assert resolve_candidates("Khan", ["S Khan", "M Abbas"]) == ["S Khan"]


def _inn(bowlers, dismissals):
    inn = Innings("Railways", 1, 1)
    inn.bowling = [BowlingEntry(p, 60, 30, w) for p, w in bowlers]
    inn.batting = [BattingEntry(f"Batter {k}", k + 1, dismissal=f"b {d}", how_out="bowled", bowler=d, did_bat=True)
                   for k, d in enumerate(dismissals)]
    return inn


def test_two_bowlers_with_the_same_printed_name_share_their_wickets():
    """Two "A Singh" in one attack (and an S Singh): "b Singh" goes to the A Singh with wickets, never left as a
    "Singh" who doesn't exist."""
    inn = _inn([("A Singh", 2), ("A Singh", 0), ("S Singh", 0)], ["Singh", "Singh"])
    _assign_bowlers(inn)
    assert [b.bowler for b in inn.batting] == ["A Singh", "A Singh"]


def test_bowlers_the_card_cant_tell_apart_are_both_named():
    """'b Jansen' with D Jansen and M Jansen both taking wickets: the card doesn't say which, so both are named (each
    one's own figures stay right); with only one of them taking wickets, it's him."""
    inn = _inn([("D Jansen", 1), ("M Jansen", 1)], ["Jansen", "Jansen"])
    _assign_bowlers(inn)
    assert [b.bowler for b in inn.batting] == ["D Jansen or M Jansen"] * 2
    inn = _inn([("D Jansen", 2), ("M Jansen", 0)], ["Jansen", "Jansen"])
    _assign_bowlers(inn)
    assert [b.bowler for b in inn.batting] == ["D Jansen", "D Jansen"]


def test_a_bowler_who_matches_nobody_is_flagged():
    m = parse_scorecard(TEXT, CARD.name)
    b = next(b for i in m.innings for b in i.batting if b.how_out == "bowled")
    b.bowler = "Nobody"
    assert any("matches no bowler on the card" in p for p in validate_match(m))


def test_the_match_page_names_the_wickets_it_cant_credit():
    from server import matchpage as MP
    t = TEXT
    c = Career.build("Unclear", [(CARD.name, t.encode())])
    mid = c.matches.match_id.iloc[0]
    row = c.batting[(c.batting.match_id == mid) & c.batting.how_out.eq("bowled")].index[0]
    c.batting.loc[row, "bowler"] = "D Jansen or M Jansen"
    un = MP.checked(c, mid)["unclear"]
    assert len(un) == 1 and "the card doesn't say whether D Jansen or M Jansen took it" in un[0]


def test_bowlers_of_a_side_that_never_batted_played_the_match():
    """Found on the owner's save (2 December): in a game abandoned after one innings (Australia v Bangladesh, T20 World
    Cup 2030), the side that never batted has no batting list, so its XI isn't on the card; L Scott's 2 wickets counted
    but the game wasn't one of his matches. Everyone who bowled now has a "did not bat" line at the foot of the order and
    plays the match everywhere; no batting figure changes."""
    from pathlib import Path
    from ccstats.stats import Scope, player_tables
    p = Path(__file__).parent / "fixtures" / "16_may_2026-klk_v_gjt_ipl.txt"
    lines = p.read_text().splitlines()
    cut = lines.index("*" * 60, 30)   # after Gujarat's innings and its bowling
    text = "\n".join(lines[:cut]) + "\n************************************************************\nMatch abandoned\n"
    c = Career.build("Abandoned", [("abandoned.txt", text.encode())])
    kkr = c.batting[c.batting.team == "Kolkata Knight Riders"]
    bowled = set(c.bowling[c.bowling.team == "Kolkata Knight Riders"].player)
    assert set(kkr.player) == bowled == {"V Arora", "U Malik", "V C'avarthy", "R Ravindra", "A Roy"}
    assert (~kkr.did_bat).all() and (kkr.how_out == "dnb").all() and kkr.position.between(7, 11).all()
    assert kkr.position.is_unique
    b, w, _, _ = player_tables(c, Scope())
    assert b.set_index("player").matches["R Ravindra"] == 1 and b.set_index("player").innings["R Ravindra"] == 0
    assert w.set_index("player").wickets["R Ravindra"] == 3
    gt = c.batting[c.batting.team == "Gujarat Titans"]
    assert gt.runs.sum() == 203 and len(gt) == 11            # the side that batted is as printed


def test_a_game_abandoned_without_a_ball_is_nobodys_match_but_stays_in_the_results():
    """Found on the owner's save (2 December): a game abandoned before a ball was bowled prints one side's XI as "did
    not bat" and not the other's, so half the players got a match from it. By the official rule nobody played it; it
    stays a game in the results (an abandoned game, a point each in a table)."""
    from ccstats.stats import Scope, player_tables
    xi = ["S Gill", "S Sudharsan", "K Kushagra", "G Phillips", "C Esterhuizen", "N Sindhu", "A Rawat", "W Sundar",
          "J Holder", "S Kishore", "K Rabada"]
    sep, rule = "*" * 60, "-" * 60
    text = "\n".join([sep, "Gujarat Titans v Kolkata Knight Riders", "Indian Premier League - 20 May 2026", sep, "",
                      "Gujarat Titans - 1st Innings              R    B    4s  6s", rule, *[f"{p:<16}" for p in xi], rule,
                      "Extras:                                   0", "TOTAL: (0 wkts, 0 overs)                  0", "", sep,
                      "", "                O      D     R      W     Econ", rule, rule, "Fall of Wickets:", "", "", "", sep,
                      "Match abandoned", sep, ""])
    c = Career.build("No ball", [("noball.txt", text.encode())])
    assert len(c.matches) == 1 and c.matches.result.iloc[0] == "Match abandoned"
    assert c.batting.empty and c.bowling.empty
    b, w, _, _ = player_tables(c, Scope())
    assert b.empty or not b.player.isin(xi).any()


def test_a_few_tour_matches_are_never_a_players_best_format_over_a_long_one():
    """16 December, the owner's save: M Gates' best format was Tour matches (3 matches, +136%) over 159 Tests."""
    import numpy as np
    import pandas as pd
    from ccstats.playerdeep import pick_best
    d = pick_best(pd.DataFrame(dict(section=["Tests", "ODIs", "Tour matches"], matches=[159, 160, 3],
                                    score=[60.0, 53.0, 136.0])))
    assert list(d.section[d.best]) == ["Tests"]
    short = pick_best(pd.DataFrame(dict(section=["T20 Blast", "Tour matches"], matches=[4, 3], score=[10.0, 30.0])))
    assert list(short.section[short.best]) == ["Tour matches"]           # nothing long: the short ones decide
    none = pick_best(pd.DataFrame(dict(section=["Tests"], matches=[2], score=[np.nan])))
    assert not none.best.any()


def test_two_innings_in_a_spot_never_beat_two_hundred_in_another():
    """16 December, the owner's save: the Planner opened with M Gates from 2 innings there (+108) over his 234 at 4
    and 5. Spots with 5 innings or more decide; a player with none that long keeps the short ones."""
    import pandas as pd
    from ccstats.players import suggested_order, _settled_spots
    d = pd.DataFrame(dict(player=["Gates", "Gates", "Pope", "New"], group=["Openers (1–2)", "4 and 5", "Openers (1–2)", "No. 3"],
                          innings=[2, 234, 40, 3], vs_avg=[107.9, 7.3, 5.0, 12.0]))
    assert set(map(tuple, _settled_spots(d)[["player", "group"]].values)) == {
        ("Gates", "4 and 5"), ("Pope", "Openers (1–2)"), ("New", "No. 3")}
    order = suggested_order(d)
    assert order[order.player == "Gates"].group.iloc[0] == "4 and 5"

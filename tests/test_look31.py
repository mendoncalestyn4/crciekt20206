"""What the pictures of a long career showed on 31 December, each with a test of its own: small things that were wrong in words, sums and lists, never in a total."""
import itertools
import random

import numpy as np
import pandas as pd
import pytest

from fakecareer import Book
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    from ccstats.loader import Career
    return Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])


SPOTS = ["Openers (1–2)", "Openers (1–2)", "No. 3", "4 and 5", "4 and 5", "6 and 7", "6 and 7"]


def test_the_suggested_order_is_the_best_of_every_order():
    """Each place took the best one left for it, from the top down: a batter 13 above the average at 4 and 5 went in at 3 for one more there. Now no order of the same players
    adds up to more, whatever anybody tries (forty sides, every order of each weighed)."""
    from ccstats.players import suggested_order
    dice = random.Random(31)
    for _ in range(40):
        rows = [dict(player=f"P{i}", group=g, innings=dice.randint(5, 60), vs_avg=round(dice.gauss(0, 15), 1)) for i in range(dice.randint(3, 8)) for g in dict.fromkeys(SPOTS) if dice.random() < .6]
        if not rows:
            continue
        got, worth = suggested_order(pd.DataFrame(rows)), {(r["player"], r["group"]): r["vs_avg"] for r in rows}
        assert got.player.is_unique and got.slot.tolist() == sorted(got.slot.tolist())
        at_home = [r for r in got.itertuples() if r.group == SPOTS[int(r.slot) - 1]]
        who = sorted({r["player"] for r in rows}) + [None] * 7
        best = max(((sum((p, g) in worth for p, g in zip(o, SPOTS)), round(sum(worth.get((p, g), 0) for p, g in zip(o, SPOTS)), 6)) for o in
                    itertools.permutations(who[:max(7, len(who) - 7)], 7)), default=(0, 0)) if len(who) - 7 <= 8 else None
        assert (len(at_home), round(sum(r.vs_avg for r in at_home), 6)) == best, rows


def test_a_pair_has_one_usual_wherever_its_said(career):
    """"Usual 4.0" on one tab of the preview, 4.3 for the same 23 meetings on the next: what's usual comes from every match here, only the meetings asked about are counted. So two parts of
    the matches add up to the whole, pair by pair."""
    from ccstats import realluck as RL
    ids = career.matches[career.matches.section == "ODIs"].sort_values("date").match_id.tolist()
    whole, parts = RL.duels(career, ids)["rows"], [RL.duels(career, x, among=ids)["rows"] for x in (ids[::2], ids[1::2])]
    assert whole and set(whole) == set(parts[0]) | set(parts[1])
    for k, (met, times, due) in whole.items():
        got = [p.get(k, (0, 0, 0.0)) for p in parts]
        assert (sum(g[0] for g in got), sum(g[1] for g in got)) == (met, times) and sum(g[2] for g in got) == pytest.approx(due)


def test_the_highest_not_out_has_its_star():
    """"109" in the series' leaders over "109*" in the table under it."""
    from ccstats.tables import series_leaders
    b = Book()
    for i in (1, 2):
        b.match(f"m{i}", f"2026-05-0{i}", "Kent", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", winner="Kent")
    b.inns("m1", 1, "Kent", "Essex", [("Star", 109, 100, False), ("Both", 40, 30, True), ("Out", 70, 60, True)])
    b.inns("m2", 1, "Kent", "Essex", [("Star", 30, 40, True), ("Both", 40, 30, False), ("Out", 12, 9, False)])
    c = b.career()
    bat = series_leaders(c, c.matches.match_id)[0].set_index("player")
    assert bat.hs.to_dict() == {"Star": 109, "Both": 40, "Out": 70} and bat.hs_no.to_dict() == {"Star": True, "Both": True, "Out": False}


def test_what_a_player_added_is_the_sum_of_the_two_as_they_are_read(career):
    from server import versuslook as VS
    m = career.matches[career.matches.section == "ODIs"]
    a, b = m.home.iloc[0], m.away.iloc[0]
    mine = lambda t: set(m.match_id[(m.home == t) | (m.away == t)])      # noqa: E731
    d = VS.added(career, a, b, {t: [(set(m.match_id), mine(t))] for t in (a, b)}, ["ODIs"], "in ODIs")["together"]
    both = [r for r in d if r["bat"] is not None and r["ball"] is not None]
    assert both and all(r["both"] == round(r["bat"]) + round(r["ball"]) for r in both)
    assert [r["both"] for r in d] == sorted((r["both"] for r in d), reverse=True)


def test_a_sum_and_a_difference_are_those_of_the_figures_shown():
    from ccstats.stats import between
    assert (between(80.6, 35.6), between(69.4, 68.4), between(8.571, 8.128, 2), between(50.5, 49.5)) == (45, 1, 0.44, 0)
    assert np.isnan(between(np.nan, 3))


def test_the_planner_shows_a_player_under_the_side_it_plans_for(career):
    """One of Canada's has the same printed name as an India bowler, and played later: Canada's logo stood in India's bowling plan."""
    from server import whoteams as WT
    m = career.matches.sort_values(["date", "match_id"], kind="stable")
    b = career.batting.merge(m[["match_id", "date", "section"]], on="match_id").sort_values(["date", "match_id"], kind="stable")
    two = [(p, s, g.team.unique()) for (p, s), g in b.groupby(["player", "section"]) if g.team.nunique() > 1]
    if not two:
        b2 = Book()
        for i, (h, a) in enumerate((("India", "England"), ("Canada", "England")), start=1):
            b2.match(f"m{i}", f"2026-05-0{i}", h, a, section="ODIs", fmt="ODI", winner=h).inns(f"m{i}", 1, h, a, [("A Patel", 20, 20, True)])
        career, two = b2.career(), [("A Patel", "ODIs", ["India", "Canada"])]
    p, s, teams = two[0]
    page = lambda t: dict(team=t, section=s, body=dict(plan=dict(cols=["Bowler", "Wkts"], rows=[[p, 3], ["Nobody", 1]], num=[1])))      # noqa: E731
    for t in teams:
        assert WT.annotate(page(t), career, "/api/planner?tab=Bowling plan")["body"]["plan"]["who_teams"][0] == t
    assert WT.annotate(page(teams[0]), career, "/api/stories")["body"]["plan"]["who_teams"][0] == teams[-1], "anywhere else, the side they play for now"


def test_your_squad_against_them_is_listed_by_what_each_is_in_the_side_for(career):
    from ccstats import seasonal as SN
    from ccstats import whatfor as WF
    m = career.matches[career.matches.section == "ODIs"]
    seen = 0
    for t, o in {(x, y) for x, y in zip(m.home, m.away)}:
        bat, bowl = SN.picks_against(career, set(m.match_id), t, o)
        assert set(bat.player) <= WF.who(career, ["ODIs"], "bat") and set(bowl.player) <= WF.who(career, ["ODIs"], "bowl")
        seen += len(bat) + len(bowl)
    assert seen


def test_the_three_columns_say_when_they_do_not_add_up():
    """Two of a side with one surname: the card says "b Sharma", so the wicket is in the bowler's figures and not where it came from."""
    from server import plannerpage as PG
    b = Book()
    for i in range(6):
        b.match(f"m{i}", f"2026-05-0{i + 1}", "Kent", "Essex", section="One-Day Cup", fmt="List A", level="Domestic", winner="Kent")
        b.inns(f"m{i}", 1, "Kent", "Essex", [(f"K{q}", 10, 10, True) for q in range(11)])
        b.inns(f"m{i}", 2, "Essex", "Kent", [(f"E{q}", 10, 10, True) for q in range(11)])
        b.bowl(f"m{i}", 1, "Essex", "Kent", [(f"E{q}", 60, 40, 2) for q in range(6, 11)])
        b.bowl(f"m{i}", 2, "Kent", "Essex", [(f"K{q}", 60, 40, 2) for q in range(6, 11)])
    c = b.career()
    t = PG._bowling(c, set(c.matches.match_id), "Kent", "One-Day Cup", False)["plan"]
    assert t["rows"] and all(r[3] + r[4] + r[5] < r[2] for r in t["rows"]) and "can add up to fewer than Wkts" in t["note"]

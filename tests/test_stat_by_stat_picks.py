"""Stat by stat with anything picked (deep checks 63 and 77, 25 December). The page was counted again with 2,000 picks at random; what that found has a test here, and the kind of it: every
figure with every sort of pick gives a page, not an error, and only players who did something in those matches are ranked."""

from __future__ import annotations

import pytest

import longcareer as LC
from ccstats import breakers as BR
from ccstats import deep as D
from ccstats import leaders as L
from ccstats.loader import Career
from ccstats.stats import Scope, rank
from server import leaderspage as LP


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons of every kind of cricket (1,278 matches)."""
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def page(career, **q) -> dict:
    return LP.stat_by_stat(career, q, [])


PICKS = [dict(), dict(seasons="{season}"), dict(seasons="{season}", section="ODIs|T20Is"), dict(section="ODIs|T20Is|Tests"), dict(result="won"), dict(result="lost", seasons="{season}"), dict(result="chasing"),
         dict(venues="Home"), dict(venues="Away|Neutral", inns="1"), dict(inns="2", view="Worst"), dict(teams="{team}"), dict(opps="{team}", seasons="{season}"), dict(teams="{team}", seasons="{season}", section="ODIs|T20Is"),
         dict(measure="season"), dict(measure="section", section="ODIs|T20Is"), dict(measure="season", section="ODIs|T20Is", seasons="{season}"), dict(min="0", view="Worst"), dict(min="0", pos="8 to 11"), dict(min="0", single="1", posn="9")]


@pytest.mark.parametrize("disc", L.DISCS)
def test_every_figure_with_every_sort_of_pick_gives_a_page(two, disc):
    """Until 25 December "Stands broken" with one season picked was an error in place of the page, and "Chases finished" over several formats said that nobody qualified."""
    m = two.matches[two.matches.section == "ODIs"]
    season, team = sorted(m.season.unique())[-1], m.home.value_counts().index[0]
    for p in PICKS:
        q = {"section": "ODIs", **{k: v.format(season=season, team=team) for k, v in p.items()}}
        if disc == "Bowling" and ("pos" in q or "posn" in q):
            continue
        for s in page(two, disc=disc, **q)["stats"]:
            d = page(two, disc=disc, stat=s["id"], **q)
            assert "look_missing" not in d, (q, s["id"], d.get("look_missing"))
            if d.get("none"):
                assert "teams" in q or "posn" in q or "opps" in q or q.get("result") == "chasing", (q, s["id"], d["none"])
                continue
            assert d["bars"]["rows"] and d["table"]["rows"], (q, s["id"])
            assert all(r["text"] not in ("nan", "–", "") for r in d["bars"]["rows"]), (q, s["id"])
            assert not any("0%" in str(r[d["table"]["cols"].index("Rank %")]).split() for r in d["table"]["rows"]), (q, s["id"])


def test_a_bowlers_broken_stands_go_by_every_pick(two):
    """Won, lost, home, away, first or second, against whom: until 25 December only the competition, the season and the team told."""
    m = two.matches[two.matches.section == "ODIs"]
    b = BR.broken(two, m.match_id).merge(m[["match_id", "home", "away", "neutral", "winner", "loser", "batted_first"]], on="match_id")
    other = b.away.where(b.home == b.team, b.home)
    opp = other.value_counts().index[0]
    want = {("result", "won"): b.winner == b.team, ("result", "lost"): b.loser == b.team, ("result", "chasing"): (b.batted_first != b.team) & (b.batted_first != ""), ("venues", "Home"): ~b.neutral.astype(bool) & (b.home == b.team),
            ("venues", "Away"): ~b.neutral.astype(bool) & (b.away == b.team), ("inns", "1"): b.innings_no == 1, ("inns", "2"): b.innings_no == 2, ("opps", opp): other == opp}
    whole = b.bowler.value_counts()
    for (k, v), keep in want.items():
        d = page(two, section="ODIs", disc="Bowling", stat="stands_broken", top="all", min="0", **{k: v})
        n = b[keep].bowler.value_counts()
        said = {r["player"]: int(r["text"]) for r in d["bars"]["rows"]}
        assert said and said == {p: int(n.get(p, 0)) for p in said} and sum(said.values()) == int(keep.sum()) < whole.sum(), (k, v)


def test_nobody_is_ranked_who_did_nothing_there(two):
    """In the side, but never in to bat at those places: not among the "worst" with 0 runs, and not counted as qualifying."""
    seen = 0
    for q in (dict(min="0", single="1", posn="9|10|11"), dict(min="0", pos="8 to 11", inns="2"), dict(min="0", view="Worst")):
        for stat in ("runs", "sixes", "ducks", "runs_above_average"):
            d = page(two, section="T20Is", top="all", stat=stat, **q)
            at = d["table"]["cols"].index("Inns")
            assert all(int(r[at]) > 0 for r in d["table"]["rows"]), (q, stat)
            seen += len(d["table"]["rows"])
    b = two.batting[two.batting.match_id.isin(two.matches[two.matches.section == "T20Is"].match_id) & two.batting.position.isin([9, 10, 11])]
    assert seen and set(b.player) - set(b[b.did_bat].player), "somebody who was never in has to be there for this to say anything"


def test_rates_over_several_formats_are_each_ones_against_its_own(two):
    """The owner's rule of 23 December. Everybody thrown together, a list by average is headed by whoever plays the format with the highest averages."""
    for disc, stats in (("Batting", ("average", "strike_rate", "boundary_pct", "balls_per_out", "rotation")), ("Bowling", ("economy", "strike_rate", "average"))):
        for s in stats:
            d = page(two, section="ODIs|T20Is|Tests", disc=disc, stat=s)
            assert d["measure"] == "section" and "(each against its own average)" in d["statdef"]["note"], s
            fair, _ = D.fair_index(two, Scope(sections=["ODIs", "T20Is", "Tests"]), disc, s, "section")
            top = d["bars"]["rows"]
            assert all(r["text"].endswith("%") and r["value"] == pytest.approx(fair[r["player"]], abs=0.006) for r in top), s
            assert [round(r["value"], 2) for r in top] == sorted((round(r["value"], 2) for r in top), reverse=True)
        d = page(two, section="ODIs|T20Is|Tests", disc=disc, stat="runs" if disc == "Batting" else "wickets")
        assert d["measure"] == "all" and "against" not in d["statdef"]["note"].split(":")[0]
        d = page(two, section="ODIs|T20Is|Tests", disc=disc, stat=stats[0], measure="all")
        assert d["measure"] == "all" and "(everybody together)" in d["statdef"]["note"]


def test_the_list_opens_with_players_who_have_played(two):
    """The minimum it opens with goes by the career: until 25 December 60 balls were enough whatever had been played, and the best average of all was somebody's of two innings."""
    for sec in ("Tests", "ODIs", "T20Is", "ODIs|T20Is"):
        for disc in L.DISCS:
            d = page(two, section=sec, disc=disc, stat="average", top="all")
            at, bf = d["table"]["cols"].index("Inns"), d["minimum"]["value"]
            n = [int(r[at]) for r in d["table"]["rows"]]
            assert bf in [o["v"] for o in d["minimum"]["options"]] and len(n) >= L.QUALIFY, (sec, disc)
            t, base = L.tables(two, Scope(sections=sec.split("|")), disc)
            from ccstats.leaderlook import enough
            each = t.balls.sum() / t.innings.sum()
            bigger = [v for v in (o["v"] for o in d["minimum"]["options"]) if v > bf]
            assert bf <= max(enough(t.innings[t.innings > 0])[1] * each, d["minimum"]["options"][1]["v"]) and (not bigger or bigger[0] > enough(t.innings[t.innings > 0])[1] * each or (t.balls >= bigger[0]).sum() < L.QUALIFY)


def test_level_players_come_by_the_rule_not_by_a_hair(two):
    """Equal to the last digit shown and to six more, one with 0.1 + 0.2 and one with 0.3: the one who needed fewer balls first, then by name."""
    from types import SimpleNamespace

    import pandas as pd
    t = pd.DataFrame(dict(player=["C", "B", "A"], x=[0.1 + 0.2, 0.3, 0.3], balls=[20, 50, 20]))
    st = SimpleNamespace(column="x", better="high", keepers_only=False)
    assert list(rank(t, st).player) == ["A", "C", "B"] and list(rank(t, st, best=False).player) == ["B", "A", "C"]
    assert "_level" not in rank(t, st)


def test_the_player_looked_for_shares_a_place_with_whoever_is_level(two):
    d = page(two, section="T20Is", stat="fifty_plus", top="all")
    rows = d["bars"]["rows"]
    twins = [b for a, b in zip(rows, rows[1:]) if a["place"] == b["place"]]
    assert twins
    from ccstats.stats import ordinal
    for r in twins[:5]:
        assert f"{ordinal(r['place'])} of {len(rows)}" in page(two, section="T20Is", stat="fifty_plus", top="all", find=r["player"])["found"]

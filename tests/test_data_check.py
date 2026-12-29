"""Data check suggestions, manual fixes (and undoing them), and the search box."""

import copy
from pathlib import Path

import pytest

from ccstats import checks
from ccstats.parser import resolve_candidates
from ccstats.loader import Career, Fixes
from ccstats.stats import Scope, player_tables

ROOT = Path(__file__).parent.parent
FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))


@pytest.fixture(scope="module")
def career():
    return Career.build("dc", [(p.name, p.read_bytes()) for p in FIXTURES])


def test_unclear_catches_list_the_right_candidates(career):
    u = checks.uncredited(career)
    assert len(u) == (~career.fielding.resolved).sum() > 0
    for r in u.itertuples():
        assert len(r.candidates) == len(set(r.candidates))  # each player once, even in a two-innings match
        # the players the printed name fits come first, then the rest of the side (however many fit: on the owner's
        # save often one, or none for a substitute fielder, so "the first two" held only on the test cards)
        assert list(r.candidates[:len(r.likely)]) == list(r.likely), (r.printed, r.candidates)
        assert set(r.likely) <= set(resolve_candidates(r.printed, list(r.candidates))), (r.printed, r.likely)


def test_crediting_a_catch_moves_it_and_undo_restores_it(career):
    u = checks.uncredited(career).iloc[0]
    who = u.candidates[0]
    section = career.matches.set_index("match_id").loc[u.match_id, "section"]
    before = player_tables(career, Scope(sections=[section]))[2].set_index("player").catches.get(who, 0)
    fixed = career.with_fixes(Fixes(credits={u.credit_key: who}))
    after = player_tables(fixed, Scope(sections=[section]))[2].set_index("player").catches.get(who, 0)
    assert after == before + (1 if u.kind == "caught" else 0)
    assert len(checks.uncredited(fixed)) == len(checks.uncredited(career)) - 1
    undone = fixed.with_fixes(Fixes())
    assert len(checks.uncredited(undone)) == len(checks.uncredited(career))


def test_split_suggestions_and_splitting(career):
    """A name for two teams in one season is now split by itself (14 November); kept together by the user's choice,
    it's suggested as before, and the user's own split works the same way."""
    a = career.auto_splits[career.auto_splits.player == "A Sharma"]
    assert a["where"].str.contains("Indian Premier League 2026").any()
    assert checks.split_suggestions(career).empty
    together = career.with_fixes(Fixes(keep_together=["A Sharma"]))
    s = checks.split_suggestions(together)
    ipl = s[s.section == "Indian Premier League"]
    assert "A Sharma" in set(ipl.player)
    fixed = career.with_fixes(Fixes(keep_together=["A Sharma"], splits=[
        {"player": "A Sharma", "team": "Gujarat Titans", "new_name": "A Sharma (Gujarat Titans)"}]))
    b = fixed.batting
    assert set(b[b.player == "A Sharma (Gujarat Titans)"].team) == {"Gujarat Titans"}
    assert "Gujarat Titans" not in set(b[b.player == "A Sharma"].team)
    assert len(b) == len(career.batting)  # nothing lost
    assert "A Sharma" not in set(checks.split_suggestions(fixed).query("section == 'Indian Premier League'").player)


def test_merge_moves_every_row_and_undo_restores_it(career):
    bat, _, _, _ = player_tables(career, Scope(sections=["Tests"]))
    a, b = "J Bethell", "J Root"
    runs = bat.set_index("player").runs
    fixed = career.with_fixes(Fixes(merges={a: b}))
    bat2 = player_tables(fixed, Scope(sections=["Tests"]))[0].set_index("player")
    assert a not in bat2.index and bat2.runs[b] == runs[a] + runs[b]
    assert player_tables(fixed.with_fixes(Fixes()), Scope(sections=["Tests"]))[0].set_index("player").runs[a] == runs[a]


def test_merge_suggestions_never_pair_players_from_the_same_match(career):
    fake = copy.copy(career)
    b = career.batting.copy()
    # make a second spelling of a real player in other matches only
    target = b[b.player == "S Gill"].match_id.unique()
    b.loc[b.match_id.isin(target[:2]) & (b.player == "S Gill"), "player"] = "S  Gill"
    fake.batting = b
    from ccstats import lookalike as LA
    # his first two games under the second spelling, straight before the rest: beyond doubt, so it's one of the pairs
    # joined by themselves (26 November), not one of those waiting for a click
    every = LA.pairs(LA.from_tables(fake.batting, fake.bowling, fake.matches))
    assert {("S Gill", "S  Gill", True)} <= set(zip(every.keep, every.other, every.sure))
    # (a career joins those before anything is asked, so they're one name by then: test_stage4_names.py; one that still looks sure here wasn't joined, and waits for a click like the rest,
    # 25 December)
    s = checks.merge_suggestions(fake)
    assert ("S Gill", "S  Gill") in set(zip(s.keep, s.other))
    for r in every.itertuples():
        ma = set(b[b.player == r.keep].match_id)
        mb = set(b[b.player == r.other].match_id)
        assert not ma & mb


def test_search_lists_everything(career):
    """The search box (Ctrl K): players, teams, competitions and matches (the new site's list since the switch-over)."""
    from ccstats import search as SR
    items = SR.items(career)
    assert {i["kind"] for i in items} >= {"player", "team", "match"}
    assert {"kind": "player", "value": "S Gill", "label": "S Gill", "sub": "player"} in items



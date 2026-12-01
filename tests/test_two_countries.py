"""Names that played for teams of two countries (your yes of 27 November; built in deep test step 6): listed on Data
check with the reason, kept apart or called one player only by your click, and either undone."""
import pytest

from ccstats import checks
from ccstats import datacheck as DC
from ccstats.loader import Career, Fixes
from server import datacheckpage as DCP
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    return Career.build("t", [(f.name, f.read_bytes()) for f in FIXTURES])


def test_names_at_teams_of_two_countries_are_listed_with_the_reason(career):
    tc = checks.two_countries(career).set_index("player")
    # R Patel: Leicestershire / Surrey (England's domestic cricket) and Gujarat CC (India's)
    r = tc.loc["R Patel"]
    assert r.keep == "England" and [x["country"] for x in r.separate] == ["India"]
    assert r.separate[0]["teams"] == ["Gujarat CC"] and r.separate[0]["new_name"] == "R Patel (Gujarat CC)"
    assert "in England's domestic cricket" in r.why and "in India's domestic cricket (1 game: Gujarat CC)" in r.why
    assert "for Pakistan" in tc.loc["U Tariq"].why          # a national side is "for", domestic cricket "in"
    # franchise leagues never count (overseas players are usual there): no IPL team ever makes a name listed
    ipl = set(career.matches[career.matches.level == "Franchise"].home)
    assert not any(t in ipl for r in tc.itertuples() for x in r.separate for t in x["teams"])
    # every listed name really has teams in two countries, and the one kept has the most games
    for p, r in tc.iterrows():
        assert all(x["games"] <= r.keep_games for x in r.separate)


def test_played_for_both_on_the_same_day_comes_first_and_says_two_players(career):
    import copy
    c = copy.copy(career)
    m = c.matches.copy()
    # move one of U Tariq's Pakistan games to the day of one of his county games: one player can't play both
    tariq = c.batting[c.batting.player == "U Tariq"].merge(m[["match_id", "date", "level"]], on="match_id")
    county = tariq[tariq.level == "Domestic"].date.iloc[0]
    pak = tariq[tariq.level == "International"].match_id.iloc[0]
    m.loc[m.match_id == pak, "date"] = county
    c.matches = m
    tc = checks.two_countries(c)
    assert tc.player.iloc[0] == "U Tariq" and tc.same_day.iloc[0] and "two players" in tc.why.iloc[0]


def test_keep_apart_and_one_player_only_by_your_click_and_both_undone(career):
    p = "R Patel"
    pv = DC.preview(career, "split_country", {"player": p})
    assert [x["name"] for x in pv["after"]] == [p, "R Patel (Gujarat CC)"]
    assert sum(x["matches"] for x in pv["after"]) == pv["before"][0]["matches"]
    f, _ = DC.change(career, "split_country", {"player": p})
    c = career.with_fixes(f)
    assert "R Patel (Gujarat CC)" in set(c.batting.player) and p not in set(checks.two_countries(c).player)
    assert not set(c.batting[c.batting.player == p].team) & {"Gujarat CC"}
    f2, _ = DC.change(c, "undo", {"kind": "split", "key": f.splits[-1]})
    assert p in set(checks.two_countries(career.with_fixes(f2)).player)
    f3, _ = DC.change(career, "one_player", {"player": p})
    c3 = career.with_fixes(f3)
    assert p not in set(checks.two_countries(c3).player) and "R Patel (Gujarat CC)" not in set(c3.batting.player)
    assert any(x["kind"] == "one_player" for x in DC.your_changes(c3))
    f4, _ = DC.change(c3, "undo", {"kind": "one_player", "key": p})
    assert p in set(checks.two_countries(career.with_fixes(f4)).player)
    with pytest.raises(DC.Refused):
        DC.change(c3, "one_player", {"player": p})        # no longer listed


def test_the_choice_is_kept_with_the_career_and_an_older_copy_opens(career):
    f = Fixes(one_player=["R Patel"])
    assert Fixes.from_json(f.to_json()).one_player == ["R Patel"]
    assert Fixes.from_json('{"splits": []}').one_player == []            # choices saved before 2 December
    import pickle
    old = Fixes()
    del old.__dict__["one_player"]
    assert pickle.loads(pickle.dumps(old)).one_player == []


def test_the_data_check_page_lists_them(career):
    d = DCP.page(career, {"tab": "Shared names"}, {})
    names = [x["player"] for x in d["body"]["countries"]]
    assert "R Patel" in names and d["body"]["countries_explain"]
    assert any("teams of two countries" in t for t in d["summary"]["todo"])

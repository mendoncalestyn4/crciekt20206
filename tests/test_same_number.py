"""The same number on every page; totals built from their parts (your pick of 14 November). One figure, taken from every
page that shows it, must be the same everywhere: a player's runs and wickets in a competition (the Player page's top
numbers, its every-competition table and its season-by-season table, the team record's top run-scorers and every
player's contribution); a team's games and wins (its record, its results, Rivalries, the points table); a match's top
scores (its page and its scorecard)."""

import pytest

from ccstats.loader import Career
from ccstats.tables import LIMITED
from server import comppage as CP
from server import matchpage as MP
from server import playerpage as PP
from server import rivalriespage as RV
from server import styleguide as SG
from server import teampage as TPG
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    c = Career.build("Same number", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False
    return c


def _num(v) -> float:
    return float(str(v).replace(",", "").rstrip("*")) if v not in (None, "", "–") else 0.0


def test_a_players_runs_and_wickets_are_the_same_on_every_part_of_the_player_page(career):
    checked = 0
    for p in sorted(set(career.batting[career.batting.did_bat].player))[::5]:
        d = PP.page(career, p)
        sec = d["section"]
        if d["batting"]:
            k = d["batting"]["kpis"]
            row = next(r for r in d["bat_table"]["rows"] if r["section"] == sec)
            seasons = d["batting"]["season_table"]["rows"]
            assert _num(row["Runs"]) == k["runs"] == sum(_num(r["Runs"]) for r in seasons), p
            assert _num(row["Inns"]) == k["innings"] == sum(_num(r["Inns"]) for r in seasons), p
            assert _num(row["100"]) == k["hundreds"] and _num(row["50"]) == k["fifties"], p
            checked += 1
        if d["bowling"]:
            k = d["bowling"]["kpis"]
            row = next(r for r in d["bowl_table"]["rows"] if r["section"] == sec)
            seasons = d["bowling"]["season_table"]["rows"]
            assert _num(row["Wkts"]) == k["wickets"] == sum(_num(r["Wkts"]) for r in seasons), p
            assert _num(row["Runs"]) == k["runs"] == sum(_num(r["Runs"]) for r in seasons), p
    assert checked >= 20


def test_a_teams_top_scorers_and_contributions_match_each_players_own_figures(career):
    m = career.matches
    checked = 0
    for sec in m.section.value_counts().index[:4]:
        here = m[m.section == sec]
        for team in sorted(set(here.home) | set(here.away))[:3]:
            body = TPG.page(career, sec, "", team, "all", "Overview")["body"]
            if not body or not body.get("honours"):
                continue
            ids = set(here.match_id)
            bat = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team)]
            for r in body["honours"]["bat"]:
                assert r["runs"] == int(bat[bat.player == r["player"]].runs.sum()), (sec, team, r["player"])
            for r in (body.get("contribution") or {}).get("shares", []):
                assert r["runs"] == int(bat[bat.player == r["player"]].runs.sum()), (sec, team, r["player"])
            # the parts add up to the whole: every player's runs off the bat are the team's runs off the bat
            if body.get("contribution"):
                assert sum(r["runs"] for r in body["contribution"]["shares"]) == body["contribution"]["team_runs"]
            checked += 1
    assert checked >= 4


def test_a_teams_games_are_the_same_in_its_record_its_results_and_rivalries(career):
    m = career.matches
    checked = 0
    for sec in m.section.value_counts().index[:4]:
        here = m[m.section == sec]
        for team in sorted(set(here.home) | set(here.away))[:3]:
            p = TPG.page(career, sec, "", team, "all", "Overview")
            if p["head"].get("none"):
                continue
            kp = {x["k"]: x["v"] for x in p["head"]["kpis"]}
            mine = here[(here.home == team) | (here.away == team)]
            won = int((mine.winner == team).sum())
            assert int(kp["Played"]) == len(mine), (sec, team)
            assert kp["Won–Lost"].split("–")[0] == str(won), (sec, team)
            res = SG.results(career, team, mine.match_id)
            assert len(res) == len(mine) and sum(r["outcome"] == "W" for r in res) == won, (sec, team)
            rv = RV.page(career, {"section": sec}, [])
            played = sum(int(x["label"].rsplit("(", 1)[1].rstrip(")")) for x in rv["pairs"]
                         if team in x["key"].split("|"))
            assert played == len(mine), (sec, team)
            checked += 1
    assert checked >= 6


def test_the_points_table_is_the_teams_own_record(career):
    """The league table on Competitions: each team's played and won are those of its own games in that season."""
    m = career.matches
    checked = 0
    for ch in CP.choices(career)[:6]:
        for season in ch["seasons"][:2]:
            d = CP.page(career, {"event": ch["event"], "season": season}, [])
            for g in (d.get("league") or {}).get("groups", []) if d.get("league") else []:
                cols = g["cols"]
                if "P" not in cols or "W" not in cols:
                    continue
                for row in g["rows"]:
                    team = str(row[cols.index("Team")] if "Team" in cols else row[0]).replace("🏆 ", "").strip()
                    games = m[(m.event == ch["event"]) & (m.season.astype(str) == season) & ~m.knockout
                              & ((m.home == team) | (m.away == team))]
                    if games.empty:
                        continue
                    assert int(row[cols.index("P")]) == len(games), (ch["event"], season, team)
                    # (a tie settled by a super over is a win in the table for the side that won it, as the
                    # competitions count it: found on the owner's save, Australia in the 2035 ODI World Cup)
                    so = (games.result_type == "tie") & (games.tiebreak_winner == team) & games.format.isin(LIMITED)
                    assert int(row[cols.index("W")]) == int((games.winner == team).sum() + so.sum()), (ch["event"], season, team)
                    checked += 1
    assert checked >= 5


def test_a_matchs_top_scores_are_its_scorecards(career):
    for mid in career.matches.match_id[::6]:
        d = MP.page(career, mid, [], {})
        card = {(b["player"], b["runs"]) for c in d["match"]["cards"] for b in c["bat"] if b["did_bat"]}
        for r in d["top_scores"]:
            assert (r["player"], int(str(r["score"]).rstrip("*"))) in card, (mid, r)
        best = max((b["runs"] for c in d["match"]["cards"] for b in c["bat"] if b["did_bat"]), default=0)
        assert not d["top_scores"] or int(str(d["top_scores"][0]["score"]).rstrip("*")) == best, mid


# --------------------------------------------------------------------------- stage 5's pieces (the new ones included)
def test_stands_broken_are_the_same_on_player_stories_stat_by_stat_and_the_player_page(career):
    """A bowler's big stands broken: Player stories (each team's row added up), Stat by stat's new stat and the line on
    their Player page."""
    import re
    from ccstats import leaders as L
    from ccstats.stats import Scope
    from server import storiespage as SP
    checked = 0
    for sec in sorted(set(career.matches.section)):
        page = SP.stories_page(career, dict(tab="Partnership breakers", section=sec), [])
        rows = (page.get("breakers") or {}).get("rows", [])
        if not rows:
            continue
        stories: dict[str, int] = {}
        for r in rows:
            stories[r[0]] = stories.get(r[0], 0) + int(r[2])
        table, _ = L.tables(career, Scope(sections=[sec]), "Bowling")
        sbs = dict(zip(table.player, table.stands_broken))
        for i, (who, n) in enumerate(stories.items()):
            assert sbs.get(who) == n, (sec, who)
            if i >= 2:          # (the Player page for the top two of each competition: it's the slow one)
                continue
            d = PP.page(career, who, sec)
            said = re.match(r"Broke (\d+) stand", d["bowling"]["breakers"]["text"])
            assert said and int(said.group(1)) == n, (sec, who)
            checked += 1
    assert checked >= 3


def test_a_record_within_reach_starts_from_the_players_own_figures(career):
    """Records within reach: the player's figure "now" is their runs or wickets on the competition's own tables."""
    from ccstats import reach as R
    from ccstats.stats import Scope, player_tables
    checked = 0
    for sec in sorted(set(career.matches.section)):
        teams = sorted(set(career.matches[career.matches.section == sec].home))
        w = R.within(career, sec, teams)
        if w.empty:
            continue
        bat, bowl, _, _ = player_tables(career, Scope(sections=[sec]))
        runs, wkts = dict(zip(bat.player, bat.runs)), dict(zip(bowl.player, bowl.wickets))
        for r in w[w.whose == ""].itertuples():
            if r.unit == "runs":
                assert runs[r.player] == r.now, (sec, r.player)
                checked += 1
            elif r.unit == "wickets":
                assert wkts[r.player] == r.now, (sec, r.player)
                checked += 1
    assert checked >= 1


def test_then_and_now_and_eras_agree_with_the_teams_own_results(career):
    """Then and now's latest season (matches, won, lost) and each era's results are the team's own results, counted
    from the Results tab's list."""
    from ccstats import eras as ER
    from ccstats import thenandnow as TN
    checked = 0
    for sec in sorted(set(career.matches.section)):
        m = career.matches[career.matches.section == sec]
        for team in sorted(set(m.home) | set(m.away)):
            g = m[(m.home == team) | (m.away == team)]
            for s in sorted(g.season.unique()):
                x = TN.season(career, sec, team, s)
                gs = g[g.season == s]
                assert (x["matches"], x["won"], x["lost"]) == (len(gs), int((gs.winner == team).sum()), int((gs.loser == team).sum()))
                checked += 1
            for e in ER.eras(career, sec, team):
                ge = g[g.season.astype(str).isin(e["seasons"])]
                assert (e["won"], e["lost"]) == (int((ge.winner == team).sum()), int((ge.loser == team).sum()))
    assert checked >= 20


def test_a_tie_won_in_a_super_over_is_a_win_in_the_points_table_and_a_tie_in_the_match():
    """Found on the owner's save (Australia, ODI World Cup 2035): the table's W counts a tie settled by a super over as a
    win for the side that won it, as the competitions count it, and its note says so; the match stays a tie."""
    from pathlib import Path
    sup = sorted((Path(__file__).parent / "fixtures_super").glob("*.txt"))
    c = Career.build("so", [(p.name, p.read_bytes()) for p in sup])
    r = c.matches.set_index("home").loc["Bangladesh"]
    assert (r.result_type, r.winner, r.tiebreak_winner) == ("tie", "", "New Zealand")
    d = CP.page(c, {"event": r.event, "season": str(r.season)}, [])
    groups = (d.get("league") or {}).get("groups", [])
    rows = {str(x[g["cols"].index("Team")]).replace("🏆 ", "").strip(): (g, x) for g in groups for x in g["rows"]}
    g, nz = rows["New Zealand"]
    _, ban = rows["Bangladesh"]
    games = c.matches[(c.matches.event == r.event) & (c.matches.season == r.season) & ~c.matches.knockout]
    for team, row in (("New Zealand", nz), ("Bangladesh", ban)):
        mine = games[(games.home == team) | (games.away == team)]
        so = (mine.result_type == "tie") & (mine.tiebreak_winner == team)
        assert int(row[g["cols"].index("W")]) == int((mine.winner == team).sum() + so.sum()), team
    assert "super over counts as a win" in g["note"]


def test_a_number_sent_reads_the_same_with_any_decimals():
    """24 December: a number is sent with two decimals, or with as many as it takes for the page's own rounding to say what the server's sentence says: 43.2534 cut to
    43.25 was drawn as 43.2 beside "43.3" (and, put right for one decimal only, 7.4545 would have been drawn as 7.46)."""
    import random
    rng, longer = random.Random(4), 0
    for f in [43.2534, 7.4545, 170.4545454, 0.5, 2.5, 1 / 3, 99.995, 0.005, -43.2534, -0.0449, 1e-9] + [rng.uniform(-300, 300) for _ in range(20000)]:
        x = SG.sent(f)
        assert [round(x, d) for d in (0, 1, 2)] == [round(f, d) for d in (0, 1, 2)], (f, x)
        longer += len(repr(x).split(".")[-1]) > 2
    assert longer < 3000, "most numbers still go with two decimals"

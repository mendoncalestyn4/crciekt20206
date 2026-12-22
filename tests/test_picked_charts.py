"""The charts the owner picked on 22 December (NEW_SITE_PLAN.md section 30), worked out again from the scorecards: the
form battery (8E), the scoreboards (9C) and the series on TV (10E) on My team."""
from pathlib import Path

import pytest

from ccstats.colours import TEAM_COLOURS, contrast
from ccstats.loader import Career
from server import myteam as MY
from server import styleguide as SG
from server import theme as TH

NEW = Path(__file__).parent / "fixtures_2026" / "new_playthrough.zip"


@pytest.fixture(scope="module")
def career():
    """44 IPL games and a Bangladesh v New Zealand tour the owner played."""
    return Career.build("2026", [(NEW.name, NEW.read_bytes())])


# ------------------------------------------------------------------ the colours of the always-dark panels
def test_the_words_read_on_every_sides_dark_panels():
    for nation in [None, *TEAM_COLOURS]:
        t = TH.tokens(nation)
        for k in ("tv1", "tv2", "tv3", "board"):
            assert contrast("#ffffff", t[k]) >= 7 and contrast("#ffd36b", t[k]) >= 4.5, (nation, k, t[k])
        for words in ("#9cabcc", "#a9bbe0", "#ffc24b", "#7fe0b3", "#ff9f93", "#c9d5f2"):
            assert contrast(words, t["board"]) >= 4.5, (nation, words, t["board"])
        for k in ("tv1", "tv2"):
            assert contrast("#c3d0ee", t[k]) >= 4.5, (nation, k)


# ------------------------------------------------------------------ 8E the form battery
def test_the_battery_is_in_the_agreed_order_and_says_the_best_form_now(career):
    tour = [t for t in ("Bangladesh", "New Zealand") if t in set(career.matches.home)]
    for team in tour + ["Chennai Super Kings"]:
        rs = SG.in_played_order(career, SG.results(career, team))
        fs = MY.forms(career, team, rs)
        secs = [f["section"] for f in fs]
        assert secs == [s for s in ("Tests", "ODIs", "T20Is", "Indian Premier League") if s in secs] and secs
        for f in fs:
            mine = [r for r in rs if r["section"] == f["section"]]
            assert [r["id"] for r in f["results"]] == [r["id"] for r in mine]
            if len(mine) >= 5:
                played = [r["outcome"] for r in mine[-5:] if r["outcome"] in "WL"]
                assert f["form"]["trend"]["now"] == round(100 * played.count("W") / len(played))
            else:
                assert f["form"]["trend"] is None
        said = MY.form_lines(fs)
        now = {f["section"]: f["form"]["trend"]["now"] for f in fs if f["form"]["trend"]}
        if now:
            top = max(now.values())
            assert said["best"] == f"{SG.listed([s for s in now if now[s] == top])}, {top}% of the last 5 won"
        else:
            assert said["best"] == ""
    assert MY.form_lines([]) is None


def test_a_list_of_names_reads_as_words():
    assert [SG.listed(x) for x in ([], ["A"], ["A", "B"], ["A", "B", "C"])] == ["", "A", "A and B", "A, B and C"]


# ------------------------------------------------------------------ 9C the scoreboards
def test_the_scoreboards_lines(career):
    rs = SG.in_played_order(career, SG.results(career, "Chennai Super Kings"))
    s = SG.scores(rs, "Chennai Super Kings", "This season", boards=6)
    assert s["lines"]["is_"].startswith("The latest 6 matches on the ground's scoreboard") and s["lines"]["best_label"] == "Highest total this season"
    top = max(x["runs"] for r in rs for x in r["ours"])
    assert s["lines"]["best"].startswith(f"{top} v ")
    one = SG.scores(rs[:1], "Chennai Super Kings", "This season", boards=6)
    assert one["lines"]["is_"].startswith("The latest match on the ground's scoreboard")
    # the Matches page's line for each match keeps its own words
    assert "joined green for a win" in SG.scores(rs, "Chennai Super Kings")["lines"]["is_"]


# ------------------------------------------------------------------ 10E the series on TV
def test_every_matchs_star_is_the_scorecards_player_of_the_match(career):
    m = career.matches
    seen = 0
    for sid in [s for s in dict.fromkeys(m.series_id) if s]:
        g = m[m.series_id == sid]
        for team in (g.home.iloc[0], g.away.iloc[0]):
            s = SG.series_of(career, sid, team)
            assert len(s["stars"]) == len(s["matches"]) == len(s["progress"])
            assert s["tv"]["best"] == s["lines"]["best"] and s["tv"]["best_label"] == s["lines"]["best_label"]
            for r, star in zip(s["matches"], s["stars"]):
                pom = g.set_index("match_id").player_of_match[r["id"]]
                assert (star or {}).get("player", "") == (pom or "")
                if not star:
                    continue
                # worked out again straight from the card: a small score or a single wicket is left out beside the other
                bt = career.batting[(career.batting.match_id == r["id"]) & (career.batting.player == pom) & career.batting.did_bat.astype(bool)].sort_values("innings_no")
                bw = career.bowling[(career.bowling.match_id == r["id"]) & (career.bowling.player == pom) & (career.bowling.balls > 0)]
                runs, wk = int(bt.runs.sum()), int(bw.wickets.sum())
                want = []
                if len(bt) and (runs >= 20 or not wk):
                    want.append(" & ".join(f"{int(x.runs)}{'' if x.out else '*'}" for x in bt.itertuples())
                                + (f" ({int(bt.balls.sum())})" if len(bt) == 1 and bt.balls.sum() else ""))
                if len(bw) and (wk >= 2 or not want):
                    want.append(f"{wk} for {int(bw.runs.sum())}")
                assert star["text"] == " · ".join(want), (r["id"], star)
                seen += 1
    assert seen >= 4

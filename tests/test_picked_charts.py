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
            tops = [f for f in fs if now.get(f["section"]) == top]
            if len(tops) == 1:         # as the matches went, then the share: "3 won, 1 lost, 1 drawn in the last 5 (75%)"
                o = [r["outcome"] for r in tops[0]["results"][-5:]]
                assert said["best"].startswith(f"{tops[0]['section']}: {o.count('W')} won, {o.count('L')} lost") and said["best"].endswith(f"in the last 5 ({top}%)")
                assert (f"{o.count('D')} drawn" in said["best"]) == ("D" in o)
            else:
                assert said["best"] == f"{SG.listed([f['section'] for f in tops])}, each on {top}%"
        else:
            assert said["best"] == "no format has a win or a defeat in 5 matches yet"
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


# ------------------------------------------------------------------ 11A the skyline, 12A the danger meter
def _batters(career, sec, least):
    m = career.matches
    b = career.batting[career.batting.match_id.isin(m[m.section == sec].match_id) & career.batting.did_bat.astype(bool)]
    n = b.groupby("player").size()
    return [p for p in sorted(n[n >= least].index)]


def test_the_skyline_has_every_innings_in_its_season(career):
    from server import playerpage as PP
    m = career.matches.set_index("match_id")
    seen = 0
    for sec in ("Indian Premier League", "Tests"):
        for p in _batters(career, sec, 2)[:25]:
            f = PP.page(career, p, sec, "")["batting"]["form"]
            b = career.batting[(career.batting.player == p) & career.batting.did_bat.astype(bool)]
            b = b[b.match_id.map(m.section) == sec]
            assert sorted(f["values"]) == sorted(int(x) for x in b.runs) and len(f["seasons"]) == len(f["values"]) == len(f["ids"])
            assert f["seasons"] == [str(m.season[i]) for i in f["ids"]]
            n50, n100 = int((b.runs >= 50).sum()), int((b.runs >= 100).sum())
            assert f["tell"].endswith(".") and f" in {len(b)} innings" in f["tell"]
            if not n50:
                assert f["tell"].startswith("No fifties yet")
            if n100:
                assert f"{n100} hundred" in f["tell"]
            seen += n50 > 0
    assert seen >= 5


def test_the_danger_meter_only_calls_out_what_chance_wouldnt_give(career):
    import pandas as pd
    from ccstats import playerdeep as PD
    from server import playerpage as PP

    def zones(outs, usual):
        n = sum(outs)
        d = pd.DataFrame([dict(zone=PD.zone_label(*z), outs=o, pct=100 * o / n, all_pct=u) for z, o, u in zip(PD.ZONES["t20"], outs, usual)])
        d.attrs.update(dismissals=n, kind="t20")
        return PP._danger(None, None, None, dz=d)
    # the owner's picture: 138 dismissals, 31% of them for 20-49 against 24%
    d = zones([49, 29, 43, 17], [47, 22, 24, 6])
    assert [r["state"] for r in d["rows"]] == ["safer", "same", "hot", "big"] and d["best"].startswith("20–49: 31%") and d["key"].endswith("a weak spot")
    # the same shares from 14 dismissals: chance alone would do that, so nothing is called out
    few = zones([5, 3, 4, 2], [40, 22, 27, 11])
    assert {r["state"] for r in few["rows"]} == {"same"} and few["best"].startswith("none") and not few["key"].endswith("spot")
    # being out past fifty often is never the danger zone, however wide the gap
    star = zones([10, 10, 10, 30], [45, 25, 24, 6])
    assert star["rows"][3]["state"] == "big" and "hot" not in [r["state"] for r in star["rows"]] and star["best"].startswith("none")
    # a handful of dismissals names no danger zone
    new = zones([4, 0, 0, 0], [45, 25, 24, 6])
    assert {r["state"] for r in new["rows"]} == {"early"} and new["best"] == "too early to say after 4 dismissals" and new["rows"][0]["note"] == "4 dismissals"
    # (nor a weak spot in the heading, over "too early to say": 30 December)
    eight = zones([2, 0, 5, 1], [54, 18, 22, 6])
    assert eight["key"].endswith("every batter here 22% · too early to say") and eight["best"] == "too early to say after 8 dismissals"
    # and on the real cards, in every format
    m, seen = career.matches, 0
    for sec in ("Indian Premier League", "Tests", "ODIs", "T20Is"):
        ids = m[m.section == sec].match_id
        for p in (_batters(career, sec, 5) if len(ids) else []):
            d = PP._danger(career, ids, p)
            if d is None:
                continue
            assert abs(sum(r["me"] for r in d["rows"]) - 100) < 0.05 and sum(r["state"] == "hot" for r in d["rows"]) <= 1
            assert (d["dismissals"] < PP.ZONES_FROM) == ({r["state"] for r in d["rows"]} == {"early"})
            for r in d["rows"] if d["dismissals"] >= PP.ZONES_FROM else []:
                assert (r["state"] in ("big", "small", "same")) if int(r["label"].split("–")[0].rstrip("+")) >= 50 else r["state"] in ("hot", "more", "safer", "same")
                if r["state"] in ("hot", "more", "big"):
                    assert r["me"] - r["all"] >= 3
            seen += 1
    assert seen >= 20


# ------------------------------------------------------------------ 13A the podium
def test_the_podium_places_gaps_and_badges(career):
    from server import leaderspage as LP
    assert LP._places([40.04, 40.0, 38.21, 38.19, 12], 1) == [(1, 0.0), (1, 0.0), (3, 1.8), (3, 1.8), (5, 28.0)]
    assert LP._places([1.5, 1.52, 1.9], 2) == [(1, 0.0), (2, 0.02), (3, 0.4)]     # (lower is better: still behind)
    m = career.matches
    for sec in ("Indian Premier League", "T20Is"):
        ids = set(m[m.section == sec].match_id)
        for disc, col in (("Batting", "runs"), ("Bowling", "wickets")):
            rows = LP.stat_by_stat(career, dict(section=sec, disc=disc), [])["bars"]["rows"]
            table = career.batting if disc == "Batting" else career.bowling
            t = table[table.match_id.isin(ids)]
            totals = t.groupby("player")[col].sum()
            assert [r["value"] for r in rows] == sorted((r["value"] for r in rows), reverse=True)
            for r in rows:
                assert r["value"] == totals[r["player"]] and r["place"] == 1 + sum(x["value"] > r["value"] for x in rows)
                assert r["behind"] == (f"{int(rows[0]['value'] - r['value']):,}" if r["value"] < rows[0]["value"] else "")
                mine = career.batting[career.batting.match_id.isin(ids) & (career.batting.player == r["player"])]
                order = mine.assign(d=mine.match_id.map(m.set_index("match_id").date)).sort_values(["d", "match_id"])
                assert r["badge"] == order.team.iloc[-1]
                assert ("line" in r) == (r["place"] <= 3)
                if "line" in r:
                    n = (t[(t.player == r["player"]) & (t.did_bat.astype(bool))] if disc == "Batting" else t[(t.player == r["player"]) & (t.balls > 0)]).shape[0]
                    assert r["line"].startswith(f"{n} innings")
    # the worst ten keep their bars, with places too
    worst = LP.stat_by_stat(career, dict(section="Indian Premier League", view="Worst"), [])["bars"]["rows"]
    assert worst[0]["place"] == 1 and worst[0]["value"] <= worst[-1]["value"]


# ------------------------------------------------------------------ 14B who's better, and by how much
def test_who_is_better_says_the_gap_the_reader_can_work_out(career, monkeypatch):
    from server import tvtpage as TV
    assert TV._edge("Avg score batting first", "171", "105") == dict(edge=pytest.approx(62.857, abs=1e-3), gap="63%")
    assert TV._edge("Win %", "40", "60") == dict(edge=20.0, gap="20 points") and TV._edge("Win % chasing", "50", "51")["gap"] == "1 point"
    assert TV._edge("Run rate (batting)", "7.71", "7.71") == dict(edge=0.0, gap="level") and TV._edge("Run rate (batting)", "7.71", "7.72")["gap"] == "under 1%"
    assert TV._edge("Avg score batting first", "1,204", "0")["gap"] == "100%"
    assert TV._edge("Wickets taken per match", "10.0", "1.0")["gap"] == "10.0×" and TV._edge("Runs per wicket (batting)", "24.8", "10.0")["gap"] == "148%", "from two and a half times on it's so many times, as everywhere"
    rows = TV.page(career, "Indian Premier League", "", "Chennai Super Kings", "Punjab Kings", "", "all", [])["body"]["tape"]["rows"]
    assert len(rows) >= 6
    lower = ("Runs per wicket conceded", "Economy (bowling)")
    lean = []
    for r in rows:
        x, y = float(r["at"]), float(r["bt"])
        if x != y:
            assert r["a_better"] == ((x < y) if r["label"] in lower else (x > y)), r
        lean.append(r["edge"] if r["a_better"] else -r["edge"] if r["b_better"] else 0)
    assert lean == sorted(lean, reverse=True)       # the left side's biggest lead on top, the right side's at the bottom
    # two figures that read the same are level, whatever's behind the last digit: neither side is better by it, and the
    # count of measures says the same (23 December: 2.301 v 2.302 was a lead that said "level")
    level, as_printed = 0, TV.fmt
    monkeypatch.setattr(TV, "fmt", lambda v, d=0, *a, **k: as_printed(v, 0, *a, **k))    # (printed to the whole number, many pairs read the same)
    ipl = career.matches[career.matches.section == "Indian Premier League"]
    teams = sorted(set(ipl.home))[:5]
    for i, a in enumerate(teams):
        for b in teams[i + 1:]:
            t = TV.page(career, "Indian Premier League", "", a, b, "", "all", [])["body"]["tape"]
            for r in t["rows"]:
                assert (r["at"] == r["bt"]) == (r["gap"] == "level") == (not r["a_better"] and not r["b_better"]), r
                level += r["gap"] == "level"
            won = [sum(r[k] for r in t["rows"]) for k in ("a_better", "b_better")]
            assert t["shows"] == f"{a} are better on {won[0]} of {sum(won)} measures, {b} on {won[1]}."
    assert level >= 5, "too few figures read the same here: nothing was checked"


# ------------------------------------------------------------------ 15A the rank race
def _five_seasons(career):
    """The IPL games again and again for five seasons, some of the results turned round each year."""
    from types import SimpleNamespace
    import pandas as pd
    m = career.matches[career.matches.section == "Indian Premier League"]
    out = []
    for y in range(5):
        x = m.assign(date=m.date + pd.Timedelta(days=365 * y), season=str(2026 + y), match_id=[f"{i}-{y}" for i in m.match_id])
        turn = [(k * (y + 2)) % 5 < y for k in range(len(x))]
        x["winner"] = [(a if w == h else h) if t and w in (h, a) else w for t, w, h, a in zip(turn, x.winner, x.home, x.away)]
        out.append(x)
    return SimpleNamespace(matches=pd.concat(out, ignore_index=True), innings=career.innings)


def test_the_rank_race_is_the_ratings_season_by_season(career):
    from ccstats import rankings as R
    from server import leaderspage as LP
    sec = "Indian Premier League"
    c = _five_seasons(career)
    elo, hist = R._team_elo(c, sec)
    own = elo.team.iloc[-1]
    race = LP._rank_race(c, sec, elo, hist, [], [own])
    shown = [t["team"] for t in race["teams"]]
    assert race["by"] == "season" and race["labels"] == ["2026", "2027", "2028", "2029", "2030"] and race["of"] == len(elo) == 10
    assert shown == list(elo.team) and [t["team"] for t in race["teams"] if t["mine"]] == [own]
    assert [t["team"] for t in race["teams"] if t["follow"]] == shown[:3]
    ends = c.matches.groupby("season").date.max()
    for k, s_ in enumerate(race["labels"]):       # each season's places, counted again from the ratings after its last game
        upto = hist[hist.date <= ends[s_]].groupby("team").after.last()
        for t in race["teams"]:
            higher = int((upto > upto[t["team"]] + 1e-9).sum())
            level = int((abs(upto - upto[t["team"]]) <= 1e-9).sum())
            assert higher < t["ranks"][k] <= higher + level and t["ratings"][k] == round(float(upto[t["team"]]))
    mine = [t for t in race["teams"] if t["mine"]][0]["ranks"]
    # (the name is said once, in the label: "England's highest: 2nd after 2026; 8th now")
    from ccstats.stats import ordinal, poss
    top, now_ = min(mine), mine[-1]
    assert race["best_label"] == f"{poss(own)} highest" and own not in race["best"]
    assert race["best"] == (f"{ordinal(top)} all along" if set(mine) == {top} else f"{ordinal(top)} now" if top == now_
                            else f"{ordinal(top)} after {race['labels'][mine.index(top)]}; {ordinal(now_)} now")
    # the teams picked are the coloured ones, never your own; with no side of yours nobody is gold
    race = LP._rank_race(c, sec, elo, hist, [shown[4], own, shown[7]], [own])
    assert {t["team"] for t in race["teams"] if t["follow"]} == {shown[4], shown[7]}
    race = LP._rank_race(c, sec, elo, hist, [], [])
    assert not any(t["mine"] for t in race["teams"]) and race["best_label"] == f"{poss(shown[0])} highest"
    # one season: cut into match days, the last point the ratings now
    m1 = career.matches[career.matches.section == sec]
    from types import SimpleNamespace
    one = SimpleNamespace(matches=m1, innings=career.innings)
    elo, hist = R._team_elo(one, sec)
    race = LP._rank_race(one, sec, elo, hist, [], [])
    assert race["by"] == "day" and 2 <= len(race["labels"]) <= 10
    assert [t["ranks"][-1] for t in race["teams"]] == list(range(1, len(race["teams"]) + 1))
    # a single match day has nothing to race over
    first = SimpleNamespace(matches=m1[m1.date == m1.date.min()], innings=career.innings)
    assert LP._rank_race(first, sec, *R._team_elo(first, sec), [], []) is None


def test_a_rival_from_below_the_top_ten_is_drawn_when_picked(monkeypatch):
    """Found on 23 December: picking West Indies (13th in T20Is on the owner's save) did nothing."""
    from types import SimpleNamespace
    import pandas as pd
    from ccstats import rankings as R
    from server import leaderspage as LP
    teams, days = [f"Side {i:02d}" for i in range(1, 15)], pd.to_datetime(["2026-06-01", "2027-06-01", "2028-06-01"])
    m = pd.DataFrame(dict(section="S", season=["2026", "2027", "2028"], date=days))
    hist = pd.DataFrame([dict(date=d, team=t, after=1700.0 - 10 * ((i + 3 * k) % 14)) for k, d in enumerate(days) for i, t in enumerate(teams)])
    elo = hist[hist.date == days[-1]].sort_values("after", ascending=False).rename(columns=dict(after="elo"))[["team", "elo"]].reset_index(drop=True)
    now = list(elo.team)
    monkeypatch.setattr(R, "team_elo", lambda career, section: (elo, hist))

    def race(follow, mine):
        r = LP._rank_race(SimpleNamespace(matches=m), "S", elo, hist, follow, mine)
        return [t["team"] for t in r["teams"]], {t["team"] for t in r["teams"] if t["follow"]}, r
    shown, coloured, r = race([now[12], now[1]], [now[11]])
    assert shown == [*now[:10], now[11], now[12]] and coloured == {now[1], now[12]}
    assert [t["ranks"][-1] for t in r["teams"]] == [*range(1, 11), 12, 13]        # their real places
    assert race([], [now[11]])[:2] == ([*now[:10], now[11]], set(now[:3]))        # nobody picked: the top ten and yours
    assert race([now[13], now[12], now[11], now[10]], [])[:2] == ([*now[:10], *now[11:14]], set(now[11:14]))      # three at most
    assert race([now[11]], [now[11]])[:2] == ([*now[:10], now[11]], set())        # your own side is never a rival


# ------------------------------------------------------------------ 7D month by month
def test_month_by_month_has_every_match_of_the_season_once(career):
    from server import insightspage as IP
    m = career.matches
    for team in ("Chennai Super Kings", "Bangladesh", "New Zealand"):
        d = IP.insights_page(career, dict(tab="Month by month", team=team), ["New Zealand"])
        ids = [r["id"] for x in d["months"] for r in x["matches"]]
        mine = m[(m.home == team) | (m.away == team)]
        assert sorted(ids) == sorted(mine.match_id) and d["teams"][0] == "New Zealand" and set(d["teams"]) == set(m.home) | set(m.away)
        won, lost = int((mine.winner == team).sum()), int(((mine.winner != "") & (mine.winner != team) & mine.winner.notna()).sum())
        assert d["record"].startswith(f"{won} won, {lost} lost")
        for x in d["months"]:
            assert all(r["date"].startswith(x["month"]) for r in x["matches"]) and x["said"].startswith(f"{sum(r['outcome'] == 'W' for r in x['matches'])} won")
        assert [x["month"] for x in d["months"]] == sorted(x["month"] for x in d["months"])
    # only the formats ticked; every one ticked is the same as none
    d = IP.insights_page(career, dict(tab="Month by month", team="Bangladesh", formats="ODIs"), [])
    assert d["ticked"] == ["ODIs"] and {r["section"] for x in d["months"] for r in x["matches"]} == {"ODIs"}
    d = IP.insights_page(career, dict(tab="Month by month", team="Bangladesh", formats="ODIs|T20Is", season="junk"), [])
    assert d["ticked"] == [] and {r["section"] for x in d["months"] for r in x["matches"]} == {"ODIs", "T20Is"}


# ------------------------------------------------------------------ 13D the next landmark
def test_the_next_landmark_and_how_many_innings_away(career):
    from ccstats import ahead as AH
    from ccstats import landmarks as LM
    from server import insightspage as IP
    m = career.matches
    ids = set(m[m.section == "Indian Premier League"].match_id)
    for what, table in (("runs", career.batting[career.batting.did_bat.astype(bool)]), ("wickets", career.bowling[career.bowling.balls > 0])):
        d = LM.next_landmarks(career, ids, what)
        t = table[table.match_id.isin(ids)]
        assert len(d) > 50 and list(d.total) == sorted(d.total, reverse=True)
        usual = t[what].sum() / len(t)
        now = AH.innings(career, ["Indian Premier League"], what)
        for r in d.itertuples():
            x = t[t.player == r.player]
            assert r.total == x[what].sum() and r.innings == len(x) and r.start <= r.total < r.landmark == r.start + LM.EVERY[what]
            assert r.need == r.landmark - r.total > 0
            # (what to expect of them in an innings this season, tests/test_ahead.py; for somebody who hasn't played in it their whole record)
            short = max(0, 10 - r.innings)
            rate = now[r.player] if now.get(r.player, 0) > 0 else (r.total + short * usual) / (r.innings + short)
            assert (r.inns - 1) * rate < r.need + 1e-6 <= r.inns * rate + 1e-5, r
    page = IP.insights_page(career, dict(tab="Next landmark", section="Indian Premier League", order="closest"), [])
    inns = [r["inns"] for r in page["landmarks"]]
    assert inns == sorted(inns) and page["landmarks"][0]["closest"] and page["best"].startswith(page["landmarks"][0]["player"])
    one = IP.insights_page(career, dict(tab="Next landmark", section="Indian Premier League", team="Punjab Kings", what="wickets"), [])
    assert {r["team"] for r in one["landmarks"]} == {"Punjab Kings"} and one["what_"] == "wickets"
    none = IP.insights_page(career, dict(tab="Next landmark", section="junk", what="junk", order="junk", team="junk"), [])
    assert none["what_"] == "runs" and none["order"] == "most" and none["team"] == "Every team" and none["landmarks"]


# ------------------------------------------------------------------ #39: any seasons in every leader list
@pytest.fixture(scope="module")
def three_seasons(career):
    """The IPL games of the save three times over, a season apart, as a real career has them."""
    import copy
    import pandas as pd
    c = copy.copy(career)
    keep = set(career.matches[career.matches.section == "Indian Premier League"].match_id)
    for name in ("matches", "innings", "batting", "bowling", "fow"):
        t = getattr(career, name)
        t = t[t.match_id.isin(keep)]
        out = []
        for y in range(3):
            x = t.assign(match_id=[f"{i}-{y}" for i in t.match_id])
            if name == "matches":
                x = x.assign(date=t.date + pd.Timedelta(days=364 * y), season=str(2026 + y), source=[f"{s}-{y}" for s in t.source])
            if y == 1 and name in ("batting", "innings"):      # (a season of its own: every score twice as big)
                x = x.assign(runs=x.runs * 2)
            out.append(x)
        setattr(c, name, pd.concat(out, ignore_index=True))
    return c


def test_the_seasons_ticked(career):
    from server.teampage import seasons_said, ticked_seasons
    every = ["2028", "2027", "2026"]
    assert ticked_seasons("2026|2028|junk", every) == ["2028", "2026"] and seasons_said(["2028", "2026"]) == "2026 and 2028"
    assert ticked_seasons("", every) == [] and ticked_seasons("junk", every) == [] and ticked_seasons("2026|2027|2028", every) == []
    assert ticked_seasons("2026", ["2026"]) == ["2026"] and seasons_said([]) == ""


def test_every_leader_list_counts_only_the_seasons_ticked(three_seasons):
    from server import leaderspage as LP
    from server import leaderteams as LT
    from server import rivalriespage as RV
    c, sec = three_seasons, "Indian Premier League"
    m = c.matches
    season_of = dict(zip(m.match_id, m.season))
    ask = {"": ["2026", "2027", "2028"], "2027": ["2027"], "2026|2028": ["2026", "2028"]}
    for asked, there in ask.items():
        picked = [s for s in ("2028", "2027", "2026") if s in there] if asked else []
        ids = set(m[m.season.isin(there)].match_id)
        bat = c.batting[c.batting.match_id.isin(ids)]
        # the record books: every record from those seasons, and the best is the best of them
        d = LP.records_page(c, dict(section=sec, season=asked), [])
        assert d["picked_seasons"] == picked
        tables = {t["title"]: t for g in d["groups"] for t in g["tables"]}
        top = tables["Highest individual scores"]
        assert {season_of[i] for i in top["links"]} <= set(there) and int(top["rows"][0][2].split("*")[0].split(" ")[0]) == int(bat.runs.max())
        assert {season_of[r["id"]] for w in d["stands"] for r in w["rows"]} <= set(there)
        assert (d["where"] == sec) if not asked else d["where"] == f"{sec} {' and '.join(there)}"
        # every team by runs: the seasons' own totals
        d = LP.rankings_page(c, dict(section=sec, tab="Teams by runs and wickets", seasons=asked), [])
        got = {r["team"]: r["value"] for r in d["two"]["runs"]}
        assert got == {t: int(v) for t, v in bat.groupby("team").runs.sum().items()} and d["seasons"] == ["2028", "2027", "2026"] and d["picked_seasons"] == picked
        assert d["last"] == f"{m[m.season.isin(there)].date.max():%Y-%m-%d}" and len(d["ends"]) == len(there)
        # the Hall of fame's lists
        d = LP.hall_page(c, dict(section=sec, tab="Player of the Match", season=asked), [])
        pom = m[m.match_id.isin(ids)].player_of_match.value_counts()
        assert d["shelf"]["rows"][0]["awards"] == int(pom.iloc[0]) and d["picked_seasons"] == picked
        d = LP.hall_page(c, dict(section=sec, tab="Batting duos", season=asked), [])
        assert d["picked_seasons"] == picked and (d.get("bars") or asked == "2027")   # (its doubled scores add up to no stand)
        # each team's leaders
        d = LT.page(c, dict(section=sec, season=asked, teams="Punjab Kings"), [])
        own = bat[(bat.team == "Punjab Kings")].groupby("player").runs.sum().sort_values(ascending=False)
        assert d["blocks"][0]["runs"][0]["value"] == int(own.iloc[0]) and d["blocks"][0]["team_runs"] == int(own.sum()) and d["picked_seasons"] == picked
        # a rivalry's lists
        d = RV.page(c, dict(section=sec, season=asked, pick=""), [])
        a, b = d["pick"].split("|")
        met = m[m.match_id.isin(ids) & (((m.home == a) & (m.away == b)) | ((m.home == b) & (m.away == a)))]
        runs = c.batting[c.batting.match_id.isin(met.match_id)].groupby("player").runs.sum().max()
        assert d["close"]["runs"]["rows"][0]["runs"] == int(runs) and d["picked_seasons"] == picked and "gone" not in d
    # a pair that didn't meet in the seasons ticked is said, and another shown
    once = m[m.season == "2026"].iloc[0]
    d = RV.page(c, dict(section=sec, season="2027", pick="Nobody|Punjab Kings"), [])
    assert d["gone"] == "Nobody v Punjab Kings didn't meet here in 2027, so another pair is shown." and d["pick"] != "Nobody|Punjab Kings" and once.home

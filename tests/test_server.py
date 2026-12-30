"""The new site's stats server (server/): a real server on a free port of this computer, asked the way the website
asks. A career watching a Scorecards folder, with the game's logo files beside it, as on a real PC."""

import io
import json
import shutil
import socket
import time
import urllib.request

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from ccstats.loader import Career
from ccstats.local import CareerSettings, CareerStore
from server import theme as TH
from server.__main__ import free_port
from server.app import Hub, create_app
from serverkit import FIXTURES, Live, make_pc

@pytest.fixture()
def pc(tmp_path):
    """A PC with Cricket Captain's Scorecards folder (20 matches so far), the game's logo files beside it, and a
    career watching the folder, played as England."""
    return make_pc(tmp_path)


@pytest.fixture()
def web(tmp_path):
    """A built website: index.html and one file in assets/."""
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text("<!doctype html><title>Stats Pack</title><div id=root></div>")
    (d / "assets" / "app-1234.js").write_text("console.log('hi')")
    (d / "favicon.svg").write_text("<svg/>")
    return d


@pytest.fixture()
def live(pc, web):
    s = Live(create_app(pc[0], web=web, watch_every=0))
    yield s
    s.stop()


def test_careers_and_the_one_on_screen(live, pc):
    store = pc[0]
    assert live.json("/api/health") == {"ok": True, "site": "Stats Pack", "careers": 1}
    got = live.json("/api/careers")
    assert got["careers"] == ["My career"] and got["current"] == "My career"
    assert got["folders"] == [str(pc[1])]
    c = live.json("/api/career")
    assert c["name"] == "My career" and c["matches"] == 20
    assert c["my_teams"] == ["England"] and c["folder"] == str(pc[1])
    assert c["sections"][:3] == ["Tests", "ODIs", "T20Is"] and set(c["sections"]) == {
        "Vijay Hazare Trophy", "Ranji Trophy", "ODIs", "Tests", "T20 Blast", "Indian Premier League", "T20Is"}
    # a second career; choosing it is remembered for next time (the current site opens on it too)
    store.save(Career.build("Second", [(FIXTURES[30].name, FIXTURES[30].read_bytes())]), CareerSettings(name="Second"))
    assert live.post("/api/careers/current", {"name": "Second"})[0] == 200
    assert live.json("/api/career")["matches"] == 1 and store.last_used() == "Second"
    assert live.post("/api/careers/current", {"name": "Nobody's"})[0] == 404
    # changes only as JSON: a form posted by another web page is refused
    assert live.request("/api/careers/current", data=b"name=My+career", ctype="application/x-www-form-urlencoded")[0] == 415
    assert live.request("/api/careers/current", data=b'["My career"]', ctype="application/json")[0] == 415


def test_only_this_computer_by_its_own_name(live):
    """A page on the internet that renamed itself to this computer's address (DNS rebinding) is refused."""
    assert live.get("/api/health", host="localhost")[0] == 200
    assert live.get("/api/health", host="evil.example")[0] == 400


def test_your_colours(live, pc):
    t = live.json("/api/theme")
    assert t["nation"] == "England" and t["dark"] is False and t["page"] == "#eff3f9"
    assert live.json("/api/theme?nation=India") == TH.tokens("India")
    assert live.json("/api/theme?nation=none")["nation"] is None
    # (a country it doesn't know: your own colours; refused, every page of that address stayed blank for ever, 25 December)
    assert live.json("/api/theme?nation=Narnia") == live.json("/api/theme")
    assert live.json("/api/nations")["nations"][:3] == ["Afghanistan", "Australia", "Bangladesh"]


def test_logos_as_pictures_in_the_look_for_the_page(live):
    status, headers, body = live.get("/api/logo/team/England.png?size=48&page=dark")
    assert status == 200 and headers["Content-Type"] == "image/png"
    dark = Image.open(io.BytesIO(body)).convert("RGBA")
    status, _, body = live.get("/api/logo/team/England.png?size=48&page=light")
    light = Image.open(io.BytesIO(body)).convert("RGBA")

    def brightest(im):
        a = np.asarray(im, float)
        return a[..., :3].mean(axis=2)[a[..., 3] > 128].max()
    # England's navy badge is lifted on the dark page (look B) and shown as it is on a light one
    assert brightest(light) < 70 < 150 < brightest(dark)
    assert dark.size[0] > 96   # drawn at twice the size, for sharp edges
    # your colours (England's are light) decide when the page isn't given
    assert live.get("/api/logo/team/England.png?size=48")[2] == live.get("/api/logo/team/England.png?size=48&page=light")[2]
    assert live.get("/api/logo/comp/T20 World Cup.png?size=60")[0] == 200
    assert live.get("/api/logo/team/Kent.png?size=48")[0] == 404           # no picture: no logo, never another's
    # the website is told which names have a picture, so it never asks for one that isn't there
    assert live.json("/api/logos") == {"teams": ["England", "India"], "comps": ["T20 World Cup"]}
    assert live.get("/api/logo/team/England.png?size=5000")[0] == 400
    assert live.get("/api/logo/flag/England.png?size=48")[0] == 400


def test_the_style_guide_numbers(live):
    d = live.json("/api/styleguide")
    """England's latest: the 2027 World Cup (ODIs), the first Test against Pakistan as their latest series."""
    assert d["team"] == "England" and d["mine"] and d["missing"] == {}
    assert (d["section"], d["season"], d["format"]) == ("ODIs", "2027", "ODI")
    assert [(r["opp"], r["outcome"]) for r in d["this_season"]] == [("New Zealand", "W"), ("South Africa", "W")]
    assert d["series"]["story"]["headline"] == "England lead Pakistan 1–0" and not d["series"]["story"]["complete"]
    assert d["match"]["pom"]["headline"] == "B Fortuin does it all: 32 and 4 for 52 but England win"
    assert [c["innings_no"] for c in d["match_test"]["cards"]] == [1, 2, 3, 4]
    st = d["star"]
    assert st["player"] == "H Brook" and st["runs"] == 128 == sum(i["runs"] for i in st["innings"])
    assert st["running"] + st["from4"] + st["from6"] == 128 and st["how_out"] == {"bowled": 1} and st["outs"] == 1
    assert st["among"] == "ODI batters, every season" and set(st["percentiles"]) >= {"Runs", "Average"}
    assert [r["runs"] for r in d["leaders"]["runs"][:3]] == [128, 127, 106]
    assert d["banner"][0]["record"]["won"] == 2 and d["banner"][0]["rank"] == 3      # (behind India and New Zealand: worked out by hand, 24 December)


def test_the_style_guide_numbers_for_the_new_charts(live):
    """The decided designs' numbers, checked against the two World Cup scorecards: England chased 319 against New
    Zealand (won by 2 wickets) and 296 against South Africa (by 1 wicket), both on neutral grounds."""
    d = live.json("/api/styleguide")
    nz, sa = d["this_season"]
    assert (nz["margin_wickets"], nz["batted_first"], nz["venue"], nz["host"]) == (2, False, "neutral", "")
    assert nz["ours"] == [dict(runs=321, wkts=8, all_out=False, declared=False)] and nz["theirs"][0]["runs"] == 319
    assert sa["margin_wickets"] == 1 and sa["pom"] == "B Fortuin" and sa["pom_team"] == "South Africa"
    # the form line: two matches, so nothing to count yet (the line starts after five)
    assert d["form"]["pct"] == [100, 100] and d["form"]["trend"] is None and d["form"]["best"] is None
    assert d["scores"] == dict(avg_made=311, avg_conceded=308, played=2, won=2, lost=0, drawn=0, other=0)
    bf = d["bat_first"]
    assert bf["first"]["played"] == 0 and bf["chase"] == dict(played=2, won=2, lost=0, drawn=0) and not bf["multi"]
    assert bf["highest_chased"]["score"] == 319 and bf["highest_chased"]["opp"] == "New Zealand"
    assert bf["lowest_defended"] is None and bf["avg_set"] is None
    # the season, April to March: the World Cup in June 2027 is the whole 2027 season so far
    cal = d["calendar"]
    assert (cal["year"], cal["start"], cal["end"]) == (2027, "2027-04-01", "2028-03-31")
    assert [r["opp"] for r in cal["results"]] == ["New Zealand", "South Africa"]
    june = cal["months"][2]
    assert (june["month"], june["played"], june["won"], june["names"]) == (6, 2, 2, ["ODI World Cup"]) and cal["best"] == 2
    assert sum(m["played"] for m in cal["months"]) == 2 and cal["formats"] == [dict(section="ODIs", kind="one")]
    assert cal["streaks"] == [dict(o="W", start=0, end=1, n=2)]
    v = d["venues"]
    assert v["neutral"]["won"] == 2 and v["home"]["played"] == v["away"]["played"] == 0 and v["nation"]
    assert [(h["host"], h["venue"], h["outcomes"]) for h in v["hosts"]] == [("", "neutral", ["W", "W"])]
    assert [(x["opp"], x["gap"], x["outcome"]) for x in d["strength"]] == [("New Zealand", 67, "W"), ("South Africa", 22, "W")]   # (the new team ratings, 23 December: a side's first games move it most)
    w = d["winners"]   # H Brook won one; South Africa's B Fortuin was player of the match in the other
    assert [(p["player"], len(p["matches"])) for p in w["players"]] == [("H Brook", 1)] and (w["wins"], w["others"]) == (2, 1)
    s = d["series"]
    assert s["progress"] == [dict(won=1, lost=0)] and not s["decider"]


def test_the_team_s_matches_are_worked_out_once_for_a_career(pc):
    """The style guide asks for the team's matches several times; they're worked out once for the career on screen
    (the headlines take a while over a few hundred matches), and any of them picked out in the same order."""
    from server.styleguide import results
    c = pc[0].load("My career")[0]
    every = results(c, "England")
    assert results(c, "England") == every and set(c._sg_results) == {"_stamp", "England"}
    some = [r["id"] for r in every[::3]]
    assert [r["id"] for r in results(c, "England", some)] == some          # newest first, as the whole list
    india = results(c, "India")
    assert india != every and set(c._sg_results) == {"_stamp", "England", "India"}   # each team kept, side by side
    kept = c._sg_results["England"]
    assert results(c, "England") == every and c._sg_results["England"] is kept       # going back costs nothing


def test_the_form_line_and_runs_of_results():
    from server.styleguide import form, result_runs
    rs = [dict(outcome=o, series=s, opp="X") for o, s in zip("WWLWLLWDWW", ["a"] * 3 + ["b"] * 4 + [""] * 3)]
    f = form(rs)
    # the share of the last five won, wins and defeats only (the draw is left out of its five)
    assert f["pct"] == [100, 100, 67, 75, 60, 40, 40, 50, 50, 75]
    assert (f["best"], f["worst"]) == (9, 5)          # the best and worst full five, the first time each was reached
    assert f["trend"] == dict(now=75, prev=60, word="up")
    assert [(g["series"], g["start"], g["end"], g["won"], g["lost"]) for g in f["groups"]] == [("a", 0, 2, 2, 1), ("b", 3, 6, 2, 2)]
    assert form(rs[:3])["trend"] is None and form([])["pct"] == []
    # five draws in a row (Tests): the line has started, but the last five had no result to count
    tests = form([dict(outcome=o, series="", opp="X") for o in "WLWDDDDD"])
    assert tests["pct"][-1] is None and tests["trend"] == dict(now=None, prev=None, word="")
    assert result_runs(list("WWLDD")) == [dict(o="W", start=0, end=1, n=2), dict(o="L", start=2, end=2, n=1), dict(o="D", start=3, end=4, n=2)]
    # the best run's line names the match it ended on, and opens it when clicked (every match named is clickable)
    named = form([dict(r, id=f"m{i}") for i, r in enumerate(rs)])
    assert named["lines"]["best_id"] == "m9" and "best_id" not in f["lines"] and "best_id" not in form([])["lines"]


def test_a_tournament_starting_in_late_march_stays_in_its_season(pc):
    """The IPL can start on 29 March: a competition belongs whole to the season most of it is played in, so its first
    game shows in April's tile (and counts there), never in the season before."""
    from server.styleguide import calendar
    c = pc[0].load("My career")[0]
    m = c.matches
    wc = m[(m.event == "ODI World Cup") & (m.season == "2027")].sort_values("date")
    first = wc.match_id.iloc[0]
    c.matches.loc[c.matches.match_id == first, "date"] = pd.Timestamp("2027-03-30")
    cal = calendar(c, "England")
    assert cal["year"] == 2027 and [r["id"] for r in cal["months"][0]["extra"]] == [first]
    assert cal["months"][0]["played"] == 1 and cal["months"][2]["played"] == 1 and len(cal["results"]) == 2


def test_the_website_and_its_pages(live):
    status, headers, body = live.get("/")
    assert status == 200 and b"<div id=root>" in body and headers["Cache-Control"] == "no-cache"
    assert live.get("/players/J Bethell")[2] == body          # every page of the site is the same index.html
    assert live.get("/assets/app-1234.js")[2] == b"console.log('hi')"
    assert live.get("/favicon.svg")[0] == 200
    assert live.get("/api/no-such-question")[0] == 404
    assert live.get("/../../etc/passwd")[2] == body           # never a file outside the website
    assert live.get("/assets/../../index.html")[0] in (200, 404)


def test_no_website_built_says_so(pc, tmp_path):
    s = Live(create_app(pc[0], web=tmp_path / "nothing", watch_every=0))
    try:
        status, _, body = s.get("/")
        assert status == 503 and b"pages are missing" in body
        assert s.json("/api/health")["ok"]
    finally:
        s.stop()


def test_no_career_yet(tmp_path, web):
    store = CareerStore(tmp_path / "empty")
    s = Live(create_app(store, web=web, watch_every=0))
    try:
        assert s.json("/api/careers") == {"careers": [], "current": None, "folders": []}
        assert s.get("/api/career")[0] == 404 and s.get("/api/styleguide")[0] == 404
        assert s.json("/api/theme")["nation"] is None and s.json("/api/theme")["dark"] is True   # the night look
        # a career added meanwhile on the current site opens here too, without starting again
        store.save(Career.build("Added later", [(FIXTURES[0].name, FIXTURES[0].read_bytes())]), CareerSettings(name="Added later"))
        assert s.json("/api/careers")["current"] == "Added later"
        assert s.json("/api/career")["name"] == "Added later"
    finally:
        s.stop()


def test_new_matches_reach_the_open_page(pc, web):
    """The folder is checked every few seconds; a new scorecard reaches an open page at once, with any record it
    broke, and a file that can't be read is named."""
    store, folder, _ = pc
    s = Live(create_app(store, web=web, watch_every=0.2))
    try:
        req = urllib.request.Request(s.url("/api/events"))
        with urllib.request.urlopen(req, timeout=30) as stream:
            assert stream.headers["Content-Type"].startswith("text/event-stream")
            for f in FIXTURES[20:23]:
                shutil.copy(f, folder / f.name)
            (folder / "1 jan 2027-xxx v yyy (odi).txt").write_text("not a scorecard")
            # scorecards are read as they appear, so the three can come in more than one batch (as from the game)
            def added(seen):
                return sum(e["added"] for e in seen if e["type"] == "matches")
            seen, deadline = [], time.time() + 30
            while time.time() < deadline and not ({"failed", "checked"} <= {e["type"] for e in seen} and added(seen) >= 3):
                line = stream.readline().decode()
                if line.startswith("data: "):
                    seen.append(json.loads(line[6:]))
        news = [e for e in seen if e["type"] == "matches"]
        assert news and all(e["career"] == "My career" for e in news) and added(seen) == 3
        failed = [e for e in seen if e["type"] == "failed"]
        assert failed and failed[0]["files"][0]["file"].endswith("(odi).txt")
        assert any(e["type"] == "checked" and e["folders"] == 1 for e in seen)
        assert s.json("/api/career")["matches"] == 23        # the page asks again and has them
    finally:
        s.stop()


def test_a_page_that_lost_its_connection_catches_up():
    hub = Hub(keep=3)
    for i in range(5):
        hub.publish({"n": i})
    q = hub.subscribe(after=3)
    assert q.get_nowait() == (4, {"n": 3, "news": 4}) and q.get_nowait() == (5, {"n": 4, "news": 5}) and q.empty()
    old = hub.subscribe(after=0)   # only the last few are kept
    assert [old.get_nowait()[0] for _ in range(3)] == [3, 4, 5]
    hub.unsubscribe(q)
    hub.publish({"n": 5})
    assert q.empty() and old.get_nowait() == (6, {"n": 5, "news": 6})
    # (a look at the folders isn't news: a page that missed only those has missed nothing)
    hub.publish({"type": "checked"})
    assert hub.news == 6 and hub.last_id == 7 and Hub().run != hub.run


def test_a_busy_port_is_skipped():
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert free_port(port) != port


def test_search_lists_players_teams_competitions_and_matches(live, pc):
    """Players, teams, competitions and matches (newest first), as the engine's search list gives them (the old site's
    box, compared until the switch-over, showed the same)."""
    from ccstats import search as SR
    items = live.json("/api/search")["items"]
    c = pc[0].load("My career")[0]
    assert items == SR.items(c)
    assert {"kind": "team", "value": "Perth Scorchers", "label": "Perth Scorchers", "sub": "team · no matches yet"} in items
    matches = [i for i in items if i["kind"] == "match"]
    assert len(matches) == 20 and matches[0]["label"] == "18 Jan 2028 · Karnataka v Kerala CC · Final"
    assert {"kind": "player", "value": "J Bethell", "label": "J Bethell", "sub": "player"} in items


def test_a_best_win_opens_its_match():
    """Every match named anywhere opens its match page (14 November): the "Best win" line under the team strength
    chart (Teams and Rankings) names one match, so it carries the match's id; the match is a win over that side."""
    from server import leaderspage as LP
    from server import teampage as TP
    c = Career.build("Wins", [(p.name, p.read_bytes()) for p in FIXTURES])
    c.count_fielding = False

    def found(x, out):
        if isinstance(x, dict):
            if x.get("best_label") == "Best win":
                out.append(x)
            for v in x.values():
                found(v, out)
        elif isinstance(x, list):
            for v in x:
                found(v, out)
        return out
    m = c.matches.set_index("match_id")
    seen = 0
    for team in sorted(set(c.matches.home))[:8]:
        secs = c.matches[(c.matches.home == team) | (c.matches.away == team)].section.unique()
        lines = [y for sec in secs for y in found(TP.page(c, sec, "", team, "all", "Overview"), [])]
        for y in lines:
            if y["best"] == "No wins yet.":
                assert "best_id" not in y
            else:
                assert m.winner[y["best_id"]] == team and m.loc[y["best_id"]].date.strftime("%b %Y") in y["best"]
                seen += 1
    sec = LP.choices(c)[0]["section"]
    team = c.matches[c.matches.section == sec].winner.mode().iloc[0]
    rk = found(LP.rankings_page(c, {"section": sec, "tab": "Team ratings", "team": team}, [team]), [])
    assert all(m.winner[y["best_id"]] == team for y in rk if y["best"] != "No wins yet.")
    assert seen


def test_a_team_picked_before_its_first_match_waits_for_it_on_my_team(pc):
    """Found by the owner (12 December): a new career, Australia picked, its first match not counted yet, and My team
    showed Bangladesh (the team with the most matches). A picked team is never swapped for another: My team waits for
    its first match and says what the career shows about why it isn't in."""
    store, folder, _ = pc
    _, s = store.load_settings("My career")
    s.my_teams = ["Bermuda"]
    store.save_settings(s)
    live = Live(create_app(store, watch_every=0))
    try:
        d = live.json("/api/myteam")
        assert d["team"] == "Bermuda" and d["mine"] is True and d["waiting"]["teams"] == ["Bermuda"]
        assert "No match of Bermuda is in this career yet" in d["waiting"]["lines"][0]
        assert live.json("/api/career")["my_teams_picked"] == ["Bermuda"]
    finally:
        live.stop()
    # a side whose name holds the picked one (a tour side, an A team) is pointed out
    s.my_teams = ["Eng"]
    store.save_settings(s)
    from server import myteam as MYT
    c = store.load("My career")[0]
    assert any("under England" in x for x in MYT.waiting(c, ["Eng"])["lines"])

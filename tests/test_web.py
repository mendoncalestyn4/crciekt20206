"""The new website in a real browser (Chromium, through Playwright), served by the real stats server from the built
site in web/dist: every page opens with nothing wrong in the browser's console, nothing spills out of its tile (the
approved fit rules, tests/fit_rules.js) at the usual screen widths and in light and dark colours, every logo draws,
the search box finds things, and new matches show up on an open page by themselves.

Needs Playwright and its Chromium (a developer's machine); they aren't part of the Stats Pack itself."""

import json
import os
import re
import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest

from server.app import create_app
from serverkit import FIXTURES, LATEST, Live, by_date, chrome, make_pc

sync_api = pytest.importorskip("playwright.sync_api")

WEB = Path(__file__).parent.parent / "web" / "dist"
FIT = (Path(__file__).parent / "fit_rules.js").read_text(encoding="utf-8")
# every number and word lined up with its column heading (your request and choice of 1 December: centred)
ALIGN = (Path(__file__).parent / "align_rules.js").read_text(encoding="utf-8")
# nothing half empty, too big or too small, and no two tiles over each other (the owner, 23 December)
LAYOUT = (Path(__file__).parent / "layout_rules.js").read_text(encoding="utf-8")
CHROME = chrome()
PAGES = ["/", "/inbox", "/style-guide", "/settings", "/players", "/players/J Bethell", "/players/J Bethell?view=overview",
         "/players/J Bethell?view=bowling", "/players/J Bethell?view=story", "/players/K Rabada", "/matches", "/teams", "/teams?tab=How they win", "/teams?tab=Season",
         "/teams?tab=Squad&venue=home", "/teams/England", "/teams/vs",
         "/teams/vs?which=any", "/teams/preview", "/teams/preview?tab=About them", "/teams/preview?tab=Your best XI v them", "/teams/planner", "/teams/planner?tab=Batting order", "/teams/planner?tab=Partnerships", "/teams/rivalries", "/seasons", "/seasons?event=Indian Premier League&season=2026", "/seasons?event=T20 Blast&season=2026", "/seasons?event=Indian Premier League&season=2026&tab=Tournament", "/seasons?event=ODIs (bilateral series)&season=2026&tab=Tournament", "/players/S Gill?series=s:ODI-9|e:Indian Premier League~2026", "/players/S Gill?opps=West Indies", "/seasons/season", "/seasons/season?view=month", "/seasons/season?team=All teams", "/seasons/season?tab=Series tracker", "/seasons/season?tab=Season progress", "/seasons/review", "/seasons/review?points=ipl", "/seasons/honours", "/seasons/honours?tab=Trophy cabinets", "/seasons/honours?group=All", "/seasons/marks", "/seasons/marks?group=All", "/seasons/marks?group=Franchise", "/settings?tab=All features", "/seasons/honours?tab=Trophy cabinets&group=All", "/players/Nobody Here", "/fixtures", "/fixtures?tab=Add matches", "/fixtures?tab=Change or delete",
         "/fixtures?tab=Series", "/fixtures?tab=Calendar", "/fixtures?tab=WTC race", "/fixtures?tab=Milestones", "/fixtures?tab=Goals",
         "/settings?tab=Your teams", "/settings?tab=Backups", "/settings?tab=Logos", "/settings?tab=Colours", "/settings?tab=Problems",
         "/settings/data-check", "/settings/data-check?tab=Player with two names", "/settings/data-check?tab=Games left out",
         "/settings/data-check?tab=Scorecards", "/settings/data-check?tab=Copies", "/settings/data-check?tab=Your changes", "/leaders", "/leaders?disc=Bowling&section=ODIs|T20Is&stat=runs_saved",
         "/leaders?pos=Openers (1-2)&view=Worst&measure=season", "/leaders/records",
         "/leaders/records?section=ODIs|T20Is&season=2026&top=5", "/leaders/rankings", "/leaders/rankings?tab=Rankings history",
         "/leaders/rankings?tab=Team ratings&section=ODIs", "/leaders/rankings?tab=Team ratings&section=ODIs&teams=West Indies|India", "/leaders/rankings?tab=Teams by runs and wickets&section=ODIs|T20Is",
         "/leaders/rankings?section=Tests|ODIs|T20Is&what=all-round", "/leaders/hall", "/leaders/hall?tab=Player of the Match",
         "/leaders/hall?tab=Batting duos&section=ODIs|T20Is", "/leaders/hall?tab=All-round matches", "/leaders/hall?tab=Firsts&team=India",
         "/insights", "/insights?tab=Score to aim for&section=ODIs", "/insights?tab=Score to aim for&section=Tests",
         "/insights?tab=Chase calculator&section=Tests", "/insights?tab=Home advantage",
         "/insights?tab=Season by season&section=Indian Premier League", "/insights?tab=Breakout players&section=T20 Blast",
         "/insights?tab=Innings by innings", "/insights?tab=Career arc&section=Ranji Trophy",
         # (22 December: the picked charts' new places, and any seasons in the leader lists)
         "/insights?tab=Month by month", "/insights?tab=Month by month&team=Punjab Kings", "/insights?tab=Next landmark&section=ODIs",
         "/insights?tab=Next landmark&section=Indian Premier League&what=wickets&order=closest", "/leaders?section=Indian Premier League&top=20",
         "/leaders/rankings?tab=Teams by runs and wickets&section=ODIs&seasons=2026", "/teams/rivalries?section=ODIs&season=2026", "/teams/leaders?section=ODIs&season=2026", "/teams/India?tab=Eras&section=ODIs", "/teams/India?tab=Then and now&section=ODIs|Ranji Trophy", "/insights/analytics?section=Indian Premier League",
         "/insights/analytics?tab=Fair averages&section=Indian Premier League", "/insights/analytics?tab=What wins games",
         "/insights/analytics?tab=Luck", "/insights/analytics?tab=Match-winners&section=ODIs",
         "/insights/analytics?tab=Style maps&section=Indian Premier League", "/insights/analytics?tab=Boom or bust&section=Indian Premier League",
         "/insights/analytics?tab=Is the form real?", "/insights/analytics?tab=Bat or bowl first?",
         "/players/stories?section=Indian Premier League", "/players/stories?tab=Milestones and records&section=ODIs",
         "/players/stories?tab=Win when they fire&section=Indian Premier League", "/players/stories?tab=Heroes in defeat",
         "/players/stories?tab=Carried the team&section=Indian Premier League", "/players/stories?tab=Quirks&section=Tests",
         "/players/stories?tab=After a hundred&section=ODIs", "/players/stories?tab=Pairs&section=Indian Premier League",
         "/players/stories?tab=Player of the Series&section=ODIs", "/players/stories?tab=Upsets", "/players/stories?tab=Fastest to&section=ODIs",
         "/players/stories?tab=Match impact&section=ODIs", "/players/stories?tab=Badges&section=ODIs",
         "/players/stories?tab=Batter v bowler&section=ODIs|T20Is&batter=S Gill", "/players/stories?tab=Clutch&section=Indian Premier League",
         "/players/stories?tab=Partnership breakers&section=Ranji Trophy",
         # (your requests of 1 December: the four patterns, chase comfort, boundary balls and balls per dismissal)
         "/players/stories?tab=Bouncing back&section=ODIs", "/players/stories?tab=Series starters&section=Indian Premier League",
         "/players/stories?tab=Settling in&section=T20 Blast", "/players/stories?tab=Early and late&section=ODIs",
         "/players/S Gill?view=story&section=ODIs|Indian Premier League", "/teams/India?tab=How they win&section=ODIs",
         "/leaders?stat=bdry_balls_pct", "/leaders?section=ODIs&stat=balls_per_out", "/players/S Gill?section=ODIs", "/leaders?disc=Bowling&stat=stands_broken", "/leaders?section=ODIs&opps=India|Australia&result=won", "/?view=selection",
         "/players/compare", "/players/compare?section=Indian Premier League&disc=Bowling", "/players/compare?section=ODIs|T20Is", "/teams/leaders", "/teams/leaders?section=ODIs&teams=all", "/teams/leaders?section=Indian Premier League&season=2026&teams=all",
         # (23 December: the tabs of the rounds since that no browser test opened: test_every_tab_of_the_site_is_opened keeps it so)
         "/players/stories?tab=Under pressure&section=ODIs", "/players/stories?tab=Debut classes&section=ODIs|T20Is", "/insights?tab=First-innings lead",
         "/insights?tab=Series momentum", "/insights?tab=Rain games", "/insights?tab=Prediction record", "/insights?tab=The captain's handbook&section=ODIs",
         "/leaders/rankings?tab=The great race&section=ODIs", "/teams/planner?tab=Bowling plan&section=ODIs", "/teams/planner?tab=Knocking on the door&section=ODIs",
         "/teams/planner?tab=XI lab&section=ODIs", "/teams/preview?tab=Head to head&section=ODIs", "/teams/preview?tab=Side by side&section=ODIs",
         "/teams/India?tab=Overview&section=ODIs|T20Is", "/teams/India?tab=Opponents and stages&section=ODIs", "/teams/India?tab=Season&section=ODIs",
         "/teams/India?tab=Series and Tests", "/teams/India?tab=Squad&section=ODIs", "/teams/India?tab=Results",
         # (24 December: the owner's picked charts: the two up-close tabs, and the pages whose charts change with several formats ticked)
         "/insights?tab=A side up close&section=ODIs", "/insights?tab=A side up close&section=ODIs|T20Is", "/insights?tab=A player up close&section=ODIs", "/insights?tab=A player up close&section=ODIs|T20Is",
         "/insights?section=ODIs|T20Is", "/insights?tab=Home advantage&section=ODIs", "/insights?tab=Season by season&section=ODIs|T20Is", "/insights/analytics?section=ODIs|T20Is",
         "/insights/analytics?tab=What wins games&section=ODIs|T20Is", "/leaders?section=ODIs|T20Is", "/leaders/records?section=Indian Premier League", "/players/stories?tab=Under pressure&section=ODIs|T20Is",
         "/no-such-page"]


def test_every_tab_of_the_site_is_opened():
    """Every page with tabs has each of them among PAGES, so the browser tests open it (and the kept right answers have it: test_frozen.py)."""
    from urllib.parse import parse_qsl
    from server import analyticspage, comppage, datacheckpage, fixturespage, insightspage, leaderspage, plannerpage, previewpage, seasonpage, settingspage, storiespage, teampage
    opened: dict[str, set] = {}
    for x in PAGES:
        path, _, query = x.partition("?")
        path = "/teams/x" if path.startswith("/teams/") and path.split("/")[2] not in ("vs", "preview", "planner", "rivalries", "leaders") else path
        opened.setdefault(path, set()).add(dict(parse_qsl(query)).get("tab", ""))
    opened["/teams/x"] |= opened.get("/teams", set())          # ("/teams?tab=..." is your own team's page)
    tabs = {"/players/stories": storiespage.TABS, "/insights/analytics": analyticspage.TABS, "/insights": insightspage.TABS, "/leaders/rankings": leaderspage.RANK_TABS,
            "/leaders/hall": leaderspage.HALL_TABS, "/teams/planner": plannerpage.NAMES, "/teams/preview": previewpage.TABS, "/seasons/season": seasonpage.TABS,
            "/seasons": comppage.TABS, "/fixtures": fixturespage.TABS, "/settings": settingspage.TABS, "/settings/data-check": datacheckpage.TABS, "/teams/x": teampage.TABS}
    missing = [(path, t) for path, names in tabs.items() for i, t in enumerate(names) if t not in opened.get(path, set()) and not (i == 0 and "" in opened.get(path, set()))]
    assert not missing, missing


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {}))
        except Exception as e:  # noqa: BLE001 - no browser on this machine
            pytest.skip(f"no Chromium for Playwright: {e}")
        yield b
        b.close()


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """The stats server with a career of every test scorecard but the two played last, played as India; the folder is
    checked every half second."""
    assert (WEB / "index.html").is_file(), "web/dist is missing: run npm run build in web/"
    store, folder, game = make_pc(tmp_path_factory.mktemp("pc"), team="India", files=[f for f in FIXTURES if f not in LATEST])
    s = Live(create_app(store, web=WEB, watch_every=0.5))
    yield s, folder
    s.stop()


def open_page(browser, site, path, width=1440):
    """Open a page and wait until it says it's ready; returns the page and what the console said."""
    live, _ = site
    pg = browser.new_page(viewport={"width": width, "height": 900})
    said: list[str] = []
    pg.on("console", lambda m: said.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: said.append(f"error: {e}"))
    pg.goto(live.url(path), wait_until="networkidle")
    pg.wait_for_selector("body[data-ready='1']", timeout=30000)
    return pg, said


def fit_problems(pg) -> list[dict]:
    return pg.evaluate(f"(\n{FIT}\n)()")


def wrong_words(pg) -> list[str]:
    """What a page says wrongly, its hovers and its charts included: "1 matches", "T20Is games", "Titans's" (23 December)."""
    from test_small_careers import SLIPS
    words = pg.evaluate("""() => [document.body.innerText, ...[...document.querySelectorAll('[title]')].map(e => e.title),
        ...[...document.querySelectorAll('svg title, svg text')].map(e => e.textContent)]""")
    return [w[max(0, m.start() - 40):m.end() + 20] for w in words for r in SLIPS for m in r.finditer(w)]


# the players' names written on the charts (not a legend's: those switch a line on and off): the first and the last on each
NAMES_ON_CHARTS = """(known) => { const set = new Set(known), out = [];
  [...document.querySelectorAll('[data-chart]')].forEach((c, n) => { const top = c.getBoundingClientRect().top, mine = [];
    [...c.querySelectorAll('svg text')].forEach((x, i) => { const s = x.textContent.replace(/\\s+/g, ' ').trim();
      if (set.has(s) && !(c.hasAttribute('data-legend') && x.getBoundingClientRect().top - top < 30)) mine.push([n, i, s]); });
    out.push(...(mine.length > 1 ? [mine[0], mine[mine.length - 1]] : mine)); });
  return out; }"""


def dead_names(pg, known) -> list[str]:
    """The names written on this page's charts that don't open the player menu when clicked (23 December: the best four on
    the dots of Leaders and of a team's page did nothing)."""
    out = []
    # (each name is found again just before its click: pointing at one brings it to the front of the drawing, and the words
    # after it move up a place in the list)
    at = """([n, name]) => { const x = [...document.querySelectorAll('[data-chart]')[n].querySelectorAll('svg text')].find(x => x.textContent.replace(/\\s+/g, ' ').trim() === name);
        x.scrollIntoView({ block: 'nearest' }); const r = x.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }"""
    for n, _, name in pg.evaluate(NAMES_ON_CHARTS, known):
        x, y = pg.evaluate(at, [n, name])
        pg.mouse.move(x, y)
        pg.mouse.click(x, y)
        menu = pg.locator(".pm-pop .pm-t")
        try:
            menu.wait_for(timeout=3000)
            said = menu.inner_text()
        except sync_api.TimeoutError:
            said = "nothing"
        if said != name:
            out.append(f"{name}: {said}")
        pg.keyboard.press("Escape")
    return out


# a table's column with nothing in any row (23 December: "Team" beside a team's own records, "Stage" with no knockout)
EMPTY_COLUMNS = """() => [...document.querySelectorAll('table')].flatMap(t => { const rows = [...t.querySelectorAll('tbody tr')].filter(r => r.offsetParent);
  const heads = [...t.querySelectorAll('thead th')], one = r => [...r.children].every(c => c.colSpan === 1) && r.children.length === heads.length;
  if (!heads.length || !rows.length || !rows.every(one)) return [];
  return heads.map((h, i) => [h.textContent.trim(), rows.every(r => !r.children[i].textContent.trim() && !r.children[i].querySelector('img, svg, button, input, select, a, .prog, [style]'))])
    .filter(x => x[1]).map(x => x[0] || '(no heading)'); })"""


@pytest.fixture(scope="module")
def names(site):
    return site[0].json("/api/names")["names"]


@pytest.mark.parametrize("path", PAGES)
def test_every_page_opens_cleanly_and_fits(browser, site, names, path):
    pg, said = open_page(browser, site, path)
    try:
        assert said == [], said
        assert fit_problems(pg) == []
        # (a chart whose axis goes below nought writes a minus, not a hyphen: 25 December, "-20" beside "−20" on the player's story)
        assert pg.evaluate("[...document.querySelectorAll('main text')].map((e) => e.textContent.trim()).filter((x) => /^-\\d/.test(x))") == []
        # every folded part opened fits too (16 December: the score to aim for, folded under the match plan's scores)
        if pg.evaluate("document.querySelectorAll('details:not([open])').length"):
            pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
            pg.wait_for_timeout(300)
            assert fit_problems(pg) == [], "opened"
            assert pg.evaluate(f"(\n{ALIGN}\n)()") == [], "opened"
            assert pg.evaluate(f"(\n{LAYOUT}\n)()") == [], "opened"
            assert pg.evaluate(SMALL_WORDS) == [], "opened"
            pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = false)")
        assert pg.evaluate(f"(\n{ALIGN}\n)()") == []
        assert pg.evaluate(f"(\n{LAYOUT}\n)()") == []
        assert pg.locator("nav.rail a.nav").count() == 10   # with the Inbox
        broken = pg.evaluate("[...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.style.display !== 'none').length")
        assert broken == 0
        assert pg.evaluate(SMALL_WORDS) == []
        assert wrong_words(pg) == []
        assert pg.evaluate(EMPTY_COLUMNS) == []
        assert dead_names(pg, names) == []
    finally:
        pg.close()


# no word on screen smaller than 12 pixels at the size picked (the owner, 3 December: "if the words seem too small,
# just those things make it bigger"), page words and chart words alike
SMALL_WORDS = """() => { const z = parseFloat(getComputedStyle(document.documentElement).zoom) || 1, out = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) { const n = walk.currentNode, el = n.parentElement;
    if (!n.textContent.trim() || !el || !el.offsetParent || el.closest('svg')) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize) * z;
    if (fs < 11.9) out.push(n.textContent.trim().slice(0, 30) + ' @' + fs.toFixed(1)); }
  for (const tx of document.querySelectorAll('svg text')) { if (!tx.textContent.trim()) continue;
    const svg = tx.ownerSVGElement, vb = svg.viewBox.baseVal, big = svg.getBoundingClientRect();      // (as big as it's drawn: a chart with a frame of its own is blown up or shrunk with its words)
    const fs = parseFloat(getComputedStyle(tx).fontSize) * (vb && vb.width && big.width ? Math.min(big.width / vb.width, big.height / vb.height) : z);
    if (fs < 11.9) out.push('chart: ' + tx.textContent.trim().slice(0, 30) + ' @' + fs.toFixed(1)); }
  return out.slice(0, 8); }"""


@pytest.mark.parametrize("which", ["empty", "one match", "picked team waiting"])
def test_a_brand_new_career_opens_cleanly(browser, tmp_path_factory, which):
    """Found by the stress test on made-up saves: with no matches, the Scouting tab asked about a team that didn't exist
    (a failed request and a browser error); with one match, a long match name was cut short and ran into the next
    column, and a one-season rank label sat on the season's name. Every page must open cleanly and fit. Found by the
    fresh-career check (12 December): a picked team still waiting for its first match had Selection and Scouting ask
    about it all the same (a failed request in the console)."""
    files = [] if which == "empty" else FIXTURES[:1]
    team = {"empty": "England", "one match": "Worcestershire", "picked team waiting": "Bermuda"}[which]
    store, folder, _ = make_pc(tmp_path_factory.mktemp("new"), team=team, files=files)
    live = Live(create_app(store, web=WEB, watch_every=0))
    try:
        paths = ["/", "/?view=scouting", "/?view=selection", "/inbox", "/players", "/matches", "/settings"]
        if which == "picked team waiting":
            assert live.json("/api/myteam").get("waiting"), "the picked team should be waiting for its first match"
        if files:
            mid = live.json("/api/matches")["matches"][0]["id"]
            first = live.json("/api/names")["names"]
            paths += [f"/matches/{mid}", f"/matches/{mid}?view=scorecard", f"/players/{first[0]}?view=story",
                      f"/players/{first[-1]}?view=story"]
        for path in paths:
            for width in (1280, 1920):
                pg, said = open_page(browser, (live, folder), path, width=width)
                try:
                    assert said == [], (path, width, said)
                    assert fit_problems(pg) == [], (path, width, fit_problems(pg))
                    assert wrong_words(pg) == [], (path, width, wrong_words(pg)[:8])
                finally:
                    pg.close()
    finally:
        live.stop()


def test_my_teams_won_percentage_counts_a_draw_and_leaves_out_a_tie(browser, site):
    """The big number of the season (and the ring, and its ⓘ): 2 won, 1 lost, 1 drawn, a tie and a washed-out game is 50%, as on every other page; it said 67% (30 December)."""
    live, _ = site
    pg = browser.new_page(viewport={"width": 1440, "height": 900})

    def changed(route):
        r = route.fetch()
        d = r.json()
        if (d.get("season") or {}).get("results"):
            one = d["season"]["results"][0]
            d["season"]["results"] = [dict(one, id=f"{one['id']}{i}", outcome=o) for i, o in enumerate(("W", "L", "D", "T", "NR", "W"))]
        route.fulfill(response=r, json=d)
    pg.route("**/api/myteam*", changed)
    pg.goto(live.url("/"), wait_until="networkidle")
    pg.wait_for_selector("body[data-ready='1']", timeout=30000)
    tile = pg.locator(".t", has=pg.locator(".tl", has_text=re.compile("^Season$"))).first
    assert "6 matches · won 50%" in tile.inner_text()
    tile.locator(".nb").first.click()
    said = tile.locator(".tnote").inner_text()
    assert "2 ÷ 4" in said and "50%" in said, said
    pg.close()


def test_a_row_of_boxes_explains_itself_once_across_the_whole_row(browser, site):
    """A player's six numbers share one explanation: in the box it was opened from it ran to twenty lines of ten letters in a narrow window (30 December)."""
    pg, said = open_page(browser, site, "/players/S Gill?view=batting", width=1097)
    row = pg.locator(".sub").first
    marks = row.locator(".nb")
    assert marks.count() == 6
    marks.nth(2).click()
    note = row.locator("> .tnote")
    assert note.count() == 1 and row.locator(".t .tnote").count() == 0
    assert note.bounding_box()["width"] > row.bounding_box()["width"] * 0.97
    marks.nth(4).click()                       # another box's: the same words, still once
    assert row.locator("> .tnote").count() == 1 and marks.nth(4).get_attribute("aria-expanded") == "true" and marks.nth(2).get_attribute("aria-expanded") == "false"
    marks.nth(4).click()
    assert row.locator("> .tnote").count() == 0 and not said
    pg.close()


@pytest.mark.parametrize("width, lines", [(1097, 1), (1366, 1), (1920, 1)])
def test_a_long_name_stands_on_one_line_over_the_players_page(browser, site, width, lines):
    """"A / RADHAKRISHNAN": the name broke after its initial and pushed the team's name into the top edge of the panel (30 December). It's drawn smaller first."""
    live, _ = site
    pg = browser.new_page(viewport={"width": width, "height": 700})

    def longer(route):
        r = route.fetch()
        d = r.json()
        if d.get("player") == "S Gill":
            d["player"] = "A Radhakrishnan"
        route.fulfill(response=r, json=d)
    pg.route("**/api/player?*", longer)
    pg.goto(live.url("/players/S Gill"), wait_until="networkidle")
    pg.wait_for_selector("body[data-ready='1']", timeout=30000)
    name, panel = pg.locator(".hero h2"), pg.locator(".hero")
    assert "Radhakrishnan" in name.inner_text()
    size = float(name.evaluate("e => parseFloat(getComputedStyle(e).fontSize)"))
    assert name.evaluate("e => e.scrollWidth <= e.clientWidth + 1") and round(name.bounding_box()["height"] / (size * 0.86)) == lines and size >= 104 * 0.6
    assert pg.locator(".hero .k").bounding_box()["y"] >= panel.bounding_box()["y"] + 14 and fit_problems(pg) == []
    pg.close()


def test_no_table_stands_over_its_tiles_edge_for_a_moment(browser, site):
    """A page just opened showed its wide tables over the edge of their tiles till its charts had come to rest, and again for a moment at each fitting (30 December): looked at after every frame."""
    pg, said = open_page(browser, site, "/leaders?section=ODIs", width=1097)

    def longer(route):          # (names of the longest there are, so that the tables are wide)
        r = route.fetch()
        route.fulfill(response=r, body=re.sub(r'"([A-Z]) (?!Series)([A-Z][a-z]+)"', r'"\1 \2-Wimmeramommaw"', r.text()))
    pg.route(re.compile(r"/api/(leaders|records|review|season|team|teamleaders|player)\b"), longer)
    pg.evaluate("""() => { window.over = []; window.frames_ = 0; const ch = new MessageChannel();
        ch.port1.onmessage = () => { window.frames_++; for (const tb of document.querySelectorAll(".t table")) { const t = tb.closest(".t").getBoundingClientRect(), r = tb.getBoundingClientRect();
            if (r.width && r.right > t.right + 1) window.over.push([location.pathname, tb.closest(".t").querySelector(".tl")?.textContent, Math.round(r.right - t.right)]); } };
        const go = () => { ch.port2.postMessage(0); requestAnimationFrame(go); }; go(); }""")
    for path in ("/leaders/records?section=ODIs", "/seasons/review?section=ODIs", "/leaders/records?section=T20Is", "/teams/India?section=ODIs", "/teams/leaders?section=ODIs", "/players/S Gill?view=batting"):
        pg.evaluate("p => { history.pushState({}, '', p); dispatchEvent(new PopStateEvent('popstate', {state: {}})); }", path)
        pg.wait_for_function("p => location.pathname + location.search === encodeURI(p)", arg=path)
        pg.wait_for_function("document.body.dataset.ready !== '1'", timeout=10000)
        pg.wait_for_selector("body[data-ready='1']", timeout=30000)
    assert pg.evaluate("window.frames_") > 30 and pg.evaluate("window.over.slice(0, 8)") == [] and said == []
    pg.close()


@pytest.mark.parametrize("wider", [0, 0.6, 1.2])          # (letters as wide as Windows' own, and wider: there the long one goes on two lines)
def test_one_long_line_doesnt_put_a_column_out_of_line(browser, site, wider):
    """Big stands: one pair of three ("Z van der Merwe with N Cholmondeley, L Siriwardhana or F Wimmeramommaw") left every other pair starting at a place of its own (30 December)."""
    live, _ = site
    pg = browser.new_page(viewport={"width": 1366, "height": 700})

    def named(route):
        r = route.fetch()
        d = r.json()
        found = []

        def walk(x):
            if isinstance(x, dict):
                if isinstance(x.get("big_stands"), dict) and x["big_stands"].get("rows"):
                    found.append(x["big_stands"]["rows"])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(d)
        for rows in found:
            for i, z in enumerate(rows):
                z[-1] = ("Z van der Merwe with N Cholmondeley, L Siriwardhana or F Wimmeramommaw" if i == 1 else ("F Wimmeramommaw & Z van der Merwe", "", "H Cholmondeley & Y Jayawardenage", "L Gill & A Roy")[i % 4]
                         or "B Throckmorton & O O'Shaughnessy")
        route.fulfill(response=r, json=d)
    pg.route("**/api/team?*", named)
    pg.add_init_script(f"addEventListener('DOMContentLoaded', () => {{ const s = document.createElement('style'); s.textContent = 'td {{ letter-spacing: {wider}px }}'; document.head.append(s); }})")
    pg.goto(live.url("/teams/India?section=ODIs&tab=Overview"), wait_until="networkidle")
    pg.wait_for_selector("body[data-ready='1']", timeout=30000)
    tile = pg.locator(".t", has=pg.locator(".tl", has_text=re.compile("^Big stands$"))).first
    at = tile.evaluate("""t => [...t.querySelectorAll("tbody tr td:last-child")].map(c => { const w = document.createTreeWalker(c, NodeFilter.SHOW_TEXT), r = document.createRange(), q = [];
        for (let n = w.nextNode(); n; n = w.nextNode()) { r.selectNodeContents(n); q.push(...r.getClientRects()); }
        const line = q.filter(x => Math.abs(x.top - q[0].top) < 6 && x.width), a = Math.min(...line.map(x => x.left)), z = Math.max(...line.map(x => x.right));
        return [Math.round(a), Math.round((a + z) / 2)]; })""")          # (the whole first line of each, whatever pieces it's in)
    # (the names all begin at one place; where the long one goes on two lines, every line stands in the middle: the owner, 31 December. Windows' own letters are wider: there it does)
    assert len(at) >= 4 and min(max(x) - min(x) for x in zip(*at)) <= 1, at
    pg.close()


@pytest.mark.parametrize("width", [1280, 1366])
def test_long_team_names_in_the_match_list_are_never_cut_short(browser, site, width):
    """Found by the stress test on an IPL-only save: at 1280 wide, "Lucknow Super Giants won by 7 wickets" was cut
    short in Find a match. A long match name or result wraps instead, at every width."""
    pg, said = open_page(browser, site, "/matches?section=Indian Premier League", width)
    try:
        assert said == []
        res = pg.locator(".mli .res", has_text="Lucknow Super Giants won by")
        assert res.count() >= 1
        assert fit_problems(pg) == []
        assert pg.evaluate("[...document.querySelectorAll('.mli .res, .mli .how')].every(e => e.scrollWidth <= e.clientWidth + 1)")
        # and in the search box
        pg.keyboard.press("Control+k")
        pg.keyboard.type("Lucknow Super Giants v Royal")
        pg.wait_for_selector(".finder li .what")
        assert pg.locator(".finder li .what", has_text="Royal Challengers Bengaluru").count() >= 1
        assert fit_problems(pg) == []
        assert pg.evaluate("[...document.querySelectorAll('.finder li .what, .finder li .where')]"
                           ".every(e => e.scrollWidth <= e.clientWidth + 1)")
    finally:
        pg.close()


@pytest.mark.parametrize("path", ["/?team=Nobody FC", "/?view=scouting&team=Nobody FC"])
def test_an_old_link_to_a_team_not_in_this_career_opens_your_team(browser, site, path):
    """Found by the stress test (a link to Mumbai Indians in a career without them): your team's page instead of a
    "not found", with a note saying why, and nothing wrong in the console."""
    pg, said = open_page(browser, site, path)
    try:
        assert said == []
        assert pg.locator(".tt .tl", has_text="Not in this career").count() == 1
        assert "Nobody FC" in pg.locator(".t", has_text="Not in this career").text_content()
        assert fit_problems(pg) == []
    finally:
        pg.close()


def test_a_page_that_breaks_is_noted_and_shown_in_settings(browser, tmp_path_factory):
    """Settings → Problems (asked for on 4 November): an error on a page and a promise nobody caught are each noted
    once, with the page; the menu shows a red count on Settings; the list there gives a report to copy and send; and
    clearing empties it."""
    store, folder, _ = make_pc(tmp_path_factory.mktemp("problems"), n=5)
    live = Live(create_app(store, web=WEB, watch_every=0))
    try:
        pg, _ = open_page(browser, (live, folder), "/players")
        assert pg.locator(".rail .badge.bad").count() == 0
        pg.evaluate("""() => { setTimeout(() => { throw new TypeError("made-up: x is undefined"); }, 0);
                              Promise.reject(new RangeError("made-up rejection")); }""")
        pg.wait_for_function("() => document.querySelector('.rail .badge.bad')?.textContent === '2'", timeout=10000)
        got = live.json("/api/problems")["problems"]
        assert sorted(p["what"] for p in got) == ["RangeError: made-up rejection", "TypeError: made-up: x is undefined"]
        assert {(p["kind"], p["where"], p["career"]) for p in got} == {("page", "/players", "My career")}
        pg.close()

        pg, said = open_page(browser, (live, folder), "/settings")
        try:
            assert said == []
            assert pg.locator(".grid > .t").first.locator(".tt .tl").text_content() == "Problems"   # at the top
            assert pg.locator("table.probs tbody tr").count() == 2
            pg.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=live.url("/").rstrip("/"))
            pg.locator("button:has-text('Copy for Claude')").click()
            pg.wait_for_selector(".probbar .note")
            copied = pg.evaluate("navigator.clipboard.readText()")
            assert "made-up rejection" in copied and "page: /players" in copied and "career: My career" in copied
            pg.locator("button:has-text('Show the report')").click()
            assert pg.locator("pre.probtext").first.text_content() == live.json("/api/problems")["report"]
            assert fit_problems(pg) == []
            pg.locator("button:has-text('Clear all')").click()
            pg.wait_for_function("() => !document.querySelector('table.probs') && !document.querySelector('.rail .badge.bad')",
                                 timeout=10000)
            assert live.json("/api/problems")["count"] == 0
        finally:
            pg.close()
    finally:
        live.stop()


@pytest.mark.parametrize("width", [1280, 1366, 1920])
@pytest.mark.parametrize("nation", ["", "England", "Australia", "none"])
def test_the_style_guide_fits_every_screen_in_every_colour(browser, site, width, nation):
    pg, said = open_page(browser, site, "/style-guide" + (f"?nation={nation}" if nation else ""), width)
    try:
        assert said == [] and fit_problems(pg) == []
        dark = pg.evaluate("!document.body.classList.contains('light')")
        assert dark == (nation in ("", "none"))   # India and the night look are dark; England and Australia light
    finally:
        pg.close()


def test_the_style_guide_draws_every_piece_from_the_career(browser, site):
    pg, _ = open_page(browser, site, "/style-guide")
    try:
        text = pg.inner_text("main")
        for piece in ("MOST RUNS", "MOST WICKETS", "EVERY INNINGS", "HOW THEY COMPARE", "WHERE THE RUNS COME FROM",
                      "MATCH SUMMARY", "SCORECARD", "PARTNERSHIPS", "THE SERIES", "MOST RUNS IN THE SERIES", "TEAM TABLE",
                      "EVERY PLAYER", "THE SEASON · MONTH BY MONTH", "RUNS OF RESULTS", "SERIES SCORE · TUG OF WAR",
                      "SERIES SCORE · THE LADDER", "OUR SCORE V THEIRS", "BATTING FIRST OR CHASING",
                      "AGAINST STRONGER AND WEAKER SIDES", "HOME, AWAY AND NEUTRAL", "MATCH-WINNERS", "WHERE IT GOES"):
            assert piece in text.upper(), piece
        for gone in ("EVERY MATCH BY MARGIN", "SERIES SCORE AFTER EACH MATCH"):   # dropped and replaced (plan, section 14)
            assert gone not in text.upper(), gone
        # the calendar: twelve months, April to March; the rings have their lists beside them
        assert pg.locator(".mt").count() == 12 and pg.locator(".mt-h .pn").first.inner_text().upper() == "APR"
        assert pg.locator(".dl-row").count() >= 4
        assert pg.locator("svg").count() >= 15            # the charts are drawn
        assert pg.locator("img.lg").count() > 10          # with the teams' logos
        # the innings switch shows the other innings' scorecard
        buttons = pg.locator(".itabs button")
        second = buttons.nth(1).inner_text()
        buttons.nth(1).click()
        assert "on" in (buttons.nth(1).get_attribute("class") or "")
        # the batting tile is first (batting on the left: your request of 14 November) and names the side batting
        assert second.split(" · ")[-1].split(" ")[0] in pg.locator(".itabs + .grid .tl").nth(0).inner_text().title()
    finally:
        pg.close()


def test_a_name_keeps_to_its_own_card_and_an_opened_row_to_its_line(browser, site):
    """Two of 30 December: "U LIYANAARACHCHI", in the middle of a line of words, ran over the card beside it (the fitting held it to the whole box, not to its card); and the rows "Show top 5" opens
    under a row were bolder than the row above, so their names started a few points to the right."""
    pg, _ = open_page(browser, site, "/")
    try:
        got = pg.evaluate("""async () => {
          const t = document.querySelector("main .t"), d = document.createElement("div");
          d.innerHTML = `<div style="display:flex;gap:4px;width:300px"><div id="one" style="width:110px;flex:none;overflow:visible;white-space:nowrap">3 <span class="nm" id="nm" style="font-size:22px;white-space:nowrap">U Liyanaarachchi</span></div><div id="two" style="width:110px">b</div></div>
            <table class="tv"><tbody><tr id="r1"><td><span class="evn">1st</span></td></tr><tr class="dim" id="r2"><td><span class="evn">1st</span></td></tr></tbody></table>`;
          t.append(d); window.dispatchEvent(new Event("resize")); await new Promise((r) => setTimeout(r, 900));
          const w = (q) => getComputedStyle(document.querySelector(q)).fontWeight;
          return { over: document.querySelector("#nm").getBoundingClientRect().right - document.querySelector("#one").getBoundingClientRect().right, same: [w("#r1 .evn"), w("#r2 .evn")] };
        }""")
        assert got["over"] <= 1, got
        assert got["same"][0] == got["same"][1], got
    finally:
        pg.close()


@pytest.fixture(scope="module")
def domestic_site(tmp_path_factory):
    """The stats server with every test scorecard, played as Karnataka (the Ranji Trophy and the Vijay Hazare Trophy)."""
    store, folder, _ = make_pc(tmp_path_factory.mktemp("pc_domestic"), team="Karnataka", files=FIXTURES)
    s = Live(create_app(store, web=WEB, watch_every=0))
    yield s, folder
    s.stop()


@pytest.mark.parametrize("width", [1280, 1920])
def test_a_domestic_side_gets_short_competition_names_and_fits(browser, domestic_site, width):
    """Found with a three-season save: a county or state side's long competition names ran into each other in the
    runs-of-results strip and squeezed its charts. Where there's little room a competition has its short name."""
    pg, said = open_page(browser, domestic_site, "/style-guide", width)
    try:
        assert said == [] and fit_problems(pg) == []
        strip = pg.inner_text(".strip")
        assert "Ranji" in strip and "Ranji Trophy" not in strip
        assert pg.locator(".mt").count() == 12
    finally:
        pg.close()


def test_a_name_in_a_sentence_or_on_a_chart_opens_the_player_menu(browser, site):
    """Any player's name opens the menu: inside a sentence (a "What it shows" line) and on a chart's axis, as in a list."""
    live, _ = site
    # a batter whose Nemesis chart names a bowler (the chart and its "What it shows" line both name them)
    for p in live.json("/api/players")["players"][:40]:
        page = live.json(f"/api/player?name={p['player']}")
        nemesis = (page.get("batting") or {}).get("nemesis")
        if nemesis and nemesis["rows"]:
            batter, bowler = p["player"], nemesis["rows"][0]["label"]
            break
    pg, said = open_page(browser, site, f"/players/{batter}?view=batting")
    try:
        tile = pg.locator(".t", has=pg.locator(".tt .tl", has_text=re.compile("^Nemesis$"))).first
        tile.scroll_into_view_if_needed()
        in_sentence = tile.locator(".explain [data-player]").first
        assert in_sentence.get_attribute("data-player") == bowler and in_sentence.inner_text() == bowler
        in_sentence.click()
        pg.wait_for_selector(".pm-pop")
        assert pg.inner_text(".pm-pop .pm-t") == bowler
        pg.keyboard.press("Escape")
        assert pg.locator(".pm-pop").count() == 0
        # on the bars of the tile itself (round 9: names beside the bars, with how often would be usual)
        tile.locator("[data-chart] [data-player]").first.click()
        pg.wait_for_selector(".pm-pop")
        assert pg.inner_text(".pm-pop .pm-t") == bowler
        pg.keyboard.press("Escape")
        # and on the axis of a drawn chart (Leaders, the worst first: every player's bar)
        pg.goto(live.url("/leaders?view=Worst"))
        pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
        leader = live.json("/api/statbystat?view=Worst")["bars"]["rows"][0]["player"]
        first, last = leader.split(" ", 1)
        pg.locator(".t [data-chart] svg text").filter(has_text=re.compile(rf"^{re.escape(first)}\s+{re.escape(last)}$")).first.click()
        pg.wait_for_selector(".pm-pop")
        assert pg.inner_text(".pm-pop .pm-t") == leader
        pg.click(".pm-pop a:has-text('Player page')")
        pg.wait_for_url(f"**/players/{leader.replace(' ', '%20')}")
        assert not [x for x in said if x.startswith("error")], said
    finally:
        pg.close()


# figures a dashed line runs through: every drawn chart with an upright dashed line (an average, a record)
THROUGH = """() => { const out = []; for (const svg of document.querySelectorAll('[data-chart] svg')) {
    const lines = [...svg.querySelectorAll('path[stroke-dasharray], line[stroke-dasharray]')].map(p => p.getBoundingClientRect()).filter(r => r.width < 3 && r.height > 24);
    if (!lines.length) continue;
    for (const x of svg.querySelectorAll('text')) { const s = x.textContent.trim(); if (!s || /average|record|usual/.test(s)) continue;
        const r = x.getBoundingClientRect(); if (r.width < 2) continue;
        for (const l of lines) { const m = l.left + l.width / 2;
            if (m > r.left + 2 && m < r.right - 2 && l.top < r.bottom - 2 && l.bottom > r.top + 2) { out.push([svg.closest('.t')?.querySelector('.tl')?.textContent.slice(0, 40), s]); break; } } } }
    return out; }"""


@pytest.mark.parametrize("path", ["/players/S Gill?tab=Batting", "/players/J Bumrah?tab=Bowling", "/leaders", "/leaders/records", "/compare",
                                  "/teams/India", "/teams/preview?tab=About them", "/insights", "/analytics"])
def test_no_figure_has_a_dashed_line_through_it(browser, site, path):
    """A bar's figure standing right where the average's (or the record's) dashed line runs couldn't be read: 46.1 and 48.8
    on a player's splits, 1,812 on the pace chart (23 December). It stands inside its bar there."""
    pg, said = open_page(browser, site, path)
    try:
        pg.wait_for_timeout(300)
        assert pg.evaluate(THROUGH) == []
    finally:
        pg.close()


def test_every_name_in_the_partnership_chart_is_a_player_you_can_open(browser, site):
    """The batters of a stand, on one line or two ("Pandya with" / "Gaikwad, Jurel or another"): each name opens that
    player's menu and "another" is never one of them (23 December: on two lines the names couldn't be clicked)."""
    live, _ = site
    ids = live.app.state.site.career().matches.match_id
    every = [live.json(f"/api/match/{i}")["match"] for i in ids]
    cards = [d for d in every if any("another" in (s["who"] or "") for s in d["stands"])][:1]
    assert cards, "no stand here has more than three possible partners"
    # (a long name on a bar of a middling length is what goes on two lines)
    def middling(d):
        most = max((s["runs"] for s in d["stands"]), default=0)
        return max([len(s["who"] or "") for s in d["stands"] if 0.38 * most <= s["runs"] <= 0.6 * most and " with " in (s["who"] or "")], default=0)
    cards += [d for d in sorted(every, key=middling, reverse=True) if d not in cards][:2]
    lines = {1: 0, 2: 0}
    for d in cards:
        have = {x["player"] for c in d["cards"] for x in c["bat"]}
        for width in (1440, 560):        # (a narrow window puts the longer ones on two lines)
            pg, said = open_page(browser, site, f"/matches/{d['id']}?view=scorecard", width=width)
            try:
                pg.wait_for_selector(".drawn svg g text", timeout=30000)
                stands = pg.evaluate("""() => [...document.querySelectorAll('.drawn svg g')].filter((g) => g.querySelector(':scope > title'))
                    .map((g) => ({ said: g.querySelector('title').textContent, words: [...g.querySelectorAll(':scope > text')].slice(1)
                      .map((t) => ({ text: t.textContent, names: [...t.querySelectorAll('[data-player]')].map((x) => x.dataset.player) })) }))""")
                assert stands
                for x in stands:
                    names = [n for w in x["words"] for n in w["names"]]
                    assert set(names) <= have and all(w["names"] for w in x["words"]) and all(n in x["said"] for n in names), x
                    lines[len(x["words"])] += 1
                pg.locator(".drawn svg [data-player]").first.click()
                pg.wait_for_selector(".pm-pop")
                assert not [y for y in said if y.startswith("error")], said
            finally:
                pg.close()
    assert lines[1] and lines[2], f"the names were never on two lines here: {lines}"


def test_search_finds_a_player_and_opens_their_page(browser, site):
    pg, _ = open_page(browser, site, "/")
    try:
        pg.keyboard.press("Control+k")
        pg.fill(".finder input", "bethell")
        pg.wait_for_selector(".finder li")
        assert "J Bethell" in pg.inner_text(".finder li.on")
        pg.keyboard.press("Enter")
        pg.wait_for_url("**/players/J%20Bethell")
        # the address changes before the new page replaces the old one, whose "ready" mark is still up: wait for the player
        pg.wait_for_function("document.querySelector('main .hero') && document.querySelector('main').innerText.includes('J Bethell')")
        pg.wait_for_selector("body[data-ready='1']")
        assert "J Bethell" in pg.inner_text("main")
        pg.keyboard.press("Control+k")
        pg.fill(".finder input", "nothing like this")
        assert "Nothing matches" in pg.inner_text(".finder")
        pg.keyboard.press("Escape")
        assert pg.locator(".finder").count() == 0
    finally:
        pg.close()


def test_new_matches_show_up_on_an_open_page(browser, site):
    live, folder = site
    pg, said = open_page(browser, site, "/")
    try:
        before = live.json("/api/career")["matches"]
        asked: list[str] = []   # the page's questions to the server from now on
        pg.on("request", lambda r: asked.append(r.url) if "/api/myteam" in r.url else None)
        for f in LATEST:   # the next two matches the game saves
            shutil.copy(f, folder / f.name)
        pg.wait_for_selector(".toast", timeout=20000)
        # the folder is checked every half second here, so the two files can land in one check ("2 new matches") or
        # in two ("1 new match" twice): either way the news adds up to the two matches
        pg.wait_for_function("""() => [...(document.querySelector('.toasts')?.innerText || '')
            .matchAll(/(\\d+) new match(?:es)? added to My career/g)].reduce((a, m) => a + Number(m[1]), 0) === 2""",
                             timeout=20000)
        assert live.json("/api/career")["matches"] == before + 2
        # the open page asks again for its numbers (My team: the two new games aren't India's, so they're the same)
        for _ in range(100):
            if asked:
                break
            pg.wait_for_timeout(100)
        assert asked, "the open page didn't ask for its numbers again after the news"
        pg.wait_for_selector("body[data-ready]", timeout=20000)
        assert pg.locator(".rail .watch").count() == 1   # 'Watching' with the time of the last check
        assert said == []
    finally:
        pg.close()


def test_a_page_opened_by_its_address_and_the_colours_preview(browser, site):
    pg, said = open_page(browser, site, "/settings?tab=Colours&nation=England")
    try:
        assert pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--page').trim()") == "#eff3f9"
        pg.locator(".drop", has_text="Preview").locator(".dropbtn").click()   # the dropdown (your choice of 24 November)
        pg.locator(".dropmenu .droprow button", has_text="New Zealand").click()
        pg.wait_for_url("**/settings?tab=Colours&nation=New%20Zealand")
        pg.wait_for_function("getComputedStyle(document.documentElement).getPropertyValue('--page').trim() === '#f1f1f2'")
        pg.click("nav.rail a.nav >> text=Players")   # the preview follows you round the site
        pg.wait_for_url("**/players?nation=New%20Zealand")
        assert said == []
    finally:
        pg.close()


def test_a_chart_tile_saves_itself_as_a_picture(browser, site, tmp_path):
    """Pointing at a tile with a chart shows "Save picture" (a tab on its top edge, clear of the title); a tile without
    a chart never shows it; the saved file is a PNG of the tile at twice its size."""
    import struct
    live, _ = site
    pg = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    said: list[str] = []
    pg.on("pageerror", lambda e: said.append(f"error: {e}"))
    pg.on("console", lambda m: said.append(f"{m.type}: {m.text}") if m.type == "error" else None)
    pg.goto(live.url("/teams"), wait_until="networkidle")
    pg.wait_for_selector("body[data-ready='1']", timeout=30000)
    charts = pg.locator(".t:has([data-chart])")
    plain = pg.locator(".t:not(:has([data-chart]))")
    assert charts.count() >= 3 and plain.count() >= 1
    p = plain.first
    p.evaluate("t => t.scrollIntoView({ block: 'center' })")
    p.hover(position={"x": 30, "y": 10})
    assert not p.locator("> .savepic").is_visible()
    tile = charts.first
    tile.evaluate("t => t.scrollIntoView({ block: 'center' })")
    tile.hover(position={"x": 30, "y": 10})
    btn = tile.locator("> .savepic")
    assert btn.is_visible()
    clear = tile.evaluate("""t => { const b = t.querySelector(':scope > .savepic').getBoundingClientRect(),
        h = t.querySelector(':scope > .tt'); return !h || b.bottom <= h.getBoundingClientRect().top + 0.5; }""")
    assert clear, "the button covers the tile's title row"
    # the tile's own size, before the whole-page size picked in Settings (stage 6) is applied
    w, h = tile.evaluate("t => { const r = t.getBoundingClientRect(), z = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;"
                         " return [Math.ceil(r.width / z), Math.ceil(r.height / z)]; }")
    with pg.expect_download() as dl:
        btn.click()
    d = dl.value
    assert d.suggested_filename.endswith(".png") and re.fullmatch(r"[a-z0-9-]+\.png", d.suggested_filename)
    out = tmp_path / d.suggested_filename
    d.save_as(out)
    head = out.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", head[16:24]) == (w * 2, h * 2)
    assert not said, said
    pg.close()


def unlike(shot: bytes, saved: Path) -> float:
    """How much of a tile's saved picture (%) differs from the tile on the page, edges softened. Laid out the same, a
    tile comes to 0.2 at most (letters half a dot along); a heading or a name gone over to a second line, 0.4 to 1.1.
    The two are laid over each other at the best of the nine places a dot apart: a tile that starts part of the way into
    a dot is photographed up to a whole one along (23 December, on Windows: 0.40 for a picture without a fault)."""
    import io

    import numpy as np
    from PIL import Image, ImageFilter
    a = Image.open(io.BytesIO(shot)).convert("L")
    b = Image.open(saved).convert("L").resize(a.size, Image.LANCZOS)
    a, b = (np.asarray(x.filter(ImageFilter.BoxBlur(2)), dtype=float) for x in (a, b))
    h, w = a.shape
    inner = a[1:h - 1, 1:w - 1]
    return round(min(float((np.abs(inner - b[1 + y:h - 1 + y, 1 + x:w - 1 + x]) > 45).mean() * 100) for y in (-1, 0, 1) for x in (-1, 0, 1)), 3)


# (Home advantage: its last boards' margin goes through the box they're in, and was lost in the picture: 25 December)
SAVED = ["/", "/matches/MID", "/matches/MID?view=scorecard", "/teams/vs?a=India&b=England", "/insights?tab=Home advantage"]
RATINGS = "/leaders/rankings?tab=Team ratings&section=ODIs"


@pytest.mark.parametrize("size,screen,paths", [
    (90, 1, SAVED),
    pytest.param(100, 1, [*SAVED, "/matches/MID?view=wickets", "/players/S Gill", "/teams", "/leaders", RATINGS], marks=pytest.mark.weekly),
    pytest.param(90, 1, ["/matches/MID?view=wickets", "/players/S Gill", "/teams", "/leaders", RATINGS, "/insights?tab=Month by month",
                         "/insights?tab=Next landmark", "/seasons/season?tab=Series tracker"], marks=pytest.mark.weekly)])
def test_a_saved_picture_is_the_tile_as_it_looks(browser, site, tmp_path, size, screen, paths):
    """Found checking the 15 charts (23 December): at the site's 90% a saved picture broke titles and names over two
    lines ("by 87 / runs", "R / MALONEY") and left out what the style sheet draws (a scoreboard's legs, a battery's
    tip). The whole kind: every chart tile of these pages, saved with its own button, is laid over the page itself."""
    live, _ = site
    live.request("/api/program", json.dumps({"action": "size", "size": size}).encode(), "application/json")
    pg = browser.new_page(viewport={"width": 1440, "height": 1300}, accept_downloads=True, device_scale_factor=screen)        # (higher than any chart: a taller one is photographed a few dots short)
    mid = live.json("/api/matches")["matches"][0]["id"]
    seen, bad = 0, []
    try:
        for path in paths:
            pg.goto(live.url(path.replace("MID", mid)), wait_until="networkidle")
            pg.wait_for_selector("body[data-ready='1']", timeout=60000)
            pg.wait_for_timeout(700)
            tiles, before = pg.locator(".t:has([data-chart])"), seen
            for i in range(tiles.count()):
                t = tiles.nth(i)
                if not t.is_visible() or not t.locator("> .savepic").count():
                    continue
                t.evaluate("t => t.scrollIntoView({block: 'center'})")
                pg.mouse.move(1, 1)
                pg.wait_for_timeout(250)
                name, shot = t.evaluate("t => t.querySelector('.tl')?.textContent ?? ''"), t.screenshot()
                with pg.expect_download(timeout=30000) as dl:
                    t.locator("> .savepic").evaluate("b => b.click()")
                f = tmp_path / f"{seen}.png"
                dl.value.save_as(f)
                seen += 1
                if (off := unlike(shot, f)) > 0.3:
                    f.with_name(f"{seen - 1}-page.png").write_bytes(shot)          # (to be looked at beside the saved one)
                    bad.append((path, name, off))
            assert seen > before, f"no chart on {path}: is that still its address?"
    finally:
        pg.close()
        live.request("/api/program", json.dumps({"action": "size", "size": 90}).encode(), "application/json")
    assert seen >= 12 and not bad, (seen, bad)


@pytest.mark.parametrize("paths", [
    ["/", "/teams/vs?a=India&b=England"],
    pytest.param(["/matches", "/matches/MID", "/players/S Gill", "/leaders", "/teams", "/teams/preview?mine=India", "/insights", "/insights/analytics", "/leaders/records",
                  "/seasons/season", "/seasons/review", "/fixtures"], marks=pytest.mark.weekly)])
def test_a_saved_picture_turns_its_lines_where_the_page_does(browser, site, paths):
    """Found by the pictures' check on Windows (23 December): letters come out a hair wider or narrower in a picture, and where a line had just enough room its
    last word went to the next one, so the lines under it were laid over each other. The whole kind: every tile's copy, its letters made a hair wider, still
    turns every line where the page does."""
    live, _ = site
    js, seen, bad = (Path(__file__).parent / "picture_lines.js").read_text(encoding="utf-8"), 0, []
    mid = live.json("/api/matches")["matches"][0]["id"]
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    try:
        for path in paths:
            pg.goto(live.url(path.replace("MID", mid)), wait_until="networkidle")
            pg.wait_for_selector("body[data-ready='1']", timeout=60000)
            tiles = pg.locator(".t:has(> .savepic)")
            for i in range(tiles.count()):
                t = tiles.nth(i)
                if not t.is_visible():
                    continue
                t.evaluate("t => t.scrollIntoView({block: 'center'})")      # (a chart out of sight isn't drawn yet)
                pg.wait_for_timeout(60)
                seen += 1
                if off := t.evaluate(js):
                    bad.append((path, t.evaluate("t => t.querySelector('.tl')?.textContent ?? ''"), off[:2]))
    finally:
        pg.close()
    assert seen >= 20 and not bad, (seen, bad[:5])


# --------------------------------------------------------------------------- the fix round's looks (14 November)
def _match_id(site, home, date):
    live, _ = site
    m = live.app.state.site.career().matches
    return m[(m.home == home) & (m.date == date)].match_id.iloc[0]


def test_double_click_never_selects_but_dragging_still_does(browser, site):
    """Your request of 14 November: double- or triple-clicking anywhere never turns text blue; dragging across text
    still selects it, so a name or a number can be copied; typing boxes work as usual."""
    pg, said = open_page(browser, site, "/players/J Bethell")
    try:
        title = pg.locator(".hero h1, .hero .title, h1").first
        title.dblclick()
        assert pg.evaluate("String(window.getSelection())") == ""
        title.click(click_count=3)
        assert pg.evaluate("String(window.getSelection())") == ""
        # a single press (the start of a drag) is never blocked, so dragging still selects; a press that is the second
        # or third click of a double or triple click is; typing boxes are left alone
        blocked = pg.evaluate("""() => { const el = document.querySelector('.part .note');
            const press = (detail) => { const e = new MouseEvent('mousedown', { detail, bubbles: true, cancelable: true });
                el.dispatchEvent(e); return e.defaultPrevented; };
            const box = document.createElement('input'); document.body.appendChild(box);
            const e = new MouseEvent('mousedown', { detail: 2, bubbles: true, cancelable: true }); box.dispatchEvent(e);
            const typed = e.defaultPrevented; box.remove();
            return [press(1), press(2), press(3), typed]; }""")
        assert blocked == [False, True, True, False], blocked
        assert said == [], said
    finally:
        pg.close()


def test_the_scorecard_has_batting_on_the_left_and_marks_the_best(browser, site):
    """Your requests of 14 November: batting on the left, bowling on the right; a ★ by each innings' best batter and
    best bowler; the player of the match's 🏆 by his name, his rows shaded only where he earned it."""
    mid = _match_id(site, "Kolkata Knight Riders", "2026-05-16")
    pg, said = open_page(browser, site, f"/matches/{mid}?view=scorecard")
    try:
        bat = pg.locator(".t:has(.tl:text-matches('^Batting'))").first.bounding_box()
        bowl = pg.locator(".t:has(.tl:text-matches('^Bowling'))").first.bounding_box()
        assert bat["x"] < bowl["x"], (bat, bowl)
        assert pg.locator(".star").count() >= 2
        shaded = pg.evaluate("""[...document.querySelectorAll('tr.me')].map(r => r.textContent)""")
        assert all("🏆" in s for s in shaded), shaded
        assert said == [], said
    finally:
        pg.close()


def test_the_player_page_tabs_each_show_their_own_kind(browser, site):
    """Your answer of 14 November: Overview, Batting, Bowling and Story; Batting shows only batting (country by country
    included), Bowling only bowling; a bowler's page opens on Bowling; the tile's format tick boxes count formats
    together."""
    live, _ = site
    bowler = "K Rabada"
    d = live.json(f"/api/player?name={bowler}")
    assert d["tabs"][0] == "Overview" and d["tabs"][-1] == "Story" and d["open"] == "Bowling"
    pg, said = open_page(browser, site, f"/players/{bowler}")
    try:
        titles = pg.evaluate("[...document.querySelectorAll('.t .tl')].map(e => e.textContent)")
        assert any(t.startswith("Bowling · every competition") for t in titles) and not any(t.startswith("Batting ·") for t in titles)
        pg.locator(".itabs button", has_text="Batting").first.click()
        # (the page is already "ready" from before the click: wait for the Batting tab itself, as a slow machine needs)
        pg.wait_for_function("[...document.querySelectorAll('.t .tl')].some(e => /^Batting\\s· every competition/.test(e.textContent))",
                             timeout=30000)
        pg.wait_for_selector("body[data-ready='1']")
        titles = pg.evaluate("[...document.querySelectorAll('.t .tl')].map(e => e.textContent)")
        assert any(t.startswith("Batting · every competition") for t in titles)
        assert not any("Bowling" in t and "every competition" in t for t in titles)
        assert said == [], said
    finally:
        pg.close()
    # a player with more than one competition: ticking a second one counts both on the tile
    many = next(p for p in live.json("/api/players")["players"] if len(p["sections"]) >= 2)
    secs = many["sections"][:2]
    part = live.json(f"/api/player_part?name={many['player']}&part=countries&sections={secs[0]}|{secs[1]}")
    assert part["sections"] == secs and part["label"] == " + ".join(secs)


def test_ticking_a_second_format_counts_both_on_the_player_page(browser, site):
    """Your answers of 17 November: the page's formats can be ticked together (in a dropdown since 24 November);
    ticking a second one counts both together (the
    address keeps them, the page says "A + B") and the ticks carry over to the next player's page."""
    live, _ = site
    many = next(p for p in live.json("/api/players")["players"] if len(p["sections"]) >= 2)
    d = live.json(f"/api/player?name={many['player']}")
    other = next(s for s in d["sections"] if s not in d["ticked"])
    pg, said = open_page(browser, site, f"/players/{many['player']}")
    try:
        pg.locator(".part .drop .dropbtn").first.click()   # the competitions dropdown (your choice of 24 November)
        box = pg.locator(".part .dropmenu .droprow input").nth(1 + d["sections"].index(other))   # in the agreed order, "Overall" first
        box.click()
        pg.wait_for_function("location.search.includes('section=')")
        pg.wait_for_selector("body[data-ready='1']")
        pg.wait_for_function("document.querySelector('.part .tl2') && document.querySelector('.part .tl2').textContent.includes(' + ')")
        want = [s for s in d["sections"] if s in set(d["ticked"]) | {other}]
        assert pg.inner_text(".part .tl2").startswith(" + ".join(want))
        assert said == [], said
    finally:
        pg.close()
    # carried over: another player's page opens on the ticks remembered, where they played those formats
    nxt = live.json(f"/api/player?name={many['player']}")
    assert nxt["ticked"] == want


def test_the_numbers_on_screen_are_the_sites_own(browser, site):
    """Screen = numbers (your pick of 14 November): every number read off the page, as it shows, equals the site's own
    figure: a player's top numbers and every cell of the every-competition table, a team's record, and every batting
    line of a scorecard."""
    live, _ = site
    many = next(p for p in live.json("/api/players")["players"] if len(p["sections"]) >= 2)
    d = live.json(f"/api/player?name={many['player']}")
    pg, said = open_page(browser, site, f"/players/{many['player']}?view=batting")
    try:
        shown = pg.evaluate("Object.fromEntries([...document.querySelectorAll('.sub .t')].map(t => "
                            "[t.querySelector('.tl')?.textContent.trim().toLowerCase(), t.querySelector('.nm')?.textContent.trim()]))")
        k = d["batting"]["kpis"]
        want = {"innings": str(k["innings"]), "runs": f"{k['runs']:,}", "high score": k["high_score"],
                "100s / 50s": f"{k['hundreds']}/{k['fifties']}",
                "average": "–" if k["average"] is None else f"{k['average']:.2f}",
                "strike rate": "–" if k["strike_rate"] is None else f"{k['strike_rate']:.1f}"}
        for key, v in want.items():
            assert shown.get(key) == v, (key, shown.get(key), v)
        # the every-competition table: every cell as the site wrote it
        cells = pg.evaluate("[...document.querySelectorAll('table.rec')][0] ? [...[...document.querySelectorAll('table.rec')][0]"
                            ".querySelectorAll('tbody tr')].map(r => [...r.querySelectorAll('td')].map(td => td.textContent.trim())) : []")
        t = d["bat_table"]
        for row, tr in zip(t["rows"], cells):
            for c, td in zip(t["cols"], tr):
                if c != t["first"]:
                    assert td == ("–" if row[c] is None else str(row[c])), (c, td, row[c])
        assert said == [], said
    finally:
        pg.close()
    # a team's record
    tm = live.json("/api/team")["page"]
    pg, said = open_page(browser, site, f"/teams?team={tm['team']}&section={tm['section']}")
    try:
        shown = pg.evaluate("[...document.querySelectorAll('.kpis > div')].map(x => [x.querySelector('span')?.textContent.trim(), "
                            "x.querySelector('.nm')?.textContent.trim()])")
        for (k_, v), want_ in zip(shown, tm["head"]["kpis"]):
            assert (k_, v) == (want_["k"], want_["v"]), (k_, v, want_)
        assert said == [], said
    finally:
        pg.close()
    # every batting line of a scorecard
    mid = live.json("/api/matches")["matches"][0]["id"]
    m = live.json(f"/api/match/{mid}")["match"]
    pg, said = open_page(browser, site, f"/matches/{mid}?view=scorecard")
    try:
        rows = pg.evaluate("[...document.querySelectorAll('.t')].find(t => t.querySelector('.tl')?.textContent.startsWith('Batting'))"
                           ".querySelectorAll('tbody tr').length")
        first = m["cards"][0]
        batted = [b for b in first["bat"] if b["did_bat"]]
        assert rows == len(batted) + 1          # and the total
        runs = pg.evaluate("[...[...document.querySelectorAll('.t')].find(t => t.querySelector('.tl')?.textContent.startsWith('Batting'))"
                           ".querySelectorAll('tbody tr')].slice(0, -1).map(r => r.querySelectorAll('td')[1].querySelector('.tn').textContent.trim())")
        assert runs == [f"{b['runs']}{'' if b['out'] else '*'}" for b in batted]
        total = pg.evaluate("[...[...document.querySelectorAll('.t')].find(t => t.querySelector('.tl')?.textContent.startsWith('Batting'))"
                            ".querySelectorAll('tbody tr')].at(-1).querySelector('.nm').textContent.trim()")
        assert total.startswith(str(first["runs"])), (total, first["runs"])
        assert said == [], said
    finally:
        pg.close()


def test_find_a_player_keeps_each_name_in_its_own_column(browser, site):
    """Found by you (14 November): searching "smith" squeezed the names into a column a letter or two wide (a team
    with no logo let the name slide into the logo's place). Every name keeps its column and never breaks inside a
    word, at every width."""
    for width in (1280, 1920):
        pg, said = open_page(browser, site, "/players", width)
        try:
            pg.locator("input.typed").fill("a")
            pg.wait_for_selector(".pli")
            # no name squeezed: each is at least as wide as its longest word (a name the width of a letter or two was the bug)
            narrow = pg.evaluate("[...document.querySelectorAll('.pli .pn')].filter(e => e.getBoundingClientRect().width < 60).map(e => e.textContent)")
            assert narrow == [], narrow
            assert said == [], said
        finally:
            pg.close()


# one name per stat (your pick of 14 November): a table heading never uses another name for a stat that has a short
# name (web/src/format.ts STAT_WORDS); "Matches" stays only on the list of competitions, where it counts their games
OTHER_NAMES = {"Games": "Mat", "Matches": "Mat", "Average": "Avg", "Strike rate": "SR", "Economy": "Econ",
               "Wickets": "Wkts", "Innings": "Inns", "100s": "100", "50s": "50", "Bowl avg": "Avg", "Balls faced": "BF",
               "Maidens": "Mdns", "Highest score": "HS", "Not outs": "NO", "Bdry %": "Bdry runs %", "Boundary %": "Bdry runs %"}
SAME_NAMES = """() => {
  const out = [], other = %s, num = (s) => /^-?[\\d,]+(\\.\\d+)?\\*?$/.test(s);
  const text = document.querySelector('main')?.innerText ?? '';
  // "None" only as a stray value, never the word starting a sentence ("None of their players...", "None finished yet")
  for (const m of text.matchAll(/\\b(NaN|undefined|null|Infinity)\\b|\\bNone\\b(?! [a-z])/g)) out.push(`the word ${m[0]} on the page: "${text.slice(Math.max(0, m.index - 50), m.index + 30).replace(/\\s+/g, ' ')}"`);
  // a batting position is a whole number ("No. 7", never "No. 7.0": the Squad tab, 16 December)
  for (const m of text.matchAll(/\\bNo\\. \\d+\\.\\d/g)) out.push(`a position as a decimal: "${text.slice(Math.max(0, m.index - 30), m.index + 20).replace(/\\s+/g, ' ')}"`);
  for (const t of document.querySelectorAll('main table')) {
    const head = [...t.querySelectorAll('thead th')].map((h) => h.textContent.replace(/[▾▴]/g, '').trim());
    t.querySelectorAll('thead th').forEach((th) => { const h = th.textContent.replace(/[▾▴]/g, '').trim();
      if (['Mat', 'Inns', 'Avg', 'SR', 'Econ', 'Wkts', 'BF', 'HS', 'NO'].includes(h) && !th.title) out.push(`heading "${h}" with no meaning on hover`); });
    head.forEach((h) => { if (other[h] && !(h === 'Matches' && head[0] === 'Section')) out.push(`heading "${h}" (one name: "${other[h]}") in [${head.join(', ')}]`); });
    const at = (n) => head.indexOf(n);
    for (const r of t.querySelectorAll('tbody tr')) {
      const c = [...r.querySelectorAll('td')].map((d) => d.textContent.trim());
      if (c.length !== head.length) continue;
      const v = (n) => (at(n) >= 0 ? c[at(n)] : undefined);
      // "–" for what doesn't apply: no average with no one out, no bowling average or strike rate with no wickets
      if (at('Inns') >= 0 && at('NO') >= 0 && at('Avg') >= 0 && num(v('Inns')) && v('Inns') === v('NO') && v('Avg') !== '–')
        out.push(`an average of ${v('Avg')} with no one out in [${head.join(', ')}]`);
      if (at('Wkts') >= 0 && v('Wkts') === '0') for (const k of ['Avg', 'SR'].filter((k) => at(k) >= 0 && head.includes('Overs')))
        if (v(k) !== '–') out.push(`${k} ${v(k)} with no wickets in [${head.join(', ')}]`);
      // 0 for zero: where they batted, every count is a number
      if (num(v('Inns') ?? '') && Number(v('Inns')) > 0 && !head.includes('Overs'))
        for (const k of ['NO', 'Runs', '100', '50', '4s', '6s'].filter((k) => at(k) >= 0))
          if (!num(v(k))) out.push(`${k} shown as "${v(k)}" in a row with innings, in [${head.join(', ')}]`);
      for (const x of c) if (/^(nan|inf|-inf)$/i.test(x)) out.push(`a cell "${x}" in [${head.join(', ')}]`);
      // how it's worked out: every average, strike rate and economy shown says its sum on hover
      const tds = [...r.querySelectorAll(':scope > td')];
      head.forEach((h, i) => { if (['Avg', 'SR', 'Econ'].includes(h) && num(c[i])) {
        const el = tds[i].querySelector('.tn, .nm') ?? tds[i];
        if (!el.title) { out.push(`${h} ${c[i]} with no sum on hover in [${head.join(', ')}]`); return; }
        // and the sum adds up: the figure is its parts worked out, to its last shown digit
        const n = (x) => Number(x.replace(/,/g, ''));
        const m = /([\\d,]+) (?:runs|balls) ÷ ([\\d,]+) (?:times out|broken stands|wickets|balls)( × (?:100|6))? = ([\\d.]+)/.exec(el.title);
        if (!m) { if (!/ = /.test(el.title)) out.push(`${h} ${c[i]}: hover "${el.title}" isn't a sum`); return; }
        const got = n(m[1]) / n(m[2]) * (m[3] ? Number(m[3].replace(/\\D/g, '')) : 1), shown = m[4];
        const dec = (shown.split('.')[1] || '').length;
        if (shown !== c[i].replace(/\\*$/, '') || Math.abs(got - Number(shown)) > 0.5 * 10 ** -dec + 1e-9)
          out.push(`${h} ${c[i]}: "${el.title}" doesn't add up (${got})`); } });
    }
  }
  return out;
}""" % json.dumps(OTHER_NAMES)


@pytest.mark.parametrize("path", [p for p in PAGES if p != "/no-such-page"] + ["/players/K Rabada?view=bowling", "match"])
def test_every_stat_has_one_name_and_dash_for_what_doesnt_apply(browser, site, path):
    """On every page and tab: each stat's heading is its one short name, "–" stands for what can't be worked out (an
    average with no one out, a bowling average or strike rate with no wickets; best figures of 0/7 are a real figure), a
    count that is zero shows 0, no "NaN", "null", "undefined" or "Infinity" ever shows, and every average, strike rate
    and economy says how it's worked out on hover."""
    live, _ = site
    if path == "match":
        path = "/matches/" + live.json("/api/matches")["matches"][0]["id"]
    pg, said = open_page(browser, site, path)
    try:
        problems = pg.evaluate(SAME_NAMES)
        tabs = pg.eval_on_selector_all(".part > .itabs button", "bs => bs.map(b => b.textContent.trim())")
        for t in tabs[1:]:
            pg.locator(".part > .itabs button", has_text=t).first.click()
            pg.wait_for_selector("body[data-ready='1']", timeout=30000)
            pg.wait_for_timeout(300)
            problems += [f"{t}: {p}" for p in pg.evaluate(SAME_NAMES)]
        assert problems == [], problems
    finally:
        pg.close()


def test_the_fit_rules_catch_real_faults_and_not_wrapped_lines(browser):
    """The fit rules tested themselves (2 December): text drawn on text, text past its tile and a page wider than the
    window are each caught; a link that wraps after a bold date (two boxes, one a line, touching nothing) is not, as
    on the owner's Hall of fame (each line is measured on its own, not one box around them all)."""
    pg = browser.new_page(viewport={"width": 800, "height": 600})
    try:
        style = "<style>body{margin:0;font:16px sans-serif} .t{position:relative;overflow:hidden;border:1px solid #999;margin:10px}</style>"
        wrapped = ('<div class="t" style="width:260px"><span class="tl">Wrapped</span>'
                   '<div><b>Inducted 08 May 2037</b> · <a href="#">the match it happened in, a long link</a></div></div>')
        pg.set_content(style + wrapped)
        assert pg.evaluate(f"(\n{FIT}\n)()") == []
        on_top = ('<div class="t" style="width:300px;height:60px"><span class="tl">On top</span>'
                  '<span style="position:absolute;left:10px;top:30px">First words</span>'
                  '<span style="position:absolute;left:14px;top:31px">Second words</span></div>')
        past = ('<div class="t" style="width:120px"><span class="tl">Past</span>'
                '<div style="white-space:nowrap;width:400px">a sentence far too long for this little tile</div></div>')
        wide = '<div style="width:1200px">wide</div>'
        squeezed = ('<div class="t" style="width:200px"><span class="tl">Squeezed</span><button class="dropbtn" style="width:150px">'
                    '<span>New Zealand v Bangladesh · Bangladesh 1–0 New Zealand · Bangladesh lead · 1 of 2 played</span></button></div>')
        pg.set_content(style + on_top + past + wide + squeezed)
        kinds = {(p["type"], p["where"]) for p in pg.evaluate(f"(\n{FIT}\n)()")}
        assert ("overlap", "On top") in kinds and ("edge", "Past") in kinds and ("wide", "page") in kinds, kinds
        assert ("squeezed", "Squeezed") in kinds, kinds          # a pick's name on 5 lines (16 December)
        # a name split mid-word by a squeezed column (18 December: "R MALONE / Y" in My team's milestones); a name
        # wrapping between its words is fine
        split = ('<div class="t" style="width:30px"><span class="tl">Split</span><span class="pn" style="overflow-wrap:anywhere">R Maloney</span></div>'
                 '<div class="t" style="width:90px"><span class="tl">Between</span><span class="pn">Garden Route Badgers</span></div>')
        pg.set_content(style + split)
        kinds = {(p["type"], p["where"]) for p in pg.evaluate(f"(\n{FIT}\n)()")}
        assert ("split", "Split") in kinds and ("split", "Between") not in kinds, kinds
        # an arrow left alone at the start of a line (23 December: "Open that match / →"); one that keeps to its words is fine
        arrows = ('<div class="t" style="width:128px"><span class="tl">Alone</span><div>Open that match →</div></div>'
                  '<div class="t" style="width:128px"><span class="tl">Kept</span><div>Open that match\u00a0→</div></div>')
        pg.set_content(style + arrows)
        kinds = {(p["type"], p["where"]) for p in pg.evaluate(f"(\n{FIT}\n)()")}
        assert ("arrow", "Alone") in kinds and ("arrow", "Kept") not in kinds, kinds
        # a count of a thousand or more without its comma in a table (30 December: "1995" runs); a season, a rating and one with it are fine
        pg.set_content(style + '<div class="t"><span class="tl">Runs</span><table><thead><tr><th>Player</th><th>Runs</th><th>Season</th><th>Elo</th></tr></thead><tbody><tr><td>A</td><td>1995</td><td>2038</td><td>1684</td></tr>'
                       '<tr><td>B</td><td>1,995</td><td>2038</td><td>1684</td></tr></tbody></table></div>')
        assert [(p["type"], p["what"]) for p in pg.evaluate(f"(\n{FIT}\n)()")] == [("comma", "Runs: 1995")]
        # a chart's dot over a number under it (29 December: the big dots at 0% lay on "60%" and "70%"); a number in the middle of its own dot is what the dot is for, and one beside it is fine
        dots = "".join(f'<div class="t" style="width:220px"><span class="tl">{name}</span><div data-chart><svg width="200" height="100"><circle cx="60" cy="50" r="20" fill="green"/>'
                       f'<text x="60" y="{y}" text-anchor="middle">70%</text></svg></div></div>' for name, y in (("Over", 76), ("Inside", 56), ("Under", 92)))
        pg.set_content(style + dots)
        kinds = {(p["type"], p["where"]) for p in pg.evaluate(f"(\n{FIT}\n)()")}
        assert ("dot", "Over") in kinds and not {("dot", "Inside"), ("dot", "Under")} & kinds, kinds
        # words past the sides of their own box, inside the tile (30 December: "413 & 246 won" of a five-Test series ran into the next match's card)
        cards = "".join(f'<div class="t" style="width:400px"><span class="tl">{name}</span><div style="border:2px solid #333;width:{w}px"><span style="white-space:nowrap">496 & 296/6d won by a lot</span></div></div>' for name, w in (("Spills", 90), ("Holds", 260)))
        pg.set_content(style + cards)
        kinds = {(p["type"], p["where"]) for p in pg.evaluate(f"(\n{FIT}\n)()")}
        assert ("card", "Spills") in kinds and ("card", "Holds") not in kinds, kinds
    finally:
        pg.close()


def test_my_team_links_to_fixtures(browser, site):
    """My team's Next up box links to Fixtures, as the old site's did (previews, WTC race, milestones and goals),
    whether or not there's a schedule yet."""
    pg, said = open_page(browser, site, "/")
    try:
        link = pg.locator(".grid a[href^='/fixtures']").first
        assert link.count() == 1
        link.click()
        pg.wait_for_url("**/fixtures**")
        assert said == []
    finally:
        pg.close()


def test_the_size_picked_in_settings(browser, site):
    """How big everything is (the owner's pick of 3 December): 90% to start, the choice in Settings → Colours (100, 90,
    80, 70%), kept with the settings; anything else is refused."""
    live, _ = site
    assert live.json("/api/program")["size"] == 90
    pg, said = open_page(browser, site, "/settings?tab=Colours")
    try:
        assert pg.evaluate("getComputedStyle(document.documentElement).zoom") == "0.9"
        pg.locator(".t", has=pg.locator(".tl", has_text="Size")).locator("button", has_text="80%").click()
        pg.wait_for_function("getComputedStyle(document.documentElement).zoom === '0.8'")
        assert live.json("/api/program")["size"] == 80
        status, _, _ = live.request("/api/program", json.dumps({"action": "size", "size": 85}).encode(), "application/json")
        assert status == 400
        pg.locator(".t", has=pg.locator(".tl", has_text="Size")).locator("button", has_text="90%").click()
        pg.wait_for_function("getComputedStyle(document.documentElement).zoom === '0.9'")
        assert said == []
    finally:
        pg.close()


def test_one_logo_size_for_each_kind_of_place(browser, site):
    """The owner, 23 December: "if logos seem too small make them big, if they are too big make them small every page" (over the sizes picked page by
    page on 3 December): the same size in every table's rows, on every card, beside every title and at the top of every page (web/src/kit/sizes.ts;
    tests/layout_rules.js looks at every page), a clear gap beside each, and nothing spills."""
    import re
    said_ = dict((k, int(v)) for k, v in re.findall(r"(ROW|CARD|HEAD|TOP) = (\d+)", (Path(__file__).parent.parent / "web" / "src" / "kit" / "sizes.ts").read_text(encoding="utf-8")))
    seen = {}
    # (the list and the pair fixed to sides with logos: another test adds matches between sides that have none)
    for path in ("/", "/teams/England", "/teams/preview", "/fixtures", "/matches?team=India", "/teams/vs?a=India&b=England"):
        pg, said = open_page(browser, site, path)
        try:
            # the logos come with the list of logo files, which can arrive after the page says it's ready
            try:
                pg.wait_for_function("() => [...document.querySelectorAll('img.lg')].some(i => i.offsetParent)", timeout=20000)
            except Exception:   # (said in full: what the page holds instead)
                raise AssertionError(pg.evaluate("""() => ({imgs: [...document.querySelectorAll('img')].slice(0, 8).map(i =>
                    i.className + ' ' + i.getAttribute('src') + ' ' + i.naturalWidth + ' ' + !!i.offsetParent),
                    slots: document.querySelectorAll('.lgslot, .lgx').length, ready: document.body.dataset.ready,
                    text: document.querySelector('.grid')?.innerText.slice(0, 300)})"""))
            got = pg.evaluate("""() => [...document.querySelectorAll('img.lg')].filter(i => i.offsetParent).map(i => [+i.getAttribute('width'), !!i.closest('tbody'), !!i.closest('[data-chart], .disc')])""")
            assert got, "no logos on the page"
            for w, table, chart in got:
                if table and not chart:
                    assert w == said_["ROW"], (path, w)
                seen[w] = seen.get(w, 0) + 1
            gap = pg.evaluate("(() => { const i = [...document.querySelectorAll('img.lg')].find(x => !x.closest('.disc')); return getComputedStyle(i).marginRight; })()")
            assert gap == "6px", path
            assert pg.evaluate(f"(\n{FIT}\n)()") == [], path
            assert pg.evaluate(f"(\n{LAYOUT}\n)()") == [], path
            assert said == []
        finally:
            pg.close()
    assert {said_["ROW"], said_["CARD"], said_["TOP"]} <= set(seen), seen
    assert f"fitted(el) - {said_['ROW']})" in LAYOUT            # (the rule every page is read by goes by the same size)


def test_the_align_rules_catch_a_column_that_leans(browser):
    """tests/align_rules.js: a column's rows, taken together, stand in the middle under its heading (the owner, 31 December, of the Series table: "Doesn't look aligned, center align"): not when the room
    kept for the widest name is wider than anything written in it, and a table with words on two lines (web/src/fit.ts, `mid`) has them in the middle, line by line."""
    pg = browser.new_page(viewport={"width": 1000, "height": 700})
    page = """<style>td, th {{ text-align: center; padding: 4px }} table {{ width: 700px }} .evn {{ display: inline-grid; justify-items: start; text-align: left }}
        .evn::after {{ content: attr(data-w); height: 0; overflow: hidden; visibility: hidden }} .mid .evn {{ display: inline-block; text-align: center }} .mid .evn::after {{ content: none }}</style>
        <div class="t"><span class="tl">Series</span><table class="{cls}"><thead><tr><th>Started</th><th>Result</th></tr></thead><tbody>
        <tr><td>1 Oct 2026</td><td><span class="evn" data-w="{room}"><span>India won</span></span></td></tr><tr><td>1 Oct 2026</td><td><span class="evn" data-w="{room}"><span>{second}</span></span></td></tr></tbody></table></div>"""
    said = lambda **k: (pg.set_content(page.format(**{"cls": "", "room": "West Indies won", "second": "West Indies won", **k})), pg.evaluate(f"(\n{ALIGN}\n)()"))[1]  # noqa: E731
    try:
        assert said() == [], "in the middle, both starting at the same place"
        leans = said(room="A much longer name that isn't shown, further down the list")
        assert len(leans) == 1 and re.fullmatch(r"Series: Result: its rows together stand \d+px left of the heading", leans[0]), leans
        two = said(cls="mid", second="West Indies won<br>the series")
        assert two == [], two
    finally:
        pg.close()


def test_the_layout_rules_catch_real_faults(browser):
    """tests/layout_rules.js says what's wrong and nothing else: a box half empty beside a long one, a row far taller than what's in it, a logo too
    small or too big for where it stands, a missing logo's room stretched, a number in two lines, the search box
    out of its place, two tiles over each other or stuck together."""
    pg = browser.new_page(viewport={"width": 1400, "height": 900})
    dot = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/%3E"
    try:
        pg.set_content(f"""<style>.t {{ border: 1px solid; }} .grid {{ position: relative; }}</style><div class="grid">
            <div class="t" id="a" style="height: 600px"><span class="tl">Short one</span><p>one line</p></div>
            <div class="t" id="b" style="height: 300px"><span class="tl">Full one</span><div style="height: 240px; background: red"></div></div>
            <table><tbody><tr style="height: 200px"><td>tall</td></tr><tr><td><img class="lg" src="{dot}" width="60" height="60" title="England"></td></tr>
                <tr><td><img class="lg" src="/api/logo/team/Kent.png" width="30" height="30" title="Kent"><img class="lg" src="/api/logo/team/Kent.png" width="38" height="38"></td></tr></tbody></table>
            <img class="lg" src="{dot}" width="20" height="20" title="India"><img class="lg" src="{dot}" width="200" height="200" title="Kent">
            <div class="hero"><img class="lg" src="{dot}" width="180" height="180" title="Fine here"></div>
            <div class="head" style="width: 900px"><h1>Players</h1><button class="pill">Search</button></div>
            <div style="width: 60px"><span class="nm" style="font-size: 40px">11 / 44</span></div>
            <svg class="lgslot" width="36" height="36" style="width: 140px"></svg><svg class="lgslot" width="36" height="36"></svg>
            <div class="t" id="c" style="position: relative; margin-top: -60px; height: 100px"><span class="tl">On top</span><div style="height: 80px; background: red"></div></div>
            <div style="display: contents"><div class="t" style="margin-top: 20px; height: 90px"><span class="tl">Stuck</span><div style="height: 70px; background: red"></div></div>
            <div class="t" style="height: 90px"><span class="tl">To this</span><div style="height: 70px; background: red"></div></div></div>
            <div class="t" style="margin-top: 20px"><span class="tl">Too wide</span><div style="width: 300px"><table style="width: 500px"><tbody><tr><td>one of two side by side</td></tr></tbody></table></div>
                <table style="width: 700px"><tbody><tr><td><span class="evn" style="display: inline-grid"><b>G Clarke</b> &amp; <b>N Charles</b></span></td></tr>
                <tr><td><span class="evn" style="display: inline-grid"><span><b>Y Jaiswal</b> &amp; <b>S Gill</b></span></span></td></tr></tbody></table>
                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; align-items: center"><p class="bx" style="border: 1px solid; padding: 20px">in trouble</p><p class="bx" style="border: 1px solid; padding: 20px">level</p>
                    <p class="bx" style="border: 1px solid; padding: 17px 20px">on top</p></div>
                <div class="tt" style="width: 400px"><span class="tlw run"><span class="tl">Two lines <br>for nothing</span></span></div>
                <div class="tt" style="width: 400px"><span class="tlw run"><span class="tl">All well</span> <span class="nb">i</span></span></div>
                <div class="tt" style="width: 200px"><span class="tlw run"><span class="tl">Left behind</span><br><br><span class="nb">i</span></span></div>
                <p style="width: 50px">On 8 Nov 2027 they won</p><p style="width: 50px">In 2027\u2060–\u206028 they won</p></div></div>""")
        got = pg.evaluate(f"(\n{LAYOUT}\n)()")
        kinds = [x.split(":")[0] for x in got]
        assert set(kinds) == {"big", "even", "foot", "head", "lap", "odd", "over", "room", "row", "small", "split", "stack", "title", "touch", "come"}, got
        assert kinds.count("title") == 2 and any("Left behind: its ⓘ alone" in x for x in got) and kinds.count("come") == 1 and any("8 Nov 2027" in x for x in got), got
        assert kinds.count("even") == kinds.count("over") == 1 and kinds.count("stack") == 1 and any(x.startswith("stack: Too wide: G Clarke") for x in got), got
        assert kinds.count("foot") == 1 and any(x.startswith("foot: Short one") for x in got) and kinds.count("big") == 2 and kinds.count("odd") == 1, got
        assert not any("Fine here" in x for x in got) and any("Stuck and To this" in x for x in got if x.startswith("touch")), got
    finally:
        pg.close()


def test_a_charts_hover_is_on_the_bar_under_the_mouse_at_every_size(browser, site):
    """At 90% the chart library read the mouse 10% off (the size check, 3 December): the tooltip named the bar to the
    left. Now the mouse is read in the chart's own pixels: at each size the tooltip sits by the mouse."""
    live, _ = site
    for size in (90, 70, 100):
        live.request("/api/program", json.dumps({"action": "size", "size": size}).encode(), "application/json")
        pg, said = open_page(browser, site, "/players/S Gill")
        try:
            pg.wait_for_function(f"getComputedStyle(document.documentElement).zoom === '{size / 100}'".replace("'1.0'", "'1'"))
            box = pg.evaluate("""() => { const s = [...document.querySelectorAll('[data-chart]')].find(x => x.getBoundingClientRect().width > 300 && x.querySelector('svg path'));
                s.scrollIntoView({block: 'center'}); const r = s.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }""")
            pg.wait_for_timeout(300)
            box = pg.evaluate("""() => { const s = [...document.querySelectorAll('[data-chart]')].find(x => x.getBoundingClientRect().width > 300 && x.querySelector('svg path'));
                const r = s.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }""")
            x, y, w, h = box
            for fx in (0.35, 0.8):
                mx, my = x + w * fx, y + h * 0.5          # screen pixels, as the mouse moves
                pg.mouse.move(mx, my)
                pg.wait_for_timeout(400)
                tip = pg.evaluate("""() => { const t = [...document.querySelectorAll('[data-chart] div')].find(d => d.style.zIndex === '9999999' && getComputedStyle(d).display !== 'none' && d.innerText.trim());
                    if (!t) return null; const r = t.getBoundingClientRect(); return [r.left, r.right]; }""")
                assert tip, (size, fx, "no tooltip")
                # the tooltip opens beside the mouse (within its own width), never a tenth of the chart away
                assert tip[0] - 80 <= mx <= tip[1] + 80, (size, fx, mx, tip)
            assert said == []
        finally:
            pg.close()
    live.request("/api/program", json.dumps({"action": "size", "size": 90}).encode(), "application/json")


# words a tooltip must never be left with: a name missing either side of "&", nothing after a colon, the browser's
# words for a missing value (found by the deep check, 19 December: a partnership the scorecard can't name read " & : 21")
TIP_GAPS = re.compile(r"(^|[\s(])&\s*(:|$|\))|&\s{2,}|\bundefined\b|\bnull\b|\bNaN\b|^\s*:|:\s*$|\(\s*\)", re.M)


def chart_tooltips(pg, steps: int = 14) -> list[str]:
    """Every chart on the page swept with the mouse, left to right at three heights: what each tooltip said."""
    said: list[str] = []
    n = pg.evaluate("document.querySelectorAll('[data-chart]').length")
    for i in range(n):
        box = pg.evaluate("""(i) => { const s = document.querySelectorAll('[data-chart]')[i]; if (!s) return null;
            s.scrollIntoView({block: 'center'}); const r = s.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }""", i)
        if not box or box[2] < 60 or box[3] < 60:
            continue
        pg.wait_for_timeout(200)
        x, y, w, h = box
        for k in range(1, steps):
            for fy in (0.55, 0.8, 0.9):
                pg.mouse.move(x + w * k / steps, y + h * fy)
                pg.wait_for_timeout(40)
                tip = pg.evaluate("""() => { const t = [...document.querySelectorAll('[data-chart] div')].find(d => d.style.zIndex === '9999999'
                    && getComputedStyle(d).display !== 'none' && d.innerText.trim()); return t ? t.innerText : null; }""")
                if tip:
                    said.append(tip)
    return said


def test_every_charts_tooltips_read_whole(browser, site):
    """The whole kind: on a match page with partnerships the scorecard can't name, a player's page and a team's page,
    every chart's tooltips are swept with the mouse, and none reads with a gap: no "&" with a name missing, no colon
    with nothing after it, never "undefined", "null" or "NaN"."""
    live, _ = site
    c = live.app.state.site.career()
    m = c.matches.set_index("source")
    mid = m.loc["30_jan_2026-krc_v_kar_fc_league.txt"].match_id
    from ccstats import partnerships as PS
    st = PS.stands(c, [mid])
    assert (~st.known).sum() >= 2          # (the match has stands the card can't name for certain: "≈" most likely, "X with...")
    seen, bad, unnamed = 0, [], 0
    for path, tabs in ((f"/matches/{mid}", ("Summary", "Scorecard", "Wicket by wicket")), ("/players/S Gill", ("",)),
                       ("/teams/India?section=Tests", ("",))):
        pg, said = open_page(browser, site, path)
        try:
            for tab in tabs:
                if tab:
                    pg.get_by_role("button", name=tab, exact=True).first.click()
                    pg.wait_for_selector("body[data-ready='1']")
                    pg.wait_for_timeout(500)
                # (and the hovers of the charts drawn by the site itself: the partnerships, the skyline... 22 December)
                tips = chart_tooltips(pg) + pg.evaluate("[...document.querySelectorAll('[data-chart] svg title')].map(x => x.textContent.trim())")
                seen += len(tips)
                bad += [(path, tab, t[:120]) for t in tips if TIP_GAPS.search(t)]
                unnamed += sum("for the" in t and ("≈" in t or " with " in t or "can't tell who" in t) for t in tips)
            assert said == [], (path, said)
        finally:
            pg.close()
    assert seen >= 20 and not bad, (seen, bad[:8])
    assert unnamed >= 2, "the match page's stands the card can't name were never hovered"


def test_the_add_matches_calendar_opens_on_the_month_picked(browser, site):
    """Your answers of 12 December: pick the month and year, and each match's calendar opens on that month (it can go
    one month on, never before); each later match opens after the one before it, its earlier days not pickable."""
    pg, said = open_page(browser, site, "/fixtures?tab=Add matches")
    try:
        form = pg.locator(".t", has=pg.locator(".droplab", has_text="What are you adding?")).last

        def pick(label, text):
            form.locator(".drop", has=pg.locator(".droplab", has_text=label)).locator(".dropbtn").click()
            form.locator(f".dropmenu[aria-label='{label}'] .droprow button", has_text=text).first.click()
        pick("How many matches", "3")
        pick("Month", "November")
        form.locator(".drop", has=pg.locator(".droplab", has_text="Year")).locator(".dropbtn").click()
        years = form.locator(".dropmenu[aria-label='Year'] .droprow button")
        y = years.nth(2).text_content().strip()
        years.nth(2).click()
        form.locator("label.tick", has_text="I know the dates").click()
        first = form.locator(".dp").nth(0)
        first.locator(".dp-btn").click()
        pop = first.locator(".dp-pop")
        assert pop.locator(".dp-h b").text_content() == f"November {y}"
        assert pop.locator("[aria-label='Month before']").is_disabled()       # never before the month picked
        pop.locator(".dp-d", has_text="20").first.click()
        assert first.locator(".dp-btn").text_content().startswith(f"20 Nov {y}")
        second = form.locator(".dp").nth(1)
        second.locator(".dp-btn").click()
        pop = second.locator(".dp-pop")
        assert pop.locator(".dp-h b").text_content() == f"November {y}"     # opens after the match before it
        assert pop.locator(f"[aria-label='20 Nov {y}']").is_disabled()
        assert not pop.locator(f"[aria-label='21 Nov {y}']").is_disabled()
        pop.locator("[aria-label='Month after']").click()
        assert pop.locator(".dp-h b").text_content() == f"December {y}"
        assert pop.locator("[aria-label='Month after']").is_disabled()        # one month on, no further
        pop.locator(".dp-d", has_text="3").first.click()
        assert "Adds:" in form.text_content() and said == [], said
        assert fit_problems(pg) == []
    finally:
        pg.close()


def _features(pg):
    """Every feature listed on Settings → All features: (name, where it opens)."""
    return pg.evaluate("[...document.querySelectorAll('.featrow')].map(b => [b.querySelector('b').textContent, b.dataset.to])")


def test_all_features_lists_every_page_and_tab_and_each_opens_there(browser, site):
    """Your answers of 12 December: Settings → All features lists every feature with what it's for and where it is,
    and clicking one opens it. Every tab each page has is in the list, and every entry opens its own page and tab."""
    from urllib.parse import urlsplit, parse_qs
    live, _ = site
    pg, said = open_page(browser, site, "/settings?tab=All features")
    try:
        feats = _features(pg)
        assert said == [] and len(feats) > 100 and fit_problems(pg) == []
        opens = []
        for name, to in feats:
            if not to:
                continue
            u = urlsplit(to)
            opens.append((name, to, u.path, (parse_qs(u.query).get("tab") or [None])[0]))
        team = live.json("/api/career")["my_teams"][0]
        pages = {"/api/team": f"/teams/{team}", "/api/fixtures": "/fixtures", "/api/honours": "/seasons/honours", "/api/hall": "/leaders/hall",
                 "/api/rankings": "/leaders/rankings", "/api/insights": "/insights", "/api/analytics": "/insights/analytics",
                 "/api/competition": "/seasons", "/api/season": "/seasons/season", "/api/planner": "/teams/planner",
                 "/api/settings": "/settings", "/api/datacheck": "/settings/data-check", "/api/stories": "/players/stories",
                 "/api/preview": "/teams/preview"}
        for api, path in pages.items():
            d = live.json(api)
            tabs = d.get("tabs") or next(v["tabs"] for v in d.values() if isinstance(v, dict) and "tabs" in v)
            for i, t in enumerate(tabs):
                ok = any(p == path and (tab == t or (i == 0 and tab is None)) for _, _, p, tab in opens)
                assert ok, f"{path} tab {t!r} isn't in All features"
        for route in ("/", "/inbox", "/players", "/players/compare", "/matches", "/teams/vs", "/teams/rivalries", "/teams/leaders",
                      "/seasons/review", "/seasons/marks", "/leaders", "/leaders/records"):
            assert any(p == route for _, _, p, _ in opens), f"{route} isn't in All features"
        # each one opens there: its page, with its tab picked, and nothing wrong
        from urllib.parse import unquote
        for name, to, path, tab in opens:
            pg.goto(live.url(unquote(to)), wait_until="networkidle")      # (live.url encodes the address itself)
            pg.wait_for_selector("body[data-ready='1']", timeout=60000)
            if tab:
                on = pg.evaluate("[...document.querySelectorAll('.itabs button.on')].map(b => b.textContent.trim())")
                # (About them is labelled with the opponent's name: "About West Indies")
                assert any(o.startswith(tab) or (tab == "About them" and o.startswith("About ")) for o in on), (name, to, on)
            assert "not found" not in pg.locator("main").inner_text()[:300].lower(), (name, to)
        assert said == [], said
    finally:
        pg.close()


def test_the_feature_search_understands_other_words_and_mistakes(browser, site):
    """Your answers of 12 December: the search is built in and understands spelling mistakes, other words for the same
    thing and phrases, and suggests the closest when nothing matches; the search at the top finds features too."""
    pg, said = open_page(browser, site, "/settings?tab=All features")
    try:
        def top(q, n=3):
            pg.fill(".featsearch", q)
            pg.wait_for_timeout(100)
            return pg.evaluate("[...document.querySelectorAll('.feathits .featrow b')].map(e => e.textContent)")[:n]
        assert top("trophys", 1) == ["Honours · Trophy cabinets"]                       # a spelling mistake
        assert "Honours · Trophy cabinets" in top("cups", 2)                            # another word for it
        assert top("start again", 1) == ["Settings · Careers"]                          # a phrase
        assert top("dark mode", 1) == ["Settings · Colours"]
        assert top("elo", 1) == ["Rankings · Team ratings"]
        assert top("calender", 2)[0] in ("Season · Calendar", "Fixtures · Calendar")
        assert top("deleet career", 1) == ["Settings · Careers"]
        assert top("who to bring in", 2)[-1] == "Scouting" or "Scouting" in top("scouting", 1)
        assert top("how to win the toss", 1) == ["Analytics · Bat or bowl first?"]
        assert "Planner · Partnerships" in top("partnrships", 3)
        assert top("zzqxv") == [] and "Nothing like" in pg.locator(".feathits").inner_text()
        # odd things typed never break it, and every search is instant (each, typed in full, under a tenth of a second)
        for junk in ["   ", "!!!", "x" * 500, "🏏🏆", "'; drop table", "1234567890", "the the the", "a b c d e f g h i j k l m n o p",
                     "trophy " * 60, "ÄÖÜ éèê"]:
            took = pg.evaluate("""(q) => { const box = document.querySelector('.featsearch');
              const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
              const t = performance.now(); set.call(box, q); box.dispatchEvent(new Event('input', { bubbles: true }));
              return performance.now() - t; }""", junk)
            assert took < 100, (junk[:20], took)
        assert pg.locator(".t", has_text="All features").count() >= 1
        pg.fill(".featsearch", "trophys")
        pg.keyboard.press("Enter")                                                       # Enter opens the first
        pg.wait_for_selector("body[data-ready='1']")
        assert "/seasons/honours" in pg.url and "Trophy" in pg.url.replace("%20", " ")
        # the search at the top finds features as well as players and teams
        pg.keyboard.press("Control+k")
        pg.fill(".finder input", "trophies")
        pg.wait_for_timeout(150)
        assert pg.locator(".finder li .kind", has_text="Feature").count() >= 1
        pg.fill(".finder input", "Gil")
        assert pg.locator(".finder li .what", has_text="S Gill").count() == 1             # players as before
        pg.fill(".finder input", "Shubmn Gil")                                           # a name spelt wrong: the closest
        pg.wait_for_timeout(150)
        assert "Closest" in pg.locator(".finder").inner_text()
        assert said == [], said
    finally:
        pg.close()


def test_going_from_player_to_player_never_copies_a_box(browser, site):
    """Found 14 December (the owner's photo: "it keeps on repeating, endless"): three boxes on the Batting and Bowling
    tabs shared one name, so every time the formats behind the page changed (going from one player to another, or
    another format) React left copies of two of them behind: the page grew without end and jumped while scrolling.
    Going back and forth many times, every box is on the page once."""
    import collections
    live, _ = site
    c = live.app.state.site.career()
    b = c.batting.merge(c.matches[["match_id", "section"]], on="match_id")
    two = b[b.section.isin(["Tests", "ODIs"])].groupby("player").section.nunique()
    p = two[two == 2].index[0]
    q = b[b.section == "T20Is"].player.iloc[0]
    pg, said = open_page(browser, site, f"/players/{p}?view=batting&section=Tests")
    try:
        stops = [(p, "Tests"), (p, "ODIs"), (q, ""), (p, "Tests"), (q, ""), (p, "ODIs")] * 2
        for view in ("batting", "bowling"):
            for who, sec in stops:
                to = f"/players/{who}?view={view}" + (f"&section={sec}" if sec else "")
                pg.evaluate("(u) => { history.pushState({}, '', u); dispatchEvent(new PopStateEvent('popstate')); }", to)
                pg.wait_for_function("document.querySelectorAll('.t .tt').length > 5 && document.body.dataset.ready === '1'", timeout=60000)
                pg.wait_for_timeout(200)
                titles = pg.evaluate("[...document.querySelectorAll('.t .tt')].map(e => e.textContent.replace('ⓘ', '').trim())")
                twice = {t: n for t, n in collections.Counter(titles).items() if n > 1}
                assert twice == {}, (to, twice)
        assert said == [], said
    finally:
        pg.close()


QUIET_ASKS = ("/api/warmup", "/api/problems", "/api/events", "/api/health", "/api/program")


def test_every_kind_of_page_back_and_forth_shows_every_box_once(browser, site):
    """The whole kind of bug behind the endless player page (15 December, "avoid the same kind of error again"), on
    every kind of page: going back and forth between pages of the same kind (another team, player, match, competition,
    tab) shows every box once and the same boxes as the page opened fresh."""
    import collections
    live, _ = site
    c = live.app.state.site.career()
    m = c.matches
    players = list(c.batting.groupby("player").match_id.nunique().sort_values(ascending=False).index[:2])
    teams = list(m.home.value_counts().index[:3])
    mids = list(m.sort_values("date").match_id.iloc[[-1, 0]])
    secs = list(m.section.value_counts().index[:2])
    fams = {
        "player": [f"/players/{p}?view={v}" for p in players for v in ("", "batting", "bowling")],
        "team": [f"/teams/{t}?section={s}" for t in teams[:2] for s in secs],
        "match": [f"/matches/{x}" + v for x in mids for v in ("", "?view=scorecard")],
        "stat": [f"/leaders?section={s}" for s in secs],
        "records": [f"/leaders/records?section={s}" for s in secs],
        "competition": [f"/seasons?event={e}" for e in list(m.event.value_counts().index[:2])],
        "vs": [f"/teams/vs?a={teams[0]}&b={teams[1]}", f"/teams/vs?a={teams[1]}&b={teams[2]}"],
        "preview": [f"/teams/preview?opp={t}" for t in teams[1:]],
        "honours": ["/seasons/honours", "/seasons/honours?tab=Trophy cabinets"],
        "rankings": ["/leaders/rankings", "/leaders/rankings?tab=Team ratings"],
        "marks": ["/seasons/marks", f"/seasons/marks?group=All"],
        "myteam": ["/", "/?view=scouting"],
    }
    titles = "[...document.querySelectorAll('.t .tt')].map(e => e.textContent.replace('ⓘ','').trim())"

    def ready(pg):
        pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
        pg.wait_for_timeout(300)
    bad = []
    pg, said = open_page(browser, site, "/")
    try:
        fresh = {}
        for fam, urls in fams.items():
            for u in urls:
                pg.goto(live.url(u), wait_until="networkidle"); ready(pg)
                fresh[u] = collections.Counter(pg.evaluate(titles))
            pg.goto(live.url(urls[0]), wait_until="networkidle"); ready(pg)
            for u in (urls * 2)[1:]:
                pg.evaluate("(x) => { history.pushState({}, '', x); dispatchEvent(new PopStateEvent('popstate')); }", u)
                ready(pg)
                got = collections.Counter(pg.evaluate(titles))
                if got != fresh[u]:
                    bad.append((fam, u, dict((got - fresh[u]) + (fresh[u] - got))))
        assert said == [], said
    finally:
        pg.close()
    assert bad == [], bad


@pytest.mark.weekly
def test_every_page_left_open_stops_asking_and_scrolls_without_jumping(browser, site):
    """The rest of that kind, on every page (the weekly run and before each version, so a normal run stays fast): a page
    left open once it's whole asks the server nothing more (news and getting-ready lines aside), and scrolling down
    never jumps back up."""
    import collections
    from urllib.parse import urlsplit
    live, _ = site

    def ready(pg):
        pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
        pg.wait_for_timeout(300)
    bad = []
    for u in PAGES:
        pg = browser.new_page(viewport={"width": 1440, "height": 900})
        asked: list[str] = []
        pg.on("request", lambda r: asked.append(urlsplit(r.url).path) if "/api/" in r.url else None)
        try:
            pg.goto(live.url(u), wait_until="networkidle"); ready(pg)
            asked.clear()
            pg.wait_for_timeout(3000)
            more = [a for a in asked if not a.startswith(QUIET_ASKS)]
            if more:
                bad.append(("asks again", u, collections.Counter(more).most_common(3)))
            last = 0
            for _ in range(8):
                pg.mouse.wheel(0, 500)
                pg.wait_for_timeout(100)
                y = pg.evaluate("window.scrollY")
                if y < last - 40:
                    bad.append(("jumps", u, y, last))
                last = y
        finally:
            pg.close()
    assert bad == [], bad


def test_leaving_a_page_still_filling_in_never_holds_up_the_next(browser, tmp_path):
    """Found 16 December: a page counted as whole only when nothing anywhere was still filling in, the pages already
    left included, which are never asked again once closed: after leaving a page part-way, every later page waited
    for ever (and was never fitted). On a site just started (everything still being worked out), leave each page at
    once for the next: each next page is whole within a minute."""
    store, _, _ = make_pc(tmp_path, team="India", files=[f for f in FIXTURES if f not in LATEST])
    live = Live(create_app(store, web=WEB, watch_every=0))
    try:
        pg = browser.new_page(viewport={"width": 1440, "height": 900})
        try:
            pg.goto(live.url("/"))
            left = 0
            for u in ["/leaders/records", "/teams/preview", "/inbox", "/seasons/marks", "/players", "/"]:
                # left once part of it is on screen but some of it is still being worked out
                try:
                    pg.wait_for_function("document.querySelectorAll('.t').length > 0 && document.body.dataset.ready !== '1'"
                                         " && (window.fetchingNow?.() ?? 0) > 0", timeout=8000, polling=50)
                    left += 1
                except Exception:  # noqa: BLE001 - (this one was whole at once)
                    pass
                pg.evaluate("(x) => { history.pushState({}, '', x); dispatchEvent(new PopStateEvent('popstate')); }", u)
            assert left >= 1, "no page was left part-way: the test didn't test anything"
            pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
            for u in ["/leaders", "/teams/preview?tab=About them", "/players"]:
                pg.evaluate("(x) => { history.pushState({}, '', x); dispatchEvent(new PopStateEvent('popstate')); }", u)
                pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
        finally:
            pg.close()
    finally:
        live.stop()


@pytest.mark.weekly
def test_every_competitions_team_pages_fit(browser, site):
    """16 December, from the deep check on the owner's save: a long competition name ("CSA One-Day D1") ran over its
    neighbours in Runs of results, and a long name or many sides elsewhere. The whole kind: for every competition, the
    team with most games there, every tab of its team page, light and night: nothing spills, nothing out of line."""
    live, _ = site
    c = live.app.state.site.career()
    m = c.matches
    tabs = ["Overview", "How they win", "Opponents and stages", "Season", "Series and Tests", "Squad", "Results",
            "Then and now", "Eras"]
    bad = []
    for sec in m.section.unique():
        here = m[m.section == sec]
        team = pd.concat([here.home, here.away]).value_counts().index[0]
        for i, tab in enumerate(tabs):
            u = f"/teams/{team}?section={sec}&tab={tab}" + ("&nation=none" if i % 2 else "")
            pg, said = open_page(browser, site, u, width=1440)
            try:
                f, a = fit_problems(pg), pg.evaluate(f"(\n{ALIGN}\n)()") + pg.evaluate(f"(\n{LAYOUT}\n)()")
                if f or a or said:
                    bad.append((u, f[:2], a[:2], said[:2]))
            finally:
                pg.close()
    assert bad == [], bad


REDRAWS_HOOK = """(() => {
  // React's own devtools hook: after each change it hands over the tree; count the parts that were drawn again
  window.__redraws = [];
  // (as React's own devtools tell a redrawn part: a part React went into this time, whose children it didn't simply
  // keep, that did its work; a part it skipped keeps its old marks, so its children aren't looked at)
  const walk = (f) => { let all = 0, drawn = 0; const st = [[f, true]]; while (st.length) { const [x, entered] = st.pop(); if (!x) continue; all++;
    const into = entered && !(x.alternate && x.child === x.alternate.child);
    if (entered && x.alternate && (x.flags & 1)) drawn++;
    if (x.child) st.push([x.child, into]); if (x.sibling) st.push([x.sibling, entered]); } return [all, drawn]; };
  window.__REACT_DEVTOOLS_GLOBAL_HOOK__ = { supportsFiber: true, renderers: new Map(), inject() { return 1; },
    onCommitFiberRoot(id, root) { try { window.__redraws.push(walk(root.current)); } catch (e) {} },
    onCommitFiberUnmount() {}, onPostCommitFiberRoot() {}, checkDCE() {}, onScheduleFiberRoot() {} };
})()"""


def test_a_page_left_open_never_redraws_itself_in_full(browser, site):
    """15 December: every progress-bar step (every 2 seconds while the site gets ready) gave the settings every page
    reads a new copy, so every page was drawn again in full and dropped frames while scrolling. The whole kind: on the
    heaviest pages, left open for 7 seconds (the bar, the news and the Inbox count asking meanwhile), no change draws
    more than a small part of the page again."""
    live, _ = site
    c = live.app.state.site.career()
    bat = c.batting.groupby("player").runs.sum().sort_values(ascending=False).index[0]
    team = c.matches.home.value_counts().index[0]
    bad = []
    for u in ["/", f"/players/{bat}?view=batting", f"/teams/{team}", "/leaders/records", "/teams/preview"]:
        pg = browser.new_page(viewport={"width": 1600, "height": 900})
        try:
            pg.add_init_script(REDRAWS_HOOK)
            pg.goto(live.url(u), wait_until="networkidle")
            pg.wait_for_selector("body[data-ready='1']", timeout=60000)
            pg.wait_for_timeout(1500)
            pg.evaluate("window.__redraws = []")
            pg.wait_for_timeout(7000)
            r = pg.evaluate("window.__redraws")
            worst = max((d / a for a, d in r if a), default=0)
            if worst > 0.05:     # (fixed: the menu alone, 1-2%; before the fix 16-22% at every step)
                bad.append((u, r[:5]))
        finally:
            pg.close()
    assert bad == [], bad


FRAMES_JS = """async () => {
  const frames = []; let last = performance.now(); let run = true;
  const tick = (t) => { frames.push(t - last); last = t; if (run) requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
  const h = document.documentElement.scrollHeight;
  for (let y = 0; y < Math.min(h, 12000); y += 120) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 16)); }
  for (let y = Math.min(h, 12000); y > 0; y -= 240) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 16)); }
  run = false; await new Promise(r => setTimeout(r, 50));
  frames.shift();
  return { n: frames.length, slow: frames.filter(f => f > 17.5).length, stutter: frames.filter(f => f > 34).length };
}"""


@pytest.mark.weekly
def test_the_heaviest_pages_scroll_at_60_frames_a_second(browser, site):
    """15 December, the owner ("all site should be smooth like 60/120 fps"): the heaviest pages scrolled down and up
    with every frame timed, on a PC slowed to half this one's speed: no frame takes twice a 60-a-second frame (a
    visible stutter) and nearly all take one. (Measured on the owner's save slice at a quarter speed on 15 December:
    no frame over 16.7 ms on any of them.)"""
    live, _ = site
    c = live.app.state.site.career()
    bat = c.batting.groupby("player").runs.sum().sort_values(ascending=False).index[0]
    bowl = c.bowling.groupby("player").wickets.sum().sort_values(ascending=False).index[0]
    team = c.matches.home.value_counts().index[0]
    bad = []
    for u in ["/", f"/players/{bat}?view=batting", f"/players/{bowl}?view=bowling", f"/players/{bat}?view=story",
              f"/teams/{team}", "/leaders/records", "/teams/preview", "/settings?tab=All features", "/seasons/marks"]:
        pg = browser.new_page(viewport={"width": 1600, "height": 900})
        try:
            pg.goto(live.url(u), wait_until="networkidle")
            pg.wait_for_selector("body[data-ready='1']", timeout=60000)
            pg.wait_for_timeout(500)
            cdp = pg.context.new_cdp_session(pg)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 2})
            r = pg.evaluate(FRAMES_JS)
            if r["stutter"] or r["slow"] > max(2, r["n"] // 20):
                bad.append((u, r))
        finally:
            pg.close()
    assert bad == [], bad


@pytest.fixture(scope="module")
def dev_site(tmp_path_factory):
    """The site built in development mode (React's own checks on, the ones a normal build leaves out), on the test
    career; skipped where the site can't be built (no npm)."""
    import shutil, subprocess, os
    npm = shutil.which("npm")
    if not npm or not (WEB.parent / "node_modules").is_dir():
        pytest.skip("the site can't be built here (no npm or no web/node_modules)")
    out = tmp_path_factory.mktemp("devdist")
    env = dict(os.environ, NODE_ENV="development")
    r = subprocess.run([npm, "exec", "--", "vite", "build", "--mode", "development", "--minify", "false", "--outDir", str(out)],
                       cwd=WEB.parent, env=env, capture_output=True, text=True, timeout=600, shell=os.name == "nt")
    assert r.returncode == 0, r.stderr[-2000:]
    store, folder, _ = make_pc(tmp_path_factory.mktemp("devpc"), team="India", files=[f for f in FIXTURES if f not in LATEST])
    s = Live(create_app(store, web=out, watch_every=0))
    yield s, folder
    s.stop()


def test_no_page_has_boxes_sharing_a_name(browser, dev_site):
    """The kind of error behind the endless player page (15 December): boxes side by side sharing a name (React's
    key) are copied or dropped on a redraw. React itself says so in a development build: every page and every tab,
    and going from player to player and format to format, without one such warning."""
    live, _ = dev_site
    c = live.app.state.site.career()
    b = c.batting.merge(c.matches[["match_id", "section"]], on="match_id")
    two = b[b.section.isin(["Tests", "ODIs"])].groupby("player").section.nunique()
    p = two[two == 2].index[0]
    warned: dict = {}
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    here = [""]
    pg.on("console", lambda m: warned.setdefault(m.text.split("\n")[0][:140], set()).add(here[0])
          if ("same key" in m.text or "unique \"key\"" in m.text) else None)
    try:
        for path in PAGES:
            here[0] = path
            pg.goto(live.url(path), wait_until="networkidle")
            pg.wait_for_selector("body[data-ready='1']", timeout=60000)
        for view in ("batting", "bowling", "story", ""):
            for sec in ("Tests", "ODIs", "Tests"):
                here[0] = f"/players/{p}?view={view}&section={sec}"
                pg.evaluate("(u) => { history.pushState({}, '', u); dispatchEvent(new PopStateEvent('popstate')); }", here[0])
                pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
                pg.wait_for_timeout(300)
    finally:
        pg.close()
    assert warned == {}, {k: sorted(v)[:4] for k, v in warned.items()}


def test_the_strip_of_results_is_fitted_again_when_a_match_comes_in(browser, tmp_path):
    """25 December (deep checks 34, 36): on a page left open the new result was put in front, the ones hidden for want of room stayed hidden, and the last was shown cut in half at the edge.
    Whatever a page shows is fitted again when it changes."""
    theirs = sorted((f for f in FIXTURES if "India" in f.read_text(encoding="utf-8", errors="replace").splitlines()[1].split(" v ")), key=by_date)[-2:]
    store, folder, _ = make_pc(tmp_path, team="India", files=[f for f in FIXTURES if f not in theirs])
    live = Live(create_app(store, web=WEB, watch_every=0.5))
    pg = browser.new_page(viewport={"width": 1100, "height": 900})
    look = """() => { const t = document.querySelector('.ticker'), edge = t.getBoundingClientRect().right; return [...t.querySelectorAll('.tk')].map((k) => { const r = k.getBoundingClientRect(); return r.width ? r.right <= edge : null; }); }"""
    try:
        pg.goto(live.url("/"))
        pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
        was, first = pg.evaluate(look), pg.inner_text(".ticker .tk")
        n = was.index(None)
        assert n and was == [True] * n + [None] * (len(was) - n)
        for f in theirs:
            shutil.copy(f, folder / f.name)
        pg.wait_for_function("(first) => { const t = document.querySelector('.ticker .tk'); return t && t.innerText !== first; }", arg=first, timeout=60000)
        pg.wait_for_timeout(800)
        now = pg.evaluate(look)
        n = now.index(None)
        assert n and now == [True] * n + [None] * (len(now) - n), now
    finally:
        pg.close()
        live.stop()


@pytest.fixture(scope="module")
def made_site(tmp_path_factory):
    """A made-up career of one season (tests/longcareer.py): enough players for the charts that need many."""
    import longcareer as LC
    folder = tmp_path_factory.mktemp("made")
    files = [folder / n for n, _ in LC.generate(seasons=1)]
    for f, (_, text) in zip(files, LC.generate(seasons=1), strict=True):
        f.write_text(text, encoding="utf-8", newline="\r\n")
    store, there, _ = make_pc(tmp_path_factory.mktemp("made-pc"), team="India", files=files)
    live = Live(create_app(store, web=WEB, watch_every=0))
    yield live, there
    live.stop()


@pytest.mark.parametrize("width, size", [(1366, 80), (1920, 100), (1100, 70)])
def test_a_charts_dots_names_and_numbers_keep_off_each_other(browser, made_site, width, size):
    """29 December (the owner's two screenshots): the best bowlers' dots stood on "The match-winners", the outermost ones were cut in half, a name was drawn tiny because the page had been
    fitted while the chart was at a guessed width, and a season's average lay on its own dot."""
    live, _ = made_site
    live.request("/api/program", json.dumps({"action": "size", "size": size}).encode(), "application/json")
    best = live.json("/api/names")["names"][0]
    try:
        for path in ("/insights/analytics?tab=Style maps&section=Indian Premier League", "/insights/analytics?tab=Style maps&section=Tests", f"/players/{best}?tab=Batting", "/fixtures?tab=Series"):
            pg, said = open_page(browser, made_site, path, width=width)
            try:
                assert said == [], (path, said)
                assert fit_problems(pg) == [], (path, width, fit_problems(pg))
                got = pg.evaluate("""() => { const out = [];
                  for (const f of document.querySelectorAll(".fam")) { const svg = f.querySelector("svg").getBoundingClientRect(), px = new Set([...f.querySelectorAll(".fam-n .pn")].map((n) => getComputedStyle(n).fontSize));
                    for (const c of f.querySelectorAll("circle")) { const b = c.getBoundingClientRect(); if (b.left < svg.left - .5 || b.right > svg.right + .5 || b.top < svg.top - .5 || b.bottom > svg.bottom + .5) out.push("a dot cut at the edge"); }
                    out.push(px.size === 1 ? "names" : [...px].join(" ")); }
                  return out; }""")
                assert got == (["names", "names"] if "Style maps" in path else []), (path, got)
            finally:
                pg.close()
    finally:
        live.request("/api/program", json.dumps({"action": "size", "size": 100}).encode(), "application/json")


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="how letters are rounded is set here for Linux")
def test_letters_drawn_wider_than_they_were_measured_stay_in_their_place(browser, site, tmp_path):
    """25 December (deep check 74): another computer's browser rounds each letter to whole pixels, so words come out up to 5% wider than they were measured: the longest name on a chart's
    axis lost its first letter at the edge, and tables were left a few pixels over their box. The same is set here (hinted letters) and the pages looked at."""
    conf = tmp_path / "fonts.conf"
    conf.write_text("""<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include>"""
                    + "".join(f"""<match target="{t}"><edit name="hinting" mode="assign"><bool>true</bool></edit><edit name="hintstyle" mode="assign"><const>hintmedium</const></edit></match>""" for t in ("pattern", "font"))
                    + "</fontconfig>", encoding="utf-8")
    live, _ = site
    c = live.app.state.site.career()
    who = c.bowling.groupby("player").match_id.nunique().idxmax()
    bad = []
    b = browser.browser_type.launch(**({"executable_path": CHROME} if CHROME else {}), env={**os.environ, "FONTCONFIG_FILE": str(conf)})
    pg = b.new_page()
    pg.set_content("<span style='font: 14.5px sans-serif; zoom: .94'>Their side bowled first and more</span>")
    wide = pg.evaluate("[document.querySelector('span').getBoundingClientRect().width / .94, (() => { const c = document.createElement('canvas').getContext('2d'); c.font = '14.5px sans-serif'; return c.measureText('Their side bowled first and more').width; })()]")
    for w in (1080, 1280, 1500):
        pg.set_viewport_size({"width": w, "height": 900})
        for u in (f"/players/{who}?view=bowling", f"/players/{who}?view=batting", "/leaders", "/leaders/hall?tab=Batting duos", "/teams?team=India", "/seasons", "/insights"):
            pg.goto(live.url(u))
            pg.wait_for_selector("body[data-ready='1']", timeout=60000)
            bad += [f"{w} {u}: {x}" for x in pg.evaluate(FIT) if x["type"] == "edge" and "chart label" in x["what"]] + [f"{w} {u}: {x}" for x in pg.evaluate(LAYOUT) if x.startswith("over")]
    b.close()
    if wide[0] < wide[1] * 1.02:
        pytest.skip("this browser draws its letters as it measures them, whatever it's told")
    assert not bad, "\n".join(bad[:12])


def test_a_name_told_apart_by_its_side_opens_its_own_page(browser, tmp_path):
    """29 December: in a sentence "F Miller (Mumbai)" opened the other F Miller, the one who keeps the plain name. The whole kind: every name on the pages that name one of them."""
    from ccstats.loader import Career
    store, folder, _ = make_pc(tmp_path, team="India", files=[])
    text = (Path(__file__).parent / "fixtures" / "10_jul_2026-wrc_v_glc_blast_-_s.txt").read_text(encoding="utf-8")
    first = Career.build("One", [("a.txt", text.encode())])
    ours = first.batting[first.batting.team == "Worcestershire"].player.iloc[1]          # (said first in the openers' pair)
    theirs = [p for p in first.batting[first.batting.team == "Gloucestershire"].player]
    for d in (10, 11, 12):          # (Worcestershire's opener has a namesake at Essex, on other days)
        (folder / f"w{d}.txt").write_text(text.replace("10 Jul 2026", f"{d} Jul 2026"), encoding="utf-8")
        t = text.replace("10 Jul 2026", f"{d + 5} Jul 2026").replace("Worcestershire", "Essex").replace("Gloucestershire", "Kent")
        for p in [q for q in first.batting[first.batting.team == "Worcestershire"].player if q != ours] + theirs:
            t = t.replace(p, "Z" + p[1:])
        (folder / f"e{d}.txt").write_text(t, encoding="utf-8")
    live = Live(create_app(store, web=WEB, watch_every=0.5))
    pg = browser.new_page(viewport={"width": 1440, "height": 900})
    try:
        pg.goto(live.url("/"))
        pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
        names = [n for n in live.json("/api/names")["names"] if n.startswith(ours)]
        assert len(names) == 2 and ours in names, names
        other = next(n for n in names if n != ours)
        seen, pairs, side = 0, 0, other[len(ours):]
        for u in ("/teams/Worcestershire?section=T20 Blast&tab=Results", "/teams/Essex?section=T20 Blast&tab=Results", "/leaders/records?section=T20 Blast", "/matches", "/players/stories?section=T20 Blast"):
            pg.goto(live.url(u))
            pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
            for who, after in pg.evaluate("""() => [...document.querySelectorAll('main [data-player]')].map((e) => [e.getAttribute('data-player'), (e.nextSibling?.nodeType === 3 ? e.nextSibling.data : '')])"""):
                assert not (who == ours and after.startswith(" (") and other.startswith(ours + after[:4])), (u, who, after)
                seen += who == other
            # (30 December: a pair says its side once, "D Bavuma & F Mire (Essex)": its first name opened the other D Bavuma)
            for who, first, rest in pg.evaluate("""() => [...document.querySelectorAll('main [data-player]')].map((e) => [e.getAttribute('data-player'), e.textContent, (() => { const r = document.createRange(); r.setStartAfter(e); r.setEndAfter(e.parentElement.lastChild); return r.toString(); })()])"""):
                if first == ours and re.match(r" & [^()]+" + re.escape(side), rest):
                    assert who == other, (u, who, first, rest)
                    pairs += 1
        assert seen and pairs, ("the one told apart is on none of them", seen, pairs)
    finally:
        pg.close()
        live.stop()


def test_ten_pages_open_at_once_and_all_of_them_hear_the_news(browser, tmp_path):
    """25 December (deep check 34): every open page kept a connection of its own for the news, and a browser gives one site six: with six pages open the seventh never opened, and none of
    the six could ask for anything any more. At most three keep one now, and tell the others."""
    store, folder, _ = make_pc(tmp_path, team="India", files=[f for f in FIXTURES if f not in LATEST][:20])
    app = create_app(store, web=WEB, watch_every=0.5)
    live = Live(app)
    ctx, whole = browser.new_context(viewport={"width": 1440, "height": 900}), "document.body.dataset.ready === '1'"
    words = "document.querySelector('main').innerText"
    try:
        tabs = []
        for u in ("/", "/matches", "/players", "/teams", "/seasons", "/fixtures", "/leaders", "/insights", "/settings", "/inbox"):
            pg = ctx.new_page()
            pg.goto(live.url(u), timeout=30000)
            pg.wait_for_function(whole, timeout=60000)
            tabs.append((u, pg))
        assert 1 <= app.state.windows() <= 3
        shutil.copy(LATEST[0], folder / LATEST[0].name)
        for u, pg in tabs:                                   # every one is told, and says what a page just opened says
            pg.wait_for_selector(".toast:has-text('New matches')", timeout=30000)
        fresh = ctx.new_page()
        for u, pg in tabs:
            if u in ("/settings", "/inbox"):                 # (how long ago it was, and what has been read)
                continue
            for _ in range(40):
                fresh.goto(live.url(u))
                fresh.wait_for_function(whole, timeout=60000)
                pg.wait_for_function(whole, timeout=60000)
                if pg.evaluate(words) == fresh.evaluate(words):
                    break
                pg.wait_for_timeout(500)
            assert pg.evaluate(words) == fresh.evaluate(words), u
        # the first page closed (it had a place of its own): the others still hear
        tabs.pop(0)[1].close()
        fresh.close()
        tabs[0][1].wait_for_timeout(500)
        assert 1 <= app.state.windows() <= 3
        # and the program closed and opened again, with a match it didn't have: all nine know, those without a place too
        live.stop()
        clock = "document.querySelector('.clock').innerText"
        was = {u: pg.evaluate(clock) for u, pg in tabs}
        shutil.copy(LATEST[1], folder / LATEST[1].name)
        live = Live(create_app(store, web=WEB, watch_every=0.5), port=live.port)
        for u, pg in tabs:
            pg.wait_for_function(f"(was) => {clock} !== was", arg=was[u], timeout=60000)
    finally:
        ctx.close()
        live.stop()


def test_the_program_closed_and_opened_again_under_open_pages(browser, tmp_path):
    """25 December (deep check 36): a page left open while the program was closed went on with the numbers it had, though new matches had come in meanwhile; one opened while it was away said
    "TypeError: Failed to fetch" and stayed that way. Now it says so in words, and every page carries on by itself."""
    store, folder, _ = make_pc(tmp_path, team="India", files=[f for f in FIXTURES if f not in LATEST][:25])
    live = Live(create_app(store, web=WEB, watch_every=0.5))
    ctx, whole = browser.new_context(viewport={"width": 1440, "height": 900}), "document.body.dataset.ready === '1'"
    words = lambda pg: pg.evaluate("document.querySelector('main').innerText")        # noqa: E731
    try:
        stays, goes = ctx.new_page(), ctx.new_page()
        for pg, u in ((stays, "/matches"), (goes, "/")):
            pg.goto(live.url(u))
            pg.wait_for_function(whole, timeout=60000)
        was = words(stays)
        live.stop()
        for pg in (stays, goes):
            pg.wait_for_selector("text=The Stats Pack isn't running", timeout=30000)
        goes.evaluate("[...document.querySelectorAll('nav a')].find((x) => x.getAttribute('href') === '/players').click()")
        goes.wait_for_timeout(1500)
        assert "carries on by itself" in words(goes) and "Failed to fetch" not in words(goes) and "Error" not in words(goes)
        for f in LATEST:
            shutil.copy(f, folder / f.name)
        live = Live(create_app(store, web=WEB, watch_every=0.5), port=live.port)
        fresh = ctx.new_page()
        for pg, u in ((stays, "/matches"), (goes, "/players")):
            pg.wait_for_function("!document.body.innerText.includes(\"isn't running\")", timeout=30000)
            said = ("", "x")
            for _ in range(60):                                        # (the new matches come in a moment after it's back)
                fresh.goto(live.url(u))
                fresh.wait_for_function(whole, timeout=60000)
                pg.wait_for_function(whole, timeout=60000)
                said = (words(pg), words(fresh))
                if said[0] == said[1] and len(live.json("/api/career")["sections"]) and live.json("/api/career")["matches"] == 27:
                    break
                pg.wait_for_timeout(500)
            assert said[0] == said[1], u
        assert words(stays) != was
    finally:
        ctx.close()
        live.stop()

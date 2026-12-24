"""The order the site is got ready in, and that it's everything (24 December, the owner: "My team evrything related to the team I'm playing must be loaded
first all my players all domestic of the country I'm playing", and "evrything loads instant" four to five minutes after opening): server/readyplan.py."""

from __future__ import annotations

import json
import time
from urllib.parse import parse_qs, quote, urlsplit
from urllib.request import urlopen

import pytest

from ccstats import scouting as SCT
from ccstats.loader import Career
from serverkit import FIXTURES, Live, make_pc
from server import playerpage as PP
from server import previewpage
from server import readyplan as RP

MINE = ["England", "Gujarat Titans"]
PLAYERS = ("squad", "mine", "home", "player_in", "player")


@pytest.fixture(scope="module")
def season():
    """A whole made-up season in 14 competitions, played as England (and the Gujarat Titans before)."""
    import longcareer as LC
    c = Career.build("A season", [(n, t.encode()) for n, t in LC.generate(seasons=1)])
    c.count_fielding = False
    return c


def _ask(live, address: str) -> dict:
    """An address exactly as it's written in the order, asked until the page is whole."""
    while True:
        with urlopen(f"http://127.0.0.1:{live.port}{address}", timeout=120) as r:
            d = json.loads(r.read())
        if not (isinstance(d, dict) and d.get("working")):
            return d
        time.sleep(0.1)


def _of(plan, *kinds):
    return [i for i, (k, _) in enumerate(plan) if k in kinds]


def test_your_team_first_then_your_players_then_your_country_then_everything_else(season):
    c, m = season, season.matches
    plan = RP.plan(c, MINE)
    at = {s: i for i, s in enumerate(plan)}
    assert len(at) == len(plan), "a step twice"
    assert plan[0] == ("myteam", "England")
    asks = lambda us: [at[("ask", u)] for u in us]   # noqa: E731
    page_of = {}
    for i, (k, x) in enumerate(plan):
        if k in PLAYERS:
            assert x not in page_of, "a player's page twice"
            page_of[x] = i
    # your players: everyone who has played for your teams, before any page but My team; the side you're playing as before the ones only your other team had
    b = c.batting
    mine, now = set(b.player[b.team.isin(MINE)]), set(b.player[b.team == "England"])
    first = {p: page_of[(p, *PP.picks(c, p))] for p in mine}
    team_pages = asks(RP.of_team("England"))
    assert len(mine) >= 22 and max(first.values()) < min(team_pages)
    squad = [plan[i][1][0] for i in _of(plan, "squad")]
    assert set(squad[:len(now)]) == now, "the side you're playing as comes first"
    others = [i for i in _of(plan, "mine") if plan[i][1][0] not in now]
    assert not others or max(first[p] for p in now) < min(others)
    # every page about your side, then your other team, then your country's domestic cricket and everyone in it, then every other page, then everyone else
    home = RP.home_competitions(c, "England")
    assert len(home) >= 3 and all(SCT.sections(c).country[s] == "England" for s in home)
    assert {s for s in m.section.unique() if SCT.sections(c).country[s] == "England" and SCT.sections(c).level[s] != "International"} == set(home)
    their = {p for p, (n, _) in PP._where(c).items() if set(n) & set(home)}
    in_home = max(page_of[(p, *PP.picks(c, p))] for p in their)
    general = asks(RP.of_formats())
    assert max(team_pages) < min(asks(RP.of_team("Gujarat Titans"))) and max(asks(RP.of_team("Gujarat Titans"))) < min(at[("ratings", s)] for s in home)
    assert len(their) > 100 and in_home < min(general)
    assert max(general) < min(_of(plan, "player")) and max(_of(plan, "player_in", "mine", "ask", "ratings", "home")) < min(_of(plan, "player"))
    # each of your squad's formats too, and all of them together
    for p in now:
        for s in [*PP._where(c)[p][0], "|".join(PP._where(c)[p][0])]:
            assert (p, *PP.picks(c, p, s)) in page_of, (p, s)


def test_what_you_would_pick_next_is_got_ready_too(season):
    """24 December: every page opened at once, but My team with another format picked, Preview with another opponent and an earlier season took one to four seconds the first time.
    My team's formats come with your team's pages; the rest in the background, before everyone else's pages."""
    from ccstats.myteam import sections_of
    from ccstats.records import played_order
    c, m = season, season.matches
    o = played_order(c)
    met = {}
    for sec in sections_of(c, "England"):
        d = o[(o.section == sec) & ((o.home == "England") | (o.away == "England"))]
        met[sec] = list(dict.fromkeys(a if h == "England" else h for h, a in zip(d.home[::-1], d.away[::-1])))
        assert RP.opponents(c, "England", sec, (), 6) == met[sec][:6]
    sec = max(met, key=lambda s: len(met[s]))
    fmt = m.format[m.section == sec].iloc[0]
    coming = [("England", fmt, met[sec][-1]), ("England", fmt, "A side never met"), ("Kent", fmt, met[sec][1]), ("England", "another format", met[sec][1])]
    assert len(met[sec]) > 1 and RP.opponents(c, "England", sec, coming, 3) == list(dict.fromkeys([met[sec][-1], *met[sec]]))[:3]          # (the one in your schedule first)
    plan = RP.plan(c, MINE, None, coming)
    at = {s: i for i, s in enumerate(plan)}
    assert {("myteam", (t, s)) for t in MINE for s in sections_of(c, t)} <= set(at)
    assert max(at["myteam", ("England", s)] for s in met) < min(at["ask", u] for u in RP.of_team("England"))
    look = [i for i, (k, _) in enumerate(plan) if k == "look"]
    assert max(i for i, (k, _) in enumerate(plan) if k not in RP.QUIETLY) < min(look) and max(look) < min(_of(plan, "player"))
    asked = {x for k, x in plan if k == "look"}
    for s in met:
        for u in RP.against(c, "England", s, coming, RP.OPPONENTS[0]):
            assert u in asked, u
    assert {f"/api/match/{i}" for i in o.match_id[o.home.isin(MINE) | o.away.isin(MINE)].tail(RP.LATEST)} <= asked
    for e, y in set(zip(m.event, m.season.astype(str))):
        assert RP.address("competition", event=e, season=y) in asked
    # one helper makes every tab with one opponent, one after the other
    one = [x for x in plan if x[0] == "look" and "/preview" in x[1]]
    assert len({RP.scope_of(x) for x in one}) == len(one) / len(previewpage.TABS)


@pytest.mark.parametrize("last", [{}, {"section": "ODIs"}, {"section": "Tests|ODIs|T20Is", "season": "2026"}, {"section": "County Championship · Division 1", "season": "All seasons"},
                                  {"section": "nonsense", "season": "1066"}])
def test_what_opens_is_what_was_got_ready_whatever_you_picked_last(season, last):
    """A player's page opens on the formats and season picked last on any page: 24 December, only the ones they had played most were got ready, so once a format
    was picked nobody's page was."""
    plan = RP.plan(season, MINE, last)
    pages = [x for k, x in plan if k in PLAYERS]
    assert len(pages) == len(set(pages))
    missing = [p for p in PP._where(season) if (p, *PP.picks(season, p, last.get("section", ""), last.get("season", ""))) not in set(pages)]
    assert missing == []


def _asks(sec: str, n: int, tab: str = "x") -> list[tuple]:
    return [("ask", f"/api/{tab}?tab={i}&section=" + quote(sec)) for i in range(n)]


def test_a_helper_goes_back_to_the_competitions_it_already_has_the_sums_of():
    """Each helper holds the sums of the competitions it has been on: a later stage's pages of one go to the helper that has them, never to the next one free."""
    q = RP.Queue([_asks("Tests", 2) + _asks("ODIs", 2), _asks("ODIs", 3, "later") + _asks("Tests", 3, "later")])
    first = {1: q.take(1), 2: q.take(2)}
    assert [RP.scope_of(first[k][0]) for k in (1, 2)] == ["Tests", "ODIs"]
    while any(s[1].startswith("/api/x") for s in q):
        assert {RP.scope_of(s) for s in q.take(1)} == {"Tests"} and {RP.scope_of(s) for s in q.take(2)} == {"ODIs"}
    assert RP.scope_of(q.take(1)[0]) == "Tests" and RP.scope_of(q.take(2)[0]) == "ODIs", "each to its own, though ODIs come first"
    got = [s for w in (1, 2, 1, 2, 1, 2, 1, 2) for s in q.take(w)]
    assert not len(q) and len(got) == len(set(got)), "nothing left behind, nothing twice"


def test_each_kind_of_page_about_every_competition_together_is_shared_out_on_its_own():
    """After a match each of these is done again, a minute's work: one helper did all of them at the very end while the others had nothing to do. The records of 39 competitions
    are made of other sums than their stories, so each kind goes to a helper of its own, and no two of them to the same one while another waits."""
    every = "|".join(f"Competition {i}" for i in range(12))
    asks = lambda page: [("ask", f"/api/{page}?section={quote(every, safe='')}&tab={i}") for i in range(6)]   # noqa: E731
    q = RP.Queue([asks("stories") + asks("insights") + asks("records")])
    kind = lambda got: {s[1].split("?")[0] for s in got}   # noqa: E731
    first = {w: kind(q.take(w)) for w in (1, 2, 3)}
    assert all(len(x) == 1 for x in first.values()) and len(set.union(*first.values())) == 3, first
    while len(q) > 9:
        assert all(kind(q.take(w)) == first[w] for w in (1, 2, 3))
    assert RP.scope_of(asks("stories")[0]).split("§")[0].split("|") == every.split("|"), "the competitions it is about are still told"


def test_the_pages_of_every_competition_together_stay_with_one_helper():
    """Of one kind of page: their sums are half a minute's work and hundreds of megabytes: made once, by one helper, as long as there's anything else to do; never by the
    server itself."""
    every = "|".join(f"Competition {i}" for i in range(12))
    q = RP.Queue([_asks(every, 30) + _asks("Tests", 1), _asks("ODIs", 12)])
    assert RP.wide(q.take(1)[0]) and RP.scope_of(q.take(2)[0]) == "Tests"
    while any(RP.scope_of(s) == "ODIs" for s in q):
        assert RP.scope_of(q.take(2)[0]) == "ODIs" and RP.wide(q.take(1)[0])
    assert len(q) and all(RP.wide(s) for s in q) and RP.wide(q.take(2)[0]), "the rest shared once there's nothing else"
    q = RP.Queue([_asks(every, 9)])
    assert q.take(0, *RP.BESIDE, most=1) == [] and len(q) == 9


def test_the_server_finishes_what_ready_waits_for_before_the_backgrounds_pages():
    """24 December: once the helpers had the last of the pages "ready" waits for, the server went on to the background's, and everything was ready half a minute later than it
    could be. Its own order: a page you might open next; whatever else ready waits for; only then a page for the background. Everyone else's players are the helpers'."""
    every = "|".join(f"Competition {i}" for i in range(12))
    squad, looks = [("squad", (f"P{i}", "Tests|ODIs", "")) for i in range(4)], [("look", f"/api/match/{i}") for i in range(3)]
    q = RP.Queue([[*squad, *_asks("Tests", 3), *_asks(every, 2)], [("ratings", "Tests")], looks, [("player", (f"Q{i}", "Tests", "")) for i in range(5)]])
    got = []
    while steps := q.take(0, *RP.BESIDE, most=1):
        assert len(steps) == 1
        got += steps
    assert [k for k, _ in got] == ["ask"] * 3 + ["squad"] * 4 + ["ratings"] + ["look"] * 3
    assert {k for k, _ in q} == {"ask", "player"} and all(RP.wide(s) for s in q if s[0] == "ask") and len(q) == 7
    assert [RP.counts((k, "")) for k in ("ask", "squad", "myteam", "look", "player")] == [True, True, True, False, False]


def test_which_page_a_player_opens_on_is_what_their_matches_say(season):
    """`picks`, quick for everybody at once, against the matches gone through for each."""
    from ccstats import seasonal as SN
    from ccstats.competitions import ordered
    c, m = season, season.matches
    for p in sorted(PP._where(c))[::17]:
        ids = set(c.batting.match_id[c.batting.player == p]) | set(c.bowling.match_id[c.bowling.player == p])
        theirs = m[m.match_id.isin(ids)]
        most = theirs.section.value_counts(sort=False)
        assert PP.picks(c, p)[0] in set(most[most == most.max()].index)
        for asked in ("ODIs", "Tests|T20Is", "|".join(m.section.unique()), "nothing|Tests"):
            want = [s for s in ordered(m, theirs.section.unique()) if s in asked.split("|")]
            for y in ("", "2026", "2026/27", "1066"):
                secs, got = PP.picks(c, p, asked, y)
                if not want:
                    assert secs == PP.picks(c, p)[0]
                    continue
                assert secs == "|".join(want)
                here = m[m.section.isin(want)]
                if len(want) == 1:
                    years = set(theirs.season[theirs.section == want[0]])
                else:
                    label = SN.april_seasons(here).map(PP.year_label)
                    years = {label[i] for i in ids if i in label.index}
                assert got == (y if y in years else ""), (p, asked, y)


def test_every_page_with_every_tab_is_there_and_opens(tmp_path):
    """Each address in the order answers, on the very tab it names (a name slightly wrong would quietly make the first tab ready again instead)."""
    store, _, _ = make_pc(tmp_path, n=len(FIXTURES), team="India")
    from server.app import create_app
    live = Live(create_app(store, watch_every=0))
    try:
        plan = live.app.state.plan(live.app.state.site.career())
        asks = [x for k, x in plan if k == "ask"]
        assert len(asks) == len(set(asks)) > 200 and not {x for k, x in plan if k == "look"} & set(asks)
        team = [u for u in asks if "team=India" in u or "mine=India" in u or "a=India" in u]
        assert len(team) >= 34 and max(map(asks.index, team)) < asks.index(RP.of_formats()[0])
        plain = [u for u in asks if "section=" not in u]
        for u in plain + [u for u in asks if "section=T20Is&" in u or u.endswith("section=T20Is")]:
            d, q = _ask(live, u), parse_qs(urlsplit(u).query)
            assert not (isinstance(d, dict) and d.get("error")), u
            if "tab" in q and "/planner" not in u:        # (the Planner leaves out Qualification where there's nothing to qualify for)
                assert (d.get("tab") or (d.get("page") or {}).get("tab")) == q["tab"][0], (u, d.get("tab"))
        # and what's got ready in the background opens on the very picks its address names: the opponent, the format, the season
        look = [x for k, x in plan if k == "look"]
        assert {u.split("?")[0].rsplit("/", 1)[0] if "/match/" in u else u.split("?")[0] for u in look} == {"/api/match", "/api/preview", "/api/competition"}
        for u in look[::3]:
            d, q = _ask(live, u), {k: v[0] for k, v in parse_qs(urlsplit(u).query).items()}
            assert not d.get("error"), u
            if "/preview" in u:
                assert (d["mine"], d["opp"], d["tab"], d["section"], d["format"]) == (q["mine"], q["opp"], q["tab"], q["section"], q.get("format", "")), u
            elif "/competition" in u:
                assert d["season"] == q["season"] and (d["event"] == q["event"] or (d["event"] or {}).get("id") == q["event"]), (u, d["season"], d["event"])
    finally:
        live.stop()


def _wait(live, seconds=600, every=0.2):
    end = time.time() + seconds
    while time.time() < end:
        w = live.json("/api/warmup?detail=1")
        if w["total"] and not w["busy"] and not w["background"]:
            return w
        time.sleep(every)
    raise AssertionError(f"never ready: {w}")


def test_once_ready_nothing_is_worked_out_when_a_page_is_opened(tmp_path, monkeypatch):
    """The whole kind at once: every address the site was got ready for, and every player's page, asked as the browser asks them once the site says it's done:
    not one answer is made then that wasn't kept already. Then another format is picked: what opens now is got ready by itself, without the bar."""
    monkeypatch.setenv("STATS_PACK_HELPERS", "2")
    store, _, _ = make_pc(tmp_path, team="India", files=FIXTURES[:10])
    from server.app import create_app
    live = Live(create_app(store, watch_every=0.4))
    try:
        w = _wait(live)
        assert w["done"] == w["total"] > 100 and w["failed"] == [], w["failed"][:5]
        c = live.app.state.site.career()
        plan = live.app.state.plan(c)

        def opened():
            had = set(c._kept["values"])
            for u in [x for k, x in plan if k in RP.PAGES] + ["/api/myteam", *(f"/api/myteam?team=India&section={quote(s)}" for k, x in plan if k == "myteam" and x[0] == "India" for s in x[1:]),
                                                              "/api/inbox", "/api/players", "/api/scouting?team=India"]:
                _ask(live, u)
            for p in PP._where(c):
                with urlopen(f"http://127.0.0.1:{live.port}/api/player?name={quote(p)}", timeout=120) as r:
                    assert not json.loads(r.read()).get("working"), p
            return [k for k in c._kept["values"] if k not in had and k[0] != "got ready"]
        assert opened() == []
        other = next(s for n, _ in PP._where(c).values() if len(n) > 1 for s in n if s != max(n, key=n.get))     # (one that some players have played, though not most)
        live.post("/api/remember", {"kind": "section", "value": other})
        was = live.app.state.plan(c)
        assert was != plan
        plan = was
        end = time.time() + 120
        while time.time() < end:                 # (picked up within a few seconds, never shown on the bar)
            w = live.json("/api/warmup")
            assert not w["busy"], "the bar came back"
            if not w["background"] and all(live.app.state.is_ready(c, x) for x in plan if x[0] != "candidates"):
                break
            time.sleep(0.2)
        assert opened() == []
    finally:
        live.stop()
    assert json.dumps(w)


def test_what_the_helpers_begin_on_after_a_match_is_in_the_plan_and_is_always_done_again(season):
    """The first steps after new matches are handed out before the rest is laid out: each is a step of the plan, word for word (or it would be done twice), and none of a kind that is ever
    carried over from before the matches (or it would be done for nothing)."""
    from server import pagerests
    first, plan = RP.always(season, MINE), RP.plan(season, MINE)
    assert len(first) >= 5 and len(first) == len(set(first)) and set(first) <= set(plan)
    assert {k for k, _ in first} == {"ask", "inbox", "myteam", "scouting"} and ("myteam", MINE[0]) not in first
    assert not [x for k, x in first if k in RP.PAGES and x.split("?")[0] in pagerests.CARRIED]
    assert RP.always(season, []) == [("ask", RP.address("players")), ("inbox", None)]

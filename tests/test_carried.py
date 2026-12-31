"""The speed work of 24 December, second part: a new match is taken in once; a page that nothing changed for is carried over and is the very page a
full redo gives; every page is shared out over the cores; and the quick sums give what the plain ones do."""

from __future__ import annotations

from urllib.parse import quote

import numpy as np
import pandas as pd
import pytest

from ccstats import asof
from ccstats import hall as H
from ccstats import keep as KEEP
from ccstats import worth as W
from ccstats.loader import Career
from ccstats.records import by_played
from ccstats.stats import KIND
from server import cache as C
from server import playerpage as PP
from server.quickcheck import first_difference, same_text
from serverkit import FIXTURES, LATEST, make_pc


@pytest.fixture
def kept_dir(tmp_path):
    old, last = KEEP.DIR, dict(C._LAST)
    KEEP.DIR = tmp_path / "kept"
    KEEP.reset()
    C._LAST.clear()
    yield KEEP.DIR
    KEEP.DIR = old
    KEEP.reset()
    C._LAST.clear()
    C._LAST.update(last)


def build(cards, name="Carried"):
    c = Career.build(name, cards)
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def cards():
    """A whole season's scorecards, in 14 competitions (under a hundred matches every match teaches the win chances something, so nothing is carried over)."""
    import longcareer as LC
    return [(n, t.encode()) for n, t in LC.generate(seasons=1)]


@pytest.fixture(scope="module")
def season(cards):
    return build(cards, "A season")


def _one_out(whole, cards):
    """The scorecards without the newest match of a competition some players never played in, and that match."""
    where = PP._where(whole)
    for r in by_played(whole, whole.matches)[::-1].itertuples():
        if sum(r.section not in n for n, _ in where.values()) > 40:
            return [x for x in cards if x[0] != r.source], r
    raise AssertionError("no such match")


@pytest.mark.parametrize("how", ["in the same program", "after closing and opening again"])
def test_a_page_nothing_changed_for_is_carried_over_and_is_the_page_itself(kept_dir, cards, how):
    after = build(cards)
    files, new = _one_out(after, cards)
    before = build(files)
    key = lambda c, p: ("player", p) + PP.picks(c, p, "", "")   # noqa: E731
    there = PP._where(after)
    away = [p for p in sorted(there) if new.section not in there[p][0]][::31][:9]
    here = [p for p in sorted(there) if new.section in there[p][0]][::31][:3]
    for p in away + here:
        C.kept(before, key(before, p), lambda p=p: PP.page(before, p, *key(before, p)[2:]))
    assert C.save(before)
    if how != "in the same program":
        C._LAST.clear()
    KEEP.reset()
    made = []

    def make(p):
        made.append(p)
        return PP.page(after, p, *key(after, p)[2:])
    got = {p: C.kept(after, key(after, p), lambda p=p: make(p)) for p in away + here}
    assert len(away) >= 8 and not set(made) & set(away), "a page nothing changed for was worked out again"
    assert set(here) <= set(made), "a page in the new match's competition was carried over"
    assert [k[1] for k in C.carried(after, "player")] == away
    # and each is the very page a career read afresh, with nothing kept, gives
    KEEP.DIR = None
    KEEP.reset()
    plain = build(cards, "Plain")
    for p in away + here[:1]:
        x, y = same_text(got[p]), same_text(PP.page(plain, p, *key(plain, p)[2:]))
        assert x == y, (p, first_difference(x, y))


def _opener(tmp_path, mine=()):
    """The program, on whichever career it's given: `open(career, address)` gives a page as the browser gets it, the competitions it opened on and the names of the answers it
    asked for."""
    import asyncio
    import json
    from ccstats.local import CareerStore
    from server.app import create_app
    app, now = create_app(CareerStore(tmp_path / "home"), watch_every=0), [None]
    app.state.site.career = lambda name=None: now[0]
    if mine:
        app.state.site.my_teams = lambda career=None, unplayed=False: list(mine)

    def open_(career, address: str):
        path, _, query = address.partition("?")
        now[0], out, names = career, [], set()

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(x):
            if x["type"] == "http.response.start":
                assert x["status"] == 200, address
            elif x["type"] == "http.response.body":
                out.append(x.get("body", b""))
        token = C.ASKED.set(names)
        try:
            asyncio.run(app({"type": "http", "method": "GET", "path": path, "raw_path": path.encode(), "query_string": query.encode(), "headers": [(b"host", b"127.0.0.1")],
                             "scheme": "http", "server": ("127.0.0.1", 80), "client": ("127.0.0.1", 0), "root_path": "", "http_version": "1.1"}, receive, send))
        finally:
            C.ASKED.reset(token)
        got = json.loads(b"".join(out))
        return got, got.get("ticked"), names
    return open_


def _made_and_carried(open_, before, after, pages) -> list[str]:
    """These pages got ready in the career as it was, and the ones of them carried over to it as it is now."""
    from server import pagerests as PR
    for a in pages:
        _, shown, names = open_(before, a)
        C.page_made(before, a, PR.of(before, a, shown, "own"), names, shown)
    return [a for a in pages if C.page_carried(after, a, lambda shown, a=a: PR.of(after, a, shown, "own"), lambda k, shown, a=a: PR.own_answer(k, PR.about(after, a, shown) or []))]


def _not_the_same(open_, after, again, pages) -> list:
    """The pages that differ from what they are in a career with nothing kept, and where."""
    C._LAST.clear()
    wrong = []
    for a in pages:
        quick, fresh = open_(after, a)[0], open_(again, a)[0]
        if same_text(quick) != same_text(fresh):
            wrong.append((a, first_difference(same_text(quick), same_text(fresh))))
    return wrong


@pytest.mark.parametrize("each", [pytest.param(3, id="a third of them"), pytest.param(1, id="all of them", marks=pytest.mark.weekly)])
def test_every_page_of_the_site_carried_over_a_new_match_is_the_page_itself(tmp_path, kept_dir, cards, each):
    """Got ready before a match, carried over it because all a page rests on is the same, and opened: to the letter what it is when it's worked out afresh with the match
    in. (On the owner's career: 800 pages over each of the last matches.) The pages about the match's own competition, or any with it, are never carried over."""
    from server import pagerests as PR
    from server import readyplan as RP
    after = build(cards)
    files, new = _one_out(after, cards)
    before, again, open_ = build(files), build(cards), _opener(tmp_path)
    m = after.matches
    others = [s for s in m.section.value_counts().index if s != new.section]
    pages = [a for sec in (others[0], others[1], "|".join(others[:3]), new.section, f"{others[0]}|{new.section}") for a in RP.of_formats(sec)]
    pages += [f"/api/competition?event={quote(e)}" for e in sorted(set(m.event))] + [a for a in RP.of_formats("") if PR.about(after, a, ["x"])]
    pages = [a for a in dict.fromkeys(pages) if PR.about(after, a, ["x"])][::each]
    carried = _made_and_carried(open_, before, after, pages)
    assert len(carried) > len(pages) * .4
    assert not [a for a in carried if new.section in (PR.about(after, a, open_(after, a)[1]) or [])]
    wrong = _not_the_same(open_, after, again, carried)
    assert not wrong, wrong[:5]


@pytest.mark.parametrize("each", [pytest.param(3, id="a third of them"), pytest.param(1, id="all of them", marks=pytest.mark.weekly)])
def test_every_page_carried_over_many_new_matches_elsewhere_is_the_page_itself(tmp_path, kept_dir, cards, each, monkeypatch):
    """Found on the owner's career on 24 December: one new match changes so little that seven tabs which look at other competitions too went unseen for a while. So every match
    that can come in at once does (all but the ones the win chances are learnt from), in every competition but the ones the pages are about; who is a bowler, which names are
    two players and which ten matches were played last are held still, for they are in what a page rests on. Whatever else a page takes from other competitions shows."""
    from ccstats import loader as LD
    from ccstats import records as RC
    from ccstats import whatfor as WF
    from server import pagerests as PR
    from server import readyplan as RP
    real, split = LD.auto_splits, []
    monkeypatch.setattr(LD, "auto_splits", lambda *a: [dict(x) for x in split or split.extend(real(*a)) or split])
    after = build(cards)
    m = after.matches
    late = m[~m.match_id.isin(KEEP.lessons(after))]
    about, gone = [s for s in m.section.value_counts().index if s not in set(late.section)][:3], set(late.source)
    assert len(gone) >= 20 and len(about) == 3, (len(gone), about)
    before, again, open_ = build([x for x in cards if x[0] not in gone]), build(cards), _opener(tmp_path)
    assert KEEP.lessons(before) == KEEP.lessons(after)
    table, last = WF.table(after), RC.recent_sources(after)
    monkeypatch.setattr(WF, "table", lambda career: table)
    monkeypatch.setattr(RC, "recent_sources", lambda career: last)
    pages = [a for sec in (*about, "|".join(about[:2])) for a in RP.of_formats(sec)]
    pages = [a for a in dict.fromkeys(pages) if PR.about(after, a, ["x"])][::each]
    carried = _made_and_carried(open_, before, after, pages)
    assert len(carried) > len(pages) * .6, (len(carried), len(pages))
    wrong = _not_the_same(open_, after, again, carried)
    assert not wrong, wrong[:5]


def test_a_page_carried_over_is_the_one_that_opens_whichever_of_your_sides_played_last(tmp_path, kept_dir, cards):
    """Found with the owner's own batches, 24 December: a page was kept under your teams in the order they had played last, anywhere. After a match for another side of yours the
    pages about every other competition were carried over, and then worked out again when they were opened, under another name."""
    from server import myteam
    from server import pagerests as PR
    from server import readyplan as RP
    whole = build(cards)
    o = list(by_played(whole, whole.matches).itertuples())

    def two_of_yours():
        """(how far the career goes, the side that plays last in it, one that had played last before that, in a competition the first never plays in, and that one)"""
        for k in range(len(o) - 1, 100, -1):
            for late in (o[k].home, o[k].away):
                since = next((i for i in range(k - 1, -1, -1) if late in (o[i].home, o[i].away)), None)
                theirs = {r.section for r in o[:k + 1] if late in (r.home, r.away)}
                for r in o[since + 1:k] if since is not None else ():
                    if r.section not in theirs and sum(x.section == r.section for x in o[:k]) >= 5:
                        return k, late, r.home, r.section
        raise AssertionError("no such match")
    k, late, other, sec = two_of_yours()
    upto = {r.source for r in o[:k + 1]}
    after, before = build([x for x in cards if x[0] in upto]), build([x for x in cards if x[0] in upto - {o[k].source}])
    mine = [other, late]
    assert myteam.teams_by_latest(before, mine)[0] == other and myteam.teams_by_latest(after, mine)[0] == late
    open_ = _opener(tmp_path, mine)
    pages = [a for a in RP.of_formats(sec) if PR.about(after, a, ["x"])]
    carried = _made_and_carried(open_, before, after, pages)
    assert len(carried) > 30
    had = set(after._kept["values"])
    for a in carried:
        open_(after, a)
    again = [k for k in after._kept["values"] if k not in had and PR.own_answer(k, [sec])]
    assert not again, again[:5]


def test_a_season_ends_with_a_match_of_another_competition(kept_dir, season):
    """Found with the owner's own batches, 31 December: a season without a final is over once the career has gone on long past it (tables.long_over), and that comes with a match of any other
    competition: the County Championship's title race was carried over as still open. What its pages rest on says so now, and nothing else moves."""
    from ccstats.tables import LONG
    m = season.matches
    last = m.groupby("section").date.max()
    late = last.idxmax()
    ended = {s for s in last.index if last.max() - last[s] > LONG}
    more = _altered(season, "matches", lambda t: t.assign(date=t.date.where(t.date != last[late], last[late] + LONG)))
    now = more.matches.groupby("section").date.max()
    over = {s for s in now.index if now.max() - now[s] > LONG}
    assert over - ended - {late}
    was, then = PP._section_prints(season), PP._section_prints(more)
    from ccstats.marks import marked_together
    beside = {s: set(g) for g in marked_together(season) for s in g}
    for s in over - ended - {late}:
        assert was[s] != then[s], s
    for s in set(was) - {late} - beside[late]:
        assert was[s] == then[s] or beside[s] & (over - ended), s


def test_every_tab_is_carried_over_or_says_why_not():
    """A new tab is worked out again after every match until it's been shown to rest on its own competitions alone (server/pagerests.py says how); nobody forgets one."""
    from server import analyticspage, insightspage, leaderspage, storiespage
    from server import pagerests as PR
    tabs = {"/api/hall": leaderspage.HALL_TABS, "/api/rankings": leaderspage.RANK_TABS, "/api/stories": storiespage.TABS, "/api/insights": insightspage.TABS, "/api/analytics": analyticspage.TABS}
    for page, there in tabs.items():
        carried, afresh = PR.CARRIED[page] - {""}, {t for p, t in PR.ALWAYS_AFRESH if p == page}
        assert not carried & afresh and carried | afresh == set(there), (page, carried ^ (set(there) - afresh))
    assert {p for p, _ in PR.ALWAYS_AFRESH} <= set(tabs) and all(PR.ALWAYS_AFRESH.values())
    assert {p for p, t in PR.CARRIED.items() if t == {""}} | set(tabs) == set(PR.CARRIED)


@pytest.mark.parametrize("each", [pytest.param(4, id="a quarter of them"), pytest.param(1, id="all of them", marks=pytest.mark.weekly)])
def test_only_the_pages_that_say_so_go_by_the_ratings_chances_or_the_latest_matches(tmp_path, kept_dir, cards, each, monkeypatch):
    """Every match of a kind of cricket teaches how far the ratings' chances are trusted there, so a page that goes by them rests on that too (pagerests.BY_CHANCES), and one that
    marks what's new on which matches were played last (BY_LATEST). Each is opened with nothing kept, as an answer another page had made would hide that it asks."""
    from ccstats import rankings as RK
    from ccstats import records as RC
    from server import pagerests as PR
    from server import readyplan as RP
    asked, open_, career = [], _opener(tmp_path), build(cards)
    KEEP.DIR = None
    for name in ("chance_scale", "nudge_trust", "_pooled_games"):
        monkeypatch.setattr(RK, name, lambda *a, _r=getattr(RK, name), **k: asked.append("chances") or _r(*a, **k))
    monkeypatch.setattr(RC, "recent_sources", lambda *a, _r=RC.recent_sources, **k: asked.append("latest") or _r(*a, **k))
    pages, wrong, right = [a for sec in ("Ranji Trophy", "T20 Blast", "Tests", "Tests|T20Is") for a in RP.of_formats(sec) if PR.about(career, a, ["x"])], [], set()
    this = lambda a: (PR._split(a)[0], PR._split(a)[1].get("tab", ""))   # noqa: E731
    says = lambda x: {w for w, there in (("chances", PR.BY_CHANCES), ("latest", PR.BY_LATEST)) if x in there}   # noqa: E731
    for a in dict.fromkeys(pages[::each] + [a for a in pages if says(this(a))]):
        for box in ("_kept", "_on_career"):
            career.__dict__.pop(box, None)
        C._LAST.clear()
        KEEP.reset()
        asked.clear()
        open_(career, a)
        if set(asked) - says(this(a)):
            wrong.append((a, set(asked)))
        right |= {(w, this(a)) for w in asked}
    assert not wrong, wrong
    assert right == {("chances", x) for x in PR.BY_CHANCES - {("/api/competition", "")}} | {("latest", x) for x in PR.BY_LATEST}, "one that says so and never asks"


def test_a_players_page_never_asks_how_far_the_ratings_are_trusted(season, monkeypatch):
    """What it rests on (playerpage.rests_on) leaves out how far the ratings' chances are trusted, which every match of the same kind of cricket teaches: so no part of the page may ask. (One
    that ever does: put rankings.learnt_beside into what it rests on.)"""
    from ccstats import rankings as RK

    def asked(*a, **k):
        raise AssertionError("a player's page asked for the ratings' chances")
    for name in ("chance_scale", "nudge_trust", "_pooled_games"):
        monkeypatch.setattr(RK, name, asked)
    where = PP._where(season)
    for p in sorted(where, key=lambda p: (-len(where[p][0]), p))[:2] + sorted(where)[::97][:6]:
        PP.page(season, p, *PP.picks(season, p, "", ""))
        PP.page(season, p, *PP.picks(season, p, "|".join(where[p][0]), ""))


def test_what_a_page_rests_on_sees_every_change(kept_dir, season, cards):
    """Its competitions' matches, what everybody there is in a side for (it goes by the rest of their cricket too), their marks, and your Data check choices."""
    whole = season
    files, new = _one_out(whole, cards)
    less = build(files)
    there = PP._where(whole)
    for p in sorted(there):
        if p not in PP._where(less):
            continue
        assert (PP.rests_on(whole, ("player", p)) == PP.rests_on(less, ("player", p))) == (new.section not in there[p][0]), p
    p = next(p for p in sorted(there) if new.section not in there[p][0])
    was = PP.rests_on(whole, ("player", p))
    joined = whole.with_fixes(type(whole.fixes)(merges={"Nobody At All": p}))
    assert PP.rests_on(joined, ("player", p)) != was
    # somebody else there becomes a bowler by what they do elsewhere: the page's "usual" may change with it
    from ccstats import whatfor as WF
    other = build(cards, "Other")
    t = WF.table(other).copy()
    row = next(i for i in t.index if i[0] in there[p][0] and i[1] != p)
    t.loc[row, "job"] = "bowl" if t.loc[row, "job"] != "bowl" else "bat"
    other.__dict__.pop("_on_career", None)
    KEEP.on_career(other, ("what_for",), lambda: t)
    assert PP.rests_on(other, ("player", p)) != was


def _altered(career, table: str, change):
    """The same career with one of its tables changed, and nothing worked out for it yet."""
    import copy
    other = copy.copy(career)
    for k in ("_on_career", "_kept", "_schema_print", "_disk_stamp", "_played_order", "_played_pos"):
        other.__dict__.pop(k, None)
    setattr(other, table, change(getattr(career, table).copy()))
    return other


def test_a_page_goes_by_what_was_learnt_not_by_how_those_matches_are_written(kept_dir, season, monkeypatch):
    """Found with the owner's own batches of cards, 24 December: more cards of a season give its earlier matches the season's new name ("2036/37" for "2036"), and a second player
    of the same name gives the first a fuller one. Those matches had taught the win chances, so every page of the site was worked out again, though nothing learnt had moved. Now
    only the pages about that competition are; a score that changes among the lessons is still seen by all; and so is a match that joins them, by its own competition."""
    from ccstats.marks import marked_together
    m, among = season.matches, KEEP.lessons(season)
    sec = next(s for s in ("Ranji Trophy", "T20 Blast", "Tests") if (m.section[m.match_id.isin(among)] == s).any())
    one = m[m.match_id.isin(among) & (m.section == sec)].match_id.iloc[0]
    beside = next(set(g) for g in marked_together(season) if sec in g)
    whose = season.batting[season.batting.match_id == one].player.iloc[0]
    for table, change in (("matches", lambda t: t.assign(season=t.season.where(t.match_id != one, "2099/00"))),
                          ("batting", lambda t: t.assign(player=t.player.where((t.match_id != one) | (t.player != whose), whose + " (Kent)")))):
        other = _altered(season, table, change)
        assert {i for i, x in KEEP.match_prints(other).items() if x != KEEP.match_prints(season)[i]} == {one}
        assert KEEP.learnt(other) == KEEP.learnt(season) and PP.rest_print(other) == PP.rest_print(season)
        was, now = PP._section_prints(season), PP._section_prints(other)
        # (a name that changes is another player: those it leaves may be there for something else now)
        assert beside <= {s for s in was if was[s] != now[s]} and (table == "batting" or beside == {s for s in was if was[s] != now[s]})
    scored = _altered(season, "innings", lambda t: t.assign(runs=t.runs.where((t.match_id != one) | (t.innings_no != 1), t.runs + 60)))
    assert KEEP.learnt(scored) != KEEP.learnt(season) and PP.rest_print(scored) != PP.rest_print(season)
    # every match among the lessons: a competition that had one outside them goes by another set of its own now
    outside = set(m.section[~m.match_id.isin(among)])
    assert outside and set(m.section) - outside
    assert all((KEEP.learnt_there(season, s)[0] == "all") == (s not in outside) for s in set(m.section))
    monkeypatch.setattr(KEEP, "lessons", lambda c: frozenset(c.matches.match_id))
    other = _altered(season, "matches", lambda t: t)
    assert {s for s in outside if KEEP.learnt_there(other, s) == KEEP.learnt_there(season, s)} == set()


def test_the_same_numbers_are_always_the_same_text():
    """What was learnt is told from anything else by its numbers alone: the same after it's been kept on disk and read back, another when the last digit of one moves."""
    import pickle
    x = dict(shapes={("multi", 1): (np.array([0.1, 0.2]), np.eye(2))}, adds={("t20", 2): (1.5, 3, "a", None, [True])}, rate=0.1 + 0.2)
    said = KEEP._said(x)
    assert said == KEEP._said(pickle.loads(pickle.dumps(x))) == KEEP._said(dict(reversed(list(x.items()))))
    for change in (dict(x, rate=0.3), dict(x, shapes={("multi", 1): (np.array([0.1, 0.2]), np.eye(2) * (1 + 1e-15))}), dict(x, shapes={("multi", 1): (np.array([[0.1, 0.2]]), np.eye(2))}),
                   dict(x, adds={("t20", 2): (1.5, 3, "a", None, [False])}), {k: v for k, v in x.items() if k != "rate"}):
        assert KEEP._said(change) != said


def test_a_new_match_is_taken_in_once_and_is_the_career_read_from_its_file(tmp_path, monkeypatch):
    """24 December: with every new match the career was read back from its file, every card's rows worked out a second time (and a third by each helper)."""
    import shutil
    from server.site import Site
    store, folder, held = make_pc(tmp_path, n=20)
    site = Site(store)
    name = site.current()
    n = len(site.career().matches)
    read = []
    real = Career.from_pack.__func__
    monkeypatch.setattr(Career, "from_pack", classmethod(lambda cls, data: (read.append(1), real(cls, data))[1]))
    more = [f for f in FIXTURES if not (folder / f.name).exists()][:3]
    for f in more:
        shutil.copy2(f, folder / f.name)
    news = site.sync()
    assert any(e["type"] == "matches" and e["added"] == len(more) for e in news), news
    c = site.raw(name)
    assert len(c.matches) == n + len(more) and read == [], "the career was read back from its file"
    ready, _ = store.load(name)                                   # what the next start, and every helper, reads
    assert read == [], "no ready-to-read copy was left behind"
    fresh = Career.from_pack((store._dir(name) / "career.stats-pack.zip").read_bytes())
    for got in (c, ready):
        for t in ("matches", "innings", "batting", "bowling", "fielding", "fow", "problems", "corrections", "guesses", "auto_joins", "auto_splits", "leftovers"):
            pd.testing.assert_frame_equal(getattr(got, t), getattr(fresh, t), obj=t)
        assert list(got.texts.items()) == list(fresh.texts.items()) and got.times == fresh.times
        assert [(r.source, r.status, r.message, r.match_id) for r in got.report] == [(r.source, r.status, r.message, r.match_id) for r in fresh.report]


# ---------------------------------------------------------------- the quick sums against the plain ones
def test_a_set_of_matches_is_told_from_any_other(season):
    m = season.matches
    rnd = np.random.default_rng(3)
    ids = m.match_id.to_numpy()
    sets = [ids, ids[:0], ids[:1], ids[1:2], ids[:-1], *(rnd.choice(ids, n, replace=False) for n in (2, 9, 40, 40, 41))]
    prints = [KEEP.set_print(season, s) for s in sets]
    assert len(set(prints)) == len(sets)
    for s, p in zip(sets, prints):
        assert KEEP.set_print(season, [*rnd.permutation(s), *s[:4]]) == p == KEEP.set_print(season, pd.Series(s)) == KEEP.set_print(season, set(s))
    assert KEEP.set_print(season, [*ids[:3], "not a match"]) not in prints
    # one figure in one match changed: every set with it is another set, and no other is
    b = season.batting.copy()
    i = b.index[b.did_bat.astype(bool)][5]
    b.loc[i, "runs"] += 1
    other = KEEP.copy_with(season, batting=b)
    hit = b.match_id[i]
    for s, p in zip(sets, prints):
        assert (KEEP.set_print(other, s) != p) == (hit in set(s))
    # the career as it was before a day: its matches are the same matches
    then = asof.before(season, m.date.quantile(0.6))
    plain = KEEP.copy_with(season, **{t: getattr(then, t) for t in ("matches", *asof.TABLES)})
    assert KEEP.match_prints(then) == KEEP.match_prints(plain) and len(then.matches) < len(m)


def test_the_usual_in_every_competition_worked_out_in_one_go(season):
    for sec in season.matches.section.unique():
        ids = set(season.matches.match_id[season.matches.section == sec])
        b = season.batting[season.batting.match_id.isin(ids) & season.batting.did_bat.astype(bool)]
        g, sides, u = b.groupby("position"), len(ids) * 2, W.usual(season, sec)
        for place, x in g:
            if int(x.out.sum()):
                assert u["slot"].avg[place] == x.runs.sum() / x.out.sum(), (sec, place)
            assert u["slot"].balls[place] == x.balls.sum() / sides and u["slot"].outs[place] == x.out.sum() / sides
            assert u["at"][int(place)] == tuple(u["slot"].loc[place, ["avg", "rpb", "opb", "balls", "outs"]])
        L = W.levels(season, sec)
        at = L.place.round().clip(1, 11)
        assert L.bat_all.tolist() == [W.batting_worth(u, r, int(p)) for r, p in zip(L.itertuples(), at)]


def test_who_opens_each_competition_and_season_when_getting_ready(tmp_path, season):
    from ccstats.local import CareerStore
    from server.app import create_app
    plan = create_app(CareerStore(tmp_path / "home"), watch_every=0).state.plan(season)
    m, want = season.matches, []
    from ccstats.competitions import ordered
    for sec in ordered(m, m.section.unique()):
        here = m[m.section == sec]
        for y in ["", *sorted(here.season.astype(str).unique(), reverse=True)]:
            ids = here.match_id if not y else here.match_id[here.season.astype(str) == y]
            b = season.batting[season.batting.match_id.isin(ids)]
            if len(b):
                want.append((b.groupby("player").runs.sum().idxmax(), sec, y))
    from server import readyplan as RP
    assert RP._first_players(season) == {(sec, y): p for p, sec, y in want}
    pages = [x for k, x in plan if k in ("squad", "mine", "home", "player_in", "player")]
    assert [w for w in want if (w[0], *PP.picks(season, *w)) not in set(pages)] == []
    assert len(set(plan)) == len(plan) and {k for k, _ in plan} >= {"ask", "inbox", "ratings", "player"}
    assert {x[0] for x in pages} == set(season.batting.player) | set(season.bowling.player)


def test_the_first_of_everything_really_is_the_first(season):
    """Found on 24 December on the owner's career: "First total of 300 or more" named a match of November 2027 when the first was in July 2026 (the matches were gone
    through in the order of their own codes, not of play); so were the first 200 in a T20, 500 in a Test, chase of 300 and side out for under 100."""
    played = by_played(season, season.matches)
    big = {"one": 300, "t20": 200, "multi": 500}
    checked = 0
    for team in played.home.value_counts().index[:14]:
        m = played[(played.home == team) | (played.away == team)]
        got = {r.what: r for r in H._firsts(season, team).itertuples()}
        inn = season.innings.set_index(["match_id"])
        first: dict = {}
        for r in m.itertuples():
            k = KIND[r.format]
            x = inn.loc[[r.match_id]].sort_values("innings_no")
            for i in x.itertuples():
                if i.team == team and i.runs >= big[k]:
                    first.setdefault(("total", k), r.match_id)
                if i.team != team and i.all_out and i.runs < 100:
                    first.setdefault("under", r.match_id)
                if i.team == team and i.runs >= 300 and r.winner == team and i.innings_no == x.innings_no.max() and (k, i.innings_no) in (("one", 2), ("multi", 4)):
                    first.setdefault(("chase", k), r.match_id)
        said = {("total", k): f"First total of {n} or more ({w})" for (k, n), w in zip(big.items(), ("one-day", "T20", "Tests and first-class"))}
        said.update({"under": "First time bowling a side out for under 100", ("chase", "one"): "First chase of 300 or more in a one-day game",
                     ("chase", "multi"): "First fourth-innings chase of 300 or more"})
        for key, what in said.items():
            assert (what in got) == (key in first), (team, what)
            if key in first:
                assert got[what].match_id == first[key], (team, what)
                checked += 1
    assert checked >= 12


def test_the_latest_team_of_everybody(season):
    from server import whoteams as WT
    look = WT.lookup(season)
    m = season.matches.sort_values(["date", "match_id"], kind="stable")
    rows = season.batting[["match_id", "team", "player"]].merge(m[["match_id", "date", "section", "level"]], on="match_id").sort_values(["date", "match_id"], kind="stable")
    last = rows.groupby("player").team.last()
    assert all(look[(p, None)] == t for p, t in last.items())
    for (p, s), t in rows.groupby(["player", "section"]).team.last().items():
        assert look[(p, s)] == t
    world = rows[rows.level == "International"].groupby("player").team.last()
    assert {p for p, s in look if s == "intl"} == set(world.index) and all(look[(p, "intl")] == t for p, t in world.items())


def test_a_holder_that_is_a_side_or_a_pair_has_its_own_badge(season):
    """Records broken this season: "Saurashtra" and "L Rizwan & S Holder (Saurashtra), 2nd wkt" had an empty place where the others had their side's logo (25 December)."""
    from server import whoteams as WT
    look, side = WT.lookup(season), season.matches.home.iloc[0]
    who = season.batting[season.batting.team == side].player.iloc[0]
    for name in (side, f"A Nobody & B Nobody ({side}), 2nd wkt", f"≈ A Nobody & {who} ({side}), 10th wkt"):
        assert WT.team_of(look, name, []) == side, name
    assert WT.team_of(look, "A Nobody", []) is None and WT.team_of(look, "A Nobody & B Nobody (Atlantis), 2nd wkt", []) is None

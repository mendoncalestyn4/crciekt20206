"""The speed work of 24 December, second part: a new match is taken in once; a page that nothing changed for is carried over and is the very page a
full redo gives; every page is shared out over the cores; and the quick sums give what the plain ones do."""

from __future__ import annotations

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

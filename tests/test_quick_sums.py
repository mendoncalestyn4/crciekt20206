"""The speed work of 24 December, third part: the quick ways give what the plain ones do. A small table sorted by Python itself; everybody's sums of several
formats put together from each one's own; what's held in memory and under what name; and how many helpers a PC has room for."""

from __future__ import annotations

import gc

import numpy as np
import pandas as pd
import pytest

from ccstats import batterlook as BL
from ccstats import bygroup as BG
from ccstats import keep as KEEP
from ccstats import luckgroups as LG
from ccstats import realluck as RL
from ccstats import stablesort as SS
from ccstats.loader import Career
from server import cache as C
from server import warmers


@pytest.fixture(scope="module")
def season():
    """A whole made-up season in 14 competitions."""
    import longcareer as LC
    c = Career.build("A season", [(n, t.encode()) for n, t in LC.generate(seasons=1)])
    c.count_fielding = False
    return c


def _frame(rnd, n: int) -> pd.DataFrame:
    words = np.array(["Ä", "a", "B", "b", "Root", "root", "O'Neil", "", "Zed"], dtype=object)
    d = pd.DataFrame(dict(whole=rnd.integers(0, 4, n), part=np.where(rnd.random(n) < .2, np.nan, rnd.integers(-3, 4, n) / 2), yes=rnd.random(n) < .5,
                          word=pd.Series(words[rnd.integers(0, len(words), n)]).astype("str"), mixed=pd.Series([None if x < .2 else str(int(x * 9)) for x in rnd.random(n)], dtype=object),
                          day=pd.to_datetime("2026-01-01") + pd.to_timedelta(rnd.integers(0, 4, n), "D"), nought=np.where(rnd.random(n) < .5, 0.0, -0.0)))
    d.loc[rnd.random(n) < .2, "day"] = pd.NaT
    d.index = rnd.permutation(n)
    d.attrs["said"] = 1
    return d


def test_a_small_table_is_sorted_exactly_as_pandas_does_it():
    """The site's own sort for small tables, against pandas' steady one: every kind of column, blanks, either way up, several at once, level ones in the order they came."""
    rnd, own = np.random.default_rng(24), pd.DataFrame.sort_values.__wrapped__
    quick = 0
    for _ in range(600):
        d = _frame(rnd, int(rnd.integers(0, 30)))
        by = [str(x) for x in rnd.choice(list(d.columns), int(rnd.integers(1, 4)), replace=False)]
        kw = dict(ascending=[bool(x) for x in rnd.random(len(by)) < .5])
        if rnd.random() < .3:
            kw["ignore_index"] = True
        was = d.copy()
        got = d.sort_values(by, **kw)
        pd.testing.assert_frame_equal(got, own(d, by, kind="stable", **kw))
        assert got.attrs == d.attrs
        quick += SS._quick(d, (by,), dict(kw, kind="stable")) is not None
        one = dict(ascending=kw["ascending"][0])
        pd.testing.assert_series_equal(d[by[0]].sort_values(**one), pd.Series.sort_values.__wrapped__(d[by[0]], kind="stable", **one))
        # (and the sorted one is its own: changing it leaves the table it came from as it was)
        got["whole"] = -1
        if len(got):
            got.iloc[0, got.columns.get_loc("part")] = 99.0
        pd.testing.assert_frame_equal(d, was)
    assert quick > 450
    assert SS._quick(_frame(rnd, 400), ("whole",), dict(kind="stable")) is None and SS._quick(_frame(rnd, 9), ("whole",), dict(kind="stable", key=abs)) is None
    with pytest.raises(TypeError):
        pd.DataFrame(dict(x=pd.Series([1, "a", None], dtype=object))).sort_values("x")


def test_a_players_rows_are_found_again_in_another_table_that_takes_its_place(season):
    """The quick look-up goes by where a table is in memory: one let go, and another in the same place, must never be given the first one's rows."""
    for k in range(40):
        t = season.batting.sample(frac=.3, random_state=k).reset_index(drop=True)
        for p in t.player.iloc[:3]:
            pd.testing.assert_frame_equal(BG.rows_of(season, t, "player", p), t[t.player == p])
        del t
        gc.collect()


def test_one_matchs_rows(season):
    c = season
    for mid in c.matches.match_id.iloc[::97]:
        for table in ("batting", "bowling", "innings", "fow", "matches"):
            t = getattr(c, table)
            pd.testing.assert_frame_equal(BG.of_match(c, table, mid), t[t.match_id == mid])
        b, w, team = c.batting, c.bowling, c.matches.home[c.matches.match_id == mid].iloc[0]
        pd.testing.assert_frame_equal(BG.of_match(c, "batting", mid, did_bat=True, team=team), b[(b.match_id == mid) & b.did_bat & (b.team == team)])
        pd.testing.assert_frame_equal(BG.of_match(c, "bowling", mid, balls=BG.ANY, innings_no=1), w[(w.match_id == mid) & (w.balls > 0) & (w.innings_no == 1)])


def _several(c):
    """Three sets of competitions, and players who have played in all of one."""
    m = c.matches
    sec = dict(zip(m.match_id, m.section))
    played: dict = {}
    for p, i in zip(c.batting.player.tolist(), c.batting.match_id.tolist()):
        played.setdefault(p, {}).setdefault(sec[i], 0)
    sets: dict = {}
    for p, s in played.items():
        if len(s) > 1:
            sets.setdefault(tuple(sorted(s)), []).append(p)
    return sorted(sets.items(), key=lambda x: (-len(x[0]), x[0]))[:3]


def test_everybodys_innings_of_several_formats_are_each_ones_put_together(season):
    c = season
    for secs, who in _several(c):
        d = pd.concat([LG.rows(c, s)["bat"] for s in secs], ignore_index=True)
        ids = tuple(c.matches.match_id[c.matches.section.isin(secs)])[::2]
        for some in (None, ids):
            here = d if some is None else d[d.match_id.isin(set(some))]
            assert BL.how_many(c, secs, some) == len(here)
            al = BL.everybodys(c, secs, some, "outs", BL.SEASON_PLACE, BL._outs)
            mine = BL.of_theirs(c, secs, who[0], some)
            pd.testing.assert_frame_equal(mine.reset_index(drop=True), here[here.player == who[0]].sort_values(["date", "match_id", "innings_no"], kind="stable").reset_index(drop=True))
            got = BL.usual(al, mine, "runs", "o", 3)
            for u, r in zip(got, mine.itertuples()):       # (what the usual batter came to there, counted again row by row)
                want = float("nan")
                for cols in BL.SEASON_PLACE:
                    x = here
                    for k in cols:
                        x = x[x[k] == getattr(r, k)]
                    if x.out.sum() >= 3:
                        want = x.runs.sum() / x.out.sum()
                        break
                assert u == pytest.approx(want, nan_ok=True)
        g = BL.finishers(c, secs)
        lo, hi = ({s: BL.FINISH[BL.kind(c, s)][i] for s in secs} for i in (0, 1))
        started = d[d.runs >= d.section.map(lo)]
        assert dict(zip(g.player, g.chances)) == started.groupby("player").size().to_dict()
        assert dict(zip(g.player, g.done)) == (started.runs >= started.section.map(hi)).groupby(started.player).sum().to_dict()
        assert list(zip(-g.gap, -g.chances, g.player)) == sorted(zip(-g.gap, -g.chances, g.player))


def test_the_luck_marks_of_several_formats_are_those_of_all_their_innings(season):
    c, seen = season, 0
    for secs, _ in _several(c):
        for side, table, group, measure in LG._EACH:
            d = pd.concat([LG.rows(c, s)[table] for s in secs], ignore_index=True)
            got = LG.trait_for(c, secs, side, group, measure)
            if d.empty or not d[group].notna().any():
                assert got is None
                continue
            want = RL.trait(LG.fair(LG.valued(d, measure), group)[["player", group, "y", "balls"]], group, "y", "balls" if measure == "economy" else None)
            assert got["players"] == want["players"] and got["own"].keys() == want["own"].keys() and got["mean"].keys() == want["mean"].keys()
            assert [got["tau2"], got["pooled"], *got["own"].values(), *got["mean"].values(), *got["se"].values()] == pytest.approx(
                [want["tau2"], want["pooled"], *want["own"].values(), *want["mean"].values(), *want["se"].values()], rel=1e-9, abs=1e-9)
            seen += want["players"] > 0
    assert seen > 10


def test_each_section_of_some_matches(season):
    c = season
    secs = list(dict.fromkeys(c.matches.section))[:3]
    whole = KEEP.ids_in(c, secs[0])
    some = tuple(whole) + tuple(KEEP.ids_in(c, secs[1]))[1:]
    assert KEEP.each_section(c, secs) == [(s, None) for s in secs]
    assert KEEP.each_section(c, secs, some) == [(secs[0], None), (secs[1], tuple(KEEP.ids_in(c, secs[1]))[1:]), (secs[2], ())]
    assert KEEP.ids_in(c, secs[0]) is whole and KEEP.set_in(c, secs[0]) == set(whole)
    assert KEEP.sections_of(c, some) == tuple(s for s in dict.fromkeys(c.matches.section) if s in secs[:2])


def test_only_the_last_few_of_the_heavy_sums_are_held(season):
    """24 December: getting every page ready held everybody's innings of every set of formats anybody had played, two gigabytes in each of four processes."""
    c, made = season, []
    most = KEEP.FEW["situations"]

    def ask(k):
        return KEEP.on_career(c, ("situations", f"set {k}"), lambda: made.append(k) or [k])
    for k in range(most + 3):
        assert ask(k) == [k]
    assert ask(most + 2) == [most + 2] and made == list(range(most + 3)), "one still held was made again"
    assert ask(3) == [3] and made == list(range(most + 3))        # (the oldest still there, now the latest asked for)
    ask("one more")
    assert ask(3) == [3] and 3 not in made[most + 3:]
    assert ask(0) == [0] and made[-1] == 0                        # (long gone: made again)
    held = [k for k in c.__dict__["_on_career"] if isinstance(k, tuple) and k[0] == "situations"]
    assert len(held) == most
    # and nothing the pages keep for every set of formats is left out of the list
    assert {"story_seasons", "duels_due", "duels", "spell_book", "every_score", "rows_by"} <= set(KEEP.FEW)


def test_an_answer_is_named_by_its_matches_fingerprint_not_by_all_of_them(season):
    """24 December: thousands of answers were each kept under a name of up to five thousand matches."""
    ids = tuple(season.matches.match_id)
    a, b = KEEP.short(("x", ids, "Kent")), KEEP.short(("x", tuple(list(ids)), "Kent"))
    assert a == b and len(repr(a)) < 80 and a[0] == "x" and a[2] == "Kent"
    assert KEEP.short(("x", ids[::-1], "Kent")) != a and KEEP.short(("x", ids[1:], "Kent")) != a
    assert KEEP.short(("x", frozenset(ids))) == KEEP.short(("x", frozenset(ids[::-1]))) != KEEP.short(("x", ids))
    for plain in ("x", ("x", "ODIs", ""), ("x", ("ODIs", "Tests")), ("x", ids[:KEEP.LONG])):
        assert KEEP.short(plain) == plain
    c = Career.build("Names", [(n, t.encode()) for n, t in list(season.texts.items())[:4]])
    assert C.kept(c, ("x", ids), lambda: 5) == 5 and C.ready(c, ("x", list(ids) and ids)) and C.held(c, ("x", ids)) == (True, 5)
    C.put(c, ("y", ids), 6)
    assert C.kept(c, ("y", ids), lambda: 7) == 6
    assert max(len(repr(k)) for k in c._kept["values"]) < 80


def test_answers_are_held_written_small_and_come_back_the_same(season, tmp_path):
    old = KEEP.DIR
    KEEP.DIR = tmp_path / "kept"
    try:
        c = Career.build("Small", [(n, t.encode()) for n, t in list(season.texts.items())[:4]])
        page = dict(rows=[dict(player=f"P {i}", runs=i, average=i / 3, none=None, day=pd.Timestamp("2026-07-01")) for i in range(900)], table=pd.DataFrame(dict(a=[1, 2], b=["x", None])))
        first = C.kept(c, ("player", "A", "ODIs", ""), lambda: page)
        assert first is page and C.kept(c, ("small",), lambda: [1]) == [1]
        assert C.save(c)
        box = c._kept
        assert type(box["values"][("player", "A", "ODIs", "")]) is C.Packed and box["values"][("small",)] == [1]
        again = C.kept(c, ("player", "A", "ODIs", ""), lambda: 1 / 0)
        assert again["rows"] == page["rows"] and again["table"].equals(page["table"])
        assert C.kept(c, ("player", "A", "ODIs", ""), lambda: 1 / 0) is again                     # (the last few stay opened)
        for i in range(C.OPEN + 5):
            C.put(c, ("other", i), C.Packed(C.written([i] * 9)))
            assert C.kept(c, ("other", i), lambda: 1 / 0) == [i] * 9
        assert len(box["open"]) == C.OPEN and ("player", "A", "ODIs", "") not in box["open"]
        # one that can't be written stays as it is, and never stops the rest
        C.kept(c, ("odd",), lambda: (lambda: 3))
        assert C.save(c) and C.kept(c, ("odd",), lambda: 1 / 0)() == 3
        two = Career.build("Small", [(n, t.encode()) for n, t in list(season.texts.items())[:4]])
        assert C.kept(two, ("player", "A", "ODIs", ""), lambda: 1 / 0)["rows"] == page["rows"] and not C.ready(two, ("odd",))
    finally:
        KEEP.DIR = old


def test_as_many_helpers_as_the_pc_has_cores_and_memory_for(monkeypatch):
    monkeypatch.delenv("STATS_PACK_HELPERS", raising=False)
    for cores, free, want in ((1, 30, 0), (2, 30, 1), (4, 30, 3), (8, 30, 7), (16, 30, 7), (8, 8, 4), (4, 3.9, 1), (4, 1.0, 1), (4, None, 3), (12, None, 3)):
        monkeypatch.setattr(warmers.os, "cpu_count", lambda n=cores: n)
        monkeypatch.setattr(warmers, "_free_memory", lambda f=free: f)
        assert warmers.helpers() == want, (cores, free)
    # and the bigger the career the more each needs (three helpers left 0.4 GB of 16 with 18,200 matches: 29 December)
    for matches, free, want in ((3100, 8, 4), (5365, 8, 3), (5365, 30, 7), (11570, 12, 3), (18200, 12, 2), (18200, 6, 0), (18200, 7, 1), (18200, None, 1)):
        monkeypatch.setattr(warmers.os, "cpu_count", lambda: 8)
        monkeypatch.setattr(warmers, "_free_memory", lambda f=free: f)
        assert warmers.helpers(matches) == want, (matches, free, warmers.helpers(matches))
    monkeypatch.undo()
    assert warmers._free_memory() is None or 0 < warmers._free_memory() < 5000


def test_a_tables_rows_and_a_columns_values_are_gone_through_exactly_as_pandas_does(season):
    """The quick way through rows and values (ccstats/quickrows.py), against pandas' own: the same kinds of row, the same values of the same kinds."""
    rnd, rows, values = np.random.default_rng(7), pd.DataFrame.itertuples.__wrapped__, pd.Series.__iter__.__wrapped__

    def same(a, b) -> bool:
        return a is b or (type(a) is type(b) and bool(a == b or (a != a and b != b)))
    for k in range(120):
        d = _frame(rnd, int(rnd.integers(0, 12)))
        if k % 3 == 0:
            d = d.assign(**{"odd name": 1, "class": 2.5, "kind": pd.Categorical(["x"] * len(d)), "pair": [(1, 2)] * len(d)})
        if k % 4 == 0:
            d = d.assign(big=pd.array([1] * len(d), dtype="Int64"), there=pd.Timestamp("2026-01-01", tz="UTC"), long=pd.Timedelta(1, "D"))
        if k % 5 == 0:
            d = d.set_index(["word", "whole"])
        if k % 7 == 0:
            d = d.iloc[:, :0]
        for kw in ({}, dict(index=False), dict(name=None), dict(index=False, name=None), dict(name="Row")):
            a, b = list(d.itertuples(**kw)), list(rows(d, **kw))
            assert len(a) == len(b)
            for x, y in zip(a, b):
                assert type(x).__name__ == type(y).__name__ and getattr(x, "_fields", 0) == getattr(y, "_fields", 0) and all(map(same, x, y))
        for c in range(d.shape[1]):
            s = d.iloc[:, c]
            assert len(list(s)) == len(s) and all(map(same, list(s), list(values(s))))
    for t in (season.batting, season.matches):
        assert all(all(map(same, x, y)) for x, y in zip(t.head(400).itertuples(), rows(t.head(400))))


@pytest.mark.parametrize("unit", ["s", "us", "ns"])
@pytest.mark.parametrize("n", [0, 1, 59, 60, 5000])
def test_a_column_of_dates_is_listed_exactly_as_pandas_lists_it(unit, n):
    """Each different day made once: the same values, NaT among them, of the same kind and in the same order as pandas' own list."""
    from ccstats import quickrows as QR
    rnd = np.random.default_rng(n)
    x = pd.Series(pd.to_datetime("2026-01-01") + pd.to_timedelta(rnd.integers(0, 900, n), unit="D")).astype(f"datetime64[{unit}]")
    x[rnd.random(n) < 0.05] = pd.NaT
    own = QR._days.__wrapped__(x.array)
    for got in (x.tolist(), list(x), [r.d for r in pd.DataFrame(dict(d=x)).itertuples()]):
        assert len(got) == n and all(type(a) is type(b) and (a is b is pd.NaT or (a == b and a.unit == b.unit and str(a) == str(b))) for a, b in zip(got, own))


def test_what_each_has_most_often(season):
    b = season.batting[season.batting.did_bat]
    want = b.groupby("player").position.agg(lambda s: int(s.mode().iloc[0])).to_dict()
    assert BG.most_often(b.player, b.position) == want and len(want) > 200
    assert BG.most_often(b.player[:0], b.position[:0]) == {}


def test_the_quick_tables_of_pairs_and_what_wins_are_the_plain_ones(season):
    """Bowlers together, what wins games and the wins to expect, against the plain ways they were worked out before."""
    from itertools import combinations

    from ccstats import players as PL
    from ccstats import teamplay as TP
    c = season
    for sec in list(dict.fromkeys(c.matches.section))[::3]:
        ids = set(c.matches.match_id[c.matches.section == sec])
        w = c.bowling[c.bowling.match_id.isin(ids) & (c.bowling.balls > 0)]
        got: dict = {}
        for (_, _, team), g in w.groupby(["match_id", "innings_no", "team"]):
            for a, b in combinations(sorted(g.itertuples(), key=lambda r: r.player), 2):
                x = got.setdefault((f"{a.player} & {b.player}", team), [0, 0, 0, 0])
                x[0], x[1], x[2], x[3] = x[0] + 1, x[1] + a.wickets + b.wickets, x[2] + a.runs + b.runs, x[3] + a.balls + b.balls
        t = PL.bowling_pairs(c, ids, min_innings=1)
        assert {(r.pair, r.team): [r.innings, r.wickets, r.runs, r.balls] for r in t.itertuples()} == got
        assert list(zip(-t.per_innings, t.economy)) == sorted(zip(-t.per_innings, t.economy))
        m = c.matches[c.matches.match_id.isin(ids) & (c.matches.winner != "")]
        fours = c.batting.groupby(["match_id", "team"]).fours.sum().to_dict()
        pairs = [(fours.get((i, a), 0), fours.get((i, b), 0)) for i, a, b in zip(m.match_id, m.winner, m.loser)]
        pairs = [(a, b) for a, b in pairs if a != b]
        r = PL.what_wins(c, ids).set_index("measure").loc["More fours"]
        assert (r.games, r.won_pct) == (len(pairs), pytest.approx(sum(a > b for a, b in pairs) / len(pairs) * 100))
        e = PL.expected_wins(c, ids).set_index("team")
        inn, g = c.innings[c.innings.match_id.isin(ids)], TP.games(c, ids)
        assert set(e.index) == set(g.team) and e.won.sum() == (g.outcome == "W").sum()
        assert e.expected_pct.between(0, 100).all() and len(inn)


def test_the_last_day_of_every_side_and_who_is_still_playing(season):
    from ccstats import stillplaying as SP
    m = season.matches
    for sec in m.section.unique():
        here = m[m.section == sec]
        assert SP.day_of(season, sec) == here.date.max()
        for team in list(dict.fromkeys(here.home))[:3]:
            assert SP.day_of(season, sec, team) == here[(here.home == team) | (here.away == team)].date.max()
        assert SP.day_of(season, sec, "Nobody") == here.date.max()
    assert SP.day_of(season, "Nowhere") == m.date.max()
    who = SP.playing(season, "ODIs", "England")
    assert isinstance(who, frozenset) and set(season.batting.player[season.batting.team == "England"]) <= who


def test_the_badges_of_every_competition_are_those_of_all_its_matches_at_once(season):
    """Each competition's badges are kept on their own and put together: the same rows, in the same order, as every match gone through at once; and a hundred on debut is what the
    cards say: the first game for the side there, when the side had played three or more there before."""
    from ccstats import playerdeep as PD
    m = season.matches
    every = PD.achievements(season)
    pd.testing.assert_frame_equal(every, PD._achievements(season, m.match_id))
    assert len(every) > 50 and every.badge.nunique() > 8
    for ids in (m.match_id[m.section == "Tests"], set(m.match_id[m.section.isin(["Tests", "T20 Blast", "ODIs"])]), list(m.match_id)[::3]):
        pd.testing.assert_frame_equal(PD.achievements(season, ids), PD._achievements(season, ids))
    assert PD.achievements(season, []).empty and list(PD.achievements(season, []).columns) == list(every.columns)
    day, sec = dict(zip(m.match_id, m.date)), dict(zip(m.match_id, m.section))
    b = season.batting
    games: dict = {}
    for i, t in set(zip(b.match_id, b.team)):
        games.setdefault((t, sec[i]), []).append(day[i])
    seen: dict = {}
    for t in (b, season.bowling):
        for i, p, side in zip(t.match_id, t.player, t.team):
            k = (p, side, sec[i])
            seen[k] = min(seen.get(k, (day[i], i)), (day[i], i))
    runs = {(r.match_id, r.player, r.team) for r in b[b.runs >= 100].itertuples()}
    want = {(p, i) for (p, side, s), (d, i) in seen.items() if (i, p, side) in runs and sum(x < d for x in games[side, s]) >= 3}
    got = every[every.badge == "Hundred on debut"]
    assert set(zip(got.player, got.match_id)) == want


def test_who_won_and_how_strong_each_side_is_counted_in_one_go(season):
    from ccstats import analysis as A
    from ccstats import players as PL
    for ids in (season.matches.match_id, season.matches.match_id[season.matches.section == "ODIs"]):
        m = season.matches[season.matches.match_id.isin(ids)]
        out = PL._outcomes(season, ids)
        assert type(out) is dict and len(out) == 2 * len(m)
        d = season.batting[season.batting.match_id.isin(ids)][["match_id", "team"]].drop_duplicates()
        assert [out[k] for k in zip(d.match_id, d.team)] == PL._result_of(season, d).tolist()
        strong = A.team_strength(season, ids)
        assert set(strong) == set(m.home) | set(m.away)
        for team in list(strong)[:8]:
            mine = m[(m.home == team) | (m.away == team)]
            assert strong[team] == ((mine.winner == team).sum() + 2) / (mine.result_type.isin(["win", "draw"]).sum() + 4) * 100          # (won out of won, lost and drawn)


def test_only_two_careers_of_past_days_are_held(season):
    """Each is a copy of every table: looking back at 55 plans held 55 of them, close to two gigabytes (24 December)."""
    from ccstats import asof
    days = sorted(season.matches.date.dropna().unique())[20:80:10]
    for d in days:
        assert asof.before(season, d).matches.date.max() < pd.Timestamp(d)
    held = [k for k in season._on_career if isinstance(k, tuple) and k and k[0] == "as_of"]
    assert len(held) == KEEP.FEW["as_of"] == 2 and asof.before(season, days[-1]) is asof.before(season, days[-1])


def test_a_look_back_at_a_plan_is_kept_until_something_it_rests_on_changes(tmp_path):
    """The same as worked out afresh; not worked out again after a match in another kind of cricket (after every new match each of the last five plans in every competition was,
    16 seconds of one page); worked out again after one in its own competition, or an earlier one anywhere (the eleven suggested that day goes by them all)."""
    import longcareer as LC
    from ccstats import matchplan as MP
    cards = [(n, t.encode()) for n, t in LC.generate(seasons=1)]

    def build(some):
        c = Career.build("Plans", some)
        c.count_fielding = False
        return c
    old = KEEP.DIR
    KEEP.DIR = tmp_path / "kept"
    KEEP.reset()
    asked, real = [], MP._plan_review
    try:
        MP._plan_review = lambda c, i, t, f=None: asked.append(i) or real(c, i, t, f)
        whole = build(cards)
        m = whole.matches.sort_values(["date", "match_id"])
        mine = m[m.section == "T20 Blast"].iloc[-2]                                                    # (its plan, and one match of the competition after it)
        after = m[m.date > mine.date]
        other, own, early = after[after.section == "Ranji Trophy"], after[after.section == "T20 Blast"], m[(m.date < mine.date) & (m.section == "Tests")]
        plan = lambda c: MP.plan_review(c, mine.match_id, mine.home, C.aim_fits(c))   # noqa: E731
        first = plan(whole)
        assert first and first["points"] and asked == [mine.match_id]
        assert first == real(whole, mine.match_id, mine.home, C.aim_fits(whole))
        for gone, again in ((other, 0), (own, 1), (early, 1)):
            assert len(gone), again
            asked.clear()
            KEEP.reset()
            c = build([x for x in cards if x[0] != gone.iloc[-1].source])
            got = plan(c)
            assert len(asked) == again, (gone.iloc[-1].section, asked)
            assert got == real(c, mine.match_id, mine.home, C.aim_fits(c))
    finally:
        MP._plan_review, KEEP.DIR = real, old
        KEEP.reset()


def test_a_sum_by_competition_is_worked_out_again_only_where_there_is_something_new(tmp_path):
    """keep.by_groups (the stands, the marks and the rankings go through it): every competition's in one go the first time, then only that of the competition with the new
    match; one asked for alone is that one; read back after a restart; and always what the matches themselves say."""
    import longcareer as LC
    cards = [(n, t.encode()) for n, t in LC.generate(seasons=1)]
    asked: list = []

    def groups(c):
        return {s: list(d.match_id) for s, d in c.matches.groupby("section", observed=True)}

    def runs(c, ids):
        return int(c.batting.runs[c.batting.match_id.isin(ids)].sum())

    def ask(c, kind="runs", want=None):
        own = groups(c)

        def make(gs):
            asked.append(sorted(gs))
            return {g: runs(c, own[g]) for g in gs}
        asked.clear()
        got = KEEP.by_groups(c, kind, own, make, ("ccstats.marks",), want=want)
        assert got == ({g: runs(c, ids) for g, ids in own.items()} if want is None else runs(c, own[want]))
        return [x for x in asked]
    old = KEEP.DIR
    KEEP.DIR = tmp_path / "kept"
    KEEP.reset()
    try:
        whole = Career.build("Groups", cards)
        every = sorted(groups(whole))
        assert len(every) > 5
        last = {s: d.source.iloc[-1] for s, d in whole.matches.sort_values(["date", "match_id"]).groupby("section", observed=True)}
        without = lambda *secs: Career.build("Groups", [x for x in cards if x[0] not in {last[s] for s in secs}])      # noqa: E731 - (as it stood before the last match in each of these)
        assert ask(without("Ranji Trophy")) == [every]                          # the first time: all in one go
        assert ask(whole) == [["Ranji Trophy"]] and ask(whole) == []             # a match there: that one alone, once
        KEEP.reset()
        assert ask(Career.build("Groups", cards)) == []                          # the program opened again: nothing
        many = every[:4]
        assert ask(without(*many)) == [many]                                     # several at once: those, in one go
        assert ask(whole, "others", want="Tests") == [every]                     # one asked for while none is there: all in one go, as another will be next
        assert ask(without("ODIs"), "others", want="ODIs") == [["ODIs"]] and ask(without("ODIs", "Tests"), "others", want="ODIs") == []
    finally:
        KEEP.DIR = old
        KEEP.reset()


def test_a_match_the_game_never_dated_goes_by_the_time_it_is_put_beside(season):
    """What a match is known by holds when it was played (the order of play goes by it): one with no file time (an upload) by the time it's put beside, so giving it that very
    time changes nothing, and another time changes that match, never another."""
    m = season.matches.sort_values(["date", "match_id"]).reset_index(drop=True)
    at = {s: 1_700_000_000.0 + 60 * i for i, s in enumerate(m.source)}
    upload, i = m.source[40], m.match_id[40]

    def prints(times):
        c = Career.build("Times", [])
        for t in KEEP.TABLES:
            setattr(c, t, getattr(season, t))
        c.times = times
        return KEEP.match_prints(c)
    none = prints({})
    assert set(none) == set(m.match_id)
    bare = prints({k: v for k, v in at.items() if k != upload})
    beside = prints(at | {upload: at[m.source[39]]})          # (the newest one dated on or before it)
    assert bare == beside
    moved = prints(at | {upload: at[upload] + 1})
    assert {k for k in moved if moved[k] != bare[k]} == {i}
    assert all(none[k] != bare[k] for k in none)

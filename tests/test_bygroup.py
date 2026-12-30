"""The speed work of 24 December: the quick ways give the very same answers as the plain ones they stand in for, and the slow kinds they replaced can't come back."""

from __future__ import annotations

import ast
import random
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ccstats import fastisin
from ccstats import partnerships as P
from ccstats import whobatted as W
from ccstats.bygroup import each, of_player
from ccstats.loader import Career

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def career():
    import longcareer as LC
    c = Career.build("A season", [(n, t.encode()) for n, t in LC.generate(seasons=1)])
    c.count_fielding = False
    return c


def test_each_is_groupby(career):
    b = career.batting.sample(frac=1, random_state=3)
    b.loc[b.index[:7], "player"] = None                                    # (rows with nobody's name are left out by both)
    got = [(k, a.tolist(), z.tolist()) for k, a, z in each(b, "player", "runs", "match_id")]
    assert got == [(k, g.runs.tolist(), g.match_id.tolist()) for k, g in b.groupby("player")]
    assert list(each(b.iloc[:0], "player", "runs")) == []


@pytest.mark.parametrize("table,only", [("batting", ""), ("batting", "did_bat"), ("batting", "out"), ("bowling", ""), ("bowling", "balls")])
def test_a_players_rows_are_theirs(career, table, only):
    t, m = getattr(career, table), career.matches
    some = set(m.match_id.iloc[::3])
    for p in [*random.Random(2).sample(sorted(set(career.batting.player)), 25), "nobody"]:
        for ids in (None, some, list(some), m.match_id.iloc[:9]):
            plain = t[t.player == p]
            plain = plain if ids is None else plain[plain.match_id.isin(set(ids))]
            plain = plain[plain[only].astype(float) > 0] if only else plain
            pd.testing.assert_frame_equal(of_player(career, table, p, ids, only=only), plain)


def test_text_columns_as_pandas_goes_through_them():
    """`for x in <a text column>` and `isin`, against pandas' own way, with missing values, repeats, other kinds of thing among them, and columns in several pieces."""
    pytest.importorskip("pyarrow")          # (the program itself has none: text is Python's own there, and there is nothing to turn)
    A = pd.Series(["x"]).array.__class__
    plain_iter, plain_isin = A.__iter__.__wrapped__, A.isin.__wrapped__
    columns = [pd.Series(["a", None, "b", "é", "a"]), pd.Series([], dtype="str"), pd.concat([pd.Series(["x"]), pd.Series([None, "y"])]), pd.Series(["a", None], dtype="string"),
               pd.Series(["a", None, "c"])[::-1], pd.Series(["a"] * 5)[1:3]]
    for s in columns:
        a, b = list(plain_iter(s.array)), list(s)
        assert len(a) == len(b) and all(x is y or x == y for x, y in zip(a, b)), (a, b)
    many = [f"m{i % 700}" for i in range(5000)]
    s = pd.Series([*many[:900], None, "", "é"])
    for among in (set(many), many, pd.Series(many), pd.Series(many[:50]), np.array(many, dtype=object), [None, "m1"], [np.nan, "é"], [pd.NA], [1, "m2", None, 2.5], [1, 2], [], pd.Series([], dtype="str"),
                  pd.Index(many[:80]), ("",), pd.concat([pd.Series(many[:50]), pd.Series(many[50:90])]), pd.Categorical(many[:90])):
        vals = among if hasattr(among, "dtype") else pd.array(list(among), dtype=object)
        assert (s.array.isin(vals) == plain_isin(s.array, vals)).all(), among
    assert fastisin._DONE


# ---------------------------------------------------------------- who batted together: against looking at every order there is
def _fits(runs, spans, stand_runs) -> bool:
    """Can every batter's runs be shared out over the stands they batted in? Each stand from the batter who leaves soonest."""
    left = list(runs)
    for k, cap in enumerate(stand_runs):
        for _, i in sorted((spans[i][1], i) for i in range(len(runs)) if spans[i][0] <= k <= spans[i][1]):
            take = min(cap, left[i])
            left[i], cap = left[i] - take, cap - take
        if any(left[i] for i in range(len(runs)) if spans[i][1] == k):
            return False
    return not any(left)


def _slowly(card, fall, total, most) -> list[tuple]:
    """Every order of dismissals that fits, each looked at only once every wicket is placed."""
    n, wkts, bounds = len(card), len(fall), [0, *fall, total]
    stand_runs, found = [max(0, bounds[k + 1] - bounds[k]) for k in range(wkts + 1)], []

    def go(k, crease, nxt, enter, gone):
        if len(found) >= most:
            return
        if k == wkts:
            if not any(card[i][1] for i in crease) and not any(card[i][1] for i in range(nxt, n)):
                leave = {i: w for w, i in enumerate(gone)}
                if _fits([card[i][0] for i in range(nxt)], [(enter[i], leave.get(i, wkts)) for i in range(nxt)], stand_runs):
                    found.append(tuple(gone))
            return
        if len(crease) == 2:
            for x in crease:
                if card[x][1]:
                    rest = [i for i in crease if i != x] + ([nxt] if nxt < n else [])
                    go(k + 1, rest, min(nxt + 1, n) if nxt < n else nxt, {**enter, nxt: k + 1}, gone + [x])
    if n >= 2:
        go(0, [0, 1], 2, {0: 0, 1: 0}, [])
    return found


def test_the_orders_that_fit_are_all_of_them(career):
    """Up to seven wickets, so that looking at every order there is stays quick; the same orders, in the same order, and so the same stands named."""
    fow = career.fow.sort_values(["match_id", "innings_no", "wicket"]).groupby(["match_id", "innings_no"]).score.apply(list).to_dict()
    did = career.batting[career.batting.did_bat].sort_values(["match_id", "innings_no", "position"])
    seen = 0
    for (mid, no), g in did.groupby(["match_id", "innings_no"]):
        fall = fow.get((mid, no), [])
        if not 1 <= len(fall) <= 7 or int(g.out.sum()) != len(fall) or fall != sorted(fall):
            continue
        total = int(career.innings[(career.innings.match_id == mid) & (career.innings.innings_no == no)].runs.iloc[0])
        card = [(int(r), bool(o)) for r, o in zip(g.runs, g.out)]
        for most in (3, W.MOST):
            assert W.orders(card, fall, total) == _slowly(card, fall, total, W.MOST) if most == W.MOST else True
        names = g.player.tolist()
        want: list[set] = [set() for _ in range(len(fall) + 1)]
        for gone in _slowly(card, fall, total, P.MAX_SOLUTIONS):
            for k, both in enumerate(W._pairs(gone, len(card), True)):
                if both and (k < len(fall) or both):
                    want[k].add(tuple(sorted(names[i] for i in both)))
        assert P._solve([(p, *c) for p, c in zip(names, card)], fall, total) == [next(iter(x)) if len(x) == 1 else None for x in want], (mid, no)
        seen += 1
    assert seen > 40


# ---------------------------------------------------------------- the slow kind that can't come back
def _again(path: Path) -> list[str]:
    """Where a comprehension works out a list or a set of a table's column again for every item, though nothing in it changes from one to the next."""
    out = []
    loops = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    named = lambda gens: {n.id for g in gens for n in ast.walk(g.target) if isinstance(n, ast.Name)}   # noqa: E731
    for x in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(x, loops):
            continue
        for part in [i for g in x.generators for i in g.ifs] + ([x.elt] if hasattr(x, "elt") else [x.key, x.value]) + [g.iter for g in x.generators[1:]]:
            for c in ast.walk(part):
                if not isinstance(c, ast.Call):
                    continue
                f, inner = c.func, named([g for q in ast.walk(c) if isinstance(q, loops) for g in q.generators])
                if {n.id for n in ast.walk(c) if isinstance(n, ast.Name)} & (named(x.generators) | inner):
                    continue
                made = isinstance(f, ast.Name) and f.id in ("set", "sorted", "list", "dict", "frozenset") and c.args and any(isinstance(n, ast.Attribute) for n in ast.walk(c.args[0]))
                if made or isinstance(f, ast.Attribute) and f.attr in ("unique", "tolist", "isin", "set_index", "merge", "sort_values", "nunique", "value_counts", "groupby", "to_dict", "itertuples"):
                    out.append(f"{path.name}:{c.lineno}: {ast.unparse(c)[:80]}")
    return out


def test_nothing_is_worked_out_again_for_every_item_of_a_loop():
    """24 December: `[i for i in ids if i in set(then.matches.match_id)]` made the same set five thousand times over: 26 of the 55 seconds the prediction record took."""
    bad = [w for p in [*(ROOT / "ccstats").glob("*.py"), *(ROOT / "server").glob("*.py")] for w in _again(p)]
    assert not bad, "\n".join(bad)


def test_which_team_played_last_and_where_is_what_going_through_every_match_says(career):
    """Every ask of every page wants to know it (an open page twice a second while it's worked out): all the teams' in one go, against each one's looked for on its own."""
    import copy

    from ccstats import myteam as MT
    from ccstats.records import played_order
    from server import myteam as SM
    other = copy.copy(career)          # (saved by the game in another order than they were played in)
    for k in [k for k in vars(other) if k.startswith("_")]:
        del other.__dict__[k]
    r = random.Random(5)
    # (by their dates give or take a few weeks: times that say nothing of the order are passed over since 30 December, and the dates taken)
    days = (career.matches.date - career.matches.date.min()).dt.days
    other.times = {x: 1_800_000_000 + (d + r.randrange(-25, 26)) * 86400 + r.randrange(80000) for x, d in zip(career.matches.source, days)}
    for c in (career, other):
        o = played_order(c)
        teams = sorted(set(o.home) | set(o.away))
        last = {}
        for t in [*teams, "Nobody XI"]:
            own = o[(o.home == t) | (o.away == t)]
            assert MT.sections_of(c, t) == list(dict.fromkeys(own.section[::-1]))
            got = MT.last_game(c, t)
            if own.empty:
                assert got is None
                continue
            pd.testing.assert_series_equal(got, own.iloc[-1])
            last[t] = own.index[-1]
        assert SM.teams_by_latest(c, [*teams, "Nobody XI"]) == sorted(last, key=last.get, reverse=True)
    assert [MT.last_game(career, t).match_id for t in teams] != [MT.last_game(other, t).match_id for t in teams]
    other.times = dict(career.times)              # (the same matches with other times: never what was found for the ones before)
    assert [MT.last_game(career, t).match_id for t in teams] == [MT.last_game(other, t).match_id for t in teams]


def test_one_value_of_a_saved_file_is_that_value(tmp_path):
    from ccstats.local import read_json
    f = tmp_path / "x.json"
    f.write_text('{"name": "Mine", "notes": {"a": [1, 2]}}')
    for _ in range(2):          # (read, then from memory)
        assert read_json(f, only="name") == "Mine" and read_json(f, only="notes") == {"a": [1, 2]}
        read_json(f, only="notes")["a"].append(3)          # (the caller's own copy)
        read_json(f)["name"] = "Yours"
    assert read_json(f) == {"name": "Mine", "notes": {"a": [1, 2]}}
    with pytest.raises(KeyError):
        read_json(f, only="nothing")

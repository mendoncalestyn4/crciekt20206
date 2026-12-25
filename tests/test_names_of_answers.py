"""Every answer the site keeps is kept under a name, and the name must say everything it's made from: what's missing from it makes one page come back for another. Found on 24 December,
five at once: Rankings went on marking the players of a team you had left, a competition's only season read "every season" (or the other way round) on Record books and Hall of fame,
whichever was opened first, and one sum was named by a table's place in the computer's memory, which another table can be given once that one is gone.

The first test reads the code for the kind: for each answer kept (cache.kept, keep.on_career, playerpage.kept_ids, progress.progressive) it lists what its making uses that its name
doesn't mention. Each on the list tests/answers_reviewed.json was looked at and follows from what the name does say (the matches of a competition that's named, say). A new one
fails: put it in the name, or, when it follows from the name, on the list."""

from __future__ import annotations

import ast
import builtins
import json
from pathlib import Path

import pytest

from ccstats import byinnings as BI
from ccstats import keep as KEEP
from ccstats.loader import Career
from serverkit import FIXTURES
from server import leaderspage as LP
from server import playerpage as PP
from server import teampage as TP

ROOT = Path(__file__).resolve().parent.parent
REVIEWED = ROOT / "tests" / "answers_reviewed.json"
KEEPERS = ("kept", "on_career", "kept_ids", "progressive")


def _names(n) -> set[str]:
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}


def _unsaid(text: str) -> set[tuple[str, str]]:
    """(the first word of an answer's name, something its making uses that the name doesn't mention), for every answer kept in this code."""
    tree, out = ast.parse(text), set()
    top = {t.id for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign)) for t in ast.walk(n) if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store)}
    top |= {n.name for n in tree.body if hasattr(n, "name")} | {a.asname or a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        inner = {n.name: n for n in ast.walk(fn) if isinstance(n, ast.FunctionDef) and n is not fn}
        for c in (n for n in ast.walk(fn) if isinstance(n, ast.Call)):
            called = c.func.id if isinstance(c.func, ast.Name) else c.func.attr if isinstance(c.func, ast.Attribute) else ""
            make = next((a for a in c.args[2:] if isinstance(a, ast.Lambda)), None) or next((inner[a.id] for a in c.args[2:] if isinstance(a, ast.Name) and a.id in inner), None)
            if called not in KEEPERS or make is None:
                continue
            key = c.args[1]
            said = _names(key)
            if isinstance(key, ast.Name):           # (a name put together a line or two before)
                said |= {x for a in ast.walk(fn) if isinstance(a, ast.Assign) and any(isinstance(t, ast.Name) and t.id == key.id for t in a.targets) for x in _names(a.value)}
            said |= {x for d in make.args.defaults for x in _names(d) if x in said}
            body = make.body if isinstance(make, ast.Lambda) else ast.Module(make.body, [])
            own = {a.arg for a in make.args.args} | {x.id for x in ast.walk(body) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
            own |= {a.arg for x in ast.walk(body) if isinstance(x, (ast.Lambda, ast.FunctionDef)) for a in x.args.args} | {x.name for x in ast.walk(body) if isinstance(x, (ast.FunctionDef, ast.ExceptHandler))}
            word = next((x.value for x in ast.walk(key) if isinstance(x, ast.Constant) and isinstance(x.value, str)), ast.unparse(key)[:40])
            out |= {(word, x) for x in _names(body) - own - top - said - set(dir(builtins)) - set(inner) - {"career", "c", "self"}}
    return out


def test_an_answers_name_says_all_it_is_made_from():
    reviewed = {(f, w, x) for f, words in json.loads(REVIEWED.read_text(encoding="utf-8")).items() for w, xs in words.items() for x in xs}
    found = {(f.relative_to(ROOT).as_posix(), w, x) for d in ("server", "ccstats") for f in sorted((ROOT / d).glob("*.py")) for w, x in _unsaid(f.read_text(encoding="utf-8"))}
    assert len(found) > 50
    new = sorted(found - reviewed)
    assert not new, f"not in the name of the answer they go into (or, when they follow from it, on tests/answers_reviewed.json): {new}"
    assert not reviewed - found, f"no longer in the code, take them off the list: {sorted(reviewed - found)}"
    # (and it sees the mistake)
    assert _unsaid("def g(*a): pass\ndef f(career, mine, what):\n    return kept(career, ('rank', what), lambda: g(career, what, mine))") == {("rank", "mine")}


def test_nothing_is_kept_by_its_place_in_memory():
    """`id(x)` in a name is only right while x itself is held with the answer (another thing can be given its place once it's gone): bygroup's rows look whether it's the very same
    table, and the book of spells holds its own."""
    found = set()
    for f in [*(ROOT / "server").glob("*.py"), *(ROOT / "ccstats").glob("*.py")]:
        for c in (n for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))) if isinstance(n, ast.Call)):
            called = c.func.id if isinstance(c.func, ast.Name) else c.func.attr if isinstance(c.func, ast.Attribute) else ""
            if called in KEEPERS and len(c.args) > 1 and any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == "id" for x in ast.walk(c.args[1])):
                found.add((f.name, next(x.value for x in ast.walk(c.args[1]) if isinstance(x, ast.Constant))))
    assert found == {("bygroup.py", "rows_by"), ("byinnings.py", "spell_book")}


@pytest.fixture(scope="module")
def season():
    import longcareer as LC
    c = Career.build("Names", [(n, t.encode()) for n, t in LC.generate(seasons=1)])
    c.count_fielding = False
    return c


def test_a_competitions_only_season_reads_as_that_season_and_all_of_them_as_all(season):
    """Its matches are the same either way; the words aren't, and the races to a landmark are shown only for the whole of it. Whichever was opened first came back for the other."""
    m = season.matches
    sec = next(s for s in m.section.value_counts().index if m.season[m.section == s].nunique() == 1)
    year = str(m.season[m.section == sec].iloc[0])
    for page, words in ((lambda q: LP.records_page(season, q, []), "timeline"), (lambda q: LP.hall_page(season, dict(q, tab=LP.HALL_TABS[1]), []), None),
                        (lambda q: LP.hall_page(season, dict(q, tab=LP.HALL_TABS[2]), []), None)):
        both = {}
        for first in ("", year):
            season.__dict__.pop("_kept", None)
            for y in (first, year if not first else ""):
                both.setdefault(y, []).append(json.dumps(page(dict(section=sec, season=y)), sort_keys=True, default=str))
        assert all(a == b for a, b in both.values()), "it goes by which was opened first"
        assert both[""][0] != both[year][0]


def test_rankings_mark_the_players_of_your_teams_as_they_are_now():
    import longcareer as LC
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    page = lambda sec, mine: LP.rankings_page(c, dict(section=sec), list(mine))   # noqa: E731
    sec = "Ranji Trophy"
    sides = sorted({r["team"] for r in page(sec, [])["rows"]})
    assert len(sides) > 1
    marked = lambda mine: json.dumps(page(sec, mine), sort_keys=True, default=str)   # noqa: E731
    a, b = marked(sides[:1]), marked(sides[1:2])
    assert a != b and a == marked(sides[:1]) and marked([]) not in (a, b)


def test_your_teams_on_a_page_are_the_ones_that_play_there(season):
    """The one that played there last first; a match of another side of yours elsewhere changes nothing, so the pages got ready before it are the ones opened after it (24 December:
    kept under your teams in the order they had played last anywhere, they were worked out again when opened)."""
    from ccstats.records import played_order
    o = played_order(season)
    secs = list(o.section.value_counts().index[:4])
    sides = sorted({o.home[o.section == s].iloc[0] for s in secs} | {o.away[o.section == secs[0]].iloc[-1]})
    for s in secs:
        d = o[o.section == s]
        last = {t: max(d.index[(d.home == t) | (d.away == t)], default=None) for t in sides}
        want = sorted((t for t in sides if last[t] is not None), key=lambda t: -last[t])
        got = TP.yours(season, [s], sides)
        assert sorted(got) == sorted(want) and [last[t] for t in got] == [last[t] for t in want]
        assert got == TP.yours(season, [s], sides[::-1])                       # (whatever order your teams come in)
    assert TP.yours(season, secs[:1], ["Nobody FC"]) == [] == TP.yours(season, [], sides)


def test_an_average_never_stands_below_itself(season):
    """A player's impact was ranked by their own average added up in another order than everybody's: a hair above itself, it put them one place too low (six pages in one batch of the
    owner's matches, 24 December). Counted here from the rounded averages of everybody with as many matches."""
    from ccstats import playerdeep as PD
    looked = 0
    for sec in ("T20 Blast", "Ranji Trophy", "ODIs"):
        mi = PD.match_impact(season, season.matches.match_id[season.matches.section == sec])
        assert (mi.impact == mi.impact.round(9)).all() and (mi.bat == mi.bat.round(9)).all()
        g = mi.groupby("player").impact
        mean, size = g.mean().round(6), g.size()
        for p in mean.index[::3]:
            need = min(3, size[p])
            rank = int((mean[size >= need] > mean[p]).sum()) + 1
            assert f"number {rank} of the {int((size >= need).sum()):,} " in PP._impact(mi.sample(frac=1, random_state=3), p, "t20")["shows"], (sec, p)
            looked += 1
    assert looked > 100


def test_the_usual_of_a_set_of_spells_is_never_another_sets(season):
    """The usual share of dot balls was kept under the table's place in memory, and outlived the table."""
    m = season.matches
    sec = next(s for s in m.section.unique() if m.format[m.section == s].iloc[0] in ("T20", "T20I"))
    ids = list(m.match_id[m.section == sec])
    who = season.bowling[season.bowling.match_id.isin(ids)].player.value_counts().index[0]
    whole = BI.dots(season, ids, who, "t20")
    mine = set(season.bowling.match_id[(season.bowling.player == who) & season.bowling.match_id.isin(ids)])
    few = [i for i in ids if i in mine][:3]
    for _ in range(12):                      # (table after table made and let go)
        a, b = BI.dots(season, few, who, "t20"), BI.dots(season, ids, who, "t20")
        fresh = Career.build("Names", [])
        for t in KEEP.TABLES:
            setattr(fresh, t, getattr(season, t))
        assert a.equals(BI.dots(fresh, few, who, "t20")) and b.equals(whole)

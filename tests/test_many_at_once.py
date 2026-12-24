"""Pages asked for at the very same moment (25 December): the site gets its pages ready while others are opened, and several of them use the same small memories. One page in thirteen thousand
of the owner's career stopped with "dictionary changed size during iteration": two were tidying the same one. Whatever is asked for at once must be answered, with the very numbers it has
when it's asked for alone."""

from __future__ import annotations

import ast
import json
import random
import sys
import threading
import time
from pathlib import Path

import pytest

from ccstats import keep as KEEP
from ccstats.few import Few
from serverkit import FIXTURES, Live, make_pc

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def career():
    from ccstats.loader import Career
    return Career.build("t", [(p.name, p.read_bytes()) for p in FIXTURES])


@pytest.fixture
def often():
    """The computer changes from one page to another every few steps instead of two hundred times a second: what would clash once in a week clashes within the test."""
    was = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    yield
    sys.setswitchinterval(was)


def _at_once(jobs: list, ways: int = 12) -> list:
    """Every job done by `ways` workers at once: [(answer, error)] in the jobs' order."""
    out, turn, lock = [(None, None)] * len(jobs), iter(range(len(jobs))), threading.Lock()
    begin = threading.Barrier(ways)

    def work():
        begin.wait()
        while True:
            with lock:
                i = next(turn, None)
            if i is None:
                return
            try:
                out[i] = (jobs[i](), None)
            except Exception as e:      # noqa: BLE001 - it's what this looks for
                out[i] = (None, f"{type(e).__name__}: {e}")
    crowd = [threading.Thread(target=work) for _ in range(ways)]
    [t.start() for t in crowd]
    [t.join() for t in crowd]
    return out


def _tidies(tree: ast.AST):
    """Every place that takes the first of a dict out of it (`d.pop(next(iter(d)))`, `del d[next(iter(d))]`), with the `with` blocks round it."""
    def first_of(n) -> bool:
        return isinstance(n, ast.Call) and getattr(n.func, "id", "") == "next" and n.args and isinstance(n.args[0], ast.Call) and getattr(n.args[0].func, "id", "") == "iter"

    def go(n, held):
        if isinstance(n, ast.With):
            held = held + [ast.unparse(i.context_expr) for i in n.items]
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "pop" and n.args and first_of(n.args[0]):
            yield n.lineno, held
        if isinstance(n, ast.Delete) and any(isinstance(t, ast.Subscript) and first_of(t.slice) for t in n.targets):
            yield n.lineno, held
        for c in ast.iter_child_nodes(n):
            yield from go(c, held)
    yield from go(tree, [])


def test_a_shared_memory_is_only_tidied_by_one_page_at_a_time():
    """In the whole code: a dict that is kept short is tidied under a lock (ccstats/few.py does it)."""
    loose = [f"{f.relative_to(ROOT)}:{line}" for d in ("ccstats", "server") for f in sorted((ROOT / d).glob("*.py")) for line, held in _tidies(ast.parse(f.read_text(encoding="utf-8")))
             if not any("lock" in h.lower() for h in held)]
    assert not loose, loose
    assert list(_tidies(ast.parse("while len(d) > 3:\n    d.pop(next(iter(d), None), None)"))) == [(2, [])]            # (the way it was is seen)


def test_the_last_few_kept_by_many_at_once(often):
    few = Few(5)

    def one(i):
        for k in range(300):
            assert few.put((i, k), i * k) == i * k
            got = few.get((i, k))
            assert got in (i * k, None)
    assert [e for _, e in _at_once([lambda i=i: one(i) for i in range(12)]) if e] == []
    assert len(few) == 5


def test_one_players_rows_asked_for_by_many_at_once(often, career):
    """(What clashed: each page asks for its player's rows under a few lists of matches, and the last two dozen are held.)"""
    from ccstats.bygroup import of_player
    b = career.batting
    names = b.player.value_counts().index[:40].tolist()
    lists = [tuple(career.matches.match_id[i::7]) for i in range(7)] + [None]
    want = {(p, i): b[(b.player == p) & (b.match_id.isin(ids) if ids is not None else True)].runs.tolist() for p in names for i, ids in enumerate(lists)}

    def one(k):
        rnd = random.Random(k)
        for _ in range(400):
            p, i = rnd.choice(names), rnd.randrange(len(lists))
            assert of_player(career, "batting", p, lists[i]).runs.tolist() == want[p, i], (p, i)
    assert [e for _, e in _at_once([lambda k=k: one(k) for k in range(12)]) if e] == []


def test_every_page_asked_for_at_the_same_moment_says_what_it_says_alone(tmp_path, often, monkeypatch):
    """A made-up PC asked for its pages one at a time, and another with the same scorecards asked for all of them by twelve at once, some of them by several."""
    from server.app import create_app
    monkeypatch.setattr(KEEP, "DIR", None)              # (nothing one of them worked out is read by the other)
    sys.path.insert(0, str(ROOT / "tools"))
    import walk
    alone = Live(create_app(make_pc(tmp_path / "a", team="India", files=FIXTURES)[0], watch_every=0))
    crowd = Live(create_app(make_pc(tmp_path / "b", team="India", files=FIXTURES)[0], watch_every=0))
    try:
        career = alone.app.state.site.career()
        rnd = random.Random(7)
        names = sorted(career.batting.player.unique())
        secs = list(dict.fromkeys(career.matches.section))
        urls = [walk._a("/api/player", name=p) for p in rnd.sample(names, 30)]
        urls += [walk._a("/api/player", name=p, section=rnd.choice(secs), season="") for p in rnd.sample(names, 20)]
        urls += [u for u in walk.addresses(career, ["India"]) if u not in urls and "/api/inbox" not in u][::9]
        urls = list(dict.fromkeys(urls))

        def ask(live, u):
            end = time.time() + 300
            while True:
                status, _, body = live.get(u)
                got = json.loads(body) if status == 200 else None
                if got is None or not (isinstance(got, dict) and got.get("working")) or time.time() > end:
                    return status, got
                time.sleep(0.05)
        line = urls + rnd.sample(urls, len(urls) // 3)
        rnd.shuffle(line)
        got = _at_once([lambda u=u: ask(crowd, u) for u in line])
        failed = [(u, e or a[0]) for u, (a, e) in zip(line, got) if e or a[0] != 200]
        assert not failed, failed[:5]
        want = {u: ask(alone, u)[1] for u in urls}
        other = [u for u, (a, _) in zip(line, got) if a[1] != want[u]]
        assert not other, other[:8]
    finally:
        alone.stop()
        crowd.stop()

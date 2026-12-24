"""Matches that arrive while the site is still busy with the ones before (24 December, found by reading the code for how the owner's cards really come: a batch is saved in ten to twenty
bursts over several minutes, as they step through the game, so most of them arrive midway): the round for the newest matches has all its helpers, what was going on for the career
as it was stops at once, and nothing that could be carried over is worked out again because another match came in between. And whatever else makes it another career (a schedule, an
upload, a backup put back) has its pages got ready by themselves too."""

from __future__ import annotations

import base64
import json
import shutil
import threading
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd
import pytest

from ccstats import keep as KEEP
from server import cache as C
from server import playerpage as PP
from server.progress import progressive
from serverkit import FIXTURES, Live, make_pc
from test_carried import _one_out, _opener, build, cards, kept_dir  # noqa: F401 - (the last two are fixtures)


def _until(what, most=240, every=0.05):
    end = time.time() + most
    while time.time() < end:
        if (got := what()):
            return got
        time.sleep(every)
    raise AssertionError("never came")


def _all_ready(live):
    w = live.json("/api/warmup?detail=1")
    return w if w["total"] and w["done"] == w["total"] and not w["busy"] and not w["background"] and w["helpers"] is not None else None


def test_matches_that_arrive_midway_have_every_helper_and_the_last_ones_are_gone(tmp_path, monkeypatch):
    """The round before noticed half a second later that it was over, and stopped "the helpers": by then those were the new round's. Everything for the newest matches was then worked out on one
    core, while the old helpers finished what nobody wanted any more."""
    import concurrent.futures as cf
    pools: list = []

    class Pool(ProcessPoolExecutor):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.begun, self.came = time.time(), 0
            pools.append(self)

        def submit(self, fn, *a, **k):
            job = super().submit(fn, *a, **k)
            if fn.__name__ == "work":
                job.add_done_callback(lambda f: setattr(self, "came", self.came + (not f.cancelled() and f.exception() is None)))
            self.procs = list(self._processes.values())
            return job
    monkeypatch.setenv("STATS_PACK_HELPERS", "2")
    monkeypatch.setenv("STATS_PACK_QUICK_CHECK", "0")
    monkeypatch.setattr(cf, "ProcessPoolExecutor", Pool)
    from server.app import create_app
    store, folder, _ = make_pc(tmp_path, team="India", files=FIXTURES[:8])
    live = Live(create_app(store, watch_every=0.3))
    try:
        _until(lambda: _all_ready(live))
        pools.clear()
        for i in range(3):              # one after the other, each while the helpers are busy with the one before
            shutil.copy2(FIXTURES[8 + i], folder / FIXTURES[8 + i].name)
            _until(lambda: len(pools) > i and pools[i].came > 0, 120)
            if i:
                assert time.time() - pools[i].begun > 0 and not any(p.is_alive() for p in pools[i - 1].procs), "the helpers of the round before were still at work"
        w = _until(lambda: _all_ready(live))
        assert live.json("/api/career")["matches"] == 11 and not w["failed"], w["failed"]
        assert len(pools) == 3 and pools[-1].came > 5 and not pools[-1]._broken, (len(pools), [(p.came, p._broken) for p in pools])
        assert all(p._broken for p in pools[:-1])                   # (theirs were stopped midway)
    finally:
        live.stop()


@pytest.fixture
def memory_only():
    """(A career made up here has no scorecards to stamp a file with.)"""
    old, KEEP.DIR = KEEP.DIR, None
    yield
    KEEP.DIR = old


class Tiny:
    def __init__(self):
        self.matches = pd.DataFrame({"match_id": ["a"]})
        self.name = "Tiny"


def _steps(career, done: list, go=None, n=60):
    """A page of many sums, one after the other."""
    def build(into, shown):
        into["title"] = "t"
        shown()
        for i in range(n):
            C.kept(career, ("sum", i), lambda i=i: (time.sleep(0.02), done.append(i))[1] or i)
        into["a"] = n
        return into
    return build


def test_a_page_of_the_career_as_it_was_that_nobody_waits_for_stops_at_its_next_sum(memory_only):
    c, done = Tiny(), []
    got = progressive(c, ("page", "gone"), _steps(c, done), ["a"], wait=0.1)
    assert got["working"] == ["a"]
    c._gone = True                      # new matches; whoever had it open asks for the new one
    _until(lambda: not any(t.name == "page page" for t in threading.enumerate()), 5)
    n = len(done)
    assert 0 < n < 60 and not C.ready(c, ("page", "gone"))
    # and one that somebody does wait for is worked out to its end, whatever came in meanwhile; nothing that was done is done again
    got = progressive(c, ("page", "gone"), _steps(c, done), ["a"], wait=20)
    assert got == {"title": "t", "a": 60} and sorted(done) == list(range(60))


def test_a_page_of_the_career_as_it_is_goes_on_with_nobody_waiting(memory_only):
    c, done = Tiny(), []
    assert progressive(c, ("page", "on"), _steps(c, done), ["a"], wait=0.1)["working"] == ["a"]
    _until(lambda: C.ready(c, ("page", "on")), 10)
    assert done == list(range(60))


def test_work_that_is_not_wanted_any_more_ends_whatever_puts_up_with_errors_on_the_way(memory_only):
    """It ends with something no `except Exception` on the way takes for an ordinary error: half a page must never be kept as a whole one."""
    c, going = Tiny(), [True]

    def make():
        out = {}
        for i in range(5):
            try:
                out[i] = C.kept(c, ("part", i), lambda: going.__setitem__(0, i < 2) or i)
            except Exception:  # noqa: BLE001 - as the pages do for a piece that can't be worked out
                out[i] = "missing"
        return out
    token = KEEP.GOING.set(lambda: going[0])
    try:
        with pytest.raises(KEEP.Over):
            C.kept(c, ("whole",), make)
    finally:
        KEEP.GOING.reset(token)
    assert not C.ready(c, ("whole",)) and not C.ready(c, ("part", 3)) and C.kept(c, ("whole",), make) == {i: i for i in range(5)}


def test_the_parts_a_stopped_helper_was_on_are_waited_for_by_nobody(kept_dir):          # noqa: F811
    """A helper stopped midway leaves its claim on the part it was working out; for ten seconds everybody else waited for it."""
    d = KEEP.DIR / "claims"
    d.mkdir(parents=True)
    (d / "one").write_text("999999")
    (d / "two").write_text("888888")
    KEEP.let_go([999999])
    assert not (d / "one").exists() and (d / "two").exists()
    t = time.time()
    assert KEEP._shared("one", lambda: 1) == 1 and time.time() - t < 1


def test_what_the_burst_in_between_never_came_to_is_still_carried_over(tmp_path, kept_dir, cards):          # noqa: F811
    """Three states of a career, seconds apart: the pages got ready in the first, one of them looked at in the second, and all of them there in the third. (Everything the second hadn't come
    to was worked out again.) Each is the page a career read afresh gives, and one that the second worked out anew is never the first's."""
    from server import pagerests as PR
    from server import readyplan as RP
    from server.quickcheck import same_text
    whole = build(cards)
    files, new = _one_out(whole, cards)
    halfway = build(files)
    again = halfway.matches[halfway.matches.section == new.section].sort_values(["date", "match_id"]).source.iloc[-1]
    first = build([x for x in files if x[0] != again])
    key = lambda c, p: ("player", p) + PP.picks(c, p, "", "")   # noqa: E731
    there = PP._where(whole)
    away = [p for p in sorted(there) if new.section not in there[p][0]][::40][:6]
    here = next(p for p in sorted(there) if new.section in there[p][0] and p in PP._where(first))
    for p in [*away, here]:
        C.kept(first, key(first, p), lambda p=p: PP.page(first, p, *key(first, p)[2:]))
    open_ = _opener(tmp_path, ("England",))
    KEEP.DIR = kept_dir                 # (the program keeps its own in its home)
    other = next(s for s in whole.matches.section.value_counts().index if s != new.section)
    those = lambda sec: [a for a in RP.of_formats(sec) if PR.about(whole, a, ["x"])]   # noqa: E731
    pages, theirs = those(other)[::8][:6], those(new.section)[::20][:2]
    assert len(pages) == 6 and len(theirs) == 2
    for a in pages + theirs:
        _, shown, names = open_(first, a)
        C.page_made(first, a, PR.of(first, a, shown, "own"), names, shown)
    # the second state: only one player's page is looked at, and the one the matches changed worked out again
    assert C.ready(halfway, key(halfway, away[0])) and not C.ready(halfway, key(halfway, here))
    C.kept(halfway, key(halfway, here), lambda: PP.page(halfway, here, *key(halfway, here)[2:]))
    assert [C.ready(whole, key(whole, p)) for p in away] == [True] * len(away) and not C.ready(whole, key(whole, here))

    def over(c):
        return [a for a in pages + theirs if C.page_carried(c, a, lambda shown, a=a: PR.of(c, a, shown, "own"), lambda k, shown, a=a: PR.own_answer(k, PR.about(c, a, shown) or []))]
    carried = over(whole)
    C._LAST["Carried"], straight = first._kept, build(cards)
    assert carried == over(straight) and len(carried) > 3 and not set(carried) & set(theirs)          # (all that the third would have carried over straight from the first)
    plain = build(cards, "Plain")
    got = {p: C.kept(whole, key(whole, p), lambda: None) for p in away}
    opened = {a: open_(whole, a)[0] for a in carried}
    KEEP.DIR = None
    KEEP.reset()
    for p in away[:3]:
        assert same_text(got[p]) == same_text(PP.page(plain, p, *key(plain, p)[2:])), p
    for a in carried:
        assert same_text(opened[a]) == same_text(open_(plain, a)[0]), a


def test_work_still_coming_in_for_the_career_as_it_was_is_not_what_the_next_one_carries_over_from(kept_dir, cards):          # noqa: F811
    c, d = build(cards[:120], "Same"), build(cards[:121], "Same")
    p = c.batting.player.iloc[0]
    key = lambda c: ("player", p) + PP.picks(c, p, "", "")   # noqa: E731
    C.kept(c, key(c), lambda: "was")
    C.kept(d, key(d), lambda: "is")
    assert C._LAST["Same"] is d._kept
    c._gone = True
    C.kept(c, ("player", "somebody else", "Tests", ""), lambda: "late")
    assert C._LAST["Same"] is d._kept


@pytest.mark.parametrize("what", ["a schedule", "an upload"])
def test_another_career_whatever_made_it_one_is_got_ready_by_itself(tmp_path, monkeypatch, what):
    """A schedule changed while the pages were being got ready ended that there and then, and the bar stood still until the next match; after an upload nothing was got ready at all."""
    monkeypatch.setenv("STATS_PACK_HELPERS", "0")
    from server.app import create_app
    two = [f for f in FIXTURES if "ind_v_wi" in f.name]
    store, folder, _ = make_pc(tmp_path, team="India", files=two + FIXTURES[:4])
    live = Live(create_app(store, watch_every=0.3))
    site, is_ready = live.app.state.site, live.app.state.is_ready
    try:
        if what == "a schedule":
            _until(lambda: (w := live.json("/api/warmup"))["busy"] and 0 < w["done"] < w["total"])
            was = site.career()
            # (two matches already played, now said to have been at a neutral ground: a career with other home sides)
            status, _, body = live.post("/api/fixtures", dict(action="add_series", team="India", opponent="West Indies", format="ODI", n=2, venue="neutral", month="2026-10"))
            assert status == 200, body
        else:
            _until(lambda: _all_ready(live))
            was = site.career()
            files = [dict(name=FIXTURES[6].name, data=base64.b64encode(FIXTURES[6].read_bytes()).decode())]
            status, _, body = live.post("/api/upload", dict(files=files, finish="add"))
            assert status == 200, body
        _until(lambda: site.career() is not was, 30)
        c = site.career()
        assert len(c.matches) == (6 if what == "a schedule" else 7)
        w = _until(lambda: (w := _all_ready(live)) and is_ready(c, ("myteam", "India")) and w, 240, 0.3)
        assert not w["failed"] and all(is_ready(c, s) for s in live.app.state.plan(c) if s[0] != "candidates")
    finally:
        live.stop()


def test_a_folder_nothing_has_come_to_is_not_looked_through_again_and_a_new_card_is_seen_at_once(tmp_path, monkeypatch):
    """Five thousand files were looked at one by one every two seconds; beside a page being worked out that took twenty-five seconds, and a new match was that late."""
    import os
    from ccstats import local as L
    from ccstats.local import CareerStore, Watcher
    folder, looks = tmp_path / "Scorecards", []
    folder.mkdir()
    for f in FIXTURES[:3]:
        shutil.copy2(f, folder / f.name)
    w = Watcher(CareerStore(tmp_path / "home"))
    w.create("A career", folder)
    real = L.snapshot
    monkeypatch.setattr(L, "snapshot", lambda x: (looks.append(1), real(x))[1])
    monkeypatch.setattr(Watcher, "SETTLED", 0.3)
    look = lambda: w.sync(str(folder), every=60)                      # noqa: E731
    time.sleep(0.4)
    assert look() is None and len(looks) == 1
    assert [look() for _ in range(5)] == [None] * 5 and len(looks) == 1          # (nothing new: the folder's own date says so)
    assert w.sync(str(folder)) is None and len(looks) == 2                       # (asked for without `every`: always)
    shutil.copy2(FIXTURES[3], folder / FIXTURES[3].name)
    assert len(look().added) == 1 and len(looks) == 3
    look()
    assert len(looks) == 4                                                       # (so soon after a change another could have the same date: looked at once more)
    time.sleep(0.4)
    assert look() is None and look() is None and len(looks) == 5
    # a match played again is written over the old card: the folder's date stays, so every file is looked at now and then
    one = folder / FIXTURES[0].name
    before = os.stat(folder).st_mtime_ns
    one.write_text(one.read_text(encoding="utf-8").replace("Man of the match", "Man of the match "), encoding="utf-8")
    os.utime(folder, ns=(before, before))
    assert look() is None and len(looks) == 5
    time.sleep(0.05)
    assert w.sync(str(folder), every=0.04) is not None and len(looks) == 6
    # and one that's still being saved is looked at again at the next check
    new = folder / FIXTURES[4].name
    whole = FIXTURES[4].read_bytes()
    new.write_bytes(whole[:len(whole) // 3])
    got = look()
    assert got is not None and got.failed and not got.added
    new.write_bytes(whole)
    assert len(look().added) == 1


def test_the_list_of_a_folder_is_what_looking_at_each_file_gives(tmp_path):
    from ccstats import local as L
    (tmp_path / "Under" / "Deeper").mkdir(parents=True)
    for i, name in enumerate(["b.txt", "a.txt", "Under/c.txt", "Under/Deeper/d.txt", "notes.doc", "Under/e.TXT.bak"]):
        (tmp_path / name).write_text("x" * i)
    old = {}
    for p in sorted(tmp_path.rglob("*.txt")):
        st = p.stat()
        old[p.relative_to(tmp_path).as_posix()] = [round(st.st_mtime, 3), st.st_size]
    assert L.snapshot(tmp_path) == old and L._in_order(L.snapshot(tmp_path)) == list(old)
    assert L.snapshot(tmp_path / "not there") == {}


def test_whoever_waits_for_the_disk_is_not_held_up_by_whoever_counts(tmp_path):
    """(On the owner's PC the longer turns are longer still: Windows' clock ticks sixty-four times a second.)"""
    import os
    import sys
    from server.app import _short_turns
    files = []
    for i in range(300):
        files.append(tmp_path / f"{i}.txt")
        files[-1].write_text("x")
    was, over = sys.getswitchinterval(), [False]

    def count():
        x = 0
        while not over[0]:
            x += 1

    def looked():
        t = time.time()
        for _ in range(4):
            for f in files:
                os.stat(f)
        return time.time() - t
    try:
        _short_turns()
        busy = threading.Thread(target=count, daemon=True)
        busy.start()
        took = looked()
    finally:
        over[0] = True
        sys.setswitchinterval(was)
    print(f"1,200 files beside a thread that counts: {took:.2f} s")
    assert took < 4.5, took              # (six seconds and more with turns of five thousandths, nineteen with Windows' ticks)


def test_the_kept_sums_are_tidied_up_oldest_first_and_never_what_this_round_used(tmp_path, monkeypatch):
    import os
    monkeypatch.setattr(KEEP, "DIR", tmp_path)
    monkeypatch.setattr(KEEP, "PARTS_MOST", 1000)
    monkeypatch.setattr(KEEP, "PARTS_LEFT", 600)
    KEEP.reset()
    now, parts = time.time(), tmp_path / "parts"
    for d in ("parts", "claims"):
        (tmp_path / d).mkdir()

    def file(path, size, ago):
        path.write_bytes(b"x" * size)
        os.utime(path, (now - ago, now - ago))
    for i in range(9):
        file(parts / f"p{i}.pickle", 100, 9000 - 1000 * i)
    file(parts / "p9.77.88.tmp", 50, 7200)
    file(parts / "p10.77.88.tmp", 50, 60)
    file(tmp_path / "answers-1.77.88.tmp", 50, 7200)
    file(tmp_path / "answers-1.pickle", 5000, 7200)
    file(tmp_path / "claims" / "old", 5, 7200)
    file(tmp_path / "claims" / "new", 5, 1)
    assert KEEP.tidy(now) == 3                          # (within the room there is: only what was left behind half-written)
    assert sorted(p.name for p in tmp_path.rglob("*") if p.is_file()) == sorted([f"p{i}.pickle" for i in range(9)] + ["p10.77.88.tmp", "answers-1.pickle", "new"])
    # one that's read is of use again, so it isn't the oldest any more
    import pickle
    (parts / "p0.pickle").write_bytes(pickle.dumps("still wanted"))
    os.utime(parts / "p0.pickle", (now - 9000, now - 9000))
    assert KEEP._find("p0") == (True, "still wanted") and (parts / "p0.pickle").stat().st_mtime > now - 10
    file(parts / "p9.pickle", 400, 0)
    assert KEEP.tidy(now - 1) == 7 and sorted(p.stem for p in parts.glob("*.pickle")) == ["p0", "p8", "p9"]
    # and never one of this round's, however much room they take
    file(parts / "p10.pickle", 5000, 0)
    assert KEEP.tidy(now - 1) == 1 and sorted(p.stem for p in parts.glob("*.pickle")) == ["p0", "p10", "p9"]
    KEEP.reset()

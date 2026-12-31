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
    p, late = list(dict.fromkeys(c.batting.player))[:2]
    key = lambda c, p: ("player", p) + PP.picks(c, p, "", "")   # noqa: E731
    C.kept(c, key(c, p), lambda: "was")
    C.kept(d, key(d, p), lambda: "is")
    assert C._LAST["Same"] is d._kept
    c._gone = True
    C.kept(c, key(c, late), lambda: "late")
    assert key(c, late) in c._kept["rests"] and C._LAST["Same"] is d._kept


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
    os.utime(folder)                                                             # (however long the new card took to be read: the folder changed just now)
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
    (parts / "p0.pickle").write_bytes(KEEP.signed("still wanted"))
    os.utime(parts / "p0.pickle", (now - 9000, now - 9000))
    assert KEEP._find("p0") == (True, "still wanted") and (parts / "p0.pickle").stat().st_mtime > now - 10
    file(parts / "p9.pickle", 400, 0)
    assert KEEP.tidy(now - 1) == 7 and sorted(p.stem for p in parts.glob("*.pickle")) == ["p0", "p8", "p9"]
    # and never one of this round's, however much room they take
    file(parts / "p10.pickle", 5000, 0)
    assert KEEP.tidy(now - 1) == 1 and sorted(p.stem for p in parts.glob("*.pickle")) == ["p0", "p10", "p9"]
    KEEP.reset()


def _listen(live, seen: list):
    """Everything the open pages are told, as it's told."""
    import urllib.request
    stream = urllib.request.urlopen(live.url("/api/events"), timeout=300)

    def read():
        try:
            for line in stream:
                if line.startswith(b"data: "):
                    seen.append((time.time(), json.loads(line[6:])))
        except Exception:  # noqa: BLE001 - the program was closed
            pass
    threading.Thread(target=read, daemon=True).start()
    return stream


def _log(store) -> list:
    return [(x["kind"], x["title"], x["text"]) for x in store.load_settings("My career")[1].alert_log]


def _odis() -> list:
    """The one-day internationals among the test cards, in the order they were played (eleven: the last four break three records, win a title and carry two streaks on)."""
    from serverkit import by_date
    where = build([(f.name, f.read_bytes()) for f in FIXTURES]).matches.set_index("source").section
    return [f for f in sorted(FIXTURES, key=by_date) if where.get(f.name) == "ODIs"]


@pytest.fixture
def short_plan(monkeypatch):
    """(Only the first pages are got ready: what these tests are about happens in the first seconds of it.)"""
    from server import app as A
    real = A.readyplan.stages
    monkeypatch.setattr(A.readyplan, "stages", lambda *a, **k: [real(*a, **k)[0], real(*a, **k)[1][:12]])


@pytest.mark.parametrize("helpers", ["2", "0"])
def test_the_news_of_new_matches_never_holds_up_the_pages_and_is_the_same_news(tmp_path, monkeypatch, short_plan, helpers):
    """The records and alerts took the main core four seconds after every burst of matches, before the open pages were even told that they're in. Now the pages are told at once, and a helper
    (or, without one, the server once My team is there) works out the news: word for word what it was, each match counted once."""
    files = _odis()
    monkeypatch.setenv("STATS_PACK_HELPERS", helpers)
    from server.app import create_app
    from server.site import Site
    before, new = files[:-4], files[-4:]
    # as it was: everything in one go
    old_store, old_folder, _ = make_pc(tmp_path / "old", files=before, team="England")
    old = Site(old_store)
    old.alerts(old.career(), [])
    for f in new:
        shutil.copy2(f, old_folder / f.name)
    was = old.sync()
    assert [e["type"] for e in was] == ["matches"] and was[0]["added"] == 4 and len(was[0]["records"]) == 3 and len(was[0]["alerts"]) >= 3
    store, folder, _ = make_pc(tmp_path / "new", files=before, team="England")
    live, seen = Live(create_app(store, watch_every=0.3)), []
    site, stream = live.app.state.site, None
    try:
        _until(lambda: _all_ready(live))
        stream = _listen(live, seen)
        with site.changing:                  # (all four at once, so both have the same news to tell)
            for f in new:
                shutil.copy2(f, folder / f.name)
        _until(lambda: any(e["type"] == "news" for _, e in seen), 120)
        got = {t: [e for _, e in seen if e["type"] == t] for t in ("matches", "news")}
        assert [(e["added"], e["records"], e["alerts"]) for e in got["matches"]] == [(4, [], [])] and len(got["news"]) == 1
        assert got["news"][0]["records"] == was[0]["records"] and got["news"][0]["alerts"] == was[0]["alerts"]
        assert next(t for t, e in seen if e["type"] == "matches") <= next(t for t, e in seen if e["type"] == "news")
        _until(lambda: _all_ready(live))
        assert _log(store) == _log(old_store) and store.load_settings("My career")[1].untold == []
        assert store.load_settings("My career")[1].alerts_seen == old_store.load_settings("My career")[1].alerts_seen
    finally:
        live.stop()
        if stream is not None:
            stream.close()


def test_news_that_was_not_told_before_the_program_was_closed_is_told_when_it_is_opened_again(tmp_path, monkeypatch, short_plan):
    monkeypatch.setenv("STATS_PACK_HELPERS", "0")
    from server.app import create_app
    from server.site import Site
    files = _odis()
    store, folder, _ = make_pc(tmp_path, files=files[:-6], team="England")
    site = Site(store)
    site.alerts(site.career(), [])
    for f in files[-6:]:
        shutil.copy2(f, folder / f.name)
    e = site.sync(later=True)
    assert e[0]["added"] == 6 and e[0]["records"] == e[0]["alerts"] == [] and _log(store) == []
    assert site.untold(site.career()) == store.load_settings("My career")[1].untold and len(site.untold(site.career())) == 6
    live = Live(create_app(store, watch_every=0.3))          # (closed here; opened again)
    try:
        _until(lambda: store.load_settings("My career")[1].untold == [], 120)
        assert [x for x in _log(store) if x[0] == "matches"] == [("matches", "New matches", "6 new matches")]
        _until(lambda: _all_ready(live))
        assert len([x for x in _log(store) if x[0] == "matches"]) == 1
    finally:
        live.stop()


def test_a_match_that_comes_in_while_a_data_check_change_is_made_is_never_undone_by_it(tmp_path, monkeypatch, short_plan):
    """Both read the career, change it and save it, seconds later: whoever saved last undid the other, and a match lost that way was never read again (its file had been seen)."""
    from ccstats.loader import Career
    monkeypatch.setenv("STATS_PACK_HELPERS", "0")
    from server.app import create_app
    store, folder, _ = make_pc(tmp_path, files=FIXTURES[:8], team="England")
    real, going = Career.with_fixes, threading.Event()

    def slow(self, fixes):
        going.set()
        time.sleep(1.5)
        return real(self, fixes)
    monkeypatch.setattr(Career, "with_fixes", slow)
    live = Live(create_app(store, watch_every=0.2))
    site = live.app.state.site
    try:
        out = site.career().matches.match_id.iloc[0]
        status, _, body = live.post("/api/datacheck", dict(action="leave_out", match_id=out))
        assert status == 200, body
        assert going.wait(20)
        shutil.copy2(FIXTURES[8], folder / FIXTURES[8].name)          # (the match ends just now)
        _until(lambda: FIXTURES[8].name in site.career().texts, 30)
        time.sleep(2.5)
        c, on_disk = site.career(), store.load("My career")[0]
        for x in (c, on_disk):
            assert FIXTURES[8].name in set(x.matches.source) and out not in set(x.matches.match_id) and out in set(x.leftovers.match_id)
    finally:
        live.stop()


def test_nothing_you_change_while_new_matches_are_read_is_lost(tmp_path):
    """The career's settings are saved with it, as they were when the reading began: whatever changed meanwhile is taken from the disk."""
    import dataclasses
    from ccstats.local import CareerSettings, CareerStore
    store, _, _ = make_pc(tmp_path, n=3)
    c, stale = store.load("My career")
    now = store.load_settings("My career", fresh=True)[1]
    changed = {f.name: getattr(now, f.name) for f in dataclasses.fields(CareerSettings) if f.name not in ("name", "folder", "updated")}
    for k, v in changed.items():
        changed[k] = {"changed": k} if isinstance(v, dict) else [{"changed": k}] if isinstance(v, list) else (not v) if isinstance(v, bool) else v
        setattr(now, k, changed[k])
    store.save_settings(now)
    store.save(c, stale)
    after = CareerStore(store.root).load_settings("My career", fresh=True)[1]
    assert {k: getattr(after, k) for k in changed} == changed


def test_the_first_new_match_after_opening_finds_everything_read(tmp_path, monkeypatch, short_plan):
    from ccstats import loader as LD
    monkeypatch.setenv("STATS_PACK_HELPERS", "0")
    from server.app import create_app
    store, folder, _ = make_pc(tmp_path, files=FIXTURES[:8], team="England")
    for x in (LD._READ, LD._ROWS, LD._JOIN_ROWS, LD._SPLIT_NAMES):
        x.clear()                         # (the program just opened)
    live = Live(create_app(store, watch_every=0.3))
    try:
        _until(lambda: len(LD._READ) == 8 and len(LD._ROWS) == 8, 120)
        made = []
        real = LD._match_rows
        monkeypatch.setattr(LD, "_match_rows", lambda m, *a: (made.append(m.match_id), real(m, *a))[1])
        shutil.copy2(FIXTURES[8], folder / FIXTURES[8].name)
        _until(lambda: live.json("/api/career")["matches"] == 9, 60)
        assert len(set(made)) == 1, "the cards already there were gone through again"
    finally:
        live.stop()


def test_a_folder_that_never_answers_holds_nothing_up_for_long(tmp_path, monkeypatch, short_plan):
    """While new matches are read everything else waits a moment. A folder on a disk that has gone to sleep, or a network that has gone away, is waited for only so long."""
    from server import app as A
    from server.site import Site
    monkeypatch.setenv("STATS_PACK_HELPERS", "0")
    monkeypatch.setattr(A, "HOLD_MOST", 1.0)
    awake, reading, real = threading.Event(), threading.Event(), Site.sync

    def sync(self, arrived=None, begun=None, **k):
        if arrived is None:
            return []                    # (the opening)
        begun()
        reading.set()
        awake.wait(120)
        return []
    monkeypatch.setattr(Site, "sync", lambda self, arrived=None, begun=None, every=0, later=False: sync(self, arrived, begun))
    store, folder, _ = make_pc(tmp_path, files=FIXTURES[:4], team="England")
    live = Live(A.create_app(store, watch_every=0.3))
    try:
        assert reading.wait(30)
        t = time.time()
        assert live.json("/api/player?name=H Brook")["player"] == "H Brook"           # (a page nobody has worked out yet, asked for until it's whole)
        assert time.time() - t < 30 and real is not Site.sync and not awake.is_set()
    finally:
        awake.set()
        live.stop()


def test_a_page_asked_for_when_new_matches_come_in_is_the_one_with_them_and_the_old_one_stops(tmp_path, monkeypatch):
    """A heavy page left open was worked out to its end for the career as it was after every burst of matches, each beside the others."""
    from server import app as A
    monkeypatch.setenv("STATS_PACK_HELPERS", "0")
    store, folder, _ = make_pc(tmp_path, files=FIXTURES[:5], team="England")
    live = Live(A.create_app(store, watch_every=0))
    site, sums, ended = live.app.state.site, [], []

    def heavy(c, q, mine):
        out = 0
        for i in range(40):
            out += C.kept(c, ("a heavy sum", i), lambda i=i: (time.sleep(0.05), sums.append((len(c.matches), i)))[0] or 1)
        ended.append(len(c.matches))
        return dict(matches=len(c.matches), sums=out)
    monkeypatch.setattr(A.rivalriespage, "page", heavy)
    got: list = []
    try:
        t = threading.Thread(target=lambda: got.append(live.json("/api/rivalries")))
        t.start()
        _until(lambda: len(sums) > 5, 20)
        shutil.copy2(FIXTURES[5], folder / FIXTURES[5].name)
        assert site.sync()[0]["added"] == 1
        t.join(60)
        assert got == [dict(matches=6, sums=40)] and ended == [6]
        assert len([1 for n, _ in sums if n == 5]) < 40 and len([1 for n, _ in sums if n == 6]) == 40
        assert live.json("/api/rivalries") == got[0] and len(sums) < 80
    finally:
        live.stop()


def test_the_page_you_have_open_is_new_before_the_rest_is_laid_out(tmp_path, monkeypatch, short_plan):
    """My team took 28 seconds after a match with a window open on it, and 8 on its own: every step of getting ready was laid out beside it. Now the rest waits until the page you have open
    is whole (the helpers begin on what every match changes meanwhile); with no window open nothing waits."""
    from server import app as A
    monkeypatch.setenv("STATS_PACK_HELPERS", "1")
    monkeypatch.setenv("STATS_PACK_QUICK_CHECK", "0")
    said: list = []
    laid, page = A.readyplan.stages, A.myteam.page

    def stages(*a, **k):
        said.append("laid out")
        return laid(*a, **k)

    def slowly(c, *a, **k):
        said.append("page begun")
        time.sleep(2)
        got = page(c, *a, **k)
        said.append("page there")
        return got
    store, folder, _ = make_pc(tmp_path, team="India", files=FIXTURES[:8])
    live, seen, stream = Live(A.create_app(store, watch_every=0.3)), [], None
    ready = lambda n: live.json("/api/career")["matches"] == n and _all_ready(live)   # noqa: E731
    try:
        _until(lambda: ready(8))
        monkeypatch.setattr(A.readyplan, "stages", stages)
        monkeypatch.setattr(A.myteam, "page", slowly)
        shutil.copy2(FIXTURES[8], folder / FIXTURES[8].name)
        _until(lambda: said and ready(9))          # (the career is the new one a moment before its round begins; pages ask only once they hear of it, after that)
        assert said[:2] == ["laid out", "page begun"]
        said.clear()
        stream = _listen(live, seen)
        shutil.copy2(FIXTURES[9], folder / FIXTURES[9].name)
        _until(lambda: any(e["type"] == "matches" for _, e in seen))          # (as the browser does: it hears of them, and asks for the page it's on again)
        assert live.json("/api/warmup")["busy"], "said it was ready with new matches just in"
        while (got := live.json("/api/myteam")).get("working"):
            time.sleep(0.1)
        w = _until(lambda: ready(10))
        assert said[:3] == ["page begun", "page there", "laid out"], said
        assert not w["failed"] and {"news", "inbox", "ask", "myteam"} <= set(w["took"]) and live.json("/api/myteam") == got
    finally:
        live.stop()
        if stream is not None:
            stream.close()


def test_another_format_picked_while_it_gets_ready_never_holds_ready_up(tmp_path, monkeypatch):
    """The pages that open on the format you last picked are got ready again when you pick another: those done before the pick were never counted the second time, so the site said it was ready
    only once everyone's page was there as well."""
    from server import app as A
    monkeypatch.setenv("STATS_PACK_HELPERS", "0")
    laid, page, plans = A.readyplan.stages, A.playerpage.page, []

    def stages(*a, **k):
        plans.append(1)
        return laid(*a, **k)

    def slowly(*a, **k):
        time.sleep(0.02)
        return page(*a, **k)
    monkeypatch.setattr(A.readyplan, "stages", stages)
    monkeypatch.setattr(A.playerpage, "page", slowly)
    store, _, _ = make_pc(tmp_path, team="India", files=FIXTURES[:9])
    live = Live(A.create_app(store, watch_every=0.2))
    now = lambda: live.json("/api/warmup?detail=1")   # noqa: E731
    try:
        _until(lambda: now()["took"].get("ask", [0, 0])[1] > 60, every=0.02)          # (pages that open on the format picked last are among them)
        c = live.app.state.site.career()
        live.app.state.site.remember("section", sorted(set(c.matches.section))[0])
        _until(lambda: len(plans) > 1, 30)
        w = _until(lambda: (x := now())["ready"] is not None and x, every=0.05)
        assert w["background"] and w["done"] == w["total"], w
        assert not _until(lambda: _all_ready(live))["failed"]
    finally:
        live.stop()

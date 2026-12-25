"""The speed work (your picks of 14 November) keeps every number exactly the same:

- answers kept on disk are read back identical, and only ever for the exact same scorecards, choices and site version
  (a changed scorecard or Data check choice changes the stamp, so nothing old is used);
- "redo only what changed" (matches added one batch at a time) gives what a full redo from scratch gives;
- the speed guard: once the site has got its pages ready, every page answers in under a second.
"""

import json
import time

import pandas as pd
import pytest

from ccstats import keep as KEEP
from ccstats import partnerships as P
from ccstats.loader import Career
from server import cache as C
from server import playerpage as PP
from serverkit import FIXTURES, Live, make_pc


@pytest.fixture
def kept_dir(tmp_path):
    old = KEEP.DIR
    KEEP.DIR = tmp_path / "kept"
    KEEP.reset()
    yield KEEP.DIR
    KEEP.DIR = old
    KEEP.reset()


def build(files):
    c = Career.build("Speed", [(f.name, f.read_bytes()) for f in files])
    c.count_fielding = False
    return c


def test_stands_kept_on_disk_are_read_back_the_same(kept_dir):
    first = P.stands(build(FIXTURES), build(FIXTURES).matches.match_id)
    KEEP.save()
    assert list(kept_dir.glob("memo-stands-*.pickle"))
    KEEP.reset()                                   # a new start: nothing in memory
    again = build(FIXTURES)
    pd.testing.assert_frame_equal(P.stands(again, again.matches.match_id), first)


def test_matches_added_one_batch_at_a_time_give_what_a_full_redo_gives(kept_dir):
    """The answers kept from the earlier matches are reused when new ones arrive; the result is identical to working
    everything out from scratch with nothing kept."""
    half = len(FIXTURES) // 2
    step = build(FIXTURES[:half])
    P.stands(step, step.matches.match_id)          # the first half, kept
    step = step.add_files([(f.name, f.read_bytes()) for f in FIXTURES[half:]])
    step.count_fielding = False
    got = P.stands(step, step.matches.match_id)
    KEEP.DIR = None
    KEEP.reset()
    whole = build(FIXTURES)
    pd.testing.assert_frame_equal(got, P.stands(whole, whole.matches.match_id))
    for p in ["J Bethell", "K Rabada"]:
        assert PP.page(step, p, *PP.picks(step, p, "", "")) == PP.page(whole, p, *PP.picks(whole, p, "", ""))


def test_a_page_kept_on_disk_comes_back_the_same_without_working_it_out(kept_dir):
    c = build(FIXTURES)
    key = ("player", "J Bethell") + PP.picks(c, "J Bethell", "", "")
    page = C.kept(c, key, lambda: PP.page(c, "J Bethell", *key[2:]))
    assert C.save(c)
    KEEP.save()                                    # (tidying the kept sums never touches the kept answers)
    fresh = build(FIXTURES)                        # the next start: the same scorecards

    def never():
        raise AssertionError("worked out again although it was kept")
    assert C.kept(fresh, key, never) == page


def test_a_changed_scorecard_or_choice_is_never_given_old_answers(kept_dir):
    c = build(FIXTURES)
    C.kept(c, ("x",), lambda: "old")
    C.save(c)
    f = FIXTURES[0]
    text = f.read_text(errors="replace").replace("Man of the match:", "Man of the match:  ", 1)
    changed = Career.build("Speed", [(f.name, text.encode())] + [(g.name, g.read_bytes()) for g in FIXTURES[1:]])
    assert C.kept(changed, ("x",), lambda: "new") == "new"
    fixed = build(FIXTURES)
    fixed = fixed.with_fixes(type(fixed.fixes)(merges={"J Bethell": "J Bethel"}))
    assert C.kept(fixed, ("x",), lambda: "new") == "new"
    assert C.kept(build(FIXTURES), ("x",), lambda: "new") == "old"     # the very same: read back


def test_every_page_answers_in_under_a_second_once_ready(tmp_path, monkeypatch):
    """The speed guard: the site gets its pages ready by itself (the progress bar), with two helpers on other cores,
    then no page takes a second; and what the helpers worked out is what the server works out itself."""
    monkeypatch.setenv("STATS_PACK_HELPERS", "2")
    store, folder, _ = make_pc(tmp_path, n=len(FIXTURES), team="India")
    from server.app import create_app
    live = Live(create_app(store, watch_every=0.5))
    try:
        end = time.time() + 600
        while time.time() < end:
            w = live.json("/api/warmup")
            if w["total"] and not w["busy"] and not w["background"]:   # (everyone else's pages too: 19 December)
                break
            time.sleep(0.5)
        assert w["total"] > 0 and w["done"] == w["total"], w
        slow = []
        for path in ["/api/myteam", "/api/players", "/api/matches", "/api/team", "/api/teamvteam", "/api/preview",
                     "/api/planner", "/api/competition", "/api/season", "/api/review", "/api/honours",
                     "/api/rivalries", "/api/inbox", "/api/player?name=J Bethell", "/api/player?name=K Rabada"] + [
                     # the first match page of each competition too (its match ratings are got ready early: 12 December)
                     "/api/match/" + mid for mid in live.app.state.site.career().matches.groupby("section").match_id.first()]:
            t = time.time()
            live.json(path)
            if time.time() - t > 1.0:
                slow.append((path, round(time.time() - t, 2)))
        assert slow == []
        # the helpers' answers equal the server's own: a player at the end of the list, worked out afresh here
        c = live.app.state.site.career()
        last = c.batting.groupby("player").match_id.nunique().sort_values(ascending=False, kind="stable").index[-1]
        key = ("player", last) + PP.picks(c, last, "", "")
        assert C.ready(c, key)
        assert C.kept(c, key, lambda: None) == PP.page(c, last, *key[2:])
    finally:
        live.stop()


def test_ready_means_ready_even_when_a_helper_skips_a_page(tmp_path, monkeypatch):
    """Found by the speed guard under load (12 December): a batch of players a helper didn't hand back still counted
    as ready, so the bar finished while some players' pages weren't. Now the server works them out itself, and the
    bar only counts what is really ready."""
    monkeypatch.setenv("STATS_PACK_HELPERS", "2")
    monkeypatch.setenv("STATS_PACK_HELPERS_SKIP", "J Bethell|K Rabada")     # two pages the helpers never hand back
    store, folder, _ = make_pc(tmp_path, n=len(FIXTURES), team="India")
    from server.app import create_app
    live = Live(create_app(store, watch_every=0.5))
    try:
        end = time.time() + 600
        while time.time() < end:
            w = live.json("/api/warmup")
            if w["total"] and not w["busy"] and not w["background"]:   # (everyone else's pages too: 19 December)
                break
            time.sleep(0.5)
        assert w["total"] > 0 and w["done"] == w["total"], w
        c = live.app.state.site.career()
        names = sorted(set(c.batting.player) | set(c.bowling.player))
        assert [p for p in names if not C.ready(c, ("player", p) + PP.picks(c, p, "", ""))] == []
    finally:
        live.stop()


def test_a_pc_that_lets_no_helper_be_started_still_gets_everything_ready_after_a_new_match(tmp_path, monkeypatch):
    """After new matches the helpers are started before the steps are laid out (each reads the career first). On a PC that doesn't allow it they've failed by the time the steps
    are there: the server does it all itself, and never waits for helpers that have come and gone (24 December: the pages were ready,
    but it went on waiting for ever, and the site never got to check its own numbers)."""
    import concurrent.futures as cf
    import shutil
    from server import app as A
    said: list = []

    class Never:
        def __init__(self, *a, **k):
            said.append("helpers asked for")
            raise PermissionError("not allowed on this PC")
    laid = A.readyplan.stages

    def slowly(*a, **k):
        time.sleep(0.5)             # (as on a big career: the helpers have failed meanwhile)
        said.append("steps laid out")
        return laid(*a, **k)
    monkeypatch.setenv("STATS_PACK_HELPERS", "2")
    monkeypatch.setattr(cf, "ProcessPoolExecutor", Never)
    monkeypatch.setattr(A.readyplan, "stages", slowly)
    store, folder, _ = make_pc(tmp_path, n=8, team="India")
    live = Live(A.create_app(store, watch_every=0.3))

    def ready(most=240):
        end = time.time() + most
        while time.time() < end:
            w = live.json("/api/warmup?detail=1")
            if w["total"] and w["done"] == w["total"] and not w["busy"] and not w["background"] and w["helpers"] is not None:       # (over: nothing waits for helpers any more)
                return True
            time.sleep(0.2)
        return False
    try:
        assert ready() and said[:2] == ["steps laid out", "helpers asked for"]        # (an opening mostly has nothing to do: the helpers wait until it's known that it does)
        said.clear()
        n = live.json("/api/career")["matches"]
        shutil.copy2(FIXTURES[8], folder / FIXTURES[8].name)
        end = time.time() + 60
        while time.time() < end and (live.json("/api/career")["matches"] == n or "steps laid out" not in said):
            time.sleep(0.1)
        assert said[:2] == ["helpers asked for", "steps laid out"]
        assert ready(), live.json("/api/warmup?detail=1")
    finally:
        live.stop()


def test_opening_again_never_works_out_again_what_was_kept(tmp_path, monkeypatch):
    """Found 12 December (the owner: "once I exit the loading already done won't happen again, but it was happening
    again"): after closing and opening again, every player's page was handed to the helper cores to work out afresh.
    Opened again, nothing kept is worked out a second time, and the bar is full at once."""
    monkeypatch.setenv("STATS_PACK_HELPERS", "2")
    store, folder, _ = make_pc(tmp_path, team="India", files=FIXTURES[:8])
    from server import playerpage
    from server.app import create_app

    def ready(live):
        end = time.time() + 600
        while time.time() < end:
            w = live.json("/api/warmup")
            assert w["done"] <= w["total"], w        # (the bar never goes past its total: found 12 December)
            if w["total"] and not w["busy"] and not w["background"]:   # (everyone else's pages too: 19 December)
                return w
            time.sleep(0.3)
        raise AssertionError(f"never ready: {w}")
    live = Live(create_app(store, watch_every=0.5))
    try:
        ready(live)
    finally:
        live.stop()                                   # closing keeps what was worked out
    # opened again: what is handed to the helper cores, and what is worked out here, are both noted
    import concurrent.futures as CF
    handed: list = []

    class Pool(CF.ProcessPoolExecutor):
        def submit(self, fn, *a, **k):
            handed.extend(a[0] if a and isinstance(a[0], list) else [])      # (the steps of getting ready in this hand)
            return super().submit(fn, *a, **k)
    monkeypatch.setattr(CF, "ProcessPoolExecutor", Pool)
    made = []
    real = playerpage.page
    monkeypatch.setattr(playerpage, "page", lambda *a, **k: (made.append(a[1]), real(*a, **k))[1])
    t = time.time()
    live = Live(create_app(store, watch_every=0.5))
    try:
        w = ready(live)
        assert w["done"] == w["total"]
        assert made == [], f"worked out again: {made[:5]}"
        assert [s for s in handed if s[0] in ("squad", "mine", "player_in", "player")] == [], "players' pages handed to the helpers again"
        assert time.time() - t < 60
    finally:
        live.stop()


def test_ready_once_your_pages_and_every_page_are_then_everyone_else_in_the_background(tmp_path, monkeypatch):
    """The owner's pick of 19 December ("Ready at 5 min"): the site says ready once your team, your players, every
    page and every competition and season are; everyone else's player pages are then made in the background (never
    counted in the bar), and every one of them is made in the end."""
    monkeypatch.setenv("STATS_PACK_HELPERS", "2")
    store, folder, _ = make_pc(tmp_path, n=len(FIXTURES), team="India")
    from server.app import create_app
    live = Live(create_app(store, watch_every=0.5))
    try:
        end, seen_ready = time.time() + 600, None
        while time.time() < end:
            w = live.json("/api/warmup?detail=1")
            if w["total"] and not w["busy"] and seen_ready is None:
                seen_ready = w
                c = live.app.state.site.career()
                india = sorted(set(c.batting[c.batting.team == "India"].player))
                # at ready: every India player's page is in, and each competition's top run-scorer's page there
                assert [p for p in india if not C.ready(c, ("player", p) + PP.picks(c, p, "", ""))] == []
                for sec in c.matches.section.unique():
                    ids = c.matches[c.matches.section == sec].match_id
                    top = c.batting[c.batting.match_id.isin(ids)].groupby("player").runs.sum().idxmax()
                    assert C.ready(c, ("player", top) + PP.picks(c, top, sec, "")), sec
            if seen_ready is not None and not w["background"]:
                break
            time.sleep(0.3)
        assert seen_ready is not None and seen_ready["done"] == seen_ready["total"] and seen_ready["ready"] is not None
        c = live.app.state.site.career()
        names = sorted(set(c.batting.player) | set(c.bowling.player))
        assert [p for p in names if not C.ready(c, ("player", p) + PP.picks(c, p, "", ""))] == []
    finally:
        live.stop()


def test_the_ready_to_read_copy_of_a_career_is_the_career_itself(tmp_path):
    """The second start reads the career from its ready-to-read copy: identical to reading it afresh; and a career
    whose file changed (a new match) is read afresh, never from the old copy."""
    store, folder, _ = make_pc(tmp_path, n=10, team="India")
    name = store.names()[0]
    first, _ = store.load(name)
    assert (store._dir(name) / "career.ready.pickle").is_file()
    second, _ = store.load(name)
    for t in ("matches", "innings", "batting", "bowling", "fow"):
        pd.testing.assert_frame_equal(getattr(second, t), getattr(first, t))
    assert second.texts == first.texts
    more = first.add_files([(f.name, f.read_bytes()) for f in FIXTURES[10:12]])
    store.save(more, store.load_settings(name)[1])
    third, _ = store.load(name)
    assert len(third.matches) == len(more.matches) > len(first.matches)


def test_a_logo_is_kept_by_the_browser_until_it_changes(tmp_path):
    """Logos made once and kept: the browser asks with the picture's fingerprint and gets a tiny "not changed" back."""
    import urllib.error
    import urllib.request
    from server.app import create_app
    store, folder, game = make_pc(tmp_path, n=4, team="England")
    live = Live(create_app(store, watch_every=0))
    try:
        url = live.url("/api/logo/team/England.png?size=48")
        with urllib.request.urlopen(url) as r:
            tag, body = r.headers["ETag"], r.read()
        assert tag and body[:4] == b"\x89PNG"
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(url, headers={"If-None-Match": tag}))
        assert e.value.code == 304
    finally:
        live.stop()


def test_a_junk_competition_name_on_my_team_is_the_normal_page_at_once(tmp_path):
    """My team with a competition the team hasn't played in the address (a junk or old name) is the normal page, kept
    as one page: a second, different junk name is answered at once, not worked out again."""
    from server.app import create_app
    store, folder, _ = make_pc(tmp_path, n=len(FIXTURES), team="India")
    live = Live(create_app(store, watch_every=0))
    try:
        normal = live.json("/api/myteam")
        assert live.json("/api/myteam?section=null") == normal
        t = time.time()
        assert live.json("/api/myteam?section=%3Cscript%3E") == normal
        assert time.time() - t < 1.0
    finally:
        live.stop()


# ---------------------------------------------------------------- saved work kept across updates (stage 6, step 1)
def _heavy(c):
    from ccstats import extras as E
    from ccstats import hall as H
    from ccstats import marks as M
    from ccstats import ranking as R
    sec = c.matches.section.iloc[0]
    team = c.matches.home.iloc[0]
    return dict(honours=E.honours(c), marks=M.series_marks(c), states=R.states(c), inductions=H.inductions(c, sec),
                firsts=H.firsts(c, team), history=R.history(c, sec, "batting"))


def _same(a, b):
    for k in a:
        if isinstance(a[k], pd.DataFrame):
            pd.testing.assert_frame_equal(a[k], b[k])
        else:
            assert repr(a[k]) == repr(b[k]), k


def test_heavy_sums_survive_a_restart_and_an_update_to_other_code_with_the_same_numbers(kept_dir, monkeypatch):
    first = _heavy(build(FIXTURES))
    KEEP.save()
    assert len(list(kept_dir.glob("sums-*.pickle"))) == 1
    # a restart (an update to code these sums don't use keeps the same stamps): read back, nothing worked out again
    KEEP.reset()
    import ccstats.extras as E
    import ccstats.hall as H
    import ccstats.marks as M
    import ccstats.ranking as R
    for mod, name in ((E, "_honours"), (M, "_marks_part"), (M, "_marked"), (R, "_states"), (H, "_inductions"), (H, "_firsts"),
                      (R, "_history")):
        monkeypatch.setattr(mod, name, lambda *a, _n=name: (_ for _ in ()).throw(AssertionError(f"{_n} worked out again")))
    _same(first, _heavy(build(FIXTURES)))
    # and equal to working everything out from scratch with nothing kept
    monkeypatch.undo()
    KEEP.DIR = None
    KEEP.reset()
    _same(first, _heavy(build(FIXTURES)))


def test_heavy_sums_are_worked_out_afresh_when_their_own_code_changes(kept_dir, monkeypatch):
    _heavy(build(FIXTURES))
    KEEP.save()
    KEEP.reset()
    real = KEEP.version_of
    # the honours code (extras.py) "changed": its saved answer is never used
    monkeypatch.setattr(KEEP, "version_of", lambda *m: "changed" if "ccstats.extras" in m else real(*m))
    import ccstats.extras as E
    calls = []
    orig = E._honours
    monkeypatch.setattr(E, "_honours", lambda c: calls.append(1) or orig(c))
    _heavy(build(FIXTURES))
    assert calls == [1]
    # and saving leaves out what the old code worked out
    KEEP.save()
    import pickle
    (f,) = kept_dir.glob("sums-*.pickle")
    keys = pickle.loads(f.read_bytes()).keys()
    assert keys and all(KEEP.version_of(*k[0]) == k[1] for k in keys)


def test_heavy_sums_are_never_shared_between_different_scorecards(kept_dir):
    a = build(FIXTURES)
    _heavy(a)
    KEEP.save()
    KEEP.reset()
    b = build(FIXTURES[:-1])
    assert KEEP.career_print(a) != KEEP.career_print(b)
    from ccstats import extras as E
    pd.testing.assert_frame_equal(E.honours(b), E._honours(b))


def _code_copy(tmp_path):
    import shutil
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for part in ("ccstats", "server"):
        shutil.copytree(root / part, tmp_path / part, ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path


def test_a_modules_stamp_covers_every_module_it_uses_and_nothing_else(tmp_path):
    root = _code_copy(tmp_path)
    before = KEEP.module_prints(root)
    assert set(before) >= {"ccstats.loader", "ccstats.marks", "server.app", "server.matchpage"}
    # a change to the parser (used by the loader, and through it by nearly everything) changes the loader's stamp
    f = root / "ccstats" / "parser.py"
    f.write_text(f.read_text() + "\n# changed\n")
    after = KEEP.module_prints(root)
    assert after["ccstats.loader"] != before["ccstats.loader"] and after["ccstats.parser"] != before["ccstats.parser"]
    # a change to a server page leaves the engine's stamps alone: an update to a page keeps every scorecard read in
    # and every heavy sum
    f = root / "server" / "matchpage.py"
    f.write_text(f.read_text() + "\n# changed\n")
    again = KEEP.module_prints(root)
    assert again["server.matchpage"] != after["server.matchpage"]
    assert all(again[m] == after[m] for m in after if m.startswith("ccstats."))
    # a module used only inside a function counts too (marks uses stats; a change to stats changes marks' stamp)
    f = root / "ccstats" / "stats.py"
    f.write_text(f.read_text() + "\n# changed\n")
    assert KEEP.module_prints(root)["ccstats.marks"] != again["ccstats.marks"]


def test_with_no_code_to_look_at_every_update_works_everything_out_afresh(monkeypatch):
    # in the program the code files are packed away: the stamps come from the build (desktop/build.json "modules");
    # with neither, a saved sum is stamped with the whole site's version, so an update never reuses it
    monkeypatch.setattr(KEEP, "_prints", {})
    monkeypatch.setattr(KEEP, "_scoped", {})
    import sys
    import numpy as np
    import hashlib
    want = hashlib.sha1(f"{sys.version_info[:2]}|{pd.__version__}|{np.__version__}".encode() + b"site=" + KEEP.version().encode())
    assert KEEP.version_of("ccstats.marks") == want.hexdigest()[:12]


def test_the_program_build_writes_each_modules_stamp():
    from pathlib import Path
    text = (Path(__file__).resolve().parent.parent / "tools" / "build_program.py").read_text(encoding="utf-8")
    assert '"modules": module_prints(ROOT)' in text


def test_the_read_in_scorecards_are_kept_across_an_update_to_other_code(kept_dir, monkeypatch):
    # the scorecards read in are stamped with the loader's code only
    from ccstats import loader as L
    build(FIXTURES)
    KEEP.save()
    files = sorted(p.name for p in kept_dir.glob("memo-parsed-*.pickle"))
    assert files == [f"memo-parsed-{KEEP.version_of('ccstats.loader')}.pickle"]
    KEEP.reset()
    monkeypatch.setattr(KEEP, "version", lambda: "a-new-version")      # an update elsewhere in the site
    calls = []
    orig = L.parse_scorecard
    monkeypatch.setattr(L, "parse_scorecard", lambda *a, **k: calls.append(1) or orig(*a, **k))
    build(FIXTURES)
    assert calls == []


# ---------------------------------------------------------------- scorecards read on all cores (stage 6, step 5)
def test_scorecards_read_on_all_cores_give_exactly_what_reading_one_at_a_time_gives(monkeypatch):
    from ccstats import readcards as RC
    files = [(f.name, f.read_bytes()) for f in FIXTURES]
    files += [("cut short.txt", FIXTURES[0].read_bytes()[:400]), ("junk.txt", b"not a scorecard at all"),
              ("notes.doc", b"skipped")]
    KEEP.DIR = None
    KEEP.reset()
    one = Career.build("One", files)
    KEEP.reset()
    used = []
    real = RC.read_many
    monkeypatch.setattr(RC, "helpers_for", lambda n: 2)
    monkeypatch.setattr(RC, "read_many", lambda cards: used.append(len(cards)) or real(cards))
    many = Career.build("Many", files)
    assert used == [len(files) - 1]                 # every .txt card went to the helpers
    for name in ("matches", "innings", "batting", "bowling", "fow"):
        pd.testing.assert_frame_equal(getattr(one, name), getattr(many, name))
    assert [(r.source, r.status, r.message, r.match_id) for r in one.report] == [(r.source, r.status, r.message, r.match_id) for r in many.report]
    assert one.texts == many.texts


def test_a_few_new_scorecards_are_read_here_without_helpers():
    from ccstats import readcards as RC
    assert RC.helpers_for(RC.FEW - 1) == 0
    assert RC.read_many([("k", "a.txt", "x")]) is None


def test_partnerships_worked_out_on_all_cores_are_exactly_the_same(monkeypatch):
    from ccstats import cores
    KEEP.DIR = None
    KEEP.reset()
    c = build(FIXTURES)
    one = P._all_stands(c)
    KEEP.reset()
    used = []
    real = cores.share_out
    monkeypatch.setattr(cores, "helpers_for", lambda n, few, per_helper=50: 2)
    monkeypatch.setattr(cores, "share_out", lambda fn, jobs, n: used.append(len(jobs)) or real(fn, jobs, n))
    many = P._all_stands(build(FIXTURES))
    assert used and used[0] > 10
    pd.testing.assert_frame_equal(one, many)


# ---------------------------------------------------------------- the work shared between the server and its helpers
def test_each_worker_goes_through_every_part_from_its_own_starting_point(monkeypatch):
    items = list(range(10))
    seen = []
    for i in range(4):
        monkeypatch.setattr(KEEP, "WORKER", (i, 4))
        got = KEEP.spread(items)
        assert sorted(got) == items          # every part, each once
        seen.append(got[0])
    assert seen == [0, 2, 5, 7]              # the server from the start, each helper further along
    monkeypatch.setattr(KEEP, "WORKER", (0, 1))
    assert KEEP.spread(items) == items


def test_a_part_another_worker_is_on_is_waited_for_not_worked_out_twice(tmp_path, monkeypatch):
    import os
    import pickle
    import threading
    monkeypatch.setattr(KEEP, "DIR", tmp_path)
    KEEP.reset()
    parts, claims = tmp_path / "parts", tmp_path / "claims"
    parts.mkdir()
    claims.mkdir()
    (claims / "k1").write_text("999999")        # another worker's claim, kept fresh
    stop = threading.Event()

    def other_worker():
        while not stop.wait(0.2):
            os.utime(claims / "k1")
        with open(parts / "k1.pickle", "wb") as fh:
            pickle.dump("theirs", fh)
        (claims / "k1").unlink()
    t = threading.Thread(target=other_worker)
    t.start()
    threading.Timer(1.0, stop.set).start()
    made = []
    assert KEEP._shared("k1", lambda: made.append(1) or "mine") == "theirs"
    t.join()
    assert not made
    # a claim nobody keeps fresh (a worker that stopped) is never waited for
    (claims / "k2").write_text("999999")
    old = time.time() - KEEP.CLAIM_STALE - 5
    os.utime(claims / "k2", (old, old))
    t0 = time.time()
    assert KEEP._shared("k2", lambda: "mine") == "mine"
    assert time.time() - t0 < 5
    # and an answer made here is on disk for the others, its claim let go
    assert (parts / "k2.pickle").is_file() and not (claims / "k2").exists()
    KEEP.reset()


# ---------------------------------------------------------------- the slow sums made quicker (stage 6, step 3)
def test_each_competitions_leaders_in_one_pass_are_the_full_tables_leaders():
    from ccstats import extras as E
    from ccstats.stats import Scope, on_top, player_tables
    c = build(FIXTURES)
    tops = E._event_tops(c)
    keys = set(map(tuple, c.matches[["section", "competition", "season"]].drop_duplicates().itertuples(index=False)))
    assert keys and set(tops) <= keys
    for sec, comp, season in keys:
        bat, bowl, _, _ = player_tables(c, Scope(sections=[sec], competitions=[comp], seasons=[season]))
        tb = bat[bat.runs == bat.runs.max()].sort_values("player")
        tw = bowl[bowl.wickets == bowl.wickets.max()]
        tw = tw[tw.average == tw.average.min()].sort_values("player") if len(tw) and tw.wickets.max() > 0 else tw[:0]
        want = (f"{on_top(list(tb.player))} ({int(tb.runs.iloc[0]):,})" if len(tb) else "", f"{on_top(list(tw.player))} ({int(tw.wickets.iloc[0])})" if len(tw) else "")
        assert tops.get((sec, comp, season), ("", "")) == want, (sec, comp, season)


def test_a_career_with_no_scorecards_keeps_its_heavy_sums_in_memory_only(kept_dir):
    # found by the full tests (9 December): a career made up in memory (the inbox test's) has no scorecard texts to
    # stamp a saved sum by; it's worked out and kept in memory as before, nothing written
    from types import SimpleNamespace
    c = SimpleNamespace(matches=pd.DataFrame({"match_id": ["a"]}))
    calls = []
    assert KEEP.on_disk(c, ("x",), lambda: calls.append(1) or 5, ("ccstats.marks",)) == 5
    assert KEEP.on_disk(c, ("x",), lambda: calls.append(1) or 6, ("ccstats.marks",)) == 5
    KEEP.save()
    assert calls == [1] and not list(kept_dir.glob("sums-*.pickle"))


# ---------------------------------------------------------------- the quick way: sums kept by their matches (stage 6)
def _all_scopes(c):
    from ccstats.stats import Scope
    m = c.matches
    out = [Scope(), Scope(sections=[m.section.iloc[0]])]
    for sec, sea in m[["section", "season"]].drop_duplicates().itertuples(index=False):
        out.append(Scope(sections=[sec], seasons=[sea]))
    return out


def test_sums_kept_by_their_matches_are_what_a_full_redo_gives_after_new_matches(kept_dir):
    # the earlier matches' sums kept, the latest matches arriving: every table equal to working it all out afresh
    from ccstats.stats import player_tables
    half = build(FIXTURES[:-3])
    for sc in _all_scopes(half):
        player_tables(half, sc)
    KEEP.save()
    after = half.add_files([(f.name, f.read_bytes()) for f in FIXTURES[-3:]])
    after.count_fielding = False
    quick = [player_tables(after, sc) for sc in _all_scopes(after)]
    KEEP.DIR = None
    KEEP.reset()
    fresh = build(FIXTURES).with_fixes(after.fixes)          # (a shared name stays with whoever had it: Fixes.holders)
    fresh.count_fielding = False
    for got, sc in zip(quick, _all_scopes(fresh)):
        want = player_tables(fresh, sc)
        for a, b in zip(got[:3], want[:3]):
            pd.testing.assert_frame_equal(a, b)
        assert repr(got[3]) == repr(want[3])


def test_a_sum_whose_matches_did_not_change_is_reused_and_one_whose_did_is_not(kept_dir, monkeypatch):
    import ccstats.stats as S
    half = build(FIXTURES[:-1])
    secs = list(dict.fromkeys(half.matches.section))
    for sec in secs:
        S.player_tables(half, S.Scope(sections=[sec]))
    after = half.add_files([(FIXTURES[-1].name, FIXTURES[-1].read_bytes())])
    changed = {s for s in after.matches.section.unique()
               if set(after.matches[after.matches.section == s].match_id) != set(half.matches[half.matches.section == s].match_id)}
    calls = []
    real = S._player_tables
    monkeypatch.setattr(S, "_player_tables", lambda c, sc, bt, ids: calls.append(sc.sections[0]) or real(c, sc, bt, ids))
    for sec in secs:
        S.player_tables(after, S.Scope(sections=[sec]))
    assert set(calls) <= changed            # (a season's or a stage's label put right by the new match counts as changed)
    assert len(calls) < len(secs)


def test_sums_kept_by_their_matches_survive_a_restart(kept_dir, monkeypatch):
    import ccstats.stats as S
    c = build(FIXTURES)
    first = S.player_tables(c, S.Scope())
    KEEP.reset()
    monkeypatch.setattr(S, "_player_tables", lambda *a: (_ for _ in ()).throw(AssertionError("worked out again")))
    again = S.player_tables(build(FIXTURES), S.Scope())
    pd.testing.assert_frame_equal(first[0], again[0])


def test_a_career_built_again_with_new_matches_is_the_one_built_from_scratch():
    # each match's rows kept between builds (the quick way): adding cards gives exactly the career reading every card
    # at once gives, table by table
    from ccstats import loader as L
    KEEP.DIR = None
    KEEP.reset()
    half = build(FIXTURES[:-3])
    step = half.add_files([(f.name, f.read_bytes()) for f in FIXTURES[-3:]])
    L._ROWS.clear()
    whole = build(FIXTURES).with_fixes(step.fixes)          # (a shared name stays with whoever had it: Fixes.holders)
    for name in ("matches", "innings", "batting", "bowling", "fielding", "fow", "problems", "corrections", "guesses",
                 "auto_joins", "auto_splits"):
        pd.testing.assert_frame_equal(getattr(step, name), getattr(whole, name), obj=name)


def test_new_matches_taken_in_the_quick_way_are_checked_against_a_full_redo(tmp_path, monkeypatch):
    # the check after new matches (quickcheck.py): once the site is idle, a helper reads the career afresh, keeping
    # nothing, and works out My team and the first players' pages; each equals the quick way's to the last character
    monkeypatch.setenv("STATS_PACK_HELPERS", "1")
    store, folder, held = make_pc(tmp_path, n=len(FIXTURES) - 2, team="India")
    from server.app import create_app
    live = Live(create_app(store, watch_every=0.5))
    try:
        end = time.time() + 600
        while time.time() < end and live.json("/api/warmup")["busy"]:
            time.sleep(0.5)
        import shutil
        for f in FIXTURES[-2:]:
            shutil.copy2(f, folder / f.name)
        n = live.json("/api/career")["matches"]
        while time.time() < end and live.json("/api/career")["matches"] == n:
            time.sleep(0.5)
        # the career can show the new matches a moment before the site has finished taking them in (the records and
        # alerts of new matches are worked out first): wait for the check to be asked for, then for it to end
        state = live.app.state.check
        while time.time() < end and not (state["due"] or state["busy"] or state["ran"]):
            time.sleep(0.2)
        while time.time() < end:
            w = live.json("/api/warmup")
            if not w["busy"] and not state["busy"] and not state["due"]:
                break
            time.sleep(0.5)
        assert state is not None and state["ran"] >= 1 and state.get("compared", 0) >= 2, state
        probs = live.json("/api/problems")
        assert not [p for p in probs.get("problems", []) if "check after new matches" in str(p)], probs
    finally:
        live.stop()


def test_the_check_after_new_matches_looks_at_pages_carried_over_too(tmp_path, monkeypatch):
    """24 December: the site's pages that nothing changed for are carried over a match as they are; a few of them, others each time, are worked out from nothing on a spare core and
    must be the same. One that isn't: everything saved is thrown away and it's said in Settings → Problems."""
    from server import cache as CA
    from server import quickcheck as QC
    from server.app import create_app
    assert QC.some([], "x") == [] and len(QC.some([str(i) for i in range(50)], "x")) == QC.CARRIED
    assert QC.some([str(i) for i in range(50)], "x") == QC.some([str(i) for i in range(50)][::-1], "x") != QC.some([str(i) for i in range(50)], "y")
    store, _, _ = make_pc(tmp_path, n=6, team="India")
    app = create_app(store, watch_every=0)
    c = app.state.site.career()
    page = "/api/stories?section=T20Is&tab=Form%20guide"
    right = QC.as_sent(app, page)
    assert json.loads(right)["tab"] == "Form guide"
    # (what the helper does, here: the career read afresh, nothing kept)
    old = KEEP.DIR
    try:
        got = QC.pages(str(store.root), c.name, ["India"], {}, [], [], [], [page])
    finally:
        KEEP.DIR = old
    assert got == {f"Page: {page}": right}
    # a carried-over page with an old number in it
    key = next(k for k in c._kept["values"] if k[0] == "stories")
    bad = json.loads(json.dumps(CA.held(c, key)[1], default=str))
    bad["none"] = "an old answer"
    c._kept["values"][key] = bad
    c._kept.get("open", {}).pop(key, None)
    assert "an old answer" in QC.first_difference(QC.as_sent(app, page), right)


def test_new_matches_in_one_competition_never_rate_another_again(kept_dir, monkeypatch):
    # (9 December) each competition's excitement ratings are kept under its own matches: a new match elsewhere used to
    # rate every Test again (12 s on the owner's save before Records opened)
    from ccstats import excitement as X
    from server import matchpage as MP
    # (the newest match of all but the Tests, in a career long enough to learn from a steady part of it: keep.lessons)
    monkeypatch.setattr(KEEP, "LESSONS_FROM", 30)
    c = build(FIXTURES)
    m = c.matches.sort_values(["date", "match_id"])
    new = m[m.format != "Test"].source.iloc[-1]
    assert m[m.source == new].match_id.iloc[0] not in KEEP.lessons(c) and len(KEEP.lessons(c)) >= 30
    KEEP.reset()
    a = build([f for f in FIXTURES if f.name != new])
    first = MP.ratings(a, "Tests")
    calls = []
    real = X.rate
    monkeypatch.setattr(X, "rate", lambda c, ids: calls.append(1) or real(c, ids))
    b = build(FIXTURES)
    pd.testing.assert_frame_equal(MP.ratings(b, "Tests"), first)
    assert calls == []
    last = b.matches[b.matches.source == new].section.iloc[0]
    MP.ratings(b, last)                    # the competition with the new match is rated again
    assert calls == [1]


def test_cards_read_before_still_reach_the_disk(kept_dir):
    # (9 December) a card read in an earlier build was taken from memory without being kept: found when the tests ran
    # side by side (a build before had read the same cards, then the kept answers were cleared)
    from ccstats import loader as L
    KEEP.DIR = None
    build(FIXTURES)
    assert L._READ
    KEEP.DIR = kept_dir
    KEEP.reset()
    build(FIXTURES)
    KEEP.save()
    files = list(kept_dir.glob("memo-parsed-*.pickle"))
    assert len(files) == 1 and len(KEEP.memo("parsed")) >= len(FIXTURES) - 5


def test_the_stand_breakers_table_is_worked_out_once_for_every_bowler(monkeypatch):
    # (9 December) each bowler's Player page worked out every big stand's breaker in the competition again (5 s a
    # page on the owner's save after new matches)
    from ccstats import breakers as BR
    c = build(FIXTURES)
    ids = c.matches[c.matches.section == c.matches.section.mode().iloc[0]].match_id
    calls = []
    real = BR._broken
    monkeypatch.setattr(BR, "_broken", lambda *a: calls.append(1) or real(*a))
    first = BR.broken(c, ids)
    for p in sorted(set(c.bowling.player))[:20]:
        BR.of_player(c, ids, p)
    first.loc[:, "runs"] = -1                  # what a caller does to its copy never reaches the kept table
    assert calls == [1] and (BR.broken(c, list(ids)).runs >= BR.MIN_STAND).all()


def test_kept_sums_are_never_shared_between_counting_fielding_and_not(kept_dir):
    # (9 December) the series marks' parts and the ranking states were kept under names that didn't say whether
    # catches counted: two careers of the same cards, one counting fielding and one not, read each other's (found when
    # the tests ran side by side in one program)
    from ccstats import marks as MK
    from ccstats import ranking as RK
    with_f = Career.build("F", [(f.name, f.read_bytes()) for f in FIXTURES])     # counts fielding (the engine's default)
    first = MK.series_marks(with_f)
    RK.states(with_f)
    without = build(FIXTURES)                                                    # the site's way: no fielding
    KEEP.reset()
    alone = build(FIXTURES)
    pd.testing.assert_frame_equal(MK.series_marks(without), MK.series_marks(alone))
    pd.testing.assert_frame_equal(RK.states(without), RK.states(alone))
    assert not MK.series_marks(without).equals(first)        # (the two ways do differ on these cards)

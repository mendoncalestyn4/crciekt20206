"""Every test run keeps its careers in a folder of its own, never in Documents\\Cricket Captain Stats Pack: a test
that saves a career can't change what another test (or a second run at the same time) reads back."""
import functools
import os

import pytest

os.environ.setdefault("STATS_PACK_LOUD", "1")      # an error the site steps over (and notes) stops a test: ccstats/hidden.py


@pytest.fixture(autouse=True, scope="session")
def _private_stats_pack_home(tmp_path_factory):
    home = tmp_path_factory.mktemp("stats_pack_home")
    before = os.environ.get("STATS_PACK_HOME")
    os.environ["STATS_PACK_HOME"] = str(home)
    yield home
    if before is None:
        os.environ.pop("STATS_PACK_HOME", None)
    else:
        os.environ["STATS_PACK_HOME"] = before


@pytest.fixture(autouse=True, scope="session")
def _no_helper_processes():
    """The many test servers get their pages ready on their own core only (tests/test_speed.py turns the helpers on
    to check them): three extra processes for each test server would only slow the run down."""
    before = os.environ.get("STATS_PACK_HELPERS")
    os.environ["STATS_PACK_HELPERS"] = "0"
    yield
    if before is None:
        os.environ.pop("STATS_PACK_HELPERS", None)
    else:
        os.environ["STATS_PACK_HELPERS"] = before


@pytest.fixture(autouse=True, scope="session")
def _no_number_check():
    """A test server doesn't check its own numbers while it waits (tests/test_number_check.py turns that on to check it)."""
    before = os.environ.get("STATS_PACK_NUMBER_CHECK")
    os.environ["STATS_PACK_NUMBER_CHECK"] = "0"
    yield
    if before is None:
        os.environ.pop("STATS_PACK_NUMBER_CHECK", None)
    else:
        os.environ["STATS_PACK_NUMBER_CHECK"] = before


@pytest.fixture(autouse=True, scope="module")
def _no_kept_answers_from_another_file():
    """A test server sets where answers are kept between starts (ccstats/keep.py's DIR, for the whole process); it is
    put back after each test file, so a later file's checks never read or write answers kept for another file's
    careers (found 1 December: the innings-by-innings tests failed only when run after the page tests)."""
    from ccstats import keep as KEEP
    before = KEEP.DIR
    yield
    KEEP.DIR = before


@pytest.fixture(autouse=True, scope="session")
def _a_table_without_rows_has_its_types():
    """Rows picked by a yes/no column that isn't one, because its table was made without rows: stops the test there (tools/deepcheck/tripwire.py)."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("tripwire", Path(__file__).resolve().parents[1] / "tools" / "deepcheck" / "tripwire.py")
    wire = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wire)
    wire.set_up()


def pytest_configure(config):
    config.addinivalue_line("markers", "weekly: a heavy accuracy check run by the weekly run on GitHub (WEEKLY=1), so a "
                                       "normal test run takes no longer than before")


def pytest_collection_modifyitems(config, items):
    """The heavy accuracy checks (marked weekly) run only when WEEKLY=1 (the weekly run on GitHub, or by hand).

    TEST_SHARD="k/n" (the Windows run on GitHub, split over n machines at once): this machine runs every n-th test,
    starting at the k-th, so the n parts together are exactly every test, each once."""
    import os
    if os.environ.get("WEEKLY") != "1":
        heavy = [it for it in items if it.get_closest_marker("weekly")]
        if heavy:
            config.hook.pytest_deselected(items=heavy)
            items[:] = [it for it in items if not it.get_closest_marker("weekly")]
    shard = os.environ.get("TEST_SHARD", "")
    if not shard:
        return
    k, n = (int(x) for x in shard.split("/"))
    keep = [it for i, it in enumerate(items) if i % n == k - 1]
    config.hook.pytest_deselected(items=[it for i, it in enumerate(items) if i % n != k - 1])
    items[:] = keep


def _as_read(x):
    """What a page says, as a person reads it: the spaces and joiners that hold a date, a season or a score on one line (web/src/whole/jsx-runtime.ts, tried by test_words_held.py) are a plain
    space and nothing."""
    if isinstance(x, str):
        return x.replace("\u00a0", " ").replace("\u2060", "")
    if isinstance(x, list):
        return [_as_read(y) for y in x]
    return {k: _as_read(v) for k, v in x.items()} if isinstance(x, dict) else x


@pytest.fixture(autouse=True, scope="session")
def _pages_read_as_a_person_reads_them():
    """Every text a browser test takes from a page (31 December: "8 Nov 2027" is held together by spaces that don't break, and a test that looks for it, or makes sure of its absence, must see
    it as anybody would)."""
    try:
        from playwright import sync_api
    except ImportError:
        yield
        return
    before = []
    for kind, names in ((sync_api.Page, ("inner_text", "text_content", "evaluate", "eval_on_selector_all")), (sync_api.Frame, ("evaluate",)), (sync_api.ElementHandle, ("inner_text", "text_content", "evaluate")),
                        (sync_api.Locator, ("inner_text", "text_content", "all_inner_texts", "all_text_contents", "evaluate", "evaluate_all"))):
        for name in names:
            real = getattr(kind, name)
            before.append((kind, name, real))
            setattr(kind, name, functools.wraps(real)(lambda self, *a, _real=real, **k: _as_read(_real(self, *a, **k))))
    yield
    for kind, name, real in before:
        setattr(kind, name, real)

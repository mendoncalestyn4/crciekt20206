"""The frozen copy (stage 5, kept for good): every page's answer for the test career, asked again on every test run and
compared with the copy kept in tests/frozen/ (made by tools/freeze.py). Any number that moves fails, naming the page
and the first places it moved; a change that is meant is frozen again with its reason (tests/frozen/CHANGES.md)."""

from __future__ import annotations

import gzip
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FROZEN = ROOT / "tests" / "frozen"
sys.path.insert(0, str(ROOT / "tools"))
import freeze  # noqa: E402

pytestmark = pytest.mark.skipif(not (FROZEN / "fixtures.json.gz").is_file(), reason="no frozen copy yet")


def differences(a, b, where="", out=None, limit=8):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{where}.{k}: {'new' if k not in a else 'gone'}")
            else:
                differences(a[k], b[k], f"{where}.{k}", out, limit)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{where}: {len(a)} items, now {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            differences(x, y, f"{where}[{i}]", out, limit)
    elif a != b:
        out.append(f"{where}: {str(a)[:60]!r} → {str(b)[:60]!r}")
    return out


def test_every_number_on_every_page_is_as_frozen():
    with gzip.open(FROZEN / "fixtures.json.gz", "rt", encoding="utf-8") as f:
        kept = json.load(f)
    live = freeze.site()
    try:
        now = freeze.ask(live, list(kept))
    finally:
        live.stop()
    moved = {u: d for u in kept if (d := differences(kept[u], now.get(u)))}
    assert not moved, ("numbers moved (if meant: python tools/freeze.py save \"why\"):\n" +
                       "\n".join(f"{u}\n    " + "\n    ".join(d) for u, d in list(moved.items())[:10]))
    # and every chart in them has its three lines, none of them blank (24 December)
    from test_small_careers import blank_lines
    blank = sorted({f"{u.split('?')[0]}{w}" for u in now for w in blank_lines(now[u])})
    assert not blank, blank


@pytest.mark.skipif(not (os.environ.get("WEEKLY") or os.environ.get("WIDE")) or sys.platform == "win32", reason="once a week (or WIDE=1), a minute or two each")
@pytest.mark.parametrize("seed", list(freeze.WIDE))
def test_the_odd_careers_are_as_frozen(seed):
    """Three small careers of the odd kinds, 240 answers of each (every page, players, sides, competitions, matches, with a schedule and goals): a mark of every part of each answer is kept
    (tools/freeze.py, save-wide). It was made on 31 December, when 1,171 of 1,228 small mistakes put into the program on purpose, in lines no test looked at, still slipped through."""
    with gzip.open(FROZEN / "wide.json.gz", "rt", encoding="utf-8") as f:
        kept = json.load(f)[str(seed)]
    now = {u: freeze.marks(v) for u, v in freeze.wide(seed).items()}
    assert set(now) == set(kept)
    moved = [f"{u} {at}" for u in kept for at in sorted(set(kept[u]) | set(now[u])) if kept[u].get(at) != now[u].get(at)]
    assert not moved, (f"{len(moved)} parts of answers moved (what they say: python tools/freeze.py wide-moved COMMIT; if meant: save-wide \"why\"):\n" + "\n".join(moved[:20]))


def test_every_kept_answer_is_of_the_tab_it_was_asked_for():
    """Found on 25 December: two tabs with a question mark in their name were asked for by a wrong address ("first%253F"), so the browser tests and this copy looked at the tab the page
    opens on instead, twice, and at those two never."""
    from urllib.parse import parse_qs, urlparse
    from server.storiespage import OLD_TABS
    with gzip.open(FROZEN / "fixtures.json.gz", "rt", encoding="utf-8") as f:
        kept = json.load(f)
    other = []
    for u, got in kept.items():
        asked = parse_qs(urlparse(u).query).get("tab", [""])[0]
        page = got.get("page") if isinstance(got, dict) and isinstance(got.get("page"), dict) else got
        if asked and isinstance(page, dict) and "tab" in page and page["tab"] != asked and asked not in OLD_TABS:
            other.append((u, page["tab"]))
    assert not other, other


def test_every_page_is_among_the_kept_answers():
    """Found on 23 December: the addresses had last been noted on 1 December, so nothing the new pages say was kept. A page added to the browser tests now
    means noting them again: python tools/freeze.py urls, then save and save-long."""
    from test_web import PAGES
    asked = set(json.loads(freeze.PAGES_ASKED.read_text(encoding="utf-8")))
    assert set(PAGES) <= asked, f"new pages not among the kept answers: {sorted(set(PAGES) - asked)[:10]}"
    kept = set(json.loads(freeze.URLS.read_text(encoding="utf-8")))
    with gzip.open(FROZEN / "fixtures.json.gz", "rt", encoding="utf-8") as f:
        assert set(json.load(f)) == kept, "the addresses were noted again but not saved: python tools/freeze.py save"

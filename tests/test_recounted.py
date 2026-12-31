"""Every page of a made-up career counted again from its scorecards (deep checks 11, 30, 64; 25 December): the checks of tools/deepcheck/charts*.py, which work every figure of the charts, the
tables and the sentences out by code of their own, on a career of makecareer.py's, with the rare things in it (super overs, follow-ons, rain, sides all out at nine down, two printed
alike). A part of its pages on every run of the tests, all of them weekly, for three careers."""

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools" / "deepcheck")]
WEEKLY = bool(os.environ.get("WEEKLY"))


@pytest.mark.parametrize("seed", [1, 2, 3, 69000] if WEEKLY else [7, 69001])             # (69000 and on: every seventh match given up at half way, so a side never bats)
def test_every_figure_is_the_scorecards(seed, tmp_path, monkeypatch):
    import counted
    import makecareer as MC
    monkeypatch.setenv("STATS_PACK_NUMBER_CHECK", "0")
    monkeypatch.setenv("STATS_PACK_QUICK_CHECK", "0")
    facts = MC.make(seed, tmp_path / "cards", years=2 if WEEKLY else 1, scale=0.4 if WEEKLY else 0.25)
    store = counted.career_of(tmp_path / "cards", tmp_path / "home", facts["my_teams"])
    got = counted.count(store, counted.everything(store, ["pages", "players", "matches", "close"], each=1 if WEEKLY else 5))
    assert not got["refused"], got["refused"][:5]
    assert not got["stumbled"], got["stumbled"][:5]
    assert not got["wrong"], f"{len(got['wrong'])} figures aren't the scorecards':\n" + "\n".join(" | ".join(map(str, w)) for w in got["wrong"][:12])
    assert got["figures"] > (200_000 if WEEKLY else 5_000), got["figures"]


def test_a_place_nobody_was_told_is_leaned_on_nowhere(tmp_path, monkeypatch):
    """31 December, find 497: when a match is given up before a side bats, its card names only that side's bowlers. The site writes them at the foot of the batting order, and eleven places took that for where they
    bat, or those bowlers for the last eleven. The same career read twice, the second time with those players written from the top of the order down: every page says the same."""
    import counted
    import makecareer as MC
    from ccstats import loader
    monkeypatch.setenv("STATS_PACK_NUMBER_CHECK", "0")
    monkeypatch.setenv("STATS_PACK_QUICK_CHECK", "0")
    facts = MC.make(69002, tmp_path / "cards", years=2 if WEEKLY else 1, scale=0.4 if WEEKLY else 0.25)
    said = []
    for home in ("foot", "top"):
        if home == "top":
            monkeypatch.setattr(loader, "_no_place", lambda k, n: 1 + k)
            monkeypatch.setattr(loader, "_ROWS", {})            # (each match's rows are kept in memory from the first reading)
        store = counted.career_of(tmp_path / "cards", tmp_path / home, facts["my_teams"])
        b = store.load("Random")[0].batting
        got = {(k, u): (code, a) for k, u, code, a in counted.everything(store, ["pages", "players", "matches", "close"], each=1 if WEEKLY else 6)}
        said.append((b.position.tolist(), got))
    (places, foot), (others, top) = said
    assert places != others, "no side of this career is known only by its bowlers: another seed"
    assert set(foot) == set(top) and len(foot) > 100
    apart = [k for k in foot if foot[k] != top[k]]
    assert not apart, f"{len(apart)} pages lean on places nobody was told: {apart[:8]}"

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

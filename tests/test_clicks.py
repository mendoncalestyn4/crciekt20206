"""A reader who clicks at random (tools/deepcheck/clicks.py), on made-up careers of a few matches and of a season: every answer comes, whole, and its figures are counted again by the deep checks' own counters
(tools/deepcheck/charts*.py, which share no code with the site). The big runs are on GitHub's machines, hundreds of careers at a time; this is a small one, on every version. Weekly: a hundred times as much."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WEEKLY = os.environ.get("WEEKLY") == "1"


def _click(tmp_path, *args) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "FIXED_REPO", "FIXED_PRINTS", "STATS_PACK_HOME")}
    got = subprocess.run([sys.executable, str(ROOT / "tools" / "deepcheck" / "clicks.py"), f"--work={tmp_path / 'work'}", str(tmp_path / "out"), "--check", *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env={**env, "PYTHONIOENCODING": "utf-8"}, cwd=ROOT)
    found = [json.loads(x) for f in (tmp_path / "out").glob("clicks*.jsonl") for x in f.read_text(encoding="utf-8").splitlines()]
    assert not found, found[:6]
    assert got.returncode == 0, (got.stdout[-1500:], got.stderr[-1500:])
    return got.stdout


# (these careers' pages were errors until 25 December: Pairs without a stand, the captain's handbook without a last innings, the planner of a career of nothing but washouts)
@pytest.mark.parametrize("few, seeds", [(3, "1746-1746"), (3, "1938-1938"), (2, "30898-30898"), (1, "11-12"), (2, "21-22")])
def test_a_reader_who_clicks_at_random_on_a_career_just_begun(tmp_path, few, seeds):
    said = _click(tmp_path, f"--made={seeds}", f"--few={few}", f"--n={2000 if WEEKLY else 90}")
    assert " 0 wrong" in said and "figures" in said


def test_a_reader_who_clicks_at_random_on_a_season(tmp_path):
    said = _click(tmp_path, "--made=31-31", "--years=1", "--scale=0.3", f"--n={4000 if WEEKLY else 160}")
    figures = int(said.rsplit(" figures", 1)[0].rsplit(" ", 1)[-1].replace(",", ""))
    assert figures > 5000, said[-400:]


@pytest.mark.weekly
def test_every_pick_is_one_the_page_takes(tmp_path):
    """The clicks are worth something only when what is picked is what the page offers: "each other" for "each" picked nothing at all until 25 December, and the meetings of two sides had never been clicked on."""
    sys.path[:0] = [str(ROOT / "tools" / "deepcheck")]
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "FIXED_REPO", "FIXED_PRINTS", "STATS_PACK_HOME")}
    subprocess.run([sys.executable, str(ROOT / "tools" / "deepcheck" / "clicks.py"), "--made=103-103", f"--work={tmp_path / 'work'}", str(tmp_path / "out"), "--n=0"], env=env, cwd=ROOT, capture_output=True)
    idle = {tuple(json.loads(x)["what"].split(":")[0].split(" ")) for f in (tmp_path / "out").glob("clicks*.jsonl") for x in f.read_text(encoding="utf-8").splitlines()}
    # (what can't be tried by itself: a name that has to be given, or one that this small career has a single choice for)
    fine = {("/api/player_filtered", "name"), ("/api/player_filtered", "series"), ("/api/player_part", "name"), ("/api/player_part", "part"), ("/api/compare", "like"), ("/api/rankings", "players"),
            ("/api/preview", "cur"), ("/api/competition", "series"), ("/api/competition", "extra"), ("/api/planner", "event"), ("/api/review", "points"), ("/api/review", "wcomp"), ("/api/honours", "comp"),
            ("/api/fixtures", "section"), ("/api/fixtures", "season"), ("/api/xray", "section"),
            ("/api/competition", "games")}               # (the games of a league: a box that is shut once its knockouts are on the cards, and every league of this career has them)
    assert not idle - fine, idle - fine

"""The deep test's checker tested itself (your "ensure it's still accurate in finding errors", 1 December): an answer
with one fault put in on purpose, of every kind it looks for, must be caught; a clean answer, and words that only look
like faults ("None of their players"), must not be."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools" / "deeptest"))
from checker import scan  # noqa: E402

CLEAN = {"title": "Batting", "missing": {}, "error": "", "played": 9, "won": 5, "win_pct": 55.6, "average": 41.25,
         "note": "None of their players has 5 innings yet.", "none": "No series has finished yet.",
         "table": {"cols": ["Team", "P", "W", "Win %", "Diff"], "rows": [["India", "9", "5", "55.6%", "+120%"], ["USA", "0", "0", "–", "–"]]},
         "list": list(range(6000))}


def test_a_clean_answer_has_no_findings():
    assert scan(CLEAN) == []


@pytest.mark.parametrize("fault, where", [
    ({"missing": {"league": "Couldn't be worked out (KeyError)"}}, "a piece failed"),
    ({"error": "boom"}, "error"),
    ({"average": float("nan")}, "nan"),
    ({"average": float("inf")}, "inf"),
    ({"won": -1}, "below 0"),
    ({"win_pct": 104.0}, "over 100%"),
    ({"note": "Average nan"}, "nan"),
    ({"note": "Best: None"}, "None"),
    ({"note": "undefined runs"}, "undefined"),
    ({"note": "Traceback (most recent call last)"}, "Traceback"),
    ({"table": {"cols": ["Team", "P", "W", "Win %"], "rows": [["India", "9", "5", "104%"]]}}, "over 100%"),
    ({"table": {"cols": ["Team", "P", "W", "Win %"], "rows": [["India", "9", "-2", "50%"]]}}, "below 0"),
    ({"table": {"cols": ["Team", "Avg"], "rows": [["India", "NaN"]]}}, "NaN"),
    ({"list": list(range(5000)) + [float("nan")]}, "nan"),       # far down a long list: never skipped
])
def test_every_kind_of_fault_is_caught(fault, where):
    found = scan({**CLEAN, **fault})
    assert found and any(where in f for f in found), (fault, found)

"""Every sentence and label of the frozen answers (tests/frozen: the test career on every run, the 20-season one), read for what is never right whatever the numbers are: a number of a
thousand without its comma in a sentence, "1 runs", "nan", "-0", a hyphen for a minus, "he", a hole. The rules, with what they let through, are tools/deepcheck/words.py's; the deep check reads
the owner's whole career by them (25 December: "heading for about nan" on more than half of all match pages, "1 wickets", "108878")."""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "deepcheck"))
import words  # noqa: E402


@pytest.mark.parametrize("which", ["fixtures", "long"])
def test_every_sentence_is_right_whatever_its_numbers(which):
    with gzip.open(ROOT / "tests" / "frozen" / f"{which}.json.gz", "rt", encoding="utf-8") as f:
        kept = json.load(f)
    found, n = words.read_all(kept.items())
    assert n > 30_000
    said = [f"{name} | {page} {at} | {got[0][0][:140]}" for (name, page, at), got in sorted(found.items())]
    assert not said, "\n".join(said[:30])


@pytest.mark.parametrize("s, rule", [
    ("The team's runs are 108878 here", "no comma"), ("needs 1 wickets", "1 with many"), ("won by 2 wicket", "many with one"), ("heading for about nan", "not a word"), ("+0% on the usual", "nought with a sign"),
    ("level with a 8-ball gap: a 8", "a or an"), ("(-4 bowling)", "a hyphen for a minus"), ("he made 50", "he or she"), ("beaten by .", "a hole"), ("won the the toss", "a word twice"), ("ended.. there", "stops"),
    ("3 catches and a run", "fielding"), ("two  spaces", "spaces"),
    ("5 wickets at –", "an average of nothing"), ("Struggles against the best sides (average –)", "an average of nothing"), ("won 0 of the last 5", "nought of them"), ("won 0 of their last 5", "nought of them"),
    ("in the last 1 match", "only one of them"), ("SA 1 win, B 0 wins in 1 meeting.", "nought of a thing"), ("2027: 0 wickets, economy 12.00", "nought of a thing"), ("0 of the 0 wickets India took", "nought of a thing")])
def test_the_rules_see_what_they_are_for(s, rule):
    assert rule in {name for name, _ in words.wrong(s)}


@pytest.mark.parametrize("s", ["Elo 1604 v 1593", "Pakistan lead on 1715 (+215)", "in 2036", "12,793 to 11,772", "1–0", "−4 bowling", "Tests 2026–27", "won by 1 wicket", "2 runs", "Best against", "10 or more", "50-over games",
                               "None of your bowlers has got them out", "an 8", "a 7", "T20 hundred"])
def test_and_let_through_what_is_right(s):
    assert list(words.wrong(s)) == []


def test_no_sign_is_made_by_hand():
    """"+3%", "−2 wins", "0": every signed figure by the one rule (stats.signed_num, signed_pct): made by hand, a change that rounds to nothing was "+0%" and a fall had a hyphen."""
    import re
    by_hand = re.compile(r"""['"]\+['"] if|:\+[.,0-9]*[dfg]?\}""")
    bad = [f"{f.name}:{n}: {line.strip()[:120]}" for d in ("ccstats", "server") for f in sorted((ROOT / d).glob("*.py")) if f.name != "stats.py"
           for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), start=1) if by_hand.search(line)]
    assert not bad, "\n".join(bad)

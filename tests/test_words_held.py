"""What has to be read in one go stays on one line, on every page: web/src/whole/jsx-runtime.ts, through which every word goes on its way there (31 December: "25 Jun / 2030", "2027– / 28",
"New Zealand 2– / 1 Sri Lanka", and lines that began with the "·" of the line before, on a dozen pages)."""
import re
from pathlib import Path

import pytest

from test_web import browser          # noqa: F401 - the fixture

SRC = Path(__file__).parents[1] / "web" / "src" / "whole" / "jsx-runtime.ts"
# (as it's written, and as it's held: "_" a space that doesn't break, "~" the joiner that isn't drawn)
SAID = [
    ("won on 8 Nov 2027", "won on 8_Nov_2027"), ("from Jun 2030 on", "from Jun_2030 on"), ("on 25 Jun they", "on 25_Jun they"),
    ("the 2027–28 season", "the 2027~–~28 season"), ("New Zealand 2–1 Sri Lanka", "New_Zealand 2~–~1 Sri_Lanka"), ("300–349 made", "300~–~349 made"),
    ("a 10-wicket win", "a 10~-~wicket win"), ("the not-out one", "the not~-~out one"), ("a one-day game", "a one~-~day game"),
    ("Kent · 24 games", "Kent_· 24_games"), ("runs & wickets", "runs_& wickets"), ("needs 40 runs more", "needs 40_runs more"),
    ("in 7 of 10 games", "in 7_of_10_games"), ("so usual 8.57 here", "so usual_8.57 here"), ("his best 224 made", "his best_224 made"),
    ("2/81 Test", "2/81_Test"), ("176 Test", "176_Test"), ("Shown from 3.", "Shown from_3."),
    ("28–12 (1 tied)", "28~–~12 (1_tied)"), ("28–12 (1 tied, 2 NR)", "28~–~12 (1_tied,_2_NR)"),
    ("W Anjum (6)", "W Anjum_(6)"), ("N Thakur (once)", "N Thakur_(once)"), ("best against West Indies", "best against West_Indies"),
    ("made by B Stokes at Lord's today", "made by B_Stokes at Lord's today"), ("🏆 Champions", "🏆_Champions"),
    # (and nothing else is touched)
    ("P Scott", "P Scott"), ("India won the toss", "India won the toss"), ("One-Day Cup", "One-Day Cup"), ("", ""), ("a – b", "a – b"),
]


def held_in_the_browser(pg):
    """`held` as the site has it: its lines taken from the file, without the types."""
    text = SRC.read_text(encoding="utf-8")
    text = text[text.index("const NB ="):text.index("const LEFT =")]
    for a, b in ((": [RegExp, string][]", ""), ("export function held(s: string): string", "function held(s)")):
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    # (sent letter by letter: conftest.py reads every other text as a person would)
    return lambda xs: ["".join(map(chr, x)) for x in pg.evaluate("([code, xs]) => new Function('xs', code + '\\nreturn xs.map((x) => [...held(x)].map((c) => c.codePointAt(0)))')(xs)", [text, xs])]


def test_what_belongs_together_is_held_together(browser):      # noqa: F811
    pg = browser.new_page()
    try:
        held = held_in_the_browser(pg)
        got = [x.replace("\u00a0", "_").replace("\u2060", "~") for x in held([a for a, _ in SAID])]
        assert [(a, g) for (a, w), g in zip(SAID, got) if g != w] == []
        again = held(held([a for a, _ in SAID]))
        assert [re.sub("\u2060+", "\u2060", x) for x in again] == held([a for a, _ in SAID]), "said twice over (a text handed on by a component) it stays as it is"
    finally:
        pg.close()


@pytest.mark.parametrize("name", ["tsconfig.json", "vite.config.ts"])
def test_every_word_goes_through_it(name):
    """The site is built with it (else every rule above is never used)."""
    assert "whole" in (SRC.parents[2] / name).read_text(encoding="utf-8")

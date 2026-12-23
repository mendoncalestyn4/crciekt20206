"""How things are said on every page: one check for each whole kind of slip, over the site's own sources, so a page made
later can't bring it back (the pages themselves are read in tests/test_web.py and tests/test_small_careers.py)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sorted([*(ROOT / "server").glob("*.py"), *(ROOT / "ccstats").glob("*.py")])
TS = sorted([*(ROOT / "web" / "src").rglob("*.ts"), *(ROOT / "web" / "src").rglob("*.tsx")])


def shown(path: Path) -> list[tuple[int, str]]:
    """The texts of a Python file that can be shown: every string but the notes at the top of a file, a class or a function."""
    t = ast.parse(path.read_text(encoding="utf-8"))
    notes = {id(x.body[0].value) for x in ast.walk(t) if isinstance(x, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
             and x.body and isinstance(x.body[0], ast.Expr) and isinstance(x.body[0].value, ast.Constant)}
    return [(x.lineno, x.value) for x in ast.walk(t) if isinstance(x, ast.Constant) and isinstance(x.value, str) and id(x) not in notes]


def drawn(path: Path) -> list[tuple[int, str]]:
    """The lines of a page's source without its comments."""
    s = re.sub(r"/\*.*?\*/|^[ \t]*//[^\n]*|[ \t]//[ \t][^\n]*", lambda m: "\n" * m.group().count("\n"), path.read_text(encoding="utf-8"), flags=re.S | re.M)
    return list(enumerate(s.split("\n"), 1))


def test_an_arrow_stays_with_the_words_before_it():
    """Found on 23 December: "Open that match / →", the arrow alone on the next line. Every arrow after words has a space before it that
    never breaks, wherever it's written."""
    bad = [f"{p.relative_to(ROOT)}:{n}" for p in PY for n, s in shown(p) if " →" in s] + \
          [f"{p.relative_to(ROOT)}:{n}" for p in TS for n, s in drawn(p) if " →" in s]
    assert not bad, bad


def test_a_names_apostrophe_goes_through_one_helper():
    """Found on 23 December: "Gujarat Titans's chance" on 17 pages. A name's "'s" is written by `poss` (ccstats/stats.py, web/src/notes/common.tsx):
    a name ending in s takes just the apostrophe."""
    bad = []
    for p in PY:
        for x in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(x, ast.JoinedStr):
                for a, b in zip(x.values, x.values[1:]):
                    if isinstance(a, ast.FormattedValue) and isinstance(b, ast.Constant) and re.match(r"['’]s\b", str(b.value)):
                        bad.append(f"{p.relative_to(ROOT)}:{x.lineno}")
    for p in TS:
        if p.name != "common.tsx":
            bad += [f"{p.relative_to(ROOT)}:{n}" for n, s in drawn(p) if re.search(r"(?:\}|</\w+>|/>)['’]s\b", s)]
    assert not bad, bad


def test_the_helper_itself():
    from ccstats.stats import often, poss
    assert [poss(x) for x in ("England", "West Indies", "Gujarat Titans", "K Nicholls")] == ["England's", "West Indies'", "Gujarat Titans'", "K Nicholls'"]
    assert [often(x) for x in (0, 1, 2, 3, 11)] == ["never", "once", "twice", "3 times", "11 times"]


NOUNS = ("runs|games|matches|wickets|balls|overs|points|places|players|wins|defeats|draws|seasons|times|hundreds|fifties|days|teams|sides|batters|bowlers|years|chases|sixes|"
         "fours|boundaries|tosses|stands|pairs|debuts|tests|names|cards|spells|titles|meetings|competitions|formats|goals|weeks|months")
# a word in front that isn't a number: a side's or a competition's name, a kind of match, which one it is
WORDS = re.compile(r"^(poss|as_word|ordinal|a_or_an|a_an|SG\.\w*word|called)\(|^(label|word|venue|team|fmt_|noun|where|kind|unit|who)$|\['format'\]|\.format$|\.title\(\)")
ALWAYS_MORE = {     # (never one: each is only said from this many up)
    "tags.py": "a tag needs dozens of them", "selection.py": "a big innings or haul", "hall.py": "a first of 50, 100 or more", "players.py": "a landmark, or an innings' balls beside its score",
    "alerts.py": "a row of three or more", "styleguide.py": "the examples' own", "rankings.py": "100 games or more", "preview.py": "said only from two games up"}


FINE = {            # (one is said apart in the same sentence, or can't be; or it's a name)
    ("excitement.py", "flips"): "from three", ("excitement.py", "swing"): "a match's whole swing", ("fixtures.py", "n"): "too many in a series", ("matchstory.py", "len(top)"): "from four",
    ("matchstory.py", "o"): "from ten overs", ("races.py", "p"): "a player's name", ("scouting.py", "what"): "a kind of competition", ("stats.py", "k"): "the helper itself",
    ("teamplay.py", "left_"): "one is a win", ("round9.py", "a"): "a figure with decimals", ("round9.py", "b"): "a figure with decimals", ("seasonpage.py", "len(x)"): "one is said apart",
    ("seriesmarkspage.py", "len(r.teams)"): "from three", ("teampage.py", "bars_for(base_kind)['close_runs']"): "a bar of the code", ("teampage.py", "b_['close_runs']"): "a bar of the code",
    ("teampage.py", "venue.replace('all', 'overall')"): "a word", ("teampage.py", "len(tbl) - 1"): "one is said apart", ("tvtpage.py", "' + '.join(map(as_word, secs_of(section)))"): "a word",
    ("tvtpage.py", "a"): "a side's name", ("tvtpage.py", "b"): "a side's name", ("tvtpage.py", "n_met"): "one is said apart", ("xilab.py", "'four' if bk['u']['main'] == 4 else 'five'"): "a word"}


def _counts(path: Path) -> list[str]:
    """Where a number is followed by the word for several of something ("{n} games") without `counted`, which says "1 game"."""
    out = []
    for x in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(x, ast.JoinedStr):
            continue
        for a, b in zip(x.values, x.values[1:]):
            if not (isinstance(a, ast.FormattedValue) and isinstance(b, ast.Constant) and re.match(rf"\s(?:{NOUNS})\b", str(b.value))):
                continue
            said, spec = ast.unparse(a.value), "".join(str(v.value) for v in a.format_spec.values if isinstance(v, ast.Constant)) if a.format_spec else ""
            if re.search(r"\.[1-9]f", spec) or re.search(r"_f1\(|fmt\(.*, [12]\)|^one\(", said) or WORDS.search(said) or re.fullmatch(r"([\w']+\.)?[A-Z][A-Z_0-9]+(\[.*\])?( // 6)?", said):
                continue      # (a figure with decimals, a word, a number written in the code)
            if (path.name, said) not in FINE:
                out.append(f"{path.name}:{x.lineno}: {{{said}}}{str(b.value)[:14]}")
    return out


def test_one_of_a_thing_is_never_said_as_several():
    """Found by the smallest careers on Windows, 23 December: "won 100% of the 1 games with a winner", "1 runs more than a usual attack". A number that isn't
    written in the code goes through `counted` (or says one apart in the same sentence)."""
    bad = [w for p in PY if p.name not in ("parser.py", "readback.py", "demo_league.py", "demo.py") and p.name not in ALWAYS_MORE for w in _counts(p)]
    assert not bad, "\n".join(bad)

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

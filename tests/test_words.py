"""How things are said on every page: one check for each whole kind of slip, over the site's own sources, so a page made
later can't bring it back (the pages themselves are read in tests/test_web.py and tests/test_small_careers.py)."""

from __future__ import annotations

import ast
import gzip
import json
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
WORDS = re.compile(r"^(poss|as_word|ordinal|a_or_an|a_an|SG\.\w*word|called)\(|^(label|word|venue|team|fmt_|noun|where|kind|unit|who|what)$|\['format'\]|\.format$|\.title\(\)")
ALWAYS_MORE = {     # (never one: each is only said from this many up)
    "tags.py": "a tag needs dozens of them", "selection.py": "a big innings or haul", "hall.py": "a first of 50, 100 or more", "players.py": "a landmark, or an innings' balls beside its score",
    "alerts.py": "a row of three or more", "styleguide.py": "the examples' own", "rankings.py": "100 games or more", "preview.py": "said only from two games up"}


FINE = {            # (one is said apart in the same sentence, or can't be; or it's a name)
    ("fixtures.py", "n"): "too many in a series", ("matchstory.py", "len(top)"): "from four",
    ("matchstory.py", "o"): "from ten overs", ("races.py", "p"): "a player's name", ("stats.py", "k"): "the helper itself",
    ("teamplay.py", "left_"): "one is a win", ("round9.py", "a"): "a figure with decimals", ("round9.py", "b"): "a figure with decimals", ("seasonpage.py", "len(x)"): "one is said apart",
    ("seriesmarkspage.py", "len(r.teams)"): "from three", ("teampage.py", "bars_for(base_kind)['close_runs']"): "a bar of the code", ("teampage.py", "b_['close_runs']"): "a bar of the code",
    ("teampage.py", "venue.replace('all', 'overall')"): "a word", ("teampage.py", "len(tbl) - 1"): "one is said apart", ("tvtpage.py", "' + '.join(map(as_word, secs_of(section)))"): "a word",
    ("teamlook.py", "'both' if n_sides == 2 else f'all {n_sides}'"): "a word", ("teamlook.py", "WORDS.get(len(h['bowl']), len(h['bowl']))"): "from two", ("teamlook.py", "sides"): "from two",
    ("seasonlook.py", "g['section']"): "a competition's name", ("seasonlook.py", "what"): "a competition's name", ("upclose.py", "'two of the' if n > 1 else 'the'"): "a word", ("leaderlook.py", "years[:-2] if years.endswith('.0') else years"): "from 1.9 up",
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


# the word for what's counted, when it comes from a variable ("{n} {what}")
A_WORD = re.compile(r"\b(what|what_|unit|unit_of|noun|word|thing|things)\b")
FINE_WORD = {       # (never one, a figure with decimals, or the word already fits the number)
    ("arc.py", "more"): "a word", ("depth.py", "r.next"): "a landmark", ("fixtures.py", "n"): "the helper itself", ("fixtures.py", "goal.get('format')"): "a format's name", ("goals.py", "k"): "the name beside it fits the number",
    ("matchstory.py", "who"): "a name", ("planning.py", "w"): "from three", ("planning.py", "lo"): "from three", ("planning.py", "unbeaten"): "from five", ("planning.py", "ub"): "from four", ("planning.py", "lv"): "from three",
    ("teamplay.py", "a_an(noun)"): "a word", ("fixturespage.py", "r.next"): "a landmark", ("insightlook.py", "len(pts)"): "from three", ("insightspage.py", "int(r.need)"): "unit() fits the number", ("insightspage.py", "step"): "a landmark",
    ("leaderlook.py", "len(d)"): "from three", ("leaderspage.py", "int(r.now_run)"): "won, lost or drawn", ("myteam.py", "r.next"): "a landmark", ("myteam.py", "r.landmark"): "a landmark", ("playerlook.py", "val(average)"): "a figure with decimals",
    ("playerlook.py", "val(big['value'])"): "a figure with decimals", ("playerlook.py", "val(mid['value'])"): "a figure with decimals", ("playerpage.py", "r.milestone"): "a landmark", ("playerpage.py", "r.taken"): "50 wickets or 1,000 runs take more than one",
    ("round9.py", "v"): "a figure with decimals, or two and more", ("round9.py", "SG.with_team(t.player, t.team)"): "a name", ("storiespage.py", "r.next"): "a landmark", ("storiespage.py", "ms"): "a landmark",
    ("storiespage.py", "r.taken"): "50 wickets or 1,000 runs take more than one",
    ("insightcharts.tsx", "n(r.total)"): "unit() fits the number", ("sidelook.tsx", "w.mine"): "a figure", ("storylook.tsx", "said(l, r.value)"): "a figure with decimals", ("wrapped.tsx", "line"): "words", ("wrapped.tsx", "s.big"): "the server's own words",
    ("Settings.tsx", 's.of.toLocaleString("en-GB")'): "the server's word fits the number", ("insights.tsx", "d.step"): "a landmark", ("Insights.tsx", 'aAn(d.what ?? "")'): "a word", ("Leaders.tsx", 'r.landmark.toLocaleString("en-GB")'): "a landmark"}


def test_one_of_a_thing_is_never_said_as_several_when_the_word_comes_from_a_variable():
    """24 December: "took the biggest step up with the ball, 1 wickets to 26" on a side up close, the word written as {what}. Such a number goes through `counted` (or `plural` on the page) too."""
    bad = []
    for p in PY:
        for x in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(x, ast.JoinedStr):
                for a, b, c in zip(x.values, x.values[1:], x.values[2:]):
                    if isinstance(a, ast.FormattedValue) and isinstance(b, ast.Constant) and re.fullmatch(r"\s", str(b.value)) and isinstance(c, ast.FormattedValue) and A_WORD.search(ast.unparse(c.value)) \
                            and (p.name, ast.unparse(a.value)) not in FINE_WORD:
                        bad.append(f"{p.name}:{x.lineno}: {{{ast.unparse(a.value)}}} {{{ast.unparse(c.value)}}}")
    for p in TS:
        bad += [f"{p.name}:{n}: {m.group(0)}" for n, s in drawn(p) for m in re.finditer(r"\$?\{([^{}]+)\} \$?\{([^{}]+)\}", s) if A_WORD.search(m.group(2)) and (p.name, m.group(1)) not in FINE_WORD]
    assert not bad, "\n".join(bad)


def _tables(x):
    """Every table in an answer: {cols, rows}."""
    if isinstance(x, dict):
        if isinstance(x.get("cols"), list) and isinstance(x.get("rows"), list) and x["rows"] and all(isinstance(r, list) for r in x["rows"]):
            yield x
        for v in x.values():
            yield from _tables(v)
    elif isinstance(x, list):
        for v in x:
            yield from _tables(v)


def test_records_under_one_heading_read_alike():
    """24 December: "151–5–102" stood under "W–L", and "5–3" under "5–2–3" in the same column. A record is won–lost, or won–drawn–lost for every row of a table as soon as
    one of them has a draw; read from the kept answers of every page, and from the pages' own code for the order."""
    kept = {}
    for name in ("fixtures", "long"):
        with gzip.open(ROOT / "tests" / "frozen" / f"{name}.json.gz", "rt", encoding="utf-8") as f:
            kept |= {f"{name}: {u}": a for u, a in json.load(f).items()}
    a_record, bad, seen = re.compile(r"\d+(?:–\d+){1,2}(?: \(.*\))?$"), [], 0
    for u, a in kept.items():
        for t in _tables(a):
            for k, head in enumerate(t["cols"]):
                cells = [r[k] for r in t["rows"] if k < len(r) and isinstance(r[k], str) and a_record.match(r[k])]
                if len(cells) < 2 or len(cells) < len(t["rows"]) / 2 or not re.search(r"[Rr]ecord|[Ww]on|half|W–", str(head)):
                    continue
                seen += 1
                parts = {c.split(" (")[0].count("–") for c in cells}
                if len(parts) > 1 or (str(head).endswith("W–L") and parts != {1}) or ("drawn" in str(head) and parts != {2}):
                    bad.append(f"{u[:110]}: {head}: {cells[:4]}")
    assert seen >= 10 and not bad, "\n".join(sorted(set(bad))[:20])
    order = [f"{p.name}:{n}" for p in TS for n, s in drawn(p) if re.search(r"\.lost\}[^`]*–\$\{\w+\.drawn", s)]
    assert not order, f"won–drawn–lost is the order (wdl in web/src/format.ts): {order}"


def test_a_competition_has_one_name_in_every_picker():
    """24 December: "Test + 2 more" on the team page beside "Tests + 2 more" in the box under it."""
    bad = [f"{p.name}:{n}" for p in TS for n, s in drawn(p) if "<Drop " in s and "say={fmtOf}" in s]
    assert not bad, bad


def test_a_format_is_never_made_plural_by_adding_an_s():
    """24 December: "most often in First-classs" (and an alert would have said "have won 5 First-classs in a row"): every such place says it with games_of
    (ccstats/stats.py) or gamesOf (web/src/format.ts)."""
    from ccstats.competitions import FIRST_CLASS, HUNDRED, LIST_A, T20
    from ccstats.stats import games_of
    assert [games_of(f) for f in ("Test", "ODI", "T20I", T20, FIRST_CLASS, LIST_A, HUNDRED)] == ["Tests", "ODIs", "T20Is", "T20s", "first-class games", "one-day games", "Hundred games"]
    adds = re.compile(r"""(?:\bformat(?:['"]\])?|\bfmt_?)\}s\b""")
    bad = [f"{p.name}:{n}" for p in [*(ROOT / "server").glob("*.py"), *(ROOT / "ccstats").glob("*.py"), *TS] for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
           if adds.search(line) and "def games_of" not in line and 'return f"{fmt}s" if fmt in' not in line and "`${fmt}s` : `" not in line]
    assert not bad, bad


def test_no_name_in_the_code_is_undefined():
    """24 December: a name left behind when a piece moved to another file is only noticed when that very line runs, on the owner's PC. Every name the server and the
    engine use is one the file knows."""
    import builtins
    import symtable
    bad = []
    for p in PY:
        top = symtable.symtable(p.read_text(encoding="utf-8"), str(p), "exec")
        known = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()} | set(dir(builtins)) | {"__file__", "__name__", "__doc__"}
        todo = [top]
        while todo:
            t = todo.pop()
            todo += t.get_children()
            # (Python calls every name of a function that is itself named "top" global: hence the last two; and names like __conditional_annotations__ are its own, in 3.14)
            bad += [f"{p.name}: {s.get_name()} in {t.get_name()}" for s in t.get_symbols() if s.is_referenced() and s.is_global() and s.get_name() not in known and not s.is_parameter() and not s.is_local()
                    and not (s.get_name().startswith("__") and s.get_name().endswith("__"))]
    assert not bad, bad


def test_nobody_is_called_he_or_she():
    """A name on a scorecard doesn't say who somebody is: every sentence the site shows says "they" (24 December: four still said "he" or "him", one on a player's page when
    the picks leave no match, three on Data check)."""
    says = re.compile(r"\b(he|his|him|himself|she|her|hers|herself)\b", re.I)
    bad = []
    for p in PY:
        tree = ast.parse(p.read_text(encoding="utf-8"))
        notes = {id(x.body[0].value) for x in ast.walk(tree) if isinstance(x, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and x.body and isinstance(x.body[0], ast.Expr)}
        bad += [f"{p.name}:{x.lineno}: {x.value[:80]!r}" for x in ast.walk(tree) if isinstance(x, ast.Constant) and isinstance(x.value, str) and id(x) not in notes and says.search(x.value)]
    for p in TS:
        bad += [f"{p.name}:{n}: {s.strip()[:80]}" for n, s in drawn(p) if says.search(s)]
    assert not bad, "\n".join(bad)

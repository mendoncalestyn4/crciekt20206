"""covermap.py: which lines of the program each test runs (deep checks 59 and 60).

    python tools/deepcheck/covermap.py run OUT K/N [pytest arguments]     every test (or this machine's share), under coverage; writes OUT/map-K.json.gz
    python tools/deepcheck/covermap.py merge OUT.json.gz MAP.json.gz ...  the shares put together
    python tools/deepcheck/covermap.py unseen MAP.json.gz                 the lines no test runs, function by function

The map: {"files": {file: {line: [test numbers]}}, "tests": [test names], "took": [seconds], "all": {...}}. A line that ran while a test was being set up (a career read once for a whole
file of tests) counts for every test of that file: each of them stands on it. Used to run, for a small mistake put in on purpose, exactly the tests that could notice it."""

from __future__ import annotations

import gzip
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTS = ("ccstats", "server", "desktop")
CLOCK = time.perf_counter       # (kept by itself: some tests turn time.time forward)


class Watch:
    """Tells coverage which test is running, set-up apart from the test itself."""

    def __init__(self, cov):
        self.cov, self.took = cov, defaultdict(float)

    def _in(self, item, phase):
        import pytest  # noqa: F401
        self.cov.switch_context(f"{item.nodeid}|{phase}")
        t = CLOCK()
        yield
        self.took[item.nodeid] += CLOCK() - t if phase == "run" else 0
        self.cov.switch_context("")

    import pytest as _p

    @_p.hookimpl(hookwrapper=True)
    def pytest_runtest_setup(self, item):
        yield from self._in(item, "setup")

    @_p.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        yield from self._in(item, "run")


def run(out: Path, share: str, more: list[str]) -> int:
    os.environ["COVERAGE_CORE"] = "ctrace"
    import coverage
    import pytest
    out.mkdir(parents=True, exist_ok=True)
    k = share.split("/")[0]
    os.environ["TEST_SHARD"] = share
    sys.path.insert(0, str(ROOT))
    cov = coverage.Coverage(data_file=str(out / f"cov-{k}"), source=[str(ROOT / p) for p in PARTS], branch=False, concurrency=["thread"], config_file=False)
    cov.start()
    w = Watch(cov)
    code = pytest.main(["-q", "-p", "no:cacheprovider", "-x" if os.environ.get("STOP") else "-q", *more], plugins=[w])
    cov.stop()
    cov.save()
    d = cov.get_data()
    tests, number, files = [], {}, {}
    no = lambda t: number.setdefault(t, len(number))       # noqa: E731
    for f in d.measured_files():
        rows = {}
        for line, ctxs in d.contexts_by_lineno(f).items():
            rows[line] = sorted({no(c) for c in ctxs})
        files[str(Path(f).relative_to(ROOT)).replace("\\", "/")] = rows
    tests = [t for t, _ in sorted(number.items(), key=lambda x: x[1])]
    from coverage.python import PythonParser
    lines = {}
    for p in PARTS:
        for f in sorted((ROOT / p).glob("*.py")):
            ps = PythonParser(text=f.read_text(encoding="utf-8"), filename=str(f))
            ps.parse_source()
            lines[f"{p}/{f.name}"] = sorted(ps.statements - ps.excluded)
    with gzip.open(out / f"map-{k}.json.gz", "wt", encoding="utf-8") as g:
        json.dump(dict(files=files, tests=tests, took=dict(w.took), lines=lines), g)
    (out / f"cov-{k}").unlink(missing_ok=True)
    print("tests ended with", code)
    return int(code)


def merge(to: Path, parts: list[Path]) -> None:
    files: dict = defaultdict(lambda: defaultdict(set))
    took, lines, everyone = {}, {}, set()
    for p in parts:
        with gzip.open(p, "rt", encoding="utf-8") as g:
            m = json.load(g)
        took |= m["took"]
        lines |= m["lines"]
        everyone |= set(m["took"])
        for f, rows in m["files"].items():
            for line, nos in rows.items():
                files[f][int(line)] |= {m["tests"][i] for i in nos}
    names = sorted(everyone)
    number = {t: i for i, t in enumerate(names)}
    of_file = defaultdict(list)
    for t in names:
        of_file[t.split("::")[0]].append(number[t])
    out: dict = {}
    for f, rows in files.items():
        out[f] = {}
        for line, ctxs in rows.items():
            s: set = set()
            for c in ctxs:
                if not c:
                    continue
                t, _, phase = c.rpartition("|")
                s |= set(of_file[t.split("::")[0]]) if phase == "setup" else {number[t]} if t in number else set()
            out[f][line] = sorted(s) or [-1]        # (-1: only while the modules were being read, or between tests)
    with gzip.open(to, "wt", encoding="utf-8") as g:
        json.dump(dict(files=out, tests=names, took=[round(took.get(t, 0), 2) for t in names], lines=lines), g)
    print(len(names), "tests,", sum(len(v) for v in out.values()), "lines run,", sum(len(v) for v in lines.values()), "lines there are")


def unseen(path: Path) -> None:
    import ast
    with gzip.open(path, "rt", encoding="utf-8") as g:
        m = json.load(g)
    total = 0
    for f, lines in sorted(m["lines"].items()):
        ran = set(map(int, m["files"].get(f, {})))
        src = (ROOT / f).read_text(encoding="utf-8")
        text, tree = src.splitlines(), ast.parse(src)
        spans = [(n.lineno, n.end_lineno, n.name) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        by: dict = defaultdict(list)
        for x in lines:
            if x not in ran:
                inside = [s for s in spans if s[0] <= x <= s[1]]
                by[min(inside, key=lambda s: s[1] - s[0])[2] if inside else "(module)"].append(x)
        if by:
            n = sum(map(len, by.values()))
            total += n
            print(f"\n{f}: {n} of {len(lines)} lines")
            for name, xs in by.items():
                print(f"  {name}")
                for x in xs:
                    print(f"    {x}: {text[x - 1].strip()[:170]}")
    print("\nin all", total, "of", sum(map(len, m["lines"].values())))


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "run":
        sys.exit(run(Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4:]))
    if what == "merge":
        merge(Path(sys.argv[2]), [Path(x) for x in sys.argv[3:]])
    if what == "unseen":
        unseen(Path(sys.argv[2]))

"""mutate.py: small mistakes put into the program on purpose, one at a time; every one of them should be noticed by a test (deep check 59).

    python tools/deepcheck/mutate.py run MAP.json.gz OUT K/N [--each 3] [--seed 1] [--files a.py,b.py] [--procs 4] [--most 400]
    python tools/deepcheck/mutate.py show OUT ...        what slipped through, function by function
    python tools/deepcheck/mutate.py slipped OLD FILE OUT ...      those that slipped through (tried on the commit OLD), written down so they can be tried again on the code as it is now
    python tools/deepcheck/mutate.py again FILE OUT K/N [--procs 4] [--tests a,b]      each of them once more, on the tests written since

A mistake is one of the kinds people really make: < for <=, + for -, a number one too high, "and" for "or", the wrong end of a list, the biggest for the smallest, two branches the wrong
way round, a step left out. For each function up to --each a dozen lines are picked (the same picks on every machine), K/N is this machine's share. Each mistake is put into a copy of the
program, and the tests that run that line (covermap.py says which) run on it until one fails: quickest first, up to --most seconds of them. Found (or the program hangs or won't start): good.
Not found: it's written down, and either the line is given a test or it's shown to make no difference."""

from __future__ import annotations

import ast
import gzip
import json
import multiprocessing as mp
import os
import random
import re
import shutil
import signal
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
SUMS = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.FloorDiv: ast.Div, ast.Mod: ast.Mult}
NAMES = {"min": "max", "max": "min", "any": "all", "all": "any", "idxmax": "idxmin", "idxmin": "idxmax", "head": "tail", "tail": "head", "first": "last", "last": "first", "nlargest": "nsmallest",
         "nsmallest": "nlargest", "mean": "median", "sum": "max", "cumsum": "cummax", "floor": "ceil", "ceil": "floor", "nunique": "count", "startswith": "endswith", "median": "mean",
         "cummax": "cummin", "ffill": "bfill", "shift": "abs"}


# tests that wait for things to happen, which can fail by themselves on a machine this busy (used only where nothing else runs the line)
BY_THE_CLOCK = re.compile(r"test_(speed|midway|web\w*|program|progress|number_check|disk_full)\.py")


def mistakes(src: str) -> list[dict]:
    """Every small mistake that can be put into this file: where, what it was, what it becomes."""
    tree, out = ast.parse(src), []
    lines = src.splitlines(keepends=True)
    starts = [0]
    for x in lines:
        starts.append(starts[-1] + len(x.encode()))
    raw = src.encode()
    at = lambda ln, col: starts[ln - 1] + col        # noqa: E731
    skip: set = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            skip |= {id(y) for x in n.values if isinstance(x, ast.FormattedValue) and x.format_spec for y in ast.walk(x.format_spec)}
            if sys.version_info < (3, 12):
                skip |= {id(y) for y in ast.walk(n)}
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            skip.add(id(n.body[0].value))
        if isinstance(n, ast.arg) and n.annotation:
            skip |= {id(y) for y in ast.walk(n.annotation)}
        if isinstance(n, ast.AnnAssign):
            skip |= {id(y) for y in ast.walk(n.annotation)}
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.returns:
            skip |= {id(y) for y in ast.walk(n.returns)}
    spans = [(n.lineno, n.end_lineno, n.name) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]

    def add(node, new: str, kind: str):
        a, b = at(node.lineno, node.col_offset), at(node.end_lineno, node.end_col_offset)
        was = raw[a:b].decode()
        inside = [s for s in spans if s[0] <= node.lineno <= s[1]]
        out.append(dict(a=a, b=b, line=node.lineno, func=min(inside, key=lambda s: s[1] - s[0])[2] if inside else "", kind=kind, was=was, now=new))

    def said(node):
        return "(" + ast.unparse(node) + ")"

    for n in ast.walk(tree):
        if id(n) in skip:
            continue
        if isinstance(n, ast.Compare):
            for i, op in enumerate(n.ops):
                if type(op) in SWAP:
                    m = ast.Compare(n.left, [SWAP[type(op)]() if j == i else o for j, o in enumerate(n.ops)], n.comparators)
                    add(n, said(m), "compare")
        elif isinstance(n, ast.BinOp) and type(n.op) in SUMS and not (isinstance(n.left, (ast.JoinedStr, ast.List)) or isinstance(n.right, (ast.JoinedStr, ast.List))
                                                                     or any(isinstance(z, ast.Constant) and isinstance(z.value, str) for z in (n.left, n.right))):
            add(n, said(ast.BinOp(n.left, SUMS[type(n.op)](), n.right)), "sum")
        elif isinstance(n, ast.BoolOp):
            add(n, said(ast.BoolOp(ast.Or() if isinstance(n.op, ast.And) else ast.And(), n.values)), "and/or")
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            add(n, said(n.operand), "not left out")
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and not isinstance(n.operand, ast.Constant):
            add(n, said(n.operand), "minus left out")
        elif isinstance(n, ast.Constant) and not isinstance(n.value, (str, bytes)) and n.value is not None and n.value is not Ellipsis:
            v = n.value
            new = str(not v) if isinstance(v, bool) else str(v + 1) if isinstance(v, int) else repr(round(v * 1.2, 6) if v else 1.0)
            add(n, new, "number")
        elif isinstance(n, ast.IfExp):
            add(n, said(ast.IfExp(n.test, n.orelse, n.body)), "branches swapped")
        elif isinstance(n, ast.If):
            add(n.test, "(not (" + ast.unparse(n.test) + "))", "if the wrong way round")
        elif isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and f.id in NAMES:
                add(f, NAMES[f.id], "wrong function")
            elif isinstance(f, ast.Attribute) and f.attr in NAMES:
                add(f, said(f.value)[0:] + "." + NAMES[f.attr], "wrong function")
        elif isinstance(n, ast.Continue):
            add(n, "pass", "step left out")
        elif isinstance(n, ast.AugAssign) and type(n.op) in (ast.Add, ast.Sub):
            m = ast.AugAssign(n.target, SUMS[type(n.op)](), n.value)
            add(n, ast.unparse(m), "sum")
    seen, good = set(), []
    for m in out:
        k = (m["a"], m["b"], m["now"])
        if k in seen or m["was"] == m["now"]:
            continue
        seen.add(k)
        good.append(m)
    return good


def picks(cover: dict, each: float, seed: int, files: list[str]) -> list[dict]:
    """The mistakes to try: from every function some, spread over its lines (--each per dozen lines of it)."""
    out = []
    for f in sorted(cover["lines"]):
        if files and not any(f.endswith(x) for x in files):
            continue
        src = (ROOT / f).read_text(encoding="utf-8")
        ran = {int(k): v for k, v in cover["files"].get(f, {}).items()}
        by = defaultdict(list)
        for m in mistakes(src):
            by[m["func"]].append(m)
        for func, ms in by.items():
            rnd = random.Random(f"{seed}{f}{func}")
            n = max(1, round(len({m["line"] for m in ms}) * each / 12))
            rnd.shuffle(ms)
            taken, on = [], set()
            whole = len({x["line"] for x in ms})
            for m in ms:
                if m["line"] in on and len(on) < whole:
                    continue
                on.add(m["line"])
                taken.append(m)
                if len(taken) >= n:
                    break
            for m in taken:
                out.append(dict(file=f, tests=ran.get(m["line"], []), **m))
    return out


def _child(home: str, tests: list[str], q) -> None:
    os.setsid()
    os.chdir(home)
    sys.path[:0] = [home, home + "/tests"]
    sys.dont_write_bytecode = True
    fd = os.open(home + "/said.txt", os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
    os.dup2(fd, 1)
    os.dup2(fd, 2)
    import pytest

    class First:
        name = ""

        def pytest_runtest_logreport(self, report):
            if report.failed and not self.name:
                self.name = report.nodeid

        def pytest_collectreport(self, report):
            if report.failed and not self.name:
                self.name = "(won't start) " + report.nodeid
    w = First()
    try:
        code = int(pytest.main(["-x", "-q", "-p", "no:cacheprovider", *tests], plugins=[w]))
    except BaseException as e:      # noqa: BLE001
        code, w.name = 99, f"({type(e).__name__})"
    q.put((code, w.name))
    q.close()
    q.join_thread()
    os._exit(0)


def attempt(home: str, tests: list[str], limit: float) -> tuple[str, str]:
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    p = ctx.Process(target=_child, args=(home, tests, q))
    p.start()
    try:
        code, name = q.get(timeout=limit)
    except Exception:       # noqa: BLE001  (nothing came: it hangs, or it died)
        code, name = -1, "(hangs)" if p.is_alive() else "(died)"
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    p.join(5)
    return ("not found" if code == 0 else "nothing ran" if code == 5 else "can't be read" if name.startswith("(won't start)") else "found"), name


def worker(no: int, todo, done, cover: dict, most: float) -> None:
    import numpy  # noqa: F401
    import pandas  # noqa: F401
    import pytest  # noqa: F401
    home = tempfile.mkdtemp(prefix=f"mut{no}-")
    for x in ("ccstats", "server", "tests", "tools", "desktop", "web/dist", "web/src", "logos", "design", "requirements.txt"):
        a, b = ROOT / x, Path(home) / x
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(a, b, ignore=shutil.ignore_patterns("__pycache__")) if a.is_dir() else shutil.copy(a, b) if a.exists() else None
    clean, red = set(), set()       # (tests that pass on the code as it is, and those that don't: one that's red anyway catches nothing. On 31 December one was, and "caught" all 1,228)
    names, took = cover["tests"], [t if 0 < t < 1000 else 20 for t in cover["took"]]        # (a test that turns the clock forward says nonsense)
    while True:
        m = todo.get()
        if m is None:
            break
        t0 = time.time()
        f = Path(home) / m["file"]
        raw = (ROOT / m["file"]).read_bytes()
        f.write_bytes(raw[: m["a"]] + m["now"].encode() + raw[m["b"]:])
        tests = [t for t in m["tests"] if t >= 0]
        tests = [t for t in tests if not BY_THE_CLOCK.search(names[t])] or tests
        if not tests:
            res, by, ran = "no test runs it", "", 0
        else:
            slow = lambda t: took[t]      # noqa: E731
            tests.sort(key=slow)
            # the quickest ones first, together; then more and more of the rest, until one fails or the time is up
            res, by, ran, spent, i, size = "not found", "", 0, 0.0, 0, 12
            while i < len(tests) and res == "not found":
                part = tests[i: i + size]
                need = sum(took[t] for t in part)
                if i and spent + need > most:
                    part = [t for t in part if took[t] < 20][:6]
                    if not part or spent > most * 1.5:
                        break
                    need = sum(took[t] for t in part)
                res, by = attempt(home, [names[t] for t in part] + [x for r in sorted(red) for x in ("--deselect", r)], need * 5 + 90)
                while res == "found" and "::" in by and by not in clean:
                    f.write_bytes(raw)
                    if attempt(home, [by], 900)[0] == "not found":
                        clean.add(by)
                    else:
                        red.add(by)
                        print("RED WITHOUT ANY MISTAKE, left out:", by, flush=True)
                    f.write_bytes(raw[: m["a"]] + m["now"].encode() + raw[m["b"]:])
                    if by in red:
                        res, by = attempt(home, [names[t] for t in part] + [x for r in sorted(red) for x in ("--deselect", r)], need * 5 + 90)
                ran += len(part)
                spent += need
                i += size
                size = 40
        f.write_bytes(raw)
        done.put({k: v for k, v in m.items() if k != "tests"} | dict(result=res, by=by, ran=ran, of=len(tests), secs=round(time.time() - t0, 1)))
    shutil.rmtree(home, ignore_errors=True)
    done.put(None)


def run(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("map")
    ap.add_argument("out")
    ap.add_argument("share")
    ap.add_argument("--each", type=float, default=2)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--files", default="")
    ap.add_argument("--procs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--most", type=float, default=400)
    ap.add_argument("--first", type=int, default=0)
    a = ap.parse_args(argv)
    with gzip.open(a.map, "rt", encoding="utf-8") as g:
        cover = json.load(g)
    every = picks(cover, a.each, a.seed, [x for x in a.files.split(",") if x])
    k, n = map(int, a.share.split("/"))
    random.Random(a.seed).shuffle(every)
    mine = every[k - 1:: n]
    mine = mine[: a.first] if a.first else mine
    print(len(every), "mistakes in all,", len(mine), "here", flush=True)
    go(mine, cover, a.procs, a.most, Path(a.out) / f"mistakes-{k}.jsonl")


def go(mine: list[dict], cover: dict, procs: int, most: float, into: Path) -> None:
    into.parent.mkdir(parents=True, exist_ok=True)
    todo, done = mp.Queue(), mp.Queue()
    for m in mine:
        todo.put(m)
    for _ in range(procs):
        todo.put(None)
    ps = [mp.Process(target=worker, args=(i, todo, done, cover, most)) for i in range(procs)]
    [p.start() for p in ps]
    left, count = procs, defaultdict(int)
    with open(into, "w", encoding="utf-8") as fh:
        while left:
            r = done.get()
            if r is None:
                left -= 1
                continue
            count[r["result"]] += 1
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
            if sum(count.values()) % 25 == 0 or r["result"] != "found":
                print(dict(count), r["result"], r["file"], r["line"], r["func"], r["kind"], repr(r["was"][:80]), "->", repr(r["now"][:80]), r["by"], r["secs"], flush=True)
    print("in all", dict(count))


def numbered(src: str) -> list[dict]:
    """`mistakes` with, on each, which one of its kind in its function it is (`k`: so it's found again when the lines have moved)."""
    n: dict = defaultdict(int)
    out = []
    for m in mistakes(src):
        key = (m["func"], m["kind"], m["was"], m["now"])
        out.append(dict(m, k=n[key]))
        n[key] += 1
    return out


def slipped(old: str, into: str, files: list[str]) -> None:
    import subprocess
    rows = [r for f in files for r in map(json.loads, open(f, encoding="utf-8")) if r["result"] in ("not found", "no test runs it", "nothing ran")]
    was: dict = {}
    out, gone = [], 0
    for r in rows:
        f = r["file"]
        if f not in was:
            src = subprocess.run(["git", "show", f"{old}:{f}"], capture_output=True, text=True, encoding="utf-8", cwd=ROOT).stdout
            was[f] = {(m["a"], m["b"], m["now"]): m["k"] for m in numbered(src)}, {(m["func"], m["kind"], m["was"], m["now"], m["k"]) for m in numbered((ROOT / f).read_text(encoding="utf-8"))} if (ROOT / f).exists() else set()
        k = was[f][0].get((r["a"], r["b"], r["now"]))
        key = (r["func"], r["kind"], r["was"], r["now"], k)
        if k is None or key not in was[f][1]:
            gone += 1               # (that piece of code has been changed since: it's tried again with the next picks)
            continue
        out.append(dict(file=f, func=r["func"], kind=r["kind"], was=r["was"], now=r["now"], k=k))
    with gzip.open(into, "wt", encoding="utf-8") as g:
        json.dump(out, g)
    print(len(rows), "slipped through;", len(out), "are in the code as it is now,", gone, "in code changed since")


BATTERY = ("tests/test_clicks.py", "tests/test_deep_finds_2.py", "tests/test_frozen.py", "tests/test_deep_finds.py", "tests/test_stat_by_stat_picks.py", "tests/test_worth_in_runs.py", "tests/test_everybody_twice.py")


def again(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("out")
    ap.add_argument("share")
    ap.add_argument("--procs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--tests", default=",".join(BATTERY))
    ap.add_argument("--first", type=int, default=0)
    a = ap.parse_args(argv)
    with gzip.open(a.file, "rt", encoding="utf-8") as g:
        want = json.load(g)
    here: dict = {}
    every = []
    tests = [x for x in a.tests.split(",") if x]
    for w in want:
        f = w["file"]
        if f not in here:
            here[f] = {(m["func"], m["kind"], m["was"], m["now"], m["k"]): m for m in numbered((ROOT / f).read_text(encoding="utf-8"))}
        m = here[f].get((w["func"], w["kind"], w["was"], w["now"], w["k"]))
        if m:
            every.append(dict(file=f, tests=list(range(len(tests))), **m))
    k, n = map(int, a.share.split("/"))
    random.Random(1).shuffle(every)
    mine = every[k - 1:: n]
    mine = mine[: a.first] if a.first else mine
    print(len(every), "to try again,", len(mine), "here", flush=True)
    go(mine, dict(tests=tests, took=[60 + i for i in range(len(tests))]), a.procs, 3000, Path(a.out) / f"mistakes-{k}.jsonl")


def show(files: list[str]) -> None:
    rows = [json.loads(x) for f in files for x in open(f, encoding="utf-8")]
    n = defaultdict(int)
    for r in rows:
        n[r["result"]] += 1
    print(dict(n))
    by = defaultdict(list)
    for r in rows:
        if r["result"] != "found":
            by[(r["file"], r["func"])].append(r)
    for (f, func), rs in sorted(by.items()):
        print(f"\n{f} · {func}")
        for r in sorted(rs, key=lambda r: r["line"]):
            print(f"  {r['line']} {r['kind']}: {r['was'][:150]!r} -> {r['now'][:150]!r}  ({r['result']}, {r['ran']} of {r['of']})")


if __name__ == "__main__":
    if sys.argv[1] == "slipped":
        slipped(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        dict(run=run, again=again).get(sys.argv[1], show)(sys.argv[2:])

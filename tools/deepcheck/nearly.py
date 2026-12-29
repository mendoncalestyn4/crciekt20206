"""Check 16 (and 3): the rules that hold between a tile's own figures nearly always, and the places where they don't.

    python tools/deepcheck/nearly.py ANSWERS... [--from=0.9] [--least=40] [--each=3]

ANSWERS: files or folders of harvest.py (a line {"url", "got"} for each address). Every little group of figures (a row, a tile, a cell) is put with the others of its kind. Nobody tells it what goes
with what: it tries every three figures of a kind (is one the difference, the sum, the share or the "% above" of the other two?), every two (is one never more than the other?) and every word beside two
figures ("up", "ahead", "won") with which of the two is more. A rule true in 90 to 99.99% of a kind is nearly surely meant to hold always, so the rows that break it are shown with their address. Found
that way on 30 December: a job "as usual" beside "12 runs a match worse" (two different usuals)."""

from __future__ import annotations

import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from itertools import combinations, permutations
from pathlib import Path

import numpy as np

SKIP = re.compile(r"^(id|x|y|w|h|cx|cy|px|top|left|width|height|seed|step|ver|date|when|url|match_id|index|no|row|col)$|_id$|date|url|colou?r", re.I)
CAP = 6000


def gather(files: list[Path]) -> dict:
    """{kind: [(url, {figures}, {words})]}"""
    kinds: dict = defaultdict(list)
    seen: set = set()

    def walk(o, at: str, url: str) -> None:
        if isinstance(o, dict):
            if "cols" in o and "rows" in o and isinstance(o["rows"], list) and o["rows"] and isinstance(o["rows"][0], list):
                for r in o["rows"]:
                    put(at + "|" + "|".join(map(str, o["cols"])), {str(c): v for c, v in zip(o["cols"], r)}, url)
            else:
                put(at, o, url)
            for k, v in o.items():
                if isinstance(v, (dict, list)):
                    walk(v, f"{at}.{k}" if not re.fullmatch(r"[A-Z0-9].*|.*[ &|].*", str(k)) else f"{at}.*", url)
        elif isinstance(o, list):
            for v in o:
                if isinstance(v, (dict, list)):
                    walk(v, at + "[]", url)

    def num(v):
        if isinstance(v, bool) or v is None:
            return None
        if isinstance(v, (int, float)):
            return float(v)
        if isinstance(v, str) and re.fullmatch(r"[+−-]?[\d,]+(\.\d+)?%?", v):
            return float(v.replace("−", "-").replace(",", "").rstrip("%"))
        return None

    def put(at: str, o: dict, url: str) -> None:
        if len(kinds[at]) >= CAP:
            return
        f = {k: n for k, v in o.items() if not SKIP.search(str(k)) and (n := num(v)) is not None}
        if len(f) < 2:
            return
        w = {k: v for k, v in o.items() if isinstance(v, (str, bool)) and k not in f and len(str(v)) < 30}
        key = (at, tuple(sorted(f.items())), tuple(sorted((k, str(v)) for k, v in w.items())))
        if key not in seen:
            seen.add(key)
            kinds[at].append((url, f, w))

    for p in files:
        with gzip.open(p, "rt", encoding="utf-8") as h:
            for line in h:
                d = json.loads(line)
                url = d["url"]
                path = re.sub(r"/[0-9a-f]{8,}", "/#", url.split("?")[0])
                tab = re.search(r"[?&]tab=([^&]*)", url)
                walk(d["got"], path + (f"#{tab[1]}" if tab else ""), url)
    return kinds


def step(v: np.ndarray) -> np.ndarray:
    """Half the last place a figure is given to (0.5 for 12, 0.05 for 12.3)."""
    out = np.full(len(v), 0.5)
    for d in range(1, 5):
        out[np.abs(v * 10 ** (d - 1) - np.round(v * 10 ** (d - 1))) > 1e-7] = 0.5 / 10**d
    return out


def alike(a: str, b: str, x: np.ndarray, y: np.ndarray, use: np.ndarray, words: bool = False) -> bool:
    """Could the two be the same sort of figure? About as big as each other, and (for "never more than") with a word of their names in common."""
    if not use.any():
        return False
    p, q = float(np.median(np.abs(x[use]))) + 1e-6, float(np.median(np.abs(y[use]))) + 1e-6
    named = lambda s: set(re.split(r"[_\\W]+", s.lower())) - {"", "of", "the"}   # noqa: E731
    return 0.33 <= p / q <= 3 and (not words or bool(named(a) & named(b)))


def broken(rows: list, frm: float, least: int):
    names = [k for k, n in Counter(k for _, f, _ in rows for k in f).items() if n >= least][:26]
    A = {k: np.array([f.get(k, np.nan) for _, f, _ in rows]) for k in names}
    E = {k: step(np.nan_to_num(v)) for k, v in A.items()}
    old = np.seterr(all="ignore")

    def judge(what: str, ok: np.ndarray, use: np.ndarray, telling: np.ndarray):
        n, good = int(use.sum()), int((ok & use).sum())
        if n >= least and good < n and good / n >= frm and int((ok & use & telling).sum()) >= max(least * 0.5, 12):
            yield what, good / n, n, np.flatnonzero(use & ~ok)

    for a, b in combinations(names, 2):
        x, y = A[a], A[b]
        both = ~np.isnan(x) & ~np.isnan(y)
        for p, q, s, t in ((a, b, x, y), (b, a, y, x)):
            if alike(a, b, x, y, both, True) and len(np.unique(s[both])) > 4 and len(np.unique(t[both])) > 4:
                yield from judge(f"{p} ≤ {q}", s <= t + 1e-9, both & ((s != 0) | (t != 0)), s < t)
    for c, a, b in permutations(names, 3):
        x, y, z = A[a], A[b], A[c]
        use = ~np.isnan(x) & ~np.isnan(y) & ~np.isnan(z)
        if use.sum() < least or len(np.unique(z[use])) < 5:
            continue
        ex, ey, ez = E[a], E[b], E[c]
        if a < b:
            yield from judge(f"{c} = {a} + {b}", np.abs(z - x - y) <= ex + ey + ez + 1e-6, use, (x != 0) & (y != 0) & (ex + ey + ez <= 0.1 * np.abs(z)))
        yield from judge(f"{c} = {a} − {b}", np.abs(z - x + y) <= ex + ey + ez + 1e-6, use, (x != 0) & (y != 0) & (ex + ey + ez <= 0.1 * np.abs(z)))
        r = x / np.where(y == 0, np.nan, y)
        slack = np.abs(r) * (ex / np.maximum(np.abs(x), 1e-9) + ey / np.maximum(np.abs(y), 1e-9)) + 1e-9
        sharp = (z != 0) & (slack + ez <= 0.1 * np.abs(z))
        yield from judge(f"{c} = {a} ÷ {b}", np.abs(z - r) <= slack + ez, use & (y != 0), sharp & (r != 1) & (y != 1))
        yield from judge(f"{c} = {a} as % of {b}", np.abs(z - 100 * r) <= 100 * slack + ez, use & (y != 0), (z != 0) & (100 * slack + ez <= 0.1 * np.abs(z)) & (r != 1))
        yield from judge(f"{c} = {a} % above {b}", np.abs(z - 100 * (r - 1)) <= 100 * slack + ez, use & (y != 0), (z != 0) & (100 * slack + ez <= 0.1 * np.abs(z)) & (r != 1))
    for w, n in Counter(k for _, _, d in rows for k in d).items():
        said = [str(d.get(w, "\0")) for _, _, d in rows]
        kinds = {s for s, k in Counter(said).items() if s != "\0"}
        if n < least or not 2 <= len(kinds) <= 5:
            continue
        word = np.array(said)
        for a in names:
            for b in [None, *[q for q in names if q > a]]:
                x, y = A[a], (A[b] if b else np.zeros(len(rows)))
                use = ~np.isnan(x) & ~np.isnan(y) & (word != "\0")
                sign = np.sign(np.where(np.abs(x - y) < 1e-9, 0, x - y))
                if use.sum() < least or len(set(sign[use])) < 2 or b and not alike(a, b, x, y, use):
                    continue
                ok, telling, most = np.zeros(len(rows), dtype=bool), np.zeros(len(rows), dtype=bool), {}
                for g in (-1, 0, 1):
                    here = use & (sign == g)
                    if here.any():
                        top = Counter(word[here]).most_common(1)[0][0]
                        most[g] = top
                        ok |= here & (word == top)
                if len(set(most.values())) < 2:
                    continue
                usual = Counter(word[use]).most_common(1)[0][0]
                telling = word != usual
                yield from judge(f"{w} goes by {a}{f' against {b}' if b else ''}: {({'less': most.get(-1), 'level': most.get(0), 'more': most.get(1)})}", ok, use, telling)
    np.seterr(**old)


def main() -> None:
    opt = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    files = [f for a in sys.argv[1:] if not a.startswith("--") for f in ([Path(a)] if Path(a).is_file() else sorted(Path(a).glob("*.jsonl.gz")))]
    frm, least, each = float(opt.get("from", 0.9)), int(opt.get("least", 40)), int(opt.get("each", 3))
    found = []
    for at, rows in gather(files).items():
        if len(rows) >= least:
            for what, share, n, bad in broken(rows, frm, least):
                found.append((share, at, what, n, [(rows[i][0], {k: v for k, v in rows[i][1].items()}, rows[i][2]) for i in bad[:each]], len(bad)))
    found.sort(key=lambda x: (-x[0], x[1]))
    for share, at, what, n, some, bad in found:
        what = re.sub(r"np\.str_\(('[^']*')\)", r"\1", what)
        print(f"{share * 100:.2f}% of {n:,} · {at[:110]} · {what} · broken by {bad}")
        for url, f, w in some:
            print("     ", json.dumps(f, ensure_ascii=False)[:230], "|", json.dumps(w, ensure_ascii=False)[:120], "|", url[:150])
    print(f"{len(found)} rules nearly true")


if __name__ == "__main__":
    main()

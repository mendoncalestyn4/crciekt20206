"""Check 16: every figure the site shows set beside its own kind, and the strangest looked at one by one.

    python tools/deepcheck/odd.py ANSWERS... [--most=200] [--each=2] [--least=12]

ANSWERS: files or folders of harvest.py (a line {"url", "got"} for each address). Every number in them, bare or inside words, is put with the others of its kind: the same place in the same sort of
answer, the same column of the same table, or the same sentence with other numbers in it. How far each is from the middle of its kind is measured in that kind's own usual ups and downs (the middle half;
big things on a scale of times, so 1,383 beside 40s and 300s counts as much as 2 beside 30s), and the furthest are listed, no more than --each of one kind: how far, the kind, the figure, the usual of
its kind, what stands beside it and the address."""

from __future__ import annotations

import gzip
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

NUM = re.compile(r"(?<![\w.])[−-]?\d[\d,]*(?:\.\d+)?")
SKIP = re.compile(r"(date|time|year|season|url|to$|^id$|_id$|href|colour|color|seed|stamp|ver|px|width|height|^x\d?$|^y\d?$|start|end|match$|key|took|ms$|month|day$|last$|first$)", re.I)


def number(s: str) -> float:
    return float(s.replace("−", "-").replace(",", ""))


class Kinds:
    def __init__(self):
        self.of: dict = defaultdict(list)
        self.seen: set = set()

    def add(self, kind: str, v: float, beside: str, url: str) -> None:
        k = (kind, round(v, 4), beside[:60])
        if k in self.seen or math.isnan(v) or math.isinf(v):
            return
        self.seen.add(k)
        self.of[kind].append((v, beside[:160], url))

    def words(self, path: str, s: str, url: str, beside: str = "") -> None:
        got = NUM.findall(s)
        if not got or len(s) > 400:
            return
        like = NUM.sub("#", s)
        like = re.sub(r"\b[A-Z][\w'’.-]*(?: (?:[A-Z][\w'’.-]*|&|of|and|the|v|de|van|der))*", "@", like)          # (names out of the way: the same sentence about somebody else)
        for i, x in enumerate(got):
            self.add(f"{path} «{like[:90]}» no. {i + 1}", number(x), s if len(got) > 1 or len(s) > 12 else f"{beside} {s}".strip(), url)

    def table(self, x: dict, path: str, url: str) -> None:
        cols = x["cols"]
        for r in x["rows"]:
            row = " · ".join(f"{c} {v}" for c, v in zip(cols, r) if v not in (None, "", "–"))
            for c, v in zip(cols, r):
                name = c if isinstance(c, str) else str(c)
                if SKIP.search(name.lower()):
                    continue
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    self.add(f"{path} | {name}", float(v), row, url)
                elif isinstance(v, str) and NUM.fullmatch(v.strip().rstrip("%*")):
                    self.add(f"{path} | {name}", number(v.strip().rstrip("%*")), row, url)
                elif isinstance(v, str):
                    self.words(f"{path} | {name}", v, url, row)

    def walk(self, x, path: str, url: str, beside: str = "") -> None:
        if isinstance(x, dict):
            cols, rows = x.get("cols"), x.get("rows")
            if isinstance(cols, list) and isinstance(rows, list) and rows and all(isinstance(r, list) for r in rows):
                self.table(x, path, url)
                for k, v in x.items():
                    if k not in ("cols", "rows", "who_teams", "badges", "num", "hi", "ids", "links", "parts"):
                        self.walk(v, f"{path}.{k}", url)
                return
            said = " · ".join(f"{k} {v}" for k, v in x.items() if isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v))[:160]
            for k, v in x.items():
                if not isinstance(v, (dict, list)) and SKIP.search(str(k)):
                    continue
                self.walk(v, f"{path}.{k if not re.search(r'[A-Z ]|^[0-9a-f]{12}$', str(k)) else '*'}", url, said)
        elif isinstance(x, list):
            for v in x:
                self.walk(v, path + "[]", url, beside)
        elif isinstance(x, bool) or x is None:
            pass
        elif isinstance(x, (int, float)):
            self.add(path, float(x), beside, url)
        elif isinstance(x, str):
            self.words(path, x, url, beside)


def at(v: list[float], q: float) -> float:
    return v[min(len(v) - 1, max(0, round(q * (len(v) - 1))))]


def strangest(k: Kinds, least: int, each: int) -> list[tuple]:
    out = []
    for kind, all_ in k.of.items():
        if len(all_) < least:
            continue
        v = sorted(x for x, _, _ in all_)
        big = v[0] >= 0 and at(v, 0.9) > 8 * max(1.0, at(v, 0.1))
        f = (lambda x: math.log1p(max(0.0, x))) if big else (lambda x: x)
        w = [f(x) for x in v]
        mid, half = at(w, 0.5), at(w, 0.75) - at(w, 0.25)
        if not half and len(set(w)) < 4:             # (0 and 1: how many of each says nothing)
            continue
        wide = max(half / 1.35, 0.05 * abs(mid), (at(w, 0.98) - at(w, 0.02)) / 6, 0.05)
        far = sorted(((abs(f(x) - mid) / wide, x, said, url) for x, said, url in all_), key=lambda z: -z[0])
        out += [(d, kind, x, f"{at(v, 0.1):g} to {at(v, 0.9):g}, of {len(v)}", said, url) for d, x, said, url in far[:each] if d > 4]
    return sorted(out, key=lambda z: -z[0])


def lines(paths: list[str]):
    for p in map(Path, paths):
        for f in sorted(p.rglob("*.jsonl.gz")) if p.is_dir() else [p]:
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                yield from fh


def main() -> None:
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    k, n = Kinds(), 0
    for line in lines([x for x in sys.argv[1:] if not x.startswith("--")]):
        r = json.loads(line)
        if r.get("status", 200) != 200 or not isinstance(r.get("got"), (dict, list)):
            continue
        n += 1
        path, tab = r["url"].split("?")[0], re.search(r"[?&](?:tab|view)=([^&]+)", r["url"])
        k.walk(r["got"], re.sub(r"^/api/(match|player)/.*", r"/api/\1/*", path) + (f"#{tab[1]}" if tab else ""), r["url"])
    got = strangest(k, int(a.get("least", 12)), int(a.get("each", 2)))
    for d, kind, x, usual, said, url in got[: int(a.get("most", 200))]:
        print(f"{d:.0f}x | {kind[:150]} | {x:g} | usually {usual} | {said} | {url[:110]}")
    print(f"{n} answers, {sum(map(len, k.of.values())):,} figures of {len(k.of):,} kinds, {len(got)} more than four times as far out as usual")


if __name__ == "__main__":
    main()

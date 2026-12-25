"""told.py: does what a page says in words agree with the numbers it shows? Every number in a sentence of an answer is looked for among the answer's own figures (its tables, its charts' points; not its other
sentences). A sentence that nearly always takes its numbers from the page and once doesn't is the odd one out: that one is listed, with the answer it stood in. (Numbers worked out for the sentence alone,
a gap or a share said nowhere else, are missing always or often: those say nothing and are left out.)

    python tools/deepcheck/clicks.py --made=A-B --n=N --told --procs=3 OUT          the random clicks' answers, their sentences noted (OUT/told*.json)
    python tools/deepcheck/told.py OUT... [--least=20] [--rate=0.9]                 the odd ones out, over all of them"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlparse

NUM = re.compile(r"(?<![\w.,:/])\d[\d,]*(?:\.\d+)?(?![\w:/]|[.,]\d)")
DULL = {"id", "ids", "link", "links", "href", "url", "colour", "color", "print", "version", "logo", "icon", "csv", "note", "is_", "for_", "how", "path", "caption", "title", "notes", "menu", "choices", "options", "help"}
DAY = re.compile(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*(?: \d{2,4})?|\b(?:19|20)\d\d(?:[–/]\d\d)?\b|\d+(?:st|nd|rd|th)\b|\bT20\w*|\bnos?\. \d+|\d+\+|under \d+|over \d+|top \d+|last \d+|first \d+")


def parts(got) -> tuple[list, set]:
    """([(place, sentence)], every figure as it could be written) of an answer."""
    said, there = [], set()

    def add(v: float):
        a = abs(v)
        for d in (0, 1, 2):
            there.add(f"{a:.{d}f}")
            there.add(f"{int(a * 10 ** d + 0.5) / 10 ** d:.{d}f}")
        if a <= 1:
            for d in (0, 1):
                there.add(f"{100 * a:.{d}f}")

    def walk(x, at):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in DULL:
                    walk(v, f"{at}.{k}")
        elif isinstance(x, list):
            if len(x) > 1:
                add(len(x))
            for v in x:
                walk(v, at + "[]")
        elif isinstance(x, bool) or x is None:
            pass
        elif isinstance(x, (int, float)):
            if x == x and abs(x) < 1e12:
                add(x)
        elif isinstance(x, str) and re.search(r"\d", x):
            if len(re.findall(r"[a-z]{2,}", x)) >= 4 and "[][]" not in at:
                said.append((at, x))
            else:
                for n in re.findall(r"\d[\d,]*(?:\.\d+)?", x):
                    add(float(n.replace(",", "")))
    walk(got, "")
    return said, there


class Told:
    def __init__(self):
        self.k: dict = defaultdict(lambda: [0, 0, []])

    def __call__(self, url: str, got) -> None:
        u = urlparse(url)
        tab = parse_qs(u.query).get("tab", [""])[0]
        page = (re.sub(r"/api/match/.*", "/api/match", u.path) + " " + tab).strip()
        said, there = parts(got)
        for at, s in said:
            t = DAY.sub(lambda m: re.sub(r"\d", "·", m[0]), s)
            shape = " ".join(re.findall(r"[a-z]{3,}", re.sub(r"\b[A-Z][\w'’.-]*", "", t)))[:70]
            for i, m in enumerate(NUM.finditer(t)):
                w = m[0].replace(",", "")
                r = self.k[f"{page}|{at}|{shape}|{i}"]
                r[1] += 1
                if w in there or re.sub(r"\.0+$", "", w) in there:
                    r[0] += 1
                elif len(r[2]) < 3:
                    r[2].append([m[0], s[:300], url])

    def save(self, file: Path) -> None:
        file.write_text(json.dumps(self.k, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    a = dict(x[2:].split("=") for x in sys.argv[1:] if x.startswith("--"))
    all_: dict = defaultdict(lambda: [0, 0, []])
    for f in (x for d in sys.argv[1:] if not d.startswith("--") for x in Path(d).rglob("told*.json")):
        for k, (h, n, ex) in json.loads(f.read_text(encoding="utf-8")).items():
            r = all_[k]
            r[0], r[1], r[2] = r[0] + h, r[1] + n, (r[2] + ex)[:3]
    least, rate = int(a.get("least", 20)), float(a.get("rate", 0.9))
    odd = [(k, *v) for k, v in all_.items() if v[1] >= least and rate <= v[0] / v[1] < 1]
    print(f"{len(all_):,} places in sentences, {sum(v[1] for v in all_.values()):,} numbers; {sum(v[0] == v[1] for v in all_.values()):,} always on the page, {len(odd)} nearly always")
    for k, h, n, ex in sorted(odd, key=lambda r: -r[1] / r[2]):
        page, at, _, i = k.split("|")
        print(f"\n{n - h} of {n}  {page} {at} #{i}")
        for w, s, u in ex[:2]:
            print(f"      {w!r} in {s[:230]!r}  {u[:200]}")


if __name__ == "__main__":
    main()

"""unread.py HOME HARVEST [--every=N] [--before] [--kinds=pages,players] [--all]: which figures on the site has nobody counted again? Every answer harvest.py kept is given to the checks (charts.py) in a wrapper that
notes what they look at; a number, or a sentence with a number in it, that no check ever looked at is listed by the page and the place in it it stands. So a new chart without a check of its own
shows up here by itself. (Read isn't the same as compared: `look.eq` compares nearly everything the checks read, and what they only read to find their way, a name or a season, isn't a figure.)"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import charts  # noqa: E402
from charts import CHECKS, Look, every_check  # noqa: E402
from harvest import read as answers  # noqa: E402
from truth import read as read_truth  # noqa: E402

DULL = re.compile(r"(^|/)(id|ids|link|links|date|dates|season|seasons|event|section|key|player|team|opp|url|colour|color|print|version|num|hi|badges|span|order|missing|choices|options|menu|tabs|catalogue|features)(/|$)")


GENERAL = {"every sentence", "a table's averages and rates against its own runs, outs and balls", "every record adds up"}      # (they only set an answer beside itself, or read its words)


def raw_dicts(x, path: str = ""):
    """charts_shapes.dicts, walked without a trace: only what those checks then ask a dictionary for has been looked at."""
    if isinstance(x, dict):
        yield path, x
        for k, v in dict.items(x):
            if isinstance(v, (dict, list)):
                yield from raw_dicts(v, f"{path}/{k}")
    elif isinstance(x, list):
        for v in list.__iter__(x):
            if isinstance(v, (dict, list)):
                yield from raw_dicts(v, path)


class Seen:
    """What has been read of one answer: the places (as paths) of its figures."""

    def __init__(self):
        self.at: set = set()

    def all_of(self, x, path):
        if isinstance(x, dict):
            for k, v in dict.items(x):
                self.all_of(v, f"{path}/{k}")
        elif isinstance(x, list):
            for i, v in enumerate(list.__iter__(x)):
                self.all_of(v, f"{path}/{i}")
        else:
            self.at.add(path)


def wrap(x, path: str, seen: Seen):
    return D(x, path, seen) if isinstance(x, dict) else L(x, path, seen) if isinstance(x, list) else x


class D(dict):
    def __init__(self, x, path, seen):
        super().__init__({k: wrap(v, f"{path}/{k}", seen) for k, v in x.items()})
        self.p, self.s = path, seen

    def _r(self, k, v):
        if not isinstance(v, (dict, list)):
            self.s.at.add(f"{self.p}/{k}")
        return v

    def __getitem__(self, k):
        return self._r(k, super().__getitem__(k))

    def get(self, k, d=None):
        return self._r(k, super().__getitem__(k)) if k in self else d

    def __iter__(self):
        return super().__iter__()

    def items(self):
        return [(k, self._r(k, v)) for k, v in super().items()]

    def values(self):
        return [self._r(k, v) for k, v in super().items()]

    def __eq__(self, o):
        self.s.all_of(self, self.p)
        return super().__eq__(o)

    __hash__ = None


class L(list):
    def __init__(self, x, path, seen):
        super().__init__(wrap(v, f"{path}/{i}", seen) for i, v in enumerate(x))
        self.p, self.s = path, seen

    def _r(self, i, v):
        if not isinstance(v, (dict, list)):
            self.s.at.add(f"{self.p}/{i}")
        return v

    def __getitem__(self, i):
        v = super().__getitem__(i)
        if isinstance(i, slice):
            for j in range(*i.indices(len(self))):
                self._r(j, super().__getitem__(j))
            return v
        return self._r(i % len(self), v)

    def __iter__(self):
        for i, v in enumerate(super().__iter__()):
            yield self._r(i, v)

    def __eq__(self, o):
        self.s.all_of(self, self.p)
        return super().__eq__(o)

    __hash__ = None


def leaves(x, path=""):
    """(the place, the place by name, the value) of every figure: a table's cells by their column."""
    if isinstance(x, dict) and {"us", "them", "ours", "theirs"} <= set(x):
        return                                    # (a match's own line: counted wherever it stands, charts_shapes.py)
    if isinstance(x, dict):
        table = isinstance(x.get("cols"), list) and isinstance(x.get("rows"), list) and x["rows"] and isinstance(x["rows"][0], list)
        for k, v in x.items():
            if table and k == "rows":
                for i, r in enumerate(v):
                    for j, c in enumerate(r):
                        if not isinstance(c, (dict, list)):
                            yield f"{path}/rows/{i}/{j}", re.sub(r"/\d+(?=/|$)", "/*", path) + f"/[{x['cols'][j] if j < len(x['cols']) else j}]", c
            elif not (table and k in ("cols", "parts")):
                yield from leaves(v, f"{path}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from leaves(v, f"{path}/{i}")
    else:
        yield path, re.sub(r"/\d+(?=/|$)", "/*", path), x


def figure(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) or isinstance(v, str) and len(v) < 400 and bool(re.search(r"\d", v))


def main() -> None:
    every_check()
    for mod in [m for n, m in list(sys.modules.items()) if n.startswith("charts") and hasattr(m, "dicts")]:
        mod.dicts = raw_dicts
    home, folder = [x for x in sys.argv[1:] if not x.startswith("--")][:2]
    said = dict(x[2:].split("=") for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    every, kinds = int(said.get("every", 1)), said.get("kinds", "pages,players,matches,teams,comps,close").split(",")
    t = read_truth(home)
    there, unread, like, pages = defaultdict(Counter), defaultdict(Counter), {}, Counter()
    for kind in kinds:
        if not (Path(folder) / f"{kind}.jsonl.gz").is_file():
            continue
        for n, (url, status, got) in enumerate(answers(folder, kind)):
            if n % every != int(said.get('from', 0)) or status != 200 or not isinstance(got, dict):
                continue
            look = Look(t, url, Counter(), [], "")
            page = f"{look.path if not look.path.startswith('/api/match/') else '/api/match'} {look.q.get('tab', '')}".strip()
            seen = Seen()
            w = wrap(got, "", seen)
            for name, (_, where, fn) in CHECKS.items():
                if name not in GENERAL and look.path.startswith((where or "").split("?")[0]):
                    try:
                        fn(charts.looking(t, url, got, Counter(), [], name), w)
                    except Exception:      # noqa: BLE001  (charts.py says which couldn't look)
                        pass
            pages[page] += 1
            for at, name, v in leaves(got):
                if figure(v) and not DULL.search(name):
                    there[page][name] += 1
                    if at not in seen.at:
                        unread[page][name] += 1
                        like.setdefault((page, name), (v, url))
    tot, left = sum(sum(c.values()) for c in there.values()), sum(sum(c.values()) for c in unread.values())
    print(f"{tot:,} figures on {sum(pages.values()):,} pages, {left:,} nobody looked at ({left / max(tot, 1) * 100:.0f}%)")
    for page in sorted(unread, key=lambda p: -sum(unread[p].values())):
        rows = [(n, c, there[page][n]) for n, c in unread[page].items() if "--all" in sys.argv or c > 0.5 * there[page][n]]
        if not rows:
            continue
        print(f"\n== {page} ({pages[page]} pages): {sum(unread[page].values()):,} of {sum(there[page].values()):,} not looked at")
        for n, c, k in sorted(rows, key=lambda r: -r[1])[:int(said.get("rows", 60))]:
            v, _u = like[page, n]
            print(f"    {c:>7,} of {k:>7,}  {n}  like {str(v)[:110]!r}")


if __name__ == "__main__":
    sys.modules["charts"] = charts
    main()

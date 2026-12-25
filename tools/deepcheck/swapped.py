"""Check 14, the sides swapped: team against team asked both ways round must be its own mirror (the preview is yours against theirs: it isn't one).

    python tools/deepcheck/swapped.py HOME [--pairs=20] [--seed=1]

Every figure of one answer must be in the other (a record turned round, a gap with the other sign, a share as what's left of a hundred): what is in only one of them is listed by where it stands."""

from __future__ import annotations

import collections
import json
import os
import random
import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parents[2] / "tests")]
os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
os.environ["STATS_PACK_LOUD"] = "1"
PROSE = {"note", "tell", "is_", "best", "for_", "best_label", "why", "caption", "tip", "text", "intro", "words", "report", "line", "lines", "facts", "headline", "said", "title", "best_id", "shows"}


def leaves(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in PROSE:
                yield from leaves(v, f"{path}/{k}")
    elif isinstance(x, list):
        for v in x:
            yield from leaves(v, path + "/*")
    elif x is not None and x != "" and not isinstance(x, bool):
        yield path, x


def even(v) -> str:
    """A value said the same whichever side is asked about."""
    if isinstance(v, (int, float)):
        return f"{abs(round(float(v), 3)):g}"
    s = str(v).replace("−", "-").replace("+", "").replace("▲", "").replace("▼", "").strip()
    m = re.fullmatch(r"(\d+)–(\d+)((?:–\d+)?)", s)
    if m:
        return "–".join(sorted((m[1], m[2]))) + m[3]
    return s[1:] if re.fullmatch(r"-[\d.,]+%?", s) else s


TURN = {"a": "b", "b": "a", "at": "bt", "bt": "at", "a_better": "b_better", "b_better": "a_better", "a_home": "b_home", "b_home": "a_home"}


def turned(x, path=""):
    """The answer as it would be with the two sides the other way round: what's on the left goes to the right, name against name turned about, and what stands under a side's own name
    put in one order."""
    if isinstance(x, dict):
        return {TURN.get(k, k): turned(v, f"{path}/{k}") for k, v in x.items() if k not in PROSE}
    if isinstance(x, list):
        out = [turned(v, path + "/*") for v in x]
        return out[::-1] if len(out) == 2 and re.search(r"/duels/(bat|ball)/\*$|/duels/score_(bat|ball)$", path) else out
    return x


def plain(x, path=""):
    """Without the words, and with the lists that go side by side in the order of the sides' names."""
    if isinstance(x, dict):
        return {k: plain(v, f"{path}/{k}") for k, v in x.items() if k not in PROSE and k not in ("best_id",)}
    if isinstance(x, list):
        out = [plain(v, path + "/*") for v in x]
        key = (lambda v: (v.get("kind", ""), v["team"], v.get("player", ""))) if out and isinstance(out[0], dict) and "team" in out[0] else (lambda v: v["label"]) if path.endswith("/tape/rows") else None
        return sorted(out, key=key) if key else out
    return x


def differ(a, b, path="") -> list:
    if isinstance(a, dict) and isinstance(b, dict):
        return [q for k in sorted(set(a) | set(b)) for q in (differ(a[k], b[k], f"{path}/{k}") if k in a and k in b else [(f"{path}/{k}", a.get(k), b.get(k))])]
    if isinstance(a, list) and isinstance(b, list):
        return [(path, f"{len(a)} long", f"{len(b)} long")] if len(a) != len(b) else [q for i, (x, y) in enumerate(zip(a, b)) for q in differ(x, y, f"{path}/{i}")]
    same = a == b or isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) < 1e-6
    return [] if same else [(path, a, b)]


def only_in(a, b) -> list:
    x, y = collections.Counter(), collections.Counter()
    at: dict = {}
    for c, z in ((x, a), (y, b)):
        for p, v in leaves(z):
            c[even(v)] += 1
            at.setdefault((id(c), even(v)), p)
    return [(at[id(x), v], v, n) for v, n in (x - y).items()] + [(at[id(y), v], v, -n) for v, n in (y - x).items()]


def main() -> None:
    from clicks import site_of
    a = dict(x[2:].split("=", 1) for x in sys.argv[2:] if x.startswith("--"))
    rnd = random.Random(int(a.get("seed", 1)))
    app, live = site_of(sys.argv[1])
    kinds: collections.Counter = collections.Counter()
    first: dict = {}
    n = 0
    try:
        c = app.state.site.career()
        m = c.matches
        pairs = sorted({(tuple(sorted((r.home, r.away))), r.section) for r in m.itertuples()})
        rnd.shuffle(pairs)

        def ask(u):
            return live.json(u)
        for (p, q), sec in pairs[: int(a.get("pairs", 20))]:
            s = sec                                 # (Live.json writes the address out itself)
            for u in ("/api/teamvteam?section={s}&a={a}&b={b}", "/api/teamvteam?section={s}&a={a}&b={b}&which=any"):
                one, two = (ask(u.format(s=s, a=x, b=y)) for x, y in ((p, q), (q, p)))
                n += 1
                a1, b1 = plain(one["page"].get("body") or {}), plain(turned(two["page"].get("body") or {}))
                for where, v, w in differ(a1, b1):
                    key = ("the other way round", re.sub(r"\d+", "#", where))
                    kinds[key] += 1
                    first.setdefault(key, (v, w, f"{p} v {q}, {sec}"))
                for where, v, k in only_in(one["page"].get("body"), two["page"].get("body")):
                    key = (u.split("?")[0] + (u.split("tab=")[1] if "tab=" in u else ""), re.sub(r"\d+", "#", where))
                    kinds[key] += 1
                    first.setdefault(key, (v, k, f"{p} v {q}, {sec}"))
            # the predicted result: your chance at home is theirs away, the draw the same
            one, two = (((ask(f"/api/preview?section={s}&mine={x}&opp={y}&tab=Head to head").get("head") or {}).get("predicted") or {}) for x, y in ((p, q), (q, p)))
            for here, there in (("Home", "Away"), ("Away", "Home"), ("Neutral", "Neutral")):
                x, y = ([float(v) for v in re.findall(r"(\d+(?:\.\d+)?)%", (z.get(k) or {}).get("line", ""))] for z, k in ((one, here), (two, there)))
                n += bool(x)
                if len(x) != len(y) or any(abs(v - w) > 1.01 for v, w in zip(x, y[::-1])):
                    key = ("the predicted result", here)
                    kinds[key] += 1
                    first.setdefault(key, (x, y, f"{p} v {q}, {sec}"))
    finally:
        live.stop()
    print(f"{n} pages asked both ways round; {len(kinds)} places with a figure in one only")
    for k, c_ in kinds.most_common(70):
        print(f"  {c_:4d} {k[0]} {k[1]}  e.g. {first[k]}")


if __name__ == "__main__":
    main()

"""Check 56: is every answer on Windows, with the owner's Python, the one given here?

    python tools/deepcheck/onwindows.py ask OUT --made=A-B [--part=K/N] [--years=1] [--scale=0.4] [--what=pages,players,matches,teams,comps,close]
    python tools/deepcheck/onwindows.py compare OUT_HERE OUT_THERE
    python tools/deepcheck/onwindows.py show OUT --made=N ADDRESS ...

ask: on a made-up career (the same cards on any computer: makecareer.py goes by its number), every page there is; of each answer a short print of every piece of it (OUT/seed-N.json.gz).
compare: the same careers asked on two kinds of computer: every piece whose print differs, each kind once with how many addresses have it. show: those answers whole, to lay them side by side."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("FIXED_REPO") or HERE.parents[1])
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "tools"), str(ROOT / "tests")]
WHAT = "pages,players,matches,teams,comps,close"


def said(v):
    """An answer as it's read: a figure to nine places (the last bits of a sum differ from one processor to another, and nobody sees them)."""
    if isinstance(v, float):
        return round(v, 9) + 0.0
    if isinstance(v, dict):
        return {k: said(x) for k, x in v.items()}
    return [said(x) for x in v] if isinstance(v, list) else v


def prints(got, at: str = "", deep: int = 3) -> dict[str, str]:
    """{where in the answer: a short print of what's there}, three steps deep."""
    if isinstance(got, dict) and deep and got:
        return {k: p for key, v in got.items() for k, p in prints(v, f"{at}.{key}", deep - 1).items()}
    return {at: hashlib.sha1(json.dumps(said(got), ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:10]}


def options(args: list[str]) -> tuple[list[str], dict]:
    return [a for a in args if not a.startswith("--")], dict(a[2:].split("=", 1) for a in args if a.startswith("--") and "=" in a)


def seeds(o: dict) -> list[int]:
    a, _, b = o["made"].partition("-")
    k, n = (int(x) for x in o.get("part", "1/1").split("/"))
    return [s for s in range(int(a), int(b or a) + 1) if s % n == k - 1]


def a_career(seed: int, o: dict):
    import counted
    from ccstats.local import CareerStore
    work = Path(o.get("work", "w"))
    counted.made(work, seed, int(o.get("years", 1)), float(o.get("scale", 0.4)))
    return CareerStore(work / f"seed-{seed}" / "home"), work / f"seed-{seed}"


def ask(out: Path, o: dict) -> int:
    import counted
    out.mkdir(parents=True, exist_ok=True)
    for seed in seeds(o):
        store, folder = a_career(seed, o)
        kept, failed = {}, 0
        for _, u, status, got in counted.everything(store, o.get("what", WHAT).split(",")):
            failed += status != 200
            kept[u] = prints(got) if status == 200 else {"": f"{status}"}
        with gzip.open(out / f"seed-{seed}.json.gz", "wt", encoding="utf-8") as f:
            json.dump(kept, f)
        print(f"seed {seed}: {len(kept):,} answers kept, {failed} refused", flush=True)
        shutil.rmtree(folder, ignore_errors=True)
    return 0


def compare(here: Path, there: Path) -> int:
    kinds, n = defaultdict(list), 0
    a, b = ({f.name: f for f in p.rglob("seed-*.json.gz")} for p in (here, there))
    for name in sorted(set(a) | set(b)):
        if name not in a or name not in b:
            print(f"only on one side: {name}")
            continue
        x, y = (json.loads(gzip.open(p[name], "rt", encoding="utf-8").read()) for p in (a, b))
        for u in sorted(set(x) | set(y)):
            n += 1
            p, q = x.get(u), y.get(u)
            if p is None or q is None:
                kinds[u.split("?")[0], "asked on one side only"].append((name, u))
                continue
            for k in sorted(set(p) | set(q)):
                if p.get(k) != q.get(k):
                    kinds[u.split("?")[0].split("/match/")[0], re.sub(r"\d+", "N", k)].append((name, u))
    for (page, at), got in sorted(kinds.items(), key=lambda x: -len(x[1])):
        print(f"{len(got):6} | {page} {at} | {got[0][0]} {got[0][1]}")
    print(f"{n:,} answers compared, {len(kinds)} kinds differ")
    return 1 if kinds or not n else 0


def show(out: Path, o: dict, urls: list[str]) -> int:
    from server.app import create_app
    from serverkit import Live

    import counted
    out.mkdir(parents=True, exist_ok=True)
    store, _ = a_career(int(o["made"]), o)
    live = Live(create_app(store, web=ROOT / "web" / "dist", watch_every=0))
    try:
        for i, u in enumerate(urls):
            (out / f"answer-{i}.json").write_text(json.dumps(counted.ask(live.port, u)[1], ensure_ascii=False), encoding="utf-8")
    finally:
        live.stop()
    return 0


def main() -> int:
    names, o = options(sys.argv[2:])
    if sys.argv[1] == "ask":
        return ask(Path(names[0]), o)
    return compare(Path(names[0]), Path(names[1])) if sys.argv[1] == "compare" else show(Path(names[0]), o, names[1:])


if __name__ == "__main__":
    sys.exit(main())

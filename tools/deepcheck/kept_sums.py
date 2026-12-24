"""kept_sums.py HOME CARDS [k/n]: whether every sum kept from before new matches is what it is when it's worked out again with them in (24 December).

A sum made of some matches only (one competition's season, say) is kept under exactly those matches (ccstats/keep.py: by_matches, by_groups), and used again after new ones come in elsewhere.
If it also goes by something else, a usual worked out from the whole competition for one, it's out of date from then on, by a little, and nothing shows it. (Found by a real batch of cards: the
match impact of a past season was kept that way while the competition's usual pace moved on: 144 where it should have said 145.)

HOME: a careers' home where everything was ready before some matches came (its `kept` is copied, never changed). CARDS: another home, whose career has those matches too. Every page of the
site is worked out for it with the kept sums there; each one that's used again is worked out afresh as well, once, and set beside it. k/n: only every n-th step, from the k-th (0 first), so
several can go side by side. Pass: nothing printed under "not the same"."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@contextlib.contextmanager
def watched(were: set, told: list, seen: Counter):
    """While this is on, each sum kept under one of these names (`were`: those from before) that's used is worked out again too, once, and what isn't the same is told: (kind, what else is in
    its name, where they differ). `seen` counts the ones looked at, by kind."""
    from ccstats import keep as KEEP
    from server.quickcheck import first_difference
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from batches import plain
    text = lambda x: json.dumps([plain(x), plain(getattr(x, "attrs", {}))], sort_keys=True)   # noqa: E731
    by_matches, by_groups, looked = KEEP.by_matches, KEEP.by_groups, set()

    def beside(kind, extra, key, value, make) -> None:
        if key in looked or key not in were:
            return
        looked.add(key)
        seen[kind] += 1
        kept, fresh = text(value), text(make())
        if kept != fresh:
            told.append((kind, repr(extra)[:160], first_difference(kept, fresh).replace("(quick)", "(kept)").replace("(full redo)", "(worked out again)")[:400]))

    def matches(career, kind, ids, make, code, extra=()):
        value = by_matches(career, kind, ids, make, code, extra)
        if all(hasattr(career, x) for x in ("matches", "batting")):
            beside(kind, extra, KEEP.part_key(career, kind, ids, code, extra), value, make)
        return value

    def groups(career, kind, groups_, make, code, extra=None, want=None):
        out = by_groups(career, kind, groups_, make, code, extra, want)
        for g in groups_ if want is None else [want]:
            more = (extra or {}).get(g, ())
            beside(kind, (g, more), KEEP.part_key(career, kind, groups_[g], tuple(code), more), out if want is not None else out[g], lambda g=g: make([g])[g])
        return out
    swapped = []
    for mod in list(sys.modules.values()):
        if getattr(mod, "__name__", "").split(".")[0] in ("ccstats", "server"):
            for name, old, new in (("by_matches", by_matches, matches), ("by_groups", by_groups, groups)):
                if getattr(mod, name, None) is old:
                    setattr(mod, name, new)
                    swapped.append((mod, name, old))
    try:
        yield
    finally:
        for mod, name, old in swapped:
            setattr(mod, name, old)


def main() -> None:
    sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
    os.environ["STATS_PACK_HELPERS"] = "0"
    before, cards = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    k, n = map(int, (sys.argv[3] if len(sys.argv) > 3 else "0/1").split("/"))
    from ccstats import keep as KEEP
    from ccstats.local import CareerStore
    from server import cache as CA
    from server.app import create_app
    home = Path(tempfile.mkdtemp(prefix="kept_sums_", dir=before.parent))
    try:
        shutil.copytree(cards / "careers", home / "careers")
        for f in ("last.json", "preferences.json"):
            if (cards / f).is_file():
                shutil.copy2(cards / f, home / f)
        (home / "kept").mkdir()
        shutil.copytree(before / "kept" / "parts", home / "kept" / "parts")
        were = {f.stem for f in (home / "kept" / "parts").glob("*.pickle")}
        app = create_app(CareerStore(home), watch_every=0)
        CA.RESTS.clear()                       # (no page is carried over: every one is worked out, from the kept sums)
        c, told, seen, t0 = app.state.site.career(), [], Counter(), time.time()
        steps = app.state.plan(c)[k::n]
        with watched(were, told, seen):
            for i, (kind, x) in enumerate(steps):
                try:
                    app.state.step(c, kind, x)
                except Exception as e:  # noqa: BLE001
                    print("couldn't be worked out:", kind, str(x)[:120], f"{type(e).__name__}: {e}"[:200], flush=True)
                if i % 100 == 99:
                    print(f"{i + 1} of {len(steps)} steps, {time.time() - t0:.0f} s; {sum(seen.values())} kept sums used again, {len(told)} not the same", flush=True)
                for j in [j for j in list((getattr(c, '_kept', None) or {'values': {}})["values"]) if j[0] == "player"]:
                    del c._kept["values"][j]          # (nothing else is made of a player's page)
        print(f"DONE {k}/{n}: {len(steps)} steps, {len(were)} sums from before, {sum(seen.values())} of them used again: {dict(seen.most_common())}")
        print(f"not the same: {len(told)}", {a: sum(x[0] == a for x in told) for a in dict.fromkeys(x[0] for x in told)})
        for x in told[:60]:
            print("  ", " · ".join(x))
    finally:
        KEEP.DIR = None
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()

"""batches.py HOME WORK [FROM-TO]: the career grown the way it really arrived (deep checks 62 and 66).

The scorecards of a played career don't come one at a time: they are saved in batches, after a season or two (28 of them in the owner's career, 170 cards in the middle one, always with
Tests, ODIs and T20Is among them). Here the program runs as it does on a PC, and each batch is put in its folder at once, with the times the game gave the files. When everything is ready
again, every answer it holds (every page, tab and player's page) is set beside the same answer of a program that starts from nothing on the same scorecards. Not one letter may differ: a page
carried over from before the batch, or a sum kept from an earlier one, that should have been worked out again shows here.

After the last batch the odd things: some matches replayed with another ending (the same file, other contents), and some cards taken away.

HOME: a careers' folder (only read). WORK: a folder for the run (it grows to a gigabyte or two; begun again with the same one it carries on after the last batch that was done).
FROM-TO: the first and last batch (0 is the first). What differs is written to WORK/differs.txt, one line each; WORK/done.json says how each batch went."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
GAP = 60             # seconds between two files that make them two batches
REPLAYED, GONE = 6, 6


def leaf(name: str) -> str:
    return name.replace("\\", "/").rsplit("/", 1)[-1]


class Program:
    """The site running on this home, with its helpers, as on a PC."""

    def __init__(self, home: Path):
        from serverkit import Live
        from server.app import create_app
        from ccstats.local import CareerStore
        os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
        os.environ["STATS_PACK_LOUD"] = "1"          # (an error the site would step over stops the check: ccstats/hidden.py)
        self.live = Live(create_app(CareerStore(home), web=ROOT / "web" / "dist", watch_every=1.0))

    def career(self):
        return self.live.app.state.site.career()

    def get(self, path: str):
        with urllib.request.urlopen(self.live.url(path), timeout=900) as r:
            return json.loads(r.read())

    def whole(self, most: float = 3600) -> dict:
        """Waits until every page is ready, everyone else's too."""
        end = time.time() + most
        while time.time() < end:
            x = self.get("/api/warmup?detail=1")
            if x.get("ready") is not None and not x["busy"] and not x["background"]:
                time.sleep(1)
                y = self.get("/api/warmup?detail=1")
                if not y["busy"] and not y["background"]:
                    assert not y["failed"], y["failed"][:3]
                    return y
            time.sleep(0.5)
        raise SystemExit("not ready in time")

    def close(self) -> None:
        self.live.stop()


def store(home: Path, folder: Path, name: str, fixes, settings) -> None:
    """A home with this career in it, read from the cards in the folder, as the program would have it."""
    from ccstats.loader import Career
    from ccstats.local import CareerStore, Watcher, snapshot
    st = CareerStore(home)
    st.root.mkdir(parents=True, exist_ok=True)
    files = sorted(folder.iterdir())
    c = Career.build(name, [(p.name, p.read_bytes()) for p in files], fixes, times={p.name: p.stat().st_mtime for p in files})
    settings.folder = str(folder)
    st.save(c, settings)
    Watcher(st)._write({str(folder): {"snapshot": snapshot(folder), "career": name, "times": True}})


def fresh(home: Path, folder: Path, out: Path, source: Path) -> None:
    """(A program of its own.) The same career from nothing: every answer worked out here, left on disk."""
    from ccstats.local import CareerStore
    shutil.rmtree(home, ignore_errors=True)
    c, s = CareerStore(source).load(_name(source))
    store(home, folder, c.name, c.fixes, s)
    p = Program(home)
    x = p.whole()
    from server import cache as CA
    CA.save(p.career())
    out.write_text(json.dumps(dict(ready=x["ready"], file=str(CA._file(p.career())))), encoding="utf-8")
    p.close()


def _name(home: Path) -> str:
    from ccstats.local import CareerStore
    return max(CareerStore(home).names(), key=lambda n: len(CareerStore(home).load(n)[0].matches))


def plain(x):
    """An answer as lists, words and numbers only, a table with every one of its rows, a set in order: written out, the same answer is always the same text."""
    import numpy as np
    import pandas as pd
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, pd.DataFrame):
        return dict(columns=[str(c) for c in x.columns], index=plain(list(x.index)), rows={str(c): plain(x.iloc[:, i].tolist()) for i, c in enumerate(x.columns)}, attrs=plain(x.attrs))
    if isinstance(x, pd.Series):
        return dict(index=plain(list(x.index)), values=plain(x.tolist()))
    if isinstance(x, (set, frozenset)):
        return sorted(map(str, x))
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    if isinstance(x, np.ndarray):
        return plain(x.tolist())
    if isinstance(x, np.generic):
        return x.item()
    return x if isinstance(x, (str, int, float, bool, type(None))) else str(x)


# (the pages themselves, each of which both must hold: the rest are sums on the way, which a program that carries pages over has no need of)
PAGES = ("player", "myteam", "inbox", "scouting", "match", "stories", "analytics", "competition", "records", "records_ahead", "records_team", "records_timeline", "records_stretches", "statbystat",
         "rank_players", "rank_history", "rank_teams", "rank_great_race", "rank_totals", "hall_ind", "hall_pom", "hall_duos", "hall_ar", "team_tab", "preview_tab", "preview_head", "planner",
         "planner_lab", "tvt", "rivalries", "rivalry", "got ready")


def compare(grown, file: Path, label: str, differs) -> Counter:
    """Every answer of the grown program beside the fresh one's."""
    from ccstats import keep as KEEP
    from server import cache as CA
    from server.quickcheck import first_difference
    same_text = lambda x: json.dumps(plain(x), sort_keys=True)   # noqa: E731
    got = CA._read(file)
    assert got is not None and got["stamp"] == CA._stamp(grown), "not the same career"
    theirs, box, n = got["values"], grown._kept, Counter()
    for k in list(box["values"]):
        if k[0] == "got ready":
            continue
        if k not in theirs:
            n["only in the grown one"] += 1
            continue
        a = box["values"][k]
        if type(a) is CA.Packed and a.data == theirs[k].data:
            n["the same"] += 1
            continue
        a, b = same_text(a.open() if type(a) is CA.Packed else a), same_text(theirs[k].open())
        if a == b:
            n["the same"] += 1
            continue
        n["not the same"] += 1
        carried = "carried over" if k in set(box["carried"]) else "worked out again"
        print(f"{label} · {str(k)[:300]} · {carried} · {first_difference(a, b)[:700].replace('(quick)', '(grown)').replace('(full redo)', '(from nothing)')}", file=differs, flush=True)
    # a page the fresh one has ready and the grown one hasn't: it would be worked out only when it's opened
    for k in (k for k in theirs if k[0] in PAGES and k not in box["values"]):
        n["not ready"] += 1
        print(f"{label} · {str(k)[:300]} · not ready in the grown program", file=differs, flush=True)
    n["only in the fresh one"] = sum(k[0] != "got ready" and k not in box["values"] for k in theirs)
    n["carried over"] = len(box["carried"]) + len(box.get("pages_carried", []))
    n["kept sums"] = len(list((KEEP.DIR / "parts").glob("*.pickle"))) if KEEP.DIR else 0
    return n


def main() -> None:
    if sys.argv[1] == "fresh":
        return fresh(*map(Path, sys.argv[2:6]))
    from ccstats.local import CareerStore
    source, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    name = _name(source)
    c, s = CareerStore(source).load(name)
    m = c.matches.assign(t=[c.times.get(x) for x in c.matches.source]).sort_values("t", kind="stable", na_position="first")
    batch = (m.t.diff().fillna(0) > GAP).cumsum()
    last = int(batch.max())
    a, b = map(int, (sys.argv[3] if len(sys.argv) > 3 else f"0-{last}").split("-"))
    work.mkdir(parents=True, exist_ok=True)
    note = work / "done.json"
    done = json.loads(note.read_text(encoding="utf-8")) if note.is_file() else []
    folder, home = work / "cards" / "Scorecards", work / "grown"
    put = lambda x: ((folder / leaf(x)).write_text(c.texts[x], encoding="utf-8"), os.utime(folder / leaf(x), (c.times[x], c.times[x])) if x in c.times else None)     # noqa: E731
    first = done[-1]["batch"] + 1 if done else a
    if not done:
        shutil.rmtree(folder.parent, ignore_errors=True)
        shutil.rmtree(home, ignore_errors=True)
        folder.mkdir(parents=True)
        for x in m.source[batch < a]:
            put(x)
        store(home, folder, name, c.fixes, s)
    p, differs = Program(home), open(work / "differs.txt", "a", encoding="utf-8")
    p.whole() if len(p.career().matches) else None

    def look(label, number, change, new: int) -> None:
        """The change made in the folder, taken in by the grown program; then every answer beside a fresh one's."""
        t0, was = time.time(), p.career()
        change()
        while p.career() is was:
            time.sleep(0.1)
        time.sleep(2)
        while (w := p.get("/api/warmup"))["total"] == 0 and time.time() - t0 < 60 and not w["busy"]:
            time.sleep(0.2)
        x = p.whole()
        grown = p.career()
        took = time.time() - t0
        out = work / "fresh.json"
        out.unlink(missing_ok=True)
        subprocess.run([sys.executable, __file__, "fresh", str(work / "fresh"), str(folder), str(out), str(source)], check=True)
        got = json.loads(out.read_text(encoding="utf-8"))
        n = compare(grown, Path(got["file"]), label, differs)
        done.append(dict(batch=number, label=label, new=new, matches=len(grown.matches), grown_ready=x["ready"], grown_all=round(took), fresh_ready=got["ready"], **n))
        note.write_text(json.dumps(done, indent=0), encoding="utf-8")
        print(json.dumps(done[-1]), flush=True)
    for k in range(first, b + 1):
        new = list(m.source[batch == k])
        look(f"batch {k} ({len(new)} cards)", k, lambda new=new: [put(x) for x in new], len(new))
    if b == last and not any(d["batch"] == last + 1 for d in done):
        # some of the last matches replayed: the file keeps its name and gets the contents of an earlier match of the same two sides, with its own date
        late = m[batch == last]
        pick = late.iloc[:: max(1, len(late) // REPLAYED)].source.tolist()[:REPLAYED]

        def replay():
            import re
            now = time.time()
            for i, x in enumerate(pick):
                row = m[m.source == x].iloc[0]
                other = m[(m.section == row.section) & (m.source != x) & (batch < last)].source
                if not len(other):
                    continue
                text, own = c.texts[other.iloc[-1 - i]], c.texts[x]
                day = re.search(r"\d{1,2}(?:st|nd|rd|th)? \w+ \d{4}", own)
                old = re.search(r"\d{1,2}(?:st|nd|rd|th)? \w+ \d{4}", text)
                f = folder / leaf(x)
                f.write_text(text.replace(old[0], day[0]) if day and old else text, encoding="utf-8")
                os.utime(f, (now + i, now + i))
        look(f"{len(pick)} matches replayed with another ending", last + 1, replay, len(pick))
    if b == last and not any(d["batch"] == last + 2 for d in done):
        away = m.source[batch < last].iloc[:: max(1, len(m) // GONE)].tolist()[:GONE]
        look(f"{len(away)} cards taken away", last + 2, lambda: [(folder / leaf(x)).unlink() for x in away], -len(away))
    p.close()


if __name__ == "__main__":
    main()

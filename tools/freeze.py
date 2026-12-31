"""The frozen copy of every number (stage 5, kept for good): every page's answer from the server, for a test career, kept
in tests/frozen/. tests/test_frozen.py asks the server the same questions on every test run and any number that moves
fails, unless the change is meant: then this is run again and the reason written in tests/frozen/CHANGES.md.

    python tools/freeze.py urls      # open every page of the browser tests and note which answers they ask for
    python tools/freeze.py urls new  # (when a page is added) the same for the pages added since
    python tools/freeze.py moved     # what isn't as it was frozen, put together by the page and the figure (looked at before saving)
    python tools/freeze.py save "why the numbers changed"    # keep a new frozen copy, with the reason
    python tools/freeze.py save-long "why"                   # the same for the 20-season career (the weekly check)
    python tools/freeze.py save-wide "why"                   # the same for three odd made-up careers (WIDE), a mark of each part of 700 answers
    python tools/freeze.py wide-moved OLD-COMMIT             # what moved there, in full: the same answers asked of that commit's code and of this

The careers: "fixtures" (the test scorecards, played as India, as the browser tests have it; every test run) and
"long" (the 20-season made-up career, tests/longcareer.py; the weekly run)."""

from __future__ import annotations

import atexit
import gzip
import json
import re
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
FROZEN = ROOT / "tests" / "frozen"
URLS = FROZEN / "urls.json"
PAGES_ASKED = FROZEN / "pages.json"          # the pages that were open when the addresses were noted
# answers that are about the moment, not the numbers: never frozen
VOLATILE = {"version", "built", "took", "seconds", "updated", "mtime", "saved", "when_saved", "checked_at", "now", "today_is",
            "elapsed", "ms", "age", "token", "folder", "path", "home", "file_time", "started", "last_check", "next_check",
            "backups", "size", "bytes"}
SKIP = ("/api/events", "/api/health", "/api/problems", "/api/warmup", "/api/program", "/api/settings", "/api/careers",
        "/api/backups", "/api/logo")


def _folder(prefix: str) -> Path:
    """A folder for this run, gone when it ends (the made-up careers left half a gigabyte each behind: 24 December)."""
    d = Path(tempfile.mkdtemp(prefix=prefix))
    atexit.register(shutil.rmtree, d, ignore_errors=True)
    return d


def site():
    """The fixture career as the browser tests have it: every test scorecard but the two played last, as India."""
    from server.app import create_app
    from serverkit import FIXTURES, LATEST, Live, make_pc
    tmp = _folder("freeze-")
    store, _, _ = make_pc(tmp, team="India", files=[f for f in FIXTURES if f not in LATEST])
    store.save_preference("tour_done", True)
    return Live(create_app(store, web=ROOT / "web" / "dist", watch_every=0))


def long_site(folder_files: list[Path]):
    """The 20-season made-up career (tests/longcareer.py) served the same way."""
    from server.app import create_app
    from serverkit import Live, make_pc
    tmp = _folder("freeze-long-")
    store, _, _ = make_pc(tmp, team="India", files=folder_files)
    store.save_preference("tour_done", True)
    return Live(create_app(store, web=ROOT / "web" / "dist", watch_every=0))


def long_urls() -> list[str]:
    """The answers that mean something on the made-up career (no test-career player, team or match named)."""
    return [u for u in json.loads(URLS.read_text(encoding="utf-8")) if "name=" not in u and "team=" not in u and "/api/match/" not in u]


def long_files() -> list[Path]:
    import longcareer as LC
    d = _folder("long-files-")
    out = []
    for name, text in LC.generate(seasons=20):
        (d / name).write_text(text, encoding="utf-8")
        out.append(d / name)
    return out


def clean(x):
    """An answer with the moment-only fields taken out, numbers rounded to 6 places (no float noise)."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in sorted(x.items()) if k not in VOLATILE}
    if isinstance(x, list):
        return [clean(v) for v in x]
    if isinstance(x, float):
        return round(x, 6)
    return x


def ask(live, urls: list[str]) -> dict:
    import urllib.request
    out = {}
    for u in urls:
        for _ in range(2400):           # the career is still being read, or the page still filling in: wait
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=600) as r:   # (as the page sent it)
                    got = json.loads(r.read())
                if isinstance(got, dict) and got.get("working"):   # sent in parts (stage 6): asked again until whole
                    import time
                    time.sleep(0.3)
                    continue
                out[u] = clean(got)
                break
            except Exception as e:  # noqa: BLE001
                if "503" in str(e) or "Connection" in str(e):
                    import time
                    time.sleep(0.5)
                    continue
                out[u] = {"error": str(e)}
                break
    return out


PARTS = 3        # sites worked at the same time, each with its own copy of the career (23 December: the long one took an hour alone)


def ask_in_parts(which: str, urls: list[str]) -> dict:
    """The answers of the "fixtures" or the "long" career, a third of them from each of three sites running side by side (an answer doesn't
    depend on what was asked before it)."""
    import subprocess
    tmp = _folder("freeze-parts-")
    todo = [subprocess.Popen([sys.executable, __file__, "part", which, str(k), str(tmp / f"{k}.json")]) for k in range(PARTS)]
    if any([p.wait() for p in todo]):
        sys.exit("a part failed, nothing frozen")
    got: dict = {}
    for k in range(PARTS):
        got |= json.loads((tmp / f"{k}.json").read_text(encoding="utf-8"))
    assert set(got) == set(urls), "answers missing"
    return got


def part(which: str, k: int, out: Path) -> None:
    urls = json.loads(URLS.read_text(encoding="utf-8")) if which == "fixtures" else long_urls()
    live = site() if which == "fixtures" else long_site(long_files())
    try:
        out.write_text(json.dumps(ask(live, urls[k::PARTS])), encoding="utf-8")
    finally:
        live.stop()


# three small careers of the odd kinds (tools/deepcheck/makecareer.py): matches given up half way; dates at the edges of the year; anything that can happen in a card. 31 December: of 1,228 small
# mistakes put into the program on purpose, most of those no test noticed were in what only such careers show
WIDE = {69001: 240, 67001: 240, 68001: 240}


def wide_site(seed: int):
    """The career, served; and which of its answers are asked for (the same ones every time)."""
    import random
    sys.path[:0] = [str(ROOT / "tools" / "deepcheck")]
    import counted
    import harvest
    from ccstats.local import CareerStore
    from server.app import create_app
    from serverkit import Live
    store = CareerStore(counted.made(_folder("wide-"), seed, 2, 0.25))          # (with a schedule and goals of every kind)
    store.save_preference("tour_done", True)
    c, s = store.load(store.names()[0])
    dice, urls = random.Random(seed), []
    of = harvest.addresses(c, s.my_teams[:2], ["pages", "players", "matches", "teams", "comps", "close"])
    for kind, share in (("pages", .5), ("players", .1), ("teams", .1), ("comps", .15), ("close", .1), ("matches", .05)):
        urls += dice.sample(of[kind], min(len(of[kind]), round(WIDE[seed] * share)))
    return Live(create_app(store, web=ROOT / "web" / "dist", watch_every=0)), urls


def marks(x, at: str = "", deep: int = 3) -> dict[str, str]:
    """A short mark of each part of an answer: {where: mark}."""
    import hashlib
    if isinstance(x, dict) and deep:
        out: dict = {}
        for k, v in x.items():
            out |= marks(v, f"{at}.{k}", deep - 1)
        return out
    return {at: hashlib.md5(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:6]}


def wide(seed: int) -> dict:
    """{address: the whole answer} of one of them."""
    from urllib.parse import quote
    live, urls = wide_site(seed)
    try:
        return nameless(ask(live, [u if "%" in u else quote(u, safe="/?&=+|") for u in urls]))
    finally:
        live.stop()


def nameless(x):
    """Without the letters and figures a series or a goal of the schedule is known by (made up anew each time one is written down), and without the time of day a change was made."""
    if isinstance(x, dict):
        return {k: "" if k == "id" and re.fullmatch(r"[0-9a-f]{10}", str(v)) or k == "when" and re.fullmatch(r"\d{1,2} [A-Z][a-z]{2} \d\d:\d\d", str(v)) else nameless(v) for k, v in x.items()}
    return [nameless(v) for v in x] if isinstance(x, list) else x


def wide_all(root: Path = ROOT) -> dict:
    """{seed: {address: answer}} of all of them, side by side, by the code in `root`."""
    import subprocess
    tmp = _folder("freeze-wide-")
    todo = [subprocess.Popen([sys.executable, str(root / "tools" / "freeze.py"), "wide-part", str(s), str(tmp / f"{s}.json")]) for s in WIDE]
    if any([p.wait() for p in todo]):
        sys.exit("a part failed")
    return {str(s): json.loads((tmp / f"{s}.json").read_text(encoding="utf-8")) for s in WIDE}


def told(was: dict, now: dict) -> None:
    """Every difference between two sets of answers, put together by the page and the figure: how many there are and the first few of each."""
    from test_frozen import differences
    kinds: dict = {}
    for u in was:
        for d in differences(was[u], now.get(u), limit=10 ** 6):
            at, what = d.split(": ", 1)
            k = (u.split("?")[0] + "".join(f" {x}" for x in re.findall(r"[?&]tab=([^&]*)", u)), re.sub(r"\[\d+\]", "[]", at))
            kinds.setdefault(k, []).append((what, u))
    for (page, at), got in sorted(kinds.items()):
        print(f"{page} {at}: {len(got)}")
        for what, u in got[:3]:
            print(f"      {what[:170]}")
    print(f"{sum(map(len, kinds.values()))} differences of {len(kinds)} kinds in {len(was)} answers")


def find_urls(pages: list[str]) -> list[str]:
    from playwright import sync_api
    from serverkit import chrome
    live = site()
    seen: set[str] = set()
    try:
        with sync_api.sync_playwright() as p:
            c = chrome()
            b = p.chromium.launch(**({"executable_path": c} if c else {}))
            for path in pages:
                pg = b.new_page(viewport={"width": 1440, "height": 900})
                pg.on("request", lambda r: seen.add(r.url.split(str(live.port), 1)[1])
                      if r.method == "GET" and "/api/" in r.url else None)
                pg.goto(live.url(path), wait_until="networkidle")
                try:
                    pg.wait_for_selector("body[data-ready='1']", timeout=60000)
                except Exception:  # noqa: BLE001
                    pass
                pg.close()
            b.close()
    finally:
        live.stop()
    return sorted(u for u in seen if not u.startswith(SKIP))


def moved(which: str) -> None:
    """Every difference from the frozen copy."""
    with gzip.open(FROZEN / f"{which}.json.gz", "rt", encoding="utf-8") as f:
        was = json.load(f)
    told(was, ask_in_parts(which, list(was)))


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    FROZEN.mkdir(parents=True, exist_ok=True)
    if what == "part":
        part(sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]))
    elif what == "wide-part":
        Path(sys.argv[3]).write_text(json.dumps(wide(int(sys.argv[2]))), encoding="utf-8")
    elif what == "save-wide":
        why = " ".join(sys.argv[2:]).strip()
        if not why:
            sys.exit("say why the numbers changed: python tools/freeze.py save-wide \"...\"")
        got = wide_all()
        bad = [u for g in got.values() for u, v in g.items() if isinstance(v, dict) and "error" in v]
        if bad:
            sys.exit(f"{len(bad)} answers failed, nothing frozen: {bad[:5]}")
        with gzip.open(FROZEN / "wide.json.gz", "wt", encoding="utf-8") as f:
            json.dump({s: {u: marks(v) for u, v in g.items()} for s, g in got.items()}, f, sort_keys=True, separators=(",", ":"))
        with (FROZEN / "CHANGES.md").open("a", encoding="utf-8") as f:
            f.write(f"- {date.today():%d %B %Y} (the three odd careers): {why}\n")
        print(f"{sum(map(len, got.values()))} answers of three odd careers marked")
    elif what == "wide-moved":
        import subprocess
        old = _folder("freeze-old-")
        subprocess.run(f"git archive {sys.argv[2]} | tar x -C '{old}'", shell=True, check=True, cwd=ROOT)
        (old / "tools" / "freeze.py").write_text(Path(__file__).read_text(encoding="utf-8"), encoding="utf-8")
        was, now = wide_all(old), wide_all()
        told({f"{u}&career={s}": v for s, g in was.items() for u, v in g.items()}, {f"{u}&career={s}": v for s, g in now.items() for u, v in g.items()})
    elif what == "moved":
        moved(sys.argv[2] if len(sys.argv) > 2 else "fixtures")
    elif what == "urls":
        from test_web import PAGES
        new = sys.argv[2:3] == ["new"] and PAGES_ASKED.is_file()          # (only the pages added since, beside what is noted already)
        asked = set(json.loads(PAGES_ASKED.read_text(encoding="utf-8"))) if new else set()
        urls = sorted(set(find_urls([p for p in PAGES if p not in asked])) | (set(json.loads(URLS.read_text(encoding="utf-8"))) if new else set()))
        URLS.write_text(json.dumps(urls, indent=0) + "\n", encoding="utf-8")
        PAGES_ASKED.write_text(json.dumps(sorted(PAGES), indent=0) + "\n", encoding="utf-8")       # (tests/test_frozen.py: a new page means this is run again)
        print(f"{len(urls)} answers noted")
    elif what == "save":
        why = " ".join(sys.argv[2:]).strip()
        if not why:
            sys.exit("say why the numbers changed: python tools/freeze.py save \"...\"")
        got = ask_in_parts("fixtures", json.loads(URLS.read_text(encoding="utf-8")))
        bad = [u for u, v in got.items() if isinstance(v, dict) and "error" in v]
        if bad:
            sys.exit(f"{len(bad)} answers failed, nothing frozen: {bad[:5]}")
        with gzip.open(FROZEN / "fixtures.json.gz", "wt", encoding="utf-8") as f:
            json.dump(got, f, sort_keys=True, separators=(",", ":"))
        with (FROZEN / "CHANGES.md").open("a", encoding="utf-8") as f:
            f.write(f"- {date.today():%d %B %Y}: {why}\n")
        print(f"{len(got)} answers frozen")
    elif what == "save-long":
        why = " ".join(sys.argv[2:]).strip()
        if not why:
            sys.exit("say why the numbers changed: python tools/freeze.py save-long \"...\"")
        got = ask_in_parts("long", long_urls())
        bad = [u for u, v in got.items() if isinstance(v, dict) and "error" in v]
        if bad:
            sys.exit(f"{len(bad)} answers failed, nothing frozen: {bad[:5]}")
        with gzip.open(FROZEN / "long.json.gz", "wt", encoding="utf-8") as f:
            json.dump(got, f, sort_keys=True, separators=(",", ":"))
        with (FROZEN / "CHANGES.md").open("a", encoding="utf-8") as f:
            f.write(f"- {date.today():%d %B %Y} (the 20-season career): {why}\n")
        print(f"{len(got)} answers frozen for the 20-season career")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()

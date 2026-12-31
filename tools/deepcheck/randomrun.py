"""The deep check's random careers run (design/DEEP_CHECK_PLAN.md, check 30): for each seed, a made-up career
(makecareer.py) read by the site as the program reads a save, then

1. the second count (recount.py) over every card: every figure the site keeps must be the card's, with no difference
   at all (the made-up cards all add up, so the site has nothing to put right);
2. every match's result, as the career was played, against the site's (winner, draw, tie, abandoned);
3. every page of the page list (pages.py) opened in the browser: no error in the browser or the server, no "NaN",
   "undefined" or "Something went wrong", no empty page, none taking over a minute.

    python -I tools/deepcheck/randomrun.py --seeds 1-5 --work <dir> --web web/dist [--scale 0.6]

Writes <work>/seed-<n>/report.json and prints a line per seed. Pass: nothing in any report."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(os.environ.get("REPO", Path(__file__).resolve().parents[2]))
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(REPO), str(REPO / "tests"), str(HERE)]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()

BAD = re.compile(r".{0,40}\b(?:NaN|undefined|Infinity|Couldn't be worked out|Something went wrong|Traceback)\b.{0,40}")


def build(cards: Path, home: Path, mine: list[str]) -> float:
    from ccstats.local import CareerStore, Watcher
    shutil.rmtree(home, ignore_errors=True)
    t = time.time()
    store = CareerStore(home)
    Watcher(store).create("Random", cards)
    _, s = store.load_settings("Random")
    s.my_teams = mine
    s.teams_asked = True
    store.save_settings(s)
    return time.time() - t


def results(home: Path, facts: list[dict]) -> list[dict]:
    """The site's result of every match against the one played."""
    from ccstats.local import CareerStore
    st = CareerStore(home)
    c, _ = st.load(st.last_used())
    m = c.matches.set_index("source")
    out = []
    for f in facts:
        if f.get("skipped"):
            continue
        if f["file"] not in m.index:
            left = c.leftovers[c.leftovers.source == f["file"]]
            out.append(dict(card=f["file"], what="not in the career",
                            why=left.reason.iloc[0] if len(left) else "not listed as left out either"))
            continue
        r = m.loc[f["file"]]
        kind = f["kind"]
        want = {"win": "win", "draw": "draw", "tie": "tie", "abandoned": ("no result", "abandoned"),
                "no result": ("no result", "abandoned")}[kind]
        got = r.result_type
        ok = got in want if isinstance(want, tuple) else got == want
        if "super over" in f.get("notes", []):      # a tie in the records, the super over's winner its tiebreak
            ok = got == "tie" and r.tiebreak_winner == f["winner"] and not r.winner
        elif kind == "draw" and f["winner"]:         # a drawn final settled on run rate
            ok = got == "draw" and r.tiebreak_winner == f["winner"]
        elif kind == "win":
            ok = ok and r.winner == f["winner"]
        if not ok:
            out.append(dict(card=f["file"], what="result", played=f"{kind} {f['winner']}".strip(),
                            site=f"{got} {r.winner} {r.tiebreak_winner}".strip()))
    return out


def crawl(home: Path, web: Path, mine: list[str], limit: int = 0) -> tuple[list, int]:
    from playwright.sync_api import sync_playwright
    from serverkit import Live, chrome
    from server.app import create_app
    from ccstats.local import CareerStore
    import pages as PG
    live = Live(create_app(CareerStore(home), web=web, watch_every=0))
    problems: list = []
    c = live.app.state.site.career()
    urls = PG.all_urls(c, mine)
    if limit:
        urls = urls[:limit]
    here = [""]
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        pg = b.new_page(viewport={"width": 1600, "height": 900})
        pg.on("console", lambda m: problems.append(dict(kind="browser error", where=here[0], what=m.text[:300]))
              if m.type == "error" else None)
        pg.on("pageerror", lambda e: problems.append(dict(kind="page error", where=here[0], what=str(e)[:300])))
        pg.on("response", lambda r: problems.append(dict(kind="server error", where=here[0],
                                                         what=f"{r.status} {r.url.split('/api/')[-1][:150]}"))
              if "/api/" in r.url and r.status >= 500 else None)
        for u in urls:
            here[0] = u
            t0 = time.time()
            try:
                pg.goto(live.url(u), timeout=120000)
                pg.wait_for_function("document.body.dataset.ready === '1'", timeout=180000)
                took = time.time() - t0
                if took > 60:
                    problems.append(dict(kind="page slow", where=u, what=f"{took:.0f} s"))
                txt = pg.evaluate("document.querySelector('main')?.innerText ?? ''")
                for mt in BAD.finditer(txt):
                    problems.append(dict(kind="page words", where=u, what=mt.group(0)))
                if not txt.strip():
                    problems.append(dict(kind="page empty", where=u, what=""))
            except Exception as e:  # noqa: BLE001
                problems.append(dict(kind="page never came", where=u, what=str(e).splitlines()[0][:300]))
        b.close()
    live.stop()
    return problems, len(urls)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="1-3")
    ap.add_argument("--work", required=True)
    ap.add_argument("--web", default=str(REPO / "web" / "dist"))
    ap.add_argument("--scale", type=float, default=0.6)
    ap.add_argument("--years", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0, help="open only the first N pages (0: all)")
    ap.add_argument("--no-pages", action="store_true")
    ap.add_argument("--beyond", action="store_true", help="cards with what the game never prints (byes, leg-byes)")
    a = ap.parse_args()
    lo, _, hi = a.seeds.partition("-")
    seeds = range(int(lo), int(hi or lo) + 1)
    work = Path(a.work)
    from snap import own_pages
    web = own_pages(Path(a.web), work / "dist")
    for seed in seeds:
        d = work / f"seed-{seed}"
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        cards = d / "cards"
        t = time.time()
        subprocess.run([sys.executable, "-I", str(HERE / "makecareer.py"), "--seed", str(seed), "--out", str(cards),
                        "--scale", str(a.scale), "--years", str(a.years)] + (["--beyond"] if a.beyond else []),
                       check=True, capture_output=True)
        info = json.loads((d / "cards.json").read_text(encoding="utf-8"))
        made = time.time() - t
        took = build(cards, d / "home", info["my_teams"])
        rc = subprocess.run([sys.executable, "-I", str(HERE / "recount.py"), "--repo", str(REPO), "--cards",
                             str(cards), "--home", str(d / "home"), "--out", str(d / "recount.json")],
                            capture_output=True, text=True)
        rec = json.loads((d / "recount.json").read_text(encoding="utf-8")) if (d / "recount.json").is_file() else {}
        res = results(d / "home", info["facts"])
        pages, n_pages = ([], 0) if a.no_pages else crawl(d / "home", web, info["my_teams"], a.limit)
        seen = set()
        pages = [x for x in pages if (x["kind"], x["where"], x["what"]) not in seen
                 and not seen.add((x["kind"], x["where"], x["what"]))]
        report = dict(seed=seed, games=info["games"], made_in=round(made), built_in=round(took),
                      recount=dict(counts=rec.get("counts"), differences=rec.get("differences"),
                                   by_kind=rec.get("by_kind"), first=(rec.get("not_corrected") or [])[:50],
                                   corrected=(rec.get("corrected") or [])[:50], own_sums=rec.get("own_sums"),
                                   order=rec.get("order_doesnt_fit"), error=rc.stderr[-2000:] if rc.returncode else ""),
                      results=res, pages_opened=n_pages, page_problems=pages)
        (d / "report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
        print(f"seed {seed}: {info['games']} games, built in {took:.0f} s; second count differences "
              f"{rec.get('differences')}; results wrong {len(res)}; pages {n_pages}, problems {len(pages)}", flush=True)


if __name__ == "__main__":
    main()

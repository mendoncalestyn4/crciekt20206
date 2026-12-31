"""The deep check's chart sweep (design/DEEP_CHECK_PLAN.md, checks 18 and 22): every page of the page list (pages.py)
opened, and every chart on it swept with the mouse, left to right at three heights. Every tooltip is written down,
and any with a gap is a problem: a name missing beside "&", nothing after a colon, "undefined", "null", "NaN" (found
19 December: a partnership the scorecard can't name read " & : 21"). The tooltips are kept for reading through too.

    python -I tools/deepcheck/tips.py --home <home copy> --web web/dist --out <dir> [--limit N]

Writes <out>/tips.json (every page: its tooltips) and <out>/problems.json."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

REPO = Path(os.environ.get("REPO", Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(REPO), str(REPO / "tests"), str(Path(__file__).resolve().parent)]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()

GAPS = re.compile(r"(^|[\s(])&\s*(:|$|\))|&\s{2,}|\bundefined\b|\bnull\b|\bNaN\b|^\s*:|:\s*$|\(\s*\)", re.M)


def sweep(pg, steps: int = 14) -> list[str]:
    said: list[str] = []
    n = pg.evaluate("document.querySelectorAll('[data-chart]').length")
    for i in range(n):
        box = pg.evaluate("""(i) => { const s = document.querySelectorAll('[data-chart]')[i]; if (!s) return null;
            s.scrollIntoView({block: 'center'}); const r = s.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }""", i)
        if not box or box[2] < 60 or box[3] < 60:
            continue
        pg.wait_for_timeout(150)
        x, y, w, h = box
        for k in range(1, steps):
            for fy in (0.55, 0.8, 0.9):
                pg.mouse.move(x + w * k / steps, y + h * fy)
                pg.wait_for_timeout(35)
                tip = pg.evaluate("""() => { const t = [...document.querySelectorAll('[data-chart] div')].find(d => d.style.zIndex === '9999999'
                    && getComputedStyle(d).display !== 'none' && d.innerText.trim()); return t ? t.innerText : null; }""")
                if tip and (not said or said[-1] != tip):
                    said.append(tip)
    return said


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", required=True)
    ap.add_argument("--web", default=str(REPO / "web" / "dist"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    from serverkit import Live, chrome
    from server.app import create_app
    from ccstats.local import CareerStore
    import pages as PG
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    from snap import own_pages
    live = Live(create_app(CareerStore(Path(a.home)), web=own_pages(Path(a.web), out / "dist"), watch_every=0))
    site = live.app.state.site
    c = site.career()
    urls = PG.all_urls(c, site.my_teams(c))
    if a.limit:
        urls = urls[:a.limit]
    tips: dict = {}
    problems: list = []
    here = [""]
    t0 = time.time()
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        pg = b.new_page(viewport={"width": 1600, "height": 900})
        pg.on("pageerror", lambda e: problems.append(dict(kind="page error", where=here[0], what=str(e)[:300])))
        for u in urls:
            here[0] = u
            try:
                pg.goto(live.url(u), timeout=120000)
                pg.wait_for_function("document.body.dataset.ready === '1'", timeout=180000)
                said = sweep(pg)
            except Exception as e:  # noqa: BLE001
                problems.append(dict(kind="page never came", where=u, what=str(e).splitlines()[0][:300]))
                continue
            tips[u] = said
            for t in said:
                if GAPS.search(t):
                    problems.append(dict(kind="tooltip gap", where=u, what=t[:300]))
        b.close()
    live.stop()
    (out / "tips.json").write_text(json.dumps(tips, indent=1), encoding="utf-8")
    seen = set()
    problems = [x for x in problems if (x["kind"], x["what"]) not in seen and not seen.add((x["kind"], x["what"]))]
    (out / "problems.json").write_text(json.dumps(problems, indent=1), encoding="utf-8")
    print(f"{len(tips)} pages, {sum(len(v) for v in tips.values())} tooltips, {len(problems)} problems, "
          f"{time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()

"""Things the eye found (eye.py), looked at once more on today's site, each with a picture: eyeagain.py OUT --spec=... [--part=K/N] [--work=DIR] [--browser=firefox|msedge] [--letters=1]

--spec: the finds, as eye.py wrote them ([{seed, url, window, clicked, tile, what, key}]), squeezed: base64 of zlib of the JSON (`eyeagain.py pack FINDS.json` makes it). For each: the same made-up career, page, window,
size and colours, the same clicks, then the rules; OUT/again.txt says what they say now, OUT/N.png shows the box it's about (the whole page when the find doesn't say which)."""

from __future__ import annotations

import base64
import json
import os
import random
import re
import sys
import zlib
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()


def about(s: dict) -> str:
    """Which box a find is in."""
    if s.get("tile"):
        return s["tile"]
    if m := re.match(r'\{"type": "\w+", "where": "([^"]+)"', s["what"]):
        return m[1]
    return re.split(r": ", s["what"].removeprefix("over: ").removeprefix("stack: "))[0] if s["kind"] in ("align", "layout") else ""


def main() -> None:
    if sys.argv[1] == "pack":
        keep = ("seed", "url", "window", "clicked", "tile", "what", "key", "kind")
        rows = [{k: r[k] for k in keep if k in r} for r in json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))]
        return print(base64.urlsafe_b64encode(zlib.compress(json.dumps(rows, ensure_ascii=False).encode(), 9)).decode())
    a = {k: v for k, v in (x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    import clicks
    import counted
    import eye
    from playwright.sync_api import sync_playwright
    k, n = map(int, a.get("part", "1/1").split("/"))
    by = defaultdict(list)
    for i, s in enumerate(json.loads(zlib.decompress(base64.urlsafe_b64decode(a["spec"])))):
        by[s["seed"]].append((i, s))
    said = open(out / "again.txt", "w", encoding="utf-8")
    for seed in sorted(by)[k - 1::n]:
        home = Path(a.get("work", "work")) / f"seed-{seed}" / "home"
        app, live = clicks.site_of(home if home.exists() else counted.made(Path(a.get("work", "work")), seed, 2, 0.4, 0))
        app.state.site.career()
        with sync_playwright() as p:
            b = eye.begin(p, a, app.state.site.store.root)
            for i, s in by[seed]:
                m = re.match(r"(\d+)x(\d+) at ([\d.]+), size (\d+), (.*)", s["window"])
                live.request("/api/program", json.dumps({"action": "size", "size": int(m[4])}).encode(), "application/json")
                ctx = b.new_context(viewport={"width": int(m[1]), "height": int(m[2])}, device_scale_factor=float(m[3]), reduced_motion="reduce")
                got: list = []
                v = eye.Visit(live, ctx.new_page(), got.append, random.Random(1))
                v.window, v.how = (int(m[1]), int(m[2]), float(m[3])), s["window"]
                v.colours = {"its own colours": "", "the night's colours": "none"}.get(m[5], m[5].removesuffix("'s colours"))
                v.go(s["url"], 0)
                for c in s["clicked"]:
                    t = c.split(": ", 1)[-1]
                    if c.startswith("→"):
                        v.page.goto(live.url(re.sub(r"^→ http://[^/]+", "", c)))
                        v.quiet()
                        continue
                    try:
                        v.page.locator("main button, main [role=tab], main summary, main label.chip, main [data-player]", has_text=t).first.click(timeout=4000)
                        v.quiet()
                    except Exception as e:      # noqa: BLE001
                        got.append(dict(kind="couldn't click", what=f"{t} {str(e)[:60]}"))
                got[:] = [g for g in got if g["kind"] == "couldn't click"]
                v.look()
                now = sorted({(g["kind"], g["what"][:200]) for g in got if not g["kind"].startswith("words") and g["kind"] != "not sent"})
                where = about(s)
                box = v.page.evaluate("""(w) => { const t = [...document.querySelectorAll('.t')].find((e) => (e.querySelector('.tl')?.textContent ?? '').trim().startsWith(w));
                    const r = (t ?? document.body).getBoundingClientRect(); return [Math.round(r.width * 10) / 10, document.documentElement.clientWidth, innerWidth]; }""", where[:30])
                line = f"{s.get('key', '')} {i} {seed} {s['what'][:120]} => {now[:6] or 'clean now'} | box {box}"
                print(line, flush=True)
                said.write(line + "\n")
                said.flush()
                try:
                    t = v.page.locator(".t", has=v.page.locator(".tl", has_text=where)).first if where else None
                    if t is not None and t.count():
                        t.scroll_into_view_if_needed(timeout=3000)
                        t.screenshot(path=str(out / f"{i}.png"))
                    else:
                        v.page.screenshot(path=str(out / f"{i}.png"))
                except Exception as e:      # noqa: BLE001
                    print("no picture", str(e)[:80])
                ctx.close()
            b.close()
        live.stop()


if __name__ == "__main__":
    main()

"""Check 47: "Save picture" on every chart of every page, laid over what's on the screen.

    python tools/deepcheck/saved.py OUT (--made=A-B [--part=K/N] [--work=DIR] | --home=HOME) [--pages=N] [--letters] [--browser=chromium|msedge]

Each page of pages.py (a page for each kind of address, not every player's), in a window, a size and the colours of one country or another; every tile with a chart is saved with its own button and the
picture laid over the tile as it stands (over 0.6% of it different is a find, with both pictures beside each other in OUT). OUT/saved-SEED.jsonl.
On GitHub's machines always with --letters: they round every letter's width differently, so without it hundreds of pictures that are the same to the eye come back (saved18, 30 December)."""

from __future__ import annotations

import io
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()


def kinds(urls: list[str], rnd) -> list[str]:
    """One address of each kind: the same page and tab for another player, side or competition is left out."""
    import re
    rnd.shuffle(urls)
    seen, out = set(), []
    for u in urls:
        path, _, q = u.partition("?")
        path = re.sub(r"^(/players|/matches|/teams)/[^/]+$", r"\1/*", path)
        tab = "&".join(sorted(x for x in q.split("&") if x.split("=")[0] in ("tab", "view", "section") and not (x.startswith("section=") and path.startswith("/players"))))
        if (path, tab) not in seen:
            seen.add((path, tab))
            out.append(u)
    return out


def apart(shot: bytes, saved: Path) -> float:
    """How much of the picture (%) differs from the tile on the screen, strip by strip (80 dots each), each strip at the best place up to three dots along or down: lines stand a part of a dot further
    down in a picture, and a tall tile ends two dots lower. A line that broke in another place moves everything under it by a line, and shows."""
    import numpy as np
    from PIL import Image, ImageFilter
    a = Image.open(io.BytesIO(shot)).convert("L")
    b = Image.open(saved).convert("L").resize(a.size, Image.LANCZOS)
    a, b = (np.asarray(x.filter(ImageFilter.BoxBlur(2)), dtype=float) for x in (a, b))
    h, w = a.shape
    bad = 0.0
    for y in range(3, h - 3, 80):
        z = min(y + 80, h - 3)
        one = a[y:z, 3:w - 3]
        bad += min(float((np.abs(one - b[y + dy:z + dy, 3 + dx:w - 3 + dx]) > 45).sum()) for dy in range(-3, 4) for dx in range(-2, 3))
    return round(bad / (h * w) * 100, 3)


def moved(shot: bytes, saved: Path) -> float:
    """For letters rounded as another computer rounds them (--letters): every word is a hair wider or narrower on the screen than in the picture, so the words are smoothed along their line and only
    where the lines and boxes stand is compared, strip by strip (40 dots), five dots up or down allowed. The same tile gives up to 7; everything under a line that broke elsewhere 15 and more."""
    import numpy as np
    from PIL import Image

    def smooth(x, r: int = 24):
        c = np.cumsum(np.pad(x, ((0, 0), (r + 1, r)), mode="edge"), axis=1)
        return ((c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1))[:, ::8]
    a = Image.open(io.BytesIO(shot)).convert("L")
    a, b = (smooth(np.asarray(x, dtype=float)) for x in (a, Image.open(saved).convert("L").resize(a.size, Image.LANCZOS)))
    worst = 0.0
    for y in range(18, len(a) - 39, 20):          # (under the coloured line along its top)
        worst = max(worst, min(float(np.abs(a[y: y + 40] - b[y + d: y + d + 40]).mean()) for d in range(-5, 6) if 0 <= y + d and y + d + 40 <= len(a)))
    return round(worst, 2)


def beside(shot: bytes, saved: Path, to: Path) -> None:
    from PIL import Image
    a, b = Image.open(io.BytesIO(shot)).convert("RGB"), Image.open(saved).convert("RGB")
    b = b.resize(a.size)
    o = Image.new("RGB", (a.width * 2 + 10, a.height), "white")
    o.paste(a, (0, 0))
    o.paste(b, (a.width + 10, 0))
    o.save(to)


def main() -> None:
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--"))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    from playwright.sync_api import sync_playwright

    import clicks
    import counted
    import eye
    import pages as PG
    from ccstats.colours import TEAM_COLOURS
    if a.get("home"):
        seeds = [0]
    else:
        lo, hi = map(int, a["made"].split("-"))
        k, n = map(int, a.get("part", "1/1").split("/"))
        seeds = list(range(lo, hi + 1))[k - 1::n]
    found = pictures = 0
    kept: list = []
    for seed in seeds:
        home = a.get("home") or counted.made(Path(a.get("work", "work")), seed, 2, 0.4, 0)
        rnd, t0 = random.Random(seed), time.time()
        app, live = clicks.site_of(home)
        log = open(out / f"saved-{seed}.jsonl", "w", encoding="utf-8")
        try:
            c = app.state.site.career()
            urls = kinds(PG.all_urls(c, app.state.site.my_teams(c)), rnd)[: int(a.get("pages", 10 ** 6))]
            with sync_playwright() as p:
                b = eye.begin(p, {"letters": "exact", **a}, home)            # (letters drawn as they're measured: rounded to whole pixels, a picture at twice the size has them elsewhere)
                for i in range(0, len(urls), 8):
                    win, size, colours = rnd.choice(eye.WINDOWS), rnd.choice((100, 90, 80, 70)), rnd.choice(["none", *sorted(TEAM_COLOURS)])
                    live.request("/api/program", json.dumps({"action": "size", "size": size}).encode(), "application/json")
                    ctx = b.new_context(viewport={"width": win[0], "height": max(900, win[1])}, device_scale_factor=win[2], reduced_motion="reduce", accept_downloads=True)
                    pg = ctx.new_page()
                    for u in urls[i:i + 8]:
                        how = f"{u} · {win[0]} at {win[2]:g}, size {size}, {colours}"
                        try:
                            pg.goto(live.url(u + ("&" if "?" in u else "?") + f"nation={colours}"), timeout=120000)
                            pg.wait_for_function("document.body.dataset.ready === '1'", timeout=120000)
                            pg.wait_for_load_state("networkidle", timeout=30000)
                            pg.wait_for_timeout(400)
                        except Exception as e:      # noqa: BLE001
                            found += 1
                            log.write(json.dumps(dict(seed=seed, kind="never opened", what=str(e)[:200], where=how), ensure_ascii=False) + "\n")
                            continue
                        tiles = pg.locator(".t:has([data-chart])")
                        for j in range(tiles.count()):
                            t = tiles.nth(j)
                            if not t.is_visible() or not t.locator("> .savepic").count():
                                continue
                            name = t.evaluate("t => t.querySelector('.tl')?.textContent ?? ''")
                            try:
                                t.evaluate("t => t.scrollIntoView({block: 'center'})")
                                pg.mouse.move(1, 1)
                                pg.wait_for_timeout(200)
                                shot = t.screenshot(timeout=20000)
                                with pg.expect_download(timeout=40000) as dl:
                                    t.locator("> .savepic").evaluate("b => b.click()")
                                f = out / "one.png"
                                dl.value.save_as(f)
                                off = moved(shot, f) / 8 * 0.6 if "letters" in a else apart(shot, f)
                            except Exception as e:      # noqa: BLE001
                                off, shot = 100.0, b""
                                log.write(json.dumps(dict(seed=seed, kind="no picture", what=f"{name}: {str(e)[:200]}", where=how), ensure_ascii=False) + "\n")
                            pictures += 1
                            if off > 0.6:
                                found += 1
                                if shot:
                                    # (the twelve that differ most: hundreds of pictures don't come back from GitHub's machines)
                                    if len(kept) < 12 or off > kept[0][0]:
                                        beside(shot, f, out / f"{seed}-{found}.png")
                                        kept.append((off, out / f"{seed}-{found}.png"))
                                        kept.sort(key=lambda x: x[0])
                                        if len(kept) > 12:
                                            kept.pop(0)[1].unlink(missing_ok=True)
                                    log.write(json.dumps(dict(seed=seed, kind="another picture", what=f"{name}: {off}%", where=how, picture=f"{seed}-{found}.png"), ensure_ascii=False) + "\n")
                                log.flush()
                    ctx.close()
                b.close()
            print(f"seed {seed}: {len(urls)} pages, {pictures} pictures so far, {found} found, {time.time() - t0:.0f} s", flush=True)
        finally:
            log.close()
            live.stop()
    (out / "one.png").unlink(missing_ok=True)
    print(f"in all {found} found of {pictures}")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()

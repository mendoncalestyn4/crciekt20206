"""The deep check's screenshots (design/DEEP_CHECK_PLAN.md, checks 21 and 26): a picture of every page, and two sets of
pictures compared pixel by pixel.

    python -I tools/deepcheck/shots.py take --home <home copy> --web web/dist --out <dir> [--size 100] [--dark]
    python -I tools/deepcheck/shots.py compare --base <dir> --new <dir> --out <dir>

"take" opens the career (a copy of a save's home; never getting ready in the background, so the same pages always come
the same way) and photographs every page of tools/deepcheck/pages.py whole, with the motion turned off, writing
manifest.json (each address, its file, its size). "compare" lists every page whose picture changed (a different height,
or more than a few pixels different), with a picture of where (the changed pixels in red), in report.json."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

REPO = Path(os.environ.get("REPO", Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(REPO), str(REPO / "tests"), str(Path(__file__).resolve().parent)]


def slug(u: str) -> str:
    return hashlib.sha1(u.encode()).hexdigest()[:16]


def take(a) -> None:
    from playwright.sync_api import sync_playwright
    from serverkit import Live, chrome
    from server.app import create_app
    from ccstats.local import CareerStore
    import pages as PG
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    from snap import own_pages
    live = Live(create_app(CareerStore(Path(a.home)), web=own_pages(Path(a.web), out / "dist"), watch_every=0))
    if a.size != 100:
        live.request("/api/program", json.dumps({"action": "size", "size": a.size}).encode(), "application/json")
    c = live.app.state.site.career()
    urls = PG.all_urls(c, live.app.state.site.my_teams(c))
    if a.limit:
        urls = urls[:a.limit]
    manifest, errs = {}, []
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        ctx = b.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=1, reduced_motion="reduce",
                            color_scheme="dark" if a.dark else "light")
        pg = ctx.new_page()
        here = [""]
        pg.on("console", lambda m: errs.append((here[0], m.text[:200])) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append((here[0], str(e)[:200])))
        for i, u in enumerate(urls):
            here[0] = u
            t = time.time()
            try:
                pg.goto(live.url(u + ("&" if "?" in u else "?") + "nation=none" if a.dark else u), timeout=120000)
                pg.wait_for_function("document.body.dataset.ready === '1'", timeout=300000)
                pg.wait_for_load_state("networkidle", timeout=60000)
                pg.wait_for_timeout(1200)
                f = out / f"{slug(u)}.png"
                pg.screenshot(path=str(f), full_page=True, animations="disabled")
                manifest[u] = dict(file=f.name, took=round(time.time() - t, 1))
            except Exception as e:  # noqa: BLE001
                manifest[u] = dict(error=str(e).splitlines()[0][:200])
            if i % 25 == 0:
                (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        b.close()
    live.stop()
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    (out / "errors.json").write_text(json.dumps(errs, indent=1), encoding="utf-8")
    print(len(manifest), "pages,", sum("error" in v for v in manifest.values()), "not taken,", len(errs), "browser errors")


def compare(a) -> None:
    import numpy as np
    from PIL import Image
    base, new, out = Path(a.base), Path(a.new), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mb = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    mn = json.loads((new / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for u, x in mb.items():
        y = mn.get(u)
        if "file" not in x:
            continue
        if not y or "file" not in y:
            rows.append(dict(url=u, what="not taken now", detail=(y or {}).get("error", "missing")))
            continue
        ia = np.asarray(Image.open(base / x["file"]).convert("RGB")).astype(int)
        ib = np.asarray(Image.open(new / y["file"]).convert("RGB")).astype(int)
        if ia.shape != ib.shape:
            rows.append(dict(url=u, what="height changed", detail=f"{ia.shape[0]} -> {ib.shape[0]} px"))
            continue
        diff = np.abs(ia - ib).sum(axis=2) > 30
        n = int(diff.sum())
        if n > a.pixels:
            ys, xs = np.nonzero(diff)
            pic = ib.copy().astype("uint8")
            pic[diff] = [230, 30, 30]
            Image.fromarray(pic).save(out / f"diff_{x['file']}")
            rows.append(dict(url=u, what="pixels changed", detail=f"{n} px in rows {ys.min()}-{ys.max()}, columns {xs.min()}-{xs.max()}",
                             picture=f"diff_{x['file']}"))
    (out / "report.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(len(mb), "pages compared,", len(rows), "changed")
    for r in rows[:40]:
        print(" ", r["what"], "|", r["url"], "|", r["detail"])


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("take")
    t.add_argument("--home", required=True)
    t.add_argument("--web", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--size", type=int, default=100)
    t.add_argument("--dark", action="store_true")
    t.add_argument("--limit", type=int, default=0)
    c = sub.add_parser("compare")
    c.add_argument("--base", required=True)
    c.add_argument("--new", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--pixels", type=int, default=40)
    a = ap.parse_args()
    take(a) if a.cmd == "take" else compare(a)


if __name__ == "__main__":
    main()

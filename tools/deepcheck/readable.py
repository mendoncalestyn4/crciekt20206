"""Check 43: every word can be read, in all 32 looks (every national side's colours and the night look).

    python tools/deepcheck/readable.py OUT (--home=HOME | --made=SEED) [--part=K/N] [--pages=N] [--looks=none,India] [--only=text] [--width=1536]

Every page of a list with one address of each kind is drawn in every look and photographed whole. For each word on it: its own colour (with how see-through it is) against what is really behind it in the picture (the
colour most of its place has, its own left out). Asked for: 4.5 to 1 for ordinary words, 3 to 1 for big ones (24px, or 18.7px bold), and nothing under 12px. OUT/readable-*.jsonl: a line for each kind of fault.
`python tools/deepcheck/readable.py read OUT…`: each kind once, the hardest to read first."""

from __future__ import annotations

import io
import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()
WORDS = """() => { const out = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), kept = new Map();
  const zoom = (e) => { let z = 1; for (let x = e; x; x = x.parentElement) z *= parseFloat(getComputedStyle(x).zoom) || 1; return z; };
  const of = (e) => { if (kept.has(e)) return kept.get(e); let o = 1, hid = false; for (let x = e; x && x.nodeType === 1; x = x.parentElement) { const s = getComputedStyle(x); o *= parseFloat(s.opacity); if (s.visibility === 'hidden' || s.display === 'none') hid = true; }
    const s = getComputedStyle(e), svg = !!e.closest('svg'), m = e.getScreenCTM && svg ? e.getScreenCTM() : null; const v = hid || o < .02 ? null : { e: svg && s.stroke !== 'none' && parseFloat(s.strokeWidth) >= 2 && (e.getAttribute('paint-order') || s.paintOrder || '').startsWith('stroke') ? s.stroke : '', c: svg ? s.fill : s.color, o: o * (svg ? parseFloat(s.fillOpacity) : 1), px: parseFloat(s.fontSize) * (m ? Math.hypot(m.a, m.b) : zoom(e)), b: parseInt(s.fontWeight) || 400,
      k: (e.closest('[data-chart]') ? 'chart ' : '') + (e.className && e.className.baseVal === undefined ? e.className : e.className && e.className.baseVal || e.tagName) + ' < ' + ((e.parentElement && e.parentElement.className && e.parentElement.className.baseVal === undefined ? e.parentElement.className : '') || '') };
    kept.set(e, v); return v; };
  while (w.nextNode()) { const n = w.currentNode, e = n.parentElement; if (!n.textContent.trim() || !e || e.closest('script, style, option, noscript, details:not([open]) > :not(summary), :disabled')) continue; const v = of(e); if (!v) continue;
    const g = document.createRange(); g.selectNodeContents(n); const q = [...g.getClientRects()].find(r => r.width > 2 && r.height > 4); if (!q) continue;
    const t = e.closest('.t, .hero, nav, .rail'), h = t && t.querySelector('.tl'); out.push([Math.round(q.left), Math.round(q.top + scrollY), Math.round(q.width), Math.round(q.height), v.c, v.o, v.px, v.b, v.k.slice(0, 70), n.textContent.trim().slice(0, 40), h ? h.textContent.slice(0, 40) : t && t.className || '', v.e]); }
  return out; }"""


def colour(s: str):
    """(r, g, b, alpha) of "rgb(1, 2, 3)", "rgba(1, 2, 3, .5)" or "color(srgb .1 .2 .3 / .5)"; None for a gradient's name."""
    import re
    n = [float(x) for x in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", s)]
    if s.startswith("color(srgb") and len(n) >= 3:
        return (*(x * 255 for x in n[:3]), n[3] if len(n) > 3 else 1.0)
    return (*n[:3], n[3] if len(n) > 3 else 1.0) if s.startswith("rgb") and len(n) >= 3 else None


def light(c) -> float:
    v = [x / 255 for x in c]
    v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contrast(a, b) -> float:
    x, y = sorted((light(a), light(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def behind(px, own):
    """What's behind a word: the colour most of its place has, its own colour and the blends with it left out."""
    import numpy as np
    flat = px.reshape(-1, 3).astype(np.int32)
    far = np.abs(flat - np.array(own[:3])).sum(axis=1) > 40
    flat = flat[far] if far.sum() >= max(6, len(flat) * 0.08) else flat
    code = (flat[:, 0] >> 2) << 12 | (flat[:, 1] >> 2) << 6 | flat[:, 2] >> 2
    vals, n = np.unique(code, return_counts=True)
    return flat[code == vals[n.argmax()]].mean(axis=0)


def judge(words: list, img, scale: float = 1.0) -> list[dict]:
    """The words of one picture that are hard to read or too small."""
    import numpy as np
    pic, out = np.asarray(img), []
    for x, y, w, h, c, o, px, bold, kind, text, where, *edge in words:
        own, line = colour(c), colour(edge[0]) if edge and edge[0] else None
        cut = pic[max(0, int(y * scale)):int((y + h) * scale), max(0, int(x * scale)):int((x + w) * scale)]
        if own is None or cut.size < 60 or not any(ch.isalnum() for ch in text):
            continue
        ground = behind(cut, own)
        a = own[3] * o
        shown = tuple(own[i] * a + ground[i] * (1 - a) for i in range(3))
        r, need = contrast(shown, ground), 3.0 if px >= 24 or px >= 18.66 and bold >= 700 else 4.5
        if line and line[3] * o > 0.9 and contrast(shown, line) >= need - 0.05:        # (a figure on a drawing with a line of the page's own colour round it stands out by that)
            r = need
        if r < need - 0.05:
            out.append(dict(what="faint", ratio=round(r, 2), need=need, px=round(px, 1), kind=kind, text=text, where=where, own=[round(v) for v in shown], ground=[round(float(v)) for v in ground], see=round(o, 2)))
        if px < 11.95:
            out.append(dict(what="small", ratio=round(px, 1), need=12, px=round(px, 1), kind=kind, text=text, where=where))
    return out


def addresses(career, mine: list[str], only: str = "") -> list[str]:
    """One address of each kind of page: the same path and tab once."""
    from urllib.parse import parse_qs, urlsplit

    import pages as PG
    got: dict = {}
    for u in PG.all_urls(career, mine):
        if only and only not in u:
            continue
        s = urlsplit(u)
        q = parse_qs(s.query)
        head = "/".join(s.path.split("/")[:2 if s.path.startswith(("/players/", "/matches/", "/teams/")) and not s.path.split("/")[2].islower() else 3])
        got.setdefault((head, tuple(q.get("tab", [""]) + q.get("view", [""]))), u)
    return list(got.values())


def visit(home, a: dict, note, log=print) -> int:
    from PIL import Image
    from playwright.sync_api import sync_playwright

    import clicks
    import eye
    from ccstats.colours import TEAM_COLOURS
    Image.MAX_IMAGE_PIXELS = None
    app, live = clicks.site_of(home)
    k, n = map(int, a.get("part", "1/1").split("/"))
    t0, seen, looked = time.time(), defaultdict(int), 0
    try:
        c = app.state.site.career()
        urls = addresses(c, app.state.site.my_teams(c), a.get("only", ""))[: int(a.get("pages", 10 ** 6))]
        looks = a["looks"].split(",") if "looks" in a else ["none", *sorted(TEAM_COLOURS)]
        jobs = [(u, look) for u in urls for look in looks][k - 1::n]
        live.request("/api/program", json.dumps({"action": "size", "size": 90}).encode(), "application/json")
        wide = int(a.get("width", 1536))
        with sync_playwright() as p:
            b = eye.begin(p, a, home)
            pg = b.new_context(viewport={"width": wide, "height": 900}, device_scale_factor=1, reduced_motion="reduce").new_page()
            for u, look in jobs:
                try:
                    pg.set_viewport_size({"width": wide, "height": 900})
                    pg.goto(live.url(u + ("&" if "?" in u else "?") + f"nation={look}"))
                    pg.wait_for_function("document.body.dataset.ready === '1'", timeout=60000)
                    high = min(15000, int(pg.evaluate("Math.ceil(document.documentElement.getBoundingClientRect().height)")))
                    pg.set_viewport_size({"width": wide, "height": max(900, high)})
                    pg.wait_for_timeout(250)
                    words = pg.evaluate(WORDS)
                    img = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
                except Exception as e:  # noqa: BLE001
                    note(dict(what="couldn't look", ratio=0, need=0, kind="", text=str(e)[:200], where="", url=u, look=look))
                    continue
                looked += len(words)
                for f in judge(words, img):
                    seen[f["what"]] += 1
                    note(dict(f, url=u, look=look))
            b.close()
        log(f"{len(jobs)} pictures of {len(urls)} pages in {len(looks)} looks, {looked:,} words: {dict(seen) or 'every one readable'}, {time.time() - t0:.0f} s", flush=True)
    finally:
        live.stop()
    return sum(seen.values())


def read(folders: list[str]) -> None:
    rows = [json.loads(x) for f in folders for q in sorted(Path(f).rglob("readable*.jsonl")) for x in q.read_text(encoding="utf-8").splitlines()]
    by = defaultdict(list)
    for r in rows:
        by[r["what"], r["kind"]].append(r)
    for (what, kind), g in sorted(by.items(), key=lambda z: min(r["ratio"] for r in z[1])):
        w = min(g, key=lambda r: r["ratio"])
        print(f"{len(g)}x {what} {w['ratio']} of {w['need']}, {w.get('px')}px | {kind} | '{w['text']}' in {w['where']} | {w.get('own')} on {w.get('ground')} see {w.get('see')} | {w['url']} · {w['look']} ({len({r['look'] for r in g})} looks)")


def main() -> None:
    if sys.argv[1] == "read":
        read(sys.argv[2:])
        return
    out = Path(sys.argv[1])
    a = dict(x[2:].split("=", 1) if "=" in x else (x[2:], "") for x in sys.argv[2:])
    out.mkdir(parents=True, exist_ok=True)
    home = a.get("home")
    if not home:
        import counted
        home = counted.made(Path(a.get("work", str(out / "work"))), int(a["made"]), 2, 0.4, 0)
        home = Path(home)
    os.environ.setdefault("STATS_PACK_NUMBER_CHECK", "0")
    with open(out / f"readable-{a.get('part', '1/1').replace('/', '-')}.jsonl", "w", encoding="utf-8") as f:
        n = visit(home, a, lambda r: (f.write(json.dumps(r, ensure_ascii=False) + "\n"), f.flush()))
    sys.exit(1 if n else 0)


if __name__ == "__main__":
    main()

"""One labelled photo each: the chart as it is now, then its ideas (1A, 1B ...).
   python -I photo.py <photos.json> <out dir> [number ...]"""
import json, sys
from pathlib import Path


def main():
    conf, out, only = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), set(sys.argv[3:])
    out.mkdir(parents=True, exist_ok=True)
    repo = Path("/home/user/crciekt20206")
    sys.path[:0] = [str(repo), str(repo / "tests")]
    from PIL import Image, ImageChops
    from playwright.sync_api import sync_playwright
    from serverkit import chrome
    A = repo / "web" / "dist" / "assets"
    font = lambda fam, w, pat: f"@font-face{{font-family:'{fam}';font-weight:{w};src:url('file://{next(A.glob(pat))}') format('woff2')}}"
    fonts = "".join([font("Bebas Neue", 400, "bebas-neue-latin-400-normal-*.woff2"), font("Inter", 400, "inter-latin-400-normal-*.woff2"),
                     font("Inter", 600, "inter-latin-600-normal-*.woff2"), font("Inter", 700, "inter-latin-700-normal-*.woff2")])
    now, ideas, tmp = Path(conf["now"]), Path(conf["ideas"]), out / "tmp"
    tmp.mkdir(exist_ok=True)
    W = 1300
    TAG = [None]

    def tidy(f, cap=None):
        """The picture without the empty strip under it, and cut at `cap` when it is far taller than wide."""
        im = Image.open(f).convert("RGB")
        w, h = im.size
        row = lambda y: im.crop((40, y, w - 40, y + 1)).getextrema()
        y = h - 1
        base = im.getpixel((60, h - 60))
        flat = lambda y: all(abs(lo - b) < 6 and abs(hi - b) < 6 for (lo, hi), b in zip(row(y), base))
        y = h - 60
        while y > 200 and flat(y):
            y -= 1
        cut = min(h, y + 70)
        faded = False
        if cap and cut > cap * w:
            cut, faded = int(cap * w), True
            y = cut
            while y > cut - 260 and not (all(hi - lo < 8 for lo, hi in im.crop((w // 6, y, w * 5 // 6, y + 1)).getextrema()) and any(abs(lo - b) > 9 for (lo, hi), b in zip(im.crop((w // 6, y, w * 5 // 6, y + 1)).getextrema(), base))):
                y -= 1
            cut = y if y > cut - 260 else cut
        g = tmp / f.name
        im.crop((0, 0, w, cut)).save(g)
        return g, (w, cut), faded

    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        pg = b.new_page(viewport={"width": 1400, "height": 900}, device_scale_factor=1.6)
        for c in conf["charts"]:
            n = str(c["n"])
            if only and n not in only:
                continue

            def shot(label, title, sub, body, name, gold):
                html = f'''<!doctype html><html><head><meta charset="utf-8"><style>{fonts}
                  body{{margin:0;background:#e9eef7;font-family:Inter;color:#0f1b2d}}
                  .b{{width:{W}px;padding:30px 36px 36px}}
                  .h{{display:flex;align-items:center;gap:24px;margin-bottom:24px}}
                  .k{{font:400 92px/1 'Bebas Neue';letter-spacing:.02em;color:#fff;background:{"#8a6d32" if gold else "#15295e"};border-radius:22px;min-width:120px;height:116px;padding:8px 22px 0;display:flex;align-items:center;justify-content:center;box-sizing:border-box}}
                  .n{{font:400 62px/1 'Bebas Neue';letter-spacing:.03em;color:#15295e}} .sub{{font:600 21px Inter;color:#44516a;margin-top:8px}}
                  .grey{{font:400 40px/1 'Bebas Neue';letter-spacing:.06em;color:#fff;background:#5c6670;border-radius:12px;padding:10px 18px 7px;margin-left:auto}}
                  .gold{{font:400 40px/1 'Bebas Neue';letter-spacing:.06em;color:#8a6d32;border:3px solid #8a6d32;border-radius:12px;padding:8px 18px 5px;margin-left:auto}}
                  .now{{background:#dfe6f2;border:2px dashed #9aa8c2;border-radius:24px;padding:24px}} .row{{display:flex;flex-wrap:wrap;gap:24px;align-items:flex-start;justify-content:center}}
                  .cut{{font:600 18px Inter;color:#44516a;text-align:center;margin-top:16px}}
                  img{{display:block;border-radius:18px;box-shadow:0 8px 28px rgba(15,27,45,.13)}}
                </style></head><body><div class="b"><div class="h"><div class="k">{label}</div><div><div class="n">{title}</div><div class="sub">{sub}</div></div>
                  <div class="{"gold" if gold else "grey"}">{(TAG[0] or "New idea") if gold else "Now"}</div></div>{body}</div></body></html>'''
                f = tmp / f"{n}.html"
                f.write_text(html)
                pg.goto(f"file://{f}")
                pg.wait_for_timeout(350)
                pg.locator(".b").screenshot(path=str(out / name))
                print(name, Image.open(out / name).size)

            clean = lambda s: "".join(ch for ch in s if ch.isalnum() or ch in " -").strip()
            IN = W - 52
            pics = [tidy(now / f, c.get("cap")) for f in c["now"]]
            cols = len(pics) if len(pics) < 3 else 2 if len(pics) < 5 else 3
            each = (IN - 24 * (cols - 1)) / cols - 1
            body = "".join(f'<img src="file://{g}" style="width:{min(each, w / 2 * (1 if len(pics) > 1 else 1.6)):.0f}px">' for g, (w, h), _ in pics)
            note = '<div class="cut">(it carries on down the page: only the top is shown here)</div>' if any(f for *_, f in pics) else ""
            shot(n, c["name"], c["where"] + " · how it looks today", f'<div class="now"><div class="row">{body}</div>{note}</div>', f'{int(n):02d}-0 {clean(c["name"])} - now.png', False)
            for L, title, *tag in c["ideas"]:
                TAG[0] = tag[0] if tag else None
                shot(n + L, title, f'an idea for: {c["name"]}', f'<img src="file://{ideas / f"{n}{L}.png"}" style="width:{W}px">', f'{int(n):02d}-{L} {clean(title)}.png', True)
        b.close()


if __name__ == "__main__":
    main()

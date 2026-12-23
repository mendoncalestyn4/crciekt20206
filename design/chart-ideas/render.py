"""Draws chart ideas on the live site's match page (its fonts, colours and tiles) and takes a picture of each tile.
   python -I render.py <out dir> <key> [<key> ...]"""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    out, keys = Path(sys.argv[1]), sys.argv[2:]
    repo = Path("/home/user/crciekt20206")
    sys.path[:0] = [str(repo), str(repo / "tests")]
    from serverkit import chrome
    from playwright.sync_api import sync_playwright
    out.mkdir(parents=True, exist_ok=True)
    url = (HERE.parent / "live" / "address.txt").read_text().strip()
    d, x, t = (json.loads((HERE / f).read_text()) for f in ("match.json", "context.json", "theme.json"))
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        pg = b.new_page(viewport={"width": 1480, "height": 1000}, device_scale_factor=2)
        pg.goto(url)
        pg.wait_for_function("document.body.dataset.ready === '1'", timeout=300000)
        more = {f.stem: json.loads(f.read_text()) for f in (HERE / "data").glob("*.json")}
        pass
        pg.evaluate("(m) => { window.MORE = m; }", more)
        pg.evaluate("document.getElementById('root')?.remove()")
        pg.add_script_tag(path=str(repo / "web" / "node_modules" / "echarts" / "dist" / "echarts.min.js"))
        for f in sorted((HERE / "js").glob("*.js"), key=lambda f: (f.name != "core.js", f.name)):
            pg.add_script_tag(path=str(f))
        import time; t0 = time.time()
        for k in keys:
            pg.evaluate("window.ideaErrors = []")
            pg.evaluate("([k, d, x, t]) => window.drawIdea(k, d, x, t)", [k, d, x, t])
            pg.evaluate("""() => Promise.all([...new Set([...document.querySelectorAll('#ideas image')].map((i) => i.getAttribute('href')))].map((h) => new Promise((ok) => { const i = new Image(); i.onload = i.onerror = ok; i.src = h; })))""")
            pg.wait_for_timeout(500)
            errs = pg.evaluate("window.ideaErrors")
            if errs:
                print("ERROR", errs)
            pg.locator("#idea-tile").screenshot(path=str(out / f"{k}.png"))
            print(k, "drawn")
        b.close()


if __name__ == "__main__":
    main()

"""Opens pages of the running private copy, keeps every answer the page asked for (data/<key>.json) and takes the pictures of
the tiles named.   python -I capture.py <address.txt> <data dir> <now dir> key=url[=tile part~picture name;...] ..."""
import json, sys
from pathlib import Path
def main():
    sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests"]
    from serverkit import chrome
    from playwright.sync_api import sync_playwright
    base = Path(sys.argv[1]).read_text().strip().rstrip("/"); data, now = Path(sys.argv[2]), Path(sys.argv[3]); data.mkdir(exist_ok=True); now.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
        pg = b.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=2)
        pg.add_init_script("try { localStorage.setItem('site-size', '90') } catch (e) {}")
        for a in sys.argv[4:]:
            key, url, shots = (a.split("^") + ["", ""])[:3]
            got = {}
            def keep(r, got=got):
                try:
                    if "/api/" in r.url and "logo" not in r.url and r.status == 200 and "json" in (r.headers.get("content-type") or ""): got[r.url.split("/api/", 1)[1]] = r.json()
                except Exception: pass
            pg.on("response", keep)
            try:
                pg.goto(base + url); pg.wait_for_function("document.body.dataset.ready === '1'", timeout=150000); pg.wait_for_function("(window.chartsDrawing ?? 0) === 0", timeout=20000); pg.wait_for_timeout(600)
            except Exception as e: print(key, "NOT OPENED", str(e)[:120]); pg.remove_listener("response", keep); continue
            pg.remove_listener("response", keep)
            (data / f"{key}.json").write_text(json.dumps(got)); print(key, {k[:70]: len(json.dumps(v)) for k, v in got.items() if len(json.dumps(v)) > 3000})
            for s in filter(None, shots.split(";")):
                part, name = s.split("~"); t = pg.locator(".t").filter(has=pg.locator(".tl", has_text=part)).first
                if not t.count(): print("   NO TILE", part, "|", [x[:50] for x in pg.locator(".tl").all_inner_texts()]); continue
                t.scroll_into_view_if_needed(timeout=5000); pg.wait_for_timeout(200); t.screenshot(path=str(now / f"{name}.png"))
        b.close()
if __name__ == "__main__": main()

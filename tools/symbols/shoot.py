"""shoot.py OUTDIR SVG… : the drawings as pictures 1000 wide, for trace.py."""
import base64, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE = Path(__file__).resolve().parent
face = base64.b64encode(next((HERE.parent.parent / "web/node_modules/@fontsource/bebas-neue/files").glob("bebas-neue-latin-400-normal.woff2")).read_bytes()).decode()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None); g = b.new_page(viewport={"width": 1000, "height": 1000}); os.makedirs(sys.argv[1], exist_ok=True)
    for f in sys.argv[2:]:
        g.set_content(f"<style>@font-face{{font-family:'Bebas Neue';src:url(data:font/woff2;base64,{face})}}body{{margin:0}}svg{{display:block}}</style>" + Path(f).read_text(encoding="utf-8"))
        g.evaluate("document.fonts.load('40px \"Bebas Neue\"')"); g.wait_for_timeout(60); g.screenshot(path=f"{sys.argv[1]}/{Path(f).stem}.png", omit_background=True)
    b.close()

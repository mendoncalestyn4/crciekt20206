"""The site's own symbols (Set 3, the owner's pick of 30 December): every emoji the site writes has its drawing in the font, in every letter type and weight, and nothing falls back on the PC's own."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = json.loads((ROOT / "tools/symbols/names.json").read_text(encoding="utf-8"))
DRAWN = {ord(c[0]) for v in NAMES.values() for c in v}
PLAIN = {ord(c) for c in "✓✔✕✗✎★☆▶◀❚●○■□▲▼◆"}          # (marks in the colour of the words beside them: the letters' own)
FACES = re.findall(r"@font-face \{(.*?)\}", (ROOT / "web/src/fonts.css").read_text(encoding="utf-8"), re.S)


def _written():
    for folder, kinds in (("web/src", ("*.ts", "*.tsx", "*.css")), ("server", ("*.py",)), ("ccstats", ("*.py",))):
        for kind in kinds:
            for f in (ROOT / folder).rglob(kind):
                yield f, f.read_text(encoding="utf-8")


def test_every_symbol_written_has_its_drawing():
    miss = {}
    for f, text in _written():
        for c in re.findall("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u231A-\u231B\u2328\u23E9-\u23FF]", text):
            if ord(c) not in DRAWN and ord(c) not in PLAIN:
                miss.setdefault(c, set()).add(f.name)
        miss.update({c: {f.name} for c in re.findall("(.)\ufe0f", text) if ord(c) not in DRAWN})          # (anything asked for as a picture: "↩️" and "ℹ️" were left to the PC)
        assert "\u200d" not in text or not re.search("[\U0001F000-\U0001FAFF]\u200d", text), f"{f.name}: a symbol joined from two can't be drawn by the font"
    assert not miss, f"no drawing for {miss}: draw it in tools/symbols/draw.py, name it in names.json, run make.sh"


def test_the_symbols_are_part_of_every_letter_type_and_weight():
    said = lambda f, k: re.search(rf"{k}: ([^;]+);", f)[1]          # noqa: E731
    letters = {(said(f, "font-family"), said(f, "font-weight")) for f in FACES if "symbols" not in f}
    symbols = [f for f in FACES if "symbols" in f]
    assert {(said(f, "font-family"), said(f, "font-weight")) for f in symbols} == letters and len(symbols) == len(letters)
    for f in symbols:
        has = set()
        for part in said(f, "unicode-range").replace("U+", "").split(","):
            a, _, b = part.partition("-")
            has |= set(range(int(a, 16), int(b or a, 16) + 1))
        assert has == DRAWN | {0xFE0F}


def test_the_symbols_come_from_the_font_in_the_browser(tmp_path):
    from playwright.sync_api import sync_playwright

    from tests.test_web import CHROME
    font = (ROOT / "web/src/fonts/symbols.woff2")
    chars = [c for v in NAMES.values() for c in v]
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {}))
        g = b.new_page()
        page = tmp_path / "p.html"
        page.write_text(f"<meta charset=utf-8><style>@font-face{{font-family:Sy;src:url('{font.as_uri()}')}}</style><p style='font:20px Sy'>x</p>", encoding="utf-8")
        g.goto(page.as_uri())
        got = g.evaluate("""async (cs) => { const f = await document.fonts.load('100px Sy', cs.join('')); const x = document.createElement('canvas').getContext('2d', {willReadFrequently: true}); x.canvas.width = x.canvas.height = 160;
            return [f.length, cs.map((c) => { x.font = '100px Sy'; x.clearRect(0, 0, 160, 160); x.fillStyle = '#000'; x.fillText(c, 10, 120);
              const d = x.getImageData(0, 0, 160, 160).data, seen = new Set(); for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 250) seen.add(`${d[i] >> 5},${d[i + 1] >> 5},${d[i + 2] >> 5}`);
              return [x.measureText(c).width, seen.size]; })]; }""", chars)
        b.close()
    assert got[0] == 1
    assert not [(c, w, n) for c, (w, n) in zip(chars, got[1]) if abs(w - 123) > .5 or n < 3], "a symbol without its drawing, or in one colour"

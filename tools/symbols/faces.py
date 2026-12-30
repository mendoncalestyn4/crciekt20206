"""faces.py : the symbols' part of web/src/fonts.css, from names.json: one @font-face for each letter type and weight the site has (run by make.sh)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
names = json.loads((ROOT / "tools/symbols/names.json").read_text(encoding="utf-8"))
have = sorted({ord(c[0]) for v in names.values() for c in v} | {0xFE0F})
parts, i = [], 0
while i < len(have):
    j = i
    while j + 1 < len(have) and have[j + 1] == have[j] + 1:
        j += 1
    parts.append(f"U+{have[i]:04X}" if i == j else f"U+{have[i]:04X}-{have[j]:04X}")
    i = j + 1
css = ROOT / "web/src/fonts.css"
MARK = "\n/* The site's own symbols"
letters = css.read_text(encoding="utf-8").split(MARK)[0].rstrip() + "\n"
out = letters + MARK + """ (Set 3, the owner's pick of 30 December: 2D drawings with one clean ink line), as a font of layers in colour: every 🏆, 🎯 and ⚠️ on the site, in its words, headings and charts,
   is drawn with it: the same on every PC, sharp at any size, offline. Made by tools/symbols/make.sh; the letters from U+E001 on are the ones no other font has (kit/sym.tsx). Part of each of the
   three families, once for every weight they come in, so nothing has to name it (a weight of its own would be left out by the browser). */
"""
for family, weight in dict.fromkeys(re.findall(r"font-family: '([^']+)';.*?font-weight: (\d+);", letters, re.S)):
    out += (f"@font-face {{\n  font-family: '{family}';\n  font-style: normal;\n  font-display: block;\n  font-weight: {weight};\n"
            f"  src: url(./fonts/symbols.woff2) format('woff2');\n  unicode-range: {','.join(parts)};\n}}\n")
css.write_text(out, encoding="utf-8")
print(len(have) - 1, "symbols in", out.count("symbols.woff2"), "faces")

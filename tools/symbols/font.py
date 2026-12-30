"""font.py OUT.woff2 LAYERS.json… : the symbols of Set 3 as a font of layers in colour (COLR, version 0): every browser the site runs in draws it, sharp at any size, the same on every PC."""
import sys, json, re
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.colorLib.builder import buildCOLR, buildCPAL
NAMES = json.load(open(sys.argv[2], encoding="utf-8"))                 # {name: [characters]}
L = {}
for f in sys.argv[3:]: L.update(json.load(open(f, encoding="utf-8")))
EM, WIDE, SIZE = 1000, 1230, 1130                    # a symbol a little bigger than the letters beside it, as Windows draws them
LOW, SIDE = -215, (WIDE - SIZE) // 2                 # (where its lowest line is: the middle of the symbol on the middle of the capitals)
def draw(pen, d):
    k = SIZE / 1000; p = lambda a, b: (SIDE + float(a) * k, LOW + SIZE - float(b) * k)
    for m in re.finditer(r"([MLCZ])([^MLCZ]*)", d):
        n = [float(x) for x in m[2].split()]; q = [p(n[i], n[i + 1]) for i in range(0, len(n), 2)]
        if m[1] == "M": pen.moveTo(q[0])
        elif m[1] == "L": pen.lineTo(q[0])
        elif m[1] == "C": pen.curveTo(*q)
        else: pen.closePath()
glyphs, adv, cmap, layers, pal = {".notdef": TTGlyphPen(None).glyph()}, {".notdef": WIDE}, {}, {}, []
order = [".notdef"]
nul = TTGlyphPen(None).glyph()
order += ["space", "vs"]; glyphs["space"] = nul; adv["space"] = 300; cmap[0x20] = "space"; glyphs["vs"] = nul; adv["vs"] = 0; cmap[0xFE0F] = "vs"
for name, chars in NAMES.items():
    base = "i_" + name; order.append(base); lay = []
    for i, (c, d) in enumerate(L[name]):
        g = f"{base}.{i}"; t = TTGlyphPen(None); draw(Cu2QuPen(t, 1.2, reverse_direction=True), d); glyphs[g] = t.glyph(); adv[g] = WIDE; order.append(g)
        if c not in pal: pal.append(c)
        lay.append((g, pal.index(c)))
    t = TTGlyphPen(None); draw(Cu2QuPen(t, 1.2, reverse_direction=True), L[name][0][1]); glyphs[base] = t.glyph(); adv[base] = WIDE; layers[base] = lay
    for ch in chars: cmap[ord(ch[0])] = base
fb = FontBuilder(EM, isTTF=True); fb.setupGlyphOrder(order); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
fb.setupHorizontalMetrics({g: (adv[g], getattr(fb.font["glyf"][g], "xMin", 0) or 0) for g in order}); fb.setupHorizontalHeader(ascent=950, descent=-250)
fb.setupNameTable(dict(familyName="Stats Pack Symbols", styleName="Regular", uniqueFontIdentifier="stats-pack-symbols", fullName="Stats Pack Symbols", psName="StatsPackSymbols-Regular", version="Version 1.0"))
fb.setupOS2(sTypoAscender=950, sTypoDescender=-250, usWinAscent=1000, usWinDescent=300); fb.setupPost()
f = fb.font; f["COLR"] = buildCOLR(layers, version=0); f["CPAL"] = buildCPAL([[tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,) for c in pal]])
f.flavor = "woff2"; f.save(sys.argv[1]); import os; print(len(NAMES), "symbols", len(order), "shapes", len(pal), "colours", os.path.getsize(sys.argv[1]) // 1024, "KB")

"""draw.py OUTDIR [name …]: the smaller symbols of Set 3, drawn like the pictures: flat colours, a darker side at the lower right, one clean ink line. Each in a 100 x 100 box, as an SVG."""
import sys, os
INK, W = "#1a2036", 3.2
C = dict(red=("#cf2420", "#981a17"), blue=("#2158cb", "#163c90"), gold=("#f5b62d", "#bb881d"), green=("#23914f", "#17683a"), white=("#f7f7f3", "#cdd1da"), grey=("#b0bacb", "#8490a6"),
         brown=("#6a3a1c", "#472510"), wood=("#dba662", "#ad7c3f"), orange=("#f27022", "#bb4f12"), purple=("#5f39bd", "#41258a"), sky=("#93baf0", "#6590d4"), ink=("#2b3350", "#1a2036"), cream=("#f3e2b9", "#d3bb84"), ice=("#8fd3f2", "#5aa6d0"), bronze=("#d08546", "#9c5c2a"), silver=("#cfd6e2", "#97a2b5"), pink=("#ef7f93", "#c05568"))
n = 0
def circ(x, y, r, ry=None): ry = ry or r; return f"M{x-r} {y}A{r} {ry} 0 1 1 {x+r} {y}A{r} {ry} 0 1 1 {x-r} {y}Z"
def rect(x, y, w, h, r=0): return f"M{x+r} {y}H{x+w-r}Q{x+w} {y} {x+w} {y+r}V{y+h-r}Q{x+w} {y+h} {x+w-r} {y+h}H{x+r}Q{x} {y+h} {x} {y+h-r}V{y+r}Q{x} {y} {x+r} {y}Z"
def poly(*p): return "M" + "L".join(f"{a} {b}" for a, b in p) + "Z"
def s(d, c, dx=6, dy=5, w=W, turn=""):
    """A shape: the dark tone, the light one moved up and to the left inside it, the ink line round it."""
    global n; n += 1; a, b = C[c]
    return (f'<g{f" transform={chr(34)}{turn}{chr(34)}" if turn else ""}><clipPath id="c{n}"><path d="{d}"/></clipPath><path d="{d}" fill="{b}"/><g clip-path="url(#c{n})"><path d="{d}" fill="{a}" transform="translate({-dx} {-dy})"/></g>'
            f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{w}" stroke-linejoin="round"/></g>')
def f(d, c): return f'<path d="{d}" fill="{c}"/>'
def l(d, c=INK, w=W, cap="round"): return f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="{cap}" stroke-linejoin="round"/>'
def t(x, y, words, size, c="#fff", extra=""): return f'<text x="{x}" y="{y}" font-family="Bebas Neue" font-size="{size}" text-anchor="middle" fill="{c}" {extra}>{words}</text>'
WH = "#f7f7f3"
def lens(flip): return f'<g{" transform=%stranslate(100 0) scale(-1 1)%s" % (chr(34), chr(34)) if flip else ""}>' + s(rect(-7, 0, 14, 42, 5), "wood", 4, 0, turn="translate(62 62) rotate(-45)") + s(circ(40, 40, 32), "grey", 0, 0) + s(circ(40, 40, 23), "sky", 6, 6) + "</g>"
def face(mouth, eyes="", c="gold"): return s(circ(50, 50, 44), c, 6, 6) + (eyes or f(circ(34, 40, 5.5, 7.5), INK) + f(circ(66, 40, 5.5, 7.5), INK)) + mouth
def ball(c): return s(circ(50, 50, 40), c, 8, 8)
def medal(c, words): return s(poly((14, 4), (38, 4), (56, 42), (38, 52)), "red", 4, 0) + s(poly((86, 4), (62, 4), (44, 42), (62, 52)), "blue", 4, 0) + s(circ(50, 64, 31), c, 6, 6) + l(circ(50, 64, 23), C[c][1], 2.6) + t(50, 80, words, 44, INK)
def bars(c, tops, line, head):
    o = "".join(s(rect(8 + 22 * i, y, 18, 90 - y, 2), k, 4, 0) for i, (y, k) in enumerate(zip(tops, ("blue", "blue", "blue", c))))
    return o + l(line, INK, 12) + l(line, C["gold"][0], 6.5) + s(head, "gold", 3, 2)
D = {
 "new": s(rect(3, 22, 94, 56, 12), "blue", 4, 6) + t(50, 67.5, "NEW", 51, WH),
 "hourglass": s(poly((22, 12), (78, 12), (74, 34), (56, 50), (74, 66), (78, 88), (22, 88), (26, 66), (44, 50), (26, 34)), "ice", 8, 3) + f("M30 32H70L52 47V68L70 84H30L48 68V47Z", C["gold"][0]) + s(rect(14, 3, 72, 12, 4), "brown", 5, 3) + s(rect(14, 85, 72, 12, 4), "brown", 5, 3),
 "green_dot": ball("green"), "red_dot": ball("red"), "orange_dot": ball("orange"), "blue_dot": ball("blue"), "white_dot": ball("white"),
 "bad": s(poly(*[(50 + a, 50 + b) for a, b in ((0, -16), (24, -40), (40, -24), (16, 0), (40, 24), (24, 40), (0, 16), (-24, 40), (-40, 24), (-16, 0), (-40, -24), (-24, -40))]), "red", 5, 5, 4),
 "worried": face(s(rect(24, 58, 52, 20, 9), "white", 0, 0) + l("M37 58V78M50 58V78M63 58V78M24 68H76", INK, 2)),
 "smile": face(l("M28 60Q50 84 72 60", INK, 5) + "", f(circ(34, 40, 5.5, 7.5), INK) + f(circ(66, 40, 5.5, 7.5), INK) + f(circ(22, 58, 6, 4), "#e98a4a") + f(circ(78, 58, 6, 4), "#e98a4a")),
 "shocked": s(circ(50, 50, 44), "gold", 6, 6) + f("M8 38Q50 -14 92 38Q50 22 8 38Z", "#6590d4") + f(circ(33, 44, 8.5, 10), WH) + f(circ(67, 44, 8.5, 10), WH) + l(circ(33, 44, 8.5, 10), INK, 2) + l(circ(67, 44, 8.5, 10), INK, 2) + f(circ(33, 45, 3.5), INK) + f(circ(67, 45, 3.5), INK) + f(circ(50, 74, 10, 13), INK),
 "clipboard": s(rect(14, 10, 72, 87, 7), "brown", 5, 3) + s(rect(22, 20, 56, 70, 2), "white", 5, 4) + s(rect(33, 3, 34, 17, 5), "grey", 3, 3) + "".join(l(f"M31 {y}H{x}", INK, 4) for y, x in ((36, 69), (49, 64), (62, 69), (75, 55))),
 "partners": s("M4 30L26 22L44 32L62 24L96 34V62L82 66L60 86Q50 92 42 84L18 64L4 62Z", "wood", 4, 6) + s(poly((2, 24), (20, 20), (24, 66), (4, 70)), "blue", 4, 0) + s(poly((98, 24), (80, 20), (76, 66), (96, 70)), "red", 4, 0) + l("M44 32L34 50Q42 58 52 46L74 68M62 74L50 62M52 82L40 70", INK, 3),
 "next": s(rect(5, 5, 90, 90, 16), "blue", 6, 6) + f("M20 27L47 50L20 73ZM45 27L72 50L45 73Z", WH) + f(rect(73, 27, 8, 46, 1), WH),
 "flag": l("M20 6V97", INK, 9) + l("M20 7V96", C["wood"][0], 4) + s("M22 8Q40 0 58 9T94 10V58Q76 66 58 57T22 56Z", "white", 0, 0) + "".join(f(rect(22 + 18 * i + 1, (8, 25, 41)[j] + (0, 0, -1)[j], 17, 16), INK) for i in range(4) for j in range(3) if (i + j) % 2 == 0) + l("M22 8Q40 0 58 9T94 10V58Q76 66 58 57T22 56Z", INK, 3),
 "pin": s("M50 97Q18 58 18 36A32 32 0 1 1 82 36Q82 58 50 97Z", "red", 8, 3) + s(circ(50, 36, 13), "white", 3, 3),
 "bin": s(poly((20, 26), (80, 26), (73, 96), (27, 96)), "grey", 8, 0) + l("M38 40L41 84M50 40V84M62 40L59 84", INK, 4) + s(rect(12, 13, 76, 14, 5), "grey", 4, 4) + l("M38 12V5H62V12", INK, 5),
 "going_down": bars("red", (24, 38, 54, 68), "M8 12Q30 16 42 32T78 56", poly((95, 66), (70, 65), (84, 45))),
 "look": lens(False), "look2": lens(True),
 "point": s("M4 34H22V84H4Z", "blue", 4, 4) + s("M22 38L44 22Q50 16 56 22Q58 28 50 38H90Q98 38 98 46Q98 54 90 54H64Q72 56 71 62Q70 68 64 68Q68 72 66 76Q63 80 58 80Q60 86 54 88H36L22 80Z", "wood", 4, 5) + l("M50 54H64M50 68H64M48 80H58", INK, 2.6),
 "pencil": s(poly((8, 92), (16, 66), (34, 84)), "cream", 3, 3) + s(poly((16, 66), (64, 18), (82, 36), (34, 84)), "gold", 9, -3) + s(poly((64, 18), (71, 11), (89, 29), (82, 36)), "grey", 3, 2) + s("M71 11L76 6Q81 2 86 7L93 14Q98 19 94 24L89 29Z", "pink", 3, 2) + f(poly((8, 92), (12, 79), (21, 88)), INK) + l("M73 27L25 75", C["gold"][1], 3),
 "broom": s(rect(-4.5, -58, 9, 66, 4), "wood", 4, 0, turn="translate(56 54) rotate(38)") + s("M-13 0H13L22 36H-22Z", "gold", 7, 0, turn="translate(48 60) rotate(38)") + l("M-9 6L-13 32M0 6V33M9 6L13 32", INK, 2.6).replace("<path", '<path transform="translate(48 60) rotate(38)"') + s(rect(-15, -7, 30, 11, 3), "red", 4, 2, turn="translate(48 60) rotate(38)"),
 "gift": s(rect(12, 42, 76, 54, 4), "red", 6, 4) + s(rect(5, 28, 90, 18, 4), "red", 5, 4) + f(rect(42, 30, 16, 64), C["gold"][0]) + l("M42 30V94M58 30V94", INK, 2.6) + s("M50 28Q26 28 22 16Q24 2 38 8Q48 14 50 28Q52 14 62 8Q76 2 78 16Q74 28 50 28Z", "gold", 4, 3),
 "scroll": s("M22 12H78Q90 12 90 24V32H74V78Q74 92 60 92H18Q32 90 32 78V24Q32 12 22 12Z", "cream", 5, 4) + s("M8 78H60Q60 92 70 92H20Q8 92 8 78Z", "cream", 3, 3) + "".join(l(f"M41 {y}H{x}", C["brown"][0], 4) for y, x in ((30, 66), (43, 66), (56, 60))),
 "news": s(rect(6, 14, 88, 74, 5), "white", 6, 5) + t(50, 36, "NEWS", 25, INK) + s(rect(15, 44, 32, 34, 2), "sky", 6, 6) + "".join(l(f"M56 {y}H{x}", INK, 4) for y, x in ((47, 85), (57, 85), (67, 85), (77, 74))),
 "coin": s(circ(50, 50, 44), "gold", 6, 6) + l(circ(50, 50, 34), C["gold"][1], 3.2) + s(rect(-6, -26, 12, 38, 3), "wood", 4, 0, turn="translate(50 50) rotate(35)") + s(rect(-3, 12, 6, 17, 2), "red", 2, 0, turn="translate(50 50) rotate(35)") + s(circ(64, 64, 8), "red", 2, 2),
 "against": "".join(s("M-5 -46L0 -54L5 -46V14H-5Z", "silver", 4, 0, turn=f"translate(50 54) rotate({a})") + s(rect(-15, 13, 30, 8, 3), "gold", 3, 2, turn=f"translate(50 54) rotate({a})") + s(rect(-4.5, 21, 9, 21, 3), k, 3, 0, turn=f"translate(50 54) rotate({a})") for a, k in ((45, "blue"), (-45, "red"))),
 "egg": s("M50 5C72 5 88 40 88 62A38 34 0 0 1 12 62C12 40 28 5 50 5Z", "cream", 8, 7),
 "hundred": t(50, 68, "100", 66, C["red"][0], f'stroke="{INK}" stroke-width="7" stroke-linejoin="round" paint-order="stroke" transform="rotate(-6 50 50)"') + l("M14 83L86 73", INK, 9) + l("M14 83L86 73", C["red"][0], 4.5) + l("M30 95L80 87", INK, 8) + l("M30 95L80 87", C["red"][0], 3.8),
 "ten": s(rect(4, 4, 92, 92, 16), "blue", 6, 6) + t(50, 75, "10", 74, WH),
 "diamond": s(poly((50, 4), (96, 50), (50, 96), (4, 50)), "orange", 6, 6),
 "bag": l("M36 26V12H64V26", INK, 7) + s(rect(8, 24, 84, 68, 9), "wood", 6, 5) + s(rect(22, 24, 11, 68), "brown", 3, 0) + s(rect(67, 24, 11, 68), "brown", 3, 0) + s(rect(41, 48, 18, 13, 3), "gold", 3, 3),
 "door": s(rect(16, 3, 68, 94, 3), "brown", 0, 0) + s(rect(24, 11, 52, 86), "wood", 7, 0) + l(rect(33, 20, 34, 26), C["wood"][1], 4) + l(rect(33, 56, 34, 30), C["wood"][1], 4) + s(circ(67, 53, 5), "gold", 2, 2, 2.6),
 "thumb": s(rect(4, 42, 20, 50, 4), "blue", 4, 4) + s("M24 48L44 26Q46 6 54 5Q66 6 62 24L58 38H86Q95 39 94 48Q93 54 88 55Q94 60 91 66Q89 71 84 71Q88 76 84 81Q82 85 77 85Q78 92 70 93H42Q32 93 24 86Z", "wood", 5, 6) + l("M70 55H86M68 71H83M66 85H76", INK, 2.6),
 "cold": "".join(l("M50 50V7M50 24L38 13M50 24L62 13M50 36L42 29M50 36L58 29", INK, 11).replace("<path", f'<path transform="rotate({60*k} 50 50)"') for k in range(6)) + "".join(l("M50 50V7M50 24L38 13M50 24L62 13M50 36L42 29M50 36L58 29", C["ice"][0], 5.4).replace("<path", f'<path transform="rotate({60*k} 50 50)"') for k in range(6)),
 "party": s(poly((8, 94), (28, 38), (64, 74)), "gold", 9, 0) + l("M22 56L46 80M15 74L28 87", C["red"][0], 5) + l(poly((8, 94), (28, 38), (64, 74))) + s("M28 38Q36 30 52 46T64 74Q56 78 40 62T28 38Z", "brown", 0, 0) + "".join(l(d, INK, 8.5) + l(d, C[k][0], 4) for d, k in (("M46 40Q38 22 52 8", "blue"), ("M58 46Q66 28 90 28", "red"), ("M64 58Q82 50 94 64", "green"))) + s(circ(72, 12, 5), "gold", 1, 1, 2.4) + s(circ(28, 18, 5), "red", 1, 1, 2.4) + s(circ(86, 84, 5), "blue", 1, 1, 2.4) + s(circ(76, 44, 4.5), "gold", 1, 1, 2.4),
 "key": s("M42 58L52 48L92 88V97H78V88H69V79H60Z", "gold", 2, 5) + f'<path d="{circ(32, 32, 28)}{circ(27, 27, 9)}" fill="{C["gold"][1]}" fill-rule="evenodd"/><clipPath id="ky"><path d="{circ(32, 32, 28)}"/></clipPath><g clip-path="url(#ky)"><path d="{circ(27, 27, 28)}{circ(27, 27, 9)}" fill="{C["gold"][0]}" fill-rule="evenodd"/></g>' + l(circ(32, 32, 28)) + l(circ(27, 27, 9)),
 "ruler": s(rect(-50, -15, 100, 30, 3), "gold", 0, 7, turn="translate(50 50) rotate(-45)") + "".join(l(f"M{-40 + 10 * i} -15V{-1 if i % 2 else -6}", INK, 3).replace("<path", '<path transform="translate(50 50) rotate(-45)"') for i in range(9)),
 "rain": "".join(l(d, INK, 9) + l(d, C["blue"][0], 4.6) for d in ("M30 74L23 93", "M52 74L45 95", "M74 74L67 93")) + s("M24 68Q4 66 5 48Q7 32 24 33Q28 8 52 8Q74 9 78 30Q96 31 96 50Q95 67 77 68Z", "grey", 6, 7),
 "first": medal("gold", "1"), "second": medal("silver", "2"), "third": medal("bronze", "3"),
 "down": s(poly((6, 18), (94, 18), (50, 92)), "red", 7, 4),
 "paint": s("M50 6C78 6 97 24 97 46C97 64 82 66 70 64C60 63 58 70 62 77C66 86 60 95 48 95C22 95 4 74 4 50C4 24 24 6 50 6Z", "wood", 6, 6) + "".join(s(circ(x, y, 8), k, 2, 2, 2.6) for x, y, k in ((28, 36, "red"), (52, 24, "gold"), (76, 38, "green"), (24, 62, "blue"), (43, 76, "white"))),
 "post": s("M6 38Q6 20 24 20H72Q94 20 94 40V74H6Z", "blue", 5, 5) + s("M6 38Q6 20 24 20Q42 20 42 38V74H6Z", "ink", 0, 0) + s(poly((12, 46), (52, 46), (52, 68), (12, 68)), "white", 4, 3) + l("M12 46L32 59L52 46", INK, 2.8) + s(rect(44, 74, 12, 23), "brown", 4, 0) + l("M70 42V10", INK, 6) + s(rect(69, 6, 20, 13, 2), "red", 3, 3),
 "again": "".join(f'<g transform="rotate({a} 50 50)">' + s("M8 52V44Q8 22 30 22H62V8L92 30L62 52V38H32Q24 38 24 46V52Z", "blue", 2, 5) + "</g>" for a in (0, 180)),
 "keyboard": s(rect(3, 22, 94, 58, 8), "white", 4, 5) + "".join(f(rect(11 + 13.4 * i, y, 9.5, 9.5, 2), C["ink"][0]) for i in range(6) for y in (31, 44)) + f(rect(11, 58, 9.5, 11, 2), C["ink"][0]) + f(rect(24.4, 58, 49.8, 11, 2), C["ink"][0]) + f(rect(78, 58, 9.5, 11, 2), C["red"][0]),
 "strong": l("M20 50H80", INK, 13) + l("M20 50H80", C["silver"][0], 6.5) + "".join(s(rect(x, y, w, 100 - 2 * y, 4), k, 4, 5) for x, y, w, k in ((15, 14, 15, "red"), (70, 14, 15, "red"), (4, 27, 12, "ink"), (84, 27, 12, "ink"))),
 "right": s(poly((6, 34), (52, 34), (52, 12), (95, 50), (52, 88), (52, 66), (6, 66)), "blue", 4, 6),
 "world": s(circ(50, 50, 45), "blue", 7, 7) + '<clipPath id="wd"><path d="' + circ(50, 50, 43.4) + '"/></clipPath><g clip-path="url(#wd)">' + "".join(f(d, C["green"][0]) + l(d, INK, 2.4) for d in ("M10 26Q26 6 48 10Q54 18 44 24Q48 32 38 36Q36 46 26 42Q14 40 10 26Z", "M32 52Q46 50 52 62Q50 74 42 80Q40 92 34 92Q28 74 30 64Z", "M60 20Q78 12 92 30Q98 46 88 52Q84 64 78 58Q72 62 72 74Q64 78 62 62Q54 54 58 42Q66 38 60 30Z")) + "</g>" + l(circ(50, 50, 45)),
 "link": "".join(f'<g transform="translate({x} {y}) rotate(-45)">' + l(rect(-24, -13, 48, 26, 13), INK, 15) + l(rect(-24, -13, 48, 26, 13), C[k][0], 8) + "</g>" for x, y, k in ((35, 65, "grey"), (65, 35, "blue"))) + '<g transform="translate(35 65) rotate(-45)">' + l("M6 -13H11Q24 -13 24 0", INK, 15, "butt") + l("M4 -13H11Q24 -13 24 2", C["grey"][0], 8, "butt") + "</g>",
 "bench": l("M18 60V94M82 60V94", INK, 10) + l("M18 60V93M82 60V93", C["grey"][0], 4.5) + l("M18 14V60M82 14V60", INK, 9) + s(rect(5, 14, 90, 15, 4), "wood", 4, 5) + s(rect(5, 34, 90, 15, 4), "wood", 4, 5) + s(rect(2, 56, 96, 15, 4), "wood", 4, 5),
 "info": s(circ(50, 50, 45), "blue", 8, 8) + f(circ(50, 28, 7), WH) + f(rect(43, 41, 14, 37, 4), WH),
 "bounce": s("M8 40L40 10V28H62Q92 28 92 58Q92 88 62 88H30V70H60Q72 70 72 58Q72 48 60 48H40V70Z", "blue", 4, 6),
 "crown": s("M12 86L4 30L30 52L50 14L70 52L96 30L88 86Z", "gold", 7, 5) + s(rect(11, 78, 78, 14, 4), "gold", 5, 5) + "".join(s(circ(x, y, 7), k, 2, 2, 2.8) for x, y, k in ((6, 26, "blue"), (50, 12, "red"), (94, 26, "blue"))),
 "ball": s(circ(50, 50, 45), "red", 8, 8) + l("M36 10Q58 50 36 90", WH, 4) + "".join(l(d, WH, 3) for d in ("M31 22L45 18", "M37 36L51 34", "M39 50H53", "M37 64L51 66", "M31 78L45 82")),
 "coach": s(circ(38, 62, 30), "red", 6, 6) + s(poly((38, 32), (92, 32), (92, 52), (66, 52)), "red", 4, 5) + s(circ(38, 62, 12), "white", 3, 3) + l("M52 24L48 8M66 22L70 8M80 26L90 14", INK, 5),
}
if __name__ == "__main__":
    o = sys.argv[1]; os.makedirs(o, exist_ok=True); want = sys.argv[2:] or list(D)
    for k in want: open(f"{o}/{k}.svg", "w", encoding="utf-8").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-3 -3 106 106">{D[k]}</svg>')
    print(len(want))

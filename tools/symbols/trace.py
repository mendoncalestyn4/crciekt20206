"""trace.py OUT.json PNG… : a flat drawing (PNG with a see-through ground) as layers of one colour each, curves in a 1000 x 1000 box: [[colour, svg path], …], bottom first."""
import sys, json, os
import numpy as np, potrace
from PIL import Image
from scipy import ndimage as nd
BIG = 1000
def layers(png, most=14, ink_more=3, speck=260):
    im = Image.open(png).convert("RGBA"); a0 = np.asarray(im)[..., 3] > 60; y, x = np.flatnonzero(a0.any(1)), np.flatnonzero(a0.any(0)); w, h = x[-1] - x[0] + 1, y[-1] - y[0] + 1
    z = int(max(w, h) * 1.02); box = Image.new("RGBA", (z, z), (0, 0, 0, 0)); box.paste(im.crop((x[0], y[0], x[-1] + 1, y[-1] + 1)), ((z - w) // 2, (z - h) // 2)); im = box.resize((BIG, BIG), Image.LANCZOS)
    a = np.asarray(im).astype(float); rgb, al = a[..., :3], a[..., 3]
    solid = al > 128
    # the colours: of the pixels in flat places, those the same as their neighbours
    g = sum(np.hypot(nd.sobel(rgb[..., k], 0), nd.sobel(rgb[..., k], 1)) for k in range(3))
    flat = solid & (g < 60) & (al > 250)
    q = (rgb[flat] // 12).astype(int); key = q[:, 0] * 10000 + q[:, 1] * 100 + q[:, 2]
    v, n = np.unique(key, return_counts=True); o = np.argsort(-n)
    cols = []
    for i in o:
        if n[i] < 120 or len(cols) >= most: break
        c = rgb[flat][key == v[i]].mean(0)
        if all(np.abs(c - d).sum() > 42 for d in cols): cols.append(c)
    cols = np.array(cols)
    d = ((rgb[:, :, None, :] - cols[None, None]) ** 2).sum(-1); lab = d.argmin(-1); lab[~solid] = -1
    # specks of a middle colour along an edge go to the bigger side
    for k in range(len(cols)):
        m = lab == k; core = nd.binary_opening(m, iterations=2); keep = nd.binary_dilation(core, iterations=4) & m; lab[m & ~keep] = -2
    bad = lab == -2
    if bad.any():
        ix = nd.distance_transform_edt(bad | (lab == -1), return_distances=False, return_indices=True); lab[bad] = lab[tuple(i[bad] for i in ix)]
    lum = cols @ [.3, .59, .11]; ink = int(lum.argmin()); order = [k for k in np.argsort(-np.bincount(lab[lab >= 0], minlength=len(cols))) if k != ink]
    out = []
    def add(m, c):
        if m.sum() < 40: return
        b = potrace.Bitmap(np.where(m, 0, 255).astype('uint8')); p = b.trace(turdsize=20, alphamax=1.0, opttolerance=0.6); s = []
        f = lambda q: f"{q.x:.0f} {q.y:.0f}"
        for cv in p:
            s.append("M" + f(cv.start_point))
            for g in cv.segments: s.append(("L" + f(g.c) + "L" + f(g.end_point)) if g.is_corner else ("C" + f(g.c1) + " " + f(g.c2) + " " + f(g.end_point)))
            s.append("Z")
        out.append(["#%02x%02x%02x" % tuple(int(round(x)) for x in c), "".join(s)])
    whole = nd.binary_dilation(solid, iterations=ink_more) if ink_more else solid
    add(whole, cols[ink])                       # the ink under everything: gaps between two colours are a clean line
    for k in order: add(nd.binary_dilation(lab == k, iterations=1), cols[k])
    inkm = lab == ink; n_, _c = nd.label(inkm); sz = nd.sum(inkm, n_, range(1, _c + 1)); inkm = np.isin(n_, 1 + np.flatnonzero(sz   >= speck))      # the odd dot of ink on a pad or a glove is dropped
    add(inkm, cols[ink])
    return out
if __name__ == "__main__":           # (the pictures made in 3D get a stronger line round them, so they hold at the size of a letter; the drawn ones have it)
    r = {}
    for f in sys.argv[2:]:
        k = os.path.basename(f)[:-4]; r[k] = layers(f) if "pics" in f and k != "lbw" else layers(f, speck=1500) if "pics" in f else layers(f, ink_more=0, speck=0)
    json.dump(r, open(sys.argv[1], "w", encoding="utf-8")); print(len(r), "traced")

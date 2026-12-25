"""Check 46: the colours that tell two things apart on a chart, seen as the three kinds of colour blindness see them, in every side's colours and the night's.

    python tools/deepcheck/colourblind.py [LEAST]

Each pair that stands for two different things (your side and the other, won and lost, better and worse, the slices beside each other of a pie) is turned into what an eye without red, without green or
without blue cones sees (Machado, Oliveira and Fernandes 2009, the whole deficiency), and how far apart the two still are is measured (CIEDE2000: under about 5 they look the same side by side, from
8 to 10 on nobody takes one for the other). A pair nearer than LEAST (8) is printed."""

from __future__ import annotations

import math
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
EYES = {"no red": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
        "no green": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
        "no blue": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900))}
# (what stands beside what: the names of server/theme.py; the slices and lines of one chart, any two of them, and the pairs that mean two things)
CHART = ("led", "blue", "win", "violet", "warm", "teal", "grey")
PAIRS = [*combinations(CHART, 2), *((a, "loss") for a in ("win", "led", "blue", "grey")), ("blue", "orange"), ("win", "orange")]


def linear(h: str) -> list[float]:
    v = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]


def seen(h: str, eye: str | None) -> list[float]:
    v = linear(h)
    return v if eye is None else [min(1.0, max(0.0, sum(m * x for m, x in zip(row, v)))) for row in EYES[eye]]


def lab(v: list[float]) -> tuple[float, float, float]:
    r, g, b = v
    x, y, z = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047, 0.2126729 * r + 0.7151522 * g + 0.0721750 * b, (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    f = [t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116 for t in (x, y, z)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def apart(a: tuple, b: tuple) -> float:
    """CIEDE2000."""
    (l1, a1, b1), (l2, a2, b2) = a, b
    c = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 0.5 * (1 - math.sqrt(c ** 7 / (c ** 7 + 25 ** 7)))
    p1, p2 = a1 * (1 + g), a2 * (1 + g)
    c1, c2 = math.hypot(p1, b1), math.hypot(p2, b2)
    h1, h2 = (math.degrees(math.atan2(b_, p_)) % 360 if (b_ or p_) else 0.0 for p_, b_ in ((p1, b1), (p2, b2)))
    dl, dc = l2 - l1, c2 - c1
    dh = 0.0 if not c1 * c2 else (h2 - h1 + 540) % 360 - 180
    dhh = 2 * math.sqrt(c1 * c2) * math.sin(math.radians(dh / 2))
    lm, cm = (l1 + l2) / 2, (c1 + c2) / 2
    hm = h1 + h2 if not c1 * c2 else (h1 + h2) / 2 if abs(h1 - h2) <= 180 else (h1 + h2 + 360) / 2 if h1 + h2 < 360 else (h1 + h2 - 360) / 2
    t = 1 - 0.17 * math.cos(math.radians(hm - 30)) + 0.24 * math.cos(math.radians(2 * hm)) + 0.32 * math.cos(math.radians(3 * hm + 6)) - 0.20 * math.cos(math.radians(4 * hm - 63))
    sl, sc, sh = 1 + 0.015 * (lm - 50) ** 2 / math.sqrt(20 + (lm - 50) ** 2), 1 + 0.045 * cm, 1 + 0.015 * cm * t
    rt = -2 * math.sqrt(cm ** 7 / (cm ** 7 + 25 ** 7)) * math.sin(math.radians(60 * math.exp(-(((hm - 275) / 25) ** 2))))
    return math.sqrt((dl / sl) ** 2 + (dc / sc) ** 2 + (dhh / sh) ** 2 + rt * (dc / sc) * (dhh / sh))


def looks() -> dict:
    from ccstats.colours import TEAM_COLOURS
    from server.theme import tokens
    return {n or "the night": tokens(n) for n in (None, *sorted(TEAM_COLOURS))}


def nearest(least: float) -> list[tuple]:
    """[(how far apart, the two, whose eyes, which look)] of the pairs nearer than that, the nearest first."""
    out = []
    for look, t in looks().items():
        for a, b in PAIRS:
            for eye in (None, *EYES):
                d = apart(lab(seen(t[a], eye)), lab(seen(t[b], eye)))
                if d < least:
                    out.append((round(d, 1), f"{a} {t[a]} / {b} {t[b]}", eye or "every cone", look))
    return sorted(out)


if __name__ == "__main__":
    got = nearest(float(sys.argv[1]) if len(sys.argv) > 1 else 8)
    for x in got:
        print(*x, sep=" · ")
    print(f"{len(got)} pairs too near, of {len(PAIRS) * 4 * len(looks())}")

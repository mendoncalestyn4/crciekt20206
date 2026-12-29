"""Every predicted result counted again (see charts.py): each step of the chance before a match (beforehand.py), the two elevens and who moves it most (worthwhile.py)."""

from __future__ import annotations

import re

from beforehand import Before
from charts import check
from charts_rest3 import by_day
from charts_shapes import dicts
from charts_worth import a_run_in, levels, moved


def before(t) -> Before:
    if not hasattr(t, "_before"):
        t._before = Before(t)
    return t._before


def eleven_of(t, sec: str, team: str, n: int) -> list[list[str]]:
    """The side's elevens in its last `n` matches with a side there, the latest last (one washed out before a ball had none, and is no part of the `n`)."""
    out = []
    for m in by_day(list(t.pick(section=sec, team=team))):
        xi = list(dict.fromkeys(b.player for x in m.inns if x.team == team for b in x.bat))[:11] if not m.no_ball() else []
        out += [xi] if xi else []
    return out[-n:]


def usual(t, sec: str, team: str) -> float | None:
    """How strong the elevens that earned the rating were, the latest counting most."""
    kept = t.__dict__.setdefault("_usual_xi", {})
    if (sec, team) not in kept:
        w, L = levels(t, sec)
        got = [w.eleven(sec, L, xi) for xi in eleven_of(t, sec, team, 15)]
        wts = [.5 + .5 * k / (len(got) - 1) for k in range(len(got))] if len(got) > 1 else [.5] * len(got)
        kept[sec, team] = sum(a * b for a, b in zip(got, wts)) / sum(wts) if got else None
    return kept[sec, team]


def full(t, sec: str, mine: str, opp: str, where: str, xi=None) -> dict:
    """The chance with the two elevens in it: {win, draw, lose, steps, runs: (yours, theirs better than usual), rows: what each player of the two is worth}."""
    c = before(t).now(sec, mine, opp, where)
    a, b = usual(t, sec, mine), usual(t, sec, opp)
    p, d, out = c["p"], c["draw"], dict(c)
    if a is not None and b is not None:
        w, L = levels(t, sec)
        xis = [xi or eleven_of(t, sec, mine, 10 ** 6)[-1], eleven_of(t, sec, opp, 10 ** 6)[-1]]
        x, y = (w.eleven(sec, L, z) for z in xis)
        q = min(max(moved(p, (x - a) - (y - b), a_run_in(t, sec)), .03), .97)
        out["steps"] = [*c["steps"], ("The two elevens", (q - p) * 100)]
        out.update(runs=(x - a, y - b), xis=xis)
        p = q
    return dict(out, q=p, win=p * (1 - d) * 100, draw=d * 100, lose=(1 - p) * (1 - d) * 100)


def last_few(why: str) -> tuple:
    """(won, played) of each side's last few, one after the other, out of "won 3 of their last 5 v none of 5", "won their only game v no game yet"."""
    out = []
    for x in why.split(";")[0].split(" (")[0].split(" v ")[:2]:
        q = re.search(r"(none|all|\d+) of (?:their last )?(\d+)", x)
        n = int(q[2]) if q else 0
        out += [{"none": 0, "all": n}.get(q[1]) if q[1] in ("none", "all") else int(q[1]), n] if q else [int(x.startswith("won")), int("only" in x)]
    return tuple(out)


@check("the predicted result, step by step", "pages", "/api/preview")
def predicted(look, got):
    h = (got.get("head") or {}).get("predicted")
    t, sec = look.t, got.get("format") if got.get("section") == "Internationals" else got.get("section")
    if not got.get("head") or got.get("mine") in ("—", "", None):
        return
    played = {m.section for m in t.matches if m.level == "International"} if sec == "All" else ()
    if len(played) == 1:           # (one format so far: that one)
        sec = next(iter(played))
    if sec == "All":               # (a match is played in one format: nothing to say of several together)
        look.eq("one format at a time", (h, "one format" in (got["head"].get("missing") or {}).get("predicted", "")), (None, True))
        return
    if not h:
        return
    mine, opp = got["mine"], got["opp"]
    for where, b in h.items():
        if not isinstance(b, dict) or not b.get("steps"):
            continue
        c = full(t, sec, mine, opp, where.lower())
        g = [float(x) for x in re.findall(r"(\d+)%", b["line"])]
        want = [c["win"], *([c["draw"]] if "draw" in b["line"] else []), c["lose"]]
        look.eq(f"{where}: the three together", len(g) == len(want) and all(abs(a - z) <= 1.001 for a, z in zip(g, want)), True)           # (whole numbers that add up to 100)
        rows = b["steps"]["rows"]
        look.eq(f"{where}: which steps", [r[0] for r in rows], [s for s, _ in c["steps"]])
        for r, (name, v) in zip(rows, c["steps"]):
            v_ = float(re.sub(r"[%+]", "", r[2]).replace("−", "-"))
            look.eq(f"{where}, {name}", v_, v, by=.501 if name == "Ratings" else .0501)
            why = r[1]
            if name == "Ratings":
                look.eq(f"{where}: the ratings", tuple(map(float, re.match(r"Elo ([\d.]+) v ([\d.]+)", why).groups())), tuple(map(lambda x: round(x), c["elo"])))
                look.eq(f"{where}: weighed or not", "weighed" in why, abs(c["scale"] - 1) >= .05)
            elif name == "Form":
                look.eq(f"{where}: the last five", last_few(why), c["form"])
            elif name == "Head to head":
                rec, n = c["met"]
                z = re.match(r"(\d+)–(\d+)(?:–(\d+))?(?: \((.+?)\))? in ([\d,]+) meeting", why)
                nr = int((re.search(r"(\d+) NR", z[4] or "") or [0, 0])[1])
                w_, d_, l_ = (int(z[1]), int(z[2]), int(z[3])) if z[3] else (int(z[1]), 0, int(z[2]))          # (won–drawn–lost where any was drawn)
                look.eq(f"{where}: the meetings", (w_, l_, nr, int(z[5])), (rec["W"], rec["L"], rec["N"], n))
                look.eq(f"{where}: the meetings drawn or tied", d_ + int((re.search(r"(\d+) tied", z[4] or "") or [0, 0])[1]), rec["D"] + rec["T"])
            elif name == "Venue":
                q = re.search(r"home sides win (\d+)%", why)
                if q:
                    look.eq(f"{where}: home sides", int(q[1]), 100 * c["home"][0] / c["home"][1], by=.501)
            elif name == "The two elevens":
                for k, who in enumerate(("yours", "theirs")):
                    q = re.search(who + r" is worth (?:([\d.]+) runs? a match (more|less) than usual|the usual)", why)
                    look.eq(f"{where}: {who}", 0.0 if not q[1] else float(q[1]) * (1 if q[2] == "more" else -1), c["runs"][k], by=.0501)
            k = {"Form": "form", "Head to head": "met", "Venue": "ground"}.get(name)
            if k:
                q = re.search(r"counted at (\d+)%", why)
                kept = c["trust"][k]
                look.eq(f"{where}, {name}: how much it counts", (int(q[1]) if q else 0 if "not counted" in why else 100), round(100 * kept) if kept < .95 else 100, by=1.01)
        if b.get("movers"):
            w, L = levels(t, sec)
            for side, sign, team in ((0, 1, mine), (1, -1, opp)):
                xi = sorted(c["xis"][side], key=lambda n: (L[n]["place"] if n in L else 8.0, n))
                can = sorted((n for n in xi if n in L and L[n]["bowls"]), key=lambda n: (-L[n]["load"], -L[n]["bowl_all"], n))[:w.us[sec]["main"]]
                worth = {n: (w.bat(sec, L[n], k) if n in L else 0.0) + (L[n]["bowl_all"] if n in can else 0.0) for k, n in enumerate(xi, 1)}
                pts = {n: (c["q"] - moved(c["q"], -sign * v, a_run_in(t, sec))) * (1 - c["draw"] / 100) * 100 for n, v in worth.items()}
                said = [r for r in b["movers"] if r["team"] == team]
                look.eq(f"{where}: who moves it most for {team}", [r["player"] for r in said], sorted(pts, key=lambda n: (-round(abs(pts[n]), 9), n))[:3])
                for r in said:
                    look.eq(f"{where}: {r['player']}", r["points"], pts.get(r["player"]), by=.0051)


_ = dicts

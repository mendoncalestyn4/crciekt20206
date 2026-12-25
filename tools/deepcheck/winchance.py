"""Check 63: the win chance at every point of every match, worked out again by separate code (design/ratings/README.md says how it's meant to work).

    python tools/deepcheck/winchance.py HOME [NAME]

Only the site's tables are read (matches, innings, falls of wickets). What the site learns is learnt here again, row by row in plain loops for the states and
what an innings usually adds, and with this file's own way of finding the likeliest shape (each step along the slopes measured by moving every number a little).
Every state of the first innings to the third over several days, and of both innings of white-ball cricket, is compared with what the site shows; the last
innings over several days are the chase calculator's (charts_rest3.py counts that)."""

from __future__ import annotations

import collections
import math
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]

KINDS = {"T20I": "t20", "T20": "t20", "The Hundred": "t20", "Hundred": "t20", "ODI": "one", "One-Day": "one", "List A": "one", "Test": "multi", "First-class": "multi"}


def states(c) -> list[dict]:
    """Every state (the start of each innings and every wicket) of every match with a result, in plain loops."""
    from ccstats.stats import KIND
    inns = collections.defaultdict(list)
    for r in c.innings.sort_values(["match_id", "innings_no"], kind="stable").itertuples():
        inns[r.match_id].append((int(r.innings_no), r.team, int(r.runs), int(r.balls)))
    falls = collections.defaultdict(list)
    for r in c.fow.itertuples():
        falls[r.match_id, int(r.innings_no)].append((int(r.wicket), int(r.score)))
    out = []
    for m in c.matches.itertuples():
        if m.result_type == "no result" or m.match_id not in inns:
            continue
        kind, rain = KIND.get(m.format, "one"), bool(m.rain) if m.rain == m.rain else False
        won = m.winner or (m.tiebreak_winner if m.result_type == "tie" else "")
        first, lead, bowled = inns[m.match_id][0][1], 0, 0          # `lead`: the first side's
        whole = inns[m.match_id][0][2]
        for no, team, runs, balls in inns[m.match_id]:
            before = lead if team == first else -lead
            res = "W" if won and won == team else "L" if won else {"draw": "D", "tie": "T"}.get(m.result_type, "")
            if rain and kind != "multi" and no == 2:
                short = m.margin_runs
                goal = min(runs, 1 - before) if res == "W" else runs + int(short) + 1 if res == "L" and short == short and short is not None else 1 - before
                before = 1 - goal
            if res:
                for w, score in [(0, 0)] + sorted(falls[m.match_id, no], key=lambda x: x[0]):
                    out.append(dict(match=m.match_id, no=no, down=w, score=score, final=runs, lead=before + score, gone=(bowled + score / max(runs, 1) * balls) / 6, res=res,
                                    section=m.section, kind=kind, rain=rain, first_total=whole, date=m.date))
            lead += runs if team == first else -runs
            bowled += balls
    return out


# ------------------------------------------------------------------------------------------------ what the wickets in hand usually add
class Adds:
    """For one kind of cricket and innings: the runs still to come at each wicket, summed by competition and over all of them."""

    def __init__(self, rows, usual, taught):
        self.s, self.n = collections.Counter(), collections.Counter()
        self.sa, self.na = collections.Counter(), collections.Counter()
        self.usual, self.taught = usual, taught
        for r in rows:
            if r["rain"] or r["down"] >= 10:
                continue
            d = min(r["down"], 9)
            self.s[r["section"], d] += r["final"] - r["score"]
            self.n[r["section"], d] += 1
            if r["match"] in taught:
                self.sa[d] += r["final"] - r["score"]
                self.na[d] += 1

    def usually(self, r, d: int, own) -> float:
        """What's usually added there from `d` wickets down; `own`: what this row's own match added, left out."""
        a, one = (0.0, 0) if own is None else (own, 1)
        lesson = 1 if r["match"] in self.taught else 0
        every = (self.sa[d] - a * lesson + 12 * self.usual[d]) / (self.na[d] - one * lesson + 12)
        return (self.s[r["section"], d] - a + 25 * every) / (self.n[r["section"], d] - one + 25)


def weighed(r, adds, overs) -> list[float]:
    """What the shape of its innings weighs up."""
    kind, k, d = r["kind"], r["no"], min(r["down"], 9)
    mine = None if r["rain"] else r["final"] - r["score"]
    left = adds[kind, k].usually(r, d, mine)
    total = None if r["rain"] else (r["final"] if kind != "multi" and k == 2 else r["first_total"])
    par = adds[kind, 1 if kind == "multi" else k].usually(r, 0, total)
    if kind != "multi" and k == 1:
        return [(r["score"] + left) / par - 1, (9 - d) / 9]
    if kind != "multi":
        need = max(1 - r["lead"], 1)
        return [math.log(max(left, 0.5) / need), (1 - 1 / (10 - d)) / 0.9, math.log((need + r["score"]) / par)]
    over_left = max(overs[r["section"]] - r["gone"], 1.0)
    ahead, t, hand = (r["lead"] + left) / par, (over_left - 250) / 150, (9 - d) / 9
    return [1.0, ahead, t, ahead * t, ahead ** 2, t ** 2, hand, ahead * hand, r["lead"] / par]


# ------------------------------------------------------------------------------------------------ the shapes
def up(z):
    return 1 / (1 + np.exp(-np.clip(z, -40, 40)))


def chances(kind: str, k: int, p, x):
    """(rows, ways it can end): win and defeat, or win, draw and defeat."""
    p = np.atleast_2d(p)
    if kind == "multi":
        a, b = (x * p[:, :9]).sum(1), (x * p[:, 9:]).sum(1)
        top = np.maximum(np.maximum(a, b), 0)
        ea, eb, e0 = np.exp(a - top), np.exp(b - top), np.exp(-top)
        return np.column_stack([ea, e0, eb]) / (ea + eb + e0)[:, None]
    if k == 1:
        w = up(p[:, 0] + p[:, 3] * x[:, 1] + x[:, 0] * np.exp(p[:, 1] + p[:, 2] * x[:, 1]))
    else:
        bend = np.where(np.abs(p[:, 4]) > 1e-4, p[:, 4], 1e-4)
        ahead = (1 - np.exp(-bend * np.clip(x[:, 0], -5, 6))) / bend
        w = up((ahead + p[:, 0] + p[:, 3] * x[:, 1]) * np.exp(p[:, 1] + p[:, 2] * x[:, 1])) * up((p[:, 6] - x[:, 2]) * np.exp(p[:, 5]))
    w = np.clip(w, 1e-6, 1 - 1e-6)
    return np.column_stack([w, 1 - w])


def moves(kind, k, p, x):
    """How every chance moves with every number of the shape, measured: a little up, a little down."""
    out = []
    for j in range(len(p) if np.ndim(p) == 1 else p.shape[1]):
        h = np.zeros(np.shape(p)[-1])
        h[j] = 1e-5
        out.append((chances(kind, k, p + h, x) - chances(kind, k, p - h, x)) / 2e-5)
    return np.stack(out, 2)


def likeliest(kind, k, x, y, start, pull):
    """The shape under which what happened is likeliest, held to `start`; and how sharply it's settled."""
    row, p = np.arange(len(y)), np.array(start, float)

    def cost(p):
        return -0.4 * np.log(np.maximum(chances(kind, k, p, x)[row, y], 1e-9)).sum() + pull / 2 * float(((p - start) ** 2).sum())
    was = cost(p)
    for _ in range(200):
        q, g = np.maximum(chances(kind, k, p, x), 1e-9), moves(kind, k, p, x)
        slope = -0.4 * (g[row, y] / q[row, y][:, None]).sum(0) + pull * (p - start)
        sharp = 0.4 * np.einsum("rci,rcj->ij", g / q[:, :, None], g) + pull * np.eye(len(p))
        step, size = np.linalg.solve(sharp, slope), 1.0
        while size > 1e-6 and cost(p - size * step) >= was:
            size /= 2
        if size <= 1e-6:
            break
        p = p - size * step
        now = cost(p)
        if was - now < 1e-10 * abs(now):
            break
        was = now
    q, g = np.maximum(chances(kind, k, p, x), 1e-9), moves(kind, k, p, x)
    return p, 0.4 * np.einsum("rci,rcj->ij", g / q[:, :, None], g) + pull * np.eye(len(p))


def work(c) -> tuple[dict, dict]:
    """{(match, innings, wickets down): (win, draw, defeat) in %} for every state but the last innings over several days'; and the shapes."""
    from ccstats import winmodel as WM            # (its starting shapes and the usual innings: numbers written down, not worked out)
    rows = [r for r in states(c)]
    by_day = sorted({(m.date, m.match_id) for m in c.matches.itertuples()})
    n, step = len(by_day), 100
    while int(step * 1.1) <= n:
        step = int(step * 1.1)
    taught = {i for _, i in (by_day[:step] if n > 100 else by_day)}
    overs, of_all = lengths(c, taught)
    split = collections.defaultdict(list)
    for r in rows:
        if r["no"] <= (3 if r["kind"] == "multi" else 2):
            split[r["kind"], r["no"]].append(r)
    adds = {key: Adds(split[key], WM.USUAL[key], taught) for key in WM.LOOKS}
    # (what every competition is taught: only the matches learnt from, by their own sums)
    told = {key: Adds([r for r in split[key] if r["match"] in taught], WM.USUAL[key], taught) for key in WM.LOOKS}
    out, shapes = {}, {}
    for kind, k in WM.LOOKS:
        here = [r for r in split[kind, k] if r["down"] < 10]
        if not here:
            continue
        ends = {"W": 0, "D": 1, "L": 2} if kind == "multi" else {"W": 0, "L": 1}
        less = [r for r in here if r["match"] in taught and not r["rain"] and r["res"] in ends]
        start = WM.SHAPE[kind, k]
        if less:
            p, sharp = likeliest(kind, k, np.array([weighed(r, told, of_all) for r in less]), np.array([ends[r["res"]] for r in less]), start, 300.0)
        else:
            p, sharp = start, 300.0 * np.eye(len(start))
        shapes[kind, k] = p
        x = np.array([weighed(r, adds, overs) for r in here])
        groups = [(None, list(range(len(here))))] if kind != "multi" else [(s, [i for i, r in enumerate(here) if r["section"] == s]) for s in sorted({r["section"] for r in here})]
        for s, at in groups:
            q_, h_ = p, sharp
            can = [i for i in at if not here[i]["rain"] and here[i]["res"] in ends]
            if s is not None and can:
                q_, h_ = likeliest(kind, k, x[can], np.array([ends[here[i]["res"]] for i in can]), p, 60.0)
            # its own match taken out of each state's shape: one step back
            part = collections.defaultdict(lambda: np.zeros(len(q_)))
            lessons = [i for i in can if s is not None or here[i]["match"] in taught]
            if lessons:
                y = np.array([ends[here[i]["res"]] for i in lessons])
                g, q = moves(kind, k, q_, x[lessons]), chances(kind, k, q_, x[lessons])
                for j, i in enumerate(lessons):
                    part[here[i]["match"]] += 0.4 * g[j, y[j]] / max(q[j, y[j]], 1e-9)
            back = {m: np.linalg.solve(h_, v) for m, v in part.items()}
            ps = np.array([q_ - back.get(here[i]["match"], 0.0) for i in at])
            for i, v in zip(at, chances(kind, k, ps, x[at])):
                w = [v[0], v[1], v[2]] if kind == "multi" else [v[0], 0.0, v[1]]
                w[0], w[2] = max(w[0], 0.01), max(w[2], 0.01)
                w[max(range(3), key=lambda z: w[z])] -= sum(w) - 1
                out[here[i]["match"], here[i]["no"], here[i]["down"]] = tuple(100 * z for z in w)
    return out, shapes


def lengths(c, taught) -> tuple[dict, dict]:
    """How many overs a match has in each competition over several days: the 99th in a hundred of its four-innings matches without rain, its format's when it has too few. (from
    every match, from the matches learnt from)."""
    from ccstats import timeleft as TL
    balls, count = collections.Counter(), collections.Counter()
    for r in c.innings.itertuples():
        balls[r.match_id] += int(r.balls)
        count[r.match_id] += 1
    ms = [m for m in c.matches.itertuples() if m.format in ("Test", "First-class")]
    good = [m for m in ms if count[m.match_id] == 4 and m.result_type != "no result" and not (m.rain == m.rain and m.rain)]
    out = []
    for only in (None, taught):
        pool, one = [m for m in good if only is None or m.match_id in only], {}
        for s in {m.section for m in ms}:
            fmt = next(m.format for m in ms if m.section == s)
            own = [balls[m.match_id] for m in pool if m.section == s]
            wide = own if len(own) >= TL.LENGTH_FROM else [balls[m.match_id] for m in pool if m.section == s or (m.format == fmt and m.match_id in taught)]
            one[s] = int(round(np.percentile(wide, 99) / 6)) if len(wide) >= TL.LENGTH_FROM else TL.NOMINAL.get(fmt, 390)
        out.append(one)
    return out[0], out[1]


def compare(c, most: float = 0.1) -> tuple[int, list]:
    from ccstats import winmodel as WM
    mine, shapes = work(c)
    d = WM.model(c)["points"]
    n, bad, seen = 0, [], set()
    # (a side that won from where nobody can puts a corner in the likelihood, and two climbs to its top stop a hair apart there: 25 December, careers with
    # wild innings, the shapes 0.0003 apart. Only such a shape's own chances have a little more room)
    site = WM.model(c)["shapes"]
    corner = {key for key, p in shapes.items() if 1e-4 < np.abs(p - site[key]).max() < 1e-3}
    for r in d.itertuples():
        key = (r.match_id, int(r.innings_no), int(r.wickets))
        if key not in mine:
            if int(r.innings_no) <= (3 if r.kind == "multi" else 2) and r.wickets < 10:
                bad.append((key, "not here", (r.win, r.draw, r.lose)))
            continue
        n += 1
        seen.add(key)
        if max(abs(a - b) for a, b in zip(mine[key], (r.win, r.draw, r.lose))) > most * (2.5 if (r.kind, int(r.innings_no)) in corner else 1):
            bad.append((key, tuple(round(x, 2) for x in mine[key]), tuple(round(x, 2) for x in (r.win, r.draw, r.lose))))
    bad += [(k, mine[k], "not on the site") for k in set(mine) - seen]
    for key, p in shapes.items():
        if np.abs(p - site[key]).max() > 0.02:
            bad.append((key, "the shape", np.round(p, 3).tolist(), np.round(site[key], 3).tolist()))
    return n, bad


def main() -> None:
    from truth import load
    c = load(*sys.argv[1:3])[0]
    n, bad = compare(c)
    print(f"{n:,} states, {len(bad):,} different")
    for x in bad[:20]:
        print("  ", x)


if __name__ == "__main__":
    main()

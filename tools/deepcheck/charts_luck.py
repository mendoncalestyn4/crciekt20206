"""Real or luck?, worked out again by separate code (see charts.py): how much the players of a whole competition really differ in one thing (a random-effects model over them all), and what that makes of one
player's gap. For the innings straight after a hundred, and for who gets whom out on the preview."""

from __future__ import annotations

import math
import re
from collections import defaultdict

from charts import check


def phi(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2))


def model(rows: list) -> tuple[dict, dict, float, dict]:
    """({group: what it does to everybody}, {group: how sure}, how much players differ, {player: the spread of one innings}) from (player, group, value) rows."""
    by = defaultdict(list)
    for p, g, y in rows:
        by[p].append((g, y))
    var = {}
    for p, v in by.items():
        m = sum(y for _, y in v) / len(v)
        var[p] = sum((y - m) ** 2 for _, y in v) / max(len(v) - 1, 1)
    long_ = [p for p in by if len(by[p]) >= 30]
    pooled = sum(var[p] * (len(by[p]) - 1) for p in long_) / max(sum(len(by[p]) - 1 for p in long_), 1) if long_ else sum(var.values()) / max(len(var), 1)
    own = {p: (var[p] * (len(by[p]) - 1) + 20 * pooled) / (len(by[p]) + 19) for p in by}
    gaps = defaultdict(list)
    who = set()
    for p in long_:
        for g in {g for g, _ in by[p]}:
            a, b = [y for q, y in by[p] if q == g], [y for q, y in by[p] if q != g]
            if len(a) >= 5 and len(b) >= 5:
                who.add(p)
                gaps[g].append((sum(a) / len(a) - sum(b) / len(b), own[p] * (1 / len(a) + 1 / len(b))))
    mean, se, tau = {}, {}, 0.0
    if len(who) >= 12:
        use = {g: v for g, v in gaps.items() if len(v) >= 5}
        q = c = df = 0.0
        for v in use.values():
            w = [1 / b for _, b in v]
            m = sum(x * a for x, (a, _) in zip(w, v)) / sum(w)
            q += sum(x * (a - m) ** 2 for x, (a, _) in zip(w, v))
            df += len(v) - 1
            c += sum(w) - sum(x * x for x in w) / sum(w)
        tau = max(0.0, (q - df) / c) if c > 0 else 0.0
        for g, v in use.items():
            w = [1 / (b + tau) for _, b in v]
            mean[g], se[g] = sum(x * a for x, (a, _) in zip(w, v)) / sum(w), math.sqrt(1 / sum(w))
    return mean, se, tau, own


def verdict(m, player: str, group: str, mine: list, least: float) -> dict:
    """What it makes of one player's gap in the group: `mine`, their (group, value)s."""
    mean, se, tau, own = m
    a, b = [y for g, y in mine if g == group], [y for g, y in mine if g != group]
    if min(len(a), len(b)) < 8:
        return dict(state="early")
    gap = sum(a) / len(a) - sum(b) / len(b)
    v = own[player] * (1 / len(a) + 1 / len(b))
    keep = tau / (tau + v) if tau + v > 0 else 0.0
    expect = mean.get(group, 0.0) + keep * (gap - mean.get(group, 0.0))
    wide = math.sqrt(keep * v + (1.5 * (1 - keep) * se.get(group, 0.0)) ** 2)
    p = phi(expect / wide) if wide else float(expect > 0) if expect else 0.5
    p = p if gap >= 0 else 1 - p
    return dict(state="luck" if p < 0.95 else "real" if abs(expect) >= least else "small", gap=gap, expect=expect)


@check("Real or luck?: the innings after a hundred", "pages", "/api/stories")
def after_a_hundred(look, got):
    if look.path != "/api/stories" or got.get("tab") != "After a hundred" or len(got.get("ticked") or []) != 1 or not (got.get("after") or {}).get("luck") or got.get("season") not in (None, "", "All seasons"):
        return
    t, sec = look.t, got["ticked"][0]
    if not hasattr(t, "_after"):
        t._after = {}
    if sec not in t._after:
        ins = defaultdict(list)
        for m in t.pick(section=sec):
            for i in m.listed:
                for b in i.bat:
                    if b.batted:
                        ins[b.player].append(b)
        rows, each = [], {}
        for p, v in ins.items():
            avg = sum(b.runs for b in v) / max(sum(bool(b.out) for b in v), 1)
            y = [b.runs - bool(b.out) * avg for b in v]
            g = ["after" if k and v[k - 1].runs >= 100 else "rest" for k in range(len(v))]
            # (what random order alone does to the ones after a hundred, taken out: the hundred itself is always among the rest)
            big = [q for q, b in zip(y, v) if b.runs >= 100]
            n, a = len(v), g.count("after")
            one = (sum(big) / len(big) if big else 0.0) / max(n - 1, 1)
            y = [q + (one if k == "after" else -one * a / max(n - a, 1)) for q, k in zip(y, g)]
            each[p] = (list(zip(g, y)), avg)
            rows += [(p, k, q) for k, q in zip(g, y)]
        t._after[sec] = (model(rows), each)
    m, each = t._after[sec]
    tb = got["after"]
    for r, x in zip(tb["rows"], tb["luck"]):
        p = r[0]
        if not x:
            continue
        mine, avg = each[p]
        v = verdict(m, p, "after", mine, 0.05 * avg)
        look.eq(f"{p} after a hundred: real or luck", x["state"], v["state"])
        q = re.search(r"about ([\d.]+) runs an innings (more|fewer) so far", x["tip"])
        if q and "gap" in v:
            look.eq(f"{p} after a hundred: the gap", (1 if q[2] == "more" else -1) * float(q[1]), v["gap"], by=0.5 if "." not in q[1] else 0.051)
        q = re.search(r"To expect from here: about ([\d.]+) runs an innings (more|fewer)", x["tip"])
        if q and "expect" in v:
            look.eq(f"{p} after a hundred: to expect", (1 if q[2] == "more" else -1) * float(q[1]), v["expect"], by=0.5 if "." not in q[1] else 0.051)

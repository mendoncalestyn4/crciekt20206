"""How a side's batters get out and where its runs come from (65A, 65B, 66K, 66H, 66I on the opponent preview; 66L in Insights, A side up close), counted again from the scorecards with code of
their own."""

from __future__ import annotations

from collections import Counter, defaultdict

from charts import check, per
from charts_ahead import theirs
from charts_close import side_of
from charts_players import WAY

PARTS = {"top": (1, 3), "middle": (4, 7), "tail": (8, 11)}


def near(look, what, shown, v):
    """A share as it's printed: whole, or one decimal under 1% (a half may go either way)."""
    v = 100 * (v or 0)
    look.eq(what, shown if abs(shown - v) <= (0.0501 if v < 0.95 else 0.5001) else shown + 1000, shown)


def _batted(m, team=None):
    return [(i, p) for i in m.listed if team in (None, i.team) for p in i.bat if p.batted and p.pos <= 11]


def blend(secs, ms, team, whole, part):
    """What the usual side's share would be: each competition's own share, by how much of this side's comes from it."""
    n = {s: whole([m for m in ms if m.section == s], team) for s in secs}
    al = {s: whole([m for m in ms if m.section == s], None) for s in secs}
    return sum(part([m for m in ms if m.section == s], None) / al[s] * n[s] for s in secs if n[s]) / max(1, sum(n.values()))


def _page(look, got):
    if look.path != "/api/preview" or not got.get("body"):
        return None
    f = got["format"] if got["section"] == "Internationals" else got["section"]
    secs = [f] if f not in ("", "All") else ["Tests", "ODIs", "T20Is"]
    ms = [m for m in look.t.matches if m.section in secs]
    return got["body"], None if got["mine"] == "—" else got["mine"], got["opp"], secs, ms


def way(p) -> str:
    w = p.how.lower().split(" ")[0]
    return WAY.get("c" if w in ("c&b", "c.&") else w, w)


def _ways(ms, team):
    return Counter(way(p) for m in ms for i in m.listed if team in (None, i.team) for p in i.bat if p.batted and p.out)


def _eleven(ms, team, t):
    from charts_ahead import theirs
    now = theirs(t, ms, team)                                # (whoever is with another side since is nobody to plan for)
    mine = [m for m in ms if any(i.team == team and i.bat for i in m.card) and not m.no_ball()]          # (nobody played in one abandoned without a ball)
    m = max(mine, key=lambda q: (q.date, q.id))
    seen, order = set(), []
    for i in m.card:
        if i.team == team:
            for p in i.bat:
                if p.pos <= 11 and p.player not in seen:
                    seen.add(p.player)
                    order.append((p.pos, p.player))
    return m, sorted((x for x in order if x[1] in now), key=lambda x: x[0])


@check("Preview: how to get them out, batter by batter, where their runs come from", "pages", "/api/preview")
def about(look, got):
    o = _page(look, got)
    if not o or not o[0].get("ways"):
        return
    b, _, opp, secs, ms = o
    n = _ways(ms, opp)
    tot = sum(n.values())
    look.eq("wickets lost", b["ways"]["n"], tot)
    for r in b["ways"]["rows"]:
        k = r["way"]
        look.eq(f"out {k}", r["n"], n[k])
        near(look, f"{k}: the share", r["share"], per(n[k], tot))
        near(look, f"{k}: the usual side's", r["usual"], blend(secs, ms, opp, lambda x, t: sum(_ways(x, t).values()), lambda x, t: _ways(x, t)[k]))
    look.eq("every way there was", sum(r["n"] for r in b["ways"]["rows"]), tot)
    m, order = _eleven(ms, opp, look.t)
    d = b.get("aims")
    if d:
        look.eq("the last eleven", [(r["place"], r["player"]) for r in d["rows"]], order)
        look.eq("of which match", d["id"], m.id)
        for r in d["rows"]:
            mine = [(m, i, p) for m in ms for i in m.listed if i.team == opp for p in i.bat if p.player == r["player"] and p.batted and p.out]
            c = Counter(way(p) for _, _, p in mine)
            look.eq(f"{r['player']}: every way out", ({k: v for k, v in r["ways"].items() if v}, r["outs"]), (dict(c), len(mine)))
            if len(mine) < 4:
                look.eq(f"{r['player']}: too few", r["aim"], "")
                continue
            by = Counter(m.section for m, _, _ in mine)
            lean = {}
            for k, some in (("straight", ("bowled", "lbw")), ("air", ("caught",))):
                u = sum(per(sum(_ways([m for m in ms if m.section == s], None)[w] for w in some), sum(_ways([m for m in ms if m.section == s], None).values())) * q for s, q in by.items()) / len(mine)
                lean[k] = (sum(c[w] for w in some) + 10 * u) / (len(mine) + 10) - u
            k = max(lean, key=lambda q: lean[q])
            if abs(lean[k] - 0.05) > 1e-6 and abs(lean["straight"] - lean["air"]) > 1e-9:
                look.eq(f"{r['player']}: where to aim", r["aim"], k if lean[k] >= 0.05 else "either")
    d = b.get("rings")
    if d:
        def runs(x, t, a=1, z=11):
            return sum(p.runs for q in x for _, p in _batted(q, t) if a <= p.pos <= z)
        whole, now = runs(ms, opp), theirs(look.t, ms, opp)
        look.eq("runs off the bat", d["runs"], whole)
        for r in d["rows"]:
            a, z = PARTS[r["part"]]
            look.eq(f"{r['part']}: runs", r["runs"], runs(ms, opp, a, z))
            near(look, f"{r['part']}: the share", r["share"], per(r["runs"], whole))
            near(look, f"{r['part']}: the usual side's", r["usual"], blend(secs, ms, opp, runs, lambda x, t: runs(x, t, a, z)))
            by = Counter()
            for q in ms:
                for _, p in _batted(q, opp):
                    if a <= p.pos <= z:
                        by[p.player] += p.runs
            look.eq(f"{r['part']}: who made the most", [q["runs"] for q in r["who"]], sorted((v for p, v in by.items() if v and p in now), reverse=True)[:3])          # (of those still theirs)
            for q in r["who"]:
                look.eq(f"{r['part']}: {q['player']}", q["runs"], by[q["player"]])


@check("Match plan: stop these three, and how their runs are made", "pages", "/api/preview")
def plan(look, got):
    o = _page(look, got)
    if not o or not o[0].get("made"):
        return
    b, me, opp, secs, ms = o
    m, order = _eleven(ms, opp, look.t)
    inn = defaultdict(list)
    for q in ms:
        for i, p in _batted(q, opp):
            inn[p.player].append((q, i, p))
    d = b.get("three")
    if d:
        usual = {s: {k: per(sum(v), len(v)) for k, v in _places([q for q in ms if q.section == s]).items()} for s in secs}
        steady = {}
        for place, w in order:
            x = inn[w]
            if x:
                u = sum(usual[q.section][p.pos] for q, _, p in x) / len(x)
                steady[w] = ((sum(p.runs for *_, p in x) + 3 * u) / (len(x) + 3), u)
        top = sorted(steady, key=lambda w: (-round(steady[w][0], 9), next(a for a, p in order if p == w)))[:3]
        look.eq("the three", [r["player"] for r in d["rows"]], top)
        ours = set()
        mine = [q for q in ms if me and any(i.team != me and any(w.balls for w in i.bowl) for i in q.inns) and me in q.teams]
        if mine:
            late = max(mine, key=lambda q: (q.date, q.id))
            ours = {p.player for i in late.listed if i.team == me for p in i.bat} or {w.player for i in late.inns if i.team != me for w in i.bowl}
            from charts_ahead import theirs
            ours &= theirs(look.t, ms, me)
        for r in d["rows"]:
            x = inn[r["player"]]
            runs, balls = sum(p.runs for *_, p in x), sum(p.balls for *_, p in x)
            look.eq(f"{r['player']}: innings and runs", (r["n"], r["runs"]), (len(x), runs))
            near(look, f"{r['player']}: runs an innings", r["each"], per(runs, len(x)) / 100)
            if balls:
                near(look, f"{r['player']}: off 100 balls", r["rate"], runs / balls)
            near(look, f"{r['player']}: the share of the side's", r["share"], per(runs, sum(p.runs for q, i, _ in x for p in i.bat if p.batted and p.pos <= 11)))
            c = Counter(way(p) for *_, p in x if p.out)
            look.eq(f"{r['player']}: how they get out", (c[r["way"]] if r["way"] else 0), max(c.values(), default=0))
            got_ = Counter(i.took(p) for _, i, p in x if p.out and i.took(p) in ours) if hasattr(m.inns[0], "took") else None
            if got_ is not None:
                look.eq(f"{r['player']}: who of yours has got them", [q["n"] for q in r["by"]], sorted(got_.values(), reverse=True)[:1])
        rest = [x for _, w in order if w not in top for x in inn[w]]
        if d["each"] is not None:
            near(look, "the others, an innings each", d["each"], per(sum(p.runs for *_, p in rest), len(rest)) / 100)
        look.eq("the others", d["others"], [w for _, w in order if w not in top])
    d = b["made"]
    f = {"sixes": lambda i: 6 * sum(p.sixes for p in i.bat if p.batted), "fours": lambda i: 4 * sum(p.fours for p in i.bat if p.batted), "extras": lambda i: i.runs - sum(p.runs for p in i.bat if p.batted)}
    f["run"] = lambda i: i.runs - f["extras"](i) - f["sixes"](i) - f["fours"](i)
    side = lambda x, t, k=None: sum((i.runs if k is None else f[k](i)) for q in x for i in q.inns if t in (None, i.team))      # noqa: E731
    whole = side(ms, opp)
    look.eq("every run of theirs", d["runs"], whole)
    for r in d["rows"]:
        look.eq(r["how"], r["runs"], side(ms, opp, r["how"]))
        near(look, f"{r['how']}: the share", r["share"], per(r["runs"], whole))
        near(look, f"{r['how']}: the usual side's", r["usual"], blend(secs, ms, opp, side, lambda x, t: side(x, t, r["how"])))
    hits = {w: (sum(p.sixes for *_, p in inn[w]), sum(p.fours for *_, p in inn[w]), sum(p.runs for *_, p in inn[w])) for _, w in order}
    look.eq("who hits the most", [6 * r["sixes"] + 4 * r["fours"] for r in d["who"]], sorted((6 * a + 4 * c for a, c, _ in hits.values() if a or c), reverse=True)[:5])
    for r in d["who"]:
        a, c, n = hits[r["player"]]
        look.eq(f"{r['player']}: sixes, fours, runs", (r["sixes"], r["fours"], r["runs"]), (a, c, n))
        near(look, f"{r['player']}: how much of their runs", r["share"], per(6 * a + 4 * c, n))


def _places(ms):
    out = defaultdict(list)
    for m in ms:
        for _, p in _batted(m):
            out[p.pos].append(p.runs)
    return out


@check("A side up close: where the runs come from, man by man", "pages close", "/api/insights?tab=A%20side")
def ring(look, got):
    o = side_of(look, got)
    d = o and o[0].get("ring")
    if not d:
        return
    _, secs, season, team, _ = o
    ms = [m for m in look.t.matches if m.section in secs and team in m.teams and (not season or m.season == season)]
    runs, at = Counter(), defaultdict(Counter)
    for m in ms:
        for _, p in _batted(m, team):
            runs[p.player] += p.runs
            at[p.player]["top" if p.pos <= 3 else "middle" if p.pos <= 7 else "tail"] += 1
    order = ["top", "middle", "tail"]
    part = {p: min(order, key=lambda k: (-c[k], order.index(k))) for p, c in at.items()}
    whole = sum(runs.values())
    look.eq("the runs", d["runs"], whole)
    look.eq("a slice for each", sorted((r["player"], r["runs"], r["part"]) for r in d["rows"]), sorted((p, r, part[p]) for p, r in runs.items() if r))
    look.eq("the most first", [r["runs"] for r in d["rows"]], sorted((r for r in runs.values() if r), reverse=True))
    for r in d["rows"]:
        near(look, f"{r['player']}: the share", r["share"], per(r["runs"], whole))
    for g in d["groups"]:
        v = sum(r for p, r in runs.items() if part[p] == g["part"])
        look.eq(f"{g['part']}: runs", g["runs"], v)
        near(look, f"{g['part']}: the share", g["share"], per(v, whole))

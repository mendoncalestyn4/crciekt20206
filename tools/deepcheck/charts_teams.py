"""Team v team counted again (see charts.py): the tale of the tape, bat or bowl (38C), bat against bat (39D, 39E), what every player added (40D, 40E); and My team's own charts (18C, 19A,
20A, 21E) with the runs of results."""

from __future__ import annotations

from collections import Counter, defaultdict

from charts import STAND_OF_NOBODY, Side, against, check, everywhere, mine_in, per, picked
from charts_players import ave, innings, spells

WORTH = {"t20": 8, "one": 14}


def pair(look, got):
    """(body, a, b, competitions, a's matches, b's, whether it's their meetings) of Team v team: the season and the ground picked, a's home against b's away and the like."""
    p = got.get("page") or {}
    b = p.get("body")
    if look.path != "/api/teamvteam" or not b:
        return None
    secs, x, y = p["ticked"], p["a"], p["b"]
    each = p["which"] == "each"
    look.t = everywhere(look.t, p)
    at = {"all": ("", ""), "a_home": ("home", "away"), "b_home": ("away", "home"), "neutral": ("neutral", "neutral")}[p["ground"]]
    of = lambda t, o, w: [m for m in look.t.matches if m.section in secs and t in m.teams and (not each or o in m.teams) and (not w or m.where(t) == w)]      # noqa: E731
    return b, x, y, secs, of(x, y, at[0]), of(y, x, at[1]), each


def record(ms, team):
    s = Side(team)
    for m in ms:
        s.add(m)
    return s


def first_second(ms, team) -> dict:
    """{first / second: (won, decided, lost, drawn)}: a match with no result, or tied and nobody's, isn't decided."""
    out = {k: [0, 0, 0, 0] for k in ("first", "second")}
    for m in ms:
        if not m.inns or m.how == "no result" or m.no_ball():
            continue
        w = out["first" if m.inns[0].team == team else "second"]
        r = m.side(team)
        if r == "T":            # (a tie is nobody's: left out, as the chart says)
            continue
        w[0] += r == "W"
        w[2] += r == "L"
        w[3] += r == "D"
        w[1] += 1
    return out


FIRST = {"Win % batting first": "first", "Win % chasing": "second", "Win % batting second": "second"}
AGAINST = {"Win %": "win_pct", "Runs per wicket (batting)": "rpw_for", "Run rate (batting)": "rr_for", "Avg score batting first": "first_innings_avg", "Runs per wicket conceded": "rpw_against",
           "Economy (bowling)": "rr_against", "Wickets taken per match": "wkts_per_match"}


def verdict(look, tape, x, y):
    """Who's better on each measure by the figures as they're printed, and how many each takes."""
    fair, n = any("%" in r["at"] + r["bt"] for r in tape["rows"]), [0, 0]
    val = lambda s: round(float(s[:-1]) * 100 - 100, 1) if s.endswith("×") else float(s.replace(",", "").replace("−", "-").rstrip("%"))      # noqa: E731
    for r in tape["rows"]:
        p, q = val(r["at"]), val(r["bt"])
        low = not fair and ("conceded" in r["label"] or "Economy" in r["label"])
        ahead = 0 if p == q else 1 if (p > q) != low else 2
        look.eq(f"{r['label']} who's better", (r["a_better"], r["b_better"]), (ahead == 1, ahead == 2))
        look.eq(f"{r['label']} by how much", r["gap"], "level" if p == q else f"{abs(p - q):,.0f} point{'s' if round(abs(p - q)) != 1 else ''}") if fair else None
        n[0] += ahead == 1
        n[1] += ahead == 2
    look.eq("the verdict", tape["verdict"], f"Level: {n[0]} measure{'s' if n[0] != 1 else ''} each." if n[0] == n[1] else f"{x if n[0] > n[1] else y} come out ahead on {max(n)} of {sum(n)} measures.")


def against_the_average(look, page, secs, x, y):
    """Several competitions, each side's own games: every measure is how much better than the average side of each competition on the same sort of ground, added up by what it's out of."""
    at = {"all": ("", ""), "a_home": ("home", "away"), "b_home": ("away", "home"), "neutral": ("neutral", "neutral")}[page["ground"]]
    out = []
    for t, w in ((x, at[0]), (y, at[1])):
        v = look.t.of.view(page["ticked"], [] if page["season"] in ("", "All seasons") else [page["season"]], w)
        f = {}
        for label, k in AGAINST.items():
            got = against(v, secs, k, "measures").get(t)
            f[label] = got[2] if got else None
        for half in ("first", "second"):
            parts = []
            for s in secs:
                own = defaultdict(list)
                for m in v.pick(section=s):
                    for q in m.teams:
                        if v.counts(m, q):
                            own[q].append(m)
                done = {q: first_second(ms, q)[half] for q, ms in own.items()}
                rate = {q: d[0] / d[1] for q, d in done.items() if d[1]}
                if t in rate:
                    parts.append((rate[t], sum(rate.values()) / len(rate), done[t][1]))
            u = sum(a * k for _, a, k in parts)
            f[half] = (sum(r * k for r, _, k in parts) - u) / u * 100 if u else None
        out.append(f)
    for r in page["body"]["tape"]["rows"]:
        k = r["label"] if r["label"] in AGAINST else FIRST.get(r["label"])
        for t, said, f in ((x, r["at"], out[0]), (y, r["bt"], out[1])):
            look.fair(f"{t} {r['label']}, against the average side", said, f[k])


@check("14B the tale of the tape", "pages", "")
def tape(look, got):
    o = pair(look, got)
    if not o or not o[0].get("tape"):
        return
    b, x, y, secs, mx, my, each = o
    for t, ms, i in ((x, mx, 0), (y, my, 1)):
        c = record(ms, t).c
        f = {q["k"]: q["v"] for q in b["tiles"][i]["figures"]}
        look.eq(f"{t} played", f["Played"], str(len(ms)))
        look.eq(f"{t} won", f["Won–Lost"], f"{c['won']}–{c['lost']}")
        look.eq(f"{t} highest", f["Highest"], str(max((n.runs for m in ms for n in m.inns if n.team == t), default=0)))
    if len(secs) > 1 and not each:
        against_the_average(look, got["page"], secs, x, y)
        verdict(look, b["tape"], x, y)
        return
    a, z = record(mx, x), record(my, y)
    ma, mz = a.measures(), z.measures()
    names = {"Win %": ("win_pct", 0), "Runs per wicket (batting)": ("rpw_for", 1), "Run rate (batting)": ("rr_for", 2), "Avg score batting first": ("first_innings_avg", 0),
             "Runs per wicket conceded": ("rpw_against", 1), "Economy (bowling)": ("rr_against", 2), "Wickets taken per match": ("wkts_per_match", 1)}
    fa, fz = first_second(mx, x), first_second(my, y)
    for r in b["tape"]["rows"]:
        if r["label"] in names:
            k, d = names[r["label"]]
            look.text(f"{x} {r['label']}", r["at"], ma[k][0], d)
            look.text(f"{y} {r['label']}", r["bt"], mz[k][0], d)
        elif r["label"] in FIRST:
            for t, said, f in ((x, r["at"], fa), (y, r["bt"], fz)):
                look.text(f"{t} {r['label']}", said, per(f[FIRST[r["label"]]][0], f[FIRST[r["label"]]][1], 100), 0)
        else:
            look.eq("a measure I know", r["label"], "one of these")
    verdict(look, b["tape"], x, y)
    m = b["meetings"]
    met = [q for q in mx if y in q.teams]
    look.eq("their meetings", len(m["rows"]), len(met)) if not m["none"] else None
    if m["line"]:
        w, c = [sum(q.winner == s for q in met) for s in (x, y)], Counter(q.side(x) for q in met)
        look.eq("the meetings' line", m["line"], f"{len(met)} meeting{'s' * (len(met) != 1)}: {x} {w[0]} – {w[1]} {y}" + "".join(f", {k} {q}" for q, k in (("drawn", c["D"]), ("tied", c["T"]), ("without a result", c["N"])) if k))


@check("38C bat or bowl", "pages teams", "")
def c38(look, got):
    o = pair(look, got)
    if o:
        b, x, y, secs, mx, my, each = o
        if b.get("bat_first"):
            for s, ms in zip(b["bat_first"]["sides"], (mx, my)):
                toss(look, s, s["team"], ms)
        return
    p = got.get("page") or {}
    if look.path == "/api/team" and p.get("tab") == "How they win":
        d = (p.get("body") or {}).get("toss")
        if d and d.get("rows"):
            mine = mine_in(picked(look.t, p), p["ticked"], p["team"])
            look.t = everywhere(look.t, p)               # ("every side" is every side there, on any ground)
            toss(look, d, p["team"], mine)


def toss(look, s, team, ms):
    for r in s["rows"]:
        here = [m for m in ms if m.section == r["section"]]
        w = first_second(here, team)
        every = look.t.__dict__.setdefault("_first_second", {})
        if r["section"] not in every:
            e = {"first": [0, 0], "second": [0, 0]}
            for m in look.t.pick(section=r["section"]):
                if not m.inns or m.how in ("no result", "tie") or m.no_ball():
                    continue
                for t in m.teams:
                    k = "first" if m.inns[0].team == t else "second"
                    e[k][0] += m.side(t) == "W"
                    e[k][1] += 1
            every[r["section"]] = e
        for k in ("first", "second"):
            won, n, lost, drawn = w[k]
            look.eq(f"{team} {r['section']} {k}", (r[k]["won"], r[k]["decided"], r[k]["lost"], r[k]["drawn"]), (won, n, lost, drawn))
            look.eq(f"{team} {r['section']} {k} %", r[k]["pct"], per(won, n, 100))
            look.eq(f"{r['section']} everybody {k} %", r[k]["every"], per(*every[r["section"]][k], 100))


@check("39 bat against bat", "pages", "")
def c39(look, got):
    o = pair(look, got)
    if not o or not (o[0].get("duels") or {}).get("bat"):
        return
    b, x, y, secs, mx, my, each = o
    d = b["duels"]
    from ccstats.whatfor import who as in_for
    can = {k: set(in_for(look.t.career, secs, k)) for k in ("bat", "bowl")}        # (what each is in a side for: a bowler isn't on the batters' list, however many they made)
    for i, (t, ms) in enumerate(((x, mx), (y, my))):
        ids = {m.id for m in ms}
        bat, ball = defaultdict(list), defaultdict(list)
        for s in secs:
            for q in innings(look.t)[0][s]:
                if q.team == t and q.m.id in ids:
                    bat[q.p].append(q)
            for w, m, _ in spells(look.t)[0][s]:
                if w.team == t and m.id in ids:
                    ball[w.player].append(w)
        inf = float("inf")
        order = sorted((p for p in bat if p in can["bat"]), key=lambda p: (-sum(q.runs for q in bat[p]), -(ave(bat[p]) if ave(bat[p]) is not None else -inf), p))
        for j, row in enumerate(d["bat"]):
            if row[i] is None:
                continue
            p = row[i]["player"]
            v = bat[p]
            look.eq(f"{t} {j + 1} with the bat", p, order[j])
            look.eq(f"{t} {p} runs", row[i]["value"], sum(q.runs for q in v))
            if d["one"]:
                look.text(f"{t} {p} average", row[i]["avg"], ave(v), 1)
        order = sorted((p for p in ball if p in can["bowl"] and sum(w.wkts for w in ball[p])), key=lambda p: (-sum(w.wkts for w in ball[p]), sum(w.runs for w in ball[p]) / sum(w.wkts for w in ball[p]), p))
        for j, row in enumerate(d["ball"]):
            if row[i] is None:
                continue
            p = row[i]["player"]
            v = ball[p]
            look.eq(f"{t} {j + 1} with the ball", p, order[j] if j < len(order) else None)
            look.eq(f"{t} {p} wickets", row[i]["value"], sum(w.wkts for w in v))
            if d["one"]:
                look.text(f"{t} {p} bowling average", row[i]["avg"], per(sum(w.runs for w in v), sum(w.wkts for w in v)), 1)
    for k, rows in (("bat", d["bat"]), ("ball", d["ball"])):
        won = [0, 0]
        for a, z in rows:
            if a and z:
                look.eq(f"{k} nobody wins twice", a["avg_won"] and z["avg_won"], False)
                if d["one"] and a["avg"] != z["avg"]:          # (never out: no average, but at least their runs)
                    u, v = (float(q["avg"]) if q["avg"] != "–" else None for q in (a, z))
                    want = (a["value"] > v, False) if u is None else (False, z["value"] > u) if v is None else (u < v, v < u) if k == "ball" else (u > v, v > u)
                    look.eq(f"{k} {a['player']} v {z['player']}: the better average is lit", (a["avg_won"], z["avg_won"]), want)
                n = [q["avg_won"] + q["rate_won"] for q in (a, z)]
                won[0] += n[0] > n[1] or (n[0] == n[1] and a["avg_won"])
                won[1] += n[1] > n[0] or (n[0] == n[1] and z["avg_won"])


@check("40 what every player added", "pages", "")
def c40(look, got):
    o = pair(look, got)
    if not o or not (o[0].get("added") or {}).get("panels"):
        return
    b, x, y, secs, mx, my, each = o
    d = b["added"]
    want = {}
    for t, ms in ((x, mx), (y, my)):
        ids = {m.id for m in ms}
        bat, ball = defaultdict(float), defaultdict(float)
        for s in secs:
            al = innings(look.t)[0][s]
            if not al:
                continue
            kind = al[0].kind
            at = defaultdict(lambda: [0, 0, 0])
            for q in al:
                z = at[q.pos]
                z[0], z[1], z[2] = z[0] + q.runs, z[1] + q.balls, z[2] + q.out
            R, B, O = (sum(z[k] for z in at.values()) for k in range(3))
            if not STAND_OF_NOBODY:         # (a place where fewer than twenty have been out goes with the next one, the last of them with the one before)
                whole, some = [], []
                for q in range(1, 13):
                    some.append(q)
                    if sum(at[z][2] for z in some if z in at) >= 20:
                        whole.append(some)
                        some = []
                if some and whole:
                    whole[-1] += some
                for some in whole or [some]:
                    z = [sum(at[q][k] for q in some if q in at) for k in range(3)]
                    for q in some:
                        at[q] = z
            for q in al:
                if q.team != t or q.m.id not in ids:
                    continue
                r, bl, ou = at[q.pos] if at[q.pos][2] >= 20 or not STAND_OF_NOBODY else (R, B, O)
                bat[q.p] += q.runs - (q.out * r / ou if kind == "multi" else q.balls * r / bl) + (0 if kind == "multi" else (q.balls * ou / bl - q.out) * WORTH[kind])
            sp = [(w, m, n) for m in look.t.pick(section=s) if not m.no_ball() for n in m.inns for w in n.bowl]        # (one who bowled only a wide too)
            r, bl, wk = sum(w.runs for w, _, _ in sp), sum(w.balls for w, _, _ in sp), sum(w.wkts for w, _, _ in sp)
            for w, m, _ in sp:
                if w.team == t and m.id in ids:
                    ball[w.player] += (w.wkts * r / wk - w.runs) if kind == "multi" else w.balls * r / bl - w.runs + (w.wkts - w.balls * wk / bl) * WORTH[kind]
        want[t] = (bat, ball)
    for p in d["panels"]:
        v = want[p["team"]][0 if p["kind"] == "bat" else 1]
        look.eq(f"{p['team']} {p['kind']} in all", p["total"], sum(v.values()), 0.02)
        for r in p["rows"]:
            look.eq(f"{p['team']} {p['kind']} {r['player']}", r["value"], v[r["player"]], 0.0101)
    last = None
    for r in d["together"]:
        bat, ball = want[r["team"]]
        if r["bat"] is None or r["ball"] is None:
            look.eq(f"together {r['player']}", r["both"], bat.get(r["player"], 0) + ball.get(r["player"], 0), 0.0101)
        else:          # (the sum of the two as they're read, each counted on its own below)
            read = lambda v: int(f"{v:.0f}") if abs(abs(v) % 1 - 0.5) > 1e-6 else None      # noqa: E731 - (half a run may be read either way)
            if None not in (read(r["bat"]), read(r["ball"])):
                look.eq(f"together {r['player']}", r["both"], read(r["bat"]) + read(r["ball"]), 1e-9)
        look.eq(f"together {r['player']} with the bat", r["bat"] or 0, bat.get(r["player"], 0), 0.0101)
        look.eq(f"together {r['player']} with the ball", r["ball"] or 0, ball.get(r["player"], 0), 0.0101)
        look.eq("the most first", last is None or r["both"] <= last + 1e-6, True)
        last = r["both"]

"""A player's best and weakest, counted again (see charts.py): how far each place is over or under the usual, which one is named the best, and every sentence that says so (batting positions, the
splits, the innings of a match). The figures they rest on are counted from the cards by charts_players.py and charts_player2.py; here it's what is made of them, by code of its own."""

from __future__ import annotations

import math
import re

from charts import check
from charts_player2 import near, page

K = {"t20": 8, "one": 6, "multi": 5}            # (times out at the usual level mixed in)


def edge(runs, outs, usual, k):
    """% over the usual: with k times out at the usual mixed in where it's over it, as it is where it's under."""
    if not usual:
        return None, None
    mixed, plain = ((runs + k * usual) / (outs + k) / usual - 1) * 100, (runs / outs / usual - 1) * 100 if outs else None
    return mixed, plain


def fair(mixed, plain):
    return plain if plain is not None and plain < 0 else mixed


def pct(said: str):
    """"+23%", "−4%", "2.6×", "about usual" as a number of % over the usual."""
    g = re.fullmatch(r"([+−]?)(\d[\d,]*)%", said)
    if g:
        return (-1 if g[1] == "−" else 1) * int(g[2].replace(",", ""))
    g = re.fullmatch(r"([\d,.]+)(?:×| times.*)", said)
    return (float(g[1].replace(",", "")) - 1) * 100 if g else 0 if said in ("0%", "level", "as usual", "the usual") else None


def same_pct(look, at, said, mine, by=0.51):
    v = pct(said.strip())
    look.eq(at, v is not None and abs(v - mine) <= max(by, abs(mine) * 0.06 if "%" not in said else 0), True) or look.eq(at + ", said", said, round(mine, 1))


@check("the best of a player's places", "players pages", "")
def places(look, got):
    o = page(look, got)
    d = (got.get("batting") or {}).get("positions") if o else None
    if not d or len(o[1]) != 1:
        return
    sec = o[1][0]
    kind = next((m.kind for m in look.t.matches if m.section == sec), "t20")
    rows = {}
    for r in d["table"]:
        outs = r["innings"] - r["not_outs"]
        mixed, plain = edge(r["runs"], outs, r["all_average"], K[kind])
        e = fair(mixed, plain) if mixed is not None else None
        rows[r["position"]] = (r, e)
        near(look, f"no. {r['position']}: over the usual", r["edge"], e, 0.011 + 1.1 / max(r["all_average"] or 1, 1))
        look.eq(f"no. {r['position']}: only a few", r["small"], r["innings"] < 5)
        look.eq(f"no. {r['position']}: made from", tuple(r["parts"][k] for k in ("runs", "outs", "inns")), (r["runs"], outs, r["innings"]))
    ok = {p: e for p, (r, e) in rows.items() if r["innings"] >= 2 and e is not None and (r["runs"] or r["innings"] > r["not_outs"])}          # (not out without a run: nothing to go by)
    order = lambda p: (-round(ok[p]), -rows[p][0]["innings"], -rows[p][0]["runs"], p)                    # noqa: E731  (level as they're shown, in whole per cents)
    # (the usual is in the answer to two figures only, so a place on the very edge of a half may be either)
    edgy = lambda *ps: any(abs(abs(ok[p] - round(ok[p])) - 0.5) < 0.011 + 1.1 / max(rows[p][0]["all_average"] or 1, 1) for p in ps)            # noqa: E731
    best = min(ok, key=order) if len(ok) >= 2 else None
    if best and d["best_position"] in ok and best != d["best_position"] and edgy(best, d["best_position"]):
        best = d["best_position"]
    look.eq("the best place", d["best_position"], best)
    look.eq("the starred place", [r["position"] for r in d["table"] if r["best"]], [best] if best else [])
    if not best:
        return
    r, e = rows[best]
    g = re.match(r"(Best at|Under the average batter wherever they've batted so far; closest at) no\. (\d+): ([\d,]+) runs? in (\d+) innings(?: at ([\d.]+)|, never out), against ([\d.]+) for the average no\. (\d+) here: (?:counted as )?(.+?)(?= \(only a few| ?;|\. |\.$)", d["shows"])
    look.eq("the best place, in words", bool(g), True)
    if g:
        look.eq("the best place: said", (int(g[2]), int(g[3].replace(",", "")), int(g[4]), int(g[7])), (best, r["runs"], r["innings"], best))
        alike = r["average"] is not None and r["all_average"] is not None and f"{r['average']:.1f}" == f"{r['all_average']:.1f}"
        if abs(abs(e) - 0.5) > 0.011 + 1.1 / max(r["all_average"] or 1, 1) and not (alike and 0.5 < -e < 2):
            look.eq("the best place: over the usual at all", g[1] == "Best at", round(e) >= 0 or alike and e > -1.5)
        look.text("the best place: average", g[5] or "–", r["average"], 1)
        look.text("the best place: the usual", g[6], r["all_average"], 1)
        if g[8] == "level with it":
            look.eq("the best place: level", alike and abs(e) < 1.5 + 1.1 / max(r["all_average"], 1), True)
        else:
            same_pct(look, "the best place: counted as", g[8], e, 0.51 + 1.1 / max(r["all_average"], 1))
    long_ = {p: v for p, v in ok.items() if rows[p][0]["innings"] >= 5}
    proven = min(long_, key=order) if long_ and r["innings"] < 5 else None
    g = re.search(r"over a longer run, no\. (\d+) \((.+?) in (\d+) innings\)", d["shows"])
    if g and proven and int(g[1]) in long_ and int(g[1]) != proven and edgy(proven, int(g[1])):
        proven = int(g[1])
    look.eq("the best place over a longer run", g and (int(g[1]), int(g[3])), (proven, rows[proven][0]["innings"]) if proven and proven != best else None)
    said = dict(re.findall(r"no\. (\d+): ([^·]+?)(?= ·|\.$)", d["shows"].split(". ", 2)[-1] if ". no. " in d["shows"] else ""))
    for p, v in ok.items():
        if p != best and str(p) in said:
            same_pct(look, f"no. {p}: said", said[str(p)], v, 0.51 + 1.1 / max(rows[p][0]["all_average"], 1))
    g = re.match(r"no\. (\d+): ([\d,]+) runs?(?: at ([\d.]+)|, never out), usual ([\d.]+)", d["best"])
    look.eq("the best place's line", bool(g) and (int(g[1]), int(g[2].replace(",", ""))), (best, r["runs"]))


SAID = {"Won": "In wins", "Lost": "In defeats", "Drawn": "In draws", "Tied": "In ties", "No result": "In games without a result", "Home": "At home", "Neutral": "On neutral grounds",
        "Stronger half": "Against stronger sides", "Weaker half": "Against weaker sides"}


def fair_ones(rows, value, count, steps):
    """The parts a best and a worst are picked from: those with the most behind them that two or more have."""
    ok = [r for r in rows if r[value] is not None]
    for n in steps:
        g = [r for r in ok if r[count] >= n]
        if len(g) >= 2:
            return g
    return ok if len(ok) == 1 else []


@check("the best and the worst of a split", "players pages", "")
def splits(look, got):
    o = page(look, got)
    if not o:
        return
    balls = o[3]
    for which, d in (("bat", (got.get("batting") or {}).get("splits")), ("bowl", (got.get("bowling") or {}).get("splits"))):
        for s in (d or {}).get("rows") or []:
            rows, low, dec = s["rows"], which == "bowl", 2 if which == "bowl" else 1
            if which == "bowl":          # (counted in overs, off the cards)
                name = {"Their side batted first": True, "Their side bowled first": False}
                side = lambda z: z[0].opp if s["title"] == "Against each team" else z[1].inns[0].team == z[0].team      # noqa: E731, B023
                rows = [dict(r, n=sum(z[0].balls for z in balls if side(z) == name.get(r["label"], r["label"])) / 6) for r in rows]
            fair_ = fair_ones(rows, "value", "n", (40, 20, 10, 5) if low else (10, 5, 3, 2))
            if sum(r["value"] is not None for r in rows) == 1:          # (only home so far: nothing to be best of)
                look.eq(f"{which} {s['title']}: only the one", s["best"].startswith(("Only ", "An average only ", "Not enough yet")) and s["shows"].startswith(("Only ", "An average only ", "Not enough", "Too few")), True)
                continue
            at = f"{which} {s['title']}"
            if which == "bat" and all(not r["value"] for r in rows) and any(r["value"] == 0 for r in rows):          # (nought in every innings)
                if sum(b.runs for b in o[2]):          # (runs in a match that's in none of these parts, one without a result)
                    look.eq(f"{at}: nought in each, runs elsewhere", bool(re.search(r"Too few|Not enough", s["shows"])), True)
                    continue
                look.eq(f"{at}: nought each time", s["shows"], "No runs yet.")
                continue
            if not fair_:
                look.eq(f"{at}: too few to say", bool(re.search(r"Too few|Not enough", s["shows"])), True)
                continue
            if which == "bat" and not any(r["value"] for r in fair_):          # (nought in each part with enough behind it, runs in a smaller one)
                look.eq(f"{at}: nought in each that counts, runs elsewhere", s["best"].startswith("Not enough yet") and s["shows"].startswith("Too few"), True)
                continue
            top, last = (min if low else max)(r["value"] for r in fair_), (max if low else min)(r["value"] for r in fair_)
            num = f"{top:,.{dec}f}"
            look.eq(f"{at}: the best one's figure", num in s["shows"] or f"{top + 1e-9:,.{dec}f}" in s["shows"], True)
            look.eq(f"{at}: the best one's name", any(r["value"] == top and s["best"].startswith((r["label"], SAID.get(r["label"], "?"))) for r in fair_) or "each" in s["best"] or "level" in s["best"] or " and " in s["best"], True) or look.eq(
                f"{at}: the best one, said", s["best"], [r["label"] for r in fair_ if r["value"] == top])
            if len(fair_) > 1:
                g = re.search(r"; worst .+: ([\d,.]+) in ([\d,]+)", s["shows"])
                look.text(f"{at}: the worst one's figure", g[1].rstrip(",") if g else "?", last, dec)
                g = re.match(r"Best .+?: ([\d,.]+) in ([\d,]+) (innings|overs) \((.+?)(?: on their ([\d.]+))?(?: times their ([\d.]+))? overall\)", s["shows"])
                own = got["batting"]["splits"]["overall"] if which == "bat" else None
                if g and own and g[5]:
                    look.text(f"{at}: their own overall", g[5], own, 1)
                    same_pct(look, f"{at}: beside their own", g[4], (top / own - 1) * 100, 0.51 + 100 * ((top + 0.051) / max(own - 0.051, 0.1) - top / own))


@check("innings by innings, over the usual and in words", "players pages", "")
def by_innings(look, got):
    o = page(look, got)
    if not o or len(o[1]) != 1:
        return
    for part, bat in (("bat_innings", True), ("bowl_innings", False)):
        d = got.get(part) or {}
        kind = d.get("kind")
        for v in d.get("views") or []:
            rows = v["rows"]
            if v["key"] not in ("normal", "other", "usual"):
                continue
            pairs = ([("vs_other", "average", "other_average", 1), ("vs_usual", "average", "usual_average", 1), ("sr_vs_other", "strike_rate", "other_sr", 1), ("sr_vs_usual", "strike_rate", "usual_sr", 1)] if bat else
                     [("avg_vs_other", "other_average", "average", 1), ("avg_vs_usual", "usual_average", "average", 1), ("econ_vs_other", "other_economy", "economy", 1), ("econ_vs_usual", "usual_economy", "economy", 1)])
            for r in rows:
                for col, a, b, _ in pairs:
                    near(look, f"{part}, {v['key']}, {r['label']}: {col}", r[col], r[a] - r[b] if r[a] is not None and r[b] is not None else None, 0.0151)
                look.eq(f"{part}, {r['label']}: only a few", r["small"], r["innings"] < 5)
            for r, p in zip(rows, v["parts"]):
                look.eq(f"{part}, {v['key']}, {r['label']}: made from", (p["runs"], p["outs"], p["inns"]) if bat else (p["bruns"], p["wkts"], p["binns"]),
                        (r["runs"], r["innings"] - r["not_outs"], r["innings"]) if bat else (r["runs"], r["wickets"], r["innings"]))
            tp = v["total_parts"]
            look.eq(f"{part}, {v['key']}: made from, all of it", (tp["runs"], tp["outs"], tp["inns"]) if bat else (tp["bruns"], tp["wkts"], tp["binns"]),
                    tuple(sum((r["runs"], r["innings"] - r["not_outs"], r["innings"])[k] if bat else (r["runs"], r["wickets"], r["innings"])[k] for r in rows) for k in range(3)))
            if v["key"] != "normal":
                continue
            named(look, part, bat, kind, v, rows)


def named(look, part, bat, kind, v, rows) -> None:
    """Which innings is named the best and which the weakest: settled, more than 10% apart, and ahead as it is too."""
    e = {}
    for r, p in zip(rows, v["parts"]):
        if r["innings"] < 5:
            continue
        if bat:
            x = edge(r["runs"], r["innings"] - r["not_outs"], r["usual_average"], K[kind])
        elif kind == "t20":
            u, b = r["usual_economy"], p["bballs"]
            x = ((1 - (r["runs"] + 10 * u) / (b + 60) * 6 / u) * 100, (1 - r["runs"] / b * 6 / u) * 100) if u else (None, None)
        else:
            u = r["usual_average"]
            x = ((1 - (r["runs"] + K[kind] * u) / (r["wickets"] + K[kind]) / u) * 100, (1 - r["runs"] / r["wickets"] / u) * 100 if r["wickets"] else -math.inf if r["runs"] else None) if u else (None, None)
        if x[0] is not None:
            e[r["label"]] = x
    best = weak = None
    if len(e) >= 2:
        hi = max(e, key=lambda k: fair(*e[k]))
        lo = min(e, key=lambda k: e[k][1] if e[k][1] is not None and e[k][1] > 0 else e[k][0])
        plain = lambda k: math.inf if e[k][1] is None else e[k][1]      # noqa: E731
        if hi != lo and e[hi][0] - e[lo][0] > 10 and plain(hi) > plain(lo):
            best, weak = hi, lo
        near_ = sorted((fair(*x) for x in e.values()), reverse=True)
        low_ = sorted(x[1] if x[1] is not None and x[1] > 0 else x[0] for x in e.values())
        edgy = abs(e[hi][0] - e[lo][0] - 10) < 0.13 or near_[0] - near_[1] < 0.05 or low_[1] - low_[0] < 0.05          # (two innings as good as each other but for the usual average's rounding: 23.73 and 23.73, 30 December)
        if edgy:
            return
    look.eq(f"{part}: named the best and the weakest", ([r["label"] for r in rows if r["best"]], [r["label"] for r in rows if r["weakest"]]), ([best] if best else [], [weak] if weak else []))
    if best and not v["shows"].startswith("Not enough"):
        b = next(r for r in rows if r["label"] == best)
        col, dec = ("average", 1) if bat or kind != "t20" else ("economy", 2)
        if b[col] is not None:
            look.eq(f"{part}: the best one's figure in the sentence", any(f"{z:.{dec}f}" in v["shows"] for z in (b[col], b[col] + 0.0049, b[col] - 0.0049)), True) or look.eq(f"{part}: the sentence", v["shows"], b[col])


def times(word: str) -> int | None:
    """"once", "twice", "5 times" as a number."""
    g = re.match(r"(once|twice|([\d,]+) times?)", word)
    return None if not g else {"once": 1, "twice": 2}.get(g[1]) or int(g[2].replace(",", ""))


@check("a batter's own boxes: danger, scoreboards, conversion, shelves, form", "players pages", "")
def boxes(look, got):
    o = page(look, got)
    b = got.get("batting") if o else None
    if not b:
        return
    p, secs, mine, _ = o
    f = b["form"]
    runs = [i.runs for i in mine]
    look.eq("form: every innings", f["values"], runs)
    if mine:
        best = max(mine, key=lambda i: i.runs * 2 + (not i.out))
        g = re.match(r"([\d,]+)(\*?) off ([\d,]+) v (.+), (\d\d? \w{3} \d{4})$", f["best"])
        look.eq("form: the best of them", bool(g) and (int(g[1]), g[2] == "*"), (best.runs, not best.out))
        i = [(i.opp, f"{i.m.date.day} {i.m.date:%b %Y}", i.balls) for i in mine if i.m.id == f["best_id"] and (i.runs, i.out) == (best.runs, best.out)]
        look.eq("form: and its match", bool(g) and (g[4], g[5], int(g[3].replace(",", ""))) in i, True)
        look.eq("form: how many", f["shows"].split(" ")[0], f"{len(mine)}")
    d = b.get("danger")
    if d:
        outs = [i.runs for i in mine if i.out]
        for r in d["rows"]:
            lo, hi = (lambda z: (int(z[0]), int(z[1]) if len(z) > 1 else 10**6))(re.findall(r"\d+", r["label"]))
            n = sum(lo <= x <= hi for x in outs)
            look.eq(f"danger {r['label']}: how many", r["note"], f"{n:,} dismissal{'' if n == 1 else 's'}")
    for q in (b.get("came_in") or {}).get("boards") or []:
        if q and q["least"] is not None:
            look.eq(f"{q['name']}: the least that counts", q["least"], q["usual"] / q["outs"] ** 0.5, 0.0101)
        if q:
            z = q["best"]
            at = [i for i in mine if i.pos > 2 and f"{i.runs}{'' if i.out else '*'}" == z["score"] and i.score is not None and f"{i.score}/{i.down}" == z["at"] and i.m.id == z["id"] and i.opp == z["opp"]]
            look.eq(f"{q['name']}: the best one's match", bool(at), True)
    ci = b.get("came_in")
    if ci:
        live = {q["name"].lower(): q for q in ci["boards"] if q and q["average"] is not None and q["usual"] is not None and q["n"] >= 5}
        top = max(live.values(), key=lambda q: q["average"] - q["usual"]) if len(live) >= 2 else None
        g = re.match(r"([a-z ]+): ([\d.]+) in (\d+) innings, others ([\d.]+)$", ci["best"]) if ci["best_label"].startswith("Best when") else None
        look.eq("walked in: the best scoreboard", bool(g) and abs(live[g[1]]["average"] - live[g[1]]["usual"] - top["average"] + top["usual"]) < 0.011 if top and g else bool(g), bool(top))
        g = re.match(r"(?:Most use when the side is|Below the others in their place whatever the position: closest when the side is) ([a-z ]+?)(?::| \()", ci["tell"])
        look.eq("walked in: the sentence names the same one", g[1] if g else None, ci["best"].split(":")[0] if top else None)
    for r in b["convert"]["rows"] if b.get("convert") else []:
        if r["could"] and r["usual"] is not None:
            u = r["usual"] / 100
            look.eq(f"{r['ask']} the least that counts", r["least"], 100 * (u * (1 - u) / r["could"]) ** 0.5, 0.05)
    a = b.get("against")
    if a and a.get("single") and a.get("own"):
        for r in a["rows"]:
            if r["average"] is None:
                look.eq(f"against {r['team']}: on no shelf", r["shelf"], None)
                continue
            q = r["average"] / a["own"]
            if min(abs(q - e) for e in (1.25, 1, 0.87, 0.865, 0.8)) > 0.02 + 0.06 / a["own"]:
                bounds = [float(x) for s in a["shelves"][:3] for x in re.findall(r"[\d.]+", s["says"])[:1]]
                look.eq(f"against {r['team']}: its shelf, as the shelves are written", r["shelf"], sum(r["average"] < z - 1e-9 for z in bounds))


@check("luck: how many times, and how many meetings", "players pages", "")
def early(look, got):
    """"Too early to say: twice in 4 meetings so far": the times and the meetings, off the cards; and a mark is never early where there's enough."""
    o = page(look, got)
    if not o or len(o[1]) != 1:
        return
    p, secs, mine, balls = o
    from charts_players import innings, spells
    bats, bowls = innings(look.t)[1], spells(look.t)[1]
    for d, them_bat in (((got.get("batting") or {}).get("nemesis"), False), ((got.get("bowling") or {}).get("bunnies"), True)):
        for r, x in zip((d or {}).get("rows") or [], (d or {}).get("lucks") or []):
            g = re.match(r"Too early to say: (once|twice|\d+ times) in (\d+) meetings? so far", x["tip"])
            if not g:
                continue
            batter, bowler = (r["label"], p) if them_bat else (p, r["label"])
            of = {(w[1].id, w[2].no) for w in bowls.get(bowler, []) if w[1].section == secs[0]}
            met = sum((i.m.id, i.x.no) in of for i in bats.get(batter, []) if i.section == secs[0])
            look.eq(f"{batter} and {bowler}: meetings", int(g[2]), met)
            look.eq(f"{batter} and {bowler}: times", times(g[1]), r["value"])
            look.eq(f"{batter} and {bowler}: too few to say", met < 8, True)
    for s in ((got.get("batting") or {}).get("splits") or {}).get("rows") or []:
        x = s.get("luck")
        g = x and re.match(r"Too early to say: (once|twice|\d+ times) so far", x["tip"])
        if g and s["ahead"]:
            n = next(r["n"] for r in s["rows"] if r["label"] == s["ahead"])
            look.eq(f"{s['title']}: times it's been so", times(g[1]), n)

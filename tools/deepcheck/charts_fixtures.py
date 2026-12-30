"""Fixtures counted again (see charts.py): the schedule and the season ahead, milestones in reach, and every goal: what's been done, from the cards; what's to come, from each match's own chance
(the site's, checked elsewhere), put together here in another way (every order the results could come in, one after the other)."""

from __future__ import annotations

import math
import re
from collections import Counter

from charts import april, check, ordinal
from charts_players import innings, spells

FORMATS = {"Tests": "Test", "ODIs": "ODI", "T20Is": "T20I", "T20s": "T20", "one-day games": "List A", "first-class games": "First-class", "matches in The Hundred": "The Hundred",
           "Hundred games": "The Hundred", "The Hundred games": "The Hundred", "The Hundred matches": "The Hundred"}
STEPS = None


def ahead(look, team: str):
    """The matches still to come in the schedule kept with the career, each with its chance; None where the schedule isn't at hand."""
    c = look.t.career
    sched = getattr(c, "_schedule", None)
    if sched is None:
        return None
    kept = look.t.__dict__.setdefault("_ahead", {})
    if team not in kept:
        from ccstats import fixtures as FX
        from ccstats import planning as PLN
        tracked = FX.tracked(c, sched, (team,))
        kept[team] = (tracked, [] if tracked is None or tracked.empty else list(PLN.coming(c, tracked, team).itertuples()))
    return kept[team]


def of_side(t, team: str, fmt: str, seasons: dict | None = None, season: str = "") -> list:
    return sorted((m for m in t.matches if m.format == fmt and team in m.teams and (not season or seasons.get(m.id) == season)), key=lambda m: (m.date, m.id))


def in_april(rows: list, fmt: str, season: str) -> list:
    y = int(season[:4])
    return [r for r in rows if r.format == fmt and r.anchor == r.anchor and (r.anchor.year, r.anchor.month) >= (y, 4) and (r.anchor.year, r.anchor.month) < (y + 1, 4)]


def pc(text: str):
    """The chance a goal says: a number, or ("under", 1), ("over", 99)."""
    q = re.search(r"chance of [^%]*?(under |over )?(\d+)%\.?$", text)
    return (q[1] or "", int(q[2])) if q else None


def chance(look, what: str, said, want: float) -> None:
    if said is None:
        look.eq(what, None, round(want, 1))
    elif said[0]:
        look.eq(what, True, want < said[1] + 0.01 if said[0].startswith("under") else want > said[1] - 0.01)
    else:
        look.eq(what, said[1], want, by=0.51)


def all_ways(rows: list, start: dict, step) -> dict:
    """{state: how likely} after these matches, one after the other: `step(state, "W" | "D" | "L")`."""
    now = dict(start)
    for r in rows:
        nxt: dict = {}
        for s, p in now.items():
            for k, x in (("W", r.win), ("D", r.draw), ("L", r.lose)):
                q = step(s, k)
                nxt[q] = nxt.get(q, 0.0) + p * x / 100
        now = nxt
    return now


def record(ms: list, team: str, drawn: str = ", {} drawn") -> str:
    n = Counter(m.side(team) for m in ms)
    return f"{n['W']} won, {n['L']} lost" + (drawn.format(n["D"]) if n["D"] else "")


@check("Fixtures: every goal", "pages", "/api/fixtures")
def goals(look, got):
    if look.path != "/api/fixtures" or got.get("tab") != "Goals" or not (got.get("body") or {}).get("goals"):
        return
    t = look.t
    of = april(t, frozenset(m.section for m in t.matches))
    last = max(m.date for m in t.matches)
    for g in got["body"]["goals"]:
        lab, text, status = g["label"], g["text"], g["status"]
        look.eq(f"{lab}: a mark for it", bool(g["badge"]) and (g["done"] >= 1) == (status == "achieved") or status not in ("achieved",) and g["done"] <= 1, True)
        if q := re.match(r"(.+): unbeaten at home in (.+) in (\d{4}–\d\d)$", lab):
            team, fmt, sea = q[1], FORMATS[q[2]], q[3]
            ms = [m for m in of_side(t, team, fmt, of, sea) if m.where(team) == "home"]
            n = Counter(m.side(team) for m in ms)
            over = last.year > int(sea[:4]) + 1 or last.year == int(sea[:4]) + 1 and last.month >= 4
            look.eq(f"{lab}: how it stands", status == "missed" if n["L"] or over and not ms else status == "achieved" if over else status in ("to come", "on course", "at risk", "under way"), True)
            if n["L"]:
                f = next(m for m in ms if m.side(team) == "L")
                look.eq(lab, text, f"Lost at home to {f.other(team)} ({f.date:%d %b %Y}). Home record: {record(ms, team)}.")
            elif ms:
                look.eq(lab, record(ms, team) in text and f" in {len(ms)} " in text, True)
            else:
                look.eq(lab, text.startswith("No home games"), True)
            a = ahead(look, team) if "chance of" in text else None
            if a:
                up = [r for r in in_april(a[1], fmt, sea) if r.venue == "home"]
                look.eq(f"{lab}: left", f"{len(up)} home " in text, True)
                chance(look, f"{lab}: the chance", pc(text), 100 * math.prod(1 - r.lose / 100 for r in up))
        elif q := re.match(r"(.+): beat (.+) in (.+) in (\d{4}–\d\d)$", lab):
            team, opp, fmt, sea = q[1], q[2], FORMATS.get(q[3]), q[4]
            ms = [m for m in of_side(t, team, fmt, of, sea) if opp in m.teams]
            n = Counter(m.side(team) for m in ms)
            if ms:
                look.eq(lab, f"{n['W']}–{n['L']}" + (f" ({n['D']} drawn)" if n["D"] else "") in text, True)
            else:
                look.eq(lab, text.startswith(("Not played", "Didn't play")), True)
            a = ahead(look, team) if "chance of" in text else None
            if a:
                up = [r for r in in_april(a[1], fmt, sea) if r.opponent == opp]
                look.eq(f"{lab}: left", re.search(r"; (\d+) ", text)[1], str(len(up)))
                w = all_ways(up, {n["W"] - n["L"]: 1.0}, lambda s, k: s + {"W": 1, "D": 0, "L": -1}[k])
                chance(look, f"{lab}: the chance", pc(text), 100 * sum(p for s, p in w.items() if s > 0))
        elif q := re.match(r"(.+): win (\d+) (.+) in a row in (\d{4}–\d\d)$", lab):
            team, need, fmt, sea = q[1], int(q[2]), FORMATS.get(q[3]), q[4]
            best = cur = 0
            ms = of_side(t, team, fmt, of, sea)
            for m in ms:
                k = m.side(team)
                if k != "N":
                    cur = cur + 1 if k == "W" else 0
                    best = max(best, cur)
            look.eq(lab, text.split(";")[0].rstrip("."), f"Won {best} in a row" if best >= need else text.split(";")[0].rstrip(".") if not ms else (f"Best run that season: {best}" if best else "No win that season") if status == "missed"
                    else f"Best run so far {best}")
            if best < need and ms and status != "missed":
                look.eq(f"{lab}: now", f"; {cur} in a row now" in text, True)
            a = ahead(look, team) if "chance of" in text else None
            if a:
                up = in_april(a[1], fmt, sea)
                w = all_ways(up, {(cur, False): 1.0}, lambda s, k: (s[0] + 1 if k == "W" else 0, s[1] or k == "W" and s[0] + 1 >= need))      # noqa: B023
                chance(look, f"{lab}: the chance", pc(text), 100 * sum(p for s, p in w.items() if s[1]))
        elif q := re.match(r"(.+): (\d+) (.+) wins? in (\d{4})$", lab):
            team, need, fmt, y = q[1], int(q[2]), q[3], int(q[4])
            won = sum((m.winner or (m.tiebreak if m.how == "tie" else "")) == team for m in of_side(t, team, fmt) if m.date.year == y)          # (a drawn final is no win, whoever got the cup)
            look.eq(lab, re.match(r"([\d,]+) of", text)[1], f"{won}")
            look.eq(f"{lab}: got there", status == "achieved", won >= need)
            a = ahead(look, team) if "on course for" in text else None
            if a:
                up = [r for r in a[1] if r.format == fmt and (r.anchor != r.anchor or r.anchor.year >= 2200) * (y == last.year) + (r.anchor == r.anchor and r.anchor.year == y)]
                e = won + sum(r.win for r in up) / 100
                look.eq(f"{lab}: on course for", int(re.search(r"about (\d+)", text)[1]), e, by=0.501)
                look.eq(f"{lab}: left", ("the only " if len(up) == 1 else f"the {len(up)} ") in text, True)
                look.eq(f"{lab}: how it looks", status, "on course" if e >= need - 0.5 and won + len(up) >= need else "at risk")
        elif q := re.match(r"(.+): ([\d,]+) (.+) (runs|wickets) (?:in their career|in (\d{4}))$", lab):
            p, need, fmt, what, y = q[1], int(q[2].replace(",", "")), q[3], q[4], q[5]
            now = sum(i.runs for i in innings(t)[1].get(p, []) if i.m.format == fmt and (not y or i.m.date.year == int(y))) if what == "runs" else \
                sum(w.wkts for w, m, _ in spells(t)[1].get(p, []) if m.format == fmt and (not y or m.date.year == int(y)))
            look.eq(lab, text.split(" of ")[0], f"{now:,}")
            look.eq(f"{lab}: got there", status == "achieved", now >= need)
            if q := re.search(r"about ([\d,]+) with the (\d+) .*there in about (\d+) match", text):            # (what each match brings, said two ways)
                more, n, k = int(q[1].replace(",", "")) - now, int(q[2]), int(q[3])
                look.eq(f"{lab}: the two agree", True, (more - 0.51) / n * (k - 1) - 0.01 < need - now <= (more + 0.51) / n * k * 1.35 + 0.01 if more > 0 else True)
        elif q := re.match(r"(.+): (?:an? |(\d+) )(hundred|five-for)s? in (.+) in (\d{4}–\d\d)$", lab):
            p, need, fmt, sea = q[1], int(q[2] or 1), FORMATS.get(q[4]), q[5]
            n = sum(i.runs >= 100 for i in innings(t)[1].get(p, []) if i.m.format == fmt and of[i.m.id] == sea) if q[3] == "hundred" else \
                sum(w.wkts >= 5 for w, m, _ in spells(t)[1].get(p, []) if m.format == fmt and of[m.id] == sea)
            look.eq(lab, 0 if text.startswith("No ") else int(re.match(r"\D*(\d+)", text)[1]), n)
            look.eq(f"{lab}: got there", status == "achieved", n >= need)
        elif q := re.match(r"(.+): (batting|bowling) average of ([\d.]+) or (?:more|less) in (.+) in (\d{4}–\d\d)$", lab):
            p, bat, aim, fmt, sea = q[1], q[2] == "batting", float(q[3]), FORMATS.get(q[4]), q[5]
            g_ = [i for i in innings(t)[1].get(p, []) if i.m.format == fmt and of[i.m.id] == sea] if bat else [w for w in spells(t)[1].get(p, []) if w[1].format == fmt and of[w[1].id] == sea]
            if not g_:
                look.eq(lab, text.startswith(("Not ", "Didn't play that season")), True)
                continue
            runs, outs = (sum(i.runs for i in g_), sum(i.out for i in g_)) if bat else (sum(w.runs for w, *_ in g_), sum(w.wkts for w, *_ in g_))
            if q := re.match(r"Averaging ([\d.,]+) from (\d+) \w+ \(([\d,]+) \w+\)", text):
                look.eq(lab, (int(q[2]), int(q[3].replace(",", ""))), (len(g_) if bat else len({w[1].id for w in g_}), runs if bat else outs))
                look.text(f"{lab}: the average", q[1], runs / outs if outs else None, 2)
                n = len(g_) if bat else len({w[1].id for w in g_})
                if status in ("achieved", "missed") and outs:
                    look.eq(f"{lab}: got there", status == "achieved", n >= 5 and (runs / outs >= aim if bat else runs / outs <= aim))
        elif q := re.match(r"(.+): top (run-scorer|wicket-taker) in (?:the )?(.+?)(?: in)? (\S+)$", lab):
            p, bat, sec, sea = q[1], q[2] == "run-scorer", q[3], q[4]
            here = [m for m in t.matches if sec in (m.section, m.event) and m.season == sea]
            if not here:
                continue
            tot: Counter = Counter()
            ids = {m.id for m in here}
            for m in here:
                for x in m.inns:
                    for b in x.bat if bat else x.bowl:
                        tot[b.player] += (b.runs or 0) if bat else (b.wkts or 0)
            if q := re.match(r"(?:(Top|Level at the top|\d+\w\w)) with ([\d,]+|no )", text):
                look.eq(lab, 0 if q[2] == "no " else int(q[2].replace(",", "")), tot[p])
                if q[1][0].isdigit():
                    look.eq(f"{lab}: the place", q[1], ordinal(1 + sum(v > tot[p] for v in tot.values())))
            look.eq(f"{lab}: got there", status == "achieved", bool(ids) and tot[p] == max(tot.values(), default=0) > 0) if status in ("achieved", "missed") else None


@check("Fixtures: the schedule and the season ahead", "pages", "/api/fixtures")
def season_ahead(look, got):
    if look.path != "/api/fixtures" or got.get("tab") != "Schedule" or not (got.get("body") or {}).get("rows"):
        return
    b, team, t = got["body"], got["team"], look.t
    n = Counter(r["status"] for r in b["rows"])
    k = dict((x[0], x[1]) for x in b["kpis"])
    look.eq("played", int(k["Played"].split(" of ")[0]), n["played"])
    res = Counter(r["result"].split(" · ")[0] for r in b["rows"] if r["status"] == "played")
    look.eq("won and lost", k["Won–lost"].split(" ")[0], f"{res['W']}–{res['L']}")
    for r in b["rows"]:
        if r["status"] == "played" and r.get("when"):
            ms = [m for m in t.matches if team in m.teams and f"{m.date:%d %b %Y}" == r["when"]]
            look.eq(f"{r['series']} {r['no']}: its result", any(r["result"].startswith({"W": "W", "L": "L", "D": "D", "T": "", "N": ""}[m.side(team)]) for m in ms), True)
    o = b.get("outlook")
    if not o:
        return
    y = int(re.search(r"(\d{4})–", o["title"])[1])
    inside = lambda d: (d.year, d.month) >= (y, 4) and (d.year, d.month) < (y + 1, 4)      # noqa: E731
    mine = [m for m in t.matches if team in m.teams and inside(m.date)]
    now = Counter(m.side(team) for m in mine)
    q = {a: v for a, v in o["kpis"]}
    look.eq("the record so far", q["Record so far"], f"{now['W']}–{now['L']}" + (f" ({now['D']} D)" if now["D"] else ""))
    a = ahead(look, team)
    if a is None:
        return
    rows = [r for r in a[1] if r.anchor == r.anchor and inside(r.anchor)]
    known = [r for r in rows if r.known]
    look.eq("left", int(re.match(r"\d+", o["left"])[0]), len(known))
    w, lo, d = (now[x] + sum(getattr(r, c) for r in rows) / 100 for x, c in (("W", "win"), ("L", "lose"), ("D", "draw")))
    q2 = re.match(r"(\d+)–(\d+)(?: \((\d+) D\))?$", q["Heading for"])
    for what, page, v in (("won", q2[1], w), ("lost", q2[2], lo), ("drawn", q2[3] or 0, d)):
        look.eq(f"heading for: {what}", int(page), v, by=0.501)
    ways = all_ways(rows, {0: 1.0}, lambda s, k_: s + (k_ == "W"))
    upto = lambda x: sum(p for s, p in ways.items() if s <= x)      # noqa: E731
    low, high = (min(x for x in range(len(rows) + 1) if upto(x) >= z - 1e-12) + now["W"] for z in (0.1, 0.9))
    look.eq("likely wins", q["Likely wins"], f"{low} to {high}")
    share = [100 * r.win / (r.win + r.lose) if r.win + r.lose else 50 for r in known]
    lev = ["easy" if s >= 60 else "hard" if s <= 40 else "even" for s in share]
    look.eq("easy, even, hard", q["Easy · even · hard"], " · ".join(str(lev.count(x)) for x in ("easy", "even", "hard")))
    look.eq("each match's chance", [(x["value"], x["level"]) for x in o["bars"]], [(round(r.win, 1), v) for r, v in zip(known, lev)])
    if len(known) >= 3 and o.get("tough"):
        i = min(range(len(known) - 2), key=lambda i: sum(share[i:i + 3]))
        look.eq("the toughest three", int(re.search(r"averages (\d+)%", o["tough"])[1]), sum(r.win for r in known[i:i + 3]) / 3, by=0.51)
        look.eq("against whom", re.findall(r"v (.+?) \(", o["tough"]), [r.opponent for r in known[i:i + 3]])
    for f, rec, left, heading in o["by_format"]["rows"]:
        g = [m for m in mine if m.format == f]
        c, u = Counter(m.side(team) for m in g), [r for r in rows if r.format == f]
        look.eq(f"{f}: so far and left", (rec.split(" ")[0], left), (f"{c['W']}–{c['L']}", len(u)))
        h = re.match(r"(\d+)–(\d+)", heading)
        look.eq(f"{f}: heading for", int(h[1]), c["W"] + sum(r.win for r in u) / 100, by=0.501)
        look.eq(f"{f}: heading for, lost", int(h[2]), c["L"] + sum(r.lose for r in u) / 100, by=0.501)


@check("Fixtures: milestones in reach", "pages", "/api/fixtures")
def milestones(look, got):
    if look.path != "/api/fixtures" or got.get("tab") != "Milestones" or not (got.get("body") or {}).get("table"):
        return
    t, team = look.t, got["team"]
    from ccstats.players import STEPS as steps
    rows = got["body"]["table"]["rows"]
    within = int(re.match(r"(\d+|none) in the matches", got["body"]["right"])[1].replace("none", "0"))
    look.eq("how many are in reach", sum(not r[5].startswith("needs about") for r in rows), min(within, len(rows)))
    for p, fmt, nxt, needs, each, when in rows:
        what = nxt.split(" ")[1]
        ms = of_side(t, team, fmt)
        ids = {m.id for m in ms}
        now = sum(i.runs for i in innings(t)[1].get(p, []) if i.m.id in ids and i.x.team == team) if what == "runs" else \
            sum(w.wkts for w, m, x in spells(t)[1].get(p, []) if m.id in ids and x.team != team)
        target = next(s for s in steps[what] if s > now)
        look.eq(f"{p}, {fmt} {what}", (nxt, needs), (f"{target:,} {what}", f"{target - now:,}"))
        lately = {m.id for m in sorted(ms, key=lambda m: (m.order, m.date, m.id))[-5:]}
        look.eq(f"{p}: in the side lately", any(b.player == p for m in ms if m.id in lately for x in m.inns for b in x.bat), True)
        a = ahead(look, team)
        up = [r for r in a[1] if r.format == fmt] if a else []
        if not up:
            continue
        rate, short = float(each.replace(",", "")), target - now
        if q := re.match(r"needs about ([\d,]+) match(?:es)?; (\d+) left", when):
            look.eq(f"{p}: how many are left", int(q[2]), len(up))
            look.eq(f"{p}: out of reach", int(q[1].replace(",", "")) > len(up), True)
        else:
            look.eq(f"{p}: in reach", (rate + 0.06) * len(up) * 1.6 >= short, True)              # (each match by its competition's own rate: near enough their average)

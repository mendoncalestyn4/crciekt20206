"""The rest of the record books counted again (see charts.py): the best 20, 30 or 40 innings in a row, what's written under each list (a near miss, the next best, a shared record), the places
of the stands, the table of reigns, what it would take to break the season's record, and the milestone races."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from statistics import median

from charts import check
from charts_players import innings, spells

UNITS = {"Most sixes in an innings": "six", "Most chases finished": "chase"}


def books(look, got) -> bool:
    return look.path == "/api/records" and bool(got.get("ticked"))


@check("Records: the best innings in a row", "pages", "/api/records")
def stretches(look, got):
    if not books(look, got) or not got.get("stretches"):
        return
    s, secs = got["stretches"], set(got["ticked"])
    n, team = s["n"], "" if s["team"] == "Everyone" else s["team"]
    of = {m.id for m in look.games(got)}
    kinds = {look.t.by_id[i].kind for i in of}
    by = {"bat": defaultdict(list), "bowl": defaultdict(list)}
    for sec in secs:
        for i in innings(look.t)[0][sec]:
            if i.m.id in of and 1 <= i.pos <= 7 and (not team or i.team == team):
                by["bat"][i.p].append((i.m.order, i.x.no, i.runs, i.out, i.balls or 0, i.team, i.m))
        for w, m, x in spells(look.t)[0][sec]:
            if m.id in of and w.balls >= (10 if "Hundred" in m.format else 12) and (not team or w.team == team):
                by["bowl"][w.player].append((m.order, x.no, w.runs, w.wkts, w.balls, w.team, m))
    for part in s["parts"]:
        bat, best = part["side"] == "bat", {}
        for p, v in by[part["side"]].items():
            v.sort(key=lambda z: z[:2])
            for k in range(len(v) - n + 1):
                q = v[k:k + n]
                runs, second, balls = (sum(z[j] for z in q) for j in (2, 3, 4))
                if not bat and not second:
                    continue
                avg = runs / max(second, 1)
                worth = avg * (runs / balls * 100 if balls else 0) / 100 if bat and kinds == {"t20"} else avg
                if p not in best or (worth > best[p][0] + 1e-9 if bat else worth < best[p][0] - 1e-9):
                    best[p] = (worth, avg, runs, second, balls, q[0][6], q[-1][6], q[-1][5])
        name = f"best {n} in a row, {part['side']}"
        if not best:
            most = max((len(v) for v in by[part["side"]].values()), default=0)
            look.eq(f"{name}: none", (len(part["rows"]), int((re.search(r"the most is (\d+)", part["none"]) or [0, 0])[1])), (0, most if most else 0))
            continue
        look.eq(f"{name}: how many players", part["count"], len(best))
        order = sorted((round(x[0], 6) for x in best.values()), reverse=bat)
        look.eq(f"{name}: how many shown", len(part["rows"]), min(10, len(best)))
        for r in part["rows"]:
            w = best.get(r["player"])
            if not w:
                look.eq(f"{name}: {r['player']}", "listed", "no such stretch")
                continue
            look.eq(f"{name}: {r['player']}", r["average"], w[1], by=0.0501)
            look.eq(f"{name}: {r['player']}'s place", r["place"], 1 + sum((x > round(w[0], 6)) if bat else (x < round(w[0], 6)) for x in order))
            look.eq(f"{name}: {r['player']}, from when to when", (r["first_id"], r["last_id"], r["start"], r["end"], r["team"]), (w[5].id, w[6].id, str(w[5].date)[:10], str(w[6].date)[:10], w[7]))
            a = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", r["line"].replace("twice", "2 times").replace("once", "1 time").replace("never", "0 times"))]
            want = [w[2], w[3], w[2] / w[4] * 100 if w[4] else 0] if bat else [w[3], w[2], w[2] / w[4] * 6]
            look.eq(f"{name}: {r['player']}'s figures", len(a) == 3 and all(abs(x - y) <= z for x, y, z in zip(a, want, (0, 0, 0.501 if bat else 0.00501))), True)
        t = max(best.values(), key=lambda x: x[0]) if bat else min(best.values(), key=lambda x: x[0])
        look.eq(f"{name}: the best ever", float(re.search(r"(?:averaged|at) ([\d,.]+\d)", part["best"])[1].replace(",", "")), t[1], by=0.0501)


@check("Records: what's written under each list", "pages", "/api/records")
def under(look, got):
    if not books(look, got):
        return
    from charts_leaders import number
    for g in got["groups"]:
        for tb in g["tables"]:
            name, rows, near = tb["title"], tb["rows"], tb.get("near") or ""
            first = [r for r in rows if r[0] == "1"]
            if len(first) > 1:
                who = re.fullmatch(r"🤝 shared by (\d+): (.+)", near)
                look.eq(f"{name}: shared by", who and (int(who[1]), who[2]), (len(first), ", ".join(r[1].replace(" 🆕", "") for r in first)))
                continue
            if len(rows) < 2:
                look.eq(f"{name}: nobody else", near, "")
                continue
            a, b = rows[0], rows[1]
            x, y = number(name, a[2]), number(name, b[2])
            if isinstance(x, tuple):
                gap, of = (x[0] - y[0], x[0]) if x[0] != y[0] else (0, x[0])
                said = f"{gap} wicket{'s' if gap != 1 else ''} short" if gap else f"the same wickets for {x[1] - y[1]} more run{'s' if x[1] - y[1] != 1 else ''}"
            else:
                gap, of = abs(x - y), abs(x)
                word = UNITS.get(name, "wicket" if "wickets" in name else "run")
                word = word if gap == 1 else {"six": "sixes"}.get(word, word + "s")
                said = f"{gap:,} {word} {'more' if name.startswith('Lowest') else 'short'}"
                if not gap and name == "Highest individual scores":
                    said = "the same score, but out"
                if name == "Most wickets in a season" and not gap:          # (the runs they gave: not on the page)
                    look.eq(f"{name}: the same wickets", "the same wickets for" in near, True)
                    continue
            head = "😬 Near miss" if gap <= max(1, of / 10) else "Next best"
            look.eq(f"{name}: what's under it", near, f"{head} · {b[2]} by {b[1].replace(' 🆕', '')} ({said})")
    for w in got.get("stands") or []:
        v = [int(re.sub(r"\D", "", x["runs"])) for x in w["rows"]]
        look.eq(f"stands for the {w['wicket']}: the places", [x["place"] for x in w["rows"]], [1 + sum(q > z for q in v) for z in v])
    t = got.get("timeline")
    if t and t.get("throne"):
        r = t["throne"]["reigns"]
        # (a record stands till today, the career's latest day, whatever was played then; one of a season that's over, till its last match)
        ms, newest = look.t.matches, max(look.t.matches, key=lambda m: (m.date, m.id))
        picked = got.get("picked_seasons") or []
        end = newest.date if not picked or str(newest.season) in picked else max(m.date for m in ms if m.section in got["ticked"] and str(m.season) in picked)
        look.eq("the record stands till", str(t["throne"]["end"])[:10], str(end)[:10])
        look.eq("the days it has stood", r[-1]["days"], max((end - look.t.by_id[r[-1]["id"]].date).days, 0))
        look.eq("the reigns' table", [x[:3] for x in t["table"]["rows"]], [[q["n"], q["holder"], f"{q['value']} {q['more']}".strip()] for q in r])
        look.eq("the reigns' table: when", [(x[-2], x[-1]) for x in t["table"]["rows"]], [(dm(q["start"]), dm(z["start"]) if z else "still stands") for q, z in zip(r, [*r[1:], None])])
        for x, q in zip(t["table"]["rows"], r):
            m = look.t.by_id[q["id"]]
            if "Team" in t["table"]["cols"]:            # (a player's record: their side, and whom it was made against; a season's total is against nobody)
                look.eq(f"the reigns' table: {x[1]}'s side", x[3], q["team"])
            look.eq(f"the reigns' table: {x[1]} against", x[t["table"]["cols"].index("Against")], "" if "season" in t["pick"] else m.other(q["team"]))
            look.eq(f"the reigns: {x[1]}'s match", str(m.date)[:10], q["start"])


def dm(d: str) -> str:
    import datetime
    return f"{datetime.date.fromisoformat(d).day} {datetime.date.fromisoformat(d):%b %Y}"


# ------------------------------------------------------------------ what to expect of somebody in a match of their side's
def brings(t, sec: str) -> dict:
    """{(player, side): what to expect of them in each of the side's matches still to come, this season's rate with their own usual mixed in (12 matches' worth; the usual: the side's last 24 matches
    before this season, with 8 of the usual for their place in the order), by how often they're picked}: runs and wickets, with the parts the chances need."""
    keep = t.__dict__.setdefault("_brings", {})
    if sec in keep:
        return keep[sec]
    ms = sorted(t.pick(section=sec), key=lambda m: m.order)
    if not ms:
        return {}
    cur, nth, games = sorted({m.season for m in ms})[-1], Counter(), []
    for m in ms:
        for side in m.teams:
            at, own = nth[side], defaultdict(lambda: [[], 0, 0])
            nth[side] += 1
            for x in m.listed:
                if x.team == side:
                    for b in x.bat:
                        own[b.player][0].append(b.pos)
                        own[b.player][1] += b.runs or 0
            if m.no_ball():
                pass
            for x in m.inns:
                if x.opp == side:
                    for w in x.bowl:
                        if w.balls and w.player in own:
                            own[w.player][2] += w.wkts
            for p, (pos, runs, wk) in own.items():
                if pos:
                    told = [x for x in pos if x is not None]              # (one known only by their bowling: they played, and nobody knows where they'd have batted)
                    games.append((side, p, m.season, at, median(told) if told else None, runs, wk))
    out = {}
    if games:
        usual, first, last = defaultdict(list), {}, {}
        for g in games:
            if g[4] is not None:
                usual[round(g[4])].append(g[5:])
            if g[2] == cur:
                first[g[0]], last[g[0]] = min(first.get(g[0], 10**9), g[3]), max(last.get(g[0], -1), g[3])
        now, past, all_ = defaultdict(list), defaultdict(list), defaultdict(list)
        for g in games:
            all_[g[1], g[0]].append(g[5:])
            if g[2] == cur:
                now[g[1], g[0]].append(g)
            elif g[0] in first and g[3] >= first[g[0]] - 24:
                past[g[1], g[0]].append(g)
        spread = []
        for k in (0, 1):
            top = bottom = 0.0
            for v in all_.values():
                mean = sum(x[k] for x in v) / len(v)
                if len(v) >= 10 and mean > 0:
                    top, bottom = top + sum((x[k] - mean) ** 2 for x in v), bottom + len(v) * mean ** 2
            spread.append((top / bottom) ** 0.5 if bottom else 1.0)
        for (p, side), v in now.items():
            played = last[side] - first[side] + 1
            picked = (len(v) + 0.5) / (played + 1)
            told = [g[4] for g in v if g[4] is not None]
            place, z = usual[round(median(told))] if told else [], past[p, side]
            row = dict(app=len(v), played=played, picked=picked)
            for k, what in enumerate(("runs", "wickets")):
                prior = (sum(g[5 + k] for g in z) + 8 * (sum(x[k] for x in place) / len(place) if place else 0)) / (len(z) + 8)
                so = sum(g[5 + k] for g in v)
                row[what] = (so, (so + 12 * prior) / (len(v) + 12), spread[k])
            out[p, side] = row
    keep[sec] = out
    return out


@check("Records: what it would take, and the races", "pages", "/api/records")
def pace(look, got):
    if not books(look, got):
        return
    t = look.t
    for b in (got.get("pace") or {}).get("blocks") or []:
        sec = b["section"]
        of, each = [m for m in t.pick(section=sec)], brings(t, sec)
        seasons = sorted({m.season for m in of})
        cur, before = seasons[-1], seasons[-2] if len(seasons) > 1 else None
        for part in b["parts"]:
            what, k = part["what"], ("runs", "wickets").index(part["what"])
            best = {}
            for s in seasons[:-1]:
                tot = Counter()
                for m in of:
                    if m.season == s and not m.no_ball():
                        for x in m.inns:
                            for q in x.bowl if k else x.bat:
                                tot[q.player] += (q.wkts if k else q.runs) or 0
                for p, v in tot.items():
                    best.setdefault(v, []).append((p, s))
            rec = max(best) if best else 0
            if not part["rows"]:
                continue
            look.eq(f"{sec}, {what}: the record", (part["record"], tuple(part["holder"].rsplit(", ", 1)) in best[rec]), (rec, True))
            every = []
            for (p, side), x in each.items():
                so, in_, cv = x[what]
                n_now, n_then = (sum(m.season == s and side in m.teams for m in of) for s in (cur, before))
                left = max(n_then - n_now, 0)
                row = next((r for r in part["rows"] if (r["player"], r["team"]) == (p, side)), None)
                if row and row["by"] == "schedule":
                    left = row["left"]
                if so <= 0 or x["played"] < 2 or not left:
                    look.eq(f"{sec}, {what}: {p} is there", bool(row), False)
                    continue
                sd, pk = cv * in_, x["picked"]
                whole = max(left * (pk * (sd ** 2 + in_ ** 2) - (pk * in_) ** 2) + (left * pk * sd) ** 2 / (x["app"] + 12), 1e-9) ** 0.5
                short = rec + 1 - so
                chance = 100.0 if short <= 0 else 50 * (1 - math.erf((short - 0.5 - pk * in_ * left) / whole / 2 ** 0.5))
                every.append((chance, row is not None))
                if row:
                    look.eq(f"{sec}, {what}: {p} so far, matches and left", (row["now"], row["matches"], row["left"]), (so, x["played"], left))
                    look.eq(f"{sec}, {what}: {p} usually", row["usual"], pk * in_, by=0.0101 * max(1, pk * in_ / 10))
                    look.eq(f"{sec}, {what}: {p} needs", row["need"], max(short, 0) / left, by=0.00501)
                    look.eq(f"{sec}, {what}: {p}'s chance", row["chance"], chance, by=0.06 + chance * 0.002)
                    look.eq(f"{sec}, {what}: {p} is on course for", row["projected"], so + pk * in_ * left, by=0.5 + 0.02 * left)
                    c = row["chance"]
                    look.eq(f"{sec}, {what}: {p}'s chance in words", row["says"] in {"under 1%" if v < 0.95 else "over 99%" if v > 99 else f"{v:.0f}%" for v in (c - 0.0051, c, c + 0.0051)}, True)          # (said from the figure before it was rounded)
            if all(r["by"] != "schedule" for r in part["rows"]):
                shown = [c for c, s in every if s]
                look.eq(f"{sec}, {what}: the likeliest are the ones shown", all(c <= min(shown) + 0.02 for c, s in every if not s), True)
    for r in (got.get("races") or {}).get("rows") or []:
        sec, k, lm = r["section"], ("runs", "wickets").index(r["what"]), r["landmark"]
        tot, lately, side = Counter(), defaultdict(list), {}
        of = sorted((m for m in t.pick(section=sec) if not m.no_ball()), key=lambda m: m.order)
        for m in of:
            own = Counter()
            for x in m.inns:
                for q in x.bowl if k else x.bat:
                    own[q.player] += (q.wkts if k else q.runs) or 0
                    side[q.player] = q.team
            for p, v in own.items():
                tot[p] += v
                lately[p].append((m.date, v))
        look.eq(f"{sec}, race to {lm}: a landmark, and a rare one", lm % (50 if k else 1000) == 0 and sum(v >= lm for v in tot.values()) < 5, True)
        newest = max(m.date for m in t.pick(section=sec))
        need = {p: lm - v for p, v in tot.items() if lm - (50 if k else 1000) <= v < lm and lm - v <= 0.15 * lm and (newest - lately[p][-1][0]).days <= 365}
        go = {}
        for p, n in need.items():
            x = brings(t, sec).get((p, side[p]))
            pace_ = x["picked"] * x[r["what"]][1] if x else 0
            if not pace_ > 0:
                last = [v for _, v in lately[p][-20:]]
                pace_ = sum(last) / len(last)
            go[p] = math.ceil(round(n / pace_, 6)) if pace_ > 0 else None
        order = sorted(need, key=lambda p: (go[p] if go[p] is not None else 10**9, need[p]))[:3]
        if [(go[p], need[p]) for p in order] == [(x["games"], x["need"]) for x in r["runners"]] and all((go.get(x["player"]), need.get(x["player"])) == (x["games"], x["need"]) for x in r["runners"]):
            order = [x["player"] for x in r["runners"]]          # (as near as each other: either may stand first, or be the last of the three)
        look.eq(f"{sec}, race to {lm}: who", [x["player"] for x in r["runners"]], order)
        look.eq(f"{sec}, race to {lm}: their figures", [(x["team"], x["total"], x["need"], x["games"]) for x in r["runners"]], [(side[p], tot[p], need[p], go[p]) for p in order])
        look.eq(f"{sec}, race to {lm}: close, and who leads", (r["close"], r["leader"]), (go[order[1]] is not None and go[order[1]] <= 3, "" if go[order[0]] is not None and go[order[0]] == go[order[1]] else order[0]))



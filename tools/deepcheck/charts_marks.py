"""The marks out of 10 worked out again from their rules, by separate code (deep check 63, see charts.py): every player's mark for every series and tournament of the career (the share of each match,
the speed and the runs kept down in white-ball cricket, what a wicket was worth, big stands ended, runs when the rest failed, a win), their place in their own side, the line of figures and the
match they did most in, on every page that shows one: a player's, My team's report card, the series marks themselves."""

from __future__ import annotations

import bisect
import math
import re
from collections import Counter, defaultdict
from statistics import mean, median

import pandas as pd

from charts import check, stands_of
from charts_comps import of_series
from charts_player2 import taker
from charts_shapes import dicts
from truth import BEFORE, together

BOWLS = {"t20": 9, "one": 24, "multi": 60}
FULL = {"T20": 120, "T20I": 120, "The Hundred": 100, "ODI": 300, "List A": 300}
WORTH = {"multi": 1.17, "one": 1.22, "t20": 1.18}


def bell(p: float) -> float:
    """How many spreads above the middle a share `p` of a bell curve lies (found by halving)."""
    lo, hi = -8.0, 8.0
    for _ in range(80):
        z = (lo + hi) / 2
        if 0.5 * (1 + math.erf(z / math.sqrt(2))) < p:
            lo = z
        else:
            hi = z
    return (lo + hi) / 2


def key_of(t, m) -> str:
    return of_series(t)[0][m.id] or f"{m.event} {m.season}"


def ended(x) -> Counter:
    """{bowler: what the big stands they ended in this innings add} (half a wicket for one of a hundred or more, a quarter from fifty)."""
    out = Counter()
    for w, runs in enders(x):
        out[w] += 0.5 if runs >= 100 else 0.25
    return out


def enders(x) -> list:
    """[(bowler, runs)] of every stand of fifty or more ended in this innings, where the card settles the two who were in and who went."""
    out, who, st = [], together(x), stands_of(x)
    gone = {b.player: b for b in x.bat if b.batted and b.out}
    for k, ((_, runs, unbroken), pair) in enumerate(zip(st, who)):
        if unbroken or runs < 50 or not pair:
            continue
        after = who[k + 1] if k + 1 < len(who) else None
        left = [p for p in pair if p not in after] if after else [p for p in pair if p in gone]
        if len(left) == 1 and left[0] in gone and not gone[left[0]].how.lower().startswith("run out"):
            w = taker(x, gone[left[0]])
            if w:
                out.append((w, runs))
    return out


def by_match(t, m) -> dict:
    """{(side, player): what they did in a match, and their share of it with bat and ball}."""
    d = defaultdict(lambda: Counter())
    runs, wkts, balls = (sum(getattr(x, k) for x in m.inns) for k in ("runs", "wkts", "balls"))
    own, took = Counter(), Counter()
    for x in m.inns:
        own[x.team] += x.runs
        took[x.opp] += x.wkts
    white = m.kind != "multi"
    pace, dear = runs / balls if balls else 0.0, runs / max(wkts, 1)
    whole = min(1.0, balls / (2 * FULL[m.format])) if white and m.rain else 1.0
    usual = mean(x.runs for x in m.inns)
    for x in m.inns:
        top = max((b.runs for b in x.bat if b.batted), default=0)
        for b in x.bat:
            if b.batted:
                z = d[x.team, b.player]
                z["runs"], z["balls"], z["outs"] = z["runs"] + b.runs, z["balls"] + b.balls, z["outs"] + bool(b.out)
                z["hundreds"], z["fifties"] = z["hundreds"] + (b.runs >= 100), z["fifties"] + (50 <= b.runs < 100)
                z["inns"] += 1
                if b.runs == top and b.runs >= 20 and x.runs < usual:
                    z["rescue"] = 1
            if b.batted and b.out:
                w = taker(x, b)
                if w and not b.how.lower().startswith("run out"):
                    d[x.opp, w]["worth"] += (1.3 if b.pos <= 3 else 1.15 if b.pos <= 6 else 1.0 if b.pos == 7 else 0.6) * (1 + min(b.runs, 100) / 200) / WORTH[m.kind]
        for w in x.bowl:
            if w.balls:
                z = d[w.team, w.player]
                z["wickets"], z["conceded"], z["bowled"] = z["wickets"] + w.wkts, z["conceded"] + w.runs, z["bowled"] + w.balls
                z["spells"] += 1
        for w, more in ended(x).items():
            d[x.opp, w]["stands"] += more
    won = 1.0
    if m.winner:
        close = not m.innings_win and (m.by == "runs" and m.margin <= 20 or m.by == "wickets" and m.margin <= 2)          # (an innings and five runs is no close win)
        won = 1.15 if close else 1.08
    out = {}
    for (team, p), z in d.items():
        if not (z["balls"] or z["runs"] or z["outs"] or z["bowled"]):
            continue
        per_run = 0.5 * (1 / max(own[team], runs / 4, 1) + 1 / max(runs / 2, 1))
        few = {"multi": 10.0, "one": 7.7, "t20": 5.8}[m.kind] * whole          # (what a side usually takes; ten in the long game)
        per_wkt = 0.5 * (1 / max(took[team], wkts / 4, few, 1) + 1 / max(wkts / 2, few, 1))
        fast = 0.5 * (z["runs"] - z["balls"] * pace) if white else 0.0
        kept = (z["bowled"] * pace - z["conceded"]) / dear if white and dear else 0.0
        plain_bat, plain_ball = (z["runs"] + fast) * per_run * whole, (z["wickets"] + kept) * per_wkt * whole
        bat = (z["runs"] + fast) * (1.2 if z["rescue"] else 1.0) * per_run * whole
        ball = ((z["worth"] or z["wickets"]) + z["stands"] + kept) * per_wkt * whole
        lift = won if m.winner == team else 1.0
        out[team, p] = dict(z, bat=bat * lift if bat > 0 else plain_bat, bowl=ball * lift if ball > 0 else ball, plain=plain_bat + plain_ball, pb=plain_bat, pw=plain_ball, own=own[team], took=took[team], m=m,
                            pos=min((b.pos for x in m.listed if x.team == team for b in x.bat if b.player == p), default=None))
    return out


def every_mark(t) -> dict:
    """{(series, side, player): {mark, rank, of, line's figures, the match they did most in}} of the whole career."""
    if hasattr(t, "_marks"):
        return t._marks
    s: dict = {}
    for m in t.matches:
        if m.how == "no result" or not m.inns:
            continue
        for (team, p), z in by_match(t, m).items():
            q = s.setdefault((key_of(t, m), team, p), dict(games=0, bat=0.0, bowl=0.0, pos=[], each=[], sec=m.section, ref=m.format if m.level == "International" else m.section, kind=m.kind, start=m.date, **{
                k: 0 for k in ("runs", "outs", "balls", "hundreds", "fifties", "wickets", "conceded", "bowled")}))
            q["games"], q["bat"], q["bowl"] = q["games"] + 1, q["bat"] + z["bat"], q["bowl"] + z["bowl"]
            for k in ("runs", "outs", "balls", "hundreds", "fifties", "wickets", "conceded", "bowled"):
                q[k] += z.get(k, 0)
            if z["pos"] is not None:
                q["pos"].append(z["pos"])
            q["each"].append((z["plain"], m, z))
    n = Counter(q["ref"] for q in s.values())
    ref = defaultdict(list)
    for q in s.values():
        ref[q["ref"] if n[q["ref"]] >= 30 else q["kind"]].append(q)
    t._yard = {}
    for name, g in ref.items():
        for q in g:
            q["against"] = name
        for what, does in (("bat", lambda q: bool(q["pos"]) and median(q["pos"]) <= 7 and (q["balls"] > 0 or q["outs"] > 0)), ("bowl", lambda q: q["bowled"] / q["games"] >= BOWLS[q["kind"]])):
            pool = [q for q in g if does(q)]
            for q in g:
                q["z" + what] = None
            if not pool:
                continue
            usual = sum(q[what] for q in pool) / sum(q["games"] for q in pool)
            level = lambda q: (q[what] + usual) / (q["games"] + 1)      # noqa: E731, B023
            line = sorted(level(q) for q in pool)
            t._yard[name, what] = (usual, line)
            for q in g:
                batted = q["balls"] > 0 or q["outs"] > 0
                if batted if what == "bat" else q["bowled"] / q["games"] >= BOWLS[q["kind"]] / 2 or q["bowled"] > 0 and not batted:
                    v = level(q)
                    a, b = bisect.bisect_left(line, v - 1e-12), bisect.bisect_right(line, v + 1e-12)
                    q["z" + what] = bell(min(max((a + b) / 2 / len(line), 0.5 / len(line)), 1 - 0.5 / len(line)))
    sides = defaultdict(list)
    for (key, team, p), q in s.items():
        b, w = (-9 if q[k] is None else q[k] for k in ("zbat", "zbowl"))
        if max(b, w) == -9:
            continue
        # marked on what they're in the side for; on the other half when they did only that, or when it was good and better (until 25 December: the better of the two for everybody)
        job = "both" if BEFORE else jobs(t, q["sec"]).get(p, "both")
        first = b if (b >= w if job == "both" else w == -9 or b > max(w, 0.5) if job == "bowl" else not (b == -9 or w > max(b, 0.5))) else w
        q["on"] = "bat" if first is b else "bowl"
        q["said"] = "all" if job == "both" or BEFORE else q["on"]
        q["z"] = first + 0.35 * max(w if first is b else b, 0)
        q["mark"] = min(round(min(max(5.5 + 2 * q["z"], 1), 10), 1), {1: 8.5, 2: 9.3}.get(q["games"], 10.0))
        sides[key, team].append((q["z"], p))
    for (key, team), g in sides.items():
        for v, p in g:
            q = s[key, team, p]
            q["of"], q["above"], q["level"] = len(g), sum(w > v + 1e-9 for w, _ in g), sum(abs(w - v) <= 1e-9 for w, _ in g)
    t._marks = s
    return s


def jobs(t, section: str) -> dict:
    """What each player is in the side for there (the career's own: ccstats/whatfor.py, checked by itself)."""
    from charts_story import job_table
    return job_table(t, section)


LINE = {"runs": re.compile(r"([\d,]+) runs?(?: at ([\d.]+)|, never out| not out|(?= · |,|$))(?:, (\d+) (hundred|fift))?"), "ball": re.compile(r"([\d,]+)(?: wkts? at ([\d.]+)| wkts? for (\d+)|/(\d+))")}


@check("every mark out of ten, by its rules", "pages players comps", "")
def marks(look, got):
    t = look.t
    s = None
    body = got.get("body") if look.path == "/api/seriesmarks" else None
    who = got.get("player") if look.path == "/api/player" and isinstance(got.get("player"), str) else None
    if who:
        rows = [(d, d.get("series"), d.get("team"), who) for d in got.get("marks") or []]
    elif look.path == "/api/seriesmarks" and isinstance(body, dict) and body.get("sides"):
        rows = [(r, got["pick"], side["team"], r["player"]) for side in body["sides"] for r in side["rows"]]
    elif look.path == "/api/myteam" and (got.get("report") or {}).get("players"):
        rows = [(r, got["report"]["series"], got["team"], r["player"]) for r in got["report"]["players"]]
    else:
        return
    s = every_mark(t)
    for d, key, team, p in rows:
        q = s.get((key, team, p))
        at = f"{key} {team} {p}"
        if q is None or "mark" not in q:
            look.eq(f"{at} has a mark", d["mark"], None)
            continue
        if "label" in d:
            look.eq(f"{at} its name", d["label"], name_of(t, key, team))
        look.eq(f"{at} the mark", d["mark"], q["mark"], by=0.1001 if abs((5.5 + 2 * q["z"]) * 10 % 1 - 0.5) < 1e-6 else 0)
        look.eq(f"{at} the place", d["rank"], q["above"] + 1) if q["level"] == 1 else look.eq(f"{at} the place, among equals", q["above"] < d["rank"] <= q["above"] + q["level"], True)
        look.eq(f"{at} of how many", d["of"], q["of"])
        if "games" in d:
            look.eq(f"{at} matches", d["games"], q["games"])
        g = LINE["runs"].search(d["line"])
        if g:
            look.eq(f"{at} runs", int(g[1].replace(",", "")), q["runs"])
            if g[2]:
                look.text(f"{at} average", g[2], q["runs"] / q["outs"] if q["outs"] else None, 1)
            if g[3]:
                look.eq(f"{at} hundreds or fifties", int(g[3]), q["hundreds" if g[4] == "hundred" else "fifties"])
        g = LINE["ball"].search(d["line"])
        if g:
            look.eq(f"{at} wickets", int(g[1].replace(",", "")), q["wickets"])
            if g[2]:
                look.text(f"{at} with the ball", g[2], q["conceded"] / q["wickets"], 1)
            if g[3] or g[4]:
                look.eq(f"{at} gave away", int(g[3] or g[4]), q["conceded"])
            look.eq(f"{at} one match has figures, not an average", g[4] is not None, q["games"] == 1)
        if not BEFORE:
            look.eq(f"{at} what's said is what was marked", LINE["runs" if q["on"] == "bat" else "ball"].search(d["line"]) is not None, True)
        # the match they did most in (of what they're marked on; an all-rounder's of both), and what they did there
        did = {"all": lambda z: True, "bat": lambda z: z.get("balls", 0) > 0 or z.get("outs", 0) > 0 or z.get("runs", 0) > 0, "bowl": lambda z: z.get("bowled", 0) > 0}[q["said"]]
        worth = {"all": "plain", "bat": "pb", "bowl": "pw"}[q["said"]]
        each = [(z["plain"] if worth == "plain" else z[worth], m, z) for _, m, z in q["each"] if did(z)]
        best = max(v for v, _, _ in each)
        this = next(((v, m, z) for v, m, z in each if m.id == d["best_match"]), None)
        look.eq(f"{at} the match they did most in", this is not None and this[0] >= best - 1e-9, True)
        if q["said"] != "all":
            look.eq(f"{at} their best is said in what they're marked on", bool(re.match(r"\d+/\d+, ", d["best"])), q["said"] == "bowl")
        if this:
            _, m, z = this
            g = re.match(r"(\d+) of (.+?)'s? ([\d,]+) ", d["best"])
            w = re.match(r"(\d+)/(\d+), (\d+|none) of the (\d+) wickets? ", d["best"])
            two = re.match(r"(\d+) of .+? ([\d,]+) and (\d+)/(\d+) ", d["best"])
            if q["said"] == "all":
                look.eq(f"{at} both said when both counted", bool(two), z.get("runs", 0) > 0 and z.get("wickets", 0) > 0 and min(z["pb"], z["pw"]) >= 0.4 * max(z["pb"], z["pw"]))
            if two:
                look.eq(f"{at} what they did there", tuple(int(x.replace(",", "")) for x in two.groups()), (z.get("runs", 0), z["own"], z.get("wickets", 0), z.get("conceded", 0)))
            elif w:
                look.eq(f"{at} what they did there", tuple(int(x.replace("none", "0")) for x in w.groups()), (z.get("wickets", 0), z.get("conceded", 0), z.get("wickets", 0), z["took"]))
            elif g:
                look.eq(f"{at} what they did there", (int(g[1]), int(g[3].replace(",", ""))), (z.get("runs", 0), z["own"]))
            look.eq(f"{at} against whom", m.other(team) in d["best"], True)


KINDS = {"batting": ("bat", "inns"), "bowling": ("bowl", "spells")}
NEED = {"t20": 10, "one": 8, "multi": 8}


def as_marked(t, q: dict, n: int, what: str, total: float, bowled: int, batted: bool) -> float | None:
    """A series' mark for one half of the game after `n` matches of it, on the finished series' yardstick."""
    if not (batted if what == "bat" else bowled / n >= BOWLS[q["kind"]] / 2 or bowled > 0 and not batted) or (q["against"], what) not in t._yard:
        return None
    usual, line = t._yard[q["against"], what]
    v = (total + usual) / (n + 1)
    p = (bisect.bisect_left(line, v - 1e-12) + bisect.bisect_right(line, v + 1e-12)) / 2 / len(line)
    z = bell(min(max(p, 0.5 / len(line)), 1 - 0.5 / len(line)))
    return min(round(min(max(5.5 + 2 * z, 1), 10) * 10) / 10, {1: 8.5, 2: 9.3}.get(n, 10.0))


def rankings(t, section: str) -> dict:
    """The rankings of one competition after every day with a result in it, worked out from the marks one day after another: {what: {day: [{player, side, rating, inns, series, seasons, rank,
    ranked, parts}]}}, the ranked first and in their order."""
    kept = t.__dict__.setdefault("_rankings", {})
    if section in kept:
        return kept[section]
    rows = defaultdict(list)            # {day: [(key, season, matches of it so far, marks, innings batted and bowled so far, order played)]}
    for (series, team, p), q in every_mark(t).items():
        if q["sec"] != section:
            continue
        bat = ball = 0.0
        bowled = inns = spells = 0
        batted = False
        for n, (_, m, z) in enumerate(q["each"], start=1):
            bat, ball, bowled = bat + z["bat"], ball + z["bowl"], bowled + z.get("bowled", 0)
            inns, spells, batted = inns + z.get("inns", 0), spells + z.get("spells", 0), batted or z.get("balls", 0) > 0 or z.get("outs", 0) > 0
            rows[m.date].append(((series, team, p), m.season, n, as_marked(t, q, n, "bat", bat, bowled, batted), as_marked(t, q, n, "bowl", ball, bowled, batted), inns, spells, m.date, m.order))
    out: dict = {"batting": {}, "bowling": {}, "all-round": {}}
    need = NEED[next(m.kind for m in t.matches if m.section == section)]
    alive: dict = {}                    # {key: {season: (its last day so far, its last row)}}
    seasons: dict = defaultdict(set)
    for day in sorted(rows):
        for r in sorted(rows[day], key=lambda r: r[-1]):
            key, season = r[0], r[1]
            alive.setdefault(key, {})[season] = (day, r)
            seasons[season].add(key[0])
        two = sorted(seasons)[-2:]
        now, used = {}, set()
        for key in list(alive):
            each = alive[key]
            fresh = (day - max(d for d, _ in each.values())).days <= 700
            mine = [(d, r) for s, (d, r) in each.items() if fresh or s in two]
            if not mine:
                del alive[key]
                continue
            used |= {s for s in each if fresh or s in two}
            last = max(mine, key=lambda x: x[1][-1])[1]
            end = max(d for d, _ in mine)
            now[key] = (last, end, last[2] * 0.5 ** ((day - end).days / 365))
        single = all(len(seasons[s]) <= 1 for s in used)
        who = defaultdict(list)
        for key, x in now.items():
            who[key[2]].append((key, *x))
        lists = {k: [] for k in out}
        for p, each in who.items():
            side = max(each, key=lambda x: x[1][-2:])[0][1]
            n_series, n_seasons = len({x[0][0] for x in each}), len({x[1][1] for x in each})
            enough = n_seasons >= 2 if single else n_series >= 3
            half = {}
            for what, k, i in (("batting", 3, 5), ("bowling", 4, 6)):
                got = [(x[1][k], x[3]) for x in each if x[1][k] is not None]
                inns = sum(x[1][i] for x in each)
                half[what] = (round(sum(a * w for a, w in got) / sum(w for _, w in got), 9) if got else None, inns)
                if got:
                    lists[what].append(dict(player=p, side=side, rating=half[what][0], inns=inns, series=n_series, seasons=n_seasons, ranked=enough and inns >= need,
                                            parts=[(x[0], x[1][k], x[1][2], x[3]) for x in each if x[1][k] is not None], single=single))
            (a, i), (b, j) = half["batting"], half["bowling"]
            if a is not None and b is not None:
                lists["all-round"].append(dict(player=p, side=side, rating=math.sqrt(a * b), inns=min(i, j), series=n_series, seasons=n_seasons, ranked=enough and i >= need and j >= need, parts=[],
                                               single=single))
        for what, g in lists.items():
            g.sort(key=lambda r: (not r["ranked"], -r["rating"], -r["inns"], r["player"]))
            place = 0
            for k, r in enumerate(x for x in g if x["ranked"]):
                place = place if k and g[k - 1]["rating"] == r["rating"] else k + 1
                r["rank"] = place
            out[what][day] = g
    kept[section] = out
    return out


def name_of(t, key: str, team: str) -> str:
    """A series as it's named for one of its sides: "v England at home · 3 Tests · Nov 2028", or a tournament with its season."""
    names = t.__dict__.setdefault("_series_names", {})
    if not names:
        sid, length, _ = of_series(t)
        by = defaultdict(list)
        for m in t.matches:
            by[key_of(t, m)].append(m)
        for k, g in by.items():
            first = min(g, key=lambda m: m.date)          # (the first of the earliest day, in the order they were played)
            for side in {x for m in g for x in m.teams}:
                if not sid[first.id]:
                    names[k, side] = f"{first.event} {first.season}"
                    continue
                n = length[first.id] or sum(side in m.teams for m in g)
                what = {"Test": "Tests", "ODI": "ODIs", "T20I": "T20Is"}.get(first.format, first.format) if n != 1 else first.format
                names[k, side] = f"v {first.other(side)}{'' if first.neutral else ' at home' if first.home == side else ' away'} · {n} {what} · {first.date:%b %Y}"
    return names[key, team]


def ranked_days(t, section: str, what: str) -> list:
    """[(day, [the ranked, in order], matches played in the competition that day)] of every day with a result in it, also the ones after which nobody was ranked."""
    n = Counter(m.date for m in t.matches if m.section == section)
    lists = rankings(t, section)
    return [(d, [r for r in lists[what].get(d, []) if r["ranked"]], n[d]) for d in sorted({d for g in lists.values() for d in g})]


def reigns_of(days) -> list:
    out, broken = [], False
    for d, g, n in days:
        if not g:
            broken = True
            continue
        top, on, broken = sorted(r["player"] for r in g if r["rating"] == g[0]["rating"]), not broken, False
        if out and on and out[-1][0] == top:
            out[-1] = [top, out[-1][1], d, out[-1][3] + n]
        else:
            out.append([top, d, d, n])
    return out


def together_days(t, sections: list, what: str) -> list:
    """The rankings of several competitions counted together, after every day of any of them: each player's rating in each (as its list last stood) by their innings in it."""
    lists = [{d: g for d, g, _ in ranked_days(t, s, what)} for s in sections]
    n = Counter(m.date for m in t.matches if m.section in sections)
    now: list = [None] * len(sections)
    out = []
    for d in sorted({d for x in lists for d in x}):
        for k, x in enumerate(lists):
            now[k] = x.get(d, now[k])
        own: dict = {}
        for g in now:
            for r in g or []:
                a = own.setdefault(r["player"], [0.0, 0, ""])
                a[0], a[1] = a[0] + r["rating"] * r["inns"], a[1] + r["inns"]
                a[2] = r["side"] if d in lists[now.index(g)] or not a[2] else a[2]
        g = sorted((dict(player=p, side=s, rating=round(a / i, 9), inns=i) for p, (a, i, s) in own.items()), key=lambda r: (-r["rating"], -r["inns"], r["player"]))
        for r in g:
            r["rank"] = 1 + sum(x["rating"] > r["rating"] for x in g)
        out.append((d, g, n[d]))
    return out


PART = re.compile(r"(.+?): (\d+(?:\.\d+)?) \((\d+) games?, weight (\d+(?:\.\d+)?)\)$")
day_of = lambda d: f"{d.day} {d:%b %Y}"      # noqa: E731


def needs_of(r: dict, need: int, what: str) -> str:
    bits = []
    if r["inns"] < need:
        bits.append(f"{need - r['inns']} more innings" + (" bowled" if what == "bowling" else ""))
    if r["single"] and r["seasons"] < 2:
        bits.append("a game in a second season")
    elif not r["single"] and r["series"] < 3:
        k = 3 - r["series"]
        bits.append(f"{k} more series or tournament{'s' if k > 1 else ''}")
    return ", ".join(bits)


@check("the rankings, the whole list worked out again", "pages", "")
def ratings(look, got):
    if look.path != "/api/rankings" or got.get("tab") not in ("Players", "Rankings history") or not got.get("ticked") or BEFORE:
        return
    t, secs, what = look.t, got["ticked"], got["what"]
    if got["tab"] == "Rankings history":
        return history(look, got, together_days(t, secs, what) if len(secs) > 1 else ranked_days(t, secs[0], what))
    if len(secs) > 1:
        return combined(look, got, secs, what)
    lists = rankings(t, secs[0])[what]
    if not lists:
        return look.eq("nobody is ranked", got.get("rows"), None)
    latest = max(lists)
    now = [r for r in lists[latest] if r["ranked"]]
    look.eq("the day they're as of", got.get("latest"), day_of(latest))
    look.eq("who is ranked, in order", [r["player"] for r in got.get("rows") or []], [r["player"] for r in now])
    days = ranked_days(t, secs[0], what)
    before = {r["player"]: r["rank"] for r in days[-2][1]} if len(days) > 1 and days[-1][0] == latest else {}
    top, best = Counter(), {}
    for d, g, n in days:
        for r in g:
            if r["rank"] == 1:
                top[r["player"]] += n
            if r["player"] not in best or r["rating"] > best[r["player"]][0]:
                best[r["player"]] = (r["rating"], d)
    for r, m in zip(got.get("rows") or [], now):
        p = m["player"]
        look.eq(f"{p} place", r["rank"], m["rank"])
        look.eq(f"{p} side", r["team"], m["side"])
        look.text(f"{p} rating", r["rating"], m["rating"], 2)
        look.eq(f"{p} innings", r["inns"], m["inns"])
        look.eq(f"{p} series", r["series"], m["series"])
        d = before.get(p, None)
        look.eq(f"{p} moved", r["move"], "new" if d is None else "–" if d == m["rank"] else f"▲{d - m['rank']}" if d > m["rank"] else f"▼{m['rank'] - d}")
        look.text(f"{p} best", r["peak"], best[p][0], 2)
        look.eq(f"{p} best when", r["peak_date"], day_of(best[p][1]))
        look.eq(f"{p} matches at No. 1", r["at_one"], top[p])
        if what != "all-round":
            parts = [PART.match(x) for x in r["how"].split(" = the weighted average of ", 1)[1].split("; ")]
            if look.eq(f"{p} is explained", all(parts) and len(parts) == len(m["parts"]), True):
                look.eq(f"{p} each series' mark, matches and weight", sorted((float(g[2]), int(g[3]), float(g[4])) for g in parts),
                        sorted((a, n, float(f"{w:.1f}")) for _, a, n, w in m["parts"]))
                look.eq(f"{p} the series they are", sorted(g[1] for g in parts), sorted(name_of(t, key[0], key[1]) for key, *_ in m["parts"]))
    the_board(look, got.get("board"), now, before, best, top)
    need = NEED[next(m.kind for m in t.matches if m.section == secs[0])]
    near = sorted((r for r in lists[latest] if not r["ranked"] and r["inns"] >= 0.6 * need), key=lambda r: (-r["inns"], -r["rating"]))[:15]
    look.eq("those nearly ranked: innings and ratings", [(r["inns"], r["rating"]) for r in got.get("near") or []], [(r["inns"], f"{r['rating']:.2f}") for r in near])
    by = {r["player"]: r for r in lists[latest]}
    for r in got.get("near") or []:
        look.eq(f"{r['player']} still needs", r["needs"], needs_of(by[r["player"]], need, what))


short = lambda d: f"{d.day} {d:%b %Y}"      # noqa: E731


def the_board(look, b, now, before, best, _=None) -> None:
    """59B: the first ten, how far they moved, their mark and the best they ever had (`before`: {player: place on the match day before})."""
    look.eq("the board: there is one", bool(b), bool(now))
    if not b or not now:
        return
    look.eq("the board: who", [r["player"] for r in b["rows"]], [r["player"] for r in now[:10]])
    for r, m in zip(b["rows"], now):
        p, d = m["player"], before.get(m["player"])
        look.eq(f"the board: {p}", (r["rank"], r["text"], r["peak_text"], r["when"]), (m["rank"], f"{m['rating']:.2f}", f"{best[p][0]:.2f}", short(best[p][1])))
        look.eq(f"the board: {p} moved", r["move"], "new" if d is None else "–" if d == m["rank"] else f"▲{d - m['rank']}" if d > m["rank"] else f"▼{m['rank'] - d}")
        look.eq(f"the board: {p} at their best", r["at_best"], f"{m['rating']:.2f}" == f"{best[p][0]:.2f}")
    if q := re.search(r"(\S.*?) has slipped the furthest: ([\d.]+) on (.+?), ([\d.]+) now", b["tell"].split("today. ")[-1].split("been. ")[-1]):
        far = max(now[:10], key=lambda m: round(best[m["player"]][0], 2) - round(m["rating"], 2))
        look.eq("the board: who slipped", q.groups(), (far["player"], f"{best[far['player']][0]:.2f}", short(best[far["player"]][1]), f"{far['rating']:.2f}"))


def bests(days) -> dict:
    out: dict = {}
    for d, g, _ in days:
        for r in g:
            if r["player"] not in out or r["rating"] > out[r["player"]][0]:
                out[r["player"]] = (r["rating"], d)
    return out


def history(look, got, days):
    days = days[next((i for i, x in enumerate(days) if x[1]), len(days)):]          # (from the first day anybody was ranked)
    if not days:
        return look.eq("nobody has been ranked", "none" in got, True)
    own, best = defaultdict(list), {}
    for d, g, _ in days:
        for r in g:
            own[r["player"]].append((f"{d:%Y-%m-%d}", r["rating"], r["rank"]))
            if r["player"] not in best or r["rating"] > best[r["player"]][0]:
                best[r["player"]] = (r["rating"], d)
    ra, every = got["race67"], [f"{d:%Y-%m-%d}" for d, _, _ in days]
    look.eq("the race: every match day there has been", (ra["of"], ra["days"][0], ra["days"][-1], set(ra["days"]) <= set(every)), (len(every), every[0], every[-1], True))
    last = {r["player"]: r for r in days[-1][1]}
    for x in ra["players"]:
        at = {d: k for d, _, k in own[x["player"]]}
        look.eq(f"the race: {x['player']}'s places", x["ranks"], [at.get(d) for d in ra["days"]])
        look.eq(f"the race: {x['player']} now", (x["now"], x["rating"]), (last[x["player"]]["rank"], f"{last[x['player']]['rating']:.2f}") if x["player"] in last else (None, ""))
    for c in got["cards"]["rows"]:
        g, (v, d) = own[c["player"]], best[c["player"]]
        look.eq(f"the card: {c['player']}", (c["rank"], c["rating"], c["best"], c["best_day"]), (last[c["player"]]["rank"] if c["player"] in last else None, f"{g[-1][1]:.2f}", f"{v:.2f}", short(d)))
        look.eq(f"the card: {c['player']} since", (c["since"], c["single"]), (f"{pd.Timestamp(g[0][0]):%b %Y}", len(g) == 1))
        look.eq(f"the card: {c['player']} moved", c["change"], round(g[-1][1], 2) - round(g[0][1], 2), by=0.0051)
        at = {a: b for a, b, _ in g}
        look.eq(f"the card: {c['player']}'s line", all(a in at and abs(at[a] - b) < 0.0051 for a, b in c["points"]) and c["points"][0][0] == g[0][0] and c["points"][-1][0] == g[-1][0], True)
        look.eq(f"the card: {c['player']}'s gold dot", c["points"][c["best_at"]][0], f"{d:%Y-%m-%d}")
    tops = sorted(best.items(), key=lambda x: (-x[1][0], x[1][1], x[0]))
    look.eq("the highest ever reached", [r["text"] for r in got["peaks"]["rows"]], [f"{v:.2f}" for _, (v, _) in tops[:10]])
    for r in got["peaks"]["rows"]:
        p = r["player"]
        look.eq(f"{p}'s best: when, and today", (r["when"], r["now_text"]), (short(best[p][1]), f"{last[p]['rating']:.2f}" if p in last else ""))
    if q := re.match(r"Only (\d+) \S+(?: \S+)? ha(?:s|ve) ever been rated (\d+) or more", got["peaks"]["podium"]):
        look.eq("the podium's sentence", int(q[1]), sum(round(v, 2) >= int(q[2]) for v, _ in best.values()))
    spells = reigns_of(days)
    th = got["thrones"]
    look.eq("who sat on top", [(r["players"], r["start"], r["to"], r["matches"]) for r in th["reigns"]], [(p, f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}", n) for p, a, b, n in spells])
    look.eq("who sat on top: the matches in all", th["total"], sum(n for _, g, n in days if g))
    for x in th["people"]:
        mine = [n for p, _, _, n in spells if x["player"] in p]
        look.eq(f"on top: {x['player']}", (x["matches"], x["reigns"], x["now"]), (sum(mine), len(mine), last[x["player"]]["rank"] if x["player"] in last else None))
    look.eq("on top: everybody who has been", {x["player"] for x in th["people"]}, {p for x in spells for p in x[0]})
    mine = [[" & ".join(p), day_of(a), day_of(b), n] for p, a, b, n in reigns_of(days)][::-1]
    look.eq("every reign at No. 1", got["reigns"]["rows"], mine)


def combined(look, got, secs, what):
    each = {}
    for s in secs:
        lists = rankings(look.t, s)[what]
        for r in lists[max(lists)] if lists else []:
            if r["ranked"]:
                each.setdefault(r["player"], []).append((s, r))
    mine = sorted(((sum(r["rating"] * r["inns"] for _, r in g) / sum(r["inns"] for _, r in g), sum(r["inns"] for _, r in g), p, g) for p, g in each.items()), key=lambda x: (-x[0], -x[1], x[2]))
    rows = got["table"]["rows"] if got.get("table") else []
    look.eq("who is ranked, in order", [r[1] for r in rows], [x[2] for x in mine])
    for r, (v, n, p, g) in zip(rows, mine):
        look.text(f"{p} rating", r[3], v, 2)
        look.eq(f"{p} innings and formats", (r[4], r[5]), (n, len(g)))
        look.eq(f"{p} in each", r[6], " · ".join(f"{s}: {q['rating']:.1f} ({q['inns']} inns)" for s, q in g))
    days = together_days(look.t, secs, what)
    if days:
        the_board(look, got.get("board"), days[-1][1], {r["player"]: r["rank"] for r in days[-2][1]} if len(days) > 1 else {}, bests(days))


_ = (BEFORE, dicts)

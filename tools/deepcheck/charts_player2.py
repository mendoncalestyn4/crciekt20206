"""The rest of a player's page counted again (see charts.py): the tables' other columns, the labels under every innings, the runs in a row, who got them out and whom they got out, how, where the
batters they got out bat, the card's last ten, the splits' notes, innings by innings (every view), after a failure and the like, and each ground or country."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import check, per
from charts_players import _played, ave, innings, quantile, spells
from truth import BEFORE

HAULS = {"t20": 4, "one": 4, "multi": 5}


def overs(b: int) -> str:
    return f"{b // 6}.{b % 6}" if b % 6 else f"{b // 6}"


def day(m) -> str:
    return f"{m.date.day} {m.date:%b %Y}"


def page(look, got):
    """(player, the competitions ticked, their innings here, their spells here) of a player's page over every season."""
    if look.path != "/api/player" or not got.get("player") or got.get("season") not in ("", None, "All seasons") or not got.get("ticked"):
        return None
    secs, p = got["ticked"], got["player"]
    return p, secs, [i for i in innings(look.t)[1].get(p, []) if i.section in secs], [w for w in spells(look.t)[1].get(p, []) if w[1].section in secs]


def bat_row(look, at: str, r: dict, g: list, mat: int) -> None:
    """The columns of a batting table the first check leaves out."""
    balls, bdry, outs = sum(i.balls for i in g), sum(i.fours + i.sixes for i in g), sum(i.out for i in g)
    look.eq(f"{at} matches", int(r["Mat"]), mat)
    if not g:
        return
    look.eq(f"{at} balls, fours, sixes", tuple(int(r[k].replace(",", "")) for k in ("BF", "4s", "6s")), (balls, sum(i.fours for i in g), sum(i.sixes for i in g)))
    for col, v in (("SR", per(sum(i.runs for i in g), balls, 100)), ("Bdry balls %", per(bdry, balls, 100)), ("Balls/bdry", per(balls, bdry)), ("Balls/out", per(balls, outs))):
        look.text(f"{at} {col}", r[col], v, 1)


def bowl_row(look, at: str, r: dict, g: list, mat: int) -> None:
    look.eq(f"{at} matches", int(r["Mat"]), mat)
    if not g:
        return
    kind = g[0][1].kind
    balls, runs, wk = sum(w.balls for w, _, _ in g), sum(w.runs for w, _, _ in g), sum(w.wkts for w, _, _ in g)
    each = defaultdict(lambda: [0, 0])
    for w, m, _ in g:
        each[m.id][0] += w.wkts
        each[m.id][1] += w.runs
    top = max(each.values(), key=lambda v: (v[0], -v[1]))
    look.eq(f"{at} overs", r["Overs"], overs(balls))
    look.eq(f"{at} best in a match", r["BBM"], f"{top[0]}/{top[1]}")
    look.eq(f"{at} fours, fives, tens", tuple(int(r[k]) for k in ("4w", "5w", "10m")), (sum(w.wkts == 4 for w, _, _ in g), sum(w.wkts >= 5 for w, _, _ in g), sum(v[0] >= 10 for v in each.values()) if kind == "multi" else int(r["10m"])))
    look.text(f"{at} average", r["Avg"], per(runs, wk), 2)
    look.text(f"{at} strike rate", r["SR"], per(balls, wk), 1)
    for col, k in (("Mdns", "M"), ("Dots", "D")):
        has = [w.second for w, _, _ in g if w.kind == k and w.second is not None]
        look.eq(f"{at} {col}", r[col], f"{sum(has)}" if has else "–")


def in_matches(t, p, secs, season=None) -> int:
    return sum(any(p in s for s in _played(m).values()) for m in t.matches if m.section in secs and (season is None or m.season == season))


@check("a player's tables, the other columns", "players pages", "")
def tables(look, got):
    if look.path != "/api/player" or not got.get("player"):
        return
    p, t = got["player"], look.t
    mine, balls = innings(t)[1].get(p, []), spells(t)[1].get(p, [])
    for r in (got.get("bat_table") or {}).get("rows") or []:
        bat_row(look, f"{r['section']} batting", r, [i for i in mine if i.section == r["section"]], in_matches(t, p, [r["section"]]))
    for r in (got.get("bowl_table") or {}).get("rows") or []:
        bowl_row(look, f"{r['section']} bowling", r, [w for w in balls if w[1].section == r["section"]], in_matches(t, p, [r["section"]]))
    for r in (got.get("formats") or {}).get("rows") or []:
        q, g, w = r["parts"], [i for i in mine if i.section == r["section"]], [w for w, m, _ in balls if m.section == r["section"]]
        look.eq(f"{r['section']} at a glance", (q["runs"], q["outs"], q["bf"], q["inns"], q["bruns"], q["bballs"], q["wkts"], q["binns"]),
                (sum(i.runs for i in g), sum(i.out for i in g), sum(i.balls for i in g), len(g), sum(x.runs for x in w), sum(x.balls for x in w), sum(x.wkts for x in w), len(w)))
    o = page(look, got)
    if o and len(o[1]) == 1:
        for part, row, g in (("batting", bat_row, o[2]), ("bowling", bowl_row, o[3])):
            for r in ((got.get(part) or {}).get("season_table") or {}).get("rows") or []:
                own = [x for x in g if (x.season if part == "batting" else x[1].season) == r["season"]]
                row(look, f"{part} {r['season']}", r, own, in_matches(t, p, o[1], r["season"]))
    c = got.get("card")
    if c and c.get("last10") is not None:
        look.eq("the card's last ten", c["last10"], [i.runs for i in mine[-10:]])
        if mine and c.get("last10_best"):
            top = max(mine[-10:], key=lambda i: (i.runs, not i.out))
            look.eq("the best of the last ten", c["last10_best"], f"{top.runs}{'' if top.out else '*'}")


@check("a player's every innings, as it's said", "players pages", "")
def labels(look, got):
    o = page(look, got)
    if not o:
        return
    _, _, mine, balls = o
    f = (got.get("batting") or {}).get("form")
    if f:
        look.eq("each innings' words", f["labels"], [f"{i.runs}{'' if i.out else '*'} off {i.balls} v {i.opp} · {day(i.m)}" for i in mine])
        look.eq("each innings' season", f["seasons"], [i.season for i in mine]) if len(o[1]) == 1 else None


def row_of(seq: list) -> tuple[int, int]:
    """(the longest run of yes, the one going on at the end)."""
    best = now = 0
    for x in seq:
        now = now + 1 if x else 0
        best = max(best, now)
    return best, now


@check("a player's runs in a row", "players pages", "")
def in_a_row(look, got):
    o = page(look, got)
    if not o:
        return
    _, _, mine, balls = o
    for part, seq in (("batting", [i for i in mine]), ("bowling", [w for w, _, _ in balls])):
        for r in (got.get(part) or {}).get("streaks") or []:
            s = r["streak"]
            n = re.search(r"with (\d+)\+", s)
            rule = (lambda x, k=int(n[1]) if n else 0: (x.runs if part == "batting" else x.wkts) >= k) if n else {
                "Innings in a row reaching double figures": lambda x: x.runs >= 10, "Innings in a row without a duck": lambda x: not (x.runs == 0 and x.out), "Ducks in a row": lambda x: x.runs == 0 and x.out,
                "Innings in a row taking a wicket": lambda x: x.wkts > 0, "Wicketless innings in a row": lambda x: x.wkts == 0}.get(s)
            if look.eq(f"{s} is known", rule is not None, True):
                look.eq(s, (r["longest"], r["current"]), row_of([bool(rule(x)) for x in seq]))


BY = re.compile(r"(?:^| )b (.+)$")


def printed(b) -> str:
    """The bowler's name as a dismissal prints it: after "b", or "c & b"; "" for a run out and the like."""
    how = re.sub(r"\s+", " ", b.how).strip()
    g = re.match(r"^c ?& ?b (.+)$", how, re.I) or BY.search(how) or re.match(r"^b (.+)$", how)
    return "" if not b.out or not g or how.lower().startswith("run out") else g[1].strip().lstrip("†*").strip()


def short(name: str) -> str:
    """A player's name without what the site puts after it to tell two apart."""
    return re.sub(r" \(.+\)$", "", name)


def takers(x) -> dict:
    """{the batter's place: who got them out} of an innings: the bowler whose whole surname is printed (the game prints it whole); of two with the same one, the one whose own line still has a wicket for
    it; nobody when that doesn't settle it either."""
    if hasattr(x, "_takers"):                        # (kept with the innings itself: a shared name told apart later on has other names on the same card)
        return x._takers
    left = Counter()
    for w in x.bowl:
        left[w.player] += w.wkts
    out, open_ = {}, []
    for b in x.bat:
        n = printed(b) if b.batted else ""
        if not n:
            if b.batted and b.out and x.match.right and b.how.lower().startswith(("rtrd", "ret")):      # (a card put right, as Data check says: out after all, to the bowler with a wicket nobody has)
                open_.append((b, list(left)))
            continue
        fit = [p for p in left if short(p).split(" ", 1)[-1].lower() == n.lower() or short(p).lower() == n.lower()]
        if not fit or len(fit) == 1 and left[fit[0]] <= 0 and not BEFORE:
            tail = n.split("'")[-1].replace("-", "").lower()
            fit = [p for p in left if short(p).lower().split()[-1] == n.lower().split()[-1] or "'" in n and tail and short(p).split(" ", 1)[-1].replace(" ", "").replace("-", "").lower().endswith(tail)
                   and short(p).split(" ", 1)[-1].lower().startswith(n.split("'")[0].lower())]
        if len(fit) == 1:
            out[b.pos] = fit[0]
            left[fit[0]] -= 1
        else:
            open_.append((b, fit))
    for b, fit in open_:
        able = [p for p in fit if left[p] > 0]
        if len(able) == 1:
            out[b.pos] = able[0]
            left[able[0]] -= 1
    x._takers = out
    return out


def taker(x, b) -> str | None:
    """Who got a batter out (takers); None for a run out, or when the card doesn't settle it."""
    return takers(x).get(b.pos)


def got_out(t) -> dict:
    """{(batter, bowler): {competition: times}} and {bowler: [(the batter's place, how, match, competition)]}, where the card settles it."""
    if not hasattr(t, "_got_out"):
        pair, own, unsure = defaultdict(Counter), defaultdict(list), defaultdict(int)
        for m in t.matches:
            if m.no_ball():
                continue
            for x in m.listed:
                for b in x.bat:
                    if b.batted and b.out and not b.how.lower().startswith(("run out", "rtrd", "ret", "timed", "obstruct", "handled")):
                        w = taker(x, b)
                        if w is None:
                            unsure[m.section] += 1
                            continue
                        pair[b.player, w][m.section] += 1
                        own[w].append((b.pos, b.how, m, b.player))
        t._got_out = pair, own, unsure
    return t._got_out


@check("who got them out, and whom they got out", "players pages", "")
def nemesis(look, got):
    o = page(look, got)
    if not o:
        return
    p, secs, mine, balls = o
    pair, own, unsure = got_out(look.t)
    loose = sum(unsure[s] for s in secs)                   # (cards where two bowlers are printed alike: the site can know more there)
    for part, key, at in (("batting", "nemesis", lambda q: pair[p, q]), ("bowling", "bunnies", lambda q: pair[q, p])):
        d = (got.get(part) or {}).get(key)
        for r in (d or {}).get("rows") or []:
            n = sum(at(r["label"])[s] for s in secs)
            look.eq(f"{r['label']} got them out" if part == "batting" else f"they got {r['label']} out", r["value"] == n or loose and n <= r["value"] <= n + loose, True)
        if d and d.get("rows"):
            every = Counter()
            for (a, b), c in pair.items():
                if (a if part == "batting" else b) == p:
                    every[b if part == "batting" else a] += sum(c[s] for s in secs)
            look.eq(f"{key}: nobody more often", d["rows"][0]["value"] >= max(every.values(), default=0), True)
    b = got.get("bowling") or {}
    wk = sum(w.wkts for w, _, _ in balls)
    q = (b.get("quality") or {}).get("rows")
    if q and not loose:
        mine_ = [x for x in own[p] if x[2].section in secs]
        want = [sum(lo <= x[0] <= hi for x in mine_) for lo, hi in ((1, 3), (4, 7), (8, 11))]
        look.eq("where the batters they got out bat", [r["value"] for r in q], want) if len(mine_) == wk else None


@check("a split's words", "players pages", "")
def split_notes(look, got):
    o = page(look, got)
    if not o:
        return
    _, _, mine, balls = o
    for s in ((got.get("batting") or {}).get("splits") or {}).get("rows") or []:
        for r in s["rows"]:
            g = re.fullmatch(r"([\d,]+) innings?, ([\d,]+) runs?(?:, strike rate ([\d.]+|–))?(?:, never out)?", r["note"]) or re.match(r"([\d,]+) innings?, ([\d,]+) runs?", r["note"])
            look.eq(f"{s['title']}, {r['label']}: the note is the bar", bool(g) and (int(g[1].replace(",", "")), int(g[2].replace(",", ""))) == (r["n"], r["runs"]), True)
        look.eq(f"{s['title']}: no more than every innings", sum(r["n"] for r in s["rows"]) <= len(mine) and sum(r["runs"] for r in s["rows"]) <= sum(i.runs for i in mine), True)
    for s in ((got.get("bowling") or {}).get("splits") or {}).get("rows") or []:
        if s["title"] != "Bowling first or second":
            continue
        for r in s["rows"]:
            first = r["label"].endswith("batted first")
            g = [w for w, m, x in balls if (m.inns[0].team == w.team) == first]
            wk, runs, n = sum(w.wkts for w in g), sum(w.runs for w in g), sum(w.balls for w in g)
            look.eq(f"{r['label']}: economy", r["value"], per(runs, n, 6), by=0.0051)
            look.eq(f"{r['label']}: words", r["note"].split(",")[0], f"{wk:,} wicket{'' if wk == 1 else 's'}" if wk else "no wickets")
            z = re.search(r"average ([\d.]+)", r["note"])
            if z:
                look.text(f"{r['label']}: average", z[1], per(runs, wk), 1)


# ------------------------------------------------------------------ innings by innings
def length(t, section: str) -> float:
    """The overs of a whole match there: the longest there are (99 in 100 are shorter) once twenty have gone to a fourth innings; else five days for a Test, or the shortest of three, four and five days
    the longest fits in."""
    if not hasattr(t, "_length"):
        t._length = {}
    if section not in t._length:
        ms = [m for m in t.pick(section=section) if m.inns]
        ov = [sum(x.balls for x in m.inns) / 6 for m in ms]
        t._length[section] = (384.0 if not ov else quantile(ov, 0.99) if sum(len(m.inns) == 4 for m in ms) >= 20 else 450.0 if ms[0].format == "Test" else float(next((d for d in (288, 384, 450) if max(ov) <= d), 450)))
    return t._length[section]


def slot(t, m, x) -> str:
    """Which innings of the match it was; the fourth apart: chasing, or batting to save it (three an over or more needed in the time left, and not got)."""
    if m.kind != "multi" or x.no < 4:
        return str(x.no)
    before = [y for y in m.inns if y.no < 4]
    target = sum(y.runs if y.team != x.team else -y.runs for y in before) + 1
    whole = max(length(t, m.section), sum(y.balls for y in m.inns) / 6)
    left = whole - sum(y.balls for y in before) / 6
    return "4c" if m.winner == x.team or left > 0 and target / left < 3 else "4s"


def slots(t, section: str) -> dict:
    """{(match, innings): its slot} in a whole competition."""
    if not hasattr(t, "_slots"):
        t._slots = {}
    if section not in t._slots:
        t._slots[section] = {(m.id, x.no): slot(t, m, x) for m in t.pick(section=section) for x in m.inns}
    return t._slots[section]


def groups(outs: dict) -> dict:
    """{place: the places it goes with}: until twenty have been out between them, a place goes with the next one; what's left at the end with the last that had enough."""
    if BEFORE:
        return {p: [p] for p in range(1, 13)}
    out, now = [], []
    for p in range(1, 13):
        now.append(p)
        if sum(outs.get(q, 0) for q in now) >= 20:
            out.append(now)
            now = []
    if now:
        if out:
            out[-1] = out[-1] + now
        else:
            out = [now]
    return {p: g for g in out for p in g}


def usual_bats(t, section: str) -> dict:
    """{(slot, place): (average, strike rate)} of everybody there."""
    if not hasattr(t, "_ubats"):
        t._ubats = {}
    if section not in t._ubats:
        s, sums = slots(t, section), defaultdict(lambda: [0, 0, 0])
        for i in innings(t)[0][section]:
            z = sums[s[i.m.id, i.x.no], i.pos]
            z[0], z[1], z[2] = z[0] + i.runs, z[1] + i.out, z[2] + i.balls
        out = {}
        for k in {a for a, _ in sums}:
            of = groups({p: sums[a, p][1] for a, p in list(sums) if a == k})
            for p in range(1, 13):
                r, o, b = (sum(sums[k, q][j] for q in of[p] if (k, q) in sums) for j in range(3))
                out[k, p] = (per(r, o), per(r, b, 100))
        t._ubats[section] = out
    return t._ubats[section]


def main_bowlers(t, section: str) -> set:
    """Those who bowl a tenth of an innings' balls or more, on average."""
    if not hasattr(t, "_mains"):
        t._mains = {}
    if section not in t._mains:
        share = defaultdict(list)
        for w, _, x in spells(t)[0][section]:
            if x.balls:
                share[w.player].append(w.balls / x.balls)
        t._mains[section] = {p for p, v in share.items() if sum(v) / len(v) >= 0.10 - 1e-9}
    return t._mains[section]


def sums(g) -> dict:
    runs, wk, balls = sum(w.runs for w, *_ in g), sum(w.wkts for w, *_ in g), sum(w.balls for w, *_ in g)
    return dict(n=len(g), runs=runs, wk=wk, balls=balls, average=per(runs, wk), economy=per(runs, balls, 6), strike=per(balls, wk))


def usual_ball(t, section: str, name: str, pick) -> dict:
    """The main bowlers' spells here that `pick` takes, added up (kept by `name`)."""
    if not hasattr(t, "_uball"):
        t._uball = {}
    if (section, name) not in t._uball:
        who = main_bowlers(t, section)
        t._uball[section, name] = sums([s for s in spells(t)[0][section] if s[0].player in who and pick(s)])
    return t._uball[section, name]


def near(look, what, page, mine, by=0.0051):
    look.eq(what, None if page is None else page, mine, by=by)


REST = {"1": ("2", "3", "4c", "4s"), "2": ("1", "3", "4c", "4s"), "3": ("1", "2", "4c", "4s"), "4c": ("1", "2", "3"), "4s": ("1", "2", "3")}


@check("innings by innings", "players pages", "")
def by_innings(look, got):
    o = page(look, got)
    if not o or len(o[1]) != 1:
        return
    p, secs, mine, balls = o
    t, sec = look.t, secs[0]
    s = slots(t, sec)
    d = got.get("bat_innings")
    if d and d.get("views"):
        multi = d["kind"] == "multi"
        for v in d["views"]:
            for r in v["rows"]:
                g = [i for i in mine if s[i.m.id, i.x.no] == r["slot"]]
                rest = [i for i in mine if s[i.m.id, i.x.no] in (REST[r["slot"]] if multi else ({"1": ("2",), "2": ("1",)}[r["slot"]]))]
                outs, runs, bf = sum(i.out for i in g), sum(i.runs for i in g), sum(i.balls for i in g)
                at = f"batting, {r['label']}"
                look.eq(at, (r["innings"], r["not_outs"], r["runs"], r["fifties"], r["hundreds"], r["other_innings"]), (len(g), len(g) - outs, runs, sum(50 <= i.runs < 100 for i in g), sum(i.runs >= 100 for i in g), len(rest)))
                top = max(g, key=lambda i: (i.runs, not i.out))
                look.eq(f"{at} highest", r["high"], f"{top.runs}{'' if top.out else '*'}")
                near(look, f"{at} average", r["average"], per(runs, outs), 0.51 if v["key"] == "other" else 0.0051)
                near(look, f"{at} strike rate", r["strike_rate"], per(runs, bf, 100), 0.51 if v["key"] == "other" else 0.0051)
                near(look, f"{at} otherwise", r["other_average"], ave(rest), 0.51)
                near(look, f"{at} pace otherwise", r["other_sr"], per(sum(i.runs for i in rest), sum(i.balls for i in rest), 100), 0.51)
                u = usual_bats(t, sec)
                for col, k in (("usual_average", 0), ("usual_sr", 1)):
                    some = [u[r["slot"], i.pos][k] for i in g if u.get((r["slot"], i.pos), (None, None))[k] is not None]
                    near(look, f"{at} {col}", r[col], sum(some) / len(some) if some else None)
                if v["key"] == "normal":
                    look.eq(f"{at} parts", tuple(v["parts"][v["rows"].index(r)][k] for k in ("runs", "outs", "bf", "inns")), (runs, outs, bf, len(g)))
            if v["key"] == "normal":
                g, z = [i for i in mine if i.x.no <= (4 if multi else 2)], v["total"]
                look.eq("batting, every innings", (z["innings"], z["runs"], z["not_outs"]), (len(g), sum(i.runs for i in g), sum(not i.out for i in g)))
    d = got.get("bowl_innings")
    if d and d.get("views"):
        multi = d["kind"] == "multi"
        for v in d["views"]:
            for k, r in enumerate(v["rows"]):
                at = f"bowling, {v['label']}, {r['label']}"
                inn = lambda z: s[z[1].id, z[2].no]      # noqa: E731
                if v["key"] in ("normal", "other", "usual"):
                    g = [z for z in balls if inn(z) == r["slot"]]
                    rest = sums([z for z in balls if inn(z) in (REST[r["slot"]] if multi else ({"1": ("2",), "2": ("1",)}[r["slot"]]))])
                    f, u = sums(g), usual_ball(t, sec, f"slot {r['slot']}", lambda z: s[z[1].id, z[2].no] == r["slot"])
                    best = max((z[0] for z in g), key=lambda w: (w.wkts, -w.runs))
                    look.eq(at, (r["innings"], r["overs"], r["runs"], r["wickets"], r["bbi"], r["hauls"], r["other_innings"]),
                            (f["n"], overs(f["balls"]), f["runs"], f["wk"], f"{best.wkts}/{best.runs}", sum(z[0].wkts >= HAULS[d["kind"]] for z in g), rest["n"]))
                    for col, mine_ in (("average", f["average"]), ("economy", f["economy"]), ("strike_rate", f["strike"]), ("other_average", rest["average"]), ("other_economy", rest["economy"]),
                                       ("usual_average", u["average"]), ("usual_economy", u["economy"])):
                        if col in r:
                            near(look, f"{at} {col}", r[col], mine_, 0.051 if v["key"] == "other" else 0.0051)
                elif v["key"] == "pitches":
                    g = [z for z in balls if r["slot"] == "all" or inn(z) == r["slot"]]
                    f = sums(g)
                    every = spells_by_match(t, sec)
                    mates = [z for mid, no, team in dict.fromkeys((z[1].id, z[2].no, z[0].team) for z in g) for z in every[mid] if z[2].no == no and z[0].team == team and z[0].player != p]
                    opp = [z for mid, team in dict.fromkeys((z[1].id, z[0].team) for z in g) for z in every[mid] if z[0].team != team and z[0].player != p]
                    for col, mine_ in (("average", f["average"]), ("economy", f["economy"]), ("mates_average", sums(mates)["average"]), ("mates_economy", sums(mates)["economy"]), ("opp_average", sums(opp)["average"]),
                                       ("opp_economy", sums(opp)["economy"])):
                        near(look, f"{at} {col}", r[col], mine_, 0.0501)
                elif v["key"] == "match":
                    g = sums([z for z in balls if z[2].no == int(r["slot"])])
                    look.eq(at, (r["innings"], r["wickets"]), (g["n"], g["wk"]))
                    near(look, f"{at} average", r["average"], g["average"], 0.0501)
                    near(look, f"{at} usual", r["usual_average"], usual_ball(t, sec, f"innings {r['slot']}", lambda z: z[2].no == int(r["slot"]))["average"], 0.0501)
                elif v["key"] == "newball":
                    first = r["slot"] == "new"
                    on = lambda z: ([w.player for w in z[2].bowl].index(z[0].player) < 2) == first      # noqa: E731
                    f, u = sums([z for z in balls if on(z)]), usual_ball(t, sec, f"new ball {first}", on)
                    look.eq(at, (r["innings"], r["overs"], r["wickets"]), (f["n"], overs(f["balls"]), f["wk"]))
                    for col, mine_ in (("average", f["average"]), ("economy", f["economy"]), ("usual_average", u["average"]), ("usual_economy", u["economy"]), ("strike_rate", f["strike"]), ("per_innings", per(f["wk"], f["n"]))):
                        near(look, f"{at} {col}", r[col], mine_, 0.0501)
                elif v["key"] == "dots":
                    has = [z for z in balls if z[0].kind == "D" and z[0].second is not None]
                    pc = lambda g: per(sum(z[0].second for z in g), sum(z[0].balls for z in g), 100)      # noqa: E731
                    g = [z for z in has if inn(z) == r["slot"]]
                    look.eq(at, (r["innings"], r["dots"]), (len(g), sum(z[0].second for z in g)))
                    near(look, f"{at} %", r["pct"], pc(g), 0.0501)
                    near(look, f"{at} otherwise", r["other_pct"], pc([z for z in has if inn(z) != r["slot"]]), 0.0501)


def spells_by_match(t, sec: str) -> dict:
    if not hasattr(t, "_sbm"):
        t._sbm = {}
    if sec not in t._sbm:
        out = defaultdict(list)
        for z in spells(t)[0][sec]:
            out[z[1].id].append(z)
        t._sbm[sec] = out
    return t._sbm[sec]


# ---------------------------------------------------------------- numbers no check had read till 31 December ("Chases lost" had innings in it with nothing to chase)
def _per_out(g: list) -> float | None:
    return per(sum(i.runs for i in g), sum(i.out for i in g))


@check("a player when chasing, and after a poor game", "players pages", "")
def chasing_and_after(look, got):
    q = page(look, got)
    if not q:
        return
    p, secs, mine, balls = q
    c = (got.get("batting") or {}).get("chasing") if isinstance(got.get("batting"), dict) else None
    g = [i for i in mine if i.x.no == (4 if i.kind == "multi" else 2) and i.m.how == "win"]
    if isinstance(got.get("batting"), dict) and "chasing" in got["batting"]:
        look.eq("has batted in a chase", c is not None, bool(g))
    if c:
        w, lost = [i for i in g if i.m.winner == i.team], [i for i in g if i.m.winner != i.team]
        look.eq("chases won, lost, not out in wins", (c["won_innings"], c["lost_innings"], c["not_out_in_wins"]), (len(w), len(lost), sum(not i.out for i in w)))
        near(look, "average in wins", c["won_average"], _per_out(w), 0.0501)
        near(look, "average in defeats", c["lost_average"], _per_out(lost), 0.0501)
    b = got.get("bounce") or {}
    for side, rows, bad in (("bat", [(i.m, i.runs, i.out) for i in mine], lambda r: r[1] < 10 and r[2]), ("bowl", [(m, w.wkts, w.runs) for w, m, _ in balls], lambda r: r[1] == 0 and r[2] >= 30)):
        d = b.get(side)
        poor = [r for r in rows if bad(r)]
        look.eq(f"{side}: poor ones", d["poor"] if d else 0, len(poor)) if "bounce" in got else None
        if not d or not d["shown"]:
            continue
        games = list(dict.fromkeys(r[0].id for r in rows))
        after = {y for x, y in zip(games, games[1:]) if x in {r[0].id for r in poor}}
        then = [r for r in rows if r[0].id in after]
        mean = (lambda v: per(sum(r[1] for r in v), sum(r[2] for r in v))) if side == "bat" else (lambda v: per(sum(r[2] for r in v), sum(r[1] for r in v)))
        look.eq(f"{side}: games after one", d["followed"], len(after))
        near(look, f"{side}: the game after", d["after_avg"], mean(then), 0.0501)
        parts = defaultdict(list)          # (each competition's own usual, as often as they got out, or took a wicket, there in the games after)
        for r in rows:
            parts[r[0].section].append(r)
        own = {s: mean(v) for s, v in parts.items()}
        per_ = 2 if side == "bat" else 1
        want = mean(rows) if len(parts) < 2 else None
        for much in (lambda r: r[per_], lambda r: 1):
            w = [(much(r), own[r[0].section]) for r in then if own[r[0].section] is not None]
            if len(parts) > 1 and want is None and sum(k for k, _ in w):
                want = sum(k * v for k, v in w) / sum(k for k, _ in w)
        near(look, f"{side}: the usual", d["usual_avg"], want, 0.0501)


def halves_of(t, sec: str) -> set:
    """The stronger half of a competition's sides: won out of won, lost and drawn, each as if it had won two and lost two already, over the middle side's."""
    if not hasattr(t, "_halves"):
        t._halves = {}
    if sec not in t._halves:
        c: dict = defaultdict(Counter)
        for m in t.matches:
            if m.section == sec:
                for x in {m.home, m.away}:
                    c[x][m.side(x)] += 1
        pct = {x: (v["W"] + 2) / (v["W"] + v["L"] + v["D"] + 4) for x, v in c.items()}
        mid = quantile(list(pct.values()), 0.5)
        t._halves[sec] = {x for x, v in pct.items() if v > mid + 1e-12}
    return t._halves[sec]


@check("a player against stronger and weaker sides", "players pages", "")
def stronger_weaker(look, got):
    q = page(look, got)
    if not q:
        return
    _, _, mine, balls = q
    for part, rows, of in (("batting", [(i.section, i.opp, i.runs, i.out) for i in mine], _bat_avg), ("bowling", [(m.section, x.team, w.runs, w.wkts) for w, m, x in balls], _bat_avg)):
        s = next((s for s in ((got.get(part) or {}).get("splits") or {}).get("rows") or [] if s["title"] == "Against stronger or weaker teams"), None)
        for r in (s or {}).get("rows") or []:
            g = [z for z in rows if (z[1] in halves_of(look.t, z[0])) == (r["label"] == "Stronger half")]
            if part == "batting":
                look.eq(f"{part} {r['label']} innings", r["n"], len(g))
                near(look, f"{part} {r['label']} average", r["value"], of(g), 0.0051)


def _bat_avg(g: list) -> float | None:
    return per(sum(z[2] for z in g), sum(z[3] for z in g))

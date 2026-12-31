"""The pages about the next match counted again (see charts.py): Opponent preview, About them (how they play, their danger men, the team talk, their players where the match is), and on
every such page: nobody is named for a side who hasn't played for it there in two years, or is with another one since."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import check, per
from charts_players import ave, innings, spells
from charts_preview import pv
from charts_story import points, team_in
from charts_teamrest import usual_falls, whole

CHEAP, PAIRS = {"t20": 30, "one": 50, "multi": 75}, [("Openers (1–2)", 1, 2), ("Top order (3–4)", 3, 4), ("Middle order (5–7)", 5, 7), ("Lower order (8–11)", 8, 11)]
ATTACK, SQUEEZE = {"t20": 18, "one": 32, "multi": 55}, {"t20": 7.5, "one": 5.0, "multi": 3.0}


# --------------------------------------------------------------------------- who is still theirs
def theirs(t, ms, team: str) -> set:
    """Everybody who has played for a side in these matches in the two years before its last one (in each competition of them), and not for another side of its clubs' competitions since."""
    out, end = set(), {}
    for m in ms:
        if team in m.teams and played_in(m):
            end[m.section] = max(end.get(m.section, m.date), m.date)
    for m in ms:
        if team in m.teams and m.section in end and (end[m.section] - m.date).days <= 730:
            out |= side_of(m, team)
    return out - gone(t, team, max((m.date for m in ms), default=None) if ms and max(m.date for m in ms) < max(m.date for m in t.matches if m.section in {x.section for x in ms}) else None)


def side_of(m, team: str) -> set:
    from charts_story import sides
    return sides(m).get(team, set())


def played_in(m) -> bool:
    from charts_story import sides
    return any(sides(m).values())


def gone(t, team: str, until=None) -> set:
    kept = t.__dict__.setdefault("_left", {})
    if (team, until) not in kept:
        clubs = [m for m in t.matches if m.level != "International" and (until is None or m.date <= until)]
        secs = {m.section for m in clubs if team in m.teams}
        own, other = {}, {}
        for m in clubs:
            if m.section in secs:
                for s in m.teams:
                    box = own if s == team else other
                    for p in side_of(m, s):
                        box[p] = max(box.get(p, m.date), m.date)
        kept[team, until] = {p for p, d in own.items() if p in other and other[p] > d}
    return kept[team, until]


def names_in(x):
    """Every player a table or a list of dicts names."""
    if isinstance(x, dict):
        if isinstance(x.get("player"), str):
            yield x["player"]
        c = x.get("who_col")
        for i, r in enumerate(x.get("rows") or []):
            if c is not None and isinstance(r, list) and not (x.get("dim") or [False] * (i + 1))[i]:
                yield str(r[c])
        for k, v in x.items():
            if k != "rows" or c is None:
                yield from names_in(v)
    elif isinstance(x, list):
        for v in x:
            yield from names_in(v)


@check("nobody long gone in a plan for the next match", "pages", "/api/preview")
def now_only(look, got):
    o = pv(look, got)
    if not o:
        return
    b, me, opp, sec, ms = o
    his = theirs(look.t, ms, opp)
    for k in ("danger", "talk", "key_wicket", "attack", "styles", "rings", "aims", "by_country"):
        for p in set(names_in(b.get(k))):
            if k != "danger" or not (b[k].get("note")):          # (last season's, and the page says so)
                look.eq(f"{k}: {p} is still {opp}'s", p in his, True)
    mine = theirs(look.t, ms, me) if me else set()
    for s in b.get("matchups") or []:
        for r, dim in zip(s.get("rows") or [], s.get("dim") or []):
            one, two = (his, mine) if s["title"].endswith("your batters") else (mine, his)
            look.eq(f"{r[0]} v {r[1]}: greyed", dim, not (r[0] in one and r[1] in two))
        q = re.match(r"(?:⚠️ Danger man|🎯 Best weapon): (.+?), (.+?) v (.+?)\.", s.get("note") or "")
        if q:
            look.eq(f"{s['title']}: {q[1]} and {q[3]} are still there", (q[1] in his | mine, q[3] in his | mine), (True, True))


@check("nobody long gone in the planner", "pages", "/api/planner")
def plan_only(look, got):
    b = got.get("body") or {}
    if got.get("tab") not in ("Bowling plan", "Partnerships") or not got.get("section"):
        return
    ms = look.games(got)
    mine = theirs(look.t, ms, got["team"])
    for k in ("plan", "batting", "bowling"):
        g = b.get(k) or {}
        seen_grey = False
        for r, dim in zip(g.get("rows") or [], g.get("dim") or []):
            here = all(p in mine for p in str(r[0]).split(" & "))
            look.eq(f"{k}: {r[0]} greyed", dim, not here)
            look.eq(f"{k}: {r[0]} stands above those gone", seen_grey and not dim, False)
            seen_grey = seen_grey or dim


# --------------------------------------------------------------------------- how they play
@check("Preview: how they play", "pages", "/api/preview")
def how(look, got):
    o = pv(look, got)
    h = o and o[0].get("how")
    if not h or not h.get("bowling"):
        return
    b, me, opp, sec, ms = o
    kind, here = ms[0].kind, [m for m in ms if m.season == h["season"] and opp in m.teams]
    look.eq("matches", h["matches"], len(here))
    look.eq("this season", h["this"], max(ms, key=lambda m: (m.date, m.id)).season)
    ours, others = [x for m in here for x in m.inns if x.team == opp and not m.no_ball()], [x for m in here for x in m.inns if x.team != opp and not m.no_ball()]
    text, fell = " ".join(h["bowling"]), usual_falls([[s for _, s in x.falls] for x in others])
    for w, v in re.findall(r"(?:their|the) (\d)(?:st|nd|rd)(?: wicket)? at (\d+)", text):
        look.eq(f"wicket {w} at", int(v), whole(fell[int(w)]))
    q = re.search(r"3 down for (\d+) or fewer in ([\d,]+) of ([\d,]+) innings, and bowled them out in (\d+)", text)
    if q:
        look.eq("3 down cheaply, out of, bowled out", tuple(int(x.replace(",", "")) for x in q.groups()),
                (CHEAP[kind], sum(len(x.falls) >= 3 and x.falls[2][1] <= CHEAP[kind] for x in others), len(others), sum(bool(x.all_out) for x in others)))
    bowl = [(n, w) for x in others for n, w in enumerate(x.bowl)]
    wk, balls, runs = (sum(getattr(w, k) for _, w in bowl) for k in ("wkts", "balls", "runs"))
    q = re.search(r"took (\d+)% of the wickets \(([\d,]+) of ([\d,]+)\); (\d+)% of the batters", text)
    if q:
        new, out = sum(w.wkts for n, w in bowl if n < 2), [i for x in others for i in x.bat if i.batted and i.out]
        look.eq("the new ball's wickets", (int(q[2].replace(",", "")), int(q[3].replace(",", ""))), (new, wk))
        look.text("the new ball's share", q[1], per(new, wk, 100), 0)
        look.text("top-order batters out", q[4], per(sum(i.pos <= 3 for i in out), len(out), 100), 0)
    q = re.search(r"They (attack and squeeze|attack|squeeze|neither attack nor squeeze): a wicket every (\d+) balls?, ([\d.]+) runs an over", text)
    if q:
        a, s = balls / wk <= ATTACK[kind], runs / balls * 6 < SQUEEZE[kind]
        look.eq("attack or squeeze", q[1], "attack and squeeze" if a and s else "attack" if a else "squeeze" if s else "neither attack nor squeeze")
        look.text("balls a wicket", q[2], per(balls, wk), 0)
        look.text("runs an over", q[3], per(runs, balls, 6), 2)
    bats = [i for x in ours for i in x.bat if i.batted]
    part = lambda lo, hi: [i for i in bats if lo <= i.pos <= hi]                                                              # noqa: E731
    rows = {r[0]: r for r in (h.get("parts") or {}).get("rows", [])}
    rate, sixes = {}, {}
    for name, lo, hi in PAIRS:
        x = part(lo, hi)
        r, bl, f4, f6 = (sum(getattr(i, k) for i in x) for k in ("runs", "balls", "fours", "sixes"))
        rate[name], sixes[name] = per(r, bl, 100), f6
        look.eq(f"{name} is there", name in rows, bl > 0)
        if name in rows and bl:
            w = rows[name]
            look.eq(name, (w[1], w[2], w[5], w[6]), (r, bl, f4, f6))
            look.text(f"{name} rate", w[3], per(r, bl, 100), 1)
            look.text(f"{name} in fours and sixes", w[4], per(4 * f4 + 6 * f6, r, 100), 0, "%")
    text, total = " ".join(h["batting"]), sum(i.runs for i in bats)
    op, mid = rate[PAIRS[0][0]], rate[PAIRS[2][0]]
    if op and mid:
        said = "blast from the start" if op >= 1.1 * mid else "build, then blast" if mid >= 1.1 * op else "keep much the same pace"
        look.eq("their pace", said in text, True)
    q = re.search(r"(\d+)% of their runs come in fours and (\d+)% in sixes(?:; the (.+?) hit the most sixes \((\d+)\))?", text)
    if q:
        look.text("in fours", q[1], per(4 * sum(i.fours for i in bats), total, 100), 0)
        look.text("in sixes", q[2], per(6 * sum(i.sixes for i in bats), total, 100), 0)
        if q[3]:
            top = max(sixes, key=lambda k: sixes[k])
            look.eq("most sixes", (q[3], int(q[4])), (top.split(" (")[0].lower(), sixes[top]))
    q = re.search(r"usual score at each wicket: ([\d/, ]+)", text)
    if q:
        fell, n = usual_falls([[s for _, s in x.falls] for x in ours]), Counter(k for x in ours for k in range(1, len(x.falls) + 1))
        want = []
        for w in range(1, 11):
            if n[w] < 0.5 * max(len(ours), 1) or not n[w]:
                break
            want.append(f"{whole(fell[w])}/{w}")
        look.eq("usual score at each wicket", q[1].strip().rstrip("."), ", ".join(want))


# --------------------------------------------------------------------------- the danger men
@check("Preview: their danger men", "pages", "/api/preview")
def danger(look, got):
    o = pv(look, got)
    d = o and o[0].get("danger")
    if not d or not d.get("men"):
        return
    b, me, opp, sec, ms = o
    t, here = look.t, [m for m in ms if m.season == d["season"]]
    pts, each = defaultdict(float), points(t, sec)
    for m in here:
        for (side, p), v in each.get(m.id, {}).items():
            if side == opp:
                pts[p] += v
    top = sorted(pts.values(), reverse=True)[:3]
    end = max(m.date for m in here)
    for x, v in zip(d["men"], top):
        p = x["player"]
        look.eq(f"{p} points", x["points"], pts[p], .006)
        look.eq(f"{p} is one of the three", x["points"], v, .006)
        look.eq(f"{p} matches", x["matches"], sum(team_in(m, p) == opp for m in here))
        look.eq(f"{p} with bat and ball", x["batting"] + x["bowling"], x["points"], .011)
        his = [i for i in innings(t)[1].get(p, []) if i.section == sec and i.team == opp and i.m.date <= end]
        look.eq(f"{p} last five innings", [(i["runs"], i["balls"], i["out"], i["opp"], i["id"]) for i in x["innings"]], [(i.runs, i.balls, bool(i.out), i.opp, i.m.id) for i in his[-5:]])
        look.eq(f"{p} last five as printed", [i["text"] for i in x["innings"]], [f"{i.runs}{'' if i.out else '*'} ({i.balls})" for i in his[-5:]])
        his = [(w, m) for w, m, _ in spells(t)[1].get(p, []) if m.section == sec and w.team == opp and m.date <= end]
        look.eq(f"{p} last five spells", [(w["text"], w["balls"], w["id"]) for w in x["spells"]], [(f"{w.wkts}/{w.runs}", w.balls, m.id) for w, m in his[-5:]])


# --------------------------------------------------------------------------- the team talk
@check("Preview: the team talk's board", "pages", "/api/preview")
def talk(look, got):
    o = pv(look, got)
    d = o and o[0].get("talk")
    if not d:
        return
    b, me, opp, sec, ms = o
    t, last = look.t, [m for m in ms if opp in m.teams][-10:]
    ids, his = {m.id for m in last}, theirs(look.t, ms, opp)
    bat, bowl = defaultdict(list), defaultdict(list)
    for i in innings(t)[0][sec]:
        if i.m.id in ids and i.team == opp:
            bat[i.p].append(i)
    for w, m, _ in spells(t)[0][sec]:
        if m.id in ids and w.team == opp:
            bowl[w.player].append(w)
    runs = sorted((sum(i.runs for i in v) for p, v in bat.items() if p in his), reverse=True)[:6]
    look.eq("the batters' runs", [x["runs"] for x in d["batters"]], runs)
    for x in d["batters"]:
        v = bat[x["player"]]
        look.eq(f"{x['player']} runs", x["runs"], sum(i.runs for i in v))
        look.eq(f"{x['player']} last scores", x["said"], " ".join(f"{i.runs}{'' if i.out else '*'}" for i in [i for i in innings(t)[1][x["player"]] if i.section == sec and i.team == opp][-5:]))
        q = re.match(r"(\d+) innings · (?:average ([\d.]+)|(.+?)) · strike rate ([\d.]+|–) · best (\d+)", x["note"])
        look.eq(f"{x['player']} innings and best", q and (int(q[1]), int(q[5])), (len(v), max(i.runs for i in v)))
        if q and q[2]:
            look.text(f"{x['player']} average", q[2], ave(v), 1)
        if q:
            look.text(f"{x['player']} rate", q[4], per(sum(i.runs for i in v), sum(i.balls for i in v), 100), 1)
    wk = sorted((sum(w.wkts for w in v) for p, v in bowl.items() if p in his), reverse=True)[:6]
    look.eq("the bowlers' wickets", [x["wickets"] for x in d["bowlers"]], [w for w in wk if w])
    for x in d["bowlers"]:
        v = bowl[x["player"]]
        r, n, k = sum(w.runs for w in v), sum(w.balls for w in v), sum(w.wkts for w in v)
        look.eq(f"{x['player']} wickets", x["wickets"], k)
        look.text(f"{x['player']} economy", x["said"].split(" an over")[0], per(r, n, 6), 1)
        q = re.match(r"economy ([\d.]+) · average ([\d.]+)", x["note"])
        if q:
            look.text(f"{x['player']} economy, in full", q[1], per(r, n, 6), 2)
            look.text(f"{x['player']} average", q[2], per(r, k), 1)
    # their first six stands against every side's: the runs of every stand of that wicket, over the ones that were broken
    at, all_, n = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), Counter()
    for m in ms:
        for x in [] if m.no_ball() else m.inns:
            for w, r, broken in stands_of(x):
                for box in (all_, at) if x.team == opp else (all_,):
                    box[w][0] += r
                    box[w][1] += broken
                n[w] += x.team == opp
    for s in d["stands"]:
        w = s["wicket"]
        own, usual = per(*at[w]), per(*all_[w])
        look.eq(f"stand {w}: how many", s["note"], f"{n[w]:,} stand{'' if n[w] == 1 else 's'}")
        look.text(f"stand {w}: theirs", re.match(r"[\d,]+", s["said"])[0], own, 0)
        look.text(f"stand {w}: others'", s["said"].split("others ")[1], usual, 0)
        look.eq(f"stand {w}: against the usual", s["value"], (own / usual - 1) * 100, .01)
    if d["stands"]:
        low = min(d["stands"], key=lambda s: s["value"])
        look.eq("the softest", d["worst"], low["wicket"])
        look.eq("the words about it", ("softest" in d["tell"], "level with" in d["tell"]), (round(low["value"]) < 0, round(low["value"]) == 0))


def stands_of(x):
    """(wicket, runs, whether it was broken) of an innings: between one fall and the next, and the one still in at the end (with somebody still to come, or runs in it)."""
    was = 0
    for k, (_, s) in enumerate(x.falls, start=1):
        yield k, s - was, 1
        was = s
    if len(x.falls) < 10 and not x.all_out and len(x.falls) == (x.wkts or 0):
        yield len(x.falls) + 1, x.runs - was, 0


# --------------------------------------------------------------------------- their players where the match is
@check("Preview: their players where the match is", "pages", "/api/preview")
def there(look, got):
    o = pv(look, got)
    d = o and o[0].get("by_country")
    if not d or not d.get("venues"):
        return
    b, me, opp, sec, ms = o
    t, last = look.t, [m for m in ms if opp in m.teams][-10:]
    now = set().union(*(side_of(m, opp) for m in last)) - gone(t, opp)
    c = t.career.matches
    host = dict(zip(c.match_id.astype(str), c.hosted_in.fillna("").astype(str) if "hosted_in" in c else [""] * len(c)))         # (a neutral ground: the hosts, when they were picked)
    for w, v in d["venues"].items():
        if v.get("none"):
            continue
        at = {"Home": me, "Away": opp, "Neutral": ""}[w]
        here = {m.id for m in ms if (host[m.id] if m.neutral else m.home) == at}
        look.eq(f"{w}: how many", len(v["rows"]), len({p for m in ms if m.id in here and opp in m.teams for p in side_of(m, opp)} & now))
        for r in v["rows"]:
            p = r[0]
            look.eq(f"{w}: {p} matches", r[1], sum(m.id in here and team_in(m, p) == opp for m in ms))
            i = [x for x in innings(t)[1].get(p, []) if x.m.id in here and x.team == opp]
            s = [x for x, m, _ in spells(t)[1].get(p, []) if m.id in here and x.team == opp]
            if r[2] != "–":
                look.eq(f"{w}: {p} runs", r[2], sum(x.runs for x in i))
                look.text(f"{w}: {p} average", r[3], ave(i) if i else None, 1)
                look.text(f"{w}: {p} rate", r[4], per(sum(x.runs for x in i), sum(x.balls for x in i), 100), 1)
            if r[5] != "–":
                look.eq(f"{w}: {p} wickets", r[5], sum(x.wkts for x in s))
                look.text(f"{w}: {p} bowling average", r[6], per(sum(x.runs for x in s), sum(x.wkts for x in s)), 1)
                look.text(f"{w}: {p} economy", r[7], per(sum(x.runs for x in s), sum(x.balls for x in s), 6), 2)



# --------------------------------------------------------------------------- the match plan's ideas, in words
TIMES = {"never": 0, "once": 1, "twice": 2}


def times(word: str) -> int:
    return TIMES[word] if word in TIMES else int(word.split()[0].replace(",", ""))


def slid(x) -> bool:
    """Four or more wickets for thirty runs or fewer somewhere in an innings (from the fall before the first of them, or the start, to the last)."""
    f = [0, *(s for _, s in x.falls)]
    return any(f[i + 4] - f[i] <= 30 for i in range(len(f) - 4))


def tail_adds(xs) -> tuple[float | None, int]:
    d = [x.runs - x.falls[6][1] for x in xs if x.all_out and len(x.falls) >= 7]
    return per(sum(d), len(d)), len(d)


def met(t, batter: str, bowler: str, ids=None) -> tuple[int, int]:
    """(how often the one got the other out, the innings both were in) over the whole career."""
    n = k = 0
    his = {(m.id, x.no): w.team for w, m, x in spells(t)[1].get(bowler, [])}
    for i in innings(t)[1].get(batter, []):
        if (i.m.id, i.x.no) in his and his[i.m.id, i.x.no] != i.team and (ids is None or i.m.id in ids):
            n += 1
            k += took(t).get((i.m.id, i.x.no, batter)) == bowler
    return k, n


def took(t) -> dict:
    """{(match, innings, batter): the bowler who got them out} (never a run-out)."""
    if not hasattr(t, "_took"):
        b = t.career.batting
        b = b[b.did_bat & b.out & (b.how_out != "run out")]
        t._took = {(str(a), int(n), p): w for a, n, p, w in zip(b.match_id, b.innings_no, b.player, b.bowler)}
    return t._took


@check("Match plan: the ideas, line by line", "pages", "/api/preview")
def ideas(look, got):
    o = pv(look, got)
    d = o and o[0].get("ideas")
    if not d or not d.get("groups"):
        return
    b, me, opp, sec, ms = o
    t, every = look.t, [x for m in ms if not m.no_ball() for x in m.inns if x.balls or x.runs or x.wkts]
    hers = {s: [x for x in every if x.team == s] for s in (me, opp) if s}
    bats = lambda p, s: [i for i in innings(t)[1].get(p, []) if i.section == sec]                              # noqa: E731
    balls = lambda p, s: [w for w, m, _ in spells(t)[1].get(p, []) if m.section == sec and w.team == s]                       # noqa: E731
    stands = lambda xs, w, two=None: [(r, k) for x in xs for n, r, k in stands_of(x) if n == w]                               # noqa: E731
    opening = lambda xs: per(sum(r for r, _ in stands(xs, 1)), sum(k for _, k in stands(xs, 1)))                              # noqa: E731
    tail_all = tail_adds(every)[0]
    for g in d["groups"]:
        for line in g["lines"]:
            if q := re.match(r"(.+?) have collapsed \(4 or more wickets for 30 or fewer\) (.+?) in ([\d,]+) innings", line):
                s = me if q[1] == "You" else opp
                look.eq(f"{s}: collapses", (times(q[2]), int(q[3].replace(",", ""))), (sum(slid(x) for x in hers[s]), len(hers[s])))
            elif q := re.match(r"(Their|Your) tail adds (\d+) after the 7th wicket(?: when bowled out)?, against (\d+) for every side(?: \((.+?); ([\d,]+) innings\))?", line):
                v, n = tail_adds(hers[me if q[1] == "Your" else opp])
                look.text(f"{q[1]} tail", q[2], v, 0)
                look.text("every tail", q[3], tail_all, 0)
                if q[5]:
                    look.eq("the tail's innings", int(q[5].replace(",", "")), n)
                    look.eq("the words for it", q[4].split(":")[0], "longer than usual" if v / tail_all >= 1.15 else "shorter than usual" if v / tail_all <= .85 else "about the usual")
            elif line.startswith(("Anchors: ", "Fast scorers: ")):
                for p, a, r in re.findall(r"(?:: |, )([^,(]+?) \((?:avg ([\d.]+), )?SR (\d+)", line):
                    v = bats(p, opp)
                    look.text(f"{p} rate", r, per(sum(i.runs for i in v), sum(i.balls for i in v), 100), 0)
                    if a:
                        look.text(f"{p} average", a, ave(v), 1)
            elif q := re.match(r"Their opening stand averages (\d+) \(every side (\d+)\)(?:; most often (.+?) & (.+?) \((\d+) stands?, (?:average (\d+)|never broken)\))?", line):
                look.text("their opening stand", q[1], opening(hers[opp]), 0)
                look.text("every side's", q[2], opening(every), 0)
            elif line.startswith("Their new ball: "):
                for p, n, w, e in re.findall(r"(?:: |, )([^,(]+?) \(([\d,]+) spells?, ([\d,]+) wickets?(?:, economy ([\d.]+))?\)", line):
                    v = [y for x in every if x.team != opp for y in [z for z in x.bowl if z.balls][:2] if y.player == p]
                    look.eq(f"{p} with the new ball", (int(n.replace(",", "")), int(w.replace(",", ""))), (len(v), sum(y.wkts for y in v)))
                    look.text(f"{p} economy with it", e, per(sum(y.runs for y in v), sum(y.balls for y in v), 6), 2)
            elif q := re.match(r"(?:Your )?([^:]+?) has got (.+?) out (once|twice|\d+ times) in (\d+) meetings?", line):
                look.eq(f"{q[1]} v {q[2]}", (times(q[3]), int(q[4])), met(t, q[2], q[1]))
            elif q := re.match(r"(.+?) at (.+?): has got them out (once|twice|\d+ times) in (\d+) meetings?", line):
                look.eq(f"{q[1]} at {q[2]}", (times(q[3]), int(q[4])), met(t, q[2], q[1]))
            elif q := re.match(r"(.+?) at (.+?): takes the most wickets of nos\. (\d) to (\d) here \((\d+)\)", line):
                lo, hi = int(q[3]), int(q[4])
                ids = {m.id for m in ms}
                n = Counter(took(t).get((i.m.id, i.x.no, i.p)) for i in innings(t)[0][sec] if i.out and lo <= i.pos <= hi and i.team != me and me in i.m.teams and i.m.id in ids)
                look.eq(f"{q[1]}: wickets of nos. {lo} to {hi}", int(q[5]), n[q[1]])
            elif q := re.match(r"(.+?) is your most expensive regular bowler: (economy|average) ([\d.]+) against ([\d.]+\d)", line):
                v, a = balls(q[1], me), [w for w, m, _ in spells(t)[0][sec]]
                f = (lambda x: per(sum(w.runs for w in x), sum(w.balls for w in x), 6)) if q[2] == "economy" else (lambda x: per(sum(w.runs for w in x), sum(w.wkts for w in x)))
                look.text(f"{q[1]}: {q[2]}", q[3], f(v), 2 if q[2] == "economy" else 1)
                look.text(f"every bowler's {q[2]}", q[4], f(a), 2 if q[2] == "economy" else 1)
            elif q := re.match(r"Your (\d)(?:st|nd|rd|th) wicket stand averages (\d+), against (\d+) for every side", line):
                w = int(q[1])
                for box, v in ((hers[me], q[2]), (every, q[3])):
                    look.text(f"stand {w}", v, per(sum(r for r, _ in stands(box, w)), sum(k for _, k in stands(box, w))), 0)
            elif q := re.match(r"(.+?) \(no\. (\d+)\) is below the usual batter there: average ([\d.–]+)(?:, SR ([\d.–]+))?; last 5: (.+?)\.$", line):
                v = bats(q[1], me)
                look.text(f"{q[1]} average", q[3], ave(v), 1)
                if q[4]:
                    look.text(f"{q[1]} rate", q[4], per(sum(i.runs for i in v), sum(i.balls for i in v), 100), 1)
                look.eq(f"{q[1]} last five", q[5], " ".join(f"{i.runs}{'' if i.out else '*'}" for i in v[-5:]))
            elif q := re.match(r"New ball: (.+?) & (.+?), ([\d.]+) wickets an innings, economy ([\d.]+) \((\d+) innings\)", line):
                v = [z for x in every if x.team != me for z in [[y for y in x.bowl if y.balls][:2]] if {y.player for y in z} == {q[1], q[2]}]
                w, r, n = (sum(getattr(y, k) for z in v for y in z) for k in ("wkts", "runs", "balls"))
                look.eq(f"{q[1]} & {q[2]} with the new ball", int(q[5]), len(v))
                look.text(f"{q[1]} & {q[2]} wickets an innings", q[3], per(w, len(v)), 1)
                look.text(f"{q[1]} & {q[2]} economy", q[4], per(r, n, 6), 2)
            else:
                look.eq("a line read", bool(re.match(r"Opening: |Nothing stands out", line)), True)          # (who opened together: only the orders of dismissals say: 'stands' is counted by its own)


@check("Preview: the head of the page", "pages", "/api/preview")
def head(look, got):
    o = pv(look, got)
    if not o or not got.get("head"):
        return
    b, me, opp, sec, ms = o
    mine = [m for m in ms if opp in m.teams]
    c, xs = Counter(m.side(opp) for m in mine), [x for m in mine if not m.no_ball() for x in m.inns if x.team == opp and (x.balls or x.runs or x.wkts)]
    k = {x["k"]: x["v"] for x in got["head"].get("kpis") or []}
    look.eq("played, won and lost, collapses", (k.get("Played"), k.get("Won–Lost"), k.get("Collapses")), (str(len(mine)), f"{c['W']}–{c['L']}", str(sum(slid(x) for x in xs))))
    look.text("won", k.get("Win %"), per(c["W"], c["W"] + c["L"] + c["D"], 100), 0, "%")
    if q := re.search(r"out of (\d+) innings", got["head"].get("caption") or ""):
        look.eq("the innings", int(q[1]), len(xs))
    for line in got["head"].get("plan") or []:
        if q := re.match(r"\*\*Key wicket: (.+?)\.\*\* .+? win (\d+)% when they make (\d+)\+ and (\d+)% when they don't", line):
            runs, won = Counter(), {m.id: m.side(opp) for m in mine}
            for i in innings(look.t)[1][q[1]]:
                if i.m.id in won and i.team == opp:
                    runs[i.m.id] += i.runs
            for word, some in ((q[2], [won[i] for i, v in runs.items() if v >= int(q[3])]), (q[4], [won[i] for i, v in runs.items() if v < int(q[3])])):
                look.text(f"{q[1]}: won then", word, per(some.count("W"), sum(s in "WLD" for s in some), 100), 0)
        elif q := re.match(r"\*\*(?:Watch out for|Your weapon:) ?(.+?):?\*\* has got (.+?) out (once|twice|\d+ times) in (\d+) meetings?", line):
            look.eq(f"{q[1]} v {q[2]}", (times(q[3]), int(q[4])), met(look.t, q[2], q[1]))
        elif q := re.match(r"\*\*Go after (.+?):\*\* (economy|average) ([\d.]+) against ([\d.]+\d)", line):
            f = (lambda x: per(sum(w.runs for w in x), sum(w.balls for w in x), 6)) if q[2] == "economy" else (lambda x: per(sum(w.runs for w in x), sum(w.wkts for w in x)))
            every = [w for w, _, _ in spells(look.t)[0][sec]]
            look.text(f"{q[1]}: {q[2]}", q[3], f([w for w in every if w.player == q[1] and w.team == opp]), 2 if q[2] == "economy" else 1)
            look.text(f"the average bowler's {q[2]}", q[4], f(every), 2 if q[2] == "economy" else 1)


# --------------------------------------------------------------------------- one order for competitions, everywhere
INTL = {"Tests": 0, "ODIs": 1, "T20Is": 2}


@check("Tests, ODIs, T20Is in that order", "pages teams comps close players", "")
def in_that_order(look, got):
    """Every list and table that names two or three of them (the owner, 14 November: "always"). A list of matches, days or series goes by its dates, and one by a figure by the figure."""
    def said(where, names):
        names = [n for n in names if n in INTL]
        if len(names) > 1 and len(names) == len(set(names)):
            look.eq(where, names, sorted(names, key=INTL.get))

    def walk(x, p):
        if isinstance(x, dict):
            if "cols" in x and isinstance(x.get("rows"), list):
                said(p + " columns", [c for c in x["cols"] if isinstance(c, str)])
            for k, v in x.items():
                walk(v, f"{p}/{k}")
        elif isinstance(x, list) and x:
            if all(isinstance(q, str) for q in x):
                said(p, x)
            elif all(isinstance(q, dict) for q in x) and not p.endswith("/next") and not any({"id", "match_id", "date", "day", "ids", "when", "runs", "end"} & set(q) for q in x):
                if p.endswith("/banner/tiles"):            # (three are seen: this season's own first)
                    x = [q for q in x if q["record"]["played"]]
                if p.endswith("/history"):                 # (by season, and within each in that order)
                    for s in dict.fromkeys(q.get("season") for q in x):
                        said(f"{p} {s}", [q.get("section") for q in x if q.get("season") == s])
                    x = []
                for k in ("section", "label", "name", "competition", "format"):
                    said(f"{p} by {k}", [q.get(k) for q in x])
            for v in x:
                walk(v, p + "/*")
    walk(got, "")

"""The knockouts and the most valuable players, counted again from the scorecards with code of their own: the road to the cup (63A, Competitions), knockout night (63C, Insights, A side up close),
the MVP board and its three lists (64A, 64B, Season review)."""

from __future__ import annotations

import re
from collections import defaultdict

from charts import check
from charts_comps import here, said, told
from truth import award

ROUNDS = ["Plate Final", "Quarter-final", "Qualifier 1", "Eliminator", "Qualifier 2", "Semi-final", "Final"]
FULL = {"T20": 120, "T20I": 120, "ODI": 300, "List A": 300, "The Hundred": 100}


def _no(m) -> int:
    return ROUNDS.index(m.stage) if m.stage in ROUNDS else 99


def through(m, ko) -> str:
    """Who went on: the winner, the winner of the super over, or the side of a game nobody won that plays a later round."""
    if m.winner or m.tiebreak:
        return m.winner or m.tiebreak
    later = [x for x in ko if _no(x) > _no(m)]
    on = [t for t in m.teams if any(t in x.teams for x in later)]
    return on[0] if len(on) == 1 else ""


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def won_by(m, on: str) -> str:
    if m.how == "win":
        if m.innings_win:
            by = "an innings"
        elif m.margin and m.by in ("runs", "wickets"):
            by = plural(m.margin, m.by[:-1])
        else:
            return f"{m.winner} won"
        left = FULL[m.format] - m.inns[1].balls if m.by == "wickets" and m.format in FULL and not m.rain and len(m.inns) == 2 else 0
        return f"{m.winner} by {by}" + (f", {plural(left, 'ball')} left" if left > 0 else "")
    if m.how == "tie" and on:
        return f"{on} in the super over"
    return told(m) + (f", {on} went through" if on else "")


def one(look, g, ko):
    """One knockout game as it's drawn."""
    m = look.t.by_id[g["id"]]
    on, tag = through(m, ko), f"{g['stage']} {m.date.day} {m.date:%b}"
    look.eq(f"{tag}: its round and day", (g["stage"], g["date"]), (m.stage, f"{m.date:%Y-%m-%d}"))
    look.eq(f"{tag}: the sides and scores", sorted((x["team"], x["score"], x["runs"]) for x in g["teams"]), sorted((t, said(m, t), sum(i.runs for i in m.inns if i.team == t)) for t in m.teams))
    if m.inns:
        look.eq(f"{tag}: who batted first", g["teams"][0]["team"], m.inns[0].team)
    look.eq(f"{tag}: who went through", ([x["team"] for x in g["teams"] if x["won"]], g["through"]), ([on] if on else [], on))
    look.eq(f"{tag}: the result", (g["result"], g["by"]), (told(m), won_by(m, on)))
    a = award(m)
    look.eq(f"{tag}: the player of the match", g["best"].split(" (")[0], (a[1] if a else m.motm or "").split(" (")[0])
    bats = [(b.runs, not b.out, b.balls) for i in m.listed for b in i.bat if b.batted]
    if look.eq(f"{tag}: somebody batted", bool(g["bat"]), bool(bats)) and bats:
        top = max(b[0] for b in bats)
        fast = min(b[2] for b in bats if b[0] == top)
        v = int(g["bat"]["text"].rstrip("*"))
        look.eq(f"{tag}: the highest score", (v, g["bat"]["balls"]), (top, fast))
        look.eq(f"{tag}: who made it", any(b.player == g["bat"]["player"] and b.runs == top and b.balls == fast and b.out == ("*" not in g["bat"]["text"]) and b.team == g["bat"]["team"] for i in m.listed for b in i.bat), True)
    balls = [(w.wkts, -w.runs) for i in m.inns for w in i.bowl if w.wkts]
    if look.eq(f"{tag}: somebody took one", bool(g["ball"]), bool(balls)) and balls:
        k, r = max(balls)
        look.eq(f"{tag}: the best figures", g["ball"]["text"], f"{k}/{-r}")
        look.eq(f"{tag}: whose", any(w.player == g["ball"]["player"] and (w.wkts, -w.runs) == (k, r) and w.team == g["ball"]["team"] for i in m.inns for w in i.bowl), True)
    return m, on


@check("Competitions: the road to the cup", "comps", "/api/competition")
def road(look, got):
    ms = here(look, got)
    if not ms or got.get("tab") == "Tournament":
        return
    ko = sorted((m for m in ms if m.knockout), key=lambda m: (_no(m), m.date, m.id))
    k = got.get("knockouts")
    look.eq("there are knock-outs", bool(k), bool(ko))
    if not k or not ko:
        return
    two = sum(m.stage == "Final" for m in ko) > 1           # (two finals: no champion, so no road to it: every game by itself)
    r, main = k["road"], [] if two else [m for m in ko if m.stage != "Plate Final"]
    look.eq("the games beside it", sorted(g["id"] for g in k["beside"]), sorted(m.id for m in ko if two or m.stage == "Plate Final"))
    look.eq("it says there are two finals", "Two finals" in k["note"], two)
    for g in k["beside"]:
        one(look, g, ko)
    if not look.eq("there is a road", bool(r), bool(main)) or not r:
        return
    fin = main[-1] if main[-1].stage == "Final" else None
    look.eq("the final", (r["final"] or {}).get("id"), fin.id if fin else None)
    drawn = [*([r["final"]] if r["final"] else []), *r["nodes"], *r["rest"]]
    look.eq("every game once", sorted(g["id"] for g in drawn), sorted(m.id for m in main))
    look.eq("how many games", r["games"], len(drawn) - len(r["rest"]))
    seen = {g["id"]: one(look, g, ko) for g in drawn}
    at, level = {m.id: i for i, m in enumerate(main)}, {g["id"]: g for g in r["nodes"]}
    for g in r["nodes"]:
        m, _ = seen[g["id"]]
        if not g["to"]:
            look.eq(f"{m.stage}: next to the cup", (fin is None, g["level"]), (True, 1))
            continue
        nxt, _ = seen[g["to"]]
        up = level.get(g["to"])
        side = (r["final"] if up is None else up)["teams"][g["slot"]]["team"]
        look.eq(f"{m.stage} {m.date.day} {m.date:%b}: it brought a side to the game it leads to", side in m.teams and side in nxt.teams and at[m.id] < at[nxt.id], True)
        look.eq(f"{m.stage} {m.date.day} {m.date:%b}: that side's last game before it", [x.id for x in main[:at[nxt.id]] if side in x.teams][-1], m.id)
        look.eq(f"{m.stage} {m.date.day} {m.date:%b}: how far out", (g["level"], up is None or g["side"] == up["side"]), (1 if up is None else up["level"] + 1, True))
    on = through(fin, ko) if fin else ""
    look.eq("the champions", (r["champion"], sorted(r["shared"])), (on, sorted(fin.teams) if fin and not on and fin.format == "Test" and fin.how in ("draw", "tie") else []))
    if on:                                # (the gold line: every game they came through, in order)
        way = [m for m in main if through(m, ko) == on]
        look.eq("whom they went through", [m.other(on) for m in way], [w for w in re.findall(r"(?:beat|went past) (.+?)(?= by | in the super over| \(|, then |\. |\.$| and beat| and went)", r["tell"][len(on) + 2:].split(" had a second chance")[0])][:len(way)])
    lost = {(t, m.stage) for m in main for t in m.teams if through(m, ko) and through(m, ko) != t and any(t in x.teams for x in main[at[m.id] + 1:])}
    look.eq("who had a second chance", sum(1 for t, s in lost if re.search(re.escape(t) + r" lost (the )?" + re.escape(s), r["tell"], re.I)), len(lost))
    pom = [award(m)[1] if award(m) else m.motm for m in main if award(m) or m.motm]
    if pom:
        look.eq("the best when it counted", r["best"].split(" in ")[0].split(" (")[0], pom[-1].split(" (")[0])


@check("A side up close: knockout night", "close", "/api/insights")
def night(look, got):
    d = got.get("side")
    if look.path != "/api/insights" or got.get("tab") != "A side up close" or not d:
        return
    t, team, secs = look.t.of or look.t, d["team"], set(got["ticked"])
    all_ = [m for m in t.matches if m.section in secs and m.knockout]
    n = d.get("night")
    if not look.eq("there are knock-outs", bool(n), bool(all_)) or not n:
        return
    cups = {(m.event, m.season) for m in all_}
    look.eq("the cups to pick", len(n["cups"]), len(cups))
    ko = sorted((m for m in t.matches if m.knockout and (m.event, m.season) == (n["event"], n["season"])), key=lambda m: (_no(m), m.date, m.id))
    # (two semi-finals of one day: either may come first)
    day = {m.id: (_no(m), m.date) for m in ko}
    look.eq("every game of it", sorted((g["id"] for g in n["games"]), key=lambda i: (day.get(i, (99, "")), i)), sorted((m.id for m in ko), key=lambda i: (day[i], i)))
    mine = [m for m in all_ if team in m.teams and (d["season"] == "all" or len(secs) > 1 or m.season == d["season"])] or [m for m in all_ if team in m.teams] or all_
    if len(secs) == 1:
        ends = {c: max(m.date for m in all_ if (m.event, m.season) == c) for c in {(m.event, m.season) for m in mine}}
        look.eq("the latest of theirs", ends.get((n["event"], n["season"])), max(ends.values()))
    seen = [one(look, g, ko) for g in n["games"]]
    if g := re.match(r"(\d+) knockout games?\. The best with the bat was (.+?)'s? (\d+)(\*?)(?:, with the ball (.+?)'s? (\d+)/(\d+))?\.", n["tell"]):
        look.eq("how many", int(g[1]), len(ko))
        look.eq("the highest score of them all", int(g[3]), max(b.runs for m in ko for i in m.listed for b in i.bat if b.batted))
        if g[6]:
            k, r = max((w.wkts, -w.runs) for m in ko for i in m.inns for w in i.bowl)
            look.eq("the best figures of them all", (int(g[6]), int(g[7])), (k, -r))
    else:
        look.eq("the sentence is there", not any(b.batted for m in ko for i in m.listed for b in i.bat), True)
    ours = [(m, on) for m, on in seen if team in m.teams]
    look.eq("their cup in a word", "won the cup" in n["tell"], bool(ours) and ours[-1][0].stage == "Final" and ours[-1][1] == team)
    look.eq("not in it", "weren't in them" in n["tell"], not ours)


def _points(t, sec: str, season: str, ipl: bool) -> dict:
    """{(player, side): [with the bat, with the ball, matches]} of one competition's season."""
    whole = [m for m in t.matches if m.section == sec and not m.no_ball()]
    bats, balls = [b for m in whole for i in m.listed for b in i.bat if b.batted], [w for m in whole for i in m.inns for w in i.bowl]
    pace = (sum(b.runs for b in bats) / max(1, sum(b.balls for b in bats)), sum(w.runs for w in balls) / max(1, sum(w.balls for w in balls)))
    out = defaultdict(lambda: [0.0, 0.0, 0])
    for m in t.matches:
        if m.section != sec or m.season != season:
            continue
        for p, s in {(b.player, b.team) for i in m.listed for b in i.bat}:
            out[p, s][2] += 1
        if ipl:
            for i in m.listed:
                for b in i.bat:
                    if b.batted:
                        out[b.player, b.team][0] += 2.5 * (b.fours or 0) + 3.5 * (b.sixes or 0)
                for w in i.bowl:
                    out[w.player, w.team][1] += 3.5 * w.wkts + (w.second or 0)
            continue
        if m.no_ball():
            continue
        slow = m.kind == "multi"
        for i in m.listed:
            for b in i.bat:
                if b.batted:
                    out[b.player, b.team][0] += b.runs + (10 if b.runs >= 50 else 0) + (10 if b.runs >= 100 else 0) + (0 if slow else (b.runs - b.balls * pace[0]) / 2)
            for w in i.bowl:
                if w.balls:
                    out[w.player, w.team][1] += 16 * w.wkts + (20 if w.wkts >= 4 else 0) + (w.balls * pace[1] - w.runs) / (4 if slow else 1)
    return out


@check("Review: the most valuable players", "comps pages", "/api/review")
def valuable(look, got):
    v = (got.get("mvp") or {}).get("mvp")
    if look.path != "/api/review" or not v or v.get("none"):
        return
    t = look.t.of or look.t
    p = {k: x for k, x in _points(t, got["section"], got["season"], v["points"] == "ipl").items() if x[2]}
    rows = v["board"]["rows"]
    look.eq("how many are on the board", len(rows), min(15, len(p)))
    best = sorted((a + b for a, b, _ in p.values()), reverse=True)
    for i, r in enumerate(rows):
        a, b, n = p[r["player"], r["team"]]
        look.eq(f"{r['player']}: matches", r["matches"], n)
        for what, page, mine in (("with the bat", r["batting"], a), ("with the ball", r["bowling"], b), ("all told", r["points"], a + b), ("a match", r["per"], (a + b) / n), (f"place {i + 1}", r["points"], best[i])):
            look.eq(f"{r['player']}: {what}", page, float(mine), by=0.5 + 1e-6)
    if g := re.match(r".+ leads with ([\d,]+) points? from (\d+) match(?:es)?, (all|mostly)? ?with (the bat|the ball|bat and ball)(?:, ([\d,]+) ahead of |, level with |\.)", v["board"]["tell"]):
        a, b, n = p[rows[0]["player"], rows[0]["team"]]
        look.eq("the leader's points and matches", (abs(int(g[1].replace(",", "")) - a - b) <= 0.5 + 1e-6, int(g[2])), (True, n))
        look.eq("how they came", g[4], "bat and ball" if min(a, b) >= (a + b) / 3 > 0 else "the bat" if a >= b else "the ball")
        if g[5]:
            look.eq("how far ahead", abs(int(g[5].replace(",", "")) - (best[0] - best[1])) <= 1 + 1e-6, True)
    else:
        look.eq("the sentence is there", v["board"]["tell"], "…")
    if g := re.search(r" (\d+) matches or more\)?: ([−-]?\d+) a match", v["board"]["tell"]):
        least = max(3, max(n for *_, n in p.values()) // 2)
        look.eq("match for match", (int(g[1]), abs(int(g[2].replace("−", "-")) - max((a + b) / n for a, b, n in p.values() if n >= least)) <= 0.5 + 1e-6), (least, True))
    x = v["three"]
    for k, val, ok in (("bat", lambda q: q[0], lambda q: q[0] > 0), ("ball", lambda q: q[1], lambda q: q[1] > 0), ("both", lambda q: q[0] + q[1], lambda q: min(q[0], q[1]) >= (q[0] + q[1]) / 3 - 1e-12 and q[0] + q[1] > 0)):
        want = sorted((val(q) for q in p.values() if ok(q)), reverse=True)[:5]
        name = {"bat": "batting", "ball": "bowling", "both": "points"}[k]
        look.eq(f"the best {k}: how many", len(x[k]), len(want))
        for i, (r, w) in enumerate(zip(x[k], want), start=1):
            look.eq(f"the best {k}, {i}: the points", r[name], float(w), by=0.5 + 1e-6)
            q = p[r["player"], r["team"]]
            look.eq(f"the best {k}, {i}: whose", (abs(val(q) - r[name]) <= 0.5 + 1e-6, ok(q)), (True, True))

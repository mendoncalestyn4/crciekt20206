"""The match page counted again (see charts.py): the scorecard as shown, the chapters and the tug of war, both sides' partnerships, the race, how each side got out, the top scores."""

from __future__ import annotations

import re
from collections import Counter

from charts import check
from charts_teamrest import usual_falls

HOW = {"c": "caught", "b": "bowled", "lbw": "lbw", "run": "run out", "st": "stumped", "hit": "hit wicket"}


def way(b) -> str:
    w = b.how.lower().split(" ")[0] if b.how else ""
    return HOW.get("c" if w.startswith("c&") else w, "")


def overs(balls: int) -> str:
    return f"{balls // 6}" + (f".{balls % 6}" if balls % 6 else "")


def score(x) -> str:
    return f"{x.runs:,}" + ("" if x.all_out else f"/{x.wkts}")


@check("a match's scorecard", "matches", "")
def card(look, got):
    m = look.t.by_id.get(str(got.get("id")))
    if m is None or m.right:
        return
    look.eq("the day and the sides", (got["date"], got["home"], got["away"]), (f"{m.date:%Y-%m-%d}", m.home, m.away))
    if m.no_ball():
        return
    cards = got["match"]["cards"]
    look.eq("innings", [c["team"] for c in cards], [x.team for x in m.card])
    for c, x in zip(cards, m.card):
        who = f"innings {x.no} "
        look.eq(who + "total", (c["runs"], c["wickets"], c["balls"], c["all_out"]), (x.runs, x.wkts, x.balls, x.all_out))
        look.eq(who + "as said", c["total_text"].split(" ")[0].rstrip("d"), score(x))
        if x.extras is not None:
            look.eq(who + "extras", c["extras"], x.extras)
            look.eq(who + "extras said", int(re.search(r"\d+", c["extras_text"])[0]), x.extras)
            parts = sum(int(n) for n in re.findall(r"(?:w|nb|b|lb|p) (\d+)", c["extras_text"].split("(", 1)[1])) if "(" in c["extras_text"] else x.extras
            look.eq(who + "extras add up", parts, x.extras)
        look.eq(who + "batters", [(b["player"], b["did_bat"], b["runs"], b["balls"], b["fours"], b["sixes"], b["out"]) for b in c["bat"]],
                [(b.player, b.batted, b.runs, b.balls, b.fours, b.sixes, b.out) for b in x.bat])
        look.eq(who + "bowlers", [(w["player"], w["balls"], w["runs"], w["wickets"]) for w in c["bowl"]], [(w.player, w.balls, w.runs, w.wkts) for w in x.bowl])
        look.eq(who + "falls", [(f["wicket"], f["score"]) for f in c["fow"]], x.falls)
        n = Counter(way(b) or "other" for b in x.bat if b.batted and b.out)
        look.eq(who + "how they fell", {k: v for k, v in c["how_fell"].items() if v}, dict(n))
        if not c.get("counted_in_balls"):
            look.eq(who + "overs", c["overs"], overs(x.balls))
    st = {}
    for s in got["match"]["stands"]:
        st.setdefault(s["innings_no"], []).append(s)
    for x in m.inns:
        fall = [s for _, s in x.falls]
        rows = st.get(x.no, [])
        if not rows:
            continue
        at = [0, *fall]
        look.eq(f"innings {x.no} stands", [(s["wicket"], s["start"], s["end"], s["runs"], s["unbroken"]) for s in rows if not s["unbroken"]], [(k + 1, at[k], v, v - at[k], False) for k, v in enumerate(fall)])
        last = [s for s in rows if s["unbroken"]]
        if last:
            look.eq(f"innings {x.no} the last stand", (last[0]["start"], last[0]["end"]), (at[-1], x.runs))
    top = sorted(((b.runs, not b.out, b.player) for x in m.listed for b in x.bat if b.batted), reverse=True)
    if got.get("top_scores"):
        look.eq("the top scores", [int(r["score"].rstrip("*")) for r in got["top_scores"]], sorted((int(r["score"].rstrip("*")) for r in got["top_scores"]), reverse=True))
        look.eq("the top score", int(got["top_scores"][0]["score"].rstrip("*")), top[0][0])
        for r in got["top_scores"]:
            look.eq(f"top score {r['player']}", any(b.player == r["player"] and f"{b.runs}{'' if b.out else '*'}" == r["score"] and b.balls == r["balls"] for x in m.listed for b in x.bat), True)
    for r in got.get("best_bowling") or []:
        a, b = map(int, r["figures"].split("/"))
        look.eq(f"best bowling {r['player']}", any(w.player == r["player"] and (w.wkts, w.runs) == (a, b) for x in m.inns for w in x.bowl) or
                sum(w.wkts for x in m.inns for w in x.bowl if w.player == r["player"]) == a, True)


@check("1 the tug of war and its chapters", "matches", "")
def chapters(look, got):
    m = look.t.by_id.get(str(got.get("id")))
    w = got.get("win")
    if m is None or m.right or not w or not w.get("points"):
        return
    p = w["points"]
    for q in p:
        look.eq(f"{q['label']} adds up to 100", abs(q["W"] + q["D"] + q["L"] - 100) < 0.05, True)
    if m.how == "win":
        look.eq("at the end the winner has won", p[-1]["W" if m.winner == w["team1"] else "L"] >= 99.9, True)
    c = w["chapters"]
    if not c:
        return
    look.eq("the chapters follow each other", [x["a"] for x in c], [0] + [x["b"] for x in c[:-1]])
    look.eq("the last chapter is the end", c[-1]["b"], len(p) - 1)
    for x in c:
        look.eq(f"{x['title']} before", x["before"], p[x["a"]]["v"], 0.051)
        look.eq(f"{x['title']} after", x["after"], p[x["b"]]["v"], 0.051)
        gone = p[x["b"]]["v"] - p[x["a"]]["v"]
        look.eq(f"{x['title']} whose", x["side"], 1 if gone > 0.5 else 2 if gone < -0.5 else 0) if abs(abs(gone) - 0.5) > 0.06 else None
        i = m.card[x["no"] - 1]
        look.eq(f"{x['title']} batting", x["batting"], i.team)
        # the numbers in its words: a score or a stand of that innings
        s = re.match(r"(\d+)(?:/(\d+)| all out)", x["words"])
        if s:
            r = int(s[1])
            look.eq(f"{x['title']} the score is one of that innings", r in {i.runs, *(q for _, q in i.falls)}, True)
        for n in re.findall(r"stand of (\d+)|(\d+) for the \w+ wicket", x["words"]):
            v = int(n[0] or n[1])
            f = [0, *(q for _, q in i.falls), i.runs]
            look.eq(f"{x['title']} the stand is one of that innings", v in {b - a for a, b in zip(f, f[1:])}, True)
    swing = max(range(1, len(p)), key=lambda k: abs(p[k]["v"] - p[k - 1]["v"]))
    said = re.search(r"chance (?:went )?from (\d+)% to (\d+)%", w["best"])
    if said:
        a, b = p[swing - 1]["v"], p[swing]["v"]
        g = max(abs(q["v"] - z["v"]) for q, z in zip(p[1:], p))
        look.eq("the biggest swing", abs(abs(int(said[1]) - int(said[2])) - g) <= 1.01 and (abs(int(said[1]) - a) <= .51 or abs(100 - int(said[1]) - a) <= .51 or abs(abs(b - a) - g) < 1), True)


@check("2 and 3 the partnerships and the race", "matches", "")
def race(look, got):
    m = look.t.by_id.get(str(got.get("id")))
    w = got.get("wickets")
    if m is None or m.right or not w or not w.get("innings"):
        return
    for i in w["innings"]:
        x = m.card[i["innings_no"] - 1]
        at = [0, *(s for _, s in x.falls)]
        look.eq(f"innings {x.no}", (i["team"], i["total"].replace("d", "").split(" ")[0]), (x.team, score(x)))
        for s in i["steps"]:
            k = s["wicket"]
            if s["unbroken"]:
                look.eq(f"innings {x.no} last stand", (s["start"], s["score"], s["stand"]), (at[-1], x.runs, x.runs - at[-1]))
            else:
                look.eq(f"innings {x.no} wicket {k}", (s["start"], s["score"], s["stand"]), (at[k - 1], at[k], at[k] - at[k - 1]))
    best = max((s["stand"] for i in w["innings"] for s in i["steps"]), default=None)
    b = re.match(r"([\d,]+)\*? for", w["best"])
    if b and best is not None:
        look.eq("the biggest stand", int(b[1].replace(",", "")), best)
    t = look.t
    if not hasattr(t, "_par"):
        t._par = {}
    for r in w["par"] or []:
        k = (m.section, r["wicket"])
        if k not in t._par:
            t._par[k] = (sum(len(y.falls) >= r["wicket"] for q in t.pick(section=m.section) for y in q.inns),
                         usual_falls([[s for _, s in y.falls] for q in t.pick(section=m.section) for y in q.inns])[r["wicket"]])
        many, v = t._par[k]
        look.eq(f"par at {r['wicket']} how many", r["innings"], many)
        look.eq(f"par at {r['wicket']}", r["par"], v, 0.51)

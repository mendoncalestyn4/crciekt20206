"""The Season review, every figure unread.py still listed there (30 December), counted again (see charts.py): the season's leaders, its breakouts, its team, the records that fell in it, the slides and
the poster of the season's story, the three short lists of the most valuable."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import check, ordinal, per
from charts_elevens import same
from charts_leaders import lists, number
from charts_season import scope
from charts_stands import stands_of


def day(d, year: bool = True) -> str:
    return f"{d.day} {d:%b %Y}" if year else f"{d.day} {d:%b}"


def star(b) -> str:
    return f"{b.runs}{'' if b.out else '*'}"


def lines_of(ms, team=None):
    """(every innings batted, every spell bowled) in these matches, one side's or everybody's: [(line, match)]."""
    bat = [(b, m) for m in ms if not m.no_ball() for x in m.listed if team in (None, x.team) for b in x.bat if b.batted]
    ball = [(w, m) for m in ms if not m.no_ball() for x in m.inns for w in x.bowl if w.balls and team in (None, w.team)]
    return bat, ball


def grouped(rows) -> dict:
    out = defaultdict(list)
    for x, m in rows:
        out[x.player].append(x)
    return out


@check("Review: the season page", "comps pages", "/api/review")
def season(look, got):
    rv = (got.get("season_review") or {}).get("review")
    if look.path != "/api/review" or not rv:
        return
    t = look.t
    ms = list(t.pick(section=got["section"], season=got["season"]))
    look.eq("matches", rv["matches"], len(ms))
    bat, ball = map(grouped, lines_of(ms))
    rows = (rv.get("leaders") or {}).get("rows") or []
    runs = sorted(((sum(b.runs for b in v), per(sum(b.runs for b in v), sum(b.out for b in v)), p) for p, v in bat.items()), key=lambda x: (-x[0], -(x[1] if x[1] is not None else -1)))
    wkts = sorted(((sum(w.wkts for w in v), per(sum(w.runs for w in v), sum(w.wkts for w in v)), p) for p, v in ball.items() if any(w.wkts for w in v)), key=lambda x: (-x[0], x[1]))
    for word, want in (("Runs", runs), ("Wickets", wkts)):
        mine = [r for r in rows if r[0] == word]
        look.eq(f"the leaders, {word}: how many", len(mine), min(3, len(want)))
        for r, w in zip(mine, want):
            theirs = next(x for x in want if x[2] == r[1])
            look.eq(f"{r[1]}'s {word}", (int(r[2].split(" ")[0].replace(",", "")), theirs[0]), (w[0], w[0]))
            if " at " in r[2]:
                look.text(f"{r[1]}'s average", r[2].split(" at ")[1], theirs[1], 1)
            else:
                look.eq(f"{r[1]}: no average", theirs[1], None)
    for r in rows:
        if r[0].startswith("Breakout"):
            now, was = (float(x.replace("−", "-").replace("+", "")) for x in re.fullmatch(r"([+−]?[\d.]+) runs (?:added|saved) an innings \(was ([+−]?[\d.]+)\)", r[2]).groups())
            look.eq(f"{r[0]}: {r[1]} is better than before", now >= was, True)
    same(look, "the season's eleven", rv.get("xi"), ms)
    final = [m for m in ms if m.stage == "Final"]
    f = rv.get("final")
    look.eq("the final", f and f["id"], final[0].id if len(final) == 1 else None)
    if f:
        look.eq("the final's sides and best player", (set(f["teams"].split(" v ")), f["pom"]), (set(final[0].teams if hasattr(final[0], "teams") else (final[0].home, final[0].away)), final[0].motm or f["pom"]))
    # the records that stood when the season began and fell in it
    earlier = [m for m in t.pick(section=got["section"]) if ms and m.date < min(x.date for x in ms)]
    then, now = lists(earlier), lists(earlier + ms)
    rec = {r[0]: r for r in (rv.get("records") or {}).get("rows") or []}
    for name in ("Highest team totals", "Lowest completed totals", "Highest individual scores", "Best bowling in an innings", "Most sixes in an innings", "Biggest wins by runs"):
        a, b = max((x[0] for x in then.get(name, [])), default=None), max((x[0] for x in now.get(name, [])), default=None)
        if a is None or b is None:
            look.eq(f"{name}: nothing to break", name in rec, False)
        elif name not in rec:
            # (level on the number may be a not-out beside an out: the same score, a better mark)
            look.eq(f"{name}: still stands", b > a, False)
        else:
            r = rec[name]
            look.eq(f"{name}: the new and the old", (number(name, r[2]), number(name, r[4])), (b, a))
            x = [x for x in now[name] if x[0] == b and x[1] == r[1]]
            look.eq(f"{name}: whose and when", r[3] in {day(q[3].date, False) for q in x}, True)
    for c in rv.get("report_cards") or []:
        for x in c["card"]:
            if g := re.fullmatch(r"(\d+)–(\d+)(?:–(\d+))? \((\d+)% of games with a result\)", x["why"]):
                n = Counter(m.side(c["team"]) for m in ms if c["team"] in (m.home, m.away))
                played = n["W"] + n["L"] + n["D"]
                look.eq(f"{c['team']}'s card: won and lost", (int(g[1]), abs(int(g[4]) - 100 * n["W"] / played) <= 0.5 + 1e-9), (n["W"], True))
                last = n["L"]
                look.eq(f"{c['team']}'s card: the defeats", last in {int(q) for q in g.groups()[1:3] if q}, True)


@check("Review: the slides and the poster", "comps pages", "/api/review")
def slides(look, got):
    w = (got.get("wrapped") or {}).get("wrapped")
    if look.path != "/api/review" or not w or w.get("none") or w.get("view") or len(w["ticked"]) != 1:
        return
    ms, team = scope(look.t, w), w["team"]
    bat, ball = lines_of(ms, team)
    s, c = {x["key"]: x for x in w["slides"]}, {x["key"]: x for x in w["poster"]["cards"]}
    n = Counter(m.side(team) for m in ms)
    said = [f"won {n['W']}", f"lost {n['L']}"] + [f"{word} {n[k]}" for k, word in (("D", "drew"), ("T", "tied"), ("N", "no result")) if n[k]]
    look.eq("the record in words", s["record"]["lines"][0].lower().replace("drawn", "drew"), ", ".join(said))
    dec = n["W"] + n["L"] + n["D"]                 # (a tie is neither won nor lost: stats.win_pct)
    if dec:
        look.eq("the win rate", s["record"]["lines"][1], f"Win rate {round(100 * n['W'] / dec)}%") if abs(100 * n["W"] / dec % 1 - 0.5) > 1e-9 else None
        look.eq("the poster's win rate", w["poster"]["record"]["win_pct"], 100 * n["W"] / dec, by=0.5001)
    if "runs" in s:
        v = grouped(bat)[s["runs"]["head"]]
        r, out, best = sum(b.runs for b in v), sum(b.out for b in v), max(v, key=lambda b: (b.runs, not b.out))
        a = re.search(r"average ([\d.,]+)", s["runs"]["lines"][0])
        look.text("the top scorer's average", a[1] if a else "–", per(r, out), 1)
        look.eq("the top scorer's best", s["runs"]["lines"][1].split(": ")[1].rstrip("*"), str(best.runs))
        look.eq("the poster's top scorer", (c["runs"]["big"].replace(",", ""), c["runs"]["who"]), (str(r), s["runs"]["head"]))
        if g := re.fullmatch(r"at ([\d.,]+), best (\d+)\*?", c["runs"]["sub"]):
            look.text("the poster: average", g[1], per(r, out), 1)
            look.eq("the poster: best", int(g[2]), best.runs)
    if "wickets" in s:
        v = grouped(ball)[s["wickets"]["head"]]
        k, r, b = sum(z.wkts for z in v), sum(z.runs for z in v), sum(z.balls for z in v)
        g = re.fullmatch(r"Average ([\d.,]+)(?: · economy ([\d.]+))?", s["wickets"]["lines"][0])
        look.text("the top wicket-taker's average", g[1], per(r, k), 1)
        if g[2]:
            look.text("the top wicket-taker's economy", g[2], per(r, b, 6), 2)
        look.eq("the poster's top wicket-taker", (int(c["wickets"]["big"]), c["wickets"]["who"]), (k, s["wickets"]["head"]))
    if "score" in s:
        top = max(bat, key=lambda x: (x[0].runs, not x[0].out, -x[0].balls))
        x = s["score"]
        look.eq("the highest score", (x["big"], x["lines"][0].split(" · ")[0]), (star(top[0]), f"off {top[0].balls} ball{'s' if top[0].balls != 1 else ''}"))
        look.eq("the highest score: where", x["lines"][1] in {f"v {m.other(team)} · {day(m.date)}" for b, m in bat if (b.runs, b.out, b.balls) == (top[0].runs, top[0].out, top[0].balls)}, True)
        look.eq("the poster's highest score", (c["score"]["big"], c["score"]["who"]), (x["big"], x["head"]))
    if "bowling" in s:
        top = min(ball, key=lambda x: (-x[0].wkts, x[0].runs, x[0].balls))
        x = s["bowling"]
        look.eq("the best bowling", x["big"], f"{top[0].wkts}/{top[0].runs}")
        look.eq("the best bowling: whose, where", (x["head"], x["lines"][0]) in {(z.player, f"v {m.other(team)} · {day(m.date)}") for z, m in ball if (z.wkts, z.runs) == (top[0].wkts, top[0].runs)}, True)
        look.eq("the poster's best bowling", (c["bowling"]["big"], c["bowling"]["who"]), (x["big"], x["head"]))
    if "stand" in s:
        x = s["stand"]
        falls = [((r, k, open_), m) for m in ms if not m.no_ball() for i in m.inns if i.team == team for k, r, open_ in stands_of(i)]
        most = max(r for (r, *_), _ in falls)
        g = re.fullmatch(r"for the (\w+) wicket(?: · unbroken)?", x["lines"][0])
        look.eq("the biggest stand", (int(x["big"].rstrip("*")), x["big"].endswith("*")), (most, x["lines"][0].endswith("unbroken")))
        look.eq("the biggest stand: which wicket, where", any(r == most and ordinal(k) == g[1] and open_ == x["big"].endswith("*") and x["lines"][1] == f"v {m.other(team)} · {day(m.date)}" for (r, k, open_), m in falls), True)
    if "streak" in s:
        best, run = [], []
        for m in ms:
            run = run + [m] if m.side(team) == "W" else [] if m.side(team) != "N" else run
            best = run if len(run) > len(best) else best
        look.eq("the longest winning run", (int(s["streak"]["big"]), s["streak"]["lines"][0]),
                (len(best), f"{day(best[0].date)} to {day(best[-1].date)}" if len(best) > 1 else f"No two wins in a row yet · {day(best[0].date)}"))
    if "win" in s:
        x, by_runs = s["win"], [m for m in ms if m.side(team) == "W" and m.how == "win" and m.by == "runs" and not m.innings_win and not m.tiebreak]
        if g := re.search(r" won by ([\d,]+) runs?$", x["lines"][0]):
            look.eq("the biggest win", int(g[1].replace(",", "")), max(m.margin for m in by_runs))


@check("Review: the three short lists of the most valuable", "comps pages", "/api/review")
def three(look, got):
    v = (got.get("mvp") or {}).get("mvp")
    if look.path != "/api/review" or not v or v.get("none"):
        return
    board = {(r["player"], r["team"]): r for r in v["board"]["rows"]}
    ms = list(look.t.pick(section=got["section"], season=got["season"]))
    for k, rows in ((k, v["three"][k]) for k in ("bat", "ball", "both")):
        for r in rows:
            named = sum(any(r["player"] == b.player for b in x.bat) if x.team == r["team"] else any(r["player"] == w.player for w in x.bowl) and not any(r["player"] == b.player for y in m.inns if y.team == r["team"] for b in y.bat)
                        for m in ms if r["team"] in (m.home, m.away) for x in m.inns[:2])
            look.eq(f"{k}: {r['player']}: bat and ball make the points", abs(r["batting"] + r["bowling"] - r["points"]) <= 1, True)
            look.eq(f"{k}: {r['player']}: a match", abs(r["per"] - r["points"] / r["matches"]) <= 0.5 + 0.5 / r["matches"] + 1e-9, True)
            look.eq(f"{k}: {r['player']}: no more matches than they were named in", r["matches"] >= min(1, named), True)
            if (r["player"], r["team"]) in board:
                b = board[r["player"], r["team"]]
                look.eq(f"{k}: {r['player']} as on the board", (r["matches"], r["batting"], r["bowling"], r["points"], r["per"]), (b["matches"], b["batting"], b["bowling"], b["points"], b["per"]))



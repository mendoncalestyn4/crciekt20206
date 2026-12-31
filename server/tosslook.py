"""The toss, and who they beat (the owner's picks of 30 December, design/chart-ideas/README.md): win the toss, bat or bowl (80A) and giants, equals and small fry (79C) under Insights, Score to aim
for; you and the usual side (80D) in Analytics, Bat or bowl first; did they do what they should (79B) under Rankings, Team ratings."""

from __future__ import annotations

import re

from ccstats import teamplay as TP
from ccstats import together as TG
from ccstats import winprob as WP
from ccstats.stats import CLEARLY, FEW_WAYS, SLIGHT, a_an, better_way, counted, luck_size, plain, poss

from . import styleguide as SG

NEAR = 60             # a side rated above them is stronger; level with them or up to this far below, about as good; further below, weaker
GAP = 10              # points between winning batting first and batting second before one of them is the better


def how(r: dict) -> str:
    """How a match ended, from the side it's about: "won by 23 runs", "lost by 8 wickets", "drawn"; `r`: a line of styleguide.results."""
    by = re.search(r" won (.*)$", r["result"])
    if r["outcome"] in "WL" and by:
        return f"{'won' if r['outcome'] == 'W' else 'lost'} {by[1]}"
    if r["outcome"] == "T":
        return "tied" + ({"W": ", won the super over", "L": ", lost the super over"}.get(r["counts"], "") if "super over" in r["result"] else "")
    return {"W": "won", "L": "lost", "D": "drawn"}.get(r["outcome"], "no result")


def record(won: int, lost: int, drawn: int, multi: bool) -> str:
    return f"{won}–{drawn}–{lost}" if multi or drawn else f"{won}–{lost}"


def verdict(first: tuple, second: tuple, multi: bool) -> dict:
    """What to do at the toss, from a side's own (won, of) batting first and batting second, and how far to trust it."""
    (a, n), (b, k) = first, second
    if not n or not k:
        return dict(do="Too few to say", way="", line="", sure=f"no match {'batting first' if not n else 'batting second' if multi else 'chasing'} yet")
    p, q = a / n * 100, b / k * 100
    line = f"{p:.0f}% batting first, {q:.0f}% {'batting second' if multi else 'chasing'}"
    if abs(p - q) < GAP:
        return dict(do="Either", way="", line=line, sure=f"less than {GAP} points apart")
    size = luck_size(a, n, b, k) if min(n, k) >= FEW_WAYS else 0          # (in luck's own size: twice it is a clear difference; under five of either never more than a lean)
    return dict(do="Bat first" if p > q else "Bowl first", way="first" if p > q else "second", line=line,
                sure=("a clear difference" if size >= CLEARLY else "a slight edge" if size >= SLIGHT else "only a lean") + f": {counted(n + k, 'match', 'matches')}")


def _sides(career, ids, team: str) -> tuple:
    """(a side's own record batting first and batting second, everybody's, multi-day or not)."""
    g = TP.games(career, ids)
    t = g[g.team == team]
    return (TP.record(t[t.batted_first]), TP.record(t[t.batted_second])), (TP.record(g[g.batted_first]), TP.record(g[g.batted_second])), TP.is_multi(g)


# --------------------------------------------------------------------------- 80A · win the toss: bat or bowl?
def rings(career, sec: str, team: str, ids, bf: dict) -> dict:
    """`bf`: styleguide.bat_first (the record each way and the totals that decided them)."""
    own, usual, multi = _sides(career, ids, team)
    second = "Batting second" if multi else "Chasing"
    rs = [r for r in SG.results(career, team, ids) if r["outcome"] != "NR" and r["ours"] + r["theirs"]]
    halves = []
    for k, name, mine in (("first", "Batting first", True), ("second", second, False)):
        rows = []
        for r in rs:
            if bool(r["batted_first"]) != mine:
                continue
            x = (r["ours"] if mine else r["theirs"])
            made = x[0]["runs"] if x else None
            chase = not mine and not multi and not r["rain"] and made is not None
            rows.append(dict(id=r["id"], date=r["date"], opp=r["opp"], o=r["outcome"], how=how(r), total=None if made is None else made + 1 if chase else made,
                             word="made" if mine else "needed" if chase else "set, then rain" if r["rain"] else "faced"))
        me, all_ = own[0 if mine else 1], usual[0 if mine else 1]
        fact = lambda label, b: dict(label=label, score=b["score"], opp=b["opp"], date=b["date"]) if b else None          # noqa: E731
        facts = ([fact("Lowest total defended", bf.get("lowest_defended")), fact("Highest total they lost with", bf.get("highest_lost"))] if mine else
                 [fact("Highest total chased down", bf.get("highest_chased")), fact("Lowest total they failed to chase", bf.get("lowest_missed"))])
        halves.append(dict(key=k, name=name, pct=None if not me["decided"] else round(me["win_pct"], 6), usual=None if not all_["decided"] else round(all_["win_pct"], 6),
                           record=record(me["won"], me["lost"], me["drawn"], multi), n=me["decided"], rows=rows, facts=[f for f in facts if f]))
    a, b = halves
    v = verdict((own[0]["won"], own[0]["decided"]), (own[1]["won"], own[1]["decided"]), multi)
    word = second.lower()
    if not v["way"]:
        tell = f"Either: {v['line']}, {v['sure']}." if v["line"] else f"Too few to say: {v['sure']}."
    else:
        few = v["sure"].startswith("only")
        x, y = (a, b) if v["way"] == "first" else (b, a)
        tell = f"{v['do']}{', if anything' if few else ''}: {x['pct']:.0f}% against {y['pct']:.0f}%." + (
            (f" But that's {counted(a['n'], 'match', 'matches')} and {b['n']}, too few to be sure." if a["n"] != b["n"] and a["n"] > 1 else f" But that's only {a['n'] + b['n']} matches, too few to be sure.") if few else f" That's {v['sure'].split(':')[0]} over {counted(a['n'] + b['n'], 'match', 'matches')}.")
    if a["usual"] is not None and b["usual"] is not None:
        u, w = round(a["usual"]), round(b["usual"])
        tell += f" The usual side does {'as well either way' if u == w else ('better ' + ('batting first' if u > w else word) + f' ({max(u, w)}%)')}."
    return dict(halves=halves, avg=bf.get("avg_set"), multi=multi, who=team, tell=tell, **SG.lines(
        f"{poss(team)} record batting first and {word} in {sec}, each match with the total that mattered, the latest first. The ring is how often they win; the white mark on it is the usual side here.",
        better_way([("batting first", own[0]["won"], own[0]["decided"]), (word, own[1]["won"], own[1]["decided"])]),
        "Whether to set a total or chase one at the toss, and the totals that have been enough. Games cut short by rain are left out of the four totals underneath.", best_label="Better at"))


# --------------------------------------------------------------------------- 80D · you and the usual side
def beside_usual(career, ids, team: str, teams: list[str], where: str) -> dict | None:
    """How often a side wins batting first and batting second, beside the usual side of the same competitions (each as many times as this one has played there)."""
    parts = [(s, *_sides(career, own, team)) for s, own in TG.apart(career, ids)]
    parts = [p for p in parts if p[1][0]["decided"] + p[1][1]["decided"]]
    if not parts:
        return None
    several, multi = len(parts) > 1, any(p[3] for p in parts)
    second = "batting second" if multi or several else "chasing"
    out = []
    for i, name in enumerate(("Batting first", second.capitalize())):
        won, n = (sum(p[1][i][k] for p in parts) for k in ("won", "decided"))
        use = [(p[1][i]["decided"] if several else 1, p[2][i]["win_pct"], p[2][i]["decided"]) for p in parts if p[2][i]["decided"]]
        w = sum(x[0] for x in use)
        out.append(dict(name=name, won=won, of=n, pct=None if not n else round(won / n * 100, 6), usual=None if not w else round(sum(a * b for a, b, _ in use) / w, 6), games=sum(x[2] for x in use)))
    a, b = out
    v = verdict((a["won"], a["of"]), (b["won"], b["of"]), multi or several)
    say, word = [], {1: "better than the usual side", 0: "level with the usual side", -1: "behind the usual side"}
    cmp = [None if x["pct"] is None or x["usual"] is None else (round(x["pct"]) > round(x["usual"])) - (round(x["pct"]) < round(x["usual"])) for x in out]
    if None not in cmp:
        say.append(f"{team} are {word[cmp[0]]} at both." if cmp[0] == cmp[1] else f"{team} are {word[cmp[0]]} batting first and {word[cmp[1]]} {second}.")
    if a["usual"] is not None and b["usual"] is not None:
        u, w = round(a["usual"]), round(b["usual"])
        n = counted(a["games"], "match", "matches")
        say.append(f"Everybody together does as well either way ({n})." if u == w else f"Everybody together does better {'batting first' if u > w else second}: {max(u, w)}% against {min(u, w)}%, over {n}.")
    return dict(team=team, teams=teams, halves=out, verdict=v, tell=" ".join(say), **SG.lines(
        f"How often {team} win batting first and {second} in {where}, beside everybody" + (" (each competition's own usual, as often as they've played in it)." if several else " there."),
        f"{v['do']} ({v['sure']})", "What to do at the toss: their own record first, and what works for the usual side beside it.", best_label="If they win the toss"))


# --------------------------------------------------------------------------- 79C · giants, equals and small fry
def groups(career, sec: str, team: str, ids) -> dict | None:
    rs = {r["id"]: r for r in SG.results(career, team, ids)}
    rows = SG.strength(career, team, SG.in_played_order(career, list(rs.values())))
    if not rows:
        return None
    multi = any(r["outcome"] == "D" for r in rows)
    out = []
    for key, name, says, ok in (("strong", "Stronger", "rated above them", lambda g: g > 0), ("even", "About as good", f"level, or up to {NEAR} below", lambda g: -NEAR <= g <= 0), ("weak", "Weaker", f"more than {NEAR} below", lambda g: g < -NEAR)):
        own = [r for r in reversed(rows) if ok(r["gap"])]
        w, lost, d = (sum(r["outcome"] == o for r in own) for o in "WLD")
        out.append(dict(key=key, name=name, says=says, won=w, lost=lost, drawn=d, n=len(own), decided=w + lost + d, record=record(w, lost, d, multi) if own else "–",
                        rows=[dict(id=r["id"], date=r["date"], opp=r["opp"], o=r["outcome"], how=re.sub(r"^(won|lost) ", "", how(rs[r["id"]])), gap=r["gap"]) for r in own]))
    s, e, k = out
    said = [f"{x['won']} of {x['decided']} against {w}" for x, w in ((s, "stronger sides"), (e, "sides about as good"), (k, "weaker ones" if s["decided"] or e["decided"] else "weaker sides")) if x["decided"]]
    # (a tie and a match without a result are in no win figure: "won 19 of 39" stood beside 19–1–18, 31 December)
    say = [f"Won {', '.join(said[:-1]) + ' and ' + said[-1] if len(said) > 1 else said[0]}." if said else "No match has had a winner yet.", "" if s["n"] else "They haven't met a stronger side yet."]
    wins, sunk = [r for r in rows if r["outcome"] == "W"], [r for r in rows if r["outcome"] == "L" and r["gap"] < 0]
    if sunk:
        r = min(sunk, key=lambda r: (r["gap"], r["date"]))
        say.append(f"The one that hurts: {r['opp']}, rated {SG.gap_words(r['gap'])}, {SG._day(r['date'])}.")
    top = max(wins, key=lambda r: (r["gap"], r["date"])) if wins else None
    return dict(groups=out, who=team, tell=" ".join(x for x in say if x), **SG.lines(
        f"Every {team} match in {sec} in one of three groups by the other side's rating just before it, against {poss(team)} own. The latest first.",
        f"v {top['opp']}, rated {SG.gap_words(top['gap'])}, {SG._day(top['date'])}" if top else "No wins yet.",
        "Whether they beat the strong sides or only the weak ones, and their best win by the ratings.", best_label="Best win", best_id=top["id"] if top else None))


# --------------------------------------------------------------------------- 79B · did they do what they should?
FAVOURITE = 15          # points of win chance between the two sides before one is the favourite


def should(career, sec: str, team: str) -> dict | None:
    """Every match of a side with the chance it had before it (winprob.chances_before: the ratings, the form, the meetings and the ground, as the site would have said it that day)."""
    d = WP.chances_before(career, team)
    d = d[d.section == sec]
    if d.empty:
        return None
    rs = {r["id"]: r for r in SG.results(career, team, d.match_id)}
    multi, rows = bool((d.draw > 0).any() or (d.outcome == "D").any()), []
    for r in SG.in_played_order(career, [dict(id=x.match_id, date=x.date, win=float(x.win), draw=float(x.draw), lose=float(x.lose)) for x in d.itertuples()])[::-1]:
        x = rs[r["id"]]
        a, b = round(r["win"]), round(r["lose"])
        rows.append(dict(id=r["id"], date=x["date"], opp=x["opp"], o=x["outcome"], win=round(r["win"], 6), draw=round(r["draw"], 6), text=f"{r['win']:.0f}%", how=re.sub(r"^(won|lost) ", "", how(x)),
                         # (a real favourite only: 52% to 47% is nobody's let-down, 31 December)
                         tag="a let-down" if a - b >= FAVOURITE and x["outcome"] == "L" else "a good one" if b - a >= FAVOURITE and x["outcome"] == "W" else ""))
    due, won = sum(float(x) for x in d.win) / 100, sum(r["o"] == "W" for r in rows)
    down, up = sum(r["tag"] == "a let-down" for r in rows), sum(r["tag"] == "a good one" for r in rows)
    n = len(rows)
    tell = f"They should have won about {plain(due, 1)} of these {n} and won {won}." if n > 1 else f"They had {a_an(rows[0]['text'])} {rows[0]['text']} chance and {'won' if won else 'did not win'}."
    if n > 1:
        parts = [x for x in (f"lost {down} they were favourites for" if down else "", (f"won {up} they weren't" if down else f"won {up} they weren't favourites for") if up else "") if x]
        tell += f" They {' and '.join(parts)}." if parts else " Every match went the way it should." if not any(r["o"] in "DT" for r in rows) else ""
    best = next(iter(sorted((r for r in rows if r["o"] == "W"), key=lambda r: (r["win"], r["date"]))), None)
    return dict(rows=rows, who=team, multi=multi, due=plain(due, 1), won=won, tell=tell, **SG.lines(
        f"How likely {team} were to win each match in {sec} before it was played, and what happened. The latest first" + ("; the grey piece is the chance of a draw." if multi else "."),
        f"{best['text']} v {best['opp']}, {SG._day(best['date'])}" if best else "No wins yet.",
        "Whether they win what they should, and which results nobody saw coming. The chance goes by the ratings, the form, the meetings and the ground, as they stood that day.", best_label="The least likely win", best_id=best["id"] if best else None))

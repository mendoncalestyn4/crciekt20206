"""The rankings' picked charts (the owner's picks of 30 December, design/chart-ideas/README.md): the board with everyone's best ever (59B), your players among the
best (59D, My team), the race for number one (67A), a card for each player followed (67B), who sat on top and for how long (67C), the strength board (68A), your
chance against each side (68C, A side up close), best ever and where they are today (73B) and the three highest ever (73D). The ratings are ranking.py's and
rankings.py's own; here they are only laid out and said."""

from __future__ import annotations

import pandas as pd

from ccstats import ranking as RK
from ccstats import rankings as R
from ccstats import whatfor
from ccstats.stats import counted, ordinal, poss

from . import styleguide as SG

COLUMNS = 26           # match days drawn on the race (of more, evenly spread, the first and the last among them)
LANES = 8              # places with a lane of their own; everybody below shares one
STEPS = 60             # points of a card's own line
GAMES = 40             # games of a side's road on the strength board
ONES = {"batting": "batter", "bowling": "bowler", "all-round": "all-rounder"}
day = lambda d: f"{pd.Timestamp(d).day} {pd.Timestamp(d):%b %Y}"   # noqa: E731


def _spread(n: int, most: int) -> list[int]:
    """`most` of the places 0 to n-1, evenly spread, both ends among them."""
    return list(range(n)) if n <= most else sorted({round(i * (n - 1) / (most - 1)) for i in range(most)})


# --------------------------------------------------------------------------- the ranking now, and since the match day before
def standing(career, ticked: list[str], what: str) -> pd.DataFrame:
    """The ranking of these competitions together now, in order: player, team, rating, rank, peak, peak_date, moved (places since before the last match day; None when they weren't on
    the list then), new."""
    if len(ticked) == 1:
        t = RK.board(career, ticked[0], what)["table"]
        return t[["player", "team", "rating", "rank", "peak", "peak_date", "moved", "new"]] if t is not None and len(t) else pd.DataFrame()
    t = RK.combined(career, ticked, what)
    if t.empty:
        return t
    h = RK.run_together(career, ticked, what, tuple(t.player))
    top = h["peaks"].set_index("player")
    days = h["days"]
    before = {p: next((k for d, _, k in x if d == days[-2]), None) for p, x in h["lines"].items()} if len(days) > 1 else {}
    was = {p: before.get(p) for p in t.player}
    return t.assign(peak=t.player.map(top.rating), peak_date=t.player.map(top.date), moved=[None if was[p] is None else was[p] - r for p, r in zip(t.player, t["rank"])], new=[was[p] is None for p in t.player])


def _row(r, mine: set) -> dict:
    moved = "new" if r.new else "–" if r.moved is None or r.moved != r.moved or not r.moved else f"▲{int(r.moved)}" if r.moved > 0 else f"▼{int(-r.moved)}"
    fall = round(float(r.peak), 2) - round(float(r.rating), 2)
    return dict(rank=int(r.rank), player=r.player, team=r.team, value=round(float(r.rating), 2), text=f"{r.rating:.2f}", move=moved, peak=round(float(r.peak), 2), peak_text=f"{r.peak:.2f}",
                when=day(r.peak_date), at_best=fall < 0.005, mine=r.team in mine)


def top_board(career, ticked: list[str], what: str, where: str, mine: list[str], latest: str = "") -> dict | None:
    """59B: a row for each of the first ten, how far they moved, their mark, and a line at the best mark they ever had."""
    t = standing(career, ticked, what)
    if t.empty:
        return None
    rows = [_row(r, set(mine)) for r in t.head(10).itertuples()]
    one, many = ONES[what], ONES[what] + "s"
    best = [r["player"] for r in rows if r["at_best"]]
    fall = max(rows, key=lambda r: r["peak"] - r["value"])
    tell = (f"{SG.listed(best)} {'is' if len(best) == 1 else 'are'} as good as they've ever been." if 0 < len(best) <= 3 else f"{len(best)} of the {len(rows)} are as good as they've ever been." if best else
            "Nobody here is at their best today.")
    if fall["peak"] - fall["value"] >= 0.3:
        tell += f" {fall['player']} has slipped the furthest: {fall['peak_text']} on {fall['when']}, {fall['text']} now."
    return dict(rows=rows, tell=tell, **SG.lines(
        f"The {'best ' + one if len(rows) == 1 else f'{len(rows)} best {many}'} in {where} now{f', as of {latest}' if latest else ''}, on the marks out of 10: the arrow is how many places they moved since before the last match day, the line on each bar the best mark they ever had.",
        SG.best_line(zip(t.player, t.rating), fmt=lambda v: f"{v:.2f}"), "Who is playing best right now (recent series count most, so it moves with form), who is at their peak and who has slipped."))


# --------------------------------------------------------------------------- 59D · your players among the best
def ours_among(career, ticked: list[str], team: str, where: str) -> dict | None:
    """The ten best batters and the ten best bowlers with this side's own among them: the ranked ones at their place wherever it is, and the ones not ranked yet where their
    rating so far would put them (one competition: with several each has its own rule for being ranked). A bowler is judged on bowling and a batter on batting: each list has only the players who are
    in a side for it, and the all-rounders."""
    halves, job = [], whatfor.jobs(career, ticked)
    for what, name in (("batting", "Batting"), ("bowling", "Bowling")):
        t = standing(career, ticked, what)
        its = lambda df, no="bowl" if what == "batting" else "bat": df[[job.get(p, "both") != no for p in df.player]]   # noqa: E731
        place = t
        t = its(t) if len(t) else t
        rows = [_row(r, {team}) for r in t.head(10).itertuples()] if len(t) else []
        below = [_row(r, {team}) for r in t.iloc[10:].itertuples() if r.team == team][:3] if len(t) else []
        near = []
        if len(ticked) == 1:
            n = RK.board(career, ticked[0], what)["near"]
            n = its(n) if len(n) else n
            for r in n[n.team == team].sort_values("rating", ascending=False, kind="stable").head(4).itertuples() if len(n) else ():
                at = 1 + int((place.rating.round(9) > round(r.rating, 9)).sum()) if len(place) else 1
                near.append(dict(player=r.player, team=team, value=round(float(r.rating), 2), text=f"{r.rating:.2f}", would=at, needs=r.needs, mine=True))
        if rows or near:
            both = sorted(rows + below + near, key=lambda r: (-r["value"], "would" not in r, r.get("rank", 0), r["player"]))
            halves.append(dict(what=what, name=name, rows=both, ranked=[r["player"] for r in rows + below if r["mine"]], near=[r["player"] for r in near]))
    if not halves:
        return None
    say = []
    for h in halves:
        r = next((x for x in h["rows"] if x["mine"] and "rank" in x), None)
        one = "batter" if h["what"] == "batting" else "bowler"
        if r:
            many = sum(x["mine"] for x in [x for x in h["rows"] if "rank" in x][:10])
            say.append(f"{r['player']} is the {'best' if r['rank'] == 1 else ordinal(r['rank']) + ' best'} {one}" + (f", one of {many} {team} {one}s in these ten" if many > 1 else ""))
        else:
            x = next((x for x in h["rows"] if x["mine"]), None)
            say.append(f"no {team} {one} is ranked yet" + (f", but {x['player']} would come in {ordinal(x['would'])}" if x else ""))
    tell = ". ".join(x[:1].upper() + x[1:] for x in say) + "."
    tops = [next((x for x in h["rows"] if x["mine"] and "rank" in x), None) for h in halves]
    return dict(halves=halves, tell=tell, **SG.lines(
        f"The best batters and the best bowlers in {where} on the marks out of 10, with their places in the rankings, {poss(team)} own in gold, also further down. Dashed: not ranked yet, standing where their rating so far would put them, with what they still need.",
        ", ".join(f"{x['player']} ({ordinal(x['rank'])} in {h['name'].lower()})" for x, h in zip(tops, halves) if x), f"How {poss(team)} players measure up to everybody else's.", best_label="Your highest"))


# --------------------------------------------------------------------------- 67A · the race, 67B · a card each
def race(lines: list[dict], days: list[str], teams: dict, reigns: list[dict], what: str, where: str) -> dict:
    """The place each player followed held after the match days (`lines`: [{player, points: [{date, rating, rank}]}]; `days`: every one there has been)."""
    pick = [days[i] for i in _spread(len(days), COLUMNS)]
    out = []
    for x in lines:
        at = {p["date"]: p for p in x["points"]}
        out.append(dict(player=x["player"], team=teams.get(x["player"], ""), ranks=[at[d]["rank"] if d in at else None for d in pick], now=x["points"][-1]["rank"] if x["points"] and x["points"][-1]["date"] == days[-1] else None,
                        rating=f"{x['points'][-1]['rating']:.2f}" if x["points"] and x["points"][-1]["date"] == days[-1] else ""))
    low = max((r for x in out for r in x["ranks"] if r), default=1)
    lanes = low if low <= LANES + 1 else LANES
    top = reigns[-1] if reigns else None
    tell = ""
    if top:
        who, on = SG.listed(top["players"]), f"{top['to']:%Y-%m-%d}" == days[-1]
        changes = len(reigns) - 1
        held: dict[str, int] = {}
        for r in reigns:
            for p in r["players"]:
                held[p] = held.get(p, 0) + r["matches"]
        most = max(held, key=lambda p: (held[p], p))
        tell = f"{who} {'has' if len(top['players']) == 1 else 'have'} been first since {day(top['start'])}." if on and changes else f"{who} {'has' if len(top['players']) == 1 else 'have'} been first all along." if on else f"Nobody is ranked after the latest matches; {who} {'was' if len(top['players']) == 1 else 'were'} the last at the top, until {day(top['to'])}."
        if changes:
            times = "once" if changes == 1 else "twice" if changes == 2 else f"{changes} times"
            tell += f" The top spot has changed hands {times}, and nobody has held it longer in all than {most}: {counted(held[most], 'match')}."
    up = [(next((r for r in x["ranks"] if r), None), x["now"], x["player"]) for x in out]
    up = max((x for x in up if x[0] and x[1]), key=lambda x: x[0] - x[1], default=None)
    return dict(days=pick, of=len(days), lanes=lanes, more=low > lanes, players=out, tell=tell, **SG.lines(
        f"The place each of them held among the {ONES[what]}s of {where} after {'every match day' if len(pick) == len(days) else f'{len(pick)} of the {len(days):,} match days, evenly spread'}, first at the top. A line that rises is a player going up the list; no line, not on it.",
        (f"{up[2]}, from {ordinal(up[0])} to {ordinal(up[1])}" if up and up[0] > up[1] else ""), "Who took the top spot from whom, and who is coming.", best_label="Climbed the most"))


def cards(lines: list[dict], teams: dict, last: str, best: dict, what: str, where: str) -> dict:
    """67B: each player's rating now, how it has moved since they came on the list, and the best it has been (`best`: {player: (rating, day)})."""
    out = []
    for x in lines:
        p = x["points"]
        if not p:
            continue
        v = [q["rating"] for q in p]
        top = next((i for i, q in enumerate(p) if q["date"] == best[x["player"]][1]), 0)          # (the day itself: two days level at two decimals aren't level)
        keep = sorted({*_spread(len(p), STEPS), top})
        on = p[-1]["date"] == last
        out.append(dict(player=x["player"], team=teams.get(x["player"], ""), rank=p[-1]["rank"] if on else None, rating=f"{v[-1]:.2f}", change=round(v[-1] - v[0], 2), since=f"{pd.Timestamp(p[0]['date']):%b %Y}",
                        single=len(p) == 1, last=day(p[-1]["date"]), points=[[p[i]["date"], v[i]] for i in keep], best=f"{v[top]:.2f}", best_at=keep.index(top), best_day=day(p[top]["date"]), best_now=on and v[top] == v[-1]))
    moved = [c for c in out if not c["single"]]
    up, down = max(moved, key=lambda c: c["change"], default=None), min(moved, key=lambda c: c["change"], default=None)
    sign = lambda c: f"+{c['change']:.2f}" if c["change"] > 0 else f"−{-c['change']:.2f}"   # noqa: E731
    tell = [f"{up['player']} has risen the most ({sign(up)})" if up and up["change"] > 0 else "", f"{down['player']} has gone down the most ({sign(down)})" if down and down["change"] < 0 else ""]
    tell = "; ".join(x for x in tell if x)
    return dict(rows=out, tell=tell + "." if tell else "", **SG.lines(
        f"A card for each {ONES[what]} followed in {where}: the rating now, how far it has moved since they came on the list, and its road; the gold dot is the best it has ever been.",
        "; ".join(f"{c['player']}, {c['best']} on {c['best_day']}" for c in sorted(out, key=lambda c: -float(c["best"]))[:1]), "Who is rising and who is past their best.", best_label="The highest any of them has been"))


# --------------------------------------------------------------------------- 67C · who sat on top, and for how long
def thrones(reigns: list[dict], teams: dict, now: dict, what: str, where: str) -> dict | None:
    """Every reign at No. 1 as a block as wide as the matches it lasted, and everybody who has been first with all their reigns together (`now`: {player: place})."""
    if not reigns:
        return None
    total = sum(r["matches"] for r in reigns)
    who: dict[str, dict] = {}
    for r in reigns:
        for p in r["players"]:
            x = who.setdefault(p, dict(player=p, team=teams.get(p, ""), matches=0, reigns=0, now=now.get(p)))
            x["matches"] += r["matches"]
            x["reigns"] += 1
    people = sorted(who.values(), key=lambda x: (-x["matches"], x["player"]))
    rows = [dict(players=r["players"], team=teams.get(r["players"][0], ""), matches=r["matches"], start=f"{r['start']:%Y-%m-%d}", to=f"{r['to']:%Y-%m-%d}") for r in reigns]
    top, last = people[0], reigns[-1]
    holder, held = SG.listed(last["players"]), any(p in now for p in last["players"])
    # ("number one for 1 of the 1 match", a ranking one match old: 30 December)
    tell = (f"{top['player']} was number one for {top['matches']:,} of the {counted(total, 'match')}" if total > 1 else f"{top['player']} was number one after the only match with a ranking") + ("." if top["player"] in last["players"] or not held else f", but {holder} {'has' if len(last['players']) == 1 else 'have'} it now, for the last {last['matches']:,}." if last["matches"] > 1 else f", but {holder} {'has' if len(last['players']) == 1 else 'have'} it now.")
    long = max(reigns, key=lambda r: r["matches"])
    return dict(reigns=rows, people=people, total=total, held=held, tell=tell + ("" if held else f" Nobody is ranked after the latest matches: {holder} {'was' if len(last['players']) == 1 else 'were'} the last."), **SG.lines(
        f"The number one {ONES[what]} of {where} from the first ranking to now: a block for every reign, as wide as the matches it lasted. Below, everybody who has been first and all their reigns together (level at the top: both count).",
        f"{SG.listed(long['players'])}, {counted(long['matches'], 'match')}, {day(long['start'])} to {day(long['to'])}", "Who ruled, for how long, and who took it from them.", best_label="The longest reign"))


# --------------------------------------------------------------------------- 73B · best ever and today, 73D · the podium
def peaks(top: pd.DataFrame, now: dict, what: str, where: str) -> dict | None:
    """The ten highest ratings ever reached, a player once (`top`: player, team, rating, date, the highest first; `now`: {player: rating today})."""
    if top is None or not len(top):
        return None
    ten, one = top.head(10), ONES[what]
    v = ten.rating.round(9)
    rows = [dict(rank=int((v > x).sum()) + 1, player=r.player, team=r.team, value=round(float(r.rating), 2), text=f"{r.rating:.2f}", when=day(r.date), now=None if r.player not in now else round(float(now[r.player]), 2),
                 now_text="" if r.player not in now else f"{now[r.player]:.2f}") for r, x in zip(ten.itertuples(), v)]
    best = [r for r in rows if r["now"] is not None and r["now"] >= r["value"]]
    fell = [r for r in rows if r["now"] is not None and r["now"] < r["value"]]
    gone = [r for r in rows if r["now"] is None]
    far = max(fell, key=lambda r: r["value"] - r["now"], default=None)
    tell = (f"{SG.listed(r['player'] for r in best)} {'is' if len(best) == 1 else 'are'} at their best right now." if 0 < len(best) <= 3 else f"{len(best)} of the {len(rows)} are at their best right now." if best else "Nobody here is at their best today.")
    tell += f" {far['player']} has come down the furthest: {far['text']} then, {far['now_text']} today." if far else ""
    tell += f" {counted(len(gone), 'player')} of these {'is' if len(gone) == 1 else 'are'}n't ranked any more." if gone else ""
    mark = int(rows[min(2, len(rows) - 1)]["value"])
    ever = top[top.rating.round(2) >= mark]
    still = [p for p in ever.player if p in now and round(float(now[p]), 2) >= mark]
    one_of = f"Only {counted(len(ever), one)} {'has' if len(ever) == 1 else 'have'} ever been rated {mark} or more"
    if len(still) == len(ever):
        said = one_of + (", and still is." if len(ever) == 1 else f", and {'both' if len(ever) == 2 else f'all {len(ever)}'} still are.")
    else:
        said = one_of + ("; nobody is today." if not still else f"; {still[0]} is one of them today." if len(still) == 1 else f"; {len(still)} of them are today.")
    first = rows[0]
    return dict(rows=rows, tell=tell, podium=said, **SG.lines(
        f"The best rating each {one} ever had in {where} (the bar, and the day they reached it), with a white mark where they are today.", f"{first['player']}, {first['text']} on {first['when']}",
        "Who reached the greatest heights, not just who is on top today.", best_label="The highest ever"),
        podium_lines=SG.lines(f"The three highest ratings any {one} has had in {where} on the podium, each player once, and the {'one' if len(rows) == 4 else 'ones'} after them." if len(rows) > 3 else f"The highest ratings any {one} has had in {where}, each player once.",
                              f"{first['player']}, {first['text']}", "The best there has ever been here, side by side.", best_label="On top"))


# --------------------------------------------------------------------------- 68A · the strength board
def strength_board(career, sec: str, mine: list[str], picked=()) -> dict | None:
    """Every side's rating, its road game by game, its last five and the highest it has been: the ten strongest, yours and the ones followed first."""
    elo, hist = R.team_elo(career, sec)
    if elo.empty:
        return None
    of = {t: g for t, g in hist.groupby("team", sort=False)}
    m = career.matches.set_index("match_id")
    result = lambda g, t: ["W" if (w := m.winner.get(i)) == t else "D" if not w and m.result_type.get(i) == "draw" else "T" if not w else "L" for i in g.match_id]   # noqa: E731
    own = next((t for t in mine if t in of), None)
    rows = []
    for i, r in enumerate(elo.itertuples(), start=1):
        g = of[r.team]
        road = [R.ELO_START, *g.after.tail(GAMES).tolist()] if len(g) <= GAMES else g.after.tail(GAMES).tolist()
        rows.append(dict(rank=i, team=r.team, elo=round(float(r.elo), 1), peak=round(float(r.peak), 1), at_peak=round(float(r.peak)) == round(float(r.elo)), played=int(r.played), road=[round(float(x), 1) for x in road], last=result(g.tail(5), r.team),
                         ids=[str(x) for x in g.tail(5).match_id], mine=r.team == own, follow=r.team in set(picked)))
    say = []
    a, b = rows[0], rows[1] if len(rows) > 1 else None
    gap = round(a["elo"]) - round(b["elo"]) if b else 0
    say.append(f"{a['team']} lead by {gap} from {b['team']}." if b and gap else f"{a['team']} and {b['team']} are level at the top." if b else "")
    x = next((r for r in rows if r["mine"]), None)
    if x and x["rank"] > 1:
        run = next((k for k, o in enumerate(reversed(x["last"])) if o != "L"), len(x["last"]))
        g = of[own]
        cost = round(float(g.before.iloc[-run])) - round(x["elo"]) if run else 0
        drop = f", and {'the last defeat' if run == 1 else f'defeats in the last {run}'} cost them {cost}" if run and cost > 0 else ""
        say.append(f"{x['team']} are {ordinal(x['rank'])}, {'as high as they have ever been' if x['at_peak'] else 'and were at ' + str(round(x['peak'])) + ' at their best'}{drop}.")
    high = max(rows, key=lambda r: r["peak"])
    lo, hi = min(min(r["road"]) for r in rows), max(max(r["road"]) for r in rows)
    return dict(rows=rows, own=own, low=float(min(lo, R.ELO_START - 1)), high=float(max(hi, R.ELO_START + 1)), games=GAMES, tell=" ".join(y for y in say if y), **SG.lines(
        f"Every side's rating (Elo) in {sec} with the way it got there: the line is the rating after each of its last {GAMES} matches (dashed: 1500, where everybody starts), the lamps its last five results, the newest on the right.",
        f"{high['team']} at {round(high['peak'])} (now {round(high['elo'])})", "Who is strongest, who is on the way up, and who is falling.", best_label="The highest anyone has been"))


# --------------------------------------------------------------------------- 68C · your chance against each of them
def chances(career, ticked: list[str], team: str) -> dict | None:
    """How often this side would beat each of the others on neutral ground, from the ratings alone, competition by competition (a rating never crosses from one to another)."""
    out = []
    for sec in ticked:
        elo, _ = R.team_elo(career, sec)
        if elo.empty or team not in set(elo.team) or len(elo) < 2:
            continue
        scale = R.chance_scale(career, sec)["scale"]
        mine = float(elo.elo[elo.team == team].iloc[0])
        rows = [dict(team=r.team, pct=round(100 * R.win_chance(mine, float(r.elo), scale), 1), elo=round(float(r.elo)), rank=int(i)) for i, r in zip(elo.index, elo.itertuples()) if r.team != team]
        rows.sort(key=lambda r: (r["pct"], r["team"]))
        out.append(dict(section=sec, rows=rows, elo=round(mine), rank=int(elo.index[elo.team == team][0]), of=len(elo), harder=sum(round(r["pct"]) < 50 for r in rows), level=sum(round(r["pct"]) == 50 for r in rows)))
    if not out:
        return None
    say, said = [], lambda r: f"{r['team']} ({r['pct']:.0f}%)"
    for x in out:
        hard = [r for r in x["rows"] if round(r["pct"]) < 50]
        name = f"{x['section']}: " if len(out) > 1 else ""
        n = len(x["rows"]) - len(hard) - x["level"]
        if hard:
            who = SG.listed(said(r) for r in hard[:4]) if len(hard) <= 4 else f"{SG.listed(said(r) for r in hard[:3])} the hardest"
            s = (f"Only {who} would start as favourites against {team}." if len(hard) == 1 else f"{len(hard)} sides would start as favourites against {team}: {who}.") + (f" The other {n} they'd beat more often than not." if n > 1 else "")
        else:
            s = f"{team} would start as favourites against {'every other side' if not x['level'] else counted(n, 'side')}; the hardest is {said(x['rows'][0])}."
        say.append(name + s)
    low = min((r | {"section": x["section"]} for x in out for r in x["rows"]), key=lambda r: r["pct"])
    return dict(sections=out, tell=" ".join(say), **SG.lines(
        f"What the ratings are for: how often {team} would beat each side if they met tomorrow on neutral ground (in Tests and first-class cricket: when there is a winner). Left, the matches they'd expect to lose; right, the ones they'd expect to win.",
        f"{low['team']}{' in ' + low['section'] if len(out) > 1 else ''}, {low['pct']:.0f}%", "Who to fear, who to beat, and how big the difference really is.", best_label="The hardest"))

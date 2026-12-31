"""Insights: a side up close and a player up close, the charts the owner picked for analysis (23 December, design/chart-ideas/README.md). A side: who broke each run
(17B), what happens next (17D), one player or the whole team (19C), the rank season by season (20D), this season against last (21H) and
batting depth's eleven steps (22E). A player (batters and all-rounders): the bowler's plan (23D), every situation in every format (28G) and the wheel of
opponents (29D). The sums are ccstats/upclose.py's and the player page's own (server/playerlook.py)."""

from __future__ import annotations

from collections import Counter
from math import sqrt

import numpy as np
import pandas as pd

from ccstats import analysis as A
from ccstats import seasonal as SN
from ccstats import upclose as UC
from ccstats import whatfor as WF
from ccstats.bygroup import at_matches
from ccstats.stats import between, counted, ordinal, poss, win_pct

from . import bowlerlook as BWL
from . import cuplook as CUPL
from . import deepbat as DBT
from . import oppolook as OPL
from . import playerlook as PLK
from . import ranklook as RL
from . import seasonboards as SB
from . import styleguide as SG
from . import whoteams as WT
from .cache import kept
from .playerpage import year_label
from .teamlook import kind_in
from .teampage import called, ids_of, seasons_of

BADGES = 30              # matches drawn one by one up to this many; of more, a bar
ROWS = 12                # runs listed
SLICES = 40              # wins drawn one by one on the ring


# --------------------------------------------------------------------------- a side
def _m(r: dict) -> dict:
    return dict(id=r["id"], opp=r["opp"], o=r["outcome"], section=r["section"], date=r["date"])


def side(career, ticked: list[str], team: str, season: str, mine: list[str], sched: list | None = None, cup: str = "") -> dict:
    m = career.matches
    here = m[m.section.isin(set(ticked))]
    n = here.home.value_counts().add(here.away.value_counts(), fill_value=0)
    teams = sorted(n.index)
    if team not in set(teams):
        team = next((t for t in mine if t in set(teams)), None) or n.idxmax()
    seasons = seasons_of(career, "|".join(ticked), team)
    if season not in seasons and season != "all":          # the latest with something in it
        season = next((s for s in seasons if len(_played(career, ticked, s, team)) >= 8), seasons[0])
    every = season == "all"
    ids = _played(career, ticked, "" if every else season, team)
    where = called(career, ticked) + ("" if every else f" in {season}")
    rs = [r for r in reversed(SG.results(career, team, ids)) if r["outcome"] != "NR"]                          # (oldest first; a match without a result breaks nothing)
    out: dict = dict(teams=teams, team=team, seasons=seasons, season=season, where=where)
    out["balls"] = SB.balls(career, ticked, team, season, sched)                          # (57A, and 58D below: picked on 30 December)
    out["left"] = SB.easy_hard(career, ticked, team, sched)
    out["chance"] = RL.chances(career, ticked, team)                                      # 68C
    if rs:
        out["chains"] = _chains(rs, team, where, every)
        out["next"] = _next(rs, team, where)
        out["heroes"] = _heroes(rs, team, where)
    out["places"] = _places(career, ticked, team)
    # (every season picked: the latest one that's nearly whole beside the one before)
    full = [len(_played(career, ticked, s, team)) for s in seasons[:3]]
    out["pairs"] = _pairs(career, ticked, team, season if not every else next((s for s, a, b in zip(seasons, full, full[1:]) if a >= 0.7 * b), seasons[0]), seasons, where)
    # (everybody's matches, not only this side's: "the average side" is every side in the competition. Every season picked used to set it beside its own opponents: 25 December)
    out["steps"] = _steps(career, ticked, ids_of(career, ticked, "" if every else season), team, where)
    out["ring"] = OPL.ring(career, OPL.parts_in(career, ids), team, where)                # 66L
    out["given"] = DBT.given(career, ids, team, where)                                    # 71B
    out["night"] = CUPL.night(career, ticked, team, None if every else set(ids), cup)     # 63C
    return SG.clean({k: v for k, v in out.items() if v is not None})


def _played(career, ticked, season: str, team: str) -> list:
    m = career.matches
    ids = set(ids_of(career, ticked, season))
    return list(m.match_id[m.match_id.isin(ids) & ((m.home == team) | (m.away == team))])


WORDS = {"W": ("win", "wins"), "L": ("defeat", "defeats")}


def _chains(rs: list[dict], team: str, where: str, every: bool) -> dict | None:
    o = [r["outcome"] for r in rs]
    got = UC.chains(o)
    if not got:
        return None
    rows = [dict(o=o[a], n=b - a + 1, start=rs[a]["date"], end=rs[b]["date"], matches=[_m(r) for r in rs[a:b + 1]], by=None if b + 1 == len(rs) else dict(_m(rs[b + 1]), headline=rs[b + 1]["headline"], result=rs[b + 1]["result"]))
            for a, b in got]
    many = len(rows)
    best = {k: max((i for i in range(many) if rows[i]["o"] == k), key=lambda i: (rows[i]["n"], i), default=None) for k in ("W", "L")}      # (of two as long, the later)
    shown = f" (the {ROWS} longest of {many})"
    keep = set(range(many)) if many <= ROWS else set(sorted(range(many), key=lambda i: (-rows[i]["n"], -i))[:ROWS])       # the longest, still in the order they came
    for k, i in best.items():                   # (a side that wins twelve in a row now and then has lost two in a row as well: the sentence says it, so it's drawn)
        if i is not None and i not in keep:
            keep.add(i)
            shown = f" (the {ROWS} longest of {many}, and the longest run of {WORDS[k][1]})"
    best = {k: None if i is None else rows[i] for k, i in best.items()}
    rows = [rows[i] for i in sorted(keep)]
    say = [f"The longest run of {WORDS[k][1]} is {r['n']}, " + (f"ended by {r['by']['opp']}" if k == "W" and r["by"] and r["by"]["o"] == "L" else f"ended against {r['by']['opp']}" if r["by"] else "and it's still going") + "." for k, r in best.items() if r]
    top = max(rows, key=lambda r: r["n"])
    return dict(rows=rows, of=many, tell=" ".join(say), **SG.lines(
        f"Every run of two or more wins, or two or more defeats, {team} have had in {where}" + (shown if many > ROWS else "") + ", in order: a link for each match, and the broken one at the end is the match that stopped it, with who did it.",
        f"{top['n']} {WORDS[top['o']][1]} in a row", "What breaks a bad run, and who ends a good one.", best_label="The longest"))


def _next(rs: list[dict], team: str, where: str) -> dict | None:
    o = [r["outcome"] for r in rs]
    f = UC.followed(o)
    if len(f["W"]) + len(f["L"]) < 2:
        return None
    runs = {k: [b - a + 1 for a, b in UC.chains(o, 1) if o[a] == k] for k in ("W", "L")}
    won = {k: sum(o[i] == "W" for i in f[k]) for k in f}
    clear = {k: sum(o[i] != "T" for i in f[k]) for k in f}         # (a tie is neither won nor lost, so it's in no percentage: stats.win_pct)
    sides = []
    for k, title in (("W", "After a win"), ("L", "After a defeat")):
        at = f[k]
        same = sum(o[i] == k for i in at)
        most = 5
        last = [sum(n == j for n in runs[k]) for j in range(1, most)] + [sum(n >= most for n in runs[k])]
        tally = {c: sum(o[i] == c for i in at) for c in ("W", "D", "T", "L")}
        sides.append(dict(o=k, title=title, n=clear[k], tied=len(at) - clear[k], same=same, pct=same / clear[k] * 100 if clear[k] else None, says="won the next one too" if k == "W" else "lost the next one too",
                          matches=[_m(rs[i]) for i in sorted(at, key=lambda i: (o[i] != k, o[i] in ("W", "L"), i))] if len(at) <= BADGES else [], tally=[tally["W"], tally["D"] + tally["T"], tally["L"]], lasted=last))
    a, b = clear["W"], clear["L"]
    p = lambda k, n: won[k] / n * 100 if n else np.nan   # noqa: E731
    k = Counter(o)
    whole = win_pct(k["W"], k["L"], k["D"])
    tell = f"They've won {whole:.0f}% of their {counted(len(o) - k['T'], 'match')}{' (ties left out)' if k['T'] else ''}." if whole == whole else ""
    if a and b:
        q = (won["W"] + won["L"]) / (a + b)
        gap, se = p("W", a) - p("L", b), 100 * sqrt(q * (1 - q) * (1 / a + 1 / b))
        tell = f"After a win they win {p('W', a):.0f}% of the time, after a defeat {p('L', b):.0f}%. " + (
            "Their results come in spells, more than luck would make: good times and bad ones, not only confidence." if gap >= 2 * se and se else "They bounce back, more than luck would make." if gap <= -2 * se and se else
            "The last result doesn't say much about the next one: a difference like that could be luck.")
    return dict(sides=sides, tell=tell, **SG.lines(
        f"The match after every win (left) and after every defeat (right) {team} have had in {where}: the ring is how that next one went, the same result first. Under it, how long the runs lasted.",
        ", ".join([f"won the next {won['W']} of {counted(a, 'time')} after a win" if a else "no game after a win yet", (f"{won['L']} of {b} after a defeat" if a else f"won the next {won['L']} of {counted(b, 'time')} after a defeat") if b else "no game after a defeat yet"]), "Whether they build on a win, and whether one defeat becomes three.", best_label="The next match"))


FEW_WINS = 6


def _heroes(rs: list[dict], team: str, where: str) -> dict | None:
    w = SG.match_winners(rs, team)
    if not w["players"] or w["wins"] < 2:
        return None
    ps = [dict(player=p["player"], n=len(p["matches"]), did=[x["did"] for x in sorted(p["matches"], key=lambda x: x["date"])][-3:]) for p in w["players"]]
    even = UC.shared([p["n"] for p in ps])
    top = ps[0]
    pc = top["n"] / w["wins"] * 100
    n = sum(p["n"] for p in ps)
    level = [p["player"] for p in ps if p["n"] == top["n"]]
    few = w["wins"] < FEW_WINS          # (3 wins, 2 of them by one player: "a lot for one player", with the pointer nearer "the whole team", 30 December)
    tell = (f"{SG.listed(level[:3])}{', and others,' if len(level) > 3 else ''} {'have each' if len(level) > 1 else 'has'} won {top['n']} of the {w['wins']}: too few wins yet to say whether the side leans on one player." if few else
            f"Nobody carries this side: {counted(len(ps), 'player')} have won a match, and the most by one is {top['n']} of {w['wins']} ({pc:.0f}%)." if pc < 25 or len(level) > 3 else
            f"{SG.listed(level)} have each won {top['n']} of the {w['wins']} ({pc:.0f}%); {len(ps)} different players have won one." if len(level) > 1 else
            f"{top['player']} has won {top['n']} of the {w['wins']} ({pc:.0f}%)" + (": a lot for one player." if pc >= 40 else f"; {len(ps)} different players have won one."))
    return dict(players=ps[:10], more=max(0, len(ps) - 10), rest=sum(p["n"] for p in ps[10:]), heroes=len(ps), wins=w["wins"], others=w["others"], each=w["wins"] <= SLICES, even=even, top=pc, tell=tell, **SG.lines(
        f"{poss(team)} {counted(w['wins'], 'win')} in {where}, shared out by who was player of the match" + (f" (in {w['others']} it wasn't one of theirs)" if w["others"] else "") + f". The scale goes from one player winning them all to somebody else every time: {'two of the' if n > 1 else 'the'} wins picked at random had different heroes {counted(even * 100, 'time')} in 100.",
        f"{SG.listed(level[:3])}{', and others' if len(level) > 3 else ''}, {top['n']} {'each ' if len(level) > 1 else ''}of {w['wins']}", "Whether the side leans on one match-winner, or whether anybody can win it for them.", best_label="Won the most"))


def _places(career, ticked: list[str], team: str) -> dict | None:
    cards = [dict(c, kind=kind_in(career, c["section"])) for c in (UC.places(career, s, team) for s in ticked) if c and len(c["rows"]) > 1]
    if not cards:
        return None
    say = []
    for c in cards[:4]:
        first = [r["season"] for r in c["rows"] if r["place"] == 1]
        best = min(r["place"] for r in c["rows"] if r["place"])
        say.append(f"{c['section']}: " + (f"number one after {SG.listed(first)}" if 0 < len(first) <= 5 else f"number one after {counted(len(first), 'season')}, the last {first[-1]}" if first else f"never first, {ordinal(best)} at best") + f", {ordinal(c['place'])} now")
    a = min(cards, key=lambda c: (c["place"], -c["of"]))
    return dict(cards=cards, tell="; ".join(say) + ".", **SG.lines(
        f"{poss(team)} place by rating (Elo) in {'each competition' if len(cards) > 1 else cards[0]['section']}: now, who's next to catch and who's chasing, and at the end of every season, the taller the better. Gold: a season that ended at number one.",
        f"{ordinal(a['place'])} of {a['of']} in {a['section']}", "Whether the side is climbing or slipping, and how far the next one is.", best_label="Highest now"))


def _pairs(career, ticked, team, season, seasons, where) -> dict | None:
    i = seasons.index(season) if season in seasons else 0
    if i + 1 >= len(seasons):
        return None
    before = seasons[i + 1]
    ids = [_played(career, ticked, s, team) for s in (season, before)]
    t = UC.two_seasons(career, ticked, team, *ids)
    if not t["bat"] and not t["bowl"]:
        return None
    parts = []
    for job, word in (("bat", "runs"), ("bowl", "wickets")):
        rows = [dict(r, change=r["now"] - r["before"], new=not r["innings_before"]) for r in t[job]]
        parts.append(dict(what=word, rows=rows))
    # (a step up is doing more each time too: "65 runs to 143" was called the biggest, from 4 innings and then 12, 16 a time and then 12, 30 December)
    better = lambda r: not r["new"] and r["innings"] and r["now"] * r["innings_before"] > r["before"] * r["innings"]          # noqa: E731
    up = [max((r for r in p["rows"] if better(r)), key=lambda r: r["change"], default=None) for p in parts]
    more = any(r["change"] > 0 and not r["new"] for p in parts for r in p["rows"])
    say = [f"{r['player']} took the biggest step up with the {tool}, {counted(r['before'], p['what'][:-1])} to {r['now']:,}" for r, p, tool in zip(up, parts, ("bat", "ball")) if r and r["change"] > 0]
    n = [len(x) for x in ids]
    fair = f" {season} has {counted(n[0], 'match')} and {before} had {n[1]}, so compare what they did, not only how much." if n[0] < 0.7 * n[1] else ""
    top = [p["rows"][0] for p in parts if p["rows"]]
    tell = "; ".join(say) + "." if say else "Those with more than the season before have had more innings for it: nobody is doing more each time." if more else "Nobody has done more than the season before."
    return dict(parts=parts, now=season, before=before, tell=tell[:1].upper() + tell[1:] + fair, **SG.lines(
        f"{poss(team)} leading run-scorers and wicket-takers of {season} in {called(career, ticked)}: the solid bar is {season}, the pale one {before}, and the label how much more or less.",
        "; ".join(f"{r['player']}, {counted(r['now'], p['what'][:-1])} ({r['before']:,} before)" for r, p in zip(top, [p for p in parts if p["rows"]])), "Who has stepped up, and who has gone quiet.", best_label="The most"))


GROUPS = (("Top order", 1, 3), ("Middle order", 4, 7), ("Tail", 8, 11))


def _steps(career, ticked, ids, team, where) -> dict | None:
    m = career.matches[career.matches.match_id.isin(set(ids))]
    parts = [(s, list(m.match_id[m.section == s])) for s in ticked]
    d = UC.steps(career, [p for p in parts if p[1]], team)
    if d.empty or not d.innings.sum() or not d.usual.notna().any():       # (not a run off the bat yet: no share of them to show, "usually nan%" until 25 December)
        return None
    one = d.usual_average.notna().any()
    rows = [dict(position=int(r.position), share=float(r.share), usual=float(r.usual), innings=int(r.innings),
                 says=("–" if not np.isfinite(r.average) else f"avg {r.average:.0f}") if one else ("–" if not np.isfinite(r.index) else f"{r.index:,.0f}% of usual")) for r in d.itertuples()]
    groups = [dict(name=n, start=a, end=b, share=float(d.share[d.position.between(a, b)].sum()), usual=float(d.usual[d.position.between(a, b)].sum())) for n, a, b in GROUPS]
    gap = d.assign(g=d.share - d.usual).sort_values("g", kind="stable")
    hi, lo = gap.iloc[-1], gap.iloc[0]
    tell = f"More than most sides from no. {int(hi.position)} ({hi.share:.0f}% of the runs, usually {hi.usual:.0f}%); less from no. {int(lo.position)} ({lo.share:.0f}%, usually {lo.usual:.0f}%)."
    top = max(groups, key=lambda g: g["share"])
    return dict(rows=rows, groups=groups, tell=tell, **SG.lines(
        f"What each place in {poss(team)} batting order gives in {where}: the column is its share of their runs, the dashed step the average side's. Green is more than most sides get there, red less.",
        f"the {top['name'].lower()}, {top['share']:.0f}% of the runs (the average side {top['usual']:.0f}%)", "Which places carry the batting and which need looking at. Under each: " + ("what that place averages." if one else "its average against the usual one there, in the same formats."), best_label="Most runs from"))


# --------------------------------------------------------------------------- a player
def player(career, ticked: list[str], who: str, mine: list[str]) -> dict:
    """The three batting charts for a batter, the four bowling ones for a bowler, all of them for an all-rounder (each is judged by their own job: the owner's rule of 23 December)."""
    m = career.matches
    ids = ids_of(career, ticked)
    can = WF.who(career, ticked, "bat")
    b = career.batting[career.batting.match_id.isin(set(ids)) & career.batting.did_bat & career.batting.player.isin(can)]
    made = b.groupby("player").agg(runs=("runs", "sum"), n=("runs", "size"), last=("match_id", "last"))
    made = made[made.n >= 5].sort_values(["runs"], ascending=False, kind="stable")
    w = career.bowling[career.bowling.match_id.isin(set(ids)) & (career.bowling.balls > 0) & career.bowling.player.isin(WF.who(career, ticked, "bowl"))]
    got = w.groupby("player").agg(wickets=("wickets", "sum"), runs=("runs", "sum"), n=("runs", "size"))
    got = got[got.n >= 5].sort_values(["wickets", "runs"], ascending=[False, True], kind="stable")
    if made.empty and got.empty:
        return dict(names=[], none="Nobody has batted or bowled five times here yet.")
    bats, bowls = set(made.index), set(got.index)
    names = [*made.index, *[p for p in got.index if p not in bats]]
    asked, why = who, ""
    if who not in bats | bowls:
        why = f"{asked} isn't here: only players with five innings or more batted (for a bowler: bowled) in {called(career, ticked)}." if asked else ""
        team = WT.lookup(career)
        fresh = m.date[m.section.isin(set(ticked))].max() - np.timedelta64(400, "D")
        both = pd.concat([b[["match_id", "player"]], w[["match_id", "player"]]])
        latest = m.date.iloc[at_matches(career, both.match_id)].groupby(both.player.to_numpy()).max()
        here = set(latest.index[latest >= fresh])
        still = [p for p in names if p in here]
        who = next((p for t in mine for p in still if WT.team_of(team, p, ticked) == t), None) or (still or names)[0]
    where = called(career, ticked)
    out = dict(names=names, player=who, where=where, why=why, team=WT.team_of(WT.lookup(career), who, ticked))
    if who in bowls:
        spells, label = A.bowling_spells(career, ids, who), None
        if len(ticked) > 1:
            label = SN.april_of(career, ticked).map(year_label)
            spells = spells.assign(season=spells.match_id.map(label))
        out["bowl"] = BWL.up_close(career, ticked, who, spells, ids, label)
    if who not in bats:
        return SG.clean(out)
    out["plan"] = PLK.plan(career, ticked, who, None)
    rows = [r for r in PLK.situations(career, ticked, who) if any(c["n"] for c in r["cells"])]
    if not rows:                                         # (an opener's innings starts with the innings: there's no score to walk in at)
        out["situations_none"] = f"{who} opens the batting in {where}: the innings starts with them, so there's never a score to walk in at."
    if rows:
        ahead = [(r["section"], c) for r in rows for c in r["cells"] if c["average"] is not None and c["usual"] is not None and c["n"] >= 10]      # (fewer say nothing)
        far = [c["average"] - c["usual"] if abs(c["average"] - c["usual"]) >= max(c["least"] or 0, 0.5) else 0 for _, c in ahead]                  # (0: "as usual" on its board)
        up, down = sum(v > 0 for v in far), sum(v < 0 for v in far)
        n = len(ahead)
        share = "" if not n else (f"Better than others from the same place {'in it' if n == 1 else 'in both' if n == 2 else f'in all {n}'}." if up == n else
                                  f"{'Better' if up else 'Worse'} than others from the same place in {up or down} of the {n}" + (f", worse in {down}" if up and down else "") + "." if up or down else
                                  "About the same as others from the same place.")
        best = max(ahead, key=lambda x: x[1]["average"] - x[1]["usual"], default=None)
        worst = min(ahead, key=lambda x: x[1]["average"] - x[1]["usual"], default=None)
        spot = lambda x: f"{x[1]['name'].lower()} in {x[0]}: {counted(abs(between(x[1]['average'], x[1]['usual'], 1)), 'run')} {'more' if x[1]['average'] >= x[1]['usual'] else 'fewer'} than others"   # noqa: E731 - (the two as they're shown: 17 beside a board's "18 better")
        gone = [s for s in ticked if s not in {r["section"] for r in rows}]
        share += f" Nothing to show in {SG.listed(gone)}: no innings there yet, or they open." if gone else ""
        out["situations"] = dict(rows=rows, tell=share + (f" Furthest ahead when {spot(best)}." if up and n > 1 else ""), **SG.lines(
            f"{poss(who)} average in {where} coming in with the side in trouble (the worst quarter of the scores batters there walk in at), about level, and on top (the best quarter), beside others from the same place.",
            spot(best) if best else "Not enough innings yet.", "Whether they're there when it matters, or make their runs when it's easy." + (f" Weakest when {spot(worst)}." if worst and best is not worst and worst[1]["average"] < worst[1]["usual"] else ""), best_label="Furthest ahead"))
    ag = PLK.against(career, ticked, who, None if len(ticked) else ids)
    if sum(r["ratio"] is not None for r in ag["rows"]) >= 2:
        out["against"] = dict(ag, is_=f"Every side a slice: the further it reaches, the better {who} averages against it in {where}" + (" (each competition against their own usual there)" if len(ticked) > 1 else "") + f". The dashed ring is their average overall; a grey slice is fewer than {ag['few']} innings.")
    return SG.clean(out)


def pages(career, tab: str, ticked: list[str], q: dict, mine: list[str], sched: list | None = None) -> dict:
    """The two tabs, kept with the career."""
    key = tuple(ticked)
    if tab == "A side up close":
        team, season, cup = str(q.get("team", "")), str(q.get("season", "")), str(q.get("cup", ""))
        return dict(side=kept(career, ("upclose_side", key, team, season, cup, tuple(mine), repr(sched or [])), lambda: side(career, ticked, team, season, mine, sched, cup)))
    who = str(q.get("player", ""))
    return dict(up=kept(career, ("upclose_player", key, who, tuple(mine)), lambda: player(career, ticked, who, mine)))

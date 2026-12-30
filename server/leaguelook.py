"""The league race's two picked charts (the owner's picks of 30 December, design/chart-ideas/README.md): the table day by day with a play button (60B, the team page) and where everyone stood
after each match day (60D, My team). The places are teamplay.position_race's, the ones the league table gives."""

from __future__ import annotations

import pandas as pd

from ccstats import teamplay as TP
from ccstats.stats import counted, ordinal

from . import styleguide as SG
from .cache import kept

BILATERAL = ("ODIs (bilateral series)", "T20Is (bilateral series)", "Tests (bilateral series)")


def leagues_of(career, games: pd.DataFrame, team: str) -> list[tuple[str, str, str]]:
    """(competition, season, stage) of every league with a table this side has played in, the latest first: the group stage's "" and, for a side that reached it, the second group stage's
    ("Super Six") before it."""
    from ccstats.shapes import seconds
    g = games[~games.knockout & (games.home.eq(team) | games.away.eq(team)) & ~games.event.isin(BILATERAL)]
    out = []
    for e, s in sorted({(e, str(s)) for e, s in zip(g.event, g.season)}, key=lambda x: (x[1], x[0]), reverse=True):
        x = g[(g.event == e) & (g.season.astype(str) == s)]
        stages = list(dict.fromkeys(_table_of(career, (e, s, k), team).stage for k in ((True, False) if seconds(x).any() else (False,))))
        out += [(e, s, k) for k in stages]
    return out


def _here(career, event: str, season: str) -> pd.DataFrame:
    m = career.matches
    return m[(m.event == event) & (m.season.astype(str) == season)]


def _table_of(career, pick, team: str):
    """The table (shapes.Group) of this side in a season: of its second group stage (`pick[2]`: that stage's name, or True), or of the groups."""
    from ccstats.shapes import split
    here = _here(career, *pick[:2])
    return next((g for g in split(career, here[~here.knockout].sort_values(["date", "match_id"])) if team in g.members and bool(g.stage) == bool(pick[2])), None)


def day_by_day(career, pick: tuple[str, str, str], team: str) -> dict | None:
    """The table this side is in, after every match day of it: each side's place, points and games so far, and every game with the day it was on (`day`: 1 for the first; the results a Super Six's
    sides brought along are on its first)."""
    from ccstats.shapes import PLATE, over, shape
    pick, stage = tuple(pick[:2]), pick[2]
    m, here = career.matches, _here(career, *pick)
    rc = kept(career, ("position_race", pick), lambda: TP.position_race(career, _here(career, *pick).match_id))
    g = _table_of(career, (*pick, stage), team)
    if g is None or not (rc.team.eq(team) & rc.group.eq(g.label)).any():
        return None
    group = g.label
    rc = rc[rc.group == group]
    days = sorted(rc.date.unique())
    no = {d: i for i, d in enumerate(days, start=1)}
    d = TP.qualification_defaults(career, *pick)
    current = bool(stage) == bool(d["stage"])          # (`d` is about the stage being played: once a second one has begun, the groups are over)
    done = over(career, *pick) or not current or pick[1] != str(max(m[m.event == pick[0]].season))
    games = len(g.members) - 1 if group == PLATE else d["games"] if current else 0
    places = _go_on(career, pick, g) if not current else d["places"]
    places = places if group != PLATE and places < len(g.members) and shape(career, *pick).knockouts else 0          # (nobody goes through from a league without knockouts)
    results: dict[str, list] = {t: [] for t in g.members}
    for r in g.games.itertuples():
        for t, o in ((r.home, r.away), (r.away, r.home)):
            if t in results:
                win = r.winner or (r.tiebreak_winner if r.result_type == "tie" else "")
                how = ("W" if win == t else "L") if win else {"draw": "D", "tie": "T"}.get(r.result_type, "NR")
                results[t].append((1 if r.match_id in g.brought else no[r.date], how, r.match_id, o))
    n = len(days)
    teams = []
    for t, x in rc.sort_values("round", kind="stable").groupby("team", sort=False):
        at = {int(k): (int(p), float(v)) for k, p, v in zip(x["round"], x.position, x.points)}
        teams.append(dict(team=t, mine=t == team, places=[at[i][0] if i in at else None for i in range(1, n + 1)], points=[at[i][1] if i in at else None for i in range(1, n + 1)],
                          games=[dict(day=k, o=o, id=i, opp=opp) for k, o, i, opp in results[t]], of=max(0 if done else games, len(results[t]))))
    teams.sort(key=lambda t: t["places"][-1])
    from ccstats.tables import points_rule
    _, pts = points_rule(here.competition.iloc[0], here.format.iloc[0])
    return dict(picked=label(*pick, stage), group="" if group in (stage, "League") else group.removeprefix(f"{stage} · "), days=[f"{pd.Timestamp(x):%Y-%m-%d}" for x in days], teams=teams, places=places,
                counts="point" if pts else "win", done=bool(done))


def label(event: str, season: str, stage: str = "") -> str:
    return f"{event} {season}" + (f" · {stage}" if stage else "")


def _go_on(career, pick, g) -> int:
    """How many of a group went on to the second stage that has begun since."""
    from ccstats.shapes import split
    here = _here(career, *pick)
    on = {t for x in split(career, here[~here.knockout]) if x.stage for t in x.members}
    return len(on & set(g.members))


num = lambda v: f"{v:,.0f}" if v == int(v) else f"{v:,.1f}"   # noqa: E731


def table_lines(t: dict, team: str) -> dict:
    """60B in words: who led for how long, and where this side ended up."""
    n = len(t["days"])
    lead = [next(x["team"] for x in t["teams"] if x["places"][i] == 1) for i in range(n)]
    days = {x: lead.count(x) for x in dict.fromkeys(lead)}
    most = max(days, key=lambda x: days[x])
    changes = sum(a != b for a, b in zip(lead, lead[1:]))
    mine = next(x for x in t["teams"] if x["mine"])
    now, last = mine["places"][-1], t["teams"][0]
    tell = (f"{most} were top all along" if not changes else f"The lead changed hands {'once' if changes == 1 else 'twice' if changes == 2 else f'{changes} times'}; {most} were top the longest, after {days[most]} of the {n} match days") if n > 1 else ""
    level = [x["team"] for x in t["teams"] if x["points"][-1] == mine["points"][-1] and not x["mine"]]
    has = mine["points"][-1]
    worth = f"with no {t['counts']}s" if not has else "on " + (counted(int(has), t["counts"]) if has == int(has) else f"{num(has)} {t['counts']}s")
    own = f"{team} {'finished' if t['done'] else 'are'} {ordinal(now)} of {len(t['teams'])} {worth}"
    own += f", level with {SG.listed(level)}" if 0 < len(level) <= 3 else f", level with {len(level)} others" if level else ""
    return dict(tell=". ".join(x for x in (tell, own) if x) + ".", **SG.lines(
        f"The {t['picked']} table{' (' + t['group'] + ')' if t['group'] else ''} after the match day you pick: press play, or drag the ball along the days, and watch the sides climb and fall. A lamp for each game, dashed for the ones still to play then"
        + (f"; the top {t['places']} go through." if t["places"] else "."),
        f"{last['team']}, {num(last['points'][-1])} {t['counts']}{'s' if last['points'][-1] != 1 else ''}", f"How the season unfolded: when {team} climbed or slipped, and who they were racing. The order is the league table's (points, then net run rate).",
        best_label="Top at the end" if t["done"] else "On top"))


def stood(career, pick: tuple[str, str, str] | None, team: str) -> dict | None:
    """60D: a row for each side and a square for each match day with its place."""
    t = day_by_day(career, pick, team) if pick else None
    if t is None:
        return None
    n, mine = len(t["days"]), next(x for x in t["teams"] if x["mine"])
    # (from the day every side had played: on the first days a side is "2nd" of the two that have)
    every = next((i for i in range(n) if all(x["places"][i] for x in t["teams"])), 0)
    own = [(i, p) for i, p in enumerate(mine["places"], start=1) if p and i > every]
    now = mine["places"][-1]
    best = min(p for _, p in own)
    at = [i for i, p in own if p == best]
    say = (f"{team} have been {ordinal(best)} all along" if {p for _, p in own} == {best} else f"{team} were {ordinal(best)} at their best, {'after match day ' + str(at[0]) if len(at) == 1 else f'after {len(at)} of the {n} match days'}, and "
           f"{'finished' if t['done'] else 'are'} {ordinal(now)}" if best != now else f"{team} {'finished' if t['done'] else 'are'} {ordinal(now)}, as high as they have been all season")
    tell = say + "."
    if t["places"] and n > 1:
        inside = {x["team"]: sum(p is not None and p <= t["places"] for p in x["places"]) for x in t["teams"]}
        top = max(inside.values())
        who = [x for x, v in inside.items() if v == top]
        if len(who) <= 2:
            tell += f" {SG.listed(who)} were among the top {t['places']} {'all along' if top == n else f'the longest, after {top} of the {n} match days'}."
    first = t["teams"][0]
    return dict(t, tell=tell, **SG.lines(
        f"A row for each side in the {t['picked']} table{' (' + t['group'] + ')' if t['group'] else ''}, in {'the order they finished' if t['done'] else 'their order now'}, and a square for each match day with its place then"
        + (f"; green: among the {t['places']} who go through, the brighter the higher." if t["places"] else ", the brighter the higher."),
        f"{first['team']}, {num(first['points'][-1])} {t['counts']}{'s' if first['points'][-1] != 1 else ''}", "Who was up there all season, who came from behind and who fell away.", best_label="Top at the end" if t["done"] else "On top"))

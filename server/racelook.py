"""The title race's two picked charts (the owner's picks of 30 December, design/chart-ideas/README.md): who wins the title, on any match day of the season (56F), and one side's road to
the trophy, game by game (56G). The chances are ccstats/odds.py's own, a day at a time."""

from __future__ import annotations

import re

import pandas as pd

from ccstats import matchstory as MS
from ccstats import shapes as SH
from ccstats import tables as T
from ccstats.stats import counted, on_day, poss

from . import styleguide as SG
from .deepbat import whole

SHORT = "%b"            # (a day of one season: no year)


def said(v, out: bool = False) -> str:
    """A chance as the page says it: never a certainty it isn't. (0% only for a side that is out.)"""
    return "–" if v is None or v != v else "0%" if out else "<1%" if v < 0.5 else "100%" if v >= 100 else ">99%" if v >= 99.5 else f"{whole(v)}%"


def stage(r) -> str:
    """"the final", "Qualifier 1", "the semi-final"; "" in the league."""
    return "" if not r.knockout or not r.stage else r.stage if r.stage.startswith("Qualifier") else f"the {r.stage[0].lower()}{r.stage[1:]}"


def outcome(r, team: str) -> str:
    who = r.winner or (r.tiebreak_winner if r.result_type == "tie" else "")
    return "W" if who == team else "L" if who else {"draw": "D", "tie": "T"}.get(r.result_type, "N")


def margin(r) -> str:
    """"by 5 runs", "by an innings and 20 runs", "in the super over"; "" when the card has none."""
    if r.result_type == "tie" and r.tiebreak_winner:
        return "in the super over"
    by = re.search(r" won (by .*?)\s*(?:\(.*)?$", r.result or "")
    return by[1] if by else f"by {MS._margin(r)[1]}" if r.winner and MS._margin(r)[1] else ""


DOES = {"W": "beat {}", "L": "lost to {}", "D": "drew with {}", "T": "tied with {}", "N": "no result v {}"}


def how(r, team: str, through: dict) -> str:
    """The second line: "by 5 runs"; a knockout nobody won says who it sent on."""
    if (by := margin(r)) or not r.knockout or not through.get(r.match_id):
        return by
    # (a drawn final has its champions too: "Knights won on higher run-rate", a real card of 2036)
    on, mine = " on run rate" if re.search(r"run.rate", r.result or "") else "", through[r.match_id] == team
    return f"{'took' if mine else 'lost'} the title{on}" if r.stage == "Final" else f"went {'through' if mine else 'out'}{on}"


def words(r, team: str, through: dict) -> list[str]:
    """A side's game in two short lines: "beat India", "by 5 runs, in the semi-final"."""
    return [DOES[outcome(r, team)].format(r.away if r.home == team else r.home), at_stage(how(r, team, through), r)]


def at_stage(by: str, r) -> str:
    return by if not stage(r) else f"{by} of {stage(r)}" if by == "in the super over" else ", ".join(x for x in (by, f"in {stage(r)}") if x)


def between(r) -> str:
    """The same for somebody else: "Ireland beat India"."""
    if (o := outcome(r, r.home)) == "N":
        return f"{r.home} v {r.away}: no result"
    a = r.away if o == "L" else r.home
    return f"{a} {DOES['W' if o in 'WL' else o].format(r.home if a == r.away else r.away)}"


def on_through(career, ids) -> dict:
    ko = T.knockouts(career, ids)
    return dict(zip(ko.match_id, ko.through)) if len(ko) else {}


# --------------------------------------------------------------------------- 56F · who wins the title?
def title(career, event: str, season: str, hist: pd.DataFrame, col: str, what: str) -> dict | None:
    """Every match day: each side's chance (None before its first game is known), whether it's out for good, what its game was, and what else was played. `hist`: odds.odds_history."""
    h = hist[hist[col].notna()]
    if h.empty:
        return None
    m = career.matches[(career.matches.event == event) & (career.matches.season == season)]
    plate = {t for g in SH.split(career, m[~m.knockout.astype(bool)]) if g.label == SH.PLATE for t in g.members}
    m = m[(m.stage != "Plate Final") & ~(m.home.isin(plate) & m.away.isin(plate))].sort_values(["date", "match_id"], kind="stable")
    through = on_through(career, m.match_id)
    h = h[~h.team.isin(plate)]
    if h.empty:
        return None
    dates = sorted(h.date.unique())
    at = {(r.team, r.date): (float(getattr(r, col)), bool(r.out)) for r in h[["team", "date", col, "out"]].itertuples()}
    sides = []
    for t in sorted(set(h.team)):
        v = [at.get((t, d)) for d in dates]
        gone = next((i for i in range(len(v)) if all(x and x[1] for x in v[i:])), None)
        # (a side with a chance is never shown at none, nor a certain one before it is)
        sides.append(dict(team=t, out=gone, chance=[None if x is None else 100.0 if x[0] >= 100 else min(max(round(x[0], 2), 0.01), 99.99) if x[0] > 0 else 0.0 for x in v]))
    last = {s["team"]: s["chance"][-1] for s in sides}
    champions = [s["team"] for s in sides if s["chance"][-1] == 100.0] if all(s["out"] is not None or s["chance"][-1] == 100.0 for s in sides) else []
    league_end = m.date[~m.knockout.astype(bool)].max()
    days = []
    for i, d in enumerate(dates):
        # (the games since the match day before: a day whose games count for no side's chance of this title has no day of its own)
        g = m[(m.date <= d) & (m.date > dates[i - 1])] if i else m[m.date <= d]
        games = list(g.itertuples())
        before = lambda r: sum(((s["chance"][i - 1] or 0) if i else 0) for s in sides if s["team"] in (r.home, r.away))      # noqa: E731, B023
        big = max(games, key=before, default=None)
        day = dict(date=f"{pd.Timestamp(d):%Y-%m-%d}", games=len(games), words={t: words(r, t, through) for r in games for t in (r.home, r.away)}, rest=[], next={}, others=0)
        if big is not None:
            day["rest"] = [between(big), at_stage(margin(big), big) if len(games) == 1 else f"and {counted(len(games) - 1, 'more game')}"]
        # (sides with no game yet have their share of it too)
        day["others"] = max(whole(100 - sum(s["chance"][i] or 0 for s in sides)), 0) if what == "the title" and i < len(dates) - bool(champions) else 0
        later = m[m.date > d]
        for s in sides:
            t = s["team"]
            if (s["out"] is not None and s["out"] <= i) or t in day["words"]:
                continue
            nxt = next((r for r in later.itertuples() if t in (r.home, r.away)), None)
            if nxt is None or (nxt.knockout and d < league_end):
                continue
            day["next"][t] = f"waiting in {stage(nxt)}" if nxt.stage == "Final" else f"{stage(nxt)} next" if nxt.knockout else f"{nxt.away if nxt.home == t else nxt.home} next, {on_day(nxt.date, SHORT)}"
        days.append(day)
    fin = m[(m.stage == "Final") & (m.date > dates[-1])]
    never = f"The final between {fin.home.iloc[-1]} and {fin.away.iloc[-1]} had no winner, so nobody has the title." if len(fin) and not through.get(fin.match_id.iloc[-1]) else ""
    n = len(days) - bool(champions)                     # (the day it was decided on had no favourite)
    fav = [max(sides, key=lambda s: -1 if s["chance"][i] is None else s["chance"][i])["team"] for i in range(n)]
    top = max(sorted(set(fav)), key=fav.count) if fav else ""
    return dict(days=days, sides=sides, champions=champions, plate=len(plate), what=what, never=never, tell=_tell(days, sides, champions, top, fav, last, never), **SG.lines(
        ("The title shared out by chance on the match day you pick" if what == "the title" else f"Every side's chance of {what} on the match day you pick")
        + "; under it every side: how its chance has moved, its best day, and what moved it last.",
        f"{top}, {fav.count(top)} of {counted(n, 'match day')}" if top else "", f"See when the race for {what} turned, and how much each result moved it.", best_label="Favourites most often"))


def _tell(days: list, sides: list, champions: list, top: str, fav: list, last: dict, never: str) -> str:
    on = lambda i: on_day(pd.Timestamp(days[i]["date"]), SHORT)      # noqa: E731
    by = {s["team"]: s for s in sides}
    if champions:
        c = by[champions[0]]
        had = [(v, i) for i, v in enumerate(c["chance"][:-1]) if v is not None]
        if len(champions) > 1:
            one = f"{SG.listed(champions)} share it."
        elif not had:
            one = f"{champions[0]} won it."
        else:
            low = min(had)
            one = f"{champions[0]} won it. " + (f"They were at {said(had[0][0])} after {on(had[0][1])}" + (f" and at {said(low[0])} at their lowest, after {on(low[1])}." if whole(low[0]) < whole(had[0][0]) else ", and never lower."))
        f = by.get(top)
        if f and top not in champions:
            one += f" {top} were the favourites on " + (f"every one of the {len(fav)} days before that" if fav.count(top) == len(fav) > 1 else "the only day before that" if len(fav) == 1 else f"{fav.count(top)} of the {len(fav)} days before that") + (f", and went out on {on(f['out'])}." if f["out"] is not None and f["out"] < len(days) - 1 else ", up to the last." if fav[-1] == top and fav.count(top) < len(fav) else ".")
        return one
    live = sorted((s for s in sides if s["out"] is None), key=lambda s: -(s["chance"][-1] or 0))
    if not live:
        return ""
    lead = f"{live[0]['team']} {said(last[live[0]['team']])}"
    if never:
        return never + (f" Before it: {lead}, {live[1]['team']} {said(last[live[1]['team']])}." if len(live) == 2 else "")
    one = (f"{live[0]['team']} can't be caught." if len(live) == 1 else f"Two sides left: {lead}, {live[1]['team']} {said(last[live[1]['team']])}." if len(live) == 2 else
           f"{len(live)} sides can still win it. {live[0]['team']} have the best chance ({said(last[live[0]['team']])}), then {live[1]['team']} ({said(last[live[1]['team']])}).")
    if len(days) > 1:
        moved = sorted((whole(s["chance"][-1]) - whole(s["chance"][-2]), s["team"]) for s in sides if s["chance"][-1] is not None and s["chance"][-2] is not None)
        if moved and moved[-1][0] >= 3:
            one += f" The last match day did most for {moved[-1][1]} (+{moved[-1][0]})" + (f" and cost {moved[0][1]} most (−{-moved[0][0]})." if moved[0][0] <= -3 else ".")
    return one


# --------------------------------------------------------------------------- 56G · the road to the trophy
def road(career, event: str, season: str, race: dict, team: str, what: str, left: int | None) -> dict | None:
    """One side's games in order: a stop for each, with its chance after that match day and how far it moved since the stop before. `race`: title()'s answer; `left`: league games still to come."""
    m = career.matches[(career.matches.event == event) & (career.matches.season == season) & ((career.matches.home == team) | (career.matches.away == team))]
    m = m[m.stage != "Plate Final"].sort_values(["date", "match_id"], kind="stable")
    side = next((s for s in race["sides"] if s["team"] == team), None)
    if side is None or m.empty:
        return None
    dates, stops, was, through = [d["date"] for d in race["days"]], [], None, on_through(career, career.matches.match_id[(career.matches.event == event) & (career.matches.season == season)])
    for r in m.itertuples():
        i = next((k for k, d in enumerate(dates) if d >= f"{r.date:%Y-%m-%d}"), None)
        v = None if i is None else side["chance"][i]
        gone = i is not None and side["out"] is not None and i >= side["out"]
        stops.append(dict(id=r.match_id, date=f"{r.date:%Y-%m-%d}", opp=r.away if r.home == team else r.home, o=outcome(r, team), how=how(r, team, through), stage=stage(r), chance=v, text=said(v, gone),
                          moved=None if v is None or was is None else whole(v) - whole(was),
                          day=None if v is None or not i or side["chance"][i - 1] is None else whole(v) - whole(side["chance"][i - 1])))
        was = v if v is not None else was
    n = {o: sum(s["o"] == o for s in stops) for o in "WLDTN"}
    record = ", ".join(f"{n[o]} {w}" for o, w in (("W", "won"), ("L", "lost"), ("D", "drawn"), ("T", "tied"), ("N", "no result")) if n[o] or o in "WL")
    had = [(s["chance"], -k) for k, s in enumerate(stops) if s["chance"] is not None]
    on = lambda d: on_day(pd.Timestamp(d), SHORT)                    # noqa: E731
    champions, never = race["champions"], race["never"]
    top = max(had, default=None)
    best = f"at best {said(top[0])}, after {on(stops[-top[1]]['date'])}" if top and top[0] > 0 else ""
    if team in champions:
        state, head = ("shared", "Shared the title") if len(champions) > 1 else ("won", "Champions")
        end = f"from {stops[0]['text']} after the first game to the title" if len(stops) > 1 and stops[0]["chance"] is not None else ""
    elif side["out"] is not None:
        lost_final = stops[-1]["stage"] == "the final"
        state, head, end = "out", "Runners-up" if lost_final and champions else f"Out on {on(dates[side['out']])}", best
    elif never:
        state, head, end = "none", "No winner", best
    else:
        state, head, end = "open", "Still in it", f"{said(side['chance'][-1])} now" + (f", {counted(left, 'league game')} left" if left else "")
    steps = [s for s in stops if s["day"] is not None]             # (what its own match day did, not the days in between)
    up, down = max(steps, key=lambda s: s["day"], default=None), min(steps, key=lambda s: s["day"], default=None)
    game = lambda s: f"{ {'W': 'beating', 'L': 'losing to', 'D': 'drawing with', 'T': 'tying with', 'N': 'no result against'}[s['o']] } {s['opp']}".strip()      # noqa: E731
    tell = ""
    # (a move of one point can be luck of the draw: never a day that did or cost something)
    up, down = up if up and up["day"] > 1 else None, down if down and down["day"] < -1 else None
    if up:
        tell = f"The match day that did most for them: {on(up['date'])}, {game(up)} (+{up['day']})."
    if down:
        tell += f" {'The one that cost most' if tell else 'The match day that cost them most'}: {on(down['date'])}, {game(down)} (−{-down['day']})."
    elif up and len(steps) > 1:
        tell += " None of them cost more than a point."
    return dict(team=team, stops=stops, state=state, gone="" if side["out"] is None else dates[side["out"]], head=head, line=" · ".join(x for x in (record, end) if x), champions=champions, tell=tell.strip(), **SG.lines(
        f"{poss(team)} season one game at a time. A stop is a game: the number is their chance of {what} after that match day, and the road climbs and falls with it. Between two stops: how far it moved, other sides' games included.",
        f"{game(up)[0].upper()}{game(up)[1:]}, +{up['day']}" if up else "none of them moved it up" if len(steps) > 1 else "", "Which results made the season, and which nearly cost it.", best_label="The game that did most", best_id=up["id"] if up else None))

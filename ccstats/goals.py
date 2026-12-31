"""The new goal kinds (stage 4, your picks of 26 November), next to the old four in fixtures.py.

Team goals: win a title, reach the knockouts or finish in the top N of a league, unbeaten at home, reach No. 1 in the
team ratings, beat a rival, win an away series, a win streak. Player goals: top run-scorer or wicket-taker in a
competition, a season average, a number of hundreds or five-fors.

A competition goal (title, top N, top scorer) counts that competition's own season, as the game names it. A format goal
(home, rival, away series, streak, average, hundreds) counts the April-to-March season the My team page uses, written
"2028–29". Each goal gives (done 0-1, a plain sentence, a status), the same as the old four: achieved, missed, on
course, at risk, under way, to come or unknown.

23 December (the owner: everything "uses data of the matches I have in store for the year"): each says how many matches
are still to come for it in the schedule, and the chance of getting there or what the player is on course for: a match's
chance is the one Opponent preview gives (planning.coming), a player's runs, wickets and innings a match are the ones
every projection goes by (ahead.py). With nothing in the schedule it says only what has been played.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd

from . import hidden
from .bygroup import of_player
from .stats import counted, ordinal, series_score, the_counted
from .stats import on_day

TEAM_KINDS = {
    "title": "Win a title",
    "top": "Reach the knockouts or finish in the top places",
    "home": "Unbeaten at home",
    "no1": "Reach No. 1 in the team ratings",
    "rival": "Beat a rival",
    "away": "Win an away series",
    "streak": "Win matches in a row",
}
PLAYER_KINDS = {
    "topscorer": "Top run-scorer or wicket-taker",
    "average": "A season average",
    "hauls": "Hundreds or five-fors",
}
KINDS = {**TEAM_KINDS, **PLAYER_KINDS}
MIN_INNINGS = 5          # a season average needs this many innings (batting) or this many matches bowled in (bowling)


# --------------------------------------------------------------------------- seasons
def april_label(year) -> str:
    y = int(year)
    return f"{y}–{str(y + 1)[-2:]}"


def april_seasons_of(career) -> pd.Series:
    """Match id -> the April-to-March season year (a series or tournament goes whole to one season)."""
    from .seasonal import april_of
    return april_of(career)


def _april_over(career, year: int) -> bool:
    """The April-to-March season is over in the game: a match has been played after it ended."""
    last = career.matches.date.max()
    return bool(pd.notna(last) and last >= pd.Timestamp(year=int(year) + 1, month=4, day=1))


def _team_games(career, team: str, fmt: str, year) -> pd.DataFrame:
    """The team's games in one format and April-to-March season, oldest first."""
    from .teamplay import games
    m = career.matches
    sea = april_seasons_of(career)
    ids = m[(m.format == fmt) & ((m.home == team) | (m.away == team))].match_id
    ids = [i for i in ids if int(sea.get(i, -1)) == int(year)]
    g = games(career, ids)
    return g[g.team == team].sort_values(["date", "match_id"]).reset_index(drop=True)


# --------------------------------------------------------------------------- what each goal says
def _games(fmt: str) -> str:
    """'Tests', 'ODIs', 'first-class games', 'one-day games'."""
    from .fixtures import plural
    return plural(fmt, 2).split(" ", 1)[1]


def as_named_now(career, goals: list[dict]) -> list[dict]:
    """Your goals with each player under the name they count under today: a goal set for "T Vyas" before two names were joined (or one was split) goes on for the same player. (25 December, deep check
    22: it stayed on the page under the old name, with nothing ever counted for it.) What's saved isn't changed, so a join undone has the old name back."""
    fx = dataclasses.replace(career.fixes, merges={**dict(zip(career.auto_joins.other, career.auto_joins.keep)), **career.fixes.merges}, splits=[*career.fixes.splits, *career.auto_splits.to_dict("records")])
    return [dict(g, player=fx.rename(g["player"], g.get("team"))) if g.get("player") else g for g in goals]


def label(goal: dict) -> str:
    k, t = goal.get("kind"), goal.get("team", "")
    sea = goal.get("season", "")
    if k == "title":
        return f"{t}: win the {goal.get('section')} {sea}"
    if k == "top":
        n = int(goal.get("n") or 0)
        where = f"the {goal.get('section')} {sea}"
        return f"{t}: reach the knockouts of {where}" if n == 0 else f"{t}: finish in the top {n} of {where}"
    if k == "home":
        return f"{t}: unbeaten at home in {_games(goal.get('format', ''))} in {april_label(sea)}"
    if k == "no1":
        return f"{t}: reach No. 1 in the {goal.get('section')} team ratings"
    if k == "rival":
        return f"{t}: beat {goal.get('opponent')} in {_games(goal.get('format', ''))} in {april_label(sea)}"
    if k == "away":
        return f"{t}: win an away {goal.get('format')} series in {april_label(sea)}"
    if k == "streak":
        return f"{t}: win {int(goal.get('target') or 0)} {_games(goal.get('format', ''))} in a row in {april_label(sea)}"
    p = goal.get("player", "")
    if k == "topscorer":
        what = "run-scorer" if goal.get("what") == "runs" else "wicket-taker"
        if goal.get("section") in ("Tests", "ODIs", "T20Is"):   # international cricket goes by the calendar year
            return f"{p}: top {what} in {goal.get('section')} in {sea}"
        return f"{p}: top {what} in the {goal.get('section')} {sea}"
    if k == "average":
        bat = goal.get("what") == "batting"
        sign = "or more" if bat else "or less"
        return (f"{p}: {'batting' if bat else 'bowling'} average of {float(goal.get('target') or 0):g} {sign} "
                f"in {_games(goal.get('format', ''))} in {april_label(sea)}")
    if k == "hauls":
        what = "hundreds" if goal.get("what") == "hundreds" else "five-fors"
        n = int(goal.get("target") or 0)
        what = ("a hundred" if what == "hundreds" else "a five-for") if n == 1 else counted(n, what[:-1])
        return f"{p}: {what} in {_games(goal.get('format', ''))} in {april_label(sea)}"
    return "Goal"


def _r(done: float, text: str, status: str) -> dict:
    return dict(done=float(min(max(done, 0.0), 1.0)), text=text, status=status)


def progress(career, goal: dict, tracked: pd.DataFrame | None = None) -> dict:
    """(done 0-1, text, status) for one of the new goals; `tracked`: the schedule against what's been played (fixtures.track)."""
    k = goal.get("kind")
    try:
        fn = {"title": _title, "top": _top, "home": _home, "no1": _no1, "rival": _rival, "away": _away,
              "streak": _streak, "topscorer": _topscorer, "average": _average, "hauls": _hauls}[k]
    except KeyError:
        return _r(0, "", "unknown")
    return fn(career, goal, tracked)


# --------------------------------------------------------------------------- what is still to come for a goal
def _april(year: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    return pd.Timestamp(year=int(year), month=4, day=1), pd.Timestamp(year=int(year) + 1, month=4, day=1)


def _coming(career, tracked, team: str, fmt: str, year: int) -> pd.DataFrame:
    """The side's matches still to come in the schedule in this format and April-to-March season, each with its chances (planning.coming)."""
    from .planning import coming, in_season
    from .seasonal import april_year
    d = coming(career, tracked, team, fmt)
    return in_season(d, *_april(year), now=int(year) == april_year(career.matches.date.max())) if len(d) else d


def _to_play(career, tracked, team: str, sections=None, fmt: str = "", year: int = 0) -> pd.DataFrame:
    """The same matches as the projections see them (ahead.rows), by competition or by format and season."""
    from . import ahead as AH
    from .planning import in_season
    from .seasonal import april_year
    d = AH.rows(career, tracked, team).rename(columns=dict(when="anchor"))
    d = d[d.section.isin(set(sections))] if sections is not None else d[d.format == fmt]
    return in_season(d, *_april(year), now=int(year) == april_year(career.matches.date.max())) if year and len(d) else d


def _left(n: int, fmt: str, what: str = "") -> str:
    """'3 home ODIs left in your schedule'."""
    from .fixtures import plural
    k, name = plural(fmt, n).split(" ", 1)
    return f"{k} {what + ' ' if what else ''}{name} left in your schedule"


def _stand(ch: float) -> str:
    return "on course" if ch >= 50 else "at risk"


def _pc(ch: float) -> str:
    """A chance in words: "62%", "over 99%", "under 1%"."""
    return "over 99%" if 99.5 <= ch < 100 else "under 1%" if 0 < ch < 0.5 else f"{ch:.0f}%"


# --------------------------------------------------------------------------- team goals
def _section_games(career, section: str, season: str) -> pd.DataFrame:
    m = career.matches
    return m[(m.section == section) & (m.season.astype(str) == str(season))]


def _cup_games(career, goal: dict) -> tuple[str, pd.DataFrame]:
    """(the competition as it's run, its season's games) a title or a knockout goal is about: a league by its name, a tournament by its own (the T20 World Cup, not every T20I of the
    year). A goal set for "T20Is 2030" before 25 December goes for the side's latest tournament of that year."""
    from .tables import BILATERAL
    sec, sea, team = goal.get("section", ""), str(goal.get("season", "")), goal.get("team", "")
    m = career.matches[career.matches.season.astype(str) == sea]
    own = m[m.event == sec]
    if own.empty:
        own = m[(m.section == sec) & ~m.competition.isin(BILATERAL)]
        mine = own[(own.home == team) | (own.away == team)]
        if own.event.nunique() > 1 and len(mine):
            own = own[own.event == mine.sort_values("date", kind="stable").event.iloc[-1]]
    return (own.event.iloc[0] if len(own) and own.event.nunique() == 1 else sec), own


def _cup_status(career, event: str, section: str, season: str) -> str:
    """"complete" once a tournament has its champion or a later one has begun; a league as everywhere (_status)."""
    if (career.matches.section == event).any() or event == section and not (career.matches.event == event).any():
        return _status(career, event, season)
    from .extras import honours
    from .tables import long_over
    h = honours(career)
    m = career.matches[career.matches.event == event]
    if m.empty or not (m.season.astype(str) == season).any():
        return "to come" if m.empty or season > m.season.astype(str).max() else "complete"
    return "complete" if ((h.section == event) & (h.season.astype(str) == season)).any() or season != m.season.astype(str).max() or long_over(career, m[m.season.astype(str) == season]) else "in progress"


def _status(career, section: str, season: str) -> str:
    from .seasonal import season_status
    here = _section_games(career, section, season)
    if here.empty:
        return "to come"
    return season_status(career, section, here.season.iloc[0])


def _odds(career, goal: dict, tracked, here: pd.DataFrame) -> dict | None:
    """The league's odds with the schedule's own games in them (odds.season_odds); None when none can be worked out (a series, a
    knockout-only event)."""
    from . import ahead as AH
    from . import odds as OD
    team, ev = goal.get("team", ""), here.event.mode().iloc[0]
    try:
        od = OD.season_odds(career, ev, here.season.iloc[0], known=AH.known_games(career, AH.of(career, tracked), ev, here.season.iloc[0]))
    except Exception as e:  # noqa: BLE001 - no chance worked out: the plain record only
        hidden.note(e, f"a goal's chance ({team}, {ev})")
        return None
    return od if od["state"] == "open" and team in set(od["table"].team) else None


def _gone(here: pd.DataFrame, career, team: str) -> str:
    """Why the side can't go any further in this competition's season, in words ("" while it can): not in a full Super Eight or full knockouts, or beaten in one."""
    from .shapes import seconds, shape, way
    league, ko = here[~here.knockout.astype(bool)], here[here.knockout.astype(bool) & (here.stage != "Plate Final")].sort_values("date", kind="stable")
    s = shape(career, here.event.mode().iloc[0], here.season.iloc[0])
    two = league[seconds(league)]
    w = way(two.stage.iloc[0]) if len(two) else way(s.second) if s.second else None
    for games, name, size in ((two, two.stage.iloc[0] if len(two) else "", w[0] if w else 0),
                              (ko, "knockouts", w[1] * w[3] if w else s.places * len(s.sizes) + s.extra)):
        seen = set(games.home) | set(games.away)
        if size and len(seen) >= size and team not in seen:
            return f"didn't reach the {name}"
    beaten = ko[ko.loser == team]
    if len(beaten) and beaten.stage.iloc[-1] != "Qualifier 1":
        return f"beaten in the {beaten.stage.iloc[-1].lower()}"
    return ""


def _title(career, goal: dict, tracked=None) -> dict:
    from .extras import honours
    team, sea = goal.get("team", ""), str(goal.get("season", ""))
    sec, here = _cup_games(career, goal)
    if here.empty:
        return _r(0, "Not started yet.", "to come")
    st = _cup_status(career, sec, goal.get("section", ""), sea)
    h = honours(career)
    h = h[(h.season.astype(str) == sea) & h.section.isin(set(here.event) | {sec})]
    champs = set().union(*[set(x) for x in h.champion_teams]) if len(h) else set()
    if st == "complete":
        if team in champs:
            return _r(1, "Won it.", "achieved")
        who = ", ".join(sorted(champs)) or "someone else"
        return _r(0, f"Not won: {who} won it.", "missed")
    mine = here[(here.home == team) | (here.away == team)]
    if mine.empty:
        return _r(0, f"{team} haven't played in it yet.", "to come")
    gone = _gone(here, career, team)
    if gone:
        return _r(0, f"Not won: {gone}.", "missed")
    od = _odds(career, goal, tracked, here)
    ch = float(od["table"].set_index("team").title[team]) if od is not None else np.nan
    w = sum(1 for r in mine.itertuples() if (r.winner or "") == team)
    rec = f"{w} won from {len(mine)} so far"
    if np.isfinite(ch):
        return _r(ch / 100, f"{rec}; chance of winning it {_pc(ch)}.", _stand(ch))
    return _r(0, rec + ".", "under way")


def _top(career, goal: dict, tracked=None) -> dict:
    from . import tables as T
    team, sea, n = goal.get("team", ""), str(goal.get("season", "")), int(goal.get("n") or 0)
    sec, here = _cup_games(career, goal)
    if here.empty:
        return _r(0, "Not started yet.", "to come")
    st = _cup_status(career, sec, goal.get("section", ""), sea)
    ko = here[here.knockout.astype(bool) & ((here.home == team) | (here.away == team))]
    league = here[~here.knockout.astype(bool)]
    pos, size, lead = None, 0, ""
    for name, table, _rule in T.league_tables(career, league.match_id):
        t = table.reset_index(drop=True)
        if team in set(t.team):
            pos, size = int(t.index[t.team == team][0]) + 1, len(t)
            lead = name
            break
    group = lead and lead not in (sec, "League", "Every team") and len(T.league_tables(career, league.match_id)) > 1
    where = f"{ordinal(pos)} of {size}" + (f" in {lead}" if group else "") if pos else ""
    if n == 0:   # reach the knockouts
        if len(ko):
            return _r(1, f"Through to the knockouts ({ko.sort_values('date', kind='stable').stage.iloc[0] or 'knockout'}).", "achieved")
        if st == "complete" or (len(here[here.knockout.astype(bool)]) and T.league_finished(league)):
            return _r(0, f"Didn't reach the knockouts{' (' + where + ')' if where else ''}.", "missed")
        if not pos:
            return _r(0, f"{team} haven't played in it yet.", "to come")
        gone = _gone(here, career, team)
        if gone:
            return _r(0, f"{gone[0].upper()}{gone[1:]}{' (' + where + ')' if where else ''}.", "missed")
        od = _odds(career, goal, tracked, here)
        ch = float(od["table"].set_index("team").playoffs[team]) if od is not None else np.nan
        if np.isfinite(ch):
            return _r(ch / 100, f"{where} now; chance of the knockouts {_pc(ch)}.", _stand(ch))
        return _r(max(0.0, 1 - (pos - 1) / max(size, 1)), f"{where} now.", "under way")
    if not pos:
        return _r(0, f"{team} haven't played in it yet.", "to come")
    over = st == "complete" or T.league_finished(league)
    if over:
        return (_r(1, f"Finished {where}.", "achieved") if pos <= n else _r(0, f"Finished {where}.", "missed"))
    od = _odds(career, goal, tracked, here)
    if od is not None:
        ch = float(sum(od["finish"][team][:n]))
        return _r(ch / 100, f"{where} now; chance of finishing in the top {n} {_pc(ch)}.", _stand(ch))
    return _r(1.0 if pos <= n else n / pos, f"{where} now.", "on course" if pos <= n else "at risk")


def _home(career, goal: dict, tracked=None) -> dict:
    team, fmt, year = goal.get("team", ""), goal.get("format", ""), int(goal.get("season") or 0)
    g = _team_games(career, team, fmt, year)
    g = g[g.venue == "home"]
    lost = int((g.outcome == "L").sum())
    rec = f"{int((g.outcome == 'W').sum())} won, {lost} lost" + (f", {int((g.outcome == 'D').sum())} drawn"
                                                                  if (g.outcome == "D").any() else "")
    if lost:
        first = g[g.outcome == "L"].iloc[0]
        return _r(0, f"Lost at home to {first.opponent} ({on_day(first.date)}). Home record: {rec}.", "missed")
    if _april_over(career, year):
        return _r(0, "No home games that season.", "missed") if g.empty else _r(1, f"Unbeaten at home: {rec} in {counted(len(g), 'game')}.", "achieved")
    up = _coming(career, tracked, team, fmt, year)
    up = up[up.venue == "home"]
    ch = float(np.prod(1 - up.lose.to_numpy(dtype=float) / 100)) * 100 if len(up) else np.nan
    more = f"; {_left(len(up), fmt, 'home')}: chance of staying unbeaten {_pc(ch)}" if len(up) else ""
    if g.empty:
        return _r(0, f"No home games yet{more}.", "to come")
    return _r(1, f"Unbeaten so far: {rec} in {counted(len(g), 'home game')}{more}.", _stand(ch) if len(up) else "on course")


def _no1(career, goal: dict, tracked=None) -> dict:
    from .rankings import team_elo
    team, sec = goal.get("team", ""), goal.get("section", "")
    since = pd.Timestamp(goal.get("since")) if goal.get("since") else None
    table, hist = team_elo(career, sec)
    if table.empty or team not in set(table.team):
        return _r(0, f"{team} have no rating in the {sec} yet.", "to come")
    pos = int(table.index[table.team == team][0])
    # reached at any time since the goal was set: the ratings replayed match by match
    rating: dict[str, float] = {}
    reached = None
    for r in hist.sort_values(["date", "match_id"]).itertuples():
        rating[r.team] = r.after
        if r.team == team and (since is None or r.date >= since):
            if max(rating.values()) <= rating[team] + 1e-9:
                reached = r.date
                break
    if reached is not None or pos == 1:
        when = f" on {on_day(reached)}" if reached is not None else ""
        return _r(1, f"Reached No. 1{when}." + (" Still No. 1." if pos == 1 else f" Now {ordinal(pos)}."), "achieved")
    top = float(table.elo.iloc[0])
    mine = float(table.elo.iloc[pos - 1])
    up = _to_play(career, tracked, team, sections=[sec])
    return _r(max(0.0, 1 - (top - mine) / 200), f"{ordinal(pos)} now, {top - mine:.0f} rating points behind {table.team.iloc[0]}"
              + (f", with {_left(len(up), up.format.iloc[0])} to make them up" if len(up) else "") + ".", "under way")


def _rival(career, goal: dict, tracked=None) -> dict:
    team, opp, fmt, year = goal.get("team", ""), goal.get("opponent", ""), goal.get("format", ""), int(goal.get("season") or 0)
    g = _team_games(career, team, fmt, year)
    g = g[g.opponent == opp]
    w, lo = int((g.outcome == "W").sum()), int((g.outcome == "L").sum())
    d = int((g.outcome == "D").sum())
    rec = f"{w}–{lo}" + (f" ({d} drawn)" if d else "")
    if _april_over(career, year):
        if g.empty:
            return _r(0, f"Didn't play {opp} that season.", "missed")
        return _r(1, f"Beat them: {rec}.", "achieved") if w > lo else _r(0, f"{rec} against them.", "missed")
    up = _coming(career, tracked, team, fmt, year)
    up = up[up.opponent == opp]
    if len(up):         # (every way those matches could go, each by its own chance)
        ahead = {w - lo: 1.0}
        for r in up.itertuples():
            nxt: dict[int, float] = {}
            for k, p in ahead.items():
                for step, x in ((1, r.win), (0, r.draw), (-1, r.lose)):
                    nxt[k + step] = nxt.get(k + step, 0.0) + p * x / 100
            ahead = nxt
        ch = sum(p for k, p in ahead.items() if k > 0) * 100
        return _r(ch / 100, (f"{rec} against them so far; " if len(g) else f"Not played {opp} yet; ") + f"{_left(len(up), fmt)}: chance of finishing ahead {_pc(ch)}.",
                  _stand(ch) if len(g) else "to come")
    if g.empty:
        return _r(0, f"Not played {opp} yet.", "to come")
    status = "on course" if w > lo else "at risk" if lo > w else "under way"
    return _r(w / max(w + lo, 1), f"{rec} against them so far.", status)


def _away_series(career, team: str, fmt: str, year: int) -> list[dict]:
    """The team's away series (not neutral, two games or more) in a format and season: won, lost, finished or not."""
    g = _team_games(career, team, fmt, year)
    g = g[g.series_id.fillna("").astype(str) != ""]
    m = career.matches.set_index("match_id")
    out = []
    for sid, s in g.groupby("series_id", sort=False):
        if not (s.venue == "away").mean() > 0.5:
            continue
        length = m.loc[s.match_id.iloc[0]].series_length
        length = int(length) if pd.notna(length) and length else len(s)
        if length < 2:
            continue
        w, lo, _ = series_score(m.loc[list(s.match_id)], team)
        out.append(dict(opponent=s.opponent.iloc[0], won=w, lost=lo, played=len(s), length=length,
                        done=len(s) >= length or w > length // 2 or lo > length // 2))
    return out


def _away(career, goal: dict, tracked=None) -> dict:
    team, fmt, year = goal.get("team", ""), goal.get("format", ""), int(goal.get("season") or 0)
    ss = _away_series(career, team, fmt, year)
    won = [s for s in ss if s["done"] and s["won"] > s["lost"]]
    if won:
        s = won[0]
        return _r(1, f"Won in {s['opponent']} {s['won']}–{s['lost']}.", "achieved")
    if _april_over(career, year):
        return _r(0, "No away series won that season." if ss else "No away series that season.", "missed")
    live = [s for s in ss if not s["done"]]
    done = "; ".join(f"{s['opponent']} {s['won']}–{s['lost']}" for s in ss if s["done"])
    still = _away_to_come(career, tracked, team, fmt, year)
    if still:           # (the chance of winning at least one of them: the one being played, and the ones in the schedule)
        ch = (1 - float(np.prod([1 - x["chance"] / 100 for x in still]))) * 100
        said = " and ".join(f"{x['opponent']} {x['when']} ({_pc(x['chance'])})" for x in still[:3]) + (f" and {len(still) - 3} more" if len(still) > 3 else "")
        now = f"In {live[0]['opponent']}: {live[0]['won']}–{live[0]['lost']} with {live[0]['length'] - live[0]['played']} to play. " if live else \
            f"Away series so far: {done}. " if done else ""
        return _r(ch / 100, f"{now}Chance of winning one {_pc(ch)}: {said}.", _stand(ch) if ss else "to come")
    if live:
        s = live[0]
        return _r(s["won"] / (s["length"] // 2 + 1), f"In {s['opponent']}: {s['won']}–{s['lost']} with "
                  f"{s['length'] - s['played']} to play.", "under way")
    return _r(0, (f"Away series so far: {done}." if ss else "No away series played yet."), "to come" if not ss else "under way")


def _away_to_come(career, tracked, team: str, fmt: str, year: int) -> list[dict]:
    """The away series of two matches or more in the schedule still to win in this format and season (being played or to come), soonest first:
    opponent, when, chance of winning it (fixtures.series_outlook)."""
    from . import fixtures as FX
    if tracked is None or not len(tracked):
        return []
    start, end = _april(year)
    out = []
    for s in FX.series_groups(tracked, team):
        if s["format"] != fmt or s["venue"] != "away" or s["total"] < 2 or s["state"] not in ("to come", "under way") or not (pd.notna(s["start"]) and start <= s["start"] < end):
            continue
        o = FX.series_outlook(career, team, s)
        out.append(dict(opponent=s["opponent"], when="now" if s["state"] == "under way" else f"in {s['start']:%b %Y}", chance=float(o["odds"]["A"])))
    return out


def _runs(outcomes: list[str]) -> tuple[int, int]:
    """(longest run of wins, the run going now). A no result doesn't break a run; anything else that isn't a win does."""
    from .stats import result_runs
    runs = result_runs(outcomes)
    return max((r["n"] for r in runs if r["o"] == "W"), default=0), runs[-1]["n"] if runs and runs[-1]["o"] == "W" else 0


def _run_chance(ps, need: int, now: int) -> float:
    """The chance (%) of `need` wins in a row somewhere in matches won with these chances, `now` won in a row already."""
    at = np.zeros(need + 1)
    at[min(now, need)] = 1.0
    for p in ps:
        nxt = np.zeros(need + 1)
        nxt[need] = at[need]
        nxt[0] = at[:need].sum() * (1 - p)
        nxt[1:] += at[:need] * p
        at = nxt
    return float(at[need]) * 100


def _streak(career, goal: dict, tracked=None) -> dict:
    team, fmt, year, n = goal.get("team", ""), goal.get("format", ""), int(goal.get("season") or 0), int(goal.get("target") or 0)
    g = _team_games(career, team, fmt, year)
    best, cur = _runs(list(g.outcome))
    if n and best >= n:
        return _r(1, f"Won {best} in a row.", "achieved")
    if _april_over(career, year):
        return _r(best / n if n else 0, f"Best run that season: {best}." if best else "No win that season." if len(g) else "No games that season.", "missed")
    up = _coming(career, tracked, team, fmt, year)
    said = "No games yet" if g.empty else f"Best run so far {best}; {cur} in a row now"
    if len(up) and n:
        ch = _run_chance(up.win.to_numpy(dtype=float) / 100, n, cur)
        return _r(max(best, cur) / n, f"{said}; {_left(len(up), fmt)}: chance of {n} in a row {_pc(ch)}.", "to come" if g.empty else _stand(ch))
    if g.empty:
        return _r(0, "No games yet.", "to come")
    return _r(max(best, cur) / n if n else 0, f"{said}.", "under way")


# --------------------------------------------------------------------------- player goals
def _ids(career, fmt: str, year) -> list:
    m = career.matches
    sea = april_seasons_of(career)
    return [i for i in m[m.format == fmt].match_id if int(sea.get(i, -1)) == int(year)]


def _topscorer(career, goal: dict, tracked=None) -> dict:
    from . import ahead as AH
    from .extras import on_pace
    p, sec, sea, what = goal.get("player", ""), goal.get("section", ""), str(goal.get("season", "")), goal.get("what", "runs")
    here = _section_games(career, sec, sea)
    if here.empty:
        return _r(0, "Not started yet.", "to come")
    t = career.batting if what == "runs" else career.bowling
    col = "runs" if what == "runs" else "wickets"
    tot = t[t.match_id.isin(here.match_id)].groupby("player")[col].sum().sort_values(ascending=False, kind="stable")
    unit = "runs" if what == "runs" else "wickets"
    if tot.empty or tot.iloc[0] <= 0:
        return _r(0, f"No {unit} yet.", "to come")
    top, mine = int(tot.iloc[0]), int(tot.get(p, 0))
    leaders = sorted(tot[tot == top].index)
    over = _status(career, sec, sea) == "complete"
    # where they'd finish: everybody's runs (or wickets) so far and what to expect of them in the matches their sides still have
    cur = str(sorted(career.matches.season[career.matches.section == sec].unique())[-1])
    pace = on_pace(career, sec, 1, AH.of(career, tracked)) if sea == cur and not over else pd.DataFrame()
    pace = pace[pace.what == what] if len(pace) else pace
    later, course = "", None
    if len(pace):
        final = tot.astype(float).to_dict()
        final.update({r.player: max(final.get(r.player, 0.0), float(r.projected)) for r in pace.itertuples()})
        rest = max(((v, k) for k, v in final.items() if k != p), default=(0.0, ""))
        course = final.get(p, 0.0) >= rest[0]
        mine_p = pace[pace.player == p]
        by = (f"with {the_counted(int(mine_p.left.iloc[0]), 'match')} left in your schedule" if mine_p.by.iloc[0] == "schedule" else "if their sides play as many as last season") if len(mine_p) else ""
        later = f"; on course for about {final.get(p, 0.0):,.0f}{' ' + by if by else ''}, {rest[1]} about {rest[0]:,.0f}" if rest[1] else ""
    if p in leaders:
        shared = f" (level with {', '.join(x for x in leaders if x != p)})" if len(leaders) > 1 else ""
        return _r(1, f"Top with {counted(mine, unit[:-1])}{shared}{later}.", "achieved" if over else "on course" if course in (None, True) else "at risk")
    rank = int((tot > mine).sum()) + 1
    text = f"{ordinal(rank)} with {counted(mine, unit[:-1]) if mine else 'no ' + unit}, {top - mine:,} behind {leaders[0]} ({top:,}){later}."
    return _r(mine / top if top else 0, text, "missed" if over else "on course" if course else "at risk")


def _average(career, goal: dict, tracked=None) -> dict:
    from . import ahead as AH
    from .fixtures import _side_of
    p, fmt, year, target = goal.get("player", ""), goal.get("format", ""), int(goal.get("season") or 0), float(goal.get("target") or 0)
    bat = goal.get("what") == "batting"
    ids = _ids(career, fmt, year)
    over = _april_over(career, year)
    if bat:
        b = of_player(career, "batting", p, ids, only="did_bat")
        n, runs, outs = len(b), int(b.runs.sum()), int(b.out.astype(bool).sum())
        avg = runs / outs if outs else np.nan
        shown = f"{avg:.2f}" if np.isfinite(avg) else "no average yet (never out)"
        text = f"Averaging {shown} from {n} innings ({counted(runs, 'run')})"
        enough = n >= MIN_INNINGS
        good = runs >= target * max(outs, 1) and runs > 0          # (never out in five innings with more runs than that is no missed goal: as if out once)
        done = (avg / target if np.isfinite(avg) and target else (1.0 if runs and not outs else 0.0))
    else:
        b = of_player(career, "bowling", p, ids)
        n, runs, wk = b.match_id.nunique(), int(b.runs.sum()), int(b.wickets.sum())
        avg = runs / wk if wk else np.nan
        shown = f"{avg:.2f}" if np.isfinite(avg) else "no average yet (no wickets)"
        text = f"Averaging {shown} from {n} match{'es' if n != 1 else ''} ({counted(wk, 'wicket')})"
        enough = n >= MIN_INNINGS
        good = np.isfinite(avg) and avg <= target
        done = target / avg if np.isfinite(avg) and avg else 0.0
    team = _side_of(career, p, fmt)
    up = _to_play(career, tracked, team, fmt=fmt, year=year) if team and not over else pd.DataFrame()
    if n == 0:
        return _r(0, "Didn't play that season." if over else f"Not played yet{f'; {_left(len(up), fmt)}' if len(up) else ''}.", "missed" if over else "to come")
    if not enough:
        done = min(done, 0.95)
    short = MIN_INNINGS - n
    need = ("" if enough else f"; too few to count (it takes {MIN_INNINGS} {'innings' if bat else 'matches'})" if over else
            f"; needs {counted(short, 'more innings', 'more innings') if bat else counted(short, 'more match', 'more matches')} to count")
    text += need
    if over:
        return _r(1, text + ".", "achieved") if good and enough else _r(done, text + ".", "missed")
    if len(up):         # what they'd finish on: what they have, and what to expect of them in the matches still to come
        what = lambda k: AH.expected(career, up, team, p, k)   # noqa: E731
        r2, d2 = (runs + what("runs"), outs + what("outs")) if bat else (runs + what("given"), wk + what("wickets"))
        if d2 > 0:
            end = r2 / d2
            good = end >= target if bat else end <= target
            text += f"; on course to finish on about {end:.1f} with {'the only ' + _left(1, fmt)[2:] if len(up) == 1 else 'the ' + _left(len(up), fmt)}"
    # (nothing is on course that can't count any more: two innings at most in each match left of long cricket, one in the others)
    can = n + len(up) * (2 if bat and fmt in ("Test", "First-class") else 1) >= MIN_INNINGS or not len(up)
    return _r(done, text + ".", "on course" if good and can else "at risk")


def _at_least(k: int, mean: float) -> float:
    """The chance (%) of k or more of something rare that comes `mean` times on average."""
    p = np.exp(-mean)
    below = 0.0
    for i in range(k):
        below += p
        p *= mean / (i + 1)
    return float(max(0.0, 1 - below)) * 100


def _hauls(career, goal: dict, tracked=None) -> dict:
    from . import ahead as AH
    from .fixtures import _side_of
    p, fmt, year, n = goal.get("player", ""), goal.get("format", ""), int(goal.get("season") or 0), int(goal.get("target") or 0)
    ids = _ids(career, fmt, year)
    if goal.get("what") == "hundreds":
        b = of_player(career, "batting", p, ids)
        got, unit = int((b.runs >= 100).sum()), "hundred"
    else:
        b = of_player(career, "bowling", p, ids)
        got, unit = int((b.wickets >= 5).sum()), "five-for"
    text = f"{got} of {n} {unit}s" if n > 1 else counted(got, unit) if got else f"No {unit}"          # ("0 of 4 hundreds", as "0 of 20 wickets"; until 30 December "0 hundreds of 4", "0 hundreds of 1")
    if n and got >= n:
        return _r(1, text + ".", "achieved")
    if _april_over(career, year):
        return _r(got / n if n else 0, text + (" that season." if not got and n == 1 else "."), "missed")
    team = _side_of(career, p, fmt)
    up = _to_play(career, tracked, team, fmt=fmt, year=year) if team else pd.DataFrame()
    if len(up) and n:
        ch = _at_least(n - got, AH.expected(career, up, team, p, "hundreds" if unit == "hundred" else "fivefors"))
        return _r(got / n, f"{text} so far; {_left(len(up), fmt)}: chance of getting there {_pc(ch)}.", _stand(ch) if len(b) else "to come")
    return _r(got / n if n else 0, text + " so far.", "under way" if got else "to come")


# --------------------------------------------------------------------------- the choices a goal can be made from
def choices(career, team: str) -> dict:
    """What the goal form offers for a team: its competitions (with their seasons, newest first), its formats with
    April-to-March seasons, its opponents, its players, and the rating sections."""
    m = career.matches
    mine = m[(m.home == team) | (m.away == team)]
    from .competitions import ordered
    from .tables import BILATERAL
    secs = [s for s in ordered(m, list(mine.section.unique()))]
    by_sec = {s: [str(x) for x in sorted(mine[mine.section == s].season.unique(), key=str, reverse=True)] for s in secs}
    leagues = []       # (what can be won: a league, or each tournament of a kind of cricket under its own name: the T20 World Cup, not "T20Is")
    for s in secs:
        of = mine[mine.section == s]
        if of.level.iloc[0] not in ("International", "Exhibition", "Tour"):
            leagues.append(s)
            continue
        for ev in of[~of.competition.isin(BILATERAL)].event.value_counts().index:
            leagues.append(ev)
            by_sec[ev] = [str(x) for x in sorted(of[of.event == ev].season.unique(), key=str, reverse=True)]
    sea = april_seasons_of(career)
    years = sorted({int(sea.get(i)) for i in mine.match_id if i in sea.index}, reverse=True)
    last = m.date.max()
    if pd.notna(last):
        from .seasonal import april_year
        now = april_year(last)
        years = sorted(set(years) | {now, now + 1}, reverse=True)
    fmts = [f for f in ("Test", "ODI", "T20I", "First-class", "List A", "T20", "The Hundred") if (mine.format == f).any()]
    opps = sorted((set(mine.home) | set(mine.away)) - {team})
    b = career.batting[career.batting.team == team]
    order = b.groupby("player").match_id.nunique().sort_values(ascending=False, kind="stable")
    return dict(sections=secs, leagues=leagues, seasons=by_sec, years=[dict(v=str(y), label=april_label(y)) for y in years],
                formats=fmts, opponents=opps, players=list(order.index))


# --------------------------------------------------------------------------- suggested each season
def suggested(career, team: str, goals: list[dict], tracked: pd.DataFrame | None = None) -> list[dict]:
    """Goals worth setting for the season under way (or about to start), from what the team plays: win each
    competition it's in this season, reach its knockouts, unbeaten at home and an away series win in each format
    with games this season, beat the side it does worst against, and the top run-scorer and wicket-taker goals for
    its leading batter and bowler. Ones already set are left out."""
    from .seasonal import april_year
    m = career.matches
    last = m.date.max()
    if pd.isna(last):
        return []
    year = april_year(last)
    sea = april_seasons_of(career)
    mine = m[((m.home == team) | (m.away == team))]
    now = mine[np.array([int(sea.get(i, -1)) == year for i in mine.match_id], dtype=bool)]
    have = {_key(g) for g in goals}
    out: list[dict] = []

    def add(g: dict) -> None:
        if _key(g) not in have and _key(g) not in {_key(x) for x in out}:
            out.append(g)

    for sec in now.section.unique():
        s = now[now.section == sec]
        season = str(s.season.iloc[-1])
        if _status(career, sec, season) == "complete":
            continue
        if s.level.iloc[0] not in ("International", "Exhibition", "Tour"):
            add(dict(kind="title", team=team, section=sec, season=season))
            if s.knockout.astype(bool).sum() == 0 and len(m[(m.section == sec) & m.knockout.astype(bool)]):
                add(dict(kind="top", team=team, section=sec, season=season, n=0))
        t = career.batting[career.batting.match_id.isin(s.match_id) & (career.batting.team == team)]
        if len(t):
            add(dict(kind="topscorer", player=t.groupby("player").runs.sum().idxmax(), team=team, section=sec,
                     season=season, what="runs"))
        w = career.bowling[career.bowling.match_id.isin(s.match_id) & (career.bowling.team == team)]
        if len(w) and w.wickets.sum() > 0:
            add(dict(kind="topscorer", player=w.groupby("player").wickets.sum().idxmax(), team=team, section=sec,
                     season=season, what="wickets"))
    from .tables import BILATERAL
    cups = now[(now.level == "International") & ~now.competition.isin(BILATERAL)]
    for ev, s in cups.groupby("event", sort=False):         # (a World Cup under way is a competition to win too)
        season = str(s.season.iloc[-1])
        if _cup_status(career, ev, ev, season) == "complete" or _gone(m[(m.event == ev) & (m.season.astype(str) == season)], career, team):
            continue
        add(dict(kind="title", team=team, section=ev, season=season))
        if not s.knockout.astype(bool).any() and not s.stage.eq("Final").any():
            add(dict(kind="top", team=team, section=ev, season=season, n=0))
    for fmt in now.format.unique():
        g = _team_games(career, team, fmt, year)
        if (g.venue == "home").any() and not (g[g.venue == "home"].outcome == "L").any():
            add(dict(kind="home", team=team, format=fmt, season=str(year)))
        if any(not s["done"] for s in _away_series(career, team, fmt, year)):
            add(dict(kind="away", team=team, format=fmt, season=str(year)))
    from .planning import rivalry
    for fmt in now.format.unique():
        opps = set(now[now.format == fmt].home) | set(now[now.format == fmt].away)
        for opp in sorted(opps - {team}):
            rv = rivalry(career, team, opp, fmt)
            if rv and rv["kind"] == "bogey":
                add(dict(kind="rival", team=team, opponent=opp, format=fmt, season=str(year)))
    return out


def _key(g: dict) -> tuple:
    return tuple(sorted((k, str(v)) for k, v in g.items() if k not in ("id", "since")))

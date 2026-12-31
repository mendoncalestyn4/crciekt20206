"""Who is still playing (23 December: the owner saw J Bumrah, last seen in January 2031, at the top of "Knocking on the
door" in 2039). One rule for every page that suggests somebody.

A career's scorecards come and go: one country's domestic cricket for two seasons, then another's, while the
internationals carry on. So a competition's "last two seasons" can be eight years old, and a name in them says nothing
about today. On a day, somebody counts as still playing when

* they were in a match in the year before it (or since); or
* they were in one in the two years before it and their side's scorecards stop there too: the last time their side was
  seen, they were in it. A player whose side has gone on without them is gone.

The day is the last match the side they'd come into has played in that competition, so a league whose scorecards stop in
2030 still shows who was knocking on its door then."""

from __future__ import annotations

import pandas as pd

YEAR = 365           # days unseen that are always fine
LONG = 730           # and at most, when their own side hasn't been seen since either
GAP = 120            # days the side may have been seen after them (the last few games missed)


def seen(career, among: frozenset | None = None) -> pd.DataFrame:
    """Every player's last match (of the ones in `among`, or all): date, team, and the date their team was last seen in
    any of the same (`side`)."""
    from .keep import on_career

    def make():
        when = dict(zip(career.matches.match_id, career.matches.date))
        b = career.batting[["match_id", "player", "team"]].drop_duplicates()
        b = b.assign(date=pd.to_datetime(b.match_id.map(when)))         # (dates with nobody in it too: a career of nothing but washouts had no planner, 25 December)
        b = b[b.date.notna()].sort_values(["date", "match_id"], kind="stable")
        if among is not None:           # (the side's last match among them too: nothing here rests on any other, so a page about them alone may be carried over new ones)
            b = b[b.match_id.isin(among)]
        sides = b.groupby("team").date.max()
        last = b.groupby("player").tail(1).set_index("player")[["date", "team"]]
        return last.assign(side=pd.to_datetime(last.team.map(sides.to_dict())))
    return on_career(career, ("last_seen", among), make)


def day_of(career, section: str, team: str = "") -> pd.Timestamp:
    """The day a competition is looked at: the last match there of the side given, else its own last match."""
    from .keep import on_career

    def make():         # {the last day of a side in a competition, of a competition (""), and of all of them ("", "")}
        m, last = career.matches, {}
        for sec, home, away, day in zip(m.section.tolist(), m.home.tolist(), m.away.tolist(), m.date.tolist()):
            for k in ((sec, home), (sec, away), (sec, ""), ("", "")):
                if day == day and not last.get(k, day) > day:
                    last[k] = day
        return last
    last = on_career(career, ("last_days",), make)
    return next((last[k] for k in ((section, team), (section, ""), ("", "")) if k in last), pd.NaT)


def playing(career, section: str, team: str = "", among: frozenset | None = None) -> frozenset[str]:
    """Everybody still playing on the day this side (or this competition) is looked at, seen in any competition (or in the
    matches of `among` only)."""
    from .keep import on_career

    day = day_of(career, section, team)

    def make():
        s = seen(career, among)
        away = (day - s.date).dt.days
        return frozenset(s.index[(away <= YEAR) | ((away <= LONG) & ((s.side - s.date).dt.days <= GAP))])
    return on_career(career, ("still_playing", day, among), make)       # (every side's that was last seen on the same day)


def gone(career, team: str, ids=None) -> frozenset[str]:
    """Who has played for this side and has since played for another one it meets: a county's batter who is with another county now (they stood among "the players they pick now",
    with their runs for the new side: 30 December). Only competitions this side plays in count (a player of an IPL side is still theirs after a winter in Australia), never
    internationals (nobody changes country: two with the same printed name). `ids`: the matches looked at; when they stop before their competitions do (a plan as it would have
    looked before an old match), only what had happened by then."""
    from .keep import ids_key, on_career

    def make():
        m = career.matches
        club = m[m.level != "International"]
        day = m.date.max()
        if ids is not None:
            here = m[m.match_id.isin(set(ids))]
            if len(here) and here.date.max() < m[m.section.isin(set(here.section))].date.max():
                day = here.date.max()
        secs = set(club.section[(club.home == team) | (club.away == team)])
        when = club[club.section.isin(secs) & (club.date <= day)].set_index("match_id").date
        if when.empty:
            return frozenset()
        b = career.batting[["match_id", "player", "team"]]
        b = b.assign(date=b.match_id.map(when))
        b = b[b.date.notna()]
        mine = b.team == team
        own, other = b[mine].groupby("player").date.max(), b[~mine].groupby("player").date.max()
        return frozenset(own.index[other.reindex(own.index) > own])
    return on_career(career, ("gone_to_another", team, ids_key(ids) if ids is not None else None), make)


def theirs(career, ids, team: str) -> frozenset[str]:
    """Whose names a page about the next match may give for a side: everybody who has played for it in one of these competitions in the two years before its last match there, and isn't with
    another side since (12 seasons in, "Key wicket" and "Go after" named players eight to thirteen years gone: 30 December). `ids`: the matches looked at, so an old season's page keeps the
    side of that season."""
    from .keep import ids_key, on_career

    def make():
        m = career.matches[career.matches.match_id.isin(set(ids)) & ((career.matches.home == team) | (career.matches.away == team))]
        when, sec = dict(zip(m.match_id, m.date)), dict(zip(m.match_id, m.section))
        b = career.batting[(career.batting.team == team) & career.batting.match_id.isin(when)][["match_id", "player"]]
        if b.empty:
            return frozenset()
        b = b.assign(date=b.match_id.map(when), section=b.match_id.map(sec))
        end = b.groupby("section").date.transform("max")
        return frozenset(b.player[~((end - b.date).dt.days > LONG)]) - gone(career, team, ids)
    return on_career(career, ("theirs_now", team, ids_key(ids)), make)


def fresh(career, section: str, other: str, team: str = "") -> bool:
    """Whether another competition's scorecards are recent enough to say who could come into this side here."""
    return bool((day_of(career, section, team) - day_of(career, other)).days <= LONG)

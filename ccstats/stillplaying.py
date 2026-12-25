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
    anything (`side`)."""
    from .keep import on_career

    def make():
        when = dict(zip(career.matches.match_id, career.matches.date))
        b = career.batting[["match_id", "player", "team"]].drop_duplicates()
        b = b.assign(date=pd.to_datetime(b.match_id.map(when)))         # (dates with nobody in it too: a career of nothing but washouts had no planner, 25 December)
        b = b[b.date.notna()].sort_values(["date", "match_id"], kind="stable")
        sides = b.groupby("team").date.max()
        if among is not None:
            b = b[b.match_id.isin(among)]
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


def fresh(career, section: str, other: str, team: str = "") -> bool:
    """Whether another competition's scorecards are recent enough to say who could come into this side here."""
    return bool((day_of(career, section, team) - day_of(career, other)).days <= LONG)

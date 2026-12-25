"""A schedule and goals for a made-up career, so the pages about what's to come have something to say: `add(career, settings, seed)` puts, for each side you play as, a few series and a tournament
in the months after its last match (against sides it has met in that kind of cricket, home and away, some with dates), one series half played, and goals of every kind."""

from __future__ import annotations

import random

import pandas as pd


def add(career, settings, seed: int, teams: list[str]) -> dict:
    from ccstats import fixtures as FX
    from ccstats import goals as GL
    from server import fixturespage as FP
    rnd = random.Random(seed * 7 + 1)
    m = career.matches
    did = {"series": 0, "tournaments": 0, "goals": 0, "refused": 0}

    def go(team, action, **b):
        try:
            FP.apply(career, settings, team, action, b)
            return 1
        except FP.Refused:
            did["refused"] += 1
            return 0
    for team in teams:
        mine = m[(m.home == team) | (m.away == team)].sort_values("date")
        if mine.empty:
            continue
        start = mine.date.max()
        for fmt in sorted(set(mine.format)):
            f = mine[mine.format == fmt]
            met = sorted((set(f.home) | set(f.away)) - {team})
            league = f.section.iloc[0] if f.section.nunique() == 1 and f.section.iloc[0] not in ("Tests", "ODIs", "T20Is") else ""
            for k in range(rnd.randint(1, 3)):
                n = rnd.randint(1, 5)
                when = start + pd.Timedelta(days=30 * (k * 3 + rnd.randint(0, 3)) + rnd.randint(1, 20))
                dates = [f"{when + pd.Timedelta(days=5 * i):%Y-%m-%d}" for i in range(n)] if rnd.random() < 0.4 else []
                if dates and rnd.random() < 0.3:
                    dates[rnd.randrange(n)] = ""
                did["series"] += go(team, "add_series", opponent=rnd.choice(met), format=fmt, n=n, venue=rnd.choice(["home", "away", "home", "away", "neutral"]),
                                    month=f"{when:%Y-%m}", dates=dates, **({"competition": league} if league else {}))
        fmt = rnd.choice(sorted(set(mine.format)))
        did["tournaments"] += go(team, "add_tournament", name=rnd.choice(["T20 World Cup", "ODI World Cup", "Champions Trophy", "A Cup of our own"]), format=fmt,
                                 month=f"{start + pd.Timedelta(days=200):%Y-%m}", games=rnd.choice([0, 3, 5]))
        tracked = FX.track(career, settings.fixtures)
        goals = [dict(x) for x in GL.suggested(career, team, [], tracked)]
        year = int(start.year) - (start.month < 4)
        b = career.batting[(career.batting.team == team) & career.batting.did_bat]
        who = sorted(b.groupby("player").runs.sum().sort_values(ascending=False).index[:6]) or sorted(set(career.batting.player))[:4] or ["Nobody"]            # (a side that has only been rained off)
        w = career.bowling[career.bowling.team == team]
        bowl = sorted(w.groupby("player").wickets.sum().sort_values(ascending=False).index[:4]) or who
        for fmt in sorted(set(mine.format)):
            f = mine[mine.format == fmt]
            sec, met = f.section.iloc[-1], sorted((set(f.home) | set(f.away)) - {team})
            for sea in (year, year - 1, year + 1):
                goals += [dict(kind="home", format=fmt, season=sea), dict(kind="away", format=fmt, season=sea), dict(kind="rival", format=fmt, season=sea, opponent=rnd.choice(met)),
                          dict(kind="streak", format=fmt, season=sea, target=rnd.randint(2, 6)), dict(kind="wins", format=fmt, year=str(sea), target=rnd.randint(2, 15)),
                          dict(kind="average", player=rnd.choice(who), format=fmt, season=sea, what="batting", target=rnd.choice([20, 30, 45])),
                          dict(kind="average", player=rnd.choice(bowl), format=fmt, season=sea, what="bowling", target=rnd.choice([20, 30, 45])),
                          dict(kind="hauls", player=rnd.choice(who), format=fmt, season=sea, what="hundreds", target=rnd.randint(1, 4)),
                          dict(kind="hauls", player=rnd.choice(bowl), format=fmt, season=sea, what="fives", target=rnd.randint(1, 3)),
                          dict(kind="player", player=rnd.choice(who), format=fmt, what="runs", target=rnd.choice([500, 1000, 3000]), year=rnd.choice(["", str(sea)])),
                          dict(kind="player", player=rnd.choice(bowl), format=fmt, what="wickets", target=rnd.choice([20, 50, 100]), year=rnd.choice(["", str(sea)]))]
            goals.append(dict(kind="no1", section=sec))
            for sea in sorted(set(f.season))[-2:]:
                goals += [dict(kind="topscorer", player=rnd.choice(who), section=sec, season=sea, what="runs"), dict(kind="topscorer", player=rnd.choice(bowl), section=sec, season=sea, what="wickets"),
                          dict(kind="title", section=sec, season=sea), dict(kind="top", section=sec, season=sea, n=rnd.choice([0, 2, 4]))]
        rnd.shuffle(goals)
        for i in range(0, len(goals), 10):
            for g in goals[i:i + 10]:
                did["goals"] += go(team, "goal_add", goal=g)
    return did

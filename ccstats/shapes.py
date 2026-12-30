"""How each competition is played: its groups, the second group stage some tournaments have after them, how many games each
side plays and how many go through.

Cricket Captain's tournaments with a second stage (found from 14 of them, 25 December, by who really went on and who met whom
in the semi-finals; until then the site counted both stages in one table):

- Super Four (Asia Trophy): the first two of both groups in one table that starts from nothing; the first two play the final.
- Super Eight (T20 World Cup): the first two of the four groups, in two tables of four that start from nothing, each with one side
  from every group, two winners and two runners-up; the first two of each go to the semi-finals.
- Super League (Syed Mushtaq Ali Trophy): the same two tables of four; the two winners play the final.
- Super Six (ODI World Cup): the first three of both groups in one table. Each side brings along the points of its games against the
  two others of its own group that came through, and nothing else (its net run rate is the Super Six's own); it plays the three from the other group. The first
  four go to the semi-finals, 1st v 4th and 2nd v 3rd.

The Indian domestic competitions also have a plate group: a smaller group whose first two play the Plate Final and never meet the others."""

from __future__ import annotations

import re
from typing import NamedTuple

import pandas as pd

SECOND = re.compile(r"^super\b(?!.*\bover\b)", re.I)
# a second stage's own way: how many sides, in how many tables, games each (the ones brought along counted), how many go on from each
WAYS = {"super four": (4, 1, 3, 2), "super six": (6, 1, 5, 4), "super eight": (8, 2, 3, 2), "super league": (8, 2, 3, 1)}
WAYS.update({"super 4": WAYS["super four"], "super 6": WAYS["super six"], "super 8": WAYS["super eight"]})
BRINGS = ("super six", "super 6")        # the points against those who came through from the same group come along
PLATE = "Plate Group"


class Group(NamedTuple):
    """One table: its name, the league games it counts, its sides; for a second stage its name, and which of those games were brought along
    from the groups (their points count, their run rate doesn't)."""
    label: str
    games: pd.DataFrame
    members: set
    stage: str = ""
    brought: frozenset = frozenset()

    def names(self) -> list[str]:
        """Its sides by name."""
        return sorted(self.members)


class Shape(NamedTuple):
    """How a competition is played. sizes: the sides in each group (the plate group's apart: plate, 0 without one); games: league games
    each; places: how many go through from each group; extra: how many of the best next-placed sides do too; second: the stage after the groups, "" when
    the knockouts follow (or nothing); knockouts: it ends in them."""
    sizes: tuple = ()
    games: int = 0
    places: int = 0
    extra: int = 0
    second: str = ""
    plate: int = 0
    knockouts: bool = True

    @property
    def sides(self) -> int:
        return sum(self.sizes) + self.plate


# the game's own competitions, for a first season with nothing earlier to learn from (and for a career that holds only some of a season's
# matches: a whole earlier season always comes first)
_INDIA = Shape((8, 8, 8, 8), 7, 2, plate=6)
GAME = {
    "ODI World Cup": Shape((7, 7), 6, 3, second="Super Six"), "T20 World Cup": Shape((5, 5, 5, 5), 4, 2, second="Super Eight"),
    "Asia Trophy": Shape((3, 3), 2, 2, second="Super Four"), "Asia Trophy 20": Shape((3, 3), 2, 2, second="Super Four"),
    "Indian Premier League": Shape((10,), 14, 4), "The Hundred": Shape((8,), 8, 3), "Big Bash League": Shape((8,), 10, 4),
    "Pakistan Super League": Shape((8,), 10, 4), "Caribbean Premier League": Shape((7,), 10, 4), "SA20": Shape((6,), 10, 4),
    "T20 Blast": Shape((6, 6, 6), 12, 2, 2), "One-Day Cup": Shape((9, 9), 8, 3),
    "County Championship · Division 1": Shape((10,), 14, 1, knockouts=False), "County Championship · Division 2": Shape((8,), 14, 1, knockouts=False),
    "County Championship": Shape((), 14, 1, knockouts=False),
    "Ranji Trophy": _INDIA, "Vijay Hazare Trophy": _INDIA, "Syed Mushtaq Ali Trophy": _INDIA._replace(second="Super League"),
    "Sheffield Shield": Shape((6,), 10, 2), "Marsh One-Day Cup": Shape((6,), 7, 2),
    "Plunket Shield": Shape((6,), 8, 1, knockouts=False), "Ford Trophy": Shape((6,), 10, 3), "Super Smash": Shape((6,), 10, 3),
    "Quaid-e-Azam Trophy": Shape((10,), 9, 2), "Pakistan Cup": Shape((5, 5), 4, 2), "National T20 Cup (Pakistan)": Shape((5, 5), 4, 2),
    "CSA 4-Day Series · Division 1": Shape((8,), 7, 2), "CSA 4-Day Series · Division 2": Shape((7,), 6, 2),
    "CSA One-Day Cup · Division 1": Shape((8,), 7, 3), "CSA One-Day Cup · Division 2": Shape((8,), 7, 3),
    "CSA T20 Challenge": Shape((8,), 7, 4), "CSA T20 Knock-Out": Shape((7,), 6, 4),
    "West Indies Championship": Shape((6,), 3, 3), "Super50 Cup": Shape((6,), 5, 2),
    "Logan Cup": Shape((5,), 8, 1, knockouts=False), "Pro50 Championship": Shape((5,), 8, 2), "Domestic T20 Competition": Shape((5,), 8, 2),
    "Inter-Provincial Championship": Shape((4,), 6, 1, knockouts=False), "Inter-Provincial Cup": Shape((4,), 6, 1, knockouts=False),
    "Inter-Provincial Trophy": Shape((4,), 12, 1, knockouts=False),
}


def is_second(stage) -> bool:
    """Is this the game's name for a second group stage ("Super Eight"), or a table of one ("Super Eight · Group 1")?"""
    return bool(SECOND.match(str(stage)))


def seconds(matches: pd.DataFrame) -> pd.Series:
    """Which of these league games belong to a second group stage."""
    return matches.stage.fillna("").astype(str).str.match(SECOND)


def way(stage: str) -> tuple[int, int, int, int] | None:
    """(sides, tables, games each, how many go on from each) of a second stage; None for one the site doesn't know."""
    return WAYS.get(str(stage).split(" · ")[0].strip().lower())


def brings(stage: str) -> bool:
    return str(stage).split(" · ")[0].strip().lower() in BRINGS


def who_met(matches: pd.DataFrame) -> list[set]:
    """The sides in the sets that have met each other, however far apart ("A v B, B v C" is one set), the set with the first match first."""
    parent: dict = {}

    def find(t):
        parent.setdefault(t, t)
        while parent[t] != t:
            parent[t] = parent[parent[t]]
            t = parent[t]
        return t

    for h, a in zip(matches.home, matches.away):
        parent[find(h)] = find(a)
    sets: dict = {}
    for t in sorted(parent):
        sets.setdefault(find(t), set()).add(t)
    return sorted(sets.values(), key=lambda s: matches[matches.home.isin(s) | matches.away.isin(s)].date.min())


def halves(through: list[tuple[str, str]], met) -> list[tuple[set, set]]:
    """The two tables of four a Super Eight (or Super League) can still have: each has one side of every group, two winners and two runners-up; the
    draw itself isn't on the scorecards, but `met`, the pairs that have played, rule tables out. `through`: each group's (winner, runner-up)."""
    out = []
    for j in (1, 2, 3):
        a = {w if g in (0, j) else r for g, (w, r) in enumerate(through)}
        b = {r if g in (0, j) else w for g, (w, r) in enumerate(through)}
        if all((x in a) == (y in a) for x, y in met):
            out.append((a, b))
    return out


def standing(career, group: Group) -> list[str]:
    """A table's sides, best first (every one of its members: those without a game yet last)."""
    from .tables import table_of
    if group.games.empty:
        return sorted(group.members)
    t = table_of(career, group)
    return list(t.team) + sorted(group.members - set(t.team))


def went_through(career, first: list[Group], seen: set, places: int) -> list[list[str]]:
    """Who went through from each group (the plate group apart), best first: those `seen` in the next stage, and while some haven't played there yet, the
    best placed of the others."""
    out = []
    for g in first:
        if g.label == PLATE:
            continue
        order = standing(career, g)
        on = [t for t in order if t in seen]
        on += [t for t in order if t not in seen][:max(places - len(on), 0)]
        out.append(sorted(on, key=order.index))
    return out


def own_table(career, league: pd.DataFrame, label: str, members, first: list[Group] | None = None) -> Group:
    """One table of a season by its name and its sides: the games of its own stage, and for a Super Six the games brought along."""
    two = seconds(league)
    if not is_second(label):
        own = league[~two]
        return Group(label, own[own.home.isin(members) | own.away.isin(members)], set(members))
    own, early = league[two], league[~two]
    own = own[own.home.isin(members) | own.away.isin(members)]
    name = str(label).split(" · ")[0]
    if not brings(name) or early.empty:
        return Group(label, own, set(members), name)
    first = [Group(*g) for g in _first(early)] if first is None else first
    keep = [set(x) for x in went_through(career, first, set(members), way(name)[0] // max(sum(g.label != PLATE for g in first), 1))]
    along = early[[any(h in k and a in k for k in keep) and (h in members or a in members) for h, a in zip(early.home, early.away)]]
    return Group(label, pd.concat([along, own]).sort_values("date", kind="stable"), set(members), name, frozenset(along.match_id))


def _first(early: pd.DataFrame):
    from .tables import _groups
    return _groups(early)


def _plate(groups: list[Group], event: str, competition: str, finalists: set) -> list[Group]:
    """The groups with the plate group under its own name, last, and the others lettered without it: the one whose sides played the Plate Final
    (`finalists`), or the one with the plate's own number of sides once every group is whole. As they are when there's none, or it can't be told yet."""
    game = known(event, competition)
    label = next((g.label for g in groups if finalists and finalists <= g.members), "")
    if not label and game and game.plate and sorted(len(g.members) for g in groups) == sorted((*game.sizes, game.plate)):
        label = next(g.label for g in groups if len(g.members) == game.plate)
    if not label:
        return groups
    letters, out = iter("ABCDEFGHIJKLMNOPQRSTUVWXYZ"), []
    for g in groups:
        if g.label != label:
            out.append(g._replace(label=f"Group {next(letters)}") if re.fullmatch(r"Group [A-Z]", g.label) else g)
    return out + [g._replace(label=PLATE) for g in groups if g.label == label]


def split(career, league: pd.DataFrame, finalists: set = frozenset()) -> list[Group]:
    """A season's league games (no knockouts) as its tables: the second stage's first when it has begun, then the groups'. (`finalists`: the sides of
    its Plate Final, for a competition whose plate group the site doesn't know.)"""
    if league.empty:
        return []
    two = seconds(league)
    first = [Group(*g) for g in _first(league[~two])] if (~two).any() else []
    if len(first) > 2:
        first = _plate(first, league.event.iloc[0], league.competition.iloc[0], finalists)
    if not two.any():
        return first
    s = league[two]
    name = str(s.stage.mode().iloc[0])
    seen, w = set(s.home) | set(s.away), way(name)
    parts = who_met(s)
    if (w and w[1] == 1) or len(parts) == 1 or any(len(p) < 3 for p in parts):
        parts = [seen]
        elite = [g for g in first if g.label != PLATE]
        if w and w[1] == 2 and len(seen) == w[0] and len(elite) == 4:
            # (too few games yet to tell its two tables apart by who has met whom: by the draw's own rule, once that leaves only one way)
            can = halves([tuple(t[:2]) for t in went_through(career, elite, seen, 2)], list(zip(s.home, s.away)))
            if len(can) == 1 and can[0][0] | can[0][1] == seen:
                parts = sorted(can[0], key=lambda p: (s[s.home.isin(p) | s.away.isin(p)].date.min(), min(p)))
    return [own_table(career, league, name if len(parts) == 1 else f"{name} · Group {i}", p, first) for i, p in enumerate(parts, 1)] + first


def _whole(groups: list) -> bool:
    """Do the cards hold the whole of the league: has nearly everybody met everybody in their own group? One side's games only (a career that holds nobody else's), or a handful of a
    season's cards with the final among them, don't show how the competition is played (25 December: from six of an IPL's games "2 each")."""
    pairs = met = 0
    for g in groups:
        there = {frozenset(x) for x in zip(g.games.home, g.games.away) if x[0] in g.members and x[1] in g.members}
        pairs, met = pairs + len(g.members) * (len(g.members) - 1) // 2, met + len(there)
    return met >= 0.9 * pairs


def read(career, season: pd.DataFrame, partly: bool = False) -> Shape | None:
    """The shape of one season as its own cards show it; None when they don't show a whole one (`partly`: what can be read all the same)."""
    ko = season[season.knockout.astype(bool)]
    league = season[~season.knockout.astype(bool)]
    if league.empty:
        return None
    pf = ko[ko.stage == "Plate Final"]
    tables = split(career, league, set(pf.home) | set(pf.away))
    first, second = [g for g in tables if not g.stage], league[seconds(league)]
    if not first:
        return None
    plate = next((g for g in first if g.label == PLATE), None)
    elite = [g for g in first if g is not plate]
    if not partly and (not (ko.stage == "Final").any() or not _whole(elite)):
        return None
    per = pd.concat([pd.concat([g.games.home, g.games.away]) for g in elite]).value_counts().reindex(sorted(set().union(*[g.members for g in elite])))
    main = ko[ko.stage != "Plate Final"]
    onto = second if len(second) else main
    on = set(onto.home) | set(onto.away)
    places = max(1, len(on) // len(elite)) if on else 0
    return Shape(tuple(len(g.members) for g in elite), int(per.median()), places,
                 max(len(on) - places * len(elite), 0) if len(elite) > 1 and not len(second) else 0, str(second.stage.mode().iloc[0]) if len(second) else "",
                 len(plate.members) if plate else 0, True)


def known(event: str, competition: str = "") -> Shape | None:
    return GAME.get(event) or GAME.get(competition)


def shape(career, event: str, season: str) -> Shape:
    """How a competition is played in this season: as its own cards show once its final is among them, else as the last season with one did, else the game's own
    way, else what an earlier part of a season shows, else a guess from this season's games so far. (What the cards show always comes before the game's usual way.)"""
    from .keep import on_career
    return on_career(career, ("shape", event, str(season)), lambda: _shown(career, event, season, _shape(career, event, season)))


def knocked(season: pd.DataFrame) -> set[str]:
    """The sides seen in a season's knockouts so far (the plate's own final apart)."""
    ko = season[season.knockout.astype(bool) & (season.stage != "Plate Final")]
    return set(ko.home) | set(ko.away)


def over(career, event: str, season: str) -> bool:
    """Is its league stage over: its knockouts have begun, or a later season of it has (one that was never finished on the cards stays as it was), or the
    career has gone on long past its last match."""
    from .tables import long_over
    m = career.matches[career.matches.event == event]
    return bool(m[m.season == season].knockout.any()) or season != max(m.season, default=season) or long_over(career, m[m.season == season])


def _shown(career, event: str, season: str, s: Shape) -> Shape:
    """The shape with as many places as its own knockouts show, when more sides are in them than the shape lets through: a season with games missing from the cards is read by the game's
    usual way, and four semi-finalists from a group that lets two through left the champions out of their own race (29 December)."""
    m = career.matches[(career.matches.event == event) & (career.matches.season == season)]
    on = knocked(m)
    league = m[~m.knockout.astype(bool)]
    if not on or league.empty or seconds(league).any():
        return s
    n = max(len([g for g in split(career, league) if g.label != PLATE]), 1)
    # (knockouts on the cards and not one game of a second group stage: they followed the groups; the race waited for a Super League nobody played, and had no chance of the title to show, 30 December)
    direct = bool(s.second)
    s = s._replace(second="")
    have, stages = 0 if direct else s.places * n + (s.extra if n > 1 else 0), set(m.stage[m.knockout.astype(bool)])
    # (what the rounds already tell, with only one of their games played: two sides aren't what a semi-final is played by; 30 December: "2 go through" on the evening of the first)
    least, usual = next(((a, b) for k, a, b in (("Quarter-final", 5, 8), ("Semi-final", 3, 4), ("Qualifier 1", 4, 4), ("Eliminator", 3, 3)) if k in stages), (0, 0))
    want = max(len(on), usual if have < least else 0)
    if want <= have:
        return s
    return s._replace(places=want // n, extra=want % n if n > 1 else 0)


def _shape(career, event: str, season: str) -> Shape:
    from .tables import LIMITED
    m = career.matches[career.matches.event == event]
    now = m[m.season == season]
    game = known(event, m.competition.iloc[0] if len(m) else "")
    knockouts = bool(m.knockout.any()) or (game.knockouts if game else bool(len(m) and m.format.isin(list(LIMITED)).all()
                                                                           and m.competition.iloc[0] not in ("Test", "ODI", "T20I")))
    if len(now):
        got = read(career, now)
        if got:
            return got
    before = sorted((s for s in m.season.unique() if s < season), reverse=True)
    for s in before:
        got = read(career, m[m.season == s])
        if got:
            return got
    if game and game.sizes:
        return game._replace(knockouts=knockouts)
    for s in before:
        got = read(career, m[m.season == s], partly=True)
        if got:
            return got._replace(knockouts=knockouts, places=got.places or (game.places if game else 4 if len(got.sizes) == 1 else 2))
    first = [g for g in split(career, now[~now.knockout.astype(bool)]) if not g.stage and g.label != PLATE] if len(now) else []
    sizes = tuple(len(g.members) for g in first)
    per = pd.concat([pd.concat([g.games.home, g.games.away]) for g in first]).value_counts() if first else pd.Series(dtype=int)
    games = int(max(per.max() if len(per) else 0, game.games if game else max(sizes, default=1) - 1))
    return Shape(sizes, games, game.places if game else 4 if len(first) <= 1 else 2, game.extra if game and len(first) > 1 else 0, "", 0, knockouts)

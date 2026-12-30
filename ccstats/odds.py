"""Title and playoff odds: the rest of a league season played out thousands of times.

Each remaining league game is decided by the two sides' current team ratings (the Elo on the Rankings page), with
the competition's own share of draws (first-class) or no results (rain, limited overs).  The scorecards don't hold
the fixture list, so the games still to play are worked out from how many league games each side plays in a season
(an earlier season of the same competition, or the game's own way: ccstats/shapes.py): the ones in your own schedule first, against the sides
it names (23 December), then who has met whom least so far.  Points follow
the competition's points table, ties on points go to more wins and then net run rate (which moves with each result, by the
margins this competition's games really have), and what follows is played the way the competition plays it: a World Cup's Super Eight or
Super Six and its semi-finals, the IPL's Qualifier 1 / Eliminator / Qualifier 2, The Hundred's eliminator, the Blast's
quarter-finals across the groups. Early in a season, when some sides haven't played yet or the groups can't be told apart, the
missing sides are the last season's and the groups are drawn several times over.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .rankings import win_chance
from .shapes import is_second

# (next: the chance of the stage that follows this table, where that isn't the knockouts yet: a World Cup's Super Eight; out: certain not to win it, whatever the games left bring)
ODDS_COLUMNS = ["group", "team", "played", "points", "left", "rating", "top", "playoffs", "title", "next", "out"]
DRAWS = 8            # how many ways the groups are drawn while they can't be told apart
# how far a side's real strength can lie from its rating (Elo points): in every run each side has a strength of its own around its rating, for all its games. Found
# 25 December from 63 seasons of a long career: sides' seasons swung 1.25 times as much as games decided one by one by the ratings would (56 to 70 points, wherever in the season it was measured);
# without it a favourite's chance of a place or the title came out too high
SPREAD = 60.0


def _rating_at(career, section: str, before: pd.Timestamp | None, elo: tuple | None = None) -> dict[str, float]:
    """Each side's team rating (Elo) after its last match before `before` (all matches when None).  `elo`: the
    section's (table, history) from rankings.team_elo, when already worked out."""
    from .rankings import ELO_START, team_elo
    table, hist = elo if elo is not None else team_elo(career, section)
    if before is None:
        return dict(zip(table.team, table.elo))
    h = hist[hist.date < before].sort_values("date", kind="stable")
    out = h.groupby("team").after.last().to_dict()
    for t in table.team:
        out.setdefault(t, ELO_START)
    return out


def _fixtures_left(teams: list[str], played: dict[str, int], games: int, met: dict[tuple, int], known=()) -> list[tuple[str, str]]:
    """The league games still to play: each side plays `games` in all: first the `known` ones (your schedule names them), then against the sides
    it has met least so far."""
    left = {t: max(games - played.get(t, 0), 0) for t in teams}
    met = dict(met)
    out = []
    for a, b in known:
        if left.get(a, 0) > 0 and left.get(b, 0) > 0:
            out.append((a, b))
            left[a] -= 1
            left[b] -= 1
            k = tuple(sorted((a, b)))
            met[k] = met.get(k, 0) + 1
    while True:
        open_ = [t for t in teams if left[t] > 0]
        if len(open_) < 2:
            break
        a = max(open_, key=lambda t: (left[t], t))
        rest = [t for t in open_ if t != a]
        b = min(rest, key=lambda t: (met.get(tuple(sorted((a, t))), 0), -left[t], t))
        out.append((a, b))
        left[a] -= 1
        left[b] -= 1
        k = tuple(sorted((a, b)))
        met[k] = met.get(k, 0) + 1
    return out


def _strength(elo: np.ndarray, who: np.ndarray) -> np.ndarray:
    """The strength of the side `who` in each simulation (elo: one for each side, or one row of them per simulation)."""
    return elo[who] if elo.ndim == 1 else elo[np.arange(len(who)), who]


def _beats(rng, elo: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Winners of knockout games between side indices a and b (one per simulation)."""
    p = win_chance(_strength(elo, a), _strength(elo, b))
    return np.where(rng.random(len(a)) < p, a, b)


def _seeded(order: list[tuple[np.ndarray, np.ndarray]], places: int, extra: int) -> list[np.ndarray]:
    """The knockout field in seed order, one array of side indices per seed: every group's winners (best record
    first), then the runners-up …, then the best `extra` of the next-placed sides.  order[g] = (sides in finishing
    order, their table keys) for group g, one row per simulation."""
    field = []
    for pos in range(places + (1 if extra else 0)):
        cols = [(o[:, pos], k[:, pos]) for o, k in order if o.shape[1] > pos]
        if not cols:
            break
        sides, keys = np.stack([c[0] for c in cols], axis=1), np.stack([c[1] for c in cols], axis=1)
        by = np.argsort(-keys, axis=1, kind="stable")
        sides = np.take_along_axis(sides, by, axis=1)
        take = sides.shape[1] if pos < places else min(extra, sides.shape[1])
        field += [sides[:, j] for j in range(take)]
    return field


def _title(rng, elo: np.ndarray, order: list[tuple[np.ndarray, np.ndarray]], places: int, extra: int = 0, semis: bool = False) -> np.ndarray:
    """The champion in each simulation (see _seeded for `order`). `semis`: four from one table play semi-finals (a World Cup), not page playoffs."""
    q = [o[:, :places] for o, _ in order]  # qualifiers, best first
    if len(order) == 1:
        s = q[0]
        if places == 1:
            return s[:, 0]
        if places == 2:
            return _beats(rng, elo, s[:, 0], s[:, 1])
        if places == 3:  # The Hundred: 2nd v 3rd, the winner meets the 1st in the final
            return _beats(rng, elo, s[:, 0], _beats(rng, elo, s[:, 1], s[:, 2]))
        if places == 4 and semis:  # 1st v 4th and 2nd v 3rd
            return _beats(rng, elo, _beats(rng, elo, s[:, 0], s[:, 3]), _beats(rng, elo, s[:, 1], s[:, 2]))
        if places == 4:  # page playoffs (IPL): Q1 1v2, Eliminator 3v4, Q2 loser of Q1 v Eliminator winner, final
            q1 = _beats(rng, elo, s[:, 0], s[:, 1])
            q1_loser = np.where(q1 == s[:, 0], s[:, 1], s[:, 0])
            q2 = _beats(rng, elo, q1_loser, _beats(rng, elo, s[:, 2], s[:, 3]))
            return _beats(rng, elo, q1, q2)
    if len(order) == 2 and places in (1, 2, 3, 4) and not extra:
        a, b = q
        if places == 1:
            return _beats(rng, elo, a[:, 0], b[:, 0])
        if places == 2:  # semi-finals across the groups
            return _beats(rng, elo, _beats(rng, elo, a[:, 0], b[:, 1]), _beats(rng, elo, b[:, 0], a[:, 1]))
        if places == 3:  # the One-Day Cup: 2nd v the other group's 3rd, and each winner waits for its own group's 2nd's game
            qa, qb = _beats(rng, elo, a[:, 1], b[:, 2]), _beats(rng, elo, b[:, 1], a[:, 2])
            return _beats(rng, elo, _beats(rng, elo, a[:, 0], qa), _beats(rng, elo, b[:, 0], qb))
        qf = [_beats(rng, elo, a[:, 0], b[:, 3]), _beats(rng, elo, b[:, 1], a[:, 2]),  # quarter-finals across groups
              _beats(rng, elo, b[:, 0], a[:, 3]), _beats(rng, elo, a[:, 1], b[:, 2])]
        return _beats(rng, elo, _beats(rng, elo, qf[0], qf[1]), _beats(rng, elo, qf[2], qf[3]))
    if len(order) == 4 and places == 2 and not extra:
        # the Ranji and Vijay Hazare Trophies: the groups in two pairs (which two the scorecards don't say, so drawn each time), each winner v the
        # other's runner-up; the semi-finals across the pairs
        win, run = _paired(rng, order)
        qf = [_beats(rng, elo, win[:, i], run[:, j]) for i, j in ((0, 1), (2, 3), (3, 2), (1, 0))]
        return _beats(rng, elo, _beats(rng, elo, qf[0], qf[1]), _beats(rng, elo, qf[2], qf[3]))
    # anything else (the Blast's three groups and two best thirds): seeded single elimination, best v worst, the top
    # seeds getting byes when the field isn't a power of two
    field = _seeded(order, places, extra)
    while len(field) > 1:
        size = 1 << (len(field) - 1).bit_length()
        byes = size - len(field)
        nxt = field[:byes]
        rest = field[byes:]
        nxt += [_beats(rng, elo, rest[i], rest[-1 - i]) for i in range(len(rest) // 2)]
        field = nxt
    return field[0]


def _paired(rng, order: list, pair: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """The winners and the runners-up of four groups, one column per group, the groups put in two pairs: (0, 1) and (2, 3) belong together. `pair`: which of the
    other three goes with the first group, when it's known; drawn for each simulation otherwise."""
    win, run = (np.stack([o[:, k] for o, _ in order], axis=1) for k in (0, 1))
    j = rng.integers(1, 4, len(win)) if pair is None else np.full(len(win), pair)
    rest = np.array([[0, 0, 0, 0], [0, 1, 2, 3], [0, 2, 1, 3], [0, 3, 1, 2]])[j]
    return np.take_along_axis(win, rest, axis=1), np.take_along_axis(run, rest, axis=1)


def _margins(career, section: str) -> np.ndarray:
    """How far apart the two sides' run rates were in each decided game of the competition (runs an over): how far one more result moves a net run rate."""
    from .analysis import nrr_innings
    from .keep import on_career

    def make():
        m = career.matches[(career.matches.section == section) & (career.matches.winner != "")]
        q = nrr_innings(career, m.match_id).groupby(["match_id", "team"])[["runs", "balls"]].sum().reset_index()
        q = q[q.balls > 0].merge(m[["match_id", "winner"]], on="match_id")
        q = q.assign(rate=q.runs / q.balls * 6)
        w, x = q[q.team == q.winner].set_index("match_id").rate, q[q.team != q.winner].groupby("match_id").rate.first()
        return (w - x).dropna().clip(lower=0.0).to_numpy()
    got = on_career(career, ("nrr_margins", section), make)
    return got if len(got) >= 30 else np.abs(np.random.default_rng(1).normal(1.0, 0.7, 400))     # (too few games: a white-ball game's usual margin)


class _Season:
    """What the odds need about one competition-season's league stage, worked out once: each side's points, wins,
    defeats and net run rate figures from each match (cumulated up to any date), its tables, and the ratings."""

    def __init__(self, career, event: str, season: str, games: int | None, places: int | None,
                 extra: int | None = None):
        from .analysis import nrr_innings
        from .rankings import team_elo
        from .shapes import GAME, PLATE, Group, brings, halves, knocked, over, own_table, seconds, shape, split, way, went_through
        from .tables import LIMITED, draw_leads, points_rule, side_points
        self.career, self.event, self.season = career, event, season
        self.m = career.matches[(career.matches.event == event) & (career.matches.season == season)]
        self.league = self.m[~self.m.knockout].sort_values(["date", "match_id"])
        self.ok = not self.league.empty
        if not self.ok:
            return
        r0 = self.league.iloc[0]
        self.comp, self.fmt, self.section = r0.competition, r0.format, r0.section
        self.limited = self.fmt in LIMITED
        _, pts = points_rule(self.comp, self.fmt)
        self.by_points = bool(pts)
        self.win_pts = pts.get("win", 1) if pts else 1
        self.most_pts = pts.get("bonus_win", self.win_pts) if pts else 1          # (a Ranji win by an innings is worth 7, not 6)
        self.other_pts = (pts.get("nr", 0) if self.limited else pts.get("draw", 0)) if pts else 0
        self.shape = s = shape(career, event, season)
        self.knockouts = s.knockouts
        tables = split(career, self.league)
        self.first = [g for g in tables if not g.stage]
        self.plate = next((g.label for g in self.first if g.label == PLATE), "")
        self.elite = [g for g in self.first if g.label != PLATE]
        # is every side of the season on the cards, in groups that can be told apart? (a season long over is as it is)
        self.over = over(career, event, season)
        self.on = knocked(self.m)          # (who went through, once the knockouts are on the cards)
        # (a side in the knockouts was in the league too, though not one of its league games is on the cards: without it the place it had went to a side that was out, which then
        # "could still win it", 30 December)
        unseen = sorted(self.on - {t for g in self.first for t in g.members})
        if unseen and not seconds(self.league).any() and not s.second:
            for i, g in enumerate(self.first):
                if g.label != PLATE and unseen:
                    room = max(s.places + bool(s.extra) - len(self.on & set(g.members)), 0) if len(self.elite) > 1 else len(unseen)
                    self.first[i] = g._replace(members=set(g.members) | set(unseen[:room]))
                    unseen = unseen[room:]
            self.elite = [g for g in self.first if g.label != PLATE]
        self.known_draw = (self.over or not (event in GAME or self.comp in GAME or len(set(career.matches[career.matches.event == event].season)) > 1)
                           or (sorted(len(g.members) for g in self.elite) == sorted(s.sizes) and bool(self.plate) == bool(s.plate)))
        # the second group stage: its tables as they are, or the ways they can still be
        two = seconds(self.league)
        self.second_from = self.league.date[two].min() if two.any() else None
        name = str(self.league.stage[two].mode().iloc[0]) if two.any() else s.second
        self.second = name
        self.way = way(name) if name else None
        self.pair = None
        self.ways: list[list[Group]] = []       # the second stage's tables, each way the draw can still have been
        self.reached: set[str] = set()          # (the sides seen in it)
        if two.any():
            seen = self.reached = set(self.league.home[two]) | set(self.league.away[two])
            now = [g for g in tables if g.stage]
            if self.way is None:
                self.way = (len(seen), len(now), max(len(g.members) for g in now) - 1, 2 if len(now) > 1 else 4)
            on = went_through(career, self.elite, seen, self.way[0] // max(len(self.elite), 1))
            if len(now) == self.way[1] and sum(len(g.members) for g in now) == self.way[0]:
                self.ways = [now]
            elif self.way[1] == 1:
                self.ways = [[own_table(career, self.league, name, set().union(*on), self.first)]]
            elif len(on) == 4:
                met = list(zip(self.league.home[two], self.league.away[two]))
                self.ways = [[own_table(career, self.league, f"{name} · Group {i}", x, self.first) for i, x in enumerate(half, 1)]
                             for half in halves([tuple(x[:2]) for x in on], met)] or [now]
            else:
                self.ways = [now]
            if len(on) == 4 and self.way[1] == 2 and len(self.ways) == 1 and len(self.ways[0]) == 2:
                side = next((g.members for g in self.ways[0] if on[0][0] in g.members), set())
                self.pair = next((j for j in (1, 2, 3) if on[j][0] in side), None)
        elif self.way is None and name:
            self.second = ""
        self.brings = brings(name) if name else False
        self.named = [[(g.label, g.names(), False) for g in tables] for tables in self.ways]
        # games each, places and extra ones: what the page asks for goes for the stage being played now
        stage = "second" if two.any() else "first"
        self.rules = {"first": [s.games, s.places if self.knockouts else 1, s.extra if self.knockouts and len(self.elite) > 1 else 0],
                      "second": [self.way[2], self.way[3], 0] if self.way else [0, 0, 0]}
        if games:
            self.rules[stage][0] = int(games)
        if places and self.knockouts:
            self.rules[stage][1] = int(places)
        if extra is not None and self.knockouts and stage == "first" and len(self.elite) > 1:
            self.rules[stage][2] = int(extra)
        sec = career.matches[career.matches.section == self.section]
        self.other = float((sec.result_type == ("no result" if self.limited else "draw")).mean()) if len(sec) else 0.0
        self.lead_pts = max(pts.get("draw_lead", 0) - self.other_pts, 0) if pts and not self.limited else 0
        won = sec[sec.result_type == "win"]
        self.big = float((won.innings_win.astype(bool) | (won.margin_wickets == 10)).mean()) if self.lead_pts and len(won) else 0.0
        self.elo = team_elo(career, self.section)
        self.margins = _margins(career, self.section) if self.limited else np.zeros(1)
        # each side's share of each league match, as the league table counts it (tables.league_tables)
        leads = draw_leads(career, self.league.match_id)
        nrr = nrr_innings(career, self.league.match_id) if self.limited else pd.DataFrame(columns=["match_id", "team"])
        nf = nrr.groupby(["match_id", "team"])[["runs", "balls"]].sum() if len(nrr) else None
        rows = []
        for r in self.league.itertuples():
            so = self.limited and r.result_type == "tie" and r.tiebreak_winner != ""
            for team, opp in ((r.home, r.away), (r.away, r.home)):
                win = r.winner == team or (so and r.tiebreak_winner == team)
                loss = r.winner == opp or (so and r.tiebreak_winner == opp)
                p = side_points(r, team, pts, self.limited, leads)
                f = nf.loc[(r.match_id, team)] if nf is not None and (r.match_id, team) in nf.index else None
                a = nf.loc[(r.match_id, opp)] if nf is not None and (r.match_id, opp) in nf.index else None
                rows.append((r.match_id, r.date, team, opp, 1, int(win), int(loss), p,
                             float(f.runs) if f is not None else 0.0, float(f.balls) if f is not None else 0.0,
                             float(a.runs) if a is not None else 0.0, float(a.balls) if a is not None else 0.0, int(f is not None and a is not None)))
        self.parts = pd.DataFrame(rows, columns=["match_id", "date", "team", "opponent", "played", "won", "lost",
                                                 "points", "rf", "bf", "ra", "ba", "rated"])

    def begun(self, before: pd.Timestamp | None) -> bool:
        """Is the second group stage being played (by then)?"""
        return self.second_from is not None and (before is None or self.second_from < before)

    def standing(self, group, before: pd.Timestamp | None = None) -> pd.DataFrame:
        """One table from its games before `before`: every side of it, and what each has so far (rated: its games that count in net run rate)."""
        p = self.parts[self.parts.match_id.isin(set(group.games.match_id)) & self.parts.team.isin(group.members)]
        if before is not None:
            p = p[p.date < before]
        cols = ["rf", "bf", "ra", "ba", "rated"]
        s = p.groupby("team")[["played", "won", "lost", "points"]].sum().join(p[~p.match_id.isin(group.brought)].groupby("team")[cols].sum())
        s = s.reindex(sorted(group.members)).fillna(0.0)
        s["nrr"] = ((s.rf / s.bf.where(s.bf > 0) - s.ra / s.ba.where(s.ba > 0)) * 6).fillna(0.0) if self.limited else 0.0
        s = s.rename_axis("team").reset_index().assign(group=group.label)
        return s.astype(dict(played=int, won=int, lost=int, rated=int))[["group", "team", "played", "won", "lost", "points", "nrr", "rated"]]

    def table(self, before: pd.Timestamp | None = None) -> pd.DataFrame:
        """The tables of the stage being played (every side in its group) from the league games before `before`."""
        return pd.concat([self.standing(g, before) for g in (self.ways[0] if self.begun(before) else self.first)], ignore_index=True)

    def to_play(self, groups: list, played: dict[str, int], games: int, met: dict, known, league: pd.DataFrame, before) -> list[tuple[str, str]]:
        """The league games still to come: in a season long over the ones that really followed (one that was washed out without a scorecard isn't played after all);
        otherwise worked out from the games each side has in all, in its own group and, where a side plays more than whole rounds of it, against the others' (the Blast)."""
        if before is not None and self.over:
            later = self.league[(self.league.date >= before)]
            return [(a, b) for a, b, s in zip(later.home, later.away, later.stage) if not (self.second_from is not None and is_second(s))]
        out, more, sides = [], {}, [sorted(g) for _, g, plate in groups if not plate]
        inside = {t: 0 for _, g, _ in groups for t in g}
        for _, g, _ in groups:
            own = league[league.home.isin(g) & league.away.isin(g)]
            for t, n in pd.concat([own.home, own.away]).value_counts().items():
                inside[t] = int(n)
        for _, g, plate in groups:
            n = len(g) - 1
            full = n if plate else games
            if not plate and len(sides) > 1 and n and full > n and full % n:        # (whole rounds of its own group, the rest against the others)
                more |= {t: full - full // n * n - (played[t] - inside[t]) for t in g}
                full = full // n * n
                out += _fixtures_left(g, inside, full, met, known)
            else:
                out += _fixtures_left(g, played, full, met, known)
        return out + (_cross_left(sides, more, met, known) if more else [])

    def draws(self, league: pd.DataFrame, known, rng) -> list[tuple[list[tuple[str, list[str], bool]], list[str]]]:
        """The groups, each (name, its sides, the plate group?), and the sides nobody has seen yet: as the cards have them, or, while they don't show them all, DRAWS
        ways they can be (the pairs that have met, or that your schedule names, together; the sides still to come the last season's)."""
        if self.known_draw:
            return [([(g.label, g.names(), g.label == self.plate) for g in self.first], [])]
        from .shapes import who_met
        pairs = pd.DataFrame([*zip(league.home, league.away, league.date), *[(a, b, league.date.max()) for a, b in known]], columns=["home", "away", "date"])
        met = who_met(pairs)
        seen = set().union(*met)
        s = self.shape
        want = max(s.sides - len(seen), 0)
        m = self.career.matches
        old = m[(m.event == self.event) & (m.season < self.season) & ~m.knockout]
        old = old[old.season == old.season.max()] if len(old) else old
        pool = sorted((set(old.home) | set(old.away)) - seen)
        caps = [*s.sizes] + ([s.plate] if s.plate else [])
        out = []
        for _ in range(DRAWS):
            new = [str(x) for x in rng.permutation(pool)[:want]] if pool else []
            new += [f"\0{i}" for i in range(want - len(new))]
            left, groups = list(caps), [[] for _ in caps]
            for part in sorted((sorted(p) for p in met), key=lambda p: (-len(p), rng.random())) + [[x] for x in new]:
                fits = [i for i, n in enumerate(left) if n >= len(part)]
                i = int(rng.choice(fits)) if fits else int(np.argmax(left))
                groups[i] += part
                left[i] -= len(part)
            out.append(([(f"Group {i}", sorted(g), bool(s.plate) and i == len(caps) - 1) for i, g in enumerate(groups) if g], new))
        return out


def _cross_left(groups: list[list[str]], left: dict[str, int], met: dict[tuple, int], known) -> list[tuple[str, str]]:
    """The games still to play between sides of different groups (the Blast has two a side): those `known` first, then against the sides of the others met least."""
    of = {t: i for i, g in enumerate(groups) for t in g}
    left, met, out = dict(left), dict(met), []

    def take(a, b):
        out.append((a, b))
        left[a] -= 1
        left[b] -= 1
        k = tuple(sorted((a, b)))
        met[k] = met.get(k, 0) + 1
    for a, b in known:
        if of.get(a) != of.get(b) and left.get(a, 0) > 0 and left.get(b, 0) > 0:
            take(a, b)
    while True:
        # (from the two groups with the most still to play, so no group is left with games only among its own)
        open_ = [t for t in of if left.get(t, 0) > 0]
        much = [sum(max(left.get(t, 0), 0) for t in g) for g in groups]
        a = max(open_, key=lambda t: (much[of[t]], left[t], t), default=None)
        rest = [t for t in open_ if a is not None and of[t] != of[a]]
        if not rest:
            return out
        take(a, min(rest, key=lambda t: (-much[of[t]], met.get(tuple(sorted((a, t))), 0), -left[t], t)))


def _ranked(key: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(a table's columns in finishing order, their keys in that order), one row per simulation."""
    order = np.argsort(-key, axis=1, kind="stable")
    return order, np.take_along_axis(key, order, axis=1)


def _play_out(rng, S: _Season, elo: np.ndarray, sides: np.ndarray, tb: dict, pairs: list, each: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """The games left played out, one row per simulation. sides: the side indices in the columns; tb: what each column has so far (points, won, lost, nrr,
    rated, each one row per simulation); pairs: the games left, as columns. (each column's key, higher is better; the wins). `each`: filled with the
    points and the wins every column got from every other (a Super Six counts those among the sides that go through)."""
    sims = len(sides)
    pnt, wins, lost, rate, n = (tb[k].astype(float).copy() for k in ("points", "won", "lost", "nrr", "rated"))
    rate *= n
    for i, j in pairs:
        pa = (1 - S.other) * win_chance(_strength(elo, sides[:, i]), _strength(elo, sides[:, j]))
        u = rng.random(sims)
        a_won, b_won = u < pa, (u >= pa) & (u < 1 - S.other)
        neither = ~(a_won | b_won)
        win_pts, other_pts = (S.win_pts, S.other_pts) if S.by_points else (1, 0)
        ahead = big = None
        if S.lead_pts:      # the Ranji Trophy's points: a draw is worth more to the side with the first-innings lead, and a big win more than a win
            ahead, big = rng.random(sims) < pa / max(1 - S.other, 1e-9), rng.random(sims) < S.big
        for x, y, won in ((i, j, a_won), (j, i, b_won)):
            got = np.where(won, win_pts, np.where(neither, other_pts, 0))
            if ahead is not None:
                got = got + won * big * (S.most_pts - win_pts) + neither * (ahead if x == i else ~ahead) * S.lead_pts
            pnt[:, x] += got
            if each is not None:
                each[0][:, x, y] += got
                each[1][:, x, y] += won
        wins[:, i] += a_won
        wins[:, j] += b_won
        lost[:, i] += b_won
        lost[:, j] += a_won
        if S.limited:  # each result moves both sides' net run rate, by a margin this competition's games really have
            by = S.margins[rng.integers(len(S.margins), size=sims)] * (a_won * 1.0 - b_won)
            rate[:, i] += by
            rate[:, j] -= by
            n[:, i] += ~neither
            n[:, j] += ~neither
    rate = np.divide(rate, n, out=np.zeros_like(rate), where=n > 0)
    # the table's order: points (or wins), then wins, then net run rate (limited overs), then fewest defeats
    return pnt * 1e9 + wins * 1e6 + (np.clip(rate, -400, 400) * 1e3 if S.limited else 0) - lost + rng.random(pnt.shape) * 1e-3, wins


def _onward(rng, S: _Season, elo: np.ndarray, orders: list, each: list) -> tuple[list[np.ndarray], np.ndarray] | None:
    """From the groups through the second stage: (who reaches the knockouts, the champion) in each simulation; None when the groups don't fill it."""
    size, tables, _, on = S.way
    k = size // len(orders)
    if k * len(orders) != size or any(o.shape[1] < k for o, _ in orders) or (tables == 2 and (len(orders) != 4 or k != 2)):
        return None
    sims = len(orders[0][0])
    if tables == 1:
        fields = [np.concatenate([o[:, :k] for o, _ in orders], axis=1)]
    else:
        win, run = _paired(rng, orders, S.pair)
        fields = [np.stack([win[:, 0], win[:, 1], run[:, 2], run[:, 3]], axis=1), np.stack([run[:, 0], run[:, 1], win[:, 2], win[:, 3]], axis=1)]
    done = []
    for x in fields:
        w = x.shape[1]
        tb = {c: np.zeros((sims, w)) for c in ("points", "won", "lost", "nrr", "rated")}
        pairs = [(i, j) for i in range(w) for j in range(i + 1, w)]
        if S.brings:
            pairs = [(i, j) for i, j in pairs if i // k != j // k]
            for g, (local, pts, won) in enumerate(each):     # (what each brings along: from the others of its group who came through)
                rows, top = np.arange(sims)[:, None, None], local[:, :k]
                tb["points"][:, g * k:(g + 1) * k] = pts[rows, top[:, :, None], top[:, None, :]].sum(axis=2)
                tb["won"][:, g * k:(g + 1) * k] = won[rows, top[:, :, None], top[:, None, :]].sum(axis=2)
        order, key = _ranked(_play_out(rng, S, elo, x, tb, pairs)[0])
        done.append((np.take_along_axis(x, order, axis=1), key))
    return [o[:, i] for o, _ in done for i in range(on)], _title(rng, elo, done, on, semis=True)


def _from_there(rng, S: _Season, elo: np.ndarray, ko: pd.DataFrame, before, seeds: list[int], idx: dict[str, int], sims: int) -> tuple[np.ndarray | None, set[int]]:
    """(the champion in each simulation, who can still win it) with the knockout games before `before` played as they were. With the final on the cards the games
    that followed are the ones on the cards, each side of one it won its way into (or, after a first qualifier, lost its way into) being whoever does so here. Without it
    they are the ones this kind of knockouts has: qualifiers and an eliminator, or round after round, the sides that haven't played yet (`seeds`: the field, best first) the best against the worst."""
    ko = ko[ko.home.isin(idx) & ko.away.isin(idx)].sort_values(["date", "round"], kind="stable")
    rows, one = list(ko.itertuples()), lambda i: np.full(sims, i)      # noqa: E731
    gone = [r for r in rows if r.date < before]

    kept: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    def went(r) -> tuple[np.ndarray, np.ndarray]:            # (who went through, who didn't: a draw or a washout whose next round isn't on the cards yet leaves it open)
        if r.match_id not in kept:
            a, b = one(idx[r.home]), one(idx[r.away])
            w = one(idx[r.through]) if r.through else np.where(rng.random(sims) < 0.5, a, b)
            kept[r.match_id] = w, np.where(w == a, b, a)
        return kept[r.match_id]

    def play(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        w = _beats(rng, elo, a, b)
        return w, np.where(w == a, b, a)

    fixed: set[int] = set()
    fin = next((r for r in reversed(rows) if r.stage == "Final"), None)
    if fin is not None:
        if fin in gone:
            return (one(idx[fin.through]), {idx[fin.through]}) if fin.through else (None, set())
        done: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for i, r in enumerate(rows):
            if r in gone:
                continue
            sides = []
            for t in (r.home, r.away):
                p = next((x for x in reversed(rows[:i]) if t in (x.home, x.away)), None)
                if p is None or p in gone:
                    fixed.add(idx[t])
                    sides.append(one(idx[t]))
                else:
                    sides.append(done[p.match_id][int(p.through != t if p.through else r.stage == "Qualifier 2")])
            done[r.match_id] = play(*sides)
        return done[fin.match_id][0], fixed
    # in progress: the field as the table has it, with everyone already seen in the knockouts in it
    seen = [idx[t] for r in rows for t in (r.home, r.away)]
    field = [i for i in seeds if i in seen] + [i for i in seeds if i not in seen][:max(len(seeds) - len(set(seen)), 0)] + sorted(set(seen) - set(seeds))
    field.sort(key=lambda i: seeds.index(i) if i in seeds else len(seeds))
    last = {r.stage: r for r in gone}
    if set(last) & {"Qualifier 1", "Eliminator", "Qualifier 2"}:
        free = [i for i in field if not any(i in (idx[r.home], idx[r.away]) for r in gone)]
        q1, el, q2 = (last.get(k) for k in ("Qualifier 1", "Eliminator", "Qualifier 2"))
        if len(field) < 4 and q1 is None:                    # (The Hundred: the first of the table waits in the final)
            w = went(el)[0]
            return play(one(free[0]), w)[0] if free else w, {*free[:1], *map(int, np.unique(w))}
        first = went(q1) if q1 else play(one(free.pop(0)), one(free.pop(0))) if len(free) > 1 else None
        second = went(el)[0] if el else play(one(free.pop(0)), one(free.pop(0)))[0] if len(free) > 1 else None
        if first and (second is not None or q2):
            third = went(q2)[0] if q2 else play(first[1], second)[0]
            out = {idx[t] for k, r in last.items() for t in (r.home, r.away) if k != "Qualifier 1" and r.through and t != r.through}
            return play(first[0], third)[0], set(field) - out
    lost = {idx[t] for r in gone for t in (r.home, r.away) if r.through and t != r.through}
    now = [r for r in gone if r.round == gone[-1].round]
    there = {idx[t] for r in now for t in (r.home, r.away)}
    before_it = {idx[t] for r in gone if r.round < gone[-1].round and not r.through for t in (r.home, r.away)}      # (one of these two is in this round: not known which)
    each = [went(r)[0] for r in now]
    wait = [i for i in field if i not in lost and i not in there and i not in before_it]
    each += [went(r)[0] for r in gone if r.round < gone[-1].round and not r.through and not {idx[r.home], idx[r.away]} & there]
    while len(wait) > 1:                                     # (this round's games still to come)
        each.append(play(one(wait.pop(0)), one(wait.pop()))[0])
    each += [one(i) for i in wait]
    while len(each) > 1:                                     # (who meets whom in the next one isn't on the cards: drawn each time)
        each = list(rng.permuted(np.stack(each, axis=1), axis=1).T) if len(each) > 2 else each
        each = [play(each[k], each[k + 1])[0] for k in range(0, len(each) - 1, 2)] + each[len(each) - len(each) % 2:]
    return each[0], set(field) - lost


def season_odds(career, event: str, season: str, games: int | None = None, places: int | None = None,
                sims: int = 4000, seed: int = 2026, before: pd.Timestamp | None = None, _s: _Season | None = None,
                extra: int | None = None, track: str | None = None, known=(), ko: pd.DataFrame | None = None) -> dict:
    """{table: one row per side (ODDS_COLUMNS, chances in %), knockouts, games, places, groups, state} for the
    league stage of one competition-season, and finish: {side: its chance (%) of finishing 1st, 2nd … in its table}.
    `before`: the odds as they stood before that date's games. `known`: games your schedule says are to come (ahead.known_games).
    `ko`: the season's knockout games (tables.knockouts), once one has been played before that date: the league is over, and the title is played for from there.
    state is "open" (odds worked out), "league over" (every league game played), or "none" (no league). onto: the name of the
    group stage that follows this one ("Super Eight"; "" when the knockouts do); unseen: how many sides haven't played yet."""
    from .tables import long_over
    S = _s or _Season(career, event, season, games, places, extra)
    empty = dict(table=pd.DataFrame(columns=ODDS_COLUMNS), knockouts=False, games=0, places=0, extra=0, groups=0,
                 state="none", onto="", stage="", unseen=0)
    if not S.ok:
        return empty
    league = S.league if before is None else S.league[S.league.date < before]
    if league.empty or not S.first:
        return empty
    second = S.begun(before)
    each_, go, more = S.rules["second" if second else "first"]
    onto = S.second if S.second and not second and ko is None else ""
    base = dict(empty, knockouts=S.knockouts, games=each_, places=go, extra=more, groups=len(S.ways[0]) if second else len(S.first),
                onto=onto, stage=S.second if second else "")
    # (a season with no knockouts on its cards is over too once the next has begun: a County Championship long won still had "20%" beside its champions, 29 December)
    if before is None and (S.on or season != max(career.matches[career.matches.event == event].season) or long_over(career, S.m)):
        return dict(base, state="league over")
    rating = _rating_at(career, S.section, before, S.elo)
    # each gap weighed by how well the ratings have predicted results in this competition (rankings.chance_scale,
    # 18 December: franchise leagues' ratings barely do, so their odds lean toward an open race)
    from .rankings import ELO_START, chance_scale
    w = chance_scale(career, S.section, before=before)["scale"]
    rating = {t: ELO_START + w * (v - ELO_START) for t, v in rating.items()}
    if before is not None:       # (as it stood then: the games that followed were on the fixture list already, only their results weren't known)
        later = S.league[S.league.date >= before]
        known = [*zip(later.home, later.away), *known]
    met: dict[tuple, int] = {}
    for h, a in zip(league.home, league.away):
        k = tuple(sorted((h, a)))
        met[k] = met.get(k, 0) + 1
    rng = np.random.default_rng(seed)
    if second:
        ways = [(named, []) for named in S.named]
        shown = pd.concat([S.standing(g, before) for g in S.ways[0]], ignore_index=True)
        if len(S.ways) > 1:
            shown = shown.assign(group=S.second)
    else:
        ways = S.draws(league, known, rng)
        shown = pd.concat([S.standing(g, before) for g in S.first], ignore_index=True)
    all_teams = list(shown.team) + sorted({t for groups, _ in ways for _, g, _ in groups for t in g} - set(shown.team))
    idx = {t: i for i, t in enumerate(all_teams)}
    usual = float(np.mean([rating[t] for t in shown.team if t in rating] or [ELO_START]))
    elo = np.array([rating.get(t, ELO_START if t[0] != "\0" else usual) for t in all_teams])
    n_all, runs = len(all_teams), max(sims // len(ways), 1)
    top, nxt, playoffs, title = (np.zeros(n_all) for _ in range(4))
    crowned, any_left = True, False
    still: set[int] = set()
    place = np.zeros((n_all, max(len(g) for groups, _ in ways for _, g, _ in groups)))
    left = dict.fromkeys(all_teams, 0)
    tracked: list[tuple[np.ndarray, np.ndarray]] = []
    from .shapes import Group
    for at, (groups, _) in enumerate(ways):
        strength = elo + rng.normal(0.0, SPREAD, (runs, n_all))
        through, orders, each = np.zeros((runs, n_all), dtype=bool), [], []
        reach = np.zeros((runs, n_all), dtype=bool)
        track_wins = None
        tbs, fx = [], []
        for no, (label, teams, plate) in enumerate(groups):
            g = S.ways[at][no] if second else Group(label, league[league.home.isin(teams) | league.away.isin(teams)], set(teams))
            tbs.append(S.standing(g, before))            # (its sides in name order, as `teams` is)
            if second:      # (each table is played once round; a Super Six only against the other group's three)
                gone = g.games if before is None else g.games[g.games.date < before]
                gone = {tuple(sorted(p)) for p in zip(gone.home, gone.away)}
                fx += [(a, b) for i, a in enumerate(teams) for b in teams[i + 1:] if (a, b) not in gone]
        if not second:
            fx = S.to_play(groups, {t: int(n) for tb in tbs for t, n in zip(tb.team, tb.played)}, each_, met, known, league, before)
        if ko is not None:
            fx = []
        any_left |= bool(fx) or bool(onto)
        tb = pd.concat(tbs, ignore_index=True)
        names = list(tb.team)
        loc = {t: i for i, t in enumerate(names)}
        sides = np.tile(np.array([idx[t] for t in names]), (runs, 1))
        have = {c: np.tile((tb.won if c == "points" and not S.by_points else tb[c]).to_numpy(dtype=float), (runs, 1)) for c in ("points", "won", "lost", "nrr", "rated")}
        heads = None
        if onto and S.brings:
            heads = np.zeros((2, runs, len(names), len(names)))
            p = S.parts if before is None else S.parts[S.parts.date < before]
            for x in p[p.team.isin(loc) & p.opponent.isin(loc)].itertuples():
                heads[0][:, loc[x.team], loc[x.opponent]] += x.points
                heads[1][:, loc[x.team], loc[x.opponent]] += x.won
        keys, wins = _play_out(rng, S, strength, sides, have, [(loc[a], loc[b]) for a, b in fx], heads)
        # (every league game played and the knockouts on the cards: those who are in them went through, whatever a game missing from the cards makes of the table)
        # (the same with the sides of a World Cup's Super Eight: a table level to the last run left out one that played in it, 30 December)
        on = S.reached if onto else S.on
        gone_on = np.array([1e12 if t in on else 0.0 for t in names]) if not fx and before is not None and len(on) >= go * len([g for g in groups if not g[2]]) + more else None
        if track in loc:   # how many of its games left the tracked side won in each run (for "what it needs")
            track_wins = wins[:, loc[track]] - float(tb.won.iloc[loc[track]])
        for t in names:
            left[t] = max(left[t], sum(1 for p in fx if t in p))
        for label, teams, plate in groups:
            n, cols = len(teams), [loc[t] for t in teams]
            order, key = _ranked(keys[:, cols])
            finish = order
            if gone_on is not None and not plate:
                order, key = _ranked(keys[:, cols] + gone_on[cols])
            if not plate:
                orders.append((np.take_along_axis(sides[:, cols], order, axis=1), key))
                each.append((order, heads[0][:, cols][:, :, cols], heads[1][:, cols][:, :, cols]) if heads is not None else None)
            rank, goes = np.empty_like(order), np.empty_like(order)
            rank[np.arange(runs)[:, None], finish] = np.arange(n)[None, :]
            goes[np.arange(runs)[:, None], order] = np.arange(n)[None, :]
            for i, t in enumerate(teams):
                (reach if plate else through)[:, idx[t]] |= goes[:, i] < go
                place[idx[t]] += np.bincount(rank[:, i], minlength=place.shape[1]) / runs
                top[idx[t]] += (rank[:, i] == 0).mean()
        if more:  # the best of the next-placed sides across the groups go through too
            for side in _seeded(orders, go, more)[go * len(orders):]:
                through[np.arange(runs), side] = True
        champ = None
        if onto:
            got = _onward(rng, S, strength, orders, each) if orders else None
            if got:
                for side in got[0]:
                    reach[np.arange(runs), side] = True
                champ = got[1]
        else:
            reach |= through
            if S.knockouts and orders and all(o.shape[1] >= go for o, _ in orders):
                if ko is None:
                    champ = _title(rng, strength, orders, go, more, semis=second)
                else:
                    champ, still = _from_there(rng, S, strength, ko, before, [int(x[0]) for x in _seeded(orders, go, more)], idx, runs)
        nxt += (through | reach if onto else reach).mean(axis=0)
        playoffs += reach.mean(axis=0)
        if champ is None:
            crowned = False
        else:
            title += np.bincount(champ, minlength=n_all) / runs
        if track_wins is not None:
            tracked.append((track_wins, (through | reach)[:, idx[track]]))
    top, nxt, playoffs, title = (x / len(ways) * 100 for x in (top, nxt, playoffs, title))
    place = place / len(ways) * 100
    rows = [dict(group=r.group, team=r.team, played=int(r.played), points=float(r.points if S.by_points else r.won), left=left[r.team], rating=float(elo[idx[r.team]]),
                 top=float(top[idx[r.team]]), playoffs=float(playoffs[idx[r.team]]) if S.knockouts else np.nan,
                 title=(float(title[idx[r.team]]) if crowned else np.nan) if S.knockouts else float(top[idx[r.team]]),      # (no knockouts: the top of the table are the champions)
                 next=float(nxt[idx[r.team]]) if onto else np.nan) for r in shown.itertuples()]
    if ko is None and any_left and fx:                       # (games left in this stage: out only when more sides than go through have more points already than it can still get)
        most = {r["team"]: r["points"] + r["left"] * S.most_pts for r in rows}
        for r in rows:
            r["out"] = sum(x["points"] > most[r["team"]] for x in rows if x["group"] == r["group"]) >= go + bool(more)
    else:
        for r in rows:
            r["out"] = idx[r["team"]] not in still if ko is not None else not (r["next"] if onto else r["playoffs"] if S.knockouts else r["title"]) > 0
    out = dict(base, table=pd.DataFrame(rows, columns=ODDS_COLUMNS), state="open" if any_left else "league over",
               finish={t: [float(x) for x in place[idx[t]]] for t in shown.team}, unseen=len(ways[0][1]))
    if tracked and S.knockouts:
        got, thr = np.concatenate([a for a, _ in tracked]), np.concatenate([b for _, b in tracked])
        out["path"] = {int(k): float(thr[got == k].mean() * 100) for k in np.unique(got)}
        out["path_runs"] = {int(k): int((got == k).sum()) for k in np.unique(got)}
    return out


def odds_with_change(career, event: str, season: str, games: int | None = None, places: int | None = None,
                     sims: int = 4000, extra: int | None = None, known=()) -> dict:
    """season_odds now, plus each side's change since before the latest day's league games (in points of %)."""
    S = _Season(career, event, season, games, places, extra)
    now = season_odds(career, event, season, games, places, sims, _s=S, known=known)
    if now["state"] != "open":
        return dict(now, change=None)
    days = sorted(S.league.date.unique())
    if len(days) < 2:
        return dict(now, change=None)
    then = season_odds(career, event, season, games, places, sims, before=pd.Timestamp(days[-1]), _s=S, known=known)
    if then["table"].empty:
        return dict(now, change=None)
    t0 = then["table"].set_index("team")
    col = "title" if now["table"].title.notna().any() else "top"
    change = {t: v - t0[col].get(t, np.nan) for t, v in zip(now["table"].team, now["table"][col])}
    return dict(now, change=change, change_of=col, since=pd.Timestamp(days[-1]))


def odds_history(career, event: str, season: str, games: int | None = None, places: int | None = None,
                 sims: int = 4000, extra: int | None = None, known=()) -> pd.DataFrame:
    """Each side's chances after every match day (date, team, top, playoffs, title, out), from the first to the last on the cards: the league's days, then
    the knockouts' (30 December: the race stood still from the last day of the league to the end), with the champion (or league winner) at 100% on the last once the
    season is decided. A side that is out stays in it at 0."""
    from .extras import honours
    from .tables import knockouts
    cols = ["date", "team", "top", "playoffs", "title", "out"]
    S = _Season(career, event, season, games, places, extra)
    if not S.ok:
        return pd.DataFrame(columns=cols)
    ko = knockouts(career, S.m.match_id)
    if len(ko):
        ko = ko[(ko.stage != "Plate Final") & (ko.date >= S.league.date.min())]
    days = sorted(set(S.league.date) | (set(ko.date) if len(ko) else set()))
    out: list[tuple] = []
    seen: dict[str, tuple] = {}
    if len(ko) and (ko.stage == "Final").any() and not ko.through[ko.stage == "Final"].iloc[-1] and not S.fmt == "Test":
        days = [d for d in days if d < ko.date[ko.stage == "Final"].iloc[-1]]            # (a washed-out final has no winner: the race stands as it was before it)
    for i, day in enumerate(days):
        nxt = pd.Timestamp(days[i + 1]) if i + 1 < len(days) else pd.Timestamp(day) + pd.Timedelta(days=1)
        # (the league over and the final on the cards: the sides that did go on, not the ones the table has: a scorecard may be missing from it)
        on = len(ko) and ((ko.date < nxt).any() or day >= S.league.date.max() and (ko.stage == "Final").any())
        r = season_odds(career, event, season, games, places, sims, before=nxt, _s=S, known=known, ko=ko if on else None)
        if r["state"] == "none":
            continue
        now = {x.team: (x.top, x.playoffs, x.title, bool(x.out)) for x in r["table"].itertuples()}
        # (a side that didn't reach the second group stage isn't in its tables)
        now |= {t: (0.0, 0.0 if S.knockouts else np.nan, 0.0, True) for t in seen if t not in now}
        seen |= now
        out += [(pd.Timestamp(day), t, *v) for t, v in now.items()]
    # a side that played on was never out before it: 0.01 where the table, a scorecard short, has it out (a finalist "out" three days before their final: 30 December)
    if len(ko) and S.knockouts:
        went = {*ko.home, *ko.away}
        out = [(d, t, a, max(b, 0.01), max(c, 0.01), False) if o and t in went and d < ko.date.min() else (d, t, a, b, c, o) for d, t, a, b, c, o in out]
    # the season decided: the champion (or the league winner) at 100%
    h = honours(career)
    h = h[(h.section == event) & (h.season == season) & ~h.how.str.contains("so far")]
    if len(h) and out:
        champs, end = set(h.champion_teams.iloc[0]), out[-1][0]
        top = S.knockouts and len(ko) > 0
        out = [(d, t, a if top else 100.0 * (t in champs), b, 100.0 * (t in champs), t not in champs) if d == end else (d, t, a, b, c, o) for d, t, a, b, c, o in out]
    return pd.DataFrame(out, columns=cols)

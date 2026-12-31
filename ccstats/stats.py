"""Player and team statistics from a career's tables.

Everything is worked out for a *scope*: the set of matches the user picked
(one competition, one format, a season, a team, home or away).  Averages
used as baselines - "the average batter", "the average bowler" - always come
from the same scope, so an IPL ranking is measured against the IPL.
"""

from __future__ import annotations

import re
import weakref
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .competitions import FIRST_CLASS, HUNDRED, LIST_A, ODI, T20, T20I, TEST

KIND = {TEST: "multi", FIRST_CLASS: "multi", ODI: "one", LIST_A: "one", T20: "t20", T20I: "t20", HUNDRED: "t20"}
WICKET_VALUE = {"t20": 8, "one": 14}  # runs a wicket is worth when turning wickets into runs saved
BALL_QUOTA = {T20: 120, T20I: 120, HUNDRED: 100, ODI: 300, LIST_A: 300}


# --------------------------------------------------------------------------- #
# Scope
# --------------------------------------------------------------------------- #


@dataclass
class Scope:
    sections: list[str] = field(default_factory=list)  # empty = any; normally exactly one
    competitions: list[str] = field(default_factory=list)  # empty = any
    formats: list[str] = field(default_factory=list)
    seasons: list[str] = field(default_factory=list)
    team: str = ""
    venue: str = "all"  # all / home / away / neutral (from `team`'s point of view)
    opponent: str = ""
    stages: str = "all"  # all / league / knockout
    positions: list[int] = field(default_factory=list)  # batting positions to count (empty = all); batting only
    events: list[str] = field(default_factory=list)  # competitions as run, e.g. "ODI World Cup" (empty = any)
    # row filters: which players' rows count (the matches stay the same, so the average player is still the section's)
    teams: list[str] = field(default_factory=list)  # only rows for these teams (empty = any)
    venues: list[str] = field(default_factory=list)  # home / away / neutral, from the player's own team (empty = any)
    how_out: list[str] = field(default_factory=list)  # batting only: innings ending this way ("not out" included)
    opponents: list[str] = field(default_factory=list)  # only rows against these teams (empty = any) (stage 5)
    result: str = ""  # only rows in matches the player's side "won", "lost", or was "chasing" in (stage 5)
    innings: list[int] = field(default_factory=list)  # only these innings of the match, 1-4 (empty = any); the baseline too
    only: tuple = ()  # only these matches (empty = any): an April-to-March year of one competition, when formats are ticked together

    def match_ids(self, matches: pd.DataFrame) -> pd.Index:
        m = matches
        if self.only:
            m = m[m.match_id.isin(set(self.only))]
        if self.sections:
            m = m[m.section.isin(self.sections)]
        if self.competitions:
            m = m[m.competition.isin(self.competitions)]
        if self.events:
            m = m[m.event.isin(self.events)]
        if self.formats:
            m = m[m.format.isin(self.formats)]
        if self.seasons:
            m = m[m.season.isin(self.seasons)]
        if self.stages != "all":
            m = m[m.knockout == (self.stages == "knockout")]
        if self.team:
            m = m[(m.home == self.team) | (m.away == self.team)]
            if self.venue == "home":
                m = m[(m.home == self.team) & ~m.neutral]
            elif self.venue == "away":
                m = m[(m.away == self.team) & ~m.neutral]
            elif self.venue == "neutral":
                m = m[m.neutral]
            if self.opponent:
                m = m[(m.home == self.opponent) | (m.away == self.opponent)]
        return pd.Index(m.match_id)


def counts_fielding(career) -> bool:
    """Whether catches and stumpings count in this career's figures. The new site leaves fielding out of everything
    (your decision of 14 November: nothing shown, and nothing counted in marks, impact or MVP points); it marks the
    careers it opens with count_fielding = False. The old site counts them as before."""
    return bool(getattr(career, "count_fielding", True))


def fielding_credits(career, ids) -> pd.DataFrame:
    """The catches and stumpings credited to a player in these matches, for figures that count them: none when the
    career doesn't count fielding (see counts_fielding). Who keeps wicket is still read from the stumpings
    themselves, quietly."""
    f = career.fielding
    f = f[f.match_id.isin(ids) & f.resolved]
    return f if counts_fielding(career) else f.iloc[:0]


def venue_of(rows: pd.DataFrame, matches: pd.DataFrame) -> pd.Series:
    """home / away / neutral for each row (batting, bowling or fielding), from that row's team."""
    info = matches.set_index("match_id")[["home", "neutral"]]
    home = rows.match_id.map(info.home)
    neutral = rows.match_id.map(info.neutral).fillna(False).astype(bool)
    return pd.Series(np.where(neutral, "neutral", np.where(rows.team == home, "home", "away")), index=rows.index)


def _own_rows(df: pd.DataFrame, scope: "Scope", matches: pd.DataFrame) -> pd.DataFrame:
    """The players' own rows kept by the stage 5 row filters (against chosen opponents; in wins, defeats or chases).
    Like the team filter, these leave the average player as the whole selection's."""
    if scope.opponents and len(df):
        df = df[df.opposition.isin(scope.opponents)]
    if scope.result and len(df):
        mm = matches.set_index("match_id")
        if scope.result == "won":
            df = df[df.match_id.map(mm.winner) == df.team]
        elif scope.result == "lost":
            df = df[df.match_id.map(mm.loser) == df.team]
        elif scope.result == "chasing":   # the player's side batted second
            df = df[(df.match_id.map(mm.batted_first) != df.team) & df.match_id.map(mm.batted_first).astype(bool)]
    return df


def _rows(df: pd.DataFrame, scope: "Scope", matches: pd.DataFrame) -> pd.DataFrame:
    """Rows kept by the scope's venue filter (this one changes the average player too)."""
    if scope.venues and len(df):
        df = df[venue_of(df, matches).isin(scope.venues)]
    return df


POSITION_GROUPS = {"Openers (1–2)": [1, 2], "No. 3": [3], "4 and 5": [4, 5], "6 and 7": [6, 7],
                   "8 to 11": [8, 9, 10, 11]}


# What counts as a good day differs by format: a 50 is a big innings in a T20 but only a start in a Test, and
# three wickets is a haul in a T20 but five is the mark in a Test.  Every feature reads its bars from here.
BARS = {
    "t20": dict(thrash_runs=40, thrash_wkts=7, decent=20, big=50, boom=30, low=10, haul=3, headline_haul=4, wicket_steps=(1, 2, 3), close_runs=10,
                good_start=50, bad_start=15, stand=50, bowl_measure="economy"),
    "one": dict(thrash_runs=75, thrash_wkts=7, decent=30, big=50, boom=50, low=10, haul=4, headline_haul=5, wicket_steps=(1, 2, 4), close_runs=20,
                good_start=60, bad_start=20, stand=50, bowl_measure="economy"),
    "multi": dict(thrash_runs=150, thrash_wkts=8, decent=50, big=100, boom=100, low=10, haul=5, headline_haul=5, wicket_steps=(1, 3, 5), close_runs=50,
                  good_start=100, bad_start=25, stand=100, bowl_measure="average"),
}


def bars_for(kind: str) -> dict:
    """The bars for one kind of cricket (t20 / one / multi)."""
    return BARS.get(kind, BARS["t20"])


def kind_of(matches: pd.DataFrame) -> str:
    """multi / one / t20 for the formats in play (the most common one wins)."""
    if matches.empty:
        return "t20"
    return KIND.get(matches.format.mode().iloc[0], "t20")


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #


@dataclass
class Baseline:
    kind: str
    matches: int
    strike_rate: float  # runs per 100 balls
    average: float  # runs per dismissal
    runs_per_innings: float
    six_rate: float  # sixes per ball
    boundary_share: float  # share of runs in 4s and 6s
    fifty_rate: float  # 50+ scores per innings
    duck_rate: float
    economy: float
    bowl_strike_rate: float
    bowl_average: float
    dot_rate: float | None
    maiden_rate: float | None  # maidens per over
    haul_rate: float  # 4+ wicket innings per innings bowled
    catches_per_match: float
    has_dots: bool
    boundary_ball_rate: float = float("nan")   # balls faced that went for 4 or 6, per ball
    balls_per_out: float = float("nan")        # balls faced per dismissal
    rotation: float = float("nan")             # runs per 100 balls that weren't fours or sixes (round 8, idea 4)
    runs_per_spell: float = float("nan")       # runs conceded per innings bowled
    kinds: tuple = ()                          # every kind of cricket in play (`kind` is the most common one)
    spells: int = 0                            # innings bowled by everybody
    stand_rate: float = float("nan")           # stands of 50+ ended per innings bowled (put in by leaders.with_stands: they come from the fall of wickets)
    finish_rate: float = float("nan")          # chases seen home per innings (25 December: it had no usual, so against "each one's own average" nobody at all qualified)


def kinds_of(matches: pd.DataFrame) -> tuple:
    """Every kind of cricket in play here, in the order multi, one, t20."""
    here = {KIND.get(f, "t20") for f in matches.format.unique()}
    return tuple(k for k in ("multi", "one", "t20") if k in here)


def enough(times, most: int = 12, place: int = 15, least: int = 3) -> int:
    """How often something has to have happened to a player before a list goes by what they did then. Worked out from the career itself: as often as it happened to the fifteenth of them,
    12 at the most and 3 at the least. (Until 25 December three innings were always enough, so three lucky ones came first: "averages 121.5 in big games, 12.6 otherwise: +864%".)"""
    n = sorted((int(x) for x in times), reverse=True)
    return max(least, min(most, n[place - 1] if len(n) >= place else n[-1] if n else least))


MANY_TIMES = 2.5       # from here a gap is said as so many times the usual: nobody can picture "+546%"


def many_times(pct: float) -> bool:
    """Whether a gap of so many per cent, as it's read (a whole number), is said as so many times the usual. The one place that decides: "+149.6%" was "2.5×" in a box and
    "2.5× on the usual" in its sentence, which asked of the figure before it was rounded (25 December)."""
    return round(pct) >= 100 * (MANY_TIMES - 1)


def beside_usual(v: float, usual: float, whose: str = "") -> str:
    """How a figure stands beside the usual one, in a sentence: "+31% on their 34.5" (`whose`: "their 34.5"), and from two and a half times on, "6.5 times their 45.5"."""
    r = v / usual
    if many_times((r - 1) * 100):
        return f"{r:,.0f} times {whose}" if whose and r >= 100 else f"{r:.1f} times {whose}" if whose else f"{r:.1f} times as many"
    if whose and signed_pct((r - 1) * 100) == "0%":
        return f"level with {whose}"
    return signed_pct((r - 1) * 100) + (f" on {whose}" if whose else "")


def fair_edge(settled, plain):
    """How far over or under the usual somebody is in one of THEIR OWN places (a spot in the order, an innings of the match), in %, to set those places beside each other: `settled` (a few
    innings of the usual mixed in) where it's over, so two big scores can't decide it alone; `plain`, as it is, where it's under. There mixing the usual in lifts them, and the place they had
    tried least came out as their best ("Best at no. 8: 1 run in 2 innings at 0.5, −23% on the average no. 8", 30 December). Never out yet: no plain figure, so the settled one."""
    a, b = np.asarray(settled, dtype=float), np.asarray(plain, dtype=float)
    out = np.where(b < 0, b, a)
    return out if out.ndim else float(out)


def best_and_worst(edges: dict, apart: float = 0.0):
    """(best, worst) of somebody's own places: {place: (settled, plain)} in %. None when there aren't two, when they're no more than `apart` apart, or when it hangs on how few innings one of them
    has: the one ahead has to be ahead as it is too, not only with the usual mixed in."""
    if len(edges) < 2:
        return None
    hi = max(edges, key=lambda k: fair_edge(*edges[k]))
    lo = min(edges, key=lambda k: -fair_edge(-edges[k][0], -edges[k][1]))
    plain = lambda k: edges[k][1] if edges[k][1] == edges[k][1] else np.inf          # noqa: E731  (never out)
    return (hi, lo) if hi != lo and edges[hi][0] - edges[lo][0] > apart and plain(hi) > plain(lo) else None


def luck_size(a: float, n: float, b: float, k: float) -> float:
    """How far a of n and b of k are apart in luck's own size: under 1.3 luck makes such a difference easily (5 of 7 against 5 of 5), twice it is a clear one. At an even
    chance's wobble: a side that won all of five isn't sure to win the sixth. 0 with either empty."""
    return abs(a / n - b / k) / (0.25 / n + 0.25 / k) ** 0.5 if n and k else 0.0


SLIGHT, CLEARLY = 1.3, 2.0         # luck_size: a slight edge, a clear one
FEW_WAYS, FEW_IN_100 = 5, 20        # games each way before one is called better; games before a share is said "in 100"


def better_way(ways, none: str = "No games yet.") -> str:
    """The better of two ways for a "Better at" line, always with what it rests on: "chasing: won 7 of 9 (78%), batting first 3 of 8 (38%)". `ways`: (its name, won, how many). Under five
    of either it says so and names neither (until 29 December: "chasing, 100% won", from one match)."""
    have = [(k, int(w), int(n)) for k, w, n in ways if n]
    if not have:
        return none
    said = [f"{k} {w:,} of {n:,}" for k, w, n in have]
    if len(have) == 1:
        k, w, n = have[0]
        return f"only {k} so far: won {w:,} of {n:,}" + (f" ({w / n * 100:.0f}%)" if n >= FEW_WAYS else "")
    if min(n for _, _, n in have) < FEW_WAYS:
        return f"too few to say: won {', '.join(said)}"
    (a, w, n), (b, v, m) = sorted(have, key=lambda x: -x[1] / x[2])
    p, q = f"{w / n * 100:.0f}%", f"{v / m * 100:.0f}%"
    return f"level: won {w:,} of {n:,} {a}, {v:,} of {m:,} {b} ({p} each)" if p == q else f"{a}: won {w:,} of {n:,} ({p}), {b} {v:,} of {m:,} ({q})"


def times_won(share: float, n: int) -> str:
    """How often, in words that say how much it rests on: "64 in 100", and under twenty games "6 of 7" (until 29 December: "100 in 100", from one match)."""
    return f"{share:.0f} in 100" if n >= FEW_IN_100 else f"{round(share * n / 100):,} of {n:,}"


def between(a: float, b: float, dec: int = 0) -> float:
    """What lies between two figures as they're read: 81% and 36% are 45 apart (+46 stood beside them, 31 December), 69% and 68% one."""
    return round(round(float(a), dec) - round(float(b), dec), dec) if np.isfinite(a) and np.isfinite(b) else np.nan


def on_usual(pct: float) -> str:
    """A figure against the usual, short: "+14%", "−3%", "0%", and from two and a half times the usual on, "6.4×" (so many times it); "–" for none."""
    if not np.isfinite(pct):
        return "–"
    return f"{1 + pct / 100:,.1f}×" if many_times(pct) else signed_pct(pct)        # (as it's read: never "+150%" beside a "2.5×")


def as_read(pct: float) -> float:
    """The same as a number, as somebody reads it: two that are said alike are level."""
    return round(round(1 + pct / 100, 1) * 100 - 100, 1) if many_times(pct) else float(round(pct))


def on_top(names) -> str:
    """Everybody level at the top of a list, by name: "B Ahmed", "B Ahmed and F Hossain", "4 players" past three (never one of them alone, as if the others hadn't)."""
    top = sorted(dict.fromkeys(names))
    return (f"{len(top)} players" if len(top) > 3 else " and ".join([", ".join(top[:-1]), top[-1]]) if len(top) > 1 else "".join(top))


def _safe(a, b):
    return a / b if b else np.nan


def average(runs, outs) -> float:
    """Runs for each time out (or given away for each wicket). Never out, or no wicket: no average, shown "–" everywhere; never the runs themselves, as if they had been out once
    (until 25 December a batter never out against a side "averaged" their 74 there, on ten pages out of the hundreds that say an average)."""
    return float(runs) / float(outs) if outs else np.nan


# --------------------------------------------------------------------------- what a player is worth in runs: one rule for the whole site
PLACE = 20             # times out at a place in the order before it has a usual of its own: a thinner one shares its next one's
_SLOTS = 13            # (places 1 to 12)


def places_together(outs) -> np.ndarray:
    """{place: the group it belongs to}: every place in the order where PLACE have been out by itself, and one where fewer have been together with the next (the last with the one before),
    until there are PLACE between them. A new competition's opener is set beside openers and its number eleven beside the tail from the first week (until 25 December the thin places all
    shared one, whichever they were: with every place thin a number eleven was marked down for not being the average batter)."""
    at, first, n, last = np.zeros(_SLOTS, dtype="int64"), 1, 0.0, 0
    for p in range(1, _SLOTS):
        at[p] = first
        n += outs[p]
        if n >= PLACE:
            last, first, n = first, p + 1, 0.0
    if first < _SLOTS and last:
        at[first:] = last
    return at


class UsualBatter:
    """The usual batter at each place in the order, from these innings (arrays, a row an innings), and the runs anybody adds against them.

    Several days: their runs, less the usual average at that place for every time out. A one-innings game: the pace and the wicket both count, as they do for a
    bowler (`runs_saved`): their runs, less what the usual batter there makes off as many balls, and WICKET_VALUE for every time out fewer than usual off so
    many (25 December: the pace alone made staying in worth nothing; with the wicket the figure says the total batting first and the winner better, `tools/deepcheck`).
    Against the place they bat at, so nobody is marked up for opening or down for being a number eleven. What everybody added comes to nothing."""

    def __init__(self, kind: str, position, runs, balls, outs):
        self.kind = kind
        pos = np.clip(np.asarray(position, dtype="int64"), 1, _SLOTS - 1)
        self.at = places_together(np.bincount(pos, np.asarray(outs, dtype="float64"), _SLOTS))
        r, b, o = (np.bincount(self.at[pos], np.asarray(x, dtype="float64"), _SLOTS) for x in (runs, balls, outs))
        self.known = o > 0 if kind == "multi" else b > 0
        nil = lambda top, low: np.divide(top, low, out=np.zeros(_SLOTS), where=low > 0)   # noqa: E731
        self.average, self.pace, self.out = nil(r, o), nil(r, b), nil(o, b)

    def added(self, who, n: int, position, runs, balls, outs) -> np.ndarray:
        """The runs each of `n` batters added (`who`: the batter of every row, 0 to n - 1)."""
        if not self.known.any():
            return np.full(n, np.nan)
        k = np.asarray(who, dtype="int64") * _SLOTS + self.at[np.clip(np.asarray(position, dtype="int64"), 1, _SLOTS - 1)]
        r, b, o = (np.bincount(k, np.asarray(x, dtype="float64"), n * _SLOTS).reshape(n, _SLOTS) for x in (runs, balls, outs))      # (whole numbers first: the order of the rows never shows)
        each = r - o * self.average if self.kind == "multi" else r - b * self.pace + (b * self.out - o) * WICKET_VALUE[self.kind]
        return (each * self.known).sum(axis=1)


def runs_saved(kind: str, balls, runs, wickets, everybody: tuple[float, float, float]):
    """The same for a bowler, against the usual one (`everybody`: the balls, runs and wickets of all of them). Several days: what the usual bowler gives away for as many
    wickets, less what they gave away. A one-innings game: the runs under the usual economy, and WICKET_VALUE for every wicket more than usual from so many balls."""
    b, r, w = (float(x) for x in everybody)
    if kind == "multi":
        return wickets * _safe(r, w) - runs
    return (balls * _safe(r, b) - runs) + (wickets - balls * _safe(w, b)) * WICKET_VALUE[kind]


# a chase seen home (round 8, idea 13; the owner, 18 December: "only if they get enough runs"): not out at the end of a
# won white-ball chase with real runs of their own, so a bowler on 2* at the end never counts
FINISH_RUNS = {"t20": 20, "one": 30}


ROTATION_MIN = 100     # balls that weren't fours or sixes, before a batter's strike rotation is shown


def _rotation_sums(career, ids) -> dict[int, tuple[int, int]]:
    """{position: (balls that weren't fours or sixes, runs off them)} of everybody who batted there in these matches."""
    from . import coded as CO
    from .keep import match_flags
    b = career.batting[match_flags(career, ids)[CO.of(career).bat.m] & career.batting.did_bat.to_numpy(dtype=bool)]
    if b.empty:
        return {}
    d = pd.DataFrame(dict(pos=b.position, ob=(b.balls - b.fours - b.sixes).clip(lower=0),
                          orr=(b.runs - 4 * b.fours - 6 * b.sixes).clip(lower=0))).groupby("pos").sum()
    return {int(p): (int(x), int(y)) for p, x, y in zip(d.index.tolist(), d.ob.tolist(), d.orr.tolist())}


def rotation_by_position(career, ids) -> dict[int, float]:
    """Strike rotation (runs per 100 balls that weren't fours or sixes) of every batter at each position in these
    matches, for a position with 300 such balls or more: the usual a batter there is set against. (Each competition's own sums, put together.)"""
    from .keep import each_section, matches_of, on_career, sections_of
    tot: dict[int, tuple[int, int]] = {}
    for sec, own in each_section(career, sections_of(career, ids), ids):
        for p, (x, y) in (on_career(career, ("rotation_sums", sec), lambda sec=sec: _rotation_sums(career, matches_of(career, sec))) if own is None else _rotation_sums(career, own)).items():
            a, b = tot.get(p, (0, 0))
            tot[p] = (a + x, b + y)
    return {p: float(tot[p][1] / tot[p][0] * 100) for p in sorted(tot) if tot[p][0] >= 300}


def finish_words(kinds) -> str:
    """The runs it takes to see a chase home, in words: "30 or more" where one length of game is ticked, "20 or more in a T20 and 30 or more in a one-day game" where both are."""
    seen = [x for x in FINISH_RUNS if x in kinds]
    return " and ".join(f"{FINISH_RUNS[x]} or more{'' if len(seen) == 1 else ' in a T20' if x == 't20' else ' in a one-day game'}" for x in seen)


def finished_chase(career, rows: pd.DataFrame, kind: str = "") -> pd.Series:
    """For batting rows (did bat): True where the batter saw a chase home: the last innings of a match their side won
    batting last, not out, with FINISH_RUNS or more for that match's format (each row by its own match's format, so
    T20s and one-day games ticked together each keep their own bar). Never in multi-day cricket. (`kind` is unused:
    kept so older callers still work.)"""
    if rows.empty:
        return pd.Series(False, index=rows.index)
    from .bygroup import of_matches
    from .keep import on_career

    def of_each():      # {match: (the runs it takes there, its last innings, who won it: None unless it was won outright)}
        last = dict(begun_in(career).groupby("match_id").innings_no.max())
        fmt, winner, how = (of_matches(career, c) for c in ("format", "winner", "result_type"))      # (a tie settled by a super over isn't a chase seen home)
        return {i: (FINISH_RUNS.get(KIND.get(f), np.inf), last.get(i, -1), winner[i] if how[i] == "win" else None) for i, f in fmt.items()}
    of, never = on_career(career, ("finished_at",), of_each), (np.inf, -1, None)
    done = [no >= 2 and not out and runs >= (x := of.get(i, never))[0] and no == x[1] and x[2] is not None and team == x[2]
            for i, no, team, out, runs in zip(*(rows[c].tolist() for c in ("match_id", "innings_no", "team", "out", "runs")))]
    return pd.Series(done, index=rows.index, dtype=bool)


def _teams_of(rows: pd.DataFrame, keys: list[str], index: pd.Index) -> list[str]:
    """Each key's teams, 'England / Lions' (sorted, each once), in the order of `index` (one pass, not a sum per
    player)."""
    if keys == ["player", "team"]:
        return [t for _, t in index]
    seen: dict = {}
    for k, t in zip(rows[keys[0]], rows.team):
        seen.setdefault(k, set()).add(t)
    return [" / ".join(sorted(seen[k])) for k in index]


def player_tables(career, scope: Scope | None = None, by_team: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Baseline]:
    """Batting, bowling and fielding tables (one row per player, or per
    player and team when `by_team`) plus the scope's baseline. Worked out only from the scope's matches, so kept
    under their exact contents (keep.by_matches: a new match elsewhere leaves it as it is); a copy each time."""
    import copy
    from .keep import by_matches
    scope = scope or Scope()
    ids = scope.match_ids(career.matches)
    b, w, f, base = by_matches(career, "player_tables", ids, lambda: _player_tables(career, scope, by_team, ids),
                               ("ccstats.stats",), extra=(repr(scope), by_team))
    return b.copy(), w.copy(), f.copy(), copy.copy(base)


def _player_tables(career, scope: Scope, by_team: bool, ids) -> tuple:
    matches = career.matches[career.matches.match_id.isin(ids)]
    kind = kind_of(matches)
    keys = ["player", "team"] if by_team else ["player"]

    bat = _rows(career.batting[career.batting.match_id.isin(ids)], scope, matches)
    if scope.positions:  # innings at these positions only; the baseline is then the average batter there too
        bat = named_eleven(career, bat)     # (a side known only by its bowlers: nobody knows where they'd have batted)
        bat = bat[bat.position.isin(scope.positions)]
    if scope.how_out:  # innings that ended this way only (the baseline too)
        bat = bat[bat.how_out.isin(scope.how_out)]
    if scope.innings:  # these innings of the match only (the baseline too: a 4th innings is set against 4th innings)
        bat = bat[bat.innings_no.isin(scope.innings)]
    bat_scope = bat
    if scope.team:
        bat_scope = bat_scope[bat_scope.team == scope.team]
    if scope.teams:
        bat_scope = bat_scope[bat_scope.team.isin(scope.teams)]
    bat_scope = _own_rows(bat_scope, scope, matches)
    batted = bat_scope[bat_scope.did_bat]

    # ---------------- batting
    all_batted = bat[bat.did_bat]
    tot_runs, tot_balls, tot_outs, tot_inns = all_batted.runs.sum(), all_batted.balls.sum(), all_batted.out.sum(), len(all_batted)
    base_sr = _safe(tot_runs, tot_balls) * 100
    base_avg = _safe(tot_runs, tot_outs)

    # (each figure of everybody in one go, in whole numbers: 24 December; every competition and season has a table of its own)
    from .bygroup import Grouped
    g = Grouped(bat_scope, *keys)
    appearances = pd.DataFrame(dict(matches=g.nunique("match_id")), g.keys)
    appearances["teams"] = _teams_of(bat_scope, keys, appearances.index)
    did, out = bat_scope.did_bat.to_numpy(dtype=bool), bat_scope.out.to_numpy(dtype=bool)
    runs, balls, fours, sixes = (bat_scope[c].to_numpy() for c in ("runs", "balls", "fours", "sixes"))
    only = lambda x: np.where(did, x, 0)   # noqa: E731 - (of those who batted: the others in the side have none)
    b = appearances.assign(**{k: g.sum(only(x)) for k, x in dict(
        innings=1, runs=runs, balls=balls, outs=out, not_outs=~out, fours=fours, sixes=sixes, fifties=(runs >= 50) & (runs < 100), hundreds=runs >= 100,
        ducks=(runs == 0) & out, boundary_runs=4 * fours + 6 * sixes).items()})
    # highest score, not-outs winning ties
    top = g.best(np.where(did, runs * 2 + ~out, -1))
    none = ~did[top]
    b["high_score"] = np.where(none, np.nan, runs[top]) if none.any() else runs[top]
    b["high_score_out"] = pd.Series(np.where(none, np.nan, out[top].astype(object)), b.index, dtype=object) if none.any() else out[top]
    for c in ["innings", "runs", "balls", "outs", "not_outs", "fours", "sixes", "fifties", "hundreds", "ducks", "boundary_runs"]:
        b[c] = b[c].astype(int)
    b["average"] = np.where(b.outs > 0, b.runs / b.outs.replace(0, np.nan), np.nan)
    b["strike_rate"] = np.where(b.balls > 0, b.runs / b.balls.replace(0, np.nan) * 100, np.nan)
    b["fifty_plus"] = b.fifties + b.hundreds
    b["boundary_pct"] = np.where(b.runs > 0, b.boundary_runs / b.runs.replace(0, np.nan) * 100, np.nan)
    # (your request of 1 December, for the dot-ball % the cards don't print: the share of BALLS faced that went for 4
    # or 6, the balls between boundaries, and the balls faced per dismissal)
    b["boundaries"] = b.fours + b.sixes
    b["bdry_balls_pct"] = np.where(b.balls > 0, b.boundaries / b.balls.replace(0, np.nan) * 100, np.nan)
    b["balls_per_boundary"] = np.where(b.boundaries > 0, b.balls / b.boundaries.replace(0, np.nan), np.nan)
    b["balls_per_out"] = np.where(b.outs > 0, b.balls / b.outs.replace(0, np.nan), np.nan)
    # strike rotation (round 8, idea 4): the runs off the balls that weren't fours or sixes, per 100 such balls
    b["other_balls"] = (b.balls - b.boundaries).clip(lower=0)
    b["other_runs"] = (b.runs - b.boundary_runs).clip(lower=0)
    b["rotation"] = np.where(b.other_balls > 0, b.other_runs / b.other_balls.replace(0, np.nan) * 100, np.nan)
    # chases seen home (round 8, idea 13)
    every_fin = finished_chase(career, all_batted)
    fin = every_fin if len(batted) == len(all_batted) else every_fin.loc[batted.index]
    b["chases_finished"] = (batted[fin].groupby(keys).size().reindex(b.index).fillna(0).astype(int)
                            if fin.any() else 0)
    usual = UsualBatter(kind, *(all_batted[c] for c in ("position", "runs", "balls", "out")))
    b["runs_above_average"] = usual.added(g.at, g.n, g.col("position"), *(g.col(only(x)) for x in (runs, balls, out)))
    b["high_score_text"] = [
        "" if pd.isna(h) else f"{int(h)}{'' if o else '*'}" for h, o in zip(b.high_score, b.high_score_out)]
    b = b.reset_index()

    # ---------------- bowling
    all_bowl = _rows(career.bowling[career.bowling.match_id.isin(ids)], scope, matches)
    if scope.innings:  # bowling in these innings of the match only (the baseline too)
        all_bowl = all_bowl[all_bowl.innings_no.isin(scope.innings)]
    bowl = all_bowl
    if scope.team:
        bowl = bowl[bowl.team == scope.team]
    if scope.teams:
        bowl = bowl[bowl.team.isin(scope.teams)]
    bowl = _own_rows(bowl, scope, matches)
    tb_runs, tb_balls, tb_wkts = all_bowl.runs.sum(), all_bowl.balls.sum(), all_bowl.wickets.sum()
    base_econ = _safe(tb_runs, tb_balls) * 6
    base_bsr = _safe(tb_balls, tb_wkts)
    base_bavg = _safe(tb_runs, tb_wkts)
    dots_known = all_bowl[all_bowl.dots.notna()]
    mdn_known = all_bowl[all_bowl.maidens.notna()]
    bw = bowl[bowl.balls > 0]
    gb = Grouped(bw, *keys)
    sent, gave, took = (bw[c].to_numpy() for c in ("balls", "runs", "wickets"))
    dots, mdns = (bw[c].to_numpy(dtype=float, na_value=np.nan) for c in ("dots", "maidens"))
    w = pd.DataFrame(dict(
        innings=gb.size(), balls=gb.sum(sent), runs=gb.sum(gave), wickets=gb.sum(took), dots=gb.sum(np.nan_to_num(dots)), dot_balls=gb.sum(np.where(~np.isnan(dots), sent, 0)),
        maidens=gb.sum(np.nan_to_num(mdns)), maiden_overs=gb.sum(np.where(~np.isnan(mdns), sent / 6, 0)), hauls=gb.sum(took >= 4), five_fors=gb.sum(took >= 5),
        counted_in_balls=gb.max(bw.counted_in_balls.to_numpy(dtype=bool))), gb.keys)
    w["teams"] = _teams_of(bw, keys, w.index)
    best = gb.best(took * 1000 - gave)
    w["best"] = [f"{int(x)}/{int(y)}" for x, y in zip(took[best], gave[best])]
    # best match figures (multi-day matters most)
    gm = Grouped(bw, *keys, "match_id")
    m_took, m_gave = gm.sum(took), gm.sum(gave)
    who = np.empty(gm.n, dtype="int64")
    who[gm.at] = gb.at                         # (each of those matches' bowler)
    order = np.lexsort((np.arange(gm.n), m_took * 1000 - m_gave, who))
    bm = np.empty(gb.n, dtype="int64")
    bm[who[order]] = order                     # (the best one, the last of several level)
    w["best_match"] = [f"{int(x)}/{int(y)}" for x, y in zip(m_took[bm], m_gave[bm])]
    w["ten_in_match"] = np.bincount(who, m_took >= 10, gb.n).astype("int64") if len(bw) else 0
    w["economy"] = w.runs / w.balls * 6
    w["strike_rate"] = np.where(w.wickets > 0, w.balls / w.wickets.replace(0, np.nan), np.nan)
    w["average"] = np.where(w.wickets > 0, w.runs / w.wickets.replace(0, np.nan), np.nan)
    w["dot_pct"] = np.where(w.dot_balls > 0, w.dots / w.dot_balls.replace(0, np.nan) * 100, np.nan)
    w["runs_saved"] = runs_saved(kind, w.balls, w.runs, w.wickets, (tb_balls, tb_runs, tb_wkts))
    for c in ["innings", "balls", "runs", "wickets", "hauls", "five_fors"]:
        w[c] = w[c].astype(int)
    w = w.reset_index()

    # ---------------- fielding
    fld = _rows(career.fielding[career.fielding.match_id.isin(ids) & career.fielding.resolved], scope, matches)
    if scope.team:
        fld = fld[fld.team == scope.team]
    if scope.teams:
        fld = fld[fld.team.isin(scope.teams)]
    gf = Grouped(fld, *keys)
    fk = pd.DataFrame(dict(catches=gf.sum(fld.kind.to_numpy() == "caught"), stumpings=gf.sum(fld.kind.to_numpy() == "stumped")), gf.keys)
    f = appearances[["matches", "teams"]].join(fk, how="left").fillna({"catches": 0, "stumpings": 0})
    f["catches"] = f.catches.astype(int)
    f["stumpings"] = f.stumpings.astype(int)
    f["dismissals"] = f.catches + f.stumpings
    f = f.reset_index()

    tot_fifty = ((all_batted.runs >= 50)).sum()
    base = Baseline(
        kind=kind, matches=len(matches), strike_rate=base_sr, average=base_avg,
        runs_per_innings=_safe(tot_runs, tot_inns), six_rate=_safe(all_batted.sixes.sum(), tot_balls),
        boundary_share=_safe((4 * all_batted.fours + 6 * all_batted.sixes).sum(), tot_runs),
        fifty_rate=_safe(tot_fifty, tot_inns), duck_rate=_safe(((all_batted.runs == 0) & all_batted.out).sum(), tot_inns),
        economy=base_econ, bowl_strike_rate=base_bsr, bowl_average=base_bavg,
        dot_rate=_safe(dots_known.dots.sum(), dots_known.balls.sum()) if len(dots_known) else None,
        maiden_rate=_safe(mdn_known.maidens.sum(), mdn_known.balls.sum() / 6) if len(mdn_known) else None,
        haul_rate=_safe((all_bowl.wickets >= 4).sum(), (all_bowl.balls > 0).sum()),
        catches_per_match=_safe(f.catches.sum(), f.matches.sum()), has_dots=len(dots_known) > 0,
        boundary_ball_rate=_safe((all_batted.fours + all_batted.sixes).sum(), tot_balls),
        balls_per_out=_safe(tot_balls, all_batted.out.sum()),
        rotation=_safe((all_batted.runs - 4 * all_batted.fours - 6 * all_batted.sixes).clip(lower=0).sum(),
                       (all_batted.balls - all_batted.fours - all_batted.sixes).clip(lower=0).sum()) * 100,
        runs_per_spell=_safe(tb_runs, (all_bowl.balls > 0).sum()), kinds=kinds_of(matches), finish_rate=_safe(every_fin.sum(), tot_inns), spells=int((all_bowl.balls > 0).sum()),
    )
    return b, w, f, base


# --------------------------------------------------------------------------- #
# Stat definitions shared by every page
# --------------------------------------------------------------------------- #


@dataclass
class DotChart:
    x: str  # column for the x axis
    y: str  # column for the y axis
    x_label: str
    y_label: str
    line: str  # "slope" (through the origin) or "flat"
    value: float  # slope, or the y value of a flat line
    line_label: str
    above: str
    below: str
    right: str
    better_below: bool = False


@dataclass
class Stat:
    id: str
    label: str
    column: str
    better: str  # "high" or "low"
    decimals: int
    definition: str
    dot: DotChart
    reference: float | None = None  # average line on the ranking chart
    keepers_only: bool = False
    signed: bool = False  # a figure round nought (runs added, runs saved): always with its + or −
    against: bool = False  # so much better than the usual, in % (deep.fair_stat): said as on_usual says it


def _f1(v):
    return "–" if v is None or not np.isfinite(v) else f"{v:.1f}"


def worth_words(kinds: tuple, side: str) -> str:
    """What "runs added" (`side` "bat") or "runs saved" ("bowl") counts, for the kinds of cricket in play (UsualBatter, runs_saved)."""
    short, days = [k for k in ("t20", "one") if k in kinds], "multi" in kinds
    what, wicket, over_days = (("Runs more than the usual batter in the same place in the order makes", "every time out fewer than usual", "for as many times out") if side == "bat" else
                               ("Runs fewer than the usual bowler gives away", "every wicket more than usual", "for as many wickets"))
    worth = " and ".join(f"{WICKET_VALUE[k]} runs{'' if len(kinds) == 1 else ' in a T20' if k == 't20' else ' in a one-day game'}" for k in short)
    parts = [f"from as many balls{' in a one-innings game' if days else ''}, with {wicket} worth {worth}"] * bool(short) + [over_days + (" over several days" if short else "")] * days
    return f"{what}{':' if len(parts) > 1 else ''} {'; '.join(parts)}. Every innings added up: 0 is as good as usual."


def stat_definitions(base: Baseline) -> dict[str, list[Stat]]:
    kinds = base.kinds or (base.kind,)
    seen = [x for x in FINISH_RUNS if x in kinds]
    bat = [
        Stat("runs", "Runs", "runs", "high", 0, "Total runs scored. Rewards volume, so players who bat often rise to the top.",
             DotChart("innings", "runs", "Innings batted", "Runs", "slope", base.runs_per_innings,
                      f"{_f1(base.runs_per_innings)} runs per innings", "More runs per innings than the average batter.",
                      "Fewer runs per innings than average.", "Has batted more often.")),
        Stat("average", "Average", "average", "high", 1,
             "Runs per dismissal. Higher is better. Batters never dismissed have no average and are left out.",
             DotChart("outs", "runs", "Times dismissed", "Runs", "slope", base.average, f"average {_f1(base.average)}",
                      "Scores more runs per dismissal than average: a better average.", "Gets out more cheaply than average.",
                      "Has been dismissed more often, so the average rests on more innings."), reference=base.average),
        Stat("strike_rate", "Strike rate", "strike_rate", "high", 1,
             "Runs per 100 balls faced. Higher is better." + (" In multi-day cricket it matters much less than the average." if "multi" in kinds else ""),
             DotChart("balls", "runs", "Balls faced", "Runs", "slope", base.strike_rate / 100, f"strike rate {_f1(base.strike_rate)}",
                      "Scores faster than the average batter.", "Scores slower than average.", "Has faced more balls."),
             reference=base.strike_rate),
        Stat("fifty_plus", "50+ scores", "fifty_plus", "high", 0, "Innings of 50 or more, hundreds included.",
             DotChart("innings", "fifty_plus", "Innings batted", "50+ scores", "slope", base.fifty_rate,
                      f"one every {_f1(1 / base.fifty_rate) if base.fifty_rate else '–'} innings",
                      "Reaches 50 more often than average.", "Reaches 50 less often than average.", "Has batted more often.")),
        Stat("sixes", "Sixes", "sixes", "high", 0, "Total sixes hit.",
             DotChart("balls", "sixes", "Balls faced", "Sixes", "slope", base.six_rate,
                      f"a six every {_f1(1 / base.six_rate) if base.six_rate else '–'} balls",
                      "Hits sixes more often than average.", "Hits sixes less often than average.", "Has faced more balls.")),
        Stat("boundary_pct", "Boundary runs %", "boundary_pct", "high", 1,
             "Share of a batter's runs that came from fours and sixes. High means a big hitter, low means someone who runs ones and twos.",
             DotChart("runs", "boundary_runs", "Runs", "Runs from fours and sixes", "slope", base.boundary_share,
                      f"{_f1(base.boundary_share * 100)}% from boundaries", "More of their runs come in boundaries than average.",
                      "More of their runs come from running.", "Has scored more runs."), reference=base.boundary_share * 100),
        Stat("bdry_balls_pct", "Boundary balls %", "bdry_balls_pct", "high", 1,
             "Share of the balls a batter faced that went for four or six (the scorecards don't print dot balls, so this is "
             "the share that can be counted). High means a boundary every few balls.",
             DotChart("balls", "boundaries", "Balls faced", "Fours and sixes", "slope", base.boundary_ball_rate,
                      f"a boundary every {_f1(1 / base.boundary_ball_rate) if base.boundary_ball_rate else '–'} balls",
                      "Finds the boundary more often than average.", "Finds the boundary less often than average.",
                      "Has faced more balls."), reference=base.boundary_ball_rate * 100),
        Stat("balls_per_out", "Balls per dismissal", "balls_per_out", "high", 1,
             "Balls faced for each time out: how long a batter stays in. Higher is better.",
             DotChart("outs", "balls", "Times out", "Balls faced", "slope", base.balls_per_out,
                      f"{_f1(base.balls_per_out)} balls a dismissal", "Stays in longer than average.",
                      "Gets out sooner than average.", "Has been out more often."), reference=base.balls_per_out),
        Stat("rotation", "Strike rotation", "rotation", "high", 1,
             "Runs off the balls that weren't fours or sixes, per 100 such balls: how well a batter keeps the score "
             "moving between boundaries (ones, twos and threes). Higher is better.",
             DotChart("other_balls", "other_runs", "Balls that weren't fours or sixes", "Runs off them", "slope",
                      base.rotation / 100 if np.isfinite(base.rotation) else 0.0, f"{_f1(base.rotation)} per 100 balls",
                      "Keeps the score moving between boundaries better than average.",
                      "Gets stuck between boundaries more than average.", "Has faced more of those balls."),
             reference=base.rotation),
        *([Stat("chases_finished", "Chases finished", "chases_finished", "high", 0,
                "Won chases seen home: not out at the end with "
                + finish_words(seen)
                + " of their own (so a bowler on 2* at the end never counts).",
                DotChart("innings", "chases_finished", "Innings batted", "Chases finished", "slope", base.finish_rate, "the usual rate",
                         "Sees chases home more often.", "Sees chases home less often.", "Has batted more often."))]
          if seen else []),
        Stat("ducks", "Ducks", "ducks", "low", 0, "Dismissed without scoring. Lower is better, so 'Best' shows the fewest.",
             DotChart("innings", "ducks", "Innings batted", "Ducks", "slope", base.duck_rate, "average duck rate",
                      "Out for nought more often than average.", "Out for nought less often than average.",
                      "Has batted more often.", better_below=True)),
        Stat("runs_above_average", "Runs added", "runs_above_average", "high", 0, worth_words(kinds, "bat"),
             DotChart("balls", "runs_above_average", "Balls faced", "Runs added", "flat", 0.0, "0 = as good as usual",
                      "Better than the usual batter in the same place.", "Worse than usual.",
                      "Has faced more balls, so the figure is more reliable."), signed=True),
    ]
    bowl = [
        Stat("wickets", "Wickets", "wickets", "high", 0, "Total wickets taken.",
             DotChart("balls", "wickets", "Balls bowled", "Wickets", "slope", _safe(1, base.bowl_strike_rate),
                      f"a wicket every {_f1(base.bowl_strike_rate)} balls", "Takes wickets more often than the average bowler.",
                      "Takes wickets less often than average.", "Has bowled more.")),
        Stat("economy", "Economy", "economy", "low", 2, "Runs conceded per over. Lower is better.",
             DotChart("balls", "runs", "Balls bowled", "Runs conceded", "slope", base.economy / 6, f"economy {base.economy:.2f}",
                      "Concedes runs faster than average: expensive.", "Concedes fewer runs than average: tight.",
                      "Has bowled more.", better_below=True), reference=base.economy),
        Stat("strike_rate", "Strike rate", "strike_rate", "low", 1,
             "Balls bowled per wicket. Lower is better. Bowlers without a wicket are left out.",
             DotChart("balls", "wickets", "Balls bowled", "Wickets", "slope", _safe(1, base.bowl_strike_rate),
                      f"a wicket every {_f1(base.bowl_strike_rate)} balls", "Better strike rate: wickets come more often than average.",
                      "Worse strike rate than average.", "Has bowled more."), reference=base.bowl_strike_rate),
        Stat("average", "Average", "average", "low", 1,
             "Runs conceded per wicket. Lower is better. Bowlers without a wicket are left out.",
             DotChart("runs", "wickets", "Runs conceded", "Wickets", "slope", _safe(1, base.bowl_average),
                      f"average {_f1(base.bowl_average)}", "Better average: more wickets for the runs given away.",
                      "Worse average: wickets cost more runs.", "Has conceded more runs, usually from bowling more."),
             reference=base.bowl_average),
        (Stat("dot_pct", "Dot-ball %", "dot_pct", "high", 1,
              "Share of balls that went for no runs. Higher is better. Taken from the D column in T20 and Hundred scorecards.",
              DotChart("dot_balls", "dots", "Balls bowled", "Dot balls", "slope", base.dot_rate or 0,
                       f"{_f1((base.dot_rate or 0) * 100)}% dots", "Bowls more dot balls than average.",
                       "Bowls fewer dot balls than average.", "Has bowled more."), reference=(base.dot_rate or 0) * 100)
         if base.has_dots else
         Stat("maidens", "Maidens", "maidens", "high", 0,
              "Overs without a run conceded. Longer formats list maidens where T20 cards list dot balls.",
              DotChart("maiden_overs", "maidens", "Overs bowled", "Maidens", "slope", base.maiden_rate or 0,
                       "average maiden rate", "Bowls maidens more often than average.", "Bowls maidens less often.",
                       "Has bowled more."))),
        Stat("hauls", "4+ wicket hauls", "hauls", "high", 0, "Innings with four or more wickets.",
             DotChart("innings", "hauls", "Innings bowled", "4+ wicket hauls", "slope", base.haul_rate, "average rate",
                      "Takes big hauls more often than average.", "Takes big hauls less often.", "Has bowled in more innings.")),
        Stat("runs_saved", "Runs saved", "runs_saved", "high", 0, worth_words(kinds, "bowl"),
             DotChart("balls", "runs_saved", "Balls bowled", "Runs saved", "flat", 0.0, "0 = as good as usual",
                      "Better than the usual bowler in this selection.", "Worse than usual.",
                      "Has bowled more, so the figure is more reliable."), signed=True),
    ]
    field_ = [
        Stat("catches", "Catches", "catches", "high", 0,
             "Catches taken, credited under the fielder's own name (so 'c de Kock' counts for Q de Kock).",
             DotChart("matches", "catches", "Matches played", "Catches", "slope", base.catches_per_match,
                      f"{base.catches_per_match:.2f} catches per match" if np.isfinite(base.catches_per_match) else "average per match",
                      "Takes more catches per match than average.", "Takes fewer catches per match.", "Has played more matches.")),
        Stat("stumpings", "Stumpings", "stumpings", "high", 0, "Stumpings, wicketkeepers only.",
             DotChart("matches", "stumpings", "Matches played", "Stumpings", "slope", np.nan, "average per match",
                      "Stumps more often than the average keeper.", "Stumps less often.", "Has played more matches."),
             keepers_only=True),
        Stat("dismissals", "Catches + stumpings", "dismissals", "high", 0,
             "Every dismissal a player had a hand in as a fielder or keeper.",
             DotChart("matches", "dismissals", "Matches played", "Catches + stumpings", "slope", np.nan, "average per match",
                      "Involved in more dismissals per match than average.", "Involved in fewer.", "Has played more matches.")),
    ]
    return {"bat": bat, "bowl": bowl, "field": field_}


def rank(table: pd.DataFrame, stat: Stat, best: bool = True, minimum: tuple[str, float] | None = None) -> pd.DataFrame:
    """Qualifying players sorted best (or worst) first on one stat."""
    t = table[table[stat.column].notna()]
    if minimum:
        t = t[t[minimum[0]] >= minimum[1]]
    if stat.keepers_only:
        t = t[t.stumpings > 0]
    ascending = (stat.better == "low") == best
    # Equal values: a "more is better" figure reached in fewer balls ranks higher (7 wickets in 66 balls
    # beats 7 in 96); a "less is better" figure kept up over more balls ranks higher (no ducks in 20
    # innings beats none in 2).  Fielding stats use matches the same way.
    tiebreak = "balls" if "balls" in t else "matches"
    tb_ascending = (stat.better == "high") == best
    # (to seven places: two who are level can differ by a hair of the adding up, and it was that hair that said who came first)
    return t.assign(_level=t[stat.column].astype(float).round(7)).sort_values(["_level", tiebreak, "player"], ascending=[ascending, tb_ascending, True]).drop(columns="_level")


def series_winner(winner, result_type, tiebreak_winner) -> str:
    """Who a match counts as won by in a series score: its winner, or in a tie settled by a super over the super over's
    winner, as cricket counts it (India's 5–0 over New Zealand in 2020 had two super-over wins). The match itself stays a
    tie in the records. Found by the deep check, 19 December: a series South Africa led 1–0 after a super-over win was
    told as "level at 0–0"."""
    w = winner if isinstance(winner, str) else ""
    if w:
        return w
    tb = tiebreak_winner if isinstance(tiebreak_winner, str) else ""
    return tb if result_type == "tie" else ""


def went_to(winner, tiebreak_winner) -> str:
    """Who a knockout match went to, whatever kind of result it was: its winner, or whoever a tie-break gave it to (a super over, or in a drawn final over several days the higher run rate). In the
    records such a final stays a draw or a tie; the title is theirs (25 December: My team named nobody as the winner of one, no "Title won!" was said, and its win was called a super over's)."""
    w = winner if isinstance(winner, str) else ""
    return w or (tiebreak_winner if isinstance(tiebreak_winner, str) else "")


def series_winners(matches) -> list:
    """series_winner for each row of a matches table, in order."""
    none = [""] * len(matches)        # (a table without these columns, as some are made by hand: the winners as they are)
    return [series_winner(w, r, t) for w, r, t in zip(matches.winner, matches.get("result_type", none), matches.get("tiebreak_winner", none))]


def series_score(matches, team) -> tuple[int, int, int]:
    """(won, lost, the rest) for `team` in these matches of a series, as cricket counts one (series_winner). Every
    function that says a series score counts it here or with series_winners, never from the matches' own winners
    (tests/test_series_super_over.py reads the code for that): on 19 December the rule went into six places and ten
    more were missed, among them the last series against a side, the goals and the Hall of fame's first series win."""
    who = series_winners(matches)
    won = who.count(team)
    lost = sum(w not in ("", team) for w in who)
    return won, lost, len(who) - won - lost


def left_in_series(matches) -> int:
    """How many matches of a series are still to come after these, from what the cards say ("2nd ODI (of 3)": 1); 0 when
    no card says. (Only the series a side's latest match belongs to can still be going on: with a later one played, the
    rest simply isn't here.)"""
    if "series_match_no" not in matches or "series_length" not in matches:
        return 0
    no, of = pd.to_numeric(matches.series_match_no, errors="coerce").max(), pd.to_numeric(matches.series_length, errors="coerce").max()
    return max(0, int(of) - int(no)) if pd.notna(no) and pd.notna(of) else 0


def rest_said(matches) -> str:
    """The matches of a series that nobody won, each as what it was: "1 drawn", "1 tied, 2 no result"; "" with none (a
    washed-out one-day game was said as "drawn", 23 December)."""
    n = {"drawn": 0, "tied": 0, "no result": 0}
    for w, r in zip(series_winners(matches), matches.get("result_type", [""] * len(matches))):
        if not w:
            n["drawn" if r == "draw" else "tied" if r == "tie" else "no result"] += 1
    return ", ".join(f"{v} {k}" for k, v in n.items() if v)


def poss(name) -> str:
    """"England's", "West Indies'" (a name ending in s takes just the apostrophe)."""
    name = str(name)
    return name + ("'" if name.endswith(("s", "S")) else "'s")


def high_text(runs, out) -> str:
    """The highest of these scores: "34", and "34*" when one of that many wasn't out."""
    runs, out = np.asarray(runs), np.asarray(out, dtype=bool)
    best = int(runs.max())
    return f"{best}{'' if out[runs == best].all() else '*'}"


def at_clock(t: float, year: bool = False) -> str:
    """A moment on this computer's clock: "Thu 31 Dec, 09:05" (`year`: "Thu 1 Jan 2027, 09:05"). Only the day goes without its nought: from the 10th on it was the hour that lost it."""
    import time
    at = time.localtime(t)
    return f"{time.strftime('%a', at)} {at.tm_mday} {time.strftime('%b %Y, %H:%M' if year else '%b, %H:%M', at)}"


def on_day(d, rest: str = "%b %Y") -> str:
    """A date as every page writes it: "8 Nov 2027" (never "08 Nov 2027", which half the pages said until 30 December while the charts beside them said "8 Nov").
    `rest`: what follows the day, "%b" for no year. Nothing for no date."""
    t = d if hasattr(d, "day") else pd.Timestamp(d)
    return "" if t is None or t != t else f"{t.day} {t.strftime(rest)}"


def result_runs(outcomes) -> list[dict]:
    """The same result in a row, the one rule of every page: [{o, start, end, n}], start and end where its first and last match stand, n how many of them. A match without a result is skipped:
    nobody won it and nobody lost it, so it neither ends a run nor adds to one (until 30 December a washed-out match ended a winning run on the team pages, the records and the season's
    story, and not in the Inbox, the fixtures, the goals and the rivalries). A draw or a tie is a result: it ends one."""
    out: list[dict] = []
    for i, o in enumerate(outcomes):
        if o == "NR":
            continue
        if out and out[-1]["o"] == o:
            out[-1].update(end=i, n=out[-1]["n"] + 1)
        else:
            out.append(dict(o=o, start=i, end=i, n=1))
    return out


def longest_run(runs: list[dict], o: str) -> dict | None:
    """The longest of these runs of this result; of two as long, the earlier."""
    return max((r for r in runs if r["o"] == o), key=lambda r: (r["n"], -r["start"]), default=None)


def win_pct(won, lost, drawn=0) -> float:
    """The share of the matches won, %, out of those won, lost or drawn: a tie or a match without a result is neither a win nor a defeat, so it's left out,
    on every page (25 December: a side's big "Win %" counted them as not won and the tables below it left them out: 40% and 42% for the same season)."""
    n = won + lost + drawn
    return float(won / n * 100) if n else np.nan


def signed_pct(v) -> str:
    """'+31%', '−42%', and '0%' for a change that rounds to nothing (never '-0%' or '+0%': the read-through of 3
    December). One minus on the whole site, "−" (25 December: "-42%" stood beside "−15%")."""
    return signed_num(v) + "%"


def elo_move(a, b) -> str:
    """'1597 → 1631 (+34)': the change is the two whole ratings shown subtracted (never +33 for 1597 → 1631), and
    'no change' when they're equal (never '-0'). The read-through of 3 December."""
    ra, rb = int(round(float(a))), int(round(float(b)))
    return f"{ra} → {rb} ({'no change' if ra == rb else signed_num(rb - ra)})"


def signed_whole(v) -> str:
    """'+153', '−96', and '0' (never '-0')."""
    return signed_num(v)


def plain(v, dec: int = 1) -> str:
    """A figure as it's read: "24.0", "−1.5", "0.0" (never "−0.0"), "1,078", and "–" when there's none."""
    if v is None or v != v or v in (float("inf"), float("-inf")):
        return "–"
    v = round(float(v), dec) + 0.0
    return f"{v:,.{dec}f}".replace("-", "−")


def signed_num(v, dec: int = 0) -> str:
    """A figure round nought, with its sign and its thousands: "+1,180", "−96", "+5.6", and "0" (never "−0")."""
    if v is None or not np.isfinite(float(v)):
        return "–"
    v = round(float(v), dec)
    return "0" if v == 0 else f"{v:+,.{dec}f}".replace("-", "−")


def num(v) -> str:
    """A whole number as it's read, with its thousands: 16,293 runs (never 16293); anything else as it is (the
    read-through of 3 December)."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if f != f or f in (float("inf"), float("-inf")):
        return str(v)
    return f"{int(round(f)):,}".replace("-", "−") if abs(f - round(f)) < 1e-9 else str(v)


FORMAT_WORD = {"T20Is": "T20I", "ODIs": "ODI", "Tests": "Test"}


def as_word(section: str) -> str:
    """A competition's name in front of another word: "T20I games", "ODI batters", "a Test record" (never "T20Is
    games": 23 December); a league keeps its own name."""
    return FORMAT_WORD.get(section, section)


def games_of(fmt: str) -> str:
    """A format's games inside a sentence: "Tests", "ODIs", "T20Is", "T20s", "first-class games", "one-day games", "Hundred games" (never
    "First-classs": 24 December; web/src/format.ts gamesOf says the same)."""
    return f"{FORMAT_GAME.get(fmt, fmt)}s"


FORMAT_GAME = {"The Hundred": "Hundred game", "List A": "one-day game", "First-class": "first-class game"}      # (one of them; the others go by their own name)


def the_counted(k, one: str, many: str | None = None) -> str:
    """'the 3 ODIs', and 'the only ODI' of one (30 December: "with the 1 one-day game left in your schedule")."""
    return f"the only {one}" if int(round(float(k))) == 1 else f"the {counted(k, one, many)}"


def counted(k, one: str, many: str | None = None) -> str:
    """A number and the word for what it counts: '1 match', '2 matches', '1,204 runs', '1 fifty', '3 innings'. Every
    sentence that counts something goes through it (22 December: a one-match career said "1 matches" and "1 wickets"
    in 44 places)."""
    k = int(round(float(k)))
    if many is None:
        same = one.endswith(("innings", "inns", "series"))
        many = (one if same else one[:-1] + "ies" if one.endswith("y") and one[-2:-1] not in "aeiou" else
                one + "es" if one.endswith(("ch", "sh", "ss", "x")) else one + "s")
    return f"{k:,} {one if k == 1 else many}"


def of_them(k, one: str, many: str | None = None) -> str:
    """The number after "the", "their", "the last": "3 matches", and of one only "match" ("in the last 1 match", in 335 places on 24 careers, 30 December)."""
    return one if int(round(float(k))) == 1 else counted(k, one, many)


def left_out(tied: int, no_result: int) -> str:
    """" 1 tied left out.": the matches a share of wins leaves out, only the kinds there are."""
    said = " and ".join([f"{tied} tied"] * bool(tied) + [f"{no_result} with no result"] * bool(no_result))
    return f" {said} left out." if said else ""


def begun(inn: pd.DataFrame) -> pd.DataFrame:
    """The innings in which a ball was bowled. A match washed out after the toss has one of 0/0 on its card, and it stood among a competition's highest totals (25 December)."""
    return inn[(inn.balls > 0) | (inn.runs > 0) | (inn.wickets > 0)]


_BEGUN: dict = {}        # {the table's place in memory: (the table, those that began)}, of the careers open now


def begun_in(career) -> pd.DataFrame:
    """The career's innings in which a ball was bowled: what every count goes by. `career.innings` itself is what the cards list, for a match's own page: an abandoned game lists one of 0/0 that
    never began, and it counted as one of a side's matches with the ball, in the usual score at each wicket, in the matches rated for excitement and in what a player is worth (30 December;
    nothing else reads `career.innings`: tests/test_never_began.py)."""
    i = career.innings
    kept = _BEGUN.get(id(i))
    if kept is not None and kept[0]() is i:
        return kept[1] if kept[1] is not None else i
    for k in [k for k, v in list(_BEGUN.items()) if v[0]() is None]:
        _BEGUN.pop(k, None)
    own = begun(i)
    _BEGUN[id(i)] = (weakref.ref(i), None if len(own) == len(i) else own)        # (None: every one began, and the table is used as it is)
    return i if len(own) == len(i) else own


_NAMED: dict = {}


def named_eleven(career, rows: pd.DataFrame) -> pd.DataFrame:
    """The batting lines (`match_id`, `team`) of sides whose card names their eleven. A side that never batted has no innings on the card at all when the match was given up after the other's: only
    its bowlers are known (ccstats/loader.py gives them lines at the foot of the order, so that they played), and they aren't its eleven, nor are those their places: whatever asks who played last
    time or where somebody bats takes the matches the card tells it of (31 December: a side's "last eleven" was six bowlers, the five who hadn't bowled had all been "left out", and an opener who
    had bowled in two such matches "batted at 7")."""
    ok = in_named_eleven(career, rows)
    return rows if ok is None else rows[ok]


def in_named_eleven(career, rows: pd.DataFrame) -> np.ndarray | None:
    """`named_eleven` as a yes/no for each row; None when every row is of a side the card names (nearly always)."""
    i = career.innings
    kept = _NAMED.get(id(i))
    if kept is None or kept[0]() is not i:
        for k in [k for k, v in list(_NAMED.items()) if v[0]() is None]:
            _NAMED.pop(k, None)
        b = career.batting[["match_id", "team"]].drop_duplicates()
        there = set(zip(i.match_id.tolist(), i.team.tolist()))
        kept = _NAMED[id(i)] = (weakref.ref(i), frozenset(x for x in zip(b.match_id.tolist(), b.team.tolist()) if x not in there))
    if not kept[1]:
        return None
    maybe = rows.match_id.isin({m for m, _ in kept[1]}).to_numpy()
    if not maybe.any():
        return None
    at = np.flatnonzero(maybe)
    ok = np.ones(len(rows), dtype=bool)
    ok[at] = [x not in kept[1] for x in zip(rows.match_id.iloc[at].tolist(), rows.team.iloc[at].tolist())]
    return None if ok.all() else ok


def a_day(text):
    """A date given from outside the site (an address, a file) as a plain day, or None when it's no day a career can have:
    "NaN" is read as a date by pandas, and one with a time zone can't be set beside any of the matches' (25 December)."""
    try:
        d = pd.Timestamp(str(text).strip())
    except (ValueError, TypeError, OverflowError):
        return None
    if pd.isna(d) or not 1900 <= d.year <= 2200:
        return None
    return (d.tz_localize(None) if d.tzinfo else d).normalize()


def two_of(pair: str) -> list[str]:
    """The names of a pair written as one ("A Khan & B Roy"), cut at the "&" between them, never at one inside a bracket: two players of one name are told apart by their
    team, and "J Khan (Trinidad & Tobago) & B Roy" came to three (25 December: Player stories' Pairs fell over)."""
    return re.split(r" & (?![^()]*\))", str(pair))


def often(k) -> str:
    """How many times, as it's said: "never", "once", "twice", "3 times"."""
    k = int(k)
    return {0: "never", 1: "once", 2: "twice"}.get(k, f"{k} times")


def so_many(k, n) -> str:
    """How many of the last few: "2 of the last 5", "none of the last 5", "all of the last 5", "the last one", "nothing yet from one" (never "0 of the last 1": 30 December)."""
    k, n = int(k), int(n)
    return ("the only one so far" if k else "none so far, one played") if n == 1 else f"none of the last {n}" if not k else f"all of the last {n}" if k == n else f"{k} of the last {n}"


def only_these(*kinds) -> str:
    """"3 won and 1 lost" out of (number, word) pairs: only the kinds there are, never "won 0 and lost 7" or "0 decided by the rain rule"."""
    said = [f"{k} {word}" for k, word in kinds if k]
    return " and ".join([", ".join(said[:-1])] * (len(said) > 1) + said[-1:])


def averaging(average, bat: bool = True, dec: int = 1) -> str:
    """"average 34.5"; with no average "never out", or "no wickets" for a bowler: never "average –" (30 December: "Struggles against the best sides (average – against the stronger half)")."""
    return f"average {average:.{dec}f}" if average is not None and np.isfinite(average) else "never out" if bat else "no wickets"


def made_at(made, average, bat: bool = True, dec: int = 1, word: bool = True) -> str:
    """"55 runs at 27.5", "55 runs, never out"; "3 wickets at 20.1", "no wickets". `word`: with "runs" or "wickets" (a table's own column says it already: "55 at 27.5", "55, never out", "0")."""
    said = counted(made, "run" if bat else "wicket") if word else num(made)
    if average is not None and np.isfinite(average):
        return f"{said} at {average:.{dec}f}"
    return f"{said}, never out" if bat else "no wickets" if word else said


def never_began(inns) -> bool:
    """An innings the scorecard lists though not a ball of it was bowled: an abandoned game's "0/0, 0 overs"."""
    return not (int(inns.balls) or int(inns.runs) or int(inns.wickets))


def round_half(x: float, places: int = 1) -> float:
    """Rounded the way it's read: a 5 goes up (1.15 -> 1.2), where Python's round goes by the number as the computer
    stores it (1.15 is kept as 1.1499... so round gives 1.1). Found 18 December: a match rating of 0.9 + 0.25 showed
    1.1."""
    from decimal import ROUND_HALF_UP, Decimal
    return float(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def a_an(word) -> str:
    """'a' or 'an' for the word or number that follows, by how it's said: an 8-wicket haul, an 11% chance, an 80-run
    stand, an eliminator, an all-rounder; a 1-run win, a 100-run stand, a one-day game, a unique. (18 December: the
    match rating said "a eliminator" and "a 8-wicket haul".)"""
    w = str(word).strip()
    digits = ""
    for ch in w.replace(",", ""):
        if not ch.isdigit():
            break
        digits += ch
    if digits:
        n = int(digits)
        while n >= 1000:           # said by its leading group: eleven thousand, eighty thousand, eight million
            n //= 1000
        return "an" if n in (8, 11, 18) or 80 <= n <= 89 or 800 <= n <= 899 else "a"
    low = w.lower()
    if low.startswith(("one", "once", "uni", "use", "usu", "eu", "ufo", "uk")):
        return "a"                 # said with a "w" or "y" sound
    if low.startswith(("hour", "honest", "honour", "heir")):
        return "an"
    return "an" if low[:1] in ("a", "e", "i", "o", "u") else "a"


def ordinal(n) -> str:
    """1st, 2nd, 3rd, 4th ... 11th, 12th, 13th, 21st, 22nd, 101st."""
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

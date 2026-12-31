"""Marks out of 10 for every player after each series or tournament, ranked: the report card on your own players.

Each match is measured against the match itself, so the same score can be worth a lot or a little:
- **batting:** the runs as a share of his own side's runs in the match, and of the average side's runs in it (half
  each). A lone hundred in 180 all out is a big share; one of four hundreds in 600 is a small one; forty in a game
  where both sides struggled counts for more than forty on a flat pitch. In white-ball cricket the speed counts too:
  half the runs above (or below) what the match's own run rate would have made off the same balls.
- **bowling:** the wickets as a share of the wickets his side took, and of the average side's (half each). In
  white-ball cricket the runs kept below (or let go above) the match's run rate count, at the match's runs per wicket.
- **fielding:** a catch or stumping is a quarter of a wicket (on the old site only: the new site counts no fielding).
A rain-shortened white-ball game counts for the share of its overs that were bowled; a game with no result doesn't
count, and neither does a game in which a player neither batted, bowled nor took a catch.

A batter is marked on the batting and a bowler on the bowling (what they're in the side for: whatfor.py), and the other half counts when it was good; an
all-rounder on the better of the two, the other lifting it.

A player's series is their average match, as if they had also played one more match at the usual level, so one great
game counts for less than the same over a whole series (on a 1,544-match save a single game made a 9 or 10 in 5% of
cases, a full series in 7%; it still can: 9 wickets in your only Test is a 10). The mark is where that series ranks among every player's series in the same format in the
career (every team's, not just yours), on a bell curve: 5 or 6 is a usual series, 8 about the best one in seven,
9 the best one in fifteen, 10 the best one in forty; 1 to 3 the same at the bottom.
"""

from __future__ import annotations

import re
from statistics import NormalDist

import numpy as np
import pandas as pd

from .analysis import BOWLER_BALLS
from .records import by_played
from .stats import begun_in, BALL_QUOTA, counted, counts_fielding, fielding_credits, KIND, named_eleven, poss

SPEED = 0.5            # how much of the runs above the match's run rate count for a batter (white-ball)
CATCH = 0.25           # a catch or stumping, in wickets
SETTLE = 1.0           # matches at the usual level added to every player's series
BOTH = 0.4             # the lesser half of an all-round match is said beside the other from this share of it
ALL_ROUND = 0.35       # how much a good second string (an all-rounder's) adds to the first
MIN_REFERENCE = 30     # player-series needed in a format to mark against it; fewer and the format kind is used
# the owner's fairer marks (15 December): what a wicket is worth by who it was, ending a big stand, runs when the rest
# failed, and the match situation; and how high one or two matches can take a series
POSITION_WORTH = ((3, 1.3), (6, 1.15), (7, 1.0))   # no. 1-3, 4-6, 7; the tail (8-11) 0.6
TAIL_WORTH = 0.6
SET_WORTH = 200        # a set batter is worth more: + his score / 200 (a hundred-maker half as much again), up to 100
QUALITY_MEAN = {"multi": 1.17, "one": 1.22, "t20": 1.18}   # the usual wicket's worth (measured on the owner's saves)
LEAST_WICKETS = {"multi": 10.0, "one": 7.7, "t20": 5.8}      # a side's wickets in a match are never taken as fewer: an innings' ten in the long game, what a side usually takes in the short ones
STAND_BONUS = ((100, 0.5), (50, 0.25))   # ending a stand of 100+ adds half a wicket, 50+ a quarter
RESCUE = 0.2           # top score in a total below the match's usual: a fifth more for the runs
WON, WON_CLOSE = 1.08, 1.15   # a performance in a win counts 8% more, in a close win 15%
CAP = {1: 8.5, 2: 9.3}         # the highest mark one or two matches can give (three or more: 10)
PLURAL = {"Test": "Tests", "ODI": "ODIs", "T20I": "T20Is"}
COLUMNS = ["series", "team", "player", "games", "value", "settled", "mark", "rank", "of", "reference", "label", "start",
           "end", "format", "runs", "outs", "balls", "hundreds", "fifties", "wickets", "conceded", "balls_bowled",
           "best_bowling", "dismissals", "line", "best", "best_match"]


def series_key(matches: pd.DataFrame) -> pd.Series:
    """Which series or tournament each match belongs to: its series, or the competition as run that season (a World
    Cup, an IPL season, a Ranji Trophy season)."""
    sid = matches.series_id.astype(object).fillna("").astype(str)
    return sid.where(sid != "", matches.event.astype(str) + " " + matches.season.astype(str))


def match_values(career, ids=None) -> pd.DataFrame:
    """One row per player per match: his share of the match (batting, bowling, fielding) as described above."""
    m = career.matches
    if ids is not None:
        m = m[m.match_id.isin(ids)]
    m = m[m.result_type != "no result"]
    ids = pd.Index(m.match_id)
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)]
    tot = inn.groupby("match_id").agg(runs_m=("runs", "sum"), wkts_m=("wickets", "sum"), balls_m=("balls", "sum"))
    # (both sides of every match a ball was bowled in: one whose own innings never began, the rain having come first, still bowled, and until 31 December its bowlers' wickets counted for nothing)
    both = pd.MultiIndex.from_tuples([(i, t) for i, h, a in zip(m.match_id, m.home, m.away) if i in tot.index for t in (h, a)], names=["match_id", "team"])
    side = inn.groupby(["match_id", "team"]).agg(runs_own=("runs", "sum"), lost=("wickets", "sum")).reindex(both, fill_value=0).reset_index()
    side = side.merge(tot, on="match_id")
    side["took"] = side.wkts_m - side.lost   # the wickets the other side lost
    side["runs_avg"] = side.runs_m / 2
    side["took_avg"] = side.wkts_m / 2
    meta = m.set_index("match_id")[["format", "rain"]]
    side = side.join(meta, on="match_id")
    side["white"] = side.format.map(KIND).ne("multi")
    side["rpb"] = side.runs_m / side.balls_m.replace(0, np.nan)
    side["rpw"] = side.runs_m / side.wkts_m.clip(lower=1)
    quota = side.format.map(BALL_QUOTA).astype(float)   # numbers even when nothing maps (pandas 3 keeps text otherwise)
    side["weight"] = np.where(side.rain & side.white & quota.notna(),
                              (side.balls_m / (2 * quota)).clip(upper=1.0), 1.0)
    # a side's own total is never taken as less than half the average side's, so one tiny total can't blow a share up
    side["bat_div"] = 0.5 * (1 / np.maximum(side.runs_own, 0.5 * side.runs_avg).clip(lower=1) + 1 / side.runs_avg.clip(lower=1))
    # nor the wickets as fewer than usual (LEAST_WICKETS): where 4 fell in the whole game, one wicket in one over was worth half a side's match, more than a hundred not out, and 2/64
    # of the side's 4 was a better day than 2/36 of its 10 (30 December)
    few = side.format.map(KIND).map(LEAST_WICKETS).astype(float).fillna(0) * side.weight
    side["bowl_div"] = 0.5 * (1 / np.maximum(np.maximum(side.took, 0.5 * side.took_avg), few).clip(lower=1)
                              + 1 / np.maximum(side.took_avg, few).clip(lower=1))
    key = ["match_id", "team", "player"]
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
    # hundreds and fifties innings by innings: two in a Test are two
    b = b.assign(hundred=b.runs >= 100, fifty=(b.runs >= 50) & (b.runs < 100))
    bat = b.groupby(key).agg(runs=("runs", "sum"), balls=("balls", "sum"), outs=("out", "sum"), top=("runs", "max"),
                             hundreds=("hundred", "sum"), fifties=("fifty", "sum")).reset_index()
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
    bowl = w.groupby(key).agg(wickets=("wickets", "sum"), conceded=("runs", "sum"), balls_bowled=("balls", "sum"),
                              haul=("wickets", "max")).reset_index()
    f = fielding_credits(career, ids)
    fld = f.groupby(key).size().rename("dismissals").reset_index()
    d = bat.merge(bowl, on=key, how="outer").merge(fld, on=key, how="outer")
    nums = ["runs", "balls", "outs", "top", "hundreds", "fifties", "wickets", "conceded", "balls_bowled", "haul", "dismissals"]
    d[nums] = d[nums].astype(float).fillna(0)   # an empty table merges in as text; these are all counts
    d = d.merge(side[["match_id", "team", "white", "rpb", "rpw", "weight", "bat_div", "bowl_div", "runs_own", "took"]],
                on=["match_id", "team"], how="inner")
    speed = np.where(d.white, SPEED * (d.runs - d.balls * d.rpb.fillna(0)), 0.0)
    saved = np.where(d.white & (d.rpw > 0), (d.balls_bowled * d.rpb.fillna(0) - d.conceded) / d.rpw.where(d.rpw > 0), 0.0)          # (nothing to save where nobody has made a run)
    # the owner's fairer marks (15 December)
    worth = _wicket_worth(career, ids, m)
    d = d.merge(worth, on=key, how="left")
    d[["worth", "stands"]] = d[["worth", "stands"]].fillna(0.0)
    d["took_w"] = np.where(d.worth > 0, d.worth, d.wickets) + d.stands   # wickets as they were worth
    rescue = _rescues(career, ids)
    d = d.merge(rescue, on=key, how="left")
    d["rescue"] = d.rescue.fillna(False).astype(bool)
    sit = _situation(m)
    d["situation"] = [sit.get((mid, t), 1.0) for mid, t in zip(d.match_id, d.team)]
    # the plain share of the match (each rule above, as it was) and, for the marks, as the owner's fairer rules weigh it
    d["bat"] = (d.runs + speed) * d.bat_div * d.weight
    d["bowl"] = (d.wickets + saved) * d.bowl_div * d.weight
    # (the lifts are for what helped: a slow innings or an expensive spell, below nothing, is never made worse by them)
    bat_f = (d.runs + speed) * np.where(d.rescue, 1 + RESCUE, 1.0) * d.bat_div * d.weight
    bowl_f = (d.took_w + saved) * d.bowl_div * d.weight
    d["bat_fair"] = np.where(bat_f > 0, bat_f * d.situation, d.bat)
    d["bowl_fair"] = np.where(bowl_f > 0, bowl_f * d.situation, bowl_f)
    d["field"] = CATCH * d.dismissals * d.bowl_div * d.weight
    d["value"] = d.bat + d.bowl + d.field
    return d.reset_index(drop=True)


def said(mark) -> str:
    """A mark as it's written: "7.4", and a whole one "5" (not "5.0")."""
    return f"{float(mark):.1f}".rstrip("0").rstrip(".")


def _wicket_worth(career, ids, m: pd.DataFrame) -> pd.DataFrame:
    """Each bowler's wickets in a match as they were worth (the owner's fairer marks): a top-order wicket more than a
    tail-ender's, a set batter's more than a new one's, scaled so the usual wicket is still one; and a quarter of a
    wicket for ending a stand of 50 (half for 100). Columns match_id, team (the bowling side), player, worth, stands."""
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.out]
    b = b[b.bowler.fillna("").ne("")]
    kind = b.match_id.map(m.set_index("match_id").format.map(KIND))
    pos = b.position.fillna(11)
    pw = np.select([pos <= POSITION_WORTH[0][0], pos <= POSITION_WORTH[1][0], pos == POSITION_WORTH[2][0]],
                   [POSITION_WORTH[0][1], POSITION_WORTH[1][1], POSITION_WORTH[2][1]], TAIL_WORTH)
    mean = pd.to_numeric(kind.map(QUALITY_MEAN), errors="coerce").fillna(1.18).to_numpy(dtype=float)
    q = pw * (1 + np.minimum(b.runs.fillna(0).to_numpy(dtype=float), 100) / SET_WORTH) / mean
    w = (b.assign(q=q).groupby(["match_id", "opposition", "bowler"]).q.sum().reset_index()
         .rename(columns={"opposition": "team", "bowler": "player", "q": "worth"}))
    from .breakers import broken
    br = broken(career, ids) if getattr(career, "fow", None) is not None else pd.DataFrame()   # (no fall of wickets: none)
    if len(br):
        br = br.assign(bonus=np.select([br.runs >= STAND_BONUS[0][0], br.runs >= STAND_BONUS[1][0]],
                                       [STAND_BONUS[0][1], STAND_BONUS[1][1]], 0.0))
        st = br.groupby(["match_id", "team", "bowler"]).bonus.sum().reset_index().rename(columns={"bowler": "player", "bonus": "stands"})
        w = w.merge(st, on=["match_id", "team", "player"], how="outer")
    else:
        w["stands"] = 0.0
    return w


def _rescues(career, ids) -> pd.DataFrame:
    """Top score in an innings whose total was below the match's usual innings (runs when the rest failed): match_id,
    team, player, rescue."""
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)]
    usual = inn.groupby("match_id").runs.mean()
    tot = inn.set_index(["match_id", "innings_no"]).runs
    b = b.assign(total=tot.reindex(pd.MultiIndex.from_frame(b[["match_id", "innings_no"]])).values,
                 usual=b.match_id.map(usual).values)
    top = b.groupby(["match_id", "innings_no"]).runs.transform("max")
    total = pd.to_numeric(b.total, errors="coerce").to_numpy(dtype=float)
    usual = pd.to_numeric(b.usual, errors="coerce").to_numpy(dtype=float)
    hit = b[(b.runs == top).to_numpy() & (b.runs >= 20).to_numpy() & (total < usual)]
    return hit.groupby(["match_id", "team", "player"]).size().gt(0).rename("rescue").reset_index()


def _situation(m: pd.DataFrame) -> dict:
    """{(match_id, team): weight}: the winners' performances count 8% more, in a close win 15% (won by 20 runs or
    fewer, or by 2 wickets or fewer)."""
    out = {}
    for r in m.itertuples():
        win = getattr(r, "winner", None)
        if not isinstance(win, str) or not win:
            continue
        res = str(getattr(r, "result", "") or "").lower()
        close = False
        x = re.search(r"by (\d+) (run|wicket)", res)
        if x:
            n, what = int(x.group(1)), x.group(2)
            close = (what == "run" and n <= 20) or (what == "wicket" and n <= 2)
        out[(r.match_id, win)] = WON_CLOSE if close else WON
    return out


def _mark(z: np.ndarray) -> np.ndarray:
    """Out of 10 to one decimal: 5.5 the usual series, two marks a step of the bell curve (the owner's fairer marks
    show the decimal, 15 December)."""
    return np.round(np.clip(5.5 + 2 * z, 1, 10), 1)


def _ordinal(n: int) -> str:
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


def _figures(r, job: str = "both") -> str:
    """'312 runs at 52.0 (1 hundred) · 9 wkts at 24.1 · 3 ct/st' for one player's series. `job`: a bowler ("bowl") is said by
    their bowling alone and a batter ("bat") by their batting alone (ccstats/whatfor.py)."""
    bits, one = [], getattr(r, "games", 2) == 1          # (one match has figures, not an average: "13 runs at 13.0 · 1 wkt at 20.0", 30 December)
    if (r.balls > 0 or r.runs > 0 or r.outs > 0) and job != "bowl":          # (run out without facing a ball is an innings too)
        avg = f" at {r.runs / r.outs:.1f}" if r.outs else ", never out"
        if one:
            avg = "" if r.outs else " not out"
        tons = f", {int(r.hundreds)} hundred{'s' if r.hundreds != 1 else ''}" if r.hundreds else (
            f", {int(r.fifties)} fift{'ies' if r.fifties != 1 else 'y'}" if r.fifties else "")
        bits.append(f"{counted(r.runs, 'run')}{avg}{tons}")
    if r.balls_bowled > 0 and job != "bat":
        bits.append(f"{int(r.wickets)}/{int(r.conceded)}" if one else counted(r.wickets, "wkt")
                    + (f" at {r.conceded / r.wickets:.1f}" if r.wickets else f" for {int(r.conceded)}"))
    if r.dismissals:
        bits.append(f"{int(r.dismissals)} ct/st")
    return " · ".join(bits) or "did little"


GOOD = 0.5           # how far above the middle the other half of a player's cricket has to be to be worth saying (about the top third)


def _marked_on(job: np.ndarray, bat: np.ndarray, bowl: np.ndarray) -> np.ndarray:
    """Whether each series is marked on the batting (or else on the bowling): what the player is in the side for, unless they did only the other half, or the other half was good and better (a no. 8's
    hundred). Until 25 December it was the better of the two for everybody, so a bowler whose one wicket cost 220 was marked on his 57 runs, and the page gave "1 wkt at 220.0" as the reason
    for it (1,333 of the 33,821 marks of the owner's career)."""
    better = bat >= bowl
    return np.where(job == "bowl", (bowl < -8) | (bat > np.maximum(bowl, GOOD)), np.where(job == "bat", ~((bat < -8) | (bowl > np.maximum(bat, GOOD))), better))


def _said_in(job: str, on_bat: bool) -> str:
    """What a series is said in: a bowler's by their bowling, a batter's by their batting, and both halves when the mark comes from the other one (a no. 8's hundred, or a bowler who bowled two overs
    all series), so what is said is always what was marked."""
    return job if job in ("bat", "bowl") and on_bat == (job == "bat") else "both"


def series_marks(career, ids=None) -> pd.DataFrame:
    """Every player's mark out of 10 in every series or tournament (all teams), ranked within his side's series.
    For the whole career it's kept with the career until its matches change (a few seconds on a big one)."""
    if ids is None:
        from .keep import on_career
        return on_career(career, ("series_marks", counts_fielding(career)), lambda: _series_marks(career, None))
    return _series_marks(career, ids)


class _Sums:
    """Every competition's series summed up (_marks_part), in blocks by the year each series began (a series is never split, so its sum is the same as one over
    the whole competition), each kept under its matches' exact contents (keep.by_matches): new matches only change the blocks they fall in."""

    def __init__(self, career):
        self.career, self.m = career, career.matches
        self.key = series_key(self.m)
        began = self.m.date.groupby(self.key).transform("min").dt.year.fillna(0).astype(int)   # (no date: one block)
        self.blocks: dict = {}
        for (sec, _), ids in self.m.groupby([self.m.section, began], sort=True).match_id:
            self.blocks.setdefault(sec, []).append(ids)
        self.missed, self.every = 0, None

    def _part(self, ids) -> pd.DataFrame:
        # (16 December: from nothing, 98 competitions each worked out its matches' values on its own, 17 s on the owner's save; every match's values in one
        # go take under a second and are the same, row for row. So once a few blocks need working out (a first start, an update), the rest share one pass over
        # every match; after new matches only the one or two that changed are worked out, each on its own as before)
        self.missed += 1
        if self.missed < 3:
            return _marks_part(self.career, ids)
        if self.every is None:           # every series summed up in one go (a series is in one block only)
            self.every = _marks_part(self.career, self.m.match_id, match_values(self.career, None))
        mine = set(self.key[self.m.match_id.isin(set(ids))])
        return self.every[self.every.series.isin(mine)].reset_index(drop=True) if len(self.every) else self.every

    def of(self, sections) -> pd.DataFrame:
        """These competitions' series, in the order one sum over all their matches gives (series, team, player)."""
        from .keep import by_matches
        parts = [by_matches(self.career, "marks_part", ids, lambda ids=ids: self._part(ids), ("ccstats.marks",)) for sec in sections for ids in self.blocks[sec]]
        parts = [x for x in parts if len(x)]
        return pd.concat(parts, ignore_index=True).sort_values(["series", "team", "player"]).reset_index(drop=True) if parts else pd.DataFrame()


def marked_together(career, sums: _Sums | None = None) -> list[tuple[str, ...]]:
    """The competitions in the groups their marks are worked out in: each on its own, except the ones with too few players' series to be marked against
    themselves (MIN_REFERENCE), all of one kind together. A new match changes the marks of its own group only."""
    from .keep import by_matches, on_career

    def make():
        m = career.matches
        up = {x: x for x in sorted(m.section.unique())}

        def root(x):
            while up[x] != x:
                x = up[x]
            return x

        def join(xs):
            xs = sorted({root(x) for x in xs})
            for x in xs[1:]:
                up[x] = xs[0]
        # (competitions with one yardstick, or with a series in both: never, in the game's own cards)
        for what in (pd.Series(np.where(m["level"] == "International", m["format"], m.section), index=m.index), series_key(m)):
            shared: dict = {}
            for sec, k in set(zip(m.section, what)):
                shared.setdefault(k, set()).add(sec)
            for secs in shared.values():
                join(secs)
        groups: dict = {}
        for x in up:
            groups.setdefault(root(x), []).append(x)
        few: dict = {}                       # {kind of cricket: the competitions there with too few}
        mine = [sums]
        for first, secs in groups.items():
            def count(secs=secs):
                mine[0] = mine[0] or _Sums(career)
                s = mine[0].of(secs)
                return [(len(g), sorted(set(g.map(KIND).fillna("")))) for _, g in s.groupby("reference")["format"]] if len(s) else []
            for n, kinds in by_matches(career, "marks_count", m.match_id[m.section.isin(secs)], count, ("ccstats.marks",)):
                for kind in kinds if n < MIN_REFERENCE else ():
                    few.setdefault(kind, []).append(first)
        for firsts in few.values():
            join(firsts)
        out: dict = {}
        for x in up:
            out.setdefault(root(x), []).append(x)
        return [tuple(x) for x in out.values()]
    return on_career(career, ("marked_together", counts_fielding(career)), make)


def section_prints(career) -> dict[str, str]:
    """{competition: a fingerprint of everything a page or a sum takes from it}: every match there exactly as read (keep.match_prints) and what each of its
    players is in a side for (it goes by the rest of their cricket too: ccstats/whatfor.py), and which of its matches taught the win chances (keep.learnt_there); and
    the same of the competitions its series are marked with (one with few series is marked against the others of its kind: marked_together). And whether the career has gone on
    long past its last match (tables.long_over): its season is over then, and that comes with a match of any other competition (31 December, on the owner's own batches: a County
    Championship's title race was carried over as still open)."""
    from . import keep as KEEP
    from .tables import LONG
    from .whatfor import job_prints

    def make():
        import hashlib
        jobs, m = job_prints(career), career.matches
        over = {by: dict(m.date.max() - m.groupby(by).date.max() > LONG) for by in ("section", "event")}
        ended = {s: (bool(over["section"][s]), sorted((e, bool(over["event"][e])) for e in set(ev))) for s, ev in m.groupby("section").event}
        own = {s: (s, KEEP.set_print(career, ids), jobs.get(s, ""), KEEP.learnt_there(career, s), ended[s]) for s, ids in m.groupby("section").match_id}
        return {s: hashlib.sha1(repr((s, [own[x] for x in g])).encode()).hexdigest() for g in marked_together(career) for s in g}
    return KEEP.on_career(career, ("section_prints",), make)


def _series_marks(career, ids) -> pd.DataFrame:
    """Every player's series (or tournament) in these matches, marked. For the whole career each competition's marks are kept under the exact contents of its
    own matches (24 December: after every new match, every competition's were worked out again)."""
    m = career.matches if ids is None else career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return pd.DataFrame(columns=COLUMNS)
    if ids is None:
        from .keep import by_groups
        from .whatfor import job_prints
        sums, jobs = _Sums(career), job_prints(career)
        groups = {g: m.match_id[m.section.isin(g)] for g in marked_together(career, sums)}

        def make(gs):
            d = _marked(career, sums.of([x for g in gs for x in g]))
            return {g: d[d.section.isin(g)].reset_index(drop=True) for g in gs}
        # (a series is said in what its player is in the side for, which goes by the rest of their cricket too: ccstats/whatfor.py)
        got = by_groups(career, "marks", groups, make, ("ccstats.marks", "ccstats.whatfor", "ccstats.analysis"),
                        {g: [(x, jobs.get(x, "")) for x in g] for g in groups})
        parts = [x for x in got.values() if len(x)]
        if not parts:
            return pd.DataFrame(columns=COLUMNS)
        s = pd.concat(parts, ignore_index=True) if len(parts) > 1 else parts[0]
    else:
        s = _marked(career, _marks_part(career, m.match_id))
        if s.empty:
            return pd.DataFrame(columns=COLUMNS)
    return s[COLUMNS].sort_values(["start", "series", "team", "rank"]).reset_index(drop=True)


def _marked(career, s: pd.DataFrame) -> pd.DataFrame:
    """These series (_marks_part) marked, each against its reference (Tests with Tests, every other competition with itself), and said in words; and each
    one's competition (`section`)."""
    if s.empty:
        return pd.DataFrame(columns=[*COLUMNS, "section"])
    # too few series in a competition to rank against: its format kind (all T20 competitions together) instead
    counts = s.reference.value_counts()
    small = s.reference.map(counts) < MIN_REFERENCE
    s.loc[small, "reference"] = s.loc[small, "format"].map(KIND)
    # batters are marked against batters (the top seven) and bowlers against bowlers: a side's runs are shared by
    # eleven, its wickets by five or so, so one scale would always put the bowlers on top
    kind = s.format.map(KIND)
    s["is_batter"] = s.position.le(7) & ((s.balls > 0) | (s.outs > 0))
    s["is_bowler"] = s.balls_bowled / s.games >= kind.map(BOWLER_BALLS).astype(float)
    s["bat_v"], s["bowl_v"] = s.bat + s.field, s.bowl + s.field
    s["z_bat"], s["z_bowl"] = np.nan, np.nan
    for ref, idx in s.groupby("reference").groups.items():
        part = s.loc[idx]
        for col, who, z_col in (("bat_v", "is_batter", "z_bat"), ("bowl_v", "is_bowler", "z_bowl")):
            pool = part[part[who]]
            if pool.empty:
                continue
            usual = pool[col].sum() / pool.games.sum()
            settled = ((part[col] + SETTLE * usual) / (part.games + SETTLE)).round(9)      # (level is level: two ducks alike, a hair apart by the adding up, stood in two places)
            ref_vals = np.sort(settled[part[who]].to_numpy())
            lo = np.searchsorted(ref_vals, settled.to_numpy(), side="left")
            hi = np.searchsorted(ref_vals, settled.to_numpy(), side="right")
            n = len(ref_vals)
            p = np.clip((lo + hi) / 2 / n, 0.5 / n, 1 - 0.5 / n)
            z = np.array([NormalDist().inv_cdf(x) for x in p])
            # anyone who batted is marked on it (a no. 8's hundred counts); bowling only for someone who bowled at
            # least half a bowler's share, so a part-timer's one lucky over doesn't decide his mark
            batted = (part.balls > 0) | (part.outs > 0)
            keep = batted if who == "is_batter" else (
                (part.balls_bowled / part.games >= kind.loc[idx].map(BOWLER_BALLS).astype(float) / 2)
                | ((part.balls_bowled > 0) & ~batted))   # bowling was all he did: it's what he's marked on
            s.loc[idx, z_col] = np.where(keep, z, np.nan)
    # someone who only fielded (a substitute) isn't marked
    s = s[s.z_bat.notna() | s.z_bowl.notna()].copy()
    zb, zw = s.z_bat.fillna(-9), s.z_bowl.fillna(-9)
    # each player's figures in their own terms: a bowler's bowling, a batter's batting (the owner, 23 December)
    from .whatfor import table as what_for
    job = what_for(career).job.reindex(pd.MultiIndex.from_arrays([s.section, s.player])).fillna("both").to_numpy()
    on = _marked_on(job, zb.to_numpy(), zw.to_numpy())
    s["line"] = [_figures(r, _said_in(j, o)) for r, j, o in zip(s.itertuples(), job, on)]
    best, other = np.where(on, zb, zw), np.where(on, zw, zb)
    # (and their best match is one of what they're marked on: a bowler whose series had 0 wickets for 48 was given "17 of South Africa's 207" as their best)
    for x in ("best_match", "best"):
        s[x] = np.where(job == "both", s[x], np.where(on, s[f"{x}_bat"], s[f"{x}_bowl"]))
    s["z"] = best + ALL_ROUND * np.clip(other, 0, None)
    s["settled"] = s.z
    # one match can't make a 10 (the owner, 15 December: "maybe 8 or 9"): at most 8.5 from one match, 9.3 from two
    cap = s.games.map(CAP).fillna(10.0).to_numpy()
    s["mark"] = np.minimum(_mark(s.z.to_numpy()), cap)
    s["rank"] = s.assign(z=s.z.round(9)).groupby(["series", "team"]).z.rank(method="first", ascending=False, na_option="bottom").astype(int)
    s["of"] = s.groupby(["series", "team"]).player.transform("size")
    return s[[*COLUMNS, "section"]].reset_index(drop=True)


def _marks_part(career, ids, every: pd.DataFrame | None = None) -> pd.DataFrame:
    """The series (and tournaments) in these matches summed up player by player, before they're marked: games, the
    shares of each match, runs, wickets and the rest, the reference they're marked against, the best bowling and the
    match he did most in, the line of figures and the series' label. Worked out from these matches only."""
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return pd.DataFrame()
    m = m.assign(series=series_key(m))
    if every is None:
        v = match_values(career, m.match_id)
    else:   # these matches' rows of every match's values (the same rows, in the same order: match, team, player)
        v = every[every.match_id.isin(set(m.match_id))]
        v = v.sort_values(["match_id", "team", "player"], kind="stable").reset_index(drop=True)
    if v.empty:
        return pd.DataFrame()
    meta = m.set_index("match_id")[["series", "date", "format", "level", "section", "event", "season",
                                    "series_match_no", "home", "away", "stage"]]
    v = v.join(meta, on="match_id")
    v["did"] = (v.balls > 0) | (v.runs > 0) | (v.outs > 0) | (v.balls_bowled > 0) | (v.dismissals > 0)
    v = v[v.did]
    # the reference: Tests with Tests, every other competition with itself
    v["reference"] = np.where(v.level == "International", v.format, v.section)
    pos = named_eleven(career, career.batting[career.batting.match_id.isin(v.match_id)]).groupby(["match_id", "team", "player"]).position.min()
    v = v.join(pos, on=["match_id", "team", "player"])
    g = v.groupby(["series", "team", "player"])
    s = g.agg(games=("match_id", "nunique"), bat=("bat_fair", "sum"), bowl=("bowl_fair", "sum"), field=("field", "sum"),
              value=("value", "sum"), runs=("runs", "sum"), outs=("outs", "sum"), balls=("balls", "sum"),
              hundreds=("hundreds", "sum"), fifties=("fifties", "sum"), wickets=("wickets", "sum"),
              conceded=("conceded", "sum"), balls_bowled=("balls_bowled", "sum"), dismissals=("dismissals", "sum"),
              position=("position", "median"), start=("date", "min"), end=("date", "max"),
              format=("format", "first"), reference=("reference", "first"), section=("section", "first")).reset_index()
    # the best bowling in the series, and the match he did most in
    hauls = v[v.balls_bowled > 0].sort_values(["wickets", "conceded"], ascending=[False, True])
    hb = hauls.groupby(["series", "team", "player"]).head(1)
    hb = {k: f"{int(w)}/{int(c)}" for k, w, c in zip(zip(hb.series, hb.team, hb.player), hb.wickets, hb.conceded)}
    idx = list(zip(s.series, s.team, s.player))
    s["best_bowling"] = [hb.get(i, "") for i in idx]
    # the match they did most in: all of it, with the bat and with the ball (which one is said goes by what the series is marked on: _marked)
    slim = v[["series", "team", "player", "match_id", "home", "away", "level", "series_match_no", "event", "format", "stage", "runs", "outs", "balls", "runs_own", "wickets", "conceded",
              "took", "balls_bowled", "dismissals", "value", "bat", "bowl"]]
    for half, by, did in (("", "value", slim.balls >= 0), ("_bat", "bat", (slim.balls > 0) | (slim.runs > 0) | (slim.outs > 0)), ("_bowl", "bowl", slim.balls_bowled > 0)):
        top = slim[did].sort_values(by, ascending=False, kind="stable").groupby(["series", "team", "player"]).head(1)
        top = {(r.series, r.team, r.player): r for r in top.itertuples()}
        s[f"best_match{half}"] = [top[i].match_id if i in top else "" for i in idx]
        s[f"best{half}"] = [_moment(top[i], half) if i in top else "" for i in idx]
    labels = _labels(m)
    s["label"] = [labels.get((x, t), x) for x, t in zip(s.series, s.team)]
    return s


def _match_name(r) -> str:
    """'the 2nd Test v England' or 'v Chennai Super Kings (Final)'."""
    opp = r.away if r.team == r.home else r.home
    if r.level == "International" and pd.notna(r.series_match_no) and not str(r.series).startswith(str(r.event)):
        return f"in the {_ordinal(int(r.series_match_no))} {r.format} v {opp}"
    return f"v {opp}" + (f" ({r.stage})" if r.stage else "")


def _moment(r, half: str = "") -> str:
    """The match they did most in, in a few words: '150 of India's 290 in the 2nd Test v England'; `half`: of their batting ("_bat") or their bowling ("_bowl") alone."""
    where = _match_name(r)
    if not half and r.runs > 0 and r.wickets > 0 and min(r.bat, r.bowl) >= BOTH * max(r.bat, r.bowl):     # (both halves counted: both said; "1/7" stood alone for a match with 62 not out in it, 30 December)
        return f"{int(r.runs)} of {poss(r.team)} {int(r.runs_own):,} and {int(r.wickets)}/{int(r.conceded)} {where}"
    if half == "_bat" or half != "_bowl" and (r.balls_bowled == 0 or (r.bat >= r.bowl and r.runs > 0)):
        if r.runs == 0:
            return f"{int(r.dismissals)} ct/st {where}" if r.dismissals else f"0 {where}"
        return f"{int(r.runs)} of {poss(r.team)} {int(r.runs_own):,} {where}"
    took = int(r.took)
    if not took:          # ("0/25, 0 of the 0 wickets London Lions took", 30 December)
        return f"0/{int(r.conceded)}, {r.team} took no wicket {where}"
    share = f"{int(r.wickets) or 'none'} of the {took} wickets" if took != 1 else "the only wicket" if r.wickets else "not in on the only wicket"
    return f"{int(r.wickets)}/{int(r.conceded)}, {share} {r.team} took {where}"


def _labels(m: pd.DataFrame) -> dict:
    """(series, team) -> 'v England at home · 3 Tests · Nov 2028' or 'ODI World Cup 2027'."""
    out = {}
    # (one pass: each series' first match by date, and how many of its matches each side played)
    played: dict = {}
    for sid, h, a in zip(m.series, m.home, m.away):
        for team in {h, a}:
            played[(sid, team)] = played.get((sid, team), 0) + 1
    teams: dict = {}
    for sid, team in played:
        teams.setdefault(sid, []).append(team)
    for first in m.sort_values("date", kind="stable").groupby("series", sort=False).head(1).itertuples():
        sid = first.series
        for team in teams[sid]:
            if first.series_id:
                opp = first.away if first.home == team else first.home
                where = "" if first.neutral else (" at home" if first.home == team else " away")
                n = int(first.series_length) if pd.notna(first.series_length) else played[(sid, team)]
                fmt = PLURAL.get(first.format, first.format) if n != 1 else first.format
                out[(sid, team)] = f"v {opp}{where} · {n} {fmt} · {first.date:%b %Y}"
            else:
                out[(sid, team)] = f"{first.event} {first.season}"
    return out


def among(reference: str) -> str:
    """The group a series is marked against, in words: 'ODIs', 'the Ranji Trophy', 'all T20 cricket'."""
    if reference in KIND_WORDS:
        return KIND_WORDS[reference]
    if reference in INTERNATIONAL_FORMATS:
        return f"{reference}s"
    return reference if reference.startswith("The ") else f"the {reference}"


KIND_WORDS = {"multi": "all first-class cricket", "one": "all one-day cricket", "t20": "all T20 cricket"}
INTERNATIONAL_FORMATS = ("Test", "ODI", "T20I")


def team_report(career, team: str) -> list[dict]:
    """Your side's series, newest first: each with every player who played, ranked, with their mark and why. Worked
    out once per career (My team's report card, its squad depth and the inbox all read it; none of them changes it)."""
    from .keep import on_career
    return on_career(career, ("team_report", team), lambda: _team_report(career, team))


def _team_report(career, team: str) -> list[dict]:
    s = series_marks(career)
    s = s[s.team == team]
    if s.empty:
        return []
    order = by_played(career, career.matches.assign(series=series_key(career.matches))[["match_id", "series"]])
    last_at = {k: i for i, k in enumerate(order.series)}
    out = []
    for sid, g in sorted(s.groupby("series"), key=lambda kv: -last_at.get(kv[0], -1)):
        g = g.sort_values("rank", kind="stable")
        out.append(dict(series=sid, label=g.label.iloc[0], format=g.format.iloc[0], reference=g.reference.iloc[0],
                        start=g.start.min(), end=g.end.max(), players=g.to_dict("records")))
    return out

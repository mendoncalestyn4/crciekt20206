"""Leaders and Records, the picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): the sums under them. How many and how good (46D),
the four boxes (46E) and the figure from every innings (46F) for any stat of the stat by stat page; what it would take to break a season's
record (48B). The words are server/leaderlook.py's."""

from __future__ import annotations

from dataclasses import dataclass
from math import erf, sqrt

import numpy as np
import pandas as pd

from . import ahead as AH
from . import deep as D
from . import extras as E
from . import leaders as LD


@dataclass(frozen=True)
class Two:
    """A stat as two questions: how many (`many`, a column), and how good (`top` over `bottom`, `times`)."""
    most: str                  # the title of the longer list: "Most runs"
    many: str                  # its column
    unit: tuple[str, str]      # "run", "runs"
    good: str                  # the title of the other one: "Most an innings"
    bad: str                   # and when the worst are asked for
    top: str
    bottom: str
    times: float = 1.0
    dec: int = 1
    pct: bool = False          # the figure is a share (%)
    low: bool = False          # less is better
    each: str = ""             # the chart of it: "Runs from every innings"
    said: str = ""             # the figure in a sentence: "48.0 an innings"


BAT = {
    "runs": Two("Most runs", "runs", ("run", "runs"), "Most an innings", "Fewest an innings", "runs", "innings", each="Runs from every innings", said="{} an innings"),
    "average": Two("Most runs", "runs", ("run", "runs"), "Best average", "Lowest average", "runs", "outs", each="Runs for every time out", said="an average of {}"),
    "strike_rate": Two("Most runs", "runs", ("run", "runs"), "Fastest", "Slowest", "runs", "balls", 100, each="Runs from every 100 balls", said="{} from 100 balls"),
    "fifty_plus": Two("Most 50+ scores", "fifty_plus", ("score of 50+", "scores of 50+"), "Most often", "Least often", "fifty_plus", "innings", 100, 0, True, each="How often they reach 50", said="50 in {} of innings"),
    "sixes": Two("Most sixes", "sixes", ("six", "sixes"), "Most often", "Least often", "balls", "sixes", low=True, each="Balls for every six", said="a six every {} balls"),
    "boundary_pct": Two("Most runs in boundaries", "boundary_runs", ("run in boundaries", "runs in boundaries"), "Biggest share", "Smallest share", "boundary_runs", "runs", 100, 1, True, each="Share of the runs in fours and sixes", said="{} of the runs in boundaries"),
    "bdry_balls_pct": Two("Most fours and sixes", "boundaries", ("boundary", "boundaries"), "Biggest share", "Smallest share", "boundaries", "balls", 100, 1, True, each="Share of the balls hit for four or six", said="{} of the balls hit for four or six"),
    "balls_per_out": Two("Most balls faced", "balls", ("ball", "balls"), "Longest stay", "Shortest stay", "balls", "outs", each="Balls faced for every time out", said="{} balls for each time out"),
    "rotation": Two("Most runs between boundaries", "other_runs", ("run between boundaries", "runs between boundaries"), "Best at it", "Slowest at it", "other_runs", "other_balls", 100, each="Runs from 100 balls that weren't hit for four or six", said="{} from 100 such balls"),
    "chases_finished": Two("Most chases finished", "chases_finished", ("chase finished", "chases finished"), "Most often", "Least often", "chases_finished", "innings", 100, 0, True, each="How often they see a chase home", said="a chase seen home in {} of innings"),
    "ducks": Two("Most innings", "innings", ("innings", "innings"), "Fewest ducks", "Most ducks", "ducks", "innings", 100, 1, True, True, each="How often they're out for nought", said="out for nought in {} of innings"),
    "runs_above_average": Two("Most runs added", "runs_above_average", ("run added", "runs added"), "Most an innings", "Fewest an innings", "runs_above_average", "innings", each="Runs added, innings by innings", said="{} an innings"),
}
BOWL = {
    "wickets": Two("Most wickets", "wickets", ("wicket", "wickets"), "Most often", "Least often", "balls", "wickets", low=True, each="Balls for every wicket", said="a wicket every {} balls"),
    "economy": Two("Most balls bowled", "balls", ("ball", "balls"), "Tightest", "Dearest", "runs", "balls", 6, 2, low=True, each="Runs from every over", said="{} an over"),
    "strike_rate": Two("Most wickets", "wickets", ("wicket", "wickets"), "Most often", "Least often", "balls", "wickets", low=True, each="Balls for every wicket", said="a wicket every {} balls"),
    "average": Two("Most wickets", "wickets", ("wicket", "wickets"), "Best average", "Dearest", "runs", "wickets", low=True, each="Runs for every wicket", said="{} runs a wicket"),
    "dot_pct": Two("Most dot balls", "dots", ("dot ball", "dot balls"), "Biggest share", "Smallest share", "dots", "dot_balls", 100, 1, True, each="Share of the balls without a run", said="{} dot balls"),
    "maidens": Two("Most maidens", "maidens", ("maiden", "maidens"), "Most often", "Least often", "maiden_overs", "maidens", low=True, each="Overs for every maiden", said="a maiden every {} overs"),
    "hauls": Two("Most four-wicket hauls", "hauls", ("four-wicket haul", "four-wicket hauls"), "Most often", "Least often", "hauls", "innings", 100, 0, True, each="How often they take four", said="four wickets in {} of innings"),
    "stands_broken": Two("Most big stands broken", "stands_broken", ("big stand broken", "big stands broken"), "Most often", "Least often", "innings", "stands_broken", low=True, each="Innings for every big stand broken", said="a big stand broken every {} innings"),
    "runs_saved": Two("Most runs saved", "runs_saved", ("run saved", "runs saved"), "Most an innings", "Fewest an innings", "runs_saved", "innings", each="Runs saved, innings by innings", said="{} an innings"),
}
FLAT = ("runs_above_average", "runs_saved")      # (already against the usual: runs added, runs saved)
ROUND = (2, 3, 4, 5, 8, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 400, 500)


def enough(innings: pd.Series) -> tuple[int, int]:
    """(innings that make "played a lot" among these players, innings that make a figure worth reading): round numbers, the first one the
    most that about one in six of them have reached, the other about a third of it."""
    if not len(innings):
        return 1, 1
    want = float(np.percentile(innings, 83))
    lot = max([r for r in ROUND if r <= want] or [1])
    return lot, max([r for r in ROUND if r <= lot * 0.34] or [1])


def two_ways(career, scope, disc: str, stat_id: str, pool: pd.DataFrame, several: bool) -> tuple[Two, pd.DataFrame, float]:
    """(the stat's two questions, the pool with `n` innings, `many`, `good` (the figure; infinite for somebody with none of what it's "for every" of), `up`
    (the same, more is better) and `beat` (better than the average), the average's figure). Several competitions: the figure is how much better than the usual in each, added up
    (deep.fair_index), and the average is 0."""
    two = (BAT if disc == "Batting" else BOWL)[stat_id]
    d = pool.assign(n=pool.innings.astype(int), many=pool[two.many].astype(float))
    flat = two.top in FLAT
    if several:
        fair = LD.an_innings(career, scope, disc) if flat else D.fair_index(career, scope, disc, stat_id, "section")[0]
        d["good"] = d.player.map(fair).astype(float)
        d["up"], avg = d.good, 0.0
    else:
        top, bottom = d[two.top].astype(float), d[two.bottom].astype(float)
        d["good"] = top / bottom.where(bottom > 0) * two.times
        if two.low:                             # ("balls for every six" without a six: the last of all, not somebody to leave out)
            d.loc[(bottom <= 0) & (top > 0), "good"] = np.inf
        whole = float(bottom.sum())
        avg = 0.0 if flat else float(top.sum()) / whole * two.times if whole else np.nan
        d["up"] = -d.good if two.low else d.good
    d = d[d.good.notna()]
    d = d.assign(many=d.many.round(7), up=d.up.round(7))          # (level is level: not whoever is a hair of the adding up ahead)
    avg = round(avg, 7)
    d["beat"] = d.up > (-avg if two.low and not several else avg)
    return two, d, avg


# --------------------------------------------------------------------------- 48B · what it would take
def _spread(career, section: str) -> dict[str, float]:
    """How far a player's matches are from what they usually do, as a share of it (runs, wickets), over everybody with ten matches or more."""
    from .keep import on_career

    def make():
        d = AH._games(career, section)
        out = {}
        for k in ("runs", "wickets"):
            g = d.groupby(["team", "player"])[k]
            n, mean = g.transform("size"), g.transform("mean")
            x = d[(n >= 10) & (mean > 0)]
            m = mean[x.index]
            out[k] = float(np.sqrt(((x[k] - m) ** 2).sum() / (m ** 2).sum())) if len(x) else 1.0
        return out
    return on_career(career, ("match_spread", section), make)


def it_would_take(career, section: str, ups: dict | None = None, top: int = 8) -> dict[str, pd.DataFrame]:
    """{"runs", "wickets"}: the players likeliest to break the season's record, with what they usually do in a match of the side still to
    come (`usual`: with how often they're picked), what they would need in each (`need`) and the chance of it (%). The matches come from the
    schedule when the side has one (extras.on_pace). A player's matches go up and down as everybody's do here (`_spread`), and
    how well their usual is known is counted too."""
    p = E.on_pace(career, section, ups=ups)
    out = {"runs": p.iloc[0:0], "wickets": p.iloc[0:0]}
    if p.empty:
        return out
    r = AH.rates(career, section).set_index(["player", "team"])
    cv = _spread(career, section)
    for what in out:
        x = p[(p.what == what) & (p.record > 0) & (p.left > 0)].copy()
        if x.empty:
            continue
        key = list(zip(x.player, x.team))
        each, in_, picked, app = (r[c].reindex(key).to_numpy(dtype=float) for c in (f"{what}_each", f"{what}_in", "picked", "app"))
        left, short = x.left.to_numpy(dtype=float), (x.record + 1 - x.so_far).to_numpy(dtype=float)
        sd = cv[what] * in_
        one = picked * (sd ** 2 + in_ ** 2) - (picked * in_) ** 2                          # a match: picked or not, and how it goes
        whole = np.sqrt(np.maximum(left * one + left ** 2 * picked ** 2 * sd ** 2 / (app + AH.OWN), 1e-9))
        x["usual"], x["need"] = each, np.maximum(short, 0) / left
        x["chance"] = [100.0 if s <= 0 else 50 * (1 - erf((s - 0.5 - e * n) / w / sqrt(2))) for s, e, n, w in zip(short, each, left, whole)]
        out[what] = x.sort_values(["chance", "projected", "player"], ascending=[False, False, True]).head(top).reset_index(drop=True)
    return out

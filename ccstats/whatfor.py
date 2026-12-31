"""What a player is in a side for: "bat", "bowl" or "both" (the owner's rule of 23 December: "the bowlers get bowlers stats
only"). One rule for every page that judges, compares or describes players: a bowler is said in wickets, average and economy,
a batter in runs, average and strike rate, an all-rounder in both.

A bowler bowls at least so many balls a match (analysis.BOWLER_BALLS, the site's own rule for a role), and so does an
all-rounder, who also bats in the top seven and makes at least six tenths of what the top seven make an innings; everybody
else is there to bat. Judged competition by competition, over every season, with two matches' worth of what they do in the
rest of their cricket, so a bowler whose only match was rained off isn't a batter.

What they did in one match or one series is said the same way, and the other half too only when it was really something: a
fifty (thirty in a T20) or three wickets in a match, 150 runs or eight wickets over a series or a tournament, 500 runs or
twenty wickets over a year."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import coded as CO
from .analysis import BOWLER_BALLS
from .stats import KIND, counted, in_named_eleven

BATS = 0.6           # of what the top seven make an innings, at least, for a bowler to be an all-rounder
ELSEWHERE = 2        # matches' worth of the rest of their cricket
BIG = {"t20": 30, "one": 50, "multi": 50, "many": 150, "year": 500}      # runs by a bowler that are worth saying ("many": over a series)
HAUL = {"t20": 3, "one": 3, "multi": 4, "many": 8, "year": 20}           # and wickets by a batter


def table(career) -> pd.DataFrame:
    """One row per competition and player: games, x (balls a match ÷ what makes a bowler there), place (where they usually bat),
    share (runs an innings ÷ the top seven's), job."""
    from .keep import on_career

    def make():
        # (all of it in whole numbers: ccstats/coded.py; a key for each competition and player who has been in a side there)
        c, a = CO.of(career), career.batting
        P, N = max(len(c.names), 1), max(len(c.names) * len(c.sections), 1)
        in_ = (c.bat.m >= 0) & (c.bat.p >= 0)
        m, pl, pos = c.bat.m[in_], c.bat.p[in_], a.position.to_numpy()[in_]
        key, named = c.sec[m] * P + pl, in_named_eleven(career, a)         # (a side that never batted is known only by its bowlers, and nobody knows where they'd have batted)
        due = career.matches.format.map(KIND).fillna("one").map(BOWLER_BALLS).astype(float).to_numpy()
        each = np.unique(m.astype("int64") * P + pl)                       # (a match counts once, however often they batted in it)
        em, ek = each // P, c.sec[each // P] * P + each % P
        games = np.bincount(ek, minlength=N)
        has = np.flatnonzero(games)
        wi = (c.bowl.m >= 0) & (c.bowl.p >= 0)
        balls, = CO.total(c.sec[c.bowl.m[wi]] * P + c.bowl.p[wi], N, career.bowling.balls.to_numpy()[wi])
        g = pd.DataFrame(dict(section=c.sections[has // P], player=c.names[has % P], games=games[has], due=np.bincount(ek, due[em], N)[has], balls=balls[has],
                              place=(CO.median(key, pos, N) if named is None else CO.median(key[named[in_]], pos[named[in_]], N))[has]))
        did = a.did_bat.to_numpy()[in_].astype(bool)
        runs = a.runs.to_numpy()[in_]
        front = did & (pos <= 7)
        with np.errstate(invalid="ignore", divide="ignore"):
            top = np.bincount(c.sec[m[front]], runs[front].astype("float64"), len(c.sections)) / np.bincount(c.sec[m[front]], minlength=len(c.sections))
        made, inns = np.bincount(key[did], runs[did].astype("float64"), N)[has], np.bincount(key[did], minlength=N)[has]
        # (five innings of the usual kind for where they bat, so one duck doesn't make somebody a bowler)
        usual = pd.Series(top[has // P])
        g["share"] = (made + 5 * usual * np.where(g.place <= 7.5, 0.8, 0.3)) / (inns + 5) / usual
        whole = g.groupby("player")[["balls", "due", "games"]].sum()
        rest = g[["player"]].join(whole, on="player")
        o_b, o_d, o_g = rest.balls - g.balls, rest.due - g.due, rest.games - g.games
        else_ = (o_b / o_d.where(o_d > 0)).fillna(0)
        k = np.where(o_g > 0, ELSEWHERE, 0)
        g["x"] = (g.balls / g.due * g.games + else_ * k) / (g.games + k)
        bowls = g.x >= 1
        bowls |= g.place.isna()                    # (seen only bowling, for a side that never batted: there to bowl)
        # somebody at the tail who hasn't bowled anywhere yet is there to bowl
        bowls |= (g.place >= 8) & (g.games + o_g <= 2) & (rest.balls == 0)
        bats = (g.place <= 7.5) & (g.share.fillna(1) >= BATS)
        g["job"] = np.select([bowls & bats, bowls], ["both", "bowl"], "bat")
        return g.set_index(["section", "player"])[["games", "x", "place", "share", "job"]]
    return on_career(career, ("what_for",), make)


def job_prints(career) -> dict[str, str]:
    """{competition: a fingerprint of what each of its players is there for} (it goes by the rest of their cricket too, so a match elsewhere can change it):
    for sums kept under a competition's own matches that say players in their own terms."""
    from .keep import on_career

    def make():
        import hashlib
        t = table(career)
        rows: dict = {}
        for (sec, p), j in zip(t.index.tolist(), t.job.tolist()):
            rows.setdefault(sec, []).append(f"{p}|{j}")
        return {sec: hashlib.sha1(";".join(sorted(x)).encode()).hexdigest() for sec, x in rows.items()}
    return on_career(career, ("job_prints",), make)


def jobs(career, sections=None) -> dict[str, str]:
    """{player: job} over these competitions together (all of them when left out): the same job in every one of them is their
    job, a batter in one and a bowler in another is both; the ones they've played most count (a tenth of their matches at
    least)."""
    from .keep import on_career
    secs = None if sections is None else tuple(sorted(set([sections] if isinstance(sections, str) else sections)))

    def make():
        t = table(career).reset_index()
        if secs is not None:
            t = t[t.section.isin(secs)]
        t = t.assign(all=t.groupby("player").games.transform("sum"))
        t = t[t.games >= 0.1 * t["all"]]
        out = {}
        for p, g in t.groupby("player").job:
            s = set(g)
            out[p] = s.pop() if len(s) == 1 else "both"
        return out
    return on_career(career, ("what_for_jobs", secs), make)


def did(job: str | None, runs, wickets, kind: str = "one", wkts: str = "wicket") -> str:
    """What somebody did in a match or a series, in their own terms: "76 runs", "3 wickets", "76 runs, 3 wickets"; the other half
    only when it was really something (BIG, HAUL). `kind`: the match's length, "many" for a series or a tournament, "year"."""
    runs, wickets = int(runs), int(wickets)
    a = counted(runs, "run")
    b = counted(wickets, wkts)
    if job == "bowl" and runs < BIG.get(kind, 50):
        return b
    if job == "bat" and wickets < HAUL.get(kind, 3):
        return a
    if not runs or not wickets:          # ("350 runs, 0 wkts": nothing isn't something they did)
        return b if wickets else a
    return f"{a}, {b}"


PART = 10.0          # per cent of a side's runs (or wickets) that make the other half worth saying: more than an even share of eleven


def halves(job: str | None, bat: list, bowl: list, share: tuple = (0.0, 0.0)) -> list:
    """The cells of a table that has both for everybody: a bowler's batting cells and a batter's bowling cells are empty ("–"),
    unless it was really something: `share`, their share of the side's runs and wickets (%), at PART or more."""
    return ((["–"] * len(bat) if job == "bowl" and not share[0] >= PART else list(bat))
            + (["–"] * len(bowl) if job == "bat" and not share[1] >= PART else list(bowl)))


def two(job: str | None, runs, wickets, kind: str = "many") -> list:
    """The two cells "Runs" and "Wkts" for what somebody did: the other half only when it was really something (`did`)."""
    runs, wickets = int(runs), int(wickets)
    return ["–" if job == "bowl" and runs < BIG.get(kind, 50) else runs, "–" if job == "bat" and wickets < HAUL.get(kind, 3) else wickets]


def who(career, sections, side: str) -> set[str]:
    """The players in a side for this ("bat" or "bowl"), all-rounders in both: the ones a list that judges batting (or bowling)
    in these competitions is about. A number eleven isn't "struggling" for making four, nor a batter who bowls an over
    "costly"."""
    return {p for p, j in jobs(career, sections).items() if j in (side, "both")}


def only(career, sections, side: str, d: pd.DataFrame) -> pd.DataFrame:
    """The rows of a table (one a player, `player`) that are in a side for this."""
    return d[d.player.isin(who(career, sections, side))].reset_index(drop=True) if len(d) else d

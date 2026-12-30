"""Career arc (stage 5, your answers of 26 November): how players usually develop season by season of their career in
one competition, and each player against that usual curve.

The measure is the breakouts' one: runs added per innings batting, runs saved per innings bowling, each season
against that season's own usual (so a high-scoring year doesn't flatter everyone). A season counts for a player when
they have `LEAST` innings in it.

The usual curve is worked out the fair way, from each player's change between one season and their next (not from the
level of the players still playing in their 5th season, which would only show the ones good enough to last): the
average change from the 1st season to the 2nd, the 2nd to the 3rd, and so on, added up from 0 at the 1st season. A
step needs `MIN_PLAYERS` players behind it, or the curve stops there.

A player already there in the competition's first season may have played for years before it, so their "1st season"
isn't known. They get a curve of their own: players there from the start, counted by seasons since then. A player
who first appears later is measured against the curve of new players.

Ahead or behind is said only when it's more than luck: how much one innings goes up and down about a player's own usual comes from
this competition's own innings (`wobble`), and over the innings they played a difference must be bigger than luck alone gives one
time in twenty (25 December: the fixed bars of 2 to 5 runs an innings called two in five bowlers ahead and two in five behind)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .stats import KIND, Scope, UsualBatter, player_tables, runs_saved

LEAST = 5            # innings in a season for it to count
MIN_PLAYERS = 3      # players behind a step of the curve
JOBS = (("bat", "runs_above_average"), ("bowl", "runs_saved"))
CLEAR = 1.64         # how many times luck's own size a difference must be before it's called clear: luck alone gives that one time in twenty, each way
# how much one innings' worth goes up and down about a player's own usual, in runs, where a competition has too few innings yet to say (what 5,365 matches showed: the
# same in every competition of a kind, within a run or two); it counts for START innings beside the competition's own
WOBBLE = {"bat": {"t20": 10.2, "one": 16.0, "multi": 34.3}, "bowl": {"t20": 14.6, "one": 23.0, "multi": 49.2}}
START = 100


def wobble(career, section: str) -> dict[str, float]:
    """{"bat", "bowl"}: how much the worth of one innings (runs added, or saved) goes up and down about each player's own usual here, in runs. Over n innings luck alone moves
    their figure by about this over the square root of n."""
    from .keep import by_matches
    ids = career.matches.match_id[career.matches.section == section]
    return by_matches(career, "wobble", ids, lambda: _wobble(career, section, set(ids)), ("ccstats.arc", "ccstats.stats"), extra=(section,))


def _wobble(career, section: str, ids: set) -> dict[str, float]:
    kind = KIND.get(career.matches.format[career.matches.section == section].iloc[0], "one") if ids else "one"
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat.astype(bool)]
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
    bat = (b.position, b.runs, b.balls, b.out.astype(bool))
    worth = {"bat": (b.player, UsualBatter(kind, *bat).added(np.arange(len(b)), len(b), *bat)),
             "bowl": (w.player, runs_saved(kind, *(w[c].to_numpy(dtype=float) for c in ("balls", "runs", "wickets")), (w.balls.sum(), w.runs.sum(), w.wickets.sum())))}
    out = {}
    for job, (who, v) in worth.items():
        who, v = pd.factorize(who)[0], np.nan_to_num(np.asarray(v, dtype=float))
        n = np.bincount(who) if len(who) else np.zeros(0)
        off = float(((v - (np.bincount(who, v) / n)[who]) ** 2).sum()) if len(who) else 0.0
        out[job] = round(float(np.sqrt((off + START * WOBBLE[job][kind] ** 2) / (len(who) - len(n) + START))), 2)
    return out


def seasons(career, section: str) -> pd.DataFrame:
    """One row per player, job and season played here: n (their 1st, 2nd... season here), innings, value per innings, `luck` (how far luck alone
    moves such a season's value, squared), whether they were there from the start, and their teams that season."""
    m = career.matches[career.matches.section == section]
    cols = ["player", "job", "season", "n", "innings", "value", "from_start", "teams", "luck"]
    if m.empty:
        return pd.DataFrame(columns=cols)
    order, one = sorted(m.season.unique()), wobble(career, section)
    rows = []
    for s in order:
        b, w, _, _ = player_tables(career, Scope(sections=[section], seasons=[s]))
        for job, col, t in (("bat", "runs_above_average", b), ("bowl", "runs_saved", w)):
            t = t[t.innings > 0]
            rows.append(pd.DataFrame({"player": t.player, "job": job, "season": s, "innings": t.innings.astype(int),
                                      "value": t[col] / t.innings, "teams": t.teams, "luck": one[job] ** 2 / t.innings}))
    d = pd.concat(rows, ignore_index=True)
    # seasons a player appeared in at all (batting or bowling), counted 1, 2, 3...
    seen = d[["player", "season"]].drop_duplicates().sort_values(["player", "season"])
    seen["n"] = seen.groupby("player").cumcount() + 1
    first = seen.groupby("player").season.min()
    d = d.merge(seen, on=["player", "season"])
    d["from_start"] = d.player.map(first) == order[0]
    return d[cols].sort_values(["player", "job", "n"]).reset_index(drop=True)


def curve(per: pd.DataFrame, job: str, from_start: bool, least: int = LEAST) -> pd.DataFrame:
    """The usual change since the 1st season, season by season: n, change (0 at n=1), players (behind the step to n)."""
    q = per[(per.job == job) & (per.from_start == from_start) & (per.innings >= least)]
    steps = []
    theirs: dict = {}                    # {a player: {their 1st, 2nd ... season: (what it was worth, innings)}}
    for p, n, v, inns in zip(q.player.tolist(), q.n.tolist(), q.value.tolist(), q.innings.tolist()):
        theirs.setdefault(p, {})[n] = (v, inns)
    for p in sorted(theirs):
        g = theirs[p]
        for n, (v, inns) in g.items():
            if n + 1 in g:
                w, more = g[n + 1]
                steps.append((n, w - v, 2 / (1 / inns + 1 / more)))   # weighted by both seasons' innings
    out = [dict(n=1, change=0.0, players=int(q[q.n == 1].player.nunique()))]
    if steps:
        s = pd.DataFrame(steps, columns=["n", "change", "w"])
        level = 0.0
        for n in range(1, int(s.n.max()) + 1):
            g = s[s.n == n]
            if len(g) < MIN_PLAYERS:
                break
            level += float(np.average(g.change, weights=g.w))
            out.append(dict(n=n + 1, change=level, players=len(g)))
    return pd.DataFrame(out)


def verdicts(career, section: str, per: pd.DataFrame | None = None, least: int = LEAST) -> pd.DataFrame:
    """Each player with two or more counted seasons in a job, against the usual curve: from their first counted season
    to their latest, their own change and the usual change over the same seasons (ahead, on or behind it: `CLEAR`)."""
    per = seasons(career, section) if per is None else per
    cols = ["player", "job", "from_start", "first_n", "last_n", "seasons", "own", "usual", "diff", "verdict", "teams",
            "last_season", "last_value"]
    if per.empty:
        return pd.DataFrame(columns=cols)
    curves = {(job, fs): dict(zip(c.n.tolist(), c.change.tolist())) for job, _ in JOBS for fs in (True, False) for c in (curve(per, job, fs, least),)}
    rows = []
    q = per[per.innings >= least].sort_values(["player", "job", "n"], kind="stable")
    theirs: dict = {}
    for p, job, *x in zip(*(q[c].tolist() for c in ("player", "job", "n", "value", "from_start", "teams", "season", "luck"))):
        theirs.setdefault((p, job), []).append(x)
    for (p, job), g in theirs.items():                 # (each of their seasons: n, value, from_start, teams, season, luck)
        if len(g) < 2:
            continue
        fs = bool(g[0][2])
        c = curves[(job, fs)]
        k, top = int(g[0][0]), int(max(c))
        end = next((x for x in reversed(g[1:]) if x[0] <= top), None)      # (beyond the curve's end: their last counted season it reaches)
        if end is None:
            continue
        upto = int(end[0])
        own = float(end[1] - g[0][1])
        usual = float(c[upto] - c[k])
        diff = own - usual
        cut = CLEAR * float(np.sqrt(g[0][5] + end[5]))
        rows.append((p, job, fs, k, upto, len(g), own, usual, diff,
                     "ahead" if diff >= cut else "behind" if diff <= -cut else "on", g[-1][3], g[-1][4], float(g[-1][1])))
    return pd.DataFrame(rows, columns=cols).sort_values("diff", ascending=False, kind="stable").reset_index(drop=True)


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def sentence(r, section: str, several: bool = False) -> str:
    """One player's arc in words: "Batting in Tests: 6.2 more runs added an innings in their 4th season here than in their 1st;
    players usually gain 2.1 over the same seasons, so ahead of the usual curve." `several`: competitions counted together, where a figure
    is a share of a usual innings."""
    what, bat = ("Batting", True) if r.job == "bat" else ("Bowling", False)
    size = (lambda v: f"{abs(round(v))}%") if several else (lambda v: f"{abs(v):.1f}")
    level = lambda v: round(v, 0 if several else 1) == 0                             # noqa: E731
    more = "more" if r.own > 0 else "fewer" if not several else "less"
    unit = f"of a usual innings {'added' if bat else 'saved'}" if several else f"runs {'added' if bat else 'saved'} an innings"
    moved = (f"the same {'share ' if several else ''}{unit}" if level(r.own) else f"{size(r.own)} {more} {unit}")
    than = "as" if level(r.own) else "than"
    when = (f"in their {ordinal(r.last_n)} season here {than} in their {ordinal(r.first_n)}" if not r.from_start else
            f"in the {ordinal(r.last_n)} season of this career here {than} in the {ordinal(r.first_n)} (they were already playing when it began)")
    usual = "stay level" if level(r.usual) else f"{'gain' if r.usual > 0 else 'lose'} {size(r.usual)}"
    word = {"ahead": "ahead of the usual curve", "on": "on the usual curve", "behind": "behind the usual curve"}[r.verdict]
    # (the two can be far apart and still be level, when the innings behind them are few: 30 December)
    luck = r.verdict == "on" and abs(r.own - r.usual) >= (10 if several else 2)
    return f"{what} in {section}: {moved} {when}; players usually {usual} over the same seasons{': a gap no bigger than luck makes in so few innings' if luck else ''}, so {word}."

"""Real or luck, for every way the site splits a player's cricket (round 9, N1; the owner's pick of 23 December: "mark
both"). The sums are ccstats/realluck.py's; this gives them the same groups the pages show, by the same rules: batting
first or chasing, home or away, wins and defeats, stronger and weaker sides, each opponent, each country, each place in
the order, the score when they came in, each innings of the match, and the situations of Player stories (after a failure,
the first match of a series, a first season, the first half of a season, the big games).

A competition is looked at whole, every season, to learn how much its players really differ in each split; one player's
own innings (those of the season picked on the page) are then judged with that in mind. Several competitions ticked
together: each innings is measured against the player's own usual in its own competition, then all are counted together."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import analysis as A
from . import byinnings as BI
from . import moments as MO
from . import patterns as PT
from . import realluck as RL
from . import teamdeep as TD
from . import walkin as WK
from .stats import KIND, bars_for

BAT = ("first", "venue", "outcome", "strength", "opposition", "position", "situation", "quarter", "host", "slot", "bounce", "starters", "settling", "halves", "clutch", "hundred")
BOWL = ("first", "opposition", "host", "slot", "clutch")        # by innings, on economy or average
BOWL_MATCH = ("bounce", "starters", "settling", "halves")       # by match, on average
# judged beyond what it does to everybody: a weak attack, a place in the order ...
BEYOND = {"opposition", "position", "slot", "starters", "settling", "halves"}
# ... and the splits that only count players who kept their place (a first match counts when a second followed, and a bad
# first match is how a place is lost), which makes everybody's firsts look good: that part is no reason to expect anything
KEPT = {"starters", "settling", "halves"}
ALL_REST = "rest"
# "the innings after a hundred" (or a failure): dealing a player's own innings out at random makes the ones after a hundred
# look worse than the rest, as the hundred itself is always among the rest (Miller and Sanjurjo, 2018). Taken out first.
AFTER = {"hundred": "a_hundred", "bounce": "a_failure"}


def situation_of(d: pd.DataFrame, kind: str) -> pd.Series:
    """The score when each batter came in, in words, as the player page groups them (None where it isn't known)."""
    bar = bars_for(kind)        # (3 down for 40 is trouble in a T20, 250 a platform in a Test)
    known = d.came_in_score.notna()
    words = np.select([d.came_in_wickets == 0, (d.came_in_wickets >= 3) & (d.came_in_score <= bar["pressure_score"]), d.came_in_score >= bar["platform"]],
                      ["Opening the innings", pressure_words(kind), f"Big platform ({bar['platform']}+ on the board)"], "Normal")
    return pd.Series(words, index=d.index).where(known)


def pressure_words(kind: str) -> str:
    return f"Under pressure (3+ down for {bars_for(kind)['pressure_score']} or fewer)"


def _flags(d: pd.DataFrame) -> pd.DataFrame:
    """The four situations of Player stories as groups (ccstats/patterns.py)."""
    yes = lambda on, count, a, b: pd.Series(np.where(on.astype(bool), a, b), index=d.index).where(count.astype(bool))   # noqa: E731
    every = pd.Series(True, index=d.index)
    return d.assign(bounce=yes(d.after_fail, every, "after", ALL_REST), starters=yes(d.first_match, d.series_counts, "first", ALL_REST),
                    settling=yes(d.first_season, d.season_counts, "first", ALL_REST), halves=d.half.map({"early": "first", "late": ALL_REST}))


def rows(career, section: str) -> dict:
    """{'bat': every innings, 'bowl': every spell, 'match': every bowler's match} of a competition, each with every group."""
    from .keep import on_career
    return on_career(career, ("luck_rows", section), lambda: _rows(career, section))


def _rows(career, section: str) -> dict:
    m = career.matches[career.matches.section == section]
    ids = m.match_id
    kind = KIND.get(m.format.iloc[0], "one") if len(m) else "one"
    b = A._with_match(career.batting[career.batting.did_bat], career, ids).merge(A.entry_scores(career), on=["match_id", "innings_no", "position"], how="left")
    w = A._with_match(career.bowling[career.bowling.balls > 0], career, ids)
    strength = A.team_strength(career, ids)
    host = MO.host_of(career)
    sl = BI.slots(career, ids, kind).set_index(["match_id", "innings_no"]).slot
    big, fourth = TD.pressure_games(career, ids)
    out = {}
    for side, d in (("bat", b), ("bowl", w)):
        d = d.assign(first=(d.team == d.batted_first).map({True: "Batting first", False: "Chasing"}), host=d.match_id.map(host),
                     slot=[sl.get(k) for k in zip(d.match_id, d.innings_no)],
                     clutch=np.where(d.match_id.isin(big) | pd.Series([k in fourth for k in zip(d.match_id, d.innings_no)], index=d.index, dtype=bool), "big", ALL_REST),
                     strength=A.opposition_strength(d, strength) if len(d) else None)
        out[side] = d
    out["bat"]["situation"] = situation_of(out["bat"], kind)
    out["bat"]["quarter"] = WK.named(career, out["bat"].assign(section=section))
    inn, bm = PT.tag(career, ids)
    if len(inn):
        out["bat"] = out["bat"].merge(_flags(inn)[["match_id", "innings_no", "player", "bounce", "starters", "settling", "halves"]], on=["match_id", "innings_no", "player"], how="left")
    else:
        out["bat"] = out["bat"].assign(**{k: None for k in ("bounce", "starters", "settling", "halves")})
    # the innings straight after a hundred (Player stories, After a hundred), in the order played
    d = out["bat"].sort_values(["date", "match_id", "innings_no"], kind="stable")
    was = (d.runs >= 100).groupby(d.player).shift(1)
    out["bat"]["hundred"] = pd.Series(np.where(was.fillna(False).astype(bool), "after", ALL_REST), index=d.index)
    out["bat"]["a_hundred"] = out["bat"].runs >= 100
    out["bat"]["a_failure"] = out["bat"].out.astype(bool) & (out["bat"].runs < PT.FAIL_UNDER)
    out["match"] = _flags(bm) if len(bm) else bm.assign(bounce=None, starters=None, settling=None, halves=None)
    out["match"]["a_failure"] = out["match"].wickets == 0
    for k in out:
        out[k] = out[k].assign(section=section)
    return out


def valued(d: pd.DataFrame, measure: str) -> pd.DataFrame:
    """The rows with `y`, what each was worth against the player's own usual in that competition: batting, runs less their
    average for the time out; "economy", runs saved a ball; "average", runs saved for the wickets taken."""
    by = [d.player, d.section]
    t = lambda c: d[c].astype(float).groupby(by).transform("sum")   # noqa: E731
    if measure == "bat":
        return d.assign(y=d.runs - d.out.astype(int) * t("runs") / t("out").clip(lower=1))
    if measure == "economy":
        return d.assign(y=t("runs") / t("balls") - d.runs / d.balls)
    usual = d.runs.sum() / max(d.wickets.sum(), 1)
    own = (t("runs") / t("wickets").where(t("wickets") > 0)).fillna(usual)
    return d.assign(y=d.wickets * own - d.runs)


def fair(v: pd.DataFrame, by: str) -> pd.DataFrame:
    """The values with what random order alone does to "the ones after a hundred (or a failure)" taken out (AFTER), so a
    player whose innings came in no order at all shows no gap; every other split as it is."""
    if by not in AFTER or v.empty:
        return v
    who = [v.player, v.section]
    on, was = (v[by] == "after").astype(float), v[AFTER[by]].astype(bool)
    n = v.y.groupby(who).transform("size")
    a = on.groupby(who).transform("sum")
    m = v.y.where(was).groupby(who).transform("mean").fillna(0)        # what a hundred (or a failure) was worth to them
    each = m / (n - 1).clip(lower=1)
    return v.assign(y=v.y + np.where(on > 0, each, -each * a / (n - a).clip(lower=1)))


def measures(kind_or_side: str, by: str) -> tuple[str, str]:
    """(which rows, which measure is standard) for a side and a group."""
    if kind_or_side == "bat":
        return "bat", "bat"
    return ("match", "average") if by in BOWL_MATCH else ("bowl", "economy")


def traits(career, secs: tuple[str, ...]) -> dict:
    """{(side, group, measure): what realluck.trait says of it} over the whole of these competitions together."""
    from .keep import by_matches, on_career

    def make():
        got = {}
        of = [rows(career, s) for s in secs]
        for side, table, groups, ms in (("bat", "bat", BAT, ("bat",)), ("bowl", "bowl", BOWL, ("economy", "average")), ("bowl", "match", BOWL_MATCH, ("average",))):
            d = pd.concat([r[table] for r in of], ignore_index=True)
            if d.empty:
                continue
            for measure in ms:
                v = valued(d, measure)
                for g in groups:
                    if v[g].notna().any():
                        got[(side, g, measure)] = RL.trait(fair(v, g)[["player", g, "y", "balls"]], g, "y", "balls" if measure == "economy" else None)
        return got
    ids = career.matches[career.matches.section.isin(secs)].match_id
    return on_career(career, ("luck_traits", secs), lambda: by_matches(career, "luck_traits", ids, make, ("ccstats.luckgroups",), extra=secs))


def _of_player(career, secs: tuple, table: str, player: str) -> pd.DataFrame:
    """One player's rows in these competitions (the whole table is split by player once: a page asks for hundreds of them, and
    looking through every innings each time took most of a minute with every format together)."""
    from .keep import on_career

    def make():
        d = pd.concat([rows(career, s)[table] for s in secs], ignore_index=True)
        d = d.sort_values("player", kind="stable").reset_index(drop=True)
        # (each player's rows side by side, so taking them is a slice; two copies over, in one piece)
        n = d.groupby("player", sort=False).size()
        end = n.cumsum()
        return d.copy(), dict(zip(n.index, zip((end - n).tolist(), end.tolist())))
    d, at = on_career(career, ("luck_by_player", secs, table), make)
    a, b = at.get(player, (0, 0))
    return d.iloc[a:b]


def judge(career, secs, player: str, side: str, by: str, which, better: bool | None = True, ids=None, measure: str = "", own=None) -> dict:
    """One player in one group of a split: realluck.judge's answer, with `unit` (what its gap counts: "runs an innings",
    "runs an over" or "runs a spell"), `beyond` (judged beyond what it does to everybody) and `own` (the player's own part).
    `ids`: only their innings in these matches; `own`: their rows as the page has them, with the group in a column `by`."""
    secs = tuple(s for s in secs)
    table, usual_measure = measures(side, by)
    measure = measure or usual_measure
    t = traits(career, secs).get((side, by, measure))
    d = own[own.player == player] if own is not None else _of_player(career, secs, table, player)
    if ids is not None:
        d = d[d.match_id.isin(set(ids))]
    none = dict(state=RL.EARLY, sure=None, gap=None, expect=None, all=None, n=0)
    if t is None or d.empty:
        return none
    known = d[by].notna()
    there = int((d[by][known].astype(str) == str(which)).sum())
    if there < RL.MIN_THERE or int(known.sum()) - there < RL.MIN_THERE:       # (too few to say anything: nothing to work out)
        return dict(none, n=there, unit="runs an over" if measure == "economy" else "runs an innings" if side == "bat" else "runs a spell", beyond=by in BEYOND, own=None)
    v = fair(valued(d, measure), by)
    size = float(d.runs.sum() / len(d)) if measure != "economy" else float(d.runs.sum() / d.balls.sum())
    least = RL.MATTERS["bowl" if measure == "economy" else "bat"] * size
    j = RL.split(t, v, by, which, better, by in BEYOND, "balls" if measure == "economy" else None, least)
    k = 6 if measure == "economy" else 1
    if by in KEPT and j["expect"] is not None:
        j["expect"], j["all"] = j["expect"] - j["all"], 0.0
    for c in ("gap", "expect", "all"):
        j[c] = None if j[c] is None else j[c] * k
    return dict(j, unit="runs an over" if measure == "economy" else "runs an innings" if side == "bat" else "runs a spell", beyond=by in BEYOND,
                own=None if j["expect"] is None else j["expect"] - j["all"])


# --------------------------------------------------------------------------- the side wins more when they fire
def fires(career, section: str) -> dict:
    """How often each player's side won with and without a big score (or haul) of theirs, judged like the splits: {side:
    (trait, rows)}; the rows one per match played: player, fired, y (won, less the player's usual share of wins)."""
    from .keep import on_career

    def make():
        from . import players as PL
        ids = set(career.matches[career.matches.section == section].match_id)
        bar = bars_for(PL.kind_of_ids(career, ids))
        res = PL._outcomes(career, ids)
        p = PL._matches_of(career, ids)
        p = p.assign(r=[res.get(k, "NR") for k in zip(p.match_id, p.team)])
        p = p[p.r.isin(["W", "L", "D"])]
        inn, sp = PL.innings(career, ids), PL.spells(career, ids)
        out = {}
        for side, d in (("bat", inn[inn.runs >= bar["big"]]), ("bowl", sp[sp.wickets >= bar["haul"]])):
            on = set(zip(d.match_id, d.player))
            x = p.assign(fired=["yes" if k in on else "no" for k in zip(p.match_id, p.player)], won=(p.r == "W").astype(float))
            x = x.assign(y=x.won - x.won.groupby(x.player).transform("mean"))
            out[side] = (RL.trait(x, "fired"), x)
        return out
    return on_career(career, ("luck_fires", section), make)


def _fires_of(career, sections) -> dict:
    """`fires` over several competitions: each match beside the player's usual share of wins in its own, then all together."""
    secs = tuple([sections] if isinstance(sections, str) else dict.fromkeys(sections))
    if len(secs) == 1:
        return fires(career, secs[0])
    from .keep import on_career

    def make():
        of = [fires(career, s) for s in secs]
        out = {}
        for side in ("bat", "bowl"):
            x = pd.concat([f[side][1].assign(section=s) for f, s in zip(of, secs)], ignore_index=True)
            out[side] = (RL.trait(x, "fired"), x)
        return out
    return on_career(career, ("luck_fires", secs), make)


def fire(career, section, player: str, side: str, ids=None) -> dict:
    """Whether the player's side really wins more when they fire: realluck.judge's answer, in points of win chance. `section`: a
    competition, or several."""
    t, x = _fires_of(career, section)[side]
    x = x[x.player == player]
    if ids is not None:
        x = x[x.match_id.isin(set(ids))]
        x = x.assign(y=x.won - (x.won.groupby(x.section).transform("mean") if "section" in x else x.won.mean()))
    j = RL.split(t, x, "fired", "yes", True, False, None, 0.05)
    for c in ("gap", "expect", "all"):
        j[c] = None if j[c] is None else j[c] * 100
    return dict(j, unit="points", beyond=False, own=None if j["expect"] is None else j["expect"] - j["all"])

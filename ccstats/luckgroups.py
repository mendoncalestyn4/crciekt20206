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
from .bygroup import at_matches, rows_of
from .keep import match_flags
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
    b = career.batting[career.batting.did_bat & career.batting.match_id.isin(ids)]
    b = A.came_in(career, A._with_match(b, career, ids), b)
    w = A._with_match(career.bowling[career.bowling.balls > 0], career, ids)
    strength = A.team_strength(career, ids)
    host = MO.host_of(career)
    sl = BI.slots(career, ids, kind)
    sl = dict(zip(zip(sl.match_id.tolist(), sl.innings_no.tolist()), sl.slot.tolist()))
    big, fourth = TD.pressure_games(career, ids)
    out = {}
    for side, d in (("bat", b), ("bowl", w)):
        which = list(zip(d.match_id.tolist(), d.innings_no.tolist()))
        d = d.assign(first=(d.team == d.batted_first).map({True: "Batting first", False: "Chasing"}), host=d.match_id.map(host),
                     slot=[sl.get(k) for k in which],
                     clutch=np.where(d.match_id.isin(big) | pd.Series([k in fourth for k in which], index=d.index, dtype=bool), "big", ALL_REST),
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
    # (each player's own total in that competition, beside every row of theirs: 24 December, in whole numbers)
    p, names = pd.factorize(d.player)
    s, secs = pd.factorize(d.section)
    who = p * max(len(secs), 1) + s
    n = max(len(names), 1) * max(len(secs), 1)
    col = lambda c: d[c].to_numpy(dtype="float64")   # noqa: E731
    t = lambda c: np.bincount(who, col(c), n)[who]   # noqa: E731
    with np.errstate(divide="ignore", invalid="ignore"):
        if measure == "bat":
            y = col("runs") - col("out") * t("runs") / np.maximum(t("out"), 1)
        elif measure == "economy":
            y = t("runs") / t("balls") - col("runs") / col("balls")
        else:
            usual, took = d.runs.sum() / max(d.wickets.sum(), 1), t("wickets")
            y = col("wickets") * np.where(took > 0, t("runs") / took, usual) - col("runs")
    return d.assign(y=y)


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
    return on_career(career, ("luck_traits", secs), lambda: by_matches(career, "luck_traits", career.matches[career.matches.section.isin(secs)].match_id,
                                                                       make, ("ccstats.luckgroups",), extra=secs))


_EACH = tuple((side, table, g, m) for side, table, groups, ms in (("bat", "bat", BAT, ("bat",)), ("bowl", "bowl", BOWL, ("economy", "average")), ("bowl", "match", BOWL_MATCH, ("average",)))
              for m in ms for g in groups)


def trait_for(career, secs: tuple[str, ...], side: str, group: str, measure: str) -> dict | None:
    """One of `traits`: of several competitions, from each one's own sums (24 December: a player's page of five formats waited a second and a half for all
    thirty of them, worked out from every innings again)."""
    from .keep import on_career
    if len(secs) == 1:
        return traits(career, secs).get((side, group, measure))
    table = next((t for s, t, g, m in _EACH if (s, g, m) == (side, group, measure)), None)

    def sums(s: str):
        def make():
            d = rows(career, s)[table]
            if d.empty or not d[group].notna().any():
                return None
            v = on_career(career, ("luck_valued", s, table, measure), lambda: valued(d, measure))
            return RL.trait_sums(fair(v, group)[["player", group, "y", "balls"]], group, "y", "balls" if measure == "economy" else None)
        return on_career(career, ("luck_sums", s, side, group, measure), make)

    def make():
        parts = [x for x in map(sums, secs) if x is not None]
        return RL.trait_of(parts) if parts else None
    return None if table is None else on_career(career, ("luck_trait", secs, side, group, measure), make)


def _of_player(career, secs: tuple, table: str, player: str) -> pd.DataFrame:
    """One player's rows in these competitions, one competition after the other (found once for everybody: a page asks for hundreds of them)."""
    from .keep import on_career
    there = [s for s in secs if player in on_career(career, ("luck_who", s, table), lambda s=s: frozenset(rows(career, s)[table].player))] or list(secs[:1])
    each = [rows_of(career, rows(career, s)[table], "player", player) for s in there]
    return each[0].reset_index(drop=True) if len(each) == 1 else pd.concat(each, ignore_index=True)


def _own_rows(career, secs: tuple, table: str, player: str, ids) -> pd.DataFrame:
    """A player's rows in these competitions, of these matches only when some are given: found once for the dozen splits a page asks about."""
    from .keep import ids_key, lately

    def make():
        d = _of_player(career, secs, table, player)
        if ids is None or d.empty:
            return d
        keep = match_flags(career, ids)[at_matches(career, d.match_id)]
        return d if keep.all() else d[keep]
    return lately(career, ("luck_own", secs, table, player, None if ids is None else ids_key(ids)), make)


def _own_worth(career, secs: tuple, table: str, player: str, ids, d: pd.DataFrame, measure: str) -> pd.DataFrame:
    """What each of those rows was worth (`valued`), once for them."""
    from .keep import ids_key, lately
    return lately(career, ("luck_worth", secs, table, player, None if ids is None else ids_key(ids), measure), lambda: valued(d, measure))


def judge(career, secs, player: str, side: str, by: str, which, better: bool | None = True, ids=None, measure: str = "", own=None) -> dict:
    """One player in one group of a split: realluck.judge's answer, with `unit` (what its gap counts: "runs an innings",
    "runs an over" or "runs a spell"), `beyond` (judged beyond what it does to everybody) and `own` (the player's own part).
    `ids`: only their innings in these matches; `own`: their rows as the page has them, with the group in a column `by`."""
    secs = tuple(s for s in secs)
    table, usual_measure = measures(side, by)
    measure = measure or usual_measure
    t = trait_for(career, secs, side, by, measure)
    none = dict(state=RL.EARLY, sure=None, gap=None, expect=None, all=None, n=0)
    if own is not None:
        d = own if own.empty else own[own.player.to_numpy() == player]
        if ids is not None and not d.empty:
            d = d[match_flags(career, ids)[at_matches(career, d.match_id)]]
    else:
        d = _own_rows(career, secs, table, player, ids)
    if t is None or d.empty:
        return none
    # (their own rows as plain lists: 24 December, a page asks for a dozen of these)
    said = d[by].to_numpy(dtype=object)
    known = np.array([not (x is None or x != x) for x in said.tolist()], dtype=bool)
    on = np.array([str(x) == str(which) for x in said.tolist()], dtype=bool) & known
    there = int(on.sum())
    if there < RL.MIN_THERE or int(known.sum()) - there < RL.MIN_THERE:       # (too few to say anything: nothing to work out)
        return dict(none, n=there, unit="runs an over" if measure == "economy" else "runs an innings" if side == "bat" else "runs a spell", beyond=by in BEYOND, own=None)
    v = fair(valued(d, measure) if own is not None else _own_worth(career, secs, table, player, ids, d, measure), by)
    size = float(d.runs.sum() / len(d)) if measure != "economy" else float(d.runs.sum() / d.balls.sum())
    least = RL.MATTERS["bowl" if measure == "economy" else "bat"] * size
    w = v.balls.to_numpy(float)[known] if measure == "economy" else np.ones(int(known.sum()))
    y = v.y.to_numpy(float)[known] * w
    on = on[known]
    j = RL.judge(t, player, which, there, float(w[on].sum()), float(y[on].sum()), len(w), float(w.sum()), float(y.sum()), by in BEYOND, better, least)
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

"""How exciting a match was, 0 to 10, with the reasons: the new site's rating (NEW_SITE_PLAN.md, section 14), judged on
the whole match, not just its finish (the owner's answer of 18 December: "ranked based on the whole match, not just
the finish"; on the owner's save, 4 in 10 of the games whose win chance swung most were rated under 3).

The old site's score (winprob.match_rating) gave the tightest normal finish only 3 or 4 points and missed what
the scorecard shows plainly, so a 1-wicket Test win after trailing by 115 on first innings scored 4.1. This one:

  the finish     up to 5   a tie 5, a tie and a super over 6½ (the top finish there is); a 1-run or last-ball win 5;
                           otherwise smoothly less (a chase counts its wickets in hand and its balls left, whichever
                           was tighter, and a win by wickets counts by what was still needed when the last wicket
                           fell: the last pair making 12 in a T20, 20 in a one-day game or 30 in a Test is the full
                           finish, making 1 half of it); a draw with the last pair holding on, or the chasers just
                           short, up to 5
  twists and     up to 2   the swings of the whole match: how far the win chance moved, wicket by wicket (only the
  turns                    points the win-chance model judged from enough matches), and how often the favourite changed
  a comeback     up to 1½  how far behind the winners were at their worst. Read from the scorecard: in the last
                           innings, the runs still needed against what the wickets left usually add (from the
                           section's own partnerships); in a Test, a first-innings deficit turned round; or, where
                           the win-chance model sees one (from 8 matches or more), the winner's chance under 25%
  the stakes     up to 1   a final or a series decider 1; a semi-final, qualifier or eliminator 0.7; a league (or group)
                           game near the end between two sides in the race to go through (or for the title, where
                           there are no knockouts) 0.7, from the points table before it; levelling a series, or
                           another knockout, 0.5
  big moments    up to 1/2 a hundred, a big haul, both sides scoring big, a big chase; 1/4 each
  a shock        up to 1/2 the winners' chance before the game (the team ratings as they stood, weighed for how well
                           they predict results in the competition): under 35% a shock, 15% or less the full 1/2.
                           The parts can add up to over 10: the rating stops at 10

A game shortened by rain is judged on its margin only (its target and overs weren't the full ones)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from . import partnerships as P
from . import winprob as W
from .stats import a_an, bars_for, round_half, series_score, series_winner

FINISH, TWISTS, COMEBACK, STAKES, SHOW = 5.0, 2.0, 1.5, 1.0, 0.5
# twists and turns: the total swing of the win chance (in points, the whole match) for full marks (about the top
# tenth of games on the owner's save), and the changes of favourite for full marks
SWING_FULL = {"t20": 200.0, "one": 200.0, "multi": 260.0}
FLIPS_FULL = 6
SUPER_OVER = 1.3          # a tie and a super over: more than any other finish (so it stays at the top, 18 December)
LAST_PAIR_FULL = {"t20": 12, "one": 20, "multi": 30}   # runs the last pair had to make for a 1-wicket win's full finish
SHOCK = 0.5               # a shock result: up to 1/2 more (the parts can then add up to over 10; the rating stops at 10)
SHOCK_UNDER, SHOCK_AT = 0.35, 0.15   # the winners' chance before the game: under 35% a shock, 15% or less the full 1/2
LATE_GAMES = 3            # league games left (for either side) for a game to be "in the last rounds"
BALLS = {"T20": 120, "T20I": 120, "The Hundred": 100, "ODI": 300, "List A": 300}
RUN_SCALE = {"t20": 8, "one": 15, "multi": 40}      # the margin (above 1 run) that leaves about a third of the finish
WICKETS_LEFT = {1: 1.0, 2: 0.75, 3: 0.5, 4: 0.3, 5: 0.15}
BIG_CHASE = {"t20": 200, "one": 320, "multi": 300}
BIG_BOTH = {"t20": 180, "one": 320}
DRAW_DOWN = {9: 1.0, 8: 0.7, 7: 0.4}


def expected_left(career, ids) -> dict[int, float]:
    """After k wickets (0-9): what the wickets left usually add in these matches (the mean stand for each wicket)."""
    st = P.stands(career, ids)
    if st.empty:
        return {}
    mean = st.groupby("wicket").runs.mean().reindex(range(1, 11)).fillna(0.0)
    return {k: float(mean.loc[k + 1:].sum()) for k in range(10)}


def chance_chasing(needed: float, down: int, expected: dict[int, float]) -> float:
    """A plain chance for the side chasing: the runs needed against what its wickets left usually add (needing
    exactly that is even; twice that, about 1 in 9)."""
    if needed <= 0:
        return 1.0
    e = expected.get(int(down), 0.0)
    if e <= 0:
        return 0.0
    return 1 / (1 + (needed / e) ** 3)


def _chase(inn: pd.DataFrame, fow: pd.DataFrame) -> tuple[str, int, list[tuple[int, int]]]:
    """The last innings as a chase: (the side chasing, the target, (wickets down, score) at its start and after
    every wicket)."""
    last, before = inn.iloc[-1], inn.iloc[:-1]
    target = int(before[before.team != last.team].runs.sum() - before[before.team == last.team].runs.sum() + 1)
    falls = fow[fow.innings_no == last.innings_no].sort_values("wicket")
    return last.team, target, [(0, 0)] + [(int(w), int(s)) for w, s in zip(falls.wicket, falls.score)]


def _real_chase(r, inn: pd.DataFrame, kind: str) -> bool:
    """The last innings was a chase to the end: a one-innings game's second, or a Test's fourth (not after an innings
    win), never a game shortened by rain."""
    if bool(getattr(r, "rain", False)):
        return False
    return len(inn) == 2 if kind != "multi" else (len(inn) == 4 and not r.innings_win)


def finish(r, inn: pd.DataFrame, kind: str, fow: pd.DataFrame | None = None) -> tuple[float, str]:
    """0 to 1 (SUPER_OVER for a super over, the top finish there is): how tight the result was, and the words for it.
    `fow`: the falls of wickets, for what the last pair had to make."""
    if r.super_over:
        return SUPER_OVER, "tied, and a super over"
    if r.result_type == "tie":
        return 1.0, "tied"
    if r.innings_win:
        return 0.0, ""
    if pd.notna(r.margin_runs) and r.winner:
        f = math.exp(-(max(r.margin_runs, 1) - 1) / RUN_SCALE[kind])
        return f, (f"won by {int(r.margin_runs)} run{'s' if r.margin_runs != 1 else ''}" if f >= 0.15 else "")
    if pd.notna(r.margin_wickets) and r.winner:
        wk, bl, left, last = WICKETS_LEFT.get(int(r.margin_wickets), 0.0), 0.0, None, ""
        if kind != "multi" and r.format in BALLS and not bool(getattr(r, "rain", False)) and len(inn) == 2:
            left = max(BALLS[r.format] - int(inn.balls.iloc[-1]), 0)
            bl = math.exp(-left / (BALLS[r.format] * 0.05))      # T20: 3 balls left keep 0.61, 6 balls 0.37
        # by what was still needed when the last wicket fell (18 December, the owner's save: a last pair needing 20
        # is a thriller with overs to spare; one needing 1 isn't, off the last over or not)
        if wk and fow is not None and _real_chase(r, inn, kind):
            _, target, states = _chase(inn, fow)
            at = dict(states).get(10 - int(r.margin_wickets))
            if at is not None:
                need = max(target - at, 0)
                wk *= 0.5 + 0.5 * min(1.0, need / LAST_PAIR_FULL[kind])
                if need >= LAST_PAIR_FULL[kind] / 2 and int(r.margin_wickets) <= 2:
                    pair = "the last pair" if int(r.margin_wickets) == 1 else "the ninth-wicket pair"
                    last = f", {pair} making {need}"
        f = 1 - (1 - wk) * (1 - bl)                               # tight on wickets or on balls; both, tighter still
        words = f"won by {int(r.margin_wickets)} wicket{'s' if r.margin_wickets > 1 else ''}"
        if left is not None and left <= BALLS[r.format] * 0.05:
            words += " off the last ball" if left == 0 else f" with {left} ball{'s' if left > 1 else ''} left"
        return f, ((words + last) if f >= 0.15 else "")
    if r.result_type == "draw" and len(inn) == 4:
        down = int(inn.wickets.iloc[-1])
        f, words = DRAW_DOWN.get(down, 0.0), f"drawn with {down} down"
        last, before = inn.iloc[-1], inn.iloc[:-1]
        short = int(before[before.team != last.team].runs.sum() - before[before.team == last.team].runs.sum() + 1
                    - last.runs)
        if 0 < short <= 60 and math.exp(-(short - 1) / RUN_SCALE[kind]) > f:   # chasing, and nearly there
            f = math.exp(-(short - 1) / RUN_SCALE[kind])
            words = f"drawn {short} run{'s' if short != 1 else ''} short of the target"
        return f, (words if f >= 0.15 else "")
    return 0.0, ""


def comeback(r, inn: pd.DataFrame, fow: pd.DataFrame, kind: str, expected: dict[int, float],
             line: pd.DataFrame | None = None) -> tuple[float, str]:
    """0 to 1: how far behind the winners were at their worst, and the words for it."""
    best, words = 0.0, ""
    if r.winner and expected and _real_chase(r, inn, kind):
        chaser, target, states = _chase(inn, fow)
        if chaser == r.winner:   # they chased it down: their worst moment in the chase
            low, at = 1.0, None
            for down, score in states:
                if down < 10:
                    ch = chance_chasing(target - score, down, expected)
                    if ch < low:
                        low, at = ch, (down, score)
            fb = min(1.0, max(0.0, (0.35 - low) / 0.30))
            if at and fb > best:
                best, words = fb, f"{at[1]}/{at[0]} needing {target - at[1]}"
        elif kind == "multi":   # they defended it: the chasers' best moment with two wickets or more still in hand
            high, at = 0.0, None
            for down, score in states:
                if down < 9:     # the last pair is the finish itself, counted there
                    ch = chance_chasing(target - score, down, expected)
                    if ch > high:
                        high, at = ch, (down, score)
            fb = min(1.0, max(0.0, (high - 0.65) / 0.30))
            if at and fb > best:
                best, words = fb, (f"{chaser} needed only {target} with all ten wickets left" if at == (0, 0) else
                                   f"{chaser} were {at[1]}/{at[0]} needing {target - at[1]}")
    if kind == "multi" and r.winner and len(inn) >= 3:
        first = inn[inn.innings_no <= 2]
        if len(first) == 2 and first.team.nunique() == 2:
            mine = int(first[first.team == r.winner].runs.sum())
            theirs = int(first[first.team != r.winner].runs.sum())
            if theirs > mine and min(1.0, (theirs - mine) / 150) > best:
                best, words = min(1.0, (theirs - mine) / 150), f"{theirs - mine} behind on first innings"
    low = model_low(line)
    if low and low[0] < 25 and 1 - low[0] / 25 > best:
        best, words = 1 - low[0] / 25, f"from {low[0]:.0f}%"
    return best, (f"a comeback ({words})" if best >= 0.2 else "")


def twists(line: pd.DataFrame | None, kind: str) -> tuple[float, str]:
    """0 to 1: the twists and turns of the whole match, from the win-chance line (wicket by wicket, only the points
    judged from enough matches): how far the chances moved in all, and how often the favourite changed."""
    if line is None or line.empty:
        return 0.0, ""
    ok = line[line.n >= W.MIN_GAMES]
    cols = [c for c in ("W", "D", "L", "T") if c in ok.columns]
    if len(ok) < 3 or not cols:
        return 0.0, ""
    p = ok[cols].astype(float).fillna(0.0).to_numpy()
    swing = float(np.abs(np.diff(p, axis=0)).sum() / 2)     # how far the chances moved, step by step (points)
    flips = int((np.diff(p.argmax(axis=1)) != 0).sum())     # the favourite changing
    t = min(1.0, 0.65 * swing / SWING_FULL[kind] + 0.35 * min(1.0, flips / FLIPS_FULL))
    if t < 0.25:
        return t, ""
    return t, (f"the favourite changed {flips} times" if flips >= 3 else f"the win chance swung {swing:.0f} points")


def model_low(line: pd.DataFrame | None) -> tuple[float, str] | None:
    """The winner's lowest chance on the win-chance line, counting only the points the model judged from enough
    matches (in a section of two matches it says 0% from one other game, which means nothing)."""
    if line is None or line.empty or line.attrs.get("outcome") not in ("W", "L"):
        return None
    ok = line[line.n >= W.MIN_GAMES]
    ch = (ok.W if line.attrs["outcome"] == "W" else ok.L).astype(float).dropna()
    if ch.empty:
        return None
    i = ch.idxmin()
    return float(ch[i]), str(ok.label[i])


def stakes(r, series: pd.DataFrame | None, race: tuple[float, str] | None = None) -> tuple[float, str]:
    """0 to 1: what was riding on it. `series`: the other matches of its series, if it's part of one. `race`: what a
    league game meant to the race for the playoffs or the title (league_race)."""
    if race and not r.knockout and race[0] > 0:
        base = stakes(r, series)
        return race if race[0] > base[0] else base
    if r.knockout:
        stage = str(r.stage)
        if stage == "Final":
            return 1.0, "a final"
        if stage in ("Semi-final", "Qualifier 1", "Qualifier 2", "Eliminator"):
            return 0.7, f"{a_an(stage)} {stage.lower()}"
        return 0.5, "a knockout"
    if series is not None and len(series) and pd.notna(r.series_length) and r.series_length > 1:
        before = series[series.series_match_no < r.series_match_no]
        a, b, _ = series_score(before, r.home)
        if r.series_match_no == r.series_length and a == b:
            return 1.0, "a series decider"
        who = series_winner(r.winner, getattr(r, "result_type", ""), getattr(r, "tiebreak_winner", ""))
        if who and ((who == r.home and a + 1 == b) or (who == r.away and b + 1 == a)):
            return 0.5, "levelled the series"
    return 0.0, ""


def big_moments(r, inn: pd.DataFrame, top_score: int, top_haul: int, kind: str) -> tuple[float, str]:
    """0 to 1: a hundred, a big haul, both sides scoring big, a big chase (half each)."""
    bits = []
    if top_score >= 100:
        bits.append("a hundred")
    if top_haul >= bars_for(kind)["headline_haul"]:
        bits.append(f"{a_an(top_haul)} {top_haul}-wicket haul")
    if kind in BIG_BOTH and len(inn) == 2 and inn.runs.min() >= BIG_BOTH[kind]:
        bits.append("both sides scored big")
    if r.winner and _real_chase(r, inn, kind) and inn.iloc[-1].team == r.winner:
        last, before = inn.iloc[-1], inn.iloc[:-1]
        target = int(before[before.team != last.team].runs.sum() - before[before.team == last.team].runs.sum() + 1)
        if target - 1 >= BIG_CHASE[kind]:
            bits.append(f"chased {target}")
    return min(1.0, len(bits) / 2), ", ".join(bits)


def shock(chance: float | None) -> tuple[float, str]:
    """0 to 1: how much of a shock the result was, from the winners' chance before the game (0 to 1, None when it
    isn't known): nothing from 35% up, the full shock at 15% or less."""
    # (judged on the chance as it's shown, whole per cent: 34.9% would read "35%" beside "under 35%")
    if chance is None or round(chance * 100) >= SHOCK_UNDER * 100:
        return 0.0, ""
    return (min(1.0, (SHOCK_UNDER - chance) / (SHOCK_UNDER - SHOCK_AT)),
            f"a shock result (the winners had {a_an(round(chance * 100))} {round(chance * 100)}% chance before it)")


def shock_chances(career, m: pd.DataFrame) -> dict:
    """Each decided match's winners' chance before it (0 to 1), from the team ratings as they stood then, weighed for
    the competition (rankings.chance_scale: in a league where the ratings barely predict results, nothing is a shock)."""
    from .rankings import chance_scale, team_elo, win_chance
    out = {}
    for sec, g in m[m.winner != ""].groupby("section"):
        _, h = team_elo(career, sec)
        if h.empty:
            continue
        before = h.set_index(["match_id", "team"]).before
        scale = chance_scale(career, sec)["scale"]
        for r in g.itertuples():
            a, b = before.get((r.match_id, r.winner)), before.get((r.match_id, r.loser))
            if a is not None and b is not None and r.loser:
                out[r.match_id] = float(win_chance(float(a), float(b), scale))
    return out


def league_race(career, m: pd.DataFrame) -> dict:
    """What each league game meant, from the points table before it: in the last rounds (the last LATE_GAMES league
    games, or the last quarter of a short league), both sides within one win of the last place that goes through
    (or, with no knockouts, of the top) is a race game: {match_id: (0.7, words)}. Bilateral series, tour games and
    knockouts aren't league games, and a league where every side goes through has no race."""
    from .tables import BILATERAL, LIMITED, _groups, draw_leads, points_rule, side_points
    from .teamplay import has_knockouts, qualification_defaults
    out = {}
    every = career.matches[~career.matches.knockout.astype(bool)]
    mine = m[~m.knockout.astype(bool) & ~m.competition.isin(BILATERAL)]
    for (event, season), g in mine.groupby(["event", "season"]):
        lg = every[(every.event == event) & (every.season == season)].sort_values(["date", "match_id"])
        comp, fmt = lg.competition.iloc[0], lg.format.iloc[0]
        _, pts = points_rule(comp, fmt)
        limited = fmt in LIMITED
        leads = draw_leads(career, lg.match_id) if pts and "draw_lead" in pts else {}
        one_win = float(pts["win"]) if pts else 1.0
        d = qualification_defaults(career, event, season)
        knockouts = has_knockouts(career, event)
        split = _groups(lg)
        groups = {t: (label, members) for label, _, members in split for t in members}
        where = "group" if len(split) > 1 else "league"
        per = pd.concat([lg.home, lg.away]).value_counts()
        total = {t: max(int(d["games"]), int(per.get(t, 0))) for t in groups}   # each side's league games
        late = min(LATE_GAMES, max(1, math.ceil(max(total.values(), default=0) / 4)))
        score = dict.fromkeys(groups, 0.0)
        played = dict.fromkeys(groups, 0)
        wanted = set(g.match_id)
        for _, day in lg.groupby("date", sort=True):
            for r in day.itertuples():
                a, b = r.home, r.away
                if r.match_id not in wanted or a not in groups or b not in groups or groups[a][0] != groups[b][0]:
                    continue
                if max(total[a] - played[a], total[b] - played[b]) > late:
                    continue
                order = sorted((score[t] for t in groups[a][1]), reverse=True)
                if knockouts:
                    places = min(int(d["places"]), len(order))
                    if places >= len(order):
                        continue
                    line, what = (order[places - 1] + order[places]) / 2, "in the race to go through"
                else:
                    line, what = order[0], "in the title race"
                if abs(score[a] - line) <= one_win and abs(score[b] - line) <= one_win:
                    out[r.match_id] = (0.7, f"a late {where} game {what}")
            for r in day.itertuples():
                for team in (r.home, r.away):
                    if team in score:
                        score[team] += (side_points(r, team, pts, limited, leads) if pts else
                                        float(r.winner == team))
                        played[team] += 1
    return out


RATING_COLUMNS = ["match_id", "date", "section", "home", "away", "result", "stage", "rating", "finish", "twists",
                  "comeback", "stakes", "show", "shock", "why", "whys", "rank", "of"]


LINES_FEW = 150    # fewer matches than this are rated here (starting helpers costs a second or two)


def _row(r, inn, fow, series, top_score: int, top_haul: int, line, kind: str, expected: dict,
         extra: dict | None = None) -> dict:
    """One match rated: its parts, the words for them, and the total. `extra`: the league race and the winners'
    chance before the game, when known."""
    extra = extra or {}
    f, fw = finish(r, inn, kind, fow)
    t, tw = twists(line, kind)
    c, cw = comeback(r, inn, fow, kind, expected, line)
    s, sw = stakes(r, series, extra.get("race"))
    b, bw = big_moments(r, inn, top_score, top_haul, kind)
    k, kw = shock(extra.get("shock"))
    parts = dict(finish=round(FINISH * f, 2), twists=round(TWISTS * t, 2), comeback=round(COMEBACK * c, 2),
                 stakes=round(STAKES * s, 2), show=round(SHOW * b, 2), shock=round(SHOCK * k, 2))
    return dict(match_id=r.match_id, date=r.date, section=r.section, home=r.home, away=r.away,
                result=r.result, stage=r.stage, rating=round_half(min(10.0, sum(parts.values()))), **parts,
                why=", ".join(x for x in (fw, tw, cw, sw, bw, kw) if x),
                whys=[fw, tw, cw, sw, bw, kw])   # (the reason of each part, in the order of the parts)


def _rows_batch(states, kind, expected, jobs: list) -> list:
    """One helper's share of the matches rated (each from the section's states and its own match alone); None for a
    match whose win-chance line needs the whole career (it's then rated in the server)."""
    out = []
    for r, inn, fow, series, ts, th, ex in jobs:
        try:
            line = W.match_line(None, r.match_id, states, kind)
        except Exception:   # noqa: BLE001 - not in the states: rated with the career below
            out.append(None)
            continue
        out.append(_row(r, inn, fow, series, ts, th, line, kind, expected, ex))
    return out


ROWS_FEW = 150    # fewer matches than this are rated here (starting helpers costs a second or two)


def rate(career, ids) -> pd.DataFrame:
    """Every match in these ids (one section, so each is judged against its own kind of cricket) rated, best first,
    with each part, the reasons and its place in the section."""
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return pd.DataFrame(columns=RATING_COLUMNS)
    kind = W.kind_of_ids(career, ids)
    states = W.states(career, ids)
    expected = expected_left(career, ids)
    inns = {k: g for k, g in career.innings[career.innings.match_id.isin(m.match_id)].sort_values("innings_no")
            .groupby("match_id")}
    fows = {k: g for k, g in career.fow[career.fow.match_id.isin(m.match_id)].groupby("match_id")}
    top_score = career.batting[career.batting.match_id.isin(m.match_id)].groupby("match_id").runs.max()
    top_haul = career.bowling[career.bowling.match_id.isin(m.match_id)].groupby("match_id").wickets.max()
    # (a series is always within one competition: only these matches are read, so the rating is kept under them)
    series = {k: g for k, g in m[m.series_id != ""].groupby("series_id")}
    from types import SimpleNamespace
    races = league_race(career, m)
    shocks = shock_chances(career, m)
    jobs = []
    for r in m.itertuples(index=False):
        inn = inns.get(r.match_id)
        if inn is None or inn.empty:
            continue
        jobs.append((SimpleNamespace(**r._asdict()), inn, fows.get(r.match_id, career.fow.iloc[0:0]),
                     series.get(r.series_id) if r.series_id else None, int(top_score.get(r.match_id, 0)),
                     int(top_haul.get(r.match_id, 0)),
                     dict(race=races.get(r.match_id), shock=shocks.get(r.match_id))))
    # every match rated on all the computer's cores for a big section (cores.py), else here: the same rows either way
    from functools import partial
    from .cores import helpers_for, share_out
    got = share_out(partial(_rows_batch, states, kind, expected), jobs, helpers_for(len(jobs), ROWS_FEW))
    if got is None:
        got = _rows_batch(states, kind, expected, jobs)
    rows = [row if row is not None else
            _row(r, inn, fow, sr, ts, th, W.match_line(career, r.match_id, states, kind), kind, expected, ex)
            for row, (r, inn, fow, sr, ts, th, ex) in zip(got, jobs)]
    d = pd.DataFrame(rows, columns=RATING_COLUMNS[:-2])
    d["rank"] = d.rating.rank(ascending=False, method="min").astype(int)
    d["of"] = len(d)
    return d.sort_values(["rating", "date"], ascending=[False, False]).reset_index(drop=True)

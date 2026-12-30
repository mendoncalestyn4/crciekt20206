"""How exciting a match was, 0 to 10, with the reasons, judged on the whole match and tried on famous real ones (the owner, 23 December: "try to find all
rating and numbers and fix their logic to very realistic result"; the trials: design/ratings/README.md). Before, the parts were simply added up and the
finish gave at most 5, so a usual match got 2.1 and a win after following on 3.6. Now any one of the three things that make a match great can carry it
most of the way, and together they get it to 10.

The drama, up to 9.2 points on top of the 1 every match starts from:

  the finish     how tight it was at the end. A win by n runs: 1 / (1 + ((n - 1) / s) squared), s 12 in T20 cricket, 22 in one-day cricket, 45 over several
                 days (a 1-run win is the full finish, one by s + 1 runs half of it). A chase by the wickets in hand (one 1, two 0.8, three 0.5, four 0.28; over
                 several days one 1, two 0.85, three 0.6, four 0.4), down to half of that when hardly any runs were needed as the last wicket fell; or by the
                 balls left (none is the full finish; 7 in T20 cricket and 15 in one-day cricket half), less with many wickets in hand. A draw by the wickets
                 down (nine 1, eight 0.8, seven 0.55, six 0.35, five 0.2) when a side was hanging on, more for batting out a day, or by the runs it ended short.
                 A tie 1.05, a super over 1.15
  twists and     how far the win chance (winmodel.py) moved in all, wicket by wicket (330 points is full), and how often there was a new favourite (past 55%
  turns          after the other side had been: 5 times is full)
  a comeback     the winners' lowest chance on the way (3% is the full comeback, 10% 0.78, 20% 0.42, 30% 0.15, 40% nothing), and a win after following on

Each makes up a share of what the others leave: drama = 1 - (1 - 0.74 finish) x (1 - 0.5 twists) x (1 - 0.62 comeback). What each gave is told in points that
add up to the rating. On top of it:

  the stakes     up to 1   a final or a series decider 1; a semi-final, qualifier or eliminator 0.7; a league (or group) game near the end between two sides
                           in the race to go through (or for the title, where there are no knockouts) 0.7, from the points table before it; levelling a
                           series, or another knockout, 0.5
  big moments    up to 1/2 a hundred, a big haul, both sides scoring big, a big chase; 1/4 each
  a shock        up to 1/2 the winners' chance before the game (the team ratings as they stood, weighed for how well they predict results in the
                           competition): under 35% a shock, 15% or less the full 1/2

What is over 9 counts at 0.6, and nothing is over 10. On 29 famous matches it is 0.6 of a point from what people say of them (it was 2.4); on the owner's save a
usual match gets 4.4 to 4.9, the best tenth 8.4 or more, and 1 in 100 gets 9.8.

A game shortened by rain is judged on its margin only (its target and overs weren't the full ones)."""

from __future__ import annotations

import math
from itertools import groupby

import numpy as np
import pandas as pd

from . import winmodel as WM
from . import winprob as W
from .stats import begun_in, a_an, bars_for, counted, often, poss, round_half, series_score, series_winner

START, DRAMA, STAKES, SHOW = 1.0, 9.2, 1.0, 0.5
FINISH, TWISTS, COMEBACK = 0.74, 0.5, 0.62        # how much of the drama each can make up on its own
RUNS_HALF = {"t20": 12, "one": 22, "multi": 45}      # one run more than this is half a finish
WICKETS = {"t20": {1: 1.0, 2: 0.8, 3: 0.5, 4: 0.28, 5: 0.12}, "multi": {1: 1.0, 2: 0.85, 3: 0.6, 4: 0.4, 5: 0.22, 6: 0.1}}
WICKETS["one"] = WICKETS["t20"]
BALLS_HALF = {"t20": 7, "one": 15}                   # balls left for half a finish ...
IN_HAND = {1: 1, 2: 1, 3: 0.97, 4: 0.92, 5: 0.8, 6: 0.65, 7: 0.5, 8: 0.38, 9: 0.28, 10: 0.2}      # ... and what is left of it with so many wickets in hand
LAST_PAIR_FULL = {"t20": 12, "one": 20, "multi": 30}   # runs still needed as the last wicket fell for all of a win by wickets
DRAW_DOWN = {9: 1.0, 8: 0.8, 7: 0.55, 6: 0.35, 5: 0.2}
SURVIVED, AHEAD = 90, 80  # overs batted out for a rearguard; a side batting third and this far ahead wasn't hanging on
TIE, SUPER_OVER = 1.05, 1.15
SWING_FULL, FLIPS_FULL = 330.0, 5
CLEAR = 55.0              # a side is the favourite from here (and the other from 45% down); between them it's anybody's
LOW = ([3.0, 10.0, 20.0, 30.0, 40.0], [1.0, 0.78, 0.42, 0.15, 0.0])        # the winners' lowest chance, and how much of a comeback it is
OVER_9 = 0.6
SHOCK = 0.5               # a shock result: up to 1/2 more
SHOCK_UNDER, SHOCK_AT = 0.35, 0.15   # the winners' chance before the game: under 35% a shock, 15% or less the full 1/2
LATE_GAMES = 3            # league games left (for either side) for a game to be "in the last rounds"
BALLS = {"T20": 120, "T20I": 120, "The Hundred": 100, "ODI": 300, "List A": 300}
BIG_CHASE = {"t20": 200, "one": 320, "multi": 300}
BIG_BOTH = {"t20": 180, "one": 320}


def _target(inn: pd.DataFrame) -> int:
    """What the side batting last needed to win."""
    team, runs = inn.team.tolist(), inn.runs.tolist()
    return int(sum(r if t != team[-1] else -r for t, r in zip(team[:-1], runs[:-1]))) + 1


def _real_chase(r, inn: pd.DataFrame, kind: str) -> bool:
    """The last innings was a chase to the end: a one-innings game's second, or a Test's fourth (not after an innings
    win), never a game shortened by rain."""
    if bool(getattr(r, "rain", False)):
        return False
    return len(inn) == 2 if kind != "multi" else (len(inn) == 4 and not r.innings_win)


def finish(r, inn: pd.DataFrame, kind: str, falls: list[tuple[int, int]] | None = None, overs_left: float | None = None) -> tuple[float, str]:
    """How tight the result was, 0 to 1 (TIE and SUPER_OVER a little more), and the words for it. `falls`: (wicket, score) in the last innings, for what the
    last pair had to make; `overs_left`: how much of a multi-day match was left at the end."""
    if r.super_over:
        return SUPER_OVER, "tied, and a super over"
    if r.result_type == "tie":
        return TIE, "tied"
    if r.innings_win:
        return 0.0, ""
    if pd.notna(r.margin_runs) and r.winner:
        f = 1 / (1 + ((max(float(r.margin_runs), 1) - 1) / RUNS_HALF[kind]) ** 2)
        return f, (f"won by {counted(int(r.margin_runs), 'run')}" if f >= 0.15 else "")
    if pd.notna(r.margin_wickets) and r.winner:
        n, real = int(r.margin_wickets), _real_chase(r, inn, kind)
        tight, late, left, last = WICKETS[kind].get(n, 0.0), 0.0, None, ""
        if kind != "multi" and real and r.format in BALLS:
            left = max(BALLS[r.format] - int(inn.balls.iloc[-1]), 0)
            late = IN_HAND.get(n, 0.2) / (1 + (left / BALLS_HALF[kind]) ** 1.7)
        elif kind == "multi" and real and overs_left is not None:
            late = 0.8 / (1 + (max(overs_left, 0) / 6) ** 2)             # (won with the clock nearly out)
        at = dict(falls or []).get(10 - n)
        if tight and real and at is not None:
            need = max(_target(inn) - at, 0)
            tight *= 0.5 + 0.5 * min(1.0, need / LAST_PAIR_FULL[kind])
            if need >= LAST_PAIR_FULL[kind] / 2 and n <= 2:
                last = f", {'the last pair' if n == 1 else 'the ninth-wicket pair'} making {need}"
        f = 1 - (1 - tight) * (1 - late)                               # tight on wickets or on time; both, tighter still
        words = f"won by {counted(n, 'wicket')}"
        if left is not None and left <= BALLS[r.format] * 0.05:
            words += " off the last ball" if left == 0 else f" with {counted(left, 'ball')} left"
        elif kind == "multi" and overs_left is not None and late >= 0.3:
            words += f" with about {counted(max(round(overs_left), 1), 'over')} left"
        return f, ((words + last) if f >= 0.15 else "")
    if r.result_type == "draw" and len(inn) >= 3:
        last = inn.iloc[-1]
        down, short, overs, fourth = int(last.wickets), _target(inn) - int(last.runs), int(last.balls) / 6, len(inn) == 4
        f, words = DRAW_DOWN.get(down, 0.0), f"drawn with {down} down"
        if not fourth and 1 - short >= AHEAD:
            f = 0.0                                                    # (batting third and well clear: nobody was hanging on)
        if fourth and down >= 4 and overs >= SURVIVED:
            f, words = 1 - (1 - f) * (1 - min(0.45, (overs - 60) / 160)), f"drawn after batting out {counted(round(overs), 'over')} with {down} down"
        if fourth and 0 < short <= 60:
            near = 1 / (1 + ((short - 1) / 25) ** 2)
            if near > f:
                f, words = near, f"drawn {counted(short, 'run')} short of the target"
        return f, (words if f >= 0.15 else "")
    return 0.0, ""


def whole_match(career, ids) -> dict:
    """{match_id: (how far the chance moved in all, changes of favourite, the winners' lowest chance, where it was)} from the win-chance line (a draw counts half),
    of the matches that weren't cut by rain. The chances in per cent; the last two None when nobody won."""
    d = WM.model(career)["points"]
    d = d[d.match_id.isin(set(ids)) & ~d.rain]
    if d.empty:
        return {}
    first = d["first"].to_numpy(bool)
    v = np.where(first, d.win, d.lose) + d.draw.to_numpy() / 2                   # (for the side batting first)
    start = np.flatnonzero(np.r_[True, d.match_id.to_numpy()[1:] != d.match_id.to_numpy()[:-1]])
    stop = np.r_[start[1:], len(d)]
    mids, res = d.match_id.to_numpy()[start], d.result.to_numpy()[start]         # (its first innings: the side batting first's result)
    names, wk, sc, no = d.team.to_numpy(), d.wickets.to_numpy(), d.score.to_numpy(), d.innings_no.to_numpy()
    out = {}
    for a, b, mid, won in zip(start, stop, mids, res):
        x = v[a:b]
        line = np.r_[x, {"W": 100.0, "L": 0.0}.get(won, 50.0)]
        side = np.sign(np.where(line > CLEAR, 1, np.where(line < 100 - CLEAR, -1, 0)))
        side = side[side != 0]
        low = at = None
        if won in ("W", "L"):
            y = x if won == "W" else 100 - x
            i = W.last_low(y)
            low, j = float(y[i]), a + i
            again = "2nd " if names[j] in names[a:j][no[a:j] < no[j]] else ""
            at = f"the start of {poss(names[j])} {again}innings" if not wk[j] else f"{names[j]} {sc[j]}" + (" all out" if wk[j] >= 10 else f"/{wk[j]}")
        out[mid] = (float(np.abs(np.diff(line)).sum()), int((np.diff(side) != 0).sum()) if len(side) > 1 else 0, low, at)
    return out


def twists(swing: float, flips: int) -> tuple[float, str]:
    """0 to 1: the twists and turns of the whole match, and the words for them."""
    t = min(1.0, 0.7 * swing / SWING_FULL + 0.3 * min(1, flips / FLIPS_FULL))
    return t, (f"the favourite changed {often(flips)}" if t >= 0.3 and flips else "")


def comeback(low: float | None, at: str | None, followed_on: bool = False) -> tuple[float, str]:
    """0 to 1: how far behind the winners were at their worst, and the words for it."""
    if low is None:
        return 0.0, ""
    if followed_on:
        return 1.0, "won after following on"
    c = float(np.interp(low, *LOW))
    return c, (f"a comeback from {max(low, 1):.0f}% at {at}" if c >= 0.15 else "")


def parts(f: float, t: float, c: float, stake: float, show: float, shocked: float) -> dict:
    """The points each of the six parts gave; with the START every match has they add up to the rating (`rating`)."""
    left = [1 - FINISH * f, 1 - TWISTS * t, 1 - COMEBACK * c]
    drama = DRAMA * (1 - left[0] * left[1] * left[2])
    share = [-math.log(max(x, 1e-9)) for x in left]           # (each one's part of what they make together)
    whole = sum(share)
    got = [drama * x / whole if whole else 0.0 for x in share] + [STAKES * stake, SHOW * show, SHOCK * shocked]
    total = START + sum(got)
    if total > 9:                                               # (the last point is the hardest to get)
        capped = min(10.0, 9 + (total - 9) * OVER_9)
        got = [x * (capped - START) / (total - START) for x in got]
    return dict(zip(("finish", "twists", "comeback", "stakes", "show", "shock"), got))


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
    if r.winner and _real_chase(r, inn, kind) and inn.iloc[-1].team == r.winner and _target(inn) - 1 >= BIG_CHASE[kind]:
        bits.append(f"chased {_target(inn)}")
    return min(1.0, len(bits) / 2), ", ".join(bits)


def shock(chance: float | None) -> tuple[float, str]:
    """0 to 1: how much of a shock the result was, from the winners' chance before the game (0 to 1, None when it
    isn't known): nothing from 35% up, the full shock at 15% or less."""
    # (judged on the chance as it's shown, whole per cent: 34.9% would read "35%" beside "under 35%")
    if chance is None or round(chance * 100) >= SHOCK_UNDER * 100:
        return 0.0, ""
    return (min(1.0, (SHOCK_UNDER - chance) / (SHOCK_UNDER - SHOCK_AT)),
            f"a shock result (the winners had {a_an(round(chance * 100))} {round(chance * 100)}% chance before it)")


def weighing(career, section: str) -> float:
    """How much the team ratings' chances are worth in this competition (rankings.chance_scale), to two decimals: a competition with few matches borrows
    its kind's, so it is part of what its ratings are kept under (server/matchpage.ratings)."""
    from .rankings import chance_scale
    return round(float(chance_scale(career, section)["scale"]), 2)


def shock_chances(career, m: pd.DataFrame) -> dict:
    """Each decided match's winners' chance before it (0 to 1), from the team ratings as they stood then, weighed for
    the competition (rankings.chance_scale: in a league where the ratings barely predict results, nothing is a shock)."""
    from .rankings import team_elo, win_chance
    out = {}
    for sec, g in m[m.winner != ""].groupby("section"):
        _, h = team_elo(career, sec)
        if h.empty:
            continue
        before = h.set_index(["match_id", "team"]).before
        scale = weighing(career, sec)
        for r in g.itertuples():
            a, b = before.get((r.match_id, r.winner)), before.get((r.match_id, r.loser))
            if a is not None and b is not None and r.loser:
                out[r.match_id] = float(win_chance(float(a), float(b), scale))
    return out


def league_race(career, m: pd.DataFrame) -> dict:
    """What each league game meant, from the points table before it: in the last rounds (the last LATE_GAMES league
    games, or the last quarter of a short league), both sides within one win of the last place that goes through
    (or, with no knockouts, of the top) is a race game: {match_id: (0.7, words)}. Bilateral series, tour games and
    knockouts aren't league games, and a league where every side goes through has no race. A second group stage (a World Cup's Super Eight) is a race of
    its own, from its own table."""
    from .shapes import PLATE, shape, split, way
    from .tables import BILATERAL, LIMITED, draw_leads, points_rule, side_points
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
        how, tables = shape(career, event, season), split(career, lg)
        wanted = set(g.match_id)
        for stage in dict.fromkeys(t.stage for t in tables):
            these = [t for t in tables if t.stage == stage]
            _, _, each, on = (way(stage) or (0, 0, max(len(t.members) for t in these) - 1, 2 if len(these) > 1 else 4)) if stage else (0, 0, how.games, how.places)
            groups = {t: x for x in these for t in x.members}
            where = f"{stage} game" if stage else f"{'group' if len(these) > 1 else 'league'} game"
            games = pd.concat([x.games[~x.games.match_id.isin(x.brought)] for x in these]).drop_duplicates("match_id").sort_values(["date", "match_id"])
            score, played = dict.fromkeys(groups, 0.0), dict.fromkeys(groups, 0)
            for x in these:         # (a Super Six's sides start from the points they brought along)
                for r in x.games[x.games.match_id.isin(x.brought)].itertuples():
                    for team in {r.home, r.away} & x.members:
                        score[team] += side_points(r, team, pts, limited, leads) if pts else float(r.winner == team)
                        played[team] += 1
            per = pd.concat([games.home, games.away]).value_counts()
            total = {t: max((len(x.members) - 1 if x.label == PLATE else int(each)), played[t] + int(per.get(t, 0))) for t, x in groups.items()}   # each side's league games
            late = min(LATE_GAMES, max(1, math.ceil(max(total.values(), default=0) / 4)))
            for _, day in groupby(games.itertuples(), key=lambda r: r.date):
                day = list(day)
                for r in day:
                    a, b = r.home, r.away
                    if r.match_id not in wanted or a not in groups or b not in groups or groups[a].label != groups[b].label:
                        continue
                    if max(total[a] - played[a], total[b] - played[b]) > late:
                        continue
                    order = sorted((score[t] for t in groups[a].members), reverse=True)
                    if how.knockouts:
                        places = min(int(on), len(order))
                        if places >= len(order):
                            continue
                        line, what = (order[places - 1] + order[places]) / 2, "in the race to go through"
                    else:
                        line, what = order[0], "in the title race"
                    if abs(score[a] - line) <= one_win and abs(score[b] - line) <= one_win:
                        out[r.match_id] = (0.7, f"a late {where} {what}")
                for r in day:
                    for team in (r.home, r.away):
                        if team in score:
                            score[team] += (side_points(r, team, pts, limited, leads) if pts else
                                            float(r.winner == team))
                            played[team] += 1
    return out


RATING_COLUMNS = ["match_id", "date", "section", "home", "away", "result", "stage", "rating", "finish", "twists",
                  "comeback", "stakes", "show", "shock", "why", "whys", "rank", "of"]


def rate(career, ids) -> pd.DataFrame:
    """Every match in these ids (one section, so each is judged against its own kind of cricket) rated, best first,
    with each part's points, the reasons and its place in the section."""
    from types import SimpleNamespace
    from . import timeleft as TL
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return pd.DataFrame(columns=RATING_COLUMNS)
    kind = W.kind_of_ids(career, ids)
    of = set(m.match_id)
    inns = {k: g for k, g in begun_in(career)[begun_in(career).match_id.isin(of)].sort_values("innings_no", kind="stable").groupby("match_id")}
    falls: dict = {}
    fow = career.fow[career.fow.match_id.isin(of)].sort_values("wicket", kind="stable")
    for mid, no, wk, sc in zip(fow.match_id, fow.innings_no, fow.wicket, fow.score):
        falls.setdefault((mid, int(no)), []).append((int(wk), int(sc)))
    top_score = career.batting[career.batting.match_id.isin(of)].groupby("match_id").runs.max()
    top_haul = career.bowling[career.bowling.match_id.isin(of)].groupby("match_id").wickets.max()
    # (a series is always within one competition: only these matches are read, so the rating is kept under them)
    series = {k: g for k, g in m.loc[m.series_id != "", ["series_id", "series_match_no", "winner", "result_type", "tiebreak_winner"]].groupby("series_id")}
    races, shocks, lines = league_race(career, m), shock_chances(career, m), whole_match(career, of)
    overs = TL.length(career, m.section.iloc[0])["overs"] if kind == "multi" else None
    rows = []
    for x in m.itertuples(index=False):
        r, inn = SimpleNamespace(**x._asdict()), inns.get(x.match_id)
        if inn is None or inn.empty:
            continue
        f, fw = finish(r, inn, kind, falls.get((r.match_id, int(inn.innings_no.iloc[-1]))), None if overs is None else overs - inn.balls.sum() / 6)
        swing, flips, low, at = lines.get(r.match_id, (0.0, 0, None, None))
        after = kind == "multi" and len(inn) == 4 and inn.team.iloc[1] == inn.team.iloc[2] == r.winner
        t, tw = twists(swing, flips)
        c, cw = comeback(low, at, after)
        s, sw = stakes(r, series.get(r.series_id) if r.series_id else None, races.get(r.match_id))
        b, bw = big_moments(r, inn, int(top_score.get(r.match_id, 0)), int(top_haul.get(r.match_id, 0)), kind)
        k, kw = shock(shocks.get(r.match_id))
        got = parts(f, t, c, s, b, k)
        whys = [fw, tw, cw, sw, bw, kw]                      # (the reason of each part, in the order of the parts)
        rows.append(dict(match_id=r.match_id, date=r.date, section=r.section, home=r.home, away=r.away, result=r.result, stage=r.stage,
                         rating=round_half(START + sum(got.values())), **got, why=", ".join(w for w in whys if w), whys=whys))
    d = pd.DataFrame(rows, columns=RATING_COLUMNS[:-2])
    d["rank"] = d.rating.round(9).rank(ascending=False, method="min").astype(int)
    d["of"] = len(d)
    return d.sort_values(["rating", "date"], ascending=[False, False]).reset_index(drop=True)

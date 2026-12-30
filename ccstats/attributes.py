"""Attributes out of 20, the way Football Manager shows a player, and a scout's report in words.

Each attribute is where the player ranks among everyone who is in a side for the same job there (whatfor.py: batters and
all-rounders among batters, bowlers and all-rounders among bowlers) with enough cricket in the same competition (Tests with
Tests, the Ranji Trophy with itself; never across formats): 20 the best there, 10 the middle, 1 the worst. A short
record is settled before it's ranked (a few dismissals, wickets or innings at the usual level there added, as everywhere
on the site), so seven good innings can't top a list built on thirty; the words show the numbers as they are.

The overall weighs them by what wins that kind of cricket (WEIGH, the owner, 23 December: "very realistic result"; tried on the half of
the career they hadn't seen: design/ratings/README.md). Before, it was their plain mean, with tail-enders ranked among the batters, and a
third of Test batters were "one of the best"; now that is the top tenth.

Batting (batters with 8 innings in first-class cricket, 5 in white-ball cricket):
- Run-scoring: the average.
- Tempo: the strike rate.
- Boundary hitting: runs from fours and sixes per 100 balls.
- Consistency: how often they pass a decent score (50 first-class, 30 one-day, 20 T20).
- Big scores: of the innings past that decent score, how many go on to a big one (100 first-class, 50 white-ball);
  not rated until there are two such innings.
- Against the best: the average against the stronger half of the teams there.

Bowling (bowlers with 100 overs in first-class cricket, 30 in one-day, 15 in T20):
- Wicket-taking: balls per wicket.
- Control: runs per over.
- Pressure: dot balls (white-ball scorecards print them) or maidens (first-class ones print those).
- Top-order hunter: the share of their wickets that are the top three (rated from three wickets).
- Match-winning spells: hauls (3 wickets in T20, 4 in one-day, 5 in first-class) per innings bowled.
- Against the best: the bowling average against the stronger half.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bygroup import Grouped, of_player
from .keep import ids_in
from .analysis import role_labels, team_strength
from .players import SHRINK
from .stats import counted, KIND, bars_for, often
from .stats import a_an, averaging, fair_edge, on_usual

ENOUGH_INNS = {"multi": 8, "one": 5, "t20": 5}
ENOUGH_BALLS = {"multi": 600, "one": 180, "t20": 90}
SETTLE_INNS = 5          # innings (or wickets) at the usual rate added to a share before ranking it
SETTLE_STARTS = 3        # decent scores at the usual rate added before ranking how often they become big ones
MIN_STARTS = 2           # decent scores needed before "Big scores" is rated at all
MIN_WICKETS = 3          # wickets needed before "Top-order hunter" is rated at all

BAT = ["Run-scoring", "Tempo", "Boundary hitting", "Consistency", "Big scores", "Against the best"]
BOWL = ["Wicket-taking", "Control", "Pressure", "Top-order hunter", "Match-winning spells", "Against the best"]
# what each counts for in the overall, in %
WEIGH = {"bat": {"multi": (40, 5, 5, 15, 15, 20), "one": (30, 25, 5, 15, 10, 15), "t20": (25, 30, 10, 15, 5, 15)},
         "bowl": {"multi": (35, 20, 5, 10, 10, 20), "one": (25, 35, 10, 5, 10, 15), "t20": (25, 30, 15, 5, 10, 15)}}
ONE_SIDED = 8.0    # so many more out of 20 at one job than at the other: judged at the better one, the other said beside it
FOR_BEST, FOR_GOOD = 10.0, 7.0      # and what it takes out of 20 (10 the middle of everybody there) to be called so
BEST, GOOD, SQUAD = 0.10, 0.40, 0.80     # the share of the others in the job, best first, that is "one of the best", "good, reliable", "a squad" player


def _memo(career, key, make):
    stamp = (id(career.matches), len(career.matches))
    box = getattr(career, "_attributes", None)
    if box is None or box.get("_stamp") != stamp:
        box = {"_stamp": stamp}
        try:
            career._attributes = box
        except AttributeError:
            return make()
    if key not in box:
        box[key] = make()
    return box[key]


def _score(values: pd.Series, lower_better: bool) -> pd.Series:
    """1-20 from the rank among everyone (the middle of a tie), 20 the best."""
    # (level is level: 1 of 5 and 3 of 15, settled, can differ by a hair of the adding up, and that hair was a whole mark; 25 December)
    p = values.round(9).rank(pct=True, method="average", ascending=not lower_better)
    return np.clip(np.ceil(p * 20), 1, 20).astype(int)


def _settle(num: pd.Series, den: pd.Series, k: float) -> pd.Series:
    """num/den with k of den added at the pool's own rate."""
    rate = num.sum() / max(den.sum(), 1e-9)
    return (num + k * rate) / (den + k)


def _overall(d: pd.DataFrame, names: list[str], weights: tuple) -> pd.Series:
    """The attributes weighed (1-20); one that can't be rated yet is left out and the others count for it."""
    x, w = d[names].to_numpy(float), np.array(weights, float)
    on = np.isfinite(x)
    return pd.Series((np.where(on, x, 0) * w).sum(1) / np.maximum((on * w).sum(1), 1e-9), index=d.index)


def _place(overall: pd.Series) -> pd.Series:
    """Where each stands among them: the share of them at least as good (the best of twenty: 0.05)."""
    return overall.round(9).rank(ascending=False, method="min") / max(len(overall), 1)


def table(career, section: str) -> dict:
    """Every qualified batter's and bowler's attributes in one competition: {"bat": frame, "bowl": frame, "kind"}.
    Each frame has the attribute scores (1-20), the numbers behind them, and the innings or balls they rest on."""
    return _memo(career, ("table", section), lambda: _table(career, section))


def _table(career, section: str) -> dict:
    m = career.matches[career.matches.section == section]
    kind = KIND.get(m.format.mode().iloc[0], "t20") if len(m) else "t20"
    bars = bars_for(kind)
    ids = set(m.match_id)
    strength = team_strength(career, list(ids))
    median = float(np.median(list(strength.values()))) if strength else 0.0
    strong = {t for t, v in strength.items() if v > median}
    opp = {}
    for r in m.itertuples():
        opp[(r.match_id, r.home)], opp[(r.match_id, r.away)] = r.away, r.home

    # ---------------------------------------------------------------- batting
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat].copy()
    b["opp"] = [opp.get(k) for k in zip(b.match_id, b.team)]
    b["vs_strong"] = b.opp.isin(strong)
    b["decent"] = b.runs >= bars["decent"]
    b["big"] = b.runs >= bars["big"]
    b["boundary_runs"] = 4 * b.fours + 6 * b.sixes
    g = b.groupby("player")
    bt = g.agg(innings=("runs", "size"), runs=("runs", "sum"), outs=("out", "sum"), balls=("balls", "sum"),
               boundary_runs=("boundary_runs", "sum"), decent=("decent", "sum"), big=("big", "sum"))
    s = b[b.vs_strong].groupby("player").agg(s_n=("runs", "size"), s_runs=("runs", "sum"), s_outs=("out", "sum"))
    bt = bt.join(s).fillna({"s_n": 0, "s_runs": 0, "s_outs": 0})
    from .whatfor import jobs
    job = jobs(career, section)
    bt = bt[(bt.innings >= ENOUGH_INNS[kind]) & (bt.index.map(job.get) != "bowl")].copy()         # (batters among batters)
    k = SHRINK[kind]
    if len(bt):
        avg = bt.runs.sum() / max(bt.outs.sum(), 1)
        bt["average"] = (bt.runs + k * avg) / (bt.outs + k)
        bt["strike_rate"] = bt.runs / bt.balls.replace(0, np.nan) * 100
        bt["boundary_per_100"] = bt.boundary_runs / bt.balls.replace(0, np.nan) * 100
        bt["decent_pct"] = _settle(bt.decent, bt.innings, SETTLE_INNS) * 100
        bt["big_pct"] = _settle(bt.big, bt.decent, SETTLE_STARTS) * 100
        s_avg = bt.s_runs.sum() / max(bt.s_outs.sum(), 1)
        bt["strong_average"] = (bt.s_runs + k * s_avg) / (bt.s_outs + k)
        # as they are, for the words (the settled ones only decide the rank)
        bt["raw_average"] = bt.runs / bt.outs.replace(0, np.nan)
        bt["raw_strong"] = bt.s_runs / bt.s_outs.replace(0, np.nan)
        for name, col in zip(BAT, ["average", "strike_rate", "boundary_per_100", "decent_pct", "big_pct", "strong_average"]):
            bt[name] = _score(bt[col].fillna(0), False).astype(float)
        # too few starts to say how often they become big scores: no score rather than the pool's own rate
        bt.loc[bt.decent < MIN_STARTS, "Big scores"] = np.nan
        bt.loc[bt.s_n == 0, "Against the best"] = np.nan          # (nobody is 15 out of 20 against sides they've never met: 30 December)
        bt["overall"] = _overall(bt, BAT, WEIGH["bat"][kind])
        bt["place"] = _place(bt.overall)

    # ---------------------------------------------------------------- bowling
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)].copy()
    w["opp"] = [opp.get(k) for k in zip(w.match_id, w.team)]
    w["vs_strong"] = w.opp.isin(strong)
    w["haul"] = w.wickets >= bars["haul"]
    gw = w.groupby("player")
    wt = gw.agg(innings=("balls", "size"), balls=("balls", "sum"), runs=("runs", "sum"), wickets=("wickets", "sum"),
                hauls=("haul", "sum"))
    dots = w.dots.notna().mean() > 0.5 if "dots" in w else False
    if dots:
        wt = wt.join(w.groupby("player").dots.sum().rename("pressure_n"))
    else:
        wt = wt.join(w.groupby("player").maidens.sum().rename("pressure_n"))
    sw = w[w.vs_strong].groupby("player").agg(s_n=("runs", "size"), s_runs=("runs", "sum"), s_wkts=("wickets", "sum"))
    wt = wt.join(sw).fillna({"s_n": 0, "s_runs": 0, "s_wkts": 0, "pressure_n": 0})
    top3 = career.batting[career.batting.match_id.isin(ids) & career.batting.out & (career.batting.bowler != "")]
    wt = wt.join(top3[top3.position <= 3].groupby("bowler").size().rename("top3")).fillna({"top3": 0})
    wt = wt[(wt.balls >= ENOUGH_BALLS[kind]) & (wt.index.map(job.get) != "bat")].copy()
    if len(wt):
        b_avg = wt.runs.sum() / max(wt.wickets.sum(), 1)
        b_sr = wt.balls.sum() / max(wt.wickets.sum(), 1)
        wt["bowl_average"] = (wt.runs + k * b_avg) / (wt.wickets + k)
        wt["balls_per_wicket"] = (wt.balls + k * b_sr) / (wt.wickets + k)
        wt["economy"] = wt.runs / wt.balls * 6
        overs = wt.balls / 6
        wt["pressure"] = (wt.pressure_n / wt.balls * 100) if dots else (wt.pressure_n / overs * 100)
        wt["top3_pct"] = _settle(wt.top3, wt.wickets, SETTLE_INNS) * 100
        wt["haul_pct"] = _settle(wt.hauls, wt.innings, SETTLE_INNS) * 100
        s_avg = wt.s_runs.sum() / max(wt.s_wkts.sum(), 1)
        wt["strong_average"] = (wt.s_runs + k * s_avg) / (wt.s_wkts + k)
        wt["raw_bpw"] = wt.balls / wt.wickets.replace(0, np.nan)
        wt["raw_strong"] = wt.s_runs / wt.s_wkts.replace(0, np.nan)
        for name, col, low in zip(BOWL, ["balls_per_wicket", "economy", "pressure", "top3_pct", "haul_pct", "strong_average"],
                                  [True, True, False, False, False, True]):
            wt[name] = _score(wt[col].fillna(wt[col].median()), low).astype(float)
        wt.loc[wt.wickets < MIN_WICKETS, "Top-order hunter"] = np.nan
        wt.loc[wt.s_n == 0, "Against the best"] = np.nan
        wt["overall"] = _overall(wt, BOWL, WEIGH["bowl"][kind])
        wt["place"] = _place(wt.overall)
    return dict(bat=bt, bowl=wt, kind=kind, dots=bool(dots), strong=sorted(strong), bars=bars)


def _text(name: str, r, t: dict) -> str:
    """The number behind an attribute, in words."""
    bars = t["bars"]

    def num(v, d=1, none="–"):
        return none if v is None or not np.isfinite(v) else f"{v:.{d}f}"
    words = {
        "Run-scoring": lambda: averaging(r.raw_average),
        "Tempo": lambda: f"strike rate {r.strike_rate:.0f}",
        "Boundary hitting": lambda: f"{counted(r.boundary_per_100, 'run')} in fours and sixes per 100 balls",
        "Consistency": lambda: f"passes {bars['decent']} in {r.decent / r.innings * 100:.0f}% of innings",
        "Big scores": lambda: (f"their only score of {bars['decent']}+ {'went' if r.big else 'did not go'} on to {bars['big']}" if r.decent == 1 else f"{int(r.big)} of their {int(r.decent)} scores of {bars['decent']}+ went on to {bars['big']}"
                               if r.decent else f"no score of {bars['decent']}+ yet"),
        "bat:Against the best": lambda: f"{averaging(r.raw_strong)} against the stronger half" if r.s_n else "no innings against the stronger half yet",
        "Wicket-taking": lambda: (f"a wicket every {counted(r.raw_bpw, 'ball')}" if np.isfinite(r.raw_bpw) else "no wicket yet"),
        "Control": lambda: f"{r.economy:.2f} runs an over",
        "Pressure": lambda: f"{r.pressure:.0f}% dot balls" if t["dots"] else f"{r.pressure:.0f} maidens per 100 overs",
        "Top-order hunter": lambda: ("no wicket yet" if not r.wickets else f"their only wicket is {'' if r.top3 else 'not '}one of the top three" if r.wickets == 1 else
                                     f"{int(r.top3) or 'none'} of their {counted(r.wickets, 'wicket')} {'is one of' if r.top3 <= 1 else 'are'} the top three"),
        "Match-winning spells": lambda: f"{bars['haul']}+ wickets in {int(r.hauls)} of {int(r.innings)} innings",
        "bowl:Against the best": lambda: f"{averaging(r.raw_strong, bat=False)} against the stronger half" if r.s_n else "hasn't bowled to the stronger half yet",
    }
    return words[name]()


def player(career, section: str, name: str) -> dict:
    """One player's attributes in one competition: {"bat": [...], "bowl": [...], "bat_overall", "bowl_overall",
    "pool": {...}, "short": why there's none}; each attribute {name, score, text}."""
    t = table(career, section)
    out: dict = dict(section=section, kind=t["kind"], bat=[], bowl=[], bat_overall=None, bowl_overall=None,
                     pool=dict(bat=int(len(t["bat"])), bowl=int(len(t["bowl"]))), short={})
    for job, names in (("bat", BAT), ("bowl", BOWL)):
        frame = t[job]
        if name in frame.index:
            r = frame.loc[name]
            out[job] = [dict(name=n, score=None if pd.isna(r[n]) else int(r[n]),
                             text=_text(f"{job}:{n}" if n == "Against the best" else n, r, t)) for n in names]
            out[f"{job}_overall"] = round(float(r.overall), 1)
    ids = ids_in(career, section)
    inns = len(of_player(career, "batting", name, ids, only="did_bat"))
    balls = int(of_player(career, "bowling", name, ids).balls.sum())
    if not out["bat"] and 0 < inns < ENOUGH_INNS[t["kind"]]:
        out["short"]["bat"] = f"{inns} of the {ENOUGH_INNS[t['kind']]} innings needed"
    if not out["bowl"] and 0 < balls < ENOUGH_BALLS[t["kind"]]:
        out["short"]["bowl"] = f"{balls // 6} of the {ENOUGH_BALLS[t['kind']] // 6} overs needed"
    return out


STRONG = {"Run-scoring": "scores heavily", "Tempo": "scores quickly", "Boundary hitting": "clears the rope and finds the fence",
          "Consistency": "gets going almost every time", "Big scores": "turns starts into big scores",
          "bat:Against the best": "scores against the best sides", "Wicket-taking": "takes wickets often",
          "Control": "hard to score off", "Pressure": "builds pressure", "Top-order hunter": "gets the top order out",
          "Match-winning spells": "wins matches with big hauls", "bowl:Against the best": "bowls well against the best sides"}
WEAK = {"Run-scoring": "doesn't score enough", "Tempo": "slow scorer", "Boundary hitting": "rarely finds the boundary",
        "Consistency": "too often out cheaply", "Big scores": "gets in, then gets out",
        "bat:Against the best": "struggles to score against the best sides", "Wicket-taking": "goes long spells without a wicket",
        "Control": "expensive", "Pressure": "lets the batters off the hook", "Top-order hunter": "mostly gets the tail out",
        "Match-winning spells": "rarely takes a big haul", "bowl:Against the best": "their bowling suffers against the best sides"}


def scout_report(career, section: str, name: str) -> dict:
    """A scout's report in words, from the attributes and a few facts: the verdict, strengths (15 or more out of
    20), weaknesses (6 or less), and what to watch for."""
    a = player(career, section, name)
    t = table(career, section)
    jobs = [j for j in ("bat", "bowl") if a[j]]
    if not jobs:
        return dict(verdict="", strengths=[], weaknesses=[], notes=[],
                    none=f"Not enough cricket in {section} yet for a report.")
    # rated at both: an all-rounder, judged among the all-rounders by the two together (unless far better at one: ONE_SIDED); else at the one they're in the side for
    main = max(jobs, key=lambda j: a[f"{j}_overall"])
    roles = role_labels(career, ids_in(career, section), t["kind"])
    role = next(iter(roles.role[roles.player == name]), "")
    who, ov = {"bat": "batter", "bowl": "bowler"}[main], a[f"{main}_overall"]
    place = float(t[main].place[name])
    also = ""
    if len(jobs) == 2 and abs(a["bat_overall"] - a["bowl_overall"]) >= ONE_SIDED:
        # (so much better at one that the other is a bonus: a batter averaging 69 who gave away six an over was "a squad all-rounder: does a job", 30 December)
        less = "bowl" if main == "bat" else "bat"
        also = f"; {'bowls' if less == 'bowl' else 'bats'} too ({a[f'{less}_overall']:g} out of 20)"
    elif len(jobs) == 2:
        who = "all-rounder"
        two = ((t["bat"].overall + t["bowl"].overall) / 2).dropna()
        ov, place = float(two[name]), float(_place(two)[name])
        if two[name] >= two.max():        # (the best of a handful is one of the best)
            place = 0.0
    ov = round(ov, 1)           # (as it's shown: 9.97 is said "10.0", and was judged under 10)
    if ov < FOR_BEST:         # (the only all-rounder there, 2.8 with the bat and 8.7 with the ball, was "one of the best", 30 December: it takes the middle of 20 as well)
        place = max(place, GOOD if ov >= FOR_GOOD else SQUAD)
    verdict = (f"One of the best {who}s in {section}" if place <= BEST else f"A good, reliable {who} at this level" if place <= GOOD
               else f"A squad {who}: does a job in {section}" if place <= SQUAD else f"Struggling as {a_an(who)} {who} at this level")
    # (a record under twice the least needed for a rating: said, whatever it is)
    few = all(t[j].loc[name, "innings"] < 2 * ENOUGH_INNS[t["kind"]] if j == "bat" else t[j].loc[name, "balls"] < 2 * ENOUGH_BALLS[t["kind"]] for j in jobs)
    if few:
        verdict += f", on a short record ({counted(max(int(t[j].loc[name, 'innings']) for j in jobs), 'innings', 'innings')})"
    verdict += also
    strengths, weaknesses = [], []
    for job in jobs:
        for x in a[job]:
            key = f"{job}:{x['name']}" if x["name"] == "Against the best" else x["name"]
            if x["score"] is None:
                continue
            if x["score"] >= 15:
                strengths.append((x["score"], f"{STRONG[key].capitalize()} ({x['text']}, {x['score']}/20)"))
            elif x["score"] <= 6 and (job == main or who == "all-rounder"):
                weaknesses.append((-x["score"], f"{WEAK[key].capitalize()} ({x['text']}, {x['score']}/20)"))
    notes = []
    ids = ids_in(career, section)
    if "bat" in jobs and (main == "bat" or who == "all-rounder"):
        from .analysis import nemesis
        n = nemesis(career, ids, name)
        if len(n) and n.dismissals.iloc[0] >= 3:
            notes.append(f"Has fallen to {n.bowler.iloc[0]} {often(n.dismissals.iloc[0])}: keep them apart.")
        bp = best_position(career, ids, name)
        if bp:
            avg = f"average {bp['average']:.1f}" if bp["average"] is not None else "never out"
            notes.append(f"{'Best' if bp['edge'] >= 0 else 'Under the average batter everywhere, closest'} at no. {bp['position']}: {counted(bp['runs'], 'run') + ', ' + avg if bp['runs'] else 'no runs'} there in {bp['innings']} innings, against "
                         f"{bp['all_average']:.1f} for the average no. {bp['position']} here"
                         + (" (only a few innings there)" if bp["small"] else "")
                         + (f"; over a longer run, no. {bp['proven']['position']} ({on_usual(bp['proven']['edge'])} in "
                            f"{bp['proven']['innings']} innings)." if bp.get("proven") else "."))
    return dict(verdict=verdict + ".", role=role, overall=round(ov, 1), main=main,
                strengths=[s for _, s in sorted(strengths, reverse=True)[:3]],
                weaknesses=[s for _, s in sorted(weaknesses, reverse=True)[:2]], notes=notes[:2], none="")


BEST_FROM = 2   # innings at a position before it can be called their best
SMALL = 5       # fewer innings than this at a position: said to be a small sample


def position_table(career, ids, name: str) -> pd.DataFrame:
    """Every position the player has batted at on its own: position, innings, runs, outs, balls, average, the average
    batter's average at that position in these matches, and their edge on that batter (%): where they're over it,
    settled as everywhere on the site (a few dismissals at that position's usual level added), so 2 innings of 228 and
    12 still count for a lot without one big score deciding it on its own; where they're under it, as it is (fair_edge)."""
    return _table_of(career, ids, of_player(career, "batting", name, ids, only="did_bat"))


def _table_of(career, ids, b: pd.DataFrame) -> pd.DataFrame:
    """position_table of these innings of theirs."""
    cols = ["position", "innings", "runs", "outs", "balls", "average", "all_average", "settled", "edge", "raw_edge"]
    from .keep import ids_key, on_career
    if b.empty:
        return pd.DataFrame(columns=cols)

    def everybody():       # (once for these matches: every player's page here is set beside it)
        b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
        g, m = Grouped(b, "position"), career.matches[career.matches.match_id.isin(ids)]
        runs, outs = g.sum("runs"), g.sum("out")
        return SHRINK[KIND.get(m.format.mode().iloc[0], "t20") if len(m) else "t20"], dict(zip(g.keys.tolist(), np.where(outs > 0, runs / np.maximum(outs, 1), np.nan).tolist()))
    k, pool = on_career(career, ("place_averages", ids_key(ids)), everybody)
    g = Grouped(b, "position")
    runs, outs = g.sum("runs"), g.sum("out")
    usual = np.array([pool.get(p, np.nan) for p in g.keys.tolist()], dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        average = np.where(outs > 0, runs / np.maximum(outs, 1), np.nan)
        settled = (runs + k * usual) / (outs + k)
        return pd.DataFrame(dict(position=g.keys, innings=g.size(), runs=runs, outs=outs, balls=g.sum("balls"), average=average, all_average=usual, settled=settled,
                                 edge=fair_edge((settled - usual) / usual * 100, (average - usual) / usual * 100), raw_edge=(average - usual) / usual * 100))


def best_position(career, ids, name: str) -> dict | None:
    """Their best position, when they have batted twice or more in two positions or more: the one where their settled
    average beats the average batter at that position by the most (an opener's average and a no. 7's aren't the same
    thing). `small`: fewer than 5 innings there; then `proven` is their best over 5 innings or more, if elsewhere."""
    return best_of(position_table(career, ids, name))


def positions_together(career, parts: list, name: str) -> pd.DataFrame:
    """position_table over several competitions counted together (the owner, 23 December: any formats, everywhere): each
    competition (`parts`: its matches) sets them against its own average batter in each place, settled its own way, and the
    edges are added up by their innings there; the average batter's figure is what that batter would have averaged from the
    same dismissals."""
    return _together([position_table(career, ids, name) for ids in parts])


def positions_of(career, parts: list) -> pd.DataFrame:
    """The same from (a competition's matches, their innings in them): the innings for one side, say."""
    return _together([_table_of(career, ids, b) for ids, b in parts])


def _together(ts: list) -> pd.DataFrame:
    full = [t for t in ts if len(t)]
    if len(full) == 1:
        return full[0]
    t = pd.concat(full, ignore_index=True) if full else ts[0]
    rows = []
    for pos, g in t.groupby("position"):
        outs = g.outs.sum()
        w = g.outs if outs else g.innings
        ok = g.all_average.notna()
        all_ = float((g.all_average * w)[ok].sum() / w[ok].sum()) if (w[ok] > 0).any() else np.nan
        avg = g.runs.sum() / outs if outs else np.nan
        ed = g.edge.notna()
        rows.append(dict(position=pos, innings=int(g.innings.sum()), runs=int(g.runs.sum()), outs=int(outs), balls=int(g.balls.sum()), average=avg, all_average=all_,
                         settled=np.nan, edge=float((g.edge * g.innings)[ed].sum() / g.innings[ed].sum()) if ed.any() else np.nan,
                         raw_edge=(avg - all_) / all_ * 100 if all_ and np.isfinite(all_) and np.isfinite(avg) else np.nan))
    return pd.DataFrame(rows, columns=t.columns)


def best_of(t: pd.DataFrame) -> dict | None:
    """The best position of a table like position_table's (best_position)."""
    # (not out twice without a run says nothing of a place: "Best at no. 11: 0 runs in 2 innings, never out", 30 December)
    ok = t[(t.innings >= BEST_FROM) & t.edge.notna() & (t.average.notna() | (t.runs > 0))]
    if len(ok) < 2:
        return None
    def one(r) -> dict:
        return dict(position=int(r.position), innings=int(r.innings), runs=int(r.runs), average=float(r.average)
                    if pd.notna(r.average) else None, all_average=float(r.all_average), edge=float(r.edge),
                    small=bool(r.innings < SMALL))
    # (level as it's shown, in whole per cents: the place with more innings, then more runs, then the higher one. "Over a longer run, no. 5 (−62%)" had "no. 2: −61%" beside it: 30 December)
    def first(d: pd.DataFrame):
        return d.assign(e=d.edge.round(0)).sort_values(["e", "innings", "runs", "position"], ascending=[False, False, False, True], kind="stable").iloc[0]
    out = one(first(ok))
    # best on a few innings: say too where they're best over a longer run (5 innings or more), if somewhere else
    long = ok[ok.innings >= SMALL]
    out["proven"] = one(first(long)) if out["small"] and len(long) and first(long).position != out["position"] else None
    return out


def profile(career, section: str, name: str) -> dict:
    """What the Player page shows for one competition: the attributes, the scout report, and which jobs to show: a bowler's
    bowling, a batter's batting, an all-rounder's both (the owner, 23 December: "the bowlers get bowlers stats only"; the
    line that said how bad a bowler's batting is went with it)."""
    a = player(career, section, name)
    r = scout_report(career, section, name)
    if r.get("none"):
        return dict(attributes=a, report=r, show=[], other="")
    show = ["bat", "bowl"] if r.get("main") and "all-rounder" in r["verdict"] else [r["main"]]
    return dict(attributes=a, report=r, show=show, other="")

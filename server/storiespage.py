"""Player stories (stage 3): the old site's 15 tabs, in the same order (your answer 3 of 13 November): form guide,
milestones and records, win when they fire, heroes in defeat, carried the team, quirks, after a hundred, pairs,
Player of the Series, upsets, fastest to, match impact, badges, batter v bowler and clutch.

Every format together, one, or any ticked (the owner's rule of 23 December, "I want that logic everywhere in the site"),
and one season or all of them (milestones, records, upsets and fastest-to count every season). Several competitions are
never mixed raw: each is set against its own usual, then added up (ccstats/together.py). No fielding anywhere (14
November): match impact is runs and wickets only. The sums are in the engine (ccstats/players.py, playerdeep.py,
teamdeep.py); this only turns them into what the page shows."""

from __future__ import annotations

from ccstats.partnerships import suffix

import numpy as np
import pandas as pd

from ccstats import form as FM
from ccstats import playerdeep as PD
from ccstats import players as PL
from ccstats import points as PT
from ccstats import realluck as RL
from ccstats import teamdeep as TD
from ccstats import together as TG
from ccstats import whatfor as WF
from ccstats.stats import counted, enough, kind_of, poss, two_of

from . import insightlook as IK
from . import round9 as R9
from . import styleguide as SG
from .cache import kept
from .teampage import _n, called, choices, fmt, ids_of, pct, seasons_of, secs_of, signed, table, yours
from ccstats.stats import beside_usual, on_usual
from ccstats.stats import num, plain

PRESSURE = "Under pressure"
TABS = ["Form guide", "Milestones and records", "Win when they fire", "Heroes in defeat", PRESSURE, "Quirks",
        "After a hundred", "Pairs", "Player of the Series", "Upsets", "Fastest to", "Match impact", "Badges",
        "Batter v bowler", "Partnership breakers", "Series starters", "Settling in", "Early and late", "Debut classes"]
# the three tabs that became one with the rescue acts (round 9, B11): an old address opens it at that part
OLD_TABS = {"Clutch": "clutch", "Carried the team": "carried", "Bouncing back": "bounce"}


def _pct_s(v) -> str:
    """A figure against the usual one, in a table: "+14%", and "3.8×" for one two and a half times as big (nobody can picture "+275%")."""
    return on_usual(np.nan if v is None else v)


def stories_page(career, q: dict, mine: list[str]) -> dict:
    ch = choices(career)
    if not ch:   # a career made before any game was played
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES, tabs=TABS, tab=TABS[0]))
    asked_tab = PRESSURE if q.get("tab") in OLD_TABS else q.get("tab")
    tab = asked_tab if asked_tab in TABS else TABS[0]
    every = [c["section"] for c in ch]
    asked = [s for s in secs_of(q.get("section", "")) if s in set(every)] or [every[0]]
    ticked = [x for x in every if x in set(asked)]
    seasons = seasons_of(career, "|".join(ticked))
    season = str(q.get("season", ""))
    season = season if season in seasons else ""
    head = dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], tabs=TABS, tab=tab,
                ticked=ticked, section="|".join(ticked), seasons=seasons, season=season, at=OLD_TABS.get(q.get("tab"), ""))
    extra = (str(q.get("batter", "")), str(q.get("bowler", ""))) if tab == "Batter v bowler" else ()
    mine = yours(career, ticked, mine)
    key = ("stories", tab, tuple(ticked), season, tuple(mine)) + extra
    body = kept(career, key, lambda: _tab(career, tab, ticked, season, mine, *extra))
    return SG.clean({**head, **body})


def _tab(career, tab, ticked, season, mine, *extra) -> dict:
    all_ids = ids_of(career, ticked)                   # milestones, records, upsets and fastest-to: every season
    ids = ids_of(career, ticked, season) if season else all_ids
    if season and len(ticked) > 1:       # (a season only some of them were played in is about those: Heroes in defeat was an error for one with a single competition in it, 25 December)
        there = set(career.matches.section[career.matches.match_id.isin(set(ids))])
        ticked = [s for s in ticked if s in there] or ticked
    mine_s = set(mine)
    hi = lambda teams: [any(t in mine_s for t in str(x).split(" / ")) for x in teams]   # noqa: E731
    fn = {"Form guide": lambda: _form(career, ids, hi, ticked), "Milestones and records": lambda: _milestones(career, all_ids, ticked, hi),
          "Win when they fire": lambda: _fire(career, ids, hi, ticked), "Heroes in defeat": lambda: _heroes(career, ids, ticked),
          PRESSURE: lambda: _pressure(career, ids, ticked, season, mine, hi), "Quirks": lambda: _quirks(career, ids, ticked),
          "After a hundred": lambda: _after(career, ids, hi, ticked), "Pairs": lambda: _pairs(career, ids, hi, ticked),
          "Player of the Series": lambda: _series(career, ids, ticked), "Upsets": lambda: _upsets(career, ticked),
          "Fastest to": lambda: _fastest(career, all_ids, ticked, hi), "Match impact": lambda: _impact(career, ids, ticked, season, hi),
          "Badges": lambda: _badges(career, ids, ticked, mine, hi), "Batter v bowler": lambda: _bvb(career, ids, ticked, *extra),
          "Partnership breakers": lambda: _breakers(career, ids, hi), "Series starters": lambda: _pattern(career, ids, "starters", hi, ticked),
          "Settling in": lambda: _pattern(career, all_ids, "settling", hi, ticked), "Early and late": lambda: _pattern(career, ids, "halves", hi, ticked),
          "Debut classes": lambda: _debuts(career, ticked, mine)}
    return fn[tab]()


def _where(career, ticked, season="") -> str:
    return called(career, ticked) + (f" {season}" if season else "")


SAME_MIX = "Several formats together: the figure it's set against is their own in the same formats, in the same mix, so a Test average is only ever beside a Test average."


# --------------------------------------------------------------------------- form guide (the current 18)
def _form(career, ids, hi, ticked) -> dict:
    fb, fw = TG.form_guide(career, ids)
    out: dict = {}
    if fb.empty:
        out["bat_none"] = "Batters need 6+ innings."
    else:
        x = fb.head(30)
        out["bat"] = table(["Player", "Team", "Last 5", "Avg last 5", "Avg here", ""],
                           [[r.player, r.team, r.last, fmt(r.recent_avg, 1), fmt(r.career_avg, 1), FM.arrow(r.z)]
                            for r in x.itertuples()], num=[3, 4], hi=hi(x.team))
    if fw.empty:
        out["bowl_none"] = "Bowlers need 6+ innings."
    else:
        x = fw.head(30)
        out["bowl"] = table(["Player", "Team", "Last 5", "Wkts/inns last 5", "Wkts/inns", "Econ last 5", ""],
                            [[r.player, r.team, r.last, fmt(r.recent_wpi, 1), fmt(r.career_wpi, 1), fmt(r.recent_econ, 2),
                              FM.arrow(r.z)] for r in x.itertuples()], num=[3, 4, 5], hi=hi(x.team))
    out["note"] = ("▲ hot: their last five are in the best tenth of what their own innings give · ▼ cold: in the worst tenth · ▬ about their usual, "
                   "as most are most of the time. Hottest first. Your team's players are lit up. Analytics → Is the form real? asks whether a longer run is more than luck."
                   + (f" {SAME_MIX}" if len(ticked) > 1 else ""))
    return out


# --------------------------------------------------------------------------- milestones and records (the current 9, 64)
def _milestones(career, all_ids, ticked, hi) -> dict:
    several = len(ticked) > 1
    out: dict = dict(sec=called(career, ticked))
    mw = PL.milestone_watch(career, all_ids)
    if mw.empty:
        out["miles_none"] = "Nobody is close to a milestone right now."
    else:
        x = mw.head(25)
        out["miles"] = table(["Player", "Team", "Milestone", "Now", "Needs"],
                             [[r.player, r.team, f"{r.next:,} {r.what}", f"{r.now:,}", f"{r.needed:,}"] for r in x.itertuples()],
                             num=[3, 4], hi=hi(x.team))
        if several:
            out["miles"]["note"] = "Runs, wickets, hundreds and matches in all of these competitions added up."
    each = [(s, PL.record_watch(career, s)) for s in ticked]        # (a record belongs to one competition)
    rows = [[*([s] if several else []), r.record, f"{r.holder} {r.record_value:,}", r.chaser, f"{r.now:,}", f"{r.needed:,}"] for s, rw in each for r in rw.itertuples()]
    if not rows:
        out["records_none"] = "No record is under threat right now."
    else:
        k = int(several)
        out["records"] = table([*(["Competition"] if several else []), "Record", "Holder", "Chaser", "Now", "Needs"], rows, num=[3 + k, 4 + k])
        out["records"]["note"] = ("Career records: players within 15% of the leader. Season records: players within 25% "
                                  "while the season is still going.")
    return out


def _enough(d, *cols) -> tuple:
    """(the rows with enough behind them, how many that is): `cols` count the innings each way, and the fewer of them has to be as many as stats.enough says of this list."""
    n = d[list(cols)].min(axis=1) if len(d) else []
    least = enough(n)
    return (d[n >= least].reset_index(drop=True) if len(d) else d), least


# --------------------------------------------------------------------------- win when they fire (the current 8)
def _fire(career, ids, hi, ticked) -> dict:
    wb, ww = TG.win_when(career, ids)
    big, haul = wb.attrs.get("big", 50), wb.attrs.get("haul", 3)
    several = len(ticked) > 1
    out: dict = dict(parts=[])
    for side, d, title, what, bars in (("bat", wb, "When they make a big score" if several else f"When they make {big}+", "big scores" if several else f"{big}+ scores", "big"),
                                       ("bowl", ww, "When they take a haul" if several else f"When they take {haul}+ wickets", "hauls" if several else f"{haul}-wicket hauls", "haul")):
        part = dict(title=title)
        if d.empty:
            part["none"] = f"Nobody has {'made one' if side == 'bat' else 'taken one'} three times yet." if several else f"Nobody has {f'made {big} or more' if side == 'bat' else f'taken {haul} wickets or more'} three times yet."
        else:
            some, least = _enough(d, "times")
            x = some.head(20)
            part["table"] = table(["Player", "Team", "Times", "Win % then", "Win % otherwise", "Lift"],
                                  [[r.player, r.team, int(r.times), pct(r.pct_when), pct(r.pct_other), signed(r.lift)]
                                   for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
            part["table"]["luck"] = [R9.fire_mark(career, ticked, r.player, side, ids) for r in x.itertuples()]        # round 9
            part["table"]["note"] = ("" if not several else ("A big score" if side == "bat" else "A haul") + f", by each format's own bar: {TG.bars_said(career, ids, bars)}"
                                     + ("" if side == "bat" else " in an innings") + ". Win % otherwise: in the rest of their games, in the same mix of formats. ") + f"{least} times or more to be listed, the most lift first."
        out["parts"].append(part)
    return out


# --------------------------------------------------------------------------- heroes in defeat (the current 12)
def _heroes(career, ids, ticked) -> dict:
    hb, hw = TG.heroes_in_defeat(career, ids)
    several = len(ticked) > 1
    more = lambda r: [r.section, TG.one_in(r.share)] if several else []   # noqa: E731
    cols = ["Competition", "How rare"] if several else []
    out: dict = {}
    if len(hb):
        out["bat"] = table(["Match", "Player", "Score", "For", "Against", *cols],
                           [[f"{r.date:%d %b %Y}", r.player, f"{r.runs}{'' if r.out else '*'} ({r.balls})", r.team, r.opposition, *more(r)]
                            for r in hb.itertuples()], links=list(hb.match_id))
    if len(hw):
        out["bowl"] = table(["Match", "Player", "Figures", "For", "Against", *cols],
                            [[f"{r.date:%d %b %Y}", r.player, f"{r.wickets}/{r.runs}", r.team, r.opposition, *more(r)] for r in hw.itertuples()],
                            links=list(hw.match_id))
    if several:
        for k in out:
            out[k]["note"] = R9.RARE
    return out


# --------------------------------------------------------------------------- carried the team (the current 13)
def _pressure(career, ids, ticked, season, mine, hi) -> dict:
    """Everything done under pressure in one place (round 9, B11): who scores when the side is in trouble, the best rescue
    innings, big games, who carries their team, and the innings after a failure."""
    return dict(**R9.trouble(career, tuple(ids), ticked, mine), clutch=_clutch(career, ids, hi, ticked), carried=dict(_carried(career, ids, ticked, season), leans=IK.leans_on(career, ids, ticked, season, mine, called(career, ticked))),
                bounce=_pattern(career, ids, "bounce", hi, ticked))


def _carried(career, ids, ticked, season) -> dict:
    ci, cp = TG.carried(career, ids)
    several = len(ticked) > 1
    out: dict = {}
    if len(ci):
        out["one"] = table(["Match", *(["Competition"] if several else []), "Player", "Runs", "Team total", "Share"],
                           [[f"{r.team} v {r.opposition}", *([r.section] if several else []), r.player, f"{r.runs}{'' if r.out else '*'}", f"{int(r.team_total):,}",
                             f"{r.share:.0f}%"] for r in ci.itertuples()], num=[k + int(several) for k in (2, 3, 4)], links=list(ci.match_id))
    top = cp.head(12)
    if top.empty:
        out["share_none"] = "Not enough innings yet."
    else:
        t0 = top.iloc[0]
        where = _where(career, ticked, season)
        out["share"] = dict(rows=[dict(label=r.player, value=round(float(r.share), 2), text=f"{r.share:.1f}%",
                                       note=f"{num(r.runs)} of {counted(r.team_runs, 'run')} in {r.innings} innings · {r.team}") for r in top.itertuples()],
                            **SG.lines(f"Each batter's share of their team's runs in the innings they batted in {where} (5+ innings).",
                                       f"{t0.player}, {t0.share:.1f}% of {poss(t0.team)} runs ({num(t0.runs)} of {num(t0.team_runs)}); an "
                                       "even share across 11 batters would be about 9%",
                                       "Shows which teams lean on one batter: if they fail, the team usually does too.",
                                       best_label="Carries most"))
    return out


# --------------------------------------------------------------------------- quirks (the current 11)
def _quirks(career, ids, ticked) -> dict:
    # (of those in a side to bat: a number eleven left not out, or out for nothing twice, is no quirk)
    q = {k: WF.only(career, ticked, "bat", d) for k, d in PL.quirks(career, ids).items()}
    # (out for nothing twice in a match: only where a side bats twice)
    m = career.matches
    out: dict = dict(two_innings=any(kind_of(m[m.section == s]) == "multi" for s in ticked))
    if len(q["nineties"]):
        out["nineties"] = table(["Player", "Times", "Scores"], [[r.player, int(r.times), r.scores] for r in q["nineties"].head(15).itertuples()], num=[1])
    if len(q["pairs"]):
        out["pairs"] = table(["Player", "Pairs", "Team"], [[r.player, int(r.pairs), r.team] for r in q["pairs"].head(15).itertuples()], num=[1])
    if len(q["not_outs"]):
        out["not_outs"] = table(["Player", "Not out", "Inns", "%"],
                                [[r.player, int(r.not_outs), int(r.innings), f"{r.pct:.0f}%"] for r in q["not_outs"].head(15).itertuples()],
                                num=[1, 2, 3])
    return out


# --------------------------------------------------------------------------- after a hundred (the current 37)
def _after(career, ids, hi, ticked) -> dict:
    ah = TG.after_hundred(career, ids)
    if ah.empty:
        return dict(after_none="No hundreds followed by another innings yet.")
    several, of = len(ticked) > 1, len(ah)
    ah = ah.head(150) if several else ah
    t = table(["Player", "Hundreds", "Next innings", "Avg next innings", "Avg overall"],
              [[r.player, int(r.hundreds), r.next_scores, fmt(r.next_avg, 1), fmt(r.average, 1)] for r in ah.itertuples()],
              num=[1, 3, 4], hi=hi(ah.team))
    t["luck"] = _lucks(career, ids, ah, "bat", "hundred", "after")
    if several:
        t["note"] = ("The next innings in any of these competitions. Avg overall: their own in the competitions those next innings were in, in the same mix."
                     + (f" The 150 with the most hundreds, of {of:,}." if of > 150 else ""))
    return dict(after=t)


def _lucks(career, ids, d, side: str, by: str, which: str, measure: str = "") -> list[dict]:
    """Real or luck for every row of a table of players (round 9): are they really better (or worse) in this?"""
    secs = tuple(career.matches[career.matches.match_id.isin(set(ids))].section.unique())
    return [R9.split_mark(career, secs, r.player, side, by, which, None, ids, measure) for r in d.itertuples()]


# --------------------------------------------------------------------------- pairs (the current 65, 128, 131)
def _pairs(career, ids, hi, ticked) -> dict:
    several = len(ticked) > 1
    out: dict = {}
    bp = TG.batting_pairs(career, ids)
    if len(bp):
        x = bp.head(20)
        out["bat"] = table(["Pair", "Team", "Stands", "Runs", "Avg", "Best", "Big stands" if several else f"{bp.attrs.get('stand', 50)}+"],
                           [[r.pair, r.team, int(r.stands), int(r.runs), fmt(r.average, 1), r.best, int(r.big_stands)] for r in x.itertuples()],
                           num=[2, 3, 4, 5, 6], hi=hi(x.team),
                           parts=[dict(runs=int(r.runs), outs=int(r.broken), what="stands") for r in x.itertuples()])
        out["bat"]["note"] = ("Only stands where the scorecard shows who batted together (see Records, best stand for each wicket)."
                              + (f" Big stands, by each format's own bar: {TG.bars_said(career, ids, 'stand')}." if several else ""))
    wp = TG.bowling_pairs(career, ids)
    if len(wp):
        some, least = _enough(wp, "innings")
        x = some.head(20)
        out["bowl"] = table(["Pair", "Team", "Inns", "Wkts", "Wkts/inns", *(["Of the usual"] if several else []), "Econ"],
                            [[r.pair, r.team, int(r.innings), int(r.wickets), f"{r.per_innings:.1f}", *([pct(r.share)] if several else []), fmt(r.economy, 2)] for r in x.itertuples()],
                            num=[2, 3, 4, 5, 6] if several else [2, 3, 4, 5], hi=hi(x.team), parts=[dict(bruns=int(r.runs), bballs=int(r.balls)) for r in x.itertuples()])
        out["bowl"]["note"] = ("Of the usual: their wickets against what the usual two bowlers take in as many innings of the same competitions. The most first. " if several else "") + f"{least} innings together or more to be listed."
    chem = TD.chemistry(career, ids)
    if chem.empty:
        out["chem_none"] = "No pair has 3 named stands yet."
    else:
        x = chem.head(15)
        out["chem"] = table(["Pair", "Team", "Stands", "Avg stand", "Usual stand", "To expect"],
                            [[r.pair, r.team, int(r.stands), f"{r.average:.1f}", f"{r.expected:.1f}", _pct_s(r.chemistry)] for r in x.itertuples()],
                            num=[2, 3, 4, 5], hi=hi(x.team))
        out["chem"]["luck"] = R9.pair_marks(career, tuple(ids), [tuple(two_of(r.pair)) for r in x.itertuples()], list(x.team))
        out["chem"]["note"] = (f"Usual stand: what the average pair makes for the same wickets {'in the same competitions' if several else 'here'}, so an opening pair is compared "
                               "with opening stands. To expect: how much more than that their next stands should bring; most of a short record together is luck, so usual stands "
                               "are added to it. +10% is a tenth more than the usual pair.")
    sp = TD.sr_pressure(career, ids)
    if sp.empty:
        out["pressure_none"] = "White-ball cricket only, and batters need 3+ named stands."
    else:
        sp, least = _enough(sp, "innings")
        x = pd.concat([sp.head(6), sp.tail(6)]).drop_duplicates("player")
        out["pressure"] = table(["Batter", "Team", "Inns", "Partners' SR with them", "Partners' SR otherwise", "Effect"],
                                [[r.player, r.team, int(r.innings), fmt(r.partner_sr_with, 1), fmt(r.partner_sr_without, 1),
                                  _pct_s(r.effect)] for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
        out["pressure"]["note"] = ("The slowest-scoring partnerships first, then the fastest. The scorecards don't split a "
                                   "stand's runs, so this uses the partners' whole innings: a hint, not proof."
                                   + (" White-ball cricket only; otherwise is in the same mix of competitions." if several else ""))
    return out


# --------------------------------------------------------------------------- Player of the Series (the current 16)
def _series(career, ids, ticked) -> dict:
    several = len(ticked) > 1
    ps = TG.player_of_series(career, ids)
    if ps.empty:
        return dict(series_none="No bilateral series here.")
    m = career.matches
    job = WF.jobs(career, set(m[m.match_id.isin(set(ids))].section))
    first = m[m.series_id != ""].groupby("series_id").agg(start=("date", "min"), home=("home", "first"), away=("away", "first"))
    ps = ps.join(first, on="series_id").sort_values("start", ascending=False, kind="stable")
    t = table(["Started", *(["Competition"] if several else []), "Series", "Player", "For", "Runs", "Wkts", "Impact"],
              [[f"{r.start:%b %Y}", *([r.section] if several else []), f"{r.home} v {r.away}", r.player, r.team, *WF.two(job.get(r.player), r.runs, r.wickets), f"{plain(r.points, 0)}"]
               for r in ps.itertuples()], num=[k + int(several) for k in (4, 5, 6)])
    t["note"] = f"Impact: {PT.rule('several')}."
    return dict(series=t)


# --------------------------------------------------------------------------- upsets (the current 15)
def _upsets(career, ticked) -> dict:
    from ccstats import rankings as R
    several, where = len(ticked) > 1, called(career, ticked)
    up = TG.upsets(career, ticked)
    note = (f"Chance from the two teams' ratings (Elo) before the game (see Rankings); an upset is a win they gave under {PL.UPSET_BELOW}%. "
            + ("Each competition by its own ratings, weighed by how well they predict results there." if several else R.chance_line(career, ticked[0])))
    if up.empty:
        # (said in full with no upsets too, as with them: where the chance comes from and what counts as an upset;
        # found 19 December by the weekly nothing-lost crawl, the test career's upsets gone with the honest chances)
        return dict(upsets_none="No upsets yet. " + note, sec=where)
    t = table(["Match", *(["Competition"] if several else []), "Winner", "Beat", "Their chance", "Elo going in"],
              [[f"{r.date:%d %b %Y}", *([r.section] if several else []), r.winner, r.loser, f"{r.chance:.0f}%", f"{r.winner_elo:.0f} v {r.loser_elo:.0f}"]
               for r in up.itertuples()], num=[3 + int(several)], links=list(up.match_id))
    t["note"] = note
    return dict(upsets=t, sec=where)


# --------------------------------------------------------------------------- fastest to (the current 91)
def _fastest(career, all_ids, ticked, hi) -> dict:
    several = len(ticked) > 1
    each = TG.fastest(career, all_ids)
    unit_of = {sec: fa.attrs.get("unit", "innings") for sec, fa in each}
    if several:
        by = [s for s in ticked if unit_of.get(s) == "matches"]
        out: dict = dict(fast_note="Counted in innings" + (f" (in matches in {SG.listed(by)}, as Test records are)" if by else "")
                         + ", across every season, each competition on its own: 20 innings of Tests and 20 of T20s aren't the same road to 1,000 runs.")
    else:
        unit = unit_of.get(ticked[0], "innings")
        out = dict(fast_note=f"Counted in {unit}" + (" (as Test records are)" if unit == "matches" else "") + f", across every season of {ticked[0]}.")
    groups = []
    for sec, fa in each:
        unit = unit_of[sec]
        for (what, ms), g in fa.groupby(["what", "milestone"], sort=False):
            x = g.head(8)
            groups.append(dict(title=f"Fastest to {ms:,} {what}" + (f" · {sec}" if several else ""), right=f"{len(g)} player{'s' if len(g) != 1 else ''} got there",
                               table=table(["#", "Player", "Team", "Took", "Reached"],
                                           [[int(r.rank), r.player, r.team, f"{r.taken} {unit}", f"{r.date:%d %b %Y}"] for r in x.itertuples()],
                                           num=[0], hi=hi(x.team))))
    if groups:
        out["fast"] = groups
    else:
        out["fast_none"] = "Nobody has reached a milestone here yet."
    return out


# --------------------------------------------------------------------------- match impact (the current 94)
def _impact(career, ids, ticked, season, hi) -> dict:
    several = len(ticked) > 1
    mi = TG.match_impact(career, ids)
    if mi.empty:
        return dict(impact_none="No matches yet.")
    top = mi.sort_values(["share", "impact"] if several else ["impact"], ascending=[True, False] if several else False, kind="stable").head(15)
    job = WF.jobs(career, ticked)
    out: dict = dict(top=table(["Match", *(["Competition"] if several else []), "Player", "Team", "Impact", *(["How rare"] if several else []), "Did"],
                               [[f"v {r.opponent}, {r.date:%d %b %Y}", *([r.section] if several else []), r.player, r.team, f"{plain(r.impact, 0)}", *([TG.one_in(r.share)] if several else []),
                                 WF.did(job.get(r.player), r.runs, r.wickets, r.of, wkts="wkt")] for r in top.itertuples()], num=[3 + int(several)], hi=hi(top.team),
                               links=list(top.match_id)))
    if several:
        out["top"]["note"] = "Impact against each competition's own usual pace. " + R9.RARE.replace("innings", "matches")
    of = "times" if several else "impact"
    g = mi.groupby("player").agg(matches=(of, "size"), avg=(of, "mean"), team=("team", "last")).reset_index()
    g = g[g.matches >= max(3, int(g.matches.quantile(0.5)))].sort_values("avg", ascending=False, kind="stable").head(12)
    if len(g):
        where = _where(career, ticked, season)
        t0 = g.iloc[0]
        if several:
            says = SG.lines(f"Impact per match of the regulars in {where}, against the average player's in the same competitions: 2.0 is twice as much. Impact: {PT.rule('several')}.",
                            f"{t0.player}, {t0.avg:.1f} times the average player's", "One number for everything a player does in a match with bat and ball, so a batter and a bowler can be compared.",
                            best_label="Most impact per match")
        else:
            mean = float(mi.impact.mean())
            whose = f"the average player's {mean:.0f}"
            says = SG.lines(f"Impact per match of the regulars in {where}: {PT.rule(mi.attrs.get('kind', 'one'))}.",
                            f"{t0.player}, {t0.avg:.0f} a match ({beside_usual(t0.avg, mean, whose)})" if mean else f"{t0.player}, {t0.avg:.0f} a match",
                            "One number for everything a player does in a match with bat and ball, so a batter and "
                            "a bowler can be compared.", best_label="Most impact per match")
        out["per"] = dict(rows=[dict(label=r.player, value=round(float(r.avg), 2 if several else 1), text=f"{plain(r.avg)}×" if several else plain(r.avg, 0), note=f"{counted(r.matches, 'match')} · {r.team}")
                                for r in g.itertuples()], **says)
    return out


# --------------------------------------------------------------------------- badges (the current 119)
def _badges(career, ids, ticked, mine, hi) -> dict:
    several = len(ticked) > 1
    ach = PD.achievements(career, ids)
    out: dict = dict(sec=called(career, ticked))
    if ach.empty:
        out["badges_none"] = "No badges yet."
    else:
        x = ach.head(40)
        of = career.matches.set_index("match_id").section
        out["badges"] = table(["Match", *(["Competition"] if several else []), "Badge", "Player", "Team", ""],
                              [[f"{r.date:%d %b %Y}", *([of[r.match_id]] if several else []), f"🏅 {r.badge}", r.player, r.team, r.detail] for r in x.itertuples()],
                              hi=hi(x.team), links=list(x.match_id))
        vc = ach.badge.value_counts()
        out["common"] = table(["Badge", "Times"], [[b, int(n)] for b, n in vc.items()], num=[1])
    out["badge_note"] = ("T20: 5-for, hundred, 100 at a strike rate of 200+, fifty off 20 balls. One-day: 150, double hundred, "
                         "five-for. Tests: double and triple hundreds, seven in an innings, ten in a match, a hundred or five-for "
                         "in both innings, carried the bat, a pair. Any format: hundred on debut, hundred and five-for in a match, "
                         "three big scores in a row, a hundred or Player of the Match in a final.")
    won = [(r.date, t, r) for t in sorted(mine) for r in PD.team_achievements(career, t, ids).itertuples()]
    won.sort(key=lambda x: x[0], reverse=True)
    mark = {"Champions": "🏆", "Unbeaten league season": "🛡️"}
    out["team_badges"] = table(["Team", "Badge", "Against, or in", "When"],
                               [[t, f"{mark.get(r.badge, '🧹')} {r.badge}", r.detail, f"{d:%b %Y}"] for d, t, r in won]) if won else None
    return out


# --------------------------------------------------------------------------- batter v bowler (the current 120)
def _bvb(career, ids, ticked, batter="", bowler="") -> dict:
    b, w = career.batting, career.bowling
    bat_names = sorted(b[b.did_bat & b.match_id.isin(ids)].player.unique())
    bowl_names = sorted(w[(w.balls > 0) & w.match_id.isin(ids)].player.unique())
    batter = batter if batter in set(bat_names) else ""
    bowler = bowler if bowler in set(bowl_names) else ""
    where = " + ".join(ticked)
    m = career.matches
    whole = tuple(m[m.section.isin(ticked)].match_id)
    vs_bat = PD.faced(career, ids, batter=batter) if batter else None
    vs_bowl = PD.faced(career, ids, bowler=bowler) if bowler else None
    out: dict = dict(batter=batter, bowler=bowler, where=where)
    # once one is picked, the other list shows who they've met first (most dismissals first)
    met_bat = dict(zip(vs_bat.name, vs_bat.dismissals)) if vs_bat is not None else {}
    met_bowl = dict(zip(vs_bowl.name, vs_bowl.dismissals)) if vs_bowl is not None else {}
    if vs_bat is not None:
        bowl_names = list(vs_bat.name) + [x for x in bowl_names if x not in met_bat]
    if vs_bowl is not None:
        bat_names = list(vs_bowl.name) + [x for x in bat_names if x not in met_bowl]
    out["batters"] = [dict(v=x, label=x, note=(f"out to them {met_bowl[x]}×" if met_bowl.get(x) else "met" if x in met_bowl else ""))
                      for x in bat_names]
    out["bowlers"] = [dict(v=x, label=x, note=(f"got them out {met_bat[x]}×" if met_bat.get(x) else "met" if x in met_bat else ""))
                      for x in bowl_names]
    if bool(batter) != bool(bowler):
        one, t_ = (batter, vs_bat) if batter else (bowler, vs_bowl)
        other = "bowler" if batter else "batter"
        if t_ is None or t_.empty:
            out["one_none"] = f"No {other}s met {one} yet in {where}."
        else:
            top = t_.head(12)
            these, batters = tuple(ids), [batter] if batter else list(top.name)
            k = [R9.duel_mark(career, these, batter or r.name, bowler or r.name, whole, batters) for r in top.itertuples()]
            out["one"] = table([other.capitalize(), "Innings met", "Got out" if batter else "Got them out", "Usual", "Batter's runs in those innings"],
                               [[r.name, int(r.innings), int(r.dismissals), f"{x['expected']:.1f}", int(r.runs)] for r, x in zip(top.itertuples(), k)], num=[1, 2, 3, 4])
            out["one"]["luck"] = [dict(state=x["state"], tip=x["tip"]) for x in k]        # round 9: more than luck, or not
            out["one_title"] = f"{one} against every {other} met"
    elif not batter:
        out["pick"] = "Pick a batter, a bowler, or both."
    if batter and bowler:
        bv = PD.batter_v_bowler(career, batter, bowler, ids)
        inns = bv["innings"]
        if inns.empty:
            out["both_none"] = f"{bowler} has never bowled at {poss(batter)} side while {batter} batted in {where}."
        else:
            out["kpis"] = [dict(k="Innings met", v=str(bv["meetings"])), dict(k=f"{bowler.split()[-1]} got them out", v=str(bv["dismissals"])),
                           dict(k="Batter's runs in those innings", v=str(bv["runs"])),
                           dict(k="Average v this bowler", v=fmt(bv["runs_when_out"] / bv["dismissals"], 1) if bv["dismissals"] else "–",
                                how=(f"{counted(bv['runs_when_out'], 'run')} ÷ {counted(bv['dismissals'], 'time')} out" if bv["dismissals"] else ""))]
            k = R9.duel_mark(career, tuple(ids), batter, bowler, whole, [batter])
            # (by what is usual for two like these, and only when it's more than luck: until 25 December anybody out four times in ten had "bowler on top", with "could be luck" beside it)
            ahead = bv["dismissals"] - k["expected"]
            verdict = ("too early to say" if k["state"] == RL.EARLY else "even so far" if k["state"] != RL.REAL else "bowler on top" if ahead > 0 else "batter on top")
            out["verdict"] = f"Verdict: {verdict} ({_n(bv['dismissals'], 'dismissal')} in {bv['meetings']} innings, {k['expected']:.1f} would be usual)."
            out["kpis"].insert(2, dict(k="Usual for these two", v=f"{k['expected']:.1f}", how=k["tip"]))
            out["luck"] = dict(state=k["state"], tip=k["tip"])
            out["meetings"] = table(["Match", "Competition", "Batter's score", "How out", "Bowler's figures"],
                                    [[f"{r.date:%d %b %Y}", r.section, f"{r.runs}{'' if r.out else '*'} ({r.balls})",
                                      ("✔ " + r.dismissal) if r.bowler == bowler and r.out else r.dismissal or "not out",
                                      f"{r.bowl_wkts}/{r.bowl_runs}"] for r in inns.itertuples()], links=list(inns.match_id))
            out["meetings"]["note"] = ("The scorecards don't say which bowler each run came off, so these are the batter's whole "
                                       "innings when the two met. ✔ = this bowler got them out.")
    return out


# --------------------------------------------------------------------------- clutch (the current 127)
def _clutch(career, ids, hi, ticked) -> dict:
    several = len(ticked) > 1
    cb, cw = TG.clutch(career, ids)
    multi = cb.attrs.get("kind") in ("multi", "several")
    fourth = multi and (not several or "multi" in TG.kinds(career, ids).values())
    out: dict = dict(clutch_note=f"Big games: knockouts, close games (by {'each' if several else 'this'} format's margins) and series deciders"
                     + (", plus the 4th innings of a multi-day game." if fourth else ".")
                     + (" Otherwise: the rest of their games, in the same mix of formats." if several else ""))
    if cb.empty:
        out["bat_none"] = "Not enough big games yet."
    else:
        cb, least = _enough(cb, "clutch_innings", "other_innings")
        x = cb.head(15)
        out["bat"] = table(["Batter", "Team", "Big-game inns", "Avg then", "Avg otherwise", "Lift"],
                           [[r.player, r.team, int(r.clutch_innings), fmt(r.clutch_avg, 1), fmt(r.other_avg, 1), _pct_s(r.lift)]
                            for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
        out["bat"]["luck"] = _lucks(career, ids, x, "bat", "clutch", "big")
        out["bat"]["note"] = f"{least} innings or more each way to be listed."
    if cw.empty:
        out["bowl_none"] = "Not enough big games yet."
    else:
        cw, least = _enough(cw, "clutch_innings", "other_innings")
        x = cw.head(15)
        out["bowl"] = table(["Bowler", "Team", "Big-game inns", "Wkts/inns then", "Otherwise", "Avg then" if multi else "Econ then", "Lift"],
                            [[r.player, r.team, int(r.clutch_innings), f"{r.clutch_wpi:.2f}", f"{r.other_wpi:.2f}",
                              fmt(r.clutch_avg, 1) if multi else fmt(r.clutch_econ, 2), _pct_s(r.lift)] for r in x.itertuples()],
                            num=[2, 3, 4, 5, 6], hi=hi(x.team))
        out["bowl"]["luck"] = _lucks(career, ids, x, "bowl", "clutch", "big", "average")
        out["bowl"]["note"] = f"{least} innings or more each way to be listed."
    return out


# --------------------------------------------------------------------------- partnership breakers (stage 5)
def _breakers(career, ids, hi) -> dict:
    """Bowlers ranked by the stands of 50 and more they ended (ccstats/breakers.py), and the biggest stands broken."""
    from ccstats import breakers as BR
    t = BR.table(career, ids)
    out: dict = dict(breakers_note=f"A stand of {BR.MIN_STAND}+ is broken by the bowler who took the wicket that ended it "
                     "(a run out counts for no one). Only innings where the scorecard shows who batted together.")
    if t.empty:
        out["breakers_none"] = f"No stand of {BR.MIN_STAND} or more has been broken by a bowler here yet."
        return out
    x = t.head(20)
    out["breakers"] = table(["Bowler", "Team", "Stands broken", "Biggest", "Avg stand", "Mat"],
                            [[r.bowler, r.team, int(r.broken), int(r.biggest), f"{r.average:.1f}", int(r.matches)]
                             for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
    b = BR.broken(career, ids)
    m = career.matches.set_index("match_id")
    big = b.sort_values(["runs", "wicket"], ascending=[False, True]).head(10)
    out["biggest"] = table(["Stand", "Wicket", "Broken by", "Batter out", "Against", "Date"],
                           [[int(r.runs), f"{int(r.wicket)}{suffix(int(r.wicket))}", r.bowler, r.batter,
                             m.home[r.match_id] if m.away[r.match_id] == r.team else m.away[r.match_id],
                             f"{m.date[r.match_id]:%d %b %Y}"] for r in big.itertuples()],
                           num=[0], hi=hi(big.team))
    top = x.iloc[0]
    out.update(SG.lines("Bowlers ranked by the stands of 50 and more they ended.",
                        SG.best_line([(SG.with_team(r.bowler, r.team), r.broken) for r in t.itertuples()], fmt=lambda v: counted(v, "stand") + " broken"),
                        "Shows who to bring on when a pair gets set: the bowlers who end big partnerships, not just "
                        "the ones who take the tail.", best_label="Most broken"))
    return out


# --------------------------------------------------------------------------- the four patterns (your requests of 1 December)
PATTERN = {   # situation: (what the first figure is, what it's against, the note)
    "bounce": ("after a failure", "usually",
               "The innings straight after one out for under 10 (a not-out is never a failure), against all their innings; "
               "bowling: the match after one they bowled in without a wicket."),
    "starters": ("in a first match", "later",
                 "Their first match of each series (a bilateral series, or a tournament or league season) against the later "
                 "matches of those series; only series they played at least twice."),
    "settling": ("first season", "after",
                 "Their first season here against the seasons after, every season counted (the season picked doesn't "
                 "apply). A first season only counts when the career saw this competition before it, as a player may have "
                 "played it before the career began."),
    "halves": ("first half", "second half",
               "Their team's league games in each season split in two halves by date (the first half has the odd game), "
               "knockouts left out."),
}


def _pattern(career, ids, situation: str, hi, ticked) -> dict:
    several = len(ticked) > 1
    this, rest, note = PATTERN[situation]
    if several:
        note = note.replace("first season here", "first season in a competition").replace("later here", "later there").replace("saw this competition", "saw that competition") + " " + SAME_MIX
    out: dict = dict(note=note)
    for side, count in (("bat", "Inns"), ("bowl", "Mat")):
        d = TG.pattern(career, ids, situation, side)
        if d.empty:
            out[f"{side}_none"] = "Nobody has enough innings each way yet." if side == "bat" else "Nobody has enough matches each way yet."
            continue
        d, least = _enough(d, "times", "others")
        x = d.head(30)
        out[side] = table(["Player", "Team", count, f"Avg {this}", f"Avg {rest}", "Difference"],
                          [[r.player, r.team, int(r.times), fmt(r.this["average"], 1), fmt(r.rest["average"], 1),
                            signed(r.difference, 1)] for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
        out[side]["luck"] = _lucks(career, ids, x, side, situation, "after" if situation == "bounce" else "first")
        out[side]["note"] = ("Difference: their average in it less the other (higher is better)." if side == "bat" else
                             "Difference: the other average less theirs in it (fewer runs a wicket is better, so higher is better).") + f" {least} {'innings' if side == 'bat' else 'matches'} or more each way to be listed."
    return out


# --------------------------------------------------------------------------- debut classes (round 8, idea 7)
def _debuts(career, ticked, mine) -> dict:
    """Each season's debut class here, newest first: how many, who's still playing, the best of each."""
    from ccstats import debuts as DB
    several, where = len(ticked) > 1, called(career, ticked)
    rows = DB.classes(career, ticked)
    if not rows:
        return dict(classes=None, classes_none="No matches here yet.")
    mine_s = set(mine)
    t = table(["Class", "Debuts", "Still playing", "Most runs", "Most wickets", "Best marks"],
              [[r["season"] + (" (already playing)" if r["first"] else ""), r["debuts"], len(r["still"]),
                r["best_runs"], r["best_wickets"], r["best_marks"]] for r in rows], num={1, 2},
              hi=[any(r["teams"].get(p) in mine_s for p in r["still"]) for r in rows])
    t["note"] = (f"Every player here by the season of their first match in {where}. "
                 + ("Whoever was first seen in a competition's opening season was already playing when your career began, not in a class. " if several else
                    "The first season in the career is everyone already playing when your career began, not a class. ")
                 + "Still playing: played in the latest "
                 f"season here. Best marks: the highest average mark out of 10 over {DB.MARKS_FROM} or more series (or "
                 "tournaments). Lit: a class with one of your players still playing.")
    still = [dict(season=r["season"], players=[dict(player=p, team=r["teams"].get(p, ""), mine=r["teams"].get(p) in mine_s)
                                               for p in r["still"]][:30], more=max(0, len(r["still"]) - 30))
             for r in rows if r["still"] and not r["first"]]
    return dict(classes=t, still=still)

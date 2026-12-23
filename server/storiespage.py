"""Player stories (stage 3): the old site's 15 tabs, in the same order (your answer 3 of 13 November): form guide,
milestones and records, win when they fire, heroes in defeat, carried the team, quirks, after a hundred, pairs,
Player of the Series, upsets, fastest to, match impact, badges, batter v bowler and clutch.

One competition and season at a time, as the current page (milestones, records, upsets and fastest-to count every
season of it); Batter v bowler follows the competition dropdown with tick boxes instead (your answer 32: ticking Tests
and ODIs adds their meetings up; the "Every competition" switch is gone, answer 17). No fielding anywhere (14
November): match impact is runs and wickets only. The sums are in the engine (ccstats/players.py, playerdeep.py,
teamdeep.py); this only turns them into what the page shows."""

from __future__ import annotations

from ccstats.partnerships import suffix

import pandas as pd

from ccstats import playerdeep as PD
from ccstats import players as PL
from ccstats import teamdeep as TD
from ccstats import whatfor as WF
from ccstats.stats import counted, poss

from . import round9 as R9
from . import styleguide as SG
from .cache import kept
from .teampage import _n, choices, fmt, pct, secs_of, signed, table
from ccstats.stats import signed_pct
from ccstats.stats import num

PRESSURE = "Under pressure"
TABS = ["Form guide", "Milestones and records", "Win when they fire", "Heroes in defeat", PRESSURE, "Quirks",
        "After a hundred", "Pairs", "Player of the Series", "Upsets", "Fastest to", "Match impact", "Badges",
        "Batter v bowler", "Partnership breakers", "Series starters", "Settling in", "Early and late", "Debut classes"]
# the three tabs that became one with the rescue acts (round 9, B11): an old address opens it at that part
OLD_TABS = {"Clutch": "clutch", "Carried the team": "carried", "Bouncing back": "bounce"}


def _pct_s(v) -> str:
    t = signed(v)
    return t if t == "–" else t + "%"


def stories_page(career, q: dict, mine: list[str]) -> dict:
    ch = choices(career)
    if not ch:   # a career made before any game was played
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES, tabs=TABS, tab=TABS[0]))
    asked_tab = PRESSURE if q.get("tab") in OLD_TABS else q.get("tab")
    tab = asked_tab if asked_tab in TABS else TABS[0]
    every = [c["section"] for c in ch]
    asked = [s for s in secs_of(q.get("section", "")) if s in set(every)] or [every[0]]
    ticked = asked if tab == "Batter v bowler" else asked[:1]   # only Batter v bowler adds competitions up (answer 32)
    seasons = sorted({s for c in ch if c["section"] in set(ticked) for s in c["seasons"]}, reverse=True)
    season = str(q.get("season", ""))
    season = season if season in seasons else ""
    head = dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], tabs=TABS, tab=tab,
                ticked=ticked, section="|".join(ticked), seasons=seasons, season=season, at=OLD_TABS.get(q.get("tab"), ""))
    extra = (str(q.get("batter", "")), str(q.get("bowler", ""))) if tab == "Batter v bowler" else ()
    key = ("stories", tab, tuple(ticked), season, tuple(mine)) + extra
    body = kept(career, key, lambda: _tab(career, tab, ticked, season, mine, *extra))
    return SG.clean({**head, **body})


def _tab(career, tab, ticked, season, mine, *extra) -> dict:
    m = career.matches
    here = m[m.section.isin(ticked)]
    all_ids = list(here.match_id)                      # milestones, records, upsets and fastest-to: every season
    ids = list((here[here.season.astype(str) == season] if season else here).match_id)
    sec = ticked[0]
    mine_s = set(mine)
    hi = lambda teams: [any(t in mine_s for t in str(x).split(" / ")) for x in teams]   # noqa: E731
    fn = {"Form guide": lambda: _form(career, ids, hi), "Milestones and records": lambda: _milestones(career, all_ids, sec, hi),
          "Win when they fire": lambda: _fire(career, ids, hi, sec), "Heroes in defeat": lambda: _heroes(career, ids),
          PRESSURE: lambda: _pressure(career, ids, sec, season, mine, hi), "Quirks": lambda: _quirks(career, ids),
          "After a hundred": lambda: _after(career, ids, hi), "Pairs": lambda: _pairs(career, ids, hi),
          "Player of the Series": lambda: _series(career, ids), "Upsets": lambda: _upsets(career, sec),
          "Fastest to": lambda: _fastest(career, all_ids, sec, hi), "Match impact": lambda: _impact(career, ids, sec, season, hi),
          "Badges": lambda: _badges(career, ids, sec, mine, hi), "Batter v bowler": lambda: _bvb(career, ids, ticked, *extra),
          "Partnership breakers": lambda: _breakers(career, ids, hi), "Series starters": lambda: _pattern(career, ids, "starters", hi),
          "Settling in": lambda: _pattern(career, all_ids, "settling", hi), "Early and late": lambda: _pattern(career, ids, "halves", hi),
          "Debut classes": lambda: _debuts(career, sec, mine)}
    return fn[tab]()


# --------------------------------------------------------------------------- form guide (the current 18)
def _form(career, ids, hi) -> dict:
    fb, fw = PL.form_guide(career, ids)
    out: dict = {}
    arrow = lambda t, base: "▲" if t > 0.25 * base else "▼" if t < -0.25 * base else "▬"   # noqa: E731
    if fb.empty:
        out["bat_none"] = "Batters need 6+ innings."
    else:
        x = fb.head(30)
        out["bat"] = table(["Player", "Team", "Last 5", "Avg last 5", "Avg here", ""],
                           [[r.player, r.team, r.last, fmt(r.recent_avg, 1), fmt(r.career_avg, 1), arrow(r.trend, r.career_avg)]
                            for r in x.itertuples()], num=[3, 4], hi=hi(x.team))
    if fw.empty:
        out["bowl_none"] = "Bowlers need 6+ innings."
    else:
        x = fw.head(30)
        out["bowl"] = table(["Player", "Team", "Last 5", "Wkts/inns last 5", "Wkts/inns", "Econ last 5", ""],
                            [[r.player, r.team, r.last, fmt(r.recent_wpi, 1), fmt(r.career_wpi, 1), fmt(r.recent_econ, 2),
                              arrow(r.trend, r.career_wpi)] for r in x.itertuples()], num=[3, 4, 5], hi=hi(x.team))
    out["note"] = ("▲ hotter than usual (25%+ above their own average) · ▼ colder · ▬ about normal. Your team's players are "
                   "lit up. Analytics → Is the form real? says whether a hot run is more than luck.")
    return out


# --------------------------------------------------------------------------- milestones and records (the current 9, 64)
def _milestones(career, all_ids, sec, hi) -> dict:
    out: dict = dict(sec=sec)
    mw = PL.milestone_watch(career, all_ids)
    if mw.empty:
        out["miles_none"] = "Nobody is close to a milestone right now."
    else:
        x = mw.head(25)
        out["miles"] = table(["Player", "Team", "Milestone", "Now", "Needs"],
                             [[r.player, r.team, f"{r.next:,} {r.what}", f"{r.now:,}", f"{r.needed:,}"] for r in x.itertuples()],
                             num=[3, 4], hi=hi(x.team))
    rw = PL.record_watch(career, sec)
    if rw.empty:
        out["records_none"] = "No record is under threat right now."
    else:
        out["records"] = table(["Record", "Holder", "Chaser", "Now", "Needs"],
                               [[r.record, f"{r.holder} {r.record_value:,}", r.chaser, f"{r.now:,}", f"{r.needed:,}"]
                                for r in rw.itertuples()], num=[3, 4])
        out["records"]["note"] = ("Career records: players within 15% of the leader. Season records: players within 25% "
                                  "while the season is still going.")
    return out


# --------------------------------------------------------------------------- win when they fire (the current 8)
def _fire(career, ids, hi, sec) -> dict:
    wb, ww = PL.win_when(career, ids)
    big, haul = wb.attrs.get("big", 50), wb.attrs.get("haul", 3)
    out: dict = dict(parts=[])
    for side, d, title, what in (("bat", wb, f"When they make {big}+", f"{big}+ scores"), ("bowl", ww, f"When they take {haul}+ wickets", f"{haul}-wicket hauls")):
        part = dict(title=title)
        if d.empty:
            part["none"] = f"Nobody has 3+ {what} yet."
        else:
            x = d.head(20)
            part["table"] = table(["Player", "Team", "Times", "Win % then", "Win % otherwise", "Lift"],
                                  [[r.player, r.team, int(r.times), pct(r.pct_when), pct(r.pct_other), signed(r.lift)]
                                   for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
            part["table"]["luck"] = [R9.fire_mark(career, sec, r.player, side, ids) for r in x.itertuples()]        # round 9
        out["parts"].append(part)
    return out


# --------------------------------------------------------------------------- heroes in defeat (the current 12)
def _heroes(career, ids) -> dict:
    hb, hw = PL.heroes_in_defeat(career, ids)
    out: dict = {}
    if len(hb):
        out["bat"] = table(["Match", "Player", "Score", "For", "Against"],
                           [[f"{r.date:%d %b %Y}", r.player, f"{r.runs}{'' if r.out else '*'} ({r.balls})", r.team, r.opposition]
                            for r in hb.itertuples()], links=list(hb.match_id))
    if len(hw):
        out["bowl"] = table(["Match", "Player", "Figures", "For", "Against"],
                            [[f"{r.date:%d %b %Y}", r.player, f"{r.wickets}/{r.runs}", r.team, r.opposition] for r in hw.itertuples()],
                            links=list(hw.match_id))
    return out


# --------------------------------------------------------------------------- carried the team (the current 13)
def _pressure(career, ids, sec, season, mine, hi) -> dict:
    """Everything done under pressure in one place (round 9, B11): who scores when the side is in trouble, the best rescue
    innings, big games, who carries their team, and the innings after a failure."""
    return dict(**R9.trouble(career, tuple(ids), sec, mine), clutch=_clutch(career, ids, hi), carried=_carried(career, ids, sec, season),
                bounce=_pattern(career, ids, "bounce", hi))


def _carried(career, ids, sec, season) -> dict:
    ci, cp = PL.carried(career, ids)
    out: dict = {}
    if len(ci):
        out["one"] = table(["Match", "Player", "Runs", "Team total", "Share"],
                           [[f"{r.team} v {r.opposition}", r.player, f"{r.runs}{'' if r.out else '*'}", f"{int(r.team_total)}",
                             f"{r.share:.0f}%"] for r in ci.itertuples()], num=[2, 3, 4], links=list(ci.match_id))
    top = cp.head(12)
    if top.empty:
        out["share_none"] = "Not enough innings yet."
    else:
        t0 = top.iloc[0]
        where = sec + (f" {season}" if season else "")
        out["share"] = dict(rows=[dict(label=r.player, value=round(float(r.share), 2), text=f"{r.share:.1f}%",
                                       note=f"{r.runs} of {num(r.team_runs)} runs in {r.innings} innings · {r.team}") for r in top.itertuples()],
                            **SG.lines(f"Each batter's share of their team's runs in the innings they batted in {where} (5+ innings).",
                                       f"{t0.player}, {t0.share:.1f}% of {poss(t0.team)} runs ({t0.runs} of {t0.team_runs}); an "
                                       "even share across 11 batters would be about 9%",
                                       "Shows which teams lean on one batter: if they fail, the team usually does too.",
                                       best_label="Carries most"))
    return out


# --------------------------------------------------------------------------- quirks (the current 11)
def _quirks(career, ids) -> dict:
    q = PL.quirks(career, ids)
    out: dict = {}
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
def _after(career, ids, hi) -> dict:
    ah = PL.after_hundred(career, ids)
    if ah.empty:
        return dict(after_none="No hundreds followed by another innings yet.")
    t = table(["Player", "Hundreds", "Next innings", "Avg next innings", "Avg overall"],
              [[r.player, int(r.hundreds), r.next_scores, fmt(r.next_avg, 1), fmt(r.average, 1)] for r in ah.itertuples()],
              num=[1, 3, 4], hi=hi(ah.team))
    t["luck"] = _lucks(career, ids, ah, "bat", "hundred", "after")
    return dict(after=t)


def _lucks(career, ids, d, side: str, by: str, which: str, measure: str = "") -> list[dict]:
    """Real or luck for every row of a table of players (round 9): are they really better (or worse) in this?"""
    secs = tuple(career.matches[career.matches.match_id.isin(set(ids))].section.unique())
    return [R9.split_mark(career, secs, r.player, side, by, which, None, ids, measure) for r in d.itertuples()]


# --------------------------------------------------------------------------- pairs (the current 65, 128, 131)
def _pairs(career, ids, hi) -> dict:
    out: dict = {}
    bp = PL.batting_pairs(career, ids)
    if len(bp):
        x = bp.head(20)
        out["bat"] = table(["Pair", "Team", "Stands", "Runs", "Avg", "Best", f"{bp.attrs.get('stand', 50)}+"],
                           [[r.pair, r.team, int(r.stands), int(r.runs), fmt(r.average, 1), r.best, int(r.big_stands)] for r in x.itertuples()],
                           num=[2, 3, 4, 5, 6], hi=hi(x.team),
                           parts=[dict(runs=int(r.runs), outs=int(r.broken), what="stands") for r in x.itertuples()])
        out["bat"]["note"] = "Only stands where the scorecard shows who batted together (see Records, best stand for each wicket)."
    wp = PL.bowling_pairs(career, ids)
    if len(wp):
        x = wp.head(20)
        out["bowl"] = table(["Pair", "Team", "Inns", "Wkts", "Wkts/inns", "Econ"],
                            [[r.pair, r.team, int(r.innings), int(r.wickets), f"{r.per_innings:.1f}", fmt(r.economy, 2)] for r in x.itertuples()],
                            num=[2, 3, 4, 5], hi=hi(x.team), parts=[dict(bruns=int(r.runs), bballs=int(r.balls)) for r in x.itertuples()])
    chem = TD.chemistry(career, ids)
    if chem.empty:
        out["chem_none"] = "No pair has 3 named stands yet."
    else:
        x = chem.head(15)
        out["chem"] = table(["Pair", "Team", "Stands", "Avg stand", "Expected", "Chemistry"],
                            [[r.pair, r.team, int(r.stands), f"{r.average:.1f}", f"{r.expected:.1f}", _pct_s(r.chemistry)] for r in x.itertuples()],
                            num=[2, 3, 4, 5], hi=hi(x.team))
        out["chem"]["luck"] = R9.pair_marks(career, tuple(ids), [tuple(r.pair.split(" & ")) for r in x.itertuples()], list(x.team))
        out["chem"]["note"] = ("Expected: what the average pair makes for the same wickets here, so an opening pair is compared "
                               "with opening stands. +50% = half as much again.")
    sp = TD.sr_pressure(career, ids)
    if sp.empty:
        out["pressure_none"] = "White-ball cricket only, and batters need 3+ named stands."
    else:
        x = pd.concat([sp.head(6), sp.tail(6)]).drop_duplicates("player")
        out["pressure"] = table(["Batter", "Team", "Inns", "Partners' SR with them", "Partners' SR otherwise", "Effect"],
                                [[r.player, r.team, int(r.innings), fmt(r.partner_sr_with, 1), fmt(r.partner_sr_without, 1),
                                  _pct_s(r.effect)] for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
        out["pressure"]["note"] = ("The slowest-scoring partnerships first, then the fastest. The scorecards don't split a "
                                   "stand's runs, so this uses the partners' whole innings: a hint, not proof.")
    return out


# --------------------------------------------------------------------------- Player of the Series (the current 16)
def _series(career, ids) -> dict:
    ps = PL.player_of_series(career, ids)
    if ps.empty:
        return dict(series_none="No bilateral series here.")
    m = career.matches
    job = WF.jobs(career, set(m[m.match_id.isin(set(ids))].section))
    first = m[m.series_id != ""].groupby("series_id").agg(start=("date", "min"), home=("home", "first"), away=("away", "first"))
    ps = ps.join(first, on="series_id").sort_values("start", ascending=False)
    t = table(["Started", "Series", "Player", "For", "Runs", "Wkts", "Impact"],
              [[f"{r.start:%b %Y}", f"{r.home} v {r.away}", r.player, r.team, *WF.two(job.get(r.player), r.runs, r.wickets), f"{r.points:.0f}"]
               for r in ps.itertuples()], num=[4, 5, 6])
    t["note"] = "Impact = runs, plus each wicket worth the competition's runs per wicket."
    return dict(series=t)


# --------------------------------------------------------------------------- upsets (the current 15)
def _upsets(career, sec) -> dict:
    up = PL.upsets(career, sec)
    if up.empty:
        # (said in full with no upsets too, as with them: where the chance comes from and what counts as an upset;
        # found 19 December by the weekly nothing-lost crawl, the test career's upsets gone with the honest chances)
        from ccstats import rankings as R
        return dict(upsets_none=(f"No upsets yet. Chance from the two teams' ratings (Elo) before the game (see Rankings); "
                                 f"an upset is a win they gave under {PL.UPSET_BELOW}%. " + R.chance_line(career, sec)),
                    sec=sec)
    t = table(["Match", "Winner", "Beat", "Their chance", "Elo going in"],
              [[f"{r.date:%d %b %Y}", r.winner, r.loser, f"{r.chance:.0f}%", f"{r.winner_elo:.0f} v {r.loser_elo:.0f}"]
               for r in up.itertuples()], num=[3], links=list(up.match_id))
    from ccstats import rankings as R
    t["note"] = (f"Chance from the two teams' ratings (Elo) before the game (see Rankings); an upset is a win they gave under "
                 f"{PL.UPSET_BELOW}%. " + R.chance_line(career, sec))
    return dict(upsets=t, sec=sec)


# --------------------------------------------------------------------------- fastest to (the current 91)
def _fastest(career, all_ids, sec, hi) -> dict:
    fa = PD.fastest(career, all_ids)
    unit = fa.attrs.get("unit", "innings")
    out: dict = dict(fast_note=f"Counted in {unit}" + (" (as Test records are)" if unit == "matches" else "")
                     + f", across every season of {sec}.")
    if fa.empty:
        out["fast_none"] = "Nobody has reached a milestone here yet."
        return out
    groups = []
    for (what, ms), g in fa.groupby(["what", "milestone"], sort=False):
        x = g.head(8)
        groups.append(dict(title=f"Fastest to {ms:,} {what}", right=f"{len(g)} player{'s' if len(g) != 1 else ''} got there",
                           table=table(["#", "Player", "Team", "Took", "Reached"],
                                       [[int(r.rank), r.player, r.team, f"{r.taken} {unit}", f"{r.date:%d %b %Y}"] for r in x.itertuples()],
                                       num=[0], hi=hi(x.team))))
    out["fast"] = groups
    return out


# --------------------------------------------------------------------------- match impact (the current 94)
def _impact(career, ids, sec, season, hi) -> dict:
    mi = PD.match_impact(career, ids)
    if mi.empty:
        return dict(impact_none="No matches yet.")
    top = mi.sort_values("impact", ascending=False).head(15)
    job, kind = WF.jobs(career, set(career.matches[career.matches.match_id.isin(set(ids))].section)), mi.attrs.get("kind", "one")
    out: dict = dict(top=table(["Match", "Player", "Team", "Impact", "Did"],
                               [[f"v {r.opponent}, {r.date:%d %b %Y}", r.player, r.team, f"{r.impact:.0f}",
                                 WF.did(job.get(r.player), r.runs, r.wickets, kind, wkts="wkt")] for r in top.itertuples()], num=[3], hi=hi(top.team),
                               links=list(top.match_id)))
    g = mi.groupby("player").agg(matches=("impact", "size"), avg=("impact", "mean"), team=("team", "last")).reset_index()
    g = g[g.matches >= max(3, int(g.matches.quantile(0.5)))].sort_values("avg", ascending=False).head(12)
    if len(g):
        where = sec + (f" {season}" if season else "")
        mean = float(mi.impact.mean())
        white = mi.attrs.get("kind") != "multi"
        out["per"] = dict(rows=[dict(label=r.player, value=round(float(r.avg), 1), text=f"{r.avg:.0f}", note=f"{counted(r.matches, 'match')} · {r.team}")
                                for r in g.itertuples()],
                          **SG.lines(f"Impact per match of the regulars in {where}: runs, plus each wicket worth the competition's "
                                     f"runs per wicket ({mi.attrs['rpw']:.0f})"
                                     + (", with scoring speed and economy counted in white-ball cricket." if white else "."),
                                     f"{g.player.iloc[0]}, {g.avg.iloc[0]:.0f} a match ({signed_pct((g.avg.iloc[0] / mean - 1) * 100)} on "
                                     f"the average player's {mean:.0f})" if mean else f"{g.player.iloc[0]}, {g.avg.iloc[0]:.0f} a match",
                                     "One number for everything a player does in a match with bat and ball, so a batter and "
                                     "a bowler can be compared.", best_label="Most impact per match"))
    return out


# --------------------------------------------------------------------------- badges (the current 119)
def _badges(career, ids, sec, mine, hi) -> dict:
    ach = PD.achievements(career, ids)
    out: dict = dict(sec=sec)
    if ach.empty:
        out["badges_none"] = "No badges yet."
    else:
        x = ach.head(40)
        out["badges"] = table(["Match", "Badge", "Player", "Team", ""],
                              [[f"{r.date:%d %b %Y}", f"🏅 {r.badge}", r.player, r.team, r.detail] for r in x.itertuples()],
                              hi=hi(x.team), links=list(x.match_id))
        vc = ach.badge.value_counts()
        out["common"] = table(["Badge", "Times"], [[b, int(n)] for b, n in vc.items()], num=[1])
    out["badge_note"] = ("T20: 5-for, hundred, 100 at a strike rate of 200+, fifty off 20 balls. One-day: 150, double hundred, "
                         "five-for. Tests: double and triple hundreds, seven in an innings, ten in a match, a hundred or five-for "
                         "in both innings, carried the bat, a pair. Any format: hundred on debut, hundred and five-for in a match, "
                         "three big scores in a row, a hundred or Player of the Match in a final.")
    team_lines = []
    for t in sorted(mine):
        tb = PD.team_achievements(career, t)
        if len(tb):
            team_lines.append(f"{t}: " + ", ".join(f"🏆 {r.badge} ({r.detail})" for r in tb.itertuples()))
    out["team_badges"] = team_lines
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
            k = [R9.duel_mark(career, tuple(ids), batter or r.name, bowler or r.name, whole, [batter] if batter else list(top.name)) for r in top.itertuples()]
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
            verdict = ("bowler on top" if bv["dismissals"] / bv["meetings"] >= 0.4 else
                       "batter on top" if bv["dismissals"] == 0 and bv["meetings"] >= 3 else "even")
            out["verdict"] = f"Verdict: {verdict} ({_n(bv['dismissals'], 'dismissal')} in {bv['meetings']} innings)."
            k = R9.duel_mark(career, tuple(ids), batter, bowler, whole, [batter])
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
def _clutch(career, ids, hi) -> dict:
    cb, cw = TD.clutch(career, ids)
    multi = cb.attrs.get("kind") == "multi"
    out: dict = dict(clutch_note="Big games: knockouts, close games (by this format's margins) and series deciders"
                     + (", plus the 4th innings of a multi-day game." if multi else ".") + " Players need 3+ innings each way.")
    if cb.empty:
        out["bat_none"] = "Not enough big games yet."
    else:
        x = cb.head(15)
        out["bat"] = table(["Batter", "Team", "Big-game inns", "Avg then", "Avg otherwise", "Lift"],
                           [[r.player, r.team, int(r.clutch_innings), fmt(r.clutch_avg, 1), fmt(r.other_avg, 1), _pct_s(r.lift)]
                            for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
        out["bat"]["luck"] = _lucks(career, ids, x, "bat", "clutch", "big")
    if cw.empty:
        out["bowl_none"] = "Not enough big games yet."
    else:
        x = cw.head(15)
        out["bowl"] = table(["Bowler", "Team", "Big-game inns", "Wkts/inns then", "Otherwise", "Avg then" if multi else "Econ then", "Lift"],
                            [[r.player, r.team, int(r.clutch_innings), f"{r.clutch_wpi:.2f}", f"{r.other_wpi:.2f}",
                              fmt(r.clutch_avg, 1) if multi else fmt(r.clutch_econ, 2), _pct_s(r.lift)] for r in x.itertuples()],
                            num=[2, 3, 4, 5, 6], hi=hi(x.team))
        out["bowl"]["luck"] = _lucks(career, ids, x, "bowl", "clutch", "big", "average")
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
                        f"{SG.with_team(top.bowler, top.team)}, {int(top.broken)} stand{'s' if top.broken != 1 else ''} broken",
                        "Shows who to bring on when a pair gets set: the bowlers who end big partnerships, not just "
                        "the ones who take the tail.", best_label="Most broken"))
    return out


# --------------------------------------------------------------------------- the four patterns (your requests of 1 December)
PATTERN = {   # situation: (what the first figure is, what it's against, the note)
    "bounce": ("after a failure", "usually",
               "The innings straight after one out for under 10 (a not-out is never a failure), against all their innings; "
               "bowling: the match after one they bowled in without a wicket. 3 or more each way to be listed."),
    "starters": ("in a first match", "later",
                 "Their first match of each series (a bilateral series, or a tournament or league season) against the later "
                 "matches of those series; only series they played at least twice. 3 or more each way to be listed."),
    "settling": ("first season", "after",
                 "Their first season here against the seasons after, every season counted (the season picked doesn't "
                 "apply). A first season only counts when the career saw this competition before it, as a player may have "
                 "played it before the career began. 3 or more each way to be listed."),
    "halves": ("first half", "second half",
               "Their team's league games in each season split in two halves by date (the first half has the odd game), "
               "knockouts left out. 3 or more each way to be listed."),
}


def _pattern(career, ids, situation: str, hi) -> dict:
    from ccstats import patterns as PT
    this, rest, note = PATTERN[situation]
    out: dict = dict(note=note)
    for side, count in (("bat", "Inns"), ("bowl", "Mat")):
        d = PT.table(career, ids, situation, side)
        if d.empty:
            out[f"{side}_none"] = "Nobody has enough innings each way yet." if side == "bat" else "Nobody has enough matches each way yet."
            continue
        x = d.head(30)
        out[side] = table(["Player", "Team", count, f"Avg {this}", f"Avg {rest}", "Difference"],
                          [[r.player, r.team, int(r.times), fmt(r.this["average"], 1), fmt(r.rest["average"], 1),
                            signed(r.difference, 1)] for r in x.itertuples()], num=[2, 3, 4, 5], hi=hi(x.team))
        out[side]["luck"] = _lucks(career, ids, x, side, situation, "after" if situation == "bounce" else "first")
        out[side]["note"] = ("Difference: their average in it less the other (higher is better)." if side == "bat" else
                             "Difference: the other average less theirs in it (fewer runs a wicket is better, so higher is better).")
    return out


# --------------------------------------------------------------------------- debut classes (round 8, idea 7)
def _debuts(career, sec, mine) -> dict:
    """Each season's debut class here, newest first: how many, who's still playing, the best of each."""
    from ccstats import debuts as DB
    rows = DB.classes(career, sec)
    if not rows:
        return dict(classes=None, classes_none="No matches here yet.")
    mine_s = set(mine)
    t = table(["Class", "Debuts", "Still playing", "Most runs", "Most wickets", "Best marks"],
              [[r["season"] + (" (already playing)" if r["first"] else ""), r["debuts"], len(r["still"]),
                r["best_runs"], r["best_wickets"], r["best_marks"]] for r in rows], num={1, 2},
              hi=[any(r["teams"].get(p) in mine_s for p in r["still"]) for r in rows])
    t["note"] = (f"Every player here by the season of their first match in {sec}. The first season in the career is "
                 "everyone already playing when your career began, not a class. Still playing: played in the latest "
                 f"season here. Best marks: the highest average mark out of 10 over {DB.MARKS_FROM} or more series (or "
                 "tournaments). Lit: a class with one of your players still playing.")
    still = [dict(season=r["season"], players=[dict(player=p, team=r["teams"].get(p, ""), mine=r["teams"].get(p) in mine_s)
                                               for p in r["still"]][:30], more=max(0, len(r["still"]) - 30))
             for r in rows if r["still"] and not r["first"]]
    return dict(classes=t, still=still)

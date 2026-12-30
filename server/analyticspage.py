"""Analytics (stage 3): the old site's deeper numbers for one competition (views/analytics.py), kept as its own page
(your answer 2 of 13 November): runs against what the situation called for, averages made fair, what really wins
games, luck, match-winners, styles, consistency, whether a run of form is real, and whether to bat or bowl first.
New: the match-winners chart (your answer 14): a team's players of the match in its wins, and what they did each time.

Every format together, one, or any ticked (the owner's rule of 23 December, "I want that logic everywhere in the site"), and
one season or all of them. Every figure is measured against its own competition's average batter, bowler or side and then
added up (ccstats/together.py), so a T20 and a Test never share an average. A list that judges batting has the players in
a side to bat, one that judges bowling those in it to bowl. No fielding: contributions are runs and wickets only. The sums are
in the engine (ccstats/players.py, teamplay.py); this only turns them into what the page shows."""

from __future__ import annotations

from ccstats import players as PL
from ccstats import points as PT
from ccstats import teamplay as TP
from ccstats import together as TG
from ccstats import whatfor as WF
from ccstats.stats import Scope, counted, kind_of, player_tables, signed_num

from . import insightlook as IK
from . import round9 as R9
from . import styleguide as SG
from .cache import kept
from .teampage import _n, called, choices, fmt, ids_of, pct, seasons_of, secs_of, table, yours
from ccstats.stats import on_usual
from ccstats.stats import num

TABS = ["Runs above expected", "Fair averages", "What wins games", "Luck", "Match-winners", "Style maps", "Boom or bust",
        "Is the form real?", "Bat or bowl first?"]
STYLE_MINS = {"t20": 60, "one": 120, "multi": 200}   # balls faced or bowled to be on a style map


def analytics_page(career, q: dict, mine: list[str]) -> dict:
    ch = choices(career)
    if not ch:   # a career made before any game was played
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES, tabs=TABS, tab=TABS[0]))
    tab = q.get("tab") if q.get("tab") in TABS else TABS[0]
    every = [c["section"] for c in ch]
    asked = set(secs_of(q.get("section", "")))
    ticked = [x for x in every if x in asked] or [every[0]]
    seasons = seasons_of(career, "|".join(ticked))
    season = str(q.get("season", ""))
    season = season if season in seasons else ""
    head = dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], tabs=TABS, tab=tab, section="|".join(ticked), ticked=ticked,
                seasons=seasons, season=season, where=_where(career, ticked, season))
    team, mine = str(q.get("team", "")) if tab in (TABS[0], TABS[4], TABS[5], TABS[8]) else "", yours(career, ticked, mine)
    key = ("analytics", tab, tuple(ticked), season, team, tuple(mine))
    body = kept(career, key, lambda: _tab(career, tab, ticked, season, team, mine))
    return SG.clean({**head, **body})


def _where(career, ticked, season="") -> str:
    return called(career, ticked) + (f" {season}" if season else "")


def _tab(career, tab, ticked, season, team, mine) -> dict:
    ids = ids_of(career, ticked, season)
    # (several: those with a match here: in a season only one of those ticked was played in, it's that one's own figures: finds 67 and 91)
    where, several = _where(career, ticked, season), career.matches[career.matches.match_id.isin(set(ids))].section.nunique() > 1
    if tab == TABS[0]:
        return dict(_rae(career, ids, where, several), par=IK.above_par(career, ids, ticked, where, mine))
    if tab == TABS[1]:
        return _fair(career, ids, several)
    if tab == TABS[2]:
        return dict(_what_wins(career, ids, where, several), wins_grid=IK.wins(career, ids, ticked, where))
    if tab == TABS[3]:
        x = _luck(career, ids, where, several)
        return dict(x, answers=IK.three_answers(career, ids, where)) if "luck" in x else x
    if tab == TABS[4]:
        return _winners(career, ids, where, career.matches[career.matches.match_id.isin(set(ids))], team, mine, several)
    if tab == TABS[5]:
        m = career.matches
        real = next((x for x in m[m.section == ticked[0]].season.unique() if str(x) == season), None)
        out = _styles_together(career, ids, where) if several else _styles(career, Scope(sections=ticked, seasons=[real] if season else []), where)
        for disc, table_, what in (("bat", career.batting, "runs"), ("bowl", career.bowling, "wickets")):
            if disc in out:
                much = table_[table_.match_id.isin(set(ids))].groupby("player")[what].sum()
                out[disc] = IK.families(career, out[disc], disc, ticked, mine, much)
        return out
    if tab == TABS[6]:
        return _boom(career, ids, where, several)
    if tab == TABS[7]:
        return dict(_form(career, ids, mine, several), after_slump=kept(career, ("slump_tile", tuple(ticked), tuple(mine)), lambda: R9.slumps(career, ticked, mine)))
    return _bat_or_bowl(career, ids, where, mine, ticked)


# --------------------------------------------------------------------------- runs above expected (the current 38)
def _rae(career, ids, where, several=False) -> dict:
    rae = TG.runs_above_expected(career, ids)
    if rae.empty:
        return dict(rae_none="Not enough innings yet (5 or more each).")
    top = rae.head(12)
    t0 = top.iloc[0]
    edge = t0.above / t0.expected * 100 if t0.expected else 0
    spots = "Situations are grouped by wickets down when they came in: 0, 1, 2, 3–4, 5+."
    if several:
        says = SG.lines(f"Each batter's runs in {where} against what the average batter made coming in at the same position with the same number of wickets down "
                        "in the same competition, counted in average innings there.",
                        f"{t0.player}, worth {signed_num(t0.worth)} average innings ({counted(t0.runs, 'run')} against {num(round(t0.expected))} expected, {on_usual(edge)})",
                        "Fair credit for batting position and for the format: 30 runs more than expected is a whole innings in a T20 and half of one in a Test. " + spots,
                        best_label="Most above expected")
    else:
        says = SG.lines(f"Each batter's runs in {where} against what the average batter made coming in at the same position "
                        "with the same number of wickets down.",
                        f"{t0.player}, {signed_num(t0.above)} ({counted(t0.runs, 'run')} against {num(round(t0.expected))} expected, {on_usual(edge)})",
                        "Fair credit for batting position: a no. 7 who makes 30 coming in at 5 down has done more than an "
                        "opener making 30 at 0 for 0. " + spots, best_label="Most above expected")
    bars = dict(rows=[dict(label=r.player, value=round(float(r.worth if several else r.above), 1), text=signed_num(r.worth if several else r.above),
                           note=f"{counted(r.runs, 'run')} in {r.innings} innings, {num(round(r.expected))} expected · usually bats {r.usual_position}")
                      for r in top.itertuples()], **says)
    rows = [[r.player, r.team, int(r.innings), int(r.runs), num(round(r.expected)), signed_num(r.above), signed_num(r.per_innings, 1), *([signed_num(r.worth, 1)] if several else [])]
            for r in rae.head(30).itertuples()]
    t = table(["Player", "Team", "Inns", "Runs", "Expected", "Above", "Per inns", *(["In average innings"] if several else [])], rows, num=[2, 3, 4, 5, 6, 7] if several else [2, 3, 4, 5, 6])
    if several:
        t["note"] = "In average innings: the runs above expected of each competition, divided by what an average innings is worth there, added up. The list goes by it."
    return dict(rae=bars, rae_table=t)


# --------------------------------------------------------------------------- fair averages (the current 39, 40)
def _fair(career, ids, several=False) -> dict:
    out: dict = {}
    # (several competitions: against the usual in the same ones, 100% = the usual; one: runs a wicket there)
    show = (lambda v: pct(v)) if several else (lambda v: fmt(v, 1))
    for side, made, title in (("bat", TG.adjusted_averages, "v attacks faced"), ("bowl", TG.adjusted_bowling, "v batting faced")):
        d = made(career, ids)
        if d.empty:
            out[f"{side}_none"] = "Not enough innings yet."
            continue
        x = d.head(25)
        parts = ([dict(runs=int(r.runs), outs=int(r.outs), inns=int(r.innings)) for r in x.itertuples()] if side == "bat" else
                 [dict(bruns=int(r.runs), wkts=int(r.wickets), binns=int(r.innings)) for r in x.itertuples()])
        out[side] = table(["Player", "Inns", "Avg", title, "Settled", ""],
                          [[r.player, int(r.innings), fmt(r.average, 2), show(r.adjusted), show(r.settled),
                            "✅ reliable" if r.tag == "reliable" else "⏳ still settling"] for r in x.itertuples()], num=[1, 2, 3, 4], parts=parts)
    out["note"] = ("v attacks faced: runs against an attack that gives away fewer runs per wicket than average count for more "
                   "(and the other way round for bowlers). Settled: a few average innings are added to everyone, so a hot "
                   "start over a handful of games is pulled towards the competition's average until there are enough "
                   "dismissals to trust it. Sorted by the settled figure."
                   + (" Several formats together: Avg is the plain one of them all; the two fair ones are against the usual average in the same formats (100% is the usual: 150% is half as many "
                      "runs again for a batter, 80% a fifth cheaper for a bowler), so a Test average is never compared with a T20 one." if several else ""))
    return out


# --------------------------------------------------------------------------- what wins games (the current 42)
def _what_wins(career, ids, where, several=False) -> dict:
    ww = TG.what_wins(career, ids)
    if ww.empty:
        return dict(wins_none="No finished games yet.")
    top, low = ww.iloc[0], ww.iloc[-1]
    return dict(wins=dict(rows=[dict(label=r.measure, value=round(float(r.won_pct), 1), text=f"{r.won_pct:.0f}%",
                                     note=_n(int(r.games), "game")) for r in ww.itertuples()],
                          reference=50, **SG.lines(
                              f"The share of games in {where} won by the side that did more of each thing (games level on "
                              "it left out); the dashed line at 50% is a coin toss.",
                              f"{top.measure}: the side with it won {top.won_pct:.0f}% of {_n(int(top.games), 'game')} "
                              f"('{low.measure.lower()}' won only {low.won_pct:.0f}%)",
                              f"Shows what to aim for{' in all of them' if several else ' in this competition'}: the longer the bar, the more that thing decides "
                              "games." + (f" Big stands, by each format's own bar: {TG.bars_said(career, ids, 'stand')}." if several else ""), best_label="Decides most")))


# --------------------------------------------------------------------------- luck: wins against expected (the current 43)
def _luck(career, ids, where, several=False) -> dict:
    ew = TG.expected_wins(career, ids)
    if ew.empty:
        return dict(luck_none="No games with a result yet.")
    hi, lo = ew.iloc[0], ew.iloc[-1]
    all_none = round(float(hi.luck), 1) <= 0          # (nobody is above: "Most wins above expected: India won 0 of 1 … 0 wins", 30 December)
    return dict(luck=dict(rows=[dict(label=r.team, value=round(float(r.luck), 2), text=signed_num(r.luck, 1),
                                     note=f"won {r.won} of {r.decided}, expected {r.expected:.1f}") for r in ew.itertuples()],
                          **SG.lines(f"Each team's wins in {where} against the wins its runs scored and given away point to "
                                     "(blue more than expected, red fewer).",
                                     "nobody so far: every team has won about what its runs deserved" if all_none else f"{hi.team} won {hi.won} of {hi.decided} ({pct(hi.win_pct)}) when their runs pointed to "
                                     f"{hi.expected:.1f} ({hi.expected_pct:.0f}%): {signed_num(hi.luck, 1)} wins. {lo.team}: {signed_num(lo.luck, 1)} "
                                     f"({lo.expected_pct:.0f}% expected, {pct(lo.win_pct)} actual)",
                                     "Separates luck from quality. Expected wins come from the share of runs a team scores (per "
                                     f"wicket in multi-day cricket), fitted to {'each competition apart and added up' if several else 'these games'}. Above zero: they win the close ones; "
                                     "below: unlucky, or they lose the tight ones, so their results should improve.",
                                     best_label="Most wins above expected")))


# --------------------------------------------------------------------------- match-winners (the current 44, 45 + chart)
def _winners(career, ids, where, here, team, mine, several=False) -> dict:
    out: dict = {}
    mw = TG.match_winners(career, ids)
    if mw.empty:
        out["table_none"] = "No wins yet."
    else:
        x = mw.head(15)
        out["table"] = table(["Player", "Team", "Wins", "Share of team's wins"],
                             [[r.player, r.team, int(r.match_winning), pct(r.share)] for r in x.itertuples()],
                             num=[2, 3], hi=[r.team in set(mine) for r in x.itertuples()])
        out["table"]["note"] = f"Contribution: {PT.rule('several' if several else kind_of(here))}."
    dp = TG.dependence(career, ids)
    if dp.empty:
        out["leans_none"] = "Not enough games yet."
    else:
        out["leans"] = table(["Team", "Player", "Mat", "Fired", "When fires", "When not", "Gap"],
                             [[r.team, r.player, int(r.games), int(r.fired), pct(r.pct_fired), pct(r.pct_not), signed_num(r.gap)] for r in dp.itertuples()],
                             num=[2, 3, 4, 5, 6], hi=[r.team in set(mine) for r in dp.itertuples()])
        out["leans_head"] = ("Win % when their key player fires (a big score or a haul by each format's own bar) v when not" if several else
                             f"Win % when their key player fires ({dp.attrs.get('big', 50)}+ or {dp.attrs.get('haul', 3)}+ "
                             "wickets) v when not")
        sure = (f"Picked by the surest gap ({PL.LEAN_DAYS} games at the side's usual are added to each side of it), from at least {PL.LEAN_DAYS} games each way "
                "where somebody has them; the surest first.")
        out["leans"]["note"] = ((f"A big score: {TG.bars_said(career, ids, 'big')}. A haul: {TG.bars_said(career, ids, 'haul')} in an innings. "
                                 "When not: the rest of their games, in the same mix of formats. ") if several else "") + sure
    # the match-winners chart (answer 14): the team picked, yours when you play here, else the side with the most wins
    teams = sorted(set(here.home) | set(here.away))
    if teams:
        wins = here.winner.value_counts()
        if team not in teams:
            team = next((t for t in mine if t in set(teams)), None) or sorted(teams, key=lambda t: (-int(wins.get(t, 0)), t))[0]
        w = SG.match_winners(SG.results(career, team, here.match_id), team)
        out.update(teams=teams, team=team, winners=dict(w, team=team, yours=team in set(mine)))
    return out


# --------------------------------------------------------------------------- style maps (the current 46)
STYLES_BAT = ["Scores lots, scores fast", "Fast but out often", "Scores lots, steadily", "Slow and out often"]
STYLES_BOWL = ["Costly and few wickets", "Tight but few wickets", "Wicket-taker but costly", "Wicket-taker and tight"]


def _styles_together(career, ids, where) -> dict:
    """The style maps of several competitions: every figure against the usual in the same ones, 100 = the usual."""
    from types import SimpleNamespace as NS
    bat, bowl, _ = TG.styles(career, ids, least=STYLE_MINS)
    said = {"t20": f"{STYLE_MINS['t20']} in T20s", "one": f"{STYLE_MINS['one']} in one-day games", "multi": f"{STYLE_MINS['multi']} in multi-day games"}
    here = set(TG.kinds(career, ids).values())
    out: dict = dict(least=None, least_said=", ".join(v for k, v in said.items() if k in here) + " (or a part of each)")
    b = PL.batting_styles(bat, NS(average=100.0, strike_rate=100.0)).sort_values("above", ascending=False, kind="stable")
    if len(b) < 3:
        out["bat_none"] = "Not enough batters yet."
    else:
        best = b[b["style"] == STYLES_BAT[0]]
        out["bat"] = dict(points=[dict(player=r.player, team=r.teams, x=round(float(r.average), 1), y=round(float(r.strike_rate), 1), style=r.style) for r in b.itertuples()],
                          x_label="Average, % of the usual", y_label="Strike rate, % of the usual", x_ref=100, y_ref=100, x_low=False, y_low=False, corners=STYLES_BAT,
                          **SG.lines(f"Every regular batter in {where}, by average and strike rate against the usual in the same competitions; the four kinds meet at the usual (100%).",
                                     f"{len(best) / len(b) * 100:.0f}% of the {counted(len(b), 'batter')} score lots and fast (top right): above the usual on both"
                                     + (f", {best.iloc[0].player} the most runs added of them" if len(best) else ""),
                                     "Tells you how each batter scores, whatever formats they play: fast or steady, reliable or not.", best_label="Best corner"))
    w = PL.bowling_styles(bowl, NS(economy=100.0, bowl_strike_rate=100.0)).sort_values("above", ascending=False, kind="stable")
    if len(w) < 3:
        out["bowl_none"] = "Not enough bowlers yet."
    else:
        best = w[w["style"] == STYLES_BOWL[3]]
        out["bowl"] = dict(points=[dict(player=r.player, team=r.teams, x=round(float(r.economy), 1), y=round(float(r.strike_rate), 1), style=r.style) for r in w.itertuples()],
                           x_label="Economy, % of the usual", y_label="Balls per wicket, % of the usual", x_ref=100, y_ref=100, x_low=True, y_low=True, corners=STYLES_BOWL,
                           **SG.lines(f"Every regular bowler in {where}, by economy and balls per wicket against the usual in the same competitions; the four kinds meet at the usual (100%), the best at the top right.",
                                      f"{len(best) / len(w) * 100:.0f}% of the {counted(len(w), 'bowler')} take wickets and keep it tight (top right): under the usual on both"
                                      + (f", {best.iloc[0].player} the most runs saved of them" if len(best) else ""),
                                      "Tells you who takes wickets and who keeps it tight, whatever formats they play.", best_label="Best corner"))
    out["note"] = "The four kinds meet at the usual batter and bowler of the same competitions."
    return out


def _styles(career, scope, where) -> dict:
    bat, bowl, _, base = player_tables(career, scope)
    bat, bowl = WF.only(career, scope.sections, "bat", bat), WF.only(career, scope.sections, "bowl", bowl)
    least = STYLE_MINS[base.kind]
    out: dict = dict(least=least)
    b = PL.batting_styles(bat[bat.balls >= least], base)
    if len(b) < 3:
        out["bat_none"] = "Not enough batters yet."
    else:
        share = (b["style"] == "Scores lots, scores fast").mean() * 100
        best = b[b["style"] == "Scores lots, scores fast"].sort_values("runs_above_average", ascending=False, kind="stable")
        out["bat"] = dict(points=[dict(player=r.player, team=r.teams, x=round(float(r.average), 2), y=round(float(r.strike_rate), 2),
                                       style=r.style) for r in b.itertuples()],
                          x_label="Average", y_label="Strike rate", x_ref=round(float(base.average), 2),
                          y_ref=round(float(base.strike_rate), 2), x_low=False, y_low=False,
                          corners=STYLES_BAT,
                          **SG.lines(f"Every batter in {where} with {least}+ balls faced, by average and strike rate; the four "
                                     "kinds meet at the average batter here.",
                                     (f"{share:.0f}% of the {counted(len(b), 'batter')} score lots and fast (top right): "
                                      f"above {base.average:.1f} and {base.strike_rate:.1f} at once"
                                      + (f", {best.iloc[0].player} the most runs added of them" if len(best) else "")),
                                     "Tells you how each batter scores: fast or steady, reliable or not. Use it to pick a "
                                     "finisher (high strike rate) or an anchor (high average).", best_label="Best corner"))
    w = PL.bowling_styles(bowl[bowl.balls >= least], base)
    if len(w) < 3:
        out["bowl_none"] = "Not enough bowlers yet."
    else:
        share = (w["style"] == "Wicket-taker and tight").mean() * 100
        best = w[w["style"] == "Wicket-taker and tight"].sort_values("runs_saved", ascending=False, kind="stable")
        out["bowl"] = dict(points=[dict(player=r.player, team=r.teams, x=round(float(r.economy), 2), y=round(float(r.strike_rate), 2),
                                        style=r.style) for r in w.itertuples()],
                           x_label="Economy (runs per over)", y_label="Strike rate (balls per wicket)",
                           x_ref=round(float(base.economy), 2), y_ref=round(float(base.bowl_strike_rate), 2), x_low=True, y_low=True,
                           corners=STYLES_BOWL,
                           **SG.lines(f"Every bowler in {where} with {least}+ balls bowled, by economy and strike rate; the "
                                      "four kinds meet at the average bowler here, the best at the top right.",
                                      (f"{share:.0f}% of the {counted(len(w), 'bowler')} take wickets and keep it tight (top right): "
                                       f"cheaper than {base.economy:.2f} an over and a wicket quicker than every "
                                       f"{counted(base.bowl_strike_rate, 'ball')}"
                                       + (f", {best.iloc[0].player} the most runs saved of them" if len(best) else "")),
                                      "Tells you who takes wickets and who keeps it tight, so you know who to bowl when you "
                                      "need a wicket and who when you need to stop the runs.", best_label="Best corner"))
    out["note"] = "The four kinds meet at the competition's average batter and bowler."
    return out


# --------------------------------------------------------------------------- boom or bust (the current 47)
def _boom(career, ids, where, several=False) -> dict:
    bb = TG.boom_or_bust(career, ids)
    if bb.empty:
        return dict(boom_none="Not enough innings yet.")
    big = bb.attrs["big"]
    lo, bg = float(bb.attrs["low_median"]), float(bb.attrs["big_median"])
    share_b = (bb.label == "Boom or bust").mean() * 100
    share_r = (bb.label == "Reliable and big").mean() * 100
    for_ = ("Shows how dependable each batter is, not just how good: a boom-or-bust player can win you a game "
            "but needs a steady one alongside.")
    if several:
        says = SG.lines(f"Every batter in {where} with 8+ innings, by how often they fail (out for under 10) and how often they go big, each against the middle batter of the same competitions "
                        "(the dashed lines: the same as that batter).",
                        f"{share_r:.0f}% of {counted(len(bb), 'batter')} are reliable and make big scores (top left), {share_b:.0f}% boom or bust (top right)", for_, best_label="Who's where")
    else:
        says = SG.lines(f"Every batter in {where} with 8+ innings, by how often they fail (out for under 10) and how often they go "
                        f"big ({big}+); the dashed lines are the middle batter on each.",
                        f"{share_r:.0f}% of {counted(len(bb), 'batter')} are reliable and make big scores (top left), {share_b:.0f}% "
                        f"boom or bust (top right); the middle batter is out for under 10 in {lo:.0f}% of innings and "
                        f"makes {big}+ in {bg:.0f}%", for_, best_label="Who's where")
    x, y = ("low", "big_") if several else ("low_pct", "big_pct")
    chart = dict(points=[dict(player=r.player, team=r.team, x=round(float(getattr(r, x)), 2), y=round(float(getattr(r, y)), 2), style=r.label)
                         for r in bb.itertuples()],
                 x_label="Points more (or fewer) of their innings out for under 10 than the usual" if several else "% of innings out for under 10",
                 y_label="Points more (or fewer) of them big scores" if several else f"% of innings {big}+", x_ref=round(lo, 2), y_ref=round(bg, 2),
                 x_low=True, y_low=False, corners=["Boom or bust", "Reliable and big", "Struggling", "Steady, rarely big"], **says)
    rows = [[r.player, int(r.innings), f"{r.mean:.1f}", f"{r.low_pct:.0f}%", *([signed_num(r.low)] if several else []), f"{r.big_pct:.0f}%", *([signed_num(r.big_)] if several else []), f"{r.spread:.2f}", r.label]
            for r in bb.head(25).itertuples()]
    if several:
        t = table(["Player", "Inns", "Runs per inns", "Under 10", "Under 10 v usual", "Big scores", "Big v usual", "Spread", "Type"], rows, num=[1, 2, 3, 4, 5, 6, 7])
        t["note"] = (f"Big scores, by each format's own bar: {TG.bars_said(career, ids, 'boom')}. v usual: how many points more or fewer of their innings than the middle batter's "
                     "in the same competitions. Spread: how much the scores bounce around compared with the player's own average in each (higher = less predictable).")
    else:
        t = table(["Player", "Inns", "Runs per inns", "Under 10", f"{big}+", "Spread", "Type"], rows, num=[1, 2, 3, 4, 5])
        t["note"] = ("Spread: how much the scores bounce around compared with the player's own average (higher = less "
                     "predictable). The lines are the middle player on each.")
    return dict(boom=chart, boom_table=t)


# --------------------------------------------------------------------------- is the form real? (the current 48)
def _form(career, ids, mine, several=False) -> dict:
    fr = TG.form_is_real(career, ids)
    if fr.empty:
        return dict(form_none="Players need 12+ innings here for this.")
    x = fr.head(25)
    t = table(["Player", "Team", "Inns", "Last 8 (runs per inns)", "Before", "Strength", "Verdict"],
              [[r.player, r.team, int(r.innings), f"{r.recent:.1f}", f"{r.before:.1f}", signed_num(r.z, 1), r.verdict]
               for r in x.itertuples()], num=[2, 3, 4, 5], hi=[r.team in mine for r in x.itertuples()])
    t["note"] = ("Strength: how far the recent run is from normal, allowing for how much this player's scores usually vary and for "
                 "how few the innings before it are. 2 or more = real (it would happen by luck about 1 time in 20); 1 to 2 = maybe; under 1 = probably just luck."
                 + (" Several formats together: Before is their own earlier average in the same formats as the last 8, in the same mix." if several else ""))
    return dict(form=t)


# --------------------------------------------------------------------------- bat or bowl first? (the current 50)
def _bat_or_bowl(career, ids, where, mine, ticked) -> dict:
    several = len(ticked) > 1
    bft, avg = TP.bat_first_table(career, ids)
    multi = avg["multi"]
    second = "batting second" if multi or several else "chasing"
    a, b = avg["first"], avg["second"]
    if not a["decided"]:
        return dict(toss_none="No finished games yet.")
    # more than luck: two standard errors of so many games is a clear edge, 1.3 a slight one (a fair coin's 30 games were "a clear edge" one time in three)
    edge = lambda diff, n: "a clear edge" if n and abs(diff) >= 100 / n ** 0.5 else "a slight edge" if n and abs(diff) >= 65 / n ** 0.5 else "no real edge either way"   # noqa: E731
    advice = lambda diff, n, word: "Either" if edge(diff, n).startswith("no") else "Bat first" if diff > 0 else word   # noqa: E731
    if several:
        won, lost = a["won"], b["won"]                     # (every game with a winner counts once, whatever its format)
        share = won / (won + lost) * 100 if won + lost else 50.0
        diff, n = share - 50, won + lost
        sure = edge(diff, n)
        line = (f"The side batting first won {num(won)} of the {counted(n, 'game')} with a winner in {where} ({share:.0f}%)"
                + (f", and {counted(a['drawn'], 'game')} {'was' if a['drawn'] == 1 else 'were'} drawn" if a["drawn"] else "") + f": {sure}.")
        verdict = "Either: no real edge" if sure.startswith("no") else "Bat first" if diff > 0 else "Bowl first"
    else:
        diff = (a["win_pct"] or 0) - 50 if not multi else (a["win_pct"] or 0) - (b["win_pct"] or 0)
        sure = edge(diff, a["decided"])
        verdict = "Either: no real edge" if sure.startswith("no") else "Bat first" if diff > 0 else f"Bowl first ({second})"
        line = (f"The side batting first won {pct(a['win_pct'])} of {num(a['decided'])} decided games in {where}"
                + (f" (W–D–L {a['won']}–{a['drawn']}–{a['lost']}); batting second {pct(b['win_pct'])}" if multi else "") + f": {sure}.")
    out = dict(toss=dict(verdict=verdict, line=line))
    if several:
        rows = []
        for sec, own in TG.apart(career, ids):
            _, x = TP.bat_first_table(career, own)
            f, s = x["first"], x["second"]
            if f["decided"]:
                d = (f["win_pct"] or 0) - 50 if not x["multi"] else (f["win_pct"] or 0) - (s["win_pct"] or 0)
                rows.append([sec, pct(f["win_pct"]), pct(s["win_pct"]), pct(f["drawn"] / f["decided"] * 100) if x["multi"] else "–", num(f["decided"]), advice(d, f["decided"], "Bowl first")])
        out["comps_table"] = table(["Competition", "Batting first won", "Batting second won", "Drawn", "Mat", "Advice"], rows, num=[1, 2, 3, 4])
        out["comps_table"]["note"] = "Each competition on its own: this is what to go by at the toss, as what's true of Tests needn't be of T20s."
    rows = []
    for r in bft.sort_values("team", kind="stable").itertuples():
        if not (r.bf_decided and r.ch_decided):
            continue
        d = (r.bf_win_pct or 0) - (r.ch_win_pct or 0)
        rows.append([r.team, f"{pct(r.bf_win_pct)} ({r.bf_decided})", f"{pct(r.ch_win_pct)} ({r.ch_decided})",
                     "Bat first" if d >= 10 else "Bowl first" if d <= -10 else "Either"])
    if rows:
        t = table(["Team", "Batting first", "Batting second" if multi or several else "Chasing", "Advice"], rows, num=[1, 2],
                  hi=[r[0] in set(mine) for r in rows])
        t["note"] = "Their own win % each way (decided games in brackets). Advice needs a 10-point gap; with few games it is only a hint."
        out["teams_table"] = t
    return out

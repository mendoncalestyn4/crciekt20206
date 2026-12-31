"""Opponent preview → Match plan (the owner's order of 15 December): the first tab of the preview. In order: their
form and the predicted result; the toss; the score to make batting first and what to keep them to bowling first; their
key batters to get early and their weakest (top 6); their usual totals; the average where the match is; their best and
weakest bowlers and lower order; your players who must prove themselves; head to head; ideas for the match; the series;
a suggested XI; records within reach. Each part on its own (one that fails is named, the rest still show), worked out
by ccstats.matchplan from the matches picked (one format)."""

from __future__ import annotations

import numpy as np

from ccstats import knocking as KN
from ccstats import matchplan as MP
from ccstats import preview as PV
from ccstats import realluck as RL
from ccstats import whatfor as WF
from ccstats import worth as WO
from ccstats.stats import counted, often, on_usual, ordinal, poss

from . import oppolook as OPL
from . import round9 as R9
from . import styleguide as SG
from .cache import aim_fits, kept
from .teampage import _n, fmt, table
from ccstats.bygroup import of_match

WHERE = {"home": "Home", "away": "Away", "neutral": "Neutral"}


def _ground(v: str, me: str, opp: str) -> str:
    """Where the match is, said plainly: a nation's country, a club's own ground."""
    from ccstats.fixtures import NATIONS
    if v == "neutral":
        return "on neutral grounds"
    t = me if v == "home" else opp
    return f"in {t}" if t in NATIONS else f"at {poss(t)} ground"


def _own(v: str) -> str:
    """A side's own games of a kind, wherever they were: what its record at home, or away, is counted over. ("West Indies in England: won 10 of 29" was their record in
    every country but their own: 25 December. A place is named only for games played there, `_ground`.)"""
    return {"home": "at home", "away": "away from home"}.get(v, "on neutral grounds")


def _total(x) -> str:
    """A side's usual total inside a sentence: "nothing" for a side all out for 0, the only innings there is."""
    return "nothing" if _r(x) == "0" else _r(x)


def _r(x) -> str:
    return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:,.0f}"


def _rec(r: dict) -> str:
    return f"won {r['won']} of {r['played']} ({r['pct']:.0f}%)" if r["played"] else "no games yet"


def met_line(me: str, opp: str, won: int, lost: int, drawn: int, played: int) -> str:
    """Two sides' record in a line: "South Africa 3 wins, Bangladesh 1 win, 1 drawn in 5 meetings.", "South Africa won the only meeting." (never "South Africa 1 win, Bangladesh 0 wins in 1 meeting": 30 December)."""
    if played == 1:
        return f"{me if won else opp} won the only meeting." if won or lost else "The only meeting was drawn." if drawn else "The only meeting had no winner."
    if not (won or lost):
        return f"No winner yet in {_n(played, 'meeting')}" + (f", {drawn} drawn" if drawn else "") + "."
    said = [f"{t} {_n(k, 'win') if k else 'no win'}" for t, k in ((me, won), (opp, lost))]
    other = played - won - lost - drawn
    return ", ".join(said + [f"{drawn} drawn"] * bool(drawn) + [f"{other} without a winner"] * bool(other)) + f" in {_n(played, 'meeting')}."


def match_plan(career, ids, me, opp, where_note, mu, cur) -> dict:
    """The tab. The parts first made for the top of the page (form, predicted result, the score to aim for in full,
    game plan, records within reach) are shown in their places in this tab from there, worked out once."""
    from .previewpage import _parts
    out, part = _parts()
    ids = list(ids)
    one = career.matches[career.matches.match_id.isin(set(ids))].section.nunique() == 1
    mixed = "Pick one format for the match plan: formats are never mixed."
    kind = MP.kind_of(career, ids)
    multi = kind == "multi"
    second = "batting second" if multi else "chasing"
    out["kind"] = kind

    def side_of(team):
        return kept(career, ("mp_keys", tuple(ids), team), lambda: MP.key_players(career, ids, team))

    # ---- 2. the toss
    def toss():
        if not one:
            return dict(none=mixed)
        if not me:
            return dict(none="Pick your team above for the toss call.")
        t = MP.toss(career, ids, me, opp)
        res = {}
        for v, x in t.items():
            call = "Too early to say" if x["early"] else {"bat": "Bat first", "bowl": "Bowl first", "either": "Either: no clear edge"}[x["call"]]
            both = lambda r: (f"batting first {_rec(r['first'])}, {second} {_rec(r['second'])}." if r["first"]["played"] or r["second"]["played"] else "no games yet.")   # noqa: E731
            # (nobody has played there: said once, not three times over: 30 December)
            lines = ([f"{me} {_own(v)}: {both(x['mine'])}", f"{opp} {_own(MP.FLIP[v])}: {both(x['theirs'])}"]
                     if any(x[w][k]["played"] for w in ("mine", "theirs") for k in ("first", "second")) or x["ground"]["played"] else [])
            lines = [*lines, (f"Every side {_ground(v, me, opp)}: batting first won {x['ground']['first_won']} of {x['ground']['played']} "
                      f"({x['ground']['pct']:.0f}%)" + (f", {second} won {x['ground']['second_won']} of {x['ground']['played']} ({x['ground']['second_won'] / x['ground']['played'] * 100:.0f}%)" if multi else "") + "."
                      if x["ground"]["played"] else f"No games {_ground(v, me, opp)} yet.")]
            res[WHERE[v]] = dict(call=call, kind=x["call"], lean=x["lean"], lines=lines,
                                 few=x["games"] < 10)
        return dict(venues=res, note=(
            f"Each record is settled (5 games' worth of the usual added) so a few games can't decide it{'; draws are left out, as neither way won them' if multi else ''}. "
            f"The call leans on three things: your record batting first against {second} at this kind of ground (at home, away or neutral, "
            f"against everybody), theirs (your home is an away game for them, and batting first means they bat second), and how often batting first wins there. Bat or bowl first once "
            f"the lean is {MP.CALL_EDGE:.0f} points or more; otherwise either."))
    part("toss", toss)

    # ---- 3. the score to make, and what to keep them to
    def scores():
        if not one:
            return dict(none=mixed)
        if not me:
            return dict(none="Pick your team above for the scores to aim for.")
        res = {}
        if multi:
            s = MP.scores_multi(career, ids, me, opp)
            for v, x in s.items():
                g = _ground(v, me, opp)
                bat = (f"Sides batting first {g} who won made {_r(x['won_with'])} in their first innings (the middle one of "
                       f"{_n(x['won_n'], 'game')})." if x["won_n"] else f"No side batting first has won {g} yet.")
                bowl = (f"Keep them under {_r(x['lost_with'])}: the first innings sides batting first {g} lost or drew with "
                        f"(the middle one of {_n(x['lost_n'], 'game')})." if x["lost_n"] else
                        f"No side batting first has lost or drawn {g} yet.")
                avgs = (f"Usual 1st innings {g}: {_r(x['first'])}; 2nd innings: {_r(x['second'])}."
                        if x["first"] is not None else "")
                res[WHERE[v]] = dict(bat=bat, bowl=bowl, also=avgs, games=x["games"])
            return dict(venues=res, kind="multi")
        m = career.matches[career.matches.match_id.isin(set(ids))]
        section = m.section.iloc[0]
        from ccstats import aim as AIM
        fit = aim_fits(career)(AIM.LENGTH.get(m.format.mode().iloc[0], "t20"))
        s = MP.scores_limited(fit, section, me, opp)
        if not s:
            return dict(none="Too few finished games here yet to say what a total is worth.")
        for v, x in s.items():
            res[WHERE[v]] = dict(bat=f"Batting first, make {AIM.to_make(x['even'], x['seventy'])}.",
                                 bowl=f"Bowling first, keep them {AIM.to_keep(x['keep_even'], x['keep_seventy'], 'a 70% chance of chasing it')}.",
                                 also="", games=x["games"])
        return dict(venues=res, kind="limited", note=(
            "From every finished game here where a side batted first (the score to aim for, below): how the chance of "
            f"winning rises with the total, then how well {me} bowl and {opp} bat, and the other way round for keeping them "
            "to a total."))
    part("scores", scores)

    # ---- what a first-innings lead is worth here (round 8, idea 12): multi-day cricket only
    def lead_worth():
        if not multi or not one:
            return None
        from ccstats import bigpicture as BP
        t = kept(career, ("lead_table", tuple(ids)), lambda: BP.lead_table(career, ids))
        if not t["rows"]:
            return None
        bits = [f"{r['band']} ahead won {r['won']:.0f}%" for r in t["rows"]]
        return (f"What a first-innings lead has been worth {'in every multi-day game' if t['pooled'] else 'here'}: "
                + "; ".join(bits) + f" ({counted(t['games'], 'game')}).")
    part("lead_worth", lead_worth)

    # ---- 4. their key batters to get early and their weakest (top 6, the players they pick now)
    def bat_rows(d):
        cols = ["Player", "Usually", "Inns", "Runs", "Avg"] + ([] if multi else ["SR"]) + ["Last 5", "Usually out"]
        rows = [[r.player, f"No. {r.pos:.0f}", int(r.innings), int(r.runs), fmt(r.average, 1)] + ([] if multi else [fmt(r.sr, 1)])
                + [r.last, f"{r.how} ({r.how_pct:.0f}%)" if r.how else "–"] for r in d.itertuples()]
        # (each average and strike rate with its sum on hover, as everywhere on the site)
        return table(cols, rows, num={2, 3, 4} | (set() if multi else {5}),
                     parts=[dict(runs=int(r.runs), outs=int(r.outs), bf=int(r.balls), inns=int(r.innings)) for r in d.itertuples()])

    def key_batters():
        if not one:
            return dict(none=mixed)
        k = side_of(opp)
        if k["top"].empty:
            return dict(none=f"None of {poss(opp)} top 6 now has {MP.MIN_INNS} innings here yet.")
        return dict(key=bat_rows(k["key"]), weak=bat_rows(k["weak"]) if len(k["weak"]) else None,
                    note=(f"{poss(opp)} top 6 as they pick it now (their last series here, or their last 5 games), each "
                          "judged against the average batter at the positions they bat"
                          + (" on average" if multi else " on average × strike rate") +
                          f", settled ({MP.SETTLE_INNS} innings of the usual added). Key: the better half; weakest: those "
                          "below the usual. Usually out: how most of their dismissals came."))
    part("key_batters", key_batters)
    parts_ = OPL.parts_in(career, ids)
    part("three", lambda: OPL.three(career, parts_, opp, me or ""))         # 66H and 66I: the owner's picks of 30 December
    part("made", lambda: OPL.made(career, parts_, opp))

    # ---- 5. their usual totals
    def their_totals():
        if not one:
            return dict(none=mixed)
        t = MP.their_totals(career, ids, me or "", opp)
        res = {}
        for v in ("home", "away", "neutral", "all"):
            x = t[v]
            where = "everywhere" if v == "all" else _own(MP.FLIP[v]) if me else ""
            lines = []
            if multi:
                if x["bat_first_n"] or x["second_n"]:
                    lines.append("Their 1st innings: " + ", ".join(f"{_total(x[k])} batting {w} ({_n(x[n], 'game')})" for k, w, n in (("bat_first", "first", "bat_first_n"), ("second", "second", "second_n")) if x[n]) + ".")
                if x["keep_to_n"]:
                    lines.append(f"Sides batting first against them make {_total(x['keep_to'])} ({_n(x['keep_to_n'], 'game')}).")
            else:
                lines.append(f"Batting first they make {_total(x['bat_first'])} ({_n(x['bat_first_n'], 'game')})."
                             if x["bat_first_n"] else "They haven't batted first here yet.")
                lines.append(f"Bowling first they keep sides to {_total(x['keep_to'])} ({_n(x['keep_to_n'], 'game')})."
                             if x["keep_to_n"] else "They haven't bowled first here yet.")
            res["All" if v == "all" else WHERE[v]] = dict(where=where, lines=lines, games=x["games"])
        return dict(venues=res, note="Average totals in the 1st innings of the match (rain-hit games left out); venues "
                                     "from your side, so your home is their away.")
    part("their_totals", their_totals)

    # ---- 6. the average where the match is
    def venue_avg():
        if not one:
            return dict(none=mixed)
        t = MP.venue_average(career, ids, me or opp, opp)
        res = {}
        for v, x in t.items():
            g = _ground(v, me or opp, opp)
            if not x["games"]:
                res[WHERE[v]] = dict(line=f"No finished games {g} yet.", games=0)
                continue
            a, b = ("1st innings", "2nd innings") if multi else ("batting first", "chasing")
            res[WHERE[v]] = dict(line=f"Every side {g}: {a} {_r(x['inns1'])}, {b} {_r(x['inns2'])} ({_n(x['games'], 'game')}).",
                                 games=x["games"])
        return dict(venues=res, note="The scorecards don't name the ground, so the venue is its host: games in your country "
                                     "(or at your ground) for home, theirs for away, every neutral game for neutral; any two sides.")
    part("venue_avg", venue_avg)

    # ---- 7. their best and weakest bowlers, and the rest of their batting
    def bowl_rows(d):
        cols = ["Player", "Spells", "Wkts", "Avg", "Econ"] + (["SR"] if multi else []) + ["New ball", "Last 5"]
        rows = [[r.player, int(r.spells), int(r.wickets), fmt(r.average, 1), fmt(r.economy, 2)] + ([fmt(r.strike_rate, 1)] if multi else [])
                + [f"{r.new_ball:.0f}%", r.last] for r in d.itertuples()]
        return table(cols, rows, num={1, 2, 3, 4} | ({5} if multi else set()),
                     parts=[dict(bruns=int(r.runs), bballs=int(r.balls), wkts=int(r.wickets), binns=int(r.spells)) for r in d.itertuples()])

    def best_worst():
        if not one:
            return dict(none=mixed)
        k = side_of(opp)
        if k["bowlers"].empty and k["rest"].empty:
            return dict(none=f"{poss(opp)} players now haven't enough games here yet.")
        job = WF.jobs(career, set(career.matches[career.matches.match_id.isin(set(ids))].section))
        lower = k["rest"][(k["rest"].pos <= 8) & (k["rest"].player.map(job) != "bowl")] if len(k["rest"]) else k["rest"]     # (bowlers are above, by their bowling)
        return dict(best_bowl=bowl_rows(k["best_bowl"]) if len(k["best_bowl"]) else None,
                    weak_bowl=bowl_rows(k["weak_bowl"]) if len(k["weak_bowl"]) else None,
                    rest=bat_rows(lower.head(4)) if len(lower) else None,
                    note=("Bowlers judged against every bowler here on "
                          + ({"t20": "economy", "one": "average × economy", "multi": "average × strike rate"}[kind])
                          + f", settled; from {MP.MIN_SPELLS} spells. New ball: the share of their spells they were one of "
                            "the first two on. Their lower order: the rest of the side they pick now who are in it to bat, no. 8 or higher, outside their top 6, best first."))
    part("best_worst", best_worst)

    # ---- 8. your players who must prove themselves
    def prove():
        if not one:
            return dict(none=mixed)
        if not me:
            return dict(none="Pick your team above to see this.")
        d = kept(career, ("mp_prove", tuple(ids), me), lambda: MP.must_prove(career, ids, me))
        if d.empty:
            return dict(none=f"Nobody in {poss(me)} side now had a poor last series here.", rows=None)
        return dict(none="", rows=table(["Player", "Why"], [[r.player, r.why] for r in d.itertuples()]),
                    note=f"Your side now, with a series mark under {MP.PROVE_MARK} (Seasons → Series marks) or their last 5 "
                         "innings or spells under half their usual.")
    part("prove", prove)

    # ---- 9. head to head, in short
    def h2h():
        if not me:
            return dict(none="Pick your team above for your history against them.")
        mt = PV.meetings(career, ids, me, opp)
        r = mt["record"]
        if not r["played"]:
            return dict(none=f"{me} and {opp} haven't met in {where_note} yet.")
        return dict(none="", line=met_line(me, opp, r["won"], r["lost"], r.get("drawn") or 0, r["played"]), last5=list(mt["last5"]))
    part("h2h_short", h2h)

    # ---- 10. ideas
    def ideas():
        if not one:
            return dict(none=mixed)
        groups = []
        ct = MP.collapses_and_tail(career, ids, opp)
        lines = []
        if ct["innings"]:
            lines.append(f"{opp} have collapsed (4 or more wickets for 30 or fewer) {often(ct['collapses'])} in "
                         f"{_n(ct['innings'], 'innings', 'innings')}.")
        if ct["tail"] is not None and ct["tail_all"]:
            d = ct["tail"] / ct["tail_all"] - 1
            said = ("longer than usual: keep attacking after the 7th wicket" if d >= 0.15 else
                    "shorter than usual: the 7th wicket opens the end" if d <= -0.15 else "about the usual")
            lines.append(f"Their tail adds {ct['tail']:.0f} after the 7th wicket when bowled out, against {ct['tail_all']:.0f} "
                         f"for every side ({said}; {_n(ct['tail_n'], 'innings', 'innings')}).")
        if lines:
            groups.append(dict(title="Collapses and their tail", lines=lines))
        k = side_of(opp)
        sc = MP.scorers(career, ids, opp, list(k["side"].player))
        lines = []
        if len(sc["fast"]):
            lines.append("Fast scorers: " + ", ".join(f"{r.player} (SR {r.sr:.0f}, usual {r.usual_sr:.0f})" for r in sc["fast"].head(4).itertuples())
                         + ". Attack them early, set fields to stop the boundaries.")
        if len(sc["anchors"]):
            lines.append("Anchors: " + ", ".join(f"{r.player} (avg {r.average:.1f}, SR {r.sr:.0f})" for r in sc["anchors"].head(4).itertuples())
                         + ". Dry up the runs: they hold the innings together.")
        if lines:
            groups.append(dict(title="Fast scorers and anchors", lines=lines))
        op = MP.openers(career, ids, opp)
        lines = []
        if op["stand"] is not None:
            lines.append(f"Their opening stand averages {op['stand']:.0f} (every side {op['stand_all']:.0f})"
                         + (f"; most often {op['pair']} ({_n(op['pair_n'], 'stand')}, " + (f"average {op['pair_avg']:.0f}" if op["pair_avg"] is not None else "never broken") + ")." if op["pair"] else "."))
        if op["new_ball"]:
            lines.append("Their new ball: " + ", ".join(
                f"{x['player']} ({_n(x['spells'], 'spell')}, {_n(x['wickets'], 'wicket')}"
                + (f", economy {x['economy']:.2f}" if x["economy"] is not None else "") + ")" for x in op["new_ball"]) + ".")
        if lines:
            groups.append(dict(title="Their openers, both ways", lines=lines))
        if me:
            # (round 9, B3: beside how often it was, how often it would usually have been, and whether it's more than luck)
            mm, every = PV.matchups(career, ids, me, opp, everywhere=True, current_only=True), tuple(career.matches.match_id)
            who = [(r.player, r.bowler, lead) for k, lead in (("their_bowlers", ""), ("our_bowlers", "Your ")) for r in mm[k].head(3).itertuples()]
            if who:
                batters = sorted({a for a, _, _ in who})
                groups.append(dict(title="Who gets whom out (every match they've met)",
                                   lines=[f"{lead}{b} has got {a} out {RL.duel_words(career, every, a, b, batters)}." for a, b, lead in who],
                                   lucks=R9.duel_marks(career, ids, [(a, b) for a, b, _ in who])))
            mine_side = list(MP.current_side(career, ids, me).player)
            ba = MP.bowl_at(career, ids, me, opp, list(k["top"].player), mine_side)
            if ba:
                duels = iter(R9.duel_marks(career, ids, [(x["batter"], x["bowler"]) for x in ba if x.get("got")]))
                groups.append(dict(title="Who to bowl at whom", lines=[f"{x['bowler']} at {x['batter']}: {x['why']}." for x in ba],
                                   lucks=[next(duels) if x.get("got") else None for x in ba]))
            groups.append(dict(title="Your own weak spots", lines=weak_spots(career, ids, me)))
            bp = MP.best_pairs(career, ids, me, mine_side)
            lines = [f"Opening: {x['pair']}, " + (f"average {x['average']:.0f}" if x["average"] is not None else f"{x['runs']:,} runs, never broken") + f" ({_n(x['stands'], 'stand')}, best {x['best']})."
                     for x in bp["opening"]]
            lines += [f"New ball: {x['pair']}, {x['wpi']:.1f} wickets an innings, economy {x['economy']:.2f} ({_n(x['innings'], 'innings', 'innings')})."
                      for x in bp["new_ball"]]
            if lines:
                groups.append(dict(title="Your best opening and new-ball pairs", lines=lines))
        return dict(groups=[g for g in groups if g["lines"]])
    part("ideas", ideas)

    # ---- 11. the series
    def series():
        if not me:
            return None
        s = MP.series_state(career, ids, me, opp)
        if not s:
            return None
        from ccstats import bigpicture as BP
        mom = (BP.momentum_line(career, ids, s["length"], s["mine"], s["theirs"], me) if s["live"] else "")
        return dict(live=s["live"], line=(f"{s['state']}, {_n(s['left'], 'game')} to play (game {s['played'] + 1} of {s['length']})."
                                          if s["live"] else f"Last series between them: {s['state']}."),
                    games=s["games"], momentum=mom)
    part("series", series)

    # ---- how your plans have gone (the owner, 18 December): your last games here, which calls worked and which
    #      failed, and what to change
    def plans_record():
        if not me or not one:
            return None
        return kept(career, ("mp_plans_record", tuple(ids), me),
                    lambda: MP.plans_record(career, ids, me, aim_fits(career)))
    part("plans_record", plans_record)

    # ---- last time v them (the owner's request of 18 December): who played best when you last met
    def last_time():
        if not me or not one:
            return None
        return kept(career, ("mp_last_time", tuple(ids), me, opp), lambda: PV.last_time(career, ids, me, opp))
    part("last_time", last_time)

    # ---- who has come in and who has gone since you last met (round 9, N11)
    def new_faces():
        if not me or not one:
            return None
        return kept(career, ("mp_new_faces", tuple(ids), me, opp), lambda: R9.new_faces(career, ids, me, opp))
    part("new_faces", new_faces)

    # ---- 12. a suggested XI
    part("suggested", lambda: suggested(career, ids, me, opp))
    return out


def suggested(career, ids, me: str, opp: str) -> dict:
    """The suggested XI as the page shows it, in batting order, with what each is worth to the side and your chance with it
    against the one with your last eleven (round 9: the XI lab's own numbers). Shown on the Match plan and beside your squad
    against them."""
    from ccstats import winprob as WP
    ids = list(ids)
    secs = career.matches[career.matches.match_id.isin(set(ids))].section.unique()
    if len(secs) != 1:
        return dict(none="Pick one format for a suggested XI: formats are never mixed.")
    if not me:
        return dict(none="Pick your team above for a suggested XI.")
    x = kept(career, ("suggested_xi", tuple(ids), me), lambda: MP.suggested_xi(career, ids, me))
    if x["none"]:
        return dict(none=x["none"])
    names, worth, chance = [r["player"] for r in x["xi"]], {}, {}
    for v in ("home", "away", "neutral"):
        a, b = (WP.predict(career, ids, me, opp, v, xi=e) for e in (names, None))
        if a.get("elevens"):
            worth = {r["player"]: r for r in a["elevens"]["mine"]["rows"]}
            chance[WHERE[v]] = dict(win=a["win"], last=b["win"], moved=a["win"] - b["win"])
    book = WO.book(career, secs[0])

    def value(p):
        w, r = worth.get(p), book["rows"].get(p)
        return R9.worth_said(KN.job_of(book["u"], r) if r is not None else "bat", w["bat"], w["bowl"]) if w else "–"
    rows = [[r["no"], r["player"], r["role"], r["bat"] or "–", r["bowl"] or "–"] + ([value(r["player"])] if worth else []) for r in x["xi"]]
    t = table(["No.", "Player", "Role", "Batting here", "Bowling here"] + (["Worth to the side"] if worth else []), rows, num={0})
    m = career.matches.set_index("match_id").loc[x["last"]]
    other = m.away if m.home == me else m.home
    swaps = [f"{b_} in for {a_}" for a_, b_ in x["changes"]]
    said = (f"{_n(len(swaps), 'change')} from your last eleven ({SG._day(m.date)}, v {other}): {SG.listed(swaps)}." if swaps else
            f"Your last eleven ({SG._day(m.date)}, v {other}) as it was: nobody else from your last series, or last 5 games, would make it stronger. Planner\u00a0→ Knocking on the door looks at everybody.")
    return dict(none="", table=t, chance=chance or None, section=secs[0], new_ball=[n["player"] for n in x["new_ball"]], openers=x["openers"], changes=said,
                note=(f"{poss(me)} last eleven here, with every change from the side as it is now (your last series, or last 5 games) that makes it stronger, "
                      "one after the other until none does: like for like, a keeper and enough bowlers kept, everybody judged on what to expect of them (as in the XI lab, where you can try "
                      "anyone). Then put in batting order: the two who open most, the rest by where they usually bat. New ball: the two of them who took it most."
                      + (" Worth to the side: in runs a match against a usual player in the same place, a batter by what they add, a bowler by what they save." if worth else "")))


def weak_spots(career, ids, me: str) -> list[str]:
    """The preview turned on your own team: your weakest stand, your most expensive regular bowler, your collapses
    and tail, your weakest batters in the top 6."""
    lines = []
    ws = PV.weak_spot(career, ids, me)
    ws = ws[ws.stands >= 3] if len(ws) else ws
    if len(ws):
        r = ws.sort_values("vs", kind="stable").iloc[0]
        if r.vs < 0:
            lines.append(f"Your {ordinal(int(r.wicket))} wicket stand averages {r.average:.0f}, against {r['all']:.0f} for every "
                         f"side here.")
    at = PV.attack_to_target(career, ids, me)
    if len(at):
        r = at.iloc[0]
        key = at.attrs["key"]
        v, v0 = r[key], at.attrs[key]
        if at.attrs["several"]:
            if np.isfinite(r.on_usual) and r.on_usual > 0:
                lines.append(f"{r.player} is your most expensive regular bowler: {'an average' if key == 'average' else 'an economy'} {on_usual(r.on_usual)} on the usual in the same formats.")
        elif np.isfinite(v) and v > v0:
            lines.append(f"{r.player} is your most expensive regular bowler: "
                         + (f"economy {v:.2f} against {v0:.2f}." if key == "economy" else f"average {v:.1f} against {v0:.1f}."))
    ct = MP.collapses_and_tail(career, ids, me)
    if ct["innings"] and ct["collapses"]:
        lines.append(f"You have collapsed (4 or more wickets for 30 or fewer) {often(ct['collapses'])} in "
                     f"{_n(ct['innings'], 'innings', 'innings')}.")
    if ct["tail"] is not None and ct["tail_all"] and ct["tail"] < ct["tail_all"]:
        lines.append(f"Your tail adds {ct['tail']:.0f} after the 7th wicket, against {ct['tail_all']:.0f} for every side.")
    k = MP.key_players(career, ids, me)
    for r in k["weak"].itertuples():
        lines.append(f"{r.player} (no. {r.pos:.0f}) is below the usual batter there: average {fmt(r.average, 1)}"
                     + ("" if MP.kind_of(career, ids) == "multi" else f", SR {fmt(r.sr, 1)}") + f"; last 5: {r.last}.")
    return lines or ["Nothing stands out: no part of your side is clearly below the usual here."]


def selection_messages(career, sched: list, team: str) -> list[dict]:
    """Selection alerts (15 December): before your next series (from your schedule, or the rest of a series under
    way), one Inbox message with the suggested XI against the one you picked last time (in and out), the openers and
    new-ball pair, your players who must prove themselves and their batters to get early."""
    import hashlib
    from ccstats import fixtures as FX
    from .previewpage import FMT_SECTION
    up = FX.upcoming(career, sched, (team,))
    if up is None or up.empty:
        return []
    nx = up.iloc[0]
    m = career.matches
    fmt_, opp = nx["format"], nx["opponent"]
    if fmt_ in FMT_SECTION and FMT_SECTION[fmt_] in set(m.section):
        section = FMT_SECTION[fmt_]
    else:
        x = m[(m.format == fmt_) & ((m.home == team) | (m.away == team))].sort_values("date", kind="stable")
        if x.empty:
            return []
        section = x.section.iloc[-1]
    here = m[m.section == section]
    ids = list(here.match_id)
    mine = here[(here.home == team) | (here.away == team)].sort_values(["date", "match_id"])
    if mine.empty:
        return []
    xi = MP.suggested_xi(career, ids, team)
    if not xi["xi"]:
        return []
    last = set(of_match(career, "batting", mine.match_id.iloc[-1], team=team).player)
    names = [x["player"] for x in xi["xi"]]
    ins, outs = [p for p in names if p not in last], sorted(last - set(names))
    series = str(nx["series"]).replace(FX.AUTO, "").strip() or f"{fmt_} v {opp}"
    bits = [f"Suggested XI: {', '.join(names)}."]
    if ins or outs:
        bits.append(f"Against your last XI: in {', '.join(ins) or 'nobody'}; out {', '.join(outs) or 'nobody'}.")
    ob = xi["openers"]
    nb = [x["player"] for x in xi["new_ball"]]
    if ob or nb:
        bits.append(f"Openers {' and '.join(ob) or '–'}; new ball {' and '.join(nb) or '–'}.")
    pr = MP.must_prove(career, ids, team)
    if len(pr):
        bits.append(f"Must prove themselves: {', '.join(pr.player)}.")
    slump = R9.slump_line(career, section, team, set(names) | last)       # round 9: what usually follows a slump
    if slump:
        bits.append(slump)
    if opp in set(here.home) | set(here.away):
        k = MP.key_players(career, ids, opp)
        if len(k["key"]):
            bits.append(f"{poss(opp)} batters to get early: {', '.join(k['key'].player)}.")
    bits.append("Opponent preview → Match plan has the whole plan.")
    when = str(mine.date.iloc[-1])[:10]
    title = f"Before {series}: your XI"
    return [dict(date=when, kind="selection", title=title, section=section, series=series, player="", match="",
                 body=" ".join(bits), team=team,
                 id=hashlib.sha1(f"{team}|{when}|selection|{title}".encode()).hexdigest()[:12])]

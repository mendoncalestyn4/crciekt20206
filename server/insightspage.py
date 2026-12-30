"""Insights (stage 3): questions about a whole competition, as the old site's page asks them (views/insights.py):
what total wins games, the chase calculator, how much home matters, how scoring changes from season to season, who has
suddenly got better and how each innings of a long match plays. New (your answers 7 and 14 of 13 November): the score
to aim for of your team (or any team) against every opponent, at home, away and on neutral grounds (in multi-day
cricket the first-innings totals that won, drew and lost), with that team's record batting first and chasing and
against stronger and weaker sides.

Every format together, one, or any ticked (the owner's rule of 23 December, "I want that logic everywhere in the site"): each
competition is set against its own usual (its usual total, its usual innings), then added up, so a T20's total never
stands beside a Test's (ccstats/together.py, togetherwhole.py). Only what plans one match stays one competition at a time: the
score to aim for, the chase calculator and the captain's handbook. The sums are in the engine (ccstats/insights.py, teamplay.py,
winprob.py, aim.py); this only turns them into what the page shows."""

from __future__ import annotations

from types import SimpleNamespace as NS

import numpy as np

from ccstats import aim as AIM
from ccstats import arc as ARC
from ccstats import hidden
from ccstats import insights as I
from ccstats import teamplay as TP
from ccstats import together as TG
from ccstats import togetherwhole as TW
from ccstats import whatfor as WF
from ccstats import winmodel as WM
from ccstats import winprob as WP
from ccstats.stats import as_word, better_way, counted, kind_of, left_out, num, of_them, only_these, ordinal, poss, signed_num
from . import insightlook as IK
from . import round9 as R9
from . import styleguide as SG
from . import upclose as UP
from .cache import aim_fits, kept
from .leaderspage import _strength_of
from .teampage import _n, called, choices, fmt, ids_of, pct, seasons_of, secs_of, table, yours
from ccstats.competitions import ordered as in_order
from ccstats.stats import a_an, many_times, on_usual, signed_pct

TABS = ["Is this total enough?", "Score to aim for", "Chase calculator", "Home advantage", "Season by season",
        "Breakout players", "Innings by innings", "Career arc", "First-innings lead", "Series momentum", "Rain games",
        "Prediction record", "Month by month", "Next landmark", "The captain's handbook", "A side up close", "A player up close"]
ONE_ONLY = {"Score to aim for": "One competition at a time: this plans one match, and a total to aim for in a T20 says nothing about a Test.",
            "Chase calculator": "One competition at a time: this is about one chase, in one format.",
            "The captain's handbook": "One competition at a time: these are rules to play a match by, and each format has its own."}
NEW8 = ("First-innings lead", "Series momentum", "Rain games", "Prediction record")   # round 8 (ideas 12, 6, 11, 5)
EVERY = "Every team"
CHASE_DEFAULTS = {"t20": (181, 60), "one": (281, 120), "multi": (250, 80)}   # the old site's starting target and score
MINS = [3, 5, 8, 10]                                                          # breakouts: innings needed in both


def _points(v) -> str:
    """A change in points of a hundred, with its sign: "+5%", "-3%", and "0%" when it rounds to nothing."""
    n = int(round(float(v)))
    return signed_pct(n)


def _int(q: dict, key: str, lo: int, hi: int) -> int | None:
    """A typed number from the address, kept inside what the page allows (None when nothing sensible was typed)."""
    try:
        v = int(float(str(q.get(key, "")).strip()))
    except (TypeError, ValueError, OverflowError):
        return None
    return min(max(v, lo), hi)


def insights_page(career, q: dict, mine: list[str], sched: list | None = None) -> dict:
    ch = choices(career)
    if not ch:   # a career made before any game was played
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES, tabs=TABS, tab=TABS[0]))
    tab = q.get("tab") if q.get("tab") in TABS else TABS[0]
    m = career.matches
    every = [c["section"] for c in ch]
    kinds = kept(career, ("insights_kinds",), lambda: {s: kind_of(m[m.section == s]) for s in every})
    if tab in ("Innings by innings", "First-innings lead"):
        options = [s for s in every if kinds.get(s) == "multi"]
    elif tab == "Series momentum":     # competitions with bilateral series
        with_series = set(m[m.series_id != ""].section)
        options = [s for s in every if s in with_series]
    else:
        options = every
    head = dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], tabs=TABS, tab=tab, options=options)
    if tab == "Month by month":        # one side's season in every format (22 December: 7D), with ticks of its own
        args = (str(q.get("team", "")), str(q.get("season", "")), str(q.get("formats", "")))
        return SG.clean({**head, **kept(career, ("insights_months",) + args + (tuple(mine),), lambda: _months(career, *args, mine))})
    if tab == "Home advantage":        # (the competitions with home and away games; all of them, unless some are picked)
        played = set(m.section[~m.neutral & (m.result_type != "no result")])
        options = [s for s in every if s in played]
    if not options:
        return SG.clean({**head, "options": [], "none": ("No bilateral series yet." if tab == "Series momentum" else
                                                         "No home-and-away matches yet (ICC events are played at neutral venues)." if tab == "Home advantage" else
                                                         "No multi-day cricket (Tests or first-class) yet.")})
    asked = [s for s in secs_of(q.get("section", "")) if s in set(options)]
    if tab in ONE_ONLY:
        ticked = asked[:1] or options[:1]
    else:
        ticked = [s for s in options if s in set(asked)] or (options if tab == "Home advantage" else options[:1])
    sec, several, key = ticked[0], len(ticked) > 1, tuple(ticked)
    head.update(section="|".join(ticked), ticked=ticked, options=options, where=called(career, ticked), one_only=ONE_ONLY.get(tab, ""))
    mine = yours(career, ticked, mine)
    mine_t = tuple(mine)
    if tab == TABS[0]:
        season, team, score = str(q.get("season", "")), str(q.get("team", "")), _int(q, "score", 0, 1500)
        body = kept(career, ("insights_total", key, season, team, score, mine_t),
                    lambda: (_total_together if several else _total)(career, ticked if several else sec, season, team, score, mine))
        season = body.get("season", "")
        body = dict(body, goals=kept(career, ("insights_goals", key, season), lambda: IK.three_totals(career, ticked, ids_of(career, ticked, season), called(career, ticked) + (f" in {season}" if season else ""))))
    elif tab == TABS[1]:
        team = str(q.get("team", ""))
        body = kept(career, ("insights_aim", sec, team, mine_t), lambda: _aim(career, sec, team, mine))
    elif tab == TABS[2]:
        args = (_int(q, "target", 1, 1000), _int(q, "now", 0, 1000), _int(q, "down", 0, 9), _int(q, "left", 1, 500))
        body = kept(career, ("insights_chase", sec) + args, lambda: _chase(career, sec, *args))
    elif tab == TABS[3]:
        team = str(q.get("team", ""))
        body = kept(career, ("insights_home", key, team, mine_t), lambda: _home(career, ticked, team, mine))
    elif tab == TABS[4]:
        body = kept(career, ("insights_seasons", key), lambda: _seasons(career, ticked))
    elif tab == TABS[5]:
        season, least = str(q.get("season", "")), _int(q, "min", 0, 99)
        body = kept(career, ("insights_breakouts", key, season, least, mine_t), lambda: _breakouts(career, ticked, season, least, mine))
    elif tab == "Career arc":
        body = kept(career, ("insights_arc", key, mine_t), lambda: _arc(career, ticked, mine))
    elif tab == "The captain's handbook":
        body = dict(handbook=kept(career, ("insights_handbook", sec), lambda: R9.handbook(career, sec)))
    elif tab == "Next landmark":
        args = ("wickets" if q.get("what") == "wickets" else "runs", str(q.get("team", "")), "closest" if q.get("order") == "closest" else "most")
        body = kept(career, ("insights_landmarks", key) + args + (mine_t, repr(sched or [])), lambda: _landmarks(career, ticked, *args, mine, sched))
    elif tab in ("A side up close", "A player up close"):          # (the owner's picks of 23 December for analysis)
        body = UP.pages(career, tab, ticked, q, mine)
    elif tab in NEW8:
        from server.cache import aim_fits
        fn = {"First-innings lead": _lead, "Series momentum": _momentum, "Rain games": _rain_games,
              "Prediction record": _predictions}[tab]
        body = kept(career, ("insights_r8", tab, key, mine_t), lambda: fn(career, ticked, mine, aim_fits(career)))
    else:
        body = kept(career, ("insights_innings", key), lambda: _innings(career, ticked))
    return SG.clean({**head, **body})


# --------------------------------------------------------------------------- is this total enough?
def _board(where: str, score: str, of: str, up: dict, down: dict) -> dict:
    """What a first-innings total has been worth: the share won with that much or more, and with less. (With nobody on a side of it, that's said: never "won 0 of 0", 30 December.)"""
    return dict(label=where, pct=pct(up["pct"]),
                line=f"{pct(up['pct'])} won with {score}{of} or more ({num(up['won'])} of {num(up['matches'])})" if up["matches"] else f"Nobody has made {score}{of} or more batting first yet",
                res=f"With less than {score}: won {num(down['won'])} of {num(down['matches'])} ({pct(down['pct'])})" if down["matches"] else f"Nobody has made less than {score}")


def _total(career, sec, season, team, score, mine) -> dict:
    m = career.matches
    here = m[m.section == sec]
    seasons = sorted(map(str, here.season.unique()), reverse=True)
    season = season if season in seasons else ""
    ids = list((here[here.season.astype(str) == season] if season else here).match_id)
    where = sec + (f" in {season}" if season else "")
    out: dict = dict(seasons=seasons, season=season)
    bands, size = I.total_enough(career, ids)
    if bands.empty:
        out["none"] = "No finished matches here yet."
        return out
    kind = kind_of(m[m.match_id.isin(ids)])
    multi = kind == "multi"
    what = "first-innings score" if multi else "score batting first"
    default = int(np.median(I.first_innings(career, ids).runs))
    score = default if score is None else score
    out.update(what=what, score=score, default=default, multi=multi)
    c = I.chance_with(career, ids, score)
    a, b = c["at_least"], c["below"]
    out["board"] = _board(where, f"{score:,}", "", a, b)
    # both sides of a score (the old site's 52): batting first and making it, or keeping them to it and chasing
    in_ids = m[m.match_id.isin(ids)]
    teams = sorted(set(in_ids.home) | set(in_ids.away))
    if team not in teams and team != EVERY:
        team = next((t for t in mine if t in set(teams)), EVERY)
    out.update(teams=[EVERY] + teams, team=team)
    sc = TP.score_chances(career, ids, score, "" if team == EVERY else team)
    who = "" if team == EVERY else f"{team} "
    band = f"first-innings scores from {sc['low']} to {sc['high']}" if sc.get("band") else ""
    sides = []
    for key, title in (("batting_first", f"{team} bat first and make {score:,}" if who else f"Batting first and making {score:,}"),
                       ("bowling_first", f"{team} keep them to {score:,} and {'bat second' if multi else 'chase'}" if who else f"Keeping them to {score:,} and {'batting second' if multi else 'chasing'}")):
        r = sc.get(key)
        if not r or not r["played"]:
            sides.append(dict(title=title, none="No games with a score like this yet."))
            continue
        if not r["decided"]:        # (the only one was tied: "Won 0 of 0", 30 December)
            sides.append(dict(title=title, none=f"No game with a score like this was won or lost yet.{left_out(r['tied'], r['no_result'])}"))
            continue
        few = " · few matches, treat with care" if r["decided"] < 8 else ""
        left = left_out(r["tied"], r["no_result"])
        sides.append(dict(title=title, label="Chance of winning", value=pct(r["win_pct"]),
                          note=(f"Won–drawn–lost {r['won']}–{r['drawn']}–{r['lost']}. " if multi else "")
                          + f"Won {r['won']} of {r['decided']} ({band}){few}.{left}"))
    out["sides"] = sides
    out["sides_note"] = ("Built from matches whose first-innings score was close to the one you typed "
                         f"(within {counted(sc.get('band', 0), 'run')} either way)."
                         + (" Multi-day games can be drawn, so each side shows won–drawn–lost." if multi else
                            " Ties and no-results are left out, so the two sides add up to 100%."))
    # win % batting first, band by band (highest at the top)
    rows = []
    for r in bands[::-1].itertuples():
        rest = f"{r.won} won, {r.lost} lost" + (f", {r.drawn} drawn" if r.drawn else "") + f" · {_n(int(r.matches), 'match', 'matches')}"
        rows.append(dict(label=r.band, value=round(float(r.win_pct), 1), text=f"{r.win_pct:.0f}% · won {r.won} of {r.matches}",
                         note=rest))
    solid = bands[bands.matches >= 3]
    par = None
    for i in range(len(solid) - 1, -1, -1):   # from the top down, while every band wins half or more
        if solid.win_pct.iloc[i] < 50:
            break
        par = solid.iloc[i]
    if par is not None:
        best = (f"from {par.band} upwards the side batting first wins more often than not: {par.win_pct:.0f}% ({par.won} "
                f"of {par.matches}) in that band")
    else:
        best = "no band with 3 or more matches has the side batting first winning half its games yet"
    top = bands.iloc[-1]
    best = best[0].upper() + best[1:] + f". The highest band, {top.band}, won {top.win_pct:.0f}% ({top.won} of {top.matches})."
    out["bands"] = dict(rows=rows, size=size, **SG.lines(
        f"Win % for the side batting first in {where}, for each band of {counted(size, 'run')} of its {what}, highest at the top.",
        best, "Tells you what a winning score looks like here, so you know when you have enough and when to keep pushing. "
              "Hover a bar for how many matches it rests on (one or two matches is a small sample)."
              + (" In multi-day cricket many matches are drawn, so the win % stays lower." if multi else ""),
        best_label="Winning score"))
    # is it enough against a good side? (the old site's 109, kept: your answer 7)
    pbs = I.par_by_strength(career, ids)
    if len(pbs):
        out["strong"] = table([what[0].upper() + what[1:], "v stronger half", "v weaker half"],
                              [[r.band, f"{pct(r.stronger_pct)} ({r.stronger_n})" if r.stronger_n else "–",
                                f"{pct(r.weaker_pct)} ({r.weaker_n})" if r.weaker_n else "–"] for r in pbs.itertuples()],
                              num=[1, 2])
        sp = pbs[(pbs.stronger_n >= 3) & (pbs.stronger_pct >= 50)]
        wp = pbs[(pbs.weaker_n >= 3) & (pbs.weaker_pct >= 50)]
        out["strong"]["note"] = ((f"Against the stronger half you need about {int(sp.low.min())}+ to win more often than not"
                                  if len(sp) else "Against the stronger half no band (3+ games) wins half its games yet")
                                 + (f"; against the weaker half about {int(wp.low.min())}+." if len(wp) else ".")
                                 + " Matches in brackets.")
    return out


def _total_together(career, ticked, season, team, score, mine) -> dict:
    """The same questions for several competitions: every total as a share of the usual first-innings total in its own (100% is
    the usual), so 180 in a T20 and 290 in an ODI can be the same score."""
    seasons = seasons_of(career, "|".join(ticked))
    season = season if season in seasons else ""
    ids = ids_of(career, ticked, season)
    where = called(career, ticked) + (f" in {season}" if season else "")
    out: dict = dict(seasons=seasons, season=season)
    d = TW.totals(career, ids)
    if d.empty:
        out["none"] = "No finished matches here yet."
        return out
    what = "share of the usual first-innings total"
    score = 100 if score is None else min(score, 400)
    usual = d.drop_duplicates("section").set_index("section").usual.to_dict()
    multi = "multi" in TG.kinds(career, ids).values()
    out.update(what=what, score=score, default=100, multi=multi, several=True)
    c = TW.chance_with(d, score)
    x, y = c["at_least"], c["below"]
    out["board"] = _board(where, f"{score}%", " of the usual total", x, y)
    m = career.matches[career.matches.match_id.isin(set(ids))]
    teams = sorted(set(m.home) | set(m.away))
    if team not in teams and team != EVERY:
        team = next((t for t in mine if t in set(teams)), EVERY)
    out.update(teams=[EVERY] + teams, team=team)
    out["means"] = table(["Competition", "The usual total", f"{score}% of it", "Mat"],
                         [[sec, fmt(u, 0), fmt(u * score / 100, 0), int((d.section == sec).sum())] for sec, u in usual.items()], num=[1, 2, 3])
    out["means"]["note"] = "The usual total: the average first innings of the finished matches counted here (games shortened by rain left out)."
    sc = TW.score_chances(career, ids, score, usual, "" if team == EVERY else team)
    who = "" if team == EVERY else f"{team} "
    sides = []
    for key, title in (("batting_first", f"If {who}batted first and made {score}% of the usual"), ("bowling_first", f"If {who}kept them to {score}% of the usual")):
        r = sc.get(key)
        if not r or not r["played"]:
            sides.append(dict(title=title, none="No games with a score like this yet."))
            continue
        if not r["decided"]:        # (the only one was tied: "Won 0 of 0", 30 December)
            sides.append(dict(title=title, none=f"No game with a score like this was won or lost yet.{left_out(r['tied'], r['no_result'])}"))
            continue
        few = " · few matches, treat with care" if r["decided"] < 8 else ""
        left = left_out(r["tied"], r["no_result"])
        sides.append(dict(title=title, label="Chance of winning", value=pct(r["win_pct"]),
                          note=(f"Won–drawn–lost {r['won']}–{r['drawn']}–{r['lost']}. " if r["drawn"] else "")
                          + f"Won {r['won']} of {r['decided']} (first innings from {sc['low']:.0f}% to {sc['high']:.0f}% of the usual){few}.{left}"))
    out["sides"] = sides
    out["sides_note"] = (f"Built from matches whose first innings came close to the share you typed (within {TW.NEAR} points either way), each against the usual total of its own competition."
                         + (" A multi-day game can be drawn, which counts as not won." if multi else ""))
    bands = TW.total_enough(d)
    rows = [dict(label=r.band, value=round(float(r.win_pct), 1), text=f"{r.win_pct:.0f}% · won {r.won} of {r.matches}",
                 note=f"{r.won} won, {r.lost} lost" + (f", {r.drawn} drawn" if r.drawn else "") + f" · {_n(int(r.matches), 'match', 'matches')}")
            for r in bands[::-1].itertuples()]
    solid, par = bands[bands.matches >= 3], None
    for i in range(len(solid) - 1, -1, -1):
        if solid.win_pct.iloc[i] < 50:
            break
        par = solid.iloc[i]
    top = bands.iloc[-1]
    best = (f"From {par.band} of the usual total upwards the side batting first wins more often than not: {par.win_pct:.0f}% ({par.won} of {par.matches}) in that band" if par is not None else
            "No band with 3 or more matches has the side batting first winning half its games yet")
    out["bands"] = dict(rows=rows, size=TW.BAND, **SG.lines(
        f"Win % for the side batting first in {where}, by its first-innings total as a share of the usual one in the same competition (100% is the usual), highest at the top.",
        best + f". The highest band, {top.band}, won {top.win_pct:.0f}% ({top.won} of {top.matches}).",
        "Tells you how far above the usual a total has to be to win, whatever the format; the table says what that is in runs in each. "
        "Hover a bar for how many matches it rests on (one or two matches is a small sample).", best_label="Winning score"))
    pbs = TW.par_by_strength(career, ids, d)
    if len(pbs):
        out["strong"] = table(["Share of the usual total", "v stronger half", "v weaker half"],
                              [[r.band, f"{pct(r.stronger_pct)} ({r.stronger_n})" if r.stronger_n else "–", f"{pct(r.weaker_pct)} ({r.weaker_n})" if r.weaker_n else "–"] for r in pbs.itertuples()], num=[1, 2])
        sp, wp = pbs[(pbs.stronger_n >= 3) & (pbs.stronger_pct >= 50)], pbs[(pbs.weaker_n >= 3) & (pbs.weaker_pct >= 50)]
        out["strong"]["note"] = ((f"Against the stronger half you need about {int(sp.low.min())}% of the usual total to win more often than not" if len(sp) else
                                  "Against the stronger half no band (3+ games) wins half its games yet")
                                 + (f"; against the weaker half about {int(wp.low.min())}%." if len(wp) else ".") + " Matches in brackets; stronger and weaker in their own competition.")
    return out


# --------------------------------------------------------------------------- the score to aim for (answer 7)
def _aim(career, sec, team, mine) -> dict:
    m = career.matches
    here = m[m.section == sec]
    teams = sorted(set(here.home) | set(here.away))
    if team not in teams:
        team = next((t for t in mine if t in set(teams)), teams[0])
    out: dict = dict(teams=teams, team=team)
    a = AIM.aim_table(career, sec, team, aim_fits(career))
    out["kind"] = a["kind"]
    words = {"home": f"{team} at home", "away": f"{team} away", "neutral": "Neutral ground"}
    most = ""                          # (who takes the most to beat: the chart's second line)
    if a["none"]:
        out["aim_none"] = a["none"]
    elif a["kind"] == "multi":
        def cell(r, k):
            return f"{r[k]:,} ({r[k + '_n']})" if r[k + "_n"] else "–"
        out["aim"] = table(["Opponent", "Where", "Won", "Drawn", "Lost", "Mat"],
                           [[r["opp"], words[r["venue"]], cell(r, "won"), cell(r, "drawn"), cell(r, "lost"), r["games"]]
                            for r in a["rows"]], num=[2, 3, 4, 5])
        out["aim"]["note"] = (f"{poss(team)} first-innings total against each side, at home, away and on neutral grounds: the "
                              "typical (middle) one in the games won, drawn and lost, with how many games in brackets. In "
                              "multi-day cricket the first-innings total doesn't decide the match on its own (declarations, "
                              "the follow-on and draws do), so this shows the totals that did instead of one target.")
        won = [r for r in a["rows"] if r["won_n"] >= 3] or [r for r in a["rows"] if r["won_n"]]      # (one win says little)
        if won:
            r = max(won, key=lambda r: (r["won"], r["opp"]))
            most = f"{r['opp']} {'at home' if r['venue'] == 'home' else 'away' if r['venue'] == 'away' else 'on neutral grounds'}, typically {r['won']:,} in {_n(r['won_n'], 'win')}"
    else:
        vs = a["venues"]
        # (where playing at home is worth nothing, every place has the same two numbers: said once, not three times)
        same = len(vs) > 1 and all(r[v][k] == r[vs[0]][k] for r in a["rows"] for v in vs for k in ("even", "seventy"))
        if same:
            vs = vs[:1]
            cols = ["Opponent", "Even game", "70% chance"]
        else:
            cols = ["Opponent"] + [f"{x} {w}" for v in vs for x, w in [({"home": "Home", "away": "Away", "neutral": "Neutral"}[v], "even"),
                                                                        ({"home": "Home", "away": "Away", "neutral": "Neutral"}[v], "70%")]]
        cols += ["Mat", "Note"]
        def val(t, key):
            guess = (key == "seventy" and t["beyond"]) or (key == "even" and t["below"])
            return f"{f'{t[key]:,}' if t[key] >= 1 else 'any'}{'†' if guess else ''}"
        rows = [[r["opp"]] + [val(r[v], k) for v in vs for k in ("even", "seventy")] + [r["met"], "few games" if r["few"] else ""]
                for r in a["rows"]]
        out["aim"] = table(cols, rows, num=list(range(1, 2 * len(vs) + 2)))
        r = max(a["rows"], key=lambda r: (max(r[v]["seventy"] for v in vs), r["opp"]))
        v = max(vs, key=lambda v: r[v]["seventy"])
        most = f"{r['opp']}, {r[v]['seventy']:,} for a 70% chance" + ("" if same or len(vs) == 1 else {"home": " at home", "away": " away", "neutral": " on a neutral ground"}[v])
        home = a["home"]
        out["aim"]["note"] = (
            f"Batting first against each side: the total for an even game (wins half the time) and for a 70% chance (wins "
            f"seven times in ten), the same sums as Opponent preview. Mat: {poss(team)} games against them here. Rests on "
            f"{num(a['games'])} finished games in {sec}; "
            + (f"sides batting first against {team} make {_runs(a['my_bowling'])} the usual ({_n(a['my_bowling_n'], 'game')})." if a["my_bowling_n"] else f"nobody has batted first against {team} here yet.")
            + f" Judged from all the others, it would have called {a['right']:.0f}% of "
            f"them right (going by the total alone: {a['right_alone']:.0f}%). Playing at home is worth "
            + (f"about {_n(round(home), 'run')} here" if round(home) >= 1 else
               f"about {_n(round(-home), 'run')} less than playing away here" if round(home) <= -1 else "almost nothing here")
            + (", so the numbers are the same at home, away and on neutral grounds" if same else "")
            + ". Few games: fewer than 10 games behind part of it, treat with care. † a guess beyond the totals made here "
            "(the 70% total higher than any made batting first, or the even total lower than any).")
    out["aim_lines"] = SG.lines(f"{poss(team)} score to aim for against every side in {sec}"
                                + (", the first-innings totals that won, drew and lost." if a["kind"] == "multi" else ", at home, away and on neutral grounds."),
                                most, "What to make batting first against whoever is next, wherever it is: the stronger and weaker half view is on “Is this total enough?”.",
                                best_label="Takes the most to beat")
    ids = list(here.match_id)
    # batting first v chasing, and against stronger and weaker sides (answer 14), for the team picked
    try:
        x = SG.bat_first(career, team, ids)
    except ValueError:
        x = None
    if x is not None:
        second = "batting second" if x["multi"] else "chasing"
        count = lambda r: (r["won"], r["won"] + r["lost"] + r["drawn"])   # noqa: E731  (one rule for every win percentage: stats.win_pct)
        x.update(who=team, **SG.lines(
            f"{poss(team)} wins and defeats batting first and {second} in {sec}, with the totals that decided them.",
            better_way([("batting first", *count(x["first"])), (second, *count(x["chase"]))]),
            "Whether to set a total or chase one at the toss, and the totals that have been enough.", best_label="Better at"))
        out["bat_first"] = x
    out["strength"] = _strength_of(career, team, ids, sec)
    return out


def _runs(x: float) -> str:
    r = int(round(x))
    return "level with" if r == 0 else f"{abs(r)} run{'s' if abs(r) != 1 else ''} {'above' if r > 0 else 'below'}"


# --------------------------------------------------------------------------- chase calculator (the old site's 108)
def _chase(career, sec, target, now, down, left=None) -> dict:
    m = career.matches
    ids = list(m[m.section == sec].match_id)
    kind = kind_of(m[m.section == sec])
    t0, s0 = CHASE_DEFAULTS[kind]
    target = t0 if target is None else target
    now = s0 if now is None else now
    down = 3 if down is None else down
    multi = kind == "multi"
    out: dict = dict(target=target, now=now, down=down, multi=multi, chased=kept(career, ("insights_chased", (sec,), sec, multi), lambda: IK.chased(career, ids, sec, multi)))
    if now >= target:
        out["won"] = "That's the target reached: the chase is won."
        return out
    if multi:      # round 9: with the overs left, which decide a draw
        t = R9.chase_time(career, sec, target, now, down, left)
        return dict(out, chase=t, kpis=t["kpis"], line=t["line"])
    need, what = target - now, as_word(sec)
    win = WM.chase(career, sec, kind, target, now, down)
    out["kpis"] = [dict(k="Chasers win", v=pct(win)), dict(k="Defenders win", v=pct(100 - win))]
    seen = WM.alike(career, sec, kind, target, now, down)
    lo, hi = seen["need"]
    out["line"] = f"Needing {need} with {counted(10 - down, 'wicket')} left, chasing {target}." + (
        f" In the {seen['n']:,} real {what} chases most like it ({down} down, needing {lo} to {hi}), {counted(seen['won'], 'side')} got there." if seen["n"] >= 5 else "")
    rows = []
    for w in sorted({max(0, down - 1), down, min(9, down + 1)}):
        x = WM.alike(career, sec, kind, target, now, w)
        rows.append([f"{w} down", pct(WM.chase(career, sec, kind, target, now, w)), f"{x['won']} of {x['n']}" if x["n"] else "–"])
    out["table"] = table(["Wickets down", "Chasers win", "Real chases like it won"], rows, num=[1, 2], hi=[r[0] == f"{down} down" for r in rows])
    out["table"]["note"] = (f"How much one wicket either way is worth. Worked out from every finished {what}: what the wickets in hand usually still add against what's needed, "
                            "and how big the target was. The scorecards have no overs, so this is runs and wickets only: early in a chase it can't tell a quick start from a slow one.")
    return out


# --------------------------------------------------------------------------- home advantage
def _home(career, ticked: list[str], team: str, mine: list[str]) -> dict:
    h = I.home_advantage(career)
    h = h[h.section.isin(set(ticked))]
    if h.empty:
        return dict(none="No home-and-away matches yet (ICC events are played at neutral venues).")
    rank = {s: i for i, s in enumerate(ticked)}
    h = h.assign(k=h.section.map(lambda s: rank.get(s, 999))).sort_values("k", kind="stable")   # the agreed order of competitions
    row = lambda r, name: dict(label=f"{name} ({num(r.matches)})", section=r.section, home=float(r.home_pct),   # noqa: E731 - (rounded once, where it's shown)
                               away=float(r.away_pct), other=100 - float(r.home_pct) - float(r.away_pct),
                               home_text=f"{num(r.home_wins)} of {num(r.matches)}", away_text=f"{num(r.away_wins)} of {num(r.matches)}",
                               other_text=f"{num(r.other)} of {num(r.matches)}")
    rows = [row(r, r.section) for r in h.itertuples()]
    several = len(h) > 1
    if several:           # every game counted once, whatever its format
        n, won, lost, rest = (int(h[k].sum()) for k in ("matches", "home_wins", "away_wins", "other"))
        rows.insert(0, row(NS(section="", matches=n, home_wins=won, away_wins=lost, other=rest, home_pct=won / n * 100, away_pct=lost / n * 100), "All together"))
    solid = h[h.matches >= IK.HOME_FEW].sort_values(["home_pct", "matches"], ascending=[False, False])       # (one match is no "home sides won 100%": 29 December)
    if len(solid):
        hi, lo = solid.iloc[0], solid.sort_values(["home_pct", "matches"], ascending=[True, False]).iloc[0]
        best = (f"{hi.section}: home sides won {hi.home_pct:.0f}%, away sides {hi.away_pct:.0f}%" + (f" (least: {lo.section}, {lo.home_pct:.0f}% against {lo.away_pct:.0f}%)" if len(solid) > 1 else "")
                + (f". All together: {rows[0]['home']:.0f}% against {rows[0]['away']:.0f}%" if several else ""))
    else:
        best = f"too few matches to say: home sides won {int(h.home_wins.sum()):,} of {int(h.matches.sum()):,}"
    where = "every competition picked" if several else h.section.iloc[0]
    return dict(boards=IK.home(career, ticked, where), sides_=IK.home_sides(career, ticked, mine, where), own=IK.own_home(career, ticked, team, mine, where), home=dict(rows=rows, **SG.lines(
        f"Home wins against away wins in {where}, of the matches played at home grounds (how many in brackets; ties and games without a result left out).", best,
        "Shows how much playing at home is worth in each competition, so you know how much to read into a home or away "
        "result. The first-named team on a scorecard is the home side; World Cups and other ICC events are left out "
        "because they're at neutral grounds.", best_label="Home sides win most")))


# --------------------------------------------------------------------------- season by season
SEASON_MEASURES = [("Runs per wicket", "runs_per_wicket", 1,
                    "Is batting getting easier or harder? More runs per wicket = a batter's game."),
                   ("Run rate (runs per over)", "run_rate", 2,
                    "How fast teams score, so you know what scoring rate keeps you in a game."),
                   ("Sixes per match", "sixes_per_match", 1,
                    "How much big hitting there is: more sixes usually means higher totals."),
                   ("Share of runs in boundaries (%)", "boundary_pct", 1,
                    "How much of the scoring comes in fours and sixes rather than running."),
                   ("Average first-innings score", "first_innings_avg", 0, "The typical score batting first: a quick guide to par."),
                   ("Win % batting first", "bat_first_win_pct", 0,
                    "Whether batting first or chasing pays off more, season by season.")]


def _seasons(career, ticked) -> dict:
    several, where = len(ticked) > 1, called(career, ticked)
    bs = TW.by_year(career, ticked) if several else I.by_season(career, ticked[0])
    out: dict = dict(charts=[])
    if len(bs) < 2:
        out["one"] = f"Only one season of {where} so far. Come back after the next one to see how the game changes."
    for label, col, dec, purpose in SEASON_MEASURES:
        index = several and col in TW.INDEXED        # (against each competition's own average: 100 is the usual)
        dec, unit = (0, "%") if index else (dec, "%" if "%" in label else "")
        name = label.split(" (")[0] + ", against the usual" if index else label
        vals = bs[["season", col, "matches"]].dropna()
        pts = [dict(season=str(r.season), v=round(float(getattr(r, col)), 4), text=fmt(float(getattr(r, col)), dec) + unit,
                    matches=int(r.matches)) for r in vals.itertuples()]
        if len(vals) >= 2:
            a0, a1 = vals.iloc[0], vals.iloc[-1]
            u = "%" if index or "%" in label else ""
            if u:         # (a share against a share: the difference between the two figures as they read, in points)
                gap = round(round(float(a1[col]), dec) - round(float(a0[col]), dec), dec)
                change = f"{'up' if gap > 0 else 'down'} {abs(gap):.{dec}f} point{'' if abs(gap) == 1 else 's'}" if gap else "the same"
            else:
                change = signed_pct((a1[col] - a0[col]) / a0[col] * 100 if a0[col] else 0)
            best = f"{fmt(a0[col], dec)}{u} in {a0.season}, {fmt(a1[col], dec)}{u} in {a1.season} ({change})."
        elif len(vals):
            best = f"{fmt(vals.iloc[0][col], dec)}{unit} in {vals.iloc[0].season}, the only season so far."
        else:
            best = ""
        is_ = (f"{label.split(' (')[0]} in each season of {where}, against each competition's own average over all its seasons (100%)." if index else
               f"{label} in each season of {where}.")
        out["charts"].append(dict(label=name, id=col, dec=dec, points=pts, **(dict(usual=100) if index else {}), **SG.lines(is_, best, purpose, best_label="First to latest")))
    out.update(IK.trends(out["charts"]))
    if out["charts"] and len(bs) > 1:                # every figure, season by season (under the wall)
        rows = [[str(r.season), int(r.matches), *(next((p["text"] for p in c["points"] if p["season"] == str(r.season)), "–") for c in out["charts"])] for r in bs.itertuples()]
        out["by_season"] = table(["Season", "Mat", *(c["label"] for c in out["charts"])], rows[::-1], num=list(range(1, len(out["charts"]) + 2)))
    if several:
        out["seasons_note"] = "Several competitions together: seasons run from April to March, and each competition counts by its matches that season."
    return out


# --------------------------------------------------------------------------- breakout players
LUCK = "luck alone gives only about one time in twenty, going by how much an innings goes up and down here and how many they've played"      # (arc.CLEAR)


def _fading(career, ticked, season, bat, bowl, mine, least) -> dict:
    """Who's fading (stage 5, your answers of 26 November): your teams' players this season clearly below their own
    earlier seasons here, on the same measure as the breakouts (at least `least` innings both ways), each with the best
    pick to take their place from the Scouting list. Clearly: a drop luck alone would seldom give (arc.CLEAR). Several competitions: the pick
    is for the one they played most."""
    from ccstats import scouting as SC
    several = len(ticked) > 1
    mine_s = set(mine)
    show, rows = (lambda v: f"{fmt(v, 0)}%") if several else (lambda v: fmt(v, 1)), []
    for d, job in ((bat, "bat"), (bowl, "bowl")):
        if d.empty:
            continue
        for r in d[d.jump <= -d.fade].sort_values("jump", kind="stable").itertuples():
            teams = [t for t in str(r.teams).split(" / ") if t in mine_s]
            if not teams:
                continue
            team, sec = teams[0], r.section if several else ticked[0]
            pick = ""
            try:
                own = SC.own_numbers(career, team, sec)
                if r.player in own.index:
                    p = SC.picks_for(career, team, sec, r.player, own.loc[r.player].role, top=1)
                    if p:
                        up = p[0]["gain"] * 100
                        better = f"{1 + up / 100:,.1f} times as good" if many_times(up) else f"{up:.0f}% better"
                        pick = f"{p[0]['player']} ({p[0]['role'].lower()}{', ' + better if p[0]['clears'] else ''}{', ' + sec if several else ''})"
            except Exception as e:  # noqa: BLE001 - no scouting pick for this competition: the player is still listed
                hidden.note(e, "Insights: whether a breakout player is a scouting pick")
                pick = ""
            unit = "runs added" if job == "bat" else "runs saved"
            rows.append(dict(player=r.player, team=team, what="batting" if job == "bat" else "bowling",
                             now=show(r.now), before=show(r.before), drop=_points(r.jump) if several else signed_num(r.jump, 1),
                             line=(f"{unit}, as a share of a usual innings" if several else f"{unit} per innings")
                                  + f": {show(r.now)} in {season} ({int(r.now_innings)} inns) against "
                                    f"{show(r.before)} before ({int(r.before_innings)} inns)",
                             pick=pick or "no clear replacement in the Scouting list yet"))
    out = dict(title="Who's fading", sub=f"your players clearly below their own earlier seasons, {season}")
    if not rows:
        out["none"] = f"None of your players with {least}+ innings both ways is clearly down on their earlier seasons here: a drop {LUCK}."
    else:
        out["rows"] = rows
        out["note"] = (f"A clear drop is one {LUCK}, measured as the breakouts are. "
                       "The replacement is the Scouting tab's best pick for their role (with how much better, when it "
                       "clears the bar).")
    return out


def _breakouts(career, ticked, season, least, mine=()) -> dict:
    several, where = len(ticked) > 1, called(career, ticked)
    m = career.matches
    seasons = seasons_of(career, "|".join(ticked))
    season = season if season in seasons else seasons[0]
    least = least if least in MINS else 5
    earlier = any(s < season for s in seasons)
    out: dict = dict(seasons=seasons, season=season, mins=MINS, min=least, earlier=earlier)
    if not earlier:
        out["first"] = f"{season} is the first season of {where} here, so there's nothing earlier to compare with."
        return out
    if several:
        bat, bowl = TW.breakouts(career, ticked, season, least)
    else:
        real = next(s for s in m[m.section == ticked[0]].season.unique() if str(s) == season)
        bat, bowl = I.breakouts(career, ticked[0], real, least)
        # (batters on their batting, bowlers on their bowling: the owner's rule of 23 December)
        bat, bowl = WF.only(career, ticked, "bat", bat), WF.only(career, ticked, "bowl", bowl)
    show = (lambda v: f"{fmt(v, 0)}%") if several else (lambda v: fmt(v, 1))
    jump = _points if several else (lambda v: signed_num(v, 1))
    parts = []
    for d, title, unit in ((bat, "Batters", "runs added"), (bowl, "Bowlers", "runs saved")):
        unit += ", as a share of a usual innings" if several else " per innings"
        top = d[d.jump > 0].head(10) if len(d) else d
        part = dict(title=f"{title} who improved most", sub=f"{unit}, {season} against their earlier seasons")
        if top.empty:
            part["none"] = f"Nobody with {least}+ innings in both periods improved."
        else:
            part["rows"] = [dict(label=r.player, value=round(float(r.jump), 2), text=jump(r.jump),
                                 note=f"{season}: {show(r.now)} ({int(r.now_innings)} inns) · before: {show(r.before)} "
                                      f"({int(r.before_innings)} inns)") for r in top.itertuples()]
            r0 = top.iloc[0]
            part.update(**SG.lines(
                f"The {title.lower()} with {least}+ innings in {season} and before whose {unit} rose most"
                + (", each season set against their earlier ones in the same formats." if several else "."),
                f"{r0.player}: {show(r0.now)} in {season} against {show(r0.before)} before ({jump(r0.jump)})",
                f"Spots the {title.lower()} who have stepped up this season, so you can give them a bigger role (or sign "
                "them).", best_label="Improved most"))
        parts.append(part)
    out["parts"] = parts
    out["fading"] = _fading(career, ticked, season, bat, bowl, mine, least)
    out["note"] = ("Each season is measured against that season's own usual, so a year when everyone scored more doesn't "
                   "make everyone look improved. Hover a bar for the before-and-after figures. Expect about a third of a rise (or a drop) to be "
                   "there next season too: the rest is mostly a good (or bad) run."
                   + (" Several formats together: +20% is a fifth of a usual innings better, whatever the format, and only formats played both this season and before count. "
                      "Seasons run from April to March." if several else ""))
    return out


# --------------------------------------------------------------------------- innings by innings (the current 35, 36)
def _innings(career, ticked) -> dict:
    several, where = len(ticked) > 1, called(career, ticked)
    ids = ids_of(career, ticked)
    out: dict = {}
    ib = TW.innings_by_number(career, ids) if several else TP.innings_by_number(career, ids)
    # (nobody out yet in a fourth innings, the only one a Test won by ten wickets: there's no "runs a wicket" to compare; found on 25 December, the page broke on it)
    dry = [ordinal(int(n)) for n in ib.innings[ib.runs_per_wicket.isna()]] if len(ib) else []
    ib = ib[ib.runs_per_wicket.notna()] if len(ib) else ib
    if ib.empty or int(ib.innings.iloc[0]) != 1:
        out["innings_none"] = "No wicket has fallen in a first innings yet, so there's nothing to set the others against." if dry else "No innings yet."
    else:
        first = float(ib.runs_per_wicket.iloc[0])
        say_ = (lambda v: f"{v:.0f}%") if several else (lambda v: f"{v:.1f}")      # (several: against each competition's own usual)
        rows = []
        for i, r in enumerate(ib.itertuples()):
            v = float(r.runs_per_wicket)
            rows.append(dict(label=f"{ordinal(int(r.innings))} innings", value=round(v, 2),
                             text=f"{say_(v)} ({on_usual((v - first) / first * 100)} v the 1st)" if i and first else say_(v),
                             note=f"{r.innings_played} innings · average total {r.average_total:.0f} · run rate "
                                  f"{r.run_rate:.2f} · all out {r.all_out_pct:.0f}%"))
        last = ib.iloc[-1]
        lv = float(last.runs_per_wicket)
        out["innings"] = dict(rows=rows, wear=IK.wear(ib, several), **SG.lines(
            f"Runs per wicket in each innings of the match in {where}" + (", against the usual in the same competition (100%)." if several else "."),
            (f"The {ordinal(int(last.innings))} innings averages {say_(lv)} {'of the usual runs' if several else 'runs'} per wicket against {say_(first)} in the 1st"
             + (f" ({on_usual((lv - first) / first * 100)})." if first else ".")),
            "Shows how much harder batting gets as the pitch wears, which tells you how big a fourth-innings target "
            "really is and whether to bat first.", best_label="Latest innings v the 1st"))
        if dry:
            w = out["innings"]["wear"]
            w["tell"] = (w["tell"] + " " if w["tell"] else "") + f"Nobody has been out in {a_an(SG.listed(dry))} {SG.listed(dry)} innings yet."
    out["chased"] = kept(career, ("insights_chased", tuple(ticked), where, True), lambda: IK.chased(career, ids, where, True))
    fl = WP.first_innings_lead(career, ids)
    if fl.matches.sum() == 0:
        out["lead_none"] = "No finished games yet."
    else:
        played = fl[fl.matches > 0]
        out["lead"] = table(["Lead", "Mat", "Won", "Drawn", "Lost"],
                            [[r.band, int(r.matches), pct(r.won), pct(r.drawn), pct(r.lost)] for r in played.itertuples()],
                            num=[1, 2, 3, 4])
        big = fl[fl.matches >= 3].sort_values("won", ascending=False, kind="stable").head(1)
        if len(big):
            out["lead"]["note"] = (f"A lead of {big.band.iloc[0]} won {big.won.iloc[0]:.0f}% of {counted(big.matches.iloc[0], 'game')}. "
                                   "Bigger leads also mean fewer draws, because the side behind has to bat twice to "
                                   "catch up.")
    fo = TP.follow_on_and_declarations(career, ids)
    if fo.empty:
        out["follow_none"] = "No follow-ons or declarations yet."
    else:
        out["follow"] = table(["Situation", "Times", "Won–drawn–lost", "Win %"],
                              [[r.situation, int(r.times), f"{r.won}–{r.drawn}–{r.lost}", pct(r.win_pct)] for r in fo.itertuples()],
                              num=[1, 3])
        out["follow"]["note"] = ("A follow-on is spotted when the side batting second batted again straight away. "
                                 "Won-drawn-lost is from the point of view of the side in that row.")
    return out


# --------------------------------------------------------------------------- career arc (stage 5)
def arc_verdicts(career, sec):
    """Every player's arc here against the usual curve (kept: the Player page asks for it too)."""
    return kept(career, ("arc_verdicts", sec), lambda: ARC.verdicts(career, sec, arc_seasons(career, sec)))


def arc_seasons(career, sec):
    """Every player's seasons here at what they're in a side for (batters batting, bowlers bowling: 23 December)."""
    def make():
        d = ARC.seasons(career, sec)
        does = {job: WF.who(career, [sec], job) for job in ("bat", "bowl")}
        return d[[p in does[j] for p, j in zip(d.player, d.job)]].reset_index(drop=True) if len(d) else d
    return kept(career, ("arc_seasons", sec), make)


def _arc(career, ticked, mine) -> dict:
    several, where, sec = len(ticked) > 1, called(career, ticked), ticked[0]
    per = kept(career, ("arc_together", tuple(ticked)), lambda: TW.arc_seasons(career, ticked)) if several else arc_seasons(career, sec)
    m = career.matches[career.matches.section.isin(set(ticked))]
    season = TW.years(career, ticked) if several else m.set_index("match_id").season
    n_seasons = season.nunique()
    out: dict = dict(arc_charts=[])
    if n_seasons < 2:
        out["arc_none"] = (f"Only one season of {where} so far. The usual curve needs players' change from one season to "
                           "the next, so come back after the next season.")
        return out
    d1 = _points if several else (lambda v: signed_num(v, 1))
    for job, title, unit in (("bat", "Batting", "runs added an innings"), ("bowl", "Bowling", "runs saved an innings")):
        unit = unit.replace(" an innings", ", as a share of a usual innings") if several else unit
        lines = []
        for fs, name in ((False, "New players"), (True, "Already playing when the career began")):
            c = ARC.curve(per, job, fs)
            if len(c) >= 2:
                lines.append(dict(name=name, points=[dict(n=int(r.n), label=f"{ARC.ordinal(int(r.n))} season", v=round(float(r.change), 2),
                                                          text=d1(r.change), players=int(r.players)) for r in c.itertuples()]))
        chart = dict(id=job, title=f"{title}: the usual curve", sub="change since the 1st season", lines=lines)
        if not lines:
            chart["none"] = (f"Not enough players with {ARC.LEAST}+ innings in two seasons in a row yet "
                             f"({ARC.MIN_PLAYERS} needed for each step).")
        else:
            big = max(((ln["name"], p) for ln in lines for p in ln["points"][1:]), key=lambda x: abs(x[1]["v"]))
            chart.update(**SG.lines(
                f"How {title.lower()} usually changes over a career in {where}: the average change from each season to the "
                f"next, added up from the 1st season ({unit}).",
                f"{big[0]}: {big[1]['text']} by the {big[1]['label']}",
                "Tells you whether a young player's dip is normal, whether your stars are at the age they usually peak, "
                "and who is beating the usual curve.", best_label="Biggest change"))
        out["arc_charts"].append(chart)
    v = ARC.verdicts(career, sec, per) if several else arc_verdicts(career, sec)
    # still playing: in their team's side in that team's latest season here, however few innings (a team may sit a
    # season out, and a season under way counts)
    at = m.assign(_s=m.match_id.map(season))
    team_last = {t: at[(at.home == t) | (at.away == t)]._s.max() for t in set(m.home) | set(m.away)}
    side_now = {p: set(str(t).split(" / ")) for p, t in
                per[[team_last.get(t.split(" / ")[-1]) == s for t, s in zip(per.teams.astype(str), per.season)]]
                .groupby("player").teams.last().items()}
    now = v[v.player.isin(side_now)] if len(v) else v
    now = now.assign(teams=now.player.map(lambda p: " / ".join(sorted(side_now[p])))) if len(now) else now
    mine_s = set(mine)

    def row(r):
        team = next((t for t in str(r.teams).split(" / ") if t in mine_s), str(r.teams).split(" / ")[0])
        return dict(player=r.player, team=team, what="batting" if r.job == "bat" else "bowling", seasons=int(r.seasons),
                    own=d1(r.own), usual=d1(r.usual), diff=d1(r.diff), verdict=r.verdict,
                    line=ARC.sentence(r, where, several))
    ours = [row(r) for r in now.itertuples() if set(str(r.teams).split(" / ")) & mine_s]
    out["arc_mine"] = dict(title="Your players against the usual curve", sub="still in the side", rows=ours)
    if not ours:
        out["arc_mine"]["none"] = (f"None of your players still in the side has two seasons here with {ARC.LEAST}+ "
                                   "innings yet, so there's no arc to compare.")
    top = [row(r) for r in now[now.verdict == "ahead"].head(10).itertuples()]
    out["arc_top"] = dict(title="Furthest ahead of the usual curve", sub="everyone still playing here", rows=top)
    if not top:
        out["arc_top"]["none"] = "Nobody playing now is clearly ahead of the usual curve."
    out["arc_note"] = (f"A season counts with {ARC.LEAST}+ innings. Ahead or behind means a difference from the usual change over the same seasons that {LUCK} "
                       "in the two. Players already playing when the career began "
                       "may have played for years before it, so they're measured against others like them, by seasons "
                       "since then.")
    return out


# --------------------------------------------------------------------------- round 8: four more questions (ccstats/bigpicture.py)
def _tile(title: str, lines=(), table_=None, note: str = "", right: str = "", none: str = "", span: int = 12) -> dict:
    return dict(title=title, lines=[x for x in lines if x], table=table_, note=note, right=right, none=none, span=span)


def _pc(v) -> str:
    return f"{v:.0f}%"


def _lead(career, ticked, mine, fits=None) -> dict:
    """What a first-innings lead is worth here (idea 12)."""
    from ccstats import bigpicture as BP
    sec, ids = called(career, ticked), ids_of(career, ticked)
    t = BP.lead_table(career, ids)
    if not t["rows"]:
        return dict(tiles=[_tile("What a first-innings lead is worth", none="No game here has had both first innings yet.")])
    rows = [[r["band"], r["games"], _pc(r["won"]), _pc(r["drawn"]), _pc(r["lost"]), *([_pc(r["tied"])] if t["ties"] else [])] for r in t["rows"]]
    best = max(t["rows"], key=lambda r: r["won"])
    small = t["rows"][0]
    where = "every multi-day game in the career" if t["pooled"] else sec
    lines = [f"In {where}, sides {best['band']} ahead on first innings won {best['won']:.0f}% of {counted(best['games'], 'game')}; "
             f"a lead of {small['band']} won {small['won']:.0f}% (and lost {small['lost']:.0f}%).",
             (f"Too few games in {sec} with both first innings yet ({BP.LEAD_MIN} needed), so every multi-day game in "
              "the career is counted together." if t["pooled"] else "")]
    return dict(tiles=[_tile("What a first-innings lead is worth", lines, table(
        ["First-innings lead", "Mat", "Won", "Drawn", "Lost", *(["Tied"] if t["ties"] else [])], rows, num={1, 2, 3, 4, *([5] if t["ties"] else [])}), right=counted(t['games'], 'game'),
        note="Every game here where both sides batted once: the side ahead after the first two innings, and how the "
             "match ended for them. A follow-on counts from the lead it was enforced on. The match page of a multi-day "
             "game says the same for its own lead.")])


def _momentum(career, ticked, mine, fits=None) -> dict:
    """Series momentum (idea 6): where a series stood and how often the side ahead went on to win it."""
    from ccstats import bigpicture as BP
    sec, ids = called(career, ticked), ids_of(career, ticked)
    rows = BP.momentum_table(career, ids)
    if not rows:
        return dict(tiles=[_tile("Series momentum", none=f"Fewer than {BP.MOMENTUM_MIN} finished series in any one spot here yet.")])
    one = next((r for r in rows if r["length"] == 3 and r["up"] == 1 and r["down"] == 0), None)
    lines = []
    if one:
        lines.append(f"In {sec}, sides 1–0 up in a 3-match series went on to win {one['won']:.0f}% of {one['series']} "
                     f"series; from 0–1 down, {one['lost']:.0f}% came back to win it.")
    level = next((r for r in rows if r["up"] == r["down"] and r["up"] > 0), None)
    if level:
        lines.append(f"Level at {level['up']}–{level['down']} in {a_an(level['length'])} {level['length']}-match series, the home side "
                     f"won {level['won']:.0f}% of {counted(level['series'], 'series')} and lost {level['lost']:.0f}%.")
    return dict(tiles=[_tile("Series momentum", lines, table(
        ["Where the series stood", "Series", "Went on to win", "Drawn", "Lost"],
        [[r["state"], r["series"], _pc(r["won"]), _pc(r["drawn"]), _pc(r["lost"])] for r in rows], num={1, 2, 3, 4}),
        note=f"Every bilateral series here played to the end: after each game but the last, where it stood, and how it "
             f"ended for the side ahead (for a level series, the home side). A spot needs {BP.MOMENTUM_MIN} series. "
             "The series tracker (Seasons → Season), the Opponent preview's series and Fixtures → Series say the same "
             "for a series in play.")])


def _rain_games(career, ticked, mine, fits=None) -> dict:
    """Rain games (idea 11)."""
    from ccstats import bigpicture as BP
    sec, ids, several = called(career, ticked), ids_of(career, ticked), len(ticked) > 1
    of = career.matches.set_index("match_id").section
    r = BP.rain_games(career, ids, list(mine))
    if not r.get("games"):
        return dict(tiles=[_tile("Rain games", none=f"No game in {sec} has been shortened or washed out by rain yet.")])
    won = (f"{r['decided']} still had a winner" + (f" ({'it was' if r['decided'] == 1 else r['rule'] if r['rule'] < r['decided'] else 'all'} decided by the rain rule)" if r["rule"] else "")) if r["decided"] else ""
    none = f"{r['no_result']} had no result" if r["no_result"] else ""
    lines = [f"{counted(r['games'], 'game')} in {sec} ({r['share']:.0f}% of them all) {'was' if r['games'] == 1 else 'were'} hit by rain" + (": " + " and ".join(x for x in (won, none) if x) if won or none else "") + ".",
             (("The side batting first won it." if r["first"] else "The side chasing won it.") if r["decided"] == 1 else
              f"Of those with a winner, the side batting first won {r['first'] or 'none'} and the side chasing {r['second'] or 'none'}." if r["decided"] else "")]
    for t, x in r["yours"].items():
        lines.append(f"{t} in rain games here: {only_these((x['W'], 'won'), (x['L'], 'lost'), (x['DT'], 'drawn or tied'), (x['NR'], 'with no result'))}.")
    games = table(["Date", *(["Competition"] if several else []), "Match", "Result"], [[x["date"], *([of[x["match_id"]]] if several else []), x["match"], x["result"]] for x in r["rows"][:40]],
                  links=[x["match_id"] for x in r["rows"][:40]])
    return dict(tiles=[_tile("Rain games", lines, right=counted(r['games'], 'game'),
                             note="A game shortened by rain is one whose scorecard shows a revised target or overs, or a "
                                  "no result; the rain rule is DLS (or the game's own). These games are left out of the "
                                  "score-to-aim-for sums and judged on their margin by the excitement rating."),
                       _tile("Every rain game here, newest first", table_=games,
                             right=f"the newest 40 of {len(r['rows'])}" if len(r["rows"]) > 40 else "")])


def _predictions(career, ticked, mine, fits=None) -> dict:
    """The prediction record (idea 5): the team ratings' chances against what happened, and your match plans."""
    from ccstats import bigpicture as BP
    sec, several = called(career, ticked), len(ticked) > 1
    p = BP.prediction_bands(career, ticked)
    tiles = []
    if not p["games"]:
        tiles.append(_tile("The chances against what happened", none="No game here with a winner yet."))
    else:
        rows = [[r["band"], r["games"], _pc(r["said"]), _pc(r["happened"])] for r in p["rows"]]
        tiles.append(_tile("The chances against what happened", [
            "The favourite (the side with the better chance before the game) "
            + (f"won {p['right']:.0f}% of the {counted(p['games'], 'game')} with a winner in {sec}." if p["games"] > 1 else
               f"{'won' if p['right'] else 'lost'} the one game with a winner in {sec}.")],
            table(["The favourite's chance", "Mat", "Said (on average)", "Happened"], rows, num={1, 2, 3}),
            note="Each game's chance is the one the site would have given before it: the team ratings as they stood, "
                 f"weighed for how well they'd predicted results in {'its own' if several else 'this'} competition up to that year. When 'said' and "
                 "'happened' are close, the chances can be trusted here."))
    each = []
    for s in ticked:
        here = career.matches[career.matches.section == s]
        sides = set(here.home) | set(here.away)
        teams = [t for t in mine if t in sides]
        each.append(BP.plan_record(career, s, teams, fit_for=fits) if teams else None)
    each = [x for x in each if x]
    if each:
        pr = {k: sum(x[k] for x in each) for k in each[0]}
        if pr:
            lines = [f"Your match plans (Opponent preview → Match plan, as it stood before each game) in your last "
                     f"{of_them(pr['games'], 'game')} here{' (up to five in each competition)' if len(each) > 1 else ''}: " + ("no call to judge." if not pr["calls"] else f"the one call {'went' if pr['hits'] else 'did not go'} its way." if pr["calls"] == 1 else f"{pr['hits']} of {pr['calls']} calls went their way.")]
            if pr["toss"]:
                lines.append(f"The toss call: {pr['toss_hits']} of {pr['toss']} followed and won.")
            if pr["score"]:
                lines.append(f"The score to make (or keep them to): reached {pr['score_hits']} of {counted(pr['score'], 'time')}.")
            tiles.append(_tile("Your match plans", lines, note="Each call as it's judged in the Inbox's 'How the plan "
                                                               "went': ✓ went the plan's way, ✗ didn't; calls with nothing "
                                                               "to judge aren't counted."))
    return dict(tiles=tiles)


# --------------------------------------------------------------------------- 22 December: month by month (7D), next landmark (13D)
def _months(career, team, season, formats, mine) -> dict:
    """One side's season, April to March, each month a pile of its matches: wins (and draws) above, defeats below."""
    from ccstats import seasonal as SN
    m = career.matches
    count = m.home.value_counts().add(m.away.value_counts(), fill_value=0)
    teams = [t for t in mine if t in count.index]
    teams += [t for t in sorted(count.index, key=lambda t: (-count[t], t)) if t not in teams]
    team = team if team in set(teams) else teams[0]
    rs = SG.results(career, team)
    year_of = SN.april_of(career)   # (a tournament goes whole to its season)
    years = sorted({int(year_of[r["id"]]) for r in rs}, reverse=True)
    label = {y: f"{y}–{str(y + 1)[2:]}" for y in years}
    y = next((k for k, v in label.items() if v == season), years[0])
    here = SG.in_played_order(career, [r for r in rs if year_of[r["id"]] == y])
    every, asked = in_order(career.matches, {r["section"] for r in here}), set(formats.split("|"))
    ticked = [s for s in every if s in asked]
    if ticked and len(ticked) < len(every):
        here = [r for r in here if r["section"] in set(ticked)]
    else:
        ticked = []
    piles: dict[str, list[dict]] = {}
    for r in here:
        piles.setdefault(r["date"][:7], []).append(r)
    months = [dict(month=k, matches=x, said=SG.said_record(x)) for k, x in sorted(piles.items())]
    margin = lambda x: (sum(r["outcome"] == "W" for r in x["matches"]) - sum(r["outcome"] == "L" for r in x["matches"]))   # noqa: E731
    name = lambda x: MONTHS[int(x["month"][5:]) - 1]   # noqa: E731
    best = max(months, key=lambda x: (margin(x), len(x["matches"])))
    worst = min(months, key=lambda x: (margin(x), -len(x["matches"])))
    clean = [name(x) for x in months if not any(r["outcome"] == "L" for r in x["matches"])]
    tell = [f"{name(best)}: {best['said']}" if margin(best) > 0 or len(months) == 1 else "none with more wins than defeats yet"]
    if margin(worst) < margin(best):
        tell.append(f"the worst, {name(worst)}: {worst['said']}")
    return dict(teams=teams, team=team, seasons=[label[k] for k in years], season=label[y], formats=every, ticked=ticked, months=months,
                record=SG.said_record(here), unbeaten=SG.listed(clean) if clean and len(clean) < len(months) else "",
                **SG.lines(f"Every match of {poss(team)} {label[y]} season (April to March), month by month: wins above the line, "
                           "defeats below it.", "; ".join(tell),
                           "Shows which part of the year went well and which didn't, and who it was against.", "Best month"))


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def _landmarks(career, ticked, what, team, order, mine, sched=None) -> dict:
    """How far each player is from the next 500 runs or 50 wickets here (ccstats/landmarks.py), in every competition ticked
    added up: batters for runs, bowlers for wickets; and for a side with a schedule the match of it they'd get there in."""
    from ccstats import ahead as AH
    from ccstats import landmarks as LM
    ups = AH.schedules(career, sched)
    sec = called(career, ticked)
    d = WF.only(career, ticked, "bat" if what == "runs" else "bowl", LM.next_landmarks(career, ids_of(career, ticked), what))
    step = LM.EVERY[what]
    sides = set(d.team)
    teams = [t for t in mine if t in sides] + sorted(sides - set(mine))
    team = team if team in set(teams) else ""
    if team:
        d = d[d.team == team]
    out = dict(what_=what, teams=[EVERY] + teams, team=team or EVERY, order=order, step=step)
    if d.empty:
        return dict(out, land_none=f"Nobody {'of ' + team + ' ' if team else ''}who has played here in the last year has "
                                   f"{'made a run' if what == 'runs' else 'taken a wicket'} in {sec} yet.")
    near = d.sort_values(["inns", "need", "total"], ascending=[True, True, False]).iloc[0]
    if order == "closest":
        d = d.sort_values(["inns", "need", "total"], ascending=[True, True, False])
    unit = lambda n: what if n != 1 else what[:-1]   # noqa: E731
    top = d.head(12)
    lead = d.sort_values("total", ascending=False, kind="stable").iloc[0]
    away = lambda r: "the next innings" if r.inns == 1 else f"about {int(r.inns)} innings"   # noqa: E731
    said = lambda r: f"{r.player}, {int(r.need)} {unit(int(r.need))} from {int(r.landmark):,} ({away(r)})"   # noqa: E731
    return dict(out, landmarks=[dict(player=r.player, team=r.team, total=int(r.total), innings=int(r.innings), start=int(r.start), landmark=int(r.landmark),
                                     need=int(r.need), inns=int(r.inns), closest=r.player == near.player,
                                     when=AH.when_said(AH.when(career, ups, r.team, r.player, ticked, what, r.need))) for r in top.itertuples()],
                land_of=len(d),
                **SG.lines(f"How far each player is from the next {step} {what} in {sec}, and about how many innings that should "
                           "take" + (", or the match of your schedule it should come in." if any(t in ups for t in set(top.team)) else "."), said(near) + (f". The leader, {said(lead)}" if lead.player != near.player else ""),
                           "Shows which landmark is coming up next, whose it is and when.", "Closest"))

"""Squad depth and the inbox, the way Football Manager shows them.

**Squad depth:** for your side in one competition, each role with who started the latest series, the backups (your
players there in the last two seasons who didn't), and the best domestic players waiting (from Scouting, their
numbers converted to this level). Each of your players has their rating out of 20 there (their attributes weighed,
see attributes.py) and their latest marks.

**Inbox:** what happened lately, newest first, one message each: a series result, the player of the series by
marks, who is struggling and who could replace them, who is knocking on the door from domestic cricket, and
milestones in sight.
"""

from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from . import attributes as AT
from . import hidden
from . import scouting as SC
from . import marks as MK
from .marks import series_key, series_marks, team_report
from .players import milestone_watch
from .records import by_played
from .stats import left_in_series, many_times, on_usual, rest_said, series_score

# (name, roles, job, the Scouting group that fills it, how many usually play)
ROLES = [("Openers", {"Opener"}, "bat", "Openers", 2),
         ("Top and middle order", {"Top order", "Middle order"}, "bat", "Top and middle order", 3),
         ("Wicketkeeper", None, "bat", "Wicketkeepers", 1),
         ("Finishers and lower order", {"Finisher", "Lower order", "Tail"}, "bat", None, 1),
         ("All-rounders", {"All-rounder"}, "both", "All-rounders", 1),
         ("Bowlers", {"Bowler"}, "bowl", "Bowlers", 4)]
KNOCKING = 0.25          # a domestic player this much better than your weakest in the role is "knocking on the door"


def _better(pct: float) -> str:
    """"35% better than", and from two and a half times on "2.7 times as good as" (the same candidate was "2.7×" in one message and "170% better" in the next, 30 December)."""
    return f"{1 + pct / 100:.1f} times as good as" if many_times(pct) else f"{pct:.0f}% better than"


def _rating(a: dict, job: str) -> float | None:
    if job == "both":
        both = [a["bat_overall"], a["bowl_overall"]]
        return round(float(np.mean([x for x in both if x is not None])), 1) if any(x is not None for x in both) else None
    one = a[f"{job}_overall"]
    return one if one is not None else a["bowl_overall" if job == "bat" else "bat_overall"]      # (listed low in the order, in the side to bowl: their bowling)


def squad_depth(career, team: str, section: str) -> dict:
    """Each role: starters (in the latest series), backups, and the best domestic players waiting."""
    own = SC.own_numbers(career, team, section)
    series, side = SC._latest_side(career, team, section)
    marks = series_marks(career)
    m = career.matches[career.matches.section == section]
    mine = marks[(marks.team == team) & marks.series.isin(set(series_key(m)))]
    # newest first in the order the series were played (as the marks and the struggling check order them)
    order = {r["series"]: i for i, r in enumerate(team_report(career, team))}
    groups = SC.shortlist(career, team, section) if section in SC.sections(career).index else {}
    placed: set = set()
    out = []

    def row(p, starts, rating, spinner=False, games=0):
        hist = mine[mine.player == p].assign(o=lambda d: d.series.map(order)).sort_values("o", kind="stable")
        return dict(player=p, starts=starts, rating=rating, spinner=spinner, marks=[round(float(x), 1) for x in hist.mark.head(3)],
                    games=games)
    for name, roles, job, group, usual in ROLES:
        if roles is None:
            who = own[own.keeper.astype(bool) & own.role.isin(SC.BATTING_ROLES)]
        else:
            who = own[own.role.isin(roles)]
        who = who[~who.index.isin(placed)]
        rows = []
        for p, r in who.iterrows():
            rows.append(row(p, p in side, _rating(AT.player(career, section, p), job), bool(r.spinner),
                            int(r.bat_matches if job != "bowl" else r.bowl_matches)))
        placed |= set(who.index)
        rows.sort(key=lambda x: (not x["starts"], -(x["rating"] or 0)))
        waiting = []
        if group and group in groups:
            # (never someone already listed for this side as a starter or backup: found on the owner's save, a Gujarat
            # Titans backup also shown as waiting to come in)
            for x in [x for x in groups[group]["picks"] if x["player"] not in own.index and x["player"] not in side][:2]:
                waiting.append(dict(player=x["player"], side=x["side"], gain=x["gain"], clears=x["clears"],
                                    bat=x["bat"], bowl=x["bowl"], raw_bat=x["raw_bat"], raw_bowl=x["raw_bowl"]))
        out.append(dict(role=name, usual=usual, starters=[x for x in rows if x["starts"]],
                        backups=[x for x in rows if not x["starts"]][:4], waiting=waiting))
    # everyone in the side is shown: anyone without a role yet (they didn't bat or bowl in the last two seasons here)
    rest = sorted(side - placed)
    if rest:
        out.append(dict(role="No role yet", usual=0, starters=[row(p, True, None) for p in rest], backups=[], waiting=[]))
    level = SC.sections(career).level.get(section, "") if section in SC.sections(career).index else ""
    pool = ("the best of the country's own players in its domestic and franchise cricket" if level == "International" else
            "the best players not under contract at another side in the league, from the league itself and the country's "
            "domestic cricket" if level == "Franchise" else
            "the best players from the country's other competitions of this kind at this level or below")
    return dict(section=section, series=series, roles=out, pool=pool)


def _result(career, team: str, ids) -> dict:
    """The team's own games in a series or tournament (a tournament holds everyone's): won and lost as a series or a
    table counts them (a super-over win is a win), the rest by kind ("1 drawn, 1 no result"), how many are still to come
    in the series, the opponent when it was one side all through, and the last game's id as played."""
    m = career.matches[career.matches.match_id.isin(ids) & ((career.matches.home == team) | (career.matches.away == team))]
    won, lost, _ = series_score(m, team)
    opp = pd.concat([m.home, m.away])
    opp = opp[opp != team]
    return dict(won=won, lost=lost, other=rest_said(m), left=left_in_series(m),
                opp=opp.iloc[0] if len(opp) and opp.nunique() == 1 else "",
                bilateral=bool((m.series_id.astype(object).fillna("").astype(str) != "").all()) and len(m) > 0,
                last=str(by_played(career, m).match_id.iloc[-1]) if len(m) else "")


PLAN_MATCHES = 5   # how the plan went: a message for each of the side's last 5 matches


def inbox(career, team: str, series: int = 8, fit_for=None) -> list[dict]:
    """The latest news for `team`, newest first: {date, kind, title, body, player, match}. `fit_for` hands the
    score-to-aim fit to "how the plan went" (matchplan.plan_review)."""
    rep = team_report(career, team)[:series]
    if not rep:
        return []
    m = career.matches.assign(series=series_key(career.matches))
    msgs = []
    advised: set = set()
    from .keep import give_way
    for i, s in enumerate(rep):
        give_way()
        ids = m[m.series == s["series"]].match_id
        g = m[m.series == s["series"]]
        section = g.section.iloc[0]
        when = str(s["end"])[:10]
        r = _result(career, team, ids)
        ended = str(career.matches.date[career.matches.match_id == r["last"]].max())[:10] if r["last"] else when       # (its last match may have been washed out: 25 December)
        if r["opp"] and r["bilateral"]:
            ahead = (r["won"] > r["lost"]) - (r["lost"] > r["won"])
            other = f" ({r['other']})" if r["other"] else ""
            # (the latest one may still be being played: it's led, never "won" after its first match, until the lead is out of reach)
            left = r["left"] if i == 0 else 0
            title = (f"{r['won']}–{r['lost']} {('level', 'up', 'down')[ahead]} v {r['opp']}" if left >= abs(r["won"] - r["lost"]) and left else
                     f"Series {('drawn', 'won', 'lost')[ahead]} {r['won']}–{r['lost']} v {r['opp']}") + (f", {left} to play" if left else "") + other
        else:
            title = f"{s['label']}: {r['won']} won, {r['lost']} lost" + (f", {r['other']}" if r["other"] else "")
        top = s["players"][0]
        msgs.append(dict(date=ended, kind="result", title=title, section=section, series=s["label"], player="",
                         match=r["last"],
                         body=f"{s['label']}. Best by marks: {top['player']} {MK.said(top['mark'])}/10 ({top['line']})."))
        # advice only for the latest series in each competition: it uses today's domestic numbers
        if section in advised:
            continue
        advised.add(section)
        give_way()
        if section not in SC.sections(career).index:         # (nothing to compare it with)
            continue
        for r in SC.replacements(career, team, section):
            pick = r["picks"][0] if r["picks"] else None
            msgs.append(dict(date=when, kind="struggling", title=r["verdict"], section=section, series=s["label"],
                             player=r["player"], match="",
                             body=f"{r['player']} ({r['role'].lower()}): {r['why']}." + (f" {r['elsewhere']}" if r["elsewhere"] else "") + (
                                 f" {pick['player']} ({pick['side']}): {pick['raw_bat'] or pick['raw_bowl']} in the last two "
                                 f"seasons, {on_usual(pick['gain'] * 100)} at this level." if pick else "")))
        for grp, v in SC.shortlist(career, team, section).items():
            for x in v["picks"][:1]:
                if x["gain"] is not None and x["gain"] >= KNOCKING:
                    msgs.append(dict(date=when, kind="knocking", title=f"{x['player']} is knocking on the door",
                                     section=section, series=s["label"], player=x["player"], match="",
                                     body=f"{x['raw_bat'] or x['raw_bowl']} for {x['side']} in the last two seasons: "
                                          f"{_better(x['gain'] * 100)} {v['weakest']}, your weakest of the "
                                          f"{grp.lower()} in {section}, even after the conversion."))
        names = {p["player"] for p in s["players"]}
        mw = milestone_watch(career, m[m.section == section].match_id)
        for r in mw[mw.player.isin(names)].head(3).itertuples():
            msgs.append(dict(date=when, kind="milestone", title=f"{r.player} needs {r.needed:,} for {r.next:,} {r.what}",
                             section=section, series=s["label"], player=r.player, match="",
                             body=f"{r.next:,} {r.what} in {section}: {r.needed:,} to go."))
    # how the plan went, after each of the side's last few matches (15 December)
    from . import matchplan as MPL
    last = career.matches[(career.matches.home == team) | (career.matches.away == team)].sort_values(["date", "match_id"]).tail(PLAN_MATCHES)
    for r in last.itertuples():
        give_way()
        try:
            pv = MPL.plan_review(career, r.match_id, team, fit_for)
        except Exception as e:  # noqa: BLE001 - one match that can't be judged never stops the news
            hidden.note(e, f"the news: how the plan went ({r.match_id})")
            pv = None
        if not pv or not pv["judged"]:
            continue
        # which calls worked and which didn't, at a glance (the owner, 18 December: "find which plans worked and which
        # failed"); every call, and how to do better, a click away on the match page
        bad = _counted([p["what"] for p in pv["points"] if p["mark"] == "✗"])
        good = _counted([p["what"] for p in pv["points"] if p["mark"] == "✓"])
        body = (f"{pv['line']}" + (f" Didn't work: {bad}." if bad else "") + (f" Worked: {good}." if good else "")
                + (" Every call, and how to do better: open the match." if bad else " Every call: open the match."))
        msgs.append(dict(date=str(r.date)[:10], kind="plan", title=f"How the plan went v {pv['opp']}: {pv['hits']} of {pv['judged']}",
                         section=r.section, series="", player="", match=r.match_id, body=body))
    rank = {"result": 0, "plan": 1, "struggling": 2, "knocking": 3, "milestone": 4}
    msgs.sort(key=lambda x: (x["date"], -rank[x["kind"]]), reverse=True)
    for x in msgs:   # the same message keeps its id from one look to the next, so read and removed ones stay so
        x["team"] = team
        x["id"] = hashlib.sha1(f"{team}|{x['date']}|{x['kind']}|{x['title']}".encode()).hexdigest()[:12]
    return msgs


def _counted(xs: list[str]) -> str:
    """["Toss", "Had to prove themselves", "Had to prove themselves"] as "Toss, Had to prove themselves ×2"."""
    n: dict[str, int] = {}
    for x in xs:
        n[x] = n.get(x, 0) + 1
    return ", ".join(f"{x} ×{k}" if k > 1 else x for x, k in n.items())

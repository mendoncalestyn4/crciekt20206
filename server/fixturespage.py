"""Fixtures (stage 4): your schedule, as the old site's Fixtures page (views/fixtures.py) shows it, with the same
engine functions and words, in the same 8 tabs: Schedule, Add matches, Change or delete, Series, Calendar, WTC race,
Milestones, Goals.

Your answers of 26 November: schedules are made only for your teams (every other team's matches come from the
scorecards by themselves); a franchise or county picks its competition, with opponents from that league; all four
ways of adding stay; a list of recent changes, each with its own undo; the old four goals plus ten new kinds;
goals suggested each season; how good the predictions are; the last time against each opponent coming up; the
tournament path. The sums are in the engine (ccstats/fixtures.py, planning.py, goals.py, winprob.py); this only turns
them into what the page shows, and changes the schedule, goals and notes in the same file the old site reads."""

from __future__ import annotations

import datetime as dt
import json
import time

import numpy as np
import pandas as pd

from ccstats import catalogue as CAT
from ccstats import fixtures as FX
from ccstats import goals as GL
from ccstats import keep as KEEP
from ccstats import planning as PLN
from ccstats import seasonal as SN
from ccstats import whatfor as WF
from ccstats import ahead as AH
from ccstats import winprob as WP
from ccstats.competitions import ordered as in_order
from ccstats.teamplay import records, wdl

from . import round9 as R9
from . import seasonboards as SB
from . import styleguide as SG
from .cache import kept
from .sent import Refused, whole
from .teampage import fmt, table
from ccstats.stats import FEW_WAYS, SLIGHT, a_an, a_day, counted, games_of, luck_size, poss
from ccstats.stats import elo_move
from ccstats.stats import num, went_to
from ccstats.stats import on_day

TABS = ["Schedule", "Add matches", "Change or delete", "Series", "Calendar", "WTC race", "Milestones", "Goals"]
VENUE_WORD = {"home": "at home", "away": "away", "neutral": "neutral venue"}
ICON = {"played": "✅", "next": "⏭", "to come": "⏳", "no scorecard": "⚠️"}
LEVEL_ICON = {"easy": "🟢", "even": "⚪", "hard": "🔴"}
BADGE = {"achieved": "✅", "missed": "❌", "on course": "🟢", "at risk": "🟠", "under way": "🔵", "to come": "⏳"}
HISTORY_KEPT = 20
# a franchise's or county's competitions and the format their matches are (your answer 3: pick the competition)
COMP_FORMAT = {**{lg: ("The Hundred" if lg == "The Hundred" else "T20") for lg in CAT.LEAGUES},
               "County Championship": "First-class", "T20 Blast": "T20", "One-Day Cup": "List A",
               "Ranji Trophy": "First-class", "Vijay Hazare Trophy": "List A", "Syed Mushtaq Ali Trophy": "T20",
               "Sheffield Shield": "First-class", "Marsh One-Day Cup": "List A", "Plunket Shield": "First-class",
               "Ford Trophy": "List A", "Super Smash": "T20"}

HOW_TO = (
    "**How to add your schedule**\n"
    "1. Open the **Add matches** tab.\n"
    "2. Pick the **opponent**, the **format**, **how many matches**, **home or away** and the **month**.\n"
    "3. Press **Add series**. Do the same for each series in your year (a World Cup goes under **Tournament**).\n"
    "4. Dates are up to you. Know them from the game's fixture list? Switch on **I know the dates** and pick each "
    "match's date from its calendar (it opens on the month and year you picked): your next match and the calendar are then exact. Leave any out and it's worked out from the "
    "match before it (shown as 'about 12 Jun'). Either way, a match takes its real date from its scorecard once "
    "it's played.\n\n"
    "Made a mistake, or the game moved a series? Open the **Change or delete** tab: every series and tournament you "
    "added has ✏️ Change and 🗑️ Delete (and every change can be undone from the list of recent changes).\n\n"
    "**Forgot something?** No problem: any match your team plays that isn't in your schedule is added by itself "
    "(marked 'auto-added'), with the rest of its series. In a tournament, the semi-final and final are added once "
    "you're through to them.")
SCHEDULE_CAPTION = (
    "A match is ticked off when the game saves its scorecard: it's matched by the two teams, the format and its place "
    "in the series, so dates don't need to be exact. Click a result for its scorecard. Home and away come from the "
    "scorecards (the side named first is at home); 📍 marks a series you put at the other venue (hover it). Mark a "
    "series neutral if it was played at a neutral ground. 🆕 Auto-added: played but not in your schedule (or more "
    "matches than you put in), so added from the scorecards with the rest of its series. In a tournament, the next "
    "knockout game (semi-final, final …) appears once you're through to it, against the winner of the other tie when "
    "that's been played. Your chance: of winning that game (hover for the draw and defeat), 🟢 easy · ⚪ even · 🔴 hard. "
    "Their form: the opponent's last 5 in that format; 👻 a bogey team (you've won 30% or less against them), 😊 a "
    "favourite opponent (70% or more). Last time: your last meeting in that format.")
TABLE_CAPTION = (
    "Change any cell, add a row at the bottom, or select rows and press delete (the bin icon). Then press **Save "
    "changes**. Month: like 'Jan 2027'. Date: only if you know it. Matches already played keep their result whatever "
    "you change here. Auto-added matches aren't in this table (they come from the scorecards); add the series here "
    "yourself to set its home or away.")


# --------------------------------------------------------------------------- the team, its opponents and formats
def _context(career, team: str) -> dict:
    m = career.matches
    all_teams = sorted(set(m.home) | set(m.away))
    national = team in FX.NATIONS
    rivals_ = {t for t in CAT.rivals(team) if t in all_teams or not (CAT.aliases(t) & set(all_teams))}
    if national:
        opps = sorted(t for t in (set(all_teams) | FX.NATIONS) if t in FX.NATIONS and t != team)
        formats = ["Test", "ODI", "T20I"]
        comps = []
    else:
        played_secs = list(m[(m.home == team) | (m.away == team)].section.unique())
        names = list(dict.fromkeys(CAT.home_sections(team) + [s for s in played_secs]))
        comps = []
        for c in names:
            here = m[m.section == c]
            f = here.format.mode().iloc[0] if len(here) else COMP_FORMAT.get(c.split(" · ")[0], "")
            if not f or f in FX.INTL:
                continue
            league = sorted((CAT.expected(c) | set(here.home) | set(here.away)) - {team})
            comps.append(dict(name=c, format=f, opponents=league or sorted(rivals_)))
        opps = sorted(rivals_) + [t for t in all_teams if t not in rivals_ and t != team]
        formats = ["T20", "The Hundred", "List A", "First-class"]
    latest = m.date.max()
    year_now = int(latest.year) if pd.notna(latest) else dt.date.today().year
    return dict(all_teams=all_teams, national=national, opponents=opps, formats=formats, competitions=comps,
                year_now=year_now, month_now=int(latest.month) if pd.notna(latest) else 1,
                years=list(range(year_now - 1, year_now + 4)), known=all_teams + [t for t in opps if t not in all_teams])


def _when(r) -> str:
    if r["status"] == "played":
        return on_day(r['played_date'])
    if r["date"]:
        return on_day(r['date'])
    if str(r.get("estimated")) == "True" and pd.notna(r.get("anchor")):
        return f"about {on_day(r['anchor'])}"
    return FX.month_label(r["month"]) or "date to come"


def _stage(r) -> str:
    s = r.get("stage")
    return s if isinstance(s, str) else ""


def _next_title(r) -> str:
    name = r["series"].replace(FX.AUTO, "").split(" · ")[0]
    if _stage(r):
        return f"{name} {_stage(r)} · " + (f"v {r['opponent']}" if r["opponent"] else "opponent to be decided")
    return (f"v {r['opponent']} · {r['format']}" if r["opponent"] else name) + (f" · match {int(r['no'])}" if r["no"] else "")


def _preview_link(career, team: str, opp: str, fmt_: str, venue: str) -> dict:
    """Where Opponent preview opens for this game: the international section for a Test, ODI or T20I, else the team's
    own section in that format (as the old site's "Full preview" button)."""
    def own():
        """The team's own latest section in this format (anybody's, when they've played none)."""
        m = career.matches
        here = m[m.format == fmt_]
        any_f = here[(here.home == team) | (here.away == team)]
        any_f = any_f if len(any_f) else here
        return any_f.sort_values("date", kind="stable").section.iloc[-1] if len(any_f) else ""
    section = SN.international_sections(career).get(fmt_, "") if fmt_ in FX.INTL else KEEP.on_career(career, ("latest_section", team, fmt_), own)
    return dict(section=section, mine=team, opp=opp, where={"home": "Home", "away": "Away"}.get(venue, "Neutral"))


def _tracked(career, sched: list[dict], team: str) -> pd.DataFrame:
    sig = json.dumps(sched, sort_keys=True, default=str)
    return kept(career, ("fx-track", team, sig), lambda: FX.tracked(career, sched, (team,)))


# --------------------------------------------------------------------------- the page
def page(career, q: dict, mine: list[str], settings) -> dict:
    """The page for one of your teams and one tab. `settings`: the career's saved settings (schedule, goals, notes,
    forecasts, recent changes)."""
    teams = list(mine)
    tab = q.get("tab", "") if q.get("tab", "") in TABS else TABS[0]
    out: dict = dict(tabs=TABS, tab=tab, teams=teams, team="", how_to=HOW_TO, none="")
    if not teams:
        out["none"] = ("Pick the teams you play as first (Settings → Your teams): your schedule is made for your own "
                       "teams; every other team's matches come from the scorecards by themselves.")
        return SG.clean(out)
    team = q.get("team", "") if q.get("team", "") in teams else teams[0]
    out["team"] = team
    sched = list(settings.fixtures) if settings else []
    goals = GL.as_named_now(career, settings.goals) if settings else []
    notes = dict(settings.notes) if settings else {}
    saved_fc = dict(settings.forecasts) if settings else {}
    tracked = _tracked(career, sched, team)
    mine_rows = tracked[tracked.team == team] if len(tracked) else tracked
    ctx = _context(career, team)
    out.update(national=ctx["national"], scheduled_any=any(r.get("team") == team for r in sched),
               formats=ctx["formats"], competitions=ctx["competitions"], opponents=ctx["opponents"],
               years=ctx["years"], year_now=ctx["year_now"], month_now=ctx["month_now"],
               tournaments=FX.TOURNAMENTS, tournament_format=FX.TOURNAMENT_FORMAT,
               history=_history(settings, team), hosts_saved=dict(settings.hosts or {}) if settings else {},
               countries=_countries(career))
    body = {"Schedule": lambda: _schedule(career, team, tracked, mine_rows, sched, notes, out["scheduled_any"], ctx),
            "Add matches": lambda: {},
            "Change or delete": lambda: _change(career, team, tracked, sched, ctx),
            "Series": lambda: _series(career, team, tracked, notes, saved_fc, goals, q.get("section", "")),
            "Calendar": lambda: _calendar(career, team, q, sched),
            "WTC race": lambda: _wtc(career, team, tracked),
            "Milestones": lambda: _milestones(career, team, tracked, mine_rows),
            "Goals": lambda: _goals(career, team, tracked, goals, ctx)}[tab]
    import json
    # the tab is kept with the career and your schedule, goals, notes and forecasts as they are: a second look, or
    # the background getting-ready's answer, comes at once; any change to them is a new key, so never out of date
    sig = json.dumps([sched, goals, sorted(notes.items()), saved_fc, out["history"], q.get("season", ""), q.get("section", "")],
                     sort_keys=True, default=str)
    try:
        out["body"] = body() if tab in ("Add matches",) else kept(career, ("fixtures", team, tab, sig), body)
    except Exception as e:  # noqa: BLE001 - a part that can't be shown never breaks the rest of the page
        out["body"] = dict(missing=f"Couldn't be worked out ({type(e).__name__}: {e}).")
    return SG.clean(out)


def new_forecasts(career, settings, team: str) -> dict:
    """The forecasts to keep for the team's series that haven't started (made once, before ball one)."""
    sched = list(settings.fixtures) if settings else []
    tracked = _tracked(career, sched, team)
    return PLN.take_forecasts(career, tracked, team, dict(settings.forecasts) if settings else {})


def _history(settings, team: str) -> list[dict]:
    rows = [h for h in (getattr(settings, "fixture_changes", None) or []) if h.get("team") == team]
    return [dict(id=h["id"], what=h["what"], at=h.get("when", "")) for h in reversed(rows)]


# --------------------------------------------------------------------------- Schedule
def _schedule(career, team, tracked, mine_rows, sched, notes, scheduled_any, ctx) -> dict:
    out: dict = {}
    if mine_rows is None or mine_rows.empty:
        out["empty"] = f"No schedule for {team} yet."
        out["preview_any"] = _preview_any(career, team, mine_rows, ctx)
        return out
    if not scheduled_any:
        out["info"] = (f"Nothing scheduled for {team} yet, so these are the matches of their latest season, added "
                       "from the scorecards. Add what's coming on the **Add matches** tab to see it here too.")
    sm = FX.summary(tracked, team)
    rec, nx = sm["record"], sm["next"]
    out["kpis"] = [["Played", f"{sm['played']} of {sm['total']}"],
                   ["Won–drawn–lost" if rec["D"] else "Won–lost", wdl(dict(won=rec["W"], drawn=rec["D"], lost=rec["L"], tied=rec["T"], no_result=rec["NR"]))],
                   ["To come", f"{sm['to_come']}"],
                   ["Next", f"v {nx['opponent']}" if nx is not None and nx["opponent"] else
                    (_stage(nx) or nx["series"].replace(FX.AUTO, "").split(" · ")[0]) if nx is not None else "–"]]
    issues = PLN.check(career, sched, tracked, team)
    out["check"] = [dict(text=x["text"], series=x["series"], kind=x["kind"],
                         fix=("delete" if x["fix"].get("delete") else "fix") if x["fix"] else "") for x in issues]
    out["check_ok"] = bool(scheduled_any and not issues)
    if nx is not None:
        nfmt, nopp, nven = nx["format"], nx["opponent"], nx["venue"]
        card = dict(title=_next_title(nx), venue=VENUE_WORD.get(nven, ""), when=_when(nx), opponent=nopp or "",
                    note=notes.get(f"series::{team}::{nx['series']}", ""))
        if nopp:
            ids = FX.format_ids(career, team, nfmt)
            p = WP.predict(career, ids, team, nopp, nven if nven in ("home", "away") else "neutral")
            card["chance"] = dict(win=round(p["win"]), draw=round(p["draw"]), lose=round(p["lose"]), multi=bool(p["multi"]))
            card["form"] = PLN.form(career, nopp, nfmt)
            card["rivalry"] = _rivalry_text(career, team, nopp, nfmt)
            card["streaks"] = PLN.streaks(career, team, nopp, nfmt, nven)
            card["battles"] = FX.key_battle(career, team, nopp, nfmt)
            card["preview"] = _preview_link(career, team, nopp, nfmt, nven)
            card["last"] = _last(career, team, nopp, nfmt)
        out["next"] = card
    out["preview_any"] = _preview_any(career, team, mine_rows, ctx)
    if sm["missing"]:
        out["missing_warn"] = (f"⚠️ {sm['missing']} fixture{'s' if sm['missing'] != 1 else ''} should have been played by "
                               "now but no scorecard matches. Check the month and opponent in the table below, or "
                               "whether the game saved the scorecard.")
    ch = PLN.chances(career, tracked, team)
    chance_of = {(r.series, int(r.no)): r for r in ch.itertuples()}
    form_of: dict = {}
    last_shown: set = set()
    f = career.matches[(career.matches.stage == "Final") & ((career.matches.home == team) | (career.matches.away == team))]
    finals_won = {i for i, w, t in zip(f.match_id, f.winner, f.tiebreak_winner) if went_to(w, t) == team}
    rows = []
    for _, r in mine_rows.iterrows():
        stage = _stage(r)
        res, rid = "", None
        if r["status"] == "played":
            res, rid = f"{r['outcome']} · {r['result']}", r["match_id"]
        elif stage:
            res = f"{stage} to come"
        elif r["kind"] == "tournament":
            gl_ = int(r["games_left"]) if pd.notna(r.get("games_left")) and r.get("games_left") else 0
            res = f"{gl_} game{'s' if gl_ != 1 else ''} planned" if gl_ else "games to come"
        no = (f"{int(r['no'])}" if r["no"] else "") + (f" · {stage}" if stage else "")
        if stage == "Final" and r["status"] == "played" and r["match_id"] in finals_won:
            no += " 🏆"
        venue_note = ""
        if str(r.get("venue_fixed")) == "True":
            planned, real = VENUE_WORD.get(r.get("venue_planned", ""), ""), VENUE_WORD.get(r["venue"], "")
            venue_note = (f"You put this series {planned}, but its scorecards show {team} {real}: the scorecards are "
                          f"used. Change Home/away in the table on the Change or delete tab to match.")
        opp = r["opponent"] if r["kind"] == "tournament" else ""
        if r["kind"] == "tournament" and stage and not opp and r["status"] != "played":
            opp = "to be decided"
        row = dict(icon=ICON.get(r["status"], ""), status=r["status"], series=r["series"].replace(FX.AUTO, ""),
                   auto=str(r.get("auto")) == "True", badge=r["opponent"] if r["kind"] == "match" and r["opponent"] else "",
                   venue_note=venue_note, venue_real=VENUE_WORD.get(r["venue"], "") if venue_note else "",
                   no=no, opponent=opp, when=_when(r), result=res, id=rid)
        k_ = (r["series"], int(r["no"] or 0))
        if r["status"] in ("next", "to come") and k_ in chance_of:
            x = chance_of[k_]
            row["chance"] = dict(win=round(x.win), draw=round(x.draw), lose=round(x.lose), level=x.level,
                                 icon=LEVEL_ICON[x.level])
            fk = (x.opponent, x.format)
            if fk not in form_of:
                rv = PLN.rivalry(career, team, x.opponent, x.format)
                form_of[fk] = dict(form=PLN.form(career, x.opponent, x.format),
                                   rivalry=(dict(kind=rv["kind"], icon="👻" if rv["kind"] == "bogey" else "😊",
                                                 tip=f"{'Bogey team' if rv['kind'] == 'bogey' else 'Favourite opponent'}: "
                                                     f"{team} are {rv['text']} against them") if rv else None),
                                   last=_last(career, team, x.opponent, x.format))
            row.update({k: v for k, v in form_of[fk].items() if k != "last"})
            if fk not in last_shown:     # the last meeting once, by the first game against them
                last_shown.add(fk)
                row["last"] = form_of[fk]["last"]
        rows.append(row)
    out["rows"] = rows
    out["caption"] = SCHEDULE_CAPTION
    out["outlook"] = _outlook(career, team, tracked)
    return out


def _last(career, team, opp, fmt_) -> dict | None:
    lm = PLN.last_meeting(career, team, opp, fmt_)
    if not lm:
        return None
    bits = []
    if lm["top"]:
        bits.append(f"top score {lm['top']['player']} {lm['top']['runs']}")
    if lm["best"]:
        bits.append(f"best bowling {lm['best']['player']} {lm['best']['wickets']}/{lm['best']['runs']}")
    return dict(id=lm["match_id"], date=on_day(lm['date']), outcome=lm["outcome"],
                result=lm["result"], text=f"{on_day(lm['date'])}: {lm['result']}"
                + (f" ({'; '.join(bits)})" if bits else ""),
                players=[x["player"] for x in (lm["top"], lm["best"]) if x])


def _rivalry_text(career, team, opp, fmt_) -> str:
    rv = PLN.rivalry(career, team, opp, fmt_)
    if not rv:
        return ""
    games = FX.plural(fmt_, 2).split(" ", 1)[1]
    return (f"👻 **Bogey team:** {team} are {rv['text']} against them in {games}" if rv["kind"] == "bogey" else
            f"😊 **Favourite opponent:** {team} are {rv['text']} against them in {games}")


def _preview_any(career, team, mine_rows, ctx) -> dict | None:
    m = career.matches
    todo = mine_rows[mine_rows.status.isin(["next", "to come"]) & (mine_rows.opponent.fillna("") != "")] \
        if mine_rows is not None and len(mine_rows) else None
    sched_o = list(dict.fromkeys(todo.opponent)) if todo is not None and len(todo) else []
    national = ctx["national"]
    rivals_ = set(CAT.rivals(team))
    pool = set(ctx["all_teams"]) | (FX.NATIONS if national else rivals_)
    if national:
        pool &= FX.NATIONS
    rest = sorted(pool - set(sched_o) - {team})
    opts = [t for t in sched_o if t != team] + rest
    if not opts:
        return None
    formats = ctx["formats"]
    defaults = {}
    last_ = m[((m.home == team) | (m.away == team)) & m.format.isin(formats)].sort_values("date", kind="stable")
    latest = last_.format.iloc[-1] if len(last_) else formats[0]
    for o in opts:
        their = todo[todo.opponent == o] if todo is not None and len(todo) else None
        f = their.format.iloc[0] if their is not None and len(their) else latest
        v = their.venue.iloc[0] if their is not None and len(their) else ""
        defaults[o] = dict(format=f if f in formats else formats[0], venue=v)
    links = {o: {f: _preview_link(career, team, o, f, defaults[o]["venue"] if defaults[o]["format"] == f else "")
                 for f in formats} for o in opts}
    return dict(options=opts, scheduled=sched_o, formats=formats, defaults=defaults, links=links)


def _outlook(career, team, tracked) -> dict | None:
    ch_all = PLN.coming(career, tracked, team)            # (a tournament whose opponents aren't known yet is a season ahead too)
    if ch_all.empty:
        return None
    dated = ch_all.anchor[ch_all.anchor.map(lambda x: pd.notna(x) and x.year < 2200).astype(bool)]
    today = SN.april_year(career.matches.date.max())
    sy = max(SN.april_year(dated.min()), today) if len(dated) else today          # (never a season that's over)
    start, end = pd.Timestamp(year=sy, month=4, day=1), pd.Timestamp(year=sy + 1, month=4, day=1)
    pr = PLN.projection(career, tracked, team, start, end)
    ch = pr["chances"]
    n = pr["left"] + pr["unknown"]
    if not n:
        return None
    out = dict(title=f"The road ahead · {sy}–{str(sy + 1)[-2:]}", left=f"{counted(n, 'match')} left", road=SB.road(career, team, tracked, sy, pr))      # 58A
    tough = PLN.toughest_run(ch)
    if tough and tough["hard"]:
        rr = tough["rows"]
        what = ", ".join(f"v {r.opponent} ({r.format} {int(r.no)})" for r in rr.itertuples())
        spell = " to ".join(dict.fromkeys((rr.when.iloc[0], rr.when.iloc[-1])))            # ("Sep 2039", not "Sep 2039 to Sep 2039")
        out["tough"] = (f"**Toughest run:** {what} ({spell}): your chance of winning "
                        f"averages {rr.win.mean():.0f}%.")
    hardest = ch.iloc[int(np.argmin(ch.win.to_numpy()))] if len(ch) else None
    out.update(SG.lines("Every series you have left this season, in the month it starts: a ball for each match, green easy (you win 60% or more of those with a winner), grey even, red hard (40% or less), "
                        "and your chance of winning each.",
                        f"v {hardest.opponent} ({hardest.when}), {hardest.win:.0f}% to win" if hardest is not None else "",
                        "Shows which matches to rest players for and which to go all out in. In a Test the draws are left out of easy and hard, so a 35% chance with many draws can still be even. Each "
                        "chance is the same one Opponent preview gives (Elo ratings; form, head to head and venue as far as they help), "
                        "weighed by how well the ratings have predicted results in each competition in your career.",
                        best_label="Hardest"))
    bf = pr["by_format"]
    if bf:
        out["by_format"] = table(["Format", "Record so far", "Left", "Heading for"],
                                 [[f_, now_, v["left"], then] for (f_, v), now_, then in zip(bf.items(), records([dict(v, tied=0, no_result=0) for v in bf.values()]),
                                                                                             records([dict(won=round(v["exp_won"]), drawn=round(v["exp_drawn"]), lost=round(v["exp_lost"]), tied=0, no_result=0) for v in bf.values()]))], num=[2])
    out["caption"] = ("Heading for: your record so far plus each match left counted by its chance (so it can say 9–5 "
                      "when every match left is close). Likely wins: 8 times in 10 the season ends inside this range."
                      + (f" {pr['unknown']} tournament game{'s' if pr['unknown'] != 1 else ''} with no opponent yet "
                         + ("counts" if pr["unknown"] == 1 else "count") + f" at your usual in that format (your last {PLN.USUAL} matches)." if pr["unknown"] else ""))
    return out


# --------------------------------------------------------------------------- Change or delete
def _change(career, team, tracked, sched, ctx) -> dict:
    items = FX.schedule_items(sched, team)
    status: dict = {}
    if len(tracked):
        for sr, g in tracked[tracked.team == team].groupby("series"):
            status[sr] = (int((g.status == "played").sum()), len(g))
    rows = []
    for it in items:
        played, total = status.get(it["series"], (0, it["n"]))
        when = (on_day(it["date"]) if it["date"] else FX.month_label(it["month"])) or "no month"
        rows.append(dict(series=it["series"], kind=it["kind"], icon="🏆" if it["kind"] == "tournament" else "🏏",
                         played=played, total=total, when=when, venue=it["venue"],
                         venue_word=VENUE_WORD.get(it["venue"], ""), opponent=it["opponent"], format=it["format"],
                         n=int(it["n"]), month=it["month"], date=it["date"], dates=list(it.get("dates") or []),
                         games=int(it.get("games") or 0)))
    mine_fx = [r for r in sched if r["team"] == team]
    grid = [dict(id=str(r.get("id", "")), series=str(r.get("series", "")), opponent=str(r.get("opponent", "")),
                 format=str(r.get("format", "")), no=int(r.get("no") or 0), venue=str(r.get("venue", "")),
                 month=FX.month_label(r.get("month", "")), date=str(r.get("date", "")),
                 games=int(r.get("games") or 0)) for r in mine_fx]
    return dict(items=rows, none="" if items else (f"Nothing added for {team} yet. Add a series or tournament on the "
                                                   "**Add matches** tab; it shows here to change or delete."),
                table=grid, table_caption=TABLE_CAPTION, table_opponents=[""] + [t for t in ctx["known"] if t != team],
                table_formats=FX.FORMATS)


# --------------------------------------------------------------------------- Series
def _momentum(career, team, s) -> str:
    """How often sides in this series' spot went on to win it (round 8, idea 6; Insights → Series momentum)."""
    from ccstats import bigpicture as BP
    try:
        length = int(s.get("total") or 0)
    except (TypeError, ValueError):
        return ""
    if not length or s["won"] == s["lost"]:
        return ""
    ids = FX.format_ids(career, team, s["format"])
    return kept(career, ("momentum_line", "fx", s["format"], length, s["won"], s["lost"], team),
                lambda: BP.momentum_line(career, ids, length, int(s["won"]), int(s["lost"]), team))


def _scenes(career, team, s) -> dict | None:
    """A series' matches as scenes (43B): styleguide.series_of's, for a series of the schedule that has begun."""
    ids = [x for x in s["rows"].match_id if x]
    sid = set(career.matches.series_id[career.matches.match_id.isin(ids)]) - {""}
    if len(sid) != 1:
        return None
    x = SG.series_of(career, sid.pop(), team)
    return {k: x[k] for k in ("id", "section", "team", "opp", "story", "matches", "progress", "stars", "decider", "lines")}


def _series(career, team, tracked, notes, saved_fc, goals, asked="") -> dict:
    groups = FX.series_groups(tracked, team) if len(tracked) else []
    out: dict = dict(none="" if groups else "Add a series on the Add matches tab to see its chances, preview and report here.")
    live = [s for s in groups if s["state"] == "under way"]
    coming = [s for s in groups if s["state"] == "to come"]
    done = [s for s in groups if s["state"] == "done"]
    out["live"] = []
    for s in live:
        o = FX.series_outlook(career, team, s)
        lead = ("level" if s["won"] == s["lost"] else f"{team} lead" if s["won"] > s["lost"] else f"{s['opponent']} lead")
        out["live"].append(dict(series=s["series"], opponent=s["opponent"], lead=f"{lead} {max(s['won'], s['lost'])}–{min(s['won'], s['lost'])}"
                                + (f" ({', '.join(even)})" if (even := [f"{s[k]} {word}" for k, word in (("drawn", "drawn"), ("tied", "tied"), ("no_result", "no result")) if s[k]]) else ""), left=o["left"],
                                need=o["need"].capitalize(), odds=_odds(o), scorelines=_scorelines(o),
                                extras=_extras(career, team, s, notes, goals), momentum=_momentum(career, team, s), scenes=_scenes(career, team, s)))
    out["tournaments"] = []
    for tu in PLN.tournaments_under_way(career, tracked, team):
        name = tu["series"].replace(FX.AUTO, "").split(" · ")[0]
        x = dict(name=name, record=f"{tu['won']}–{tu['lost']} from {tu['played']} game{'s' if tu['played'] != 1 else ''}",
                 next=(f"next: {tu['next_stage']}" + (f" v {tu['next_opponent']}" if tu["next_opponent"] else ""))
                 if tu["next_stage"] else "")
        path = PLN.tournament_path(career, team, tu["event"], tu["season"], known=AH.known_games(career, AH.of(career, tracked), tu["event"], tu["season"]))
        if path:
            x["path"] = _path_text(team, path)
        elif tu["next_stage"]:
            x["over"] = f"Through to the {tu['next_stage'].lower()}: the league is over."
        out["tournaments"].append(x)
    out["coming"] = []
    for s in coming[:3]:
        o = FX.series_outlook(career, team, s)
        fh = FX.form_and_h2h(career, team, s["opponent"], s["format"])
        h = fh["h2h"]
        watch = []
        for side in (team, s["opponent"]):
            pw = FX.players_to_watch(career, side, s["format"])
            watch.append(dict(team=side, matches=pw["matches"], bat=[[p, int(v)] for p, v in pw["bat"].items()],
                              bowl=[[p, int(v)] for p, v in pw["bowl"].items()]))
        ids_ = FX.format_ids(career, team, s["format"])
        pb, pw_ = R9.picks(career, ids_, team, s["opponent"])
        good, doubt = (list(dict.fromkeys([*pb[pb["mark"] == k].player, *pw_[pw_["mark"] == k].player])) for k in ("pick", "think"))
        out["coming"].append(dict(
            series=s["series"], opponent=s["opponent"], format=s["format"], odds=_odds(o), scorelines=_scorelines(o),
            form={team: fh["form"][team], s["opponent"]: fh["form"][s["opponent"]]},
            h2h=f"head to head {wdl(h)}" if h["played"]
            else "never met in this format", watch=watch, battles=FX.key_battle(career, team, s["opponent"], s["format"]),
            pick=good, think=doubt, nobody=not good and not doubt and (not pb.empty or not pw_.empty),
            extras=_extras(career, team, s, notes, goals), preview=_preview_link(career, team, s["opponent"], s["format"], s["venue"])))
    fc_ = PLN.forecast_check(tracked, team, saved_fc) if done else []
    if fc_:
        right_, exact_ = sum(x["right"] for x in fc_), sum(x["exact"] for x in fc_)
        out["forecasts"] = (f"**🔮 Forecasts made before ball one:** the favourite was right in {right_} of {len(fc_)} "
                            "series" + (f", and the exact score came up {exact_} time{'s' if exact_ != 1 else ''}" if exact_
                                        else "") + ".")
    fc_by = {x["series"]: x for x in fc_}
    out["done"] = []
    for s in reversed(done):
        rep = FX.series_report(career, s, team)
        if not rep:
            continue
        x = dict(series=s["series"], title=f"{s['series']} · " + (f"{s['won']}–{s['drawn']}–{s['lost']}" if s["drawn"] else f"{s['won']}–{s['lost']}"),
                 result=rep["result"], span=f"{on_day(rep['first'], '%b')} to {on_day(rep['last'])}")
        f = fc_by.get(s["series"])
        if f:
            f_ = f["forecast"]
            x["forecast"] = (f"🔮 Forecast before ball one ({f_.get('made', '')}): {team} {f_['win']:.0f}%"
                             + (f" · level {f_['draw']:.0f}%" if f_.get("draw", 0) >= 0.5 else "")
                             + f" · {s['opponent']} {f_['lose']:.0f}%" + (f", likeliest {f_['likely']}" if f_.get("likely") else "")
                             + f". Result {f['result']}: " + ("✅ the favourite won" if f["right"] else "❌ an upset")
                             + (", exact score ✓" if f["exact"] else "") + ".")
        if rep["pos"] is not None:
            p = rep["pos"]
            x["pos"] = dict(player=p.player, team=p.team, text=WF.did(WF.jobs(career, rep["matches"].section.iloc[0]).get(p.player), p.runs, p.wickets, "many"))
        x["top_bat"] = [[pl, tm, int(v)] for (pl, tm), v in rep["top_bat"].items()]
        x["top_bowl"] = [[pl, tm, int(v)] for (pl, tm), v in rep["top_bowl"].items()]
        bits = []
        if rep["best_bat"] is not None:
            b = rep["best_bat"]
            bits.append(f"Best innings: {b.player} {b.runs}{'' if b.out else '*'} ({b.balls})")
        if rep["best_bowl"] is not None:
            b = rep["best_bowl"]
            bits.append(f"best bowling: {b.player} {b.wickets}/{b.runs}")
        for t_, (a, b) in rep["elo"].items():
            bits.append(f"{t_} Elo {elo_move(a, b)}")
        x["bits"] = " · ".join(bits)
        x["records"] = list(rep["records"][:4])
        x["milestones"] = list(rep["milestones"][:4])
        x["matches"] = [dict(id=r.match_id, date=on_day(r.date, '%b')) for r in rep["matches"].itertuples()]
        x["review"] = _review(career, team, rep["matches"].match_id)
        x["scenes"] = _scenes(career, team, s)
        out["done"].append(x)
    out["predictions"] = _predictions(career, team, asked)
    return out


def _odds(o) -> dict:
    return dict(A=round(o["odds"]["A"]), B=round(o["odds"]["B"]), level=round(o["odds"].get("level", 0.0)),
                show_level=o["odds"].get("level", 0.0) >= 0.5)


def _scorelines(o) -> str:
    return ", ".join(f"{a}–{b} ({v:.0f}%)" for (a, b), v in list(o["scorelines"].items())[:4])


def _path_text(team, p) -> dict:
    where = f"{p['group']}" if p["group"] else "the table"
    lines = [f"{p['position']}{_th(p['position'])} of {p['of']} in {where} with {p['points']:g} point{'s' if p['points'] != 1 else ''}, "
             f"{p['left']} {p['stage'] or 'league'} game{'s' if p['left'] != 1 else ''} left; the top {p['places']} go through{' to the ' + p['onto'] if p['onto'] else ''}."]
    ch = (f"Chance of the {p['onto']} **{p['next']:.0f}%** · of the knockouts **{p['playoffs']:.0f}%**" if p["onto"] else f"Chance of the knockouts **{p['playoffs']:.0f}%**")
    if np.isfinite(p["title"]):
        ch += f" · of winning it **{p['title']:.0f}%**"
    lines.append(ch + ".")
    if p["need"] is not None:
        lines.append(("Already as good as through: through in 9 runs of 10 or more whatever happens."
                      if p["need"] == 0 else
                      f"**What you need:** win {p['need']} of the {num(p['left'])} game{'s' if p['left'] != 1 else ''} left to be "
                      "through 9 times in 10."))
    elif p["left"]:
        lines.append("Even winning every game left isn't sure to be enough: it depends on the other results.")
    if p["likely"]:
        lines.append("Likeliest to be there with you: " + ", ".join(f"{x['team']} ({x['chance']:.0f}%)" for x in p["likely"]) + ".")
    return dict(lines=lines, by_wins=[[x["wins"], round(x["chance"])] for x in p["by_wins"]],
                caption="From the same 4,000 runs of the rest of the league as the chances (team ratings, the "
                        "competition's own points and knockout format): how often you go through with each number of "
                        "wins from your games left.")


def _th(n: int) -> str:
    from ccstats.stats import ordinal
    return ordinal(n)[len(str(n)):]


def _extras(career, team, s, notes, goals) -> dict:
    """Past series with them, records in reach, conditions where it's played, who travels well, your note, and
    making it a goal (the old site's "More" box)."""
    opp, fmt_ = s["opponent"], s["format"]
    games = FX.plural(fmt_, 2).split(" ", 1)[1]
    host = opp if s["venue"] == "away" else team if s["venue"] == "home" else None
    out: dict = {}
    h = PLN.series_history(career, team, opp, fmt_)
    done_ = [r for r in h["rows"] if r["result"] != "under way"]
    out["past_title"] = f"📜 {team} v {opp}: past {fmt_} series"
    if done_:
        out["past"] = [f"{r['start']:%b %Y} · {VENUE_WORD.get(r['venue'], r['venue'])} · **{r['result']}** {r['score']}"
                       for r in done_[-5:]]
        line = f"Series: won {h['won']}, lost {h['lost']}" + (f", drawn {h['drawn']}" if h["drawn"] else "")
        if s["venue"] == "away" and h["away"]["series"]:
            line += f" · in {opp}: won {h['away']['won']} of {h['away']['series']}"
        out["past_line"] = line + "."
    else:
        out["past_none"] = "No series between them in this format yet: this is the first."
    out["records"] = PLN.series_records(career, team, opp, fmt_, int(s["total"]))[:5]
    if host:
        cd = PLN.conditions(career, host, fmt_)
        if cd:
            th, ev = cd["there"], cd["everywhere"]
            rows_ = [["Games", th["games"], ev["games"]],
                     ["First-innings score", fmt(th["first"], 0), fmt(ev["first"], 0)],
                     ["Batting first wins", fmt(th["bat_first_win"], 0) + "%", fmt(ev["bat_first_win"], 0) + "%"],
                     ["Runs per wicket", fmt(th["runs_per_wicket"], 1), fmt(ev["runs_per_wicket"], 1)]]
            if th["multi"]:
                rows_.append(["Drawn", fmt(th["draws"], 0) + "%", fmt(ev["draws"], 0) + "%"])
            out["conditions_title"] = f"🌍 {games} in {host} (their home games) against everywhere"
            out["conditions"] = table(["", f"In {host}", "Everywhere"], rows_, num=[1, 2])
            # (the two ways beside each other, as everywhere: from five won games on, and by more than luck makes. Until 31 December a Test ground with 30% won batting first, 30% batting second and
            #  the rest drawn said "Chase if you win the toss", and one game more either way of three decided it)
            w, lo = th["won_first"], th["won_second"]
            if w + lo:
                sure = w + lo >= FEW_WAYS and luck_size(w, w + lo, lo, w + lo) >= SLIGHT
                other = "bowling first" if th["multi"] else "chasing"
                out["toss"] = ((f"{'Bat first' if w > lo else other.replace('ing', '').capitalize() if th['multi'] else 'Chase'} if you win the toss: " if sure else "Toss matters little: " if w + lo >= FEW_WAYS else "Too early to say for the toss: ")
                               + f"batting first has won {counted(w, 'game')} there, {other} {lo:,}.")
        else:
            out["conditions_none"] = f"Not enough {games} in {host} yet to say what conditions are like."
    if s["venue"] == "away":
        tv = PLN.travellers(career, team, fmt_, host=opp)
        if tv["away_games"] < 3:
            tv = PLN.travellers(career, team, fmt_)
        if len(tv["bat"]) or len(tv["bowl"]):
            out["travel_title"] = f"🧳 Who travels well · {team} {tv['label']} against at home"
            good = [dict(player=r.player, text=f"averages {fmt(r.avg_away, 1)} {tv['label']} ({fmt(r.avg_home, 1)} at home)")
                    for r in tv["bat"].head(2).itertuples() if np.isfinite(r.diff) and r.diff >= 5]
            good += [dict(player=r.player, text=f"takes wickets at {fmt(r.avg_away, 1)} {tv['label']} ({fmt(r.avg_home, 1)} at home)")
                     for r in tv["bowl"].head(2).itertuples() if np.isfinite(r.diff) and r.diff >= 3]
            worse = [dict(player=r.player, text=f"({fmt(r.avg_away, 1)} {tv['label']} v {fmt(r.avg_home, 1)})")
                     for r in tv["bat"].tail(2).itertuples() if np.isfinite(r.diff) and r.diff < -10]
            out["travel_good"], out["travel_worse"] = good, worse
            if not good and not worse:
                out["travel_none"] = "Nobody's record changes much away from home."
    out["note"] = notes.get(f"series::{team}::{s['series']}", "")
    out["is_goal"] = any(g.get("kind") == "series" and g.get("team") == team and g.get("series") == s["series"] for g in goals)
    return out


def _review(career, team, match_ids) -> dict | None:
    from ccstats import teamreport as TR
    rv = TR.series_review(career, list(match_ids), team)
    if not rv:
        return None
    pl = rv["players"]
    out = dict(use_more=[dict(player=r.player, why=r.why) for r in pl[pl.verdict == "use more"].itertuples()],
               drop=[dict(player=r.player, why=r.why) for r in pl[pl.verdict == "think about dropping"].itertuples()],
               keep=list(pl[pl.verdict == "keep"].player))
    rows_ = [["This series", f"{rv['now']['won']}–{rv['now']['lost']}", fmt(rv["now"]["rpw_for"], 1),
              fmt(rv["now"]["rpw_against"], 1)]]
    rows_ += [[e["label"], f"{e['won']}–{e['lost']}", fmt(e["rpw_for"], 1), fmt(e["rpw_against"], 1)] for e in reversed(rv["earlier"])]
    if len(rows_) > 1:
        out["table"] = table([f"{rv['format']} series", "Won–lost", "Runs per wicket made", "Runs per wicket given"],
                             rows_, num=[2, 3])
    out["caption"] = ("Use more: among your best by impact a match in this series and above their own usual level (all "
                      f"their earlier {games_of(rv['format'])}). Think about dropping: played twice or more, among your lowest and "
                      "below their usual level: a batter averaging under 20 here, or a bowler giving away a quarter more "
                      "per wicket than usual (or no wickets). A guide from the scorecards: you know their form in the nets.")
    return out


PREDICTED_MIN = 20      # games before a format can be named the one the predictions are best in, or the chances called honest


def _predictions(career, team, asked: str = "") -> dict | None:
    """How good the predictions are (your pick, 26 November), for every format together or any ticked: every match's chance as it stood
    before the match. When it says 70%, is it 70%? (45A), and the biggest surprises (45C)."""
    pr = kept(career, ("fx-predictions", team), lambda: WP.prediction_record(career, team))
    if not pr["rows"]:
        return None
    every = in_order(career.matches, WP.how_sure(career, team)["sections"])
    ticked = [x for x in every if x in str(asked).split("|")] or list(every)
    h = kept(career, ("fx-how-sure", team, tuple(ticked)), lambda: WP.how_sure(career, team, ticked))
    t = pr["total"]
    rows = [[r["format"], r["games"], r["right"], f"{r['pct']:.0f}%", r["upsets"],
             (f"{r['sure']:.0f}% of {r['sure_n']}" if r["sure_n"] else "–")] for r in pr["rows"]]
    for g in h["groups"]:
        g["name"] = f"{g['lo']}% or more" if g["hi"] == 100 else f"{g['lo']}–{g['hi']}%"
        g["tone"] = "fair" if g["luck"] >= 0.13 else "off" if g["luck"] >= 0.012 else "wrong"      # (in luck's usual reach, a little out, or too sure or not sure enough)
    # (the best of the formats with enough games to mean something: one first-class match once made "right 100% of 1 game")
    fair = [r for r in pr["rows"] if r["games"] >= PREDICTED_MIN] or [max(pr["rows"], key=lambda r: r["games"])]
    best = max(fair, key=lambda r: (r["pct"], r["games"]))
    out_of = [g for g in h["groups"] if g["tone"] != "fair"]
    if not h["groups"]:
        tell = "No game with a favourite has had a winner here yet."
    elif not out_of and h["games"] < PREDICTED_MIN:
        tell = f"Only {counted(h['games'], 'game')} with a favourite and a winner so far: too few to tell whether its chances come true as often as they should."
    elif not out_of:
        tell = "Honest all the way: in every group the favourite has won about as often as it said."
    else:
        g = min(out_of, key=lambda g: g["luck"])
        less = g["did"] < g["said"]
        tell = (f"When it said {g['name']}, the favourite won {g['right']} of {g['games']} ({g['did']:.0f}%): "
                + (("too sure there." if less else "it could have been surer there.") if g["tone"] == "wrong" else f"a little {'less' if less else 'more'} often than it said, which luck alone can do.")
                + (f" The other {counted(len(h['groups']) - len(out_of), 'group')} are about right." if len(h["groups"]) - len(out_of) > 1 else ""))
    w = h["wrong"][0] if h["wrong"] else None
    name = lambda x: f"{team if x['won'] else x['opp']} beat {x['opp'] if x['won'] else team}"   # noqa: E731
    away = lambda x: 100 - x["mine"] if x["won"] else x["mine"]   # noqa: E731
    return dict(options=list(every), ticked=ticked, team=team, games=h["games"], groups=h["groups"], wrong=h["wrong"], tell=tell, table=table(["Format", "Mat", "Favourite won", "Right", "Upsets", "When 65%+ sure"], rows, num=[1, 2, 3, 4]),
                summary=f"Over {counted(t['games'], f'{team} game')} with a favourite and a winner, the side the chance favoured won {t['right']} "
                        f"({t['pct']:.0f}%); most often in {games_of(best['format'])}, {best['pct']:.0f}% of {best['games']}.",
                lines=SG.lines(f"Every {team} game with a winner, in groups by how sure the site was of the side it favoured (across) and how often that side really won (up). On the dashed line what it says is exactly what happens; a bigger dot is more games.",
                               f"{h['right']} of {counted(h['games'], 'game')} ({h['right'] / h['games'] * 100:.0f}%)" if h["games"] else "",
                               "How far to trust the chances on this page: each game's chance is worked out exactly as the site works it out, from only the matches played before it. "
                               "Games with no winner (draws, ties, no result) and those it had at 50–50 are left out.", best_label="Called right"),
                shock=SG.lines(f"The {str(len(h['wrong'])) + f' {team} games' if len(h['wrong']) != 1 else f'one {team} game'} where the site was surest of one side and the other one won. The bar is the chance it gave each side before the game.",
                               f"{name(w)}, who had {a_an(round(away(w)))} {away(w):.0f}% chance, {SG._day(w['date'])}" if w else "", "The great upsets, for and against: click one for its scorecard.", best_label="Biggest surprise",
                               best_id=w["id"] if w else None) if w else None)


# --------------------------------------------------------------------------- Calendar, WTC race, Milestones
def _calendar(career, team, q, sched) -> dict:
    from .seasonpage import _calendar as season_calendar
    from .seasonpage import picked
    options, ticked = picked(career, team, q.get("section", ""))
    return dict(season_calendar(career, team, {"season": q.get("season", "")}, sched, None if ticked == options else tuple(ticked)), options=options, ticked=ticked)


def wtc_need(team: str, k: int, left: int) -> str:
    """What a side still needs: "England need **2 wins from 3** Tests, whichever they are", "England need to **win both Tests** they have left"; and where they're there already "England need
    **no more wins**, even if they lose both Tests they have left" (until 30 December "need **0 wins from 2** Tests")."""
    rest = "the only Test" if left == 1 else "both Tests" if left == 2 else f"all {left} Tests"
    if not k:
        return f"{team} need **no more wins**, even if they lose {rest} they have left"
    return f"{team} need **{k} win{'s' if k != 1 else ''} from {left}** Tests, whichever they are" if k < left else f"{team} need to **win {rest}** they have left"


def _wtc(career, team, tracked) -> dict:
    race = FX.wtc_race(career, tracked, team) if len(tracked) else (
        FX.wtc_race(career, FX.track(career, []), team) if team in SN.WTC_TEAMS else None)
    if race is None:
        return dict(none="No World Test Championship Tests played yet." if team in SN.WTC_TEAMS else f"{team} aren't one of the nine World Test Championship sides.")
    t = race["table"]
    out = dict(title=f"World Test Championship {race['cycle']}–{str(race['cycle'] + 2)[-2:]}",
               left=f"{team} have {race['remaining']} Test{'s' if race['remaining'] != 1 else ''} left in your schedule",
               table=table(["#", "Team", "P", "W", "L", "D", "Pts", "PCT %"],
                           [[int(i), r.team, int(r.played), int(r.won), int(r.lost), int(r.drawn), int(r.points), fmt(r.pct, 1)]
                            for i, r in zip(t.index, t.itertuples())], num=[0, 2, 3, 4, 5, 6, 7],
                           hi=[x == team for x in t.team]))          # (a yes or no for each row: the place of the row lit the first side instead of yours)
    if race["remaining"]:
        k = race["need"]
        line = (("To finish in the top two " if not race["bar_team"] else f"To finish above **{race['bar_team']}** ({race['bar']:.1f}%, the side in the top two after you) ")
                + (wtc_need(team, k, race["remaining"]) if k is not None
                   else f"{team} can't get there with the Tests left") + ". ")
        line += f"Best possible: {race['best']:.1f}%."
        if np.isfinite(race["chance"]):
            line += f" Chance of finishing in the top two: **{race['chance']:.0f}%** (projected PCT {race['expected']:.1f}%)."
        out["line"] = line
        todo = race["todo"]
        out["caption"] = ("Your Tests still to come: " + ", ".join(f"v {o} ({VENUE_WORD.get(v, '') or '?'})"
                                                                 for o, v in zip(todo.opponent, todo.venue))
                          + ". Every way they could go is counted, each Test by the ratings, as on Opponent preview, and with it what the other side "
                          "gains or loses (beating a rival drags it down). The other sides' other Tests aren't in your schedule, so apart from those "
                          "against you their percentages stay as they are now.")
    else:
        end = pd.Timestamp(year=race["cycle"] + 2, month=6, day=1)
        up = AH.rows(career, tracked, team)
        later = up[(up.section == "Tests") & up.opponent.isin(SN.WTC_TEAMS) & (up.when >= end)] if len(up) else up
        out["caption"] = (f"No Tests left in your schedule for this cycle (to May {race['cycle'] + 2}). "
                          + (f"Your next {'Test' if len(later) == 1 else f'{len(later)} Tests'} (from {later.when.min():%b %Y}) count{'s' if len(later) == 1 else ''} in the next championship, "
                             f"{race['cycle'] + 2}–{str(race['cycle'] + 4)[-2:]}." if len(later) else
                             "Add your Tests for this cycle on the Add matches tab to see what you need to reach the final."))
    return out


def _milestones(career, team, tracked, mine_rows) -> dict:
    mc = FX.milestone_countdown(career, tracked, team) if mine_rows is not None and len(mine_rows) else pd.DataFrame()
    if mc.empty:
        return dict(none="Add fixtures to see which milestones your players could reach in them.")
    within = mc[mc.within]
    return dict(title="Milestones in reach in your schedule",
                right=f"{len(within) or 'none'} in the matches you have left",
                table=table(["Player", "Format", "Next milestone", "Still needs", "Each match", "Around"],
                            [[r.player, r.format, f"{r.next:,} {r.what}", f"{r.needed:,}", fmt(r.per_match, 1),
                              r.when if r.within else f"needs about {counted(r.games_needed, 'match')}; {r.games_left} left"]
                             for r in mc.head(25).itertuples()], num=[3, 4]),
                caption="Everyone who played in your last 5 matches in the format. Each match: what to expect of them in each match your side has "
                        "left: their rate this season with their own usual mixed in, and how often they're picked. 'Around' is the match of "
                        "your schedule that gets them there: a guide, not a promise.")


# --------------------------------------------------------------------------- Goals
def _goals(career, team, tracked, goals, ctx) -> dict:
    mine_g = [g for g in goals if g.get("team") == team or g.get("kind") == "player"]
    rows = []
    for g in mine_g:
        pg = FX.goal_progress(career, tracked, g)
        rows.append(dict(id=g.get("id", ""), label=FX.goal_label(g), text=pg["text"], status=pg["status"],
                         badge=BADGE.get(pg["status"], "•"), done=round(float(min(max(pg["done"], 0.0), 1.0)), 3)))
    sugg = PLN.suggested_goals(career, tracked, team, goals) + GL.suggested(career, team, goals, tracked)
    seen, uniq = set(), []
    for g in sugg:
        k = GL._key(g)
        if k not in seen:
            seen.add(k)
            uniq.append(g)
    ch = GL.choices(career, team)
    series_opts = [s["series"] for s in FX.series_groups(tracked, team) if s["state"] in ("to come", "under way")] if len(tracked) else []          # (one that's over can't be a goal any more)
    kinds = [dict(v=k, label=v, group="Team") for k, v in FX.GOAL_KINDS.items() if k != "player"] + \
            [dict(v=k, label=v, group="Team") for k, v in GL.TEAM_KINDS.items()] + \
            [dict(v="player", label=FX.GOAL_KINDS["player"], group="Player")] + \
            [dict(v=k, label=v, group="Player") for k, v in GL.PLAYER_KINDS.items()]
    return dict(goals=rows, none="" if rows else "No goals yet. Add one below and watch its progress bar move with every match.",
                suggested=[dict(goal=g, label=FX.goal_label(g)) for g in uniq[:10]],
                kinds=kinds, series=series_opts, wtc=team in SN.WTC_TEAMS, choices=ch,
                formats=ctx["formats"], years=[str(y) for y in ctx["years"]])


# --------------------------------------------------------------------------- changes (the server saves them)
def _months(text: str) -> str:
    """'Jan 2027' or '2027-01' -> '2027-01'; '' stays ''."""
    t = str(text or "").strip()
    if not t:
        return ""
    mm = FX.RE_MON_YEAR.search(t.lower()) or FX.RE_YEAR_MON.search(t)
    if not mm:
        raise Refused(f"can't read the month '{t}' (write it like Jan 2027)")
    year, month = (int(mm.group(2)), FX._mon_num(mm.group(1))) if mm.re is FX.RE_MON_YEAR else (int(mm.group(1)), int(mm.group(2)))
    good = FX.a_month(year, month)
    if good is None:
        raise Refused(f"there's no month '{t}' (write it like Jan 2027)")
    return good


def _series_rows(team: str, b: dict) -> list[dict]:
    opp, fmt_ = str(b.get("opponent", "")), str(b.get("format", ""))
    n = whole(b.get("n"), 1, 10, "How many matches", 1)
    if not opp or fmt_ not in FX.FORMATS:
        raise Refused("Pick the opponent, the format and how many matches (1 to 10).")
    venue = str(b.get("venue", "home")).lower()
    if venue not in ("home", "away", "neutral"):
        venue = "home"
    dates = [str(d or "") for d in (b.get("dates") or [])][:n]
    for d in dates:
        if d and a_day(d) is None:
            raise Refused(f"Can't read the date '{d}'.")
    dates = [f"{a_day(d):%Y-%m-%d}" if d else "" for d in dates]
    wrong = FX.dates_in_order(dates)
    if wrong:
        raise Refused(wrong + " Put the dates in match order.")
    month = _months(b.get("month"))
    first = next((d for d in dates if d), "")
    if first:
        month = first[:7]
    if not month:
        raise Refused("Pick the month.")
    rows = FX.make_series(team, opp, fmt_, n, venue, month, dates=dates)
    comp = str(b.get("competition", ""))
    if comp:
        for r in rows:
            r["competition"] = comp
    return rows


def _countries(career) -> list[str]:
    """Every country a tournament can be hosted in: the national sides the site knows and those in the career."""
    from ccstats.competitions import COUNTRIES
    nations = set(career.matches[career.matches.level == "International"][["home", "away"]].stack())
    return sorted((set(COUNTRIES) | nations) - {"United Arab Emirates", "United States"})


def _save_hosts(settings, b: dict) -> None:
    """A tournament added or changed with its hosts picked (World Cups and the like, played with no home side):
    kept with the career under its name and the year it starts (ccstats/hosts.py), so its games count as home for the
    hosts when the scorecards arrive."""
    from ccstats import hosts as HO
    name = FX.canonical_tournament(str(b.get("name", "")).strip())
    month = str(b.get("month", ""))
    if not name or len(month) < 4 or not month[:4].isdigit():
        return
    box = dict(settings.hosts or {})
    k, hosts = HO.key(name, int(month[:4])), HO.clean(b.get("hosts"))
    if hosts:
        box[k] = hosts
    else:
        box.pop(k, None)
    settings.hosts = box


def _tournament_rows(team: str, b: dict) -> list[dict]:
    name = FX.canonical_tournament(str(b.get("name", "")).strip())
    fmt_ = str(b.get("format", ""))
    if not name or fmt_ not in FX.FORMATS:
        raise Refused("Pick the tournament and its format.")
    month = _months(b.get("month"))
    if not month:
        raise Refused("Pick the month it starts.")
    return FX.make_tournament(team, name, fmt_, month, whole(b.get("games"), 0, FX.MOST_GAMES, "How many games"))


def apply(career, settings, team: str, action: str, b: dict) -> tuple[dict, str]:
    """Make one change to the schedule, goals or a note (in `settings`, which the server then saves). Returns
    (what to send back, a short message). Every change to the schedule goes on the list of recent changes, each with
    its own undo (your answer 5)."""
    sched = list(settings.fixtures)
    before = [dict(r) for r in sched if r.get("team") == team]
    msg = ""
    hist = list(getattr(settings, "fixture_changes", None) or [])

    def record_rows(what: str):
        """A change that can touch any row: what it took away and what it put in, row by row, so undoing it leaves alone whatever was added since. (Until 31 December the whole schedule as it
        was before came back, and a series added after the table was saved went with it.)"""
        plain = lambda r: tuple(sorted((k, str(v)) for k, v in r.items()))   # noqa: E731
        after = [r for r in settings.fixtures if r.get("team") == team]
        was, now = {plain(r) for r in before}, {plain(r) for r in after}
        record(what, [], [r for r in before if plain(r) not in now])
        hist[-1]["rows"] = [str(r.get("id", "")) for r in after if plain(r) not in was]

    def record(what: str, remove, restore: list[dict]):
        hist.append(dict(id=FX.new_id(), team=team, what=what, remove=remove, restore=restore,
                         when=on_day(dt.datetime.now(), '%b %H:%M'), at=time.time()))
        del hist[:-HISTORY_KEPT * 4]   # kept for every team together; each team sees its own last 20

    if action == "add_series":
        rows = _series_rows(team, b)
        new, added = FX.merge(sched, rows)
        if not added:
            raise Refused("That series is already in the schedule.")
        settings.fixtures = new
        record(f"Added {rows[0]['series']}", [rows[0]["series"]], [])
        msg = f"Added {rows[0]['series']}"
    elif action == "add_tournament":
        rows = _tournament_rows(team, b)
        new, added = FX.merge(sched, rows)
        if not added:
            raise Refused("That tournament is already in the schedule.")
        settings.fixtures = new
        if "hosts" in b:
            _save_hosts(settings, b)
        record(f"Added {rows[0]['series']}", [rows[0]["series"]], [])
        msg = f"Added {rows[0]['series']}"
    elif action == "preview":   # what the form would add, named as it will be saved (nothing saved)
        try:
            rows = _tournament_rows(team, b) if b.get("kind") == "tournament" else _series_rows(team, b)
        except Refused as e:
            return dict(series="", n=0, given=0, wrong=str(e)), ""
        return dict(series=rows[0]["series"], n=len(rows), given=sum(bool(r["date"]) for r in rows), wrong=""), ""
    elif action == "read_lines":
        txt = str(b.get("text", ""))
        if not txt.strip():
            raise Refused("Type at least one line first, like the examples above.")
        ctx = _context(career, team)
        rows, errs = FX.parse_lines(txt, team, ctx["known"])
        return dict(will=list(dict.fromkeys(r["series"] for r in rows)), skipped=errs, rows=rows), ""
    elif action == "add_lines":
        ctx = _context(career, team)
        rows, errs = FX.parse_lines(str(b.get("text", "")), team, ctx["known"])
        if not rows:
            raise Refused("Nothing to add: " + "; ".join(errs) if errs else "Nothing to add.")
        new, added = FX.merge(sched, rows)
        settings.fixtures = new
        names = list(dict.fromkeys(r["series"] for r in rows))
        record(f"Added {len(names)} from your typed lines", names, [])
        msg = f"Added {counted(added, 'match')}"
    elif action == "change":
        old = str(b.get("series", ""))
        items = {it["series"]: it for it in FX.schedule_items(sched, team)}
        if old not in items:
            raise Refused("That series isn't in the schedule any more.")
        rows = _tournament_rows(team, b) if items[old]["kind"] == "tournament" else _series_rows(team, b)
        if items[old]["kind"] == "tournament" and "hosts" in b:
            _save_hosts(settings, b)
        others = [r for r in sched if not (r["team"] == team and r["series"] == old)]
        if any(r["team"] == team and r["series"] == rows[0]["series"] for r in others):
            raise Refused("You already have a series exactly like that in the schedule: change something, or delete one.")
        settings.fixtures = FX.replace_item(sched, team, old, rows)
        record(f"Changed: {old} is now {rows[0]['series']}", [rows[0]["series"]],
               [r for r in before if r["series"] == old])
        msg = f"Changed to {rows[0]['series']}"
    elif action == "delete":
        old = str(b.get("series", ""))
        new, gone = FX.delete_item(sched, team, old)
        if not gone:
            raise Refused("That series isn't in the schedule any more.")
        settings.fixtures = new
        record(f"Deleted: {old}", [], gone)
        msg = f"Deleted {old}"
    elif action == "delete_all":
        new, gone = FX.delete_item(sched, team)
        if not gone:
            raise Refused(f"Nothing added for {team} yet.")
        settings.fixtures = new
        n = len(FX.schedule_items(before, team))
        record(f"Deleted: {poss(team)} whole schedule ({n} items)", [], gone)
        msg = f"Deleted {poss(team)} schedule"
    elif action == "fix":
        tracked = _tracked(career, sched, team)
        issue = next((x for x in PLN.check(career, sched, tracked, team)
                      if x["series"] == b.get("series") and x["kind"] == b.get("kind") and x["fix"]), None)
        if issue is None:
            raise Refused("That's already been put right.")
        settings.fixtures = PLN.apply_fix(sched, team, issue["series"], issue["fix"])
        record_rows(f"Fixed: {issue['series']}")
        msg = f"Fixed: {issue['series']}"
    elif action == "save_table":
        new_rows, bad = [], []
        for i, r in enumerate(b.get("rows") or []):
            if not str(r.get("series") or "").strip() and not str(r.get("opponent") or "").strip():
                continue
            try:
                month = _months(r.get("month", ""))
                no, games = whole(r.get("no"), 0, FX.MOST_GAMES, "the match number"), whole(r.get("games"), 0, FX.MOST_GAMES, "how many games")
            except Refused as e:
                bad.append(f"row {i + 1}: {e}")
                continue
            date = str(r.get("date") or "")
            if date:
                if a_day(date) is None:
                    bad.append(f"row {i + 1}: can't read the date '{date}'")
                    continue
                date = f"{a_day(date):%Y-%m-%d}"
            f_ = str(r.get("format") or "")
            if f_ not in FX.FORMATS:
                f_ = _context(career, team)["formats"][0]
            rid = str(r.get("id") or "") or FX.new_id()
            venue = str(r.get("venue") or "")
            new_rows.append(dict(id=rid, team=team, series=str(r.get("series") or "").strip() or
                                 FX.series_label(str(r.get("opponent") or ""), f_, 1, venue, month, date),
                                 opponent=str(r.get("opponent") or ""), format=f_, no=no,
                                 venue=venue if venue in ("home", "away", "neutral") else "", date=date,
                                 month=month or (date[:7] if date else ""), games=games))
        if bad:
            raise Refused("Not saved: " + "; ".join(bad))
        settings.fixtures = [r for r in sched if r["team"] != team] + new_rows
        record_rows("Saved the match-by-match table")
        msg = "Schedule saved"
    elif action == "undo":
        hid = str(b.get("id", ""))
        h = next((x for x in hist if x["id"] == hid and x["team"] == team), None)
        if h is None:
            raise Refused("That change can't be undone any more.")
        ids = set(h.get("rows") or []) - {""}
        keep = [r for r in sched if not (r.get("team") == team and (h["remove"] == "*" or r.get("series") in set(h["remove"]) or str(r.get("id", "")) in ids))]
        settings.fixtures = FX.merge(keep, [dict(r) for r in h["restore"]])[0]          # (a series deleted, added again and its deletion undone: there once, not twice)
        hist = [x for x in hist if x["id"] != hid]
        same = lambda rows: sorted(json.dumps(r, sort_keys=True, default=str) for r in rows)   # noqa: E731
        msg = f"Undone: {h['what']}" if same(settings.fixtures) != same(sched) else f"Nothing of it was left to undo: {h['what']}"
    elif action == "note":
        text = str(b.get("text", "")).strip()[:300]
        key = f"series::{team}::{b.get('series', '')}"
        notes = dict(settings.notes)
        if text:
            notes[key] = text
        else:
            notes.pop(key, None)
        settings.notes = notes
        msg = "Note saved"
    elif action == "goal_add":
        g = _goal_from(career, team, b.get("goal") or {})
        have = {GL._key(x) for x in GL.as_named_now(career, settings.goals)}
        if GL._key(g) in have:
            raise Refused("You already have that goal.")
        settings.goals = list(settings.goals) + [g]
        msg = "Goal added"
    elif action == "goals_add":
        added = 0
        goals = list(settings.goals)
        for x in (b.get("goals") or [])[:10]:
            g = _goal_from(career, team, x)
            if GL._key(g) not in {GL._key(y) for y in GL.as_named_now(career, goals)}:
                goals.append(g)
                added += 1
        settings.goals = goals
        msg = f"{added} goal{'s' if added != 1 else ''} added"
    elif action == "goal_remove":
        gid = str(b.get("id", ""))
        settings.goals = [x for x in settings.goals if x.get("id") != gid]
        msg = "Goal removed"
    else:
        raise Refused(f"Unknown change {action!r}.")
    settings.fixture_changes = hist
    return {}, msg


GOAL_BOXES = {       # each kind of goal and the boxes it needs
    "series": ("series",), "wtc": (), "player": ("player", "format", "what", "target"), "wins": ("format", "target", "year"), "title": ("section", "season"), "top": ("section", "season"),
    "home": ("format", "season"), "away": ("format", "season"), "no1": ("section",), "rival": ("opponent", "format", "season"), "streak": ("format", "season", "target"),
    "topscorer": ("player", "section", "season", "what"), "average": ("player", "format", "season", "what", "target"), "hauls": ("player", "format", "season", "what", "target")}
GOAL_WHAT = {"player": ("runs", "wickets"), "topscorer": ("runs", "wickets"), "average": ("batting", "bowling"), "hauls": ("hundreds", "fivefors")}
BY_APRIL = ("home", "away", "rival", "streak", "average", "hauls")      # (their season is the year it starts, April to March)


def _goal_from(career, team: str, g: dict) -> dict:
    """A goal as the form sent it, checked: its kind and every box it needs, each with something that can be there (what was kept unread, "runs" misspelt or a season that's no year,
    failed on the page that counts it from then on: 25 December), nothing else kept."""
    k = str(g.get("kind", ""))
    if k not in GOAL_BOXES:
        raise Refused("Pick what kind of goal it is.")
    out: dict = dict(id=FX.new_id(), kind=k, team=team)
    if k == "wtc" and team not in SN.WTC_TEAMS:
        raise Refused(f"{team} aren't a World Test Championship side.")
    for f_ in GOAL_BOXES[k]:
        v = g.get(f_)
        if v is None or str(v) == "":
            raise Refused("Fill in every box for this goal.")
        out[f_] = v if f_ == "target" else str(v)
    if out.get("what", "") not in GOAL_WHAT.get(k, ("",)):
        raise Refused("Pick what the goal counts.")
    if "format" in out and out["format"] not in FX.FORMATS:
        raise Refused("Pick the format.")
    if "player" in out and out["player"] not in set(career.batting.player):
        raise Refused("There's no player by that name in this career.")
    if k in BY_APRIL:
        out["season"] = str(whole(out["season"], 1900, 2200, "The season"))
    if k in ("player", "wins"):
        out["year"] = str(whole(g.get("year"), 1900, 2200, "The year") or "")
    if k == "top":
        out["n"] = whole(g.get("n"), 0, 100, "The place to finish in")
    if k == "average":
        try:
            out["target"] = float(out["target"])
        except ValueError:
            raise Refused("The number to reach has to be a number.") from None
        if not 0 < out["target"] <= 1000:
            raise Refused("The average to reach has to be above 0.")
    elif "target" in out:
        out["target"] = whole(out["target"], 1, 100_000, "The number to reach")
    if k == "no1":
        last = career.matches.date.max()
        out["since"] = f"{last:%Y-%m-%d}" if pd.notna(last) else ""
    return out

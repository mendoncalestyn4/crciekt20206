"""My team (the home page): your side's season at a glance, the latest result and what it changed, what's next from
your schedule, the marks out of 10 after its latest series with who to bring in, form in every format, and one
competition in detail (the season so far, the report card, stars, the squad, headlines, milestones, how you win,
rivals, trophies, records, season by season, your notes).

Every number comes from the engine; this module only picks and arranges them, with the same words as the current
site's My team tab (ui/myteam_view.py). Each part is worked out on its own: one that can't be (too few matches, a
schedule that can't be read) comes back empty with the reason, and the rest of the page is still drawn."""

from __future__ import annotations

from urllib.parse import quote

import numpy as np
import pandas as pd

from ccstats.absent import NotYet
from ccstats import ahead as AH
from ccstats import aim as AIM
from ccstats import catalogue as CAT
from ccstats import depth as DP
from ccstats import extras as E
from ccstats import fixtures as FX
from ccstats import hidden
from ccstats import marks as MK
from ccstats import myteam as MT
from ccstats import players as PL
from ccstats import scouting as SC
from ccstats import seasonal as SN
from ccstats import teamplay as TP
from ccstats import winprob as WP
from ccstats.competitions import shown_name, with_stage
from ccstats.stats import begun_in, counted, ordinal, poss, signed_num
from ccstats.competitions import ordered as in_order, section_rank

from . import round9 as R9
from . import leaguelook as LG
from . import ranklook as RL
from . import seasonboards as SB
from . import styleguide as SG
from . import teamlook as TLK
from .cache import aim_fits, kept
from .teampage import called, ids_of, secs_of
from ccstats.stats import elo_move
from ccstats.stats import on_day


def pct(v) -> str:
    return "–" if v is None or not np.isfinite(v) else f"{v:.0f}%"


def waiting(career, teams: list[str]) -> dict:
    """Your teams are picked but none has a match in the career yet (found by the owner, 12 December: a new career,
    Australia picked, its first match not counted, and My team showed Bangladesh instead). What's known about why, from
    the career itself: a match of theirs set aside, scorecards that couldn't be read or were still being saved, a team
    whose name holds theirs (a tour side), else simply that their first match will appear once the game saves it."""
    played = set(career.matches.home) | set(career.matches.away)
    lines: list[str] = []
    lo = getattr(career, "leftovers", None)
    if lo is not None and len(lo):
        theirs = lo[lo.home.isin(teams) | lo.away.isin(teams)]
        for r in theirs.itertuples():
            lines.append(f"{r.home} v {r.away} ({on_day(r.date)}) was set aside: {r.reason}. "
                         "Count it again in Settings → Data check → Games left out.")
    bad = [r for r in (getattr(career, "report", None) or []) if getattr(r, "status", "") == "failed"]
    saving = [r for r in bad if str(r.message).startswith("incomplete scorecard")]
    other = [r for r in bad if r not in saving]
    if saving:
        lines.append(f"{len(saving)} scorecard{'s are' if len(saving) != 1 else ' is'} still being saved by the game "
                     f"({', '.join(r.source.split('/')[-1] for r in saving[:3])}): read again by themselves once finished.")
    if other:
        lines.append(f"{len(other)} scorecard{'s' if len(other) != 1 else ''} couldn't be read "
                     f"({', '.join(r.source.split('/')[-1] for r in other[:3])}): listed in Settings → Data check → Scorecards.")
    alike = sorted(t for t in played for p in teams if t != p and p.lower() in t.lower())
    if alike:
        lines.append(f"Matches here are under {', '.join(alike[:4])}: if that's your side, pick it too in "
                     "Settings → Your teams.")
    if not lines:
        lines.append(f"No match of {' or '.join(teams)} is in this career yet: the first one shows here by itself a "
                     "few seconds after the game saves it (Autosave scorecards on in the game's options).")
    return dict(teams=list(teams), lines=lines, matches=int(len(career.matches)))


def teams_by_latest(career, mine: list[str]) -> list[str]:
    """Your teams with a match, the one that played last first (My team opens on it)."""
    last = MT._order_of_play(career)[0]        # (its place in the order of play: by the file's time alone, the matches of an upload, which have none, were all level: 24 December)
    return sorted((t for t in mine if t in last), key=last.get, reverse=True)


def _odds_text(ch) -> str:
    if not ch:
        return ""
    pc = lambda v: "<1%" if 0 < v < 0.5 else ">99%" if 99.5 <= v < 100 else f"{v:.0f}%"  # noqa: E731
    onto = f" {ch['onto']} chance {pc(ch['next'])}," if ch.get("onto") else ""
    return (f";{onto} playoff chance {pc(ch['playoffs'])}, title {pc(ch['title'])}" if ch["knockouts"] else
            f"; chance of topping the table {pc(ch['top'])}")


def _season_record(rs: list[dict]) -> dict:
    o = [r["outcome"] for r in rs]
    return dict(played=len(o), won=o.count("W"), lost=o.count("L"), drawn=o.count("D"), tied=o.count("T"),
                no_result=o.count("NR"))


def banner(career, team: str, cal: dict | None = None, sched: list | None = None) -> dict:
    """A tile for each competition: its record, rating (Elo) and rank, and table position. The record counts the same
    April-to-March season as the Season tile (`cal`, the team's calendar), so the tiles add up to it (your answer, 14
    November); the rating and rank are the latest."""
    bn = kept(career, ("banner", team, repr(sched or [])), lambda: MT.banner(career, team, AH.schedules(career, sched)))
    if cal:
        y, rs = cal["year"], cal["results"]
        label = f"Apr {y} – Mar {y + 1}"
        played = {r["section"] for r in rs}
        # (in the order competitions have everywhere, Tests, ODIs, T20Is first: by how many games of this season, ODIs stood before Tests here alone, 30 December; the ones played this season before the others: the page shows three)
        at = {s: i for i, s in enumerate(in_order(career.matches, [b["section"] for b in bn]))}
        bn = sorted(bn, key=lambda b: (b["section"] not in played, at[b["section"]]))
        bn = [dict(b, record=_season_record([r for r in rs if r["section"] == b["section"]]), season=label,
                   position=b["position"] if b["section"] in played else None) for b in bn]
    tiles, caps = [], []
    for b in bn:
        elo = (f"Elo {b['elo']:.0f} {'▲' if b['moved'] > 0 else '▼' if b['moved'] < 0 else '▬'}{abs(b['moved']):.0f}"
               if np.isfinite(b["elo"]) else "")
        tiles.append(SG.clean(dict(section=b["section"], season=b["season"], record=dict(b["record"]), elo=b["elo"],
                                   moved=b["moved"], rank=b["rank"], teams=b["teams"], ladder=[dict(team=t, elo=e) for t, e in b["ladder"]],
                                   position=list(b["position"]) if b["position"] else None)))
        if elo:
            caps.append(f"{b['section']}: {elo}, {b['rank']} of {b['teams']} in the ratings"
                        + (f", {b['position'][2]} in {b['position'][0]}" if b["position"] else "")
                        + _odds_text(b.get("chances")))
    caption = (" · ".join(caps) + ". ▲▼ = rating change over the last 5 games."
               + (" Chances: the rest of the season played out 2,000 times, your schedule's games first (Seasons → title race)."
                  if any(b.get("chances") for b in bn) else "")) if caps else ""
    ranked = [t for t in tiles if t.get("rank") is not None]
    # the best placed: by the share of the sides above it, so 3rd of 12 is a better place than 1st of 2
    first = min(ranked, key=lambda t: ((t["rank"] - .5) / t["teams"], t["rank"]), default=None)
    top = first["rank"] if first else None
    best = [t for t in ranked if t["rank"] == top and t["teams"] * 2 >= first["teams"]] if first else []
    names = [t["section"] for t in best]
    who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""
    return dict(tiles=tiles, caption=caption,
                lines=SG.lines(f"A ladder for each competition's team ratings (Elo): the best side on the top step, the steps as far apart as the ratings are, {team} in gold.",
                               (f"{who}, {SG._ordinal(top)} of {best[0]['teams']}" if len(best) == 1 else
                                f"{who}, {SG._ordinal(top)} in each") if best else "",
                               "Shows where the side is strongest and where it has ground to make up.", "Best placed"))


def latest(career, team: str) -> dict | None:
    rs = SG.results(career, team)
    if not rs:
        return None
    r = SG.in_played_order(career, rs)[-1]
    meta = career.matches.set_index("match_id").loc[r["id"]]
    name = with_stage(shown_name(meta.section, meta.event), meta.stage)
    which = (f"{r['section'].rstrip('s')} {int(r['no'])} of {int(r['of'])}" if r["no"] and r["of"] else name)
    return dict(result=r, kicker=f"{which} · {on_day(r['date'])}", name=name,
                report=WP.match_report(career, r["id"]))


def after(career, team: str) -> dict | None:
    """What changed after the latest game, in the old site's words."""
    am = kept(career, ("after", team), lambda: SN.after_match(career, team))
    if not am:
        return None
    lines = []
    if am.get("elo"):
        a, b = am["elo"]
        lines.append(dict(k="Rating", text=f"Elo {elo_move(a, b)}", up=round(b) > round(a)))
    pos = am.get("position")
    if pos and pos[1]:
        after_ = pos[1]
        where = f" in {after_[2]}" if after_[2] not in ("League", "Every team") else ""
        if pos[0]:
            mv = pos[0][0] - after_[0]
            lines.append(dict(k="Table", text=f"{after_[0]} of {after_[1]}{where} "
                              + (f"(up {mv})" if mv > 0 else f"(down {-mv})" if mv < 0 else "(no change)"),
                              up=mv > 0 if mv else None))
        else:
            lines.append(dict(k="Table", text=f"{after_[0]} of {after_[1]}{where} after the first game", up=None))
    if am.get("series"):
        s = am["series"]
        lead = "level" if s["won"] == s["lost"] else "lead" if s["won"] > s["lost"] else "trail"
        left = s["length"] - s["played"]
        score = f"{s['won']}–{s['lost']}" + (f" ({s['rest']})" if s["rest"] else "")
        if left > 0:
            lines.append(dict(k="Series", text=f"you {lead} {score} v {s['opponent']}, {left} to play", up=None))
        else:
            res = "won" if s["won"] > s["lost"] else "lost" if s["won"] < s["lost"] else "drew"
            lines.append(dict(k="Series", text=f"you {res} it {score} v {s['opponent']}", up=None))
    if "lead" in am:
        ld = am["lead"]
        lines.append(dict(k="First-innings lead" if ld else "First innings", text=signed_num(ld) if ld else "level",
                          up=ld > 0 if ld else None))
    news = [f"🏆 {x}" for x in am.get("records", [])[:3]] + [f"🎯 {x}" for x in am.get("milestones", [])[:4]]
    form = [dict(player=p, arrow=arrow, text=txt) for p, arrow, txt in am.get("form", [])[:5]]
    return SG.clean(dict(opponent=am["opponent"], date=am["date"], lines=lines, news=news, form=form,
                         match_id=am["match_id"]))


def next_up(career, team: str, sched: list) -> dict | None:
    """Your schedule: played so far, the next match (with the chances), any series under way."""
    tr = FX.tracked(career, sched, (team,))
    mine = tr[tr.team == team] if len(tr) else tr
    if not (len(mine) and (any(r.get("team") == team for r in sched) or mine.status.isin(["next"]).any())):
        return None
    sm = FX.summary(tr, team)
    out = dict(played=int(sm["played"]), total=int(sm["total"]), next=None, under_way=[])
    nx = sm["next"]
    if nx is not None:
        when = (on_day(nx['date']) if nx["date"] else
                f"about {on_day(nx['anchor'])}"
                if str(nx.get("estimated")) == "True" and pd.notna(nx.get("anchor")) else FX.month_label(nx["month"]))
        name = nx["series"].replace(FX.AUTO, "").split(" · ")[0]
        stage = nx.get("stage") if isinstance(nx.get("stage"), str) else ""
        what = (f"{name} {stage}" + (f" v {nx['opponent']}" if nx["opponent"] else "") if stage else
                f"v {nx['opponent']} · {nx['format']}" if nx["opponent"] else name)
        chance = None
        if nx["opponent"]:
            p = WP.predict(career, FX.format_ids(career, team, nx["format"]), team, nx["opponent"],
                           nx["venue"] if nx["venue"] in ("home", "away") else "neutral")
            chance = dict(win=p["win"], draw=p["draw"] if p["multi"] else None, lose=p["lose"])
        out["next"] = dict(what=what, venue=nx["venue"] or "", when=when, opponent=nx["opponent"] or "", chance=chance,
                           aim=_aim_line(career, team, nx) if nx["opponent"] else "")
    for sg in FX.series_groups(tr, team):
        if sg["state"] == "under way":
            o = FX.series_outlook(career, team, sg)
            lead = "level" if sg["won"] == sg["lost"] else ("you lead" if sg["won"] > sg["lost"] else "you trail")
            open_ = sg["lost"] - sg["left"] < sg["won"] <= sg["lost"] + sg["left"]          # (nothing to say of the chance of a series already won, or past winning)
            out["under_way"].append(f"{sg['series']}: {lead} {sg['won']}–{sg['lost']}; {o['need']}" + (f" (chance {o['odds']['A']:.0f}%)" if open_ else ""))
    return SG.clean(out)


def _aim_line(career, team: str, nx) -> str:
    """The score to aim for batting first in the next match, as on Opponent preview: 'v England, away, T20I: 175 for an
    even game, 194 for 70%'; in multi-day cricket the first-innings total that usually won against them there."""
    ids = tuple(FX.format_ids(career, team, nx["format"]))
    venue = nx["venue"] if nx["venue"] in ("home", "away") else "neutral"
    a = kept(career, ("score_to_aim", ids, team, nx["opponent"]), lambda: AIM.score_to_aim(career, ids, team, nx["opponent"], aim_fits(career)))
    v = a["venues"].get(venue) if not a["none"] else None
    if not v:
        return ""
    head = f"v {nx['opponent']}, {'on a neutral ground' if venue == 'neutral' else venue}, {nx['format']}"
    if a["kind"] == "multi":
        won = v["typical"]["won"]
        return (f"{head}: first-innings totals that beat them there were usually {won['typical']:,} "
                f"({won['n']} game{'s' if won['n'] != 1 else ''})") if won["n"] else ""
    return f"{head}: {AIM.to_make(v['even'], v['seventy'], chance='70%')}" + (" (few games, treat with care)" if v["few"] else "")


def report_card(career, team: str) -> dict | None:
    """The marks out of 10 after the latest series or tournament, ranked, and who to bring in for anyone struggling."""
    rep = kept(career, ("marks", team), lambda: MK.team_report(career, team))
    if not rep:
        return None
    s = rep[0]
    section = career.matches.set_index("match_id").section.get(s["players"][0]["best_match"], "")
    advice = []
    try:
        for r in SC.replacements(career, team, section):
            advice.append(SG.clean(dict(player=r["player"], role=r["role"], why=r["why"], verdict=r["verdict"],
                                        elsewhere=r["elsewhere"], own=r["own"], picks=r["picks"])))
    except Exception as e:  # noqa: BLE001 - no advice is better than no report card
        hidden.note(e, "My team: the report card's advice")
        advice = []
    return SG.clean(dict(series=s["series"], label=s["label"], format=s["format"], among=MK.among(s["reference"]),
                         section=section, start=s["start"],
                         end=s["end"], players=[{k: p[k] for k in ("player", "mark", "rank", "of", "games", "line",
                                                                     "best", "best_match")} for p in s["players"]],
                         earlier=[dict(label=x["label"], series=x["series"], format=x["format"],
                                       top=[dict(player=p["player"], mark=p["mark"]) for p in x["players"][:3]])
                                  for x in rep[1:6]],
                         advice=advice))


def forms(career, team: str, rs_season: list[dict]) -> list[dict]:
    """The form in each format this season (its matches oldest first), in the agreed order of competitions."""
    by: dict[str, list[dict]] = {}
    for r in rs_season:
        by.setdefault(r["section"], []).append(r)
    return [dict(section=s, results=by[s], form=SG.form(by[s])) for s in in_order(career.matches, by)]


def form_lines(fs: list[dict]) -> dict | None:
    """The form battery's three lines (22 December: 8E): the format in the best form now, equal ones together."""
    now = {f["section"]: f["form"]["trend"]["now"] for f in fs if f["form"]["trend"] and f["form"]["trend"]["now"] is not None}
    top = max(now.values(), default=None)
    n = SG.FORM_GAMES
    # (said as the matches went, then the share: "3 won, 1 lost, 1 drawn of the last 5" is 75%, wins against defeats)
    tops = [f for f in fs if now.get(f["section"]) == top] if top is not None else []
    best = (f"no format has a win or a defeat in {counted(n, 'match')} yet" if not tops else
            f"{tops[0]['section']}: {SG.said_record(tops[0]['results'][-n:])} in the last {n} ({top}%)" if len(tops) == 1 else
            f"{SG.listed([f['section'] for f in tops])}, each on {top}%")
    return SG.lines(f"Each format's last {counted(n, 'match')} as a battery: a win fills a cell, a draw half fills it, a defeat leaves it "
                    "empty; the % is the share won of those with a winner.", best, "Shows at a glance how each format is going, and whether it's getting better or worse.",
                    "Best form now") if fs else None


def _tug(career, rs_season: list[dict], team: str) -> dict | None:
    """The series tug of war for the latest bilateral series this season (the one under way, if one is)."""
    sids = [r["series"] for r in SG.in_played_order(career, rs_season) if r["series"]] if rs_season else []
    return SG.series_of(career, sids[-1], team) if sids else None


def series_list(rs_season: list[dict], team: str) -> list[dict]:
    """This season's series and tournaments, newest first: who against, where, the score (a super-over win counts), and
    for a series still being played how many matches are to come."""
    out: dict[str, dict] = {}
    latest = max(rs_season, key=lambda r: (r["date"], r["no"] or 0), default=None)
    for r in rs_season:
        key = r["series"] or f"{r['event']}"
        s = out.setdefault(key, dict(key=key, opp=r["opp"] if r["series"] else "", event=r["event"], section=r["section"],
                                     start=r["date"], end=r["date"], won=0, lost=0, other=0, played=0,
                                     tournament=not r["series"]))
        s["end"] = max(s["end"], r["date"])
        s["played"] += 1
        s["won" if r["counts"] == "W" else "lost" if r["counts"] == "L" else "other"] += 1
    for s in out.values():     # (only the series their latest match belongs to can still be going on)
        s["left"] = SG.still_to_come([latest]) if latest["series"] and latest["series"] == s["key"] else 0
    return sorted(out.values(), key=lambda s: s["end"], reverse=True)


def _record_when(career, ups: dict, team: str, section: str, r) -> str:
    """The match of the schedule a record should fall in; a season's record only by the matches still to come in that season."""
    what = "runs" if "uns" in r.record else "wickets"
    if "season" not in r.record:
        return AH.when_said(AH.when(career, ups, team, r.chaser, [section], what, r.needed))
    a = AH.left(career, ups, team, section)
    if a["by"] != "schedule":
        return ""
    w = AH.when(career, {team: a["rows"]}, team, r.chaser, [section], what, r.needed)
    return AH.when_said(w) if w["said"] else f"probably not in the {'one match' if w['of'] == 1 else counted(w['of'], 'match')} left this season"


def section_block(career, team: str, section: str, notes: dict, sched: list) -> dict:
    """One competition in detail, this season; or several counted together ("Tests|ODIs", the owner's rule of 23 December): what adds
    up is added up, and what is judged is judged in each against its own usual first."""
    m = career.matches
    secs = secs_of(section)
    several, where_ = len(secs) > 1, called(career, secs, MT.sections_of(career, team))
    season = MT.latest_year(career, team, secs) if several else MT.latest_season(career, team, section)
    ids_all = m[m.section.isin(secs)].match_id
    out: dict = dict(section=section, sections=secs, name=where_[:1].upper() + where_[1:], season=SG.clean(season), missing={})

    def piece(name, fn):
        try:
            out[name] = SG.clean(fn())
        except Exception as e:  # noqa: BLE001 - one part that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"

    tg = kept(career, ("games", section), lambda: TP.games(career, ids_all))
    last5 = list(MT.in_played_order(career, tg[tg.team == team]).outcome.tail(5))
    now_ids = ids_of(career, secs, season) if several else None

    def so_far():
        if several:
            here = tg[(tg.team == team) & tg.match_id.isin(set(now_ids))]
            line = f"{season}: " + ", ".join(f"{s}: {TP.wdl(TP.record(here[here.section == s]))}" for s in secs if (here.section == s).any()) + "."
            return dict(last5=last5, line=line, card=[dict(subject=s, grade=g, why=w) for s, g, w in MT.report_card_together(career, team, secs, now_ids)])
        sp = MT.same_point(career, team, section)
        line = ""
        if sp:
            draws = bool(sp["now"]["drawn"] or (sp["then"] is not None and sp["then"]["drawn"]))   # both read alike
            line = f"After {sp['n']} game{'s' if sp['n'] != 1 else ''}: {TP.wdl(sp['now'], draws)}"
            if sp["then"] is not None:
                d = sp["now"]["won"] - sp["then"]["won"]
                line += (f". At the same point of {sp['last_season']}: {TP.wdl(sp['then'], draws)} "
                         + (f"({signed_num(d)} win{'s' if abs(d) != 1 else ''})." if d else "(the same number of wins)."))
        return dict(last5=last5, line=line, card=[dict(subject=s, grade=g, why=w)
                                                  for s, g, w in MT.report_card(career, team, section, season)])
    piece("so_far", so_far)
    sq = MT.squad(career, team, secs, season, now_ids) if several else MT.squad(career, team, section, season)
    piece("squad", lambda: SG.rows(sq, ["player", "job", "games", "runs", "average", "strike_rate", "wickets", "economy",
                                        "last5", "last5_of", "form", "recent", "bowled", "parts"]))
    piece("stars", lambda: dict(
        bat=SG.rows(sq.sort_values("runs", ascending=False, kind="stable").head(3), ["player", "runs", "average", "form"]),
        bowl=SG.rows(sq[sq.wickets > 0].sort_values("wickets", ascending=False, kind="stable").head(3), ["player", "wickets", "economy"])))
    piece("among", lambda: kept(career, ("ours_among", tuple(secs), team, where_), lambda: RL.ours_among(career, secs, team, where_)))      # 59D
    now_here = m[m.section.isin(secs) & (m.season.astype(str) == str(season))] if not several else m[m.match_id.isin(now_ids)]

    def stood():        # 60D
        pick = next(iter(LG.leagues_of(career, now_here, team)), None)
        return kept(career, ("stood", pick, team), lambda: LG.stood(career, pick, team))
    piece("stood", stood)
    piece("alerts", lambda: MT.alerts(career, team, section, season, sq, several))
    piece("honours", lambda: TLK.honours(career, now_ids if several else ids_of(career, secs, season), team, f"in {where_} {season}"))      # 21E
    piece("headlines", lambda: E.headlines(career, n_matches=8, limit=6, team=team))
    tag = lambda s: f" ({s})" if several else ""   # noqa: E731 - a record belongs to one competition: which one is said

    def milestones():
        names = set(sq.player)
        mw = PL.milestone_watch(career, ids_all)
        mw = mw[mw.player.isin(names)]
        # milestone races your players are in (round 8, idea 20)
        from ccstats import races as RA
        from .leaderspage import race_label
        records, race_rows, ups = [], [], AH.schedules(career, sched)
        for s in secs:
            rw = PL.record_watch(career, s)
            records += [dict(player=r.chaser, chasing=f"{r.record} record ({r.record_value:,}){tag(s)}", needs=f"needs {r.needed:,}", when=_record_when(career, ups, team, s, r)) for r in rw[rw.chaser.isin(names)].itertuples()]
            sec_ids = m[m.section == s].match_id
            for r in kept(career, ("races", s, repr(sched or [])), lambda s=s, i=sec_ids: RA.races(career, i, race_label(s), ups)).itertuples():
                for x in r.runners:
                    if x["player"] in names:
                        others = [y["player"] for y in r.runners if y["player"] != x["player"]]
                        level = [y["player"] for y in r.runners if y["games"] == r.runners[0]["games"]]          # (nobody is ahead when the first two are as many matches away)
                        stands = "ahead" if x["player"] == r.leader else f"{r.leader} ahead" if r.leader else "level" if x["player"] in level else f"{' and '.join(level)} ahead"
                        race_rows.append(dict(player=x["player"], chasing=f"race to {r.landmark:,} {r.what} v {', '.join(others)}{tag(s)}",
                                              needs=f"needs {x['need']:,}" + (f", about {x['games']} more match"
                                                                              f"{'es' if x['games'] != 1 else ''}"
                                                                              if x["games"] is not None else "")
                                              + f": {stands}", when=x["when"]))
        together = " in all of them" if several else ""
        # (when that is, by what to expect of them in each match of your schedule: ahead.py)
        at = lambda r: AH.when_said(AH.when(career, ups, team, r.player, secs, r.what, r.needed))   # noqa: E731
        return [dict(player=r.player, chasing=f"{r.next:,} {r.what}{together}", needs=f"needs {r.needed:,}", when=at(r)) for r in mw.head(6).itertuples()] + records + race_rows
    piece("milestones", milestones)

    def reach():                                # records within reach (stage 5): one good match away
        from ccstats import reach as R
        got = []
        for s in secs:
            w = kept(career, ("reach", s, team), lambda s=s: R.within(career, s, [team]))
            got += [dict(player=r.player, needs=f"{r.needed:,} more {r.unit if r.needed != 1 else R.ONE[r.unit]}",
                         record=r.record, holder=f"{r.holder}, {r.record_value:,}", now=f"{r.now:,}") for r in w.head(8 if not several else 4).itertuples()]
        return got[:12]
    piece("reach", reach)

    def projections():                          # season projections (15 December; 23 December: with the matches still to come)
        rows, said = [], []
        for s in secs:
            pace = kept(career, ("on_pace", s, team, repr(sched)), lambda s=s: E.on_pace(career, s, ups=AH.schedules(career, sched)))
            pace = pace[pace.team == team]
            if pace.empty:
                continue
            rows += [dict(player=r.player, what=r.what, so_far=int(r.so_far), matches=int(r.matches), left=int(r.left), projected=int(r.projected),
                          record=int(r.record), holder=r.record_holder, beats=bool(r.beats_record), section=s if several else "")
                     for what in ("runs", "wickets") for r in pace[pace.what == what].head(3 if several else 5).itertuples()]
            r = pace.iloc[0]
            cur = sorted(m.season[m.section == s].unique())[-1]
            said.append(f"{s} {cur}: {AH.to_come(r.by, r.left)}")
        if not rows:
            return None
        return dict(season=str(season), rows=rows, left=". ".join(said) + ".",
                    note=("On course for: what each player has so far, and what to expect of them in the matches still to come: their rate this season with "
                          "their own usual mixed in, so one big score doesn't promise too much, and how often they're picked. Those matches are the "
                          "ones in your schedule (Fixtures) for this season; with none there, as many as the side played last season. ★ would beat the "
                          "competition's season record."))
    piece("projections", projections)

    def era():                                  # your current era (stage 5): only while it lasts, otherwise nothing
        from ccstats import eras as ER
        got = []
        for s in secs:
            ranks = kept(career, ("era_ranks", s), lambda s=s: ER.season_ranks(career, s))
            found = ER.eras(career, s, team, ranks)
            mine = ranks[ranks.team == team]
            if not found or mine.empty or found[-1]["last"] != str(mine.season.max()):
                continue
            e = found[-1]
            best = min(r["rank"] for r in e["ranks"])
            got.append(dict(text=(f"🏆 {poss(team)} {e['name'].removeprefix('the ')} in {s}: {counted(len(e['seasons']), 'season')} in a "
                                  f"row near the top of the team ratings (best {ordinal(best)}), won {e['won']} of {e['matches']}."),
                            link=f"/teams/{quote(team)}?section={quote(s)}&tab=Eras"))
        out["more_eras"] = got[1:]
        return got[0] if got else None
    piece("era", era)

    def how_you_win():
        bft, avg = TP.bat_first_table(career, ids_all)
        if team not in set(bft.team):
            return None
        r = bft.set_index("team").loc[team]
        second = "batting second" if avg["multi"] or several else "chasing"
        g = tg[(tg.team == team) & tg.batted_first & tg.first_score.notna()]
        won = g[g.outcome == "W"]
        extra = (f"Your lowest total defended: {int(won.first_score.min())}. Your typical winning total batting first: "
                 f"{won.first_score.median():.0f}." if len(won) >= 2 and not avg["multi"] and not several else "")
        # the winning recipe (round 8, idea 14): the one ingredient that changes your results most here
        from ccstats import recipe as RCP
        said = [RCP.line(kept(career, ("recipe", s, team), lambda s=s: RCP.recipe(career, m[m.section == s].match_id, team)), team, s) for s in secs[:3]]
        return dict(first=dict(pct=pct(r.bf_win_pct), won=int(r.bf_won), decided=int(r.bf_decided)),
                    second=dict(word=second, pct=pct(r.ch_win_pct), won=int(r.ch_won), decided=int(r.ch_decided)),
                    extra=extra, recipe=" ".join(x for x in said if x))
    piece("how_you_win", how_you_win)

    def rivals():
        op = TP.opponents(career, ids_all, team)
        up = FX.upcoming(career, sched, (team,))
        fmts = set(m[m.section.isin(secs)].format)
        sched_o = [o for o in dict.fromkeys(up[up.format.isin(fmts)].opponent) if o != team] if len(up) else []
        every, todo = [], set()
        for s in secs:
            a, b = CAT.section_teams(m[m.section == s], s)
            every += [t for t in a if t not in every]
            todo |= set(b)
        opps = sched_o + [t for t in every if t != team and t not in sched_o]
        first = list(op.head(6).itertuples())
        return dict(rows=[dict(opponent=r.opponent, played=int(r.played), record=rec, win_pct=pct(r.win_pct),
                               favourite=bool(r.favourite), bogey=bool(r.bogey),
                               luck=R9.rival_mark(career, secs, team, r.opponent, bool(r.favourite)) if r.favourite or r.bogey else None)
                          for r, rec in zip(first, TP.records(first))],
                    next=[dict(team=t, note="next match" if sched_o and t == sched_o[0] else "in your schedule"
                               if t in sched_o else "no games yet" if t in todo else "") for t in opps])
    piece("rivals", rivals)
    piece("trophies", lambda: SG.rows(E.trophy_cabinet(career, team), ["section", "season", "how", "runners_up"]))
    piece("records", lambda: [dict(what=a, detail=b, section=s if several else "") for s in secs for a, b in MT.team_records(career, team, s)])
    # round 9: the record since the last World Cup (or final) and who has each job; every job against the other sides'
    cup = lambda s: kept(career, ("since_cup", s, team), lambda: R9.since_cup(career, team, s))   # noqa: E731
    if several:         # (each competition has a World Cup, or a final, of its own)
        piece("since_cups", lambda: [dict(x, section=s) for s in secs for x in [cup(s)] if x])
    else:
        piece("since_cup", lambda: cup(section))
    piece("xray", lambda: R9.xray(career, team, secs))
    return out


# every part of the page, in the order they're worked out (a page sent before it's whole marks the rest "working":
# server/progress.py)
PIECES = ["over", "season", "boards", "banner", "ticker", "latest", "after", "next_up", "report", "forms", "form_lines", "blame", "series", "tug", "venues",
          "winners", "scores", "history", "notes", "on_this_day", "block", "depth", "career"]


def page(career, team: str, section: str, mine: list[str], notes: dict, sched: list, into: dict | None = None,
         shown=None, formats: str = "") -> dict:
    """The whole page for one of your teams (`section`: the competition in detail, or several counted together ("Tests|ODIs"); the
    latest one when empty). `formats`: only these competitions of the season at the top ("": every one). `into`: filled as the page is
    worked out, and `shown()` called once its frame is in (progress.py)."""
    teams = teams_by_latest(career, mine)
    out: dict = into if into is not None else {}
    out.update(teams=teams, team=team, missing={})
    secs = MT.sections_of(career, team)
    if not secs:
        out["missing"]["everything"] = (f"No matches for {team} yet: this page fills in after their first game. Add their "
                                        "schedule on Fixtures meanwhile, and the next match shows up here.")
        return out
    listed = in_order(career.matches, secs)                    # in the agreed order
    asked = set(secs_of(section))
    ticked = [x for x in listed if x in asked] or [secs[0]]    # opens on the competition played last
    section = "|".join(ticked)
    out.update(sections=listed, section=section, ticked=ticked)
    if shown:
        shown()

    def piece(name, fn):
        try:
            out[name] = SG.clean(fn())
        except NotYet as e:       # not enough in the career for it yet: said in plain words
            out[name] = None
            out["missing"][name] = str(e)
        except Exception as e:  # noqa: BLE001 - one part that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"

    whole = lambda: kept(career, ("calendar", team), lambda: SG.calendar(career, team))   # noqa: E731
    only: list[str] = []

    def over():         # (the season shown may be long over: "This season" stood over 2038–39 in May 2039, 31 December)
        from ccstats.goals import april_label
        from ccstats.seasonal import april_year
        y = int(whole()["year"])
        return april_label(y) if april_year(career.matches.date.max()) > y else ""

    def season():       # the season, every format of it or the ones ticked
        every = [x for x in listed if x in {f["section"] for f in whole()["formats"]}]
        only[:] = [x for x in every if x in set(secs_of(formats))]
        if len(only) == len(every):
            only.clear()
        out["season_formats"] = dict(all=every, on=list(only))
        return SG.calendar(career, team, only) if only else whole()
    piece("over", over)
    piece("season", season)
    piece("boards", lambda: SB.boards(career, team, out["season"], sched, only) if out.get("season") else None)      # 57C
    piece("banner", lambda: banner(career, team, whole(), sched))
    piece("ticker", lambda: SG.results(career, team)[:12])
    piece("latest", lambda: latest(career, team))
    piece("after", lambda: after(career, team))
    piece("next_up", lambda: next_up(career, team, sched))
    piece("report", lambda: report_card(career, team))
    rs = (out.get("season") or {}).get("results", [])
    piece("forms", lambda: forms(career, team, rs))
    piece("form_lines", lambda: form_lines(out.get("forms") or []))
    piece("blame", lambda: R9.bat_or_ball(career, team, only or secs, [r["id"] for r in rs]))        # round 9: bat or ball
    piece("series", lambda: series_list(rs, team))
    piece("tug", lambda: _tug(career, rs, team))
    piece("venues", lambda: SG.venues(rs, team, in_order(career.matches, list({r["section"] for r in rs}))))
    piece("winners", lambda: SG.match_winners(rs, team))
    piece("scores", lambda: SG.scores(rs, team, f"In {out['over']}" if out.get("over") else "This season", section_rank(career.matches), boards=6))
    piece("history", lambda: SG.rows(MT.history(career, team), ["season", "section", "played", "won", "lost", "drawn",
                                                                "tied", "no_result", "win_pct", "finish"]))

    def my_notes():
        m = career.matches
        g = m[((m.home == team) | (m.away == team)) & m.source.isin(list(notes))].sort_values("date", ascending=False, kind="stable")
        return [dict(id=r.match_id, date=r.date, home=r.home, away=r.away, note=notes[r.source]) for r in g.head(10).itertuples()]
    piece("notes", my_notes)
    # on this day (stage 5): earlier years' matches on today's date by the game's calendar; nothing when there are none
    from ccstats import onthisday as OD
    piece("on_this_day", lambda: OD.on_this_day(career, team) or None)
    piece("block", lambda: section_block(career, team, section, notes, sched))
    # squad depth in the competition picked below (who starts, the backups, who's waiting to come in)
    # (who plays is settled one competition at a time, so with several counted together there's nothing to show)
    piece("depth", lambda: kept(career, ("depth", team, section), lambda: DP.squad_depth(career, team, section)) if len(ticked) == 1 else None)
    piece("career", lambda: kept(career, ("whole career",), lambda: whole_career(career)))
    return out


def scouting(career, team: str) -> dict:
    """The Scouting tab on My team: for each competition the team plays, its players struggling after the latest series
    there (poor for two series running, or three: one bad series doesn't count), with who could come in, their numbers
    at this level and as they are, and the verdict (ccstats/scouting.py, as the report card's "Who to bring in")."""
    marks = MK.series_marks(career)
    mine = marks[marks.team == team]
    mine = mine.assign(section=mine.best_match.map(career.matches.set_index("match_id").section))
    out = []
    for sec in in_order(career.matches, MT.sections_of(career, team)):   # the agreed order
        done = mine[mine.section == sec].sort_values("end", kind="stable")
        row = dict(section=sec, series=done.label.iloc[-1] if len(done) else "", advice=[], none="")
        if done.empty:
            row["none"] = "No series or tournament finished here yet, so nobody has marks to judge."
        else:
            try:
                for r in kept(career, ("replacements", team, sec), lambda: SC.replacements(career, team, sec)):
                    row["advice"].append(dict(player=r["player"], role=r["role"], why=r["why"], verdict=r["verdict"],
                                              elsewhere=r["elsewhere"], own=r["own"], picks=r["picks"]))
            except Exception as e:  # noqa: BLE001 - one competition that can't be worked out never stops the others
                row["none"] = f"Couldn't be worked out ({type(e).__name__}: {e})"
            if not row["advice"] and not row["none"]:
                row["none"] = ("Nobody is struggling: no one has had two poor series running (4 or less in both) or three "
                               "(4 or less on average). One bad series alone doesn't count.")
        try:      # round 9: what domestic numbers turn into here, and how past call-ups went against what was expected
            row["check"] = kept(career, ("scout_check", team, sec), lambda: R9.scout_check(career, team, sec))
        except Exception as e:  # noqa: BLE001
            row["check"] = dict(section=sec, none=f"Couldn't be worked out ({type(e).__name__}: {e})")
        out.append(row)
    return SG.clean(dict(team=team, sections=out))


def whole_career(career) -> dict:
    """The old site's "Everything" tab, at the foot of My team: the career's numbers and the headlines from the 10
    matches played most recently anywhere (the table of every competition comes with Competitions in stage 2; the
    latest results anywhere are on Matches)."""
    m = career.matches
    return dict(matches=len(m), sections=int(m.section.nunique()), seasons=int(m.season.nunique()),
                players=int(career.batting.player.nunique()), runs=int(begun_in(career).runs.sum()),
                wickets=int(begun_in(career).wickets.sum()), headlines=E.headlines(career))


def selection(career, team: str) -> dict:
    """The Selection tab on My team (stage 5): in every competition the team plays, who was dropped straight after a
    good score, who was kept through a poor run, and how often the side changes against the other teams."""
    from ccstats import selection as SEL
    out = []
    for sec in in_order(career.matches, MT.sections_of(career, team)):   # the agreed order
        r = SEL.review(career, team, sec)
        row = dict(section=sec, matches=r["matches"], none="",
                   dropped=[dict(player=x["player"], did=x["did"], date=x["date"], id=x["match_id"], left_out=x["left_out"],
                                 next_id=x["next_id"]) for x in r["dropped"][:12]],
                   kept=[dict(player=x["player"], did=x["did"], date=x["date"], id=x["match_id"], kept_for=x["kept_for"],
                              next_id=x["next_id"]) for x in r["kept"][:12]],
                   more_dropped=max(0, len(r["dropped"]) - 12), more_kept=max(0, len(r["kept"]) - 12))
        row["recalls"] = _recalls(career, team, sec)
        if r["matches"] < 2:
            row["none"] = "Fewer than two matches here yet: nothing to compare."
        elif r["changes"] is not None:
            row["changes"] = (f"{team} bring in {r['changes']:.1f} new player{'s' if round(r['changes'], 1) != 1 else ''} a match "
                              f"on average here" + (f"; the other teams {r['others']:.1f}" if r["others"] is not None else "")
                              + (": a settled side." if r["others"] is not None and r["changes"] < r["others"] - 0.3 else
                                 ": more changes than most." if r["others"] is not None and r["changes"] > r["others"] + 0.3
                                 else "."))
        out.append(row)
    from ccstats import selection as SEL2
    rules = (f"A good score: {SEL2.GOOD_RUNS['multi']}+ runs in Tests and one-day games, {SEL2.GOOD_RUNS['t20']}+ in T20s, or "
             f"{SEL2.GOOD_WKTS['one']}+ wickets in a match ({SEL2.GOOD_WKTS['multi']}+ in multi-day games), then left out of "
             f"the next match. A poor run: {SEL2.RUN} innings in a row under {SEL2.POOR_RUNS['one']} (under "
             f"{SEL2.POOR_RUNS['t20']} in T20s), or {SEL2.RUN} bowling matches in a row without a wicket, and still picked. "
             "The scorecards don't say why (an injury, a rest, a new series): this is what happened, for you to judge.")
    return SG.clean(dict(team=team, sections=out, rules=rules, recall_line=SEL.recall_line(career),
                         recall_rule=(f"Brought back: in the side again after missing {SEL.RECALL_GAP} or more of its games "
                                      f"here; their first {SEL.RECALL_GAMES} games back against the rest of their games "
                                      "for the side here (their usual).")))


def _recalls(career, team: str, section: str, n: int = 8) -> list[dict]:
    """The side's recalls here (round 8, idea 24), newest first: who came back, after how many games, and how their
    first games back went against their usual."""
    from ccstats import selection as SEL
    d = SEL.recalls(career)
    d = d[(d.team == team) & (d.section == section)]
    if d.empty:
        return []
    date = career.matches.set_index("match_id").date
    d = d.assign(date=d.match_id.map(date)).sort_values("date", ascending=False, kind="stable").head(n)
    out = []
    for r in d.itertuples():
        avg = lambda runs, outs: f"{runs / outs:.1f}" if outs else "never out"   # noqa: E731
        # judged on what they do for the side: batting (15 or more a time usually), bowling (a wicket a game or more
        # usually, or any wicket back), or both for one who does both (found on the owner's save, 18 December: a
        # bowler who also makes a few runs was judged on his runs alone)
        per_usual = r.usual_wkts / r.usual_games if r.usual_games else 0.0
        bowled = bool(r.back_wkts or per_usual >= 0.5)
        batted = bool(r.back_inns and r.usual_inns >= 3 and (r.usual_runs / max(r.usual_inns, 1) >= 15 or not bowled))
        games = f"{r.back_games} game{'s' if r.back_games != 1 else ''}"
        parts, verdicts = [], []
        if batted:
            parts.append(f"{counted(r.back_runs, 'run')} at {avg(r.back_runs, r.back_outs)} (usual {avg(r.usual_runs, r.usual_outs)})")
            verdicts.append(bool(r.back_outs and r.usual_outs and r.back_runs / r.back_outs >= r.usual_runs / r.usual_outs)
                            or (not r.back_outs and r.back_runs > 0))
        if bowled:
            per_now = r.back_wkts / r.back_games
            parts.append(f"{r.back_wkts} wicket{'s' if r.back_wkts != 1 else ''} ({per_now:.1f} a game; usual {per_usual:.1f})")
            verdicts.append(per_now >= per_usual)
        if not parts:
            continue
        did = " and ".join(parts) + f" in {games} back"
        better = "at least" if all(verdicts) else "below" if not any(verdicts) else "mixed"
        out.append(dict(player=r.player, missed=int(r.missed), date=r.date, id=r.match_id, did=did, better=better))
    return out

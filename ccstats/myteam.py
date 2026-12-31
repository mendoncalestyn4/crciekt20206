"""The "My team" home page: everything about one team you play as, gathered
from the rest of the site, plus report cards for the season so far."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import teamplay as TP
from .analysis import team_table
from .records import played_order
from .stats import Scope, counted, counts_fielding, often, so_many


def _order_of_play(career) -> tuple[dict, dict]:
    """({team: where its last match stands in the order of play}, {team: the sections it plays in, the one played most recently first}): every team's in one go, once
    (24 December: every ask of every page wants to know which of your teams played last, an open page twice a second while it's worked out; each time every match was gone
    through again for each team)."""
    from .keep import on_career
    from .records import _times_print

    def make():
        o = played_order(career)
        last: dict = {}
        secs: dict = {}
        for at, home, away, sec in zip(range(len(o) - 1, -1, -1), o.home.tolist()[::-1], o.away.tolist()[::-1], o.section.tolist()[::-1]):
            for t in (home, away):
                last.setdefault(t, at)
                secs.setdefault(t, {}).setdefault(sec)
        return last, {t: tuple(x) for t, x in secs.items()}
    return on_career(career, ("order_of_play", _times_print(career, getattr(career, "times", None) or {})), make)


def sections_of(career, team: str) -> list[str]:
    """The sections the team plays in, the one they played most recently first."""
    return list(_order_of_play(career)[1].get(team, ()))


def latest_season(career, team: str, section: str) -> str:
    m = career.matches
    g = m[(m.section == section) & ((m.home == team) | (m.away == team))]
    return g.season.max() if len(g) else ""


def latest_year(career, team: str, sections) -> str:
    """The April-to-March year ("2038–39") of the team's last match in any of these competitions."""
    from .togetherwhole import years
    m = career.matches
    g = m[m.section.isin(set(sections)) & ((m.home == team) | (m.away == team))]
    y = years(career, sections)
    return max((y[i] for i in g.match_id if i in y.index), default="")


def last_game(career, team: str):
    """The team's last match in the order of play (its row there), or None."""
    at = _order_of_play(career)[0].get(team)
    return None if at is None else played_order(career).iloc[at]


def banner(career, team: str, ups: dict | None = None) -> list[dict]:
    """One entry per section: this season's record, Elo rating and rank (and how it moved over the last 5 games) and league position
    where there is a table, with the chances from there (`ups`: the matches still to come in your schedule, ahead.schedules)."""
    from .rankings import team_elo
    from .tables import BILATERAL, league_tables
    m = career.matches
    out = []
    for section in sections_of(career, team):
        season = latest_season(career, team, section)
        ids = m[(m.section == section) & (m.season == season)].match_id
        g = TP.games(career, ids)
        rec = TP.record(g[g.team == team])
        table, hist = team_elo(career, section)
        h = hist[hist.team == team].sort_values("date", kind="stable")
        elo = float(h.after.iloc[-1]) if len(h) else np.nan
        moved = elo - (float(h.after.iloc[-6]) if len(h) > 5 else float(h.before.iloc[0])) if len(h) else np.nan
        rank = int(table.index[table.team == team][0]) if (table.team == team).any() else None
        position = None
        mine = m[m.match_id.isin(ids) & ((m.home == team) | (m.away == team))]
        for event in mine.event.unique():
            e = m[(m.event == event) & (m.season == season)]
            if e.competition.iloc[0] in BILATERAL:
                continue
            for label, t, _ in league_tables(career, e.match_id):
                if team in set(t.team):      # (the first table with them: the stage they're in now, when there are two)
                    pos = int(t.index[t.team == team][0])
                    position = (event, label, pos, len(t))
                    break
        chances = None
        if position is not None:  # a league still being played: the chance of the playoffs and the title
            from .ahead import known_games
            from .odds import season_odds
            od = season_odds(career, position[0], season, sims=2000, known=known_games(career, ups or {}, position[0], season))
            if od["state"] == "open":
                r = od["table"].set_index("team").loc[team] if team in set(od["table"].team) else None
                if r is not None:
                    chances = dict(playoffs=r.playoffs, title=r.title, top=r.top, knockouts=od["knockouts"], next=r.next, onto=od["onto"])
        out.append(dict(section=section, season=season, record=rec, elo=elo, moved=moved, rank=rank, teams=len(table),
                        position=position, chances=chances, ladder=[(str(t), float(e)) for t, e in zip(table.team, table.elo)]))
    return out


def same_point(career, team: str, section: str) -> dict:
    """This season after N games against last season after the same N games."""
    m = career.matches
    seasons = sorted(m[(m.section == section) & ((m.home == team) | (m.away == team))].season.unique())
    if not seasons:
        return {}
    now_s = seasons[-1]
    g = TP.games(career, m[(m.section == section) & m.season.isin(seasons[-2:])].match_id)
    g = in_played_order(career, g[g.team == team])
    now = g[g.season == now_s]
    n = len(now)
    out = dict(season=now_s, n=n, now=TP.record(now), last_season=None, then=None)
    if len(seasons) > 1:
        before = g[g.season == seasons[-2]].head(n)
        out.update(last_season=seasons[-2], then=TP.record(before))
    return out


def squad(career, team: str, section, season: str, ids=None) -> pd.DataFrame:
    """Everyone who has played for the team this season here: games, batting and
    bowling, their last 5 scores and a form arrow (form.py: those scores against their own earlier ones, last season's too). Several competitions
    (`section`: a list, with `ids`, the season's matches in them): added up, each innings of the arrow against their own usual in its own competition."""
    m = career.matches
    here = m[m.match_id.isin(set(ids))] if ids is not None else m[(m.section == section) & (m.season == season)]
    ids = here[(here.home == team) | (here.away == team)].sort_values("date", kind="stable").match_id
    of = m.set_index("match_id").section
    many = not isinstance(section, str) and len(section) > 1
    order = {mid: i for i, mid in enumerate(ids)}
    b = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team)]
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.team == team) & (career.bowling.balls > 0)]
    # (several competitions: the last three games of each, or everyone who only plays Tests would look left out after a T20 series)
    last3 = set(ids.groupby(ids.map(of)).tail(3)) if many else set(ids[-3:])
    from .whatfor import jobs
    job = jobs(career, section)
    w = w.assign(o=w.match_id.map(order)).sort_values(["o", "innings_no"], kind="stable")
    # their scores this season (the last five at most) against everything they did here before
    from . import form as F
    so_far = m[m.section.isin(set(here.section)) & (m.date <= here.date.max())].match_id if len(here) else ids
    n_bat, n_bowl = b[b.did_bat].player.value_counts().to_dict(), w.player.value_counts().to_dict()
    z_bat, z_bowl = F.table(career, so_far, "bat", n_bat, n_bat), F.table(career, so_far, "bowl", n_bowl, n_bowl)
    rows = []
    for p, g in b.groupby("player"):
        bb = g[g.did_bat].assign(o=lambda x: x.match_id.map(order)).sort_values(["o", "innings_no"])
        ww = w[w.player == p]
        outs = int(bb.out.sum())
        avg = bb.runs.sum() / outs if outs else np.nan
        # what the average, strike rate and economy are made from, for "how it's worked out" on the site
        parts = dict(runs=int(bb.runs.sum()), outs=outs, bf=int(bb.balls.sum()), inns=len(bb), bruns=int(ww.runs.sum()),
                     bballs=int(ww.balls.sum()), wkts=int(ww.wickets.sum()), binns=len(ww))
        # their last five and how they're going, at what they're in the side for: a bowler's wickets, not their runs
        does = job.get(p, "both")
        balls = does == "bowl" and len(ww) > 0
        rows.append(dict(player=p, job=does, games=g.match_id.nunique(), runs=int(bb.runs.sum()), average=avg,
                         strike_rate=bb.runs.sum() / bb.balls.sum() * 100 if bb.balls.sum() else np.nan,
                         wickets=int(ww.wickets.sum()),
                         economy=ww.runs.sum() / ww.balls.sum() * 6 if ww.balls.sum() else np.nan,
                         last5=" ".join(str(int(x)) for x in ww.wickets.tail(5)) if balls else
                         " ".join(f"{r}{'' if o else '*'}" for r, o in zip(bb.runs.tail(5), bb.out.tail(5))),
                         last5_of="wickets" if balls else "runs",
                         form=F.arrow((z_bowl if balls else z_bat).get(p)),
                         recent=bool(set(g.match_id) & last3),
                         low_run=_low_run(list(bb.runs), list(bb.out)),
                         usual_position=float(bb.position.median()) if len(bb) else np.nan,
                         bowled=bool(len(ww)), parts=parts))
    d = pd.DataFrame(rows, columns=["player", "job", "games", "runs", "average", "strike_rate", "wickets", "economy", "last5", "last5_of",
                                    "form", "recent", "low_run", "usual_position", "bowled", "parts"])
    return d.sort_values(["games", "runs"], ascending=False).reset_index(drop=True)


def _low_run(runs: list[int], outs: list[bool]) -> int:
    """Times out in a row for under 10 at the end (a small score unbeaten is no failure, and ends no lean spell either: as the alerts have it, alerts.form_alerts)."""
    n = 0
    for r, o in zip(reversed(runs), reversed(outs)):
        if r >= 10:
            break
        n += bool(o)
    return n


def alerts(career, team: str, section: str, season: str, sq: pd.DataFrame | None = None, several: bool = False) -> list[str]:
    """What's worth a look in the squad this season: `sq`, `squad`'s table when it's already made (`several`: of several competitions)."""
    sq = squad(career, team, section, season) if sq is None else sq
    out = []
    # only the batters (usually in the top 7): a no. 8 bowler making a few low scores is no news
    for r in sq[(sq.low_run >= 3) & (sq.usual_position <= 7) & (sq.job != "bowl")].itertuples():
        out.append(f"📉 {r.player} has been out {often(r.low_run)} in a row for under 10.")
    if len(sq):
        avg_runs = sq.runs.sum() / max(sq.games.sum(), 1)
        for r in sq[~sq.recent & (sq.games >= 2)].itertuples():
            bats, bowls = r.job != "bowl" and r.runs / r.games > avg_runs * 1.3, r.job != "bat" and r.wickets / r.games >= 1.5
            if bats or bowls:
                out.append(f"🪑 {r.player} isn't in your last 3 XIs{' of any of them' if several else ''} but has "
                           + (f"{counted(r.runs, 'run')} in {counted(r.games, 'game')}" if bats else
                              f"{counted(r.wickets, 'wicket')} in {counted(r.games, 'game')}") + ".")
    return out


def _grade(diff_pct: float) -> str:
    if not np.isfinite(diff_pct):
        return "–"
    for cut, g in ((15, "A"), (5, "B"), (-5, "C"), (-15, "D")):
        if diff_pct >= cut:
            return g
    return "E"


def _results_line(career, mine: pd.DataFrame) -> tuple[str, str, str]:
    """The card's Results: the share won of the games with a result (none yet: no grade, never an E for a washout)."""
    rec = TP.record(mine)
    wp = rec["win_pct"]
    if not np.isfinite(wp):
        return "Results", "–", f"{TP.wdl(rec)}, no game with a result yet"
    return "Results", "A" if wp >= 70 else "B" if wp >= 55 else "C" if wp >= 45 else "D" if wp >= 30 else "E", f"{TP.wdl(rec)} ({wp:.0f}% of games with a result)"


def _form_line(career, mine: pd.DataFrame) -> tuple[str, str, str]:
    """The card's Form: how many of the last five they won, by the share of them (one win from the only one so far was a D: one of five), a match without a result left out."""
    last = in_played_order(career, mine[mine.outcome != "NR"]).tail(5)
    n, w = len(last), int((last.outcome == "W").sum())
    if not n:
        return "Form", "–", "no game with a result yet"
    share = w / n * 5
    return "Form", "A" if share >= 4 else "B" if share >= 3 else "C" if share >= 2 else "D" if share >= 1 else "E", f"won {so_many(w, n)}"


def report_card(career, team: str, section: str, season: str) -> list[tuple[str, str, str]]:
    """(subject, grade, why) for the season so far, each against the average team here."""
    m = career.matches
    ids = m[(m.section == section) & (m.season == season)].match_id
    tt = team_table(career, ids)
    if team not in set(tt.team):
        return []
    me = tt.set_index("team").loc[team]
    avg = tt.mean(numeric_only=True)
    out = []
    tg = TP.games(career, ids)
    out.append(_results_line(career, tg[tg.team == team]))
    d = (me.rpw_for - avg.rpw_for) / avg.rpw_for * 100 if avg.rpw_for else np.nan
    one = lambda v: f"{v:.1f}" if np.isfinite(v) else "–"   # noqa: E731  (no wickets yet: nothing to divide by)
    out.append(("Batting", _grade(d), f"{one(me.rpw_for)} runs per wicket, average team {one(avg.rpw_for)}"
                if np.isfinite(me.rpw_for) else f"no wickets lost yet, average team {one(avg.rpw_for)} runs per wicket"))
    d = (avg.rpw_against - me.rpw_against) / avg.rpw_against * 100 if avg.rpw_against else np.nan
    out.append(("Bowling", _grade(d), f"{one(me.rpw_against)} runs per wicket conceded, average team {one(avg.rpw_against)}"
                if np.isfinite(me.rpw_against) else
                f"no wickets taken yet, average team {one(avg.rpw_against)} runs per wicket conceded"))
    # every catch the side took, also those the scorecard can't give to one player (they count for the team)
    sids = Scope(sections=[section], seasons=[season]).match_ids(career.matches)
    fc = career.fielding[career.fielding.match_id.isin(sids) & (career.fielding.kind == "caught")]
    cpm = (fc.groupby("team").size() / tt.set_index("team").played).dropna()
    if team in cpm.index and cpm.mean() and counts_fielding(career):   # (no fielding on the new site)
        d = (cpm[team] - cpm.mean()) / cpm.mean() * 100
        out.append(("Fielding", _grade(d), f"{cpm[team]:.1f} catches a game, average team {cpm.mean():.1f}"))
    out.append(_form_line(career, tg[tg.team == team]))
    return out


def report_card_together(career, team: str, sections, ids) -> list[tuple[str, str, str]]:
    """`report_card` over several competitions (`ids`: the season's matches in them): each against the average team of its own
    competition, then added up by the matches the side played in it."""
    from .together import apart
    tot = dict(n=0, bat=0.0, bowl=0.0, bat_n=0, bowl_n=0)
    for _, own in apart(career, ids):
        tt = team_table(career, own)
        if team not in set(tt.team):
            continue
        me, avg = tt.set_index("team").loc[team], tt.mean(numeric_only=True)
        n = int(me.played)
        tot["n"] += n
        if avg.rpw_for and np.isfinite(me.rpw_for):
            tot["bat"], tot["bat_n"] = tot["bat"] + n * (me.rpw_for - avg.rpw_for) / avg.rpw_for * 100, tot["bat_n"] + n
        if avg.rpw_against and np.isfinite(me.rpw_against):
            tot["bowl"], tot["bowl_n"] = tot["bowl"] + n * (avg.rpw_against - me.rpw_against) / avg.rpw_against * 100, tot["bowl_n"] + n
    if not tot["n"]:
        return []
    tg = TP.games(career, ids)
    tg = tg[tg.team == team]
    out = [_results_line(career, tg)]
    said = lambda v, good, bad: "level with the average team" if abs(v) < 0.5 else f"{abs(v):.0f}% {good if v > 0 else bad} than the average team"   # noqa: E731
    for what, key, good, bad in (("Batting", "bat", "more runs a wicket", "fewer runs a wicket"), ("Bowling", "bowl", "fewer runs a wicket given away", "more runs a wicket given away")):
        if tot[key + "_n"]:
            v = tot[key] / tot[key + "_n"]
            out.append((what, _grade(v), said(v, good, bad) + ", each format against its own"))
    out.append(_form_line(career, tg))
    return out


def history(career, team: str) -> pd.DataFrame:
    """Every season in every section: record and where they finished."""
    from .competitions import ordered
    from .keep import by_matches
    from .tables import long_over
    m = career.matches
    mine = m[(m.home == team) | (m.away == team)]
    latest = m.groupby("event").season.max()
    has_ko = set(m[m.knockout].event)    # (a competition's honours row reads both: its latest season, and whether
    #                                       it's decided by knockouts)
    rows, rank = [], {s: k for k, s in enumerate(ordered(m, mine.section))}
    for (section, season), g in mine.groupby(["section", "season"]):
        # each season's row kept under the exact contents of every match it reads (that section's season and its
        # competitions' seasons) and each competition's latest season: new matches elsewhere leave it as it is
        events = list(g.event.unique())
        ids = m.match_id[((m.section == section) | m.event.isin(events)) & (m.season == season)]
        rows.append(by_matches(career, "history_row", ids,
                               lambda g=g, section=section, season=season: _history_row(career, team, g, section, season),
                               ("ccstats.myteam",), extra=(team, section, str(season),
                                                          tuple((e, str(latest[e]), e in has_ko, long_over(career, m[(m.event == e) & (m.season == season)])) for e in events))))
    return pd.DataFrame(rows, columns=["section", "season", "played", "won", "lost", "drawn", "tied", "no_result",
                                       "win_pct", "decided", "finish"]).sort_values(
        ["season", "section"], ascending=[False, True], key=lambda c: c.map(rank) if c.name == "section" else c)          # (each season's in the order competitions have everywhere)


def _history_row(career, team: str, g: pd.DataFrame, section, season) -> dict:
    """One season of one section: the team's record and where they finished."""
    from .extras import honours
    from .tables import BILATERAL, league_tables
    m = career.matches
    h = honours(career)
    tg = TP.games(career, g.match_id)
    rec = TP.record(tg[tg.team == team])
    finish = []
    for event in g.event.unique():
        won = h[(h.section == event) & (h.season == season)]
        if len(won) and team in won.champion_teams.iloc[0] and "so far" not in won.how.iloc[0]:
            finish.append(f"🏆 {event}")
            continue
        e = m[(m.event == event) & (m.season == season)]
        if e.competition.iloc[0] in BILATERAL:
            continue
        ko = e[e.knockout & ((e.home == team) | (e.away == team))]
        if len(ko):
            lastko = ko.sort_values("date", kind="stable").iloc[-1]
            finish.append(f"{event}: {lastko.stage or 'knockouts'}")
            continue
        for label, t, _ in league_tables(career, e.match_id):
            if team in set(t.team):
                finish.append(f"{event}: {int(t.index[t.team == team][0])} of {len(t)}"
                              + (f" ({label})" if label not in ("League", "Every team") else ""))
                break
    # (the competition's own name isn't said again beside it: "Ranji Trophy … Ranji Trophy: 7 of 7", 30 December)
    return dict(section=section, season=season, **rec, finish=" · ".join(f.removeprefix(f"{section}: ") if len(finish) == 1 else f for f in finish))


def team_records(career, team: str, section: str) -> list[tuple[str, str]]:
    """The team's own bests in a section: highest and lowest totals, biggest wins, best individual efforts."""
    from .records import of_team
    ids = career.matches[career.matches.section == section].match_id
    rec = of_team(career, ids, team)
    out = []
    for name, col in (("Highest team totals", "team"), ("Lowest completed totals", "team"),
                      ("Biggest wins by runs", "team"), ("Highest individual scores", "team"),
                      ("Best bowling in an innings", "team"), ("Highest partnerships", "team")):
        t = rec.get(name)
        if t is None or t.empty:
            continue
        mine = t[t[col] == team]
        if len(mine):
            r = mine.iloc[0]
            who = "" if name in ("Highest team totals", "Lowest completed totals", "Biggest wins by runs") else f"{r.holder} "
            out.append((name.replace("Highest team totals", "Highest total").replace("Lowest completed totals", "Lowest total")
                        .replace("Biggest wins by runs", "Biggest win").replace("Highest individual scores", "Highest score")
                        .replace("Best bowling in an innings", "Best bowling").replace("Highest partnerships", "Best stand"),
                        f"{who}{r.value}" + (f" v {r.against}" if r.against else "") + f" ({r.date:%b %Y})"))
    return out


def in_played_order(career, g: pd.DataFrame) -> pd.DataFrame:
    """Rows with a match_id, in the order the matches were played (the game can save
    scorecards dated out of order), so "last 5" ends on the latest result."""
    from .records import by_played
    return by_played(career, g)

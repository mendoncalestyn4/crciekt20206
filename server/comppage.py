"""Competitions (stage 2): one competition as it's run (the ODI World Cup, bilateral ODI series, each County
Championship division) in one season: the league table, the title race, the knockouts, every series and the World Test
Championship, as the old site's Competitions page shows them. Every number comes from the same engine functions
with the same words."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ccstats.absent import BadAsk
from ccstats import ahead as AH
from ccstats import odds as OD
from ccstats import whatfor as WF
from ccstats import players as PL
from ccstats import points as PT
from ccstats import rankings as R
from ccstats import seasonal as SN
from ccstats import shapes as SH
from ccstats import tables as T
from ccstats import teamplay as TP
from ccstats import tournament as TN
from ccstats.competitions import event_rank

from . import styleguide as SG
from .cache import kept
from .teampage import fmt, table
from ccstats.stats import counted, kind_of, num, series_score, signed_num

LIMITED_NOTE = (" Net run rate: runs scored per over minus runs conceded per over; a side bowled out counts as having used "
                "its full overs (in a game shortened by rain, the overs it was allowed). Abandoned games don't count, and "
                "in a game decided by the rain rule the side batting first is credited with the rain-rule par score. A "
                "tie settled by a super over counts as a win for the side that won the super over (as the competitions "
                "count it), though the match itself was a tie.")


TABS = ["Tables, brackets and series", "Tournament"]


def chance(v) -> str:
    """A chance in %, never rounded to a certainty it isn't."""
    if v is None or v != v:
        return ""
    return "<1%" if 0 < v < 0.5 else ">99%" if 99.5 <= v < 100 else f"{v:.0f}%"


def choices(career) -> list[dict]:
    """Every competition as it's run, in the agreed order (Tests, ODIs, T20Is, franchise, domestic; the most matches
    first within each), with its seasons (newest first)."""
    m = career.matches
    counts = m.event.value_counts()
    rank = event_rank(m)
    return [dict(event=str(e), matches=int(counts[e]),
                 seasons=[str(s) for s in sorted(m[m.event == e].season.unique(), reverse=True)])
            for e in sorted(counts.index, key=lambda e: rank[e])]


def _every(career) -> dict:
    """Every section of the career at a glance (the old site's "Sections" table, from My team)."""
    sec = T.every_section(career.matches)
    t = table(["Section", "Matches", "Seasons", "First match", "Latest match", "Format", "Level"],
              [[r.section, int(r.matches), r.seasons, f"{r.first:%d %b %Y}", f"{r.last:%d %b %Y}", r.format, r.level]
               for r in sec.itertuples()], num={1})
    t["note"] = ("A section is how the matches are grouped everywhere on the site: international matches by format (all "
                 "Tests, all ODIs, all T20Is, World Cups included), everything else, like the IPL, the T20 Blast and each "
                 "County Championship division, on its own.")
    return t


def page(career, q: dict, mine: list[str], sched: list | None = None) -> dict:
    m = career.matches
    ch = choices(career)
    out: dict = dict(choices=ch, event="", season="", none="")
    if not ch:
        out["none"] = SG.NO_MATCHES
        return out
    out["every"] = kept(career, ("every_section",), lambda: _every(career))
    events = [c["event"] for c in ch]
    event = q.get("event", "")
    if event not in events:   # the competition your team played in last, else the one with the most matches
        mm = m[m.home.isin(mine) | m.away.isin(mine)] if mine else m.iloc[0:0]
        event = str(mm.sort_values("date", kind="stable").event.iloc[-1]) if len(mm) else events[0]
    seasons = next(c["seasons"] for c in ch if c["event"] == event)
    season = q.get("season", "")
    if season not in seasons:
        mm = m[(m.event == event) & (m.home.isin(mine) | m.away.isin(mine))] if mine else m.iloc[0:0]
        season = str(mm.sort_values("date", kind="stable").season.iloc[-1]) if len(mm) else seasons[0]
    tab = q.get("tab", "") if q.get("tab", "") in TABS else TABS[0]
    out.update(event=event, season=season, tabs=TABS, tab=tab)
    sval = next(s for s in m[m.event == event].season.unique() if str(s) == season)
    ids = pd.Index(m[(m.event == event) & (m.season == sval)].match_id)
    out["hosts"] = hosts_part(career, ids)
    if tab == "Tournament":    # (your request of 1 December: the whole tournament at a glance)
        out["tournament"] = kept(career, ("tournament", event, season), lambda: tournament(career, ids, f"{event} {season}"))
        return SG.clean(out)
    key = ("competition", event, season)
    body = kept(career, key, lambda: _body(career, event, sval, ids))
    out.update(body)
    each = (body.get("series") or {}).get("each") or []
    if each:   # the one series picked, match by match: worked out only for it (a season can hold 20 series)
        i = _int(q.get("series", ""), 0, len(each) - 1, 0)
        e = each[i]
        g = m[m.series_id == e["id"]]
        sides = [g.home.iloc[0], g.away.iloc[0]]
        wins = {t: series_score(g, t)[0] for t in sides}
        # told from your side when you play in it, else from the side that won (or leads) it
        side = next((t for t in mine if t in sides), None) or max(sides, key=lambda t: (wins[t], t == sides[0]))
        out["series_pick"] = i
        out["series_one"] = kept(career, ("series_one", e["id"], side), lambda: _series_one(career, dict(e, team=side)))
    if body.get("race_on"):
        out["race"] = _race(career, event, sval, q, mine, sched)
    return SG.clean(out)


def hosts_part(career, ids) -> dict | None:
    """A tournament played with no home side (a World Cup, the Champions Trophy...): who hosted it (the owner's pick,
    ccstats/hosts.py), the countries to pick from (its own teams first), and the hosts' record at the tournaments
    they hosted. None for a competition with home sides."""
    from ccstats import hosts as HO
    from ccstats.competitions import COUNTRIES
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return None
    comp, season = str(m.competition.iloc[0]), str(m.season.iloc[0])
    ed = HO.edition_of(career, comp, season)
    if ed is None:
        return None
    now = HO.hosts_of(career, comp, season)
    teams = list(ed["teams"])
    nations = set(career.matches[career.matches.level == "International"][["home", "away"]].stack())
    others = sorted((set(COUNTRIES) | nations) - set(teams) - {"United Arab Emirates", "United States"})
    rec = HO.host_record(career)
    rows = [[f"{r.competition} {r.year}", r.host, f"{r.won}–{r.lost}", r.finish] for r in rec.itertuples()]
    line = ""
    if len(rec):
        line = HO.said(rec)
    return dict(competition=comp, year=int(ed["year"]), hosts=now, teams=teams, others=others, max=HO.HOSTS_MAX,
                record=table(["Tournament", "Host", "Won–lost", "How far"], rows) if rows else None, line=line)


def set_hosts(settings, b: dict) -> str:
    """Save (or clear) a tournament's hosts in the career's settings: {competition, year, hosts: [up to 3]}."""
    from ccstats import hosts as HO
    comp, year = str(b.get("competition", "")).strip(), b.get("year")
    try:
        year = int(year)
    except (TypeError, ValueError):
        raise BadAsk("Pick the tournament's year.") from None
    if not comp:
        raise BadAsk("Pick the tournament.")
    hosts = HO.clean(b.get("hosts"))
    box = dict(settings.hosts or {})
    k = HO.key(comp, year)
    if hosts:
        box[k] = hosts
    else:
        box.pop(k, None)
    settings.hosts = box
    return (f"{comp} {year}: hosted in {' & '.join(hosts)}" if hosts else f"{comp} {year}: no hosts (neutral grounds)")


def _parts():
    out = {"missing": {}}

    def part(name, fn):
        try:
            out[name] = SG.clean(fn())
        except Exception as e:  # noqa: BLE001 - one part that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"
    return out, part


def _score(inn, mid, team) -> str:
    parts = [f"{r.runs:,}" if r.all_out else f"{r.runs:,}/{r.wickets}{'d' if r.declared else ''}"
             for r in inn[(inn.match_id == mid) & (inn.team == team)].sort_values("innings_no", kind="stable").itertuples()]
    return " & ".join(parts) or "–"


def _body(career, event, season, ids) -> dict:
    m = career.matches
    here = m[m.match_id.isin(ids)]
    inn = career.innings[career.innings.match_id.isin(ids)]
    out, part = _parts()
    bilateral = here.competition.iloc[0] in T.BILATERAL
    limited = here.format.iloc[0] in T.LIMITED
    leagues = T.league_tables(career, ids)
    out["bilateral"] = bool(bilateral)
    out["race_on"] = bool(leagues and not bilateral and not any(x in event for x in ("World XI", "Tour matches")))

    def league():
        if not leagues:
            return None
        groups = []
        for no, (label, t, rule) in enumerate(leagues):
            cols = [("team", "Team"), ("played", "P"), ("won", "W"), ("lost", "L")]
            if t.drawn.any() or not limited:
                cols.append(("drawn", "D"))
            if t.tied.any():
                cols.append(("tied", "T"))
            if t.no_result.any():
                cols.append(("no_result", "NR"))
            if t.points.notna().any():
                cols.append(("points", "Pts"))
            cols += [("nrr", "NRR")] if limited else [("rpw_for", "Runs/wkt"), ("rpw_against", "Conceded/wkt")]
            t = t.assign(bat_first=[f"{w}/{n}" for w, n in zip(t.first_won, t.first_n)], chased=[f"{w}/{n}" for w, n in zip(t.second_won, t.second_n)])
            second = "Won chasing" if limited else "Won batting 2nd"
            cols += [("bat_first", "Won batting 1st"), ("chased", second)]
            if not bilateral:
                ex = SN.table_extras(career, ids, t, label).set_index("team")
                t = t.assign(form=t.team.map(ex.form), home_rec=t.team.map(ex.home), away_rec=t.team.map(ex.away),
                             ppg=t.points / t.played.replace(0, float("nan")), rr_for=t.team.map(ex.rr_for),
                             rr_against=t.team.map(ex.rr_against), moved=[SN.moved_text(v) for v in t.team.map(ex.moved)])
                cols.append(("form", "Last 5"))
                if not here.neutral.all():
                    cols += [("home_rec", "Home W–L"), ("away_rec", "Away W–L")]
                if t.points.notna().any():
                    cols.append(("ppg", "Pts/game"))
                if limited:
                    cols += [("rr_for", "RR for"), ("rr_against", "RR against")]
                cols.append(("moved", "Move"))
            dec = {"nrr": 3, "rpw_for": 2, "rpw_against": 2, "ppg": 2, "rr_for": 2, "rr_against": 2, "points": 0}
            text = {"team", "bat_first", "chased", "form", "home_rec", "away_rec", "moved"}

            def cell(c, v):
                if c == "form":     # (one line: W W L W W kept together, not broken over two: owner's screenshot)
                    return "" if v is None or v != v else str(v).replace(" ", "\u00a0")
                if c in text:
                    return "" if v is None or v != v else str(v)
                if c == "nrr":
                    return signed_num(v, 3)
                return fmt(v, dec.get(c, 0))
            rows = [[cell(c, getattr(r, c)) for c, _ in cols] for r in t.itertuples()]
            g = table([h for _, h in cols], rows, num={i for i, (c, _) in enumerate(cols) if c not in text})
            g["label"] = label if (len(leagues) > 1 or label not in ("League", "Every team")) else ""
            g["teams"] = list(t.team)
            g["badges"] = [0]
            # (what is the stage's own under the last of its tables; what holds for them all once, under the last one)
            own = T.stage_words(label.split(" · ")[0]) if SH.is_second(label) else ""
            nxt = leagues[no + 1][0] if no + 1 < len(leagues) else None
            g["note"] = own.strip() if nxt is not None and SH.is_second(nxt) != SH.is_second(label) else "" if nxt is not None else (
                own + ("Every table: " if len(leagues) > 1 else "") + rule[len(own):] + (LIMITED_NOTE if limited else "") + f" Won batting 1st, {second}: wins out of the games with a result played "
                         "that way." + ("" if bilateral else " Last 5: newest on the right." + (" RR: runs per over scored and conceded." if limited else "") +
                                        " Move: places gained (▲) or lost (▼) since the match day before the latest one."))
            groups.append(g)
        note = ""
        if not bilateral and (any(len(t) < 3 for _, t, _ in leagues) or len(leagues) > 1):
            note = (("Each stage has its own table, the one being played first. " if T.current(leagues) != leagues else "") + "Groups come from the group names on the scorecards (a team's row counts all its league games, "
                    "cross-group ones too). Where the scorecards don't name them, they're worked out from who played "
                    "whom, so they only separate cleanly once each team has played a couple of games.")
        return dict(title="Every team's record" if bilateral else "League table" + ("s" if len(leagues) > 1 else ""),
                    groups=groups, note=note)
    part("league", league)

    def knockouts():
        ko = T.knockouts(career, ids)
        if ko.empty:
            return None
        rounds = []
        for rnd in dict.fromkeys(ko.stage):
            cards = [dict(id=r.match_id, date=f"{r.date:%d %b %Y}", result=r.result,
                          teams=[dict(team=t, score=_score(inn, r.match_id, t), won=t == r.through) for t in (r.home, r.away)])
                     for r in ko[ko.stage == rnd].itertuples()]
            rounds.append(dict(round=rnd, cards=cards))
        champ, line = ko[ko.stage == "Final"], ""
        if len(champ) == 1 and champ.through.iloc[0]:
            line = f"🏆 {champ.through.iloc[0]} · {event} {season} champions"
        elif len(champ) == 1 and champ.format.iloc[0] == "Test" and champ.result_type.iloc[0] in ("draw", "tie"):
            f = champ.iloc[0]   # a drawn World Test Championship Final: the title is shared
            line = f"🏆 {f.home} and {f.away} share the {event} {season} title"
        return dict(rounds=rounds, champion=line)
    part("knockouts", knockouts)

    def series():
        ser = T.series_table(career, ids)
        if ser.empty:
            return None
        pos = PL.player_of_series(career, ids).set_index("series_id")
        job = WF.jobs(career, set(career.matches[career.matches.match_id.isin(set(ids))].section))
        t = table(["Started", "Series", "Score", "Not won", "Result", "Most runs", "Most wickets", "Player of the Series"],
                  [[f"{r.start:%d %b %Y}", r.teams, r.score, r.rest or "–", r.result, r.top_runs, r.top_wickets,
                    f"{pos.player[r.series_id]} ({WF.did(job.get(pos.player[r.series_id]), pos.runs[r.series_id], pos.wickets[r.series_id], 'many', wkts='wkt')})"
                    if r.series_id in pos.index else "–"] for r in ser.itertuples()])
        t["badges"] = [1]
        t["note"] = (f"Player of the Series: the most points over the series ({PT.rule('white' if limited else 'multi')}). No fielding is counted."
                     + (" A match won in a super over counts in the score." if ser.super_over.any() else ""))
        each = []
        for r in ser.itertuples():
            g = m[m.match_id.isin(r.match_ids)].sort_values("date", kind="stable")
            h, a = g.home.iloc[0], g.away.iloc[0]
            each.append(dict(label=f"{r.teams} · {r.score} · {r.result}", team=h, id=r.series_id, teams=r.teams,
                             matches=table(
                ["Match", "Date", h, a, "Result"],
                [[(f"{int(n)}" + (f" of {int(o)}" if pd.notna(o) else "")) if pd.notna(n) else "", f"{d:%d %b %Y}",
                  _score(inn, i, h), _score(inn, i, a), res]
                 for n, o, d, i, res in zip(g.series_match_no, g.series_length, g.date, g.match_id, g.result)],
                links=list(g.match_id))))
        return dict(table=t, each=each)
    part("series", series)

    def wtc():
        w = SN.wtc_matches(career)
        if w.empty or here.format.iloc[0] != "Test" or here.knockout.all():
            return None
        cycles = sorted(int(c) for c in w.cycle.unique())[::-1]
        here_cycle = SN.wtc_cycle(here.date.max())
        tables = {}
        for cyc in cycles:
            wt = SN.wtc_table(career, cyc)
            t = table(["Team", "Series", "P", "W", "L", "D", "T", "Pts", "Of", "PCT %"],
                      [[r.team, int(r.series), int(r.played), int(r.won), int(r.lost), int(r.drawn), int(r.tied),
                        fmt(r.points, 0), fmt(r.available, 0), fmt(r.pct, 2)] for r in wt.itertuples()],
                      num={1, 2, 3, 4, 5, 6, 7, 8, 9})
            t["badges"] = [0]
            t["heading"] = (f"Heading for the final: {wt.team.iloc[0]} ({wt.pct.iloc[0]:.1f}%) and {wt.team.iloc[1]} "
                            f"({wt.pct.iloc[1]:.1f}%).") if len(wt) >= 2 else ""
            tables[str(cyc)] = t
        return dict(cycles=[dict(key=str(c), label=f"{c}–{str(c + 2)[-2:]}") for c in cycles],
                    cycle=str(here_cycle if here_cycle in cycles else cycles[0]), tables=tables,
                    note="The real system: 12 points for a win, 6 for a tie, 4 for a draw, ranked by the percentage of the "
                         "points played for that were won (PCT); teams level on PCT are split by more finished series won, then "
                         "runs per wicket (runs scored per wicket lost, over runs given away per wicket taken). Only Tests between the nine WTC sides count (Australia, "
                         "Bangladesh, England, India, New Zealand, Pakistan, South Africa, Sri Lanka, West Indies), in "
                         "two-year cycles from June of an odd year; the top two meet in the final. Over-rate penalties "
                         "aren't on the scorecards, so they aren't taken off.")
    part("wtc", wtc)
    return out


def _series_one(career, e: dict) -> dict:
    """One series in full: the ladder from one side's view (`team`), the most runs and wickets, and Team of the
    series (for a series of 2 or more matches)."""
    out, part = _parts()
    part("ladder", lambda: SG.series_of(career, e["id"], e["team"]))
    ids = list(career.matches[career.matches.series_id == e["id"]].match_id)
    part("xi", lambda: _series_xi(SN.best_xi(career, ids), f"Team of the series · {e['teams']}") if len(ids) >= 2 else None)
    part("tournament", lambda: tournament(career, ids, f"the series ({e['teams']})", series=True))
    out["team"] = e["team"]
    return SG.clean(out)


def _series_xi(xi, title) -> dict:
    """Team of the series, picked as Season review's Team of the Season is (by role, from the numbers)."""
    from .reviewpage import _xi
    out = _xi(xi, title)
    if not xi.empty:
        out["badges"] = [3]
    return out


def _int(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def _race(career, event, season, q, mine, sched=None) -> dict:
    """The title race: everyone's chances now (played out 4,000 times) and after every match day."""
    out, part = _parts()

    def race():
        ko = TP.has_knockouts(career, event)
        m = career.matches[(career.matches.event == event) & (career.matches.season == season)]
        d = TP.qualification_defaults(career, event, season)
        many = d["groups"] > 1
        games = _int(q.get("games"), 1, 60, d["games"])
        places = _int(q.get("places"), 1, 16, d["places"])
        extra = _int(q.get("extra"), 0, 8, int(d.get("extra", 0))) if many else 0
        mine_left = AH.known_games(career, AH.schedules(career, sched), event, season)     # (the games of your schedule, against the sides it names)
        k = (event, str(season), games, places, extra, tuple(mine_left))
        # (only what was changed on the page is asked for: the stage before this one is played its own way)
        ask = dict(games=games if games != d["games"] else None, places=places if places != d["places"] else None,
                   extra=extra if many and extra != int(d.get("extra", 0)) else None, known=mine_left)
        now = kept(career, ("odds",) + k, lambda: OD.odds_with_change(career, event, season, **ask))
        hist = kept(career, ("odds-history",) + k, lambda: OD.odds_history(career, event, season, **ask))
        col, what = ("title", "the title") if ko else ("top", "topping the table")
        if now["state"] == "open" and len(hist):   # the latest point is the table's own (played out more times)
            latest = hist.date == hist.date.max()
            hist = hist.copy()
            hist.loc[latest, col] = hist.loc[latest, "team"].map(now["table"].set_index("team")[col]).values
        teams = sorted(set(hist.team)) if len(hist) else []
        fav = hist[hist.date == hist.date.max()].sort_values(col, ascending=False, kind="stable").team.iloc[0] if len(hist) else ""
        pick = q.get("pick", "")
        if pick not in teams:
            pick = next((t for t in mine if t in teams), fav)
        res = dict(knockouts=bool(ko), many=bool(many), games=games, places=places, extra=extra, default_games=d["games"],
                   default_places=d["places"], default_extra=int(d.get("extra", 0)), state=now["state"], what=what,
                   teams=teams, pick=pick, groups=[], lines=[], shows="", note="")
        if now["state"] == "open":
            t = now["table"].sort_values(["group", col], ascending=[True, False])
            ch, onto = now.get("change") or {}, now["onto"]
            for grp, g in t.groupby("group", sort=False):
                rows = []
                for r in g.itertuples():
                    delta = ch.get(r.team, float("nan"))
                    move = ("" if delta != delta else f"▲ {delta:.0f}" if delta >= 0.5 else
                            f"▼ {-delta:.0f}" if delta <= -0.5 else "–")
                    rows.append([r.team, int(r.played), f"{r.points:.0f}", int(r.left)]
                                + ([chance(r.next)] if onto else []) + ([chance(r.playoffs), chance(r.title)] if ko else [chance(r.top)]) + [move])
                gt = table(["Team", "Played", "Pts", "Left"] + ([onto, "Knockouts", "Title"] if onto else ["Through", "Title"] if ko else ["Top"]) + ["Change"],
                           rows, num={1, 2, 3}, hi=[x == pick for x in g.team])
                gt["label"] = str(grp) if now["groups"] > 1 else ""
                gt["badges"] = [0]
                res["groups"].append(gt)
            since = now.get("since")
            res["caption"] = ("Chances from playing the rest of the league season out 4,000 times."
                              + (f" Change: since before the games of {since:%d %b}." if since is not None else "")
                              + (f" {counted(now['unseen'], 'side')} {'has' if now['unseen'] == 1 else 'have'} still to play a first game: they take their share of the chances, "
                                 "and stand here once they have." if now["unseen"] else ""))
        elif now["state"] == "league over":
            res["caption"] = "The league stage is over" + (" (see the knockouts below)." if m.knockout.any() else
                                                           "; its knockouts aren't among your scorecards." if ko else ".")
        if len(hist) and hist.date[hist[col].notna()].nunique() > 1:          # (one day with a chance is no line: an empty chart with two dots at its end, 25 December)
            res["lines"] = [dict(team=tm, points=[dict(date=f"{d:%Y-%m-%d}", chance=round(float(v), 1))
                                                  for d, v in zip(g.date, g[col])])
                            for tm, g in hist.sort_values("date", kind="stable").groupby("team")]
            # only the days the side has a chance worked out (a side can have none on some days: idxmax of nothing
            # would be an error in pandas 3)
            mine_h = hist[(hist.team == pick) & hist[col].notna()].sort_values("date", kind="stable")
            if len(mine_h):
                best = mine_h.loc[mine_h[col].idxmax()]
                known = hist.dropna(subset=[col])
                fav_days = known.loc[known.groupby("date")[col].idxmax()].team.value_counts()
                decided = now["state"] != "open" and mine_h[col].iloc[-1] in (0, 100)
                res["shows"] = (f"{pick}: {chance(mine_h[col].iloc[0])} after the first match day, at best "
                                f"{chance(best[col])} (after {best.date:%d %b}), {chance(mine_h[col].iloc[-1])} "
                                f"{'at the end' if decided else 'now'}. {fav_days.index[0]} were the favourites most "
                                f"often ({fav_days.iloc[0]} of {known.date.nunique()} match days).")
                res.update(is_=f"Each side's chance of {what} after every match day of the league.", best_label="Favourite most often",
                           best=f"{fav_days.index[0]}, {fav_days.iloc[0]} of {known.date.nunique()} match days"
                                + (f" · {pick} at best {chance(best[col])}" if pick != fav_days.index[0] else ""))
            res["for_"] = f"See when the race for {what} turned, and how much each result moved a side's chances."
        limited = career.matches[career.matches.event == event].format.iloc[0] in T.LIMITED
        # (which games were left: on a day gone by the ones that really followed, in a season being played your schedule's and the rest worked out)
        n = len(mine_left)
        left = (". On each day gone by, the games left are the ones that really followed" if now["state"] != "open" else
                f". {counted(n, 'game')} left {'is' if n == 1 else 'are'} in your schedule and {'is' if n == 1 else 'are'} played out against the sides it "
                "names; the others are worked out from the games per team above and who has met whom least" if n else
                ". The scorecards don't hold the fixture list, so the games left are worked out from the games per team above and who has met whom "
                "least (add yours in Fixtures and they count as they are)")
        res["note"] = ("How it's worked out: each game still to play is decided by the two sides' team ratings (the Elo on "
                       "the Rankings page), with this competition's share of " + ("no results" if limited else "draws")
                       + left + ". Ties on points go to wins, then net run rate."
                       + (f" The {now['onto']} and the knockouts are played the way this competition plays them." if ko and now["onto"] else
                          " The knockouts are played the way this competition plays them." if ko else "")
                       + " The chart shows each side's chance after every match day of the league, and at the end. " + R.chance_line(career, career.matches[career.matches.event == event].section.iloc[0]))
        return res
    part("race", race)
    return out


def _f(v, d=1) -> str:
    return fmt(v, d)


def tournament(career, ids, what: str, series: bool = False) -> dict:
    """The tournament (or one series) at a glance, your request of 1 December: the best player, batter, bowler and
    all-rounder; every team ranked with its batting and bowling; who's batting and bowling best; the best openers,
    batting pairs and bowling pairs. Each part on its own, so one that can't be worked out never stops the others."""
    out, part = _parts()
    ids = pd.Index(ids)
    word = "series" if series else "tournament"

    def awards():
        a = TN.awards(career, ids)
        job = WF.jobs(career, set(career.matches[career.matches.match_id.isin(set(ids))].section))
        if a["player"] is None:
            return dict(none=f"No runs or wickets in this {word} yet.")
        rows = []
        for key, label in (("player", f"Player of the {word}"), ("batter", "Best batter"), ("bowler", "Best bowler"),
                           ("all_rounder", "Best all-rounder")):
            x = a[key]
            if x is None:
                rows.append([label, "–", "–", "No one yet" if key != "all_rounder" else
                             "No one has a quarter of their points from both batting and bowling", "–"])
                continue
            # (the best batter by runs, the best bowler by wickets, the player of it by what they're in a side for)
            does = {"batter": "bat", "bowler": "bowl", "all_rounder": "both"}.get(key) or job.get(x["player"], "both")
            rows.append([label, x["player"], x["team"], f"{WF.did(does, x['runs'], x['wickets'], 'many', wkts='wkt')}"
                         f" in {counted(x['matches'], 'match')}", num(round(x["points"]))])
        t = table(["Award", "Player", "Team", "In the " + word, "Points"], rows, num={4})
        t["note"] = (f"Points, as for Player of the Series: {PT.rule(kind_of(career.matches[career.matches.match_id.isin(set(ids))]))}. Best batter: the most points with the "
                     "bat; best bowler: the most with the ball; best all-rounder: the most in all with at least a quarter from each. No fielding is counted.")
        return t
    part("awards", awards)

    def teams():
        d = TN.team_ranks(career, ids)
        if d.empty:
            return None
        # (draws, ties and washouts each have their column when there were any, so a row adds up to its P: until 25 December a game without a result was in none)
        m = career.matches[career.matches.match_id.isin(ids)]
        multi = kind_of(m) == "multi"
        more = [(c, h) for c, h in (("drawn", "D"), ("tied", "T"), ("no_result", "NR")) if d[c].any() or c == "drawn" and multi]
        # (the names the team pages use: Runs/wkt, Run rate, Conceded/wkt, Econ)
        cols = ["Rank", "Team", "P", "W", "L", *(h for _, h in more), "Runs/wkt", "Run rate", "Conceded/wkt", "Econ"]
        t = table(cols, [[int(r.rank), r.team, int(r.played), int(r.won), int(r.lost), *(int(getattr(r, c)) for c, _ in more),
                          f"{_f(r.bat_avg)} ({int(r.bat_avg_rank)})", f"{_f(r.run_rate, 2)} ({int(r.run_rate_rank)})",
                          f"{_f(r.bowl_avg)} ({int(r.bowl_avg_rank)})", f"{_f(r.economy, 2)} ({int(r.economy_rank)})"]
                         for r in d.itertuples()], num=set(range(len(cols))) - {1})
        over = ((m.result_type == "tie") & (m.tiebreak_winner != "") & m.format.isin(T.LIMITED)).any()
        t["note"] = ("Each team's batting (runs per wicket and runs per over) and bowling (runs per wicket and runs per over "
                     "given away), with its rank in brackets; ranked overall by the average of those four ranks, then by wins. A team "
                     "with few games can rank high on little: look at P." + (" A tie settled by a super over is a win for the side that won it, as in the league table." if over else ""))
        return t
    part("teams", teams)

    def batting():
        d = TN.batting(career, ids)
        if d.empty:
            return None
        # (Bdry balls %: the share of balls faced that went for four or six, your request of 1 December)
        t = table(["Player", "Team", "Inns", "NO", "Runs", "HS", "Avg", "SR", "50", "100", "4s", "6s", "Bdry balls %"],
                  [[r.player, r.team, int(r.innings), int(r.not_outs), int(r.runs), f"{int(r.high)}{'*' if r.high_not_out else ''}",
                    _f(r.average, 2), _f(r.strike_rate, 1), int(r.fifties), int(r.hundreds), int(r.fours), int(r.sixes),
                    _f((r.fours + r.sixes) / r.balls * 100 if r.balls else np.nan, 1)]
                   for r in d.head(25).itertuples()], num={2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12},
                  parts=[dict(runs=int(r.runs), outs=int(r.innings - r.not_outs), bf=int(r.balls), inns=int(r.innings)) for r in d.head(25).itertuples()])
        t["note"] = f"Every batter in the {word}, most runs first (the top 25)."
        return t
    part("batting", batting)

    def bowling():
        d = TN.bowling(career, ids)
        if d.empty:
            return None
        ov = lambda b: f"{b // 6}.{b % 6}" if b % 6 else f"{b // 6}"  # noqa: E731
        t = table(["Player", "Team", "Inns", "Overs", "Runs", "Wkts", "Best", "Avg", "Econ", "SR", "4w", "5w"],
                  [[r.player, r.team, int(r.innings), ov(int(r.balls)), int(r.runs), int(r.wickets),
                    f"{int(r.best_wickets)}/{int(r.best_runs)}", _f(r.average, 2), _f(r.economy, 2), _f(r.strike_rate, 1),
                    int(r.fours), int(r.fives)] for r in d.head(25).itertuples()], num={2, 3, 4, 5, 6, 7, 8, 9, 10, 11},
                  parts=[dict(bruns=int(r.runs), wkts=int(r.wickets), bballs=int(r.balls), binns=int(r.innings)) for r in d.head(25).itertuples()])
        t["note"] = f"Every bowler in the {word}, most wickets first, then the lower average (the top 25)."
        return t
    part("bowling", bowling)

    def stands(openers: bool):
        d = TN.pairs(career, ids, openers=openers)
        if d.empty:
            return dict(none=f"No pair has {TN.MIN_STANDS} stands together{' opening' if openers else ''} yet.")
        t = table(["Pair", "Team", "Stands", "Runs", "Avg", "Best", "Unbroken"],
                  [[r.pair, r.team, int(r.stands), int(r.runs), _f(r.average, 1), f"{int(r.best)}{'*' if r.best_unbroken else ''}",
                    int(r.unbroken)] for r in d.head(10).itertuples()], num={2, 3, 4, 5, 6},
                  parts=[dict(runs=int(r.runs), outs=int(r.stands - r.unbroken), what="stands") for r in d.head(10).itertuples()])
        t["note"] = (f"{'Opening stands only' if openers else 'Every stand, for any wicket'}: the runs the pair put on together, "
                     f"most first, with the average stand (runs ÷ the stands that were broken, as everywhere on the site, "
                     f"as a batting average is over the times out); pairs with {TN.MIN_STANDS} or more stands.")
        return t
    part("openers", lambda: stands(True))
    part("pairs", lambda: stands(False))

    def bowl_pairs():
        d = TN.bowling_pairs(career, ids)
        if d.empty:
            return dict(none=f"No two bowlers of one team have bowled in {TN.MIN_TOGETHER} matches together yet.")
        t = table(["Pair", "Team", "Mat", "Wkts", "Runs", "Avg", "Econ"],
                  [[r.pair, r.team, int(r.matches), int(r.wickets), int(r.runs), _f(r.average, 2), _f(r.economy, 2)]
                   for r in d.head(10).itertuples()], num={2, 3, 4, 5, 6},
                  parts=[dict(bruns=int(r.runs), wkts=int(r.wickets), bballs=int(r.balls)) for r in d.head(10).itertuples()])
        t["note"] = (f"Two bowlers of one team over the matches both bowled in (the scorecards don't show who bowled in "
                     f"tandem, over by over): their wickets and runs together, most wickets first; pairs with "
                     f"{TN.MIN_TOGETHER} or more matches together.")
        return t
    part("bowl_pairs", bowl_pairs)
    out["what"] = what
    return SG.clean(out)

"""Season (stage 2): a whole season, April to March, on one calendar (every result, and your fixtures still to come);
every bilateral series and how it stands (with each side's chance of winning the ones still going); and how far each
competition has got: as the old site's Season page shows them, with the same engine functions and words. For every competition
together ("Overall", as it opens), for one, or for any ticked (the owner's rule of 23 December)."""

from __future__ import annotations

import json

import calendar as CAL

import pandas as pd

from ccstats import ahead as AH
from ccstats import extras as E
from ccstats import fixtures as FX
from ccstats import hidden
from ccstats import rankings as R
from ccstats import seasonal as SN
from ccstats import shapes as SH
from ccstats import tables as T
from ccstats import winprob as WP
from ccstats.competitions import shown_name
from ccstats.competitions import ordered as in_order

from . import styleguide as SG
from .cache import kept
from .teampage import table
from ccstats.stats import counted, series_score
from ccstats.stats import on_day

TABS = ["Calendar", "Series tracker", "Season progress"]
SEASON_MONTHS = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]   # April to March
SHORT = {"Test": "T", "ODI": "O", "T20I": "20", "T20": "20", "The Hundred": "100", "List A": "LA", "First-class": "FC"}
LETTERS = {"T": "Test", "FC": "first-class", "O": "ODI", "LA": "one-day (List A)", "20": "T20", "100": "the Hundred"}


def _letters(played, todo) -> str:
    """What the letters on the calendar stand for, of the formats on it (until 30 December always "T = Test, O = ODI, 20 = T20", beside days marked FC and LA)."""
    here = {SHORT.get(f, "") for f in [*played.format.unique(), *(todo.format.unique() if todo is not None and len(todo) else [])]}
    said = [f"{k} = {v}" for k, v in LETTERS.items() if k in here]
    return f" {', '.join(said)}." if said else ""


VENUE_WORD = {"home": "at home", "away": "away", "neutral": "neutral venue"}
ALL = "All teams"


def season_of(d) -> int:
    """The year a season starts in: April 2026 to March 2027 is the 2026 season."""
    d = pd.Timestamp(d)
    return d.year if d.month >= 4 else d.year - 1


def season_label(y: int) -> str:
    return f"{y}–{str(y + 1)[-2:]} (Apr {y} – Mar {y + 1})"


def page(career, q: dict, mine: list[str], sched: list[dict]) -> dict:
    m = career.matches
    teams = sorted(set(m.home) | set(m.away))
    team = q.get("team", "")
    if team != ALL and team not in teams:
        team = next((t for t in mine if t in teams), ALL)
    tab = q.get("tab", "") if q.get("tab", "") in TABS else TABS[0]
    out = dict(teams=[ALL] + teams, team=team, tabs=TABS, tab=tab, none="")
    if m.empty:
        out["none"] = SG.NO_MATCHES
        return out
    out["options"], out["ticked"] = options, ticked = picked(career, team, q.get("section", ""))
    if team != ALL:
        out["ranks"] = kept(career, ("season-ranks", team), lambda: _ranks(career, team))
        out["ranks"] = dict(out["ranks"], rows=[x for x in out["ranks"]["rows"] if x["section"] in ticked])
    only = None if ticked == options else tuple(ticked)          # (every competition: nothing to leave out)
    if tab == "Calendar":
        # kept like the other tabs, under everything it depends on (the picks and your schedule)
        out["calendar"] = kept(career, ("season-calendar", team, q.get("view", ""), str(q.get("season", "")),
                                        q.get("month", ""), json.dumps(sched, sort_keys=True, default=str), only),
                               lambda: _calendar(career, team, q, sched, only))
    elif tab == "Series tracker":
        out["series"] = kept(career, ("series-tracker", team, only), lambda: _series(career, team, only))
    else:
        out["progress"] = kept(career, ("season-progress", team, only), lambda: _progress(career, team, only))
    return SG.clean(out)


def picked(career, team: str, asked: str) -> tuple[list[str], list[str]]:
    """(the competitions this team has played in, in the agreed order; the ones ticked, all of them when none of those asked for is theirs)."""
    m = career.matches
    theirs = m if team == ALL else m[(m.home == team) | (m.away == team)]
    options = list(in_order(m, theirs.section.unique()))
    return options, [s for s in options if s in str(asked).split("|")] or options


def _ranks(career, team) -> dict:
    """Where the team ranks this season (its latest April-to-March season) in each format it has played: by runs
    scored off the bat and by wickets taken, among every team in that competition this season (the stage 3 ranking,
    counted to the latest match)."""
    m = career.matches
    year_of = SN.april_of(career)
    mine = m[(m.home == team) | (m.away == team)]
    if mine.empty:
        return dict(rows=[], season="")
    y = int(year_of[mine.sort_values("date", kind="stable").match_id.iloc[-1]])
    here = m[m.match_id.map(year_of) == y]
    rows = []
    for sec in in_order(m, mine[mine.match_id.map(year_of) == y].section.unique()):   # the agreed order
        t = R.team_totals(career, here[here.section == sec].match_id)
        r = t[t.team == team].iloc[0]
        rows.append(dict(section=sec, teams=len(t), matches=int(r.matches), runs=int(r.runs), wickets=int(r.wickets),
                         runs_rank=int(r.runs_rank), wickets_rank=int(r.wickets_rank),
                         runs_top=t.team.iloc[0], wickets_top=t.sort_values(["wickets", "team"], ascending=[False, True]).team.iloc[0]))
    return dict(rows=rows, season=season_label(y),
                note=("Every team in each competition this season, ranked by runs scored off the bat and wickets taken "
                      "(run-outs included), to the latest match. A side that has played more games can be higher on "
                      "totals: the matches are shown beside them."))


def _tracked(career, team, sched, only=None):
    if team == ALL:
        return None
    try:
        t = FX.tracked(career, sched, (team,))
    except Exception as e:  # noqa: BLE001 - a schedule that can't be read never stops the calendar
        hidden.note(e, "the season's calendar: the schedule")
        return None
    if not len(t):
        return None
    t = t[(t.team == team) & t.status.isin(["to come", "next"])]
    return t if only is None else t[pd.Series([AH._section(career, team, r) in only for r in t.itertuples()], index=t.index, dtype=bool)]


def _calendar(career, team, q, sched, only=None) -> dict:
    m = career.matches
    games = m if team == ALL else m[(m.home == team) | (m.away == team)]
    if only is not None:
        games = games[games.section.isin(only)]
    todo = _tracked(career, team, sched, only)
    year_of = SN.april_of(career)   # a tournament whole to its season
    seasons = sorted({int(year_of[i]) for i in games.match_id}
                     | ({season_of(d) for d in todo.anchor.dropna()} if todo is not None and "anchor" in todo else set()),
                     reverse=True)
    out: dict = dict(view="month" if q.get("view") == "month" else "season", seasons=[
        dict(key=str(y), label=season_label(y)) for y in seasons], season="", months=[], month="", today="")
    if not seasons:
        out["none"] = "No matches yet."
        return out
    latest = games.date.max() if len(games) else None
    nxt = todo.anchor.min() if todo is not None and len(todo) and todo.anchor.notna().any() else None
    last_id = games.sort_values("date", kind="stable").match_id.iloc[-1] if len(games) else None
    now = season_of(nxt) if nxt is not None else int(year_of[last_id]) if last_id is not None else seasons[0]
    y = int(q["season"]) if str(q.get("season", "")).isdigit() and int(q["season"]) in seasons else (now if now in seasons else seasons[0])
    out["season"] = str(y)
    if pd.notna(m.date.max()):
        out["today"] = f"{m.date.max():%Y-%m-%d}"
    months_all = sorted({(d.year, d.month) for d in games.date}
                        | ({(a.year, a.month) for a in todo.anchor.dropna()} if todo is not None else set()), reverse=True)
    out["months"] = [dict(key=f"{yy}-{mm:02d}", label=f"{CAL.month_name[mm]} {yy}") for yy, mm in months_all]
    if out["view"] == "month":
        keys = [x["key"] for x in out["months"]]
        mk = q.get("month", "") if q.get("month", "") in keys else (f"{latest:%Y-%m}" if latest is not None else keys[-1])
        out["month"] = mk
        yy, mm = int(mk[:4]), int(mk[5:])
        out["grid"] = [_month(career, team, games, todo, yy, mm)]
    else:
        mine = games[games.match_id.map(year_of) == y]      # this season's games, a tournament kept whole
        # a tournament of this season started before April (the IPL on 29 March) or ran past March: its games go in
        # April's (or March's) tile, listed at the top with their dates, so its record matches its points table
        before = mine[mine.date < pd.Timestamp(f"{y}-04-01")].sort_values("date", kind="stable")
        after = mine[mine.date > pd.Timestamp(f"{y + 1}-03-31")].sort_values("date", kind="stable")
        months = [(y if mo >= 4 else y + 1, mo) for mo in SEASON_MONTHS]
        out["grid"] = [_month(career, team, mine, todo, yy, mm, also=before if i == 0 else after if i == 11 else None)
                       for i, (yy, mm) in enumerate(months)]
        for idx, extra in ((0, before), (11, after)):
            if len(extra):
                mo = out["grid"][idx]
                mo["extra"] = [_chip(r, team) for r in extra.itertuples()]
                mo["mark"] = on_day(extra.date.iloc[0], '%b') if idx == 0 else f"to {on_day(extra.date.iloc[-1], '%b')}"
                played = [c for c in mo["extra"] if c["kind"] in ("W", "L", "D", "T", "NR")]
                mo["won"] += sum(c["kind"] == "W" for c in played)
                mo["lost"] += sum(c["kind"] == "L" for c in played)
                mo["drawn"] += sum(c["kind"] == "D" for c in played)
                mo["played"] += len(played) if team != ALL else len(extra)
        if team != ALL:   # the best month lit up: the most wins over defeats (more games first among equals)
            busy = [i for i, mo in enumerate(out["grid"]) if mo["played"]]
            good = [i for i in busy if out["grid"][i]["won"] > out["grid"][i]["lost"]]        # ("Best month: October, 0 won and 0 lost": a month they didn't win isn't one, 25 December)
            if len(busy) > 1 and good:            # (one month played isn't the best of anything)
                best = max(good, key=lambda i: (out["grid"][i]["won"] - out["grid"][i]["lost"], out["grid"][i]["played"], -i))
                out["grid"][best]["best"] = True
    span = games[games.match_id.map(year_of) == y] if out["view"] == "season" else \
        games[(games.date.dt.year == int(out["month"][:4])) & (games.date.dt.month == int(out["month"][5:]))]
    when = season_label(y) if out["view"] == "season" else CAL.month_name[int(out["month"][5:])] + " " + out["month"][:4]
    # the bar over the twelve months: what was played, and each competition's own record (for every team: how many matches)
    from .teamlook import kind_in
    bar = [dict(section=x, kind=kind_in(career, x), played=len(g), **(_tally([FX._outcome(r, team) for r in g.itertuples()]) if team != ALL else {}))
           for x in in_order(m, span.section.unique()) for g in [span[span.section == x]]]
    left = 0
    if todo is not None and len(todo) and "anchor" in todo:
        a = todo.anchor.dropna()
        left = int(((a.map(season_of) == y) if out["view"] == "season" else (a.dt.year == int(out["month"][:4])) & (a.dt.month == int(out["month"][5:]))).sum())
    out["bar"] = dict(left=left, when=f"{y}–{str(y + 1)[-2:]}" if out["view"] == "season" else when, played=int(len(span)), sections=bar,
                      **({k: sum(b[k] for b in bar) for k in ("won", "drawn", "lost", "other")} if team != ALL else {}))
    if team != ALL:
        w = int((span.winner == team).sum())
        lost = int(((span.winner != team) & (span.winner != "")).sum())
        out["caption"] = ("Green: won · red: lost · grey: drawn, tied or no result · dashed: still to come (from your schedule; "
                          f"a series without dates is listed at the foot of its month).{_letters(span, todo)} Click a "
                          "result for its scorecard.")
        shows = f"{team} in {when}: played {len(span)}, won {w}, lost {lost}."
        best = next((mo for mo in out.get("grid", []) if mo.get("best")), None)
        if best and out["view"] == "season":
            shows += f" The best month: {best['name']} {best['year']}, {best['won']} won and {best['lost']} lost."
        out["shows"] = shows
        one = next((mo for mo in out.get("grid", []) if mo["played"]), None)         # (a season with games in one month only: that month, best of nothing)
        out.update(is_=f"Every {team} match in {when} on its day" + (", month by month." if out["view"] == "season" else "."),
                   best_label="Best month" if out["view"] == "season" else "Record",
                   best=(f"{best['name']} {best['year']}, {best['won']} won and {best['lost']} lost" if best else "none with more wins than defeats yet" if sum(bool(mo["played"]) for mo in out["grid"]) > 1
                         else f"all of it in {one['name']} {one['year']}, {one['won']} won and {one['lost']} lost" if one else "No results yet.")
                   if out["view"] == "season" else f"played {len(span)}, won {w}, lost {lost}")
        out["for_"] = "When the season's cricket falls: the busy months and the quiet ones, and which went well."
    else:
        out["caption"] = "Hover a day for its games; pick a team to see its results and fixtures to come."
        busiest = max(out.get("grid", []), key=lambda mo: mo["played"], default=None) if out["view"] == "season" else None
        out["shows"] = f"{counted(len(span), 'match')} in {when}." + (
            f" The busiest month: {busiest['name']} {busiest['year']}, {counted(busiest['played'], 'match')}." if busiest and busiest["played"] else "")
        out.update(is_=f"Every match in {when} on its day" + (", month by month." if out["view"] == "season" else "."),
                   best_label="Busiest month" if out["view"] == "season" else "Matches",
                   best=(f"{busiest['name']} {busiest['year']}, {counted(busiest['played'], 'match')}" if busiest and busiest["played"]
                         else "No matches yet.") if out["view"] == "season" else counted(len(span), "match"))
        out["for_"] = "When the season's cricket falls: the busy months and the quiet ones."
    return out


def _tally(outs: list[str]) -> dict:
    """Results counted: won, drawn, lost, and the rest (tied, no result)."""
    n = {k: outs.count(k) for k in ("W", "D", "L")}
    return dict(won=n["W"], drawn=n["D"], lost=n["L"], other=len(outs) - sum(n.values()))


def _chip(r, team) -> dict:
    """A game played just outside the season's twelve months but part of it (the IPL's 29 March start)."""
    if team == ALL:
        return dict(kind="N", text=f"{on_day(r.date, '%b')} · {r.home} v {r.away}", tip=r.result, id=r.match_id)
    opp = r.away if r.home == team else r.home
    o = FX._outcome(r, team)
    return dict(kind=o, text=f"{on_day(r.date, '%b')} · {o} v {opp}", tip=f"v {opp} · {r.format} · {r.result}", id=r.match_id, opp=opp, code=SHORT.get(r.format, r.format[:2]))


def _month(career, team, games, todo, yy: int, mm: int, also=None) -> dict:
    """One month: each day's chips (a result, a game to come, or for every team a count) and the month's notes."""
    g = games[(games.date.dt.year == yy) & (games.date.dt.month == mm)].sort_values(["date", "match_id"])
    days: dict[int, list[dict]] = {}
    notes: list[dict] = []
    foot: dict = {}
    coming: list[dict] = []
    if team == ALL:
        for d, x in (g.groupby(g.date.dt.day) if len(g) else []):
            tip = "\n".join(f"{r.home} v {r.away} · {r.result}" for r in x.itertuples())
            r0 = x.iloc[0]
            # the small month has room for the number only (the words at the size picked in stage 6 don't fit); the
            # big month and the hover say it in full
            days[int(d)] = [dict(kind="N", text=str(len(x)), long="1 game" if len(x) == 1 else f"{len(x)} games", tip=tip,
                                 id=r0.match_id if len(x) == 1 else None,
                                 games=[dict(id=r.match_id, text=f"{r.home} v {r.away}", result=r.result) for r in x.itertuples()])]
    else:
        for r in g.itertuples():
            opp = r.away if r.home == team else r.home
            o = FX._outcome(r, team)
            venue = "neutral" if r.neutral else ("home" if r.home == team else "away")
            days.setdefault(r.date.day, []).append(dict(
                kind=o, text=f"{o}" + ("" if o == "NR" else f" {SHORT.get(r.format, r.format[:2])}"), opp=opp, code=SHORT.get(r.format, r.format[:2]),
                tip=f"v {opp} · {r.format} · {VENUE_WORD[venue]} · {r.result}", id=r.match_id,
                long=f"{o} v {opp}", event=shown_name(r.section, r.event)))
        # who they played that month: "v Afghanistan · Tests 0–1", "Indian Premier League 5–3" (and the same for the month's foot)
        parts: dict = {}
        # the month's line counts the tournament's games just outside the season's months too (also), as its record does
        for r in (pd.concat([also, g]) if also is not None and len(also) else g).itertuples():
            opp = r.away if r.home == team else r.home
            bilateral = r.competition in ("Test", "ODI", "T20I") or r.series_id
            who = f"v {opp}" if bilateral else shown_name(r.section, r.event)
            k = (who, FX.plural(r.format, 2).split(" ", 1)[1] if bilateral else "")
            parts.setdefault(k, []).append(FX._counted(r, team))         # (as a series' score and a points table count it: a super over's winner has won)
            foot.setdefault(k, dict(opp=opp if bilateral else "", comp="" if bilateral else r.section, name=k[1] if bilateral else who, code=SHORT.get(r.format, r.format[:2])))
        for k, outs in parts.items():
            foot[k].update(_tally(outs))
        for (who, fm), outs in parts.items():
            w, lo = outs.count("W"), outs.count("L")
            other = [f"{outs.count(k)} {k}" for k in ("D", "T", "NR") if outs.count(k)]
            notes.append(dict(kind="played", text=f"{who}{' · ' + fm if fm else ''}{':' if who[-1:].isdigit() and not fm else ''} {w}–{lo}" + (f" ({', '.join(other)})" if other else "")))
        if todo is not None and len(todo):
            by: dict = {}
            for _, r in todo.iterrows():
                who = r["opponent"] or ""
                if r["date"]:
                    d = pd.Timestamp(r["date"])
                    if (d.year, d.month) == (yy, mm):
                        days.setdefault(d.day, []).append(dict(
                            kind="UP", text=f"{SHORT.get(r['format'], str(r['format'])[:2])} {(who or r['series'])[:3]}", opp=who, code=SHORT.get(r["format"], str(r["format"])[:2]),
                            tip=f"v {who} · {r['format']} · {VENUE_WORD.get(r['venue'], '')} · to come".replace(" ·  ·", " ·"),
                            id=None, long=f"⏳ v {who or r['series'].replace(FX.AUTO, '')}"))
                    continue
                anchor = r["anchor"] if pd.notna(r.get("anchor")) else (FX._month_start(r["month"]) if r["month"] else pd.NaT)
                if pd.notna(anchor) and (anchor.year, anchor.month) == (yy, mm):
                    by.setdefault(r["series"].replace(FX.AUTO, ""), []).append(r)
            for name, rows in by.items():
                stage = next((x.get("stage") for x in rows if isinstance(x.get("stage"), str) and x.get("stage")), "")
                left = len(rows)
                what = (f"{stage} to come" if stage else f"{left} match{'es' if left != 1 else ''} to come"
                        if rows[0]["kind"] == "match" else "to come")
                notes.append(dict(kind="tocome", text=f"⏳ {name} · {what}, dates to come"))
                r0 = rows[0]
                coming.append(dict(opp=r0["opponent"] or "", name=FX.plural(r0["format"], left) if r0["kind"] == "match" else name.split(" · ")[0], where=VENUE_WORD.get(r0["venue"], "") if r0["kind"] == "match" else stage or "to come", n=left if r0["kind"] == "match" else 0, text=f"{name}: {what}, dates to come"))
    first = (CAL.weekday(yy, mm, 1))   # Monday 0
    played = [c for v in days.values() for c in v if c["kind"] in ("W", "L", "D", "T", "NR")]
    return dict(key=f"{yy}-{mm:02d}", year=yy, month=mm, name=CAL.month_name[mm], first=first,
                days_in=CAL.monthrange(yy, mm)[1], days={str(k): v for k, v in days.items()}, notes=notes,
                won=sum(c["kind"] == "W" for c in played), lost=sum(c["kind"] == "L" for c in played), drawn=sum(c["kind"] == "D" for c in played),
                played=len(played) if team != ALL else int(len(g)), foot=list(foot.values()), coming=coming)


def _series(career, team, only=None) -> dict:
    m = career.matches
    bil = m[m.series_id != ""] if only is None else m[(m.series_id != "") & m.section.isin(only)]
    if team != ALL:
        bil = bil[(bil.home == team) | (bil.away == team)]
    if bil.empty:
        return dict(none="No bilateral series" + ("" if team == ALL else f" for {team}") + (f" in {SG.listed(list(only))}" if only else "") + " yet.")
    sr = T.series_table(career, bil.match_id)
    sec_of = bil.groupby("series_id").section.first()
    sr = sr.assign(section=sr.series_id.map(sec_of))
    live, done = sr[sr.played < sr.length], sr[sr.played >= sr.length]
    out: dict = dict(none="", live=None, done=None)
    if len(live):
        from ccstats import bigpicture as BP
        rows, momentum = [], []
        for r in live.itertuples():
            g = m[m.match_id.isin(r.match_ids)]
            a, b = g.home.iloc[0], g.away.iloc[0]
            wa, wb, _ = series_score(g, a)          # (a super-over win counts in a series)
            elo, _ = R.team_elo(career, r.section)
            e = elo.set_index("team").elo
            p = R.win_chance(e.get(a, 1500), e.get(b, 1500), R.chance_scale(career, r.section)["scale"])
            dr = WP.draw_rate(career, m[m.section == r.section].match_id) if r.section == "Tests" else 0.0
            odds = WP.series_odds(p * (1 - dr), dr, wa, wb, int(r.length - r.played))
            rows.append([on_day(r.start), r.section, r.teams, r.score, f"{r.played} of {r.length}",
                         f"{a} {odds['A']:.0f}% · " + (f"drawn {odds['level']:.0f}% · " if odds["level"] >= 0.5 else "")
                         + f"{b} {odds['B']:.0f}%", r.top_runs, r.top_wickets])
            lead = a if wa > wb else b
            ln = kept(career, ("momentum_line", r.section, int(r.length), max(wa, wb), min(wa, wb)),
                      lambda r=r, wa=wa, wb=wb: BP.momentum_line(career, m[m.section == r.section].match_id, int(r.length),
                                                                 max(wa, wb), min(wa, wb)))
            if ln and wa != wb:
                momentum.append(f"{r.teams} ({lead} {max(wa, wb)}–{min(wa, wb)} up): {ln}")
        out["live"] = table(["Started", "Format", "Series", "Score", "Played", "Series chances", "Top runs", "Top wickets"], rows)
        out["live"]["note"] = ("Series chances: every way the games left could go, each game won by the side with the higher "
                               "Elo rating more often (and drawn as often as Tests here are drawn), weighed by how well the "
                               "ratings have predicted results in each format in your career: "
                               + " ".join(R.chance_line(career, x) for x in dict.fromkeys(live.section)))
        out["live"]["momentum"] = momentum   # how often sides in that spot went on to win (Insights → Series momentum)
    out["done"] = table(["Started", "Format", "Series", "Score", "Result", "Top runs", "Top wickets"],
                        [[on_day(r.start), r.section, r.teams, r.score, r.result, r.top_runs, r.top_wickets]
                         for r in done.itertuples()],
                        hi=[team != ALL and r.result.startswith(team) for r in done.itertuples()]) if len(done) else None
    out["note"] = ("A series counts as finished once all its matches (the number in the match titles, e.g. '3rd of 5') are "
                   "in.")
    # the tug of war: every series still going, and the team's latest finished one, each from the team's side (else
    # the first-named side's)
    tugs = []
    for r in live.itertuples():
        g = m[m.match_id.isin(r.match_ids)]
        tugs.append(SG.series_of(career, r.series_id, team if team in (g.home.iloc[0], g.away.iloc[0]) else g.home.iloc[0]))
    if team != ALL and len(done):
        last = done.sort_values("start", kind="stable").iloc[-1]
        tugs.append(SG.series_of(career, last.series_id, team))
    out["tugs"] = [dict(t, title=f"{t['story']['headline']}" if t.get("story") else "") for t in tugs[:8]]
    return out


def _progress(career, team, only=None) -> dict:
    m = career.matches if only is None else career.matches[career.matches.section.isin(only)]
    rows, board = [], E.honours(career)
    board = board[~board.how.str.contains("so far")]
    for event, season in m.groupby("event").season.max().items():
        g = m[(m.event == event) & (m.season == season)]
        if g.competition.iloc[0] in T.BILATERAL:
            continue
        if team != ALL and not ((g.home == team) | (g.away == team)).any():
            continue
        older = m[(m.event == event) & (m.season < season)]
        full = int(older.groupby("season").size().max()) if len(older) else None
        # (its champions as the honours board has them: a league without a final is won too, and a drawn final shared; until 30 December both stayed "under way" for good)
        ko, won = g[g.knockout], board[(board.section == event) & (board.season == season)]
        if len(won):
            stage = f"Finished: {won.champions.iloc[0]} {'shared it' if len(won.champion_teams.iloc[0]) > 1 else 'won'}"
        elif T.long_over(career, g):
            stage = "Over: its end isn't on your scorecards"
        elif len(ko):
            stage = f"Knockouts ({ko.sort_values('date', kind='stable').stage.iloc[-1]})"
        else:
            stage = "League stage"
        lt = T.current(T.league_tables(career, g.match_id))
        if stage == "League stage" and lt and SH.is_second(lt[0][0]):
            stage = lt[0][0].split(" · ")[0]
        leader = ", ".join(t.team.iloc[0] for _, t, _ in lt if len(t)) if lt else "–"
        pct = min(len(g) / full * 100, 100) if full else None
        rows.append(dict(name=f"{shown_name(g.section.iloc[0], event)} {season}", event=str(event), season=str(season),
                         played=("all " if len(g) > 1 else "") + counted(len(g), "match", "matches") if stage.startswith("Finished") else f"{len(g)} of about {counted(full, 'match')}" if full else f"{len(g)} match{'es' if len(g) != 1 else ''} so far",
                         pct=None if pct is None else round(pct, 6), stage=stage, leader=leader))
    rows.sort(key=lambda r: (-int(str(r["season"])[:4]), r["name"]))
    if not rows:
        return dict(none="No competitions running" + ("" if team == ALL else f" with {team}") + (f" in {SG.listed(list(only))}" if only else "") + ".", rows=[])
    about = any(" of about " in str(r["played"]) for r in rows)          # (only while there is one on the page, 31 December)
    return dict(none="", rows=rows, note="'About' uses the number of matches in the last full season of the same competition; a first season shows matches so far." if about else "")

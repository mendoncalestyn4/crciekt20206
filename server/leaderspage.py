"""Leaders and records (stage 3): Stat by stat, Records, Hall of fame and Rankings.

Stat by stat is the old site's page (views/stat_by_stat.py) in the new style: every qualifying player ranked on
one stat, where everyone sits against the average player, and the full figures. The sums are in the engine
(ccstats/leaders.py); this only turns them into what the page shows. Fielding is gone (your decision of 14 November);
every competition is its own tick box and any can be ticked together, each measured against its own average (your
answers of 13 and 19 November)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ccstats import ahead as AH
from ccstats import analysis as A
from ccstats import deep as D
from ccstats import leaders as L
from ccstats import whatfor as WF
from ccstats import whobatted as WB
from ccstats.stats import counted, KIND, Scope, ordinal, poss

from . import round9 as R9
from . import styleguide as SG
from . import whoteams as WT
from .cache import kept
from .teampage import called, choices, fmt, seasons_said, secs_of, table, ticked_seasons
from ccstats.stats import signed_pct
from ccstats.stats import signed_whole
from ccstats.stats import num

TOPS = {"10": 10, "20": 20, "50": 50, "all": 10_000}
RESULTS = {"": "Every match", "won": "In wins", "lost": "In defeats", "chasing": "Chasing (batting second)"}


def _list(q: dict, key: str) -> list[str]:
    return [x for x in str(q.get(key, "")).split("|") if x]


def _value(v, decimals: int) -> str:
    return fmt(v, decimals) if decimals or v is None or not np.isfinite(v) else f"{int(round(v)):,}"


def stat_by_stat(career, q: dict, mine: list[str]) -> dict:
    ch = choices(career)
    if not ch:   # a career made before any game was played
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES))
    every = [c["section"] for c in ch]
    ticked = [s for s in every if s in set(secs_of(q.get("section", "")))] or [every[0]]
    m = career.matches
    here = m[m.section.isin(ticked)]
    seasons = sorted(map(str, here.season.unique()), reverse=True)
    picked_seasons = [s for s in seasons if s in set(_list(q, "seasons"))]
    disc = q.get("disc") if q.get("disc") in L.DISCS else "Batting"
    in_seasons = here[here.season.astype(str).isin(picked_seasons)] if picked_seasons else here
    events = sorted(in_seasons.event.unique())
    picked_events = [e for e in events if e in set(_list(q, "events"))]
    in_events = in_seasons[in_seasons.event.isin(picked_events)] if picked_events else in_seasons
    teams = sorted(set(in_events.home) | set(in_events.away))
    picked_teams = [t for t in teams if t in set(_list(q, "teams"))]
    picked_venues = [v for v in L.VENUES if v in set(_list(q, "venues"))]
    picked_opps = [t for t in teams if t in set(_list(q, "opps"))]                     # stage 5: against these teams
    result = q.get("result", "") if q.get("result", "") in RESULTS else ""            # stage 5: wins, defeats, chases
    innings_all = innings_choices(here, disc)                                          # 15 Dec: 1st/2nd, Tests 1st to 4th
    picked_innings = [i for i in innings_all if i["id"] in set(_list(q, "inns"))]
    single = q.get("single") == "1" and disc == "Batting"
    picked_groups = [g for g in L.GROUPS if g in set(_list(q, "pos"))] if disc == "Batting" and not single else []
    picked_single = sorted({int(x) for x in _list(q, "posn") if x.isdigit() and 1 <= int(x) <= 11}) if single else []
    view = "Worst" if q.get("view") == "Worst" else "Best"
    top = q.get("top") if q.get("top") in TOPS else "10"
    try:
        minimum = int(q.get("min", ""))
    except ValueError:
        minimum = None
    only = tuple(sorted(set(_list(q, "only"))))
    scope = Scope(sections=ticked, seasons=picked_seasons, events=picked_events,
                  positions=L.positions_of(picked_groups, picked_single),
                  venues=[L.VENUES[v] for v in picked_venues], teams=picked_teams, opponents=picked_opps, result=result,
                  innings=[int(i["id"]) for i in picked_innings])
    key = ("statbystat", repr(scope), disc, q.get("stat", ""), view, top, minimum, only, q.get("measure", ""),
           q.get("find", ""), tuple(mine))
    picks = dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], ticked=ticked,
                 section="|".join(ticked), seasons=seasons, picked_seasons=picked_seasons, discs=list(L.DISCS), disc=disc,
                 events=events, picked_events=picked_events, teams=teams, picked_teams=picked_teams,
                 venues=list(L.VENUES), picked_venues=picked_venues, groups=L.GROUPS if disc == "Batting" else [], picked_groups=picked_groups,
                 single=single, picked_single=picked_single, view=view, tops=list(TOPS), top=top,
                 picked_opps=picked_opps, results=[dict(id=k, label=v) for k, v in RESULTS.items()], result=result,
                 innings=innings_all, picked_innings=[i["id"] for i in picked_innings])
    body = kept(career, key, lambda: _board(career, scope, disc, q, view, top, minimum, only, mine, ticked,
                                            picked_events, picked_seasons, picked_teams, picked_venues,
                                            picked_groups, picked_single, picked_innings))
    return SG.clean({**picks, **body})


def _where(groups, single, venues) -> str:
    """", batting as openers, home games": what the filters picked, as the page says it ("How out" is gone: your
    choice of 24 November)."""
    where = ""
    if single:
        where = ", batting at no. " + ", ".join(str(x) for x in single)
    elif groups:
        where = ", batting " + " + ".join(("as openers" if g == "Openers (1-2)" else f"at {g.lower()}") for g in groups)
    if venues:
        where += ", " + " / ".join(v.lower() for v in venues) + " games"
    return where


def innings_choices(matches, disc: str) -> list[dict]:
    """Which innings of the match can be picked: in one-day and T20 cricket batting (or bowling) first or second; once
    a Test or first-class competition is ticked, the 1st to the 4th innings."""
    four = matches.format.map(lambda f: KIND.get(f, "t20")).eq("multi").any() if len(matches) else False
    if four:
        return [dict(id=str(n), label=f"{ordinal(n)} innings") for n in (1, 2, 3, 4)]
    verb = "Batting" if disc == "Batting" else "Bowling"
    return [dict(id="1", label=f"{verb} first"), dict(id="2", label=f"{verb} second")]


def _innings_said(picked: list[dict]) -> str:
    """", batting first" or ", in the 1st / 3rd innings": the innings picked, as the page says them."""
    if not picked:
        return ""
    if picked[0]["label"].endswith("innings"):
        return ", in the " + " / ".join(i["label"] for i in picked)
    return ", " + " / ".join(i["label"].lower() for i in picked)


def _against(scope) -> str:
    """", against Australia / England, in wins": the stage 5 filters as the page says them."""
    out = ""
    if scope.opponents:
        out += ", against " + " / ".join(scope.opponents)
    if scope.result:
        out += {"won": ", in wins", "lost": ", in defeats", "chasing": ", batting second"}[scope.result]
    return out


def _places(values: list[float], decimals: int) -> list[tuple[int, float]]:
    """(place, how far behind the leader) for figures listed best first, as they're printed: two that read the same share
    a place, and the gap is the one between the printed figures (never 0.1 off what the reader can work out)."""
    shown = [round(v, decimals) for v in values]
    out: list[tuple[int, float]] = []
    for i, v in enumerate(shown):
        out.append((out[-1][0] if i and v == shown[i - 1] else i + 1, round(abs(shown[0] - v), decimals)))
    return out


def _podium_line(r, disc: str, column: str) -> str:
    """What stands under a name on the podium: how many innings the figure rests on, and the other headline figure."""
    n = int(r.innings)
    said = f"{n:,} innings"
    if disc == "Bowling":
        return said + (f" · {counted(r.wickets, 'wicket')}" if column != "wickets" else f" · average {fmt(r.average, 1)}" if pd.notna(r.average) and np.isfinite(r.average) else "")
    return said + (f" · {counted(r.runs, 'run')}" if column != "runs" else f" · average {fmt(r.average, 1)}" if pd.notna(r.average) and np.isfinite(r.average) else " · never out")


def _board(career, scope, disc, q, view, top, minimum, only, mine, ticked, events, seasons, teams, venues,
           groups, single, innings=()) -> dict:
    best = view == "Best"
    b = L.board(career, scope, disc, q.get("stat", ""), best=best, minimum=minimum, only=only,
                measure=q.get("measure", "all"))
    stat, raw, unit = b.stat, b.raw, L.UNIT[disc]
    n_top = TOPS[top]
    names = sorted(b.table.player.unique()) if len(b.table) else []
    find = q.get("find", "") if q.get("find", "") in set(names) else ""
    out: dict = dict(stats=[dict(id=s.id, label=s.label) for s in L.stats_for(b.base, disc, b.table)], stat=raw.id,
                     measures=[dict(id=k, label=L.MEASURES[k]) for k in b.measures], measure=b.measure,
                     minimum=dict(options=[dict(v=v, label="Anyone" if v == 0 else f"{v}+ {unit}") for v in b.options],
                                  value=b.minimum),
                     names=names, find=find, only=[p for p in only if p in set(names)])
    where = _where(groups, single, venues) + _innings_said(list(innings)) + _against(scope)
    title = " + ".join(ticked) + (" (each against its own average)" if len(ticked) > 1 else "")
    if events:
        title += " · " + ", ".join(events)
    if seasons:
        title += " " + ", ".join(sorted(seasons))
    if teams:
        title += " · for " + ", ".join(teams)
    pool, ranked = b.pool, b.ranked
    out["statdef"] = dict(label=stat.label, definition=stat.definition,
                          note=f"{title}{where}: {counted(len(pool), 'player')} qualif{'ies' if len(pool) == 1 else 'y'} "
                               f"({'anyone' if not b.minimum else f'{b.minimum}+ {unit}'}). "
                               f"{'Higher is better.' if stat.better == 'high' else 'Lower is better.'}")
    if pool.empty:
        out["none"] = "Nobody qualifies with these settings. Lower the minimum or pick another season."
        return out
    shown = ranked.head(n_top)
    # Find a player: where they rank, or why they aren't on the charts
    if find:
        rk = ranked.reset_index(drop=True)
        hit = rk.index[rk.player == find]
        row = b.table[b.table.player == find]
        if len(hit):
            pos = int(hit[0]) + 1
            out["found"] = (f"🔎 {find}: {ordinal(pos)} of {len(rk)} on {stat.label.lower()} "
                            f"({_value(rk.at[hit[0], stat.column], stat.decimals)}), highlighted on both charts"
                            + (f" (outside the top {n_top} in the bar chart: pick a bigger Show to see their bar)."
                               if pos > n_top else "."))
        else:
            if only and find not in only:
                why = "they're not in Only these players"
            elif len(row) and row[stat.column].isna().all():
                why = f"they have no {stat.label.lower()} figure yet"
            elif len(row) and int(row["balls"].max()) < b.minimum:
                why = (f"{int(row['balls'].max())} {unit} so far, under the minimum of {b.minimum}: set Minimum to "
                       "qualify lower to see them")
            else:
                why = "they don't qualify with these settings"
            out["found"] = f"🔎 {find} isn't on these charts: {why}."
    # the ranking chart
    r0 = shown.iloc[0]
    v0 = float(r0[stat.column])
    ref = stat.reference
    vs = (f", {signed_pct((v0 - ref) / abs(ref) * 100)} on the average of {fmt(ref, max(stat.decimals, 1))}"
          if ref is not None and np.isfinite(ref) and ref else "")
    lower = stat.better == "low"
    word = "best" if best else "worst"
    # a figure that is itself a % against the average ("runs: % v own season average") says so: "-66%", never "-66"
    pct_unit = "%" if ": % v " in stat.label else ""
    placed = _places([float(x) for x in shown[stat.column]], stat.decimals)
    look = WT.lookup(career)      # (a player of several teams stands under the badge of the latest)
    out["bars"] = dict(
        title=f"{view} {min(n_top, len(pool))} · {stat.label}",
        rows=[dict(player=r.player, team=r.teams, value=float(getattr(r, stat.column)),
                   text=_value(float(getattr(r, stat.column)), stat.decimals), hi=r.player == find, place=k,
                   badge=WT.team_of(look, r.player, ticked), behind=_value(back, stat.decimals), **({"line": _podium_line(r, disc, stat.column)} if k <= 3 else {}))
              for r, (k, back) in zip(shown.itertuples(), placed)],
        reference=ref if ref is not None and np.isfinite(ref) else None,
        decimals=stat.decimals, lower=lower,
        **SG.lines(f"Every qualifying player in {title}{where} ranked on {stat.label.lower()}, the {word} "
                   f"{min(n_top, len(pool))} shown.",
                   SG.best_line(zip(pool.player, pool[stat.column]), fmt=lambda v: _value(v, stat.decimals) + pct_unit,
                                lower=lower == best) + (vs if len(pool) else ""),
                   f"{stat.definition} Ranks who is {word} at this one thing.",
                   best_label="Who's best" if best else "Who's worst"),
        shows=f"{'Top' if best else 'Bottom'}: {r0.player} with {_value(v0, stat.decimals)}{pct_unit}{vs}. {counted(len(pool), 'player')} "
              f"qualif{'ies' if len(pool) == 1 else 'y'}.")
    # where everyone sits
    d = stat.dot
    share, _ = L.better_side(b)
    named = set(shown.player.head(4))
    lit = set(shown.player)
    out["dots"] = dict(
        title=f"Where everyone sits · {d.y_label} vs {d.x_label.lower()}",
        x_label=d.x_label, y_label=d.y_label, line=d.line, value=float(d.value) if np.isfinite(d.value) else None,
        better_below=d.better_below, decimals=stat.decimals,
        points=[dict(player=p, team=t, x=float(x), y=float(y), ranked=p in lit, named=p in named, hi=p == find)
                for p, t, x, y in zip(pool.player, pool.teams, pool[d.x], pool[d.y])
                if np.isfinite(float(x)) and np.isfinite(float(y))],
        **SG.lines(f"Every qualifying player: {d.y_label.lower()} against {d.x_label.lower()}, with the average "
                   f"player's line ({d.line_label}).",
                   f"{share:.0f}% of the {num(len(pool))} qualifying players are on the better side of the line",
                   "Shows everyone at once, so you can tell a great figure from a lucky one: the further right a dot, "
                   "the more games it rests on.", best_label="On the better side"),
        shows=f"{share:.0f}% of the {num(len(pool))} qualifying players are on the better side of the average line "
              f"({d.line_label}).",
        explain=[["line", f"Dashed line: the average player in {'these competitions' if len(ticked) > 1 else 'this competition'}"
                          f"{where}: {d.line_label}. A dot on the line is exactly average."],
                 ["shade", f"Shaded area ({'below' if d.better_below else 'above'} the line): "
                           f"{d.below if d.better_below else d.above} This is the better side."],
                 ["", f"{'Above' if d.better_below else 'Below'} the line: {d.above if d.better_below else d.below}"],
                 ["", f"Further right: {d.right} The further right a dot is, the more you can trust its position."],
                 ["dot" if best else "dot neg", "Coloured dots: the players ranked on the left (the top 4 named; "
                                                "point at any dot for its figures). Grey dots: everyone else who "
                                                "qualifies."]])
    out["table"] = _figures(career, scope, b, shown, pool, disc, mine, seasons)
    out["csv"] = f"{' + '.join(ticked)} {stat.label}.csv".replace("/", "-")
    return out


def _figures(career, scope, b, shown, pool, disc, mine, seasons) -> dict:
    """The full figures for the players ranked above, with where each figure sits among everyone (Rank %), the same
    figure the season before (one season picked) and each player's role."""
    stat = b.stat
    base = b.base
    if disc == "Batting":
        cols = [("player", "Player"), ("teams", "Team"), ("matches", "Mat"), ("innings", "Inns"), ("not_outs", "NO"),
                ("runs", "Runs"), ("balls", "BF"), ("high_score_text", "HS"), ("average", "Avg"),
                ("strike_rate", "SR"), ("hundreds", "100"), ("fifties", "50"), ("ducks", "0"), ("fours", "4s"),
                ("sixes", "6s"), ("boundary_pct", "Bdry runs %"), ("runs_above_average", "Runs above avg")]
    else:
        last = ("dot_pct", "Dot %") if base.has_dots else ("maidens", "Mdns")
        cols = [("player", "Player"), ("teams", "Team"), ("innings", "Inns"), ("overs", "Overs"), ("runs", "Runs"),
                ("wickets", "Wkts"), ("best", "BBI"), ("best_match", "BBM"), ("average", "Avg"), ("economy", "Econ"),
                ("strike_rate", "SR"), last, ("hauls", "4w+"), ("five_fors", "5w"), ("runs_saved", "Runs saved")]
        if base.kind != "multi":
            cols = [c for c in cols if c[0] != "best_match"]   # one innings each: the best match is the best innings
    keys = [k for k, _ in cols]
    if stat.column not in keys:   # the ranked figure is always in the table (50+ scores, a fair index)
        label = stat.label if stat.column != "fair" else ("% v average" if "%" in stat.label else "v average")
        cols = cols[:3] + [(stat.column, label)] + cols[3:]
    spot = next(i for i, (k, _) in enumerate(cols) if k == stat.column)
    pctl = D.percentiles(pool, stat.column, stat.better)
    heads = [h for _, h in cols]
    heads.insert(spot + 1, "Rank %")
    prev_col = None
    if len(seasons) == 1 and stat.column != "fair":
        ch, prev = D.change_since(career, scope, disc, stat.column)
        if prev:
            prev_col = (ch, prev)
            heads.insert(spot + 2, f"v {prev}")
    roles = A.role_labels(career, scope.match_ids(career.matches), base.kind).set_index("player")
    heads.insert(2, "Role")
    dec = {"average": 1, "strike_rate": 1, "boundary_pct": 1, "bdry_balls_pct": 1, "balls_per_out": 1, "runs_above_average": 1, "runs_saved": 1, "dot_pct": 1,
           "economy": 2}
    rows, parts, hi = [], [], []
    for i, r in zip(shown.index, shown.itertuples()):
        row = []
        for k, _ in cols:
            v = getattr(r, k, None) if k != "overs" else None
            if k == "overs":
                row.append(SG.overs(int(r.balls)))
            elif k == "fair":
                row.append(f"{signed_pct(v)}" if "%" in stat.label and v is not None and np.isfinite(v) else fmt(v, 1))
            elif k in dec:
                row.append(fmt(v, dec[k]))
            elif k in ("player", "teams", "high_score_text", "best", "best_match"):
                row.append(v if v not in (None, "") else "–")
            else:
                row.append(int(v) if v is not None and np.isfinite(float(v)) else "–")
        row.insert(spot + 1, D.top_text(pctl.get(i)))
        if prev_col:
            change = prev_col[0].get(r.player, np.nan)
            if change is None or not np.isfinite(change):
                text = "–"
            else:
                good = (change > 0) == (stat.better == "high")
                text = (("▲ " if good else "▼ ") + (f"{change:+.{stat.decimals}f}" if stat.decimals else f"{change:+.0f}")
                        if change else "▬ 0")
            row.insert(spot + 2, text)
        role = " · ".join([roles.role[r.player]] + list(roles.tags[r.player])) if r.player in roles.index else "–"
        row.insert(2, role)
        rows.append(row)
        if disc == "Batting":
            parts.append(dict(runs=int(r.runs), outs=int(r.outs), bf=int(r.balls), inns=int(r.innings)))
        else:
            parts.append(dict(bruns=int(r.runs), wkts=int(r.wickets), bballs=int(r.balls), binns=int(r.innings)))
        hi.append(any(t in set(mine) for t in str(r.teams).split(" / ")))
    num = [i for i, h in enumerate(heads) if h not in ("Player", "Team", "Role", "Rank %", "HS", "BBI", "BBM")
           and not h.startswith("v ")]
    t = table(heads, rows, num=num, hi=hi, parts=parts)
    t["bold"] = heads.index(next(h for k, h in cols if k == stat.column))
    t["note"] = ("Rank %: where the figure sits among everyone who qualifies (top 5% = better than 95% of them). "
                 + ("v last season: the same figure the season before (▲ better, ▼ worse)." if prev_col else
                    "Pick one season to see each figure against the season before."))
    t["title"] = f"Full figures for the players ranked above · sorted by {stat.label.lower()}"
    return t


# --------------------------------------------------------------------------- Records
RECORD_GROUPS = [("Team", ["Highest team totals", "Lowest completed totals", "Biggest wins by runs", "Innings wins"]),
                 ("Batting", ["Highest individual scores", "Most runs in a season", "Most sixes in an innings",
                              "Most chases finished", "Highest partnerships"]),
                 ("Bowling", ["Best bowling in an innings", "Best bowling in a match", "Most wickets in a season"])]
RECORD_TOPS = ("5", "10", "20")


def race_label(section: str) -> str:
    """How a competition is named in a race ("Test" runs, "Indian Premier League" wickets): the international formats
    by their one-word name, a competition by its name, a division or group by none."""
    return {"Tests": "Test", "ODIs": "ODI", "T20Is": "T20I"}.get(section) or ("" if " · " in section else section)


def records_page(career, q: dict, mine: list[str], sched: list | None = None) -> dict:
    """The record books for the competitions picked (the old site's Records page, views/records.py), with what
    stage 3 adds (your answers of 13 November): the best stand for each wicket, the best games ever by the excitement
    rating, one team's streaks and every team's longest runs."""
    ch = choices(career)
    if not ch:
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES))
    every = [c["section"] for c in ch]
    ticked = [s for s in every if s in set(secs_of(q.get("section", "")))] or [every[0]]
    m = career.matches
    here = m[m.section.isin(ticked)]
    seasons = sorted(map(str, here.season.unique()), reverse=True)
    picked = ticked_seasons(q.get("season", ""), seasons)
    season = seasons_said(picked)
    top = q.get("top") if q.get("top") in RECORD_TOPS else "10"
    ids = tuple(sorted(Scope(sections=ticked, seasons=picked).match_ids(m)))
    teams = sorted(set(here.home) | set(here.away))
    team = q.get("team", "") if q.get("team", "") in set(teams) else next((t for t in mine if t in set(teams)), teams[0] if teams else "")
    body = kept(career, ("records", ids, top), lambda: _records(career, ids, int(top), ticked, season))
    ahead = kept(career, ("records_ahead", ids, repr(sched or [])), lambda: _still_to_come(career, ticked, season, AH.schedules(career, sched)))
    extra = kept(career, ("records_team", ids, team), lambda: _streaks(career, ids, team, ticked, season))
    timeline = kept(career, ("records_timeline", ids, q.get("record", "")),
                    lambda: _timeline(career, ids, q.get("record", ""), ticked, season))
    # round 9: the best 20, 30 or 40 innings in a row, everyone's or one team's
    long_, of = str(q.get("long", "")), q.get("of", "") if q.get("of", "") in set(teams) else ""
    stretches = kept(career, ("records_stretches", ids, long_, of, tuple(mine)),
                     lambda: R9.stretches(career, ids, ticked, int(long_) if long_.isdigit() else None, of, 10, mine, teams))
    return SG.clean(dict(stretches=stretches, choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], ticked=ticked,
                         section="|".join(ticked), seasons=seasons, season=season, picked_seasons=picked, tops=list(RECORD_TOPS), top=top,
                         teams=teams, team=team, **body, **ahead, **extra, timeline=timeline))


def _still_to_come(career, ticked, season, ups: dict) -> dict:
    """What goes by the matches still to come (`ups`: your schedule, ahead.schedules): the milestone races and the season's on pace for."""
    from ccstats import extras as E
    m = career.matches
    here = m[m.section.isin(ticked)]
    out: dict = {}
    # milestone races (round 8, idea 20): each competition on its own, the whole career (not one season)
    from ccstats import races as RA
    races = []
    if not season:
        for sec in ticked:
            sec_ids = m[m.section == sec].match_id
            for r in RA.races(career, sec_ids, race_label(sec), ups).itertuples():
                races.append(dict(section=sec, text=r.text, close=bool(r.close), leader=r.leader,
                                  runners=r.runners, what=r.what, landmark=int(r.landmark)))
    out["races"] = dict(rows=races, note=(
        "Two or more players who've played here in the last year, closing on the same landmark (a round thousand runs or "
        f"fifty wickets that fewer than {RA.RARE} players have reached here), and who gets there first by what to expect of them in each "
        "match (their rate this season with their own usual mixed in, and how often they're picked). For a side with matches in Fixtures, the "
        f"match of your schedule that is. 🏁 close: the first two need {RA.CLOSE_GAMES} matches or fewer."), none=(
        "No races here right now." if not season else "Races are for the whole career: clear the seasons to see them."))
    # on pace for: one competition, its season still going
    out["pace"] = None
    if len(ticked) == 1 and not season:
        info = E.season_in_progress(career, ticked[0])
        pace = E.on_pace(career, ticked[0], ups=ups)
        if len(pace):
            cur = sorted(here.season.unique())[-1]
            now, full = info[1:] if info is not None else (int((here.season == cur).sum()), 0)
            by_plan = pace[pace.by == "schedule"].team.unique()
            parts = []
            for what in ("runs", "wickets"):
                p = pace[pace.what == what].head(8)
                if p.empty:
                    parts.append(dict(what=what, none=f"Nobody has played enough yet to project {what}."))
                    continue
                p0, rec = p.iloc[0], p.iloc[0].record
                parts.append(dict(
                    what=what, record=float(rec) if rec == rec and rec else None,
                    rows=[dict(player=r.player, team=r.team, value=int(r.projected), now=int(r.so_far), matches=int(r.matches),
                               beats=bool(r.beats_record), note=f"now {int(r.so_far)} in {counted(r.matches, 'match')}, {counted(r.left, 'match')} to come · "
                               f"record: {r.record_holder or '–'}") for r in p.itertuples()],
                    **SG.lines(f"Each player's projected {what} for {ticked[0]} {cur}, against the season record (the "
                               "dashed line).",
                               f"{p0.player}, on course for {num(int(p0.projected))} (now {num(int(p0.so_far))} in {int(p0.matches)} "
                               "matches)" + (f", {signed_pct((p0.projected - rec) / rec * 100)} on the record of {num(int(rec))}"
                                             if rec == rec and rec else ""),
                               f"Who could break the season {what} record if they keep this up.", best_label="On course for most")))
            out["pace"] = dict(title=f"On pace for · {ticked[0]} {cur}" + (f" is under way ({now} of about {full} matches played)" if full else ""),
                               parts=parts, note="Projected: what they have so far, and what to expect of them in the matches their team still has: "
                                                 "their rate this season with their own usual mixed in. " + (
                                                     f"Matches still to come: {SG.listed(sorted(by_plan))} by your schedule, the others as many as last season. " if len(by_plan) else
                                                     "Matches still to come: as many as last season (add yours in Fixtures and it counts those). ")
                                                 + "🔥 = on course to break the season record (the dashed line).")
    return out


def _records(career, ids, top: int, ticked, season) -> dict:
    from ccstats import records as RC
    from ccstats import seasonal as SN
    m = career.matches
    recs = RC.records(career, ids, top=top)
    fresh = set(RC.recent_sources(career))
    where = " + ".join(ticked) + (f" {season}" if season else "")
    out: dict = dict(where=where)
    groups = []
    for group, names in RECORD_GROUPS:
        tables = []
        for name in names:
            t = recs.get(name)
            if t is None or t.empty:
                continue
            per_season = "season" in name
            cols = ["#", "Who", "Record"] + ([] if per_season else ["Against", "Date"])
            rows = [[str(r["rank"]), f"{r.holder} 🆕" if r.source in fresh else str(r.holder), str(r.value)]
                    + ([] if per_season else [r.against or "", f"{r.date:%d %b %Y}"]) for _, r in t.iterrows()]
            g = table(cols, rows, num=[0], links=None if per_season else list(t.match_id))
            near = SN.near_miss(name, t)
            g.update(title=name, near=(("🤝 " if near.startswith("shared") else "😬 Near miss · ") + near) if near else "",
                     short=per_season)
            g["links"] = [] if per_season else list(t.match_id)
            # the team beside each name in "Who" (16 December, the owner: "whenever player names are there, their
            # team logos"): the side they played for in that record (a team's own record: the team)
            g.update(who_col=1, who_teams=[str(x) if isinstance(x, str) and x else None for x in t.team])
            tables.append(g)
        if tables:
            groups.append(dict(group=group, tables=tables))
    out["groups"] = groups
    out["caption"] = ("Equal records share a place. 🆕 set in your 10 most recent matches. 😬 Near miss: the closest "
                      "anyone else has come (it can be the record holder's own next best). Partnerships come from the "
                      "fall of wickets; * means unbroken at the end of the innings. The fastest fifties and hundreds "
                      "can't be worked out because scorecards don't record when each run was scored.")
    # the best stand for each wicket (answer 8)
    st = L.stands_by_wicket(career, ids, top=5)
    st = st.assign(who=[x["who"] or "(the card doesn't say who)" for x in WB.name_stands(career, st)])
    out["stands"] = [dict(wicket=int(w), rows=[dict(
        place=int(r.place), runs=f"{int(r.runs)}{'*' if r.unbroken else ''}", who=r.who, team=r.team,
        against=r.opposition, date=f"{r.date:%d %b %Y}", id=r.match_id) for r in g.itertuples()])
        for w, g in st.groupby("wicket")]
    # the best games ever, by the excitement rating (answer 9)
    from . import matchpage as MP
    rated = [MP.ratings(career, s) for s in ticked]
    d = pd.concat(rated, ignore_index=True) if rated else pd.DataFrame()
    if len(d):
        d = d[d.match_id.isin(set(ids))].sort_values(["rating", "date"], ascending=[False, False]).head(top)
        meta = m.set_index("match_id")
        out["games"] = [SG.clean(dict(id=r.match_id, rating=r.rating, rank=r.rank, of=r.of, home=r.home, away=r.away,
                                      date=r.date, section=r.section, event=meta.event[r.match_id],
                                      name=MP.name_of(meta.loc[r.match_id]), result=r.result, why=r.why, finish=r.finish,
                                      twists=r.twists, comeback=r.comeback, stakes=r.stakes, show=r.show,
                                      shock=r.shock)) for r in d.itertuples()]
    else:
        out["games"] = []
    # every team's longest runs (answer 10)
    lr = L.longest_runs(career, ids)
    day = lambda x: f"{x:%d %b %Y}" if x is not None and x == x else ""   # noqa: E731
    span = lambda a, b: day(a) if day(a) == day(b) else f"{day(a)} – {day(b)}"   # noqa: E731
    word = dict(W="won", L="lost", D="drawn", T="tied", NR="no result")
    out["runs"] = table(["Team", "Played", "Won", "Lost", "Longest winning run", "From – to", "Longest losing run",
                         "From – to", "Run now"],
                        [[r.team, int(r.played), int(r.won), int(r.lost), int(r.win_run),
                          span(r.win_from, r.win_to) if r.win_run else "–", int(r.lose_run),
                          span(r.lose_from, r.lose_to) if r.lose_run else "–",
                          f"{int(r.now_run)} {word.get(r.now_outcome, '')}" if r.now_run else "–"]
                         for r in lr.itertuples()], num=[1, 2, 3, 4, 6])
    out["runs"]["note"] = ("Runs: the same result in a row, the matches in the order played; a draw, a tie or a no result "
                           "ends a run. Equal runs: the earlier one is shown.")
    return out


def _streaks(career, ids, team, ticked, season) -> dict:
    """One team's streaks chart (opening on yours): every match in order, the longest runs marked, the run it's on."""
    if not team:
        return dict(streaks=None)
    rs = SG.in_played_order(career, SG.results(career, team, ids))
    if not rs:
        return dict(streaks=None)
    runs = SG.runs_of([r["outcome"] for r in rs])
    w = max((r for r in runs if r["o"] == "W"), key=lambda r: (r["end"] - r["start"], -r["start"]), default=None)
    where = " + ".join(ticked) + (f" {season}" if season else "")
    return dict(streaks=dict(results=rs, streaks=runs, **SG.lines(
        f"Every {team} match in {where} in the order played, the longest winning and losing runs marked.",
        (f"{w['end'] - w['start'] + 1} in a row, {SG._day(rs[w['start']]['date'])} to {SG._day(rs[w['end']]['date'])}"
         if w else "No wins yet."),
        "Form at a glance: whether they're on a run, and how long their best and worst runs lasted.",
        best_label="Longest winning run")))


def _timeline(career, ids, pick: str, ticked, season) -> dict:
    """Record timeline: every time a record was set or beaten, the line flat for as long as it stood."""
    from ccstats import seasonal as SN
    tl = SN.record_timeline(career, ids)
    names = [n for n in SN.TIMELINE if n in set(tl.record)]
    if not names:
        return dict(names=[], none="No records here yet.")
    pick = pick if pick in names else names[0]
    steps = tl[tl.record == pick].reset_index(drop=True)
    unit = SN.RECORD_UNIT.get(pick, "runs")
    first, now = steps.iloc[0], steps.iloc[-1]
    beaten = len(steps) - 1
    where = " + ".join(ticked) + (f" {season}" if season else "")
    end = career.matches[career.matches.match_id.isin(set(ids))].date.max()
    rows = [[int(r.step) + 1, r.holder, r.value, r.team if r.team != r.holder else "", r.against or "",
             f"{r.date:%d %b %Y}", f"{r.until:%d %b %Y}" if pd.notna(r.until) else "still stands"]
            for r in steps.itertuples()]
    t = table(["#", "Holder", "Record", "Team", "Against", "Set on", "Beaten on"], rows, num=[0],
              links=list(steps.match_id))
    return dict(names=names, pick=pick, unit=unit, end=f"{end:%Y-%m-%d}",
                points=[dict(date=f"{r.date:%Y-%m-%d}", y=SN.record_number(pick, r.sort), label=str(r.value),
                             holder=str(r.holder), id=r.match_id) for r in steps.itertuples()],
                table=t, **SG.lines(
                    f"Every time the record for {pick.lower()} in {where} was set or beaten; the flat line is how long it "
                    "stood.", f"{now.value} by {now.holder}, set on {now.date:%d %b %Y}",
                    "The history of the record. Equalling a record doesn't count as beating it.", best_label="Stands at"),
                shows=f"{pick} in {where}: first set at {first.value} by {first.holder} on {first.date:%d %b %Y}, beaten "
                      f"{beaten} time{'' if beaten == 1 else 's'} since. It stands at {now.value} by {now.holder}, set on "
                      f"{now.date:%d %b %Y}.")


# --------------------------------------------------------------------------- Rankings
RANK_TABS = ["Players", "Rankings history", "Team ratings", "Teams by runs and wickets", "The great race"]
RANK_KINDS = {"batting": "Batting", "bowling": "Bowling", "all-round": "All-rounders"}


def rankings_page(career, q: dict, mine: list[str]) -> dict:
    """Rankings (your answers 1, 4-6, 14, 21, 24, 25, 28, 29): batters, bowlers and all-rounders ranked on the marks out
    of 10, their peaks, time at No. 1 and movement; the rankings history; team ratings (Elo) and every team ranked by
    runs and wickets up to any date."""
    from ccstats import ranking as RK
    ch = choices(career)
    if not ch:
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES, tabs=RANK_TABS, tab=RANK_TABS[0]))
    every = [c["section"] for c in ch]
    tab = q.get("tab") if q.get("tab") in RANK_TABS else RANK_TABS[0]
    asked = [s for s in every if s in set(secs_of(q.get("section", "")))] or [every[0]]
    # any competitions together (the owner's rule of 23 December); only the team ratings stay one at a time: a side is rated by
    # who it beat in that competition, and being strong in Tests says nothing of T20s
    ticked = asked[:1] if tab == RANK_TABS[2] else asked
    what = q.get("what") if q.get("what") in RANK_KINDS else "batting"
    if tab == RANK_TABS[2]:
        what = "batting"
    head = dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], ticked=ticked,
                section="|".join(ticked), where=called(career, ticked), one_only=("One competition at a time: a side's rating comes from whom it beat there, and Tests say nothing of T20s." if tab == RANK_TABS[2] else ""),
                tabs=RANK_TABS, tab=tab, kinds=[dict(id=k, label=v) for k, v in RANK_KINDS.items()],
                what=what)
    if tab == RANK_TABS[0]:
        body = kept(career, ("rank_players", tuple(ticked), what), lambda: _rank_players(career, ticked, what, mine))
    elif tab == RANK_TABS[1]:
        picked = tuple(x for x in str(q.get("players", "")).split("|") if x)
        body = kept(career, ("rank_history", tuple(ticked), what, picked),
                    lambda: _rank_history(career, ticked[0], what, picked) if len(ticked) == 1 else _rank_history_together(career, ticked, what, picked))
    elif tab == RANK_TABS[2]:
        teams = tuple(x for x in str(q.get("teams", "")).split("|") if x)
        body = kept(career, ("rank_teams", ticked[0], teams, q.get("team", ""), tuple(mine)),
                    lambda: _rank_teams(career, ticked[0], teams, q.get("team", ""), mine))
    elif tab == RANK_TABS[4]:                 # round 9: the run-scorers (or wicket-takers) overtaking each other
        body = dict(race9=kept(career, ("rank_great_race", tuple(ticked), what == "bowling", q.get("team", ""), tuple(mine)),
                               lambda: R9.great_race(career, ticked, "wickets" if what == "bowling" else "runs", q.get("team", ""), mine)))
    else:
        body = kept(career, ("rank_totals", tuple(ticked), q.get("date", ""), q.get("seasons", ""), tuple(mine)),
                    lambda: _rank_totals(career, ticked, q.get("date", ""), mine, q.get("seasons", "")))
    return SG.clean({**head, **body})


def _move(v, new: bool) -> str:
    if new:
        return "new"
    if v is None or v != v or not v:
        return "–"
    return f"▲{int(v)}" if v > 0 else f"▼{int(-v)}"


def _rank_players(career, ticked, what, mine) -> dict:
    from ccstats import ranking as RK
    word = RANK_KINDS[what].lower()
    how_rule = ("A rating is the player's marks out of 10 (the Player page's) for every series or tournament in the "
                "competition's last two seasons, each counting for its games, a series that ended a year ago counting "
                "half. " + ("All-rounders are ranked on batting × bowling, as the official rankings are, shown on the "
                            "same 1 to 10 scale. " if what == "all-round" else "")
                + "Ranked: at least 10 innings in the last two seasons in T20 cricket, 8 in one-day, Test and first-class "
                  "cricket (bowlers: innings bowled), from at least 3 different series or tournaments (a competition "
                  "played as one tournament a season: from both seasons).")
    if len(ticked) > 1:
        c = RK.combined(career, ticked, what)
        if c.empty:
            return dict(none=f"Nobody is ranked in {' + '.join(ticked)} yet.", rule=how_rule)
        rows = [[int(r.rank), r.player, r.team, f"{r.rating:.2f}", int(r.inns), int(r.formats), r.parts]
                for r in c.itertuples()]
        t = table(["#", "Player", "Team", "Rating", "Inns", "Formats", "Each one"], rows, num=[0, 3, 4, 5],
                  hi=[r.team in set(mine) for r in c.itertuples()])
        top = c.head(10)
        return dict(rule=how_rule + " Several competitions ticked: each player's rating where they are ranked, "
                                    "combined by their innings in each, so the format they play most counts most.",
                    combined=True, table=t, bars=dict(rows=[dict(player=r.player, team=r.team, value=round(r.rating, 2),
                                                                 text=f"{r.rating:.2f}", hi=r.team in set(mine))
                                                            for r in top.itertuples()],
                                                      **SG.lines(f"The top 10 {word} across {' + '.join(ticked)}, each "
                                                                 "player's ratings combined by their innings in each.",
                                                                 SG.best_line(zip(c.player, c.rating), fmt=lambda v: f"{v:.2f}"),
                                                                 "One ranking across formats, so an all-format star can be "
                                                                 "compared with a specialist.")))
    sec = ticked[0]
    b = RK.board(career, sec, what)
    t, near = b["table"], b["near"]
    out: dict = dict(rule=how_rule, combined=False, latest=f"{b['latest']:%d %b %Y}" if b["latest"] is not None else "")
    if t is None or len(t) == 0:
        out["none"] = f"Nobody is ranked in {sec} yet: the players closest are listed below."
    else:
        hows = []
        for r in t.itertuples():
            parts, val = RK.breakdown(career, sec, r.player, what)
            k = "bat" if what == "batting" else "bowl" if what == "bowling" else None
            bits = ([f"{p['series']}: {p[k]} ({p['games']} game{'s' if p['games'] != 1 else ''}, weight {p['weight']:.1f})"
                     for p in parts if p[k] is not None]
                    if k else [f"{p['series']}: batting {p['bat'] if p['bat'] is not None else '–'}, bowling "
                               f"{p['bowl'] if p['bowl'] is not None else '–'}" for p in parts])
            hows.append(f"{r.rating:.2f} = " + ("the weighted average of " if k else "√(batting × bowling); ")
                        + "; ".join(bits))
        out["rows"] = [dict(rank=int(r.rank), player=r.player, team=r.team, rating=f"{r.rating:.2f}",
                            move=_move(r.moved, r.new), peak=f"{r.peak:.2f}" if r.peak == r.peak else "–",
                            peak_date=f"{r.peak_date:%d %b %Y}" if r.peak_date == r.peak_date else "",
                            at_one=int(r.at_one), inns=int(r.inns), series=int(r.series), how=h,
                            mine=r.team in set(mine)) for r, h in zip(t.itertuples(), hows)]
        top = t.head(10)
        out["bars"] = dict(rows=[dict(player=r.player, team=r.team, value=round(r.rating, 2), text=f"{r.rating:.2f}",
                                      hi=r.team in set(mine)) for r in top.itertuples()],
                           **SG.lines(f"The top 10 {word} in {sec} as of {b['latest']:%d %b %Y}, on the marks out of 10.",
                                      SG.best_line(zip(t.player, t.rating), fmt=lambda v: f"{v:.2f}"),
                                      "Who is playing best right now: recent series count most, so it moves with form."))
    out["near"] = [dict(player=r.player, team=r.team, inns=int(r.inns), rating=f"{r.rating:.2f}", needs=r.needs)
                   for r in near.head(15).itertuples()]
    out["need"] = b.get("need")
    return out


def _rank_history(career, sec, what, picked) -> dict:
    from ccstats import ranking as RK
    h = RK.history(career, sec, what)
    if h.empty:
        return dict(none=f"Nobody has been ranked in {sec} yet, so there's no rankings history.")
    b = RK.board(career, sec, what)
    now = b["table"]
    every = list(dict.fromkeys(list(now.player) + list(h.sort_values("rating", ascending=False).player)))
    players = [p for p in picked if p in set(every)][:6] or list(now.player.head(5)) or every[:5]
    lines = [dict(player=p, points=[dict(date=f"{d:%Y-%m-%d}", rating=round(float(r), 2), rank=int(k))
                                    for d, r, k in zip(g.date, g.rating, g["rank"])])
             for p in players for g in [h[h.player == p]]]
    peaks = b["peaks"].head(10)
    word = RANK_KINDS[what].lower()
    out = dict(players=every, picked=players, lines=lines,
               **SG.lines(f"The {word} rating of the players picked after every match day in {sec} they were ranked.",
                          "; ".join(f"{p['player']} {p['points'][0]['rating']:.2f} → {p['points'][-1]['rating']:.2f}"
                                    for p in lines if p["points"]),
                          "Shows who is rising and who is falling, match day by match day.", best_label="From first to now"))
    out["peaks"] = dict(rows=[dict(player=r.player, team=r.team, value=round(r.rating, 2),
                                   text=f"{r.rating:.2f}", sub=f"{r.date:%b %Y}", hi=False) for r in peaks.itertuples()],
                        **SG.lines(f"The highest {word} rating each player reached in {sec}, and when.",
                                   f"{peaks.player.iloc[0]}, {peaks.rating.iloc[0]:.2f} on {peaks.date.iloc[0]:%d %b %Y}",
                                   "Who reached the greatest heights, not just who is on top today.",
                                   best_label="The highest ever"))
    rv = b["reigns"][::-1]
    out["reigns"] = table(["No. 1", "From", "To", "Matches at No. 1"],
                          [[" & ".join(x["players"]), f"{x['start']:%d %b %Y}", f"{x['to']:%d %b %Y}", x["matches"]] for x in rv],
                          num=[3])
    out["reigns"]["note"] = ("A reign is counted in matches played in the competition while they were top (level at the "
                             "top: both count).")
    return out


def _rank_history_together(career, ticked, what, picked) -> dict:
    """The rankings history of several competitions together: each player's rating there is their rating in each, weighed by their
    innings in it, as on the Players tab."""
    from ccstats import ranking as RK
    where, word = called(career, ticked), RANK_KINDS[what].lower()
    now = kept(career, ("rank_combined", tuple(ticked), what), lambda: RK.combined(career, ticked, what))
    follow = [p for p in picked][:6] or list(now.player.head(5))
    h = RK.run_together(career, ticked, what, follow)
    if not h["players"]:
        return dict(none=f"Nobody has been ranked in {where} yet, so there's no rankings history.")
    known = set(h["players"])
    every = list(dict.fromkeys(list(now.player) + h["players"]))
    players = [p for p in follow if p in known]
    if not players:
        players = every[:5]
        h = RK.run_together(career, ticked, what, players)
    lines = [dict(player=p, points=[dict(date=f"{d:%Y-%m-%d}", rating=round(float(r), 2), rank=int(k)) for d, r, k in h["lines"][p]]) for p in players]
    out = dict(players=every, picked=players, lines=lines,
               **SG.lines(f"The {word} rating of the players picked after every match day in {where} they were ranked: their rating in each competition, by their innings in it.",
                          "; ".join(f"{p['player']} {p['points'][0]['rating']:.2f} → {p['points'][-1]['rating']:.2f}" for p in lines if p["points"]),
                          "Shows who is rising and who is falling, match day by match day, over every format they play.", best_label="From first to now"))
    peaks = h["peaks"].head(10)
    out["peaks"] = dict(rows=[dict(player=r.player, team=r.team, value=round(r.rating, 2), text=f"{r.rating:.2f}", sub=f"{r.date:%b %Y}", hi=False) for r in peaks.itertuples()],
                        **SG.lines(f"The highest {word} rating each player reached in {where}, and when.",
                                   f"{peaks.player.iloc[0]}, {peaks.rating.iloc[0]:.2f} on {peaks.date.iloc[0]:%d %b %Y}",
                                   "Who reached the greatest heights, not just who is on top today.", best_label="The highest ever"))
    out["reigns"] = table(["No. 1", "From", "To", "Matches at No. 1"],
                          [[" & ".join(x["players"]), f"{x['start']:%d %b %Y}", f"{x['to']:%d %b %Y}", x["matches"]] for x in h["reigns"][::-1]], num=[3])
    out["reigns"]["note"] = "A reign is counted in matches played in any of these competitions while they were top (level at the top: both count)."
    return out


def _strength_of(career, team, ids, where) -> dict | None:
    rs = SG.in_played_order(career, SG.results(career, team, ids))
    rows = SG.strength(career, team, rs)
    if not rows:
        return None
    wins = [r for r in rows if r["outcome"] == "W"]
    top = max(wins, key=lambda r: (r["gap"], r["date"])) if wins else None
    up = [r for r in rows if r["gap"] > 0]
    down = [r for r in rows if r["gap"] < 0]
    rec = lambda x, word: (f"against sides rated {word} them they won {sum(r['outcome'] == 'W' for r in x)} of {len(x)}"   # noqa: E731
                           if x else f"they haven't played a side rated {word} them")
    return dict(rows=rows, lanes=sorted({r["section"] for r in rows}),
                **SG.lines(f"Every {team} match in {where}, placed by how much stronger (right) or weaker (left) the other "
                           "side was rated just before it.",
                           (f"v {top['opp']}, rated {SG.gap_words(top['gap'])}, "
                            f"{SG._day(top['date'])}") if top else "No wins yet.",
                           "Whether they beat the strong sides or only the weak ones, and their best win by the ratings.",
                           best_label="Best win", best_id=top["id"] if top else None),
                shows=f"In {where}, {rec(up, 'above')}; {rec(down, 'below')}.")


def _rank_race(career, sec, elo, hist, follow, mine) -> dict | None:
    """Every team's place by rating at the end of each season (22 December: 15A; the last point is now), for today's top
    ten, yours and the rivals picked, wherever they stand: places among every team rated by then. A career of one or two
    seasons is cut into match days instead."""
    m = career.matches[career.matches.section == sec]
    ends = m.groupby("season").date.max().sort_values()
    if len(ends) >= 3:
        points = [(str(s), d) for s, d in ends.items()]
        by = "season"
    else:
        days = sorted(hist.date.unique())
        if len(days) < 2:
            return None
        n = min(10, len(days))
        points = [(f"{pd.Timestamp(d).day} {pd.Timestamp(d):%b}", pd.Timestamp(d))
                  for d in dict.fromkeys(days[round(i * (len(days) - 1) / (n - 1))] for i in range(n))]
        by = "day"
    h = hist.sort_values(["date"], kind="stable")
    ranks, rates = [], []
    for _, d in points[:-1]:
        now = h[h.date <= d].groupby("team").after.last().sort_values(ascending=False)
        ranks.append({t: i + 1 for i, t in enumerate(now.index)})
        rates.append({t: round(float(v)) for t, v in now.items()})
    ranks.append({t: i + 1 for i, t in enumerate(elo.team)})             # (now: the table beside it, to the place)
    rates.append({t: round(float(v)) for t, v in zip(elo.team, elo.elo)})
    own = next((t for t in elo.team if t in set(mine)), None)
    # (a rival picked from outside the top ten is drawn too: picking it did nothing, found on 23 December)
    picked = [t for t in follow if t != own and t in set(elo.team)][:3]
    keep = {*elo.team[:10], *picked, *([own] if own else [])}
    shown = [t for t in elo.team if t in keep]
    rivals = picked if follow else [t for t in shown if t != own][:3]
    teams = [dict(team=t, ranks=[r.get(t) for r in ranks], ratings=[r.get(t) for r in rates], mine=t == own, follow=t in rivals)
             for t in shown]
    who = own or shown[0]
    mine_r = [(r[who], i) for i, r in enumerate(ranks) if who in r]
    best, at = min(mine_r, key=lambda x: x[0])                            # (the earliest, when they got there more than once)
    end = ranks[-1][who]
    highest = (f"{ordinal(best)} all along" if all(r == best for r, _ in mine_r) else f"{ordinal(best)} now" if best == end
               else f"{ordinal(best)} {'after' if by == 'season' else 'on'} {points[at][0]}; {ordinal(end)} now")
    return dict(labels=[a for a, _ in points], by=by, of=len(elo), teams=teams,
                **SG.lines(f"Each team's place by rating (Elo) in {sec} " + ("at the end of every season (the last: now)" if by == "season"
                                                                              else "through the career") + ", 1st at the top.",
                           highest, "Shows who climbed and who fell over the years, and where a side stands beside its rivals.",
                           best_label=f"{poss(who)} highest"))


def _rank_teams(career, sec, teams, team, mine) -> dict:
    from ccstats import rankings as R
    from ccstats import teamdeep as TD
    elo, hist = R.team_elo(career, sec)
    if elo.empty:
        return dict(none="No finished matches yet.")
    all_teams = list(elo.team)
    picked = [t for t in teams if t in set(all_teams)] or all_teams[:4]
    e0, e1 = elo.iloc[0], elo.iloc[-1]
    out = dict(teams=all_teams, picked=picked,
               elo=dict(rows=[dict(label=f"{r.team} ({r.elo:.0f})", value=round(r.elo - 1500, 1), text=f"{r.elo - 1500:+.0f}",
                                   note=f"{counted(r.played, 'match')} · best {r.peak:.0f}") for r in elo.itertuples()],
                        **SG.lines(f"Every team's rating (Elo) in {sec} now, above (blue) or below (red) the 1500 every team "
                                   "starts on.", f"{e0.team}, {e0.elo:.0f} ({signed_whole(round(e0.elo) - 1500)})",
                                   "The strongest teams right now, allowing for who they beat: beating a top side counts "
                                   "for more.", best_label="On top"),
                        shows=f"{e0.team} lead on {e0.elo:.0f} ({signed_whole(round(e0.elo) - 1500)}); {e1.team} are lowest on "
                              f"{e1.elo:.0f} ({signed_whole(round(e1.elo) - 1500)})."))
    rise = elo.sort_values("peak", ascending=False).iloc[0]
    out["lines"] = dict(teams=[dict(team=t, points=[dict(date=f"{d:%Y-%m-%d}", elo=round(float(a), 1), id=mid)
                                                    for d, a, mid in zip(g.date, g.after, g.match_id)])
                               for t in picked for g in [hist[hist.team == t]]],
                        **SG.lines(f"The rating (Elo) of the teams picked after every match in {sec}.",
                                   f"{rise.team} at {rise.peak:.0f} (now {rise.elo:.0f})",
                                   "Shows each team's strength over time: rising lines are teams on a run.",
                                   best_label="The highest anyone has been"))
    out["race"] = _rank_race(career, sec, elo, hist, picked if teams else [], mine)
    out["note"] = (f"Every team starts at 1500. The winner takes points from the loser: up to {R.ELO_K:g} in a league match "
                   f"and {R.ELO_K_KNOCKOUT:g} in a knockout, more for beating a stronger side. A draw or tie moves the two "
                   "sides towards each other. Points are only swapped, so the average stays at 1500.")
    ids = career.matches[career.matches.section == sec].match_id
    ur = TD.unit_ratings(career, ids)
    out["units"] = table(["Team", "Batting", "#", "Bowling", "#", "Mat"],
                         [[r.team, f"{r.batting:.0f}", int(r.batting_rank), f"{r.bowling:.0f}", int(r.bowling_rank), int(r.matches)]
                          for r in ur.itertuples()], num=[1, 2, 3, 4, 5], hi=[r.team in set(mine) for r in ur.itertuples()])
    out["units"]["note"] = ("Batting: runs per wicket against what each opponent's bowlers usually allow (and, in "
                            "white-ball cricket, the run rate against their usual economy). Bowling: the same the other "
                            "way round. 1100 = 10% better than an average side against the same opponents. Recent games "
                            "count most.")
    who = team if team in set(all_teams) else next((t for t in mine if t in set(all_teams)), all_teams[0])
    out["team"] = who
    out["strength"] = _strength_of(career, who, ids, sec)
    return out


def _rank_totals(career, ticked, date, mine, seasons="") -> dict:
    """Every team ranked by runs (off the bat) and wickets, from the start of the career up to any date (answers 1,
    4, 5, 6): a calendar opening on the latest match, and the end of each season to jump to. `seasons`: only the ones
    ticked (22 December)."""
    from ccstats import rankings as R
    m = career.matches[career.matches.section.isin(ticked)]
    every = sorted(map(str, m.season.unique()), reverse=True)
    picked = ticked_seasons(seasons, every)
    if picked:
        m = m[m.season.astype(str).isin(picked)]
    latest = m.date.max()
    try:
        upto = pd.Timestamp(date) if date else latest
    except ValueError:
        upto = latest
    upto = min(max(upto, m.date.min()), latest)
    ends = m.groupby("season").date.max().sort_values()
    out = dict(date=f"{upto:%Y-%m-%d}", first=f"{m.date.min():%Y-%m-%d}", last=f"{latest:%Y-%m-%d}",
               seasons=every, picked_seasons=picked,
               ends=[dict(label=f"End of {s} season", date=f"{d:%Y-%m-%d}") for s, d in ends.items()][::-1])
    t = R.team_totals(career, m.match_id, upto)
    if t.empty:
        out["none"] = "No matches up to this date."
        return out
    rows = [[int(r.runs_rank), r.team, int(r.matches), f"{int(r.runs):,}", f"{r.runs_per_match:.1f}", int(r.wickets_rank),
             int(r.wickets), f"{r.wickets_per_match:.1f}"] for r in t.itertuples()]
    out["table"] = table(["By runs", "Team", "Mat", "Runs", "Runs/match", "By wkts", "Wkts", "Wkts/match"], rows,
                         num=[0, 2, 3, 4, 5, 6, 7], hi=[r.team in set(mine) for r in t.itertuples()])
    out["table"]["note"] = ("Runs off the bat (extras are no one's, as in every share on the site); wickets: every "
                            "wicket that fell to them, run-outs included. Equal totals share a rank.")
    where = " + ".join(ticked) + (f" {seasons_said(picked)}" if picked else "")
    out["bars"] = dict(rows=[dict(player=r.team, team=r.team, value=int(r.runs), text=f"{int(r.runs):,}", hi=r.team in set(mine))
                             for r in t.head(12).itertuples()],
                       **SG.lines(f"Every team's runs off the bat in {where} up to {upto:%d %b %Y}, most first.",
                                  SG.best_line(zip(t.team, t.runs), mine=next((x for x in mine if x in set(t.team)), None)),
                                  "Who has made the most runs and taken the most wickets so far: a long view of strength.",
                                  best_label="Most runs"))
    return out


# --------------------------------------------------------------------------- Hall of fame
HALL_TABS = ["Inductions", "Player of the Match", "Batting duos", "All-round matches", "Firsts"]


def hall_page(career, q: dict, mine: list[str]) -> dict:
    """Hall of fame (your answers 19, 20, 23, 26, 30, 31): real inductions with a plaque and who's next in, Player of
    the Match, the best batting duos, the best all-round matches and a timeline of firsts. No fielding (answer 20)."""
    ch = choices(career)
    if not ch:
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES, tabs=HALL_TABS, tab=HALL_TABS[0]))
    every = [c["section"] for c in ch]
    tab = q.get("tab") if q.get("tab") in HALL_TABS else HALL_TABS[0]
    asked = [s for s in every if s in set(secs_of(q.get("section", "")))] or [every[0]]
    ticked = asked           # (inductions are each competition's own, answer 23: several ticked show each one's together)
    m = career.matches
    here = m[m.section.isin(ticked)]
    seasons = sorted(map(str, here.season.unique()), reverse=True)
    picked = ticked_seasons(q.get("season", ""), seasons) if tab in HALL_TABS[1:4] else []
    season = seasons_said(picked)
    teams = sorted(set(m.home) | set(m.away))
    team = q.get("team", "") if q.get("team", "") in set(teams) else next((t for t in mine if t in set(teams)), teams[0])
    head = dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], ticked=ticked, section="|".join(ticked),
                tabs=HALL_TABS, tab=tab, seasons=seasons, season=season, picked_seasons=picked)
    ids = tuple(sorted(Scope(sections=ticked, seasons=picked).match_ids(m)))
    where = called(career, ticked) + (f" {season}" if season else "")
    if tab == HALL_TABS[0]:
        body = kept(career, ("hall_ind", tuple(ticked), tuple(mine)), lambda: _inducted(career, ticked, mine))
    elif tab == HALL_TABS[1]:
        body = kept(career, ("hall_pom", ids), lambda: _pom(career, ids, where))
    elif tab == HALL_TABS[2]:
        body = kept(career, ("hall_duos", ids, tuple(mine)), lambda: _duos(career, ids, where, mine))
    elif tab == HALL_TABS[3]:
        body = kept(career, ("hall_ar", ids, tuple(ticked)), lambda: _all_round(career, ids, ticked, where))
    else:
        body = dict(teams=teams, team=team, **kept(career, ("hall_firsts", team), lambda: _firsts(career, team)))
    return SG.clean({**head, **body})


def _inducted(career, ticked, mine) -> dict:
    """Every induction in these competitions, the newest first, and who is next in: each competition has its own Hall of fame, so
    with several ticked a plaque says which."""
    from ccstats import hall as H
    several = len(ticked) > 1
    routes = {H.kind_of(career, s): "; ".join(label for label, _ in H.routes(H.kind_of(career, s))) for s in ticked}
    rule = ("Inducted on the day a player first reaches, in " + ("one competition: " + ". ".join(
                f"{dict(t20='T20s', one='One-day', multi='Tests and first-class')[k]}: {v}" for k, v in routes.items() if k in ("t20", "one", "multi")) if several else
                "this competition: " + next(iter(routes.values())))
            + ". Each competition has its own Hall of fame, the bar "
            "growing with the length of game (T20 1,500 runs, 75 wickets or 10 Player of the Match awards; one-day 2,500 "
            "runs or 100 wickets; Tests and first-class 4,000 runs or 150 wickets; all-rounders 1,000 runs and 50 wickets).")
    plaques, nxt = [], []
    for sec in ticked:
        job = WF.jobs(career, sec)
        for r in H.inductions(career, sec).itertuples():
            pl = H.plaque(career, sec, r.player, bowler_first="wickets" in r.route and "runs" not in r.route)
            figs = [counted(r.matches, "match")]
            does = job.get(r.player, "both") if "runs and" not in r.route else "both"       # (in their own terms: a bowler by wickets)
            if r.runs and does != "bowl":
                figs.append(counted(r.runs, "run") + (f" at {fmt(pl['average'], 2)}" if pl["average"] is not None else ""))
            if r.wickets and does != "bat":
                figs.append(counted(r.wickets, "wicket") + (f" at {fmt(pl['bowl_average'], 2)}" if pl["bowl_average"] is not None else ""))
            if r.pom:
                figs.append(f"{int(r.pom)} Player of the Match")
            plaques.append(dict(player=r.player, team=r.team, date=f"{r.date:%d %b %Y}", id=r.match_id, route=r.route, on=r.date,
                                also=r.also, figures=" · ".join(figs), section=sec if several else "",
                                moments=[dict(what=x["what"], date=f"{x['date']:%d %b %Y}", id=x["id"]) for x in pl["moments"]],
                                mine=r.team in set(mine)))
        nxt += [dict(player=r.player, team=r.team, share=round(float(r.share) * 100), needs=r.needs, section=sec if several else "") for r in H.next_in(career, sec).itertuples()]
    plaques = plaques[::-1] if not several else sorted(plaques, key=lambda x: x["on"], reverse=True)
    for x in plaques:
        del x["on"]
    many = len(plaques)
    if several and many > 90:           # (every competition of a long career together: the newest)
        plaques = plaques[:90]
        rule += f" The 90 newest of {many} are here."
    if several:
        nxt = sorted(nxt, key=lambda r: (-r["share"], r["player"]))[:30]
    return dict(rule=rule, plaques=plaques,
                none="" if plaques else f"Nobody has been inducted in {called(career, ticked)} yet: the players closest are below.", next=nxt)


def _pom(career, ids, where) -> dict:
    from ccstats import extras as E
    p = E.player_of_match(career, ids)
    if p.empty:
        return dict(none="No Player of the Match awards in these matches.")
    top = p.head(12)
    t0 = top.iloc[0]
    big = p[p.knockouts > 0].sort_values(["finals", "knockouts"], ascending=False)
    return dict(bars=dict(rows=[dict(player=r.player, team=r.team, value=int(r.awards), text=str(int(r.awards)),
                                     sub=f"{r.rate:.0f}% of games" if r.rate == r.rate else "", hi=False) for r in top.itertuples()],
                          **SG.lines(f"Player of the Match awards in {where}, the most first.",
                                     SG.best_line(zip(p.player, p.awards), fmt=lambda v: counted(v, "award")),
                                     "Who wins matches on their own most often. Rate = awards as a share of the matches "
                                     "they played here.", best_label="Most awards"),
                          shows=f"{t0.player} has {counted(t0.awards, 'award')} in {counted(t0.matches, 'match')}: "
                                f"{t0.rate:.0f}% of their games, {int(t0.knockouts)} of them in knockouts."),
                big=table(["Player", "Team", "Knockouts", "Finals"],
                          [[r.player, r.team, int(r.knockouts), int(r.finals)] for r in big.itertuples()], num=[2, 3])
                if len(big) else None,
                note="Rate = awards as a share of the matches they played here. The game names one Player of the Match "
                     "per scorecard.")


def _duos(career, ids, where, mine) -> dict:
    from ccstats import hall as H
    d = H.duos(career, ids)
    if d.empty:
        return dict(none="No partnerships where the card says who batted together yet.")
    rows = [[r.pair, r.team, int(r.stands), f"{int(r.runs):,}", fmt(r.average, 2), r.best, int(r.fifty_plus), int(r.hundred_plus)]
            for r in d.itertuples()]
    t = table(["Pair", "Team", "Stands", "Runs", "Avg", "Best", "50+", "100+"], rows, num=[2, 3, 4, 6, 7],
              hi=[r.team in set(mine) for r in d.itertuples()],
              parts=[dict(runs=int(r.runs), outs=int(round(r.runs / r.average)) if r.average == r.average and r.average else None,
                          what="stands") for r in d.itertuples()])
    t["note"] = ("Only stands where the scorecard shows who batted together. Avg: runs per stand that was broken, as every "
                 "partnership average on the site; * = unbroken.")
    top = d.head(10)
    return dict(table=t, bars=dict(rows=[dict(player=r.pair, team=r.team, value=int(r.runs), text=f"{int(r.runs):,}",
                                              sub=counted(r.stands, "stand"), hi=r.team in set(mine)) for r in top.itertuples()],
                                   **SG.lines(f"The batting pairs with the most runs together in {where}.",
                                              SG.best_line(zip(d.pair, d.runs), fmt=lambda v: counted(v, "run")),
                                              "The partnerships a side is built on: who bats best together.",
                                              best_label="Most runs together")))


def _all_round(career, ids, ticked, where) -> dict:
    from ccstats import extras as E
    from ccstats import together as TG
    several = len(ticked) > 1
    parts = []
    for sec, own in TG.apart(career, ids):
        x = E.all_round_matches(career, own, top=10 ** 6)
        if len(x):
            parts.append(x.assign(section=sec, share=x.score.rank(method="max", ascending=False) / len(x), worth=x.attrs.get("wicket_value", 0)))
    if not parts:
        return dict(none="Nobody has both scored runs and taken wickets in the same match here yet.")
    every = pd.concat(parts, ignore_index=True)
    # (several competitions: the rarest first, so a T20's best isn't ranked under a Test's for being shorter)
    ar = every.sort_values(["share", "score", "date"] if several else ["score", "date"], ascending=[True, False, True] if several else [False, True]).head(12)
    a0 = ar.iloc[0]
    worth = "; ".join(f"{fmt(x.worth.iloc[0], 1)} in {x.section.iloc[0]}" for x in parts[:6]) + ("; ..." if len(parts) > 6 else "")
    return dict(bars=dict(rows=[dict(player=f"{r.player} v {r.against} ({r.date:%d %b %Y})", team=r.team, value=round(-np.log10(r.share), 2) if several else round(float(r.score)),
                                     text=r.figures, sub=(f"{r.section} · {TG.one_in(r.share)}" + (" · won" if r.won else "")) if several else "won" if r.won else "", hi=False, id=r.match_id) for r in ar.itertuples()],
                          **SG.lines(f"The best all-round games in {where}: runs and wickets in the same match, each wicket "
                                     "worth the competition's runs per wicket." + (" The rarest first, each in its own competition: 1 in 500 is the best of 500 games like it there." if several else ""),
                                     f"{a0.player} v {a0.against}, {a0.figures}, " + (f"{TG.one_in(a0.share)} in {a0.section}" if several else f"a match score of {a0.score:.0f}"),
                                     f"Ranks the best all-round games. Each wicket counts as the average runs per wicket "
                                     f"({worth}), so runs and wickets can be added up. Only players who both scored and "
                                     "took a wicket in the match are listed.", best_label="The best")))


def _firsts(career, team) -> dict:
    from ccstats import hall as H
    f = H.firsts(career, team)
    if f.empty:
        return dict(none=f"{team} haven't played yet.", events=[])
    return dict(events=[dict(date=f"{r.date:%d %b %Y}", year=int(r.date.year), kind=r.kind, what=r.what, who=r.who,
                             id=r.match_id or None, section=r.section) for r in f.itertuples()])

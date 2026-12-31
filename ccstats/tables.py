"""Competition tables: league standings, knockout brackets and bilateral series.

Everything works on one competition and one season (a set of match ids)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import analysis as A
from . import competitions as C
from .stats import begun_in, on_top, rest_said, series_winners

LIMITED = {"T20", "T20I", "ODI", "List A", "The Hundred"}
KNOCKOUT_ORDER = ["Plate Final", "Quarter-final", "Qualifier 1", "Eliminator", "Qualifier 2", "Semi-final", "Final"]


def spans(seasons) -> str:
    """Seasons in a line, three or more years running as one: "2026–39", "2027, 2030", "2027/28, 2030/31"."""
    years = sorted({int(s) for s in map(str, seasons) if s.isdigit()})
    runs: list[list[int]] = []
    for y in years:
        if runs and y == runs[-1][-1] + 1:
            runs[-1].append(y)
        else:
            runs.append([y])
    said = [(r[0], f"{r[0]}–{r[-1] % 100:02d}") if len(r) > 2 else (y, str(y)) for r in runs for y in (r if len(r) < 3 else r[:1])]
    said += [(int(s[:4]) if s[:4].isdigit() else 0, s) for s in sorted({s for s in map(str, seasons) if not s.isdigit()})]
    return ", ".join(x for _, x in sorted(said))


def every_section(matches: pd.DataFrame) -> pd.DataFrame:
    """Every section of the career, in the order competitions stand everywhere (Tests, ODIs, T20Is, franchise leagues, domestic; most matches first
    in each): its matches, its seasons, the first and latest match, its format and level (the old site's "Sections" table on My team)."""
    from .competitions import ordered
    cols = ["section", "matches", "seasons", "first", "last", "format", "level"]
    if matches.empty:
        return pd.DataFrame(columns=cols)
    sec = (matches.groupby("section")
           .agg(matches=("match_id", "size"), seasons=("season", spans),
                first=("date", "min"), last=("date", "max"), format=("format", "first"), level=("level", "first"))
           .reindex(ordered(matches, list(matches.section.unique()))).rename_axis("section").reset_index())
    return sec[cols]


def points_rule(competition: str, fmt: str) -> tuple[str, dict]:
    """(description shown on the page, points per result).  Limited-overs leagues
    all use 2 for a win and 1 for a tie or no result.  First-class leagues only
    get points where the rules can be worked out from the scorecards."""
    if fmt in LIMITED:
        return "2 points for a win, 1 for a tie or no result. Teams level on points are split by more wins, then net run rate.", \
            dict(win=2, tie=1, nr=1, draw=0)
    if competition == "County Championship":
        return ("16 points for a win, 8 for a draw or a tie. Teams level on points are split by more wins, then fewer defeats. "
                "The real table also has batting and bowling bonus points; "
                "those depend on the score after 110 overs, which the scorecards don't show, so they aren't included."), \
            dict(win=16, tie=8, draw=8, nr=8)
    if competition == "Ranji Trophy":
        return ("6 points for a win (7 for a win by an innings or 10 wickets), 3 for a draw with the first-innings lead, "
                "1 for a draw without it (or when the lead wasn't decided: the side batting second neither passed the "
                "total nor finished its innings), 3 for a tie, 1 for no result. Teams level on points are split by more wins, "
                "then fewer defeats."), \
            dict(win=6, bonus_win=7, tie=3, draw_lead=3, draw=1, nr=1)
    return "The scorecards don't tell us this competition's points system, so teams are ordered by wins, then fewest defeats.", {}


def first_innings_lead(innings: pd.DataFrame) -> str:
    """The side ahead on first innings in a drawn first-class match (one match's innings), by the rule: settled once
    the side batting second passes the first side's total, or once both first innings are complete (all out or
    declared) with one side ahead. Otherwise (the second side's innings unfinished and behind, only one side batted,
    or level scores) no one has it, and both sides get the points for a draw without the lead."""
    first = innings[innings.team_innings == 1].sort_values("innings_no", kind="stable")
    if len(first) < 2:
        return ""
    a, b = first.iloc[0], first.iloc[1]
    if b.runs > a.runs:
        return str(b.team)
    if a.runs > b.runs and (bool(b.all_out) or bool(b.declared)):
        return str(a.team)
    return ""


def draw_leads(career, ids) -> dict:
    """{match id: the side with the first-innings lead} for these drawn matches (first_innings_lead)."""
    m = career.matches
    drawn = m.match_id[m.match_id.isin(ids) & (m.result_type == "draw")]
    inn = begun_in(career)[begun_in(career).match_id.isin(drawn)]
    return {mid: first_innings_lead(g) for mid, g in inn.groupby("match_id")}


def side_points(r, team: str, pts: dict, limited: bool, leads: dict) -> float:
    """The points one side gets from one league match (a row of career.matches), by the competition's rule: the one
    place this is worked out, for the table, the title race and the points through the season."""
    if not pts:
        return 0.0
    so = limited and r.result_type == "tie" and r.tiebreak_winner != ""    # a tie settled by a super over
    if r.winner == team or (so and r.tiebreak_winner == team):
        big = "bonus_win" in pts and (bool(r.innings_win) or r.margin_wickets == 10)
        return float(pts["bonus_win"] if big else pts["win"])
    if r.result_type == "tie" and not so:
        return float(pts["tie"])
    if r.result_type == "no result":
        return float(pts["nr"])
    if r.result_type == "draw":
        return float(pts.get("draw_lead", pts["draw"]) if leads.get(r.match_id, "") == team else pts["draw"])
    return 0.0


def _groups(matches: pd.DataFrame) -> list[tuple[str, pd.DataFrame, set]]:
    """Split league matches into groups: [(name, the group's matches, its teams)].

    Where the scorecards name the groups ("T20 Blast - North"), each team is in
    the group it played most of its named-group games in, and its table row counts
    all its league games, cross-group ones included (the Blast has some titled just
    "Group Match").  Otherwise groups are worked out from who played whom (teams in
    different groups never meet) and named Group A, B, …"""
    named = matches[~matches.stage.isin(["", "Group"]) & ~matches.stage.str.startswith("Division")]
    if len(named):
        count: dict[str, dict[str, int]] = {}
        for stage, h, a in zip(named.stage, named.home, named.away):
            for t in (h, a):
                count.setdefault(t, {}).setdefault(stage, 0)
                count[t][stage] += 1
        home = {t: max(c, key=c.get) for t, c in count.items()}
        everyone = set(matches.home) | set(matches.away)
        # (one name for everybody is one table, whoever has met whom so far: a career that holds only the Blast's North Group had two tables of that name while its sides
        # were still in two halves that hadn't met, and one's places drawn over the other's: 25 December)
        if set(home) == everyone:
            out = []
            # by when each group started, groups starting the same day by name (a set's own order changes from one
            # start of the site to the next: found by the speed work's checks, 9 December)
            for g in sorted(sorted(set(home.values())), key=lambda g: named[named.stage == g].date.min()):
                teams = {t for t, gg in home.items() if gg == g}
                out.append((g, matches[matches.home.isin(teams) | matches.away.isin(teams)], teams))
            return out
    teams = sorted(set(matches.home) | set(matches.away))
    parent = {t: t for t in teams}

    def find(t):
        while parent[t] != t:
            parent[t] = parent[parent[t]]
            t = parent[t]
        return t

    for h, a in zip(matches.home, matches.away):
        parent[find(h)] = find(a)
    comps: dict[str, set] = {}
    for t in teams:
        comps.setdefault(find(t), set()).add(t)
    parts = sorted(comps.values(), key=lambda s: matches[matches.home.isin(s) | matches.away.isin(s)].date.min())

    def name_of(gm: pd.DataFrame) -> str:
        n = gm.stage[~gm.stage.isin(["", "Group"]) & ~gm.stage.str.startswith("Division")]
        return n.mode().iloc[0] if len(n) else ""

    # (sides whose games carry the same group's name are in it, met or not)
    by_name: dict[str, set] = {}
    for p in parts:
        n = name_of(matches[matches.home.isin(p) | matches.away.isin(p)])
        by_name.setdefault(n or f"?{min(p)}", set()).update(p)
    parts = list(by_name.values())

    if len(parts) == 1 or any(len(p) < 3 for p in parts):
        # one group, or too few games yet to tell the groups apart
        return [(name_of(matches) if len(parts) == 1 and name_of(matches) else "League", matches, set(teams))]
    out, letters = [], iter("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    for p in parts:
        gm = matches[matches.home.isin(p) | matches.away.isin(p)]
        out.append((name_of(gm) or f"Group {next(letters)}", gm, p))
    return out


# competitions with no league table and no champion, only each team's record: bilateral internationals, and
# tour games and World XI games
BILATERAL = {"Test", "ODI", "T20I"} | {f"{s} · {f}" for s in (C.WORLD_XI_SECTION, C.TOUR_SECTION) for f in C.FORMATS}
LONG = pd.Timedelta(days=150)       # no season has a break that long (the longest in a real career of 5,441 matches: 84 days)


def long_over(career, season: pd.DataFrame) -> bool:
    """Has the career gone on long past the last of this season's matches? Then nothing more of it is played, whatever is missing from the cards. (Not for a
    year of international cricket: that ends with the year.)"""
    return bool(len(season)) and career.matches.date.max() - season.date.max() > LONG


def games_each(matches: pd.DataFrame) -> int | None:
    """How many games every side has in a season of a league that ends without a final; None when the game has no such league by that name."""
    from .shapes import GAME
    if matches.empty:
        return None
    way = GAME.get(str(matches.event.iloc[0]), GAME.get(str(matches.competition.iloc[0])))
    return None if way is None or way.knockouts else way.games


def league_finished(matches: pd.DataFrame) -> bool:
    """A league without a final is over once every team has played a full season's games: the game's own number for that competition (shapes.GAME; until 30
    December only the County Championship's was known, and a Logan Cup won two years before was still "leading so far")."""
    full = games_each(matches)
    if not full:
        return False
    lg = matches[~matches.knockout]
    played = pd.concat([lg.home, lg.away]).value_counts()
    return bool(len(played) and (played >= full).all())


def league_tables(career, ids, groups: tuple = ()) -> list[tuple[str, pd.DataFrame, str]]:
    """[(group name, table, points rule)] for the league (non-knockout) matches: worked out from these matches only,
    so kept under their exact contents (keep.by_matches); a copy each time. `groups` ((name, its sides), ...): these tables as they stood then, instead of the groups those matches
    make by themselves (a few games into a season they're often worked out into groups of who has met whom)."""
    from .keep import by_matches
    got = by_matches(career, "league_tables", ids, lambda: _league_tables(career, ids, groups), ("ccstats.tables", "ccstats.shapes"), extra=tuple((n, tuple(sorted(s))) for n, s in groups))
    return [(label, t.copy(), rule) for label, t, rule in got]


def _counting(career, m: pd.DataFrame) -> dict:
    """What a table needs to know about its competition: the points rule and its words, who batted first, who led on first innings."""
    comp, fmt = m.competition.iloc[0], m.format.iloc[0]
    bilateral = comp in BILATERAL
    rule_text, pts = points_rule(comp, fmt)
    if bilateral:
        kind = "Bilateral series" if comp in ("Test", "ODI", "T20I") else "Tour games and World XI games"
        rule_text, pts = (f"{kind} have no league table, so this is each team's record in them, ordered by "
                          "wins, then fewest defeats" + (", then net run rate." if fmt in LIMITED else ".")), {}
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)]
    return dict(bilateral=bilateral, limited=fmt in LIMITED, rule=rule_text, pts=pts, began=dict(zip(inn.match_id[inn.innings_no == 1], inn.team[inn.innings_no == 1])),
                leads=draw_leads(career, m.match_id) if "draw_lead" in pts else {})


def table_of(career, group, how: dict | None = None) -> pd.DataFrame:
    """One table (a shapes.Group: its games and its sides), best first. The games a Super Six brings along count in everything but net run rate."""
    gm, members = group.games, group.members
    how = how or _counting(career, gm)
    limited, pts, began, leads = how["limited"], how["pts"], how["began"], how["leads"]
    tt = A.team_table(career, gm.match_id[~gm.match_id.isin(group.brought)]).set_index("team")
    rows = []
    for team in sorted(set(gm.home) | set(gm.away)):
        if team not in members:
            continue  # a cross-group opponent: it has its own group's table
        mine = gm[(gm.home == team) | (gm.away == team)]
        # a tie settled by a super over counts as a win for the side that won it
        # (no super overs in first-class cricket)
        so = (mine.result_type == "tie") & (mine.tiebreak_winner != "") if limited else pd.Series(False, index=mine.index)
        wins = (mine.winner == team) | (so & (mine.tiebreak_winner == team))
        won = int(wins.sum())
        lost = int(((mine.winner != team) & (mine.winner != "")).sum() + (so & (mine.tiebreak_winner != team)).sum())
        tied = int(((mine.result_type == "tie") & ~so).sum())
        nr = int((mine.result_type == "no result").sum())
        drawn = int((mine.result_type == "draw").sum())
        points = sum(side_points(r, team, pts, limited, leads) for r in mine.itertuples()) if pts else np.nan
        # (the wins by who batted first add up to the wins, and the games to those with a result: until 25 December a super-over win was in neither, and a washout counted as a chase)
        first, done = mine.match_id.map(began) == team, mine.result_type != "no result"
        own = tt.loc[team] if team in tt.index else None
        rows.append(dict(team=team, played=len(mine), won=won, lost=lost, drawn=drawn, tied=tied, no_result=nr,
                         points=points, nrr=own.nrr if own is not None else np.nan, rpw_for=own.rpw_for if own is not None else np.nan,
                         rpw_against=own.rpw_against if own is not None else np.nan,
                         first_won=int((first & wins).sum()), first_n=int((first & done).sum()),
                         second_won=int((~first & wins).sum()), second_n=int((~first & done).sum())))
    if not rows:
        return pd.DataFrame()
    t = pd.DataFrame(rows)
    # (the words of the rule above, in its order: a list of records split level wins by the rate before the defeats until 25 December)
    keys = (["points"] if pts else []) + (["won", "lost", "nrr"] if how["bilateral"] and limited else ["won", "nrr", "lost"] if limited else ["won", "lost"])
    if group.brought:   # (no game of its own stage yet: a rate of nothing, neither ahead of nor behind the others')
        t = t.assign(rate_=t.nrr.fillna(0.0))
        keys = [k if k != "nrr" else "rate_" for k in keys]
    t = t.sort_values(keys, ascending=[k == "lost" for k in keys], kind="stable").reset_index(drop=True).drop(columns="rate_", errors="ignore")
    t.index = t.index + 1
    return t


def stage_words(stage: str) -> str:
    """What a second stage's table counts, for the line under it."""
    from .shapes import brings
    if not stage:
        return ""
    if brings(stage):
        return (f"The {stage}'s own table: each side brings along the points of its group games against the others who came through from the same group, "
                f"and nothing else; net run rate is from the {stage}'s games alone. ")
    return f"The {stage}'s own table: it starts from nothing, and only the {stage}'s games count. "


def _league_tables(career, ids, asked: tuple = ()) -> list[tuple[str, pd.DataFrame, str]]:
    """[(group name, table, points rule)] for the league (non-knockout) matches.
    Bilateral internationals have no league: they get one table of every
    team's record, ordered by wins, with no points. A tournament with a second group stage has a table for each
    (ccstats/shapes.py), the one being played first."""
    from .shapes import Group, own_table, split
    m = career.matches[career.matches.match_id.isin(ids) & ~career.matches.knockout].sort_values("date", kind="stable")
    if m.empty:
        return []
    how = _counting(career, m)
    groups = ([own_table(career, m, n, s) for n, s in asked] if asked else [Group("Every team", m, set(m.home) | set(m.away))] if how["bilateral"] else split(career, m))
    out = []
    for g in groups:
        t = table_of(career, g, how) if len(g.games) else pd.DataFrame()
        if len(t):
            out.append((g.label, t, stage_words(g.stage) + how["rule"]))
    return out


def current(tables: list) -> list:
    """Of league_tables' tables, those of the stage being played (the Super Eight's, once it has begun)."""
    from .shapes import is_second
    return [x for x in tables if is_second(x[0]) == is_second(tables[0][0])] if tables else []


def knockouts(career, ids) -> pd.DataFrame:
    """Knockout matches in bracket order (quarter-finals first, final last)."""
    m = career.matches[career.matches.match_id.isin(ids) & career.matches.knockout].copy()
    if m.empty:
        return m
    m["round"] = m.stage.map(lambda s: KNOCKOUT_ORDER.index(s) if s in KNOCKOUT_ORDER else len(KNOCKOUT_ORDER))
    m["through"] = np.where(m.winner != "", m.winner, m.tiebreak_winner)
    m = m.sort_values(["round", "date"]).reset_index(drop=True)
    # a knockout with no winner on the card (washed out, or no result): the side that plays in a later round is the
    # one that went through (the game sent it on, by its league position); the final has no later round, so stays
    for i in m.index[m.through == ""]:
        later = m[(m["round"] > m.at[i, "round"]) | ((m["round"] == m.at[i, "round"]) & (m.date > m.at[i, "date"]))]
        still = set(later.home) | set(later.away)
        on = [t for t in (m.at[i, "home"], m.at[i, "away"]) if t in still]
        if len(on) == 1 and m.at[i, "stage"] != "Qualifier 1":   # (Qualifier 1's loser plays on too: never told this way)
            m.at[i, "through"] = on[0]
    return m


def series_table(career, ids) -> pd.DataFrame:
    """One row per bilateral series: score line, the matches nobody won (`rest`: "1 drawn", "2 no result") and the leading run-scorer and wicket-taker."""
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.series_id != "")]
    rows = []
    for sid, g in m.groupby("series_id", sort=False):
        g = g.sort_values("date", kind="stable")
        a, b = g.home.iloc[0], g.away.iloc[0]
        sw = series_winners(g)        # (a super-over win counts in a series)
        wa, wb = sw.count(a), sw.count(b)
        length = int(g.series_length.max()) if g.series_length.notna().any() else len(g)
        bat = career.batting[career.batting.match_id.isin(g.match_id)].groupby("player").runs.sum()
        bowl = career.bowling[career.bowling.match_id.isin(g.match_id)].groupby("player").wickets.sum()
        if wa == wb:
            line = f"{a} {wa}–{wb} {b}"
        else:
            lead, trail = (a, b) if wa > wb else (b, a)
            line = f"{lead} {max(wa, wb)}–{min(wa, wb)} {trail}"
        done = len(g) >= length
        rows.append(dict(series_id=sid, start=g.date.min(), teams=f"{a} v {b}", score=line,
                         played=len(g), length=length, drawn=int((g.result_type == "draw").sum()), rest=rest_said(g),
                         super_over=bool(((g.result_type == "tie") & (g.tiebreak_winner != "")).any()),
                         result=("Series drawn" if wa == wb else f"{a if wa > wb else b} won the series") if done else
                         ("Level" if wa == wb else f"{a if wa > wb else b} lead") + f" · {len(g)} of {length} played",
                         top_runs=f"{on_top(bat.index[bat == bat.max()])} ({int(bat.max()):,})" if len(bat) else "–",
                         top_wickets=f"{on_top(bowl.index[bowl == bowl.max()])} ({int(bowl.max())})" if len(bowl) and bowl.max() > 0 else "–",
                         match_ids=list(g.match_id)))
    return pd.DataFrame(rows, columns=["series_id", "start", "teams", "score", "played", "length", "drawn", "rest", "super_over", "result",
                                       "top_runs", "top_wickets", "match_ids"]).sort_values("start", ascending=False, kind="stable")


def series_leaders(career, ids, n: int = 6) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The most runs and the most wickets in one series (its matches): (batters: player, team, runs, balls, inns,
    outs, hs, hs_no (their highest was not out), most runs first, fewer balls first among equals; bowlers: player, team, wickets, runs, balls, economy,
    most wickets first, fewer runs first among equals)."""
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
    sb = b.groupby(["player", "team"]).agg(runs=("runs", "sum"), balls=("balls", "sum"), inns=("runs", "size"),
                                           outs=("out", "sum"), hs=("runs", "max")).reset_index()
    unbeaten = b[~b.out.astype(bool)].groupby(["player", "team"]).runs.max()
    sb = sb.assign(hs_no=[unbeaten.get((p, t), -1) == h for p, t, h in zip(sb.player, sb.team, sb.hs)])      # ("109" beside 109* in the table under it, until 31 December)
    sb = sb.sort_values(["runs", "balls", "player"], ascending=[False, True, True]).head(n).reset_index(drop=True)
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
    sw = w.groupby(["player", "team"]).agg(wickets=("wickets", "sum"), runs=("runs", "sum"),
                                           balls=("balls", "sum")).reset_index()
    sw = sw.assign(economy=sw.runs / sw.balls * 6)
    sw = sw.sort_values(["wickets", "runs", "player"], ascending=[False, True, True]).head(n).reset_index(drop=True)
    return sb, sw

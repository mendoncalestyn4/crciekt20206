"""The second wave of features: streaks and career journeys, Player of the Match,
deadly duos, rivalries, "on pace for", extras, chasing, par scores, headlines,
all-round match performances, team style, opponent previews and the honours board.

Everything works on a set of match ids (one section, usually) so, like the rest
of the site, competitions are never mixed."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bygroup import at_matches, of_match, of_matches, of_player, rows_of
from . import analysis as A
from .stats import begun_in, Scope, as_word, kind_of, on_top, player_tables



# --------------------------------------------------------------------------- #
# 5 · streaks and career journey
# --------------------------------------------------------------------------- #


def _longest(flags) -> tuple[int, int]:
    """(longest run of True, current run of True at the end)."""
    best = run = 0
    for f in flags:
        run = run + 1 if f else 0
        best = max(best, run)
    return best, run


def batting_streaks(inns: pd.DataFrame, kind: str) -> list[dict]:
    """Longest and current runs for a player's innings (oldest first)."""
    if inns.empty:
        return []
    from .stats import bars_for
    b = bars_for(kind)
    runs, out = inns.runs.to_numpy(), inns.out.to_numpy()
    rows = []
    marks = list(dict.fromkeys([b["decent"], b["big"]]))  # a decent score and a big one: 20 and 50 in T20, 50 and 100 in Tests
    for label, flags in ([(f"Innings in a row with {m}+", runs >= m) for m in marks] +
                         [("Innings in a row reaching double figures", runs >= 10),
                         ("Innings in a row without a duck", ~((runs == 0) & out)),
                         ("Ducks in a row", (runs == 0) & out)]):
        best, now = _longest(flags)
        rows.append(dict(streak=label, longest=best, current=now))
    return rows


def bowling_streaks(spells: pd.DataFrame, kind: str = "t20") -> list[dict]:
    """Wicket streaks; the steps follow the format (1+, 2+, 3+ in T20; 1+, 2+, 4+ one-day; 1+, 3+, 5+ in Tests)."""
    from .stats import bars_for
    if spells.empty:
        return []
    w = spells.wickets.to_numpy()
    rows = []
    steps = bars_for(kind)["wicket_steps"]
    for label, flags in ([("Innings in a row taking a wicket" if k == 1 else f"Innings in a row with {k}+ wickets", w >= k)
                          for k in steps] + [("Wicketless innings in a row", w == 0)]):
        best, now = _longest(flags)
        rows.append(dict(streak=label, longest=best, current=now))
    return rows


def journey(career, player: str) -> pd.DataFrame:
    """Every team and competition a player has turned out in, in date order."""
    b = of_player(career, "batting", player)
    w = of_player(career, "bowling", player)
    # (by competition as it's run, so a World Cup shows as its own stop on the journey)
    date, event, season = (of_matches(career, c) for c in ("date", "event", "season"))
    made: dict = {}
    for mid, r, did in zip(b.match_id.tolist(), b.runs.tolist(), b.did_bat.tolist()):
        made[mid] = made.get(mid, 0) + (r if did else 0)
    took: dict = {}
    for mid, k in zip(w.match_id.tolist(), w.wickets.tolist()):
        took[mid] = took.get(mid, 0) + k
    stops: dict = {}
    for mid, team in sorted(set(zip(b.match_id.tolist(), b.team.tolist()))):
        stops.setdefault((team, event[mid], season[mid]), []).append(mid)
    rows = []
    for team, comp, year in sorted(stops):
        ids = stops[(team, comp, year)]
        days = [date[i] for i in ids]
        rows.append(dict(first=min(days), last=max(days), team=team, section=comp, season=year,
                         matches=len(ids), runs=int(sum(made[i] for i in ids)), wickets=int(sum(took.get(i, 0) for i in ids))))
    return pd.DataFrame(rows, columns=["first", "last", "team", "section", "season", "matches", "runs", "wickets"]) \
        .sort_values("first", kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 9 · Player of the Match
# --------------------------------------------------------------------------- #


def player_of_match(career, ids) -> pd.DataFrame:
    """Awards per player, with how many came in knockouts and finals."""
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.player_of_match != "")]
    if m.empty:
        return pd.DataFrame(columns=["player", "team", "awards", "knockouts", "finals", "matches", "rate"])
    xi = career.batting[career.batting.match_id.isin(ids)].drop_duplicates(["match_id", "player"])
    played = xi.groupby("player").match_id.size()
    side, team_of = dict(zip(zip(xi.match_id, xi.player), xi.team)), {}
    for r in m.itertuples():          # (their side in the first of the matches they were named in)
        team_of.setdefault(r.player_of_match, side.get((r.match_id, r.player_of_match), ""))
    g = m.groupby("player_of_match").agg(awards=("match_id", "size"), knockouts=("knockout", "sum"),
                                         finals=("stage", lambda s: int((s == "Final").sum()))).reset_index()
    g = g.rename(columns={"player_of_match": "player"})
    g["team"] = g.player.map(team_of)
    g["matches"] = g.player.map(played).fillna(0).astype(int)
    g["rate"] = np.where(g.matches > 0, g.awards / g.matches.replace(0, np.nan) * 100, np.nan)
    g["knockouts"] = g.knockouts.astype(int)
    return g.sort_values(["awards", "rate"], ascending=False).reset_index(drop=True)[
        ["player", "team", "awards", "knockouts", "finals", "matches", "rate"]]


# --------------------------------------------------------------------------- #
# 11 · deadly duos (catcher + bowler)
# --------------------------------------------------------------------------- #


def deadly_duos(career, ids) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(fielder-and-bowler pairs, caught-and-bowled)."""
    f = career.fielding[career.fielding.match_id.isin(ids) & career.fielding.resolved]
    pairs = f[f.player != f.bowler]
    duo = (pairs.groupby(["player", "bowler", "team", "kind"]).size().rename("wickets").reset_index()
           .sort_values("wickets", ascending=False, kind="stable").reset_index(drop=True))
    cab = (f[(f.player == f.bowler) & (f.kind == "caught")].groupby(["bowler", "team"]).size().rename("wickets")
           .reset_index().sort_values("wickets", ascending=False, kind="stable").reset_index(drop=True))
    return duo, cab


# --------------------------------------------------------------------------- #
# 12 · rivalries
# --------------------------------------------------------------------------- #


RIVALRY_COLUMNS = ["team_a", "team_b", "played", "wins_a", "wins_b", "other", "last5", "last", "current_team", "current_n",
                   "longest_team", "longest_n", "longest_from", "longest_to"]


def rivalry_runs(g: pd.DataFrame) -> dict:
    """The wins in a row in one rivalry (its matches in played order): the run going now and the longest ever. A draw
    or a tie ends a run; a no-result is skipped (it neither ends nor adds to one). The longest: the first one on a
    tie, with the dates of its first and last win."""
    cur_t, cur_n, best = "", 0, ("", 0, None, None)
    start = None
    for r in g.itertuples():
        if r.result_type == "no result":
            continue
        w = r.winner
        if not w:                      # a draw or a tie
            cur_t, cur_n = "", 0
            continue
        if w == cur_t:
            cur_n += 1
        else:
            cur_t, cur_n, start = w, 1, r.date
        if cur_n > best[1]:
            best = (cur_t, cur_n, start, r.date)
    return dict(current_team=cur_t, current_n=cur_n, longest_team=best[0], longest_n=best[1], longest_from=best[2],
                longest_to=best[3])


def rivalries(career, ids) -> pd.DataFrame:
    """Every pair of teams that have met: record, the last few results, the run of wins going now and the longest."""
    from .records import by_played
    m = by_played(career, career.matches[career.matches.match_id.isin(ids)])
    rows = []
    for pair, g in m.groupby(m.apply(lambda r: tuple(sorted((r.home, r.away))), axis=1), sort=False):
        a, b = pair
        wa, wb = int((g.winner == a).sum()), int((g.winner == b).sum())
        last = "".join("A" if w == a else "B" if w == b else "–" for w in g.winner.tail(5))
        rows.append(dict(team_a=a, team_b=b, played=len(g), wins_a=wa, wins_b=wb, other=len(g) - wa - wb,
                         last5=last, last=g.date.max(), **rivalry_runs(g)))
    return pd.DataFrame(rows, columns=RIVALRY_COLUMNS).sort_values(["played", "last", "team_a"], ascending=[False, False, True]) \
        .reset_index(drop=True)


def rivalry_players(career, ids, a: str, b: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Top run-scorers and wicket-takers in games between two teams. Somebody who has played for both is one player, with both their sides ("A / B", the one they did more for first): until 25 December they
    were in the list twice, with a part of their runs each, and never at the top of it."""
    m = career.matches[career.matches.match_id.isin(ids)]
    games = m[((m.home == a) & (m.away == b)) | ((m.home == b) & (m.away == a))].match_id
    bat = career.batting[career.batting.match_id.isin(games) & career.batting.did_bat]
    bowl = career.bowling[career.bowling.match_id.isin(games)]
    sides = lambda d, what: {p: " / ".join(g.sort_values([what, "team"], ascending=[False, True]).team) for p, g in d.groupby(["player", "team"])[what].sum().reset_index().groupby("player")}   # noqa: E731
    tb = bat.groupby("player").agg(runs=("runs", "sum"), innings=("runs", "size"), outs=("out", "sum")).reset_index()
    tb.insert(1, "team", tb.player.map(sides(bat, "runs")))
    tb["average"] = np.where(tb.outs > 0, tb.runs / tb.outs.replace(0, np.nan), np.nan)
    tw = bowl.groupby("player").agg(wickets=("wickets", "sum"), runs=("runs", "sum"), balls=("balls", "sum")).reset_index()
    tw.insert(1, "team", tw.player.map(sides(bowl, "wickets")))
    tw["average"] = np.where(tw.wickets > 0, tw.runs / tw.wickets.replace(0, np.nan), np.nan)
    return (tb.sort_values("runs", ascending=False, kind="stable").reset_index(drop=True),
            tw[tw.wickets > 0].sort_values(["wickets", "runs"], ascending=[False, True]).reset_index(drop=True))


# --------------------------------------------------------------------------- #
# 13 · on pace for
# --------------------------------------------------------------------------- #


def season_in_progress(career, section: str) -> tuple[str, int, int] | None:
    """(latest season, matches so far, matches in a full season) when the latest
    season of a section looks unfinished: fewer matches than the season before
    and no final yet.  None when there's nothing to go on."""
    from .tables import long_over
    m = career.matches[career.matches.section == section]
    seasons = sorted(m.season.unique())
    if len(seasons) < 2:
        return None
    cur, prev = seasons[-1], seasons[-2]
    now, full = int((m.season == cur).sum()), int((m.season == prev).sum())
    # a final ends a league's season; a World Cup final doesn't end a year of international cricket
    final = (m.season == cur) & (m.stage == "Final") & (m.level != "International")
    if now >= full or final.any() or m.level.iloc[0] != "International" and long_over(career, m[m.season == cur]):
        return None
    return cur, now, full


def _season_best(career, section: str) -> dict:
    """The most runs and the most wickets anyone made in one of the competition's finished seasons: {runs, wickets: (how many, who, season)}."""
    from .keep import on_career

    def make():
        out = {}
        seasons = sorted(career.matches.season[career.matches.section == section].unique())
        for i, what in enumerate(("runs", "wickets")):
            hist = []
            for s in seasons[:-1]:
                t = player_tables(career, Scope(sections=[section], seasons=[s]))[i]
                if len(t):
                    top = t.sort_values(what, ascending=False, kind="stable").iloc[0]
                    hist.append((int(top[what]), top.player, s))
            out[what] = max(hist) if hist else (0, "", "")
        return out
    return on_career(career, ("season_best", section), make)


def on_pace(career, section: str, min_matches: int = 2, ups: dict | None = None) -> pd.DataFrame:
    """Runs and wickets each player is on course for this season: what they have, and what to expect of them (ahead.rates: this season's
    rate with their own usual in it) in the matches their side still has: the ones in its schedule (`ups`: ahead.schedules), else as many as
    it played last season. Against the section's season record."""
    from . import ahead as AH
    info = season_in_progress(career, section)
    cols = ["player", "team", "what", "so_far", "matches", "left", "by", "projected", "record", "record_holder", "beats_record"]
    r = AH.rates(career, section)
    if r.empty:
        return pd.DataFrame(columns=cols)
    ahead = {t: AH.left(career, ups, t, section) for t in r.team.unique()}
    if info is None and not any(x["by"] == "schedule" for x in ahead.values()):     # (the season looks over, and nothing says otherwise)
        return pd.DataFrame(columns=cols)
    rows = []
    for what in ("runs", "wickets"):
        rec = _season_best(career, section)[what]
        for x in r[r[what] > 0].itertuples():
            a = ahead[x.team]
            if x.played < min_matches or not a["n"] or (info is None and a["by"] != "schedule"):
                continue
            proj = getattr(x, what) + getattr(x, f"{what}_each") * a["n"]
            rows.append(dict(player=x.player, team=x.team, what=what, so_far=int(getattr(x, what)), matches=int(x.played), left=int(a["n"]), by=a["by"],
                             projected=round(proj), record=rec[0], record_holder=f"{rec[1]} ({rec[2]})" if rec[1] else "", beats_record=round(proj) > rec[0] > 0))
    return pd.DataFrame(rows, columns=cols).sort_values(["projected", "so_far", "player"], ascending=[False, False, True]).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 15 · extras and discipline
# --------------------------------------------------------------------------- #


def discipline(career, ids) -> pd.DataFrame:
    """Extras each team conceded (as the fielding side), per match."""
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)]
    g = inn.groupby("opposition").agg(matches=("match_id", "nunique"), extras=("extras", "sum"), wides=("wides", "sum"),
                                      no_balls=("no_balls", "sum"), byes=("byes", "sum"), leg_byes=("leg_byes", "sum"),
                                      balls=("balls", "sum")).reset_index().rename(columns={"opposition": "team"})
    for c in ("extras", "wides", "no_balls", "byes", "leg_byes"):
        g[f"{c}_per_match"] = g[c] / g.matches
    g["extras_per_100_balls"] = np.where(g.balls > 0, g.extras / g.balls.replace(0, np.nan) * 100, np.nan)
    return g.sort_values("extras_per_match", kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 16 · chasing
# --------------------------------------------------------------------------- #


def chasing(career, ids, min_innings: int = 2, who: str | None = None) -> pd.DataFrame:
    """Batting in chases (limited-overs sections, and 4th innings in multi-day),
    split into chases that were won and ones that were lost. `who`: only this player's."""
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat] if who is None else of_player(career, "batting", who, ids, only="did_bat")
    # a chase is the second innings of a one-day game and the fourth of a multi-day one. (By "the last innings of the match" until 31 December: the third innings of a side
    # beaten by an innings, with nothing to chase, was a chase lost.)
    b = b[b.innings_no.to_numpy() == np.where(b.match_id.map(of_matches(career, "format")).isin(["Test", "First-class"]), 4, 2)]
    win = b.match_id.map(of_matches(career, "winner"))
    b = b.assign(result=np.where(win == b.team, "won", np.where(win == "", "other", "lost")))
    b = b[b.result != "other"]
    cols = ["player", "team", "innings", "runs", "average", "strike_rate", "won_innings", "won_average",
            "not_out_in_wins", "lost_innings", "lost_average"]
    if b.empty:
        return pd.DataFrame(columns=cols)
    # every player at once (19 December: player by player, a second of each competition's and season's parts)
    b = b.assign(out_=b.out.astype(bool).astype(int), notout=(~b.out.astype(bool)).astype(int))
    g = b.groupby("player")
    a = pd.DataFrame({"innings": g.size(), "runs": g.runs.sum(), "outs": g.out_.sum(), "balls": g.balls.sum(),
                      "team": g.team.agg(lambda t: " / ".join(sorted(set(t))))})
    w = b[b.result == "won"].groupby("player").agg(won_innings=("runs", "size"), won_runs=("runs", "sum"),
                                                   won_outs=("out_", "sum"), not_out_in_wins=("notout", "sum"))
    lo = b[b.result == "lost"].groupby("player").agg(lost_innings=("runs", "size"), lost_runs=("runs", "sum"),
                                                     lost_outs=("out_", "sum"))
    a = a.join(w).join(lo).fillna({k: 0 for k in ("won_innings", "won_runs", "won_outs", "not_out_in_wins",
                                                    "lost_innings", "lost_runs", "lost_outs")})
    a = a[a.innings >= min_innings]

    def avg(runs, outs):
        return np.where(outs > 0, runs / outs.where(outs > 0, 1), np.nan)
    out = pd.DataFrame({"player": a.index, "team": a.team.to_numpy(), "innings": a.innings.astype(int).to_numpy(),
                        "runs": a.runs.astype(int).to_numpy(), "average": avg(a.runs, a.outs),
                        "strike_rate": np.where(a.balls > 0, a.runs / a.balls.where(a.balls > 0, 1) * 100, np.nan),
                        "won_innings": a.won_innings.astype(int).to_numpy(), "won_average": avg(a.won_runs, a.won_outs),
                        "not_out_in_wins": a.not_out_in_wins.astype(int).to_numpy(),
                        "lost_innings": a.lost_innings.astype(int).to_numpy(), "lost_average": avg(a.lost_runs, a.lost_outs)},
                       columns=cols)
    return out.sort_values("runs", ascending=False, kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 22 · par score at each wicket
# --------------------------------------------------------------------------- #


def usual_falls(f: pd.DataFrame) -> dict:
    """{wicket: the usual score when it falls} for these falls of wickets (match_id, innings_no, wicket, score): the first wicket's middle score, and from there on each wicket adds the step between
    the two middle scores of the innings that lost both. (Until 30 December every wicket had its own middle score: the later ones only of the poorer innings that lost so many, and so a side's
    opponents "usually" stood at 230/6 and then at 197/7.)"""
    p = f.pivot_table(index=["match_id", "innings_no"], columns="wicket", values="score", aggfunc="max") if len(f) else pd.DataFrame()
    out, at = {}, 0.0
    for w in p.columns:
        here = p[w].dropna()
        if w == 1:
            at = float(here.median())
        else:
            both = p[[w - 1, w]].dropna() if w - 1 in p.columns else here.iloc[:0]
            at = max(at, float(here.median())) if both.empty else at + float(both[w].median() - both[w - 1].median())
        out[int(w)] = at
    return out


def par_by_wicket(career, ids) -> pd.DataFrame:
    """The usual score when each wicket falls in these matches (`usual_falls`), and in how many innings that wicket fell."""
    f = career.fow[career.fow.match_id.isin(ids)]
    g = f.groupby("wicket").score.agg("size").rename("innings").reset_index()
    g.insert(1, "par", g.wicket.map(usual_falls(f)).astype(float))
    return g


# --------------------------------------------------------------------------- #
# 25 · all-round match performances
# --------------------------------------------------------------------------- #


def all_round_scores(career, ids) -> pd.DataFrame:
    """Everyone who both scored runs and took a wicket in the same match, each with the match's points (points.py), the best first; without the figures said
    (`with_figures`: only the few that are shown need them. Said for everyone, they were nearly a minute of getting every competition together ready)."""
    from .points import by_match
    t = by_match(career, ids)
    t = t[(t.runs.to_numpy() > 0) & (t.wickets.to_numpy() > 0)].rename(columns=dict(points="score"))  # both bat and ball
    m = career.matches.iloc[at_matches(career, t.match_id)]
    home, away = m.home.to_numpy(dtype=object), m.away.to_numpy(dtype=object)
    team = t.team.to_numpy(dtype=object)
    t = t.assign(date=m.date.to_numpy(), section=m.section.to_numpy(), against=np.where(team == home, away, home), won=m.winner.to_numpy(dtype=object) == team)
    return t.sort_values(["score", "date", "match_id", "player", "team"], ascending=[False, True, True, True, True]).reset_index(drop=True)


def with_figures(career, rows: pd.DataFrame) -> pd.DataFrame:
    """These all-round matches with their figures said ("0 & 8 runs & 5/40": both innings of a two-innings match)."""
    said = []
    for mid, p, team, w, c in zip(rows.match_id, rows.player, rows.team, rows.wickets, rows.conceded):
        s = " & ".join(map(str, of_match(career, "batting", mid, did_bat=True, team=team, player=p).runs))
        said.append(f"{s} run{'' if s == '1' else 's'} & {int(w)}/{int(c)}")
    return rows.assign(figures=said)


def all_round_matches(career, ids, top: int = 20) -> pd.DataFrame:
    """Best single-match efforts with bat and ball together, by the site's one points rule (points.py)."""
    return with_figures(career, all_round_scores(career, ids).head(top))[["player", "team", "against", "date", "figures", "runs", "wickets", "score", "won", "match_id"]]


# --------------------------------------------------------------------------- #
# 27 · team style
# --------------------------------------------------------------------------- #

STYLE = [  # (label, column, higher is ...)
    ("Share of runs in boundaries", "boundary_pct", "more boundary-heavy"),
    ("Sixes per match", "sixes_per_match", "more sixes"),
    ("Share of runs from the top 3", "top3_pct", "leans more on the top order"),
    ("Run rate", "run_rate", "scores faster"),
    ("Wickets per match (bowling)", "wkts_per_match", "takes more wickets"),
    ("Economy (bowling)", "economy", "concedes faster"),
    ("Share of wickets bowled or lbw", "bowled_lbw_pct", "more wickets that hit the stumps"),
    ("Share of wickets to catches", "caught_pct", "more wickets from catches"),
]


def team_style(career, ids) -> pd.DataFrame:
    """How each team plays, one row per team."""
    ids = ids if isinstance(ids, (pd.Series, tuple, frozenset)) else tuple(ids)
    m = career.matches[career.matches.match_id.isin(ids)]
    rows = []
    for team in sorted(set(m.home) | set(m.away)):
        n = int(((m.home == team) | (m.away == team)).sum())
        b, took = rows_of(career, career.batting, "team", team, ids, "did_bat"), rows_of(career, career.batting, "opposition", team, ids, "out")
        i_for, i_against = (rows_of(career, begun_in(career), side, team, ids) for side in ("team", "opposition"))
        runs_bat = b.runs.sum()
        rows.append(dict(
            team=team, matches=n,
            boundary_pct=(4 * b.fours + 6 * b.sixes).sum() / runs_bat * 100 if runs_bat else np.nan,
            sixes_per_match=b.sixes.sum() / n if n else np.nan,
            top3_pct=b[b.position <= 3].runs.sum() / runs_bat * 100 if runs_bat else np.nan,
            run_rate=i_for.runs.sum() / i_for.balls.sum() * 6 if i_for.balls.sum() else np.nan,
            wkts_per_match=i_against.wickets.sum() / n if n else np.nan,
            economy=i_against.runs.sum() / i_against.balls.sum() * 6 if i_against.balls.sum() else np.nan,
            bowled_lbw_pct=took.how_out.isin(["bowled", "lbw"]).mean() * 100 if len(took) else np.nan,
            caught_pct=(took.how_out == "caught").mean() * 100 if len(took) else np.nan,
            # what each is out of (teamlook.against adds several competitions up by it)
            off_bat=int(runs_bat), faced=int(i_for.balls.sum()), bowled=int(i_against.balls.sum()), outs=len(took)))
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# 32 · opponent preview
# --------------------------------------------------------------------------- #


def opponent_preview(career, ids, opponent: str, recent: int = 5) -> dict:
    """What to expect from a team: recent results, players in form, how their
    batters get out, how often they collapse."""
    tm = A.team_matches(career, ids, opponent)
    kind = kind_of(career.matches[career.matches.match_id.isin(ids)])
    recent_ids = list(tm.match_id.tail(recent * 2))  # their last few games for form
    bat = career.batting[career.batting.match_id.isin(recent_ids) & (career.batting.team == opponent) & career.batting.did_bat]
    bowl = career.bowling[career.bowling.match_id.isin(recent_ids) & (career.bowling.team == opponent)]
    fb = bat.groupby("player").agg(innings=("runs", "size"), runs=("runs", "sum"), outs=("out", "sum"),
                                   balls=("balls", "sum"), best=("runs", "max")).reset_index()
    fb["average"] = np.where(fb.outs > 0, fb.runs / fb.outs.replace(0, np.nan), np.nan)
    fb["strike_rate"] = np.where(fb.balls > 0, fb.runs / fb.balls.replace(0, np.nan) * 100, np.nan)
    fw = bowl.groupby("player").agg(innings=("balls", "size"), wickets=("wickets", "sum"), runs=("runs", "sum"),
                                    balls=("balls", "sum")).reset_index()
    fw["economy"] = np.where(fw.balls > 0, fw.runs / fw.balls.replace(0, np.nan) * 6, np.nan)
    fw["average"] = np.where(fw.wickets > 0, fw.runs / fw.wickets.replace(0, np.nan), np.nan)
    col = A.collapses(career, tm.match_id, opponent)
    inns_count = int((begun_in(career).match_id.isin(tm.match_id) & (begun_in(career).team == opponent)).sum())
    return dict(matches=tm, recent=tm.tail(recent), kind=kind,
                batters=fb.sort_values("runs", ascending=False, kind="stable").reset_index(drop=True),
                bowlers=fw[fw.balls > 0].sort_values(["wickets", "economy"], ascending=[False, True]).reset_index(drop=True),
                collapses=len(col), innings=inns_count)


# --------------------------------------------------------------------------- #
# 37 · honours board
# --------------------------------------------------------------------------- #


def honours(career) -> pd.DataFrame:
    """Every finished competition-season: champions, runners-up, top run-scorer,
    top wicket-taker, Player of the Match in the final.  Champions come from
    the final; a competition without knockouts (a league, or a bilateral series)
    has its table leader or series winner.  Worked out once per career (several
    pages ask for it); a copy is returned so nobody can change the stored one."""
    from .keep import on_disk   # kept on disk too, across updates that don't change how it's worked out
    return on_disk(career, ("honours",), lambda: _honours(career), ("ccstats.extras",)).copy()


def _event_tops(career, ids=None) -> dict:
    """{(section, competition, season): ("top scorer (runs)", "top wicket-taker (wickets)")} for every competition
    season, in one pass: the batting and bowling tables' leaders (player_tables), most runs, then most wickets and the
    best average; everybody level is named (stats.on_top); the wicket-taker only when someone took a wicket."""
    m = career.matches[["match_id", "section", "competition", "season"]]
    if ids is not None:      # (only these matches: one competition season's)
        m = m[m.match_id.isin(set(ids))]
    key = ["section", "competition", "season"]
    bat = career.batting[["match_id", "player", "did_bat", "runs"]].merge(m, on="match_id")
    runs = bat[bat.did_bat].groupby(key + ["player"]).runs.sum().to_dict()
    best: dict = {}
    for k in bat.groupby(key + ["player"]).size().index:       # everyone who appeared, in name order
        r = int(runs.get(k, 0))
        g = k[:3]
        if g not in best or r > best[g][1]:
            best[g] = ([k[3]], r)
        elif r == best[g][1]:
            best[g][0].append(k[3])
    bowl = career.bowling.loc[career.bowling.balls > 0, ["match_id", "player", "wickets", "runs"]].merge(m, on="match_id")
    w = bowl.groupby(key + ["player"])[["wickets", "runs"]].sum()
    top_w: dict = {}
    for k, wk, rn in zip(w.index, w.wickets, w.runs):
        wk = int(wk)
        avg = rn / wk if wk > 0 else float("nan")
        g = k[:3]
        if g not in top_w:
            top_w[g] = ([k[3]], wk, avg)
            continue
        _, bw, ba = top_w[g]
        if wk > bw or (wk == bw and not np.isnan(avg) and (np.isnan(ba) or avg < ba)):
            top_w[g] = ([k[3]], wk, avg)
        elif wk == bw and wk and avg == ba:
            top_w[g][0].append(k[3])
    out = {}
    for g in set(best) | set(top_w):
        tb, tw = best.get(g), top_w.get(g)
        out[g] = (f"{on_top(tb[0])} ({tb[1]:,})" if tb else "", f"{on_top(tw[0])} ({tw[1]})" if tw and tw[1] > 0 else "")
    return out


def _honours(career) -> pd.DataFrame:
    from .keep import by_matches, spread
    from .tables import BILATERAL
    m = career.matches
    # one row per competition as it's run (the ODI World Cup, not the whole ODIs section)
    has_knockouts = set(m[m.knockout].event)  # competitions decided by a final
    latest = m.groupby("event").season.max()
    groups = [(k, g) for k, g in m.groupby(["event", "season"]) if g.competition.iloc[0] not in BILATERAL]
    # (bilateral series aren't a competition with a champion: see Competitions → Series)
    got: dict = {}
    from .tables import long_over
    for i in spread(range(len(groups))):     # (each core from its own starting point; put back in order below)
        (event, season), g = groups[i]
        # each competition season's row from its own matches (and those its top scorer is counted over), kept under
        # their exact contents (keep.by_matches): a new match elsewhere leaves it as it is
        sec, comp = g.section.iloc[0], g.competition.iloc[0]
        scope = m.match_id[(m.section == sec) & (m.competition == comp) & (m.season == season)]
        ids = pd.concat([g.match_id, scope]).drop_duplicates()
        row = by_matches(career, "honour", ids,
                         lambda g=g, event=event, season=season, scope=scope, past=season != latest[event] or long_over(career, g): _honour_row(
                             career, g, event, season, past, event in has_knockouts, scope),
                         ("ccstats.extras",), extra=(event, season, season != latest[event] or long_over(career, g), event in has_knockouts))
        got[i] = row
    rows = [dict(got[i]) for i in range(len(groups)) if got[i] is not None]
    return pd.DataFrame(rows, columns=["section", "season", "champions", "champion_teams", "runners_up", "how", "top_runs",
                                       "top_wickets", "final_potm", "date", "hosts"]) \
        .sort_values(["date"], ascending=False, kind="stable").reset_index(drop=True)


def _honour_row(career, g, event, season, past: bool, knockouts: bool, scope) -> dict | None:
    """One competition season's honours (None when it has no champion yet), from its matches `g` and `scope`, the
    section, competition and season its top scorer and wicket-taker are counted over. `past`: a later season exists, or the career has long gone on
    (tables.long_over)."""
    from .tables import games_each, league_finished, league_tables
    ids = g.match_id
    champ = runner = potm = ""
    how = ""
    teams: list[str] = []
    final = g[g.stage == "Final"].sort_values("date", kind="stable")
    if len(final) == 1:
        f = final.iloc[0]
        champ = f.winner or f.tiebreak_winner
        runner = (f.away if champ == f.home else f.home) if champ else ""
        potm, how = f.player_of_match, "won the final"
        if not champ and f.format == "Test" and f.result_type in ("draw", "tie"):
            # a drawn or tied World Test Championship Final: the two sides share the title
            teams, champ, how = [f.home, f.away], f"{f.home} and {f.away}", "final drawn: title shared"
    elif len(final) > 1 or knockouts:
        return None  # two finals (files from different saves), or the final isn't played yet
    else:  # a league with no final (e.g. the County Championship): the table decides
        tables = league_tables(career, ids)
        if len(tables) == 1 and len(tables[0][1]) > 1:
            t = tables[0][1]
            every = league_finished(g)
            done = past or every
            champ, runner = t.team.iloc[0], t.team.iloc[1]
            # (some of its games not on the cards: that's all the cards can say)
            how = ("top of the table" if every or games_each(g) is None else "top of the table on your scorecards") if done else "leading so far (season in progress)"
    if not champ:
        return None
    # the event's own matches only: a World Cup's top scorer, not the whole year's ODIs
    top_runs, top_wickets = _event_tops(career, scope).get((g.section.iloc[0], g.competition.iloc[0], season), ("", ""))
    hosted = g.hosted_in[g.hosted_in != ""] if "hosted_in" in g else g.iloc[0:0]   # (ccstats/hosts.py)
    return dict(section=event, season=season, champions=champ, champion_teams=teams or [champ], runners_up=runner,
                how=how, top_runs=top_runs, top_wickets=top_wickets, final_potm=potm, date=g.date.max(),
                hosts=str(hosted.iloc[0]) if len(hosted) else "")


def trophy_cabinet(career, team: str) -> pd.DataFrame:
    h = honours(career)
    mine = h.champion_teams.map(lambda t: team in t)  # a shared title counts for both sides
    return h[mine & ~h.how.str.contains("so far")][["section", "season", "how", "runners_up"]]


# --------------------------------------------------------------------------- #
# 23 · headlines
# --------------------------------------------------------------------------- #


def _short_label(r) -> str:
    """'Indian Premier League, 25 Apr' for a headline's match."""
    from .competitions import shown_name
    return f"{shown_name(r.section, r.event)}, {r.date.day} {r.date:%b}"


def headlines(career, n_matches: int = 10, limit: int = 8, max_records: int = 3, team: str = "") -> list[str]:
    """Short news lines about the most recently played matches, newest first.

    "Most recent" is the order you played them in (when the game saved each file),
    not the match date: the game saves some scorecards dated months ahead.  Every
    line names its match; new records are mixed in with their match and capped at
    `max_records`, so one record-breaking game can't push everything else out.
    With `team`: that team's most recent games only."""
    from . import partnerships as P
    from .records import new_record_lines, played_order
    order = played_order(career)
    if team:  # only this team's games
        order = order[(order.home == team) | (order.away == team)]
    recent = order.tail(n_matches)
    by_date = career.matches.sort_values(["date", "match_id"])
    rec_lines = new_record_lines(career, list(recent.source), min_matches=2)
    recs_by_src: dict[str, list[str]] = {}
    for src, msg in rec_lines:
        section, rest = msg.removeprefix("New record in ").split("! ", 1)
        recs_by_src.setdefault(src, []).append(f"🏅 New {as_word(section)} record · {rest}")
    out: list[str] = []
    n_recs = 0
    for r in recent[::-1].itertuples():
        tag = f" ({_short_label(r)})"
        stage = f" in the {r.stage.lower()}" if r.knockout and r.stage else ""
        lines = []
        for line in recs_by_src.get(r.source, []):
            if n_recs < max_records:
                lines.append(line + tag)
                n_recs += 1
        bat = of_match(career, "batting", r.match_id, did_bat=True)
        bowl = of_match(career, "bowling", r.match_id)
        season_ids = by_date[(by_date.section == r.section) & (by_date.season == r.season) & (by_date.date <= r.date)].match_id
        for b in bat[bat.runs >= 100].itertuples():
            n = int(((career.batting.match_id.isin(season_ids)) & (career.batting.player == b.player)
                     & (career.batting.runs >= 100)).sum())
            line = f"💯 {b.player} hits {b.runs}{'' if b.out else '*'} for {b.team} v {b.opposition}{stage}"
            if n > 1:
                line += f" — {n}{P.suffix(n)} hundred in {r.section} in {r.season}"
            lines.append(line)
        from .stats import KIND, bars_for
        kind_r = KIND.get(r.format, "t20")
        for w in bowl[bowl.wickets >= bars_for(kind_r)["headline_haul"]].itertuples():  # 4-fors make news in a T20
            lines.append(f"🎯 {w.player} takes {w.wickets}/{w.runs} for {w.team} v {w.opposition}{stage}")
        if kind_r == "multi":  # ten in the match
            tm_ = bowl.groupby(["player", "team", "opposition"])[["wickets", "runs"]].sum().reset_index()
            for w in tm_[tm_.wickets >= 10].itertuples():
                lines.append(f"🔟 {w.player} takes {w.wickets}/{w.runs} in the match for {w.team} v {w.opposition}{stage}")
        for s_ in P.stands(career, [r.match_id]).query("runs >= 100").itertuples():
            said = f"{s_.batter1} & {s_.batter2}" if s_.known else s_.team
            score = f"{s_.runs}{'*' if s_.unbroken else ''}"
            if any(("stand" in ln or "partnerships" in ln) and said in ln and f" {score} " in ln for ln in lines):
                continue  # already a record line for this stand
            who = f"{s_.batter1} and {s_.batter2} put on" if s_.known else f"{s_.team} put on"
            lines.append(f"🤝 {who} {s_.runs}{'*' if s_.unbroken else ''} for the {s_.wicket}{P.suffix(s_.wicket)} "
                         f"wicket for {s_.team} v {s_.opposition}{stage}")
        finals = career.matches[(career.matches.event == r.event) & (career.matches.season == r.season)
                                & (career.matches.stage == "Final")]
        if r.knockout and r.stage == "Final" and (r.winner or r.tiebreak_winner) and len(finals) == 1:
            lines.append(f"🏆 {r.winner or r.tiebreak_winner} win the {r.event} {r.season}")
        for c in A.collapses(career, [r.match_id], r.home).itertuples():
            lines.append(f"📉 {r.home} collapse from {c.from_score} to {c.to_score} v {r.away}")
        for c in A.collapses(career, [r.match_id], r.away).itertuples():
            lines.append(f"📉 {r.away} collapse from {c.from_score} to {c.to_score} v {r.home}")
        out += [ln if ln.endswith(tag) else ln + tag for ln in lines]
        if len(out) >= limit:
            break
    return out[:limit]

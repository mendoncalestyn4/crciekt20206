"""The style guide's numbers: every piece of the chart kit drawn from your own career, for your team's latest section
and season (or, with no team picked, the team with the most matches).

Every number comes from the engine (the same functions the old site uses); this module only picks and arranges
them. Each piece is worked out on its own: one that can't be (too few matches, say) comes back as None with a short
reason in `missing`, and the rest of the page is still drawn."""

from __future__ import annotations

import copy

import math

import numpy as np
import pandas as pd

from ccstats.absent import NotYet
from ccstats import seasonal as SN
from ccstats import tables as TB
from ccstats import matchstory as MS
from ccstats import myteam as MT
from ccstats import partnerships as PT
from ccstats import whobatted as WB
from ccstats import teamplay as TP
from ccstats.colours import nation_of
from ccstats.rankings import player_ratings, team_elo
from ccstats.records import by_played
from ccstats.stats import KIND, Scope, player_tables
from ccstats.winprob import match_report
from ccstats.stats import FORMAT_WORD, as_word, better_way, counted, poss, series_winner, win_pct
from ccstats.bygroup import of_match

# what every page says on a career with no matches yet (the old site's words, ui/state.py)
NO_MATCHES = ("No matches in this career yet. Play a match in Cricket Captain (with Autosave scorecards on in Options) "
              "and this page fills in within about 20 seconds.")


def sent(f: float) -> float:
    """A number for a page with two decimals, or as many as it takes for the page's own rounding to come out as the server's:
    43.2534 cut to 43.25 would be drawn as 43.2 beside a sentence that says 43.3."""
    r = round(f, 2)
    if r != f and round(abs(r) * 100) % 10 in (0, 5):       # (only a last 5, or a whole half, can be rounded the other way again)
        k = 3
        while k < 12 and (round(r, 2) != round(f, 2) or round(r, 1) != round(f, 1) or round(r) != round(f)):
            r, k = round(f, k), k + 1
    return r


def clean(v):
    """A value the browser can read: plain numbers (no NaN), dates as YYYY-MM-DD, lists and dicts all the way down."""
    kind = type(v)
    if kind is str or kind is int or kind is bool or v is None:       # (as most of them are already: 24 December)
        return v
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        f = float(v)
        if not math.isfinite(f):
            return None
        return int(f) if f.is_integer() else sent(f)
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    return v


def rows(df: pd.DataFrame, cols) -> list[dict]:
    cols = [c for c in cols if c in df.columns]
    names = [str(c) for c in cols]
    return [{k: clean(x) for k, x in zip(names, r)} for r in zip(*(df[c].tolist() for c in cols))]


def overs(balls) -> str:
    return MS.overs_text(int(balls))


def pick_team(career, mine: list[str]) -> str | None:
    """Your first team with a match in the career, else the team with the most matches."""
    m = career.matches
    played = set(m.home) | set(m.away)
    for t in mine:
        if t in played:
            return t
    if m.empty:
        return None
    return pd.concat([m.home, m.away]).value_counts().index[0]


def score_of(career, match_id: str, team: str) -> str:
    """'245/6' or '180' (all out) or '310/4d & 120', for one side of a match."""
    inn = of_match(career, "innings", match_id, team=team).sort_values("innings_no", kind="stable")
    return " & ".join(f"{int(i.runs):,}" + ("" if i.all_out else f"/{int(i.wickets)}") + ("d" if i.declared else "")
                      for i in inn.itertuples())


def _innings(g: list | None, team: str) -> list[dict]:
    """One side's innings of a match, in order: runs, wickets, all out, declared (`g`: the match's innings rows)."""
    return [dict(runs=int(i.runs), wkts=int(i.wickets), all_out=bool(i.all_out), declared=bool(i.declared))
            for i in g or [] if i.team == team]


def _score(g: list | None, team: str) -> str:
    """score_of from a match's innings rows already in hand."""
    return " & ".join(f"{int(i.runs):,}" + ("" if i.all_out else f"/{int(i.wickets)}") + ("d" if i.declared else "")
                      for i in g or [] if i.team == team)


def results(career, team: str, ids=None) -> list[dict]:
    """The team's matches, newest first: score both sides, the result from the team's side, the headline; and for the
    charts, the margin, every innings of both sides, who batted first, where it was played (home, away or neutral,
    and the host) and the player of the match. Worked out once for each team of a career and kept with it (the
    headlines take a while over a few hundred matches); `ids` picks some of them."""
    stamp = (id(career.matches), len(career.matches))
    kept = getattr(career, "_sg_results", None)
    if kept is None or kept.get("_stamp") != stamp:   # one list per team, so going back and forth costs nothing
        kept = {"_stamp": stamp}
        try:
            career._sg_results = kept
        except AttributeError:
            pass
    if team not in kept:
        if ids is not None:   # only some matches wanted (a series): work out just those, and keep nothing partial
            return _results(career, team, set(ids))
        kept[team] = _results(career, team)
    rows = kept[team]
    if ids is None:
        return list(rows)
    wanted = set(ids)
    return [r for r in rows if r["id"] in wanted]


def _results(career, team: str, only: set | None = None) -> list[dict]:
    m = career.matches
    g = m[(m.home == team) | (m.away == team)]
    if only is not None:
        g = g[g.match_id.isin(only)]
    # each match's line kept by the match's exact contents (keep.match_prints): a new match makes only its own line
    from ccstats import keep as KEEP
    prints = KEEP.match_prints(career)
    g = g.sort_values(["date", "match_id"])
    keys = [(prints.get(mid), mid, team) for mid in g.match_id]
    have = {k: _LINES.get(k) for k in keys if k[0] is not None}
    todo = {k[1] for k in keys if have.get(k) is None}
    inns = {k: list(x.itertuples()) for k, x in career.innings[career.innings.match_id.isin(todo)]
            .sort_values("innings_no", kind="stable").groupby("match_id")}
    out = []
    for key, r in zip(keys, g.itertuples()):
        if r.match_id not in todo:
            out.append(copy.deepcopy(have[key]))     # (a copy: whoever takes it may change it)
            continue
        opp = r.away if r.home == team else r.home
        outcome = ("W" if r.winner == team else "L" if r.winner == opp else
                   "NR" if r.result_type == "no result" else "T" if r.result_type == "tie" else "D")
        who = series_winner(r.winner, r.result_type, r.tiebreak_winner)
        inn = inns.get(r.match_id)
        first = inn[0].team if inn else (r.batted_first or "")
        pom = r.player_of_match or ""
        # `counts`: how the match counts in its series' score (a tie won in the super over is a win there, a tie in the records)
        out.append(dict(id=r.match_id, date=clean(r.date), section=r.section, event=r.event, opp=opp, outcome=outcome,
                        counts="W" if who == team else "L" if who else "", result=r.result, us=_score(inn, team), them=_score(inn, opp),
                        no=clean(r.series_match_no), of=clean(r.series_length), series=r.series_id,
                        headline=MS.pom_headline(career, r.match_id), did=MS.pom_did(career, r.match_id),
                        margin_runs=clean(r.margin_runs), margin_wickets=clean(r.margin_wickets),
                        innings_win=bool(r.innings_win), rain=bool(r.rain), batted_first=first == team,
                        venue="neutral" if r.neutral else ("home" if r.home == team else "away"),
                        host="" if r.neutral else r.home, ours=_innings(inn, team), theirs=_innings(inn, opp),
                        pom=pom, pom_team=MS.team_of(career, r.match_id, pom) if pom else ""))
        if key[0] is not None:
            if len(_LINES) > 200000:
                _LINES.clear()
            _LINES[key] = copy.deepcopy(out[-1])
    return out[::-1]


_LINES: dict = {}       # (a match's contents, the match, the team) -> its line in the team's results


def scorecard(career, match_id: str) -> dict:
    """The whole scorecard, one card per innings, with the player of the match's figures, story and partnerships."""
    r = career.matches.set_index("match_id").loc[match_id]
    inn = of_match(career, "innings", match_id).sort_values("innings_no", kind="stable")
    cards = []
    for i in inn.itertuples():
        bt = of_match(career, "batting", match_id, innings_no=i.innings_no)
        bw = of_match(career, "bowling", match_id, innings_no=i.innings_no)
        fw = of_match(career, "fow", match_id, innings_no=i.innings_no)
        cards.append(dict(innings_no=int(i.innings_no), team=i.team, runs=int(i.runs), wickets=int(i.wickets),
                          balls=int(i.balls), overs=overs(i.balls), all_out=bool(i.all_out), declared=bool(i.declared),
                          extras=int(i.extras),
                          bat=rows(bt.sort_values("position", kind="stable"), ["player", "position", "did_bat", "how_out", "dismissal",
                                                                "runs", "balls", "fours", "sixes", "out"]),
                          bowl=rows(bw, ["player", "balls", "maidens", "runs", "wickets", "dots"]),
                          fow=rows(fw.sort_values("wicket", kind="stable"), ["wicket", "score"])))
    st = PT.stands(career, [match_id])
    pom = None
    if r.player_of_match:
        f = MS.figures(career, match_id, r.player_of_match)
        pom = dict(player=r.player_of_match, team=MS.team_of(career, match_id, r.player_of_match), bat=f["bat"],
                   bowl=f["bowl"], headline=MS.pom_headline(career, match_id), report=match_report(career, match_id))
    return clean(dict(id=match_id, date=r.date, section=r.section, event=r.event, home=r.home, away=r.away,
                      result=r.result, no=r.series_match_no, of=r.series_length, cards=cards, pom=pom,
                      stands=[dict(a, **b) for a, b in zip(
                          rows(st, ["innings_no", "team", "wicket", "runs", "start", "end", "unbroken", "batter1", "batter2"]),
                          WB.name_stands(career, st))]))


def leaders(career, ids) -> dict:
    """Leaderboards for these matches: most runs and wickets, and the qualified bests."""
    bat, bowl, _, _ = player_tables(career, Scope(), by_team=True) if ids is None else \
        player_tables(career, _scope_of(career, ids), by_team=True)
    b_cols = ["player", "team", "innings", "runs", "balls", "average", "strike_rate", "sixes", "fours", "high_score_text"]
    w_cols = ["player", "team", "innings", "balls", "wickets", "runs", "economy", "average", "best"]
    return dict(
        runs=rows(bat.sort_values(["runs", "balls"], ascending=[False, True]).head(10), b_cols),
        wickets=rows(bowl.sort_values(["wickets", "runs"], ascending=[False, True]).head(10), w_cols),
        sixes=rows(bat[bat.sixes > 0].sort_values(["sixes", "runs"], ascending=False).head(6), b_cols),
        average=rows(bat[bat.innings >= 4].sort_values("average", ascending=False, kind="stable").head(6), b_cols),
        strike_rate=rows(bat[bat.balls >= 60].sort_values("strike_rate", ascending=False, kind="stable").head(6), b_cols),
        economy=rows(bowl[bowl.balls >= 60].sort_values("economy", kind="stable").head(6), w_cols))


def _scope_of(career, ids) -> Scope:
    m = career.matches[career.matches.match_id.isin(ids)]
    return Scope(sections=sorted(m.section.unique()), seasons=sorted(m.season.unique()))


def star(career, team: str, section: str, season: str) -> dict:
    """The team's top run-scorer in the section this season: every innings, how they compare with the section's
    batters (percentiles), where the runs come from, how they get out, every format, their rating."""
    ids = career.matches[(career.matches.section == section) & (career.matches.season == season)].match_id
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat & (career.batting.team == team)]
    if b.empty:
        raise NotYet("Nobody has batted for the team this season yet.")
    p = b.groupby("player").runs.sum().sort_values(ascending=False, kind="stable").index[0]
    m = career.matches.set_index("match_id")
    mine = b[b.player == p].assign(date=lambda x: x.match_id.map(m.date)).sort_values(["date", "match_id", "innings_no"])
    opp = [m.away[x] if m.home[x] == team else m.home[x] for x in mine.match_id]
    innings = [dict(date=clean(d), opp=o, runs=int(r), balls=int(bl), out=bool(ou))
               for d, o, r, bl, ou in zip(mine.date, opp, mine.runs, mine.balls, mine.out)]
    bat, _, _, _ = player_tables(career, Scope(sections=[section], seasons=[season]))
    pool, among = bat[bat.innings >= 3], f"{as_word(section)} batters in {season}"
    if len(pool) < 8 or not (pool.player == p).any():   # too few this season to compare with: every season here
        bat, _, _, _ = player_tables(career, Scope(sections=[section]))
        pool, among = bat[bat.innings >= 3], f"{as_word(section)} batters, every season"
    stats = {"Runs": "runs", "Average": "average", "Strike rate": "strike_rate", "Boundary runs %": "boundary_pct",
             "Runs added": "runs_above_average"}
    me = pool[pool.player == p]
    pct = {k: round(float((pool[v] <= me[v].iloc[0]).mean() * 100)) for k, v in stats.items()
           if v in pool and len(me) and pd.notna(me[v].iloc[0])}
    fours, sixes, runs = int(mine.fours.sum()), int(mine.sixes.sum()), int(mine.runs.sum())
    formats = []
    for sec in MT.sections_of(career, team):
        t, _, _, _ = player_tables(career, Scope(sections=[sec]))
        r = t[t.player == p]
        if len(r):
            x = r.iloc[0]
            formats.append(dict(section=sec, **rows(r, ["innings", "runs", "average", "strike_rate", "high_score_text",
                                                        "fours", "sixes", "hundreds", "fifties"])[0],
                                parts=dict(runs=int(x.runs), outs=int(x.outs), bf=int(x.balls), inns=int(x.innings))))
    rating = None
    rt = player_ratings(career, section)
    rt = rt[rt.team == team].dropna(subset=["batting"]).sort_values("batting", ascending=False, kind="stable").reset_index(drop=True)
    if (rt.player == p).any():
        i = int(rt.index[rt.player == p][0])
        rating = dict(value=clean(rt.batting[i]), rank=i + 1)
    return dict(player=p, team=team, section=section, season=season, innings=innings, percentiles=pct,
                pool=int(len(pool)), among=among, runs=runs, fours=fours, sixes=sixes, from4=fours * 4, from6=sixes * 6,
                running=runs - fours * 4 - sixes * 6, outs=int(mine.out.sum()),
                how_out={str(k): int(v) for k, v in mine[mine.out].how_out.value_counts().items()},
                formats=formats, rating=rating)


def elo(career, section: str) -> dict:
    """Every team's rating (Elo) now, and after each match day: for the rating lines and the rank race."""
    table, hist = team_elo(career, section)
    if table.empty:
        raise NotYet("No matches with a result in this section yet.")
    teams = list(table.team)
    rating = {t: 1500.0 for t in teams}
    snaps = []
    hist = hist.sort_values(["date", "match_id"])
    for d, g in hist.groupby("date", sort=True):
        for r in g.itertuples():
            rating[r.team] = r.after
        order = sorted(teams, key=lambda t: -rating[t])
        snaps.append(dict(date=clean(d), elo={t: round(rating[t], 1) for t in teams},
                          rank={t: order.index(t) + 1 for t in teams}))
    return dict(table=rows(table.reset_index(names="rank"), ["rank", "team", "elo", "played", "peak"]), teams=teams,
                snaps=snaps)


def series(career, team: str) -> dict:
    """The team's latest bilateral series: its story, every match, the most runs and wickets."""
    m = career.matches
    g = m[((m.home == team) | (m.away == team)) & (m.series_id != "")].sort_values(["date", "match_id"])
    if g.empty:
        raise NotYet("The team hasn't played a series yet.")
    return series_of(career, g.series_id.iloc[-1], team)


def series_of(career, sid: str, team: str) -> dict:
    """One bilateral series from `team`'s side: its story, every match in played order with the series score after
    each (the ladder), whether the last match was a decider, and the most runs and wickets in it."""
    m = career.matches
    ids = list(m[m.series_id == sid].match_id)
    story = MS.series_story(career, ids, team)
    sb, sw = TB.series_leaders(career, ids)
    played = in_played_order(career, results(career, team, ids))
    won = lost = 0
    progress = []
    for r in played:   # the series score after each match (a super-over win counts in a series)
        won, lost = won + (r["counts"] == "W"), lost + (r["counts"] == "L")
        progress.append(dict(won=won, lost=lost))
    last = played[-1]
    before = progress[-2] if len(progress) > 1 else None
    decider = bool(before and before["won"] == before["lost"] and last["of"] and last["no"] == last["of"])
    opp = story["opponent"]
    best = _series_best(team, opp, progress, bool(story["complete"]))
    return dict(id=sid, section=m[m.series_id == sid].section.iloc[0], team=team, opp=opp, story=story,
                matches=played, progress=progress, decider=decider, stars=[star_of(career, r) for r in played],
                # the TV graphic's own three lines (22 December: 10E, on My team)
                tv=lines("The graphic TV shows when a series ends: the score, every match with the player of the match, and "
                         "the series' leading players.", best[0],
                         "Shows who won it and how, who starred in each match, and who led the runs and the wickets.", best[1]),
                shows=_series_shows(team, opp, played, progress, decider, bool(story["complete"])),
                for_="How the series swung: the score after every match, so you can see when it was won or lost and "
                     "whether it went to a decider.",
                lines=lines(f"Every match of the series in order, with the series score after it, from {poss(team)} side.", best[0],
                            "How the series swung: the score after every match, so you can see when it was won or lost and "
                            "whether it went to a decider.", best[1]),
                most_runs=rows(sb, ["player", "team", "runs", "balls", "inns", "outs", "hs"]),
                most_wickets=rows(sw, ["player", "team", "wickets", "runs", "balls", "economy"]))


def star_of(career, r: dict) -> dict | None:
    """The player of a match and what they did, short: "63 (37)", "2 for 21", a Test's two innings "56 & 143 · 5 for 61"
    (a small score or a single wicket is left out beside the other)."""
    if not r["pom"]:
        return None
    f = MS.figures(career, r["id"], r["pom"])
    bat, bowl, said = f["bat"], f["bowl"], []
    if bat and (bat["runs"] >= 20 or not bowl or not bowl["wickets"]):
        said.append(bat["text"] + (f" ({bat['balls']})" if bat["innings"] == 1 and bat["balls"] else ""))
    if bowl and (bowl["wickets"] >= 2 or not said):
        said.append(f"{bowl['wickets']} for {bowl['runs']}")
    return dict(player=r["pom"], team=r["pom_team"], text=" · ".join(said))


def _series_best(team: str, opp: str, progress: list[dict], done: bool) -> tuple[str, str]:
    """(who's best, its label) for a series: the winner, or who leads, with the score."""
    w, lo = progress[-1]["won"], progress[-1]["lost"]
    if w == lo:
        return f"level, {w}–{lo}", "Series"
    who, a, b = (team, w, lo) if w > lo else (opp, lo, w)
    return f"{who}, {a}–{b}", "Won by" if done else "Leading"


def _series_shows(team: str, opp: str, played: list[dict], progress: list[dict], decider: bool, done: bool) -> str:
    """"India won the series 3–1 against West Indies (1 drawn). The 5th match was the decider." from the ladder."""
    won, lost, n, of = progress[-1]["won"], progress[-1]["lost"], len(played), played[-1]["of"]
    other = [r for r in played if not r["counts"]]      # (nobody won these: said as what each was)
    if done:
        head = (f"{team} won the series {won}–{lost} against {opp}" if won > lost else
                f"{team} lost the series {won}–{lost} to {opp}" if won < lost else f"The series with {opp} was level, {won}–{lost}")
    else:   # under way: how far through, when the game says how many there are
        head = (f"{team} lead {opp} {won}–{lost}" if won > lost else f"{team} trail {opp} {won}–{lost}" if won < lost
                else f"{team} and {opp} are level, {won}–{lost}") + (f" after {n} of {of} matches" if of else f" after {n}")
    extra = f" ({said_rest(other)})" if other else ""
    out = head + extra + "."
    if decider:
        out += f" The last match, the {_ordinal(n)}, was the decider."
    else:   # when it was settled: the first match after which the other side could no longer catch up
        if done and of and won != lost:
            for i, p in enumerate(progress):
                lead, behind = max(p["won"], p["lost"]), min(p["won"], p["lost"])
                if lead > behind + (of - i - 1):
                    if i + 1 < n:
                        out += f" It was settled after the {_ordinal(i + 1)} match."
                    break
    return out


def lines(is_: str, best: str, for_: str, best_label: str | None = None, best_id: str | None = None) -> dict:
    """A chart's three lines (design/CHART_LINES.md), kept together under the chart's `lines` key; with nothing to name yet
    the second one says so (no line is ever blank: tests/test_frozen.py reads them all). A `best` that names one match
    carries its id (`best_id`), so it opens the match when clicked (every match named anywhere is clickable)."""
    return dict(is_=is_, best=best or "nothing to name yet", for_=for_, **({"best_label": best_label} if best_label else {}),
                **({"best_id": str(best_id)} if best_id else {}))


def listed(names) -> str:
    """"A", "A and B", "A, B and C"."""
    names = [str(n) for n in names]
    return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)


def _day(d) -> str:
    t = pd.Timestamp(d)
    return f"{t.day} {t:%b %Y}"


def with_team(player, team) -> str:
    """A player's name with their team in brackets, unless the name already carries it (a name split between two
    teams in one competition is shown as "A Sharma (Sunrisers Hyderabad)")."""
    player, team = str(player), str(team)
    return player if not team or f"({team})" in player else f"{player} ({team})"


def run_said(rs: list[dict], run: dict) -> str:
    """The longest winning run in words: "5 in a row, 4 Oct 2027 to 14 Oct 2027", "one win, 18 Oct 2027" (until 30 December "1 in a row, 18 Oct 2027 to 18 Oct 2027")."""
    n, first, last = run["end"] - run["start"] + 1, _day(rs[run["start"]]["date"]), _day(rs[run["end"]]["date"])
    return f"one win, {first}" if n == 1 else f"{n} in a row, {first} to {last}"


def best_line(rows, fmt=lambda v: f"{v:,.0f}", lower: bool = False, mine: str | None = None, minimum=None) -> str:
    """The "Who's best" line under a chart (your choice of 14 November): the top of all with its number; a chart where
    lower is better names the lowest; ties name up to three, then "and N others"; `minimum` (name, value -> bool) is
    the chart's own minimum to qualify; on a chart of your team against everyone (`mine`), then where your team is
    ("Australia, 1,412 · India 3rd, 1,288"). `rows`: (name, value) pairs; "" when there are none."""
    import math
    rs = [(str(k), float(v)) for k, v in rows if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if minimum is not None:
        rs = [r for r in rs if minimum(*r)]
    if not rs:
        return ""
    rs.sort(key=lambda r: (r[1] if lower else -r[1], r[0]))
    top = [r for r in rs if r[1] == rs[0][1]]
    names = [k for k, _ in top[:3]]
    who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    if len(top) > 3:
        who = ", ".join(names) + f" and {len(top) - 3} other{'s' if len(top) - 3 != 1 else ''}"
    out = f"{who}, {fmt(rs[0][1])}" + (" each" if len(top) > 1 else "")
    if mine and mine not in {k for k, _ in top}:
        place = next((i for i, (k, _) in enumerate(rs) if k == mine), None)
        if place is not None:
            # equal values share a place
            rank = 1 + sum(1 for _, v in rs if (v < rs[place][1] if lower else v > rs[place][1]))
            out += f" · {mine} {_ordinal(rank)}, {fmt(rs[place][1])}"
    return out


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def season_start(d) -> int:
    """The year a season starts in: April 2026 to March 2027 is the 2026 season (as on the old site's calendar)."""
    d = pd.Timestamp(d)
    return d.year if d.month >= 4 else d.year - 1


def in_played_order(career, rs: list[dict]) -> list[dict]:
    """Result rows in the order the matches were played (the game can save scorecards dated out of order)."""
    order = by_played(career, pd.DataFrame({"match_id": [r["id"] for r in rs]})).match_id
    by_id = {r["id"]: r for r in rs}
    return [by_id[i] for i in order]


def runs_of(outcomes: list[str]) -> list[dict]:
    """The same result in a row: [{o, start, end}], start and end the first and last match of each run."""
    out: list[dict] = []
    for i, o in enumerate(outcomes):
        if out and out[-1]["o"] == o:
            out[-1]["end"] = i
        else:
            out.append(dict(o=o, start=i, end=i))
    return out


def _record(rs: list[dict]) -> dict:
    o = [r["outcome"] for r in rs]
    return dict(played=len(o), won=o.count("W"), lost=o.count("L"), drawn=o.count("D"),
                other=len(o) - o.count("W") - o.count("L") - o.count("D"))


def said_rest(rs: list[dict]) -> str:
    """"1 drawn, 2 no result": the matches nobody won, each as what it was; "" when there are none."""
    n = lambda o: sum(r["outcome"] == o for r in rs)   # noqa: E731
    return ", ".join(f"{n(o)} {w}" for o, w in (("D", "drawn"), ("T", "tied"), ("NR", "no result")) if n(o))


def said_record(rs: list[dict]) -> str:
    """"3 won, 2 lost, 1 drawn": only what there is of the last kinds."""
    n = lambda o: sum(r["outcome"] == o for r in rs)   # noqa: E731
    return ", ".join([x for x in (f"{n('W')} won", f"{n('L')} lost", said_rest(rs)) if x])


def still_to_come(rs: list[dict]) -> int:
    """How many matches of a series are still to come after these (its latest ones, in played order): what the game
    printed on the last card ("2nd ODI (of 3)": 1); 0 when it doesn't say."""
    last = rs[-1] if rs else {}
    return max(0, int(last["of"]) - int(last["no"])) if last.get("of") and last.get("no") else 0


FORM_GAMES = 5   # the form line: the share of the last five matches won


def form(rs: list[dict], n: int = FORM_GAMES) -> dict:
    """The form line for matches in played order: after each match, the share of the last n won (wins and defeats
    only; None when none of them had a result), the first n-1 still building up; the best and worst full five, how
    it's going now against five matches before, and each series over its matches with its score."""
    pct: list[int | None] = []
    for i in range(len(rs)):
        last = [r["outcome"] for r in rs[max(0, i - n + 1): i + 1] if r["outcome"] in ("W", "L")]
        pct.append(round(last.count("W") / len(last) * 100) if last else None)
    full = [i for i in range(n - 1, len(rs)) if pct[i] is not None]
    best = max(full, key=lambda i: (pct[i], -i)) if full else None    # the first time it was this high
    worst = min(full, key=lambda i: (pct[i], i)) if full else None
    trend = None
    now = len(rs) - 1
    if now >= n - 1:   # now None: none of the last five had a result (five draws in Tests)
        prev = pct[now - n] if now - n >= n - 1 else None
        word = ("" if prev is None or pct[now] is None else
                "up" if pct[now] > prev else "down" if pct[now] < prev else "level")
        trend = dict(now=pct[now], prev=prev, word=word)
    groups: list[dict] = []
    for i, r in enumerate(rs):
        if not r["series"]:
            continue
        if groups and groups[-1]["series"] == r["series"] and groups[-1]["end"] == i - 1:
            groups[-1]["end"] = i
        else:
            groups.append(dict(series=r["series"], opp=r["opp"], start=i, end=i))
    for g in groups:
        here = rs[g["start"]: g["end"] + 1]
        o = [x.get("counts", x["outcome"]) for x in here]      # (the series' score: a super-over win counts)
        # (one still being played is led, not won: only the last one can be)
        g.update(won=o.count("W"), lost=o.count("L"), left=still_to_come(here) if g["end"] == len(rs) - 1 else 0)
    top = rs[best] if best is not None else None
    return dict(n=n, pct=pct, best=best, worst=worst, trend=trend, groups=groups,
                lines=lines(f"The share of the last {n} matches won, after each match in order.",
                            f"{pct[best]}% won, the {n} matches up to v {top['opp']}" + (f", {_day(top['date'])}" if top.get("date") else "")
                            if top else
                            f"Not yet: the line starts after {n} matches." if len(rs) < n else "No wins or defeats yet, only draws or no results.",
                            "Shows whether the side is on the way up or down right now, and when it was at its best.",
                            f"Best run of {n}", best_id=top.get("id") if top else None))


def calendar(career, team: str, only=None) -> dict:
    """The team's season, April to March (the season of its latest match): every match in played order, each month's
    record (the best month marked), the formats (longest game first, for the colour under each match) and the runs
    of results through the season. `only`: just these competitions of it.

    A series or a tournament belongs whole to the season most of it is played in, so the IPL starting on 29 March
    stays with the rest of its season: its March games are counted in April's tile and listed at its top (and any
    played after the end of March, in March's)."""
    rs = results(career, team)
    if not rs:
        raise NotYet("The team hasn't played yet.")
    year_of = SN.april_of(career)   # a tournament goes whole to its season
    latest = in_played_order(career, rs)[-1]
    y = int(year_of[latest["id"]])
    start, end = f"{y}-04-01", f"{y + 1}-03-31"
    rs = in_played_order(career, [r for r in rs if year_of[r["id"]] == y and (only is None or r["section"] in set(only))])
    months = []
    for k in range(12):
        yy, mm = (y, 4 + k) if k < 9 else (y + 1, k - 8)
        x = [r for r in rs if r["date"].startswith(f"{yy}-{mm:02d}")]
        extra = [r for r in rs if (k == 0 and r["date"] < start) or (k == 11 and r["date"] > end)]
        x = extra + x if k == 0 else x + extra
        names = list(dict.fromkeys(f"v {r['opp']}" if r["series"] else r["event"] for r in x))
        months.append(dict(year=yy, month=mm, **_record(x), names=names, extra=extra))
    busy = [i for i, mo in enumerate(months) if mo["played"]]
    good = [i for i in busy if months[i]["won"] > months[i]["lost"]]          # (a month they didn't win isn't their best one)
    best = max(good, key=lambda i: (months[i]["won"] - months[i]["lost"] + months[i]["played"] / 100, -i)) if good else None
    fm = career.matches.set_index("match_id").format
    count: dict[str, int] = {}
    kind: dict[str, str] = {}
    for r in rs:
        count[r["section"]] = count.get(r["section"], 0) + 1
        kind[r["section"]] = KIND.get(fm.get(r["id"], ""), "t20")
    order = {"multi": 0, "one": 1, "t20": 2}
    formats = [dict(section=s, kind=kind[s]) for s in sorted(count, key=lambda s: (order[kind[s]], -count[s], s))]
    runs = runs_of([r["outcome"] for r in rs])
    rec = _record(rs)
    longest = max((r for r in runs if r["o"] == "W"), key=lambda r: (r["end"] - r["start"], -r["start"]), default=None)
    month = months[best] if best is not None else None
    return dict(year=y, start=start, end=end, results=rs, months=months, best=best, formats=formats, streaks=runs,
                lines=lines(f"Every match of {poss(team)} season, April to March, month by month.",
                            f"{pd.Timestamp(month['year'], month['month'], 1):%B}: won {month['won']}, lost {month['lost']}"
                            if month else "none with more wins than defeats yet", "Shows when the season went well and when it didn't.", "Best month"),
                record_lines=lines(f"{poss(team)} results this season in {'every format' if only is None else listed(only)}, April to March.",
                                   f"won {rec['won']} of {rec['played']}" + (f" ({pc:.0f}%{' of those won, lost or drawn' if rec['other'] else ''})"
                                                                             if (pc := win_pct(rec["won"], rec["lost"], rec["drawn"])) == pc else ""),
                                   "The season at a glance.", "Record"),
                runs_lines=lines("Every match of the season in order, with the longest winning and losing runs marked.",
                                 run_said(rs, longest) if longest else "",
                                 "Shows streaks: how long the good and bad spells lasted.", "Longest winning run"))


BLOCKS = 16          # matches at home or away in a competition that are drawn one by one (18C); more than that as a bar
EACH = 60            # and at one host, in the list under it
PLACE_HOLD = 8       # matches at the side's own rate added before one place is called its best


def venues(rs: list[dict], team: str, order=()) -> dict:
    """The record at home, away and on neutral grounds, then host by host (the scorecards don't name the ground, so
    it goes by the home side: for a national side, the country). `rows`: competition by competition (`order`: theirs), home against
    away, with each match when there are few enough to draw one by one (the wins first)."""
    out = {k: _record([r for r in rs if r["venue"] == k]) for k in ("home", "away", "neutral")}
    secs = [s for s in order if any(r["section"] == s for r in rs)] or sorted({r["section"] for r in rs})
    cell = lambda s, k: [r for r in rs if r["section"] == s and r["venue"] == k]   # noqa: E731
    few = all(len(cell(s, k)) <= BLOCKS for s in secs for k in ("home", "away"))
    one = lambda x: [dict(id=r["id"], opp=r["opp"], outcome=r["outcome"], date=r["date"], result=r["result"])   # noqa: E731
                     for r in sorted(x, key=lambda r: ("WDTNRL".index(r["outcome"][0]), r["date"]))]
    out["rows"] = [dict(section=s, **{k: dict(_record(cell(s, k)), matches=one(cell(s, k)) if few and k != "neutral" else []) for k in ("home", "away", "neutral")}) for s in secs]
    hosts: dict[str, list[dict]] = {}
    for r in rs:
        hosts.setdefault("" if r["venue"] == "neutral" else r["host"], []).append(r)
    out["hosts"] = sorted(([dict(host=h, venue="neutral" if not h else "home" if h == team else "away",
                                 outcomes=[r["outcome"] for r in x], **_record(x)) for h, x in hosts.items()]),
                          key=lambda h: (-h["played"], h["venue"] != "home", h["host"]))
    out["nation"] = nation_of([team]) == team
    # the best place: by the wins and the defeats there with PLACE_HOLD more at the side's own rate added, so two wins from two don't beat 29 from 42
    won, decided = sum(h["won"] for h in out["hosts"]), sum(h["won"] + h["lost"] for h in out["hosts"])
    rate = won / decided if decided else .5
    settled = lambda h: (h["won"] + PLACE_HOLD * rate) / (h["won"] + h["lost"] + PLACE_HOLD)   # noqa: E731
    where = lambda h: "neutral grounds" if not h["host"] else h["host"] + (" (home)" if h["venue"] == "home" else "")  # noqa: E731
    known = [h for h in out["hosts"] if h["won"] + h["lost"]]
    top = max(known, key=lambda h: (settled(h), h["played"])) if known else None
    out["each"] = max((h["played"] for h in out["hosts"]), default=0) <= EACH
    # home against away: who does better where, of the matches won, lost or drawn
    count = lambda k: (out[k]["won"], out[k]["won"] + out[k]["lost"] + out[k]["drawn"])   # noqa: E731
    more = better_way([("at home", *count("home")), ("away", *count("away"))], "")
    out["lines"] = lines(f"{poss(team)} matches at home (left) and away (right)"
                         + (", a row for each competition" if len(secs) > 1 else "") + (": a block for each match, the wins nearest the middle, so the further the green reaches the better" if few else
                                                                                       ": the longer the bar the more matches, the wins nearest the middle")
                         + ".", more or "no match with a result at home or away yet", "Shows how much home helps, and in which format.", "Better")
    out["host_lines"] = lines(f"{poss(team)} results {'in each country' if out['nation'] else 'at each ground'}{', in order' if out['each'] else ': green won, grey drawn, red lost'}; the longer the bar, the more matches there.",
                              "no match with a winner yet" if top is None else "too few matches with a winner to say yet" if top["won"] + top["lost"] < 3 else "no win anywhere yet" if not won else f"{where(top)}, won {top['won']} of the {counted(top['won'] + top['lost'], 'match', 'matches')} with a winner",
                              "Shows where the side does well and where it struggles.", "Best place")
    return out


def strength(career, team: str, rs: list[dict]) -> list[dict]:
    """Every match with both sides' rating (Elo) just before it, in its section: gap = theirs minus ours."""
    out = []
    hist = {sec: team_elo(career, sec)[1].set_index(["match_id", "team"]).before for sec in {r["section"] for r in rs}}
    for r in rs:
        h = hist[r["section"]]
        me, them = h.get((r["id"], team)), h.get((r["id"], r["opp"]))
        if me is None or them is None:   # no result: not rated
            continue
        out.append(dict(id=r["id"], date=r["date"], section=r["section"], opp=r["opp"], outcome=r["outcome"],
                        me=round(me), them=round(them), gap=round(them) - round(me)))   # the gap of the two ratings shown
    return out


def gap_words(gap: int) -> str:
    """How the other side was rated against this one before a match: '40 above them', '12 below them', or 'level with
    them' (a gap of nought: both still on the starting rating)."""
    return "level with them" if not gap else f"{abs(gap)} {'above' if gap > 0 else 'below'} them"


def bat_first(career, team: str, ids) -> dict:
    """Batting first or chasing in these matches: the record each way; in a one-innings game also the score usually
    set, the lowest total defended, the highest lost with, the highest chased down and the lowest not chased (games
    shortened by rain left out of the totals)."""
    g = TP.games(career, ids)
    t = g[g.team == team]
    if t.empty:
        raise NotYet("No matches for the team here yet.")
    res = career.matches.set_index("match_id").result
    first, chase = t[t.batted_first], t[~t.batted_first]
    rec = lambda x: dict(played=len(x), won=int((x.outcome == "W").sum()), lost=int((x.outcome == "L").sum()), drawn=int((x.outcome == "D").sum()))  # noqa: E731
    out = dict(first=rec(first), chase=rec(chase), multi=TP.is_multi(t))
    if not out["multi"]:
        def pick(x, outcome, high):
            x = x[(x.outcome == outcome) & x.first_score.notna()]
            if x.empty:
                return None
            r = x.loc[x.first_score.idxmax() if high else x.first_score.idxmin()]
            return dict(score=int(r.first_score), opp=r.opponent, date=clean(r.date), result=res[r.match_id])
        set_ = first.first_score.dropna()
        out.update(avg_set=round(float(set_.mean())) if len(set_) else None,
                   lowest_defended=pick(first, "W", False), highest_lost=pick(first, "L", True),
                   highest_chased=pick(chase, "W", True), lowest_missed=pick(chase, "L", False))
    return out


def scores(rs: list[dict], team: str | None = None, where: str | None = None, rank: dict | None = None, boards: int = 0) -> dict:
    """Our score and theirs: the average first innings each way (one-innings games, rain left out), won and lost; with
    `team`, the chart's "What it shows" line too (`where`: how it starts, "In these 14 matches" unless given).
    Formats are never mixed: the averages (and the highest total) are given only when the matches are all one
    competition; across several (My team's season), each competition's averages are in the line instead. `boards`: the
    chart is the ground's scoreboard for that many of the latest matches (My team), not a line for each match."""
    one = [r for r in rs if r["ours"] and r["theirs"] and not r["rain"] and len(r["ours"]) == 1]
    # each competition in the agreed order (`rank`: ccstats.competitions.section_rank), else A to Z
    secs = sorted({r["section"] for r in rs}, key=lambda s: (rank or {}).get(s, (9, 0, 0, s)))
    avg = lambda k, x: round(sum(r[k][0]["runs"] for r in x) / len(x)) if x else None  # noqa: E731
    single = len(secs) <= 1
    out = dict(avg_made=avg("ours", one) if single else None, avg_conceded=avg("theirs", one) if single else None, **_record(rs))
    if team is not None and rs:
        parts = [f"{word} {k}" for word, k in (("won", out["won"]), ("lost", out["lost"]), ("drew", out["drawn"])) if k]          # (never "won 0 and lost 7")
        rec = " and ".join(parts) if len(parts) < 3 else ", ".join(parts)
        rec += (", " if parts else "had ") + f"{out['other']} tied or with no result" if out["other"] else ""
        these = "In this one match" if len(rs) == 1 else f"In these {len(rs)} matches"
        shows = f"{where or these} {team} {rec}."
        if single:
            if out["avg_made"] is not None:
                shows += (f" Leaving out games shortened by rain, they averaged {out['avg_made']:,} and the other side "
                          f"{out['avg_conceded']:,}.")
            best = max(((x["runs"], r) for r in rs for x in r["ours"]), key=lambda t: t[0], default=None)
            if best:
                shows += f" Their highest total: {best[0]:,} v {best[1]['opp']}."
        else:
            each = []
            for sec in secs:
                x = [r for r in one if r["section"] == sec]
                if x:
                    each.append(f"{sec}: {avg('ours', x):,} to {avg('theirs', x):,}")
            if each:
                shows += " Their average score to the other side's, each competition apart (rain left out): " + "; ".join(each) + "."
        out.update(shows=shows, for_="Whether the totals are winning ones: how far ahead or behind the other side's "
                                     "score each game finished, and where the gap was too much.")
        # the highest total, each competition on its own (a T20 total is never set against a Test one)
        tops = []
        for sec in secs:
            b = max(((x["runs"], r) for r in rs if r["section"] == sec for x in r["ours"]), key=lambda t: t[0], default=None)
            if b:
                tops.append(f"{b[0]:,} v {b[1]['opp']}" if single else f"{sec}: {b[0]:,} v {b[1]['opp']}")
        n = min(boards, len(rs))
        out["lines"] = lines((f"The latest {f'{n} matches' if n > 1 else 'match'} on the ground's scoreboard: both sides' scores, "
                              "the winner's line lit up.") if boards else
                             f"{poss(team)} total (gold) and the other side's (blue) in each match, joined green for a win and "
                             "red for a defeat.", "; ".join(tops), "Shows how the latest matches finished, and how far apart the "
                             "two sides were." if boards else out["for_"], "Highest total this season" if boards else "Highest total")
    return out


def match_winners(rs: list[dict], team: str) -> dict:
    """Who won the team's matches: its players of the match in its wins, most first, with each match."""
    by: dict[str, list[dict]] = {}
    for r in rs:
        if r["outcome"] == "W" and r["pom"] and r["pom_team"] == team:
            by.setdefault(r["pom"], []).append(dict(id=r["id"], date=r["date"], section=r["section"], opp=r["opp"],
                                                    headline=r["headline"], did=r["did"]))
    wins = sum(r["outcome"] == "W" for r in rs)
    players = [dict(player=p, matches=x) for p, x in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    others = wins - sum(len(x) for x in by.values())
    if players:
        top = [p for p in players if len(p["matches"]) == len(players[0]["matches"])]
        n = len(top[0]["matches"])
        who = top[0]["player"] if len(top) == 1 else " and ".join([", ".join(p["player"] for p in top[:-1]), top[-1]["player"]])
        shows = (f"{who} was player of the match in {poss(team)} only win." if wins == 1 else
                 f"{who} {'was' if len(top) == 1 else 'were each'} player of the match in {n} of {poss(team)} {wins} "
                 f"win{'' if wins == 1 else 's'} ({n / wins * 100:.0f}%); {len(players)} "
                 f"player{' has' if len(players) == 1 else 's have'} won at least one.")
        if others:
            shows += (f" {others} win{' was' if others == 1 else 's were'} without a player of the match from {team} "
                      f"(the award went to the other side, or wasn't given).")
    else:
        shows = f"{team} have no wins with a player of the match yet."
    dates = [x["date"] for p in players for x in p["matches"]]
    return dict(players=players, wins=wins, others=others, shows=shows, years=len({pd.Timestamp(d).year for d in dates}) > 1,
                for_="Who wins the games: one player carrying the side, or the wins shared around.",
                lines=lines(f"A cabinet with a place for each of {poss(team)} players of the match in a win, the most first: a cup is one win, with who it was against and what they did.",
                            best_line([(p["player"], len(p["matches"])) for p in players],
                                      fmt=lambda v: f"{v:.0f} win{'s' if v != 1 else ''}"),
                            "Who wins the games: one player carrying the side, or the wins shared around."))


def ratings(career, section: str) -> dict:
    pr = player_ratings(career, section)
    return dict(bat=rows(pr.dropna(subset=["batting"]).sort_values("batting", ascending=False, kind="stable").head(8),
                         ["player", "team", "batting", "batting_innings"]),
                bowl=rows(pr.dropna(subset=["bowling"]).sort_values("bowling", ascending=False, kind="stable").head(8),
                          ["player", "team", "bowling", "bowling_innings"]))


def build(career, mine: list[str]) -> dict:
    """Everything the style guide draws. Each piece on its own: one that can't be worked out is None, with why."""
    team = pick_team(career, mine)
    out: dict = dict(career=career.name, matches=int(len(career.matches)), team=team, mine=team in mine, missing={})
    if team is None:
        out["missing"]["everything"] = NO_MATCHES
        return out
    sections = MT.sections_of(career, team)
    section = sections[0]
    season = MT.latest_season(career, team, section)
    m = career.matches
    ids = m[(m.section == section) & (m.season == season)].match_id
    out.update(section=section, season=clean(season), format=FORMAT_WORD.get(section, section))

    def piece(name, fn):
        try:
            out[name] = clean(fn())
        except NotYet as e:       # not enough in the career for it yet: said in plain words
            out[name] = None
            out["missing"][name] = str(e)
        except Exception as e:  # noqa: BLE001 - one piece that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"

    piece("banner", lambda: [dict(section=b["section"], season=b["season"], elo=b["elo"], moved=b["moved"],
                                  rank=b["rank"], teams=b["teams"], record=dict(b["record"]))
                             for b in MT.banner(career, team)])
    piece("results", lambda: results(career, team)[:12])
    piece("this_season", lambda: in_played_order(career, results(career, team, ids)))   # this season here, oldest first
    piece("form", lambda: form(out["this_season"] or []))
    piece("scores", lambda: scores(out["this_season"] or []))
    piece("bat_first", lambda: bat_first(career, team, ids))
    piece("calendar", lambda: calendar(career, team))   # the whole season, every format: April to March
    season_rs = (out["calendar"] or {}).get("results", [])
    piece("venues", lambda: venues(season_rs, team))
    piece("strength", lambda: strength(career, team, season_rs))
    piece("winners", lambda: match_winners(season_rs, team))
    piece("leaders", lambda: leaders(career, ids))
    piece("star", lambda: star(career, team, section, season))
    piece("match", lambda: scorecard(career, results(career, team)[0]["id"]))
    long_ones = set(m.match_id[m.format.isin(["Test", "First-class"])])
    test = [r for r in results(career, team) if r["section"] in ("Tests", "First-class") or r["id"] in long_ones]
    piece("match_test", lambda: scorecard(career, test[0]["id"]) if test else None)
    piece("series", lambda: series(career, team))
    piece("elo", lambda: elo(career, section))
    piece("ratings", lambda: ratings(career, section))
    piece("squad", lambda: rows(MT.squad(career, team, section, season).head(14),
                                ["player", "games", "runs", "average", "strike_rate", "wickets", "economy", "last5",
                                 "form", "bowled", "parts"]))
    return out

"""Opponent preview: everything about one opponent, and about your meetings
with them.  Works on a set of match ids (a section, or all international
formats together)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import teamplay as TP
from .players import kind_of_ids
from .stats import KIND, begun, begun_in, on_usual, ordinal, series_score
from .bygroup import of_match
from .stats import on_day


def _score_text(career, mid: str, team: str) -> str:
    inn = begun(of_match(career, "innings", mid, team=team)).sort_values("innings_no", kind="stable")
    parts = [f"{r.runs:,}" if r.all_out else f"{r.runs:,}/{r.wickets}{'d' if r.declared else ''}" for r in inn.itertuples()]
    return " & ".join(parts) or "–"


def recent_xi(career, ids, team: str, games: int = 3) -> set[str]:
    """Everyone who played for `team` in their last `games` matches here and is still theirs."""
    tm = career.matches[career.matches.match_id.isin(ids) & ((career.matches.home == team) | (career.matches.away == team))]
    from .records import by_played
    last = by_played(career, tm.sort_values(["date", "match_id"])).match_id.tail(games)
    b = career.batting[career.batting.match_id.isin(last) & (career.batting.team == team)]
    from .stillplaying import gone
    return set(b.player) - gone(career, team, ids)           # (with another side since: not theirs any more)


# --------------------------------------------------------------------------- #
# 54 · meetings
# --------------------------------------------------------------------------- #


def meetings(career, ids, mine: str, opp: str) -> dict:
    """Your record against them: W/D/L, last 5, how the games were won, typical
    scores, key players on both sides and one card per game. (Two tabs of the preview ask for the same one: worked out once, 24 December. Read only.)"""
    from . import keep as KEEP
    return KEEP.on_career(career, ("meetings", KEEP.ids_key(ids), mine, opp), lambda: _meetings(career, ids, mine, opp))


def _meetings(career, ids, mine: str, opp: str) -> dict:
    m = career.matches[career.matches.match_id.isin(ids)]
    games = m[((m.home == mine) & (m.away == opp)) | ((m.home == opp) & (m.away == mine))].sort_values(["date", "match_id"])
    g = TP.games(career, games.match_id)
    me = g[g.team == mine]
    rec = TP.record(me)
    how = dict(bat_first_wins={mine: int(((me.outcome == "W") & me.batted_first).sum()),
                               opp: int(((me.outcome == "L") & me.batted_second).sum())},
               chasing_wins={mine: int(((me.outcome == "W") & me.batted_second).sum()),
                             opp: int(((me.outcome == "L") & me.batted_first).sum())})
    inn = begun_in(career)[begun_in(career).match_id.isin(games.match_id)]
    first = inn[inn.team_innings == 1]
    # (each format on its own: a Test's 340 and a T20's 160 made a "typical 292", 31 December)
    from .together import apart
    typical = []
    for sec, own in apart(career, games.match_id):
        a = first[first.match_id.isin(set(own))].groupby("team").runs.mean()
        typical.append((sec, a.get(mine, np.nan), a.get(opp, np.nan)))
    # key players in these games
    bat = career.batting[career.batting.match_id.isin(games.match_id) & career.batting.did_bat]
    bowl = career.bowling[career.bowling.match_id.isin(games.match_id)]
    key = {}
    for team in (mine, opp):
        b = bat[bat.team == team].groupby("player").agg(runs=("runs", "sum"), innings=("runs", "size"),
                                                         outs=("out", "sum"), best=("runs", "max")).reset_index()
        b["average"] = b.runs / b.outs.replace(0, np.nan)
        w = bowl[bowl.team == team].groupby("player").agg(wickets=("wickets", "sum"), runs=("runs", "sum"),
                                                           balls=("balls", "sum")).reset_index()
        w["economy"] = w.runs / w.balls.replace(0, np.nan) * 6
        players = set(bat[bat.team == team].player)
        potm = games[games.player_of_match.isin(players)].player_of_match.value_counts()
        key[team] = dict(runs=b.sort_values("runs", ascending=False, kind="stable").head(3),
                         wickets=w[w.wickets > 0].sort_values(["wickets", "economy"], ascending=[False, True]).head(3),
                         potm=potm.head(3), current=recent_xi(career, ids, team))
    cards = []
    for r in games[::-1].itertuples():
        side = {}
        for team in (r.home, r.away):
            b = bat[(bat.match_id == r.match_id) & (bat.team == team)].sort_values("runs", ascending=False, kind="stable")
            w = bowl[(bowl.match_id == r.match_id) & (bowl.team == team)]
            w = w.groupby("player")[["wickets", "runs"]].sum().assign(k=lambda x: x.wickets * 1000 - x.runs) \
                .sort_values("k", ascending=False, kind="stable")
            side[team] = dict(score=_score_text(career, r.match_id, team),
                              top_bat=(f"{b.player.iloc[0]} {b.runs.iloc[0]}{'' if b.out.iloc[0] else '*'}" if len(b) else "–"),
                              top_bowl=(f"{w.index[0]} {int(w.wickets.iloc[0])}/{int(w.runs.iloc[0])}" if len(w) else "–"))
        cards.append(dict(match_id=r.match_id, date=r.date, section=r.section, event=r.event, stage=r.stage,
                          home=r.home, away=r.away, result=r.result, potm=r.player_of_match, sides=side,
                          story=story(career, r)))
    from .records import by_played
    last5 = list(by_played(career, me).outcome.tail(5))
    return dict(games=games, record=rec, last5=last5, how=how, typical=typical, key=key, cards=cards)


def story(career, r) -> str:
    """One line on how a game went: the decisive performance and the margin."""
    if not r.winner:
        word = {"draw": "Drawn", "tie": "Tied", "no result": "No result"}.get(r.result_type, r.result)
        if r.tiebreak_winner:
            return f"Tied, {r.tiebreak_winner} won the super over."
        return f"{word}."
    bat = of_match(career, "batting", r.match_id, did_bat=True, team=r.winner)
    bowl = of_match(career, "bowling", r.match_id, team=r.winner)
    from .points import by_match
    best_b = bat.sort_values("runs", ascending=False, kind="stable").head(1)
    w = bowl.groupby("player")[["wickets", "runs"]].sum().sort_values(["wickets", "runs"], ascending=[False, True]).head(1)
    pts = by_match(career, [r.match_id]).set_index(["team", "player"])           # (which of the two did more: points.py)
    bat_pts = float(pts.bat.get((r.winner, best_b.player.iloc[0]), 0)) if len(best_b) else 0
    bowl_pts = float(pts.bowl.get((r.winner, w.index[0]), 0)) if len(w) else 0
    if pd.notna(r.margin_wickets):
        how = f"chased it down with {int(r.margin_wickets)} wicket{'s' if r.margin_wickets != 1 else ''} left"
    elif pd.notna(r.margin_runs):
        how = f"defended it by {int(r.margin_runs)} run{'s' if r.margin_runs != 1 else ''}"
        if r.innings_win:
            how = f"won by an innings and {int(r.margin_runs)} run{'s' if r.margin_runs != 1 else ''}"
    else:
        how = "won"
    if bowl_pts > bat_pts and len(w):
        star = f"{w.index[0]} took {int(w.wickets.iloc[0])}/{int(w.runs.iloc[0])}"
    elif len(best_b):
        x = best_b.iloc[0]
        star = f"{x.player} made {x.runs}{'' if x.out else '*'}"
    else:
        star = ""
    return f"{r.winner} {how}" + (f"; {star}." if star else ".")


# --------------------------------------------------------------------------- #
# 55 · match-ups
# --------------------------------------------------------------------------- #


def matchups(career, ids, mine: str, opp: str, everywhere: bool = False, current_only: bool = False, now: bool = False) -> dict:
    """(their bowlers v your batters, your bowlers v their batters): how many times
    each bowler got each batter out (run-outs aren't the bowler's, so they're left
    out).  `everywhere`: count every match in the career where these players
    faced each other, whatever teams they were playing for; otherwise only your
    meetings.  Runs are only those the batter made in the innings the bowler got
    them out in (the scorecards don't say which bowler they scored off).
    `current_only`: those in each side's last 5 games; `now`: whoever is still theirs (stillplaying.theirs)."""
    from .stillplaying import theirs
    m = career.matches
    squad_m, squad_o = (set(theirs(career, ids, mine)), set(theirs(career, ids, opp))) if now else (_squad(career, ids, mine), _squad(career, ids, opp))
    if current_only:
        squad_m &= recent_xi(career, ids, mine, games=5)
        squad_o &= recent_xi(career, ids, opp, games=5)
    if everywhere:
        pool = m.match_id
    else:
        mm = m[m.match_id.isin(ids)]
        pool = mm[((mm.home == mine) & (mm.away == opp)) | ((mm.home == opp) & (mm.away == mine))].match_id
    b = career.batting[career.batting.match_id.isin(pool) & career.batting.did_bat]
    out = {}
    for bowlers, batters, label in ((squad_o, squad_m, "their_bowlers"), (squad_m, squad_o, "our_bowlers")):
        if not everywhere:
            side_bat = mine if label == "their_bowlers" else opp
            x = b[(b.team == side_bat) & b.player.isin(batters)]
        else:
            x = b[b.player.isin(batters)]
        got = x[x.out & x.bowler.isin(bowlers) & (x.how_out != "run out")]
        g = got.groupby(["bowler", "player"]).agg(dismissals=("runs", "size"), runs_when_out=("runs", "sum"),
                                                  balls_when_out=("balls", "sum")).reset_index()
        # innings in which both played (the batter batted, the bowler bowled at that side)
        bw = career.bowling[career.bowling.match_id.isin(pool) & career.bowling.player.isin(bowlers) & (career.bowling.balls > 0)]
        met = x.merge(bw[["match_id", "innings_no", "player"]].rename(columns={"player": "bowler_"}),
                      on=["match_id", "innings_no"])
        met = met.groupby(["bowler_", "player"]).size().rename("innings_met")
        g["innings_met"] = [int(met.get((bo, ba), 0)) for bo, ba in zip(g.bowler, g.player)]
        out[label] = g.sort_values(["dismissals", "runs_when_out"], ascending=[False, True]).reset_index(drop=True)
    return out


def _squad(career, ids, team: str) -> set[str]:
    b = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team)]
    return set(b.player)


# --------------------------------------------------------------------------- #
# 70-80 · their side
# --------------------------------------------------------------------------- #


KEY_SETTLE = 10      # matches at the side's usual win % added to each half before batters are put in order (100% from two matches headed the list, above 48% from forty: 30 December)
KEY_EDGE = 8.0       # points of win %, steadied like that, that make somebody the key wicket in the plan


KEY_EACH = 5              # matches with a decent score, and without one, before a batter is said to decide the results


def key_wicket(career, ids, team: str, min_innings: int = 2 * KEY_EACH) -> pd.DataFrame:
    """The batters still theirs whose score decides their results: team win % when they make a
    decent score (20 in T20, 30 in one-day, 50 in a Test match) against when they don't. In the order of the gap once
    both halves are steadied (`edge`), so a few matches don't put anybody on top."""
    from .stats import bars_for
    from .stillplaying import theirs
    from .together import apart, bars_said, kinds
    kind = kind_of_ids(career, ids)
    of = kinds(career, ids)
    several = len(set(of.values())) > 1          # (each format by its own bar: 30 isn't a decent score in a Test, 31 December)
    bar = "a decent score" if several else f"{bars_for(kind)['decent']}+"
    g = TP.games(career, ids)
    res = g[g.team == team].set_index("match_id").outcome
    multi = kind == "multi"
    b = career.batting[career.batting.match_id.isin(res.index) & (career.batting.team == team) & career.batting.did_bat]
    b = b[b.player.isin(theirs(career, ids, team))]
    per = b.groupby(["match_id", "player"]).runs.sum().reset_index()
    per["bar"] = per.match_id.map({i: bars_for(of[s])["decent"] for s, own in apart(career, ids) for i in own})
    rows = []
    usual = TP.record(pd.DataFrame({"outcome": res.values, "kind": kind}))["win_pct"]
    settled = lambda r: (r["won"] * 100 + KEY_SETTLE * usual) / (r["won"] + r["lost"] + r["drawn"] + KEY_SETTLE)        # noqa: E731
    for p, x in per.groupby("player"):
        if len(x) < min_innings:
            continue
        good = x[x.runs >= x.bar].match_id
        bad = x[x.runs < x.bar].match_id
        if len(good) < KEY_EACH or len(bad) < KEY_EACH:              # (100% of three scores of 30 or more in 107 matches says nothing: 31 December)
            continue
        pg = TP.record(pd.DataFrame({"outcome": res.loc[good].values, "kind": kind}))
        pb = TP.record(pd.DataFrame({"outcome": res.loc[bad].values, "kind": kind}))
        rows.append(dict(player=p, innings=len(x), good=len(good), win_good=pg["win_pct"], win_bad=pb["win_pct"], edge=settled(pg) - settled(pb)))
    d = pd.DataFrame(rows, columns=["player", "innings", "good", "win_good", "win_bad", "edge"])
    d["gap"] = d.win_good - d.win_bad
    d.attrs.update(bar=bar, multi=multi, bars=bars_said(career, ids, "decent"))
    return d.dropna(subset=["gap"]).sort_values(["edge", "player"], ascending=[False, True], kind="stable").reset_index(drop=True)


WEAK_UPTO = 6   # a weak spot is one of the 1st to 6th wickets: the batting, never the tail (the owner, 15 December)


def weak_spot(career, ids, team: str) -> pd.DataFrame:
    """Their average stand for each of the 1st to 6th wickets against the competition's average for that wicket (both
    counted the same way: unbroken stands' runs in, over the stands that were broken; see partnerships.by_wicket). The
    stands after the 6th wicket are the tail's, so they are never called a weak spot (anywhere it's used: the game
    plan, About them, the match plan, your own weak spots)."""
    from . import partnerships as P
    from .together import apart
    s = P.stands(career, ids)
    mine = P.by_wicket(s[s.team == team])[["wicket", "average", "stands"]]
    parts = apart(career, ids)
    if len(parts) < 2:
        allw = P.by_wicket(s)[["wicket", "average"]].rename(columns={"average": "all"})
    else:                 # (each format's own usual, as often as their stands were broken there: a side with more T20s isn't weak for it, 31 December)
        each = []
        for sec, own in parts:
            x = s[s.match_id.isin(set(own))]
            each.append(P.by_wicket(x[x.team == team])[["wicket", "broken"]].merge(P.by_wicket(x)[["wicket", "average"]], on="wicket"))
        e = pd.concat(each).dropna(subset=["average"])
        e = e[e.broken > 0]
        allw = (e.assign(k=e.broken * e.average).groupby("wicket")[["k", "broken"]].sum().pipe(lambda g: g.k / g.broken)).rename("all").reset_index()
    d = mine.merge(allw, on="wicket", how="left").dropna(subset=["average"]).reset_index(drop=True)
    d = d[d.wicket <= WEAK_UPTO].reset_index(drop=True)
    d["vs"] = (d.average - d["all"]) / d["all"].replace(0, np.nan) * 100
    return d


def attack_to_target(career, ids, team: str, min_balls: int = 60) -> pd.DataFrame:
    """Their regular bowlers, still theirs (in the side to bowl, not a batter who has had a few overs), most expensive first (economy in limited overs, average in multi-day). `on_usual`:
    that figure against the usual bowler's (+24: 24% dearer), which is each competition's own, as much as they bowled in it (31 December: over every format together a T20
    bowler was always the dearest); with days and overs games together it's the economy."""
    w = career.bowling[career.bowling.match_id.isin(ids)]
    econ0 = w.runs.sum() / max(w.balls.sum(), 1) * 6
    avg0 = w.runs.sum() / max(w.wickets.sum(), 1)
    t = w[w.team == team].groupby("player").agg(balls=("balls", "sum"), runs=("runs", "sum"), wickets=("wickets", "sum"),
                                                innings=("balls", lambda s: int((s > 0).sum())))
    from .stillplaying import theirs
    from .whatfor import who
    t = t[(t.balls >= min_balls) & t.index.isin(theirs(career, ids, team)) & t.index.isin(who(career, set(career.matches[career.matches.match_id.isin(set(ids))].section), "bowl"))].copy()
    t["economy"] = t.runs / t.balls * 6
    t["average"] = t.runs / t.wickets.replace(0, np.nan)
    from .together import kinds
    of = kinds(career, ids)
    key = "average" if set(of.values()) == {"multi"} else "economy"
    unit = "wickets" if key == "average" else "balls"
    sec = career.matches.set_index("match_id").section
    w = w.assign(section=w.match_id.map(sec))
    each = w.groupby("section")[["runs", unit]].sum()
    due = w[w.team == team].assign(due=lambda d: d[unit] * d.section.map(each.runs / each[unit].replace(0, np.nan))).groupby("player").due.sum(min_count=1)
    t["on_usual"] = t.runs / due.reindex(t.index).replace(0, np.nan) * 100 - 100
    t = t.sort_values([key if len(of) < 2 else "on_usual"], ascending=False, na_position="first", kind="stable").reset_index()
    t.attrs.update(economy=econ0, average=avg0, key=key, several=len(of) > 1)
    return t


def begun_batting(career, ids) -> pd.DataFrame:
    """The innings batted in these matches."""
    b = career.batting
    return b[b.match_id.isin(set(ids)) & b.did_bat.astype(bool)]


def batting_strip(career, ids, team: str, top: int = 7) -> pd.DataFrame:
    """Their main batters (still theirs, in the side to bat, most runs here) with their style against the section's average batter."""
    from .players import batting_styles
    from .stats import Scope, player_tables
    from .stillplaying import theirs
    from .whatfor import only
    m = career.matches[career.matches.match_id.isin(ids)]
    secs = list(m.section.unique())
    bat, _, _, base = player_tables(career, Scope(sections=secs), by_team=True)
    if len(secs) > 1:              # each batter beside the usual of the same formats, as much as they batted there (31 December: a T20 batter was always "fast")
        b = begun_batting(career, ids)
        b = b.assign(section=b.match_id.map(m.set_index("match_id").section))
        each = b.groupby("section")[["runs", "out", "balls"]].sum()
        due = {k: b.assign(k=b[k] * b.section.map(each.runs / each[k].replace(0, np.nan))).groupby(["team", "player"]).k.sum() for k in ("out", "balls")}
        mine = only(career, secs, "bat", bat[(bat.team == team) & bat.player.isin(theirs(career, ids, team))].sort_values("runs", ascending=False, kind="stable")).head(top).copy()
        mine = mine[mine.average.notna() & mine.strike_rate.notna()]
        fair = lambda k: np.array([r.runs / due[k].get((team, r.player), np.nan) * 100 for r in mine.itertuples()])   # noqa: E731
        mine["usual_avg"], mine["usual_sr"] = fair("out"), fair("balls")
        lots, fast = mine.usual_avg >= 100, mine.usual_sr >= 100
        mine["style"] = np.select([lots & fast, lots & ~fast, ~lots & fast], ["Scores lots, scores fast", "Scores lots, steadily", "Fast but out often"], "Slow and out often")
        return mine.sort_values("runs", ascending=False, kind="stable").reset_index(drop=True)
    mine = only(career, secs, "bat", bat[(bat.team == team) & bat.player.isin(theirs(career, ids, team))].sort_values("runs", ascending=False, kind="stable")).head(top)
    out = batting_styles(mine, base).sort_values("runs", ascending=False, kind="stable").reset_index(drop=True) if len(mine) else mine
    if len(out):
        out["usual_sr"] = out.strike_rate / float(base.strike_rate) * 100
    return out


def chase_extremes(career, ids, team: str) -> dict:
    """Their record batting first and chasing, highest successful chase and lowest total defended."""
    g = TP.games(career, ids)
    t = g[g.team == team]
    multi = TP.is_multi(g)
    inn = begun_in(career)[begun_in(career).match_id.isin(t.match_id)]
    # (games shortened by rain set no chasing or defending marks; nor does a Test beside one-day games: its side's 625/5 was "the highest winning chase", 31 December)
    m = career.matches
    whole = t.first_score.notna() & ~t.match_id.isin(set(m.match_id[m.format.map(KIND) == "multi"]))
    chase = t[t.batted_second & (t.outcome == "W") & whole]
    defend = t[t.batted_first & (t.outcome == "W") & whole]
    best_chase = low_defend = None
    if not multi:
        if len(chase):
            c = inn[inn.match_id.isin(chase.match_id) & (inn.team == team) & (inn.innings_no == 2)]
            if len(c):
                r = c.sort_values("runs", ascending=False, kind="stable").iloc[0]
                best_chase = (int(r.runs), int(r.wickets), r.match_id, r.opposition)
        if len(defend):
            d = inn[inn.match_id.isin(defend.match_id) & (inn.team == team) & (inn.innings_no == 1)]
            if len(d):
                r = d.sort_values("runs", kind="stable").iloc[0]
                low_defend = (int(r.runs), int(r.wickets), r.match_id, r.opposition, bool(r.all_out))
    return dict(first=TP.record(t[t.batted_first]), second=TP.record(t[t.batted_second]), multi=multi,
                best_chase=best_chase, low_defend=low_defend)


def venue_record(career, ids, team: str) -> dict:
    g = TP.games(career, ids)
    t = g[g.team == team]
    return {v: TP.record(t[t.venue == v]) for v in ("home", "away", "neutral")}


def big_matches(career, ids, team: str) -> dict:
    """Knockouts and finals, and series deciders."""
    g = TP.games(career, ids)
    t = g[g.team == team]
    s = TP.series_games(career, ids)
    s = s[s.team == team]
    return dict(knockouts=TP.record(t[t.knockout]), finals=TP.record(t[t.knockout & (t.stage == "Final")]),
                deciders=TP.record(s[s.decider]))


def trend(career, ids, team: str, last: int = 5) -> dict:
    """Recent results and their Elo rating now and `last` games ago (each section rated separately)."""
    from .rankings import team_elo
    from .records import by_played
    g = by_played(career, TP.games(career, ids))
    t = g[g.team == team]
    m = career.matches[career.matches.match_id.isin(ids)]
    out = dict(last=list(t.outcome.tail(last)), recent=TP.record(t.tail(last)), before=TP.record(t.iloc[:-last]),
               elo_now=np.nan, elo_then=np.nan, elo_rank=None, teams=0)
    if m.section.nunique() == 1 and len(t):
        table, hist = team_elo(career, m.section.iloc[0])
        h = hist[hist.team == team].sort_values("date", kind="stable")
        if len(h):
            out["elo_now"] = float(h.after.iloc[-1])
            out["elo_then"] = float(h.after.iloc[-last - 1]) if len(h) > last else float(h.before.iloc[0])
            out["elo_rank"] = int(table.index[table.team == team][0]) if (table.team == team).any() else None
            out["teams"] = len(table)
    return out


def _on_usual(career, ids, what: str) -> dict[str, float]:
    """{side: how far its runs a wicket, or an over, made ("_for") or given away ("_against") are from the usual of the same competitions (+14: 14% more)}."""
    d = begun_in(career)
    d = d[d.match_id.isin(set(ids))]
    d = d.assign(section=d.match_id.map(career.matches.set_index("match_id").section))
    by = "wickets" if what.startswith("rpw") else "balls"
    each = d.groupby("section")[["runs", by]].sum()
    due = d[by] * d.section.map(each.runs / each[by].replace(0, np.nan))
    g = pd.DataFrame(dict(team=d.team if what.endswith("_for") else d.opposition, runs=d.runs, due=due)).groupby("team").sum()
    return {t: (r / e - 1) * 100 for t, r, e in zip(g.index, g.runs, g.due) if e > 0}


def side_by_side(career, ids, mine: str, opp: str) -> pd.DataFrame:
    """Your team and theirs on the measures that matter, with a tick for the better one."""
    from .analysis import team_table
    tt = team_table(career, ids).set_index("team")
    bf, _ = TP.bat_first_table(career, ids)
    bf = bf.set_index("team")
    rows = []
    limited = tt.nrr.notna().any()
    measures = [("Win %", "win_pct", True, 0)]
    several = career.matches.section[career.matches.match_id.isin(set(ids))].nunique() > 1
    if several:         # (each competition against its own usual, then added up: one side's 27 and the other's 34 were of a different mix of formats, 31 December)
        for label, k, higher in (("Runs per wicket (batting), against the usual", "rpw_for", True), ("Runs per wicket conceded, against the usual", "rpw_against", False),
                                 ("Run rate, against the usual", "rr_for", True), ("Economy, against the usual", "rr_against", False)):
            own = _on_usual(career, ids, k)
            rows.append((label, own.get(mine, np.nan), own.get(opp, np.nan), higher, -1))          # (-1: a per cent of the usual)
    else:
        measures += [("Runs per wicket (batting)", "rpw_for", True, 1), ("Runs per wicket conceded", "rpw_against", False, 1)]
        if limited:
            measures += [("Run rate", "rr_for", True, 2), ("Economy", "rr_against", False, 2), ("Net run rate", "nrr", True, 2)]
    for label, col, higher, dec in measures:
        a, b = tt[col].get(mine, np.nan), tt[col].get(opp, np.nan)
        rows.append((label, a, b, higher, dec))
    for label, col in (("Win % batting first", "bf_win_pct"), ("Win % chasing" if limited else "Win % batting second", "ch_win_pct")):
        rows.append((label, bf[col].get(mine, np.nan), bf[col].get(opp, np.nan), True, 0))
    t1, t2 = trend(career, ids, mine), trend(career, ids, opp)
    rows.append(("Wins in the last 5", t1["recent"]["won"], t2["recent"]["won"], True, 0))
    if np.isfinite(t1["elo_now"]) and np.isfinite(t2["elo_now"]):
        rows.append(("Elo rating", t1["elo_now"], t2["elo_now"], True, 0))
    first = [r for r in rows if r[0] == "Win %"]
    d = pd.DataFrame([*first, *(r for r in rows if r[0] != "Win %")], columns=["measure", "mine", "theirs", "higher", "dec"])
    d = d[d.mine.notna() | d.theirs.notna()].reset_index(drop=True)          # (no row with nothing in it)
    d["better"] = [("mine" if (a > b) == h else "theirs") if np.isfinite(a) and np.isfinite(b) and a != b else ""
                   for a, b, h in zip(d.mine.astype(float), d.theirs.astype(float), d.higher)]
    return d


def game_plan(career, ids, mine: str, opp: str) -> list[str]:
    """A short plain-language plan from everything above."""
    lines = []
    ce = chase_extremes(career, ids, opp)
    a, b = ce["first"], ce["second"]
    if a["decided"] >= 3 and b["decided"] >= 3 and np.isfinite(a["win_pct"]) and np.isfinite(b["win_pct"]):
        if a["win_pct"] - b["win_pct"] >= 15:
            lines.append(f"**Make them chase.** {opp} win {a['win_pct']:.0f}% batting first but only {b['win_pct']:.0f}% "
                         f"{'chasing' if not ce['multi'] else 'batting second'}.")
        elif b["win_pct"] - a["win_pct"] >= 15:
            lines.append(f"**Make them set a total.** {opp} win {b['win_pct']:.0f}% "
                         f"{'chasing' if not ce['multi'] else 'batting second'} but only {a['win_pct']:.0f}% batting first.")
    kw = key_wicket(career, ids, opp)
    if len(kw) and kw.edge.iloc[0] >= KEY_EDGE:
        r = kw.iloc[0]
        lines.append(f"**Key wicket: {r.player}.** {opp} win {r.win_good:.0f}% when they make {kw.attrs['bar']} and "
                     f"{r.win_bad:.0f}% when they don't.")
    ws = weak_spot(career, ids, opp)
    ws = ws[ws.stands >= 3]
    if len(ws):
        r = ws.sort_values("vs", kind="stable").iloc[0]
        if r.vs <= -20:
            n = int(r.wicket)
            lines.append(f"**Their weak spot: the {ordinal(n)} wicket.** "
                         f"That stand averages {r.average:.0f}, against {r['all']:.0f} for every team here: one more "
                         "wicket there and they wobble.")
    at = attack_to_target(career, ids, opp)
    if len(at):
        r = at.iloc[0]
        key = at.attrs["key"]
        v, v0 = r[key], at.attrs[key]
        if at.attrs["several"]:
            if np.isfinite(r.on_usual) and r.on_usual > 5:
                lines.append(f"**Go after {r.player}:** {'an average' if key == 'average' else 'an economy'} {on_usual(r.on_usual)} on the average bowler's in the same formats.")
        elif np.isfinite(v) and v > v0 * 1.05:
            what = f"economy {v:.2f} against {v0:.2f}" if key == "economy" else f"average {v:.1f} against {v0:.1f}"
            lines.append(f"**Go after {r.player}:** {what} for the average bowler here.")
    return lines + [x["line"] for x in key_duels(career, ids, mine, opp)]


def key_duels(career, ids, mine: str, opp: str) -> list[dict]:
    """The game plan's two duels, from every match these players have met in: the bowler of theirs who has got one of your
    batters out most, and yours against theirs (twice or more): {bowler, batter, line}, how often beside how often would be usual."""
    from .realluck import duel_words
    mu, out = matchups(career, ids, mine, opp, everywhere=True, current_only=True), []
    for k, lead in (("their_bowlers", "**Watch out for {}:**"), ("our_bowlers", "**Your weapon: {}**")):
        d = mu[k]
        if len(d) and d.dismissals.iloc[0] >= 2:
            r = d.iloc[0]
            out.append(dict(bowler=r.bowler, batter=r.player,
                            line=f"{lead.format(r.bowler)} has got {r.player} out {duel_words(career, tuple(career.matches.match_id), r.player, r.bowler)}."))
    return out


# --------------------------------------------------------------------------- #
# last time v them (the owner's request of 18 December)
# --------------------------------------------------------------------------- #

LAST_TIME_NOW = 5    # "in your side now": played in one of your last this many games here


def last_time(career, ids, me: str, opp: str) -> dict | None:
    """The last time you met them here, for picking the side: the last series between you (so far, if it's under
    way), or in a tournament the meetings in the last one you met in. Every one of your players by their mark out of
    10 (ccstats/marks.py) with what they did, those not in your last LAST_TIME_NOW games here marked, and their best
    three. None when you haven't met them here."""
    from . import marks as MK
    m = career.matches[career.matches.match_id.isin(set(ids))]
    met = m[((m.home == me) & (m.away == opp)) | ((m.home == opp) & (m.away == me))].sort_values(["date", "match_id"])
    if met.empty:
        return None
    # (the last time there was a result: a meeting that was all washed out had nobody's mark to show)
    ended = met[met.result_type != "no result"]
    last = (ended if len(ended) else met).iloc[-1]
    if last.series_id:
        games = met[met.series_id == last.series_id]
        every = MK.series_marks(career)          # (the whole career's marks: the same as on the Series marks page)
        marks = every[(every.series == last.series_id) & every.team.isin([me, opp])]
        length = int(last.series_length) if pd.notna(last.series_length) else len(games)
        a, b, _ = series_score(games, me)
        under_way = len(games) < length and games.date.max() >= m.date.max() - pd.Timedelta(days=60)
        result = (f"{me} {'lead' if under_way else 'won'} {a}–{b}" if a > b else
                  f"{opp} {'lead' if under_way else 'won'} {b}–{a}" if b > a else
                  f"{'level' if under_way else 'drawn'} {a}–{b}")
        what = f"{len(games)}-match series" + (" (so far)" if under_way else "") if length > 1 else "one-off match"
        label = f"The last series v {opp}: {what}, {games.date.min():%b %Y}"
        how = "marked against every series in the competition (the Series marks page's marks)"
    else:
        games = met[(met.event == last.event) & (met.season == last.season)]
        marks = MK.series_marks(career, games.match_id)
        marks = marks[marks.team.isin([me, opp])]
        result = "; ".join(str(r.result) for r in games.itertuples())
        label = (f"The last time you met {opp}: {last.event} {last.season}"
                 + (f", {len(games)} games" if len(games) > 1 else f", {on_day(last.date)}"))
        how = f"marked against everyone in {'those games' if len(games) > 1 else 'that game'}"
    blank = int((games.result_type == "no result").sum())      # (its runs and wickets aren't in what they did either: said, 30 December)
    if blank and blank < len(games):
        how += f"; the {'one' if blank == 1 else str(blank)} without a result left out, what they did in {'it' if blank == 1 else 'them'} too"
    now = recent_xi(career, ids, me, games=LAST_TIME_NOW)
    mine = marks[marks.team == me].sort_values(["mark", "player"], ascending=[False, True])
    theirs = marks[marks.team == opp].sort_values(["mark", "player"], ascending=[False, True]).head(3)
    return dict(label=label, result=result, how=how, games=list(games.match_id),
                yours=[dict(player=r.player, mark=round(float(r.mark), 1), did=r.line, games=int(r.games),
                            gone=r.player not in now) for r in mine.itertuples()],
                theirs=[dict(player=r.player, mark=round(float(r.mark), 1), did=r.line, games=int(r.games))
                        for r in theirs.itertuples()])

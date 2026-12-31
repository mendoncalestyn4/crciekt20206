"""The best of the best, drawn (the owner's picks of 30 December, design/chart-ideas/README.md): the medal shelf (74A, Hall of fame), what a player did to win their awards (74C, the player page's
Story), the runs table and the wickets table (78E, Rankings), the match-winners on a podium (82E, Player stories), and the breakouts of the season (83B, 83D, Insights). The sums are the pages' own."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ccstats import matchstory as MS
from ccstats.stats import counted, ordinal, plain, poss, signed_num, signed_pct

from . import styleguide as SG
from .deepbat import whole
from .mvplook import kind

SHELF = 40           # players on the medal shelf
WITH = {"bat": "with the bat", "ball": "with the ball", "both": "with bat and ball"}


# --------------------------------------------------------------------------- 74A · the medal shelf
def shelf(p: pd.DataFrame, where: str, mine) -> dict:
    """`p`: extras.player_of_match. Level on awards and on how often they win them: level on the shelf."""
    at = list(zip(p.awards, p.rate.round(9)))
    place = [at.index(x) + 1 for x in at]
    a = p.iloc[0]
    of = lambda r: f"{int(r.awards)} in {counted(r.matches, 'match')} ({plain(r.rate, 0)}%)"        # noqa: E731
    top = p[p.awards == a.awards]
    if a.awards == 1:
        tell = "Nobody has won it twice yet."
    else:
        tell = f"{SG.listed(list(top.player[:3]))}{' and others' if len(top) > 3 else ''} {'have' if len(top) > 1 else 'has'} the most, {int(a.awards)}{' each' if len(top) > 1 else ''}."
        # (how often: of those with two awards or more, or one good day in a short career would top it)
        often = p[(p.awards >= 2) & (p.matches >= 5)].sort_values("rate", ascending=False, kind="stable")
        if len(often):
            b = often.iloc[0]
            tell = f"{b.player} has the most, {int(b.awards)}, and wins it most often too: {of(b)}." if len(top) == 1 and b.player == a.player else f"{tell} {b.player} wins it most often: {of(b)}."
    rows = [dict(place=k, player=r.player, team=r.team, awards=int(r.awards), matches=int(r.matches), rate=whole(r.rate) if r.rate == r.rate else None, mine=r.team in set(mine)) for k, r in zip(place[:SHELF], p.head(SHELF).itertuples())]
    return dict(rows=rows, of=len(p), tell=tell, **SG.lines(
        f"A medal for every Player of the Match award in {where}, and how many matches it took." + (f" The first {SHELF} of {len(p)} who have won one." if len(p) > SHELF else ""),
        SG.best_line(zip(p.player, p.awards), fmt=lambda v: counted(v, "award")), "Who wins matches on their own most often.", best_label="Most awards"))


# --------------------------------------------------------------------------- 74C · what they did to win them
def awards(career, player: str, ids) -> dict | None:
    """Every match of these in which the player was named Player of the Match, the latest first: what they did in it, against whom, and whether it was the bat, the ball or both that won it."""
    m = career.matches
    m = m[(m.player_of_match == player) & m.match_id.isin(set(ids))].sort_values(["date", "match_id"], ascending=False, kind="stable")
    if m.empty:
        return None
    k, rows = MS._lines(career), []
    for r in m.itertuples():
        f, team = MS.figures(career, r.match_id, player), MS.team_of(career, r.match_id, player)
        by_bat, both, _ = MS._how(k, r.match_id, f["bat"], f["bowl"])
        bat, ball = f["bat"], f["bowl"]
        how = "both" if both else "bat" if by_bat and bat else "ball" if ball and ball["wickets"] else ""
        rows.append(dict(id=str(r.match_id), date=f"{r.date:%Y-%m-%d}", opp=r.away if r.home == team else r.home if r.away == team else "", section=r.section, how=how, bat=bat["text"] if bat else "", ball=ball["text"] if ball else "", balls=bat["balls"] if bat else 0,
                         best=max((int(x.rstrip("*")) for x in bat["text"].split(" & ")), default=0) if bat else 0, wickets=ball["wickets"] if ball else 0))
    n = len(rows)
    by = {w: [r for r in rows if r["how"] == w] for w in ("bat", "ball", "both")}
    done = [f"{len(v)} {WITH[w]}" for w, v in by.items() if v]
    top = max(by["bat"] + by["both"], key=lambda r: r["best"], default=None)
    haul = max(by["ball"] + by["both"], key=lambda r: (r["wickets"], -int(r["ball"].split("/")[1])), default=None)
    tell = (f"{'It' if n == 1 else 'Both' if n == 2 else f'All {n}'} came {WITH[next(w for w in by if by[w])]}" if len(done) == 1 else SG.listed(done)[0].upper() + SG.listed(done)[1:]) if done else ""
    most = (f"the best {top['bat']} against {top['opp']}" if top and len(by["bat"]) >= len(by["ball"]) else f"the best {haul['ball']} against {haul['opp']}" if haul else "")
    tell = f"{tell}{', ' + most if most and n > 1 else ''}." if tell else ""
    return dict(rows=rows, n=n, tell=tell, **SG.lines(
        f"Every match that made {player} Player of the Match here, the latest first, and what they did in it: gold for runs, blue for wickets, green for both.",
        f"{rows[0]['bat'] if rows[0]['how'] == 'bat' else rows[0]['ball'] if rows[0]['how'] == 'ball' else ' and '.join(x for x in (rows[0]['bat'], rows[0]['ball']) if x)} v {rows[0]['opp']}", "What it looks like when they win a match on their own.", best_label="The latest"))


# --------------------------------------------------------------------------- 78E · the runs table and the wickets table
def two_tables(each: list[pd.DataFrame], t: pd.DataFrame, where: str, upto: str, mine) -> dict:
    """`t`: rankings.team_totals (runs off the bat; every wicket that fell to them); `each`: the same for each competition on its own. Several together: beside the totals, how a side does against
    the usual side of the competitions it played in (a Test has several times the runs of a T20: "a match" would only say who plays more Tests)."""
    several = sum(len(x) > 0 for x in each) > 1               # (of those ticked, the ones with a match by this day)
    if several:
        for col in ("runs", "wickets"):
            exp = pd.concat([x.set_index("team").matches * (x[col].sum() / x.matches.sum()) for x in each if len(x)]).groupby(level=0).sum()
            t = t.assign(**{f"{col}_per": (t[col] / t.team.map(exp).replace(0, np.nan) - 1).fillna(0.0) * 100})
    else:
        t = t.assign(runs_per=t.runs_per_match, wickets_per=t.wickets_per_match)
    say = signed_pct if several else (lambda v: plain(v, 1))
    there = set(t.team)
    own = next((x for x in mine if x in there), None)
    row = lambda r, place, v, per: dict(place=int(place), team=r.team, matches=int(r.matches), value=int(v), per=per, mine=r.team in set(mine))                    # noqa: E731
    runs = [row(r, r.runs_rank, r.runs, say(r.runs_per)) for r in t.sort_values(["runs_rank", "team"], kind="stable").itertuples()]
    wkts = [row(r, r.wickets_rank, r.wickets, say(r.wickets_per)) for r in t.sort_values(["wickets_rank", "team"], kind="stable").itertuples()]
    if own is None:
        a, b = runs[0], wkts[0]
        tell = f"{a['team']} have made the most runs and taken the most wickets." if a["team"] == b["team"] else f"{a['team']} have made the most runs, {b['team']} taken the most wickets."
    else:
        r = t[t.team == own].iloc[0]
        by = int((t.runs_per > r.runs_per + 1e-9).sum()) + 1
        few = r.matches < t.matches.median()
        tell = (f"{own} are {ordinal(int(r.runs_rank))} for runs and {ordinal(int(r.wickets_rank))} for wickets" + (f", {'but they have played only' if few else 'from'} {counted(r.matches, 'match')}")
                + (f": beside the usual side of the same competitions they're {ordinal(by)} of {len(t)} for runs." if several else f": by runs a match they're {ordinal(by)} of {len(t)}.")) if len(t) > 2 else f"{own} have made {counted(r.runs, 'run')} and taken {counted(r.wickets, 'wicket')} in {counted(r.matches, 'match')}."
    return dict(runs=runs, wickets=wkts, several=several, tell=tell, **SG.lines(
        f"Every side's runs (off the bat) and wickets (run-outs too) in {where} up to {upto}, each in its own table, the most first, and " + ("how that stands beside the usual side of the competitions they played in." if several else "how many a match."),
        SG.best_line(zip(t.team, t.runs), fmt=lambda v: counted(v, "run")) + " · " + SG.best_line(zip([w["team"] for w in wkts], [w["value"] for w in wkts]), fmt=lambda v: counted(v, "wicket")),
        "Who has made the most runs and taken the most wickets so far: a long view of strength.", best_label="Most of each"))


# --------------------------------------------------------------------------- 82E · the podium, and the next seven
def podium(mi: pd.DataFrame, least: int, several: bool, where: str, rule: str, mine) -> dict | None:
    """`mi`: every player's impact match by match (together.match_impact). The regulars (`least` matches or more) by impact a match; several competitions together: as so many times the usual
    player of each."""
    u = mi.usual.replace(0, np.nan)
    d = mi.assign(v=mi.times if several else mi.impact, b=mi.bat / u if several else mi.bat, w=mi.bowl / u if several else mi.bowl).fillna({"v": 0.0, "b": 0.0, "w": 0.0})
    g = d.groupby("player").agg(matches=("v", "size"), v=("v", "mean"), b=("b", "mean"), w=("w", "mean"), team=("team", "last")).reset_index()
    g = g[g.matches >= least].sort_values(["v", "player"], ascending=[False, True], kind="stable").reset_index(drop=True)
    if g.empty:
        return None
    usual = 1.0 if several else float(mi.impact.mean())
    val = (lambda v: f"{plain(v, 1)}×") if several else (lambda v: plain(v, 0))
    how = lambda r: WITH[kind(max(r.b, 0.0), max(r.w, 0.0))]               # noqa: E731
    times = lambda r: plain(r.v / usual, 1) if usual > 0 else None         # noqa: E731
    rows = [dict(place=k + 1, player=r.player, team=r.team, matches=int(r.matches), text=val(r.v), value=round(float(r.v), 2), bat=round(float(r.b), 2), ball=round(float(r.w), 2), how=how(r), times=times(r), mine=r.team in set(mine))
            for k, r in enumerate(g.head(10).itertuples())]
    a = g.iloc[0]
    tell = f"{SG.with_team(a.player, a.team)} does as much as {times(a)} usual players." if usual > 0 and a.v / usual >= 1.05 else f"{SG.with_team(a.player, a.team)} does the most."
    own = next((t for t in mine if (g.team == t).any()), None)
    if own:
        i = int(np.flatnonzero((g.team == own).to_numpy())[0])
        if i:
            tell += f" {g.player[i]} is {poss(own)} best, {ordinal(i + 1)} of {counted(len(g), 'regular')}, {how(g.iloc[i])}."
    return dict(rows=rows, regulars=len(g), least=least, usual=val(usual), several=several, tell=tell, **SG.lines(
        f"Who does the most in a match in {where}, bat and ball counted together in one number: the first three on a podium, then the next seven. "
        + (f"1.0 is the usual player of the same competition. Impact: {rule}." if several else f"The usual player is worth {val(usual)}. Impact: {rule}."),
        f"{a.player}, {val(a.v)} a match" if not several else f"{a.player}, {plain(a.v, 1)} times the usual player's", "One number for everything a player does in a match with bat and ball, so a batter and a bowler can be compared.",
        best_label="Most impact per match"))


# --------------------------------------------------------------------------- 83B and 83D · the breakouts of the season
def breakouts(bat: pd.DataFrame, bowl: pd.DataFrame, season: str, least: int, several: bool, mine) -> dict:
    """`bat`, `bowl`: insights.breakouts (runs added or saved an innings, now and before; several formats together: % of a usual innings)."""
    show = (lambda v: f"{signed_num(v, 0)}%") if several else (lambda v: signed_num(v, 1))
    team = lambda t: str(t).split(" / ")[-1]                          # noqa: E731
    out: dict = {}
    lists = {}
    for key, d in (("bat", bat), ("ball", bowl)):
        top = d[d.jump > 0].head(10) if len(d) else d
        lists[key] = [dict(player=r.player, team=team(r.teams), teams=str(r.teams), value=round(float(r.jump), 2), jump=show(r.jump), now=show(r.now), before=show(r.before), now_v=round(float(r.now), 2), before_v=round(float(r.before), 2),
                           now_n=int(r.now_innings), before_n=int(r.before_innings), sure=bool(r.jump >= r.fade), mine=team(r.teams) in set(mine)) for r in top.itertuples()]
    B, W = lists["bat"], lists["ball"]
    if not B and not W:
        return dict(improved_none=f"Nobody with {least} innings or more in {season} and before it improved.")
    what = "runs added an innings by a batter, runs saved by a bowler, against the usual player" + (" (as a share of a usual innings)" if several else "")
    cards = [dict(x, job=j) for j, some in (("batter", B[:2]), ("bowler", W[:2])) for x in some]
    # (by the figures as they're shown: "0%" isn't below the usual player, 31 December)
    for x in cards:
        for k in ("before_v", "now_v"):
            x[k] = 0.0 if round(x[k], 0 if several else 1) == 0 else x[k]
    up = [x["player"] for x in cards if x["before_v"] < 0 < x["now_v"]]
    level = [x["player"] for x in cards if x["before_v"] < 0 == x["now_v"]]
    still = [x["player"] for x in cards if x["now_v"] < 0]
    say = f"{SG.listed(up)} {'was' if len(up) == 1 else 'were'} below the usual player before {season} and {'is' if len(up) == 1 else 'are'} above it now." if up else ""
    if level:
        say += (" " if say else "") + f"{SG.listed(level)} {'was' if len(level) == 1 else 'were'} below it before {season} and {'is' if len(level) == 1 else 'are'} level with it now."
    if len(up) + len(still) + len(level) < len(cards):
        rest = [x for x in cards if x["player"] not in [*up, *still, *level]]
        # ("good already" was said of 0% and +1%, 31 December)
        for some, was in (([x["player"] for x in rest if x["before_v"] < (5 if several else 1)], "about the usual player before, and {} gone well past it"), ([x["player"] for x in rest if x["before_v"] >= (5 if several else 1)], "good already, and {} gone further")):
            if some:
                say += (" " if say else "") + f"{SG.listed(some)} {'was' if len(some) == 1 else 'were'} {was.format('has' if len(some) == 1 else 'have')}."
    if still:
        say += (" " if say else "") + f"{SG.listed(still)} {'is' if len(still) == 1 else 'are'} still below the usual, but nearer to it."
    top = max(cards, key=lambda x: x["value"])
    out["stars"] = dict(cards=cards, tell=say, **SG.lines(
        f"The two batters and the two bowlers who have come on the most in {season}: {what}, before this season and now.",
        f"{top['player']}: {top['before']} before, {top['now']} now", "Spots the players who have stepped up this season, so you can give them a bigger role (or sign them).", best_label="The biggest step"))
    n, sure = len(B) + len(W), sum(x["sure"] for x in B + W)
    unit = "" if several else " runs an innings"
    lead = sorted(((x[0], w) for x, w in ((B, "batters"), (W, "bowlers")) if x), key=lambda x: -x[0]["value"])
    by = [f"{x['player']} by {x['jump'].lstrip('+')}" for x, _ in lead]
    first = f"The {lead[0][1]} have come on more than the {lead[1][1]}: {by[0]}{unit}, {by[1]}." if len(lead) > 1 else f"Only {lead[0][1]} have come on: {by[0]}{unit}."
    much = "Nobody has" if not sure else f"{sure} of the {n} {'has' if sure == 1 else 'have'}"
    tell = first + (f" {much} improved by more than luck alone could give over so few innings." if n > 1 else "")
    out["improved"] = dict(bat=B, ball=W, tell=tell, **SG.lines(
        f"The batters and the bowlers who have come on the most in {season} since their earlier seasons ({least} innings or more in each): {what}.",
        f"{top['player']}, {top['jump']}", "Who is getting better, and who may be the next to break through.", best_label="Improved most"))
    return out

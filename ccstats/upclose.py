"""One side up close (Insights, the owner's picks of 23 December for analysis, design/chart-ideas/README.md): what follows a win and a defeat (17B, 17D),
who wins the matches (19C), the place season by season (20D), this season against last (21H) and what each place in the batting order
gives (22E). The words are server/upclose.py's."""

from __future__ import annotations

import pandas as pd

from . import rankings as R
from . import whatfor as WF


# --------------------------------------------------------------------------- 17B, 17D · one result after another
def chains(outcomes: list[str], least: int = 2) -> list[tuple[int, int]]:
    """[(first, last)] of every run of wins, or of defeats, of `least` or more; anything else (a draw, a tie) ends one."""
    out, start = [], 0
    for i in range(1, len(outcomes) + 1):
        if i == len(outcomes) or outcomes[i] != outcomes[start]:
            if outcomes[start] in ("W", "L") and i - start >= least:
                out.append((start, i - 1))
            start = i
    return out


def followed(outcomes: list[str]) -> dict[str, list[int]]:
    """{"W": the places of the matches straight after a win, "L": after a defeat}."""
    return {k: [i for i in range(1, len(outcomes)) if outcomes[i - 1] == k] for k in ("W", "L")}


# --------------------------------------------------------------------------- 19C · one player, or the whole team?
def shared(wins: list[int]) -> float:
    """How shared around the match-winning is: the chance (0 to 1) that two of these wins had different heroes. 0: the same player every time; 1: somebody
    else every time. `wins`: how many each hero has."""
    n = sum(wins)
    return 1 - sum(k * (k - 1) for k in wins) / (n * (n - 1)) if n > 1 else 0.0


# --------------------------------------------------------------------------- 20D · the rank, season by season
def places(career, section: str, team: str) -> dict | None:
    """The side's place by rating at the end of every season and now, and the sides next above and below with the points between."""
    elo, _ = R.team_elo(career, section)
    order = list(elo.team)
    if team not in order:
        return None
    ends = R.season_ends(career, section)
    then = R.standings(career, section, [d for _, d in ends[:-1]])
    rows = [dict(season=s, place=t[team][0] if team in t else None, of=len(t)) for (s, _), t in zip(ends, then)]
    at = order.index(team)
    rate = {t: float(v) for t, v in zip(elo.team, elo.elo)}
    rows.append(dict(season=ends[-1][0], place=at + 1, of=len(order)))
    gap = lambda a, b: abs(round(rate[a]) - round(rate[b]))   # noqa: E731
    return dict(section=section, rows=rows, place=at + 1, of=len(order), above=None if not at else dict(team=order[at - 1], points=gap(order[at - 1], team)),
                below=None if at + 1 == len(order) else dict(team=order[at + 1], points=gap(team, order[at + 1])))


# --------------------------------------------------------------------------- 21H · this season against last
def two_seasons(career, sections: list[str], team: str, now_ids, before_ids, top: int = 6) -> dict[str, list[dict]]:
    """{"bat", "bowl"}: the side's batters with the most runs (bowlers, wickets) this season, each beside their season before: player, now, before, and the
    innings of each. Batters and all-rounders by runs, bowlers and all-rounders by wickets (whatfor)."""
    out = {}
    for job, d, what in (("bat", career.batting[career.batting.did_bat], "runs"), ("bowl", career.bowling[career.bowling.balls > 0], "wickets")):
        can = WF.who(career, sections, job)
        d = d[(d.team == team) & d.player.isin(can)]
        g = [d[d.match_id.isin(set(ids))].groupby("player")[what].agg(["sum", "size"]) for ids in (now_ids, before_ids)]
        j = g[0].join(g[1].add_suffix("_before"), how="left").fillna(0).astype(int).reset_index().sort_values(["sum", "size", "player"], ascending=[False, True, True])
        out[job] = [dict(player=r.player, now=int(r.sum_), before=int(r.sum_before), innings=int(r.size_), innings_before=int(r.size_before))
                    for r in j.rename(columns={"sum": "sum_", "size": "size_"}).head(top).itertuples()]
    return out


# --------------------------------------------------------------------------- 22E · batting depth: the eleven steps
def steps(career, parts: list[tuple[str, list]], team: str) -> pd.DataFrame:
    """What each place in the batting order gives the side: position, share (of its runs off the bat, %), usual (the average side's share there, each competition's
    own by the runs this side made in it), average and usual_average (runs for every time out; one competition), index (the average as a % of
    the usual one, in the same mix of competitions) and innings."""
    each = []
    for sec, ids in parts:
        b = career.batting[career.batting.match_id.isin(set(ids)) & career.batting.did_bat & career.batting.position.between(1, 11)]
        if b.empty or team not in set(b.team):
            continue
        g = b.assign(outs=b.out.astype(int)).groupby(["team", "position"]).agg(runs=("runs", "sum"), outs=("outs", "sum"), n=("runs", "size"))
        made = g.runs.groupby(level="team").sum()
        made = made[made > 0]
        share = (g.runs.unstack("position").reindex(index=made.index, columns=range(1, 12)).fillna(0)).div(made, axis=0) * 100
        every = g.groupby(level="position")[["runs", "outs"]].sum().reindex(range(1, 12)).fillna(0)
        mine = g.loc[team].reindex(range(1, 12)).fillna(0)
        per = every.runs / every.outs.where(every.outs > 0)
        each.append(pd.DataFrame(dict(runs=mine.runs, outs=mine.outs, n=mine.n, due=mine.outs * per, weight=float(made.get(team, 0)), usual=share.mean(), usual_average=per)))
    if not each:
        return pd.DataFrame(columns=["position", "share", "usual", "average", "usual_average", "index", "innings"])
    d = pd.concat(each)
    d["w"] = d.usual * d.weight
    t = d.groupby(level=0)[["runs", "outs", "n", "due", "w", "weight"]].sum()
    out = pd.DataFrame(dict(position=t.index, share=t.runs / max(t.runs.sum(), 1) * 100, usual=t.w / t.weight, average=t.runs / t.outs.where(t.outs > 0), index=t.runs / t.due.where(t.due > 0) * 100, innings=t.n.astype(int)))
    out["usual_average"] = each[0].usual_average.to_numpy() if len(each) == 1 else float("nan")
    return out.reset_index(drop=True)[["position", "share", "usual", "average", "usual_average", "index", "innings"]]

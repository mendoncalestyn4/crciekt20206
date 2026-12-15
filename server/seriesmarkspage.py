"""Seasons · Series marks (the owner's request of 15 December): every series or tournament played, saved, with every
player's mark out of 10 for it (both sides, best first, each with what they did and their best match), the team of the
series from both sides, and who improved most since their last series in the format. Picked like Honours: whose
series (all, international, franchise, domestic), the competition, then the series (newest first); it opens on your
team's latest series."""

from __future__ import annotations

import pandas as pd

from ccstats import competitions as CO
from ccstats import marks as MK

from . import styleguide as SG
from .cache import kept

IMPROVED = 1.5      # a rise of at least this much on their last series in the format to be "most improved"


def page(career, q: dict, mine: list[str]) -> dict:
    s = kept(career, ("series_marks_all",), lambda: MK.series_marks(career))
    out: dict = dict(groups=[], group="", comps=[], comp="", series=[], pick="", none="")
    if s.empty:
        out["none"] = ("No series has been played yet. Each series or tournament is marked here once its first match is "
                       "played, and kept: every player's mark out of 10, both sides.")
        return SG.clean(out)
    m = career.matches
    level = {**m.groupby("section")["level"].first().to_dict(), **m.groupby("event")["level"].first().to_dict()}
    sec_of = m.assign(series=MK.series_key(m)).groupby("series").section.first()
    s = s.assign(section=s.series.map(sec_of).fillna(""), group=lambda x: x.section.map(level).fillna(""))
    there = [g for g in (CO.INTERNATIONAL, CO.FRANCHISE, CO.DOMESTIC) if g in set(s.group)]
    groups = ["All"] + there
    # (opens on the group and competition of your team's latest series, else international)
    latest_mine = s[s.team.isin(mine)].sort_values("end").tail(1)
    group = q.get("group") if q.get("group") in groups else (
        latest_mine.group.iloc[0] if len(latest_mine) and latest_mine.group.iloc[0] in groups else (there[0] if there else "All"))
    g = s if group == "All" else s[s.group == group]
    comps = CO.ordered(m, g.section.unique())
    comp = q.get("comp") if q.get("comp") in comps else (
        latest_mine.section.iloc[0] if len(latest_mine) and latest_mine.section.iloc[0] in comps and not q.get("group") else "")
    if comp:
        g = g[g.section == comp]
    one = g.groupby("series").agg(label=("label", "first"), start=("start", "min"), end=("end", "max"),
                                  teams=("team", lambda t: sorted(set(t)))).reset_index().sort_values("end", ascending=False)
    series = [dict(v=r.series, label=f"{r.label} · {' v '.join(r.teams) if len(r.teams) <= 2 else f'{len(r.teams)} teams'}",
                   mine=bool(set(r.teams) & set(mine))) for r in one.itertuples()]
    pick = q.get("series") if q.get("series") in set(one.series) else (
        next((x["v"] for x in series if x["mine"]), series[0]["v"] if series else ""))
    out.update(groups=groups if len(there) > 1 else [], group=group, comps=comps, comp=comp, series=series, pick=pick)
    if not pick:
        out["none"] = "No series here yet."
        return SG.clean(out)
    out["body"] = kept(career, ("series_marks_page", pick, tuple(mine)), lambda: _one(career, s, pick, mine))
    return SG.clean(out)


def _one(career, s: pd.DataFrame, pick: str, mine: list[str]) -> dict:
    x = s[s.series == pick].copy()
    teams = sorted(x.team.unique(), key=lambda t: (t not in mine, t))
    sides = []
    for t in teams:
        p = x[x.team == t].sort_values("rank")
        sides.append(dict(team=t, mine=t in mine, rows=[dict(
            player=r.player, mark=float(r.mark), said=MK.said(r.mark), games=int(r.games), line=r.line, best=r.best,
            best_match=r.best_match, rank=int(r["rank"]), of=int(r["of"])) for _, r in p.iterrows()]))
    return dict(label=x.label.iloc[0], format=x.format.iloc[0], start=str(pd.Timestamp(x.start.min()).date()),
                end=str(pd.Timestamp(x.end.max()).date()), sides=sides, team=_team_of(x),
                improved=_improved(s, x), note=MARKS_NOTE)


def _team_of(x: pd.DataFrame) -> list[dict]:
    """The team of the series from both sides: the six best batters, the four best bowlers and the best of the rest
    (an all-rounder's mark counts for both), each with their mark and what they did."""
    bat = x[(x.runs > 0) | (x.outs > 0)]
    bowl = x[x.balls_bowled > 0]
    batters = bat[(bat.balls_bowled == 0) | (bat.runs >= bat.wickets * 20)].sort_values("mark", ascending=False).head(6)
    bowlers = bowl[bowl.wickets > 0].pipe(lambda b: b[~b.set_index(["player", "team"]).index.isin(
        batters.set_index(["player", "team"]).index)]).sort_values("mark", ascending=False).head(4)
    taken = set(zip(batters.player, batters.team)) | set(zip(bowlers.player, bowlers.team))
    rest = x[[(p, t) not in taken for p, t in zip(x.player, x.team)]].sort_values("mark", ascending=False).head(11 - len(taken))
    xi = pd.concat([batters.assign(role="Batter"), rest.assign(role="All-rounder"), bowlers.assign(role="Bowler")])
    return [dict(player=r.player, team=r.team, role=r.role, said=MK.said(r.mark), line=r.line) for r in xi.itertuples()]


def _improved(s: pd.DataFrame, x: pd.DataFrame) -> dict | None:
    """Who rose most on their own last series in the same format (a rise of 1.5 or more)."""
    best = None
    for r in x.itertuples():
        before = s[(s.player == r.player) & (s.team == r.team) & (s.format == r.format) & (s.end < r.start)]
        if before.empty:
            continue
        prev = before.sort_values("end").iloc[-1]
        rise = float(r.mark) - float(prev.mark)
        if rise >= IMPROVED and (best is None or rise > best["rise"]):
            best = dict(player=r.player, team=r.team, rise=round(rise, 1), now=MK.said(r.mark), before=MK.said(prev.mark),
                        before_label=prev.label)
    return best


MARKS_NOTE = ("Every player's mark out of 10 for the series: each match is measured against the match itself (a share "
              "of the runs and wickets in it, the speed in white-ball cricket), a wicket is worth more for a top-order or "
              "set batter and for ending a big stand, runs count for more when the rest of the side failed, and a win "
              "(a close one more) lifts what helped. Ranked against every player's series in the same format: 5.5 is a "
              "usual series, 8 about the best in seven, 10 the very best; one match can give at most 8.5 and two 9.3.")

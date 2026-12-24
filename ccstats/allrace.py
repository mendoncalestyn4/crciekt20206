"""The great race (round 9, N16; the owner's pick of 23 December): the all-time run-scorers or wicket-takers of a
competition, season by season (month by month while there's only one season), so you can watch who overtook whom."""

from __future__ import annotations

import pandas as pd

TOP = 10             # bars shown at a time


def race(career, section, what: str = "runs", team: str = "", top: int = TOP) -> dict:
    """{steps: [labels], by ("season"/"month"), players: [{player, team, v: [total after each step]}] (everybody in the top
    `top` after any step), leaders: [{step, player, value}] (each time the lead changed hands), top}. Equal totals: the one
    who got there first stays ahead."""
    m = career.matches
    secs = [section] if isinstance(section, str) else list(section)
    m = m[m.section.isin(secs)]
    d = career.batting[career.batting.did_bat] if what == "runs" else career.bowling
    d = d[d.match_id.isin(set(m.match_id))]
    if team:
        d = d[d.team == team]
    out = dict(steps=[], by="season", players=[], leaders=[], top=top)
    if d.empty:
        return out
    info = m.set_index("match_id")
    if len(secs) == 1:
        step = d.match_id.map(info.season).astype(str)
        order = info.assign(_s=info.season.astype(str)).groupby("_s").date.min().sort_values(kind="stable")
    else:                       # several together: April to March, as everywhere formats are ticked together
        from .seasonal import april_seasons
        y = april_seasons(m)
        step = d.match_id.map(y).map(lambda v: f"{int(v)}–{(int(v) + 1) % 100:02d}")
        order = info.assign(_s=y.map(lambda v: f"{int(v)}–{(int(v) + 1) % 100:02d}")).groupby("_s").date.min().sort_values(kind="stable")
    if len(order) < 2:
        month = info.date.dt.to_period("M")
        step = d.match_id.map(month)
        order = pd.Series({p: p.start_time for p in sorted(month.unique())})
        label = {p: f"{p.start_time:%b %Y}" for p in order.index}
        out["by"] = "month"
    else:
        label = {s: str(s) for s in order.index}
    per = d.assign(_s=step).groupby(["player", "_s"])[what].sum().unstack(fill_value=0).reindex(columns=list(order.index), fill_value=0)
    tot = per.cumsum(axis=1)
    # who is ahead when level: whoever had it first (their total a step earlier, and so on back)
    keep: set = set()
    lead = None
    places = {}
    for k, s in enumerate(tot.columns):
        now = tot[s]
        now = now[now > 0]
        if now.empty:
            continue
        back = tot[tot.columns[k - 1]].reindex(now.index) if k else now * 0
        ranked = pd.DataFrame(dict(v=now, b=back)).sort_values(["v", "b"], ascending=False, kind="stable")
        keep |= set(ranked.index[:top])
        places[k] = list(ranked.index[:top])
        first = ranked.index[0]
        if first != lead:
            out["leaders"].append(dict(step=k, label=label[s], player=first, value=int(ranked.v.iloc[0]), passed=lead or ""))
            lead = first
    last_team = d.assign(_d=d.match_id.map(info.date)).sort_values("_d", kind="stable").groupby("player").team.last()
    order_ = sorted(keep, key=lambda p: (-tot.loc[p].iloc[-1], p))
    out["steps"] = [label[s] for s in tot.columns]
    out["players"] = [dict(player=p, team=str(last_team[p]), v=[int(x) for x in tot.loc[p]]) for p in order_]
    out["places"] = [places.get(k, []) for k in range(len(tot.columns))]
    return out

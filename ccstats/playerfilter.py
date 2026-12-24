"""A player's record in the matches you pick (your request of 1 December): any opponents and any series, ticked
together, with a way back to everything.

A "series" is either a bilateral series (England v Australia, the 2035 Tests) or a tournament or league in one season
(the ODI World Cup 2035, the IPL 2036). With series ticked, those matches are the ones counted (whatever competition
or season the page is on); with none, the page's own competitions and season are. Opponents ticked narrow either to
the games against those sides."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .bygroup import at_matches, of_player

SERIES, EVENT = "s:", "e:"


def _mine(career, player: str) -> pd.DataFrame:
    """The player's matches, with his team and the opponent in each, the earliest first."""
    b = of_player(career, "batting", player)[["match_id", "team", "opposition"]]
    w = of_player(career, "bowling", player)[["match_id", "team", "opposition"]]
    me = pd.concat([b, w]).drop_duplicates("match_id")
    d = career.matches.iloc[at_matches(career, me.match_id)]
    return d.assign(team=me.team.to_numpy(), opposition=me.opposition.to_numpy()).sort_values(["date", "match_id"]).reset_index(drop=True)


def series_key(r) -> str:
    # (never "|": that joins the series ticked in the page's address; a tournament was split in two by it)
    return f"{SERIES}{r.series_id}" if r.series_id else f"{EVENT}{r.event}~{r.season}"


def options(career, player: str) -> dict:
    """{"series": [{key, label, matches}], "opponents": [team]} the player can pick, newest series first."""
    me = _mine(career, player)
    if me.empty:
        return dict(series=[], opponents=[])
    rows: dict = {}
    for sid, event, season, home, away, section, date in zip(*(me[c].tolist() for c in ("series_id", "event", "season", "home", "away", "section", "date"))):
        key = f"{SERIES}{sid}" if sid else f"{EVENT}{event}~{season}"
        r = rows.get(key)
        if r is None:           # (their matches come the earliest first: the first one names it)
            r = rows[key] = dict(key=key, label=f"{' v '.join(sorted({home, away}))} · {section} {date:%Y}" if sid else f"{event} {season}", matches=0, last=date)
        r["matches"] += 1
        r["last"] = max(r["last"], date)
    rows = sorted(rows.values(), key=lambda x: (x["last"], x["label"]), reverse=True)
    opps = me.opposition.value_counts()
    return dict(series=[dict(key=r["key"], label=r["label"], matches=r["matches"]) for r in rows],
                opponents=sorted(opps.index, key=lambda t: (-opps[t], t)))


def match_ids(career, player: str, series: list[str], opponents: list[str], sections: list[str], season: str = "",
              season_of=None) -> pd.Index:
    """The player's matches the picks leave: in the series ticked (else the page's competitions and season), against
    the opponents ticked (else anyone). `season_of` maps a match to its April-to-March year label when several
    competitions are ticked together (as the page shows seasons then)."""
    me = _mine(career, player)
    if me.empty:
        return pd.Index([])
    if series:
        keys = pd.Series([series_key(r) for r in me.itertuples()], index=me.index)
        me = me[keys.isin(set(series))]
    else:
        me = me[me.section.isin(sections)]
        if season:
            labels = me.match_id.map(season_of) if season_of is not None else me.season.astype(str)
            me = me[labels == season]
    if opponents:
        me = me[me.opposition.isin(set(opponents))]
    return pd.Index(me.match_id)


def _bat(b: pd.DataFrame) -> dict | None:
    b = b[b.did_bat]
    if b.empty:
        return None
    outs, balls, runs = int(b.out.sum()), int(b.balls.sum()), int(b.runs.sum())
    hi = b.sort_values(["runs", "out"], ascending=[False, True]).iloc[0]
    return dict(innings=len(b), not_outs=len(b) - outs, runs=runs, balls=balls,
                high=f"{int(hi.runs)}{'' if hi.out else '*'}", average=runs / outs if outs else None,
                strike_rate=runs / balls * 100 if balls else None, fifties=int(((b.runs >= 50) & (b.runs < 100)).sum()),
                hundreds=int((b.runs >= 100).sum()), fours=int(b.fours.sum()), sixes=int(b.sixes.sum()),
                bdry_balls_pct=(b.fours.sum() + b.sixes.sum()) / balls * 100 if balls else None)


def _bowl(w: pd.DataFrame) -> dict | None:
    w = w[w.balls > 0]
    if w.empty:
        return None
    wk, balls, runs = int(w.wickets.sum()), int(w.balls.sum()), int(w.runs.sum())
    best = w.sort_values(["wickets", "runs"], ascending=[False, True]).iloc[0]
    return dict(innings=len(w), balls=balls, runs=runs, wickets=wk, best=f"{int(best.wickets)}/{int(best.runs)}",
                average=runs / wk if wk else None, economy=runs / balls * 6, strike_rate=balls / wk if wk else None,
                fives=int((w.wickets >= 5).sum()))


def record(career, player: str, ids) -> dict:
    """His batting and bowling in these matches, each series and each opponent on its own, and every innings."""
    ids = pd.Index(ids)
    b = of_player(career, "batting", player, ids)
    w = of_player(career, "bowling", player, ids)
    m = career.matches[career.matches.match_id.isin(ids)].set_index("match_id")
    key = {mid: series_key(r) for mid, r in zip(m.index, m.reset_index().itertuples())}
    labels = {x["key"]: x["label"] for x in options(career, player)["series"]}
    out = dict(matches=len(ids), batting=_bat(b), bowling=_bowl(w))

    def split(by) -> list[dict]:
        rows = []
        for k in dict.fromkeys(by(i) for i in m.sort_values("date", kind="stable").index):
            mids = [i for i in m.index if by(i) == k]
            rows.append(dict(what=k, matches=len(mids), batting=_bat(b[b.match_id.isin(mids)]),
                             bowling=_bowl(w[w.match_id.isin(mids)])))
        return rows
    opp = pd.concat([b[["match_id", "opposition"]], w[["match_id", "opposition"]]]).drop_duplicates("match_id").set_index("match_id").opposition
    out["series"] = [dict(r, what=labels.get(r["what"], r["what"])) for r in split(lambda i: key[i])]
    out["opponents"] = split(lambda i: opp.get(i, ""))
    games = []
    for mid, r in m.sort_values("date", kind="stable").iterrows():
        bb, ww = b[b.match_id == mid], w[(w.match_id == mid) & (w.balls > 0)]
        bats = [f"{int(x.runs)}{'' if x.out else '*'} ({int(x.balls)})" for x in bb[bb.did_bat].sort_values("innings_no", kind="stable").itertuples()]
        bowls = [f"{int(x.wickets)}/{int(x.runs)} ({x.balls // 6}.{x.balls % 6})" if x.balls % 6 else
                 f"{int(x.wickets)}/{int(x.runs)} ({x.balls // 6})" for x in ww.sort_values("innings_no", kind="stable").itertuples()]
        games.append(dict(id=mid, date=r.date, opponent=opp.get(mid, ""), series=labels.get(key[mid], ""),
                          batting=" & ".join(bats) or "–", bowling=" & ".join(bowls) or "–", result=r.result))
    out["games"] = games
    return out

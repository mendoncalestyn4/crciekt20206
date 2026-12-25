"""Questions about whole competitions, several of them counted together (the owner's rule of 23 December; together.py says how):
is this total enough, how scoring changes from year to year, who has got better and who is fading, how careers usually go, and
how each innings of a long match plays. Each competition is set against its own usual (its usual total, its usual innings, its
own year's average) and only then added up, so everything here is a share of the usual: 100% is the usual. Seasons are
April-to-March years (seasonal.april_seasons), a league or tournament whole in the year most of it is played in."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import arc as ARC
from . import insights as I
from . import teamplay as TP
from . import together as TG
from . import whatfor as WF
from .stats import Scope, player_tables

BAND = 10            # % of the usual total in one band
NEAR = 5             # and either side of the share asked about


def years(career, sections) -> pd.Series:
    """Match id -> the April-to-March year it belongs to ("2026–27")."""
    from .seasonal import april_seasons
    m = career.matches
    return april_seasons(m[m.section.isin(set(sections))]).map(lambda y: f"{int(y)}–{str(int(y) + 1)[2:]}")


# --------------------------------------------------------------------------- is this total enough?
def totals(career, ids) -> pd.DataFrame:
    """The first innings of every finished match (insights.first_innings) with its competition, `usual` (the average first-innings
    total of these matches there) and `share` (the total, as a % of it)."""
    each = [I.first_innings(career, own).assign(section=sec) for sec, own in TG.apart(career, ids)]
    each = [d.assign(usual=float(d.runs.mean())) for d in each if len(d) and d.runs.mean() > 0]
    d = pd.concat(each, ignore_index=True) if each else I.first_innings(career, []).assign(section="", usual=np.nan)
    return d.assign(share=d.runs / d.usual * 100)


def total_enough(d: pd.DataFrame) -> pd.DataFrame:
    """Win % batting first by band of the usual total: the columns of insights.total_enough. `d`: `totals`."""
    d = d[d.outcome != "tied"].assign(low=lambda x: (x.share // BAND * BAND).astype(int))
    g = d.groupby("low").outcome.value_counts().unstack(fill_value=0).reindex(columns=["won", "lost", "drawn", "tied"], fill_value=0)
    g["matches"] = g.sum(axis=1)
    g["win_pct"] = g.won / g.matches * 100
    g = g.reset_index()
    g["band"] = [f"{lo}–{lo + BAND - 1}%" for lo in g.low]
    return g[["band", "low", "matches", "won", "lost", "drawn", "tied", "win_pct"]]


def chance_with(d: pd.DataFrame, share: float) -> dict:
    """How sides batting first did with this share of the usual total or more, and with less (insights.chance_with)."""
    d = d[d.outcome != "tied"]
    f = lambda x: dict(matches=len(x), won=int((x.outcome == "won").sum()), pct=float((x.outcome == "won").mean() * 100) if len(x) else np.nan)   # noqa: E731
    return {"at_least": f(d[d.share >= share]), "below": f(d[d.share < share])}


def score_chances(career, ids, share: float, usual: dict, team: str = "") -> dict:
    """teamplay.score_chances with a share of the usual total of each competition (`usual`: {competition: runs}): the games whose
    first innings came within NEAR of it."""
    g = TP.games(career, ids)
    g = g[g.section.isin(set(usual))]
    if g.empty:
        return dict(band=0, n=0)
    near = g[(g.first_score / g.section.map(usual) * 100 - share).abs() <= NEAR]
    a, b = near[near.batted_first], near[~near.batted_first]
    if team:
        a, b = a[a.team == team], b[b.team == team]
    return dict(band=NEAR, kind="several", low=share - NEAR, high=share + NEAR, batting_first=TP.record(a), bowling_first=TP.record(b), matches=int(near.match_id.nunique()))


def par_by_strength(career, ids, d: pd.DataFrame) -> pd.DataFrame:
    """insights.par_by_strength by share of the usual total (bands twice as wide): the side bowling first in the stronger or the
    weaker half of its own competition."""
    from .analysis import team_strength
    m, d = career.matches.set_index("match_id"), d[d.outcome != "tied"]
    d = d.assign(opponent=[m.away[a] if m.home[a] == t else m.home[a] for a, t in zip(d.match_id, d.team)])
    each = []
    for sec, own in TG.apart(career, ids):
        x = d[d.section == sec]
        if x.empty:
            continue
        strength = team_strength(career, own)
        med = float(np.median(list(strength.values()))) if strength else 0
        each.append(x.assign(stronger=x.opponent.map(lambda t: strength.get(t, 0) > med)))
    if not each:
        return pd.DataFrame(columns=["band", "low", "stronger_n", "stronger_pct", "weaker_n", "weaker_pct"])
    d = pd.concat(each, ignore_index=True)
    size = BAND * 2
    d["low"] = (d.share // size * size).astype(int)
    pc = lambda x: (x.outcome == "won").mean() * 100 if len(x) else np.nan   # noqa: E731
    return pd.DataFrame([dict(band=f"{lo}–{lo + size - 1}%", low=lo, stronger_n=int(g.stronger.sum()), stronger_pct=pc(g[g.stronger]), weaker_n=int((~g.stronger).sum()), weaker_pct=pc(g[~g.stronger]))
                         for lo, g in d.groupby("low")])


# --------------------------------------------------------------------------- season by season
INDEXED = ("runs_per_wicket", "run_rate", "sixes_per_match", "boundary_pct", "first_innings_avg")


def by_year(career, sections) -> pd.DataFrame:
    """insights.by_season for several competitions, year by year: every measure as a share (%) of that competition's own average over
    all its years, the competitions of a year weighed by their matches. How often the side batting first won is the plain share
    of all the year's games with a winner."""
    m = career.matches[career.matches.section.isin(set(sections))]
    year = years(career, sections)
    m = m.assign(year=m.match_id.map(year))
    whole = {sec: I.season_row(career, g) for sec, g in m.groupby("section")}
    rows = []
    for y, g in m.groupby("year"):
        parts = [(len(x), I.season_row(career, x), whole[sec]) for sec, x in g.groupby("section")]
        r = dict(season=y, matches=len(g))
        for c in INDEXED:
            q = [(n, v[c] / w[c]) for n, v, w in parts if np.isfinite(v[c]) and np.isfinite(w[c]) and w[c]]
            r[c] = sum(n * x for n, x in q) / sum(n for n, _ in q) * 100 if q else np.nan
        f = I.first_innings(career, g.match_id)
        f = f[f.outcome.isin(["won", "lost"])]
        r["bat_first_win_pct"] = (f.outcome == "won").mean() * 100 if len(f) else np.nan
        rows.append(r)
    return pd.DataFrame(rows, columns=["season", "matches", *INDEXED, "bat_first_win_pct"]).sort_values("season", kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- every player, year by year
def player_years(career, sections) -> pd.DataFrame:
    """One row per player, job ("bat" / "bowl"), competition and year: innings, `value` (runs added, or runs saved, an innings against
    that year's usual there, as a % of a usual innings there), `wob` (how much one innings goes up and down there, in the same %:
    arc.wobble), teams, and `does` (whether they're in a side for it: whatfor.py)."""
    from .keep import on_career
    secs = tuple(dict.fromkeys(sections))

    def make():
        m = career.matches[career.matches.section.isin(set(secs))]
        year = years(career, secs)
        m = m.assign(year=m.match_id.map(year))
        rows, one = [], {sec: ARC.wobble(career, sec) for sec in secs if (m.section == sec).any()}
        for (sec, y), g in m.groupby(["section", "year"]):
            b, w, _, base = player_tables(career, Scope(sections=[sec], only=tuple(g.match_id)))
            w = w[w.innings > 0]
            for job, t, col, usual in (("bat", b[b.innings > 0], "runs_above_average", base.runs_per_innings), ("bowl", w, "runs_saved", w.runs.sum() / max(w.innings.sum(), 1))):
                if t.empty or not usual or not np.isfinite(usual):
                    continue
                rows.append(pd.DataFrame(dict(player=t.player, job=job, section=sec, year=y, innings=t.innings.astype(int), value=t[col] / t.innings / usual * 100,
                                              wob=one[sec][job] / usual * 100, teams=t.teams)))
        d = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["player", "job", "section", "year", "innings", "value", "wob", "teams"])
        who = {job: WF.who(career, secs, job) for job in ("bat", "bowl")}
        return d.assign(does=[p in who[j] for p, j in zip(d.player, d.job)])
    return on_career(career, ("player_years", secs), make)


def breakouts(career, sections, year: str, min_innings: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """insights.breakouts for several competitions: a player's year against their earlier years in the same competitions, weighed to
    where they played this year; now, before and jump in % of a usual innings. Also `fade` (how far a change must go
    to be more than luck over so many innings: arc.CLEAR) and `section` (where they played most this year)."""
    d = player_years(career, sections)
    out = []
    for job in ("bat", "bowl"):
        x = d[(d.job == job) & d.does]
        x = x.assign(v=x.value * x.innings)
        k = ["player", "section"]
        now = x[x.year == year].groupby(k).agg(n=("innings", "sum"), v=("v", "sum"), wob=("wob", "mean"), teams=("teams", "last"))
        old = x[x.year < year].groupby(k).agg(m=("innings", "sum"), u=("v", "sum"))
        j = now.join(old, how="inner").reset_index()
        if j.empty:
            out.append(pd.DataFrame(columns=["player", "now_innings", "now", "before_innings", "before", "jump", "teams", "fade", "section"]))
            continue
        j["e"], j["f"] = j.n * j.u / j.m, j.wob ** 2 * (j.n + j.n ** 2 / j.m)      # (luck's own size, squared, in this year's innings and in what the earlier ones say of them)
        g = j.groupby("player").agg(now_innings=("n", "sum"), v=("v", "sum"), before_innings=("m", "sum"), e=("e", "sum"), f=("f", "sum"),
                                    teams=("teams", lambda t: " / ".join(sorted({p for v in t for p in str(v).split(" / ")}))))
        g["now"], g["before"], g["fade"] = g.v / g.now_innings, g.e / g.now_innings, ARC.CLEAR * np.sqrt(g.f) / g.now_innings
        g["jump"] = g.now - g.before
        g["section"] = j.sort_values("n", ascending=False, kind="stable").drop_duplicates("player").set_index("player").section
        g = g[(g.now_innings >= min_innings) & (g.before_innings >= min_innings)]
        out.append(g.reset_index().sort_values(["jump", "player"], ascending=[False, True])[["player", "now_innings", "now", "before_innings", "before", "jump", "teams", "fade", "section"]].reset_index(drop=True))
    return out[0], out[1]


def arc_seasons(career, sections) -> pd.DataFrame:
    """arc.seasons for several competitions: one row per player, job and year, everything they played in it together (`value` in % of a
    usual innings), n counting the years they played at all, `luck` how far luck alone moves such a year's value (squared). Already
    playing when the career began: whoever was first seen in a competition's opening year."""
    d = player_years(career, sections)
    cols = ["player", "job", "season", "n", "innings", "value", "from_start", "teams", "luck"]
    if d.empty:
        return pd.DataFrame(columns=cols)
    opening = d.groupby("section").year.min()
    first = d.sort_values(["year", "innings"], ascending=[True, False]).drop_duplicates("player").set_index("player")
    old = first.year == first.section.map(opening)
    x = d[d.does].assign(v=lambda q: q.value * q.innings, c=lambda q: q.wob ** 2 * q.innings)
    g = x.groupby(["player", "job", "year"]).agg(innings=("innings", "sum"), v=("v", "sum"), c=("c", "sum"), teams=("teams", lambda t: " / ".join(sorted({p for v in t for p in str(v).split(" / ")})))).reset_index()
    g["value"], g["luck"] = g.v / g.innings, g.c / g.innings ** 2
    seen = d[["player", "year"]].drop_duplicates().sort_values(["player", "year"])
    seen["n"] = seen.groupby("player").cumcount() + 1
    g = g.merge(seen, on=["player", "year"]).rename(columns={"year": "season"})
    g["from_start"] = g.player.map(old).astype(bool)
    return g[cols].sort_values(["player", "job", "n"]).reset_index(drop=True)


# --------------------------------------------------------------------------- innings by innings (multi-day cricket)
def innings_by_number(career, ids) -> pd.DataFrame:
    """teamplay.innings_by_number for several multi-day competitions: runs a wicket in the 1st, 2nd, 3rd and 4th innings as a share (%)
    of the usual there, each competition by the wickets that fell in it; the rest added up."""
    each = []
    for _, own in TG.apart(career, ids):
        d = TP.innings_by_number(career, own)
        inn = career.innings[career.innings.match_id.isin(set(own))]
        usual = inn.runs.sum() / max(inn.wickets.sum(), 1)
        if len(d) and usual:
            w = inn.groupby("innings_no").wickets.sum()
            each.append(d.assign(w=d.innings.map(w).astype(float), rel=d.runs_per_wicket / usual * 100, balls=d.innings.map(inn.groupby("innings_no").balls.sum()).astype(float)))
    if not each:
        return TP.innings_by_number(career, ids)
    d = pd.concat(each, ignore_index=True)
    rows = []
    for no, g in d.groupby("innings"):
        n, w, b = g.innings_played.sum(), g.w.sum(), g.balls.sum()
        rows.append(dict(innings=no, innings_played=int(n), runs_per_wicket=(g.rel * g.w).sum() / w if w else np.nan, average_total=(g.average_total * g.innings_played).sum() / n,
                         run_rate=(g.run_rate * g.balls).sum() / max(b, 1), all_out_pct=(g.all_out_pct * g.innings_played).sum() / n))
    return pd.DataFrame(rows, columns=["innings", "innings_played", "runs_per_wicket", "average_total", "run_rate", "all_out_pct"])

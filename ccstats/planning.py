"""Planning the season from your schedule: how hard each fixture is, the record you're heading for, conditions
where you're touring, who travels well, your history with an opponent (past series, form, streaks, records you
could break), a check of the schedule for mistakes, goals to aim at, and the forecasts made before each series
(kept, so you can see how they turned out).

Everything comes from the scorecards: the chances are the same ones the Opponent preview and series odds use
(Elo ratings; form, head to head and home ground only as far as they've added something to them in this career)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import fixtures as FX
from . import teamplay as TP
from .stats import begun_in, poss, rest_said, series_score
from .bygroup import of_match
from .stats import on_day

EASY, HARD = 60.0, 40.0  # your share of the decided results: 60% or more easy, 40% or less hard


def a_or_an(word: str) -> str:
    """'an ODI', 'a Test', 'a T20I'."""
    return ("an " if word[:1].upper() in "AEIO" or word.startswith("ODI") else "a ") + word


# --------------------------------------------------------------------------- the team's games, in played order
def team_games(career, team: str, fmt: str | None = None) -> pd.DataFrame:
    """One row per match the team played (in this format), from their side, in the order they were played."""
    from .records import by_played
    m = career.matches
    x = m[(m.home == team) | (m.away == team)]
    if fmt:
        x = x[x.format == fmt]
    g = TP.games(career, x.match_id)
    return by_played(career, g[g.team == team]).reset_index(drop=True)


def form(career, team: str, fmt: str, last: int = 5) -> list[str]:
    """W / L / D / T / NR for the side's last games in this format, oldest first."""
    return list(team_games(career, team, fmt).outcome.tail(last))


# --------------------------------------------------------------------------- 3 · how hard each fixture is
def level_of(win: float, lose: float) -> str:
    share = win / (win + lose) * 100 if win + lose > 0 else 50.0
    # (a hair's width of the computer's own arithmetic decided it for a side with exactly 60 in 100, 30 December)
    return "easy" if share >= EASY - 1e-9 else "hard" if share <= HARD + 1e-9 else "even"


def when_of(r) -> str:
    """'12 Jun' for a date you gave, 'about 12 Jun' worked out from a match near it, else 'Jun 2026'."""
    d = r.get("date") if isinstance(r.get("date"), str) else ""
    if d:
        return on_day(d, '%b')
    if str(r.get("estimated")) == "True" and pd.notna(r.get("anchor")):
        return f"about {on_day(r['anchor'], '%b')}"
    return FX.month_label(r.get("month") or "") or (f"{pd.Timestamp(r['anchor']):%b %Y}" if pd.notna(r.get("anchor"))
                                                     and pd.Timestamp(r["anchor"]).year < 2100 else "date to come")


def chances(career, tracked: pd.DataFrame, team: str) -> pd.DataFrame:
    """The team's fixtures still to come with a known opponent, in order, with the chance of each result and how
    hard it looks: easy (you win 60% or more of the decided results), even, or hard (40% or less)."""
    from . import winprob as WP
    from .ahead import _section
    cols = ["series", "opponent", "format", "no", "venue", "anchor", "status", "win", "draw", "lose", "level", "when", "section"]
    if tracked is None or tracked.empty:
        return pd.DataFrame(columns=cols)
    t = tracked[(tracked.team == team) & tracked.status.isin(["next", "to come"])
                & (tracked.opponent.astype(object).fillna("") != "")].sort_values(["anchor", "no"])
    rows, memo = [], {}
    for _, r in t.iterrows():
        venue = r["venue"] if r["venue"] in ("home", "away") else "neutral"
        key = (r["format"], r["opponent"], venue)
        if key not in memo:
            ids = FX.format_ids(career, team, r["format"])
            memo[key] = WP.predict(career, ids, team, r["opponent"], venue) if len(ids) else None
        p = memo[key]
        if p is None:
            continue
        rows.append(dict(series=r["series"], opponent=r["opponent"], format=r["format"], no=r["no"], venue=r["venue"],
                         anchor=r["anchor"], status=r["status"], win=p["win"], draw=p["draw"], lose=p["lose"],
                         level=level_of(p["win"], p["lose"]), when=when_of(r), section=_section(career, team, r)))
    return pd.DataFrame(rows, columns=cols)


USUAL = 20      # matches in the format whose results say how a side usually goes, for a match with no opponent yet


def coming(career, tracked: pd.DataFrame, team: str, fmt: str | None = None) -> pd.DataFrame:
    """Every match of the side still to come in its schedule, soonest first, with the chance of each result: `chances` for a known opponent, and for a
    tournament's matches with no opponent yet the side's usual there (its last USUAL matches in the format, a no result left out):
    format, opponent ("" when not known), venue, anchor, win, draw, lose (%), known, series, section (the competition it counts in)."""
    from .ahead import _section
    cols = ["format", "opponent", "venue", "anchor", "win", "draw", "lose", "known", "series", "section"]
    if tracked is None or tracked.empty:
        return pd.DataFrame(columns=cols)
    ch = chances(career, tracked, team).assign(known=True)
    t = tracked[(tracked.team == team) & tracked.status.isin(["next", "to come"]) & (tracked.opponent.astype(object).fillna("") == "")]
    rows = []
    for _, r in t.iterrows():
        g = team_games(career, team, r["format"])
        o = list(g.outcome[g.outcome != "NR"].tail(USUAL))
        # (a tie is half of each; from the counts, never from what's left of 100: that came to a hair under nought, "on course for about -0 wins")
        w, d, lo = (100 * (o.count(k) + (o.count("T") / 2 if k != "D" else 0)) / len(o) for k in ("W", "D", "L")) if o else (50.0, 0.0, 50.0)
        n = r.get("games_left")
        rows += [dict(format=r["format"], opponent="", venue=r["venue"], anchor=r["anchor"], win=w, draw=d, lose=lo, known=False, series=r["series"], section=_section(career, team, r))] * (int(n) if pd.notna(n) and n else 1)
    d = pd.concat([x for x in (ch[cols], pd.DataFrame(rows, columns=cols)) if len(x)], ignore_index=True) if len(ch) or rows else pd.DataFrame(columns=cols)
    d = d[d.format == fmt] if fmt else d
    return d.sort_values("anchor", kind="stable").reset_index(drop=True)


def in_season(d: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, today: pd.Timestamp) -> pd.DataFrame:
    """The rows (`anchor`) between start and end; one with no date yet counts when that is the season being played (`today`: the career's latest day). A season that's over has
    nothing to come, whatever the schedule never crossed off ("7 left" of a year long gone, for a side the career has moved on from, 31 December)."""
    if d.empty or end <= today:
        return d.iloc[0:0]
    now = start <= today
    undated = d.anchor.map(lambda x: pd.isna(x) or x.year >= 2200).astype(bool)
    return d[((d.anchor >= start) & (d.anchor < end)) | (undated & now)]


def toughest_run(ch: pd.DataFrame, k: int = 3) -> dict | None:
    """The k fixtures in a row (in order) with the lowest average share of wins: the hardest stretch to come."""
    if len(ch) < k:
        return None
    share = (ch.win / (ch.win + ch.lose).replace(0, np.nan) * 100).fillna(50.0).to_numpy()
    means = [share[i:i + k].mean() for i in range(len(ch) - k + 1)]
    i = int(np.argmin(means))
    part = ch.iloc[i:i + k]
    return dict(rows=part, share=float(means[i]), hard=int((part.level == "hard").sum()),
                start=part.anchor.iloc[0], end=part.anchor.iloc[-1])


# --------------------------------------------------------------------------- 4 · the record you're heading for
def _wins_spread(ps: list[float]) -> np.ndarray:
    """Chance of 0..n wins from games won with these chances (one after another, each on its own)."""
    dist = np.zeros(len(ps) + 1)
    dist[0] = 1.0
    for p in ps:
        dist[1:] = dist[1:] * (1 - p) + dist[:-1] * p
        dist[0] *= 1 - p
    return dist


def projection(career, tracked: pd.DataFrame, team: str, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    """The team's record so far between start and end (a season: April to March), plus what the fixtures still
    to come in it add on average: expected wins, defeats and draws, and the likely range of wins (8 times in 10
    the final number is inside it). Tournament games with no opponent yet count at the side's usual in the format (`coming`;
    how many: `unknown`)."""
    g = team_games(career, team)
    g = g[(g.date >= start) & (g.date < end)]
    now = {k: int((g.outcome == k).sum()) for k in ("W", "L", "D", "T", "NR")}
    today = career.matches.date.max()          # (one with no month yet counts in the season being played, as in your goals: 30 December)
    ch, every = in_season(chances(career, tracked, team), start, end, today), in_season(coming(career, tracked, team), start, end, today)
    pw = list(every.win / 100) if len(every) else []
    dist = _wins_spread(pw)
    cum = np.cumsum(dist)
    lo = int(np.searchsorted(cum, 0.1)) if len(pw) else 0
    hi = int(np.searchsorted(cum, 0.9)) if len(pw) else 0
    more = lambda d, k: float(d[k].sum() / 100) if len(d) else 0.0   # noqa: E731
    by_fmt = {}
    for fmt in sorted(set(g.format) | (set(every.format) if len(every) else set())):
        gf = g[g.format == fmt]
        cf = every[every.format == fmt] if len(every) else every
        by_fmt[fmt] = dict(won=int((gf.outcome == "W").sum()), lost=int((gf.outcome == "L").sum()),
                           drawn=int((gf.outcome == "D").sum()), left=len(cf),
                           exp_won=int((gf.outcome == "W").sum()) + more(cf, "win"), exp_lost=int((gf.outcome == "L").sum()) + more(cf, "lose"),
                           exp_drawn=int((gf.outcome == "D").sum()) + more(cf, "draw"))
    return dict(now=now, played=len(g), left=len(ch), unknown=len(every) - len(ch),
                exp_won=now["W"] + more(every, "win"), exp_lost=now["L"] + more(every, "lose"), exp_drawn=now["D"] + more(every, "draw"),
                low=now["W"] + lo, high=now["W"] + hi, by_format=by_fmt, chances=ch)


# --------------------------------------------------------------------------- 7 · conditions where you're going
def _played_in(career, games: pd.DataFrame, host: str) -> pd.Series:
    """Which of these games were played in the host's country: its home games, and the neutral games of tournaments
    it hosted (ccstats/hosts.py). Co-hosts ("South Africa & Zimbabwe"): every game played in any of them."""
    from .moments import host_of
    where = games.match_id.map(host_of(career)).fillna("")
    places = set(host.split(" & ")) | {host}
    return where.isin(places) | where.map(lambda w: bool(w) and bool(set(w.split(" & ")) & places))


def conditions(career, host: str, fmt: str, min_games: int = 3) -> dict | None:
    """What cricket is like in the host's country in this format (their home games, not neutral ones), next to
    the format as a whole: the average first-innings score, how often batting first wins, runs per wicket and, in
    multi-day cricket, how often it's a draw. None if fewer than min_games there."""
    m = career.matches
    allg = m[m.format == fmt]
    there = allg[_played_in(career, allg, host)]
    if len(there) < min_games:
        return None

    def stats(ids):
        g = TP.games(career, ids)
        first = g[g.batted_first]
        rec = TP.record(first)
        inn = begun_in(career)[begun_in(career).match_id.isin(ids)]
        wk = inn.wickets.sum()
        multi = TP.is_multi(g) if len(g) else False
        return dict(games=len(ids), won_first=rec["won"], won_second=rec["lost"], first=float(first.first_score.mean()) if len(first) else np.nan,
                    bat_first_win=rec["win_pct"], runs_per_wicket=float(inn.runs.sum() / wk) if wk else np.nan,
                    draws=float((first.outcome == "D").mean() * 100) if multi and len(first) else np.nan, multi=multi)
    return dict(host=host, format=fmt, there=stats(there.match_id), everywhere=stats(allg.match_id))


# --------------------------------------------------------------------------- 8 · who travels well
def travellers(career, team: str, fmt: str, host: str | None = None, min_inns: int = 5, min_balls: int = 120) -> dict:
    """The side's players at home and away in this format (or, with host, in that country against everywhere
    else): batting average and bowling average in each, and the difference. Only players with enough of both (five innings each: under that nothing is said of anybody)."""
    m = career.matches
    mine = m[(m.format == fmt) & ((m.home == team) | (m.away == team))]
    if host and host != team:
        away_ids = set(mine[_played_in(career, mine, host)].match_id)
        label = f"in {host}"
    else:
        away_ids = set(mine[(mine.away == team) & ~mine.neutral].match_id)
        label = "away"
    home_ids = set(mine[(mine.home == team) & ~mine.neutral].match_id) if not host or host == team else \
        set(mine.match_id) - away_ids
    bat = career.batting[career.batting.match_id.isin(mine.match_id) & (career.batting.team == team)
                         & career.batting.did_bat]
    bowl = career.bowling[career.bowling.match_id.isin(mine.match_id) & (career.bowling.team == team)]

    def bat_side(ids):
        b = bat[bat.match_id.isin(ids)].groupby("player").agg(inns=("runs", "size"), runs=("runs", "sum"),
                                                                outs=("out", "sum"))
        b["avg"] = b.runs / b.outs.replace(0, np.nan)
        return b

    def bowl_side(ids):
        w = bowl[bowl.match_id.isin(ids)].groupby("player").agg(balls=("balls", "sum"), runs=("runs", "sum"),
                                                                 wkts=("wickets", "sum"))
        w["avg"] = w.runs / w.wkts.replace(0, np.nan)
        return w
    bh, ba = bat_side(home_ids), bat_side(away_ids)
    b = bh.merge(ba, left_index=True, right_index=True, suffixes=("_home", "_away"), how="inner")
    b = b[(b.inns_home >= min_inns) & (b.inns_away >= min_inns)].copy()
    b["diff"] = b.avg_away - b.avg_home
    wh, wa = bowl_side(home_ids), bowl_side(away_ids)
    w = wh.merge(wa, left_index=True, right_index=True, suffixes=("_home", "_away"), how="inner")
    w = w[(w.balls_home >= min_balls) & (w.balls_away >= min_balls)].copy()
    w["diff"] = w.avg_home - w.avg_away  # positive: cheaper wickets away, so better on the road
    return dict(label=label, bat=b.reset_index().sort_values("diff", ascending=False, kind="stable"),
                bowl=w.reset_index().sort_values("diff", ascending=False, kind="stable"), away_games=len(away_ids),
                home_games=len(home_ids))


# --------------------------------------------------------------------------- 12 · past series with them
def series_history(career, team: str, opp: str, fmt: str) -> dict:
    """Every series the two have played in this format, oldest first ("won 2–1 at home", with the season), and
    the team's record in series in the opponent's country."""
    m = career.matches
    x = m[(m.format == fmt) & (((m.home == team) & (m.away == opp)) | ((m.home == opp) & (m.away == team)))]
    rows = []
    mine = m[(m.format == fmt) & ((m.home == team) | (m.away == team))]
    last = mine.date.max()
    for sid, g in x.groupby(x.series_id.where(x.series_id != "", x.match_id), sort=False):
        g = g.sort_values("date", kind="stable")
        w, lo, d = series_score(g, team)
        first = g.iloc[0]
        venue = "neutral" if first.neutral else ("home" if first.home == team else "away")
        length = int(pd.to_numeric(g.series_length, errors="coerce").max()) if \
            pd.to_numeric(g.series_length, errors="coerce").notna().any() else len(g)
        # (one short of a card is under way only while the side has played nothing else in the format since: a series of years ago with a card missing stayed "under way")
        on = g.date.max() == last and set(mine[mine.date == last].match_id) <= set(g.match_id)
        result = ("under way" if on and len(g) < length and max(w, lo) <= length // 2 else
                  "won" if w > lo else "lost" if lo > w else "drawn")
        score = f"{w}–{lo}" + (f" ({rest_said(g)})" if d else "")
        rows.append(dict(series_id=sid, start=first.date, season=first.season, venue=venue, games=len(g), won=w,
                         lost=lo, other=d, result=result, score=score))
    rows.sort(key=lambda r: r["start"])
    away = [r for r in rows if r["venue"] == "away" and r["result"] != "under way"]
    return dict(rows=rows, won=sum(r["result"] == "won" for r in rows), lost=sum(r["result"] == "lost" for r in rows),
                drawn=sum(r["result"] == "drawn" for r in rows),
                away=dict(series=len(away), won=sum(r["result"] == "won" for r in away)))


# --------------------------------------------------------------------------- 14 · favourite opponents, bogey teams
def rivalry(career, team: str, opp: str, fmt: str | None = None, min_decided: int = 3) -> dict | None:
    """'favourite' when you've won 70% or more of the decided games against them, 'bogey' at 30% or less (at
    least min_decided decided games); with the record."""
    g = team_games(career, team, fmt)
    g = g[g.opponent == opp]
    rec = TP.record(g) if len(g) else None
    if not rec or rec["decided"] < min_decided or not np.isfinite(rec["win_pct"]):
        return None
    kind = "favourite" if rec["win_pct"] >= 70 else "bogey" if rec["win_pct"] <= 30 else None
    return dict(kind=kind, record=rec, text=TP.wdl(rec)) if kind else None


# --------------------------------------------------------------------------- 15 · streaks on the line
def _run(outcomes: list[str], ok) -> int:
    n = 0
    for o in reversed(outcomes):
        if o in ("NR",):
            continue
        if not ok(o):
            break
        n += 1
    return n


def streaks(career, team: str, opp: str, fmt: str, venue: str = "") -> list[str]:
    """The runs going into the next game: wins or defeats in a row in this format, unbeaten at home (or away),
    and the last few results against this opponent."""
    g = team_games(career, team, fmt)
    if g.empty:
        return []
    word = FX.plural(fmt, 2).split(" ", 1)[1]  # "ODIs", "Tests", "Hundred games"
    out = []
    o = list(g.outcome)
    w, lo = _run(o, lambda x: x == "W"), _run(o, lambda x: x == "L")
    unbeaten = _run(o, lambda x: x != "L")
    if w >= 3:
        out.append(f"🔥 {team} have won their last {w} {word}")
    elif lo >= 3:
        out.append(f"😬 {team} have lost their last {lo} {word}")
    elif unbeaten >= 5:
        out.append(f"🛡️ {team} are unbeaten in {unbeaten} {word}")
    if venue in ("home", "away"):
        gv = list(g[g.venue == venue].outcome)
        ub, lv = _run(gv, lambda x: x != "L"), _run(gv, lambda x: x == "L")
        where = "at home" if venue == "home" else "away"
        if ub >= 4:
            out.append(f"🏟️ unbeaten in {ub} {word} {where}")
        elif lv >= 3:
            out.append(f"🧳 lost the last {lv} {word} {where}")
    h = list(g[g.opponent == opp].outcome)
    hw, hl = _run(h, lambda x: x == "W"), _run(h, lambda x: x == "L")
    if hw >= 2:
        out.append(f"✅ won the last {hw} against {opp}")
    elif hl >= 2:
        out.append(f"⚠️ lost the last {hl} against {opp}")
    return out


# --------------------------------------------------------------------------- 16 · records in reach this series
def series_records(career, team: str, opp: str, fmt: str, games: int = 3) -> list[str]:
    """Series records in this format that a side could reach in this series: most runs and most wickets in one
    series (any teams), most in a series between these two, and each side's highest total against the other. With
    what the team's in-form player would need a game to get there."""
    m = career.matches
    x = m[(m.format == fmt) & (m.series_id != "")]
    if x.empty:
        return []
    out = []
    bat = career.batting[career.batting.match_id.isin(x.match_id)].merge(x[["match_id", "series_id"]], on="match_id")
    bowl = career.bowling[career.bowling.match_id.isin(x.match_id)].merge(x[["match_id", "series_id"]], on="match_id")
    runs = bat.groupby(["series_id", "player", "team"]).runs.sum().sort_values(ascending=False, kind="stable")
    wkts = bowl.groupby(["series_id", "player", "team"]).wickets.sum().sort_values(ascending=False, kind="stable")
    pair = x[((x.home == team) & (x.away == opp)) | ((x.home == opp) & (x.away == team))]
    pw = FX.players_to_watch(career, team, fmt)

    def to_beat(who, d, col, v, one) -> str:
        """What the side's in-form player would need in this series; nothing when it's more than anybody has ever managed (1,008 runs in a single match:
        the record of a long series isn't there to be broken in a short one)."""
        if not len(who) or not games:
            return ""
        need, most = (v + 1) / games, d.groupby(["match_id", "player"])[col].sum().max()
        if need > most:
            return ""
        n = f"{need:.0f}" if one == "run" or games == 1 else f"{need:.1f}"
        return f". {who.index[0]} would need " + (f"{n} {one}{'s' if n != '1' else ''} in the one game" if games == 1 else f"about {n} a game over the {games} games") + " to beat it."
    if len(runs):
        (_, p, t), v = runs.index[0], int(runs.iloc[0])
        out.append(f"🏏 Most runs in {a_or_an(fmt)} series: {v:,} by {p} ({t})" + to_beat(pw["bat"], bat, "runs", v, "run"))
    if len(wkts):
        (_, p, t), v = wkts.index[0], int(wkts.iloc[0])
        out.append(f"🎯 Most wickets in {a_or_an(fmt)} series: {v} by {p} ({t})" + to_beat(pw["bowl"], bowl, "wickets", v, "wicket"))
    if len(pair):
        rp = runs[runs.index.get_level_values(0).isin(pair.series_id)]
        if len(rp):
            (_, p, t), v = rp.index[0], int(rp.iloc[0])
            out.append(f"🤝 Most runs in {a_or_an(fmt)} series between {team} and {opp}: {v:,} by {p} ({t})")
        inn = begun_in(career)[begun_in(career).match_id.isin(m[(m.format == fmt) & (
            ((m.home == team) & (m.away == opp)) | ((m.home == opp) & (m.away == team)))].match_id)]
        for side, other in ((team, opp), (opp, team)):
            i = inn[inn.team == side]
            if len(i):
                top = i.sort_values("runs", ascending=False, kind="stable").iloc[0]
                out.append(f"📈 {poss(side)} highest {fmt} total against {other}: {int(top.runs):,}"
                           + ("" if top.all_out or top.wickets >= 10 else f"/{int(top.wickets)}"))
    return out


# --------------------------------------------------------------------------- 1 · check the schedule for mistakes
def check(career, fixtures: list[dict], tracked: pd.DataFrame, team: str) -> list[dict]:
    """Likely mistakes in what you added for this team, each with what to do about it:
    - the same series added twice (same opponent and format within a month)
    - two series on the same days (from the dates you gave)
    - a series whose time has gone with no scorecard, and the game played that opponent in that format at
      another time (it was put in the wrong month): move it there
    - a date before a match of the series that was already played (it's ignored)
    - a series put at the other venue (home / away) from what its scorecards show
    - a series put in with more matches than its scorecards say it has ("2nd ODI of 3")
    Each: dict(kind, series, text, fix) where fix is None or {"month": "YYYY-MM"} / {"venue": "home"} / {"n": 3} /
    {"delete": True} / {"clear_dates": True}."""
    items = FX.schedule_items(fixtures, team)
    out = []
    series_items = [it for it in items if it["kind"] == "series"]
    # the same series twice
    for i, a in enumerate(series_items):
        for b in series_items[i + 1:]:
            if a["opponent"] == b["opponent"] and a["format"] == b["format"] and a["month"] and b["month"]:
                gap = abs((pd.Timestamp(a["month"] + "-01") - pd.Timestamp(b["month"] + "-01")).days)
                if gap <= 31:
                    out.append(dict(kind="twice", series=b["series"],
                                    text=f"{b['series']} looks like {a['series']} added twice: delete one?",
                                    fix={"delete": True}))
    # two series on the same days (only dates you typed)
    spans = []
    for it in series_items:
        ds = [pd.Timestamp(d) for d in it.get("dates", []) if d]
        if ds:
            spans.append((min(ds), max(ds), it))
    for i, (a0, a1, a) in enumerate(spans):
        for b0, b1, b in spans[i + 1:]:
            if a0 <= b1 and b0 <= a1:
                out.append(dict(kind="overlap", series=b["series"],
                                text=f"{a['series']} and {b['series']} have dates on the same days "
                                     f"({on_day(max(a0, b0), '%b')}–{on_day(min(a1, b1), '%b')}): change one of them?", fix=None))
    if tracked is None or tracked.empty:
        return out
    mine = tracked[tracked.team == team]
    auto = mine[mine.auto.astype(str) == "True"]
    for it in series_items:
        rows = mine[(mine.series == it["series"]) & (mine.kind == "match")]
        if rows.empty:
            continue
        missed = rows[rows.status == "no scorecard"]
        if len(missed) and not (rows.status == "played").any():
            # the game played them at another time? (an auto-added series of the same opponent and format)
            near = auto[(auto.opponent == it["opponent"]) & (auto.format == it["format"]) & (auto.status == "played")]
            if len(near):
                when = pd.Timestamp(near.anchor.min())
                out.append(dict(kind="moved", series=it["series"],
                                text=f"No scorecards for {it['series']}, but {team} played {FX.plural(it['format'], 2).split(' ', 1)[1]} "
                                     f"against {it['opponent']} in {when:%b %Y} (added from the scorecards): move "
                                     f"it to {when:%b %Y}?", fix={"month": f"{when:%Y-%m}"}))
            else:
                out.append(dict(kind="missing", series=it["series"],
                                text=f"No scorecards for {it['series']} although its time has gone: check the "
                                     "month and the opponent, or delete it.", fix=None))
        # matched to games two months or more from the month it was put in: offer the right month
        played = rows[rows.status == "played"]
        if len(played) and it["month"] and not any(it.get("dates", [])):
            first = pd.Timestamp(played.played_date.min())
            put = pd.Timestamp(it["month"] + "-01")
            if abs((first.year - put.year) * 12 + first.month - put.month) >= 2:
                out.append(dict(kind="month", series=it["series"],
                                text=f"{it['series']} was played from {on_day(first)}, not in {put:%b %Y}: change "
                                     f"its month to {first:%b %Y}?", fix={"month": f"{first:%Y-%m}"}))
        # a date given for a match before one of the series already played
        if len(played):
            last = pd.Timestamp(played.played_date.max())
            early = [r for r in it["rows"] if r.get("date") and pd.Timestamp(r["date"]) <= last
                     and int(r.get("no") or 0) > int(played.no.max())]
            if early:
                r = early[0]
                out.append(dict(kind="early", series=it["series"],
                                text=f"{it['series']}: you gave match {int(r['no'])} the date {on_day(r['date'])}, "
                                     f"but match {int(played.no.max())} was only played on {on_day(last)}. That date is "
                                     "ignored: clear it, or put the right one in.", fix={"clear_dates": True}))
        if len(played) and len(rows) < it["n"]:
            out.append(dict(kind="length", series=it["series"], fix={"n": len(rows)},
                            text=f"{it['series']} is down as {it['n']} matches, but its scorecards say {'it was the only one' if len(rows) == 1 else f'the series has {len(rows)}'}: make it {len(rows)}?"))
        if rows.venue_fixed.astype(str).eq("True").any():
            real = rows.venue.iloc[0]
            out.append(dict(kind="venue", series=it["series"],
                            text=f"{it['series']} is down as {it['venue']}, but its scorecards show {team} {real}: "
                                 f"make it {real}?", fix={"venue": real}))
    return out


def apply_fix(fixtures: list[dict], team: str, series: str, fix: dict) -> list[dict]:
    """The schedule with one check's fix made: moved to another month, venue changed, its dates cleared, or deleted."""
    if fix.get("delete"):
        return FX.delete_item(fixtures, team, series)[0]
    it = next((x for x in FX.schedule_items(fixtures, team) if x["series"] == series), None)
    if it is None or it["kind"] != "series":
        return fixtures
    month = fix.get("month", it["month"])
    venue = fix.get("venue", it["venue"])
    dates = [] if fix.get("clear_dates") or "month" in fix else it.get("dates", [])
    new = FX.make_series(team, it["opponent"], it["format"], int(fix.get("n", it["n"])), venue, month, dates=dates)
    return FX.replace_item(fixtures, team, series, new)


# --------------------------------------------------------------------------- 24 · goals to aim at
def suggested_goals(career, tracked: pd.DataFrame, team: str, goals: list[dict]) -> list[dict]:
    """Ready-made goals from the schedule that aren't set yet: win each series still to come (or under way),
    reach the World Test Championship final (a Test side with Tests to come)."""
    have = {(g.get("kind"), g.get("team"), g.get("series", "")) for g in goals}
    out = []
    if tracked is None or tracked.empty:
        return out
    for s in FX.series_groups(tracked, team):
        open_ = s["lost"] - s["left"] < s["won"] <= s["lost"] + s["left"]          # (nothing to aim at in a series already won, or past winning)
        if s["state"] in ("to come", "under way") and open_ and ("series", team, s["series"]) not in have:
            out.append(dict(kind="series", team=team, series=s["series"]))
    if team in FX.NATIONS and ("wtc", team, "") not in have:
        mine = tracked[(tracked.team == team) & (tracked.format == "Test") & tracked.status.isin(["next", "to come"])]
        if len(mine):
            out.append(dict(kind="wtc", team=team))
    return out


# --------------------------------------------------------------------------- 10 · forecasts made before each series
def forecast_key(team: str, series: str) -> str:
    return f"{team}||{series}"


def take_forecasts(career, tracked: pd.DataFrame, team: str, saved: dict) -> dict:
    """Forecasts for the team's series that haven't started and haven't got one yet (made now, from the chances
    before ball one): {key: {made, win, draw, lose, likely, games, opponent, format}}."""
    new = {}
    if tracked is None or tracked.empty:
        return new
    today = career.matches.date.max()
    for s in FX.series_groups(tracked, team):
        k = forecast_key(team, s["series"])
        if s["state"] != "to come" or k in saved:
            continue
        o = FX.series_outlook(career, team, s)
        likely = next(iter(o["scorelines"]), None)
        new[k] = dict(made=f"{today:%Y-%m-%d}" if pd.notna(today) else "", win=round(float(o["odds"]["A"]), 6),
                      draw=round(float(o["odds"].get("level", 0.0)), 6), lose=round(float(o["odds"]["B"]), 6),
                      likely=f"{likely[0]}–{likely[1]}" if likely else "", games=int(s["total"]),
                      opponent=s["opponent"], format=s["format"])
    return new


def forecast_check(tracked: pd.DataFrame, team: str, saved: dict) -> list[dict]:
    """For each finished series with a forecast: what was forecast and what happened, and whether the forecast's
    favourite won (a level forecast counts as right when the series was drawn) and the exact score came true."""
    out = []
    if tracked is None or tracked.empty:
        return out
    for s in FX.series_groups(tracked, team):
        f = saved.get(forecast_key(team, s["series"]))
        if not f or s["state"] != "done":
            continue
        fav = "you" if f["win"] > f["lose"] else "them" if f["lose"] > f["win"] else "level"
        res = "you" if s["won"] > s["lost"] else "them" if s["lost"] > s["won"] else "level"
        out.append(dict(series=s["series"], forecast=f, result=f"{s['won']}–{s['lost']}", favourite=fav, winner=res,
                        right=fav == res, exact=f.get("likely") == f"{s['won']}–{s['lost']}"))
    return out


# --------------------------------------------------------------------------- 19 · the way through a tournament
def tournaments_under_way(career, tracked: pd.DataFrame, team: str) -> list[dict]:
    """The team's tournaments in the schedule that have started and aren't over: which competition and season
    (from the games played), how many played, and the next knockout game if they're through to one."""
    out = []
    if tracked is None or tracked.empty:
        return out
    t = tracked[(tracked.team == team) & (tracked.kind == "tournament")]
    m = career.matches.set_index("match_id")
    for series, g in t.groupby("series", sort=False):
        played = g[(g.status == "played") & g.match_id.isin(m.index)]
        left = g[g.status.isin(["next", "to come"])]
        if played.empty or left.empty:
            continue
        last = m.loc[played.match_id.iloc[-1]]
        stage = left.stage.iloc[0] if isinstance(left.stage.iloc[0], str) else ""
        out.append(dict(series=series, event=last.event, season=last.season, played=len(played),
                        won=int((played.outcome == "W").sum()), lost=int((played.outcome == "L").sum()),
                        next_stage=stage, next_opponent=left.opponent.iloc[0] or ""))
    return out


# --------------------------------------------------------------------------- stage 4 · the tournament path
def tournament_path(career, team: str, event: str, season, known=()) -> dict | None:
    """For a league with knockouts the team is in and hasn't finished: where it stands, the games left, its chance
    of the knockouts and of the title, how many of its games left it needs to win to be fairly sure of a place
    (through in 9 runs of 10 or more, from the same 4,000 runs of the rest of the league as the chances), and the
    sides it's most likely to meet there."""
    from . import odds as OD
    od = OD.season_odds(career, event, season, track=team, known=known)
    t = od["table"]
    if od["state"] != "open" or t.empty or team not in set(t.team) or not od["knockouts"]:
        return None
    r = t[t.team == team].iloc[0]
    grp = t[t.group == r.group].reset_index(drop=True)   # the table's own order (points, wins, run rate)
    pos = int(grp.index[grp.team == team][0]) + 1
    path = od.get("path", {})
    runs = od.get("path_runs", {})
    left = int(r.left)
    need = next((k for k in sorted(path) if path[k] >= 90 and runs.get(k, 0) >= 20), None)
    by_wins = [dict(wins=k, chance=float(path[k]), runs=int(runs.get(k, 0))) for k in sorted(path) if runs.get(k, 0) >= 20]
    col = "next" if od["onto"] else "playoffs"       # (who is there with you in what comes next: a World Cup's Super Eight before its semi-finals)
    likely = t[(t.team != team)].sort_values(col, ascending=False, kind="stable").head(3)
    return dict(event=event, season=str(season), position=pos, of=len(grp), group=str(r.group) if od["groups"] > 1 else "",
                points=float(r.points), left=left, places=int(od["places"]), playoffs=float(r.playoffs), next=float(r.next), onto=od["onto"], stage=od["stage"],
                title=float(r.title) if np.isfinite(r.title) else np.nan, need=need, by_wins=by_wins,
                likely=[dict(team=x.team, chance=float(getattr(x, col))) for x in likely.itertuples()])


# --------------------------------------------------------------------------- stage 4 · the last time v an opponent
def last_meeting(career, team: str, opp: str, fmt: str) -> dict | None:
    """The last match between the two in this format: when, the result, and that match's top scorer and best bowler
    (either side)."""
    m = career.matches
    g = m[(m.format == fmt) & (((m.home == team) & (m.away == opp)) | ((m.home == opp) & (m.away == team)))]
    if g.empty:
        return None
    r = g.sort_values(["date", "match_id"]).iloc[-1]
    b = of_match(career, "batting", r.match_id, did_bat=True)
    w = of_match(career, "bowling", r.match_id)
    top = b.groupby(["player", "team"]).runs.sum().sort_values(ascending=False, kind="stable")
    best = w.groupby(["player", "team"]).agg(wickets=("wickets", "sum"), runs=("runs", "sum"))
    best = best.sort_values(["wickets", "runs"], ascending=[False, True])
    from .fixtures import _outcome
    return dict(match_id=r.match_id, date=r.date, result=r.result, outcome=_outcome(r, team),
                top=dict(player=top.index[0][0], team=top.index[0][1], runs=int(top.iloc[0])) if len(top) else None,
                best=dict(player=best.index[0][0], team=best.index[0][1], wickets=int(best.wickets.iloc[0]),
                          runs=int(best.runs.iloc[0])) if len(best) and best.wickets.iloc[0] > 0 else None)

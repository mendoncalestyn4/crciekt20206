"""Deeper team numbers, with format-specific rules: how dominant the wins are,
separate batting and bowling ratings, clutch players, partnership chemistry,
strike-rate pressure, home fortresses, squad changes, Test second innings and
fourth-innings chases, and Test bowlers' match pattern."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import teamplay as TP
from .players import innings, kind_of_ids, spells
from .stats import begun_in, KIND, bars_for

# --------------------------------------------------------------------------- #
# 96 · dominance
# --------------------------------------------------------------------------- #


LATE = {"t20": 6, "one": 15}      # balls left for a chase that went to the wire, whatever the wickets in hand ...
EASY = 1.6                        # ... and how big one is for a thrashing: the wickets in hand over 10 and four times the share of the balls left


def margin_class(r, kind: str, left: float | None = None, quota: float | None = None) -> str:
    """'thrashing' / 'comfortable' / 'scrape' for a result with a winner (format bars). `left`, `quota`: the balls left in a white-ball chase and the
    balls a side has: won off the last over with seven wickets in hand is a scrape, with ten overs to spare it's a thrashing (23 December)."""
    b = bars_for(kind)
    if r.innings_win:
        return "thrashing"
    if pd.notna(r.margin_runs):
        if r.margin_runs >= b["thrash_runs"]:
            return "thrashing"
        if r.margin_runs < b["close_runs"]:
            return "scrape"
        return "comfortable"
    if pd.notna(r.margin_wickets):
        if left is not None and quota:
            return ("scrape" if r.margin_wickets <= 2 or left <= LATE.get(kind, 6) else
                    "thrashing" if r.margin_wickets / 10 + 4 * left / quota >= EASY else "comfortable")
        if r.margin_wickets >= b["thrash_wkts"]:
            return "thrashing"
        if r.margin_wickets <= 2:
            return "scrape"
        return "comfortable"
    return "scrape"


def dominance(career, ids) -> pd.DataFrame:
    """One row per team: wins and defeats split into thrashings, comfortable and
    scrapes (by the format's bars), plus draws and ties (a tie settled by a super over is a tie, as in every record on the page: until 25 December it was a win here,
    so the wins came to one more than in the table above)."""
    from .matchstory import BALLS
    m = career.matches[career.matches.match_id.isin(ids)]
    last = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))].sort_values("innings_no", kind="stable").groupby("match_id").balls.last().to_dict()
    rows = []
    for r in m.itertuples():
        kind = KIND.get(r.format, "t20")
        winner = r.winner
        quota = BALLS.get(r.format) if kind != "multi" and not bool(getattr(r, "rain", False)) else None      # (a game cut by rain had balls of its own)
        for team in (r.home, r.away):
            if winner:
                cls = margin_class(r, kind, max(quota - last.get(r.match_id, 0), 0) if quota else None, quota)
                rows.append((team, ("won_" if winner == team else "lost_") + cls))
            elif r.result_type == "draw":
                rows.append((team, "drawn"))
            elif r.result_type == "tie":
                rows.append((team, "tied"))
    d = pd.DataFrame(rows, columns=["team", "what"])
    t = d.groupby(["team", "what"]).size().unstack(fill_value=0)
    for c in ("won_thrashing", "won_comfortable", "won_scrape", "lost_thrashing", "lost_comfortable", "lost_scrape",
              "drawn", "tied"):
        if c not in t:
            t[c] = 0
    t["won"] = t.won_thrashing + t.won_comfortable + t.won_scrape
    t["lost"] = t.lost_thrashing + t.lost_comfortable + t.lost_scrape
    # +1 for each thrashing, -1 for each heavy defeat, per game played
    t["index"] = (t.won_thrashing - t.lost_thrashing) / (t.won + t.lost + t.drawn + t.tied).replace(0, np.nan) * 100
    return t.reset_index().sort_values("index", ascending=False, kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 99 · batting and bowling ratings
# --------------------------------------------------------------------------- #

DECAY = 0.85  # each match counts this much of the one after it


def unit_ratings(career, ids) -> pd.DataFrame:
    """A batting and a bowling rating for every team (1000 = average).

    The runs a team made, against the runs its opponents' bowlers usually give away for as many wickets (and, in
    white-ball cricket, for as many balls: the two averaged).  Bowling is the same the other way round: what those
    batting sides usually make, against what they made.  Recent matches count most.

    The runs and the usual runs are each added up over the matches and only then set against each other. Until
    30 December every match had its own ratio and the ratios were averaged: a chase won for two wickets counted as
    three times the usual however short it was, no bad day can count as less than nothing, and so the average side's
    batting came out at 1150 to 1300, not at the 1000 the page promises (the 8th side of 14 had 1131)."""
    m = career.matches[career.matches.match_id.isin(ids)].sort_values(["date", "match_id"])
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)]
    if inn.empty:
        return pd.DataFrame(columns=["team", "batting", "bowling", "matches", "batting_rank", "bowling_rank"])
    kind = kind_of_ids(career, ids)
    white = kind != "multi"
    agg = inn.groupby(["match_id", "team", "opposition"]).agg(r=("runs", "sum"), w=("wickets", "sum"),
                                                              b=("balls", "sum")).reset_index()
    agg = agg[(agg.b > 0) | (agg.r > 0)]  # an innings that never started (abandoned game) isn't a performance
    order = {mid: i for i, mid in enumerate(m.match_id)}  # oldest first, so the most recent match counts most
    agg = agg.assign(o=agg.match_id.map(order)).sort_values(["o", "team"], kind="stable").drop(columns="o")
    tot_for = agg.groupby("team")[["r", "w", "b"]].sum()
    tot_against = agg.groupby("opposition")[["r", "w", "b"]].sum()
    rpw_bat = tot_for.r / tot_for.w.clip(lower=1)          # what each team usually scores per wicket
    rpw_conc = tot_against.r / tot_against.w.clip(lower=1)  # what each team's bowlers usually allow
    rr_bat = tot_for.r / tot_for.b.clip(lower=1) * 6
    rr_conc = tot_against.r / tot_against.b.clip(lower=1) * 6
    met = {t: [*agg[agg.team == t].opposition] for t in agg.team.unique()}
    # (the runs, the runs usual for that many wickets, the runs usual in that many balls), a row a match: made with the bat, given away with the ball
    perf_bat: dict[str, list] = {}
    perf_bowl: dict[str, list] = {}
    for r in agg.itertuples():
        perf_bat.setdefault(r.team, []).append((r.r, r.w * rpw_conc[r.opposition], r.b / 6 * rr_conc[r.opposition], r.w))
        perf_bowl.setdefault(r.opposition, []).append((r.r, r.w * rpw_bat[r.team], r.b / 6 * rr_bat[r.team], r.w))
    rows = []
    for team in perf_bat:
        def rated(vals, batting):
            if not vals:
                return np.nan
            v = np.array(vals, dtype=float)
            made, for_wickets, in_balls, wickets = (v * (DECAY ** np.arange(len(v))[::-1])[:, None]).sum(axis=0)
            if not wickets:              # (not a wicket fell in any of them: rated as if one had, at the usual price of one)
                each = rpw_conc if batting else rpw_bat
                for_wickets = float(np.mean([each[x] for x in met[team]]))
            usual = [for_wickets] + ([in_balls] if white and in_balls else [])
            if not made or not all(usual):
                return np.nan
            return float(np.mean([made / u if batting else u / made for u in usual]) * 1000)
        rows.append(dict(team=team, batting=rated(perf_bat[team], True), bowling=rated(perf_bowl.get(team, []), False),
                         matches=len(perf_bat[team])))
    d = pd.DataFrame(rows, columns=["team", "batting", "bowling", "matches"])
    d = d.dropna(subset=["batting", "bowling"])  # a side with nothing to rate yet (e.g. only abandoned games) isn't listed
    d["batting_rank"] = d.batting.round(9).rank(ascending=False, method="min").astype(int)
    d["bowling_rank"] = d.bowling.round(9).rank(ascending=False, method="min").astype(int)
    return d.sort_values("batting", ascending=False, kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 127 · clutch
# --------------------------------------------------------------------------- #


def pressure_games(career, ids) -> tuple[set, set]:
    """(match ids that were big games: knockouts, close games, series deciders;
    (match, innings) pairs batted under pressure: the 4th innings of a multi-day game)."""
    g = TP.games(career, ids)
    big = set(g[g.knockout | g.close].match_id)
    s = TP.series_games(career, ids)
    big |= set(s[s.decider].match_id)
    inn = begun_in(career)[begun_in(career).match_id.isin(ids) & (begun_in(career).innings_no == 4)]
    return big, set(zip(inn.match_id, inn.innings_no))


def clutch(career, ids, min_innings: int = 3) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(batters, bowlers): figures in big games (and, in multi-day cricket, the 4th
    innings) against everything else.  Batters: those who usually bat in the top 7."""
    kind = kind_of_ids(career, ids)
    big, fourth = pressure_games(career, ids)
    inn = innings(career, ids)
    inn["clutch"] = inn.match_id.isin(big) | pd.Series([(a, b) in fourth for a, b in zip(inn.match_id, inn.innings_no)],
                                                       index=inn.index)
    # (every player's sums in one go, those in the big games and the others: player by player it was a second of this tab in every format)
    def split(d, cols):
        who, names = pd.factorize(d.player, sort=True)
        on = d.clutch.to_numpy(dtype=bool)
        got = [{c: np.bincount(who[w], None if c == "n" else d[c].to_numpy(dtype="float64")[w], len(names)) for c in ("n", *cols)} for w in (on, ~on)]
        team = dict(zip(who.tolist(), d.team.tolist()))
        return names, [team[k] for k in range(len(names))], *got, (got[0]["n"] >= min_innings) & (got[1]["n"] >= min_innings)
    names, team, a, b, keep = split(inn, ("runs", "out", "balls"))
    if len(inn):
        keep &= ~(inn.groupby("player").position.median().reindex(names).to_numpy(dtype=float) > 7)     # batters and all-rounders: a tail-ender's runs in a final aren't the story
    avg = lambda x: np.divide(x["runs"], x["out"], out=np.full(len(names), np.nan), where=x["out"] > 0)   # noqa: E731  (never out: no average)
    rate = lambda x, per: x["runs"] / np.maximum(x["balls"], 1) * per   # noqa: E731
    bat = pd.DataFrame(dict(player=pd.Series(names, dtype=inn.player.dtype), team=pd.Series(team, dtype=inn.team.dtype), clutch_innings=a["n"], other_innings=b["n"], clutch_avg=avg(a), clutch_sr=rate(a, 100),
                            other_avg=avg(b), other_sr=rate(b, 100)))[keep].reset_index(drop=True)
    bat["lift"] = (bat.clutch_avg / bat.other_avg.replace(0, np.nan) - 1) * 100
    sp = spells(career, ids)
    sp["clutch"] = sp.match_id.isin(big) | pd.Series([(a, b) in fourth for a, b in zip(sp.match_id, sp.innings_no)],
                                                     index=sp.index)
    names, team, a, b, keep = split(sp, ("wickets", "runs", "balls"))
    each = lambda x: x["wickets"] / np.maximum(x["n"], 1)   # noqa: E731
    per = lambda x: np.divide(x["runs"], x["wickets"], out=np.full(len(names), np.nan), where=x["wickets"] > 0)   # noqa: E731
    bowl = pd.DataFrame(dict(player=pd.Series(names, dtype=sp.player.dtype), team=pd.Series(team, dtype=sp.team.dtype), clutch_innings=a["n"], other_innings=b["n"], clutch_wpi=each(a), clutch_econ=rate(a, 6),
                             other_wpi=each(b), other_econ=rate(b, 6), clutch_avg=per(a), other_avg=per(b)))[keep].reset_index(drop=True)
    bowl["lift"] = (bowl.clutch_wpi / bowl.other_wpi.replace(0, np.nan) - 1) * 100
    bat.attrs["kind"] = bowl.attrs["kind"] = kind
    return (bat.sort_values("lift", ascending=False, kind="stable").reset_index(drop=True),
            bowl.sort_values("lift", ascending=False, kind="stable").reset_index(drop=True))


# --------------------------------------------------------------------------- #
# 128 · partnership chemistry · 131 · strike-rate pressure
# --------------------------------------------------------------------------- #


PAIR_STANDS = {"multi": 30, "one": 120, "t20": 120}       # usual stands added to a pair's own: how much of a pair's lead their next stands keep
#                                                              (tried on the pairs of the owner's save, one half of their stands against the other)


def chemistry(career, ids, team: str = "", min_stands: int = 3) -> pd.DataFrame:
    """Named pairs: their average stand against what the average pair makes for the
    same wickets here (so openers are compared with opening stands); `chemistry` is what to expect of them, in %: a short record together is
    mostly luck, so usual stands are added to it (PAIR_STANDS). The most first."""
    from . import partnerships as P
    s = P.stands(career, ids)
    # (each stand against the usual for that wicket in its own competition)
    s["expected"] = s.runs.groupby([s.match_id.map(career.matches.set_index("match_id").section), s.wicket]).transform("mean")
    k = s[s.known]
    if team:
        k = k[k.team == team]
    k = k.assign(pair=[" & ".join(sorted([a, b])) for a, b in zip(k.batter1, k.batter2)],
                 few=k.match_id.map(career.matches.set_index("match_id").format).map(KIND).map(PAIR_STANDS).fillna(PAIR_STANDS["one"]).astype(float))
    g = k.groupby(["pair", "team"]).agg(stands=("runs", "size"), average=("runs", "mean"), expected=("expected", "mean"),
                                        best=("runs", "max"), few=("few", "mean")).reset_index()
    g = g[g.stands >= min_stands]
    g["chemistry"] = (g.average / g.expected.replace(0, np.nan) - 1) * 100 * g.stands / (g.stands + g.few)
    return g.drop(columns="few").sort_values(["chemistry", "stands", "pair"], ascending=[False, False, True]).reset_index(drop=True)


def sr_pressure(career, ids, min_innings: int = 3) -> pd.DataFrame:
    """White-ball only.  For each batter: their partners' strike rate in innings in
    which they shared a stand with this batter, against the same partners' strike
    rate in their other innings.  (The scorecards don't split a stand's runs, so this
    is the partners' whole innings.)  Batters who usually bat in the top 7. Several competitions: the partners' other
    innings weighed to the same mix of them."""
    from . import partnerships as P
    cols = ["player", "team", "innings", "partner_sr_with", "partner_sr_without", "effect"]
    m = career.matches[career.matches.match_id.isin(ids)]
    ids = set(m.match_id[m.format.map(KIND).fillna("t20") != "multi"])
    s = P.stands(career, ids)
    s = s[s.known]
    inn = innings(career, ids)
    if s.empty or inn.empty:
        return pd.DataFrame(columns=cols)
    at = ["match_id", "innings_no"]
    pos = inn.groupby("player").position.median()
    # one row for each batter, partner and innings they shared (whole tables at once, 23 December: partner by partner it took
    # half a minute on a long career)
    both = pd.concat([s[at + ["batter1", "batter2"]].set_axis(at + ["me", "player"], axis=1), s[at + ["batter2", "batter1"]].set_axis(at + ["me", "player"], axis=1)]).drop_duplicates()
    both = both[both.me.map(pos) <= 7].merge(inn[at + ["player", "section", "runs", "balls"]], on=at + ["player"])
    whole = inn.groupby(["player", "section"])[["runs", "balls"]].sum().add_prefix("all_").reset_index()
    pairs = both[["me", "player"]].drop_duplicates().merge(whole, on="player")
    g = pairs.groupby(["me", "section"])[["all_runs", "all_balls"]].sum().join(
        both.groupby(["me", "section"]).agg(n=("runs", "size"), r=("runs", "sum"), b=("balls", "sum")), how="inner")
    g["wr"], g["wb"] = g.all_runs - g.r, g.all_balls - g.b
    g = g[(g.b > 0) & (g.wb > 0)].reset_index()
    g["due"] = g.b * g.wr / g.wb
    t = g.groupby("me")[["n", "r", "b", "due"]].sum()
    t = t[(t.n >= min_innings) & (t.due > 0)]            # (partners who never scored otherwise: nothing to compare with)
    d = pd.DataFrame(dict(player=t.index, team=inn.groupby("player").team.last().reindex(t.index).to_numpy(), innings=t.n.to_numpy(int),
                          partner_sr_with=(t.r / t.b * 100).to_numpy(float), partner_sr_without=(t.due / t.b * 100).to_numpy(float)), columns=cols[:-1])
    d["effect"] = (d.partner_sr_with / d.partner_sr_without - 1) * 100
    return d.sort_values(["effect", "player"]).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 132 · home fortress
# --------------------------------------------------------------------------- #


HOME_GAMES = 15          # usual home games added to a side's own before it's called strong (or weak) at home


def fortress(career, ids) -> pd.DataFrame:
    """Each team's home record against the average home side here: `vs`, in points, settled (HOME_GAMES usual home games added, so three wins from
    three aren't a fortress). The strongest first."""
    g = TP.games(career, ids)
    home = g[g.venue == "home"]
    avg = TP.record(home)["win_pct"]
    rows = []
    for team, x in home.groupby("team"):
        rec = TP.record(x)
        n = rec["decided"]
        rows.append(dict(team=team, **rec, vs=(rec["win_pct"] - avg) * n / (n + HOME_GAMES) if np.isfinite(rec["win_pct"]) else np.nan))
    d = pd.DataFrame(rows, columns=["team", "played", "won", "lost", "drawn", "tied", "no_result", "win_pct", "decided", "vs"])
    d.attrs["average"] = avg
    return d.sort_values(["vs", "played", "team"], ascending=[False, False, True], na_position="last").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 135 · squad changes
# --------------------------------------------------------------------------- #


def squad_changes(career, ids, team: str) -> pd.DataFrame:
    """Who came in and who went out: season to season for a league side, series to
    series for an international side.  One row per change, with their runs and
    wickets in the period before (leavers) or after (arrivals)."""
    m = career.matches[career.matches.match_id.isin(ids) & ((career.matches.home == team) | (career.matches.away == team))]
    if m.empty:
        return pd.DataFrame(columns=["step", "from", "to", "player", "change", "runs", "wickets", "games"])
    intl = (m.level == "International").all()  # bilateral series and World Cups alike
    if intl:
        m = m.assign(period=np.where(m.series_id != "", m.series_id, m.event + " " + m.season))
        order = m.groupby("period").date.min().sort_values(kind="stable")
        def opponents_in(p):
            g_ = m[m.period == p]
            return ", ".join(sorted((set(g_.home) | set(g_.away)) - {team}))
        label = {p: f"{m[m.period == p].event.iloc[0]} v {opponents_in(p)} ({d:%b %Y})" for p, d in order.items()}
    else:
        m = m.assign(period=m.season)
        order = m.groupby("period").date.min().sort_values(kind="stable")
        label = {p: str(p) for p in order.index}
    b = career.batting[career.batting.match_id.isin(m.match_id) & (career.batting.team == team)]
    w = career.bowling[career.bowling.match_id.isin(m.match_id) & (career.bowling.team == team)]
    per = m.set_index("match_id").period
    b = b.assign(period=b.match_id.map(per))
    w = w.assign(period=w.match_id.map(per))
    squads = {p: set(b[b.period == p].player) for p in order.index}
    rows = []
    periods = list(order.index)
    for step, (a, c) in enumerate(zip(periods, periods[1:])):
        left, came = squads[a] - squads[c], squads[c] - squads[a]
        for p, kind_, src in [(x, "out", a) for x in sorted(left)] + [(x, "in", c) for x in sorted(came)]:
            bb, ww = b[(b.period == src) & (b.player == p)], w[(w.period == src) & (w.player == p)]
            rows.append({"step": step, "from": label[a], "to": label[c], "player": p, "change": kind_, "runs": int(bb.runs.sum()),
                         "wickets": int(ww.wickets.sum()), "games": int(bb.match_id.nunique())})
    d = pd.DataFrame(rows, columns=["step", "from", "to", "player", "change", "runs", "wickets", "games"])
    d.attrs["international"] = bool(intl)
    return d


# --------------------------------------------------------------------------- #
# 138 · Tests: second innings and fourth-innings chases
# --------------------------------------------------------------------------- #


def second_innings(career, ids) -> pd.DataFrame:
    """Each team's second innings in multi-day games: average, how often bowled out
    cheaply (under 200), and their record chasing in the 4th innings."""
    m = career.matches[career.matches.match_id.isin(ids)]
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)]
    g = TP.games(career, ids).set_index(["match_id", "team"]).outcome
    rows = []
    for team in sorted(set(inn.team)):
        sec = inn[(inn.team == team) & (inn.team_innings == 2)]
        fourth = inn[(inn.team == team) & (inn.innings_no == 4)]
        outs = [g.get((r.match_id, team), "") for r in fourth.itertuples()]
        rows.append(dict(team=team, second_innings=len(sec), second_avg=sec.runs.mean() if len(sec) else np.nan,
                         cheap=int((sec.all_out & (sec.runs < 200)).sum()),
                         chases=len(fourth), chase_won=outs.count("W"), chase_drawn=outs.count("D"),
                         chase_lost=outs.count("L")))
    return pd.DataFrame(rows, columns=["team", "second_innings", "second_avg", "cheap", "chases", "chase_won", "chase_drawn",
                                       "chase_lost"])


# --------------------------------------------------------------------------- #
# 139 · Test bowlers: first spell v second, striking in both innings
# --------------------------------------------------------------------------- #


def bowler_match_pattern(career, ids, min_matches: int = 2) -> pd.DataFrame:
    """Multi-day bowlers: average in their first bowling innings of a match against
    their second (does the wearing pitch help them?), how often they took wickets
    in both innings, and their best match figures."""
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)].sort_values(["match_id", "innings_no"])
    k = ["player", "match_id"]
    g = w.groupby(k)
    two = g.runs.transform("size") >= 2
    both, nth = w[two], g.cumcount()[two]
    n = both.groupby("player").match_id.nunique()
    n = n[n >= min_matches]
    cols = ["player", "team", "matches", "first_avg", "second_avg", "first_wkts", "second_wkts", "both_pct", "best_match"]
    avg = lambda x: (x.runs / x.wickets.where(x.wickets > 0)).reindex(n.index)   # noqa: E731
    first, second = (both[nth == i].groupby("player")[["runs", "wickets"]].sum() for i in (0, 1))
    struck = (both.wickets > 0).groupby([both.player, both.match_id]).all().groupby("player").mean() * 100
    best = g[["wickets", "runs"]].sum().assign(k=lambda x: x.wickets * 1000 - x.runs).sort_values("k", kind="stable").groupby("player").tail(1).droplevel("match_id").reindex(n.index)
    d = pd.DataFrame(dict(player=n.index, team=w.drop_duplicates("player", keep="last").set_index("player").team.reindex(n.index).to_numpy(), matches=n.to_numpy(),
                          first_avg=avg(first).to_numpy(float), second_avg=avg(second).to_numpy(float), first_wkts=first.wickets.reindex(n.index).to_numpy(int), second_wkts=second.wickets.reindex(n.index).to_numpy(int), both_pct=struck.reindex(n.index).to_numpy(float),
                          best_match=[f"{int(a)}/{int(b)}" for a, b in zip(best.wickets, best.runs)]), columns=cols)
    d["change"] = (d.second_avg / d.first_avg - 1) * 100
    return d.sort_values("matches", ascending=False, kind="stable").reset_index(drop=True)

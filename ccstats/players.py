"""Player stories and deeper analysis: who wins games, milestones, quirks,
heroes in defeat, carrying the team, Player of the Series, form, firsts,
partnerships, runs above expected, quality-adjusted and settled averages, what
wins games, expected wins, match-winners, dependence, styles, consistency and
whether a run of form is real.

Everything works on a set of match ids (one section, usually), and every
comparison is with the average player in the same matches.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

from .bygroup import each, most_often, of_match, of_matches, of_player, places, rows_of
from .keep import _for_these
from .stats import begun_in, KIND, average, bars_for, win_pct

SHRINK = {"t20": 8, "one": 6, "multi": 5}  # dismissals of "average" added when settling an average
RELIABLE = {"t20": 15, "one": 12, "multi": 10}  # dismissals before an average is called reliable


def kind_of_ids(career, ids) -> str:
    def make():
        of = of_matches(career, "format")
        n = Counter(of[i] for i in set(ids.tolist() if hasattr(ids, "tolist") else ids) if i in of)
        return KIND.get(min(f for f, k in n.items() if k == max(n.values())), "t20") if n else "t20"      # (level: the first by name, as pandas' mode)
    return _for_these(ids, ("kind_of_ids",), make, career.matches)


def _outcomes(career, ids) -> dict:
    """{(match_id, team): W / L / D / T / NR}. (A plain dict: as a table's column it took a thousandth of a second for every twenty rows that asked, 24 December.)"""
    m = career.matches[career.matches.match_id.isin(ids)]
    rows = {}
    for mid, home, away, winner, kind in zip(*(m[c].tolist() for c in ("match_id", "home", "away", "winner", "result_type"))):
        for t, o in ((home, away), (away, home)):
            rows[mid, t] = "W" if winner == t else "L" if winner == o else "D" if kind == "draw" else "T" if kind == "tie" else "NR"
    return rows


def _whole(career, key: str, make):
    """Worked out once for the whole career (kept until its matches change); each page takes its own matches' rows.
    (keep.on_career: two pages asking at once wait for one answer.)"""
    from .keep import on_career
    return on_career(career, ("players_whole", key), make)


def _result_of(career, frame: pd.DataFrame) -> pd.Series:
    """Each row's team's result in its match (W / L / D / T / NR), for every row at once."""
    m = career.matches.set_index("match_id")
    winner, opp_home, kind = (frame.match_id.map(m.winner), frame.match_id.map(m.home), frame.match_id.map(m.result_type))
    opp = np.where(frame.team.to_numpy() == opp_home.to_numpy(), frame.match_id.map(m.away), opp_home)
    w = winner.fillna("").to_numpy()
    res = np.where(w == frame.team.to_numpy(), "W", np.where(w == opp, "L", np.where(kind == "draw", "D",
                   np.where(kind == "tie", "T", "NR"))))
    # a team that didn't play the match (never: every row's team is one of the two) would read NR, as before
    known = (frame.team.to_numpy() == opp_home.to_numpy()) | (frame.team.to_numpy() == frame.match_id.map(m.away).to_numpy())
    return pd.Series(np.where(known, res, "NR"), index=frame.index, dtype=object)


def _all_innings(career) -> pd.DataFrame:
    b = career.batting[career.batting.did_bat]
    m = career.matches.set_index("match_id")
    tot = begun_in(career).set_index(["match_id", "innings_no"]).runs
    b = b.assign(date=b.match_id.map(m.date), season=b.match_id.map(m.season), section=b.match_id.map(m.section),
                 result=_result_of(career, b),
                 team_total=tot.reindex(pd.MultiIndex.from_arrays([b.match_id, b.innings_no])).to_numpy())
    return b.sort_values(["date", "match_id", "innings_no", "position"])


def innings(career, ids, who: str | None = None) -> pd.DataFrame:
    """Every innings batted, with the match, the team's result and the team's total (`who`: only this player's)."""
    from .keep import ids_key, lately
    allb = _whole(career, "innings", lambda: _all_innings(career))
    if who is not None:
        return rows_of(career, allb, "player", who, ids).reset_index(drop=True)
    return lately(career, ("innings", ids_key(ids)), lambda: allb[allb.match_id.isin(set(ids))].reset_index(drop=True)).copy(deep=False)


def _all_spells(career) -> pd.DataFrame:
    w = career.bowling[career.bowling.balls > 0]
    m = career.matches.set_index("match_id")
    w = w.assign(date=w.match_id.map(m.date), season=w.match_id.map(m.season), result=_result_of(career, w))
    return w.sort_values(["date", "match_id", "innings_no"])


def spells(career, ids, who: str | None = None) -> pd.DataFrame:
    from .keep import ids_key, lately
    allw = _whole(career, "spells", lambda: _all_spells(career))
    if who is not None:
        return rows_of(career, allw, "player", who, ids).reset_index(drop=True)
    return lately(career, ("spells", ids_key(ids)), lambda: allw[allw.match_id.isin(set(ids))].reset_index(drop=True)).copy(deep=False)


def _win_pct(results: pd.Series) -> float:
    return win_pct(*(int((results == k).sum()) for k in "WLD"))


def _matches_of(career, ids) -> pd.DataFrame:
    """(match_id, team, player) for everyone who played (batted or not)."""
    b = career.batting[career.batting.match_id.isin(ids)]
    return b[["match_id", "team", "player"]].drop_duplicates()


# --------------------------------------------------------------------------- #
# 8 · team wins when a player fires
# --------------------------------------------------------------------------- #


def win_when(career, ids, min_times: int = 3) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(batters: team win % in matches where they made a big score (50+ in white-ball
    cricket, 100+ in Tests), against every other match they played; bowlers: the
    same for a haul in an innings (3+ wickets in T20, 4+ in one-day, 5+ in Tests)).
    The bars used are in each frame's attrs."""
    kind = kind_of_ids(career, ids)
    bar = bars_for(kind)
    out = _outcomes(career, ids)
    played = _matches_of(career, ids)
    inn = innings(career, ids)
    big = set(zip(inn[inn.runs >= bar["big"]].match_id, inn[inn.runs >= bar["big"]].player))
    sp = spells(career, ids)
    hauls = set(zip(sp[sp.wickets >= bar["haul"]].match_id, sp[sp.wickets >= bar["haul"]].player))
    # (every player at once, in plain lists: 24 December)
    theirs: dict = {}                    # {a player: [(their match, its result for their side)]}
    sides: dict = {}
    for mid, team, p in zip(played.match_id.tolist(), played.team.tolist(), played.player.tolist()):
        theirs.setdefault(p, []).append((mid, out.get((mid, team), "NR")))
        sides.setdefault(p, set()).add(team)

    res = []
    for flagset in (big, hauls):
        rows = []
        for p in sorted({p for _, p in flagset if p in theirs}):
            games = theirs[p]
            yes = [r for mid, r in games if (mid, p) in flagset]
            if len(yes) < min_times:
                continue
            no = [r for mid, r in games if (mid, p) not in flagset]
            count = lambda x: (x.count("W"), x.count("L"), x.count("D"))   # noqa: E731
            rows.append(dict(player=p, team=" / ".join(sorted(sides[p])), times=len(yes), won_when=yes.count("W"), pct_when=win_pct(*count(yes)),
                             other_games=len(no), pct_other=win_pct(*count(no))))
        d = pd.DataFrame(rows, columns=["player", "team", "times", "won_when", "pct_when", "other_games", "pct_other"])
        d["lift"] = d.pct_when - d.pct_other
        d = d.sort_values(["lift", "times", "player"], ascending=[False, False, True], na_position="last").reset_index(drop=True)
        d.attrs.update(big=bar["big"], haul=bar["haul"])
        res.append(d)
    return res[0], res[1]


# --------------------------------------------------------------------------- #
# 9 · milestones
# --------------------------------------------------------------------------- #

STEPS = {"runs": [250, 500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000],
         "wickets": [25, 50, 75, 100, 150, 200, 250, 300, 400, 500],
         "matches": [25, 50, 75, 100, 150, 200, 250, 300],
         "hundreds": [5, 10, 15, 20, 25, 30, 40, 50]}
CLOSE = {"runs": 0.12, "wickets": 0.12, "matches": 0.1, "hundreds": 0.0}  # how close counts as "on the way"


def _next_step(v: float, steps: list[int]) -> int | None:
    return next((s for s in steps if s > v), None)


def _still(career, sections) -> frozenset:
    """Everybody still playing in any of these competitions, by its own matches (stillplaying.py): nobody who stopped eight years ago "needs 10 more"."""
    from .stillplaying import playing
    m = career.matches
    return frozenset().union(*(playing(career, s, "", frozenset(m.match_id[m.section == s])) for s in sections))


def milestone_watch(career, ids) -> pd.DataFrame:
    """Players close to a round number in these matches: runs and hundreds (batters), wickets (bowlers), matches. Only those still playing (until 31 December somebody 10 short when they
    stopped stood in the list for ever)."""
    from . import whatfor as WF
    m = career.matches[career.matches.match_id.isin(ids)]
    b = career.batting[career.batting.match_id.isin(ids)]
    w = career.bowling[career.bowling.match_id.isin(ids)]
    last_team = b.assign(_d=b.match_id.map(m.set_index("match_id").date)).sort_values(["_d", "match_id"], kind="stable").groupby("player").team.last()
    # (runs and hundreds of those in a side to bat, wickets of those in it to bowl: the owner's rule of 23 December)
    secs = list(m.section.unique())
    bat, bowl = WF.who(career, secs, "bat"), WF.who(career, secs, "bowl")
    of = lambda t, names: t[t.index.isin(names)]   # noqa: E731
    tallies = {"runs": of(b[b.did_bat].groupby("player").runs.sum(), bat), "wickets": of(w.groupby("player").wickets.sum(), bowl),
               "matches": b.groupby("player").match_id.nunique(),
               "hundreds": of(b[b.runs >= 100].groupby("player").size(), bat)}
    rows, on = [], _still(career, secs)
    for what, t in tallies.items():
        for player, v in t[t.index.isin(on)].items():
            nxt = _next_step(v, STEPS[what])
            if nxt is None:
                continue
            need = nxt - v
            close = need <= max(1, nxt * CLOSE[what]) if what != "hundreds" else need == 1
            if close and v >= min(STEPS[what]) * 0.6:
                rows.append(dict(player=player, team=last_team.get(player, ""), what=what, now=int(v), next=nxt,
                                 needed=int(need)))
    d = pd.DataFrame(rows, columns=["player", "team", "what", "now", "next", "needed"])
    d["share"] = d.needed / d.next
    return d.sort_values(["share", "next"], ascending=[True, False]).drop(columns="share").reset_index(drop=True)


def _in_order(career, ids) -> tuple[dict, np.ndarray]:
    """({each of these matches: its place in the order of their dates}, the same by the matches' rows in career.matches: past them all for any other, and for -1, no match),
    held for the last few sets of matches asked for."""
    from . import keep as KEEP

    def make():
        m = career.matches.reset_index(drop=True)
        m = m[m.match_id.isin(ids)].sort_values(["date", "match_id"])
        place = np.full(len(career.matches) + 1, len(m) + 1)
        place[m.index.to_numpy()] = np.arange(len(m))
        return {x: i for i, x in enumerate(m.match_id)}, place
    return KEEP.on_career(career, ("in_order", KEEP.ids_key(ids)), make)


def milestones_reached(career, ids, match_id: str) -> list[str]:
    """Round numbers passed in one match (runs, wickets, matches, hundreds in these matches up to it)."""
    at, place = _in_order(career, ids)
    if match_id not in at:
        return []
    here = at[match_id]
    here_b, here_w = of_match(career, "batting", match_id), of_match(career, "bowling", match_id)
    out = []
    # (each player's sums from their own rows: a search of everybody's for each of the 22 took a second of a series' page, and one of the whole table for each
    # match half a second of a batch of new ones)
    runs, hundreds, games, took = Counter(), Counter(), Counter(), Counter()
    for p in dict.fromkeys(here_b.player):
        t, rows, of = places(career, "batting", p)
        upto = place[of] <= here
        r = t.runs.to_numpy()[rows[upto]]
        runs[p] = int(r[t.did_bat.to_numpy()[rows[upto]].astype(bool)].sum())
        hundreds[p], games[p] = int((r >= 100).sum()), len(np.unique(of[upto]))
    for p in dict.fromkeys(here_w.player):
        t, rows, of = places(career, "bowling", p)
        took[p] = int(t.wickets.to_numpy()[rows[place[of] <= here]].sum())
    made: dict = {}          # {batter: each innings of theirs in this match}
    for p, did, r in zip(here_b.player.tolist(), here_b.did_bat.tolist(), here_b.runs.tolist()):
        if did:
            made.setdefault(p, []).append(r)
    for p in sorted(made):
        total = runs[p]
        before = total - int(sum(made[p]))
        for s in STEPS["runs"]:
            if before < s <= total and s >= 500:
                out.append(f"{p} passes {s:,} runs")
        new = sum(r >= 100 for r in made[p])
        for s in STEPS["hundreds"]:               # (two in the match may pass one: their fourth and fifth were, their fourth to sixth weren't said, 25 December)
            if hundreds[p] - new < s <= hundreds[p]:
                out.append(f"{p} makes hundred number {s}")
    now = Counter()
    for p, n in zip(here_w.player.tolist(), here_w.wickets.tolist()):
        now[p] += n
    for p in sorted(now):
        total = took[p]
        before = total - int(now[p])
        for s in STEPS["wickets"]:
            if before < s <= total and s >= 50:
                out.append(f"{p} reaches {s} wickets")
    for p in here_b.player.unique():
        n = games[p]
        if n in STEPS["matches"] and n >= 50:
            out.append(f"{p} plays match number {n}")
    return out


# --------------------------------------------------------------------------- #
# 11 · nervous nineties, pairs, not-outs · 12 · heroes in defeat · 13 · carried the team
# --------------------------------------------------------------------------- #


def quirks(career, ids, who: str | None = None) -> dict[str, pd.DataFrame]:
    """`who`: only this player's (as in `carried` and `after_hundred`): a page about one player in a set of competitions nobody else's page is about."""
    inn = innings(career, ids, who)
    nine = inn[inn.out & (inn.runs >= 90) & (inn.runs <= 99)]
    nineties = (nine.groupby("player").agg(times=("runs", "size"), scores=("runs", lambda s: ", ".join(map(str, s))),
                                           team=("team", "last"))
                .sort_values("times", ascending=False, kind="stable").reset_index())
    ducks = inn[(inn.runs == 0) & inn.out]
    two = ducks.groupby(["match_id", "player"]).size()
    pair_keys = two[two >= 2].index
    pr = ducks.set_index(["match_id", "player"]).loc[list(pair_keys)].reset_index() if len(pair_keys) else ducks.iloc[:0]
    pairs = (pr.drop_duplicates(["match_id", "player"]).groupby("player").agg(pairs=("match_id", "size"), team=("team", "last"))
             .sort_values("pairs", ascending=False, kind="stable").reset_index())
    no = inn.assign(_not=~inn.out.astype(bool)).groupby("player").agg(innings=("runs", "size"), not_outs=("_not", "sum"), team=("team", "last"))
    no["pct"] = no.not_outs / no.innings * 100
    not_outs = no[no.not_outs > 0].sort_values(["not_outs", "pct"], ascending=False).reset_index()
    return dict(nineties=nineties, pairs=pairs, not_outs=not_outs)


def heroes_in_defeat(career, ids, top: int = 15) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(best innings in a losing side, best bowling in a losing side)."""
    inn = innings(career, ids)
    lost = inn[inn.result == "L"].sort_values(["runs", "balls"], ascending=[False, True]).head(top)
    sp = spells(career, ids)
    sl = sp[sp.result == "L"].assign(k=lambda x: x.wickets * 1000 - x.runs).sort_values("k", ascending=False, kind="stable").head(top)
    return lost.reset_index(drop=True), sl.drop(columns="k").reset_index(drop=True)


def carried(career, ids, min_innings: int = 5, who: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(innings that made up the biggest share of the team's total, players whose
    runs are the biggest share of their team's totals over all their innings)."""
    inn = innings(career, ids, who)
    inn = inn[inn.team_total > 0]
    inn = inn.assign(share=inn.runs / inn.team_total * 100)
    kind = kind_of_ids(career, ids)
    floor = {"t20": 25, "one": 40, "multi": 50}[kind]
    top = inn[inn.runs >= floor].sort_values("share", ascending=False, kind="stable").head(15).reset_index(drop=True)
    g = inn.groupby("player").agg(innings=("runs", "size"), runs=("runs", "sum"), team_runs=("team_total", "sum"),
                                  team=("team", "last"))
    g = g[g.innings >= min_innings]
    g["share"] = g.runs / g.team_runs * 100
    return top, g.sort_values("share", ascending=False, kind="stable").reset_index()


# --------------------------------------------------------------------------- #
# 15 · biggest upsets
# --------------------------------------------------------------------------- #


UPSET_BELOW = 40   # % : a win the ratings gave less than this (weighed for the competition) is an upset


def upsets(career, section: str, top: int = 15) -> pd.DataFrame:
    """Wins by the side with the much lower Elo rating going in, least likely first: the chance weighed by how well the
    ratings predict results in this competition (rankings.chance_scale, 18 December), and an upset only under
    UPSET_BELOW% (in a competition where the ratings barely predict results, no win is a shock)."""
    from .rankings import chance_scale, team_elo, win_chance
    _, hist = team_elo(career, section)
    scale = chance_scale(career, section)["scale"]
    if hist.empty:
        return pd.DataFrame(columns=["match_id", "date", "winner", "loser", "winner_elo", "loser_elo", "chance", "result"])
    winner, result = of_matches(career, "winner"), of_matches(career, "result")
    both: dict = {}             # {a match: [(side, its rating going in, the day) of each side]}
    for mid, team, before, date in zip(*(hist[c].tolist() for c in ("match_id", "team", "before", "date"))):
        both.setdefault(mid, []).append((team, float(before), date))
    rows = []
    for mid, g in sorted(both.items()):
        w = winner.get(mid, "")
        if len(g) != 2 or not w or (g[0][0] == w) == (g[1][0] == w):
            continue
        (_, rw, date), (loser, rl, _) = g if g[0][0] == w else g[::-1]
        rows.append(dict(match_id=mid, date=date, winner=w, loser=loser, winner_elo=rw, loser_elo=rl,
                         chance=win_chance(rw, rl, scale) * 100, result=result.get(mid, "")))
    d = pd.DataFrame(rows, columns=["match_id", "date", "winner", "loser", "winner_elo", "loser_elo", "chance", "result"])
    return d[d.chance < UPSET_BELOW].sort_values("chance", kind="stable").head(top).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 16 · Player of the Series
# --------------------------------------------------------------------------- #


def impact(career, ids) -> pd.DataFrame:
    """The points of every player in every match, by the site's one rule (points.py): bat, bowl, points, with runs and wickets."""
    from .points import by_match
    return by_match(career, ids)


def player_of_series(career, ids) -> pd.DataFrame:
    """One row per bilateral series: the player with the most points over the series (points.py)."""
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.series_id != "")]
    if m.empty:
        return pd.DataFrame(columns=["series_id", "player", "team", "runs", "wickets", "points", "matches"])
    imp = impact(career, m.match_id)
    sid = m.set_index("match_id").series_id
    imp["series_id"] = imp.match_id.map(sid)
    g = imp.groupby(["series_id", "player", "team"]).agg(runs=("runs", "sum"), wickets=("wickets", "sum"),
                                                         points=("points", "sum"), matches=("match_id", "nunique")).reset_index()
    # matches: every one they were in the side for, batting or not (25 December: only those with a run or a ball to their name were counted)
    side = career.batting[career.batting.match_id.isin(set(m.match_id))]
    n = side.groupby([side.match_id.map(sid).rename("series_id"), "player", "team"]).match_id.nunique()
    g["matches"] = pd.Series(n.reindex(pd.MultiIndex.from_frame(g[["series_id", "player", "team"]])).to_numpy(), index=g.index).fillna(g.matches).astype(int)
    best = g.sort_values(["points", "runs"], ascending=False).groupby("series_id").head(1)
    best = best.assign(runs=best.runs.astype(int), wickets=best.wickets.astype(int))
    return best.reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 18 · form guide · 48 · is the form real?
# --------------------------------------------------------------------------- #


def _agrees(z: pd.Series, recent: pd.Series, before: pd.Series) -> pd.Series:
    """The size of a player's form, none (0) where the two figures beside it say the other thing: a ▲ beside "19.3, before 36.3", of somebody not out in half of
    theirs (runs an innings had gone up, 31 December)."""
    against = (z > 0) & (recent.round(1) <= before.round(1)) | (z < 0) & (recent.round(1) >= before.round(1))
    return z.where(~against, 0.0)


def form_guide(career, ids, last: int = 5, min_innings: int = 6) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(batters: last `last` scores, their average v the player's own before them (`career_avg`);
    bowlers: last `last` figures, wickets per innings v their own before), hottest first by how far from their own usual that is (`z`, form.py)."""
    from .form import table as going
    inn = innings(career, ids)
    rows = []
    for p, runs, out, place, team, date in each(inn, "player", "runs", "out", "position", "team", "date"):
        if len(runs) < min_innings or np.median(place) > 7:  # batters only: a tail-ender's low scores are no news
            continue
        r, o = runs[-last:], out[-last:]
        # (the innings before those five, as the arrow goes by: "1.8 against 1.8" with a ▲ was a usual the five themselves were in, 31 December)
        avg, recent = average(runs[:-last].sum(), out[:-last].sum()), average(r.sum(), o.sum())
        rows.append(dict(player=p, team=team[-1], innings=len(runs),
                         last=" ".join(f"{x}{'' if q else '*'}" for x, q in zip(r.tolist(), o.tolist())),
                         recent_avg=recent, career_avg=avg, recent_runs=int(r.sum()),
                         trend=recent - avg, last_date=pd.Timestamp(date[-1])))
    bat = pd.DataFrame(rows, columns=["player", "team", "innings", "last", "recent_avg", "career_avg", "recent_runs",
                                      "trend", "last_date"])
    bat["z"] = _agrees(bat.player.map(going(career, ids, "bat", bat.player, last)).astype(float), bat.recent_avg, bat.career_avg)
    sp = spells(career, ids)
    rows = []
    for p, wkts, runs, balls, team, date in each(sp, "player", "wickets", "runs", "balls", "team", "date"):
        if len(wkts) < min_innings:
            continue
        w, x, b = wkts[-last:], runs[-last:], balls[-last:]
        before = wkts[:-last].mean()
        rows.append(dict(player=p, team=team[-1], innings=len(wkts),
                         last=" ".join(f"{i}/{j}" for i, j in zip(w.tolist(), x.tolist())),
                         recent_wpi=w.mean(), career_wpi=before,
                         recent_econ=x.sum() / b.sum() * 6, career_econ=runs[:-last].sum() / max(balls[:-last].sum(), 1) * 6,
                         trend=w.mean() - before, last_date=pd.Timestamp(date[-1])))
    bowl = pd.DataFrame(rows, columns=["player", "team", "innings", "last", "recent_wpi", "career_wpi", "recent_econ",
                                       "career_econ", "trend", "last_date"])
    bowl["z"] = _agrees(bowl.player.map(going(career, ids, "bowl", bowl.player, last)).astype(float), bowl.recent_wpi, bowl.career_wpi)
    return tuple(d.sort_values(["z", "trend", "player"], ascending=[False, False, True], na_position="last").reset_index(drop=True) for d in (bat, bowl))


def form_is_real(career, ids, last: int = 8, min_innings: int = 12, players=None) -> pd.DataFrame:
    """For batters with enough innings: is their recent run (last `last` innings) different from their usual scoring by
    more than luck would explain?  Each recent innings is set beside the player's own earlier ones in the same competition,
    allowing for how much scores bounce around there and for how few the earlier innings are (23 December: before, four
    earlier innings of 6, 5, 7 and 6 made an ordinary 39 "Real: hot"). Several competitions: each innings in its own.
    `players`: only these."""
    from . import form as F
    cols = ["player", "team", "recent", "before", "innings", "z", "verdict"]
    inn = innings(career, ids)
    if inn.empty:
        return pd.DataFrame(columns=cols)
    inn = inn.assign(y=inn.runs.astype(float))
    spread = F.usual_spread(inn, 2.0)
    rows = []
    for p, sections, y, team in each(inn if players is None else inn[inn.player.isin(set(players))], "player", "section", "y", "team"):
        got = F.against_own(sections, y, last, min_innings, spread, 2.0)
        if got is None:
            continue
        z = got["z"]
        shown = round(z, 1)              # (the words go by the figure as it's shown: "−2.0" stood beside "Maybe", with "2 or more = real" underneath, 31 December)
        verdict = ("Real: hot" if shown >= 2 else "Real: cold" if shown <= -2 else "Maybe" if abs(shown) >= 1 else "Probably luck")
        rows.append(dict(player=p, team=team[-1], recent=got["recent"], before=got["due"], innings=got["innings"], z=z, verdict=verdict))
    d = pd.DataFrame(rows, columns=cols)
    return d.reindex(d.z.abs().sort_values(ascending=False, kind="stable").index).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 20 · career firsts · 37 · after a hundred
# --------------------------------------------------------------------------- #


def team_share(career, player: str) -> pd.DataFrame:
    """The player's share of their team in each competition and season they played, newest first: their matches out
    of the team's, their runs out of all the runs the team's batters made (off the bat: extras are no one's) and their wickets
    out of all the wickets the team's bowlers took. Columns: section, season, team, matches, team_matches, runs,
    team_runs, run_share, wickets, team_wickets, wicket_share (shares in %)."""
    cols = ["section", "season", "team", "matches", "team_matches", "runs", "team_runs", "run_share", "wickets",
            "team_wickets", "wicket_share"]
    b = of_player(career, "batting", player)
    if b.empty:
        return pd.DataFrame(columns=cols)
    from .keep import on_career
    where, sides = on_career(career, ("side_totals",), lambda: _side_totals(career))
    at, sec, year, day = where["at"], where["section"], where["season"], where["date"]
    mine: dict = {}               # {(competition, season, side): [their matches, runs, wickets, the last day]}
    for mid, team, r, did in zip(b.match_id.tolist(), b.team.tolist(), b.runs.tolist(), b.did_bat.tolist()):
        i = at.get(mid)
        if i is None:
            continue
        x = mine.setdefault((sec[i], year[i], team), [set(), 0, 0, day[i]])
        x[0].add(mid)
        x[1] += r if did else 0
        x[3] = max(x[3], day[i])
    w = of_player(career, "bowling", player)
    for mid, team, n in zip(w.match_id.tolist(), w.team.tolist(), w.wickets.tolist()):
        i = at.get(mid)
        if i is not None and (sec[i], year[i], team) in mine:
            mine[(sec[i], year[i], team)][2] += n
    out = []
    for key in sorted(mine):
        ids, runs, took, last = mine[key]
        games, team_runs, team_wkts = sides.get(key, (0, 0, 0))
        out.append(dict(section=key[0], season=key[1], team=key[2], matches=len(ids), team_matches=games, runs=int(runs), team_runs=team_runs,
                        run_share=int(runs) / team_runs * 100 if team_runs else np.nan, wickets=int(took), team_wickets=team_wkts,
                        wicket_share=int(took) / team_wkts * 100 if team_wkts else np.nan, _last=last))
    d = pd.DataFrame(out).sort_values("_last", ascending=False, kind="stable")
    return d[cols].reset_index(drop=True)


def _side_totals(career) -> tuple[dict, dict]:
    """(where each match is: its row, and every row's competition, season and date; {(competition, season, side): how many matches the side played there, the
    runs its batters made off the bat, the wickets its bowlers took}), once per career (24 December: worked out again for every season of every player's page)."""
    m = career.matches
    at = dict(zip(m.match_id.tolist(), range(len(m))))
    where = dict(at=at, section=m.section.to_numpy(dtype=object), season=m.season.to_numpy(dtype=object), date=m.date.to_numpy())
    home, away = m.home.tolist(), m.away.tolist()
    games: dict = {}
    for i, (h, a) in enumerate(zip(home, away)):
        for team in {h, a}:
            key = (where["section"][i], where["season"][i], team)
            games[key] = games.get(key, 0) + 1
    made: dict = {}
    for col, t in (("runs", career.batting[career.batting.did_bat]), ("wickets", career.bowling)):
        sums = t.groupby(["match_id", "team"])[col].sum()
        for (mid, team), v in zip(sums.index, sums.tolist()):
            i = at.get(mid)
            if i is not None and team in (home[i], away[i]):
                key = (col, where["section"][i], where["season"][i], team)
                made[key] = made.get(key, 0) + v
    return where, {k: (n, int(made.get(("runs", *k), 0)), int(made.get(("wickets", *k), 0))) for k, n in games.items()}


def firsts(career, player: str) -> pd.DataFrame:
    """A player's firsts across the whole career: first match (and first for each
    team and section), first fifty, hundred, wicket, three- and five-for, Player of the Match."""
    date, where = of_matches(career, "date"), of_matches(career, "section")

    def in_order(table: str, *cols):
        """Their rows, the earliest first, as plain tuples: (date, match, against, *cols)."""
        d = of_player(career, table, player)
        d = sorted(zip([date[i] for i in d.match_id.tolist()], d.innings_no.tolist(), range(len(d)), d.match_id.tolist(), d.opposition.tolist(), *(d[c].tolist() for c in cols)))
        return [(x[0], *x[3:]) for x in d]
    b = in_order("batting", "team", "did_bat", "runs", "out", "balls")
    w = in_order("bowling", "wickets", "runs")
    rows: list[dict] = []

    def add(what, r, detail=""):
        if r is not None:
            rows.append(dict(date=r[0], what=what, detail=detail, match_id=r[1], section=where.get(r[1], ""), against=r[2]))
    add("First match", b[0] if b else None, f"for {b[0][3]}" if b else "")
    seen = set()
    for r in b:             # (each side in each competition, in the order they first turned out)
        team, section = r[3], where.get(r[1])
        if (team, section) in seen:
            continue
        seen.add((team, section))
        if not (rows and rows[0]["match_id"] == r[1]):
            add(f"First match in {section}", r, f"for {team}")
    bb = [r for r in b if r[4]]
    first = lambda d, at, least: next((r for r in d if r[at] >= least), None)   # noqa: E731
    add("First run", first(bb, 5, 1))
    for lo, label in ((50, "First fifty"), (100, "First hundred"), (150, "First 150"), (200, "First double hundred")):
        r = first(bb, 5, lo)
        add(label, r, f"{r[5]}{'' if r[6] else '*'} ({r[7]} balls)" if r is not None else "")
    for lo, label in ((1, "First wicket"), (3, "First three-for"), (5, "First five-for")):
        r = first(w, 3, lo)
        add(label, r, f"{r[3]}/{r[4]}" if r is not None else "")
    from .bygroup import rows_of
    potm = rows_of(career, career.matches, "player_of_match", player).sort_values("date", kind="stable")
    if len(potm):
        p = potm.iloc[0]
        opp = p.away if any(r[1] == p.match_id and r[3] == p.home for r in b) else p.home
        rows.append(dict(date=p.date, what="First Player of the Match", detail="", match_id=p.match_id,
                         section=p.section, against=opp))
    return pd.DataFrame(rows, columns=["date", "what", "detail", "match_id", "section", "against"]) \
        .sort_values("date", kind="stable").reset_index(drop=True)


def after_hundred(career, ids, min_hundreds: int = 1, who: str | None = None) -> pd.DataFrame:
    """The innings straight after each hundred (in these matches), against the batter's average."""
    inn = innings(career, ids, who)
    rows = []
    hundreds = set(inn.player[inn.runs >= 100])   # (only those with a hundred: 19 December, every player was gone through)
    q = inn[inn.player.isin(hundreds)]
    for p, runs, outs, team in each(q, "player", "runs", "out", "team"):
        idx = np.flatnonzero(runs >= 100)
        nxt = idx[idx + 1 < len(runs)] + 1
        if len(idx) < min_hundreds or not len(nxt):
            continue
        r, o = runs[nxt], outs[nxt].astype(bool)
        rows.append(dict(player=p, team=team[-1], hundreds=len(idx), next_scores=", ".join(f"{x}{'' if y else '*'}" for x, y in zip(r, o)),
                         next_avg=average(r.sum(), o.sum()), average=average(runs.sum(), outs.sum())))
    return pd.DataFrame(rows, columns=["player", "team", "hundreds", "next_scores", "next_avg", "average"]) \
        .sort_values("hundreds", ascending=False, kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 38 · runs above expected · 39/40 · quality-adjusted and settled averages
# --------------------------------------------------------------------------- #


def runs_above_expected(career, ids, min_innings: int = 5) -> pd.DataFrame:
    """Each innings is compared with what the average batter made in these matches
    coming in at the same position with the same number of wickets down (grouped:
    0, 1, 2, 3-4, 5+).  Runs above expected = runs made minus that average."""
    from .analysis import entry_scores
    inn = innings(career, ids)
    e = entry_scores(career)
    inn = inn.merge(e, on=["match_id", "innings_no", "position"], how="left")
    wk = inn.came_in_wickets.fillna(0)
    inn["situation"] = np.select([wk == 0, wk == 1, wk == 2, wk <= 4], ["0", "1", "2", "3–4"], "5+")
    exp = inn.groupby(["position", "situation"]).runs.mean().rename("expected")
    inn = inn.join(exp, on=["position", "situation"])
    inn["above"] = inn.runs - inn.expected
    g = inn.groupby("player").agg(innings=("runs", "size"), runs=("runs", "sum"), expected=("expected", "sum"),
                                  above=("above", "sum"), team=("team", "last"))
    g["usual_position"] = g.index.map(most_often(inn.player, inn.position))
    g = g[g.innings >= min_innings]
    g["per_innings"] = g.above / g.innings
    return g.sort_values("above", ascending=False, kind="stable").reset_index()


def adjusted_averages(career, ids, min_innings: int = 5) -> pd.DataFrame:
    """Batting average three ways: as it is; adjusted for the bowling attacks
    faced (runs against an attack that concedes fewer runs per wicket than
    average count for more); and settled (a few average dismissals added, so a
    short record is pulled towards the section average until it has enough
    innings to stand on its own).  Tagged 'reliable' once there are enough dismissals."""
    kind = kind_of_ids(career, ids)
    inn = innings(career, ids)
    allinn = begun_in(career)[begun_in(career).match_id.isin(ids)]
    conceded = allinn.groupby("opposition").agg(r=("runs", "sum"), w=("wickets", "sum"))
    rpw = allinn.runs.sum() / max(allinn.wickets.sum(), 1)
    attack = (conceded.r / conceded.w.replace(0, np.nan)).fillna(rpw)  # runs per wicket each side's bowlers give away
    inn = inn.assign(factor=inn.opposition.map(lambda t: rpw / attack.get(t, rpw) if attack.get(t, rpw) else 1.0))
    inn["adj_runs"] = inn.runs * inn.factor
    base = inn.runs.sum() / max(inn.out.sum(), 1)
    k = SHRINK[kind]
    g = inn.groupby("player").agg(innings=("runs", "size"), runs=("runs", "sum"), outs=("out", "sum"),
                                  adj_runs=("adj_runs", "sum"), team=("team", "last"))
    g = g[g.innings >= min_innings]
    g["average"] = g.runs / g.outs.replace(0, np.nan)
    g["adjusted"] = g.adj_runs / g.outs.replace(0, np.nan)
    g["settled"] = (g.runs + k * base) / (g.outs + k)
    g["tag"] = np.where(g.outs >= RELIABLE[kind], "reliable", "still settling")
    g.attrs["base"] = base
    return g.sort_values("settled", ascending=False, kind="stable").reset_index()


def adjusted_bowling(career, ids, min_innings: int = 5) -> pd.DataFrame:
    """Bowling average as it is, adjusted for the batting faced (wickets against
    a side that scores more per wicket are worth more), and settled."""
    kind = kind_of_ids(career, ids)
    sp = spells(career, ids)
    allinn = begun_in(career)[begun_in(career).match_id.isin(ids)]
    scored = allinn.groupby("team").agg(r=("runs", "sum"), w=("wickets", "sum"))
    rpw = allinn.runs.sum() / max(allinn.wickets.sum(), 1)
    bat = (scored.r / scored.w.replace(0, np.nan)).fillna(rpw)
    sp = sp.assign(factor=sp.opposition.map(lambda t: rpw / bat.get(t, rpw) if bat.get(t, rpw) else 1.0))
    sp["adj_runs"] = sp.runs * sp.factor
    base = sp.runs.sum() / max(sp.wickets.sum(), 1)
    k = SHRINK[kind]
    g = sp.groupby("player").agg(innings=("runs", "size"), runs=("runs", "sum"), wickets=("wickets", "sum"),
                                 adj_runs=("adj_runs", "sum"), team=("team", "last"))
    g = g[g.innings >= min_innings]
    g["average"] = g.runs / g.wickets.replace(0, np.nan)
    g["adjusted"] = g.adj_runs / g.wickets.replace(0, np.nan)
    g["settled"] = (g.runs + k * base) / (g.wickets + k)
    g["tag"] = np.where(g.wickets >= RELIABLE[kind], "reliable", "still settling")
    return g.sort_values("settled", kind="stable").reset_index()


# --------------------------------------------------------------------------- #
# 42 · what wins games · 43 · expected wins
# --------------------------------------------------------------------------- #


def what_wins(career, ids) -> pd.DataFrame:
    """For each match with a winner: did the winners have more of each thing than
    the losers?  % of games where the side with more won (draws of the measure
    left out)."""
    from . import partnerships as P
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.winner != "")]
    if m.empty:
        return pd.DataFrame(columns=["measure", "games", "won_pct", "better"])
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)]
    bat = career.batting[career.batting.match_id.isin(m.match_id) & career.batting.did_bat]
    bowl = career.bowling[career.bowling.match_id.isin(m.match_id)]
    st_ = P.stands(career, m.match_id)
    per = {}
    g_inn = inn.groupby(["match_id", "team"])
    per["Higher run rate"] = (g_inn.runs.sum() / g_inn.balls.sum().replace(0, np.nan) * 6, True)
    per["More fours"] = (bat.groupby(["match_id", "team"]).fours.sum(), True)
    per["More sixes"] = (bat.groupby(["match_id", "team"]).sixes.sum(), True)
    per["Higher top score (one batter)"] = (bat.groupby(["match_id", "team"]).runs.max(), True)
    stand = bars_for(kind_of_ids(career, ids))["stand"]
    per[f"More {stand}+ stands"] = (st_[st_.runs >= stand].groupby(["match_id", "team"]).size(), True)
    per["Best bowling figures (most wickets by one bowler)"] = (bowl.groupby(["match_id", "team"]).wickets.max(), True)
    ext = inn.assign(ex=inn.extras).groupby(["match_id", "opposition"]).ex.sum()
    ext.index = ext.index.set_names(["match_id", "team"])
    per["Fewer extras given away"] = (ext, False)
    if bowl.dots.notna().any():
        d = bowl[bowl.dots.notna()].groupby(["match_id", "team"]).agg(dots=("dots", "sum"), balls=("balls", "sum"))
        per["More dot balls bowled (share)"] = (d.dots / d.balls.replace(0, np.nan), True)
    per["Fewer wickets lost"] = (g_inn.wickets.sum(), False)
    rows = []
    games = list(zip(m.match_id.tolist(), m.winner.tolist(), m.loser.tolist()))
    for label, (series, more_is) in per.items():
        v = {k: x for k, x in zip(series.index.tolist(), series.tolist()) if x == x}         # ({(match, side): how much of it}; a side without any has none)
        both = [(v.get((i, w), 0), v.get((i, l), 0)) for i, w, l in games]
        n = sum(a != b for a, b in both)
        if n:
            rows.append(dict(measure=label, games=n, won_pct=sum(a != b and (a > b) == more_is for a, b in both) / n * 100))
    return pd.DataFrame(rows, columns=["measure", "games", "won_pct"]).sort_values("won_pct", ascending=False, kind="stable").reset_index(drop=True)


def expected_wins(career, ids) -> pd.DataFrame:
    """Pythagorean expected wins: each team's share of runs (per wicket in
    multi-day cricket) turned into an expected win %, with the power that fits
    these matches best.  Wins above expected = luck in close games, or knowing
    how to win them.  Out of the games one of the two sides won (`decided`): a draw
    was won by nobody, so nobody was due it (counted as a game to win, every draw
    was bad luck for both sides: with 20 of 62 drawn, all six sides of a Sheffield
    Shield had "won fewer than they deserve", until 30 December). In limited overs the runs too are those of the games somebody won: 270 made before the rain
    came, with no reply, were runs for and none against, and the side was due more wins for them (31 December)."""
    from .teamplay import games, record
    g = games(career, ids)
    if g.empty:
        return pd.DataFrame(columns=["team", "played", "decided", "won", "expected", "luck", "win_pct", "expected_pct"])
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)]
    multi = (g.kind == "multi").mean() > 0.5
    rows = []
    made: dict = {}             # {a match: [(side, runs, wickets) of each innings]}
    for i, side, r, w in zip(*(inn[c].tolist() for c in ("match_id", "team", "runs", "wickets"))):
        made.setdefault(i, []).append((side, r, w))
    for team, t in g.groupby("team"):
        those = t if multi else t[t.outcome.isin(("W", "L"))]
        mine = [x for i in dict.fromkeys(those.match_id.tolist()) for x in made.get(i, ())]
        (rf, wf), (ra, wa) = ([sum(x[k] for x in mine if (x[0] == team) == ours) for k in (1, 2)] for ours in (True, False))
        if multi:
            rf, ra = rf / max(wf, 1), ra / max(wa, 1)
        rec = record(t)
        n = rec["won"] + rec["lost"]
        if n and ra > 0:       # (a side with nothing but ties, draws and washouts has nothing to expect: "won 0 of 0, expected nan" until 25 December)
            rows.append(dict(team=team, played=rec["played"], decided=n, won=rec["won"], win_pct=rec["won"] / n * 100, rf=rf, ra=ra))
    if not rows:
        return pd.DataFrame(columns=["team", "played", "decided", "won", "expected", "luck", "win_pct", "expected_pct"])
    d = pd.DataFrame(rows)
    ratio = d.rf / d.ra.replace(0, np.nan)
    best, err = 2.0, np.inf
    r_, pct_, n_ = (x.to_numpy(dtype=float) for x in (ratio, d.win_pct, d.decided))
    for k in np.arange(1, 20.5, 0.5):
        e = r_ ** k / (1 + r_ ** k) * 100
        se = np.nansum((e - pct_) ** 2 * n_)
        if se < err:
            best, err = k, se
    d["expected_pct"] = ratio ** best / (1 + ratio ** best) * 100
    d["expected"] = d.expected_pct / 100 * d.decided
    d["luck"] = d.won - d.expected
    d.attrs["power"] = best
    return d.sort_values("luck", ascending=False, kind="stable").reset_index(drop=True)[
        ["team", "played", "decided", "won", "expected", "luck", "win_pct", "expected_pct"]]


# --------------------------------------------------------------------------- #
# 44 · match-winners · 45 · dependence
# --------------------------------------------------------------------------- #


def match_winners(career, ids) -> pd.DataFrame:
    """In every win, the player with the most points for the winners (points.py).  Per player: how many wins they were the main man in, and their
    share of their team's wins."""
    imp = impact(career, ids)
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.winner != "")]
    w = imp.merge(m[["match_id", "winner"]], on="match_id")
    w = w[w.team == w.winner]
    top = w.sort_values("points", ascending=False, kind="stable").groupby("match_id").head(1)
    wins = m.groupby("winner").size()
    g = top.groupby(["player", "team"]).agg(match_winning=("match_id", "size")).reset_index()
    g["team_wins"] = g.team.map(wins).fillna(0).astype(int)
    g["share"] = g.match_winning / g.team_wins.replace(0, np.nan) * 100
    return g.sort_values(["match_winning", "share"], ascending=False).reset_index(drop=True)


LEAN_DAYS = 5       # good days and quiet ones needed before a side is said to lean on somebody


def leans_most(d: pd.DataFrame) -> pd.DataFrame:
    """The one each side leans on most, from everyone's games, fired, pct_fired, pct_not, usual (%) and gap: see `dependence`."""
    d = d.dropna(subset=["gap"])
    a, b, k = d.fired, d.games - d.fired, LEAN_DAYS
    d = d.assign(enough=(a >= k) & (b >= k), sure=(a * d.pct_fired + k * d.usual) / (a + k) - (b * d.pct_not + k * d.usual) / (b + k))
    d = d.sort_values(["enough", "sure", "player"], ascending=[False, False, True]).groupby("team").head(1)
    return d.sort_values(["enough", "sure", "team"], ascending=[False, False, True]).drop(columns=["enough", "sure", "usual"]).reset_index(drop=True)


def dependence(career, ids, min_games: int = 5) -> pd.DataFrame:
    """For every team, its most important player: team win % when they made a big
    score or took a haul ('fired': 50+ or 3+ wickets in T20, 50+ or 4+ in one-day,
    100+ or 5+ in Tests) against when they didn't.  A big gap means the team leans
    on them. At least LEAN_DAYS of each (fewer, only when nobody has as many), and picked by the gap with LEAN_DAYS games at the side's usual added to each,
    so three good days can't decide it."""
    kind = kind_of_ids(career, ids)
    bar = bars_for(kind)
    out = _outcomes(career, ids)
    played = _matches_of(career, ids)
    played = played.assign(result=[out.get((a, t), "NR") for a, t in zip(played.match_id, played.team)])
    b = career.batting[career.batting.match_id.isin(ids)]
    w = career.bowling[career.bowling.match_id.isin(ids)]
    fired = set(zip(b[b.runs >= bar["big"]].match_id, b[b.runs >= bar["big"]].player)) | set(
        zip(w[w.wickets >= bar["haul"]].match_id, w[w.wickets >= bar["haul"]].player))
    played["fired"] = [(a, p) in fired for a, p in zip(played.match_id, played.player)]
    rows = []
    for (team, player), g in played.groupby(["team", "player"]):
        yes, no = g[g.fired], g[~g.fired]
        if len(g) < min_games or len(yes) < 2 or len(no) < 2:
            continue
        rows.append(dict(team=team, player=player, games=len(g), fired=len(yes), pct_fired=_win_pct(yes.result),
                         pct_not=_win_pct(no.result), usual=_win_pct(g.result)))
    d = pd.DataFrame(rows, columns=["team", "player", "games", "fired", "pct_fired", "pct_not", "usual"])
    d["gap"] = d.pct_fired - d.pct_not
    d = leans_most(d)
    d.attrs.update(big=bar["big"], haul=bar["haul"])
    return d


# --------------------------------------------------------------------------- #
# 46 · style maps · 47 · boom or bust
# --------------------------------------------------------------------------- #


def batting_styles(bat: pd.DataFrame, base) -> pd.DataFrame:
    """Quadrant for every batter in a stat table: average v strike rate against the section's."""
    d = bat[bat.average.notna() & bat.strike_rate.notna()].copy()
    hi_a, hi_s = d.average >= base.average, d.strike_rate >= base.strike_rate
    d["style"] = np.select([hi_a & hi_s, hi_a & ~hi_s, ~hi_a & hi_s], ["Scores lots, scores fast", "Scores lots, steadily",
                                                                        "Fast but out often"], "Slow and out often")
    return d


def bowling_styles(bowl: pd.DataFrame, base) -> pd.DataFrame:
    d = bowl[bowl.strike_rate.notna() & bowl.economy.notna()].copy()
    lo_s, lo_e = d.strike_rate <= base.bowl_strike_rate, d.economy <= base.economy
    d["style"] = np.select([lo_s & lo_e, lo_s & ~lo_e, ~lo_s & lo_e], ["Wicket-taker and tight", "Wicket-taker but costly",
                                                                        "Tight but few wickets"], "Costly and few wickets")
    return d


def boom_or_bust(career, ids, min_innings: int = 8) -> pd.DataFrame:
    """How a batter's scores are spread: % of failures (out for under 10: an unbeaten 6 is none) and % of big
    ones (30+ in T20, 50+ in one-day, 100+ in Tests), and how much the scores bounce
    around (spread compared with their average).  Labels: boom or bust, steady, ..."""
    kind = kind_of_ids(career, ids)
    big = bars_for(kind)["boom"]
    inn = innings(career, ids)
    rows = []
    for p, g in inn.groupby("player"):
        if len(g) < min_innings:
            continue
        mean = g.runs.mean()
        cv = g.runs.std(ddof=0) / mean if mean else np.nan
        rows.append(dict(player=p, team=g.team.iloc[-1], innings=len(g), mean=mean,
                         low_pct=((g.runs < 10) & g.out.astype(bool)).mean() * 100, big_pct=(g.runs >= big).mean() * 100, spread=cv))
    d = pd.DataFrame(rows, columns=["player", "team", "innings", "mean", "low_pct", "big_pct", "spread"])
    if d.empty:
        return d.assign(label=[])
    lo, bg = d.low_pct.median(), d.big_pct.median()
    d["label"] = np.select([(d.low_pct > lo) & (d.big_pct > bg), (d.low_pct <= lo) & (d.big_pct > bg),
                            (d.low_pct <= lo) & (d.big_pct <= bg)],
                           ["Boom or bust", "Reliable and big", "Steady, rarely big"], "Struggling")
    d.attrs.update(big=big, low_median=lo, big_median=bg)
    return d.sort_values("spread", ascending=False, kind="stable").reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 59 · batting order helper · 60 · bowling plan · 63 · knocking on the door · 65 · pairs
# --------------------------------------------------------------------------- #

GROUPS = {"Openers (1–2)": [1, 2], "No. 3": [3], "4 and 5": [4, 5], "6 and 7": [6, 7], "8 to 11": [8, 9, 10, 11]}


def batting_order(career, ids, team: str, min_innings: int = 2) -> pd.DataFrame:
    """For a team's batters: runs per innings and strike rate in each position
    group, against the section's average batter there.  `best` is the group where
    they beat that average by most (with at least `min_innings` there)."""
    inn = innings(career, ids)
    group_of = {p: g for g, ps in GROUPS.items() for p in ps}
    inn = inn.assign(group=inn.position.map(group_of))
    base = inn.groupby("group").agg(r=("runs", "sum"), n=("runs", "size"), b=("balls", "sum"))
    base_rpi = base.r / base.n
    mine = inn[inn.team == team]
    rows = []
    for (p, grp), g in mine.groupby(["player", "group"]):
        balls, outs = int(g.balls.sum()), int(g.out.sum())
        # no balls faced: no strike rate; never out: no average (not runs × 100, or the runs themselves)
        rows.append(dict(player=p, group=grp, innings=len(g), runs=int(g.runs.sum()), balls=balls,
                         per_innings=g.runs.mean(), strike_rate=g.runs.sum() / balls * 100 if balls else np.nan,
                         average=g.runs.sum() / outs if outs else np.nan,
                         vs_avg=g.runs.mean() - base_rpi.get(grp, np.nan)))
    d = pd.DataFrame(rows, columns=["player", "group", "innings", "runs", "balls", "per_innings", "strike_rate", "average",
                                    "vs_avg"])
    if d.empty:
        return d.assign(best=[])
    q = _settled_spots(d[d.innings >= min_innings])
    best = q.sort_values("vs_avg", ascending=False, kind="stable").groupby("player").head(1).set_index("player").group
    # "" where no group has enough innings (not fillna: with no one qualifying the column is numbers, not text)
    d["best"] = d.player.map(lambda p: best.get(p, ""))
    d.attrs["base"] = base_rpi.to_dict()
    return d


SPOT_FROM = 5   # innings in a batting spot before it can beat a spot they've batted in far more


def _settled_spots(d: pd.DataFrame) -> pd.DataFrame:
    """Each player's spots with SPOT_FROM innings or more, when they have any (16 December, the owner's save: M Gates
    was picked to open from 2 innings there, +108, over 234 innings at 4 and 5); a player with none that long keeps
    the short ones."""
    if d.empty:
        return d
    long_ = d.innings >= SPOT_FROM
    has_long = long_.groupby(d.player).transform("any")
    return d[long_ | ~has_long]


def _share_out(worth: np.ndarray) -> list[int]:
    """For each row its column, no column twice, so that what they're worth adds up to most (the Hungarian method; at least as many columns as rows)."""
    n, m = worth.shape
    u, v, row_of = np.zeros(n + 1), np.zeros(m + 1), np.zeros(m + 1, dtype=int)
    for i in range(1, n + 1):
        row_of[0], j0 = i, 0
        least, before, seen = np.full(m + 1, np.inf), np.zeros(m + 1, dtype=int), np.zeros(m + 1, dtype=bool)
        while row_of[j0]:
            seen[j0] = True
            i0 = row_of[j0]
            cost = np.append(np.inf, -worth[i0 - 1] - u[i0] - v[1:])
            closer = ~seen & (cost < least)
            least[closer], before[closer] = cost[closer], j0
            j1 = int(np.argmin(np.where(seen, np.inf, least)))
            step = least[j1]
            u[row_of[seen]] += step
            v[seen] -= step
            least[~seen] -= step
            j0 = j1
        while j0:
            row_of[j0] = row_of[before[j0]]
            j0 = int(before[j0])
    out = [0] * n
    for j in range(1, m + 1):
        if row_of[j]:
            out[row_of[j] - 1] = j - 1
    return out


def suggested_order(order: pd.DataFrame, recent_players: list[str] | None = None) -> pd.DataFrame:
    """The seven who make most between them against the average at the places they'd bat: every way of filling the seven places is weighed, and the one that adds up
    to most is taken (among equals: more innings there). Until 31 December each place took the best one left for it, from the top down: a batter 13 runs above the
    average at 4 and 5 went in at 3 for one more there, and the side was ten runs an innings the poorer."""
    cols = ["slot", "player", "group", "vs_avg", "innings"]
    slots = [("1", "Openers (1–2)"), ("2", "Openers (1–2)"), ("3", "No. 3"), ("4", "4 and 5"), ("5", "4 and 5"),
             ("6", "6 and 7"), ("7", "6 and 7")]
    if order.empty:
        return pd.DataFrame(columns=cols)
    pool = order if not recent_players else order[order.player.isin(recent_players)]
    pool = _settled_spots(pool[pool.innings >= 2])
    pool = pool[pool.group.isin(list(GROUPS)[:4]) & pool.vs_avg.notna()].sort_values(["vs_avg", "innings", "player"], ascending=[False, False, True], kind="stable")
    if pool.empty:
        return pd.DataFrame(columns=cols)
    there = {(r.player, r.group): r for r in pool.itertuples()}
    who = sorted(set(pool.player))
    # (a place filled by somebody who bats there comes before any runs; the last columns are an empty place)
    worth = np.array([[10_000 + there[p, g].vs_avg + 1e-7 * there[p, g].innings if (p, g) in there else 0.0 for p in who] + [0.0] * len(slots) for _, g in slots])
    rows = [there.get((who[j], g)) if j < len(who) else None for j, (_, g) in zip(_share_out(worth), slots)]
    for i, j in ((0, 1), (3, 4), (5, 6)):          # (two at one spot: the better of the two first)
        rows[i], rows[j] = sorted((rows[i], rows[j]), key=lambda r: (r is None, r and (-r.vs_avg, -r.innings, r.player)))
    used, out = {r.player for r in rows if r is not None}, []
    for (slot, _), r in zip(slots, rows):
        if r is None:        # nobody (left) has batted there: the best remaining batter anywhere in the top 7
            rest = pool[~pool.player.isin(used)]
            if rest.empty:
                continue
            r = next(rest.itertuples())
            used.add(r.player)
        out.append(dict(slot=slot, player=r.player, group=r.group, vs_avg=r.vs_avg, innings=int(r.innings)))
    return pd.DataFrame(out, columns=cols)


def bowling_plan(career, ids, team: str, min_balls: int = 30) -> pd.DataFrame:
    """For a team's bowlers: where their wickets come from (top order 1-3, middle
    4-7, tail 8-11), economy and strike rate against the section's, and a plain tag."""
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.out & (career.batting.bowler != "")]
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.team == team)]
    allw = career.bowling[career.bowling.match_id.isin(ids)]
    econ0 = allw.runs.sum() / max(allw.balls.sum(), 1) * 6
    sr0 = allw.balls.sum() / max(allw.wickets.sum(), 1)
    avg0 = allw.runs.sum() / max(allw.wickets.sum(), 1)
    by_average = bars_for(kind_of_ids(career, ids))["bowl_measure"] == "average"  # Tests: cost per wicket matters
    rows = []
    for p, g in w.groupby("player"):
        if g.balls.sum() < min_balls:
            continue
        mine = b[(b.bowler == p) & (b.opposition == team)]
        top, mid, tail = (mine.position <= 3).sum(), ((mine.position >= 4) & (mine.position <= 7)).sum(), (mine.position >= 8).sum()
        wk = int(g.wickets.sum())
        econ = g.runs.sum() / g.balls.sum() * 6
        sr = g.balls.sum() / wk if wk else np.nan
        tags = []
        if wk and top / max(top + mid + tail, 1) >= 0.45 and top >= 3:
            tags.append("Top-order hunter")
        if wk and tail / max(top + mid + tail, 1) >= 0.45 and tail >= 3:
            tags.append("Tail cleaner")
        if by_average:
            avg = g.runs.sum() / wk if wk else np.inf
            tags.append("No wicket yet" if not wk else "Cheap wickets" if avg <= avg0 * 0.9 else "Costly wickets" if avg >= avg0 * 1.1
                        else "Around average cost")
        else:
            tags.append("Cheap" if econ <= econ0 * 0.95 else "Costly" if econ >= econ0 * 1.05 else "Around average cost")
        if np.isfinite(sr) and sr <= sr0 * 0.9:
            tags.append("Strikes often")
        rows.append(dict(player=p, innings=len(g), balls=int(g.balls.sum()), runs=int(g.runs.sum()), wickets=wk, top=int(top),
                         middle=int(mid), tail=int(tail), economy=econ, strike_rate=sr, tags=" · ".join(tags) if len(g) >= 5 else "Too early to say"))          # (as everywhere: nothing is said of anybody from under five)
    d = pd.DataFrame(rows, columns=["player", "innings", "balls", "runs", "wickets", "top", "middle", "tail", "economy",
                                    "strike_rate", "tags"])
    d = d.sort_values("wickets", ascending=False, kind="stable").reset_index(drop=True)
    d.attrs.update(economy=econ0, strike_rate=sr0, average=avg0, by_average=by_average)
    return d


def knocking(career, ids, team: str, share: float = 0.4, job=None) -> pd.DataFrame:
    """Players who played under `share` of the team's games here but did well
    when they did: runs per innings or wickets per innings above the team's
    regulars' (more games) median. `job`: a player's name to "bat", "bowl" or "both", what they're in a side for: a bowler is
    here on wickets alone and a batter on runs alone (the owner, 23 December: "the bowlers get bowlers stats only"), and so is the bar: a bowler is held
    against the regular bowlers (with the batters who send down an odd over among them, "regulars" took 0.3 wickets an innings and every bowler on the
    fringe beat that, until 30 December). A side with no regular at that job (they take turns): everybody who does it for them."""
    tm = career.matches[career.matches.match_id.isin(ids) & ((career.matches.home == team) | (career.matches.away == team))]
    n = len(tm)
    if not n:
        return pd.DataFrame(columns=["player", "games", "runs_per_inns", "wkts_per_inns", "why"])
    b = career.batting[career.batting.match_id.isin(tm.match_id) & (career.batting.team == team)]
    w = career.bowling[career.bowling.match_id.isin(tm.match_id) & (career.bowling.team == team) & (career.bowling.balls > 0)]
    games = b.groupby("player").match_id.nunique()
    rpi = b[b.did_bat].groupby("player").runs.mean()
    wpi = w.groupby("player").wickets.mean()
    regular = games[games >= n * share].index
    # the regulars who batted (or bowled): one who never did has no figure to set the bar (all their games abandoned)
    does_ = {p: job(p) if job else "both" for p in games.index}
    bars = {}
    for what, per, other in (("bat", rpi, "bowl"), ("bowl", wpi, "bat")):
        at_it = [p for p in per.index if does_.get(p) != other]
        those = [p for p in at_it if p in set(regular)]
        bars[what] = (per.reindex(those or at_it).dropna().median(), "regulars" if those else "the side's " + ("batters" if what == "bat" else "bowlers"))
    (bar_r, r_who), (bar_w, w_who) = bars["bat"], bars["bowl"]
    rows = []
    for p, k in games.items():
        if k >= n * share:
            continue
        why, does = [], does_[p]
        r, wk = rpi.get(p, np.nan) if does != "bowl" else np.nan, wpi.get(p, np.nan) if does != "bat" else np.nan
        if np.isfinite(r) and np.isfinite(bar_r) and r > bar_r and b[(b.player == p) & b.did_bat].shape[0] >= 1:
            why.append(f"{r:.1f} runs an innings ({r_who} {bar_r:.1f})")
        if np.isfinite(wk) and np.isfinite(bar_w) and wk > bar_w:
            why.append(f"{wk:.1f} wickets an innings ({w_who} {bar_w:.1f})")
        if why:
            rows.append(dict(player=p, games=int(k), runs_per_inns=r, wkts_per_inns=wk, why=" · ".join(why)))
    return pd.DataFrame(rows, columns=["player", "games", "runs_per_inns", "wkts_per_inns", "why"]) \
        .sort_values("games", ascending=False, kind="stable").reset_index(drop=True)


def batting_pairs(career, ids, team: str = "", min_stands: int = 2) -> pd.DataFrame:
    """Batting partners (only stands where the scorecard tells us who batted together)."""
    from . import partnerships as P
    s = P.stands(career, ids)
    s = s[s.known]
    if team:
        s = s[s.team == team]
    s = s.assign(pair=[" & ".join(sorted([a, b])) for a, b in zip(s.batter1, s.batter2)])
    stand = bars_for(kind_of_ids(career, ids))["stand"]
    s = s.assign(broken=~s.unbroken.astype(bool), big=(s.runs >= stand).astype("int64"))
    g = s.groupby(["pair", "team"]).agg(stands=("runs", "size"), runs=("runs", "sum"), best=("runs", "max"), broken=("broken", "sum"), big_stands=("big", "sum")).reset_index()
    # the average is over the stands that were broken, as a batting average is over the times out (one meaning)
    g["average"] = g.runs / g.broken.replace(0, np.nan)
    g = g[g.stands >= min_stands].sort_values("runs", ascending=False, kind="stable").reset_index(drop=True)
    g.attrs["stand"] = stand
    return g


def bowling_pairs(career, ids, team: str = "", min_innings: int = 3) -> pd.DataFrame:
    """Two bowlers who bowled in the same innings: their combined wickets, runs and economy."""
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
    if team:
        w = w[w.team == team]
    # (in plain lists: 24 December, a table for every innings there was took nine seconds)
    spells: dict = {}
    for mid, no, tm, *x in zip(*(w[c].tolist() for c in ("match_id", "innings_no", "team", "player", "wickets", "runs", "balls"))):
        spells.setdefault((mid, no, tm), []).append(x)
    pairs: dict = {}
    for (_, _, tm), ps in spells.items():
        ps.sort(key=lambda x: x[0])
        for i, (p, *a) in enumerate(ps):
            for q, *b in ps[i + 1:]:
                t = pairs.setdefault((p, q, tm), [0, 0, 0, 0])
                t[0], t[1], t[2], t[3] = t[0] + 1, t[1] + a[0] + b[0], t[2] + a[1] + b[1], t[3] + a[2] + b[2]
    rows = sorted((f"{p} & {q}", tm, *t) for (p, q, tm), t in pairs.items())
    g = pd.DataFrame(rows, columns=["pair", "team", "innings", "wickets", "runs", "balls"])
    g["per_innings"] = g.wickets / g.innings
    g["economy"] = g.runs / g.balls.replace(0, np.nan) * 6
    return g[g.innings >= min_innings].sort_values(["per_innings", "economy"], ascending=[False, True]).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 64 · record watch
# --------------------------------------------------------------------------- #


def record_watch(career, section: str) -> pd.DataFrame:
    """Records that could fall soon in a section: the all-time career runs and
    wickets (players within 15%), and this season's runs and wickets (players
    within 25% while the season is on). Only players still playing chase one."""
    from .extras import season_in_progress
    m = career.matches[career.matches.section == section]
    ids = m.match_id
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
    w = career.bowling[career.bowling.match_id.isin(ids)]
    rows = []
    for what, t in (("Career runs", b.groupby("player").runs.sum()), ("Career wickets", w.groupby("player").wickets.sum())):
        if len(t) < 2:
            continue
        t = t.sort_values(ascending=False, kind="stable")
        holder, best, rest = t.index[0], t.iloc[0], t.iloc[1:]
        for p, v in rest[rest.index.isin(_still(career, [section]))].head(5).items():
            if best and v >= best * 0.85:
                rows.append(dict(record=what, holder=holder, record_value=int(best), chaser=p, now=int(v),
                                 needed=int(best - v + 1)))
    info = season_in_progress(career, section)
    if info is not None:
        cur = info[0]
        bs = b.merge(m[["match_id", "season"]], on="match_id")
        ws = w.merge(m[["match_id", "season"]], on="match_id")
        for what, col, d in (("Runs in a season", "runs", bs), ("Wickets in a season", "wickets", ws)):
            per = d.groupby(["season", "player"])[col].sum()
            if cur not in per.index.get_level_values(0) or (per.index.get_level_values(0) == cur).all():
                continue
            # (a player who has gone past the best season there was holds the record now: they used to be "chasing" it, and to need −83 more)
            (s_, holder), best = per.idxmax(), per.max()
            now = per.xs(cur, level=0).sort_values(ascending=False, kind="stable")
            for p, v in now.head(5).items():
                if best and v >= best * 0.75 and (s_, holder) != (cur, p):
                    rows.append(dict(record=what, holder=f"{holder} ({s_})", record_value=int(best), chaser=p,
                                     now=int(v), needed=int(best - v + 1)))
    return pd.DataFrame(rows, columns=["record", "holder", "record_value", "chaser", "now", "needed"])

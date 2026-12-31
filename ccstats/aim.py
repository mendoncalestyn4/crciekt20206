"""Three stage 2 pieces from what the scorecards record exactly.

- Who carries the team: each player's runs out of all the team's runs (the totals as printed, extras included) and
  their wickets out of all the wickets the team's bowlers took, in these matches (the same counting as the Player
  page's share of the team).
- The usual score at each wicket: the team's typical (median) score when each wicket fell, against their opponents' in
  the same games, with the highest and lowest.
- The score to aim for: how many to make batting first to win against a team, at home, away or neutral, the way the
  plan sets out (section 14, below); in multi-day cricket the first-innings totals that won, drew and lost instead.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .bygroup import rows_of
from .insights import first_innings
from .stats import begun_in, poss
from .stats import on_day



# --------------------------------------------------------------------------- who carries the team
def team_shares(career, ids, team: str) -> pd.DataFrame:
    """Every player of the team in these matches: matches, runs and their share of the team's runs off the bat (extras
    are no one's, so the shares add up to 100%), wickets and their
    share of the team's wickets, most runs first. Columns: player, matches, runs, run_share, wickets, wicket_share
    (shares in %); attrs team_runs, team_wickets, team_matches."""
    cols = ["player", "matches", "runs", "run_share", "wickets", "wicket_share"]
    # (the side's own rows, found once for every side there is: searched for among everybody's, every side of the career took six seconds)
    ids = ids if isinstance(ids, (pd.Series, tuple, frozenset)) else tuple(ids)
    mids = {i for side in ("home", "away") for i in rows_of(career, career.matches, side, team, ids).match_id.tolist()}
    bat, bowl = (rows_of(career, t, "team", team, ids) for t in (career.batting, career.bowling))
    team_runs, team_wkts = int(bat[bat.did_bat].runs.sum()), int(bowl.wickets.sum())   # runs off the bat: extras are no one's
    if bat.empty:
        out = pd.DataFrame(columns=cols)
    else:
        played = bat.groupby("player").match_id.nunique()
        runs = bat[bat.did_bat].groupby("player").runs.sum().reindex(played.index, fill_value=0)
        wkts = bowl.groupby("player").wickets.sum().reindex(played.index, fill_value=0)
        out = pd.DataFrame({"player": played.index, "matches": played.values.astype(int), "runs": runs.values.astype(int),
                            "wickets": wkts.values.astype(int)})
        out["run_share"] = out.runs / team_runs * 100 if team_runs else 0.0
        out["wicket_share"] = out.wickets / team_wkts * 100 if team_wkts else 0.0
        out = out.sort_values(["runs", "wickets", "player"], ascending=[False, False, True]).reset_index(drop=True)[cols]
    out.attrs.update(team_runs=team_runs, team_wickets=team_wkts, team_matches=len(mids))
    return out


# --------------------------------------------------------------------------- the usual score at each wicket
def usual_by_wicket(career, ids, team: str) -> pd.DataFrame:
    """For each wicket: the team's usual score when it falls (`extras.usual_falls`; and in how many innings), the highest and lowest, and
    the opponents' in the same games (as whole runs, a half rounded up). Only wickets that fell in at least 30% of the team's innings (later ones
    fall too rarely for a fair usual), and only as far as the usual is a score they've had there. Columns: wicket, usual, innings, best, worst, opp_usual, opp_innings."""
    cols = ["wicket", "usual", "innings", "best", "worst", "opp_usual", "opp_innings"]
    mids = set(career.matches[career.matches.match_id.isin(ids)
                              & ((career.matches.home == team) | (career.matches.away == team))].match_id)
    f = career.fow[career.fow.match_id.isin(mids)]
    mine, theirs = f[f.team == team], f[f.team != team]
    n_inns = begun_in(career)[begun_in(career).match_id.isin(mids) & (begun_in(career).team == team)].shape[0]
    if mine.empty or not n_inns:
        return pd.DataFrame(columns=cols)
    from .extras import usual_falls
    g = mine.groupby("wicket").score.agg(innings="size", best="max", worst="min")
    g["usual"] = pd.Series(usual_falls(mine), dtype=float).reindex(g.index)
    o = theirs.groupby("wicket").score.agg(opp_innings="size")
    o["opp_usual"] = pd.Series(usual_falls(theirs), dtype=float).reindex(o.index)
    out = g.join(o, how="left").reset_index()
    out = out[out.innings >= 0.3 * n_inns]
    # (and the list ends where the few innings that lost so many were all poorer, or all better, than the usual one so far: "usually 178/8" over a highest of 156, 30 December)
    odd = ((out.usual > out.best) | (out.usual < out.worst)).to_numpy()
    out = out[:int(odd.argmax())] if odd.any() else out
    # whole runs, halves always rounded up (both sides alike, so the difference between them stays exact)
    out["usual"] = np.floor(out.usual + 0.5).astype(int)
    out["opp_usual"] = np.floor(out.opp_usual + 0.5).astype("Int64")
    return out[cols].reset_index(drop=True)


# --------------------------------------------------------------------------- the score to aim for
# How it's worked out (the plan, section 14, as checked on 25 October):
# - the chance of winning against the total made batting first, from every finished game without rain; how fast it
#   rises is shared by all cricket of the same length (T20Is with the IPL, the Blast and the Hundred; ODIs with the
#   domestic one-day cups), and each competition keeps its own level of totals;
# - what playing at home is worth, in runs, from every team's home and away games there: it starts near nothing and
#   grows only as the games show it;
# - how well a team bats, and how well a team bowls, in runs above or below the usual first-innings total there,
#   pulled towards the usual until there are enough games (5 games count half).
# Each game's own adjustment comes from other games only (the side batting first's bowling from the games it bowled
# first, the side chasing's batting from the games it batted first), so how often it calls past games right is each
# game judged from all the others (the curve is fitted again without the game, too).
LENGTH = {"T20": "t20", "T20I": "t20", "The Hundred": "t20", "ODI": "one", "List A": "one", "Test": "multi",
          "First-class": "multi"}
HALF = 5        # games that count half: a team's batting or bowling from n games counts n / (n + 5) of the way
HOME_HALF = 30  # home and away games that count half for what home is worth
FEW = 10        # fewer games than this behind a target: "few games, treat with care"
VENUES = ("home", "away", "neutral")
LOGIT70 = math.log(0.7 / 0.3)


def _first_innings_all(career) -> pd.DataFrame:
    """Every finished, rain-free one-innings game's first innings, with its section and length of game, the two sides,
    where it was from the side batting first's view, and whether that side won (draws, ties and no-results out)."""
    m = career.matches
    d = first_innings(career, set(m.match_id))
    d = d[d.outcome.isin(["won", "lost"])].copy()
    mm = m.set_index("match_id")
    d["section"] = d.match_id.map(mm.section)
    d["length"] = d.format.map(LENGTH).fillna("t20")
    d = d[d.length != "multi"]
    home, away = d.match_id.map(mm.home), d.match_id.map(mm.away)
    d["opp"] = np.where(d.team == home, away, home)
    neutral = d.match_id.map(mm.neutral).astype(bool)
    d["venue"] = np.where(neutral, "neutral", np.where(d.team == home, "home", "away"))
    d["won"] = (d.outcome == "won").astype(float)
    d["runs"] = d.runs.astype(float)
    return d.reset_index(drop=True)


def _fit(z: np.ndarray, sec: np.ndarray, n_sec: int, y: np.ndarray, start=None, ridge: float = 1.0) -> np.ndarray:
    """Chance of winning = 1 / (1 + e^-(slope × z + level of the competition)): one slope, a level for each competition
    (kept near nought with a small pull, so a competition with few games leans on the rest). Newton's method."""
    # (the rows are one total and one competition each, so the sums are worked out per competition straight away
    # rather than through a table of noughts: the same steps, many times faster, 16 December)
    w = np.zeros(1 + n_sec) if start is None else start.copy()
    pen = np.full(1 + n_sec, ridge)
    pen[0] = 0.0
    zz = z * z
    for _ in range(60):
        p = 1 / (1 + np.exp(-np.clip(w[0] * z + w[1:][sec], -30, 30)))
        r = y - p
        q = p * (1 - p)
        g = np.empty(1 + n_sec)
        g[0] = r @ z
        g[1:] = np.bincount(sec, r, n_sec)
        g -= pen * w
        H = np.diag(pen + 1e-9)
        H[0, 0] += q @ zz
        H[0, 1:] = H[1:, 0] = np.bincount(sec, q * z, n_sec)
        H[1:, 1:] += np.diag(np.bincount(sec, q, n_sec))
        step = np.linalg.solve(H, g)
        w = w + step
        if np.max(np.abs(step)) < 1e-9:
            break
    return w


def _strengths(d: pd.DataFrame) -> dict:
    """Per competition: the usual first-innings total; each team's batting (its first-innings totals) and bowling (the
    totals made against it when it bowled first) in runs above or below the usual, pulled to the usual (n / (n + 5)),
    with how many games each rests on; and what home is worth in runs (n / (n + 30) of what the games show)."""
    out = {}
    for sec, g in d.groupby("section"):
        usual = float(g.runs.mean())
        dev = g.runs - usual
        bat = dev.groupby(g.team).agg(["sum", "size"])
        bowl = dev.groupby(g.opp).agg(["sum", "size"])
        hv = g[g.venue != "neutral"]
        if len(hv) and (hv.venue == "home").any() and (hv.venue == "away").any():
            raw = (float((hv.runs[hv.venue == "home"] - usual).mean()) - float((hv.runs[hv.venue == "away"] - usual).mean())) / 2
            home = raw * len(hv) / (len(hv) + HOME_HALF)
        else:
            home = 0.0
        out[sec] = dict(usual=usual, home=home, home_games=int(len(hv)),
                        bat={t: (float(r["sum"]) / (r["size"] + HALF), int(r["size"])) for t, r in bat.iterrows()},
                        bowl={t: (float(r["sum"]) / (r["size"] + HALF), int(r["size"])) for t, r in bowl.iterrows()})
    return out


def _adjusted(d: pd.DataFrame, st: dict) -> np.ndarray:
    """Each first-innings total as an even-sides total: made against a strong bowling side and the chasers' batting
    taken out, and home counted (home worth +, away −): the total that would mean the same on level terms."""
    out = np.empty(len(d))
    for i, r in enumerate(d.itertuples()):
        s = st[r.section]
        bowl = s["bowl"].get(r.team, (0.0, 0))[0]      # the setters' own bowling (from the games they bowled first)
        bat = s["bat"].get(r.opp, (0.0, 0))[0]         # the chasers' batting (from the games they batted first)
        v = 1 if r.venue == "home" else -1 if r.venue == "away" else 0
        out[i] = r.runs - bowl - bat + v * s["home"]
    return out


def _calls(z: np.ndarray, sec: np.ndarray, n_sec: int, y: np.ndarray, w: np.ndarray, ridge: float = 1.0) -> np.ndarray:
    """Each game judged from all the others: whether the curve fitted again without it (`_fit`, from `w`, the whole's) calls it right. The first step of
    that fit is taken for every game at once (the sums without a game are the whole's less its own); where what is left after it could still change
    the call, the game is fitted again to the end. (24 December: 3,400 fits one after the other took a second of My team.)"""
    c = w[1:]
    p = 1 / (1 + np.exp(-np.clip(w[0] * z + c[sec], -30, 30)))
    r, q = y - p, p * (1 - p)
    a, b, d = q @ (z * z) + 1e-9, np.bincount(sec, q * z, n_sec), ridge + 1e-9 + np.bincount(sec, q, n_sec)
    g0, g = r @ z, np.bincount(sec, r, n_sec) - ridge * c
    bi, di, gi = b[sec] - q * z, d[sec] - q, g[sec] - r
    left = (b * b / d).sum() - (b * b / d)[sec] + bi * bi / di
    pull = (b * g / d).sum() - (b * g / d)[sec] + bi * gi / di
    s0 = ((g0 - r * z) - pull) / ((a - q * z * z) - left)
    s1 = (gi - bi * s0) / di
    by = (w[0] + s0) * z + c[sec] + s1                      # how far from even it's called
    size = np.abs(s0) * (1 + np.abs(z)) + np.abs(s1)          # (what's left after a step is of the order of its square)
    right = (by > 0) == (y == 1)
    keep = np.ones(len(z), bool)
    for i in np.nonzero(~(np.abs(by) > 20 * size ** 2 + 1e-6))[0]:
        keep[i] = False
        wi = _fit(z[keep], sec[keep], n_sec, y[keep], start=w)
        keep[i] = True
        right[i] = ((wi[0] * z[i] + wi[1 + sec[i]]) > 0) == (y[i] == 1)
    return right


def _games_of(career, length: str) -> pd.Series:
    return career.matches.match_id[career.matches.format.map(LENGTH).fillna("t20") == length]


def rests_on(career, length: str) -> str:
    """The exact contents of the games one length's fit is learnt from."""
    from .keep import on_career, set_print
    return on_career(career, ("aim_rests_on", length), lambda: set_print(career, _games_of(career, length)))


def model(career, length: str) -> dict | None:
    """The fit for one length of game (every competition of it in the career), or None with too few games for it. Kept under those games: a Test
    changes nothing about what a T20 total is worth."""
    from .keep import by_matches
    return by_matches(career, "aim_model", _games_of(career, length), lambda: _model(career, length), ("ccstats.aim",), extra=(length,))


TELLS = 0.3       # how much a total one spread above the usual has to add to the chance (log-odds) before anything is said by it. It is 1 to 3 in every career with thirty
#                   games of a length; in one with a handful it can come to nothing, and "7,618,391,576,861,538 for an even game" (25 December)


def _model(career, length: str) -> dict | None:
    d = _first_innings_all(career)
    d = d[d.length == length].reset_index(drop=True)
    if len(d) < 2 or d.won.nunique() < 2:
        return None
    st = _strengths(d)
    secs = sorted(d.section.unique())
    si = {s: i for i, s in enumerate(secs)}
    sec = d.section.map(si).to_numpy()
    mean_s = d.groupby("section").runs.transform("mean").to_numpy()
    sd = float(d.runs.std()) or 1.0
    adj = _adjusted(d, st)
    z = (adj - mean_s) / sd           # each competition's totals about its own usual
    z0 = (d.runs.to_numpy() - mean_s) / sd
    y = d.won.to_numpy()
    w = _fit(z, sec, len(secs), y)
    w0 = _fit(z0, sec, len(secs), y)
    if w[0] < TELLS:                  # more runs must mean more wins, or the fit says nothing about totals
        return None
    # each game judged from all the others: the curve fitted again without it (its adjustment already is)
    right, right0 = _calls(z, sec, len(secs), y, w), _calls(z0, sec, len(secs), y, w0)
    d = d.assign(right=right, right0=right0)
    return dict(w=w, sd=sd, secs=si, st=st, games=d.groupby("section").size().to_dict(),
                right=d.groupby("section").right.mean().to_dict(), right0=d.groupby("section").right0.mean().to_dict(),
                low=d.groupby("section").runs.min().to_dict(), high=d.groupby("section").runs.max().to_dict())


def targets(fit: dict, section: str, me: str, opp: str, venue: str) -> dict:
    """For `me` batting first against `opp` at `venue`: the total for an even game and for a 70% chance, and the games
    each part rests on."""
    s = fit["st"][section]
    a = fit["w"][1 + fit["secs"][section]]
    slope = fit["w"][0]
    bowl, n_bowl = s["bowl"].get(me, (0.0, 0))      # how well you bowl (when you bowl second, after setting a total)
    bat, n_bat = s["bat"].get(opp, (0.0, 0))        # how well they bat (chasing it)
    v = 1 if venue == "home" else -1 if venue == "away" else 0
    def total(logit):
        return s["usual"] + (logit - a) / slope * fit["sd"] + bowl + bat - v * s["home"]
    return dict(even=total(0.0), seventy=total(LOGIT70), my_bowling=bowl, my_bowling_n=n_bowl, their_batting=bat,
                their_batting_n=n_bat, home=s["home"], home_games=s["home_games"], games=int(fit["games"][section]))


def to_make(even: int, seventy: int, sep: str = ", ", chance: str = "a 70% chance") -> str:
    """'180 for an even game, 210 for a 70% chance': the totals to make batting first; where the sum comes out below a run, any total does."""
    return sep.join(f"{f'{x:,}' if x >= 1 else 'any total'} for {w}" for x, w in ((even, "an even game"), (seventy, chance)))


def to_keep(even: int, seventy: int, chance: str = "a 70% chance") -> str:
    """'under 180 for an even chase, 150 for a 70% chance': the totals to keep them to; where the sum comes out below a run, no total is low enough
    (25 December: "keep them under 130 for an even chase, -37 for a 70% chance", of a side that hardly ever wins a chase)."""
    if even < 1:
        return f"to as few as you can: no total is low enough for an even chase{'' if seventy < 1 else f', {seventy:,} for {chance}'}"
    return f"under {even:,} for an even chase" + (f", {seventy:,} for {chance}" if seventy >= 1 else f"; no total is low enough for {chance}")


def score_to_aim(career, ids, me: str, opp: str, fits=None) -> dict:
    """For `me` against `opp`, at home, away and on a neutral ground. One-day and T20 cricket: the total for an even
    game and for a 70% chance batting first, how sure it is, the score `opp` usually sets against `me` there and every
    real game between them there. Multi-day cricket: the first-innings totals `me` made against `opp` in games won,
    drawn and lost, home and away. `fits`, if given, hands back the fit for a length of game (so a site can keep it
    between pages: it is the slow part)."""
    m = career.matches[career.matches.match_id.isin(ids)]
    secs = list(m.section.unique())
    out: dict = dict(none="", section="", kind="", venues={})
    if len(secs) != 1:
        out["none"] = "Pick one format to see the score to aim for: totals from different formats are never mixed."
        return out
    section = secs[0]
    out["section"] = section
    length = LENGTH.get(m.format.mode().iloc[0], "t20") if len(m) else "t20"
    mm = career.matches.set_index("match_id")
    meet_all = m[((m.home == me) & (m.away == opp)) | ((m.home == opp) & (m.away == me))]
    if length == "multi":
        out["kind"] = "multi"
        inn = begun_in(career)[begun_in(career).match_id.isin(meet_all.match_id) & (begun_in(career).team == me)
                             & (begun_in(career).team_innings == 1)]
        for venue in VENUES:
            meet = _at(meet_all, mm, me, venue).sort_values("date", ascending=False, kind="stable")
            games = []
            for r in meet.itertuples():
                x = inn[inn.match_id == r.match_id]
                if x.empty or r.result_type == "no result":
                    continue
                res = "won" if r.winner == me else "lost" if r.winner == opp else "drawn" if r.result_type == "draw" else "tied"
                t = x.iloc[0]
                games.append(dict(id=r.match_id, date=on_day(r.date), total=int(t.runs), wickets=int(t.wickets),
                                  all_out=bool(t.all_out), declared=bool(t.declared), result=res, text=r.result))
            typ = {}
            for res in ("won", "drawn", "lost"):
                xs = [g["total"] for g in games if g["result"] == res]
                typ[res] = dict(typical=int(round(float(np.median(xs)))) if xs else None, n=len(xs))
            out["venues"][venue] = dict(typical=typ, games=games)
        return out
    out["kind"] = "limited"
    fit = (fits or (lambda n: model(career, n)))(length)
    if fit is None or section not in fit["secs"]:
        out["none"] = "Too few finished games here yet to say what a total is worth."
        return out
    d = first_innings(career, ids)
    out.update(games=int(fit["games"][section]), right=float(fit["right"][section] * 100),
               right_alone=float(fit["right0"][section] * 100), home=float(fit["st"][section]["home"]))
    for venue in VENUES:
        t = targets(fit, section, me, opp, venue)
        res = dict(even=int(round(t["even"])), seventy=int(round(t["seventy"])),
                   beyond=bool(t["seventy"] > fit["high"][section]), below=bool(t["even"] < fit["low"][section]),
                   my_bowling=t["my_bowling"], my_bowling_n=t["my_bowling_n"], their_batting=t["their_batting"],
                   their_batting_n=t["their_batting_n"],
                   few=bool(min(t["my_bowling_n"], t["their_batting_n"], t["games"]) < FEW))
        # their first innings against us, with the ground from our side (our home is their away)
        theirs_venue = {"home": "away", "away": "home", "neutral": "neutral"}[venue]
        g = _at(d[(d.team == opp) & d.match_id.map(lambda x: me in (mm.home[x], mm.away[x])).astype(bool)], mm, opp, theirs_venue)
        res["they_set"] = int(round(float(g.runs.median()))) if len(g) else None
        res["they_set_n"] = int(len(g))
        if not len(g):
            a = _at(d[d.team == opp], mm, opp, theirs_venue)
            res["they_usual"] = int(round(float(a.runs.median()))) if len(a) else None
            res["they_usual_n"] = int(len(a))
        meet = _at(meet_all, mm, me, venue).sort_values("date", ascending=False, kind="stable")
        inn = begun_in(career)[begun_in(career).match_id.isin(meet.match_id)]
        # (they did bat first, in a game rain or a tie leaves out here: "never batted first against you" stood over the game itself until 30 December)
        res["they_did"] = bool(((inn.innings_no == 1) & (inn.team == opp)).any())
        res["meetings"] = [dict(id=x, date=on_day(dt), first=_first(inn, x), result=r)
                           for x, dt, r in zip(meet.match_id, meet.date, meet.result)]
        out["venues"][venue] = res
    return out


def _at(df: pd.DataFrame, mm, team: str, venue: str) -> pd.DataFrame:
    """The rows of matches played at `venue` from `team`'s side (a mask by row, so an empty table stays a table)."""
    return df[df.match_id.map(lambda x: _venue(mm, x, team) == venue).astype(bool)]


def _venue(mm, mid, team) -> str:
    if bool(mm.neutral[mid]):
        return "neutral"
    return "home" if mm.home[mid] == team else "away"


def _first(inn, mid) -> str:
    """'India 175/6 · England 160' : each side's innings in order."""
    g = inn[inn.match_id == mid].sort_values("innings_no", kind="stable")
    return " · ".join(f"{r.team} {r.runs:,}" + ("" if r.all_out else f"/{r.wickets}") for r in g.itertuples())


def aim_table(career, section: str, me: str, fits=None) -> dict:
    """The score to aim for of `me` against every other team in one competition (Insights, your answer 7 of 13
    November), at home, away and on a neutral ground: the places this competition is played in only (an ICC event's
    neutral grounds, a league's home and away). One-day and T20 cricket: for each opponent the total for an even game
    and for a 70% chance batting first (the same sums as Opponent preview, `targets`), how many games their batting
    rests on and whether it's few. Multi-day cricket: `me`'s first-innings totals against each opponent in games won,
    drawn and lost, home, away and neutral (the typical, middle one of each, and how many games). Returns kind, none,
    venues, rows and, for one-day and T20, the fit's games, right, right_alone, home, my_bowling, my_bowling_n."""
    m = career.matches[career.matches.section == section]
    out: dict = dict(kind="", none="", venues=[], rows=[])
    if m.empty:
        out["none"] = "No matches here yet."
        return out
    teams = sorted(set(m.home) | set(m.away))
    if me not in teams:
        out["none"] = f"{me} haven't played here yet."
        return out
    venues = [v for v in VENUES if (v == "neutral" and m.neutral.astype(bool).any())
              or (v != "neutral" and (~m.neutral.astype(bool)).any())]
    out["venues"] = venues
    length = LENGTH.get(m.format.mode().iloc[0], "t20")
    mine = m[(m.home == me) | (m.away == me)]
    met = {t: int(((mine.home == t) | (mine.away == t)).sum()) for t in teams if t != me}
    if length == "multi":
        out["kind"] = "multi"
        ids = list(m.match_id)
        for opp in teams:
            if opp == me or not met[opp]:
                continue
            a = score_to_aim(career, ids, me, opp)
            for venue in venues:
                v = a["venues"].get(venue)
                if not v or not v["games"]:
                    continue
                t = v["typical"]
                out["rows"].append(dict(opp=opp, venue=venue, games=len(v["games"]),
                                        **{f"{r}": t[r]["typical"] for r in ("won", "drawn", "lost")},
                                        **{f"{r}_n": t[r]["n"] for r in ("won", "drawn", "lost")}))
        if not out["rows"]:
            out["none"] = f"No first-innings totals of {poss(me)} here yet."
        return out
    out["kind"] = "limited"
    fit = (fits or (lambda n: model(career, n)))(length)
    if fit is None or section not in fit["secs"]:
        out["none"] = "Too few finished games here yet to say what a total is worth."
        return out
    st = fit["st"][section]
    bowl, n_bowl = st["bowl"].get(me, (0.0, 0))
    out.update(games=int(fit["games"][section]), right=float(fit["right"][section] * 100),
               right_alone=float(fit["right0"][section] * 100), home=float(st["home"]), my_bowling=bowl,
               my_bowling_n=int(n_bowl))
    for opp in teams:
        if opp == me:
            continue
        row = dict(opp=opp, met=met[opp])
        for venue in venues:
            t = targets(fit, section, me, opp, venue)
            row[venue] = dict(even=int(round(t["even"])), seventy=int(round(t["seventy"])),
                              beyond=bool(t["seventy"] > fit["high"][section]), below=bool(t["even"] < fit["low"][section]))
            row.update(their_batting=t["their_batting"], their_batting_n=int(t["their_batting_n"]),
                       few=bool(min(t["my_bowling_n"], t["their_batting_n"], t["games"]) < FEW))
        out["rows"].append(row)
    return out


def right_so_far(a: dict, where: str) -> str:
    """How often it would have been right, judged from all the other games: said from FEW games on ("100% of the 1 finished games" stood there: find 498, 31 December)."""
    from .stats import counted
    if a["games"] < FEW:
        return f"Only {counted(a['games'], 'finished game')} in {where} so far: too early to say how often this comes true."
    return (f"Judged from all the others, it would have called {a['right']:.0f}% of the {counted(a['games'], 'finished game')} in {where} right "
            f"(going by the total alone: {a['right_alone']:.0f}%).")

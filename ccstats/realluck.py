"""Real or luck? (round 9, N1 and B3; the owner's pick of 23 December: "mark both"). Every "best at…", "favourite
opponent", "bogey side" and "gets them out" on the site is set against what luck alone would give, and marked:

* **real**: more than 19 chances in 20 that it's true, and not only of a handful of lucky innings, and big enough to
  matter (MATTERS). It can be true of everybody (most batters average more batting first in Tests) or of this player alone;
* **could be luck**: the numbers can't tell it from luck (it may still be true);
* **small**: more than luck, but too small to matter;
* **early**: too few innings to say anything.

Looking at one player's numbers alone isn't enough: with six opponents, one of them is always the "best". (Tested on the
owner's save: of 2,029 "best at…" lines, 4.9% looked like more than luck one by one, and luck alone gives 5%.) So the
whole competition is looked at first: how much do its players really differ in this? If the gaps between them are no
bigger than dealing their innings out at random would make, nobody's is real; if they are bigger, each player's gap is
judged with that in mind, and the more innings behind it the more it counts. Against an opponent, that opponent's
strength is taken out first (everybody does better against a weak attack); in a place in the order, what the usual
batter makes there.

The sums: a random-effects model (DerSimonian and Laird) over the players of the competition, each with the spread of
their own innings; for who gets whom out, the same idea on counts (a gamma-Poisson model)."""

from __future__ import annotations

from math import erf, lgamma, sqrt

import numpy as np
import pandas as pd

SURE = 0.95          # chances in favour before a mark says real
MIN_THERE = 8        # innings in it (and outside it) before anything is said
REGULAR = 30         # innings to be one of the players the competition is judged by
MIN_PLAYERS = 12     # of them, with enough both ways, before the competition can say how much players differ
CROWD = 1.5          # what a split does to everybody is looked at for a hundred splits at once, and called better or worse only after
#                      looking: it has to be half as far again beyond chance (2.5 standard errors) before a mark says real. (Found
#                      by dealing innings out at random, 23 December: in one made-up competition in ten, everybody was "real".)
MATTERS = {"bat": 0.05, "bowl": 0.02}      # a gap to expect of 5% of their average (2% of their economy) is worth a mark
REAL, LUCK, SMALL, EARLY = "real", "luck", "small", "early"


def _phi(z: float) -> float:
    return 0.5 * (1 + erf(z / sqrt(2)))


# --------------------------------------------------------------------------- one trait in a whole competition
def trait(rows: pd.DataFrame, group: str, value: str = "y", weight: str | None = None) -> dict:
    """How a whole competition's players differ in one thing. `rows`: one row per innings (or spell): player, `group` (home /
    away, the opponent, the place in the order...), `value` (what the innings was worth against the player's own usual), and
    a `weight` (the balls of a spell) when a value is per unit of it. Gives {mean: {group: what it does to everybody},
    se: {group: how sure that is}, tau2 (how much players really differ in it, 0 = not at all), players, own: {player:
    the spread of one innings}, pooled: the usual spread}."""
    d = rows[[c for c in dict.fromkeys(("player", group, value, weight)) if c]].dropna()
    w = d[weight].to_numpy(float) if weight else np.ones(len(d))
    d = pd.DataFrame(dict(p=d.player.to_numpy(), g=d[group].astype(str).to_numpy(), w=w, s=d[value].to_numpy(float) * (w if weight else 1.0)))
    d["q"] = d.s ** 2 / d.w.clip(lower=1e-9)
    per = d.groupby("p").agg(n=("w", "size"), w=("w", "sum"), s=("s", "sum"), q=("q", "sum"))
    per["var"] = (per.q - per.s ** 2 / per.w).clip(lower=0) / (per.n - 1).clip(lower=1)      # the spread of one unit
    reg = per[per.n >= REGULAR]
    pooled = float((reg["var"] * (reg.n - 1)).sum() / max((reg.n - 1).sum(), 1)) if len(reg) else float(per["var"].mean() or 0)
    # (a short record's own spread is mostly luck too: 20 innings of the usual spread added)
    own = ((per["var"] * (per.n - 1) + 20 * pooled) / (per.n - 1 + 20)).to_dict()
    g = d.groupby(["p", "g"]).agg(n=("w", "size"), w=("w", "sum"), s=("s", "sum")).reset_index()
    g["N"], g["W"], g["S"] = g.p.map(per.n), g.p.map(per.w), g.p.map(per.s)
    q = g[(g.n >= 5) & (g.N - g.n >= 5) & (g.N >= REGULAR)].copy()
    out = dict(mean={}, se={}, tau2=0.0, players=int(q.p.nunique()), own=own, pooled=pooled)
    if q.p.nunique() < MIN_PLAYERS:
        return out
    q["d"] = q.s / q.w - (q.S - q.s) / (q.W - q.w)
    q["v"] = q.p.map(own) * (1 / q.w + 1 / (q.W - q.w))
    q = q[q.v > 0]
    # one amount of real difference for the whole trait, a mean of its own for every group
    Q = df = C = 0.0
    for _, x in q.groupby("g"):
        if len(x) < 5:
            continue
        u = 1 / x.v
        m = (u * x.d).sum() / u.sum()
        Q, df, C = Q + float((u * (x.d - m) ** 2).sum()), df + len(x) - 1, C + float(u.sum() - (u ** 2).sum() / u.sum())
    out["tau2"] = max(0.0, (Q - df) / C) if C > 0 else 0.0
    for k, x in q.groupby("g"):
        if len(x) >= 5:
            u = 1 / (x.v + out["tau2"])
            out["mean"][k], out["se"][k] = float((u * x.d).sum() / u.sum()), float(np.sqrt(1 / u.sum()))
    return out


def judge(t: dict, player: str, group, n_in: int, w_in: float, s_in: float, n_all: int, w_all: float, s_all: float,
          against_all: bool = False, better: bool | None = True, least: float = 0.0) -> dict:
    """One player's gap in one group: {state, sure (% chance it's really better, or worse with better=False; None: whichever
    way it has gone so far), gap (as it is), expect (the gap to expect from here), all (what the group does to everybody)},
    per unit of the value. `against_all`: judged beyond what the group does to everybody (an opponent, a place in the
    order). `least`: a smaller gap to expect is never called real, but small."""
    n_out, w_out = n_all - n_in, w_all - w_in
    if n_in < MIN_THERE or n_out < MIN_THERE or w_in <= 0 or w_out <= 0:
        return dict(state=EARLY, sure=None, gap=None, expect=None, all=None, n=n_in)
    d = s_in / w_in - (s_all - s_in) / w_out
    better = d >= 0 if better is None else better
    v = t["own"].get(player, t["pooled"]) * (1 / w_in + 1 / w_out)
    k = str(group)
    mu, se, tau2 = t["mean"].get(k, 0.0), t["se"].get(k, 0.0), t["tau2"]
    keep = tau2 / (tau2 + v) if tau2 + v > 0 else 0.0
    own = keep * (d - mu)                                    # the player's own part, as far as it can be believed
    var = keep * v
    expect = own if against_all else mu + own
    spread = sqrt(var + (0.0 if against_all else (CROWD * (1 - keep) * se) ** 2))
    p = _phi(expect / spread) if spread > 0 else (0.5 if expect == 0 else float(expect > 0))
    p = p if better else 1 - p
    return dict(state=LUCK if p < SURE else REAL if abs(expect) >= least else SMALL, sure=100 * p, gap=d, expect=mu + own, all=mu, n=n_in)


# --------------------------------------------------------------------------- batting and bowling values
def batting_values(career, ids) -> pd.DataFrame:
    """Every innings in these matches with `y`: runs less the player's own average for the time out, so a player's
    innings add up to nothing and a gap is a gap in their average."""
    b = career.batting
    b = b[b.match_id.isin(set(ids)) & b.did_bat]
    tot = b.groupby("player").agg(r=("runs", "sum"), o=("out", "sum"))
    a = tot.r / tot.o.clip(lower=1)
    return b.assign(y=b.runs - b.out.astype(int) * b.player.map(a))


def bowling_values(career, ids) -> pd.DataFrame:
    """Every spell with `y`: runs saved a ball against the player's own economy, weighed by its balls."""
    w = career.bowling
    w = w[w.match_id.isin(set(ids)) & (w.balls > 0)]
    tot = w.groupby("player").agg(r=("runs", "sum"), b=("balls", "sum"))
    e = tot.r / tot.b
    return w.assign(y=w.player.map(e) - w.runs / w.balls)


def split(t: dict, mine: pd.DataFrame, group: str, which, better: bool | None = True, against_all: bool = False, weight: str | None = None,
          least: float = 0.0) -> dict:
    """`judge` for one group of a player's own rows (as batting_values or bowling_values give them)."""
    x = mine[mine[group].notna()]
    if x.empty:
        return dict(state=EARLY, sure=None, gap=None, expect=None, all=None, n=0)
    w = x[weight].to_numpy(float) if weight else np.ones(len(x))
    s = x.y.to_numpy(float) * (w if weight else 1.0)
    on = (x[group].astype(str) == str(which)).to_numpy()
    return judge(t, str(x.player.iloc[0]), which, int(on.sum()), float(w[on].sum()), float(s[on].sum()), len(x), float(w.sum()), float(s.sum()),
                 against_all, better, least)


# --------------------------------------------------------------------------- who gets whom out
def duels(career, ids, batters=None, like: dict | None = None) -> dict:
    """Who got whom out in these matches against how often it would be expected: {rows: {(batter, bowler): (met, times,
    expected)}, spread (how much pairs really differ, 0 = not at all), pairs}. Expected: in every innings both were in, the
    bowler's balls at how often they take a wicket in that competition, and how easily the batter gets out to bowlers
    counts too. `batters`: only these (quicker); `like`: the duels of a whole competition, to take the spread from."""
    from .keep import ids_key, on_career
    key = ("duels", ids_key(ids), tuple(sorted(batters)) if batters is not None else None)
    d = on_career(career, key, lambda: _duels(career, ids, batters))
    return d if like is None else dict(d, spread=like["spread"])


def _due(career, ids) -> tuple[pd.DataFrame, pd.DataFrame, dict] | None:
    """(every innings batted in these matches, every spell with how many of them a usual batter's wicket would be, {(match, innings): its number in both}): what
    doesn't depend on whose duels are asked for."""
    ids = set(ids)
    sec = career.matches.set_index("match_id").section
    every = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat][["match_id", "innings_no", "player", "bowler", "out", "position"]]
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)][["match_id", "innings_no", "player", "balls", "wickets"]]
    if every.empty or w.empty:
        return None
    w = w.assign(sec=w.match_id.map(sec))
    whole = w.groupby("sec")[["wickets", "balls"]].sum()
    lg = whole.wickets / whole.balls
    tot = w.groupby(["sec", "player"]).agg(k=("wickets", "sum"), n=("balls", "sum")).reset_index()
    tot["rate"] = (tot.k + 600 * tot.sec.map(lg)) / (tot.n + 600)                 # wickets a ball there, settled
    w = w.merge(tot[["sec", "player", "rate"]], on=["sec", "player"])
    w["e"] = w.balls * w.rate
    # A bowler's wickets that day are shared by everybody who batted: how many of them the usual batter's wicket is (about one
    # in nine), from every batter here, then how easily this one gets out to bowlers, settled by five times out at the usual.
    # (23 December: settled towards the whole of the bowler's day instead, a batter with ten innings was expected to be out
    # half as often again as they should be.)
    at = ["match_id", "innings_no"]
    due = float((w.groupby(at).e.sum() * every.groupby(at).size()).sum())
    share = len(every[every.out.astype(bool)].merge(w[[*at, "player"]].rename(columns={"player": "bowler"}), on=[*at, "bowler"])) / due if due else 0.0
    which: dict = {}
    number = lambda d: [which.setdefault(k, len(which)) for k in zip(d.match_id.tolist(), d.innings_no.tolist())]   # noqa: E731
    w = pd.DataFrame(dict(at=number(w), bw=w.player.to_numpy(), e=w.e.to_numpy(float) * share))
    return every.assign(at=number(every)), w, which


def _duels(career, ids, batters=None) -> dict:
    from .keep import ids_key, on_career
    base = on_career(career, ("duels_due", ids_key(ids)), lambda: _due(career, ids))
    if base is None:
        return dict(rows={}, spread=0.0, pairs=0)
    b, w, _ = base
    if batters is not None:
        b = b[b.player.isin(set(batters))]
        if b.empty:
            return dict(rows={}, spread=0.0, pairs=0)
        w = w[w["at"].isin(set(b["at"].tolist()))]
    j = b[["at", "player", "bowler", "out"]].merge(w, on="at")
    j["hit"] = (j.bowler == j.bw) & j.out.astype(bool)
    per = j.groupby("player").agg(h=("hit", "sum"), e=("e", "sum"))
    j["e"] *= j.player.map((per.h + 5) / (per.e + 5))
    g = j.groupby(["player", "bw"]).agg(met=("hit", "size"), h=("hit", "sum"), e=("e", "sum"))
    q = g[g.met >= MIN_THERE]
    spread = 0.0
    if len(q) >= 50:     # how much more pairs differ than luck would make them (method of moments)
        spread = max(0.0, float(((q.h - q.e) ** 2 - q.e * (1 - (q.e / q.met).clip(upper=1))).sum() / (q.e ** 2).sum()))
    return dict(rows={k: (int(r.met), int(r.h), float(r.e)) for k, r in zip(g.index, g.itertuples())}, spread=spread, pairs=len(q))


def _gamma_above_one(a: float, b: float) -> float:
    """The chance that a gamma(shape a, rate b) number is over 1 (the incomplete gamma function, as a series)."""
    x = b
    if x <= 0:
        return 1.0
    if x < a + 1:
        term = total = 1 / a
        k = a
        while term > total * 1e-12:
            k += 1
            term *= x / k
            total += term
        return 1 - total * float(np.exp(-x + a * np.log(x) - lgamma(a)))
    # the continued fraction, for the upper tail
    tiny = 1e-300
    f = x + 1 - a
    c, d = 1 / tiny, 1 / f
    h = d
    for i in range(1, 500):
        an = -i * (i - a)
        f += 2
        d = an * d + f
        d = 1 / (d if abs(d) > tiny else tiny)
        c = f + an / (c if abs(c) > tiny else tiny)
        h *= d * c
        if abs(d * c - 1) < 1e-12:
            break
    return h * float(np.exp(-x + a * np.log(x) - lgamma(a)))


def duel_words(career, pool, batter: str, bowler: str, batters=None) -> str:
    """How often the one has got the other out in these matches, beside how often it would usually have been: "4 times in 7
    meetings (usual 2.1)". `batters`: all those asked about on the page (worked out together)."""
    from .stats import counted, often
    d = duel(duels(career, pool, [batter] if batters is None else batters), batter, bowler)
    if not d["met"]:
        return often(d["times"])
    return f"{often(d['times'])} in {counted(d['met'], 'meeting')} (usual {d['expected']:.1f})"


def duel(d: dict, batter: str, bowler: str) -> dict:
    """{state, met (innings both were in), times, expected, sure (%), likely (times the usual to expect from here)}."""
    met, h, e = d["rows"].get((batter, bowler), (0, 0, 0.0))
    if met < MIN_THERE or e <= 0:
        return dict(state=EARLY, met=met, times=h, expected=e, sure=None, likely=None)
    s = d["spread"]
    if s <= 0:
        return dict(state=LUCK, met=met, times=h, expected=e, sure=50.0, likely=1.0)
    a = 1 / s
    p = _gamma_above_one(a + h, a + e)
    return dict(state=REAL if p >= SURE and h > e else LUCK, met=met, times=h, expected=e, sure=100 * p, likely=(a + h) / (a + e))


# --------------------------------------------------------------------------- a side against an opponent
def rivals(career, section) -> dict:
    """Every pair of sides in a competition: how their games went against what the ratings said before each:
    {rows: {(team, opponent): (games with a winner, won, expected, spread)}, tau2}. Several competitions: each game by its own
    competition's ratings, then all counted together."""
    from .keep import on_career
    secs = [section] if isinstance(section, str) else list(dict.fromkeys(section))
    if len(secs) > 1:
        rows: dict = {}
        for s in secs:
            for k, v in rivals(career, s)["rows"].items():
                a = rows.get(k, (0, 0, 0.0, 0.0))
                rows[k] = tuple(x + y for x, y in zip(a, v))
        q = [v for v in rows.values() if v[0] >= MIN_THERE]
        tau2 = max(0.0, sum((w - e) ** 2 - v for n, w, e, v in q) / sum(n ** 2 for n, _, _, _ in q)) if len(q) >= 20 else 0.0
        return dict(rows=rows, tau2=tau2)
    section = secs[0]

    def make():
        from .rankings import chance_scale, team_elo, win_chance
        _, h = team_elo(career, section)
        m = career.matches.set_index("match_id")
        if h.empty:
            return dict(rows={}, tau2=0.0)
        scale = chance_scale(career, section)["scale"]
        x = h.assign(winner=h.match_id.map(m.winner), kind=h.match_id.map(m.result_type))
        x = x[x.kind == "win"]
        other = x.merge(x, on="match_id", suffixes=("", "_o"))
        other = other[other.team != other.team_o]
        p = np.array([win_chance(a, b, scale) for a, b in zip(other.before, other.before_o)])
        g = pd.DataFrame(dict(t=other.team, o=other.team_o, w=(other.winner == other.team).astype(float), p=p)).groupby(["t", "o"])
        r = g.agg(n=("w", "size"), w=("w", "sum"), e=("p", "sum"))
        r["v"] = g.p.apply(lambda q: float((q * (1 - q)).sum()))
        q = r[r.n >= MIN_THERE]
        tau2 = max(0.0, float((((q.w - q.e) ** 2 - q.v)).sum() / (q.n ** 2).sum())) if len(q) >= 20 else 0.0
        return dict(rows={k: (int(z.n), int(z.w), float(z.e), float(z.v)) for k, z in zip(r.index, r.itertuples())}, tau2=tau2)
    return on_career(career, ("rivals_luck", section), make)


def rival(d: dict, team: str, opp: str, better: bool = True) -> dict:
    """{state, n, won, expected, sure}: whether the side really does better (or worse) against this one than the two
    sides' ratings say."""
    n, w, e, v = d["rows"].get((team, opp), (0, 0, 0.0, 0.0))
    if n < MIN_THERE or v <= 0:
        return dict(state=EARLY, n=n, won=w, expected=e, sure=None)
    gap, var, t2 = (w - e) / n, v / n ** 2, d["tau2"]
    keep = t2 / (t2 + var)
    sd = sqrt(keep * var)
    p = _phi(keep * gap / sd) if sd > 0 else 0.5
    p = p if better else 1 - p
    return dict(state=REAL if p >= SURE else LUCK, n=n, won=w, expected=e, sure=100 * p)

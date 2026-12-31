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
    return trait_of([trait_sums(rows, group, value, weight)])


def trait_sums(rows: pd.DataFrame, group: str, value: str = "y", weight: str | None = None) -> dict:
    """All that `trait` takes from the rows, added up: for each player (`names`) how many there are, their weight, their value and its square; and for each of
    their groups (`words`) how many, their weight and value. Several competitions' can be put together (trait_of)."""
    # (24 December: in whole numbers, one for each player and one for each group; every competition asks for forty of these)
    d = rows[[c for c in dict.fromkeys(("player", group, value, weight)) if c]]
    has = np.logical_and.reduce([d[c].notna().to_numpy() for c in d])
    w = d[weight].to_numpy(float)[has] if weight else np.ones(int(has.sum()))
    s = d[value].to_numpy(float)[has] * (w if weight else 1.0)
    p, names = pd.factorize(d.player.to_numpy()[has], sort=True)
    g, said = pd.factorize(d[group].to_numpy()[has])
    said = [str(x) for x in said]                                 # (a place in the order, a side: as text, A to Z)
    words = sorted(set(said))
    g = np.array([words.index(x) for x in said], dtype="int64")[g] if len(said) else g
    size, G = len(names), max(len(words), 1)
    add = lambda k, v, m: np.bincount(k, v, m)   # noqa: E731
    pair, at = np.unique(p * G + g, return_inverse=True)
    return dict(names=np.asarray(names, dtype=object), words=words, each=(np.bincount(p, minlength=size), add(p, w, size), add(p, s, size), add(p, s ** 2 / np.maximum(w, 1e-9), size)),
                who=pair // G, k=pair % G, pairs=(np.bincount(at, minlength=len(pair)), add(at, w, len(pair)), add(at, s, len(pair))))


def _put_together(parts: list[dict]) -> dict:
    """Several competitions' `trait_sums` as one's."""
    names, at = np.unique(np.concatenate([x["names"] for x in parts]), return_inverse=True)
    words = sorted({w for x in parts for w in x["words"]})
    ends = np.cumsum([0] + [len(x["names"]) for x in parts])
    p = [at[a:b] for a, b in zip(ends, ends[1:])]
    n, G = len(names), max(len(words), 1)
    word = [np.array([words.index(w) for w in x["words"]], dtype="int64") for x in parts]
    pair, to = np.unique(np.concatenate([p[i][x["who"]] * G + (word[i][x["k"]] if len(x["k"]) else x["k"]) for i, x in enumerate(parts)]), return_inverse=True)
    both = lambda key, j: np.concatenate([x[key][j] for x in parts])   # noqa: E731
    whole = lambda v: np.rint(v).astype("int64")   # noqa: E731
    return dict(names=names, words=words, each=(whole(np.bincount(at, both("each", 0), n)), *(np.bincount(at, both("each", j), n) for j in (1, 2, 3))), who=pair // G, k=pair % G,
                pairs=(whole(np.bincount(to, both("pairs", 0), len(pair))), *(np.bincount(to, both("pairs", j), len(pair)) for j in (1, 2))))


def trait_of(parts: list[dict]) -> dict:
    """`trait` of all of these `trait_sums` together (one for each competition: every value is against the player's own usual in it)."""
    x = parts[0] if len(parts) == 1 else _put_together(parts)
    names, words, (n_p, w_p, s_p, q_p), who, k, (n, wt, st) = (x[c] for c in ("names", "words", "each", "who", "k", "pairs"))
    with np.errstate(divide="ignore", invalid="ignore"):
        var = np.maximum(q_p - s_p ** 2 / w_p, 0) / np.maximum(n_p - 1, 1)                    # the spread of one unit
    reg = n_p >= REGULAR
    pooled = float(np.nansum(var[reg] * (n_p[reg] - 1)) / max(int((n_p[reg] - 1).sum()), 1)) if reg.any() else float(np.nanmean(var)) if np.isfinite(var).any() else 0.0
    # (a short record's own spread is mostly luck too: 20 innings of the usual spread added)
    own = (var * (n_p - 1) + 20 * pooled) / (n_p - 1 + 20)
    q = (n >= 5) & (n_p[who] - n >= 5) & (n_p[who] >= REGULAR)
    k, who, wt, st = k[q], who[q], wt[q], st[q]
    out = dict(mean={}, se={}, tau2=0.0, players=len(set(who.tolist())), own=dict(zip(list(names), own.tolist())), pooled=pooled)
    if out["players"] < MIN_PLAYERS:
        return out
    with np.errstate(divide="ignore", invalid="ignore"):
        gap = st / wt - (s_p[who] - st) / (w_p[who] - wt)
        v = own[who] * (1 / wt + 1 / (w_p[who] - wt))
    ok = v > 0
    k, gap, v = k[ok], gap[ok], v[ok]
    groups = [(words[i], gap[k == i], v[k == i]) for i in range(len(words)) if int((k == i).sum()) >= 5]
    # one amount of real difference for the whole trait, a mean of its own for every group
    Q = df = C = 0.0
    for _, x, y in groups:
        u = 1 / y
        m = (u * x).sum() / u.sum()
        Q, df, C = Q + float((u * (x - m) ** 2).sum()), df + len(x) - 1, C + float(u.sum() - (u ** 2).sum() / u.sum())
    out["tau2"] = max(0.0, (Q - df) / C) if C > 0 else 0.0
    for word, x, y in groups:
        u = 1 / (y + out["tau2"])
        out["mean"][word], out["se"][word] = float((u * x).sum() / u.sum()), float(np.sqrt(1 / u.sum()))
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
    # (a gap that has gone the other way from the one to expect isn't the real one, however sure that is: "✔ Real" stood beside "wins 18 points less often when they make 50", 30 December)
    other_way = not against_all and d * expect < 0
    return dict(state=LUCK if p < SURE or other_way else REAL if abs(expect) >= least else SMALL, sure=100 * p, gap=d, expect=mu + own, all=mu, n=n_in)


# --------------------------------------------------------------------------- batting and bowling values


def split(t: dict, mine: pd.DataFrame, group: str, which, better: bool | None = True, against_all: bool = False, weight: str | None = None,
          least: float = 0.0) -> dict:
    """`judge` for one group of a player's own rows (their innings, or their spells)."""
    x = mine[mine[group].notna()]
    if x.empty:
        return dict(state=EARLY, sure=None, gap=None, expect=None, all=None, n=0)
    w = x[weight].to_numpy(float) if weight else np.ones(len(x))
    s = x.y.to_numpy(float) * (w if weight else 1.0)
    on = (x[group].astype(str) == str(which)).to_numpy()
    return judge(t, str(x.player.iloc[0]), which, int(on.sum()), float(w[on].sum()), float(s[on].sum()), len(x), float(w.sum()), float(s.sum()),
                 against_all, better, least)


# --------------------------------------------------------------------------- who gets whom out
def duels(career, ids, batters=None, like: dict | None = None, among=None) -> dict:
    """Who got whom out in these matches against how often it would be expected: {rows: {(batter, bowler): (met, times,
    expected)}, spread (how much pairs really differ, 0 = not at all), pairs}. Expected: in every innings both were in, the
    bowler's balls at how often they take a wicket in that competition, and how easily the batter gets out to bowlers
    counts too. `batters`: only these (quicker); `like`: the duels of a whole competition, to take the spread from; `among`: the matches
    that say how often each bowler takes a wicket and each batter gets out (these, when left out). From a pair's own few meetings alone the
    usual was half made of the very wickets it's held against: "usual 4.0" on one tab of the preview, 4.3 for the same 23 meetings on the
    next (31 December)."""
    from .keep import ids_key, on_career
    key = ("duels", ids_key(ids), tuple(sorted(batters)) if batters is not None else None, None if among is None else ids_key(among))
    d = on_career(career, key, lambda: _duels(career, ids, batters, among=among))
    return d if like is None else dict(d, spread=like["spread"])


def spread(career, ids) -> dict:
    """{spread}: how much pairs really differ in these matches (as `duels`, without every pair's own)."""
    from .keep import ids_key, on_career
    return on_career(career, ("duels_spread", ids_key(ids)), lambda: _duels(career, ids, rows=False))


def _due_of(career, ids) -> dict | None:
    """What doesn't depend on whose duels are asked for, in matches of one competition, in whole numbers (24 December): every innings batted (`at` the innings of
    the match, `player`, `bowler` who got them out, `out`) and every spell, innings by innings (`bw`, and `e`, its balls at how often that bowler takes a wicket
    there; those of innings i are from first[i] to first[i + 1]); everybody by their number in the career (coded.of). `hits`, how many of the outs were one of those
    bowlers', and `due`, how many a usual batter's wicket would make them if everyone who batted had the whole of every bowler's day."""
    from . import coded as CO
    from .keep import match_flags
    c, here, a, w = CO.of(career), match_flags(career, ids), career.batting, career.bowling
    i = np.flatnonzero(here[c.bat.m] & a.did_bat.to_numpy(dtype=bool))
    j = np.flatnonzero(here[c.bowl.m] & (w.balls.to_numpy() > 0))
    if not len(i) or not len(j):
        return None
    P, balls, took, p = len(c.names), w.balls.to_numpy()[j], w.wickets.to_numpy()[j], c.bowl.p[j]
    rate = (np.bincount(p, took, P) + 600 * (took.sum() / balls.sum())) / (np.bincount(p, balls, P) + 600)                 # wickets a ball there, settled
    e = balls * rate[p]
    # (the innings of the matches, numbered)
    a_no, w_no = a.innings_no.to_numpy()[i].astype("int64"), w.innings_no.to_numpy()[j].astype("int64")
    most = int(max(a_no.max(), w_no.max())) + 1
    _, at = np.unique(np.concatenate([c.bat.m[i] * most + a_no, c.bowl.m[j] * most + w_no]), return_inverse=True)
    b_at, w_at, n = at[:len(i)], at[len(i):], int(at.max()) + 1
    by = pd.Index(c.names).get_indexer(a.bowler.iloc[i])                             # (-1: nobody, or a name on no bowling card)
    out = a.out.to_numpy()[i].astype(bool)
    got, spell = (b_at * P + by)[out & (by >= 0)], np.sort(w_at * P + p)
    order = np.argsort(w_at, kind="stable")
    return dict(at=b_at, m=c.bat.m[i], player=c.bat.p[i], bowler=by, out=out, bw=p[order], e=e[order], first=np.searchsorted(w_at[order], np.arange(n + 1)),
                hits=int((np.searchsorted(spell, got, side="right") - np.searchsorted(spell, got)).sum()), due=float((np.bincount(w_at, e, n) * np.bincount(b_at, minlength=n)).sum()))


def _due(career, ids) -> dict | None:
    """`_due_of` for any matches: each competition's own (kept, for all of its matches), put together."""
    from .keep import each_section, matches_of, on_career, sections_of
    parts = [on_career(career, ("duels_part", s), lambda s=s: _due_of(career, matches_of(career, s))) if own is None else _due_of(career, own)
             for s, own in each_section(career, sections_of(career, ids), ids)]
    parts = [x for x in parts if x is not None]
    if not parts:
        return None
    # A bowler's wickets that day are shared by everybody who batted: how many of them the usual batter's wicket is (about one
    # in nine), from every batter here, then how easily this one gets out to bowlers, settled by five times out at the usual.
    # (23 December: settled towards the whole of the bowler's day instead, a batter with ten innings was expected to be out
    # half as often again as they should be.)
    due = sum(x["due"] for x in parts)
    share = sum(x["hits"] for x in parts) / due if due else 0.0
    join = lambda k: np.concatenate([x[k] for x in parts]) if len(parts) > 1 else parts[0][k]   # noqa: E731
    d = {k: join(k) for k in ("at", "m", "player", "bowler", "out", "bw", "e")}
    d["e"], first = d["e"] * share, parts[0]["first"]
    if len(parts) > 1:         # (the innings and the spells numbered on from the competition before)
        inns, spells = (np.cumsum([0, *(f(x) for x in parts)]) for f in (lambda x: len(x["first"]) - 1, lambda x: len(x["bw"])))
        d["at"] = np.concatenate([x["at"] + k for x, k in zip(parts, inns)])
        first = np.concatenate([*(x["first"][:-1] + k for x, k in zip(parts, spells)), spells[-1:]])
    return dict(d, first=first)


def _duels(career, ids, batters=None, rows: bool = True, among=None) -> dict:
    from . import coded as CO
    from .keep import ids_key, match_flags, on_career
    whole = ids if among is None else among
    base = on_career(career, ("duels_due", ids_key(whole)), lambda: _due(career, whole))
    none = dict(rows={}, spread=0.0, pairs=0)
    if base is None:
        return none
    names, first = CO.of(career).names, base["first"]
    n, mine = len(names), np.arange(len(base["at"]))
    if batters is not None:
        want = pd.Index(names).get_indexer(list(set(batters)))
        mine = np.flatnonzero(np.isin(base["player"], want[want >= 0]))
    # every innings of theirs beside every spell of that innings
    at = base["at"][mine]
    many = first[at + 1] - first[at]
    b = np.repeat(mine, many)
    if not len(b):
        return none
    w = np.arange(len(b)) - np.repeat(np.cumsum(many) - many, many) + np.repeat(first[at], many)
    who, bw, e = base["player"][b], base["bw"][w], base["e"][w]
    hit = (base["bowler"][b] == bw) & base["out"][b]
    # how easily each of them gets out to bowlers
    e = e * ((np.bincount(who, hit, n) + 5) / (np.bincount(who, e, n) + 5))[who]
    if among is not None:      # (the rates from all of those; only these matches' meetings counted)
        here = match_flags(career, ids)[base["m"][b]]
        who, bw, e, hit = who[here], bw[here], e[here], hit[here]
    pair, each = np.unique(who.astype("int64") * n + bw, return_inverse=True)
    met, h, e = np.bincount(each), np.bincount(each, hit), np.bincount(each, e)
    q = met >= MIN_THERE
    spread = 0.0
    if q.sum() >= 50:     # how much more pairs differ than luck would make them (method of moments)
        qe, qh, qm = e[q], h[q], met[q]
        spread = max(0.0, float(((qh - qe) ** 2 - qe * (1 - np.minimum(qe / qm, 1))).sum() / (qe ** 2).sum()))
    if not rows:
        return dict(spread=spread, pairs=int(q.sum()))
    return dict(rows={(names[k // n], names[k % n]): (int(m_), int(h_), float(e_)) for k, m_, h_, e_ in zip(pair.tolist(), met.tolist(), h.tolist(), e.tolist())},
                spread=spread, pairs=int(q.sum()))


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

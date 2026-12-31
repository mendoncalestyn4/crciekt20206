"""What a player is worth to a side in one competition, in runs a match (round 9: the XI lab, the predicted result that
knows your XI, the bowling plan and Knocking on the door all count with it).

**What to expect of a player.** Their whole record in the competition, pulled towards the usual for someone in their
place, because a short record is mostly luck. How far was measured on the owner's save (5,365 matches): with fewer than
about 25 dismissals (or 25 wickets, 50 in multi-day cricket) the usual says more than the player's own average (SETTLE).
Recent form isn't weighed: it says about a seventh of what the career average does.

**Someone new to the level** has no record there. They start from the usual at their place, moved by what they did in
other cricket of the same kind, as far as such numbers have carried over in this career (`carry`): economy does by about
half to four fifths, a strike rate a little, and an average hardly at all. (On the owner's save, over 103 batters with
both, a run more of domestic first-class average was worth 0.06 of a run in Tests.) And new batters start below the
usual: 91% of it over their first ten innings in Tests, 85% in T20Is (`start`).

**Players who do both.** A regular bowler who bats high isn't as good a bowler as a specialist (in the owner's Tests they
average 38 with the ball from nos. 6 and 7, against 33 for all regular bowlers; in T20Is 24, and 26 from the top five,
against 23), and in short cricket not quite as good a batter as the others in those places (about nine tenths, from the top
five). So the usual somebody starts from is that of players who do the same job from the same part of the order (`BANDS`).

**In runs a match.** A batter is worth what they'd score above the usual batter in that place in the order, off the
balls (in multi-day cricket: for the times out) that place usually gets, a wicket kept counting at what a wicket is worth.
A side's main bowlers (five in short cricket, four in multi-day: `MAIN`) share the overs evenly; each is worth the runs
they'd save against the usual regular bowler. A side one bowler short gets those overs from a part-timer, at what
part-timers usually give away. Who is a bowler: the site's own rule for a role, by the balls bowled a match (`_regular`).

An eleven's strength is the sum. How many points of win chance a run a match is worth comes from how far apart the two
sides finish in this competition, weighed by what a stronger or weaker eleven than usual has really been worth in its
results (`points_a_run`): on the owner's save one more run a match is worth 0.05 points in a Test, 0.29 in an ODI and 0.66
in a T20I.
The team ratings already know how good a side usually is, so the predicted result adds only how much better or worse
this eleven is than the ones that earned the rating (`usual_strength`)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import coded as CO
from .analysis import BOWLER_BALLS
from .batorball import COST
from .stats import in_named_eleven, KIND, named_eleven

SETTLE = {"multi": dict(outs=25, balls=500, wkts=50, bowled=600), "one": dict(outs=25, balls=500, wkts=25, bowled=600),
          "t20": dict(outs=20, balls=400, wkts=20, bowled=500)}
# how much of a gap from the usual in other cricket of the kind carries over, while a career has too few players with
# both to measure it (the owner's save, 23 December), and the size of record those were measured on
CARRY = {"multi": dict(avg=0.06, rate=0.59, bowl=0.04, econ=0.80), "one": dict(avg=0.03, rate=0.21, bowl=0.01, econ=0.46),
         "t20": dict(avg=0.12, rate=0.12, bowl=0.23, econ=0.48)}
RECORD = dict(avg=15, rate=400, bowl=25, econ=600)      # dismissals, balls faced, wickets, balls bowled
CARRY_MIN = 30           # players with a record at both before a career's own carry-over counts
START = {"multi": 0.91, "one": 0.93, "t20": 0.85}       # a new batter's first ten innings against the usual (the owner's save)
START_INNS, START_MIN = 10, 200      # those ten innings; how many of new batters' innings a career needs for its own figure
MAIN = {"multi": (4, 0.24), "one": (5, 0.20), "t20": (5, 0.20)}   # a side's main bowlers and how much of the bowling each does: this
#                              is how sides pick in the owner's career (84% of Test elevens have four regular bowlers, who bowl 96%
#                              of the overs, and 85% of one-day and T20 elevens five, who bowl 99%; a side one short has the others
#                              bowl about a fifth)
FEW = 2                  # matches' worth of what a player does elsewhere, in saying whether they bowl here
PART_DEARER = (1.25, 1.10)   # a part-timer's average and economy against the regulars', at least (they're only ever brought
#                              on when it suits, so their own few overs flatter them)
ORDER = range(1, 12)
BANDS = ((1, 5), (6, 7), (8, 11))    # parts of the order: what a regular bowler from there usually does
PLACE_OUTS = 300         # times out at what's made at a place in the order, added to those of the players who usually bat there
BAND_WKTS, BAND_OUTS = 150, 100      # wickets (and dismissals) at the usual of all, added to a part's own
RECENT = 15              # innings that say where somebody bats now; matches whose elevens are "the usual one"
SPREAD = {"multi": 250.0, "one": 80.0, "t20": 54.0}    # how far apart two sides finish, in runs (the owner's save)
SPREAD_MIN = 60          # decided matches before a competition's own spread is used


def _kind(career, section: str) -> str:
    from .walkin import kind
    return kind(career, section)


SUMS = ["r", "b", "o", "inns", "wr", "wb", "ww", "spells", "games"]


def _regular(d: pd.DataFrame, kind: str) -> pd.Series:
    """Who's a regular bowler: enough balls a match, by the site's own rule for a player's role (10 overs in a multi-day
    match, 4 in a one-day game, an over and a half in a T20). Everybody else who bowls is a part-timer (23 December:
    counted by how often they bowled at all, an opener with an over or two in most Tests was a bowler)."""
    return d.wb >= BOWLER_BALLS[kind] * d.games.clip(lower=1)


def _kept(career, name: str, section: str, make):
    """Something worked out for one competition from every match of its kind of cricket: in memory with the career, and on
    disk under those matches' exact contents, so a start doesn't work it out again."""
    from .keep import by_matches, on_career
    kind = _kind(career, section)
    return on_career(career, (name, section), lambda: by_matches(
        career, name, career.matches[career.matches.format.map(KIND) == kind].match_id, make, ("ccstats.worth", "ccstats.scouting"), extra=(section,)))


def _totals(career) -> dict:
    """Every player's totals in every competition: {competition: a table by player: r b o inns (batting), wr wb ww spells
    (bowling), games, place (where they bat now: the middle one of their last innings there)}."""
    from .keep import on_career

    def make():
        c, a, w = CO.of(career), career.batting, career.bowling        # (in whole numbers: ccstats/coded.py)
        P, N = max(len(c.names), 1), max(len(c.names) * len(c.sections), 1)
        in_ = (c.bat.m >= 0) & (c.bat.p >= 0)
        m, pl = c.bat.m[in_], c.bat.p[in_]
        key = c.sec[m] * P + pl
        did = a.did_bat.to_numpy()[in_].astype(bool)
        r, b, o, inns = CO.total(key[did], N, a.runs.to_numpy()[in_][did], a.balls.to_numpy()[in_][did], a.out.to_numpy()[in_][did], np.ones(int(did.sum())))
        bowls = (c.bowl.m >= 0) & (c.bowl.p >= 0) & (w.balls.to_numpy() > 0)
        wm, wp = c.bowl.m[bowls], c.bowl.p[bowls]
        wk = c.sec[wm] * P + wp
        wr, wb, ww = CO.total(wk, N, w.runs.to_numpy()[bowls], w.balls.to_numpy()[bowls], w.wickets.to_numpy()[bowls])

        def matches(m_, p_):                    # (a match counts once, however many innings)
            each = np.unique(m_.astype("int64") * P + p_)
            return np.bincount(c.sec[each // P] * P + each % P, minlength=N)
        games, spells = matches(m, pl), matches(wm, wp)
        # where they bat now: the middle one of their last innings there, in the order of play
        named = in_named_eleven(career, a)
        told = np.ones(len(key), dtype=bool) if named is None else named[in_]          # (one who only bowled, in a match given up before their side batted, has no place in it)
        order = np.lexsort((a.innings_no.to_numpy()[in_], c.when[m], key))
        order = order[told[order]]
        k = key[order]
        end = np.append(np.flatnonzero(np.diff(k)), len(k) - 1) if len(k) else np.empty(0, dtype="int64")
        last = np.repeat(end, np.diff(np.concatenate([[-1], end]))) - np.arange(len(k)) < RECENT
        place = CO.median(k[last], a.position.to_numpy()[in_][order][last], N)
        has = np.flatnonzero((games > 0) | (spells > 0))
        d = pd.DataFrame(dict(games=games, place=place, r=r, b=b, o=o, inns=inns, wr=wr, wb=wb, ww=ww, spells=spells)).iloc[has]
        d.index = pd.Index(c.names[has % P], name="player")
        d["games"] = d.games.astype("float64")
        d["spells"] = d.spells.astype("float64")
        where = has // P
        return {c.sections[s]: d[where == s] for s in np.unique(where)}
    return on_career(career, ("worth_totals",), make)


def _here(career, section: str) -> pd.DataFrame:
    """Everybody's totals in one competition (`_totals`)."""
    got = _totals(career).get(section)
    return got.copy() if got is not None else pd.DataFrame(columns=["games", "place", "r", "b", "o", "inns", "wr", "wb", "ww", "spells"], dtype="float64")


def usual(career, section: str) -> dict:
    """The usual here: for each place in the order the average, runs a ball, wickets a ball, balls and times out a match
    (`slot`), the same for players by where they usually bat (`place`), and the regular and part-time bowlers'."""
    # (worked out from this competition's own matches, and kept under them: 24 December, a new match in one competition had every other one's worked out again)
    from .keep import by_matches, on_career
    return on_career(career, ("worth_usual", section), lambda: by_matches(
        career, "worth_usual", career.matches.match_id[career.matches.section == section], lambda: _usual(career, section), ("ccstats.worth",), extra=(section,)))


def _slots(career) -> dict:
    """{competition: runs, balls and times out for each place in the order}, every competition's in one go."""
    from .keep import on_career

    def make():
        m, b = career.matches, career.batting
        b = b[b.did_bat]
        sec = b.match_id.map(dict(zip(m.match_id, m.section)))
        d = b[["runs", "balls", "out"]].groupby([sec.rename("section"), b.position]).sum()
        return {k: x.droplevel(0) for k, x in d.groupby(level=0)}
    return on_career(career, ("worth_slots",), make)


def _usual(career, section: str) -> dict:
    ids = set(career.matches.match_id[career.matches.section == section])
    sides = max(len(ids) * 2, 1)
    d = _slots(career).get(section)
    d = pd.DataFrame(columns=["runs", "balls", "out"], dtype="int64") if d is None else d
    r, n, o = d.runs, d.balls, d.out
    slot = pd.DataFrame(dict(avg=r / o.replace(0, np.nan), rpb=r / n.replace(0, np.nan), opb=o / n.replace(0, np.nan), balls=n / sides, outs=o / sides)).reindex(ORDER)
    tot = _here(career, section)
    at = tot.place.round().clip(1, 11)
    q = tot.groupby(at)[["r", "b", "o"]].sum().reindex(ORDER).fillna(0)
    # (a place nobody has filled yet, on a career's first matches: like its neighbours)
    slot = slot.interpolate(limit_direction="both")
    # The players who usually bat at a place lean on what's made at that place, until there are plenty of them (30 December: on a career's 28 matches the ones who bat at 3 had averaged 24 and no. 3 made
    # 34, so whoever bats at 3 started 10 runs down, and somebody averaging 52 there was said to cost the side 2.6 runs a match)
    lean = slot.avg.gt(0) & slot.rpb.gt(0)
    outs = np.where(lean, PLACE_OUTS, 0.0)
    runs = np.where(lean, PLACE_OUTS * slot.avg, 0.0)
    balls = np.where(lean, runs / slot.rpb.where(lean, 1.0), 0.0)
    r_, b_, o_ = q.r + runs, q.b + balls, q.o + outs
    place = pd.DataFrame(dict(avg=r_ / o_.replace(0, np.nan), rpb=r_ / b_.replace(0, np.nan), opb=o_ / b_.replace(0, np.nan))).interpolate(limit_direction="both")
    is_reg = _regular(tot, _kind(career, section))
    reg, part = tot[is_reg], tot[(tot.spells > 0) & ~is_reg]

    def bowl(d):
        r, n, w = d.wr.sum(), d.wb.sum(), d.ww.sum()
        return dict(avg=r / w if w else np.nan, rpb=r / n if n else np.nan, wpb=w / n if n else np.nan, balls=float(n))
    every, regular, parts = bowl(tot), bowl(reg), bowl(part)
    if not every["avg"] > 0:        # (nobody has bowled here yet, or no bowler has a wicket yet, or they came without a run: 30 a wicket till one costs something)
        pace = every["rpb"] if np.isfinite(every["rpb"]) and every["rpb"] > 0 else 1.0
        every = dict(avg=30.0, rpb=pace, wpb=pace / 30, balls=every["balls"])
    if regular["balls"] < 600 or not regular["avg"] > 0:
        regular = every
    a, e = regular["avg"] * PART_DEARER[0], regular["rpb"] * PART_DEARER[1]
    if parts["balls"] >= 600 and np.isfinite(parts["avg"]):
        a, e = max(a, parts["avg"]), max(e, parts["rpb"])
    parts = dict(avg=a, rpb=e, wpb=e / a, balls=parts["balls"])
    # regular bowlers by where they bat, each part of the order leaning on all of them; and how regular bowlers bat there
    # against the usual of the place
    band, of = pd.Series(0, index=ORDER), {}
    seen = at.fillna(8)
    for k, (lo, hi) in enumerate(BANDS):
        band.loc[lo:hi] = k
        g = reg[seen.reindex(reg.index).between(lo, hi)]
        w, n = BAND_WKTS, BAND_WKTS / regular["wpb"]
        ba, br = (g.wr.sum() + w * regular["avg"]) / (g.ww.sum() + w), (g.wr.sum() + n * regular["rpb"]) / (g.wb.sum() + n)
        o, each = g.o.sum(), seen.reindex(g.index).map(place.avg)
        pace = seen.reindex(g.index).map(place.rpb)
        want, quick = float((g.o * each).sum()), float((g.b * pace).sum())
        stay = (place.avg / place.rpb.where(place.rpb > 0)).loc[lo:hi].mean()         # balls an out (nothing to say where nobody has scored yet)
        top, fast = BAND_OUTS * float(place.avg.loc[lo:hi].mean()), BAND_OUTS * float(stay if np.isfinite(stay) else 0) * float(place.rpb.loc[lo:hi].mean())
        # (against the usual of the place; as usual while nobody has made a run there)
        of[k] = dict(avg=ba, rpb=br, wpb=br / ba, bat=float((g.r.sum() + top) / (want + top)) if o and want + top > 0 else 1.0,
                     pace=float((g.r.sum() + fast) / (quick + fast)) if o and quick + fast > 0 else 1.0)
    bowls = pd.DataFrame({c: band.map(lambda k, c=c: of[k][c]) for c in ("avg", "rpb", "wpb", "bat", "pace")}, index=ORDER)
    bat = dict(avg=tot.r.sum() / max(tot.o.sum(), 1), rpb=tot.r.sum() / max(tot.b.sum(), 1), opb=tot.o.sum() / max(tot.b.sum(), 1))
    main, share = MAIN[_kind(career, section)]
    slot = slot.fillna(bat)
    # (`at`: a place's own five numbers at hand: they're asked for once a player and place, many thousands of times)
    at_ = {int(r[0]): tuple(map(float, r[1:])) for r in slot[["avg", "rpb", "opb", "balls", "outs"]].itertuples()}
    return dict(kind=_kind(career, section), matches=len(ids), slot=slot, at=at_, place=place.fillna(bat), bowl=every, regular=regular, part=parts, bowls=bowls,
                main=main, balls=every["balls"] / sides * share, wickets=tot.ww.sum() / sides * share)


def _start(u: dict, at: pd.Series, reg: pd.Series) -> dict:
    """The usual each player starts from, by where they bat (`at`, 1 to 11) and whether they're a regular bowler: avg, rpb
    (batting), bavg, brpb, bwpb (bowling)."""
    reg = reg.astype(bool)
    pick = lambda c: np.where(reg, at.map(u["bowls"][c]), u["part"][c])   # noqa: E731
    return dict(avg=at.map(u["place"].avg) * np.where(reg, at.map(u["bowls"].bat), 1.0), rpb=at.map(u["place"].rpb) * np.where(reg, at.map(u["bowls"].pace), 1.0),
                bavg=pd.Series(pick("avg"), index=at.index), brpb=pd.Series(pick("rpb"), index=at.index), bwpb=pd.Series(pick("wpb"), index=at.index))


def _others(career, section: str) -> list[str]:
    """The other competitions of the same kind of cricket."""
    m = career.matches
    f = m.groupby("section").format.first().map(KIND)
    return [s for s in f.index if f[s] == _kind(career, section) and s != section]


def _gaps(career, section: str) -> pd.DataFrame:
    """What everybody has done in one competition against its own usual at their place (the columns of `_elsewhere`): worked out once, for every other
    competition that asks."""
    from .keep import on_career

    def make():
        u = usual(career, section)
        d = _here(career, section)
        at = d.place.round().clip(1, 11)
        f = _start(u, at, _regular(d, u["kind"]))
        d["V"], d["O"] = d.r - d.o * f["avg"], d.o
        d["Q"], d["B"] = d.r - d.b * f["rpb"], d.b
        d["WV"], d["WQ"] = d.ww * f["bavg"] - d.wr, d.wb * f["brpb"] - d.wr
        d["pg"] = d.place * d.games
        return d[["V", "O", "Q", "B", "WV", "ww", "WQ", "wb", "games", "pg", "spells", "inns"]]
    return on_career(career, ("worth_gaps", section), make)


def _elsewhere(career, section: str) -> pd.DataFrame:
    """What each player has done in other cricket of the same kind, each competition against its own usual at their
    place: V (runs above it for their times out), O, Q (runs above it off their balls), B, WV, WO, WQ, WB (the same bowling,
    runs saved), place, bowls. Names that are surely two men are left out."""
    from .keep import on_career

    def make():
        from .scouting import countries
        shared = countries(career)
        shared = set(shared[shared.shared].player) if len(shared) else set()
        parts = [_gaps(career, s) for s in _others(career, section)]
        if not parts:
            return pd.DataFrame(columns=["V", "O", "Q", "B", "WV", "ww", "WQ", "wb", "games", "pg", "spells", "inns", "place", "bowls"])
        d = pd.concat(parts).groupby(level=0).sum()
        d["place"] = d.pg / d.games.replace(0, np.nan)
        d["bowls"] = _regular(d, _kind(career, section))
        return d[~d.index.isin(shared)]
    return on_career(career, ("worth_elsewhere", section), make)


def carry(career, section: str) -> dict:
    """How much of a gap from the usual in other cricket of this kind shows up here: {avg, rate, bowl, econ: {share (0.8
    = four fifths), players, own}}, from the players with a record at both in this career; CARRY's with too few."""
    def make():
        u, kind = usual(career, section), _kind(career, section)
        d = _here(career, section)
        f = _start(u, d.place.round().clip(1, 11), _regular(d, kind))
        here = pd.DataFrame(dict(avg=d.r - d.o * f["avg"], avg_n=d.o, rate=d.r - d.b * f["rpb"], rate_n=d.b,
                                 bowl=d.ww * f["bavg"] - d.wr, bowl_n=d.ww, econ=d.wb * f["brpb"] - d.wr, econ_n=d.wb))
        e = _elsewhere(career, section)
        there = pd.DataFrame(dict(avg=e.V, avg_n=e.O, rate=e.Q, rate_n=e.B, bowl=e.WV, bowl_n=e.ww, econ=e.WQ, econ_n=e.wb))
        j = here.add_suffix("_h").join(there.add_suffix("_t"), how="inner")
        need = dict(avg=8, rate=120, bowl=12, econ=200)
        out = {}
        for k, least in need.items():
            q = j[(j[f"{k}_n_h"] >= least) & (j[f"{k}_n_t"] >= least)]
            share, own = CARRY[kind][k], False
            if len(q) >= CARRY_MIN:
                x, y = (q[f"{k}_t"] / q[f"{k}_n_t"]).to_numpy(float), (q[f"{k}_h"] / q[f"{k}_n_h"]).to_numpy(float)
                w = np.minimum(q[f"{k}_n_t"], q[f"{k}_n_h"]).to_numpy(float)
                x, y = x - np.average(x, weights=w), y - np.average(y, weights=w)
                vx = np.sum(w * x * x)
                if vx > 0:
                    got = float(np.sum(w * x * y) / vx)
                    # leaning on what was measured before until plenty of players have both
                    share, own = (len(q) * got + CARRY_MIN * share) / (len(q) + CARRY_MIN), True
            out[k] = dict(share=float(np.clip(share, 0.0, 1.0)), players=int(len(q)), own=own)
        return out
    return _kept(career, "worth_carry", section, make)


def came_later(career, section: str) -> set:
    """Who came in after the competition's first 600 days in the career: the ones before may have played for years already."""
    from .keep import on_career

    def make():
        m = career.matches[career.matches.section == section]
        a = career.batting[career.batting.match_id.isin(set(m.match_id))]
        if a.empty:
            return set()
        first = a.match_id.map(m.set_index("match_id").date).groupby(a.player).min()
        return set(first[first > m.date.min() + pd.Timedelta(days=600)].index)
    return on_career(career, ("worth_came_later", section), make)


def newcomers(career, section: str) -> pd.DataFrame:
    """Innings in the top seven by players who came in after the competition's first 600 days in the career (the ones
    before may have played for years already), oldest first: player, k (their 1st, 2nd... here), runs, out, balls, usual
    (the average at that place), pace (runs a ball there), team, date, match_id."""
    from .keep import on_career

    def make():
        m = career.matches[career.matches.section == section]
        cols = ["player", "k", "runs", "out", "balls", "usual", "pace", "team", "date", "match_id"]
        if m.empty:
            return pd.DataFrame(columns=cols)
        a = career.batting[career.batting.match_id.isin(set(m.match_id))]
        a = a.assign(date=a.match_id.map(m.set_index("match_id").date))
        b = a[a.did_bat & (a.position <= 7) & a.player.isin(came_later(career, section))].sort_values(["date", "match_id", "innings_no"], kind="stable")
        s = usual(career, section)["slot"]
        b = b.assign(k=b.groupby("player").cumcount() + 1, usual=b.position.map(s.avg), pace=b.position.map(s.rpb))
        return b[cols].reset_index(drop=True)
    return on_career(career, ("worth_newcomers", section), make)


def start(career, section: str) -> dict:
    """How new batters start here: {share (their average over the first ten innings ÷ the usual at their places), innings,
    own}; the owner's save's figure while the career has too few."""
    d = newcomers(career, section)
    d = d[d.k <= START_INNS]
    base = START[_kind(career, section)]
    want = (d.out * d.usual).sum()
    if len(d) < START_MIN or not want:
        return dict(share=base, innings=int(len(d)), own=False)
    got = float(d.runs.sum() / want)
    return dict(share=float(np.clip((len(d) * got + START_MIN * base) / (len(d) + START_MIN), 0.6, 1.1)), innings=int(len(d)), own=True)


def _bowls_elsewhere(career, section: str) -> pd.Series:
    """How much of a bowler each player is in all their other cricket, of any kind: the balls they bowl a match against what
    makes somebody a bowler there (1 or more: a bowler). Names that are surely two men are left out."""
    from .keep import on_career

    def make():
        from .scouting import countries
        shared = countries(career)
        shared = set(shared[shared.shared].player) if len(shared) else set()
        parts = [pd.DataFrame(dict(x=d.wb / BOWLER_BALLS[_kind(career, s)], games=d.games)) for s, d in _totals(career).items() if s != section]
        if not parts:
            return pd.Series(dtype="float64")
        d = pd.concat(parts).groupby(level=0).sum()
        return (d.x / d.games)[lambda v: ~v.index.isin(shared)]
    return on_career(career, ("worth_bowls_elsewhere", section), make)


def levels(career, section: str) -> pd.DataFrame:
    """What to expect here of everyone who has played this kind of cricket: avg, rpb (runs a ball), opb (times out a
    ball), bowl_avg, bowl_rpb, wpb (wickets a ball), place (where they usually bat), bowls (a regular bowler), games, inns,
    spells (here), other (games of this kind elsewhere), new (nothing here yet)."""
    # (who bowls is told from all of their cricket, so these are kept under every match of the career)
    from .keep import by_matches, on_career
    return on_career(career, ("worth_levels", section), lambda: by_matches(
        career, "worth_levels", career.matches.match_id, lambda: _levels(career, section), ("ccstats.worth", "ccstats.scouting"), extra=(section,)))


def _levels(career, section: str) -> pd.DataFrame:
    u, k = usual(career, section), SETTLE[_kind(career, section)]
    d = _here(career, section)
    e = _elsewhere(career, section)
    d = d.join(e[["V", "O", "Q", "B", "WV", "ww", "WQ", "wb", "games", "place", "spells"]].add_prefix("e_"), how="outer")
    nums = [c for c in d.columns if c not in ("place", "e_place")]
    d[nums] = d[nums].fillna(0)
    c = carry(career, section)
    d["other"] = d.e_games
    d["new"] = d.games == 0
    d["place"] = d.place.where(d.place.notna(), d.e_place).fillna(8.0)
    # a regular bowler here: by the balls they bowl a match, with two matches' worth of what they do in the rest of their
    # cricket, of any kind (a bowler whose only T20I was rained on isn't a batter); somebody at the tail in their first match
    # or two who hasn't bowled anywhere is there to bowl
    rest = _bowls_elsewhere(career, section).reindex(d.index)
    much = (d.wb / BOWLER_BALLS[_kind(career, section)] + FEW * rest.fillna(0)) / (d.games + np.where(rest.notna(), FEW, 0)).clip(lower=1)
    d["bowls"] = (much >= 1) | ((d.place >= 8) & (d.games + d.e_games <= FEW) & (d.wb + d.e_wb == 0) & rest.fillna(0).eq(0))
    at = d.place.round().clip(1, 11)

    def moved(v, n, key):
        """The usual's move for what they did elsewhere: the gap there, as much of it as carries over, less for a shorter
        record than the ones it was measured on."""
        full = RECORD[key]
        gap = d[v] / d[n].replace(0, np.nan)
        return (gap * c[key]["share"] * (d[n] / (d[n] + full)) * 2).clip(-abs(gap), abs(gap)).fillna(0)
    # a new batter starts below the usual, and less so with every innings (new: never here yet, or came in later; nobody is new for having few innings in a career that has only begun, 30 December)
    fresh = d.new | d.index.isin(came_later(career, section))
    slow = 1 - (1 - start(career, section)["share"]) * (1 - (d.inns / (1.5 * START_INNS)).clip(upper=1)) * fresh
    f = _start(u, at, d.bowls.astype(bool))
    a0 = f["avg"] * slow + moved("e_V", "e_O", "avg")
    s0 = (f["rpb"] + moved("e_Q", "e_B", "rate")).clip(lower=0.05)
    q0 = at.map(u["place"].opb) / slow
    d["avg"] = (d.r + k["outs"] * a0) / (d.o + k["outs"])
    d["rpb"] = (d.r + k["balls"] * s0) / (d.b + k["balls"])
    d["opb"] = (d.o + k["outs"]) / (d.b + k["outs"] / q0)
    b_avg = f["bavg"] - moved("e_WV", "e_ww", "bowl")
    b_rpb = (f["brpb"] - moved("e_WQ", "e_wb", "econ")).clip(lower=0.1)
    b_wpb = f["bwpb"]
    d["bowl_avg"] = (d.wr + k["wkts"] * b_avg) / (d.ww + k["wkts"])
    d["bowl_rpb"] = (d.wr + k["bowled"] * b_rpb) / (d.wb + k["bowled"])
    d["wpb"] = (d.ww + k["wkts"]) / (d.wb + k["wkts"] / b_wpb)
    d["load"] = d.wb / d.games.replace(0, np.nan)            # balls a match: who bowls most in an eleven
    d["load"] = d["load"].fillna(d.e_wb / d.e_games.replace(0, np.nan)).fillna(0.0)
    out = d[["avg", "rpb", "opb", "bowl_avg", "bowl_rpb", "wpb", "place", "bowls", "load", "games", "inns", "spells", "o", "b", "ww", "wb", "other", "new"]]
    s = u["slot"].reindex(at.astype(int))
    if u["kind"] == "multi":
        bat = (out.avg.to_numpy() - s.avg.to_numpy()) * s.outs.to_numpy()
    else:
        bat = ((out.rpb.to_numpy() - s.rpb.to_numpy()) - (out.opb.to_numpy() - s.opb.to_numpy()) * COST[u["kind"]]) * s.balls.to_numpy()
    return out.assign(bat_all=bat, bowl_all=bowling_worth(u, out))


def batting_worth(u: dict, r, slot: int) -> float:
    """Runs a match above the usual batter at that place in the order."""
    s = u["at"][min(max(int(slot), 1), 11)]
    if u["kind"] == "multi":
        return float((r.avg - s[0]) * s[4])
    return float(((r.rpb - s[1]) - (r.opb - s[2]) * COST[u["kind"]]) * s[3])


def bowling_worth(u: dict, r):
    """Runs a match saved against the usual regular bowler, over a main bowler's share of the side's bowling (one row or a
    table of them)."""
    w = u["regular"]
    if u["kind"] == "multi":
        return (w["avg"] - r.bowl_avg) * u["wickets"]
    return ((w["rpb"] - r.bowl_rpb) + (r.wpb - w["wpb"]) * COST[u["kind"]]) * u["balls"]


# --------------------------------------------------------------------------- an eleven
def book(career, section: str) -> dict:
    """Everybody's levels here as quick look-ups: {player: (row, place, load, bowls)}, and the usual."""
    from .keep import on_career

    def make():
        L = levels(career, section)
        return dict(section=section, u=usual(career, section), rows={r.Index: r for r in L.itertuples()})
    return on_career(career, ("worth_book", section), make)


class _Nobody:
    """Someone the career knows nothing about: the usual player in the place they're given."""
    new, bowls, load, games, other, place = True, False, 0.0, 0, 0, 8.0


def eleven(bk: dict, players: list[str]) -> dict:
    """An eleven's strength in runs a match above the usual eleven here: {strength, batting, bowling, bowlers (how many
    regular bowlers), rows: [{player, slot, bat, bowl, main (one of the main bowlers), worth}]}, in the order
    they'd bat: by where each has batted lately."""
    u, rows = bk["u"], bk["rows"]
    known = [(p, rows.get(p)) for p in dict.fromkeys(players)][:11]
    # (two who bat in the same place: by name, so an eleven is worth the same whatever order its names come in, 23 December)
    known.sort(key=lambda x: (x[1].place if x[1] is not None else _Nobody.place, x[0]))
    bowl = sorted([p for p, r in known if r is not None and r.bowls], key=lambda p: (-rows[p].load, -rows[p].bowl_all, p))[:u["main"]]
    out = []
    for k, (p, r) in enumerate(known, 1):
        bat = batting_worth(u, r, k) if r is not None else 0.0
        b = float(bowling_worth(u, r)) if p in bowl else 0.0
        out.append(dict(player=p, slot=k, bat=bat, bowl=b, main=p in bowl, worth=bat + b))
    # overs nobody regular is there for go to part-timers: the best the eleven has
    short = max(u["main"] - len(bowl), 0)
    each = _part_timer(u) if short else 0.0
    batting, bowling = sum(x["bat"] for x in out), sum(x["bowl"] for x in out) + short * each
    return dict(strength=batting + bowling, batting=batting, bowling=bowling, bowlers=sum(1 for _, r in known if r is not None and r.bowls),
                short=short * each, rows=out)


def _part_timer(u: dict) -> float:
    """Runs a match a part-timer costs in the place of a usual regular bowler."""
    part, w = u["part"], u["regular"]
    if u["kind"] == "multi":
        return (w["avg"] - part["avg"]) * u["wickets"]
    return ((w["rpb"] - part["rpb"]) + (part["wpb"] - w["wpb"]) * COST[u["kind"]]) * u["balls"]


def with_each(bk: dict, others: list[str], names) -> dict:
    """{name: (batting, bowling)}: what `eleven` says of these ten with each of `names` in the last place, all worked out at
    once: the ten keep their order whoever comes in, so each name only has to be put in its place. (So everybody who could come
    in can be looked at for every place while you wait: 500 names took two seconds one eleven at a time.)"""
    from bisect import bisect_left
    u, rows = bk["u"], bk["rows"]
    ten = sorted(((rows.get(p) or _Nobody, p) for p in dict.fromkeys(others)), key=lambda x: (x[0].place, x[1]))
    keys = [(r.place, p) for r, p in ten]
    bat = lambda r, k: batting_worth(u, r, k) if r is not _Nobody else 0.0   # noqa: E731
    before, after = [0.0], [0.0] * (len(ten) + 1)          # what those ahead of the new one add, and those behind, one place lower
    for k, (r, _) in enumerate(ten):
        before.append(before[-1] + bat(r, k + 1))
    for k in range(len(ten) - 1, -1, -1):
        after[k] = after[k + 1] + bat(ten[k][0], k + 2)
    can = sorted((-r.load, -r.bowl_all, p, float(bowling_worth(u, r))) for r, p in ten if r.bowls)
    main, turn, each = u["main"], [x[:3] for x in can], _part_timer(u)
    first = [sum(x[3] for x in can[:k]) for k in range(main + 1)]
    out = {}
    for p in names:
        r = rows.get(p) or _Nobody
        k = bisect_left(keys, (r.place, p))
        got = before[k] + bat(r, k + 1) + after[k]
        n, bowl = min(len(can), main), first[main]
        if r.bowls:
            at = bisect_left(turn, (-r.load, -r.bowl_all, p))
            if at < main:
                n, bowl = min(len(can) + 1, main), first[main - 1] + float(bowling_worth(u, r))
        out[p] = (got, bowl + (main - n) * each)
    return out


def xis(career, section: str, team: str, last: int = RECENT) -> list[list[str]]:
    """The side's elevens in its last matches here, the latest last, each in the order it batted. A match abandoned without a ball had no eleven: the one before it counts
    (25 December: after a washed-out match a side's last eleven was nobody at all, and its chance in the next one fell by a third)."""
    from .bygroup import rows_of
    from .records import by_played
    m = career.matches[(career.matches.section == section) & ((career.matches.home == team) | (career.matches.away == team))]
    ids = list(by_played(career, m.sort_values(["date", "match_id"])).match_id)
    n = last
    while True:
        few = ids[-n:]
        b = rows_of(career, career.batting, "team", team, tuple(few))
        b = named_eleven(career, b).sort_values(["innings_no", "position"], kind="stable")
        by = {k: list(dict.fromkeys(g.player))[:11] for k, g in b.groupby("match_id")}
        got = [by[i] for i in few if i in by]
        if len(got) >= last or n >= len(ids):
            return got[-last:]
        n += last


def usual_strength(career, section: str, team: str) -> float | None:
    """The strength of the elevens that earned the side's rating: its last RECENT here, the latest counting most, at
    what everyone in them is worth now; None when it hasn't played here."""
    from .keep import on_career

    def make():
        got = xis(career, section, team)
        if not got:
            return None
        bk = book(career, section)
        return float(np.average([eleven(bk, x)["strength"] for x in got], weights=np.linspace(0.5, 1.0, len(got))))
    return on_career(career, ("worth_usual_xi", section, team), make)


def points_a_run(career, section: str) -> float:
    """Points of win chance that one more run a match is worth in an even game here, beside the ratings. It starts from
    the bell curve of the margins (how thick its middle is: `_bell`) and is weighed by what a stronger or weaker eleven
    than usual has really been worth in this competition's own results (`_measured`): on the owner's save 0.66 points a run in
    T20Is, 0.29 in ODIs and 0.05 in Tests, where the bell curve alone would say about 0.8, 0.5 and 0.2."""
    from .keep import on_career

    def make():
        bell = _bell(career, section) / 25               # (as a step in the log-odds: 4 points a unit at 50-50 is 1/25)
        got = _measured(career, section)
        if not got:
            return bell * 25
        k, se = got
        prior = bell / 2                                 # how far from the bell curve's figure it may well be
        return float(max((k / se ** 2 + bell / prior ** 2) / (1 / se ** 2 + 1 / prior ** 2), 0.0) * 25)
    return on_career(career, ("worth_points", section), make)


def _bell(career, section: str) -> float:
    """The same from the margins alone: points a run at the middle of the bell curve of how far apart the sides finish."""
    from .batorball import table
    m = career.matches[career.matches.section == section]
    d = table(career, m.match_id)
    kind = _kind(career, section)
    spread = SPREAD[kind]
    d = d[d.won] if len(d) else d
    if len(d) >= SPREAD_MIN:
        v = pd.concat([d.bat + d.bowl, -(d.bat + d.bowl)])     # (each match seen from both sides: even on average)
        spread = float(np.clip(v.std(), SPREAD[kind] * 0.6, SPREAD[kind] * 1.6))
    return 100 * 0.3989 / spread


def _measured(career, section: str, least: int = 150) -> tuple[float, float] | None:
    """(what a run a match of a stronger eleven than usual has been worth in the log-odds of winning, how sure), beside the
    ratings and the ground, over every match here with a winner; None with fewer than `least`."""
    from .rankings import chance_scale, team_elo
    v = before(career, section)
    m = career.matches[(career.matches.section == section) & (career.matches.result_type == "win")]
    _, h = team_elo(career, section)
    if not v or h.empty or len(m) < least:
        return None
    rated = {(r.match_id, r.team): r.before for r in h.itertuples()}
    scale = chance_scale(career, section)["scale"]
    rows = []
    for r in m.itertuples():
        a, b = v.get((r.match_id, r.home)), v.get((r.match_id, r.away))
        if not a or not b or a[1] is None or b[1] is None:
            continue
        gap = rated.get((r.match_id, r.home), 1500.0) - rated.get((r.match_id, r.away), 1500.0)
        rows.append((float(r.winner == r.home), scale * gap * np.log(10) / 400, 0.0 if r.neutral else 1.0, (a[0] - a[1]) - (b[0] - b[1])))
    if len(rows) < least:
        return None
    d = np.array(rows)
    y, off, X = d[:, 0], d[:, 1], d[:, 2:]
    k = np.zeros(2)
    for _ in range(30):
        p = 1 / (1 + np.exp(-(X @ k + off)))
        H = (X * (p * (1 - p))[:, None]).T @ X + np.eye(2) * 1e-6
        k = k - np.linalg.solve(H, X.T @ (p - y) + 1e-6 * k)
    return float(k[1]), float(np.sqrt(np.linalg.inv(H)[1, 1]))


def shifted(p: float, runs: float, points: float) -> float:
    """A chance (0-1) moved by so many runs a match, each worth `points` in an even game (less the further it is from
    even, so it never leaves 0 to 1)."""
    p = min(max(p, 0.01), 0.99)
    z = np.log(p / (1 - p)) + 4 * points / 100 * runs
    return float(1 / (1 + np.exp(-z)))


def before(career, section: str) -> dict:
    """{(match, side): (the strength of its eleven, the strength of the ones before it or None with fewer than five)} for
    every match here, each player judged only on what they'd done before that day: what was known then."""
    from .keep import by_matches
    ids = career.matches[career.matches.section == section].match_id
    return by_matches(career, "worth_before", ids, lambda: _before(career, section), ("ccstats.worth",), extra=(section,))


def _before(career, section: str) -> dict:
    kind = _kind(career, section)
    k, u = SETTLE[kind], usual(career, section)
    m = career.matches[career.matches.section == section].sort_values(["date", "match_id"]).reset_index(drop=True)
    if m.empty:
        return {}
    at = {x: i for i, x in enumerate(m.match_id)}
    a = career.batting[career.batting.match_id.isin(at)]
    a = a.assign(t=a.match_id.map(at))
    b = a[a.did_bat].groupby(["t", "player"]).agg(r=("runs", "sum"), b=("balls", "sum"), o=("out", "sum"))
    w = career.bowling[career.bowling.match_id.isin(at) & (career.bowling.balls > 0)]
    w = w.assign(t=w.match_id.map(at)).groupby(["t", "player"]).agg(wr=("runs", "sum"), wb=("balls", "sum"), ww=("wickets", "sum"))
    x = a.sort_values(["t", "innings_no", "position"]).drop_duplicates(["t", "team", "player"])[["t", "team", "player", "position", "match_id"]]
    x = x.join(b, on=["t", "player"]).join(w, on=["t", "player"])
    cols = ["r", "b", "o", "wr", "wb", "ww"]
    x[cols] = x[cols].astype(float).fillna(0)
    x = x.sort_values(["player", "t"], kind="stable")
    x[["R", "B", "O", "WR", "WB", "WW"]] = (x.groupby("player")[cols].cumsum() - x[cols]).to_numpy()
    x = named_eleven(career, x).sort_values(["t", "team", "position"], kind="stable")          # (a side known only by its bowlers has no eleven to be strong or weak)
    x["slot"] = x.groupby(["t", "team"]).cumcount() + 1
    x = x[x.slot <= 11].copy()
    s, wl, sl = x.slot.map, u["regular"], u["slot"]
    avg = (x.R + k["outs"] * s(sl.avg)) / (x.O + k["outs"])
    if kind == "multi":
        bat = (avg - s(sl.avg)) * s(sl.outs)
        bowl = (wl["avg"] - (x.WR + k["wkts"] * wl["avg"]) / (x.WW + k["wkts"])) * u["wickets"]
    else:
        rpb = (x.R + k["balls"] * s(sl.rpb)) / (x.B + k["balls"])
        opb = (x.O + k["outs"]) / (x.B + k["outs"] / s(sl.opb))
        bat = ((rpb - s(sl.rpb)) - (opb - s(sl.opb)) * COST[kind]) * s(sl.balls)
        bowl = ((wl["rpb"] - (x.WR + k["bowled"] * wl["rpb"]) / (x.WB + k["bowled"]))
                + ((x.WW + k["wkts"]) / (x.WB + k["wkts"] / wl["wpb"]) - wl["wpb"]) * COST[kind]) * u["balls"]
    x = x.assign(bat=bat, bowl=bowl)
    top = x.sort_values("WB", ascending=False, kind="stable").groupby(["t", "team"]).head(u["main"]).groupby(["t", "team"]).bowl.sum()
    v = (x.groupby(["t", "team"]).bat.sum() + top).dropna()
    out: dict = {}
    seen: dict = {}
    mid = m.match_id.tolist()
    for (t, team), now in v.items():          # (in the order played: t is the match's place)
        h = seen.setdefault(team, [])
        last = h[-RECENT:]
        out[(mid[t], team)] = (float(now), float(np.average(last, weights=np.linspace(0.5, 1.0, len(last)))) if len(last) >= 5 else None)
        h.append(float(now))
    return out


def tested(career, section: str, skip: int = 150) -> dict | None:
    """How often the stronger eleven on paper won, judged for every match from only what everyone had done before it:
    {games, right (%), rating_games, rating_right (%), both, both_right}. The first `skip` matches (nobody has a record
    yet) aren't judged; None with fewer than 50 left."""
    from .rankings import team_elo
    v = before(career, section)
    m = career.matches[career.matches.section == section].sort_values(["date", "match_id"]).reset_index(drop=True)
    _, h = team_elo(career, section)
    rated = {(r.match_id, r.team): r.before for r in h.itertuples()} if len(h) else {}
    xi = ra = both = n = rn = bn = 0
    for i, r in enumerate(m.itertuples()):
        a, b = v.get((r.match_id, r.home)), v.get((r.match_id, r.away))
        if i < skip or r.result_type != "win" or not a or not b:
            continue
        won, gap = r.winner == r.home, a[0] - b[0]
        g2 = rated.get((r.match_id, r.home), 1500.0) - rated.get((r.match_id, r.away), 1500.0)
        if gap:
            n, xi = n + 1, xi + int((gap > 0) == won)
        if g2:
            rn, ra = rn + 1, ra + int((g2 > 0) == won)
        if gap and g2 and (gap > 0) == (g2 > 0):
            bn, both = bn + 1, both + int((gap > 0) == won)
    if n < 50 or not rn:
        return None
    return dict(games=n, right=100 * xi / n, rating_games=rn, rating_right=100 * ra / rn, both=bn, both_right=100 * both / bn if bn else np.nan)


# --------------------------------------------------------------------------- the elevens in the predicted result
def step(career, section: str, me: str, opp: str, xi: list[str] | None = None, their: list[str] | None = None) -> dict | None:
    """What the two elevens do to a chance: {runs (yours better than theirs, each against the ones that earned the side's
    rating), points (a run a match's worth), mine, theirs (`eleven`s), mine_usual, theirs_usual, xi, their}. The elevens: the
    ones given, else each side's last one here. None when either side hasn't played here."""
    a, b = usual_strength(career, section, me), usual_strength(career, section, opp)
    if a is None or b is None:
        return None
    bk = book(career, section)
    xi = xi or (xis(career, section, me, 1) or [[]])[-1]
    their = their or (xis(career, section, opp, 1) or [[]])[-1]
    x, y = eleven(bk, xi), eleven(bk, their)
    return dict(runs=(x["strength"] - a) - (y["strength"] - b), points=points_a_run(career, section), mine=x, theirs=y, mine_usual=a, theirs_usual=b,
                xi=list(xi), their=list(their))


def movers(st: dict, p: float, decided: float = 1.0, top: int = 3) -> list[dict]:
    """The players who move a chance most, both sides together by side: {player, mine, points (of win chance, + good for
    you)}: what would change if the usual player in their place played instead. `st`: a `step`; `p`: the chance of winning a
    match with a winner (0-1); `decided`: how many matches have one."""
    out = []
    for side, sign in (("mine", 1), ("theirs", -1)):
        rows = [dict(player=r["player"], mine=side == "mine", points=(p - shifted(p, -sign * r["worth"], st["points"])) * decided * 100) for r in st[side]["rows"]]
        rows.sort(key=lambda r: (-round(abs(r["points"]), 9), r["player"]))
        out += rows[:top]
    return out

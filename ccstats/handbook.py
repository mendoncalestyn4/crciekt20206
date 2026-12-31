"""The captain's handbook (round 9, N9; the owner's pick of 23 December): the rules this career has proved, for one
competition, in plain sentences, each with how many matches it rests on and how sure that makes it. Nothing here is a rule
from real cricket: every one is counted from the career's own scorecards, and counted again after every match.

How sure: from the range the true figure can be in (19 times in 20): within 6 points either way "very sure", within 12
"fairly sure", wider "a hint". A rule with too few matches says how many more it needs."""

from __future__ import annotations

from math import sqrt

import numpy as np
import pandas as pd

from .stats import begun_in, KIND, a_an, as_word, counted

NEED = 20            # matches before a rule is said at all
OWN = 60             # last innings (or first-innings leads) before a multi-day competition speaks for itself
HAUL = {"t20": 4, "one": 4, "multi": 5}
BIG = {"t20": 50, "one": 100, "multi": 150}
TARGETS = [(150, 199), (200, 249), (250, 299), (300, 349), (350, 399), (400, 10_000)]
OVERS = [(130, 10_000, "130 or more overs left"), (100, 130, "100 to 130 overs left"), (70, 100, "70 to 100 overs left"), (0, 70, "under 70 overs left")]


def _range(k: float, n: int) -> float:
    """How far either way the true share can be, in points (19 times in 20)."""
    if not n:
        return 100.0
    p = (k + 1) / (n + 2)
    return 196 * sqrt(p * (1 - p) / (n + 2))


def how_sure(k: float, n: int) -> str:
    r = _range(k, n)
    return "very sure" if r <= 6 else "fairly sure" if r <= 12 else "a hint"


def _edge(k: int, n: int, none: str, one: str) -> str:
    """What a share against half says: the edge when it's beyond luck, none when it's close to half for sure, else that it
    can't be told yet."""
    p, off = k / n * 100, max(_range(k, n), 3)
    return one if abs(p - 50) > off else none if abs(p - 50) + off <= 8 else "too few yet to say that it matters"


def _rule(key: str, title: str, say: str, n: int, sure: str, unit: str = "match", rows=None, cols=None, tab: str = "", why: str = "") -> dict:
    return dict(key=key, title=title, say=say, n=int(n), rests=counted(n, unit), sure=sure, need=0, rows=rows or [], cols=cols or [], tab=tab, why=why)


def _few(key: str, title: str, have: int, need: int, unit: str, why: str = "", tab: str = "") -> dict:
    return dict(key=key, title=title, say="", n=int(have), rests=counted(have, unit), sure="", need=int(max(need - have, 1)), needs=counted(max(need - have, 1), unit),
                rows=[], cols=[], tab=tab, why=why)


def rules(career, section: str) -> dict:
    """{kind, matches, rules: [...]}: every rule for the competition, the ones that need more matches last."""
    m = career.matches[career.matches.section == section]
    if m.empty:
        return dict(kind="", matches=0, rules=[])
    kind = KIND.get(m.format.iloc[0], "one")
    ids = list(m.match_id)
    out: list[dict] = []
    if kind == "multi":
        out += [_declare(career, section), _bowl_out(career, section), _follow_on(career, section), _lead(career, ids)]
    out += [_enough(career, ids, kind, section)]
    out += [_wicket(career, ids, kind, section)] if kind != "multi" else [_stands(career, ids, section)]
    if kind != "multi":
        out += [_toss(career, ids, section)]
    out += [_haul(career, ids, kind, section), _big(career, ids, kind, section), _patience(career, ids, section), _newcomers(career, section),
            _favourites(career, section), _home(career, ids, section), _series(career, ids)]
    out = [r for r in out if r]
    return dict(kind=kind, matches=len(m), rules=[r for r in out if not r["need"]] + [r for r in out if r["need"]])


# --------------------------------------------------------------------------- multi-day cricket
def _last(career, section: str) -> tuple[pd.DataFrame, bool]:
    """The last innings to go by: this competition's, or every multi-day one's with fewer than OWN."""
    from .timeleft import last_innings
    d = last_innings(career, [section])
    return (d, True) if len(d) >= OWN else (last_innings(career), False)


def _where(own: bool, section: str) -> str:
    return "" if own else f" (in all multi-day cricket: {section} alone has too few yet)"


def targets(career, section: str) -> dict:
    """What happened to sides setting a target, by its size and the overs left: {rows: [{target, overs, games, won, drew,
    lost (%)}], own, games}: only the boxes with five games or more."""
    d, own = _last(career, section)
    rows = []
    for lo, hi in TARGETS:
        for a, b, label in OVERS:
            q = d[(d.target >= lo) & (d.target <= hi) & (d.left >= a) & (d.left < b)]
            if len(q) >= 5:
                rows.append(dict(target=f"{lo}–{hi}" if hi < 1000 else f"{lo} or more", low=lo, overs=label, games=len(q),
                                 won=float((q.result == "bowled out").mean() * 100), drew=float((q.result == "held").mean() * 100),
                                 lost=float((q.result == "chased").mean() * 100)))
    return dict(rows=rows, own=own, games=len(d))


def _declare(career, section: str) -> dict:
    t = targets(career, section)
    title, why = "When to declare", "The target to leave them, and the overs to leave yourself to bowl them out."
    if t["games"] < NEED:
        return _few("declare", title, t["games"], NEED, "last innings", why)
    time = [r for r in t["rows"] if r["overs"] == OVERS[0][2]]
    parts, n, k = [], 0, 0.0
    safe = next((r for r in time if r["lost"] <= 10 and r["games"] >= 5), None)
    even = next((r for r in time if r["won"] > 50), None)
    if even:
        parts.append(f"With {OVERS[0][2]}, a target of {even['low']} is where the side setting it starts to win more often than not "
                     f"({even['target']}: won {even['won']:.0f}%, lost {even['lost']:.0f}%)")
        n, k = even["games"], even["games"] * even["won"] / 100
    if safe:
        chased = "has never been chased" if not safe["lost"] else f"has been chased {safe['lost']:.0f}% of the time"
        parts.append(f"{safe['low']} is safe: {safe['target']} {chased} and won {safe['won']:.0f}%")
        n, k = safe["games"], safe["games"] * safe["won"] / 100
    short = [r for r in t["rows"] if r["overs"] != OVERS[0][2] and r["low"] >= 300]
    if short:
        x = max(short, key=lambda r: r["games"])
        parts.append(f"With {x['overs']}, setting {x['target']} won {x['won']:.0f}% and was drawn {x['drew']:.0f}%")
    if not parts:
        return _few("declare", title, t["games"], t["games"] + NEED, "last innings", why)
    return _rule("declare", title, ". ".join(parts) + "." + _where(t["own"], section), t["games"], how_sure(k, n), "last innings",
                 [[r["target"], r["overs"], r["games"], f"{r['won']:.0f}%", f"{r['drew']:.0f}%", f"{r['lost']:.0f}%"] for r in t["rows"]],
                 ["Target", "Time", "Mat", "Won", "Drawn", "Lost"], "Chase calculator", why)


def _bowl_out(career, section: str) -> dict:
    d, own = _last(career, section)
    q = d[d.all_out].overs
    title, why = "How long to bowl a side out in the last innings", "How many overs to leave when you declare."
    if len(q) < NEED:
        return _few("bowl out", title, len(q), NEED, "last innings", why)
    a, b, c = (int(round(q.quantile(x))) for x in (0.5, 0.75, 0.9))
    # (as sure as the middle one is steady: how far it can be out, as a share of itself)
    off = 1.25 * q.std() / sqrt(len(q)) * 1.96 / a
    return _rule("bowl out", title, f"Half the sides bowled out in the last innings were gone within {counted(a, 'over')}, three in four within {b}, nine in ten within {c}."
                 + _where(own, section), len(q), "very sure" if off < 0.08 else "fairly sure" if off < 0.16 else "a hint", "last innings", why=why, tab="Chase calculator")


def follow_ons(career, section: str) -> dict:
    """Sides that could enforce the follow-on (a lead of 200 in Tests, 150 in other multi-day cricket) and what they did:
    {on: (games, won, drew, lost), off: (...), own}."""
    m = career.matches
    multi = m[m.format.map(KIND) == "multi"]
    here = multi[multi.section == section]
    out = {}
    for own, g in ((True, here), (False, multi)):
        info = g[g.result_type.isin(["win", "draw"])].set_index("match_id")            # (a tie is neither won nor lost)
        i = begun_in(career)[begun_in(career).match_id.isin(set(info.index))].sort_values(["match_id", "innings_no"])
        got = {True: [], False: []}
        for mid, x in i.groupby("match_id"):
            t, r = x.team.tolist(), x.runs.tolist()
            if len(t) < 3 or t[0] == t[1] or r[0] - r[1] < (200 if info.format[mid] == "Test" else 150):
                continue
            got[t[2] == t[1]].append("W" if info.winner[mid] == t[0] else "D" if info.result_type[mid] == "draw" else "L")
        out = dict(on=got[True], off=got[False], own=own)
        if min(len(got[True]), len(got[False])) >= 10:
            break
    return out


def _follow_on(career, section: str) -> dict:
    f = follow_ons(career, section)
    on, off = f["on"], f["off"]
    title, why = "The follow-on", "Whether to make them bat again or bat yourself."
    if min(len(on), len(off)) < 10:
        return _few("follow-on", title, min(len(on), len(off)), 10, "match", why)
    a, b = on.count("W") / len(on) * 100, off.count("W") / len(off) * 100
    gap = a - b
    se = 196 * sqrt((a / 100) * (1 - a / 100) / len(on) + (b / 100) * (1 - b / 100) / len(off)) if 0 < a < 100 or 0 < b < 100 else 10
    say = (f"Making them follow on won {a:.0f}% of {counted(len(on), 'match', 'matches')}; batting again instead won {b:.0f}% of {len(off)}. "
           + ("It makes no real difference: do what suits your bowlers." if abs(gap) <= max(se, 5) else f"{'Enforce it' if gap > 0 else 'Bat again'}: that has won more."))
    n = len(on) + len(off)
    return _rule("follow-on", title, say + _where(f["own"], section), n, "very sure" if se <= 6 else "fairly sure" if se <= 14 else "a hint",
                 rows=[["Made them follow on", len(on), on.count("W"), on.count("D"), on.count("L")], ["Batted again", len(off), off.count("W"), off.count("D"), off.count("L")]],
                 cols=["", "Mat", "Won", "Drawn", "Lost"], why=why)


def _lead(career, ids) -> dict:
    from .bigpicture import lead_table
    t = lead_table(career, ids)
    title, why = "What a first-innings lead is worth", "How well placed you are at the halfway stage."
    if t["games"] < NEED:
        return _few("lead", title, t["games"], NEED, "match", why)
    r = {x["band"]: x for x in t["rows"]}
    parts = [f"{b} ahead won {r[b]['won']:.0f}%" for b in ("50–99", "100–199", "200 or more") if b in r]
    x = r.get("100–199") or t["rows"][-1]
    return _rule("lead", title, "On first innings, sides " + ", ".join(parts[:-1]) + (" and those " if len(parts) > 1 else "") + parts[-1] + ".", t["games"],
                 how_sure(x["games"] * x["won"] / 100, x["games"]),
                 rows=[[y["band"], y["games"], f"{y['won']:.0f}%", f"{y['drawn']:.0f}%", f"{y['lost']:.0f}%", *([f"{y['tied']:.0f}%"] if t["ties"] else [])] for y in t["rows"]],
                 cols=["Lead", "Mat", "Won", "Drawn", "Lost", *(["Tied"] if t["ties"] else [])], tab="First-innings lead", why=why)


# --------------------------------------------------------------------------- every kind of cricket
def _enough(career, ids, kind: str, section: str) -> dict:
    from .insights import total_enough
    t, _ = total_enough(career, ids)
    title, why = "What total is enough batting first", "When you have enough, and when to keep pushing."
    n = int(t.matches.sum()) if len(t) else 0
    if n < NEED:
        return _few("total", title, n, NEED, "match", why, "Is this total enough?")
    # from the top down, every total (and all above it) that has won so many of its games
    def least(share: float):
        got = None
        for i in range(len(t) - 1, -1, -1):
            up = t.iloc[i:]
            if t.matches.iloc[i] >= 3 and (t.win_pct.iloc[i] < share or share == 50 and t.win_pct.iloc[i] == 50):        # (just half isn't "more often than not": 30 December)
                break
            if up.matches.sum() >= 5 and up.won.sum() / up.matches.sum() * 100 >= share:
                got = (int(t.low.iloc[i]), int(up.matches.sum()), int(up.won.sum()))
        return got
    half, most = least(50), least(70)
    if not half and not most:
        return _rule("total", title, "No total has been safe yet: sides batting first haven't won half their games at any score.", n, "a hint", tab="Is this total enough?", why=why)
    parts = []
    if half and not (most and most[0] == half[0]):          # (the same total twice says it once, the stronger way)
        parts.append(f"From {half[0]} upwards the side batting first wins more often than not ({half[2]:,} of {half[1]:,})")
    if most:
        parts.append((f"from {most[0]} it" if parts else f"From {most[0]} upwards the side batting first") + f" wins seven in ten or more ({most[2]:,} of {most[1]:,})")
    k, q = (most or half)[2], (most or half)[1]
    return _rule("total", title, "; ".join(parts) + ".", n, how_sure(k, q), tab="Is this total enough?", why=why)


def wicket_worth(career, ids) -> tuple[float, int] | None:
    """What a wicket is worth in runs of an innings total here, from innings that weren't all out (their runs against the
    balls they used and the wickets they lost), and how many innings it rests on."""
    m = career.matches[career.matches.match_id.isin(set(ids)) & (career.matches.result_type != "no result")]
    i = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id)) & ~begun_in(career).all_out.astype(bool) & (begun_in(career).balls > 0)]
    if len(i) < 60:
        return None
    X = np.c_[np.ones(len(i)), i.wickets, i.balls].astype(float)
    k, *_ = np.linalg.lstsq(X, i.runs.to_numpy(float), rcond=None)
    return float(-k[1]), len(i)


def _wicket(career, ids, kind: str, section: str) -> dict:
    got = wicket_worth(career, ids)
    title, why = "What a wicket is worth", "What a risk costs: a shot that adds fewer runs than this isn't worth your wicket."
    if not got:
        m = career.matches[career.matches.match_id.isin(set(ids))]
        i = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id)) & ~begun_in(career).all_out.astype(bool) & (begun_in(career).balls > 0)]
        return _few("wicket", title, len(i), 60, "innings", why)
    v, n = got
    return _rule("wicket", title, f"A wicket costs a side about {counted(max(round(v), 0), 'run')} of its total.", n, "very sure" if n >= 600 else "fairly sure" if n >= 200 else "a hint",
                 "innings", why=why)


def stand_worth(career, ids) -> tuple[list[float], pd.DataFrame] | None:
    """What each wicket usually adds in multi-day cricket: ([the runs for the 1st, 2nd... 10th], every stand: k, runs,
    broken). A stand still going when the innings ended counts its runs, and nobody as having broken it. None with fewer than
    60 innings."""
    m = career.matches[career.matches.match_id.isin(set(ids)) & (career.matches.result_type != "no result")]
    i = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id)) & (begun_in(career).balls > 0)]
    if len(i) < 60:
        return None
    f = career.fow[career.fow.match_id.isin(set(m.match_id))].sort_values(["match_id", "innings_no", "wicket"])
    f = f.assign(runs=f.score - f.groupby(["match_id", "innings_no"]).score.shift(fill_value=0))
    last = f.groupby(["match_id", "innings_no"]).agg(at=("score", "last"), down=("wicket", "last"))
    o = i[~i.all_out.astype(bool)].join(last, on=["match_id", "innings_no"]).fillna(dict(at=0, down=0))
    s = pd.concat([pd.DataFrame(dict(k=f.wicket.astype(int), runs=f.runs.astype(float), broken=True)),
                   pd.DataFrame(dict(k=o.down.astype(int) + 1, runs=(o.runs - o["at"]).astype(float), broken=False))], ignore_index=True)
    s = s[s.k.between(1, 10) & (s.runs >= 0)]
    g = s.groupby("k").agg(r=("runs", "sum"), n=("broken", "sum")).reindex(range(1, 11), fill_value=0)
    return [float(x.r / x.n) if x.n else 0.0 for x in g.itertuples()], s


def _stands(career, ids, section: str) -> dict:
    title, why = "What a wicket is worth", "How far a wicket puts you ahead, and how many more to expect from a side with so many down."
    got = stand_worth(career, ids)
    if not got:
        m = career.matches[career.matches.match_id.isin(set(ids))]
        return _few("wicket", title, int((begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))].balls > 0).sum()), 60, "innings", why)
    adds, s = got
    top, n = s[s.k <= 6], int((begun_in(career)[begun_in(career).match_id.isin(set(ids))].balls > 0).sum())
    off = 196 * float(top.runs.std()) / sqrt(max(top.broken.sum(), 1)) / max(top.runs.sum() / max(top.broken.sum(), 1), 1)
    left = lambda d: int(round(sum(adds[d:])))   # noqa: E731
    return _rule("wicket", title, f"One of the first six wickets is worth about {counted(sum(adds[:6]) / 6, 'run')}, one of the last four about {sum(adds[6:]) / 4:.0f}. "
                 f"With five down a side usually has about {left(5)} more in it.", n, "very sure" if off <= 6 else "fairly sure" if off <= 12 else "a hint", "innings",
                 [[f"{d} down", left(d)] for d in (0, 2, 4, 5, 6, 8)], ["Wickets", "Runs still to come"], why=why)


def _toss(career, ids, section: str) -> dict:
    from .teamplay import games
    g = games(career, ids)
    q = g[g.batted_first & g.outcome.isin(["W", "L"])]
    title, why = "Bat or bowl first", "What to do when you win the toss."
    n, k = len(q), int((q.outcome == "W").sum())
    if n < NEED:
        return _few("toss", title, n, NEED, "match", why)
    p = k / n * 100
    said = _edge(k, n, "it doesn't matter", "bat first" if p > 50 else "chase")
    return _rule("toss", title, f"The side batting first has won {p:.0f}% of {counted(n, 'match', 'matches')} with a winner: {said}.", n, how_sure(k, n), tab="", why=why)


def _haul(career, ids, kind: str, section: str) -> dict:
    k_ = HAUL[kind]
    m = career.matches[career.matches.match_id.isin(set(ids)) & career.matches.result_type.isin(["win", "draw"])].set_index("match_id")      # (a draw is a match not won, as in every win %: left out until 25 December)
    w = career.bowling[career.bowling.match_id.isin(set(m.index)) & (career.bowling.wickets >= k_)].drop_duplicates(["match_id", "team"])
    title, why = f"A bowler taking {k_} or more", "How much one big spell decides."
    n = len(w)
    if n < NEED:
        return _few("haul", title, n, NEED, "time", why)
    k = int((w.match_id.map(m.winner) == w.team).sum())
    return _rule("haul", title, f"When one bowler takes {k_} or more in an innings, their side wins {k / n * 100:.0f}% of the time.", n, how_sure(k, n), "time", why=why)


def _big(career, ids, kind: str, section: str) -> dict:
    r_ = BIG[kind]
    m = career.matches[career.matches.match_id.isin(set(ids)) & career.matches.result_type.isin(["win", "draw"])].set_index("match_id")
    b = career.batting[career.batting.match_id.isin(set(m.index)) & (career.batting.runs >= r_)].drop_duplicates(["match_id", "team"])
    title, why = f"A batter making {r_} or more", "How much one big innings decides."
    n = len(b)
    if n < NEED:
        return _few("big", title, n, NEED, "time", why)
    k = int((b.match_id.map(m.winner) == b.team).sum())
    return _rule("big", title, f"When one batter makes {r_} or more, their side wins {k / n * 100:.0f}% of the time.", n, how_sure(k, n), "time", why=why)


def _patience(career, ids, section: str) -> dict:
    from . import slumps as SL
    nx = SL.usual_next(SL.history(career, ids))
    title, why = "How long to stay patient with a player", "How many bad innings to allow before you change."
    if not nx:
        h = SL.history(career, ids)
        return _few("patience", title, int((h.kind == "slump").sum()), SL.MIN_KNOWN, "slump", why, "Is the form real?")
    return _rule("patience", title, f"After ten innings at under 60% of their usual, batters made {nx['share']:.0f}% of it in the next ten; {nx['back']:.0f}% were back to normal "
                 f"and {nx['still']:.0f}% were still in it. {SL.advice(nx)}", nx["n"], how_sure(nx["back"] * nx["n"] / 100, nx["n"]), "slump",
                 why=why, tab="Is the form real?")


def _newcomers(career, section: str) -> dict:
    from . import worth as W
    d = W.newcomers(career, section)
    q = d[d.k <= W.START_INNS]
    title, why = "How new players start", "Give a new batter more than five innings before you judge them."
    outs = int(q.out.sum())
    if outs < 40:
        return _few("newcomers", title, len(q), max(50, len(q) + 40 - outs), "innings", why)          # (as many more as it takes at the least, not "1 more" for ever)
    share = q.runs.sum() / (q.out * q.usual).sum() * 100
    off = 196 * float(q.runs.std()) / sqrt(outs) / (q.usual.mean() or 1)
    word = f"{100 - share:.0f}% below the usual at their place" if share < 98 else f"{share - 100:.0f}% above the usual at their place" if share > 102 else "at the usual for their place"
    return _rule("newcomers", title, f"New batters average {word} over their first ten innings.", len(q), "very sure" if off <= 6 else "fairly sure" if off <= 12 else "a hint",
                 "innings", why=why)


def _favourites(career, section: str) -> dict:
    from .rankings import _rated_games
    g = _rated_games(career, section)
    g = g[g.gap != 0]
    title, why = "How often the better side wins", "How far to trust the ratings, and how often to expect a shock."
    if len(g) < NEED:
        return _few("favourites", title, len(g), NEED, "match", why)
    k = int(((g.gap > 0) == (g.won > 0.5)).sum())
    big = g[g.gap.abs() >= 100]
    kb = int(((big.gap > 0) == (big.won > 0.5)).sum())
    more = f"; rated 100 or more higher, {kb / len(big) * 100:.0f}% of {len(big):,}" if len(big) >= 10 else ""
    return _rule("favourites", title, f"The side rated higher has won {k / len(g) * 100:.0f}% of {counted(len(g), 'match', 'matches')} with a winner{more}.", len(g), how_sure(k, len(g)), tab="Prediction record", why=why)


def _home(career, ids, section: str) -> dict | None:
    m = career.matches[career.matches.match_id.isin(set(ids)) & ~career.matches.neutral.astype(bool) & (career.matches.result_type == "win")]
    title, why = "What playing at home is worth", "Where you can expect to win."
    if len(m) < NEED:
        return _few("home", title, len(m), NEED, "match", why, "Home advantage")
    k = int((m.winner == m.home).sum())
    p = k / len(m) * 100
    said = _edge(k, len(m), "home is no advantage here", "home sides have the edge" if p > 50 else "visitors have done better")
    return _rule("home", title, f"Home sides have won {p:.0f}% of {counted(len(m), 'match', 'matches')} with a winner: {said}.", len(m), how_sure(k, len(m)), tab="Home advantage", why=why)


def _series(career, ids) -> dict | None:
    from .bigpicture import _series_states
    d = _series_states(career, ids)
    if d.empty:
        return None
    q = d[(d.length >= 3) & (d.up == 1) & (d.down == 0) & (d.played == 1)]
    title, why = "Winning the first match of a series", "How much the first match matters."
    if len(q) < NEED:
        return _few("series", title, len(q), NEED, "series", why, "Series momentum")
    k = int((q.end == "won").sum())
    lost = int((q.end == "lost").sum())
    return _rule("series", title, f"In series of three or more, the side that won the first match won the series {k / len(q) * 100:.0f}% of the time and lost it {lost / len(q) * 100:.0f}%.",
                 len(q), how_sure(k, len(q)), "series", tab="Series momentum", why=why)


__all__ = ["rules", "targets", "follow_ons", "wicket_worth", "how_sure", "a_an", "as_word"]

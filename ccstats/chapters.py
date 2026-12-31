"""The match in chapters (the owner's pick of 22 December, chart 1: "merge a and c": the tug of war told in chapters).

The win-chance line (winprob.match_line) is cut where it turns: every stretch in which one side pulled the match its way
is a chapter, never running from one innings into the next. Small wobbles aren't chapters: a turn counts from a few
points, and from more when there would be too many (at most 7 in one-day cricket, 8 over several days). Each chapter
says who won it, what happened (the stand, the batter, the wickets, how it ended, all from the scorecard) and how far
the chance moved. A batter is only named when the scorecard settles who was in (partnerships.py's certain stands).

`share` is one number for the tug of war: the chance of winning, with a draw counted as half a win in cricket over
several days, so 50 is always even.
"""

from __future__ import annotations

import pandas as pd

from .stats import ordinal, poss
from .winprob import THE_END

MOST = {"t20": 7, "one": 7, "multi": 8}
TURN = {"t20": 8.0, "one": 8.0, "multi": 7.0}            # a turn counts from this many points
BIG_STAND = {"t20": 40, "one": 60, "multi": 80}
BIG_SCORE = {"t20": 40, "one": 60, "multi": 75}
CHEAP = {"t20": 12, "one": 18, "multi": 20}              # runs a wicket: under it the wickets came in a rush
MANY = {"t20": 90, "one": 160, "multi": 220}             # runs in one chapter: a side piling them up
HAUL = {"t20": 3, "one": 4, "multi": 5}
NUMBER = {1: "a", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def share(points: pd.DataFrame, multi: bool) -> list[float | None]:
    """The tug-of-war number at every point of winprob.line_points (a draw, or a tie, counts half over several days)."""
    if not multi:
        return [None if pd.isna(w) else round(float(w), 6) for w in points.W]          # (level is level on any computer)
    half = points.D.fillna(0) + points["T"].fillna(0)
    return [None if pd.isna(w) else round(float(w) + float(d) / 2, 6) for w, d in zip(points.W, half)]


def _turns(v: list[float], idx: list[int], least: float) -> list[int]:
    """Where the line turns by `least` or more between these points: the points it turned at, in order."""
    out, way, ext, lo, hi = [], 0, idx[0], idx[0], idx[0]
    for i in idx[1:]:
        if way == 0:
            lo, hi = (i if v[i] < v[lo] else lo), (i if v[i] > v[hi] else hi)
            if v[i] - v[lo] >= least:
                way, ext = 1, i
                if lo != idx[0]:
                    out.append(lo)
            elif v[hi] - v[i] >= least:
                way, ext = -1, i
                if hi != idx[0]:
                    out.append(hi)
        elif (v[i] - v[ext]) * way >= 0:
            ext = i
        elif (v[ext] - v[i]) * way >= least:
            out.append(ext)
            way, ext = -way, i
    return [i for i in out if i != idx[-1]]


def cuts(v: list[float], starts: list[int], over: set[int], kind: str) -> list[int]:
    """The points where chapters begin and end (first and last included): the start of every innings, and each turn in
    between. `over`: points where an innings has just ended (all out), which are the same moment as the next start."""
    n = len(v)
    least = TURN[kind]
    while True:
        out = {0, n - 1} | set(starts)
        for a, b in zip(starts, starts[1:] + [n - 1]):
            idx = [i for i in range(a, b + 1) if i not in over or i == b]
            if len(idx) > 2:
                out |= set(_turns(v, idx, least))
        if len(out) - 1 <= max(MOST[kind], len(starts)) or least > 60:
            return sorted(out)
        least += 1.0


def _surnames(names) -> dict[str, str]:
    """How each player is said in a title: the surname, with the initials when two in the match share it."""
    last: dict = {}
    for p in names:
        last.setdefault(p.split(" ", 1)[-1], set()).add(p)
    return {p: (s if len(ps) == 1 else p) for s, ps in last.items() for p in ps}


def chapters(points: pd.DataFrame, line: pd.DataFrame, innings: pd.DataFrame, stands: pd.DataFrame, batting: pd.DataFrame,
             bowling: pd.DataFrame, row, kind: str, swing_at: str = "", usual: float | None = None) -> list[dict]:
    """The chapters of one match. `points`: winprob.line_points (the last one the result); `line`: the line it came from;
    `swing_at`: the label of the point after the biggest single swing (its chapter is marked), or winprob.THE_END. `usual`: the usual first-innings
    total there (a whole innings in one chapter is a pile of runs only well over it: "West Indies pile them up", for 140/8 in a T20, 31 December)."""
    multi = kind == "multi"
    v = share(points, multi)
    if len(v) < 2 or any(x is None for x in v):
        return []
    n_line = len(line)
    no, wk, sc = line.innings_no.tolist(), line.wickets.tolist(), line.score.tolist()
    starts = [i for i in range(n_line) if wk[i] == 0]
    team1, team2 = line.attrs["team1"], line.attrs["team2"]
    inn = {int(r.innings_no): r for r in innings.itertuples()}
    over = {i for i in range(n_line) if wk[i] and no[i] in inn and inn[no[i]].all_out and wk[i] == int(inn[no[i]].wickets)}
    decided = len(points) > n_line      # (the last point is the result)
    edges = cuts(v, starts, over, kind)
    say = _surnames(set(batting.player) | set(bowling.player))
    best_of = {int(k): max(g.itertuples(), key=lambda r: (r.wickets, -r.runs)) for k, g in bowling.groupby("innings_no")}
    top_of = {int(k): max(g.itertuples(), key=lambda r: (r.runs, -r.balls)) for k, g in batting.groupby("innings_no")}
    runs_of = {(int(r.innings_no), r.player): (int(r.runs), bool(r.out)) for r in batting.itertuples()}
    by_no = {int(k): g.sort_values("wicket", kind="stable") for k, g in stands.groupby("innings_no")}
    used: set = set()

    def first_new(*options: str) -> str:
        """The first wording not used yet in this match for the same side (so three strikes in a Test don't read the same)."""
        full = [o.replace("{t}", gained).replace("{x}", X) for o in options]
        got = next((k_ for k_, f in enumerate(full) if f not in used), None)
        if got is None:                                  # (every wording used: where it began says which chapter it is)
            return f"{{t}} from {sa}/{wa}" if wa or sa else options[-1]
        used.add(full[got])
        return options[got]

    out = []
    for a, b in zip(edges, edges[1:]):
        k = no[a]
        i = inn.get(k)
        if i is None:
            continue
        X = i.team
        last = decided and b == len(points) - 1
        ends = b >= n_line or no[b] != k                 # this innings ends in this chapter
        sa, wa = int(sc[a]), int(wk[a])
        sb, wb = (int(i.runs), int(i.wickets)) if ends else (int(sc[b]), int(wk[b]))
        runs, lost = sb - sa, wb - wa
        done = f"{sb:,} all out" if ends and i.all_out else f"{sb:,}/{wb}" + (" declared" if ends and i.declared else "")
        g = by_no.get(k)
        here = [] if g is None else [s for s in g.itertuples() if s.wicket > wa and (s.wicket <= wb or (ends and s.unbroken))]
        big = max(here, key=lambda s: s.runs) if here else None
        change = v[b] - v[a]
        side = 1 if change > 0.5 else 2 if change < -0.5 else 0
        gained = X if side == 0 else (team1 if side == 1 else team2)
        up = gained == X
        whole = wa == 0 and sa == 0 and ends             # the whole innings in one chapter

        def pair(s) -> str:
            return f"{say.get(s.batter1, s.batter1)} & {say.get(s.batter2, s.batter2)}" if s.known else ""

        def of_wicket(s) -> str:
            return f"{int(s.runs)}{'*' if s.unbroken else ''} for the {ordinal(int(s.wicket))} wicket"

        def out_at(w: int) -> str:
            """The batter out at this wicket, when the stands on both sides of it are certain."""
            if g is None:
                return ""
            two = {int(s.wicket): {s.batter1, s.batter2} for s in g.itertuples() if s.known}
            left = two.get(w, set()) - two.get(w + 1, set()) if w in two and w + 1 in two else set()
            return next(iter(left)) if len(left) == 1 else ""

        for_ = "" if lost == 0 else f" for {'a wicket' if lost == 1 else f'{NUMBER[lost]} wickets'}"
        # one batter in most of it: in stands that made two thirds of the runs
        star = ""
        if len(here) >= 2 and runs > 0:
            made: dict = {}
            for s in here:
                if s.known:
                    for p in (s.batter1, s.batter2):
                        made[p] = made.get(p, 0) + int(s.runs)
            p = max(made, key=lambda q: (made[q], runs_of.get((k, q), (0,))[0])) if made else ""
            if p and made[p] >= 0.66 * runs and runs_of.get((k, p), (0,))[0] >= BIG_SCORE[kind]:
                star = p
        if last and row.result_type == "tie":
            title = first_new("Tied!")
            words = f"then {row.tiebreak_winner} win the super over" if row.tiebreak_winner else f"both sides finish on {sb}"
        elif last and row.result_type == "draw":
            title, words = first_new("The draw"), f"{X} {done}: time runs out"
        elif last and row.winner:
            by = str(row.result).split(" won ", 1)[-1] if " won " in str(row.result) else ""
            by = f"won {by}" if by else "won"
            if row.winner == X:
                if big is not None and big.known and big.runs >= BIG_STAND[kind] and big.runs >= 0.6 * max(runs, 1):
                    title, words = first_new(pair(big)), f"{of_wicket(big)}, and {X} {by}"
                else:
                    easy = pd.notna(row.margin_wickets) and row.margin_wickets >= 7
                    title = first_new("{t} cruise home" if easy else "{t} get home" if change >= 25 or change <= -25 else "{t} finish it off")
                    words = (f"{runs:,} more{for_}: {by}" if wa or sa else f"{done}: {by}")
            elif lost >= 3 and runs <= CHEAP[kind] * lost:
                title, words = first_new("{t} run through them"), f"{NUMBER[lost]} wickets for {runs:,}: {by}"
            else:
                title, words = first_new("{t} finish it off", "{t} close it out"), f"{X} {done}: {by}"
        elif up:
            if big is not None and big.runs >= BIG_STAND[kind] and big.runs >= 0.6 * max(runs, 1):
                title = first_new(pair(big)) if big.known else first_new("The big stand", f"The {ordinal(int(big.wicket))}-wicket stand")
                words = f"{of_wicket(big)}: {done}"
            elif star:
                r_, o_ = runs_of[(k, star)]
                tops = sorted((s for s in here if s.known and star in (s.batter1, s.batter2)), key=lambda s: -s.runs)[:2]
                title = first_new(f"{say[star]} takes over", f"{say[star]} carries on")
                words = f"{r_}{'' if o_ else '*'}, in stands of {int(tops[0].runs)} and {int(tops[1].runs)}: {done}" if len(tops) > 1 else f"{r_}{'' if o_ else '*'}: {done}"
            elif whole:
                top = top_of.get(k)
                title = first_new("{t} pile them up" if runs >= (1.15 * usual if usual else 2 * MANY[kind]) else "{t} bat well" if not usual or runs >= usual else "{t} bat first", "{t} bat well again", "{t} add more")
                words = done + (f": {poss(say[top.player])} {int(top.runs)}{'' if top.out else '*'} the best" if top is not None and top.runs >= BIG_SCORE[kind] else "")
            elif wa == 0 and sa == 0:
                title, words = first_new("{t} start well", "{t} on top", "{t} start well again"), done
            elif runs >= MANY[kind]:
                title, words = first_new("{t} pile them up", "{t} pile on more", "{t} keep piling on"), f"{runs:,} more{for_}: {done}"
            elif out and out[-1]["gain"] and out[-1]["gain"] != X and out[-1]["no"] == k:
                title = first_new("{t} hit back", "{t} rebuild", "{t} fight on", "{t} come again")
                words = f"{runs:,} more{for_}: {done}"
            elif ends:
                title, words = first_new("{t} finish well", "{t} add more"), f"{runs:,} more{for_}: {done}"
            else:
                title, words = first_new("{t} build", "{t} press on", "{t} keep going"), f"{runs:,} more{for_}: {done}"
        else:
            gone = out_at(wb) if lost == 1 else ""
            r_ = runs_of.get((k, gone), (0, True))[0] if gone else 0
            if lost >= 2 and runs <= CHEAP[kind] * lost:
                early = wa == 0 and sa == 0
                title = (first_new("{t} strike early", "{t} strike early again") if early and lost <= 4 else
                         first_new(f"{NUMBER[lost].capitalize()} quick wickets", "{t} strike again", "{t} run through them") if lost <= 3 else
                         first_new("{x} collapse", "{x} collapse again", "{x} fall apart"))
                words = f"{X} {done}" if early else f"{NUMBER[lost]} wickets for {runs:,}: {done}"
            elif lost == 1 and r_ >= BIG_SCORE[kind]:
                title, words = first_new(f"{say[gone]} falls", f"{say[gone]} goes"), f"out for {r_}: {done}"
            elif whole:
                b_ = best_of.get(k)
                haul = b_ is not None and b_.wickets >= HAUL[kind]
                title = first_new(f"{poss(say[b_.player])} {int(b_.wickets)} for {int(b_.runs)}") if haul else \
                    first_new("{t} bowl them out" if i.all_out else "{t} hold them", "{t} bowl well", "{t} bowl well again")
                words = f"{X} {done}"
            elif ends and lost <= 2:
                title = first_new("A flat finish", "A quiet end", "{t} hold them")
                words = (f"only {runs:,} more: {done}" if runs else f"not a run more: {done}") if wa or sa else done
            elif lost == 1:
                title = first_new("{t} strike", "{t} strike again", "Another for {t}", "One more for {t}")
                words = f"a wicket after {runs} run{'' if runs == 1 else 's'}: {done}" if runs else f"a wicket at once: {done}"
            elif wa == 0 and sa == 0:
                title, words = first_new("{t} on top", "{t} keep them quiet", "{t} bowl well"), f"{X} {done}"
            else:
                title = first_new("{t} hit back" if out and out[-1]["gain"] == X else "{t} take charge", "{t} chip away", "{t} keep at it", "{t} turn it round")
                words = f"{runs:,} more{for_}: {done}"
        out.append(dict(a=a, b=b, no=k, side=side, gain=gained if side else "", title=title, team=gained, batting=X, words=words,
                        before=round(v[a], 6), after=round(v[b], 6), swing=False))
    at = len(points) - 1 if swing_at == THE_END else next((q for q, lab in enumerate(points.label.tolist()) if lab == swing_at), None) if swing_at else None
    for c in out:
        c["swing"] = at is not None and c["a"] < at <= c["b"]
    return out

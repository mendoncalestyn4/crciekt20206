"""Team against team, the picked charts in words (the owner's picks of 23 December, design/chart-ideas/README.md): bat or bowl, format by format
(38C), bat against bat and ball against ball (39D), the two honours boards (39E), the best and the worst (40D) and bat and ball added up
(40E). The sums are ccstats/versuslook.py's."""

from __future__ import annotations

import numpy as np

from ccstats import versuslook as VL
from ccstats import whatfor as WF
from ccstats.stats import better_way, counted, on_usual, poss, signed_num

from . import styleguide as SG
from .teamlook import kind_in, star_words

BAT, BALL = 7, 5       # duels with the bat, and with the ball
FACTS = (("avg_set", "Average score batting first"), ("lowest_defended", "Lowest total defended"), ("highest_lost", "Highest total lost with"),
         ("highest_chased", "Highest total chased down"), ("lowest_missed", "Lowest total not chased"))


# --------------------------------------------------------------------------- 38C · bat or bowl? format by format
def toss(career, team: str, groups: list, where: str) -> dict:
    """`groups`: (competition, the side's matches here, every match there to say how often anybody wins each way)."""
    rows = VL.both_ways(career, groups, team)
    if not rows:
        return dict(rows=[])
    ids = {g[0]: g[1] for g in groups}
    p = lambda v: "–" if not np.isfinite(v) else f"{v:.0f}%"   # noqa: E731
    say, best = [], []
    many = len(rows) > 1
    for r in rows:
        r["kind"] = kind_in(career, r["section"])
        a, b = r["first"], r["second"]
        sec = lambda words, r=r: f"In {r['section']} {words}" if many else words[0].upper() + words[1:]   # noqa: E731
        second = "batting second" if r["multi"] else "chasing"
        if r["call"] == "few":
            say.append(sec("there are too few games to say."))
        elif not r["call"]:
            say.append(sec(f"it makes no real difference ({p(a['pct'])} batting first, {p(b['pct'])} {second})."))
        else:
            up, down = (a, b) if r["call"] == "first" else (b, a)
            say.append(sec(f"{'bat first' if r['call'] == 'first' else 'bowl first'}: {p(up['pct'])} against {p(down['pct'])}."))
        best.append((f"{r['section']}: " if many else "") + better_way([("batting first", a["won"], a["decided"]), (second, b["won"], b["decided"])]))
        # the totals that decided them, a one-innings game's only
        f = SG.bat_first(career, team, ids[r["section"]]) if not r["multi"] else {}
        r["facts"] = [dict(label=label, **(dict(score=f[k]) if k == "avg_set" else f[k])) for k, label in FACTS if f.get(k) is not None]
    return SG.clean(dict(rows=rows, tell=" ".join(say), **SG.lines(
        f"How often {team} win batting first (left) and batting second (right) {where}{', a row for each format' if many else ''}. The arrow points to the better choice; the small mark on each bar is how often every side there wins that way.",
        "; ".join(best), "What to do with the toss. A difference that luck alone would often make isn't called one.", best_label="Better at")))


# --------------------------------------------------------------------------- 39 · bat against bat, ball against ball
def _bat(p, one: bool, star) -> dict:
    avg = "–" if not np.isfinite(p.average) else f"{p.average:.1f}" if one else on_usual(p.avg_fair)
    rate = "–" if not np.isfinite(p.rate) else f"{p.rate:.0f}" if one else on_usual(p.rate_fair)
    return dict(player=p.player, value=int(p.runs), avg=avg, rate=rate, _avg=float(p.average if one else p.avg_fair), _rate=float(p.rate if one else p.rate_fair),
                _least=float(p.least if one else p.least_fair),
                sub=f"{counted(int(p.big), *star) if p.big else 'no ' + star[1]}, strike rate {p.rate:.0f}{'' if p.outs else ', never out'}" if np.isfinite(p.rate) else f"{counted(int(p.innings), 'innings', 'innings')}")


def _ball(p, one: bool, fast: bool) -> dict:
    how = p.economy if fast else p.every
    avg = "–" if not np.isfinite(p.average) else f"{p.average:.1f}" if one else on_usual(p.avg_fair)
    rate = "–" if not np.isfinite(how) else (f"{how:.2f}" if fast else f"{how:.0f}") if one else on_usual(p.every_fair)
    every = f"a wicket every {counted(p.every, 'ball')}" if np.isfinite(p.every) else "no wicket yet"
    return dict(player=p.player, value=int(p.wickets), avg=avg, rate=rate, _avg=-float(p.average) if one else float(p.avg_fair), _rate=-float(how) if one else float(p.every_fair),
                sub=every + (f", economy {p.economy:.2f}" if fast and np.isfinite(p.economy) else ""))


def _pairs(xs: list, ys: list, n: int) -> tuple[list, list[int]]:
    """The two sides' players opposite each other, each number marked for the better of the two (level when they read the same). A batter
    who was never out has no average to print, but it's at least their runs: they win when that beats the other's, and otherwise nobody does (115 runs without being out lost to an average of 25.2)."""
    out, score = [], [0, 0]
    for i in range(min(n, max(len(xs), len(ys)))):
        pair = [dict(q[i]) if i < len(q) else None for q in (xs, ys)]
        for k in ("avg", "rate"):
            v = [p[f"_{k}"] if p else np.nan for p in pair]
            up = [False, False]
            if pair[0] and pair[1] and pair[0][k] != pair[1][k] and np.isfinite(v).any():
                at = int(np.nanargmax(v))
                if k == "avg" and np.isfinite(least := pair[1 - at].get("_least", np.nan)):
                    up[1 - at] = least > v[at]
                else:
                    up[at] = True
            for p, w in zip(pair, up):
                if p:
                    p[f"{k}_won"] = w
            if k == "avg":
                score = [score[0] + up[0], score[1] + up[1]]
        out.append([{k: v for k, v in p.items() if not k.startswith("_")} if p else None for p in pair])
    return out, score


def duels(career, a: str, b: str, sides: dict, sections: list[str], where: str) -> dict:
    """The seven with the most runs and the five with the most wickets of each side, one against one (39D), and on two honours boards (39E).
    `sides`: {team: [(batting table, bowling table, Baseline) for each competition]}. Batters by runs, bowlers by wickets, all-rounders in
    both (whatfor)."""
    kinds = {bs.kind for x in sides.values() for _, _, bs in x}
    one, fast = len(sections) == 1, "multi" not in kinds
    star = star_words(kinds)[:2]
    can = {k: WF.who(career, sections, k) for k in ("bat", "bowl")}
    bats, balls = {}, {}
    for t in (a, b):
        d = VL.batters([(bt, bs) for bt, _, bs in sides[t]])
        bats[t] = [_bat(p, one, star) for p in d[d.player.isin(can["bat"]) & (d.runs > 0)].head(BAT).itertuples()]
        d = VL.bowlers([(bw, bs) for _, bw, bs in sides[t]])
        balls[t] = [_ball(p, one, fast) for p in d[d.player.isin(can["bowl"]) & (d.wickets > 0)].head(BALL).itertuples()]
    bat, s1 = _pairs(bats[a], bats[b], BAT)
    ball, s2 = _pairs(balls[a], balls[b], BALL)
    if not bat and not ball:
        return dict(bat=[], ball=[])
    say = lambda s, what: (f"With the {what} it's {max(s)}–{min(s)} to {a if s[0] > s[1] else b}" if s[0] != s[1] else f"with the {what} it's {s[0]} each")   # noqa: E731
    bits = [say(s, w) for s, w, x in ((s1, "bat", bat), (s2, "ball", ball)) if x]
    tell = bits[0][0].upper() + bits[0][1:] + (f", and {bits[1][0].lower()}{bits[1][1:]}" if len(bits) > 1 else "") + "."
    won, n = [s1[0] + s2[0], s1[1] + s2[1]], sum(s1) + sum(s2)
    against = "" if one else " Several formats: how much better or worse than the usual in each, added up."
    first = lambda q: max((p for pair in q for p in pair if p), key=lambda p: p["value"], default=None)   # noqa: E731
    r, w = first(bat), first(ball)
    most = " and ".join(x for x in (f"{r['player']}, {counted(r['value'], 'run')}" if r else "", f"{w['player']}, {counted(w['value'], 'wicket')}" if w else "") if x)
    return dict(bat=bat, ball=ball, score_bat=s1, score_ball=s2, one=one, fast=fast, heads=dict(bat=["strike rate", "average", "runs"], ball=["economy" if fast and one else "balls a wicket" if one else "how often", "average", "wickets"]),
                duel=dict(SG.lines(f"The seven with the most runs and the five with the most wickets of each side {where}, one against one. The bar is the runs or the wickets, the box beside it the average, lit for the better of the two.{against}",
                                   (f"level, {won[0]} duels each" if won[0] == won[1] else f"{a if won[0] > won[1] else b}, " + (f"{max(won)} of the {n} duels" if n > 1 else "in the only duel")) if n else "nobody yet",
                                   "Which side has the better players, name against name.", best_label="Ahead"), tell=tell),
                boards=dict(SG.lines(f"A scoreboard for each side {where}: the six with the most runs, then the five with the most wickets. Beside each name the average and how fast; gold is the better of the two on the same row.{against}",
                                     most, "Who each side leans on, and how they compare line by line.", best_label="Most")))


# --------------------------------------------------------------------------- 40 · what every player added
def added(career, a: str, b: str, groups: dict, sections: list[str], where: str) -> dict:
    """What each player of the two sides added (40D: the best and the worst of each, bat and ball; 40E: both added up). `groups`: {team:
    [(every match of the competition here, the side's own to count)]}."""
    d = {t: VL.added(career, groups[t], t) for t in (a, b)}
    can = {k: WF.who(career, sections, k) for k in ("bat", "bowl")}
    out: dict = dict(panels=[], together=[])
    total = {}
    for k, who, did, name in (("bat", "bat", "batted", "With the bat"), ("ball", "bowl", "bowled", "With the ball")):
        for t in (a, b):
            x = d[t]
            total[k, t] = float(x[k].sum())
            x = x[x[did] & x.player.isin(can[who])].sort_values([k, "player"], ascending=[False, True], kind="stable")
            out["panels"].append(dict(team=t, kind=k, name=name, total=total[k, t], rows=[dict(player=p, value=float(v)) for p, v in zip(x.player, x[k])]))
    # (the sum is the one of the two figures beside it as they're read: "−22, −567, −590" until 31 December)
    every = [dict(player=r.player, team=t, bat=float(r.bat) if r.batted else None, ball=float(r.ball) if r.bowled else None,
                  both=float(round(r.bat) + round(r.ball)) if r.batted and r.bowled else float(r.both)) for t in (a, b) for r in d[t].itertuples()]
    every.sort(key=lambda r: (-r["both"], -((r["bat"] or 0) + (r["ball"] or 0)), r["player"]))
    out["together"] = every
    if not every:
        return out
    top = lambda k: max((dict(r, team=p["team"]) for p in out["panels"] if p["kind"] == k for r in p["rows"]), key=lambda r: r["value"], default=None)   # noqa: E731
    x, y = top("bat"), top("ball")
    gap = {k: round(total[k, a]) - round(total[k, b]) for k in ("bat", "ball")}
    ahead = {k: a if v > 0 else b for k, v in gap.items()}
    lead = lambda k: f"{ahead[k]} are {counted(abs(gap[k]), 'run')} better all told"   # noqa: E731
    if gap["bat"] and gap["ball"] and ahead["bat"] == ahead["ball"]:
        tell = f"With the bat {lead('bat')}, and with the ball {abs(gap['ball']):,}."
    else:
        tell = f"With the bat {lead('bat') if gap['bat'] else 'the two are level'}, and with the ball {lead('ball') if gap['ball'] else 'they are level'}."
    usual = "the usual batter in the same place in the order (so a number eleven isn't marked down for being one)"
    fair = "" if len(sections) == 1 else ", each format against its own"
    n = min(10, len(every))
    of = sum(r["team"] == a for r in every[:n])
    out["best"] = dict(SG.lines(f"What each player gave {where}: runs with the bat above {usual}, and runs saved with the ball against the usual bowler{fair}. The best and the worst of each side, and what the whole side comes to.",
                                " and ".join(f"{q['player']}, {_gave(q['value'])} with the {w}" for q, w in ((x, "bat"), (y, "ball")) if q), "Who is pulling their weight, and who has cost them.", best_label="Gave most"),
                       tell=tell)
    out["sum"] = dict(SG.lines(f"One list for both sides {where}: what each player added with the bat and saved with the ball, against {usual} and the usual bowler, put together.",
                               f"{every[0]['player']}, {_gave(every[0]['both'])}", "Who is worth most to either side, bat and ball counted the same.", best_label="Worth most"),
                      tell=(f"The first {n} are {of} of {poss(a)} and {n - of} of {poss(b)}." if n >= 4 and of * 2 != n else f"The first {n} are half and half." if n >= 4 else ""))
    return out


def _gave(v: float) -> str:
    return f"{signed_num(v)} {'run' if abs(round(v)) == 1 else 'runs'}"

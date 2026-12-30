"""A bowling plan for the next innings (round 9, B9; the owner's pick of 23 December): who takes the new ball, who comes on
first change, how many overs each, over by over in one-day and T20 cricket, and about how many runs it should cost, so it can
be copied straight into the game.

The five: the best five bowlers of the side as it is now, by what to expect of each here (ccstats/worth.py). Who starts: the
two who usually take the new ball (whether a bowler is better with it or later is no more than luck in this game: tested
on the owner's save), then the two who usually come on next. Overs: nobody over the limit, nobody twice running, and the
new-ball pair kept back for the end. What it costs: each bowler's economy and strike rate to expect, for their overs."""

from __future__ import annotations

import numpy as np

from . import jobs as J
from . import worth as W
from .competitions import HUNDRED
from .stats import begun_in

# over by over for five bowlers A (new ball) to E, nobody twice running, everybody's full spell: 20 overs, 50 overs, and a
# Hundred's twenty sets of five balls
T20_ORDER = "ABABCDCEDECEDECDABAB"
ONE_ORDER = "ABABABABAB" + "CDCDCDCDCD" + "ECEDECEDEC" + "EDECEDECED" + "ABABABABAB"
LOOK = 15            # matches that say who usually takes the new ball
SPELL = (21.4, 18.9, 15.1, 15.4, 10.5)      # overs an innings by the order they came on, in Tests (the owner's save)


def _usual_slot(career, section: str, team: str, players: list[str]) -> dict:
    """{player: (share of their spells with the new ball, share first or second change)} in the side's last LOOK matches,
    a little of everything added while they have few."""
    from .records import by_played
    m = career.matches[(career.matches.section == section) & ((career.matches.home == team) | (career.matches.away == team))]
    ids = by_played(career, m.sort_values(["date", "match_id"])).match_id.tail(LOOK)
    w = J.bowling(career, ids)
    w = w[w.team == team]
    out = {}
    for p in players:
        x = w[w.player == p]
        n = len(x)
        out[p] = ((float((x.came_on <= 2).sum()) + 0.4) / (n + 2), (float(x.came_on.between(3, 4).sum()) + 0.8) / (n + 2))
    return out


def plan(career, section: str, team: str, players: list[str] | None = None) -> dict:
    """{none, kind, bowlers: [{player, job ("New ball"/"First change"/"Then"), overs, balls, runs, wickets, economy,
    average, new}], order: [names, over by over], unit ("over"/"five balls"), runs, wickets, usual (runs a usual attack gives
    away), others: [bowlers not needed], short}. `players`: the side to pick from (its last eleven and the players of its
    last series, when left out)."""
    from .matchplan import current_side
    m = career.matches[career.matches.section == section]
    bk = W.book(career, section)
    kind = bk["u"]["kind"]
    if players is None:
        cur = current_side(career, set(m.match_id), team)
        players = [r.player for r in cur.itertuples()] if len(cur) else []
    rows = bk["rows"]
    can = [p for p in players if p in rows and rows[p].bowls]
    out = dict(none="", kind=kind, bowlers=[], order=[], unit="over", runs=0.0, wickets=0.0, usual=0.0, others=[], short=0)
    if not can:
        out["none"] = f"{team} have no regular bowler in the side as it is now."
        return out
    can.sort(key=lambda p: (-rows[p].bowl_all, p))
    five, spare = can[:5], can[5:]
    slots = _usual_slot(career, section, team, five)
    new_ball = sorted(five, key=lambda p: (-slots[p][0], -rows[p].bowl_all, p))[:2]
    rest = [p for p in five if p not in new_ball]
    change = sorted(rest, key=lambda p: (-slots[p][1], -rows[p].bowl_all, p))[:2]
    line = new_ball + change + [p for p in rest if p not in change]
    jobs = ["New ball", "New ball", "First change", "First change", "Then"]
    hundred = bool(len(m)) and m.format.iloc[0] == HUNDRED
    if kind == "multi":
        i = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id)) & (begun_in(career).balls > 0)]
        length = float(i[i.all_out.astype(bool)].balls.mean() / 6) if i.all_out.any() else 90.0
        share = np.array(SPELL[:len(line)])
        balls = [int(round(x)) * 6 for x in share / share.sum() * length]
    else:
        order = ONE_ORDER if kind == "one" else T20_ORDER
        per = 5 if hundred else 6
        out["unit"] = "five balls" if hundred else "over"
        names = dict(zip("ABCDE", line))
        out["short"] = 5 - len(line)
        out["order"] = [names.get(c, "") for c in order]
        balls = [order.count(c) * per for c in "ABCDE"[:len(line)]]
    for p, job, b in zip(line, jobs, balls):
        r = rows[p]
        out["bowlers"].append(dict(player=p, job=job, balls=b, overs=b / 6, runs=float(r.bowl_rpb * b), wickets=float(r.wpb * b),
                                   economy=float(r.bowl_rpb * 6), average=float(r.bowl_avg), new=bool(r.new), spells=int(r.spells)))
    out["wickets"] = sum(x["wickets"] for x in out["bowlers"])
    if out["wickets"] > 10:           # (an innings has ten wickets: an attack this good has them all out sooner; "249 for 11", 24 December)
        sooner = 10 / out["wickets"]
        for x in out["bowlers"]:
            x["runs"], x["wickets"] = x["runs"] * sooner, x["wickets"] * sooner
            if kind == "multi":
                x["balls"] = max(1, int(round(x["overs"] * sooner))) * 6
                x["overs"] = x["balls"] / 6
        out["wickets"] = 10.0
    out["runs"] = sum(x["runs"] for x in out["bowlers"])
    done = sum(x["balls"] for x in out["bowlers"])
    out["balls"] = done
    out["usual"], out["usual_wickets"] = float(bk["u"]["bowl"]["rpb"] * done), float(bk["u"]["bowl"]["wpb"] * done)
    out["others"] = [dict(player=p, economy=float(rows[p].bowl_rpb * 6), average=float(rows[p].bowl_avg)) for p in spare]
    return out

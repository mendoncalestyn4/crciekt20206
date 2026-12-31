"""Compare players, the picked charts in words (the owner's picks of 23 December): the fight card (31A), the start, the peak and now (32F)
and whose is it? (32H). The sums are ccstats/comparelook.py's and the shared stat definitions (ccstats/leaders.py)."""

from __future__ import annotations

import numpy as np

from ccstats import comparelook as CL
from ccstats import deep as D
from ccstats import leaders as L
from ccstats.stats import as_read, counted, on_usual, plain, signed_num, signed_pct

from . import styleguide as SG

COUNTED = 10           # fewer than this of something counted (hundreds, ducks) and the round is never "the clearest" or "the closest"
ROUNDS = {"start": ("The start", "first {n} innings"), "peak": ("The peak", "best {n} in a row"), "now": ("Now", "last {n} innings")}


def text(v, dec: int, unit: str = "") -> str:
    return plain(v, 0 if dec == 1 and v is not None and abs(v) >= 1000 else dec) + ("" if v is None or not np.isfinite(float(v)) else unit)      # (5,549, not 5,549.4)


def fight(career, scope, stats, rows, chosen: list[str], one: bool, disc: str, where: str) -> dict:
    """A round for each measure. Several competitions: a rate is each one's against its own usual, added up (deep.fair_index). Runs added (or saved) are counted an innings, so that a
    long career doesn't win the round by itself, with the whole of them small beside it."""
    out, score = [], {p: 0 for p in chosen}
    for st in stats:
        raw = {p: rows.loc[p, st.column] for p in chosen}
        fair, label, usual, low, dec = None, st.label, "", st.better == "low", st.decimals
        if st.signed:
            each = L.an_innings(career, scope, disc)
            vals = {p: float(each.get(p, np.nan)) for p in chosen}
            shown, low, dec = {p: signed_num(v, 1) if one else "–" if not np.isfinite(v) else signed_pct(v) for p, v in vals.items()}, False, 1 if one else 0          # (a share of a usual innings, not so many times one)
            small = {p: f"{signed_num(v)} in all" if np.isfinite(v) else "" for p, v in raw.items()}
            label = f"{label} an innings"
            usual = (f"against the usual {'batter in their place' if disc == 'Batting' else 'bowler'}" if one else "% of a usual innings in each")
        else:
            if not one and st.reference is not None:
                fair, _ = D.fair_index(career, scope, disc, st.id, "section")
            if fair is not None:
                vals = {p: float(fair.get(p, np.nan)) for p in chosen}
                shown, low, dec, usual = {p: "–" if not np.isfinite(v) else on_usual(v) for p, v in vals.items()}, False, 0, "against the usual in each"
            else:
                vals = {p: float(v) if v is not None and np.isfinite(float(v)) else np.nan for p, v in raw.items()}
                shown = {p: text(v, dec) for p, v in vals.items()}
                usual = f"usual {text(st.reference, max(dec, 1))}" if one and st.reference is not None and np.isfinite(st.reference) else ""
            small = {p: text(raw[p], st.decimals) if fair is not None else "" for p in chosen}
        have = {p: v for p, v in vals.items() if np.isfinite(v)}
        won = CL.owners({p: as_read(v) for p, v in have.items()} if fair is not None else have, dec, low) if len(have) > 1 else []         # (two that read "2.5×" are level)
        if len(won) == 1:
            score[won[0]] += 1
        # how far apart the two are, as a share of the figure itself (a % against the usual: of what it is a % of; a figure round nought has no such share, and 2 against 1 of something
        # counted isn't clear at all)
        few = st.reference is None and max(have.values(), default=0) < COUNTED
        size = None if st.signed or few else {p: 1 + v / 100 for p, v in have.items()} if fair is not None else have
        gap = abs(size[won[0]] - np.mean([v for p, v in size.items() if p != won[0]])) / max(1e-9, np.mean(np.abs(list(size.values())))) if size and len(won) == 1 else None
        out.append(dict(id=st.id, label=label, values=[shown[p] for p in chosen], small=[small[p] for p in chosen], won=[p in won for p in chosen], usual=usual, what=st.definition, low=low, gap=gap))
    order = sorted(chosen, key=lambda p: -score[p])
    top, two = order[0], order[1] if len(order) > 1 else None
    level = two is not None and score[top] == score[two]
    said = (f"{top} and {two}, {score[top]} rounds each" if level else f"{top}, {counted(score[top], 'round')} to {score[two]}" if two and len(chosen) == 2 else
            f"{top}, {score[top]} of the {counted(len(out), 'round')}")
    ranked = [r for r in out if r["gap"] is not None]
    tell = ""
    if ranked and len(chosen) == 2:
        big, small_ = max(ranked, key=lambda r: r["gap"]), min(ranked, key=lambda r: r["gap"])
        line = lambda r: f"{_low(r['label'])}, {r['values'][0]} to {r['values'][1]}"   # noqa: E731
        tell = f"The clearest round: {line(big)}." + (f" The closest: {line(small_)}." if small_ is not big else "")
    for r in out:
        del r["gap"]
    return dict(rows=out, score=[score[p] for p in chosen], tell=tell, **SG.lines(
        f"A round for each measure in {where}: the winner's number is lit in their colour, and the score of the fight is at the top" + ("." if one else "; an average, a strike rate and the like are each competition's against its own usual."),
        said, "Who is the better player, measure by measure, and how close it is.", best_label="The winner" if not level else "Level"))


def _low(label: str) -> str:
    return label if label[:2].isupper() or label[0].isdigit() else label[0].lower() + label[1:]


def careers(career, secs, ids, chosen: list[str], disc: str, where: str, whole: bool, scope=None) -> dict:
    """{rounds, things}: the start, the peak and now, and whose is it?"""
    side, several = "bat" if disc == "Batting" else "bowl", len(secs) > 1
    each = {p: CL.innings(career, secs, ids, p, side) for p in chosen}
    each = {p: d for p, d in each.items() if len(d)}
    if len(each) < 2:
        return dict(rounds=None, things=None)
    avg = ("batting" if side == "bat" else "bowling") + " average"
    r = CL.rounds(each, side, several)
    up = side == "bat" or several
    out: dict = dict(rounds=None, things=None)
    if r:
        dec, unit = (0, "%") if several else (1, "")
        rows, score = [], {p: 0 for p in each}
        for k, (name, sub) in ROUNDS.items():
            got = r["rounds"][k]
            have = {p: v[0] for p, v in got.items() if v}
            won = CL.owners(have, dec, not up) if len(have) > 1 and (side == "bowl" or len(have) == len(each)) else []       # (no wicket in it is the worst of it; never out in it may be the best)
            if len(won) == 1:
                score[won[0]] += 1
            when = lambda v: f"since {v[1]}" if k == "now" else str(v[1]) if v[1] == v[2] else f"{v[1]} to {v[2]}"   # noqa: E731
            rows.append(dict(name=name, sub=sub.format(n=r["n"]), values=[None if not got[p] else got[p][0] for p in each], shown=[text(None if not got[p] else got[p][0], dec, unit) for p in each],
                             when=[when(got[p]) if got[p] else "" for p in each], won=[p in won for p in each]))
        order = sorted(each, key=lambda p: -score[p])
        now = rows[2]
        lately = [p for p, w in zip(each, now["won"]) if w]
        tell = ("" if len(lately) != 1 or score[order[0]] == 0 or lately[0] == order[0] else
                f"The last {r['n']} innings belong to {lately[0]}, {' to '.join(sorted(now['shown'], key=lambda x: x != now['shown'][now['won'].index(True)]))}: the gap is closing.")
        top = [p for p in order if score[p] == score[order[0]]]
        out["rounds"] = dict(players=list(each), n=r["n"], rows=rows, score=[score[p] for p in each], up=up, dec=dec, unit=unit, measure=f"{avg}{', % of the usual in each' if several else ''}", tell=tell, **SG.lines(
            f"Three rounds: their first {r['n']} innings here, the best {r['n']} they ever had in a row, and their last {r['n']}, by the {avg}{' against the usual in each competition (100% is the usual)' if several else ''}. The better one takes more of the bar.",
            "one round each" if len(top) == len(each) and score[top[0]] == 1 and len(each) == 3 else f"level, {SG.listed(top)}" if len(top) > 1 else f"{order[0]}, {score[order[0]]} of the 3 rounds",
            "Who started better, who was better at their very best, and who is better now.", best_label="The winner"))
    things = CL.things(each, side, several, r["n"] if r else 0, whole)
    if several and scope is not None:          # (the same sum as the fight card's: 146% stood under its +48%, 31 December)
        fair = D.fair_index(career, scope, disc, "average", "section")[0]
        for x in things:
            if x["id"] == "average" and all(np.isfinite(fair.get(p, np.nan)) for p in each):
                x.update(values={p: 100 + as_read(float(fair[p])) for p in each})
    names = {"total": "Runs" if side == "bat" else "Wickets", "average": "Average" if not several else "Average, against the usual", "strike_rate": "Strike rate", "hundreds": "Hundreds", "doubles": "Doubles", "high": "Highest score",
             "fifties": "Fifties", "economy": "Economy", "balls": "Balls a wicket", "hauls": "Big hauls" if several else "Four-fors" if all(d.kind.eq("t20").all() for d in each.values()) else "Five-fors", "tens": "Ten in a match",
             "best_season": "Best season", "on_top": f"Seasons with more {'runs' if side == 'bat' else 'wickets'}", "lately": f"Average, last {r['n'] if r else ''}", "ducks": "Ducks, fewer"}
    cards = []
    for x in things:
        own = CL.owners(x["values"], x["dec"], x["low"])
        name = names.get(x["id"]) or (f"{x['mark']:,} in a season" if x["id"] == "big_seasons" else f"Innings to {x['mark']:,}")
        cards.append(dict(name=name, values=[on_usual(x["values"][p] - 100) if x["unit"] == "%" else text(x["values"][p], x["dec"], x["unit"]) for p in each], own=[p in own for p in each]))
    have = {p: sum(c["own"][i] and sum(c["own"]) == 1 for c in cards) for i, p in enumerate(each)}
    lead = max(have, key=lambda p: have[p])
    level = sum(v == have[lead] for v in have.values()) > 1
    out["things"] = dict(players=list(each), cards=cards, **SG.lines(
        f"What each of them has more of in {where}, what's level, and both numbers on every card.", f"{have[lead]} each" if level else f"{lead}, {have[lead]} of the {counted(len(cards), 'thing')}",
        "What each one can say they're better at.", best_label="Has the most" if not level else "Level"))
    return out

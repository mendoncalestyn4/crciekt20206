"""How a side's batters get out and where its runs come from, in words (the owner's picks of 30 December, design/chart-ideas/README.md): how to get them out (65A), batter by batter (65B) and a
ring for each part of the order (66K) on the opponent preview, stop these three (66H) and in sixes, fours or running (66I) in its match plan, and the ring man by man (66L) in Insights, A side up
close. The sums are ccstats/oppolook.py's."""

from __future__ import annotations

from ccstats import oppolook as OL
from ccstats.keep import matches_of
from ccstats.stats import counted, plain, poss

from . import styleguide as SG
from .deepbat import the_usual, whole

NAME = {"top": "top order", "middle": "middle order", "tail": "tail"}
PLACES = {"top": "1 to 3", "middle": "4 to 7", "tail": "8 to 11"}
OUT = {"caught": "caught", "bowled": "bowled", "lbw": "lbw", "run out": "run out", "stumped": "stumped"}
MORE = {"caught": ("They hit it in the air more than most", "Protect the boundary and make them go for it."), "bowled": ("They miss the straight one more than most", "Attack the stumps."),
        "lbw": ("They're hit in front more than most", "Bowl full and straight."), "run out": ("They run themselves out more than most", "Dry up the singles."),
        "stumped": ("They come down the pitch more than most", "Toss it up and spin it past them.")}
LESS = {"caught": "They hit it in the air less than most", "bowled": "They miss the straight one less than most", "lbw": "They're hit in front less than most",
        "run out": "They run themselves out less than most", "stumped": "They come down the pitch less than most"}


def parts_in(career, ids) -> list[tuple[str, list]]:
    """[(competition, its matches among these)], the ones with any."""
    here = set(ids)
    secs = list(dict.fromkeys(career.matches.section[career.matches.match_id.isin(here)]))
    out = [(s, [i for i in matches_of(career, s) if i in here]) for s in secs]
    return [(s, x) for s, x in out if x]


def pc(v: float) -> float:
    """A share as it's printed: whole, and one decimal under 1% (one wicket in 257 isn't none)."""
    v *= 100
    return float(plain(v, 1)) if 0 < v < 0.95 else whole(v)


def p_(v: float) -> str:
    return f"{pc(v):g}%"


def _diff(r: dict) -> int:
    return whole(100 * r["share"]) - whole(100 * r["usual"])


# --------------------------------------------------------------------------- 65A
def ways(career, parts, team: str) -> dict | None:
    got = OL.ways(career, parts, team)
    if got is None:
        return None
    rows, secs = got["rows"], [s for s, _ in parts]
    said = lambda r: f"{p_(r['share'])} {OUT.get(r['way'], r['way'])}, where {p_(r['usual'])} is usual"                        # noqa: E731
    far = sorted((r for r in rows if r["way"] in MORE and r["state"] in ("more", "less")), key=lambda r: (r["state"] != "more", -abs(r["share"] - r["usual"])))
    bit = max((r for r in rows if r["way"] in MORE and r["state"] == "bit_more"), key=lambda r: abs(r["share"] - r["usual"]), default=None)
    if far and far[0]["state"] == "more":
        tell = f"{MORE[far[0]['way']][0]}: {said(far[0])}. {MORE[far[0]['way']][1]}"
    elif far:
        tell = f"{LESS[far[0]['way']]}: {said(far[0])}."
    elif bit:
        tell = f"A little more often {OUT[bit['way']]} than most ({said(bit)}), but luck alone could give that."
    else:
        tell = "They get out the way most sides do: no way in stands out."
    top = rows[0]
    return dict(rows=[dict(way=r["way"], n=r["n"], share=pc(r["share"]), usual=pc(r["usual"]), diff=_diff(r), state=r["state"]) for r in rows], n=got["n"], tell=tell, **SG.lines(
        f"The ways {poss(team)} batters get out here, the most first, out of {counted(got['n'], 'wicket')}. The white mark is {the_usual(secs, 'side')}.",
        f"{OUT.get(top['way'], top['way'])}, {top['n']:,} of {got['n']:,} ({p_(top['share'])})", "How to get them out: where they lose more wickets than others is where to aim.", best_label="Most often"))


# --------------------------------------------------------------------------- 65B
def aims(career, parts, team: str) -> dict | None:
    got = OL.aims(career, parts, team)
    if got is None or not any(r["outs"] for r in got["rows"]):
        return None
    rows, m = got["rows"], got["match"]
    times = lambda k: "once" if k == 1 else "twice" if k == 2 else f"{k} times"                                              # noqa: E731
    at = {k: max((r for r in rows if r["aim"] == k), key=lambda r: r["by"], default=None) for k in ("straight", "air")}
    bits = []
    if x := at["straight"]:
        how = SG.listed([f"{w} {times(x['ways'][w])}" for w in ("bowled", "lbw") if x["ways"].get(w)])
        bits.append(f"bowl straight at {x['player']} ({how} in {x['outs']})")
    if x := at["air"]:
        bits.append(f"make {x['player']} hit it in the air (caught {times(x['ways']['caught'])} in {x['outs']})")
    tell = (bits[0][0].upper() + "; ".join(bits)[1:] + ".") if bits else "None of them gets out one way much more often than others do."
    few = sum(not r["aim"] for r in rows)
    if few:
        tell += f" {few} of the {len(rows)} {'has' if few == 1 else 'have'} been out fewer than {OL.FEW} times here: too few to say."
    return dict(rows=[{k: r[k] for k in ("place", "player", "outs", "ways", "last", "aim")} for r in rows], date=f"{m.date:%Y-%m-%d}", id=str(m.match_id), tell=tell, **SG.lines(
        f"Each batter of {poss(team)} last match and every way they've been out here. On the right, where to aim: straight, in the air, or either.",
        (at["straight"] or at["air"] or {"player": ""})["player"], "Where to bowl to each of them. Straight: bowled and lbw more often than the usual batter; in the air: caught more often.", best_label="The clearest of them"))


# --------------------------------------------------------------------------- 66K
def rings(career, parts, team: str) -> dict | None:
    got = OL.parts_of(career, parts, team)
    if got is None:
        return None
    rows, secs = [dict(r, diff=_diff(r)) for r in got["rows"]], [s for s, _ in parts]
    hi, lo = max(rows, key=lambda r: r["diff"]), min(rows, key=lambda r: r["diff"])
    in100 = lambda r: f"{whole(100 * r['share'])} runs in every 100"                                                         # noqa: E731
    if hi["diff"] >= 2:
        tell = f"More comes from the {NAME[hi['part']]} than most sides get there: {in100(hi)}, where {whole(100 * hi['usual'])} is usual."
        if lo["diff"] <= -2:
            tell += f" The {NAME[lo['part']]} makes less than most: {whole(100 * lo['share'])}, usually {whole(100 * lo['usual'])}."
    else:
        tell = "Their runs come from the same places as everybody's."
    first = max(rows, key=lambda r: r["share"])
    return dict(rows=[dict(part=r["part"], name=NAME[r["part"]], places=PLACES[r["part"]], runs=r["runs"], share=pc(r["share"]), usual=pc(r["usual"]), diff=r["diff"], state="same" if abs(r["diff"]) < 2 else "more" if r["diff"] > 0 else "less",
                           who=[dict(player=p, runs=n) for p, n in r["who"]]) for r in rows], runs=got["runs"], tell=tell, **SG.lines(
        f"A ring for each part of {poss(team)} order: how much of the runs off the bat it makes. The thin ring around it is {the_usual(secs, 'side')}, and under it are the ones they have now who made the most there.",
        f"the {NAME[first['part']]}, {p_(first['share'])} ({counted(first['runs'], 'run')})", "If most of it comes from the top order, early wickets hurt them most; if the middle or the tail makes a lot, keep attacking after the top order is gone.", best_label="Most runs from"))


# --------------------------------------------------------------------------- 66L
def ring(career, parts, team: str, where: str) -> dict | None:
    got = OL.slices(career, parts, team)
    if got is None:
        return None
    rows, n = got["rows"], got["runs"]
    groups = [dict(part=k, name=NAME[k], runs=sum(r["runs"] for r in rows if r["part"] == k)) for k, *_ in OL.PARTS]
    two = rows[:2]
    if len(rows) >= 3:
        tell = f"{two[0]['player']} and {two[1]['player']} make {p_(sum(r['runs'] for r in two) / n)} of the runs between them; nobody else makes more than {p_(rows[2]['runs'] / n)}."
    else:
        tell = f"{SG.listed([r['player'] for r in rows])} made all of them."
    return dict(rows=[dict(r, share=pc(r["runs"] / n)) for r in rows], groups=[dict(g, share=pc(g["runs"] / n)) for g in groups if g["runs"]], runs=n, tell=tell, **SG.lines(
        f"A slice for every batter who made a run for {team} in {where}: gold for those who mostly bat in the top order (1 to 3), orange the middle (4 to 7), white the tail.",
        f"{rows[0]['player']}, {counted(rows[0]['runs'], 'run')} ({p_(rows[0]['runs'] / n)})", "Whether the runs are shared out, or go with one or two wickets.", best_label="The biggest slice"))


# --------------------------------------------------------------------------- 66H
def three(career, parts, team: str, me: str) -> dict | None:
    got = OL.three(career, parts, team, me)
    if got is None:
        return None
    top, rest, secs = got["top"], got["rest"], [s for s, _ in parts]
    names = SG.listed([r["player"] for r in top])
    each = got["each"]
    tell = f"Get {names} out" + (f" and the others make {counted(whole(each), 'run')} an innings each." if each is not None else ": the others haven't batted here yet.")
    say = []
    for r in top:
        k, w = r["times"], OUT.get(r["way"], r["way"])
        how = "" if not r["outs"] else (f"{w} every time ({k})" if k == r["outs"] > 1 else w if r["outs"] == 1 else f"{w} {'once' if k == 1 else 'twice' if k == 2 else f'{k} times'} in {r['outs']}")
        say.append(dict(place=r["place"], player=r["player"], n=r["n"], runs=r["runs"], each=whole(r["each"]), usual=whole(r["usual"]), rate=None if r["rate"] is None else whole(r["rate"]), share=pc(r["share"]), way=r["way"], how=how or "not out yet here",
                        by=[dict(player=b, n=n) for b, n in r["by"]]))
    return dict(rows=say, others=[r["player"] for r in rest], each=None if each is None else whole(each), date=f"{got['match'].date:%Y-%m-%d}", id=str(got["match"].match_id), tell=tell, **SG.lines(
        f"The three of {poss(team)} last eleven who make the most runs an innings here: how many, how they get out, and who of yours has got them before. Below, what the others make." + ("" if len(secs) == 1 else " Several formats together: each innings beside its own format's usual."),
        f"{say[0]['player']}, {counted(say[0]['each'], 'run')} an innings", "Whose wickets decide the match: plan for these three first.", best_label="The big one"))


# --------------------------------------------------------------------------- 66I
WORD = {"sixes": "sixes", "fours": "fours", "run": "run", "extras": "extras"}


def made(career, parts, team: str) -> dict | None:
    got = OL.made(career, parts, team)
    if got is None:
        return None
    r, secs = {x["how"]: x for x in got["rows"]}, [s for s, _ in parts]
    b, u = whole(100 * (r["sixes"]["share"] + r["fours"]["share"])), whole(100 * (r["sixes"]["usual"] + r["fours"]["usual"]))
    tell = f"{b}% of their runs come in boundaries, where {u}% is usual" + (": protect the boundary." if b - u >= 3 else ": they run more of theirs, so cut off the ones and twos." if u - b >= 3 else ".")
    if got["who"]:
        x = got["who"][0]
        tell += f" {x['player']} hits the most: " + SG.listed([counted(x[k], w) for k, w in (("sixes", "six"), ("fours", "four")) if x[k]]) + "."
    return dict(rows=[dict(how=x["how"], runs=x["runs"], share=pc(x["share"]), usual=pc(x["usual"])) for x in got["rows"]], runs=got["runs"], who=[dict(q, share=pc(q["share"])) for q in got["who"]], tell=tell, **SG.lines(
        f"How {poss(team)} runs are made: in sixes, in fours, by running and in extras, beside {the_usual(secs, 'side')}. Then who of their last eleven hits the boundaries.",
        got["who"][0]["player"] if got["who"] else "", "Whether to guard the boundary or to stop them running.", best_label="Hits the most"))

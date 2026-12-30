"""Boxes, columns and flags (the owner's picks of 30 December, design/chart-ideas/README.md): what kind of batter (72A) and who has had the luck (76E, 76H) in Analytics; rising, holding and fading
(75E), how safe a score is (77A) and against whom it's enough (77D) in Insights. The sums are the pages' own."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ccstats import arc as ARC
from ccstats import insightlook as IL
from ccstats import insights as I
from ccstats import together as TG
from ccstats.stats import counted, plain, poss, signed_num, signed_pct

from . import styleguide as SG
from .teampage import pct

BOXES = [("Reliable and big", "rarely fail, often go big", "win"), ("Boom or bust", "all or nothing", "gold"), ("Steady, rarely big", "seldom fail, seldom go big", "calm"), ("Struggling", "fail often, rarely go big", "loss")]
FEW = 6               # matches with a winner before a side's luck says anything (fewer: at the end of their list, and never among the luckiest)


# --------------------------------------------------------------------------- 72A · what kind of batter?
def batters(bb: pd.DataFrame, where: str, several: bool, mine) -> dict:
    """`bb`: together.boom_or_bust. Four boxes by the two things it goes by; several formats: each batter beside the middle one of the same competitions."""
    big, own = bb.attrs["big"], set(mine)
    whole = lambda v: f"{v:.0f}%"           # noqa: E731
    out = []
    for name, says, tone in BOXES:
        d = bb[bb.label == name]
        up = name in ("Reliable and big", "Boom or bust")
        by = ("big_" if several else "big_pct") if up else ("low" if several else "low_pct")
        d = d.sort_values([by, "innings", "player"], ascending=[name == "Steady, rarely big", False, True], kind="stable")
        text = (lambda r: signed_num(r.big_)) if several and up else (lambda r: signed_num(r.low)) if several else (lambda r: f"{big}+ in {whole(r.big_pct)}") if up else (lambda r: f"fails {whole(r.low_pct)}")
        out.append(dict(name=name, says=says, tone=tone, n=len(d), by="big scores, v usual" if several and up else "failures, v usual" if several else "",
                        rows=[dict(player=r.player, team=r.team, innings=int(r.innings), low=whole(r.low_pct), big=whole(r.big_pct), text=text(r), mine=r.team in own) for r in d.itertuples()]))
    # the batter everybody wants: the biggest share of big scores, settled by ten usual innings (62% of 8 innings isn't better than 50% of 70)
    best = bb[bb.label == "Reliable and big"]
    if best.empty:
        tell = "Nobody is reliable and makes big scores yet."
    else:
        up = best.big_ if several else best.big_pct - bb.attrs["big_median"]
        a = best.assign(_s=(up * best.innings / (best.innings + 10)).round(9)).sort_values(["_s", "innings", "player"], ascending=[False, False, True], kind="stable").iloc[0]
        fails = f"is out for under 10 in {whole(a.low_pct)}" if round(a.low_pct) else "is never out for under 10"
        tell = (f"{a.player} goes big in {signed_num(a.big_).lstrip('+')} more of every 100 innings than the usual batter, and fails {'in ' + signed_num(-a.low).lstrip('+') + ' fewer' if round(-a.low) > 0 else 'no more often'}"
                if several else f"{a.player} makes {big} or more in {whole(a.big_pct)} of {counted(int(a.innings), 'innings', 'innings')} and {fails}") + ": the batter everybody wants."
    side = next((t for t in mine if (bb.team == t).any()), None)
    if side:
        g = bb[bb.team == side].label.value_counts()
        tell += f" {side}: " + SG.listed([f"{int(g[n])} {n.lower()}" for n, _, _ in BOXES if n in g.index]) + "."
    bar = f"{big} or more" if big else "a big score (each format's own bar)"
    middle = "the middle batter of the same competitions" if several else f"the middle batter, who fails in {bb.attrs['low_median']:.0f}% of innings and makes {big}+ in {bb.attrs['big_median']:.0f}%"
    return dict(boxes=out, several=several, tell=tell, **SG.lines(
        f"Every batter in {where} with 8 innings or more in one of four boxes, by two things: how often they fail (out for under 10) and how often they make {bar}, each against {middle}.",
        "; ".join(f"{b['n']} {b['name'].lower()}" for b in out),
        "Shows how dependable each batter is, not just how good: a boom-or-bust player can win you a game but needs a steady one alongside.", best_label="Who's where"))


# --------------------------------------------------------------------------- 76E, 76H · who has had the luck?
def luck(ew: pd.DataFrame, where: str, several: bool, mine, team: str) -> dict:
    """`ew`: together.expected_wins (the matches each side has won, and how many its runs deserved). More than one win over: lucky; more than one under: unlucky."""
    enough = bool((ew.decided >= FEW).any())
    own = set(mine)
    rows = [dict(team=r.team, won=int(r.won), of=int(r.decided), due=plain(r.expected, 1), text=signed_num(r.luck, 1), v=round(float(r.luck), 1), mine=r.team in own,
                 few=bool(enough and r.decided < FEW and abs(round(float(r.luck), 1)) <= 1 and r.team not in own)) for r in ew.itertuples()]
    far = dict(zip(ew.team, ew.luck))           # (put in order by what it really is, not by the tenth it's shown as: -0.45 is further than -0.35)
    lucky, un = [r for r in rows if r["v"] > 1], sorted((r for r in rows if r["v"] < -1), key=lambda r: (far[r["team"]], r["team"]))
    even = sorted((r for r in rows if abs(r["v"]) <= 1), key=lambda r: r["few"])            # (those with hardly a match last)
    teams = sorted(ew.team)
    who = team if team in teams else next((t for t in mine if t in teams), rows[0]["team"])
    me = next(r for r in rows if r["team"] == who)
    stands = (f"{who} have what they deserve ({me['won']} won, {me['due']} due)." if abs(me["v"]) <= 1 else
              f"{who} have won {me['text'].lstrip('+−')} {'more' if me['v'] > 0 else 'fewer'} than they deserve ({me['won']} won, {me['due']} due).")
    say = ("Luck doesn't last: expect " + " and ".join(x for x in (f"{lucky[0]['team']} to win fewer from here" if lucky else "", f"{un[0]['team']} {'' if lucky else 'to win '}more{'' if lucky else ' from here'}" if un else "") if x) + ". "
           if lucky or un else "Nobody has won more than a match more or fewer than their runs deserve. ")
    solid = [r for r in rows if not r["few"]]
    top, low = [r for r in solid if r["v"] > 0][:4], sorted((r for r in solid if r["v"] < 0), key=lambda r: (far[r["team"]], r["team"]))[:4]
    ends = SG.listed([x for x in (f"{top[0]['team']} have {counted_wins(top[0])} more than their runs deserve" if top else "", f"{low[0]['team']} {counted_wins(low[0], bool(top))} fewer" if low else "") if x])
    how = f"Expected wins come from the share of runs a team scores (per wicket in multi-day cricket), fitted to {'each competition apart and added up' if several else 'these games'}."
    return dict(luck=dict(lucky=lucky, even=even, unlucky=un, tell=say + stands, **SG.lines(
                    f"The matches each side has won in {where} against how many it should have won, going by the runs it made and gave away. More than one win over: lucky. More than one under: unlucky.",
                    f"{rows[0]['team']}, won {rows[0]['won']} of {rows[0]['of']} when {rows[0]['due']} was due" if rows[0]["v"] > 0 else "nobody so far: every team has won about what its runs deserved",
                    f"Separates luck from quality. {how} A side well over wins the close ones, one well under loses them: that seldom lasts.", best_label="Most wins above expected")),
                dial=dict(teams=teams, team=who, me=me, top=top, low=low, span=int(max(3, np.ceil(max(abs(r["v"]) for r in rows)))), tell=(ends + ". " if ends else "") + ("Luck evens out: back the unlucky ones to do better from here." if low else "Nobody has won fewer than their runs deserve."),
                          **SG.lines(f"The luckiest and the unluckiest sides in {where}, and one side of your choice on the dial between them: how many more (or fewer) matches they've won than their runs deserve.",
                                     f"{who} {me['text']}: won {me['won']} of {me['of']}, {me['due']} deserved", "Whose results will probably get better or worse from here, before the table shows it.", best_label="On the dial")))


def counted_wins(r: dict, short: bool = False) -> str:
    n = r["text"].lstrip("+−")
    return n if short else f"{n} win{'' if n == '1' else 's'}"


# --------------------------------------------------------------------------- 77A · how safe is your score?
FLAGS = (("even", "even", "5 in 10"), ("three", "well placed", "3 in 4"), ("nine", "nearly home", "9 in 10"))


def flags(career, ticked: list[str], ids, where: str) -> dict | None:
    """Every first-innings score of each competition ticked on its own line, by whether it won, with the totals that win five in ten, three in four and nine in ten (insightlook.goals)."""
    strips = []
    for sec, own in TG.apart(career, ids):
        d = I.first_innings(career, own)
        d = d[d.outcome != "tied"].sort_values(["runs", "outcome"], kind="stable")
        if d.empty:
            continue
        g, runs, won = IL.goals(career, sec, own), d.runs, d.outcome == "won"
        top = int(runs.max())
        put = [dict(key=k, runs=int(g[k]), word=w, says=s) for k, w, s in FLAGS if 0 < g[k] <= top] if g else []
        lost = d[d.outcome == "lost"].runs
        of = lambda x: f"{int(won[x].sum())} of {int(x.sum())}"          # noqa: E731
        say = []
        if g and (runs < g["even"]).any() and 0 < g["even"] <= top:
            say.append(f"under {g['even']:,} has won {of(runs < g['even'])}")
        if g and (runs >= g["three"]).any():
            say.append(f"{g['three']:,} or more {'' if say else 'has won '}{of(runs >= g['three'])}")
        tell = "; ".join(say) + ("." if say else "")
        past = next((w for k, w in (("even", "Five in ten"), ("three", "Three in four"), ("nine", "Nine in ten")) if g and g[k] > top), "")
        if past:
            tell += f" {past} takes more than anybody has made here ({top:,})."
        if not g:
            tell = f"Too few games for the flags yet: {of(runs >= 0)} won."
        if len(lost):
            tell += f" The highest score that has lost is {int(lost.max()):,}."
        strips.append(dict(section=sec, dots=[[int(r), {"won": "W", "lost": "L"}.get(o, "D")] for r, o in zip(d.runs, d.outcome)], flags=put, tell=(tell[:1].upper() + tell[1:]).strip(), n=len(d), drawn=bool((d.outcome == "drawn").any())))
    if not strips:
        return None
    a = strips[0]
    said = "; ".join(f"{x['section']}: " + (", ".join(f"{f['runs']:,} {f['word']}" for f in x["flags"]) or "too few games yet") for x in strips[:3])
    return dict(strips=strips, **SG.lines(
        f"Every score batting first in {where}: green if it won, red if it lost{', grey if it was drawn' if any(x['drawn'] for x in strips) else ''}. The three flags are the scores that win five in ten, three in four and nine in ten"
        + (", each competition in its own runs." if len(strips) > 1 else "."), ", ".join(f"{f['runs']:,} {f['word']}" for f in a["flags"]) or "too few games for them yet" if len(strips) == 1 else said,
        "What to have on the board before you can feel safe. Games cut short by rain are left out.", best_label="The flags"))


# --------------------------------------------------------------------------- 77D · enough against whom?
def against(pbs: pd.DataFrame, tell: str, best: str, where: str, what: str) -> dict:
    """`pbs`: insights.par_by_strength: how often each band of scores batting first won, against the stronger and the weaker half of the sides."""
    half = lambda n, v: dict(n=int(n), v=round(float(v), 1) if n else None, text=pct(v) if n else "–")           # noqa: E731
    rows = [dict(band=r.band, strong=half(r.stronger_n, r.stronger_pct), weak=half(r.weaker_n, r.weaker_pct)) for r in pbs.itertuples()]
    return dict(rows=rows, tell=tell, **SG.lines(
        f"How often each {what} has won in {where}, against the stronger half of the sides (blue) and the weaker half (gold): sides are ranked by how often they've won these matches. The small number with a bar is the matches it rests on.",
        best, "The same score isn't as safe against a good side: how many more you need when one is chasing.", best_label="What you need"))


# --------------------------------------------------------------------------- 75E · rising, holding, fading
def phases(per: pd.DataFrame, side_now: dict, team: str, several: bool, where: str, seasons: list[str]) -> dict:
    """`per`: every player's seasons at what they're in a side for (runs added or saved an innings; several formats: % of a usual innings), the ones with enough innings. Those still in `team`'s
    side: their last two seasons against the ones before (their last one, for somebody with two). A change bigger than luck alone usually brings: rising or fading."""
    q = per[(per.innings >= ARC.LEAST) & per.player.isin({p for p, t in side_now.items() if team in t})].sort_values(["player", "job", "n"], kind="stable")
    one = (lambda v: signed_pct(v)) if several else (lambda v: signed_num(v, 1))
    rows = []
    for (p, job), g in q.groupby(["player", "job"], sort=True):
        if len(g) < 2:
            continue
        k = 2 if len(g) > 2 else 1
        old, new = g.iloc[:-k], g.iloc[-k:]
        mean = lambda x: float((x.value * x.innings).sum() / x.innings.sum())                     # noqa: E731
        luck_ = lambda x: float((x.luck * x.innings ** 2).sum() / x.innings.sum() ** 2)          # noqa: E731
        a, b, size = mean(new), mean(old), float(np.sqrt(luck_(new) + luck_(old)))
        by = dict(zip(g.season.astype(str), g.value))
        rows.append(dict(player=p, job="bat" if job == "bat" else "ball", now=one(a), was=one(b), now_v=round(a, 2), was_v=round(b, 2), move=round(a - b, 2), size=round(size, 2), last=k, seasons=len(g),
                         bars=[None if s not in by else round(float(by[s]), 1) for s in seasons], phase="rising" if a - b > size else "fading" if b - a > size else "holding"))
    rows.sort(key=lambda r: (r["phase"] == "fading", r["move"] if r["phase"] == "fading" else -r["move"], r["player"], r["job"]))         # (the biggest move first, up or down)
    up, down = [r for r in rows if r["phase"] == "rising"], [r for r in rows if r["phase"] == "fading"]
    say = f"{up[0]['player']} has come on the most, from {up[0]['was']} to {up[0]['now']}{'' if several else ' an innings'}." if up else "Nobody has clearly come on."
    say += f" {down[0]['player']} is going the other way ({down[0]['was']} to {down[0]['now']}): start looking for the next one." if down else " Nobody is clearly fading."
    unit = "runs added by batters and saved by bowlers, as a share of a usual innings" if several else "runs an innings, added by batters and saved by bowlers"
    return dict(team=team, rows=rows, seasons=seasons, tell=say if rows else "", none="" if rows else f"Nobody still in {poss(team)} side has two seasons here with {ARC.LEAST} innings or more yet.", **SG.lines(
        f"Everybody still in {poss(team)} side in {where}, by how their last two seasons compare with the ones before (their last one, for somebody with only two). The little bars are their seasons: green above the usual player, red "
        f"below. The figure is {unit}, now against before.",
        f"{up[0]['player']}, {up[0]['was']} to {up[0]['now']}" if up else "nobody clearly", "Who to build round, who to keep, and whose place needs a plan. Rising or fading: a change bigger than luck alone brings two times in three.", best_label="Rising most"))

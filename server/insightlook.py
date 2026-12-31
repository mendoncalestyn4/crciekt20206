"""Insights, Analytics and Stories, the picked charts in words (the owner's picks of 23 December, design/chart-ideas/README.md): three totals to aim
for (49F), home against away (50D, 50E, 50F), the trends (51A, 51C), the wearing pitch and what can be chased (52A, 52C), what wins in every
format (53D), above par (53F), three questions (53G), the four kinds of batter and bowler (54A, 54C) and the one each side leans on (55D,
55F). The sums are ccstats/insightlook.py's."""

from __future__ import annotations

import numpy as np

from ccstats import insightlook as IL
from ccstats import together as TG
from ccstats.competitions import section_rank
from ccstats.stats import FEW_IN_100, counted, many_times, ordinal, plain, poss, signed_num, times_won, win_pct

from . import styleguide as SG
from . import whoteams as WT
from .teamlook import kind_in

INTL = ("Tests", "ODIs", "T20Is")
BOARDS = 6                                       # boards side by side before the leagues and the domestic competitions are added up


def _of(career, sections, ids=None) -> list[tuple[str, list]]:
    m = career.matches
    if ids is not None:
        m = m[m.match_id.isin(set(ids))]
    return [(s, list(m.match_id[m.section == s])) for s in sections]


# --------------------------------------------------------------------------- 49F
GOAL_WORDS = {"even": ("An even game", "wins 5 in 10"), "three": ("Well placed", "wins 3 in 4"), "nine": ("Nearly home", "wins 9 in 10")}


def _said(r: dict, k: str) -> dict:
    """A total to aim for as it's shown: beyond the highest anybody has made batting first there it's "612+" (the curve's own point, 1,292 in a league with many draws, is nothing a side could aim for)."""
    beyond = r[k] > r["highest"]
    return dict(section=r["section"], value=r["highest"] if beyond else r[k], beyond=beyond, text=f"{r['highest']:,}+" if beyond else f"{r[k]:,}")


def three_totals(career, ticked: list[str], ids, where: str) -> dict | None:
    """Three scoreboards: the total batting first that wins half the time, three times in four, nine times in ten. Each competition in its own runs (they're
    never added up), and with only one ticked the other formats' underneath."""
    rows = [r for r in (IL.goals(career, s, own) for s, own in _of(career, ticked, ids)) if r]
    if not rows:
        return None
    here = set(career.matches.section)
    beside = [s for s in INTL if s in here and s not in ticked][:3] if len(ticked) == 1 else []
    others = [r for r in (IL.goals(career, s, own) for s, own in _of(career, beside)) if r]
    boards = [dict(key=k, name=GOAL_WORDS[k][0], says=GOAL_WORDS[k][1], rows=[dict(_said(r, k), kind=kind_in(career, r["section"])) for r in rows], others=[_said(r, k) for r in others]) for k, _ in IL.GOALS]
    n = sum(r["games"] for r in rows)
    text = lambda r, k: f"more than {r['highest']:,}" if r[k] > r["highest"] else f"{r[k]:,}"      # noqa: E731
    if len(rows) == 1:
        r = rows[0]
        out = [k for k, _ in IL.GOALS if r[k] > r["highest"]]
        more = f"takes more than the highest total here, {r['highest']:,}"
        tell = (f"Even an even game {more}." if "even" in out else f"{r['even']:,} is even; three in four {more}." if "three" in out else
                f"{r['even']:,} is even and {r['three']:,} wins three in four; nine in ten {more}." if "nine" in out else
                f"{r['even']:,} is even; {r['three']:,} wins three in four and {r['nine']:,} nine in ten: about {counted(round((r['nine'] - r['even']) / 2), 'run')} a step.")
        best = f"{text(r, 'three')}, against {text(r, 'even')} for an even game"
    else:
        tell = "To win three times in four: " + SG.listed([f"{text(r, 'three')} in {r['section']}" for r in rows]) + "."
        best = "; ".join(f"{r['section']}: {_said(r, 'three')['text']}" for r in rows)
    beyond = any(x["beyond"] for b_ in boards for x in b_["rows"] + b_["others"])
    drawn = beyond and any(kind_in(career, r["section"]) == "multi" for r in rows + others)
    return dict(boards=boards, tell=tell, note=("+ is more than the highest total anybody has made batting first there" + (" (over several days many games are drawn, and a draw isn't a win)" if drawn else "") + ".") if beyond else "", **SG.lines(
        f"The first-innings total that wins half the time, three times in four and nine times in ten in {where}, from the {counted(n, 'finished game')} (a draw isn't a win; games cut short by rain are left out)."
        + (" The other formats' are underneath." if others else " Each in its own runs." if len(rows) > 1 else ""), best, "What to have on the board before you can feel safe, and what is only ever an even game.", best_label="Wins 3 in 4"))


# --------------------------------------------------------------------------- 50D, 50E, 50F
HOME_FEW = 10        # matches with a winner before a competition can be the one "home sides win most" in


def _hundred(b: dict, who: str = "home sides") -> str:
    n = b["home"] + b["away"]
    return "no winner yet" if not n else f"{who} {'won' if n < FEW_IN_100 else 'win' if who.endswith('s') else ''} {times_won(b['share'], n)}".replace("  ", " ")


def _tone(b: dict) -> str:
    return "" if not b["sure"] else "home" if b["share"] > 50 else "away"


def home(career, ticked: list[str], where: str) -> dict | None:
    """A scoreboard for each competition; with many ticked, the leagues and the domestic competitions added up on a line each."""
    all_ = IL.home_boards(career, ticked)
    if not all_:
        return None
    rank = section_rank(career.matches)
    main = all_ if len(all_) <= BOARDS else [b for b in all_ if b["section"] in INTL] or all_[:3]
    rest = [b for b in all_ if b not in main]
    one = lambda v: f"{v:.1f}" if np.isfinite(v) else "–"   # noqa: E731
    boards = [dict(name=b["section"], kind=kind_in(career, b["section"]), home=b["home"], away=b["away"], says=_hundred(b), tone=_tone(b), rpw=f"{one(b['rpw_home'])} home, {one(b['rpw_away'])} away",
                   level=b["drawn"] + b["tied"], drawn=b["drawn"] > 0) for b in main]
    lines = []
    for name, lev in (("Franchise leagues", 1), ("Domestic competitions", 2), ("Other internationals", 0)):
        x = [b for b in rest if rank.get(b["section"], (2,))[0] == lev]
        if x:
            t = IL.home_together(x)
            lines.append(dict(name=x[0]["section"] if len(x) == 1 else name, home=t["home"], away=t["away"], says=_hundred(t, "home"), tone=_tone(t)))
    if len(all_) == 1:                         # one on its own: the other internationals on a line each beside it
        for b in IL.home_boards(career, [s for s in INTL if s != all_[0]["section"]]):
            lines.append(dict(name=b["section"], home=b["home"], away=b["away"], says=_hundred(b, "home"), tone=_tone(b)))
    t = IL.home_together(all_)
    named = [(b["section"], b) for b in main] + ([(ln["name"], ln) for ln in lines] if len(all_) > 1 else [])
    tone = lambda b: _tone(b) if "sure" in b else b["tone"]   # noqa: E731
    word = lambda n: "the " + _low(n) if n in ("Franchise leagues", "Domestic competitions", "Other internationals") else n   # noqa: E731
    helps, hurts = [word(n) for n, b in named if tone(b) == "home"], [word(n) for n, b in named if tone(b) == "away"]
    said = [f"Home is worth something in {SG.listed(helps)}" if helps else "", f"the visitors do better in {SG.listed(hurts)}" if hurts else ""]
    rest_ = "in the others any difference could be luck" if helps or hurts else ("Home makes no real difference" + (" in any of them" if len(named) > 1 else "") + ": what there is could be luck")
    tell = "; ".join(x for x in [*said, rest_ if len(named) > len(helps) + len(hurts) else ""] if x)
    n = t["home"] + t["away"]
    top = max([b for b in all_ if b["home"] + b["away"] >= HOME_FEW], key=lambda b: (b["share"], b["matches"]), default=None)
    whole = f"all together {times_won(t['share'], n)} ({t['home']:,} against {t['away']:,})" if n else ""
    return dict(boards=boards, lines=lines, tell=tell[:1].upper() + tell[1:] + ".", **SG.lines(
        f"Matches won by the home side against matches won by the visitors in {where}, at home grounds only (World Cups and other neutral grounds left out). Under it: how many of every 100 with a winner the home side won, and what each averaged for a wicket.",
        "No winner yet" if not n else (f"too few matches in any one of them yet; {whole}" if len(all_) > 1 else f"too few matches to say: {t['home']:,} of {n:,}") if top is None else
        f"{top['section']}, {times_won(top['share'], top['home'] + top['away'])}; {whole}" if len(all_) > 1 else times_won(top["share"], n),
        "How much to read into a home or an away result. A coloured label is more than luck; a grey one isn't.", best_label="Home sides win most"))


def _gap(r) -> str:
    n = round(r.home) - round(r.away)          # (between the two as they're printed)
    return "no difference" if not n else f"{abs(n)} better {'at home' if n > 0 else 'away'}"


def home_sides(career, ticked: list[str], mine: list[str], where: str) -> dict | None:
    d, few = IL.home_sides(career, ticked)
    if len(d) < 2:
        return None
    rows = [dict(team=r.team, home=float(r.home), away=float(r.away), gap=float(r.gap), says=_gap(r), tone="" if _gap(r).startswith("no") else "home" if r.gap > 0 else "away", sure=bool(r.sure), mine=r.team in set(mine),
                 hr=[int(r.hw), int(r.hd), int(r.hl)], ar=[int(r.aw), int(r.ad), int(r.al)]) for r in d.itertuples()]
    a, z, sure = d.iloc[0], d.iloc[-1], int(d.sure.sum())
    sides = {r.team: r for r in d.iloc[::-1].itertuples()}
    own = next((sides[t] for t in mine if t in sides), None)
    # (who gains most from home isn't who wins most there: India's 68% was over the "ones to fear", 55%, 31 December)
    tell = (f"{a.team} gain the most from playing at home: they win {a.home:.0f}% there and {a.away:.0f}% away." if a.gap >= 1 else "Nobody does better at home than away.") + (
        f" {own.team} win {own.home:.0f}% at home and {own.away:.0f}% away." if own is not None and own.team != a.team else "") + (
        f" Only {sure} of the {len(d)} gaps {'is' if sure == 1 else 'are'} more than luck would make." if 0 < sure < len(d) else " None of the gaps is more than luck would make of so few games." if not sure else "")
    return dict(rows=rows, tell=tell, few=few, least=IL.HOME_LEAST, **SG.lines(
        f"Each side's wins in every 100 matches at home (gold) and away (blue) in {where} (ties left out), the ones who gain most from home at the top" + ("; both of the same mix of competitions, so no format is set against another" if len(ticked) > 1 else "") + ".",
        f"{a.team}, {a.home:.0f}% at home against {a.away:.0f}% away; the other way round, {z.team} ({z.home:.0f}% and {z.away:.0f}%)", "Whose home ground is worth the most, and who travels well. A solid label is more than luck; a pale one could easily be nothing.", best_label="Gain most from home"))


def own_home(career, ticked: list[str], team: str, mine: list[str], where: str) -> dict:
    m = career.matches
    here = m[m.section.isin(set(ticked)) & ~m.neutral.astype(bool)]
    teams = sorted(set(here.home) | set(here.away))
    if team not in set(teams):
        n = here.home.value_counts().add(here.away.value_counts(), fill_value=0)
        team = next((t for t in mine if t in set(teams)), None) or (n.idxmax() if len(n) else "")
    d = IL.home_and_away(career, ticked, team)
    out = dict(teams=teams, team=team)
    if d.empty:
        return dict(out, rows=[], none="No matches at home grounds yet.")
    of = lambda r: ([int(r[k]) for k in ("hw", "hd", "hl", "ht")], [int(r[k]) for k in ("aw", "ad", "al", "at")])      # noqa: E731  (won, drawn, lost, tied)
    pc = lambda v: _pc(win_pct(v[0], v[2], v[1]))   # noqa: E731
    h, a = of(d.drop(columns="opp").sum())
    rows = [dict(opp=r["opp"], **dict(zip("ha", of(r)))) for r in d.to_dict("records")]
    def bad(at: str, side: str) -> str:
        x = sorted([r for r in rows if r[side][2] > r[side][0]], key=lambda r: (r[side][0] - r[side][2], r["opp"]))
        # (the two worst, and everybody level with the second: three sides stood at 0-2 and two were named, 30 December)
        edge = x[1][side][0] - x[1][side][2] if len(x) > 1 else None
        x = [r for i, r in enumerate(x) if i < 2 or r[side][0] - r[side][2] == edge]
        named = SG.listed([f"{r['opp']} ({_rec(r[side])})" for r in x[:4]]) + (f" and {len(x) - 4} more" if len(x) > 4 else "")
        return f"{at}, {named or 'nobody'} {'have' if x else 'has'} the better of them"
    tell = bad("At home", "h") + "; " + bad("away", "a") + "."
    return dict(out, home=h, away=a, home_pct=pc(h), away_pct=pc(a), rows=rows, tell=tell, **SG.lines(
        f"{poss(team)} matches in {where} against every opponent, at home on the left and away on the right: green won, grey drawn or tied, red lost.",
        "; ".join((f"{pc(x)} won {w} ({_rec(x)})" if sum(x) else f"no games {w} yet") for x, w in ((h, "at home"), (a, "away"))), "Who has your number at home, and who only at theirs.", best_label="All together"))


def _rec(v: list[int]) -> str:
    """Won, drawn, lost and tied as one record: "12–5", "12–3–5", "12–5, 1 tied" (a tie is in no percentage, so it's said apart)."""
    return (f"{v[0]}–{v[1]}–{v[2]}" if v[1] else f"{v[0]}–{v[2]}") + (f", {v[3]} tied" if v[3] else "")


def _pc(v: float) -> str:
    return "–" if v != v else f"{v:.0f}%"


# --------------------------------------------------------------------------- 51A, 51C
SEASONS = 5        # what it takes to say a measure is going somewhere (IL.trend)


def trends(charts: list[dict]) -> dict:
    """Six small charts on one wall: where each is going, and what it was at the start against what it is now. `charts`: insightspage._seasons's."""
    cards, then = [], []
    for c in charts:
        pts = c["points"]
        if len(pts) < 2:
            continue
        v, w = [p["v"] for p in pts], [p["matches"] for p in pts]
        t = IL.trend(v, w)
        k = 2 if len(pts) >= 4 else 1
        share = "%" in c["label"] or c.get("usual") or c["id"] in ("boundary_pct", "bat_first_win_pct")
        a, z = (float(np.average(v[s], weights=w[s])) for s in (slice(0, k), slice(-k, None)))
        gap = z - a if share else (z - a) / a * 100 if a else 0.0
        big = abs(gap) >= (3 if share else 5)
        # (one rule for both charts: nothing is "going down" that has hardly changed since the first seasons, or is up on them, 31 December)
        way = t["way"] if big and (gap > 0) == (t["way"] > 0) else 0
        cards.append(dict(id=c["id"], label=c["label"], dec=c["dec"], points=pts, low=t["low"], high=t["high"], way=way, says="too early" if len(pts) < SEASONS else {1: "going up", -1: "going down", 0: "steady"}[way]))
        name = lambda x: x[0]["season"] if len(x) == 1 else f"{x[0]['season']} and {x[-1]['season']}"   # noqa: E731
        then.append(dict(id=c["id"], label=c["label"], a=_fig(a, c), b=_fig(z, c), change=signed_num(gap) + ("" if share else "%"), way=0 if not big else 1 if gap > 0 else -1,
                         says="hardly changed" if not big else ("points more" if gap > 0 else "points fewer") if share else ("more than then" if gap > 0 else "less than then"), was=name(pts[:k]), now=name(pts[-k:])))
    if not cards:
        return {}
    going = [c for c in cards if c["way"]]
    first, last = cards[0]["points"][0]["season"], cards[0]["points"][-1]["season"]
    n = max(len(c["points"]) for c in cards)
    tell = (f"Too early to say whether anything is really going anywhere: it takes {SEASONS} seasons, and there are {n} so far." if n < SEASONS else f"Nothing is really going anywhere: it's the same game it was in {first}." if not going else _up("; ".join(f"{_name(c)} {'are' if c['label'].startswith(('Sixes', 'Runs')) else 'is'} {c['says']}" for c in going)) + (". The rest is steady." if len(going) < len(cards) else "."))
    moved = [t for t in then if t["way"]]
    return dict(wall=dict(cards=cards, tell=tell, span=f"{first} to {last}"), then=dict(cards=then, tell=("Hardly anything has changed." if not moved else "Changed most: " + "; ".join(f"{_name(t)}, {t['a']} then and {t['b']} now" for t in sorted(moved, key=lambda t: -abs(float(t["change"].replace("−", "-").strip("%+") or 0)))[:3]) + ".")))


def _fig(v: float, c: dict) -> str:
    return f"{v:,.{c['dec']}f}" + ("%" if c.get("usual") or "%" in c["label"] else "")


def _low(words: str) -> str:
    return words[:1].lower() + words[1:]


def _up(words: str) -> str:
    return words[:1].upper() + words[1:]


def _name(c: dict) -> str:
    """"the share of runs in boundaries" from "Share of runs in boundaries (%)"."""
    n = _low(c["label"].split(" (")[0]).replace(", against", " against")
    return "the " + n if n.startswith(("share", "average", "win %")) else n


# --------------------------------------------------------------------------- 52A, 52C
def wear(ib, several: bool) -> dict:
    """Four pitches for the four innings: the runs a wicket costs, how much harder than the first, and so how many cracks."""
    first = float(ib.runs_per_wicket.iloc[0])
    rows = []
    for r in ib.itertuples():
        v = float(r.runs_per_wicket)
        ch = (v - first) / first * 100 if first else 0.0
        rows.append(dict(no=int(r.innings), value=f"{v:.0f}%" if several else f"{v:.1f}", change=round(ch), n=int(r.innings_played), total=round(float(r.average_total)), out=round(float(r.all_out_pct))))
    how = lambda r: "is no harder" if not r["change"] else f"gives {1 + r['change'] / 100:.1f} times the runs a wicket" if many_times(r["change"]) else f"is {abs(r['change']):,}% {'harder' if r['change'] < 0 else 'easier'}"   # noqa: E731
    said = [f"the {w} {how(r)}" for w, r in zip(("second innings", "third", "fourth"), rows[1:])]
    least = min(rows, key=lambda r: r["n"])
    few = f" Only {counted(least['n'], 'innings')} to go by in the {ordinal(least['no'])} so far." if least["n"] < 5 else ""
    return dict(rows=rows, several=several, tell=_up("Against the first innings, " + SG.listed(said) + ".") + few if said else "")


def chased(career, ids, where: str, multi: bool) -> dict | None:
    """Every chase by its target."""
    d = IL.chases(career, ids)
    if d.empty:
        return None
    rows = [dict(band=r.band, won=int(r.won), other=int(r.other), lost=int(r.lost), played=int(r.played), pct=float(r.pct)) for r in d.itertuples()]
    solid = [r for r in rows if r["played"] >= 5]
    safe = [r for r in solid if r["pct"] >= 70]
    toss = min(solid, key=lambda r: abs(r["pct"] - 50), default=None)
    top = rows[-1]
    say = [f"{safe[-1]['band']} is usually done ({safe[-1]['pct']:.0f}%)" if safe else "", f"{toss['band']} is nearest to an even chance ({toss['pct']:.0f}%)" if toss and toss not in safe else "",
           f"{_low(top['band'])}: {top['won']} of {top['played']} made it" if top is not toss else ""]
    tell = "; ".join(x for x in say if x)
    if toss is None:
        tell = ""
    n = sum(r["played"] for r in rows)
    won = sum(r["won"] for r in rows)
    return dict(rows=rows, drawn=any(r["other"] for r in rows), tell=tell[:1].upper() + tell[1:] + ("." if tell else ""), **SG.lines(
        f"Every {'fourth-innings chase' if multi else 'chase'} in {where}, by the size of the target: green got there, {'grey drawn, ' if multi else ''}red fell short ({'' if multi else 'games cut short by rain and '}ties left out).",
        f"{won} of {counted(n, 'chase')} ({won / n * 100:.0f}%)", "What to set, and what to go for." if not multi else "When to declare, and whether to go for it on the last day.", best_label="Got there"))


# --------------------------------------------------------------------------- 53D, 53F, 53G
COLUMNS = 6


def wins(career, ids, ticked: list[str], where: str) -> dict | None:
    """What to do better than the other side, and how often the side that did it won, for each competition (and all of them together)."""
    parts = [(s, own) for s, own in TG.apart(career, ids) if own]
    names, each = IL.what_wins(career, parts)
    if not each:
        return None
    several = len(each) > 1
    cols = []
    if several:
        whole = TG.what_wins(career, ids)
        cols.append(dict(section="", name="All together", kind="none", cells={IL._do(r.measure): float(r.won_pct) for r in whole.itertuples()}, games={IL._do(r.measure): int(r.games) for r in whole.itertuples()}))
    cols += [dict(section=s, name=s, kind=kind_in(career, s), cells={k: v[0] for k, v in d.items()}, games={k: v[1] for k, v in d.items()}) for s, d in list(each.items())[:COLUMNS]]
    for c in cols:
        c["best"] = max(c["cells"], key=lambda k: (c["cells"][k], k))
    lead = cols[0]
    often = lambda c, k: times_won(c["cells"][k], c["games"][k])   # noqa: E731  ("6 of 7" until there are enough games for "86 in 100")
    order = sorted(names, key=lambda n: (-lead["cells"].get(n, 0), n)) if several else names
    low = min(lead["cells"], key=lambda k: lead["cells"][k])
    if several:
        same = {c["best"] for c in cols[1:]}
        tell = (f"{_low(next(iter(same)))[:1].upper() + _low(next(iter(same)))[1:]}, whatever the format." if len(same) == 1 else
                "; ".join(f"{c['name']}: {_low(c['best'])} ({often(c, c['best'])})" for c in cols[1:]) + ".") + f" {low}: only {often(lead, low)}, so it decides nothing." * (lead["cells"][low] < 56)
    else:
        second = sorted((k for k in lead["cells"] if k != lead["best"]), key=lambda k: -lead["cells"][k])[:1]
        n = lead["games"][lead["best"]]
        tell = (f"{lead['best']} and you win {counted(lead['cells'][lead['best']], 'time')} in 100" if n >= FEW_IN_100 else f"{lead['best']}: the side that did has won {often(lead, lead['best'])} so far") + (
            f"; {_low(second[0])}, {often(lead, second[0]).replace(' in 100', '')}" if second else "") + "."
    return dict(names=order, cols=cols, more=max(0, len(each) - COLUMNS), tell=tell, **SG.lines(
        f"Something to do better than the other side on each line, and how many times in 100 the side that did it won in {where} (games level on it left out). 50 is a coin toss; the greener the box, the more it decides"
        + (", and the star is what decides most in that format." if several else "."),
        f"{lead['best']}, {often(lead, lead['best'])}", "What to aim for" + (", format by format." if several else ".") + (f" A big stand, by each format's own bar: {TG.bars_said(career, ids, 'stand')}." if several else ""), best_label="Decides most"))


def above_par(career, ids, ticked: list[str], where: str, mine: list[str]) -> dict | None:
    """An honours board for each competition: the five who have made most above what the average batter makes in the same spot. One ticked: its ten."""
    each = []
    for s, own in TG.apart(career, ids):
        d = TG.runs_above_expected(career, own)
        if len(d):
            each.append((s, d.sort_values(["above", "player"], ascending=[False, True])))
    if not each:
        return None
    one = len(each) == 1
    team = WT.lookup(career)
    boards = []
    for s, d in each:
        x = d.head(10 if one else 5)
        boards.append(dict(section=s, kind=kind_in(career, s), rows=[dict(player=r.player, team=WT.team_of(team, r.player, [s]) or r.team, above=round(float(r.above)), pct=round(float(r.above / r.expected * 100)) if r.expected else 0, runs=int(r.runs), mine=r.team in set(mine))
                                                                     for r in x.itertuples()]))
    seen: dict[str, int] = {}
    for b in boards:
        for r in b["rows"]:
            seen[r["player"]] = seen.get(r["player"], 0) + 1
    twice = [p for p, n in seen.items() if n > 1]
    for b in boards:
        for r in b["rows"]:
            r["twice"] = seen[r["player"]] > 1
    lead = [f"{b['rows'][0]['player']} in {b['section']} ({signed_num(b['rows'][0]['above'])})" for b in boards]
    first = boards[0]["rows"][0]
    # (nobody may be above it, a career with few batters so far: "J Khanna leads, -48 runs more than the average batter", 25 December)
    tell = (f"{first['player']} leads, {counted(first['above'], 'run')} more than the average batter would have made in the same spots." if first["above"] > 0 else
            f"Nobody has made more than the average batter would have in the same spots: {first['player']} is the nearest, {'level with it' if not first['above'] else counted(-first['above'], 'run') + ' short'}.") if one else (
        f"{SG.listed(lead[:4])} lead." + (f" {SG.listed(twice[:4])}, in gold, {'are' if len(twice) > 1 else 'is'} on more than one board." if twice else ""))
    return dict(boards=boards, tell=tell)


def three_answers(career, ids, where: str) -> dict:
    """The three old charts as three cards: what wins here, who's been lucky, who beats par."""
    parts = [(s, own) for s, own in TG.apart(career, ids) if own]
    several = len(parts) > 1
    w = TG.what_wins(career, ids)
    wins_ = [dict(name=IL._do(r.measure), value=float(r.won_pct), games=int(r.games)) for r in w.head(5).itertuples()]
    e = TG.expected_wins(career, ids)
    lucky = []
    if len(e):
        top = e[e.luck >= 0.5].head(3)
        low = e[e.luck <= -0.5].tail(2 if len(top) else 5)
        lucky = [dict(team=r.team, won=int(r.won), due=float(r.expected), luck=float(r.luck)) for d in (top, low) for r in d.itertuples()]
    r9 = TG.runs_above_expected(career, ids)
    par = [dict(player=r.player, team=r.team, runs=int(r.runs), due=round(float(r.expected)), above=float(r.worth if several else r.above)) for r in r9.head(5).itertuples()] if len(r9) else []
    # (as the card has it: "2 more games than their runs deserved" stood under "+1.5", 30 December)
    more = plain(lucky[0]["luck"]).removesuffix(".0") if lucky else ""
    say = ["" if not wins_ else f"{wins_[0]['name']} and you win {wins_[0]['value']:.0f} in 100" if wins_[0]["games"] >= FEW_IN_100 else f"{wins_[0]['name']}: the side that did has won {times_won(wins_[0]['value'], wins_[0]['games'])}", f"{lucky[0]['team']} have won {more} more game{'' if more == '1' else 's'} than their runs deserved" if lucky and lucky[0]["luck"] >= 0.5 else "",
           "" if not par else f"nobody beats par: {par[0]['player']} is the nearest to it" if round(par[0]["above"]) < 1 else
           f"{par[0]['player']} beats par by " + (counted(round(par[0]["above"]), "average innings", "average innings") if several else counted(par[0]["above"], "run"))]
    tell = "; ".join(x for x in say if x) + "."
    return dict(wins=wins_, luck=lucky, par=par, several=several, tell=tell[:1].upper() + tell[1:])


# --------------------------------------------------------------------------- 54A, 54C
BAT_KINDS = [("The match-winners", "score a lot, and fast"), ("The gamblers", "fast, but out often"), ("The anchors", "score a lot, steadily"), ("The strugglers", "neither, so far")]
BOWL_KINDS = [("The strugglers", "neither, so far"), ("The misers", "tight, few wickets"), ("The strike bowlers", "wickets, at a price"), ("The match-winners", "wickets, and tight")]
NAMED = 6


def families(career, q: dict, disc: str, ticked: list[str], mine: list[str], much) -> dict:
    """The style map as four kinds, each with its name, its colour and how many belong to it, and a few names on it: those who have made the most runs
    (or taken the most wickets) and your side's own. `q`: the map's points (analyticspage); `much`: {player: runs or wickets}."""
    kinds = BAT_KINDS if disc == "bat" else BOWL_KINDS
    tone = {"The match-winners": "win", "The gamblers": "fast", "The strike bowlers": "fast", "The anchors": "calm", "The misers": "calm", "The strugglers": "none"}
    team, own = WT.lookup(career), set(mine)
    pts = [dict(p, fam=q["corners"].index(p["style"]), team=WT.team_of(team, p["player"], ticked) or p["team"]) for p in q["points"]]
    for p in pts:
        p["mine"] = p["team"] in own
    by = sorted(pts, key=lambda p: (-much.get(p["player"], 0), p["player"]))
    named = {p["player"] for p in by[:NAMED]} | {p["player"] for p in [x for x in by if x["mine"]][:3]}
    for p in pts:
        p["named"] = p["player"] in named
    boxes = [dict(name=n, says=s, tone=tone[n], count=sum(p["fam"] == i for p in pts)) for i, (n, s) in enumerate(kinds)]
    win = next(b for b in boxes if b["tone"] == "win")
    most = max(boxes, key=lambda b: b["count"])
    noun = "batters" if disc == "bat" else "bowlers"
    tell = f"{win['count']} of the {len(pts)} {noun} {'score a lot and fast' if disc == 'bat' else 'take wickets and keep it tight'}." + (f" The biggest family, {most['count']}, are {_low(most['name'])}." if most is not win else " No other family is as big.")
    return dict({k: v for k, v in q.items() if k != "points"}, points=pts, boxes=boxes, noun=noun, tell=tell)


# --------------------------------------------------------------------------- 55D, 55F
def leans_on(career, ids, ticked: list[str], season: str, mine: list[str], where: str) -> dict:
    """The batter who makes the biggest share of each side's runs, and what the side makes when they come off and when they don't; and your own side's three in
    each format. No season picked: the last two and the one under way, and only those still playing."""
    parts = [(s, own) for s, own in TG.apart(career, ids) if own]
    now = not season
    parts = IL.lately(career, parts) if now else parts
    d = IL.leans(career, parts, now)
    if d.empty:
        return dict(none="Not enough innings yet.")
    several, own = len(parts) > 1, set(mine)
    kinds = {kind_in(career, s) for s, _ in parts}
    hi = {IL.FIRE[k] for k in kinds}
    fires, fails = (f"makes {next(iter(hi))[0]}", f"out under {next(iter(hi))[1]}") if len(hi) == 1 else ("fires", "out cheaply")
    num = lambda v, k: None if not np.isfinite(v) else f"{v:.0f}%" if several else f"{k:.0f}"   # noqa: E731
    row = lambda r: dict(team=r.team, player=r.player, share=float(r.share), innings=int(r.innings), good=num(r.good, r.good_runs), goods=int(r.goods), bad=num(r.bad, r.bad_runs), bads=int(r.bads), mine=r.team in own)   # noqa: E731
    top = d.drop_duplicates("team")
    cards = sorted([row(r) for r in top.itertuples()], key=lambda x: (-round(x["share"]), x["player"]))
    hurt = [(c, _n(c["good"]) - _n(c["bad"])) for c in cards if c["good"] and c["bad"] and c["goods"] >= 3 and c["bads"] >= 3]
    worst = max(hurt, key=lambda x: x[1]) if hurt else None
    when = f"in {season}" if season else "over the last two seasons and this one so far"
    a = cards[0]
    tell = f"The wicket that hurts most: {worst[0]['player']}. {worst[0]['team']} make {worst[0]['good']} {'of their usual ' if several else ''}when they come off and {worst[0]['bad']} when they don't." if worst else f"{a['player']} carries the most, {a['share']:.0f}% of {poss(a['team'])} runs."
    out = dict(cards=cards, fires=fires, fails=fails, several=several, tell=tell, right=when, **SG.lines(
        f"For each side in {where}, the batter who makes the biggest share of its runs in the innings they bat in, {when}{', of those still playing' if now else ''} ({IL.LEANS_LEAST}+ innings). Under it: what the side makes "
        + (f"{'as a share of its usual total, ' if several else ''}when that player {fires if fires != 'fires' else 'comes off'}, and when they're {fails}."), f"{a['player']}, {a['share']:.0f}% of {poss(a['team'])} runs (an even share between eleven is 9%)",
        "Which wicket is worth the most against each side, and which sides lean on one batter.", best_label="Carries the most"))
    sides = set(d.team)
    side = next((t for t in mine if t in sides), None)
    if side:
        cols = []
        for s, own_ids in parts:
            x = IL.leans(career, [(s, own_ids)], now)
            x = x[x.team == side].head(3)
            k = kind_in(career, s)
            f, b = IL.FIRE[k]
            cols.append(dict(section=s, kind=k, rows=[dict(player=r.player, share=float(r.share), innings=int(r.innings), says=_when(r, f, b)) for r in x.itertuples()]))
        cols = [c for c in cols if c["rows"]]
        if cols:
            lead = max((c["rows"][0]["share"] for c in cols))
            out["side"] = dict(team=side, cols=cols, right=when, even=IL.EVEN, tell=(SG.listed([f"{c['rows'][0]['player']} in {c['section']}" for c in cols]) if len(cols) > 1 else f"{cols[0]['rows'][0]['player']} makes the most") + "." + (
                f" Nobody makes more than {lead:.0f} in every 100, so it isn't a one-player side." if lead < 20 else f" {lead:.0f} in every 100 is a lot for one batter to make."), **SG.lines(
                f"{poss(side)} three biggest shares of the runs in each format, {when}{', of those still playing' if now else ''}, in the innings they batted in. The mark on each bar is an even share between eleven, 9 in 100.",
                SG.listed([f"{c['rows'][0]['player']} {c['rows'][0]['share']:.0f} in 100 ({c['section']})" for c in cols]), f"Who {side} can't do without, format by format.", best_label="Biggest share"))
    return out


def _n(s: str) -> float:
    return float(s.strip("%"))


def _when(r, f: int, b: int) -> str:
    good, bad = np.isfinite(r.good_runs), np.isfinite(r.bad_runs)
    if good and bad:
        return f"{r.good_runs:.0f} when they make {f}, {r.bad_runs:.0f} out under {b}"
    return f"{r.good_runs:.0f} when they make {f}" if good else f"{r.bad_runs:.0f} when they're out under {b}" if bad else counted(int(r.innings), "innings", "innings")

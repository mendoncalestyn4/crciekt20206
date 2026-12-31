"""The picked charts about a side, in words (the owner's picks of 23 December, design/chart-ideas/README.md); the sums are ccstats/teamlook.py's."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ccstats import teamlook as TL
from ccstats import whatfor as WF
from ccstats import winprob as WP
from ccstats.preview import WEAK_UPTO
from ccstats.stats import KIND, counted, many_times, on_usual, ordinal, poss, plain

from . import styleguide as SG

WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def f1(v) -> str:
    return plain(v)


def star_words(kinds: set) -> tuple[str, str, str, str]:
    """What a gold score is called here, one and many, and a gold haul: a hundred (a fifty in the T20s); five wickets (four in a T20)."""
    bat = ("fifty", "fifties") if kinds == {"t20"} else ("hundred", "hundreds") if "t20" not in kinds else ("big score", "big scores")
    ball = ("four-for", "four-fors") if kinds == {"t20"} else ("five-for", "five-fors") if "t20" not in kinds else ("big haul", "big hauls")
    return (*bat, *ball)


# --------------------------------------------------------------------------- 21E · the honours board
def honours(career, ids, team: str, where: str, top: int = 6) -> dict:
    """The six best on two scoreboards. `where`: the games it counts, as the page says them."""
    h, kinds = TL.honours(career, ids, team, top), set(TL.kinds_of(career, ids))
    one, many, haul, hauls = star_words(kinds)
    share = lambda n, of: f"{n / of * 100:.0f}%" if of else "–"   # noqa: E731
    out = dict(bat=h["bat"], bowl=h["bowl"], star=[one, many], haul=[haul, hauls], fast=kinds == {"t20"}, white="multi" not in kinds,
               gold_bat="a fifty" if kinds == {"t20"} else "a hundred" + (" (a fifty in a T20)" if "t20" in kinds else ""),
               blue_bat="a thirty" if kinds == {"t20"} else "a fifty" + (" (a thirty in a T20)" if "t20" in kinds else ""),
               gold_bowl="four wickets or more" if kinds == {"t20"} else "five wickets or more" + (" (four in a T20)" if "t20" in kinds else ""))
    best = []
    if h["bat"]:
        r = h["bat"][0]
        best.append(f"{r['player']}, {counted(r['runs'], 'run')} ({share(r['runs'], h['runs'])} of the team's)")
    if h["bowl"]:
        r = h["bowl"][0]
        best.append(f"{r['player']}, {counted(r['wickets'], 'wicket')} ({share(r['wickets'], h['wickets'])})")
    tell = []
    if len(h["bat"]) > 1:
        a, b = h["bat"][:2]
        together = sum(r["runs"] for r in h["bat"])
        tell.append(f"The top {WORDS.get(len(h['bat']), len(h['bat']))} make {share(together, h['runs'])} of {poss(team)} {counted(h['runs'], 'run')}"
                    + (f"; {a['player']} is {counted(a['runs'] - b['runs'], 'run')} clear" if a["runs"] - b["runs"] >= 0.25 * b["runs"] else ""))
    if len(h["bowl"]) > 1:
        tell.append(f"{'the' if tell else 'The'} top {WORDS.get(len(h['bowl']), len(h['bowl']))} bowlers take {share(sum(r['wickets'] for r in h['bowl']), h['wickets'])} of the wickets")
    return dict(out, tell="; ".join(tell) + "." if tell else "",
                **SG.lines(f"{poss(team)} best batters and bowlers {where}: the big figure is the runs or the wickets, and beside it the last five innings, the latest on the right.",
                           "; ".join(best), "Who carries the side, and who is in form now.", best_label="Out in front"))


# --------------------------------------------------------------------------- 33 · against the average side
# what each measure is called: over its row, inside a sentence, its decimals and its unit
NAMES = {"win_pct": ("Win %", "winning", 0, "%"), "rpw_for": ("Runs per wicket", "runs per wicket", 1, ""), "rr_for": ("Run rate", "run rate", 2, ""),
         "first_innings_avg": ("Score batting first", "the score batting first", 0, ""), "rpw_against": ("Runs per wicket given away", "runs per wicket given away", 1, ""),
         "rr_against": ("Runs an over given away", "runs an over given away", 2, ""), "wkts_per_match": ("Wickets taken a match", "wickets taken a match", 1, "")}
LEVEL = 1.5            # under this many per cent apart is a draw


def said(v, dec: int, unit: str = "") -> str:
    return "–" if v is None or not np.isfinite(float(v)) else f"{float(v):,.{dec}f}{unit}"


def step(pct: float) -> str:
    """A step of a ladder of several competitions: "+14%", "−3%", "0%", "3.0×"."""
    return on_usual(pct)


def over(pct: float) -> str:
    """How much better or worse: "12% better", "4% worse", "level", and from two and a half times on "3.0 times as good" (29 December: "200% better", 75% of matches won to 25%)."""
    return "level" if abs(pct) < LEVEL else f"{1 + pct / 100:,.1f} times as good" if many_times(pct) else f"{abs(pct):.0f}% {'better' if pct > 0 else 'worse'}"


def kind_in(career, section: str) -> str:
    """The length of a competition's matches: "multi", "one" or "t20" (its colour on the pages)."""
    f = career.matches.format[career.matches.section == section]
    return KIND.get(f.mode().iloc[0], "t20") if len(f) else "t20"


def average_side(career, team: str, every: list, where: str) -> dict:
    """The seven measures against the average side four ways: a fight in seven rounds (33E), a ladder for each (33F), the measures of every
    format sorted into strong, middling and weak (33G) and side by side (33H, several competitions). `every`: (competition, its team_table)."""
    tables = [t for _, t in every]
    n_sides, one = len({x for t in tables for x in t.team}), len(tables) == 1
    rows = []
    for col, out_of, more in TL.MEASURES:
        d = TL.against(tables, col, out_of, more)
        if team not in d.index:
            continue
        label, word, dec, unit = NAMES[col]
        me, top = d.loc[team], d.index[0]
        text = lambda r: said(r.value, dec, unit) if one else step(r.pct)   # noqa: E731
        rows.append(dict(id=col, label=label, word=word, mine=said(me.value, dec, unit), usual=said(me.usual, dec, unit), pct=float(me.pct), says=over(me.pct),
                         won="mine" if me.pct >= LEVEL else "usual" if me.pct <= -LEVEL else "", place=int(me.place), of=int(me.of), zone=TL.third(int(me.place), int(me.of)),
                         best=dict(team=team if me.place == 1 else top, text=text(d.iloc[0])), mine_step=text(me), above=int((d.pct.round(9) > 0).sum()),
                         sides=[[t, text(r)] for t, r in d.iterrows()]))
    if n_sides < 2 or not rows:
        return dict(rows=[], none="Only one side has played here yet: there's nobody to measure them against.")
    formats, tickets = [], []
    for sec, t in every:
        if team not in set(t.team):
            continue
        cells = {}
        for col, out_of, more in TL.MEASURES:
            d = TL.against([t], col, out_of, more)
            if team not in d.index:
                continue
            label, word, dec, unit = NAMES[col]
            r = d.loc[team]
            cells[col] = dict(text=said(r.value, dec, unit), pct=float(r.pct), says=over(r.pct), place=int(r.place), of=int(r.of), zone=TL.third(int(r.place), int(r.of)))
            tickets.append(dict(section=sec, label=label, word=word, **{k: cells[col][k] for k in ("text", "place", "of", "zone")}))
        formats.append(dict(section=sec, kind=kind_in(career, sec), matches=int(t.set_index("team").played[team]), cells=cells))
    # (the best place first; level on it, the competition with more sides, then as the competitions stand)
    tickets.sort(key=lambda q: (q["place"] / q["of"], -q["of"]))
    a, b = sum(r["won"] == "mine" for r in rows), sum(r["won"] == "usual" for r in rows)
    lv, hi, lo = len(rows) - a - b, max(rows, key=lambda r: r["pct"]), min(rows, key=lambda r: r["pct"])
    against = f"the average of {'both' if n_sides == 2 else f'all {n_sides}'} sides {where}"
    each = "" if one else " Each competition is measured against its own average side first, then added up."
    n = WORDS.get(len(rows), {1: "one", 7: "seven"}.get(len(rows), len(rows)))
    fight = SG.lines(f"A fight in {n} rounds between {team} and {against}: the better number is lit, the margin is in the middle and the score is at the top. Under {LEVEL:g}% apart is a draw.{each}",
                     f"{hi['word']}, {over(hi['pct'])}{' with' if over(hi['pct']) == 'level' else ' as' if many_times(hi['pct']) else ' than'} the average side ({hi['mine']} to {hi['usual']})",
                     f"Shows at a glance where {team} are strong and where they're short.", best_label="Strongest at")
    tell = f"{counted(a, 'round')} to {b}" + (f", {lv} level" if lv else "") + "."
    if lo["pct"] <= -LEVEL:
        tell += f" Weakest at {lo['word']}: {over(lo['pct'])} than the average side ({lo['mine']} to {lo['usual']})."
    top = min(rows, key=lambda r: (r["place"], -r["of"]))
    firsts = pd.Series([r["best"]["team"] for r in rows]).value_counts()
    high, low = sum(r["zone"] == "strong" for r in rows), sum(r["zone"] == "weak" for r in rows)
    ladders = SG.lines(f"A ladder for each measure, the best side on the top step: {team} {'is' if team.endswith('XI') else 'are'} the gold step, and the dashed line is where the average side would stand."
                       + ("" if one else " Several competitions: how much better or worse than the average side of each, added up."),
                       f"{ordinal(top['place'])} of {top['of']} for {top['word']}", "Which sides are ahead and which are behind, in every part of the game.", best_label="Highest step")
    climb = (f"In the top third on {high or 'none'} of the {counted(len(rows), 'ladder')} and in the last third on {low or 'none'}." if len(rows) > 1 else
             f"In the {'top' if high else 'last' if low else 'middle'} third of the ladder.")
    if firsts.iloc[0] > 1:
        climb += f" {firsts.index[0]} {'stand' if firsts.index[0] != team else 'are'} on top of {firsts.iloc[0]} of them."
    zones = lambda z: [q for q in tickets if q["zone"] == z]   # noqa: E731
    many = len(formats) > 1
    in_ = lambda q: f" in {q['section']}" if many else ""   # noqa: E731
    first, weak, strong = tickets[0], zones("weak"), zones("strong")
    board = SG.lines(("The measures of every format" if many else "The measures") + " sorted onto a board: strong is the top third of the sides, weak the last third. Each ticket has "
                     + ("the format, " if many else "") + f"{poss(team)} number and the place.",
                     f"{first['word']}{in_(first)}, {ordinal(first['place'])} of {first['of']}", "What to lean on, and where the work is.", best_label="Strongest")
    talk = f"{counted(len(strong), 'ticket') if strong else 'No ticket'} under strong, {len(weak) or 'none'} under weak."
    if weak and many:
        by = pd.Series([q["section"] for q in weak]).value_counts()
        talk = (f"{by.iloc[0]} of the {counted(len(weak), 'weak ticket')} {'is' if by.iloc[0] == 1 else 'are'} from {by.index[0]}." if by.iloc[0] < len(weak) else
                f"The one weak ticket is from {by.index[0]}." if len(weak) == 1 else f"Every weak ticket is from {by.index[0]}.")
    elif weak:
        talk = f"The work is in {SG.listed([q['word'] for q in weak[-3:]])}."
    out = dict(one=one, sides=n_sides, rows=rows, score=[a, b, lv], tickets=tickets, formats=formats, limits=_thirds({q["of"] for q in tickets}), fight=dict(fight, tell=tell),
               ladders=dict(ladders, tell=climb), board=dict(board, tell=talk))
    if many:
        mean = {f["section"]: np.mean([c["place"] / c["of"] for c in f["cells"].values()]) for f in formats}
        best = min(mean, key=mean.get)
        z = [c["zone"] for c in next(f for f in formats if f["section"] == best)["cells"].values()]
        out["table"] = dict(SG.lines(f"A row for each measure and a card for each format: {poss(team)} number, how much better or worse than the average side, and the place. The greener the better, the redder the worse.",
                                     f"{best}, {z.count('strong') or 'none'} of the {len(z)} in the top third and {z.count('weak') or 'none'} in the last",
                                     "Whether they're the same side in every format.", best_label="Best format"))
    return out


def _low(words: str) -> str:
    """The words inside a sentence: "along the ground"."""
    return words[:1].lower() + words[1:]


def _thirds(sizes: set) -> dict:
    """What strong, middling and weak mean as places, when every competition has as many sides: "1st to 4th", "5th to 8th", "9th to 12th"."""
    if len(sizes) != 1:
        return dict(strong="top third", middle="middle third", weak="last third")
    of = next(iter(sizes))
    out = {}
    for z in ("strong", "middle", "weak"):
        p = [i for i in range(1, of + 1) if TL.third(i, of) == z]
        out[z] = "" if not p else ordinal(p[0]) if len(p) == 1 else f"{ordinal(p[0])} to {ordinal(p[-1])}"
    return out


# --------------------------------------------------------------------------- 34B · what should have happened, and what did
BADGES = 40            # a badge for each match up to this many of them; of more, a badge for each opponent


def expected(career, team: str, rows: list[dict], where: str, order: list[str]) -> dict:
    """Against stronger and weaker sides: the wins to expect (the site's chance before every match, added up) and the wins that came.
    `rows`: styleguide.strength's, a match each with both ratings just before it; `order`: the competitions ticked, as the pages have them."""
    chance = WP.chances_before(career, team).set_index("match_id")[["win", "draw"]].to_dict("index")
    rows = [dict(r, win=chance[r["id"]]["win"] / 100) for r in rows if r["id"] in chance]
    if not rows:
        return dict(groups=[])
    groups = []
    for key, label, ok in (("up", "Against stronger sides", lambda g: g > 0), ("down", "Against weaker sides", lambda g: g < 0), ("level", "Against level sides", lambda g: g == 0)):
        x = [r for r in rows if ok(r["gap"])]
        if not x and (key == "level" or len(rows) < 1):
            continue
        num = lambda o, x=x: sum(r["outcome"] == o for r in x)   # noqa: E731
        g = dict(key=key, label=label, played=len(x), won=num("W"), lost=num("L"), drawn=num("D"), other=len(x) - num("W") - num("L") - num("D"), expect=float(sum(r["win"] for r in x)),
                 matches=[], sides=[], by=[])
        if len(rows) <= BADGES:
            g["matches"] = [dict(id=r["id"], opp=r["opp"], outcome=r["outcome"], date=r["date"], gap=r["gap"], win=r["win"] * 100, section=r["section"]) for r in x]
        elif x:
            d = pd.DataFrame(x)
            for opp, q in d.groupby("opp"):
                g["sides"].append(dict(opp=opp, played=len(q), won=int((q.outcome == "W").sum()), expect=float(q.win.sum())))
            g["sides"].sort(key=lambda q: (-q["played"], q["opp"]))
        if len(order) > 1:
            g["by"] = [dict(section=s_, played=len(q), won=sum(r["outcome"] == "W" for r in q), expect=float(sum(r["win"] for r in q))) for s_ in order if (q := [r for r in x if r["section"] == s_])]
        groups.append(g)
    won, exp = sum(g["won"] for g in groups), sum(g["expect"] for g in groups)
    wobble = float(np.sqrt(sum(r["win"] * (1 - r["win"]) for r in rows)))      # how far luck alone usually moves it
    gap = won - exp
    verdict = ("just about what the ratings say" if abs(gap) <= wobble else f"{abs(gap):.1f} {'more' if gap > 0 else 'fewer'} than the ratings say"
               + (", far more than luck alone usually moves it" if abs(gap) > 2 * wobble else ""))
    have = [f"{'stronger' if g['key'] == 'up' else 'weaker'} {'sides they won' if not k else 'ones'} {g['won']} of {g['played']} ({g['expect']:.1f}{' to expect' if not k else ''})"
            for k, g in enumerate(g for g in groups if g["key"] != "level" and g["played"])]
    tell = (f"Against {', against '.join(have)}. " if have else "") + f"All together {counted(won, 'win') if won else 'no win'} where {exp:.1f} {'was' if f'{exp:.1f}' == '1.0' else 'were'} to be expected: {verdict}."
    even = next((g for g in groups if g["key"] == "level"), None)
    if even and even["played"] < 0.1 * len(rows):      # (a bar of its own only when there are more than a few)
        groups.remove(even)
        tell += f" That counts {counted(even['played'], 'match', 'matches')} against sides level with them ({even['won'] or 'none'} won)."
    wins, lost = [r for r in rows if r["outcome"] == "W"], [r for r in rows if r["outcome"] == "L" and r["gap"] < 0]
    top = max(wins, key=lambda r: (r["gap"], r["date"])) if wins else None
    worst = min(lost, key=lambda r: (r["gap"], r["date"])) if lost else None
    return dict(groups=groups, most=max(g["played"] for g in groups), tell=tell, worst=dict(id=worst["id"], text=f"v {worst['opp']}, rated {SG.gap_words(worst['gap'])}, {SG._day(worst['date'])}") if worst else None, **SG.lines(
        f"The site knew a chance for every {team} match {where} before it began. The pale bar adds them up: the wins to expect. The solid bar is the wins that came. Stronger and weaker go by the two sides' ratings that morning.",
        f"v {top['opp']}, rated {SG.gap_words(top['gap'])}, {SG._day(top['date'])}" if top else "No wins yet.",
        "Whether they beat the strong sides or only the weak ones, and whether they play above or below their rating.", best_label="Best win", best_id=top["id"] if top else None))


# --------------------------------------------------------------------------- 35E · the innings, stand by stand
ENOUGH = 3                 # stands for a wicket before it's called better or worse than usual


def innings(career, groups: list, team: str, where: str, venue: str) -> dict:
    rows = TL.stand_by_stand(career, groups, team, venue)
    if not rows:
        return dict(rows=[])
    for r in rows:
        gap = r["average"] - r["usual"]
        r["gap"], r["tone"] = round(r["average"]) - round(r["usual"]), "" if r["stands"] < ENOUGH or abs(gap) < max(1.5, r["usual"] * 0.06) else "up" if gap > 0 else "down"
    firm = [r for r in rows if r["stands"] >= ENOUGH]
    top = max(firm or rows, key=lambda r: r["average"])
    name = lambda r: f"the {ordinal(r['wicket'])} wicket"   # noqa: E731
    front = [r for r in firm if r["wicket"] <= WEAK_UPTO]             # (the tail is never called the hole: the owner, 15 December)
    up, down = max(firm, key=lambda r: r["average"] - r["usual"], default=None), min(front, key=lambda r: r["average"] - r["usual"], default=None)
    say = []
    if up and up["tone"] == "up":
        say.append(f"The {ordinal(up['wicket'])} wicket is the strength, {up['gap']} better than usual" + (f": {up['pair']['a']} and {up['pair']['b']} have put on {up['pair']['runs']:,} for it" if up["pair"] else "") + ".")
    if down and down["tone"] == "down":
        say.append(f"The {ordinal(down['wicket'])} is the hole, {abs(down['gap'])} short.")
    return dict(rows=rows, total=round(sum(r["average"] for r in rows)), usual=round(sum(r["usual"] for r in rows)), tell=" ".join(say), **SG.lines(
        f"{poss(team)} average partnerships {where} end to end, with the usual side's underneath: the score if every stand makes its average runs along the top, and the label between is how many runs better or worse. "
        "At the foot, the pair who've made most for each wicket.", f"{name(top)}, {top['average']:.1f} runs on average (usual {top['usual']:.1f}) over {counted(top['stands'], 'stand')}",
        "Which partnerships hold the innings together, and where it tends to fall apart. An unbroken stand (*) counts with the runs it had made.", best_label="Best stand"))


# --------------------------------------------------------------------------- 36F · carried it, helped, hardly seen
THIRD, MOST = 100 / 3, 90        # carried it: the fewest who did a third of the work; helped: those who take it to nine tenths


def shelves(career, groups: list, sections: list[str], team: str, where: str) -> dict:
    """Everybody who played on three shelves by their share of the side's work: the fewest who did a third of it between them carried it,
    those who take it to nine tenths helped, the last tenth is the ones hardly seen. (So the shelves mean the same in one season
    with 24 players and in a career with 90, where nobody has a share of 8%.)"""
    d, price = TL.work(career, groups, team)
    if d.empty:
        return dict(rows=[])
    job = WF.jobs(career, set(sections))
    rows, done = [], 0.0
    for r in d.itertuples():
        j = job.get(r.player) or ("bat" if r.bat else "bowl")
        parts = ([counted(r.runs, "run")] if j == "bat" or (j == "both" and r.runs) else []) + ([counted(r.wickets, "wicket")] if j == "bowl" or (j == "both" and r.wickets) else [])
        rows.append(dict(player=r.player, share=float(r.share), shelf="carried" if done < THIRD - 1e-9 else "helped" if done < MOST - 1e-9 else "seen", job=j,
                         bat=bool(r.bat) if j == "both" else j == "bat", did=" · ".join(parts) or counted(r.runs, "run"), matches=int(r.matches)))
        done += r.share
    n = {k: sum(r["shelf"] == k for r in rows) for k in ("carried", "helped", "seen")}
    first, few = rows[0], sum(r["shelf"] == "seen" and r["matches"] <= 3 for r in rows)
    cost = f"{counted(list(price.values())[0], 'run')} one costs here" if len(price) == 1 else "runs one costs in each format"
    names = SG.listed([r["player"] for r in rows[:n["carried"]]])
    tell = (f"{names} did a third of the work alone." if n["carried"] == 1 else f"{names if n['carried'] <= 5 else str(n['carried']) + ' players'} did a third of the work between them.")
    if n["helped"]:
        tell += f" {n['helped']} more took it to nine tenths" + (("; the last one was hardly seen" if n["seen"] == 1 else f"; the other {n['seen']} were hardly seen") + (f" ({few} of them in three matches or fewer)" if few and n["seen"] > 1 else "") if n["seen"] else "") + "."
    return dict(rows=rows, limits=["a third of the work", "most of the rest", "the last tenth"], even=100 / len(d), tell=tell, **SG.lines(
        f"Everybody who played for {team} {where}, by their share of the side's work: runs off the bat, and wickets at the {cost}{', every match counting the same' if len(price) > 1 else ''}. On the top shelf are the few who did a third of it, "
        "then those who take it to nine tenths, then the rest.", f"{first['player']}, {first['share']:.0f}% of the work ({first['did']} in {counted(first['matches'], 'match', 'matches')})",
        "Who the side rests on, who helps, and who has hardly been part of it.", best_label="Did most"))


# --------------------------------------------------------------------------- 37 · how they play
# what each thing is called over its number, inside a sentence, its decimals and unit; in words when there's more of it than usual, and when there's less
WAYS = {"sixes_per_match": ("Sixes a match", "sixes a match", 1, "", "Six-hitters", "Along the ground"), "boundary_pct": ("Runs in fours and sixes", "runs in fours and sixes", 0, "%", "Boundary hitters", "Runners between the wickets"),
        "run_rate": ("Runs an over", "runs an over", 2, "", "In a hurry", "Patient"), "top3_pct": ("Runs from the top three", "runs from the top three", 0, "%", "Top-heavy", "Runs from everyone"),
        "bowled_lbw_pct": ("Wickets bowled or lbw", "wickets bowled or lbw", 0, "%", "At the stumps", "Caught, not bowled"), "wkts_per_match": ("Wickets a match", "wickets a match", 1, "", "Wicket-takers", "Short of wickets"),
        "economy": ("Runs an over given away", "runs an over given away", 2, "", "Attack and pay for it", "Tight"), "caught_pct": ("Wickets caught", "wickets caught", 0, "%", "Caught, not bowled", "At the stumps")}
PLAIN_WAY = 0.5        # nearer the average than half the usual spread between sides: like most sides


def _ways(tables: list, team: str) -> list[dict]:
    out = []
    for col, out_of in TL.STYLE:
        d = TL.against(tables, col, out_of)
        if team not in d.index or len(d) < 2:
            continue
        r, spread = d.loc[team], float(d.pct.std(ddof=0))
        z = float(r.pct) / spread if spread > 1e-9 else 0.0
        z = 0.0 if abs(z) < 1e-9 else z                # (exactly the average, but for the last digit of a sum)
        label, word, dec, unit, hi, lo = WAYS[col]
        n = int(r.place if z > 0 else r["last"])
        out.append(dict(id=col, label=label, word=word, mine=said(r.value, dec, unit), usual=said(r.usual, dec, unit), value=float(r.value), average=float(r.usual), pct=float(r.pct), z=z,
                        plain=abs(z) < PLAIN_WAY, called="Like most sides" if abs(z) < PLAIN_WAY else hi if z > 0 else lo,
                        place=f"{'the' if n == 1 else ordinal(n)} {'most' if z > 0 else 'fewest'} of {int(r.of)}"))
    return out


def identity(career, team: str, every: list, where: str) -> dict:
    """How the side plays, in words: the identity card (37E), the three most unusual things in each format (37F) and every measure against the
    average side's (37G). `every`: (competition, its team_style)."""
    ways = _ways([t for _, t in every], team)
    if not ways:
        return dict(ways=[])
    # (the share caught is the other side of the share bowled or lbw: it has its row, but not its own words on the card)
    card = sorted([w for w in ways if w["id"] != "caught_pct"], key=lambda w: -abs(w["z"]))
    sides = len({x for _, t in every for x in t.team})
    formats = []
    if len(every) > 1:
        for sec, t in every:
            if team in set(t.team) and (w := _ways([t], team)):
                w = sorted([q for q in w if q["id"] != "caught_pct"], key=lambda q: -abs(q["z"]))
                odd = [q for q in w if not q["plain"]][:3]
                formats.append(dict(section=sec, kind=kind_in(career, sec), matches=int(t.set_index("team").matches[team]), ways=odd, rest=[q for q in w if q["plain"]] if len(odd) < 3 else []))
    first = card[0]
    line = lambda w: f"{w['mine']} {'of ' if w['mine'].endswith('%') else ''}{w['word']}, the average side {w['usual']}"   # noqa: E731
    odd = [w for w in card if not w["plain"]]
    each = "" if len(every) == 1 else " Each competition is measured against its own average side first, then added up."
    tell = ("In everything they play like most sides." if not odd else f"{SG.listed([odd[0]['called']] + [_low(w['called']) for w in odd[1:]])}."
            + (f" In {'everything else' if len(odd) else 'everything'} they play like most sides." if len(card) - len(odd) > 0 else ""))
    far = max(ways, key=lambda w: abs(w["pct"]))
    out = dict(ways=sorted(ways, key=lambda w: -abs(w["pct"])), card=card, formats=formats, matches=int(sum(t.set_index("team").matches.get(team, 0) for _, t in every)),
               idcard=dict(SG.lines(f"What kind of side {team} are, in words, from seven things the scorecards tell: where they stand among the {sides} sides {where}, the most unusual first.{each}",
                                    f"{first['called'].lower()}: {line(first)}" if not first["plain"] else "nothing: they play like most sides", "How they play, not how well: a side can win either way.", best_label="Most unusual"), tell=tell),
               bars=dict(SG.lines(f"A pair of bars for each thing: {team} in gold, the average side in grey, and in words how much more or less. Neither is better or worse.{each}",
                                  f"{far['word']}, {more_or_less(far['pct'])} ({far['mine']} against {far['usual']})", "How they go about it, against everybody else.", best_label="Biggest difference")))
    if formats:
        key = {f["section"]: f["ways"][0]["called"] for f in formats if f["ways"]}
        same = len(set(key.values())) == 1 and len(key) > 1
        out["styles"] = dict(SG.lines(f"A panel for each format with the three most unusual things about how {team} play it, in words, with the number and where that is among the sides there. Neither more nor less is better.",
                                      "; ".join(f"{_low(v)} in {k}" for k, v in key.items()) or "nothing out of the ordinary", "Whether they change their way with the format.", best_label="Most unusual in each"),
                             tell="The same side everywhere: the most unusual thing is the same in each." if same else "")
    return out


def more_or_less(pct: float) -> str:
    """"31% fewer", "11% more", "the same"."""
    return "the same" if abs(pct) < LEVEL else f"{abs(pct):.0f}% {'more' if pct > 0 else 'fewer'}"

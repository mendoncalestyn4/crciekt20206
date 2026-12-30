"""What the match page tells in words, counted again (see charts.py): the report, the player of the match, the lead on first innings, the biggest stand, the race, who got out highest, each side's best
and worst, the small columns of the card (maidens, dots, places). Every figure in a sentence is taken out of it and looked for on the scorecard."""

from __future__ import annotations

import re
from collections import Counter

from charts import check, per
from charts_matches import way

N = lambda s: int(str(s).replace(",", ""))      # noqa: E731


def total(x) -> str:
    return f"{x.runs:,}" if x.all_out else f"{x.runs:,}/{x.wkts}{' declared' if x.declared else ''}"


def slide(x):
    """The most wickets lost for the fewest runs, 4 or more for 30 or fewer: (wickets, runs, from, to) of the longest such run, the cheaper of two as long, the earlier of two as cheap."""
    at, best = [0] + [s for _, s in x.falls], None
    for i in range(len(at)):
        for j in range(i + 4, len(at)):
            if at[j] - at[i] <= 30 and (best is None or (j - i, at[i] - at[j]) > (best[0], -best[1])):
                best = (j - i, at[j] - at[i], f"{at[i]}/{i}", f"{at[j]}/{j}")
    return best


def played(x) -> bool:
    return bool(x.balls or x.runs or x.wkts)


def led(x):
    """Who the innings was led by: everybody on the highest score of it, 30 or more."""
    b = [b for b in x.bat if b.batted]
    top = max((b.runs for b in b), default=0)
    return {f"{b.player}|{b.runs}{'' if b.out else '*'}" for b in b if b.runs == top} if top >= 30 else set()


@check("a match told in words", "matches", "")
def told(look, got):
    m = look.t.by_id.get(str(got.get("id")))
    if m is None or m.right or m.no_ball():
        return
    here = [x for x in m.inns]
    rep = got.get("report") or ""
    short = re.sub(r"The turning point came .*?: .+? chance went from \d+% to \d+%\. ", "", rep)          # (the one beside the player of the match leaves the turning point out)
    look.eq("the report beside the player of the match's", (got["match"].get("pom") or {}).get("report") or short, short)
    if rep and here:
        said, first = rep, here[0]
        if played(first):
            g = re.match(re.escape(first.team) + r" made ([\d,]+(?:/\d+)?(?: declared)?)", said)
            look.eq("report: the first innings", g and g[1].rstrip(","), total(first))
            col, head = slide(first), said[g.end():].split(". ")[0] if g else ""
            top = led(first)
            if col is None:
                look.eq("report: no slide", bool(re.search(r"losing|sliding", head)), False)
            elif N(col[3].split("/")[0]) >= first.runs - 5:
                look.eq("report: lost at the end", (re.search(r"losing (\d+) wickets for (\d+) at the end", head) or [None, None, None])[1:3] if not re.search(r"losing", head) else [int(z) for z in re.search(r"losing (\d+) wickets for (\d+) at the end", head).groups()], list(col[:2]))
            else:
                g2 = re.search(r"after sliding (?:from (\d+/\d+) )?to (\d+/\d+)", head)
                look.eq("report: the slide", g2 and (g2[1] or "0/0", g2[2]), tuple(col[2:]))
                r2 = re.search(r"rescued by an? (\d+)-run stand(?: between (.+?) and (.+))?$", head)
                if r2:
                    st = [s["runs"] for s in got["match"]["stands"] if s["innings_no"] == first.no]
                    look.eq("report: rescued by the biggest", int(r2[1]), max(st))
            if col is None or N(col[3].split("/")[0]) >= first.runs - 5:
                g3 = re.search(r"led by (.+?)['’]s? (\d+\*?)", head)
                look.eq("report: the first innings led by", bool(g3) and f"{g3[1]}|{g3[2]}" in top if top else g3 is None, True)
        for x in here[1:]:
            if not played(x):
                look.eq(f"report: {x.team} never batted", f"{x.team} never got to bat." in said, True)
                continue
            verb = "replied with" if x.no == 2 else "then made"
            tail = [z for z in re.findall(re.escape(f"{x.team} {verb} ") + r"([^.]*(?:\.(?! |$)[^.]*)*)\.", said)]
            mine = {total(x) + (f", led by {q.split('|')[0]}" if q else "") for q in (led(x) or {""})}
            got_ = {re.sub(r"['’]s? \d+\*?$", "", z) for z in tail}
            look.eq(f"report: innings {x.no}", bool(got_ & mine), True) or look.eq(f"report: innings {x.no}, said", sorted(got_), sorted(mine))
        g = re.search(r"([^.]+(?:\. ?[A-Z][^.]*?)?) took (\d+)/(\d+) for (.+?)(?: in (.+?)['’]s? (1st|2nd) innings)?(?: \((\d+)/(\d+) in the match\))?\. ", said + " ")
        spells = [(w.wkts, -w.runs, -(w.balls or 0), w.player, w.team, x) for x in here for w in x.bowl if (w.balls or 0) > 0]
        best = max(spells, key=lambda z: z[:3], default=None)
        if best and best[0] >= 3:
            look.eq("report: the best bowling", g and (int(g[2]), int(g[3])), (best[0], -best[1]))
            if g and g[7]:
                who = [z for z in spells if z[0] == best[0] and z[1] == best[1] and z[4] == g[4]]
                look.eq("report: in the match", (int(g[7]), int(g[8])) in {(sum(q[0] for q in spells if q[3] == z[3] and q[4] == z[4]), -sum(q[1] for q in spells if q[3] == z[3] and q[4] == z[4])) for z in who}, True)
        else:
            look.eq("report: nobody took three", g is None, True)
        look.eq("report: the result", ("Match tied" if m.how == "tie" else m.result.rstrip(".")) in said, True)
        g = re.search(r"Player of the Match: (.+?)\.(?= [A-Z]|$)", said)
        look.eq("report: the player of the match", bool(g), bool(m.motm))
        series(look, m, said)
    # the small columns of the card
    for c, x in zip(got["match"]["cards"], here):
        look.eq(f"innings {x.no}: which it is", (c["innings_no"], c["team_innings"]), (x.no, x.nth))
        look.eq(f"innings {x.no}: maidens and dots", [(w["maidens"], w["dots"]) for w in c["bowl"]],
                [(w.second if w.kind == "M" else None, w.second if w.kind == "D" else None) for w in x.bowl])
        look.eq(f"innings {x.no}: places", [b["position"] for b in c["bat"]], list(range(1, len(c["bat"]) + 1)))
    pom = got["match"].get("pom")
    if pom and (pom.get("bat") or pom.get("bowl")):
        p, sides = pom["player"], {b.team for x in here for b in x.bat if b.player == pom["player"]} | {w.team for x in here for w in x.bowl if w.player == pom["player"]}
        look.eq("player of the match: the side", pom["team"] in sides, True)
        bs = [b for x in here for b in x.bat if b.player == p and b.team == pom["team"] and b.batted]
        ws = [w for x in here for w in x.bowl if w.player == p and w.team == pom["team"]]
        b, w = pom.get("bat"), pom.get("bowl")
        if len(sides) == 1:
            look.eq("player of the match: batting", b and (b["runs"], b["balls"], b["fours"], b["sixes"], b["innings"], b["text"]),
                    (sum(z.runs for z in bs), sum(z.balls or 0 for z in bs), sum(z.fours or 0 for z in bs), sum(z.sixes or 0 for z in bs), len(bs), " & ".join(f"{z.runs}{'' if z.out else '*'}" for z in bs)) if bs else None)
            balls = sum(z.balls or 0 for z in ws)
            look.eq("player of the match: bowling", w and (w["wickets"], w["runs"], w["balls"], w["text"]), (sum(z.wkts for z in ws), sum(z.runs for z in ws), balls, f"{sum(z.wkts for z in ws)}/{sum(z.runs for z in ws)}") if balls else None)
    score = lambda side: " & ".join(total(x).replace(" declared", "d") for x in here if x.team == side)      # noqa: E731
    look.eq("the score at the top", (got.get("home_score"), got.get("away_score")), (score(m.home), score(m.away)))
    lead(look, m, got.get("lead") or "")
    stands_told(look, m, got)


def series(look, m, said: str) -> None:
    """"England lead the series 2–1", "… take an unbeatable 3–0 lead", "… win the series 3–2", "The series is level at 1–1"."""
    c = look.t.career.matches
    row = c[c.match_id.astype(str) == m.id].iloc[0]
    g = re.search(r"(\S[^.]*?) (?:lead the series|take an unbeatable|win the series|have won the series and lead it) (\d+)–(\d+)|[Tt]he series is (level at|drawn) (\d+)–(\d+)", said.split("Player of the Match:")[-1] if m.motm else said)
    if not row.series_id:
        look.eq("report: no series", g is None, True)
        return
    ids = {str(i) for i in c[(c.series_id == row.series_id) & (c.date <= row.date)].match_id}
    won = Counter(z.winner or z.tiebreak for z in look.t.matches if z.id in ids)
    n, length = len(ids), row.series_length if row.series_length == row.series_length else None
    a, b = max(won[m.home], won[m.away]), min(won[m.home], won[m.away])
    if n <= 1 and not (length and length > 1):
        look.eq("report: a series of one", g is None, True)
        return
    look.eq("report: the series", g and ((int(g[2]), int(g[3])) if g[2] else (int(g[5]), int(g[6]))), (a, b))
    if g and g[2]:
        side = m.home if won[m.home] >= won[m.away] else m.away
        look.eq("report: ahead in the series", g[1].endswith(side), True)
        left = int(length) - n if length else None
        prior = Counter(z.winner or z.tiebreak for z in look.t.matches if z.id in ids and z.id != m.id)
        won_before = left is not None and abs(prior[m.home] - prior[m.away]) > left + 1
        how = "win the series" if left is not None and left <= 0 else "have won the series" if won_before else "take an unbeatable" if left is not None and a - b > left else "lead the series"
        look.eq("report: how the series stands", how in said, True) or look.eq("report: how it should be said", said[-90:], how)


def lead(look, m, said: str) -> None:
    """"Essex led by 113 on first innings: sides 100–199 ahead here won 86% (drew 14%) of 7 games.\""""
    if m.kind != "multi" or len(m.inns) < 2 or m.inns[0].team == m.inns[1].team or m.inns[0].runs == m.inns[1].runs:
        look.eq("no lead on first innings", said, "")
        return
    a, b = m.inns[:2]
    if not said:          # (said only where five games or more had such a lead)
        edge = [1, 50, 100, 200, 10 ** 6]
        here = next(k for k in range(4) if edge[k] <= abs(a.runs - b.runs) < edge[k + 1])
        few = sum(1 for z in look.t.matches if z.section == m.section and z.how != "no result" and not z.rain and len(z.inns) > 1 and z.inns[0].team != z.inns[1].team and z.inns[0].runs != z.inns[1].runs) < 20
        n = sum(1 for z in look.t.matches if (z.kind == "multi" if few else z.section == m.section) and len(z.inns) > 1 and z.inns[0].team != z.inns[1].team and z.how != "no result" and not z.rain
                and edge[here] <= abs(z.inns[0].runs - z.inns[1].runs) < edge[here + 1])
        look.eq("no word of the lead: too few such games", n < 5, True)
        return
    look.eq("the lead on first innings", said.split(" on first innings")[0], f"{a.team if a.runs > b.runs else b.team} led by {abs(a.runs - b.runs):,}")
    g = re.search(r"sides (\d+)(?:–(\d+)|\+| or more)? (?:or more )?(?:ahead|or more ahead) (here|in every multi-day game in the career) won (\d+)% \(drew (\d+)%\) of (\d+) games", said)
    if g:
        lo, hi = int(g[1]), int(g[2]) if g[2] else 10 ** 6
        n, some = Counter(), g[3] == "here"
        for z in look.t.matches:
            if (z.section != m.section if some else z.kind != "multi") or len(z.inns) < 2 or z.inns[0].team == z.inns[1].team or z.how == "no result" or z.rain:
                continue
            p, q = z.inns[:2]
            if lo <= abs(p.runs - q.runs) <= hi and p.runs != q.runs:
                n[z.side(p.team if p.runs > q.runs else q.team)] += 1
        k = sum(n.values())
        look.eq("the lead: how many games", int(g[6]), k)
        look.text("the lead: won", g[4], per(n["W"], k, 100), 0)
        look.text("the lead: drew", g[5], per(n["D"] , k, 100), 0)


def stands_told(look, m, got) -> None:
    """The biggest stand of the match, who won the stands, the race, who got out highest."""
    st = got["match"]["stands"]
    runs = sum(x.runs for x in m.inns)
    g = re.match(r"The biggest stand was ([\d,]+)(\*?) for the (\d+)\w\w wicket(?: by (.+))? for (.+?)(?:, (\d+)% of their runs in the match)?\.", (got.get("wickets") or {}).get("shows") or "")
    if st and runs:
        top = max(s["runs"] for s in st)
        if g:
            side = {s["team"] if "team" in s else m.inns[s["innings_no"] - 1].team for s in st if s["runs"] == top and s["wicket"] == int(g[3])}
            look.eq("the biggest stand", (N(g[1]), g[5] in side), (top, True))
            if g[6]:
                look.text("the biggest stand: of their runs", g[6], per(top, sum(x.runs for x in m.inns if x.team == g[5]), 100), 0)
    for nth, d in (got.get("two_sides") or {}).items():
        two = [x for x in m.inns if x.nth == int(nth)]
        outs = [(b.runs, b.player, x.team) for x in two for b in x.bat if b.out]
        fell = d["fell"]["best"]
        if outs:
            top = max(outs)[0]
            g = re.match(r"(.+), out for (\d+) \((.+?)\), (.+)$", fell)
            look.eq(f"innings {nth}: out highest", bool(g) and (int(g[2]), g[1], g[4]) in [z for z in outs if z[0] == top], True)
            if g:
                b = next(b for x in two for b in x.bat if b.player == g[1] and x.team == g[4] and b.out)
                look.eq(f"innings {nth}: how they were out", g[3], way(b) or g[3])
        else:
            look.eq(f"innings {nth}: nobody out", fell, "nobody was out")
        if len(two) == 2 and all(played(x) for x in two):
            a, b = two
            at = [dict(x.falls) for x in two]
            gaps = {w: at[0][w] - at[1][w] for w in set(at[0]) & set(at[1])}
            race = d["race"]["best"]
            g = re.match(r"(.+) were ([\d,]+) runs? ahead at (\d+) down, the widest gap", race)
            wide = max((abs(v) for v in gaps.values()), default=0)
            if wide:
                look.eq(f"innings {nth}: the widest gap", g and N(g[2]), wide)
                if g:
                    v = gaps[int(g[3])]
                    look.eq(f"innings {nth}: who was ahead", (abs(v), g[1]), (wide, a.team if v > 0 else b.team))
            else:
                look.eq(f"innings {nth}: never apart", race.startswith("never apart"), True)
            g = re.search(r"; (.+) finished on (\S+)(?: declared| all out)?, (.+) on (\S+)(?: declared| all out)?$", race)
            fin = lambda x: (x.team, f"{x.runs:,}" if x.all_out else f"{x.runs:,}/{x.wkts}")      # noqa: E731
            look.eq(f"innings {nth}: where they finished", g and {(g[1], g[2].rstrip("d")), (g[3], g[4].rstrip("d"))}, {fin(a), fin(b)})

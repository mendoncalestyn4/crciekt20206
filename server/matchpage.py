"""The Matches section's numbers: finding a match, the best games (the match excitement rating), and one match in
full (the summary, the report and its excitement, the win chance through the match, wicket by wicket, the scorecard,
your side's best and worst, your notes).

Every number comes from the engine; this module only picks and arranges them, with the same words as the current
site's Matches page (views/match.py)."""

from __future__ import annotations

import math
import re

import pandas as pd

from ccstats import excitement as X
from ccstats.absent import Absent
from ccstats import extras as E
from ccstats import chapters as CH
from ccstats import partnerships as PT
from ccstats import whobatted as WB
from ccstats import teamreport as TR
from ccstats import winprob as W
from ccstats.competitions import shown_name, with_stage
from ccstats.stats import begun, begun_in, KIND, counted, ordinal, poss
from ccstats.competitions import ordered as in_order, section_rank

from . import styleguide as SG
from .cache import kept
from ccstats.bygroup import of_match
from ccstats.stats import on_day

BEST = 15


def tenths(parts: list[float], total: float) -> list[float]:
    """The parts said in tenths that add up to the total as it's said: 1.0, 2.7, 0.8 and 1.0 make 5.6 (they were 1.0, 2.7, 0.82 and 1.0: 5.5, 30 December). A rating held at 10
    has more in its parts. Worked out here, once: the list said the finish gave 2.6 and the words under it 2.7 (31 December)."""
    parts = [float(x) for x in parts]
    want, low = round(float(total) * 10), [math.floor(x * 10 + 1e-9) for x in parts]
    left = want - sum(low)
    if not 0 <= left <= len(parts):
        return [round(x, 1) for x in parts]
    up = set(sorted(range(len(parts)), key=lambda i: -(parts[i] * 10 - low[i]))[:left])
    return [(x + (i in up)) / 10 for i, x in enumerate(low)]


def name_of(r) -> str:
    """'ODI World Cup · Final' or 'ODIs'."""
    return with_stage(shown_name(r.section, r.event), r.stage)


def label(r) -> str:
    """'05 Jan 2029 · Mumbai CC v Sikkim · Vijay Hazare Trophy · Mumbai CC won by 1 wicket'."""
    return f"{on_day(r.date)} · {r.home} v {r.away} · {name_of(r)} · {r.result}"


CHECKS = ("the batting runs and extras add up to the total", "the extras to their parts", "the bowlers' runs, overs and "
          "wickets to the innings", "every dismissal to the wickets", "the fall of wickets (in order, never above the "
          "total)", "the result and margin to the scores", "no impossible figure (more than 6 a ball, a bowler past "
          "the limit, more than 10 wickets)", "who played (eleven names a side, the same eleven in both innings, every bowler "
          "one of them)")


def checked(career, match_id: str) -> dict:
    """The "checked ✓" mark (your pick of 14 November): every sum on the scorecard checked against the others when it
    was read; `problems` lists any that didn't add up (shown on the match, and in Settings, Problems)."""
    p = career.problems
    mine = list(p[p.match_id == match_id].problem) if len(p) else []
    return dict(ok=not mine, problems=mine, checks=list(CHECKS), unclear=bowler_unclear(career, match_id))


def bowler_unclear(career, match_id: str) -> list[str]:
    """Wickets the card can't credit to one bowler (your pick of 14 November: a shortened name must match exactly one
    player or be flagged): 'b Jansen' with D Jansen and M Jansen both bowling and both taking wickets.
    One line for each pair of bowlers, naming every wicket it covers, in batting order."""
    b = career.batting[(career.batting.match_id == match_id) & career.batting.bowler.str.contains(" or ", na=False)]
    by: dict = {}
    for r in b.itertuples():
        by.setdefault(r.bowler, []).append(r.player)
    return [f"the card doesn't say whether {who} took {'it' if len(p) == 1 else 'them'} ({', '.join(p)}): each one's "
            "own figures are right; who got whom leaves it out" for who, p in by.items()]


def ticked_of(career, section: str) -> list[str]:
    """The competitions ticked ("Tests|ODIs", your answer of 17 November: tick any, counted together) in the agreed
    order; "All sections" (or nothing that's here) is every one."""
    m = career.matches
    every = in_order(m, m.section.unique())
    asked = set(section.split("|")) if section and section != "All sections" else set()
    return [s for s in every if s in asked] or every


def finder(career, section: str = "", team: str = "", mine: list[str] | None = None) -> dict:
    """The choices (every section; the teams in those ticked) and the matches they leave, newest first. With no
    section asked for, the one your team played in last."""
    m = career.matches.sort_values(["date", "match_id"], ascending=False)
    sections = in_order(m, m.section.unique())   # the agreed order
    if not section:
        played = m[m.home.isin(mine or []) | m.away.isin(mine or [])]
        section = played.section.iloc[0] if len(played) else "All sections"
    ticked = ticked_of(career, section)
    # every competition ticked (or none in the career yet) is "All sections"
    section = "All sections" if not ticked or (len(ticked) == len(sections) and len(sections) > 1) else "|".join(ticked)
    pool = m[m.section.isin(ticked)]
    teams = sorted(set(pool.home) | set(pool.away))
    if team and team != "All teams":
        pool = pool[(pool.home == team) | (pool.away == team)]
    # our score v theirs: the team's latest matches in the competitions ticked; several are shown together, each
    # competition's averages and highest total on their own (formats are never mixed in an average)
    scores = None
    if team and team != "All teams" and len(pool):
        rs = SG.in_played_order(career, SG.results(career, team, pool.match_id))[-14:]
        scores = dict(results=rs, summary=SG.scores(rs, team, rank=section_rank(career.matches)), team=team)
    bad = set(career.problems.match_id) if len(career.problems) else set()   # any sum that didn't add up
    return dict(section=section, ticked=ticked, name=" + ".join(ticked) if section != "All sections" else "every competition",
                team=team or "All teams", sections=["All sections"] + sections,
                teams=["All teams"] + teams, scores=scores,
                matches=[dict(id=r.match_id, label=label(r), date=SG.clean(r.date), home=r.home, away=r.away,
                              section=r.section, event=r.event, name=name_of(r), result=r.result,
                              checked=r.match_id not in bad) for r in pool.itertuples()])


def ratings(career, section: str) -> pd.DataFrame:
    """Every match's excitement rating in a section (kept: a few seconds for a big section)."""
    ids = career.matches[career.matches.section == section].match_id
    # kept under the section's own matches and the ones the win chance is learnt from (new matches elsewhere never rate it again until the career has grown
    # by a tenth: keep.lessons), on disk too, across updates that don't change how the rating is worked out
    from ccstats import keep as KEEP
    return kept(career, ("excitement", section),
                lambda: KEEP.by_matches(career, "excitement", ids, lambda: X.rate(career, ids),
                                        ("ccstats.excitement", "ccstats.competitions"),
                                        extra=(section, KEEP.learnt(career), KEEP.learnt_there(career, section), X.weighing(career, section) if len(ids) else 1.0)))


def best_games(career, section: str, team: str = "", top: int = BEST) -> dict:
    """The most exciting matches: in a section (ranked within it), or in every section; one team's if one is picked
    (its best `top`, not the section's best that it happened to play in)."""
    ticked = ticked_of(career, section)   # each match ranked within its own competition
    d = pd.concat([ratings(career, s) for s in ticked], ignore_index=True) if ticked else pd.DataFrame(columns=X.RATING_COLUMNS)
    if team and team != "All teams":
        d = d[(d.home == team) | (d.away == team)]
    d = d.sort_values(["rating", "date"], ascending=[False, False]).head(top)
    meta = career.matches.set_index("match_id")
    return dict(section=section, team=team or "All teams", rows=[SG.clean(dict(
        id=r.match_id, rating=r.rating, rank=r.rank, of=r.of, home=r.home, away=r.away, date=r.date,
        section=r.section, event=meta.event[r.match_id], name=name_of(meta.loc[r.match_id]),
        result=r.result, why=r.why, finish=r.finish, twists=r.twists, comeback=r.comeback, stakes=r.stakes, show=r.show,
        shock=r.shock))
        for r in d.itertuples()])


def _lead(career, row, kind: str) -> str:
    """A multi-day game's first-innings lead and what such a lead has been worth here (round 8, idea 12)."""
    if kind != "multi":
        return ""
    from ccstats import bigpicture as BP
    inn = begun(of_match(career, "innings", row.match_id))              # (a side that never batted gives nobody a lead)
    a, b = inn[inn.innings_no == 1], inn[inn.innings_no == 2]
    if a.empty or b.empty or a.team.iloc[0] == b.team.iloc[0] or a.runs.iloc[0] == b.runs.iloc[0]:
        return ""
    first, second = a.iloc[0], b.iloc[0]
    team, lead = (first.team, int(first.runs - second.runs)) if first.runs > second.runs else (second.team, int(second.runs - first.runs))
    ids = career.matches[career.matches.section == row.section].match_id
    return kept(career, ("lead_line", row.section, team, lead), lambda: BP.lead_line(career, ids, lead, team))


def _apart(r) -> str:
    """The totals' difference from a rain game's note, never "differ by -22" (a card read before 25 December has it so): the side that lost made more."""
    said = r.margin_note.split(";", 1)[-1].strip().rstrip(".")
    less = re.search(r"the totals differ by (-\d+|0)$", said)
    return said if not less else "the totals are level" if less[1] == "0" else f"{r.loser} made {less[1][1:]} more"


def _rain(r, washed: bool = False) -> str:
    """Why a rain game looks odd, as the old site says it."""
    if not bool(r.rain):
        return ""
    if r.result_type == "no result":
        why = "Abandoned because of rain: it counts as no result, and it's left out of net run rate."
    elif str(r.margin_note).startswith("Rain-affected"):
        why = (f"Shortened by rain and decided by the rain rule (DLS), so the margin isn't the difference in the "
               f"totals: {_apart(r)}.")
    else:
        why = "Shortened by rain: the sides didn't get their full overs."
    return (f"{why} Games like this aren't used for par scores, \"Is this total enough?\", lowest total defended or the "
            "win chances of other games" + ("; not a ball was bowled, so nobody played in it." if washed else "; the players' runs and wickets count as normal."))


def _usual_first(career, section: str) -> float | None:
    """The usual total of a first innings in a competition (games cut by rain left out)."""
    def make():
        m = career.matches
        ids = set(m.match_id[(m.section == section) & ~m.rain.fillna(False).astype(bool)])
        first = begun_in(career)
        first = first[(first.innings_no == 1) & first.match_id.isin(ids)]
        return float(first.runs.mean()) if len(first) else None
    return kept(career, ("usual first innings", section), make)


def _win_chance(career, row, line, kind: str, inns=None, bat=None, bowl=None) -> dict | None:
    if len(line) <= 1:
        return None
    multi = kind == "multi"
    t1, t2 = line.attrs["team1"], line.attrs["team2"]
    pts = W.line_points(line, row.result, multi)
    starts = [i for i, lab in enumerate(line.label) if lab.startswith("Start of innings") and i]
    sw, low = W.biggest_swing(line, multi), W.lowest_for_winner(line)
    shows = (f"The biggest swing came {sw['where']}: {poss(t1)} chance went from {sw['before']:.0f}% to "
             f"{sw['after']:.0f}%." if sw else "")
    if low:
        shows += f" The winner's lowest point was {low[0]:.0f}% at {W.point_words(low[1])}."
    if line.attrs.get("rain"):
        shows += " This game was cut by rain and the card doesn't say how many overs the chase had, so its chances are rough."
    return dict(team1=t1, team2=t2, multi=multi, starts=starts,
                points=[SG.clean(dict(label=p.label, W=p.W, D=(p.D + (p.T if pd.notna(p.T) else 0)) if multi else p.D,
                                      L=p.L, note=p.note, v=v, at=at))
                        for p, v, at in zip(pts.itertuples(), CH.share(pts, multi), _at(line, inns, len(pts)))],
                # the match in chapters (the owner's pick of 22 December: the tug of war and the chapters in one chart)
                chapters=[SG.clean(c) for c in CH.chapters(pts, line, inns, PT.stands(career, [row.match_id]), bat, bowl, row, kind,
                                                           sw["at"] if sw else "", _usual_first(career, row.section))] if inns is not None else [],
                shows=shows,
                is_=(f"{poss(t1)} chance of winning" + (" (a draw counting as half a win)" if multi else "") + " at the start of each "
                     "innings and after every wicket, by the runs, the wickets in hand and " + ("the overs left" if multi else "the target") + ", cut into the match's chapters."),
                best_label="Biggest swing",
                best=f"{sw['where']}, {poss(t1)} chance from {sw['before']:.0f}% to {sw['after']:.0f}%" if sw else "none: it never moved",
                for_=("Shows how the game swung. Each point weighs up what the wickets in hand usually still add against " + (
                          "how far ahead or behind the side was and the overs left in the match" if multi else "the usual total for the side batting first, and against what was needed in the chase")
                      + f", learnt from every finished match in {row.section} and never from this match's own result. The scorecards don't print the overs at a wicket, so "
                      + ("the innings is taken at a steady rate" if multi else "it can't tell a quick start from a slow one") + ". The last point is the result."))


def _at(line, inns, n: int) -> list[str]:
    """Each point of the win-chance line in a few letters: the score at a wicket, an innings' closing score where it
    ends (the next one's start is the same moment), "start" and "result"."""
    closed = {} if inns is None else {int(r.innings_no): f"{int(r.runs):,}" if r.all_out else f"{int(r.runs):,}/{int(r.wickets)}"
                                      for r in inns.itertuples()}
    out = []
    for no, wk, sc in zip(line.innings_no, line.wickets, line.score):
        out.append(("start" if no == 1 else closed.get(int(no) - 1, "start")) if wk == 0 else
                   f"{int(sc)}" if wk == 10 else f"{int(sc)}/{int(wk)}")
    return out + ["result"] * (n - len(out))


def _two_sides(card: dict) -> dict:
    """The lines under the charts that put both sides' innings beside each other (22 December: partnerships face to face,
    the race, how they got out), for each round of innings: the 1st innings of both sides, then the 2nd."""
    cards = card["cards"]
    if not cards:
        return {}
    first = cards[0]["team"]
    out: dict = {}
    began = lambda c: bool(c["balls"] or c["runs"] or c["wickets"])   # noqa: E731  (an abandoned game lists 0/0, 0 overs)
    for n in sorted({int(c.get("team_innings") or 1) for c in cards}):
        here = sorted((c for c in cards if int(c.get("team_innings") or 1) == n), key=lambda c: c["team"] != first)
        two = [c for c in here if began(c)]
        never = "".join(f"; {c['team']} never got to bat" for c in here if not began(c)) if two else ""
        st = {c["team"]: {x["wicket"]: x for x in card["stands"] if x["innings_no"] == c["innings_no"]} for c in two}
        name = [c["team"] for c in two]
        big = max(((x["runs"], -x["wicket"], t, x) for t in name for x in st[t].values()), key=lambda q: q[:2], default=None)
        won = {t: 0 for t in name}
        both = 0
        gap = None
        if len(two) == 2:
            a, b = st[name[0]], st[name[1]]
            both = len(set(a) & set(b))
            for w in set(a) & set(b):
                if a[w]["runs"] != b[w]["runs"]:
                    won[name[0] if a[w]["runs"] > b[w]["runs"] else name[1]] += 1
            falls = [{x["wicket"]: x["end"] for x in s.values() if not x["unbroken"]} for s in (a, b)]
            for w in sorted(set(falls[0]) & set(falls[1])):
                d = falls[0][w] - falls[1][w]
                if d and (gap is None or abs(d) > abs(gap[1])):
                    gap = (w, d)
        said_big = (f"{big[3]['runs']}{'*' if big[3]['unbroken'] else ''} for the {ordinal(big[3]['wicket'])} wicket"
                    + (f" ({big[3]['who']})" if big[3].get("who") else "") + f", {big[2]}") if big else ""
        if both:
            x, y = name
            face = (f"level, {won[x]} each" if won[x] == won[y] else
                    f"{x if won[x] > won[y] else y} won {'the one partnership' if both == 1 else f'{max(won.values())} of the {both} partnerships'} both sides had")
            face += f"; the biggest was {said_big}"
        else:
            face = f"the biggest was {said_big}{never}" if big else "not a ball was bowled"
        race = "not a ball was bowled"
        if len(two) == 2:
            race = (f"{name[0] if gap[1] > 0 else name[1]} were {abs(gap[1]):,} run{'' if abs(gap[1]) == 1 else 's'} ahead at "
                    f"{gap[0]} down, the widest gap" if gap else "never apart at the same number of wickets down")
            race += f"; {name[0]} finished on {two[0]['total_text']}, {name[1]} on {two[1]['total_text']}"
        elif two:
            race = f"{name[0]} finished on {two[0]['total_text']}{never}"
        outs = [(b_["runs"], c["team"], b_) for c in two for b_ in c["bat"] if b_["out"]]
        top = max(outs, key=lambda q: q[0], default=None)
        fell = f"{top[2]['player']}, out for {top[0]} ({top[2]['how_out']}), {top[1]}" if top else "nobody was out"
        out[n] = dict(
            face=SG.lines("Each wicket's partnership for both sides, side by side; the bigger one of the two has the ★.", face,
                          "Shows who won the batting pair by pair, and which stand made the difference.", "What it shows"),
            race=SG.lines("Both sides' score at the fall of each wicket on one chart, with the usual score there.", race,
                          "Shows who was ahead with the same wickets down, and where the innings pulled away.", "What it shows"),
            fell=SG.lines("Inside, how each side's wickets fell; outside, every batter who got out, reaching out as far as the runs "
                          "they had made.", fell,
                          "Shows which wickets mattered, who took them and how.", "Biggest wicket"))
    return out


def _wickets(career, mid: str, row, inns: pd.DataFrame) -> dict:
    """Wicket by wicket: every innings as a climbing line, a dot a wicket (the score at the fall, the stand, who was in),
    the par (the usual score at each wicket in the section) and the biggest stand."""
    st = PT.stands(career, [mid])
    out = []
    for r in inns.itertuples():
        s = st[st.innings_no == r.innings_no].sort_values("wicket", kind="stable")
        steps = [dict(wicket=int(x.wicket), score=int(x.end), start=int(x.start), stand=int(x.runs),
                      unbroken=bool(x.unbroken), batters=[x.batter1, x.batter2] if x.known else [], **w)
                 for x, w in zip(s.itertuples(), WB.name_stands(career, s))]
        total = f"{r.runs:,}" if r.all_out else f"{r.runs:,}/{r.wickets}"
        out.append(dict(innings_no=int(r.innings_no), team=r.team, total=total, all_out=bool(r.all_out),
                        label=f"{r.team} {total}" + (" (2nd inns)" if r.team_innings == 2 else ""), steps=steps))
    sec_ids = career.matches[career.matches.section == row.section].match_id
    par = None
    if len(sec_ids) >= 5:
        p = E.par_by_wicket(career, sec_ids)
        n_inns = int(begun_in(career).match_id.isin(sec_ids).sum())
        p = p[p.innings >= 0.3 * n_inns]   # later wickets fall in too few innings for a fair par
        par = [dict(wicket=int(w), par=float(v), innings=int(n)) for w, v, n in zip(p.wicket, p.par, p.innings)]
    big = best = ""
    if len(st):
        b = st.sort_values("runs", ascending=False, kind="stable").iloc[0]
        n = int(b.wicket)
        who = f" by {b.batter1} and {b.batter2}" if b.known else ""
        tot = of_match(career, "innings", mid, team=b.team).runs.sum()
        big = (f"The biggest stand was {b.runs}{'*' if b.unbroken else ''} for the {n}{PT.suffix(n)} wicket{who} for "
               f"{b.team}, {b.runs / max(tot, 1) * 100:.0f}% of their runs in the match.")
        best = f"{b.runs}{'*' if b.unbroken else ''} for the {n}{PT.suffix(n)} wicket{who} ({b.team})"
    return dict(innings=out, par=par, section=row.section, shows=big,
                is_="Every innings as a line climbing from the score at one wicket to the score at the next.", best_label="Biggest stand", best=best,
                for_="Shows how each innings was built and where it fell apart, wicket by wicket.")


def _extras_text(r) -> str:
    parts = [f"{k} {int(v)}" for k, v in (("b", r.byes), ("lb", r.leg_byes), ("w", r.wides), ("nb", r.no_balls)) if v]
    return f"Extras {int(r.extras)}" + (f" ({', '.join(parts)})" if parts else "")


def _blame(career, match_id: str, mine: list[str]) -> dict | None:
    """What was behind the result, the batting or the bowling (round 9); never stops the page."""
    from . import round9 as R9
    try:
        return R9.match_blame(career, match_id, mine)
    except Exception as e:  # noqa: BLE001
        return dict(none=f"Couldn't be worked out ({type(e).__name__}: {e})")


def page(career, match_id: str, mine: list[str], notes: dict) -> dict:
    """One match in full."""
    meta = career.matches.set_index("match_id")
    if match_id not in meta.index:
        raise Absent(match_id)
    row = of_match(career, "matches", match_id).iloc[0]
    inns = of_match(career, "innings", match_id).sort_values("innings_no", kind="stable")
    card = SG.scorecard(career, match_id)
    # each innings as the scorecard prints it: its length, extras, total, and whether it followed on
    first_team = inns.team.iloc[0] if len(inns) else ""
    for c, r in zip(card["cards"], inns.itertuples()):
        tot = f"{r.runs:,} all out" if r.all_out else f"{r.runs:,}/{r.wickets}{' declared' if r.declared else ''}"
        length = counted(r.balls, "ball") if r.counted_in_balls else f"{c['overs']} over{'' if str(c['overs']) == '1' else 's'}"
        c.update(team_innings=int(r.team_innings), length=length, total_text=tot, extras_text=_extras_text(r),
                 counted_in_balls=bool(r.counted_in_balls),
                 followed_on=bool(r.team_innings == 2 and r.innings_no == 3 and r.team != first_team),
                 how_fell={str(k): int(v) for k, v in career.batting[(career.batting.match_id == match_id)
                           & (career.batting.innings_no == r.innings_no) & career.batting.out]
                           .how_out.value_counts().items()})
    series = (f" · Match {int(row.series_match_no)}" + (f" of {int(row.series_length)}" if pd.notna(row.series_length) else "")
              if pd.notna(row.series_match_no) else "")
    # the report, with the turning point from the win chance
    kind = KIND.get(row.format, "t20")
    line = W.match_line(career, match_id)
    rt = ratings(career, row.section).set_index("match_id")
    ex = None
    if match_id in rt.index:
        x = rt.loc[match_id]
        ex = SG.clean(dict(rating=x.rating, rank=x["rank"], of=x["of"], why=x.why, start=X.START, finish=x.finish, twists=x.twists,
                           comeback=x.comeback, stakes=x.stakes, show=x.show, shock=x.shock,
                           whys=[str(q or "") for q in x.whys], usual=float(rt.rating.mean())))
        # the part that added the most to the rating (its own points, as the rating adds them up)
        ex["tenths"] = tenths([X.START, x.finish, x.twists, x.comeback, x.stakes, x.show, x.shock], x.rating)
        parts = list(zip(("The finish", "Twists and turns", "A comeback", "The stakes", "Big moments", "A shock result"), ex["tenths"][1:]))
        ex["lines"] = SG.lines(f"How exciting the match was, out of 10, against every other in {row.section}, and what each of "
                               "its six parts gave.",
                               SG.best_line([(k, v) for k, v in parts], fmt=lambda v: f"{v:.1f} of the {x.rating:.1f}",
                                            minimum=lambda _, v: v > 0) or "nothing stood out",
                               "Finds the games worth reliving, and says what made them.", "Counted most")
    bat = of_match(career, "batting", match_id, did_bat=True)
    bowl = of_match(career, "bowling", match_id)
    top_bat = bat.sort_values(["runs", "balls"], ascending=[False, True]).head(3)
    top_bowl = bowl.assign(k=bowl.wickets * 1000 - bowl.runs).sort_values("k", ascending=False, kind="stable").head(3)
    sides = []
    for side in [t for t in mine if t in (row.home, row.away)]:
        c = TR.match_card(career, match_id, side)
        if c:
            sides.append(dict(team=side, best=[dict(player=p, figures=f) for p, f, _ in c["best"]],
                              worst=[dict(player=p, figures=f) for p, f, _ in c["worst"]]))
    plans = []
    for side in [t for t in mine if t in (row.home, row.away)]:
        try:   # how the plan went (15 December): the match plan as it was before this match, against what happened
            from ccstats import matchplan as MPL
            from .cache import aim_fits
            pv = kept(career, ("plan_review", match_id, side), lambda s_=side: MPL.plan_review(career, match_id, s_, aim_fits(career)))
        except Exception as e:  # noqa: BLE001 - never stops the match page
            pv = dict(team=side, none=f"Couldn't be worked out ({type(e).__name__}: {e})")
        if pv:
            plans.append(pv)
    return SG.clean(dict(
        blame=_blame(career, match_id, mine), plans=plans, two_sides={str(k): v for k, v in _two_sides(card).items()},
        id=match_id, kicker=f"{name_of(row)}{series} · {on_day(row.date)}", name=name_of(row), series=series.strip(" ·"),
        date=row.date, section=row.section, event=row.event, stage=row.stage or "", home=row.home, away=row.away,
        home_score=SG.score_of(career, match_id, row.home), away_score=SG.score_of(career, match_id, row.away),
        result=row.result + (f" (super over: {row.super_over})" if row.super_over else ""),
        player_of_match=row.player_of_match or "", rain=_rain(row, top_bat.empty and top_bowl.empty), source=row.source, lead=_lead(career, row, kind),
        checked=checked(career, match_id),
        corrected=list(career.corrections[career.corrections.match_id == match_id].correction)
        if hasattr(career, "corrections") else [],
        guessed=list(career.guesses[career.guesses.match_id == match_id].guess) if hasattr(career, "guesses") else [],
        note=notes.get(row.source, ""), match=card, report=W.match_report(career, match_id, line), excitement=ex,
        win=_win_chance(career, row, line, kind, inns, bat, bowl), wickets=_wickets(career, match_id, row, inns), sides=sides,
        top_scores=[dict(player=r.player, team=r.team, score=f"{r.runs}{'' if r.out else '*'}", balls=int(r.balls))
                    for r in top_bat.itertuples()],
        best_bowling=[dict(player=r.player, team=r.team, figures=f"{r.wickets}/{r.runs}",
                           overs=counted(r.balls, "ball") if r.counted_in_balls else SG.overs(r.balls))
                      for r in top_bowl.itertuples()]))

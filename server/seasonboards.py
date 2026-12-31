"""The season's boards and the road ahead (the owner's picks of 30 December, design/chart-ideas/README.md): a scoreboard for each format (57C, My team), every match a
ball (57A, A side up close), every series left, month by month (58A, Fixtures), and the games left as easy, even and hard (58D, A side up close). The chances are
planning.py's, the very ones "The season ahead" and Opponent preview give."""

from __future__ import annotations

import pandas as pd

from ccstats import ahead as AH
from ccstats import fixtures as FX
from ccstats import planning as PLN
from ccstats import seasonal as SN
from ccstats.stats import FORMAT_GAME, counted, win_pct
from ccstats.teamplay import wdl

from . import styleguide as SG
from .teampage import called, ids_of, in_order, seasons_of

SEASONS = 12           # seasons with every match a ball, when they're all asked for
ENOUGH = 3             # matches with a result in both seasons before one is said to be ahead of the other


def record(rs: list[dict]) -> dict:
    """Won, drawn, lost and the rest of some results (styleguide.results), in the site's own way of writing it, with the share won."""
    n = lambda o: sum(r["outcome"] == o for r in rs)   # noqa: E731
    d = dict(won=n("W"), drawn=n("D"), lost=n("L"), tied=n("T"), no_result=n("NR"))
    p = win_pct(d["won"], d["lost"], d["drawn"])
    return dict(d, played=len(rs), other=d["tied"] + d["no_result"], pct=float(p) if p == p else None, said=wdl(d))


def games(fmt: str, n: int) -> str:
    """"3 T20Is", "1 Test", "4 one-day games"."""
    return counted(n, FORMAT_GAME.get(fmt, fmt))


def to_come(career, team: str, sched: list | None) -> pd.DataFrame:
    """The side's matches still to come in your schedule with the chance of each result (planning.coming); none without a schedule."""
    if not any(f.get("team") == team for f in sched or []):
        return pd.DataFrame(columns=["format", "opponent", "venue", "anchor", "win", "draw", "lose", "known", "series", "section"])
    return PLN.coming(career, FX.tracked(career, sched, (team,)), team)


def of_year(d: pd.DataFrame, y: int, career) -> pd.DataFrame:
    """Those of an April-to-March year (one with no month yet belongs to the year being played)."""
    return PLN.in_season(d, pd.Timestamp(year=y, month=4, day=1), pd.Timestamp(year=y + 1, month=4, day=1), career.matches.date.max())


def in_competition(d: pd.DataFrame, career, section: str, season: str) -> pd.DataFrame:
    """Those of a competition's own season: a year of international cricket, or the edition of a league being played (as in ahead.left)."""
    m = career.matches[career.matches.section == section]
    d = d[d.section == section]
    if d.empty or m.empty or season != max(map(str, m.season.unique())):
        return d.iloc[:0]
    undated = d.anchor.map(lambda x: pd.isna(x) or x.year >= 2200).astype(bool)
    if m.level.iloc[0] == "International" and season[:4].isdigit():
        return d[undated | (d.anchor.dt.year == int(season[:4]))]
    return d[undated | (d.anchor <= m.date[m.season.astype(str) == season].max() + AH.SOON)]


# --------------------------------------------------------------------------- 57C · a scoreboard for each format
def boards(career, team: str, cal: dict, sched: list | None, only: list[str]) -> dict:
    """The season (April to March, `cal`: styleguide.calendar) as a board for each competition: won, drawn, lost, how many are left in your schedule, the share won and
    where last season ended. A competition still to come has its board already. `only`: the ones ticked."""
    y, year = cal["year"], SN.april_of(career)
    rs, every = cal["results"], SG.results(career, team)
    was = [r for r in every if year[r["id"]] == y - 1 and (not only or r["section"] in set(only))]
    left = of_year(to_come(career, team, sched), y, career)
    left = left[left.section.isin(set(only))] if only else left
    secs = in_order(career.matches, list({r["section"] for r in rs} | set(left.section) - {""}))
    rows = []
    for s in secs:
        now, before = record([r for r in rs if r["section"] == s]), record([r for r in was if r["section"] == s])
        rows.append(dict(section=s, **now, left=int((left.section == s).sum()), last=before if before["played"] else None))
    both = [r for r in rows if r["last"] and r["pct"] is not None and r["last"]["pct"] is not None and r["won"] + r["lost"] + r["drawn"] >= ENOUGH and r["last"]["won"] + r["last"]["lost"] + r["last"]["drawn"] >= ENOUGH]
    far = max(both, key=lambda r: abs(round(r["pct"]) - round(r["last"]["pct"])), default=None)
    tell = []
    if far and abs(round(far["pct"]) - round(far["last"]["pct"])) >= 5:
        up = far["pct"] > far["last"]["pct"]
        tell.append(f"{'Furthest ahead of' if up else 'Furthest behind'} last season{' in ' + far['section'] if len(rows) > 1 else ''}: {far['pct']:.0f}% won, {far['last']['pct']:.0f}% then.")
    elif far:
        tell.append(f"About as good as last season{' in ' + far['section'] if len(both) == 1 and len(rows) > 1 else ''}.")
    if sum(r["left"] for r in rows):
        tell.append("Still to come this season: " + SG.listed([f"{r['left']} in {r['section']}" for r in rows if r["left"]]) + ".")
    whole, last = record(rs), record(was)
    return dict(rows=rows, **whole, last=last if last["played"] else None, label=f"{y}–{str(y + 1)[-2:]}", before=f"{y - 1}–{str(y)[-2:]}", left=int(len(left)), tell=" ".join(tell))


# --------------------------------------------------------------------------- 57A · every match a ball
def balls(career, ticked: list[str], team: str, season: str, sched: list | None) -> dict | None:
    """Every match of a season as a ball, competition by competition, with the ones your schedule still has, and where that is heading. With every season asked for,
    a row for each season instead."""
    m, seasons = career.matches, seasons_of(career, "|".join(ticked), team)
    if not seasons:
        return None
    several, every = len(ticked) > 1, season == "all"
    coming = to_come(career, team, sched)
    new = seasons[0]

    def left(sec: str) -> pd.DataFrame:
        """What's still to come in the newest season."""
        if several:
            d = of_year(coming, int(new[:4]), career)
            return d[d.section == sec]
        return in_competition(coming, career, sec, new)
    done = lambda s: list(reversed(SG.results(career, team, m.match_id[m.match_id.isin(set(ids_of(career, ticked, s)))])))   # noqa: E731
    ball = lambda r: dict(o=r["outcome"], opp=r["opp"], id=r["id"], date=r["date"], section=r["section"])   # noqa: E731
    more = lambda d: [dict(o="", opp=r.opponent, section=r.section, win=float(r.win)) for r in d.itertuples()]   # noqa: E731
    rows, now = [], []
    if every:
        soon = pd.concat([left(s) for s in ticked]).sort_values("anchor", kind="stable") if len(coming) else coming
        for s in seasons[:SEASONS]:
            rs = SG.in_played_order(career, done(s))
            rows.append(dict(name=s, balls=[ball(r) for r in rs] + (more(soon) if s == new else []), **record(rs)))
        now = SG.in_played_order(career, done(new))
    else:
        soon = pd.concat([left(s) for s in ticked]) if season == new and len(coming) else coming.iloc[:0]
        now = SG.in_played_order(career, done(season))
        for s in ticked:
            rs, d = [r for r in now if r["section"] == s], soon[soon.section == s]
            if rs or len(d):
                rows.append(dict(name=s, balls=[ball(r) for r in rs] + more(d), **record(rs)))
    if not rows:
        return None
    rec, n = record(now), int(len(soon))
    head = dict(won=rec["won"] + float(soon.win.sum()) / 100, drawn=rec["drawn"] + float(soon.draw.sum()) / 100, lost=rec["lost"] + float(soon.lose.sum()) / 100) if n else None
    if head:
        head["said"] = wdl(dict(won=round(head["won"]), drawn=round(head["drawn"]), lost=round(head["lost"]), tied=0, no_result=0))
    best = max((r for r in rows if r["pct"] is not None and r["won"]), key=lambda r: (r["pct"], r["won"]), default=None)
    run = _now(now)
    where = called(career, ticked)
    tell = f"{'Now: won' if every else 'Won'} {rec['won']} of {rec['played']}{run}." if rec["played"] else "Nothing played yet."
    if head:
        tell += f" {counted(n, 'match')} left, and on their chances {team} finish near {head['said']}."
    return dict(rows=rows, every=every, now=dict(rec, name=new if every else season), head=head, left=n, more=max(0, len(seasons) - SEASONS) if every else 0, tell=tell, **SG.lines(
        f"A ball for every match {team} played in {where}{'' if every else f' in {season}'}, in the order played: W won, L lost, D drawn{', and a row for each season' if every else ''}. The outlines are the matches still to come in your schedule.",
        f"{best['name']}, {best['pct']:.0f}% won ({wdl(dict(best, tied=0, no_result=0))})" if best else "no win yet",
        "How the season went match by match, where the good and bad spells were, and where it's heading.", best_label="Best season" if every else "Best"))


def _now(rs: list[dict]) -> str:
    """", but lost the last 3" or ", and won the last 4": the run a season is on, three or more."""
    o = [r["outcome"] for r in rs if r["outcome"] != "NR"]
    n = next((k for k, x in enumerate(reversed(o)) if x != o[-1]), len(o)) if o else 0
    if n < 3 or o[-1] not in "WL" or n == len(rs):
        return ""
    good = win_pct(o.count("W"), o.count("L"), o.count("D")) >= 50
    return f", {'and' if good == (o[-1] == 'W') else 'but'} {'won' if o[-1] == 'W' else 'lost'} the last {n}"


# --------------------------------------------------------------------------- 58A · the road ahead, 58D · easy, even, hard
def series_left(d: pd.DataFrame, ch: pd.DataFrame) -> list[dict]:
    """The series and tournaments of the matches to come (`d`: planning.coming's rows of the season; `ch`: planning.chances', for how each date is said), soonest first."""
    out = []
    for (name, opp, fmt), g in d.groupby(["series", "opponent", "format"], sort=False):
        c = ch[(ch.series == name) & (ch.opponent == opp) & (ch.format == fmt)] if opp else ch.iloc[:0]
        dated = g.anchor.map(lambda x: pd.notna(x) and x.year < 2200).astype(bool)
        first = g.anchor[dated].min() if dated.any() else None
        days = [w for w in c.when if any(ch_.isdigit() for ch_ in w[:8]) and not w[-4:].isdigit()]               # ("16 Jan", "about 31 Jan"; not "Jan 2030")
        days = [w.lstrip("0").replace("about 0", "about ") for w in days]
        when = "" if not days else days[0] if days[0] == days[-1] else f"{days[0]} to {days[-1]}"
        win, draw, lose = (float(g[k].mean()) for k in ("win", "draw", "lose"))
        out.append(dict(opponent=opp, name=name.split(" · ")[0].strip() if not opp else opp, games=games(fmt, len(g)), n=int(len(g)), format=fmt, when=when.replace("about ", "") if when.count("about") == 1 and " to " in when else when,
                        month=f"{first:%Y-%m}" if first is not None else "", anchor=first, win=win, draw=draw, lose=lose, level=PLN.level_of(win, lose), known=bool(g.known.all()), expect=float(g.win.sum() / 100)))
    return sorted(out, key=lambda s: (s["anchor"] is None, s["anchor"] or pd.Timestamp.max, s["name"]))


def road(career, team: str, tracked, y: int, pr: dict) -> dict:
    """Every series left in an April-to-March season, in the month it starts. `pr`: planning.projection of it."""
    d = of_year(PLN.coming(career, tracked, team), y, career)
    ss = series_left(d, pr["chances"])
    dated = [s for s in ss if s["month"]]
    months = []
    if dated:
        # (to the month the last match is in; a stretch with nothing in it stands once)
        end = max(max(pd.Period(s["month"], "M") for s in dated), *(pd.Period(a, "M") for a in d.anchor if pd.notna(a) and a.year < 2200))
        for p in pd.period_range(dated[0]["month"], end, freq="M"):
            here = [s for s in dated if s["month"] == str(p)]
            play = int(sum(pd.notna(a) and a.year < 2200 and pd.Period(a, "M") == p for a in d.anchor))
            months.append(dict(key=str(p), name=f"{p.to_timestamp():%B}", year=p.year, series=here, games=play))
    late = [s for s in ss if not s["month"]]
    if late:
        months.append(dict(key="", name="No month yet", year=0, series=late, games=sum(s["n"] for s in late)))
    for s in ss:
        s.pop("anchor")
    n = len(d)
    now = pr["now"]
    rec = lambda w, dr, lo: wdl(dict(won=round(w), drawn=round(dr), lost=round(lo), tied=0, no_result=0), round(pr["exp_drawn"]) > 0)   # noqa: E731
    busy = max((x for x in months if x["key"]), key=lambda x: (x["games"], -x["year"]), default=None)
    tell = []
    if busy and n > 2 and busy["games"] < n and busy["games"] >= 0.4 * n:
        tell.append(f"{busy['name']} is the busiest month: {busy['games']} of the {n} matches.")
    easy, hard = [s for s in ss if s["level"] == "easy" and s["opponent"]], [s for s in ss if s["opponent"]]
    top, low = max(easy, key=lambda s: s["win"], default=None), min(hard, key=lambda s: s["win"], default=None)
    if top and low and top is not low:
        tell.append(f"Rest players against {top['opponent']} ({top['win']:.0f}% to win each), full strength against {low['opponent']} ({low['win']:.0f}%).")
    elif low:
        tell.append(f"The hardest are against {low['opponent']}: {low['win']:.0f}% to win {'it' if low['n'] == 1 else 'each'}." if len(hard) > 1 else f"Your chance of winning {'it' if low['n'] == 1 else 'each'}: {low['win']:.0f}%.")
    # (a stretch of empty months in one piece)
    out = []
    for x in months:
        if not x["series"] and not x["games"] and out and not out[-1]["series"] and not out[-1]["games"]:
            out[-1].update(name=f"{out[-1]['name'].split(' to ')[0]} to {x['name']}", year=x["year"])
        else:
            out.append(dict(x))
    return dict(months=out, now=rec(now["W"], now["D"], now["L"]), other=now["T"] + now["NR"], heading=rec(pr["exp_won"], pr["exp_drawn"], pr["exp_lost"]), low=pr["low"], high=pr["high"], tell=" ".join(tell), drawn=round(pr["exp_drawn"]) > 0)


LEVELS = (("easy", "Easy", "you win 60% or more of those with a winner: rest players, try youngsters"), ("even", "Even", "between 40% and 60%: pick your best eleven"),
          ("hard", "Hard", "40% or less: go all out, or save your legs"))


def easy_hard(career, ticked: list[str], team: str, sched: list | None) -> dict | None:
    """The matches left in your schedule in three boxes, by the chance of winning them (58D). Only the ones of the season they start in."""
    d = to_come(career, team, sched)
    d = d[d.section.isin(set(ticked))]
    if d.empty:
        return None
    dated = d.anchor[d.anchor.map(lambda x: pd.notna(x) and x.year < 2200).astype(bool)]
    today = career.matches.date.max()
    y = max(SN.april_year(dated.min() if len(dated) else today), SN.april_year(today))          # (never a season that's over)
    d = PLN.in_season(d, pd.Timestamp(year=y, month=4, day=1), pd.Timestamp(year=y + 1, month=4, day=1), max(today, pd.Timestamp(year=y, month=4, day=1)))
    if d.empty:
        return None
    ss = series_left(d, PLN.chances(career, FX.tracked(career, sched, (team,)), team))
    boxes = []
    for k, name, what in LEVELS:
        here = [{q: v for q, v in s.items() if q != "anchor"} for s in ss if s["level"] == k]
        boxes.append(dict(level=k, name=name, what=what, n=sum(s["n"] for s in here), rows=here, expect=float(sum(s["expect"] for s in here))))
    n, count = int(len(d)), {b["level"]: b["n"] for b in boxes}
    hardest = min(ss, key=lambda s: s["win"] / max(s["win"] + s["lose"], 1e-9))
    tell = (f"{counted(count['easy'], 'match', 'matches')} to rest tired players in, " if count["easy"] else "No match easy enough to rest players in, ") + \
        (f"{count['even']} to pick your best side for" if count["even"] else "none even enough to go either way") + (f", and {count['hard']} you'd expect to lose." if count["hard"] else ", and none you'd expect to lose.")
    return dict(boxes=boxes, n=n, season=f"{y}–{str(y + 1)[-2:]}", tell=tell, **SG.lines(
        f"Every match {team} still have in your schedule for {y}–{str(y + 1)[-2:]} in {called(career, ticked)}, in one of three boxes by the chance of winning it. A draw is left out of that, so a Test you win 35% of the time can still be even.",
        f"{hardest['name']}, {hardest['games']}, {hardest['win']:.0f}% to win {'it' if hardest['n'] == 1 else 'each'}", "Which matches to rest players for and which to go all out in.", best_label="Hardest"))

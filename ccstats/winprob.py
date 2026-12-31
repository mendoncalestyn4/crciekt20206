"""The win chance told: the line of one match from its scorecard, its biggest swing and the winner's lowest point, comebacks; what a first-innings
lead is worth; the chance before a match, a series' odds, and how those predictions did; and the match report.

The chance at any point of a match is winmodel.py's (runs, wickets, the target and, over several days, the time left). The scorecards print no overs
at the fall of a wicket, so in white-ball cricket it goes by runs and wickets, never balls left."""

from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd

from . import winmodel as WM
from .stats import begun_in, counted, KIND, never_began
from .stats import a_an, poss, series_winners
from .bygroup import of_match

def kind_of_ids(career, ids) -> str:
    m = career.matches[career.matches.match_id.isin(ids)]
    return KIND.get(m.format.mode().iloc[0], "t20") if len(m) else "t20"


# --------------------------------------------------------------------------- #
# 100 · the win-chance line of one match
# --------------------------------------------------------------------------- #

LINE = ["step", "label", "innings_no", "wickets", "score", "W", "D", "L", "T", "note"]


def match_line(career, match_id: str) -> pd.DataFrame:
    """The chance for the side batting first at the start of each innings and after every wicket of this match (winmodel.py), with how it
    stood there in words. Empty for a match with no result."""
    own = WM.of_match(career, match_id)
    if own.empty:
        return pd.DataFrame(columns=LINE)
    r = of_match(career, "matches", match_id).iloc[0]
    t1 = own.team.iloc[0]
    t2 = r.away if t1 == r.home else r.home
    first = own["first"].to_numpy(bool)
    win, lose = own.win.to_numpy(float), own.lose.to_numpy(float)
    d = pd.DataFrame(dict(
        step=range(len(own)),
        label=[f"Start of innings {n} ({t})" if not w else f"{t} {s}/{w}" for n, t, w, s in zip(own.innings_no, own.team, own.wickets, own.score)],
        innings_no=own.innings_no.to_numpy(int), wickets=own.wickets.to_numpy(int), score=own.score.to_numpy(int),
        W=np.where(first, win, lose), D=own.draw.to_numpy(float), L=np.where(first, lose, win), T=0.0, note=[_stood(x) for x in own.itertuples()]))
    won = own.result.iloc[0]      # (the side batting first bats the first innings)
    d.attrs.update(team1=t1, team2=t2, outcome=won, rain=bool(own.rain.iloc[0]))
    return d


def _stood(x) -> str:
    """How a match stood at one point: "heading for about 172", "45 needed with 4 wickets in hand", "212 ahead with 7 wickets in hand"; with all ten down "all out for 238",
    "all out, 27 short" (25 December: on half of all matches it said "heading for about nan" there, and "28 needed with 0 wickets in hand")."""
    hand = counted(10 - int(x.wickets), "wicket") + " in hand"
    lead = int(x.lead)
    if x.wickets >= 10:
        last = x.innings_no >= (4 if x.kind == "multi" else 2)
        how = f" for {int(x.score):,}" if x.innings_no == 1 else ", level" if lead == 0 else f", {lead:,} ahead" if lead > 0 else f", {-lead:,} {'short' if last else 'behind'}"
        return f"all out{how}" + ("" if last or x.kind != "multi" else f", about {counted(x.over_left, 'over')} left" if x.over_left >= 1 else ", hardly any time left")
    if x.kind != "multi":
        return f"heading for about {x.score + x.more:,.0f}" if x.innings_no == 1 else f"{max(1 - lead, 0):,} needed with {hand}"
    time = f", about {counted(x.over_left, 'over')} left" if x.over_left >= 1 else ", hardly any time left"
    if x.innings_no >= 4:
        return f"{max(1 - lead, 0):,} needed with {hand}{time}"
    if x.innings_no == 1:
        return f"heading for about {x.score + x.more:,.0f}{time}"
    return (f"{lead:,} ahead" if lead > 0 else f"{-lead:,} behind" if lead < 0 else "level") + f" with {hand}{time}"


def _as_drawn(ch: pd.Series) -> pd.Series:
    """A chance line as the chart draws it: a spot no earlier game reached keeps the point before it (the first ones
    the point after), so a sentence about the line never lands on a blank (found on the owner's save: "from 31% to
    nan%", a swing worked from a made-up average where the line had no figure)."""
    return pd.Series(ch, dtype=float).reset_index(drop=True).ffill().bfill()


THE_END = "the end"        # where the last stretch of a match ends: no wicket, the result


def biggest_swing(line: pd.DataFrame, multi: bool = False) -> dict | None:
    """The step where the side batting first's chance moved most, on the line as drawn (over several days a draw counts as
    half a win, as in the match page's tug of war: 22 December, so the page and its sentence say the same numbers): `at` the point it was measured
    at, `since` the real point before it, and `where` the stretch in words. The chance is worked out at the start of
    each innings and after every wicket, so a swing measured at a wicket happened in the stand before it (found by the
    deep check, 19 December: "the turning point came at India 164/7: South Africa's chance went from 95% to 66%", as
    if India losing a wicket had cost South Africa; it was India's stand of 67 since 97/6). The last stretch, from the last wicket to the result, counts like any other,
    as the chart draws it (25 December: a side 81% to win at 189/6 lost to the stand that followed, and "the biggest swing" was one of 39 points an hour before)."""
    w = _as_drawn(line.W + (line.D.fillna(0) + line["T"].fillna(0)) / 2 if multi else line.W).to_numpy()
    end = {"W": 100.0, "L": 0.0, "D": 50.0, "T": 50.0}.get(line.attrs.get("outcome"))
    w = w if end is None or not np.isfinite(w).any() else np.append(w, end)
    if len(w) < 2 or not np.isfinite(w).any():
        return None
    diffs = np.diff(w)
    i = int(np.argmax(np.round(np.abs(diffs), 6)))
    real = pd.Series(line.W, dtype=float).to_numpy()
    j = i
    while j > 0 and not np.isfinite(real[j]):   # (a blank keeps the point before it: the stretch starts there)
        j -= 1
    since, at = str(line.label.iloc[j]), str(line.label.iloc[i + 1]) if i + 1 < len(line) else THE_END
    return dict(at=at, since=since, where=_stretch(since, at), before=w[i], after=w[i + 1], change=diffs[i])


def point_words(label: str) -> str:
    """A point of the line as said in a sentence: 'Start of innings 2 (India)' is 'the start of India's innings'
    (found by the deep check, 19 December: "the winner's lowest point was 52% at Start of innings 1 (Sri Lanka)");
    'India 97/6' stays as it is."""
    import re
    m = re.match(r"Start of innings \d+ \((.+)\)$", str(label))
    return f"the start of {poss(m[1])} innings" if m else str(label)


def _stretch(since: str, at: str) -> str:
    """'between India 97/6 and 164/7', 'between the start of India's innings and India 22/4'."""
    import re
    a, b = point_words(since), point_words(at)
    ma, mb = re.match(r"(.+) (\d+/\d+)$", since), re.match(r"(.+) (\d+/\d+)$", at)
    if ma and mb and ma[1] == mb[1]:
        b = mb[2]                                # (the same side: its name once)
    return f"between {a} and {b}"


def last_low(chance) -> int:
    """Where a chance was at its lowest, the last time when it was there twice (level to a millionth: the last bits of a sum differ from one computer to another)."""
    v = np.round(np.asarray(chance, dtype=float), 6)
    return len(v) - 1 - int(np.nanargmin(v[::-1]))


def lowest_for_winner(line: pd.DataFrame) -> tuple[float, str] | None:
    """The winner's lowest chance during the match (a comeback when it was low), on the line as drawn; at the same chance twice (1% is as low as it goes), the last
    time: they came back from there (30 December: "1% at Somerset 7/2" under the chart, "a comeback from 1% at Somerset 76/3" beside it)."""
    out = line.attrs.get("outcome")
    if out not in ("W", "L") or line.empty:
        return None
    ch = _as_drawn(line.W if out == "W" else line.L)
    if not np.isfinite(ch).any():
        return None
    i = last_low(ch.to_numpy())
    return float(ch.iloc[i]), line.label.iloc[i]


def line_points(line: pd.DataFrame, result: str = "", multi: bool = True) -> pd.DataFrame:
    """The points a win-chance chart draws: the line as worked out and, once the match is over, a last point at the result (100% for the winner; a
    tie in one-day cricket is 50% for each side, a single line)."""
    d = line[["label", "W", "D", "L", "T", "note"]].copy().reset_index(drop=True)
    out = line.attrs.get("outcome")
    if out in ("W", "D", "L", "T") and len(d):
        end = {k: 100.0 if k == out else 0.0 for k in "WDLT"}
        if out == "T" and not multi:
            end = dict(W=50.0, D=0.0, L=50.0, T=0.0)
        d = pd.concat([d, pd.DataFrame([dict(label=f"Result: {result}" if result else "Result", note="the result", **end)])], ignore_index=True)
    return d


# --------------------------------------------------------------------------- #
# 137 · first-innings lead (multi-day)
# --------------------------------------------------------------------------- #

LEAD_BANDS = [(1, 49), (50, 99), (100, 199), (200, 299), (300, None)]


def first_innings_lead(career, ids) -> pd.DataFrame:
    """For each size of first-innings lead: how often the side with the lead won, drew, lost and tied. (Ties were left out here and counted
    on the tab First-innings lead: a lead of 1–49 won 47% of 64 on the one and 46% of 65 on the other, 30 December.)"""
    m = career.matches[career.matches.match_id.isin(ids) & career.matches.result_type.isin(["win", "draw", "tie"])]
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id) & (begun_in(career).team_innings == 1)]
    first = inn.pivot_table(index="match_id", columns="team", values="runs", aggfunc="sum")
    rows = []
    for r in m.itertuples():
        if r.match_id not in first.index:
            continue
        a, b = first.loc[r.match_id].get(r.home, np.nan), first.loc[r.match_id].get(r.away, np.nan)
        if not (np.isfinite(a) and np.isfinite(b)) or a == b:
            continue
        leader, lead = (r.home, a - b) if a > b else (r.away, b - a)
        out = "T" if r.result_type == "tie" else "W" if r.winner == leader else "L" if r.winner else "D"
        rows.append((leader, lead, out))
    d = pd.DataFrame(rows, columns=["leader", "lead", "outcome"])
    out = []
    for lo, hi in LEAD_BANDS:
        x = d[(d.lead >= lo) & ((d.lead <= hi) if hi is not None else True)]
        n = len(x)
        c = x.outcome.value_counts()
        out.append(dict(band=f"{lo}+" if hi is None else f"{lo}–{hi}", matches=n,
                        won=c.get("W", 0) / n * 100 if n else np.nan, drawn=c.get("D", 0) / n * 100 if n else np.nan,
                        lost=c.get("L", 0) / n * 100 if n else np.nan, tied=c.get("T", 0) / n * 100 if n else np.nan))
    return pd.DataFrame(out)


# --------------------------------------------------------------------------- #
# 110 · predicted result · 125 · series predictor
# --------------------------------------------------------------------------- #


DRAW_FEW = 20      # matches' worth of the usual share of draws a competition starts from
DRAW_USUAL = (1, 10)   # and what the usual itself starts from: 1 in 10, worth 10 matches


def draw_rate(career, ids) -> float:
    """How often a match here is drawn (0-1): the share so far, pulled towards the usual in that format in the whole career
    while there are few (one drawn tour match once made the next one "100% a draw": 23 December)."""
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.result_type != "no result")]
    if not len(m):
        return 0.0
    every = career.matches[career.matches.format.isin(m.format.unique()) & (career.matches.result_type != "no result")
                           & (career.matches.date <= m.date.max())]      # (nothing from after them)
    usual = (int((every.result_type == "draw").sum()) + DRAW_USUAL[0]) / (len(every) + DRAW_USUAL[1])
    return float((int((m.result_type == "draw").sum()) + DRAW_FEW * usual) / (len(m) + DRAW_FEW))


def predict(career, ids, mine: str, opp: str, venue: str = "neutral", xi: list[str] | None = None, their: list[str] | None = None,
            elevens: bool = True) -> dict:
    """A chance for each side (and a draw in multi-day cricket), built in steps
    that are all shown: Elo ratings, then recent form, head to head, and home
    ground, each counted only as far as it has added something to the ratings in
    this career's own results (rankings.nudge_trust); then the two elevens (round 9), against the ones that earned the two ratings: the ones
    given (`xi`, `their`), else each side's last. That step needs a whole
    competition (`ids` all of its matches); `elevens=False` leaves it out."""
    from . import teamplay as TP
    from .rankings import chance_scale, nudge_trust, team_elo
    m = career.matches[career.matches.match_id.isin(ids)]
    secs = m.section.unique()
    if len(secs) > 1:              # (a match is played in one competition, and the ratings are each one's own)
        raise ValueError("a chance is worked out for one competition at a time")
    ra = rb = 1500.0
    scale, trust = 1.0, None
    if len(secs) == 1:
        table, _ = team_elo(career, secs[0])
        e = table.set_index("team").elo
        ra, rb = float(e.get(mine, 1500.0)), float(e.get(opp, 1500.0))
        scale = chance_scale(career, secs[0])["scale"]   # weighed by how well the ratings predict results here
        trust = nudge_trust(career, secs[0])
    from .records import by_played
    g = by_played(career, TP.games(career, ids))  # the last 5 played, not the last 5 dates
    out = _chance(career, ids, g, ra, rb, mine, opp, venue, scale, trust)
    if elevens and len(secs) == 1 and len(m) == int((career.matches.section == secs[0]).sum()):
        _elevens(career, secs[0], mine, opp, xi, their, out)
    return out


def _elevens(career, section: str, mine: str, opp: str, xi, their, out: dict) -> None:
    """The step for the two elevens, put into `out` (as `_chance` gives it), with who moves it most (`movers`)."""
    from .worth import movers, shifted, step
    st = step(career, section, mine, opp, xi, their)
    if st is None:
        return
    d = out["draw"] / 100
    p = out["win"] / (out["win"] + out["lose"])
    q = float(np.clip(shifted(p, st["runs"], st["points"]), 0.03, 0.97))

    def said(who: str, runs: float) -> str:
        k = f"{abs(runs):.1f}".rstrip("0").rstrip(".")
        return f"{who} is worth {k} run{'' if k == '1' else 's'} a match {'more' if runs > 0 else 'less'} than usual" if abs(runs) >= 0.05 else f"{who} is worth the usual"
    a, b = st["mine"]["strength"] - st["mine_usual"], st["theirs"]["strength"] - st["theirs_usual"]
    out["steps"].append(("The two elevens", f"{said('yours', a)}, {said('theirs', b)}", (q - p) * 100))
    out.update(win=q * (1 - d) * 100, lose=(1 - q) * (1 - d) * 100, elevens=st, movers=movers(st, q, 1 - d))


def lately(mine: tuple[int, int], theirs: tuple[int, int]) -> str:
    """Two sides' last few games, (won, played) each: "won 3 of their last 5 v none of 5", "won all of their last 3 v no game yet"."""
    def said(k: int, n: int, first: bool) -> str:
        if n < 2:
            return "no game yet" if not n else ("won" if k else "didn't win") + " their only game"
        return f"{'won ' if first else ''}{'none' if not k else 'all' if k == n else k} of {'their last ' if first else ''}{n}"
    first = said(*mine, True)
    return f"{first} v {said(*theirs, mine[1] < 2)}"


def _chance(career, ids, g, ra: float, rb: float, mine: str, opp: str, venue: str, scale: float = 1.0, trust: dict | None = None) -> dict:
    """The steps of `predict` from the two ratings and the games (in the order played) it's based on. `scale`: how
    far the ratings' chances are trusted in this competition (rankings.chance_scale); `trust`: how far form, head to head and
    home ground are beside them (rankings.nudge_trust; None, with no ratings to stand beside: in full)."""
    from . import teamplay as TP
    from .rankings import MET_MIN, form_nudge, ground_nudge, met_nudge, trust_said, win_chance
    steps = []
    p = win_chance(ra, rb, scale)
    steps.append(("Ratings", f"Elo {ra:.0f} v {rb:.0f}" + ("" if abs(scale - 1) < 0.05 else
                                                           " (weighed by how well ratings predict results here)"), p * 100))

    def nudge(name: str, key: str, why: str, full: float):
        nonlocal p
        k = 1.0 if trust is None else trust[key]
        was, p = p, float(np.clip(p + full * k, 0.03, 0.97))
        steps.append((name, why + ("" if trust is None else trust_said(k, trust["basis"])), (p - was) * 100))
    last = {t: g[g.team == t].tail(5) for t in (mine, opp)}
    wa, wb = int((last[mine].outcome == "W").sum()), int((last[opp].outcome == "W").sum())
    nudge("Form", "form", lately((wa, len(last[mine])), (wb, len(last[opp]))), form_nudge(wa, wb))
    hrec = TP.record(g[(g.team == mine) & (g.opponent == opp)])
    # (both from the games with a winner: p is the chance of winning when somebody does, and the draw is taken off after)
    if hrec["won"] + hrec["lost"] >= MET_MIN:
        nudge("Head to head", "met", f"{TP.wdl(hrec)} in {counted(hrec['played'], 'meeting')}", met_nudge(hrec["won"], hrec["won"] + hrec["lost"]))
    if venue in ("home", "away"):
        rec = TP.record(g[g.venue == "home"])
        n = rec["won"] + rec["lost"]
        share = f"home sides win {rec['won'] / n * 100:.0f}%{' of the games with a winner' if rec['drawn'] else ''} here" if n else "no home side has won or lost here yet"
        nudge("Venue", "ground", f"{'at home' if venue == 'home' else 'away'} ({share})", ground_nudge(rec["won"], n, venue))
    multi = TP.is_multi(g)
    d = draw_rate(career, ids) if multi else 0.0
    return dict(win=p * (1 - d) * 100, draw=d * 100, lose=(1 - p) * (1 - d) * 100, steps=steps, multi=multi)


def chances_before(career, team: str) -> pd.DataFrame:
    """Every match the team has played, with the chance it had before the match started: worked out exactly as the
    site's chance is before the two elevens are weighed in (ratings, form, head to head, venue), from only the matches
    played before it in that competition (the ratings as they stood then). One row per match: match_id, date, format, section, opponent,
    venue, win, draw, lose, outcome."""
    from .keep import on_career

    def make():
        m = career.matches
        mine = m[((m.home == team) | (m.away == team)) & (m.result_type != "no result")]
        rows = [r for sec in mine.section.unique() for r in _before(career, sec, team)]
        cols = ["match_id", "date", "format", "section", "opponent", "venue", "win", "draw", "lose", "outcome"]
        return pd.DataFrame(rows, columns=cols).sort_values(["date", "match_id"]).reset_index(drop=True)
    return on_career(career, ("chances_before", team), make)


def _before(career, section: str, team: str) -> list[dict]:
    """The team's matches in one competition with the chance before each. The same sum as `_chance` from only the games before it, with
    each side's results, the meetings, the home record and the draws kept up as the games go by (24 December: `_chance` afresh for
    each of a side's 500 matches took 10 seconds; tests/test_team_charts.py holds the two to each other)."""
    from . import teamplay as TP
    from .rankings import chance_scale, form_nudge, ground_nudge, met_nudge, nudge_trust, team_elo, win_chance
    from .records import by_played
    m = career.matches
    g = by_played(career, TP.games(career, m[m.section == section].match_id)).drop_duplicates("match_id")
    _, hist = team_elo(career, section)
    rated = dict(zip(zip(hist.match_id, hist.team), hist.before))
    card = m.set_index("match_id")[["format", "result_type", "date"]].to_dict("index")
    last: dict = {}
    met: dict = {}
    home_won = home_n = n = drawn = multi = seen = 0
    formats: set = set()
    newest = None
    flip = {"W": "L", "L": "W"}
    out = []
    for mid, one, two, res, venue, kind in zip(g.match_id, g.team, g.opponent, g.outcome, g.venue, g.kind):
        c = card[mid]
        a, b = last.setdefault(one, []), last.setdefault(two, [])
        w, lo = met.get((one, two), (0, 0))
        if team in (one, two) and c["result_type"] != "no result":
            me = one == team
            ra, rb = float(rated.get((mid, team), 1500.0)), float(rated.get((mid, two if me else one), 1500.0))
            trust = nudge_trust(career, section, before=c["date"])
            p = win_chance(ra, rb, chance_scale(career, section, before=c["date"])["scale"])
            wa, wb = a[-5:].count("W"), b[-5:].count("W")
            where = venue if me or venue == "neutral" else "away" if venue == "home" else "home"
            for k, full in (("form", form_nudge(wa, wb) if me else form_nudge(wb, wa)), ("met", met_nudge(w if me else lo, w + lo)), ("ground", ground_nudge(home_won, home_n, where))):
                p = float(np.clip(p + full * trust[k], 0.03, 0.97))
            d = _draws(career, frozenset(formats), newest, n, drawn) if seen and multi / seen > 0.5 and n else 0.0
            out.append(dict(match_id=mid, date=c["date"], format=c["format"], section=section, opponent=two if me else one, venue=where,
                            win=p * (1 - d) * 100, draw=d * 100, lose=(1 - p) * (1 - d) * 100, outcome=res if me else flip.get(res, res)))
        a.append(res)
        b.append(flip.get(res, res))
        if res in flip:
            met[(one, two)] = (w + (res == "W"), lo + (res == "L"))
            met[(two, one)] = met[(one, two)][::-1]
            if venue in ("home", "away"):
                home_n += 1
                home_won += res == ("W" if venue == "home" else "L")
        seen += 1
        multi += kind == "multi"
        if c["result_type"] != "no result":
            n += 1
            drawn += c["result_type"] == "draw"
            formats.add(c["format"])
            newest = c["date"] if newest is None else max(newest, c["date"])
    return out


def _draws(career, formats: frozenset, upto, n: int, drawn: int) -> float:
    """`draw_rate` from the counts: `drawn` of `n` so far here, pulled towards the usual of these formats in the whole career up to that day."""
    from .keep import on_career

    def make():
        m = career.matches
        m = m[m.format.isin(formats) & (m.result_type != "no result")].sort_values("date", kind="stable")
        return m.date.to_numpy(), np.concatenate([[0], np.cumsum((m.result_type == "draw").to_numpy(dtype=int))])
    days, drew = on_career(career, ("draws_by_day", formats), make)
    k = int(np.searchsorted(days, np.datetime64(pd.Timestamp(upto)), side="right"))
    usual = (int(drew[k]) + DRAW_USUAL[0]) / (k + DRAW_USUAL[1])
    return float((drawn + DRAW_FEW * usual) / (n + DRAW_FEW))


SURE = (50, 55, 60, 65, 70, 80, 100)      # how sure the site was of the side it favoured, in groups


def _called(career, team: str) -> pd.DataFrame:
    """`chances_before` of the games with a winner in which the chance favoured somebody: at 50–50 (the first game of a competition) there's nobody to be right or wrong about
    (until 31 December it counted as calling a win for this side, and losing it was one of "the biggest surprises")."""
    c = chances_before(career, team)
    return c[c.outcome.isin(["W", "L"]) & ((c.win - c.lose).abs() > 1e-6)]


def how_sure(career, team: str, sections=None, surprises: int = 6) -> dict:
    """When it says 70%, is it 70%? (45A) Every game of the team's with a winner, by how sure the chance was of the side it favoured:
    {groups: how sure on average, how often that side won and how far luck alone usually moves so many games; wrong: the games it was surest of and wrong
    about (45C); games, sections}."""
    c = _called(career, team)
    have = list(c.section.unique())
    if sections:
        c = c[c.section.isin(set(sections))]
    if c.empty:
        return dict(groups=[], wrong=[], games=0, sections=have)
    c = c.assign(fav=np.where(c.win >= c.lose, "W", "L"), sure=np.maximum(c.win, c.lose) / (c.win + c.lose) * 100)
    c = c.assign(right=c.fav == c.outcome)
    groups = []
    for lo, hi in zip(SURE, SURE[1:]):
        g = c[(c.sure >= lo) & ((c.sure < hi) | (hi == 100))]
        if len(g):
            p = g.sure.to_numpy(dtype=float) / 100
            ways = np.ones(1)                      # (the chance of every number of right ones, game by game, and so of one as unlikely as this: 0 of 2 is nothing odd)
            for q in p:
                ways = np.convolve(ways, [1 - q, q])
            groups.append(dict(lo=lo, hi=hi, luck=float(ways[ways <= ways[int(g.right.sum())] + 1e-12].sum()), games=len(g), right=int(g.right.sum()), said=float(g.sure.mean()), did=float(g.right.mean() * 100), wobble=float(np.sqrt((p * (1 - p)).sum()) / len(g) * 100)))
    w = c[~c.right].sort_values(["sure", "date"], ascending=[False, False]).head(surprises)
    wrong = [dict(id=r.match_id, date=r.date, section=r.section, opp=r.opponent, mine=float(r.win / (r.win + r.lose) * 100), won=r.outcome == "W") for r in w.itertuples()]
    return dict(groups=groups, wrong=wrong, games=len(c), right=int(c.right.sum()), sections=have)


def prediction_record(career, team: str) -> dict:
    """How good the chances are, from `chances_before`: in each format, how often the side the chance favoured won
    (games with a winner and a favourite only), and how that changes with how sure the chance was."""
    c = _called(career, team)
    if c.empty:
        return dict(rows=[], total=dict(games=0, right=0))
    c = c.assign(fav=np.where(c.win >= c.lose, "W", "L"), sure=np.maximum(c.win, c.lose) / (c.win + c.lose) * 100)
    c = c.assign(right=c.fav == c.outcome)
    rows = []
    order = ["Test", "ODI", "T20I", "First-class", "List A", "T20", "The Hundred"]
    for fmt in sorted(c.format.unique(), key=lambda f: order.index(f) if f in order else 99):
        x = c[c.format == fmt]
        rows.append(dict(format=fmt, games=len(x), right=int(x.right.sum()), pct=float(x.right.mean() * 100),
                         sure=float(x[x.sure >= 65].right.mean() * 100) if (x.sure >= 65).any() else np.nan,
                         sure_n=int((x.sure >= 65).sum()), upsets=int((~x.right).sum())))
    return dict(rows=rows, total=dict(games=len(c), right=int(c.right.sum()), pct=float(c.right.mean() * 100)))


def series_odds(p_win: float, p_draw: float, wins_a: int, wins_b: int, left: int) -> dict:
    """Chance of each series result with `left` games to play, each game won by A
    with p_win, drawn with p_draw (exact, every combination of the remaining games)."""
    p_lose = max(0.0, 1 - p_win - p_draw)
    out = {"A": 0.0, "B": 0.0, "level": 0.0}
    for combo in product("WDL", repeat=max(left, 0)):
        pr = 1.0
        a, b = wins_a, wins_b
        for c in combo:
            pr *= {"W": p_win, "D": p_draw, "L": p_lose}[c]
            a += c == "W"
            b += c == "L"
        out["A" if a > b else "B" if b > a else "level"] += pr
    return {k: v * 100 for k, v in out.items()}


# --------------------------------------------------------------------------- #
# 101 · match report
# --------------------------------------------------------------------------- #


def match_report(career, match_id: str, line: pd.DataFrame | None = None) -> str:
    """A few sentences on how the match went, from its facts."""
    from . import partnerships as P
    from .analysis import collapses
    r = career.matches.set_index("match_id").loc[match_id]
    inn = of_match(career, "innings", match_id).sort_values("innings_no", kind="stable")
    if inn.empty:
        return ""
    bat = of_match(career, "batting", match_id, did_bat=True)
    bowl = of_match(career, "bowling", match_id)
    stands = P.stands(career, [match_id])
    sents = []
    first = inn.iloc[0]

    def tot(i):
        return f"{i.runs:,}" if i.all_out else f"{i.runs:,}/{i.wickets}{' declared' if i.declared else ''}"

    # the first innings: a collapse and recovery, or a big score
    col = collapses(career, [match_id], first.team)
    col = col[col.innings_no == first.innings_no]
    big = stands[(stands.innings_no == first.innings_no)].sort_values("runs", ascending=False, kind="stable").head(1)
    top1 = bat[bat.innings_no == first.innings_no].sort_values("runs", ascending=False, kind="stable").head(1)
    s = "Not a ball was bowled" if never_began(first) else f"{first.team} made {tot(first)}"
    lead_by = (f", led by {poss(top1.player.iloc[0])} {top1.runs.iloc[0]}{'' if top1.out.iloc[0] else '*'}"
               if len(top1) and top1.runs.iloc[0] >= 30 else "")
    if len(col):
        c0 = col.iloc[0]
        end_score = int(c0.to_score.split("/")[0])
        if end_score >= first.runs - 5:  # the slide came at the very end of the innings
            s += f"{lead_by}, losing {counted(c0.wickets, 'wicket')} for {c0.runs} at the end"
        else:
            s += f" after sliding {'' if c0.from_score == '0/0' else f'from {c0.from_score} '}to {c0.to_score}"          # ("from 0/0 to 28/4" slides from nothing)
            if len(big) and big.runs.iloc[0] >= 50 and big.end.iloc[0] > end_score:
                b0 = big.iloc[0]
                s += (f", rescued by {a_an(b0.runs)} {b0.runs}-run stand between {b0.batter1} and {b0.batter2}"
                      if b0.known else f", rescued by {a_an(b0.runs)} {b0.runs}-run stand")
    else:
        s += lead_by
    sents.append(s + ".")
    # the best bowling: the best figures in one innings (found by you, 14 November: "N Shah took 7/158" was his
    # match figure, said after South Africa's 1st innings where he took 6/74). It's said after the innings it came
    # in; in a match where a side bats twice, with which innings, and his match figures only said as such.
    spells = bowl[bowl.balls > 0].sort_values(["wickets", "runs", "balls"], ascending=[False, True, True])
    best = None
    if len(spells) and spells.wickets.iloc[0] >= 3:
        x = spells.iloc[0]
        two = bool(inn.team.duplicated().any())
        batting = inn.set_index("innings_no")
        if two:
            n_ = int(batting.team_innings[x.innings_no])
            where = f" in {poss(batting.team[x.innings_no])} {'1st' if n_ == 1 else '2nd'} innings"
        else:
            where = ""
        match = spells[(spells.player == x.player) & (spells.team == x.team)]
        also = (f" ({int(match.wickets.sum())}/{int(match.runs.sum())} in the match)"
                if two and len(match) > 1 else "")
        best = (int(x.innings_no), f"{x.player} took {int(x.wickets)}/{int(x.runs)} for {x.team}{where}{also}.")
    if best and best[0] == int(first.innings_no):
        sents.append(best[1])
    # the rest of the innings
    for i in inn.iloc[1:].itertuples():
        t = bat[bat.innings_no == i.innings_no].sort_values("runs", ascending=False, kind="stable").head(1)
        lead = f", led by {poss(t.player.iloc[0])} {t.runs.iloc[0]}{'' if t.out.iloc[0] else '*'}" if len(t) and t.runs.iloc[0] >= 30 else ""
        if never_began(i):          # (an abandoned game: the card lists the innings as 0/0 in 0 overs)
            sents.append(f"{i.team} never got to bat.")
            continue
        sents.append(f"{i.team} replied with {tot(i)}{lead}." if i.innings_no == 2 else f"{i.team} then made {tot(i)}{lead}.")
        if best and best[0] == int(i.innings_no):
            sents.append(best[1])
    # the result, and the turning point
    res = r.result
    if line is not None and len(line) > 2:
        sw = biggest_swing(line, KIND.get(r.format, "t20") == "multi")
        if sw and abs(sw["change"]) >= 15:
            team1 = line.attrs["team1"]
            sents.append(f"The turning point came {sw['where']}: {poss(team1)} chance went from {sw['before']:.0f}% "
                         f"to {sw['after']:.0f}%.")
    sents.append(f"{res}." if not res.endswith(".") else res)
    if r.player_of_match:
        sents.append(f"Player of the Match: {r.player_of_match}.")
    if r.series_id:
        sm = career.matches[(career.matches.series_id == r.series_id) & (career.matches.date <= r.date)]
        a, b = r.home, r.away
        sw = series_winners(sm)       # (a super-over win counts in a series)
        wa, wb_ = sw.count(a), sw.count(b)
        if len(sm) > 1 or (pd.notna(r.series_length) and r.series_length > 1):
            ahead, up, down = (a, wa, wb_) if wa >= wb_ else (b, wb_, wa)
            left = int(r.series_length) - len(sm) if pd.notna(r.series_length) else None
            if left is not None and left <= 0:  # the last match: the series is over
                lead_ = f"{ahead} win the series {up}–{down}" if up > down else f"the series is drawn {up}–{down}"
            elif left is not None and up - down > left:  # can't be caught any more
                taken = series_winners(sm[sm.match_id != match_id])
                already = abs(taken.count(a) - taken.count(b)) > left + 1          # (won before this one: "take an unbeatable 4–0 lead" a match after 3–0 had done it, 30 December)
                lead_ = f"{ahead} have won the series and lead it {up}–{down}" if already else f"{ahead} take an unbeatable {up}–{down} lead"
            else:
                lead_ = f"{ahead} lead the series {up}–{down}" if up > down else f"the series is level at {up}–{down}"
            sents.append(lead_[0].upper() + lead_[1:] + ".")
    return " ".join(sents)


def comebacks(career, ids, team: str = "", below: float = 25.0) -> pd.DataFrame:
    """Wins where the winner's chance fell under `below` % at some point, the longest way back first. A game cut by rain isn't one: how many
    overs the chase had isn't printed, so its chances are rough."""
    cols = ["match_id", "date", "winner", "loser", "low", "at", "result"]
    d = WM.model(career)["points"]
    if d.empty:
        return pd.DataFrame(columns=cols)
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.winner != "")]
    if team:
        m = m[m.winner == team]
    d = d[d.match_id.isin(set(m.match_id)) & ~d.rain]
    chance = np.where(d.result == "W", d.win, d.lose)          # (each point seen from the side that won)
    # (the last time it was there, as on the match's page: last_low)
    low = pd.DataFrame(dict(match_id=d.match_id, low=np.round(chance, 6), no=np.arange(len(d)))).sort_values(["low", "no"], ascending=[True, False]).groupby("match_id", sort=False).head(1)
    low = low[low.low < below]
    at = d.iloc[low.no.to_numpy()]
    low["at"] = [f"Start of innings {n} ({t})" if not w else f"{t} {s}/{w}" for n, t, w, s in zip(at.innings_no, at.team, at.wickets, at.score)]
    return low.merge(m[["match_id", "date", "winner", "loser", "result"]], on="match_id")[cols].sort_values(["low", "date"], kind="stable").reset_index(drop=True)

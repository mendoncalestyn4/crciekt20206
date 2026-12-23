"""Win chance from the state of a match, learnt from every finished match in the
same section.

A state is: which innings it is (1-4), whether the side batting first is the one
batting, how many wickets are down in this innings, and how far ahead the side
batting first is ("lead": its runs so far minus the other side's).  Every match
gives one state at the start of each innings and one each time a wicket fell.
The chance of an outcome in a new state is how often matches in a similar state
(same innings, same side batting, same wickets down, a lead within a few runs)
ended that way.  Multi-day games have three outcomes (won, drawn, lost); one-day
games have two (ties are shown as such).  The scorecards give no overs, so the
chance can only use runs and wickets, never balls left."""

from __future__ import annotations

from itertools import product

import weakref

import numpy as np
import pandas as pd

from .stats import counted, KIND, never_began
from .stats import a_an, poss, series_winners

BAND = {"t20": 10, "one": 20, "multi": 30}  # runs either side of the lead counted as 'similar'
MIN_GAMES = 8
PRIOR_WEIGHT = 5  # small samples are pulled towards the usual result for that innings, so 9 games can't say "100%"
STATE_COLUMNS = ["match_id", "innings_no", "t1_batting", "wickets", "lead", "score", "outcome", "team1", "team2",
                 "rain"]


def _outcome(r, team1: str) -> str:
    """W / D / L / T from the side batting first's point of view."""
    if r.winner == team1:
        return "W"
    if r.winner:
        return "L"
    if r.result_type == "draw":
        return "D"
    if r.result_type == "tie":
        if r.tiebreak_winner:
            return "W" if r.tiebreak_winner == team1 else "L"
        return "T"
    return ""


def states(career, ids) -> pd.DataFrame:
    """Every state of every finished match in these ids."""
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.result_type != "no result")]
    inn = career.innings[career.innings.match_id.isin(m.match_id)].sort_values(["match_id", "innings_no"])
    fow = career.fow[career.fow.match_id.isin(m.match_id)].sort_values(["match_id", "innings_no", "wicket"])
    falls = {k: list(zip(g.wicket, g.score)) for k, g in fow.groupby(["match_id", "innings_no"])}
    by_match = {k: g for k, g in inn.groupby("match_id")}
    rows = []
    for r in m.itertuples():
        g = by_match.get(r.match_id)
        if g is None or g.empty:
            continue
        team1 = g.team.iloc[0]
        team2 = r.away if team1 == r.home else r.home
        out = _outcome(r, team1)
        if not out:
            continue
        rain = bool(getattr(r, "rain", False))  # kept for its own line; never used to judge other games
        done = {team1: 0, team2: 0}
        for i in g.itertuples():
            t1_bat = i.team == team1
            base = done[team1] - done[team2]
            sign = 1 if t1_bat else -1
            rows.append((r.match_id, i.innings_no, t1_bat, 0, base, 0, out, team1, team2, rain))
            for wk, sc in falls.get((r.match_id, i.innings_no), []):
                rows.append((r.match_id, i.innings_no, t1_bat, int(wk), base + sign * int(sc), int(sc), out, team1, team2,
                             rain))
            done[i.team] = done.get(i.team, 0) + int(i.runs)
    return pd.DataFrame(rows, columns=STATE_COLUMNS)


def kind_of_ids(career, ids) -> str:
    m = career.matches[career.matches.match_id.isin(ids)]
    return KIND.get(m.format.mode().iloc[0], "t20") if len(m) else "t20"


_CACHES: dict[int, dict] = {}


def _cache_of(st_: pd.DataFrame) -> dict:
    """Lookups built from one states table, kept beside it (not in its attrs, which pandas copies into every
    table made from it): tied to that very table, and dropped when it goes."""
    k = id(st_)
    c = _CACHES.get(k)
    if c is None or c["ref"]() is not st_ or c["len"] != len(st_):
        c = {"ref": weakref.ref(st_, lambda _r, k=k: _CACHES.pop(k, None)), "len": len(st_)}
        _CACHES[k] = c
    return c


FLIP = np.array([2, 1, 0, 3])   # the other side's result: a win is their defeat (W D L T as 0 1 2 3)


def _index(st_: pd.DataFrame) -> dict:
    """The states grouped by innings as numpy arrays, built once per table, each seen from the side batting: its lead
    (its runs less the other side's) and its result. Each group in match order (a match's rows together), with the
    usual result of the innings counted once (each match once, rain games left out) and each match's own result, so a
    chance that leaves one match out takes it off at once.

    A side batting 4th is chasing whichever side batted first (after a follow-on it's the side that batted first), and
    a side batting 3rd bats on a lead or a deficit with the other side to bat last either way, so the two orders count
    together (found by the deep check, 19 December: grouped by which side batted first, a follow-on's last two innings
    had only other follow-ons to go by, 8 to 14 games, and its line jumped 30 points on a wicket)."""
    cache = _cache_of(st_)
    idx = cache.get("index")
    if idx is None:
        idx = {}
        codes = {"W": 0, "D": 1, "L": 2, "T": 3}
        mids = pd.factorize(st_.match_id)[0] if len(st_) else np.array([], dtype=int)
        for key, g in st_.assign(_m=mids).groupby("innings_no"):
            g = g.sort_values("_m", kind="stable")   # (already so: the rows are made match by match)
            rain = g.rain.to_numpy(dtype=bool) if "rain" in g else np.zeros(len(g), dtype=bool)
            t1b = g.t1_batting.to_numpy(dtype=bool)
            oc1 = g.outcome.map(codes).to_numpy()
            oc = np.where(t1b, oc1, FLIP[oc1])                       # the side batting's result
            lead = g.lead.to_numpy(dtype=float)
            ld = np.where(t1b, lead, -lead)                          # the side batting's lead
            mi, mid = g._m.to_numpy(), g.match_id.to_numpy()
            dry = np.flatnonzero(~rain)
            first = dry[_starts(mi[dry])]
            own = {m_: int(o) for m_, o in zip(mid[first], oc[first])}
            idx[int(key)] = (g.wickets.to_numpy(), ld, oc, mi, mid, rain, np.bincount(oc[first], minlength=4),
                             len(first), own)
        cache["index"] = idx
    return idx


def _starts(x: np.ndarray) -> np.ndarray:
    """Where each run of equal values starts in `x` (sorted): the first row of each match (np.unique without the
    sorting: 19 December, the sorting was most of every chance worked out)."""
    if not len(x):
        return np.array([], dtype=int)
    return np.flatnonzero(np.r_[True, x[1:] != x[:-1]])


def chance(st_: pd.DataFrame, innings_no: int, t1_batting: bool, wickets: int, lead: float, kind: str,
           exclude: str | None = None) -> dict:
    """{W, D, L, T (% for the side batting first), n (matches used), band, wickets_used}: from the games that reached
    the same innings with the side batting as many wickets down and a similar lead, each seen from its side batting."""
    empty = dict(W=np.nan, D=np.nan, L=np.nan, T=np.nan, n=0, band=BAND[kind], wickets_used=(wickets, wickets))
    grp = _index(st_).get(int(innings_no))
    if grp is None:
        return empty
    wk, ld, oc, mi, mid, rain, counts, n_all, own = grp
    lead = float(lead) if t1_batting else -float(lead)     # the side batting's lead, as the states are kept
    # a game shortened by rain was decided by its own overs and the rain rule: it says nothing about full games
    keep = ~rain if exclude is None else (mid != exclude) & ~rain
    # the usual result for this innings (each match once), for pulling small samples towards
    gone = own.get(exclude) if exclude is not None else None
    if gone is not None:
        counts = counts.copy()
        counts[gone] -= 1
        n_all -= 1
    prior = counts / max(n_all, 1)
    # widen the runs either side (up to 1.6^4 times the usual band), then the wickets either side, until enough
    # matches are alike; each wider wicket spread starts again from the usual band of runs (it used to carry on from
    # the widest, so the band grew to thousands of runs), and the band and wickets given back are the ones used
    base = BAND[kind]
    sel, band, used_w = None, base, (wickets, wickets)
    for wspread in (0, 1, 2):
        pool = keep & (np.abs(wk - wickets) <= wspread)
        b = base
        for step in range(5):
            cand = pool & (np.abs(ld - lead) <= b)
            n_matches = len(_starts(mi[cand]))
            if n_matches >= MIN_GAMES or step == 4:
                break
            b *= 1.6
        sel, band, used_w = cand, b, (max(0, wickets - wspread), min(9, wickets + wspread))
        if n_matches >= MIN_GAMES:
            break
    if sel is None or not sel.any():
        return empty
    outs = oc[sel][_starts(mi[sel])]  # one state per match
    n = len(outs)
    c = np.bincount(outs, minlength=4)
    k = PRIOR_WEIGHT
    pc = {o: (c[i] + k * prior[i]) / (n + k) * 100 for i, o in enumerate("WDLT")}   # for the side batting
    if not t1_batting:                                                               # for the side batting first
        pc = dict(W=pc["L"], D=pc["D"], L=pc["W"], T=pc["T"])
    return dict(**pc, n=n, band=band, wickets_used=used_w)


# --------------------------------------------------------------------------- #
# 100 · the win-chance line of one match
# --------------------------------------------------------------------------- #


def _own_states(section_states: pd.DataFrame, match_id: str):
    """This match's rows of the section's states (grouped once and kept with them), or None if it isn't there."""
    cache = _cache_of(section_states)
    groups = cache.get("by_match")
    if groups is None:
        groups = cache["by_match"] = {k: g for k, g in section_states.groupby("match_id", sort=False)}
    g = groups.get(match_id)
    return None if g is None else g.reset_index(drop=True)


def match_line(career, match_id: str, section_states: pd.DataFrame, kind: str) -> pd.DataFrame:
    """The chance for the side batting first at the start of each innings and after every wicket of this match."""
    own = _own_states(section_states, match_id)
    if own is None:  # not one of the section's matches: work it out on its own
        own = states(career, [match_id])
    if own.empty:
        return pd.DataFrame(columns=["step", "label", "innings_no", "wickets", "score", "W", "D", "L", "T", "n"])
    rows = []
    t2 = own.team2.iloc[0]
    t1 = own.team1.iloc[0]
    for i, s in enumerate(own.itertuples()):
        ch = chance(section_states, s.innings_no, s.t1_batting, s.wickets, s.lead, kind, exclude=match_id)
        side = t1 if s.t1_batting else t2
        label = (f"Start of innings {s.innings_no} ({side})" if s.wickets == 0 else
                 f"{side} {s.score}/{s.wickets}")
        rows.append(dict(step=i, label=label, innings_no=s.innings_no, wickets=s.wickets, score=s.score, **ch))
    d = pd.DataFrame(rows)
    d.attrs.update(team1=t1, team2=t2, outcome=own.outcome.iloc[0])
    return d


def _as_drawn(ch: pd.Series) -> pd.Series:
    """A chance line as the chart draws it: a spot no earlier game reached keeps the point before it (the first ones
    the point after), so a sentence about the line never lands on a blank (found on the owner's save: "from 31% to
    nan%", a swing worked from a made-up average where the line had no figure)."""
    return pd.Series(ch, dtype=float).reset_index(drop=True).ffill().bfill()


def biggest_swing(line: pd.DataFrame, multi: bool = False) -> dict | None:
    """The step where the side batting first's chance moved most, on the line as drawn (over several days a draw counts as
    half a win, as in the match page's tug of war: 22 December, so the page and its sentence say the same numbers): `at` the point it was measured
    at, `since` the real point before it, and `where` the stretch in words. The chance is worked out at the start of
    each innings and after every wicket, so a swing measured at a wicket happened in the stand before it (found by the
    deep check, 19 December: "the turning point came at India 164/7: South Africa's chance went from 95% to 66%", as
    if India losing a wicket had cost South Africa; it was India's stand of 67 since 97/6)."""
    w = _as_drawn(line.W + (line.D.fillna(0) + line["T"].fillna(0)) / 2 if multi else line.W).to_numpy()
    if len(w) < 2 or not np.isfinite(w).any():
        return None
    diffs = np.diff(w)
    i = int(np.argmax(np.abs(diffs)))
    real = pd.Series(line.W, dtype=float).to_numpy()
    j = i
    while j > 0 and not np.isfinite(real[j]):   # (a blank keeps the point before it: the stretch starts there)
        j -= 1
    since, at = str(line.label.iloc[j]), str(line.label.iloc[i + 1])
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


def lowest_for_winner(line: pd.DataFrame) -> tuple[float, str] | None:
    """The winner's lowest chance during the match (a comeback when it was low), on the line as drawn."""
    out = line.attrs.get("outcome")
    if out not in ("W", "L") or line.empty:
        return None
    ch = _as_drawn(line.W if out == "W" else line.L)
    if not np.isfinite(ch).any():
        return None
    i = int(np.nanargmin(ch.to_numpy()))
    return float(ch.iloc[i]), line.label.iloc[i]


def line_points(line: pd.DataFrame, result: str = "", multi: bool = True) -> pd.DataFrame:
    """The points a win-chance chart draws: the line as worked out, where a spot no earlier game reached keeps the
    point before it (its note says so), and, once the match is over, a last point at the result (100% for the
    winner; a tie in one-day cricket is 50% for each side, a single line)."""
    d = line[["label", "W", "D", "L", "T", "n"]].copy().reset_index(drop=True)
    blank = d.W.isna()
    d["note"] = [f"from {int(n)} similar game{'s' if int(n) != 1 else ''}" for n in d.n.fillna(0)]
    d.loc[blank, "note"] = "no earlier game reached this spot: kept from the point before"
    d[["W", "D", "L", "T"]] = d[["W", "D", "L", "T"]].ffill()
    d.loc[blank & d.W.isna(), "note"] = "no earlier game reached this spot"
    d[["W", "D", "L", "T"]] = d[["W", "D", "L", "T"]].bfill()
    out = line.attrs.get("outcome")
    if out in ("W", "D", "L", "T") and len(d):
        end = {k: 100.0 if k == out else 0.0 for k in "WDLT"}
        if out == "T" and not multi:
            end = dict(W=50.0, D=0.0, L=50.0, T=0.0)
        d = pd.concat([d, pd.DataFrame([dict(label=f"Result: {result}" if result else "Result", n=np.nan,
                                            note="the result", **end)])], ignore_index=True)
    return d


# --------------------------------------------------------------------------- #
# 108 · chase calculator
# --------------------------------------------------------------------------- #


def chase_chance(st_: pd.DataFrame, kind: str, target: int, score: int, wickets: int) -> dict:
    """The chasing side's chance: last innings, target and runs so far.  One-day games:
    the 2nd innings.  Multi-day games: the 4th innings (the side batting first
    batted 1st and 3rd in the usual order)."""
    if kind == "multi":
        innings_no, t1_bat = 4, False
    else:
        innings_no, t1_bat = 2, False
    lead = (target - 1) - score  # the side batting first's runs minus the chasers'
    ch = chance(st_, innings_no, t1_bat, wickets, lead, kind)
    # from the chasing side's point of view
    return dict(win=ch["L"], draw=ch["D"], lose=ch["W"], tie=ch["T"], n=ch["n"], band=ch["band"],
                wickets_used=ch["wickets_used"])


# --------------------------------------------------------------------------- #
# 137 · first-innings lead (multi-day)
# --------------------------------------------------------------------------- #

LEAD_BANDS = [(0, 49), (50, 99), (100, 199), (200, 299), (300, None)]


def first_innings_lead(career, ids) -> pd.DataFrame:
    """For each size of first-innings lead: how often the side with the lead won, drew and lost."""
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.result_type != "no result")]
    inn = career.innings[career.innings.match_id.isin(m.match_id) & (career.innings.team_innings == 1)]
    first = inn.pivot_table(index="match_id", columns="team", values="runs", aggfunc="sum")
    rows = []
    for r in m.itertuples():
        if r.match_id not in first.index:
            continue
        a, b = first.loc[r.match_id].get(r.home, np.nan), first.loc[r.match_id].get(r.away, np.nan)
        if not (np.isfinite(a) and np.isfinite(b)) or a == b:
            continue
        leader, lead = (r.home, a - b) if a > b else (r.away, b - a)
        out = "W" if r.winner == leader else "L" if r.winner else "D" if r.result_type == "draw" else "T"
        rows.append((leader, lead, out))
    d = pd.DataFrame(rows, columns=["leader", "lead", "outcome"])
    out = []
    for lo, hi in LEAD_BANDS:
        x = d[(d.lead >= lo) & ((d.lead <= hi) if hi is not None else True)]
        n = len(x)
        c = x.outcome.value_counts()
        out.append(dict(band=f"{lo}+" if hi is None else f"{lo}–{hi}", matches=n,
                        won=c.get("W", 0) / n * 100 if n else np.nan, drawn=c.get("D", 0) / n * 100 if n else np.nan,
                        lost=c.get("L", 0) / n * 100 if n else np.nan))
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


def _chance(career, ids, g, ra: float, rb: float, mine: str, opp: str, venue: str, scale: float = 1.0, trust: dict | None = None) -> dict:
    """The steps of `predict` from the two ratings and the games (in the order played) it's based on. `scale`: how
    far the ratings' chances are trusted in this competition (rankings.chance_scale); `trust`: how far form, head to head and
    home ground are beside them (rankings.nudge_trust; None, with no ratings to stand beside: in full)."""
    from . import teamplay as TP
    from .rankings import form_nudge, ground_nudge, met_nudge, trust_said, win_chance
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
    nudge("Form", "form", f"won {wa} of their last {len(last[mine])} v {wb} of {len(last[opp])}", form_nudge(wa, wb))
    hrec = TP.record(g[(g.team == mine) & (g.opponent == opp)])
    if hrec["decided"] >= 3:
        nudge("Head to head", "met", f"{TP.wdl(hrec)} in {counted(hrec['played'], 'meeting')}", met_nudge(hrec["won"], hrec["decided"]))
    if venue in ("home", "away"):
        rec = TP.record(g[g.venue == "home"])
        share = f"home sides win {rec['win_pct']:.0f}% here" if rec["decided"] else "nobody has played at home here yet"
        nudge("Venue", "ground", f"{'at home' if venue == 'home' else 'away'} ({share})", ground_nudge(rec["won"], rec["decided"], venue))
    multi = TP.is_multi(g)
    d = draw_rate(career, ids) if multi else 0.0
    return dict(win=p * (1 - d) * 100, draw=d * 100, lose=(1 - p) * (1 - d) * 100, steps=steps, multi=multi)


def chances_before(career, team: str) -> pd.DataFrame:
    """Every match the team has played, with the chance it had before the match started: worked out exactly as the
    site's chance is before the two elevens are weighed in (ratings, form, head to head, venue), from only the matches
    played before it in that competition (the ratings as they stood then). One row per match: match_id, date, format, section, opponent,
    venue, win, draw, lose, outcome."""
    from . import teamplay as TP
    from .keep import on_career
    from .records import by_played
    from .rankings import chance_scale, nudge_trust, team_elo

    def make():
        m = career.matches
        mine = m[((m.home == team) | (m.away == team)) & (m.result_type != "no result")]
        rows = []
        for sec, ms in mine.groupby("section", sort=False):
            all_ids = m[m.section == sec].match_id
            g_all = by_played(career, TP.games(career, all_ids)).reset_index(drop=True)
            order = list(dict.fromkeys(g_all.match_id))
            pos = {mid: i for i, mid in enumerate(order)}
            start: dict = {}
            for i, mid in enumerate(g_all.match_id):
                start.setdefault(mid, i)
            _, hist = team_elo(career, sec)
            before = hist.set_index(["match_id", "team"]).before
            for r in ms.itertuples():
                if r.match_id not in pos:
                    continue
                k = pos[r.match_id]
                earlier = order[:k]                      # every match played before it, in the order played
                g = g_all.iloc[:start[r.match_id]]       # their rows (the rows are in that order, a match's together)
                opp = r.away if r.home == team else r.home
                ra = float(before.get((r.match_id, team), 1500.0))
                rb = float(before.get((r.match_id, opp), 1500.0))
                row = g_all[(g_all.match_id == r.match_id) & (g_all.team == team)]
                venue = row.venue.iloc[0] if len(row) else "neutral"
                outcome = row.outcome.iloc[0] if len(row) else ""
                # (weighed as it would have been then: from the games before this one only)
                c = _chance(career, earlier, g, ra, rb, team, opp, venue, chance_scale(career, sec, before=r.date)["scale"],
                            nudge_trust(career, sec, before=pd.Timestamp(year=r.date.year, month=1, day=1)))
                rows.append(dict(match_id=r.match_id, date=r.date, format=r.format, section=sec, opponent=opp,
                                 venue=venue, win=c["win"], draw=c["draw"], lose=c["lose"], outcome=outcome))
        cols = ["match_id", "date", "format", "section", "opponent", "venue", "win", "draw", "lose", "outcome"]
        return pd.DataFrame(rows, columns=cols).sort_values(["date", "match_id"]).reset_index(drop=True)
    return on_career(career, ("chances_before", team), make)


def prediction_record(career, team: str) -> dict:
    """How good the chances are, from `chances_before`: in each format, how often the side the chance favoured won
    (games with a winner only), and how that changes with how sure the chance was."""
    c = chances_before(career, team)
    c = c[c.outcome.isin(["W", "L"])]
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
# 102 · match rating · 101 · match report
# --------------------------------------------------------------------------- #


def match_rating(career, match_id: str, line: pd.DataFrame | None = None) -> tuple[float, list[str]]:
    """0-10 for how exciting a match was, with the reasons."""
    from .stats import bars_for
    r = career.matches.set_index("match_id").loc[match_id]
    kind = KIND.get(r.format, "t20")
    bar = bars_for(kind)
    pts, why = 0.0, []
    if r.result_type == "tie" or r.super_over:
        pts += 3.5
        why.append("tied" + (" and a super over" if r.super_over else ""))
    elif pd.notna(r.margin_runs) and r.winner and not r.innings_win:
        close = bar["close_runs"]
        if r.margin_runs < close:
            pts += 3 * (1 - r.margin_runs / close) + 1
            why.append(f"won by only {int(r.margin_runs)} run{'s' if r.margin_runs != 1 else ''}")
    elif pd.notna(r.margin_wickets) and r.winner and r.margin_wickets <= 2:
        pts += 3 if r.margin_wickets == 1 else 2
        why.append(f"won by {int(r.margin_wickets)} wicket{'s' if r.margin_wickets > 1 else ''}")
    if r.result_type == "draw":
        inn = career.innings[career.innings.match_id == match_id].sort_values("innings_no")
        if len(inn) == 4 and inn.wickets.iloc[-1] >= 8:
            pts += 3
            why.append(f"drawn with {int(inn.wickets.iloc[-1])} down")
    if line is not None:
        low = lowest_for_winner(line)
        if low and np.isfinite(low[0]) and low[0] < 30:
            pts += 2.5 * (1 - low[0] / 30)
            why.append(f"a comeback from {low[0]:.0f}% at {point_words(low[1])}")
    if r.knockout:
        pts += 2 if r.stage == "Final" else 1
        why.append("a final" if r.stage == "Final" else "a knockout")
    b = career.batting[(career.batting.match_id == match_id)]
    w = career.bowling[career.bowling.match_id == match_id]
    if (b.runs >= 100).any():
        pts += 0.5
        why.append("a hundred")
    if (w.wickets >= bar["headline_haul"]).any():
        pts += 0.5
        why.append(f"{a_an(int(w.wickets.max()))} {int(w.wickets.max())}-wicket haul")
    inn = career.innings[career.innings.match_id == match_id]
    if kind != "multi" and len(inn) == 2 and inn.runs.min() >= (180 if kind == "t20" else 320):
        pts += 1
        why.append("both sides scored big")
    return float(min(10.0, round(pts, 1))), why


def match_report(career, match_id: str, line: pd.DataFrame | None = None) -> str:
    """A few sentences on how the match went, from its facts."""
    from . import partnerships as P
    from .analysis import collapses
    r = career.matches.set_index("match_id").loc[match_id]
    inn = career.innings[career.innings.match_id == match_id].sort_values("innings_no")
    if inn.empty:
        return ""
    bat = career.batting[(career.batting.match_id == match_id) & career.batting.did_bat]
    bowl = career.bowling[career.bowling.match_id == match_id]
    stands = P.stands(career, [match_id])
    sents = []
    first = inn.iloc[0]

    def tot(i):
        return f"{i.runs}" if i.all_out else f"{i.runs}/{i.wickets}{' declared' if i.declared else ''}"

    # the first innings: a collapse and recovery, or a big score
    col = collapses(career, [match_id], first.team)
    col = col[col.innings_no == first.innings_no]
    big = stands[(stands.innings_no == first.innings_no)].sort_values("runs", ascending=False).head(1)
    top1 = bat[bat.innings_no == first.innings_no].sort_values("runs", ascending=False).head(1)
    s = "Not a ball was bowled" if never_began(first) else f"{first.team} made {tot(first)}"
    lead_by = (f", led by {poss(top1.player.iloc[0])} {top1.runs.iloc[0]}{'' if top1.out.iloc[0] else '*'}"
               if len(top1) and top1.runs.iloc[0] >= 30 else "")
    if len(col):
        c0 = col.iloc[0]
        end_score = int(c0.to_score.split("/")[0])
        if end_score >= first.runs - 5:  # the slide came at the very end of the innings
            s += f"{lead_by}, losing {counted(c0.wickets, 'wicket')} for {c0.runs} at the end"
        else:
            s += f" after sliding from {c0.from_score} to {c0.to_score}"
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
        t = bat[bat.innings_no == i.innings_no].sort_values("runs", ascending=False).head(1)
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
                lead_ = f"{ahead} take an unbeatable {up}–{down} lead"
            else:
                lead_ = f"{ahead} lead the series {up}–{down}" if up > down else f"the series is level at {up}–{down}"
            sents.append(lead_[0].upper() + lead_[1:] + ".")
    return " ".join(sents)


def best_matches(career, ids, top: int = 15, only=None) -> pd.DataFrame:
    """Every match in these ids rated for excitement, best first (`only`: rate just these of them, still judged
    against all of `ids`, e.g. one season of a section)."""
    m = career.matches[career.matches.match_id.isin(ids)]
    if only is not None:
        m = m[m.match_id.isin(only)]
    if m.empty:
        return pd.DataFrame(columns=["match_id", "date", "home", "away", "result", "rating", "why"])
    kind = kind_of_ids(career, ids)
    st_ = states(career, ids)
    rows = []
    for r in m.itertuples():
        line = match_line(career, r.match_id, st_, kind)
        score, why = match_rating(career, r.match_id, line)
        rows.append(dict(match_id=r.match_id, date=r.date, home=r.home, away=r.away, result=r.result, stage=r.stage,
                         rating=score, why=", ".join(why)))
    return pd.DataFrame(rows).sort_values(["rating", "date"], ascending=[False, False]).head(top).reset_index(drop=True)


def comebacks(career, ids, team: str = "", below: float = 25.0) -> pd.DataFrame:
    """Wins where the winner's chance fell under `below` % at some point."""
    m = career.matches[career.matches.match_id.isin(ids) & (career.matches.winner != "")]
    if team:
        m = m[m.winner == team]
    kind = kind_of_ids(career, ids)
    st_ = states(career, ids)
    rows = []
    for r in m.itertuples():
        line = match_line(career, r.match_id, st_, kind)
        low = lowest_for_winner(line)
        if low and np.isfinite(low[0]) and low[0] < below:
            rows.append(dict(match_id=r.match_id, date=r.date, winner=r.winner, loser=r.loser, low=low[0], at=low[1],
                             result=r.result))
    return pd.DataFrame(rows, columns=["match_id", "date", "winner", "loser", "low", "at", "result"]).sort_values("low") \
        .reset_index(drop=True)

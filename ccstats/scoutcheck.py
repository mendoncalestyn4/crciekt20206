"""Scouting that checks itself (round 9, B7; the owner's pick of 23 December): how far a domestic number can be trusted.

* What a domestic average turns into, competition by competition: the players who have played both, what they average in
  each, and what Scouting makes of an average there.
* How much of a difference between two players carries over at all (worth.carry): economy does, an average hardly.
* The score of past call-ups: everyone who came in with a record in the feeder cricket first, what Scouting's numbers
  would have expected of them on that day, and what they did in their first innings here.
* How new players start: their first innings against the usual at the same places."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import scouting as SC
from . import worth as W

FIRST = 15           # innings (or bowling innings) a call-up is judged on
LEAST = {"bat": 5, "bowl": 4}      # of them before a call-up is judged
BEFORE = {"bat": 6, "bowl": 5}     # innings in the feeder cricket before the debut to have expected anything
WINDOW = 600         # days into the career before a first appearance is surely a debut
NEAR = {"bat": 0.15, "bowl": 0.15}      # within this of what was expected: "about as expected"


def conversions(career, team: str, section: str) -> list[dict]:
    """Each competition that feeds this one: {feeder, players (with a real record at both), there, here (their averages,
    measured), fifty (what Scouting makes of a batting average of 50 there), thirty (of a bowling average of 30), pace}."""
    out = []
    for f in SC.feeders(career, team, section):
        if f == section:
            continue
        c = SC.conversion(career, section, f)
        out.append(dict(feeder=f, players=int(c["players"]["bat"]), bowlers=int(c["players"]["bowl"]),
                        measured=None if not np.isfinite(c["measured"]["bat"]) else float(-c["measured"]["bat"] * 100),
                        measured_bowl=None if not np.isfinite(c["measured"]["bowl"]) else float(c["measured"]["bowl"] * 100),
                        used=float(-c["bat"] * 100), used_bowl=float(c["bowl"] * 100), fifty=50 * (1 - c["bat"]), thirty=30 * (1 + c["bowl"])))
    return out


def _debuts(career, section: str) -> pd.DataFrame:
    """Everyone who first appeared here after the career's first WINDOW days in the competition: player, date, team."""
    m = career.matches[career.matches.section == section]
    if m.empty:
        return pd.DataFrame(columns=["player", "date", "team"])
    a = career.batting[career.batting.match_id.isin(set(m.match_id))]
    a = a.assign(date=a.match_id.map(m.set_index("match_id").date)).sort_values(["date", "match_id"], kind="stable")
    f = a.groupby("player").first().reset_index()[["player", "date", "team"]]
    return f[f.date > m.date.min() + pd.Timedelta(days=WINDOW)]


def call_ups(career, section: str, team: str = "") -> pd.DataFrame:
    """One row per call-up and job, the latest first: player, team, date, job ("bat"/"bowl"), before (innings in the
    feeder cricket), was (the average there), expected (as Scouting counts it: converted and settled), did (the average
    over the first FIRST innings here), inns, ratio (did ÷ expected, turned round for bowlers: over 1 is better),
    verdict. `team` "": every side's."""
    from .keep import on_career
    d = on_career(career, ("call_ups", section), lambda: _call_ups(career, section))
    return (d[d.team == team] if team else d).reset_index(drop=True)


def _call_ups(career, section: str) -> pd.DataFrame:
    cols = ["player", "team", "date", "job", "before", "was", "expected", "did", "inns", "ratio", "verdict"]
    s = SC.sections(career)
    new = _debuts(career, section)
    if section not in s.index or new.empty:
        return pd.DataFrame(columns=cols)
    kind = s.kind[section]
    shrink = SC.SHRINK[kind]
    who = SC.countries(career)
    shared = set(who[who.shared].player) if len(who) else set()
    m = career.matches.set_index("match_id")
    here = set(career.matches[career.matches.section == section].match_id)
    order = {x: i for i, x in enumerate(career.matches.sort_values(["date", "match_id"]).match_id)}
    names = set(new.player) - shared                 # (a shared name's games elsewhere could be another man's)
    b = career.batting[career.batting.player.isin(names) & career.batting.did_bat & (career.batting.position <= 7)]
    w = career.bowling[career.bowling.player.isin(names) & (career.bowling.balls >= 12)]
    b, w = (t.assign(section=t.match_id.map(m.section), date=t.match_id.map(m.date), o=t.match_id.map(order)).sort_values(["o", "innings_no"], kind="stable") for t in (b, w))
    bats, bowls = dict(tuple(b.groupby("player"))), dict(tuple(w.groupby("player")))
    base = {}
    rows = []
    for r in new.itertuples():
        if r.player not in names:
            continue
        feed = [f for f in SC.feeders(career, r.team, section) if f != section]
        if not feed:
            continue
        for job, t in (("bat", bats.get(r.player)), ("bowl", bowls.get(r.player))):
            if t is None:
                continue
            old = t[t.section.isin(feed) & (t.date < r.date)]
            first = t[t.match_id.isin(here)].head(FIRST)
            if len(old) < BEFORE[job] or len(first) < LEAST[job]:
                continue
            key, up = ("bat", -1) if job == "bat" else ("bowl", 1)
            num = den = plain = usual = 0.0
            for f, g in old.groupby("section"):
                c = SC.conversion(career, section, f)[key]
                if f not in base:
                    base[f] = SC._base(career, career.matches[career.matches.section == f].match_id)
                k = g.out.sum() if job == "bat" else g.wickets.sum()
                num, den, plain = num + g.runs.sum() * (1 + up * c), den + k, plain + g.runs.sum()
                usual += len(g) * base[f]["avg" if job == "bat" else "bowl_avg"] * (1 + up * c)
            usual /= len(old)
            got = first.out.sum() if job == "bat" else first.wickets.sum()
            if den < 3 or got < 2:
                continue
            expected, did = (num + shrink * usual) / (den + shrink), first.runs.sum() / got
            ratio = did / expected if job == "bat" else expected / did if did else np.nan
            rows.append(dict(player=r.player, team=r.team, date=r.date, job=job, before=len(old), was=plain / den, expected=float(expected), did=float(did),
                             inns=len(first), ratio=float(ratio),
                             verdict="as expected" if abs(ratio - 1) <= NEAR[job] else "better" if ratio > 1 else "worse"))
    d = pd.DataFrame(rows, columns=cols)
    return d.sort_values(["date", "player", "job"], ascending=[False, True, True]).reset_index(drop=True)


def score(d: pd.DataFrame, job: str) -> dict | None:
    """The score of those call-ups in one job: {n, better, as_expected, worse, expected, did (the middle ones), link (how
    well the expected number went with what they did, -1 to 1)}; None with fewer than three."""
    q = d[(d.job == job) & d.ratio.astype(float).notna()]
    if len(q) < 3:
        return None
    v = q.verdict.value_counts()
    link = float(np.corrcoef(q.expected, q.did)[0, 1]) if len(q) >= 8 and q.expected.std() > 0 and q.did.std() > 0 else np.nan
    return dict(n=len(q), better=int(v.get("better", 0)), as_expected=int(v.get("as expected", 0)), worse=int(v.get("worse", 0)),
                expected=float(q.expected.median()), did=float(q.did.median()), link=link)


def trust(link: float, n: int) -> str:
    """How far the expected number can be trusted, in words."""
    if not np.isfinite(link) or n < 8:
        return "too few call-ups yet to say how far to trust it"
    if link >= 0.5:
        return "it has said a lot about how they did"
    if link >= 0.25:
        return "it has said something about how they did"
    return "it has said almost nothing about how they did, so give a new player time whatever the number says"


def starts(career, section: str, team: str = "") -> dict | None:
    """How new batters start here against the usual at their places: {players, blocks: [{label, innings, average, usual,
    share (%)}]}; `team`: only that side's. None with no new batter."""
    d = W.newcomers(career, section)
    if team:
        d = d[d.team == team]
    if d.empty:
        return None
    out = []
    for lo, hi, label in ((1, 5, "Innings 1–5"), (6, 10, "Innings 6–10"), (11, 20, "Innings 11–20"), (21, 10 ** 6, "After 20")):
        q = d[(d.k >= lo) & (d.k <= hi)]
        outs = int(q.out.sum())
        if outs < 5:
            continue
        usual = float((q.out * q.usual).sum() / outs)
        out.append(dict(label=label, innings=len(q), average=float(q.runs.sum() / outs), usual=usual, share=float(q.runs.sum() / outs / usual * 100)))
    return dict(players=int(d.player.nunique()), blocks=out) if out else None

"""Who scores when the side is in trouble (round 9, B11; the owner's pick of 23 December: "Clutch" and rescue acts made
one). In trouble: a batter coming in at no. 4 to 8 with the side under 60% of the score that wicket usually falls at in
that competition (30 for 3 where 100 is usual).

Everybody is set against their own innings when coming in at any other score. How much players really differ in it is
measured first (realluck.trait), and on the owner's save that's nothing in Tests and ODIs and a little in T20Is: the
ones who score at 30 for 3 are the ones who score anyway. (The first look, on 22 December, had called it real: it had
compared the averages in trouble in two halves of the innings, which go together because good batters are good in both. The
gap between trouble and their usual is what has to repeat, and it doesn't.) So the list is put in order by the average to
expect in trouble: their own level, what coming in then does to everybody, and as much of their own gap as can be
believed."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import realluck as RL

UNDER = 0.60         # of the usual score at that wicket
PLACES = (4, 8)
LEAST = 5            # innings in trouble to be on the list


def innings(career, ids) -> pd.DataFrame:
    """Every innings by a no. 4 to 8 with the state they came in at: `at` (the score), `down`, `usual` (the middle score
    at that wicket here), `trouble` (True / False)."""
    ids = set(ids)
    f = career.fow[career.fow.match_id.isin(ids)]
    b = career.batting
    b = b[b.match_id.isin(ids) & b.did_bat & b.position.between(*PLACES)]
    if f.empty or b.empty:
        return b.assign(at=np.nan, down=0, usual=np.nan, trouble=False)
    med = f.groupby("wicket").score.median()
    e = f.drop_duplicates(["match_id", "innings_no", "wicket"])[["match_id", "innings_no", "wicket", "score"]]
    b = b.assign(down=b.position - 2).merge(e.rename(columns={"wicket": "down", "score": "at"}), on=["match_id", "innings_no", "down"], how="left")
    b = b[b["at"].notna()]
    b = b.assign(usual=b.down.map(med))
    return b.assign(trouble=b["at"] < UNDER * b.usual)


def table(career, ids) -> pd.DataFrame:
    """Everybody with LEAST innings in trouble, the best to have in first: player, team, inns, runs, outs, average
    (in trouble), other_inns, otherwise (the average coming in at any other score), share (their average in trouble as a % of
    otherwise), expect (the average to expect in trouble), state (real / luck / early), sure, best (score)."""
    cols = ["player", "team", "inns", "runs", "outs", "average", "other_inns", "otherwise", "share", "expect", "state", "sure", "best"]
    b = innings(career, ids)
    if not b.trouble.any():
        return pd.DataFrame(columns=cols)
    tot = b.groupby("player").agg(r=("runs", "sum"), o=("out", "sum"))
    a = tot.r / tot.o.clip(lower=1)
    b = b.assign(y=b.runs - b.out.astype(int) * b.player.map(a), g=np.where(b.trouble, "trouble", "other"))
    t = RL.trait(b, "g")
    usual = b.runs.sum() / max(b.out.sum(), 1)
    q = b[b.trouble]
    rows = []
    for p, x in b.groupby("player", sort=False):
        i, o = x[x.trouble], x[~x.trouble]
        if len(i) < LEAST:
            continue
        outs, oo = int(i.out.sum()), int(o.out.sum())
        j = RL.split(t, x, "g", "trouble", against_all=True, least=RL.MATTERS["bat"] * float(a[p]))    # (beyond what it does to everybody)
        # the average to expect: their own (settled by ten innings at the usual here), moved by the gap to expect in trouble
        settled = (x.runs.sum() + 10 * usual) / (x.out.sum() + 10)
        gap = j["expect"] if j["expect"] is not None else t["mean"].get("trouble", 0.0)
        per_out = max(i.out.mean(), 0.5)
        n = len(x)
        rows.append(dict(player=p, team=x.team.iloc[-1], inns=len(i), runs=int(i.runs.sum()), outs=outs, average=i.runs.sum() / outs if outs else np.nan,
                         other_inns=len(o), otherwise=o.runs.sum() / oo if oo else np.nan,
                         share=(i.runs.sum() / outs) / (o.runs.sum() / oo) * 100 if outs and oo and o.runs.sum() else np.nan,
                         expect=float(max(settled + gap * (n - len(i)) / n / per_out, 0)), state=j["state"], sure=j["sure"],
                         best=f"{int(i.runs.max())}{'' if i.loc[i.runs.idxmax(), 'out'] else '*'}"))
    d = pd.DataFrame(rows, columns=cols).sort_values(["expect", "player"], ascending=[False, True]).reset_index(drop=True)
    d.attrs.update(usual=float(q.runs.sum() / max(q.out.sum(), 1)), otherwise=float(b[~b.trouble].runs.sum() / max(b[~b.trouble].out.sum(), 1)),
                   everybody=float(t["mean"].get("trouble", 0.0)), real_spread=float(np.sqrt(t["tau2"])), innings=int(b.trouble.sum()))
    return d


def rescues(career, ids, top: int = 12) -> pd.DataFrame:
    """The best innings played by somebody who came in with the side in trouble: player, team, runs, out, balls, at, down,
    against, date, match_id, result (won, lost, drawn, tied, no result: their side's); the most runs first."""
    b = innings(career, ids)
    q = b[b.trouble]
    m = career.matches.set_index("match_id")
    winner, kind = q.match_id.map(m.winner), q.match_id.map(m.result_type)
    q = q.assign(_r=q.runs * 2 + (~q.out.astype(bool)), date=q.match_id.map(m.date),
                 result=["won" if w == t else "lost" if w else {"draw": "drawn", "tie": "tied"}.get(k, str(k)) for w, t, k in zip(winner, q.team, kind)])
    q = q.sort_values(["_r", "balls", "date"], ascending=[False, True, True], kind="stable").head(top)
    return q[["player", "team", "runs", "out", "balls", "at", "down", "opposition", "date", "match_id", "result"]].rename(columns={"opposition": "against"}).reset_index(drop=True)

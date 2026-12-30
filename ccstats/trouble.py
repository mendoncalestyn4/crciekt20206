"""Who scores when the side is in trouble (round 9, B11; the owner's pick of 23 December: "Clutch" and rescue acts made
one). In trouble: a batter coming in at no. 4 to 8 with the score in the lowest quarter of all the scores at that wicket in
that competition: ccstats/walkin.py's rule, the same as the four scoreboards on a player's page (the owner, 24 December: "wherever
it's based on when they come". It was "under 60% of the usual score" here and "3 down for 40 or fewer" on a player's page).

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
from . import walkin as WK

PLACES = (4, 8)
LEAST = 5            # innings in trouble to be on the list


def innings(career, ids) -> pd.DataFrame:
    """Every innings by a no. 4 to 8 with the state they came in at: `at` (the score), `down`, `trouble` (True / False), `section`, and `base` (the
    runs per time out of all of them there). An innings where a competition has had too few scores at that wicket to say (walkin.LEAST) is left out."""
    ids = set(ids)
    sec = career.matches.set_index("match_id").section
    f = career.fow[career.fow.match_id.isin(ids)]
    b = career.batting
    b = b[b.match_id.isin(ids) & b.did_bat & b.position.between(*PLACES)]
    b = b.assign(section=b.match_id.map(sec))
    if f.empty or b.empty:
        return b.iloc[:0].assign(at=np.nan, down=0, trouble=False, base=np.nan)
    e = f.drop_duplicates(["match_id", "innings_no", "wicket"])[["match_id", "innings_no", "wicket", "score"]]
    b = b.assign(down=b.position - 2).merge(e.rename(columns={"wicket": "down", "score": "at"}), on=["match_id", "innings_no", "down"], how="left")
    b = b.assign(q=WK.quarter(career, b.assign(came_in_wickets=b.down, came_in_score=b["at"])))
    b = b[b.q >= 0]
    g = b.groupby("section")
    return b.assign(trouble=b.q == 0, base=g.runs.transform("sum") / g.out.transform("sum").clip(lower=1))


def table(career, ids) -> pd.DataFrame:
    """Everybody in a side to bat with LEAST innings in trouble, the best to have in first: player, team, inns, runs, outs, average
    (in trouble), other_inns, otherwise (the average coming in at any other score), share (their average in trouble as a % of
    otherwise), expect (the average to expect in trouble), index (that, 100 = what everybody averages there), state (real / luck /
    early), sure, best (score). Several competitions: each innings is counted against its own competition's usual, otherwise is
    weighed to where the trouble was, `expect` is None and the list goes by `index`."""
    from . import together as TG
    from . import whatfor as WF
    cols = ["player", "team", "inns", "runs", "outs", "average", "other_inns", "otherwise", "share", "expect", "index", "state", "sure", "best"]
    b = innings(career, ids)
    if not b.trouble.any():
        return pd.DataFrame(columns=cols)
    secs = list(dict.fromkeys(b.section))
    one = len(secs) == 1
    # every innings in the unit of its own competition: 1 = the usual average there
    k = [b.player, b.section]
    own = b.runs.groupby(k).transform("sum") / b.out.astype(int).groupby(k).transform("sum").clip(lower=1)
    b = b.assign(u=b.runs / b.base, own=own / b.base, g=np.where(b.trouble, "trouble", "other"))
    b["y"] = b.u - b.out.astype(int) * b.own
    t = RL.trait(b, "g")
    q, o_ = b[b.trouble], b[~b.trouble]
    both = TG.beside(b, b.trouble, ~b.trouble, "runs", "out")
    rows = []
    # (each batter's own rows by their numbers: 24 December, two tables for everybody who ever batted took two seconds)
    can, beside = WF.who(career, secs, "bat"), {p: (float(x), float(y)) for p, x, y in zip(both.index.tolist(), both.this.tolist(), both.rest.tolist())}
    u, y, own, base, out, runs = (b[c].to_numpy(dtype=float) for c in ("u", "y", "own", "base", "out", "runs"))
    in_it, team = b.trouble.to_numpy(dtype=bool), b.team.tolist()
    for p, at in ((p, np.asarray(at)) for p, at in b.groupby("player", sort=False).indices.items() if p in can):
        i = at[in_it[at]]
        n, k = len(at), len(i)
        if k < LEAST:
            continue
        outs = int(out[i].sum())
        j = RL.judge(t, str(p), "trouble", k, float(k), float(y[i].sum()), n, float(n), float(y[at].sum()), True, True, RL.MATTERS["bat"] * float(own[at].mean()))    # (beyond what it does to everybody)
        # the average to expect: their own (settled by ten innings at the usual here), moved by the gap to expect in trouble
        settled = (u[at].sum() + 10) / (out[at].sum() + 10)
        gap = j["expect"] if j["expect"] is not None else t["mean"].get("trouble", 0.0)
        index = float(max(settled + gap * (n - k) / n / max(out[i].mean(), 0.5), 0))
        this, rest = beside.get(p, (np.nan, np.nan))
        top = i[int(np.argmax(runs[i]))]
        rows.append(dict(player=p, team=team[at[-1]], inns=k, runs=int(runs[i].sum()), outs=outs, average=runs[i].sum() / outs if outs else np.nan,
                         other_inns=n - k, otherwise=rest, share=this / rest * 100 if rest > 0 else np.nan,
                         expect=index * float(base[at[0]]) if one else np.nan, index=index * 100, state=j["state"], sure=j["sure"],
                         best=f"{int(runs[top])}{'' if out[top] else '*'}"))
    d = pd.DataFrame(rows, columns=cols).sort_values(["index", "player"], ascending=[False, True]).reset_index(drop=True)
    every = b.assign(player="everybody")
    e = TG.beside(every, every.trouble, ~every.trouble, "runs", "out")
    scale = float(b.base.iloc[0]) if one else 100.0
    d.attrs.update(usual=float(q.runs.sum() / max(q.out.sum(), 1)), otherwise=float(o_.runs.sum() / max(o_.out.sum(), 1)),
                   share=float(e.this.iloc[0] / e.rest.iloc[0] * 100) if len(e) else np.nan, several=not one,
                   everybody=float(t["mean"].get("trouble", 0.0)) * scale, real_spread=float(np.sqrt(t["tau2"])) * scale, innings=int(b.trouble.sum()))
    return d


RESCUE_LEAST = 25          # runs that make an innings a rescue


def rescues(career, ids, top: int = 12) -> pd.DataFrame:
    """The best innings played by somebody who came in with the side in trouble: player, team, runs, out, balls, at, down,
    against, date, match_id, section, result (won, lost, drawn, tied, no result: their side's); the most runs first, in several
    competitions the rarest first (`share`: the share of all the innings there by a no. 4 to 8 that were as good)."""
    from .together import rarity
    b = innings(career, ids)
    b = b.assign(share=rarity(b.runs * 10000.0 - b.balls, b.section)) if len(b) else b.assign(share=np.nan)
    q = b[b.trouble & (b.runs >= RESCUE_LEAST)]          # (8 off 10 was one of "the best rescue innings" of a career's four Tests, 30 December)
    m = career.matches.set_index("match_id")
    winner, kind = q.match_id.map(m.winner), q.match_id.map(m.result_type)
    q = q.assign(date=q.match_id.map(m.date),
                 result=["won" if w == t else "lost" if w else {"draw": "drawn", "tie": "tied"}.get(k, str(k)) for w, t, k in zip(winner, q.team, kind)])
    q = q.assign(_r=q.runs * 2 + (~q.out.astype(bool)))
    by = ["_r"] if q.section.nunique() <= 1 else ["share", "_r"]
    q = q.sort_values([*by, "balls", "date"], ascending=[x == "share" for x in by] + [True, True], kind="stable").head(top)
    return q[["player", "team", "runs", "out", "balls", "at", "down", "opposition", "date", "match_id", "section", "share", "result"]].rename(columns={"opposition": "against"}).reset_index(drop=True)

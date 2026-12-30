"""Partnership breakers (stage 5, your pick of 26 November): which bowlers end big stands, from the fall of wickets.

A stand of `MIN_STAND` runs or more is "broken" by the bowler credited with the wicket that ended it: the batter out is
the one of the pair who isn't in the next stand (or, for the last wicket, the one out), and his dismissal's bowler took
it. A run out ends a stand with no bowler, so it's counted for no one. Innings the scorecard leaves unclear (who batted
with whom unknown, or a batter retired) are left out rather than guessed."""

from __future__ import annotations

import pandas as pd

from . import partnerships as P

MIN_STAND = 50
COLUMNS = ["match_id", "innings_no", "team", "bowler", "batter", "wicket", "runs"]


def broken(career, ids, min_stand: int = MIN_STAND) -> pd.DataFrame:
    """One row per stand of `min_stand`+ ended by a bowler: the bowling side (`team`), the bowler, the batter he got
    out, the wicket and the stand's runs. Worked out once per career for the same matches (every bowler's Player page
    reads the same table)."""
    from . import keep as KEEP
    key = frozenset(map(str, ids))
    return KEEP.on_career(career, ("breakers", min_stand, key), lambda: _broken(career, key, min_stand)).copy()


def _broken(career, ids, min_stand: int) -> pd.DataFrame:
    s = P.stands(career, ids)
    if s.empty:
        return pd.DataFrame(columns=COLUMNS)
    # only the innings with a big stand the scorecard names both batters of (the others can't add a row)
    big = s[(s.runs >= min_stand) & ~s.unbroken.astype(bool) & s.known.astype(bool)]
    keys = set(zip(big.match_id.tolist(), big.innings_no.tolist()))
    s = s[[k in keys for k in zip(s.match_id.tolist(), s.innings_no.tolist())]]
    bat = career.batting
    b_out = bat[bat.out.astype(bool) & bat.match_id.isin({k[0] for k in keys})]
    out: dict = {}   # (match, innings, batter) -> his first row's bowler and how out
    bowlers = b_out["bowler"].tolist() if "bowler" in b_out else [""] * len(b_out)
    hows = b_out["how_out"].tolist() if "how_out" in b_out else [""] * len(b_out)
    for k, bowler, how in zip(zip(b_out.match_id.tolist(), b_out.innings_no.tolist(), b_out.player.tolist()), bowlers, hows):
        out.setdefault(k, (bowler, how))
    # one pass over every stand in order (16 December: a group at a time was most of the time the series marks took)
    s = s.sort_values(["match_id", "innings_no", "wicket"], kind="stable")
    cols = [s[c].tolist() for c in ("match_id", "innings_no", "wicket", "runs", "unbroken", "batter1", "batter2", "known",
                                    "opposition")]
    rows_all = list(zip(*cols))
    rows = []
    for i, (mid, no, w, runs, unbroken, b1, b2, known, opp) in enumerate(rows_all):
        if unbroken or runs < min_stand or not known:
            continue
        nxt = rows_all[i + 1] if i + 1 < len(rows_all) and rows_all[i + 1][0] == mid and rows_all[i + 1][1] == no else None
        if nxt is not None and nxt[7]:
            gone = [b for b in (b1, b2) if b not in (nxt[5], nxt[6])]
        else:
            gone = [b for b in (b1, b2) if (mid, no, b) in out]
        if len(gone) != 1 or (mid, no, gone[0]) not in out:
            continue
        bowler, how = out[(mid, no, gone[0])]
        bowler = str(bowler or "") if bowler == bowler else ""
        if not bowler or "run out" in str(how).lower() or " or " in bowler:
            continue
        rows.append((mid, no, opp, bowler, gone[0], int(w), int(runs)))
    return pd.DataFrame(rows, columns=COLUMNS)


def table(career, ids, team: str = "", min_stand: int = MIN_STAND) -> pd.DataFrame:
    """Bowlers ranked by the big stands they broke: how many, the biggest, the average size, and the matches they've bowled in here (until 30 December
    the matches they broke one in, under the "Mat" that is the matches played in every other table: 24 stands in "23" of his 90). One row
    per bowler with every team he did it for ("A / B", in the order he played for them), so a bowler who changed
    teams has his whole total in one place, as on Stat by stat and his Player page (found by the 20-season test
    career, 27 November); with `team`, only what he did for that team."""
    b = broken(career, ids, min_stand)
    if team:
        b = b[b.team == team]
    cols = ["bowler", "team", "broken", "biggest", "average", "matches"]
    if b.empty:
        return pd.DataFrame(columns=cols)
    when = career.matches.set_index("match_id").date
    b = b.assign(_when=b.match_id.map(when)).sort_values(["_when", "match_id"])
    g = b.groupby("bowler")
    t = pd.DataFrame({"team": g.team.agg(lambda x: " / ".join(dict.fromkeys(x))), "broken": g.size(),
                      "biggest": g.runs.max(), "average": g.runs.mean()}).reset_index()
    w = career.bowling
    w = w[w.match_id.isin(set(ids)) & (w.balls > 0) & w.player.isin(t.bowler)]
    t["matches"] = t.bowler.map((w[w.team == team] if team else w).groupby("player").match_id.nunique()).fillna(0).astype(int)
    return t.sort_values(["broken", "biggest", "bowler"], ascending=[False, False, True]).reset_index(drop=True)[cols]


def _by_bowler(career, ids, min_stand: int) -> dict[str, list[tuple]]:
    """{bowler: [(match, innings, wicket, runs, the batter they got)] of the big stands they broke in these matches, in that order}."""
    out: dict = {}
    d = broken(career, ids, min_stand)
    for mid, no, w, runs, batter, who in zip(*(d[c].tolist() for c in ("match_id", "innings_no", "wicket", "runs", "batter", "bowler"))):
        out.setdefault(who, []).append((mid, no, w, runs, batter))
    return out


def of_player(career, ids, player: str, min_stand: int = MIN_STAND) -> dict:
    """One bowler's line for the Player page: big stands broken, the biggest, and the most often broken partner. (Found once for everybody in each competition.)"""
    from . import keep as KEEP
    mine = []
    for s, own in KEEP.each_section(career, KEEP.sections_of(career, ids), ids):
        here = KEEP.on_career(career, ("breakers_by", s, min_stand), lambda s=s: _by_bowler(career, KEEP.matches_of(career, s), min_stand)).get(player, [])
        some = None if own is None else set(own)
        mine += here if some is None else [x for x in here if x[0] in some]
    if not mine:
        return {"broken": 0}
    top = min(mine, key=lambda x: (-x[3], *x[:3]))
    return {"broken": len(mine), "biggest": int(top[3]), "biggest_batter": str(top[4]),
            "average": round(float(sum(x[3] for x in mine) / len(mine)), 1)}

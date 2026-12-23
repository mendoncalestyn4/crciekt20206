"""Since the last World Cup (round 9, N14; the owner's pick of 23 December): a side's record in one competition since its
last big day, against each opponent, and which jobs in the side are settled and which are still open, so you can see if
you're ready for the next one.

The big day: the last World Cup in ODIs and T20Is, the last World Test Championship final in Tests, and in a league its
last final (a league the table decides: the end of its last finished season). When the side hasn't played since, the one
before it counts, so a league's page shows the season just finished and not an empty box.

A job is settled when the same player (or for a job of two, the same two) did it in seven of ten matches or more,
counting the side's last ten since then; nearly settled from five; else it's open."""

from __future__ import annotations

import pandas as pd

from . import jobs as J
from .stats import series_winners

LAST = 10            # matches that say who has a job now
SETTLED, NEARLY = 0.70, 0.50
CUPS = ("World Cup", "World Test Championship")


def big_days(career, section: str) -> list[dict]:
    """Every big day of a competition, oldest first: {date, label, winner, match}."""
    m = career.matches[career.matches.section == section]
    if m.empty:
        return []
    if m.level.iloc[0] == "International":
        f = m[(m.stage == "Final") & m.event.map(lambda e: any(c in str(e) for c in CUPS))]
    else:
        f = m[m.stage == "Final"]
    out = []
    for r in f.sort_values(["date", "match_id"]).itertuples():
        who = series_winners(f[f.match_id == r.match_id])[0]
        name = str(r.event)
        if "World Cup" in name:
            label = f"the {r.date.year} World Cup"
        elif "Championship Final" in name:
            label = f"the {r.date.year} World Test Championship final"
        else:
            label = f"the {r.season} {name} final"
        out.append(dict(date=r.date, label=label, winner=who, match=str(r.match_id)))
    if not out and m.level.iloc[0] != "International":      # decided by the table: a season over is its big day
        from .seasonal import season_status
        for s, g in m.groupby("season"):
            if season_status(career, section, s) == "complete":
                out.append(dict(date=g.date.max(), label=f"the end of the {s} {section} season", winner="", match=""))
        out.sort(key=lambda x: x["date"])
    return out


def since(career, section: str, team: str) -> dict | None:
    """{label, date, winner, match, waiting (a later big day they haven't played since), played, record, rows, jobs};
    label "" when there hasn't been one yet: then everything so far counts. None when the side hasn't played here."""
    from .records import by_played
    m = career.matches[career.matches.section == section]
    mine = by_played(career, m[(m.home == team) | (m.away == team)].sort_values(["date", "match_id"]))
    if mine.empty:
        return None
    at = dict(label="", date=None, winner="", match="")
    waiting = ""
    for d in reversed(big_days(career, section)):
        if (mine.date > d["date"]).any():
            at = d
            break
        waiting = waiting or d["label"]
    g = mine if at["date"] is None else mine[mine.date > at["date"]]
    who = pd.Series(series_winners(g), index=g.index)      # (a tie settled by a super over stays a tie in a record)
    who = who.where(g.result_type == "win", "")
    opp = g.away.where(g.home == team, g.home)

    def tally(q):
        w, r = who[q.index], q.result_type
        return dict(played=len(q), won=int((w == team).sum()), lost=int(((w != "") & (w != team)).sum()),
                    drawn=int((r == "draw").sum()), tied=int((r == "tie").sum()), no_result=int((~r.isin(["win", "draw", "tie"])).sum()))
    rows = [dict(opponent=o, **tally(q), last=q.date.iloc[-1], last_id=str(q.match_id.iloc[-1])) for o, q in g.groupby(opp)]
    rows.sort(key=lambda r: (-r["played"], r["opponent"]))
    return dict(**at, waiting=waiting, team=team, section=section, played=len(g), record=tally(g), rows=rows,
                jobs=settled_jobs(career, g.match_id, team), counted=min(LAST, len(g)))


def settled_jobs(career, ids, team: str) -> list[dict]:
    """[{job, places, state ("settled"/"nearly"/"open"/"early"), share, of, players [{player, games}], tried}] for the
    side's matches `ids` (in the order played): the last LAST of them say who has each job, all of them how many
    players have tried it. Fewer than four matches: "early"."""
    ids = [str(x) for x in ids]
    last = ids[-LAST:]
    h = J.holders(career, ids, team)
    out = []
    for job, places in J.PLACES.items():
        q = h[h.job == job]
        now = q[q.match_id.isin(set(last))].drop_duplicates(["match_id", "player"])
        used = now.groupby("player").match_id.nunique()
        # the most used first; level, the one who did it last
        when = {p: max(last.index(str(x)) for x in g.match_id) for p, g in now.groupby("player")}
        top = sorted(used.index, key=lambda p: (-used[p], -when[p], p))[:places]
        n = now.match_id.nunique()
        # (judged on the place that changes most: an opener who's always there doesn't settle the other end)
        share = min((used[p] for p in top), default=0) / n if n and len(top) == places else 0.0
        state = "early" if n < 4 else "settled" if share >= SETTLED else "nearly" if share >= NEARLY else "open"
        out.append(dict(job=job, side=J.SIDE[job], places=places, state=state, share=share * 100, of=n,
                        players=[dict(player=p, games=int(used[p])) for p in top], tried=int(q.player.nunique())))
    return out


def said(d: dict) -> str:
    """"Since the 2035 World Cup", "Since the 2037 World Test Championship final", or "So far" with none yet."""
    return f"Since {d['label']}" if d["label"] else "So far (no final yet)"


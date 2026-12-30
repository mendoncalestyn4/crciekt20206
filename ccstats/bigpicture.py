"""Four more questions about a whole competition (round 8, the owner's picks of 18 December), for Insights:

- 12 · what a first-innings lead is worth (Tests and first-class): the result by the lead (tested on the owner's save:
  100-199 ahead won 80%, 200+ ahead 94%, 100-199 behind lost 75%);
- 6 · series momentum: sides 1-0 up (2-0, 2-1...) went on to win the series how often, by series length (tested: 1-0
  up in 3+ match series won 76%, 427 of 565);
- 11 · rain games: how many, how many the rain rule decided, who wins them, your teams' record in them;
- 5 · the prediction record: how often the side the team ratings favoured won, the chance said against what happened
  (fix 1's chances, each worked out before the game from the games before it).

What these count (games, series) can be counted over several competitions together; the ratings behind a chance are always the
competition's own."""

from __future__ import annotations

import pandas as pd

from .stats import begun_in, counted, a_an, series_winners
from .stats import on_day

LEAD_BANDS = [(1, 49, "1–49"), (50, 99, "50–99"), (100, 199, "100–199"), (200, 10_000, "200 or more")]
LEAD_MIN = 20          # games with a first-innings lead before a competition's own figures are used
MOMENTUM_MIN = 5       # series in a state before it's shown
SURE_BANDS = [(50, 60), (60, 70), (70, 80), (80, 101)]


# --------------------------------------------------------------------------- 12 · the first-innings lead
def _leads(career, ids) -> pd.DataFrame:
    """Each multi-day match with both first innings: leader, lead, and how it ended for the leader (W / D / L; a tie is neither won nor lost, so it's left out, as in every
    win percentage: until 25 December one was called drawn here)."""
    m = career.matches[career.matches.match_id.isin(set(ids)) & career.matches.result_type.isin(["win", "draw", "tie"])]      # (a tie is a game with a lead too: left out until 30 December)
    inn = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))]
    one = inn[inn.innings_no == 1].set_index("match_id")
    two = inn[inn.innings_no == 2].set_index("match_id")
    both = one.index.intersection(two.index)
    rows = []
    mm = m.set_index("match_id")
    for mid in both:
        a, b = one.loc[mid], two.loc[mid]
        if a.team == b.team or a.runs == b.runs:     # (a follow-on's second innings is the same side's: not a lead)
            continue
        lead_team, lead = (a.team, int(a.runs - b.runs)) if a.runs > b.runs else (b.team, int(b.runs - a.runs))
        r = mm.loc[mid]
        out = "T" if r.result_type == "tie" else "W" if r.winner == lead_team else "L" if r.winner else "D"
        rows.append(dict(match_id=mid, leader=lead_team, lead=lead, outcome=out, section=r.section, date=r.date))
    return pd.DataFrame(rows, columns=["match_id", "leader", "lead", "outcome", "section", "date"])


def lead_table(career, ids) -> dict:
    """{rows: [band, games, won, drawn, lost, tied (% for the side ahead)], games, pooled, ties (whether there was one)}. Under LEAD_MIN games here: every
    multi-day game in the career together (pooled True)."""
    from .stats import KIND
    d = _leads(career, ids)
    pooled = False
    if len(d) < LEAD_MIN:
        m = career.matches
        every = m[m.format.map(KIND) == "multi"].match_id
        d, pooled = _leads(career, every), True
    rows = []
    for lo, hi, label in LEAD_BANDS:
        x = d[(d.lead >= lo) & (d.lead <= hi)]
        if x.empty:
            continue
        n = len(x)
        rows.append(dict(band=label, games=n, won=(x.outcome == "W").mean() * 100, drawn=(x.outcome == "D").mean() * 100,
                         lost=(x.outcome == "L").mean() * 100, tied=(x.outcome == "T").mean() * 100))
    return dict(rows=rows, games=len(d), pooled=pooled, ties=bool((d.outcome == "T").any()))


def lead_line(career, ids, lead: int, team: str) -> str:
    """'England led by 120 on first innings: sides this far ahead here won 80% (drew 14%) of 96 games.'"""
    t = lead_table(career, ids)
    band = next((b for b in LEAD_BANDS if b[0] <= lead <= b[1]), None)
    row = next((r for r in t["rows"] if band and r["band"] == band[2]), None)
    if row is None or row["games"] < 5:
        return ""
    where = "in every multi-day game in the career" if t["pooled"] else "here"
    return (f"{team} led by {lead:,} on first innings: sides {band[2]} ahead {where} won {row['won']:.0f}% "
            f"(drew {row['drawn']:.0f}%) of {counted(row['games'], 'game')}.")


# --------------------------------------------------------------------------- 6 · series momentum
def _series_states(career, ids) -> pd.DataFrame:
    """Every state a finished bilateral series passed through before its last game: length, the leader's wins and the
    other side's (2-1), and how the series ended for the side ahead (when level, for the side at home: "the side named first won 55%" said nothing
    to anybody, 25 December; a level series on neutral grounds, with nobody at home, has no such side)."""
    m = career.matches[career.matches.match_id.isin(set(ids)) & (career.matches.series_id != "")]
    rows = []
    for sid, g in m.groupby("series_id"):
        g = g.sort_values(["date", "match_id"])
        length = int(g.series_length.max()) if g.series_length.notna().any() else len(g)
        if length < 2 or len(g) < length:      # only series played to the end
            continue
        a, b, nobodys = g.home.iloc[0], g.away.iloc[0], bool(g.neutral.astype(bool).all())
        wins = {a: 0, b: 0}
        states = []
        for who in series_winners(g):
            if who in wins:
                wins[who] += 1
            states.append((wins[a], wins[b]))
        final = states[-1]
        for k, (wa, wb) in enumerate(states[:-1], start=1):
            if wa == wb and nobodys:
                continue
            lead_a = wa >= wb
            up, down = (wa, wb) if lead_a else (wb, wa)
            fa, fb = final if lead_a else (final[1], final[0])
            rows.append(dict(series_id=sid, length=length, played=k, up=up, down=down,
                             end="won" if fa > fb else "lost" if fb > fa else "drawn"))
    return pd.DataFrame(rows, columns=["series_id", "length", "played", "up", "down", "end"])


def momentum_table(career, ids) -> list[dict]:
    """[{state: '1–0 up in a 3-match series', length, up, down, series, won, drawn, lost (%)}] from MOMENTUM_MIN
    series; level states read from the side at home ('1–1 level')."""
    d = _series_states(career, ids)
    out = []
    for (length, up, down), g in d.groupby(["length", "up", "down"]):
        if len(g) < MOMENTUM_MIN or (up == 0 and down == 0):
            continue
        state = f"{up}–{down} {'up' if up > down else 'level'} in {a_an(length)} {length}-match series"
        out.append(dict(state=state, length=int(length), up=int(up), down=int(down), series=len(g),
                        won=(g.end == "won").mean() * 100, drawn=(g.end == "drawn").mean() * 100,
                        lost=(g.end == "lost").mean() * 100))
    return sorted(out, key=lambda r: (r["length"], r["up"] + r["down"], -(r["up"] - r["down"])))


def momentum_line(career, ids, length: int, a: int, b: int, team: str = "") -> str:
    """A series in play at a–b (from `team`'s side): how often sides in that spot went on to win it."""
    if a == b or not length:
        return ""
    up, down = max(a, b), min(a, b)
    d = _series_states(career, ids)
    g = d[(d.length == length) & (d.up == up) & (d.down == down)]
    if len(g) < MOMENTUM_MIN:
        g = d[(d.length >= length) & (d.up - d.down == up - down) & (d.played == up + down)]
        if len(g) < MOMENTUM_MIN:
            return ""
        spot = f"{up - down} up after {up + down} game{'s' if up + down != 1 else ''}"
    else:
        spot = f"{up}–{down} up in {a_an(length)} {length}-match series"
    won = (g.end == "won").mean() * 100
    said = f"Sides {spot} here have gone on to win {won:.0f}% of {len(g)} series"
    if not team:
        return said + "."
    return said + (f" (good news for {team})." if a > b else f" (so {team} have it to do).")


# --------------------------------------------------------------------------- 11 · rain games
def rain_games(career, ids, mine: list[str]) -> dict:
    """{games, decided (by a result), rule (decided by the rain rule: DLS), first, second (wins batting first and
    chasing), no_result, yours: {team: W, L, NR}, rows: [date, match, result, match_id], newest first}."""
    m = career.matches[career.matches.match_id.isin(set(ids))]
    r = m[m.rain.astype(bool)] if "rain" in m else m.iloc[0:0]
    if r.empty:
        return dict(games=0)
    won = r[r.winner != ""]
    rule = won.result.str.contains(r"\bDLS\b|D/L|Duckworth|VJD", case=False, regex=True)
    first = int((won.winner == won.batted_first).sum())
    yours = {}
    for t in mine:
        x = r[(r.home == t) | (r.away == t)]
        if len(x):
            yours[t] = dict(W=int((x.winner == t).sum()), L=int(((x.winner != t) & (x.winner != "")).sum()),
                            NR=int((x.result_type == "no result").sum()), DT=int(((x.winner == "") & (x.result_type != "no result")).sum()))          # (a tie was called "no result": 30 December)
    rows = [dict(date=on_day(x.date), match=f"{x.home} v {x.away}", result=x.result, match_id=x.match_id)
            for x in r.sort_values("date", ascending=False, kind="stable").itertuples()]
    return dict(games=len(r), decided=len(won), rule=int(rule.sum()), first=first, second=len(won) - first,
                no_result=int((r.result_type == "no result").sum()), yours=yours, rows=rows, share=len(r) / len(m) * 100)


# --------------------------------------------------------------------------- 5 · the prediction record
def predictions(career, section: str) -> pd.DataFrame:
    """Every game with a winner in a competition, with the favourite's chance before it from fix 1's chances: the team
    ratings as they stood, weighed for how well they'd predicted results there up to that year (rankings.chance_scale
    from the games before 1 January of the game's year, so no game is judged with what came after it)."""
    from .rankings import chance_scale, team_elo, win_chance
    m = career.matches[(career.matches.section == section) & (career.matches.winner != "")]
    _, h = team_elo(career, section)
    if m.empty or h.empty:
        return pd.DataFrame(columns=["match_id", "date", "favourite", "chance", "won"])
    before = h.set_index(["match_id", "team"]).before
    scales = {y: chance_scale(career, section, before=pd.Timestamp(year=int(y), month=1, day=1))["scale"]
              for y in m.date.dt.year.unique()}
    rows = []
    for r in m.itertuples():
        a, b = before.get((r.match_id, r.home)), before.get((r.match_id, r.away))
        if a is None or b is None:
            continue
        p = float(win_chance(float(a), float(b), scales[r.date.year]))
        fav, ch = (r.home, p) if p >= 0.5 else (r.away, 1 - p)
        rows.append(dict(match_id=r.match_id, date=r.date, favourite=fav, chance=ch * 100, won=fav == r.winner))
    return pd.DataFrame(rows, columns=["match_id", "date", "favourite", "chance", "won"])


def prediction_bands(career, section) -> dict:
    """{games, right (%), rows: [band, games, said (mean %), happened (%)]}: the chance said against what happened. `section`: a
    competition, or several (each game by its own competition's ratings, every game counted once)."""
    each = [predictions(career, s) for s in ([section] if isinstance(section, str) else section)]
    d = pd.concat([x for x in each if len(x)] or each[:1], ignore_index=True)
    if d.empty:
        return dict(games=0, right=None, rows=[])
    rows = []
    for lo, hi in SURE_BANDS:
        x = d[(d.chance >= lo) & (d.chance < hi)]
        if len(x):
            rows.append(dict(band=f"{lo}–{hi if hi <= 100 else 100}%" if hi <= 100 else f"{lo}% or more", games=len(x),
                             said=float(x.chance.mean()), happened=float(x.won.mean() * 100)))
    return dict(games=len(d), right=float(d.won.mean() * 100), rows=rows)


def plan_record(career, section: str, teams: list[str], fit_for=None, last: int = 5) -> dict | None:
    """Your match plans (Opponent preview → Match plan, worked out again from the games before each match) against what
    happened, over your teams' last `last` games here (the games the Inbox's "How the plan went" judges, so mostly
    worked out already): every call, the toss calls and the scores to make (or keep them to). None when there's
    nothing to judge."""
    from .matchplan import plan_review
    m = career.matches
    mine = m[(m.section == section) & (m.home.isin(teams) | m.away.isin(teams))].sort_values("date", kind="stable").tail(last)
    tot = dict(calls=0, hits=0, toss=0, toss_hits=0, score=0, score_hits=0, games=0)
    for r in mine.itertuples():
        team = r.home if r.home in teams else r.away
        pv = plan_review(career, r.match_id, team, fit_for=fit_for)
        if not pv:
            continue
        tot["games"] += 1
        for p in pv["points"]:
            if p["mark"] == "·":
                continue
            hit = p["mark"] == "✓"
            tot["calls"] += 1
            tot["hits"] += hit
            if p["what"] == "Toss":
                tot["toss"] += 1
                tot["toss_hits"] += hit
            elif p["what"] in ("Score to make", "Total to keep them to"):
                tot["score"] += 1
                tot["score_hits"] += hit
    return tot if tot["games"] else None

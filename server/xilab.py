"""The XI lab (round 9, N3; the owner's pick of 23 December, with "Anyone" as the answer to who can be picked): Teams →
Planner. Pick any eleven, your squad first, then anybody in the career, and see your chance of winning move: with every
swap, the best swap for each place, and what each player is worth to the side.

The chance is the site's own (ccstats/winprob.predict, the same number as Opponent preview's predicted result and My
team's next match), with this eleven in the place of your last one. What a player is worth is ccstats/worth.py's."""

from __future__ import annotations

import pandas as pd

from ccstats import knocking as KN
from ccstats import scouting as SC
from ccstats import winprob as WP
from ccstats import worth as WO
from ccstats.stats import as_word, counted, poss

from . import styleguide as SG
from .cache import kept

VENUES = {"home": "At home", "away": "Away", "neutral": "On a neutral ground"}
STARTS = {"last": "Your last eleven", "suggested": "The suggested eleven", "best": "The strongest eleven"}
SQUAD_DAYS = 550            # played for the side here in this long: in the squad
OUTSIDE = 40                # the best of the players who could come in, looked at for the swaps
LEAST = 0.05                # points of chance under which a swap isn't worth naming
JOBS = {"bat": "bats", "bowl": "bowls", "both": "bats and bowls"}


def _keepers(career, section: str) -> set[str]:
    """Who has kept wicket in this kind of cricket (worked out quietly, only for the line about the eleven)."""
    return kept(career, ("lab_keepers", section), lambda: SC._keepers_in(career, set(career.matches.match_id)))


def _seen(career) -> tuple[pd.Series, pd.Series, pd.Timestamp]:
    """(each player's last day in a match, their side that day, the day a player still playing must have played since)."""
    def make():
        when = dict(zip(career.matches.match_id, career.matches.date))
        b = career.batting[["match_id", "player", "team"]].assign(d=career.batting.match_id.map(when)).sort_values("d", kind="stable")
        last = b.groupby("player").tail(1).set_index("player")
        return last.d, last.team, career.matches.date.max() - pd.Timedelta(days=KN.STILL)
    return kept(career, ("lab_seen",), make)


def squad(career, section: str, team: str) -> list[str]:
    """Everyone who has played for the side here lately and still plays, the ones in most of its last games first."""
    m = career.matches[(career.matches.section == section) & ((career.matches.home == team) | (career.matches.away == team))]
    if m.empty:
        return []
    ids = m[m.date >= m.date.max() - pd.Timedelta(days=SQUAD_DAYS)].match_id
    b = career.batting[career.batting.match_id.isin(set(ids)) & (career.batting.team == team)]
    last, _, since = _seen(career)
    last_xi = [p for x in WO.xis(career, section, team, 1) for p in x]
    # (a league side's squad from a season years ago: whoever played its last game is always there)
    ok = [p for p in b.groupby("player").match_id.nunique().sort_values(ascending=False, kind="stable").index if last.get(p, since) >= since or p in last_xi]
    return ok + [p for p in last_xi if p not in ok]


def outside(career, section: str, team: str, bk: dict, inside: set[str]) -> list[str]:
    """The best who could come in, by what to expect of them here: the ones the Scouting page says can be picked, with
    enough cricket behind them and still playing."""
    if section not in SC.sections(career).index:
        return []
    pool = SC.candidates(career, team, section)
    if pool.empty:
        return []
    last, _, since = _seen(career)
    rows = bk["rows"]
    ok = [p for p, c in pool.iterrows() if p not in inside and p in rows and last.get(p, since) >= since and SC._enough(c, KN.job_of(rows[p]))]
    best = lambda key: sorted(ok, key=lambda p: (-key(rows[p]), p))[:OUTSIDE // 2]   # noqa: E731
    return list(dict.fromkeys(best(lambda r: r.bat_all) + best(lambda r: r.bowl_all) + best(lambda r: r.bat_all + (r.bowl_all if r.bowls else 0))))


def _sound(career, section: str, bk: dict, xi: list[str], was: list[str]) -> bool:
    """Whether an eleven keeps what the one before it had: a wicketkeeper, and five who bowl (or as many as it had)."""
    keep, rows = _keepers(career, section), bk["rows"]
    n = lambda x: sum(1 for p in x if p in rows and rows[p].bowls)   # noqa: E731
    return (not (set(was) & keep) or bool(set(xi) & keep)) and n(xi) >= min(WO.MAIN, n(was))


def _strength(bk: dict, xi: list[str]) -> float:
    return WO.eleven(bk, xi)["strength"]


def strongest(career, section: str, bk: dict, xi: list[str], pool: list[str]) -> list[str]:
    """The strongest eleven the pool gives, from `xi` by the best single swap again and again, a keeper and the bowlers
    kept."""
    xi, now = list(xi), _strength(bk, xi)
    for _ in range(25):
        got = [(s, i, p) for i in range(len(xi)) for p in pool if p not in xi
               for new in (xi[:i] + [p] + xi[i + 1:],) if _sound(career, section, bk, new, xi) for s in (_strength(bk, new),) if s > now + 1e-6]
        if not got:
            break
        now, i, p = max(got, key=lambda g: (g[0], -g[1], g[2]))
        xi[i] = p
    return xi


def _who(career, bk: dict, p: str, team: str) -> dict:
    """A player as the lab lists them: their side, what to expect here, what it rests on, runs a match."""
    r = bk["rows"].get(p)
    _, side, _ = _seen(career)
    kind = bk["u"]["kind"]
    if r is None:
        return dict(player=p, side=str(side.get(p, "")), job="bat", expect="nothing to go by: the usual player in that place", games=0, other=0, new=True, worth=0.0)
    job = KN.job_of(r)
    return dict(player=p, side=str(side.get(p, team)), job=job, expect=KN.said(r, job, kind), games=int(r.games), other=int(r.other), new=bool(r.new),
                worth=float(KN._score(r, job)))


def rests(w: dict) -> str:
    """"from 45 matches here", "a fair guess: new here, 13 matches elsewhere"."""
    if w["new"]:
        return "a fair guess: new here" + (f", {counted(w['other'], 'match', 'matches')} of this kind elsewhere" if w["other"] else "")
    return f"from {counted(w['games'], 'match', 'matches')} here"


def lab(career, section: str, team: str, q: dict, teams: list[str]) -> dict:
    """The tab: the pickers, the eleven with each player's worth, the chance and how it moved, the swaps, their eleven and
    how well this has done so far."""
    m = career.matches
    ids = m[m.section == section].match_id
    bk = WO.book(career, section)
    mine = WO.xis(career, section, team, 1)
    if not mine:
        return dict(none=f"{team} haven't played here yet, so there's no eleven to start from.")
    last = mine[-1]
    here = m[(m.section == section) & ((m.home == team) | (m.away == team))].sort_values(["date", "match_id"])
    others = [t for t in teams if t != team]
    opp = q.get("opp", "") if q.get("opp", "") in others else (here.away.iloc[-1] if here.home.iloc[-1] == team else here.home.iloc[-1])
    venue = q.get("at", "") if q.get("at", "") in VENUES else "neutral" if bool(m[m.section == section].neutral.all()) else "home"
    squad_ = squad(career, section, team)
    out_ = kept(career, ("lab_outside", section, team), lambda: outside(career, section, team, bk, set(squad_)))
    start = q.get("start", "") if q.get("start", "") in STARTS else "last"
    asked = list(dict.fromkeys(x for x in str(q.get("xi", "")).split("|") if x))
    _, side_of, _ = _seen(career)
    asked = [p for p in asked if p in bk["rows"] or p in side_of.index][:11]
    if not asked:
        if start == "suggested":
            from ccstats import matchplan as MP
            got = kept(career, ("lab_suggested", section, team), lambda: MP.suggested_xi(career, list(ids), team))
            asked = [x["player"] for x in got["xi"]] or list(last)
        elif start == "best":
            asked = kept(career, ("lab_best", section, team), lambda: strongest(career, section, bk, last, squad_ + out_))
        else:
            asked = list(last)
    # the chance with this eleven, and with your last one
    now = WP.predict(career, ids, team, opp, venue, xi=asked)
    was = WP.predict(career, ids, team, opp, venue)
    st = now.get("elevens")
    if st is None:
        return dict(none=f"{opp} haven't played here yet, so there's no chance to work out. Pick another opponent.", opp=opp, opps=others, venue=venue)
    p, d = now["win"] / (now["win"] + now["lose"]), now["draw"] / 100
    points = lambda runs: (WO.shifted(p, runs, st["points"]) - p) * (1 - d) * 100   # noqa: E731
    full = len(asked) == 11
    keep = _keepers(career, section)
    rows = []
    for r in st["mine"]["rows"]:
        w = _who(career, bk, r["player"], team)
        rows.append(dict(w, slot=r["slot"], bat=r["bat"], bowl=r["bowl"], main=r["main"], worth=r["worth"], points=points(r["worth"]) if r["worth"] else 0.0,
                         without=-(points(-r["worth"])), rests=rests(w), inside=r["player"] in squad_))
    # the best swap for each place: whoever makes the eleven strongest there, a keeper and the bowlers kept
    base, xi, pool = st["mine"]["strength"], [r["player"] for r in rows], [x for x in squad_ + out_ if x not in asked]
    swaps = []
    for k, r in enumerate(rows):
        best = max(((_strength(bk, new), x) for x in pool for new in (xi[:k] + [x] + xi[k + 1:],) if _sound(career, section, bk, new, xi)), default=None, key=lambda g: (g[0], g[1]))
        if best and points(best[0] - base) >= LEAST:
            w = _who(career, bk, best[1], team)
            swaps.append(dict(w, out=r["player"], runs=best[0] - base, points=points(best[0] - base), rests=rests(w), inside=best[1] in squad_))
    swaps.sort(key=lambda x: (-x["points"], x["out"]))
    add = []
    if not full:       # fewer than eleven picked: who would help most in the empty places
        add = sorted(({**_who(career, bk, x, team), "runs": _strength(bk, xi + [x]) - base, "inside": x in squad_} for x in pool), key=lambda x: (-x["runs"], x["player"]))[:8]
        for x in add:
            x["rests"], x["points"] = rests(x), points(x["runs"])
    n_bowl = st["mine"]["bowlers"]
    warn = []
    if not full:
        warn.append(f"Only {counted(len(asked), 'player')}: pick {11 - len(asked)} more. Until then an empty place counts as a usual player there.")
    if not set(asked) & keep:
        warn.append("Nobody here has kept wicket.")
    if n_bowl < WO.MAIN:
        warn.append((f"Only {counted(n_bowl, 'regular bowler')}" if n_bowl else "No regular bowler") + f": part-timers would have to bowl the rest, and that's counted (it costs {abs(st['mine']['short']):.0f} runs a match).")
    their = [dict(_who(career, bk, r["player"], opp), slot=r["slot"], bat=r["bat"], bowl=r["bowl"], worth=r["worth"], points=-points(r["worth"])) for r in st["theirs"]["rows"]]
    t = kept(career, ("lab_tested", section), lambda: WO.tested(career, section))
    word = as_word(section)
    tested = (f"The stronger eleven on paper has won {t['right']:.0f}% of {counted(t['games'], f'{word} match', f'{word} matches')} so far, each judged only from what everybody had done before it. "
              f"The team ratings alone got {t['rating_right']:.0f}%, and when the two agree the pick has been right {t['both_right']:.0f}% of the time." if t else
              f"Too few {word} matches with a winner yet to say how often the stronger eleven on paper wins.")
    ch = lambda x: dict(win=x["win"], draw=x["draw"] if x["multi"] else None, lose=x["lose"])   # noqa: E731
    moved = now["win"] - was["win"]
    bench = [dict(w, rests=rests(w), points=None) for x in squad_ if x not in asked for w in (_who(career, bk, x, team),)]
    return dict(
        none="", opp=opp, opps=others, venue=venue, venues=[dict(v=k, label=v) for k, v in VENUES.items()], start=start, starts=[dict(v=k, label=v) for k, v in STARTS.items()],
        xi=xi, last=list(last), same=set(xi) == set(last), chance=ch(now), was=ch(was), moved=moved, multi=now["multi"], rows=rows, swaps=swaps, add=add, bench=bench, warn=warn,
        strength=dict(mine=st["mine"]["strength"], usual=st["mine_usual"], theirs=st["theirs"]["strength"], theirs_usual=st["theirs_usual"], run=points(1.0)),
        their=their, steps=[dict(name=a, why=b, points=c) for a, b, c in now["steps"]], tested=tested, team=team, section=section,
        **SG.lines(f"{poss(team)} eleven against {opp}, each player by what they're worth to the side in runs a match against a usual player in the same place: batting in gold, bowling in blue.",
                   f"{max(rows, key=lambda r: r['worth'])['player']}, {max(r['worth'] for r in rows):+.1f} runs a match", "Try any change before you make it, and see what it does to your chance.", best_label="Worth most"),
        note=(f"One run a match is worth about {points(1.0):.2f} points of chance in this match. What to expect of a player is their record here, pulled towards the usual while it's short; "
              f"somebody new to {section} gets a fair guess from what they've done in other cricket of the same kind, as far as such numbers have carried over in your career. "
              "Swaps keep a wicketkeeper and five bowlers when the eleven has them."))


def find(career, section: str, team: str, text: str, top: int = 12) -> list[dict]:
    """Players whose name has the text typed, the side's own first, then those who start with it, then by worth."""
    want = " ".join(str(text).lower().split())
    if len(want) < 2:
        return []
    bk = WO.book(career, section)
    last, side, since = _seen(career)
    inside = set(squad(career, section, team))
    hit = [p for p in bk["rows"] if want in p.lower()]
    # (still playing first; someone who has retired can be tried too)
    hit.sort(key=lambda p: (p not in inside, not last.get(p, since) >= since, not any(w.startswith(want) for w in p.lower().split()), -(bk["rows"][p].bat_all + (bk["rows"][p].bowl_all if bk["rows"][p].bowls else 0)), p))
    got = []
    for p in hit[:top]:
        w = _who(career, bk, p, team)
        got.append(dict(w, rests=rests(w), inside=p in inside, playing=bool(last.get(p, since) >= since)))
    return SG.clean(got)



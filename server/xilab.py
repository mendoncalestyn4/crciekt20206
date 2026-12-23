"""The XI lab (round 9, N3; the owner's pick of 23 December, with "Anyone" as the answer to who can be picked): Teams →
Planner. Pick any eleven, your squad first, then anybody in the career, and see your chance of winning move: with every
swap, the best swap for each place, and what each player is worth to the side.

The chance is the site's own (ccstats/winprob.predict, the same number as Opponent preview's predicted result and My
team's next match), with this eleven in the place of your last one. What a player is worth is ccstats/worth.py's."""

from __future__ import annotations

import pandas as pd

from ccstats import knocking as KN
from ccstats import scouting as SC
from ccstats import stillplaying as SP
from ccstats import winprob as WP
from ccstats import worth as WO
from ccstats.stats import as_word, counted, poss

from . import round9 as R9
from . import styleguide as SG
from .cache import kept

VENUES = {"home": "At home", "away": "Away", "neutral": "On a neutral ground"}
STARTS = {"last": "Your last eleven", "suggested": "The suggested eleven", "best": "The strongest eleven"}
OUTSIDE = 40                # the best of the players who could come in, looked at for the swaps
LEAST = 0.05                # points of chance under which a swap isn't worth naming
JOBS = {"bat": "bats", "bowl": "bowls", "both": "bats and bowls"}


def _sides(career) -> pd.Series:
    """Each player's side in their last match."""
    return SP.seen(career).team


def squad(career, section: str, team: str) -> list[str]:
    """Whoever has played for the side here in its last two seasons and still plays, the ones in most of its matches first."""
    return list(KN.pool(career, section, team)[0])


def outside(career, section: str, team: str, bk: dict) -> list[str]:
    """The best who could come in, by what to expect of them here: the ones the Scouting page says can be picked (still
    playing, and allowed to), with enough cricket behind them."""
    rows, u = bk["rows"], bk["u"]
    job = {p: KN.job_of(u, rows[p]) for p in KN.pool(career, section, team)[1]}
    # the best of each kind, the batters all set against the same place in the order (one who bats well for a no. 9 isn't a no. 5)
    worth = {"bat": lambda r: WO.batting_worth(u, r, 4), "bowl": lambda r: r.bowl_all, "both": lambda r: WO.batting_worth(u, r, 6) + r.bowl_all}
    return [p for j in worth for p in sorted((x for x in job if job[x] == j), key=lambda x: (-worth[j](rows[x]), x))[:OUTSIDE // 2]]


def strongest(career, section: str, team: str, xi: list[str], names: list[str]) -> list[str]:
    """The strongest eleven the names give, from `xi`: the change that helps most (knocking.changes: like for like, a keeper and
    enough bowlers kept), made again and again until none does."""
    xi = list(xi)
    for _ in range(25):
        got = KN.changes(career, section, team, xi, [p for p in names if p not in xi])
        if not got:
            break
        xi[xi.index(got[0]["player"])] = got[0]["best"]
    return xi


def _who(career, bk: dict, p: str, team: str) -> dict:
    """A player as the lab lists them: their side, what to expect here, what it rests on, and what they're worth a match at
    what they're in a side for (`bat` and `bowl` in runs, None for a bowler's batting or a batter's bowling)."""
    r, u = bk["rows"].get(p), bk["u"]
    side = _sides(career)
    if r is None:
        return dict(player=p, side=str(side.get(p, "")), job="bat", expect="nothing to go by: the usual player in that place", games=0, other=0, new=True, worth=0.0, bat=0.0, bowl=None)
    job = KN.job_of(u, r)
    return dict(player=p, side=str(side.get(p, team)), job=job, expect=KN.said(r, job, u["kind"]), games=int(r.games), other=int(r.other), new=bool(r.new),
                worth=float(KN.score(r, job)), bat=None if job == "bowl" else float(r.bat_all), bowl=None if job == "bat" else float(r.bowl_all))


def rests(w: dict) -> str:
    """"from 45 matches here", "a fair guess: new here, 13 matches elsewhere"."""
    if w["new"]:
        return "a fair guess: new here" + (f", {counted(w['other'], 'match', 'matches')} of this kind elsewhere" if w["other"] else "")
    return f"from {counted(w['games'], 'match', 'matches')} here"


def _most(rows: list[dict]) -> str:
    """The one worth most, in their own terms: "N Devi, saves 3.0 runs a match"."""
    top = max(rows, key=lambda r: r["worth"])
    return f"{top['player']}, {R9.worth_said(top['job'], top['bat'], top['bowl'])} a match" if top["worth"] >= 0.05 else "nobody more than a usual player"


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
    out_ = kept(career, ("lab_outside", section, team), lambda: outside(career, section, team, bk))
    start = q.get("start", "") if q.get("start", "") in STARTS else "last"
    asked = list(dict.fromkeys(x for x in str(q.get("xi", "")).split("|") if x))
    side_of = _sides(career)
    asked = [p for p in asked if p in bk["rows"] or p in side_of.index][:11]
    if not asked:
        if start == "suggested":
            from ccstats import matchplan as MP
            got = kept(career, ("lab_suggested", section, team), lambda: MP.suggested_xi(career, list(ids), team))
            asked = [x["player"] for x in got["xi"]] or list(last)
        elif start == "best":
            asked = kept(career, ("lab_best", section, team), lambda: strongest(career, section, team, last, squad_ + out_))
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
    keep = SC._keepers(career)
    rows = []
    for r in st["mine"]["rows"]:
        w = _who(career, bk, r["player"], team)
        rows.append(dict(w, slot=r["slot"], bat=r["bat"], bowl=r["bowl"], main=r["main"], worth=r["worth"], points=points(r["worth"]) if r["worth"] else 0.0,
                         without=-(points(-r["worth"])), rests=rests(w), inside=r["player"] in squad_))
    # the best swap for each place (the same as Knocking on the door gives for the last eleven, nobody named twice)
    xi, pool = [r["player"] for r in rows], [x for x in squad_ + out_ if x not in asked]
    base, swaps = st["mine"]["strength"], []
    for c in KN.changes(career, section, team, xi, pool):
        r = next(r for r in c["rows"] if r["player"] == c["best"])
        if points(r["gain"]) >= LEAST:
            w = _who(career, bk, r["player"], team)
            swaps.append(dict(w, out=c["player"], runs=r["gain"], bat=r["bat"], bowl=r["bowl"], points=points(r["gain"]), rests=rests(w), inside=r["player"] in squad_))
    add = []
    if not full:       # fewer than eleven picked: who would help most in the empty places
        add = sorted(({**_who(career, bk, x, team), "runs": WO.eleven(bk, xi + [x])["strength"] - base, "inside": x in squad_} for x in pool), key=lambda x: (-x["runs"], x["player"]))[:8]
        for x in add:
            x["rests"], x["points"] = rests(x), points(x["runs"])
    n_bowl = st["mine"]["bowlers"]
    warn = []
    if not full:
        warn.append(f"Only {counted(len(asked), 'player')}: pick {11 - len(asked)} more. Until then an empty place counts as a usual player there.")
    if not set(asked) & keep:
        warn.append("Nobody here has kept wicket.")
    if n_bowl < bk["u"]["main"]:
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
        their=their, steps=[dict(name=a, why=b, points=c) for a, b, c in now["steps"]], tested=tested, team=team, section=section, quiet=SC.quiet(career, team, section),
        **SG.lines(f"{poss(team)} eleven against {opp}, each player by what they're worth to the side in runs a match against a usual player in the same place: a batter by the runs they add (gold), a bowler by the runs they save (blue).",
                   _most(rows), "Try any change before you make it, and see what it does to your chance.", best_label="Worth most"),
        note=(f"One run a match is worth about {points(1.0):.2f} points of chance in this match. What to expect of a player is their record here, pulled towards the usual while it's short; "
              f"somebody new to {section} gets a fair guess from what they've done in other cricket of the same kind, as far as such numbers have carried over in your career. "
              f"Swaps keep a wicketkeeper and {'four' if bk['u']['main'] == 4 else 'five'} bowlers when the eleven has them."))


def find(career, section: str, team: str, text: str, top: int = 12) -> list[dict]:
    """Players whose name has the text typed, the side's own first, then those who start with it, then by worth."""
    want = " ".join(str(text).lower().split())
    if len(want) < 2:
        return []
    bk = WO.book(career, section)
    playing = SP.playing(career, section, team)
    inside = set(squad(career, section, team))
    hit = [p for p in bk["rows"] if want in p.lower()]
    # (still playing first; someone who has retired can be tried too)
    hit.sort(key=lambda p: (p not in inside, p not in playing, not any(w.startswith(want) for w in p.lower().split()), -KN.score(bk["rows"][p], KN.job_of(bk["u"], bk["rows"][p])), p))
    got = []
    for p in hit[:top]:
        w = _who(career, bk, p, team)
        got.append(dict(w, rests=rests(w), inside=p in inside, playing=p in playing))
    return SG.clean(got)



"""Knocking on the door, trusted (round 9, B10; the owner's pick of 23 December): who would do better than somebody in the
side at the same job.

The old list compared a player's plain average with the regulars', so two good games were enough to be on it. Here everyone
is judged on what to expect of them (ccstats/worth.py): their record pulled towards the usual while it's short, and
someone new to this level on what their other cricket says. So a name on the list is one worth picking.

**In the team, and out of it** (the owner, 23 December: "confusing which one is in the team and which one should replace
him"). The team is the side's last eleven, nothing vaguer. Everybody else still playing (ccstats/stillplaying.py) can
knock: whoever has played for the side here in its last two seasons, and players from outside it (those the Scouting page
says can be picked, with enough cricket behind them).

**Like for like.** Everybody is set against somebody in the eleven whose place they could take, as the Scouting page has it:
an opener for an opener, a bowler for a bowler, a keeper for a keeper, a spinner for a spinner (`can_take`). What the
change is worth is the difference between the two elevens (worth.eleven), with the bat and with the ball apart, so this page
and the XI lab always give the same answer. One man, one place: the biggest gain is given first, and somebody who'd help in
several places is named where they'd help most.

**Each in their own terms** (the owner, 23 December: "I can see Bumrah, a bowler, with one column being runs in a match", and
again the same day: "the bowlers get bowlers stats only"): a bowler by wickets and the runs given away, a batter by runs, an
all-rounder by both. The gain that is said, and that puts the changes in order, is the gain at that job alone; what a change
does to the whole eleven (a bowler's batting too) counts only in whether it's one worth making, and in the XI lab's chance."""

from __future__ import annotations

from . import scouting as SC
from . import stillplaying as SP
from . import worth as W

LEVEL = {"multi": 2.0, "one": 0.7, "t20": 0.5}      # runs a match under which two players are as good as each other
LEAST = 3            # innings or matches bowled in, here and elsewhere, before a name is worth putting forward
BATS = 0.6           # an all-rounder's average against the usual of the top seven, at least (as the Scouting page's roles)
TAKES = dict(SC.FITS, Bowler={"Bowler", "All-rounder"})      # whose place each role can take (a bowler's: on their bowling)


def role_of(u: dict, r) -> str:
    """What a player (a row of worth.levels; `u`: worth.usual) is in a side for, as the Scouting page names it, from where they
    bat and whether they bowl (somebody who never bowls and bats at no. 8 or lower keeps wicket, nearly always)."""
    if r.bowls:
        return "All-rounder" if r.place <= 7.5 and r.avg >= BATS * float(u["slot"].avg.loc[1:7].mean()) else "Bowler"
    return ("Opener" if r.place <= 2.5 else "Top order" if r.place <= 3 else "Middle order" if r.place <= 5 else
            "Lower order" if u["kind"] == "multi" or r.place > 7.5 else "Finisher")


def job_of(u: dict, r) -> str:
    """"both", "bowl" or "bat": what they're judged on."""
    return SC._job(role_of(u, r))


def score(r, job: str) -> float:
    """Runs a match better than the usual player at the job, in the place they bat in."""
    return r.bat_all if job == "bat" else r.bowl_all if job == "bowl" else r.bat_all + r.bowl_all


def said(r, job: str, kind: str) -> str:
    """What to expect of them here, in words: "average 43.1, strike rate 88", "bowling average 31.0, economy 5.12"."""
    bat = f"average {r.avg:.1f}" + ("" if kind == "multi" else f", strike rate {r.rpb * 100:.0f}")
    bowl = f"bowling average {r.bowl_avg:.1f}" + ("" if kind == "multi" else f", economy {r.bowl_rpb * 6:.2f}")
    return bat if job == "bat" else bowl if job == "bowl" else f"{bat}; {bowl}"


def expect(u: dict, r) -> dict:
    """What to expect of a player here, in numbers: average, strike rate, bowling average, economy, and in a main bowler's
    share of the overs the wickets and the runs given away a match."""
    return dict(avg=float(r.avg), sr=float(r.rpb * 100), bowl_avg=float(r.bowl_avg), econ=float(r.bowl_rpb * 6), wkts=float(r.wpb * u["balls"]), given=float(r.bowl_rpb * u["balls"]))


def lately(career, team: str, section: str):
    """The ids of the side's matches in its last two seasons here, as played."""
    from .records import by_played
    m = career.matches
    order = by_played(career, m[(m.section == section) & ((m.home == team) | (m.away == team))])
    return order[order.season.isin(list(dict.fromkeys(order.season[::-1]))[:SC.SEASONS])].match_id


def pool(career, section: str, team: str) -> tuple[dict, dict]:
    """(whoever has played for the side here in its last two seasons and still plays, and how many of its matches, those who
    could come in from outside and the side each plays for): the names the page and the XI lab choose from."""
    from .keep import on_career

    def make():
        L, u = W.levels(career, section), W.usual(career, section)
        ids = set(lately(career, team, section))
        b = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team)]
        ok = SP.playing(career, section, team)
        games = b.groupby("player").match_id.nunique().sort_values(ascending=False, kind="stable")
        left = SP.gone(career, team)            # (with another side since: they'd be one of those who could come in)
        own = {p: int(n) for p, n in games.items() if p in ok and p in L.index and p not in left}
        away: dict = {}
        if section in SC.sections(career).index:
            c = SC.candidates(career, team, section)
            for p, r in (c.iterrows() if len(c) else ()):
                if (p not in games.index or p in left) and p in L.index and SC._enough(r, job_of(u, L.loc[p])):
                    away[p] = r["side"] if isinstance(r["side"], str) else ""
        return own, away
    return on_career(career, ("knocking_pool", section, team), make)


def known(r, role: str) -> bool:
    """Whether there's enough to go by to put a name forward: LEAST innings (or matches bowled in), here and elsewhere."""
    return min([r.inns] * (role != "Bowler") + [r.spells] * (role in ("Bowler", "All-rounder"))) + r.other >= LEAST


def changes(career, section: str, team: str, xi: list[str], names) -> list[dict]:
    """The changes to an eleven that would make it stronger, the most to gain first: {player (who goes out), role, job, keeps
    (the only keeper), best, rows}; `rows`: everybody of `names` who'd do better there, best first: {player, role, keeps, bat,
    bowl, gain (runs a match: with the bat, with the ball, together), own (at the job of the place: what's said)}; `best`: the one
    named for the place, nobody named twice.

    Better means at the job itself: a bowler's place goes only to somebody who bowls better, a batter's only to a better
    batter, an all-rounder's to somebody better on the whole and worse at neither (23 December: a bowler was to go for
    another who gave more away, because the other bats better). The rest of what they do counts in how much. Only an eleven
    short of bowlers may have one in for a batter, and one with no keeper somebody who keeps."""
    bk = W.book(career, section)
    u, rows = bk["u"], bk["rows"]
    keepers, spinners = SC.keepers_for(career, team), SC._spinners(career)
    role = {p: role_of(u, rows[p]) for p in dict.fromkeys(list(xi) + list(names)) if p in rows}
    behind = [p for p in xi if p in keepers]
    was = W.eleven(bk, xi)
    short, least = was["bowlers"] < u["main"], LEVEL[u["kind"]]

    def better(p, q, bat, bowl) -> bool:
        """Whether p, in q's place, does q's job better."""
        if bat + bowl < least or (behind == [q] and p not in keepers):
            return False
        if role[p] in TAKES.get(role[q], ()):
            job = SC._job(role[q])
            if job != "bat" and q in spinners and p not in spinners:
                return False
            return bat >= least if job == "bat" else bowl >= least if job == "bowl" else min(bat, bowl) > -least
        return fills(p, q) or bool(not behind and p in keepers and not rows[q].bowls)

    def fills(p, q) -> bool:
        """Whether p would be a bowler the eleven is short of, in the place of q, who isn't one."""
        return bool(short and rows[p].bowls and not rows[q].bowls)
    places, pairs = {}, []
    can = [p for p in dict.fromkeys(names) if p not in xi and p in role and known(rows[p], role[p])]
    for k, q in enumerate(xi):
        if q not in role:
            continue
        got = []
        for p, (batting, bowling) in W.with_each(bk, list(xi[:k]) + list(xi[k + 1:]), can).items():
            bat, bowl = float(batting - was["batting"]), float(bowling - was["bowling"])
            if better(p, q, bat, bowl):
                got.append(dict(player=p, role=role[p], keeps=p in keepers, bat=bat, bowl=bowl, gain=bat + bowl))
        if got:
            job = SC._job(role[q])
            for r in got:         # (somebody who bowls in for a batter, when the eleven is short of bowlers: judged on both)
                r["own"] = r["gain"] if job == "both" or fills(r["player"], q) else r[job]
            got.sort(key=lambda r: (-r["own"], -r["gain"], r["player"]))
            places[q] = dict(player=q, role=role[q], job=job, keeps=behind == [q], best=None, rows=got)
            pairs += [(-r["own"], k, r["player"], q) for r in got]
    used: set = set()
    for _, _, p, q in sorted(pairs):
        if places[q]["best"] is None and p not in used:
            places[q]["best"] = p
            used.add(p)
            if fills(p, q):
                places[q]["job"] = "both"
                for r in places[q]["rows"]:          # (and everybody named beside them the same way: an all-rounder worth 21.6 stood under them as 11.9, for the batting alone, 25 December)
                    r["own"] = r["gain"]
    out = [x for x in places.values() if x["best"]]
    worth = lambda x: next(r["own"] for r in x["rows"] if r["player"] == x["best"])   # noqa: E731
    return sorted(out, key=lambda x: (-worth(x), x["player"]))


def strongest(career, section: str, team: str, xi: list[str], names) -> list[str]:
    """The strongest eleven these names give, from `xi`: the change that helps most (`changes`: like for like, a keeper and enough
    bowlers kept), made again and again until none does. Each place keeps its number in the list, so who came in for whom can
    be read off it."""
    xi = list(xi)
    for _ in range(25):
        got = changes(career, section, team, xi, [p for p in names if p not in xi])
        if not got:
            break
        xi[xi.index(got[0]["player"])] = got[0]["best"]
    return xi


def look(career, team: str, section: str, top: int = 6) -> dict:
    """{places, kind, games (the side's in its last two seasons here), day, quiet}: `places`: `changes` to the side's last
    eleven, with what to expect of everybody: each place and row also has now (`expect`), games (of those), of, inns,
    spells, here (matches here in the career), other (matches of this kind elsewhere), new; and a row `where` ("" for
    somebody who has played for the side lately, else the side they play for). `rows`: the one named first, then the next
    best, `top` in all, `more` how many others."""
    kind, ids = W._kind(career, section), lately(career, team, section)
    out = dict(places=[], kind=kind, games=len(ids), day=None, quiet="")
    if not len(ids):
        return out
    out["day"] = SP.day_of(career, section, team)
    if section in SC.sections(career).index:
        out["quiet"] = SC.quiet(career, team, section)
    L, u = W.levels(career, section), W.usual(career, section)
    xi = (W.xis(career, section, team, 1) or [[]])[-1]
    own, away = pool(career, section, team)
    b = career.batting[career.batting.match_id.isin(set(ids)) & (career.batting.team == team)]
    games = b.groupby("player").match_id.nunique()

    def about(p):
        r = L.loc[p]
        return dict(now=expect(u, r), games=int(games.get(p, 0)), of=len(ids), inns=int(r.inns), spells=int(r.spells), here=int(r.games), other=int(r.other), new=bool(r.new))
    for x in changes(career, section, team, xi, list(own) + list(away)):
        rows = sorted(x["rows"], key=lambda r: (r["player"] != x["best"], -r["own"], r["player"]))
        out["places"].append(dict(x, **about(x["player"]), more=max(len(rows) - top, 0), rows=[dict(r, **about(r["player"]), where=away.get(r["player"], "")) for r in rows[:top]]))
    return out

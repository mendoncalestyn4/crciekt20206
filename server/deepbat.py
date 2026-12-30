"""How deep the batting goes, and the free runs given away, in words (the owner's picks of 30 December, design/chart-ideas/README.md): man by man (69E), when the top three fail (69F), whose
batting goes deepest (69G) and the wides and no-balls of every side (71A) on the team page; given and got, game by game (71B) in Insights, A side up close. The sums are ccstats/deepbat.py's."""

from __future__ import annotations

from ccstats import deepbat as DB
from ccstats.stats import as_word, counted, ordinal, plain, poss

from . import styleguide as SG

f0, f1 = lambda v: plain(v, 0), plain
BADGES = 8          # innings drawn one by one, the latest first
NAMES = {"fail": "They fail", "job": "They do their job", "shine": "They shine"}


def the_usual(secs, who: str) -> str:
    return f"the usual {as_word(secs[0])} {who}" if len(secs) == 1 else f"the usual {who} of each competition"


def of(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def whole(v) -> int:
    return int(plain(v, 0).replace(",", "")) if v is not None else 0


# --------------------------------------------------------------------------- 69E · how deep does it go, man by man
def order(career, parts, team: str, venue: str) -> dict | None:
    got = DB.men(career, parts, team, venue)
    if not got or not any(q["n"] for q in got["men"]):
        return None
    secs, last = [s for s, _ in parts], got["match"]
    rows = []
    for q, ok in zip(got["men"], got["makes"]):
        r, u = q["runs"], q["usual"] or 0.0
        d = None if r is None else whole(r) - whole(u)
        rows.append(dict(place=q["place"], player=q["player"], n=q["n"], runs=r, usual=u, diff=d, state="none" if d is None else "same" if abs(d) < 2 else "up" if d > 0 else "down", ok=bool(ok)))
    deep, n = got["deep"], len(rows)
    below = [r for r in rows if r["place"] > deep]
    say = lambda r: f"{r['player']} ({f0(r['runs'])})"        # noqa: E731
    little = [r for r in below if r["runs"] is not None and not r["ok"]][:2]
    helps = next((r for r in below if r["runs"] is not None and r["ok"]), None)
    batted = [r for r in rows if r["runs"] is not None]
    top = max(batted, key=lambda r: (r["diff"], r["runs"]))
    enough = {whole(q["enough"]) for q in got["men"]}
    line = f"{f0(got['men'][0]['enough'])} here" if len(enough) == 1 else "in the same competitions"
    if not deep:
        first = "Nobody in this eleven makes enough yet to say how deep the batting goes."
    elif deep >= rows[-1]["place"]:
        first = f"{poss(team)} batting goes all the way down: there are no two in a row who add little."
    else:
        first = f"{poss(team)} batting goes down to no. {deep}" + (f": {SG.listed([say(r) for r in little])} {of(len(little), 'adds', 'add')} little after that" if little else "") + "."
    tell = first + (f" {helps['player']} at no. {helps['place']} helps ({f0(helps['runs'])})." if deep and helps else "") + (f" {top['player']} beats the usual for the place by most (+{top['diff']})." if top["diff"] > 0 else "")
    new = [r for r in rows if r["n"] < 3]
    if new:
        tell += f" {SG.listed([r['player'] for r in new]) if len(new) <= 3 else f'{len(new)} of them'} {of(len(new), 'has', 'have')} batted fewer than 3 times, so take {of(len(new), 'that figure', 'those figures')} lightly."
    return dict(rows=rows, deep=deep, of=n, date=f"{last.date:%Y-%m-%d}", id=str(last.match_id), opp=last.away if last.home == team else last.home, tell=tell, **SG.lines(
        f"The eleven of {poss(team)} last match, in batting order: the runs each makes an innings, and the white line is what {the_usual(secs, 'batter')} makes in that place. The gold line is how far down the batting goes: "
        f"after it two in a row make less than half of what the usual first seven make ({line}).",
        f"{top['player']}, {f0(top['runs'])} an innings at no. {top['place']} (usually {f0(top['usual'])})", "Where the batting stops, and who bats too high or too low.", best_label="Beats the place by most" if top["diff"] > 0 else "Closest to the usual"))


# --------------------------------------------------------------------------- 69F · when the top three fail
def fail(career, parts, team: str, venue: str) -> dict | None:
    got = DB.top_three(career, parts, team, venue)
    n = sum(g["n"] for g in got)
    if not n:
        return None
    secs = [s for s, _ in parts]
    at = {s: DB.lines(career, s) for s in secs}
    m = career.matches.set_index("match_id")
    under = lambda k: ", ".join(f"{at[s][k]} in {as_word(s) + 's' if as_word(s) != s else s}" for s in secs) if len(secs) <= 3 else ""      # noqa: E731
    one = len(secs) == 1
    low, high = at[secs[0]]
    words = {"fail": f"the first three make under {low}" if one else "under two-thirds of the usual" + (f": under {under(0)}" if under(0) else ""),
             "job": f"{low} to {high - 1}" if one else "between the two", "shine": f"{high} or more" if one else "the usual or more" + (f": {under(1)}" if under(1) else "")}
    rows = []
    for g in got:
        x = g["innings"].head(BADGES)
        rows.append(dict(key=g["group"], name=NAMES[g["group"]], word=words[g["group"]], n=g["n"], won=g["won"], total=g["total"], usual_total=g["usual_total"], usual_win=g["usual_win"],
                         innings=[dict(id=str(r.match_id), o=r.o, opp=m.away[r.match_id] if m.home[r.match_id] == r.team else m.home[r.match_id], date=f"{r.date:%Y-%m-%d}", first=int(r.first), total=int(r.total), section=r.section)
                                  for r in x.itertuples()]))
    bad, good = got[0], got[2]
    if not bad["n"]:
        tell = f"{poss(team)} first three haven't failed yet in {counted(n, 'innings')}."
    else:
        t, u = bad["total"], bad["usual_total"]
        far = None if not u else t / u - 1
        tell = (f"When the first three fail, {team} {'made' if bad['n'] == 1 else 'make'} {f0(t)}" + ("" if u is None else f" (the usual side {f0(u)}), " + (
                "so the batting has some depth" if far > 0.05 else "so there's little behind them" if far < -0.05 else "about as much as anybody"))
                + (f", and won {bad['won'] or 'none'} of {'the ' if not bad['won'] else ''}{bad['n']}" if bad["n"] > 1 else f", and {'won' if bad['won'] else 'did not win'}") + "." + (f" Only {counted(bad['n'], 'such innings')} so far." if bad["n"] < 5 else ""))
    best = f"{good['won']} of {good['n']} won" if good["n"] else ""
    return dict(rows=rows, n=n, tell=tell, **SG.lines(
        f"Every innings by what the first three made together. A letter is one of {poss(team)}, the latest first, and how the match went; the white line is how often {the_usual(secs, 'side')} wins from there. "
        "An innings that ended with the first three still in (a small target, rain) isn't a failure, so it's left out; so are ties.",
        best, "How much hangs on the first three: a side with depth wins some of the games they fail in.", best_label="When they shine"))


# --------------------------------------------------------------------------- 69G · whose batting goes deepest
def deepest(career, parts, team: str, venue: str, shares: list[dict] | None) -> dict | None:
    t, us = DB.deepest(career, parts, team, venue)
    if len(t) < 2:
        return None
    one = us["one"]
    say = (lambda v: f"{f0(v)} runs") if one else (lambda v: f"{f0(v)}% of the usual")          # noqa: E731
    rows = [dict(team=r.team, place=int(r.place), n=int(r.n), mid=r.mid, tail=r.tail, after=r.after, first=None if r.first != r.first else r.first, mine=r.team == team) for r in t.itertuples()]
    me = next((r for r in rows if r["mine"]), None)
    a, z = rows[0], rows[-1]
    tell = "" if me is None else (f"{team} are {ordinal(me['place'])} of {len(rows)}: {say(me['after'])} an innings after the first three" + (f" (the usual side makes {f0(us['after'])})" if one else "") + ".")
    tell += (f" {a['team']} go deepest" if me is not a else " Nobody goes deeper") + (f", {z['team']} the least." if z is not me and z["after"] < a["after"] else ".")
    if shares:
        who = ("the first three", "nos 4 to 7", "nos 8 to 11")
        tell += f" Of all {poss(team)} runs " + ", ".join(f"{x['value']:.0f}% came from {w} ({'the average side ' if i == 0 else ''}{x['ref']:.0f}%)" if i == 0 else f"{x['value']:.0f}% from {w} ({x['ref']:.0f}%)" for i, (x, w) in enumerate(zip(shares, who))) + "."
    return dict(rows=rows, one=one, usual=us["after"], usual_first=us["first"], tell=tell, **SG.lines(
        "What each side makes in an innings once its first three are done with: the middle order (4 to 7) and the tail (8 to 11), the most first. Beside it, what the first three make."
        + ("" if one else " Each innings is set against the usual side's of the same competition: 100% is the usual.") + f" Only innings in which somebody after the first three batted; sides with {DB.RANKED} or more.",
        f"{a['team']}, {say(a['after'])}", "Who has batting to come, and whom early wickets hurt the most.", best_label="Deepest"))


# --------------------------------------------------------------------------- 71A · free runs given away
def free(career, parts, team: str, venue: str) -> dict | None:
    t, us = DB.free(career, parts, team, venue)
    if t.empty or team not in set(t.team):
        return None
    secs, one = [s for s, _ in parts], us["one"]
    if not us["any"]:
        return dict(rows=[], one=one, usual=0.0, tell="Nobody here has bowled a wide or a no-ball yet.", **SG.lines("The wides and no-balls each side's bowlers give away in a match.", "everybody level, not one given away yet", "Free runs."))
    say = (lambda v: f"{f1(v)} a match") if one else (lambda v: f"{f0(v)}% of the usual")          # noqa: E731
    rows = [dict(team=r.team, place=int(r.place), n=int(r.n), wides=r.wides, no_balls=r.no_balls, value=r.value, mine=r.team == team, gave_w=int(r.gave_w), gave_n=int(r.gave_n),
                 note=f"{counted(int(r.gave_w), 'wide')} and {counted(int(r.gave_n), 'no-ball')} in {counted(int(r.n), 'match')}" + (f" · byes {f1(r.byes)} and leg byes {f1(r.leg_byes)} a match" if r.byes or r.leg_byes else "")) for r in t.itertuples()]
    me = next(r for r in rows if r["mine"])
    shown = (lambda v: f1(v)) if one else (lambda v: f0(v))          # noqa: E731
    way = "as many as usual" if shown(me["value"]) == shown(us["value"]) else f"{'fewer' if me['value'] < us['value'] else 'more'} than the usual {f1(us['value'])}"
    nb = "not one no-ball" if not me["gave_n"] else f"{counted(me['gave_n'], 'no-ball')} in {counted(me['n'], 'match')}"
    a, z = rows[0], rows[-1]
    tell = (f"{team} give away {say(me['value'])}" + (f", {way}" if one else "") + f": {ordinal(me['place'])} of {len(rows)}. {counted(me['gave_w'], 'wide')} and {nb}."
            + (f" {a['team']} are the tidiest" if a is not me else " Nobody is tidier") + (f", {z['team']} the loosest." if z is not me and z["value"] > a["value"] else "."))
    return dict(rows=rows, one=one, usual=us["value"], tell=tell, **SG.lines(
        "The free runs each side's bowlers give away in a match, the fewest first: wides in blue, no-balls in orange. "
        + (f"The white line is {the_usual(secs, 'side')}." if one else "Each match is set against the usual side's of the same competition: 100% (the white line) is the usual.") + " Byes and leg byes aren't the bowlers', so they aren't in it.",
        f"{a['team']}, {say(a['value'])}", "A few free runs a match can be the difference in a close game.", best_label="Fewest"))


# --------------------------------------------------------------------------- 71B · given and got, game by game
def given(career, ids, team: str, where: str) -> dict | None:
    d = DB.given(career, ids, team)
    if d.empty:
        return None
    a, b, n = int(d.gave.sum()), int(d.got.sum()), len(d)
    if not a + b:
        return None
    rows = [dict(id=str(r.match_id), date=f"{r.date:%Y-%m-%d}", opp=r.opp, o=r.o, section=r.section, gave=int(r.gave), got=int(r.got)) for r in d.itertuples()]
    tidy = int((d.gave == 0).sum())
    worst = max(rows, key=lambda r: r["gave"])
    tell = (f"{team} gave away {counted(a, 'free run')} and were given {b:,} in {counted(n, 'match')}: " + ("as many as they got." if a == b else f"{abs(b - a):,} to the {'good' if b > a else 'bad'}.")
            + (f" {'Not one given away' if tidy == 1 else 'Nothing given away'} in {tidy} of them." if tidy else ""))
    return dict(rows=rows, gave=a, got=b, tell=tell, **SG.lines(
        f"The wides and no-balls of every match {team} played in {where}, the latest first: on the left what their bowlers gave away, on the right what they were given.",
        f"{worst['gave']} given away against {worst['opp']}", "Whether the bowling is tidy, and whether the other sides are more generous.", best_label="Most in a match", best_id=worst["id"]))

"""The parts of round 9 (the owner's 19 picks of 23 December, design/ROUND9_CHECKLIST.md), as the pages show them. Every
number comes from the engine; this only picks, words and arranges them. Each part says in its own words when a career has
too little for it yet."""

from __future__ import annotations

import pandas as pd

from ccstats import allrace as AR
from ccstats import batorball as BB
from ccstats import bowlplan as BP
from ccstats import handbook as HB
from ccstats import keep as KEEP
from ccstats import knocking as KN
from ccstats import luckgroups as LG
from ccstats import newfaces as NF
from ccstats import realluck as RL
from ccstats import scoutcheck as CK
from ccstats import sincecup as SC
from ccstats import slumps as SL
from ccstats import stands as SN
from ccstats import stillplaying as SP
from ccstats import stretches as ST
from ccstats import teamplay as TP
from ccstats import timeleft as TL
from ccstats import together as TG
from ccstats import trouble as TR
from ccstats import walkin as WK
from ccstats import wheremap as WM
from ccstats import worth as WO
from ccstats import xray as XR
from ccstats.bygroup import rows_of
from ccstats.competitions import ordered as in_order
from ccstats.stats import KIND, as_word, counted, of_them, often, ordinal, plain, poss, signed_pct, win_pct

from . import styleguide as SG
from .cache import kept
from .teampage import called, fmt, table
from ccstats.stats import on_day

EVERYONE = "Everyone"
RARE = "How rare: how many innings it takes there, on average, to see one as good; the rarest first, so a short format isn't ranked under a long one."
BLAME_LEAST = 3          # defeats before a season says what to fix first


def _day(d) -> str:
    return on_day(d)


def _month(d) -> str:
    return f"{pd.Timestamp(d):%b %Y}"


# --------------------------------------------------------------------------- real or luck (N1)
def mark(j: dict, real: str, luck: str = "", early: str = "") -> dict:
    """A mark for the page: {state, tip}: `real` / `luck` / `early` say what each means here (`early` when it isn't an "in it" against an "out of it": two players' meetings, two sides' games)."""
    if j["state"] == RL.EARLY and early:
        return dict(state=RL.EARLY, tip=f"Too early to say: {early} needed before luck can be told apart.")
    if j["state"] == RL.EARLY:
        n = j.get("n", j.get("met", 0))
        return dict(state=RL.EARLY, tip=(f"Too early to say: {often(n)} so far, and at least {RL.MIN_THERE} in it and {RL.MIN_THERE} out of it are needed before luck can be told apart."
                                         if n < RL.MIN_THERE else f"Too early to say: at least {RL.MIN_THERE} times out of it are needed too, to compare with."))
    if j["state"] == RL.SMALL:
        return dict(state=RL.SMALL, tip="It's real, but too small to matter" + (f": {_much(j['expect'], j['unit'])}" if j.get("unit") else "") + ".")
    return dict(state=j["state"], tip=real if j["state"] == RL.REAL else luck or "Could be luck: what happened is no more than dealing the same innings out at random often gives.")


def _much(v: float, unit: str) -> str:
    """"about 4 runs an innings", "about 0.2 runs an over", "about 6 points", "about 1 point"."""
    v = abs(v)
    if unit == "points":
        return f"about {counted(v, 'point')}" if v >= 0.5 else "under a point"
    return f"about {v:.1f} {unit}" if v < 1.95 else f"about {v:.0f} {unit}"


def split_mark(career, secs, player: str, side: str, by: str, which, better: bool | None = True, ids=None, measure: str = "", own=None) -> dict:
    """The mark beside a "best at…" or "weakest at…" of one player: more than luck, or could be luck, and what to expect
    from here on (ccstats/luckgroups.py). `better`: said as something they do better (or worse) at; None: whichever way it
    has gone. `own`: their innings as the page has them, the group in the column `by`."""
    j = LG.judge(career, secs, player, side, by, which, better, ids, measure, own)
    if j["state"] in (RL.EARLY, RL.SMALL):
        return mark(j, "")
    better = j["gap"] >= 0 if better is None else better
    bowl, more = side == "bowl", j["expect"] > 0
    word = ("better" if more else "worse") if bowl else ("more" if more else "fewer")
    expect = _much(j["expect"], j["unit"]) + (f" {word}" if bowl else f" {word}")
    seen = _much(j["gap"], j["unit"]) + (f" {'better' if j['gap'] > 0 else 'worse'}" if bowl else f" {'more' if j['gap'] > 0 else 'fewer'}")
    crowd = abs(j["own"]) < 0.5 * abs(j["all"]) if j["all"] else False
    whom = "most bowlers" if bowl else "most batters"
    if j["beyond"]:
        real = (f"More than luck: {player} does {'better' if better else 'worse'} in this than others do, even after allowing for what it does to everybody. "
                f"To expect: {expect} than in the rest of their cricket here.")
    else:
        real = (f"More than luck, and true of {whom} here, not only of {player}. To expect: {expect} than otherwise." if crowd else
                f"More than luck: {j['sure']:.0f}% sure that {player} really is {'better' if better else 'worse'} at this. To expect: {expect} than otherwise.")
    luck = (f"Could be luck: {seen} so far over {counted(j['n'], 'innings', 'innings') if side == 'bat' else counted(j['n'], 'time')}, but {'figures' if bowl else 'scores'} jump about that much by themselves. "
            + (f"To expect from here: {expect}" + (f", as {whom} do in it." if j["expect"] * j["gap"] < 0 and j["all"] * j["gap"] < 0 else ".")
               if abs(j["expect"]) >= 0.05 else "To expect from here: no different."))
    return mark(j, real, luck)


def picks(career, ids, team: str, opponent: str) -> tuple:
    """Your batters and bowlers against a side (seasonal.picks_against), each with `mark` ("pick", "think" or "") and `luck`, the mark beside it. Somebody is a pick, or one to think again
    about, only when their record there is more than luck; a good one that could be luck is said to be just that (until 25 December: "Pick" from two innings, beside "could be luck")."""
    from ccstats.seasonal import picks_against
    secs = tuple(career.matches[career.matches.match_id.isin(set(ids))].section.unique())
    out = []
    for side, d in zip(("bat", "bowl"), picks_against(career, ids, team, opponent)):
        words, marks, lucks = [], [], []
        for r in d.itertuples():
            good, bad = r.verdict.startswith("Pick"), r.verdict.startswith("Think")
            k = split_mark(career, secs, r.player, side, "opposition", opponent, good, ids, "" if side == "bat" else "average") if good or bad else None
            real = k is not None and k["state"] == RL.REAL
            words.append(r.verdict if real or not (good or bad) else f"{'Good' if good else 'Poor'} so far, but could be luck")
            marks.append("" if not real else "pick" if good else "think")
            lucks.append(k)
        new = d.assign(verdict=words, mark=marks, luck=lucks)
        new.attrs.update(d.attrs)
        out.append(new)
    return tuple(out)


def duel_mark(career, ids, batter: str, bowler: str, whole=None, batters=None, there: str = "", among=None) -> dict:
    """Who gets whom out: how often it was against how often it would be expected (B3). `ids`: the matches counted;
    `whole`: the competition whose pairs say how much pairs really differ (these matches, when left out); `batters`: all the
    batters asked about on the page (worked out together); `among`: the matches that say how often each of the two takes or loses a wicket
    (realluck.duels)."""
    like = RL.spread(career, whole) if whole is not None else None
    d = RL.duel(RL.duels(career, ids, batters if like is not None else None, like, among), batter, bowler)
    e, met = f"{d['expected']:.1f}", counted(d["met"], "meeting") + there          # (`there`: "in every format", where the page's own table counts only the ones ticked)
    out = mark(dict(d, n=d["met"]), f"More than luck: {bowler} has got {batter} out {often(d['times'])} in {met}, and {e} would be usual for the two of them.",
               f"Could be luck: {often(d['times'])} in {met}, and {e} would be usual for a bowler and a batter like these two.",
               early=(f"{often(d['times'])} in {counted(d['met'], 'meeting')} so far" if d["met"] else "they haven't met yet") + f", and at least {RL.MIN_THERE} meetings are")
    return dict(out, met=d["met"], times=d["times"], expected=round(float(d["expected"]), 1))


def duel_marks(career, ids, pairs: list[tuple[str, str]]) -> list[dict]:
    """The marks of several (batter, bowler) pairs over every match they've met in (the match plan's lines), worked out
    together; `ids`: the competition whose pairs say how much pairs really differ."""
    whole, who = tuple(career.matches.match_id), sorted({a for a, _ in pairs})
    return [dict(state=m["state"], tip=m["tip"]) for m in (duel_mark(career, whole, a, b, tuple(ids), who, ", every format counted") for a, b in pairs)]


def pair_marks(career, ids, pairs: list[tuple[str, str]], teams: list[str]) -> list[dict]:
    """Whether two batters really add more together than the same two do with anybody else (Player stories, Pairs)."""
    d = SN.together(career, ids)
    out = []
    for (a, b), team in zip(pairs, teams):
        n, over, v = d["rows"].get((team, min(a, b), max(a, b)), (0, 0.0, 1.0))
        if n < SN.LEAST:
            out.append(dict(state=RL.EARLY, tip=f"Too early to say: {counted(n, 'stand')} so far, and at least {SN.LEAST} are needed before luck can be told apart."))
            continue
        own = SN.believed(d, team, a, b)
        keep = d["tau2"] / (d["tau2"] + v)
        sure = RL._phi(abs(own) / (keep * v) ** 0.5) if keep > 0 else 0.5
        real = sure >= RL.SURE and abs(own) >= 1
        said = f"over {counted(n, 'stand')} they have added {_much(over, 'runs a stand')} {'more' if over > 0 else 'fewer'} than the same two do with anybody else"
        out.append(dict(state=RL.REAL if real else RL.LUCK, tip=(
            f"More than luck: {said}. To expect from here: {_much(own, 'runs')} {'more' if own > 0 else 'fewer'}." if real else
            f"Could be luck: {said}, no more than luck often gives." + (f" To expect from here: {_much(own, 'runs')} {'more' if own > 0 else 'fewer'}." if abs(own) >= 0.5 else ""))))
    return out


def fire_mark(career, section, player: str, side: str, ids=None) -> dict:
    """Whether the side really wins more when this player fires (Player stories)."""
    j = LG.fire(career, section, player, side, ids)
    if j["state"] in (RL.EARLY, RL.SMALL):
        return mark(j, "")
    up = j["expect"] >= 0
    crowd = abs(j["own"]) < 0.5 * abs(j["all"]) if j["all"] else False
    said = f"To expect: they win {_much(j['expect'], 'points')} {'more' if up else 'less'} often then"
    return mark(j, f"More than luck, and true of most players here, not only of {player}: a side wins more when one of its own fires. {said}." if crowd else
                f"More than luck: {player} firing goes with more wins than it does for most. {said}.", f"Could be luck: they have won {'less' if up else 'more'} often then so far, which isn't what to expect from it. {said}." if j["gap"] * j["expect"] < 0 else
                f"Could be luck: too few of them to tell from chance. {said}.")


def rival_mark(career, section, team: str, opp: str, better: bool = True) -> dict:
    """A favourite opponent or a bogey side: against what the two sides' ratings said before each match."""
    d = RL.rival(RL.rivals(career, section), team, opp, better)
    said = f"{team} have won {d['won']} of {counted(d['n'], 'match', 'matches')} with a winner against {opp}; the ratings before each match said about {d['expected']:.0f}"
    return mark(d, f"More than luck: {said}.", f"Could be luck: {said}.", early=f"{counted(d['n'], 'match', 'matches')} with a winner so far, and at least {RL.MIN_THERE} are")


# --------------------------------------------------------------------------- N7 · bat or ball
def bat_or_ball(career, team: str, sections: list[str], season_ids=None, season_word: str = "this season", only=None) -> dict | None:
    """One row per competition: how many of the side's defeats (and wins) were mainly the batting's or the bowling's,
    in the season (`season_ids`; None: no season picked) and over the career, and what to fix first. `only`: just these
    matches (home or away games)."""
    m = career.matches
    mine = m[((m.home == team) | (m.away == team)) & m.section.isin(sections)]
    if mine.empty:
        return None
    season, some = set(season_ids or []), None if only is None else set(only)
    rows, now, ever = [], [], []
    for sec in in_order(m, list(mine.section.unique())):
        d = kept(career, ("bat_or_ball", sec), lambda s=sec: BB.table(career, m[m.section == s].match_id))
        d = d[(d.team == team) & (d.match_id.isin(some) if some is not None else True)]
        if d.empty:
            continue
        q = d[d.match_id.isin(season)]
        now.append(q)
        ever.append(d)
        rows.append(dict(section=sec, now=BB.shares(q) if season_ids is not None else None, all=BB.shares(d)))
    if not rows:
        return dict(rows=[], none="No match with a winner here yet, or too few to know what's usual.")
    use, when = pd.concat(now), season_word
    if season_ids is None or int((~use.won.astype(bool)).sum()) < BLAME_LEAST:       # (one or two defeats say nothing)
        use, when = pd.concat(ever), "over the career"
    s = BB.shares(use)
    lost = s["lost"]
    if lost["n"]:
        most, what = max(lost["bat"], lost["ball"]), "batting" if lost["bat"] > lost["ball"] else "bowling"
        verdict = (f"Neither first: the batting and the bowling were each mainly behind half of the {counted(lost['n'], 'defeat')} {when}." if lost["bat"] == lost["ball"] else
                   f"Fix the {what} first: it was mainly behind {'the only defeat' if lost['n'] == 1 else f"{most} of the {counted(lost['n'], 'defeat')}"} {when}" + (", though it's close." if most / lost["n"] < 0.6 else "."))
        if lost["n"] < BLAME_LEAST:
            verdict = f"Only {counted(lost['n'], 'defeat')} so far, too few to say what to fix: {lost['bat']} mainly the batting, {lost['ball']} mainly the bowling."
    else:
        verdict = "No defeats yet."
    top = max(rows, key=lambda r: r["all"]["lost"]["n"])
    a = top["all"]["lost"]
    best = (f"{top['section']}: the {'bowling' if a['ball'] >= a['bat'] else 'batting'} was mainly behind {'the only defeat' if a['n'] == 1 else f"{max(a['ball'], a['bat'])} of {counted(a['n'], 'defeat')}"} over the career"
            if a["n"] else "no defeats yet")
    return dict(rows=rows, none="", verdict=verdict, when=season_word if season_ids is not None else "", **SG.lines(
        f"What was mainly behind each of {poss(team)} defeats and wins: the batting or the bowling, each measured in runs against the usual for that competition and season.",
        best, "Tells you what to fix first.", best_label="Most defeats"))


def match_blame(career, match_id: str, mine: list[str]) -> dict | None:
    """The match page's line: what was behind the result, from your side of it (the winners', when neither is yours)."""
    d = BB.of_match(career, match_id)
    if d.empty:
        return None
    own = d[d.team.isin(set(mine))]
    r = (own if len(own) == 1 else d[d.won]).iloc[0]
    return dict(team=r.team, won=bool(r.won), mainly=r.mainly, near=bool(r.near), bat=round(float(r.bat)), bowl=round(float(r.bowl)), text=BB.line(r))


# --------------------------------------------------------------------------- N14 · since the last World Cup
STATE = {"settled": "Settled", "nearly": "Nearly", "open": "Open", "early": "Too early"}


def since_cup(career, team: str, section: str) -> dict | None:
    d = SC.since(career, section, team)
    if not d:
        return None
    r = d["record"]
    pc = win_pct(r["won"], r["lost"], r["drawn"])
    rate = lambda x: win_pct(x["won"], x["lost"], x.get("drawn", 0))   # noqa: E731 - (draws count as not won, as in the win % above it: until 30 December they were left out here)
    good = [x for x in d["rows"] if x["won"] + x["lost"] >= 2]
    best = max(good, key=lambda x: (rate(x), x["won"]), default=None)
    worst = min(good, key=lambda x: (rate(x), -x["lost"]), default=None)
    open_ = [j["job"].lower() if not j["job"].startswith("No") else j["job"].replace("No", "no", 1) for j in d["jobs"] if j["state"] in ("open", "nearly")]
    done = [j for j in d["jobs"] if j["state"] == "settled"]
    title = f"Since {d['label']}" if d["label"] else f"{section} so far"
    said = [f"{'Ready to go' if not open_ else 'Still to settle: ' + SG.listed(open_)}." if d["jobs"] and d["jobs"][0]["state"] != "early" else "Too few matches since to say who has which job."]
    note = (f"{d['winner']} won {d['label']}. " if d["winner"] else "") + (f"{team} haven't played since {d['waiting']}, so this counts from {d['label'] or 'the start'}. " if d["waiting"] else "")
    return dict(title=title, label=d["label"], match=d["match"], winner=d["winner"], played=d["played"], record=r, win_pct=None if pc != pc else pc,
                rows=[dict(x, last=_day(x["last"])) for x in d["rows"]], counted=d["counted"], ready=len(done), of=len(d["jobs"]),
                jobs=[dict(j, word=STATE[j["state"]]) for j in d["jobs"]], verdict=" ".join(said), note=note,
                **SG.lines(f"{poss(team)} record in {section} since {d['label'] or 'the career began'}, against each side, and who has had each job in the last {counted(d['counted'], 'match', 'matches') if d['counted'] != 1 else 'match'}.",
                           (f"{best['opponent']}, {TP.wdl(best)}" + (f"; worst: {worst['opponent']}, {TP.wdl(worst)}" if worst and worst is not best else "")) if best else "no side met twice yet",
                           "Shows whether the side is ready for the next one: who you beat, and which jobs still change hands.", best_label="Best against"))


# --------------------------------------------------------------------------- N4 · Team X-ray
def xray(career, team: str, section, seasons: list[str] | None = None) -> dict:
    """`section`: a competition, or several (of those the side plays): every job against the usual side's in each, added up."""
    from .teampage import ids_of
    asked = [section] if isinstance(section, str) else list(section)
    m = career.matches
    if len(asked) > 1:
        plays = set(m.section[(m.home == team) | (m.away == team)])
        asked = [s for s in asked if s in plays] or asked[:1]
    several, section, key = len(asked) > 1, called(career, asked), "|".join(asked)
    every, opens = XR.periods(career, asked if several else asked[0])
    use = [s for s in (seasons or []) if s in every] or opens
    ids = tuple(i for s in use for i in ids_of(career, asked, s))
    d = kept(career, ("xray", key, tuple(sorted(use))), lambda: XR.table(career, ids))
    out = dict(section=key, several=several, comps=in_order(m, list(m.section[(m.home == team) | (m.away == team)].unique())), seasons=every, picked=use if sorted(use) != sorted(opens) else [], shown=use, rows=[], none="")
    x = d[d.team == team] if len(d) else d
    if not len(x):
        need, has = XR.needed(career, ids, team)          # (England had played 6, and were told they "need 3", 30 December)
        out["none"] = ("No matches here yet." if not every else f"Not enough yet: it takes {need} matches in {SG.listed(sorted(use))}, and {team} have {'played ' + str(has) if has else 'none'}."
                       if has < need else "Not enough yet: there's no other side with enough matches to compare with.")
        return out
    white = several or KIND.get(m[m.section == asked[0]].format.iloc[0], "one") != "multi"
    rate = "strike rate"
    for r in x.itertuples():
        g = d[d.job == r.job]
        best = g.iloc[0]
        bat = r.side == "bat"
        out["rows"].append(dict(
            job=r.job, side=r.side, place=int(r.place), of=int(r.of), weak=r.place / r.of > XR.WEAK, average=r.average, rate=r.rate if white or not bat else None,
            average_place=None if pd.isna(r.average_place) else int(r.average_place), rate_place=None if pd.isna(r.rate_place) else int(r.rate_place),
            usual_average=r.usual_average, usual_rate=r.usual_rate, best_team=best.team, best_average=best.average, best_rate=best.rate, rate_word=rate if bat else "economy",
            worth=float(r.worth), who=kept(career, ("xray_who", key, tuple(sorted(use)), team, r.job), lambda j=r.job: XR.who(career, ids, team, j)),
            dots=[dict(team=t, worth=round(float(w), 2)) for t, w in zip(g.team, g.worth)]))
    v = XR.verdict(d, team)
    w, b = v["weakest"], v["strongest"]
    name = {"Openers": "the openers", "The tail": "the tail", "New ball": "the new ball", "First change": "first change", "The rest": "the rest of the bowling"}
    low = lambda j: name.get(j) or j.replace("Nos.", "nos.").replace("No.", "no.")   # noqa: E731
    out["verdict"] = ("Best of all in every job." if w["place"] == 1 else
                      f"Weakest: {low(w['job'])}, {ordinal(w['place'])} of {w['of']}. Strongest: {low(b['job'])}, {ordinal(b['place'])} of {b['of']}.")
    out["white"] = white
    first = d[(d.job == b["job"])].iloc[0]
    out.update(SG.lines(f"Every job in {poss(team)} side among the {counted(w['of'], 'side')} with enough matches in {section} {SG.listed(sorted(use))}: what each is worth in {'% of the runs a side makes in a match, each competition against its own usual side' if several else 'runs a match'}, the best on the top step.",
                        f"{b['job']}, {ordinal(b['place'])} of {b['of']}" + ("" if b["place"] == 1 else f" (the best: {first.team})"),
                        "Shows which job needs a new player, and not only whether it's the batting or the bowling.", best_label="Strongest job"))
    return out


# --------------------------------------------------------------------------- N10 · best stretches
def stretches(career, ids, ticked: list[str], n: int | None, team: str, top: int, mine: list[str], teams: list[str]) -> dict:
    """The record books' tile: the best 20, 30 or 40 innings in a row, batting and bowling."""
    m = career.matches[career.matches.match_id.isin(set(ids))]
    kinds = set(m.format.map(KIND))
    team = team if team in set(teams) else ""
    long_ = {s: ST.longest(career, ids, s, team) for s in ("bat", "bowl")}
    can = [x for x in ST.LENGTHS if x <= max(long_.values())]
    n = n if n in ST.LENGTHS else next((x for x in ((ST.USUAL[next(iter(kinds))],) if len(kinds) == 1 else (30,)) if x in can), can[-1] if can else ST.LENGTHS[0])
    out = dict(lengths=list(ST.LENGTHS), n=n, team=team or EVERYONE, teams=[EVERYONE] + list(teams), parts=[])
    fast = kinds == {"t20"}
    where = " + ".join(ticked)
    for side in ("bat", "bowl"):
        d = kept(career, ("stretches", tuple(sorted(ids)), n, side, team), lambda s=side: ST.best(career, ids, n, s, team))
        part = dict(side=side, title="Batting" if side == "bat" else "Bowling", rows=[], none="")
        if d.empty:
            part["none"] = f"Nobody has {n} innings here yet{f' for {team}' if team else ''}" + (f": the most is {long_[side]}." if long_[side] else ".")
            out["parts"].append(part)
            continue
        x = d.head(top)
        for r in x.itertuples():
            line = (f"{counted(r.runs, 'run')}, out {often(r.outs)}, strike rate {r.strike_rate:.0f}" if side == "bat" else
                    f"{counted(r.wickets, 'wicket')} for {counted(r.runs, 'run')}, economy {r.economy:.2f}")
            part["rows"].append(dict(place=int(r.rank), player=r.player, team=r.team, average=round(float(r.average), 1), line=line, mine=r.team in set(mine),
                                     start=f"{r.start:%Y-%m-%d}", end=f"{r.end:%Y-%m-%d}", when=f"{_month(r.start)} – {_month(r.end)}", first_id=str(r.first_id), last_id=str(r.last_id)))
        t = d.iloc[0]
        what = (f"averaged {t.average:.1f}" + (f" at a strike rate of {t.strike_rate:.0f}" if fast else "") if side == "bat" else f"took {counted(t.wickets, 'wicket')} at {t.average:.1f}")
        part.update(SG.lines(f"The best {n} innings in a row {'with the bat' if side == 'bat' else 'with the ball'} in {where}{f' for {team}' if team else ''}, each player's best stretch once; the bar is when it was.",
                             f"{SG.with_team(t.player, t.team)} {what}, {_month(t.start)} to {_month(t.end)}",
                             "Compares players at their very best, not over whole careers.", best_label="Best ever"))
        part["count"] = len(d)
        out["parts"].append(part)
    out["note"] = (f"{n} innings in a row, in the order they were played. " + ("In T20s batters are ranked on the average and the strike rate together (average × strike rate ÷ 100), so a quick 40 counts for more than a slow one. " if fast else "")
                   + "Batting counts innings in the top seven; bowling, innings of two overs or more. Each player is listed once.")
    return out


def own_stretch(career, section: str, player: str, side: str, ids=None) -> dict | None:
    """The line on a player's page: their own best stretch here, when, and where it stands among everybody's."""
    def here():
        m = career.matches
        ids = tuple(m[m.section == section].match_id)
        return ids, tuple(sorted(ids)), KIND.get(m[m.section == section].format.iloc[0], "one") if len(ids) else "one"
    ids, in_order, kind = KEEP.on_career(career, ("stretch_of", section), here)
    for n in [ST.USUAL[kind]] + [x for x in reversed(ST.LENGTHS) if x < ST.USUAL[kind]]:
        d = kept(career, ("stretches", in_order, n, side, ""), lambda k=n: ST.best(career, ids, k, side, ""))
        x = rows_of(career, d, "player", player)
        if len(x):
            r = x.iloc[0]
            what = (f"averaged {r.average:.1f}" + (f" at a strike rate of {r.strike_rate:.0f}" if kind == "t20" else "") if side == "bat" else
                    f"{counted(r.wickets, 'wicket')} at {r.average:.1f}")
            place = "the best anybody has had" if r["rank"] == 1 else f"the {ordinal(r['rank'])} best of {counted(len(d), 'player')}"
            return dict(text=f"Best stretch: {what} over {n} innings, {_month(r.start)} to {_month(r.end)}: {place} in {section}.", n=n, place=int(r["rank"]), of=len(d),
                        first_id=str(r.first_id), last_id=str(r.last_id), start=f"{r.start:%Y-%m-%d}", end=f"{r.end:%Y-%m-%d}")
    return None


# --------------------------------------------------------------------------- N16 · the great race
def great_race(career, section, what: str, team: str, mine: list[str]) -> dict:
    """`section`: a competition, or several (their runs, or wickets, added up)."""
    what = "wickets" if what == "wickets" else "runs"
    secs = [section] if isinstance(section, str) else list(section)
    m = career.matches
    here = m[m.section.isin(secs)]
    section = called(career, secs)
    teams = sorted(set(here.home) | set(here.away))
    team = team if team in set(teams) else ""
    d = kept(career, ("great_race", tuple(secs), what, team), lambda: AR.race(career, secs, what, team))
    out = dict(what=what, team=team or EVERYONE, teams=[EVERYONE] + teams, by=d["by"], steps=d["steps"], top=d["top"], places=d.get("places", []), none="",
               players=[dict(p, mine=p["team"] in set(mine)) for p in d["players"]], leaders=d["leaders"])
    if not d["players"]:
        out["none"] = "Nobody has scored or taken a wicket here yet."
        return out
    top = d["players"][0]
    changes = d["leaders"][1:]
    said = (f"{top['player']} leads with {counted(top['v'][-1], what[:-1])}" + (f", {counted(top['v'][-1] - d['players'][1]['v'][-1], what[:-1])} ahead of {d['players'][1]['player']}" if len(d["players"]) > 1 else ""))
    out["story"] = [dict(step=x["step"], text=(f"{x['label']}: {x['player']} leads, {counted(x['value'], what[:-1])}" if not x["passed"] else f"{x['label']}: {x['player']} passes {x['passed']}, {counted(x['value'], what[:-1])}"))
                    for x in d["leaders"]]
    out.update(SG.lines(f"The most {what} in {section}{f' for {team}' if team else ''}, added up {'season by season' if d['by'] == 'season' else 'month by month'}: press play and watch who overtakes whom.",
                        said + (f". The lead has changed hands {often(len(changes))}" if changes else ""),
                        "Shows whose era was whose, and how each one ended.", best_label="In front now"))
    return out


# --------------------------------------------------------------------------- N9 · the captain's handbook
def handbook(career, section: str) -> dict:
    d = kept(career, ("handbook", section), lambda: HB.rules(career, section))
    said = [r for r in d["rules"] if not r["need"]]
    return dict(rules=d["rules"], matches=d["matches"], kind=d["kind"], proved=len(said), waiting=len(d["rules"]) - len(said),
                intro=(f"{counted(len(said), 'rule') if said else 'No rule yet'} from the {of_them(d['matches'], f'{as_word(section)} match', f'{as_word(section)} matches')} in your career{' (and the other cricket of the same length, where those are too few)' if any(r['n'] > 4 * d['matches'] for r in said) else ''}" + (f", {len(d['rules']) - len(said)} still waiting for more" if len(d["rules"]) > len(said) else "") + "."))


# --------------------------------------------------------------------------- N15 · the map
def where_map(career, ids, team: str) -> dict:
    d = WM.record(career, ids, team)
    good = [p for p in d["places"] if p["pct"] is not None and p["won"] + p["lost"] >= 3 and not p["own"]]
    best = max(good, key=lambda p: (p["pct"], p["played"]), default=None)
    worst = min(good, key=lambda p: (p["pct"], -p["played"]), default=None)
    show = lambda p: f"{p['town'] or p['place']}, {p['won']} of {p['won'] + p['lost']} ({p['pct']:.0f}%)"   # noqa: E731
    out = dict(map=d["map"], places=[dict(p, games=[dict(g, date=_day(g["date"])) for g in p["games"]]) for p in d["places"]],
               nowhere=dict(d["nowhere"], games=[dict(g, date=_day(g["date"])) for g in d["nowhere"]["games"]]) if d["nowhere"] else None)
    out.update(SG.lines(f"How often {team} win in each {'country' if d['map'] == 'world' else 'town'}: the bluer the better, the more orange the worse, a bigger circle for more matches.",
                        (show(best) + (f"; worst: {show(worst)}" if worst and worst is not best else "")) if best else "no away ground with three matches with a winner yet",
                        "Shows where the side travels well, at a glance. Click a place for its matches.", best_label="Best away"))
    return out


# --------------------------------------------------------------------------- N11 · new faces
def new_faces(career, ids, me: str, opp: str) -> dict | None:
    d = NF.since(career, ids, me, opp)
    if not d:
        return None
    kind = KIND.get(career.matches[career.matches.match_id.isin(set(ids))].format.mode().iloc[0], "one")

    def one(p):
        bat = (f"averages {p['average']:.1f}" if p["average"] == p["average"] and p["average"] is not None else f"{counted(p['runs'], 'run')}, never out") + (
            f" at {p['strike_rate']:.0f}" if kind != "multi" and p["strike_rate"] == p["strike_rate"] else "") + f" in {p['innings']} innings" if p["innings"] and p["bats"] else ""
        bowl = ((counted(p["wickets"], "wicket") if p["wickets"] else "no wickets") + (f" at {p['bowl_average']:.1f}" if p["wickets"] else "") + (f", economy {p['economy']:.2f}" if kind != "multi" and p["economy"] == p["economy"] else "")
                + f" in {counted(p['spells'], 'match', 'matches')}") if p["spells"] and p["bowls"] else ""
        return dict(player=p["player"], games=p["games"], of=p["of"], position=round(p["position"]) if p["position"] == p["position"] and p["position"] is not None else None, did="; ".join(x for x in (bat, bowl) if x) or "hasn't batted or bowled here yet",
                    verdict=p["verdict"], first=_day(p["first"]) if p["first"] is not None and p["first"] == p["first"] else "")
    new, gone = [one(p) for p in d["new"]], [one(p) for p in d["gone"]]
    k = d["now_games"]
    if not k:
        line = f"{opp} haven't played here since you last met on {_day(d['last'])}: expect the side you know."
    elif not new and not gone:
        line = f"The same players as when you last met on {_day(d['last'])}."
    else:
        line = (f"Since you last met on {_day(d['last'])}, {counted(len(new), 'new player') if new else 'nobody new'} {'have' if len(new) > 1 else 'has'} come in and "
                f"{counted(len(gone), 'player') if gone else 'nobody'} of that side {'have' if len(gone) > 1 else 'has'} gone" + (": your old plan may be out of date." if len(new) >= 4 else "."))
    return dict(line=line, last=_day(d["last"]), last_id=d["last_id"], new=new, gone=gone, stayed=d["stayed"], games=k,
                note=(f"The side now: everybody in {poss(opp)} last {'match' if k == 1 else counted(k, 'match', 'matches')} here since you met. " if k else "") + "The old side: everybody they used in the last series against you.")


# --------------------------------------------------------------------------- B2 · what usually happens next
def slumps(career, section, mine: list[str]) -> dict:
    """The "What usually happens next" tile: what followed every slump (and purple patch) here, and who is in one now.
    `section`: a competition, or several (each batter against their own usual in each, then counted together)."""
    m = career.matches
    secs = [section] if isinstance(section, str) else list(section)
    several = len(secs) > 1
    of = {s: tuple(m[m.section == s].match_id) for s in secs}
    past = lambda names: pd.concat([kept(career, ("slumps", s), lambda s=s: SL.history(career, m[m.section == s].match_id)) for s in names])   # noqa: E731
    hist = past(secs)
    a, b, where = SL.usual_next(hist), SL.usual_next(hist, "patch"), called(career, secs)
    if a is None and not several:         # too few here: every competition of the same kind of cricket, each player against their own usual in each
        kind = KIND.get(m[m.section == secs[0]].format.iloc[0], "one") if of[secs[0]] else "one"
        every = past([s for s, g in m.groupby("section") if KIND.get(g.format.iloc[0]) == kind] or secs)
        a, b = SL.usual_next(every), SL.usual_next(every, "patch")
        where = {"multi": "all multi-day cricket", "one": "all one-day cricket", "t20": "all T20 cricket"}[kind]
    now = pd.concat([kept(career, ("slumps_now", s), lambda s=s: SL.now(career, of[s])).assign(section=s) for s in secs], ignore_index=True)
    mine_s = set(mine)
    out = dict(where=where, next=a, patch=b, advice=SL.advice(a), none="" if a else f"Not enough slumps yet to say what usually follows one ({SL.MIN_KNOWN} are needed).", line=SL.line(a, where))
    for k in ("slump", "patch"):
        x = now[now.kind == k]
        x = x.sort_values("depth", ascending=k == "slump", kind="stable")
        x = pd.concat([x[x.team.isin(mine_s)], x[~x.team.isin(mine_s)].head(12)]).sort_values("depth", ascending=k == "slump", kind="stable")
        nx = a if k == "slump" else b
        t = table(["Player", "Team", *(["Competition"] if several else []), "Usual", "Last 10", "To expect"],
                  [[r.player, r.team, *([r.section] if several else []), fmt(r.usual, 1), fmt(r.then, 1), fmt(r.usual * nx["share"] / 100, 1) if nx else "–"] for r in x.itertuples()], num=[2 + several, 3 + several, 4 + several],
                  hi=[r.team in mine_s for r in x.itertuples()])
        out[k + "s"] = t if len(x) else None
    if a:
        out.update(SG.lines(f"What the next {SL.LAST} innings brought after every slump in {where}: a slump is ten innings at under {SL.SLUMP * 100:.0f}% of the batter's usual average"
                            + (" in the same competition." if several else "."),
                            f"{a['share']:.0f}% of their usual in the next ten ({counted(a['n'], 'slump')})", "Tells you how long to stay patient before you drop a proven player.",
                            best_label="The middle one made"))
    return out


def slump_line(career, section: str, team: str, side) -> str:
    """For the Inbox's selection alerts: who of the side is in a slump, and what usually follows one here ("" when nobody
    is, or too little is known)."""
    d = slumps(career, section, [team])
    if not d["next"]:
        return ""
    m = career.matches
    now = kept(career, ("slumps_now", section), lambda: SL.now(career, tuple(m[m.section == section].match_id)))
    x = now[(now.kind == "slump") & (now.team == team) & now.player.isin(set(side))]
    if x.empty:
        return ""
    who = SG.listed([f"{r.player} ({r.then:.1f} in the last ten, usually {r.usual:.1f})" for r in x.itertuples()])
    nx = d["next"]
    return f"In a slump: {who}. What usually happens next in {d['where']}: {nx['share']:.0f}% of their usual over the next ten innings. {SL.advice(nx)}"


# --------------------------------------------------------------------------- B5 · the chase calculator with the time left
def _pct(v: float) -> str:
    return "under 1%" if 0 < v < 0.5 else "over 99%" if 99.5 <= v < 100 else f"{v:.0f}%"


def chase_time(career, section: str, target: int, now: int, down: int, left: int | None) -> dict:
    """A multi-day chase as it stands, with the overs left: won, drawn or lost, a wicket either way and more or less time."""
    md = kept(career, ("timeleft", section), lambda: TL.model(career, section))
    need = target - now
    longest = md["length"]["overs"]
    left = left if left is not None else TL.usual_left(md, need, down)
    left = int(min(max(left, 1), longest))
    c, seen = TL.chase(md, need, down, left), TL.alike(md, need, down, left)
    out = dict(left=left, need=need, longest=longest, n=md["n"], own=md["own"], none="", win=c["win"], draw=c["draw"], lose=c["lose"],
               kpis=[dict(k="Chasers win", v=_pct(c["win"])), dict(k="Draw", v=_pct(c["draw"])), dict(k="Defenders win", v=_pct(c["lose"]))])
    what = SG.listed([x for x in ((f"{seen['won']} got there" if seen["won"] else ""), (f"{seen['drawn']} {'was' if seen['drawn'] == 1 else 'were'} drawn" if seen["drawn"] else ""),
                                  (f"{seen['lost']} {'was' if seen['lost'] == 1 else 'were'} bowled out" if seen["lost"] else "")) if x])
    out["line"] = f"Needing {need} with {counted(10 - down, 'wicket')} and {counted(left, 'over')} left" + (f". In the {seen['n']} real last innings most like it, {what}." if seen["n"] >= 5 else ".")
    rows = []
    for w in sorted({max(0, down - 1), down, min(9, down + 1)}):
        x = TL.chase(md, need, w, left)
        rows.append([f"{w} down", _pct(x["win"]), _pct(x["draw"]), _pct(x["lose"])])
    out["wickets"] = table(["Wickets down", "Chasers win", "Draw", "Defenders win"], rows, num=[1, 2, 3], hi=[r[0] == f"{down} down" for r in rows])
    steps = [v for v in (20, 40, 60, 80, 100, 130) if v <= longest and abs(v - left) >= 8]
    out["bars"] = [dict(left=v, win=x["win"], draw=x["draw"], lose=x["lose"], on=v == left) for v in sorted(steps + [left]) for x in (TL.chase(md, need, down, v),)]
    top = max(out["bars"], key=lambda b: b["draw"])
    out.update(SG.lines(f"The same chase with fewer or more overs left: {need} to get, {counted(10 - down, 'wicket')} in hand.",
                        f"{counted(top['left'], 'over')} left: {_pct(top['draw'])} drawn" if top["draw"] >= 5 else "the draw hardly comes into it with this much time",
                        "Shows whether to go for the target or bat out time, and how much time to leave them when you declare.", best_label="Drawn most often"))
    whose = (f"the {of_them(md['own'], 'last innings', 'last innings')} in {section}" + (f", and a little from the other {md['n'] - md['own']:,} in multi-day cricket" if md["n"] > md["own"] else "")
             if md["own"] else f"the {of_them(md['n'], 'last innings', 'last innings')} in all your multi-day cricket ({section} has none yet)")
    if md["n"] < TL.FEWEST:       # (a new career: what is usual in cricket, and the few it has)
        whose = "what is usual in cricket over several days" + (f" and the {counted(md['n'], 'last innings', 'last innings') if md['n'] != 1 else 'one last innings'} your career has had so far" if md["n"] else "")
    out["note"] = (f"Learnt from {whose}: how often the wickets in hand and the overs left were enough for what was needed. A match here lasts about {counted(longest, 'over')}; the overs left are what remains of them. "
                   "The scorecards don't print when each run came, so an innings is taken to have gone at a steady rate between its wickets. Matches cut by rain are left out.")
    return out


# --------------------------------------------------------------------------- B4 · the stand to expect
def pairs(career, ids, section: str, team: str) -> dict:
    from ccstats.matchplan import current_side
    cur = current_side(career, set(ids), team)
    players = {r.player: float(r.pos) for r in cur.itertuples() if r.pos <= 7} if len(cur) else None
    d = SN.pairs(career, ids, team, players or None)
    if d.empty:
        return dict(none="Nobody has batted for them here yet.")
    top = d.head(20)
    most = float(max(top.expect.max(), 1))
    rows = [dict(a=r.a, b=r.b, wicket=int(r.wicket), wicket_said=f"{ordinal(int(r.wicket))} wicket", expect=float(r.expect), usual=float(r.usual) if r.usual == r.usual else None, over=float(r.over) if r.over == r.over else None,
                 share=float(r.expect) / most * 100, stands=int(r.stands), runs=int(r.runs), average=r.runs / r.broken if r.broken else None, best=int(r.best), known=bool(r.known)) for r in top.itertuples()]
    t = top.iloc[0]
    return dict(rows=rows, none="", **SG.lines(
        f"The stand to expect from every two of {poss(team)} batters as the side is now: the usual stand for the wicket they'd bat together, and what each of the two usually adds; the furthest above the usual first.",
        f"{t.pair}, {counted(t.expect, 'run')} for the {ordinal(int(t.wicket))} wicket (usual {t.usual:.0f})", "Picks the two best batters for the job, not a pair that got lucky once.", best_label="Best together"),
        note=("How much a pair's own record counts is worked out from every pair here: " + (
            f"pairs in {section} differ by only about {counted(d.attrs['differ'], 'run')} a stand beyond what their two batters add with anybody, so a long record together counts a little and a short one hardly at all."
            if d.attrs["differ"] >= 0.5 else f"pairs in {section} don't differ beyond what their two batters add with anybody, so their record together adds nothing to this."
            if d.attrs["judged"] >= SN.MIN_PAIRS else f"there are too few pairs with a long record in {section} to say yet, so only the two batters count.")))


# --------------------------------------------------------------------------- B9 · the bowling plan
def bowling_plan(career, section: str, team: str) -> dict:
    d = BP.plan(career, section, team)
    if d["none"]:
        return dict(none=d["none"])
    unit = "five balls" if d["unit"] != "over" else "over"
    hundred = d["unit"] != "over"
    rows = [dict(player=b["player"], job=b["job"], overs=counted(b["balls"], "ball") if hundred else counted(b["overs"], "over"), runs=round(b["runs"]), wickets=round(b["wickets"], 1), economy=b["economy"], average=b["average"], new=b["new"], spells=b["spells"])
            for b in d["bowlers"]]
    multi = d["kind"] == "multi"
    word = "an innings" if multi else "the innings"
    total = f"{d['runs']:.0f} all out" if round(d["wickets"]) >= 10 else f"{d['runs']:.0f} for {d['wickets']:.0f}"      # (nobody is 268 for 10)
    vs = d["runs"] - d["usual"]
    return dict(none="", kind=d["kind"], rows=rows, order=d["order"], unit=unit, total=total, runs=round(d["runs"]), usual=round(d["usual"]), others=d["others"], short=d["short"],
                verdict=f"About {total} for {word}, " + (f"{counted(abs(vs), 'run')} {'fewer' if vs < 0 else 'more'} than a usual attack gives away here." if abs(vs) >= 1 else "the same as a usual attack gives away here."),
                **SG.lines(f"Who bowls when, for {team} as the side is now" + (": one box for every over" if not multi and not hundred else ": one box for every five balls" if hundred else "") + ".",
                           f"{min(rows, key=lambda r: r['economy'])['player']}, {min(r['economy'] for r in rows):.2f} an over to expect", "A plan you can copy straight into the game.", best_label="Cheapest"),
                note=("The five best bowlers of the side as it is now, by what to expect of each (their record here, pulled towards the usual while it's short). The new ball goes to the two who usually take it; "
                      "whether a bowler does better with it or later is no more than luck in this game. " + ("Nobody bowls more than the limit or twice running, and the new-ball pair comes back for the end." if not multi else
                      "How long each spell is comes from how the overs of an innings are usually shared by the order bowlers come on.")))


# --------------------------------------------------------------------------- B10 · knocking on the door
KIND_OF = {"bat": "Batter", "bowl": "Bowler", "both": "All-rounder"}


def worth_said(job: str, bat: float, bowl: float) -> str:
    """What a player is worth in runs a match, in their own terms: a batter "adds 1.3 runs", a bowler "saves 3.0 runs", an
    all-rounder both; "costs" below a usual player in the same place."""
    def one(v, up):
        return "as usual" if abs(v) < 0.05 else f"{up if v > 0 else 'costs'} {abs(v):.1f}"
    a, b = one(bat, "adds"), one(bowl, "saves")
    if job == "bat":
        return a if a == "as usual" else f"{a} runs"
    if job == "bowl":
        return b if b == "as usual" else f"{b} runs"
    return f"{a} with the bat, {b} with the ball"


def _gain_said(row: dict, job: str, least: float) -> str:
    """What somebody would change in the place of the one in the team, in the job's own terms (`row`: one of knocking.look's
    rows): a batter would "add 7.5 runs a match", a bowler "save 10.7 runs a match", an all-rounder both when both count
    (`least` runs or more), what they'd do better first: "save 17.3 runs with the ball and add 4.9 with the bat, a match"."""
    a, b = row["bat"], row["bowl"]
    if job == "bowl":
        return f"save {b:.1f} runs a match"
    if job == "bat":
        return f"add {a:.1f} runs a match"
    if min(abs(a), abs(b)) < least:
        return f"add {a:.1f} runs a match" if a > b else f"save {b:.1f} runs a match"
    x, y = sorted([("add" if a > 0 else "lose", a, "with the bat"), ("save" if b > 0 else "give away", b, "with the ball")], key=lambda v: (v[1] < 0, v[2] == "with the bat" and row["role"] == "Bowler"))
    return f"{x[0]} {abs(x[1]):.1f} runs {x[2]} {'and' if y[1] > 0 else 'but'} {y[0]} {abs(y[1]):.1f}{' more' if y[0] == 'give away' else ''} {y[2]}, a match"


def _rests_on(job: str, r: dict) -> str:
    """How much cricket a figure comes from: "36 matches bowled in here, 14 elsewhere", "new here: 10 matches elsewhere"."""
    if r["new"]:
        return f"new here: {counted(r['other'], 'match', 'matches')} elsewhere"
    here = {"bat": counted(r["inns"], "innings"), "bowl": counted(r["spells"], "match", "matches") + " bowled in",
            "both": f"{counted(r['inns'], 'innings')} and {counted(r['spells'], 'match', 'matches')} bowled in"}[job]
    return f"{here} here" + (f", {counted(r['other'], 'match', 'matches')} elsewhere" if r.get("other") else "")


# what each job is compared on: heading, figure, places after the point, whether more is better, only in short formats
DOOR = {"bat": [("Average", "avg", 1, True, False), ("Strike rate", "sr", 0, True, True)],
        "bowl": [("Wickets a match", "wkts", 1, True, False), ("Runs given away a match", "given", 1, False, True), ("Bowling average", "bowl_avg", 1, False, False), ("Economy", "econ", 2, False, True)]}
DOOR["both"] = [("Batting average", *DOOR["bat"][0][1:]), DOOR["bat"][1], *DOOR["bowl"][2:]]


def knocking(career, section: str, team: str) -> dict:
    """Who should come in, and for whom: each change as OUT (in the side's last eleven) and IN (who would do better at the same
    job), their figures side by side in the job's own terms: a bowler by wickets and runs given away, a batter by runs, an
    all-rounder by both (ccstats/knocking.py)."""
    d = KN.look(career, team, section)
    if not d["games"]:
        return dict(none=f"{team} haven't played here yet.")
    white, games = d["kind"] != "multi", counted(d["games"], "match", "matches")
    day = _day(d["day"])
    note = (f"Out: in {poss(team)} last eleven here ({day}). In: anybody else still playing who would do better at the same job: whoever has played for {team} here in the last two seasons ({games}), and those who can come in from outside. "
            "Everybody is judged on what to expect of them here: their record pulled towards the usual while it's short, and somebody new to this level on what their other cricket says, so two good games can't put a name here. "
            f"Still playing: seen in the year before {day}, or up to two years before it when their own side's scorecards stop there too.")
    if not d["places"]:
        return dict(none=f"Nobody who still plays would do better than anybody in {poss(team)} last eleven ({day}).", note=note, quiet=d["quiet"])
    last = (WO.xis(career, section, team, 1) or [[]])[-1]

    def lately(x):
        if d["games"] == 1:
            return "the last match" if x["games"] else "not in the last match"
        return f"{x['games']} of the last {games}" if x["games"] < d["games"] else f"all of the last {games}"
    changes, least = [], KN.LEVEL[d["kind"]]
    for a in d["places"]:            # (the most to gain first)
        job, best = a["job"], a["rows"][0]
        cols = [c for c in DOOR[job] if white or not c[4]]
        # (a bowler's place is about bowling alone, a batter's about batting alone: the owner's rule of 23 December)
        gains = [("Runs added with the bat, a match", "bat")] * (job != "bowl") + [("Runs saved with the ball, a match", "bowl")] * (job != "bat")
        tape = []
        for head, key, dp, more, _ in cols:
            v, w = f"{a['now'][key]:.{dp}f}", f"{best['now'][key]:.{dp}f}"
            tape.append(dict(label=head, out=v, into=w, better="" if v == w else "in" if (float(w) > float(v)) == more else "out"))

        def row(x, where, a=a, job=job, cols=cols, gains=gains):
            ups = ["–" if x is a else plain(x[k], 1) for _, k in gains]
            return [x["player"], where] + [f"{x['now'][key]:.{dp}f}" for _, key, dp, *_ in cols] + ups + [_rests_on(job, x)]
        rows = [row(a, "OUT: in the last eleven")] + [row(r, r["where"] or lately(r)) for r in a["rows"]]
        t = table(["Player", "From"] + [c[0] for c in cols] + [g[0] for g in gains] + ["Rests on"], rows, num=range(2, 2 + len(cols) + len(gains)), hi=[True] + [False] * len(a["rows"]))
        changes.append(dict(job=job, kind=KIND_OF[job], player=a["player"], role=a["role"].lower() + (", keeps wicket" if a["keeps"] else ""), lately=lately(a),
                            into=dict(player=best["player"], side=best["where"] or team, role=best["role"].lower() + (", keeps wicket" if a["keeps"] else ""), lately=f"plays for {best['where']}" if best["where"] else lately(best), rests=_rests_on(job, best)),
                            tape=tape, gain=_gain_said(best, job, least), others=[dict(player=r["player"], gain=round(r["own"], 1)) for r in a["rows"][1:]], more=a["more"], table=t,
                            swap="|".join(best["player"] if p == a["player"] else p for p in last)))
    top = d["places"][0]
    n = len(d["places"])
    return dict(none="", changes=changes, quiet=d["quiet"], note=note, day=day,
                say=f"{counted(n, 'change')} would make {poss(team)} last eleven ({day}) better. Left: the one in the team now, who would go out. Right: the one who should replace them.",
                **SG.lines(f"Who should come into {poss(team)} last eleven, and for whom: each change shows the one in the team (OUT) and the one who would do better at the same job (IN), side by side.",
                           f"{top['rows'][0]['player']} in for {top['player']}: would {_gain_said(top['rows'][0], top['job'], least)}", "Who to bring in, and for whom.", best_label="Most to gain"))


# --------------------------------------------------------------------------- B7 · scouting that checks itself
def scout_check(career, team: str, section: str) -> dict:
    conv = kept(career, ("scout_conv", team, section), lambda: CK.conversions(career, team, section))
    ups, mine = CK.call_ups(career, section), CK.call_ups(career, section, team)
    carry = WO.carry(career, section)
    out = dict(section=section, none="", conversions=None, carry=[], score=[], mine=None, starts=None)
    if conv:
        out["conversions"] = table(["Competition", "Played both", "Measured", "Batting 50", "Bowling 30"],
                                   [[c["feeder"], c["players"], "–" if c["measured"] is None else signed_pct(c["measured"]), f"{c['fifty']:.1f}", f"{c['thirty']:.1f}"] for c in conv], num=[1, 2, 3, 4])
        out["conversions"]["note"] = (f"Measured: how much more (or less) the players who have played in both average in {section} than there. Batting 50 and Bowling 30: what Scouting counts an average of 50, or of 30 with the ball, there as here: "
                                      "the measured gap, pulled towards the usual one while few have played both, and never easier than that.")
    words = dict(avg="A batting average", rate="A strike rate", bowl="A bowling average", econ="An economy")
    out["carry"] = [dict(what=words[k], share=v["share"] * 100, players=v["players"], own=v["own"]) for k, v in carry.items()]
    top = max(carry.items(), key=lambda kv: kv[1]["share"])
    low = min(carry.items(), key=lambda kv: kv[1]["share"])
    out["carry_lines"] = SG.lines(f"How much of a gap between two players in domestic and league cricket is still there in {section}: at 100% all of it, at 0% none.",
                                  f"{words[top[0]][2:].lstrip().lower() if words[top[0]].startswith('A ') else words[top[0]][3:]}, {top[1]['share'] * 100:.0f}%; least: {words[low[0]].split(' ', 1)[1]}, {low[1]['share'] * 100:.0f}%",
                                  "Tells you which domestic number to believe when you pick somebody new.", best_label="Carries over most")
    for job, word in (("bat", "batters"), ("bowl", "bowlers")):
        s, own = CK.score(ups, job), CK.score(mine, job)
        if s:
            out["score"].append(dict(job=word, **{k: s[k] for k in ("n", "better", "as_expected", "worse", "expected", "did")}, trust=CK.trust(s["link"], s["n"]), own=own))
    if len(mine):
        x = mine.head(12)
        out["mine"] = table(["Player", "Came in", "As", "Average before", "Expected here", "Did", "Innings", ""],
                            [[r.player, _day(r.date), "batter" if r.job == "bat" else "bowler", fmt(r.was, 1), fmt(r.expected, 1), fmt(r.did, 1), int(r.inns), r.verdict] for r in x.itertuples()], num=[3, 4, 5, 6])
        out["mine"]["note"] = f"Everybody who came into {poss(team)} side here with a domestic or league record first. Expected: what Scouting would have said that day. Did: their first {CK.FIRST} innings here. As expected: within 15%."
    s, own = CK.starts(career, section), CK.starts(career, section, team)
    if s:
        b = s["blocks"][0]
        out["starts"] = dict(players=s["players"], blocks=s["blocks"], own=own, team=team, **SG.lines(
            f"What {counted(s['players'], 'new batter')} in {section} averaged in their first innings, against the usual at the same places.",
            f"{b['label'].lower()}: {b['average']:.1f} against the usual {b['usual']:.1f} ({b['share']:.0f}%)", "Give a new player more than five innings before you judge them.", best_label="At the start"))
    if not conv and not out["score"] and not s:
        out["none"] = f"Nobody has come into {section} from other cricket yet, so there's nothing to check."
    return out


# --------------------------------------------------------------------------- B11 · when the side is in trouble
def trouble(career, ids, section, mine: list[str]) -> dict:
    """`section`: a competition, or several (each innings then counts against its own competition's usual)."""
    secs = [section] if isinstance(section, str) else list(section)
    several, where = len(secs) > 1, called(career, secs)
    d, r = TR.table(career, ids), TR.rescues(career, ids)
    out = dict(trouble=None, rescues=None, trouble_none="")
    mine_s = set(mine)
    if d.empty:
        out["trouble_none"] = f"Nobody has come in with the side in trouble {TR.LEAST} times yet."
    else:
        x = d.head(20)
        x = pd.concat([x, d[d.team.isin(mine_s) & ~d.player.isin(set(x.player))].head(6)])
        # (several formats: what to expect in each differs, so it's said against the usual there: 100% = usual)
        due = (lambda p: f"{p['index']:.0f}%") if several else (lambda p: fmt(p.expect, 1))
        t = table(["Player", "Team", "To expect", "In trouble", "Otherwise", "Inns", "Best", "Of their usual"],
                  [[p.player, p.team, due(p), fmt(p.average, 1), fmt(p.otherwise, 1), int(p.inns), p.best, "–" if p.share != p.share else f"{plain(p.share, 0)}%"] for _, p in x.iterrows()],
                  num=[2, 3, 4, 5, 6, 7], hi=[p in mine_s for p in x.team])
        on = set().union(*(SP.playing(career, s) for s in secs))
        t["dim"] = [p not in on for p in x.player]
        t["luck"] = [mark(dict(state=p.state, n=p.inns), f"More than luck: {p.player} does better in trouble than coming in then does for everybody.",
                          f"Could be luck: {counted(p.inns, 'innings')} in trouble can't tell this from chance. What to expect of them is in the first column.") for p in x.itertuples()]
        a = d.attrs
        low = "" if several else WK.words(career, secs[0], 3)[0]
        t["note"] = ("In trouble: coming in at no. 4 to 8 with the score in the lowest quarter of all the scores at that wicket "
                     + (f"in that competition. Everybody together averages {a['share']:.0f}% then of what they do at any other time. " if several else
                        f"here{f' ({low}, for one)' if low else ''}. Everybody together averages {a['usual']:.1f} coming in then and {a['otherwise']:.1f} at any other time. ")
                     + ("Players here hardly differ in it beyond luck: the ones to have in at 30 for 3 are the ones who score anyway." if a["real_spread"] < 1 else "Players here do differ in it a little, beyond luck.")
                     + " To expect: their own level, what coming in then does to everybody, and as much of their own gap as can be believed"
                     + (", against what everybody at no. 4 to 8 averages in the same competitions (100% is the usual). Otherwise: their average coming in at any other score, in the same mix of competitions." if several else ".")
                     + (" Greyed: no longer playing." if any(t["dim"]) else ""))
        out["trouble"] = t
        # (who to have in is somebody still playing; the best there has been is said after them)
        say_ = lambda p: f"{SG.with_team(p.player, p.team)}, " + (f"{p['index']:.0f}% of the usual to expect" if several else f"{p.expect:.1f} to expect")   # noqa: E731
        now, top = d[d.player.isin(on)], d.iloc[0]
        out["trouble_lines"] = SG.lines(f"Who scores when the side is in trouble in {where}, the best to have at the crease first.",
                                        say_(top) if len(now) and now.iloc[0].player == top.player else (say_(now.iloc[0]) + "; " if len(now) else "") + f"best of all, no longer playing: {say_(top)}",
                                        "Who to have in at 30 for 3.", best_label="Best to have in")
    if len(r):
        out["rescues"] = table(["Player", "Team", "Score", "Came in at", "Against", *(["Competition", "How rare"] if several else []), "Date", "Result"],
                               [[p.player, p.team, f"{int(p.runs)}{'' if p.out else '*'} ({int(p.balls)})", f"{int(p['at'])}/{int(p.down)}", p.against, *([p.section, TG.one_in(p.share)] if several else []), _day(p.date), p.result]
                                for _, p in r.iterrows()], num=[2, 3], links=list(r.match_id), hi=[x in mine_s for x in r.team])
        out["rescues"]["links"] = [str(x) for x in r.match_id]
        if several:
            out["rescues"]["note"] = RARE
    return out

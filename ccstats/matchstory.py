"""A match and a series told in a line, from the scorecards.

* figures / pom_headline: what the player of the match did, and a headline about it ("D Jurel's unbeaten 97 takes
  India home with 7 overs to spare");
* series_story: how a series went for your team ("India win the decider to take the series 3–2"), with a summary and
  the player of the series.

The new site's match summary and series pages show these; the match report under a headline is winprob.match_report."""

from __future__ import annotations

import pandas as pd

from .stats import poss, series_winners

BALLS = {"T20": 120, "T20I": 120, "ODI": 300, "List A": 300, "The Hundred": 100}   # a full innings, by format
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}


def overs_text(balls: int) -> str:
    """Balls as overs: 51 -> '8.3'."""
    return f"{balls // 6}" + (f".{balls % 6}" if balls % 6 else "")


def by_match(career) -> dict:
    """Each match's batting, bowling and innings rows, and the matches by id, kept with the career until its tables
    change: finding one match in a whole big career's tables took 20 to 40 ms every time (seconds for a team's
    list of results)."""
    stamp = tuple((id(t), len(t)) for t in (career.matches, career.batting, career.bowling, career.innings))
    kept = getattr(career, "_by_match", None)
    if kept is None or kept[0] != stamp:
        kept = (stamp, dict(bat=dict(tuple(career.batting.groupby("match_id", sort=False))),
                            bowl=dict(tuple(career.bowling.groupby("match_id", sort=False))),
                            inn=dict(tuple(career.innings.groupby("match_id", sort=False))),
                            meta=career.matches.set_index("match_id"),
                            none=(career.batting.iloc[0:0], career.bowling.iloc[0:0], career.innings.iloc[0:0])))
        try:
            career._by_match = kept
        except AttributeError:
            pass
    return kept[1]


def _rows(career, match_id: str):
    """(batting, bowling, innings) rows of one match."""
    k = by_match(career)
    nb, nw, ni = k["none"]
    return k["bat"].get(match_id, nb), k["bowl"].get(match_id, nw), k["inn"].get(match_id, ni)


def _lines(career) -> dict:
    """Each match's batting and bowling lines as plain tuples, in table order (kept with the career like by_match):
    looking up one player in one match this way takes microseconds, not the milliseconds a table filter costs."""
    stamp = tuple((id(t), len(t)) for t in (career.batting, career.bowling, career.innings, career.matches))
    kept = getattr(career, "_match_lines", None)
    if kept is None or kept[0] != stamp:
        bat: dict = {}
        b = career.batting
        # (each column as a plain list first: going through a table column one value at a time was most of the time)
        for row in zip(*(b[c].tolist() for c in ("match_id", "player", "team", "innings_no", "did_bat", "runs", "balls",
                                                   "fours", "sixes", "out"))):
            bat.setdefault(row[0], []).append(row[1:])
        bowl: dict = {}
        w = career.bowling
        for row in zip(*(w[c].tolist() for c in ("match_id", "player", "team", "balls", "wickets", "runs"))):
            bowl.setdefault(row[0], []).append(row[1:])
        inn: dict = {}
        i = career.innings
        for row in zip(*(i[c].tolist() for c in ("match_id", "innings_no", "team", "runs", "wickets", "balls"))):
            inn.setdefault(row[0], []).append(row[1:])
        meta = {r.match_id: r for r in career.matches.itertuples(index=False)}
        kept = (stamp, dict(bat=bat, bowl=bowl, inn=inn, meta=meta))
        try:
            career._match_lines = kept
        except AttributeError:
            pass
    return kept[1]


def team_of(career, match_id: str, player: str) -> str:
    """The team a player played for in a match ('' if the scorecards don't have them)."""
    k = _lines(career)
    for rows in (k["bat"].get(match_id, ()), k["bowl"].get(match_id, ())):
        for r in rows:
            if r[0] == player:
                return str(r[1])
    return ""


def figures(career, match_id: str, player: str) -> dict:
    """What a player did in a match: {'bat': {...} or None, 'bowl': {...} or None}. A Test's two innings are kept
    apart in the text ('56 & 143'), never added up."""
    k = _lines(career)
    # (player, team, innings_no, did_bat, runs, balls, fours, sixes, out), innings in order
    b = sorted((r for r in k["bat"].get(match_id, ()) if r[0] == player and r[3]), key=lambda r: r[2])
    w = [r for r in k["bowl"].get(match_id, ()) if r[0] == player]          # (player, team, balls, wickets, runs)
    bat = None
    if b:
        bat = dict(runs=int(sum(r[4] for r in b)), balls=int(sum(r[5] for r in b)), fours=int(sum(r[6] for r in b)),
                   sixes=int(sum(r[7] for r in b)), innings=len(b), notout=bool(len(b) == 1 and not b[0][8]),
                   text=" & ".join(f"{int(r[4])}{'' if r[8] else '*'}" for r in b))
    bowl = None
    if w and int(sum(r[2] for r in w)) > 0:
        wk, rn = int(sum(r[3] for r in w)), int(sum(r[4] for r in w))
        bowl = dict(wickets=wk, runs=rn, balls=int(sum(r[2] for r in w)), text=f"{wk}/{rn}")
    return dict(bat=bat, bowl=bowl)


def _a(phrase: str) -> str:
    """'a 34-run' or 'an 80-run' (an 8, 11 or 18 is said with a vowel); 'an innings' stays as it is."""
    if phrase.startswith("an "):
        return phrase
    if phrase == "innings":
        return "an innings"
    lead = phrase.split("-")[0]
    return ("an " if lead.startswith("8") or lead in ("11", "18") else "a ") + phrase


def _margin(r) -> tuple[str, str]:
    """('6-wicket', '6 wickets') or ('18-run', '18 runs') or ('innings', 'an innings')."""
    if pd.notna(r.margin_wickets):
        n = int(r.margin_wickets)
        return f"{n}-wicket", f"{n} wicket{'s' if n != 1 else ''}"
    if pd.notna(r.margin_runs):
        if r.innings_win:      # "England's innings win", "to an innings win" (never "England's an innings win")
            return "innings", "an innings"
        n = int(r.margin_runs)
        return f"{n}-run", f"{n} run{'s' if n != 1 else ''}"
    return "", ""


def _how(k: dict, match_id: str, bat: dict | None, bowl: dict | None) -> tuple[bool, bool, bool]:
    """(more by the bat than the ball, both, batted twice): what a player's match is told by."""
    inn = k["inn"].get(match_id, ())                                      # (innings_no, team, runs, wickets, balls)
    per_wicket = sum(x[2] for x in inn) / max(sum(x[3] for x in inn), 1)  # a wicket is worth this many runs here
    by_bat = (bat["runs"] if bat else 0) >= (bowl["wickets"] * per_wicket if bowl else 0)
    return by_bat, bool(bat and bowl and bat["runs"] >= 30 and bowl["wickets"] >= 2), bool(bat and bat["innings"] > 1)


def pom_did(career, match_id: str) -> str:
    """What the player of the match did (`did`); '' when there's no player of the match, or the scorecards can't place them."""
    p = _lines(career)["meta"][match_id].player_of_match
    return did(career, match_id, p) if p else ""


def did(career, match_id: str, player: str, job: str = "") -> str:
    """What a player did in a match, as short as it goes: "90 and 161", "72*", "4 for 28", or "64 and 3 for 41" ("23 & 95*, 8 for 129") when it was
    both. `job` ("bat", "bowl"): what they're in the side for, said first and alone unless the other half was really something."""
    k = _lines(career)
    f = figures(career, match_id, player)
    bat, bowl = f["bat"], f["bowl"]
    if bat is None and bowl is None:
        return ""
    by_bat, both, twice = _how(k, match_id, bat, bowl)
    runs, wkts = (bat["text"].replace(" & ", " and ") if bat else ""), (f"{bowl['wickets']} for {bowl['runs']}" if bowl else "")
    if job in ("bat", "bowl"):                  # (a bowler's fifty, or a batter's three wickets: whatfor.py's marks)
        from .stats import KIND
        from .whatfor import BIG, HAUL
        kind = KIND.get(k["meta"][match_id].format, "one")
        both = bool(bat and bowl) and (bowl["wickets"] >= HAUL[kind] if job == "bat" else bat["runs"] >= BIG[kind])
        if not both:
            return (runs or wkts) if job == "bat" else (wkts or runs)
    if both:                                    # "75 and 6 for 29"; after two innings "23 & 95*, 8 for 129"
        return f"{bat['text']}, {wkts}" if twice else f"{runs} and {wkts}"
    return runs if by_bat and bat else wkts or runs


SMALL = 20         # a score under this is no part of a headline when the batter's other innings was more


def pom_headline(career, match_id: str) -> str:
    """A headline about the player of the match: what they did and what it meant. '' when there's no player of the
    match."""
    k = _lines(career)
    r = k["meta"][match_id]
    p = r.player_of_match
    if not p:
        return ""
    t = team_of(career, match_id, p)
    f = figures(career, match_id, p)
    bat, bowl = f["bat"], f["bowl"]
    if not t or (bat is None and bowl is None):            # the scorecards can't place them: say just that much
        return f"{p} is player of the match" + (f" as {r.winner} win" if r.winner else "")
    inn = sorted(k["inn"].get(match_id, ()), key=lambda x: x[0])      # (innings_no, team, runs, wickets, balls)
    by_bat, allround, twice = _how(k, match_id, bat, bowl)
    if allround and twice:
        who = f"{p} does it all: {bat['text'].replace(' & ', ' and ')} with the bat, {bowl['wickets']} for {bowl['runs']} with the ball,"
    elif allround:
        who = f"{p} does it all: {bat['text']} and {bowl['wickets']} for {bowl['runs']}"
    elif by_bat and twice:                                 # batted twice (a Test): both innings, never their sum
        # (a small score didn't win it: "J Smith's 129 sets up", never "129 and 5 set up", 25 December)
        told = [x for x in bat["text"].split(" & ") if int(x.rstrip("*")) >= SMALL] or bat["text"].split(" & ")
        twice = len(told) > 1
        who = f"{poss(p)} {' and '.join(told)}"
    elif by_bat:
        who = f"{poss(p)} {'unbeaten ' if bat['notout'] else ''}{bat['runs']}"
    else:
        who = f"{poss(p)} {bowl['wickets']} for {bowl['runs']}"
    adj, words = _margin(r)
    take, set_up = ("take", "set up") if by_bat and twice and not allround else ("takes", "sets up")   # 91 and 60 take
    if r.winner == t and pd.notna(r.margin_wickets):        # won chasing
        quota = BALLS.get(r.format)
        chase = [x for x in inn if x[1] == t]
        spare = quota - int(chase[-1][4]) if quota and chase else 0
        o, b = divmod(spare, 6)
        if not quota or r.rain or spare <= 0:               # a rain-cut chase or one won off the last ball
            tail = f"by {words}"
        elif r.format == "The Hundred" or (b and spare < 60):   # the Hundred counts balls, not overs
            tail = f"with {spare} ball{'s' if spare != 1 else ''} to spare"
        elif b:                                             # 12.1 overs left: never round it down to 12
            tail = f"with more than {o} overs to spare"
        else:
            tail = f"with {o} over{'s' if o != 1 else ''} to spare"
        what = (f"as {t} get home {tail}" if allround else f"{take} {t} home {tail}" if by_bat
                else f"{set_up} {poss(t)} {adj} win")
    elif r.winner == t:                                     # won batting first, or by an innings
        what = (f"as {t} win by {words}" if allround else f"{set_up} {poss(t)} {adj} win" if by_bat and adj
                else f"bowls {t} to {_a(adj)} win" if adj else f"wins it for {t}")
    elif r.winner:
        what = f"but {r.winner} win" if allround else f"not enough for {t}"
    else:
        what = {"draw": "in a drawn match", "tie": "in a tied match", "no result": "in a match with no result"}.get(
            r.result_type, "")
        if r.result_type == "tie" and r.tiebreak_winner:
            what += f", won by {r.tiebreak_winner} in the super over"
    return f"{who} {what}".strip()


def _names(totals: pd.Series) -> str:
    """Who is on top ('K Rabada and W Mulder' when two share it, '4 players' past three)."""
    top = sorted(totals[totals == totals.max()].index)
    return (top[0] if len(top) == 1 else " and ".join([", ".join(top[:-1]), top[-1]]) if len(top) <= 3
            else f"{len(top)} players")


def series_story(career, ids, team: str) -> dict:
    """How a series went for your team: a headline, a short summary, the run of results, the player of the series.
    ids are the series' matches; a series still going says who leads it."""
    from .players import player_of_series
    m = career.matches[career.matches.match_id.isin(ids)].sort_values(["date", "match_id"])
    if m.empty or not ((m.home == team) | (m.away == team)).all():
        raise ValueError(f"{team} didn't play every match given")
    others = (set(m.home) | set(m.away)) - {team}
    if len(others) != 1 or m.series_id.nunique() != 1:
        raise ValueError("give the matches of one series between two teams")
    opp = others.pop()
    # (a super-over win counts; a match nobody won is a draw, a tie or no result, and is said so)
    seq = ["W" if w == team else "L" if w == opp else {"draw": "D", "tie": "T"}.get(r, "NR")
           for w, r in zip(series_winners(m), m.result_type)]
    nw, nl = seq.count("W"), seq.count("L")
    length = m.series_length.dropna()
    complete = not len(length) or len(m) >= int(length.max())
    level_before = seq[:-1].count("W") == seq[:-1].count("L")
    decider = complete and len(seq) > 1 and level_before and seq[-1] in ("W", "L")
    groups: list[list] = []
    for o in seq:
        if groups and groups[-1][0] == o:
            groups[-1][1] += 1
        else:
            groups.append([o, 1])
    parts = []
    for i, (o, n) in enumerate(groups):
        verb = {"W": "won", "L": "lost", "D": "drew", "T": "tied"}.get(o, "had no result in")
        count = f" {WORDS.get(n, n)}" if n > 1 else ""
        if i == len(groups) - 1 and n == 1 and decider and i:
            parts.append(f"{verb} the decider")
        elif len(groups) == 1 and complete and n > 1:      # the same every time: 'lost all three'
            parts.append(f"{verb} {'both' if n == 2 else 'all ' + WORDS.get(n, str(n))}")
        elif i == 0:
            parts.append(f"{verb} the first{count}")
        elif i == len(groups) - 1:
            parts.append(f"{verb} the last{count}" if complete else f"{verb} the latest{count}")
        else:
            parts.append(f"{verb} the next{count}")
    flow = (", ".join(parts[:-1]) + " and " + parts[-1]) if len(parts) > 1 else parts[0]
    if not complete:
        head = (f"{team} lead {opp} {nw}–{nl}" if nw > nl else f"{opp} lead {team} {nl}–{nw}" if nl > nw
                else f"{team} and {opp} level at {nw}–{nl}")
    elif nw > nl:
        head = (f"{team} win the decider to take the series {nw}–{nl}" if decider
                else f"{team} sweep {opp} {nw}–0" if nw == len(seq) > 1 else f"{team} beat {opp} {nw}–{nl}")
    elif nl > nw:
        head = f"{opp} take the series {nl}–{nw}"
    else:
        head = f"{team} and {opp} share the series {nw}–{nl}"
    deck = [f"{team} {flow}."]
    last = m.iloc[-1]
    if last.player_of_match and decider:
        f = figures(career, last.match_id, last.player_of_match)
        did = (f["bat"]["text"] if f["bat"] and (not f["bowl"] or f["bat"]["runs"] >= 20)
               else f["bowl"]["text"] if f["bowl"] else "")
        if did:
            deck.append(f"{poss(last.player_of_match)} {did} won the decider.")
    bat = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat].groupby("player").runs.sum()
    wk = career.bowling[career.bowling.match_id.isin(ids)].groupby("player").wickets.sum()
    most = [f"{_names(t)} {verb} ({int(t.max())})" for t, verb in ((bat, "made the most runs"), (wk, "took the most wickets"))
            if len(t) and t.max() > 0]
    if most:
        deck.append(", ".join(most) + ".")
    ps = player_of_series(career, list(m.match_id))
    best = ps.iloc[0] if len(ps) else None
    return dict(headline=head, deck=" ".join(deck), flow=flow, won=nw, lost=nl, opponent=opp, complete=complete,
                results=seq, player_of_series=None if best is None else dict(
                    player=str(best.player), team=str(best.team), runs=int(best.runs), wickets=int(best.wickets),
                    matches=int(best.matches)))

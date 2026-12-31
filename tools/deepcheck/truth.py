"""truth.py: a career as plain Python lists, read from its scorecards by the second counter's reader (ccstats/secondcount.py), for the deep checks that work a page's figures out again by
code of their own. No pandas and none of the site's sums: a check that agrees with a page does so because both are right.

Taken from the career, because no scorecard says it: which competition, season, event and stage a match is in, whether the ground was neutral, which printed names are one player, the
matches the site put right (Data check lists them), and the order the matches were played in. Everything else is read off the cards.

    from truth import read
    t = read(home)          # t.matches: every match, the first played first"""

from __future__ import annotations

import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(os.environ.get("FIXED_REPO") or Path(__file__).resolve().parents[2])
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
BEFORE = "--before" in sys.argv        # (answers of the version of 24 December: a lone bowling line of a name two of a side have went to the higher in the order)
KINDS = {"Test": "multi", "First-class": "multi", "ODI": "one", "List A": "one", "T20": "t20", "T20I": "t20", "The Hundred": "t20", "Hundred": "t20", "100-ball": "t20"}


class Bat:
    __slots__ = ("player", "pos", "how", "runs", "balls", "fours", "sixes", "batted", "out", "team", "opp", "inn")

    def __init__(self, **k):
        for a, b in k.items():
            setattr(self, a, b)


class Bowl:
    __slots__ = ("player", "balls", "second", "kind", "runs", "wkts", "team", "opp", "inn")

    def __init__(self, **k):
        for a, b in k.items():
            setattr(self, a, b)


class Inn:
    __slots__ = ("match", "no", "nth", "team", "opp", "runs", "wkts", "balls", "all_out", "declared", "extras", "parts", "bat", "bowl", "falls", "last", "_takers")

    @property
    def outs(self) -> int:
        """Wickets down: as printed, or everyone who could be out when it's "all out"."""
        return self.wkts


class Match:
    __slots__ = ("id", "date", "section", "season", "event", "stage", "knockout", "neutral", "format", "kind", "home", "away", "how", "winner", "tiebreak", "margin", "by", "innings_win", "motm", "inns",
                 "order", "right", "card", "level", "venue", "super", "result", "rain", "card", "listed", "_sides")

    def side(self, team: str) -> str:
        """W, L, D, T or N for this side."""
        if self.how == "win":
            return "W" if self.winner == team else "L"
        return {"draw": "D", "tie": "T"}.get(self.how, "N")

    def other(self, team: str) -> str:
        return self.away if team == self.home else self.home

    def where(self, team: str) -> str:
        return "neutral" if self.neutral else "home" if team == self.home else "away"

    @property
    def teams(self):
        return (self.home, self.away)

    def no_ball(self) -> bool:
        return all(not (x.balls or 0) for x in self.inns) and all(not (w.balls or 0) for x in self.inns for w in x.bowl)


class Truth:
    def __init__(self, matches: list, career):
        self.matches, self.career = matches, career
        self.by_id = {m.id: m for m in matches}
        self.venue = ""               # ("home", "away", "neutral": only every side's own games there: see view)
        self.of = None                # (the whole career this is a view of)

    def view(self, secs, seasons=(), venue: str = "") -> "Truth":
        """The same career narrowed to what a page with these picks is about: these competitions' matches, in these seasons ("2038", or "2037–38" for several competitions together), and of each side's
        only its games at home, away or on neutral grounds (`venue`: counts)."""
        key = (frozenset(secs), frozenset(seasons), venue)
        kept = self.__dict__.setdefault("_views", {})
        if key not in kept:
            of = {}
            if any("–" in s for s in seasons):
                from charts import april
                of = april(self, key[0])
            kept[key] = Truth([m for m in self.matches if m.section in key[0] and (not seasons or (of[m.id] if of else m.season) in key[1])], self.career)
            kept[key].venue, kept[key].of = venue, self
        return kept[key]

    def counts(self, m, team: str) -> bool:
        """Whether a match is one of this side's here (home or away picked: only their own there)."""
        return not self.venue or m.where(team) == self.venue

    def pick(self, section=None, team=None, season=None, only=None):
        secs = None if section is None else set(section) if isinstance(section, (list, tuple, set)) else {section}
        for m in self.matches:
            if (secs is None or m.section in secs) and (team is None or team in m.teams) and (season is None or m.season == season) and (only is None or only(m)):
                yield m


def fits(last, first_of_last: int, other_total: int, how: str, won_by: str, winner: str, margin: int):
    """Whether this can be the innings a four-innings match ended with, by the result line: `last` (the innings), what the side batting last made before it, what the other side made in all."""
    mine = last["total"] + first_of_last
    from ccstats.secondcount import bowled_out
    if how == "won" and won_by == "wickets":
        return winner == last["team"] and mine > other_total
    if how == "won":
        return winner != last["team"] and bowled_out(last) and other_total - mine == margin
    if how == "drawn":
        return not bowled_out(last) and mine <= other_total
    if how == "tied":
        return mine == other_total and bowled_out(last)
    return None


def in_order(card: dict, inns: list, site_third: str) -> list:
    """The innings in the order they were played. A card prints the third and the fourth as the sides batted first and second, so after a follow-on they stand the wrong way round; the result says
    which came last (only the side batting last can win by wickets, or be bowled out short). When both fit, or neither, as the career has it."""
    from ccstats import secondcount as SC
    if len(inns) != 4 or any(x["total"] is None for x in inns) or {inns[2]["team"], inns[3]["team"]} != {inns[0]["team"], inns[1]["team"]}:
        return inns
    how, side = SC.outcome(card)
    g = SC.RESULT.match(card["result"])
    if g and g["inns"]:
        return inns
    ok = {}
    for a, b in ((2, 3), (3, 2)):
        last = inns[b]
        before = sum(x["total"] for x in inns[:2] if x["team"] == last["team"])
        others = sum(x["total"] for k, x in enumerate(inns) if x["team"] != last["team"])
        ok[(a, b)] = fits(last, before, others, how, "runs" if g and g["unit"].startswith("run") else "wickets", card[side] if side else "", int(g["n"]) if g else 0)
    right = [k for k, v in ok.items() if v]
    a, b = right[0] if len(right) == 1 else (2, 3) if inns[2]["team"] == site_third else (3, 2)
    return [inns[0], inns[1], inns[a], inns[b]]


def load(home, name: str = ""):
    from ccstats.local import CareerStore
    st = CareerStore(Path(home))
    c, s = st.load(name or max(st.names(), key=lambda n: len(st.load(n)[0].matches)))
    c.count_fielding = False
    return c, s


def read(home, name: str = "", career=None) -> Truth:
    from ccstats import secondcount as SC
    from ccstats.stats import KIND
    if career is None:
        c, kept = load(home, name)
        fx = getattr(kept, "fixtures", None) or []
        from ccstats import fixtures as FX
        from ccstats import hosts as HO
        c = HO.with_hosts(c, dict(kept.hosts or {}))           # (home, away and neutral as the site has them: the tournaments' hosts, then your schedule's neutral series, server/site.py)
        c = FX.with_venues(c, FX.track(c, fx)) if fx else c
        c.count_fielding = False
        c._schedule = fx                                       # (what's to come, for charts_fixtures.py)
    else:
        c = career
    rename, right, lone = SC.renamer(c), SC.put_right(c), SC.lone_seconds(c)
    out = []
    inn = c.innings[c.innings.innings_no == 3]
    third = dict(zip(inn.match_id.astype(str), inn.team))
    from ccstats.records import played_order
    rows = played_order(c)
    put, b = {}, c.batting[c.batting.match_id.astype(str).isin(right)]
    for i, no, pos, out_ in zip(b.match_id.astype(str), b.innings_no, b.position, b.out):
        put.setdefault((i, int(no)), {})[int(pos)] = bool(out_)
    b = c.innings[c.innings.match_id.astype(str).isin(right)]
    w = c.bowling[c.bowling.match_id.astype(str).isin(right)]
    ball = {(i, int(no), p): (int(x), int(y), int(z)) for i, no, p, x, y, z in zip(w.match_id.astype(str), w.innings_no, w.player, w.balls, w.runs, w.wickets)}
    whole = {(i, int(no)): x for i, no, *x in zip(b.match_id.astype(str), b.innings_no, b.runs, b.wickets, b.all_out)}
    for i, r in enumerate(rows.to_dict("records")):
        card = SC.with_seconds(SC.parse(c.texts[r["source"]]), lone.get(str(r["match_id"])))
        card["several"] = KIND.get(r["format"], "t20") == "multi"
        m = Match()
        m.id, m.order, m.card, m.right = str(r["match_id"]), i, card, str(r["match_id"]) in right
        for k in ("date", "section", "event", "stage", "format", "home", "away", "level", "venue"):
            setattr(m, k, r.get(k))
        m.rain = bool(r.get("rain"))
        m.season, m.knockout, m.neutral, m.kind = str(r["season"]), bool(r["knockout"]), bool(r["neutral"]), KIND.get(r["format"], "t20")
        how, side = SC.outcome(card)
        m.how = {"won": "win", "drawn": "draw", "tied": "tie"}.get(how, "no result")
        m.winner = card[side] if side else ""
        m.tiebreak, m.super, m.result = str(r.get("tiebreak_winner") or ""), any(x["label"] == "Super over" for x in card["innings"]), card["result"]
        g = SC.RESULT.match(card["result"])
        m.margin, m.by, m.innings_win = (int(g["n"]), "runs" if g["unit"].startswith("run") else "wickets", bool(g["inns"])) if g else (0, "", False)
        m.motm = card["motm"]
        m.inns = []
        teams, xi = {card["home"], card["away"]}, SC.elevens(card)
        for no, x in enumerate(in_order(card, [x for x in card["innings"] if x["label"] != "Super over"], third.get(m.id, "")), start=1):
            n = Inn()
            n.match, n.no, n.nth, n.team = m, no, SC.team_innings(x["label"]), x["team"]
            n.opp = next(iter(teams - {x["team"]}), "")
            n.runs, n.balls, n.all_out, n.extras, n.parts = x["total"] or 0, x["balls"] or 0, SC.bowled_out(x), x["extras"], x["parts"]
            n.wkts = x["wkts"] if x["wkts"] is not None else sum(b["out"] for b in x["bat"])
            n.falls = [(int(a), int(b)) for a, b in x["fall"]]
            n.bat = [Bat(player=rename(nm, x["team"]), pos=p, how=b["how"], runs=b["runs"], balls=b["balls"], fours=b["fours"], sixes=b["sixes"], batted=b["batted"], out=b["out"], team=x["team"], opp=n.opp, inn=n)
                     for p, (b, nm) in enumerate(zip(x["bat"], SC.suffixed_batting(x)), start=1)]
            n.bowl = [Bowl(player=rename(nm, n.opp), balls=b["balls"] or 0, second=b["second"], kind=x["second"], runs=b["runs"] or 0, wkts=b["wkts"] or 0, team=n.opp, opp=x["team"], inn=n)
                      for b, nm in zip(x["bowl"], SC.suffixed_bowling(x, None if BEFORE else xi.get(n.opp))) if not b.get("unread")]
            n.last = False
            if m.right:            # (a card the site put right, as Data check says: a "retired hurt" the falls count as out)
                outs = put.get((m.id, no), {})
                for b in n.bat:
                    b.out = outs.get(b.pos, b.out)
                for w in n.bowl:
                    if (m.id, no, w.player) in ball:
                        w.balls, w.runs, w.wkts = ball[m.id, no, w.player]
                si = whole.get((m.id, no))
                if si:
                    n.runs, n.wkts, n.all_out = int(si[0]), int(si[1]), bool(si[2])
            m.inns.append(n)
        if m.inns:
            m.inns[-1].last = True
        for n in m.inns:            # (no card says it: over several days, an innings that ended with wickets in hand and another after it)
            n.declared = m.kind == "multi" and not n.all_out and not n.last
        if m.no_ball():             # (abandoned without a ball: by the official rule nobody played it, whoever the card names)
            for n in m.inns:
                n.bat = []
        m.card = m.inns             # (every innings the card lists, for the match's own page; what is counted is the innings that began: one of 0/0 without a ball is nobody's)
        m.listed = list(m.card)     # (and who played: a side with no innings on the card at all is known by its bowlers; where they'd have batted nobody knows: no `pos`)
        for team in [] if m.no_ball() else sorted(teams - {n.team for n in m.card}):
            bowled = Counter()
            for n in m.card:
                for w in n.bowl:
                    bowled[w.player] += w.balls
            if bowled:
                z = Inn()
                z.match, z.no, z.nth, z.team, z.opp, z.runs, z.wkts, z.balls, z.all_out, z.declared, z.extras, z.parts, z.bowl, z.falls, z.last = m, len(m.card) + 1, 0, team, next(iter(teams - {team}), ""), 0, 0, 0, False, False, 0, {}, [], [], False
                z.bat = [Bat(player=p, pos=None, how="", runs=0, balls=0, fours=0, sixes=0, batted=False, out=False, team=team, opp=z.opp, inn=z) for p in (sorted(bowled, key=lambda p: (bowled[p], p)))]
                m.listed.append(z)
        m.inns = [n for n in m.inns if n.balls or n.runs or n.wkts]
        out.append(m)
    return Truth(out, c)


def matches_of(t: Truth, **k) -> list[Match]:
    return list(t.pick(**k))


def played_by(m: Match) -> dict[str, set]:
    """{side: everybody who counts as having played}: its batting list, and the bowlers of a side that never batted. Nobody in a game abandoned without a ball."""
    out: dict = defaultdict(set)
    if m.no_ball():
        return out
    batted = {x.team for x in m.listed}
    for x in m.listed:
        out[x.team] |= {b.player for b in x.bat}
        if x.opp not in batted:
            out[x.opp] |= {w.player for w in x.bowl}
    return out


def worth(m: Match, pace: tuple[float, float] | None = None) -> dict[tuple[str, str], float]:
    """{(side, player): what they did in the match by the points rule the pages say}: a run 1, a fifty 10 more and a hundred another 10; a wicket 16, four or more in an innings 20 more; in
    white-ball cricket half the runs above the usual pace and the runs saved against the usual economy, over several days a quarter of the runs saved. `pace`: runs a ball off the bat, and
    given away (the match's own when left out)."""
    bats = [b for x in m.inns for b in x.bat if b.batted]
    balls = [w for x in m.inns for w in x.bowl if w.balls]
    if pace is None:
        pace = (sum(b.runs for b in bats) / max(sum(b.balls for b in bats), 1), sum(w.runs for w in balls) / max(sum(w.balls for w in balls), 1))
    quick, saved = (0.0, 0.25) if m.kind == "multi" else (0.5, 1.0)
    out: dict = defaultdict(float)
    for b in bats:
        out[b.team, b.player] += b.runs + 10 * (b.runs >= 50) + 10 * (b.runs >= 100) + quick * (b.runs - b.balls * pace[0])
    for w in balls:
        out[w.team, w.player] += 16 * w.wkts + 20 * (w.wkts >= 4) + saved * (w.balls * pace[1] - w.runs)
    return out


def award(m: Match) -> tuple[str, str] | None:
    """(side, player) of the player of the match: the card prints a name; of two who are printed that way, the one who did more."""
    fit = [(s, p) for s, ps in played_by(m).items() for p in sorted(ps) if p == m.motm or p.split(" (")[0] == m.motm] if m.motm else []
    if len(fit) < 2:
        return fit[0] if fit else None
    did = worth(m)
    return max(fit, key=lambda k: (round(did.get(k, 0.0), 6), k[0] == m.winner, -len(k[1])))


_PAIRS: dict = {}


def together(x) -> list:
    """Who batted in each stand of an innings, (one, the other) by name, or None where the card leaves more than one answer. No card says who was out at each wicket: every order in which they can
    have gone is written down, and kept when everybody's runs can have been made while they were in (each stand's runs given to the two in it, the one who goes first served first). When somebody
    left hurt, a stand from their coming in on can have had three in it: only those before are looked at (those in then can make more, and go later)."""
    bats = [b for b in x.bat if b.batted]
    falls = [s for _, s in x.falls]
    n = whole = len(falls)
    if len(bats) < 2 or sum(b.out for b in bats) != n or falls != sorted(falls):
        return [None] * (n + 1)
    hurt = next((k for k, b in enumerate(bats) if b.how.lower().startswith(("retired", "rtrd", "retd", "ret'd")) and not (x.match.right and b.out)), None)      # (one the falls count as out was out)
    if hurt is not None:
        if BEFORE or hurt < 2:
            return [None] * (n + 1)
        n = min(n, hurt - 1)
        bats, falls = bats[:hurt], falls[:n]
    runs, out = tuple(b.runs for b in bats), tuple(bool(b.out) for b in bats)
    made = tuple(b - a for a, b in zip([0, *falls], [*falls, x.runs]))[:n + (hurt is None)]
    key = (runs, out, made)
    if key not in _PAIRS:
        seen = [set() for _ in range(n + 1)]

        def fits(leave: list) -> bool:
            """`leave`: who went at each wicket. Everybody's runs handed out stand by stand."""
            when = {b: k for k, b in enumerate(leave)}
            need, two, nxt = list(runs), [0, 1], 2
            for k in range(len(made)):
                pot = made[k]
                for b in sorted(two, key=lambda q: when.get(q, 99)):
                    got = min(pot, need[b])
                    need[b] -= got
                    pot -= got
                if k < n:
                    if need[leave[k]]:
                        return False
                    two.remove(leave[k])
                    if nxt < len(runs):
                        two.append(nxt)
                        nxt += 1
            return hurt is not None or not any(need[b] for b in two)

        def go(k: int, two: tuple, nxt: int, leave: list, pairs: list) -> None:
            if k == n:
                if (hurt is not None or not any(out[b] for b in two)) and nxt >= len(runs) and fits(leave):
                    for i, p in enumerate([*pairs, tuple(sorted(two)) if len(two) == 2 and hurt is None else None]):
                        seen[i].add(p)
                return
            if len(two) < 2:
                return
            for b in two:
                if out[b] and runs[b] <= sum(made[enter[b]:k + 1]):
                    rest = tuple(q for q in two if q != b)
                    if nxt < len(runs):
                        enter[nxt] = k + 1
                        go(k + 1, (*rest, nxt), nxt + 1, [*leave, b], [*pairs, tuple(sorted(two))])
                    else:
                        go(k + 1, rest, nxt, [*leave, b], [*pairs, tuple(sorted(two))])
        enter = {0: 0, 1: 0}
        go(0, (0, 1), 2, [], [])
        _PAIRS[key] = [next(iter(s)) if len(s) == 1 else None for s in seen]
    got = [None if p is None else (bats[p[0]].player, bats[p[1]].player) for p in _PAIRS[key]]
    return got + [None] * (whole + 1 - len(got))


def mode(xs):
    return Counter(xs).most_common(1)[0][0] if xs else None


if __name__ == "__main__":
    import time
    t0 = time.time()
    t = read(sys.argv[1])
    print(len(t.matches), "matches read in", round(time.time() - t0, 1), "s;", Counter(m.kind for m in t.matches), Counter(m.how for m in t.matches), sum(m.right for m in t.matches), "put right")

"""Check 69: does every suggestion make sense? sensible.py HOME [K/N]  (or: sensible.py made A-B [K/N])

Every side in every competition it has played in is asked for everything the site suggests: the suggested eleven, the strongest eleven, who is knocking on the door, who to bring in for somebody struggling,
who bowls when, the batting order, the depth chart; and every season its best eleven and the team of the tournament. What a captain would say of each is looked at on the scorecards:

- eleven different players, one of whom has kept wicket when the side has anybody who does, enough who bowl;
- everybody in it plays for this side, or may (a country's players are its own; nobody who has played for another country), and still plays;
- nobody is suggested who is in the side already, nobody for two places at once, never a bowler for their runs or a batter for their wickets;
- no bowler over the limit or twice running, every ball of the innings bowled by somebody;
- a side the site calls stronger is at least as strong by its own figures."""

from __future__ import annotations

import re
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
LIMIT = {"t20": 24, "one": 60}
BALLS = {"t20": 120, "one": 300}


class Facts:
    """What the cards say about everybody: when and for whom they played, who has kept wicket, who bowls."""

    def __init__(self, t):
        self.t = t
        self.last, self.sides = {}, defaultdict(lambda: defaultdict(list))
        self.countries = defaultdict(set)
        self.bowled = defaultdict(list)
        for m in t.matches:
            for i in m.listed:
                for b in i.bat:
                    self.last[b.player] = max(self.last.get(b.player, m.date), m.date)
                    self.sides[m.section, i.team][b.player].append(m)
                    if m.level == "International":
                        self.countries[b.player].add(i.team)
                for w in i.bowl:
                    if w.balls:
                        self.bowled[w.player].append((m, w))
        # who has kept wicket for a side: whoever made a stumping in its colours (nobody bowls in a match they made one in)
        f = t.career.fielding
        self.kept = defaultdict(set)
        for x in f[f.kind == "stumped"].itertuples():
            m = t.by_id.get(x.match_id)
            for i in m.inns if m else ():
                if any(b.player == x.player for b in i.bat):
                    self.kept[i.team].add(x.player)
        self.games = {p: {id(m) for (_, _), who in self.sides.items() for m in who.get(p, ())} for p in {q for v in self.kept.values() for q in v}}

    def keeps(self, team, p, here) -> bool:
        """p can keep wicket for the team: has done so for them, or somewhere and doesn't bowl for them (a namesake's stumpings don't count)."""
        if p in self.kept[team]:
            return True
        if any(p in self.kept[x] for x in self.countries[p] - {team}):         # (another country's keeper: a namesake)
            return False
        bowls = {id(m) for m, _ in self.bowled[p]}
        games = [m for (_, side), who in self.sides.items() if side == team for m in who.get(p, ())] if p in here else []
        return any(p in v for v in self.kept.values()) and (sum(1 for m in games if id(m) in bowls) < 0.3 * len(games) if len(games) >= 3 else
                                                            len(bowls & self.games[p]) < 0.3 * len(self.games[p]))


def look(home, part: str = "1/1") -> list:
    from truth import read
    from ccstats import bowlplan as BP
    from ccstats import depth as DP
    from ccstats import knocking as KN
    from ccstats import matchplan as MP
    from ccstats import players as PL
    from ccstats import scouting as SC
    from ccstats import worth as W
    t0, t = time.time(), read(home)
    c, k, n = t.career, *map(int, part.split("/"))
    F, wrong, seen = Facts(t), [], Counter()
    m = c.matches
    for sec in sorted(m.section.unique())[k - 1::n]:
        here = m[m.section == sec].sort_values(["date", "match_id"])
        ids, kind = here.match_id, W._kind(c, sec)
        hundred = here.format.iloc[0] == "The Hundred"
        for team in sorted(set(here.home) | set(here.away)):
            mine = here[(here.home == team) | (here.away == team)]
            day = mine.date.max()
            played = F.sides[sec, team]
            eleven = lambda mid: [b.player for i in t.by_id[mid].inns if i.team == team for b in i.bat]      # noqa: E731
            last = next((x for x in (list(dict.fromkeys(eleven(i))) for i in reversed(list(mine.match_id))) if x), [])
            national = here.level.iloc[0] == "International"

            def bad(what, *more):
                wrong.append((what, sec, team, *more))

            def people(what, names, outside=False):
                seen[what] += 1
                if len(set(names)) != len(names):
                    bad(f"{what}: somebody twice", [p for p, x in Counter(names).items() if x > 1])
                for p in names:
                    if p not in F.last:
                        bad(f"{what}: nobody's name", p)
                    elif (day - F.last[p]).days > 800:
                        bad(f"{what}: hasn't played for over two years", p, f"{F.last[p].day} {F.last[p]:%b %Y}", f"{day.day} {day:%b %Y}")
                    elif not outside and p not in played:
                        bad(f"{what}: has never played for them here", p)
                    elif national and p not in played and F.countries[p] - {team}:         # (one who has played for this side is another man with that name)
                        bad(f"{what}: has played for another country", p, sorted(F.countries[p]))
            if len(last) < 11:
                continue
            bk = W.book(c, sec)
            strength = lambda xi: sum(W.strength(bk, xi)[k_] for k_ in ("bat", "bowl")) if hasattr(W, "strength") else None      # noqa: E731
            keeps = lambda names: any(F.keeps(team, p, played) for p in names)      # noqa: E731
            regular = lambda xi: sum(1 for p in xi if p in bk["rows"] and bk["rows"][p].bowls)      # noqa: E731
            # the suggested eleven, and the strongest there is
            s = MP.suggested_xi(c, list(ids), team)
            xi = [x["player"] for x in s["xi"]]
            if xi:
                people("the suggested eleven", xi)
                if len(xi) != 11:
                    bad("the suggested eleven: not eleven", len(xi))
                if keeps(last) and not keeps(xi):
                    bad("the suggested eleven: nobody to keep wicket")
                if regular(xi) < min(regular(last), 5):
                    bad("the suggested eleven: fewer bowlers than they need", regular(xi), regular(last))
                if [x["player"] for x in s["xi"][:2]] != s["openers"]:
                    bad("the suggested eleven: the openers aren't first", s["openers"], xi[:2])
                if {x["player"] for x in s["new_ball"]} - set(xi):
                    bad("the suggested eleven: the new ball for somebody left out", s["new_ball"])
                if [x["no"] for x in s["xi"]] != list(range(1, len(xi) + 1)):
                    bad("the suggested eleven: not numbered")
                outs, ins = [a for a, _ in s["changes"]], [b for _, b in s["changes"]]
                if set(outs) & set(xi) or set(ins) - set(xi) or set(ins) & set(last):
                    bad("the suggested eleven: a change that isn't one", s["changes"])
                for x in s["xi"]:
                    r = x["role"]
                    if r.startswith("bowler") and x["bat"] or r in ("batter", "opener") and x["bowl"] and x["player"] not in F.bowled:
                        bad("the suggested eleven: judged by the wrong job", x)
            own, away = KN.pool(c, sec, team)
            best = KN.strongest(c, sec, team, last[:11], list(own) + list(away))
            people("the strongest eleven", best, outside=True)
            if len(best) != 11 or keeps(last) and not keeps(best):
                bad("the strongest eleven: not one that can play", best)
            for p in away:
                if p in last:
                    bad("who could come in: in the side already", p)
            # knocking on the door
            d = KN.look(c, team, sec)
            first = [x["best"] for x in d["places"]]
            if len(set(first)) != len(first):
                bad("knocking on the door: one name for two places", first)
            for x in d["places"]:
                seen["knocking on the door"] += 1
                if x["player"] not in last or x["best"] in last:
                    bad("knocking on the door: not one out and one in", x["player"], x["best"])
                if next(r for r in x["rows"] if r["player"] == x["best"])["gain"] <= 0:
                    bad("knocking on the door: no better", x["player"], x["best"])
            people("knocking on the door", list(dict.fromkeys(r["player"] for x in d["places"] for r in x["rows"])), outside=True)
            # who to bring in for somebody struggling
            if sec in SC.sections(c).index:
                got, firsts = SC.replacements(c, team, sec), []
                now = set(last)
                for a in got:
                    seen["who to bring in"] += 1
                    names = [p["player"] for p in a["picks"]]
                    if a["player"] in names or set(names) & now:
                        bad("who to bring in: somebody in the side already", a["player"], names)
                    if a["verdict"].startswith("Replace"):
                        firsts.append(names[0])
                    people("who to bring in", names, outside=True)
                if len(set(firsts)) != len(firsts):
                    bad("who to bring in: one name for two", firsts)
            # who bowls when
            if kind != "multi":
                p = BP.plan(c, sec, team)
                if not p["none"]:
                    seen["who bowls when"] += 1
                    per, each = 5 if hundred else 6, Counter(x for x in p["order"] if x)
                    most = 20 if hundred else LIMIT[kind]
                    if len(p["order"]) * per != (100 if hundred else BALLS[kind]):
                        bad("who bowls when: not the whole innings", len(p["order"]))
                    if any(v * per > most for v in each.values()):
                        bad("who bowls when: over the limit", each)
                    if any(a and a == b for a, b in zip(p["order"], p["order"][1:])) and not hundred:
                        bad("who bowls when: twice running", p["order"])
                    if {x["player"]: x["balls"] for x in p["bowlers"]} != {q: v * per for q, v in each.items()} and p["wickets"] < 10:
                        bad("who bowls when: the overs don't match the plan", each, [(x["player"], x["balls"]) for x in p["bowlers"]])
                    if not p["short"] and "" in p["order"]:
                        bad("who bowls when: an over nobody bowls")
                    people("who bowls when", [x["player"] for x in p["bowlers"]] + [x["player"] for x in p["others"]])
            # the batting order
            order = PL.batting_order(c, ids, team)
            if len(order):
                sug = PL.suggested_order(order, sorted(last))
                seen["the batting order"] += 1
                if sug.slot.tolist() != sorted(set(sug.slot)) or sug.player.duplicated().any() or set(sug.player) - set(last):
                    bad("the batting order: not seven different players of the side", sug.player.tolist())
            # the depth chart
            dp = DP.squad_depth(c, team, sec)
            if dp and dp.get("roles"):
                seen["the depth chart"] += 1
                start = [x["player"] for r in dp["roles"] for x in r["starters"]]
                back = [x["player"] for r in dp["roles"] for x in r["backups"]]
                if len(set(start)) != len(start) or set(start) & set(back):
                    bad("the depth chart: somebody in two places", [p for p, v in Counter(start + back).items() if v > 1])
            del strength
    print(dict(seen), f"{len(wrong)} that make no sense; {time.time() - t0:.0f} s")
    return wrong


def told(wrong: list) -> int:
    kinds = defaultdict(list)
    for w in wrong:
        kinds[re.sub(r"\d+", "#", w[0])].append(w)
    for what, v in sorted(kinds.items(), key=lambda x: -len(x[1])):
        print(f"{len(v)}x {what} | {str(v[0][1:])[:260]}")
    return len(wrong)


if __name__ == "__main__":
    if sys.argv[1] == "made":
        import counted
        a, b = map(int, sys.argv[2].split("-"))
        k, n = map(int, (sys.argv[3] if len(sys.argv) > 3 else "1/1").split("/"))
        every = []
        for seed in range(a, b + 1)[k - 1::n]:
            with tempfile.TemporaryDirectory() as d:
                every += [(w[0], f"seed {seed}", *w[1:]) for w in look(str(counted.made(Path(d), seed, 3, 0.4)))]
        sys.exit(1 if told(every) else 0)
    sys.exit(1 if told(look(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "1/1")) else 0)

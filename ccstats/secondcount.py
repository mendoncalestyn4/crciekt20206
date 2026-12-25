"""The second counter (asked for on 24 December: "a number check which checks the numbers and if incase they don't match it finds the error and fixes it"): every scorecard
read again by a small reader of its own, written apart from the site's, and everybody's figures added up again from what it read. It shares no code with
the site's parser, its loader or any of its sums, so the two only agree when both are right. Used by the check the site runs by itself while it has
nothing to do (server/numbercheck.py) and by the deep check's tool (tools/deepcheck/recount.py).

From the career it takes only what a scorecard can't say: which competition and season a match is in, which printed names are one player (or two), and which
cards the site put right (Data check lists them: their figures differ from the printed ones on purpose)."""

from __future__ import annotations

import math
import re
from collections import Counter

INN = re.compile(r"^(?P<team>.+?) - (?P<label>\d+(?:st|nd|rd|th) Innings|Super over)\s*R\s+B\s+4s\s+6s\s*$")
TOTAL = re.compile(r"^TOTAL:\s*\((?P<w>all out|\d+ wkts?)(?:\s+dec)?(?:,\s*(?P<amt>[\d.]+) (?P<unit>overs?|balls))?\)\s+(?P<tot>\d+)")
EXTRAS = re.compile(r"^Extras:\s*(?:\((?P<parts>[^)]*)\))?\s*(?P<tot>\d+)\s*$")
FALL = re.compile(r"(\d+)-(\d+)")
RESULT = re.compile(r"^(?P<who>.+?) won by (?P<inns>an innings and )?(?P<n>\d+) (?P<unit>runs?|wickets?)\s*$")
BATROW = re.compile(r"^(?P<head>.*?\S)\s+(?P<r>\d+)\s+(?P<b>\d+|-)\s+(?P<f>\d+|-)\s+(?P<s>\d+|-)\s*$")
COL_R = 42
NUMS_AT = re.compile(r"^(\d+)\s+(\d+|-)\s+(\d+|-)\s+(\d+|-)\s*$")
COL_O = 16
BOWLNUMS_AT = re.compile(r"^(\d+(?:\.\d)?)\s+(\d+)\s+(\d+)\s+(\d+)\s+([\d.]+|-)\s*$")
READ_AT: Counter = Counter()
BOWLROW = re.compile(r"^(?P<name>.*?\S)\s+(?P<o>\d+(?:\.\d)?)\s+(?P<m>\d+)\s+(?P<r>\d+)\s+(?P<w>\d+)\s+(?P<e>[\d.]+|-)\s*$")
RETIRED = ("retired", "rtrd", "retd", "ret'd")


def dismissal(how: str) -> tuple[bool, bool]:
    """(batted, out) for a dismissal as printed: blank is "did not bat", "absent (hurt)" didn't bat, "not out" and any
    kind of retired hurt or ill ("rtrd ht", "retd hurt", "retired ill", "retired not out") is not out, "retired" alone or
    "retired out" is out, and everything else (c, b, lbw, st, run out, hit wicket, ...) is out."""
    low = " ".join(how.lower().split())
    if not low:
        return False, False
    if low.startswith("absent"):
        return False, False
    if low.startswith("not out"):
        return True, False
    if low.startswith(RETIRED):
        return True, not re.search(r"hurt|\bht\b|\bill\b|not out", low)
    return True, True


def balls_of(amount: str, unit: str) -> int:
    if unit.startswith("ball"):
        return int(amount)
    whole, _, part = amount.partition(".")
    return int(whole) * 6 + (int(part) if part else 0)


def split_name(row: str, end: int) -> tuple[str, str]:
    """The name (16 characters wide on the cards) and the rest up to `end`."""
    head = row[:end]
    if len(head) > 16 and head[15] == " ":
        return head[:16].strip(), head[16:].strip()
    parts = re.split(r"\s{2,}", head.strip(), maxsplit=1)
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


def parse(text: str) -> dict:
    """One scorecard as plain lists and numbers."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    body = [l for l in lines if l.strip() and not l.startswith("****")]
    card = dict(home="", away="", title="", innings=[], result="", motm="")
    if body and " v " in body[0]:
        card["home"], card["away"] = [x.strip() for x in body[0].split(" v ", 1)]
    if len(body) > 1:
        card["title"] = body[1].strip()
    i, n = 0, len(lines)
    cur = None
    mode = ""
    after_last = []
    while i < n:
        l = lines[i]
        m = INN.match(l)
        if m:
            cur = dict(team=m["team"].strip(), label=m["label"], bat=[], extras=None, parts={}, total=None, wkts=None,
                       balls=None, all_out=False, bowl=[], unit="", second="", fall=[])
            card["innings"].append(cur)
            mr = re.search(r"R\s+B\s+4s\s+6s", l)
            cur["_r"] = mr.start()
            mode = "bat"
            i += 1
            continue
        if cur is not None and mode == "bat":
            if l.startswith("-"):
                i += 1
                continue
            if l.startswith("Extras:"):
                me = EXTRAS.match(l.strip())
                if me:
                    cur["extras"] = int(me["tot"])
                    for p in (me["parts"] or "").split(","):
                        mp = re.match(r"([a-z]+)(\d+)", p.strip())
                        if mp:
                            cur["parts"][mp[1]] = cur["parts"].get(mp[1], 0) + int(mp[2])
                i += 1
                continue
            if l.startswith("TOTAL:"):
                mt = TOTAL.match(l.strip())
                if mt:
                    cur["total"] = int(mt["tot"])
                    cur["all_out"] = mt["w"] == "all out"
                    cur["wkts"] = None if cur["all_out"] else int(mt["w"].split()[0])
                    if mt["amt"]:
                        cur["balls"] = balls_of(mt["amt"], mt["unit"])
                mode = "after_total"
                i += 1
                continue
            if l.strip():
                # the four numbers start at column 42 on every card (a long team name pushes the heading, never the
                # rows), and a long dismissal can run straight into them ("b Viyaskanth9    22"); otherwise they're
                # read from the right
                mb = None
                if len(l) > COL_R and NUMS_AT.match(l[COL_R:]) and l[:COL_R].strip():
                    mb = BATROW.match(l[:COL_R].rstrip() + "  " + l[COL_R:].strip())
                    READ_AT["batting, column 42"] += 1
                if mb is None:
                    mb = BATROW.match(l)
                    if mb:
                        READ_AT["batting, from the right"] += 1
                if mb:
                    f = lambda x: 0 if x == "-" else int(x)   # noqa: E731
                    name, how = split_name(mb["head"] + " ", len(mb["head"]) + 1)
                    batted, out = dismissal(how)
                    cur["bat"].append(dict(name=name, how=how, runs=int(mb["r"]), balls=f(mb["b"]),
                                           fours=f(mb["f"]), sixes=f(mb["s"]), batted=batted, out=out))
                else:
                    name, how = split_name(l.rstrip() + " ", len(l.rstrip()) + 1)
                    batted, out = dismissal(how)
                    cur["bat"].append(dict(name=name or l.strip(), how=how, runs=0, balls=0, fours=0, sixes=0,
                                           batted=batted, out=out))
            i += 1
            continue
        if cur is not None and mode == "after_total":
            mh = re.match(r"^\s+(O|B)\s+(M|D)\s+R\s+W\s+Econ", l)
            if mh:
                cur["unit"], cur["second"] = mh[1], mh[2]
                cur["_b"] = l.index(mh[1], len(l) - len(l.lstrip()))
                mode = "bowl"
            i += 1
            continue
        if cur is not None and mode == "bowl":
            if l.startswith("-"):
                i += 1
                continue
            if l.startswith("Fall of Wickets"):
                mode = "fall"
                i += 1
                continue
            if l.strip():
                mw = None
                if len(l) > COL_O and BOWLNUMS_AT.match(l[COL_O:]) and l[:COL_O].strip():
                    mw = BOWLROW.match(l[:COL_O].rstrip() + "  " + l[COL_O:].strip())
                    READ_AT["bowling, column 16"] += 1
                if mw is None:
                    mw = BOWLROW.match(l)
                    if mw:
                        READ_AT["bowling, from the right"] += 1
                if mw:
                    cur["bowl"].append(dict(name=mw["name"].strip(), balls=balls_of(mw["o"], "balls" if cur["unit"] == "B" else "overs"),
                                            second=int(mw["m"]), runs=int(mw["r"]), wkts=int(mw["w"])))
                else:
                    cur["bowl"].append(dict(name=l.strip(), balls=None, second=None, runs=None, wkts=None, unread=True))
            i += 1
            continue
        if cur is not None and mode == "fall":
            if l.startswith("*") or not FALL.search(l):
                mode = "done"
                continue
            cur["fall"] += [(int(a), int(b)) for a, b in FALL.findall(l)]
            i += 1
            continue
        if l.startswith("Man of the match:") or l.startswith("Player of the match:"):
            card["motm"] = l.split(":", 1)[1].strip()
        elif mode in ("done", "fall") and l.strip() and not l.startswith("*"):
            after_last.append(l.strip())
        i += 1
    card["result"] = after_last[0] if after_last else ""
    return card


def own_sums(card: dict) -> list[str]:
    """What doesn't add up on the card itself."""
    out = []
    for k, inn in enumerate(card["innings"], 1):
        if inn["total"] is None:
            out.append(f"innings {k}: no TOTAL line")
            continue
        bat = sum(b["runs"] for b in inn["bat"])
        if inn["extras"] is not None and bat + inn["extras"] != inn["total"]:
            out.append(f"innings {k}: batters {bat} + extras {inn['extras']} != total {inn['total']}")
        byes = inn["parts"].get("b", 0) + inn["parts"].get("lb", 0) + inn["parts"].get("p", 0)
        if inn["bowl"]:
            given = sum(b["runs"] for b in inn["bowl"])
            if given + byes != inn["total"]:
                out.append(f"innings {k}: bowlers {given} + byes {byes} != total {inn['total']}")
            wk = sum(b["wkts"] for b in inn["bowl"])
            outs = sum(1 for b in inn["bat"] if b["out"])
            bowled_out = sum(1 for b in inn["bat"] if b["out"] and not b["how"].lower().startswith(("run out", "retired", "obstruct", "handled", "timed")))
            if wk != bowled_out:
                out.append(f"innings {k}: bowlers' wickets {wk} != batters out to bowlers {bowled_out}")
            if len(inn["fall"]) != outs and not (len(inn["fall"]) == outs - 0):
                out.append(f"innings {k}: falls {len(inn['fall'])} != batters out {outs}")
        if inn["fall"]:
            scores = [s for _, s in inn["fall"]]
            if scores != sorted(scores):
                out.append(f"innings {k}: falls not in order {scores}")
            if max(scores) > inn["total"]:
                out.append(f"innings {k}: a fall above the total")
            if inn["all_out"] and scores[-1] != inn["total"]:
                out.append(f"innings {k}: all out but the last fall {scores[-1]} != total {inn['total']}")
    return out


def able_to_bat(b: dict) -> bool:
    """Still able to come in or carry on: printed "not out", or not batted at all (blank)."""
    return (b["batted"] and b["how"].lower().startswith("not out")) or (not b["batted"] and not b["how"])


def bowled_out(inn: dict) -> bool:
    """The site's written rule (loader, "Bowled out"): printed all out, ten down, or fewer than two batters left able to
    bat (a batter retired hurt who couldn't come back leaves the side all out at nine down)."""
    if inn["all_out"] or (inn["wkts"] or 0) >= 10:
        return True
    return bool(inn["bat"]) and sum(able_to_bat(b) for b in inn["bat"]) < 2


def team_innings(label: str) -> int:
    return int(re.match(r"\d+", label)[0]) if label[0].isdigit() else 0


def same_team(card_team: str, site_team: str) -> bool:
    return card_team == site_team or str(site_team).startswith(card_team)


def suffixed_batting(inn: dict) -> list[str]:
    """The name each batting line counts under: the second of two printed alike in one side is "(2)"."""
    seen: Counter = Counter()
    out = []
    for b in inn["bat"]:
        seen[b["name"]] += 1
        out.append(b["name"] if seen[b["name"]] == 1 else f"{b['name']} ({seen[b['name']]})")
    return out


def elevens(card: dict) -> dict:
    """{side: how many of its eleven are printed by each name}."""
    out: dict = {}
    for x in card["innings"]:
        if x["label"] != "Super over":
            out[x["team"]] = Counter(b["name"] for b in x["bat"]) | out.get(x["team"], Counter())
    return out


def suffixed_bowling(inn: dict, eleven: Counter | None = None) -> list[str]:
    """Two bowlers printed alike: the one who bowled more is "(2)" (taken to bat lower, as the batting list's (2)); so is the only one of the two who bowled. `eleven`: the
    bowling side's (elevens)."""
    lines: dict = {}
    for j, w in enumerate(inn["bowl"]):
        lines.setdefault(w["name"], []).append((w["balls"] or 0, j))
    out = [""] * len(inn["bowl"])
    for name, got in lines.items():
        last = max((eleven or {}).get(name, 1), len(got))
        for back, (_, j) in enumerate(sorted(got, reverse=True, key=lambda x: (x[0], x[1]))):
            k = last - back
            out[j] = name if k == 1 else f"{name} ({k})"
    return out




def renamer(career):
    """`rename(printed name, team)`: the name that player counts under, by the career's own list of who is who: names split (the owner's, then the ones the
    site split by itself) by printed name and team, then names joined, followed to the end. Read as data here: which names are one player isn't a sum."""
    splits: dict = {}
    fixes = getattr(career, "fixes", None)
    for sp in list(getattr(fixes, "splits", []) or []) + list(career.auto_splits.to_dict("records")):
        splits.setdefault((sp["player"], sp["team"]), sp["new_name"])
    merges = {**dict(zip(career.auto_joins.other.tolist(), career.auto_joins.keep.tolist())), **dict(getattr(fixes, "merges", {}) or {})}

    def rename(name: str, team: str) -> str:
        name = splits.get((name, team), name)
        seen = set()
        while name in merges and name not in seen:
            seen.add(name)
            name = merges[name]
        return name
    return rename


def put_right(career) -> set[str]:
    """The matches whose card the site put right (Data check lists each): their figures differ from the printed ones on purpose."""
    out: set[str] = set()
    for t in ("corrections", "guesses"):
        d = getattr(career, t, None)
        if d is not None and len(d):
            out |= set(d.match_id.astype(str))
    return out


def outcome(card: dict) -> tuple[str, str]:
    """(how it ended, which side won: "home", "away" or "") by the card's result line: "won", "drawn", "tied", "no result", or "?" when the line says none of these. A
    knockout nobody won says who goes through ("won on more wickets left", "won on higher run-rate", a super over): the match itself was drawn when it's played over several days
    (`several`, from the career; no card says it: by its innings when that isn't given), else tied, or without a result when the totals aren't level."""
    res = card["result"]
    m = RESULT.match(res)
    if m:
        for side in ("home", "away"):
            if m["who"] == card[side]:
                return "won", side
        return "?", ""
    low = res.lower()
    if low.startswith("match drawn"):
        return "drawn", ""
    if " won on " in low:
        several = card.get("several")
        if several is None:
            several = len(card["innings"]) > 2 or any((x["balls"] or 0) > 300 for x in card["innings"])
        made = [x["total"] for x in card["innings"] if x["label"] != "Super over"]
        return "drawn" if several else "tied" if len(made) == 2 and made[0] == made[1] else "no result", ""
    if low.startswith("match tied") or "super over" in low:
        return "tied", ""
    if low.startswith(("match abandoned", "no result")):
        return "no result", ""
    return "?", ""


# --------------------------------------------------------------------------- one card against what the site has for that match
def no_ball_bowled(inns: list[dict]) -> bool:
    return all(not (x["balls"] or 0) for x in inns) and all(not (w["balls"] or 0) for x in inns for w in x["bowl"])


def against(card: dict, match: dict, innings: list[dict], batting: dict, bowling: dict, falls: dict, rename) -> list[tuple]:
    """Every figure of a card that differs from the site's for that match: [(innings or 0, who or "", what, the card's, the site's)]. `match` a row of the career's
    matches; `innings` its rows; `batting`, `bowling` and `falls` {innings number: rows}, each in the career's order; all as plain dicts."""
    out: list[tuple] = []
    inns = [x for x in card["innings"] if x["label"] != "Super over"]
    teams = {card["home"], card["away"]}
    if teams != {match["home"], match["away"]}:
        return [(0, "", "the two sides", f"{card['home']} v {card['away']}", f"{match['home']} v {match['away']}")]
    how, side = outcome(card)
    winner = card[side] if side else ""
    kinds = {"won": "win", "drawn": "draw", "tied": "tie"}
    if how != "?" and (kinds.get(how, "no result") != match["result_type"] or (how == "won" and winner != match["winner"])):
        out.append((0, "", "the result", card["result"], f"{match['result_type']} {match['winner']}".strip()))
    if no_ball_bowled(inns):
        n = sum(map(len, batting.values())) + sum(map(len, bowling.values()))
        return out + ([(0, "", "players counted in a game abandoned without a ball", 0, n)] if n else [])
    if len(inns) != len(innings):
        return out + [(0, "", "innings", len(inns), len(innings))]
    xi = elevens(card)
    for ci in inns:
        no = team_innings(ci["label"])
        hit = [x for x in innings if same_team(ci["team"], x["team"]) and int(x["team_innings"]) == no]
        if len(hit) != 1:
            out.append((0, ci["team"], f"innings {no}", "on the card", f"{len(hit)} on the site"))
            continue
        si = hit[0]
        k, other = int(si["innings_no"]), next(iter(teams - {ci["team"]}), "")
        for what, theirs, ours in (("total", ci["total"], si["runs"]), ("extras", ci["extras"], si["extras"]), ("wides", ci["parts"].get("w", 0), si["wides"]),
                                   ("no-balls", ci["parts"].get("nb", 0), si["no_balls"]), ("byes", ci["parts"].get("b", 0), si["byes"]),
                                   ("leg-byes", ci["parts"].get("lb", 0), si["leg_byes"]), ("balls", ci["balls"], si["balls"]), ("wickets", ci["wkts"], si["wickets"]),
                                   ("all out", bowled_out(ci), bool(si["all_out"]))):
            if theirs is not None and theirs != ours:
                out.append((k, ci["team"], what, theirs, ours))

        def names(printed: str, team: str, twice: bool) -> set:
            return {rename(printed, team)} | ({rename(f"{printed} ({n})", team) for n in (2, 3)} if twice else set())
        for rows, mine, team, cols in ((ci["bat"], batting.get(k, []), ci["team"], (("runs", "runs"), ("balls", "balls"), ("fours", "fours"), ("sixes", "sixes"), ("batted", "did_bat"), ("out", "out"))),
                                       (ci["bowl"], bowling.get(k, []), other, (("balls", "balls"), ("runs", "runs"), ("wkts", "wickets"),
                                                                                ("second", "maidens" if ci["second"] == "M" else "dots")))):
            what_ = "batters" if rows is ci["bat"] else "bowlers"
            if len(rows) != len(mine):
                out.append((k, team, what_, len(rows), len(mine)))
                continue
            printed = Counter(x["name"] for x in rows) | xi.get(team, Counter())          # (the only one of two printed alike who bowled is still one of the two)
            for x, y in zip(rows, mine):
                if x.get("unread"):
                    out.append((k, y["player"], "a bowling line that can't be read", x["name"], ""))
                    continue
                if y["player"] not in names(x["name"], team, printed[x["name"]] > 1):
                    out.append((k, y["player"], f"the name in the {what_[:-1]}s' list", x["name"], y["player"]))
                    continue
                for a, b in cols:
                    if x[a] != y[b]:
                        said = {"wkts": "wickets", "second": b, "fours": "fours", "sixes": "sixes"}.get(a, a)
                        out.append((k, y["player"], ("with the ball: " if rows is ci["bowl"] else "with the bat: ") + said, x[a], y[b]))
        fall = [(int(a), int(b)) for a, b in falls.get(k, [])]
        if ci["fall"] != fall:
            out.append((k, ci["team"], "falls of wickets", " ".join(f"{a}-{b}" for a, b in ci["fall"]), " ".join(f"{a}-{b}" for a, b in fall)))
    return out


# --------------------------------------------------------------------------- everybody's figures, added up
class Count:
    """Everybody's figures, from the cards given to it one by one (`add`). `bat` and `bowl`: {player: {competition: [their lines]}}; `team`: {(competition, side):
    how their matches ended}; `totals`: {competition: [every innings total]}."""

    def __init__(self, sections: dict, seasons: dict, days: dict, rename):
        self.sections, self.seasons, self.days, self.rename = sections, seasons, days, rename
        self.bat: dict = {}
        self.bowl: dict = {}
        self.team: dict = {}
        self.totals: dict = {}

    def add(self, mid: str, card: dict) -> None:
        sec, inns, teams = self.sections[mid], [x for x in card["innings"] if x["label"] != "Super over"], {card["home"], card["away"]}
        how, side = outcome(card)
        for one in ("home", "away"):
            self.team.setdefault((sec, card[one]), Counter())["played"] += 1
            self.team[(sec, card[one])][how if how != "won" else "won" if side == one else "lost"] += 1
        if no_ball_bowled(inns):
            return              # (a game abandoned without a ball counts for nobody)
        batted, xi = {x["team"] for x in inns}, elevens(card)
        for x in inns:
            other = next(iter(teams - {x["team"]}), "")
            self.totals.setdefault(sec, []).append((x["total"], bowled_out(x), x["team"], other, mid))
            for b, name in zip(x["bat"], suffixed_batting(x)):
                self.bat.setdefault(self.rename(name, x["team"]), {}).setdefault(sec, []).append((mid, b["batted"], b["runs"], b["balls"], b["out"], b["fours"], b["sixes"], x["team"]))
            for w, name in zip(x["bowl"], suffixed_bowling(x, xi.get(other))):
                who = self.rename(name, other)
                if other not in batted:                # (a side that never batted: its bowlers played)
                    self.bat.setdefault(who, {}).setdefault(sec, []).append((mid, False, 0, 0, False, 0, 0, other))
                if w["balls"]:
                    self.bowl.setdefault(who, {}).setdefault(sec, []).append((mid, w["balls"], x["second"], w["second"], w["runs"], w["wkts"], other))


def _per(a: float, b: float, of: float = 1) -> float | None:
    return a / b * of if b else None


def batting(lines: list[tuple]) -> dict:
    """A player's batting figures from their lines (Count.bat), under the names the site's tables print them by."""
    at = [x for x in lines if x[1]]
    runs, balls, outs, fours, sixes = (sum(x[k] for x in at) for k in (2, 3, 4, 5, 6))
    top = max(((x[2], not x[4]) for x in at), default=None)
    return {"Mat": len({x[0] for x in lines}), "Inns": len(at), "NO": len(at) - outs, "Runs": runs, "HS": f"{top[0]}{'*' if top[1] else ''}" if top else None, "Avg": _per(runs, outs),
            "BF": balls, "SR": _per(runs, balls, 100), "100": sum(x[2] >= 100 for x in at), "50": sum(50 <= x[2] < 100 for x in at), "0": sum(x[2] == 0 and x[4] for x in at), "4s": fours,
            "6s": sixes, "Bdry balls %": _per(fours + sixes, balls, 100), "Balls/bdry": _per(balls, fours + sixes), "Balls/out": _per(balls, outs)}


def bowling(lines: list[tuple], matches: int) -> dict:
    """A player's bowling figures from their lines (Count.bowl); `matches`: how many they played."""
    balls, runs, wkts = (sum(x[k] for x in lines) for k in (1, 4, 5))
    each: dict = {}
    for x in lines:
        a = each.setdefault(x[0], [0, 0])
        a[0] += x[5]
        a[1] += x[4]
    best, match = max((x[5], -x[4]) for x in lines), max((a, -b) for a, b in each.values())
    kinds = {k: [x[3] for x in lines if x[2] == k] for k in ("M", "D")}
    return {"Mat": matches, "Inns": len(lines), "Overs": f"{balls // 6}" + (f".{balls % 6}" if balls % 6 else ""), "Mdns": sum(kinds["M"]) if kinds["M"] else None,
            "Dots": sum(kinds["D"]) if kinds["D"] else None, "Runs": runs, "Wkts": wkts, "BBI": f"{best[0]}/{-best[1]}", "BBM": f"{match[0]}/{-match[1]}", "Avg": _per(runs, wkts),
            "Econ": _per(runs, balls, 6), "SR": _per(balls, wkts), "4w": sum(x[5] == 4 for x in lines), "5w": sum(x[5] >= 5 for x in lines), "10m": sum(a >= 10 for a, _ in each.values())}


def same(shown, mine) -> bool:
    """Whether a figure as the site prints it ("51.64", "90*", "–", "1,234") is this one, to the decimals it's printed with."""
    text = str(shown).replace(",", "").replace("−", "-").strip()
    if mine is None or (isinstance(mine, float) and not math.isfinite(mine)):
        return text in ("–", "", "None")
    if isinstance(mine, (str, bool)):
        return text == str(mine)
    try:
        v = float(text)
    except ValueError:
        return False
    if isinstance(mine, int):
        return v == mine
    places = len(text.split(".")[1]) if "." in text else 0
    return abs(v - mine) <= 0.5 * 10 ** -places + 1e-9

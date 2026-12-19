"""The deep check's second count (design/DEEP_CHECK_PLAN.md, checks 1 and 35): every scorecard read again by a small
reader written separately from the site's (it shares no code with ccstats), and every line set against what the site
read: each innings' total, wickets, overs, extras and their kinds; each batter's runs, balls, fours, sixes, how out;
each bowler's overs, maidens or dots, runs and wickets; the falls of wickets; the teams, the result, the winner, the
margin and the player of the match. And each card's own sums: the batters' runs and the extras make the total, the
bowlers' runs and the byes make the total, the wickets match the falls, the last fall is the total when all out.

    python -I tools/deepcheck/recount.py --cards <scorecards dir> --home <home with the career> --out <report.json>

The report lists every difference (card, innings, what, the card's figure, the site's figure) and how many of each
thing were compared. Pass: none, other than cards the site lists as corrected or guessed (each looked at by hand)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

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


def result_check(res: str, r, diff) -> None:
    """The result line against the site's result, winner and margin."""
    mr = RESULT.match(res)
    if mr:
        if mr["who"] != r.winner and not str(r.winner).startswith(mr["who"]):
            diff(0, "winner", mr["who"], r.winner)
        n_ = int(mr["n"])
        if mr["unit"].startswith("run"):
            if r.margin_runs != n_:
                diff(0, "margin (runs)", n_, r.margin_runs)
            if bool(mr["inns"]) != bool(r.innings_win):
                diff(0, "innings win", bool(mr["inns"]), r.innings_win)
        elif r.margin_wickets != n_:
            diff(0, "margin (wickets)", n_, r.margin_wickets)
    elif res.startswith("Match drawn"):
        if r.result_type != "draw":
            diff(0, "result", res, r.result_type)
    elif res.startswith("Match tied"):
        if r.result_type != "tie":
            diff(0, "result", res, r.result_type)
    elif res.startswith("Match abandoned") or res.startswith("No result"):
        if r.result_type not in ("no result", "abandoned"):
            diff(0, "result", res, r.result_type)
    elif "(super over)" in res or "super over" in res.lower():
        who = res.split(" won", 1)[0].strip()
        if who not in (r.tiebreak_winner, r.winner):
            diff(0, "super over winner", who, f"{r.tiebreak_winner} / {r.winner}")
    elif "run-rate" in res or "run rate" in res:
        who = res.split(" won", 1)[0].strip()
        if who not in (r.winner, r.tiebreak_winner):
            diff(0, "winner (run rate)", who, f"{r.winner} / {r.tiebreak_winner}")
    elif res:
        diff(0, "result line not understood by the second reader", res, r.result)
    else:
        diff(0, "no result line on the card", "", r.result)


def fits_result(played: list, res: str):
    """Whether four innings in this order fit the result line: the side batting last chases the other side's runs
    less its own first innings. A win by wickets: the winner batted last and got there. A win by runs: the side batting
    last was bowled out short, by exactly the margin. A draw: the side batting last wasn't bowled out and fell short. A
    tie: bowled out level. None when the line can't say (a tiebreak, an abandoned game)."""
    if len(played) != 4 or any(x["total"] is None for x in played):
        return None
    last = played[3]
    t = last["team"]
    mine = sum(x["total"] for x in played if x["team"] == t)
    theirs = sum(x["total"] for x in played if x["team"] != t)
    mr = RESULT.match(res)
    if mr and not mr["inns"]:
        if mr["unit"].startswith("wicket"):
            return mr["who"] == t and mine > theirs
        return mr["who"] != t and bowled_out(last) and theirs - mine == int(mr["n"])
    if res.startswith("Match drawn"):
        return not bowled_out(last) and mine <= theirs
    if res.startswith("Match tied"):
        return mine == theirs and bowled_out(last)
    return None


def suffixed_batting(inn: dict) -> list[str]:
    """The name each batting line counts under: the second of two printed alike in one side is "(2)"."""
    seen: Counter = Counter()
    out = []
    for b in inn["bat"]:
        seen[b["name"]] += 1
        out.append(b["name"] if seen[b["name"]] == 1 else f"{b['name']} ({seen[b['name']]})")
    return out


def suffixed_bowling(inn: dict) -> list[str]:
    """Two bowlers printed alike: the one who bowled more is "(2)" (taken to bat lower, as the batting list's (2))."""
    by: dict = {}
    for j, w in enumerate(inn["bowl"]):
        by.setdefault(w["name"], []).append(j)
    out = [""] * len(inn["bowl"])
    for name, idx in by.items():
        for n, j in enumerate(sorted(idx, key=lambda j: inn["bowl"][j]["balls"] or 0), start=1):
            out[j] = name if n == 1 else f"{name} ({n})"
    return out


def totals_check(c, kept_cards: dict, rename, fixed: set) -> dict:
    """Every player's totals in every competition, from the cards as read here, against the site's player tables:
    matches, innings, runs, balls, outs, not outs, fours, sixes, fifties, hundreds, ducks, the highest score (and
    whether it was not out); innings bowled, balls, runs, wickets, maidens or dots, 4- and 5-wicket innings, the
    best innings and the best match. A game abandoned without a ball counts for nobody; a side that never batted
    counts its bowlers as playing. Players in a game the site put right (Data check) are listed apart."""
    from ccstats.stats import Scope, player_tables
    sec_of = dict(zip(c.matches.match_id, c.matches.section))
    per_sec: dict = {}
    touched: set = set()          # (section, player) in a game the site put right
    for mid, (inns, no_ball, teams) in kept_cards.items():
        if no_ball:
            continue
        sec = sec_of.get(mid)
        S_ = per_sec.setdefault(sec, dict(bat={}, bowl={}, bm={}))
        batted_teams = {x["team"] for x in inns}
        for inn in inns:
            other = next(iter(teams - {inn["team"]}), "")
            for b, nm in zip(inn["bat"], suffixed_batting(inn)):
                who = rename(nm, inn["team"])
                if str(mid) in fixed:
                    touched.add((sec, who))
                r = S_["bat"].setdefault(who, dict(m=set(), inns=0, runs=0, balls=0, outs=0, fours=0, sixes=0,
                                                   f50=0, h100=0, ducks=0, hs=None))
                r["m"].add(mid)
                if b["batted"]:
                    r["inns"] += 1
                    r["runs"] += b["runs"]
                    r["balls"] += b["balls"]
                    r["outs"] += b["out"]
                    r["fours"] += b["fours"]
                    r["sixes"] += b["sixes"]
                    r["f50"] += 50 <= b["runs"] < 100
                    r["h100"] += b["runs"] >= 100
                    r["ducks"] += b["runs"] == 0 and b["out"]
                    key = (b["runs"], not b["out"])
                    if r["hs"] is None or key > r["hs"]:
                        r["hs"] = key
            for w, nm in zip(inn["bowl"], suffixed_bowling(inn)):
                if w.get("unread"):
                    continue
                who = rename(nm, other)
                if str(mid) in fixed:
                    touched.add((sec, who))
                if other not in batted_teams:       # a side that never batted: its bowlers played
                    S_["bat"].setdefault(who, dict(m=set(), inns=0, runs=0, balls=0, outs=0, fours=0, sixes=0,
                                                   f50=0, h100=0, ducks=0, hs=None))["m"].add(mid)
                if not w["balls"]:
                    continue
                r = S_["bowl"].setdefault(who, dict(inns=0, balls=0, runs=0, wkts=0, hauls=0, fives=0, best=None))
                r["inns"] += 1
                r["balls"] += w["balls"]
                r["runs"] += w["runs"]
                r["wkts"] += w["wkts"]
                r["hauls"] += w["wkts"] >= 4
                r["fives"] += w["wkts"] >= 5
                key = (w["wkts"], -w["runs"])
                if r["best"] is None or key > r["best"]:
                    r["best"] = key
                bm = S_["bm"].setdefault((who, mid), [0, 0])
                bm[0] += w["wkts"]
                bm[1] += w["runs"]
    out = Counter()
    first: list = []
    in_corrected: list = []

    def differ(sec, who, what, mine, site):
        row = dict(section=sec, player=who, what=what, cards=mine, site=site)
        if (sec, who) in touched:
            in_corrected.append(row)
        else:
            out["differences"] += 1
            if len(first) < 300:
                first.append(row)
    for sec, S_ in per_sec.items():
        bat, bowl, _, _ = player_tables(c, Scope(sections=[sec]))
        bat = bat.set_index("player")
        bowl = bowl.set_index("player")
        best_match: dict = {}
        for (who, _mid), (wk, rn) in S_["bm"].items():
            if who not in best_match or (wk, -rn) > best_match[who]:
                best_match[who] = (wk, -rn)
        out["sections"] += 1
        if set(S_["bat"]) != set(bat.index):
            for who in sorted(set(S_["bat"]) ^ set(bat.index))[:20]:
                differ(sec, who, "player in the batting table", who in S_["bat"], who in bat.index)
        for who, r in S_["bat"].items():
            if who not in bat.index:
                continue
            out["batting totals"] += 1
            x = bat.loc[who]
            hs_site = None if not x.innings else (int(x.high_score), not bool(x.high_score_out))
            for what, mine, site in (("matches", len(r["m"]), int(x.matches)), ("innings", r["inns"], int(x.innings)),
                                     ("runs", r["runs"], int(x.runs)), ("balls", r["balls"], int(x.balls)),
                                     ("outs", r["outs"], int(x.outs)), ("not outs", r["inns"] - r["outs"], int(x.not_outs)),
                                     ("fours", r["fours"], int(x.fours)), ("sixes", r["sixes"], int(x.sixes)),
                                     ("fifties", r["f50"], int(x.fifties)), ("hundreds", r["h100"], int(x.hundreds)),
                                     ("ducks", r["ducks"], int(x.ducks)), ("highest score", r["hs"], hs_site)):
                if mine != site:
                    differ(sec, who, what, mine, site)
        if set(S_["bowl"]) != set(bowl.index):
            for who in sorted(set(S_["bowl"]) ^ set(bowl.index))[:20]:
                differ(sec, who, "player in the bowling table", who in S_["bowl"], who in bowl.index)
        for who, r in S_["bowl"].items():
            if who not in bowl.index:
                continue
            out["bowling totals"] += 1
            x = bowl.loc[who]
            bm = best_match[who]
            for what, mine, site in (("innings bowled", r["inns"], int(x.innings)), ("balls bowled", r["balls"], int(x.balls)),
                                     ("runs conceded", r["runs"], int(x.runs)), ("wickets", r["wkts"], int(x.wickets)),
                                     ("4-wicket innings", r["hauls"], int(x.hauls)), ("5-wicket innings", r["fives"], int(x.five_fors)),
                                     ("best innings", f"{r['best'][0]}/{-r['best'][1]}", x.best),
                                     ("best match", f"{bm[0]}/{-bm[1]}", x.best_match)):
                if mine != site:
                    differ(sec, who, what, mine, site)
    return dict(out, first=first, in_corrected=in_corrected[:100], corrected_rows=len(in_corrected))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", required=True)
    ap.add_argument("--home", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--agg", action="store_true", help="also every player's totals in every competition")
    a = ap.parse_args()
    sys.path.insert(0, a.repo)
    from ccstats.local import CareerStore
    st = CareerStore(Path(a.home))
    c, _ = st.load(st.last_used())
    m = c.matches.set_index("match_id")
    by_src = {s: mid for mid, s in zip(c.matches.match_id, c.matches.source)}
    inn_s = {k: g.sort_values("innings_no") for k, g in c.innings.groupby("match_id")}
    bat_s = {k: g for k, g in c.batting.groupby(["match_id", "innings_no"])}
    bowl_s = {k: g for k, g in c.bowling.groupby(["match_id", "innings_no"])}
    fow_s = {k: g.sort_values("wicket") for k, g in c.fow.groupby(["match_id", "innings_no"])}
    rows_of = Counter(c.batting.match_id) + Counter(c.bowling.match_id)
    left_out = dict(zip(c.leftovers.source, c.leftovers.reason)) if len(c.leftovers) else {}
    listed: list = []
    order_bad: list = []
    order_ambiguous: list = []
    fixed = set()
    for attr in ("corrections", "guesses"):
        x = getattr(c, attr, None)
        if x is not None and len(x):
            fixed |= set(x.match_id.astype(str))
    # the names as the career keeps them: the splits (the owner's, then the automatic ones) by printed name and team,
    # then the joins (the automatic ones, then the owner's, which win) followed to the end; read as data here
    splits: dict = {}
    for sp in list(getattr(c.fixes, "splits", []) or []) + list(c.auto_splits.to_dict("records")):
        splits.setdefault((sp["player"], sp["team"]), sp["new_name"])
    merges = {**{r.other: r.keep for r in c.auto_joins.itertuples()}, **dict(getattr(c.fixes, "merges", {}) or {})}

    def rename(name: str, team: str) -> str:
        name = splits.get((name, team), name)
        seen = set()
        while name in merges and name not in seen:
            seen.add(name)
            name = merges[name]
        return name

    names = Counter()
    kept_cards: dict = {}
    diffs: list = []
    sums_bad: list = []
    counts = Counter()
    hows = Counter()
    orders: list = []

    def expected(printed: str, team: str, twice: bool) -> set:
        out = {rename(printed, team)}
        if twice:
            out |= {rename(f"{printed} ({k})", team) for k in (2, 3)}
        return out

    cards = sorted(Path(a.cards).glob("*.txt"))
    for f in cards:
        text = f.read_bytes().decode("utf-8", errors="replace")
        card = parse(text)
        counts["cards"] += 1
        for s_ in own_sums(card):
            sums_bad.append(dict(card=f.name, what=s_))
        mid = by_src.get(f.name)

        def diff(k, what, theirs, ours, _f=f.name, _mid=mid):
            diffs.append(dict(card=_f, innings=k, what=what, card_says=theirs, site_says=ours,
                              corrected=(str(_mid) in fixed)))
        if mid is None:
            why = left_out.get(f.name)
            if why is not None:
                listed.append(dict(card=f.name, reason=why))
            else:
                diff(0, "card not in the career", "a card", "no match")
            continue
        counts["matched"] += 1
        r = m.loc[mid]
        if {card["home"], card["away"]} != {r.home, r.away}:
            diff(0, "teams", f"{card['home']} v {card['away']}", f"{r.home} v {r.away}")
        if card["motm"] and card["motm"] != str(r.player_of_match):
            names[(card["motm"], str(r.player_of_match))] += 1
            if re.sub(r" \([^)]*\)$", "", str(r.player_of_match)) != card["motm"]:
                diff(0, "player of the match", card["motm"], r.player_of_match)
        counts["results"] += 1
        result_check(card["result"], r, diff)
        main_inns = [x for x in card["innings"] if x["label"] != "Super over"]
        for inn in main_inns:
            for b in inn["bat"]:
                hows[re.sub(r"\s+.*", "", b["how"].lower()) if b["how"] else "(blank)"] += 1
        site_inns = inn_s.get(mid)
        no_ball = all(not (x["balls"] or 0) for x in main_inns) and all(not (w["balls"] or 0) for x in main_inns
                                                                         for w in x["bowl"])
        if no_ball:
            counts["abandoned without a ball"] += 1
            if rows_of.get(mid, 0):
                diff(0, "players counted in a game abandoned without a ball", 0, rows_of[mid])
        kept_cards[mid] = (main_inns, no_ball, {card["home"], card["away"]})
        if site_inns is None:
            if main_inns:
                diff(0, "innings", len(main_inns), 0)
            continue
        if len(main_inns) != len(site_inns):
            diff(0, "number of innings", len(main_inns), len(site_inns))
        # each card innings with the site's innings of the same side and number; the order the site keeps is the
        # order they were played (a side following on bats again straight away, printed after the other side)
        site_list = list(site_inns.itertuples())
        pairs = []
        for ci in main_inns:
            ti = team_innings(ci["label"])
            hit = [si for si in site_list if same_team(ci["team"], si.team) and int(si.team_innings) == ti]
            if len(hit) != 1:
                diff(0, f"innings {ci['team']} {ci['label']}", "on the card", f"{len(hit)} on the site")
                continue
            pairs.append((ci, hit[0]))
        if len(pairs) == 4:
            played = [ci for ci, si in sorted(pairs, key=lambda p: int(p[1].innings_no))]
            fits = fits_result(played, card["result"])
            if fits is False:
                order_bad.append(dict(card=f.name, order=[(x["team"], x["label"]) for x in played], result=card["result"]))
                diff(0, "innings order doesn't fit the result", [(x["team"], x["label"]) for x in main_inns],
                     [(x["team"], x["label"]) for x in played])
            elif played != main_inns and fits_result(main_inns, card["result"]) is not False:
                order_ambiguous.append(dict(card=f.name, result=card["result"]))
        card_order = [(ci["team"], team_innings(ci["label"])) for ci in main_inns]
        site_order = [(si.team, int(si.team_innings)) for si in site_list]
        if [t for t, _ in card_order] != [str(t) for t, _ in site_order] and len(card_order) == len(site_order):
            orders.append(dict(card=f.name, card_order=card_order, site_order=site_order,
                               totals=[(ci["team"], ci["label"], ci["total"], ci["wkts"], ci["all_out"], ci["balls"])
                                       for ci in main_inns], result=card["result"]))
        teams = {card["home"], card["away"]}
        for ci, si in pairs:
            k = int(si.innings_no)
            counts["innings"] += 1
            other = next(iter(teams - {ci["team"]}), "")
            for what, theirs, ours in (("total", ci["total"], si.runs), ("extras", ci["extras"], si.extras),
                                       ("wides", ci["parts"].get("w", 0), si.wides), ("no-balls", ci["parts"].get("nb", 0), si.no_balls),
                                       ("byes", ci["parts"].get("b", 0), si.byes), ("leg-byes", ci["parts"].get("lb", 0), si.leg_byes),
                                       ("all out", bowled_out(ci), bool(si.all_out))):
                if theirs is not None and theirs != ours:
                    diff(k, what, theirs, ours)
            if ci["balls"] is not None and ci["balls"] != si.balls:
                diff(k, "balls", ci["balls"], si.balls)
            if ci["wkts"] is not None and ci["wkts"] != si.wickets:
                diff(k, "wickets", ci["wkts"], si.wickets)
            sb = bat_s.get((mid, si.innings_no))
            sb = sb.sort_values("position") if sb is not None else None
            n_site = 0 if sb is None else len(sb)
            if no_ball:
                pass                       # (nobody played: checked above)
            elif n_site != len(ci["bat"]):
                diff(k, "batting rows", len(ci["bat"]), n_site)
            else:
                printed = Counter(b["name"] for b in ci["bat"])
                for cb, sr in zip(ci["bat"], sb.itertuples()):
                    counts["batting rows"] += 1
                    if sr.player not in expected(cb["name"], ci["team"], printed[cb["name"]] > 1):
                        names[(cb["name"], sr.player)] += 1
                        diff(k, "batter", cb["name"], sr.player)
                        continue
                    for what, theirs, ours in (("runs", cb["runs"], sr.runs), ("balls", cb["balls"], sr.balls),
                                               ("fours", cb["fours"], sr.fours), ("sixes", cb["sixes"], sr.sixes),
                                               ("batted", cb["batted"], bool(sr.did_bat)), ("out", cb["out"], bool(sr.out))):
                        if theirs != ours:
                            diff(k, f"{cb['name']}: {what}", theirs, ours)
                    if cb["batted"] and cb["how"] != str(sr.dismissal or "") and not cb["how"].startswith("not out"):
                        diff(k, f"{cb['name']}: how out", cb["how"], sr.dismissal)
            sw = bowl_s.get((mid, si.innings_no))
            n_site = 0 if sw is None else len(sw)
            if no_ball:
                pass
            elif n_site != len(ci["bowl"]):
                diff(k, "bowling rows", len(ci["bowl"]), n_site)
            elif sw is not None:
                printed = Counter(w["name"] for w in ci["bowl"])
                for cw, sr in zip(ci["bowl"], sw.itertuples()):
                    counts["bowling rows"] += 1
                    if cw.get("unread"):
                        diff(k, "bowling row the second reader can't read", cw["name"], sr.player)
                        continue
                    if sr.player not in expected(cw["name"], other, printed[cw["name"]] > 1):
                        names[(cw["name"], sr.player)] += 1
                        diff(k, "bowler", cw["name"], sr.player)
                        continue
                    second = sr.maidens if ci["second"] == "M" else sr.dots
                    for what, theirs, ours in (("balls", cw["balls"], sr.balls), ("runs", cw["runs"], sr.runs),
                                               ("wickets", cw["wkts"], sr.wickets),
                                               ("maidens" if ci["second"] == "M" else "dots", cw["second"], second)):
                        if not (theirs == ours):
                            diff(k, f"{cw['name']}: {what}", theirs, ours)
            sf = fow_s.get((mid, si.innings_no))
            site_fall = [] if sf is None else list(zip(sf.wicket.astype(int), sf.score.astype(int)))
            counts["falls"] += len(ci["fall"])
            if ci["fall"] != site_fall:
                diff(k, "falls of wickets", ci["fall"], site_fall)
        # a side that never batted: each of its bowlers gets a "did not bat" line after the last innings
        batted_teams = {ci["team"] for ci in main_inns}
        if not no_ball:
            for ci in main_inns:
                other = next(iter(teams - {ci["team"]}), "")
                if other and other not in batted_teams and ci["bowl"]:
                    sb = bat_s.get((mid, len(site_list) + 1))
                    want = {rename(w["name"], other) for w in ci["bowl"]}
                    got = set() if sb is None else set(sb.player)
                    counts["sides that never batted"] += 1
                    if not want <= got and not all(any(g.startswith(w_) for g in got) for w_ in want):
                        diff(0, f"{other}'s bowlers as did-not-bat lines", sorted(want), sorted(got))
    agg = totals_check(c, kept_cards, rename, fixed) if a.agg else {}
    by_kind = Counter(re.sub(r"^[^:]+: ", "", d["what"]) for d in diffs)
    report = dict(counts=counts, differences=len(diffs), by_kind=by_kind.most_common(), totals=agg,
                  not_corrected=[d for d in diffs if not d["corrected"]][:600],
                  corrected=[d for d in diffs if d["corrected"]][:200],
                  own_sums_failing=len(sums_bad), own_sums=sums_bad[:400],
                  names_differing=[[str(k), v] for k, v in names.most_common(300)],
                  dismissal_words=hows.most_common(), innings_order_differs=len(orders), orders=orders[:200],
                  order_doesnt_fit=order_bad, order_ambiguous=order_ambiguous, left_out_listed=listed,
                  rows_read=dict(READ_AT))
    Path(a.out).write_text(json.dumps(report, indent=1, default=str))
    print(dict(counts), "differences", len(diffs), "(not corrected", sum(not d["corrected"] for d in diffs), ")",
          "cards not adding up", len(sums_bad), "innings order differs", len(orders), "of which ambiguous",
          len(order_ambiguous), "left out and listed", len(listed))
    print("rows read:", dict(READ_AT))
    if agg:
        print("totals:", {k: v for k, v in agg.items() if k not in ("first", "in_corrected")})
    for k, v in by_kind.most_common(20):
        print(f"  {v:6d}  {k}")


if __name__ == "__main__":
    main()

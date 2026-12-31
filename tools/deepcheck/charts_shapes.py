"""What stands in the same shape on many pages, counted again wherever it is (see charts.py): a match's own line (its day, sides, scores, result, margin, where it was, the player of the match
and what they did, its headline), a player's or a side's parts beside the figures worked out from them, a table's averages and rates against its own runs, outs and balls, and what every page's
own totals must come to. A new chart that shows a match is looked at here by itself."""

from __future__ import annotations

import re
from collections import Counter

from charts import check, per
from charts_comps import by_the_rule, of_series, said
from truth import BEFORE, award

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
BIG_MATCH = {"T20": 120, "T20I": 120, "ODI": 300, "List A": 300, "The Hundred": 100}


def dicts(x, path: str = ""):
    """Every dictionary of an answer, with where it stands."""
    if isinstance(x, dict):
        yield path, x
        for k, v in x.items():
            if isinstance(v, (dict, list)):
                yield from dicts(v, f"{path}/{k}")
    elif isinstance(x, list):
        for v in x:
            if isinstance(v, (dict, list)):
                yield from dicts(v, path)


def told(m) -> str:
    """The result as the site says it (a super over as the tie it was, "(DLS)" when the rain rule settled it)."""
    if m.how == "tie" and m.tiebreak and m.kind != "multi":
        return f"Match tied · {m.tiebreak} won the super over"
    return m.result + (" (DLS)" if m.rain and m.how == "win" and m.by == "runs" and "DLS" not in m.result and by_the_rule(m) else "")


def side_did(m, team: str, p: str) -> dict:
    """What a player did in a match: their scores as printed, runs, balls, wickets and runs given."""
    bats = [b for x in m.listed if x.team == team for b in x.bat if b.batted and b.player == p]
    balls = [w for x in m.inns for w in x.bowl if w.team == team and w.player == p and w.balls]
    return dict(scores=[f"{b.runs}{'' if b.out else '*'}" for b in bats], runs=sum(b.runs for b in bats), faced=sum(b.balls for b in bats), wkts=sum(w.wkts for w in balls), given=sum(w.runs for w in balls),
                balls=sum(w.balls for w in balls))


def did_fits(text: str, d: dict) -> bool:
    """Whether what a page says somebody did ("81* and 95*", "10 for 114", "23 & 95*, 8 for 129", "75 and 6 for 29") is what they did: every figure in it theirs, a score of an innings, or wickets
    for runs."""
    for w, r in re.findall(r"(\d+) for (\d+)", text):
        if (int(w), int(r)) != (d["wkts"], d["given"]):
            return False
    rest = re.sub(r"\d+ for \d+", "", text)
    rest = re.sub(r"\((\d+)\)", lambda g: "" if int(g[1]) in (d["faced"], d["balls"]) else g[0], rest)
    return all(x in d["scores"] for x in re.findall(r"\d+\*?", rest))


@check("every match's line, wherever it stands", "pages players teams comps close", "")
def match_lines(look, got):
    t = look.t
    sid, length, nth = of_series(t)
    for path, d in dicts(got):
        mid = d.get("id") if isinstance(d.get("id"), str) else d.get("match_id")
        m = t.by_id.get(mid) if isinstance(mid, str) else None
        if m is None:
            continue
        at = f"{path} {mid}"
        day = d.get("date")
        if isinstance(day, str) and day:
            look.eq(f"{at} the day", day in (f"{m.date:%Y-%m-%d}", f"{m.date.day} {m.date:%b %Y}", f"{m.date.day} {m.date:%b %y}", f"{m.date.day} {m.date:%b}"), True)
        for k in ("section", "event", "home", "away"):
            if isinstance(d.get(k), str) and d[k]:
                own = str(getattr(m, k)).replace(" (bilateral series)", "") if k == "event" and not d[k].endswith(" (bilateral series)") else getattr(m, k)          # (as it's shown)
                look.eq(f"{at} {k}", own if k == "event" and d[k].startswith(f"{own} · ") else d[k], own)
        if isinstance(d.get("result"), str) and " " in d["result"]:            # ("won" by itself is said from a side: `outcome` below)
            over = re.search(r" \(super over: (.+)\)$", d["result"])            # (the match's own page says the super over's scores too: the winner's is the higher of the last two)
            if over:
                last = re.findall(r"([^·/]+) (\d+)/\d", over[1])[-2:]
                look.eq(f"{at} the super over", (max(last, key=lambda x: int(x[1]))[0].strip(), {x[0].strip() for x in last}), (m.tiebreak, set(m.teams)))
            look.eq(f"{at} the result", re.sub(r"^(?:[WLDT]|NR) · | \(super over: .+\)$", "", d["result"]), told(m))
        opp = next((d[k] for k in ("opp", "against") if isinstance(d.get(k), str) and d[k] in m.teams), None)
        team = m.other(opp) if opp else None
        if team:
            o = next((d[k] for k in ("outcome", "o") if d.get(k) in ("W", "L", "D", "T", "NR", "N")), None)
            if o:
                # (a race's games, and the stops of a side's road, are the points table's: there a tie the super over settled is a win)
                table = ("/race/teams/games" in path or "/stood/teams/games" in path or "/race/race/road/" in path) and m.how == "tie" and m.kind != "multi" and m.tiebreak
                look.eq(f"{at} how it went", {"NR": "N"}.get(o, o), ("W" if m.tiebreak == team else "L") if table else m.side(team))
            if d.get("counts") in ("W", "L", "") and "counts" in d:
                look.eq(f"{at} in the series", d["counts"], {"W": "W", "L": "L"}.get(m.side(team), "" if not (m.how == "tie" and m.tiebreak) else "W" if m.tiebreak == team else "L"))
            for k, side in (("us", team), ("them", opp)):
                if isinstance(d.get(k), str):
                    look.eq(f"{at} {k}", d[k] or "–", said(m, side))
            for k, side in (("ours", team), ("theirs", opp)):
                if isinstance(d.get(k), list):
                    look.eq(f"{at} {k}", [dict(q) for q in d[k]], [dict(runs=x.runs, wkts=x.wkts, all_out=x.all_out, declared=bool(x.declared)) for x in m.inns if x.team == side])
            if isinstance(d.get("batted_first"), bool) and m.inns:
                look.eq(f"{at} batted first", d["batted_first"], m.inns[0].team == team)
            if d.get("venue") in ("home", "away", "neutral"):
                look.eq(f"{at} where", d["venue"], m.where(team))
        if "margin_runs" in d or "margin_wickets" in d:
            won = m.how == "win"
            look.eq(f"{at} the margin", (d.get("margin_runs"), d.get("margin_wickets")), (m.margin if won and m.by == "runs" else None, m.margin if won and m.by == "wickets" else None))
        if isinstance(d.get("innings_win"), bool):
            look.eq(f"{at} by an innings", d["innings_win"], m.innings_win)
        if isinstance(d.get("rain"), bool):
            look.eq(f"{at} cut by rain", d["rain"], m.rain)
        if "no" in d and "of" in d and "series" in d:
            look.eq(f"{at} which of the series", (d["no"], d["of"], d["series"] or ""), (nth[m.id], length[m.id], sid[m.id]))
        # the player of the match, what they did, and the headline
        who = award(m)
        if isinstance(d.get("pom"), str) and "pom_team" in d:
            look.eq(f"{at} the player of the match", (d["pom"], d["pom_team"]), (who[1], who[0]) if who else (m.motm or "", ""))
        if who:
            did = side_did(m, *who)
            if isinstance(d.get("did"), str) and d["did"] and ("pom" in d or "headline" in d):
                look.eq(f"{at} what they did", did_fits(d["did"], did), True)
            h = d.get("headline")
            if isinstance(h, str) and h:
                look.eq(f"{at} the headline names them", h.startswith(who[1]) or h.startswith(f"{who[1]}'"), True)
                ok = {str(did["wkts"]), str(did["given"]), *[s.rstrip("*") for s in did["scores"]], str(m.margin)}
                last = m.inns[-1] if m.inns else None
                if last and m.kind != "multi" and m.how == "win":
                    spare = BIG_MATCH[m.format] - last.balls
                    ok |= {str(spare), str(spare // 6)}
                look.eq(f"{at} the headline's figures", [n for n in re.findall(r"\d+", h[len(who[1]):]) if n not in ok], [])
                if m.how == "win" and (m.winner == who[0] or m.winner in h):          # ("not enough for England" says who lost, the rest who won)
                    look.eq(f"{at} the headline's winner", m.winner in h, True)


def close_to(a: str, v: float | None) -> bool:
    """Whether a printed figure ("37.50", "1,234", "–") is this one, to the decimals it's printed with."""
    a = str(a).strip().rstrip("%*†")
    if v is None:
        return a in ("–", "", "None")
    if not re.fullmatch(r"[+\-−]?[\d,]+(\.\d+)?", a):
        return False
    dec = len(a.split(".")[1]) if "." in a else 0
    return abs(float(a.replace(",", "").replace("−", "-")) - v) <= 0.5 * 10 ** -dec + 1e-9


#: what a column is worked out from, by the names tables use, out of a row's own parts
RATES = {"Avg": [("runs", "outs", 1), ("bruns", "wkts", 1)], "SR": [("runs", "bf", 100), ("bballs", "wkts", 1)], "Econ": [("bruns", "bballs", 6)], "Balls/out": [("bf", "outs", 1)]}


@check("a table's averages and rates against its own runs, outs and balls", "pages players teams comps close", "")
def parts(look, got):
    for path, d in dicts(got):
        cols, rows, ps = d.get("cols"), d.get("rows"), d.get("parts")
        if isinstance(cols, list) and isinstance(rows, list) and isinstance(ps, list) and len(ps) == len(rows) and rows and isinstance(rows[0], list):
            for r, p in zip(rows, ps):
                if not isinstance(p, dict):
                    continue
                for c, v in zip(cols, r):
                    if c in RATES and isinstance(v, (str, int, float)):
                        ways = [per(p[a], p[b], k) for a, b, k in RATES[c] if isinstance(p.get(a), (int, float)) and isinstance(p.get(b), (int, float))]
                        if ways and v not in ("–", "", None):
                            look.eq(f"{path} {r[0]} {c} from its parts", any(close_to(v, w) for w in ways), True)
                    if c == "Runs" and isinstance(v, (int, str)) and v not in ("–", "") and ("runs" in p or "bruns" in p):         # (a bowler's runs aren't told: "–")
                        look.eq(f"{path} {r[0]} runs from its parts", any(close_to(v, p[k]) for k in ("runs", "bruns") if isinstance(p.get(k), (int, float))), True)
                    if c in ("Wkts", "Wickets") and isinstance(v, (int, str)) and "wkts" in p:
                        look.eq(f"{path} {r[0]} wickets from its parts", close_to(v, p["wkts"]) or v in ("–", ""), True)
                    if c in ("Inns", "Innings") and isinstance(v, (int, str)) and ("inns" in p or "binns" in p):
                        look.eq(f"{path} {r[0]} innings from its parts", any(close_to(v, p[k]) for k in ("inns", "binns") if isinstance(p.get(k), (int, float))) or v in ("–", ""), True)


@check("every record adds up", "pages players teams comps close", "")
def adds_up(look, got):
    """Wherever a record is given whole: played is won, lost, drawn, tied and without a result."""
    for path, d in dicts(got):
        k = Counter(x for x in ("played", "won", "lost") if isinstance(d.get(x), int) and not isinstance(d.get(x), bool))
        if len(k) == 3 and any(x in d for x in ("drawn", "tied", "no_result", "other")):
            rest = sum(d.get(x) or 0 for x in (("drawn", "tied", "no_result") if {"tied", "no_result"} <= set(d) else ("drawn", "tied", "no_result", "other")) if isinstance(d.get(x), int))      # ("other" is the ties and no-results again)
            look.eq(f"{path} adds up", d["won"] + d["lost"] + rest, d["played"]) if {"drawn", "tied", "no_result"} <= set(d) or "other" in d else look.eq(f"{path} isn't more than was played", d["won"] + d["lost"] + rest <= d["played"], True)
        c = d.get("cols")
        if isinstance(c, list) and isinstance(d.get("rows"), list) and d["rows"] and isinstance(d["rows"][0], list) and {"P", "W", "L"} <= set(c):
            for r in d["rows"]:
                q = dict(zip(c, r))
                n = lambda x: int(str(q.get(x, 0)).replace(",", "") or 0)      # noqa: E731
                tot = sum(n(x) for x in ("W", "L", "D", "T", "NR"))
                look.eq(f"{path} {r[0]} adds up", tot, n("P")) if "NR" in c or not BEFORE and tot > n("P") else look.eq(f"{path} {r[0]} isn't more than was played", tot <= n("P"), True)


@check("every sentence", "pages players matches teams comps close", "")
def sentences(look, got):
    """What is never right in a sentence, whatever the numbers are (words.py), on every answer there is."""
    import words
    seen = look.t.__dict__.setdefault("_read", set())
    for at, s in words.walk(got):
        if s in seen:
            continue
        seen.add(s)
        for name, _ in words.wrong(s):
            look.eq(f"{name} at {at}", s[:200], "")
        look.tally[look.name] += 1

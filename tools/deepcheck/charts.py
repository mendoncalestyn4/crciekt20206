"""charts.py HOME HARVEST [names...] [--before] [--most=N] [--part=K/N]: every figure of the picked charts counted again from the scorecards (deep checks 11 and 64), by code written apart from the site's: it reads the cards
through truth.py, follows what each chart says about itself, and is set beside every answer harvest.py kept (each side in each of its competitions, each player, each match, each way of
picking formats). Nothing here calls the site's sums; what it takes from the career is what no card says (truth.py).

A check is a function (Look, answer) that calls `look.eq(what, the page's, mine)` for every figure; what isn't the same is written down with the page's address."""

from __future__ import annotations

import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harvest import read as answers  # noqa: E402
from truth import read as read_truth  # noqa: E402

CHECKS: dict = {}
STAND_OF_NOBODY = "--before" in sys.argv        # (answers of the version of 24 December: a stand of 0 by nobody after a wicket with the last ball)


def check(name: str, kind: str, at: str):
    """A check of the answers of this kind (harvest.py's file, and the address's own path)."""
    def put(fn):
        CHECKS[name] = (kind, at, fn)
        return fn
    return put


class Look:
    """One answer being looked at."""

    def __init__(self, t, url: str, tally: Counter, wrong: list, name: str):
        self.t, self.url, self.tally, self.wrong, self.name = t, url, tally, wrong, name
        u = urlparse(url)
        self.path, self.q = u.path, {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}

    def games(self, got) -> list:
        """The matches an answer says it's about: the competitions ticked and the seasons picked, in the order played."""
        secs, seasons = set(got.get("ticked") or [got.get("section")]), set(got.get("picked_seasons") or [])
        if self.path == "/api/planner" and got.get("season") not in (None, "", "All seasons") and got.get("tab") != "XI lab":            # (the planner picks one; its lab is about the whole competition)
            seasons = {got["season"]}
        here = [m for m in self.t.matches if m.section in secs]
        if any("–" in s for s in seasons):              # ("2027–28": April to March, for competitions together)
            of = april(self.t, frozenset(secs))
            return [m for m in here if of[m.id] in seasons]
        return [m for m in here if not seasons or m.season in seasons]

    def eq(self, what: str, page, mine, by: float = 0) -> bool:
        self.tally[self.name] += 1
        ok = page == mine
        if not ok and isinstance(page, (int, float)) and isinstance(mine, (int, float)) and not isinstance(page, bool) and not isinstance(mine, bool):
            ok = abs(page - mine) <= max(by, 0.0051 if isinstance(mine, float) or isinstance(page, float) else 0)
        if not ok:
            self.wrong.append((self.name, self.url, what, page, mine))
        return ok

    def fair(self, what: str, page: str, mine: float | None) -> bool:
        """A figure against the usual as the page prints it: "+14%", and from two and a half times the usual on "6.4×" (a half may be rounded either way)."""
        if mine is None or not math.isfinite(mine) or abs(mine) < 149 or not str(page).endswith("×"):
            return self.text(what, str(page).rstrip("%"), mine, 0)
        return self.text(what, str(page)[:-1], 1 + mine / 100, 1) if mine >= 149.49 else self.eq(what, page, f"{mine:.0f}%")

    def text(self, what: str, page: str, mine: float | None, dec: int, unit: str = "") -> bool:
        """A figure as the page prints it ("24.0", "52%", "–"): mine to the same decimals (a half may be rounded either way)."""
        self.tally[self.name] += 1
        if mine is None or not math.isfinite(mine):
            ok = page in ("–", "", None)
        else:
            m = re.fullmatch(r"([+\-−]?[\d,]+(?:\.\d+)?)" + re.escape(unit), str(page))
            ok = str(page) == "0" and round(mine, dec) == 0 or bool(m) and abs(float(m[1].replace(",", "").replace("−", "-")) - mine) <= 0.5 * 10 ** -dec + 1e-9 and (len(m[1].split(".")[1]) if "." in m[1] else 0) == dec
        if not ok:
            self.wrong.append((self.name, self.url, what, page, None if mine is None else round(mine, dec + 3)))
        return ok


EVERY_SEASON = ("Month by month", "A side up close", "A player up close", "Milestones and records", "Upsets", "Fastest to", "Settling in", "Debut classes")      # (tabs that go by every season, or have a season of their own)
SEASONED = ("/api/stories", "/api/analytics", "/api/insights", "/api/compare")


def looking(t, url: str, got, tally: Counter, wrong: list, name: str) -> "Look":
    """An answer to look at. On the pages where a season picked is all there is to the page (SEASONED), the career it's looked at with is only those seasons' matches of the competitions ticked."""
    look = Look(t, url, tally, wrong, name)
    if look.path in SEASONED and got.get("ticked") and got.get("tab") not in EVERY_SEASON:
        s = got.get("picked_seasons") or [x for x in [got.get("season")] if isinstance(x, str) and x not in ("", "All seasons")]
        if s:
            look.t = t.view(got["ticked"], s)
    return look


def april(t, secs) -> dict:
    """{match: "2027–28"}: the April-to-March year of these competitions' matches, a series or a tournament whole in the year its middle match is in."""
    if not hasattr(t, "_april_of"):
        t._april_of = {}
    if secs not in t._april_of:
        c = t.career.matches
        sid = dict(zip(c.match_id.astype(str), c.series_id))
        whole = {}
        for m in t.matches:
            if m.section in secs:
                whole.setdefault(sid.get(m.id) or (m.event, m.season), []).append(m)
        out = {}
        for ms in whole.values():
            d = sorted(m.date for m in ms)[len(ms) // 2]
            y = d.year if d.month >= 4 else d.year - 1
            out.update({m.id: f"{y}–{(y + 1) % 100:02d}" for m in ms})
        t._april_of[secs] = out
    return t._april_of[secs]


def per(a, b, of=1.0):
    return a / b * of if b else None


def mean_of(vals):
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def on_top(names) -> str:
    """Everybody level, as a list names them: all of them up to three, how many from there on."""
    n = sorted(names)
    return f"{len(n)} players" if len(n) > 3 else ", ".join(n[:-1]) + " and " + n[-1] if len(n) > 1 else n[0]


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# ------------------------------------------------------------------ what a side did in these matches
class Side:
    """A side's own totals over some matches."""

    def __init__(self, team: str):
        self.team, self.c = team, Counter()
        self.first: list = []

    def add(self, m) -> None:
        c, t = self.c, self.team
        c["played"] += 1
        r = m.side(t)
        c["won"] += r == "W"
        c["lost"] += r == "L"
        c["drawn"] += r == "D"
        c["tied"] += r == "T"
        for x in m.inns:
            if x.team == t:
                c["runs"] += x.runs
                c["lost_wkts"] += x.wkts
                c["faced"] += x.balls
                for b in x.bat:
                    if b.batted:
                        c["bat"] += b.runs
                        c["bdry"] += 4 * b.fours + 6 * b.sixes
                        c["sixes"] += b.sixes
                        c["top3"] += b.runs if b.pos <= 3 else 0
                if x.no == 1 and m.how != "no result" and not m.rain:
                    c["first"] += x.runs
                    c["first_n"] += 1
            else:
                c["given"] += x.runs
                c["taken"] += x.wkts
                c["bowled"] += x.balls
                c["extras"] += x.extras or 0
                for b in x.bat:
                    if b.batted and b.out:
                        c["outs"] += 1
                        k = b.how.lower()
                        c["bl"] += k.startswith("b ") or k.startswith("lbw")
                        c["ct"] += k.startswith("c ") or k.startswith("c&b") or k.startswith("c & b")

    def measures(self) -> dict:
        c = self.c
        with_result = c["played"] if STAND_OF_NOBODY else c["won"] + c["lost"] + c["drawn"]         # (a tie or no result is neither won nor lost; until 25 December they counted as not won here)
        return {"win_pct": (per(c["won"], with_result, 100), with_result), "rpw_for": (per(c["runs"], c["lost_wkts"]), c["lost_wkts"]), "rr_for": (per(c["runs"], c["faced"], 6), c["faced"]),
                "first_innings_avg": (per(c["first"], c["first_n"]), c["first_n"]), "rpw_against": (per(c["given"], c["taken"]), c["taken"]), "rr_against": (per(c["given"], c["bowled"], 6), c["bowled"]),
                "wkts_per_match": (per(c["taken"], c["played"]), c["played"])}

    def style(self) -> dict:
        c = self.c
        return {"sixes_per_match": (per(c["sixes"], c["played"]), c["played"]), "boundary_pct": (per(c["bdry"], c["bat"], 100), c["bat"]), "run_rate": (per(c["runs"], c["faced"], 6), c["faced"]),
                "top3_pct": (per(c["top3"], c["bat"], 100), c["bat"]), "bowled_lbw_pct": (per(c["bl"], c["outs"], 100), c["outs"]), "wkts_per_match": (per(c["taken"], c["played"]), c["played"]),
                "economy": (per(c["given"], c["bowled"], 6), c["bowled"]), "caught_pct": (per(c["ct"], c["outs"], 100), c["outs"])}


MORE = {"win_pct": 1, "rpw_for": 1, "rr_for": 1, "first_innings_avg": 1, "rpw_against": -1, "rr_against": -1, "wkts_per_match": 1}
DEC = {"win_pct": (0, "%"), "rpw_for": (1, ""), "rr_for": (2, ""), "first_innings_avg": (0, ""), "rpw_against": (1, ""), "rr_against": (2, ""), "wkts_per_match": (1, ""), "sixes_per_match": (1, ""),
       "boundary_pct": (0, "%"), "run_rate": (2, ""), "top3_pct": (0, "%"), "bowled_lbw_pct": (0, "%"), "economy": (2, ""), "caught_pct": (0, "%")}

def sides_in(t, section: str) -> dict:
    """{side: its totals} in a whole competition (kept with the career itself: a program that looks at several, one after another, once gave the next the last one's)."""
    kept = t.__dict__.setdefault("_sides", {})
    if section not in kept:
        out: dict = {}
        for m in t.pick(section=section):
            for s in m.teams:
                if t.counts(m, s):
                    out.setdefault(s, Side(s)).add(m)
        kept[section] = out
    return kept[section]


def against(t, secs: list[str], key: str, which: str) -> dict:
    """{side: (its figure, the average side's from the same games, % better)}: each competition against its own average side, added up by what the figure is out of."""
    got = defaultdict(list)
    for s in secs:
        v = {q: getattr(x, which)()[key] for q, x in sides_in(t, s).items()}
        v = {q: (a, n) for q, (a, n) in v.items() if a is not None}
        if not v:
            continue
        avg = sum(a for a, _ in v.values()) / len(v)
        for q, (a, n) in v.items():
            if n > 0:
                got[q].append((a, avg, n))
    out = {}
    for q, g in got.items():
        n = sum(x[2] for x in g)
        a, u = sum(x[0] * x[2] for x in g) / n, sum(x[1] * x[2] for x in g) / n
        if u:
            out[q] = (a, u, (a - u) / abs(u) * 100 * MORE.get(key, 1))
    return out


def place(vals: dict, who: str, high: bool = True) -> int:
    mine = vals[who]
    return 1 + sum((v > mine + 1e-9) if high else (v < mine - 1e-9) for v in vals.values())


def third(p: int, of: int) -> str:
    k = max(1, round(of / 3))
    return "" if of < 2 else "strong" if p <= k else "weak" if p > of - k else "middle"


def overview(look, got):
    """The Overview of a team, when it has one: (body, team, competitions)."""
    pg = got.get("page") or {}
    if look.path != "/api/team" or pg.get("tab") != "Overview" or not pg.get("body"):
        return None
    look.t = picked(look.t, pg)
    return pg["body"], pg["team"], pg["ticked"]


def picked(t, pg):
    """The career as a page with a season and a ground picked sees it."""
    return (t.of or t).view(pg["ticked"], [] if pg["season"] in ("", "All seasons") else [pg["season"]], "" if pg["venue"] in ("", "all") else pg["venue"])


def everywhere(t, pg):
    """The same, whatever ground is picked."""
    return (t.of or t).view(pg["ticked"], [] if pg["season"] in ("", "All seasons") else [pg["season"]])


@check("33 against the average side", "pages teams", "")
def c33(look, got):
    o = overview(look, got)
    if not o or not o[0].get("vs_average") or not o[0]["vs_average"].get("rows"):
        return
    b, team, secs = o
    d = b["vs_average"]
    a = lvl = mine_won = 0
    look.eq("sides", d["sides"], len({x for s in secs for x in sides_in(look.t, s)}))
    pcts = {}
    for r in d["rows"]:
        k, (dec, unit) = r["id"], DEC[r["id"]]
        v = against(look.t, secs, k, "measures")
        me = v[team]
        pcts[k] = me[2]
        look.text(k + " mine", r["mine"], me[0], dec, unit)
        look.text(k + " usual", r["usual"], me[1], dec, unit)
        look.eq(k + " pct", r["pct"], me[2])
        p = place({q: round(x[2], 9) for q, x in v.items()}, team)
        look.eq(k + " place", (r["place"], r["of"], r["zone"]), (p, len(v), third(p, len(v))))
        look.eq(k + " above", r["above"], sum(round(x[2], 9) > 0 for x in v.values()))
        w = "" if abs(me[2]) < 1.5 else "mine" if me[2] > 0 else "usual"
        look.eq(k + " won", r["won"], w)
        v_ = re.match(r"(\d+)% (better|worse)$", r["says"])
        if t_ := re.match(r"([\d,.]+) times as good$", r["says"]):            # (from two and a half times on, as everywhere)
            look.eq(k + " so many times", abs(float(t_[1].replace(",", "")) - 1 - me[2] / 100) <= 0.05 + 1e-6 and float(t_[1].replace(",", "")) >= 2.5, True)
            v_, r = None, {**r, "says": "better"}
        look.eq(k + " says", r["says"] if not v_ or abs(int(v_[1]) - abs(me[2])) > 0.5 + 1e-6 or abs(me[2]) < 1.5 else v_[2], "level" if abs(me[2]) < 1.5 else "better" if me[2] > 0 else "worse")
        a, mine_won, lvl = a + (w == "usual"), mine_won + (w == "mine"), lvl + (w == "")
        best = max(v.values(), key=lambda x: x[2])[2]
        look.eq(k + " best side", round(v[r["best"]["team"]][2], 6), round(best, 6))
        look.eq(k + " how many sides", len(r["sides"]), len(v))
        for q, txt in r["sides"]:
            if len(secs) == 1:
                look.text(f"{k} {q}", txt, v[q][0], dec, unit)
            else:
                # (one exactly half way between two whole ones is right as either)
                n_ = float(txt.rstrip("%").replace("−", "-").replace(",", "")) if re.match(r"[+−]?[\d,]+%$", txt) else None
                if t_ := re.match(r"([\d,.]+)×$", txt):                      # (from two and a half times the usual on)
                    n_ = v[q][2] if abs(float(t_[1].replace(",", "")) - 1 - v[q][2] / 100) <= 0.05 + 1e-6 and round(v[q][2]) >= 150 else None
                look.eq(f"{k} {q}", txt if n_ is None or abs(n_ - v[q][2]) > 0.5 + 1e-6 else "as counted", "as counted" if n_ is not None else round(v[q][2]))
    look.eq("score", d["score"], [mine_won, a, lvl])
    for f in d["formats"]:
        s = f["section"]
        look.eq(s + " matches", f["matches"], sides_in(look.t, s)[team].c["played"])
        for k, c in f["cells"].items():
            v = against(look.t, [s], k, "measures")
            p = place({q: round(x[2], 9) for q, x in v.items()}, team)
            look.text(f"{s} {k}", c["text"], v[team][0], *DEC[k])
            look.eq(f"{s} {k} pct", c["pct"], v[team][2])
            look.eq(f"{s} {k} place", (c["place"], c["of"], c["zone"]), (p, len(v), third(p, len(v))))
    look.eq("tickets", sorted((x["section"], x["label"], x["place"], x["of"], x["zone"]) for x in d["tickets"]),
            sorted((f["section"], next(r["label"] for r in d["rows"] if r["id"] == k), c["place"], c["of"], c["zone"]) for f in d["formats"] for k, c in f["cells"].items()))


@check("37 how they play", "pages teams", "")
def c37(look, got):
    o = overview(look, got)
    if not o or not (o[0].get("how_they_play") or {}).get("ways"):
        return
    b, team, secs = o
    d = b["how_they_play"]
    if d["every"]:                    # (it says it goes by every game, wherever it was)
        look.t = everywhere(look.t, got["page"])

    def ways(rows, ss, where):
        for r in rows:
            k = r["id"]
            v = against(look.t, ss, k, "style")
            me = v[team]
            look.text(f"{where}{k} mine", r["mine"], me[0], *DEC[k])
            look.text(f"{where}{k} usual", r["usual"], me[1], *DEC[k])
            look.eq(f"{where}{k} pct", r["pct"], me[2])
            xs = [x[2] for x in v.values()]
            mean = sum(xs) / len(xs)
            sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / len(xs))
            z = me[2] / sd if sd > 1e-9 else 0.0
            z = 0.0 if abs(z) < 1e-9 else z
            look.eq(f"{where}{k} plain", r["plain"], abs(z) < 0.5)
            p = place({q: round(x[2], 9) for q, x in v.items()}, team, z > 0)
            look.eq(f"{where}{k} place", r["place"], f"{'the' if p == 1 else ordinal(p)} {'most' if z > 0 else 'fewest'} of {len(v)}")
    ways(d["ways"], secs, "")
    look.eq("matches", d["matches"], sum(sides_in(look.t, s)[team].c["played"] for s in secs if team in sides_in(look.t, s)))
    for f in d.get("formats") or []:
        ways(f["ways"] + f["rest"], [f["section"]], f["section"] + " ")
        look.eq(f["section"] + " matches", f["matches"], sides_in(look.t, f["section"])[team].c["played"])


def mine_in(t, secs, team):
    return [m for m in t.matches if m.section in secs and team in m.teams and t.counts(m, team)]


BIG, GOOD, HAUL = {"t20": 50, "one": 100, "multi": 100}, {"t20": 30, "one": 50, "multi": 50}, {"t20": 4, "one": 5, "multi": 5}


@check("21E the honours board", "pages teams", "")
def c21(look, got):
    if look.path == "/api/myteam":
        d, team = ((got.get("block") or {}).get("honours")), got.get("team")
        return
    o = overview(look, got)
    if not o or not o[0].get("honours"):
        return
    b, team, secs = o
    d = b["honours"]
    ms = mine_in(look.t, secs, team)
    bat, bowl = defaultdict(list), defaultdict(list)
    for m in ms:
        if m.no_ball():
            continue
        for x in m.listed:
            for p in x.bat:
                if x.team == team and p.batted:
                    bat[p.player].append((p, m))
            for w in x.bowl:
                if w.team == team and w.balls:
                    bowl[w.player].append((w, m))
    runs, wk = sum(p.runs for v in bat.values() for p, _ in v), sum(w.wkts for v in bowl.values() for w, _ in v)

    def order(v, avg):
        return sorted(v, key=lambda x: (-x[1], avg(x), x[0]))
    tb = [(n, sum(p.runs for p, _ in v), sum(p.out for p, _ in v)) for n, v in bat.items()]
    tb = order([x for x in tb if x[1] > 0], lambda x: -(x[1] / x[2]) if x[2] else math.inf)[:6]
    tw = [(n, sum(w.wkts for w, _ in v), sum(w.runs for w, _ in v)) for n, v in bowl.items()]
    tw = order([x for x in tw if x[1] > 0], lambda x: x[2] / x[1])[:6]
    look.eq("who, with the bat", [r["player"] for r in d["bat"]], [x[0] for x in tb])
    look.eq("who, with the ball", [r["player"] for r in d["bowl"]], [x[0] for x in tw])
    for r in d["bat"]:
        v = bat[r["player"]]
        rs, outs, balls = sum(p.runs for p, _ in v), sum(p.out for p, _ in v), sum(p.balls for p, _ in v)
        look.eq(r["player"] + " runs", (r["runs"], r["innings"]), (rs, len(v)))
        look.eq(r["player"] + " average", r["average"], per(rs, outs))
        look.eq(r["player"] + " rate", r["rate"], per(rs, balls, 100))
        look.eq(r["player"] + " big", r["big"], sum(p.runs >= BIG[m.kind] for p, m in v))
        look.eq(r["player"] + " last five", r["last"], [[p.runs, not p.out, 2 if p.runs >= BIG[m.kind] else 1 if p.runs >= GOOD[m.kind] else 0] for p, m in v[-5:]])
    for r in d["bowl"]:
        v = bowl[r["player"]]
        rs, wks, balls = sum(w.runs for w, _ in v), sum(w.wkts for w, _ in v), sum(w.balls for w, _ in v)
        look.eq(r["player"] + " wickets", (r["wickets"], r["innings"]), (wks, len(v)))
        look.eq(r["player"] + " average", r["average"], per(rs, wks))
        look.eq(r["player"] + " economy", r["rate"], per(rs, balls, 6))
        look.eq(r["player"] + " big", r["big"], sum(w.wkts >= HAUL[m.kind] for w, m in v))
        look.eq(r["player"] + " last five", r["last"], [[w.wkts, False, 2 if w.wkts >= HAUL[m.kind] else 1 if w.wkts >= 3 else 0] for w, m in v[-5:]])
    if len(d["bat"]) and len(d["bowl"]):
        a, w = d["bat"][0], d["bowl"][0]
        s = lambda n, one: f"{n:,} {one}" + ("" if n == 1 else "s")      # noqa: E731
        look.eq("best line", d["best"], f"{a['player']}, {s(a['runs'], 'run')} ({a['runs'] / runs * 100:.0f}% of the team's); {w['player']}, {s(w['wickets'], 'wicket')} ({w['wickets'] / wk * 100:.0f}%)")


def stands_of(x) -> list[tuple[int, int, bool]]:
    """(wicket, runs, unbroken) of an innings' stands, by its falls and total; none when it never began, or the falls don't add up to those out."""
    if not (x.balls or x.runs or x.wkts):
        return []
    fall = [s for _, s in x.falls]
    out, last = [], 0
    for k, s in enumerate(fall, start=1):
        out.append((k, s - last, False))
        last = s
    if not x.all_out and len(fall) < 10 and (x.runs > last or (STAND_OF_NOBODY or sum(b.how.lower().startswith("not out") for b in x.bat) >= 2)):
        out.append((len(fall) + 1, x.runs - last, True))
    return out


@check("35E stand by stand", "pages teams", "")
def c35(look, got):
    o = overview(look, got)
    if not o or not (o[0].get("stands") or {}).get("rows"):
        return
    b, team, secs = o
    d = b["stands"]
    mine, usual = defaultdict(list), defaultdict(list)
    for s in secs:
        every = _stands(look.t, s)
        u = {w: sum(r for _, r, _ in v) / len(v) for w, v in every.items() if v}
        own = {w: [x for x in v if x[0] == team] for w, v in every.items()}
        for w, v in own.items():
            mine[w] += v
            if v:
                usual[w].append((u[w], len(v)))
    tot = us = 0
    for r in d["rows"]:
        w = r["wicket"]
        v = mine[w]
        avg = sum(x[1] for x in v) / len(v)
        u = sum(a * k for a, k in usual[w]) / sum(k for _, k in usual[w])
        look.eq(f"wicket {w} average", r["average"], avg)
        look.eq(f"wicket {w} usual", r["usual"], u)
        look.eq(f"wicket {w} stands", r["stands"], len(v))
        look.eq(f"wicket {w} judged only by three or more", bool(r["tone"]) and len(v) < 3, False)
        top = max(v, key=lambda x: (x[1], x[2]))
        look.eq(f"wicket {w} best", r["best"], f"{top[1]}{'*' if top[2] else ''}")
        look.eq(f"wicket {w} gap", r["gap"], round(avg) - round(u))
        tot, us = tot + avg, us + u
    look.eq("every wicket there was a stand for", [r["wicket"] for r in d["rows"]], sorted(w for w in mine if mine[w]))
    look.eq("total", d["total"], tot, by=0.5001)            # (a sum that ends in a half may be rounded either way)
    look.eq("total usual", d["usual"], us, by=0.5001)


def _stands(t, section: str) -> dict:
    """{wicket: [(side, runs, unbroken)]} in a whole competition."""
    kept = t.__dict__.setdefault("_stands", {})
    if section not in kept:
        out = defaultdict(list)
        for m in t.pick(section=section):
            for x in m.inns:
                if t.counts(m, x.team):
                    for w, r, n in stands_of(x):
                        out[w].append((x.team, r, n))
        kept[section] = out
    return kept[section]


@check("36F who did the work", "pages teams", "")
def c36(look, got):
    o = overview(look, got)
    if not o or not (o[0].get("contribution") or {}).get("rows"):
        return
    from truth import played_by
    b, team, secs = o
    d = b["contribution"]
    share, games = defaultdict(float), 0
    runs, wk, played = Counter(), Counter(), Counter()
    for s in secs:
        cost_r = cost_w = 0
        for m in look.t.pick(section=s):
            for x in m.inns:
                cost_r, cost_w = cost_r + x.runs, cost_w + x.wkts
        ms = [m for m in mine_in(look.t, [s], team)]
        r_, w_ = Counter(), Counter()
        n = 0
        for m in ms:
            who = played_by(m).get(team, set())
            n += bool(who) and not m.no_ball()
            for p in who:
                played[p] += 1
            if m.no_ball():
                continue
            for x in m.listed:
                for p in x.bat:
                    if x.team == team and p.batted:
                        r_[p.player] += p.runs
                for w in x.bowl:
                    if w.team == team:
                        w_[w.player] += w.wkts
        runs.update(r_)
        wk.update(w_)
        if not ms or not cost_w:
            continue
        cost = cost_r / cost_w
        val = {p: r_[p] + w_[p] * cost for p in {*r_, *w_}}
        whole = sum(val.values())
        if not whole:
            continue
        games += n
        for p, v in val.items():
            share[p] += v / whole * n
    rows = {r["player"]: r for r in d["rows"]}
    done, last = 0.0, 1e9
    for r in d["rows"]:
        p = r["player"]
        look.eq(f"{p} share", r["share"], share[p] / games * 100, 0.006)
        look.eq(f"{p} matches", r["matches"], played[p])
        look.eq(f"{p} shelf", r["shelf"], "carried" if done < 100 / 3 - 1e-6 else "helped" if done < 90 - 1e-6 else "seen")
        look.eq(f"{p} in order", r["share"] <= last + 1e-6, True)
        done, last = done + share[p] / games * 100, r["share"]
        said = r["did"].split(" · ")
        for q in said:
            num, word = q.replace(",", "").split(" ")
            look.eq(f"{p} did", int(num), (runs if word.startswith("run") else wk)[p])
    look.eq("everybody is there", len(rows), len(played))
    look.eq("the shares are all of it", round(sum(r["share"] for r in d["rows"])), 100)
    tr, tw = sum(runs.values()), sum(wk.values())
    look.eq("the side's runs and wickets", (d["team_runs"], d["team_wickets"]), (tr, tw))
    for r in d["shares"]:
        p = r["player"]
        look.eq(f"{p} runs and wickets", (r["runs"], r["wickets"], r["matches"]), (runs[p], wk[p], played[p]))
        look.eq(f"{p} run share", r["run_share"], per(runs[p], tr, 100) or 0.0, 0.0501)
        look.eq(f"{p} wicket share", r["wicket_share"], per(wk[p], tw, 100) or 0.0, 0.0501)


@check("18C home against away", "pages teams", "")
def c18(look, got):
    spots = []
    if look.path == "/api/team":
        o = overview(look, got)
        if o and o[0].get("venues"):
            spots.append((o[0]["venues"], o[1], mine_in(look.t, o[2], o[1])))
    for d, team, ms in spots:
        def tally(xs):
            c = Counter(m.side(team) for m in xs)
            return dict(played=len(xs), won=c["W"], lost=c["L"], drawn=c["D"], other=len(xs) - c["W"] - c["L"] - c["D"])
        for w in ("home", "away", "neutral"):
            look.eq(w, {k: d[w][k] for k in ("played", "won", "lost", "drawn", "other")}, tally([m for m in ms if m.where(team) == w]))
        for r in d["rows"]:
            for w in ("home", "away", "neutral"):
                if r.get(w):
                    look.eq(f"{r['section']} {w}", {k: r[w][k] for k in ("played", "won", "lost", "drawn", "other")}, tally([m for m in ms if m.section == r["section"] and m.where(team) == w]))
        look.eq("every competition has its row", sum((r.get(w) or {}).get("played", 0) for r in d["rows"] for w in ("home", "away", "neutral")), len(ms))
        for h in d["hosts"]:
            if h["venue"] == "neutral":
                xs = [m for m in ms if m.where(team) == "neutral"]
                look.eq("neutral grounds", sum(q["played"] for q in d["hosts"] if q["venue"] == "neutral"), len(xs))
            else:
                xs = [m for m in ms if not m.neutral and m.home == h["host"]]
                look.eq(f"in {h['host']}", {k: h[k] for k in ("played", "won", "lost", "drawn", "other")}, tally(xs))
                look.eq(f"in {h['host']}, one by one", [("T" if o == "NR" else o) for o in h["outcomes"]], [("T" if m.side(team) == "N" else m.side(team)) for m in xs])


@check("the record at the top", "pages teams", "")
def chead(look, got):
    pg = got.get("page") or {}
    h = pg.get("head") or {}
    if look.path != "/api/team" or h.get("none") or not h.get("kpis"):
        return
    look.t = picked(look.t, pg)
    team, ms = pg["team"], mine_in(look.t, pg["ticked"], pg["team"])
    c = Counter(m.side(team) for m in ms)
    k = {x["k"]: x["v"] for x in h["kpis"]}
    look.eq("played", k["Played"], str(len(ms)))
    look.eq("won and lost", k["Won–Lost"], f"{c['W']}–{c['L']}")
    look.text("win %", k["Win %"], per(c["W"], len(ms) if STAND_OF_NOBODY else c["W"] + c["L"] + c["D"], 100), 0, "%")
    if "Drawn" in k:
        look.eq("drawn", k["Drawn"], str(c["D"]))
    run = best_w = best_l = 0
    last = ""
    for m in ms:
        o = m.side(team)
        if o == "N":                 # (nobody won and nobody lost: it neither ends a run nor adds to one)
            continue
        run = run + 1 if o == last else 1
        last = o
        best_w, best_l = max(best_w, run if o == "W" else 0), max(best_l, run if o == "L" else 0)
    look.eq("the longest runs", h["runs"], f"Longest winning run: {best_w} · longest losing run: {best_l}")


@check("the overview's other pieces", "pages teams", "")
def crest(look, got):
    o = overview(look, got)
    if not o:
        return
    b, team, secs = o
    ms = mine_in(look.t, secs, team)
    s = b.get("streaks")
    if s and s.get("results"):
        look.eq("every match in the order played", [r["id"] for r in s["results"]], [m.id for m in ms])
        for r, m in zip(s["results"], ms):
            look.eq(f"{m.id} how it went", r["outcome"].replace("NR", "N"), m.side(team))
            look.eq(f"{m.id} day and side", (r["date"], r["opp"], r["venue"]), (f"{m.date:%Y-%m-%d}", m.other(team), m.where(team)))
            say = lambda q: " & ".join(f"{x.runs:,}" + ("" if x.all_out else f"/{x.wkts}") for x in m.inns if x.team == q)      # noqa: E731
            look.eq(f"{m.id} scores", (r["us"].replace("d", ""), r["them"].replace("d", "")), (say(team), say(m.other(team))))
        for q in s["streaks"]:
            outs = [x["outcome"] for x in s["results"][q["start"]: q["end"] + 1] if x["outcome"] != "NR"]
            look.eq("a run is of one kind", (set(outs), len(outs)), ({q["o"]}, q["n"]))
    st = b.get("strength")
    if st and st.get("groups"):
        look.eq("every match is against somebody stronger, weaker or level", sum(g["played"] for g in st["groups"]) <= len(ms), True)
        for g in st["groups"]:
            look.eq(f"{g['key']} adds up", g["won"] + g["lost"] + g["drawn"] + g["other"], g["played"])
            if g["sides"]:
                look.eq(f"{g['key']} by side", (sum(q["played"] for q in g["sides"]), sum(q["won"] for q in g["sides"])), (g["played"], g["won"]))
                look.eq(f"{g['key']} by side, to expect", sum(q["expect"] for q in g["sides"]), g["expect"], 0.006 * len(g["sides"]) + 0.006)
            if g["by"]:
                look.eq(f"{g['key']} by format", (sum(q["played"] for q in g["by"]), sum(q["won"] for q in g["by"])), (g["played"], g["won"]))


# ------------------------------------------------------------------ the run
def every_check() -> dict:
    """All of them, whichever file they're in: {name: (kinds of answer, address, the check)}."""
    import charts_ahead  # noqa: F401
    import charts_analytics  # noqa: F401
    import charts_review  # noqa: F401
    import charts_scout  # noqa: F401
    import charts_before  # noqa: F401
    import charts_stands  # noqa: F401
    import charts_left  # noqa: F401
    import charts_elevens  # noqa: F401
    import charts_close  # noqa: F401
    import charts_deepbat  # noqa: F401
    import charts_compare  # noqa: F401
    import charts_each  # noqa: F401
    import charts_fixtures  # noqa: F401
    import charts_comps  # noqa: F401
    import charts_insights  # noqa: F401
    import charts_leaders  # noqa: F401
    import charts_luck  # noqa: F401
    import charts_marks  # noqa: F401
    import charts_matches  # noqa: F401
    import charts_more  # noqa: F401
    import charts_several  # noqa: F401
    import charts_myteam  # noqa: F401
    import charts_player2  # noqa: F401
    import charts_players  # noqa: F401
    import charts_preview  # noqa: F401
    import charts_rest  # noqa: F401
    import charts_rest2  # noqa: F401
    import charts_rest3  # noqa: F401
    import charts_season  # noqa: F401
    import charts_shapes  # noqa: F401
    import charts_statby  # noqa: F401
    import charts_stories  # noqa: F401
    import charts_story  # noqa: F401
    import charts_teams  # noqa: F401
    import charts_teamtabs  # noqa: F401
    import charts_derived  # noqa: F401
    import charts_teamrest  # noqa: F401
    import charts_recordrest  # noqa: F401
    import charts_told  # noqa: F401
    import charts_whole  # noqa: F401
    import charts_worth  # noqa: F401
    import charts_unread  # noqa: F401
    import charts_picks30  # noqa: F401
    import charts_cups  # noqa: F401
    import charts_oppo  # noqa: F401
    import charts_winners  # noqa: F401
    import charts_boxes  # noqa: F401
    import charts_toss  # noqa: F401
    return CHECKS


def one(t, url: str, got, tally: Counter, wrong: list) -> None:
    """Every check that knows this page, on one answer of it, whatever was picked (clicks.py). A check that falls over is a finding too."""
    if not isinstance(got, dict):
        return
    path = urlparse(url).path
    for n, (_, at, fn) in CHECKS.items():
        if at and not path.startswith(at.split("?")[0]):
            continue
        try:
            fn(looking(t, url, got, tally, wrong, n), got)
        except Exception as e:      # noqa: BLE001
            import traceback
            wrong.append((n, url, "couldn't look", f"{type(e).__name__}: {e}", " / ".join(x.strip() for x in traceback.format_exc().splitlines()[-5:-1])))


def main() -> None:
    every_check()
    home, folder, only = sys.argv[1], sys.argv[2], [x for x in sys.argv[3:] if not x.startswith("--")]
    said = dict(x[2:].split("=") for x in sys.argv[3:] if "=" in x)
    most = int(said.get("most", 0))                                     # (only the first of each kind)
    part, of = map(int, said.get("part", "0/1").split("/"))             # (--part=0/3, 1/3, 2/3: the same visit looked at by three at once)
    t0 = time.time()
    t = read_truth(home)
    names = [n for n in CHECKS if not only or any(n.startswith(x) for x in only)]
    tally, wrong, crashed, pages = Counter(), [], Counter(), Counter()
    kinds = sorted({k for n in names for k in CHECKS[n][0].split()})
    for kind in kinds:
        if not (Path(folder) / f"{kind}.jsonl.gz").is_file():
            continue
        for k, (url, status, got) in enumerate(answers(folder, kind)):
            if most and k >= most:
                break
            if k % of != part:
                continue
            if status != 200 or not isinstance(got, dict):
                continue
            for n in names:
                if kind in CHECKS[n][0].split():
                    was = tally[n]
                    try:
                        CHECKS[n][2](looking(t, url, got, tally, wrong, n), got)
                    except Exception as e:      # noqa: BLE001
                        crashed[n] += 1
                        if crashed[n] <= 3:
                            import traceback
                            print("couldn't look:", n, url, type(e).__name__, e, traceback.format_exc().splitlines()[-3].strip(), flush=True)
                    pages[n] += tally[n] > was
    by = Counter(w[0] for w in wrong)
    for n in names:
        print(f"{n}: {tally[n]:,} figures on {pages[n]:,} pages, {by[n]} different" + (f", {crashed[n]} pages it couldn't look at" if crashed[n] else ""))
    print(f"{time.time() - t0:.0f} s")
    seen = Counter()
    for w in wrong:
        k = (w[0], re.sub(r"[\d.]+", "#", re.sub(r"^.* (?=\w+$)", "… ", str(w[2]))))
        seen[k] += 1
        if seen[k] <= 4:
            print("  ", *map(lambda q: str(q)[:260], w), sep=" | ")
    Path(folder, "wrong.json" if of == 1 else f"wrong{part}.json").write_text(json.dumps([list(map(str, w)) for w in wrong], ensure_ascii=False, indent=0), encoding="utf-8")


if __name__ == "__main__":
    sys.modules["charts"] = sys.modules["__main__"]         # (the other files of checks put theirs in the same list)
    main()

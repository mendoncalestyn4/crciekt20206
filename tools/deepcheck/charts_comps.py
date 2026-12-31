"""The competitions' pages counted again (see charts.py): every league table (the points by the rule its own note gives, net run rate, wins batting first and chasing, the last five, home and
away, the places moved), the knock-outs and the champion, every series, the World Test Championship, the list of competitions, and the tournament at a glance (the awards, the teams, the
batters, the bowlers, the pairs). The rules are read off the page's own notes; nothing here calls the site's sums."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from ccstats.stats import two_of
from charts import check, mean_of, on_top, per, stands_of
from truth import BEFORE, played_by, together, worth

QUOTA = {"T20": 120, "T20I": 120, "The Hundred": 100, "ODI": 300, "List A": 300}
NAMED = ("", "Group")
WTC = {"Australia", "Bangladesh", "England", "India", "New Zealand", "Pakistan", "South Africa", "Sri Lanka", "West Indies"}


def here(look, got) -> list | None:
    """The matches of the competition and season on the page, the first played first by date (as a league table takes them)."""
    if look.path != "/api/competition" or not got.get("event"):
        return None
    ms = [m for m in look.t.matches if m.event == got["event"] and m.season == got["season"]]
    return sorted(ms, key=lambda m: (m.date, m.id))


def got_(m, team: str) -> str:
    """W, L, D, T or N as a table of a competition counts it: a one-day or T20 tie settled by a super over is a win for the side that won it."""
    if m.kind != "multi" and m.how == "tie" and m.tiebreak:
        return "W" if m.tiebreak == team else "L"
    return m.side(team)


def for_rate(m) -> dict:
    """{side: (runs, balls) as net run rate counts them}: every over for a side bowled out (in a game cut by rain those it was allowed), nothing for a game without a result, and in one the rain
    rule settled the par score for the side batting first."""
    if m.how == "no result" or not m.inns:
        return {}
    quota = QUOTA[m.format]

    def stopped(x):
        return not x.all_out and x.balls < quota and not (x.last and m.how == "win" and m.winner == x.team)

    def overs(x):
        if not x.all_out:
            return x.balls
        if not m.rain:
            return quota
        for y in m.inns:
            if y is not x and stopped(y):
                return y.balls
        most = max((w.balls for w in x.bowl), default=0)
        return max(x.balls, min(quota, 5 * most)) if most else quota
    out = {x.team: (x.runs, overs(x)) for x in m.inns}
    if len(m.inns) == 2 and m.how == "win" and m.by == "runs" and m.margin:
        a, b = m.inns
        plain = a.runs - b.runs if m.winner == a.team else b.runs - a.runs
        if m.rain and plain != m.margin:                  # (won by so many by the rain rule: the par score is the other side's runs and the margin)
            out[a.team] = (b.runs + m.margin if m.winner == a.team else b.runs - m.margin, overs(b))
    return out


def net_rate(ms, team) -> float:
    f, a = [0, 0], [0, 0]
    for m in ms:
        r = for_rate(m)
        for t, (runs, balls) in r.items():
            box = f if t == team else a
            box[0], box[1] = box[0] + runs, box[1] + balls
    return (f[0] / max(f[1], 1) - a[0] / max(a[1], 1)) * 6


def lead(m) -> str:
    """The side ahead on first innings: the second side once it has passed the first's total, the first once the other's innings is over."""
    first = [x for x in m.inns if x.nth == 1]
    if len(first) < 2:
        return ""
    a, b = first[:2]
    return b.team if b.runs > a.runs else a.team if a.runs > b.runs and (b.all_out or b.declared) else ""


def points_by(note: str):
    """What a match is worth to a side, by the table's own words; None where the table has no points."""
    n = lambda pat: (int(g[1]) if (g := re.search(pat, note)) else None)      # noqa: E731
    win = n(r"(\d+) points for a win")
    if win is None:
        return None
    if "first-innings lead" in note:
        big, ahead, behind, tie, none = n(r"\((\d+) for a win by an innings"), n(r"(\d+) for a draw with"), n(r"(\d+) for a draw without"), n(r"(\d+) for a tie"), n(r"(\d+) for no result")
        return lambda m, t: {"W": big if m.innings_win or (m.by == "wickets" and m.margin == 10) else win, "L": 0, "T": tie, "N": none, "D": ahead if lead(m) == t else behind}[m.side(t)]
    if "for a draw or a tie" in note:
        half = n(r"(\d+) for a draw or a tie")
        return lambda m, t: {"W": win, "L": 0, "T": half, "N": half, "D": half}[m.side(t)]
    one = n(r"(\d+) for a tie or no result")
    return lambda m, t: {"W": win, "L": 0, "T": one, "N": one, "D": 0}[got_(m, t)]


def runs_wkts(ms, team) -> tuple:
    f, a = [0, 0, 0], [0, 0, 0]
    for m in ms:
        for x in m.inns:
            box = f if x.team == team else a
            for k, v in enumerate((x.runs, x.wkts, x.balls)):
                box[k] += v
    return f, a


def standing(ms, teams, pts, white: bool, bilateral: bool, brought=()) -> list:
    """The teams in the table's order: points, wins, net run rate (white ball), fewest defeats, then by name."""
    def key(t):
        mine = [m for m in ms if t in m.teams]
        c = Counter(got_(m, t) for m in mine)
        rate = -net_rate([m for m in mine if m.id not in brought], t) if white else 0
        after = (rate, c["L"]) if BEFORE or not bilateral else (c["L"], rate)      # (until 25 December a list of records went by the rate before the defeats)
        return (-(sum(pts(m, t) for m in mine) if pts else 0), -c["W"], *after, t)
    return sorted(teams, key=key)


def super_(stage) -> bool:
    return str(stage).lower().startswith("super")


def games_in(games: list, label: str, teams) -> tuple[list, list]:
    """What one table of a tournament with a second group stage counts: (its own stage's games, the games its sides brought along). A Super Six's sides bring those against the
    others of their group who came through."""
    own = [m for m in games if super_(m.stage) == super_(label)]
    along = [m for m in games if not super_(m.stage) and all(t in teams for t in m.teams)] if label.startswith("Super Six") else []
    return own, along


@check("Competitions: the league tables", "comps", "")
def league(look, got):
    ms = here(look, got)
    lg = got.get("league")
    if not ms or not lg:
        return
    games = [m for m in ms if not m.knockout]
    white, bilateral = ms[0].kind != "multi", bool(got["bilateral"])
    for two in dict.fromkeys(super_(m.stage) for m in games):
        now = [t for g in lg["groups"] if super_(g["label"]) == two for t in g["teams"]]
        look.eq(f"every side is in a table{' of the second stage' if two else ''}, once", sorted(now), sorted({t for m in games if super_(m.stage) == two for t in m.teams}))
    look.eq("the stage being played comes first", [super_(g["label"]) for g in lg["groups"]], sorted((super_(g["label"]) for g in lg["groups"]), reverse=True))
    every, seen = games, [t for g in lg["groups"] if not super_(g["label"]) for t in g["teams"]]
    # the groups the cards name: each side in the one it played most of its named games in
    named = defaultdict(Counter)
    for m in games:
        if m.stage not in NAMED and not str(m.stage).startswith("Division") and not super_(m.stage):
            for t in m.teams:
                named[t][m.stage] += 1
    if set(named) == set(seen) and len(lg["groups"]) > 1:
        for g in (g for g in lg["groups"] if not super_(g["label"])):
            look.eq(f"the group {g['label']}", all(named[t][g["label"]] == max(named[t].values()) for t in g["teams"]), True)
    for g in lg["groups"]:
        own, along = games_in(every, g["label"], g["teams"])
        brought = {m.id for m in along}
        games = sorted((m for m in own + along if any(t in g["teams"] for t in m.teams)), key=lambda m: (m.date, m.id))
        last_day = max((m.date for m in games if m.id not in brought), default=None)
        earlier = [m for m in games if m.date < last_day]
        pts = points_by(lg["groups"][-1]["note"])       # (the rule stands once, under the last table)
        order = standing(games, g["teams"], pts, white, bilateral, brought)
        look.eq(f"{g['label']} the order", g["teams"], order)
        look.eq(f"{g['label']} points in the table", "Pts" in g["cols"], pts is not None)
        # (where each stood the match day before: only the sides that had played, in this very table)
        had = {t for m in earlier for t in m.teams}
        before = {t: k for k, t in enumerate(standing(earlier, [t for t in g["teams"] if t in had], pts, white, bilateral, brought))}
        for pos, r in enumerate(g["rows"]):
            q, t = dict(zip(g["cols"], r)), r[0]
            mine = [m for m in games if t in m.teams]
            c = Counter(got_(m, t) for m in mine)
            look.eq(f"{t} record", tuple(int(q[k]) for k in "PWL"), (len(mine), c["W"], c["L"]))
            for k, col in (("D", "D"), ("T", "T"), ("N", "NR")):
                look.eq(f"{t} {col}", int(q[col]) if col in q else 0, c[k])
            if pts:
                total = sum(pts(m, t) for m in mine)
                look.eq(f"{t} points", int(q["Pts"].replace(",", "")), total)
                look.text(f"{t} points a game", q["Pts/game"], per(total, len(mine)), 2)
            rated = [m for m in mine if m.id not in brought]
            f, a = runs_wkts(rated, t)
            if white:
                look.text(f"{t} net run rate", q["NRR"], net_rate(rated, t), 3)
                look.eq(f"{t} net run rate has its sign", q["NRR"][0] in "+-−" or float(q["NRR"]) == 0, True)
            else:
                look.text(f"{t} runs a wicket", q["Runs/wkt"], per(f[0], f[1]), 2)
                look.text(f"{t} given a wicket", q["Conceded/wkt"], per(a[0], a[1]), 2)
            res = (lambda m: m.side(t)) if BEFORE else (lambda m: got_(m, t))
            one = [m for m in mine if m.inns and m.inns[0].team == t]
            two = [m for m in mine if not (m.inns and m.inns[0].team == t)]
            if not BEFORE:                 # (a game without a result was played neither way)
                one, two = ([m for m in x if got_(m, t) != "N"] for x in (one, two))
            look.eq(f"{t} batting first", q["Won batting 1st"], f"{sum(res(m) == 'W' for m in one)}/{len(one)}")
            look.eq(f"{t} batting second", q["Won chasing" if white else "Won batting 2nd"], f"{sum(res(m) == 'W' for m in two)}/{len(two)}")
            if bilateral:
                continue
            look.eq(f"{t} last five", q["Last 5"].replace("\xa0", " "), " ".join(got_(m, t) for m in mine[-5:]))
            if "Home W–L" in q:
                for col, w in (("Home W–L", "home"), ("Away W–L", "away")):
                    n = Counter(got_(m, t) for m in mine if m.where(t) == w)
                    look.eq(f"{t} {w}", q[col], f"{n['W']}–{n['L']}")
            else:
                look.eq("no home side anywhere", all(m.neutral for m in ms), True)
            if white:
                look.text(f"{t} runs an over", q["RR for"], per(f[0], f[2], 6), 2)
                look.text(f"{t} runs an over given", q["RR against"], per(a[0], a[2], 6), 2)
            was = before.get(t)
            look.eq(f"{t} moved", q["Move"], "new" if was is None else f"▲{was - pos}" if was > pos else f"▼{pos - was}" if was < pos else "▬")


def said(m, team) -> str:
    """A side's innings as a card of the site says them: "151/2", "204 & 87/3d", all out without the wickets."""
    return " & ".join(f"{x.runs:,}" if x.all_out else f"{x.runs:,}/{x.wkts}{'d' if x.declared else ''}" for x in m.inns if x.team == team) or "–"


def told(m) -> str:
    """The result as the site says it: the card's own line, "(DLS)" when the rain rule settled it, a super over as the tie it was."""
    if m.how == "tie" and m.tiebreak and m.kind != "multi":
        return f"Match tied · {m.tiebreak} won the super over"
    return m.result + (" (DLS)" if m.rain and m.how == "win" and m.by == "runs" and "DLS" not in m.result and by_the_rule(m) else "")


def by_the_rule(m) -> bool:
    """Whether the margin on the card isn't the difference of the two totals."""
    a, b = m.inns[0], m.inns[-1]
    return len(m.inns) == 2 and m.margin != (a.runs - b.runs if m.winner == a.team else b.runs - a.runs)


@check("Competitions: the title race", "comps", "")
def title_race(look, got):
    """The chances themselves are played out by the site (season_odds.py plays them out again); what they have to agree with is counted here: a day for every match day of the league and the
    knock-outs, one title in all, who is out and since when (no game after it, by the points or by a lost knock-out), the champions at the end, each side's game that day and its next one,
    the best days, the favourites, and every stop of the road. (Nothing looked at it till 29 December: a side on "0%" won the title, and a season long over was still open.)"""
    ms, r = here(look, got), ((got.get("race") or {}).get("race") or {})
    if ms and r and sum(m.stage == "Final" for m in ms) > 1:
        look.eq("two finals: no champion, no race", (r["title"], r["road"], "Two finals" in r.get("caption", "")), (None, None, True))
    if not ms or not r.get("title"):
        return
    from charts_more import champion
    t, event, season, x = look.t, got["event"], got["season"], r["title"]
    iso = lambda d: str(d)[:10]      # noqa: E731
    over = any(m.season > season for m in t.matches if m.event == event) or any(m.knockout for m in ms)
    if over:
        look.eq("nothing left to play", (r["state"], r["groups"]), ("league over", []))
    plate = {q for g in ((got.get("league") or {}).get("groups") or []) if "Plate" in str(g["label"]) for q in g["teams"]}
    games = [m for m in ms if m.stage != "Plate Final" and not set(m.teams) <= plate]
    league, ko = [m for m in games if not m.knockout], [m for m in games if m.knockout]
    first = {q: min(iso(m.date) for m in games if q in m.teams) for m in games for q in m.teams if q not in plate}
    won = champion(t, event, season)
    fin = next((m for m in reversed(ko) if m.stage == "Final"), None)
    never = fin is not None and not won
    days = [d for d in sorted({iso(m.date) for m in games}) if not (never and d >= iso(fin.date))]
    look.eq("a day for every match day", [d["date"] for d in x["days"]], days)
    if [d["date"] for d in x["days"]] != days:
        return
    look.eq("every side, once", sorted(s["team"] for s in x["sides"]), sorted(first))
    by = {s["team"]: s for s in x["sides"]}
    n = len(days)
    look.eq("a chance for each day", {len(s["chance"]) for s in by.values()}, {n})
    look.eq("no chance before the first game", [q for q, s in by.items() for d, v in zip(days, s["chance"]) if v is None and d >= first[q]], [])
    champs = ([won[0]] if won[0] in by else str(won[0]).split(" and ")) if won and (ko or over or r["state"] == "league over") else []
    look.eq("the champions", sorted(x["champions"]), sorted(champs))
    title = x["what"] == "the title"
    for i, d in enumerate(days):
        tot = sum(s["chance"][i] or 0 for s in by.values())
        look.eq(f"{d}: one title in all", not title or abs(tot + x["days"][i]["others"] - 100) <= 0.51 + 0.02 * len(by), True)
        if title and champs and (d >= max(first.values()) or i == n - 1):          # (one still being played can have sides that haven't begun)
            look.eq(f"{d}: nothing for others", x["days"][i]["others"], 0)
    for q in champs:
        look.eq(f"{q} at the end", (by[q]["chance"][-1], by[q]["out"]), (100.0, None))
    # out for good: from the day it says there's no chance left and no game that could have been played with one; and nobody stays in who's out by the cards
    after = lambda q, d: [m for m in games if q in m.teams and iso(m.date) > d]      # noqa: E731
    began, second = min((iso(m.date) for m in ko), default=""), [m for m in league if super_(m.stage)]
    for q, s in by.items():
        if s["out"] is not None:
            d = days[s["out"]]
            look.eq(f"{q} out on {d}: no chance from there", {v for v in s["chance"][s["out"]:]}, {0.0})
            look.eq(f"{q} out on {d}: in no later round", [m.id for m in after(q, d) if m.knockout or super_(m.stage) and d < min(iso(z.date) for z in second)], [])      # (a side out of it still plays its other games of the Super Four)
        elif champs:
            look.eq(f"{q}: not out, so they won it", q in champs, True)
        if ko and q not in champs and not any(q in m.teams for m in ko):
            # (one of the places that go through but never seen in a knock-out: a made-up season that went straight to its final. They were in it till that was played)
            through = any(q in g["teams"][:r["places"]] for g in (got.get("league") or {}).get("groups") or [])
            # (and while the knock-outs are still being played, one of the places may simply not have played its own yet)
            look.eq(f"{q} out by the end of the league", s["out"] is not None and (days[s["out"]] < began or through and days[s["out"]] == began) or s["out"] is None and through and not champs, True)
        if champs and any(q in m.teams for m in ko) and q not in champs:
            end = iso(max(m.date for m in ko if q in m.teams))
            look.eq(f"{q} out on the day of their last knock-out", s["out"] is not None and days[s["out"]] == end, True)
    groups = [g for g in ((got.get("league") or {}).get("groups") or []) if not super_(g["label"]) and "Plate" not in str(g["label"])]
    if over and ko and groups and not second and not r["extra"] and not r["many"] and set(first) == {q for g in groups for q in g["teams"]}:
        # by the points: out on the first day when more sides than go through have more than it can still get
        big = max((int(v) for v in re.findall(r"\((\d+) for a win by an innings", groups[0]["note"])), default=0)
        for g in groups:
            pts, win = points_by(g["note"]), int((re.search(r"(\d+) points for a win", g["note"]) or [0, 2])[1])
            if not pts:
                continue
            have = lambda q, d, g=g, pts=pts: sum(pts(m, q) for m in league if q in m.teams and iso(m.date) <= d)      # noqa: E731
            for q in g["teams"]:
                if any(q in m.teams for m in ko):          # (a side that went through whatever the cards of its league games say)
                    continue
                # (the block is for a season that's over: its games left on a day are the ones that really followed, however many a full season has; 826 "not out yet" in seasons with half their cards, 30 December)
                left = lambda d, q=q: sum(q in m.teams and iso(m.date) > d for m in league)      # noqa: E731
                due = next((d for d in days if d < began and sum(have(o, d) > have(q, d) + max(win, big) * left(d) for o in g["teams"] if o != q) >= r["places"]), None)
                last = max(iso(m.date) for m in league)
                if due is not None and due < last:
                    look.eq(f"{q}: out by the points", days[by[q]["out"]] if by[q]["out"] is not None else None, due)
                elif by[q]["out"] is not None and days[by[q]["out"]] < last:
                    look.eq(f"{q}: not out by the points yet", days[by[q]["out"]], due)
    # each side's game that day, in its own words, and the next one
    verb = {"W": "beat", "L": "lost to", "D": "drew with", "T": "tied with", "N": "no result v"}

    def margin(m) -> str:
        if m.how == "tie" and m.tiebreak:
            return "in the super over"
        return "" if m.how != "win" or not m.margin else f"by {'an innings and ' if m.innings_win else ''}{m.margin} {m.by if m.margin != 1 else m.by.rstrip('s')}"

    def result(m, q) -> str:
        return ("W" if m.tiebreak == q else "L") if m.how == "tie" and m.tiebreak else m.side(q)
    for i, d in enumerate(days):
        on = [m for m in games if (not i or iso(m.date) > days[i - 1]) and iso(m.date) <= d]
        day = x["days"][i]
        look.eq(f"{d}: games", day["games"], len(on))
        want = {q: f"{verb[result(m, q)]} {m.other(q)}" for m in on for q in m.teams if q in by}
        look.eq(f"{d}: who did what", {q: w[0] for q, w in day["words"].items() if q in by}, want)
        for m in on:
            for q in m.teams:
                if q in by and margin(m):
                    look.eq(f"{d}: {q} by how much", day["words"][q][1].startswith(margin(m)) and (not m.knockout or m.stage.lower().split()[0] in day["words"][q][1].lower()), True)
        for q, w in day["next"].items():
            m = min(after(q, d), key=lambda m: (m.date, m.id))
            name = m.stage.lower() if m.knockout else m.other(q)
            look.eq(f"{d}: {q} next", (name in w.lower() if m.knockout else w.startswith(f"{name} next, {m.date.day} ")) and q not in want, True)
    # the words under it
    whole = lambda v: round(v)      # noqa: E731
    said = lambda v, out=False: "–" if v is None else "0%" if out else "<1%" if v < 0.5 else "100%" if v >= 100 else ">99%" if v >= 99.5 else f"{whole(v)}%"      # noqa: E731
    short = lambda d: f"{int(d[8:])} {['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][int(d[5:7]) - 1]}"      # noqa: E731
    k = n - bool(champs)
    if k:
        lead = [max((s["chance"][i] if s["chance"][i] is not None else -1) for s in by.values()) for i in range(k)]
        clear, level = Counter(), Counter()
        for q, s in by.items():
            for i in range(k):
                if s["chance"][i] == lead[i]:
                    level[q] += 1
                    clear[q] += sum(o["chance"][i] == lead[i] for o in by.values()) == 1
        side, m_, of = re.match(r"(.+), ([\d,]+) of ([\d,]+) match days?$", x["best"]).groups()
        look.eq("the favourites most often", (int(of), clear[side] <= int(m_) <= level[side], max(clear.values(), default=0) <= int(m_)), (k, True, True))
    if len(champs) == 1 and k:
        had = [(v, i) for i, v in enumerate(by[champs[0]]["chance"][:-1]) if v is not None]
        if g := re.match(re.escape(champs[0]) + r" won it\. They were at (\S+) after (\d+ \w+)(?: and at (\S+) at their lowest, after (\d+ \w+)|, and never lower)", x["tell"]):
            low = min(had)
            look.eq("the champions' first day", (g[1], g[2]), (said(had[0][0]), short(days[had[0][1]])))
            look.eq("the champions' lowest", (g[3], g[4]), (said(low[0]), short(days[low[1]])) if whole(low[0]) < whole(had[0][0]) else (None, None))
    elif g := re.match(r"(\d+|Two) sides (?:can still win it|left)", x["tell"]):
        look.eq("how many can still win it", 2 if g[1] == "Two" else int(g[1]), sum(s["out"] is None for s in by.values()))
    # the road: a stop for every game of the side's
    road = r.get("road")
    if not road:
        return
    q, s = road["team"], by[road["team"]]
    mine = [m for m in ms if q in m.teams and m.stage != "Plate Final"]
    look.eq("every game a stop", [(z["id"], z["date"], z["opp"], z["o"]) for z in road["stops"]], [(m.id, iso(m.date), m.other(q), result(m, q)) for m in mine])
    was, best = None, []
    for z in road["stops"]:
        i = next((j for j, d in enumerate(days) if d >= z["date"]), None)
        v = None if i is None else s["chance"][i]
        look.eq(f"{z['date']}: the chance on the ring", (z["chance"], z["text"]), (v, said(v, s["out"] is not None and i is not None and i >= s["out"])))
        look.eq(f"{z['date']}: moved since the stop before", z["moved"], None if v is None or was is None else whole(v) - whole(was))
        by_day = None if v is None or not i or s["chance"][i - 1] is None else whole(v) - whole(s["chance"][i - 1])
        look.eq(f"{z['date']}: what the day did", z["day"], by_day)
        if by_day is not None:
            best.append((by_day, z["date"]))
        was = v if v is not None else was
    c = Counter(result(m, q) for m in mine)
    look.eq("the record", re.findall(r"(\d+) (won|lost|drawn|tied|no result)", road["line"].split(" · ")[0]), [(str(c[o]), w) for o, w in (("W", "won"), ("L", "lost"), ("D", "drawn"), ("T", "tied"), ("N", "no result")) if c[o] or o in "WL"])
    look.eq("how it ended", road["state"], ("shared" if len(champs) > 1 else "won") if q in champs else "out" if s["out"] is not None else "none" if never else "open")
    if g := re.search(r"at best (\S+), after (\d+ \w+)", road["line"]):
        top = max(z["chance"] for z in road["stops"] if z["chance"] is not None)
        look.eq("at best", (g[1], g[2]), (said(top), short(next(z["date"] for z in road["stops"] if z["chance"] == top))))
    up, down = max((v for v, _ in best), default=0), min((v for v, _ in best), default=0)
    g, h = re.search(r"did most for them: (\d+ \w+), .*?\(\+(\d+)\)", road["tell"]), re.search(r"cost (?:them )?most: (\d+ \w+), .*?\(−(\d+)\)", road["tell"])
    look.eq("the day that did most", (int(g[2]), g[1] in {short(d) for v, d in best if v == up}) if g else None, (up, True) if up > 1 else None)
    look.eq("the day that cost most", (int(h[2]), h[1] in {short(d) for v, d in best if v == down}) if h else None, (-down, True) if down < -1 else None)


def of_series(t) -> tuple[dict, dict, dict]:
    """{match: its series}, {match: how many the series has}, {match: which of them it is}: what the career has from the cards' titles ("2nd ODI (of 3)")."""
    if not hasattr(t, "_comp_series"):
        c = t.career.matches
        ids = c.match_id.astype(str)
        num = lambda col: {i: None if v != v or v is None else int(v) for i, v in zip(ids, col)}      # noqa: E731
        t._comp_series = dict(zip(ids, c.series_id.fillna(""))), num(c.series_length), num(c.series_match_no)
    return t._comp_series


@check("Competitions: every series", "comps", "")
def series(look, got):
    ms = here(look, got)
    if not ms or got.get("tab") == "Tournament":
        return
    sid, length, nth = of_series(look.t)
    by = defaultdict(list)
    for m in ms:
        if sid[m.id]:
            by[sid[m.id]].append(m)
    s = got.get("series")
    look.eq("there are series", bool(s), bool(by))
    if not s or not by:
        return
    for g in by.values():
        g.sort(key=lambda m: m.date)
    tb = s["table"]
    look.eq("how many series", (len(tb["rows"]), sorted(e["id"] for e in s["each"])), (len(by), sorted(by)))
    look.eq("the latest first", [e["id"] for e in s["each"]] == sorted((e["id"] for e in s["each"]), key=lambda i: min(m.date for m in by[i]), reverse=True) or
            [min(m.date for m in by[e["id"]]) for e in s["each"]] == sorted((min(m.date for m in g) for g in by.values()), reverse=True), True)
    for r, e in zip(tb["rows"], s["each"]):
        g, q = by[e["id"]], dict(zip(tb["cols"], r))
        a, b = g[0].teams
        w = Counter(m.winner or (m.tiebreak if m.how == "tie" else "") for m in g)
        x, y = w[a], w[b]
        of = max((length[m.id] or 0 for m in g), default=0) or len(g)
        up = a if x >= y else b
        look.eq(f"{a} v {b} started", q["Started"], f"{g[0].date.day} {g[0].date:%b %Y}")
        look.eq(f"{a} v {b} the sides", (q["Series"], q["Score"]), (f"{a} v {b}", f"{up} {max(x, y)}–{min(x, y)} {b if up == a else a}"))
        look.eq(f"{a} v {b} the result", q["Result"], ("Series drawn" if x == y else f"{up} won the series") if len(g) >= of else ("Level" if x == y else f"{up} lead") + f" · {len(g)} of {of} played")
        if "Drawn" in q:
            look.eq(f"{a} v {b} drawn", q["Drawn"], sum(m.how == "draw" for m in g))
        if "Not won" in q:
            rest = Counter("tied" if m.how == "tie" else "drawn" if m.how == "draw" else "no result" for m in g if not (m.winner or m.tiebreak))
            look.eq(f"{a} v {b} not won", q["Not won"], ", ".join(f"{rest[k]} {k}" for k in ("drawn", "tied", "no result") if rest[k]) or "–")
        runs, wk = Counter(), Counter()
        for m in g:
            for i in m.listed:
                for p in i.bat:
                    if p.batted:
                        runs[p.player] += p.runs
                for p in i.bowl:
                    wk[p.player] += p.wkts
        for col, n in (("Most runs", runs), ("Most wickets", wk)):
            top = max(n.values(), default=0)
            f = re.fullmatch(r"(.+) \(([\d,]+)\)", q[col])
            if f:
                look.eq(f"{a} v {b} {col}", (int(f[2].replace(",", "")), f[1]), (top, on_top(p for p, v in n.items() if v == top)))
            else:
                look.eq(f"{a} v {b} {col}", q[col], "–" if not top else f"somebody with {top}")
        pts = Counter()
        for m in g:
            for (t, p), v in worth(m, pace_of(look.t, m.section)).items():
                pts[p, t] += v
        if pts:
            who = max((p for p, _ in pts if q["Player of the Series"].startswith(p + " (")), key=len, default=None)
            best = max(pts.values())
            look.eq(f"{a} v {b} the player of it", round(max((v for (p, t), v in pts.items() if p == who), default=-1), 3), round(best, 3), 0.01)
        else:
            look.eq(f"{a} v {b}: nobody", q["Player of the Series"], "–")
        # its matches one by one
        t = e["matches"]
        look.eq(f"{a} v {b} its matches", (t["links"], t["cols"][2:4]), ([m.id for m in g], [a, b]))
        for row, m in zip(t["rows"], g):
            no, tot = nth[m.id], length[m.id]
            look.eq(f"{m.id} in its series", row, ["" if no is None else f"{no}" + (f" of {tot}" if tot else ""), f"{m.date.day} {m.date:%b %Y}", said(m, a), said(m, b), told(m)])


def pace_of(t, section: str) -> tuple:
    """A competition's own pace: runs a ball off the bat, and given away."""
    if not hasattr(t, "_paces"):
        t._paces = {}
    if section not in t._paces:
        r = b = g = w = 0
        for m in t.matches:
            if m.section == section:
                for i in m.inns:
                    r, b = r + sum(p.runs for p in i.bat if p.batted), b + sum(p.balls for p in i.bat if p.batted)
                    g, w = g + sum(p.runs for p in i.bowl if p.balls), w + sum(p.balls for p in i.bowl)
        t._paces[section] = (r / max(b, 1), g / max(w, 1))
    return t._paces[section]


def cycle_of(d) -> int:
    """The first year of the two-year cycle: from June of an odd year."""
    y = d.year if d.year % 2 else d.year - 1
    return y if (d.year, d.month) >= (y, 6) else y - 2


@check("Competitions: the World Test Championship", "comps", "")
def championship(look, got):
    ms = here(look, got)
    w = got.get("wtc")
    if not ms or not w:
        return
    tests = [m for m in look.t.matches if m.section == "Tests" and m.event.startswith("Tests") and not m.knockout and set(m.teams) <= WTC]
    by = defaultdict(list)
    for m in tests:
        by[cycle_of(m.date)].append(m)
    look.eq("the cycles", [c["key"] for c in w["cycles"]], [str(c) for c in sorted(by, reverse=True)])
    look.eq("the cycle's name", [c["label"] for c in w["cycles"]], [f"{c}–{(c + 2) % 100:02d}" for c in sorted(by, reverse=True)])
    now = cycle_of(max(m.date for m in ms))
    look.eq("the cycle of this season", w["cycle"], str(now if now in by else max(by)))
    sid, length, _ = of_series(look.t)
    for key, tb in w["tables"].items():
        g = by[int(key)]
        rows = {}
        for t in {t for m in g for t in m.teams}:
            mine = [m for m in g if t in m.teams and m.how != "no result"]
            c = Counter(m.side(t) for m in mine)
            pts = 12 * c["W"] + 6 * c["T"] + 4 * c["D"]
            won = 0
            for s in {sid[m.id] for m in mine if sid[m.id]}:
                z = [m for m in g if sid[m.id] == s]
                of = max((length[m.id] or 0 for m in z), default=0)
                a, b = sum(m.winner == t for m in z), sum(bool(m.winner) and m.winner != t for m in z)
                won += a > b and len(z) >= of
            f, a = runs_wkts([m for m in g if t in m.teams], t)
            ratio = (per(f[0], f[1]) / per(a[0], a[1])) if f[1] and a[1] and a[0] else -1
            rows[t] = dict(Series=len({sid[m.id] for m in mine}), P=len(mine), W=c["W"], L=c["L"], D=c["D"], T=c["T"], Pts=pts, Of=12 * len(mine), pct=per(pts, 12 * len(mine), 100), won=won, ratio=ratio)
        look.eq(f"{key} the order", [r[0] for r in tb["rows"]], sorted(rows, key=lambda t: (rows[t]["pct"] is None, -(rows[t]["pct"] or 0), -rows[t]["won"], -rows[t]["ratio"], t)))
        for r in tb["rows"]:
            q, x = dict(zip(tb["cols"], r)), rows[r[0]]
            look.eq(f"{key} {r[0]}", tuple(int(str(q[k]).replace(",", "")) for k in ("Series", "P", "W", "L", "D", "T", "Pts", "Of")), tuple(x[k] for k in ("Series", "P", "W", "L", "D", "T", "Pts", "Of")))
            look.text(f"{key} {r[0]} %", q["PCT %"], x["pct"], 2)
        f = re.fullmatch(r"Heading for the final: (.+) \((\S+)%\) and (.+) \((\S+)%\)\.", tb["heading"]) if tb.get("heading") else None
        if f:
            top = [r[0] for r in tb["rows"]][:2]
            look.eq(f"{key} heading for the final", [f[1], f[3]], top)
            for t, v in ((f[1], f[2]), (f[3], f[4])):
                look.text(f"{key} {t} heading for it", v, rows[t]["pct"], 1)


def seasons_said(seasons) -> str:
    """"2026–39", "2027, 2030", "2027/28, 2030/31": three or more years running as one."""
    years = sorted({int(s) for s in seasons if s.isdigit()})
    runs, out = [], []
    for y in years:
        if runs and y == runs[-1][-1] + 1:
            runs[-1].append(y)
        else:
            runs.append([y])
    for r in runs:
        out += [(r[0], f"{r[0]}–{r[-1] % 100:02d}")] if len(r) > 2 else [(y, str(y)) for y in r]
    out += [(int(s[:4]), s) for s in {s for s in seasons if not s.isdigit()}]
    return ", ".join(x for _, x in sorted(out))


@check("Competitions: the list of them", "comps", "")
def every(look, got):
    ms = here(look, got)
    e = got.get("every")
    if not ms or not e:
        return
    if not hasattr(look.t, "_by_section"):
        look.t._by_section, look.t._by_event = defaultdict(list), defaultdict(list)
        for m in look.t.matches:
            look.t._by_section[m.section].append(m)
            look.t._by_event[m.event].append(m)
    by = look.t._by_section
    look.eq("every competition", sorted(r[0] for r in e["rows"]), sorted(by))
    for r in e["rows"]:
        g = by[r[0]]
        look.eq(r[0], r[1:], [len(g), seasons_said({m.season for m in g}), f"{(min(m.date for m in g)).day} {min(m.date for m in g):%b %Y}", f"{(max(m.date for m in g)).day} {max(m.date for m in g):%b %Y}", g[0].format, g[0].level])
    ev = look.t._by_event
    look.eq("every competition to pick", sorted((c["event"], c["matches"], tuple(c["seasons"])) for c in got["choices"]),
            sorted((k, len(g), tuple(sorted({m.season for m in g}, reverse=True))) for k, g in ev.items()))


# ------------------------------------------------------------------ the tournament at a glance
def overs(b: int) -> str:
    return f"{b // 6}.{b % 6}" if b % 6 else f"{b // 6}"


def places(vals: dict, most: bool) -> dict:
    """{side: its place}, equal ones sharing it, a side without a figure last."""
    n = lambda v: -10 ** 9 if v is None else v if most else -v      # noqa: E731
    return {k: 1 + sum(n(w) > n(v) for w in vals.values()) for k, v in vals.items()}


@check("Competitions: the tournament at a glance", "comps", "")
def tournament(look, got):
    ms = here(look, got)
    d = got.get("tournament")
    if not ms or not d or got.get("tab") != "Tournament":
        return
    look.eq("nothing is missing", d["missing"], {})
    glance(look, d, ms, "year" if "(bilateral series)" in got["event"] or got["event"] in ("Tests", "ODIs", "T20Is") else "tournament")          # (a year of series is no tournament)


def glance(look, d: dict, ms: list, word: str) -> None:
    """The awards, the teams, the batters, the bowlers and the pairs of these matches."""
    t = look.t
    bat, bowl, played, pts = defaultdict(list), defaultdict(list), defaultdict(set), defaultdict(lambda: [0.0, 0.0, 0, 0])
    for m in ms:
        pace = pace_of(t, m.section)
        whole = worth(m, pace)
        for team, them in played_by(m).items():
            for p in them:
                played[p, team].add(m.id)
        for x in m.listed:
            for p in x.bat:
                if p.batted:
                    bat[p.player, x.team].append(p)
            for p in x.bowl:
                if p.balls:
                    bowl[p.player, p.team].append(p)
        for (team, p), v in whole.items():
            b = sum(q.runs + 10 * (q.runs >= 50) + 10 * (q.runs >= 100) + (0 if m.kind == "multi" else 0.5) * (q.runs - q.balls * pace[0]) for x in m.listed for q in x.bat if q.batted and q.player == p and x.team == team)
            z = pts[p, team]
            z[0] += b
            z[1] += v - b
    # --- the four awards
    a = d["awards"]
    if a and a.get("rows"):
        tot = {k: v[0] + v[1] for k, v in pts.items()}
        q = {r[0]: r for r in a["rows"]}
        every_round = {k: v for k, v in pts.items() if v[0] > 0 and v[1] > 0 and v[0] >= tot[k] / 4 and v[1] >= tot[k] / 4}
        for name, of in ((f"Player of the {word}", tot), ("Best batter", {k: v[0] for k, v in pts.items()}), ("Best bowler", {k: v[1] for k, v in pts.items()}), ("Best all-rounder", {k: tot[k] for k in every_round})):
            r, top = q[name], max(of.values(), default=0)
            if r[1] == "–":
                look.eq(name, top <= 0, True)
                continue
            look.eq(f"{name}: nobody has more", round(of.get((r[1], r[2]), -1), 3), round(top, 3), 0.01)
            look.eq(f"{name}: the points", int(r[4].replace(",", "")), round(tot[r[1], r[2]], 3), 0.501)
            runs, wk = sum(p.runs for p in bat.get((r[1], r[2]), [])), sum(p.wkts for p in bowl.get((r[1], r[2]), []))
            f = re.fullmatch(r"(?:([\d,]+) runs?)?(?:, )?(?:([\d,]+) wkts?)?(?: and ([\d,]+) runs?)? in ([\d,]+) match(?:es)?", r[3])
            look.eq(f"{name}: what they did is said", bool(f), True)
            if f:
                n = [[int(x.replace(",", "")) for x in re.findall(rf"([\d,]+) {w}s?", r[3])] or [v] for w, v in (("run", runs), ("wkt", wk))]
                look.eq(f"{name}: what they did", (n[0][0], n[1][0], int(f[4])), (runs, wk, len(played[r[1], r[2]])))
    # --- the teams
    tb = d["teams"]
    if tb and tb.get("rows"):
        teams = {x for m in ms for x in m.teams}
        fig = {}
        for x in teams:
            f, g = runs_wkts([m for m in ms if x in m.teams], x)
            fig[x] = (per(f[0], f[1]), per(f[0], f[2], 6), per(g[0], g[1]), per(g[0], g[2], 6))
        rank = [places({x: v[k] for x, v in fig.items()}, k < 2) for k in range(4)]
        score = {x: mean_of([r[x] for r in rank]) for x in teams}
        won = {x: sum((m.winner == x) if BEFORE else (got_(m, x) == "W") for m in ms if x in m.teams) for x in teams}
        look.eq("the teams in their order", [r[1] for r in tb["rows"]], sorted(teams, key=lambda x: (score[x], -won[x], x)))
        for r in tb["rows"]:
            q, x = dict(zip(tb["cols"], r)), r[1]
            c = Counter(m.side(x) if BEFORE else got_(m, x) for m in ms if x in m.teams)
            look.eq(f"{x} place", q["Rank"], 1 + sum(score[y] < score[x] for y in teams))
            look.eq(f"{x} record", (q["P"], q["W"], q["L"], q.get("D", 0), q.get("T", 0), q.get("NR", 0 if not BEFORE else c["N"])), (sum(c.values()), c["W"], c["L"], c["D"], c["T"], c["N"]))
            for k, (col, dec) in enumerate((("Runs/wkt", 1), ("Run rate", 2), ("Conceded/wkt", 1), ("Econ", 2))):
                f = re.fullmatch(r"(\S+) \((\d+)\)", q[col])
                look.text(f"{x} {col}", f[1] if f else q[col], fig[x][k], dec)
                look.eq(f"{x} {col}'s place", int(f[2]) if f else None, rank[k][x])
    # --- the batters and the bowlers
    tb = d["batting"]
    if tb and tb.get("rows"):
        sums = {}
        for k, g in bat.items():
            outs, runs, balls = sum(p.out for p in g), sum(p.runs for p in g), sum(p.balls for p in g)
            hi = max(p.runs for p in g)
            sums[k] = (len(g), len(g) - outs, runs, f"{hi}{'*' if any(p.runs == hi and not p.out for p in g) else ''}", per(runs, outs), per(runs, balls, 100), sum(50 <= p.runs < 100 for p in g), sum(p.runs >= 100 for p in g),
                       sum(p.fours for p in g), sum(p.sixes for p in g), per(sum(p.fours + p.sixes for p in g), balls, 100))
        order = sorted(sums, key=lambda k: (-sums[k][2], sums[k][4] is None, -(sums[k][4] or 0), k[0]))
        look.eq("the batters in their order", [(r[0], r[1]) for r in tb["rows"]], order[:25])
        for r in tb["rows"]:
            s = sums[r[0], r[1]]
            look.eq(f"{r[0]} batting", (*r[2:6], *r[8:12]), (*s[:4], *s[6:10]))
            for col, dec, v in ((6, 2, s[4]), (7, 1, s[5]), (12, 1, s[10])):
                look.text(f"{r[0]} {tb['cols'][col]}", r[col], v, dec)
    tb = d["bowling"]
    if tb and tb.get("rows"):
        sums = {}
        for k, g in bowl.items():
            balls, runs, wk = sum(p.balls for p in g), sum(p.runs for p in g), sum(p.wkts for p in g)
            best = min(g, key=lambda p: (-p.wkts, p.runs))
            sums[k] = (len(g), overs(balls), runs, wk, f"{best.wkts}/{best.runs}", per(runs, wk), per(runs, balls, 6), per(balls, wk), sum(p.wkts == 4 for p in g), sum(p.wkts >= 5 for p in g))
        order = sorted(sums, key=lambda k: (-sums[k][3], sums[k][5] is None, sums[k][5] or 0, k[0]))
        n = [k for k in order if sums[k][3]]
        look.eq("the bowlers in their order", [(r[0], r[1]) for r in tb["rows"] if r[5]], n[:25][:sum(bool(r[5]) for r in tb["rows"])])
        for r in tb["rows"]:
            s = sums[r[0], r[1]]
            look.eq(f"{r[0]} bowling", (*r[2:7], *r[10:12]), (*s[:5], *s[8:10]))
            for col, dec, v in ((7, 2, s[5]), (8, 2, s[6]), (9, 1, s[7])):
                look.text(f"{r[0]} {tb['cols'][col]}", r[col], v, dec)
    # --- the pairs
    both = defaultdict(list)
    for m in ms:
        for x in m.inns:
            for s in stands(x):
                both[x.team, *sorted(s[1:3])].append(s)
    for key, opening in (("openers", True), ("pairs", False)):
        tb = d[key]
        groups = {k: g for k, v in both.items() if len(g := [s for s in v if s[0] == 1 or not opening]) >= 3}
        if tb.get("none"):
            look.eq(f"{key}: nobody", len(groups), 0)
            continue
        fig = {}
        for k, g in groups.items():
            runs, br = sum(s[3] for s in g), sum(not s[4] for s in g)
            hi = max(s[3] for s in g)
            fig[k] = (len(g), runs, per(runs, br), f"{hi}{'*' if any(s[3] == hi and s[4] for s in g) else ''}", len(g) - br)
        order = sorted(fig, key=lambda k: (-fig[k][1], fig[k][2] is None, -(fig[k][2] or 0), f"{k[1]} & {k[2]}"))
        look.eq(f"{key} in their order", [(r[1], *two_of(r[0])) for r in tb["rows"]], order[:10])
        for r in tb["rows"]:
            s = fig.get((r[1], *two_of(r[0])))
            if s:
                look.eq(f"{key} {r[0]}", (r[2], r[3], r[5], r[6]), (s[0], s[1], s[3], s[4]))
                look.text(f"{key} {r[0]} on average", r[4], s[2], 1)
    tb = d["bowl_pairs"]
    side = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    for (p, team), g in bowl.items():
        for w in g:
            z = side[team][p, w.inn.match.id]
            z[0], z[1], z[2] = z[0] + w.wkts, z[1] + w.runs, z[2] + w.balls
    fig = {}
    for team, by in side.items():
        who = defaultdict(set)
        for p, mid in by:
            who[p].add(mid)
        names = sorted(who)
        for i, a_ in enumerate(names):
            for b_ in names[i + 1:]:
                shared = who[a_] & who[b_]
                if len(shared) >= 3:
                    v = [sum(by[p, mid][k] for p in (a_, b_) for mid in shared) for k in range(3)]
                    fig[team, f"{a_} & {b_}"] = (len(shared), v[0], v[1], per(v[1], v[0]), per(v[1], v[2], 6))
    if tb.get("none"):
        look.eq("bowling pairs: nobody", len(fig), 0)
    else:
        order = sorted(fig, key=lambda k: (-fig[k][1], fig[k][3] is None, fig[k][3] or 0, k[1]))
        look.eq("bowling pairs in their order", [(r[1], r[0]) for r in tb["rows"]], order[:10])
        for r in tb["rows"]:
            s = fig.get((r[1], r[0]))
            if s:
                look.eq(f"bowling pair {r[0]}", tuple(r[2:5]), s[:3])
                look.text(f"bowling pair {r[0]} average", r[5], s[3], 2)
                look.text(f"bowling pair {r[0]} economy", r[6], s[4], 2)


def stands(x) -> list:
    """The stands of an innings whose two batters the card settles: (for which wicket, one, the other, runs, unbroken)."""
    return [(w, *who, r, n) for (w, r, n), who in zip(stands_of(x), together(x)) if who]

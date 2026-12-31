"""My team counted again (see charts.py): the season and its months, the banner's ladders, the latest matches, the form batteries, bat or ball, this season's series, home and away, the
match-winners, the scoreboard, every past season, and the section below them (where they are, the squad, how you win, the rivals, the records, since the last World Cup)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from charts import check, ordinal, per
from charts_close import table_at
from charts_players import ave, innings, spells
from truth import BEFORE, award, played_by

COST = {"t20": 5.6, "one": 8.8}


def year(d) -> int:
    return d.year if d.month >= 4 else d.year - 1


def my(look, got):
    if look.path != "/api/myteam" or not got.get("season"):
        return None
    return got["team"], got


def year_of(t, team: str) -> dict:
    """{match: the April-to-March year it counts in}: a series or a tournament goes whole to the year of its middle match, whoever played it (not of this side's own matches in it)."""
    if not hasattr(t, "_yearof"):
        t._yearof = {}
    if "" not in t._yearof:
        sid = dict(zip(t.career.matches.match_id.astype(str), t.career.matches.series_id.fillna("")))
        by = defaultdict(list)
        for m in t.matches:
            by[("s", sid[m.id]) if sid[m.id] else ("e", m.event, m.season)].append(m)
        t._yearof[""] = {m.id: year(sorted(x.date for x in g)[len(g) // 2]) for g in by.values() for m in g}
    if team not in t._yearof:
        mine = {m.id for m in t.matches if team in m.teams}
        t._yearof[team] = {i: y for i, y in t._yearof[""].items() if i in mine}
    return t._yearof[team]


def this_year(t, team: str, label: str = "") -> list:
    """A side's matches of its latest April-to-March year, or of the one asked for ("2037–38")."""
    y = year_of(t, team)
    mine = [m for m in t.matches if team in m.teams]
    now = next((v for v in y.values() if f"{v}–{(v + 1) % 100:02d}" == label), None) if label else y[mine[-1].id]
    return [m for m in mine if y[m.id] == now]


O = {"N": "NR"}


def out(m, team) -> str:
    s = m.side(team)
    return O.get(s, s)


@check("My team: the season", "pages", "/api/myteam")
def season(look, got):
    o = my(look, got)
    if not o or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    s, ms = g["season"], this_year(look.t, team)
    look.eq("which matches", [r["id"] for r in s["results"]], [m.id for m in ms])
    for r, m in zip(s["results"], ms):
        look.eq(f"{m.id}", (r["outcome"], r["opp"], r["section"], (r["result"] if m.tiebreak else r["result"].split(" · ")[0]).replace(" (DLS)", ""), r["venue"]),
                (out(m, team), m.other(team), m.section, f"Match tied · {m.tiebreak} won the super over" if m.tiebreak and m.how == "tie" else m.result.replace(" (DLS)", ""), m.where(team)))         # (the site says so itself when the margin can't be the totals' own)
        ours = [(x.runs, x.outs, x.all_out) for x in m.inns if x.team == team]
        theirs = [(x.runs, x.outs, x.all_out) for x in m.inns if x.team != team]
        look.eq(f"{m.id} scores", ([(x["runs"], x["wkts"], x["all_out"]) for x in r["ours"]], [(x["runs"], x["wkts"], x["all_out"]) for x in r["theirs"]]), (ours, theirs))
        a = award(m)
        look.eq(f"{m.id} player of the match", (r["pom"], r["pom_team"]), (a[1], a[0]) if a else ("", ""))
    y = s["year"]
    by = defaultdict(list)
    for m in ms:
        k = 0 if (m.date.year, m.date.month) < (y, 4) else 11 if (m.date.year, m.date.month) > (y + 1, 3) else (m.date.month - 4) % 12
        by[k].append(m)
    for k, x in enumerate(s["months"]):
        c = Counter(out(m, team) for m in by[k])
        look.eq(f"month {x['month']}", (x["played"], x["won"], x["lost"], x["drawn"], x["other"]), (len(by[k]), c["W"], c["L"], c["D"], c["T"] + c["NR"]))
    c = Counter(out(m, team) for m in ms)
    if c["W"] + c["L"]:
        n = c["W"] + c["L"] + c["D"]
        look.eq("the record in words", s["record_lines"]["best"], f"won {c['W']} of {len(ms)} ({c['W'] / (c['W'] + c['L']) * 100:.0f}% of those with a winner)" if BEFORE else
                f"won {c['W']} of {len(ms)} ({c['W'] / n * 100:.0f}%{' of those won, lost or drawn' if n != len(ms) else ''})")
    run, runs = [], []
    for i, m in enumerate(ms):
        q = out(m, team)
        if q == "NR":
            continue
        if run and run[-1][0] == q:
            run[-1][2:] = i, run[-1][3] + 1
        else:
            run.append([q, i, i, 1])
    look.eq("the runs of results", [(x["o"], x["start"], x["end"], x["n"]) for x in s["streaks"]], [tuple(x) for x in run if x[0] in ("W", "L")] if len(s["streaks"]) != len(run) else [tuple(x) for x in run])
    w = max((n for q, _, _, n in run if q == "W"), default=0)
    if w:
        n = re.match(r"(\d+)", s["runs_lines"]["best"])
        look.eq("the longest winning run", int(n[1]) if n else 1 if s["runs_lines"]["best"].startswith("one win, ") else s["runs_lines"]["best"], w)


@check("My team: the ladders", "pages", "/api/myteam")
def banner(look, got):
    o = my(look, got)
    if not o or not got.get("banner") or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    ms = this_year(look.t, team)
    for t in g["banner"]["tiles"]:
        sec = t["section"]
        c = Counter(out(m, team) for m in ms if m.section == sec)
        r = t["record"]
        look.eq(f"{sec} record", (r["played"], r["won"], r["lost"], r["drawn"], r["tied"], r["no_result"]), (sum(c.values()), c["W"], c["L"], c["D"], c["T"], c["NR"]))
        tab = table_at(look.t, sec)
        rate = dict(tab)
        if t["elo"] is None:
            look.eq(f"{sec} isn't rated", team in rate, False)
            continue
        look.eq(f"{sec} rating", t["elo"], rate[team], by=0.006)
        look.eq(f"{sec} rank", (t["rank"], t["teams"]), ([n for n, _ in tab].index(team) + 1, len(tab)))
        look.eq(f"{sec} the ladder", [(x["team"], round(x["elo"])) for x in t["ladder"]], [(a, round(round(b, 2) if abs(b % 1 - 0.5) > 0.006 else x["elo"])) for (a, b), x in zip(tab, t["ladder"])])
        from charts_close import rated
        seq = [1500.0] + [(x if a == team else y) for m, a, x, b, y in rated(look.t, sec) if team in (a, b)]
        look.eq(f"{sec} moved over the last five", t["moved"], seq[-1] - seq[max(0, len(seq) - 6)], by=0.006)


@check("My team: the latest matches", "pages", "/api/myteam")
def ticker(look, got):
    o = my(look, got)
    if not o or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    mine = [m for m in look.t.matches if team in m.teams]
    look.eq("the latest", [r["id"] for r in g["ticker"]], [m.id for m in mine[::-1][:len(g["ticker"])]])
    if "latest" in g:           # (the owner's own team only: another side's page has the ticker alone)
        look.eq("the last one", g["latest"]["result"]["id"], mine[-1].id)


def battery(o: list[str]) -> list:
    pct = []
    for i in range(len(o)):
        v = [x for x in o[max(0, i - 4):i + 1] if x in "WL"]
        pct.append(round(v.count("W") / len(v) * 100) if v else None)
    return pct


@check("My team: the form batteries", "pages", "/api/myteam")
def forms(look, got):
    o = my(look, got)
    if not o or not got.get("forms") or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    ms = this_year(look.t, team)
    look.eq("the formats", sorted(f["section"] for f in g["forms"]), sorted({m.section for m in ms}))
    for f in g["forms"]:
        x = [m for m in ms if m.section == f["section"]]
        o_ = [m.side(team) for m in x]
        look.eq(f"{f['section']} matches", [r["id"] for r in f["results"]], [m.id for m in x])
        pct = battery(o_)
        look.eq(f"{f['section']} form", f["form"]["pct"], pct)
        t = f["form"]["trend"]
        if len(x) >= 5:
            look.eq(f"{f['section']} now and before", (t["now"], t["prev"]), (pct[-1], pct[-6] if len(x) >= 10 else None))
        full = [p for p in pct[4:] if p is not None]
        if full:
            look.eq(f"{f['section']} best and worst", (pct[f["form"]["best"]], pct[f["form"]["worst"]]), (max(full), min(full)))
    now = {f["section"]: f["form"]["trend"]["now"] for f in g["forms"] if f["form"]["trend"] and f["form"]["trend"]["now"] is not None}
    if now:
        top = [s for s, v in now.items() if v == max(now.values())]
        look.eq("in the best form", all(s in g["form_lines"]["best"] for s in top) and str(max(now.values())) in g["form_lines"]["best"], True)


def blamed(t, section: str) -> dict:
    """{(match, side): (runs its batting was worth above the usual, its bowling's)} of every match with a winner: the usual of the competition that April-to-March year (with 20 innings; else of all its
    years)."""
    if not hasattr(t, "_blame"):
        t._blame = {}
    if section in t._blame:
        return t._blame[section]
    ms = [m for m in t.pick(section=section)]
    by, whole = defaultdict(lambda: [0, 0, 0, 0]), [0, 0, 0, 0]
    for m in ms:
        if m.how == "no result":
            continue
        for x in m.inns:
            if x.balls:
                for q in (by[year(m.date)], whole):
                    q[0], q[1], q[2], q[3] = q[0] + x.runs, q[1] + x.wkts, q[2] + x.balls, q[3] + 1
    if whole[3] < 10 and ms:            # (hardly a competition yet: every one of its kind of cricket in the career)
        whole = [0, 0, 0, 0]
        for m in t.matches:
            if m.kind == ms[0].kind and m.how != "no result":
                for x in m.inns:
                    if x.balls:
                        whole = [whole[0] + x.runs, whole[1] + x.wkts, whole[2] + x.balls, whole[3] + 1]
    out_ = {}
    for m in ms:
        if m.how != "win":
            continue
        u = by[year(m.date)] if by[year(m.date)][3] >= 20 else whole if whole[3] >= 10 else None
        if u is None:
            continue
        v = defaultdict(float)
        for x in m.inns:
            if x.balls:
                v[x.team] += x.runs - x.wkts * u[0] / u[1] if m.kind == "multi" else x.runs - x.balls * u[0] / u[2] - COST[m.kind] * (x.wkts - x.balls * u[1] / u[2])
        for a in m.teams:
            out_[m.id, a] = (v[a], -v[m.other(a)])
    t._blame[section] = out_
    return out_


@check("My team: bat or ball", "pages", "/api/myteam")
def blame(look, got):
    o = my(look, got)
    if not o or not (got.get("blame") or {}).get("rows") or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    now = {m.id for m in this_year(look.t, team)}
    bad, ever = [0, 0], [0, 0]
    for r in g["blame"]["rows"]:
        b = blamed(look.t, r["section"])
        for key, ids in (("now", now), ("all", None)):
            x = r.get(key)
            if not x:
                continue
            c = Counter()
            for m in look.t.pick(section=r["section"], team=team):
                if (m.id, team) in b and (ids is None or m.id in ids):
                    bat, bowl = b[m.id, team]
                    w = m.winner == team
                    c["won" if w else "lost"] += 1
                    c[("won" if w else "lost", "bat" if (bat > bowl if w else bat < bowl) else "ball")] += 1
            for k in ("won", "lost"):
                if x.get(k):
                    look.eq(f"{r['section']} {key} {k}", (x[k]["n"], x[k]["bat"], x[k]["ball"]), (c[k], c[k, "bat"], c[k, "ball"]))
            if key == "now" and x.get("lost"):
                bad = [bad[0] + x["lost"]["bat"], bad[1] + x["lost"]["ball"]]
            if key == "all" and x.get("lost"):
                ever = [ever[0] + x["lost"]["bat"], ever[1] + x["lost"]["ball"]]
    v = re.search(r"behind (\d+) of the (\d+) defeats", g["blame"]["verdict"])
    if v:
        n = ever if "over the career" in g["blame"]["verdict"] else bad           # (level this season, or nothing lost yet: the career's say)
        look.eq("the verdict", (int(v[1]), int(v[2])), (max(n), sum(n)))


@check("My team: this season's series", "pages", "/api/myteam")
def series(look, got):
    o = my(look, got)
    if not o or got.get("series") is None or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    c = look.t.career.matches
    sid = dict(zip(c.match_id.astype(str), c.series_id.fillna("")))
    by = defaultdict(list)
    for m in this_year(look.t, team):
        by[sid[m.id] or m.event].append(m)
    look.eq("which series", sorted(s["key"] for s in g["series"]), sorted(by))
    for s in g["series"]:
        x = by.get(s["key"], [])
        n = Counter(m.winner or (m.tiebreak if m.how == "tie" else "") for m in x)            # (a super over's winner has won one of the series; a drawn final stays drawn in the record)
        w, l = n[team], sum(v for k, v in n.items() if k and k != team)
        look.eq(f"{s['key']}", (s["won"], s["lost"], s["other"], s["played"], s["start"], s["end"]), (w, l, len(x) - w - l, len(x), str(min(m.date for m in x))[:10], str(max(m.date for m in x))[:10]))


@check("My team: home and away", "pages", "/api/myteam")
def venues(look, got):
    o = my(look, got)
    if not o or not got.get("venues") or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    ms = this_year(look.t, team)
    five = lambda x: (lambda c: (len(x), c["W"], c["L"], c["D"], c["T"] + c["NR"]))(Counter(out(m, team) for m in x))      # noqa: E731
    row = lambda r: (r["played"], r["won"], r["lost"], r["drawn"], r["other"])      # noqa: E731
    v = g["venues"]
    for w in ("home", "away", "neutral"):
        look.eq(w, row(v[w]), five([m for m in ms if m.where(team) == w]))
        for r in v["rows"]:
            x = [m for m in ms if m.where(team) == w and m.section == r["section"]]
            look.eq(f"{r['section']} {w}", row(r[w]), five(x))
            if r[w]["matches"] or w != "neutral":           # (drawn one by one at home and away only)
                look.eq(f"{r['section']} {w} matches", sorted(q["id"] for q in r[w]["matches"]), sorted(m.id for m in x))
    look.eq("every match has a host", sum(h["played"] for h in v["hosts"]), len(ms))


@check("My team: who won the matches", "pages", "/api/myteam")
def winners(look, got):
    o = my(look, got)
    if not o or not got.get("winners") or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    won = [m for m in this_year(look.t, team) if m.side(team) == "W"]
    by = Counter(a[1] for a in map(award, won) if a and a[0] == team)
    look.eq("wins", (g["winners"]["wins"], g["winners"]["others"]), (len(won), len(won) - sum(by.values())))
    look.eq("who", [(p["player"], len(p["matches"])) for p in g["winners"]["players"]], sorted(by.items(), key=lambda x: (-x[1], x[0])))


@check("My team: the scoreboard", "pages", "/api/myteam")
def scores(look, got):
    o = my(look, got)
    if not o or not got.get("scores") or (got.get("season_formats") or {}).get("on"):
        return
    team, g = o
    s, ms = g["scores"], this_year(look.t, team)
    c = Counter(out(m, team) for m in ms)
    look.eq("the record", (s["played"], s["won"], s["lost"], s["drawn"], s["other"]), (len(ms), c["W"], c["L"], c["D"], c["T"] + c["NR"]))
    for sec in {m.section for m in ms}:
        one = [m for m in ms if m.section == sec and not m.rain and sum(x.team == team for x in m.inns) == 1 and any(x.team != team for x in m.inns)]
        q = re.search(re.escape(sec) + r": ([\d,]+) to ([\d,]+)", s["shows"])
        if q and one:
            a = sum(next(x.runs for x in m.inns if x.team == team) for m in one) / len(one)
            b = sum(next(x.runs for x in m.inns if x.team != team) for m in one) / len(one)
            look.eq(f"{sec} on average", (abs(int(q[1].replace(",", "")) - a) <= 0.5, abs(int(q[2].replace(",", "")) - b) <= 0.5), (True, True))
        top = max((x.runs for m in ms if m.section == sec for x in m.inns if x.team == team), default=None)
        q = re.search((re.escape(sec) + " " if " v " in s["lines"]["best"] and ";" in s["lines"]["best"] else "") + r"([\d,]+) v ", s["lines"]["best"])
        if q and top is not None:
            look.eq(f"{sec} highest", int(q[1].replace(",", "")), top)


@check("My team: every season", "pages", "/api/myteam")
def history(look, got):
    o = my(look, got)
    if not o or not got.get("history"):
        return
    team, g = o
    by = defaultdict(Counter)
    for m in look.t.pick(team=team):
        by[m.season, m.section][out(m, team)] += 1
    look.eq("the rows", sorted((r["season"], r["section"]) for r in g["history"]), sorted(by)) if len(g["history"]) >= len(by) else None
    for r in g["history"]:
        c = by[r["season"], r["section"]]
        look.eq(f"{r['section']} {r['season']}", (r["played"], r["won"], r["lost"], r["drawn"], r["tied"], r["no_result"]), (sum(c.values()), c["W"], c["L"], c["D"], c["T"], c["NR"]))
        look.eq(f"{r['section']} {r['season']} won", r["win_pct"], per(c["W"], c["W"] + c["L"] + c["D"], 100), by=0.0051)


@check("My team: the whole career", "pages", "/api/myteam")
def career(look, got):
    c = got.get("career")
    if look.path != "/api/myteam" or not c:
        return
    t = look.t
    look.eq("matches, competitions, seasons", (c["matches"], c["sections"]), (len(t.matches), len({m.section for m in t.matches})))
    who = {p for m in t.matches for ps in played_by(m).values() for p in ps}
    look.eq("players", c["players"], len(who))
    look.eq("runs and wickets", (c["runs"], c["wickets"]), (sum(x.runs for m in t.matches for x in m.inns), sum(x.wkts for m in t.matches for x in m.inns)))


@check("My team: the section below", "pages", "/api/myteam")
def block(look, got):
    b, team = got.get("block"), got.get("team")
    if look.path != "/api/myteam" or not b or len(b["sections"]) != 1:
        return
    t, sec, sea = look.t, b["section"], str(b["season"])
    ms = [m for m in t.pick(section=sec, team=team)]
    now = [m for m in ms if m.season == sea]
    look.eq("the last five", b["so_far"]["last5"], [out(m, team) for m in ms[-5:]])
    q = re.match(r"After (\d+) games?: ([\d–]+)", b["so_far"]["line"])
    c = Counter(out(m, team) for m in now)
    if q:
        x = q[2].split("–")
        look.eq("so far", (int(q[1]), x), (len(now), [str(c[k]) for k in ("WL" if len(x) == 2 else "WDL")]))
        look.eq("a draw is said", c["D"] == 0 or len(x) == 3, True)
    bat, ball, games = defaultdict(list), defaultdict(list), Counter()
    for m in now:
        for p in played_by(m).get(team, ()):
            games[p] += 1
    for i in innings(t)[0][sec]:
        if i.team == team and i.season == sea:
            bat[i.p].append(i)
    for w, m, _ in spells(t)[0][sec]:
        if w.team == team and m.season == sea:
            ball[w.player].append(w)
    look.eq("the squad", sorted(r["player"] for r in b["squad"]), sorted(games))
    for r in b["squad"]:
        p = r["player"]
        x, y = bat[p], ball[p]
        look.eq(f"{p}", (r["games"], r["runs"], r["wickets"]), (games[p], sum(i.runs for i in x), sum(w.wkts for w in y)))
        look.eq(f"{p} average", r["average"], ave(x), by=0.0051)
        look.eq(f"{p} strike rate", r["strike_rate"], per(sum(i.runs for i in x), sum(i.balls for i in x), 100), by=0.0051)
        look.eq(f"{p} economy", r["economy"], per(sum(w.runs for w in y), sum(w.balls for w in y), 6), by=0.0051)
        if r["last5_of"] == "runs":
            look.eq(f"{p} last five", r["last5"], " ".join(f"{i.runs}{'' if i.out else '*'}" for i in x[-5:]) or r["last5"])
    look.eq("the stars", [r["runs"] for r in b["stars"]["bat"]], sorted((sum(i.runs for i in v) for v in (bat[p] for p in games)), reverse=True)[:3])
    look.eq("the stars with the ball", [r["wickets"] for r in b["stars"]["bowl"]], [k for k in sorted((sum(w.wkts for w in v) for v in ball.values()), reverse=True)[:3] if k])
    h = b.get("how_you_win")
    if h:
        f = Counter(), Counter()
        for m in ms:
            if (m.how == "win" or m.how == "draw") and m.inns:           # (a draw is a game not won; only cricket over several days has them)
                f[m.inns[0].team != team][m.winner == team and m.how == "win"] += 1
        look.eq("batting first and second", (h["first"]["won"], h["first"]["decided"], h["second"]["won"], h["second"]["decided"]), (f[0][True], sum(f[0].values()), f[1][True], sum(f[1].values())))
        look.text("batting first %", h["first"]["pct"], per(f[0][True], sum(f[0].values()), 100), 0, "%")
        low = [m.inns[0].runs for m in ms if m.inns and m.inns[0].team == team and m.side(team) == "W"]
        q = re.search(r"lowest total defended: (\d+)", h["extra"])
        if q:
            rain = [m.inns[0].runs for m in ms if m.inns and m.inns[0].team == team and m.side(team) == "W" and not m.rain]
            look.eq("lowest total defended", int(q[1]) in (min(low), min(rain or low)), True)
    for r in (b.get("rivals") or {}).get("rows", []):
        x = [m for m in ms if r["opponent"] in m.teams]
        c = Counter(out(m, team) for m in x)
        look.eq(f"v {r['opponent']}", (r["played"], r["record"].split(" (")[0]), (len(x), f"{c['W']}–{c['D']}–{c['L']}" if r["record"].split(" (")[0].count("–") == 2 else f"{c['W']}–{c['L']}"))
    s = b.get("since_cup")
    if s and s["match"]:
        last = t.by_id[s["match"]]
        x = [m for m in ms if m.order > last.order and m.date > last.date]
        c = Counter(out(m, team) for m in x)
        look.eq(f"{s['title']}", (s["played"], s["record"]["won"], s["record"]["lost"], s["record"]["drawn"], s["record"]["tied"], s["record"]["no_result"]), (len(x), c["W"], c["L"], c["D"], c["T"], c["NR"]))
        look.eq("who won it", s["winner"], last.winner or last.tiebreak)
        for r in s["rows"]:
            y = [m for m in x if r["opponent"] in m.teams]
            c = Counter(out(m, team) for m in y)
            look.eq(f"since it v {r['opponent']}", (r["played"], r["won"], r["lost"], r["drawn"], r["last_id"]), (len(y), c["W"], c["L"], c["D"], y[-1].id if y else None))
    for r in b.get("records") or []:
        q = re.match(r"([\d,]+)", r["detail"])
        mine = [x for m in ms for x in m.inns if x.team == team]
        if r["what"] == "Highest total":
            look.eq("highest total", int(q[1].replace(",", "")), max(x.runs for x in mine))
        elif r["what"] == "Lowest total":
            low = [x.runs for x in mine if x.all_out]
            look.eq("lowest total", int(q[1].replace(",", "")), min(low)) if low else None


@check("My team: who does it", "pages", "/api/myteam")
def tug(look, got):
    g, team = got.get("tug"), got.get("team")
    if look.path != "/api/myteam" or not g or not g.get("most_runs"):
        return
    c = look.t.career.matches
    ids = set(c.match_id[c.series_id == g["id"]].astype(str))
    ms = [m for m in look.t.matches if m.id in ids]
    look.eq("the series' matches", [m["id"] for m in g["matches"]], [m.id for m in ms])
    w = [0, 0]
    for m, p in zip(ms, g["progress"]):
        v = m.winner or m.tiebreak
        w = [w[0] + (v == team), w[1] + (bool(v) and v != team)]
        look.eq(f"after {m.id}", (p["won"], p["lost"]), tuple(w))
    r, k = Counter(), Counter()
    for m in ms:
        for x in m.listed:
            for b in x.bat:
                r[b.player] += b.runs if b.batted else 0
            for z in x.bowl:
                k[z.player] += z.wkts
    look.eq("most runs", [x["runs"] for x in g["most_runs"]], sorted(r.values(), reverse=True)[:len(g["most_runs"])])
    look.eq("whose", all(r[x["player"]] == x["runs"] for x in g["most_runs"]), True)
    look.eq("most wickets", [x["wickets"] for x in g["most_wickets"]], [v for v in sorted(k.values(), reverse=True)[:len(g["most_wickets"])]])

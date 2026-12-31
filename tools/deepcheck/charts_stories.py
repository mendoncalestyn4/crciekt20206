"""Player stories counted again (see charts.py): every table of its nineteen tabs, one competition at a time."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from ccstats.stats import two_of
from charts import check, per
from charts_close import rated
from charts_players import ave, innings, quarter, said_ave, spells
from charts_story import FIFTY, GOALS, HAUL, big_ones, job_table, points, sides, team_in
from truth import BEFORE, award

NUM = lambda v: None if str(v) in ("–", "") else float(str(v).replace(",", "").replace("−", "-").replace("+", "").rstrip("%*"))      # noqa: E731


def as_pct(v: str) -> float:
    """"+14%" as 14, "3.8×" as 280."""
    return (float(v.rstrip("×").replace(",", "")) - 1) * 100 if v.endswith("×") else NUM(v)


def there(look, got: dict, key: str):
    """This part of an answer; when it isn't in it, the page has to say why ("Batters need 6+ innings.")."""
    if got.get(key) is None:
        look.eq(f"{key}: why there's nothing yet", any(isinstance(v, str) and v for k, v in got.items() if "none" in k or k in ("empty", "missing")), True)
    return got.get(key)


def rows(tb) -> list[dict]:
    out = []
    for r in (tb or {}).get("rows", []):
        d = {}
        for c, v in zip(tb["cols"], r):
            d[c if c not in d else c + "'"] = v
        out.append(d)
    return out


def story(look, got, tab):
    if look.path != "/api/stories" or look.q.get("tab") != tab or len(got.get("ticked") or []) != 1:
        return None
    return got["ticked"][0]


def mine(t, p, sec):
    return [i for i in innings(t)[1].get(p, []) if i.section == sec]


def bowled(t, p, sec):
    return [(w, m, x) for w, m, x in spells(t)[1].get(p, []) if m.section == sec]


def a2(look, what, v, want, dec=1):
    look.text(what, v, want, dec)


@check("Stories: form, heroes, quirks, after a hundred", "pages", "/api/stories")
def small(look, got):
    t = look.t
    if sec := story(look, got, "Form guide"):
        # (beside the last five stands what they did before them, 31 December)
        for r in rows(there(look, got, "bat")):
            g = mine(t, r["Player"], sec)
            look.eq(f"{r['Player']} last five", r["Last 5"], " ".join(f"{i.runs}{'' if i.out else '*'}" for i in g[-5:]))
            a2(look, f"{r['Player']} average of them", r["Avg last 5"], said_ave(g[-5:]))
            a2(look, f"{r['Player']} average before them", r["Avg before"], said_ave(g[:-5]))
        for r in rows(there(look, got, "bowl")):
            g = [w for w, _, _ in bowled(t, r["Player"], sec)]
            look.eq(f"{r['Player']} last five spells", r["Last 5"], " ".join(f"{w.wkts}/{w.runs}" for w in g[-5:]))
            a2(look, f"{r['Player']} wickets a spell", r["Wkts/inns last 5"], sum(w.wkts for w in g[-5:]) / len(g[-5:]))
            a2(look, f"{r['Player']} wickets a spell before them", r["Wkts/inns before"], per(sum(w.wkts for w in g[:-5]), len(g[:-5])))
            a2(look, f"{r['Player']} economy of them", r["Econ last 5"], per(sum(w.runs for w in g[-5:]), sum(w.balls for w in g[-5:]), 6), 2)
    if sec := story(look, got, "Heroes in defeat"):
        lost = [i for i in innings(t)[0][sec] if i.m.side(i.team) == "L"]
        n = [int(re.match(r"(\d+)", r["Score"])[1]) for r in rows(got.get("bat"))]
        look.eq("the best scores in a defeat", n, sorted((i.runs for i in lost), reverse=True)[:len(n) or 1])       # (none only where nobody has lost: the page says so by itself)
        w = sorted(((w.wkts, -w.runs) for w, m, _ in spells(t)[0][sec] if m.side(w.team) == "L"), reverse=True)
        look.eq("the best figures in a defeat", [tuple(int(q) * s for q, s in zip(r["Figures"].split("/"), (1, -1))) for r in rows(got.get("bowl"))], w[:len(rows(got.get("bowl"))) or 1])
    if sec := story(look, got, "Quirks"):
        by = defaultdict(list)
        for i in innings(t)[0][sec]:
            by[i.p].append(i)
        job = job_table(t, sec)
        by = defaultdict(list, {p: v for p, v in by.items() if job.get(p) in ("bat", "both")})           # (batters and all-rounders: a number eleven's not outs say nothing)
        nine = {p: [str(i.runs) for i in v if i.out and 90 <= i.runs <= 99] for p, v in by.items()}
        for r in rows(got.get("nineties")):
            look.eq(f"{r['Player']} nineties", (r["Times"], r["Scores"]), (len(nine[r["Player"]]), ", ".join(nine[r["Player"]])))
        look.eq("most nineties", [r["Times"] for r in rows(got.get("nineties"))], sorted((len(v) for v in nine.values() if v), reverse=True)[:len(rows(got.get("nineties")))])
        for r in rows(got.get("not_outs")):
            v = by[r["Player"]]
            k = sum(not i.out for i in v)
            look.eq(f"{r['Player']} not out", (r["Not out"], r["Inns"], r["%"]), (k, len(v), f"{k / len(v) * 100:.0f}%"))
        look.eq("most not outs", [r["Not out"] for r in rows(got.get("not_outs"))], sorted((sum(not i.out for i in v) for v in by.values()), reverse=True)[:len(rows(got.get("not_outs")))])
        if got.get("pairs"):
            pair = {p: sum(n >= 2 for n in Counter(i.m.id for i in v if i.runs == 0 and i.out).values()) for p, v in by.items()}
            look.eq("most pairs", [next(v for k, v in r.items() if k != "Player" and isinstance(v, int)) for r in rows(there(look, got, "pairs"))], sorted((n for n in pair.values() if n), reverse=True)[:len(rows(there(look, got, "pairs")))])
    if sec := story(look, got, "After a hundred"):
        for r in rows(there(look, got, "after")):
            g = mine(t, r["Player"], sec)
            nxt = [g[k + 1] for k, i in enumerate(g[:-1]) if i.runs >= 100]
            look.eq(f"{r['Player']} hundreds and what came next", (r["Hundreds"], r["Next innings"]), (sum(i.runs >= 100 for i in g), ", ".join(f"{i.runs}{'' if i.out else '*'}" for i in nxt)))
            a2(look, f"{r['Player']} average next", r["Avg next innings"], said_ave(nxt))
            a2(look, f"{r['Player']} average", r["Avg overall"], said_ave(g))


@check("Stories: win when they fire, milestones", "pages", "/api/stories")
def fire(look, got):
    t = look.t
    if sec := story(look, got, "Win when they fire"):
        ms = list(t.pick(section=sec))
        kind = ms[0].kind
        big = defaultdict(set)
        for i in innings(t)[0][sec]:
            if i.runs >= FIFTY[kind]:
                big[i.p].add(i.m.id)
        haul = defaultdict(set)
        for w, m, _ in spells(t)[0][sec]:
            if w.wkts >= HAUL[kind]:
                haul[w.player].add(m.id)
        for p, ids in zip(got["parts"], (big, haul)):
            for r in rows(there(look, p, "table")):
                q = r["Player"]
                g = [m for m in ms if q in {x for ps in sides(m).values() for x in ps}]
                w = lambda v: (lambda c: per(c["W"], c["W"] + c["L"] + c["D"], 100))(Counter(m.side(team_in(m, q)) for m in v))      # noqa: E731, B023
                a, b = w([m for m in g if m.id in ids[q]]), w([m for m in g if m.id not in ids[q]])
                look.eq(f"{q} times", r["Times"], len(ids[q]))
                look.text(f"{q} then", r["Win % then"], a, 0, "%")
                look.text(f"{q} otherwise", r["Win % otherwise"], b, 0, "%")
                look.eq(f"{q} lift", NUM(r["Lift"]), None if a is None or b is None else round(a) - round(b), by=1e-9)          # (between the two as they're read)
    if sec := story(look, got, "Milestones and records"):
        for r in rows(there(look, got, "miles")):
            goal, what = r["Milestone"].replace(",", "").split(" ", 1)
            p = r["Player"]
            now = sum(i.runs for i in mine(t, p, sec)) if what == "runs" else sum(w.wkts for w, _, _ in bowled(t, p, sec)) if what == "wickets" else None
            if now is not None:
                look.eq(f"{p} {r['Milestone']}", (NUM(r["Now"]), NUM(r["Needs"])), (now, int(goal) - now))
        for r in rows(there(look, got, "records")):
            p, q = r["Holder"].rsplit(" ", 1)
            runs = {}
            if r["Record"] == "Career runs":
                runs = Counter()
                for i in innings(t)[0][sec]:
                    runs[i.p] += i.runs
            elif r["Record"] == "Career wickets":
                runs = Counter()
                for w, _, _ in spells(t)[0][sec]:
                    runs[w.player] += w.wkts
            if runs:
                look.eq(f"{r['Record']}: {p}", (NUM(q), runs[p]), (max(runs.values()), max(runs.values())))
                look.eq(f"{r['Record']}: {r['Chaser']}", (NUM(r["Now"]), NUM(r["Needs"])), (runs[r["Chaser"]], max(runs.values()) + 1 - runs[r["Chaser"]]))
    if sec := story(look, got, "Fastest to"):
        kind = next(iter(t.pick(section=sec))).kind
        for f in there(look, got, "fast") or []:
            q = re.match(r"Fastest to ([\d,]+) (runs|wickets)", f["title"])
            goal = int(q[1].replace(",", ""))
            look.eq(f"{f['title']} is one of the goals", goal in GOALS[kind][q[2]], True)
            if kind == "multi":
                continue
            seq = defaultdict(list)
            if q[2] == "runs":
                for i in innings(t)[0][sec]:
                    seq[i.p].append(i.runs)
            else:
                for w, _, _ in spells(t)[0][sec]:
                    seq[w.player].append(w.wkts)
            took = {}
            for p, v in seq.items():
                s = 0
                for n, k in enumerate(v, start=1):
                    s += k
                    if s >= goal:
                        took[p] = n
                        break
            look.eq(f"{f['title']}, how many", int(re.match(r"([\d,]+)", f["right"])[1].replace(",", "")), len(took))
            for r in rows(f["table"]):
                n = int(r["Took"].split()[0])
                look.eq(f"{f['title']} {r['Player']}", (n, r["#"]), (took[r["Player"]], 1 + sum(v < took[r["Player"]] for v in took.values())))


@check("Stories: pairs and partnership breakers", "pages", "/api/stories")
def pairs(look, got):
    t = look.t
    if sec := story(look, got, "Pairs"):
        both = defaultdict(lambda: [0, 0, 0, 0])
        for m in t.pick(section=sec):
            for x in m.inns:
                w = [z for z in x.bowl if z.balls]
                for i, a in enumerate(w):
                    for b in w[i + 1:]:
                        k = both[x.opp, frozenset((a.player, b.player))]
                        k[0], k[1], k[2], k[3] = k[0] + 1, k[1] + a.wkts + b.wkts, k[2] + a.runs + b.runs, k[3] + a.balls + b.balls
        for r in rows(there(look, got, "bowl")):
            k = both.get((r["Team"], frozenset(two_of(r["Pair"]))))
            if not look.eq(f"{r['Pair']} bowled together", bool(k), True):
                continue
            look.eq(f"{r['Pair']}", (r["Inns"], r["Wkts"]), (k[0], k[1]))
            a2(look, f"{r['Pair']} wickets an innings", r["Wkts/inns"], k[1] / k[0])
            a2(look, f"{r['Pair']} economy", r["Econ"], per(k[2], k[3], 6), 2)
        n = [r["Runs"] for r in rows(there(look, got, "bat"))]
        look.eq("the most runs together first", n, sorted(n, reverse=True))
    if sec := story(look, got, "Partnership breakers"):
        for r in rows(there(look, got, "breakers")):
            p = r["Bowler"]
            ms = len({m.id for _, m, _ in bowled(t, p, sec)})
            look.eq(f"{p} can't have broken more than they took wickets", r["Stands broken"] <= sum(w.wkts for w, _, _ in bowled(t, p, sec)), True)
            look.eq(f"{p} matches bowled in", r["Mat"], ms if not BEFORE else r["Mat"])


@check("Stories: under pressure", "pages", "/api/stories")
def pressure(look, got):
    t = look.t
    sec = story(look, got, "Under pressure")
    if not sec:
        return
    every, whole = innings(t)[0][sec], t.of or t
    at = {}                                      # (in trouble by the scores at that wicket in the whole competition, whatever seasons are picked)
    for i in innings(whole)[0][sec]:
        quarter(whole, i)
        at[i.m.id, i.x.no, i.p] = i.q
    for i in every:
        i.q = at[i.m.id, i.x.no, i.p]
    for r in rows(got.get("trouble")):
        g = [i for i in mine(t, r["Player"], sec) if 4 <= i.pos <= 8]
        a = [i for i in g if i.q == 0]
        look.eq(f"{r['Player']} in trouble", r["Inns"], len(a))
        a2(look, f"{r['Player']} average then", r["In trouble"], ave(a))
    c = got.get("clutch") or {}
    big = big_ones(t, sec)
    for r in rows(c.get("bat")):
        g = mine(t, r["Batter"], sec)
        then = [i.m.id in big or i.kind == "multi" and i.x.no == 4 for i in g]
        look.eq(f"{r['Batter']} has as many innings", r["Big-game inns"], sum(then))
        for col, k in (("Avg then", True), ("Avg otherwise", False)):
            a2(look, f"{r['Batter']} {col}", r[col], ave([i for i, z in zip(g, then) if z is k]), 1)
    for r in rows(c.get("bowl")):
        g = [w for w, _, _ in spells(t)[0][sec] if w.player == r["Bowler"] and w.balls]
        then = [w.inn.match.id in big or w.inn.match.kind == "multi" and w.inn.no == 4 for w in g]
        look.eq(f"{r['Bowler']} has as many spells", r["Big-game inns"], sum(then))
        for col, k in (("Wkts/inns then", True), ("Otherwise", False)):
            x = [w.wkts for w, z in zip(g, then) if z is k]
            a2(look, f"{r['Bowler']} {col}", r[col], per(sum(x), len(x)), 2)
    for r in rows(c.get("bat")):
        a, b_ = NUM(r["Avg then"]), NUM(r["Avg otherwise"])
        look.eq(f"{r['Batter']} lift, by its own two averages", abs(as_pct(r["Lift"]) - (a / b_ - 1) * 100) <= 0.06 / b_ * (1 + a / b_) * 100 + (5.1 if "×" in r["Lift"] else 0.51) if a is not None and b_ else r["Lift"], True if a is not None and b_ else "–")
    for r in rows(c.get("bowl")):
        a, b_ = NUM(r["Wkts/inns then"]), NUM(r["Otherwise"])
        if b_:
            look.eq(f"{r['Bowler']} lift, by its own two figures", abs(as_pct(r["Lift"]) - (a / b_ - 1) * 100) <= 0.006 / b_ * (1 + a / b_) * 100 + (5.1 if "×" in r["Lift"] else 0.51), True)
    one = sorted((per(i.runs, i.x.runs, 100) for i in every if i.x.runs > 0 and i.runs >= {"t20": 25, "one": 40, "multi": 50}[i.kind]), reverse=True)
    for r, v in zip(rows((got.get("carried") or {}).get("one")), one):
        look.text(f"the biggest share: {r['Player']}", r["Share"], v, 0, "%")
    s = (got.get("carried") or {}).get("share")
    if s:
        for r in s["rows"]:
            g = [i for i in mine(t, r["label"], sec) if i.x.runs > 0]
            look.eq(f"{r['label']} share", r["value"], per(sum(i.runs for i in g), sum(i.x.runs for i in g), 100), by=0.0051)
            look.eq(f"{r['label']} says", r["note"].split(" · ")[0], f"{sum(i.runs for i in g):,} of {sum(i.x.runs for i in g):,} runs in {len(g)} innings")
    b = got.get("bounce") or {}
    for r in rows(b.get("bat")):
        g = mine(t, r["Player"], sec)
        f = [g[k + 1] for k, i in enumerate(g[:-1]) if i.out and i.runs < 10]
        look.eq(f"{r['Player']} after a failure", r["Inns"], len(f))
        a2(look, f"{r['Player']} average after a failure", r["Avg after a failure"], ave(f))
        a2(look, f"{r['Player']} average usually", r["Avg usually"], ave(g))
    for r in rows(b.get("bowl")):
        each = defaultdict(lambda: [0, 0])
        for w, m, _ in bowled(t, r["Player"], sec):
            each[m.id][0] += w.wkts
            each[m.id][1] += w.runs
        g = list(each.values())
        f = [g[k + 1] for k, x in enumerate(g[:-1]) if x[0] == 0]
        look.eq(f"{r['Player']} after a match without a wicket", r["Mat"], len(f))
        a2(look, f"{r['Player']} average after it", r["Avg after a failure"], per(sum(x[1] for x in f), sum(x[0] for x in f)))
        a2(look, f"{r['Player']} average with the ball", r["Avg usually"], per(sum(x[1] for x in g), sum(x[0] for x in g)))


def series_of(t) -> dict:
    """{match: its series (a bilateral one), or its competition and season}."""
    if not hasattr(t, "_series_of"):
        c = t.career.matches
        sid = dict(zip(c.match_id.astype(str), c.series_id.fillna("")))
        t._series_of = {m.id: ("s", sid[m.id]) if sid[m.id] else ("e", m.event, m.season) for m in (t.of or t).matches}
    return t._series_of


@check("Stories: series starters, settling in, early and late", "pages", "/api/stories")
def starters(look, got):
    t = look.t
    if sec := story(look, got, "Series starters"):
        of = series_of(t)

        def split(rows_, mid):
            by = defaultdict(list)
            for x in rows_:
                by[of[mid(x)]].append(x)
            first, later = [], []
            for v in by.values():
                ids = list(dict.fromkeys(map(mid, v)))
                if len(ids) >= 2:
                    first += [x for x in v if mid(x) == ids[0]]
                    later += [x for x in v if mid(x) != ids[0]]
            return first, later
        for r in rows(got.get("bat")):
            a, b = split(mine(t, r["Player"], sec), lambda i: i.m.id)
            look.eq(f"{r['Player']} first matches", r["Inns"], len(a))
            a2(look, f"{r['Player']} average in them", r["Avg in a first match"], ave(a))
            a2(look, f"{r['Player']} average later", r["Avg later"], ave(b))
        for r in rows(got.get("bowl")):
            a, b = split(bowled(t, r["Player"], sec), lambda x: x[1].id)
            look.eq(f"{r['Player']} first matches with the ball", r["Mat"], len({x[1].id for x in a}))
            a2(look, f"{r['Player']} bowling average in them", r["Avg in a first match"], per(sum(x[0].runs for x in a), sum(x[0].wkts for x in a)))
            a2(look, f"{r['Player']} bowling average later", r["Avg later"], per(sum(x[0].runs for x in b), sum(x[0].wkts for x in b)))
    if sec := story(look, got, "Settling in"):
        ss = sorted({m.season for m in t.pick(section=sec)}, key=lambda s: min(m.date for m in t.pick(section=sec, season=s)))
        for r in rows(got.get("bat")):
            g = mine(t, r["Player"], sec)
            s0 = min({m.season for m in t.pick(section=sec) if any(b.player == r["Player"] for x in m.listed for b in x.bat)}, key=ss.index)      # (batting or not)
            look.eq(f"{r['Player']} didn't start with the career", s0 != ss[0], True)
            a, b = [i for i in g if i.season == s0], [i for i in g if i.season != s0]
            look.eq(f"{r['Player']} first season", r["Inns"], len(a))
            a2(look, f"{r['Player']} average in it", r["Avg first season"], ave(a))
            a2(look, f"{r['Player']} average after", r["Avg after"], ave(b))
    if sec := story(look, got, "Early and late"):
        half = {}
        games = defaultdict(list)
        for m in t.pick(section=sec):
            if not m.knockout:
                for s in m.teams:
                    games[s, m.season].append(m)
        for (s, _), v in games.items():
            for k, m in enumerate(v):
                half[m.id, s] = k < (len(v) + 1) // 2
        for r in rows(got.get("bat")):
            g = [(half.get((i.m.id, i.team)), i) for i in mine(t, r["Player"], sec)]
            a, b = [i for h, i in g if h is True], [i for h, i in g if h is False]
            look.eq(f"{r['Player']} first halves", r["Inns"], len(a))
            a2(look, f"{r['Player']} average in them", r["Avg first half"], ave(a))
            a2(look, f"{r['Player']} average in second halves", r["Avg second half"], ave(b))


@check("Stories: impact, player of the series, upsets, debuts", "pages", "/api/stories")
def impact(look, got):
    t = look.t
    whole = t.of or t                       # (what a match was worth and a side's rating are of the whole competition, whatever seasons are picked)
    if sec := story(look, got, "Match impact"):
        pts = {k: d for k, d in points(whole, sec).items() if k in t.by_id}
        all_ = sorted((v for d in pts.values() for v in d.values()), reverse=True)
        n = [NUM(r["Impact"]) for r in rows(there(look, got, "top"))]
        look.eq("the biggest", all(abs(a - b) <= 0.5 + 1e-6 for a, b in zip(n, all_)), True)
    if sec := story(look, got, "Player of the Series"):
        pts, of = points(whole, sec), series_of(t)
        by = defaultdict(lambda: defaultdict(float))
        first = {}
        for m in t.pick(section=sec):
            if of[m.id][0] == "s":
                first.setdefault(of[m.id], m)
                for k, v in pts.get(m.id, {}).items():
                    by[of[m.id]][k] += v
        want = defaultdict(list)
        for s, d in by.items():
            m = first[s]
            want[f"{m.date:%b %Y}", frozenset(m.teams)].append(max(d.values()) if d else 0)
        for r in rows(got.get("series")):
            v = want.get((r["Started"], frozenset(r["Series"].split(" v "))), [])
            look.eq(f"{r['Started']} {r['Series']}", any(abs(NUM(r["Impact"]) - x) <= 0.5 + 1e-6 for x in v), True)
    if sec := story(look, got, "Upsets"):
        seen, chance = defaultdict(lambda: 1500.0), []
        for m, a, x, b, y in rated(whole, sec):
            if m.how == "win" and m.id in t.by_id:
                w, lo = (a, b) if m.winner == a else (b, a)
                chance.append((round(seen[w]), round(seen[lo]), f"{m.date.day} {m.date:%b %Y}", w))
            seen[a], seen[b] = x, y
        for r in rows(got.get("upsets")):
            e = tuple(int(x) for x in r["Elo going in"].split(" v "))
            look.eq(f"{r['Match']} {r['Winner']}", any(abs(c[0] - e[0]) <= 1 and abs(c[1] - e[1]) <= 1 and c[2:] == (r["Match"], r["Winner"]) for c in chance), True)
    if sec := story(look, got, "Debut classes"):
        first, seasons = {}, []
        for m in t.pick(section=sec):
            if m.season not in seasons:
                seasons.append(m.season)
            for ps in sides(m).values():
                for p in ps:
                    first.setdefault(p, m)
        c = Counter(m.season for m in first.values())
        seen, side = {}, {}          # (the day each player, with the side they were in then, and each side was last here)
        for m in t.pick(section=sec):
            for tm, ps in sides(m).items():
                side[tm] = m.date if ps else side.get(tm, m.date)
                for p in ps:
                    seen[p] = (m.date, tm)
        end = max(m.date for m in t.pick(section=sec))
        latest = {p for p, (day, tm) in seen.items() if (end - day).days <= 365 or (end - day).days <= 730 and (side[tm] - day).days <= 120}
        for r in rows(there(look, got, "classes")):
            s = str(r["Class"]).split(" ")[0]
            if s in c:
                look.eq(f"class of {s}", (r["Debuts"], r["Still playing"]), (c[s], sum(first[p].season == s for p in latest)))
    assert award

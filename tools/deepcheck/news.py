"""Check 70: is every alert true, said once, and none missing? news.py OUT --made=A-B [--part=K/N] [--procs=3] [--years=2] [--scale=0.4] [--batches=30]   or   news.py OUT --home=HOME [--batches=30]

A career is taken in the way it comes: the first half at once, then the rest in bunches of one to ten matches. After each, what the site says pops up (ccstats/alerts.py) is set beside what separate code, in plain Python
from the scorecards read so far, says should: series and titles won, runs of wins and defeats, going to No. 1, landmarks, career bests, hot streaks and lean spells. Races, long waits and the top 10 are held to their own
numbers. Then the Inbox's messages the same way: every series' score, every landmark within reach, how each plan went as its match's own page has it."""

from __future__ import annotations

import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
RUNS = (500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000)
WICKETS = (50, 75, 100, 150, 200, 250, 300, 400, 500)
GAMES = (50, 75, 100, 150, 200, 250, 300)
HUNDREDS = (5, 10, 15, 20, 25, 30, 40, 50)
HOT = {"t20": (30, 2), "one": (50, 3), "multi": (50, 3)}             # runs three times running, wickets in three matches running
LOW = {"t20": 10, "one": 15, "multi": 15}                            # out for under this five times running
A_SCORE = {"t20": 30, "one": 50, "multi": 50}                       # what a bowler's best with the bat has to be before it's news
SAID = {"The Hundred": "Hundred games", "List A": "one-day games", "First-class": "first-class games"}


def tail(flags: list) -> int:
    n = 0
    while n < len(flags) and flags[-1 - n]:
        n += 1
    return n


class Had:
    """What everybody had done up to now, one match after another (in the order they were played)."""

    def __init__(self, t, mine: list[str], jobs):
        self.t, self.mine, self.jobs = t, mine, jobs
        self.kind = {m.section: m.kind for m in t.matches}
        self.last = max(range(len(t.matches)), default=0)

    def expected(self, just: set, before: dict) -> dict:
        """{key: text} that should pop up when `just` (match ids) have come in. `before`: the key of everything said already (so nothing is said twice)."""
        t, out = self.t, {}
        ms = t.matches
        for team in self.mine:
            own = [m for m in ms if team in m.teams]
            here = [m for m in own if m.id in just]
            for m in here:
                if m.stage == "Final" and m.knockout and (m.winner or m.tiebreak) == team:
                    out["title", team, m.event, m.season] = f"{team} win the {m.event} {m.season}."
            for f in {m.format for m in here}:
                res = [(m.side(team), m.id) for m in own if m.format == f and m.side(team) != "N"]
                if not res:
                    continue
                run = tail([r == res[-1][0] for r, _ in res])
                new = sum(i in just for _, i in res[-run:])
                marks = [k for k in {"W": (3, 5, 10), "L": (3,)}.get(res[-1][0], ()) if run - new < k <= run]
                if marks:
                    out["run", team, f, marks[-1], res[-run][1]] = f"{team} have {'won' if res[-1][0] == 'W' else 'lost'} {run} {SAID.get(f, f + 's')} in a row."
        runs, wk, games, tons = Counter(), Counter(), Counter(), Counter()
        best, haul, inns, spells = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
        for m in ms:
            took, made, there = defaultdict(int), defaultdict(list), defaultdict(set)
            conceded = defaultdict(list)
            for x in m.listed:
                for b in x.bat:
                    there[b.player].add(b.team)
                    if b.batted:
                        made[b.player].append(b)
                for w in x.bowl:
                    there[w.player].add(w.team)
                    if w.balls or w.runs or w.wkts:
                        took[w.player] += w.wkts
                        conceded[w.player].append((w.wkts, w.runs))
            ours = {p for p, s in there.items() if s & set(self.mine)} if m.id in just else set()
            sec, job = m.section, self.jobs(m.section)
            for p in there:
                bats = [b for x in m.listed for b in x.bat if b.player == p]
                if bats:
                    games[sec, p] += 1
                if bats and p in ours and games[sec, p] in GAMES:
                    out["mile", m.id, p, "games"] = f"{p} plays match number {games[sec, p]} ({sec})."
            for p, v in made.items():
                a, n = sum(b.runs for b in v), sum(b.runs >= 100 for b in v)
                was, had = runs[sec, p], tons[sec, p]
                runs[sec, p] += a
                tons[sec, p] += n
                if p in ours:
                    for s in RUNS:
                        if was < s <= was + a:
                            out["mile", m.id, p, "runs", s] = f"{p} passes {s:,} runs ({sec})."
                    for s in HUNDREDS:
                        if had < s <= had + n:
                            out["mile", m.id, p, "tons", s] = f"{p} makes hundred number {s} ({sec})."
                    old = [r for d, r in best[m.format, p] if d < m.date]
                    top = max(b.runs for b in v)
                    if len(old) >= 5 and top > max(old) and (job.get(p) != "bowl" or top >= A_SCORE[m.kind]):
                        out["best", m.id, p, "bat"] = f"{p} makes {top}, a career best in {SAID.get(m.format, m.format + 's')} (was {max(old)})."
                best[m.format, p] += [(m.date, b.runs) for b in v]
                inns[sec, p] += [(m.id, b.runs, bool(b.out), x.no) for x in m.listed for b in x.bat if b.player == p and b.batted]
            for p, n in took.items():
                was = wk[sec, p]
                wk[sec, p] += n
                if p in ours:
                    for s in WICKETS:
                        if was < s <= was + n:
                            out["mile", m.id, p, "wickets", s] = f"{p} reaches {s} wickets ({sec})."
                    old = [(q, i) for d, q, i in haul[m.format, p] if d < m.date]
                    a, b = max(conceded[p], key=lambda z: (z[0], -z[1])), max((q for q, _ in old), key=lambda z: (z[0], -z[1]), default=None)
                    if len({i for _, i in old}) >= 5 and a[0] >= (3 if job.get(p) == "bat" else 1) and (a[0], -a[1]) > (b[0], -b[1]):
                        out["best", m.id, p, "ball"] = f"{p} takes {a[0]}/{a[1]}, career-best bowling in {SAID.get(m.format, m.format + 's')} (was {b[0]}/{b[1]})."
                haul[m.format, p] += [(m.date, q, m.id) for q in conceded[p]]
                spells[sec, p].append((m.id, n))
        now = [m for m in ms if m.id in just]
        for sec in {m.section for m in now}:
            kind, job = self.kind[sec], self.jobs(sec)
            for p in {b.player for m in now if m.section == sec for x in m.listed for b in x.bat if b.team in self.mine} | {w.player for m in now if m.section == sec for x in m.inns for w in x.bowl if w.team in self.mine}:
                v = inns[sec, p]
                if v and v[-1][0] in just and job.get(p) != "bowl":
                    n = tail([r >= HOT[kind][0] for _, r, _, _ in v])
                    if n >= 3:
                        out["hot", sec, p, v[-n][0], v[-n][3]] = f"{p} has {n} scores of {HOT[kind][0]}+ in a row in {sec} ({', '.join(str(r) for _, r, _, _ in v[-n:])})."
                    u = [z for z in v if z[2] or z[1] >= LOW[kind]]
                    n = tail([r < LOW[kind] for _, r, _, _ in u])
                    if n >= 5:
                        out["low", sec, p, u[-n][0], u[-n][3]] = f"{p} has been out {n} times in a row for under {LOW[kind]} in {sec} ({', '.join(str(r) for _, r, _, _ in u[-n:])})."
                v = spells[sec, p]
                if v and v[-1][0] in just and job.get(p) != "bat":
                    n = tail([k >= HOT[kind][1] for _, k in v])
                    if n >= 3:
                        out["hot ball", sec, p, v[-n][0]] = f"{p} has taken {HOT[kind][1]}+ wickets in {n} matches in a row in {sec} ({', '.join(str(k) for _, k in v[-n:])})."
                    n = tail([k == 0 for _, k in v])
                    if n >= 5:
                        out["low ball", sec, p, v[-n][0]] = f"{p} has gone {n} matches in a row without a wicket in {sec}."
        return {k: v for k, v in out.items() if k not in before}


#: which of the site's alerts are counted again word for word (the others by their own numbers)
WORDED = {"Title won!", "On a roll", "A losing run", "Milestone reached", "Career best", "Hot streak", "A lean spell"}


def series_won(t, team: str, just: set, before: set) -> dict:
    """{series: its text} for the series the side has won by the matches just in: more than half of its length, or ahead when it's over."""
    c, out = t.career.matches, {}
    sid, size = dict(zip(c.match_id.astype(str), c.series_id.fillna("").astype(str))), dict(zip(c.match_id.astype(str), c.series_length))
    by = defaultdict(list)
    for m in t.matches:
        if team in m.teams and sid.get(m.id):
            by[sid[m.id]].append(m)
    for s, g in by.items():
        if not any(m.id in just for m in g) or (team, s) in before:
            continue
        n = next((int(size[m.id]) for m in g if size[m.id] == size[m.id] and size[m.id]), 0)
        a, b = (sum((m.winner or m.tiebreak) == x for m in g) for x in (team, g[0].other(team)))
        if n >= 2 and (a > n // 2 or len(g) >= n and a > b):
            out[team, s] = f"{team} win the {g[0].format} series against {g[0].other(team)} {a}–{b}."
    return out


def grown(work: Path, note, seed: int, batches: int, count: Counter, years: float, scale: float) -> None:
    import shutil

    import makecareer as MC
    from charts_story import job_table
    from truth import read as told
    from ccstats import alerts as AL
    from ccstats.local import CareerStore, Watcher
    facts = MC.make(seed, work / "all", years=int(years), scale=scale)
    cards = sorted((work / "all").glob("*.txt"), key=lambda f: f.stat().st_mtime)
    rnd = random.Random(seed)
    here, home = work / "Scorecards", work / "home"
    here.mkdir()
    half = len(cards) // 2
    for f in cards[:half]:
        shutil.copy2(f, here)
    w = Watcher(CareerStore(home))
    w.create("Random", here)
    c, st = w.store.load("Random")
    played = set(c.matches.home) | set(c.matches.away)
    mine = [x for x in dict.fromkeys(facts["my_teams"]) if x in played]
    st.my_teams, st.teams_asked = mine, True
    w.store.save_settings(st)
    seen, said, won = None, {}, set()
    _, seen = AL.check(c, list(c.matches.source), mine, [], None)
    known = set(c.matches.match_id.astype(str))
    t = told(home, "Random", career=c)
    said.update(Had(t, mine, lambda s: job_table(t, s)).expected(known, {}))
    won |= {k for team in mine for k in series_won(t, team, known, won)}
    k = half
    for _ in range(batches):
        if k >= len(cards):
            break
        n = min(rnd.choice((1, 1, 2, 3, 5, 10)), len(cards) - k)
        for f in cards[k: k + n]:
            shutil.copy2(f, here)
        k += n
        w.sync(str(here))
        c, st = w.store.load("Random")
        c.count_fielding = False
        just = set(c.matches.match_id.astype(str)) - known
        known |= just
        added = list(c.matches.source[c.matches.match_id.astype(str).isin(just)])
        got, seen = AL.check(c, added, mine, [], seen)
        t = told(home, "Random", career=c)
        want = Had(t, mine, lambda s, t=t: job_table(t, s)).expected(just, said)
        said.update(want)
        ours = Counter(want.values())
        for team in mine:
            v = series_won(t, team, just, won)
            won |= set(v)
            ours.update(v.values())
        site = Counter(x["text"] for x in got if x["title"] in WORDED or x["title"] == "Series won")
        count["alerts"] += len(got)
        count["bunches"] += 1
        for x in got:
            count[x["title"]] += 1
        for x in (site - ours).elements():
            note("said, and not so", x, f"seed {seed}, {len(known)} matches, {n} new")
        for x in (ours - site).elements():
            note("never said", x, f"seed {seed}, {len(known)} matches, {n} new")
        again, _ = AL.check(c, added, mine, [], seen)
        for x in again:
            note("said twice", x["text"], f"seed {seed}, {len(known)} matches")
    inbox(home, mine, note, count, seed)


def inbox(home, mine, note, count: Counter, seed) -> None:
    """The Inbox's messages: a series' score and a side's tournament, a landmark within reach, and how each plan went as its match's page has it."""
    import clicks
    import counted
    from truth import read as told
    t = told(home)
    app, live = clicks.site_of(home)
    try:
        app.state.site.career()
        status, box = counted.ask(live.port, "/api/inbox")
        for _ in range(120):
            if status == 200 and not box.get("working"):
                break
            time.sleep(1)
            status, box = counted.ask(live.port, "/api/inbox")
        if status != 200 or box.get("working"):
            return note("the inbox never came", str(status), f"seed {seed}")
        last = max(m.date for m in t.matches)
        ids = [x["id"] for x in box["messages"]]
        if len(ids) != len(set(ids)):
            note("the same message twice", str(len(ids) - len(set(ids))), f"seed {seed}")
        runs, wk = Counter(), Counter()
        for m in t.matches:
            for x in m.listed:
                for b in x.bat:
                    if b.batted:
                        runs[m.section, b.player] += b.runs
                for w in x.bowl:
                    wk[m.section, w.player] += w.wkts
        c = t.career.matches
        sid = dict(zip(c.match_id.astype(str), c.series_id.fillna("").astype(str)))
        for x in box["messages"]:
            count[f"inbox: {x['kind']}"] += 1
            team = x["team"]
            if x["kind"] == "result":
                m = t.by_id.get(str(x["match"]))
                g = [z for z in t.matches if team in z.teams and (sid[z.id] == sid[m.id] and sid[m.id] or not sid[m.id] and (z.event, z.season, z.section) == (m.event, m.season, m.section) and not sid[z.id])]
                won = [z.winner or (z.tiebreak if z.how == "tie" else "") for z in g]                 # (a drawn final is a draw, whoever got the cup)
                a, b = sum(z == team for z in won), sum(z not in ("", None, team) for z in won)
                q = re.search(r"(\d+)–(\d+)", x["title"]) or re.search(r"(\d+) won, (\d+) lost", x["title"])
                if not q or (int(q[1]), int(q[2])) != (a, b):
                    note("a score that isn't", f"{x['title']} | counted {a}, {b} of {len(g)}", f"seed {seed} {team}")
                if m.id != g[-1].id:
                    note("not its last match", x["title"], f"seed {seed} {team}")
                if x["date"] != f"{max(z.date for z in g):%Y-%m-%d}":
                    note("another day", f"{x['title']} {x['date']}", f"seed {seed} {team}")
            elif x["kind"] == "milestone":
                q = re.match(r"(.+) needs ([\d,]+) for ([\d,]+) (runs|wickets|matches|hundreds)$", x["title"])
                if q and q[4] in ("runs", "wickets"):
                    has = (runs if q[4] == "runs" else wk)[x["section"], q[1]]
                    need, mark = (int(q[k].replace(",", "")) for k in (2, 3))
                    if has + need != mark or mark not in (250, 25, *RUNS, *WICKETS):
                        note("a landmark that isn't", f"{x['title']}: has {has}", f"seed {seed} {team}")
            elif x["kind"] == "plan":
                s, page = counted.ask(live.port, f"/api/match/{x['match']}")
                plans = [p for p in page.get("plans") or [] if p.get("team") == team]
                q = re.match(r"How the plan went v (.+): (\d+) of (\d+)$", x["title"])
                if not plans or not q or (plans[0]["hits"], plans[0]["judged"]) != (int(q[2]), int(q[3])):
                    note("another plan on the match's page", f"{x['title']} | {[(p.get('hits'), p.get('judged')) for p in plans]}", f"seed {seed} {team}")
                if t.by_id[x["match"]].other(team) != (q[1] if q else ""):
                    note("another side", x["title"], f"seed {seed} {team}")
            old = (last - __import__("pandas").Timestamp(x["date"])).days > 365
            if old and not x["earlier"]:
                note("old news on top", x["title"], f"seed {seed} {team}")
        if box["unread"] != sum(not x["read"] and not x["earlier"] for x in box["messages"]):
            note("unread", str(box["unread"]), f"seed {seed}")
    finally:
        live.stop()


def one(job):
    seed, a, out = job
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    count: Counter = Counter()
    with open(Path(out) / f"news-{seed}.jsonl", "w", encoding="utf-8") as fh:
        def note(kind, what, where):
            count["found: " + kind] += 1
            fh.write(json.dumps(dict(kind=kind, what=what, where=where), ensure_ascii=False) + "\n")
            fh.flush()
        t0 = time.time()
        if a.get("home"):
            from ccstats.local import CareerStore
            st = CareerStore(Path(a["home"]))
            name = max(st.names(), key=lambda n: len(st.load(n)[0].matches))
            inbox(a["home"], list(st.load(name)[1].my_teams), note, count, seed)
        else:
            work = Path(a.get("work", "work")) / f"news-{seed}"
            work.mkdir(parents=True)
            try:
                grown(work, note, seed, int(a.get("batches", 30)), count, float(a.get("years", 2)), float(a.get("scale", 0.4)))
            except Exception as e:      # noqa: BLE001
                import traceback
                note("fell over", f"{type(e).__name__}: {e}", " / ".join(x.strip() for x in traceback.format_exc().splitlines()[-5:-1]))
    print(f"seed {seed}: {dict(count)}, {time.time() - t0:.0f} s", flush=True)
    return count


def main() -> None:
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--")))
    out.mkdir(parents=True, exist_ok=True)
    if a.get("home"):
        total = one((0, a, str(out)))
    else:
        lo, hi = map(int, a["made"].split("-"))
        k, n = map(int, a.get("part", "1/1").split("/"))
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(int(a.get("procs", 3)), maxtasksperchild=1) as pool:
            total = sum(pool.imap_unordered(one, [(s, a, str(out)) for s in range(lo, hi + 1)[k - 1::n]], chunksize=1), Counter())
    print("in all", dict(total))
    sys.exit(1 if any(k.startswith("found") for k in total) else 0)


if __name__ == "__main__":
    main()

"""clicks.py: a reader who clicks at random (deep checks 7, 37 and 63). The harvest (harvest.py) opens every page the way it opens by itself; here everything else that can be picked on it is picked: seasons,
several of them, home or away, opponents, one competition or any together, the innings, a place in the order, another team, another view of the same table ... A pick changes one or two things of the page
before it, as a reader does, so what is offered on one page is what is asked for next. Every answer has to come, whole: nothing "couldn't be worked out", no "nan", no error; and with `--check` the
figures are counted again by the checks that know the page (charts.py), which stop by themselves where a pick isn't theirs to judge.

    python tools/deepcheck/clicks.py HOME OUT --n=2000 [--seed=1] [--only=/api/team,/api/player] [--check]
    python tools/deepcheck/clicks.py --made=11-40 --work=DIR OUT --n=300 [--few=N] [--years=2] [--part=K/N]     # on made-up careers (makecareer.py), a site for each

HOME is a careers' folder (a copy: pages are got ready there). OUT gets clicks.jsonl: the addresses whose answers have something wrong, with what; the program ends 1 when there are any."""

from __future__ import annotations

import json
import os
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("FIXED_REPO") or HERE.parents[1])
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "tools"), str(ROOT / "tests")]
os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
ODD = re.compile(r"(?<![A-Za-z])(nan|NaN|inf|undefined|null|NaT)(?![A-Za-z])|\bNone\b(?! (of|yet|so|in|has|have|were|was|with|here|left|at|to|is|are|this|for)\b)|Traceback|\{[a-z_.]+\}")
FAILED = re.compile(r"[Cc]ouldn[’']t be worked out|Something went wrong|isn[’']t available right now")
NAMES = {"Infinity"}
REACH: dict = {}               # {(page, tab, what was picked): [answers, figures of them counted again]}


class Known:
    """What there is to pick in a career."""

    def __init__(self, career, seed: int):
        m = career.matches
        self.r = random.Random(seed)
        self.career = career
        self.sections = [str(s) for s in m.section.value_counts().index]
        self.seasons = sorted(map(str, m.season.unique()), reverse=True)
        self.teams = [str(t) for t in m.home.value_counts().index]
        self.of = {t: list(dict.fromkeys(m.section[(m.home == t) | (m.away == t)])) for t in self.teams}
        played = career.batting.player.value_counts()
        self.players = [str(p) for p in played.index]
        self.ids = m.match_id.tolist()

    def section(self, team: str = "") -> str:
        """One competition, a few together, or all of a side's: the ones with most matches oftenest."""
        r = self.r
        secs = self.of.get(team) or self.sections
        k = r.random()
        if k < .5:
            return r.choice(secs[:6] if r.random() < .7 else secs)
        if k < .85:
            return "|".join(r.sample(secs[:9], min(len(secs[:9]), r.choice((2, 2, 3)))))
        return "|".join(secs[:12])

    def season(self) -> str:
        r = self.r
        k = r.random()
        return "" if k < .35 else r.choice(self.seasons) if k < .8 else "|".join(sorted(r.sample(self.seasons, min(len(self.seasons), r.choice((2, 3)))), reverse=True))

    def team(self) -> str:
        return self.r.choice(self.teams[:12] if self.r.random() < .7 else self.teams)

    def player(self) -> str:
        n = len(self.players)
        return self.players[min(n - 1, int(n * self.r.random() ** 2.5))]


def offered(got, *path):
    """What a list of an answer offers: plain words, or the ids of its entries."""
    for k in path:
        got = got.get(k) if isinstance(got, dict) else None
    if not isinstance(got, list):
        return []
    return [str(x.get("id", x.get("section", x.get("v", x.get("event", ""))))) if isinstance(x, dict) else str(x) for x in got]


def pages(K: Known) -> dict:
    """{path: {what can be picked: how one is drawn, from the last answer of that page}}; "!" asks for it always."""
    from server import analyticspage, comppage, fixturespage, insightspage, leaderspage, plannerpage, previewpage, seasonpage, storiespage, teampage
    r = K.r
    one = lambda xs, other="": r.choice(xs) if xs else other      # noqa: E731
    some = lambda xs, k=3: "|".join(r.sample(xs, min(len(xs), r.randint(1, k)))) if xs else ""      # noqa: E731
    sec = lambda a, q: K.section(q.get("team") or q.get("mine") or q.get("a") or "")      # noqa: E731
    season = lambda a, q: K.season()      # noqa: E731
    team = lambda a, q: K.team()      # noqa: E731
    tab = lambda tabs: (lambda a, q: one(list(tabs)))      # noqa: E731
    pick = lambda *path: (lambda a, q: one(offered(a, *path)))      # noqa: E731
    many = lambda *path: (lambda a, q: some(offered(a, *path)))      # noqa: E731
    num = lambda lo, hi: (lambda a, q: str(r.randint(lo, hi)))      # noqa: E731
    say = lambda *xs: (lambda a, q: one(list(xs)))      # noqa: E731
    return {
        "/api/team": {"!team": team, "section": sec, "season": season, "venue": say("", "home", "away"), "!tab": tab(teampage.TABS)},
        "/api/teamvteam": {"!a": team, "!b": pick("page", "others"), "section": sec, "season": season, "which": say("any", "each other"), "ground": say("", "home", "away", "neutral")},
        "/api/player": {"!name": lambda a, q: K.player(), "section": lambda a, q: K.section(), "season": season},
        "/api/player_filtered": {"!name": lambda a, q: K.player(), "!section": lambda a, q: K.section(), "season": season, "opps": lambda a, q: some(K.teams[:14]), "series": say("")},
        "/api/player_part": {"!name": lambda a, q: K.player(), "!part": say("countries", "big", "bounce"), "!sections": lambda a, q: K.section()},
        "/api/compare": {"section": lambda a, q: K.section(), "season": season, "disc": say("Batting", "Bowling"), "players": lambda a, q: "|".join(dict.fromkeys(K.player() for _ in range(r.choice((2, 2, 3, 4))))), "like": lambda a, q: K.player()},
        "/api/statbystat": {"section": lambda a, q: K.section(), "seasons": many("seasons"), "events": many("events"), "teams": many("teams"), "opps": many("teams"), "venues": many("venues"), "result": pick("results"), "inns": many("innings"),
                            "pos": many("groups"), "stat": pick("stats"), "disc": say("Batting", "Bowling"), "view": say("Best", "Worst"), "top": say("10", "20", "50", "all"), "min": pick("minimum", "options"), "measure": pick("measures"),
                            "find": pick("names")},
        "/api/records": {"section": lambda a, q: K.section(), "season": many("seasons"), "team": pick("teams"), "top": say("5", "10", "20"), "record": pick("timeline", "names")},
        "/api/rankings": {"!tab": tab(leaderspage.RANK_TABS), "section": lambda a, q: K.section(), "season": many("seasons"), "what": say("batting", "bowling", "all-round"), "teams": many("teams"), "team": pick("race9", "teams"), "of": say("runs", "wickets"),
                          "date": lambda a, q: f"{r.choice(K.career.matches.date):%Y-%m-%d}", "players": many("players"), "long": say("", "1")},
        "/api/hall": {"!tab": tab(leaderspage.HALL_TABS), "section": lambda a, q: K.section(), "season": many("seasons"), "team": team},
        "/api/teamleaders": {"section": lambda a, q: K.section(), "season": many("seasons"), "teams": many("teams")},
        "/api/insights": {"!tab": tab(insightspage.TABS), "section": lambda a, q: K.section(), "season": pick("seasons"), "team": pick("teams"), "score": num(60, 420), "target": num(60, 420), "overs": num(1, 40), "wickets": num(0, 9), "min": num(1, 9),
                          "what": say("runs", "wickets"), "order": say("most", "closest"), "player": lambda a, q: K.player(), "formats": many("formats")},
        "/api/analytics": {"!tab": tab(analyticspage.TABS), "section": lambda a, q: K.section(), "season": many("seasons"), "team": pick("teams")},
        "/api/stories": {"!tab": tab(storiespage.TABS), "section": lambda a, q: K.section(), "season": many("seasons"), "batter": pick("batters"), "bowler": pick("bowlers")},
        "/api/preview": {"!tab": tab(previewpage.TABS), "!mine": team, "section": lambda a, q: one(offered(a, "choices") + [K.section()]), "format": lambda a, q: one(offered(a, "formats") + ["ODIs|T20Is"]), "opp": team, "mu": say("", "every"),
                         "cur": say("", "1"), "htp": say("", "last")},
        "/api/planner": {"!tab": tab(plannerpage.NAMES), "section": lambda a, q: K.section(), "!team": team, "season": season, "opp": pick("body", "lab", "opps"), "at": say("home", "away", "neutral"), "start": say("last", "suggested", "best"),
                         "games": num(5, 20), "places": num(2, 6), "recent": say("0", "1"), "event": pick("body", "qualification", "events")},
        "/api/competition": {"!event": lambda a, q: r.choice(K.career.matches.event.unique().tolist()), "season": season, "tab": tab(comppage.TABS), "series": num(0, 6), "games": num(5, 20), "places": num(2, 6), "extra": num(0, 2)},
        "/api/season": {"!tab": tab(seasonpage.TABS), "team": lambda a, q: one(["All teams", K.team()]), "section": sec, "view": say("season", "month"), "season": lambda a, q: r.choice(K.seasons)[:4], "month": lambda a, q: f"{r.choice(K.career.matches.date):%Y-%m}"},
        "/api/review": {"pick": lambda a, q: "|".join(map(str, r.choice(list(zip(K.career.matches.section, K.career.matches.season))))), "points": say("", "ipl"), "wteam": team, "wcomp": pick("wrapped", "wrapped", "comps"), "wview": say("", "whole", "career")},
        "/api/honours": {"tab": say("", "Honours board", "Trophy cabinets"), "group": pick("groups"), "comp": many("comps"), "team": team},
        "/api/seriesmarks": {"group": pick("groups"), "comp": many("comps"), "series": pick("series")},
        "/api/rivalries": {"section": lambda a, q: K.section(), "season": many("seasons"), "pick": lambda a, q: "|".join(sorted(r.sample(K.teams[:12], 2)))},
        "/api/fixtures": {"!tab": tab(fixturespage.TABS), "team": team, "section": sec, "season": season},
        "/api/matches": {"section": sec, "team": team, "season": season, "text": say("", "final", "2")},
        "/api/matches/best": {"section": sec, "team": team, "season": season},
        "/api/myteam": {"!team": team, "section": sec, "formats": lambda a, q: some(["Tests", "ODIs", "T20Is"])},
        "/api/xray": {"!team": team, "!section": sec, "seasons": many("seasons")},
        "/api/scouting": {"!team": team, "section": sec},
        "/api/selection": {"!team": team, "section": sec},
    }


def odd(got) -> list[str]:
    """What's wrong with an answer by itself: something that couldn't be worked out, or a figure that isn't one."""
    out = []

    def walk(x, path):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "look_missing" or k == "error" and v:
                    out.append(f"{path}.{k}: {str(v)[:160]}")
                walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for v in x:
                walk(v, path + "[]")
        elif isinstance(x, float) and x != x:
            out.append(f"{path}: not a number")
        elif isinstance(x, str) and len(x) < 4000:
            if FAILED.search(x):
                out.append(f"{path}: {x[:160]}")
            else:
                hit = ODD.search(x)
                if hit and x not in NAMES and not path.endswith((".detail", ".report")):
                    out.append(f"{path}: {x[:160]}")
    walk(got, "")
    return list(dict.fromkeys(out))


def click(live_ask, K: Known, spec: dict, n: int, look=None, only=(), log=print) -> tuple[Counter, list]:
    """`n` clicks; (how many of each page, what was wrong)."""
    r, last, asked, wrong, slow = K.r, {}, Counter(), [], []
    paths = [p for p in spec if not only or p in only]
    # (a page with more to pick is opened more often)
    weight = [2 + len(spec[p]) for p in paths]
    was: dict = {}
    for i in range(n):
        p = r.choices(paths, weight)[0]
        q, a = dict(was.get(p, {})), last.get(p, {})
        free = [k for k in spec[p] if not k.startswith("!")]
        if not q or r.random() < .25:
            q = {}
        for k in spec[p]:
            if k.startswith("!") and (k[1:] not in q or r.random() < .35):
                q[k[1:]] = spec[p][k](a, q)
        for k in r.sample(free, min(len(free), r.choice((0, 1, 1, 2, 3)))):
            v = spec[p][k](a, q)
            q[k] = v
        for k in list(q):                       # (a pick taken off again now and then)
            if not q[k] or f"!{k}" not in spec[p] and r.random() < .12:
                q.pop(k)
        url = p + ("?" + "&".join(f"{k}={quote(str(v), safe='')}" for k, v in q.items()) if q else "")
        t0 = time.time()
        status, got = live_ask(url)
        took = time.time() - t0
        asked[p] += 1
        if status != 200:
            wrong.append((url, f"status {status}: {str(got)[:200]}"))
            log(f"{status} {url} {str(got)[:160]}")
            was.pop(p, None)
            continue
        if took > 8:
            slow.append((round(took, 1), url))
        was[p], last[p] = q, got if isinstance(got, dict) else {}
        for x in odd(got):
            wrong.append((url, x))
            log(f"ODD {url} {x}")
        if look:
            n0 = sum(look.tally.values())
            for x in look(url, got):
                wrong.append((url, "figure " + str((x[0], *x[2:]))[:400]))
                log(f"DIFFERENT {str((x[0], *x[2:]))[:300]} {url}")
            tab = q.get("tab", "")
            for k in [k for k in q if f"!{k}" not in spec[p] and k != "section"] or [""]:          # (how much of a page is counted again once this is picked: what the checks still stop at)
                c = look.reach.setdefault((p, tab, k + (" (several)" if "|" in q.get("section", "") else "")), [0, 0])
                c[0], c[1] = c[0] + 1, c[1] + sum(look.tally.values()) - n0
    if slow:
        log(f"slowest: {sorted(slow, reverse=True)[:5]}")
    return asked, wrong


def checker(career, tally: Counter):
    """The checks of charts.py on one answer: what they find different."""
    import charts
    sys.modules.setdefault("charts", charts)
    from truth import read
    charts.every_check()
    t = read(None, career=career)

    def look(url, got):
        wrong: list = []
        charts.one(t, url, got, tally, wrong)
        return [w for w in wrong]
    look.tally, look.reach = tally, {}
    return look


def site_of(home, career_name: str = ""):
    from ccstats.local import CareerStore
    from server.app import create_app
    from serverkit import Live
    app = create_app(CareerStore(Path(home)), web=ROOT / "web" / "dist", watch_every=0)
    return app, Live(app)


class Few:
    """A printer that says the first two of each kind of difference (the file has them all)."""

    def __init__(self, before: str = ""):
        self.before, self.seen = before, Counter()

    def __call__(self, *z):
        s = " ".join(map(str, z))
        k = s
        if s.startswith(("ODD", "DIFFERENT")):
            a = re.sub(r"[\d.]+", "#", re.sub(r"/api/\S*", "", s)).split("', ")
            k = a[0] + " … " + " ".join(a[1].split()[-2:]) if len(a) > 1 and s.startswith("DIFFERENT") else a[0][:110]
        self.seen[k] += 1
        if self.seen[k] <= 2:
            print(self.before + s, flush=True)


def run(home, n: int, seed: int, only, check: bool, log=print) -> tuple[Counter, list, int]:
    import walk
    app, live = site_of(home)
    try:
        career = app.state.site.career()
        K, tally = Known(career, seed), Counter()
        ask = lambda u: walk.ask(live.port, u)[:2]      # noqa: E731
        look = checker(career, tally) if check else None
        asked, wrong = click(ask, K, pages(K), n, look, only, log)
        for k, (a, b) in (look.reach.items() if look else ()):
            REACH.setdefault(k, [0, 0])
            REACH[k][0], REACH[k][1] = REACH[k][0] + a, REACH[k][1] + b
        return asked, wrong, sum(tally.values())
    finally:
        live.stop()


def main() -> int:
    opts = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "1") for a in sys.argv[1:] if a.startswith("--"))
    rest = [a for a in sys.argv[1:] if not a.startswith("--")]
    n, seed, only, check = int(opts.get("n", 500)), int(opts.get("seed", 1)), tuple(x for x in opts.get("only", "").split(",") if x), "check" in opts
    out = Path(rest[-1])
    out.mkdir(parents=True, exist_ok=True)
    asked, wrong, figures, t0 = Counter(), [], 0, time.time()
    procs = int(opts.get("procs", 1))
    if procs > 1:                      # (so many programs at once, each with its share of the careers)
        import subprocess
        k, _, of = opts.get("part", "1/1").partition("/")
        plain = [a for a in sys.argv[1:] if not a.startswith(("--part=", "--procs="))]
        ps = [subprocess.Popen([sys.executable, "-u", __file__, *plain, f"--part={(int(k) - 1) * procs + i + 1}/{int(of or 1) * procs}"]) for i in range(procs)]
        return max(p.wait() for p in ps)
    if "made" in opts:
        import counted
        a, _, b = opts["made"].partition("-")
        seeds = list(range(int(a), int(b or a) + 1))
        k, _, of = opts.get("part", "1/1").partition("/")
        seeds = seeds[int(k) - 1::int(of or 1)]
        for s in seeds:
            home = counted.made(Path(opts.get("work", "work")), s, int(opts.get("years", 2)), float(opts.get("scale", 0.4)), int(opts.get("few", 0)))
            try:
                x, w, f = run(home, n, seed * 1000 + s, only, check, Few(f"seed {s}: "))
            except Exception as e:      # noqa: BLE001
                import traceback
                wrong.append((f"seed {s}", f"the site didn't open: {type(e).__name__}: {e}"))
                print(f"seed {s}: {traceback.format_exc()[-1500:]}", flush=True)
                continue
            asked.update(x)
            wrong += [(f"seed {s} {u}", v) for u, v in w]
            figures += f
            print(f"seed {s}: {sum(x.values())} clicks, {f:,} figures, {len(w)} wrong, {time.time() - t0:.0f} s so far", flush=True)
            if "keep" not in opts:
                import shutil
                shutil.rmtree(home.parent, ignore_errors=True)
    else:
        asked, wrong, figures = run(rest[0], n, seed, only, check, Few())
    (out / f"clicks{opts.get('part', '').replace('/', '_')}.jsonl").write_text("".join(json.dumps(dict(url=u, what=w), ensure_ascii=False, default=str) + "\n" for u, w in wrong))
    if REACH:
        (out / f"reach{opts.get('part', '').replace('/', '_')}.txt").write_text("".join(f"{b / a:8.1f} figures an answer, {a:4} answers  {p} [{tab}] {k or 'nothing picked'}\n" for (p, tab, k), (a, b) in sorted(REACH.items())))
    print(f"{sum(asked.values())} clicks on {len(asked)} pages in {time.time() - t0:.0f} s, {figures:,} figures counted again, {len(wrong)} wrong", flush=True)
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())

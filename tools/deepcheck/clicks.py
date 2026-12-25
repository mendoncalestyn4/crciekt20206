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
os.environ["STATS_PACK_LOUD"] = "1"          # (an error the site would step over stops the check: ccstats/hidden.py)
import tripwire      # noqa: E402

tripwire.set_up()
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
        self.busy = [t for t in self.teams if len(self.of[t]) > 1] or self.teams              # (sides with several competitions: the formats ticked together are theirs)
        played = career.batting.player.value_counts()
        self.players = [str(p) for p in played.index]
        self.ids = m.match_id.tolist()
        self.events = [str(e) for e in m.event.unique()]
        self.seen: dict = {}            # {page: its last answer} (what one page offers for another)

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
        k = self.r.random()
        return self.r.choice(self.busy if k < .5 else self.teams[:12] if k < .8 else self.teams)

    def player(self) -> str:
        n = len(self.players)
        return self.players[min(n - 1, int(n * self.r.random() ** 2.5))] if n else ""          # (a career of nothing but washouts has nobody)


# what has to be picked for another pick to mean anything (a month only in the month's view, a target only in the chase calculator): it's picked with it
NEEDS = {("/api/statbystat", "posn"): {"single": ("1",), "disc": ("Batting",)}, ("/api/statbystat", "pos"): {"single": ("",)}, ("/api/preview", "format"): {"section": "Internationals"},
         ("/api/season", "month"): {"tab": "Calendar", "view": "month"}, ("/api/season", "view"): {"tab": "Calendar"}, ("/api/season", "season"): {"tab": "Calendar"},
         ("/api/planner", "event"): {"tab": "Qualification"}, ("/api/planner", "games"): {"tab": "Qualification"}, ("/api/planner", "places"): {"tab": "Qualification"},
         ("/api/planner", "opp"): {"tab": "XI lab"}, ("/api/planner", "at"): {"tab": "XI lab"}, ("/api/planner", "start"): {"tab": "XI lab"}, ("/api/planner", "xi"): {"tab": "XI lab"},
         ("/api/planner", "recent"): {"tab": "Batting order"},
         ("/api/rankings", "players"): {"tab": "Rankings history"}, ("/api/rankings", "teams"): {"tab": "Team ratings"}, ("/api/rankings", "date"): {"tab": "Teams by runs and wickets"},
         ("/api/rankings", "seasons"): {"tab": "Teams by runs and wickets"}, ("/api/rankings", "team"): {"tab": ("The great race", "Team ratings")},
         ("/api/rankings", "what"): {"tab": ("Players", "Rankings history", "The great race")},
         ("/api/insights", "score"): {"tab": "Is this total enough?"}, ("/api/insights", "min"): {"tab": "Breakout players"}, ("/api/insights", "what"): {"tab": "Next landmark"},
         ("/api/insights", "order"): {"tab": "Next landmark"}, ("/api/insights", "formats"): {"tab": "Month by month"}, ("/api/insights", "player"): {"tab": "A player up close"},
         **{("/api/insights", k): {"tab": "Chase calculator"} for k in ("target", "now", "down", "left")},
         ("/api/insights", "season"): {"tab": ("Is this total enough?", "Breakout players", "Month by month")},
         ("/api/stories", "batter"): {"tab": "Batter v bowler"}, ("/api/stories", "bowler"): {"tab": "Batter v bowler"},
         ("/api/preview", "htp"): {"tab": "About them"}, ("/api/preview", "mu"): {"tab": "Head to head"}, ("/api/preview", "cur"): {"tab": ("Head to head", "About them")},
         ("/api/competition", "series"): {"tab": "Tables, brackets and series"}, ("/api/review", "wcomp"): {"wview": ("", "whole", "career")},
         ("/api/honours", "comp"): {"tab": ""}, ("/api/fixtures", "section"): {"tab": "Series"}, ("/api/fixtures", "season"): {"tab": "Calendar"}}


def needed(p: str, k: str, q: dict, r) -> None:
    """The picks that have to go with this one, put right in `q`."""
    for j, v in NEEDS.get((p, k), {}).items():
        ok = v if isinstance(v, tuple) else (v,)
        if q.get(j, "") not in ok:
            q[j] = r.choice(ok)


def offered(got, *path):
    """What a list of an answer offers: plain words, or the ids of its entries."""
    for k in path:
        got = got.get(k) if isinstance(got, dict) else None
    if not isinstance(got, list):
        return []
    return [str(next((x[k] for k in ("id", "section", "v", "event", "key", "player", "label") if k in x), "")) if isinstance(x, dict) else str(x) for x in got]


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
    def eleven(a, q):
        """The lab's eleven with one, two or three of them swapped for others of the side."""
        xi, squad = offered(a, "body", "lab", "xi"), offered(a, "body", "lab", "bench")
        for _ in range(min(r.randint(1, 3), len(squad)) if xi else 0):
            xi[r.randrange(len(xi))] = r.choice(squad)
        return "|".join(dict.fromkeys(xi))

    def who(a, q):
        """The players set side by side: mostly some the page offers, now and then anybody (they may not have played there)."""
        n, names = r.choice((2, 2, 3, 4)), offered(a, "names")
        return "|".join(r.sample(names, n) if len(names) >= n and r.random() < .7 else dict.fromkeys(K.player() for _ in range(n)))
    return {
        "/api/team": {"!team": team, "section": sec, "season": season, "venue": say("", "home", "away"), "!tab": tab(teampage.TABS)},
        "/api/teamvteam": {"!a": team, "!b": pick("page", "others"), "section": sec, "season": season, "which": say("any", "each"), "ground": pick("page", "grounds")},
        "/api/player": {"!name": lambda a, q: K.player(), "section": lambda a, q: K.section(), "season": season},
        "/api/player_filtered": {"!name": lambda a, q: K.seen.get("/api/player", {}).get("player") or K.player(), "!section": lambda a, q: K.section(), "season": season,
                                 "opps": lambda a, q: some(offered(K.seen.get("/api/player"), "filters", "opps") or K.teams[:14]), "series": lambda a, q: some(offered(K.seen.get("/api/player"), "filters", "series"))},
        "/api/player_part": {"!name": lambda a, q: K.player(), "!part": say("countries", "big", "bounce"), "!sections": lambda a, q: K.section()},
        "/api/compare": {"section": lambda a, q: K.section(), "season": season, "disc": say("Batting", "Bowling"), "players": who, "like": lambda a, q: one([x for x in q.get("players", "").split("|") if x])},
        "/api/statbystat": {"section": lambda a, q: K.section(), "seasons": many("seasons"), "events": many("events"), "teams": many("teams"), "opps": many("teams"), "venues": many("venues"), "result": pick("results"), "inns": many("innings"),
                            "pos": many("groups"), "stat": pick("stats"), "disc": say("Batting", "Bowling"), "view": say("Best", "Worst"), "top": say("10", "20", "50", "all"), "min": pick("minimum", "options"), "measure": pick("measures"),
                            "find": pick("names"), "posn": lambda a, q: some([str(x) for x in range(1, 12)])},
        "/api/records": {"section": lambda a, q: K.section(), "season": many("seasons"), "team": pick("teams"), "top": say("5", "10", "20"), "record": pick("timeline", "names"), "long": pick("stretches", "lengths"), "of": pick("stretches", "teams")},
        "/api/rankings": {"!tab": tab(leaderspage.RANK_TABS), "section": lambda a, q: K.section(), "what": say("batting", "bowling", "all-round"), "teams": many("teams"), "team": lambda a, q: one(offered(a, "race9", "teams") or offered(a, "teams")),
                          "date": lambda a, q: f"{r.choice(K.career.matches.date):%Y-%m-%d}", "players": many("players"), "seasons": many("seasons")},
        "/api/hall": {"!tab": tab(leaderspage.HALL_TABS), "section": lambda a, q: K.section(), "season": many("seasons"), "team": team},
        "/api/teamleaders": {"section": lambda a, q: K.section(), "season": many("seasons"), "teams": many("teams")},
        "/api/insights": {"!tab": tab(insightspage.TABS), "section": lambda a, q: K.section(), "season": pick("seasons"), "team": pick("teams"), "score": num(60, 420), "target": num(60, 420), "now": num(0, 200), "down": num(0, 9), "left": num(1, 300), "min": num(1, 9),
                          "what": say("runs", "wickets"), "order": say("most", "closest"), "player": lambda a, q: K.player(), "formats": many("formats")},
        "/api/analytics": {"!tab": tab(analyticspage.TABS), "section": lambda a, q: K.section(), "season": many("seasons"), "team": pick("teams")},
        "/api/stories": {"!tab": tab(storiespage.TABS), "section": lambda a, q: K.section(), "season": many("seasons"), "batter": pick("batters"), "bowler": pick("bowlers")},
        "/api/preview": {"!tab": tab(previewpage.TABS), "!mine": team, "section": lambda a, q: one(offered(a, "choices") + [K.section()]), "format": lambda a, q: one(offered(a, "formats") + ["ODIs|T20Is"]), "opp": team, "mu": say("", "every"),
                         "cur": say("", "1"), "htp": say("", "last")},
        "/api/planner": {"!tab": tab(plannerpage.NAMES), "section": lambda a, q: K.section(), "!team": team, "season": season, "opp": pick("body", "lab", "opps"), "at": say("home", "away", "neutral"), "start": say("last", "suggested", "best"),
                         "games": num(5, 20), "places": num(2, 6), "recent": say("0"), "xi": eleven, "event": pick("body", "qualification", "events")},
        "/api/competition": {"!event": lambda a, q: one([e for e in K.events if "bilateral" in e] if r.random() < .4 else K.events) or r.choice(K.events), "season": season, "tab": tab(comppage.TABS), "series": num(0, 6), "games": num(5, 20), "places": num(2, 6), "extra": num(0, 2), "pick": team},
        "/api/season": {"!tab": tab(seasonpage.TABS), "team": lambda a, q: one(["All teams", K.team()]), "section": sec, "view": say("season", "month"), "season": lambda a, q: r.choice(K.seasons)[:4], "month": lambda a, q: f"{r.choice(K.career.matches.date):%Y-%m}"},
        "/api/review": {"pick": lambda a, q: "|".join(map(str, r.choice(list(zip(K.career.matches.section, K.career.matches.season))))), "points": say("", "ipl"), "wteam": team, "wcomp": pick("wrapped", "wrapped", "comps"), "wview": say("", "whole", "career")},
        "/api/honours": {"tab": say("", "Honours board", "Trophy cabinets"), "group": pick("groups"), "comp": many("comps")},
        "/api/seriesmarks": {"group": pick("groups"), "comp": pick("comps"), "series": pick("series")},
        "/api/rivalries": {"section": lambda a, q: K.section(), "season": many("seasons"), "pick": pick("pairs")},
        "/api/fixtures": {"!tab": tab(fixturespage.TABS), "team": lambda a, q: one(offered(a, "teams")) or K.team(), "section": sec, "season": season},
        "/api/matches": {"section": lambda a, q: r.choice(K.sections), "team": team},
        "/api/matches/best": {"section": lambda a, q: r.choice(K.sections), "team": team},
        "/api/myteam": {"!team": team, "section": sec, "formats": lambda a, q: some(["Tests", "ODIs", "T20Is"])},
        "/api/xray": {"!team": team, "!section": sec, "seasons": many("seasons")},
        "/api/scouting": {"!team": team},
        "/api/selection": {"!team": team},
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
    r, last, asked, wrong, slow = K.r, K.seen, Counter(), [], []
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
            if v:
                needed(p, k, q, r)
        for k in list(q):                       # (a pick taken off again now and then)
            if not q[k] or f"!{k}" not in spec[p] and r.random() < .12:
                q.pop(k)
        url = p + ("?" + "&".join(f"{k}={quote(str(v), safe='')}" for k, v in q.items()) if q else "")
        t0 = time.time()
        status, got = live_ask(url)
        took = time.time() - t0
        asked[p] += 1
        if status == 404 and not K.players and p.startswith("/api/player"):
            continue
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


def idle(ask, K: Known, spec: dict, only=(), tries: int = 14, log=print) -> list[str]:
    """What is picked and never changes anything: a pick this program makes up that the page doesn't take ("each other" for "each": three of them were, 25 December, and the views behind them had
    never been looked at). Every pick of every page is tried `tries` times, with and without it; the answers have to differ once."""
    out = []
    for p in [p for p in spec if not only or p in only]:
        for k in spec[p]:
            name, seen, moved = k.lstrip("!"), set(), False
            for _ in range(tries * 4):
                q: dict = {}
                a: dict = {}
                for j in spec[p]:            # (a page as it opens, with what has to be picked)
                    if j.startswith("!") and j[1:] != name:
                        q[j[1:]] = spec[p][j](a, q)
                needed(p, name, q, K.r)
                url = lambda q: p + ("?" + "&".join(f"{x}={quote(str(v), safe='')}" for x, v in q.items() if v) if any(q.values()) else "")      # noqa: E731, B023
                s0, plain = ask(url(q))
                if s0 != 200 or not isinstance(plain, dict):
                    continue
                v = str(spec[p][k](plain, dict(q)))
                if not v or (v, url(q)) in seen:
                    continue
                seen.add((v, url(q)))
                s1, got = ask(url({**q, name: v}))
                same = lambda x: json.dumps(x, sort_keys=True, default=str) if not isinstance(x, dict) else json.dumps({i: w for i, w in x.items() if i != name}, sort_keys=True, default=str)      # noqa: E731, B023
                if s1 == 200 and same(got) != same(plain):
                    moved = True
                    break
                if len(seen) >= tries:
                    break
            if not moved:
                out.append(f"{p} {name}: tried {len(seen)}, e.g. {sorted(x[0] for x in seen)[:4]}")
                log("IDLE " + out[-1])
    return out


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


TOLD = None


def run(home, n: int, seed: int, only, check: bool, log=print) -> tuple[Counter, list, int]:
    import walk
    app, live = site_of(home)
    try:
        career = app.state.site.career()
        career._schedule = app.state.site.settings().fixtures            # (what's to come, for charts_fixtures.py)
        K, tally = Known(career, seed), Counter()
        ask = lambda u: walk.ask(live.port, u)[:2]      # noqa: E731
        if n == 0:                    # (--n=0: only whether every pick is one the page takes)
            left = idle(ask, K, pages(K), only, log=print)
            return Counter(), [("picks", x) for x in left], 0
        look = checker(career, tally) if check else None
        if TOLD is not None:                         # (--told: what the sentences say, noted for told.py)
            one, look = look, lambda u, got: (TOLD(u, got), one(u, got) if one else [])[1]
            look.reach, look.tally = (one.reach, one.tally) if one else ({}, tally)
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
    if "told" in opts:
        import told
        global TOLD
        TOLD = told.Told()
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
    if TOLD is not None:
        TOLD.save(out / f"told{opts.get('part', '').replace('/', '_')}.json")
    (out / f"clicks{opts.get('part', '').replace('/', '_')}.jsonl").write_text("".join(json.dumps(dict(url=u, what=w), ensure_ascii=False, default=str) + "\n" for u, w in wrong), encoding="utf-8")
    if REACH:
        (out / f"reach{opts.get('part', '').replace('/', '_')}.txt").write_text("".join(f"{b / a:8.1f} figures an answer, {a:4} answers  {p} [{tab}] {k or 'nothing picked'}\n" for (p, tab, k), (a, b) in sorted(REACH.items())), encoding="utf-8")
    print(f"{sum(asked.values())} clicks on {len(asked)} pages in {time.time() - t0:.0f} s, {figures:,} figures counted again, {len(wrong)} wrong", flush=True)
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())

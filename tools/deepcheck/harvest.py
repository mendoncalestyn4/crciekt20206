"""harvest.py HOME OUT [--what pages,players,matches,teams,comps] [--teams "England|Titans"] [--most N]: every answer the site gives for a career, asked once and kept, so that the checks which
look at what pages say (the same number everywhere, sums and rules, odd numbers, sentences, the owner's rules) all read the same visit.

HOME is a careers' folder; the site is opened on it (use a copy: it gets its pages ready there). OUT gets one file a kind, <kind>.jsonl.gz: a line {"url", "status", "ms", "got"} for each address:

  pages    every page and tab for each of --teams (the owner's own when none are named), in every way of picking formats (tools/walk.py's list)
  players  every player, for everything together, and each of the competitions they've played in when they have at least 5 matches there
  matches  every match
  teams    every side in every competition it has played in, every tab
  comps    every competition, every season, every tab
  close    Insights' two up-close tabs: every side in each of its competitions (the latest season, and all of them), the owner's sides in every way of picking formats, and
           the ten with the most runs in every competition"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import queue
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(os.environ.get("FIXED_REPO") or Path(__file__).resolve().parents[2])
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools")]


def _a(path: str, **q) -> str:
    return path + ("?" + "&".join(f"{k}={urllib.parse.quote(str(v), safe='')}" for k, v in q.items()) if q else "")


def addresses(career, teams: list[str], what: list[str]) -> dict[str, list[str]]:
    from server import comppage, reviewpage, teampage
    import walk
    m, out = career.matches, {}
    if "pages" in what:
        out["pages"] = walk.addresses(career, teams)
    b = career.batting[["match_id", "player", "team"]].merge(m[["match_id", "section"]], on="match_id")
    w = career.bowling[["match_id", "player", "team"]].merge(m[["match_id", "section"]], on="match_id")
    if "players" in what:
        import pandas as pd
        both = pd.concat([b, w])
        n = both.groupby(["player", "section"]).match_id.nunique()
        out["players"] = [_a("/api/player", name=p) for p in sorted(both.player.unique())] + [_a("/api/player", name=p, section=s, season="") for (p, s), k in n.items() if k >= 5]
        # (and everything they've played in ticked together: only the owner's own players were asked for so until 31 December)
        every: dict = {}
        for (p, s), _ in n.items():
            every.setdefault(p, []).append(s)
        out["players"] += [_a("/api/player", name=p, section="|".join(s), season="") for p, s in every.items() if len(s) > 1]
    if "matches" in what:
        out["matches"] = [f"/api/match/{urllib.parse.quote(str(i), safe='')}" for i in m.match_id]
    if "teams" in what:
        rows = {(s, t) for s, h, a in zip(m.section, m.home, m.away) for t in (h, a)}
        out["teams"] = [_a("/api/team", team=t, section=s, season="", venue="", tab=tab) for s, t in sorted(rows) for tab in teampage.TABS]
        plays: dict = {}          # (and everything a side plays ticked together: only the owner's own were asked for so until 31 December)
        for s, t in sorted(rows):
            plays.setdefault(t, []).append(s)
        out["teams"] += [_a("/api/team", team=t, section="|".join(s), season="", venue="", tab=tab) for t, s in plays.items() if len(s) > 1 for tab in teampage.TABS]
    if "comps" in what:
        out["comps"] = [_a("/api/competition", event=c["event"], season=s, tab=tab) for c in comppage.choices(career) for s in c["seasons"] for tab in comppage.TABS]
        out["comps"] += [_a("/api/review", pick=c["key"], points=how) for c in reviewpage.choices(career) for how in ("", "ipl")]          # (every season's review, 30 December)
    if "close" in what:
        rows = sorted({(s, t) for s, h, a in zip(m.section, m.home, m.away) for t in (h, a)})
        side = [_a("/api/insights", tab="A side up close", section=s, team=t, season=x) for s, t in rows for x in ("", "all")]
        side += [_a("/api/insights", tab="A side up close", section=w, team=t, season="all") for t, x in walk.picks(career, teams).items() for w in walk.ways(x["sections"]) if "|" in w]
        d = career.batting[career.batting.did_bat][["match_id", "player", "runs"]].merge(m[["match_id", "section"]], on="match_id")
        g = d.groupby(["section", "player"]).runs.agg(["sum", "size"]).query("size >= 5").sort_values("sum", ascending=False).groupby("section").head(10)
        out["close"] = side + [_a("/api/insights", tab="A player up close", section=s, player=p) for s, p in g.index]
    return {k: list(dict.fromkeys(v)) for k, v in out.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("home")
    ap.add_argument("out")
    ap.add_argument("--what", default="pages,players,matches,teams,comps")
    ap.add_argument("--teams", default="")
    ap.add_argument("--most", type=int, default=0)
    ap.add_argument("--ways", type=int, default=4, help="how many ask at once")
    ap.add_argument("--now", action="store_true", help="don't wait until every page is ready")
    ap.add_argument("--part", default="1/1", help="K/N: only this share of each list (several sites side by side, each with its own copy of the folder)")
    ap.add_argument("--begins", default="", help="addresses beginning with one of these only, | between them (/api/rankings|/api/myteam)")
    ap.add_argument("--only", default="", help="a file of addresses, one a line (what's after a tab is left out): only these of the list")
    ap.add_argument("--quiet", action="store_true", help="nothing got ready beforehand: each page worked out when it's asked for (one program, little memory)")
    a = ap.parse_args()
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    os.environ["STATS_PACK_LOUD"] = "1"          # (an error the site would step over stops the check: ccstats/hidden.py)
    from ccstats.local import CareerStore
    from server.app import create_app
    from serverkit import Live
    app = create_app(CareerStore(Path(a.home)), web=ROOT / "web" / "dist", watch_every=0 if a.quiet else 1.0)          # (it gets its pages ready as on a PC)
    live = Live(app)
    career = app.state.site.career()
    teams = [t for t in a.teams.split("|") if t] or app.state.site.my_teams(career)
    lists = addresses(career, teams, a.what.split(","))
    print({k: len(v) for k, v in lists.items()}, "teams", len(teams), flush=True)

    def ask(u: str) -> tuple[int, bytes, float]:
        t0 = time.time()
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{live.port}{u}", timeout=900) as r:
                    raw = r.read()
                # (a page sent before it's whole says which parts are still to come, wherever in the answer that stands: until 25 December only its first 4,000 letters were looked at, and one
                # page in twenty-five was kept with parts missing)
                if b'"working"' in raw and isinstance(x := json.loads(raw), dict) and x.get("working"):
                    if time.time() - t0 > 900:
                        return 599, json.dumps(f"never whole: {x['working']}").encode(), time.time() - t0
                    time.sleep(0.25)
                    continue
                return 200, raw, time.time() - t0
            except urllib.error.HTTPError as e:
                if e.code == 503 and time.time() - t0 < 600:
                    time.sleep(0.5)
                    continue
                return e.code, json.dumps(e.read().decode("utf-8", "replace")[:3000]).encode(), time.time() - t0
    t0 = time.time()
    while not (a.now or a.quiet):
        x = json.loads(ask("/api/warmup?detail=1")[1])
        if x.get("ready") is not None and not x["busy"] and not x["background"]:
            print(f"ready after {time.time() - t0:.0f} s; failed: {x.get('failed')}", flush=True)
            break
        time.sleep(1)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    k, n = map(int, a.part.split("/"))
    only = {x.split("\t")[0] for x in Path(a.only).read_text(encoding="utf-8").splitlines()} if a.only else None
    for kind, urls in lists.items():
        urls = [u for u in urls if (only is None or u in only) and (not a.begins or u.startswith(tuple(a.begins.split("|"))))][k - 1:: n]
        urls = urls[: a.most] if a.most else urls
        todo, done, t0, bad, slow = queue.Queue(), queue.Queue(maxsize=200), time.time(), 0, []
        [todo.put(u) for u in urls]

        def work():
            while True:
                try:
                    u = todo.get_nowait()
                except queue.Empty:
                    done.put(None)
                    return
                done.put((u, *ask(u)))
        for _ in range(a.ways):
            threading.Thread(target=work, daemon=True).start()
        left = a.ways
        with gzip.open(out / f"{kind}.jsonl.gz", "wb", compresslevel=3) as g:
            while left:
                x = done.get()
                if x is None:
                    left -= 1
                    continue
                u, code, raw, took = x
                bad += code != 200
                if code != 200:
                    print(code, u, raw[:200], flush=True)
                slow.append((took, u))
                g.write(b'{"url": ' + json.dumps(u).encode() + b', "status": %d, "ms": %d, "got": ' % (code, took * 1000) + raw + b"}\n")
        slow.sort(reverse=True)
        print(f"{kind}: {len(urls)} asked in {time.time() - t0:.0f} s, {bad} not answered; the slowest {[(round(t, 1), u) for t, u in slow[:3]]}", flush=True)
    live.stop()


def read(folder, *kinds):
    """Every kept answer of these kinds: (address, status, answer)."""
    for k in kinds:
        with gzip.open(Path(folder) / f"{k}.jsonl.gz", "rt", encoding="utf-8") as g:
            for line in g:
                x = json.loads(line)
                yield x["url"], x["status"], x["got"]


if __name__ == "__main__":
    main()

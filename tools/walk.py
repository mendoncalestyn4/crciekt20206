"""Every page, tab and format of the site, asked for on a career and kept (round 9: the formats rule and the bowlers' rule are checked
on what comes back, and so is anything else that has to hold on every page).

    python -I tools/walk.py <home> <out> <part> <parts> [team ...]      # one share of the addresses; run the parts side by side

Each part opens the site on its own copy-on-read of the career (<home> is only read) and writes one file an address: what was asked, how
long it took, and the whole answer."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTL = ("Tests", "ODIs", "T20Is")


def _a(path: str, **q) -> str:
    return path + ("?" + "&".join(f"{k}={urllib.parse.quote(str(v), safe='')}" for k, v in q.items()) if q else "")


def picks(career, teams: list[str]) -> dict:
    """What to ask about: each team with its competitions, two players of each (a batter and a bowler), an opponent, a match."""
    from ccstats.whatfor import jobs
    m, job, out = career.matches, jobs(career), {}
    for t in teams:
        mine = m[(m.home == t) | (m.away == t)].sort_values("date")
        secs = mine.section.value_counts()
        ids = set(mine.match_id.tail(12))
        xi = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == t)].player.value_counts()
        who = {j: next((p for p in xi.index if job.get(p) == j), None) for j in ("bat", "bowl", "both")}
        last = mine.iloc[-1]
        out[t] = dict(sections=[s for s in (*INTL, *secs.index) if s in secs.index and s in dict.fromkeys(secs.index)], players=[p for p in who.values() if p],
                      opp=last.away if last.home == t else last.home, matches=[mine[mine.section == s].match_id.iloc[-1] for s in secs.index[:3]],
                      event=last.event, season=str(last.season))
        out[t]["sections"] = list(dict.fromkeys(out[t]["sections"]))
    return out


def ways(secs: list[str]) -> list[str]:
    """The ways of picking formats that are asked for: the first three by themselves, two together, all of them."""
    return list(dict.fromkeys(w for w in [*secs[:3], "|".join(secs[1:3] or secs), "|".join(secs)] if w))


def addresses(career, teams: list[str]) -> list[str]:
    """Every page and tab: on one competition, on two together, and on everything the team plays ("Overall")."""
    from server import analyticspage, comppage, fixturespage, insightspage, leaderspage, plannerpage, previewpage, seasonpage, storiespage, teampage
    out: list[str] = []
    for t, x in picks(career, teams).items():
        secs = x["sections"]
        out += [_a("/api/myteam", team=t), _a("/api/inbox"), _a("/api/players"), _a("/api/scouting", team=t)]
        out += [_a("/api/myteam", team=t, section=s) for s in secs[:3]]
        for w in ways(secs):
            out += [_a("/api/team", team=t, section=w, season="", venue="", tab=tab) for tab in teampage.TABS]
            out += [_a("/api/xray", team=t, section=w), _a("/api/records", section=w, team=t), _a("/api/rivalries", section=w), _a("/api/seriesmarks", section=w, team=t),
                    _a("/api/teamleaders", section=w, teams=t), _a("/api/matches", section=w, team=t), _a("/api/matches/best", section=w, team=t)]
            out += [_a("/api/stories", tab=tab, section=w, team=t) for tab in storiespage.TABS]
            out += [_a("/api/insights", tab=tab, section=w, team=t) for tab in insightspage.TABS]
            out += [_a("/api/analytics", tab=tab, section=w, team=t) for tab in analyticspage.TABS]
            out += [_a("/api/rankings", tab=tab, section=w, team=t) for tab in leaderspage.RANK_TABS]
            out += [_a("/api/hall", tab=tab, section=w, team=t) for tab in leaderspage.HALL_TABS]
            out += [_a("/api/statbystat", section=w, disc=d) for d in ("Batting", "Bowling")]
            out += [_a("/api/preview", section=w, format="", mine=t, opp=x["opp"], tab=tab) for tab in previewpage.TABS]      # ("ODIs" by itself is known there too)
            out += [_a("/api/teamvteam", section=w, season="", a=t, b=x["opp"], which=k, ground="") for k in ("any", "each other")]
            out += [_a("/api/planner", section=w, team=t, tab=tab) for tab in plannerpage.NAMES]
            out += [_a("/api/player", name=p, section=w, season="") for p in x["players"]]
            if len(x["players"]) > 1:
                out += [_a("/api/compare", section=w, disc=d, a=x["players"][0], b=x["players"][1]) for d in ("Batting", "Bowling")]
        out += [_a("/api/player", name=p) for p in x["players"]]
        out += [_a("/api/season", team=t, tab=tab) for tab in seasonpage.TABS]
        out += [_a("/api/fixtures", team=t, tab=tab) for tab in fixturespage.TABS]
        out += [_a("/api/competition", event=x["event"], season=x["season"], tab=tab) for tab in comppage.TABS]
        out += [_a("/api/review", wteam=t), _a("/api/review", pick="", points="ipl"), _a("/api/honours", tab=""), _a("/api/selection", team=t), _a("/api/datacheck")]
        out += [f"/api/match/{i}" for i in x["matches"]]
    return list(dict.fromkeys(out))


def ask(port: int, u: str, wait: float = 240) -> tuple[int, object, float]:
    """(status, the whole answer, seconds): asked again while the page is still filling in."""
    t0 = time.time()
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{u}", timeout=600) as r:
                got = json.loads(r.read())
            if isinstance(got, dict) and got.get("working") and time.time() - t0 < wait:
                time.sleep(0.25)
                continue
            return 200, got, time.time() - t0
        except urllib.error.HTTPError as e:
            if e.code == 503 and time.time() - t0 < wait:
                time.sleep(0.5)
                continue
            return e.code, e.read().decode("utf-8", "replace")[:2000], time.time() - t0


def main() -> None:
    home, out, part, parts = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
    from ccstats.local import CareerStore
    from server.app import create_app
    from serverkit import Live
    app = create_app(CareerStore(home), web=ROOT / "web" / "dist", watch_every=0)
    career = app.state.site.career()
    teams = sys.argv[5:] or app.state.site.my_teams(career)[:1]
    only = tuple(x for x in os.environ.get("WALK_ONLY", "").split(",") if x)        # (some pages only: WALK_ONLY=/api/preview,/api/planner)
    every = [u for u in addresses(career, teams) if not only or u.startswith(only)]
    out.mkdir(parents=True, exist_ok=True)
    live = Live(app)
    try:
        for i, u in enumerate(every):
            if i % parts != part:
                continue
            code, got, took = ask(live.port, u)
            (out / f"{hashlib.md5(u.encode()).hexdigest()[:12]}.json").write_text(json.dumps(dict(url=u, status=code, took=round(took, 2), got=got), default=str), encoding="utf-8")
            if code != 200:
                print(f"{code} {u}", flush=True)
    finally:
        live.stop()
    print(f"part {part}: done, {len(every)} addresses in all", flush=True)


if __name__ == "__main__":
    main()

"""Check 15: one match in, and only that changes. onein.py --seeds A-B [--part K/N] [--years 2] [--scale 0.4] [--each 3] --work DIR

A made-up career is read without one of its last matches and then with it, and every page there is is asked for both times. A page about another competition, other sides and players who weren't in it
must be the same to the last letter. Pages that take in more by what they are (your team's, ratings carried from one competition to another, lists over every competition) are named below with
why; the rest of the changes are printed: each is either a page that takes in what it shouldn't, or belongs in that list."""

from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from counted import career_of, everything  # noqa: E402  (it puts the program's own folders in reach too)

#: page (and tab) -> why another competition's match may change it
WIDE = {
    "/api/planner": "what a player is worth here leans on what they do in their other cricket, and on how much of that carries over in the whole career",
    "/api/preview": "the same: the two elevens in the predicted result",
    "/api/scouting": "who could come in from other competitions",
    "/api/myteam": "all your team's cricket",
}


PICKS = ("/choices/", "/sections_all/", "/seasons/", "/teams/", "/every/", "/options/", "/sections/", "/comps/", "/played/")          # (and the lists to pick from stand most matches first)


#: parts of a page that are about every competition, whatever is picked: (page, tab) -> where
WHOLE = {("/api/player", ""): "/formats/", ("/api/insights", "Home advantage"): "/boards/lines", ("/api/insights", "First-innings lead"): "/tiles/", ("/api/insights", "Chase calculator"): "/chase/",
         ("/api/insights", "The captain's handbook"): "/handbook/",
         ("/api/insights", "Score to aim for"): ("/aim/", "/aim_lines/"), ("/api/match", ""): "/plans/", ("/api/season", "Calendar"): "/calendar/today",          # (today: the day of the last match)
         ("/api/records", ""): "/timeline/",          # (a record stands till today)
         ("/api/insights", "Is this total enough?"): ("/goals/", "/flags/", "/again/"),          # (how totals of one length of game hold up leans on every competition of that length)
         ("/api/stories", "Upsets"): "/upsets/note", ("/api/competition", "Tables, brackets and series"): "/race/race/note"}          # (how much the ratings count is fitted to the whole career, and said there)


def parts(x, path=""):
    """{where: value} of an answer, every number and word by its place."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from parts(v, f"{path}/{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from parts(v, f"{path}/{i}")
    else:
        yield path, x


def about(u: str, got: dict) -> tuple[set, set, set]:
    """(competitions, sides, players) a page is about, by its address and what it says it shows."""
    p = urlsplit(u)
    q = {k: v[0] for k, v in parse_qs(p.query).items()}
    secs = set(filter(None, (got.get("section") or q.get("section", "")).split("|"))) if isinstance(got.get("section") or "", str) else set()
    secs |= {x for x in got.get("ticked") or [] if isinstance(x, str)}
    pg = got.get("page") if isinstance(got.get("page"), dict) else {}
    secs |= {x for x in pg.get("ticked") or [] if isinstance(x, str)} | set(filter(None, str(pg.get("section") or "").split("|")))
    secs |= {x for x in (got.get("event"), q.get("event")) if isinstance(x, str) and x}
    sides = {x for x in (got.get("team"), got.get("opp"), got.get("mine"), q.get("team"), q.get("opp"), pg.get("team")) if isinstance(x, str) and x}
    return secs, sides, {x for x in (q.get("name"), q.get("player"), got.get("player")) if isinstance(x, str) and x}


def one(seed: int, work: Path, years: int, scale: float, each: int, cards: str = "", mine: str = "") -> Counter:
    import makecareer as MC
    t0 = time.time()
    if cards:                   # (a career that's there already, big enough for no competition to lean on the others)
        shutil.copytree(cards, work / "cards", copy_function=shutil.copy2)
        facts = dict(my_teams=[x for x in mine.split("|") if x])
    else:
        facts = MC.make(seed, work / "cards", years=years, scale=scale)
    full = career_of(work / "cards", work / "full", facts["my_teams"])
    career = full.load("Random")[0]
    m = career.matches.sort_values(["date", "match_id"])
    # (the match isn't one of those the whole career learns its win chances from: keep.lessons, which moves on with every tenth more)
    from ccstats.keep import LESSONS_FROM, lessons
    among = lessons(career)
    if len(m) <= LESSONS_FROM + 1 or len(m) - 1 < len(among) + 1:
        print(f"seed {seed}: {len(m)} matches, too close to a step of what the career learns from", flush=True)
        return Counter(skipped=1)
    last = [s for s, i in zip(m.source, m.match_id) if i not in among][-12:]
    src = random.Random(seed).choice(last)
    row = m[m.source == src].iloc[0]
    (work / "less").mkdir()
    for f in (work / "cards").glob("*.txt"):
        if f.name != src:
            shutil.copy2(f, work / "less" / f.name)
    less = career_of(work / "less", work / "without", facts["my_teams"])
    side = career.batting[career.batting.team.isin([row.home, row.away])]          # (whoever has played for one of the two sides: their page says how much of the side's runs are theirs)
    who = set(side.player) | set(career.batting.player[career.batting.match_id == row.match_id]) | set(career.bowling.player[career.bowling.match_id == row.match_id])
    what = ["pages", "players", "teams", "comps", "close"]
    was = {u: got for _, u, status, got in everything(less, what, each) if status == 200}
    n, seen = Counter(), Counter()
    for _, u, status, got in everything(full, what, each):
        if u not in was or status != 200 or not isinstance(got, dict):
            n["only in one of them"] += 1
            continue
        secs, sides, players = about(u, got)
        page = urlsplit(u).path
        if page == "/api/competition":              # (an event's matches are one of the site's competitions: the usual of all of it is behind its marks)
            secs = secs | {s for s, e in zip(m.section, m.event) if e in secs}
        same = json.dumps(got, sort_keys=True).replace(" \\ud83c\\udd95", "") == json.dumps(was[u], sort_keys=True).replace(" \\ud83c\\udd95", "")          # (a record is "new" for so many days before the last match)
        if not secs or row.section in secs or row.event in secs or {row.home, row.away} & sides or players & who:
            n["about it"] += 1
            n["about it, and changed"] += not same
            continue
        if page in WIDE:
            n["may change"] += 1
            continue
        n["not about it"] += 1
        if same:
            continue
        a, b = dict(parts(was[u])), dict(parts(got))
        moved = [k for k in {**a, **b} if a.get(k, "–") != b.get(k, "–") and not k.startswith(PICKS) and not k.startswith(WHOLE.get((page, str(got.get("tab") or "")), "?"))]          # (the lists to pick from say how many matches each has)
        if not moved:
            continue
        tab = str(got.get("tab") or "")
        n["not about it, and changed"] += 1
        seen[page, tab] += 1
        if seen[page, tab] <= 2:
            print(f"  seed {seed}, {row.section}: {row.home} v {row.away} in: {u} [{tab}] {len(moved)} places: "
                  + "; ".join(f"{k}: {str(a.get(k))[:70]} -> {str(b.get(k))[:70]}" for k in moved[:3]), flush=True)
    print(f"seed {seed}: {dict(n)}, {dict((f'{p} {t}', c) for (p, t), c in seen.items())}, {time.time() - t0:.0f} s", flush=True)
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="1-3")
    ap.add_argument("--part", default="1/1")
    ap.add_argument("--years", type=int, default=2)
    ap.add_argument("--scale", type=float, default=0.6)
    ap.add_argument("--each", type=int, default=1, help="only every so-manieth page")
    ap.add_argument("--work", required=True)
    ap.add_argument("--cards", default="", help="a folder of scorecards, instead of a made-up career")
    ap.add_argument("--mine", default="", help="with --cards: your teams, | between them")
    o = ap.parse_args()
    a, b = map(int, (o.seeds.split("-") * 2)[:2])
    k, of = map(int, o.part.split("/"))
    total = Counter()
    for seed in list(range(a, b + 1))[k - 1::of]:
        work = Path(o.work) / f"one-{seed}"
        work.mkdir(parents=True)
        total += one(seed, work, o.years, o.scale, o.each, o.cards, o.mine)
        shutil.rmtree(work, ignore_errors=True)
    print("all:", dict(total))
    sys.exit(bool(total["not about it, and changed"]))


if __name__ == "__main__":
    main()

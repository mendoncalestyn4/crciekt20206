"""Check 67: the site's own number check, checked. wrongly.py OUT --made=A-B [--part=K/N] [--procs=3] [--years=1] [--scale=0.35] [--wrong=150]

For each made-up career: the whole check over every card, every player's page, every side and every record book, which must find nothing (a false alarm is a find here). Then wrong numbers are put in one at
a time, of every kind there is on what it looks at: a figure of a card as the site has it, of a player's page, a side's record, a record book. Each must be found, and only it; and the line in
Settings → Problems must say where, whose, which number, what the site says and what the scorecards say. OUT/wrongly-SEED.jsonl: false alarms and what slipped, OUT/looked-SEED.json: how many of each kind were tried
and found."""

from __future__ import annotations

import copy
import json
import os
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]

CELLS = {"batting": ("runs", "balls", "fours", "sixes", "out", "player"), "bowling": ("balls", "runs", "wickets", "maidens", "dots", "player"),
         "innings": ("runs", "wickets", "balls", "all_out", "extras", "wides", "no_balls", "byes", "leg_byes"), "matches": ("winner", "result_type"), "fow": ("score",)}


def bumped(v, rnd):
    """Another value of the same kind."""
    if isinstance(v, (bool,)) or str(type(v)).endswith("bool'>"):
        return not v
    if isinstance(v, str):
        m = re.search(r"\d[\d,]*(?:\.\d+)?", v)
        if not m:
            return None
        n = m[0].replace(",", "")
        w = f"{float(n) + 1:.{len(n.split('.')[1])}f}" if "." in n else str(int(n) + rnd.choice((1, 7)))
        return v[:m.start()] + w + v[m.end():]
    try:
        return type(v)(v + 1)
    except Exception:       # noqa: BLE001
        return None


def one(job):
    seed, a, out = job
    os.environ["STATS_PACK_LOUD"] = "1"
    import makecareer as MC
    import tempfile

    from ccstats import keep as KEEP
    from ccstats.loader import Career
    from server import numbercheck as NC
    from server import playerpage as PP
    from server.cache import kept
    rnd, t0 = random.Random(seed), time.time()
    KEEP.DIR = None
    with tempfile.TemporaryDirectory() as d:
        mine = MC.make(seed, Path(d) / "all", years=int(a.get("years", 1)), scale=float(a.get("scale", 0.35)))["my_teams"]
        files = sorted((Path(d) / "all").glob("*.txt"), key=lambda f: f.stat().st_mtime)
        c = Career.build("Mine", [(f.name, f.read_bytes()) for f in files], times={f.name: f.stat().st_mtime for f in files})
    c.count_fielding = False
    tried, count = Counter(), Counter()
    fh = open(Path(out) / f"wrongly-{seed}.jsonl", "w", encoding="utf-8")

    def note(kind, what, **more):
        count[kind] += 1
        fh.write(json.dumps(dict(seed=seed, kind=kind, what=str(what)[:700], **more), ensure_ascii=False, default=str) + "\n")
        fh.flush()
    page, books = lambda p: PP.page(c, p, *PP.picks(c, p)), NC.site_books(c, mine, kept)       # noqa: E731

    def check(page=page, books=books, **only):
        k = NC.Check(c, "now", page, books, mine, None, {s: set(only.get(s, ())) for s in NC.STAGES})
        for _ in k.steps():
            pass
        return k
    k = NC.Check(c, "now", page, books, mine, None, None)
    for _ in k.steps():
        pass
    count["figures"] += k.figures
    for x in k.found:
        note("false alarm", x)
    weather = set(k.count.cut_short)

    def look(kind, k, who, now, was, only_one=True):
        """One wrong number put in: found, alone, and said."""
        tried[kind] += 1
        if not k.found:
            tried[kind + " · slipped"] += 1
            return note("slipped", f"{kind}: {was!r} made {now!r}", who=who)
        if only_one and len(k.found) > 1:
            note("more than the one", f"{kind}: {was!r} made {now!r}: {k.found[:3]}", who=who)
        said = NC.told(k.found)
        if not all(re.search(r"the site says .+, the scorecards say .+", s["what"]) and s["where"] for s in said) or who and not any(who in s["what"] for s in said) or any(len(s["what"]) > 600 for s in said):
            note("not said well", f"{kind}: {said[:2]}", who=who)
    src = dict(zip(c.matches.match_id, c.matches.source))
    from ccstats import secondcount as SC
    put_right = SC.put_right(c)
    n = int(a.get("wrong", 150))
    for _ in range(n):                                   # a card as the site has it
        t = rnd.choice(list(CELLS))
        f = getattr(c, t)
        cols = [x for x in CELLS[t] if x in f]
        i, col = rnd.choice(f.index.tolist()), rnd.choice(cols)
        mid, was = f.at[i, "match_id"], f.at[i, col]
        if str(mid) in put_right or was != was or t == "batting" and not f.at[i, "did_bat"] and col != "player":
            continue
        if col == "player":
            same = f[(f.match_id == mid) & (f.innings_no == f.at[i, "innings_no"]) & (f.player != was)].player
            now = rnd.choice(same.tolist()) if len(same) else None
        elif col == "winner":
            now = c.matches.at[i, "home"] if was != c.matches.at[i, "home"] else c.matches.at[i, "away"]
        elif col == "result_type":
            now = "draw" if was != "draw" else "win"
        else:
            now = bumped(was, rnd)
        if now is None:
            continue
        f.at[i, col] = now
        c.__dict__.pop("_on_career", None)
        try:
            look(f"card: {t} {col}", check(cards=[src[mid]]), "", now, was, only_one=False)
        finally:
            f.at[i, col] = was
            c.__dict__.pop("_on_career", None)
    players = sorted(set(c.batting.player))
    for _ in range(n):                                   # a player's page
        p = rnd.choice(players)
        d = copy.deepcopy(page(p))
        tables = [(w, x) for w, x in (("batting", d.get("bat_table")), ("bowling", d.get("bowl_table")), ("batting season", (d.get("batting") or {}).get("season_table")),
                                      ("bowling season", (d.get("bowling") or {}).get("season_table"))) if x and x["rows"]]
        if not tables:
            continue
        w, t = rnd.choice(tables)
        row = rnd.choice(t["rows"])
        cols = [x for x, v in row.items() if x not in (t["first"], "section", "parts", "id", "link", "links") and isinstance(v, (str, int, float)) and re.search(r"\d", str(v))]
        if not cols:
            continue
        col = rnd.choice(cols)
        was, row[col] = row[col], bumped(row[col], rnd)
        look(f"player's page: {w} {col}", check(page=lambda q, d=d: d, players=[p]), p, row[col], was)
    secs = sorted(c.matches.section.unique())
    for _ in range(n // 3):                              # a side's record, a record book
        sec = rnd.choice(secs)
        real = copy.deepcopy(books("teams", sec))
        team = rnd.choice(sorted(real))
        cols = [x for x, v in real[team].items() if x != "team" and isinstance(v, (int, float)) or str(type(v)).startswith("<class 'numpy")]
        col = rnd.choice(cols)
        was = real[team][col]
        if was == was and (now := bumped(was, rnd)) is not None:
            real[team][col] = now
            if col in ("nrr", "first_n", "first_innings_avg") and (sec, team) in weather:       # (a match the weather had a hand in: these go by rules no card shows, and the check says so)
                tried[f"side's record: {col} · the weather's"] += 1
                continue
            look(f"side's record: {col}", check(books=lambda what, s, real=real: real, teams=[sec]), team, now, was)
        real = copy.deepcopy(books("records", sec))
        rows = [(t["title"], i, r) for g in real["groups"] for t in g["tables"] for i, r in enumerate(t["rows"]) if t["rows"]]
        if rows:
            title, i, r = rnd.choice(rows)
            was, now = r[2], bumped(str(r[2]), rnd)
            if now is not None:
                r[2] = now
                look(f"records: {title}", check(books=lambda what, s, real=real: real, records=[sec]), "", now, was, only_one=False)
    fh.close()
    (Path(out) / f"looked-{seed}.json").write_text(json.dumps(dict(tried)), encoding="utf-8")
    print(f"seed {seed}: {len(c.matches)} matches, {count['figures']:,} figures; false alarms {count['false alarm']}; {sum(v for q, v in tried.items() if 'slipped' not in q)} wrong numbers put in, {count['slipped']} slipped, "
          f"{count['more than the one']} with others, {count['not said well']} not said well, {time.time() - t0:.0f} s", flush=True)
    return count


def main() -> None:
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--")))
    out.mkdir(parents=True, exist_ok=True)
    lo, hi = map(int, a["made"].split("-"))
    k, n = map(int, a.get("part", "1/1").split("/"))
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(int(a.get("procs", 3)), maxtasksperchild=1) as pool:
        total = sum(pool.imap_unordered(one, [(s, a, str(out)) for s in range(lo, hi + 1)[k - 1::n]], chunksize=1), Counter())
    print("in all", dict(total))
    sys.exit(1 if total["false alarm"] or total["slipped"] or total["not said well"] or total["more than the one"] else 0)


if __name__ == "__main__":
    main()

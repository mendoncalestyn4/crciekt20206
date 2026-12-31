"""Checks 2 and 42: is the scorecard drawn on a match's page the one the game printed? Each match's page is opened in the browser and every line of it, as it's drawn, is set beside the line of the
card's own text (read here by a few lines of its own, sharing nothing with the site's reader): who, how they were out, runs, balls, fours, sixes; overs, maidens or dots, runs, wickets, economy; the total,
the extras, the falls of the wickets, who didn't bat, and the result.

    python tools/deepcheck/drawncard.py HOME [--n=60] [--seed=1] [--part=K/N]     # so many matches: some of every format, and the odd ones first (ties, super overs, rain, follow-ons, innings wins...)"""

from __future__ import annotations

import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "tools" / "deepcheck")]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()

BAT = re.compile(r"^(.+?)\s+(\d+)\s+(\d+)\s+(\d+|-)\s+(\d+|-)\s*$")
BOWL = re.compile(r"^(.+?)\s+(\d+(?:\.\d)?)\s+(\d+|-)\s+(\d+)\s+(\d+|-)\s+(\d+\.\d+)\s*$")
ORD = {"1st": 1, "2nd": 2, "3rd": 3, "4th": 4}
JS = r"""() => {
  const T = (e) => (e ? e.textContent : "").replace(/\s+/g, " ").trim(), of = (s) => [...document.querySelectorAll(".t")].find((t) => T(t.querySelector(".tl")).startsWith(s));
  const bat = of("Batting ·"), bowl = of("Bowling ·"), cells = (r) => [...r.children].slice(1).map((c) => T(c.querySelector(".tn, .tnum, .sc") || c));
  const read = (t) => (t ? [...t.querySelectorAll("tbody tr")].map((r) => ({who: T(r.querySelector(".pn")), how: T(r.querySelector(".how")), cells: cells(r)})) : []);
  return {title: T(bat && bat.querySelector(".tl")), bat: read(bat), bowl: read(bowl), notes: bat ? [...bat.querySelectorAll(".note")].map(T) : []};
}"""


def printed(text: str) -> list[dict]:
    """The innings of a card, line by line as they stand."""
    out, now, part = [], None, ""
    for line in text.replace("\r", "").split("\n"):
        g = re.match(r"^(.+?) - (?:(1st|2nd|3rd|4th) Innings|Super over).*\sR\s+B\s+4s\s+6s", line, re.I)
        if g:
            now, part = dict(team=g[1].strip(), no=ORD.get((g[2] or "").lower(), 0), bat=[], dnb=[], bowl=[], falls=[], extras="", total=""), "bat"
            out.append(now)
        elif now is None or not line.strip() or set(line.strip()) <= {"-", "*"}:
            continue
        elif line.startswith("Extras"):
            now["extras"], part = line.split()[-1], ""
        elif line.startswith("TOTAL"):
            now["total"] = line
        elif re.match(r"^\s+(?:O|B)\s+[MD]\s+R\s+W\s+Econ", line):
            part = "bowl"
        elif line.startswith("Fall of"):
            part = "fall"
        elif part == "bat":
            q = BAT.match(line)
            now["bat"].append(((q[1][:16].strip(), q[1][16:].strip()), *(0 if x == "-" else int(x) for x in q.groups()[1:]))) if q else now["dnb"].append(line.strip())
        elif part == "bowl":
            q = BOWL.match(line)
            if q:
                now["bowl"].append((q[1].strip(), q[2], *(0 if x == "-" else int(x) for x in q.groups()[2:5]), q[6]))
        elif part == "fall":
            now["falls"] += [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", line)]
    return [x for x in out if x["no"]]


def same_name(drawn: str, said: str) -> bool:
    a, b = re.sub(r"\s*\(.*\)$", "", drawn).lower(), said.lower().strip("†* ")
    return a == b or a.split()[-1:] == b.split()[-1:] or "'" in b and a[:1] == b[:1]


def chosen(career, n: int, r: random.Random) -> list[str]:
    """The odd ones first (up to three of each kind), then so many of every format."""
    m = career.matches
    has = lambda s: m.match_id[m.result.str.contains(s, case=False, regex=True)].tolist()      # noqa: E731
    odd = [has("tied"), has("super over"), has(r"innings and"), has("drawn"), has("no result|abandoned"), has("DLS"), m.match_id[m.rain.astype(bool)].tolist(), m.match_id[m.format == "The Hundred"].tolist(),
           career.innings.match_id[career.innings.wickets == 10].tolist()]
    fo = career.innings[(career.innings.innings_no == 3)].merge(career.innings[career.innings.innings_no == 2][["match_id", "team"]], on=["match_id", "team"])
    odd.append(fo.match_id.tolist())
    out = [x for g in odd for x in r.sample(g, min(3, len(g)))]
    by = [g.match_id.tolist() for _, g in m.groupby("format")]
    while len(out) < n and any(by):
        for g in by:
            if g:
                out.append(g.pop(r.randrange(len(g))))
    return list(dict.fromkeys(out))[:n]


def look(pg, live, mid: str, text: str, found) -> int:
    pg.goto(live.url(f"/matches/{mid}"), timeout=120000)
    pg.wait_for_function("document.body.dataset.ready === '1'", timeout=90000)
    pg.get_by_role("button", name="Scorecard", exact=True).first.click()
    pg.wait_for_selector("body[data-ready='1']")
    pg.wait_for_timeout(200)
    cards, n = printed(text), 0
    b = pg.locator(".itabs button")
    if b.count() != len(cards):
        found(mid, "the innings to pick from", b.count(), len(cards))
        return 1
    seen, several = set(), any(c["no"] > 1 for c in cards)          # (a one-day match's second innings is each side's first)
    for i in range(b.count()):
        b.nth(i).click()
        pg.wait_for_timeout(60)
        d = pg.evaluate(JS)
        g = re.match(r"Batting · (.+?) · (1st|2nd|3rd|4th) innings", d["title"])
        x = next((c for c in cards if g and (c["no"] == ORD[g[2]] or not several) and c["team"].lower() == g[1].lower()), None)
        if x is None:
            found(mid, "which innings this is", d["title"], [(c["team"], c["no"]) for c in cards])
            continue
        seen.add(id(x))
        num = lambda s: int(re.sub(r"\D", "", s) or -1)      # noqa: E731
        bat, total = d["bat"][:-1], d["bat"][-1]
        if len(bat) != len(x["bat"]):
            found(mid, f"{g[1]}: how many batted", len(bat), len(x["bat"]))
        for r, ((who, how), runs, balls, fours, sixes) in zip(bat, x["bat"]):
            n += 6
            if not same_name(r["who"], who):
                found(mid, f"{g[1]}: who", r["who"], who)
            if [num(c.split(" ")[0]) for c in r["cells"][:4]] != [runs, balls, fours, sixes]:
                found(mid, f"{who}'s line", r["cells"], (runs, balls, fours, sixes))
            if abs(num(r["cells"][4]) - 100 * runs / max(balls, 1)) > .5:
                found(mid, f"{who}'s strike rate", r["cells"][4], 100 * runs / max(balls, 1))
            if r["how"].lower().replace("retired hurt", "rtrd ht") != how.lower() or ("*" in r["cells"][0]) != (how.lower() in ("not out", "") or how.lower().startswith(("ret", "rtrd")) and "*" in r["cells"][0]):
                found(mid, f"how {who} was out", (r["how"], r["cells"][0]), how)
        q = re.search(r"\((?:(\d+) wkts?|All out|(\d+) wkts? dec)?.*?([\d.]+) (ov|overs|balls?)[^)]*\)\s*(\d+)\s*$", x["total"], re.I)
        n += 3
        if q:
            wk = 10 if "all out" in x["total"].lower() else int(q[1] or q[2] or 0)
            z = re.match(r"(\d+)(?:/(\d+))?", total["cells"][0].replace(",", ""))
            if not z or int(z[1]) != int(q[5]) or (int(z[2]) if z[2] else 10) != wk and not (z[2] is None and wk + sum(b[0][1].lower() == "rtrd ht" for b in x["bat"]) >= 10):          # (nine out and one retired hurt: all out)
                found(mid, f"{g[1]}: the total", total["cells"], x["total"])
            if q[3].rstrip("0").rstrip(".") not in total["how"]:
                found(mid, f"{g[1]}: how long it was", total["how"], x["total"])
        else:
            found(mid, "a total nobody can read", x["total"], "")
        if not re.search(rf"\b{x['extras']}\b", total["how"]):
            found(mid, f"{g[1]}: the extras", total["how"], x["extras"])
        if len(d["bowl"]) != len(x["bowl"]):
            found(mid, f"{g[1]}: how many bowled", len(d["bowl"]), len(x["bowl"]))
        for r, (who, o, md, runs, wk, econ) in zip(d["bowl"], x["bowl"]):
            n += 6
            if not same_name(r["who"], who):
                found(mid, f"bowling at {g[1]}: who", r["who"], who)
            c = r["cells"]
            if abs(float(c[0]) - float(o)) > .001 or [num(v) if v != "–" else 0 for v in c[1:4]] != [md, runs, wk] or abs(float(c[4]) - float(econ)) > .0101:
                found(mid, f"{who}'s bowling line", c, (o, md, runs, wk, econ))
        notes = " ".join(d["notes"])
        fall = [(int(a), int(z)) for a, z in re.findall(r"(\d+)–(\d+) \([+−]?\d+\)", notes)]
        n += len(x["falls"]) + 1
        if fall != x["falls"]:
            found(mid, f"{g[1]}: the falls", fall, x["falls"])
        out = re.search(r"Did not bat: (.*?)(?: \(🏆|★|Fall of|$)", notes)
        dnb = [y.strip() for y in out[1].split(",")] if out else []
        if x["bat"] and len(dnb) != len(x["dnb"]) or not all(same_name(a, z) for a, z in zip(dnb, x["dnb"])):
            found(mid, f"{g[1]}: who didn't bat", dnb, x["dnb"])
    if len(seen) != len(cards):
        found(mid, "an innings nobody can get to", len(seen), len(cards))
    return n


def main() -> int:
    from playwright.sync_api import sync_playwright

    import clicks
    from serverkit import chrome
    o = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--"))
    home = next(a for a in sys.argv[1:] if not a.startswith("--"))
    app, live = clicks.site_of(home)
    wrong, n, t0 = [], 0, time.time()

    def found(*x):
        wrong.append(x)
        if len(wrong) <= int(o.get("most", 40)):
            print("  ", str(x)[:330], flush=True)
    try:
        c = app.state.site.career()
        ids = chosen(c, int(o.get("n", 60)), random.Random(int(o.get("seed", 1))))
        k, of = map(int, o.get("part", "1/1").split("/"))
        ids = ids[k - 1::of]
        src = dict(zip(c.matches.match_id, c.matches.source))
        with sync_playwright() as p:
            b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
            pg = b.new_page(viewport={"width": 1600, "height": 1000}, reduced_motion="reduce")
            for mid in ids:
                try:
                    n += look(pg, live, mid, c.texts[src[mid]], found)
                except Exception as e:      # noqa: BLE001
                    found(mid, "couldn't look", type(e).__name__, str(e).splitlines()[0][:200])
            b.close()
    finally:
        live.stop()
    print(f"{len(ids)} matches, {n:,} figures drawn, {len(wrong)} different, {time.time() - t0:.0f} s")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())

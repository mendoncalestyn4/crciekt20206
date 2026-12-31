"""Checks 38 and 51: every link opens what it says, every button does something, and nothing needs a mouse.

    python tools/deepcheck/press.py OUT (--made=A-B [--few=N] [--work=DIR] | --home=HOME) [--part=K/N] [--procs=3] [--pages=N] [--only=text] [--each=2]

Each page of pages.py, once:
- LINKS: every link on it is read: a player, side, match, competition or tab it names must be in the career and on the site, and its words must be what it opens (a player's name opens that player, a
  side's that side). Of every kind of link (from this page to that one) `--each` are really opened: the page comes up, says the name, and the browser has nothing to complain of.
- BUTTONS: every button, tab, tick and list on it is pressed, one after the other: no error, no page that breaks, and something on the screen changes (the one already picked is left out).
- KEYBOARD: whatever can be clicked can be reached with the Tab key (or the arrows in a row of tabs), and shows when it's reached.

OUT/press-*.jsonl: a line for each thing found. `python tools/deepcheck/press.py read OUT...`: every kind once."""

from __future__ import annotations

import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()
from eye import NEVER, PICKS, Visit  # noqa: E402

LINKS = """() => { const root = document.querySelector('main') || document.body; const out = [];
  for (const a of root.querySelectorAll('a[href]')) { const r = a.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    const row = a.closest('tr, li, .row, .card') || a; out.push([(a.innerText || a.getAttribute('aria-label') || a.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 90), a.getAttribute('href'), (row.innerText || row.textContent || '').replace(/\\s+/g, ' ').slice(0, 160)]); }
  return out; }"""
REACH = """() => { const root = document.querySelector('main') || document.body; const out = [], can = 'a[href], button, select, input, textarea, summary, [tabindex], label, option';
  for (const e of root.querySelectorAll('a[href], button, select, input:not([type=hidden]), summary, [role=tab], [role=button]')) { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2 || e.disabled) continue;
    if (e.tabIndex < 0 && !e.closest('[role=tablist], [role=radiogroup], [aria-hidden=true]') && !(e.tagName === 'INPUT' && e.closest('label'))) out.push('no Tab key: ' + e.tagName + ' ' + (e.innerText || e.title || e.className || '').slice(0, 50)); }
  for (const e of root.querySelectorAll('*')) { if (getComputedStyle(e).cursor !== 'pointer' || e.closest('option') || e.closest(can)) continue; const up = e.parentElement; if (up && getComputedStyle(up).cursor === 'pointer') continue;
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue; if (e.querySelector(can)) continue; out.push('only the mouse: ' + e.tagName + '.' + (e.getAttribute('class') || '').split(' ')[0] + ' ' + (e.textContent || '').trim().slice(0, 50)); }
  return [...new Set(out)]; }"""
STATE = """() => { const root = document.querySelector('main') || document.body; let h = 0; const s = location.href + root.innerText + [...root.querySelectorAll('*')].map((e) => (e.getAttribute('class') || '') + (e.getAttribute('d') || '')
  + (e.getAttribute('style') || '') + (e.checked ? 1 : 0) + (e.open ? 1 : 0) + (e.value || '') + (e.getAttribute('aria-pressed') || '') + (e.getAttribute('aria-selected') || '')).join('|') + [...document.querySelectorAll('dialog, [role=menu], [role=dialog], [class*=menu]:not(.pmenu), [class*=pop], .toast')].filter((e) => !e.closest('.rail')).map((e) => e.outerHTML).join('');
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0; return h; }"""
PICKED = """(k) => { const e = document.querySelector(`[data-eye="${k}"]`); if (!e) return true; const on = (x) => x && (x.getAttribute('aria-pressed') === 'true' || x.getAttribute('aria-selected') === 'true' || x.getAttribute('aria-current')
  || /(^| )(on|active|sel|picked|cur)( |$)/.test(x.getAttribute('class') || '')); return on(e) || on(e.parentElement); }"""
BROKEN = re.compile(r"something went wrong|couldn.t be worked out|hasn.t batted or bowled in this career|no such match|hasn.t played in this career|isn.t in this career|page not found|nothing here by that name", re.I)


class Press(Visit):
    def __init__(self, live, page, note, rnd, career, each: int):
        super().__init__(live, page, note, rnd)
        self.each, self.kinds, self.known = each, Counter(), set()
        b, w, m = career.batting, career.bowling, career.matches
        self.players = set(b.player) | set(w.player)
        self.teams = set(m.home) | set(m.away)
        self.ids = {str(i): (h, a) for i, h, a in zip(m.match_id, m.home, m.away)}
        self.secs = set(m.section) | set(m.event) | set(m.competition)

    # ------------------------------------------------------------ links
    def link(self, text: str, href: str, row: str) -> str:
        """What's wrong with where a link says it goes ("" when nothing is)."""
        u = urlsplit(href)
        if u.scheme or u.netloc:
            return "leaves the site"
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        path = unquote(u.path).rstrip("/")
        one = path.rsplit("/", 1)[-1]
        plain = lambda s: re.sub(r"\s*\([^)]*\)|[^\w' ’.-]", "", s).strip()      # noqa: E731
        if path.startswith("/players/") and one in self.players or q.get("player") in self.players and path in ("/player", "/players"):
            who = q.get("player") or one
            if re.fullmatch(r"[A-Z][\w'’.-]*( [\w'’.-]+)+", plain(text)) and plain(text) != plain(who) and plain(text) in {plain(p) for p in self.players}:
                return f"says {text}, opens {who}"
        for k in ("player", "name", "a", "b"):
            if q.get(k) and re.match(r"[A-Z] ", q[k]) and q[k] not in self.players:
                return f"no such player: {q[k]}"
        for k in ("team", "mine", "opp"):
            if q.get(k) and q[k] not in self.teams and k != "mine":
                return f"no such side: {q[k]}"
        if q.get("team") in self.teams and text in self.teams and text != q["team"]:
            return f"says {text}, opens {q['team']}"
        if path.startswith("/matches/") and re.fullmatch(r"[0-9a-f]{12}", one):
            if one not in self.ids:
                return f"no such match: {one}"
        for s in filter(None, (q.get("section") or "").split("|")):
            if s not in self.secs and s not in ("All", "All sections"):
                return f"no such competition: {s}"
        return ""

    def as_written(self, href: str) -> str:
        """A link's address just as the page wrote it (what's in it is encoded already, and a "#plan" goes on being one)."""
        return f"http://127.0.0.1:{self.live.port}{href}"

    def links(self, url: str):
        pg = self.page
        self.at = (url, self.how, [])
        opened = []
        for text, href, row in pg.evaluate(LINKS):
            if href.startswith("#") or (href, text) in self.known:
                continue
            self.known.add((href, text))
            self.count["links"] += 1
            wrong = self.link(text, href, row)
            if wrong:
                self.found("a link", wrong, href=href[:200], row=row[:120])
            u = urlsplit(href)
            kind = (url.split("?")[0], re.sub(r"/[0-9a-f]{12}$|(?<=/players/)[^/]+$", "/…", unquote(u.path)), tuple(sorted(parse_qs(u.query))))
            if self.kinds[kind] < self.each:
                self.kinds[kind] += 1
                opened.append((text, href))
        for text, href in opened:
            self.at = (url, self.how, [f"link: {text or href}"[:80]])
            self.heard.clear()
            if urlsplit(href).path.startswith("/api/"):                # (a file to keep: asked for as the browser asks, never opened)
                r = pg.request.get(self.as_written(href), timeout=120000)
                self.count["files"] += 1
                if not r.ok or not r.body():
                    self.found("a file that never came", f"{r.status}", href=href[:200])
                continue
            try:
                pg.goto(self.as_written(href), timeout=120000)
            except Exception as e:      # noqa: BLE001
                self.found("a link that never opened", str(e).splitlines()[0][:200], href=href[:200])
                continue
            if not self.quiet():
                continue
            self.count["links opened"] += 1
            said = pg.evaluate("() => (document.querySelector('main') || document.body).innerText")
            hit = BROKEN.search(said)
            if hit:
                self.found("a link to nothing", said[max(0, hit.start() - 60): hit.end() + 60].replace("\n", " "), href=href[:200])
            one = unquote(urlsplit(href).path).rsplit("/", 1)[-1]
            if one in self.ids and not all(t.lower() in said.lower() for t in self.ids[one]):        # (a heading in capitals names them too)
                self.found("a match page without its sides", f"{self.ids[one]}", href=href[:200])
            for x in self.heard:
                self.found("browser", x, href=href[:200])
            self.heard.clear()

    # ------------------------------------------------------------ buttons
    def buttons(self, url: str):
        pg = self.page
        done, alike = set(), Counter()
        for _ in range(400):
            if pg.url.split("?")[0] != self.live.url(url).split("?")[0]:
                pg.goto(self.live.url(url), timeout=120000)
                if not self.quiet():
                    return
            some = [x for x in pg.evaluate(PICKS) if not NEVER.search(x[2]) and (x[1], x[2]) not in done]
            if not some:
                return
            k, tag, text, n = some[0]
            done.add((tag, text))
            alike[tag] += 1
            if tag in ("SPAN", "G", "g") and alike[tag] > 3:          # (every name on a page opens the same menu)
                continue
            self.at = (url, self.how, [f"{tag}: {text}"])
            if pg.evaluate(PICKED, k) and tag != "INPUT":
                continue
            e = pg.locator(f'[data-eye="{k}"]').first
            before = pg.evaluate(STATE)
            self.heard.clear()
            try:
                if tag == "SELECT":
                    e.select_option(index=min(1, n - 1) if n < 3 else self.rnd.randrange(1, n), timeout=4000)
                elif tag == "INPUT" and e.get_attribute("type") == "range":          # (a click in the middle of a slider that's in the middle changes nothing)
                    e.press("End" if e.evaluate("(x) => +x.value - +x.min < +x.max - +x.value") else "Home", timeout=4000)
                else:
                    e.click(timeout=4000)
            except Exception as x:      # noqa: BLE001
                if "intercepts pointer events" in str(x):
                    self.found("can't be clicked", f"{tag} {text}", why=re.sub(r"\s+", " ", str(x))[-400:-150])
                continue
            self.count["pressed"] += 1
            pg.wait_for_timeout(120)
            if not self.quiet():
                pg.goto(self.live.url(url), timeout=120000)
                self.quiet()
                continue
            if pg.evaluate(STATE) == before and n != 1:
                self.found("does nothing", f"{tag} {text}")
            said = pg.evaluate("() => (document.querySelector('main') || document.body).innerText")
            hit = BROKEN.search(said)
            if hit:
                self.found("a button that breaks the page", said[max(0, hit.start() - 60): hit.end() + 60].replace("\n", " "))
            for x in self.heard:
                self.found("browser", x)
            self.heard.clear()
            pg.keyboard.press("Escape")

    def all(self, url: str):
        pg = self.page
        self.at = (url, self.how, [])
        self.sent.clear()
        self.heard.clear()
        pg.goto(self.live.url(url), timeout=120000)
        if not self.quiet():
            return
        for x in pg.evaluate(REACH):
            alike = ("keyboard", re.sub(r"(: \S+).*", r"\1", x))              # (one of each kind says it: "only the mouse: SPAN.nmx", with the first name it's about)
            if self.kinds[alike] < self.each:
                self.kinds[alike] += 1
                self.found("keyboard", x)
        self.count["pages"] += 1
        self.links(url)
        pg.goto(self.live.url(url), timeout=120000)
        if self.quiet():
            self.buttons(url)


def visit(home, a: dict, note, log=print) -> Counter:
    from playwright.sync_api import sync_playwright

    import clicks
    import pages as PG
    from serverkit import chrome
    rnd = random.Random(int(a.get("seed", 1)))
    app, live = clicks.site_of(home)
    total: Counter = Counter()
    t0 = time.time()
    try:
        c = app.state.site.career()
        urls = [u for u in PG.all_urls(c, app.state.site.my_teams(c)) if a.get("only", "") in u]
        rnd.shuffle(urls)
        k, n = map(int, a.get("share", "1/1").split("/"))
        urls = urls[k - 1::n][: int(a.get("pages", 10 ** 6))]
        with sync_playwright() as p:
            b = p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}))
            for i in range(0, len(urls), 10):
                ctx = b.new_context(viewport={"width": 1536, "height": 900}, reduced_motion="reduce")
                v = Press(live, ctx.new_page(), note, rnd, c, int(a.get("each", 2)))
                if i:
                    v.kinds, v.known = kinds, known          # noqa: F821
                v.how = "1536x900"
                for u in urls[i:i + 10]:
                    try:
                        v.all(u)
                    except Exception as e:      # noqa: BLE001
                        v.found("the check fell over", f"{type(e).__name__}: {str(e).splitlines()[0][:200]}")
                kinds, known = v.kinds, v.known      # noqa: F841
                total += v.count
                ctx.close()
            b.close()
        log(f"{dict(total)}, {time.time() - t0:.0f} s", flush=True)
    finally:
        live.stop()
    return total


def one(job):
    seed, a, out = job
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    os.environ["STATS_PACK_LOUD"] = "1"
    import counted
    home = a.get("home") or counted.made(Path(a.get("work", "work")), seed, int(a.get("years", 2)), float(a.get("scale", 0.4)), int(a.get("few", 0)))
    with open(Path(out) / f"press-{seed}.jsonl", "w", encoding="utf-8") as fh:
        def note(x):
            fh.write(json.dumps(dict(seed=seed, **x), ensure_ascii=False) + "\n")
            fh.flush()
        return visit(home, dict(a, seed=int(a.get("seed", 1)) * 1000 + seed), note, log=lambda *z, **k: print(f"seed {seed}:", *z, **k))


def read(folders: list[str]) -> None:
    kinds = defaultdict(list)
    for f in folders:
        for x in Path(f).rglob("press-*.jsonl"):
            for line in open(x, encoding="utf-8"):
                r = json.loads(line)
                what = re.sub(r"\d+(?:[.,]\d+)*", "#", r["what"])
                kinds[r["kind"], r["url"].split("?")[0] if r["kind"] not in ("browser",) else "", what[:60]].append(r)
    for (k, page, _), v in sorted(kinds.items(), key=lambda z: (z[0][0], -len(z[1]))):
        r = v[0]
        print(f"{len(v)}x {k} {page} | {r['what'][:180]} | {r['url'][:120]}" + (f" · after {' > '.join(r['clicked'])[:120]}" if r["clicked"] else "")
              + (f" · {r['href'][:140]}" if r.get("href") else "") + f" · seed {r['seed']}")


def main() -> None:
    if sys.argv[1] == "read":
        return read(sys.argv[2:])
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--")))
    out.mkdir(parents=True, exist_ok=True)
    procs = int(a.get("procs", 3))
    if a.get("home"):
        jobs = [(s, dict(a, share=f"{s + 1}/{procs}"), str(out)) for s in range(procs)]
    else:
        lo, hi = map(int, a["made"].split("-"))
        k, n = map(int, a.get("part", "1/1").split("/"))
        jobs = [(s, a, str(out)) for s in range(lo, hi + 1)[k - 1::n]]
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(procs, maxtasksperchild=1) as pool:
        total = sum(pool.imap_unordered(one, jobs, chunksize=1), Counter())
    print("in all", dict(total))
    sys.exit(1 if any(v for k, v in total.items() if k not in ("pages", "links", "links opened", "pressed", "files")) else 0)


if __name__ == "__main__":
    main()

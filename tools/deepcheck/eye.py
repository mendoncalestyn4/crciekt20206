"""One visit of every page in the browser, for all the checks that look at pages (37, 42, 45, 52, 53, 74): each page of pages.py in a window of some shape (Windows' own 100% to 175%, a tall one, a
short one, a big one), at one of the site's four sizes, in the colours of one country or another (dark pages and light), then a few of its own picks clicked at random; after each: the rules of tests/fit_rules.js, align_rules.js and
layout_rules.js, the menu from top to bottom, the page's end within reach, what the browser complained of, every sentence read (words.py), and every number on the screen looked for in what the
server sent. `--browser` (check 50): the same in Edge (on Windows, where it is) or Firefox. `--letters`: each letter rounded to whole pixels, as some computers' browsers draw them (on Linux).

    python tools/deepcheck/eye.py OUT (--made=A-B [--few=N] [--work=DIR] | --home=HOME) [--part=K/N] [--procs=3] [--pages=N] [--picks=4] [--only=text] [--seed=1] [--shots]
                                      [--browser=chromium|firefox|msedge] [--letters]

OUT/eye*.jsonl: a line for each thing found (what, the page, the window, what had been clicked). Kinds once each: `python tools/deepcheck/eye.py read OUT...`."""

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
import asread  # noqa: E402 - every text taken from a page is read as a person reads it

asread.patch()
# (window width, height, how many screen dots to one of the page's): 1920x1080 at Windows' 100, 125, 150 and 175%, a small laptop, a big screen, a tall window, a short one
WINDOWS = [(1920, 950, 1), (1536, 730, 1.25), (1280, 600, 1.5), (1097, 520, 1.75), (1366, 640, 1), (2560, 1300, 1), (1080, 1750, 1), (1600, 480, 1), (1440, 800, 1),
           (2400, 1187, 0.8), (2133, 1055, 0.9), (1745, 863, 1.1), (1280, 633, 1.5)]          # (and the browser's own zoom, Ctrl and + or -, at 80, 90, 110 and 150%: check 49)
SHAPE = """() => { if (document.querySelector('.dropmenu')) return []; const out = [], H = innerHeight, W = innerWidth, d = document.scrollingElement;
  const r = document.querySelector('.rail'), i = document.querySelector('.rail-in'), l = document.querySelector('.rail-list'), f = document.querySelector('.rail-foot');
  if (r) { scrollTo(0, 0); const a = (i || r).getBoundingClientRect(); if (a.top > 1 || a.bottom < H - 1.5) out.push(`menu: from ${Math.round(a.top)} to ${Math.round(a.bottom)} of ${H}`);
    if (l) { const last = l.lastElementChild; l.scrollTop = 1e6; const b = last && last.getBoundingClientRect(), g = l.getBoundingClientRect(); if (b && (b.bottom > g.bottom + 2 || g.bottom > H + 1.5)) out.push('menu: its last item is out of reach'); l.scrollTop = 0; }
    if (f && f.getBoundingClientRect().bottom > H + 1.5) out.push('menu: its foot is out of the window');
    scrollTo(0, 1e6); const c = (i || r).getBoundingClientRect(); if (c.top > 1 || c.bottom < H - 1.5) out.push(`menu at the page's end: from ${Math.round(c.top)} to ${Math.round(c.bottom)} of ${H}`); }
  if (d.scrollWidth > W + 1.5) out.push(`wide: the page is ${d.scrollWidth} across in a window of ${W}`);
  let low = 0, who = ''; for (const t of document.querySelectorAll('.t, .hero, table')) { if (t.closest('details:not([open])')) continue; const b = t.getBoundingClientRect(); if (b.width && b.bottom + scrollY > low) { low = b.bottom + scrollY; who = t.className; } }
  if (low > d.scrollHeight + 1.5) out.push(`end: ${who} ends ${Math.round(low - d.scrollHeight)} under the page's end`);
  scrollTo(0, 0); return out; }"""
SAID = """() => { const out = []; const seen = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
  const root = document.querySelector('main') || document.querySelector('.page') || document.body;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT); const by = new Map();
  while (w.nextNode()) { const e = w.currentNode.parentElement; if (!e || e.closest('script, style, .rail, option')) continue; if (w.currentNode.nodeType === 1) { if (w.currentNode.tagName === 'BR') for (const x of by.values()) if (x[1] === e) x[0] += ' '; continue; } if (!w.currentNode.data.trim()) { for (const x of by.values()) if (x[1] === e) x[0] += ' '; continue; }
    let b = e; while (b.parentElement && b !== root && getComputedStyle(b).display.startsWith('inline')) b = b.parentElement;
    if (!seen(e)) continue; const was = by.get(b); by.set(b, was ? [was[0] + (was[1] === e ? '' : ' ') + w.currentNode.data, e] : [w.currentNode.data, e]); }
  for (const [b, [s]] of by) { const t = b.closest('.t'), row = b.closest('tr'); out.push([((t && t.querySelector('.tl')) || {}).textContent || '', b.tagName + '.' + (b.getAttribute('class') || '').split(' ')[0], s.replace(/\\s+/g, ' ').trim(), row ? row.innerText.replace(/\\s+/g, ' ') : '']); }
  return out; }"""
FAINT = """() => { const out = [], rgb = (c) => { const m = c.match(/[\\d.]+/g); if (!m) return null; let v = m.slice(0, 4).map(Number); if (c.startsWith('color(srgb')) v = [v[0] * 255, v[1] * 255, v[2] * 255, v[3] ?? 1]; return [v[0], v[1], v[2], v[3] ?? 1]; };
  const lum = (c) => { const f = (x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const over = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  for (const e of document.querySelectorAll('.t *, .hero *')) { if (e.closest('svg, details:not([open]) > :not(summary)') || ![...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim())) continue; const r = e.getBoundingClientRect(), st = getComputedStyle(e);
    if (r.width < 2 || r.height < 2 || st.visibility === 'hidden') continue;
    let away = false; for (let o = e.parentElement; o && !away; o = o.parentElement) if (getComputedStyle(o).overflowY !== 'visible' && o !== document.body && o !== document.documentElement) { const w = o.getBoundingClientRect(), my = (r.top + r.bottom) / 2; away = my < w.top || my > w.bottom; }
    if (away) continue; const layers = []; let b = e, art = false;
    while (b) { const q = getComputedStyle(b); if (['::before', '::after'].some((x) => { const w = getComputedStyle(b, x); return w.content !== 'none' && w.position === 'absolute' && w.backgroundColor !== 'rgba(0, 0, 0, 0)'; }) || b === e && [...(e.parentElement?.children || [])].some((k) => k !== e && getComputedStyle(k).backgroundColor !== 'rgba(0, 0, 0, 0)' && (() => { const a = k.getBoundingClientRect(); return a.left < r.right && a.right > r.left && a.top < r.bottom && a.bottom > r.top; })())) { art = true; break; } if (q.backgroundImage !== 'none' || Number(q.opacity) < 0.35 && b !== e) { art = true; break; } const z = b.getBoundingClientRect(), mx = (r.left + r.right) / 2, my = (r.top + r.bottom) / 2, c = mx < z.left || mx > z.right || my < z.top || my > z.bottom ? null : rgb(q.backgroundColor); if (c && c[3] > 0) { layers.push(c); if (c[3] >= 0.99) break; } b = b.parentElement; }
    if (art) continue; let back = [255, 255, 255, 1]; for (const c of layers.reverse()) back = over(c, back); const ink = rgb(st.color); if (!ink) continue; const f = over(ink, back), x = lum(f), y = lum(back), k = (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
    if (k < 2 && ![...(e.closest('.t, .hero') || document).querySelectorAll('*')].some((z) => { if (z.contains(e) || e.contains(z)) return false; const a = z.getBoundingClientRect(), mx = (r.left + r.right) / 2, my = (r.top + r.bottom) / 2;
      return a.width > 3 && a.left <= mx && a.right >= mx && a.top <= my && a.bottom >= my && (z instanceof SVGGeometryElement || getComputedStyle(z).backgroundColor !== 'rgba(0, 0, 0, 0)' || getComputedStyle(z).backgroundImage !== 'none'); })) out.push(`${((e.closest('.t') || document).querySelector('.tl') || {}).textContent || ''}: "${e.textContent.trim().slice(0, 40)}" can hardly be read (${k.toFixed(1)} to 1)`); }
  return out; }"""
PICKS = """() => { const root = document.querySelector('main') || document.body; const out = []; let k = 0;
  for (const e of root.querySelectorAll('button, [role=tab], [role=button], select, input[type=checkbox], input[type=range], label.chip, summary')) { const r = e.getBoundingClientRect();
    if (r.width < 4 || r.height < 4 || e.disabled || e.closest('.rail, .savepic, dialog') || e.matches('.savepic, .csv')) continue;
    e.setAttribute('data-eye', String(k)); out.push([k++, e.tagName, (e.innerText || e.getAttribute('aria-label') || e.title || e.name || '').replace(/\\s+/g, ' ').trim().slice(0, 50), e.tagName === 'SELECT' ? e.options.length : 0]); }
  return out; }"""
NEVER = re.compile(r"\b(search anything|quit|close the program|update now|check for|install|delete|remove|forget|start over|reset|undo|export|download|save|copy|print|csv|excel|join|split|pick a folder|choose|browse|open the folder|restart|refresh|add)\b", re.I)
NUM = re.compile(r"(?<![\w.,])\d[\d,]*(?:\.\d+)?")


def numbers_sent(got, out: set | None = None) -> set:
    """Every number the server sent, as it could be written: in its texts, and the bare ones to 0, 1, 2 and 3 decimals."""
    out = set() if out is None else out
    if isinstance(got, dict):
        for k, v in got.items():
            numbers_sent(k, out)
            numbers_sent(v, out)
    elif isinstance(got, (list, tuple)):
        out.add(str(len(got)))
        for v in got:
            numbers_sent(v, out)
    elif isinstance(got, bool) or got is None:
        pass
    elif isinstance(got, (int, float)):
        v = abs(float(got))
        if v < 1e12:
            for d in (0, 1, 2, 3):
                for x in (v, v + 1e-9, v - 1e-9):
                    out.add(f"{x:.{d}f}")
                if v <= 1:
                    out.add(f"{100 * v:.{d}f}")
    elif isinstance(got, str):
        out.update(x.replace(",", "") for x in re.findall(r"\d[\d,]*(?:\.\d+)?", got))
    return out


def plain(v: str) -> bool:
    """A day of the month, a year, or a round number up an axis."""
    return "." not in v and (int(v) <= 31 or int(v) % 5 == 0 or 1990 <= int(v) <= 2100)


def worked_out(v: str, row: str) -> bool:
    """A strike rate or an economy worked out on the page from the figures beside it in the same row."""
    x, d = float(v), len(v.partition(".")[2])
    n = [float(q.replace(",", "")) for q in re.findall(r"\d[\d,]*(?:\.\d+)?", row)]
    balls = [int(q) * 6 + round(q % 1 * 10) for q in n]
    near = lambda q: abs(q - x) <= 0.5 * 10 ** -d + 1e-9      # noqa: E731
    return any(b and near(100 * a / b) for a in n for b in n) or any(b and (near(6 * a / b) or near(100 * a / b)) for a in n for b in balls)


# (every team's logo, and the name that stands right beside it: a player's, or a team's own; by where they are on the screen, whatever they're made of)
BESIDE = r"""() => {
  const vis = (r) => r.width > 0 && r.height > 0, out = [], open = (e) => !e.closest('details:not([open]) > :not(summary)');      // (what's folded away has a place too, on top of what's on screen)
  const names = [...document.querySelectorAll('main [data-player]')].filter(open).map((e) => [e.getAttribute('data-player'), e.getBoundingClientRect(), e.closest('.t, .hero')]).filter((x) => vis(x[1]));
  const words = [...document.querySelectorAll('main .badged > span, main .badged')].filter((e) => e.querySelectorAll('img.lg').length === 1);
  for (const w of words) out.push(['team', w.querySelector('img.lg').title, w.innerText.trim()]);
  for (const im of document.querySelectorAll('main img.lg[src*="/api/logo/team/"]')) {
    const r = im.getBoundingClientRect(); if (!vis(r) || !open(im)) continue;
    const y = (r.top + r.bottom) / 2, z = r.width / 40 + 1;
    const own = im.closest('.t, .hero');                                                       // (its own tile's names: at size 70 the next tile's are 11 pixels away)
    const near = names.filter(([, n, its]) => its === own && n.top - 2 < y && n.bottom + 2 > y && ((n.left - r.right > -3 && n.left - r.right < 9 * z) || (r.left - n.right > -3 && r.left - n.right < 9 * z)))
      .sort((a, b) => Math.abs(a[1].left - r.right) - Math.abs(b[1].left - r.right));
    if (near.length) out.push(['player', im.title, near[0][0]]);
  }
  return out;
}"""


class Visit:
    def __init__(self, live, page, note, rnd):
        import words
        self.live, self.page, self.note, self.rnd, self.words = live, page, note, rnd, words
        self.sent: list = []
        self.sides, self.every_side = {}, set()                  # {player: the sides they've played for}, and every side there is
        self.heard: list = []
        self.at = ("", "", [])
        self.count: Counter = Counter()
        self.rules = {n: (ROOT / "tests" / f"{n}_rules.js").read_text(encoding="utf-8") for n in ("fit", "align", "layout")}
        page.on("console", lambda m: self.heard.append(m.text[:300]) if m.type == "error" else None)
        page.on("pageerror", lambda e: self.heard.append(str(e)[:300]))
        page.on("response", self.keep)

    def keep(self, r):
        if "/api/" in r.url and r.status == 200 and "json" in (r.headers.get("content-type") or ""):
            try:
                self.sent.append(r.json())
            except Exception:      # noqa: BLE001 - (the page went on before it was read)
                pass
        elif r.status >= 400 and "/api/" in r.url:
            self.heard.append(f"{r.status} {r.url[:200]}")

    def quiet(self) -> bool:
        pg = self.page
        try:
            for _ in range(20):            # (a click that opens another page leaves "ready" of the one before standing till the new one is there: looked at in the very moment it came, 30 December)
                pg.wait_for_function("document.body.dataset.ready === '1'", timeout=90000)
                pg.wait_for_load_state("networkidle", timeout=30000)
                url = pg.url
                pg.wait_for_timeout(500)
                if pg.url == url and pg.evaluate("document.body.dataset.ready === '1'"):
                    break
            return True
        except Exception as e:      # noqa: BLE001
            self.found("never quiet", str(e).splitlines()[0][:200])
            return False

    def found(self, kind: str, what: str, **more):
        url, how, did = self.at
        self.count[kind] += 1
        self.note(dict(kind=kind, what=what, url=url, window=how, clicked=list(did), **more))

    def look(self):
        pg = self.page
        for n, rule in self.rules.items():
            for x in pg.evaluate(rule):
                self.found(n, x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)[:300])
        for x in pg.evaluate(SHAPE):
            self.found("shape", x)
        for x in pg.evaluate(FAINT):
            self.found("faint", x)
        for what, team, name in pg.evaluate(BESIDE):
            self.count["logos beside a name"] += 1
            if what == "player" and self.sides and team not in self.sides.get(name, {team}):
                self.found("logo", f"{name} beside the logo of {team}; they've played for {', '.join(sorted(self.sides[name]))[:120]}")
            elif what == "team" and name != team and name in self.every_side and team in self.every_side:
                self.found("logo", f"{name} beside the logo of {team}")
        said = pg.evaluate(SAID)
        sent: set = set()
        for g in self.sent:
            numbers_sent(g, sent)
        for tile, where, s, row in said:
            for name, _ in self.words.wrong(s):
                if name == "spaces":                # (names that open their page are pieces of their own: how a sentence is spaced is read in what the server sends)
                    continue
                if self.at[0].startswith("/settings") and (s == "None" or "team emblems" in s or "/" in s):
                    continue
                self.found("words: " + name, s[:220], tile=tile[:60], where=where)
            if "**" in s or "](" in s:
                self.found("words: marks of the writing", s[:200], tile=tile[:60], where=where)
            for x in NUM.findall(s):
                v = x.replace(",", "")
                self.count["numbers"] += 1
                if v not in sent and v.lstrip("0") not in sent and not plain(v) and not worked_out(v, row):
                    self.found("not sent", x, tile=tile[:60], where=where, text=s[:120])
        self.count["looks"] += 1
        pg.keyboard.press("Escape")            # (a list left open lies over what's under it)
        for x in self.heard:
            if "400" in x and "Read these lines" in " ".join(self.at[2][-1:]):          # (nothing typed: refused in words, as it should be)
                continue
            self.found("browser", x)
        self.heard.clear()

    def click(self) -> bool:
        pg = self.page
        some = [x for x in pg.evaluate(PICKS) if not NEVER.search(x[2])]
        if not some:
            return False
        k, tag, text, n = self.rnd.choice(some)
        e = pg.locator(f'[data-eye="{k}"]').first
        try:
            if tag == "SELECT":
                e.select_option(index=self.rnd.randrange(n), timeout=4000)
            else:
                e.click(timeout=4000)
        except Exception as x:      # noqa: BLE001 - (something over it: looked at, since a reader couldn't click it either)
            if "intercepts pointer events" in str(x) and tag != "path":          # (a country of the map under its own round logo, which opens the same side)
                self.found("can't be clicked", f"{tag} {text}", why=re.sub(r"\s+", " ", str(x))[-400:-150])
            return False
        self.at[2].append(f"{tag}: {text}")
        return True

    def go(self, url: str, picks: int):
        pg = self.page
        w, h, _ = self.window
        self.at = (url, self.how, [])
        self.sent.clear()
        self.heard.clear()
        try:
            pg.goto(self.live.url(url + (("&" if "?" in url else "?") + f"nation={self.colours}" if self.colours else "")), timeout=120000)
        except Exception as e:      # noqa: BLE001
            self.found("never opened", str(e).splitlines()[0][:200])
            return
        if not self.quiet():
            return
        self.look()
        for _ in range(picks):
            was = pg.url
            if not self.click():
                continue
            if not self.quiet():
                return
            if pg.url.split("?")[0] != was.split("?")[0]:
                self.at[2].append(f"→ {pg.url[-120:]}")
            self.look()


def letters(work: Path, whole: bool = True) -> dict:
    """What a browser on Linux has to be started with to round its letters to whole pixels (up to 5% wider than it measures them), or never to (`whole` False)."""
    conf = work / "letters.conf"
    conf.write_text('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include>'
                    + "".join(f'<match target="{t}"><edit name="hinting" mode="assign"><bool>{str(whole).lower()}</bool></edit><edit name="hintstyle" mode="assign"><const>{"hintmedium" if whole else "hintnone"}</const></edit></match>' for t in ("pattern", "font"))
                    + "</fontconfig>", encoding="utf-8")
    return dict(env={**os.environ, "FONTCONFIG_FILE": str(conf)})


def begin(p, a: dict, home):
    """The browser asked for."""
    from serverkit import chrome
    which = a.get("browser", "chromium")
    more = letters(Path(home), a["letters"] != "exact") if "letters" in a and sys.platform.startswith("linux") else {}
    if which == "firefox":
        return p.firefox.launch(**more)
    if which == "msedge":
        return p.chromium.launch(channel="msedge", **more)
    return p.chromium.launch(**({"executable_path": chrome()} if chrome() else {}), **more)


def visit(home, a: dict, note, log=print) -> Counter:
    from playwright.sync_api import sync_playwright

    import clicks
    import pages as PG
    rnd = random.Random(int(a.get("seed", 1)))
    app, live = clicks.site_of(home)
    total: Counter = Counter()
    try:
        c = app.state.site.career()
        urls = PG.all_urls(c, app.state.site.my_teams(c))
        urls = [u for u in urls if a.get("only", "") in u]
        rnd.shuffle(urls)
        from ccstats.colours import TEAM_COLOURS
        COLOURS = ["none", *sorted(TEAM_COLOURS)]
        urls = urls[: int(a.get("pages", 10 ** 6))]
        sides = c.batting.groupby("player").team.agg(set).to_dict()
        for n in [x for x in sides if x.endswith(")")]:          # ("A Roberts (Durban's Super Giants)" stands as "A Roberts" beside that side's logo)
            sides.setdefault(n.rsplit(" (", 1)[0], set()).update(sides[n])
        per = 12                                                     # (pages to one window, size and colour)
        t0 = time.time()
        with sync_playwright() as p:
            b = begin(p, a, home)
            for i in range(0, len(urls), per):
                win, size, colours = rnd.choice(WINDOWS), rnd.choice((100, 90, 80, 70)), rnd.choice(["", *COLOURS])
                live.request("/api/program", json.dumps({"action": "size", "size": size}).encode(), "application/json")
                ctx = b.new_context(viewport={"width": win[0], "height": win[1]}, device_scale_factor=win[2], reduced_motion="reduce")
                v = Visit(live, ctx.new_page(), note, rnd)
                said = f"{colours}'s colours" if colours not in ("", "none") else "the night's colours" if colours else "its own colours"
                v.window, v.how = win, f"{win[0]}x{win[1]} at {win[2]:g}, size {size}, {said}"
                v.colours = colours
                v.sides, v.every_side = sides, set(c.matches.home) | set(c.matches.away)
                for u in urls[i:i + per]:
                    v.go(u, int(a.get("picks", 4)))
                total += v.count
                ctx.close()
            b.close()
        log(f"{len(urls)} pages, {total['looks']} looks, {total['numbers']:,} numbers, found {({k: n for k, n in total.items() if k not in ('looks', 'numbers', 'logos beside a name')})}, {total['logos beside a name']:,} logos beside a name, {time.time() - t0:.0f} s", flush=True)
    finally:
        live.stop()
    return total


def one(job):
    seed, a, out = job
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    os.environ["STATS_PACK_LOUD"] = "1"          # (an error the site would step over stops the check: ccstats/hidden.py)
    import counted
    home = a.get("home")
    if not home:
        home = counted.made(Path(a.get("work", "work")), seed, int(a.get("years", 2)), float(a.get("scale", 0.4)), int(a.get("few", 0)))
    with open(Path(out) / f"eye-{seed}.jsonl", "w", encoding="utf-8") as fh:
        def note(x):
            fh.write(json.dumps(dict(seed=seed, few=int(a.get("few", 0)), **x), ensure_ascii=False) + "\n")
            fh.flush()
        got = visit(home, dict(a, seed=int(a.get("seed", 1)) * 1000 + seed), note, log=lambda *z, **k: print(f"seed {seed}:", *z, **k))
    return got


def read(folders: list[str]) -> None:
    """Each kind of thing found, once: how often, on how many careers, and one example."""
    kinds = defaultdict(list)
    for f in folders:
        for x in Path(f).rglob("eye-*.jsonl"):
            for line in open(x, encoding="utf-8"):
                r = json.loads(line)
                page = re.sub(r"[?].*", "", r["url"])
                q = re.search(r"tab=([^&]+)", r["url"])
                what = re.sub(r"\d+(?:\.\d+)?", "#", r["what"]) if r["kind"] != "not sent" else r.get("tile", "") + " " + r.get("where", "")
                kinds[r["kind"], page.split("/")[1] if "/" in page else page, what[:70] if r["kind"] in ("fit", "align", "layout", "browser", "shape") else what[:50]].append((r, q and q[1]))
    for (k, page, _), v in sorted(kinds.items(), key=lambda z: (z[0][0], -len(z[1]))):
        r = v[0][0]
        print(f"{len(v)}x {k} /{page} | {r['what'][:170]}" + (f" [{r.get('tile', '')[:40]}: {r.get('text', '')[:80]}]" if r["kind"] == "not sent" or r.get("tile") else "")
              + f" | {r['url'][:110]} · {r['window']}" + (f" · after {' > '.join(r['clicked'])[:120]}" if r["clicked"] else "") + f" · seed {r['seed']}")


def main() -> None:
    if sys.argv[1] == "read":
        return read(sys.argv[2:])
    a = {k: v for k, v in (x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--")))
    out.mkdir(parents=True, exist_ok=True)
    if a.get("home"):
        seeds = list(range(int(a.get("procs", 1))))
        jobs = [(s, dict(a, seed=int(a.get("seed", 1)) + s), str(out)) for s in seeds]
    else:
        lo, hi = map(int, a["made"].split("-"))
        k, n = map(int, a.get("part", "1/1").split("/"))
        jobs = [(s, a, str(out)) for s in range(lo, hi + 1)[k - 1::n]]
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(int(a.get("procs", 3)), maxtasksperchild=1) as pool:
        total = sum(pool.imap_unordered(one, jobs, chunksize=1), Counter())
    print("in all", dict(total))
    sys.exit(1 if any(v for k, v in total.items() if k not in ("looks", "numbers")) else 0)


if __name__ == "__main__":
    main()

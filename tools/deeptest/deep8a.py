"""Deep test step 8a (plan item 15 (11), (u), (v)): every page of the owner's save opened in the browser at every
desktop width, in the owner's own colours, in the dark look and the night look, and a set of pages in every team's
colours. On each: the browser's console and page errors, the fit rules (nothing spills, is cut short or drawn over),
every number lined up with its heading, broken pictures, empty charts, and words that should never show ("NaN",
"undefined", "Infinity", "[object"). One screenshot of each page in the owner's colours is kept to look at.

    python3 -I tools/deeptest/deep8a.py <save folder> <k> <n>      (part k of n, from an empty folder)
"""
import sys, re, json, shutil, time, urllib.parse as U
sys.path[:0] = ["/home/user/crciekt20206", "/home/user/crciekt20206/tests", "/home/user/crciekt20206/tools"]
from pathlib import Path
from playwright import sync_api
from ccstats.local import CareerStore
from server.app import create_app
from server.theme import TEAM_COLOURS
from serverkit import Live
import test_web as TW

root, k, n = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
logos = sys.argv[4] if len(sys.argv) > 4 else ""      # the owner's logo files (kept outside the repository), if given
home = root / f"home_looks{k}"
shutil.rmtree(home, ignore_errors=True)
shutil.copytree(root / "home_mine", home)
if logos:   # chosen as the logos folder, as Settings → Logos does
    prefs = json.loads((home / "preferences.json").read_text()) if (home / "preferences.json").exists() else {}
    prefs["logos_folder"] = logos
    (home / "preferences.json").write_text(json.dumps(prefs, indent=1))
shots = root / "shots8"
shots.mkdir(exist_ok=True)

# (addresses as typed: the test server encodes them once, as a browser does)
pages = [p for p in TW.PAGES if p != "/no-such-page"]
for t in ("England", "Gujarat Titans", "Titans"):
    q = t
    pages += [f"/teams/{q}", f"/teams/{q}?tab=How they win", f"/teams/{q}?tab=Season", f"/teams/{q}?tab=Squad",
              f"/teams/{q}?tab=Eras", f"/?team={q}"]
# (each competition's latest season in the save)
for e, s in (("Indian Premier League", 2032), ("T20 Blast", 2027), ("Ranji Trophy", "2032/33"), ("ODI World Cup", 2039),
             ("Big Bash League", "2033/34"), ("County Championship · Division 1", 2027), ("Pakistan Super League", 2039)):
    base = f"/seasons?event={e}&season={str(s)}"
    pages += [base, base + "&tab=Tournament"]
for p in ("B Goodis", "E Gordon", "S Ranith", "J Root", "V Kohli"):
    q = p
    pages += [f"/players/{q}", f"/players/{q}?view=bowling", f"/players/{q}?view=story", f"/players/{q}?view=overview"]
for sec in ("Tests", "ODIs", "T20Is", "Indian Premier League", "Ranji Trophy"):
    q = sec
    pages += [f"/leaders?section={q}", f"/leaders/records?section={q}", f"/players/stories?section={q}",
              f"/insights/analytics?section={q}", f"/players?section={q}", f"/matches?section={q}"]
pages = sorted(set(pages))
LOOKS = [("", w) for w in (1280, 1366, 1536, 1920, 2560)] + [("India", 1280), ("India", 1920), ("none", 1366)]
NATION_PAGES = ["/", "/style-guide", "/teams", "/players/S Gill", "/players/S Gill?view=story", "/leaders",
                "/seasons?event=Indian Premier League&season=2032&tab=Tournament", "/insights", "/fixtures",
                "/players/stories?section=ODIs", "/teams/England?tab=How they win", "/settings/data-check"]
jobs = [(p, nat, w) for p in pages for nat, w in LOOKS] + [(p, nat, 1366) for nat in sorted(TEAM_COLOURS) for p in NATION_PAGES]
if logos:   # with logos: the pages that draw them, at every width, in light, dark and the night look
    import pickle
    cm = pickle.load(open(root / "career.pickle", "rb")).matches.sort_values(["date", "match_id"])
    pages += [f"/matches/{g.match_id.iloc[-1]}" for _, g in cm.groupby("section")]          # each competition's latest
    pages += [f"/matches/{x}" for x in cm[(cm.home == "England") | (cm.away == "England")].match_id.iloc[-5:]]
    pages = [p for p in pages if p.startswith(("/teams", "/seasons", "/?", "/players/", "/matches", "/leaders/hall", "/style-guide"))
             or p in ("/", "/inbox", "/fixtures", "/settings?tab=Logos")]
    jobs = [(p, nat, w) for p in pages for nat, w in LOOKS] + [(p, nat, 1366) for nat in sorted(TEAM_COLOURS) for p in NATION_PAGES[:4]]
    shots = root / "shots8_logos"
    shots.mkdir(exist_ok=True)
jobs = jobs[k::n]

EXTRA = r"""() => {
  const out = [];
  for (const svg of document.querySelectorAll(".t svg, .hero svg")) {
    const r = svg.getBoundingClientRect();
    if (r.width < 60 || r.height < 40) continue;
    if (!svg.querySelector("path, rect, circle, line, polyline, polygon, ellipse"))
      out.push({type: "empty chart", where: ((svg.closest(".t, .hero") || {}).querySelector?.(".tl") || {}).textContent || ""});
  }
  const text = document.body.innerText;
  for (const bad of ["NaN", "undefined", "Infinity", "[object", "null%", " null "]) {
    const i = text.indexOf(bad);
    if (i >= 0 && !(bad === "NaN" && /[A-Za-z]NaN|NaN[a-z]/.test(text.slice(Math.max(0, i - 1), i + 4))))
      out.push({type: "bad word", what: text.slice(Math.max(0, i - 50), i + 30).replace(/\s+/g, " ")});
  }
  return out;
}"""

live = Live(create_app(CareerStore(home), web=TW.WEB, watch_every=0))
print(f"part {k} of {n}: {len(jobs)} page looks", flush=True)
bad = done = 0
t0 = time.time()
with sync_api.sync_playwright() as pw:
    browser = pw.chromium.launch(**({"executable_path": TW.CHROME} if TW.CHROME else {}))
    for path, nat, w in jobs:
        url = path + (("&" if "?" in path else "?") + "nation=" + nat if nat else "")
        pg = browser.new_page(viewport={"width": w, "height": 900})
        said = []
        pg.on("console", lambda m: said.append(f"{m.type}: {m.text}"[:300]) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: said.append(f"error: {e}"[:300]))
        probs = []
        try:
            t = time.time()
            pg.goto(live.url(url), wait_until="networkidle", timeout=600000)
            pg.wait_for_selector("body[data-ready='1']", timeout=600000)
            took = time.time() - t
            probs += [dict(type="console", what=s) for s in said]
            probs += pg.evaluate(f"(\n{TW.FIT}\n)()")
            probs += [dict(type="align", **p) if isinstance(p, dict) else dict(type="align", what=p)
                      for p in pg.evaluate(f"(\n{TW.ALIGN}\n)()")]
            probs += pg.evaluate(EXTRA)
            broken = pg.evaluate("[...document.images].filter(i => i.complete && i.naturalWidth === 0 && i.style.display !== 'none').map(i => i.src)")
            probs += [dict(type="broken picture", what=b) for b in broken]
            if pg.locator("nav.rail a.nav").count() != 10:
                probs.append(dict(type="menu", what=f"{pg.locator('nav.rail a.nav').count()} links in the menu"))
            if not nat and w == 1366:
                name = re.sub(r"[^A-Za-z0-9]+", "_", path).strip("_")[:120] or "home"
                pg.screenshot(path=str(shots / f"{name}.png"), full_page=True)
        except Exception as e:  # noqa: BLE001
            took = time.time() - t
            probs.append(dict(type="did not open", what=str(e)[:300]))
        finally:
            pg.close()
        done += 1
        if probs:
            bad += 1
            print(f"PROBLEM {url} @{w}: {json.dumps(probs)[:1500]}", flush=True)
        if took > 5:
            print(f"SLOW {took:.1f}s {url} @{w}", flush=True)
        if done % 50 == 0:
            print(f"progress {done}/{len(jobs)}, {bad} with problems, {time.time() - t0:.0f}s", flush=True)
    browser.close()
live.stop()
print(f"DONE part {k}: {done} looks, {bad} with problems, {time.time() - t0:.0f}s", flush=True)

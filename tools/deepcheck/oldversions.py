"""Check 55: an update loses nothing, from each of the versions people have (the last five published ones).

    python tools/deepcheck/oldversions.py OUT K [--seed=N]          (on Windows: the K-th newest published version's own program)
    python tools/deepcheck/oldversions.py OUT --old=DIR [--seed=N]  (anywhere, for a try-out: the old version's code in DIR)

The old version is started in a home of its own and used as a person would, over its own addresses: a career added from a folder of (made-up) scorecards, teams picked, notes on matches, a schedule
and goals, a tournament's hosts, two names joined and one match's name split on Data check, the size and the ⓘ notes set, a backup made. Then it's closed, and this version opens on the same folder, as after
the update (the swap of the two folders itself is tools/update_check.py's, tried for real with every version published):
 - the career's settings file says everything it said (every note, goal, series, pick), and so do the pages that show them;
 - no page says something couldn't be worked out, and nothing is listed under Problems;
 - every page says what it says for somebody who never had the old version (the same cards and the same settings in a new home): nothing worked out by the old version is shown any more;
 - more matches arrive, and are counted; the backup the old version made can be put back.

OUT/old-VERSION.jsonl: a line for each thing found."""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
REPO = "mendoncalestyn4/crciekt20206"
BROKEN = re.compile(r"Couldn't be worked out|Couldn't read|Traceback")
# what a run of the program changes by itself in the settings: when it was last opened, what has been shown since
OWN = {"updated", "alert_log", "alerts_seen", "inbox", "daily", "untold", "forecasts", "fixture_changes", "remembered"}


def published(k: int) -> tuple[str, str]:
    """(the version, its zip's address) of the k-th newest release."""
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases?per_page=20", headers={"User-Agent": "Stats-Pack-check"})
    rel = [r for r in json.loads(urllib.request.urlopen(req, timeout=60).read()) if not r["draft"] and not r["prerelease"]]
    r = sorted(rel, key=lambda r: r["published_at"], reverse=True)[k - 1]
    return r["tag_name"].lstrip("v"), next(a["browser_download_url"] for a in r["assets"] if a["name"].endswith(".zip"))


class Run:
    """A version of the program running in a home: started, asked, closed."""

    def __init__(self, command: list[str], where: Path, home: Path):
        env = dict(os.environ, STATS_PACK_HOME=str(home), PYTHONIOENCODING="utf-8", STATS_PACK_NUMBER_CHECK="0", STATS_PACK_QUICK_CHECK="0")
        env.pop("PYTHONPATH", None)
        if command[0] == sys.executable:         # (a try-out: the code of a version, not its program)
            env["PYTHONPATH"] = str(where)
        lock = home / "running.json"
        lock.unlink(missing_ok=True)
        self.proc = subprocess.Popen([*command, "--no-window"], cwd=where, env=env, stdout=subprocess.DEVNULL, stderr=(home / "said.txt").open("wb"), start_new_session=os.name != "nt")
        self.home = home
        self.port = int(self.wait("it started", lambda: json.loads(lock.read_text(encoding="utf-8")) if lock.is_file() else None, 240)["port"])
        threading.Thread(target=self._window, daemon=True).start()

    def _window(self) -> None:
        """One window left open, as a browser would (each keeps one stream of news): without any, the program closes by itself four minutes after it started."""
        while self.proc.poll() is None:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/events", timeout=60) as r:
                    for _ in r:
                        pass
            except OSError:
                time.sleep(1)

    def wait(self, what: str, check, seconds: float):
        end, last = time.time() + seconds, None
        while time.time() < end:
            try:
                if got := check():
                    return got
            except Exception as e:  # noqa: BLE001
                last = e
            if self.proc.poll() is not None:
                raise SystemExit(f"FAILED: {what} (the program closed by itself, code {self.proc.returncode}): " + (self.home / "said.txt").read_text(encoding="utf-8", errors="replace")[-1500:])
            time.sleep(1)
        raise SystemExit(f"FAILED: {what} (waited {seconds:.0f} s; {last})")

    def ask(self, path: str, body: dict | None = None, timeout: float = 600):
        """(status, answer); a page still being worked out is asked again."""
        end = time.time() + timeout
        while True:
            req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"} if body is not None else {})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    code, got = r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                raw = e.read().decode("utf-8", "replace")
                try:
                    code, got = e.code, json.loads(raw)
                except ValueError:
                    code, got = e.code, {"crash": raw[:300]}
            if isinstance(got, dict) and got.get("working") and time.time() < end:
                time.sleep(1)
                continue
            return code, got

    def matches(self, n: int) -> None:
        self.wait(f"all {n} matches read", lambda: self.ask("/api/career")[1].get("matches") == n, 900)

    def stop(self) -> None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], capture_output=True)
        else:
            import signal
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except ProcessLookupError:          # (gone already)
                pass
        try:
            self.proc.wait(60)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(3)


def used(old: Run, cards: Path, mine: list[str], seed: int, say) -> dict:
    """The old version used as a person would. What was made, by kind."""
    rnd = random.Random(seed)
    n = len(list(cards.glob("*.txt")))
    code, out = old.ask("/api/settings", {"action": "add_folder", "name": "My career", "folder": str(cards)})
    assert code == 200, out
    old.matches(n)
    code, out = old.ask("/api/settings", {"action": "teams", "teams": mine})
    assert code == 200, out
    old.ask("/api/program", {"action": "tour_done"})
    did = {"matches": n, "noted": {}, "notes": 0, "plans": 0, "refused": 0}
    did["size"] = old.ask("/api/program", {"action": "size", "size": 80})[0]
    from ccstats.loader import Career
    c = Career.build("x", [(f.name, f.read_bytes()) for f in sorted(cards.glob("*.txt"))])
    m = c.matches.sort_values(["date", "match_id"])
    for mid in rnd.sample(m.match_id[m.home.isin(mine) | m.away.isin(mine)].tolist(), 5):
        said = f"Zoë's note, “rested” · {mid[:4]} – très bien 🏏"
        code, out = old.ask("/api/notes", {"match": mid, "text": said})
        did["notes"] += code == 200
        if code == 200:
            did["noted"][mid] = said
    # the schedule and the goals: the ones madeplan.py makes, sent over the old version's own address
    import types

    import madeplan
    from server import fixturespage as FP
    real = FP.apply

    def sent(career, settings, team, action, b):
        code, out = old.ask("/api/fixtures", dict(b, team=team, action=action))
        did["plans"] += code == 200
        did["refused"] += code != 200
        if code != 200:
            raise FP.Refused(str(out)[:200])
    FP.apply = sent
    try:
        madeplan.add(c, types.SimpleNamespace(fixtures=[]), seed, mine[:1])
    finally:
        FP.apply = real
    cup = next((r for r in m.itertuples() if "World" in r.event or "Champions" in r.event), None)
    if cup is not None:
        did["hosts"] = old.ask("/api/hosts", {"competition": cup.event, "year": str(cup.date.year), "hosts": ["India"]})[0]
    b = c.batting
    met = b.groupby(["team", "player"]).match_id.agg(set)
    pair = next(((x, y) for t, g in met.groupby(level=0) for x in g.index.get_level_values(1) for y in g.index.get_level_values(1) if x < y and not g[(t, x)] & g[(t, y)]), None)
    if pair:
        code, out = old.ask("/api/datacheck", {"action": "join", "name": pair[0], "keep": pair[1]})
        did["joined"], did["pair"] = code, list(pair)
        if code == 200:
            time.sleep(2)
            old.wait("the joined name is on every page", lambda: not (old.ask("/api/datacheck")[1].get("change") or {}).get("busy") and all(p["player"] != pair[0] for p in old.ask("/api/players")[1].get("players", [{"player": ""}])), 300)
    for u in ("/api/myteam", "/api/players", "/api/fixtures", "/api/records?section=Tests", "/api/statbystat"):
        old.ask(u)
    old.ask("/api/program", {"action": "page", "page": "/players"})
    did["backup"] = old.ask("/api/settings", {"action": "backup_now"})[0]
    say(f"used: {did}")
    return did


def told(home: Path) -> dict:
    return json.loads((home / "careers" / "My career" / "settings.json").read_text(encoding="utf-8"))


def missing(was, now, at: str = "") -> list[str]:
    """What the old settings said and the new ones don't (what's new beside it is no loss)."""
    if isinstance(was, dict) and isinstance(now, dict):
        return [x for k, v in was.items() for x in ([f"{at}.{k} is gone ({str(v)[:80]})"] if k not in now else missing(v, now[k], f"{at}.{k}"))]
    if isinstance(was, list) and isinstance(now, list):
        if len(was) != len(now):
            return [f"{at}: {len(was)} before, {len(now)} now"]
        return [x for i, (a, b) in enumerate(zip(was, now)) for x in missing(a, b, f"{at}[{i}]")]
    return [] if was == now else [f"{at}: {str(was)[:80]!r} is now {str(now)[:80]!r}"]


def main() -> None:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    plain, opt = [a for a in sys.argv[1:] if not a.startswith("--")], dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    out, seed = Path(plain[0]), int(opt.get("seed", 1))
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="old version "))
    if "old" in opt:
        version, old_cmd, old_at = "the code of " + Path(opt["old"]).name, [sys.executable, "tools/program_entry.py"], Path(opt["old"])
        new_cmd, new_at = [sys.executable, "tools/program_entry.py"], ROOT
    else:
        version, url = published(int(plain[1]))
        print("the old version:", version, flush=True)
        got = work / "old.zip"
        got.write_bytes(urllib.request.urlopen(url, timeout=600).read())
        zipfile.ZipFile(got).extractall(work / "old")
        exe = next((work / "old").rglob("Cricket Captain Stats Pack.exe"))
        new = next((ROOT / "dist").rglob("Cricket Captain Stats Pack.exe"))
        old_cmd, old_at, new_cmd, new_at = [str(exe)], exe.parent, [str(new)], new.parent
    found = open(out / f"old-{version.replace(' ', '-')}.jsonl", "w", encoding="utf-8")
    count = [0]

    def say(x):
        print(x, flush=True)

    def bad(kind: str, what, where: str = ""):
        count[0] += 1
        found.write(json.dumps(dict(version=version, seed=seed, kind=kind, what=str(what)[:900], where=where), ensure_ascii=False) + "\n")
        found.flush()
        print("FOUND", kind, where, str(what)[:300], flush=True)
    import makecareer as MC
    every = work / "every"
    facts = MC.make(seed, every, years=2, scale=0.3)
    files = sorted(every.glob("*.txt"), key=lambda f: (f.stat().st_mtime, f.name))
    cards, later = work / "Scorecards", files[-9:]
    cards.mkdir()
    for f in files[:-9]:
        shutil.copy2(f, cards / f.name)
    played = {t for f in files[:-9] for t in facts["my_teams"] if t in f.read_text(encoding="utf-8", errors="replace")}
    mine = [t for t in facts["my_teams"] if t in played][:2]
    home, fresh = work / "home", work / "fresh"
    home.mkdir()
    # ---- the old version, used
    a = Run(old_cmd, old_at, home)
    try:
        was_program = a.ask("/api/program")[1]
        did = used(a, cards, mine, seed, say)
    finally:
        a.stop()
    before = told(home)
    shutil.copy2(home / "careers" / "My career" / "settings.json", work / "settings-before.json")
    # ---- this version on the same folder
    b = Run(new_cmd, new_at, home)
    try:
        now_program = b.ask("/api/program")[1]
        say(f"{was_program.get('version')} -> {now_program.get('version')}")
        if now_program.get("size") != 80 and did["size"] == 200:
            bad("a setting lost", f"the size: 80 before, {now_program.get('size')} now")
        b.matches(did["matches"])
        after = told(home)
        for x in missing({k: v for k, v in before.items() if k not in OWN}, after):
            bad("a setting lost", x)
        notes = before.get("notes") or {}
        if len(notes) != did["notes"]:
            bad("a note never kept", f"{did['notes']} written, {len(notes)} in the settings")
        for mid, text in did["noted"].items():          # (the settings keep them by the card's own name, a page by the match)
            got = b.ask(f"/api/match/{quote(mid, safe='')}")[1]
            if text not in json.dumps(got, ensure_ascii=False):
                bad("a note not shown", text, f"/api/match/{mid}")
        # ---- a home that never had the old version: the same cards, the same settings
        (fresh / "careers").mkdir(parents=True)
        c = Run(new_cmd, new_at, fresh)
        try:
            code, got = c.ask("/api/settings", {"action": "add_folder", "name": "My career", "folder": str(cards)})
            assert code == 200, got
            c.matches(did["matches"])
        finally:
            c.stop()
        mine_now = json.loads((fresh / "careers" / "My career" / "settings.json").read_text(encoding="utf-8"))
        (fresh / "careers" / "My career" / "settings.json").write_text(json.dumps({**before, "folder": mine_now.get("folder", "")}), encoding="utf-8")
        for x in ("settings.kept.json", "career.stats-pack.zip", "career.ready.pickle"):
            (fresh / "careers" / "My career" / x).unlink(missing_ok=True)
        shutil.rmtree(fresh / "kept", ignore_errors=True)
        c = Run(new_cmd, new_at, fresh)
        try:
            c.ask("/api/program", {"action": "size", "size": 80})
            c.matches(did["matches"])
            if did.get("joined") == 200:          # (the two names joined by the old version's user: a choice kept with the matches, not in the settings)
                assert c.ask("/api/datacheck", {"action": "join", "name": did["pair"][0], "keep": did["pair"][1]})[0] == 200
                c.wait("the joined name is on every page", lambda: not (c.ask("/api/datacheck")[1].get("change") or {}).get("busy")
                       and all(p["player"] != did["pair"][0] for p in c.ask("/api/players")[1].get("players", [])), 300)
            from harvest import addresses
            from onwindows import said

            from ccstats.loader import Career
            career = Career.build("x", [(f.name, f.read_bytes()) for f in sorted(cards.glob("*.txt"))])
            rnd, ask = random.Random(seed), []
            for kind, us in addresses(career, mine, ["pages", "players", "matches", "teams", "comps", "close"]).items():
                ask += [(kind, u) for u in rnd.sample(us, min(len(us), 160 if kind == "pages" else 40))]
            same = 0
            for kind, u in ask:
                u = quote(u, safe="/?&=%+|") if "%" not in u else u
                (s1, g1), (s2, g2) = b.ask(u), c.ask(u)
                if s1 != s2 or s1 >= 500:
                    bad("a page's answer", f"{s1} after the update, {s2} for a new user", u)
                    continue
                t = json.dumps(g1, ensure_ascii=False)
                if hit := BROKEN.search(t):
                    bad("a page that couldn't be worked out", t[max(0, hit.start() - 80): hit.end() + 160], u)
                if clean(said(g1)) != clean(said(g2)):
                    bad("another answer than a new user's", differs(clean(said(g1)), clean(said(g2))), u)
                same += 1
            say(f"{same} answers of {len(ask)} set beside a new user's")
        finally:
            c.stop()
        pr = b.ask("/api/problems")[1]
        if isinstance(pr, dict) and (pr.get("items") or pr.get("problems")):
            bad("something under Problems", pr.get("items") or pr.get("problems"))
        # ---- and it goes on: new matches, then the old version's backup put back
        for f in later:
            shutil.copy2(f, cards / f.name)
        b.matches(did["matches"] + len(later))
        listed = (b.ask("/api/settings?tab=Backups")[1].get("backups") or {}).get("items", [])
        files_ = [x["file"] for x in listed if not x.get("before_restore")]
        if did["backup"] == 200 and not files_:
            bad("the old version's backup isn't listed", str(listed)[:300])
        for f in files_[-1:]:
            code, got = b.ask("/api/settings", {"action": "restore", "file": f})
            if code != 200:
                bad("the old version's backup can't be put back", got)
            else:
                b.matches(did["matches"] + len(later))
                for x in missing({k: v for k, v in before.items() if k not in OWN}, told(home)):
                    bad("lost with the backup put back", x)
    finally:
        b.stop()
    say(f"in all {count[0]} found, from {version}")
    sys.exit(1 if count[0] else 0)


def clean(g):
    """An answer without what is each run's own: a number a pop-up or a goal is known by, when something was last read."""
    if isinstance(g, dict):
        return {k: clean(v) for k, v in g.items() if k not in ("at", "read_at", "folder", "ready", "updated", "file", "size_mb", "since", "seen")}
    return [clean(x) for x in g] if isinstance(g, list) else g


def differs(a, b, at: str = "") -> str:
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if a.get(k) != b.get(k):
                return differs(a.get(k), b.get(k), f"{at}.{k}")
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                return differs(x, y, f"{at}[{i}]")
    return f"{at}: {str(a)[:200]!r} after the update, {str(b)[:200]!r} for a new user"


if __name__ == "__main__":
    main()

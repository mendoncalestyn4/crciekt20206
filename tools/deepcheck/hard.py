"""Hard use of made-up careers (deep checks 20 to 27 and 32), each part on careers of its own:

    python tools/deepcheck/hard.py OUT --made=A-B [--parts=odd,undo,two,grow,flood,broken] [--part=K/N] [--procs=3] [--work=DIR] [--n=N]

odd     every address with wrong, missing and strange picks, every change sent with rubbish: never a server error, never a file outside the site's own folder (21, 23)
undo    names joined, split, a match left out, hosts, schedule, goals, notes, teams: done and undone, then every page as before; a joined name gone from every page; a backup put back whole (22, 26, 27)
two     two careers, switched while pages are being asked for: each answer one career's or the other's, and after the switch the right one's (24)
grow    a career grown one card at a time, some pages opened and counted again after each (25)
flood   hundreds of cards at once, the same ones again under other names, cards dated far ahead (32)
broken  cards cut short, doubled, with odd letters, lines missing or changed places, junk files: the career still opens, and what counts is whole cards only (20)

OUT/hard-*.jsonl: a line for each thing found."""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools"), str(Path(__file__).resolve().parent)]
NASTY = ["", " ", "0", "-1", "99999999999999999999", "1e400", "NaN", "null", "None", "undefined", "true", "[]", "{}", "|", "||||", "a|b|c", "<script>alert(1)</script>", "../../../../etc/passwd", "..\\..\\windows\\win.ini",
         "%00", "\x00", "'; DROP TABLE x; --", "é", "名前", "🏏", "\u202e", "x" * 5000, "Tests|Tests", "Tests|Nowhere", "2028|", "|2028", "Nobody At All", "England", "all", "All seasons", "1.5", "+5", "０", "/", "\\", "C:\\", "file:///etc/passwd", "=1+1"]
JUNK = [None, True, 0, -1, 1e308, "", "x", "../../x", "x" * 20000, [], [None], [[[]]], {}, {"a": {"b": []}}, "\x00", "<b>", ["England"] * 500]
VOLATILE = {"history", "when", "at", "ready", "busy", "seen", "message", "version", "made", "backups", "log", "changes", "undo", "fixture_changes", "checked", "saved"}


def steady(v):
    """An answer without what may change from one moment to the next."""
    if isinstance(v, dict):
        return {k: steady(x) for k, x in v.items() if k not in VOLATILE}
    return [steady(x) for x in v] if isinstance(v, list) else v


def differ(a, b, at="") -> str:
    """The first place where two answers aren't the same ("" when they are)."""
    if type(a) is not type(b):
        return f"{at}: {str(a)[:80]!r} v {str(b)[:80]!r}"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b), key=str):
            if x := differ(a.get(k, "<nothing>"), b.get(k, "<nothing>"), f"{at}.{k}"):
                return x
        return ""
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{at}: {len(a)} long v {len(b)}"
        return next((x for i, (p, q) in enumerate(zip(a, b)) if (x := differ(p, q, f"{at}[{i}]"))), "")
    return "" if a == b else f"{at}: {str(a)[:90]!r} v {str(b)[:90]!r}"


class Site:
    def __init__(self, home, note, seed: int):
        import clicks
        self.clicks, self.note, self.rnd, self.home = clicks, note, random.Random(seed), Path(home)
        self.app, self.live = clicks.site_of(home)
        self.site = self.app.state.site
        self.career = self.site.career()
        self.known = clicks.Known(self.career, seed)
        self.spec = clicks.pages(self.known)
        self.count: Counter = Counter()

    def ask(self, url: str, data=None, kind="application/json", most: float = 60):
        """(status, answer) of an address; a change when `data`."""
        body = None if data is None else data if isinstance(data, bytes) else json.dumps(data).encode()
        q = urllib.request.Request(f"http://127.0.0.1:{self.live.port}{url}", data=body, headers={"Content-Type": kind, "Origin": f"http://127.0.0.1:{self.live.port}"} if body is not None else {}, method="POST" if body is not None else "GET")
        t0 = time.time()
        while True:
            try:
                with urllib.request.urlopen(q, timeout=most) as r:
                    got = r.read()
                    status = r.status
            except urllib.error.HTTPError as e:
                got, status = e.read(), e.code
            try:
                got = json.loads(got)
            except ValueError:
                got = got[:300].decode("utf-8", "replace")
            if (status == 503 or isinstance(got, dict) and got.get("working")) and time.time() - t0 < most:
                time.sleep(0.15)
                continue
            self.count["asked"] += 1
            return status, got

    def good(self, n: int) -> list[str]:
        """Addresses as a reader's clicks would make them."""
        out: list[str] = []

        def keep(url):
            out.append(url)
            return self.ask(url)
        self.clicks.click(keep, self.known, self.spec, n, log=lambda *a, **k: None)
        return list(dict.fromkeys(u for u in out if not u.startswith(("/api/fixtures", "/api/inbox"))))

    def fresh(self) -> None:
        self.career = self.site.career()


def odd(s: Site, n: int) -> None:
    before = sorted(p.name for p in s.home.parent.iterdir())
    look = s.good(12)
    was = {u: steady(s.ask(u)[1]) for u in look}
    routes = [r for r in s.app.routes if getattr(r, "path", "").startswith("/api")]
    for _ in range(n):
        p = s.rnd.choice(list(s.spec))
        q = {k.lstrip("!"): s.rnd.choice(NASTY) if s.rnd.random() < 0.6 else str(s.spec[p][k](s.known.seen.get(p, {}), {})) for k in s.rnd.sample(list(s.spec[p]), s.rnd.randint(0, len(s.spec[p])))}
        if s.rnd.random() < 0.2:
            q[s.rnd.choice(["zzz", "", "tab", "section", "season", "id"])] = s.rnd.choice(NASTY)
        url = p + "?" + "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in q.items())
        t0 = time.time()
        try:
            status, got = s.ask(url)
        except Exception as e:      # noqa: BLE001
            s.note("odd pick", f"no answer: {type(e).__name__} {str(e)[:120]}", url[:600])
            continue
        if status >= 500 or time.time() - t0 > 45:            # (four careers at once on a machine with four cores: a page nobody has opened yet took 20 to 22 seconds there, 5 here)
            s.note("odd pick", f"status {status} in {time.time() - t0:.0f} s: {str(got)[:200]}", url[:600])
        elif status == 200:
            for x in s.clicks.odd(got):
                if not any(v and v in x for v in q.values()):
                    s.note("odd pick", x[:240], url[:600])
            if "root:x:0" in str(got)[:20000]:
                s.note("safety", "a file of the computer in the answer", url[:600])
    for _ in range(n // 4):                       # (names and files in the address itself)
        kind = s.rnd.choice(["match", "logo/team", "logo/comp", "careers"])
        x = quote(s.rnd.choice([v for v in NASTY if v.strip()])[:300], safe="" if s.rnd.random() < 0.5 else "/")
        url = f"/api/{kind}/{x}" + ("/file" if kind == "careers" else "") + ("?size=" + quote(s.rnd.choice(NASTY)[:50]) if "logo" in kind else "")
        try:
            status, got = s.ask(url)
            if status >= 500:
                s.note("odd address", f"status {status}: {str(got)[:200]}", url[:300])
            if "root:x:0" in str(got):
                s.note("safety", "a file of the computer in the answer", url[:300])
        except Exception as e:      # noqa: BLE001
            if "control characters" not in str(e):
                s.note("odd address", f"no answer: {type(e).__name__} {str(e)[:120]}", url[:300])
    actions = sorted(set(re.findall(r'action == "(\w+)"', "".join((ROOT / f).read_text(encoding="utf-8") for f in ("server/app.py", "server/fixturespage.py", "ccstats/datacheck.py")))) - {"reset", "remove", "browse", "update", "quit", "demo", "restore", "focus"})
    fields = ["name", "folder", "team", "player", "keep", "new_name", "match", "match_id", "text", "teams", "key", "kind", "goal", "goals", "rows", "size", "file", "new", "year", "hosts", "competition", "month", "n", "dates", "opponent", "format", "id", "section", "lines"]
    for _ in range(n // 2):
        r = s.rnd.choice([x for x in routes if "POST" in (x.methods or ()) and x.path not in ("/api/upload",)])
        body = {f: s.rnd.choice(JUNK) for f in s.rnd.sample(fields, s.rnd.randint(0, 6))}
        body["action"] = s.rnd.choice(actions) if s.rnd.random() < 0.85 else s.rnd.choice(JUNK)
        sent = json.dumps(body).encode() if s.rnd.random() < 0.9 else s.rnd.choice([b"", b"{", b"[]", b"null", b"\xff\xfe", b'"x"', b"1"])
        try:
            status, got = s.ask(r.path, sent, s.rnd.choice(["application/json"] * 9 + ["text/plain"]))
            if status >= 500 and status != 507:
                s.note("rubbish sent", f"status {status}: {str(got)[:200]}", f"{r.path} {sent[:300]!r}")
        except Exception as e:      # noqa: BLE001
            s.note("rubbish sent", f"no answer: {type(e).__name__} {str(e)[:120]}", f"{r.path} {sent[:300]!r}")
    if sorted(p.name for p in s.home.parent.iterdir()) != before:
        s.note("safety", "something new beside the site's own folder", str(sorted(p.name for p in s.home.parent.iterdir())))
    # (what was refused changed nothing: any change that did go through was a proper one; the pages still open)
    for u in was:
        if s.ask(u)[0] != 200:
            s.note("after the rubbish", f"{u} answers {s.ask(u)[0]}", u)


def undo(s: Site, n: int) -> None:
    from ccstats import datacheck as DK
    c = s.career
    urls = s.good(n)
    mine = s.site.my_teams(c)
    urls += [f"/api/fixtures?team={quote(mine[0])}&tab={t}" for t in ("Schedule", "Goals", "Milestones")] if mine else []

    def all_() -> dict:
        return {u: (st, steady(g)) for u in urls for st, g in [s.ask(u)]}

    def compare(what: str, a: dict, b: dict) -> None:
        for u in urls:
            if a[u] != b[u]:
                s.note("not the same again", f"{what}: {a[u][0]} v {b[u][0]} {differ(a[u][1], b[u][1])}"[:400], u)

    def post(path, body, may=()):
        status, got = s.ask(path, body)
        if status != 200 and status not in may:
            s.note("a change refused", f"{status}: {str(got)[:200]}", f"{path} {json.dumps(body)[:300]}")
        for _ in range(600):                          # (a Data check change goes on by itself; the page shows it's busy)
            if not ((s.ask("/api/datacheck")[1] or {}).get("state") or {}).get("busy"):
                break
            time.sleep(0.1)
        return status == 200
    names = list(DK.players(c))
    s.rnd.shuffle(names)
    pair = next(((a, b) for a in names[:80] for b in names[80:200] if not DK.played_together(c, a, b)), None)
    # (the pages of the players about to be changed: a page that doesn't change when it should shows there)
    who = list(dict.fromkeys([*(pair or ()), names[1]]))
    urls += [u for p in who for u in (f"/api/player?name={quote(p)}", f"/api/player_filtered?name={quote(p)}")]
    before = all_()
    mid = s.rnd.choice(list(c.matches.match_id)) if len(c.matches) > 3 else None
    changes = []
    if pair:
        changes.append(("a name joined", "/api/datacheck", dict(action="join", name=pair[0], keep=pair[1]), dict(action="undo", kind="merge", key=pair[0])))
        p, team = names[1], None
        teams = DK.teams_of(c, p)
        team = teams[0] if teams else None
        if team:
            changes.append(("a name split", "/api/datacheck", dict(action="split", player=p, team=team, new_name=f"{p} (Other)"), dict(action="undo", kind="split", key=dict(player=p, team=team, new_name=f"{p} (Other)"))))
    if mid:
        changes.append(("a match left out", "/api/datacheck", dict(action="leave_out", match_id=mid), dict(action="undo", kind="exclude", key=mid)))
        changes.append(("a note", "/api/notes", dict(match=mid, text="A note with <b>marks</b> & 'signs' 🏏"), dict(match=mid, text="")))
    mine = s.site.my_teams(c, unplayed=True)          # (all of them, one that hasn't played yet too: that's what goes back)
    if mine:
        changes.append(("your teams", "/api/settings", dict(action="teams", teams=mine[:1]), dict(action="teams", teams=mine)))
    for what, path, do, back in changes:
        if not post(path, do):
            continue
        time.sleep(0.2)
        s.fresh()
        if what == "a name joined":
            during = all_()
            if all(during[u] == before[u] for u in urls):
                s.note("nothing changed", what, json.dumps(do)[:200])
            gone = re.compile(rf"(?<![\w'’-]){re.escape(pair[0])}(?![\w'’-]| \()")
            for u, (st, got) in during.items():
                if st == 200 and quote(pair[0]) not in u and pair[0] not in u and gone.search(json.dumps(got, ensure_ascii=False)):
                    s.note("the old name still there", pair[0], u)
        post(path, back)
        time.sleep(0.2)
        s.fresh()
        compare(what, before, all_())
    # a backup, then a change, then the backup back
    if post("/api/settings", dict(action="backup_now")):
        files = [p.name for p, _ in s.site.store.backups(s.career.name)]
        if mid:
            post("/api/datacheck", dict(action="leave_out", match_id=mid))
        if files and post("/api/settings", dict(action="restore", file=files[0])):
            s.fresh()
            compare("a backup put back", before, all_())


def two(s: Site, n: int, work: Path, seed: int) -> None:
    import makecareer as MC
    from ccstats.local import Watcher
    MC.make(seed + 500000, work / "second", years=1, scale=0.3)
    store = s.site.store
    Watcher(store).create("Second", work / "second")
    names = ["Random", "Second"]
    urls, truth = [], {}
    for name in names:
        s.ask("/api/careers/current", dict(name=name))
        s.fresh()
        s.known = s.clicks.Known(s.career, seed)
        s.spec = s.clicks.pages(s.known)
        urls += s.good(max(12, n // 3))
    urls = list(dict.fromkeys(urls))
    for name in names:
        s.ask("/api/careers/current", dict(name=name))
        truth[name] = {u: (st, steady(g)) for u in urls for st, g in [s.ask(u)]}
    done = []

    def reader(k: int):
        r = random.Random(seed * 10 + k)
        while not done:
            u = r.choice(urls)
            try:
                st, got = s.ask(u)
            except Exception as e:      # noqa: BLE001
                s.note("while switching", f"no answer: {type(e).__name__} {str(e)[:100]}", u)
                continue
            got = (st, steady(got))
            if all(got != truth[x][u] for x in names):
                s.note("neither career's answer", f"{st} {differ(truth[names[0]][u][1], got[1])}"[:300], u)
    readers = [threading.Thread(target=reader, args=(k,), daemon=True) for k in range(5)]
    [t.start() for t in readers]
    for i in range(n):
        name = names[(i + 1) % 2]
        if s.ask("/api/careers/current", dict(name=name))[0] != 200:
            s.note("the switch refused", name, "")
        u = s.rnd.choice(urls)
        st, got = s.ask(u)
        if (st, steady(got)) != truth[name][u]:
            s.note("the other career's answer", f"after switching to {name}: {differ(truth[name][u][1], steady(got))}"[:300], u)
        time.sleep(s.rnd.random() * 0.05)
    done.append(1)
    [t.join(60) for t in readers]


def grow(work: Path, note, seed: int, n: int, count: Counter) -> None:
    import clicks
    import makecareer as MC
    from ccstats.local import CareerStore, Watcher
    facts = MC.make(seed, work / "all", years=1, scale=0.3)
    cards = sorted((work / "all").glob("*.txt"), key=lambda f: f.stat().st_mtime)[:n]
    here = work / "Scorecards"
    here.mkdir()
    shutil.copy2(cards[0], here)
    home = work / "home"
    w = Watcher(CareerStore(home))
    w.create("Random", here)
    _, st = w.store.load_settings("Random")
    st.my_teams, st.teams_asked = facts["my_teams"], True
    w.store.save_settings(st)
    app, live = clicks.site_of(home)
    try:
        for k in range(1, len(cards) + 1):
            if k > 1:
                shutil.copy2(cards[k - 1], here)
                app.state.site.watcher.sync(str(here))
            c = app.state.site.career()
            if len(c.matches) + len(getattr(c, "leftovers", [])) < k:
                note("a card not taken in", f"{len(c.matches)} matches after {k} cards", cards[k - 1].name)
            tally: Counter = Counter()
            known = clicks.Known(c, seed + k)
            s = Site.__new__(Site)
            s.live, s.count = live, count
            _, wrong = clicks.click(lambda u: Site.ask(s, u), known, clicks.pages(known), 30, clicks.checker(c, tally), log=lambda *a, **q: None)
            count["figures"] += sum(tally.values())
            for u, what in wrong:
                note("grown to " + str(k), str(what)[:400], u)
    finally:
        live.stop()


def flood(work: Path, note, seed: int, count: Counter) -> None:
    import makecareer as MC
    from ccstats.local import CareerStore, Watcher
    MC.make(seed, work / "all", years=2, scale=0.5)
    cards = sorted((work / "all").glob("*.txt"))
    one, twice = work / "one", work / "twice"
    one.mkdir()
    twice.mkdir()
    for f in cards:
        shutil.copy2(f, one)
        shutil.copy2(f, twice)
    r = random.Random(seed)
    for f in r.sample(cards, min(40, len(cards))):
        for k in range(r.randint(1, 10)):
            shutil.copy2(f, twice / f"{f.stem} ({k + 1}).txt")
    for name, folder in (("one", one), ("twice", twice)):
        Watcher(CareerStore(work / f"home-{name}")).create("Random", folder)
    a, b = (CareerStore(work / f"home-{x}").load("Random")[0] for x in ("one", "twice"))
    count["cards"] += len(cards)
    if sorted(a.matches.match_id) != sorted(b.matches.match_id):
        note("counted twice", f"{len(a.matches)} matches, {len(b.matches)} with copies in the folder", f"seed {seed}")
    for t in ("innings", "batting", "bowling"):
        x, y = getattr(a, t), getattr(b, t)
        if len(x) != len(y) or int(x.runs.sum()) != int(y.runs.sum()):
            note("counted twice", f"{t}: {len(x)} rows {int(x.runs.sum())} runs v {len(y)} rows {int(y.runs.sum())} runs", f"seed {seed}")


def damage(text: str, r: random.Random) -> tuple[str, str]:
    """(what was done, the card after it): one thing that can go wrong with a file."""
    lines = text.split("\n")
    k = r.randrange(len(lines))
    what = r.choice(["cut short", "cut inside a line", "a line gone", "a line twice", "two lines changed places", "a digit changed", "a letter changed", "odd letters", "a block gone", "the card twice", "blank lines", "no ending", "a tail of nulls", "spaces gone"])
    if what == "cut short":
        lines = lines[: r.randint(1, len(lines) - 1)]
    elif what == "cut inside a line":
        return what, text[: r.randint(1, len(text) - 1)]
    elif what == "a line gone":
        del lines[k]
    elif what == "a line twice":
        lines.insert(k, lines[k])
    elif what == "two lines changed places":
        j = r.randrange(len(lines))
        lines[k], lines[j] = lines[j], lines[k]
    elif what in ("a digit changed", "a letter changed"):
        at = [i for i, ch in enumerate(text) if (ch.isdigit() if what == "a digit changed" else ch.isalpha())]
        i = r.choice(at)
        new = r.choice([d for d in ("0123456789" if what == "a digit changed" else "aeXq#") if d != text[i]])
        return what, text[:i] + new + text[i + 1:]
    elif what == "odd letters":
        for _ in range(r.randint(1, 30)):
            j = r.randrange(len(lines))
            lines[j] = lines[j][:3] + r.choice(["\ufffd", "\x00", "é", "名", "\u202e", "\t"]) + lines[j][3:]
    elif what == "a block gone":
        del lines[k: k + r.randint(3, 25)]
    elif what == "the card twice":
        lines = lines + lines
    elif what == "blank lines":
        lines = [x for y in lines for x in (y, "")]
    elif what == "no ending":
        return what, text.rstrip()
    elif what == "a tail of nulls":
        return what, text[: r.randint(len(text) // 2, len(text))] + "\x00" * r.randint(10, 4000)
    elif what == "spaces gone":
        lines[k] = re.sub(r" +", " ", lines[k])
    return what, "\n".join(lines)


def plain(figures: tuple) -> tuple:
    """A card's figures with the names as printed (without the team added to a name two players share)."""
    return tuple(tuple(sorted(tuple(re.sub(r" \([^)]*\)$", "", str(v)) for v in row) for row in t)) for t in figures)


def told_apart(c, hurt: dict) -> bool:
    """A name shared by two players, one of them only on a damaged card (a letter of it changed made it another player's name): told apart, as asked."""
    odd = set(c.matches[c.matches.source.isin(hurt)].match_id)
    b = c.batting[~c.batting.match_id.isin(odd)]
    return any(r.team not in set(b[b.player.isin([r.player, r.new_name])].team) or r.keep not in set(b[b.player.isin([r.player, r.new_name])].team) for r in c.auto_splits.itertuples())


def nobody_can_know(whole, c, a: str, b: str) -> str:
    """`_nobody`, the lines set beside each other by name (two of them changed places) or by place (a name changed)."""
    return _nobody(whole, c, a, b, "player") or _nobody(whole, c, a, b, "position")


def _nobody(whole, c, a: str, b: str, by: str) -> str:
    """Why a damaged card can be counted without a word, or "": the one figure changed is tied to nothing else on the card and still possible, or the one
    name changed is listed on Data check among the names that may be one player."""
    from ccstats import checks
    kinds = set()
    for t in ("innings", "batting", "bowling"):
        x, y = (getattr(k, t) for k in (whole, c))
        x, y = (d[d.match_id == m].drop(columns="match_id").astype(object).where(lambda d: d.notna(), None) for d, m in ((x, a), (y, b)))
        if "player" in x:          # (two of one name in a side are told apart by who's printed first, so their lines changing places can't be seen)
            x, y = (d.assign(player=d.player.astype(str).str.replace(r" \(\d+\)$", "", regex=True)) for d in (x, y))
        x, y = (d.sort_values([q for q in ("innings_no", by, "runs", "balls") if q in d], kind="stable").reset_index(drop=True) for d in (x, y))
        if len(x) != len(y):
            return ""
        for d in (x, y):                 # ("Y Gayle or G Gayle", which of two it was: said in the order their lines stand in, so two lines changing places turn it round)
            for col in d.columns:
                d[col] = [" or ".join(sorted(v.split(" or "))) if isinstance(v, str) and " or " in v else v for v in d[col]]
        for col in x.columns:
            if list(x[col]) != list(y[col]):
                kinds.add((t, col))
    names = kinds & {("batting", "player"), ("bowling", "player")}
    if names:
        new = [set(d[d.match_id == m].player) for d, m in ((whole.batting, a), (c.batting, b))]
        may = checks.merge_suggestions(c)
        listed = set(map(frozenset, zip(may.other, may.keep))) if len(may) else set()
        gone, came = ({re.sub(r" \([^)]*\)$", "", p) for p in s} for s in (new[0] - new[1], new[1] - new[0]))
        # (a name that's on no other card can't be told from a misprint of itself, nor another initial from another player: "X Virk" for "M Virk")
        elsewhere = {re.sub(r" \([^)]*\)$", "", p) for p in set(c.batting.player) | set(c.bowling.player)}
        if gone == came or not gone & elsewhere or any(p[:1] != q[:1] and p[1:] == q[1:] or min(len(p.split()[-1]), len(q.split()[-1])) < 5 for p in gone for q in came) or any(frozenset((p, q)) in listed for p in gone for q in came):
            kinds -= names | {("batting", "bowler"), ("batting", "fielder"), ("batting", "fielder_resolved"), ("batting", "dismissal")}
        else:
            return ""
    if ("batting", "dismissal") in kinds and not kinds & {("batting", "bowler"), ("batting", "fielder")}:
        kinds.discard(("batting", "dismissal"))                 # (a letter wrong in how somebody got out, and the bowler and the fielder found all the same)
    loose = {("batting", "balls"), ("batting", "fours"), ("batting", "sixes"), ("batting", "position"), ("bowling", "dots"), ("bowling", "maidens"),
             ("batting", "fielder"), ("batting", "fielder_resolved")}           # (which of two Atwals held a catch, once the other's name was misprinted: no page says who caught it)
    return ", ".join(sorted(col for _, col in kinds)) or "a name" if kinds <= loose else ""


def broken(work: Path, note, seed: int, n: int, count: Counter) -> None:
    """Whole cards must all be there and just as they are without the broken ones; a damaged one is left out and listed, or counted as the whole one was, or counted and said to not add up."""
    import makecareer as MC
    from ccstats.loader import Career
    MC.make(seed, work / "all", years=1, scale=0.3)
    cards = sorted((work / "all").glob("*.txt"))
    texts = {f.name: f.read_bytes().decode("utf-8", "replace") for f in cards}
    r = random.Random(seed)
    names = list(texts)
    r.shuffle(names)
    whole = Career.build("Whole", [(x, t.encode()) for x, t in texts.items()], times={x: 1e9 + i for i, x in enumerate(texts)})
    of = dict(zip(whole.matches.source, whole.matches.match_id))
    figures = lambda c, mid: tuple(tuple(sorted(map(tuple, t[t.match_id == mid].drop(columns=["match_id"]).astype(str).values.tolist()))) for t in (c.innings, c.batting, c.bowling))      # noqa: E731
    was = {src: figures(whole, mid) for src, mid in of.items()}
    for round_ in range(max(1, n // 40)):
        hurt = {x: damage(texts[x], r) for x in r.sample(names, min(max(4, len(names) // 3), len(names)))}
        files = [(x, hurt[x][1] if x in hurt else t) for x, t in texts.items()]
        files += [(f"junk{k}.txt", r.choice(["", "\x00" * 500, "hello", "Scorecard\n", "%PDF-1.4", texts[names[0]][:200]])) for k in range(3)]
        count["damaged cards"] += len(hurt)
        try:
            c = Career.build("Hurt", [(x, t.encode()) for x, t in files], whole.fixes, times={x: 1e9 + i for i, (x, _) in enumerate(files)})
        except Exception as e:      # noqa: BLE001
            note("the career didn't open", f"{type(e).__name__}: {str(e)[:200]}", " / ".join(x.strip() for x in traceback.format_exc().splitlines()[-5:-1])[:500])
            for x, (what, t) in hurt.items():             # (which one did it)
                try:
                    Career.build("One", [(x, t.encode())])
                except Exception as e1:      # noqa: BLE001
                    note("a card that stops everything", f"{what}: {type(e1).__name__}: {str(e1)[:160]}", f"seed {seed} {x}")
            continue
        now = dict(zip(c.matches.source, c.matches.match_id))
        left = set(c.leftovers.match_id) if len(c.leftovers) else set()
        said = set(c.matches.match_id[~c.matches.recognised.astype(bool)]) | set(c.problems.match_id) | set(c.corrections.match_id if "match_id" in c.corrections else []) | set(c.guesses.match_id if "match_id" in c.guesses else [])
        for x in texts:
            if x not in of:
                continue
            if x not in hurt:
                if x not in now and of[x] not in left:
                    twin = [h for h in hurt if now.get(h) == of[x] or h in now and set(hurt[h][1].split("\n")[:3]) == set(texts[x].split("\n")[:3])]
                    note("a whole card left out", f"because of {[hurt[h][0] for h in twin]}", f"seed {seed} round {round_} {x}")
                elif x in now and plain(figures(c, now[x])) != plain(was[x]):
                    rows = [str(sorted(set(p) ^ set(q)))[:300] for p, q in zip(plain(was[x]), plain(figures(c, now[x]))) if p != q]
                    j = c.auto_joins
                    if len(j) and (j.keep_matches == j.other_matches).any() and all(x_ in str(rows) for x_ in j.keep[j.keep_matches == j.other_matches].head(1)):
                        count["nobody can know: which spelling is the right one, a match each"] += 1
                        continue
                    note("a whole card changed", f"by a damaged one beside it: {rows[:2]}", f"seed {seed} round {round_} {x}")
                elif x in now and figures(c, now[x]) != was[x] and set(c.auto_splits.new_name) < set(whole.auto_splits.new_name):
                    count["nobody can know: that a name is two players', the other's card being the damaged one"] += 1
                elif x in now and figures(c, now[x]) != was[x] and not told_apart(c, hurt):
                    note("a name on a whole card changed", f"{sorted(set(c.auto_splits.new_name) ^ set(whole.auto_splits.new_name))}", f"seed {seed} round {round_} {x}")
            elif x in now and now[x] not in said and figures(c, now[x]) != was[x]:
                why = nobody_can_know(whole, c, of[x], now[x])
                if why:
                    count[f"nobody can know: {why}"] += 1
                    continue
                import difflib
                lines = [q for q in difflib.unified_diff(texts[x].split("\n"), hurt[x][1].split("\n"), lineterm="", n=0) if q[:1] in "+-" and q[:3] not in ("+++", "---")]
                rows = [str(set(p) ^ set(q))[:260] for p, q in zip(was[x], figures(c, now[x])) if p != q]
                note("a damaged card counted without a word", f"{hurt[x][0]}: {lines[:4]} → {rows[:1]}"[:600], f"seed {seed} round {round_} {x}")


def one(job):
    part, seed, a, out = job
    os.environ["STATS_PACK_NUMBER_CHECK"] = os.environ["STATS_PACK_QUICK_CHECK"] = "0"
    os.environ["STATS_PACK_LOUD"] = "1"          # (an error the site would step over stops the check: ccstats/hidden.py)
    import counted
    t0, count, n = time.time(), Counter(), int(a.get("n", 0))
    work = Path(a.get("work", "work")) / f"{part}-{seed}"
    work.mkdir(parents=True, exist_ok=True)
    with open(Path(out) / f"hard-{part}-{seed}.jsonl", "w", encoding="utf-8") as fh:
        def note(kind, what, where):
            count["found"] += 1
            fh.write(json.dumps(dict(part=part, seed=seed, kind=kind, what=what, where=where), ensure_ascii=False) + "\n")
            fh.flush()
        try:
            if part in ("odd", "undo", "two"):
                s = Site(counted.made(work, seed, 1, 0.3, 0), note, seed)
                try:
                    odd(s, n or 700) if part == "odd" else undo(s, n or 45) if part == "undo" else two(s, n or 60, work, seed)
                finally:
                    s.live.stop()
                count += s.count
            elif part == "grow":
                grow(work, note, seed, n or 45, count)
            elif part == "flood":
                flood(work, note, seed, count)
            else:
                broken(work, note, seed, n or 400, count)
        except Exception as e:      # noqa: BLE001
            note("the check itself stopped", f"{type(e).__name__}: {str(e)[:200]}", " / ".join(x.strip() for x in traceback.format_exc().splitlines()[-7:-1])[:700])
    if not count["found"]:
        shutil.rmtree(work, ignore_errors=True)
    print(f"{part} {seed}: {dict(count)}, {time.time() - t0:.0f} s", flush=True)
    return Counter({f"{part} {k}": v for k, v in count.items()})


def read(folders: list[str]) -> None:
    """Each kind once: how often, one example."""
    from collections import defaultdict
    kinds = defaultdict(list)
    for f in folders:
        for x in Path(f).rglob("hard-*.jsonl"):
            for line in open(x, encoding="utf-8"):
                r = json.loads(line)
                path = re.sub(r"[?].*", "", r["where"]) if r["where"].startswith("/api") else ""
                kinds[r["part"], r["kind"], path, re.sub(r"\d+|'[^']*'", "#", r["what"])[:60]].append(r)
    for (p, k, path, _), v in sorted(kinds.items(), key=lambda z: (z[0][0], -len(z[1]))):
        print(f"{len(v)}x {p}: {k} | {v[0]['what'][:230]} | {v[0]['where'][:260]} | seed {v[0]['seed']}")


def main() -> None:
    if sys.argv[1] == "read":
        return read(sys.argv[2:])
    a = {k: v for k, v in (x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)}
    out = Path(next(x for x in sys.argv[1:] if not x.startswith("--")))
    out.mkdir(parents=True, exist_ok=True)
    lo, hi = map(int, a["made"].split("-"))
    k, n = map(int, a.get("part", "1/1").split("/"))
    jobs = [(p, s, a, str(out)) for s in range(lo, hi + 1) for p in a.get("parts", "odd,undo,two,grow,flood,broken").split(",")][k - 1::n]
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(int(a.get("procs", 3)), maxtasksperchild=1) as pool:
        total = sum(pool.imap_unordered(one, jobs, chunksize=1), Counter())
    print("in all", dict(total))
    sys.exit(1 if any(k.endswith(" found") for k in total) else 0)


if __name__ == "__main__":
    main()

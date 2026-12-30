"""The stats server: answers the new website's questions from the engine, sends the logos, tells the browser when new
matches arrive, and serves the website itself (web/dist).

Only your own computer can reach it: it listens on 127.0.0.1, answers only to the names 127.0.0.1 and localhost (so
a web page elsewhere can't reach it by renaming itself), and changes are only accepted as JSON (which another site
can't send without asking first)."""

from __future__ import annotations

import asyncio
import contextlib
import shutil
import hashlib
import json
import pickle
import sys
import threading
import time
from collections import Counter, deque
from pathlib import Path

import anyio
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from ccstats import alerts as ALERTS
from ccstats.absent import Absent, BadAsk
from ccstats import depth as DP
from ccstats import datacheck
from ccstats import hidden
from ccstats import keep as KEEP
from ccstats import logos as LG
from ccstats import search as SR
from ccstats.colours import TEAM_COLOURS
from ccstats.local import CareerStore
from ccstats.competitions import ordered as in_order

from . import matchplanpage, seriesmarkspage, analyticspage, comparepage, comppage, fixturespage, settingspage, datacheckpage, leaderteams, storiespage, insightspage, leaderspage, matchpage, myteam, plannerpage, playerpage, previewpage, reviewpage, rivalriespage, round9, seasonpage, styleguide, teampage, tvtpage, xilab
from .cache import ASKED, Packed, _stamp as cache_stamp, aim_fits, carried as cache_carried, forget as cache_forget, kept, page_carried, page_made, pages_carried, put as cache_put, ready as cache_ready, save as save_kept, settled
from .progress import HOLD, progressive
from . import numbercheck, pagerests, progress, quickcheck, readyplan, sent, warmers, whoteams
from .site import Site
from .problems import REQUEST, Problems, report as problems_report
from ccstats.bygroup import of_match

WEB = Path(__file__).resolve().parent.parent / "web" / "dist"
HOSTS = ["127.0.0.1", "localhost"]
SITE_SIZES = (100, 90, 80, 70)   # how big everything is, in % (your pick of 3 December: 90 to start)


def notes_on(prefs: dict) -> bool:
    """Whether the ⓘ note beside each box's title shows (your answer of 3 December: on to start, a switch to hide)."""
    return prefs.get("notes_on", True) is not False


def site_size(prefs: dict) -> int:
    v = prefs.get("site_size", 90)
    return v if v in SITE_SIZES else 90


LOGO_SIZES = range(12, 481)   # pixels across (the biggest: a team page heading at 175%, 3 December); anything else is refused


class Hub:
    """What happened (new matches, files that couldn't be read, each check of the folders), for every open page. The
    last few are kept, so a page that lost its connection for a moment catches up when it's back; and each page is told, first of all, which run of the program this is and how much
    news it has had, so one that comes back later knows whether anything passed it by."""

    def __init__(self, keep: int = 50):
        self.last_id = 0
        self.run, self.news = f"{time.time_ns():x}", 0
        self.recent: deque[tuple[int, dict]] = deque(maxlen=keep)
        self._queues: set[asyncio.Queue] = set()

    def publish(self, event: dict) -> int:
        self.last_id += 1
        self.news += event.get("type") not in ("checked", "focus")
        event = dict(event, news=self.news)
        self.recent.append((self.last_id, event))
        for q in list(self._queues):
            q.put_nowait((self.last_id, event))
        return self.last_id

    def subscribe(self, after: int | None) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        if after is not None:
            for i, e in self.recent:
                if i > after:
                    q.put_nowait((i, e))
        self._queues.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._queues.discard(q)


def _json(data, status: int = 200) -> JSONResponse:
    req = REQUEST.get()
    # a page sent in parts (progress.py) is noted once, when it's whole: the browser asks again every half second
    # meanwhile, and the same part would otherwise be counted once per ask
    if req is not None and status == 200 and not (isinstance(data, dict) and data.get("working")):
        where, problems, site, *_ = req
        try:
            problems.note_failed_parts(data, where, site.current() or "")
        except Exception:  # noqa: BLE001 - noting a problem must never become one
            pass
    if req is not None and req[3]:       # (got ready before anyone asks: kept, and nobody reads this but for the competitions it opened on: _ask)
        return JSONResponse({"ticked": data["ticked"]} if isinstance(data, dict) and isinstance(data.get("ticked"), list) else {}, status_code=status)
    if req is not None and status == 200 and isinstance(data, dict):
        try:   # team logos beside player names in every table (16 December): server/whoteams.py
            data = whoteams.annotate(data, req[4].get("career") or req[2].career(), req[0])       # (the career it was worked out on: another may have been opened since)
        except Exception:  # noqa: BLE001 - a logo never stops a page
            pass
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})


OVERALL = "Overall"   # every competition counted together, as an address and a remembered pick say it (web/src/format.ts)


def _overall(career, qs: str) -> str:
    """An address asking for "Overall", with every competition of the career in its place (each page keeps the ones it
    has: a player's, a team's)."""
    from urllib.parse import parse_qsl, urlencode
    from ccstats.competitions import ordered
    every = "|".join(ordered(career.matches, career.matches.section.unique())) if career is not None else ""
    return urlencode([(k, every if k == "section" and v == OVERALL else v) for k, v in parse_qsl(qs, keep_blank_values=True)])


ASKING = [0]   # pages being answered for you, or new matches being taken in, right now (the warm-up waits meanwhile)
LASTLY = [0.0]   # when one was last answered (the check of the site's own numbers runs only while nothing is asked for)
QUIET = {"/api/events", "/api/warmup", "/api/health", "/api/problems"}   # asked all the time: never a reason to wait


class Watch:
    """For each request: which page is being answered and where to note its problems (read by _json)."""

    def __init__(self, app, problems: Problems, site):
        self.app, self.problems, self.site = app, problems, site

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        qs = scope.get("query_string", b"").decode("latin-1")
        token = REQUEST.set((scope.get("path", "") + (f"?{qs}" if qs else ""), self.problems, self.site, bool(scope.get("warm")), {}))
        mine = scope.get("path", "").startswith("/api/") and not scope.get("warm") and scope["path"] not in QUIET
        if mine:
            ASKING[0] += 1
        try:
            if f"section={OVERALL}" in qs:
                scope = dict(scope, query_string=_overall(await anyio.to_thread.run_sync(self.site.career), qs).encode("latin-1"))
            await self.app(scope, receive, send)
        finally:
            REQUEST.reset(token)
            if mine:
                ASKING[0] -= 1
                LASTLY[0] = time.time()


class Squeeze:
    """Answers sent squeezed (gzip), so big pages arrive sooner; never the live news stream, which must flow at once."""

    def __init__(self, app):
        self.app, self.gz = app, GZipMiddleware(app, minimum_size=1024)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path") != "/api/events":
            return await self.gz(scope, receive, send)
        return await self.app(scope, receive, send)


def _error(message: str, status: int) -> JSONResponse:
    return _json({"error": message}, status)


def _unread(e: ValueError):
    """What was sent couldn't be taken: not JSON at all, or something else where a word or a list belongs (sent.py)."""
    return _error(str(e), 400 if isinstance(e, sent.Refused) else 415)


async def _body(request: Request) -> dict:
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise ValueError("send JSON")
    return sent.checked(await request.json())


HOLD_MOST = 30.0        # seconds the pages being worked out wait at most for the watched folder to be read (one on a disk that has gone to sleep holds nothing up for longer)


def _short_turns() -> None:
    """The program's threads take turns of a thousandth of a second, not five (and on Windows its clock ticks that often: a turn there lasted until the next tick, a sixty-fourth of a
    second). Whoever waits for the disk or the browser gives its turn away each time, and beside a page being worked out it waited a whole turn for every small file and every answer
    (24 December: five thousand files looked at in 25 seconds instead of a fiftieth of one)."""
    sys.setswitchinterval(0.001)
    if sys.platform == "win32":
        with contextlib.suppress(Exception):        # (a Windows that doesn't allow it: the longer turns it had)
            import ctypes
            ctypes.windll.winmm.timeBeginPeriod(1)


def create_app(store: CareerStore | None = None, web: Path | None = None, watch_every: float = 2.0,
               program=None) -> Starlette:
    """The server. `watch_every` seconds between checks of the watched folders (0: never, for tests): every 2 seconds,
    so a new scorecard is on the site within a second or two of the game saving it (your decision, 14 November)."""
    site = Site(store)
    KEEP.DIR = site.store.root / "kept"     # sums and answers kept between starts (ccstats/keep.py, cache.py)
    hub = Hub()
    web = Path(web) if web else WEB
    problems = Problems(site.store.root / "problems.json")
    hidden.tell = lambda where, what, detail: problems.add("server", where, what, detail)      # (an error caught so the rest can go on: still said)

    # ------------------------------------------------------------------ careers and colours
    async def health(request: Request):
        return _json({"ok": True, "site": "Stats Pack", "careers": len(site.names())})

    async def careers(request: Request):
        names = await anyio.to_thread.run_sync(site.names)
        return _json({"careers": names, "current": await anyio.to_thread.run_sync(site.current),
                      "folders": await anyio.to_thread.run_sync(site.folders)})

    async def choose_career(request: Request):
        try:
            name = str((await _body(request)).get("name", ""))
        except ValueError as e:
            return _unread(e)
        try:
            await anyio.to_thread.run_sync(site.select, name)
        except Absent:
            return _error(f"There's no career called {name!r}.", 404)
        return _json({"current": name})

    def _career_info():
        c = site.career()
        if c is None:
            return None
        s = site.settings(c.name)
        m = c.matches
        return {"name": c.name, "matches": int(len(m)),
                "sections": in_order(m, m.section.unique()),   # the agreed order (Tests, ODIs, T20Is, ...)
                "seasons": sorted(map(str, m.season.unique()), reverse=True),
                "my_teams": site.my_teams(c), "my_teams_picked": site.my_teams(c, unplayed=True),
                "teams_asked": bool(s.teams_asked) if s else True,
                "folder": s.folder if s else "", "checked_at": site.checked_at or None,
                "latest": m.date.max().strftime("%Y-%m-%d") if len(m) else None}

    async def career(request: Request):
        info = await anyio.to_thread.run_sync(_career_info)
        if info is None:
            return _error("No career is open yet.", 404)
        return _json(info)

    async def theme_(request: Request):
        nation = request.query_params.get("nation", "")
        if nation not in TEAM_COLOURS and nation != "none":            # (an address with a country the site doesn't know opens in your own colours: it stayed blank for ever, 25 December)
            nation = ""
        if nation == "none":
            from .theme import tokens
            return _json(tokens(None))
        return _json(await anyio.to_thread.run_sync(site.theme, nation))

    async def nations(request: Request):
        return _json({"nations": sorted(TEAM_COLOURS)})

    # ------------------------------------------------------------------ logos
    def _logo(kind: str, name: str, size: int, dark: bool) -> bytes:
        book = site.logos()
        path = book.team(name) if kind == "team" else book.comp(name)
        return LG.png(path, size, LG.look_on(book.style(path), dark)) if path is not None else b""

    async def logo(request: Request):
        kind, name = request.path_params["kind"], request.path_params["name"].removesuffix(".png")
        try:
            size = int(request.query_params.get("size", "48"))
        except ValueError:
            size = 0
        if kind not in ("team", "comp") or size not in LOGO_SIZES:
            return _error(f"Ask for a team or comp logo, {LOGO_SIZES[0]} to {LOGO_SIZES[-1]} pixels.", 400)
        page = request.query_params.get("page", "")
        dark = (await anyio.to_thread.run_sync(site.theme))["dark"] if page not in ("dark", "light") else page == "dark"
        data = await anyio.to_thread.run_sync(_logo, kind, name, size, dark)
        if not data:
            return Response(status_code=404, headers={"Cache-Control": "no-store"})
        # a picture changed in the game shows at once: the browser asks again each time, but keeps the picture and
        # gets it again only when it changed (its fingerprint), so an unchanged logo costs a tiny answer, not a picture
        tag = '"' + hashlib.sha1(data).hexdigest()[:20] + '"'
        head = {"Cache-Control": "no-cache", "ETag": tag}
        if tag in request.headers.get("if-none-match", ""):
            return Response(status_code=304, headers=head)
        return Response(data, media_type="image/png", headers=head)

    def _logo_names():
        """Which names have a picture: every team in the career and every team in the game (a side can be picked and
        searched for before its first match), every competition in the career. The website shows a logo only for
        these, so it never asks for one that isn't there."""
        from ccstats import catalogue as CAT
        from ccstats import fixtures as FX
        c, book = site.career(), site.logos()
        teams = set(FX.NATIONS) | set(CAT.every_team())
        comps: set = set()
        if c is not None:
            m = c.matches
            teams |= set(m.home) | set(m.away)
            comps |= set(m.section) | set(m.event) | set(m.competition)
        return {"teams": sorted(t for t in teams if t and book.team(t) is not None),
                "comps": sorted(x for x in comps if x and book.comp(x) is not None)}

    async def logo_names(request: Request):
        return _json(await anyio.to_thread.run_sync(_logo_names))

    # ------------------------------------------------------------------ the style guide
    def _styleguide():
        c = site.career()
        if c is None:
            return None
        mine = site.my_teams(c)
        # kept like every other page (it was worked out afresh on every open: 7 s after a restart)
        return kept(c, ("styleguide", tuple(mine)), lambda: styleguide.build(c, mine))

    async def styleguide_(request: Request):
        data = await anyio.to_thread.run_sync(_styleguide)
        if data is None:
            return _error("No career is open yet.", 404)
        return _json(data)

    # ------------------------------------------------------------------ Matches
    def _with_career(fn):
        """Run fn(career) in a worker thread; None (404) when no career is open. When new matches come in while a page is still being worked out, it stops there and is worked
        out for the career as it is now. (24 December: a heavy page left open was asked for again after each of the ten to twenty bursts a batch comes in, and each was worked
        out to its end, one beside the other: a page of every competition's rankings took a hundred seconds, and My team waited for its turn.)"""
        async def run():
            def go():
                for again in range(3):
                    c, began = site.career(), time.monotonic()
                    if c is None:
                        return None
                    if (req := REQUEST.get()) is not None:
                        req[4]["career"] = c
                    if again == 2 or KEEP.GOING.get() is not None:        # (never more than twice; and a page got ready ahead goes by what the round says)
                        return fn(c)

                    def wanted(c=c, began=began) -> bool:
                        if time.monotonic() - began > 1.0:                # (a page that's there already never waits for new matches to be read)
                            _hold()
                        return not getattr(c, "_gone", False)
                    token = KEEP.GOING.set(wanted)
                    try:
                        return fn(c)
                    except KEEP.Over:
                        continue
                    finally:
                        KEEP.GOING.reset(token)
            return await anyio.to_thread.run_sync(go)
        return run

    async def matches_(request: Request):
        q = request.query_params
        def make(c):
            r, m = site.remembered(c), c.matches
            here = set(m.section.unique())
            remembered = "|".join(x for x in r.get("section", "").split("|") if x in here)
            asked = q.get("team", "")
            if asked and remembered:   # (a team asked for: a remembered competition it never played isn't used)
                played = set(m.section[(m.home == asked) | (m.away == asked)])
                remembered = "|".join(x for x in remembered.split("|") if x in played)
            section = q.get("section", "") or remembered
            pool = m if section in ("", "All sections") else m[m.section.isin(section.split("|"))]
            team = q.get("team", "") or (r["team"] if not q.get("section") and r.get("team") in set(pool.home) | set(pool.away) else "")
            return matchpage.finder(c, section, team, site.my_teams(c))
        data = await _with_career(make)()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def best_(request: Request):
        q = request.query_params
        data = await _with_career(lambda c: matchpage.best_games(c, q.get("section", "All sections"), q.get("team", "")))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def match_(request: Request):
        mid = request.path_params["mid"]

        def make(c):          # (kept like any other page; your note on the match is put in as it stands now)
            mine = site.my_teams(c)
            got = kept(c, ("match", mid, tuple(mine)), lambda: matchpage.page(c, mid, mine, {}))
            return {**got, "note": site.notes(c).get(got["source"], "")}
        try:
            data = await _with_career(make)()
        except Absent:
            return _error("There's no such match in this career.", 404)
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def note_(request: Request):
        try:
            body = await _body(request)
        except ValueError as e:
            return _unread(e)
        mid, text = str(body.get("match", "")), str(body.get("text", ""))
        if len(text) > 5000:
            return _error("A note can be up to 5,000 characters.", 400)

        def go():
            c = site.career()
            if c is None:
                return None
            hit = of_match(c, "matches", mid)
            if hit.empty:
                raise Absent(mid)
            return site.set_note(hit.source.iloc[0], text)
        try:
            saved = await anyio.to_thread.run_sync(go)
        except Absent:
            return _error("There's no such match in this career.", 404)
        if saved is None:
            return _error("No career is open yet.", 404)
        return _json({"note": saved, "saved": bool(saved)})

    # ------------------------------------------------------------------ Settings, careers, backups (stage 4)
    UPLOADS: dict[str, dict] = {}

    def _backup_noted(name: str, note: str) -> None:
        made, why = site.store.checked_backup(name, note=note)
        if why:
            problems.add("server", "backups", why, career=name)

    async def settings_(request: Request):
        if request.method == "GET":
            return _json(await anyio.to_thread.run_sync(lambda: settingspage.page(site)))
        try:
            b = await _body(request)
        except ValueError as e:
            return _unread(e)
        action = str(b.get("action", ""))

        def go():
            st = site.store
            if DCSTATE["busy"] and action in ("restore", "rename", "remove", "reset", "add_folder", "demo"):
                raise settingspage.Refused("A Data check change is still being made: wait a moment, then try again.")
            if action == "browse":
                return dict(folder=settingspage.choose_folder(str(b.get("start", ""))) or "",
                            unavailable="" if settingspage._can_browse() else
                            "The Windows folder window only opens when the site runs on Windows: paste the folder path instead.")
            if action == "add_folder":
                out = settingspage.add_folder(site, str(b.get("name", "")), str(b.get("folder", "")))
                return dict(out, message=f"Added {out['name']}")
            if action == "demo":
                out = settingspage.demo(site)
                return dict(out, message="The demo league is open")
            if action == "rename":
                old, new = str(b.get("name", "")), str(b.get("new", ""))
                try:
                    st.rename(old, new)
                except ValueError as e:
                    raise settingspage.Refused(str(e)) from None
                except Absent:
                    raise settingspage.Refused("There's no career by that name any more.") from None
                site.forget(old)
                if site.current_name == old:
                    site.current_name = new.strip()
                return dict(message=f"Renamed {old} to {new.strip()}")
            if action == "remove":
                name = str(b.get("name", ""))
                if b.get("sure") is not True:
                    raise settingspage.Refused("Tick 'Yes, remove it' first.")
                try:
                    made = st.remove(name)
                except Absent:
                    raise settingspage.Refused("There's no career by that name any more.") from None
                site.forget(name)
                if site.current_name == name:
                    site.current_name = None
                return dict(message=f"Removed {name}" + (" (a backup was made first)" if made else ""))
            if action == "reset":
                if b.get("sure") != "DELETE EVERYTHING":
                    raise settingspage.Refused("Type DELETE EVERYTHING in the box to confirm.")
                n = st.reset_all()
                for name in list(site._careers):
                    site.forget(name)
                site.current_name = None
                return dict(message=f"Deleted {n['careers']} career{'s' if n['careers'] != 1 else ''} and "
                                    f"{n['backups']} backup{'s' if n['backups'] != 1 else ''}. Your game's Scorecards folders weren't touched.")
            if action == "teams":
                teams = [str(t) for t in (b.get("teams") or [])]
                ok = set(settingspage.team_choices(site.career()))
                bad = [t for t in teams if t not in ok]
                if bad:
                    raise settingspage.Refused(f"Not a team in the game: {', '.join(bad)}.")
                site.update_settings(lambda x: (setattr(x, "my_teams", teams), setattr(x, "teams_asked", True)))
                if teams:
                    st.save_preference("last_teams", teams)
                return dict(message="Saved your teams" if teams else "No teams picked")
            if action == "teams_never":
                site.update_settings(lambda x: setattr(x, "teams_asked", True))
                return dict(message="Won't ask again for this career")
            if action == "backup_now":
                name = site.current() or ""
                made, why = st.checked_backup(name)
                if not made:
                    raise settingspage.Refused(why or "No career to back up.")
                return dict(message="Backed up.")
            if action == "restore":
                name = site.current() or ""
                hit = next((x for x in st.backups(name) if x[0].name == str(b.get("file", ""))), None)
                if hit is None:
                    raise settingspage.Refused("That backup isn't there any more.")
                made = hit[1]
                settingspage.put_back(site, name, hit[0])
                return dict(message=f"Restored the backup from {time.strftime('%d %b %Y, %H:%M', time.localtime(made)).lstrip('0')}. "
                                    "Any newer matches still in your Scorecards folder are added back within a few seconds.")
            if action == "logos_folder":
                st.save_preference("logos_folder", str(b.get("folder", "")).strip())
                return dict(message="Logos folder saved")
            raise settingspage.Refused(f"Unknown change {action!r}.")

        def alone():
            if DCSTATE["busy"] or action not in ("add_folder", "demo", "rename", "remove", "reset", "restore"):
                return go()               # (a Data check change going on: said so, not waited for; and never "browse", Windows' own window, open for as long as you like)
            with site.changing:
                return go()
        try:
            out = await anyio.to_thread.run_sync(alone)
        except settingspage.Refused as e:
            return _error(str(e), 400)
        except Absent:
            return _error("No career is open yet.", 404)
        except OSError as e:          # a full disk or a protected folder: said plainly, with what to do
            said = settingspage.disk_words(e, str(site.store.root))
            if said is None:
                raise
            return _error(said, 507)
        return _json(out)

    async def upload_(request: Request):
        """Uploaded scorecards come in batches ({token, files: [{name, data (base64)}]}), then {token, finish: mode,
        name}: a new career, or added to the one on screen."""
        try:
            b = await _body(request)
        except ValueError as e:
            return _unread(e)

        def go():
            token = str(b.get("token") or "") or FX_new_token()
            box = UPLOADS.setdefault(token, {"files": [], "at": time.time()})
            for k in [k for k, v in UPLOADS.items() if time.time() - v["at"] > 3600]:
                UPLOADS.pop(k, None)
            box["files"] += settingspage.decode(list(b.get("files") or []))
            if not b.get("finish"):
                return dict(token=token, got=len(box["files"]))
            files = UPLOADS.pop(token, {"files": []})["files"]
            with site.changing:
                out = settingspage.from_upload(site, files, str(b.get("finish")), str(b.get("name", "")))
            return dict(out, message=f"Loaded into {out['name']}")
        try:
            out = await anyio.to_thread.run_sync(go)
        except settingspage.Refused as e:
            return _error(str(e), 400)
        except OSError as e:
            said = settingspage.disk_words(e, str(site.store.root))
            if said is None:
                raise
            return _error(said, 507)
        return _json(out)

    def FX_new_token() -> str:
        import secrets
        return secrets.token_hex(8)

    async def career_file(request: Request):
        name = request.path_params["name"]
        if name not in site.names():
            return _error(f"There's no career called {name!r}.", 404)
        data = (site.store._dir(name) / "career.stats-pack.zip").read_bytes()
        safe = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in name).strip() or "career"
        return Response(data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{safe}.stats-pack.zip"',
                                 "Cache-Control": "no-store"})

    def _before_update() -> None:
        """A copy of every career before an update (your answer 13): the site's code changed since it last started."""
        st = site.store
        now = KEEP.version()
        last = str(st.preferences().get("last_version") or "")
        if last and last != now:
            for name in site.names():
                try:
                    _backup_noted(name, "before-update")
                except Exception:  # noqa: BLE001 - a backup that fails is noted, never stops the start
                    pass
        if last != now:
            try:
                st.save_preference("last_version", now)
            except OSError:
                pass

    # ------------------------------------------------------------------ Data check (stage 4)
    DCSTATE = {"busy": False, "what": "", "done": "", "error": "", "at": 0.0}

    def _apply_fixes(name: str, fixes, message: str) -> None:
        """Every number worked out again with the new Data check choices (in the background, the site usable), after
        a backup of the career; then every page made ready again."""
        try:
            made, why = site.store.checked_backup(name, note="before-data-check")
            if why:
                problems.add("server", "backups", why, career=name)
            with site.changing:
                # the career already open (never read from disk again), changed, saved, and kept open as it is
                career = site.raw(name)
                settings = site.settings(name)
                if career is None or settings is None:
                    career, settings = site.store.load(name)
                new = career.with_fixes(fixes)
                site.store.save(new, settings, together=site.lock, then=lambda: site.keep(name, new))
            DCSTATE.update(busy=False, done=message, error="", at=time.time())
            hub.publish({"type": "datacheck", "career": name, "message": message})
            asyncio.run_coroutine_threadsafe(_rewarm(), LOOP[0]) if LOOP[0] else None
        except Exception as e:  # noqa: BLE001 - the change didn't happen: said so, nothing half-done
            DCSTATE.update(busy=False, done="", error=f"Not changed: {type(e).__name__}: {e}", at=time.time())

    async def _rewarm():
        WARM["career"] = site.current() or ""        # (so the watch loop doesn't begin the same round a second time)
        asyncio.get_running_loop().run_in_executor(None, warm)

    async def datacheck_(request: Request):
        if request.method == "GET":
            q = request.query_params
            data = await _with_career(lambda c: datacheckpage.page(
                c, dict(q), DCSTATE, getattr(site.settings(c.name), "folder", "") or ""))()
            return _json(data) if data is not None else _error("No career is open yet.", 404)
        try:
            b = await _body(request)
        except ValueError as e:
            return _unread(e)
        action = str(b.get("action", ""))

        def go():
            c = site.career()
            if c is None:
                return None
            if b.get("preview"):
                return dict(preview=datacheck.preview(c, action, b))
            if DCSTATE["busy"]:
                raise datacheck.Refused("Another change is still being made: wait a moment.")
            fixes, message = datacheck.change(c, action, b)
            ok, free, need = site.store.room_for_backup(c.name)
            if not ok:
                raise datacheck.Refused(f"Not enough room on the disk for the backup made before a change: {free / 1e6:,.0f} MB "
                                        f"free, {need / 1e6:,.0f} MB needed. Free some space first.")
            DCSTATE.update(busy=True, what=message.replace("Done: ", "").replace("Undone: ", ""), done="", error="", at=time.time())
            import threading
            threading.Thread(target=_apply_fixes, args=(c.name, fixes, message), daemon=True).start()
            return dict(started=True, message="Updating every number with your change…")
        try:
            out = await anyio.to_thread.run_sync(go)
        except datacheck.Refused as e:
            return _error(str(e), 400)
        if out is None:
            return _error("No career is open yet.", 404)
        return _json(out)

    async def datacheck_teams(request: Request):
        p = request.query_params.get("player", "")
        data = await _with_career(lambda c: {"teams": datacheck.teams_of(c, p)})()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    # ------------------------------------------------------------------ the daily summary (stage 4)
    async def daily_(request: Request):
        """The first time you open the site each day: what happened since you last looked (matches, records,
        milestones, goals). POST marks it seen for today."""
        def go():
            c = site.career()
            if c is None:
                return None
            s = site.settings(c.name)
            if s is None:
                return {"show": False}
            today = time.strftime("%Y-%m-%d")
            dy = dict(s.daily or {})
            if request.method == "POST":
                site.update_settings(lambda x: setattr(x, "daily", {"day": today, "at": time.time()}))
                return {"show": False}
            if dy.get("day") == today:
                return {"show": False}
            since = float(dy.get("at") or 0)
            if not since:   # the very first day: nothing to sum up yet, start counting from now
                site.update_settings(lambda x: setattr(x, "daily", {"day": today, "at": time.time()}))
                return {"show": False}
            log = [x for x in (s.alert_log or []) if float(x.get("at", 0)) > since]
            if not log:
                site.update_settings(lambda x: setattr(x, "daily", {"day": today, "at": time.time()}))
                return {"show": False}
            matches = sum(int(str(x["text"]).split(" ")[0]) for x in log if x["kind"] == "matches" and str(x["text"]).split(" ")[0].isdigit())
            groups: dict = {}
            for x in log:
                if x["kind"] != "matches":
                    groups.setdefault(x["title"], []).append(x["text"])
            return {"show": True, "since": time.strftime("%a %d %b, %H:%M", time.localtime(since)).replace(" 0", " ", 1), "matches": matches,
                    "groups": [{"title": k, "items": v[-8:], "more": max(0, len(v) - 8)} for k, v in groups.items()]}
        data = await anyio.to_thread.run_sync(go)
        return _json(data or {"show": False})

    # ------------------------------------------------------------------ Fixtures (stage 4)
    def _fixtures(c, q):
        mine = site.my_teams(c, unplayed=True)
        s = site.settings(c.name)
        team = q.get("team", "") if q.get("team", "") in mine else (mine[0] if mine else "")
        if team and s is not None:   # the forecasts for series still to start, kept once, before ball one
            new = fixturespage.new_forecasts(c, s, team)
            if new:
                site.update_settings(lambda x: setattr(x, "forecasts", {**new, **dict(x.forecasts)}))
                s = site.settings(c.name)
        return fixturespage.page(c, dict(q), mine, s)

    async def fixtures_(request: Request):
        if request.method == "POST":
            try:
                body = await _body(request)
            except ValueError as e:
                return _unread(e)
            action, team = str(body.get("action", "")), str(body.get("team", ""))

            def go():
                c = site.career()
                if c is None:
                    return None
                if team not in site.my_teams(c, unplayed=True):
                    raise fixturespage.Refused("Schedules are made for your own teams: pick that team in Settings first.")
                return site.update_settings(lambda st: fixturespage.apply(c, st, team, action, body))
            try:
                got = await anyio.to_thread.run_sync(go)
            except fixturespage.Refused as e:
                return _error(str(e), 400)
            if got is None:
                return _error("No career is open yet.", 404)
            data, msg = got
            return _json({**data, "message": msg})
        q = request.query_params
        data = await _with_career(lambda c: _fixtures(c, q))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    # ------------------------------------------------------------------ My team
    def _busy(d: int) -> None:
        ASKING[0] += d

    def _myteam(c, team: str, section: str, at_once: bool = False, formats: str = ""):
        mine = site.my_teams(c)
        order = myteam.teams_by_latest(c, mine)
        asked = ""
        if team and team not in order and team not in set(c.matches.home) | set(c.matches.away):
            # an old link (another career's team, or one you've since changed): your own team instead, and said so
            asked, team = team, ""
        picked = site.my_teams(c, unplayed=True)
        if not order and picked and len(c.matches) and (not team or team in picked):
            # your teams are picked but none has played here yet: never another team's page instead, and said why
            # (a career with no match at all keeps its own message: play a match with Autosave scorecards on)
            return dict(teams=picked, team=picked[0], mine=True, asked=asked, missing={},
                        waiting=myteam.waiting(c, picked))
        team = team or (order[0] if order else styleguide.pick_team(c, []) or "")
        if not team:
            return dict(teams=[], team="", mine=False, asked=asked, missing={"everything": styleguide.NO_MATCHES})
        # a competition the team hasn't played (a junk or old name in the address) is the normal page straight
        # away, kept as one page, not worked out again for every new name (myteam.page opens on the latest then)
        played = myteam.MT.sections_of(c, team)
        keep = lambda asked: "|".join(teampage.asked_of(asked, played))   # noqa: E731
        section, formats = keep(section), keep(formats)
        s = site.settings(c.name)
        notes, sched = site.notes(c), list(s.fixtures) if s else []
        # the whole page is kept with the career (and your notes and schedule as they are): a second look, or the
        # warm-up's answer, comes at once
        sig = json.dumps([sorted(notes.items()), sched, mine], sort_keys=True, default=str)
        key = ("myteam", team, section, sig) + ((formats,) if formats else ())
        if at_once:     # asked from the page: shown as soon as its first parts are ready (progress.py)
            data = progressive(c, key, lambda into, shown: myteam.page(c, team, section, mine, notes, sched, into, shown, formats),
                               myteam.PIECES, busy=_busy)
        else:
            data = kept(c, key, lambda: myteam.page(c, team, section, mine, notes, sched, formats=formats))
        # Data check, only when something needs you (your answer 17): a small line on My team
        from ccstats import datacheck as DCK
        if at_once and not cache_ready(c, ("dc-summary",)):
            # (worked out once the page is whole, never holding it up: the page asks again until it's in; before the
            # Inbox's news, which waits for it: 16 December)
            if not data.get("working"):
                progressive(c, ("dc-summary",), lambda into, shown: DCK.summary(c), [], busy=_busy, wait=0)
            return {**data, "mine": team in mine, "asked": asked, "datacheck": [],
                    "working": list(data.get("working") or []) + ["datacheck"]}
        try:
            sm = kept(c, ("dc-summary",), lambda: DCK.summary(c))
            nudge = sm["todo"] if sm["needs_you"] else []
        except Exception as e:  # noqa: BLE001 - the line is a pointer, never a reason for My team to break
            hidden.note(e, "My team: the line about Data check")
            nudge = []
        return {**data, "mine": team in mine, "asked": asked, "datacheck": nudge}

    async def myteam_(request: Request):
        q = request.query_params
        data = await _with_career(lambda c: _myteam(c, q.get("team", ""), q.get("section", ""), at_once=True, formats=q.get("formats", "")))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def scouting_(request: Request):
        """My team's Scouting tab: struggling players and who could come in, in every competition the team plays."""
        q = request.query_params

        def make(c):
            order = myteam.teams_by_latest(c, site.my_teams(c))
            team = q.get("team", "") or (order[0] if order else styleguide.pick_team(c, []) or "")
            if team not in set(c.matches.home) | set(c.matches.away):
                raise Absent(team)
            return kept(c, ("scouting", team), lambda: myteam.scouting(c, team))
        try:
            data = await _with_career(make)()
        except Absent:
            return _error("That team hasn't played in this career.", 404)
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def selection_(request: Request):
        """My team's Selection tab (stage 5): dropped after a good score, kept through a poor run, how often it changes."""
        q = request.query_params

        def make(c):
            order = myteam.teams_by_latest(c, site.my_teams(c))
            team = q.get("team", "") or (order[0] if order else styleguide.pick_team(c, []) or "")
            if team not in set(c.matches.home) | set(c.matches.away):
                raise Absent(team)
            return kept(c, ("selection", team), lambda: myteam.selection(c, team))
        try:
            data = await _with_career(make)()
        except Absent:
            return _error("That team hasn't played in this career.", 404)
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    # ------------------------------------------------------------------ remembered picks
    def _with_memory(c, q, kinds) -> dict:
        """The page's own choices, with the section, season, team or competition you last picked on any page as the
        default for each one it wasn't asked for (the page then keeps it only if it's one of its choices)."""
        out = dict(q)
        r = site.remembered(c)
        # a page asked for by its team (or two teams) never opens on a remembered competition or season that team didn't
        # play: India's matches with the IPL remembered would be an empty list (found by the browser tests, 9 December)
        teams = [out[x] for x in ("team", "a", "b", "opp") if out.get(x)]
        m = c.matches
        for k in kinds:
            if not out.get(k) and r.get(k):
                if teams and k == "section":     # (the ones they all played, of those remembered)
                    played = [set(m.section[(m.home == t) | (m.away == t)]) for t in teams]
                    left = [s for s in r[k].split("|") if all(s in p for p in played)]
                    if left:
                        out[k] = "|".join(left)
                    continue
                if teams and k in m.columns and k != "team":
                    if not all((((m.home == t) | (m.away == t)) & (m[k].astype(str) == str(r[k]))).any() for t in teams):
                        continue
                out[k] = r[k]
        return out

    async def remember_(request: Request):
        try:
            body = await _body(request)
        except ValueError as e:
            return _unread(e)
        kind, value = str(body.get("kind", "")), str(body.get("value", ""))
        if kind not in site.REMEMBERED or not value or len(value) > (2000 if kind == "section" else 200):
            return _error("Send the kind (section, season, team or event) and the value picked.", 400)
        try:
            await anyio.to_thread.run_sync(site.remember, kind, value)
        except Absent:
            return _error("No career is open yet.", 404)
        return _json({"ok": True})

    # ------------------------------------------------------------------ Teams
    def _team(c, q) -> dict:
        """The Teams page: every competition, season and team to pick from, and the picked team's record and one tab.
        With nothing picked: your team in its most played competition."""
        ch = teampage.choices(c)
        if not ch:
            return dict(choices=[], page=None)
        every = {t for s in ch for t in s["teams"]}
        order = [t for t in myteam.teams_by_latest(c, site.my_teams(c)) if t in every]
        r = site.remembered(c)
        team = q.get("team", "") or (r["team"] if r.get("team") in every else "") or (order[0] if order else ch[0]["teams"][0])
        if team not in every:
            raise Absent(team)
        m = c.matches
        played = m[(m.home == team) | (m.away == team)].section.value_counts()
        order = [s["section"] for s in ch]   # the agreed order
        # the competitions ticked (several are counted together); ticks carried over from another page keep the ones
        # this team played
        remembered = [x for x in r.get("section", "").split("|") if x in played.index]
        asked = set(teampage.secs_of(q.get("section", ""))) or set(remembered)
        secs = [s for s in order if s in asked]
        if len(secs) > 1:
            secs = [s for s in secs if s in played.index]
        if not secs:
            secs = [played.index[0] if len(played) else next(s["section"] for s in ch if team in s["teams"])]
        section = "|".join(secs)
        seasons = teampage.seasons_of(c, section)
        season = q.get("season", "") or r.get("season", "")
        season = season if season in seasons else "All seasons"
        venue = {"home": "home", "away": "away"}.get(q.get("venue", "").lower(), "all")
        return dict(choices=ch, played=[s for s in order if s in played.index],
                    page=teampage.page(c, section, season, team, venue, q.get("tab", ""), q.get("race", "")))

    async def team_(request: Request):
        q = request.query_params
        try:
            data = await _with_career(lambda c: _team(c, q))()
        except Absent:
            return _error("That team hasn't played in this career.", 404)
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def teamvteam_(request: Request):
        """Team vs team: two teams' records side by side, against each other or each against anyone."""
        q = request.query_params

        def make(c):
            if c.matches.empty:
                return dict(choices=[], page=None)
            ch = teampage.choices(c)
            mine = myteam.teams_by_latest(c, site.my_teams(c))
            qq = _with_memory(c, q, ("section", "season"))
            a = q.get("a", "")
            section = qq.get("section", "")
            if not set(teampage.secs_of(section)) & {x["section"] for x in ch}:   # none of the ticked ones is here
                team = a or (mine[0] if mine else "")
                played = c.matches[(c.matches.home == team) | (c.matches.away == team)].section.value_counts()
                section = played.index[0] if len(played) else ch[0]["section"]
            return dict(choices=ch, page=tvtpage.page(c, section, qq.get("season", ""), a, q.get("b", ""), q.get("which", ""),
                                                      q.get("ground", ""), mine))
        data = await _with_career(make)()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def preview_(request: Request):
        """Opponent preview: your team and the team you're about to play (it opens on your next match)."""
        q = dict(request.query_params)

        def make(c):
            s = site.settings(c.name)
            sched = list(s.fixtures) if s else []
            order = myteam.teams_by_latest(c, site.my_teams(c))
            return previewpage.page(c, q, site.my_teams(c, unplayed=True), order, sched, site.remembered(c),
                                    hosts=dict(s.hosts or {}) if s else {})
        data = await _with_career(make)()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    # ------------------------------------------------------------------ problems the site noticed
    async def problems_(request: Request):
        """GET: everything noticed (newest first: parts of pages, server answers, pages that broke in the browser,
        scorecards that couldn't be read) and a report to copy. POST {"clear": true | [ids]}: clear them (once fixed). POST {"report": {where, what, detail}}: a page that
        crashed in the browser."""
        if request.method == "POST":
            try:
                body = await _body(request)
            except ValueError as e:
                return _unread(e)
            if "clear" in body:
                ids = body["clear"]
                if ids is not True and not (isinstance(ids, list) and all(isinstance(i, str) for i in ids)):
                    return _error("Send clear: true, or a list of ids.", 400)
                problems.clear(None if ids is True else ids)
            elif isinstance(body.get("report"), dict):
                r = body["report"]
                if not isinstance(r.get("what"), str) or not r["what"].strip():
                    return _error("Say what went wrong.", 400)
                problems.add("page", str(r.get("where", "")), r["what"], str(r.get("detail", "")), site.current() or "")
            else:
                return _error("Send clear or report.", 400)
        items = await anyio.to_thread.run_sync(problems.items)
        return _json(dict(problems=items, count=len(items), report=problems_report(items), numbers=NUMBERS["check"].progress() if NUMBERS["check"] is not None else None))

    async def crashed(request: Request, exc: Exception):
        """A request the server couldn't answer: noted, and a plain answer instead of a broken one."""
        try:
            problems.note_crash(str(request.url.path) + (f"?{request.url.query}" if request.url.query else ""), exc,
                                site.current() or "")
        except Exception:  # noqa: BLE001
            pass
        return _error("Something went wrong working this out. It's noted in Settings → Problems.", 500)

    async def planner_(request: Request):
        """Team planner: qualification, batting order, bowling plan, knocking on the door, partnerships."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: plannerpage.page(
            c, _with_memory(c, q, ("season",) if site.my_teams(c) else ("section", "season")),
            myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def lab_find_(request: Request):
        """The XI lab's search (round 9): players by a part of their name, with what to expect of them in a competition."""
        q = request.query_params

        def make(c):
            sec = q.get("section", "")
            if sec not in set(c.matches.section):
                raise Absent(sec)
            return dict(players=xilab.find(c, sec, q.get("team", ""), q.get("text", "")))
        try:
            data = await _with_career(make)()
        except Absent:
            return _error("That competition isn't in this career.", 404)
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def xray_(request: Request):
        """The Team X-ray for the formats and seasons ticked on its tile (round 9)."""
        q = request.query_params

        def make(c):
            here = set(c.matches.section)
            secs, team = [s for s in teampage.secs_of(q.get("section", "")) if s in here], q.get("team", "")
            if not secs:
                raise Absent(q.get("section", ""))
            return round9.xray(c, team, secs, [s for s in q.get("seasons", "").split("|") if s])
        try:
            data = await _with_career(make)()
        except Absent:
            return _error("That competition isn't in this career.", 404)
        return _json(styleguide.clean(data)) if data is not None else _error("No career is open yet.", 404)

    async def hosts_(request: Request):
        """A tournament's hosts (ccstats/hosts.py): {competition, year, hosts: [up to 3 countries]}, saved with the
        career; every page then counts the hosts' games as home for them."""
        try:
            body = await _body(request)
        except ValueError as e:
            return _unread(e)

        def go():
            if site.career() is None:
                return None
            return site.update_settings(lambda st: comppage.set_hosts(st, body))
        try:
            msg = await anyio.to_thread.run_sync(go)
        except BadAsk as e:
            return _error(str(e), 400)
        if msg is None:
            return _error("No career is open yet.", 404)
        return _json({"message": msg})

    async def competition_(request: Request):
        """Competitions: one competition as it's run in one season: league, title race, knockouts, series, WTC."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: comppage.page(c, _with_memory(c, q, ("event", "season")),
                                                          myteam.teams_by_latest(c, site.my_teams(c)), site.schedule(c)))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def season_(request: Request):
        """Season: the calendar (results and your fixtures to come), the series tracker, how far each competition has got."""
        q = dict(request.query_params)

        def make(c):
            s = site.settings(c.name)
            return seasonpage.page(c, q, myteam.teams_by_latest(c, site.my_teams(c)), list(s.fixtures) if s else [])
        data = await _with_career(make)()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def review_(request: Request):
        """Season review: one competition's season (or an international year) in one place, with the MVPs."""
        q = dict(request.query_params)
        def make(c):
            r = site.remembered(c)
            qq = dict(q)
            if not qq.get("pick") and r.get("section") and r.get("season"):
                qq["pick"] = f"{r['section']}|{r['season']}"
            return reviewpage.review(c, qq, myteam.teams_by_latest(c, site.my_teams(c)))
        data = await _with_career(make)()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def honours_(request: Request):
        """Honours: every competition's winners season by season, and each team's trophy cabinet."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: reviewpage.honours(c, q, site.my_teams(c)))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def seriesmarks_(request: Request):
        """Series marks: every series played, every player's mark out of 10 (the owner's request of 15 December)."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: seriesmarkspage.page(c, q, myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def rivalries_(request: Request):
        """Rivalries: every pair of teams that have met in a competition, and one of them close up."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: rivalriespage.page(
            c, _with_memory(c, q, ("section",)), myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    # ------------------------------------------------------------------ Leaders and records
    async def statbystat_(request: Request):
        """Stat by stat: every qualifying player ranked on one stat, where everyone sits, and the full figures."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: leaderspage.stat_by_stat(
            c, _with_memory(c, q, ("section",)), myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def records_(request: Request):
        """Records: the record books, the best stand for each wicket, the best games ever, streaks, the record timeline."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: leaderspage.records_page(
            c, _with_memory(c, q, ("section",)), myteam.teams_by_latest(c, site.my_teams(c)), site.schedule(c)))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def rankings_(request: Request):
        """Rankings: players on the marks out of 10, the rankings history, team ratings, teams by runs and wickets."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: leaderspage.rankings_page(
            c, _with_memory(c, q, ("section",)), myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def hall_(request: Request):
        """Hall of fame: inductions, Player of the Match, batting duos, all-round matches and the firsts timeline."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: leaderspage.hall_page(
            c, _with_memory(c, q, ("section",)), myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def insights_(request: Request):
        """Insights: is this total enough, the score to aim for, the chase calculator, home advantage, season by season,
        breakout players and innings by innings."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: insightspage.insights_page(
            c, _with_memory(c, q, ("section",)), myteam.teams_by_latest(c, site.my_teams(c)), site.schedule(c)))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def analytics_(request: Request):
        """Analytics: runs above expected, fair averages, what wins games, luck, match-winners, style maps, boom or bust,
        whether form is real, and bat or bowl first."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: analyticspage.analytics_page(
            c, _with_memory(c, q, ("section", "season")), myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def stories_(request: Request):
        """Player stories: every format together, one, or any ticked, and one season or all of them."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: storiespage.stories_page(
            c, _with_memory(c, q, ("section", "season")), myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def compare_(request: Request):
        """Compare players: up to four side by side, every stat as a chart, career curves and who plays like whom."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: comparepage.compare_page(
            c, _with_memory(c, q, ("section", "season")), myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def team_leaders_(request: Request):
        """Team leaders: each team's top two by share of its runs and of its wickets."""
        q = dict(request.query_params)
        data = await _with_career(lambda c: leaderteams.page(
            c, _with_memory(c, q, ("section", "season")), myteam.teams_by_latest(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    # ------------------------------------------------------------------ Players
    async def players_(request: Request):
        data = await _with_career(lambda c: kept(c, ("players-landing", tuple(site.my_teams(c))),
                                                 lambda: playerpage.landing(c, site.my_teams(c))))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def names_(request: Request):
        """Every player who has batted or bowled, so the website can open the player menu from a name in a sentence or a
        chart."""
        data = await _with_career(lambda c: kept(c, ("names",), lambda: playerpage.names(c)))()
        return _json(dict(names=data)) if data is not None else _error("No career is open yet.", 404)

    async def player_(request: Request):
        q = request.query_params
        name = q.get("name", "")

        def picks(c):
            # tidied first (a junk name in the address is the normal page straight away, kept once)
            qq = _with_memory(c, q, ("section", "season"))
            return playerpage.picks(c, name, qq.get("section", ""), qq.get("season", ""))
        try:
            # shown as soon as its first parts are ready, the rest filling in (progress.py)
            data = await _with_career(lambda c: progressive(
                c, ("player", name) + picks(c), lambda into, shown: playerpage.page(c, name, *picks(c), into, shown),
                playerpage.pending, busy=_busy))()
        except Absent:
            # (an old link, or another career's player: said on the page as a normal answer, like a team not in this
            # career, never a failed request; found 12 December)
            return _json({"absent": f"{name or 'That player'} hasn't batted or bowled in this career (an old link, "
                                    "or a player from another career)."})
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def player_filtered_(request: Request):
        """Their record with the filters ticked on the player page: any series and opponents (your request, 1 December)."""
        q = request.query_params
        name = q.get("name", "")
        many = lambda k: [x for x in q.get(k, "").split("|") if x]  # noqa: E731
        try:
            data = await _with_career(lambda c: kept(c, ("player_filtered", name, q.get("section", ""), q.get("season", ""),
                                                         tuple(many("series")), tuple(many("opps"))),
                                                     lambda: playerpage.filtered(c, name, q.get("section", ""), q.get("season", ""),
                                                                                 many("series"), many("opps"))))()
        except Absent:
            return _error(f"{name or 'That player'} hasn't batted or bowled in this career.", 404)
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    async def player_part_(request: Request):
        """One tile of the player page for the formats ticked on it (Country by country, Big-match, Bounce-back)."""
        q = request.query_params
        name, which = q.get("name", ""), q.get("part", "")
        sections = [s for s in q.get("sections", "").split("|") if s]
        try:
            data = await _with_career(lambda c: playerpage.part(c, name, which, sections))()
        except Absent:
            return _error(f"{name or 'That player'} hasn't batted or bowled in this career.", 404)
        except BadAsk as e:
            return _error(str(e), 400)
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    # ------------------------------------------------------------------ Inbox
    def _inbox(c, at_once: bool = False) -> dict:
        """Your teams' messages, newest first, without the ones you removed, each marked read or not. Asked from the
        browser (`at_once`), a team's messages not worked out yet are worked out beside the page you're on, never
        holding it up: the answer says "working" and the browser asks again (progress.py)."""
        teams = myteam.teams_by_latest(c, site.my_teams(c)) or [t for t in [styleguide.pick_team(c, [])] if t]
        state = site.inbox_state(c)
        msgs, working = [], False
        s_ = site.settings(c.name)
        sched = list(s_.fixtures) if s_ else []

        def alert(t):     # selection alerts before your next series (15 December)
            def make():
                try:
                    return matchplanpage.selection_messages(c, sched, t)
                except Exception as e:  # noqa: BLE001 - an alert that can't be worked out never stops the inbox
                    hidden.note(e, f"the inbox: who to bring in ({t})")
                    return []
            return kept(c, ("selection_alert", t, repr(sched)), make)
        for t in teams:
            if at_once and not (cache_ready(c, ("inbox", t)) and cache_ready(c, ("selection_alert", t, repr(sched)))):
                # (worked out behind the page you're on: 16 December)
                progressive(c, ("inbox-all", t, repr(sched)), lambda into, shown, t=t: (alert(t), kept(c, ("inbox", t), lambda: DP.inbox(c, t, fit_for=aim_fits(c))))[1],
                            [], busy=_busy, wait=0, behind=True)
                working = True
                continue
            msgs += kept(c, ("inbox", t), lambda: DP.inbox(c, t, fit_for=aim_fits(c))) + alert(t)
        msgs = [dict(m, read=m["id"] in state["read"]) for m in msgs if m["id"] not in state["removed"]]
        msgs.sort(key=lambda m: m["date"], reverse=True)   # stable: within a day, each team's own order
        # the tidy-up (round 8, idea 15): this season's news (the career's last 12 months) first, the rest folded under
        # Earlier; a team you haven't played for in over a season has all its news there; only this season's count
        msgs, since = ALERTS.this_season(c, msgs)
        out = dict(teams=teams, messages=styleguide.clean(msgs), since=since,
                   unread=sum(not m["read"] and not m["earlier"] for m in msgs))
        if working:     # (no count until every team's news is in)
            out.update(unread=0, working=["messages"])
        return out

    async def inbox_(request: Request):
        if request.method == "POST":
            try:
                body = await _body(request)
            except ValueError as e:
                return _unread(e)
            read, remove = body.get("read", []), body.get("remove", [])
            if not isinstance(read, list) or not isinstance(remove, list) or len(read) + len(remove) > 2000:
                return _error("Send the message ids to mark read or remove, as lists.", 400)
            try:
                await anyio.to_thread.run_sync(lambda: site.set_inbox([str(x) for x in read], [str(x) for x in remove]))
            except Absent:
                return _error("No career is open yet.", 404)
        data = await _with_career(lambda c: _inbox(c, at_once=True))()
        return _json(data) if data is not None else _error("No career is open yet.", 404)

    # ------------------------------------------------------------------ search (Ctrl K)
    def _search():
        c = site.career()
        return None if c is None else SR.items(c)

    async def search(request: Request):
        items = await anyio.to_thread.run_sync(_search)
        if items is None:
            return _error("No career is open yet.", 404)
        return _json({"items": items})

    # ------------------------------------------------------------------ live news of new matches
    async def events(request: Request):
        try:
            after = int(request.headers.get("last-event-id") or request.query_params.get("after") or "")
        except ValueError:
            after = None
        q = hub.subscribe(after)

        async def stream():
            try:
                yield "retry: 3000\n\n"
                yield f"data: {json.dumps(dict(type='hello', run=hub.run, news=hub.news))}\n\n"
                while True:
                    try:
                        i, e = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"id: {i}\ndata: {json.dumps(e)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": still here\n\n"   # keeps the connection open
            finally:
                hub.unsubscribe(q)

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    # ------------------------------------------------------------------ the program (stage 5): version, updates, tour
    TOUR_STEPS = [
        ("my-team", "My team", "Your home page: the last match, what's next, your season, your stars and the news."),
        ("inbox", "Inbox", "Messages about your career: new records, milestones, alerts and anything to check."),
        ("players", "Players", "Every player: their full record, form, ratings, their story and how they compare."),
        ("matches", "Matches", "Every match: scorecards, match reports, partnerships and how the wickets fell."),
        ("teams", "Teams", "Every team: their record, how they win, opponents, eras, then and now, and previews."),
        ("seasons", "Seasons", "Points tables, title races, brackets, series, the World Test Championship and reviews."),
        ("fixtures", "Fixtures", "Your schedule, series chances, the calendar, milestones to come and your goals."),
        ("leaders", "Leaders", "Stat by stat, records, the hall of fame and the rankings."),
        ("insights", "Insights", "Is this total enough, the score to aim for, breakouts, career arcs and more."),
        ("settings", "Settings", "Your careers and teams, backups, logos, colours, Data check and What's new."),
        ("search", "Search", "Find any player, team, match or page from anywhere: press Ctrl K."),
    ]

    async def program_(request: Request):
        prefs = site.store.preferences()
        if request.method == "GET":
            if program is None:
                return _json({"program": False, "tour": None, "size": site_size(prefs), "notes": notes_on(prefs)})
            hist = list(program.info.get("history") or [])
            offer = program.offer
            return _json({"program": True, "version": program.version, "date": program.info.get("date", ""),
                          "update": dict(version=offer["version"], date=offer.get("date", ""), notes=offer.get("notes", []))
                          if offer else None,
                          "state": program.state, "whats_new": hist,
                          "updated": bool(hist) and prefs.get("whats_new_seen") != program.version,
                          "tour": [dict(key=k, title=t, text=x) for k, t, x in TOUR_STEPS]
                          if not prefs.get("tour_done") else None, "size": site_size(prefs), "notes": notes_on(prefs)})
        try:
            b = await _body(request)
        except ValueError as e:
            return _unread(e)
        action = str(b.get("action", ""))
        if action == "focus":      # the program opened again while it runs: the open window comes forward
            hub.publish({"type": "focus"})
            n = len(hub._queues)
            # (its own window was asked for a moment ago and hasn't shown yet: no second window is opened)
            asked = float(getattr(program, "window_asked", 0) or 0) if program else 0.0
            return _json({"windows": n, "opening": bool(n == 0 and asked and time.time() - asked < 60)})
        if action == "page":       # the page you're on: the program opens on it next time
            page = str(b.get("page", ""))
            if not page.startswith("/") or page.startswith("/api") or len(page) > 400:
                return _error("Send a page of the site.", 400)
            site.store.save_preference("last_page", page)
            return _json({"ok": True})
        if action == "seen":
            site.store.save_preference("whats_new_seen", program.version if program else "")
        elif action == "size":     # how big everything is (Settings → Colours; your pick of 3 December: 90% to start)
            try:
                v = int(b.get("size", 0))
            except (TypeError, ValueError):
                v = 0
            if v not in SITE_SIZES:
                return _error(f"Pick one of {', '.join(f'{x}%' for x in SITE_SIZES)}.", 400)
            site.store.save_preference("site_size", v)
            return _json({"size": v})
        elif action == "notes":    # the ⓘ notes on every box (Settings → Colours; your answer of 3 December: on to start)
            v = b.get("on")
            if not isinstance(v, bool):
                return _error("Say on (true) or off (false).", 400)
            site.store.save_preference("notes_on", v)
            return _json({"notes": v})
        elif action == "tour_done":
            site.store.save_preference("tour_done", True)
        elif action == "tour_again":
            site.store.save_preference("tour_done", False)
        elif action == "update":
            if program is None or not program.offer:
                return _error("There's no update to install.", 400)
            reopen = str(b.get("page", "/"))
            reopen = reopen if reopen.startswith("/") else "/"
            threading.Thread(target=program.apply_update, args=(site.store, reopen), daemon=True).start()
            return _json({"started": True, "message": "Backing up your careers, then updating…"})
        else:
            return _error(f"Unknown action {action!r}.", 400)
        return _json({"ok": True})

    # ------------------------------------------------------------------ getting every page ready (the speed work)
    WARM = {"done": 0, "total": 0, "busy": False, "background": False, "gen": 0, "career": "", "want": ""}
    HELP_FROM = 12      # steps from which starting the helpers is worth it (each reads the whole career first)
    YOURS_MOST = 30.0   # seconds the rest of getting ready waits at most for the page you have open
    # how long each kind of step took in the last round (19 December, the owner: "That's too slow, how can we make it
    # faster": where the time goes, so the slowest are worked on, not guessed); asked with /api/warmup?detail=1
    WARM_TIMES: dict = {"kinds": {}, "steps": [], "failed": [], "started": 0.0, "main": None, "helpers": None, "gen": 0}
    WARM_LOCK = threading.Lock()
    HELPERS: list = [None]   # the helper processes at work right now, if any (stopped at once when the site closes)
    CHECK = dict(due=False, pool=None, busy=False, ran=0)   # the check after new matches (quickcheck.py)

    MADE: dict = {}          # {the address of a page just got ready: (the competitions it opened on, the names of the answers it asked for)}, until whoever keeps it takes it

    def _ask(path: str) -> list | None:
        """A page answered here in the server, exactly as the browser asks for it (its answer is then kept). Returns the competitions it opened on, when it says them."""
        p, _, qs = path.partition("?")
        scope = {"type": "http", "method": "GET", "path": p, "raw_path": p.encode(), "query_string": qs.encode(),
                 "headers": [(b"host", b"127.0.0.1")], "scheme": "http", "server": ("127.0.0.1", 80),
                 "client": ("127.0.0.1", 0), "root_path": "", "http_version": "1.1", "warm": True}

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        body: list = []

        async def send(message):
            if message["type"] == "http.response.body":
                body.append(message.get("body", b""))
        asyncio.run(app(scope, receive, send))
        try:
            return json.loads(b"".join(body)).get("ticked")
        except (ValueError, AttributeError):       # (an answer that isn't one of ours, or no answer)
            return None

    PLAYERS = readyplan.PLAYERS

    def _stages(c) -> list[list[tuple]]:
        """Every page to get ready, in order (server/readyplan.py): your team first, your players, then every page there is."""
        from ccstats.fixtures import upcoming
        mine = myteam.teams_by_latest(c, site.my_teams(c))
        try:
            up = upcoming(c, site.schedule(c), tuple(mine))
            coming = list(zip(up.team, up.format, up.opponent)) if len(up) else []
        except Exception as e:  # noqa: BLE001 - a schedule that can't be read: the opponents met last are the ones got ready
            hidden.note(e, "getting ready: the opponents to come")
            coming = []
        return readyplan.stages(c, mine, site.remembered(c), coming)

    def _plan(c) -> list[tuple]:
        return [s for x in _stages(c) for s in x]

    def _own(c) -> list[str]:
        """What the pages rest on besides the matches, as two fingerprints: your teams, your schedule, the hosts you picked, your goals and the season, team and
        competition you last picked on any page; and those with the formats you last picked."""
        s, r = site.settings(c.name), site.remembered(c)
        own = [site.my_teams(c, unplayed=True), s and s.fixtures, s and s.hosts, s and s.goals, [r.get(k) for k in ("season", "team", "event")]]
        return [hashlib.sha1(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:16] for x in (own, [own, r.get("section")])]

    def _rests(c):
        """The name each step that's done is kept under, with what it rests on as things stand now: done again when that changes."""
        own, picked = _own(c)
        return lambda step: ("got ready", *step, picked if step[0] in readyplan.PAGES and "section=" not in step[1] else own)     # (one without: it opens on the formats picked last)

    def _news(c, added: tuple) -> dict:
        """The records and the alerts of these new matches (4 seconds after a few of them): worked out by a helper beside My team, which comes first (24 December)."""
        return kept(c, ("news", site.news_of(c, added)), lambda: site.news(c, list(added)))

    def _tell(c, added: tuple) -> None:
        """The news is in: said once, and kept in the log the daily summary reads."""
        news = _news(c, added)
        if not site.told(c.name, added, news, once=True):
            return
        if LOOP[0] is not None and (news["records"] or news["alerts"]):
            LOOP[0].call_soon_threadsafe(hub.publish, dict(type="news", career=c.name, records=news["records"], alerts=news["alerts"][:8]))

    def _step(c, kind, x) -> list | None:
        """One step of getting ready. Returns the steps found on the way, if any (everyone who could come into your team)."""
        if kind == "myteam":
            _myteam(c, *(x if isinstance(x, tuple) else (x, "")))       # (or with one of its formats picked)
        elif kind in readyplan.PAGES:
            names: set = set()
            token = ASKED.set(names)
            try:
                MADE[x] = (_ask(x), names)
            finally:
                ASKED.reset(token)
        elif kind == "inbox":
            _inbox(c)
        elif kind in PLAYERS:
            kept(c, ("player",) + x, lambda: playerpage.page(c, *x))
        elif kind == "ratings":
            matchpage.ratings(c, x)
        elif kind == "scouting":
            kept(c, ("scouting", x), lambda: myteam.scouting(c, x))
        elif kind == "news":
            _news(c, x)
        elif kind == "candidates":
            # everyone who could come into your team: Scouting's picks, and Squad depth's players waiting, in every
            # competition the team plays (each one's page a step of its own, the page you open going first meanwhile)
            sc = kept(c, ("scouting", x), lambda: myteam.scouting(c, x))
            names = [p["player"] for sec in sc.get("sections", []) for a in sec.get("advice", []) for p in a.get("picks", [])]
            for sec in myteam.MT.sections_of(c, x):
                try:
                    d = kept(c, ("depth", x, sec), lambda: DP.squad_depth(c, x, sec))
                    names += [w["player"] for r in d.get("roles", []) for w in r.get("waiting", [])]
                except Exception as e:  # noqa: BLE001 - a competition that can't be worked out never stops the rest
                    hidden.note(e, "getting ready: a competition")
            r = site.remembered(c)
            return [("mine", (p, *playerpage.picks(c, p, r.get("section", ""), r.get("season", "")))) for p in dict.fromkeys(names) if p in playerpage._where(c)]
        return None

    TAKING: list = [0.0]     # since when the watched folder is being read (0: it isn't)

    def _hold() -> None:
        """Waits while new matches are being taken in. (24 December: a program does one thing at a time; with My team, the steps being laid out and the new matches all at it
        together, eight cards took sixteen seconds to be in, and four on their own.)"""
        while (since := TAKING[0]) and time.monotonic() - since < HOLD_MOST:
            time.sleep(0.02)
    HOLD[0] = _hold
    ROUND: list = [None]     # the round going on: a function that lays its steps out again (another format picked, your teams changed), or None
    OF: list = [None]        # the career the last round was for
    AHEAD: list = [False]    # whether the cards of the career have been read ahead for the next new match

    def warm(quiet: bool = False, new: bool = False):
        """Get every page ready before anyone asks (your picks, 14 November): your team and players first, then every
        page, then everyone else (server/readyplan.py). The site is usable meanwhile: whenever you open a page, this waits until it's
        answered. Everything worked out is kept on disk as it goes (cache.py), so it happens once; a new match starts
        it again, and only what the new match changed is worked out (the rest is read back, or carried over as it is).
        The site says ready once your pages, every page and every competition and season are (your pick of 19 December,
        "Ready at 5 min"): everyone else's player pages are then made quietly in the background (WARM["background"]).

        Shared out over the processor's cores (24 December: every page, not only the players'): the helpers (warmers.py)
        take the steps one after the other from the front, a few at a time; the server does your team's page, then joins
        in with the pages of the site you'd open next. When you pick another format, or change your teams or your schedule, the steps are laid out
        again with what opens now first (`quiet`: a round begun only for that, once the site was ready, never shows the bar)."""
        with WARM_LOCK:             # (two begun in the same moment are never the same round)
            WARM["gen"] += 1
            gen = WARM["gen"]

        def wanted() -> bool:
            _hold()
            return WARM["gen"] == gen
        token = KEEP.GOING.set(wanted)        # (another round begun meanwhile, for new matches: this one ends at its next sum, whatever it's on)
        try:
            c = _round(gen, quiet, new)
        except KEEP.Over:
            return
        finally:
            KEEP.GOING.reset(token)
        if c is not None and CHECK["due"] and quickcheck.due():
            CHECK["due"] = False
            CHECK["busy"] = True
            _quick_check(c)

    def _round(gen: int, quiet: bool, new: bool):
        """One round of it (`warm`). The career it was for once everything is ready, None when it ended before that."""
        c = OF[0] = site.career()
        WARM["want"] = _own(c) if c is not None else ""        # (said before anything else, so the watch loop doesn't begin another round while this one is being laid out)
        # (the last round's helpers go at once: what they're on is about the matches as they were, and there's room for as many new ones only when they've gone. 24 December:
        # a batch comes in ten to twenty bursts, and it was the last round's own end, half a second later, that stopped this one's helpers: everything was then done on one core)
        stop_helpers()
        if new:
            _stop(CHECK["pool"])        # (the check after the matches before: these are checked with them)
        if c is None:
            WARM.update(done=0, total=0, busy=False, background=False, career="", want="")
            return None
        n_help = warmers.helpers(len(c.matches))
        counts = readyplan.counts
        WARM_TIMES.update(kinds={}, steps=[], failed=[], started=time.time(), main=None, helpers=None, mine=None, comp=None,
                          ready=None, gen=gen)
        cv = threading.Condition()
        todo = readyplan.Queue()                          # the steps nobody has begun
        out: dict = {}                                    # the steps being worked out: {step: the name it's kept under once done}
        done: dict = {}                                   # the steps done in this round: {step: the name it's kept under}
        seen: set = set()                                 # every step there is so far
        left: Counter = Counter()                         # of each kind that counts, how many aren't done
        # steps the helpers couldn't do; whether any helper is there, or they've come and gone; `_rests` as things stand; how many count; whether the steps are still being laid out
        state = dict(missed=[], helped=False, gone=False, rests=None, whole=0, laying=True)

        def going() -> bool:
            return WARM["gen"] == gen and site.career() is c

        def first_off() -> None:
            """After new matches: what they change whatever they are (`readyplan.always`) is the helpers' at once, before all the rest is laid out."""
            fresh = site.untold(c)
            steps = [*([("news", tuple(fresh))] if fresh else []), *readyplan.always(c, myteam.teams_by_latest(c, site.my_teams(c)))]
            rests = _rests(c)
            with cv:
                state["rests"], state["helped"] = rests, True
                seen.update(steps)
                todo.fill([steps])
                cv.notify_all()
            with WARM_LOCK:
                if WARM["gen"] == gen:
                    WARM.update(busy=True, background=False, done=0, total=0, career=c.name)        # (how many there are is said once that's known)
            laid_out.set()

        def yours_first() -> None:
            """The page you have open is asked for again the moment new matches are in, and it's worked out on its own: the rest is laid out once it's there. (24 December: with all
            the steps being laid out beside it, My team took 28 seconds after a match; on its own it's a third of that. The helpers have enough to do meanwhile.)"""
            if not hub._queues:           # (no window is open)
                return
            began, still, seen_one = time.monotonic(), time.monotonic(), False
            while (now := time.monotonic()) - began < YOURS_MOST and going():
                if ASKING[0] > progress.behind_now():
                    still, seen_one = now, True
                elif now - still > (0.3 if seen_one else 1.5):        # (a page asks for a few things, one just after the other)
                    return
                time.sleep(0.03)

        def lay_out(first: bool = False) -> list:
            """Every step that isn't ready, in order: at the start, and again when what the pages rest on has changed. A page kept from an earlier start, or
            carried over from before the new matches, is ready: never worked out again (found 12 December: after closing and opening again, the helpers worked
            out every player's page afresh). `first`: your team's own page is the server's, taken in the same moment (the helpers are at the steps already)."""
            want, rests = _own(c), _rests(c)
            if going():
                WARM["want"] = want
            laid = _stages(c)
            if fresh := site.untold(c):         # (the news of the matches that have just come in: the first thing a helper does; the server, when there's none, once My team is there)
                page = [laid[0].pop(0)] if laid and laid[0][0][0] == "myteam" else []
                laid.insert(0, [*page, ("news", tuple(fresh))])
            steps = {s for x in laid for s in x}
            ready = {s for s in steps if s[0] != "candidates" and _is_ready(c, s, rests)}       # (who could come in is asked again: their pages are steps too)
            with cv:
                state["rests"] = rests
                # (done this very moment, or for what the pages rested on before: only the latter is done again)
                ready |= {s for s, name in done.items() if s[0] in PLAYERS or name == rests(s)}
                more = [s for s in seen if s[0] == "mine" and s not in ready and s not in done and s not in steps]     # (found on the way: who could come into your team)
                todo.fill([more, *([s for s in x if s not in ready and s not in out] for x in laid)])
                for s in todo:          # (it counts again. 24 December: with another format picked meanwhile, "ready" wasn't said until everyone's page was)
                    done.pop(s, None)
                seen.update(steps)
                left.clear()
                left.update(s[0] for s in [*todo, *out] if counts(s))
                state["whole"], state["laying"] = sum(map(counts, steps)) + len(more), False
                _bar(begun=first)
                got = take(0, lambda s: s[0] == "myteam") if first else []
                cv.notify_all()
            return got

        def _bar(begun: bool = False) -> None:
            """How far it is. `begun`: the round's first word of it, that there's something to do said in the same breath as how much. (25 December: for a moment it was "0 of 800, nothing
            to do", and a page that asked just then took it for ready, and didn't ask again for half a minute.)"""
            with WARM_LOCK:
                if WARM["gen"] == gen:
                    WARM.update(total=state["whole"], done=max(0, state["whole"] - sum(left.values())))
                    if begun:
                        WARM.update(busy=not quiet and sum(left.values()) > 0, background=quiet and bool(todo), career=c.name)

        def finish(step, took: float, name=None, made=None) -> None:
            """A step is done. (Until it's written down as done it stays among those being worked out, whatever happens here: laid out again in that very moment, it was neither, and the
            news of the matches could have been told twice.)"""
            try:
                _timed(gen, step[0], step[1], took)
                if step[0] == "news" and going():
                    with contextlib.suppress(Exception):        # (a full disk: told after the next match)
                        _tell(c, step[1])
                if name is not None:
                    cache_put(c, name, True)
                    made = made or MADE.pop(step[1], None) if step[0] in readyplan.PAGES else None
                    if made:           # (what it rests on beside what it's made of: carried over a new match while that's the same)
                        page_made(c, step[1], pagerests.of(c, step[1], made[0], name[-1]), made[1], made[0])
                with cv:
                    if step in done:
                        return
                    done[step] = name
                    if not counts(step) or state["laying"]:        # (not laid out yet: whatever's done by then isn't counted at all)
                        return
                    left[step[0]] -= 1
                    over = sum(left.values()) <= 0
                    more = any(s != step for s in out) or any(not counts(s) for s in todo)
                    for name_, kinds in (("mine", ("squad", "mine")), ("home", ("home",)), ("comp", ("player_in",))):    # (when your players, and every competition and season, were in)
                        if step[0] in kinds and not any(left[k] > 0 for k in kinds) and WARM_TIMES["gen"] == gen:
                            WARM_TIMES[name_] = round(time.time() - WARM_TIMES["started"], 1)
                    _bar()
            finally:
                with cv:
                    out.pop(step, None)
                    cv.notify_all()
            if over:
                _ready(c, gen, background=more)

        def add(more: list) -> None:
            """Steps found on the way (everyone who could come into your team): next, and counted."""
            pages = {s[1] for s in seen if s[0] in PLAYERS and s[0] != "player"}
            new = [s for s in dict.fromkeys(more) if s not in seen and s[1] not in pages and not _is_ready(c, s, None)]
            if not new:
                return
            with cv:
                seen.update(new)
                left.update(k for k, _ in new)
                state["whole"] += len(new)
                todo.first(new)              # (one of them may stand further back as everyone else's: once is enough)
                _bar()
                cv.notify_all()

        def take(who: int, *rules) -> list:
            """The next steps for a worker (0: the server itself, which has its own order while there are helpers: `readyplan.BESIDE`); by these rules when some are given."""
            with cv:
                if not who and state["missed"] and not rules:
                    got = [state["missed"].pop(0)]
                else:
                    got = todo.take(who, *(rules or (readyplan.BESIDE if not who and state["helped"] else ())), most=0 if who else 1)
                for s in got:
                    out[s] = state["rests"](s) if s[0] not in PLAYERS else None
                return got

        def do(step) -> None:
            """A step on the server itself, once no page is being asked for."""
            while ASKING[0] > 0 and WARM["gen"] == gen:
                time.sleep(0.05)
            t_step = time.time()
            try:
                add(_step(c, *step) or [])
            except Exception as e:  # noqa: BLE001 - getting ready is only a head start: the page works it out when asked
                if going():
                    WARM_TIMES["failed"].append((step[0], str(step[1]), f"{type(e).__name__}: {e}"[:200]))     # (a step that never works is a bug: the tests look here)
            finish(step, time.time() - t_step, out.get(step))

        def feed(k: int, pool, stamp: str) -> None:
            """One helper kept busy: its next steps, its answers kept as they come; stopped at once if new matches arrive or the site closes."""
            while going():
                batch = take(k + 1)
                if not batch:
                    with cv:
                        if not todo and not out and not state["laying"]:
                            return
                        cv.wait(0.3)
                    continue
                got, names = None, {}
                try:
                    got = pickle.loads(pool.submit(warmers.work, batch, stamp, (k + 1, n_help + 1)).result())
                    if not going():
                        return
                    for key, value in got["values"]:
                        cache_put(c, key, Packed(value))
                    for a, kw in got["problems"]:
                        problems.add(*a, **kw)
                    add(got["more"])
                except Exception:  # noqa: BLE001 - no helpers (a locked-down PC), or one that stopped: the rest is done here
                    pass
                finally:
                    back = [s for s, _ in (got or {}).get("done", [])]
                    with cv:
                        names = {s: out.get(s) for s in batch}
                        # only what came back counts as ready: a page a helper couldn't hand back is worked out here (found by the speed
                        # guard under load, 12 December: the bar said ready while a player's page wasn't)
                        gone = [s for s in batch if s not in back]
                        state["missed"] += gone
                        for s in gone:
                            out.pop(s, None)
                        cv.notify_all()
                for step, took in got["done"] if got else []:
                    finish(step, took, names.get(step), got["made"].get(step[1]) if step[0] in readyplan.PAGES else None)
                if got is None:
                    return
                try:
                    save_kept(c, every=120)
                except Exception:  # noqa: BLE001 - a full disk: kept in memory, worked out again next start
                    pass

        laid_out = threading.Event()              # the steps are there to be taken (and whether the helpers are wanted: state["helped"])

        def share() -> None:
            """The helpers, for as long as there are steps left. After new matches they're started while the steps are still being laid out: each reads the career
            first (24 December: laid out, then started, the first of them began eleven seconds after a match)."""
            from concurrent.futures import ProcessPoolExecutor
            import multiprocessing as mp
            pool = None
            try:
                with ProcessPoolExecutor(n_help, mp_context=mp.get_context("spawn"), initializer=warmers.start,
                                         initargs=(str(site.store.root), c.name)) as pool:
                    if not going():
                        return
                    HELPERS[0] = pool
                    for _ in range(n_help):
                        pool.submit(warmers.awake)
                    while not laid_out.wait(0.5):
                        if not going():
                            break
                    if not going() or not state["helped"]:       # (the site closed while they were being started, or a few steps that are sooner done here)
                        _stop(pool)
                        return
                    stamp = cache_stamp(c)
                    feeds = [threading.Thread(target=feed, args=(k, pool, stamp), daemon=True) for k in range(n_help)]
                    for f in feeds:
                        f.start()
                    for f in feeds:
                        while f.is_alive():
                            f.join(0.5)
                            if not going():       # (new matches, or closing: never wait for the rest)
                                _stop(pool)       # (this round's own: the next one's may be at work already)
                                return
            except Exception:  # noqa: BLE001 - no helpers (a locked-down PC): the rest is done here, one at a time
                pass
            finally:
                if HELPERS[0] is pool:
                    HELPERS[0] = None
                with cv:
                    state["helped"], state["gone"] = False, True
                    cv.notify_all()

        helping = threading.Thread(target=share, daemon=True) if n_help else None
        early = helping is not None and new and not quiet          # (every match leaves more to do than HELP_FROM; an opening mostly has nothing)
        if early:
            helping.start()
        try:
            if early:
                first_off()
                yours_first()
            # your team's own page first, here and now; the helpers begin beside it (a few steps are done sooner here than helpers can be started)
            first = lay_out(first=True)
            if not going():
                return None
            ROUND[0] = lay_out
            with cv:         # (started early and stopped already, on a PC that lets no other program be started: the server does it all, or it would wait for them for ever: 24 December)
                state["helped"] = helping is not None and not state["gone"] and (early or len(todo) >= HELP_FROM)
        finally:
            state["laying"] = False
            laid_out.set()
        if state["helped"] and not early:
            helping.start()
        try:
            for step in first:
                do(step)
            with contextlib.suppress(Exception):
                whoteams.lookup(c)          # (the logos beside every table's names: every page sent needs them)
            n = 0
            while going():
                steps = take(0)
                if steps:
                    for step in steps:
                        do(step)
                    n += len(steps)
                    if n % 25 == 0:
                        try:
                            save_kept(c, every=120)
                        except Exception:  # noqa: BLE001 - a full disk: kept in memory, worked out again next start
                            pass
                    continue
                if WARM_TIMES["gen"] == gen and WARM_TIMES["main"] is None:
                    WARM_TIMES["main"] = round(time.time() - WARM_TIMES["started"], 1)
                with cv:
                    if not state["helped"] and not todo and not state["missed"] and not out:
                        break
                    cv.wait(0.5)
        finally:
            if ROUND[0] is lay_out:
                ROUND[0] = None
        if not going():                 # new matches or another career: started again
            return None
        if WARM_TIMES["gen"] == gen:
            WARM_TIMES["helpers"] = round(time.time() - WARM_TIMES["started"], 1)
        _ready(c, gen, background=False)      # (a career with nothing to get ready at all)
        try:
            save_kept(c)
        except Exception:  # noqa: BLE001
            pass
        if WARM["gen"] != gen:
            return None
        settled(c)         # (every page that could be carried over from before the new matches has been)
        with contextlib.suppress(Exception):
            KEEP.tidy(WARM_TIMES["started"])
        WARM["done"], WARM["busy"], WARM["background"] = WARM["total"], False, False
        return c

    def _ready(c, gen: int, background: bool) -> None:
        """The site says ready (the bar full); everyone else's player pages carry on in the background meanwhile."""
        if WARM["gen"] != gen or not WARM["busy"]:
            return
        WARM["done"], WARM["busy"], WARM["background"] = WARM["total"], False, background
        if WARM_TIMES["gen"] == gen:
            WARM_TIMES["ready"] = round(time.time() - WARM_TIMES["started"], 1)
        try:
            save_kept(c)
        except Exception:  # noqa: BLE001
            pass

    def _quick_check(c) -> None:
        """New matches were taken in the quick way: your pages worked out again from scratch on a spare core and
        compared (quickcheck.py). A difference throws the saved work away and is noted in Settings → Problems."""
        from concurrent.futures import ProcessPoolExecutor
        import multiprocessing as mp
        try:
            mine = site.my_teams(c)
            teams = myteam.teams_by_latest(c, mine)[:3]
            s = site.settings(c.name)
            notes, sched = site.notes(c), list(s.fixtures) if s else []
            players = list(dict.fromkeys(x[0] for k, x in _plan(c) if k in ("squad", "player")))[:3]
            # and three of the pages that were carried over as they were (the first, one halfway and the last)
            same = [k[1] for k in cache_carried(c, "player") if k == ("player", k[1]) + playerpage.picks(c, k[1], "", "")]
            players = list(dict.fromkeys(players + [same[i] for i in (0, len(same) // 2, -1)] if same else players))
            asked = quickcheck.some(pages_carried(c), cache_stamp(c))        # (and a few of the site's other pages that were: others each time)
            CHECK["busy"] = True
            with ProcessPoolExecutor(1, mp_context=mp.get_context("spawn"), initializer=quickcheck.start) as pool:
                CHECK["pool"] = pool
                got = pool.submit(quickcheck.pages, str(site.store.root), c.name, mine, notes, sched, teams,
                                  players, asked).result()
            if site.career() is not c:      # (new matches meanwhile: checked after those. Another format picked: still these)
                return
            CHECK["compared"] = len(got)
            differ = []
            sig = json.dumps([sorted(notes.items()), sched, mine], sort_keys=True, default=str)
            for label, fresh in got.items():     # (the very answers the pages are sent: kept as _myteam and player_ keep them)
                if label.startswith("My team: "):
                    t = label[len("My team: "):]
                    quick = kept(c, ("myteam", t, "", sig), lambda: myteam.page(c, t, "", mine, notes, sched))
                elif label.startswith("Page: "):
                    quick = json.loads(quickcheck.as_sent(app, label[len("Page: "):]) or "null")
                    fresh = fresh or "null"
                else:
                    p = label[len("Player page: "):]
                    picks = playerpage.picks(c, p, "", "")
                    quick = kept(c, ("player", p) + picks, lambda: playerpage.page(c, p, *picks))
                if (text := quickcheck.same_text(quick)) != fresh:
                    differ.append((label, quickcheck.first_difference(text, fresh)))
            if differ:
                _throw_away_saved_work(c.name)
                for label, where in differ:
                    problems.add("server", "check after new matches", f"{label} differed from a full redo: put right "
                                 "(every page worked out afresh)", where, career=c.name)
        except Exception:  # noqa: BLE001 - the check is a safety net: one that can't run never stops the site
            pass
        finally:
            CHECK["pool"], CHECK["busy"] = None, False
            CHECK["ran"] += 1

    # ------------------------------------------------------------------ the check of the site's own numbers (numbercheck.py)
    NUMBERS: dict = dict(check=None, busy=False, pool=None, agreed="")       # (agreed: the state of the career they've all been looked at in)
    REST = 10.0 if watch_every >= 1 else watch_every * 3         # seconds without anything asked for before there's nothing to do

    def _nothing_to_do(gen: int) -> bool:
        """No page being worked out, got ready or asked for lately, no match being taken in, no other check."""
        return (WARM["gen"] == gen and not WARM["busy"] and not WARM["background"] and ROUND[0] is None and ASKING[0] == 0 and time.time() - LASTLY[0] > REST
                and not DCSTATE["busy"] and not CHECK["busy"] and not (CHECK["due"] and quickcheck.due()) and WARM["career"] != "")

    def _check_numbers(c, gen: int) -> None:
        """The site checks its own numbers while it has nothing to do (asked for on 24 December), a small piece at a time: it stops for anything else, and carries on where
        it was. What differs from the scorecards is worked out again from nothing; what's still wrong then is listed in Settings → Problems."""
        if NUMBERS["busy"]:
            return
        NUMBERS["busy"] = True
        try:
            stamp, mine, r = cache_stamp(c), site.my_teams(c), site.remembered(c)
            picked = (r.get("section", ""), r.get("season", ""))

            def page(p: str) -> dict:
                picks = playerpage.picks(c, p, *picked)
                return kept(c, ("player", p) + picks, lambda: playerpage.page(c, p, *picks))
            check = NUMBERS["check"] = numbercheck.Check(c, stamp, page, numbercheck.site_books(c, mine, kept), mine, site.store._dir(c.name) / "numbers.json")
            for _ in check.steps():
                time.sleep(0.002)                # (anything else on this PC goes first)
                while not _nothing_to_do(gen):
                    if WARM["gen"] != gen or site.career() is not c:       # (a new match, another career, another format picked, or closing: carried on when it's quiet again)
                        return
                    time.sleep(0.5)
            if check.told or _put_right(c, check, picked):
                NUMBERS["agreed"] = stamp
        except Exception as e:  # noqa: BLE001 - a check that can't run never stops the site; said once, so it can be put right
            problems.add("server", "number check", f"Couldn't check the numbers: {type(e).__name__}: {e}", career=c.name)
            NUMBERS["agreed"] = cache_stamp(c)
        finally:
            if NUMBERS["check"] is not None:
                NUMBERS["check"].let_go()
            NUMBERS["busy"], NUMBERS["pool"] = False, None

    def _put_right(c, check, picked: tuple[str, str]) -> bool:
        """What the check found, worked out again on a spare core from the scorecards alone, nothing saved used. Right that way: what was saved was wrong, so all of it is
        thrown away and worked out afresh (once; False: they're all looked at again then). Still wrong: the site's own mistake, listed with the scorecard, to be fixed."""
        problems.clear([x["id"] for x in problems.items() if x["kind"] == "number" and "Put right:" not in x["what"]])        # (what an earlier round listed: it's told again if it's still so)
        if check.found:
            from concurrent.futures import ProcessPoolExecutor
            import multiprocessing as mp
            with ProcessPoolExecutor(1, mp_context=mp.get_context("spawn"), initializer=quickcheck.start) as pool:
                NUMBERS["pool"] = pool
                again = pool.submit(numbercheck.fresh, str(site.store.root), c.name, check.again(), check.mine, picked).result()
            still, gone = numbercheck.apart(check.found, again)
            first = bool(gone) and not check.redone
            for found, how in ((still, "Worked out from nothing it's the same: the site's own sum is wrong."),
                               (gone, "Put right: what the site had saved was wrong, so every page is worked out afresh." if first else
                                "Worked out from nothing it's right, but not as the site saves it: something it saves is wrong again.")):
                for x in numbercheck.told(found):
                    problems.add("number", x["where"], f"{x['what']} {how}", x["detail"], career=c.name)
            if first:
                check.over_again()
                _throw_away_saved_work(c.name)
                WARM["career"] = ""            # (the watch loop gets every page ready again, and the numbers are looked at once more after that)
                return False
        check.is_told()
        return True

    def _throw_away_saved_work(name: str) -> None:
        """Every saved sum and answer thrown away, so every page is worked out afresh (the full redo wins)."""
        from ccstats import loader as LD
        KEEP.reset()
        for cache in (LD._ROWS, LD._JOIN_ROWS, LD._SPLIT_NAMES, LD._READ, LD._CHECKED, styleguide._LINES):
            cache.clear()
        cache_forget(name)
        shutil.rmtree(site.store.root / "kept", ignore_errors=True)
        with contextlib.suppress(OSError):
            (site.store._dir(name) / "career.ready.pickle").unlink()
        site.forget(name)

    def _is_ready(c, step, rests) -> bool:
        """Whether a step's pages are kept already (a player's page by what it is, everything else by having been done: `rests`), or as they were before the new matches."""
        if step[0] in PLAYERS:
            return cache_ready(c, ("player",) + step[1])
        name = rests(step)
        if cache_ready(c, name):
            return True
        if step[0] in readyplan.PAGES and page_carried(c, step[1], lambda shown: pagerests.of(c, step[1], shown, name[-1]),
                                             lambda k, shown: pagerests.own_answer(k, pagerests.about(c, step[1], shown) or [])):
            cache_put(c, name, True)
            return True
        return False

    def _timed(gen: int, kind: str, x, took: float) -> None:
        """One step's time, added to its kind's (and the slowest steps kept, for /api/warmup?detail=1)."""
        if WARM_TIMES["gen"] != gen:
            return
        k = WARM_TIMES["kinds"].setdefault(kind, [0.0, 0])
        k[0] += took
        k[1] += 1
        WARM_TIMES["steps"].append((round(took, 3), kind, str(x), round(time.time() - WARM_TIMES["started"], 1)))

    def _stop(pool) -> None:
        """These helpers stop now, mid-batch if need be. Their work is only a head start, and what they already handed back is kept; waiting for the batch they're on made
        the program take minutes to close on a slow PC (found by the window check on Windows, 27 November). They've gone when this comes back (a moment), and nobody waits
        for the parts they were on."""
        if pool is None:
            return
        procs = list((getattr(pool, "_processes", None) or {}).values())   # (taken first: shutting down forgets them)
        with contextlib.suppress(Exception):
            pool.shutdown(wait=False, cancel_futures=True)
        for proc in procs:
            with contextlib.suppress(Exception):
                proc.terminate()
        end = time.time() + 2
        with contextlib.suppress(Exception):
            while time.time() < end and any(proc.is_alive() for proc in procs):
                time.sleep(0.01)
        KEEP.let_go(proc.pid for proc in procs)

    def stop_helpers() -> None:
        """Closing (or new matches): the helpers at work stop."""
        _stop(HELPERS[0])

    async def warmup_(request: Request):
        """How far getting every page ready has got (the progress bar)."""
        out = dict(done=WARM["done"], total=WARM["total"], busy=WARM["busy"], background=bool(WARM.get("background")))
        if request.query_params.get("detail"):
            out["took"] = {k: [round(v[0], 1), v[1]] for k, v in WARM_TIMES["kinds"].items()}
            out["slow"] = sorted(WARM_TIMES["steps"], reverse=True)[:25 if request.query_params["detail"] == "1" else None]       # (detail=all: every step)
            out["failed"] = WARM_TIMES["failed"]
            out["main"], out["helpers"] = WARM_TIMES["main"], WARM_TIMES["helpers"]
            out["mine"], out["comp"], out["ready"] = WARM_TIMES.get("mine"), WARM_TIMES.get("comp"), WARM_TIMES.get("ready")
            out["since"] = round(time.time() - WARM_TIMES["started"], 1) if WARM_TIMES["started"] else None
        return _json(out)

    def _read_ahead(c) -> None:
        """The cards of the career on screen read ahead for its next new match, once, while there's nothing else to do (Career.read_ahead)."""
        with contextlib.suppress(Exception):
            raw, s = site.raw(c.name), site.settings(c.name)
            if raw is not None and s is not None and s.folder:
                raw.read_ahead()

    LOOKED: list = [None]

    def _changed() -> str:
        """What the pages were got ready for that isn't so any more, once it has stayed the same since the last look (nobody's picks are followed click by click): "picks" (another
        format picked, your teams or goals changed), "career" (the career itself is another one: your schedule or a host changed, a backup put back, scorecards added by an upload),
        or "" for neither. (24 December: it went by the picks alone. A schedule changed while the pages were being got ready ended that there and then, and the bar stood still;
        after an upload or a backup put back nothing was got ready until the next match.)"""
        c = site.career()
        if c is None or not WARM["want"]:
            return ""
        now, was = (_own(c), c), LOOKED[0]
        LOOKED[0] = now
        if was is None or was[0] != now[0] or was[1] is not c:
            return ""
        return "career" if c is not OF[0] else "picks" if now[0] != WARM["want"] else ""

    def _ready_again(why: str) -> None:
        """After such a change: what opens now is got ready. A round for the same matches begun once the site was ready never shows the bar."""
        c, again, of = site.career(), ROUND[0], OF[0]
        if why == "picks" and again is not None:
            return again()
        more = c is not None and of is not None and list(c.matches.match_id) != list(of.matches.match_id)
        del of
        warm(quiet=not WARM["busy"] and not more, new=more)

    async def watch_loop():
        first = True
        while True:
            try:
                ASKING[0] += 1          # the background preparation steps aside while new matches are taken in,
                aside: list = [1]       # until they're in the career (24 December: My team waited for the news of a batch of 233, half a minute)
                begun, told = [], []

                def back(aside=aside) -> None:          # (always in the site's own loop, so the count is never changed from two places at once)
                    if aside:
                        ASKING[0] -= aside.pop()

                def arrived(name: str, added: int, begun=begun, back=back):
                    if name == site.current():          # (before any page hears of them: each asks at once how far it is, and when that says ready, not again for half a minute)
                        with WARM_LOCK:
                            WARM.update(busy=True, background=False, done=0, total=0)
                    LOOP[0].call_soon_threadsafe(hub.publish, dict(type="matches", career=name, added=added, records=[], alerts=[]))        # (every open page asks again now, not once the news is in)
                    told.append(name)
                    if name == site.current():
                        begun.append(name)
                        WARM["career"] = name
                        threading.Thread(target=warm, kwargs=dict(new=True), daemon=True, name="getting ready").start()
                        LOOP[0].call_soon_threadsafe(back)
                try:
                    found = await anyio.to_thread.run_sync(lambda: site.sync(None if first else arrived, lambda: TAKING.__setitem__(0, time.monotonic()), 0 if first else watch_every * 5, True))
                finally:
                    TAKING[0] = 0.0
                    back()
                for e in found:
                    if e.get("type") != "matches" or e["career"] not in told:
                        hub.publish(e)
                    elif e["records"] or e["alerts"]:         # (another career's than the one on screen)
                        hub.publish(dict(e, type="news"))
                    if e.get("type") == "problem":   # a backup that couldn't be made or didn't read back
                        problems.add("server", e.get("where", "backups"), e.get("what", ""), career=e.get("career", ""))
                    if e.get("type") == "failed":   # kept in Settings → Problems: a career keeps only what it could read
                        for f in e["files"]:
                            # a match still being saved by the game is read again once it's finished: not a problem
                            if not f["reason"].startswith("incomplete scorecard"):
                                problems.add("scorecard", f["file"], f["reason"], career=e["career"])
                # a new start, new matches, or another career opened: get every page ready (again)
                if any(e.get("type") == "matches" for e in found):
                    CHECK["due"] = True        # (taken in the quick way: checked against a full redo once idle)
                if first or (any(e.get("type") == "matches" for e in found) and not begun) or (site.current() or "") != WARM["career"]:
                    if first:   # the alerts start from where things stand now (nothing old pops up)
                        def prime():
                            c0 = site.career()
                            s0 = site.settings(c0.name) if c0 is not None else None
                            if s0 is not None and not (s0.alerts_seen or {}).get("started"):
                                site.alerts(c0, [])
                        try:
                            await anyio.to_thread.run_sync(prime)
                        except Exception:  # noqa: BLE001
                            pass
                    first = False
                    WARM["career"] = site.current() or ""
                    asyncio.get_running_loop().run_in_executor(None, warm)
                elif why := await anyio.to_thread.run_sync(_changed):
                    asyncio.get_running_loop().run_in_executor(None, _ready_again, why)
                elif not WARM["busy"]:
                    # pages worked out as you open them are kept on disk too (at most once a minute)
                    c = site.career()
                    if c is not None:
                        await anyio.to_thread.run_sync(lambda: save_kept(c, every=120))
                    if c is not None and not AHEAD[0] and _nothing_to_do(WARM["gen"]):
                        AHEAD[0] = True
                        await anyio.to_thread.run_sync(_read_ahead, c)
                    elif c is not None and not NUMBERS["busy"] and numbercheck.on() and _nothing_to_do(WARM["gen"]) and NUMBERS["agreed"] != cache_stamp(c):
                        threading.Thread(target=_check_numbers, args=(c, WARM["gen"]), daemon=True, name="checking the numbers").start()
                hub.publish({"type": "checked", "at": time.time(), "folders": len(site.folders())})
            except Exception:  # noqa: BLE001 - a check that fails is tried again next time
                pass
            await asyncio.sleep(watch_every)

    LOOP: list = [None]

    @contextlib.asynccontextmanager
    async def lifespan(app):
        LOOP[0] = asyncio.get_running_loop()
        try:
            for w in await anyio.to_thread.run_sync(site.opened_again):
                problems.add("server", "careers", w)
        except Exception as e:  # noqa: BLE001 - whatever can't be put right must never stop the site
            problems.note_crash("opening the site", e, "")
        if watch_every:
            _short_turns()
            try:
                await anyio.to_thread.run_sync(_before_update)
            except Exception:  # noqa: BLE001
                pass
        task = asyncio.create_task(watch_loop()) if watch_every else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            WARM["gen"] += 1   # the warm-up stops
            for pool in (HELPERS[0], CHECK["pool"], NUMBERS["pool"]):   # (and its helpers, at once; the check after new matches, and that of the numbers)
                _stop(pool)
            with contextlib.suppress(Exception):   # what's been worked out is kept for the next start
                c = site.career()
                if c is not None:
                    await anyio.to_thread.run_sync(lambda: save_kept(c))

    # ------------------------------------------------------------------ the website
    def _page_missing() -> HTMLResponse:
        return HTMLResponse("<!doctype html><meta charset='utf-8'><title>Stats Pack</title><body style='font:16px "
                            "sans-serif;padding:40px'><h1>The site's pages are missing</h1><p>The folder web/dist is "
                            "missing. Download the Stats Pack zip again, or build it with <code>npm run build</code> "
                            "in the web folder.</p>", status_code=503)

    async def page(request: Request):
        """Any address that isn't a file is a page of the site: the website works out which (index.html)."""
        rel = request.path_params.get("path", "")
        if rel.startswith("api/"):
            return _error("There's no such question.", 404)
        if rel:
            f = (web / rel).resolve()
            if f.is_file() and f.is_relative_to(web.resolve()):
                return FileResponse(f)
        index = web / "index.html"
        if not index.is_file():
            return _page_missing()
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    routes = [
        Route("/api/health", health),
        Route("/api/careers", careers),
        Route("/api/careers/current", choose_career, methods=["POST"]),
        Route("/api/career", career),
        Route("/api/theme", theme_),
        Route("/api/nations", nations),
        Route("/api/logos", logo_names),
        Route("/api/logo/{kind}/{name:path}", logo),
        Route("/api/styleguide", styleguide_),
        Route("/api/search", search),
        Route("/api/myteam", myteam_),
        Route("/api/matches", matches_),
        Route("/api/matches/best", best_),
        Route("/api/match/{mid}", match_),
        Route("/api/notes", note_, methods=["POST"]),
        Route("/api/fixtures", fixtures_, methods=["GET", "POST"]),
        Route("/api/settings", settings_, methods=["GET", "POST"]),
        Route("/api/datacheck", datacheck_, methods=["GET", "POST"]),
        Route("/api/daily", daily_, methods=["GET", "POST"]),
        Route("/api/datacheck/teams", datacheck_teams),
        Route("/api/upload", upload_, methods=["POST"]),
        Route("/api/careers/{name}/file", career_file),
        Route("/api/inbox", inbox_, methods=["GET", "POST"]),
        Route("/api/players", players_),
        Route("/api/names", names_),
        Route("/api/scouting", scouting_),
        Route("/api/team", team_),
        Route("/api/teamvteam", teamvteam_),
        Route("/api/preview", preview_),
        Route("/api/planner", planner_),
        Route("/api/lab/find", lab_find_),
        Route("/api/xray", xray_),
        Route("/api/rivalries", rivalries_),
        Route("/api/seriesmarks", seriesmarks_),
        Route("/api/statbystat", statbystat_),
        Route("/api/records", records_),
        Route("/api/rankings", rankings_),
        Route("/api/hall", hall_),
        Route("/api/insights", insights_),
        Route("/api/analytics", analytics_),
        Route("/api/stories", stories_),
        Route("/api/compare", compare_),
        Route("/api/teamleaders", team_leaders_),
        Route("/api/competition", competition_),
        Route("/api/hosts", hosts_, methods=["POST"]),
        Route("/api/season", season_),
        Route("/api/review", review_),
        Route("/api/honours", honours_),
        Route("/api/player", player_),
        Route("/api/player_filtered", player_filtered_),
        Route("/api/player_part", player_part_),
        Route("/api/events", events),
        Route("/api/problems", problems_, methods=["GET", "POST"]),
        Route("/api/remember", remember_, methods=["POST"]),
        Route("/api/program", program_, methods=["GET", "POST"]),
        Route("/api/selection", selection_),
        Route("/api/warmup", warmup_),
    ]
    if (web / "assets").is_dir():   # the website's files, named after their contents: kept by the browser for good
        routes.append(Mount("/assets", app=StaticFiles(directory=web / "assets")))
    routes += [Route("/", page), Route("/{path:path}", page)]
    app = Starlette(routes=routes, lifespan=lifespan, exception_handlers={Exception: crashed},
                    middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=HOSTS), Middleware(Squeeze),
                                Middleware(Watch, problems=problems, site=site)])
    app.state.site, app.state.hub, app.state.check = site, hub, CHECK
    app.state.problems, app.state.step, app.state.plan, app.state.made = problems, _step, _plan, MADE     # (for the helpers: warmers.py; and the tests)
    app.state.is_ready = lambda c, step: _is_ready(c, step, _rests(c))
    app.state.windows = lambda: len(hub._queues)     # open Stats Pack windows (each keeps one event stream)
    return app

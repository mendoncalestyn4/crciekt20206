"""How long every page of the site takes to open the first time, with nothing worked out before (the speed work, 23 December).

    python tools/page_times.py HOME PAGES.json OUT.json [at once]

HOME: a private copy of a careers' home (nothing in it is changed). PAGES.json: {"/players?tab=Batting": ["/api/player?...", ...], ...}, each page with
what it asks the server for. Every address is answered in its own copy of the program that has only the scorecards loaded, so no page is helped by the one
before it and the times can be compared from one version to the next. OUT.json: {"api": {address: [seconds, bytes, status]}, "pages": {page: seconds}}.
Linux only (it copies the running program), about a third of the summed times with three at once."""

from __future__ import annotations

import asyncio
import json
import os
import select
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
ALWAYS = ("/api/program", "/api/theme", "/api/career", "/api/logos", "/api/warmup", "/api/problems", "/api/events", "/api/daily", "/api/names", "/api/inbox")
LONGEST = 600       # seconds before an address is given up


def answer(app, url: str) -> tuple[int, int]:
    """One address answered exactly as the browser asks for it: (status, bytes sent)."""
    from urllib.parse import unquote
    p, _, qs = url.partition("?")
    scope = {"type": "http", "asgi": {"version": "3.0"}, "method": "GET", "path": unquote(p), "raw_path": p.encode(), "query_string": qs.encode(),
             "headers": [(b"host", b"127.0.0.1"), (b"accept-encoding", b"gzip")], "scheme": "http", "server": ("127.0.0.1", 80), "client": ("127.0.0.1", 0),
             "root_path": "", "http_version": "1.1"}
    got = [0, 0]

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(m):
        if m["type"] == "http.response.start":
            got[0] = m["status"]
        elif m["type"] == "http.response.body":
            got[1] += len(m.get("body", b""))
    asyncio.run(app(scope, receive, send))
    return got[0], got[1]


def timed(app, urls: list[str], at_once: int, note=None) -> dict:
    """{address: [seconds, bytes, status]}, each answered in a copy of this program as it stands."""
    todo, busy, out = list(urls), {}, {}
    while todo or busy:
        while todo and len(busy) < at_once:
            u = todo.pop(0)
            r, w = os.pipe()
            pid = os.fork()
            if not pid:                                      # the copy: answers one address and is gone
                os.close(r)
                t = time.perf_counter()
                try:
                    status, size = answer(app, u)
                except BaseException as e:                   # noqa: BLE001
                    status, size = -1, len(str(e))
                os.write(w, json.dumps([round(time.perf_counter() - t, 3), size, status]).encode())
                os._exit(0)
            os.close(w)
            busy[r] = (u, pid, time.time())
        for r in select.select(list(busy), [], [], 1)[0]:
            u, pid, _ = busy.pop(r)
            got = os.read(r, 4096)
            os.close(r)
            os.waitpid(pid, 0)
            out[u] = json.loads(got) if got else [None, 0, -2]
            if note:
                note(u, out[u], len(out), len(urls))
        for r, (u, pid, since) in list(busy.items()):
            if time.time() - since > LONGEST:
                os.kill(pid, 9)
    return out


def main() -> None:
    from ccstats import keep
    from ccstats.local import CareerStore
    from server.app import create_app
    home, pages, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")), Path(sys.argv[3])
    app = create_app(CareerStore(home), web=ROOT / "web" / "dist", watch_every=0)
    career = app.state.site.career()
    keep.DIR = None                                          # (nothing read back from an earlier run, nothing written)
    career.__dict__.pop("_kept", None)
    urls = sorted({u for a in pages.values() for u in a if not u.startswith(ALWAYS)})
    done = timed(app, urls, int(sys.argv[4]) if len(sys.argv) > 4 else 3,
                 lambda u, v, k, n: print(f"{k}/{n} {v[0]}s {v[2]} {u}", flush=True))
    own = {p: round(sum(done[u][0] or LONGEST for u in set(a) if u in done), 2) for p, a in pages.items()}
    out.write_text(json.dumps(dict(matches=len(career.matches), api=done, pages=own), indent=0), encoding="utf-8")
    print(f"{len(urls)} addresses, {sum(v[0] or 0 for v in done.values()):.0f} s in all; pages over 2 s: {sum(v > 2 for v in own.values())} of {len(own)}")


if __name__ == "__main__":
    main()

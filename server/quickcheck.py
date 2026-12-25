"""The check after new matches (stage 6, the owner's answer of 9 December: "sometimes fast, and if something happens
a bit slow"). New matches are taken in the quick way: only what they change is worked out again (sums kept by the
exact matches they're made of, each match's rows kept between builds). Afterwards, on a spare core while the site is
idle, the career is read again from scratch in a helper that keeps nothing (no ready copy, no kept sums, every card
read afresh) and your pages are worked out there too, and a few of the pages that were carried over as they were (24
December: others each time); each must equal the quick way's to the last character. If one doesn't, the quick way's saved
work is thrown away (so every page is worked out afresh) and the difference is noted in Settings → Problems, so its cause
can be found and fixed."""

from __future__ import annotations

import json
import os


def start() -> None:
    """The helper's start: below normal priority where the computer allows (a check never slows the game)."""
    from ccstats.cores import end_with_the_program
    from .warmers import _lower_priority
    end_with_the_program()
    _lower_priority()


def same_text(x) -> str:
    """A page as text, for comparing every number and word."""
    return json.dumps(x, sort_keys=True, default=str)


def first_difference(quick: str, fresh: str) -> str:
    """Where two pages (as same_text gives them) first differ, in words: 'bat/form/best: "176" (quick) v "175" (full
    redo)'; noted with the problem, so its cause can be found."""
    def walk(a, b, path):
        if type(a) is not type(b):
            return path, a, b
        if isinstance(a, dict):
            for k in sorted(set(a) | set(b)):
                if k not in a or k not in b:
                    return f"{path}/{k}", a.get(k, "(missing)"), b.get(k, "(missing)")
                got = walk(a[k], b[k], f"{path}/{k}")
                if got:
                    return got
            return None
        if isinstance(a, list):
            for i, (x, y) in enumerate(zip(a, b)):
                got = walk(x, y, f"{path}[{i}]")
                if got:
                    return got
            return (f"{path} (length)", len(a), len(b)) if len(a) != len(b) else None
        return None if a == b else (path, a, b)
    try:
        got = walk(json.loads(quick), json.loads(fresh), "")
    except ValueError:
        return ""
    if not got:
        return ""
    where, a, b = got
    clip = lambda v: (s if len(s := json.dumps(v, default=str)) <= 300 else s[:299] + "…")   # noqa: E731
    return f"{where or '(the whole page)'}: {clip(a)} (quick) v {clip(b)} (full redo)"


CARRIED = 6          # pages of the site carried over the new matches that are looked at each time: others each time, so all of them come round


def some(addresses: list[str], stamp: str) -> list[str]:
    """The carried-over pages to look at in this state of the career: a few of them, never the same few."""
    import random
    return random.Random(stamp).sample(sorted(addresses), min(CARRIED, len(addresses)))


def as_sent(app, address: str) -> str:
    """A page of the site as the browser would get it (as same_text gives it; "" when there's no such answer)."""
    import asyncio
    path, _, query = address.partition("?")
    out: list = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(x):
        if x["type"] == "http.response.body":
            out.append(x.get("body", b""))
    asyncio.run(app({"type": "http", "method": "GET", "path": path, "raw_path": path.encode(), "query_string": query.encode(), "headers": [(b"host", b"127.0.0.1")],
                     "scheme": "http", "server": ("127.0.0.1", 80), "client": ("127.0.0.1", 0), "root_path": "", "http_version": "1.1"}, receive, send))
    try:
        return same_text(json.loads(b"".join(out)))
    except ValueError:
        return ""


def pages(home: str, name: str, mine: list[str], notes: dict, sched: list, teams: list[str],
          players: list[str], carried: list[str] = ()) -> dict[str, str]:
    """My team for `teams`, the player pages of `players` and the site's pages at `carried`, worked out from a career read afresh: {label: text}."""
    from pathlib import Path
    from ccstats import keep as KEEP
    from ccstats import local
    from ccstats.absent import Absent
    from ccstats.loader import Career, from_scratch
    from . import myteam, playerpage
    from .app import create_app
    KEEP.DIR = None                                     # nothing kept on disk is read
    local._ready_copy = lambda d, raw: Career.from_pack(raw)   # no ready-to-read copy either
    with from_scratch():
        app = create_app(local.CareerStore(Path(home)), watch_every=0)
        site = app.state.site
        site.current_name = name
        c = site.career(name)
        if c is None:
            return {}
        out = {}
        for team in teams:
            out[f"My team: {team}"] = same_text(myteam.page(c, team, "", mine, notes, sched))
        for p in players:
            try:
                out[f"Player page: {p}"] = same_text(playerpage.page(c, p, *playerpage.picks(c, p, "", "")))
            except Absent:
                pass
        for a in carried:
            out[f"Page: {a}"] = as_sent(app, a)
        return out


def due() -> bool:
    """Whether the check runs at all (not in the tests, which set no helpers, nor on a one-core computer)."""
    from .warmers import helpers
    return helpers() > 0 and os.environ.get("STATS_PACK_QUICK_CHECK", "1") != "0"

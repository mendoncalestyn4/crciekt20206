"""The check after new matches (stage 6, the owner's answer of 9 December: "sometimes fast, and if something happens
a bit slow"). New matches are taken in the quick way: only what they change is worked out again (sums kept by the
exact matches they're made of, each match's rows kept between builds). Afterwards, on a spare core while the site is
idle, the career is read again from scratch in a helper that keeps nothing (no ready copy, no kept sums, every card
read afresh) and your pages are worked out there too; each must equal the quick way's to the last character. If one
doesn't, the quick way's saved work is thrown away (so every page is worked out afresh) and the difference is noted in
Settings → Problems, so its cause can be found and fixed."""

from __future__ import annotations

import json
import os


def start() -> None:
    """The helper's start: below normal priority where the computer allows (a check never slows the game)."""
    from .warmers import _lower_priority
    _lower_priority()


def same_text(x) -> str:
    """A page as text, for comparing every number and word."""
    return json.dumps(x, sort_keys=True, default=str)


def pages(home: str, name: str, mine: list[str], notes: dict, sched: list, teams: list[str],
          players: list[str]) -> dict[str, str]:
    """My team for `teams` and the player pages of `players`, worked out from a career read afresh: {label: text}."""
    from pathlib import Path
    from ccstats import keep as KEEP
    from ccstats import local
    from ccstats.loader import Career, from_scratch
    from . import myteam, playerpage
    from .site import Site
    KEEP.DIR = None                                     # nothing kept on disk is read
    local._ready_copy = lambda d, raw: Career.from_pack(raw)   # no ready-to-read copy either
    with from_scratch():
        site = Site(local.CareerStore(Path(home)))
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
            except KeyError:
                pass
        return out


def due() -> bool:
    """Whether the check runs at all (not in the tests, which set no helpers, nor on a one-core computer)."""
    from .warmers import helpers
    return helpers() > 0 and os.environ.get("STATS_PACK_QUICK_CHECK", "1") != "0"

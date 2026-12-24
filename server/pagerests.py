"""What a page of the site rests on (24 December: the speed work): the fingerprint of all of it. When a new match arrives, a page whose fingerprint is the
same as before it is carried over as it was, instead of being worked out again from the same matches: a Sheffield Shield game changes nothing on the pages about T20
Blast. (A player's page has its own: playerpage.rests_on.)

A page about some competitions rests on: every match there exactly as read, what each player there is in a side for, and the competitions their series are marked with
(playerpage._section_prints); the matches the win chances are learnt from; your Data check choices; and your teams, schedule, goals and picks. Nothing else is
let in: a page that goes by anything more (every other competition, or today's date) is in GOES_BY_MORE and is always worked out again. tests/test_carried.py opens every
page after a new match, carried over and worked out afresh, and they must be the same to the letter; the owner's career was gone through the same way."""

from __future__ import annotations

import hashlib
import json
from urllib.parse import parse_qs, urlsplit

from ccstats import keep as KEEP

# the pages about competitions: what they show is those competitions' matches
BY_FORMATS = {"/api/hall", "/api/stories", "/api/insights", "/api/analytics", "/api/records", "/api/rankings", "/api/statbystat", "/api/compare", "/api/teamleaders", "/api/rivalries",
              "/api/matches", "/api/matches/best"}
GOES_BY_MORE: set[tuple[str, str]] = set()         # {(page, tab)}: worked out again after every match


def _split(address: str) -> tuple[str, dict]:
    u = urlsplit(address)
    return u.path, {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}


def about(career, address: str, shown: list[str] | None) -> list[str] | None:
    """The competitions a page is about: those in its address, else the ones it showed (`shown`: its answer's "ticked"); None for a page that's never carried over."""
    page, q = _split(address)
    if (page, q.get("tab", "")) in GOES_BY_MORE:
        return None
    if page == "/api/competition":
        m = career.matches
        return sorted(set(m.section[m.event == q.get("event", "")])) or None
    if page not in BY_FORMATS:
        return None
    return q["section"].split("|") if q.get("section") else shown or None


def of(career, address: str, shown: list[str] | None, own: str) -> str | None:
    """The fingerprint of all that a page rests on (None: it's always worked out again). `own`: that of your teams, schedule, goals and picks."""
    from ccstats import local as L
    from .playerpage import _section_prints
    secs = about(career, address, shown)
    prints = _section_prints(career)
    if not secs or any(s not in prints for s in secs):
        return None
    rest = KEEP.on_career(career, ("rests_on",), lambda: repr((KEEP.lessons_print(career), career.fixes.to_json(), sorted(L._names_read.items()), KEEP._schema(career))))
    return hashlib.sha1(json.dumps([rest, own, [(s, prints[s]) for s in secs], _latest(career, secs)]).encode()).hexdigest()


def _latest(career, secs: list[str]) -> list[str]:
    """Which of the ten matches played last are in these competitions (the 🆕 beside a record set in one of them)."""
    from ccstats.records import recent_sources
    last = KEEP.on_career(career, ("latest_ten",), lambda: recent_sources(career))
    m = career.matches
    where = KEEP.on_career(career, ("section_of_source",), lambda: dict(zip(m.source.tolist(), m.section.tolist())))
    return [x for x in last if where.get(x) in set(secs)]

"""What a page of the site rests on (24 December: the speed work): the fingerprint of all of it. When a new match arrives, a page whose fingerprint is the
same as before it is carried over as it was, instead of being worked out again from the same matches: a Sheffield Shield game changes nothing on the pages about T20
Blast. (A player's page has its own: playerpage.rests_on.)

A page about some competitions rests on: every match there exactly as read, what each player there is in a side for, and the competitions their series are marked with
(playerpage._section_prints); the matches the win chances are learnt from; your Data check choices; and your teams, schedule, goals and picks. The few in BY_CHANCES rest on how
far the ratings' chances are trusted there too, which is learnt from every competition of the kind (rankings.learnt_beside), and those in BY_LATEST on which matches were played
last. Nothing else is let in.

Only the pages in CARRIED are ever carried over: the ones shown to rest on nothing more. It was shown on the owner's career (tools/deepcheck/carried_pages.py: 292 matches come
in at once in half of the competitions, every page about the other half is carried over and then worked out afresh: the same to the letter), and tests/test_carried.py does the
same with a season of made-up ones. A new page or tab is worked out again after every match until it has been through that; the reason goes in ALWAYS_AFRESH for one that looks
at more (the tests want every tab to be in one of the two)."""

from __future__ import annotations

import hashlib
import json
from urllib.parse import parse_qs, urlsplit

from ccstats import keep as KEEP

# {a page about competitions: its tabs that show those competitions' matches and nothing else ("": a page without tabs)}
CARRIED: dict[str, set[str]] = {
    "/api/hall": {"Inductions", "Player of the Match", "Batting duos", "All-round matches"},
    "/api/stories": {"Form guide", "Milestones and records", "Win when they fire", "Heroes in defeat", "Under pressure", "Quirks", "After a hundred", "Pairs", "Player of the Series",
                     "Fastest to", "Match impact", "Badges", "Batter v bowler", "Partnership breakers", "Series starters", "Settling in", "Early and late", "Debut classes"},
    "/api/insights": {"Season by season", "Breakout players", "Innings by innings", "Career arc", "First-innings lead", "Series momentum", "Rain games", "Prediction record", "Next landmark",
                      "A side up close", "A player up close"},
    "/api/analytics": {"Runs above expected", "Fair averages", "What wins games", "Luck", "Match-winners", "Style maps", "Boom or bust", "Bat or bowl first?"},
    "/api/rankings": {"", "Players", "Rankings history", "Team ratings", "Teams by runs and wickets", "The great race"},
    **{page: {""} for page in ("/api/records", "/api/compare", "/api/teamleaders", "/api/rivalries", "/api/matches/best", "/api/competition")}}
# the ones that weigh anything by the team ratings' chances (upsets and shocks, the excitement of a match, the races, the predictions)
BY_CHANCES: set[tuple[str, str]] = {("/api/competition", ""), ("/api/records", ""), ("/api/matches/best", ""), ("/api/insights", "Prediction record")}
# and the one that marks what's new (🆕: a record set in one of the ten matches played last)
BY_LATEST: set[tuple[str, str]] = {("/api/records", "")}
# {(page, tab): why it's worked out again after every match}
ALWAYS_AFRESH: dict[tuple[str, str], str] = {
    ("/api/hall", "Firsts"): "the first of everything one side did, whatever the competition",
    ("/api/insights", "Is this total enough?"): "its three totals stand beside every other competition's",
    ("/api/insights", "Score to aim for"): "a competition with few matches is told from the others of its kind",
    ("/api/insights", "Chase calculator"): "the last innings most like it are looked for in every multi-day competition",
    ("/api/insights", "The captain's handbook"): "its rules are counted over every multi-day competition",
    ("/api/insights", "Home advantage"): "every international format's home advantage stands beside the ones ticked",
    ("/api/insights", "Month by month"): "one side's season in every format it plays",
    ("/api/stories", "Upsets"): "it says how often the side rated higher has won in every competition of the kind",
    ("/api/analytics", "Is the form real?"): "what usually follows a slump is told from every competition of the kind while one has few"}


def _split(address: str) -> tuple[str, dict]:
    u = urlsplit(address)
    return u.path, {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}


def about(career, address: str, shown: list[str] | None) -> list[str] | None:
    """The competitions a page is about: those in its address, else the ones it showed (`shown`: its answer's "ticked"); None for a page that's never carried over."""
    page, q = _split(address)
    if q.get("tab", "") not in CARRIED.get(page, ()):
        return None
    if page == "/api/competition":
        m = career.matches
        return sorted(set(m.section[m.event == q.get("event", "")])) or None
    return q["section"].split("|") if q.get("section") else shown or None


def _id(x) -> bool:
    """A fingerprint of some matches, or a match's own name (keep.short, keep.ids_key)."""
    return isinstance(x, str) and ((x[:1] == "#" and len(x) == 25) or (len(x) in (12, 40) and set(x) <= HEX))


HEX = set("0123456789abcdef")


def own_answer(name: tuple, secs: list[str]) -> bool:
    """Whether an answer kept under this name is about these competitions (it says them, or their matches): the others are about the whole career, and never carried over."""
    here = set(secs)

    def says(x) -> bool:
        if isinstance(x, str):
            return x in here or _id(x) or ("|" in x and set(x.split("|")) <= here)
        return isinstance(x, (tuple, list, frozenset)) and any(says(y) for y in x)
    return any(says(x) for x in name[1:])


def of(career, address: str, shown: list[str] | None, own: str) -> str | None:
    """The fingerprint of all that a page rests on (None: it's always worked out again). `own`: that of your teams, schedule, goals and picks."""
    from ccstats import local as L
    from ccstats.rankings import learnt_beside
    from .playerpage import _section_prints
    secs, (page, q) = about(career, address, shown), _split(address)
    prints = _section_prints(career)
    if not secs or any(s not in prints for s in secs):
        return None
    this = (page, q.get("tab", ""))
    beside, latest = learnt_beside(career) if this in BY_CHANCES else {}, _latest(career, secs) if this in BY_LATEST else []
    rest = KEEP.on_career(career, ("rests_on",), lambda: repr((KEEP.lessons_print(career), career.fixes.to_json(), sorted(L._names_read.items()), KEEP._schema(career))))
    return hashlib.sha1(json.dumps([rest, own, [(s, prints[s], beside.get(s)) for s in secs], latest]).encode()).hexdigest()


def _latest(career, secs: list[str]) -> list[str]:
    """Which of the ten matches played last are in these competitions (the 🆕 beside a record set in one of them)."""
    from ccstats.records import recent_sources
    last = KEEP.on_career(career, ("latest_ten",), lambda: recent_sources(career))
    m = career.matches
    where = KEEP.on_career(career, ("section_of_source",), lambda: dict(zip(m.source.tolist(), m.section.tolist())))
    return [x for x in last if where.get(x) in set(secs)]

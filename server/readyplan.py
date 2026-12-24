"""The order the site is got ready in, and every page there is (24 December, the owner: "My team evrything related to the team I'm playing must be
loaded first all my players all domestic of the country I'm playing", and everything instant four to five minutes after opening):

1. My team, for the side you're playing as (the one of yours that played last), and the list of players.
2. Your players: your squad now, in each of their formats; the people the site suggests for your side; everyone who has played for any of your teams.
3. Every page about the side you're playing as, with every one of its tabs; then your other teams.
4. The domestic cricket of the country you're playing as: each of its competitions' pages, and every player in them.
5. Every other page, with every tab, on the formats you last picked, then on each international format, those together, and everything together.
6. The other competitions, and each one's seasons; everyone who has played for your teams again, in each of their formats, and your squad with their
   formats together.
7. In the background, once the site says ready: the pages of your last matches; Opponent preview against each of the sides your teams are about to meet or have just met, in
   every format; every competition's earlier seasons (24 December: every page opened at once, but these picks took one to four seconds the first time); and everyone else,
   most matches first.

Each step is (kind, what): what server/app.py's `_step` can do. The tabs come from the pages' own lists, so a new one can't be forgotten; and every
address says which formats it's for, so what was got ready is what opens, whatever was picked last (a player's page opens on the formats picked last
too: 24 December, only the one they had played most was got ready)."""

from __future__ import annotations

from collections import OrderedDict, deque
from itertools import product
from urllib.parse import quote, unquote

import pandas as pd

from ccstats import scouting as SCT
from ccstats.competitions import ordered as in_order

INTERNATIONALS = ("Tests", "ODIs", "T20Is")
PLAYERS = ("squad", "mine", "home", "player_in", "player")     # the kinds of step that are a player's page: (name, competitions, season)
BATCH = {"squad": 3, "mine": 4, "home": 8, "player_in": 4, "player": 8, "ask": 2, "look": 5}      # how many a helper is handed at a time (one, of everything else)
PAGES = ("ask", "look")               # the kinds that are a page of the site: its address
QUIETLY = ("look", "player")          # the kinds made in the background: the site says ready before them
LATEST = 10                           # your matches whose pages are got ready: the last ones played
OPPONENTS = (6, 3)                    # the opponents got ready in each format: for the side you're playing as, and for your other teams


def address(path: str, **q) -> str:
    """A page's address as the browser asks for it."""
    return f"/api/{path}" + "".join(f"{'&' if i else '?'}{k}={quote(str(v), safe='')}" for i, (k, v) in enumerate((k, v) for k, v in q.items() if v))


def of_team(team: str) -> list[str]:
    """Every page about one team, with every tab."""
    from . import fixturespage, plannerpage, previewpage, seasonpage, teampage
    return [*(address("team", team=team, tab=t) for t in teampage.TABS),
            *(address("fixtures", team=team, tab=t) for t in fixturespage.TABS),
            *(address("preview", mine=team, tab=t) for t in previewpage.TABS),
            *(address("planner", team=team, tab=t) for t in plannerpage.NAMES),
            *(address("season", team=team, tab=t) for t in seasonpage.TABS),
            address("teamvteam", a=team), address("teamvteam", a=team, which="any"), address("selection", team=team)]


def opponents(career, team: str, section: str, coming=(), most: int = 6) -> list[str]:
    """The sides this team is about to meet there (`coming`: (team, format, opponent) for each match in your schedule), then those it met last, each once."""
    from ccstats.records import played_order
    o = played_order(career)
    o = o[(o.section == section) & ((o.home == team) | (o.away == team))]
    if o.empty:
        return []
    met = [a if h == team else h for h, a in zip(o.home[::-1], o.away[::-1])]
    return list(dict.fromkeys([x for t, f, x in coming if t == team and f == o.format.iloc[-1] and x in met] + met))[:most]


def against(career, team: str, section: str, coming=(), most: int = 6) -> list[str]:
    """Opponent preview with each of these opponents picked, with every tab, as the page itself asks for it."""
    from . import previewpage
    where = dict(section=previewpage.INTL, format=section) if section in INTERNATIONALS else dict(section=section)
    return [address("preview", **where, mine=team, opp=o, tab=t) for o in opponents(career, team, section, coming, most) for t in previewpage.TABS]


def of_formats(section: str = "") -> list[str]:
    """Every page that opens on any formats ("Tests|ODIs", or "": the ones picked last), with every tab."""
    from . import analyticspage, insightspage, leaderspage, storiespage
    a = lambda path, **q: address(path, section=section, **q)   # noqa: E731
    return [a("statbystat"), a("statbystat", disc="Bowling"), a("records"),
            *(a("rankings", tab=t) for t in leaderspage.RANK_TABS), *(a("rankings", what=w) for w in list(leaderspage.RANK_KINDS)[1:]),
            *(a("hall", tab=t) for t in leaderspage.HALL_TABS), a("teamleaders", teams="all"), a("compare"), a("compare", disc="Bowling"),
            a("rivalries"), a("matches"), a("matches/best"),
            *(a("insights", tab=t) for t in insightspage.TABS), *(a("analytics", tab=t) for t in analyticspage.TABS),
            *(a("stories", tab=t) for t in storiespage.TABS)]


def of_nothing(events: list[str]) -> list[str]:
    """The pages that are about neither a team nor a format, with every tab."""
    from . import comppage, datacheckpage, reviewpage
    return [address("competition"), address("competition", tab=comppage.TABS[1]), address("review"), address("seriesmarks"),
            address("honours"), *(address("honours", tab=t) for t in reviewpage.HONOURS_TABS), *(address("datacheck", tab=t) for t in datacheckpage.TABS),
            address("names"), address("search"), address("styleguide"), *(address("competition", event=e) for e in events)]


def home_country(career, team: str | None) -> str:
    """The country you're playing in: a national side's own, else the one its competitions are played in ("" when there's none to say)."""
    if team is None:
        return ""
    m, s = career.matches, SCT.sections(career)
    theirs = m.section[(m.home == team) | (m.away == team)]
    if theirs.empty or (s.level.reindex(theirs.unique()) == "International").any():
        return team
    last = theirs.iloc[-1]
    return str(s.country[last] or "")


def home_competitions(career, team: str | None) -> list[str]:
    """The domestic (and franchise) competitions of the country you're playing in, in the agreed order."""
    s, country = SCT.sections(career), home_country(career, team)
    return in_order(career.matches, s.index[(s.level != "International") & (s.country == country)]) if country else []


def _squad(career, team: str) -> list[str]:
    """Your side as it is now: everyone in its latest competition's season, then everyone else who has played for it in the last twelve months (the Test side
    while it's a T20I series), most games first in each."""
    m = career.matches[(career.matches.home == team) | (career.matches.away == team)]
    if m.empty:
        return []
    last = m.sort_values("date", kind="stable").iloc[-1]
    names: dict = {}
    for ids in (m.match_id[(m.section == last.section) & (m.season == last.season)], m.match_id[m.date > last.date - pd.Timedelta(days=365)]):
        b = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team)]
        names.update(dict.fromkeys(b.groupby("player").match_id.nunique().sort_values(ascending=False, kind="stable").index))
    return list(names)


def _first_players(career) -> dict:
    """{(competition, season or ""): its top run-scorer}: every player's page there shares what theirs needs, so the first one opened in any
    competition or season is quick too (every competition's and season's in one go: 24 December, one after the other took ten seconds)."""
    m, b = career.matches, career.batting
    sec, year = m.section.tolist(), m.season.astype(str).tolist()
    at = dict(zip(m.match_id.tolist(), range(len(m))))
    rows = [at[i] for i in b.match_id.tolist()]
    runs = b.runs.groupby([pd.Series([sec[i] for i in rows], index=b.index), pd.Series([year[i] for i in rows], index=b.index), b.player]).sum()
    best = {k: x[2] for k, x in runs.groupby(level=[0, 1]).idxmax().items()}
    best.update({(k, ""): x[1] for k, x in runs.groupby(level=[0, 2]).sum().groupby(level=0).idxmax().items()})
    return best


def stages(career, mine: list[str], last: dict | None = None, coming=()) -> list[list[tuple]]:
    """Every step, in order and each once, in stages (nothing of a later stage is begun while there's something of an earlier one nobody's on). `mine`: your
    teams, the one that played last first. `last`: the formats and the season you last picked on any page ({"section": ..., "season": ...}): what every page
    opens on. `coming`: (team, format, opponent) of each match in your schedule."""
    from ccstats.myteam import sections_of
    from ccstats.records import played_order
    from . import playerpage as PP
    last = last or {}
    m = career.matches
    now = mine[0] if mine else None
    where = PP._where(career)
    out: list[list[tuple]] = []
    steps: set[tuple] = set()
    pages: set[tuple] = set()                     # the players' pages asked for so far: each once, under the first kind that asks for it

    def stage() -> None:
        out.append([])

    def add(kind: str, *whats) -> None:
        for w in whats:
            if (kind, w) not in steps:
                steps.add((kind, w))
                out[-1].append((kind, w))

    def player(kind: str, name: str, section: str = "", season: str = "") -> None:
        page = (name, *PP.picks(career, name, section, season))
        if page not in pages:
            pages.add(page)
            out[-1].append((kind, page))

    def as_it_opens(kind: str, names) -> None:    # (as every link to them opens it: on the formats and the season picked last, those of them they've played)
        for p in names:
            player(kind, p, last.get("section", ""), last.get("season", ""))

    def in_each(kind: str, names) -> None:        # (each of their formats on its own)
        for p in names:
            for s in where[p][0]:
                player(kind, p, s)

    # 1. My team
    stage()
    add("myteam", *mine[:1])
    add("ask", address("players"))
    # 2. your players
    stage()
    squads = [_squad(career, t) for t in mine]
    as_it_opens("squad", squads[0] if squads else [])
    add("inbox", None)
    stage()
    in_each("squad", squads[0] if squads else [])
    for s in squads[1:]:
        as_it_opens("squad", s)
    stage()
    add("scouting", *mine[:1])
    add("candidates", *mine[:1])
    b = career.batting[career.batting.team.isin(mine)]
    ever = list(b.groupby("player").match_id.nunique().sort_values(ascending=False, kind="stable").index)
    for t in mine[:1]:                            # (those who have played for the side you're playing as, before the ones only your other teams have had)
        ever = sorted(ever, key=lambda p, own=set(b.player[b.team == t]): p not in own)
    as_it_opens("mine", ever)
    # 3. every page about the side you're playing as, then your other teams
    stage()
    plays = {t: sections_of(career, t) for t in mine}
    if now:
        add("myteam", *((now, s) for s in plays[now]))       # (My team with each of its formats picked)
        add("ask", *of_team(now))
    for t in mine[1:]:
        stage()
        add("myteam", t, *((t, s) for s in plays[t]))
        add("scouting", t)
        add("candidates", t)
        add("ask", *of_team(t))
    # 4. the domestic cricket of the country you're playing as
    stage()
    secs = in_order(m, m.section.unique())
    home = home_competitions(career, now)
    best = _first_players(career)
    seasons: dict = {}
    for s, y in zip(m.section.tolist(), m.season.astype(str).tolist()):
        seasons.setdefault(s, set()).add(y)

    def firsts(sec: str) -> None:
        for y in ["", *sorted(seasons[sec], reverse=True)]:
            if (sec, y) in best:
                player("player_in", best[(sec, y)], sec, y)
    everyone = sorted(where, key=lambda p, n=PP._played(career): (-len(n[p]), p))      # (most matches first)
    events = m.event.value_counts()
    for s in home:
        add("ratings", s)
        add("ask", address("records", section=s))
        add("ask", *(address("competition", event=e) for e in events.index if (m.section[m.event == e] == s).any()))
        firsts(s)
        as_it_opens("home", [p for p in everyone if s in where[p][0]])
    # 5. every other page: as it opens now, then on each international format, those together, on your country's domestic competitions, and everything together
    stage()
    intl = [s for s in INTERNATIONALS if s in seasons]
    for s in intl:
        add("ratings", s)
        add("ask", address("records", section=s))
    add("ask", *of_formats(), *of_nothing([str(e) for e in events.index]))
    stage()
    for some in [*([s] for s in intl), *([intl] if len(intl) > 1 else [])]:
        add("ask", *of_formats("|".join(some)))
    stage()
    for some in [*([s] for s in home), secs]:
        add("ask", *of_formats("|".join(some)))
    # 6. every other competition and each of its seasons; your players again, in each of their formats
    stage()
    for s in [*intl, *(x for x in secs if x not in intl and x not in home)]:
        add("ratings", s)
        add("ask", address("records", section=s))
        firsts(s)
    in_each("mine", ever)
    for p in squads[0] if squads else []:         # (your squad: the internationals together, and everything they've played together)
        for some in ([s for s in intl if s in where[p][0]], list(where[p][0])):
            player("squad", p, "|".join(some))
    # 7. in the background: what you'd pick next, then everyone else
    stage()
    o = played_order(career)
    add("look", *(f"/api/match/{i}" for i in o.match_id[o.home.isin(mine) | o.away.isin(mine)][::-1][:LATEST]))
    for t in mine:
        for s in plays[t]:
            add("look", *against(career, t, s, coming, OPPONENTS[t != now]))
    stage()
    for e in events.index:
        add("look", *(address("competition", event=e, season=y) for y in sorted(set(m.season[m.event == e].astype(str)), reverse=True)))
    stage()
    as_it_opens("player", everyone)
    return [x for x in out if x]


def always(career, mine: list[str]) -> list[tuple]:
    """The steps every new match has done again, whatever it is: what the helpers begin on while the rest is being laid out. (My team as it opens is left out: the server's own; and
    Scouting's possible newcomers, whose pages are laid out with everyone's.)"""
    from ccstats.myteam import sections_of
    now = mine[:1]
    return [("ask", address("players")), ("inbox", None), *(("myteam", (t, s)) for t in now for s in sections_of(career, t)), *(("scouting", t) for t in now)]


def plan(career, mine: list[str], last: dict | None = None, coming=()) -> list[tuple]:
    """Every step in its order (`stages`)."""
    return [s for x in stages(career, mine, last, coming) for s in x]


WIDE = 8        # so many competitions together: a kind of page each for the helpers, as they share hardly any sums


def scope_of(step: tuple) -> str:
    """The competitions a step's sums are about ("Tests|ODIs"); a page about a team, or about none, is on its own. The pages about very many competitions
    together go by the kind of page as well ("Tests|ODIs|...§stories"): the stories of all 39 are made of other sums than their records (24 December: all of them were
    left to one helper, which took a minute after every match while the others had nothing to do)."""
    kind, x = step
    if kind in PLAYERS:
        return x[1]
    if kind == "look":              # (every tab with one opponent is made of much the same sums, and so are the seasons of one competition, and your last matches)
        return "matches" if x.startswith("/api/match/") else x.rsplit("&season=" if x.startswith("/api/competition") else "&tab=", 1)[0]
    if kind == "ask" and "section=" in x:
        secs = unquote(x.split("section=", 1)[1].split("&", 1)[0])
        return f"{secs}§{x.split('?', 1)[0].split('/')[2]}" if secs.count("|") >= WIDE else secs
    return x if kind == "ratings" else f"{kind} {x}"


def wide(step: tuple) -> bool:
    """Whether a page is about very many competitions together (every one of them, mostly)."""
    return scope_of(step).count("|") >= WIDE


def counts(step: tuple) -> bool:
    """Whether the site says ready only once this is done (the other opponents and everyone else's pages, the long tail, never hold it up)."""
    return step[0] not in QUIETLY


def near(step: tuple) -> bool:
    """A page of the site the server makes itself while it has helpers (the pages about every competition together keep a core busy for a minute with their sums)."""
    return step[0] in PAGES and not wide(step)


# What the server itself takes while it has helpers, the second only when nothing's left of the first, and so on: the pages you might open next; whatever else "ready" waits
# for; the background's pages (24 December: it went on to those at once, and everything was ready half a minute later than it could be). Everyone else's players are the helpers'.
BESIDE = (lambda s: near(s) and counts(s), lambda s: counts(s) and not wide(s), near)


class Queue:
    """The steps nobody has begun: stage after stage, and in each stage competition by competition, so a worker stays with the competition whose sums it has
    just made and the others take another (24 December: handed out one after the other, each of the four made the sums of all 39 competitions, and held them:
    ten gigabytes). Not safe on its own: used with a lock held."""
    JOIN = 6        # steps left on a competition from which a second worker is worth sending there

    def __init__(self, stages_: list[list[tuple]] = ()):
        self.at: dict[int, str] = {}              # {worker: the competitions it's on}
        self.been: dict[int, set] = {}            # {worker: every competition it has been on}
        self.stages: list[OrderedDict] = []
        self.fill(stages_)

    def fill(self, stages_: list[list[tuple]]) -> None:
        self.stages = []
        for steps in stages_:
            one: OrderedDict = OrderedDict()
            for s in steps:
                one.setdefault(scope_of(s), deque()).append(s)
            if one:
                self.stages.append(one)

    def __iter__(self):
        return (s for one in self.stages for q in one.values() for s in q)

    def __len__(self) -> int:
        return sum(len(q) for one in self.stages for q in one.values())

    def first(self, steps: list[tuple]) -> None:
        """These steps before all the others (one of them that stands further back is taken from there; so is everyone else's page of the same player)."""
        gone = {*steps, *(("player", x) for k, x in steps if k in PLAYERS)}
        rest = [[s for q in one.values() for s in q if s not in gone] for one in self.stages]
        self.fill([steps, *rest])

    def take(self, who: int, *rules, most: int = 0) -> list[tuple]:
        """The next steps for this worker, a few of one kind on one competition (`rules`: which steps it takes; the second only when there's nothing left for the
        first, and so on; none: any step. `most`: no more than these)."""
        others = {s for w, s in self.at.items() if w != who}
        for fits, join in product(rules or (None,), (self.JOIN, 1)):
            for one in self.stages:
                can = [k for k, q in one.items() if fits is None or fits(q[0])]
                free = [k for k in can if k not in others]
                # (what's left on a competition somebody is on is done sooner by them alone; and what's about many together stays with the one who has made
                # all their sums, as long as there's anything else to do)
                shared = [k for k in can if k in others and len(one[k]) >= join and (join == 1 or k.count("|") < WIDE)]
                if self.at.get(who) in can and (self.at[who] in free or self.at[who] in shared):
                    pick = self.at[who]
                elif free:
                    pick = min(free, key=lambda k: self._new_to(k, who))
                elif shared:
                    pick = max(shared, key=lambda k, one=one: len(one[k]))
                else:
                    continue
                q = one[pick]
                got = [q.popleft()]
                while q and q[0][0] == got[0][0] and len(got) < (most or BATCH.get(got[0][0], 1)):
                    got.append(q.popleft())
                if not q:
                    del one[pick]
                    self.stages = [x for x in self.stages if x]
                self.at[who] = pick
                self.been.setdefault(who, set()).update(pick.split("§", 1)[0].split("|"))
                return got
        self.at.pop(who, None)
        return []

    def _new_to(self, scope: str, who: int) -> int:
        """How much more this worker would have to make for these competitions than the one who has the most of it by now: the sums of a competition it has been
        on are there already, whatever stage that was in (below nothing: it's the one)."""
        secs = scope.split("§", 1)[0].split("|")
        new = {w: sum(s not in been for s in secs) for w, been in self.been.items()}
        return new.pop(who, len(secs)) - min(new.values(), default=len(secs))

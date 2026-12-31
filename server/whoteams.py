"""Team logos beside player names in every table (16 December, the owner: "whenever in records and stuff player names
are there please add their team logos"; medium, the size of the logos in the Against column, in every table).

Done once for every page as its answer is sent (server/app.py _json): any table (a dict with "cols" and "rows") with a
column of player names gets `who_col` and `who_teams`, the team each row's player played for there, which the browser
draws beside the name (web/src/kit/teams.tsx Grid). Which team, in order:
  1. a table that already names the team per row (the record books: the side in that record) keeps its own;
  2. a table with a Team column already shows that team's logo in the row: nothing is added;
  3. otherwise the team the player last played for in the competitions the page is about (the address's `section`,
     or the page's own), else his national side if he has one, else his latest team anywhere."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlsplit

PLAYER_COLUMNS = {"Player", "Batter", "Bowler", "Name", "Keeper", "Captain", "Who", "Holder"}
TEAM_COLUMNS = {"Team", "Side", "For"}
BRACKET = re.compile(r"\(([^()]+(?:\([^()]*\))?[^()]*)\)")


def lookup(career) -> dict:
    """{(player, section): team, (player, None): latest team, (player, "intl"): national side}, and every (player, section, team) there has been under ("", "played"), kept with the career. (24 December: it was kept under the
    career's place in memory, which the next career, after a name joined on Data check, could have been given again.)"""
    from ccstats.keep import on_career

    def make():
        m, b = career.matches.sort_values(["date", "match_id"], kind="stable"), career.batting
        when, sec = dict(zip(m.match_id.tolist(), range(len(m)))), m.section.tolist()
        world = (m.level == "International").tolist()
        ids, teams, players = b.match_id.tolist(), b.team.tolist(), b.player.tolist()
        at = [when.get(i, -1) for i in ids]
        out: dict = {}
        played: set = set()
        for k in sorted(range(len(at)), key=at.__getitem__):          # (match by match, the oldest first; the latest one stays)
            i = at[k]
            if i < 0:
                continue
            p, team = players[k], teams[k]
            out[(p, sec[i])] = out[(p, None)] = team
            played.add((p, sec[i], team))
            if world[i]:
                out[(p, "intl")] = team
        out[("", "played")] = played
        out[("", "teams")] = set(teams) | set(m.home) | set(m.away)
        return out
    return on_career(career, ("who_teams",), make)


def _sections(data: dict, where: str) -> list[str]:
    q = parse_qs(urlsplit(where).query)
    secs = []
    for k in ("section", "format", "event"):
        for v in q.get(k, []):
            secs += [x for x in v.split("|") if x]
    for k in ("section", "format"):
        v = data.get(k) if isinstance(data, dict) else None
        if isinstance(v, str) and v:
            secs += [x for x in v.split("|") if x]
    t = data.get("ticked") if isinstance(data, dict) else None
    if isinstance(t, list):
        secs += [x for x in t if isinstance(x, str)]
    return list(dict.fromkeys(secs))


def team_of(look: dict, name: str, secs: list[str]) -> str | None:
    """The team a player last played for in the first of these competitions they played in, else their national side,
    else their latest team. A holder that is a team is that team, and a pair said with its side ("A & B (Saurashtra), 2nd wkt") is that side's: their
    places stood empty beside the others' logos on Records broken this season (25 December)."""
    if (name, None) not in look:
        named = [name, *reversed(BRACKET.findall(name))]
        side = next((x for x in named if x in look.get(("", "teams"), ())), None)
        if side:
            return side
    for s in secs:
        t = look.get((name, s))
        if t:
            return t
    return look.get((name, "intl")) or look.get((name, None))


def _clean_name(v) -> str:
    s = str(v).replace("🆕", "").strip()
    return s


def annotate(data, career, where: str):
    """The same answer with `who_col` / `who_teams` added to every table of player names (a copy where anything is
    added; the kept answer itself is never changed)."""
    if career is None or not isinstance(data, (dict, list)):
        return data
    look = None
    # (the planner is about one side's own players: each stands under its logo, wherever they've played since; Canada's stood beside an India bowler whose name
    # one of Canada's has too, 31 December)
    side = data.get("team") if isinstance(data, dict) and urlsplit(where).path == "/api/planner" else None
    secs = _sections(data, where) if isinstance(data, dict) else []

    def walk(x, secs_here):
        nonlocal look
        if isinstance(x, list):
            new = [walk(y, secs_here) for y in x]
            return new if any(a is not b for a, b in zip(new, x)) else x
        if not isinstance(x, dict):
            return x
        local = secs_here
        if isinstance(x.get("section"), str) and x.get("section"):
            local = [s for s in x["section"].split("|") if s] + secs_here
        changed = {}
        cols, rows = x.get("cols"), x.get("rows")
        if (isinstance(cols, list) and isinstance(rows, list) and rows and "who_teams" not in x
                and not any(c in TEAM_COLUMNS for c in cols if isinstance(c, str))):
            j = next((i for i, c in enumerate(cols) if c in PLAYER_COLUMNS), None)
            if j is not None and j not in set(x.get("num") or []):
                if look is None:
                    look = lookup(career)
                teams = []
                for r in rows:
                    name = _clean_name(r[j]) if isinstance(r, list) and len(r) > j and r[j] is not None else ""
                    teams.append((side if side and any((name, s, side) in look[("", "played")] for s in local) else team_of(look, name, local)) if name else None)
                if any(teams):
                    changed.update(who_col=j, who_teams=teams)
        for k, v in x.items():
            if isinstance(v, (dict, list)):
                nv = walk(v, local)
                if nv is not v:
                    changed[k] = nv
        return {**x, **changed} if changed else x

    try:
        return walk(data, secs)
    except Exception:   # noqa: BLE001 - a logo never stops a page
        return data

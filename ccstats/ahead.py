"""What is still to come, and what to expect in it (the owner, 23 December: "All the projection and stuff uses data of the matches I have in
store for the year aswell ... Make the logics of evrything like this").

Every projection asks two things here:

* how many matches a side still has in a competition this season (`left`): the ones in its schedule (Fixtures), soonest first, each with who
  it's against and when; with none there, as many as it played last season;
* what a player brings to each of them (`rates`): their runs and wickets a match this season, mixed with their own usual (their last PAST
  matches for the side, itself settled by what others in their place in the order bring), times how often they're picked.

Tried on every past season of the owner's career, 35,806 cases a quarter, half and three quarters of the way through: the runs still to come
were missed by 212 in ODIs when they went by this season's rate and last season's number of matches, by 97 with the matches left known,
and by 76 with the player's own usual mixed in (T20Is 116, 67, 51; Tests 198, 136, 109; everything else 94, 86, 63). How strong the
opponents still to come are made no difference (within half a run in a hundred), so it isn't counted; who they are says when a landmark
comes."""

from __future__ import annotations

import math
import re

import pandas as pd

PAST = 24        # matches of the side before this season that say what a player usually brings
OWN = 12         # matches' worth of that mixed into this season's
PLACE = 8        # matches' worth of the usual for their place in the order mixed into that
SECTION = {"Test": "Tests", "ODI": "ODIs", "T20I": "T20Is"}
INNS = {"runs": "bat", "wickets": "bowl"}      # the innings each is made in
# what a player brings to a match: runs, wickets, the innings they bat and bowl in, how often they're out, the runs they give away, hundreds, five-fors
KINDS = ["runs", "wickets", "bat", "bowl", "outs", "given", "hundreds", "fivefors"]
COLS = ["section", "format", "opponent", "prep", "name", "said", "when", "year", "venue"]


# --------------------------------------------------------------------------- the matches still to come
def _named(r, last_no: dict) -> tuple[str, str]:
    """A match to come as a landmark names it: ("around", "the 2nd Test v India"), ("in", "the T20 World Cup")."""
    from .stats import ordinal
    if r.kind == "match" and r.opponent:
        fmt = {"First-class": "first-class match", "List A": "one-day match"}.get(r.format, r.format)
        return "around", f"the {ordinal(int(r.no))} {fmt} v {r.opponent}" if last_no.get(r.series, 1) > 1 else f"the {fmt} v {r.opponent}"
    name = re.sub(r"\s+\d{4}([/–-]\d\d)?$", "", str(r.series).split(" · ")[0].strip())
    name = name if name.lower().startswith("the ") else f"the {name}"
    return "in", f"{name}{f' ({r.stage})' if isinstance(r.stage, str) and r.stage else ''}"


def _section(career, team: str, r) -> str:
    """The competition a match in the schedule counts in: the format for a country; else the competition of its name; else the one these
    two last met in, or the one the side plays most in this format now ("" when it has never played the format)."""
    if r.format in SECTION:
        return SECTION[r.format]
    m = career.matches
    mine = m[((m.home == team) | (m.away == team)) & (m.format == r.format)].sort_values(["date", "match_id"])
    if mine.empty:
        return ""
    name = str(r.series).split("·")[0].strip().lower()
    for col in ("event", "section"):
        hit = mine[mine[col].str.lower().map(lambda x: bool(x) and bool(name) and (name.startswith(x) or x.startswith(name)))]
        if len(hit):
            return str(hit.section.iloc[-1])
    if r.opponent:
        met = mine[(mine.home == r.opponent) | (mine.away == r.opponent)]
        if len(met):
            return str(met.section.iloc[-1])
    now = mine[mine.date >= mine.date.max() - pd.Timedelta(days=365)]
    return str(now.section.value_counts().index[0])


def rows(career, tracked: pd.DataFrame, team: str) -> pd.DataFrame:
    """The side's matches still to come in a schedule already followed (fixtures.track), soonest first: section, format, opponent, said ("around
    the 2nd Test v India": prep and name), when (its day or the first of its month; NaT when it isn't known), year, venue. A tournament is as
    many rows as it has matches left."""
    t = tracked
    t = t[(t.team == team) & t.status.isin(["next", "to come"])] if t is not None and len(t) else pd.DataFrame()
    out = []
    last_no = t.groupby("series").no.max().to_dict() if len(t) else {}
    for r in t.sort_values(["anchor", "no"], kind="stable").itertuples() if len(t) else ():
        n = getattr(r, "games_left", 1)
        n = max(int(n), 1) if n == n and n else 1
        when_ = r.anchor if pd.notna(r.anchor) and r.anchor.year < 2200 else pd.NaT
        prep, name = _named(r, last_no)
        opp = r.opponent if isinstance(r.opponent, str) else ""
        out += [dict(section=_section(career, team, r), format=r.format, opponent=opp, prep=prep, name=name, said=f"{prep} {name}", when=when_,
                     year=when_.year if pd.notna(when_) else 0, venue=r.venue if isinstance(r.venue, str) else "")] * n
    return pd.DataFrame(out, columns=COLS)


def of(career, tracked: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """{side: its matches still to come (`rows`)} for every side in a schedule already followed."""
    return {t: rows(career, tracked, t) for t in tracked.team.unique()} if tracked is not None and len(tracked) else {}


def schedules(career, fixtures: list[dict] | None) -> dict[str, pd.DataFrame]:
    """{side: its matches still to come (`rows`)} for every side in your schedule (Fixtures)."""
    from .fixtures import tracked
    from .keep import on_career
    if not fixtures:
        return {}
    teams = tuple(dict.fromkeys(f.get("team") for f in fixtures if f.get("team")))
    return on_career(career, ("ahead", repr(fixtures)), lambda: of(career, tracked(career, fixtures, teams)))


def scheduled(ups: dict[str, pd.DataFrame] | None, section: str) -> str:
    """Every match of the schedule still to come in this competition, as text: part of the name of what's worked out from them and the competition's own matches."""
    out = []
    for team, up in sorted((ups or {}).items()):
        here = up[up.section == section] if len(up) else up
        if len(here):
            out.append((team, here.astype(str).to_dict("list")))
    return repr(out) if out else ""


SOON = pd.Timedelta(days=150)       # a league's match this long after its season's last one is next season's


def known_games(career, ups: dict[str, pd.DataFrame], event: str, season) -> list[tuple[str, str]]:
    """The games of a competition's season that a schedule of yours says are still to come, the two sides of each: what the title race has to play out
    first (a game in two of your schedules counts once). Only for the season being played: one long over has no more games, whatever is
    scheduled now."""
    m = career.matches[career.matches.event == event]
    here = m[m.season.astype(str) == str(season)]
    out: dict[tuple, int] = {}
    if len(here) and here.level.iloc[0] == "International":     # (a country's match against a named side is a series: no part of a World Cup)
        return []
    for t, up in ups.items() if len(here) and here.date.max() == m.date.max() else ():
        up = up[(up.section == here.section.iloc[0]) & (up.opponent != "") & (up.prep == "around") & (up.when.isna() | (up.when <= here.date.max() + SOON))]
        for o, n in up.opponent.value_counts().items():
            k = tuple(sorted((t, str(o))))
            out[k] = max(out.get(k, 0), int(n))
    return [k for k in sorted(out) for _ in range(out[k])]


def left(career, ups: dict[str, pd.DataFrame] | None, team: str, section: str) -> dict:
    """The matches `team` still has in this competition's latest season: n, by ("schedule" or "last season"), played, and rows (the schedule's
    own, soonest first; empty when it goes by last season)."""
    from .tables import long_over
    m = career.matches[career.matches.section == section]
    seasons = sorted(m.season.unique())
    none = dict(n=0, by="", played=0, rows=pd.DataFrame())
    if not seasons:
        return none
    cur = seasons[-1]
    of = lambda s: m[(m.season == s) & ((m.home == team) | (m.away == team))]     # noqa: E731
    now = of(cur)
    up = (ups or {}).get(team)
    up = up[up.section == section] if up is not None else pd.DataFrame()
    if len(up):
        # (a year of international cricket: the matches of that year; a league: the edition being played)
        year = re.match(r"\d{4}", str(cur))
        here = up[(up.year == int(year[0])) | (up.year == 0)] if m.level.iloc[0] == "International" and year else \
            up[up.when.isna() | (up.when <= (now.date.max() if len(now) else m.date.max()) + SOON)]
        if len(here):
            return dict(n=len(here), by="schedule", played=len(now), rows=here.reset_index(drop=True))
    # (a league the career has long left behind has no matches left to play, however many there were the season before)
    done = m.level.iloc[0] != "International" and long_over(career, m[m.season == cur])
    before = len(of(seasons[-2])) if len(seasons) > 1 and not done else 0
    return dict(n=max(before - len(now), 0), by="last season", played=len(now), rows=pd.DataFrame())


def to_come(by: str, n: int) -> str:
    """How many matches are left and how that is known, in words."""
    from .stats import counted
    return (f"{counted(n, 'match')} still to come in your schedule" if by == "schedule" else
            f"{counted(n, 'more match')} if it's as many as last season (add them in Fixtures to make it exact)")


# --------------------------------------------------------------------------- what a player brings to each of them
def _games(career, section: str) -> pd.DataFrame:
    """Every player in every side's eleven in the competition, match by match: match_id, team, player, place, and each of KINDS."""
    from .keep import on_career

    def make():
        ids = set(career.matches.match_id[career.matches.section == section])
        b = career.batting[career.batting.match_id.isin(ids)]
        from .stats import in_named_eleven
        named = in_named_eleven(career, b)            # (a side that never batted: its bowlers played, and nobody knows their places)
        b = b if named is None else b.assign(position=b.position.where(named))
        d = b.assign(did=b.did_bat.astype(bool), o=b.out.astype(bool), big=b.runs >= 100).groupby(["match_id", "team", "player"]).agg(
            place=("position", "median"), runs=("runs", "sum"), bat=("did", "sum"), outs=("o", "sum"), hundreds=("big", "sum")).reset_index()
        w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)]
        w = w.assign(five=w.wickets >= 5).groupby(["match_id", "team", "player"]).agg(
            wickets=("wickets", "sum"), bowl=("wickets", "size"), given=("runs", "sum"), fivefors=("five", "sum")).reset_index()
        d = d.merge(w, on=["match_id", "team", "player"], how="left").fillna({k: 0 for k in KINDS})
        m = career.matches[career.matches.section == section].sort_values(["date", "match_id"])
        long = pd.concat([m.assign(team=m.home), m.assign(team=m.away)])[["match_id", "team", "season"]]
        order = {x: i for i, x in enumerate(m.match_id)}
        long = long.assign(o=long.match_id.map(order)).sort_values(["team", "o"])
        long["at"] = long.groupby("team").cumcount()
        return d.merge(long[["match_id", "team", "season", "at"]], on=["match_id", "team"], how="inner")
    return on_career(career, ("ahead_games", section), make)


def rates(career, section: str) -> pd.DataFrame:
    """One row a player and side of the competition's latest season: played (the side's matches), app (theirs), picked (how often they're in the
    side), what they have so far (KINDS), what to expect of them in a match they play (runs_in …), and in each match of the side still to come
    (runs_each …: with how often they're picked)."""
    from .keep import on_career

    def make():
        d = _games(career, section)
        every = KINDS + ["matches"]
        cols = ["player", "team", "played", "app", "picked"] + every + [f"{k}_in" for k in every] + [f"{k}_each" for k in every]
        if d.empty:
            return pd.DataFrame(columns=cols)
        cur = sorted(career.matches.season[career.matches.section == section].unique())[-1]
        usual = d.assign(p=d.place.round()).groupby("p")[KINDS].mean()
        now = d[d.season == cur]
        first = now.groupby("team")["at"].min()
        played = now.groupby("team")["at"].max() - first + 1
        g = now.groupby(["team", "player"]).agg(app=("match_id", "size"), place=("place", "median"), **{k: (k, "sum") for k in KINDS}).reset_index()
        old = d[d.season != cur]
        old = old[old.team.isin(first.index)]
        old = old[old["at"] >= old.team.map(first).astype(float) - PAST]      # (an empty column of names would stay text)
        p = old.groupby(["team", "player"]).agg(papp=("match_id", "size"), **{"p" + k: (k, "sum") for k in KINDS}).reset_index()
        g = g.merge(p, on=["team", "player"], how="left").fillna({"papp": 0, **{"p" + k: 0 for k in KINDS}})
        g["played"] = g.team.map(played).astype(int)
        g["picked"] = (g.app + 0.5) / (g.played + 1)
        for k in KINDS:
            place = g.place.round().map(usual[k]).fillna(0.0)
            prior = (g["p" + k] + PLACE * place) / (g.papp + PLACE)
            g[f"{k}_in"] = (g[k] + OWN * prior) / (g.app + OWN)
            g[f"{k}_each"] = g[f"{k}_in"] * g.picked
        g["matches"], g["matches_in"], g["matches_each"] = g.app, 1.0, g.picked
        return g[cols]
    return on_career(career, ("ahead_rates", section), make)


def each_match(career, team: str, player: str, sections, what: str) -> dict[str, float]:
    """{competition: what to expect of the player (`what`: one of KINDS, or "matches") in each of the side's matches there}; one they haven't played in
    lately goes by nothing (0)."""
    out = {}
    for s in dict.fromkeys(sections):
        r = rates(career, s) if s else None
        r = r[(r.player == player) & (r.team == team)] if r is not None else None
        out[s] = float(r[f"{what}_each"].iloc[0]) if r is not None and len(r) else 0.0
    return out


def expected(career, up: pd.DataFrame, team: str, player: str, what: str) -> float:
    """What to expect of the player in all of these matches to come together (`rows`)."""
    each = each_match(career, team, player, up.section.unique(), what)
    return float(sum(each[s] for s in up.section))


def innings(career, sections, what: str) -> pd.Series:
    """{player: what to expect of them in an innings (`what`: runs or wickets)} over these competitions together: a match's worth from each, by how many
    of their side's matches they've played there in its latest season."""
    parts = []
    for s in dict.fromkeys(sections):
        r = rates(career, s)
        if len(r):
            parts.append(pd.DataFrame(dict(player=r.player, v=r[f"{what}_in"] * r.app, n=r[f"{INNS[what]}_in"] * r.app)))
    if not parts:
        return pd.Series(dtype=float)
    g = pd.concat(parts).groupby("player")[["v", "n"]].sum()
    return (g.v / g.n.where(g.n > 0)).dropna()


def reach(up: pd.DataFrame, each: dict[str, float], need: float):
    """Going through the matches to come (`rows`) at so much in each (`each_match`): (the match they get there in, how many matches that is); when that's
    beyond the schedule, (None, how many it would take at the rate of the ones scheduled, or None when nothing is to be expected)."""
    so_far = 0.0
    for i, r in enumerate(up.itertuples(), start=1):
        so_far += each.get(r.section, 0.0)
        if so_far >= need - 1e-9:
            return r, i
    usual = so_far / len(up) if len(up) else 0.0
    return None, (len(up) + math.ceil(round((need - so_far) / usual, 6))) if usual > 0 else None


def when(career, ups: dict[str, pd.DataFrame] | None, team: str, player: str, sections, what: str, need: float) -> dict | None:
    """The match in the side's schedule a player gets there in, at what's to be expected of them in each: said ("around the 2nd Test v India"), day
    (a Timestamp or NaT), games (how many of the side's matches that is), of (how many are scheduled); `said` is "" when it takes longer than
    the schedule. None with nothing scheduled."""
    up = (ups or {}).get(team)
    up = up[up.section.isin(set(sections))] if up is not None else pd.DataFrame()
    if not len(up):
        return None
    r, games = reach(up, each_match(career, team, player, up.section.unique(), what), need)
    return dict(said=r.said if r is not None else "", day=r.when if r is not None else pd.NaT, games=games, of=len(up))


def when_said(w: dict | None) -> str:
    """`when` in words: "around the 2nd Test v India (Jul 2039)", "after the 9 matches scheduled", "" with nothing scheduled."""
    from .stats import counted
    if w is None:
        return ""
    if not w["said"]:
        return "after the one match scheduled" if w["of"] == 1 else f"after the {counted(w['of'], 'match')} scheduled"
    return w["said"] + (f" ({w['day']:%b %Y})" if pd.notna(w["day"]) else "")

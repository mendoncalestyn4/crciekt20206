"""Things worth a second look on the data check page.

Nothing here changes any data. These are *suggestions*; a fix only happens
when the user confirms it, and it is then stored in the career's Fixes."""

from __future__ import annotations

import re

import pandas as pd

from .parser import resolve_candidates
from .stats import poss
from .stats import on_day


def _base(name: str) -> str:
    return re.sub(r"\s*\(\d+\)$", "", name).strip()


def _surname(name: str) -> str:
    parts = _base(name).replace("'", " ").split()
    return parts[-1].lower() if parts else ""


def uncredited(career) -> pd.DataFrame:
    """Catches and stumpings the scorecard didn't make clear (e.g. 'c Khan' with
    two Khans in the side), with the players who could have taken them and, where
    the rest of the career gives good evidence, a suggestion and the reason for it.

    The scorecard only prints a surname, so these can't be settled for certain;
    the suggestion is what the evidence points to:
      * a stumping is always the wicketkeeper, and a keeper takes far more catches
        than anyone else, so a candidate who keeps wicket for the side (has made a
        stumping for them) and didn't bowl in that innings is suggested;
      * otherwise, for a catch, the candidate who has taken clearly more of the
        side's clear catches that season.
    No suggestion is made when the evidence is even."""
    f = career.fielding[~career.fielding.resolved]
    cols = ["credit_key", "match_id", "date", "match", "innings_no", "team", "printed", "kind", "batter", "bowler",
            "candidates", "likely", "suggestion", "reason"]
    if f.empty:
        return pd.DataFrame(columns=cols)
    m = career.matches.set_index("match_id")
    xi = career.batting.groupby(["match_id", "team"]).player.apply(list)
    bowled = career.bowling.groupby(["match_id", "innings_no"]).player.apply(set)
    clear = career.fielding[career.fielding.resolved].merge(career.matches[["match_id", "section", "season"]], on="match_id")
    stumpers = clear[clear.kind == "stumped"]
    catches = clear[clear.kind == "caught"]
    rows = []
    for r in f.itertuples():
        mm = m.loc[r.match_id]
        side = list(dict.fromkeys(xi.get((r.match_id, r.team), [])))  # both innings list the same XI
        cands = resolve_candidates(r.printed, side)
        if r.kind == "caught" and r.bowler in cands and len(cands) > 1:
            cands = [c for c in cands if c != r.bowler]  # caught-and-bowled is printed "c & b"
        in_attack = bowled.get((r.match_id, r.innings_no), set())
        suggestion = reason = ""
        # the wicketkeeper: proven in this match, then this season, then ever, for this side
        st_team = stumpers[stumpers.team == r.team]
        for scope, label in ((st_team[st_team.match_id == r.match_id], "made a stumping in this match"),
                             (st_team[(st_team.section == mm.section) & (st_team.season == mm.season)],
                              f"keeps wicket for {r.team} this season (has made stumpings)"),
                             (st_team, f"keeps wicket for {r.team} (has made stumpings for them)")):
            playing = set(scope.player)
            keepers = [c for c in cands if c in playing and c not in in_attack]
            if len(keepers) == 1:
                suggestion = keepers[0]
                reason = f"{keepers[0]} {label}; " + ("only the keeper makes stumpings" if r.kind == "stumped"
                                                      else "the keeper takes the most catches")
                break
        if not suggestion and r.kind == "stumped" and len(cands) > 1:
            # a keeper doesn't bowl: whoever bowled at any point in this match isn't the stumper
            in_match = set().union(*[bowled.get((r.match_id, n), set()) for n in range(1, 5)])
            keepers = [c for c in cands if c not in in_match]
            if len(keepers) == 1:
                suggestion = keepers[0]
                reason = f"the other {r.printed} bowled in this match, and only the wicketkeeper makes stumpings"
        if not suggestion and r.kind == "caught" and len(cands) > 1:
            season = catches[(catches.team == r.team) & (catches.section == mm.section) & (catches.season == mm.season)]
            counts = season.player.value_counts()
            ranked = sorted(cands, key=lambda c: counts.get(c, 0), reverse=True)
            top, second = counts.get(ranked[0], 0), counts.get(ranked[1], 0)
            if top >= 2 and top >= 2 * max(second, 1):
                suggestion = ranked[0]
                reason = (f"{ranked[0]} has taken {top} of {poss(r.team)} clear catches this season, "
                          + ", ".join(f"{c} {counts.get(c, 0)}" for c in ranked[1:]))
        rows.append(dict(credit_key=r.credit_key, match_id=r.match_id, date=mm.date,
                         match=f"{on_day(mm.date)} · {mm.home} v {mm.away}", innings_no=r.innings_no, team=r.team,
                         printed=r.printed, kind=r.kind, batter=r.batter, bowler=r.bowler,
                         candidates=cands + [p for p in side if p not in cands], likely=cands,
                         suggestion=suggestion, reason=reason))
    return pd.DataFrame(rows, columns=cols).sort_values(["date", "match_id", "innings_no"]).reset_index(drop=True)


def merge_suggestions(career) -> pd.DataFrame:
    """Pairs of names that might be one player and wait for your click (lookalike.py: the same initial and surname,
    a missing or extra initial, near-spellings on the same team, a move between teams with the very same surname;
    never two names in the same match). The pairs sure to be one player are joined already (career.auto_joins), so they're one name by now; a pair that looks sure
    only here (a name of two players told apart since: "Z ThXkur" and "Z Thakur", whose other games were another Z Thakur's) waits for your click as well.
    Columns: keep, other, keep_matches, other_matches, teams, why, and the numbers of each."""
    from . import lookalike as LA
    p = LA.pairs(LA.from_tables(career.batting, career.bowling, career.matches), career.fixes.keep_apart)
    p = p.rename(columns={"team": "teams"})
    return p.reset_index(drop=True)


def split_suggestions(career) -> pd.DataFrame:
    """Names that turned out for two or more different teams in the same section
    and season - maybe two different players with the same name."""
    appear = pd.concat([career.batting[["match_id", "team", "player"]], career.bowling[["match_id", "team", "player"]]])
    appear = appear.drop_duplicates().merge(career.matches[["match_id", "section", "season"]], on="match_id")
    # (only the names with a second team somewhere are gone through one by one: a career has a few of them among twenty thousand seasons)
    by = ["player", "section", "season"]
    each = appear[[*by, "team"]].drop_duplicates()
    each = each[each.duplicated(by, keep=False)]
    rows = [dict(player=p, section=sec, season=season, teams=sorted(g.team)) for (p, sec, season), g in each.groupby(by)] if len(each) else []
    return pd.DataFrame(rows, columns=["player", "section", "season", "teams"])


def two_countries(career) -> pd.DataFrame:
    """Names that played for teams of two different countries (your yes of 27 November): a national side, or a
    country's domestic competitions (franchise leagues left out: overseas players are usual there). These may be two
    players printed the same way (M Khan for Pakistan and in Bangladesh's domestic cricket) or one player abroad (a
    Scot in county cricket), which the scorecards can't tell apart, so they're listed for your click and never split
    by themselves. Played for both on the same day comes first: that can't be one player. The name stays with the
    country it played most games for; each other country's teams take the name of that country's team it played most
    for ("M Khan (Rajshahi Division)"). Names you said are one player, or already kept apart, aren't listed."""
    cols = ["player", "keep", "keep_teams", "keep_games", "separate", "same_day", "why"]
    ap = pd.concat([career.batting[["match_id", "team", "player"]], career.bowling[["match_id", "team", "player"]]])
    ap = ap.drop_duplicates().merge(career.matches[["match_id", "level", "country", "date"]], on="match_id")
    home = ap.team.where(ap.level == "International", ap.country.where(ap.level == "Domestic"))
    ap = ap.assign(home=home)[home.notna() & (home != "")]
    split_already = {(x["player"], x["team"]) for x in career.fixes.splits}
    one = set(getattr(career.fixes, "one_player", []))   # (choices saved before 2 December have none)
    rows = []
    two = ap[["player", "home"]].drop_duplicates()
    ap = ap[ap.player.isin(set(two.player[two.duplicated("player", keep=False)]))]       # (everybody else has one country: most of the career)
    who: dict = {}           # {name: {country: ({team: its matches}, the days)}}
    capped: dict = {}        # {name: the national sides}
    for player, h, team, mid, day, level in zip(ap.player.tolist(), ap.home.tolist(), ap.team.tolist(), ap.match_id.tolist(), ap.date.tolist(), ap.level.tolist()):
        sides, days_ = who.setdefault(player, {}).setdefault(h, ({}, set()))
        sides.setdefault(team, set()).add(mid)
        days_.add(day)
        if level == "International":
            capped.setdefault(player, set()).add(team)
    for player in sorted(who):
        at = who[player]
        if len(at) < 2 or player in one:
            continue
        games = {h: len(set().union(*sides.values())) for h, (sides, _) in at.items()}
        order = sorted(games, key=lambda h: (-games[h], h))
        keep = order[0]
        separate = []
        for h in order[1:]:
            sides = at[h][0]
            teams = sorted(sides, key=lambda t: (-len(sides[t]), t))
            if all((player, t) in split_already for t in teams):
                continue
            separate.append(dict(country=h, teams=teams, games=int(games[h]), new_name=f"{player} ({teams[0]})"))
        if not separate:
            continue
        same_day = any(at[keep][1] & at[x["country"]][1] for x in separate)
        keep_teams = sorted(at[keep][0])
        national = capped.get(player, set())
        where = lambda h: f"for {h}" if h in national else f"in {poss(h)} domestic cricket"  # noqa: E731
        n = lambda k: f"{k} game{'s' if k != 1 else ''}"  # noqa: E731
        why = (("Played for both on the same day, which one player can't: two players. " if same_day else "")
               + f"Plays {where(keep)} ({n(int(games[keep]))}) and "
               + " and ".join(f"{where(x['country'])} ({n(x['games'])}: {', '.join(x['teams'])})" for x in separate)
               + ("." if same_day else ": two players printed the same way, or one player abroad (like a Scot in "
                  "county cricket)."))
        rows.append(dict(player=player, keep=keep, keep_teams=keep_teams, keep_games=int(games[keep]), separate=separate,
                         same_day=bool(same_day), why=why))
    d = pd.DataFrame(rows, columns=cols)
    return d.sort_values(["same_day", "player"], ascending=[False, True], kind="stable").reset_index(drop=True)


def replay_conflicts(career) -> pd.DataFrame:
    """Knockout games that can't all belong to one playthrough of a season, among
    the games still counted: two finals, or one team in two knockouts on the same
    day.  (With file times these are set aside automatically; this is for careers
    whose files came without them.)"""
    m = career.matches[career.matches.knockout]
    rows = []
    for (event, season), g in m.groupby(["event", "season"]):
        flagged = set()
        finals = g[g.stage == "Final"]
        if len(finals) > 1:
            flagged |= set(finals.match_id)
        on: dict = {}          # {a day: {a side: its knockouts}}
        for mid, day, h, a in zip(g.match_id.tolist(), g.date.tolist(), g.home.tolist(), g.away.tolist()):
            if day == day:     # (a match without a date is on no day)
                for side in (h, a):
                    on.setdefault(day, {}).setdefault(side, []).append(mid)
        flagged |= {mid for sides in on.values() for ids in sides.values() if len(ids) > 1 for mid in ids}
        if not flagged:
            continue
        for r in g[g.match_id.isin(flagged)].itertuples():
            rows.append(dict(match_id=r.match_id, group=f"{event} {season}", date=r.date, stage=r.stage,
                             home=r.home, away=r.away, result=r.result))
    return pd.DataFrame(rows, columns=["match_id", "group", "date", "stage", "home", "away", "result"])


def shared_names(career) -> pd.DataFrame:
    """One row per name that turned out for two or more teams in the same season of a
    competition, so almost certainly two different players printed the same way
    ("R Patel" at Leicestershire and at Surrey).  With the usual fix: the name stays
    with the team it played most games for, and the player at each other team gets
    the team added to the name ("R Patel (Surrey)")."""
    cols = ["player", "teams", "games", "where", "keep", "separate"]
    sp = split_suggestions(career)
    if sp.empty:
        return pd.DataFrame(columns=cols)
    appear = pd.concat([career.batting[["match_id", "team", "player"]],
                        career.bowling[["match_id", "team", "player"]]]).drop_duplicates()
    rows = []
    for player, g in sp.groupby("player", sort=True):
        teams = sorted({t for ts in g.teams for t in ts})
        mine = appear[appear.player == player]
        games = {t: int(mine[mine.team == t].match_id.nunique()) for t in teams}
        order = sorted(teams, key=lambda t: (-games[t], t))
        rows.append(dict(player=player, teams=order, games=games,
                         where=list(dict.fromkeys(f"{s} {y}" for s, y in zip(g.section, g.season))),
                         keep=order[0], separate=order[1:]))
    return pd.DataFrame(rows, columns=cols)

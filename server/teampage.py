"""The Teams page (stage 2): one team's record in one competition (and season), overall or home or away, with every
part the old site's Teams page shows, each worked out by the same engine functions with the same words. One tab
is worked out at a time (the comebacks need the win chance through every match), and each part on its own: one that
can't be worked out says why and never stops the others."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ccstats import aim as AIM
from ccstats import byinnings as BI
from ccstats import partnerships as PS
from ccstats import analysis as A
from ccstats import catalogue as CAT
from ccstats import extras as E
from ccstats import seasonal as SN
from ccstats import teamdeep as TD
from ccstats import teamlook as TL
from ccstats import teamplay as TP
from ccstats import whatfor as WF
from ccstats import whobatted as WB
from ccstats import winprob as WP
from ccstats.stats import FEW_WAYS, as_word, counted, Scope, bars_for, kind_of, ordinal, poss, signed_num, plain
from ccstats.competitions import ordered as in_order

from . import styleguide as SG
from . import teamlook as TLK
from .cache import kept
from ccstats.stats import beside_usual

TABS = ["Overview", "How they win", "Opponents and stages", "Season", "Series and Tests", "Squad", "Results", "Then and now",
        "Eras"]
BILATERAL = ("ODIs (bilateral series)", "T20Is (bilateral series)", "Tests (bilateral series)")
WORD = dict(W="won", L="lost", D="drawn", T="tied", NR="no result")


# --------------------------------------------------------------------------- small helpers, as the old site has them
def fmt(v, decimals: int) -> str:
    return plain(v, decimals)


def pct(v, decimals: int = 0) -> str:
    t = fmt(v, decimals)
    return t if t == "–" else t + "%"


def signed(v, decimals: int = 0) -> str:
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "–"
    return signed_num(v, decimals)


_n = counted    # ("1 match", "2 matches")


def say(word: str) -> str:
    return "LBW" if word.lower() == "lbw" else word[:1].upper() + word[1:]


TEAM_COLUMNS = {"Team", "Against", "Opponent", "Champions", "Runners-up", "Rivalry", "For", "Winner", "Beat"}   # columns that name teams


def table(cols, rows, num=(), hi=None, links=None, parts=None) -> dict:
    """A plain table: column names, rows of text, which columns are numbers, the rows to light up, and a match to open
    from each row (the first column links to it). Columns that name teams (by their heading) show each team's badge.
    `parts`, one per row: the numbers its average, strike rate or economy is made from when the row doesn't show them
    (web/src/howto.ts turns them into the sum shown on hover)."""
    cols = list(cols)
    return SG.clean(dict(cols=cols, rows=[list(r) for r in rows], num=sorted(num), hi=list(hi) if hi else [],
                         links=list(links) if links else [], parts=list(parts) if parts else [],
                         badges=[i for i, c in enumerate(cols) if c in TEAM_COLUMNS and i not in set(num)]))


# --------------------------------------------------------------------------- the pickers
def first_of(asked: str, secs) -> str:
    """The first of the competitions asked for ("ODIs|T20Is", as the pages where any can be ticked have it) that is among these; "" when none is.
    For the pages that plan one match, so one at a time."""
    return next((s for s in str(asked or "").split("|") if s in set(secs)), "")


def choices(career) -> dict:
    """Every competition (in the agreed order: Tests, ODIs, T20Is, franchise, domestic) with its seasons (newest first)
    and teams (A to Z, those still to play marked)."""
    def make():
        m = career.matches
        counts = m.section.value_counts()
        out = []
        for sec in in_order(m, counts.index):
            n = counts[sec]
            here = m[m.section == sec]
            teams, todo = CAT.section_teams(here, sec, here)
            out.append(dict(section=sec, matches=int(n), seasons=sorted(map(str, here.season.unique()), reverse=True),
                            teams=list(teams), todo=sorted(todo), neutral=bool(here.neutral.all())))
        return out
    return kept(career, ("team_choices",), make)


def ticked_seasons(asked: str, seasons: list[str]) -> list[str]:
    """The seasons ticked in an address ("2036|2037"; the owner, 22 December: leader lists for any seasons), in the
    page's own order and only ones there are. None ticked, or every one of several: all of them ([])."""
    want = set(str(asked or "").split("|"))
    got = [s for s in seasons if s in want]
    return [] if len(got) > 1 and len(got) == len(seasons) else got


def seasons_said(picked: list[str]) -> str:
    """The seasons ticked, as a heading says them, the earliest first: "2036", "2036 and 2037", "2031, 2033 and 2038"."""
    return SG.listed(sorted(picked))


def secs_of(section: str) -> list[str]:
    """The competitions ticked: "Tests|ODIs" (your answer of 17 November: tick any, counted together)."""
    return [x for x in str(section).split("|") if x]


def asked_of(section: str, every: list[str]) -> list[str]:
    """Those of `every` competition that were ticked, in the order the page has them."""
    asked = set(secs_of(section))
    return [s for s in every if s in asked]


def yours(career, secs: list[str], mine: list[str]) -> list[str]:
    """Those of your teams that have played in these competitions, the one that played there last first: the ones a page about them goes by, and is kept under. (24
    December: by the side of yours that had played last anywhere, a page about Tests was another page, and worked out again when it was opened, once you had played
    for your league side.)"""
    from ccstats.keep import on_career
    from ccstats.records import played_order

    def make():
        o, last = played_order(career), {}
        o = o[o.section.isin(set(secs))]
        for i, sides in enumerate(zip(o.home.tolist(), o.away.tolist())):
            last.update(dict.fromkeys(sides, i))
        return last
    last = on_career(career, ("last_played_in", tuple(sorted(secs))), make)
    return sorted((t for t in mine if t in last), key=lambda t: (-last[t], t))


def named(section: str) -> str:
    """The competitions ticked, as the page says them: "Tests + ODIs"."""
    return " + ".join(secs_of(section))


def called(career, secs: list[str], every=None) -> str:
    """The competitions ticked, inside a sentence ("the most runs in ..."): "Tests", "Tests and ODIs together", "every format
    together" (every competition there is, or all of `every`: a side's own), "5 competitions together" (too many to name)."""
    secs = list(secs)
    if len(secs) < 2:
        return "".join(secs)
    if len(secs) == (career.matches.section.nunique() if every is None else len(set(every))):
        return "every format together"
    return f"{SG.listed(secs)} together" if len(secs) <= 3 else f"{counted(len(secs), 'competition')} together"


def ids_of(career, secs: list[str], season: str = "") -> list:
    """The matches of these competitions, in one season when one is picked: the competition's own, or an April-to-March year when
    several are ticked."""
    m = career.matches
    here = m[m.section.isin(secs)]
    if season:
        here = here[(here.season.astype(str) if len(secs) == 1 else here.match_id.map(year_labels(career, secs))) == season]
    return list(here.match_id)


def year_labels(career, secs: list[str]) -> pd.Series:
    """Match id -> its April-to-March year ("2026–27"): the seasons when several competitions are ticked, a league or
    tournament whole in the year most of it is played in (as on My team)."""
    def make():
        return SN.april_of(career, secs).map(lambda y: f"{int(y)}–{str(int(y) + 1)[2:]}")
    return kept(career, ("year_labels", tuple(secs)), make)


def seasons_of(career, section: str, team: str = "") -> list[str]:
    """The seasons to pick from, newest first: the competition's own, or April-to-March years when several are ticked
    (those `team` played in, when given)."""
    secs = secs_of(section)
    m = career.matches
    mine = m[m.section.isin(secs) & ((m.home == team) | (m.away == team) if team else True)]
    if len(secs) == 1:
        return sorted(map(str, mine.season.unique()), reverse=True)
    yl = year_labels(career, secs)
    return sorted({yl[i] for i in mine.match_id if i in yl.index}, reverse=True)


def where(career, section: str, season: str, team: str, venue: str):
    """The matches picked (ids), those of them on screen (here), this team's own (tids, home or away only when asked),
    the scope for the player tables, the kind of cricket. Several competitions ticked: all their matches (one
    April-to-March year of them, when a season is picked)."""
    m = career.matches
    secs = secs_of(section)
    if len(secs) == 1:
        scope = Scope(sections=secs, seasons=[] if season in ("", "All seasons") else [season])
    else:
        sel = m[m.section.isin(secs)]
        if season not in ("", "All seasons"):
            sel = sel[sel.match_id.map(year_labels(career, secs)) == season]
        scope = Scope(sections=secs, only=tuple(sel.match_id) if season not in ("", "All seasons") else ())
    ids = scope.match_ids(m)
    here = m[m.match_id.isin(ids)]
    if venue == "all":
        tids = ids
    else:
        tids = pd.Index(here[((here.home == team) if venue == "home" else (here.away == team)) & ~here.neutral].match_id)
    scope_t = scope if venue == "all" else Scope(sections=scope.sections, seasons=scope.seasons, only=scope.only, team=team,
                                                 venue=venue)
    return ids, here, tids, scope_t, kind_of(here)


# --------------------------------------------------------------------------- the top of the page
def head(career, section: str, season: str, team: str, venue: str) -> dict:
    """The record (played, won-lost, win %, net run rate or drawn, the current run, the last five, the longest runs),
    the batting and bowling ratings, and a plain reason when there's nothing to show."""
    m = career.matches
    label = {"all": "Overall", "home": "Home", "away": "Away"}[venue]
    ids, here, tids, _, _ = where(career, section, season, team, venue)
    every, todo = _teams(career, section, here)
    when = "" if season in ("", "All seasons") else f" in {season}"
    section = named(section)
    if team in todo or team not in every:
        played = m[(m.home == team) | (m.away == team)].section.value_counts()
        return dict(none=f"{team} haven't played in {section}{when} yet. Their record here fills in after their first game"
                    + (". In this career they have played: " + ", ".join(f"{s} ({n})" for s, n in played.items()) + "."
                       if len(played) else "."), elsewhere=list(played.index[:4]))
    tbl = kept(career, ("team_table", tuple(ids), venue), lambda: A.team_table(career, ids, venue))
    if team not in set(tbl.team):
        if venue != "all" and here.neutral.all():
            return dict(none=f"{as_word(section)} matches are played at neutral venues, so there are no home or away games. "
                             "Choose Overall.", elsewhere=[])
        other = [v for v in ("Overall", "Home", "Away") if v != label]
        return dict(none=f"{team} haven't played {'at home' if venue == 'home' else 'away'} in {section}"
                         f"{'' if season in ('', 'All seasons') else ' ' + season} yet. Choose {other[0]} or {other[1]}.",
                    elsewhere=[])
    me = tbl.set_index("team").loc[team]
    limited = bool(np.isfinite(me.nrr))
    tm = A.team_matches(career, ids, team)
    if venue != "all":
        tm = tm[tm.venue == venue]
    sk = A.streaks(list(tm.outcome))
    cur = sk["current"]
    kpis = [("Played", f"{int(me.played)}"), ("Won–Lost", f"{int(me.won)}–{int(me.lost)}"), ("Win %", pct(me.win_pct))]
    kpis += [("Net run rate", signed_num(me.nrr, 2))] if limited else [("Drawn", f"{int(me.drawn)}")]
    kpis += [("Current run", f"{cur[1]} {WORD.get(cur[0], '')}" if cur[0] else "–")]
    # how it's worked out (your pick of 14 November): point at the win % for its sum
    out_ = int(me.played) - int(me.decided)          # (ties and matches without a result: neither won nor lost)
    how = {"Win %": f"{int(me.won)} won ÷ {int(me.decided)} won, lost{' or drawn' if me.drawn else ''} × 100 = {pct(me.win_pct)}"
           + (f" · {counted(out_, 'tie or no result', 'ties and no results')} left out" if out_ else "")
           + (" · only a few games: treat with care" if me.played < 5 else "")}
    out = dict(none="", kpis=[dict(k=k, v=v, **({"how": how[k]} if k in how else {})) for k, v in kpis], last5=list(sk["last5"]),
               runs=f"Longest winning run: {sk['longest_win']} · longest losing run: {sk['longest_loss']}",
               venue_note="", ratings="", limited=limited)
    if venue != "all":
        out["venue_note"] = (f"{label} games only: everything about {team} on this page counts their {f'{len(tids):,}' if len(tids) != 1 else 'only'} "
                             f"{label.lower()} game{'s' if len(tids) != 1 else ''} here: results, players, how they win, "
                             "opponents, series. The tables of every team (ratings, how teams play, discipline) and the "
                             "'every team' columns still count every game here.")
    try:
        ur = kept(career, ("unit_ratings", tuple(ids)), lambda: TD.unit_ratings(career, ids))
        if team in set(ur.team):
            u = ur.set_index("team").loc[team]
            out["ratings"] = (f"Batting rating {u.batting:.0f} ({ordinal(u.batting_rank)} of {len(ur)}) · Bowling rating "
                              f"{u.bowling:.0f} ({ordinal(u.bowling_rank)} of {len(ur)}) · 1000 = average, recent games "
                              "count most" + (", every game here. " if venue != "all" else ". ")
                              + (f"The {'batting' if u.batting < u.bowling else 'bowling'} is the weaker half." if abs(u.batting - u.bowling) >= 50 else "Well balanced."))
    except Exception as e:  # noqa: BLE001 - the ratings are one line; the record still shows
        out["ratings"] = f"Ratings couldn't be worked out ({type(e).__name__}: {e})"
    return SG.clean(out)


# --------------------------------------------------------------------------- the tabs
class _Parts:
    """Each part worked out on its own: one that fails is named in `missing` and the rest still show."""

    def __init__(self):
        self.out: dict = {"missing": {}}

    def __call__(self, name, fn):
        try:
            self.out[name] = SG.clean(fn())
        except Exception as e:  # noqa: BLE001
            self.out[name] = None
            self.out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"


def _teams(career, section: str, here) -> tuple[list[str], set[str]]:
    """Every team in the competitions ticked (those that have played and those still to play), and those still to play
    in what's on screen."""
    m = career.matches
    every, todo = set(), set()
    for s in secs_of(section):
        e, t = CAT.section_teams(m[m.section == s], s, here[here.section == s])
        every |= set(e)
        todo |= t
    played = set(here.home) | set(here.away)
    return sorted(every), todo - played


def _each(career, section: str, ids) -> list[tuple[str, pd.Index]]:
    """Several competitions ticked: each one with its matches among `ids`; one competition: none."""
    secs = secs_of(section)
    if len(secs) < 2:
        return []
    m = career.matches[career.matches.match_id.isin(set(ids))]
    return [(s, pd.Index(m[m.section == s].match_id)) for s in secs if (m.section == s).any()]


def _weighted(parts: list[tuple[pd.Series, float]]) -> pd.Series:
    """Each competition's own average, weighted by what the team's own figure is out of there, measure by measure; a competition with no
    figure for a measure leaves it out of that one."""
    parts = [(v, w) for v, w in parts if w]
    if not parts:
        return pd.Series(dtype=float)
    d = pd.DataFrame([v for v, _ in parts])
    w = np.array([w for _, w in parts], dtype=float)[:, None]
    have = d.notna().to_numpy()
    num = np.nansum(d.to_numpy(dtype=float) * w, axis=0)
    den = (w * have).sum(axis=0)
    return pd.Series(np.where(den > 0, num / np.where(den > 0, den, 1), np.nan), index=d.columns)


def overview(career, section, season, team, venue) -> dict:
    sec_key = section
    ids, here, tids, scope_t, _ = where(career, section, season, team, venue)
    tbl = kept(career, ("team_table", tuple(ids), venue), lambda: A.team_table(career, ids, venue))
    me = tbl.set_index("team").loc[team]
    limited = bool(np.isfinite(me.nrr))
    tm = A.team_matches(career, ids, team)
    if venue != "all":
        tm = tm[tm.venue == venue]
    teams, _ = _teams(career, section, here)
    each_sec = _each(career, section, ids)
    team_ids = set(tm.match_id)
    section = named(section)
    P = _Parts()

    # (every competition ticked with its own table: each side is measured against its own average side in each, then added up)
    each = each_sec or [(secs_of(sec_key)[0], ids)]
    tables = [(s_, tbl if not each_sec else kept(career, ("team_table", tuple(i), venue), lambda i=i: A.team_table(career, i, venue))) for s_, i in each]
    said = f"in {called(career, [s_ for s_, _ in each], career.matches[(career.matches.home == team) | (career.matches.away == team)].section)}" + ("" if season in ("", "All seasons") else f" in {season}")
    here_ = {"home": "at home ", "away": "away from home "}.get(venue, "") + said
    P("vs_average", lambda: TLK.average_side(career, team, tables, here_))      # 33E, F, G, H

    P("honours", lambda: TLK.honours(career, tids, team, here_))       # 21E: the honours board

    def depth():
        dep = A.batting_depth(career, tm.match_id, team)
        if not dep.runs.sum():
            return None
        # (a side away is measured against sides away, as everywhere on the page: the average team's tail made 7% of the runs, away 4%, 30 December)
        def everyones(i, sides):
            m = career.matches[career.matches.match_id.isin(set(i))]
            at = lambda t: i if venue == "all" else m[((m.home if venue == "home" else m.away) == t) & ~m.neutral.astype(bool)].match_id      # noqa: E731
            return pd.concat([A.batting_depth(career, at(t), t).assign(team=t) for t in sides])
        all_dep = kept(career, ("all_depth", tuple(ids), tuple(teams), venue), lambda: everyones(ids, teams))
        ref = all_dep.groupby("group", sort=False).share.mean()
        if each_sec:   # each competition's own average team, weighted by the runs the team made in it (its own shares are of its runs, all together)
            def usual_in(s_, i):
                there = _teams(career, s_, career.matches[career.matches.match_id.isin(set(i))])[0]
                return kept(career, ("all_depth", tuple(i), tuple(there), venue), lambda: everyones(i, there)).groupby("group", sort=False).share.mean()
            made = career.batting[career.batting.match_id.isin(team_ids) & (career.batting.team == team) & career.batting.did_bat].groupby("match_id").runs.sum()
            ref = _weighted([(usual_in(s_, i), float(made.reindex([x for x in i if x in team_ids]).sum())) for s_, i in each_sec]).reindex(ref.index)
        out = dict(rows=[dict(label=g, value=s, note=f"{counted(r, 'run')} · average team {ref.get(g, 0):.0f}%", runs=int(r),
                              ref=float(ref.get(g, 0))) for g, s, r in zip(dep.group, dep.share, dep.runs)], shows="", for_="")
        if len(dep) and dep.runs.sum():
            top_g = dep.sort_values("share", ascending=False, kind="stable").iloc[0]
            out["shows"] = (f"{top_g.share:.0f}% of {poss(team)} runs come from the {top_g.group.lower()} (the average "
                            f"team: {ref.get(top_g.group, 0):.0f}%). The tail (8–11) makes {dep.share.iloc[-1]:.0f}%.")
            out["for_"] = ("Shows how deep the batting goes: if the top order makes most of the runs, early wickets hurt "
                           "this team more than most.")
            out.update(is_=f"{poss(team)} runs by where they bat, as a share of all their runs, with the average team's.",
                       best_label="Most runs from",
                       best=f"the {top_g.group.lower()}, {top_g.share:.0f}% (the average team {ref.get(top_g.group, 0):.0f}%)")
        return out
    P("depth", depth)

    P("stands", lambda: TLK.innings(career, [i for _, i in each], team, here_, venue))      # 35E

    def openers():
        op = A.opening_partnerships(career, tm.match_id, team)
        if op.empty:
            return None
        # the average is over the stands that were broken, as in the partnerships table and a batting average (one
        # meaning per stat); an unbroken best carries a *
        op = op.assign(broken=~op.unbroken.astype(bool))
        g = op.groupby("pair").agg(stands=("runs", "size"), runs=("runs", "sum"), broken=("broken", "sum")
                                   ).sort_values("runs", ascending=False, kind="stable")
        best = op.sort_values(["runs", "unbroken"], ascending=False).drop_duplicates("pair").set_index("pair")
        rows = [[p, int(r.stands), int(r.runs), f"{r.runs / r.broken:.1f}" if r.broken else None,
                 f"{int(best.runs[p])}{'*' if best.unbroken[p] else ''}"] for p, r in g.iterrows()]
        return table(["Openers", "Inns", "Runs", "Avg", "Best"], rows, num={1, 2, 3, 4},
                     parts=[dict(runs=int(r.runs), outs=int(r.broken), inns=int(r.stands), what="stands") for _, r in g.iterrows()])
    P("openers", openers)

    def collapses():
        col = A.collapses(career, tm.match_id, team)
        if col.empty:
            return None
        return table(["Date", "Against", "Slide", "Lost", "Total"],
                     [[f"{d:%d %b %y}", a if h == team else h, f"{f} → {t}", f"{w} for {r}", tot]
                      for d, h, a, f, t, w, r, tot in zip(col.date, col.home, col.away, col.from_score, col.to_score,
                                                          col.wickets, col.runs, col.total)],
                     links=list(col.match_id) if "match_id" in col.columns else None)
    P("collapses", collapses)

    def big_stands():
        """The team's biggest partnerships here, next to the collapses."""
        bs = PS.big_stands(career, tm.match_id, team)
        if bs.empty:
            return None
        who = [x["who"] or "– (the scorecard can't tell who)" for x in WB.name_stands(career, bs)]
        return table(["Date", "Against", "Wicket", "Stand", "Batters"],
                     [[f"{d:%d %b %y}", o, ordinal(int(w)), f"{int(r)}{'*' if u else ''}", x]
                      for d, o, w, r, u, x in zip(bs.date, bs.opposition, bs.wicket, bs.runs, bs.unbroken, who)],
                     num={3}, links=list(bs.match_id))
    P("big_stands", big_stands)

    rs = SG.in_played_order(career, SG.results(career, team, tm.match_id))
    scope_words = f"{section}" + ("" if season in ("", "All seasons") else f" in {season}")

    def strength():
        """Against stronger and weaker sides, by both ratings just before each match: the wins to expect and the wins that came (34B)."""
        rows = SG.strength(career, team, rs)
        return TLK.expected(career, team, rows, here_, [s_ for s_, _ in each]) if rows else None
    P("strength", strength)

    def venues_():
        """Home, away and neutral, then country by country (or ground by ground)."""
        if not rs:
            return None
        v = SG.venues(rs, team, in_order(career.matches, list({r["section"] for r in rs})))
        unit = "country" if v["nation"] else "ground"
        v.update(shows=f"{poss(team)} record at home and away in {scope_words}, then {unit} by {unit}.",
                 for_="How much they rely on home, and where they travel well or badly.")
        v.update(is_=v["lines"]["is_"], best=v["lines"]["best"], best_label=v["lines"]["best_label"])
        return v
    P("venues", venues_)

    def streaks():
        """Every match in order, the longest runs marked, and the run they're on."""
        if not rs:
            return None
        runs = SG.runs_of([r["outcome"] for r in rs])
        w = max((r for r in runs if r["o"] == "W"), key=lambda r: (r["end"] - r["start"], -r["start"]), default=None)
        return dict(results=rs, streaks=runs,
                    is_=f"Every {team} match in {scope_words} in the order played.", best_label="Longest winning run",
                    best=SG.run_said(rs, w) if w else "No wins yet.",
                    shows=f"Every {team} match in {scope_words} in the order played, with the longest winning and losing "
                          f"runs marked, and the run they're on now.",
                    for_="Form at a glance: whether they're on a run, and how long their best and worst runs lasted.")
    P("streaks", streaks)

    def carry():
        sh = AIM.team_shares(career, tm.match_id, team)
        tr, tw = sh.attrs["team_runs"], sh.attrs["team_wickets"]
        if sh.empty or not (tr or tw):
            return None
        sh = sh.assign(load=sh.run_share + sh.wicket_share)
        top = sh[(sh.run_share >= 5) | (sh.wicket_share >= 5)].sort_values(["load", "player"], ascending=[False, True]).head(12)
        if top.empty:
            top = sh.sort_values(["load", "player"], ascending=[False, True]).head(5)
        # (a bowler's share is of the wickets, a batter's of the runs: the owner's rule of 23 December)
        job = WF.jobs(career, set(career.matches[career.matches.match_id.isin(set(tm.match_id))].section))
        g = table(["Player", "Mat", "Runs", "Share of the runs", "Wkts", "Share of the wickets"],
                  [[p, int(n)] + WF.halves(job.get(p), [int(r), pct(rs, 1)], [int(w), pct(ws, 1)], (rs, ws))
                   for p, n, r, rs, w, ws in zip(top.player, top.matches, top.runs, top.run_share, top.wickets, top.wicket_share)],
                  num={1, 2, 3, 4, 5})
        bat, bowl = sh.sort_values("runs", ascending=False, kind="stable"), sh.sort_values("wickets", ascending=False, kind="stable")
        bits = []
        if tr and len(bat) and bat.runs.iloc[0] > 0:
            three = bat.run_share.head(3).sum()
            bits.append(f"{bat.player.iloc[0]} makes {bat.run_share.iloc[0]:.0f}% of {poss(team)} runs, and the top three "
                        f"batters {three:.0f}% between them.")
        if tw and len(bowl) and bowl.wickets.iloc[0] > 0:
            bits.append(f"{bowl.player.iloc[0]} takes {bowl.wicket_share.iloc[0]:.0f}% of the wickets.")
        both = sh[(sh.run_share >= 10) & (sh.wicket_share >= 10)]
        if len(both):
            bits.append(f"{' and '.join(both.player.head(2))} {'does' if len(both) == 1 else 'do'} both: at least 10% of "
                        "the runs and of the wickets.")
        g.update(shows=" ".join(bits), for_=(f"Shows who {team} lean on. The team's runs are the runs its batters made off "
                                             f"the bat ({tr:,} here: extras are no one's) and its wickets are those its bowlers "
                                             f"took ({tw:,}), so a player's share is the same as on their own page. Players "
                                             "with 5% of either are listed, the biggest load first."))
        return g
    P("carry", carry)

    def contribution():
        """Everybody who played, by their share of the side's work; and their share of its runs off the bat and of its wickets (sorted on the page)."""
        sh = AIM.team_shares(career, tm.match_id, team)
        tr, tw = sh.attrs["team_runs"], sh.attrs["team_wickets"]
        if sh.empty or not (tr or tw):
            return None
        # the shares to one place here, once (as "Who carries the team" writes them), so the page never rounds twice
        rows = [dict(player=p, matches=int(n), runs=int(r), run_share=round(float(rs), 1), wickets=int(w),
                     wicket_share=round(float(ws), 1))
                for p, n, r, rs, w, ws in zip(sh.player, sh.matches, sh.runs, sh.run_share, sh.wickets, sh.wicket_share)]
        groups = [(i, [x for x in i if x in team_ids]) for _, i in each]
        return dict(TLK.shelves(career, groups, [s_ for s_, _ in each], team, here_), shares=rows, team_runs=int(tr), team_wickets=int(tw))      # 36F
    P("contribution", contribution)

    def usual():
        u = AIM.usual_by_wicket(career, tm.match_id, team)
        if u.empty:
            return None
        rows, gaps = [], []
        for r in u.itertuples():
            gap = float(r.usual - r.opp_usual) if pd.notna(r.opp_usual) else np.nan
            gaps.append(gap)
            rows.append([f"{ordinal(int(r.wicket))} wicket", int(r.usual), int(r.opp_usual) if pd.notna(r.opp_usual) else "–", signed(gap, 0),
                         int(r.best), int(r.worst), int(r.innings)])
        g = table(["Wicket", f"{team} usually", "Their opponents", "Difference", "Highest", "Lowest", "Inns"], rows,
                  num={1, 2, 3, 4, 5, 6})
        known = [(i, x) for i, x in enumerate(gaps) if np.isfinite(x)]
        bits = [f"{poss(team)} {ordinal(int(u.wicket.iloc[0]))} wicket usually falls at {int(u.usual.iloc[0])}"
                + (f" (their opponents': {int(u.opp_usual.iloc[0])})." if pd.notna(u.opp_usual.iloc[0]) else ".")]
        if known:
            i_lo = min(known, key=lambda k: k[1])[0]
            i_hi = max(known, key=lambda k: k[1])[0]
            if gaps[i_hi] > 0:
                bits.append(f"They're furthest ahead at the {ordinal(int(u.wicket.iloc[i_hi]))} wicket ({signed(gaps[i_hi], 0)}).")
            if gaps[i_lo] < 0:
                bits.append(f"They're furthest behind at the {ordinal(int(u.wicket.iloc[i_lo]))} wicket ({signed(gaps[i_lo], 0)}).")
        rising = [(int(r.wicket), int(r.usual)) for r in u.itertuples()]
        g["line"] = (f"In {scope_words} {team} are usually "
                     + ", ".join(f"{v}/{w}" for w, v in rising) + ("…" if rising[-1][0] < 10 else "")
                     + (" (their opponents " + ", ".join(f"{int(r.opp_usual)}/{int(r.wicket)}" for r in u.itertuples()
                                                         if pd.notna(r.opp_usual) and int(r.wicket) <= rising[-1][0]) + ")"
                        if u.opp_usual.notna().any() else ""))
        g.update(shows=" ".join(bits), for_=("Shows where the innings usually stands as each wicket falls, against the "
                                             "teams they played in the same games: the typical (middle) score, so one "
                                             "huge stand doesn't pull it about, each step from one wicket to the next counted from the innings that lost both. Only wickets that fell in at least 30% of "
                                             "their innings are listed, as far as those innings can tell."))
        return g
    P("usual", usual)

    style = kept(career, ("team_style", tuple(ids)), lambda: E.team_style(career, ids))

    def how_they_play():
        if team not in set(style.team):
            return None
        ways = [(s_, style if not each_sec else kept(career, ("team_style", tuple(i)), lambda i=i: E.team_style(career, i))) for s_, i in each]
        return dict(TLK.identity(career, team, ways, said), every=venue != "all")      # 37E, F, G
    P("how_they_play", how_they_play)

    def discipline():
        """Extras given away a match, the fewest first; several competitions: each side against the average side of each, added up by its matches there (a
        side that only plays T20s gives fewer away than one with Tests, and is no more careful for it: 24 December)."""
        if team not in set(style.team):
            return None
        each_one = lambda i: kept(career, ("discipline", tuple(i)), lambda: E.discipline(career, i))   # noqa: E731
        several = len(each) > 1
        disc = TL.against([each_one(i) for _, i in each], "extras_per_match", "matches", more=False).rename_axis("team").reset_index()
        kinds = pd.concat([each_one(i) for _, i in each]).groupby("team")[["matches", "wides", "no_balls", "byes", "leg_byes"]].sum()
        rate = lambda t, k: fmt(kinds.at[t, k] / kinds.at[t, "matches"], 1)   # noqa: E731
        disc = disc[disc.value.notna()].reset_index(drop=True) if several else disc.sort_values(["value", "team"], kind="stable").reset_index(drop=True)
        lines = dict(for_="Free runs given away. A few extras a match can be the difference in a close game.", best_label="Fewest extras",
                     is_="Extras each team gives away, as a share of what the average side of the same competitions does, fewest first: 100% is the usual." if several else
                         "Extras each team gives away per match here, fewest first.")
        if disc.empty:
            return dict(every=venue != "all", rows=[], shows="Nobody here has given an extra away yet.", share=several, best="everybody level, not one given away yet", **lines)
        d = disc.head(12)
        if team not in set(d.team):        # (your side is always there: last of the twelve, when it's lower down)
            d = pd.concat([disc.head(11), disc[disc.team == team]])
        said = (lambda r: f"{r.value / r.usual * 100:.0f}%") if several else (lambda r: f"{r.value:.1f} a match")   # noqa: E731
        me = disc.set_index("team").loc[team]
        first = disc.iloc[0]
        out = dict(every=venue != "all", share=several,
                   rows=[dict(player=r.team, team=r.team, extras=r.value / r.usual * 100 if several else r.value, place=int(r.place),
                              note=f"wides {rate(r.team, 'wides')} · no-balls {rate(r.team, 'no_balls')} · byes {rate(r.team, 'byes')} · leg byes {rate(r.team, 'leg_byes')} per match") for r in d.itertuples()],
                   shows=f"{team} give away {fmt(me.value, 1)} extras a match ({rate(team, 'wides')} wides, {rate(team, 'no_balls')} no-balls), "
                         f"{beside_usual(me.value, me.usual, f'the average of {fmt(me.usual, 1)}')}{' in the same formats' if several else ''}: {ordinal(int(me.place))} of {int(me['of'])} for discipline.",
                   **lines, best=f"{first.team}, {said(first)}" + ("" if first.team == team or me.place == 1 else f" · {team} {ordinal(int(me.place))}, {said(me)}"))
        return out
    P("discipline", discipline)

    def every_team():
        show = tbl.sort_values(["win_pct", "nrr" if limited else "rpw_for"], ascending=False)
        cols = {"team": "Team", "played": "P", "won": "W", "lost": "L", "drawn": "D", "tied": "T", "win_pct": "Win %",
                "rpw_for": "Runs/wkt", "rpw_against": "Conceded/wkt", "rr_for": "Run rate", "rr_against": "Econ"}
        several = len(tables) > 1
        if limited and not several:
            cols["nrr"] = "NRR"
        two = {"rpw_for", "rpw_against", "rr_for", "rr_against", "nrr"}
        # several competitions: a rate is each side's against the average side of each, added up (33F's steps), never runs of a Test beside runs of a T20
        fair = {k: TL.against([t for _, t in tables], k, o, m_) for k, o, m_ in TL.MEASURES if k in two} if several else {}
        cell = lambda r, c: (r[c] if c == "team" else (TLK.step(fair[c].pct[r.team]) if r.team in fair[c].index else "–") if c in fair else fmt(r[c], 2) if c in two else fmt(r[c], 0))   # noqa: E731
        out = table(list(cols.values()), [[cell(r, c) for c in cols] for _, r in show.iterrows()], num=set(range(1, len(cols))), hi=[t == team for t in show.team],
                    parts=[] if several else [dict(bruns=int(r.conceded), bballs=int(r.bowled), wkts=int(r.taken), binns=int(r.fielded))
                                              for r in show.itertuples()])
        out["title"] = f"Every team in {section}" + ("" if venue == "all" else f" · {venue.replace('all', 'overall')} "
                                                                                  "games only")
        if several:
            out["note"] = ("The last four columns: how much better (+) or worse (−) than the average side of the same competitions, each against its own and then added up; "
                           "fewer runs conceded is better.")
        return out
    P("every_team", every_team)
    return P.out


def _games(career, ids):
    return kept(career, ("tp_games", tuple(ids)), lambda: TP.games(career, ids))


def how_they_win(career, section, season, team, venue) -> dict:
    ids, here, tids, _, base_kind = where(career, section, season, team, venue)
    section_raw = section
    section = named(section)
    games_all = _games(career, ids)
    multi = TP.is_multi(games_all)
    second = "Batting second" if multi else "Chasing"
    P = _Parts()

    def bat_first():
        """Bat or bowl, format by format (38C), and the table it was before, with every way the matches ended."""
        from . import versuslook as VLK
        at = {"home": "at home ", "away": "away from home "}.get(venue, "")
        m = career.matches.set_index("match_id").section
        in_ = lambda x: [i for i in x if m.get(i) == sec]   # noqa: E731
        groups = []
        for sec in secs_of(section_raw):
            groups.append((sec, in_(tids), in_(ids)))
        return dict(VLK.toss(career, team, [g for g in groups if g[1]], f"{at}in {section}"), table=bat_table())

    def bat_table():
        _, avg_bf = kept(career, ("bat_first", tuple(ids)), lambda: TP.bat_first_table(career, ids))
        bft = kept(career, ("bat_first", tuple(tids)), lambda: TP.bat_first_table(career, tids))[0]
        if team not in set(bft.team):
            return dict(title=f"Batting first or {second.lower()}", none="No games yet.")
        r = bft.set_index("team").loc[team]
        a1, a2 = avg_bf["first"], avg_bf["second"]
        one, two = TP.records([{k: int(r[f"{w}_{k}"]) for k in ("won", "lost", "drawn", "tied", "no_result")} for w in ("bf", "ch")])
        rows = [["Batting first", f"{int(r.bf_played)}", one, pct(r.bf_win_pct), pct(a1["win_pct"])],
                [second, f"{int(r.ch_played)}", two, pct(r.ch_win_pct), pct(a2["win_pct"])]]
        # (named only from five games each way, and when it isn't level: "win more often batting first", from 1 of 3 each way, 30 December)
        ways = [int(r[f"{w}_won"] + r[f"{w}_lost"] + r[f"{w}_drawn"]) for w in ("bf", "ch")]
        better = "" if min(ways) < FEW_WAYS or pct(r.bf_win_pct) == pct(r.ch_win_pct) else "batting first" if r.bf_win_pct > r.ch_win_pct else second.lower()
        out = table(["", "Played", "Record", f"{team} win %", "Every team"], rows, num={1, 3, 4})
        out.update(title=f"Batting first or {second.lower()}", right=f"{team} against every team in {section}",
                   note=(f"{team} win more often {better}. " if better else "") + f"'Every team' is how often the side batting first (or second) "
                        f"wins in {section}." + (" Win % here counts draws as games not won." if multi else
                                                 " Ties and no-results are left out of win %."))
        return out
    P("bat_first", bat_first)

    def recipe():
        # (round 8, idea 14: the few things that change their results most, with and without)
        from ccstats import recipe as RCP
        rows = kept(career, ("recipe_t", tuple(tids), team), lambda: RCP.recipe(career, tids, team))
        title = "Their winning recipe"
        every = ""
        if not rows and season not in ("", "All seasons"):
            # one season is rarely 10 games each way: then every season of the competitions picked, and said so
            _, _, all_tids, _, _ = where(career, section_raw, "", team, venue)
            rows = kept(career, ("recipe_t", tuple(all_tids), team), lambda: RCP.recipe(career, all_tids, team))
            every = f" (every season: {season} alone has too few games)"
        if not rows:
            return dict(title=title, none=f"Fewer than {RCP.RECIPE_MIN} games each way for any ingredient yet.")
        out = table(["Ingredient", "Won with it", "Mat", "Won without", "Mat", "Difference"],
                    [[r["what"], pct(r["with_won"]), r["with_n"], pct(r["without_won"]), r["without_n"],
                      f"{signed_num(r['diff'])} pts"] for r in rows], num={1, 2, 3, 4, 5})
        out.update(title=title, right=f"{team}: what changes their results most in {section}{every}",
                   note=f"Each of {poss(team)} games here with a result (draws count as not won, ties are left out), split by whether it "
                        f"happened: biggest difference first, from {RCP.RECIPE_MIN} games each way. The par is the middle "
                        "first-innings total here; extras are counted against the usual for a side here.")
        return out
    P("recipe", recipe)

    def close():
        cg = kept(career, ("close", tuple(tids), team), lambda: TP.close_games(career, tids, team))
        one, two = TP.records([cg["close"], cg["other"]])
        out = table(["", "Record", "Win %"], [["Close games", one, pct(cg["close"]["win_pct"])],
                                              ["Other games", two, pct(cg["other"]["win_pct"])]], num={2})
        out["right"] = f"won or lost by under {bars_for(base_kind)['close_runs']} runs or by 1–2 wickets, or tied"
        g = cg["rows"]
        out["games"] = table(["Date", "Opponent", "", "Margin"], [
            [f"{r.date:%d %b %Y}", r.opponent, {"W": "Won", "L": "Lost", "T": "Tied"}.get(r.outcome, r.outcome),
             (_n(int(r.margin_runs), "run") if pd.notna(r.margin_runs) else
              _n(int(r.margin_wickets), "wkt") if pd.notna(r.margin_wickets) else "tie")]
            for r in g.sort_values("date", ascending=False, kind="stable").head(8).itertuples()],
            links=list(g.sort_values("date", ascending=False, kind="stable").head(8).match_id)) if len(g) else None
        return out
    P("close", close)

    def start():
        ss = kept(career, ("start", tuple(tids), team), lambda: TP.start_split(career, tids, team))
        sa = kept(career, ("start", tuple(ids), ""), lambda: TP.start_split(career, ids, ""))
        gb, bb_ = ss["good_bar"], ss["bad_bar"]
        named_ = (("good", f"at {gb} or more"), ("middle", f"between {bb_} and {gb - 1}"), ("bad", f"under {bb_}"))
        rows = [[label, rec, pct(ss[k]["win_pct"]), pct(sa[k]["win_pct"])] for (k, label), rec in zip(named_, TP.records([ss[k] for k, _ in named_]))]
        out = table(["First wicket fell", "Record", f"{team} win %", "Every team"], rows, num={2, 3})
        out["note"] = "Their first innings of each game. A good start is worth this much to them."
        return out
    P("start", start)

    def targets():
        tb = kept(career, ("targets", tuple(tids), team), lambda: TP.target_buckets(career, tids, team))
        ta = kept(career, ("targets", tuple(ids), ""), lambda: TP.target_buckets(career, ids, ""))
        label = "fourth-innings target" if multi else "first-innings total"
        if tb.empty:
            return dict(title=f"Chasing and defending by the size of the {label}", none="No games yet.")
        rows = []
        for r, a_ in zip(tb.itertuples(), ta.itertuples()):
            if not (r.chase_played or r.defend_played):
                continue
            rows.append([r.bucket, f"{r.chase_won}/{r.chase_played}" if r.chase_played else "–",
                         pct(r.chase_pct) if r.chase_played else "–", pct(a_.chase_pct),
                         f"{r.defend_won}/{r.defend_played}" if r.defend_played else "–",
                         pct(r.defend_pct) if r.defend_played else "–", pct(a_.defend_pct)])
        if not rows:
            return dict(title=f"Chasing and defending by the size of the {label}", none="No fourth innings yet." if multi else "No games yet.")
        out = table(["Target" if multi else "Total", "Chased (won/played)", "Win %", "Every team", "Defended (won/played)",
                     "Win %", "Every team"], rows, num={2, 3, 5, 6})
        out.update(title=f"Chasing and defending by the size of the {label}",
                   note=f"Chasing: batting last. Defending: setting the target. 'Every team' is the same for all sides in "
                        f"{section}.")
        return out
    P("targets", targets)

    def dominance():
        dm = kept(career, ("dominance", tuple(ids)), lambda: TD.dominance(career, ids))
        dm_t = dm if venue == "all" else kept(career, ("dominance", tuple(tids)), lambda: TD.dominance(career, tids))
        if team not in set(dm_t.team):
            return None
        r_ = dm_t.set_index("team").loc[team]
        b_ = bars_for(base_kind)
        out = table(["", "Thrashing", "Comfortable", "Scrape"],
                    [["Wins", int(r_.won_thrashing), int(r_.won_comfortable), int(r_.won_scrape)],
                     ["Defeats", int(r_.lost_thrashing), int(r_.lost_comfortable), int(r_.lost_scrape)]], num={1, 2, 3})
        rank_ = int(list(dm.team).index(team)) + 1 if team in set(dm.team) else None
        label = {"home": "home", "away": "away"}.get(venue, "")
        out["note"] = ((f"Thrashing: {b_['thrash_runs']}+ runs, {b_['thrash_wkts']}+ wickets or an innings. Scrape: under {b_['close_runs']} runs or 1–2 wickets. "
                        if base_kind == "multi" else
                        f"Thrashing: {b_['thrash_runs']}+ runs, or a chase with overs to spare (six wickets in hand and a quarter of the balls left, or as good as that). "
                        f"Scrape: under {b_['close_runs']} runs, 1–2 wickets, or a chase won in the last {'over' if base_kind == 't20' else '15 balls'}. ")
                       + f"Dominance index {signed_num(r_['index'])} (thrashings won minus heavy defeats, per 100 "
                       + (f"games): {rank_} of {len(dm)} here." if venue == "all" or rank_ is None else f"{label} games).")
                       + (f" Draws: {int(r_.drawn)}." if r_.drawn else "") + (f" Ties: {int(r_.tied)}." if r_.tied else ""))
        return out
    P("dominance", dominance)

    def comebacks():
        cb_all = kept(career, ("comebacks", tuple(tids)), lambda: WP.comebacks(career, tids))
        cb = cb_all[cb_all.winner == team]
        against = cb_all[cb_all.loser == team]
        out = table(["Match", "Against", "Lowest chance", "When", "Result"],
                    [[f"{r.date:%d %b %Y}", r.loser, f"{r.low:.0f}%", WP.point_words(r.at)[:1].upper() + WP.point_words(r.at)[1:],
                      r.result] for r in cb.itertuples()],
                    num={2}, links=list(cb.match_id))
        out["right"] = f"{team} wins from a losing position (their chance fell under 25%)"
        out["note"] = ((f"{counted(len(cb), 'comeback win')} for {team}" if len(cb) else f"No comeback wins yet for {team}")
                       + (f", and {counted(len(against), 'game')} they lost from a winning position" if len(against) else ", and no game lost from a winning position") + ". The chance is from the "
                       "Matches page's win-chance line: games in the same spot (innings, wickets down, lead).")
        return out
    P("comebacks", comebacks)

    def chases():
        # (your request of 1 December: how comfortably they chase, by balls to spare and wickets in hand)
        title = "Chase comfort"
        if multi:
            return dict(title=title, none="Not for cricket without an overs limit: a chase there has no balls to spare.")
        mine = kept(career, ("chase_comfort", tuple(tids)), lambda: TP.chase_comfort(career, tids))
        every = kept(career, ("chase_comfort", tuple(ids)), lambda: TP.chase_comfort(career, ids))
        if team not in set(mine.team):
            return dict(title=title, none="No winning chases yet (a chase cut short by rain isn't counted).")
        r = mine.set_index("team").loc[team]
        n = int(every.chases.sum())
        allx = dict(chases=n, spare=every.balls_spare.sum() / n, wkts=every.wickets_in_hand.sum() / n,
                    last=int(every.last_over.sum()), comfy=int(every.comfortable.sum()))
        share = lambda k, t: f"{k} ({k / t * 100:.0f}%)" if t else "–"  # noqa: E731
        rows = [["Winning chases", str(int(r.chases)), str(allx["chases"])],
                ["Balls to spare, on average", fmt(r.avg_balls_spare, 1), fmt(allx["spare"], 1)],
                ["Wickets in hand, on average", fmt(r.avg_wickets_in_hand, 1), fmt(allx["wkts"], 1)],
                ["Won in the last over", share(int(r.last_over), int(r.chases)), share(allx["last"], n)],
                [f"Won with {TP.COMFORT // 6} overs or more to spare", share(int(r.comfortable), int(r.chases)),
                 share(allx["comfy"], n)]]
        out = table(["", team, "Every team"], rows, num={1, 2})
        # who finishes them (round 8, idea 13): not out at the end of a won chase with real runs of their own
        from ccstats import stats as ST
        from ccstats.players import kind_of_ids
        kind = kind_of_ids(career, tids)
        bt = career.batting[career.batting.match_id.isin(set(tids)) & (career.batting.team == team)
                            & career.batting.did_bat]
        fin = bt[ST.finished_chase(career, bt)].player.value_counts() if kind in ST.FINISH_RUNS else None
        who = (f" Who sees their chases home (not out at the end with {ST.FINISH_RUNS[kind]} or more): "
               + ", ".join(f"{p} {n}" for p, n in fin.head(5).items()) + "." if fin is not None and len(fin) else "")
        out.update(title=title, right=f"their winning chases in {section}, against every team's",
                   note="Balls to spare: the balls an innings has (300 in a one-day game, 120 in a T20, 100 in the "
                        "Hundred) less the balls the chase took; the last over is the last 6 balls (the Hundred's last "
                        "5). A chase cut short by rain is left out: the cards don't print its shortened overs." + who)
        return out
    P("chases", chases)

    def blame():             # round 9: what was mainly behind the defeats and the wins, the batting or the bowling
        from . import round9 as R9
        one = season not in ("", "All seasons")
        return R9.bat_or_ball(career, team, secs_of(section_raw), list(tids) if one else None, f"in {season}", only=None if venue == "all" else _venue_ids(career, section_raw, team, venue))
    P("blame", blame)
    return P.out


def _venue_ids(career, section: str, team: str, venue: str) -> list[str]:
    """Every match of the team here at home (or away), in every season."""
    m = career.matches[career.matches.section.isin(secs_of(section)) & ~career.matches.neutral.astype(bool)]
    return list(m[(m.home if venue == "home" else m.away) == team].match_id)


def opponents(career, section, season, team, venue) -> dict:
    ids, here, tids, _, _ = where(career, section, season, team, venue)
    one = section if len(secs_of(section)) == 1 else ""
    P = _Parts()

    def stages():
        sr = kept(career, ("stage_record", tuple(tids), team), lambda: TP.stage_record(career, tids, team))
        met = [r for r in sr.itertuples() if r.played]
        return table(["", "Played", "Record", "Win %"], [[r.stage, int(r.played), rec, pct(r.win_pct)] for r, rec in zip(met, TP.records(met))], num={1, 3})
    P("stages", stages)

    def bounce():
        ar = kept(career, ("after_result", tuple(ids), team, venue), lambda: TP.after_result(career, ids, team, venue=venue))
        rows = [[r.after, int(r.played), rec, pct(r.win_pct)] for r, rec in zip(ar.itertuples(), TP.records(ar.itertuples()))]
        return table(["", "Played", "Record", "Win %"], rows, num={1, 3}) if rows else None
    P("bounce", bounce)

    def every_opponent():
        op = kept(career, ("opponents", tuple(tids), team), lambda: TP.opponents(career, tids, team))
        t = table(["Opponent", "Played", "Record", "Win %", "Last met"],
                  [[r.opponent, int(r.played), rec, pct(r.win_pct), f"{r.last:%d %b %Y}"] for r, rec in zip(op.itertuples(), TP.records(op.itertuples()))],
                  num={1, 3}, hi=[bool(r.favourite or r.bogey) for r in op.itertuples()])
        t["marks"] = ["⭐" if r.favourite else "👻" if r.bogey else "" for r in op.itertuples()]     # (after the name: the name alone finds the badge)
        if one:           # round 9: a favourite or a bogey side, more than luck or not (one competition: ratings are never mixed)
            from . import round9 as R9
            t["luck"] = [R9.rival_mark(career, one, team, r.opponent, bool(r.favourite)) if r.favourite or r.bogey else None for r in op.itertuples()]
        return t
    P("opponents", every_opponent)

    def fortress():
        fz = kept(career, ("fortress", tuple(ids)), lambda: TD.fortress(career, ids))
        if fz.empty:
            return dict(none="No home games here (neutral venues).")
        if not np.isfinite(fz.attrs["average"]):
            return dict(none="No home game with a result yet.")
        out = table(["Team", "Home record", "Home win %", "v average home side"],
                    [[r.team, rec, pct(r.win_pct), signed(r.vs) + (" pts" if np.isfinite(r.vs) else "")]
                     for r, rec in zip(fz.itertuples(), TP.records(fz.itertuples()))], num={2, 3}, hi=[r.team == team for r in fz.itertuples()])
        out["note"] = (f"The average home side here wins {pct(fz.attrs['average'])}. The last column is how much more to expect of them at home, in points: "
                       f"{TD.HOME_GAMES} usual home games are added to each side's own, so a few wins don't make a fortress. The strongest first; winning there is worth more.")
        return out
    P("fortress", fortress)

    def revenge():
        rv = kept(career, ("revenge", tuple(ids), team, venue), lambda: TP.revenge(career, ids, team, venue=venue))
        one, two = TP.records([rv["revenge"], rv["other"]])
        return table(["", "Record", "Win %"], [["Revenge games", one, pct(rv["revenge"]["win_pct"])],
                                              ["Every other game", two, pct(rv["other"]["win_pct"])]],
                     num={2})
    P("revenge", revenge)

    def where_map():         # round 9: how often they win in each country (or town), on a map
        from . import round9 as R9
        return R9.where_map(career, tids, team) if len(tids) else None
    P("map", where_map)
    return P.out


def season_tab(career, section, season, team, venue, race: str = "") -> dict:
    ids, here, tids, _, _ = where(career, section, season, team, venue)
    m = career.matches
    P = _Parts()

    def league_race():
        evs = here[~here.knockout & (here.home.eq(team) | here.away.eq(team))]
        options = sorted({(e, str(s_)) for e, s_ in zip(evs.event, evs.season)}, key=lambda x: (x[1], x[0]), reverse=True)
        options = [o for o in options if o[0] not in BILATERAL]
        if not options:
            return dict(options=[], picked="", none="No league games here (bilateral series have no league table).",
                        lines=[], shows="", for_="")
        labels = [f"{e} {s}" for e, s in options]
        pick = options[labels.index(race)] if race in labels else options[0]
        race_ids = m[(m.event == pick[0]) & (m.season.astype(str) == pick[1])].match_id
        rc = kept(career, ("position_race", pick), lambda: TP.position_race(career, race_ids))
        out = dict(options=labels, picked=f"{pick[0]} {pick[1]}", none="", lines=[], shows="", for_="")
        grp = rc[rc.team == team].group.iloc[-1] if (rc.team == team).any() else None
        if grp is None:
            out["none"] = "No table for this one."
            return out
        rc = rc[rc.group == grp]
        out["lines"] = [dict(team=t, points=[dict(round=int(r["round"]), position=int(r.position),
                                                  points=r.points if "points" in rc.columns else None,
                                                  played=int(r.played)) for _, r in g.sort_values("round", kind="stable").iterrows()])
                        for t, g in rc.groupby("team", sort=False)]
        mine = rc[rc.team == team].sort_values("round", kind="stable")
        out["shows"] = (f"{team} are {ordinal(int(mine.position.iloc[-1]))} of {rc.team.nunique()} after {counted(mine.played.iloc[-1], 'game')}; "
                        f"their best was {ordinal(int(mine.position.min()))} and their lowest {ordinal(int(mine.position.max()))}.")
        final = rc.sort_values("round", kind="stable").groupby("team").tail(1)
        leaders = list(final[final.position == final.position.min()].team)
        pos = int(mine.position.iloc[-1])
        out.update(is_=f"Every team's place in the {pick[0]} {pick[1]} table after each match day.", best_label="On top",
                   best=(" and ".join(leaders[:3]) if leaders else "") + (f" · {team} {ordinal(pos)}" if team not in leaders else ""))
        out["for_"] = (f"Shows how the season unfolded: when {team} climbed or slipped. Positions follow the league table "
                       "(points, then net run rate). Hover a line for points.")
        return out
    P("race", league_race)

    def halves():
        sh = kept(career, ("season_halves", tuple(tids), team), lambda: TP.season_halves(career, tids, team))
        if sh.empty:
            return None
        recs = TP.records([x for r in sh.itertuples() for x in (r.early, r.late)])
        rows = [[str(r.season), recs[2 * k], pct(r.early["win_pct"]), recs[2 * k + 1], pct(r.late["win_pct"])] for k, r in enumerate(sh.itertuples())]
        return table(["Season", "First half", "Win %", "Second half", "Win %"], rows, num={2, 4},
                     hi=[False] * (len(rows) - 1) + [True])
    P("halves", halves)
    return P.out


def series_tab(career, section, season, team, venue) -> dict:
    ids, here, tids, _, _ = where(career, section, season, team, venue)
    multi = TP.is_multi(_games(career, ids))
    has_series = bool((here.series_id.astype(object).fillna("") != "").any())
    P = _Parts()
    P.out.update(has_series=has_series, multi=bool(multi))
    if has_series:
        def first_blood():
            fb = kept(career, ("first_blood", tuple(tids), team), lambda: TP.first_blood(career, tids, team))
            fa = kept(career, ("first_blood", tuple(ids), ""), lambda: TP.first_blood(career, ids, ""))
            if fb.empty:
                return None
            every = fa.set_index("start").win_pct
            return table(["", "Series", "Won–drawn–lost", "Series won", "Every team"],
                         [[r.start, int(r.series), f"{r.won}–{r.drawn}–{r.lost}", pct(r.win_pct),
                           pct(every.get(r.start, np.nan))] for r in fb.itertuples()], num={1, 3, 4})
        P("first_blood", first_blood)

        def deciders():
            si = kept(career, ("situations", tuple(tids), team), lambda: TP.situations(career, tids, team))
            met = [r for r in si.itertuples() if r.played]
            rows = [[r.situation, int(r.played), rec, pct(r.win_pct)] for r, rec in zip(met, TP.records(met))]
            return table(["", "Played", "Record", "Win %"], rows, num={1, 3}) if rows else None
        P("deciders", deciders)
    if multi:
        def second_innings():
            si2 = kept(career, ("second_innings", tuple(ids)), lambda: TD.second_innings(career, ids))
            return table(["Team", "2nd innings", "Avg score", "Bowled out under 200", "4th-innings chases", "Won–drawn–lost"],
                         [[r.team, int(r.second_innings), fmt(r.second_avg, 0), int(r.cheap), int(r.chases),
                           f"{r.chase_won}–{r.chase_drawn}–{r.chase_lost}"] for r in si2.itertuples()],
                         num={1, 2, 3, 4}, hi=[r.team == team for r in si2.itertuples()])
        P("second_innings", second_innings)

        def follow_on():
            fo = kept(career, ("follow_on", tuple(tids), team), lambda: TP.follow_on_and_declarations(career, tids, team))
            if fo.empty:
                return None
            return table(["", "Times", "Won–drawn–lost", "Win %"],
                         [[r.situation, int(r.times), f"{r.won}–{r.drawn}–{r.lost}", pct(r.win_pct)] for r in fo.itertuples()],
                         num={1, 3})
        P("follow_on", follow_on)
    return P.out


XI_HOW = {"several": "Several competitions together: each player's runs and wickets beside what's usual in the competition they were made in, then added up; the same "
                     "measures as for each on its own.",
          "t20": "Batters on average × strike rate, a finisher (batting 5–7) on runs per innings × strike rate, bowlers on "
                 "wickets (16 points each, 20 more for four or more in an innings) plus runs kept below the section's economy.",
          "one": "Batters on average × strike rate; bowlers on wickets (16 points each, 20 more for four or more in an "
                 "innings) plus runs kept below the section's economy.",
          "multi": "Batters on average; bowlers on wickets, worth more the lower their average and strike rate against the "
                   "section's (three times as much at most), plus 2 for each five-for."}


def squad_tab(career, section, season, team, venue) -> dict:
    ids, here, tids, _, _ = where(career, section, season, team, venue)
    raw, section = section, named(section)
    P = _Parts()

    def xray():              # round 9: every job in the side against every other side's, the formats ticked together
        from . import round9 as R9
        return [R9.xray(career, team, secs_of(raw), None if season in ("", "All seasons") else [season])]
    P("xray", xray)

    def best_xi():
        xi = kept(career, ("best_xi", tuple(tids), team), lambda: SN.best_xi(career, tids, team))
        title = (f"{'All-time' if season in ('', 'All seasons') else season} XI · {team} in {section}"
                 + (f" · {venue} games" if venue != "all" else ""))
        if xi.empty:
            return dict(title=title, none="Not enough games yet to pick an XI.")
        out = table(["", "Role", "Player", "Why"], [[i + 1, r.slot, r.player, r.why] for i, r in enumerate(xi.itertuples())],
                    num={0})
        out.update(title=title, note=f"Picked by role: 2 openers, the middle order, a wicketkeeper, an all-rounder "
                   f"(bats in the top 8; runs per innings × bowling) and 4 bowlers. {XI_HOW[xi.attrs.get('kind', 't20')]} "
                   f"Needs {xi.attrs.get('need', 2)}+ games here. 'Best available': not enough players in that role, so the "
                   "best of the rest.")
        return out
    P("best_xi", best_xi)

    def changes():
        sc = kept(career, ("squad_changes", tuple(tids), team), lambda: TD.squad_changes(career, tids, team))
        intl = bool(sc.attrs.get("international", False))
        job = WF.jobs(career, set(career.matches[career.matches.match_id.isin(set(tids))].section))
        unit = "series" if intl else "season"
        out = dict(right="series to series" if intl else "season to season", steps=[],
                   none=f"Only one {unit} so far: nothing to compare yet." if sc.empty else "",
                   note=f"In: their figures in the new {unit}. Out: their figures in the last one they played.")
        # (the latest first: that's the one to look at; the page shows the first three, the rest one click away)
        # (one by one: two series against the same side in one month have the same name)
        for (_, a_, b_), g_ in (reversed(list(sc.groupby(["step", "from", "to"], sort=False))) if len(sc) else []):
            def rows(g):
                return [[r.player, int(r.games)] + WF.halves(job.get(r.player), [int(r.runs)], [int(r.wickets)]) for r in g.itertuples()]
            ins, outs = g_[g_.change == "in"], g_[g_.change == "out"]
            out["steps"].append(dict(title=f"{a_} → {b_}",
                                     ins=table(["Player", "Mat", "Runs", "Wkts"], rows(ins), num={1, 2, 3}),
                                     outs=table(["Player", "Mat", "Runs", "Wkts"], rows(outs), num={1, 2, 3})))
        return out
    P("changes", changes)

    # 15 Dec, the owner: each player batting and bowling first or second (Tests: the 1st to the 4th innings), and the
    # batting position they do best at
    kinds = {kind_of(here[here.section == s_]) for s_ in here.section.unique()}
    kind = next(iter(kinds)) if len(kinds) == 1 else None

    def made():             # (batters by their batting, bowlers by their bowling)
        def make():
            secs = list(here.section.unique())
            return tuple(WF.only(career, secs, side, d) for side, d in zip(("bat", "bowl"), BI.squad(career, ids, team, kind, tids)))
        return kept(career, ("squad_innings", tuple(ids), tuple(tids), team, kind), make)

    four = kind == "multi"
    nums = [1, 2, 3, 4] if four else [1, 2]
    mixed = "Tick formats of one kind for this (Tests and first-class apart from one-day and T20 cricket): their innings aren't the same thing."

    def head_(n, bowl):
        return f"{ordinal(n)} inns" if four else f"{'Bowl' if bowl else 'Bat'} {'1st' if n == 1 else '2nd'}"

    def best_said(name):
        return name if isinstance(name, str) else "–"   # (no best yet: a column with a name nowhere holds it as NaN, found on the owner's save)

    def bat_innings():
        title = f"Batting innings by innings · {team}"
        if kind is None:
            return dict(title=title, none=mixed)
        bat, _ = made()
        if bat.empty:
            return dict(title=title, none="Nobody has batted for them here yet.")
        cols = ["Player", "Usual spot", "Best spot", "Inns"]
        for n in nums:
            cols += [f"{head_(n, False)} avg"] + ([] if four else [f"{head_(n, False)} SR"])
        cols += ["Best innings"]
        rows = []
        for r in bat.itertuples():
            row = [r.player, f"No. {int(r.usual_position)}" if pd.notna(r.usual_position) else "–",
                   f"No. {int(r.best_position)}" if pd.notna(r.best_position) else "–", int(r.innings)]   # (never "No. 7.0")
            for n in nums:
                row.append(_f(getattr(r, f"avg{n}"), 1) if getattr(r, f"inns{n}") else "–")
                if not four:
                    row.append(_f(getattr(r, f"sr{n}"), 1) if getattr(r, f"inns{n}") else "–")
            rows.append(row + [best_said(r.best)])
        out = table(cols, rows, num=set(range(3, len(cols) - 1)))
        out.update(title=title, note=(
            "Their average (and strike rate in one-day and T20 cricket) in each innings of the match. Usual spot: where "
            "they batted most; best spot: where they do best against the average batter at that spot (from 2 innings "
            f"there). Best innings: where they do best against the usual for that innings and their place in the order, named once they have "
            f"{BI.SMALL} innings or more in two of them and it's more than {BI.SAME}% better than the weakest, settled as everywhere on the site so one big score doesn't decide it."))
        return out
    P("by_innings_bat", bat_innings)

    def bowl_innings():
        title = f"Bowling innings by innings · {team}"
        if kind is None:
            return dict(title=title, none=mixed)
        _, bowl = made()
        if bowl.empty:
            return dict(title=title, none="Nobody has bowled for them here yet.")
        cols = ["Player", "Inns", "Wkts"]
        for n in nums:
            cols += [f"{head_(n, True)} avg"] + ([] if four else [f"{head_(n, True)} econ"])
        cols += ["Best innings"]
        rows = []
        for r in bowl.itertuples():
            row = [r.player, int(r.innings), int(r.wickets)]
            for n in nums:
                row.append(_f(getattr(r, f"avg{n}"), 1) if getattr(r, f"inns{n}") else "–")
                if not four:
                    row.append(_f(getattr(r, f"econ{n}"), 2) if getattr(r, f"inns{n}") else "–")
            rows.append(row + [best_said(r.best)])
        out = table(cols, rows, num=set(range(1, len(cols) - 1)))
        out.update(title=title, note=(
            "Their bowling average (and economy in one-day and T20 cricket) in each innings of the match. Best innings: "
            "where they do best against the usual for that innings (economy in T20 cricket, average otherwise), named "
            f"once they have {BI.SMALL} innings or more in two of them and it's more than {BI.SAME}% better than the weakest, settled so one big haul doesn't decide it."))
        return out
    P("by_innings_bowl", bowl_innings)
    return P.out


def results_tab(career, section, season, team, venue) -> dict:
    ids, here, tids, _, _ = where(career, section, season, team, venue)
    games_all = _games(career, ids)
    second = "Batted second" if TP.is_multi(games_all) else "Chased"
    P = _Parts()

    def results():
        tm = A.team_matches(career, ids, team)
        if venue != "all":
            tm = tm[tm.venue == venue]
        res = tm.sort_values("date", ascending=False, kind="stable")
        bf = games_all[games_all.team == team].set_index("match_id").batted_first
        stage = bool(res.stage.astype(bool).any())
        cols = ["Date", "Opponent", "Venue"] + (["Stage"] if stage else []) + ["Batted", "Result", ""]
        rows = [[f"{r.date:%d %b %Y}", r.opponent, say(r.venue)] + ([r.stage] if stage else [])
                + ["Batted first" if bf.get(r.match_id, False) else second, r.result, r.outcome] for r in res.itertuples()]
        return table(cols, rows, links=list(res.match_id))
    P("results", results)
    return P.out


# --------------------------------------------------------------------------- then and now, eras (stage 5)
def _f(v, d=1) -> str:
    return "–" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:.{d}f}"


def then_now_tab(career, section, season, team, venue) -> dict:
    """Then and now (your answers of 26 November): the team's latest season in each ticked competition beside 1, 3 and
    5 seasons earlier (those the career has), side by side. Every season of the competition, whatever is picked above."""
    from ccstats import thenandnow as TN
    P = _Parts()
    blocks = []
    for sec in secs_of(section):
        comps = []
        for k, _, _ in TN.choices(career, sec, team):
            c = TN.compare(career, sec, team, k)
            a, b = c["then"], c["now"]
            said = TP.records([a, b])          # (won–drawn–lost as on every page: "0–1–1" here was no wins, one defeat and a draw, until 30 December)
            better = lambda x, y, low=False: (None if x is None or y is None or abs(x - y) < 1e-9   # noqa: E731
                                              else ("now" if (y < x) == low else "then"))
            rows = [("Matches", str(a["matches"]), str(b["matches"]), None),
                    ("Won–drawn–lost" if a["drawn"] or b["drawn"] else "Won–lost", said[0], said[1], None),
                    ("Win %", _f(a["win_pct"], 0), _f(b["win_pct"], 0), better(a["win_pct"], b["win_pct"])),
                    ("Runs per wicket batting", _f(a["bat_avg"]), _f(b["bat_avg"]), better(a["bat_avg"], b["bat_avg"])),
                    ("Run rate batting", _f(a["bat_rate"], 2), _f(b["bat_rate"], 2), better(a["bat_rate"], b["bat_rate"])),
                    ("Highest total", _f(a["highest"], 0), _f(b["highest"], 0), None),
                    ("Hundreds", str(a["hundreds"]), str(b["hundreds"]), None),
                    ("Fifties", str(a["fifties"]), str(b["fifties"]), None),
                    ("Runs per wicket bowling", _f(a["bowl_avg"]), _f(b["bowl_avg"]), better(a["bowl_avg"], b["bowl_avg"], low=True)),
                    ("Run rate against", _f(a["bowl_rate"], 2), _f(b["bowl_rate"], 2), better(a["bowl_rate"], b["bowl_rate"], low=True)),
                    ("Five-wicket hauls", str(a["five_fors"]), str(b["five_fors"]), None)]
            top = lambda x, unit: ", ".join(f"{p} {v:,}" for p, v in x) or "–"   # noqa: E731
            rows += [("Most runs", top(a["top_runs"], "runs"), top(b["top_runs"], "runs"), None),
                     ("Most wickets", top(a["top_wkts"], "wkts"), top(b["top_wkts"], "wkts"), None)]
            comps.append(dict(ago=k, label=f"{k} season{'s' if k != 1 else ''} ago", then=a["season"], now=b["season"],
                              rows=[dict(what=w, then=x, now=y, better=bt) for w, x, y, bt in rows
                                    if not (x == "–" and y == "–")],          # (no balls counted: no run rate)
                              came_in=[dict(player=p, games=g) for p, g in c["came_in"]],
                              went_out=[dict(player=p, games=g) for p, g in c["went_out"]],
                              stayed=[dict(player=p, then=g1, now=g2) for p, g1, g2 in c["stayed"]]))
        blocks.append(dict(section=sec, comps=comps,
                           none="" if comps else f"{team} has only one season of {sec} so far: nothing to set beside it yet."))
    P("then_now", lambda: dict(blocks=blocks, note=(
        "Every season of the competition, whatever season is picked above. The latest season may still be under way, so its "
        "counts can be lower. ✓ marks the better of the two on rates and percentages (for bowling, fewer runs is better). "
        "Came in: played in the latest season but not the earlier one; went out: the other way round (games played).")))
    return P.out


def eras_tab(career, section, season, team, venue) -> dict:
    """Your eras (your answers of 26 November): the team's stretches of 2+ seasons near the top of the ratings in each
    ticked competition (ratings never mix formats), with their results and key players, and every season's finish."""
    from ccstats import eras as ER
    P = _Parts()
    blocks = []
    for sec in secs_of(section):
        ranks = kept(career, ("era_ranks", sec), lambda: ER.season_ranks(career, sec))
        mine = ranks[ranks.team == team]
        found = ER.eras(career, sec, team, ranks)
        m = career.matches
        g = m[(m.section == sec) & ((m.home == team) | (m.away == team)) & (m.result_type != "no result")]
        for e in found:
            outside = g[~g.season.astype(str).isin(e["seasons"]) & (g.result_type != "tie")]
            e["outside"] = (f"{(outside.winner == team).mean() * 100:.0f}% in their other seasons here ({counted(len(outside), 'game')})"
                            if len(outside) else "")
        top = ER.top_of(int(ranks.teams.max())) if len(ranks) else ER.TOP
        blocks.append(dict(
            section=sec, eras=found,
            seasons=table(["Season", "Rating at the end", "Finished", "Near the top"],
                          [[str(r.season), f"{r.rating:.0f}", f"{ordinal(int(r.rank))} of {int(r.teams)}", "✓" if r.top else ""]
                           for r in mine.sort_values("season", ascending=False, kind="stable").itertuples()], num={1}),
            none=("" if found else
                  f"No era yet: {team} haven't finished {ER.MIN_SEASONS} seasons in a row in the top {top} of the team "
                  f"ratings in {sec}." if len(mine) else f"{team} haven't played {sec} yet.")))
    P("eras", lambda: dict(blocks=blocks, note=(
        f"An era is {ER.MIN_SEASONS} or more of the team's seasons in a row finished near the top of the team ratings "
        f"(the top {ER.TOP}, or the top sixth when more than 12 teams played that season), ranked by each team's rating at "
        "the end of the season. A season the team didn't play here doesn't break an era. Key players: the most runs and "
        "wickets for the team in those seasons. Every season of the competition and every ground, whatever is picked above.")))
    return P.out


TAB_FN = {"Overview": overview, "How they win": how_they_win, "Opponents and stages": opponents, "Series and Tests": series_tab,
          "Squad": squad_tab, "Results": results_tab, "Then and now": then_now_tab, "Eras": eras_tab}


def page(career, section: str, season: str, team: str, venue: str, tab: str, race: str = "") -> dict:
    """The pickers, the top of the page and one tab."""
    tab = tab if tab in TABS else "Overview"
    section = "|".join(in_order(career.matches, secs_of(section)))   # the agreed order: Tests, ODIs, T20Is, leagues...
    venue = venue if venue in ("all", "home", "away") else "all"
    season = season or "All seasons"
    top = kept(career, ("team_head", section, season, team, venue), lambda: head(career, section, season, team, venue))
    out = dict(section=section, ticked=secs_of(section), name=named(section), seasons=seasons_of(career, section),
               season=season, team=team, venue=venue, tab=tab, tabs=TABS, head=top, body=None)
    if not top.get("none"):
        if tab == "Season":
            out["body"] = kept(career, ("team_tab", section, season, team, venue, tab, race),
                               lambda: season_tab(career, section, season, team, venue, race))
        else:
            out["body"] = kept(career, ("team_tab", section, season, team, venue, tab),
                               lambda: TAB_FN[tab](career, section, season, team, venue))
    return out

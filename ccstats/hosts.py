"""Who hosted a tournament with no home side (the owner's request of 18 December: "while world cups are neutral they
have a home ground ... where they are hosted"): World Cups, the Champions Trophy, the World Test Championship final,
the Asia Cup. A scorecard can't say where a game was played, so the site has called every such game neutral; the
owner picks the host country (up to three co-hosts), in Fixtures → Add matches for one to come or on the tournament's
own page for one played, and it's kept with the career (CareerSettings.hosts, {"competition|year": [countries]}).

With the hosts known (with_hosts, applied whenever the career is opened, like the schedule's neutral series):
- a host's games count as home for them and away for their opponents: every home and away record, home advantage,
  the toss, the score to aim for and the average where the match is follow by themselves;
- every game of the tournament carries where it was played (matches.hosted_in, "South Africa" or "South Africa &
  Zimbabwe"): a game between two other sides is still neutral, but it was played in the hosts' conditions, so the
  records by country (moments.host_of: the player page's country by country, who travels well) count it there."""

from __future__ import annotations

import pandas as pd

from .keep import copy_with
from .stats import counted, win_pct

HOSTS_MAX = 3


def key(competition: str, year) -> str:
    """The key a tournament's hosts are kept under: its name and the year it started."""
    return f"{competition}|{int(year)}"


def clean(hosts) -> list[str]:
    """Up to HOSTS_MAX different country names, in the order picked (empty picks left out)."""
    out: list[str] = []
    for h in hosts or []:
        h = str(h).strip()
        if h and h not in out:
            out.append(h)
    return out[:HOSTS_MAX]


def hostable(career) -> pd.DataFrame:
    """Every tournament in the career that's played with no home side (an international tournament whose scorecards
    call every game neutral), one row per edition: competition, season, year (it started), start, end, games, teams
    (the countries in it, most games first). The career as read: before any hosts are applied."""
    from .tables import BILATERAL
    base = getattr(career, "_hosts_base", career)
    m = base.matches
    t = m[(m.level == "International") & ~m.competition.isin(BILATERAL)]
    cols = ["competition", "season", "year", "start", "end", "games", "teams"]
    rows = []
    for (comp, season), g in t.groupby(["competition", "season"], sort=False):
        if not g.neutral.astype(bool).all():
            continue
        teams = pd.concat([g.home, g.away]).value_counts()
        rows.append(dict(competition=comp, season=str(season), year=int(g.date.min().year), start=g.date.min(),
                         end=g.date.max(), games=len(g), teams=list(teams.index)))
    return pd.DataFrame(rows, columns=cols).sort_values("start", ascending=False, kind="stable").reset_index(drop=True)


def edition_of(career, competition: str, season: str) -> dict | None:
    """The tournament edition (a row of hostable) for a competition and season, or None when it has a home side."""
    h = hostable(career)
    x = h[(h.competition == competition) & (h.season == str(season))]
    return x.iloc[0].to_dict() if len(x) else None


def with_hosts(career, hosts: dict):
    """A copy of the career where each tournament with its hosts picked is played there: the hosts' games at home
    (the host named first), every game of it with matches.hosted_in. The same career when no hosts apply."""
    if not hosts:
        return career
    picked = {k: clean(v) for k, v in hosts.items() if clean(v)}
    if not picked:
        return career
    eds = hostable(career)
    todo = []
    for r in eds.itertuples():
        h = picked.get(key(r.competition, r.year))
        if h:
            todo.append((r.competition, r.season, h))
    if not todo:
        return career
    m = career.matches.copy()
    m["hosted_in"] = ""
    changed: set[str] = set()
    season = m.season.astype(str)
    for comp, s, h in todo:
        idx = m.index[(m.competition == comp) & (season == s)]
        m.loc[idx, "hosted_in"] = " & ".join(h)
        for i in idx:
            home, away = m.at[i, "home"], m.at[i, "away"]
            if home in h:
                m.at[i, "neutral"] = False
            elif away in h:      # the host named first: at home
                m.at[i, "home"], m.at[i, "away"] = away, home
                m.at[i, "neutral"] = False
            else:
                continue
            changed.add(m.at[i, "match_id"])
    inn = career.innings
    if changed:
        inn = inn.copy()
        hm = m.set_index("match_id")
        sel = inn.match_id.isin(changed)
        inn.loc[sel, "home"] = [t == hm.home[mid] for mid, t in zip(inn.match_id[sel], inn.team[sel])]
    c2 = copy_with(career, matches=m, innings=inn)
    c2._hosts_base = getattr(career, "_hosts_base", career)
    return c2


def hosts_of(career, competition: str, season: str) -> list[str]:
    """The hosts picked for a tournament edition, as the career on screen has them (empty when not picked)."""
    m = career.matches
    if "hosted_in" not in m:
        return []
    x = m[(m.competition == competition) & (m.season.astype(str) == str(season))].hosted_in
    x = x[x != ""]
    return x.iloc[0].split(" & ") if len(x) else []


def host_record(career) -> pd.DataFrame:
    """Each host at each tournament it hosted (with the hosts picked): games, won, lost, and how far it went
    (champions, runners-up, semi-finals, out before the knockouts), newest first."""
    cols = ["competition", "season", "year", "host", "games", "won", "lost", "finish"]
    m = career.matches
    if "hosted_in" not in m:
        return pd.DataFrame(columns=cols)
    rows = []
    for (comp, season), g in m[m.hosted_in != ""].groupby(["competition", "season"], sort=False):
        for h in g.hosted_in.iloc[0].split(" & "):
            mine = g[(g.home == h) | (g.away == h)]
            if mine.empty:
                continue
            final = g[g.stage == "Final"]
            finish = "out before the knockouts"
            if len(final) == 1 and h in (final.winner.iloc[-1], final.tiebreak_winner.iloc[-1]):
                finish = "champions"
            elif len(final) == 1 and h in (final.home.iloc[-1], final.away.iloc[-1]):
                finish = "runners-up"
            elif mine.knockout.any():
                stages = mine[mine.knockout].stage
                finish = "semi-finals" if (stages == "Semi-final").any() else "the knockouts"
            elif not g.knockout.any():
                finish = "under way" if g.date.max() >= m.date.max() else "no knockouts"
            rows.append(dict(competition=comp, season=str(season), year=int(g.date.min().year), host=h,
                             games=len(mine), won=int((mine.winner == h).sum()),
                             lost=int(((mine.winner != h) & (mine.winner != "")).sum()), finish=finish))
    return pd.DataFrame(rows, columns=cols).sort_values("year", ascending=False, kind="stable").reset_index(drop=True)


def said(rec: pd.DataFrame) -> str:
    """The hosts' record at their own tournaments in one line, the same on Preview and Competitions: the win % by the one rule (stats.win_pct: a tie or a washout isn't in it)."""
    won, lost, titles, done = int(rec.won.sum()), int(rec.lost.sum()), int((rec.finish == "champions").sum()), int((rec.finish != "under way").sum())
    p = win_pct(won, lost)
    return (f"Hosts at their own tournaments in this career: won {won} and lost {lost}" + (f" ({p:.0f}%)" if p == p else "") + f", {counted(titles, 'title')} in {counted(done, 'tournament')}.")

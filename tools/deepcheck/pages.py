"""The deep check (design/DEEP_CHECK_PLAN.md): the page addresses to open for a career. Every page and tab of
Settings → All features (fpaths.json, made from web/src/features.ts by make_fpaths.sh), the main pages of each of the
biggest competitions, and a wide spread of players, teams, previews and matches picked from the career itself (top
batters and bowlers, all-rounders, players of one competition, one-match players, long-gone players, names with an
apostrophe, players of many competitions; every tab of your teams' pages; rain games and super overs)."""

from __future__ import annotations

import json
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent


def feature_urls(c, team: str = "", player: str = "") -> list[str]:
    """Every page of All features with its {player}, {match} and {team} filled from the career."""
    m = c.matches
    if not team:
        team = m.home.value_counts().index[0]
    mine = m[(m.home == team) | (m.away == team)].sort_values("date")
    if not player:
        b = c.batting[c.batting.team == team]
        player = b.groupby("player").runs.sum().idxmax() if len(b) else c.batting.player.iloc[0]
    fill = {"{player}": player, "{match}": (mine if len(mine) else m).match_id.iloc[-1], "{team}": team}
    out = []
    for f in json.loads((HERE / "fpaths.json").read_text(encoding="utf-8")):
        for k, v in fill.items():
            f = f.replace(k, v)
        out.append(urllib.parse.unquote(f))
    return out


def section_urls(c, n_other: int = 3) -> list[str]:
    """The main pages of Tests, ODIs, T20Is and the `n_other` biggest other competitions."""
    m = c.matches
    secs = [s for s in ("Tests", "ODIs", "T20Is") if s in set(m.section)]
    secs += [s for s in m.section.value_counts().index if s not in secs][:n_other]
    out = []
    for sec in secs:
        for u in ("/leaders", "/leaders/records", "/leaders/rankings", "/insights", "/players/stories", "/seasons",
                  "/seasons/season", "/matches", "/players/compare", "/teams/leaders"):
            out.append(f"{u}?section={sec}")
    return out


def wide_urls(c, mine: list[str]) -> list[str]:
    """Varied players, every team tab, match kinds, every competition's preview, the dark look."""
    m = c.matches
    b = c.batting.merge(m[["match_id", "section", "level", "date"]], on="match_id")
    w = c.bowling.merge(m[["match_id", "section", "level"]], on="match_id")
    per = b.groupby("player").agg(n=("match_id", "nunique"), intl=("level", lambda x: (x == "International").any()),
                                  secs=("section", "nunique"), last=("date", "max"), runs=("runs", "sum"))
    wk = w.groupby("player").wickets.sum()
    per["wkts"] = wk.reindex(per.index).fillna(0)
    pick = []
    pick += list(per[per.intl].sort_values("runs", ascending=False).index[:1])
    pick += list(per[per.intl].sort_values("wkts", ascending=False).index[:1])
    ar = per[(per.runs > per.runs.quantile(.8)) & (per.wkts > per.wkts.quantile(.8))]
    pick += list(ar.sort_values("n", ascending=False).index[:1])
    pick += list(per[~per.intl & (per.secs == 1)].sort_values("n", ascending=False).index[:2])
    pick += list(per[per.n == 1].index[:1])
    pick += list(per.sort_values("last").index[:1])
    pick += [p for p in per.index if "'" in p][:1]
    pick += list(per[per.secs >= 4].sort_values("n", ascending=False).index[:1])
    urls = []
    for i, p in enumerate(dict.fromkeys(pick)):
        night = "&nation=none" if i % 2 else ""
        for v in ("", "batting", "bowling", "story"):
            urls.append(f"/players/{p}?view={v}{night}")
    tabs = ["Overview", "How they win", "Opponents and stages", "Season", "Series and Tests", "Squad", "Results",
            "Then and now", "Eras"]
    intl = {"Tests": ("Internationals", "Tests"), "ODIs": ("Internationals", "ODIs"), "T20Is": ("Internationals", "T20Is")}
    for t in mine:
        for sec in m[(m.home == t) | (m.away == t)].section.value_counts().index[:2]:
            for i, tab in enumerate(tabs):
                urls.append(f"/teams/{t}?section={sec}&tab={tab}" + ("&nation=none" if i % 3 == 0 else ""))
            g, f = intl.get(sec, (sec, ""))
            here = m[(m.section == sec) & ((m.home == t) | (m.away == t))].sort_values("date")
            opps = list(dict.fromkeys([a if h == t else h for h, a in zip(here.home, here.away)][::-1]))[:2]
            for o in opps:
                urls.append(f"/teams/preview?section={g}&format={f}&mine={t}&opp={o}")
    for sec in m.section.value_counts().index[:8]:
        mid = m[m.section == sec].sort_values("date").match_id.iloc[-1]
        for v in ("", "?view=scorecard", "?view=wickets"):
            urls.append(f"/matches/{mid}{v}")
        urls.append(f"/leaders?section={sec}")
        urls.append(f"/leaders/records?section={sec}")
    rain = m[m.rain.astype(bool)].match_id
    tie = m[m.super_over.astype(bool)].match_id
    urls += [f"/matches/{x}" for x in list(rain[:1]) + list(tie[:1])]
    for e in m.event.value_counts().index[:5]:
        urls.append(f"/seasons?event={e}")
    urls += ["/seasons/marks", "/seasons/marks?group=All", "/seasons/honours?group=All", "/seasons/review",
             "/leaders/rankings?tab=Team ratings", "/leaders/rankings?tab=Rankings history", "/leaders/hall",
             "/teams/rivalries", "/teams/leaders", "/teams/planner", "/fixtures?tab=Calendar", "/settings?tab=All features",
             "/settings?tab=Data check", "/?nation=none", "/inbox?nation=none"]
    return urls


def all_urls(c, mine: list[str]) -> list[str]:
    """Every address above, each once, in a fixed order."""
    team = mine[0] if mine else ""
    return list(dict.fromkeys(feature_urls(c, team) + section_urls(c) + wide_urls(c, mine)))

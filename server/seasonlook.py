"""The season's picked charts in words (the owner's picks of 23 December, design/chart-ideas/README.md): the poster of a season or a career
(44D, and 44E with a panel for each competition ticked). Its figures are ccstats/wrapped.py's, the very ones of the ten slides."""

from __future__ import annotations

import pandas as pd

from ccstats import fixtures as FX
from ccstats import whatfor as WF
from ccstats.stats import counted, ordinal, plain

from . import styleguide as SG
from .teamlook import kind_in, star_words

BADGES = 24            # a badge for each match up to this many; of more, one for each opponent


def _did(career, team: str, ids, player: str, sections: list[str]) -> tuple[str, str]:
    """What a player did over these matches, in their own terms (a bowler in wickets, a batter in runs, an all-rounder in both), and a second
    line: the big scores or hauls and the best one."""
    ids = set(ids)
    b = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team) & (career.batting.player == player) & career.batting.did_bat]
    w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.team == team) & (career.bowling.player == player) & (career.bowling.balls > 0)]
    kind = {kind_in(career, x) for x in sections}
    job = WF.jobs(career, set(sections)).get(player) or ("bat" if b.runs.sum() >= 25 * w.wickets.sum() else "bowl")
    one, many, haul, hauls = star_words(kind)
    kinds = career.matches.set_index("match_id").section.map(lambda x: kind_in(career, x)) if len(kind) > 1 else None
    of = lambda d: d.match_id.map(kinds) if kinds is not None else pd.Series(next(iter(kind)), index=d.index)   # noqa: E731
    lines, more = [], []
    if job in ("bat", "both") and len(b):
        outs = int(b.out.sum())
        lines.append(counted(int(b.runs.sum()), "run") + (f" at {b.runs.sum() / outs:.1f}" if outs else ", never out"))
        big = int((b.runs >= of(b).map({"t20": 50, "one": 100, "multi": 100})).sum())
        top = b.sort_values(["runs", "out"], ascending=[False, True]).iloc[0]
        more.append((f"{counted(big, one, many)}, " if big else "") + f"best {int(top.runs)}{'' if top.out else '*'} v {top.opposition}")
    if job in ("bowl", "both") and w.wickets.sum():
        lines.append(f"{counted(int(w.wickets.sum()), 'wicket')} at {w.runs.sum() / w.wickets.sum():.1f}")
        big = int((w.wickets >= of(w).map({"t20": 4, "one": 5, "multi": 5})).sum())
        top = w.sort_values(["wickets", "runs"], ascending=[False, True]).iloc[0]
        more.append((f"{counted(big, haul, hauls)}, " if big else "") + f"best {int(top.wickets)}/{int(top.runs)} v {top.opposition}")
    if not lines:      # (somebody with neither: whatever there is)
        lines.append(counted(int(b.runs.sum()), "run"))
    return " and ".join(lines), " · ".join(more)


def _short(date: str) -> str:
    """"30 May" from "30 May 2038"; the year stays when the poster covers more than one."""
    return " ".join(str(date).lstrip("0").split()[:2])


def poster(career, w: dict, team: str, ticked: list[str], view: str, title: str, ids, each=None) -> dict:
    """The season on one poster. `w`: the wrapped figures over everything ticked; `ids`: those matches; `each`: a competition's own wrapped figures
    and matches, asked for when several are ticked."""
    r = w.get("record")
    if not r:
        return {}
    long = view == "career"
    when = (lambda d: str(d).lstrip("0")) if long or view == "whole" else _short
    cards = []

    def card(key, name, big, who="", sub="", mid=None, player=False, foot=False):
        cards.append(dict(key=key, name=name, big=str(big), who=who, sub=sub, id=mid, player=player, foot=foot))      # (`foot`: in the row of its own at the bottom)
    x = w.get("runs")
    if x:
        card("runs", "Most runs", f"{x['runs']:,}", x["player"], f"at {x['average']:.1f}, best {x['best']}" if x["average"] is not None else f"never out, best {x['best']}", player=True)
    x = w.get("wickets")
    if x:
        card("wickets", "Most wickets", f"{x['wickets']:,}", x["player"], f"at {x['average']:.1f} each" + (f", economy {x['economy']:.2f}" if x["economy"] is not None and all(kind_in(career, s) != "multi" for s in ticked) else ""), player=True)
    x = w.get("score")
    if x:
        card("score", "Highest score", f"{x['runs']}{'*' if x['notout'] else ''}", x["player"], f"off {counted(x['balls'], 'ball')} v {x['against']}, {when(x['date'])}", x["id"], True)
    x = w.get("bowling")
    if x:
        card("bowling", "Best bowling", f"{x['wickets']}/{x['runs']}", x["player"], f"v {x['against']}, {when(x['date'])}", x["id"], True)
    x = w.get("stand")
    if x:
        card("stand", "Biggest stand", f"{x['runs']}{'*' if x['unbroken'] else ''}", x["pair"] or f"{ordinal(x['wicket'])} wicket", f"{ordinal(x['wicket']) + ' wicket ' if x['pair'] else ''}v {x['against']}, {when(x['date'])}", x["id"])
    x = w.get("streak")
    if x:
        card("streak", "Longest run", counted(x["wins"], "win"), "in a row" if x["wins"] > 1 else "never two in a row", f"{when(x['start'])} to {when(x['end'])}" if x["wins"] > 1 else when(x["end"]))
    x = w.get("win")
    if x:
        card("win", "Biggest win", _margin(x["result"]), f"v {x['against']}", when(x["date"]), x["id"])
        if x.get("also"):
            card("chase", "Biggest chasing win", _margin(x["also"]["result"]), f"v {x['also']['against']}", when(x["also"]["date"]), x["also"].get("id"))
    if view == "career":
        x = w.get("titles")
        if x:
            card("titles", "Titles", x["count"], "won", ", ".join(x["list"][:3]) + (" and more" if x["count"] > 3 else ""), foot=True)
        x = w.get("records")
        if x:
            card("records", "Records held", x["count"], "now", x["list"][0], foot=True)
        x = w.get("best_season")
        if x:
            card("best_season", "Best season", f"{x['won'] / x['played'] * 100:.0f}%", f"{x['section']} {x['season']}", f"won {x['won']} of {x['played']}", foot=True)
        x = w.get("best_series")
        if x:
            card("best_series", "Best series", x["score"], f"v {x['against']}", f"{x['format']} series, {when(x['date'])}", x["id"], foot=True)
    p = w.get("player")
    star = None
    if p:
        line, more = _did(career, team, ids, p["player"], ticked)
        star = dict(player=p["player"], line=line, more=more, points=f"{plain(p['points'], 0)} impact points" + (", all with the " + ("ball" if p["bowling"] else "bat") if not p["batting"] or not p["bowling"] else f": batting {plain(p['batting'], 0)}, bowling {plain(p['bowling'], 0)}"))
    g = w.get("game")
    game = dict(title=_told(g["result"], g["teams"]), why=f"{when(g['date'])}, {g['why']}", rank=_rank(g), rating=f"{g['rating']:.1f}", id=g["id"]) if g else None
    m = career.matches[career.matches.match_id.isin(set(ids))].sort_values(["date", "match_id"])
    res = [dict(id=q.match_id, opp=q.away if q.home == team else q.home, o=FX._outcome(q, team), date=f"{q.date:%Y-%m-%d}") for q in m.itertuples()]
    sides = []
    if len(res) > BADGES:
        d = pd.DataFrame(res)
        sides = [dict(opp=o, played=len(q), won=int((q.o == "W").sum())) for o, q in d.groupby("opp")]
        sides.sort(key=lambda q: (-q["played"], q["opp"]))
        res = []
    panels = []
    for sec in ticked if len(ticked) > 1 and each else []:
        x, own = each(sec)
        rec = x.get("record")
        if not rec:
            continue
        pl = x.get("player")
        rows = [("Most runs", x.get("runs"), lambda v: f"{v['runs']:,}"), ("Most wickets", x.get("wickets"), lambda v: f"{v['wickets']:,}"),
                ("Highest score", x.get("score"), lambda v: f"{v['runs']}{'*' if v['notout'] else ''}"), ("Best bowling", x.get("bowling"), lambda v: f"{v['wickets']}/{v['runs']}")]
        panels.append(dict(section=sec, kind=kind_in(career, sec), record=rec, player=pl["player"] if pl else "", line=_did(career, team, own, pl["player"], [sec])[0] if pl else "",
                           rows=[dict(name=n, player=v["player"], big=f(v), id=v.get("id")) for n, v, f in rows if v]))
    return SG.clean(dict(title=title, team=team, record=r, star=star, star_name="Player of the career" if long else "Player of the season", cards=cards, matches=res, sides=sides, game=game, panels=panels,
                         game_name="Best game" if long else "Game of the season"))


def _rank(g: dict) -> str:
    """"3rd best of the 159 Tests here"; "" for the only one, or where nothing is ranked."""
    if not g.get("rank") or g["of"] < 2:
        return ""
    what = "" if not g.get("section") else f" {g['section']}" if g["section"] in ("Tests", "ODIs", "T20Is") else f" {g['section']} matches"
    return f"{'the' if g['rank'] == 1 else ordinal(g['rank'])} best of the {g['of']:,}{what} here"


def _margin(result: str) -> str:
    """"197 runs" from "England won by 197 runs", "10 wickets", "innings & 20 runs" from "... by an innings and 20 runs"."""
    return str(result).split(" by ", 1)[-1].replace("an innings and ", "innings & ")


def _told(result: str, teams: str) -> str:
    """The best game in a line: "Pakistan beat England by 2 wickets"; a tie or a draw as the scorecard says it."""
    if " won by " in result and " v " in teams:
        win, by = result.split(" won by ", 1)
        a, b = teams.split(" v ", 1)
        return f"{win} beat {b if win == a else a} by {by}"
    return f"{teams}: {result[:1].lower() + result[1:]}"

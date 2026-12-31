"""Rivalries (stage 2): every pair of teams that have met in a competition, the record between them, and who has done
best in those games, as the old site's Rivalries page shows it."""

from __future__ import annotations

from ccstats import extras as E
from ccstats.stats import averaging, counted, Scope

from . import styleguide as SG
from .cache import kept
from .teampage import asked_of, choices, named, seasons_said, table, ticked_seasons
from ccstats.stats import num
from ccstats.stats import on_day


def page(career, q: dict, mine: list[str]) -> dict:
    m = career.matches
    ch = choices(career)
    if not ch:   # a career made before any game was played
        return SG.clean(dict(choices=[], section="", pairs=[], pick="",
                             none=SG.NO_MATCHES))
    # the competitions ticked, in the agreed order (several are counted together: your answer of 17 November)
    ticked = asked_of(q.get("section", ""), [c["section"] for c in ch]) or [ch[0]["section"]]
    section = "|".join(ticked)
    # any seasons (22 December: every leader list): none ticked is all of them
    seasons = sorted(map(str, m[m.section.isin(ticked)].season.unique()), reverse=True)
    picked = ticked_seasons(q.get("season", ""), seasons)
    ids = Scope(sections=ticked, seasons=picked).match_ids(m)
    rv = kept(career, ("rivalries", section, tuple(picked)), lambda: E.rivalries(career, ids))
    out = dict(choices=ch, section=section, ticked=ticked, name=named(section) + (f" {seasons_said(picked)}" if picked else ""), none="", pairs=[], pick="",
               seasons=seasons, picked_seasons=picked)
    if rv.empty:
        out["none"] = "No matches here yet."
        return SG.clean(out)
    show = rv.head(30)
    out["table"] = table(["Rivalry", "Played", "Won", "Last 5 (oldest first)", "Run now", "Longest run", "Last met"],
                         [[f"{r.team_a} v {r.team_b}", int(r.played), f"{r.wins_a} – {r.wins_b}" + (f" ({r.other} other)" if r.other else ""),
                           " ".join({"A": "◀", "B": "▶", "–": "·"}[x] for x in r.last5), _run(r.current_team, r.current_n),
                           _run(r.longest_team, r.longest_n), on_day(r.last)] for r in show.itertuples()], num={1})
    out["table"]["badges"] = [0]
    out["table"]["note"] = ("Won: wins for the first-named team – wins for the second. Last 5: ◀ = the first-named team won, "
                            "▶ = the second-named team won, · = draw, tie or no result. Runs: wins in a row; a draw or a tie "
                            "ends a run, a no-result is skipped.")
    keys = [f"{a}|{b}" for a, b in zip(rv.team_a, rv.team_b)]
    out["pairs"] = [dict(key=k, label=f"{a} v {b} ({p})") for k, a, b, p in zip(keys, rv.team_a, rv.team_b, rv.played)]
    pick = q.get("pick", "")
    if pick not in keys:   # one of your teams' rivalries first, else the most played
        if picked and pick.count("|") == 1:
            out["gone"] = f"{pick.replace('|', ' v ')} didn't meet here in {seasons_said(picked)}, so another pair is shown."
        pick = next((k for k in keys if set(k.split("|")) & set(mine)), keys[0])
    out["pick"] = pick
    a, b = pick.split("|")
    r = rv[(rv.team_a == a) & (rv.team_b == b)].iloc[0]
    out["close"] = dict(kept(career, ("rivalry", section, tuple(picked), pick), lambda: _close(career, ids, a, b)))   # a copy: the kept one stays as it is
    out["close"]["streak"] = dict(
        now=(f"{r.current_team} have won the last {r.current_n}" if r.current_n > 1 else
             f"{r.current_team} won the last one" if r.current_n == 1 else
             "No run going: their last game (no-results aside) was a draw or a tie"),
        longest=(f"Longest run: {r.longest_team}, {r.longest_n} in a row ({on_day(r.longest_from)} to {on_day(r.longest_to)})"
                 if r.longest_n > 1 else f"Longest run: {r.longest_team}, 1 (never two in a row)" if r.longest_n == 1
                 else "No wins yet: every game a draw, a tie or no result"),
        note="Wins in a row; a draw or a tie ends a run, a no-result is skipped.")
    return SG.clean(out)


def _run(team: str, n: int) -> str:
    return f"{team} {n}" if n else "–"


def _close(career, ids, a, b) -> dict:
    m = career.matches
    out: dict = {"missing": {}, "a": a, "b": b}

    def part(name, fn):
        try:
            out[name] = SG.clean(fn())
        except Exception as e:  # noqa: BLE001 - one part that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"
    runs, wkts = E.rivalry_players(career, ids, a, b)

    def most_runs():
        top = runs.head(10)
        if top.empty:
            return None
        tr = int(runs.runs.sum())
        if not tr:                            # (nobody has made a run between them: "0% of the 0 scored", 25 December)
            return None
        return dict(rows=[dict(player=p, team=t, runs=int(r), note=f"{i} innings · {averaging(av)}")
                          for p, t, r, i, av in zip(top.player, top.team, top.runs, top.innings, top.average)],
                    shows=f"{top.player.iloc[0]} has {counted(top.runs.iloc[0], 'run')} in these games, "
                          + (f"{top.runs.iloc[0] / tr * 100:.0f}% of the {num(tr)} scored by everyone in them." if tr > 1 else "the only one anybody has made in them."),
                    for_="The batters who love this fixture.")
    part("runs", most_runs)

    def most_wickets():
        top = wkts.head(10)
        if top.empty:
            return None
        tw = int(wkts.wickets.sum())
        if not tw:
            return None
        return dict(rows=[dict(player=p, team=t, wickets=int(w), note=f"{averaging(av, bat=False)} · {counted(bl, 'ball')}")
                          for p, t, w, av, bl in zip(top.player, top.team, top.wickets, top.average, top.balls)],
                    shows=f"{top.player.iloc[0]} has {counted(top.wickets.iloc[0], 'wicket')} in these games, "
                          + (f"{top.wickets.iloc[0] / tw * 100:.0f}% of the {num(tw)} taken." if tw > 1 else "the only one taken."),
                    for_="The bowlers who do the damage in this fixture.")
    part("wickets", most_wickets)

    def meetings():
        g = m[m.match_id.isin(ids) & (((m.home == a) & (m.away == b)) | ((m.home == b) & (m.away == a)))].sort_values(
            "date", ascending=False, kind="stable")
        # (with several competitions together, which one each match was; no column with nothing in it)
        several, stage = g.section.nunique() > 1, bool(g.stage.astype(bool).any())
        return table(["Date", *(["Competition"] if several else []), *(["Stage"] if stage else []), "Home", "Away", "Result"],
                     [[on_day(d), *([c] if several else []), *([s or ""] if stage else []), h, w, r] for d, c, s, h, w, r in zip(g.date, g.section, g.stage, g.home, g.away, g.result)],
                     links=list(g.match_id))
    part("meetings", meetings)
    return out

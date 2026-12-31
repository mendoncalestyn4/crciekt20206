"""The new alerts (stage 4, your picks of 26 November): Goal reached!, Series won, Milestone reached, Career best,
Streaks (your winning run reaching 3, 5 or 10; a losing run reaching 3), Ranking moves (your team to No. 1 in a
format; one of your players into the top 10 of the ratings); and two names joined by themselves, sure to be one player
(your answer of 26 November). They pop up as new matches arrive, beside "New matches"
and "New record!". Each is said once: what has been said is remembered with the career (`seen`), so a restart or a
second look never says it again. Only your teams and their players are alerted on.

`check(career, added, my_teams, goals, seen)` -> (alerts, seen as it now stands). The first time it runs on a career
(nothing seen yet) it only notes where things stand, so an old career doesn't pop up a hundred alerts at once."""

from __future__ import annotations

import pandas as pd
from . import hidden
from .keep import on_career
from .stats import KIND, games_of, num, often, series_score, went_to
from .stats import on_day

STREAK_WINS = (3, 5, 10)
STREAK_LOSSES = (3,)
LASTING = ("goal|", "join|")   # said about something that stays true: remembered for good
MIN_BEST = 5       # a career best counts once the player has had this many innings (or bowled in this many matches)


def _said_as(section: str) -> str:
    """A competition's name in front of "runs" or "wickets" ("Test", "IPL"; nothing for one with a long name of two parts)."""
    return {"Tests": "Test", "ODIs": "ODI", "T20Is": "T20I"}.get(section) or ("" if " · " in section else section)


def _outcome(r, team: str) -> str:
    from .fixtures import _outcome as out
    return out(r, team)


def check(career, added: list[str], my_teams: list[str], goals: list[dict], seen: dict | None, sched: list[dict] | None = None) -> tuple[list[dict], dict]:
    """See the note above. `sched`: your schedule (Fixtures): a goal to win one of its series is about that very series (it was looked for among the ones made up from
    the scorecards alone, which have other names, so "Goal reached!" was never said of one: 31 December)."""
    seen = dict(seen or {})
    first = not seen.get("started")
    out: list[dict] = []
    m = career.matches
    new = m[m.source.isin(set(added))] if "source" in m else m.iloc[0:0]
    sides = set(m.home) | set(m.away)
    mine = [t for t in my_teams if t in sides]
    order = list(seen.get("said", []))      # in the order said (oldest first)
    said = set(order)

    def note(key: str) -> None:
        if key not in said:
            said.add(key)
            order.append(key)

    def say(key: str, kind: str, title: str, text: str) -> None:
        if key in said:
            return
        note(key)
        if not first:
            out.append(dict(kind=kind, title=title, text=text))

    # ---------------------------------------------------------------- goals reached
    from .fixtures import goal_label, goal_progress, tracked as follow
    from .goals import as_named_now
    try:
        tracked = follow(career, list(sched or []), tuple(mine))
    except Exception as e:  # noqa: BLE001
        hidden.note(e, "alerts: the schedule")
        tracked = None
    for g in as_named_now(career, goals):
        if g.get("team") not in mine and g.get("kind") not in ("player", "topscorer", "average", "hauls"):
            continue
        try:
            pg = goal_progress(career, tracked, g)
        except Exception as e:  # noqa: BLE001 - a goal that can't be worked out is shown on its page, never alerted wrongly
            hidden.note(e, f"alerts: a goal ({goal_label(g)})")
            continue
        if pg["status"] == "achieved":
            say(f"goal|{g.get('id', goal_label(g))}", "goal", "Goal reached!", f"{goal_label(g)}: {pg['text']}")

    for team in mine:
        tm = m[(m.home == team) | (m.away == team)].sort_values(["date", "match_id"])
        here = new[(new.home == team) | (new.away == team)]
        just = set(here.match_id)
        # ------------------------------------------------------------ series won (and titles)
        for r in here.itertuples():
            n_games = int(r.series_length) if pd.notna(r.series_length) and r.series_length else 0   # not always printed
            if r.series_id and n_games >= 2:
                s = tm[tm.series_id == r.series_id]
                won, lost, _ = series_score(s, team)
                n = n_games
                if won > lost + max(n - len(s), 0):          # (as a goal's: 2–0 with two drawn and one to play can't be lost any more; it waited for the last match till 31 December)
                    opp = r.away if r.home == team else r.home
                    say(f"series|{team}|{r.series_id}", "series", "Series won",
                        f"{team} win the {r.format} series against {opp} {won}–{lost}.")
            if r.knockout and r.stage == "Final" and went_to(r.winner, r.tiebreak_winner) == team:
                say(f"title|{team}|{r.event}|{r.season}", "series", "Title won!", f"{team} win the {r.event} {r.season}.")
        # ------------------------------------------------------------ streaks, format by format
        for fmt in here.format.unique():
            outs = [(_outcome(x, team), x.match_id) for x in tm[tm.format == fmt].itertuples()]
            outs = [x for x in outs if x[0] != "NR"]
            if not outs:
                continue
            last = outs[-1][0]
            run = _run_end([o == last for o, _ in outs])
            began, came = outs[-run][1], sum(i in just for _, i in outs[-run:])
            # (several matches at once may take a run past the mark: two wins at a time went from 2 in a row to 4 and nothing was said, 25 December)
            steps = [k for k in (STREAK_WINS if last == "W" else STREAK_LOSSES if last == "L" else ()) if run - came < k <= run]
            if steps and last == "W":
                say(f"streak|{team}|{fmt}|W|{steps[-1]}|{began}", "streak", "On a roll", f"{team} have won {run} {games_of(fmt)} in a row.")
            if steps and last == "L":
                say(f"streak|{team}|{fmt}|L|{steps[-1]}|{began}", "streak", "A losing run", f"{team} have lost {run} {games_of(fmt)} in a row.")
        # ------------------------------------------------------------ No. 1 in the team ratings
        from .rankings import team_elo
        for sec in here.section.unique():
            table, _ = team_elo(career, sec)
            top = table.team.iloc[0] if len(table) else ""
            key = f"top|{sec}"
            was = seen.get(key, "")
            seen[key] = top
            if top == team and was != team:
                say(f"no1|{team}|{sec}|{len(m)}", "rank", "No. 1!", f"{team} go to No. 1 in the {sec} team ratings.")
    # ---------------------------------------------------------------- your players: milestones, career bests, top 10
    # (a batch of 233 new matches took 22 seconds here, a search of every innings there has been for each player of each match: now each player's own rows, once: 24 December)
    from . import dryspells as DS
    from . import races as RA
    from .bygroup import of_match, of_player
    from .players import milestones_reached
    from .rankings import player_ratings
    from .whatfor import BIG, jobs
    when = dict(zip(m.match_id.tolist(), zip(m.format.tolist(), m.date.tolist())))
    yours = [r for r in new.itertuples() if r.home in mine or r.away in mine]
    ids_of, last_of, won, waits, own = {}, {}, {}, {}, {}
    for sec in dict.fromkeys(r.section for r in yours):
        ids_of[sec] = m[m.section == sec].match_id
        last_of[sec] = new[new.section == sec].sort_values(["date", "match_id"]).match_id.iloc[-1]
        won[sec] = RA.won_in(career, ids_of[sec], [r.match_id for r in yours if r.section == sec], _said_as(sec))

    def innings(p: str) -> tuple[list, list]:
        """Every innings they batted in, as (match, runs), and every one they bowled in, as (match, wickets, runs)."""
        if p not in own:
            b, w = of_player(career, "batting", p, only="did_bat"), of_player(career, "bowling", p)
            own[p] = ([x for x in zip(b.match_id.tolist(), b.runs.tolist()) if x[0] in when],
                      [x for x in zip(w.match_id.tolist(), w.wickets.tolist(), w.runs.tolist()) if x[0] in when])
        return own[p]
    for r in yours:
        teams_here = [t for t in mine if t in (r.home, r.away)]
        sec_ids, job = ids_of[r.section], jobs(career, r.section)
        here_b, here_w = of_match(career, "batting", r.match_id), of_match(career, "bowling", r.match_id)
        ours = sorted(set(here_b[here_b.team.isin(teams_here)].player) | set(here_w[here_w.team.isin(teams_here)].player))
        for line in milestones_reached(career, sec_ids, r.match_id):
            if any(line.startswith(p + " ") for p in ours):
                say(f"mile|{r.match_id}|{line}", "milestone", "Milestone reached", f"{line} ({r.section}).")
        # milestone races (round 8, idea 20): won here by one of yours, or one of yours in a race that's now close
        for line in won[r.section][r.match_id]:
            if any(line.startswith(p + " ") for p in ours):
                say(f"racewon|{r.match_id}|{line}", "milestone", "Race won", f"{line}.")
        if r.match_id == last_of[r.section]:
            for x in RA.races(career, sec_ids, _said_as(r.section)).itertuples():
                if x.close and any(y["player"] in ours for y in x.runners):
                    say(f"raceclose|{r.section}|{x.what}|{x.landmark}", "milestone", "A close race", x.text)
        # dry spells (round 8, idea 22): once a wait becomes their longest ever here (and is ALERT_MIN or more), said
        # once for that wait (its key is the last fifty, wicket... it's counted from)
        for p in ours:            # (a bowler waits for wickets, never for a fifty; a batter the other way round)
            if (r.section, p) not in waits:
                does = job.get(p, "both")
                waits[r.section, p] = [d for d in (DS.batting(career, sec_ids, p) if does != "bowl" else []) + (DS.bowling(career, sec_ids, p) if does != "bat" else [])
                                       if d["record"] and d["now"] >= DS.ALERT_MIN]
            for d in waits[r.section, p]:
                say(f"dry|{p}|{r.section}|{d['what']}|{d['last_id']}", "slump", "A long wait",
                    f"{p}, {r.section}: {DS.line(d)}")
        # career bests in this format, against their own earlier innings (5 at least)
        for p in ours:
            batted, bowled = innings(p)
            now = [x[1] for x in batted if x[0] == r.match_id]
            earlier = [x[1] for x in batted if when[x[0]][0] == r.format and when[x[0]][1] < r.date] if now else []
            # (a bowler's best with the bat is news only when it's a real score, a batter's best bowling only from three wickets)
            if len(earlier) >= MIN_BEST and int(max(now)) > int(max(earlier)) and (
                    job.get(p) != "bowl" or int(max(now)) >= BIG[KIND.get(r.format, "one")]):
                say(f"bestbat|{p}|{r.format}|{r.match_id}", "best", "Career best",
                    f"{p} makes {int(max(now))}, a career best in {games_of(r.format)} (was {int(max(earlier))}).")
            now = [x[1:] for x in bowled if x[0] == r.match_id]
            before = [x for x in bowled if when[x[0]][0] == r.format and when[x[0]][1] < r.date] if now else []
            if len({x[0] for x in before}) >= MIN_BEST:
                better = lambda x: (x[0], -x[1])      # noqa: E731 - (more wickets, then fewer runs)
                best_now, best_was = max(now, key=better), max((x[1:] for x in before), key=better)
                if best_now[0] >= (3 if job.get(p) == "bat" else 1) and better(best_now) > better(best_was):
                    say(f"bestbowl|{p}|{r.format}|{r.match_id}", "best", "Career best",
                        f"{p} takes {int(best_now[0])}/{int(best_now[1])}, career-best bowling in {games_of(r.format)} "
                        f"(was {int(best_was[0])}/{int(best_was[1])}).")
    for sec in new.section.unique():
        try:
            pr = player_ratings(career, sec)
        except Exception as e:  # noqa: BLE001
            hidden.note(e, f"alerts: the rankings of {sec}")
            continue
        for kind in ("batting", "bowling"):
            if pr.empty or kind not in pr:
                continue
            top = list(pr.dropna(subset=[kind]).sort_values(kind, ascending=False, kind="stable").player.head(10))
            key = f"top10|{sec}|{kind}"
            was = set(seen.get(key, []))
            seen[key] = top
            for p in top:
                team = pr.set_index("player").team.get(p, "")
                if team in mine and p not in was and was:
                    say(f"top10|{sec}|{kind}|{p}|{len(m)}", "rank", "Into the top 10",
                        f"{p} is into the top 10 of the {num(sec)} {kind} ratings ({ordinal(top.index(p) + 1)}).")
    # ---------------------------------------------------------------- your players' form (stage 5, your answers of 26 November)
    for a in form_alerts(career, new, mine):
        say(*a)
    # ---------------------------------------------------------------- names joined by themselves (sure to be one player)
    joins = getattr(career, "auto_joins", None)
    fresh = [r for r in (joins.itertuples() if joins is not None else []) if f"join|{r.other}|{r.keep}" not in said]
    if len(fresh) > 3:     # many at once: one alert, the list is on Data check
        for r in fresh:
            note(f"join|{r.other}|{r.keep}")
        if not first:
            out.append(dict(kind="names", title="Names joined",
                            text=f"{len(fresh)} pairs of names were joined, each sure to be one player. See them (and undo any) "
                                 "on Data check."))
    else:
        for r in fresh:
            say(f"join|{r.other}|{r.keep}", "names", "Names joined",
                f"{r.other} now counts as {r.keep} ({r.team}): sure to be one player. Undo on Data check if not.")
    # what's said about something that stays true (a goal reached, two names joined) is kept for good, or it would be
    # said again; of the rest (each about one match) the newest 3,000 are kept
    lasting = [k for k in order if k.startswith(LASTING)]
    rest = [k for k in order if not k.startswith(LASTING)]
    seen["said"] = lasting + rest[-3000:]
    seen["started"] = True
    return out, seen


def ordinal(n: int) -> str:
    from .stats import ordinal as o
    return o(n)


# --------------------------------------------------------------------------- form alerts (stage 5)
HOT_BAT = {"t20": 30, "one": 50, "multi": 50}          # 3 innings in a row of this many or more
HOT_BOWL = {"t20": 2, "one": 3, "multi": 3}            # 3 matches in a row with this many wickets or more
SLUMP_BAT = {"t20": 10, "one": 15, "multi": 15}        # 5 innings in a row under this
HOT_RUN, SLUMP_RUN = 3, 5


def _run_end(flags: list[bool]) -> int:
    """How many in a row at the end are True."""
    n = 0
    for f in reversed(flags):
        if not f:
            break
        n += 1
    return n


def form_alerts(career, new: pd.DataFrame, mine: list[str]) -> list[tuple]:
    """Your players on a hot streak or in a slump, competition by competition, said once per run (the key is the run's
    first innings, or first match for bowling, so a fourth fifty in a row doesn't say it again): (key, kind, title,
    text) for each."""
    from .bygroup import of_player
    from .whatfor import jobs
    if new.empty or not mine:
        return []
    m = career.matches
    order = m.sort_values(["date", "match_id"]).match_id
    pos = {mid: i for i, mid in enumerate(order)}
    bat, bowl = career.batting, career.bowling
    out = []
    for sec in new.section.unique():
        ids = tuple(m[m.section == sec].match_id)
        fmt = m[m.section == sec].format.iloc[0]
        kind = KIND.get(fmt, "one")
        now = set(new[new.section == sec].match_id)
        job = jobs(career, sec)         # (a bowler's form is their wickets, a batter's their runs: the owner's rule)
        ours = bat[bat.match_id.isin(now) & bat.team.isin(mine)].player.unique().tolist() + \
            bowl[bowl.match_id.isin(now) & bowl.team.isin(mine)].player.unique().tolist()
        for p in dict.fromkeys(ours):
            b = of_player(career, "batting", p, ids, "did_bat")
            b = b.assign(o=b.match_id.map(pos)).sort_values(["o", "innings_no"])
            if len(b) and b.match_id.iloc[-1] in now and job.get(p) != "bowl":
                runs = b.runs.astype(int).tolist()
                hot = _run_end([r >= HOT_BAT[kind] for r in runs])
                if hot >= HOT_RUN:
                    first = f"{b.match_id.iloc[-hot]}:{int(b.innings_no.iloc[-hot])}"   # the run's first innings
                    out.append((f"formbat|{p}|{sec}|{first}", "streak", "Hot streak",
                                f"{p} has {hot} scores of {HOT_BAT[kind]}+ in a row in {sec} "
                                f"({', '.join(str(r) for r in runs[-hot:])})."))
                b = b[b.out.astype(bool) | (b.runs >= SLUMP_BAT[kind])]          # (a small score unbeaten is no failure, and ends no lean spell either)
                runs = b.runs.astype(int).tolist()
                low = _run_end([r < SLUMP_BAT[kind] for r in runs])
                if low >= SLUMP_RUN:
                    first = f"{b.match_id.iloc[-low]}:{int(b.innings_no.iloc[-low])}"
                    out.append((f"slumpbat|{p}|{sec}|{first}", "slump", "A lean spell",
                                f"{p} has been out {often(low)} in a row for under {SLUMP_BAT[kind]} in {sec} "
                                f"({', '.join(str(r) for r in runs[-low:])})."))
            w = of_player(career, "bowling", p, ids)
            if len(w) and job.get(p) != "bat":
                per = w.groupby("match_id").wickets.sum()
                per = per.reindex(sorted(per.index, key=lambda x: pos[x]))
                if per.index[-1] in now:
                    wk = per.astype(int).tolist()
                    hot = _run_end([x >= HOT_BOWL[kind] for x in wk])
                    if hot >= HOT_RUN:
                        out.append((f"formbowl|{p}|{sec}|{per.index[-hot]}", "streak", "Hot streak",
                                    f"{p} has taken {HOT_BOWL[kind]}+ wickets in {hot} matches in a row in {sec} "
                                    f"({', '.join(str(x) for x in wk[-hot:])})."))
                    dry = _run_end([x == 0 for x in wk])
                    if dry >= SLUMP_RUN:
                        out.append((f"slumpbowl|{p}|{sec}|{per.index[-dry]}", "slump", "A lean spell",
                                    f"{p} has gone {dry} matches in a row without a wicket in {sec}."))
    return out


def this_season(career, msgs: list[dict]) -> tuple[list[dict], str]:
    """The Inbox tidy-up (round 8, idea 15): each message marked `earlier` when it's from before the career's last 12
    months, or about a team that hasn't played in them (its news goes under Earlier, not counted as new); and the date
    this season's news starts from."""
    m = career.matches
    if m.empty:
        return [dict(x, earlier=False) for x in msgs], ""

    def make():          # (once for these matches: an open page asks for the Inbox twice a second until its news is in: 24 December)
        d = career.matches[["home", "away", "date"]]
        return d.date.max() - pd.Timedelta(days=365), pd.concat([d[[x, "date"]].rename(columns={x: "team"}) for x in ("home", "away")]).groupby("team").date.max().to_dict()

    cut, last = on_career(career, ("last_played",), make)
    out = []
    for x in msgs:
        when = pd.to_datetime(x.get("date"), errors="coerce")
        gone = x.get("team") in last and last[x.get("team")] < cut
        out.append(dict(x, earlier=bool((pd.notna(when) and when < cut) or gone)))
    return out, on_day(cut + pd.Timedelta(days=1))

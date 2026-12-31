"""The knockouts' two picked charts (the owner's picks of 30 December, design/chart-ideas/README.md): the road to the cup (63A, Seasons) and knockout night, game by game (63C, Insights, A side up
close). The rounds, their order and who went through are tables.knockouts' own."""

from __future__ import annotations

import pandas as pd

from ccstats import matchstory as MS
from ccstats import tables as T
from ccstats.stats import begun_in, counted, poss

from . import styleguide as SG
from .cache import kept

BESIDE = "Plate Final"          # (on nobody's road to the cup)


# --------------------------------------------------------------------------- one knockout game
def game(career, r) -> dict:
    """A knockout game: both sides in the order they batted (score, runs, whether they went through), the player of the match, the best with the bat and with the ball in one innings, and how it
    was won, with the balls left when a full one-day or T20 chase had some."""
    inn = begun_in(career)[begun_in(career).match_id == r.match_id].sort_values("innings_no", kind="stable")
    sides = list(dict.fromkeys([*inn.team, r.home, r.away]))[:2]
    say = lambda i: (f"{i.runs:,}" if i.all_out else f"{i.runs:,}/{i.wickets}{'d' if i.declared else ''}")        # noqa: E731
    teams = [dict(team=t, score=" & ".join(say(i) for i in inn[inn.team == t].itertuples()) or "–", runs=int(inn[inn.team == t].runs.sum()), won=t == r.through) for t in sides]
    b = career.batting[(career.batting.match_id == r.match_id) & career.batting.did_bat.astype(bool)].sort_values(["runs", "balls"], ascending=[False, True], kind="stable")
    w = career.bowling[(career.bowling.match_id == r.match_id) & (career.bowling.wickets > 0)].sort_values(["wickets", "runs", "balls"], ascending=[False, True, True], kind="stable")
    bat = None if b.empty else dict(player=b.player.iloc[0], team=b.team.iloc[0], text=f"{int(b.runs.iloc[0])}{'' if b.out.iloc[0] else '*'}", balls=int(b.balls.iloc[0]))
    ball = None if w.empty else dict(player=w.player.iloc[0], team=w.team.iloc[0], text=f"{int(w.wickets.iloc[0])}/{int(w.runs.iloc[0])}")
    left = 0
    quota = MS.BALLS.get(r.format)
    if quota and r.winner and pd.notna(r.margin_wickets) and not r.rain and len(inn) == 2:
        left = quota - int(inn.balls.iloc[1])
    by = ""
    if r.winner:
        by = f"{r.winner} by {MS._margin(r)[1]}" + (f", {counted(left, 'ball')} left" if left > 0 else "") if MS._margin(r)[1] else f"{r.winner} won"
    elif r.result_type == "tie" and r.through:
        by = f"{r.through} in the super over"
    elif r.through:                                      # (a drawn or washed-out knockout sends the higher side on)
        by = f"{r.result}, {r.through} went through"
    return dict(id=r.match_id, date=f"{r.date:%Y-%m-%d}", stage=r.stage, result=r.result, by=by or r.result, teams=teams, best=r.player_of_match or "", bat=bat, ball=ball, through=r.through)


def _said(r, team: str) -> str:
    """How `team` came through this game: "beat Sri Lanka by 9 wickets", or "went past Kent" (a draw or a washout that sent them on)."""
    other = r.away if r.home == team else r.home
    if r.winner == team:
        by = MS._margin(r)[1]
        return f"beat {other}" + (f" by {by}" if by else "")
    if r.result_type == "tie":
        return f"beat {other} in the super over"
    return f"went past {other} ({r.result[0].lower() + r.result[1:]})"


# --------------------------------------------------------------------------- 63A · the road to the cup
TWO_FINALS = "Two finals of this season are among your scorecards, so nobody can be called its champion"


def two_finals(m: pd.DataFrame) -> bool:
    """Whether a season's matches hold more than one final (files of two playthroughs): Honours names no champion then (extras.py), so nothing else does either (31 December: "Sydney won it", and a
    road on which a side "lost the final but had a second chance in the final")."""
    return int((m.stage == "Final").sum()) > 1


def road(career, ko: pd.DataFrame, event: str, season: str) -> dict | None:
    """The knockouts as a tree with the final in the middle: each side's last game before it hangs on that side, and its two sides' games on it in turn. `nodes`: the game, how many rounds out from
    the final (1 is next to it), left or right, and the game and the row it leads to."""
    ko = ko[ko.stage != BESIDE]
    if ko.empty:
        return None
    rows = list(ko.itertuples())
    at = {r.match_id: i for i, r in enumerate(rows)}
    fin = rows[-1] if rows[-1].stage == "Final" else None
    nodes, again = [], []

    def before(team: str, i: int):
        return next((r for r in reversed(rows[:i]) if team in (r.home, r.away)), None)

    final = game(career, fin) if fin else None
    if fin:
        todo = [(fin, final, 0, "")]
    else:                                                # (not there yet: the games of the latest round, half on each side)
        last = [r for r in rows if r.stage == rows[-1].stage]
        for k, r in enumerate(last):
            nodes.append(dict(game(career, r), level=1, side="l" if k < (len(last) + 1) // 2 else "r", to="", slot=k))
        todo = [(r, g, 1, g["side"]) for r, g in zip(last, nodes)]
    placed = {r.match_id for r, *_ in todo}
    while todo:                                          # (round by round outwards, so a game two sides came from hangs on the one it led straight to the final)
        r, g, level, side = todo.pop(0)
        for k, t in enumerate(x["team"] for x in g["teams"]):
            p = before(t, at[r.match_id])
            if p is None:
                continue
            if p.through != t:
                again.append((t, p.stage, r.stage))
            if p.match_id not in placed:
                placed.add(p.match_id)
                nodes.append(dict(game(career, p), level=level + 1, side=side or "lr"[k], to=r.match_id, slot=k))
                todo.append((p, nodes[-1], level + 1, side or "lr"[k]))
    rest = [r for r in rows if r.match_id not in placed]          # (on no way to the final: said, and drawn under it)
    champ, shared = (fin.through if fin else ""), []
    if fin and not champ and fin.format == "Test" and fin.result_type in ("draw", "tie"):
        shared = [fin.home, fin.away]
    waiting = [] if fin else [r.through for r in rows if r.stage == rows[-1].stage and r.through]
    if champ:
        way = [_said(r, champ) for r in rows if r.through == champ]
        tell = f"{champ}: " + (", then ".join(way) if len(way) < 4 else ", ".join(way[:-1]) + " and " + way[-1]) + "."
    elif shared:
        tell = f"{shared[0]} and {shared[1]} share the title: the final was {'drawn' if fin.result_type == 'draw' else 'tied'}."
    elif fin:
        tell = f"The final had no winner ({fin.result[0].lower() + fin.result[1:]})."
    else:
        tell = f"The final is still to come. Through so far: {SG.listed(waiting)}." if waiting else "The final is still to come."
    for t, lost, then in dict.fromkeys(again):
        tell += f" {t} lost {_the(lost)} but had a second chance in {_the(then)}."
    if rest:
        tell += f" On nobody's way to the final: {SG.listed([f'{r.home} v {r.away} ({r.stage})' for r in rest])}."
    pom = next(((g["best"], g["stage"], g["id"]) for g in sorted([*([final] if final else []), *nodes], key=lambda g: -at[g["id"]]) if g["best"]), None)
    return dict(final=final, nodes=nodes, champion=champ, shared=shared, waiting=waiting, games=len(nodes) + bool(fin), rest=[game(career, r) for r in rest], tell=tell, **SG.lines(
        "The knockouts, from the outside in to the cup. The gold line is the way the winner went, and under each game is the player of the match.",
        f"{pom[0]} in {_the(pom[1])}" if pom else "", "Who went through whom to get there, and who was the best on the day.", best_label="The best when it counted", best_id=pom[2] if pom else None))


def _the(stage: str) -> str:
    return stage if stage.startswith("Qualifier") else f"the {stage[0].lower() + stage[1:]}"


# --------------------------------------------------------------------------- 63C · knockout night, game by game
def night(career, ticked: list[str], team: str, season_ids: set | None, want: str) -> dict | None:
    """Every knockout game of one cup in these competitions: the one asked for ("event|season"), else the latest this side played a knockout in (in the season picked, if it did), else the latest
    of all."""
    m = career.matches
    k = m[m.section.isin(set(ticked)) & m.knockout.astype(bool)]
    if k.empty:
        return None
    each = k.assign(season=k.season.astype(str)).groupby(["event", "season"]).agg(end=("date", "max"), start=("date", "min")).reset_index().sort_values(["end", "event"], ascending=[False, True], kind="stable")
    cups = [f"{e}|{s}" for e, s in zip(each.event, each.season)]
    played = k[(k.home == team) | (k.away == team)]
    names = lambda d: set(f"{e}|{s}" for e, s in zip(d.event, d.season.astype(str)))                 # noqa: E731
    ours, now = names(played), names(played[played.match_id.isin(season_ids)]) if season_ids else set()
    cup = want if want in cups else next((c for c in cups if c in now), None) or next((c for c in cups if c in ours), cups[0])
    event, season = cup.rsplit("|", 1)
    games = kept(career, ("knockout_night", event, season), lambda: [game(career, r) for r in T.knockouts(career, list(career.matches.match_id[(career.matches.event == event) & (career.matches.season.astype(str) == season)])).itertuples()])
    last = games[-1]
    mine = [g for g in games if team in [t["team"] for t in g["teams"]]]
    top = max((g["bat"] for g in games if g["bat"]), key=lambda b: int(b["text"].rstrip("*")), default=None)
    most = max((g["ball"] for g in games if g["ball"]), key=lambda b: (int(b["text"].split("/")[0]), -int(b["text"].split("/")[1])), default=None)
    tell = (f"{counted(len(games), 'knockout game')}." + (f" The best with the bat was {poss(top['player'])} {top['text']}" if top else "") + ((f", with the ball {poss(most['player'])} {most['text']}." if top else f" The best with the ball was {poss(most['player'])} {most['text']}.") if most else "." if top else ""))
    if mine:
        x = mine[-1]
        out, fin = x["through"], x["stage"] == "Final"
        tell += f" {team} " + ("won the cup." if fin and out == team else "lost the final." if fin and out else "played the final, which nobody won." if fin else f"went out in {_the(x['stage'])}." if out and out != team else "are still in it." if out else f"played {_the(x['stage'])}.")
    else:
        tell += f" {team} weren't in them."
    return dict(cup=cup, cups=[dict(v=c, label=c.replace("|", " ")) for c in cups], event=event, season=season, games=games, tell=tell, **SG.lines(
        "A card for each knockout game: both sides' runs, the best with the bat and with the ball in an innings, and how it was won.",
        f"{last['stage']}: {last['by'][0].lower() + last['by'][1:] if last['by'] == last['result'] else last['by']}", "Who stands up when a defeat sends you home.", best_label="The last of them", best_id=last["id"]))

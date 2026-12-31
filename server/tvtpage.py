"""Team vs team (stage 2): two teams in one competition (and season), against each other or each against anyone, at
any ground or one side's home, as the old site's Team vs team page shows them: each side's record, the tale of the
tape, their meetings, and player by player. Every number comes from the same engine functions with the same words."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from ccstats import analysis as A
from ccstats import teamlook as TL
from ccstats import teamplay as TP
from ccstats.stats import begun_in, as_read, as_word, counted, many_times, on_usual, player_tables, poss, signed_num

from . import styleguide as SG
from . import versuslook as VLK
from .cache import kept
from .teampage import _teams, called, choices, fmt, named, seasons_of, secs_of, where
from .teamlook import step

def _edge(label: str, a: str, b: str) -> dict:
    """How much better one side is on a measure, from the two figures as they're printed: points for a win %, a share of
    the lower figure for the rest ("63%", and from two and a half times it on "9.3×"). `edge` is the same number, for the bar's length."""
    x, y = float(a.replace(",", "")), float(b.replace(",", ""))
    gap = abs(x - y)
    if not gap:
        return dict(edge=0.0, gap="level")
    if label.startswith("Win %"):
        return dict(edge=gap, gap=f"{gap:.0f} point{'' if round(gap) == 1 else 's'}")
    low = min(abs(x), abs(y))
    share = 100 * gap / low if low else 100.0
    return dict(edge=share, gap="under 1%" if share < 1 else on_usual(share) if many_times(share) else f"{share:.0f}%")


def page(career, section: str, season: str, a: str, b: str, which: str, ground: str, mine: list[str]) -> dict:
    """The pickers' state (with the defaults: team A your team, team B the side it has met most; against each other if
    they have met, else against anyone), and everything below them, or a plain reason there's nothing."""
    m = career.matches
    ch = choices(career)
    # the competitions ticked, in the agreed order (several are counted together: your answer of 17 November)
    ticked = [c["section"] for c in ch if c["section"] in set(secs_of(section))] or [ch[0]["section"]]
    section = "|".join(ticked)
    season = season if season in seasons_of(career, section) else "All seasons"
    _, here, _, base_scope, _ = where(career, section, season, "", "all")
    teams, todo = _teams(career, section, here)
    out = dict(section=section, ticked=ticked, name=named(section), seasons=seasons_of(career, section), season=season,
               teams=list(teams), todo=sorted(todo), a=a, b=b, which=which, ground=ground, grounds=[], info="", none="")
    if len(teams) < 2:
        out["none"] = "This section needs at least two teams."
        return SG.clean(out)
    if a not in teams:
        mine_here = [t for t in mine if t in teams]
        a = mine_here[0] if mine_here else teams[0]
    others = [t for t in teams if t != a]
    if b not in others:
        met = pd.concat([here.away[here.home == a], here.home[here.away == a]]).value_counts()
        b = met.index[0] if len(met) else next((t for t in others if t not in todo), others[0])
    meet_all = here[((here.home == a) & (here.away == b)) | ((here.home == b) & (here.away == a))]
    n_met = len(meet_all)
    if which not in ("each", "any"):
        which = "each" if n_met else "any"
    h2h = which == "each"
    grounds = ["all", "a_home", "b_home"] + (["neutral"] if here.neutral.any() else [])
    if ground not in grounds:
        ground = "all"
    if h2h:
        n_at = {"all": n_met, "a_home": int(((meet_all.home == a) & ~meet_all.neutral).sum()),
                "b_home": int(((meet_all.home == b) & ~meet_all.neutral).sum()), "neutral": int(meet_all.neutral.sum())}
        words = {"all": f"All venues ({n_at['all']})", "a_home": f"At {poss(a)} home ({n_at['a_home']})",
                 "b_home": f"At {poss(b)} home ({n_at['b_home']})", "neutral": f"Neutral ({n_at['neutral']})"}
    else:
        words = {"all": "All venues", "a_home": f"{a} home · {b} away", "b_home": f"{a} away · {b} home",
                 "neutral": "Both at neutral grounds"}
    out.update(a=a, b=b, others=others, which=which, ground=ground, grounds=[dict(key=g, label=words[g]) for g in grounds],
               where_help=("Their meetings, and how many there were at each ground." if h2h else
                           f"{a} home · {b} away: {poss(a)} home games against anyone, next to {poss(b)} away games against "
                           f"anyone, as they would be for a game at {poss(a)} ground."))
    venue_a, venue_b = {"all": ("all", "all"), "a_home": ("home", "away"), "b_home": ("away", "home"),
                        "neutral": ("neutral", "neutral")}[ground]
    where_scope = named(section) + ("" if season == "All seasons" else f" in {season}")

    def scope_for(team, other):
        return replace(base_scope, team=team, venue=venue_a if team == a else venue_b, opponent=other if h2h else "")
    ids_a, ids_b = scope_for(a, b).match_ids(m), scope_for(b, a).match_ids(m)
    if ground != "all" and here.neutral.all():
        out["none"] = f"{' + '.join(map(as_word, secs_of(section)))} matches are played at neutral venues, so there are no home or away games. Choose All venues."
        return SG.clean(out)
    # (a match abandoned without a ball bowled has no players to compare: found on the owner's save, the Super Smash's
    # only meeting at one side's ground, washed out, gave "nan% of Auckland Aces' batters")
    inn = begun_in(career)
    played = set(inn.match_id[inn.balls > 0])
    lost_a = len(ids_a) and not any(i in played for i in ids_a)
    lost_b = len(ids_b) and not any(i in played for i in ids_b)
    if len(ids_a) == 0 or len(ids_b) == 0 or lost_a or lost_b:
        at_v = {"home": " at home", "away": " away", "neutral": " at a neutral ground", "all": ""}
        washed = " (every game there was abandoned without a ball bowled)" if lost_a or lost_b else ""
        if lost_a or lost_b:
            ids_a, ids_b = [i for i in ids_a if i in played], [i for i in ids_b if i in played]
        if h2h:
            at_ = {"all": "", "a_home": f" at {poss(a)} home", "b_home": f" at {poss(b)} home", "neutral": " at a neutral ground"}
            out["none"] = (f"{a} and {b} haven't played each other in {where_scope}{at_[ground]} yet{washed}. "
                           + ("Choose another Where (the number is how many times they've met there), or " if n_met else
                              "Choose ") + "Against anyone to compare each team's own games.")
        else:
            missing = [(t, v) for t, ids_, v in ((a, ids_a, venue_a), (b, ids_b, venue_b)) if len(ids_) == 0]
            never = [t for t, _ in missing if t in todo]
            out["none"] = (". ".join(f"{t} haven't played{'' if t in never else at_v[v]} in {where_scope} yet{washed}"
                                     for t, v in missing)
                           + (". Their side fills in after their first game here" if never else "")
                           + (". Choose another Where." if len(never) < len(missing) else "."))
        return SG.clean(out)
    if not h2h:
        side = {"all": ("all {t} games", "all {t} games"), "a_home": ("{t} home games", "{t} away games"),
                "b_home": ("{t} away games", "{t} home games"),
                "neutral": ("{t} games at neutral grounds", "{t} games at neutral grounds")}[ground]
        out["info"] = (f"Each team's own record against anyone: {side[0].format(t=poss(a))} ({len(ids_a)}) next to "
                       f"{side[1].format(t=poss(b))} ({len(ids_b)}), in {where_scope}. "
                       + (f"They have played each other {'once' if n_met == 1 else f'{n_met} times'} here: choose Against "
                          "each other for just " + ("that game." if n_met == 1 else "those.") if n_met else
                          f"{a} and {b} haven't played each other here yet."))
    key = (section, season, a, b, which, ground)
    out["body"] = kept(career, ("tvt", key), lambda: _body(career, here, base_scope, scope_for, a, b, ids_a, ids_b, venue_a,
                                                            venue_b, h2h, ground, where_scope))
    return SG.clean(out)


def _body(career, here, base_scope, scope_for, a, b, ids_a, ids_b, venue_a, venue_b, h2h, ground, where_scope) -> dict:
    out: dict = {"missing": {}}

    def part(name, fn):
        try:
            out[name] = SG.clean(fn())
        except Exception as e:  # noqa: BLE001 - one part that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"

    rec_a = A.team_table(career, ids_a).set_index("team").loc[a].copy()
    rec_b = A.team_table(career, ids_b).set_index("team").loc[b].copy()
    limited = bool(np.isfinite(rec_a.nrr) and np.isfinite(rec_b.nrr))
    for rec, team, ids_ in ((rec_a, a, ids_a), (rec_b, b, ids_b)):
        bft_, _ = kept(career, ("bat_first", tuple(ids_)), lambda ids_=ids_: TP.bat_first_table(career, ids_))
        row_ = bft_.set_index("team").loc[team] if team in set(bft_.team) else None
        rec["bf_pct"] = row_.bf_win_pct if row_ is not None else np.nan
        rec["ch_pct"] = row_.ch_win_pct if row_ is not None else np.nan

    def high_total(team, ids):
        i = begun_in(career)[begun_in(career).match_id.isin(ids) & (begun_in(career).team == team)]
        return int(i.runs.max()) if len(i) else 0

    def games_of(team, venue, opp) -> str:
        at = {"home": "at home", "away": "away", "neutral": "at neutral grounds", "all": ""}[venue]
        if h2h:
            return f"v {opp}" + (f", {at}" if at else "")
        return {"home": "home games v anyone", "away": "away games v anyone", "neutral": "neutral-ground games v anyone",
                "all": "all games v anyone"}[venue]

    def tile(team, r, other):
        figs = [dict(k="Played", v=f"{int(r.played)}", up=False),
                dict(k="Won–Lost", v=f"{int(r.won)}–{int(r.lost)}", up=bool(r.won > other.won)),
                dict(k="Win %", v=fmt(r.win_pct, 0), up=bool(r.win_pct > other.win_pct))]
        figs.append(dict(k="Net run rate", v=signed_num(r.nrr, 2), up=bool(r.nrr > other.nrr)) if limited else
                    dict(k="Drawn", v=f"{int(r.drawn)}", up=False))
        figs.append(dict(k="Highest", v=f"{high_total(team, ids_a if team == a else ids_b)}", up=False))
        return dict(team=team, sub=games_of(team, venue_a if team == a else venue_b, b if team == a else a), figures=figs)
    part("tiles", lambda: [tile(a, rec_a, rec_b), tile(b, rec_b, rec_a)])

    secs = [x for x in secs_of("|".join(base_scope.sections)) if (here.section == x).any()]
    in_sec = {x: set(here.match_id[here.section == x]) for x in secs}
    inside = f"in {called(career, secs)}" + (where_scope[where_scope.index(" in "):] if " in " in where_scope else "")
    said = f"{'in their meetings' if h2h else 'in their own games'} {inside}"
    fair_ = not h2h and len(secs) > 1

    def fair_rows():
        """Two sides' own games in several competitions: how much better or worse than the average side there, each competition on its own,
        then added up (a side with more T20s than the other would look quicker and more often out). {measure: (a's %, b's %)}."""
        out = {}
        for team, venue in ((a, venue_a), (b, venue_b)):
            t = [A.team_table(career, in_sec[x], venue if venue in ("home", "away") else "all") if venue != "neutral" else
                 A.team_table(career, here.match_id[(here.section == x) & here.neutral.astype(bool)]) for x in secs]
            f = [TP.bat_first_table(career, in_sec[x], venue)[0] for x in secs]       # (on the ground picked, as the rest of it: until 25 December these two rows counted every ground)
            for col, out_of, more in TL.MEASURES + [("bf_win_pct", "bf_decided", True), ("ch_win_pct", "ch_decided", True)]:
                d = TL.against(f if col.endswith("_win_pct") else t, col, out_of, more)
                out.setdefault(col, {})[team] = float(d.pct[team]) if team in d.index else np.nan
        return {k: (v.get(a, np.nan), v.get(b, np.nan)) for k, v in out.items()}

    def tape():
        rows = [("Win %", "win_pct", "high", 0), ("Runs per wicket (batting)", "rpw_for", "high", 1),
                ("Run rate (batting)", "rr_for", "high", 2), ("Avg score batting first", "first_innings_avg", "high", 0),
                ("Runs per wicket conceded", "rpw_against", "low", 1), ("Economy (bowling)", "rr_against", "low", 2),
                ("Wickets taken per match", "wkts_per_match", "high", 1), ("Win % batting first", "bf_pct", "high", 0),
                ("Win % chasing" if limited else "Win % batting second", "ch_pct", "high", 0)]
        got, a_wins, b_wins = [], 0, 0
        fair = fair_rows() if fair_ else {}
        for label, col, better, d in rows:
            if fair_:
                va, vb = fair[{"bf_pct": "bf_win_pct", "ch_pct": "ch_win_pct"}.get(col, col)]
                if not (np.isfinite(va) and np.isfinite(vb)):
                    continue
                ra, rb = as_read(va), as_read(vb)          # (two that are said alike, "2.6×" and "2.6×", are level)
                gap = round(abs(ra - rb))
                a_better, b_better = ra > rb, rb > ra
                a_wins, b_wins = a_wins + a_better, b_wins + b_better
                got.append(dict(label=label, a=1.0, b=1.0, at=step(va), bt=step(vb), a_better=a_better, b_better=b_better, edge=float(gap), gap=counted(gap, "point") if gap else "level"))
                continue
            va, vb = rec_a[col], rec_b[col]
            if not (np.isfinite(va) and np.isfinite(vb)):
                continue
            top = max(abs(va), abs(vb)) or 1
            lead = _edge(label, fmt(va, d), fmt(vb, d))      # (two figures that read the same are level: nobody's better by a hair)
            a_better = bool(lead["edge"] and ((better == "high") == (va > vb)))
            b_better = bool(lead["edge"] and not a_better)
            a_wins += a_better
            b_wins += b_better
            got.append(dict(label=label, a=va / top, b=vb / top, at=fmt(va, d), bt=fmt(vb, d), a_better=a_better,
                            b_better=b_better, **lead))
        verdict = ("Level on every measure." if not a_wins + b_wins else f"Level: {counted(a_wins, 'measure')} each." if a_wins == b_wins else
                   f"{a if a_wins > b_wins else b} come out ahead on {max(a_wins, b_wins)} of {a_wins + b_wins} measures.")
        # the biggest lead of the first side at the top, the other side's biggest at the bottom (22 December: 14B)
        got.sort(key=lambda r: -r["edge"] if r["a_better"] else r["edge"] if r["b_better"] else 0)
        return dict(rows=got, verdict=verdict,
                    is_=f"Which side is better on each measure, {a} to the left and {b} to the right, and by how much."
                        + (" The figures are how much better or worse each is than the average side of every format, each on its own, then added up." if fair_ else ""), best_label="Ahead",
                    best=("level on every measure" if not a_wins + b_wins else f"level, {counted(a_wins, 'measure')} each" if a_wins == b_wins else
                          f"{a if a_wins > b_wins else b}, better on {max(a_wins, b_wins)} of {a_wins + b_wins} measures"),
                    shows=f"{a} are better on {a_wins} of {a_wins + b_wins} measures, {b} on {b_wins}." if a_wins + b_wins else "Neither side is better on anything yet.",
                    for_="A quick verdict on which side is stronger, measure by measure: the longer the bar, the bigger the lead "
                         "(for runs conceded and economy, lower is better).")
    part("tape", tape)

    def meetings():
        meet = here[((here.home == a) & (here.away == b)) | ((here.home == b) & (here.away == a))]
        if ground == "a_home":
            meet = meet[(meet.home == a) & ~meet.neutral]
        elif ground == "b_home":
            meet = meet[(meet.home == b) & ~meet.neutral]
        elif ground == "neutral":
            meet = meet[meet.neutral]
        aw, bw = int((meet.winner == a).sum()), int((meet.winner == b).sum())
        if meet.empty:
            at_ = {"all": "", "a_home": f" at {poss(a)} home", "b_home": f" at {poss(b)} home", "neutral": " at a neutral ground"}
            return dict(none=f"{a} and {b} haven't played each other in {where_scope}{at_[ground]} yet.", line="", rows=[])
        show, several = meet.sort_values("date", ascending=False, kind="stable"), meet.section.nunique() > 1
        return dict(none="", line=f"{len(meet)} meeting{'s' * (len(meet) != 1)}: {a} {aw} – {bw} {b}"
                    + "".join(f", {k} {w}" for w, k in (("drawn", int((meet.result_type == "draw").sum())), ("tied", int((meet.result_type == "tie").sum())),
                                                        ("without a result", int((~meet.result_type.isin(["win", "draw", "tie"])).sum()))) if k),
                    rows=[dict(id=r.match_id, date=r.date, stage=" · ".join(x for x in (r.section if several else "", r.stage) if x), match=f"{r.home} v {r.away}", result=r.result)
                          for r in show.itertuples()])
    part("meetings", meetings)

    def bat_first():
        """Bat or bowl, format by format, for each side (38C)."""
        every = {x: here.match_id[here.section == x] for x in secs}
        return dict(sides=[dict(team=t, **VLK.toss(career, t, [(x, [q for q in ids_ if q in in_sec[x]], every[x]) for x in secs], f"{'against ' + (b if t == a else a) if h2h else 'against anyone'} {inside}")) for t, ids_ in ((a, ids_a), (b, ids_b))])
    part("bat_first", bat_first)

    def tables(team, other):
        """The side's batting and bowling tables and the competition's usual, for each competition ticked."""
        out = []
        for x in secs:
            base = replace(base_scope, sections=[x])
            bs = kept(career, ("player_tables", repr(base)), lambda base=base: player_tables(career, base))[3]
            sc = replace(scope_for(team, other), sections=[x])
            t = kept(career, ("player_tables_by_team", repr(sc)), lambda sc=sc: player_tables(career, sc, by_team=True))
            if bs.matches:
                out.append((t[0][t[0].team == team], t[1][t[1].team == team], bs))
        return out
    part("duels", lambda: VLK.duels(career, a, b, {a: tables(a, b), b: tables(b, a)}, secs, said))      # 39D, 39E
    part("added", lambda: VLK.added(career, a, b, {t: [(in_sec[x], [q for q in ids_ if q in in_sec[x]]) for x in secs] for t, ids_ in ((a, ids_a), (b, ids_b))}, secs, said))   # 40D, 40E
    return out

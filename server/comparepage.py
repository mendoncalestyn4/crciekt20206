"""Compare players (stage 3): the old site's page (views/compare.py), up to four players side by side, every stat
as its own chart with the average marked, and how each career has built up. New (your answers 12, 15, 16, 22):
the competition dropdown with tick boxes (several counted together, runs added and runs saved each worked
out in its own competition and added up), and "plays like": the three players most like the one picked, inside one
competition, for batters and bowlers; clicking one adds them (with four already picked: "remove one first"). The sums
are in the engine (ccstats/leaders.py, compare.py, analysis.py); this only turns them into what the page shows."""

from __future__ import annotations


from ccstats import compare as CP
from ccstats import leaders as L
from ccstats.stats import Scope, signed_num

from . import comparelook as CLK
from . import styleguide as SG
from .cache import kept
from .teampage import asked_of, choices, fmt

BAT_FIELDS = [("Inns", "innings", 0), ("Runs", "runs", 0), ("Avg", "average", 2), ("SR", "strike_rate", 1),
              ("HS", "high_score_text", None), ("100", "hundreds", 0), ("50", "fifties", 0), ("0", "ducks", 0),
              ("4s", "fours", 0), ("6s", "sixes", 0), ("Bdry runs %", "boundary_pct", 1), ("Rotation", "rotation", 1),
              ("Chases finished", "chases_finished", 0), ("Runs added", "runs_above_average", "+")]
BOWL_FIELDS = [("Inns", "innings", 0), ("Wkts", "wickets", 0), ("Avg", "average", 2), ("Econ", "economy", 2),
               ("SR", "strike_rate", 1), ("BBI", "best", None), ("4w+", "hauls", 0), ("Runs saved", "runs_saved", "+")]


def _list(q, key) -> list[str]:
    return [x for x in str(q.get(key, "")).split("|") if x]


def compare_page(career, q: dict, mine: list[str]) -> dict:
    ch = choices(career)
    if not ch:
        return SG.clean(dict(choices=[], none=SG.NO_MATCHES))
    every = [c["section"] for c in ch]
    ticked = asked_of(q.get("section", ""), every) or [every[0]]
    seasons = sorted({s for c in ch if c["section"] in set(ticked) for s in c["seasons"]}, reverse=True)
    season = str(q.get("season", ""))
    season = season if season in seasons else ""
    disc = q.get("disc") if q.get("disc") in L.DISCS else "Batting"
    picked, like = tuple(_list(q, "players")), str(q.get("like", ""))
    key = ("compare", tuple(ticked), season, disc, picked, like)
    body = kept(career, key, lambda: _body(career, ticked, season, disc, list(picked), like))
    head = dict(choices=[dict(section=c["section"], matches=c["matches"]) for c in ch], ticked=ticked, section="|".join(ticked),
                seasons=seasons, season=season, discs=list(L.DISCS), disc=disc,
                yours=[t in set(mine) for t in (body.get("fight") or {}).get("teams", [])])      # (who's drawn in your side's gold)
    return SG.clean({**head, **body})


def _body(career, ticked, season, disc, picked, like) -> dict:
    m = career.matches
    real = [s for s in m[m.section.isin(ticked)].season.unique() if str(s) == season]
    scope = Scope(sections=ticked, seasons=real)
    table, base = L.tables(career, scope, disc)
    table = table[table.innings > 0]
    names = sorted(table.player)
    chosen = [p for p in dict.fromkeys(picked) if p in set(names)][:4]
    if not picked or not chosen:
        chosen = list(table.sort_values("runs" if disc == "Batting" else "wickets", ascending=False, kind="stable").player.head(2))
    where = " + ".join(ticked) + (f" {season}" if season else "")
    one = len(ticked) == 1
    out: dict = dict(names=names, players=chosen, where=where, one=one)
    if len(chosen) < 2:
        out["few"] = "Pick at least two players."
    rows = table.set_index("player").loc[chosen] if chosen else table.iloc[0:0]
    fields = BAT_FIELDS if disc == "Batting" else BOWL_FIELDS
    def shown(v, d):   # whole numbers with a comma for thousands, as everywhere else on the site
        if d is None:
            return str(v)
        if d == "+":               # (a figure round nought: +774, −151)
            return signed_num(v)
        t = fmt(v, d)
        return f"{int(round(float(v))):,}" if d == 0 and t != "–" else (f"{float(v):,.{d}f}" if t != "–" else t)
    out["summary"] = dict(cols=[""] + chosen, rows=[[label] + [shown(rows.loc[p, col], d)
                                                            for p in chosen] for label, col, d in fields],
                          num=list(range(1, len(chosen) + 1)), hi=[], links=[])
    # a round for each stat (31A: the stat-by-stat page's definitions), then the careers side by side (32F, 32H)
    if len(chosen) > 1:
        out["fight"] = CLK.fight(career, scope, L.stats_for(base, disc), rows, chosen, one, disc, where)
        out["fight"]["innings"] = [int(rows.loc[p, "innings"]) for p in chosen]
        last_team = (career.batting if disc == "Batting" else career.bowling)
        last_team = last_team[last_team.player.isin(chosen) & last_team.match_id.isin(set(scope.match_ids(m)))]
        when = m.set_index("match_id").date
        team = last_team.assign(when=last_team.match_id.map(when)).sort_values("when", kind="stable").groupby("player").team.last()
        out["fight"]["teams"] = [str(team.get(p, "")) for p in chosen]
    if not one:
        out["combined"] = ("Several competitions are counted together: averages, strike rates and the like are each set against the usual in "
                           "their own competition and then added up (+20% is a fifth better than usual), and so are runs added and "
                           "runs saved; runs, wickets and the other counts are the plain totals.")
    ids = list(scope.match_ids(m))
    if len(chosen) > 1:
        out.update(CLK.careers(career, ticked, ids, chosen, disc, where, not season, scope))
    # plays like (answers 15, 16): inside the one competition where the player has played most here
    like = like if like in set(chosen) else (chosen[0] if chosen else "")
    if like:
        b = career.batting if disc == "Batting" else career.bowling
        played = b[b.match_id.isin(ids) & (b.player == like) & (b.did_bat if disc == "Batting" else b.balls > 0)]      # (innings they batted: there has to be something to go by)
        counts = played.match_id.map(m.set_index("match_id").section).value_counts()
        sec = counts.index[0] if len(counts) else ticked[0]
        pl = CP.plays_like(career, sec, real, like, disc)
        feats = CP.FEATURES[disc]
        own = CP.figures_of(career, sec, real, like, disc)
        def said(r):
            return " · ".join(f"{lab} {r[c]:.0f}" if c in ("position", "order") else f"{lab} {r[c]:.{2 if c == 'economy' else 1}f}"
                              for c, lab in feats)
        out["like"] = dict(player=like, section=sec, full=len(chosen) >= 4,
                           own=said(own) if own else "",
                           rows=[dict(player=r.player, team=r.teams, alike=f"{min(int(round(r.alike)), 99) if r.apart else 100}%", figures=said(r._asdict()),
                                      picked=r.player in set(chosen)) for r in pl.itertuples()],
                           none="" if len(pl) else (f"{like} hasn't enough in {sec} yet to judge how they play "
                                                    f"({'3 dismissals' if disc == 'Batting' else '3 wickets'})."),
                           note=("Matched inside " + sec + " only, on "
                                 + ("average, strike rate, share of runs in fours and sixes and usual batting position."
                                    if disc == "Batting" else "average, economy, strike rate and usual place in the bowling order "
                                    "(the new ball or later).")
                                 + " 100% = every one of those the same."))
    return out

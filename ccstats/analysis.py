"""Deeper looks at one player or one team.

Everything here works from the career tables (see loader.py) for a set of
match ids chosen with a Scope, so it follows the same section / season /
home-away filters as the rest of the site.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

from .bygroup import Grouped, beside_match, got_out, of_matches, of_player, rows_of
from .stats import begun_in, named_eleven, win_pct

_UNDECIDED = {"draw": "drawn", "tie": "tied"}
MATCH_COLS = ["match_id", "date", "season", "section", "format", "home", "away", "winner", "result_type", "neutral",
              "batted_first", "result"]


def _with_match(df: pd.DataFrame, career, ids) -> pd.DataFrame:
    """These rows with their match's own columns beside them, where it was for their side (`venue`) and how it went (`outcome`). `ids`: only those of these
    matches (None: they all are)."""
    d = beside_match(career, df if ids is None else df[df.match_id.isin(ids)], MATCH_COLS[1:])
    if d.empty:
        return d.assign(venue=pd.Series(dtype=d.team.dtype), outcome=pd.Series(dtype=d.team.dtype))
    team, winner = d.team.tolist(), d.winner.tolist()
    d["venue"] = ["neutral" if n else "home" if t == h else "away" for n, t, h in zip(d.neutral.tolist(), team, d.home.tolist())]
    d["outcome"] = ["won" if w == t else _UNDECIDED.get(k, "no result") if w is None or w == "" or w != w else "lost" for w, t, k in zip(winner, team, d.result_type.tolist())]
    return d


# --------------------------------------------------------------------------- #
# Batting innings with context
# --------------------------------------------------------------------------- #


def entry_scores(career) -> pd.DataFrame:
    """Score and wickets down when each batter walked in.

    Openers (positions 1 and 2) come in at 0 for 0; the batter at position p
    arrives when wicket p-2 falls, and the fall of wickets gives that score.
    Kept with the career until its scorecards change (two seconds on a big one)."""
    stamp = (id(career.batting), len(career.batting), id(career.fow), len(career.fow))
    kept = getattr(career, "_entry_scores", None)
    if kept is None or kept[0] != stamp:
        kept = (stamp, _entry_scores(career))
        try:
            career._entry_scores = kept
        except AttributeError:
            pass
    return kept[1]


def _entry_scores(career) -> pd.DataFrame:
    fow = career.fow.drop_duplicates(["match_id", "innings_no", "wicket"]).set_index(["match_id", "innings_no", "wicket"]).score
    b = career.batting[["match_id", "innings_no", "position"]].copy()
    wk = (b.position - 2).clip(lower=0)
    b["came_in_wickets"] = wk
    # every row's score at that fall of wickets at once (openers came in at 0)
    got = fow.reindex(pd.MultiIndex.from_arrays([b.match_id, b.innings_no, wk])).to_numpy(dtype=float)
    b["came_in_score"] = np.where(wk.to_numpy() == 0, 0, got)
    return b


def came_in(career, d: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """`d` with the score and the wickets down when each of them came in (entry_scores) beside it: `rows` are the same innings, as they stand in
    career.batting."""
    from .keep import on_career
    e, b = entry_scores(career), career.batting

    def one_each():       # (every row of the batting has its own place in the order, and its own number: always, in the game's own cards)
        return isinstance(b.index, pd.RangeIndex) and b.index.start == 0 and b.index.step == 1 and not b.duplicated(["match_id", "innings_no", "position"]).any()
    if len(d) != len(rows) or not on_career(career, ("one_place_each",), one_each):
        return d.merge(e, on=["match_id", "innings_no", "position"], how="left")
    at = rows.index.to_numpy()
    return d.assign(came_in_wickets=e.came_in_wickets.to_numpy()[at], came_in_score=e.came_in_score.to_numpy()[at])


def batting_innings(career, ids, player: str) -> pd.DataFrame:
    """Every innings a player batted in, oldest first, with match context."""
    bat = of_player(career, "batting", player, ids, only="did_bat")
    d = came_in(career, _with_match(bat, career, None), bat)
    d["batting_first"] = d.team == d.batted_first
    return d.sort_values(["date", "match_id", "innings_no"]).reset_index(drop=True)


def bowling_spells(career, ids, player: str) -> pd.DataFrame:
    d = _with_match(of_player(career, "bowling", player, ids, only="balls"), career, None)
    d["batting_first"] = d.team == d.batted_first  # did the bowler's side bat first
    return d.sort_values(["date", "match_id", "innings_no"]).reset_index(drop=True)


def _summed(d: pd.DataFrame, by: str, sums: dict, high: dict | None = None, **more) -> pd.DataFrame:
    """One row for every value of the column `by`: how many there are ("innings"), these columns added up and these columns' highest ({its name: the column, or
    its values}), and `more` made of those: `groupby(by).agg(...).reset_index()` in one go (a player's page asks for dozens)."""
    g = Grouped(d, by)
    t = {by: g.keys, "innings": g.size(), **{k: g.sum(c) for k, c in sums.items()}, **{k: g.max(c) for k, c in (high or {}).items()}}
    return pd.DataFrame({**t, **{k: make(t) for k, make in more.items()}})


def _over(a, b, none: float = np.nan) -> np.ndarray:
    """a / b, with a blank where there's nothing to divide by (`none`: what anything over nought is)."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    out = np.where(a > 0, none, np.nan) if none == none else np.full(len(a), np.nan)
    return np.divide(a, b, out=out, where=b > 0)


def split_batting(inns: pd.DataFrame, by: str) -> pd.DataFrame:
    """Batting figures split by a column (venue, outcome, batting_first, opposition, season, section, ...)."""
    if inns.empty:
        return pd.DataFrame(columns=[by, "innings", "runs", "outs", "average", "strike_rate", "fifty_plus"])
    return _summed(inns, by, dict(runs="runs", balls="balls", outs="out", fifty_plus=inns.runs.to_numpy() >= 50), dict(high="runs"),
                   average=lambda t: _over(t["runs"], t["outs"]), strike_rate=lambda t: _over(t["runs"], t["balls"]) * 100)


def split_bowling(spells: pd.DataFrame, by: str) -> pd.DataFrame:
    if spells.empty:
        return pd.DataFrame(columns=[by, "innings", "wickets", "runs", "balls", "average", "economy", "strike_rate"])
    return _summed(spells, by, dict(balls="balls", runs="runs", wickets="wickets"), average=lambda t: _over(t["runs"], t["wickets"]),
                   economy=lambda t: _over(t["runs"], t["balls"], np.inf) * 6, strike_rate=lambda t: _over(t["balls"], t["wickets"]))


def _overs(balls: int) -> str:
    return f"{balls // 6}" + (f".{balls % 6}" if balls % 6 else "")


def _seasons(career, season_of) -> pd.DataFrame:
    """match_id, section and season; `season_of` (match id -> label) puts each match in another season, such as the
    April-to-March year when formats are counted together."""
    mat = career.matches[["match_id", "section", "season"]]
    if season_of is not None:
        mat = mat.assign(season=mat.match_id.map(season_of).fillna(mat.season))
    return mat


def _fielded(career, ids, player: str, by: str, season_of) -> dict:
    """{section (or season): (catches, stumpings)} of a player; nothing where the career counts no fielding (the whole site: 14 November)."""
    from .stats import counts_fielding
    if not counts_fielding(career):
        return {}
    f = career.fielding[career.fielding.match_id.isin(ids) & career.fielding.resolved & (career.fielding.player == player)]
    f = f.merge(_seasons(career, season_of), on="match_id")
    return {k: (int((g.kind == "caught").sum()), int((g.kind == "stumped").sum())) for k, g in f.groupby(by)}


def _by(career, d: pd.DataFrame, by: str, season_of) -> list:
    """(value, the numbers of its rows) for every section (or season, `season_of` as in _seasons) of these rows' matches, in the order they first come."""
    said = of_matches(career, by)
    if by == "season" and season_of is not None:
        other = season_of.to_dict() if isinstance(season_of, pd.Series) else dict(season_of)
        said = {i: (other[i] if i in other and other[i] == other[i] and other[i] is not None else v) for i, v in said.items()}
    at: dict = {}
    for n, i in enumerate(d.match_id.tolist()):
        if i in said:
            at.setdefault(said[i], []).append(n)
    return [(k, np.array(v)) for k, v in at.items()]


def _last_best(k: np.ndarray) -> int:
    """Where the highest value stands, the last one when several do."""
    return len(k) - 1 - int(np.argmax(k[::-1]))


def batting_record(career, ids, player: str, by: str = "section", season_of=None) -> pd.DataFrame:
    """A player's standard batting figures, one row per section (or season).
    The columns are the same whatever the format, so every section reads alike."""
    b = of_player(career, "batting", player, ids)
    field = _fielded(career, ids, player, by, season_of)
    mid, did, out_, runs_, balls_, fours, sixes = (b[c].to_numpy() for c in ("match_id", "did_bat", "out", "runs", "balls", "fours", "sixes"))
    did, out_ = did.astype(bool), out_.astype(bool)
    rows = []
    for key, at in _by(career, b, by, season_of):
        games = len(set(mid[at].tolist()))
        at = at[did[at]]
        r, o = runs_[at], out_[at]
        outs, runs, balls = int(o.sum()), int(r.sum()), int(balls_[at].sum())
        top = _last_best(r * 2 + ~o) if len(at) else None
        ct, st = field.get(key, (0, 0))
        rows.append({by: key, "Mat": games, "Inns": len(at), "NO": len(at) - outs, "Runs": runs,
                     "HS": f"{int(r[top])}{'' if o[top] else '*'}" if len(at) else "–",
                     "Avg": runs / outs if outs else np.nan, "BF": balls, "SR": runs / balls * 100 if balls else np.nan,
                     "100": int((r >= 100).sum()), "50": int(((r >= 50) & (r < 100)).sum()),
                     "0": int(((r == 0) & o).sum()), "4s": int(fours[at].sum()), "6s": int(sixes[at].sum()), "Ct": ct, "St": st})
    cols = [by, "Mat", "Inns", "NO", "Runs", "HS", "Avg", "BF", "SR", "100", "50", "0", "4s", "6s", "Ct", "St"]
    return pd.DataFrame(rows, columns=cols)


def bowling_record(career, ids, player: str, by: str = "section", season_of=None) -> pd.DataFrame:
    """A player's standard bowling figures, one row per section (or season),
    with the same columns in every format. Maidens are only printed on
    longer-format cards and dot balls only on T20 cards, so the other one
    shows as blank."""
    w = of_player(career, "bowling", player, ids)
    appeared = of_player(career, "batting", player, ids) if len(w) else None
    games = {} if appeared is None else {k: len(set(appeared.match_id.to_numpy()[at].tolist())) for k, at in _by(career, appeared, by, season_of)}
    mid, balls_, runs_, wkts_ = (w[c].to_numpy() for c in ("match_id", "balls", "runs", "wickets"))
    maidens, dots_ = (w[c].to_numpy(dtype=float, na_value=np.nan) for c in ("maidens", "dots"))
    rows = []
    for key, at in _by(career, w, by, season_of):
        at = at[balls_[at] > 0]
        if not len(at):
            continue
        b, r, k = balls_[at], runs_[at], wkts_[at]
        balls, runs, wkts = int(b.sum()), int(r.sum()), int(k.sum())
        best = _last_best(k * 1000 - r)
        # their figures in each match, the matches by their codes (the last of them when two are level)
        m_at, m_ids = pd.factorize(mid[at], sort=True)
        mk, mr = (np.bincount(m_at, x.astype("float64"), len(m_ids)).astype("int64") for x in (k, r))
        bm = _last_best(mk * 1000 - mr)
        mdn, dots = (x[at][~np.isnan(x[at])] for x in (maidens, dots_))
        rows.append({by: key, "Mat": games.get(key, 0), "Inns": len(at),
                     "Overs": _overs(balls), "Balls": balls,
                     "Mdns": int(mdn.sum()) if len(mdn) else np.nan, "Dots": int(dots.sum()) if len(dots) else np.nan,
                     "Runs": runs, "Wkts": wkts, "BBI": f"{int(k[best])}/{int(r[best])}",
                     "BBM": f"{int(mk[bm])}/{int(mr[bm])}",
                     "Avg": runs / wkts if wkts else np.nan, "Econ": runs / balls * 6,
                     "SR": balls / wkts if wkts else np.nan,
                     "4w": int(((k >= 4) & (k < 5)).sum()), "5w": int((k >= 5).sum()),
                     "10m": int((mk >= 10).sum())})
    cols = [by, "Mat", "Inns", "Overs", "Balls", "Mdns", "Dots", "Runs", "Wkts", "BBI", "BBM", "Avg", "Econ", "SR", "4w", "5w", "10m"]
    return pd.DataFrame(rows, columns=cols)


def how_out(inns: pd.DataFrame) -> pd.Series:
    out = inns[inns.out]
    return out.how_out.value_counts()


def consistency(inns: pd.DataFrame, fmt_kind: str) -> dict:
    """How reliably a batter gets going: share of innings past a 'decent score'
    (20 in T20, 30 in one-day, 50 in multi-day), and how often 50s become 100s."""
    from .stats import bars_for
    if inns.empty:
        return {}
    bar = bars_for(fmt_kind)["decent"]
    fifties = int(((inns.runs >= 50) & (inns.runs < 100)).sum())
    hundreds = int((inns.runs >= 100).sum())
    return {
        "bar": bar,
        "past_bar_pct": float((inns.runs >= bar).mean() * 100),
        "single_figures_pct": float(((inns.runs < 10) & inns.out).mean() * 100),
        "golden_ducks": int(((inns.runs == 0) & (inns.balls == 1) & inns.out).sum()),      # (out first ball: run out without facing one isn't it)
        "conversion_pct": float(hundreds / (fifties + hundreds) * 100) if fifties + hundreds else np.nan,
    }


# --------------------------------------------------------------------------- #
# Match-ups
# --------------------------------------------------------------------------- #


def nemesis(career, ids, player: str) -> pd.DataFrame:
    """Bowlers who have dismissed this batter, most often first."""
    from .keep import on_career
    b = of_player(career, "batting", player, ids, only="out")
    bowlers = on_career(career, ("everyone_who_bowled",), lambda: set(career.bowling.player))
    n = sorted(Counter(x for x in b.bowler.tolist() if x in bowlers and x != "").items(), key=lambda q: (-q[1], q[0]))
    return pd.DataFrame(dict(bowler=pd.Series([x for x, _ in n], dtype=b.bowler.dtype), dismissals=pd.Series([k for _, k in n], dtype="int64")))


def bunnies(career, ids, player: str) -> pd.DataFrame:
    """Batters this bowler has dismissed, most often first, with their batting position."""
    b = got_out(career, player, ids)
    g = Grouped(b, "player")
    return pd.DataFrame(dict(player=g.keys, dismissals=g.size(), usual_position=g.median("position"))).sort_values("dismissals", ascending=False, kind="stable").reset_index(drop=True)


def wicket_quality(career, ids, player: str) -> dict:
    """Which part of the order a bowler's wickets come from."""
    b = got_out(career, player, ids)
    if b.empty:
        return {}
    pos = b.position
    return {"top_order": int((pos <= 3).sum()), "middle_order": int(((pos >= 4) & (pos <= 7)).sum()),
            "tail": int((pos >= 8).sum()), "total": int(len(b)),
            "top_seven_pct": float((pos <= 7).mean() * 100)}


def wicket_types(career, ids, player: str) -> pd.Series:
    b = got_out(career, player, ids)
    return b.how_out.value_counts()


# --------------------------------------------------------------------------- #
# Teams
# --------------------------------------------------------------------------- #


def team_matches(career, ids, team: str) -> pd.DataFrame:
    m = career.matches[career.matches.match_id.isin(ids) & ((career.matches.home == team) | (career.matches.away == team))]
    m = m.sort_values(["date", "match_id"]).copy()
    m["opponent"] = np.where(m.home == team, m.away, m.home)
    m["venue"] = np.where(m.neutral, "neutral", np.where(m.home == team, "home", "away"))
    m["outcome"] = np.select([m.winner == team, m.winner == m.opponent, m.result_type == "draw", m.result_type == "tie"],
                             ["W", "L", "D", "T"], "NR")
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)]
    for side, label in ((True, "for"), (False, "against")):
        x = inn[(inn.team == team) == side].groupby("match_id")
        m[f"runs_{label}"] = m.match_id.map(x.runs.sum())
        m[f"wkts_{label}"] = m.match_id.map(x.wickets.sum())
    return m.reset_index(drop=True)


def team_record(tm: pd.DataFrame) -> dict:
    n = len(tm)
    c = tm.outcome.value_counts()
    rf, ra = tm.runs_for.sum(), tm.runs_against.sum()
    wf, wa = tm.wkts_for.sum(), tm.wkts_against.sum()
    return {"played": n, "won": int(c.get("W", 0)), "lost": int(c.get("L", 0)), "drawn": int(c.get("D", 0)),
            "tied": int(c.get("T", 0)), "no_result": int(c.get("NR", 0)),
            "win_pct": win_pct(*(int(c.get(k, 0)) for k in "WLD")),
            "runs_per_wicket_for": rf / wf if wf else np.nan, "runs_per_wicket_against": ra / wa if wa else np.nan}


def streaks(outcomes: list[str]) -> dict:
    """Current streak and the longest winning / losing runs (stats.result_runs)."""
    from .stats import result_runs
    runs = result_runs(outcomes)
    most = lambda o: max((r["n"] for r in runs if r["o"] == o), default=0)          # noqa: E731
    return {"current": (runs[-1]["o"], runs[-1]["n"]) if runs else (None, 0), "longest_win": most("W"), "longest_loss": most("L"), "last5": outcomes[-5:]}


def opening_partnerships(career, ids, team: str) -> pd.DataFrame:
    """Opening stands with the two openers' names (positions 1 and 2)."""
    inn = begun_in(career)[begun_in(career).match_id.isin(ids) & (begun_in(career).team == team)]
    inn = inn[(inn.balls > 0) | (inn.runs > 0) | (inn.wickets > 0)]           # (an innings that never began has no opening stand, as in partnerships.py)
    bat = career.batting.set_index(["match_id", "innings_no", "position"]).player
    fow1 = career.fow[career.fow.wicket == 1].set_index(["match_id", "innings_no"]).score
    rows = []
    for _, r in inn.iterrows():
        k = (r.match_id, r.innings_no)
        stand = fow1.get(k, r.runs)  # no wicket fell: the whole innings was the opening stand
        unbroken = k not in fow1.index
        a, b = bat.get((*k, 1), ""), bat.get((*k, 2), "")
        rows.append(dict(match_id=r.match_id, innings_no=r.innings_no, pair=" & ".join(sorted([a, b])), runs=int(stand),
                         unbroken=unbroken))
    d = pd.DataFrame(rows, columns=["match_id", "innings_no", "pair", "runs", "unbroken"]).astype({"unbroken": bool})
    return d.merge(career.matches[["match_id", "date", "home", "away", "section"]], on="match_id")


def partnership_by_wicket(career, ids, team: str) -> pd.DataFrame:
    """The team's stands for each wicket (1st, 2nd, …): how many, the average and the best, unbroken stands at the
    end of an innings included (see partnerships.by_wicket)."""
    from . import partnerships as P
    s = P.stands(career, ids)
    return P.by_wicket(s[s.team == team])


def collapses(career, ids, team: str, wickets: int = 4, runs: int = 30) -> pd.DataFrame:
    """`_collapses` kept for this career, these matches and this team (a page's headlines ask for the same match's
    collapses several times over): a copy each time."""
    from .keep import ids_key, on_career
    if not hasattr(career, "matches"):
        return _collapses(career, ids, team, wickets, runs)
    return on_career(career, ("collapses", ids_key(ids), team, wickets, runs),
                     lambda: _collapses(career, ids, team, wickets, runs)).copy()


def _collapses(career, ids, team: str, wickets: int = 4, runs: int = 30) -> pd.DataFrame:
    """Innings where the team lost `wickets` or more for `runs` or fewer (the
    longest such run in each innings)."""
    inn = begun_in(career)[begun_in(career).match_id.isin(ids) & (begun_in(career).team == team)]
    # (only these matches' falls: grouping the whole career's was most of the time for one match)
    fow = career.fow[career.fow.match_id.isin(inn.match_id)].groupby(["match_id", "innings_no"])
    out = []
    for _, r in inn.iterrows():
        try:
            f = fow.get_group((r.match_id, r.innings_no)).sort_values("wicket", kind="stable")
        except KeyError:
            continue
        scores = [0] + list(f.score)  # score when each wicket fell, with the start of the innings
        best = None
        for i in range(len(scores)):
            for j in range(len(scores) - 1, i, -1):
                if j - i >= wickets and scores[j] - scores[i] <= runs:
                    if best is None or (j - i, -(scores[j] - scores[i])) > (best[1] - best[0], -(best[3] - best[2])):
                        best = (i, j, scores[i], scores[j])
                    break
        if best:
            i, j, a, b = best
            out.append(dict(match_id=r.match_id, innings_no=r.innings_no, from_score=f"{a}/{i}", to_score=f"{b}/{j}",
                            wickets=j - i, runs=b - a, total=f"{r.runs:,}/{r.wickets}" if not r.all_out else f"{r.runs:,}"))
    d = pd.DataFrame(out, columns=["match_id", "innings_no", "from_score", "to_score", "wickets", "runs", "total"])
    return d.merge(career.matches[["match_id", "date", "home", "away", "section"]], on="match_id")


def batting_depth(career, ids, team: str) -> pd.DataFrame:
    """Share of the team's bat runs from the top order (1-3), middle (4-7) and tail (8-11); no share at all (not 0%)
    for a team without a run here, so it never pulls down an average of teams."""
    b = rows_of(career, career.batting, "team", team, ids, "did_bat")
    group = pd.cut(b.position, [0, 3, 7, 11], labels=["Top order (1–3)", "Middle order (4–7)", "Tail (8–11)"])
    t = b.groupby(group, observed=False).runs.sum()
    return pd.DataFrame({"group": t.index.astype(str), "runs": t.values,
                         "share": (t / t.sum() * 100).values if t.sum() else np.nan})


STRENGTH_PRIOR = 4  # games: every side starts as if it had won 2 and lost 2


def team_strength(career, ids) -> dict[str, float]:
    """Win % of every team in the selected matches (used to split opponents into the stronger and weaker half): won out of won, lost and drawn, as everywhere
    (ties and washed-out matches were counted as games not won until 31 December), pulled towards 50% as if each side had already won 2 and lost 2, so one win in one game doesn't make a side
    strong: 1 from 1 is 60%, 9 from 12 is 69%."""
    m = career.matches[career.matches.match_id.isin(ids)]
    played: dict = {}
    won: dict = {}
    for home, away, winner, how in zip(m.home.tolist(), m.away.tolist(), m.winner.tolist(), m.result_type.tolist()):       # (counted in one go: 24 December, a table cut out for every side, for every page)
        for team in dict.fromkeys((home, away)):
            played[team] = played.get(team, 0) + (how in ("win", "draw"))
            if winner == team:
                won[team] = won.get(team, 0) + 1
    return {team: (won.get(team, 0) + STRENGTH_PRIOR / 2) / (n + STRENGTH_PRIOR) * 100 for team, n in played.items()}


def opposition_strength(inns: pd.DataFrame, strength: dict[str, float]) -> pd.Series:
    """'Stronger half' / 'Weaker half' for each row's opposition."""
    if not strength:
        return pd.Series([], dtype=str)
    median = float(np.median(list(strength.values())))
    return inns.opposition.map(lambda t: "Stronger half" if strength.get(t, 0) > median else "Weaker half")


def keepers(career, ids, team: str | None = None) -> pd.DataFrame:
    """Players who have made a stumping, i.e. wicketkeepers. The scorecards
    don't mark the keeper, so a stumping is the only reliable sign."""
    f = career.fielding[career.fielding.match_id.isin(ids) & career.fielding.resolved & (career.fielding.kind == "stumped")]
    if team:
        f = f[f.team == team]
    return (f.groupby(["player", "team"]).size().rename("stumpings").reset_index()
            .sort_values("stumpings", ascending=False, kind="stable").reset_index(drop=True))


def position_record(career, ids, player: str) -> pd.DataFrame:
    """A player's batting at each position group, next to the average batter
    at that position in the same matches."""
    from .stats import POSITION_GROUPS
    b = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat]
    rows = []
    for label, pos in POSITION_GROUPS.items():
        here = b[b.position.isin(pos)]
        me = here[here.player == player]
        if me.empty:
            continue
        outs, all_outs = int(me.out.sum()), int(here.out.sum())
        rows.append(dict(group=label, innings=len(me), runs=int(me.runs.sum()), outs=outs,
                         average=me.runs.sum() / outs if outs else np.nan,
                         strike_rate=me.runs.sum() / me.balls.sum() * 100 if me.balls.sum() else np.nan,
                         section_average=here.runs.sum() / all_outs if all_outs else np.nan))
    return pd.DataFrame(rows, columns=["group", "innings", "runs", "outs", "average", "strike_rate", "section_average"])


# balls bowled per match that make someone "a bowler" in each format
BOWLER_BALLS = {"t20": 9, "one": 24, "multi": 60}


def role_labels(career, ids, kind: str, min_matches: int = 3) -> pd.DataFrame:
    """A role for each player in the selected matches, from what they actually
    did there, plus a few style tags measured against the other players.

    role: Opener / Top order / Middle order / Finisher (limited overs) or Lower order / Tail
          for batters; Bowler; All-rounder; with Wicketkeeper for anyone who made a stumping.
    Worked out once for the same matches (kept with the career): every player's page asks for the same ones."""
    from .keep import ids_key, on_career
    return on_career(career, ("role_labels", ids_key(ids), kind, min_matches),
                     lambda: _role_labels(career, ids, kind, min_matches)).copy()


def _role_labels(career, ids, kind: str, min_matches: int = 3) -> pd.DataFrame:
    cols = ["player", "role", "tags", "usual_position", "matches"]
    bat = career.batting[career.batting.match_id.isin(ids)]
    if bat.empty:
        return pd.DataFrame(columns=cols)
    bowl = career.bowling[career.bowling.match_id.isin(ids)]
    batted = bat[bat.did_bat]
    of, bt, bw = Grouped(bat, "player"), Grouped(batted, "player"), Grouped(bowl[bowl.balls > 0], "player")
    matches, listed = pd.Series(of.nunique("match_id"), of.keys), Grouped(named_eleven(career, bat), "player")
    pos = pd.Series(listed.median("position"), listed.keys)      # (where they're listed, batting or not; one who only bowled, before a side that never batted, comes last)
    b = pd.DataFrame(dict(inns=bt.size(), runs=bt.sum("runs"), balls=bt.sum("balls"), outs=bt.sum("out"), bdry=bt.sum("fours"), six=bt.sum("sixes")), bt.keys)
    b["bdry_runs"] = 4 * b.bdry + 6 * b.six
    w = pd.DataFrame(dict(spells=bw.size(), balls=bw.sum("balls"), runs=bw.sum("runs"), wkts=bw.sum("wickets")), bw.keys)
    top7 = batted[batted.position <= 7]
    per_inns_top7 = top7.runs.sum() / len(top7) if len(top7) else 0
    stumpers = set(career.fielding[career.fielding.match_id.isin(ids) & career.fielding.resolved
                                   & (career.fielding.kind == "stumped")].player)
    limited = kind != "multi"
    # style thresholds among regulars
    reg_b = b[b.inns >= 5].copy()
    reg_b["avg"] = reg_b.runs / reg_b.outs.replace(0, np.nan)
    reg_b["sr"] = reg_b.runs / reg_b.balls.replace(0, np.nan) * 100
    reg_b["bpct"] = reg_b.bdry_runs / reg_b.runs.replace(0, np.nan)
    reg_w = w[w.spells >= 5].copy()
    reg_w["sr"] = reg_w.balls / reg_w.wkts.replace(0, np.nan)
    reg_w["econ"] = reg_w.runs / reg_w.balls * 6
    q = lambda s, p: s.quantile(p) if s.notna().any() else np.nan  # noqa: E731
    # the thresholds are the same for every player: worked out once (they were worked out again for each player)
    b_bpct75, b_sr50, b_avg75 = q(reg_b.bpct, 0.75), q(reg_b.sr, 0.5), q(reg_b.avg, 0.75)
    w_sr25, w_econ25 = q(reg_w.sr, 0.25), q(reg_w.econ, 0.25)
    rows = []
    # (each figure of each player looked up by name: from plain lists, 24 December)
    of = lambda t, *cols: dict(zip(t.index.tolist(), zip(*(t[c].tolist() for c in cols))))   # noqa: E731
    place, sent, made = dict(zip(pos.index.tolist(), pos.tolist())), of(w, "balls"), of(b, "runs", "inns")
    bat_style, bowl_style = of(reg_b, "bpct", "sr", "avg"), of(reg_w, "sr", "econ")
    for p, n in zip(matches.index.tolist(), matches.tolist()):
        if n < min_matches:
            continue
        up = float(place.get(p, 11))
        bowls = p in sent and sent[p][0] / n >= BOWLER_BALLS[kind]
        rpi = made[p][0] / made[p][1] if p in made and made[p][1] else 0
        bats = up <= 7.5 and rpi >= 0.6 * per_inns_top7
        if bowls and bats:
            role = "All-rounder"
        elif bowls:
            role = "Bowler"
        elif up <= 2.5:  # opened in at least half their games
            role = "Opener"
        elif up <= 3:
            role = "Top order"
        elif up <= 5:
            role = "Middle order"
        elif up <= 7:
            role = "Finisher" if limited else "Lower order"
        else:
            role = "Tail"
        tags = []
        if p in stumpers:
            tags.append("Wicketkeeper")
        if p in bat_style:
            bpct, sr, avg = bat_style[p]
            if limited and bpct >= b_bpct75 and sr >= b_sr50:
                tags.append("Big hitter")
            if avg >= b_avg75 and sr < b_sr50:
                tags.append("Anchor")
        if p in bowl_style:
            sr, econ = bowl_style[p]
            if sr <= w_sr25:
                tags.append("Strike bowler")
            if limited and econ <= w_econ25:
                tags.append("Economist")
        rows.append(dict(player=p, role=role, tags=tags, usual_position=up, matches=int(n)))
    return pd.DataFrame(rows, columns=cols)


BALL_QUOTA = {"T20": 120, "T20I": 120, "The Hundred": 100, "ODI": 300, "List A": 300}
NRR_COLUMNS = ["match_id", "innings_no", "team", "opposition", "runs", "balls"]


def nrr_innings(career, ids) -> pd.DataFrame:
    """Each limited-overs innings as it counts for net run rate, by the ICC's rules as far as a scorecard shows them:
    a game with no result doesn't count; a side bowled out is charged its full overs (in a game shortened by rain,
    the overs it was allowed); and in a game decided by the rain rule, the side batting first is credited with the
    rain-rule par score (the other side's runs and the margin) off the overs the other side faced or was allowed.
    Where a chase was won against a revised target the scorecard doesn't give that target, so both sides keep
    their own runs and overs."""
    m = career.matches[career.matches.match_id.isin(ids) & career.matches.format.isin(list(BALL_QUOTA))
                       & (career.matches.result_type != "no result")]
    if m.empty:
        return pd.DataFrame(columns=NRR_COLUMNS)
    inn = begun_in(career)[begun_in(career).match_id.isin(m.match_id)].sort_values(["match_id", "innings_no"])
    bw = career.bowling[career.bowling.match_id.isin(m.match_id)]
    most = bw.groupby(["match_id", "innings_no"]).balls.max()  # the most balls any one bowler sent down
    # (plain dictionaries, one pass over each table: a match's details, its innings in order)
    most = dict(zip(most.index, most))
    rain = dict(zip(m.match_id, m["rain"])) if "rain" in m else {}
    info = {r.match_id: r for r in m.itertuples(index=False)}
    by_match: dict = {}
    for i in inn.itertuples():
        by_match.setdefault(i.match_id, []).append(i)
    rows = []
    for mid, g in by_match.items():
        r = info[mid]
        quota = BALL_QUOTA[r.format]
        shortened = bool(rain.get(mid, False))

        def cut_short(i):  # stopped short of its overs, not bowled out, and not a chase that got there
            return (not i.all_out and i.balls < quota
                    and not (i is g[-1] and r.result_type == "win" and r.winner == i.team))

        def allowed(i):
            if not i.all_out:
                return int(i.balls)
            if not shortened:
                return quota
            others = [o for o in g if o is not i and cut_short(o)]
            if others:  # a game shortened for both sides
                return int(others[0].balls)
            mx = most.get((mid, i.innings_no), np.nan)
            return int(max(i.balls, min(quota, 5 * mx))) if mx == mx and mx > 0 else quota

        figs = {i.innings_no: [int(i.runs), allowed(i)] for i in g}
        if (len(g) == 2 and str(r.margin_note).startswith("Rain-affected") and r.result_type == "win"
                and r.margin_runs == r.margin_runs):
            t1, t2 = g
            par = int(t2.runs) + int(r.margin_runs) if r.winner == t1.team else int(t2.runs) - int(r.margin_runs)
            figs[t1.innings_no] = [par, allowed(t2)]
        for i in g:
            rows.append((mid, i.innings_no, i.team, i.opposition, *figs[i.innings_no]))
    return pd.DataFrame(rows, columns=NRR_COLUMNS)


TEAM_TABLE_COLUMNS = ["team", "played", "won", "lost", "drawn", "tied", "decided", "win_pct", "rpw_for", "rpw_against", "rr_for",
                      "rr_against", "nrr", "first_innings_avg", "wkts_per_match", "conceded", "bowled", "taken",
                      "fielded", "lost_wkts", "faced", "first_n"]      # (what each figure is out of, so several competitions add up fairly: teamlook.against)


def team_table(career, ids, venue: str = "all") -> pd.DataFrame:
    """One row per team in the selected matches: results, runs per wicket,
    run rates and (limited overs) net run rate. `venue` = all / home / away,
    from each team's own point of view. (Worked out for every team at once: each match seen from each side.)"""
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.empty:
        return pd.DataFrame([], columns=TEAM_TABLE_COLUMNS)
    rain = m["rain"].astype(bool) if "rain" in m else pd.Series(False, index=m.index)
    sides = pd.concat([m.assign(_team=m.home, _at_home=True, _rain=rain),
                       m.assign(_team=m.away, _at_home=False, _rain=rain)], ignore_index=True)
    sides = sides.drop_duplicates(["match_id", "_team"])
    if venue == "home":
        sides = sides[sides._at_home & ~sides.neutral.astype(bool)]
    elif venue == "away":
        sides = sides[~sides._at_home & ~sides.neutral.astype(bool)]
    if sides.empty:
        return pd.DataFrame([], columns=TEAM_TABLE_COLUMNS)
    t = sides._team
    res = pd.DataFrame({"team": t, "played": 1, "won": sides.winner == t,
                        "lost": (sides.winner != t) & (sides.winner != ""), "drawn": sides.result_type == "draw",
                        "tied": sides.result_type == "tie", "limited": sides.format.isin(list(BALL_QUOTA))})
    g = res.groupby("team").agg(played=("played", "sum"), won=("won", "sum"), lost=("lost", "sum"),
                                drawn=("drawn", "sum"), tied=("tied", "sum"), limited=("limited", "all"))
    whole = sides[(sides.result_type != "no result") & ~sides._rain.astype(bool)][["match_id", "_team"]]
    keys = sides[["match_id", "_team"]]
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)][["match_id", "team", "opposition", "innings_no", "runs", "wickets", "balls"]]
    bat = inn.merge(keys, left_on=["match_id", "team"], right_on=["match_id", "_team"])
    bowl = inn.merge(keys, left_on=["match_id", "opposition"], right_on=["match_id", "_team"])
    first = bat[bat.innings_no == 1].merge(whole, on=["match_id", "_team"])
    sb = bat.groupby("_team")[["runs", "wickets", "balls"]].sum()
    sw = bowl.groupby("_team")[["runs", "wickets", "balls"]].sum()
    nw = bowl.groupby("_team").size()
    fm = first.groupby("_team").runs.agg(["sum", "size"])
    q = nrr_innings(career, ids)
    nf = q.merge(keys, left_on=["match_id", "team"], right_on=["match_id", "_team"]).groupby("_team")[["runs", "balls"]].sum()
    na = q.merge(keys, left_on=["match_id", "opposition"], right_on=["match_id", "_team"]).groupby("_team")[["runs", "balls"]].sum()

    def get(frame, team, col):
        return int(frame.at[team, col]) if team in frame.index else 0

    rows = []
    for team in sorted(set(m.home) | set(m.away)):
        if team not in g.index:
            continue
        n, won = int(g.at[team, "played"]), int(g.at[team, "won"])
        br, bw_, bb = get(sb, team, "runs"), get(sb, team, "wickets"), get(sb, team, "balls")
        wr, ww, wb = get(sw, team, "runs"), get(sw, team, "wickets"), get(sw, team, "balls")
        nfr, nfb, nar, nab = get(nf, team, "runs"), get(nf, team, "balls"), get(na, team, "runs"), get(na, team, "balls")
        fn = get(fm, team, "size")
        rows.append(dict(
            team=team, played=n, won=won, lost=int(g.at[team, "lost"]),
            drawn=int(g.at[team, "drawn"]), tied=int(g.at[team, "tied"]),
            decided=won + int(g.at[team, "lost"]) + int(g.at[team, "drawn"]), win_pct=win_pct(won, int(g.at[team, "lost"]), int(g.at[team, "drawn"])),
            # no wickets or no balls: nothing to divide by, so no figure ("–"), never the runs themselves
            rpw_for=_per(np.int64(br), np.int64(bw_)), rpw_against=_per(np.int64(wr), np.int64(ww)),
            rr_for=_per(np.int64(br), np.int64(bb), 6), rr_against=_per(np.int64(wr), np.int64(wb), 6),
            nrr=(np.int64(nfr) / max(np.int64(nfb), 1) - np.int64(nar) / max(np.int64(nab), 1)) * 6
            if bool(g.at[team, "limited"]) else np.nan,
            first_innings_avg=np.float64(get(fm, team, "sum")) / fn if fn else np.nan,
            wkts_per_match=np.int64(ww) / n,
            # what the bowling figures are made from (for "how it's worked out")
            conceded=wr, bowled=wb, taken=ww, fielded=int(nw.get(team, 0)), lost_wkts=bw_, faced=bb, first_n=fn))
    return pd.DataFrame(rows, columns=TEAM_TABLE_COLUMNS)


def _per(top, bottom, times: float = 1) -> float:
    return top / bottom * times if bottom else np.nan

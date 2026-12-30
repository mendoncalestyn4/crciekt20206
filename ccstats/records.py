"""Records for one section (or one section and season), and the "New record!"
check for matches that have just been added."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import partnerships as P
from . import whobatted as WB
from .analysis import _overs
from .stats import begun_in, counted


def _label(m: pd.DataFrame) -> pd.DataFrame:
    return m[["match_id", "date", "season", "home", "away", "source"]]


def records(career, ids, top: int = 10) -> dict[str, pd.DataFrame]:
    """Top-`top` lists, worked out from these matches only (kept under their exact contents: keep.by_matches); a copy
    each time."""
    from .keep import by_matches
    got = by_matches(career, "records", ids, lambda: _records(career, ids, top), ("ccstats.records",), extra=top)
    return {k: v.copy() for k, v in got.items()}


def steps(career, ids) -> dict[str, pd.DataFrame]:
    """The same lists (the same columns, `rank` left at 0), but in place of the best of all: every time the record was set or beaten, in the order of the matches."""
    return _records(career, ids, 0, True)


def of_team(career, ids, team: str) -> dict[str, pd.DataFrame]:
    """One side's own best in each of the lists (a row each; the sum is kept under these matches, as the lists themselves)."""
    from .keep import by_matches
    return by_matches(career, "records_of", ids, lambda: _records(career, ids, 1, of=team), ("ccstats.records",), extra=team)


def _beaten(career, name: str, d: pd.DataFrame, sort: np.ndarray, ascending: bool) -> np.ndarray:
    """The rows that set or beat a record, one after the other: by match date, as record books are (files saved out of order don't jumble it), the same day in the order
    played; equalling a record isn't beating it. What has to be beaten: the score itself (150* only equals 150) and the wickets (fewer runs conceded don't beat the
    same number of wickets in a season); best figures do count fewer runs (7/40 beats 7/50)."""
    from .keep import on_career
    pos = on_career(career, ("played_at",), lambda: {i: n for n, i in enumerate(played_order(career).match_id.tolist())})
    better = sort if ascending else -sort
    order = np.lexsort((np.arange(len(d)), better, np.array([pos[i] for i in d.match_id.tolist()]), d.date.to_numpy()))
    v = sort // 2 if name == "Highest individual scores" else -(-sort // 100000) if name == "Most wickets in a season" else sort
    v = (-v if ascending else v)[order]
    return order[np.concatenate([[True], v[1:] > np.maximum.accumulate(v)[:-1]])]


def _records(career, ids, top: int = 10, timeline: bool = False, of: str | None = None) -> dict[str, pd.DataFrame]:
    """Top-`top` lists.  Every frame has: rank, holder, value (text), sort, team,
    against, date, match_id, source. Ranks share a place on equal values. (`timeline`: `steps`; `of`: only this side's.)"""
    m = career.matches[career.matches.match_id.isin(ids)]
    lab = _label(m)
    inn = begun_in(career)[begun_in(career).match_id.isin(ids)].merge(lab, on="match_id")
    bat = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat].merge(lab, on="match_id")
    bowl = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)].merge(lab, on="match_id")
    out: dict[str, pd.DataFrame] = {}

    def finish(name, d, holder, value, sort, team, against, ascending=False, rank_by=None):
        """One list: `sort` and `rank_by` a number for each row of `d`; `holder`, `value`, `team` and `against` a column's name, or a function that says it for the rows it's
        given: only for those that are in the list (24 December: said for every innings ever played, the record books of every competition together took ten seconds)."""
        if of is not None:
            theirs = (d[team] == of).to_numpy(dtype=bool)
            d, sort, rank_by = d[theirs], sort[theirs], None if rank_by is None else rank_by[theirs]
        if not ascending and name != "Innings wins":          # (nothing is nobody's record: "0 (2028)" was the first most wickets in a season, held by a bowler whose only game brought none: 30 December)
            some = ((sort if rank_by is None else rank_by) > 0).to_numpy(dtype=bool)
            if not some.all():
                d, sort, rank_by = d[some], sort[some], None if rank_by is None else rank_by[some]
        if d.empty:
            return
        # the rows found first, from the two numbers they're ordered by; only those rows are then made up
        keys = pd.DataFrame({"sort": list(sort), "date": d.date.to_numpy()})
        at = _beaten(career, name, d, keys["sort"].to_numpy(), ascending) if timeline else \
            keys.sort_values(["sort", "date"], ascending=[ascending, True]).head(top).index.to_numpy()
        x = d.iloc[at]
        said = lambda how: x[how].tolist() if isinstance(how, str) else list(how(x))   # noqa: E731
        sort_ = keys["sort"].iloc[at].tolist()
        f = pd.DataFrame({"holder": said(holder), "value": said(value), "sort": sort_, "team": said(team), "against": said(against), "date": x.date.tolist(),
                          "match_id": x.match_id.tolist(), "source": x.source.tolist(), "_r": rank_by.iloc[at].tolist() if rank_by is not None else sort_})
        if timeline:
            f.insert(0, "rank", 0)
        else:
            f = f.sort_values(["sort", "date"], ascending=[ascending, True]).head(top)  # equal: the earlier one first
            # the rank is on the number the record is (150* and 150 share it; 60 wickets whatever they cost)
            f.insert(0, "rank", f["_r"].round(9).rank(method="min", ascending=ascending).astype(int))
        f = f.drop(columns="_r")
        out[name] = f.reset_index(drop=True)
    nobody = lambda x: [""] * len(x)   # noqa: E731

    # ---- team
    total = lambda x: [f"{r:,}" if a else f"{r:,}/{w}{'d' if dec else ''}" for r, w, a, dec in zip(x.runs, x.wickets, x.all_out, x.declared)]   # noqa: E731
    finish("Highest team totals", inn, "team", total, inn.runs, "team", "opposition")
    lo = inn[inn.all_out]
    finish("Lowest completed totals", lo, "team", total, lo.runs, "team", "opposition", ascending=True)
    # innings wins have their own list below (an innings and 102 runs isn't a 102-run win)
    w = m[(m.result_type == "win") & m.margin_runs.notna() & ~m.innings_win.fillna(False).astype(bool)].merge(
        lab[["match_id"]], on="match_id")
    finish("Biggest wins by runs", w, "winner", lambda x: [counted(r, "run") for r in x.margin_runs], w.margin_runs, "winner", "loser")
    inns_w = m[(m.result_type == "win") & m.innings_win.fillna(False).astype(bool)]
    if len(inns_w):
        finish("Innings wins", inns_w, "winner", lambda x: [f"inns & {counted(r, 'run')}" if pd.notna(r) else "an innings" for r in x.margin_runs],
               inns_w.margin_runs.fillna(0), "winner", "loser")
    # ---- batting
    finish("Highest individual scores", bat, "player", lambda x: [f"{r}{'' if o else '*'} ({b})" for r, o, b in zip(x.runs, x.out, x.balls)],
           bat.runs * 2 + (~bat.out), "team", "opposition", rank_by=bat.runs)
    six = bat[bat.sixes > 0]
    finish("Most sixes in an innings", six, "player", lambda x: [f"{s} ({r}{'' if o else '*'})" for s, r, o in zip(x.sixes, x.runs, x.out)],
           six.sixes, "team", "opposition")
    season_runs = bat.groupby(["player", "season"]).agg(runs=("runs", "sum"), inns=("runs", "size"), team=("team", "last"),
                                                        date=("date", "max"), match_id=("match_id", "last"),
                                                        source=("source", "last")).reset_index()
    finish("Most runs in a season", season_runs, "player", lambda x: [f"{r:,} ({n} inns, {s})" for r, n, s in zip(x.runs, x.inns, x.season)],
           season_runs.runs, "team", nobody)
    # ---- chases seen home (round 8, idea 13): not out at the end of a won white-ball chase with real runs
    from .stats import finished_chase
    done = bat[finished_chase(career, bat)]
    if len(done):
        fc = done.sort_values("date", kind="stable").groupby("player").agg(n=("runs", "size"), team=("team", "last"), date=("date", "max"),
                                                            match_id=("match_id", "last"), source=("source", "last"),
                                                            best=("runs", "max")).reset_index()
        finish("Most chases finished", fc, "player", lambda x: [f"{n} (best {b}*)" for n, b in zip(x.n, x.best)], fc.n, "team", nobody)
    # ---- bowling
    fig = bowl.assign(k=bowl.wickets * 1000 - bowl.runs)
    finish("Best bowling in an innings", fig, "player",
           lambda x: [f"{w}/{r} ({_overs(b) if not c else counted(b, 'ball')})" for w, r, b, c in zip(x.wickets, x.runs, x.balls, x.counted_in_balls)],
           fig.k, "team", "opposition")
    if m.format.isin(["Test", "First-class"]).any():
        bm = bowl.groupby(["match_id", "player"]).agg(wickets=("wickets", "sum"), runs=("runs", "sum"), team=("team", "first"),
                                                      opposition=("opposition", "first"), date=("date", "first"),
                                                      source=("source", "first")).reset_index()
        finish("Best bowling in a match", bm, "player", lambda x: [f"{w}/{r}" for w, r in zip(x.wickets, x.runs)],
               bm.wickets * 1000 - bm.runs, "team", "opposition")
    season_w = bowl.groupby(["player", "season"]).agg(wickets=("wickets", "sum"), runs=("runs", "sum"), team=("team", "last"),
                                                      date=("date", "max"), match_id=("match_id", "last"),
                                                      source=("source", "last")).reset_index()
    finish("Most wickets in a season", season_w, "player",
           lambda x: [f"{w} (avg {r / w:.1f}, {s})" for w, r, s in zip(x.wickets, x.runs, x.season)],
           season_w.wickets * 100000 - season_w.runs, "team", nobody, rank_by=season_w.wickets)
    # ---- partnerships (from the fall of wickets; unbroken stands at the end of an innings count too),
    # with the two batters named where the scorecard lets us tell who they were
    st_ = P.stands(career, ids)
    if len(st_):
        st_ = st_.merge(inn[["match_id", "innings_no", "date", "source"]], on=["match_id", "innings_no"])
        finish("Highest partnerships", st_,
               lambda x: [f"{_bare(b1, t)} & {_bare(b2, t)} ({t}), {w}{P.suffix(w)} wkt" if k else f"{t}, {w}{P.suffix(w)} wicket"
                          for t, w, k, b1, b2 in zip(x.team, x.wicket, x.known, x.batter1, x.batter2)],
               lambda x: [f"{r}{'*' if u else ''}" for r, u in zip(x.runs, x.unbroken)], st_.runs, "team", "opposition")
    return out


def played_order(career) -> pd.DataFrame:
    """Matches oldest first, in the order you played them.  The game saves some
    scorecards with dates far ahead (a tour later in the year), so the date alone
    doesn't say what you played last: the time the game saved each file does.
    Files saved together keep their date order; a match with no file time (an
    upload) goes with the newest saved match dated on or before it. Kept with the career for these very matches and
    file times (19 December: worked out again on each of My team's 117 asks, 7 of its first 35 seconds)."""
    times = getattr(career, "times", None) or {}
    key = _times_print(career, times)
    cached = getattr(career, "_played_order", None)
    if cached is None or cached[0] != key or cached[2] is not career.matches:
        cached = (key, _played_order(career), career.matches)
        try:
            career._played_order = cached
        except AttributeError:
            pass
    return cached[1].copy(deep=False)


def _times_print(career, times: dict) -> tuple:
    """These very matches and file times: one changed in place is another print (asked a dozen times for every page: 24 December, by adding them up)."""
    return len(career.matches), id(times), len(times), sum(times.values())


def _played_order(career) -> pd.DataFrame:
    m = career.matches.sort_values(["date", "match_id"]).reset_index(drop=True)
    times = getattr(career, "times", {}) or {}
    t = m.source.map(times).astype(float)
    if t.notna().any() and _in_step(t):
        # only matches without a time are filled in: with the latest time of any match dated on or before them
        t = t.fillna(t.ffill().cummax()).fillna(t.min())
    else:
        t = pd.Series(0.0, index=m.index)
    m["saved_at"] = t
    m["_d"] = range(len(m))
    return m.sort_values(["saved_at", "_d"], kind="stable").drop(columns="_d").reset_index(drop=True)


def _in_step(t: pd.Series) -> bool:
    """Do the files' times say anything about the order of play? (`t`: each match's, the matches by date.) Scorecards copied or unpacked by a program that stamps each with the time it did so
    come in the order of their names (1 Apr, 1 Aug, 10 Apr …): the last five innings, every run of wins and the ratings then followed the alphabet (found on 30 December). The game's own times go
    up with the dates, but for the odd scorecard dated months ahead."""
    t = t.dropna()
    if len(t) < 20 or t.nunique() < 2:
        return True
    a, b = t.round(2).rank().to_numpy(), np.arange(len(t), dtype=float)
    return float(np.corrcoef(a, b)[0, 1]) > 0.5


def by_played(career, rows: pd.DataFrame) -> pd.DataFrame:
    """Rows with a match_id in the order the matches were played (see played_order), so a "last 5" ends on
    the game you played last even when the game saved it with an earlier date."""
    # kept with the career for these very matches and file times (a fingerprint of the times catches one
    # changed in place); about 10 ms to work out again for 2,000 matches
    times = getattr(career, "times", None) or {}
    key = _times_print(career, times)
    cached = getattr(career, "_played_pos", None)
    if cached is None or cached[0] != key or cached[2] is not career.matches:
        cached = (key, {mid: i for i, mid in enumerate(played_order(career).match_id)}, career.matches)
        try:
            career._played_pos = cached
        except AttributeError:
            pass
    pos, last = cached[1], len(cached[1])
    at = np.fromiter((pos.get(x, last) for x in rows.match_id.tolist()), dtype="int64", count=len(rows))
    return rows.iloc[np.argsort(at, kind="stable")]


def recent_sources(career, n: int = 10) -> list[str]:
    """The files of the n most recently played matches."""
    return list(played_order(career).source.tail(n))


def new_record_lines(career, sources: list[str], min_matches: int = 5) -> list[tuple[str, str]]:
    """(source, message) for every record whose number 1 now comes from one of these
    files (and isn't shared): the record lists, plus the best stand for each wicket
    (50 or more).
    Sections with fewer than `min_matches` games are skipped (every match there sets
    a record)."""
    if not sources:
        return []
    sources = list(sources)
    new = career.matches[career.matches.source.isin(sources)]
    out = []
    for section in new.section.unique():
        ids = career.matches[career.matches.section == section].match_id
        if len(ids) < max(min_matches, 2):  # a section's first match sets every record; nothing broken yet
            continue
        for name, t in records(career, ids, top=2).items():
            if t.empty or "season" in name:  # a season total grows every match; only one-match records get an alert
                continue
            first = t.iloc[0]
            if first.source in sources and (len(t) < 2 or t.iloc[1]["rank"] != 1):
                who = f"{first.holder} {first.value}"
                out.append((first.source, f"New record in {section}! {name}: {who}"
                            + (f" v {first.against}" if first.against else "")))
        st_ = P.stands(career, ids)
        if len(st_) >= 2:
            src = career.matches.set_index("match_id").source
            overall = st_.sort_values("runs", ascending=False, kind="stable").index[0]  # already shouted about as "Highest partnerships"
            for w, g in st_.groupby("wicket"):
                g = g.sort_values("runs", ascending=False, kind="stable")
                if len(g) < 2 or g.runs.iloc[0] < 50 or g.runs.iloc[1] == g.runs.iloc[0] or g.index[0] == overall:
                    continue
                top_ = g.iloc[0]
                s_ = src.get(top_.match_id, "")
                if s_ in sources:
                    who = f"{top_.batter1} & {top_.batter2}" if top_.known else top_.team
                    if not top_.known:   # (the most likely pair, marked ≈, where the card doesn't settle it)
                        said = WB.name_stands(career, g.head(1))[0]
                        who = said["who"] if said["who"].startswith("≈") else who
                    out.append((s_, f"New record in {section}! Best {w}{P.suffix(w)}-wicket stand: {who} "
                                    f"{top_.runs}{'*' if top_.unbroken else ''} for {top_.team} v {top_.opposition}"))
    return out


def new_records(career, sources: list[str], min_matches: int = 5) -> list[str]:
    """Records set by the newly added scorecards (see new_record_lines)."""
    return [msg for _, msg in new_record_lines(career, sources, min_matches)]


def _bare(name: str, team: str) -> str:
    """A batter's name in a pair already labelled with the team: a shared name kept apart by its team ("S Khan (Royal
    Challengers Bengaluru)") without the team said twice (the read-through of 3 December)."""
    tail = f" ({team})"
    return name[:-len(tail)] if name.endswith(tail) else name

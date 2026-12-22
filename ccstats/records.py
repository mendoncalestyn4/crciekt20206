"""Records for one section (or one section and season), and the "New record!"
check for matches that have just been added."""

from __future__ import annotations

import pandas as pd

from . import partnerships as P
from . import whobatted as WB
from .analysis import _overs
from .stats import counted


def _label(m: pd.DataFrame) -> pd.DataFrame:
    return m[["match_id", "date", "season", "home", "away", "source"]]


def records(career, ids, top: int = 10) -> dict[str, pd.DataFrame]:
    """Top-`top` lists, worked out from these matches only (kept under their exact contents: keep.by_matches); a copy
    each time."""
    from .keep import by_matches
    got = by_matches(career, "records", ids, lambda: _records(career, ids, top), ("ccstats.records",), extra=top)
    return {k: v.copy() for k, v in got.items()}


def _records(career, ids, top: int = 10) -> dict[str, pd.DataFrame]:
    """Top-`top` lists.  Every frame has: rank, holder, value (text), sort, team,
    against, date, match_id, source. Ranks share a place on equal values."""
    m = career.matches[career.matches.match_id.isin(ids)]
    lab = _label(m)
    inn = career.innings[career.innings.match_id.isin(ids)].merge(lab, on="match_id")
    bat = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat].merge(lab, on="match_id")
    bowl = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.balls > 0)].merge(lab, on="match_id")
    out: dict[str, pd.DataFrame] = {}

    def finish(name, d, holder, value, sort, team, against, ascending=False, rank_by=None):
        if d.empty:
            return
        # the top rows found first, from the two numbers they're ordered by; only those rows are then made up
        keys = pd.DataFrame({"sort": list(sort), "date": list(d.date)})
        at = keys.sort_values(["sort", "date"], ascending=[ascending, True]).head(top).index.to_numpy()

        def pick(x):
            return x.iloc[at].tolist() if isinstance(x, pd.Series) else [x[i] for i in at]
        sort_ = keys["sort"].iloc[at].tolist()
        f = pd.DataFrame({"holder": pick(holder), "value": pick(list(value) if not isinstance(value, (list, pd.Series))
                                                             else value),
                          "sort": sort_, "team": pick(team), "against": pick(against), "date": pick(d.date),
                          "match_id": pick(d.match_id), "source": pick(d.source),
                          "_r": pick(rank_by) if rank_by is not None else sort_})
        f = f.sort_values(["sort", "date"], ascending=[ascending, True]).head(top)  # equal: the earlier one first
        # the rank is on the number the record is (150* and 150 share it; 60 wickets whatever they cost)
        f.insert(0, "rank", f["_r"].rank(method="min", ascending=ascending).astype(int))
        f = f.drop(columns="_r")
        out[name] = f.reset_index(drop=True)

    # ---- team
    tot = inn.assign(txt=[f"{r}" if a else f"{r}/{w}{'d' if dec else ''}" for r, w, a, dec in
                          zip(inn.runs, inn.wickets, inn.all_out, inn.declared)])
    finish("Highest team totals", tot, tot.team, tot.txt, tot.runs, tot.team, tot.opposition)
    lo = tot[tot.all_out]
    finish("Lowest completed totals", lo, lo.team, lo.txt, lo.runs, lo.team, lo.opposition, ascending=True)
    # innings wins have their own list below (an innings and 102 runs isn't a 102-run win)
    w = m[(m.result_type == "win") & m.margin_runs.notna() & ~m.innings_win.fillna(False).astype(bool)].merge(
        lab[["match_id"]], on="match_id")
    w = w.assign(loser_=w.loser)
    finish("Biggest wins by runs", w, w.winner, [counted(r, "run") for r in w.margin_runs], w.margin_runs, w.winner, w.loser_)
    inns_w = m[(m.result_type == "win") & m.innings_win.fillna(False).astype(bool)]
    if len(inns_w):
        finish("Innings wins", inns_w, inns_w.winner, [f"inns & {counted(r, 'run')}" if pd.notna(r) else "an innings" for r in inns_w.margin_runs],
               inns_w.margin_runs.fillna(0), inns_w.winner, inns_w.loser)
    # ---- batting
    finish("Highest individual scores", bat, bat.player, [f"{r}{'' if o else '*'} ({b})" for r, o, b in zip(bat.runs, bat.out, bat.balls)],
           bat.runs * 2 + (~bat.out), bat.team, bat.opposition, rank_by=bat.runs)
    six = bat[bat.sixes > 0]
    finish("Most sixes in an innings", six, six.player, [f"{s} ({r}{'' if o else '*'})" for s, r, o in zip(six.sixes, six.runs, six.out)],
           six.sixes, six.team, six.opposition)
    season_runs = bat.groupby(["player", "season"]).agg(runs=("runs", "sum"), inns=("runs", "size"), team=("team", "last"),
                                                        date=("date", "max"), match_id=("match_id", "last"),
                                                        source=("source", "last")).reset_index()
    finish("Most runs in a season", season_runs, season_runs.player,
           [f"{r} ({n} inns, {s})" for r, n, s in zip(season_runs.runs, season_runs.inns, season_runs.season)],
           season_runs.runs, season_runs.team, [""] * len(season_runs))
    # ---- chases seen home (round 8, idea 13): not out at the end of a won white-ball chase with real runs
    from .stats import finished_chase
    done = bat[finished_chase(career, bat)]
    if len(done):
        fc = done.sort_values("date").groupby("player").agg(n=("runs", "size"), team=("team", "last"), date=("date", "max"),
                                                            match_id=("match_id", "last"), source=("source", "last"),
                                                            best=("runs", "max")).reset_index()
        finish("Most chases finished", fc, fc.player, [f"{n} (best {b}*)" for n, b in zip(fc.n, fc.best)],
               fc.n, fc.team, [""] * len(fc))
    # ---- bowling
    fig = bowl.assign(k=bowl.wickets * 1000 - bowl.runs)
    finish("Best bowling in an innings", fig, fig.player,
           [f"{w}/{r} ({_overs(b) if not c else str(b) + ' balls'})" for w, r, b, c in zip(fig.wickets, fig.runs, fig.balls, fig.counted_in_balls)],
           fig.k, fig.team, fig.opposition)
    if m.format.isin(["Test", "First-class"]).any():
        bm = bowl.groupby(["match_id", "player"]).agg(wickets=("wickets", "sum"), runs=("runs", "sum"), team=("team", "first"),
                                                      opposition=("opposition", "first"), date=("date", "first"),
                                                      source=("source", "first")).reset_index()
        finish("Best bowling in a match", bm, bm.player, [f"{w}/{r}" for w, r in zip(bm.wickets, bm.runs)],
               bm.wickets * 1000 - bm.runs, bm.team, bm.opposition)
    season_w = bowl.groupby(["player", "season"]).agg(wickets=("wickets", "sum"), runs=("runs", "sum"), team=("team", "last"),
                                                      date=("date", "max"), match_id=("match_id", "last"),
                                                      source=("source", "last")).reset_index()
    finish("Most wickets in a season", season_w, season_w.player,
           [f"{w} (avg {r / w:.1f}, {s})" if w else f"0 ({s})" for w, r, s in zip(season_w.wickets, season_w.runs, season_w.season)],
           season_w.wickets * 100000 - season_w.runs, season_w.team, [""] * len(season_w), rank_by=season_w.wickets)
    # ---- partnerships (from the fall of wickets; unbroken stands at the end of an innings count too),
    # with the two batters named where the scorecard lets us tell who they were
    st_ = P.stands(career, ids)
    if len(st_):
        st_ = st_.merge(inn[["match_id", "innings_no", "date", "source"]], on=["match_id", "innings_no"])
        finish("Highest partnerships", st_,
               [f"{_bare(b1, t)} & {_bare(b2, t)} ({t}), {w}{P.suffix(w)} wkt" if k else f"{t}, {w}{P.suffix(w)} wicket"
                for t, w, k, b1, b2 in zip(st_.team, st_.wicket, st_.known, st_.batter1, st_.batter2)],
               [f"{r}{'*' if u else ''}" for r, u in zip(st_.runs, st_.unbroken)], st_.runs, st_.team, st_.opposition)
    return out


def played_order(career) -> pd.DataFrame:
    """Matches oldest first, in the order you played them.  The game saves some
    scorecards with dates far ahead (a tour later in the year), so the date alone
    doesn't say what you played last: the time the game saved each file does.
    Files saved together keep their date order; a match with no file time (an
    upload) goes with the newest saved match dated on or before it. Kept with the career for these very matches and
    file times (19 December: worked out again on each of My team's 117 asks, 7 of its first 35 seconds)."""
    times = getattr(career, "times", None) or {}
    key = (len(career.matches), len(times), hash(tuple(times.items())))
    cached = getattr(career, "_played_order", None)
    if cached is None or cached[0] != key or cached[2] is not career.matches:
        cached = (key, _played_order(career), career.matches)
        try:
            career._played_order = cached
        except AttributeError:
            pass
    return cached[1].copy(deep=False)


def _played_order(career) -> pd.DataFrame:
    m = career.matches.sort_values(["date", "match_id"]).reset_index(drop=True)
    times = getattr(career, "times", {}) or {}
    t = m.source.map(times).astype(float)
    if t.notna().any():
        # only matches without a time are filled in: with the latest time of any match dated on or before them
        t = t.fillna(t.ffill().cummax()).fillna(t.min())
    else:
        t = pd.Series(0.0, index=m.index)
    m["saved_at"] = t
    m["_d"] = range(len(m))
    return m.sort_values(["saved_at", "_d"], kind="stable").drop(columns="_d").reset_index(drop=True)


def by_played(career, rows: pd.DataFrame) -> pd.DataFrame:
    """Rows with a match_id in the order the matches were played (see played_order), so a "last 5" ends on
    the game you played last even when the game saved it with an earlier date."""
    # kept with the career for these very matches and file times (a fingerprint of the times catches one
    # changed in place); about 10 ms to work out again for 2,000 matches
    times = getattr(career, "times", None) or {}
    key = (len(career.matches), len(times), hash(tuple(times.items())))
    cached = getattr(career, "_played_pos", None)
    if cached is None or cached[0] != key or cached[2] is not career.matches:
        cached = (key, {mid: i for i, mid in enumerate(played_order(career).match_id)}, career.matches)
        try:
            career._played_pos = cached
        except AttributeError:
            pass
    pos = cached[1]
    return rows.assign(_p=rows.match_id.map(pos)).sort_values("_p", kind="stable").drop(columns="_p")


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
            overall = st_.sort_values("runs", ascending=False).index[0]  # already shouted about as "Highest partnerships"
            for w, g in st_.groupby("wicket"):
                g = g.sort_values("runs", ascending=False)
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

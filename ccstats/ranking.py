"""Rankings (stage 3): batters, bowlers and all-rounders ranked on the marks out of 10, as the official world rankings
rank them (your answers of 19 and 24 November).

- **The marks are the Player page's** (ccstats/marks.py): each player's batting and his bowling in every series or
  tournament marked out of 10 against every player's series in the career. A series still going counts with the
  matches played so far, marked on the same yardstick, so the rankings move after every match.
- **A player's rating** is his marks over the last two seasons, each series counting for its games and
  **recent series counting more**: a series that ended a year before counts half (answer 28). Two seasons are two years: a season only just begun isn't one yet, so
  the one before the last still counts until two years after it (`_inside`). (Until 25 December the window was the competition's last two season names, so on every 2 January two seasons were one
  year and a day: the owner's career went from about 170 ranked in ODIs to 57 overnight, with somebody No. 1 because the others were gone; and on a league's opening day only the two sides
  playing had anybody ranked.)
- **All-rounders**: ranked on batting rating × bowling rating, so only players good at both rise (answer 24); shown
  as its square root, on the same 1 to 10 scale as the marks (the order is the product's).
- **Who is ranked** (answer 25): at least 10 innings in the last two seasons in T20 cricket, 8 in one-day, Test and
  first-class cricket (bowlers: the same in innings bowled), from at least 3 different series or tournaments; in a
  competition played as one tournament a season (a domestic league, the IPL), from at least 2 seasons. Those close to it
  are listed as "not ranked yet", with what they still need.
- Several competitions ticked (answer 29): each player's rating in each, where he is ranked, combined by his innings
  in each, so the format he plays most counts most.
No fielding is counted (your decision of 14 November)."""

from __future__ import annotations

from statistics import NormalDist

import numpy as np
import pandas as pd

from .analysis import BOWLER_BALLS
from .marks import CAP, MIN_REFERENCE, SETTLE, _mark, match_values, series_key
from .records import by_played
from .stats import KIND, named_eleven

HALF_LIFE_DAYS = 365      # a series that ended a year ago counts half (answer 28)
LASTS_DAYS = 700          # how long after a player's last match in a series it still counts, however many seasons have begun since: two years, less the few weeks by which a league's dates move
MIN_INNS = {"t20": 10, "one": 8, "multi": 8}
NEAR = 0.6                # "not ranked yet": at least this share of the innings needed
KINDS = ("batting", "bowling", "all-round")


def states(career, section: str | None = None) -> pd.DataFrame:
    """Every player's series as it stood after each of his matches, in one competition (or in all of them): one row per player
    per match, in the order the matches were played, with his batting and bowling marks for the series so far (the Player
    page's marks once the series is over). Each competition's are kept under the exact contents of its own matches (24
    December: after every new match, every competition's were worked out again)."""
    from .keep import on_career
    if section is None:
        def every():
            parts = [x for x in (states(career, sec) for sec in career.matches.section.unique()) if len(x)]
            return by_played(career, pd.concat(parts, ignore_index=True)).reset_index(drop=True) if parts else pd.DataFrame(columns=STATE_COLUMNS)
        return on_career(career, ("ranking_states",), every)

    def make():
        st = _group_states(career, _group(career, section))
        return st[st.section == section].reset_index(drop=True)
    return on_career(career, ("ranking_states", section), make)


def _group(career, section: str) -> tuple[str, ...]:
    """The competitions this one's marks are worked out with (itself alone, once it has enough series of its own: marks.marked_together)."""
    from .keep import on_career
    from .marks import marked_together
    return on_career(career, ("ranking_groups",), lambda: {x: g for g in marked_together(career) for x in g}).get(section, (section,))


def _group_states(career, group: tuple[str, ...]) -> pd.DataFrame:
    from .keep import by_groups
    from .marks import marked_together
    m = career.matches
    groups = {g: m.match_id[m.section.isin(g)] for g in marked_together(career)}

    def make(gs):
        st = _states(career, m.match_id[m.section.isin([x for g in gs for x in g])])
        return {g: st[st.section.isin(g)].reset_index(drop=True) for g in gs}
    return by_groups(career, "ranking_states", groups, make, ("ccstats.ranking",), want=group)


STATE_COLUMNS = ["series", "team", "player", "match_id", "date", "section", "season", "kind", "games", "bat_inns",
                 "bowl_inns", "bat_mark", "bowl_mark"]


def _states(career, ids=None) -> pd.DataFrame:
    """`states` worked out, for these matches (every one when left out)."""
    cols = STATE_COLUMNS
    m = career.matches[career.matches.result_type != "no result"]
    if ids is not None:
        m = m[m.match_id.isin(set(ids))]
    if m.empty:
        return pd.DataFrame(columns=cols)
    m = m.assign(series=series_key(m))
    v = match_values(career, m.match_id)
    if v.empty:
        return pd.DataFrame(columns=cols)
    meta = m.set_index("match_id")[["series", "date", "format", "level", "section", "season"]]
    v = v.join(meta, on="match_id")
    v = v[(v.balls > 0) | (v.runs > 0) | (v.outs > 0) | (v.balls_bowled > 0) | (v.dismissals > 0)]
    v = v.assign(reference=np.where(v.level == "International", v.format, v.section))
    bat = career.batting[career.batting.match_id.isin(v.match_id)]
    pos = named_eleven(career, bat).groupby(["match_id", "team", "player"]).position.min()
    inns = bat[bat.did_bat].groupby(["match_id", "team", "player"]).size().rename("bat_inns")
    bowl = career.bowling[career.bowling.match_id.isin(v.match_id) & (career.bowling.balls > 0)]
    binns = bowl.groupby(["match_id", "team", "player"]).size().rename("bowl_inns")
    v = v.join(pos, on=["match_id", "team", "player"]).join(inns, on=["match_id", "team", "player"]).join(
        binns, on=["match_id", "team", "player"])
    v[["bat_inns", "bowl_inns"]] = v[["bat_inns", "bowl_inns"]].fillna(0).astype(int)
    # the Player page's fair values (who was got out, stands ended, runs when the rest failed, the result: marks.py)
    v["bat_v"], v["bowl_v"] = v.bat_fair + v.field, v.bowl_fair + v.field
    v["batted"] = (v.balls > 0) | (v.outs > 0)
    v = by_played(career, v)   # the order the matches were played
    key = ["series", "team", "player"]

    # the yardstick: every finished series as the Player page marks it (ccstats/marks.py, the same rules)
    g = v.groupby(key)
    s = g.agg(games=("match_id", "nunique"), bat_v=("bat_v", "sum"), bowl_v=("bowl_v", "sum"), balls=("balls", "sum"),
              outs=("outs", "sum"), balls_bowled=("balls_bowled", "sum"), position=("position", "median"),
              format=("format", "first"), reference=("reference", "first")).reset_index()
    counts = s.reference.value_counts()
    small = s.reference.map(counts) < MIN_REFERENCE
    s.loc[small, "reference"] = s.loc[small, "format"].map(KIND)
    kind = s.format.map(KIND)
    s["is_batter"] = s.position.le(7) & ((s.balls > 0) | (s.outs > 0))
    s["is_bowler"] = s.balls_bowled / s.games >= kind.map(BOWLER_BALLS).astype(float)
    yard: dict = {}
    for ref, idx in s.groupby("reference").groups.items():
        part = s.loc[idx]
        for col, who in (("bat_v", "is_batter"), ("bowl_v", "is_bowler")):
            pool = part[part[who]]
            if pool.empty:
                continue
            usual = pool[col].sum() / pool.games.sum()
            settled = ((part[col] + SETTLE * usual) / (part.games + SETTLE)).round(9)
            yard[(ref, col)] = (usual, np.sort(settled[part[who]].to_numpy()))
    v = v.drop(columns="reference").join(s.set_index(key)["reference"], on=key)   # the reference each series is marked against

    # each series as it stood after each match, marked on that yardstick
    c = v.groupby(key)
    st = v[key + ["match_id", "date", "section", "season", "format", "reference", "bat_inns", "bowl_inns"]].copy()
    st["games"] = c.cumcount() + 1
    for col in ("bat_v", "bowl_v", "balls_bowled"):
        st[col] = c[col].cumsum()
    st["batted"] = c.batted.cummax()
    st["bat_inns"] = c.bat_inns.cumsum()
    st["bowl_inns"] = c.bowl_inns.cumsum()
    st["kind"] = st.format.map(KIND)
    norm = NormalDist()
    for col, out in (("bat_v", "bat_mark"), ("bowl_v", "bowl_mark")):
        st[out] = np.nan
        for ref, idx in st.groupby("reference").groups.items():
            y = yard.get((ref, col))
            if y is None:
                continue
            usual, ref_vals = y
            part = st.loc[idx]
            settled = ((part[col] + SETTLE * usual) / (part.games + SETTLE)).round(9).to_numpy()      # (level is level, as in marks._marked)
            lo = np.searchsorted(ref_vals, settled, side="left")
            hi = np.searchsorted(ref_vals, settled, side="right")
            n = len(ref_vals)
            p = np.clip((lo + hi) / 2 / n, 0.5 / n, 1 - 0.5 / n)
            z = np.array([norm.inv_cdf(x) for x in p])
            if col == "bat_v":
                keep = part.batted.to_numpy()
            else:   # as the Player page: bowling marked for half a bowler's share, or when bowling was all he did
                share = part.kind.map(BOWLER_BALLS).astype(float).to_numpy() / 2
                keep = (part.balls_bowled / part.games).to_numpy() >= share
                keep |= (part.balls_bowled.to_numpy() > 0) & ~part.batted.to_numpy()
            cap = part.games.map(CAP).fillna(10.0).to_numpy()     # (one or two matches can't make a 10: marks.py)
            st.loc[idx, out] = np.where(keep, np.minimum(_mark(z), cap), np.nan)
    return st[cols].reset_index(drop=True)


def _last_two(seasons: pd.Series) -> list:
    return sorted(seasons.unique())[-2:]


def _inside(here: pd.DataFrame, date) -> pd.Series:
    """Which of these rows (one competition's, up to `date`) count in a rating on that day: the matches of its last two seasons, and all of a player's series he last played in within LASTS_DAYS
    of it (early in a new season the one before the last still counts)."""
    end = here.groupby(["series", "team", "player"]).date.transform("max")
    return here.season.isin(_last_two(here.season)) | ((pd.Timestamp(date) - end).dt.days <= LASTS_DAYS)


COLS = ["player", "team", "rating", "bat", "bowl", "inns", "series", "seasons", "qualified", "needs", "rank"]


def table_at(st: pd.DataFrame, section: str, date, what: str) -> pd.DataFrame:
    """The rankings in one competition as they stood after the matches of `date`: player, team, rating, innings,
    series, seasons, qualified, needs (what a player not ranked yet still needs), rank (ranked players only)."""
    return _tables(st[st.section == section], date, (what,))[what]


def _tables(sec_states: pd.DataFrame, date, whats=KINDS) -> dict[str, pd.DataFrame]:
    """table_at for one competition's states (already cut to it), each kind asked for, sharing the work."""
    here = sec_states[sec_states.date <= date]
    if here.empty:
        return {w: pd.DataFrame(columns=COLS) for w in whats}
    per_season = here.groupby("season").series.nunique()
    here = here[_inside(here, date)]
    key = ["series", "team", "player"]
    last = here.groupby(key).tail(1)
    kind = last.kind.iloc[0]
    end = here.groupby(key).date.transform("max")
    age = (pd.Timestamp(date) - end.loc[last.index]).dt.days.clip(lower=0)
    last = last.assign(w=last.games * 0.5 ** (age / HALF_LIFE_DAYS))
    one_a_season = bool((per_season[here.season.unique()] <= 1).all())       # (one tournament a season, in the seasons that count)
    need_series = 2 if one_a_season else 3
    need_inns = MIN_INNS.get(kind, 8)

    def rate(col):
        x = last[last[col].notna()]
        r = (x[col] * x.w).groupby(x.player).sum() / x.w.groupby(x.player).sum()
        return r.round(9)   # a weighted average of 7s is 7, not 7.000000000000001

    bat, bowl = rate("bat_mark"), rate("bowl_mark")
    team = last.sort_values("date", kind="stable").groupby("player").team.last()
    agg = last.groupby("player").agg(bat_inns=("bat_inns", "sum"), bowl_inns=("bowl_inns", "sum"),
                                     series=("series", "nunique"), seasons=("season", "nunique"))
    base = agg.join(bat.rename("bat")).join(bowl.rename("bowl")).join(team)
    out = {}
    for what in whats:
        if what == "batting":
            t = base.assign(rating=base.bat, inns=base.bat_inns)
        elif what == "bowling":
            t = base.assign(rating=base.bowl, inns=base.bowl_inns)
        else:
            # ranked on batting × bowling, as the official rankings (answer 24); shown on the same 1 to 10 scale as
            # the marks (the square root of the product: the same order, a number that reads like the others)
            t = base.assign(rating=np.sqrt(base.bat * base.bowl).round(9), inns=np.minimum(base.bat_inns, base.bowl_inns))
        t = t[t.rating.notna()]
        many = t.seasons >= 2 if one_a_season else t.series >= need_series
        ok = (t.inns >= need_inns) & many
        if what == "all-round":
            ok &= (t.bat_inns >= need_inns) & (t.bowl_inns >= need_inns)

        def needs(r) -> str:
            bits = []
            short = need_inns - int(r.inns)
            if short > 0:
                bits.append(f"{short} more innings" + (" bowled" if what == "bowling" else ""))
            if one_a_season and r.seasons < 2:
                bits.append("a game in a second season")
            elif not one_a_season and r.series < need_series:
                k = need_series - int(r.series)
                bits.append(f"{k} more series or tournament{'s' if k > 1 else ''}")
            return ", ".join(bits)

        t = t.assign(qualified=ok, needs=[("" if q else needs(r)) for q, r in zip(ok, t.itertuples())]).reset_index()
        t = t.sort_values(["qualified", "rating", "inns", "player"], ascending=[False, False, False, True])
        ranked = t[t.qualified]
        t["rank"] = np.nan
        t.loc[ranked.index, "rank"] = ranked.rating.round(9).rank(method="min", ascending=False)
        out[what] = t[COLS].reset_index(drop=True)
    return out


def history(career, section: str, what: str) -> pd.DataFrame:
    """The rankings after every match day of a competition: date, matches (played that day), player, rating, rank
    (ranked players only). Kept with the career; the three lists are worked out together."""
    from .keep import by_matches
    ids = career.matches.match_id[career.matches.section.isin(_group(career, section))]
    return by_matches(career, "ranking_history", ids, lambda: _history(career, section), ("ccstats.ranking",), extra=(section,))[what]


def _history(career, section: str) -> dict[str, pd.DataFrame]:
    """The rankings after every match day, worked through the days in one pass (the same lists _tables gives for each
    day, which is how it's tested: on the owner's save, asking _tables day by day took about three minutes)."""
    hcols = ["date", "matches", "player", "team", "rating", "rank", "inns"]
    here = states(career, section)
    m = career.matches[career.matches.section == section]
    rows: dict[str, list] = {w: [] for w in KINDS}
    if here.empty:
        return {w: pd.DataFrame(columns=hcols) for w in KINDS}
    per_day = m.groupby("date").size()
    kind = here.kind.iloc[0]
    need_inns = MIN_INNS.get(kind, 8)
    dates = here.date.to_numpy()
    days_i = (dates.astype("datetime64[D]")).astype(np.int64)
    team = here.team.to_numpy(dtype=object)
    pcode, pnames = pd.factorize(here.player, sort=True)
    kcode = here.groupby(["series", "team", "player"], sort=False).ngroup().to_numpy()
    games = here.games.to_numpy(dtype=float)
    bat_inns, bowl_inns = here.bat_inns.to_numpy(), here.bowl_inns.to_numpy()
    bat_mark, bowl_mark = here.bat_mark.to_numpy(dtype=float), here.bowl_mark.to_numpy(dtype=float)
    scode = pd.factorize(here.series)[0]
    seacode, sea_names = pd.factorize(here.season, sort=True)          # (in the seasons' own order)
    n_ser, n_sea, n_key = int(scode.max()) + 1, len(sea_names), int(kcode.max()) + 1
    # a player's series in one season (a tour over the new year is in two): its last row and its latest day so far
    pair, pairs = pd.factorize(kcode * n_sea + seacode, sort=True)
    pairs = np.asarray(pairs)
    pair_key, pair_sea = pairs // n_sea, pairs % n_sea
    never = np.int64(-1 << 40)
    row_of, day_of = np.full(len(pairs), -1, dtype=np.int64), np.full(len(pairs), never)
    series_in: list[set] = [set() for _ in range(n_sea)]               # the series played in each season so far
    # the rows are in the order the matches were played (by_played), which isn't always the order of their dates (a
    # season played again, files saved out of order: found on the owner's two saves together, 9 December, where the
    # days came out empty and the page broke): the days are walked in date order, each row kept by its place in play
    by_date = np.argsort(days_i, kind="stable")
    sd = days_i[by_date]
    uniq_days = sorted(here.date.unique())
    day_nums = np.array([np.datetime64(d, "D").astype(np.int64) for d in uniq_days], dtype=np.int64)
    starts = np.searchsorted(sd, day_nums, side="left")
    ends = np.searchsorted(sd, day_nums, side="right")
    n_players = len(pnames)
    big = len(here) + 1
    for d, a, b in zip(uniq_days, starts, ends):
        today = by_date[a:b]
        np.maximum.at(row_of, pair[today], today)
        np.maximum.at(day_of, pair[today], days_i[today])
        for i in today:
            series_in[seacode[i]].add(scode[i])
        # what counts today (_inside): the last two seasons so far, and every series somebody last played in not long ago
        d_i = np.datetime64(d, "D").astype(np.int64)
        last_two = [s_ for s_ in range(n_sea) if series_in[s_]][-2:]
        key_day = np.full(n_key, never)
        np.maximum.at(key_day, pair_key, day_of)
        inside = (row_of >= 0) & (np.isin(pair_sea, last_two) | (d_i - key_day[pair_key] <= LASTS_DAYS))
        best, best_day = np.full(n_key, -1, dtype=np.int64), np.full(n_key, never)
        np.maximum.at(best, pair_key[inside], row_of[inside])
        np.maximum.at(best_day, pair_key[inside], day_of[inside])
        keys = np.flatnonzero(best >= 0)
        keys = keys[np.argsort(best[keys], kind="stable")]
        idx = best[keys]
        one_a_season = all(len(series_in[s_]) <= 1 for s_ in np.unique(pair_sea[inside]))
        need_series = 2 if one_a_season else 3
        age = np.clip(d_i - best_day[keys], 0, None)
        w = games[idx] * 0.5 ** (age / HALF_LIFE_DAYS)
        p = pcode[idx]

        def rate(mark):
            x = mark[idx]
            ok = ~np.isnan(x)
            num = np.bincount(p[ok], weights=x[ok] * w[ok], minlength=n_players)
            den = np.bincount(p[ok], weights=w[ok], minlength=n_players)
            has = np.bincount(p[ok], minlength=n_players) > 0
            with np.errstate(invalid="ignore", divide="ignore"):
                r = np.where(has, num / den, np.nan)
            return np.round(r, 9)

        bat, bowl = rate(bat_mark), rate(bowl_mark)
        present = np.bincount(p, minlength=n_players) > 0
        b_inns = np.bincount(p, weights=bat_inns[idx], minlength=n_players)
        w_inns = np.bincount(p, weights=bowl_inns[idx], minlength=n_players)
        n_series = np.bincount(np.unique(p * n_ser + scode[idx]) // n_ser, minlength=n_players)
        n_seasons = np.bincount(np.unique(p * n_sea + seacode[idx]) // n_sea, minlength=n_players)
        last_key = np.full(n_players, -1, dtype=np.int64)
        # the team of each player's latest series by date (the later played among equal dates), as _tables picks it
        np.maximum.at(last_key, p, days_i[idx] * big + idx)
        last_row = np.where(last_key >= 0, last_key % big, -1)
        for what in KINDS:
            if what == "batting":
                rating, inns = bat, b_inns
            elif what == "bowling":
                rating, inns = bowl, w_inns
            else:
                rating, inns = np.round(np.sqrt(bat * bowl), 9), np.minimum(b_inns, w_inns)
            many = n_seasons >= 2 if one_a_season else n_series >= need_series
            ok = present & ~np.isnan(rating) & (inns >= need_inns) & many
            if what == "all-round":
                ok &= (b_inns >= need_inns) & (w_inns >= need_inns)
            sel = np.flatnonzero(ok)
            if not len(sel):
                continue
            order = sel[np.lexsort((sel, -inns[sel], -rating[sel]))]   # (codes are in name order: A to Z last)
            r_ = rating[order]                  # (rounded where it was worked out: level ratings share the higher place)
            rank = np.searchsorted(-r_, -r_, side="left") + 1.0
            rows[what].append((np.full(len(order), d, dtype=dates.dtype), np.full(len(order), int(per_day.get(d, 0))),
                               order, last_row[order], r_, rank, inns[order]))
    out = {}
    for w, r in rows.items():
        if not r:
            out[w] = pd.DataFrame(columns=hcols)
            continue
        dd, mm, pp, rr, rt, rk, ni = (np.concatenate(x) for x in zip(*r))
        out[w] = pd.DataFrame({"date": dd, "matches": mm.astype(np.int64), "player": pnames[pp].to_numpy(),
                               "team": pd.array(team[rr], dtype=here.team.dtype), "rating": rt, "rank": rk, "inns": ni.astype(np.int64)})
        out[w]["player"] = out[w].player.astype(here.player.dtype)
    return out


def _history_by_day(career, section: str) -> dict[str, pd.DataFrame]:
    """The rankings after every match day, asked of _tables one day at a time: slow, kept as the check the one-pass
    _history is measured against (tests/test_rankings.py)."""
    hcols = ["date", "matches", "player", "team", "rating", "rank", "inns"]
    here = states(career, section)
    m = career.matches[career.matches.section == section]
    rows: dict[str, list] = {w: [] for w in KINDS}
    per_day = m.groupby("date").size()
    for d in sorted(here.date.unique()):
        for what, t in _tables(here, d).items():
            t = t[t.qualified]
            if len(t):
                rows[what].append(t.assign(date=d, matches=int(per_day.get(d, 0)))[hcols])
    return {w: pd.concat(r, ignore_index=True) if r else pd.DataFrame(columns=hcols) for w, r in rows.items()}


def match_days(career, section: str) -> np.ndarray:
    """Every day of a competition its rankings were worked out again, oldest first: also the ones after which nobody was ranked (`history` has no rows for those)."""
    return np.unique(states(career, section).date.to_numpy())


def _reigning(reigns: list[dict], day, top: list[str], matches: int, broken: bool) -> bool:
    """One day more for the No. 1 reigns (`top`: who was first after it, nobody when nobody was ranked: the reign before it is over). Returns whether the reign was broken off."""
    if not top:
        return True
    if reigns and not broken and reigns[-1]["players"] == top:
        reigns[-1]["to"], reigns[-1]["matches"] = day, reigns[-1]["matches"] + matches
    else:
        reigns.append(dict(players=top, start=day, to=day, matches=matches))
    return False


def board(career, section: str, what: str) -> dict:
    """Now: the ranked table with each player's movement since before the competition's last match day, his peak
    (best rating and when) and his time at No. 1 (matches played in the competition while he was top); the players
    not ranked yet; and the No. 1 reigns."""
    st = here = states(career, section)
    if here.empty:
        return dict(table=pd.DataFrame(), near=pd.DataFrame(), reigns=[], latest=None)
    latest = here.date.max()
    now = table_at(st, section, latest, what)
    h = history(career, section, what)
    days = match_days(career, section)          # (the last match day before this one, whoever was ranked after it: the last day anybody was, until 30 December)
    before = h[h.date == days[-2]].set_index("player")["rank"] if len(days) >= 2 and len(h) else pd.Series(dtype=float)
    ranked = now[now.qualified].copy()
    ranked["moved"] = [None if p not in before.index else int(before[p] - r) for p, r in zip(ranked.player, ranked["rank"])]
    ranked["new"] = [p not in before.index for p in ranked.player]
    peak = h.sort_values(["rating", "date"], ascending=[False, True]).groupby("player").head(1).set_index("player")
    tops = h[h["rank"] == 1]
    at_one = tops.groupby("player").matches.sum()
    ranked["peak"] = ranked.player.map(peak.rating)
    ranked["peak_date"] = ranked.player.map(peak.date)
    ranked["at_one"] = ranked.player.map(at_one).fillna(0).astype(int)
    # the No. 1 reigns, oldest first: who was top, from when to when, matches at No. 1 (level at the top: both count)
    reigns, broken = [], False
    first, games = {d: sorted(g) for d, g in tops.groupby("date").player}, h.groupby("date").matches.first()
    for d in map(pd.Timestamp, days):
        broken = _reigning(reigns, d, first.get(d, []), int(games.get(d, 0)), broken)
    need = MIN_INNS.get(here.kind.iloc[0], 8)
    near = now[~now.qualified & (now.inns >= NEAR * need)].sort_values(["inns", "rating"], ascending=False)
    return dict(table=ranked.reset_index(drop=True), near=near.reset_index(drop=True), reigns=reigns, latest=latest,
                need=need, peaks=h.sort_values(["rating", "date"], ascending=[False, True]).groupby("player").head(1))


def combined(career, sections: list[str], what: str) -> pd.DataFrame:
    """Several competitions ticked (answer 29): each player's rating where he is ranked, combined by his innings in
    each, so the format he plays most counts most. player, team, rating, inns, parts ("Test 7.4 (12 inns) · ...")."""
    rows = []
    for sec in sections:
        st = here = states(career, sec)
        if here.empty:
            continue
        t = table_at(st, sec, here.date.max(), what)
        t = t[t.qualified]
        rows.append(t.assign(section=sec))
    if not rows:
        return pd.DataFrame(columns=["player", "team", "rating", "inns", "parts", "formats"])
    a = pd.concat(rows, ignore_index=True)
    g = a.assign(wr=a.rating * a.inns).groupby("player")
    out = pd.DataFrame({"rating": g.wr.sum() / g.inns.sum(), "inns": g.inns.sum(), "formats": g.section.nunique(),
                        "team": a.sort_values("inns", kind="stable").groupby("player").team.last()})
    parts: dict[str, list[str]] = {}
    for p_, s_, r_, i_ in zip(a.player, a.section, a.rating, a.inns):
        parts.setdefault(p_, []).append(f"{s_}: {r_:.1f} ({int(i_)} inns)")
    out["parts"] = [" · ".join(parts[p_]) for p_ in out.index]
    out = out.reset_index().sort_values(["rating", "inns", "player"], ascending=[False, False, True]).reset_index(drop=True)
    out["rank"] = out.rating.round(9).rank(method="min", ascending=False).astype(int)
    return out


def run_together(career, sections: list[str], what: str, follow=()) -> dict:
    """The rankings of several competitions counted together (`combined`), after every match day of any of them: {peaks: each
    player's best rating and when (player, team, rating, date), the highest first; reigns: who was No. 1, from when to when, and
    the matches played meanwhile (as in `board`); days: every match day of any of them; lines: {player: [(date, rating, rank)]} for the ones in `follow`; players:
    everybody ever ranked}. A player's rating there is each competition's own, weighed by the innings in it."""
    h = pd.concat([history(career, s, what).assign(_s=k) for k, s in enumerate(sections)], ignore_index=True)
    if h.empty:
        return dict(peaks=pd.DataFrame(columns=["player", "team", "rating", "date"]), reigns=[], lines={}, players=[], days=[])
    pcode, names = pd.factorize(h.player, sort=True)
    n = len(names)
    own = [match_days(career, s) for s in sections]
    days = np.unique(np.concatenate(own))
    dcode = np.searchsorted(days, h.date.to_numpy())
    # a competition's list that's empty after a match day counts for nothing from then on. (Its last one went on counting until 30 December: the ODIs of a season with two matches were
    # still in every rating here a year later, and the Players tab, where nobody was ranked in them, had another No. 1.)
    bare: dict[int, list[int]] = {}
    for k, d in enumerate(own):
        for i in np.setdiff1d(np.searchsorted(days, d), dcode[h._s.to_numpy() == k]):
            bare.setdefault(int(i), []).append(k)
    m = career.matches[career.matches.section.isin(sections)]
    played = m.groupby("date").size()
    order = np.lexsort((h._s.to_numpy(), dcode))
    dcode, scode, pcode = dcode[order], h._s.to_numpy()[order], pcode[order]
    rating, inns, team = h.rating.to_numpy(float)[order], h.inns.to_numpy(float)[order], h.team.to_numpy(object)[order]
    # where each competition's list of each day starts and ends
    cut = np.flatnonzero(np.r_[True, (dcode[1:] != dcode[:-1]) | (scode[1:] != scode[:-1]), True])
    num, den = np.zeros(n), np.zeros(n)
    now: dict[int, tuple] = {}                       # the list each competition had last (its players, what they add)
    best, best_day, best_team = np.full(n, -1.0), np.zeros(n, dtype=np.int64), np.full(n, "", dtype=object)
    want = {p: int(i) for p in follow for i in np.flatnonzero(names == p)}
    lines: dict[str, list] = {p: [] for p in want}
    reigns: list[dict] = []
    k, broken = 0, False
    for d in range(len(days)):
        for sec in bare.get(d, ()):
            if sec in now:
                op, on, od = now.pop(sec)
                num[op] -= on
                den[op] -= od
        while k < len(cut) - 1 and dcode[cut[k]] == d:
            a, b = cut[k], cut[k + 1]
            sec, p = scode[a], pcode[a:b]
            if sec in now:
                op, on, od = now[sec]
                num[op] -= on
                den[op] -= od
            now[sec] = (p, rating[a:b] * inns[a:b], inns[a:b])
            num[p] += now[sec][1]
            den[p] += now[sec][2]
            best_team[p] = team[a:b]
            k += 1
        den[np.abs(den) < 1e-9] = 0
        on, when = np.flatnonzero(den > 0), pd.Timestamp(days[d])
        if not len(on):
            broken = _reigning(reigns, when, [], 0, broken)
            continue
        r = np.round(num[on] / den[on], 9)
        up = r > best[on]
        best[on[up]], best_day[on[up]] = r[up], d
        top = r.max()
        who, games = sorted(names[on[r == top]]), int(played.get(days[d], 0))
        broken = _reigning(reigns, when, who, games, broken)
        for p, i in want.items():
            if den[i] > 0:
                v = round(num[i] / den[i], 9)
                lines[p].append((when, v, int((r > v).sum()) + 1))
    has = np.flatnonzero(best >= 0)
    peaks = pd.DataFrame(dict(player=names[has], team=best_team[has], rating=best[has], date=pd.to_datetime(days[best_day[has]])))
    peaks = peaks.sort_values(["rating", "date", "player"], ascending=[False, True, True]).reset_index(drop=True)
    return dict(peaks=peaks, reigns=reigns, lines=lines, players=list(peaks.player), days=[pd.Timestamp(d) for d in days])


def _window(career, section: str, date=None):
    """The competition's states up to `date` (its latest day if none) that count on that day (_inside), and that date: worked out
    once per career and date (every ranked player's "how it's worked out" reads it)."""
    from .keep import on_career

    def make():
        here = states(career, section)
        if here.empty:
            return None, None
        when = here.date.max() if date is None else date
        here = here[here.date <= when]
        return here[_inside(here, when)], when
    return on_career(career, ("rank_window", section, None if date is None else str(date)), make)


def _series_labels(career, section: str) -> dict:
    """(series, team) -> the series' name as the marks give it ('v England at home · 3 Tests · Nov 2028'), from all its
    matches: the same name the Player page's marks show, whichever of them a player missed."""
    from .keep import on_career
    from .marks import _labels

    def make():
        m = career.matches[career.matches.section == section]
        return _labels(m.assign(series=series_key(m)))
    return on_career(career, ("series_labels", section), make)


def breakdown(career, section: str, player: str, what: str, date=None) -> tuple[list[dict], float | None]:
    """How a rating is worked out ("how it's worked out" on hover): each series in the window with its mark, games
    and weight, and the rating they make. All-round: the batting and the bowling rating."""
    here, date = _window(career, section, date)
    if here is None:
        return [], None
    mine = here[here.player == player]
    if mine.empty:
        return [], None
    last = mine.groupby(["series", "team"]).tail(1)
    end = mine.groupby(["series", "team"]).date.transform("max").loc[last.index]
    age = (pd.Timestamp(date) - end).dt.days.clip(lower=0)
    labels = _series_labels(career, section)
    rows = []
    for r, a in zip(last.itertuples(), age):
        w = r.games * 0.5 ** (a / HALF_LIFE_DAYS)
        rows.append(dict(series=labels.get((r.series, r.team), r.series), games=int(r.games), weight=float(w),
                         bat=None if r.bat_mark != r.bat_mark else round(float(r.bat_mark), 1),   # (one decimal, as the marks)
                         bowl=None if r.bowl_mark != r.bowl_mark else round(float(r.bowl_mark), 1)))
    def avg(k):
        x = [(r[k], r["weight"]) for r in rows if r[k] is not None]
        return sum(v * w for v, w in x) / sum(w for _, w in x) if x else None
    if what == "batting":
        return rows, avg("bat")
    if what == "bowling":
        return rows, avg("bowl")
    b, w = avg("bat"), avg("bowl")
    return rows, (b * w) ** 0.5 if b is not None and w is not None else None

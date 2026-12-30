"""Insights, Analytics and Stories, the picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): the sums under them. The
three totals to aim for (49F), what home is worth (50D, 50E, 50F), which way the game is going (51A, 51C), what can be chased (52C), what wins
in every format (53D), the four kinds of batter and bowler (54A, 54C) and the one each side leans on (55D, 55F). The words are
server/insightlook.py's. Several competitions: each on its own, or against its own usual and then added up; a figure in runs is never
added to another format's."""

from __future__ import annotations

from math import log, sqrt

import numpy as np
import pandas as pd

from . import insights as I
from . import players as PL
from .stats import begun_in, KIND

LEAST = 20                                                                  # finished games before a total to aim for is worked out
PULL = 20                                                                   # games at the competition's usual mixed into one season's
# How steeply winning goes with runs: 23 T20 games once said 159 was even and 176 won nine in ten, 24 others that 328, 328 and 329 were the three totals, and a first-class league that nine in ten
# took 1,292 (25 December). Measured on the owner's 33 competitions, nearly all of what sets two of a kind apart is luck: the real spread between them is about 0.2, so each is pulled to its kind's with
# the weight 1 / 0.2 squared (about 130 games).
STEEP = {"one": 1.3, "t20": 1.65, "multi": 0.6}
LEAN = 25.0
GOALS = (("even", 0.5), ("three", 0.75), ("nine", 0.9))


# --------------------------------------------------------------------------- 49F · three totals to aim for
def _curve(z: np.ndarray, y: np.ndarray, usual: float = 0.0, lean: float = 1e-6) -> tuple[float, float]:
    """(slope, level) of the chance of winning = 1 / (1 + e^-(slope z + level)): Newton's method, the slope pulled towards `usual` with the weight `lean`."""
    w = np.array([usual, 0.0])
    x = np.column_stack([z, np.ones(len(z))])
    pull = np.array([lean, 1e-6])
    for _ in range(60):
        p = 1 / (1 + np.exp(-np.clip(x @ w, -30, 30)))
        step = np.linalg.solve((x * (p * (1 - p))[:, None]).T @ x + np.diag(pull), x.T @ (y - p) - pull * (w - np.array([usual, 0.0])))
        w = w + step
        if np.abs(step).max() < 1e-10:
            break
    return float(w[0]), float(w[1])


def _games(career, section: str) -> pd.DataFrame:
    """Every finished first innings of a competition that wasn't cut short by rain (a tie is neither won nor lost: left out)."""
    m = career.matches
    d = I.first_innings(career, m.match_id[m.section == section])
    return d[d.outcome != "tied"]


def steep(career, kind: str) -> float:
    """How steeply winning goes with runs in this kind of cricket, over every competition of the career together: the slope of the curve for a spread of runs (one standard deviation of the
    first innings there), each competition with its own level. A young career leans on STEEP."""
    from .keep import on_career

    def make():
        m = career.matches
        zs, ys, at = [], [], []
        for s in sorted(m.section[m.format.map(KIND) == kind].unique()):
            d = _games(career, s)
            runs, won = d.runs.to_numpy(dtype=float), (d.outcome == "won").to_numpy(dtype=float)
            if len(d) < 8 or not 0 < won.mean() < 1 or not runs.std():
                continue
            zs.append((runs - runs.mean()) / runs.std())
            ys.append(won)
            at.append(np.full(len(d), len(at)))
        k = STEEP[kind]
        if not zs:
            return k
        z, y, at = np.concatenate(zs), np.concatenate(ys), np.concatenate(at)
        level = np.zeros(at.max() + 1)
        add = lambda v: np.bincount(at, weights=v, minlength=len(level))      # noqa: E731
        for _ in range(60):                                                      # (one slope and a level for each: Newton's method, the levels worked out of the way)
            p = 1 / (1 + np.exp(-np.clip(k * z + level[at], -30, 30)))
            w = p * (1 - p)
            b, c, g = add(w * z), add(w) + 1e-3, add(y - p) - 1e-3 * level
            step = ((z * (y - p)).sum() - LEAN * (k - STEEP[kind]) - (b * g / c).sum()) / ((w * z * z).sum() + LEAN - (b * b / c).sum())
            level = level + (g - b * step) / c
            k += step
            if abs(step) < 1e-10:
                break
        return float(k)
    return on_career(career, ("steep", kind), make)


def _level(z: np.ndarray, y: np.ndarray, slope: float, usual: float) -> float:
    """One season's own level: the slope is the whole competition's, and PULL games at its usual level are mixed in."""
    a, pen = usual, PULL / 4                                                 # (a game of even chances says a quarter)
    for _ in range(60):
        p = 1 / (1 + np.exp(-np.clip(slope * z + a, -30, 30)))
        step = ((y - p).sum() - pen * (a - usual)) / ((p * (1 - p)).sum() + pen)
        a += step
        if abs(step) < 1e-10:
            break
    return float(a)


def goals(career, section: str, ids) -> dict | None:
    """The totals batting first that win half, three quarters and nine tenths of the time in one competition: the curve through every
    finished game that wasn't cut short by rain (a draw isn't a win; a tie is left out), with one season's own level when `ids` are only some of
    them. How steep it is leans on every competition of its kind (`steep`), the more the fewer games it has itself. None with fewer than LEAST games, or when more runs don't mean more wins."""
    every = _games(career, section)
    here = every[every.match_id.isin(set(ids))]
    won = (every.outcome == "won").to_numpy(dtype=float)
    if len(every) < LEAST or not 0 < won.mean() < 1 or here.empty:
        return None
    runs = every.runs.to_numpy(dtype=float)
    mean, sd = runs.mean(), runs.std() or 1.0
    slope, level = _curve((runs - mean) / sd, won, steep(career, KIND[career.matches.format[career.matches.section == section].iloc[0]]), LEAN)
    if slope <= 0:
        return None
    if len(here) < len(every):
        level = _level((here.runs.to_numpy(dtype=float) - mean) / sd, (here.outcome == "won").to_numpy(dtype=float), slope, level)
    out = {k: int(round(mean + (log(p / (1 - p)) - level) / slope * sd)) for k, p in GOALS}
    return dict(section=section, games=len(here), highest=int(here.runs.max()), won=int((here.outcome == "won").sum()), **out)


# --------------------------------------------------------------------------- 50D, 50E, 50F · what home is worth
def _at_home(career, sections) -> pd.DataFrame:
    m = career.matches
    return m[m.section.isin(set(sections)) & ~m.neutral.astype(bool) & (m.result_type != "no result")]


def home_boards(career, sections: list[str]) -> list[dict]:
    """For each competition with home grounds: matches the home side won, the visitors won, and neither; the home side's share of those
    with a winner, whether that's more than luck (two standard errors from half), and the runs each averaged a wicket."""
    m = _at_home(career, sections)
    inn = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))]
    home = inn.match_id.map(m.set_index("match_id").home) == inn.team
    sec = inn.match_id.map(m.set_index("match_id").section)
    out = []
    for s in [x for here in (set(m.section),) for x in sections if x in here]:
        g, mine, theirs = m[m.section == s], inn[home & (sec == s)], inn[~home & (sec == s)]
        w, a = int((g.winner == g.home).sum()), int((g.winner == g.away).sum())
        n = w + a
        per = lambda x: float(x.runs.sum() / x.wickets.sum()) if x.wickets.sum() else np.nan   # noqa: E731
        out.append(dict(section=s, matches=len(g), home=w, away=a, drawn=int((g.result_type == "draw").sum()), tied=int(len(g) - n - (g.result_type == "draw").sum()), share=w / n * 100 if n else np.nan,
                        sure=bool(n and abs(w / n - 0.5) >= 1 / sqrt(n)), rpw_home=per(mine), rpw_away=per(theirs)))
    return out


def home_together(boards: list[dict]) -> dict:
    """Several of them as one: every match counted once."""
    w, a = sum(b["home"] for b in boards), sum(b["away"] for b in boards)
    n = w + a
    return dict(matches=sum(b["matches"] for b in boards), home=w, away=a, drawn=sum(b["drawn"] for b in boards), tied=sum(b["tied"] for b in boards), share=w / n * 100 if n else np.nan,
                sure=bool(n and abs(w / n - 0.5) >= 1 / sqrt(n)))


HOME_LEAST = 8


def home_sides(career, sections: list[str]) -> tuple[pd.DataFrame, int]:
    """(every side with HOME_LEAST matches or more both at home and away, how many sides have fewer): columns team, home and away (win %, by stats.win_pct: a
    tie is left out), gap (points better at home), sure (more than luck), and the matches won, lost and drawn each way (hw, hl, hd, aw, al, ad).
    Several competitions: the two percentages are of the same mix of them, so a side that plays its Tests away and its T20s at home isn't
    compared across formats."""
    m = _at_home(career, sections)
    m = m[m.result_type != "tie"]
    a = pd.concat([pd.DataFrame(dict(team=m.home, section=m.section, at="h", o=np.where(m.winner == m.home, "w", np.where(m.winner == m.away, "l", "d")))),
                   pd.DataFrame(dict(team=m.away, section=m.section, at="a", o=np.where(m.winner == m.away, "w", np.where(m.winner == m.home, "l", "d"))))])
    n = (a["at"] + a.o).groupby([a.team, a.section]).value_counts().unstack(fill_value=0).reindex(columns=["hw", "hl", "hd", "aw", "al", "ad"], fill_value=0)
    nh, na = n[["hw", "hl", "hd"]].sum(axis=1), n[["aw", "al", "ad"]].sum(axis=1)
    w = (nh * na / (nh + na).clip(lower=1)).astype(float)                       # nothing where one of the two was never played
    p = (n.hw + n.aw) / (nh + na).clip(lower=1)
    q = pd.DataFrame(dict(w=w, h=w * n.hw / nh.clip(lower=1), a=w * n.aw / na.clip(lower=1), v=w ** 2 * p * (1 - p) * (1 / nh.clip(lower=1) + 1 / na.clip(lower=1))))
    g = q.groupby(level="team").sum().join(n.groupby(level="team").sum())
    enough = (g[["hw", "hl", "hd"]].sum(axis=1) >= HOME_LEAST) & (g[["aw", "al", "ad"]].sum(axis=1) >= HOME_LEAST) & (g.w > 0)
    few = int((~enough).sum())
    g = g[enough]
    g = g.assign(home=g.h / g.w * 100, away=g.a / g.w * 100, se=np.sqrt(g.v) / g.w * 100)
    g["gap"] = g.home - g.away
    g["sure"] = (g.gap.abs() >= 2 * g.se) & (g.se > 0)
    g = g.assign(gap=g.gap.round(9))            # (level by the sums is level, however the last digit falls: by name)
    g = g.rename_axis("team").reset_index().sort_values(["gap", "team"], ascending=[False, True], kind="stable").reset_index(drop=True)
    return g[["team", "home", "away", "gap", "sure", "hw", "hl", "hd", "aw", "al", "ad"]], few


def home_and_away(career, sections: list[str], team: str) -> pd.DataFrame:
    """One side's matches against each opponent at home and away: opp, and won, lost, drawn, tied each way; the ones met most first."""
    m = _at_home(career, sections)
    m = m[(m.home == team) | (m.away == team)]
    cols = ["hw", "hl", "hd", "ht", "aw", "al", "ad", "at"]
    if m.empty:
        return pd.DataFrame(columns=["opp", *cols])
    at = m.home == team
    opp = np.where(at, m.away, m.home)
    o = np.where(m.winner == team, "w", np.where(m.winner != "", "l", np.where(m.result_type == "tie", "t", "d")))
    g = pd.Series(np.where(at, "h", "a") + o.astype(object), index=m.index).groupby(pd.Series(opp, index=m.index, name="opp")).value_counts().unstack(fill_value=0)
    g = g.reindex(columns=cols, fill_value=0).astype(int)
    return g.assign(n=g.sum(axis=1)).reset_index().sort_values(["n", "opp"], ascending=[False, True]).drop(columns="n").reset_index(drop=True)


# --------------------------------------------------------------------------- 51A, 51C · which way is it going?
def trend(values, weights) -> dict:
    """Whether a run of seasons is really going anywhere: the straight line through them, each season counting by its matches. `way`: 1, -1 or
    0 (nothing more than the seasons' own ups and downs); `low`, `high`: where most seasons lie (their average, one spread either side)."""
    v, w = np.asarray(values, dtype=float), np.asarray(weights, dtype=float)
    n = len(v)
    mean = float((v * w).sum() / w.sum())
    sd = float(np.sqrt((w * (v - mean) ** 2).sum() / w.sum()))
    way = 0
    if n >= 5 and sd > 1e-9:
        x = np.arange(n, dtype=float)
        x0 = (x * w).sum() / w.sum()
        sxx = (w * (x - x0) ** 2).sum()
        b = (w * (x - x0) * (v - mean)).sum() / sxx
        left = (w * (v - mean - b * (x - x0)) ** 2).sum() / (n - 2)
        se = sqrt(left / sxx) if left > 0 else 0.0
        # (2.4 standard errors, and at least a spread's worth from the first to the last: six charts are looked at together)
        if abs(b) * (n - 1) >= sd and (se == 0 or abs(b) / se >= 2.4):
            way = 1 if b > 0 else -1
    return dict(way=way, mean=mean, low=mean - sd, high=mean + sd)


# --------------------------------------------------------------------------- 52C · what can be chased?
CHASES = {"multi": [100, 200, 250, 300, 350, 400], "one": [200, 230, 260, 290, 320, 350], "t20": [120, 140, 160, 180, 200, 220], "hundred": [100, 120, 140, 160, 180]}


def chases(career, ids) -> pd.DataFrame:
    """Every chase by the size of the target: band, played, won, other (drawn), lost, pct (a tie is left out, as in every win percentage). Multi-day cricket: the target of the fourth
    innings; one-day and T20 cricket: the target after the first (games cut short by rain are left out: theirs was set again)."""
    m = career.matches[career.matches.match_id.isin(set(ids)) & ~career.matches.result_type.isin(["no result", "tie"])]
    if "rain" in m:
        m = m[~m.rain.astype(bool)]
    if m.empty:
        return pd.DataFrame(columns=["band", "played", "won", "other", "lost", "pct"])
    f = m.format.mode().iloc[0]
    kind = KIND.get(f, "t20")
    inn = begun_in(career)[begun_in(career).match_id.isin(set(m.match_id))]
    if kind == "multi":
        last = inn[inn.innings_no == 4].drop_duplicates("match_id").set_index("match_id")
        early = inn[inn.innings_no < 4]
        own = early.match_id.map(last.team) == early.team
        target = early.runs.where(~own, -early.runs)[early.match_id.isin(last.index)].groupby(early.match_id).sum() + 1
        chaser = last.team
    else:
        first = inn[inn.innings_no == 1].drop_duplicates("match_id").set_index("match_id")
        target, chaser = first.runs + 1, inn[inn.innings_no == 2].drop_duplicates("match_id").set_index("match_id").team
    d = pd.DataFrame(dict(target=target, chaser=chaser)).dropna()
    win = m.set_index("match_id").winner.reindex(d.index)
    d["o"] = np.where(win == d.chaser, "won", np.where(win == "", "other", "lost"))
    edges = CHASES["hundred" if f == "The Hundred" else kind]
    names = [f"Under {edges[0]}"] + [f"{a}–{b - 1}" for a, b in zip(edges, edges[1:])] + [f"{edges[-1]} or more"]
    d["band"] = np.digitize(d.target, edges)
    g = d.groupby("band").o.value_counts().unstack(fill_value=0).reindex(columns=["won", "other", "lost"], fill_value=0)
    g["played"] = g.sum(axis=1)
    g["pct"] = g.won / g.played * 100
    g.insert(0, "name", [names[i] for i in g.index])
    return g.reset_index(drop=True).rename(columns={"name": "band"})[["band", "played", "won", "other", "lost", "pct"]]


# --------------------------------------------------------------------------- 53D · what wins, in every format
WINS = {"Fewer wickets lost": "Lose fewer wickets", "Higher run rate": "Score faster", "More dot balls bowled (share)": "Bowl more dot balls", "stands": "Make more big stands",
        "Best bowling figures (most wickets by one bowler)": "Have the best bowler", "More fours": "Hit more fours", "Higher top score (one batter)": "Have the top scorer", "More sixes": "Hit more sixes",
        "Fewer extras given away": "Give away fewer extras"}


def _do(measure: str) -> str:
    """"More fours" as something to do: "Hit more fours"."""
    return WINS["stands"] if measure.endswith("stands") else WINS.get(measure, measure)


def what_wins(career, parts: list[tuple[str, list]]) -> tuple[list[str], dict]:
    """(the things to do better than the other side, the ones that decide most first; {competition: {thing: (win %, games)}})."""
    each = {}
    for sec, ids in parts:
        w = PL.what_wins(career, ids)
        if len(w):
            each[sec] = {_do(r.measure): (float(r.won_pct), int(r.games)) for r in w.itertuples()}
    names = {n for d in each.values() for n in d}
    return sorted(names, key=lambda n: (-np.mean([d[n][0] for d in each.values() if n in d]), n)), each


# --------------------------------------------------------------------------- 55D, 55F · the one each side leans on
FIRE = {"t20": (30, 15), "one": (50, 25), "multi": (50, 25)}                    # a good one, and out under
LEANS_LEAST, STEADY, EVEN = 8, 8, 100 / 11


def leans(career, parts: list[tuple[str, list]], current: bool, least: int = LEANS_LEAST) -> pd.DataFrame:
    """Every batter's share of their side's runs in the innings they batted in (`least` innings or more): team, player, innings, share (%), and what
    the side made, as a % of its usual, when they fired (`good`, with how often `goods`) and when they were out cheaply (`bad`, `bads`). One competition: `good_runs`
    and `bad_runs` are the totals themselves. Several: each competition's share counts by its innings, and each total is against
    the side's usual total there. `current`: only those still playing. The order is by the share with STEADY innings at an even eleventh
    mixed in, so eight good innings don't pass a hundred."""
    from .stillplaying import playing
    each = []
    for sec, ids in parts:
        inn = PL.innings(career, ids)
        inn = inn[inn.team_total > 0]
        if inn.empty:
            continue
        m = career.matches[career.matches.match_id.isin(set(ids))]
        kind = KIND.get(m.format.mode().iloc[0], "t20")
        hi, lo = FIRE[kind]
        usual = inn.drop_duplicates(["match_id", "innings_no", "team"]).groupby("team").team_total.mean()
        g = inn.assign(rel=inn.team_total / inn.team.map(usual) * 100, good=inn.runs >= hi, bad=(inn.runs < lo) & inn.out.astype(bool))
        if current:
            still = {t: playing(career, sec, t) for t in g.team.unique()}
            g = g[[p in still[t] for p, t in zip(g.player, g.team)]]
        each.append(g[["team", "player", "runs", "team_total", "rel", "good", "bad"]].assign(section=sec))
    cols = ["team", "player", "innings", "runs", "share", "good", "goods", "good_runs", "bad", "bads", "bad_runs"]
    d = pd.concat(each, ignore_index=True) if each else pd.DataFrame()
    if d.empty:
        return pd.DataFrame(columns=cols)
    k = ["team", "player"]
    s = d.groupby([*k, "section"]).agg(n=("runs", "size"), r=("runs", "sum"), t=("team_total", "sum"))
    s["w"] = s.n * s.r / s.t * 100
    g = s.groupby(level=k)[["n", "r", "w"]].sum()
    out = pd.DataFrame(dict(innings=g.n.astype(int), runs=g.r.astype(int), share=g.w / g.n))
    for name in ("good", "bad"):
        x = d[d[name]].groupby(k).agg(a=("rel", "mean"), n=("rel", "size"), t=("team_total", "mean"))
        out[name], out[name + "s"], out[name + "_runs"] = x.a, x.n, x.t
    out[["goods", "bads"]] = out[["goods", "bads"]].fillna(0).astype(int)
    out = out[out.innings >= least].reset_index()
    out["_by"] = (out.share * out.innings + EVEN * STEADY) / (out.innings + STEADY)
    return out.sort_values(["_by", "runs", "player"], ascending=[False, False, True]).reset_index(drop=True)[cols]


def lately(career, parts: list[tuple[str, list]], seasons: int = 2) -> list[tuple[str, list]]:
    """The same competitions, each cut to its last `seasons` seasons and the one still being played."""
    from .extras import season_in_progress
    m = career.matches
    out = []
    for sec, ids in parts:
        x = m[m.match_id.isin(set(ids))]
        keep = sorted(x.season.unique())[-seasons - (season_in_progress(career, sec) is not None):]
        out.append((sec, list(x.match_id[x.season.isin(keep)])))
    return out


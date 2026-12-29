"""The picked charts of Leaders and Records (46D to 48B), Insights, Analytics and Stories (49F to 55F) and of the two up-close tabs (17B to 22E), their
sums counted again another way (24 December): by hand on small made-up careers, and from the tables of two made-up seasons."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import insightlook as IL
from ccstats import leaderlook as LL
from ccstats import leaders as L
from ccstats import rankings as R
from ccstats import seasonal as SN
from ccstats import upclose as UC
from ccstats import whatfor as WF
from ccstats.loader import Career
from ccstats.stats import KIND, Scope
from fakecareer import Book, side
from server import insightlook as ILK
from server import leaderlook as LLK
from server import leaderspage as LP
from server import styleguide as SG
from server import upclose as UPC


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons of every kind of cricket (1,278 matches)."""
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


SECS = ("Tests", "ODIs", "T20Is", "Indian Premier League")


# --------------------------------------------------------------------------- 46 · how many, and how good
def test_every_stat_on_offer_has_its_two_questions(two):
    """24 December: "big stands broken" had none, so its three charts couldn't be worked out."""
    for disc, table in (("Batting", LL.BAT), ("Bowling", LL.BOWL)):
        for sec in SECS:
            b = L.board(two, Scope(sections=[sec]), disc, "")
            for s in L.stats_for(b.base, disc):
                assert s.id in table, (disc, s.id)
                q = table[s.id]
                assert {q.many, q.top, q.bottom} <= set(b.table.columns), (disc, s.id)


@pytest.mark.parametrize("disc", ["Batting", "Bowling"])
def test_how_many_and_how_good_counted_again(two, disc):
    """Every figure is its two totals divided, the average the same over everybody, and nobody who qualifies is left out: with none of what it's "for every" of
    (balls for every six, and not a six) they're the last of all."""
    table, none = LL.BAT if disc == "Batting" else LL.BOWL, 0
    for sec in ("Tests", "T20Is"):
        base = L.board(two, Scope(sections=[sec]), disc, "")
        for sid in [s.id for s in L.stats_for(base.base, disc)]:
            b = L.board(two, Scope(sections=[sec]), disc, sid)
            q, d, avg = LL.two_ways(two, Scope(sections=[sec]), disc, sid, b.pool, False)
            pool = b.pool.set_index("player")
            top, bottom = pool[q.top].astype(float), pool[q.bottom].astype(float)
            flat = q.top in ("runs_above_average", "runs_saved")
            assert avg == (0 if flat else pytest.approx(top.sum() / bottom.sum() * q.times)), sid
            out = [p for p in pool.index if p not in set(d.player)]
            assert all(bottom[p] == 0 and (not q.low or top[p] == 0) for p in out), (sid, out)      # (never out has no average: nothing else is left out)
            for r in d.itertuples():
                assert r.many == pytest.approx(pool[q.many][r.player]) and r.n == pool.innings[r.player]
                if bottom[r.player]:
                    assert r.good == pytest.approx(top[r.player] / bottom[r.player] * q.times)
                else:
                    assert math.isinf(r.good) and q.low and not r.beat
                    none += 1
                assert r.beat == ((r.good < avg) if q.low else (r.good > avg)), (sid, r.player)
    assert none > 5


def test_the_four_boxes_hold_everybody_once_and_the_lists_are_in_order(two):
    seen = 0
    for sec in ("Tests", "Indian Premier League", "Tests|ODIs|T20Is"):
        for disc, stat, view in (("Batting", "runs", "Best"), ("Batting", "sixes", "Best"), ("Batting", "sixes", "Worst"), ("Bowling", "wickets", "Best"), ("Bowling", "economy", "Best"), ("Bowling", "stands_broken", "Best")):
            d = LP.stat_by_stat(two, dict(section=sec, disc=disc, stat=stat, view=view), ["England"])
            assert "look_missing" not in d, (sec, stat, d.get("look_missing"))
            look = d["look"]
            can = WF.who(two, sec.split("|"), "bat" if disc == "Batting" else "bowl")      # (batting is about batters and all-rounders, bowling about bowlers and all-rounders)
            assert not {r["player"] for x in look["lists"].values() if isinstance(x, dict) for r in x["rows"]} - can
            n = {b["key"]: b["count"] for b in look["four"]["boxes"]}
            b = L.board(two, Scope(sections=sec.split("|")), disc, stat, best=view == "Best")
            q, every, _ = LL.two_ways(two, Scope(sections=sec.split("|")), disc, stat, b.pool, "|" in sec)
            assert sum(n.values()) == int(every.player.isin(can).sum())
            left = [int(r["many"].replace(",", "")) for r in look["lists"]["left"]["rows"]]
            assert left == sorted(left, reverse=True)
            up = every.set_index("player").up
            right = [up[r["player"]] for r in look["lists"]["right"]["rows"]]
            assert right == sorted(right, reverse=view == "Best")
            assert set(look["lists"]["both"]) == {r["player"] for r in look["lists"]["left"]["rows"]} & {r["player"] for r in look["lists"]["right"]["rows"]}
            bars = [r["value"] for r in look["each"]["rows"]]
            assert all(v is not None for v in bars) and [up[r["player"]] for r in look["each"]["rows"]] == sorted((up[r["player"]] for r in look["each"]["rows"]), reverse=view == "Best")
            seen += 1
    assert seen == 18


def test_a_stat_over_several_formats_is_against_each_formats_own_usual(two):
    """Everybody exactly as often as usual in each format would read level; here each player's figure worked out again, format by format."""
    from ccstats.stats import player_tables
    secs = ["Tests", "T20Is"]
    fair, _ = __import__("ccstats.deep", fromlist=["deep"]).fair_index(two, Scope(sections=secs), "Bowling", "stands_broken", "section")
    num: dict = {}
    for s in secs:
        _, bowl, _, base = player_tables(two, Scope(sections=[s]))
        t = L.with_stands(two, Scope(sections=[s]), bowl, base)
        usual = t.stands_broken.sum() / t.innings.sum()
        for p, n, k in zip(t.player, t.innings, t.stands_broken):
            if n:
                a, b = num.get(p, (0.0, 0.0))
                num[p] = (a + k / n / usual * n, b + n)
    assert len(fair) > 40
    for p, v in fair.items():
        assert v == pytest.approx((num[p][0] / num[p][1] - 1) * 100), p


# --------------------------------------------------------------------------- 47A · who held the throne
def test_the_reigns_of_a_record_cover_the_whole_time(two):
    ids = two.matches[two.matches.section == "Tests"].match_id
    tl = SN.record_timeline(two, ids)
    end = two.matches.date[two.matches.match_id.isin(set(ids))].max()
    for name, steps in tl.groupby("record"):
        steps = steps.sort_values("step")
        t = LLK.throne(steps, end, ["England"])
        assert len(t["reigns"]) == len(steps) and [r["value"] for r in t["reigns"]] == [str(v).split(" (")[0] for v in steps.value]
        assert sum(r["days"] for r in t["reigns"]) == (end - steps.date.iloc[0]).days and t["reigns"][-1]["until"] is None
        assert all(r["mine"] == (r["team"] == "England") for r in t["reigns"])
    assert LLK._long(8) == "8 days" and LLK._long(1) == "1 day" and LLK._long(150) == "5 months" and LLK._long(730) == "2 years" and LLK._long(3950) == "10.8 years"


# --------------------------------------------------------------------------- 48B · what it would take
def test_what_it_would_take_adds_up(two):
    """With the second season half played: what each needs in every match left, and the chance of it."""
    from test_round9_chances import upto
    seen, half = 0, upto(two, "2027-05-05")
    for sec in half.matches.section.unique():
        for what, x in LL.it_would_take(half, sec, top=50).items():
            if x.empty:
                continue
            assert list(x.chance) == sorted(x.chance, reverse=True) and x.chance.between(0, 100).all()
            for r in x.itertuples():
                assert r.need == pytest.approx(max(r.record + 1 - r.so_far, 0) / r.left)
                if r.need == 0:
                    assert r.chance == 100
                seen += 1
            # needing more than usual is less than an even chance, needing less is more
            y = x[(x.need > 0)]
            assert (y.chance[y.need > y.usual * 1.05] < 50).all() and (y.chance[y.need < y.usual * 0.9] > 50).all()
    assert seen >= 20


# --------------------------------------------------------------------------- 49F · three totals to aim for
def _logit_games(n: int, seed: int = 5, slope: float = 0.03, mid: float = 250.0):
    """One-day games whose side batting first wins as often as a curve says: even at `mid`, the odds growing by `slope` a run."""
    rng, b = np.random.default_rng(seed), Book()
    for k in range(n):
        runs = int(np.clip(rng.normal(mid, 45), 90, 420))
        won = rng.random() < 1 / (1 + math.exp(-slope * (runs - mid)))
        b.match(f"g{k:04d}", str((pd.Timestamp("2026-01-01") + pd.Timedelta(days=k // 4)).date()), "A", "B", section="ODIs", fmt="ODI", winner="A" if won else "B", season="2026")
        b.inns(f"g{k:04d}", 1, "A", "B", [("A1", runs, 300, False)])
        b.inns(f"g{k:04d}", 2, "B", "A", [("B1", runs - 10 if won else runs + 1, 290, False)])
    return b.career()


def test_the_three_totals_find_the_curve_the_games_were_made_from():
    c = _logit_games(4000)
    g = IL.goals(c, "ODIs", c.matches.match_id)
    for key, p in IL.GOALS:
        assert g[key] == pytest.approx(250 + math.log(p / (1 - p)) / 0.03, abs=8), key
    assert g["even"] < g["three"] < g["nine"] and g["games"] == 4000
    assert IL.goals(_logit_games(19), "ODIs", _logit_games(19).matches.match_id) is None          # too few games to say
    # more runs that don't mean more wins: nothing to aim for is said
    assert IL.goals(_logit_games(400, slope=-0.03), "ODIs", c.matches.match_id) is None


def test_a_few_games_do_not_make_the_three_totals_too_sure_of_themselves():
    """24 games in which every total from 240 on won and none below it (a made-up career of 25 December said 328, 328 and 329): how much more a bigger total wins leans on its kind of cricket
    (`steep`), so the steps between them are what they usually are; and one with hardly any sign of it doesn't ask for 1,292."""
    from server import insightlook as SL
    runs = [150 + 8 * k for k in range(24)]

    def games(won):
        b = Book()
        for k, r in enumerate(runs):
            b.match(f"g{k:02d}", f"2026-01-{k + 1:02d}", "A", "B", section="ODIs", fmt="ODI", winner="A" if won(k, r) else "B", season="2026")
            b.inns(f"g{k:02d}", 1, "A", "B", [("A1", r, 300, False)]).inns(f"g{k:02d}", 2, "B", "A", [("B1", 100, 290, False)])
        return b.career()
    for won, even in ((lambda k, r: r >= 240, 240), (lambda k, r: k % 2 == 0, 242)):
        c = games(won)
        g = IL.goals(c, "ODIs", c.matches.match_id)
        sd = float(np.std(runs))
        assert g["even"] == pytest.approx(even, abs=12) and 0.5 < (g["nine"] - g["even"]) / sd < 3.2, g
    assert IL.goals(games(lambda k, r: r >= 240), "ODIs", c.matches.match_id)["nine"] >= 275
    # a total nobody has made is said as the highest one and more
    d = SL.three_totals(c, ["ODIs"], c.matches.match_id, "ODIs")
    top = max(runs)
    for b in d["boards"]:
        for r in b["rows"]:
            assert r["value"] <= top and r["text"] == (f"{top}+" if r["beyond"] else str(r["value"]))
    assert any(b["rows"][0]["beyond"] for b in d["boards"]) and f"more than the highest total here, {top}" in d["tell"] and d["note"].startswith("+ is more than the highest total")


def test_the_three_totals_really_win_that_often(two):
    """The games whose first innings came near each total: about as many won as the board says."""
    from ccstats import insights as I
    seen = 0
    for sec in ("ODIs", "T20Is", "Indian Premier League"):
        ids = two.matches.match_id[two.matches.section == sec]
        g = IL.goals(two, sec, ids)
        d = I.first_innings(two, ids)
        for key, p in IL.GOALS[:2]:
            near = d[(d.runs - g[key]).abs() <= d.runs.std() * 0.35]
            if len(near) >= 12:
                assert abs((near.outcome == "won").mean() - p) <= 2.6 * math.sqrt(p * (1 - p) / len(near)) + 0.05, (sec, key)
                seen += 1
    assert seen >= 3


# --------------------------------------------------------------------------- 50 · what home is worth
def test_home_and_away_counted_match_by_match(two):
    m = two.matches
    for b in IL.home_boards(two, list(SECS)):
        g = m[(m.section == b["section"]) & ~m.neutral.astype(bool) & (m.result_type != "no result")]
        assert (b["matches"], b["home"], b["away"]) == (len(g), int((g.winner == g.home).sum()), int((g.winner == g.away).sum()))
        assert b["home"] + b["away"] + b["drawn"] + b["tied"] == b["matches"]
        n = b["home"] + b["away"]
        assert b["share"] == pytest.approx(b["home"] / n * 100) and b["sure"] == (abs(b["home"] / n - .5) >= 1 / math.sqrt(n))
        i = two.innings[two.innings.match_id.isin(set(g.match_id))]
        at = i.match_id.map(g.set_index("match_id").home) == i.team
        assert b["rpw_home"] == pytest.approx(i.runs[at].sum() / i.wickets[at].sum()) and b["rpw_away"] == pytest.approx(i.runs[~at].sum() / i.wickets[~at].sum())
    t = IL.home_together(IL.home_boards(two, list(SECS)))
    assert t["home"] + t["away"] + t["drawn"] + t["tied"] == t["matches"]


def test_a_side_isnt_better_at_home_for_playing_its_short_games_there():
    """England win 9 in 10 of their T20s and 1 in 10 of their Tests, home or away alike, but play the T20s at home and the Tests away: the two shares are of the
    same mix, so there's no gap at all."""
    b, k = Book(), 0
    for sec, fmt, at_home, away, rate in (("T20Is", "T20I", 30, 10, 9), ("Tests", "Test", 10, 30, 1)):
        for home, n in ((True, at_home), (False, away)):
            for i in range(n):
                k += 1
                won = i % 10 < rate
                a, z = ("England", "Rest") if home else ("Rest", "England")
                b.match(f"g{k:03d}", str((pd.Timestamp("2026-01-01") + pd.Timedelta(days=k)).date()), a, z, section=sec, fmt=fmt, winner="England" if won else "Rest")
    d, few = IL.home_sides(b.career(), ["T20Is", "Tests"])
    e = d.set_index("team").loc["England"]
    assert (e.hw, e.hl, e.aw, e.al) == (28, 12, 12, 28)          # (70% at home and 30% away as they're counted ...)
    assert e.gap == pytest.approx(0) and e.home == pytest.approx(50) and not e.sure and few == 0      # (... and level, like with like)


def test_a_sides_own_record_home_and_away(two):
    m = two.matches
    for team in ("England", "India", "Kent"):
        secs = list(m.section[(m.home == team) | (m.away == team)].unique())
        d = IL.home_and_away(two, secs, team)
        g = m[((m.home == team) | (m.away == team)) & ~m.neutral.astype(bool) & (m.result_type != "no result")]
        assert d[["hw", "hl", "hd", "ht", "aw", "al", "ad", "at"]].to_numpy().sum() == len(g)
        assert d[["ht", "at"]].to_numpy().sum() == (g.result_type == "tie").sum() and d[["hd", "ad"]].to_numpy().sum() == (g.result_type == "draw").sum()
        assert d[["hw", "aw"]].to_numpy().sum() == (g.winner == team).sum()
        for r in d.itertuples():
            x = g[(g.home == r.opp) | (g.away == r.opp)]
            assert (r.hw, r.al) == (int(((x.home == team) & (x.winner == team)).sum()), int(((x.away == team) & (x.winner == r.opp)).sum()))
    d, few = IL.home_sides(two, ["Tests"])
    assert (d.gap == d.home - d.away).all() and list(d.gap) == sorted(d.gap, reverse=True)
    assert (d[["hw", "hl", "hd"]].sum(axis=1) >= IL.HOME_LEAST).all() and (d[["aw", "al", "ad"]].sum(axis=1) >= IL.HOME_LEAST).all()


# --------------------------------------------------------------------------- 51 · which way is it going?
def test_a_trend_is_only_called_one_when_the_seasons_really_go_somewhere():
    w = [50] * 10
    assert IL.trend([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], w)["way"] == 1 and IL.trend([10, 9, 8, 7, 6, 5, 4, 3, 2, 1], w)["way"] == -1
    assert IL.trend([5, 5, 5, 5, 5, 5], [50] * 6)["way"] == 0 and IL.trend([1, 2, 3, 4], [50] * 4)["way"] == 0      # (four seasons can't say)
    rng = np.random.default_rng(3)
    false = sum(IL.trend(rng.normal(30, 2, 10), w)["way"] != 0 for _ in range(600))
    assert false <= 30, f"{false} of 600 careers that go nowhere were called a trend"      # (under one chart in twenty)
    t = IL.trend([10, 20], [30, 10])
    assert t["mean"] == pytest.approx(12.5) and t["low"] < 12.5 < t["high"]


# --------------------------------------------------------------------------- 52C · what can be chased?
def test_the_chases_counted_from_the_targets(two):
    m = two.matches
    for sec in ("Tests", "ODIs", "Indian Premier League"):
        ids = m.match_id[m.section == sec]
        d = IL.chases(two, ids)
        got = {"won": 0, "other": 0, "lost": 0}
        inn = two.innings[two.innings.match_id.isin(set(ids))]
        for r in m[(m.section == sec) & m.result_type.isin(["win", "draw"]) & ~m.rain.astype(bool)].itertuples():      # (a tie is neither won nor lost)
            x = inn[inn.match_id == r.match_id].sort_values("innings_no")
            last = 4 if KIND[r.format] == "multi" else 2
            if (x.innings_no == last).any():
                chaser = x.team[x.innings_no == last].iloc[0]
                got["won" if r.winner == chaser else "other" if r.winner == "" else "lost"] += 1
        assert {k: int(d[k].sum()) for k in got} == got, sec
        assert (d.won + d.other + d.lost == d.played).all() and d.pct.to_numpy() == pytest.approx((d.won / d.played * 100).to_numpy())


def test_a_target_goes_into_its_own_band():
    b = Book()
    for k, (first, target_won) in enumerate(((198, True), (199, False), (229, True), (349, False), (350, True))):       # (targets of 199, 200, 230, 350 and 351)
        b.match(f"g{k}", f"2026-01-0{k + 1}", "A", "B", section="ODIs", fmt="ODI", winner="B" if target_won else "A")
        b.inns(f"g{k}", 1, "A", "B", [("A1", first, 300, False)]).inns(f"g{k}", 2, "B", "A", [("B1", first + 1 if target_won else 100, 300, False)])
    c = b.career()
    d = IL.chases(c, c.matches.match_id).set_index("band")
    assert d.played.to_dict() == {"Under 200": 1, "200–229": 1, "230–259": 1, "350 or more": 2} and d.won.to_dict() == {"Under 200": 1, "200–229": 0, "230–259": 1, "350 or more": 1}


# --------------------------------------------------------------------------- 55 · the one each side leans on
def test_the_share_of_the_runs_by_hand():
    """A1 makes 50 of 100 and 10 of 60; T20s: a good one is 30, a cheap one under 15 (and out)."""
    b = Book()
    for k, (one, rest) in enumerate(((50, 50), (10, 50)) * 5):
        b.match(f"g{k:02d}", f"2026-01-{k + 1:02d}", "A", "B", section="Lg", fmt="T20", level="Franchise", winner="A")
        b.inns(f"g{k:02d}", 1, "A", "B", [("A1", one, 30, True), ("A2", rest, 60, True)]).inns(f"g{k:02d}", 2, "B", "A", side("B", [5]))
    c = b.career()
    d = IL.leans(c, [("Lg", list(c.matches.match_id))], current=False).set_index("player")
    assert d.share["A1"] == pytest.approx(300 / 800 * 100) and d.share["A2"] == pytest.approx(500 / 800 * 100)
    assert (d.goods["A1"], d.bads["A1"], d.good_runs["A1"], d.bad_runs["A1"]) == (5, 5, 100, 60)
    assert d.good["A1"] == pytest.approx(100 / 80 * 100) and d.bad["A1"] == pytest.approx(60 / 80 * 100) and d.goods["A2"] == 10


# --------------------------------------------------------------------------- 17B, 17D, 19C · one result after another
def test_the_runs_of_results_and_what_follows():
    o = list("WWWLDLLWTWW")
    assert UC.chains(o) == [(0, 2), (5, 6), (9, 10)] and UC.chains(o, 1) == [(0, 2), (3, 3), (5, 6), (7, 7), (9, 10)]
    assert UC.followed(o) == {"W": [1, 2, 3, 8, 10], "L": [4, 6, 7]} and UC.chains([]) == [] and UC.chains(["D", "D"]) == []
    assert UC.shared([4]) == 0 and UC.shared([1, 1, 1]) == 1 and UC.shared([2, 2]) == pytest.approx(1 - 4 / 12) and UC.shared([1]) == 0
    rng = np.random.default_rng(1)
    who = np.repeat(range(4), (5, 3, 2, 1))          # the chance that two wins picked at random had different heroes, tried 20,000 times
    pairs = [rng.choice(who, 2, replace=False) for _ in range(20000)]
    assert UC.shared([5, 3, 2, 1]) == pytest.approx(np.mean([a != b for a, b in pairs]), abs=0.015)


def test_a_side_up_close_counted_from_its_results(two):
    m = two.matches
    for sec in ("Tests", "Indian Premier League", "T20 Blast", "Ranji Trophy"):
        team = m.home[m.section == sec].value_counts().index[0]
        d = UPC.side(two, [sec], team, "all", [team])
        rs = [r for r in reversed(SG.results(two, team, UPC._played(two, [sec], "", team))) if r["outcome"] != "NR"]
        o = [r["outcome"] for r in rs]
        after = {k: [b for a, b in zip(o, o[1:]) if a == k] for k in ("W", "L")}
        for s in d["next"]["sides"]:
            x = after[s["o"]]
            assert (s["n"], s["same"], s["tally"]) == (len(x), x.count(s["o"]), [x.count("W"), x.count("D") + x.count("T"), x.count("L")])
            assert sum(s["lasted"]) == len([1 for a, b in UC.chains(o, 1) if o[a] == s["o"]])
        if d.get("chains"):
            for r in d["chains"]["rows"]:
                assert r["n"] == len(r["matches"]) >= 2 and {m["o"] for m in r["matches"]} == {r["o"]} and (r["by"] is None or r["by"]["o"] != r["o"])
        h = d.get("heroes")
        if h:
            won = sum(x == "W" for x in o)
            assert h["wins"] == won and sum(p["n"] for p in h["players"]) + h["rest"] + h["others"] == won


# --------------------------------------------------------------------------- 20D · the rank, season by season
def test_the_places_are_the_ratings_own(two):
    for sec in ("Tests", "Indian Premier League"):
        elo, hist = R.team_elo(two, sec)
        for team in list(elo.team)[:6]:
            p = UC.places(two, sec, team)
            assert p["place"] == list(elo.team).index(team) + 1 == p["rows"][-1]["place"] and p["of"] == len(elo)
            for (season, day), r in list(zip(R.season_ends(two, sec), p["rows"]))[:-1]:
                then = hist[hist.date <= day].sort_values("date", kind="stable").groupby("team").after.last()
                assert r["season"] == season and r["of"] == len(then) and (r["place"] is None or r["place"] == 1 + int((then > then[team] + 1e-9).sum()))
            assert (p["above"] is None) == (p["place"] == 1) and (p["below"] is None) == (p["place"] == p["of"])
    assert UC.places(two, "Tests", "Nobody") is None


# --------------------------------------------------------------------------- 21H · this season against last
def test_this_season_against_last_counted_again(two):
    m = two.matches
    for sec in ("Tests", "Indian Premier League", "T20 Blast"):
        team = m.home[m.section == sec].value_counts().index[0]
        seasons = sorted(m.season[m.section == sec].astype(str).unique())
        now, was = (list(m.match_id[(m.section == sec) & (m.season.astype(str) == s)]) for s in (seasons[-1], seasons[0]))
        t = UC.two_seasons(two, [sec], team, now, was)
        for job, table, col in (("bat", two.batting[two.batting.did_bat], "runs"), ("bowl", two.bowling[two.bowling.balls > 0], "wickets")):
            d = table[(table.team == team)]
            can = WF.who(two, [sec], job)
            assert t[job] and all(r["player"] in can for r in t[job])
            for r in t[job]:
                x = d[d.player == r["player"]]
                assert (r["now"], r["before"]) == (x[col][x.match_id.isin(now)].sum(), x[col][x.match_id.isin(was)].sum())
            assert [r["now"] for r in t[job]] == sorted((r["now"] for r in t[job]), reverse=True)


# --------------------------------------------------------------------------- 22E · the eleven steps
def test_the_steps_are_shares_of_the_runs(two):
    m = two.matches
    parts = [(s, list(m.match_id[m.section == s])) for s in ("Tests", "ODIs")]
    d = UC.steps(two, parts, "England")
    b = two.batting[two.batting.did_bat & (two.batting.team == "England")]
    b = b[b.match_id.isin(set(parts[0][1]) | set(parts[1][1]))]
    assert list(d.position) == list(range(1, 12)) and d.share.sum() == pytest.approx(100) and d.usual.sum() == pytest.approx(100, abs=0.5)
    for r in d.itertuples():
        x = b[b.position == r.position]
        assert r.share == pytest.approx(x.runs.sum() / b.runs.sum() * 100) and r.innings == len(x)
    # one competition: the average side's own figures, and nothing against an index
    one = UC.steps(two, parts[:1], "England")
    every = two.batting[two.batting.did_bat & two.batting.match_id.isin(set(parts[0][1]))]
    for r in one.itertuples():
        x = every[every.position == r.position]
        assert r.usual_average == pytest.approx(x.runs.sum() / x.out.sum())
    assert UC.steps(two, parts, "Nobody").empty


def test_a_side_like_every_other_climbs_the_usual_steps():
    """Two sides whose innings are the same, place by place: each step is the usual one, whatever is ticked."""
    b, k = Book(), 0
    for sec, fmt, runs in (("Tests", "Test", [80, 60, 40, 20]), ("T20Is", "T20I", [20, 30, 40, 10])):
        for _ in range(3):
            k += 1
            b.match(f"g{k}", f"2026-01-0{k}", "A", "B", section=sec, fmt=fmt, winner="A")
            b.inns(f"g{k}", 1, "A", "B", side("A", runs)).inns(f"g{k}", 2, "B", "A", side("B", runs))
    c = b.career()
    parts = [(s, list(c.matches.match_id[c.matches.section == s])) for s in ("Tests", "T20Is")]
    d = UC.steps(c, parts, "A")
    assert d.share.to_numpy() == pytest.approx(d.usual.to_numpy()) and d["index"].dropna().to_numpy() == pytest.approx(100)


# --------------------------------------------------------------------------- the words
def test_the_words_of_the_insight_charts_say_the_numbers(two):
    """The sentences of every new Insights chart are written from the numbers drawn: read back for one format, three together and a league."""
    m = two.matches
    for ticked in (["Tests"], ["ODIs"], ["Tests", "ODIs", "T20Is"], ["Indian Premier League"]):
        ids = list(m.match_id[m.section.isin(ticked)])
        t = ILK.three_totals(two, ticked, ids, "here")
        rows = {r["section"]: r for r in t["boards"][1]["rows"]}
        one = rows[ticked[0]]
        assert (t["best"].startswith(f"more than {one['value']}" if one["beyond"] else one["text"])) if len(ticked) == 1 else all(f"{s}: {r['text']}" in t["best"] for s, r in rows.items())
        h = ILK.home(two, ticked, "here")
        if h:
            b = {x["name"]: x for x in h["boards"]}
            assert all(x["home"] + x["away"] + x["level"] > 0 for x in b.values()) and h["tell"].endswith(".")
            assert all((x["tone"] == "") or (("home" if x["home"] > x["away"] else "away") == x["tone"]) for x in b.values())
        w = ILK.wins(two, ids, ticked, "here")
        lead = w["cols"][0]["cells"]
        top = max(lead, key=lambda k: (lead[k], k))
        n = w["cols"][0]["games"][top]
        assert w["best"] == f"{top}, " + (f"{lead[top]:.0f} in 100" if n >= 20 else f"{round(lead[top] * n / 100)} of {n}")
        assert [lead.get(n, 0) for n in w["names"]] == sorted((lead.get(n, 0) for n in w["names"]), reverse=True)
        if len(ticked) == 1:
            c = ILK.chased(two, ids, "here", ticked == ["Tests"])
            assert c["best"].startswith(f"{sum(r['won'] for r in c['rows'])} of {sum(r['played'] for r in c['rows']):,} chase")

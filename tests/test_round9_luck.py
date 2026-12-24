"""Real or luck? (round 9, N1 and B3): the sums behind the marks, tried on made-up players whose truth is known. Innings
dealt out at random give no "real" marks; a real difference is found; each count is counted again by plain loops."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import luckgroups as LG
from ccstats import realluck as RL
from ccstats.loader import Career
from ccstats.stats import KIND


@pytest.fixture(scope="module")
def two():
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def competition(seed: int, players: int = 60, innings: int = 70, gap: float = 0.0, differ: float = 0.0, everybody: float = 0.0) -> tuple[pd.DataFrame, dict]:
    """Made-up innings, half of them "home": every player with a level of their own, `everybody`: what being at home adds to
    everybody, `differ`: how far players really differ in it, `gap`: the same extra for the first half of the players."""
    rng = np.random.default_rng(seed)
    rows, truth = [], {}
    for k in range(players):
        level, own = rng.uniform(18, 45), everybody + rng.normal(0, differ) + (gap if k < players / 2 else 0.0)
        truth[f"P{k}"] = own
        for i in range(innings):
            home = rng.random() < .5
            rows.append((f"P{k}", "home" if home else "away", max(0, int(rng.exponential(max(level + (own if home else 0), 1))))))
    d = pd.DataFrame(rows, columns=["player", "g", "runs"])
    return d.assign(y=d.runs - d.runs.groupby(d.player).transform("mean")), truth


def marks(d: pd.DataFrame, better=None) -> dict:
    t = RL.trait(d, "g")
    return {p: RL.split(t, x, "g", "home", better) for p, x in d.groupby("player")}


# --------------------------------------------------------------------------- the test itself
def test_innings_dealt_out_at_random_hardly_ever_get_a_real_mark():
    """Luck alone: of 9,000 players in 150 made-up competitions, looked at one by one one in ten would seem better or worse than
    chance (19 in 20, either way). The mark says "real" for far fewer, and not for a whole competition at once either (a split
    that seems to do something to everybody is looked at for a hundred splits, so it has to be further beyond chance: CROWD)."""
    real = one_by_one = n = whole = 0
    for seed in range(150):
        d, _ = competition(seed, innings=40)
        t = RL.trait(d, "g")
        got = [RL.split(t, x, "g", "home", None)["state"] == RL.REAL for _, x in d.groupby("player")]
        real, n, whole = real + sum(got), n + len(got), whole + (np.mean(got) > .5)
        if seed < 20:
            for _, x in d.groupby("player"):
                a, b = x[x.g == "home"].y, x[x.g == "away"].y
                one_by_one += abs((a.mean() - b.mean()) / math.sqrt(a.var() / len(a) + b.var() / len(b))) > 1.645
    assert n == 9000 and 0.06 < one_by_one / 1200 < 0.14 and real / n < 0.03 and whole <= 4, (real, one_by_one, whole)


def test_a_real_difference_is_found_and_the_right_way_round():
    """Players who really differ by about 12 runs an innings: most of the big ones are marked, hardly any the wrong way round."""
    found = big = wrong = 0
    for seed in range(8):
        d, truth = competition(100 + seed, innings=160, differ=14.0)
        for p, j in marks(d).items():
            if j["state"] == RL.REAL:
                wrong += (j["expect"] > 0) != (truth[p] > 0)
            if abs(truth[p]) > 18:
                big += 1
                found += j["state"] == RL.REAL and (j["expect"] > 0) == (truth[p] > 0)
    assert big > 60 and found / big > 0.6 and wrong <= 0.06 * found, (found, big, wrong)


def test_what_is_true_of_everybody_is_real_for_everybody_but_not_beyond_it():
    """Being at home adds 10 runs to everybody and players don't differ in it: said as such, nearly everybody's is real; judged
    beyond what it does to everybody (an opponent, a place in the order) hardly anybody's is."""
    d, _ = competition(7, players=80, innings=120, everybody=10.0)
    t = RL.trait(d, "g")
    assert t["mean"]["home"] == pytest.approx(10, abs=2.5) and math.sqrt(t["tau2"]) < 4
    plain = [RL.split(t, x, "g", "home", None) for _, x in d.groupby("player")]
    beyond = [RL.split(t, x, "g", "home", None, against_all=True) for _, x in d.groupby("player")]
    assert np.mean([j["state"] == RL.REAL for j in plain]) > 0.9 and np.mean([j["state"] == RL.REAL for j in beyond]) < 0.05


def test_the_gap_is_the_plain_difference_and_what_to_expect_is_never_further_out():
    d, _ = competition(11, differ=8.0)
    t = RL.trait(d, "g")
    for p, x in d.groupby("player"):
        j = RL.split(t, x, "g", "home", None)
        a, b = x[x.g == "home"].y, x[x.g == "away"].y
        assert j["gap"] == pytest.approx(a.mean() - b.mean()) and j["n"] == len(a)
        lo, hi = sorted((j["gap"], t["mean"]["home"]))          # somewhere between their own gap and everybody's
        assert lo - 1e-9 <= j["expect"] <= hi + 1e-9
        # said the other way round ("weakest at..."), the two chances add up to one
        up, down = RL.split(t, x, "g", "home", True), RL.split(t, x, "g", "home", False)
        assert up["sure"] + down["sure"] == pytest.approx(100)


def test_too_few_innings_say_nothing_yet():
    d, _ = competition(3)
    t = RL.trait(d, "g")
    x = d[d.player == "P1"]
    few = pd.concat([x[x.g == "home"].head(7), x[x.g == "away"]])
    assert RL.split(t, few, "g", "home")["state"] == RL.EARLY and RL.split(t, few, "g", "nowhere")["state"] == RL.EARLY
    enough = pd.concat([x[x.g == "home"].head(8), x[x.g == "away"].head(8)])
    assert RL.split(t, enough, "g", "home")["state"] != RL.EARLY
    assert RL.split(t, x[:0], "g", "home")["state"] == RL.EARLY


def test_a_difference_too_small_to_matter_says_so():
    d, _ = competition(5, players=80, innings=400, everybody=2.0)
    t = RL.trait(d, "g")
    got = Counter(RL.split(t, x, "g", "home", None, least=5.0)["state"] for _, x in d.groupby("player"))
    assert got[RL.SMALL] > 40 and got[RL.REAL] == 0, got


def test_the_innings_after_a_hundred_have_no_gap_when_the_order_is_random():
    """The trap Miller and Sanjurjo found: in innings that came in no order at all, the ones after a hundred look worse than the
    rest, because the hundred itself is always among the rest. Taken out (luckgroups.fair), nothing is left."""
    rng = np.random.default_rng(2)
    rows = []
    for k in range(6000):
        r = rng.exponential(42, 24).astype(int)
        for i, x in enumerate(r):
            rows.append((f"P{k}", "X", "after" if i and r[i - 1] >= 100 else "rest", x, x >= 100))
    d = pd.DataFrame(rows, columns=["player", "section", "hundred", "runs", "a_hundred"])
    d["y"] = d.runs - d.runs.groupby(d.player).transform("mean")

    def gap(v):
        per = v.groupby(["player", "hundred"]).y.mean().unstack().dropna()
        return float((per["after"] - per["rest"]).mean()), float((per["after"] - per["rest"]).std() / math.sqrt(len(per)))
    plain, _ = gap(d)
    fair, se = gap(LG.fair(d, "hundred"))
    assert plain < -3 and abs(fair) < 3 * se and abs(fair) < abs(plain) / 4, (plain, fair, se)


# --------------------------------------------------------------------------- who gets whom out
def test_the_chance_of_a_true_edge_is_the_gamma_sum_worked_out_another_way():
    """P(a gamma(a, rate b) number > 1) for a whole a is the chance of fewer than a events when b are expected (Poisson)."""
    for a in (1, 2, 3, 5, 9, 17, 30):
        for b in (0.2, 1.0, 2.5, 6.0, 11.0, 24.0, 40.0):
            want = sum(math.exp(-b + k * math.log(b) - math.lgamma(k + 1)) for k in range(a))
            assert RL._gamma_above_one(a, b) == pytest.approx(want, abs=1e-9), (a, b)
    # between two whole ones it lies between theirs
    assert RL._gamma_above_one(3, 4.0) < RL._gamma_above_one(3.5, 4.0) < RL._gamma_above_one(4, 4.0)


def test_every_duel_counted_again(two):
    """How often each batter and bowler were both in, how often the one got the other out, and how often that would be
    expected (the bowler's balls that day at their settled rate, the batter as easy to get out as they have been)."""
    for sec in ("ODIs", "Indian Premier League"):
        ids = set(two.matches[two.matches.section == sec].match_id)
        spells = [r for r in two.bowling.itertuples() if r.match_id in ids and r.balls > 0]
        bats = [r for r in two.batting.itertuples() if r.match_id in ids and r.did_bat]
        W, B = sum(r.wickets for r in spells), sum(r.balls for r in spells)
        own = defaultdict(lambda: [0, 0])
        for r in spells:
            own[r.player][0] += r.wickets
            own[r.player][1] += r.balls
        rate = {p: (k + 600 * W / B) / (n + 600) for p, (k, n) in own.items()}
        batted = Counter((r.match_id, r.innings_no) for r in bats)
        at = defaultdict(list)
        for r in spells:
            at[(r.match_id, r.innings_no)].append((r.player, r.balls * rate[r.player]))
        met, hit, exp = Counter(), Counter(), Counter()
        me_hit, me_exp = Counter(), Counter()
        for r in bats:
            for bw, e in at[(r.match_id, r.innings_no)]:
                k = (r.player, bw)
                got = bool(r.out) and r.bowler == bw
                met[k] += 1
                hit[k] += got
                exp[k] += e
                me_hit[r.player] += got
                me_exp[r.player] += e
        # the usual batter's share of the wickets due that day: about one in nine
        share = sum(hit.values()) / sum(e * batted[k] for k, v in at.items() for _, e in v)
        assert 0.07 < share < 0.13
        d = RL.duels(two, ids)
        assert set(d["rows"]) == set(met) and len(met) > 1000
        for (p, bw), (n, h, e) in d["rows"].items():
            assert (n, h) == (met[(p, bw)], hit[(p, bw)]) and e == pytest.approx(exp[(p, bw)] * share * (me_hit[p] + 5) / (me_exp[p] * share + 5), rel=1e-9)
        # (the fault of 23 December: a batter with few innings was expected out half as often again as they should be)
        short = {p for p in me_hit if me_exp[p] * share < 8}
        assert len(short) > 20 and sum(e for (p, _), (*_, e) in d["rows"].items() if p in short) == pytest.approx(sum(me_hit[p] for p in short), rel=0.15)
        # everything expected together is about everything that happened (nothing is made up or lost)
        assert sum(e for *_, e in d["rows"].values()) == pytest.approx(sum(h for _, h, _ in d["rows"].values()), rel=0.05)
        # asked about a few batters only: the same numbers
        some = sorted({p for p, _ in met})[:5]
        few = RL.duels(two, ids, some)
        assert few["rows"] == {k: v for k, v in d["rows"].items() if k[0] in some}


def test_a_pair_met_too_few_times_says_nothing_and_only_more_than_usual_is_real():
    d = dict(rows={("A", "X"): (7, 6, 1.0), ("A", "Y"): (30, 14, 5.0), ("A", "Z"): (30, 1, 6.0), ("A", "W"): (20, 5, 4.6)}, spread=0.25, pairs=60)
    assert RL.duel(d, "A", "X")["state"] == RL.EARLY and RL.duel(d, "A", "nobody")["state"] == RL.EARLY
    y, z, w = (RL.duel(d, "A", b) for b in "YZW")
    assert y["state"] == RL.REAL and y["likely"] > 1.5 and z["state"] == RL.LUCK and z["likely"] < 1 and w["state"] == RL.LUCK
    assert RL.duel(dict(d, spread=0.0), "A", "Y")["state"] == RL.LUCK        # pairs here don't differ at all: nobody's is real


# --------------------------------------------------------------------------- a side against an opponent
def test_every_rivalry_counted_again(two):
    from ccstats.rankings import chance_scale, team_elo
    for sec in ("ODIs", "Indian Premier League"):
        d, scale = RL.rivals(two, sec), chance_scale(two, sec)["scale"]
        m = two.matches[(two.matches.section == sec)].sort_values(["date", "match_id"])
        elo, got, met = defaultdict(lambda: 1500.0), defaultdict(lambda: [0, 0, 0.0]), defaultdict(int)
        for r in m.itertuples():                       # the ratings walked again from the start
            if r.result_type == "no result":
                continue
            a, b = elo[r.home], elo[r.away]
            if r.result_type == "win":
                p = 1 / (1 + 10 ** (-scale * (a - b) / 400))
                for t, o, q in ((r.home, r.away, p), (r.away, r.home, 1 - p)):
                    k = got[(t, o)]
                    k[0] += 1; k[1] += r.winner == t; k[2] += q
            sa = 1.0 if r.winner == r.home else 0.0 if r.winner == r.away else 0.5
            move = _elo_k(two, r, min(met[r.home], met[r.away])) * (sa - 1 / (1 + 10 ** ((b - a) / 400)))
            elo[r.home], elo[r.away] = a + move, b - move
            met[r.home] += 1; met[r.away] += 1
        assert set(got) == set(d["rows"]) and len(got) > 15
        for k, (n, w, e, _) in d["rows"].items():
            assert (n, w) == tuple(got[k][:2]) and e == pytest.approx(got[k][2], abs=1e-6), k
        assert len(team_elo(two, sec)[0]) == len({t for t, _ in got})


def _elo_k(career, r, known: int) -> float:
    """The points at stake in one match, by hand from the rule on the page (24 December): 20, or 32 in a knockout; a little over half of it for a
    scrape or a match nobody won, up to double for a win by a street; and twice as many while a side is new, down to the usual over its
    first matches (`known`: how many the newer of the two has played)."""
    from ccstats import rankings as R
    from ccstats.matchstory import BALLS
    from ccstats.stats import KIND
    kind, size = KIND.get(r.format, "one"), 0.0
    if r.winner:
        if r.innings_win:
            size = 2.0
        elif r.margin_runs == r.margin_runs:                       # (a margin in runs)
            size = r.margin_runs / R.SIZE_RUNS[kind]
        elif r.margin_wickets == r.margin_wickets:                 # in wickets: with the balls left in white-ball cricket
            quota = BALLS.get(r.format)
            if kind != "multi" and quota and not r.rain:
                last = career.innings[career.innings.match_id == r.match_id].sort_values("innings_no").iloc[-1]
                size = r.margin_wickets / 10 + 4 * max(0, quota - last.balls) / quota
            else:
                size = r.margin_wickets / 6
        size = min(2.0, max(0.0, size))
    new = max(0.0, 1 - known / R.NEW_GAMES)
    return (32.0 if r.knockout else 20.0) * (1 + R.BY_SIZE * (size - R.PLAIN)) * (1 + (R.NEW_TIMES - 1) * new)


# --------------------------------------------------------------------------- the groups the pages show
def test_the_groups_are_the_pages_groups(two):
    """What each innings is counted under: batting first, home, the opponent, the place, won or lost: from the match itself."""
    for sec in ("Tests", "ODIs", "Ranji Trophy"):
        m = {r.match_id: r for r in two.matches[two.matches.section == sec].itertuples()}
        first = {}
        for r in two.innings.sort_values("innings_no").itertuples():
            first.setdefault(r.match_id, r.team)
        d = LG.rows(two, sec)["bat"]
        own = [r for r in two.batting.itertuples() if r.match_id in m and r.did_bat]
        assert len(d) == len(own)
        for r in d.sample(400, random_state=1).itertuples():
            x = m[r.match_id]
            assert r.first == ("Batting first" if first[r.match_id] == r.team else "Chasing") and r.opposition == (x.away if x.home == r.team else x.home)
            assert r.venue == ("neutral" if x.neutral else "home" if x.home == r.team else "away") or str(r.venue).lower() == ("neutral" if x.neutral else "home" if x.home == r.team else "away")
            if x.winner:
                assert str(r.outcome).lower().startswith("won" if x.winner == r.team else "lost") or str(r.outcome) == ("W" if x.winner == r.team else "L")


@pytest.mark.parametrize("measure", ["bat", "economy", "average"])
def test_a_players_innings_add_up_to_nothing_against_their_own_usual(two, measure):
    """The value of an innings is against the player's own usual in that competition, so all of theirs add up to nothing (off
    their balls for an economy), and a gap between two groups is a gap in their own figures."""
    table = "bat" if measure == "bat" else "bowl"
    d = pd.concat([LG.rows(two, s)[table] for s in ("ODIs", "Tests")], ignore_index=True)
    v = LG.valued(d, measure)
    w = v.balls if measure == "economy" else 1.0
    tot = (v.y * w).groupby([v.player, v.section]).sum()
    have = d.groupby(["player", "section"]).wickets.sum() if measure == "average" else d.groupby(["player", "section"]).out.sum() if measure == "bat" else None
    keep = tot if have is None else tot[have.reindex(tot.index) > 0]        # (never out, or no wicket: there's no usual of their own)
    assert len(keep) > 60 and np.allclose(keep, 0, atol=1e-6)


def test_the_marks_words_say_what_was_counted(two):
    """The mark beside every kind of split, for busy players of a national side and a league: its words name the state, and a gap
    said "more" or "better" is one."""
    from server import round9 as R9
    seen = Counter()
    for sec in ("ODIs", "Indian Premier League"):
        rows = LG.rows(two, sec)
        busy = rows["bat"].player.value_counts().index[:12]
        for by in LG.BAT:
            for p in busy:
                x = rows["bat"][rows["bat"].player == p]
                for which in list(x[by].dropna().unique())[:2]:
                    k = R9.split_mark(two, (sec,), p, "bat", by, which, None)
                    assert k["state"] in ("real", "luck", "small", "early") and k["tip"].strip().endswith("."), k
                    assert ("Too early" in k["tip"]) == (k["state"] == "early") and "nan" not in k["tip"] and "None" not in k["tip"]
                    assert k["state"] != "luck" or k["tip"].startswith("Could be luck")
                    assert k["state"] != "real" or k["tip"].startswith("More than luck")
                    seen[k["state"]] += 1
        for by in LG.BOWL + LG.BOWL_MATCH:
            for p in rows["bowl"].player.value_counts().index[:8]:
                x = (rows["match"] if by in LG.BOWL_MATCH else rows["bowl"])
                x = x[x.player == p]
                for which in list(x[by].dropna().unique())[:2]:
                    k = R9.split_mark(two, (sec,), p, "bowl", by, which, None)
                    assert "runs an innings" not in k["tip"] and "nan" not in k["tip"], (by, k)
                    seen[k["state"]] += 1
    assert seen["luck"] > 100 and seen["early"] > 0
    # hardly anything is real in two seasons of players whose splits are dealt at random
    assert seen["real"] < 0.15 * sum(seen.values()), seen


def test_several_competitions_together_judge_each_innings_in_its_own(two):
    """Tests and T20Is ticked together: every innings against the player's usual in its own format (a fifty in a T20I and one in a
    Test aren't the same), so the gap isn't made by playing one format more at home than the other."""
    secs = ("Tests", "T20Is")
    p = LG.rows(two, "Tests")["bat"].player.value_counts().index[0]
    j = LG.judge(two, secs, p, "bat", "first", "Batting first", None)
    parts = []
    for s in secs:
        x = LG.rows(two, s)["bat"]
        x = x[x.player == p]
        usual = x.runs.sum() / max(x.out.sum(), 1)
        parts += [(r.first == "Batting first", r.runs - bool(r.out) * usual) for r in x.itertuples()]
    a, b = [v for k, v in parts if k], [v for k, v in parts if not k]
    if len(a) >= 8 and len(b) >= 8:
        assert j["gap"] == pytest.approx(np.mean(a) - np.mean(b)) and j["n"] == len(a)
    assert KIND["Test"] == "multi"

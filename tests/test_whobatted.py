"""Who batted together when the scorecard doesn't settle it (ccstats/whobatted.py; the owner, 22 December: "fix the can't
tell who in partnerships"). The truth is never on a card, so it is checked on innings played ball by ball here, where the
truth is known: how fast each position scores and gets out, and how that changes as an innings grows, are the game's own."""
import random
from pathlib import Path

import pytest

from ccstats import partnerships as P
from ccstats import whobatted as W
from ccstats.loader import Career

NEW = Path(__file__).parent / "fixtures_2026" / "new_playthrough.zip"

REAL = {
    "t20": dict(rate=[1.53, 1.51, 1.51, 1.43, 1.41, 1.43, 1.34, 1.18, .93, .94, .96],
                out=[.060, .065, .062, .052, .059, .067, .074, .080, .074, .110, .154], soon=[(6, 1.06), (50, .95), (999, 1.2)],
                gears=[(10, .86), (25, 1.01), (999, 1.13)], four=.1715, six=.035, extra=.018, balls=120),
    "one": dict(rate=[.91, .89, .92, .95, .99, .95, .94, .89, .83, .84, .91],
                out=[.0218, .0221, .0218, .022, .0281, .0305, .0388, .0474, .0498, .0776, .121],
                soon=[(3, 1.42), (6, 1.12), (50, .92), (100, 1.0), (999, 1.76)], gears=[(3, .75), (20, .97), (60, .92), (999, 1.14)],
                four=.12, six=.0104, extra=.018, balls=300),
    "multi": dict(rate=[.593, .585, .616, .652, .635, .642, .618, .56, .535, .514, .479],
                  out=[.0142, .0152, .0145, .014, .016, .0164, .0169, .0267, .0344, .045, .0586],
                  soon=[(6, 1.33), (25, 1.1), (999, .88)], gears=[(6, .72), (25, .92), (100, 1.0), (999, 1.03)],
                  four=.0711, six=.0025, extra=.0112, balls=10 ** 6)}


def _at(table, b):
    return next((v for top, v in table if b <= top), table[-1][1])


def play(rng, kind):
    """One innings ball by ball: the card (name, runs, balls, out), the score at each wicket, the total, the true pairs."""
    q, n = REAL[kind], 11
    sr = [v * rng.uniform(.8, 1.22) for v in q["rate"]]
    hz = [v * rng.uniform(.7, 1.35) for v in q["out"]]
    mean = sum(q["rate"][:7]) / 7
    runs, balls, out = [0] * n, [0] * n, [False] * n
    crease, nxt, strike, score, fall, pairs, b = [0, 1], 2, 0, 0, [], [], 0
    while b < q["balls"] and score < 640:
        if rng.random() < q["extra"]:
            score += 1
            continue
        i = crease[strike]
        balls[i] += 1
        b += 1
        if rng.random() < hz[i] * _at(q["soon"], balls[i]):
            out[i] = True
            pairs.append(tuple(sorted(crease)))
            fall.append(score)
            crease = [c for c in crease if c != i]
            if nxt >= n or len(fall) == 10:
                break
            crease.append(nxt)
            strike, nxt = 1, nxt + 1
            continue
        m = sr[i] * _at(q["gears"], balls[i])
        f = m / mean
        p6, p4 = q["six"] * f, q["four"] * f
        p2 = .12 * f * (mean - 6 * q["six"] - 4 * q["four"])
        p1 = min(.8, max(.03, m - 6 * p6 - 4 * p4 - 2 * p2))
        u = rng.random()
        x = 6 if u < p6 else 4 if u < p6 + p4 else 2 if u < p6 + p4 + p2 else 1 if u < p6 + p4 + p2 + p1 else 0
        runs[i] += x
        score += x
        if x % 2:
            strike = 1 - strike
        if b % 6 == 0:
            strike = 1 - strike
    if len(crease) == 2:
        pairs.append(tuple(sorted(crease)))
    return [(f"b{i}", runs[i], balls[i], out[i]) for i in range(nxt)], fall, score, pairs


@pytest.mark.parametrize("kind,right", [("t20", 0.60), ("one", 0.71), ("multi", 0.74)])
def test_the_most_likely_pair_is_right_as_often_as_it_says(kind, right):
    rng = random.Random(22)
    said, hits, unsettled, best, named = 0.0, 0, 0, 0, 0
    for _ in range(260):
        card, fall, total, pairs = play(rng, kind)
        got = W.guess(card, fall, total)
        old = P._solve([(c[0], c[1], c[3]) for c in card], fall, total)
        assert len(got) == len(old) == len(fall) + 1
        for k, true in enumerate(pairs):
            g, truth = got[k], {f"b{i}" for i in true}
            assert g is not None and set(g["sure"]) <= truth, "a batter said to be in for sure was"
            assert truth <= set(g["sure"]) | set(g["others"]), "the true pair is always among the ones who fit"
            if old[k] is not None:      # what the card settles stays settled, with the same two names
                assert len(g["sure"]) == 2 and set(g["pair"]) == set(old[k]) == truth and g["chance"] == pytest.approx(1)
            elif g["chance"] < .999999:
                unsettled += 1
                best += set(g["pair"]) == truth
                if g["chance"] >= W.ENOUGH:
                    named += 1
                    said += g["chance"]
                    hits += set(g["pair"]) == truth
    assert unsettled > 250 and best / unsettled >= right
    # the pairs it names as most likely: as often right as it says (never claiming more than it knows)
    assert named > 120 and hits / named >= said / named - 0.05 and hits / named >= 0.75


def test_how_a_stand_is_said():
    two = W.words(dict(pair=("A", "B"), chance=1.0, sure=["A", "B"], others=[]))
    assert two == dict(who="A & B", likely=False, chance=100, why="")
    most = W.words(dict(pair=("A", "B"), chance=0.874, sure=["A"], others=["B", "C"]))
    assert most["who"] == "≈ A & B" and most["likely"] and most["chance"] == 87 and "87% sure" in most["why"]
    one = W.words(dict(pair=("A", "B"), chance=0.5, sure=["A"], others=["B", "C"]))
    assert one["who"] == "A with B or C" and one["likely"] and "not who was out" in one["why"]
    assert W.words(dict(pair=("A", "B"), chance=0.4, sure=["A"], others=["B", "C", "D"]))["who"] == "A with B, C or D"
    # more than three fit: the words never sound as if it could only be those named (23 December)
    many = W.words(dict(pair=("A", "B"), chance=0.4, sure=["A"], others=["B", "C", "D", "E"]))
    assert many["who"] == "A with B, C or another" and "likeliest" in many["why"]
    assert W.words(dict(pair=("A", "B"), chance=0.4, sure=[], others=["A", "B", "C", "D"]))["who"] == "two of A, B, C and others"
    assert W.words(dict(pair=("A", "B"), chance=0.4, sure=[], others=["B", "A", "C"]))["who"] == "two of B, A and C"
    assert W.words(None)["who"] == "" and W.words(None)["why"]
    # never 100% unless it's certain
    assert W.words(dict(pair=("A", "B"), chance=0.9999, sure=["A"], others=["B", "C"]))["chance"] == 99


def test_a_card_that_cant_be_worked_out_says_so():
    assert W.guess([("A", 10, 9, True)], [10], 10) == [None, None]                       # one batter only
    assert W.guess([("A", 10, 9, True), ("B", 5, 6, False)], [15, 12], 15) == [None] * 3   # the falls go backwards
    assert W.guess([("A", 30, 9, True), ("B", 5, 6, False), ("C", 0, 1, False)], [10], 12) == [None, None]  # 30 runs in a total of 12
    # nobody out: the openers, for certain
    assert W.guess([("A", 30, 20, False), ("B", 25, 22, False)], [], 57)[0]["sure"] == ["A", "B"]
    # no balls printed: the runs alone still speak, and nothing breaks
    g = W.guess([("A", 50, 0, True), ("B", 4, 0, True), ("C", 33, 0, False), ("D", 3, 0, False)], [60, 90], 100)
    assert len(g) == 3 and all(x for x in g)


@pytest.fixture(scope="module")
def career():
    """44 IPL games and a Bangladesh v New Zealand tour the owner played."""
    return Career.build("2026", [(NEW.name, NEW.read_bytes())])


def test_every_stand_of_the_real_cards_is_named_and_agrees(career):
    st = P.stands(career, set(career.matches.match_id))
    got = W.name_stands(career, st)
    assert len(got) == len(st)
    again = W.name_stands(career, st.assign(known=False))      # the certain ones worked out as if they weren't
    for r, a, b in zip(st.itertuples(), got, again):
        if r.known:
            assert a["who"] == f"{r.batter1} & {r.batter2}" and not a["likely"]
            if b["who"]:
                assert set(b["who"].split(" & ")) == {r.batter1, r.batter2}, (r, b)
        else:
            assert a["likely"] or not a["who"]
            assert a["why"]
    said = [g["who"] for g in got]
    assert sum(bool(x) for x in said) >= 0.95 * len(said)      # (only an innings with someone retired hurt can't be said)
    assert sum(x.startswith("≈") for x in said) >= 0.1 * len(said)


def test_a_pair_is_only_certain_when_every_order_agrees():
    """As many orders as an innings can have are all looked at, however little everybody made (24 December: the first 400 of them were)."""
    card = [(f"b{i}", 0, 1, True) for i in range(10)] + [("b10", 0, 1, False)]
    assert len(W.orders([(0, c[3]) for c in card], [0] * 10, 0)) == 512 <= P.MAX_SOLUTIONS
    got = P._solve([(c[0], c[1], c[3]) for c in card], [0] * 10, 0)
    assert got == [("b0", "b1")] + [None] * 10
    said = W.guess(card, [0] * 10, 0)
    assert [len(g["sure"]) == 2 for g in said[:10]] == [True] + [False] * 9


def test_every_list_that_names_a_stand_works_on_every_competition(career):
    """Each place a stand is named (Records, a team's biggest stands, the first hundred stands, the new-record lines, a
    match's own page) hands over all the naming needs: found on 22 December, the record stands had lost the innings."""
    from ccstats import hall as H
    from ccstats import leaders as L
    from ccstats import records as R
    from server import leaderspage as LP
    from server import styleguide as SG
    from server import teampage as TP
    m = career.matches
    said = []
    for sec in sorted(set(m.section)):
        got = LP.records_page(career, dict(section=sec), [])["stands"]
        names = [r["who"] for x in got for r in x["rows"]]
        want = W.name_stands(career, L.stands_by_wicket(career, set(m[m.section == sec].match_id)))
        assert names == [w["who"] or "(the card doesn't say who)" for w in want]
        said += names
        for team in sorted(set(m[m.section == sec].home))[:3]:
            big = P.big_stands(career, m[(m.section == sec) & ((m.home == team) | (m.away == team))].match_id, team)
            table = TP.page(career, sec, "", team, "all", "Overview")["body"]["big_stands"]
            assert [r[4] for r in table["rows"]] == [w["who"] or "– (the scorecard can't tell who)" for w in W.name_stands(career, big)]
            H._firsts(career, team)
    R.new_record_lines(career, sorted(set(m.source)), min_matches=1)
    card = SG.scorecard(career, m.match_id.iloc[0])
    assert all({"who", "likely", "chance", "why"} <= set(s) for s in card["stands"])
    assert any(x.startswith("≈") for x in said)

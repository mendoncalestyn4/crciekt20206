"""Round 8 (the owner's picks of 18 December): each piece's own tests, and a check for its whole kind."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from ccstats import rankings as R
from ccstats import winprob as WP
from fakecareer import Book

ROOT = Path(__file__).parent.parent


# --------------------------------------------------------------------------- fix 1 · honest chances
def _league(book: Book, section: str, level: str, n: int, predictive: bool, seed: int, start: str = "2026-01-01"):
    """`n` games between 8 sides: results that follow the sides' strength (predictive) or a coin toss."""
    rng = np.random.default_rng(seed)
    teams = [f"{section[:4]}{i}" for i in range(8)]
    day = pd.Timestamp(start)
    for k in range(n):
        a, b = (str(x) for x in rng.choice(teams, 2, replace=False))
        pa = R.win_chance(teams.index(a) * 60, teams.index(b) * 60) if predictive else 0.5
        book.match(f"{section}-{k}", str((day + pd.Timedelta(days=k)).date()), a, b, section=section, fmt="T20",
                   level=level, winner=a if rng.random() < pa else b)
    return book


def _career(book: Book):
    c = book.career()
    c.matches["result"] = ""
    c.count_fielding = False
    return c


def test_chances_are_weighed_by_how_well_the_ratings_have_predicted_results_there():
    """18 December, the owner's saves: where the ratings predict results (internationals) their chances stand; where
    results are close to a coin toss (franchise leagues: the side rated higher won 40-50%) the chances are pulled
    toward 50-50, and the line beside them says so."""
    b = Book()
    _league(b, "Real", "International", 500, True, 1)
    _league(b, "Toss", "Franchise", 500, False, 2)
    c = _career(b)
    real, toss = R.chance_scale(c, "Real"), R.chance_scale(c, "Toss")
    assert real["basis"] == "own" and real["scale"] >= 0.6, real
    assert toss["basis"] == "own" and toss["scale"] <= 0.45, toss
    assert "pulled toward 50–50" in R.chance_line(c, "Toss")
    assert "pulled toward" not in R.chance_line(c, "Real")
    # the predicted result's first step uses it: the two sides furthest apart in the coin-toss league stay near 50-50
    table, _ = R.team_elo(c, "Toss")
    top, bottom = table.team.iloc[0], table.team.iloc[-1]
    raw = R.win_chance(table.elo.iloc[0], table.elo.iloc[-1])
    no_games = pd.DataFrame(columns=["match_id", "team", "opponent", "outcome", "venue", "format"])
    first = WP._chance(c, [], no_games, table.elo.iloc[0], table.elo.iloc[-1], top, bottom, "neutral",
                       toss["scale"])["steps"][0]
    assert abs(first[2] - 50) < abs(raw * 100 - 50) and "weighed" in first[1], (first, raw)


def test_few_games_borrow_their_kind_and_otherwise_stand_as_they_are():
    """A competition with under 100 games with a winner uses every competition of its kind together; with too few
    of those as well, the ratings' chances are used as they are, and the line says why."""
    b = Book()
    _league(b, "LgA", "Franchise", 60, False, 3)
    _league(b, "LgB", "Franchise", 60, False, 4, start="2027-01-01")
    _league(b, "Tiny", "Domestic", 30, True, 5)
    c = _career(b)
    a = R.chance_scale(c, "LgA")
    assert a["basis"] == "Franchise" and a["games"] == 120, a
    tiny = R.chance_scale(c, "Tiny")
    assert tiny["basis"] == "few" and tiny["scale"] == 1.0, tiny
    assert "Too few games" in R.chance_line(c, "Tiny")
    # as it stood before a date: only the games before it count (a chance worked out then can't know later results)
    early = R.chance_scale(c, "LgA", before="2026-01-20")
    assert early["basis"] == "few", early


def test_every_chance_from_the_ratings_goes_through_the_weighing():
    """The whole kind: no page or sum turns a rating gap into a chance on its own (it would skip the weighing for
    the competition). The ratings' own update, the weighing itself and its fit are the only places allowed."""
    allowed = {("ccstats/rankings.py", 3)}
    found = []
    for f in list((ROOT / "ccstats").glob("*.py")) + list((ROOT / "server").glob("*.py")):
        n = len(re.findall(r"10 \*\* \(", f.read_text(encoding="utf-8")))
        if n:
            found.append((str(f.relative_to(ROOT)).replace("\\", "/"), n))
    assert set(found) == allowed, found
    assert R.win_chance(1500, 1500, 0.7) == 0.5 and R.win_chance(1800, 1500, 0.0) == 0.5

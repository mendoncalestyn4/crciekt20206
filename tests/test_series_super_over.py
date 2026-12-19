"""A super-over win counts in a series score (found by the deep check, 19 December: a series South Africa led 1–0 after
winning a tied T20I in the super over was told as "level at 0–0"). Cricket counts it so (India's 5–0 over New Zealand
in 2020 had two super-over wins); the match itself stays a tie in the records. The whole kind: every place a series
score is told says the same, counted here on its own from the matches table."""

from pathlib import Path

import pytest

from ccstats import matchplan as MP
from ccstats import matchstory as MS
from ccstats import tables as TB
from ccstats import teamplay as TP
from ccstats import winprob as WP
from ccstats.loader import Career
from ccstats.stats import series_winner
from server import styleguide as SG

HERE = Path(__file__).parent


@pytest.fixture(scope="module")
def career():
    files = [f for d in ("fixtures_super",) for f in sorted((HERE / d).glob("*.txt"))]
    return Career.build("super", [(f.name, f.read_bytes()) for f in files])


def own_count(m, sid):
    """The series score counted here: the winner, or a tie's super-over winner."""
    g = m[m.series_id == sid]
    out: dict = {}
    for r in g.itertuples():
        w = r.winner or (r.tiebreak_winner if r.result_type == "tie" else "")
        if w:
            out[w] = out.get(w, 0) + 1
    return out


def test_the_rule():
    assert series_winner("India", "win", "") == "India"
    assert series_winner("", "tie", "South Africa") == "South Africa"     # won the super over
    assert series_winner("", "tie", "") == ""                             # a tie with no super over
    assert series_winner("", "draw", "Knights") == ""                     # a drawn final on run rate: no series win
    assert series_winner(None, "no result", None) == ""


def test_every_series_score_counts_a_super_over_win(career):
    m = career.matches
    so = m[(m.result_type == "tie") & (m.tiebreak_winner != "") & (m.series_id != "")]
    assert len(so) >= 1, "the test cards have a super-over game in a series"
    for r in so.itertuples():
        want = own_count(m, r.series_id)
        winner, loser = r.tiebreak_winner, (r.away if r.tiebreak_winner == r.home else r.home)
        assert want.get(winner, 0) >= 1
        # the match report's last sentence
        rep = WP.match_report(career, r.match_id)
        assert f"{winner} " in rep.split(". ")[-1] and "level" not in rep.split(". ")[-1], rep
        # the series list
        st = TB.series_table(career, m.match_id)
        row = st[st.series_id == r.series_id].iloc[0]
        assert row.score.startswith(f"{winner} {want[winner]}–{want.get(loser, 0)}"), row.score
        # the match plan's series state, from either side
        s = MP.series_state(career, list(m.match_id), loser, winner)
        assert (s["mine"], s["theirs"]) == (want.get(loser, 0), want[winner]) and winner in s["state"], s
        # the series story and its ladder
        ids = list(m[m.series_id == r.series_id].match_id)
        story = MS.series_story(career, ids, winner)
        assert "level" not in story["headline"].lower(), story["headline"]
        lad = SG.series_of(career, r.series_id, winner)
        assert lad["progress"][-1] == dict(won=want[winner], lost=want.get(loser, 0))
        # the team page's series games: the score going in and how it ended
        sg = TP.series_games(career, ids)
        mine = sg[(sg.team == winner) & (sg.series_id == r.series_id)]
        assert mine.series_won.any() or not mine.complete.all()

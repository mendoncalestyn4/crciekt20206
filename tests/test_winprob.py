"""The win chance (ccstats/winmodel.py) and the line's sentences (the biggest swing, the winner's lowest point), which read the line as the chart draws it."""

from pathlib import Path

import numpy as np
import pytest

from ccstats import winmodel as WM
from ccstats import winprob as W


def test_the_biggest_swing_and_lowest_point_never_land_on_a_blank():
    """Found on the owner's save (Tamil Union v Chilaw Marians, March 2036): a spot no earlier game reached has no
    figure; the chart keeps the point before it, and so must the sentences ("from 31% to nan%" before the fix)."""
    import numpy as np
    import pandas as pd
    from ccstats import winprob as W
    line = pd.DataFrame(dict(label=["start", "a", "b", "c", "d"], W=[42.0, 30.0, np.nan, 36.0, np.nan],
                             L=[50.0, 60.0, np.nan, 52.0, np.nan]))
    sw = W.biggest_swing(line)
    line.attrs["outcome"] = "L"
    assert sw == dict(at="a", since="start", where="between start and a", before=42.0, after=30.0, change=-12.0)
    assert all(np.isfinite([sw["before"], sw["after"], sw["change"]]))
    assert W.lowest_for_winner(line) == (50.0, "start")
    blank_first = pd.DataFrame(dict(label=["s", "x"], W=[np.nan, 40.0], L=[np.nan, 50.0]))
    assert W.biggest_swing(blank_first) == dict(at="x", since="s", where="between s and x", before=40.0, after=40.0,
                                                change=0.0)


def test_a_blank_keeps_the_point_before_it_not_the_one_after():
    """Found by the deep test's planted mistakes in the site's own working-out (the check above couldn't tell which way
    a blank is filled): the chart keeps the point before a spot no earlier game reached, so the swing comes where the
    next real figure arrives, not at the blank."""
    import numpy as np
    import pandas as pd
    from ccstats import winprob as W
    line = pd.DataFrame(dict(label=["start", "blank", "after"], W=[50.0, np.nan, 20.0], L=[40.0, np.nan, 70.0]))
    assert W.biggest_swing(line) == dict(at="after", since="start", where="between start and after", before=50.0,
                                         after=20.0, change=-30.0)
    line.attrs["outcome"] = "W"
    assert W.lowest_for_winner(line) == (20.0, "after")


def test_a_swing_is_said_over_the_stretch_it_happened_in():
    """The chance is worked out after every wicket, so a swing measured at a wicket happened in the stand before it
    (found by the deep check, 19 December: "came at India 164/7: South Africa's chance went from 95% to 66%", as if a
    wicket had cost the side bowling). It says the stretch: "between India 97/6 and 164/7"; from the start of an innings
    it names the side's innings."""
    import pandas as pd
    from ccstats import winprob as W
    line = pd.DataFrame(dict(label=["Start of innings 2 (India)", "India 22/4", "India 97/6", "India 164/7"],
                             W=[50.0, 55.0, 95.0, 50.0], L=[50.0, 45.0, 5.0, 50.0]))
    sw = W.biggest_swing(line)
    assert sw["where"] == "between India 97/6 and 164/7" and (sw["before"], sw["after"]) == (95.0, 50.0)
    line2 = line.assign(W=[50.0, 85.0, 90.0, 88.0])
    assert W.biggest_swing(line2)["where"] == "between the start of India's innings and India 22/4"


def test_the_last_stretch_is_a_stretch_like_any_other():
    """Found on 25 December in a made-up career: a side 81% to win at 189/6 lost to the stand that followed (81 points, the biggest fall on the chart), and the page said the biggest swing was
    one of 39 points in the first innings. In every match: no two points of the line as drawn are further apart than the swing it tells of."""
    import pandas as pd
    line = pd.DataFrame(dict(label=["Start of innings 2 (India)", "India 22/4", "India 150/6"], W=[50.0, 88.0, 81.0], L=[50.0, 12.0, 19.0], D=[0.0] * 3, T=[0.0] * 3, note=[""] * 3))
    for out, end in (("L", 0.0), ("T", 50.0)):
        line.attrs["outcome"] = out
        sw = W.biggest_swing(line)
        assert (sw["at"], sw["after"]) == ((W.THE_END, end) if out == "L" else ("India 22/4", 88.0))
    line.attrs["outcome"] = "L"
    assert W.biggest_swing(line)["where"] == "between India 150/6 and the end"
    line.attrs["outcome"] = ""                       # (no result: the line ends at the last wicket)
    assert W.biggest_swing(line)["at"] == "India 22/4"


def test_no_match_page_says_a_swing_came_at_a_wicket():
    """The whole kind, on the match pages of the test career: wherever a page tells of the biggest swing or the
    turning point, it says the stretch it happened in ("between ... and ..."), never "came at" one point."""
    import re
    from pathlib import Path
    from ccstats.loader import Career
    from server import matchpage
    fx = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))
    c = Career.build("swings", [(f.name, f.read_bytes()) for f in fx])
    said = []
    for mid in c.matches.match_id:
        d = matchpage.page(c, mid, [], {})
        win = d.get("win") or {}
        said += [d.get("report") or "", d["match"].get("report") or "" if d.get("match") else "", win.get("shows") or "",
                 win.get("best") or ""]
    told = [s for s in said if re.search(r"swing|turning point", s, re.I)]
    assert told, "no page told of a swing"
    assert not [s for s in told if re.search(r"came at|^at ", s)], [s for s in told if re.search(r"came at|^at ", s)][:3]


@pytest.fixture(scope="module")
def career():
    from ccstats.loader import Career
    fx = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))
    return Career.build("chances", [(f.name, f.read_bytes()) for f in fx])


def test_the_same_spot_gives_the_same_chance_whichever_side_batted_first(career):
    """Found by the deep check, 19 December: the chance was grouped by which side batted first, so a follow-on's chase had only other follow-ons to go by.
    Every state is seen from the side batting; the line turns it round for the side batting first."""
    fo = career.matches.set_index("source").loc["9_sep_2026-eng_v_pak_3rd_tst.txt"].match_id       # England batted first and last: a follow-on
    line, own = W.match_line(career, fo), WM.of_match(career, fo)
    last = own.innings_no.to_numpy() == 4
    assert last.sum() >= 4 and own["first"].to_numpy()[last].all()
    assert line.W.to_numpy()[last] == pytest.approx(own.win.to_numpy()[last]) and line.L.to_numpy()[last] == pytest.approx(own.lose.to_numpy()[last])
    other = own.innings_no.to_numpy() == 2
    assert line.W.to_numpy()[other] == pytest.approx(own.lose.to_numpy()[other])


def test_every_chance_is_a_chance_and_the_result_is_the_end(career):
    """The whole kind, every match of the test career: win, draw and defeat add up to 100 at every point, nobody has no chance while it's on, a one-day game can't be
    drawn, and a side all out in the last innings has lost (or won) for certain."""
    d = WM.model(career)["points"]
    assert np.isfinite(d[["win", "draw", "lose"]]).all().all() and np.allclose(d.win + d.draw + d.lose, 100)
    on = d[d.wickets < 10]
    assert on[["win", "lose"]].min().min() >= 100 * WM.LEAST - 1e-9 and (d[d.kind != "multi"].draw == 0).all()
    ends = d[(d.wickets >= 10) & (d.match_id != d.match_id.shift(-1))]
    want = ends.result.map({"W": 100.0, "L": 0.0, "D": 0.0, "T": 50.0})
    assert len(ends) and np.allclose(ends.win, want)


def test_needing_less_with_more_in_hand_is_never_a_smaller_chance(career):
    """307 for 9 chasing 309 was given 38%, counted together with needing 20 (the owner's save). Now needing fewer runs, or having more wickets, is never worse: every
    target, score and wicket of a white-ball chase."""
    for sec, kind, targets in (("ODIs", "one", (180, 250, 309)), ("T20Is", "t20", (120, 165, 210))):
        for target in targets:
            grid = np.array([[WM.chase(career, sec, kind, target, score, down) for score in range(0, target, 6)] for down in range(10)])
            assert (np.diff(grid, axis=1) >= -1e-9).all(), (sec, target)
            assert (np.diff(grid, axis=0) <= 1e-9).all(), (sec, target)
            assert WM.chase(career, sec, kind, target, target, 5) == 100 and WM.chase(career, sec, kind, target, 10, 10) == 0
    # two runs to get with the last pair in is an even fight or better; twenty with them is a long shot
    assert WM.chase(career, "ODIs", "one", 309, 307, 9) >= 50 and WM.chase(career, "ODIs", "one", 309, 289, 9) <= 25


def test_a_first_match_leans_on_what_is_usual():
    """24 December: learnt from a handful of matches alone, the chance was worse than a coin toss (a career of ten Tests gave a side 474 behind 75%). A new career
    starts from the shapes of thousands of matches, and one match hardly moves them."""
    from ccstats.loader import Career
    fx = {f.name: f for f in (Path(__file__).parent / "fixtures").glob("*.txt")}
    for name in ("10_jul_2026-wrc_v_glc_blast_-_s.txt", "17_apr_2026-ban_v_nz_1st_odi.txt", "9_sep_2026-eng_v_pak_3rd_tst.txt"):
        c = Career.build("one", [(name, fx[name].read_bytes())])
        md = WM.model(c)
        for key, shape in md["shapes"].items():
            assert np.abs(shape - WM.SHAPE[key]).max() < 0.1, (name, key)
        assert np.isfinite(md["points"][["win", "draw", "lose"]]).all().all()


def test_the_chance_says_what_happens():
    """The one thing a chance must do: of the states said about so much, about so many were won. Every state of the 106 real scorecards here together, each match's own
    result left out of its own chance. (On the owner's 5,365 matches: within two or three points in every band, whatever the wickets down.)"""
    import pandas as pd
    from ccstats.loader import Career
    here = Path(__file__).parent
    new = here / "fixtures_2026" / "new_playthrough.zip"
    c = Career.build("all", [(new.name, new.read_bytes())] + [(f.name, f.read_bytes()) for f in sorted((here / "fixtures").glob("*.txt"))])
    d = WM.model(c)["points"]
    d = d[(d.wickets < 10) & d.result.isin(["W", "L", "D"]) & ~d.rain]
    assert d.match_id.nunique() >= 100
    g = d.groupby(pd.cut(d.win, [0, 15, 35, 65, 85, 100]), observed=True).agg(n=("win", "size"), said=("win", "mean"), won=("result", lambda x: (x == "W").mean() * 100))
    assert (g.n >= 150).all() and ((g.said - g.won).abs() <= 9).all(), g.round(1).to_string()
    assert g.won.is_monotonic_increasing, g.round(1).to_string()


def test_a_lines_points_are_said_in_words():
    """Found by the deep check, 19 December: "the winner's lowest point was 52% at Start of innings 1 (Sri Lanka)".
    In a sentence the start of an innings reads "the start of Sri Lanka's innings"; a score stays as it is."""
    from ccstats import winprob as W
    assert W.point_words("Start of innings 1 (Sri Lanka)") == "the start of Sri Lanka's innings"
    assert W.point_words("Start of innings 3 (Chandigarh)") == "the start of Chandigarh's innings"
    assert W.point_words("New Zealand 95/4") == "New Zealand 95/4"


def test_no_match_page_says_start_of_innings_in_the_middle_of_a_sentence():
    """The whole kind, on every match page of the test career: no sentence carries a point's raw label ("Start of
    innings 2 (India)") after its first word."""
    import re
    from pathlib import Path
    from ccstats.loader import Career
    from server import matchpage
    fx = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))
    c = Career.build("labels", [(f.name, f.read_bytes()) for f in fx])
    bad = []
    for mid in c.matches.match_id:
        d = matchpage.page(c, mid, [], {})
        win = d.get("win") or {}
        for text in (d.get("report") or "", win.get("shows") or "", win.get("best") or "",
                     (d.get("excitement") or {}).get("why") or ""):
            if re.search(r"\S\s+Start of innings", text):
                bad.append(text[:160])
    assert not bad, bad[:3]

"""The win-chance line's sentences (the biggest swing, the winner's lowest point) read the line as the chart draws it."""


def test_the_biggest_swing_and_lowest_point_never_land_on_a_blank():
    """Found on the owner's save (Tamil Union v Chilaw Marians, March 2036): a spot no earlier game reached has no
    figure; the chart keeps the point before it, and so must the sentences ("from 31% to nan%" before the fix)."""
    import numpy as np
    import pandas as pd
    from ccstats import winprob as W
    line = pd.DataFrame(dict(label=["start", "a", "b", "c", "d"], W=[42.0, 30.0, np.nan, 36.0, np.nan],
                             L=[50.0, 60.0, np.nan, 52.0, np.nan]))
    line.attrs["outcome"] = "L"
    sw = W.biggest_swing(line)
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
    line.attrs["outcome"] = "W"
    assert W.biggest_swing(line) == dict(at="after", since="start", where="between start and after", before=50.0,
                                         after=20.0, change=-30.0)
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
    line.attrs["outcome"] = "W"
    sw = W.biggest_swing(line)
    assert sw["where"] == "between India 97/6 and 164/7" and (sw["before"], sw["after"]) == (95.0, 50.0)
    line2 = line.assign(W=[50.0, 85.0, 90.0, 88.0])
    assert W.biggest_swing(line2)["where"] == "between the start of India's innings and India 22/4"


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


def test_a_follow_on_chase_counts_every_chase_seen_from_the_side_batting():
    """Found by the deep check, 19 December: the chance was grouped by which side batted first, so the last two innings
    of a follow-on (the side batting first bats last) had only other follow-ons to go by, 8 to 14 games, and the line
    jumped 30 points on one wicket. Every 3rd and 4th innings now counts together, seen from the side batting: the
    same spot gives the same chance whichever side batted first (turned round for the side batting first)."""
    from pathlib import Path
    from ccstats.loader import Career
    from ccstats import winprob as W
    fx = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))
    c = Career.build("chases", [(f.name, f.read_bytes()) for f in fx])
    ids = c.matches[c.matches.section == "Tests"].match_id
    st = W.states(c, ids)
    seen = 0
    for inn in (3, 4):
        for wk in (0, 2, 5):
            for lead in (-250, -120, -40, 0, 60, 200):
                a = W.chance(st, inn, True, wk, lead, "multi")
                b = W.chance(st, inn, False, wk, -lead, "multi")
                if not a["n"]:
                    continue
                seen += 1
                assert a["n"] == b["n"]
                assert (round(a["W"], 6), round(a["D"], 6), round(a["L"], 6)) == \
                       (round(b["L"], 6), round(b["D"], 6), round(b["W"], 6)), (inn, wk, lead, a, b)
    assert seen >= 10
    # the follow-on Test: England, who batted first, chase in the 4th innings from every Test chase, not just follow-ons
    fo = c.matches.set_index("source").loc["9_sep_2026-eng_v_pak_3rd_tst.txt"].match_id
    line = W.match_line(c, fo, st, "multi")
    last = line[line.innings_no == 4]
    # (it's the test career's only follow-on: before, it had no other game to go by at all, "no earlier game reached
    # this spot" at every point of the chase; now the other Tests' chases)
    assert len(last) >= 4 and (last.n >= 2).all(), last[["label", "n"]]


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

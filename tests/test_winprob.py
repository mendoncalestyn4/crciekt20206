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
    assert sw == dict(at="a", before=42.0, after=30.0, change=-12.0)
    assert all(np.isfinite([sw["before"], sw["after"], sw["change"]]))
    assert W.lowest_for_winner(line) == (50.0, "start")
    blank_first = pd.DataFrame(dict(label=["s", "x"], W=[np.nan, 40.0], L=[np.nan, 50.0]))
    assert W.biggest_swing(blank_first) == dict(at="x", before=40.0, after=40.0, change=0.0)


def test_a_blank_keeps_the_point_before_it_not_the_one_after():
    """Found by the deep test's planted mistakes in the site's own working-out (the check above couldn't tell which way
    a blank is filled): the chart keeps the point before a spot no earlier game reached, so the swing comes where the
    next real figure arrives, not at the blank."""
    import numpy as np
    import pandas as pd
    from ccstats import winprob as W
    line = pd.DataFrame(dict(label=["start", "blank", "after"], W=[50.0, np.nan, 20.0], L=[40.0, np.nan, 70.0]))
    line.attrs["outcome"] = "W"
    assert W.biggest_swing(line) == dict(at="after", before=50.0, after=20.0, change=-30.0)
    assert W.lowest_for_winner(line) == (20.0, "after")

"""The team colours live in the engine (ccstats/colours.py), shared by the current site and the new one."""

from ccstats import colours as C


def test_every_nation_has_a_full_readable_palette():
    """Every national side's palette has what the pages draw with, and its words read on its tiles and sidebar."""
    need = {"page", "sidebar", "side_ink", "ink", "ink2", "muted", "accent", "accent2", "panel", "panel_edge", "light",
            "accent_side", "side_field", "side_edge"}
    assert len(C.TEAM_COLOURS) == 31
    for nation in C.TEAM_COLOURS:
        pal = C.team_palette(nation)
        assert need <= set(pal), nation
        assert C.contrast(pal["ink"], pal["panel"]) >= 4.5, nation
        assert C.contrast(pal["ink2"], pal["panel"]) >= 4.5, nation
        assert C.contrast(pal["side_ink"], pal["sidebar"]) >= 4.5, nation
        assert C.contrast(pal["accent_side"], pal["sidebar"]) >= 4.5, nation
    assert C.team_palette("Kent") is None   # a county has no national colours


def test_the_colours_come_from_your_first_national_side():
    assert C.nation_of(["Kent", "India", "England"]) == "India"
    assert C.nation_of(["Kent", "Mumbai Indians"]) is None
    assert C.nation_of([]) is None


def test_a_colour_blind_eye_tells_every_two_colours_of_a_chart_apart():
    """25 December (deep check 46): to an eye without red or green cones the charts' violet was their blue, and on a light page the teal was the green. Every two colours that stand side by side
    in a chart, in all 32 looks, as the three kinds of colour blindness see them."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools" / "deepcheck"))
    import colourblind as CB
    assert len(CB.looks()) == 32
    assert CB.nearest(8) == []
    # (and the measure itself: a red and a green of the same lightness, two shades of one blue)
    assert CB.apart(CB.lab(CB.linear("#d62728")), CB.lab(CB.linear("#2ca02c"))) > 60
    assert min(CB.apart(CB.lab(CB.seen("#c58bff", e)), CB.lab(CB.seen("#7aa2ff", e))) for e in CB.EYES) < 3
    assert abs(CB.apart((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485)) - 2.0425) < 1e-3 and abs(CB.apart((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387)) - 1.2644) < 1e-3

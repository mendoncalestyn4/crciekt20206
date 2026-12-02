"""The charts must show exactly what the tables say, and the shaded 'better'
side of every dot chart must agree with the ranking."""

from pathlib import Path

import numpy as np
import pytest

from ccstats.loader import Career
from ccstats.stats import Scope, player_tables, rank, stat_definitions

ROOT = Path(__file__).parent.parent
FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))


@pytest.fixture(scope="module")
def career():
    return Career.build("charts", [(p.name, p.read_bytes()) for p in FIXTURES])


def tables_for(career, section):
    bat, bowl, fld, base = player_tables(career, Scope(sections=[section]))
    return {"bat": bat, "bowl": bowl, "field": fld}, stat_definitions(base), base


SECTIONS = ["T20 Blast", "Indian Premier League", "Tests", "ODIs", "T20Is",
            "The Hundred", "County Championship · Division 1"]


# stat -> the reference value the shaded side is measured against
REFERENCE = {
    ("bat", "average"): lambda b: b.average, ("bat", "strike_rate"): lambda b: b.strike_rate,
    ("bat", "boundary_pct"): lambda b: b.boundary_share * 100, ("bat", "runs_above_average"): lambda b: 0.0,
    ("bat", "bdry_balls_pct"): lambda b: b.boundary_ball_rate * 100, ("bat", "balls_per_out"): lambda b: b.balls_per_out,
    ("bowl", "economy"): lambda b: b.economy, ("bowl", "strike_rate"): lambda b: b.bowl_strike_rate,
    ("bowl", "average"): lambda b: b.bowl_average, ("bowl", "dot_pct"): lambda b: (b.dot_rate or 0) * 100,
    ("bowl", "runs_saved"): lambda b: 0.0,
}


@pytest.mark.parametrize("section", SECTIONS)
def test_shaded_side_agrees_with_the_ranking(career, section):
    """A player in the shaded area of the dot chart must be better than average on that stat."""
    tables, defs, base = tables_for(career, section)
    checked = 0
    for disc, stats in defs.items():
        for stat in stats:
            ref = REFERENCE.get((disc, stat.id))
            if ref is None:
                continue
            d = stat.dot
            for _, p in tables[disc][tables[disc][stat.column].notna()].iterrows():
                x, y, v = float(p[d.x]), float(p[d.y]), float(p[stat.column])
                line_y = d.value if d.line == "flat" else d.value * x
                if abs(y - line_y) < 1e-9 or (d.line == "slope" and x == 0):
                    continue  # exactly on the line
                shaded = (y < line_y) if d.better_below else (y > line_y)
                better = v > ref(base) if stat.better == "high" else v < ref(base)
                assert shaded == better, (section, stat.id, p.player)
                checked += 1
    assert checked > 0



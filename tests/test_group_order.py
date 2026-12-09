"""A competition's groups come in the same order at every start of the site (found by the stage 6 speed work's
checks on the owner's save, 9 December: groups that started on the same day came in a different order each start,
since a set of names has its own order in each run of Python)."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROGRAM = r"""
import sys; sys.path.insert(0, %r)
import pandas as pd
from ccstats.tables import _groups
day = pd.Timestamp("2030-04-01")
rows = []
for g, teams in (("North Group", "ABCD"), ("South Group", "EFGH"), ("Mid & West", "IJKL")):
    for i, h in enumerate(teams):
        for a in teams[i + 1:]:
            rows.append(dict(stage=g, home=f"{h} CC", away=f"{a} CC", date=day))
print([g for g, _, _ in _groups(pd.DataFrame(rows))])
""" % str(ROOT)


def test_groups_starting_the_same_day_come_in_the_same_order_every_start():
    seen = set()
    for seed in ("1", "2", "3", "4", "5", "6"):
        out = subprocess.run([sys.executable, "-c", PROGRAM], capture_output=True, text=True, check=True,
                             env={"PYTHONHASHSEED": seed, "PATH": ""})
        seen.add(out.stdout.strip())
    assert seen == {"['Mid & West', 'North Group', 'South Group']"}

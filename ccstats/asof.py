"""The career as it was before a day: every match played before it and nothing later, in every competition. What the site
would have said then (a suggested eleven before a match already played) is worked out on this, so it can't know what came
after. It has the same tables as the career, so every sum works on it as it is."""

from __future__ import annotations

from types import SimpleNamespace

import pandas as pd

TABLES = ("innings", "batting", "bowling", "fielding", "fow")


def before(career, day, section: str = ""):
    """The career with only the matches played before `day` (and only one competition's, when that's all that's asked about: a tenth of the work): the last two asked for are held (24 December: each is a copy of every table, and looking back at 55 plans
    held 55 of them, close to two gigabytes)."""
    from .keep import match_prints, on_career
    day = pd.Timestamp(day).normalize()

    def make():
        m = career.matches
        m = m[(m.date < day) & ((m.section == section) if section else True)].reset_index(drop=True)
        ids = set(m.match_id)
        out = SimpleNamespace(name=getattr(career, "name", ""), matches=m, count_fielding=getattr(career, "count_fielding", False),
                              times=getattr(career, "times", None) or {})
        for t in TABLES:
            d = getattr(career, t, None)
            if d is not None:
                setattr(out, t, d[d.match_id.isin(ids)].reset_index(drop=True) if "match_id" in d.columns else d)
        # (every one of its matches is exactly the career's: their fingerprints are taken along, not worked out again for each day looked back to)
        prints = match_prints(career)
        on_career(out, ("match_prints",), lambda: {i: prints[i] for i in m.match_id})
        return out
    return on_career(career, ("as_of", str(day.date()), section), make)

"""Dry spells (round 8, idea 22; the owner's pick of 18 December): how long since a batter's last fifty (and, in Tests
and one-day cricket, last hundred), and since a bowler's last wicket and last haul (4 wickets in white-ball cricket,
5 in multi-day), each against the longest they have ever gone here. Tested on the owner's save: A O'Neill had gone 50
T20I innings without a fifty, the longest of his career, right then.

Counted in the order the games were played (records.by_played), innings by innings (a Test's two innings are two),
spell by spell (a spell is one innings bowled in)."""

from __future__ import annotations

import pandas as pd

from .bygroup import of_matches, of_player
from .stats import KIND, counted
from .stats import on_day

DRY_MIN = 5          # innings (or spells) before a player's dry spells are shown
ALERT_MIN = 10       # a dry spell is told in the Inbox once it's their longest ever and at least this long
HAUL = {"t20": 4, "one": 4, "multi": 5}


def _run(flags: list[bool]) -> tuple[int, int, int]:
    """(now, longest, index of the last True): the innings (or spells) since the last True, and the longest run
    without one ever, the one going on now included."""
    now = longest = run = 0
    last = -1
    for i, f in enumerate(flags):
        if f:
            run, last = 0, i
        else:
            run += 1
            longest = max(longest, run)
    now = run
    return now, longest, last


def _ordered(career, rows: pd.DataFrame) -> pd.DataFrame:
    """The rows in the order the games were played, a match's innings in order."""
    from .records import by_played
    return by_played(career, rows.sort_values("innings_no", kind="stable"))


def _row(label: str, flags: list[bool], rows: pd.DataFrame, career, unit: str) -> dict:
    """One dry spell: `label` is "<Unit> since <a landmark>"."""
    now, longest, last = _run(flags)
    when = ""
    if last >= 0:
        mid = rows.match_id.iloc[last]
        when = f"{on_day(of_matches(career, 'date')[mid])} v {rows.opposition.iloc[last]}"
    return dict(what=label, noun=label.split(" since ", 1)[1], now=now, longest=longest, unit=unit, last=when,
                last_id=str(rows.match_id.iloc[last]) if last >= 0 else "",
                record=bool(last >= 0 and now >= DRY_MIN and now == longest), never=last < 0)


def batting(career, ids, player: str) -> list[dict]:
    """[{what, now, longest, unit, last, last_id, record, never}] for a batter here: since a fifty, and in Tests and
    one-day cricket since a hundred. Empty under DRY_MIN innings."""
    b = of_player(career, "batting", player, ids, only="did_bat")
    if len(b) < DRY_MIN or b.position.median() > 7:   # (a tail-ender's wait for a fifty isn't a dry spell)
        return []
    b = _ordered(career, b)
    fmt = of_matches(career, "format")
    kinds = {KIND.get(fmt[i]) for i in b.match_id.tolist() if i in fmt}
    out = [_row("Innings since a fifty", list(b.runs >= 50), b, career, "innings")]
    if kinds & {"multi", "one"}:
        out.append(_row("Innings since a hundred", list(b.runs >= 100), b, career, "innings"))
    return out


def bowling(career, ids, player: str) -> list[dict]:
    """[{...}] for a bowler here: spells since a wicket, and since a haul (4 wickets in white-ball cricket, 5 in
    multi-day; formats ticked together each keep their own). Empty under DRY_MIN spells."""
    w = of_player(career, "bowling", player, ids, only="balls")
    played = of_player(career, "batting", player, ids).match_id.nunique()
    if len(w) < DRY_MIN or w.match_id.nunique() < 0.5 * played:   # (a part-timer's wait isn't a dry spell)
        return []
    w = _ordered(career, w)
    kind = w.match_id.map(career.matches.set_index("match_id").format).map(KIND)
    need = kind.map(HAUL).fillna(5)
    label = ("Spells since a 5-wicket haul" if set(kind) == {"multi"} else "Spells since a 4-wicket haul"
             if "multi" not in set(kind) else "Spells since a haul (4 wickets, 5 in multi-day)")
    return [_row("Spells since a wicket", list(w.wickets >= 1), w, career, "spells"),
            _row(label, list(w.wickets >= need), w, career, "spells")]


def line(r: dict) -> str:
    """The dry spell in words: '7 innings since a fifty (their longest wait: 19).'"""
    one = "innings" if r["unit"] == "innings" else r["unit"][:-1]
    if r["never"]:
        return f"No {r['noun'].split(' ', 1)[1]} yet in {counted(r['now'], one)}."
    if r["now"] == 0:
        n = r["longest"]
        if not n:            # (nothing to wait for yet: "their longest wait: 0 spells", until 30 December)
            return f"{r['noun'][0].upper()}{r['noun'][1:]} in every {one} so far."
        return f"{r['noun'][0].upper()}{r['noun'][1:]} in their latest {one} (their longest wait: {counted(n, one)})."
    if r["record"]:
        return f"{counted(r['now'], one)} since {r['noun']}: their longest wait ever, right now."
    return f"{counted(r['now'], one)} since {r['noun']} (their longest wait: {r['longest']})."

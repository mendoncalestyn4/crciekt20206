"""What a page may send the site: checked at the door (25 December, deep check 21: a list sent where a word belongs gave an error page, or was kept in the career's settings
and broke the page that shows it from then on). Every value is one word, one number, yes or no, or nothing; only the lists below are lists, only the boxes below are boxes, and what is
in them is as plain. So everything behind the door can count on it."""

from __future__ import annotations

import math

LISTS = {"teams": str, "hosts": str, "dates": str, "read": str, "remove": str, "clear": str, "files": dict, "rows": dict, "goals": dict}
BOXES = {"goal", "report"}
KEY = "key"             # (which of your Data check changes to undo: a word, two words, or a name at a team)


class Refused(ValueError):
    """A change that can't be made, with the reason in plain words (shown on the page)."""


def _one(v) -> bool:
    return v is None or isinstance(v, (str, bool)) or (isinstance(v, (int, float)) and math.isfinite(v))


def _box(v) -> bool:
    return isinstance(v, dict) and all(_one(x) for x in v.values())


def _right(k: str, v) -> bool:
    if v is None:
        return True
    if k == KEY:
        return _one(v) or _box(v) or (isinstance(v, list) and all(_one(x) for x in v))
    if k in BOXES:
        return _box(v)
    if k in LISTS:
        return (isinstance(v, list) and all((x is None or isinstance(x, str)) if LISTS[k] is str else _box(x) for x in v)) or (k == "clear" and v is True)
    return _one(v)


def checked(data) -> dict:
    """What was sent, as it is, or Refused saying which part isn't what belongs there."""
    if not isinstance(data, dict):
        raise ValueError("send a JSON object")
    wrong = next((k for k, v in data.items() if not _right(k, v)), None)
    if wrong is not None:
        raise Refused(f"\"{wrong[:40]}\" didn't arrive as it should: reload the page and try again.")
    return data


def whole(v, low: int, high: int, what: str, none: int = 0) -> int:
    """A whole number as a page's box sent it (`none` for an empty one); Refused, in plain words, for anything else."""
    if v is None or v == "":
        return none
    try:
        n = float(v) if not isinstance(v, bool) else math.nan
    except ValueError:
        n = math.nan
    if not (math.isfinite(n) and n == int(n)):
        raise Refused(f"{what} has to be a whole number.")
    if not low <= n <= high:
        raise Refused(f"{what} has to be from {low:,} to {high:,}.")
    return int(n)

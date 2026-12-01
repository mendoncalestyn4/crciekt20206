"""What the deep test's crawls flag in every answer the site gives (one place, used by deep4.py and deep4b.py, and
tested itself in tests/test_deep_checker.py with answers that have faults put in on purpose):

* a part of the page that couldn't be worked out ("missing"), or an error;
* a number that is blank (NaN) or endless (inf), a count below 0, a percentage over 100;
* a word that should never show: nan, NaN, None (as a stray value, never a sentence's "None of their players"),
  undefined, null, inf, Infinity, or a Traceback;
* in a table cell: a count below 0, or a plain percentage over 100 ("104%")."""
import math
import re

COUNT_KEYS = {"played", "won", "lost", "drawn", "tied", "runs", "wickets", "balls", "matches", "innings", "games",
              "fours", "sixes", "hundreds", "fifties", "maidens", "points_count", "count", "not_outs", "outs"}
BAD_STR = {"nan", "NaN", "None", "undefined", "inf", "-inf", "Infinity", "null"}
BAD_WORD = re.compile(r"\bnan\b|\bNaN\b|\bNone\b(?! [a-z])|\bundefined\b|\bnull\b|\binf\b|\bInfinity\b|Traceback")
PLAIN_PCT = re.compile(r"^(\d+(?:\.\d+)?)%$")
COUNT_HEADS = {"P", "W", "L", "D", "T", "Mat", "Inns", "NO", "Runs", "Wkts", "4s", "6s", "100", "50", "0", "Balls",
               "BF", "Mdns", "Stands", "Played", "Won", "Lost"}


def _pct_key(k: str) -> bool:
    return k.endswith("pct") or k.endswith("_percent") or k in ("pct", "win_pct", "percent")


def scan(x, path: str = "", found: list | None = None) -> list:
    """Every fault in one answer (`x`, the page's JSON), as "where: what"."""
    found = [] if found is None else found
    if isinstance(x, dict):
        cols = x.get("cols") if isinstance(x.get("cols"), list) else None
        for k, v in x.items():
            if k == "missing" and v:
                found.append(f"{path}.{k}: a piece failed: {str(v)[:200]}")
            if k == "error" and v:
                found.append(f"{path}.error: {str(v)[:200]}")
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    found.append(f"{path}.{k} = {v}")
                elif k in COUNT_KEYS and v < 0:
                    found.append(f"{path}.{k} = {v} (a count below 0)")
                elif _pct_key(k) and v > 100.0001:
                    found.append(f"{path}.{k} = {v} (over 100%)")
            if k == "rows" and cols and isinstance(v, list):
                for i, row in enumerate(v):
                    if not isinstance(row, list):
                        continue
                    for c, cell in zip(cols, row):
                        t = str(cell).strip()
                        m = PLAIN_PCT.match(t)
                        if m and float(m.group(1)) > 100.0001:
                            found.append(f"{path}.rows[{i}] {c} = {t} (over 100%)")
                        if c in COUNT_HEADS and re.fullmatch(r"-\d+", t):
                            found.append(f"{path}.rows[{i}] {c} = {t} (a count below 0)")
            scan(v, f"{path}.{k}", found)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            scan(v, f"{path}[{i}]", found)
    elif isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        found.append(f"{path} = {x}")
    elif isinstance(x, str):
        s = x.strip()
        if s in BAD_STR or BAD_WORD.search(s):
            found.append(f"{path}: \"{s[:120]}\"")
    return found

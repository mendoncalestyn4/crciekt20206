"""Scorecards read on all the computer's cores (stage 6, speed step 5): a big folder of new cards (a first start, or
an update that changed how cards are read) is shared out between helpers, each reading its share exactly as the site
does one at a time. Reading a card depends only on its own name and text (parser.py and readback.py use nothing
else), so the answers are the same, card for card, whichever way they're read."""

from __future__ import annotations

import pickle

FEW = 200           # fewer new cards than this are read here, one at a time (starting helpers costs a second or two)


def read_one(source: str, text: str) -> tuple[str, object]:
    """One card read as the site reads it: ("ok", the match kept as bytes) or ("bad" / "failed", why)."""
    from .parser import ScorecardError, parse_scorecard
    from .readback import read_back
    try:
        m = parse_scorecard(text, source)
        m.read_back = read_back(text, m.before_guess or m)
        m.before_guess = None
        return "ok", pickle.dumps(m, protocol=pickle.HIGHEST_PROTOCOL)
    except ScorecardError as e:
        return "bad", str(e)
    except Exception as e:  # noqa: BLE001 - a file the parser could not cope with at all
        return "failed", str(e)


def _batch(cards: list[tuple[str, str, str]]) -> list[tuple[str, str, object]]:
    return [(key,) + read_one(source, text) for key, source, text in cards]


def helpers_for(n_cards: int) -> int:
    """How many helpers for this many new cards: none for a few, else every core (full speed, the owner's answer)."""
    from .cores import helpers_for as cores_for
    return cores_for(n_cards, FEW)


def read_many(cards: list[tuple[str, str, str]]) -> dict[str, tuple[str, object]] | None:
    """[(key, source, text)] read on every core: {key: read_one's answer}; None when it can't be done that way (one
    core, a few cards, or helpers that can't start on a locked-down PC), and the cards are then read one at a time."""
    from .cores import share_out
    got = share_out(_batch, cards, helpers_for(len(cards)))
    return None if got is None else {key: (how, what) for key, how, what in got}

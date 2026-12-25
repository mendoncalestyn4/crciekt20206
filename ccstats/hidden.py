"""An error caught so that the news, a goal or getting ready can go on without one part is never lost: it's noted in Settings → Problems (once for each
kind, with where it was), and a check run with STATS_PACK_LOUD=1 stops at it. Without this, a mistake in the code only showed as an alert that never came."""

from __future__ import annotations

import os
import traceback

tell = None          # the server's own: (where, what, detail) -> None (server/app.py); nothing to tell when the engine is used on its own


def note(e: Exception, where: str) -> None:
    """`e` was caught in `where`, and what it stopped is left out."""
    if os.environ.get("STATS_PACK_LOUD") == "1":
        raise e
    if tell is not None:
        try:
            tell(where, f"{type(e).__name__}: {e}", "".join(traceback.format_exception(e))[-3000:])
        except Exception:  # noqa: BLE001 - noting a problem must never become one
            pass

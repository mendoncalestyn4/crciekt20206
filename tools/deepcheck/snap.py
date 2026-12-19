"""The pages each deep check run serves: its own copy of web/dist, taken when it starts, so building the site's pages
again meanwhile (npm run build replaces web/dist) never leaves a run without them (found 19 December: a random
career's page came back "the site's pages are missing" while the pages were being built)."""

from __future__ import annotations

import shutil
from pathlib import Path


def own_pages(web: Path, into: Path) -> Path:
    into = Path(into)
    if into.exists():
        shutil.rmtree(into)
    shutil.copytree(Path(web), into)
    return into

"""Work shared out over all the computer's cores (stage 6, speed steps 3 and 5): a long list of independent jobs
(scorecards to read, innings whose partnerships to work out) is split between helpers, each doing its share exactly
as it would be done here, one at a time. Used only for jobs that depend on nothing but their own inputs, so the
answers are the same whichever way they're done; full speed always (the owner's answer)."""

from __future__ import annotations

import os

MOST_HELPERS = 8


def helpers_for(n_jobs: int, few: int, per_helper: int = 50) -> int:
    """How many helpers for this many jobs: none for fewer than `few` (starting helpers costs a second or two), else
    every core, at least `per_helper` jobs each."""
    if n_jobs < few:
        return 0
    return max(0, min(MOST_HELPERS, os.cpu_count() or 1, n_jobs // per_helper))


def share_out(batch_fn, jobs: list, n: int) -> list | None:
    """`batch_fn(list of jobs) -> list of answers` run over `jobs` on `n` helpers: the answers in the jobs' order;
    None when it can't be done that way (fewer than two helpers, or helpers that can't start on a locked-down PC), and
    the jobs are then done here."""
    if n < 2 or not jobs:
        return None
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    size = max(20, len(jobs) // (n * 4))
    batches = [jobs[i:i + size] for i in range(0, len(jobs), size)]
    try:
        with ProcessPoolExecutor(n, mp_context=mp.get_context("spawn")) as pool:
            out: list = []
            for got in pool.map(batch_fn, batches):
                out += got
            return out
    except Exception:   # noqa: BLE001 - no helpers: done here instead (the same answers, just slower)
        return None

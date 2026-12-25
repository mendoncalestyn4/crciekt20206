"""pairs.py [HOME] [--innings N] [--part K/N] [--out DIR]: who batted together (deep check 12), two ways.

With HOME (a careers' folder): every stand of every innings, the site's two names (ccstats/partnerships.py) against those worked out from the card by another method (truth.together).
Then N innings of each length of game played ball by ball (tests/test_whobatted.py's), where the truth is known: a named pair is always the true one, also when somebody left hurt half way; the most
likely one is right as often as it says, in every band of chances."""

from __future__ import annotations

import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(Path(__file__).resolve().parent)]


def every_stand(home: str) -> tuple[int, int, list]:
    from charts import stands_of
    from truth import read, together
    from ccstats import partnerships as PS
    t = read(home)
    st = PS.stands(t.career, t.career.matches.match_id)
    site = {(str(i), int(no), int(w)): (int(r), bool(u), frozenset((a, b)) if k else None)
            for i, no, w, r, u, a, b, k in zip(st.match_id, st.innings_no, st.wicket, st.runs, st.unbroken, st.batter1, st.batter2, st.known)}
    n = named = 0
    wrong = []
    for m in t.matches:
        for x in m.inns:
            for (w, r, u), who in zip(stands_of(x), together(x)):
                got, mine = site.pop((m.id, x.no, w), "nothing"), (r, u, frozenset(who) if who else None)
                n, named = n + 1, named + bool(who)
                if got != mine:
                    wrong.append((m.id, x.no, w, str(got), str(mine)))
    return n, named, wrong + [(k, "only on the site") for k in site]


def hurt(rng, card, fall, total, pairs):
    """The same innings with somebody leaving hurt: one who was in when a wicket fell (or at the end) goes off instead of staying, and doesn't come back. The card then has them not out, "retired hurt",
    and the one who came in for them. Told for the stands before they came in only, which is all that's asked."""
    n = len(card)
    left = [i for i in range(2, n) if not card[i][3]]
    if not left:
        return None
    return rng.choice(left)


def played(innings: int, seed: int) -> dict:
    from test_whobatted import play
    from ccstats import partnerships as P
    from ccstats import whobatted as W
    out = {}
    for kind in ("t20", "one", "multi"):
        rng = random.Random(f"{seed} {kind}")
        bands, c = defaultdict(lambda: [0, 0, 0.0]), defaultdict(int)
        for _ in range(innings):
            card, fall, total, pairs = play(rng, kind)
            certain = P._solve([(x[0], x[1], x[3]) for x in card], fall, total)
            likely = W.guess(card, fall, total)
            for k, true in enumerate(pairs):
                truth = {f"b{i}" for i in true}
                c["stands"] += 1
                if certain[k] is not None:
                    c["named"] += 1
                    c["named wrong"] += set(certain[k]) != truth
                g = likely[k]
                if g is None:
                    c["nothing said"] += 1
                    continue
                c["sure wrong"] += not set(g["sure"]) <= truth
                c["true one missing"] += not truth <= set(g["sure"]) | set(g["others"])
                if certain[k] is None:
                    b = bands[min(int(g["chance"] * 10), 9)]
                    b[0], b[1], b[2] = b[0] + 1, b[1] + (set(g["pair"]) == truth), b[2] + g["chance"]
            who = hurt(rng, card, fall, total, pairs)
            if who is not None and 1 <= who - 1 <= len(fall):
                cut = P._solve([(x[0], x[1], x[3]) for x in card[:who]], fall[:who - 1], fall[who - 2], True)
                for k in range(who - 1):
                    if cut[k] is not None:
                        c["named before somebody left hurt"] += 1
                        c["named wrong before somebody left hurt"] += set(cut[k]) != {f"b{i}" for i in pairs[k]}
        out[kind] = dict(**c, bands={f"{b * 10}-{b * 10 + 10}%": (n, round(w / n * 100, 1), round(s / n * 100, 1)) for b, (n, w, s) in sorted(bands.items())})
    return out


def main() -> None:
    a = sys.argv[1:]
    val = lambda k, d: a[a.index(k) + 1] if k in a else d      # noqa: E731
    part, of = map(int, val("--part", "1/1").split("/"))
    t0, home = time.time(), a[0] if a and not a[0].startswith("--") else ""
    if home:
        n, named, wrong = every_stand(home)
        print(f"{n:,} stands in the career, {named:,} with their two names, {len(wrong)} different from the other method", wrong[:5], round(time.time() - t0), "s", flush=True)
    got = played(int(val("--innings", "2000")) // of, 1000 + part)
    if "--out" in a:
        d = Path(val("--out", "out"))
        d.mkdir(parents=True, exist_ok=True)
        (d / f"pairs_{part}.json").write_text(json.dumps(got), encoding="utf-8")
    for kind, c in got.items():
        print(kind, {k: v for k, v in c.items() if k != "bands"})
        for b, (n, was, said) in c["bands"].items():
            print(f"    said {b}: {n:,} stands, right {was}% (said {said}%)")
    print(round(time.time() - t0), "s")


if __name__ == "__main__":
    main()

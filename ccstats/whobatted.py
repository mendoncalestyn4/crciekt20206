"""Who batted together when the scorecard doesn't settle it (the owner, 22 December: "fix the can't tell who in
partnerships").

A scorecard gives the score at each wicket but never who was out, so about a third of the stands could have been more
than one pair (partnerships.py names a stand only when every order of dismissals that fits agrees). This works out how
likely each fitting order is, from everything else on the card: a batter's runs and balls have to come from the stands
they were in for, so a batter who faced few balls was in for a short time, one who made many runs was in for the big
stands, and two batters together share the strike.

For each order that fits, the runs and balls every batter should have had are compared with what the card says (the
spread allowed for each is that of real innings, and the weight of the whole comparison was set on thousands of
ball-by-ball innings played by the computer, where the truth is known: when this says 80%, it is right about 80 times
in 100; tests/test_whobatted.py plays them again). A stand's answer is then:

- `likely`: the pair with the most weight, and its chance;
- `sure`: the batters in the stand in every order that fits (often one of the two is certain);
- `others`: who the partner could have been, the most likely first.

The figures that need the names (each pair's average, best pairs) still use only the certain stands.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from .partnerships import _fits

MOST = 1024      # orders looked at (ten wickets can't give more)
WEIGHT = 0.5     # how much of the comparison counts (runs and balls say partly the same thing), from the played innings
KAPPA = 2.4      # how lumpy runs are (ones, fours and sixes): the spread of a stand's runs between its two batters
NEWER = 0.2      # at a wicket the newer batter is a little likelier to be the one out, all else level (the same)
ANOTHER, OTHERS = "another", "others"      # (never a player: the pages split these words from the names)
ENOUGH = 0.60    # a pair is named as the most likely from this chance on; under it, who it could have been is said


def orders(card: list[tuple[int, bool]], fall: list[int], total: int) -> list[tuple[int, ...]]:
    """Every order of dismissals that fits: for each wicket the number (0 = the first opener) of the batter out."""
    n, wkts = len(card), len(fall)
    bounds = [0] + list(fall) + [total]
    stand_runs = [max(0, bounds[k + 1] - bounds[k]) for k in range(wkts + 1)]
    runs, outs = [c[0] for c in card], [c[1] for c in card]
    found: list[tuple[int, ...]] = []

    def go(k: int, crease: list[int], nxt: int, enter: list[int], gone: list[int]):
        if len(found) >= MOST:
            return
        if k == wkts:
            if any(outs[i] for i in crease) or any(outs[i] for i in range(nxt, n)):
                return
            leave = [wkts] * n
            for w, i in enumerate(gone):
                leave[i] = w
            if _fits(runs[:nxt], [(enter[i], leave[i]) for i in range(nxt)], stand_runs):
                found.append(tuple(gone))
            return
        if len(crease) < 2:
            return
        for x in crease:
            if not outs[x] or runs[x] > fall[k] - bounds[enter[x]]:
                continue
            rest, e2, n2 = [i for i in crease if i != x], enter, nxt
            if nxt < n:
                rest, e2, n2 = rest + [nxt], enter[:nxt] + [k + 1] + enter[nxt + 1:], nxt + 1
            go(k + 1, rest, n2, e2, gone + [x])

    if n >= 2:
        go(0, [0, 1], 2, [0] * n, [])
    return found


def _pairs(gone: tuple[int, ...], n: int, last: bool) -> list[tuple[int, int] | None]:
    """The two at the crease for each stand of one order (the last one only when two were still in)."""
    crease, nxt, out = [0, 1], 2, []
    for x in gone:
        out.append((min(crease), max(crease)) if len(crease) == 2 else None)
        crease = [i for i in crease if i != x]
        if nxt < n:
            crease.append(nxt)
            nxt += 1
    out.append((min(crease), max(crease)) if last and len(crease) == 2 else None)
    return out


def weigh(found: list[tuple[int, ...]], runs: list[int], balls: list[int], fall: list[int], total: int) -> np.ndarray:
    """How likely each order is (adding to 1): the runs and balls each batter should have had in it against the card's."""
    N, n, K = len(found), len(runs), len(fall) + 1
    if N == 1:
        return np.ones(1)
    r, b = np.asarray(runs, float), np.maximum(np.asarray(balls, float), 0)
    if b.sum() <= 0:      # (a card with no balls printed: only the runs speak)
        b = r.copy()
    bounds = np.array([0] + list(fall) + [total], float)
    S = np.maximum(np.diff(bounds), 0)
    off = r.sum() / total if total > 0 else 1.0          # (the share of the runs that came off the bat: the rest are extras)
    S = S * min(1.0, off)
    rate0 = max(r.sum() / max(b.sum(), 1), 0.05)
    rate = (r + 10 * rate0) / (b + 10)
    at = np.zeros((N, n, K))                              # who was in for each stand of each order
    for q, gone in enumerate(found):
        for k, p in enumerate(_pairs(gone, n, True)):
            if p:
                at[q, p[0], k] = at[q, p[1], k] = 1
    two = at.sum(axis=1) == 2                             # (a last stand of one batter, all out, has no runs and no balls)
    lam = np.einsum("qik,i->qk", at, rate) / 2 + (~two) * rate0
    broken = np.r_[np.ones(K - 1), 0.0]
    t = np.where(two, S / lam + broken, 0.0)
    t = t * (b.sum() / np.maximum(t.sum(axis=1, keepdims=True), 1e-9))
    # the balls: a stand's length is uncertain, its two batters share it about equally, and all of them add up to the innings
    vt = np.where(two, (S + 1) * KAPPA / lam ** 2, 0.0)
    A = at / 2
    AV = A * vt[:, None, :]
    Vb = AV @ A.transpose(0, 2, 1)
    s_ = AV.sum(axis=2)
    Vb -= s_[:, :, None] * s_[:, None, :] / np.maximum(vt.sum(axis=1), 1e-9)[:, None, None]
    first = np.cumsum(at, axis=1) == 1
    sign = at * np.where(first, 1.0, -1.0)
    Vb += (sign * (0.5 * t + 0.5)[:, None, :]) @ sign.transpose(0, 2, 1)
    mb = np.einsum("qik,qk->qi", A, t)
    # the runs: shared by how fast the two score
    share = at * rate[None, :, None] / np.maximum(2 * lam, 1e-9)[:, None, :]
    mr = np.einsum("qik,k->qi", share, S)
    vr = np.where(two, KAPPA * S * (share.max(axis=1) * (1 - share.max(axis=1))) + 0.25, 0.0)
    Vr = (sign * vr[:, None, :]) @ sign.transpose(0, 2, 1)
    eye = np.eye(n)

    def fit(d, V, floor):
        V = V + floor * eye
        _, ld = np.linalg.slogdet(V)
        return -0.5 * (np.einsum("qi,qi->q", d, np.linalg.solve(V, d[:, :, None])[:, :, 0]) + ld)

    newer = np.array([sum(x == p[1] for x, p in zip(gone, _pairs(gone, n, True)) if p) for gone in found], float)
    ll = NEWER * newer + WEIGHT * (fit(r - mr, Vr, 1.0 + 0.02 * r.sum() * (1 - min(1.0, off))) + fit(b - mb, Vb, 2.0))
    w = np.exp(ll - ll.max())
    return w / w.sum()


def guess(card: list[tuple[str, int, int, bool]], fall: list[int], total: int) -> list[dict | None]:
    """For each stand (one per wicket, and the one still together at the end): the likely pair and its chance, the
    batters who were in for sure, and the partners who could have been. None when the card's falls don't add up."""
    names, runs, balls = [c[0] for c in card], [int(c[1]) for c in card], [int(c[2]) for c in card]
    outs = [bool(c[3]) for c in card]
    if len(card) < 2 or sum(outs) != len(fall) or list(fall) != sorted(fall):
        return [None] * (len(fall) + 1)
    found = orders(list(zip(runs, outs)), list(fall), total)
    if not found:
        return [None] * (len(fall) + 1)
    w = weigh(found, runs, balls, list(fall), total)
    seen: list[dict] = [{} for _ in range(len(fall) + 1)]
    for gone, x in zip(found, w):
        for k, p in enumerate(_pairs(gone, len(card), True)):
            if p:
                seen[k][p] = seen[k].get(p, 0.0) + float(x)
    out: list[dict | None] = []
    for s in seen:
        if not s:
            out.append(None)
            continue
        ranked = sorted(s.items(), key=lambda q: (-q[1], q[0]))
        whole = sum(s.values())
        sure = set(ranked[0][0])
        for p, _ in ranked[1:]:
            sure &= set(p)
        each: dict = {}
        for p, x in ranked:
            for i in p:
                if i not in sure:
                    each[i] = each.get(i, 0.0) + x
        out.append(dict(pair=tuple(names[i] for i in ranked[0][0]), chance=ranked[0][1] / whole,
                        sure=[names[i] for i in sorted(sure)],
                        others=[names[i] for i, _ in sorted(each.items(), key=lambda q: (-q[1], q[0]))]))
    return out


@lru_cache(maxsize=4096)
def _guessed(card: tuple, fall: tuple, total: int) -> tuple:
    return tuple(guess(list(card), list(fall), total))


def words(g: dict | None) -> dict:
    """A stand's batters as the pages say them: `who` ("A & B", "≈ A & B" for the most likely pair, "A with B or C"
    when no pair is likely enough, "" when the card can't say anything), `likely` (a guess, not certain) and `why`."""
    if not g:
        return dict(who="", likely=False, chance=None, why="the scorecard can't tell who")
    a, b = g["pair"]
    pc = max(1, min(99, round(100 * g["chance"])))
    if len(g["sure"]) == 2:
        return dict(who=f"{a} & {b}", likely=False, chance=100, why="")
    if g["chance"] >= ENOUGH:
        return dict(who=f"≈ {a} & {b}", likely=True, chance=pc,
                    why=f"the most likely pair, {pc}% sure: the scorecard gives the score at each wicket, not who was out")
    # (three at most are named; when more could have been in, the last word says so: "A with B, C or another")
    more = len(g["others"]) > 3
    names = g["others"][:2 if more and g["sure"] else 3] + ([ANOTHER if g["sure"] else OTHERS] if more else [])
    said = " or ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)
    who = f"{g['sure'][0]} with {said}" if g["sure"] else "two of " + " and ".join([", ".join(names[:-1]), names[-1]])
    return dict(who=who, likely=True, chance=pc,
                why="the scorecard gives the score at each wicket, not who was out: these are the "
                    + ("likeliest of the ones who fit" if more else "ones who fit"))


def name_stands(career, rows) -> list[dict]:
    """`words` for these stands (rows of partnerships.stands): the certain ones as they are, the others worked out."""
    need = {(r.match_id, r.innings_no) for r in rows.itertuples() if not r.known}
    cards: dict = {}
    if need:
        ids = {k[0] for k in need}
        bat = career.batting[career.batting.match_id.isin(ids) & career.batting.did_bat.astype(bool)].sort_values("position")
        fow = career.fow[career.fow.match_id.isin(ids)].sort_values("wicket")
        inn = career.innings[career.innings.match_id.isin(ids)]
        order: dict = {}
        for r in bat.itertuples():
            order.setdefault((r.match_id, r.innings_no), []).append((r.player, int(r.runs), int(r.balls), bool(r.out), str(r.how_out)))
        falls: dict = {}
        for r in fow.itertuples():
            falls.setdefault((r.match_id, r.innings_no), []).append(int(r.score))
        for r in inn.itertuples():
            k = (r.match_id, r.innings_no)
            card = order.get(k, [])
            if k in need and not any("retired" in c[4].lower() for c in card):   # (one who left hurt: more than two in a stand)
                cards[k] = _guessed(tuple(c[:4] for c in card), tuple(falls.get(k, [])), int(r.runs))
    out = []
    for r in rows.itertuples():
        if r.known:
            out.append(dict(who=f"{r.batter1} & {r.batter2}", likely=False, chance=100, why=""))
            continue
        got = cards.get((r.match_id, r.innings_no))
        out.append(words(got[r.wicket - 1] if got and r.wicket - 1 < len(got) else None))
    return out

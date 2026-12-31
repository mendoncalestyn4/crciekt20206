"""Two players of one side printed the same way ("K Mendis" for Kusal and Kamindu), in the matches only ONE of them plays.

When both play, the card has both and the lower in the order is "K Mendis (2)" (loader._batting_raw, _bowling_raw). When one of them plays, the card has the name alone and
can't say which it is. Until 31 December it always went to the first of them: a new-ball bowler at no. 10 for ten years "made" the hundreds of the number three who came after
him, in 1,613 matches of 28 names on the owner's career.

Who plays is told from the side's own cards: where the name bats, how much of the side's bowling it does, in which format and when, against the two of them in the matches
both played (and the lone ones already told, nearest in time first). A string of matches in a row is one player's unless they clearly differ. In a format the two never met in,
all the matches are one player's unless they are plainly two sorts (one bats high and hardly bowls, one bats low and bowls).

Only what's sure is moved: how much better the one fits than the other, on average over the name's matches in that format (SURE, and SURE_APART where they never met). Tried on
600 pairs of real, differently named players of one side pretended to share a name: 79% of their lone matches came right against 57% with the first of them always, and 92% of
the matches moved were moved rightly (97% and more where the two are different kinds of player). What isn't sure stays with the first of them, and Data check says how many."""
from __future__ import annotations

import math

import numpy as np

SURE, SURE_APART = 1.75, 3.0
PLACE, SHARE = 1.1, 0.4             # a step in the order, and in the part of the bowling (1 = a fifth of the overs), that says as much as another
HALF = 300.0                        # days after which a match says half as much about who plays now
FLOOR, OTHER_KIND, TOUR = 0.02, 0.06, 0.5
CHANGE, YEARS = 1.6, 1.2            # one player giving way to the other between two matches on end; one seen only years away
_TOLD: dict = {}                    # each name's matches already told, by everything they were told from
COLUMNS = ["match_id", "team", "player", "both", "second", "sure"]


def seen_in(m, team: str, name: str, kind: str) -> tuple | None:
    """(format's kind, day, [(place in the order, share of the bowling)] higher in the order first) of a name in one match, or None when it didn't play for this side."""
    places: list[list[int]] = []
    shares: list[list[tuple]] = []
    for inn in m.innings:
        if inn.team == team:
            for k, b in enumerate([b for b in inn.batting if b.player == name]):
                while len(places) <= k:
                    places.append([])
                places[k].append(b.position)
        if inn.bowling_team == team:
            got = sorted(w.balls or 0 for w in inn.bowling if w.player == name)
            if got:
                shares.append((got, max(inn.balls or 0, 1)))
    if not places and not shares:
        return None
    n = max(len(places), 1)
    share = [[] for _ in range(n)]
    for got, balls in shares:
        didnt = max(n - len(got), 0)
        for j in range(n):
            share[j].append(0.0 if j < didnt else min(got[j - didnt] / balls / 0.2, 1.6))
    return (kind, m.date.toordinal(), tuple((sum(places[j]) / len(places[j]) if j < len(places) else None, sum(s) / len(s) if s else 0.0) for j, s in enumerate(share)))


def _two_sorts(place, share) -> bool:
    top, foot = (place <= 6.5) & (share < 0.5), (place >= 8) & (share >= 0.5)
    return bool(top.any() and foot.any() and (~top & ~foot).sum() <= 0.15 * len(place))


def told(games: list[tuple]) -> list[tuple[bool, bool]]:
    """For each match of a name (seen_in, oldest first): (it is the second of the two, that's sure). A match with both is (False, True)."""
    n = len(games)
    both = np.array([len(g[2]) >= 2 for g in games])
    kind, day = np.array([g[0] for g in games]), np.array([g[1] for g in games], float)
    x = np.full((n, 2, 2), np.nan)                       # (match, which of the two, place | share); a lone one is in the first row
    for i, g in enumerate(games):
        for j, (place, share) in enumerate(g[2][:2]):
            x[i, j] = np.nan if place is None else place, share
    lone, out = ~both, [(False, True)] * n
    if not both.any() or not lone.any():
        return out
    kinds = sorted(set(kind.tolist()))
    met = {f for f in kinds if (both & (kind == f)).any() or _two_sorts(x[lone & (kind == f), 0, 0], x[lone & (kind == f), 0, 1])}
    apart = np.abs(day[:, None] - day[None, :])
    same = kind[:, None] == kind[None, :]
    weight = (0.5 ** (apart / HALF) + FLOOR) * np.where(same, 1.0, OTHER_KIND + np.where(apart < 45, TOUR, 0))
    np.fill_diagonal(weight, 0)
    far = ~same | (apart > 45)
    np.fill_diagonal(far, False)
    who = np.full(n, -1)
    cost = np.zeros((n, 2))
    for _ in range(15):
        for k in (0, 1):
            seen = np.where(both[:, None], x[:, k], x[:, 0])
            w = weight * (np.where(both, 2.0, (who == k) * 1.0) * ~np.isnan(seen[:, 0]))[None, :]
            total = w.sum(1)
            mean = (w @ np.nan_to_num(seen)) / np.where(total > 0, total, 1)[:, None]
            here = np.where(far & (both | (who == k))[None, :], apart, 1e9).min(1)
            fit = np.minimum(np.abs(np.nan_to_num(x[:, 0, 0]) - mean[:, 0]) / PLACE, 4.5) * ~np.isnan(x[:, 0, 0]) + np.minimum(np.abs(x[:, 0, 1] - mean[:, 1]) / SHARE, 3.0)
            cost[:, k] = np.where(total > 0, fit, 7.5) + YEARS * (1 - np.exp(-here / 500.0))
        new = np.full(n, -1)
        for f in kinds:
            idx = np.flatnonzero(lone & (kind == f))
            if not len(idx):
                continue
            if f not in met:
                new[idx] = int(round(cost[idx, 1].sum(), 9) < round(cost[idx, 0].sum(), 9))
                continue
            best, back = np.zeros(2), []
            for a, i in enumerate(idx):
                turn = best[::-1] + (CHANGE * math.exp(-(day[i] - day[idx[a - 1]]) / 45) if a else 0.0)
                back.append(np.where(best <= turn, [0, 1], [1, 0]))
                best = np.round(np.minimum(best, turn) + cost[i], 9)
            k = int(best[1] < best[0])
            for a in range(len(idx) - 1, -1, -1):
                new[idx[a]] = k
                k = int(back[a][k])
        if (new == who).all():
            break
        who = new
    for f in kinds:
        idx = np.flatnonzero(lone & (kind == f))
        if len(idx):
            sure = float(np.mean([cost[i, 1 - who[i]] - cost[i, who[i]] for i in idx])) >= (SURE if f in met else SURE_APART)
            for i in idx:
                out[i] = (bool(who[i] == 1 and sure), sure)
    return out


def find(parsed: list, kinds: list[str], twins: list[dict], first_always=(), keep: bool = True) -> list[dict]:
    """Every match of two players of one side printed alike (COLUMNS): whether both played, and, when one of them played alone, which of them it is. `parsed`: oldest first; `twins`: each match's names
    of one side printed twice (loader._namesakes); `first_always`: the (side, name) the owner wants left as the card has them."""
    skip = {tuple(x) for x in first_always}
    names: dict[str, set] = {}
    for t in twins:
        for team, name in t:
            if (team, name) not in skip:
                names.setdefault(team, set()).add(name)
    if not names:
        return []
    games: dict[tuple, list] = {}
    for m, kind in zip(parsed, kinds):
        for team in {t for i in m.innings for t in (i.team, i.bowling_team)} & names.keys():
            for name in names[team]:
                if (g := seen_in(m, team, name, kind)) is not None:
                    games.setdefault((team, name), []).append((m.match_id, g))
    out, used = [], {}
    for (team, name), got in sorted(games.items()):
        key = tuple(g for _, g in got)
        who = _TOLD.get(key) if keep else None
        who = used[key] = who or told(list(key))
        out += [dict(match_id=mid, team=team, player=name, both=len(g[2]) > 1, second=second, sure=sure) for (mid, g), (second, sure) in zip(got, who)]
    if keep:
        _TOLD.clear()
        _TOLD.update(used)
    return out

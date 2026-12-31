"""Data check (stage 4): what the scorecards leave unclear, the changes you can make, and what each change does to the
numbers before you make it (the fix preview, your pick of 26 November).

Six parts (your answer 15): names shared by different players (split by themselves, each split can be undone), one
player under two names (joined only by your own click, never automatically; a pair that played in the same match can
never be joined), games left out, scorecards (what doesn't add up, what was put right, files that couldn't be read),
copies (a match saved twice, counted once) and your changes. No fielding: the old Team catches part is gone."""

from __future__ import annotations

import copy

import pandas as pd

from . import checks
from .loader import Fixes
from .stats import counted, poss
from .bygroup import of_match
from .stats import on_day


# --------------------------------------------------------------------------- the lists
def _appear(career) -> pd.DataFrame:
    return pd.concat([career.batting[["match_id", "team", "player"]],
                      career.bowling[["match_id", "team", "player"]]]).drop_duplicates()


def players(career) -> list[str]:
    return sorted(set(career.batting.player) | set(career.bowling.player))


def teams_of(career, player: str) -> list[str]:
    a = _appear(career)
    return sorted(set(a[a.player == player].team))


def played_together(career, a: str, b: str) -> bool:
    ap = _appear(career)
    return bool(set(ap[ap.player == a].match_id) & set(ap[ap.player == b].match_id))


def copies(career) -> list[dict]:
    """Scorecards saved twice under different file names: counted once (the copy is left out)."""
    return [dict(file=r.source, same_as=r.message.removeprefix("same match as ").strip(), match_id=r.match_id)
            for r in getattr(career, "report", []) if r.status == "duplicate"]


def summary(career) -> dict:
    """What needs you, what's fine, and how many in each part."""
    shared = checks.shared_names(career)
    merges = checks.merge_suggestions(career)
    conflicts = checks.replay_conflicts(career)
    left = career.leftovers
    auto = career.auto_splits
    failed = [r for r in getattr(career, "report", []) if r.status == "failed"]
    dups = copies(career)
    todo, fine = [], []
    if len(merges):
        todo.append(f"**{len(merges)} player{'s' if len(merges) != 1 else ''}** may appear under two names → the Player with two "
                    "names tab")
    joined = getattr(career, "auto_joins", None)
    if joined is not None and len(joined):
        fine.append(f"🔗 {len(joined)} pair{'s' if len(joined) > 1 else ''} of names joined by themselves, sure to be one "
                    "player each (can be undone) → the Player with two names tab")
    if len(shared):
        todo.append(f"**{len(shared)} name{'s' if len(shared) != 1 else ''}** {'are' if len(shared) != 1 else 'is'} still used by two different players → the Shared names tab")
    two = checks.two_countries(career)
    if len(two):
        todo.append(f"**{len(two)} name{'s' if len(two) != 1 else ''}** played for teams of two countries and may be two players → the Shared names tab")
    if len(conflicts):
        todo.append(f"**{conflicts.match_id.nunique()} knockout game{'s' if conflicts.match_id.nunique() != 1 else ''}** {'look' if conflicts.match_id.nunique() != 1 else 'looks'} like leftovers from a replayed season → the Games left out tab")
    # scorecards (your answers of 26 November): one the site put right isn't listed at all, nor one it closed by its
    # best fair guess (that's a quiet note on the match's own page); only a file that isn't a scorecard is named
    if failed:
        todo.append(f"**{len(failed)} file{'s' if len(failed) != 1 else ''}** in the folder "
                    f"{'aren' if len(failed) != 1 else 'isn'}'t a scorecard the site can read → the Scorecards tab")
    else:
        fine.append("✅ The one scorecard adds up" if len(career.matches) == 1 else f"✅ All {len(career.matches):,} scorecards add up")
    if len(auto):
        fine.append(f"✅ {counted(auto.player.nunique(), 'name')} shared by different players kept apart by "
                    f"{'itself' if auto.player.nunique() == 1 else 'themselves'} → the Shared names tab")
    alike = same_side(career)
    if alike:
        fine.append(f"✅ {counted(len(alike), 'side')} with two players printed the same way: "
                    f"{'its matches' if len(alike) == 1 else 'their matches'} with only one of them told apart where it's sure → the Shared names tab")
    if not len(shared) and not len(auto) and not len(two) and not alike:
        fine.append("✅ No name is used by two players")
    if not len(merges) and (joined is None or not len(joined)):   # (a joined pair has its own line above)
        fine.append("✅ No player appears under two names")
    if len(left):
        why = [w for w, k in (("from an earlier playthrough", left.reason.str.startswith("From an earlier").any()),
                              ("printed impossibly by the game", left.reason.str.startswith("Left out by itself").any()),
                              ("by you", (~left.auto.astype(bool)).any())) if k]
        fine.append(f"ℹ️ {len(left)} game{'s' if len(left) > 1 else ''} left out on purpose ({', '.join(why[:-1])}"
                    f"{' or ' if len(why) > 1 else ''}{why[-1]}) → the Games left out tab")
    if dups:
        fine.append(f"ℹ️ {len(dups)} scorecard{'s' if len(dups) > 1 else ''} saved twice, counted once → the Copies tab")
    unknown = career.matches[~career.matches.recognised.astype(bool)] if "recognised" in career.matches else career.matches[:0]
    if len(unknown):
        names_ = sorted(unknown.competition.unique())
        fine.append(f"ℹ️ {len(unknown)} game{'s' if len(unknown) > 1 else ''} in competitions the site doesn't know by name "
                    f"({', '.join(names_[:4])}{' …' if len(names_) > 4 else ''}): each is a competition of its own, with its "
                    "format read from the scorecards. Renamed one in the game? Keep your name files in the game's "
                    "folder, beside the Scorecards folder")
    # (every line its tab lists: a name of two countries, two of a side printed alike, and "one player after all" were left out of the tabs' own counts till 31 December)
    counts = {"Shared names": int(auto.player.nunique()) + len(shared) + len(two) + len(alike),
              "Player with two names": len(merges) + (len(joined) if joined is not None else 0),
              "Games left out": len(left) + int(conflicts.match_id.nunique()),
              "Scorecards": len(failed), "Copies": len(dups), "Your changes": len(your_changes(career))}
    labels = {} if failed else {"Scorecards": "Scorecards ✓"}     # nothing to see: the tab says so, with no count
    return dict(todo=todo, fine=fine, counts=counts, labels=labels, needs_you=len(todo))


def same_side(career) -> list[dict]:
    """Every two players of one side printed the same way (samename.py), most matches first: how many matches had both, how many one of them alone went to each, how many of those
    couldn't be told (they stay with the first of them), and what each of the two mostly does."""
    lone = getattr(career, "lone_names", None)
    if lone is None or not len(lone):
        return []
    from .secondcount import renamer
    rename, bat, bowl, out = renamer(career), career.batting, career.bowling, []
    for (team, name), of in lone.groupby(["team", "player"], sort=True):
        a, b = rename(name, team), rename(f"{name} (2)", team)
        alone = of[~of.both.astype(bool)]
        second = int(alone.second.sum())
        out.append(dict(team=team, player=name, first=a, second=b, both=int(of.both.sum()), first_alone=len(alone) - second, second_alone=second,
                        unsure=int((~alone.sure.astype(bool)).sum()), does=[_job(bat[(bat.player == p) & (bat.team == team)], bowl[(bowl.player == p) & (bowl.team == team)]) for p in (a, b)]))
    return sorted(out, key=lambda x: (-(x["first_alone"] + x["second_alone"] + x["both"]), x["team"], x["player"]))


def _job(bat, bowl) -> str:
    """What a player mostly does for a side, in a few words: "bats 9 to 11, 21 balls an innings"."""
    if not len(bat):
        return ""
    lo, hi = (int(round(bat.position.quantile(q))) for q in (.1, .9))
    where = f"bats {lo}" if lo == hi else f"bats {lo} to {hi}"
    n = bowl[["match_id", "innings_no"]].drop_duplicates().shape[0]
    often = n >= 0.4 * bat.match_id.nunique()
    return where + (f", bowls {bowl.balls.sum() / n / 6:.0f} overs an innings" if often and bowl.balls.sum() / n >= 9 else ", hardly bowls")


# --------------------------------------------------------------------------- the changes (a new Fixes each time)
class Refused(ValueError):
    """A change that can't be made, said in plain words."""


def change(career, action: str, b: dict) -> tuple[Fixes, str]:
    """The Data check choices after one change, and what to say about it. Two names are joined only by your click
    here, or by themselves when sure to be one player (your answer of 26 November), which `keep_apart` undoes."""
    f = copy.deepcopy(career.fixes)
    if action == "undo_auto_split":          # keep a name as one player after all
        p = str(b.get("player", ""))
        if p not in set(career.auto_splits.player):
            raise Refused("That name isn't split any more.")
        f.keep_together = sorted(set(f.keep_together) | {p})
        return f, f"Done: {p} counts as one player again, at every team."
    if action == "resplit":                  # split by itself again (undo of the above)
        p = str(b.get("player", ""))
        f.keep_together = [x for x in f.keep_together if x != p]
        return f, f"Done: {p} is kept apart again, one player at each team."
    if action == "first_always":             # two of a side printed alike: the matches of one alone all to the first of them, as the card has them
        t, p = str(b.get("team", "")), str(b.get("player", ""))
        if (t, p) not in {(x["team"], x["player"]) for x in same_side(career)}:
            raise Refused("That name isn't listed any more.")
        f.first_always = sorted([*f.first_always, [t, p]])
        return f, f"Done: {poss(t)} matches with only one {p} all count for the same one again."
    if action == "split_shared":             # a name still shared (the automatic split was undone, or older careers)
        sh = checks.shared_names(career)
        rows = sh if b.get("all") else sh[sh.player == str(b.get("player", ""))]
        if rows.empty:
            raise Refused("That name is already kept apart.")
        have = {(x["player"], x["team"]) for x in f.splits}
        f.splits += [{"player": r.player, "team": t, "new_name": f"{r.player} ({t})"}
                     for r in rows.itertuples() for t in r.separate if (r.player, t) not in have]
        return f, (f"Done: {counted(len(rows), 'name')} now {'belongs to one player' if len(rows) == 1 else 'belong to one player each'}." if b.get("all") else
                   f"Done: {rows.player.iloc[0]} at {rows.keep.iloc[0]} and the others are now separate players.")
    if action == "split_country":           # a name at teams of two countries: two players (only by your click)
        tc = checks.two_countries(career)
        rows = tc[tc.player == str(b.get("player", ""))]
        if rows.empty:
            raise Refused("That name isn't listed any more.")
        r = rows.iloc[0]
        have = {(x["player"], x["team"]) for x in f.splits}
        f.splits += [{"player": r.player, "team": t, "new_name": x["new_name"]}
                     for x in r.separate for t in x["teams"] if (r.player, t) not in have]
        return f, (f"Done: {r.player} stays with {r.keep}; " +
                   ", ".join(f"{x['new_name']} is a separate player" for x in r.separate) + ".")
    if action == "one_player":              # a name at teams of two countries: one player after all
        p = str(b.get("player", ""))
        if p not in set(checks.two_countries(career).player):
            raise Refused("That name isn't listed any more.")
        f.one_player = sorted(set(getattr(f, "one_player", [])) | {p})
        return f, f"Done: {p} is one player, in both countries; no longer listed."
    if action == "split":                    # separate any other name yourself
        p, t, new = str(b.get("player", "")), str(b.get("team", "")), str(b.get("new_name", "")).strip()
        if p not in players(career) or t not in teams_of(career, p):
            raise Refused("Pick the player and the team where it's really someone else.")
        if not new or new == p:
            raise Refused("Give them a different name to show.")
        if new in set(players(career)):          # (two players under one name again, maybe in the very same match)
            raise Refused(f"{new} is somebody's name already. Give them one nobody has.")
        f.splits.append({"player": p, "team": t, "new_name": new})
        return f, f"Done: {p} at {t} is now {new}."
    if action == "join":                     # one player under two names: only by your click
        a, keep = str(b.get("name", "")), str(b.get("keep", ""))
        ps = set(players(career))
        if a not in ps or keep not in ps or a == keep:
            raise Refused("Pick two different names.")
        if played_together(career, a, keep):
            raise Refused(f"{a} and {keep} played in the same match, so they can't be one player.")
        f.merges[a] = keep
        return f, f"Done: {poss(a)} games now count for {keep}."
    if action == "keep_apart":               # a pair joined by themselves: two players after all
        a, keep = str(b.get("other", "")), str(b.get("keep", ""))
        j = career.auto_joins
        if j[(j.other == a) & (j.keep == keep)].empty:
            raise Refused("Those two names aren't joined any more.")
        f.keep_apart = f.keep_apart + [[a, keep]]
        return f, f"Done: {a} and {keep} are kept apart, two players."
    if action == "count_it":
        mid = str(b.get("match_id", ""))
        left = career.leftovers[career.leftovers.match_id == mid]
        if left.empty:
            raise Refused("That game already counts.")
        if bool(left.auto.iloc[0]):
            f.include = sorted(set(f.include) | {mid})
        f.exclude = [x for x in f.exclude if x != mid]
        r = left.iloc[0]
        return f, f"Done: {r.home} v {r.away} ({on_day(r.date)}) counts again."
    if action == "leave_out":
        mid = str(b.get("match_id", ""))
        hit = of_match(career, "matches", mid)
        if hit.empty:
            raise Refused("That match isn't in this career.")
        f.exclude = sorted(set(f.exclude) | {mid})
        f.include = [x for x in f.include if x != mid]
        r = hit.iloc[0]
        return f, f"Done: {r.home} v {r.away} ({on_day(r.date)}) is left out of every figure."
    if action == "undo":                     # one of your changes
        kind, key = str(b.get("kind", "")), b.get("key")
        if not any(x["kind"] == kind and _same_key(x["key"], key) for x in your_changes(career)):
            raise Refused("That change isn't in the list any more.")
        if kind == "split":
            f.splits = [x for x in f.splits if not (x["player"] == key.get("player") and x["team"] == key.get("team"))]
            return f, f"Undone: {key.get('new_name', '')} is {key.get('player', '')} again."
        if kind == "merge":
            f.merges.pop(str(key), None)
            return f, f"Undone: {key} is a separate player again."
        if kind == "exclude":
            f.exclude = [x for x in f.exclude if x != key]
            return f, "Undone: that match counts again."
        if kind == "include":
            f.include = [x for x in f.include if x != key]
            return f, "Undone: that game is left out again."
        if kind == "one_player":
            f.one_player = [x for x in getattr(f, "one_player", []) if x != key]
            return f, f"Undone: {key} is listed again as maybe two players."
        if kind == "first_always":
            f.first_always = [x for x in f.first_always if list(x) != list(key)]
            return f, f"Undone: {key[1]} of {key[0]} is told apart again where it's sure."
        if kind == "keep_together":
            f.keep_together = [x for x in f.keep_together if x != key]
            return f, f"Undone: {key} is kept apart again."
        if kind == "auto_join":            # a join made by itself: kept apart for good
            return change(career, "keep_apart", dict(other=key[0], keep=key[1]))
        if kind == "keep_apart":
            f.keep_apart = [x for x in f.keep_apart if list(x) != list(key)]
            return f, f"Undone: {key[0]} and {key[1]} are joined again (sure to be one player)."
        raise Refused("That change can't be undone.")
    raise Refused(f"Unknown change {action!r}.")


def _same_key(a, b) -> bool:
    """Two names of the same change: a pair of names is the same as a list or as a pair."""
    return (list(a) if isinstance(a, tuple) else a) == (list(b) if isinstance(b, tuple) else b)


def your_changes(career) -> list[dict]:
    fx, m = career.fixes, career.matches.set_index("match_id")

    left = career.leftovers.set_index("match_id") if len(career.leftovers) else None

    def game(mid: str) -> str:
        """A match by its date and teams, whether it counts or is left out (a left-out one is no longer among the
        matches, so it's found among the games left out)."""
        if mid in m.index:
            return f"{on_day(m.date[mid])} {m.home[mid]} v {m.away[mid]}"
        if left is not None and mid in left.index:
            r = left.loc[mid]
            return f"{on_day(r.date)} {r.home} v {r.away}"
        return "a match no longer in your scorecards"
    out = [dict(kind="split", key=s, text=f"**{s['player']}** at {s['team']} is a separate player: **{s['new_name']}**")
           for s in fx.splits]
    out += [dict(kind="merge", key=a, text=f"**{a}** counts as **{b}**") for a, b in fx.merges.items()]
    out += [dict(kind="keep_together", key=p, text=f"**{p}** kept as one player (you undid the automatic split)")
            for p in fx.keep_together]
    out += [dict(kind="one_player", key=p, text=f"**{p}** is one player in both countries (your choice)")
            for p in getattr(fx, "one_player", [])]
    out += [dict(kind="first_always", key=list(x), text=f"**{x[1]}** of {x[0]}: every match with only one of the two counts for the first (your choice)")
            for x in getattr(fx, "first_always", [])]
    j = getattr(career, "auto_joins", None)
    if j is not None:
        out += [dict(kind="auto_join", key=[r.other, r.keep], text=f"**{r.other}** joined to **{r.keep}** by itself at "
                     f"{r.team}: {r.why}, never in the same match, one name straight after the other") for r in j.itertuples()]
    out += [dict(kind="keep_apart", key=list(x), text=f"You kept **{x[0]}** and **{x[1]}** apart (they had been joined by "
                 "themselves)") for x in fx.keep_apart]
    out += [dict(kind="exclude", key=mid, text=f"You left out **{game(mid)}**") for mid in fx.exclude]
    out += [dict(kind="include", key=mid, text=f"You count **{game(mid)}** again (it had been left out by itself)")
            for mid in fx.include]
    return out


# --------------------------------------------------------------------------- the fix preview (your pick)
def _totals(career, bat: pd.DataFrame, bowl: pd.DataFrame) -> dict:
    """Matches played, innings batted, runs and wickets from some of a player's batting and bowling rows."""
    return dict(matches=int(pd.concat([bat.match_id, bowl.match_id]).nunique()), runs=int(bat.runs.sum()),
                wickets=int(bowl.wickets.sum()), innings=int(bat.did_bat.astype(bool).sum()))


def preview(career, action: str, b: dict) -> dict:
    """What a split or a join does to the numbers before you make it: each player's matches, runs and wickets before
    and after."""
    bat, bowl = career.batting, career.bowling
    if action == "first_always":
        r = next((x for x in same_side(career) if (x["team"], x["player"]) == (b.get("team"), b.get("player"))), None)
        if r is None:
            return dict(before=[], after=[])
        lone = career.lone_names
        ids = set(lone.match_id[(lone.team == r["team"]) & (lone.player == r["player"]) & lone.second.astype(bool)])
        rows = [(d.player == r["first"], (d.player == r["second"]) & (d.team == r["team"]), d.match_id.isin(ids)) for d in (bat, bowl)]
        before = [dict(name=r[k], **_totals(career, bat[rows[0][i]], bowl[rows[1][i]])) for i, k in enumerate(("first", "second"))]
        after = [dict(name=r["first"], **_totals(career, bat[rows[0][0] | rows[0][1] & rows[0][2]], bowl[rows[1][0] | rows[1][1] & rows[1][2]])),
                 dict(name=r["second"], **_totals(career, bat[rows[0][1] & ~rows[0][2]], bowl[rows[1][1] & ~rows[1][2]]))]
        return dict(before=before, after=after)
    if action in ("split", "split_shared", "split_country", "undo_auto_split"):
        p = str(b.get("player", ""))
        if action == "undo_auto_split":
            rows = career.auto_splits[career.auto_splits.player == p]
            names = [p] + list(rows.new_name)
            before = [dict(name=n, **_totals(career, bat[bat.player == n], bowl[bowl.player == n])) for n in names]
            after = [dict(name=p, **_totals(career, bat[bat.player.isin(names)], bowl[bowl.player.isin(names)]))]
            return dict(before=before, after=after)
        if action == "split_shared":
            sh = checks.shared_names(career)
            r = sh[sh.player == p]
            teams = list(r.separate.iloc[0]) if len(r) else []
            new_names = {t: f"{p} ({t})" for t in teams}
        elif action == "split_country":
            tc = checks.two_countries(career)
            r = tc[tc.player == p]
            new_names = {t: x["new_name"] for x in (r.separate.iloc[0] if len(r) else []) for t in x["teams"]}
            teams = list(new_names)
        else:
            teams = [str(b.get("team", ""))]
            new_names = {t: str(b.get("new_name", "")).strip() or f"{p} ({t})" for t in teams}
        mine_b, mine_w = bat[bat.player == p], bowl[bowl.player == p]
        before = [dict(name=p, **_totals(career, mine_b, mine_w))]
        after = [dict(name=p, **_totals(career, mine_b[~mine_b.team.isin(teams)], mine_w[~mine_w.team.isin(teams)]))]
        for n in dict.fromkeys(new_names[t] for t in teams):   # one new player can have several teams (a country's)
            ts = [t for t in teams if new_names[t] == n]
            after.append(dict(name=n, **_totals(career, mine_b[mine_b.team.isin(ts)], mine_w[mine_w.team.isin(ts)])))
        return dict(before=before, after=after)
    if action == "join":
        a, keep = str(b.get("name", "")), str(b.get("keep", ""))
        before = [dict(name=n, **_totals(career, bat[bat.player == n], bowl[bowl.player == n])) for n in (a, keep)]
        after = [dict(name=keep, **_totals(career, bat[bat.player.isin([a, keep])], bowl[bowl.player.isin([a, keep])]))]
        return dict(before=before, after=after, together=played_together(career, a, keep))
    if action == "keep_apart":             # a pair joined by itself, taken apart again: the numbers as read under each name
        a, keep = str(b.get("other", "")), str(b.get("keep", ""))
        j = career.auto_joins
        r = j[(j.other == a) & (j.keep == keep)]
        if r.empty:
            return dict(before=[], after=[])
        r = r.iloc[0]
        before = [dict(name=keep, **_totals(career, bat[bat.player == keep], bowl[bowl.player == keep]))]
        after = [dict(name=n, matches=int(r[f"{w}_matches"]), runs=int(r[f"{w}_runs"]), wickets=int(r[f"{w}_wickets"]),
                      innings=int(r[f"{w}_innings"])) for n, w in ((a, "other"), (keep, "keep"))]
        return dict(before=before, after=after)
    return dict(before=[], after=[])

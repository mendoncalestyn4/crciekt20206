"""The deep check's second count (design/DEEP_CHECK_PLAN.md, checks 1 and 35): every scorecard read again by a small
reader written separately from the site's (ccstats/secondcount.py, which shares no code with the rest of ccstats: the
one the site checks itself with when it has nothing to do), and every line set against what the site read: each
innings' total, wickets, overs, extras and their kinds; each batter's runs, balls, fours, sixes, how out; each bowler's
overs, maidens or dots, runs and wickets; the falls of wickets; the teams, the result, the winner, the margin and the
player of the match. And each card's own sums: the batters' runs and the extras make the total, the
bowlers' runs and the byes make the total, the wickets match the falls, the last fall is the total when all out.

    python -I tools/deepcheck/recount.py --cards <scorecards dir> --home <home with the career> --out <report.json>

The report lists every difference (card, innings, what, the card's figure, the site's figure) and how many of each
thing were compared. Pass: none, other than cards the site lists as corrected or guessed (each looked at by hand)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ccstats.secondcount import (READ_AT, RESULT, bowled_out, elevens, own_sums, parse, same_team, lone_seconds, suffixed_batting, suffixed_bowling, with_seconds,   # noqa: E402
                                 team_innings)


def result_check(res: str, r, diff) -> None:
    """The result line against the site's result, winner and margin."""
    mr = RESULT.match(res)
    if mr:
        if mr["who"] != r.winner and not str(r.winner).startswith(mr["who"]):
            diff(0, "winner", mr["who"], r.winner)
        n_ = int(mr["n"])
        if mr["unit"].startswith("run"):
            if r.margin_runs != n_:
                diff(0, "margin (runs)", n_, r.margin_runs)
            if bool(mr["inns"]) != bool(r.innings_win):
                diff(0, "innings win", bool(mr["inns"]), r.innings_win)
        elif r.margin_wickets != n_:
            diff(0, "margin (wickets)", n_, r.margin_wickets)
    elif res.startswith("Match drawn"):
        if r.result_type != "draw":
            diff(0, "result", res, r.result_type)
    elif res.startswith("Match tied"):
        if r.result_type != "tie":
            diff(0, "result", res, r.result_type)
    elif res.startswith("Match abandoned") or res.startswith("No result"):
        if r.result_type not in ("no result", "abandoned"):
            diff(0, "result", res, r.result_type)
    elif "(super over)" in res or "super over" in res.lower():
        who = res.split(" won", 1)[0].strip()
        if who not in (r.tiebreak_winner, r.winner):
            diff(0, "super over winner", who, f"{r.tiebreak_winner} / {r.winner}")
    elif "run-rate" in res or "run rate" in res:
        who = res.split(" won", 1)[0].strip()
        if who not in (r.winner, r.tiebreak_winner):
            diff(0, "winner (run rate)", who, f"{r.winner} / {r.tiebreak_winner}")
    elif res:
        diff(0, "result line not understood by the second reader", res, r.result)
    else:
        diff(0, "no result line on the card", "", r.result)


def fits_result(played: list, res: str):
    """Whether four innings in this order fit the result line: the side batting last chases the other side's runs
    less its own first innings. A win by wickets: the winner batted last and got there. A win by runs: the side batting
    last was bowled out short, by exactly the margin. A draw: the side batting last wasn't bowled out and fell short. A
    tie: bowled out level. None when the line can't say (a tiebreak, an abandoned game)."""
    if len(played) != 4 or any(x["total"] is None for x in played):
        return None
    last = played[3]
    t = last["team"]
    mine = sum(x["total"] for x in played if x["team"] == t)
    theirs = sum(x["total"] for x in played if x["team"] != t)
    mr = RESULT.match(res)
    if mr and not mr["inns"]:
        if mr["unit"].startswith("wicket"):
            return mr["who"] == t and mine > theirs
        return mr["who"] != t and bowled_out(last) and theirs - mine == int(mr["n"])
    if res.startswith("Match drawn"):
        return not bowled_out(last) and mine <= theirs
    if res.startswith("Match tied"):
        return mine == theirs and bowled_out(last)
    return None


def totals_check(c, kept_cards: dict, rename, fixed: set) -> dict:
    """Every player's totals in every competition, from the cards as read here, against the site's player tables:
    matches, innings, runs, balls, outs, not outs, fours, sixes, fifties, hundreds, ducks, the highest score (and
    whether it was not out); innings bowled, balls, runs, wickets, maidens or dots, 4- and 5-wicket innings, the
    best innings and the best match. A game abandoned without a ball counts for nobody; a side that never batted
    counts its bowlers as playing. Players in a game the site put right (Data check) are listed apart."""
    from ccstats.stats import Scope, player_tables
    sec_of = dict(zip(c.matches.match_id, c.matches.section))
    per_sec: dict = {}
    touched: set = set()          # (section, player) in a game the site put right
    for mid, (inns, no_ball, teams) in kept_cards.items():
        if no_ball:
            continue
        sec = sec_of.get(mid)
        S_ = per_sec.setdefault(sec, dict(bat={}, bowl={}, bm={}))
        batted_teams, xi = {x["team"] for x in inns}, elevens(dict(innings=inns))
        for inn in inns:
            other = next(iter(teams - {inn["team"]}), "")
            for b, nm in zip(inn["bat"], suffixed_batting(inn)):
                who = rename(nm, inn["team"])
                if str(mid) in fixed:
                    touched.add((sec, who))
                r = S_["bat"].setdefault(who, dict(m=set(), inns=0, runs=0, balls=0, outs=0, fours=0, sixes=0,
                                                   f50=0, h100=0, ducks=0, hs=None))
                r["m"].add(mid)
                if b["batted"]:
                    r["inns"] += 1
                    r["runs"] += b["runs"]
                    r["balls"] += b["balls"]
                    r["outs"] += b["out"]
                    r["fours"] += b["fours"]
                    r["sixes"] += b["sixes"]
                    r["f50"] += 50 <= b["runs"] < 100
                    r["h100"] += b["runs"] >= 100
                    r["ducks"] += b["runs"] == 0 and b["out"]
                    key = (b["runs"], not b["out"])
                    if r["hs"] is None or key > r["hs"]:
                        r["hs"] = key
            for w, nm in zip(inn["bowl"], suffixed_bowling(inn, xi.get(other))):
                if w.get("unread"):
                    continue
                who = rename(nm, other)
                if str(mid) in fixed:
                    touched.add((sec, who))
                if other not in batted_teams:       # a side that never batted: its bowlers played
                    S_["bat"].setdefault(who, dict(m=set(), inns=0, runs=0, balls=0, outs=0, fours=0, sixes=0,
                                                   f50=0, h100=0, ducks=0, hs=None))["m"].add(mid)
                if not w["balls"]:
                    continue
                r = S_["bowl"].setdefault(who, dict(inns=0, balls=0, runs=0, wkts=0, hauls=0, fives=0, best=None))
                r["inns"] += 1
                r["balls"] += w["balls"]
                r["runs"] += w["runs"]
                r["wkts"] += w["wkts"]
                r["hauls"] += w["wkts"] >= 4
                r["fives"] += w["wkts"] >= 5
                key = (w["wkts"], -w["runs"])
                if r["best"] is None or key > r["best"]:
                    r["best"] = key
                bm = S_["bm"].setdefault((who, mid), [0, 0])
                bm[0] += w["wkts"]
                bm[1] += w["runs"]
    out = Counter()
    first: list = []
    in_corrected: list = []

    def differ(sec, who, what, mine, site):
        row = dict(section=sec, player=who, what=what, cards=mine, site=site)
        if (sec, who) in touched:
            in_corrected.append(row)
        else:
            out["differences"] += 1
            if len(first) < 300:
                first.append(row)
    for sec, S_ in per_sec.items():
        bat, bowl, _, _ = player_tables(c, Scope(sections=[sec]))
        bat = bat.set_index("player")
        bowl = bowl.set_index("player")
        best_match: dict = {}
        for (who, _mid), (wk, rn) in S_["bm"].items():
            if who not in best_match or (wk, -rn) > best_match[who]:
                best_match[who] = (wk, -rn)
        out["sections"] += 1
        if set(S_["bat"]) != set(bat.index):
            for who in sorted(set(S_["bat"]) ^ set(bat.index))[:20]:
                differ(sec, who, "player in the batting table", who in S_["bat"], who in bat.index)
        for who, r in S_["bat"].items():
            if who not in bat.index:
                continue
            out["batting totals"] += 1
            x = bat.loc[who]
            hs_site = None if not x.innings else (int(x.high_score), not bool(x.high_score_out))
            for what, mine, site in (("matches", len(r["m"]), int(x.matches)), ("innings", r["inns"], int(x.innings)),
                                     ("runs", r["runs"], int(x.runs)), ("balls", r["balls"], int(x.balls)),
                                     ("outs", r["outs"], int(x.outs)), ("not outs", r["inns"] - r["outs"], int(x.not_outs)),
                                     ("fours", r["fours"], int(x.fours)), ("sixes", r["sixes"], int(x.sixes)),
                                     ("fifties", r["f50"], int(x.fifties)), ("hundreds", r["h100"], int(x.hundreds)),
                                     ("ducks", r["ducks"], int(x.ducks)), ("highest score", r["hs"], hs_site)):
                if mine != site:
                    differ(sec, who, what, mine, site)
        if set(S_["bowl"]) != set(bowl.index):
            for who in sorted(set(S_["bowl"]) ^ set(bowl.index))[:20]:
                differ(sec, who, "player in the bowling table", who in S_["bowl"], who in bowl.index)
        for who, r in S_["bowl"].items():
            if who not in bowl.index:
                continue
            out["bowling totals"] += 1
            x = bowl.loc[who]
            bm = best_match[who]
            for what, mine, site in (("innings bowled", r["inns"], int(x.innings)), ("balls bowled", r["balls"], int(x.balls)),
                                     ("runs conceded", r["runs"], int(x.runs)), ("wickets", r["wkts"], int(x.wickets)),
                                     ("4-wicket innings", r["hauls"], int(x.hauls)), ("5-wicket innings", r["fives"], int(x.five_fors)),
                                     ("best innings", f"{r['best'][0]}/{-r['best'][1]}", x.best),
                                     ("best match", f"{bm[0]}/{-bm[1]}", x.best_match)):
                if mine != site:
                    differ(sec, who, what, mine, site)
    return dict(out, first=first, in_corrected=in_corrected[:100], corrected_rows=len(in_corrected))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cards", required=True)
    ap.add_argument("--home", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--agg", action="store_true", help="also every player's totals in every competition")
    a = ap.parse_args()
    sys.path.insert(0, a.repo)
    from ccstats.local import CareerStore
    st = CareerStore(Path(a.home))
    c, _ = st.load(st.last_used())
    m = c.matches.set_index("match_id")
    by_src = {s: mid for mid, s in zip(c.matches.match_id, c.matches.source)}
    inn_s = {k: g.sort_values("innings_no") for k, g in c.innings.groupby("match_id")}
    bat_s = {k: g for k, g in c.batting.groupby(["match_id", "innings_no"])}
    bowl_s = {k: g for k, g in c.bowling.groupby(["match_id", "innings_no"])}
    fow_s = {k: g.sort_values("wicket") for k, g in c.fow.groupby(["match_id", "innings_no"])}
    rows_of = Counter(c.batting.match_id) + Counter(c.bowling.match_id)
    left_out = dict(zip(c.leftovers.source, c.leftovers.reason)) if len(c.leftovers) else {}
    listed: list = []
    order_bad: list = []
    order_ambiguous: list = []
    fixed = set()
    for attr in ("corrections", "guesses"):
        x = getattr(c, attr, None)
        if x is not None and len(x):
            fixed |= set(x.match_id.astype(str))
    # the names as the career keeps them: the splits (the owner's, then the automatic ones) by printed name and team,
    # then the joins (the automatic ones, then the owner's, which win) followed to the end; read as data here
    splits: dict = {}
    for sp in list(getattr(c.fixes, "splits", []) or []) + list(c.auto_splits.to_dict("records")):
        splits.setdefault((sp["player"], sp["team"]), sp["new_name"])
    merges = {**{r.other: r.keep for r in c.auto_joins.itertuples()}, **dict(getattr(c.fixes, "merges", {}) or {})}

    def rename(name: str, team: str) -> str:
        name = splits.get((name, team), name)
        seen = set()
        while name in merges and name not in seen:
            seen.add(name)
            name = merges[name]
        return name

    lone = lone_seconds(c)
    names = Counter()
    kept_cards: dict = {}
    diffs: list = []
    sums_bad: list = []
    counts = Counter()
    hows = Counter()
    orders: list = []

    def expected(printed: str, team: str, twice: bool) -> set:
        out = {rename(printed, team)}
        if twice:
            out |= {rename(f"{printed} ({k})", team) for k in (2, 3)}
        return out

    cards = sorted(Path(a.cards).glob("*.txt"))
    for f in cards:
        text = f.read_bytes().decode("utf-8", errors="replace")
        card = parse(text)
        counts["cards"] += 1
        for s_ in own_sums(card):
            sums_bad.append(dict(card=f.name, what=s_))
        mid = by_src.get(f.name)
        with_seconds(card, lone.get(str(mid)))

        def diff(k, what, theirs, ours, _f=f.name, _mid=mid):
            diffs.append(dict(card=_f, innings=k, what=what, card_says=theirs, site_says=ours,
                              corrected=(str(_mid) in fixed)))
        if mid is None:
            why = left_out.get(f.name)
            if why is not None:
                listed.append(dict(card=f.name, reason=why))
            else:
                diff(0, "card not in the career", "a card", "no match")
            continue
        counts["matched"] += 1
        r = m.loc[mid]
        if {card["home"], card["away"]} != {r.home, r.away}:
            diff(0, "teams", f"{card['home']} v {card['away']}", f"{r.home} v {r.away}")
        if card["motm"] and card["motm"] != str(r.player_of_match):
            names[(card["motm"], str(r.player_of_match))] += 1
            if re.sub(r" \([^)]*\)$", "", str(r.player_of_match)) != card["motm"]:
                diff(0, "player of the match", card["motm"], r.player_of_match)
        counts["results"] += 1
        result_check(card["result"], r, diff)
        main_inns = [x for x in card["innings"] if x["label"] != "Super over"]
        for inn in main_inns:
            for b in inn["bat"]:
                hows[re.sub(r"\s+.*", "", b["how"].lower()) if b["how"] else "(blank)"] += 1
        site_inns = inn_s.get(mid)
        no_ball = all(not (x["balls"] or 0) for x in main_inns) and all(not (w["balls"] or 0) for x in main_inns
                                                                         for w in x["bowl"])
        if no_ball:
            counts["abandoned without a ball"] += 1
            if rows_of.get(mid, 0):
                diff(0, "players counted in a game abandoned without a ball", 0, rows_of[mid])
        kept_cards[mid] = (main_inns, no_ball, {card["home"], card["away"]})
        if site_inns is None:
            if main_inns:
                diff(0, "innings", len(main_inns), 0)
            continue
        if len(main_inns) != len(site_inns):
            diff(0, "number of innings", len(main_inns), len(site_inns))
        # each card innings with the site's innings of the same side and number; the order the site keeps is the
        # order they were played (a side following on bats again straight away, printed after the other side)
        site_list = list(site_inns.itertuples())
        pairs = []
        for ci in main_inns:
            ti = team_innings(ci["label"])
            hit = [si for si in site_list if same_team(ci["team"], si.team) and int(si.team_innings) == ti]
            if len(hit) != 1:
                diff(0, f"innings {ci['team']} {ci['label']}", "on the card", f"{len(hit)} on the site")
                continue
            pairs.append((ci, hit[0]))
        if len(pairs) == 4:
            played = [ci for ci, si in sorted(pairs, key=lambda p: int(p[1].innings_no))]
            fits = fits_result(played, card["result"])
            if fits is False:
                order_bad.append(dict(card=f.name, order=[(x["team"], x["label"]) for x in played], result=card["result"]))
                diff(0, "innings order doesn't fit the result", [(x["team"], x["label"]) for x in main_inns],
                     [(x["team"], x["label"]) for x in played])
            elif played != main_inns and fits_result(main_inns, card["result"]) is not False:
                order_ambiguous.append(dict(card=f.name, result=card["result"]))
        card_order = [(ci["team"], team_innings(ci["label"])) for ci in main_inns]
        site_order = [(si.team, int(si.team_innings)) for si in site_list]
        if [t for t, _ in card_order] != [str(t) for t, _ in site_order] and len(card_order) == len(site_order):
            orders.append(dict(card=f.name, card_order=card_order, site_order=site_order,
                               totals=[(ci["team"], ci["label"], ci["total"], ci["wkts"], ci["all_out"], ci["balls"])
                                       for ci in main_inns], result=card["result"]))
        teams = {card["home"], card["away"]}
        # (two of one name in a side's batting list, and only one of them bowls: whichever the site says)
        twice = {t: {n for n, k in xi.items() if k > 1} for t, xi in elevens(card).items()}       # (one of two printed alike who plays alone too: with_seconds)
        for ci, si in pairs:
            k = int(si.innings_no)
            counts["innings"] += 1
            other = next(iter(teams - {ci["team"]}), "")
            for what, theirs, ours in (("total", ci["total"], si.runs), ("extras", ci["extras"], si.extras),
                                       ("wides", ci["parts"].get("w", 0), si.wides), ("no-balls", ci["parts"].get("nb", 0), si.no_balls),
                                       ("byes", ci["parts"].get("b", 0), si.byes), ("leg-byes", ci["parts"].get("lb", 0), si.leg_byes),
                                       ("all out", bowled_out(ci), bool(si.all_out))):
                if theirs is not None and theirs != ours:
                    diff(k, what, theirs, ours)
            if ci["balls"] is not None and ci["balls"] != si.balls:
                diff(k, "balls", ci["balls"], si.balls)
            if ci["wkts"] is not None and ci["wkts"] != si.wickets:
                diff(k, "wickets", ci["wkts"], si.wickets)
            sb = bat_s.get((mid, si.innings_no))
            sb = sb.sort_values("position") if sb is not None else None
            n_site = 0 if sb is None else len(sb)
            if no_ball:
                pass                       # (nobody played: checked above)
            elif n_site != len(ci["bat"]):
                diff(k, "batting rows", len(ci["bat"]), n_site)
            else:
                printed = Counter(b["name"] for b in ci["bat"])
                for cb, sr in zip(ci["bat"], sb.itertuples()):
                    counts["batting rows"] += 1
                    if sr.player not in expected(cb["name"], ci["team"], printed[cb["name"]] > 1 or cb["name"] in twice.get(ci["team"], ())):
                        names[(cb["name"], sr.player)] += 1
                        diff(k, "batter", cb["name"], sr.player)
                        continue
                    for what, theirs, ours in (("runs", cb["runs"], sr.runs), ("balls", cb["balls"], sr.balls),
                                               ("fours", cb["fours"], sr.fours), ("sixes", cb["sixes"], sr.sixes),
                                               ("batted", cb["batted"], bool(sr.did_bat)), ("out", cb["out"], bool(sr.out))):
                        if theirs != ours:
                            diff(k, f"{cb['name']}: {what}", theirs, ours)
                    if cb["batted"] and cb["how"] != str(sr.dismissal or "") and not cb["how"].startswith("not out"):
                        diff(k, f"{cb['name']}: how out", cb["how"], sr.dismissal)
            sw = bowl_s.get((mid, si.innings_no))
            n_site = 0 if sw is None else len(sw)
            if no_ball:
                pass
            elif n_site != len(ci["bowl"]):
                diff(k, "bowling rows", len(ci["bowl"]), n_site)
            elif sw is not None:
                printed = Counter(w["name"] for w in ci["bowl"])
                for cw, sr in zip(ci["bowl"], sw.itertuples()):
                    counts["bowling rows"] += 1
                    if cw.get("unread"):
                        diff(k, "bowling row the second reader can't read", cw["name"], sr.player)
                        continue
                    if sr.player not in expected(cw["name"], other, printed[cw["name"]] > 1 or cw["name"] in twice.get(other, ())):
                        names[(cw["name"], sr.player)] += 1
                        diff(k, "bowler", cw["name"], sr.player)
                        continue
                    second = sr.maidens if ci["second"] == "M" else sr.dots
                    for what, theirs, ours in (("balls", cw["balls"], sr.balls), ("runs", cw["runs"], sr.runs),
                                               ("wickets", cw["wkts"], sr.wickets),
                                               ("maidens" if ci["second"] == "M" else "dots", cw["second"], second)):
                        if not (theirs == ours):
                            diff(k, f"{cw['name']}: {what}", theirs, ours)
            sf = fow_s.get((mid, si.innings_no))
            site_fall = [] if sf is None else list(zip(sf.wicket.astype(int), sf.score.astype(int)))
            counts["falls"] += len(ci["fall"])
            if ci["fall"] != site_fall:
                diff(k, "falls of wickets", ci["fall"], site_fall)
        # a side that never batted: each of its bowlers gets a "did not bat" line after the last innings
        batted_teams = {ci["team"] for ci in main_inns}
        if not no_ball:
            for ci in main_inns:
                other = next(iter(teams - {ci["team"]}), "")
                if other and other not in batted_teams and ci["bowl"]:
                    sb = bat_s.get((mid, len(site_list) + 1))
                    want = {rename(w["name"], other) for w in ci["bowl"]}
                    got = set() if sb is None else set(sb.player)
                    counts["sides that never batted"] += 1
                    if not want <= got and not all(any(g.startswith(w_) for g in got) for w_ in want):
                        diff(0, f"{other}'s bowlers as did-not-bat lines", sorted(want), sorted(got))
    agg = totals_check(c, kept_cards, rename, fixed) if a.agg else {}
    by_kind = Counter(re.sub(r"^[^:]+: ", "", d["what"]) for d in diffs)
    report = dict(counts=counts, differences=len(diffs), by_kind=by_kind.most_common(), totals=agg,
                  not_corrected=[d for d in diffs if not d["corrected"]][:600],
                  corrected=[d for d in diffs if d["corrected"]][:200],
                  own_sums_failing=len(sums_bad), own_sums=sums_bad[:400],
                  names_differing=[[str(k), v] for k, v in names.most_common(300)],
                  dismissal_words=hows.most_common(), innings_order_differs=len(orders), orders=orders[:200],
                  order_doesnt_fit=order_bad, order_ambiguous=order_ambiguous, left_out_listed=listed,
                  rows_read=dict(READ_AT))
    Path(a.out).write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(dict(counts), "differences", len(diffs), "(not corrected", sum(not d["corrected"] for d in diffs), ")",
          "cards not adding up", len(sums_bad), "innings order differs", len(orders), "of which ambiguous",
          len(order_ambiguous), "left out and listed", len(listed))
    print("rows read:", dict(READ_AT))
    if agg:
        print("totals:", {k: v for k, v in agg.items() if k not in ("first", "in_corrected")})
    for k, v in by_kind.most_common(20):
        print(f"  {v:6d}  {k}")


if __name__ == "__main__":
    main()

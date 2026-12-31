"""Opponent preview → Match plan (the owner's order of 15 December): every number counted again another way from the
scorecards on the test career, and the whole tab worked out for every competition with no part missing."""

from __future__ import annotations

import re

import numpy as np
import pytest

from ccstats import matchplan as MP
from ccstats.loader import Career
from ccstats.stats import often
from server import previewpage as PP
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False   # as the new site opens it
    return c


def _sec(career, s):
    m = career.matches[career.matches.section == s]
    return list(m.match_id), m


def test_the_toss_call_is_the_three_records_settled(career):
    ids, m = _sec(career, "Indian Premier League")
    me, opp = "Gujarat Titans", "Punjab Kings"
    t = MP.toss(career, ids, me, opp)
    ok = m[m.result_type.isin(["win", "draw", "tie"]) & ~m.rain & m.batted_first.astype(bool)]

    def rec(team, venue, first):
        g = ok[(ok.home == team) | (ok.away == team)]
        v = np.where(g.neutral, "neutral", np.where(g.home == team, "home", "away"))
        g = g[(v == venue) & ((g.batted_first == team) == first)]
        return int((g.winner == team).sum()), int((~g.winner.isin(["", team]) & (g.result_type != "tie")).sum())
    for venue in MP.VENUES:
        x = t[venue]
        flip = MP.FLIP[venue]
        s = lambda w, lost, usual=0.5: (w + 5 * usual) / (w + lost + 5) * 100   # noqa: E731

        def pair(team, v):          # (each way toward the side's own share won there both ways together)
            f, z = rec(team, v, True), rec(team, v, False)
            usual = (f[0] + z[0]) / (sum(f) + sum(z)) if sum(f) + sum(z) else 0.5
            return s(*f, usual), s(*z, usual)
        (a1, a2), (b1, b2) = pair(me, venue), pair(opp, flip)
        host = ok[ok.neutral] if venue == "neutral" else ok[~ok.neutral & (ok.home == (me if venue == "home" else opp))]
        g = s(int((host.winner == host.batted_first).sum()), int(((host.winner != host.batted_first) & (host.winner != "")).sum()))
        lean = (a1 - a2) / 2 + (b1 - b2) / 2 + (g - 50)
        assert x["lean"] == round(lean, 1)
        both = [ok[((ok.home == t) | (ok.away == t))] for t in (me, opp)]
        at = [g[np.where(g.neutral, "neutral", np.where(g.home == t, "home", "away")) == v] for g, t, v in zip(both, (me, opp), (venue, flip))]
        assert x["early"] == (len(set(at[0].match_id) | set(at[1].match_id) | set(host.match_id)) < 5)
        assert x["call"] == ("either" if x["early"] else "bat" if lean >= MP.CALL_EDGE else "bowl" if lean <= -MP.CALL_EDGE else "either")


def test_the_totals_are_counted_again_from_the_innings(career):
    ids, m = _sec(career, "Tests")
    me, opp = "South Africa", "Australia"
    inn = career.innings
    ok = m[m.result_type.isin(["win", "draw", "tie"]) & ~m.rain]
    va = MP.venue_average(career, ids, me, opp)
    for venue in MP.VENUES:
        host = ok[ok.neutral] if venue == "neutral" else ok[~ok.neutral & (ok.home == (me if venue == "home" else opp))]
        for n in (1, 2):
            x = inn[inn.match_id.isin(host.match_id) & (inn.innings_no == n)].runs
            assert va[venue][f"inns{n}"] == (float(x.mean()) if len(x) else None)
    tt = MP.their_totals(career, ids, me, opp)["all"]
    theirs = ok[(ok.home == opp) | (ok.away == opp)]
    first = inn[inn.match_id.isin(theirs.match_id) & (inn.innings_no == 1)]
    assert tt["bat_first"] == (first[first.team == opp].runs.mean() if (first.team == opp).any() else None)
    assert tt["keep_to"] == (first[first.team != opp].runs.mean() if (first.team != opp).any() else None)


def test_their_side_is_the_last_series_and_key_batters_are_top_six(career):
    ids, m = _sec(career, "Tests")
    side = MP.current_side(career, ids, "Australia")
    mine = m[(m.home == "Australia") | (m.away == "Australia")].sort_values("date")
    last = mine.series_id.iloc[-1]
    games = set(mine[mine.series_id == last].match_id)
    if len(games) < 2:
        prev = [s for s in mine.series_id if s != last]
        games |= set(mine[mine.series_id == prev[-1]].match_id) if prev else set()
    b = career.batting[career.batting.match_id.isin(games) & (career.batting.team == "Australia")]
    assert set(side.player) == set(b.player)
    k = MP.key_players(career, ids, "Australia")
    top6 = set(side[side.pos <= 6].player)
    assert set(k["key"].player) <= top6 and set(k["weak"].player) <= top6
    if len(k["key"]) and len(k["weak"]):
        assert k["key"].rating.min() >= k["weak"].rating.max()
    assert (k["weak"].rating < 1).all()


def test_the_series_state_counts_the_series_so_far(career):
    ids, m = _sec(career, "Tests")
    s = MP.series_state(career, ids, "South Africa", "Australia")
    g = m[m.series_id == s["series"]]
    assert s["played"] == len(g) and s["mine"] == int((g.winner == "South Africa").sum())
    assert s["left"] == int(g.series_length.iloc[0]) - len(g)
    assert s["state"].startswith(("South Africa lead", "Australia lead", "level"))


def test_the_suggested_xi_is_eleven_from_the_recent_side_balanced_like_it(career):
    for sec in ("Tests", "ODIs", "Indian Premier League"):
        ids, m = _sec(career, sec)
        me = m.home.iloc[-1]
        x = MP.suggested_xi(career, ids, me)
        names = [r["player"] for r in x["xi"]]
        assert len(names) == len(set(names)) == 11, (sec, names)
        assert [r["no"] for r in x["xi"]] == list(range(1, 12))
        mine = m[(m.home == me) | (m.away == me)]
        assert set(names) <= set(career.batting[career.batting.match_id.isin(mine.match_id) & (career.batting.team == me)].player)
        bowled = set(career.bowling[career.bowling.match_id.isin(mine.match_id) & (career.bowling.team == me) & (career.bowling.balls >= 12)].player)
        assert len(set(names) & bowled) >= x["shape"]["bowlers"] or len(bowled) < x["shape"]["bowlers"]
        # (an opener who keeps wicket is said to do both)
        assert all(r["role"].startswith("opener") for r in x["xi"][:2]) and x["openers"] == names[:2]
        assert sum("keeps wicket" in r["role"] for r in x["xi"]) <= 1
        assert {n["player"] for n in x["new_ball"]} <= set(names) and len(x["new_ball"]) <= 2


def test_who_to_bowl_at_whom_needs_two_dismissals_or_says_the_position(career):
    ids, m = _sec(career, "Tests")
    k = MP.key_players(career, ids, "Australia")
    mine = list(MP.current_side(career, ids, "South Africa").player)
    for x in MP.bowl_at(career, ids, "South Africa", "Australia", list(k["top"].player), mine):
        assert x["bowler"] in mine
        if x["why"].startswith("has got them out"):
            b = career.batting
            n = int((b.out & (b.player == x["batter"]) & (b.bowler == x["bowler"]) & (b.how_out != "run out")).sum())
            assert n >= 2 and f"out {often(n)} in " in x["why"] and re.search(r"\(usual \d+\.\d\)$", x["why"]) and x["got"]
        else:
            assert "takes the most wickets of nos." in x["why"]


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons, where the same players meet often."""
    import longcareer as LC
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


@pytest.mark.parametrize("sec,fmt", [("Internationals", "ODIs"), ("Internationals", "Tests"), ("Indian Premier League", ""), ("Ranji Trophy", "")])
def test_who_got_whom_out_says_how_often_it_would_usually_be_and_if_its_real(two, sec, fmt):
    """Round 9, B3 (found missing here on 23 December): every line of the match plan that says a bowler has got a batter out says in how many
    meetings and how often would be usual for the two, with its mark; each counted again from the cards."""
    m = two.matches[two.matches.section == (fmt or sec)]
    me, opp = m.groupby(["home", "away"]).size().sort_values().index[-1]      # (the two who met most)
    d = PP.page(two, dict(section=sec, format=fmt, mine=me, opp=opp), [me], [me], [])
    ideas = {g["title"]: g for g in d["body"]["ideas"]["groups"]}
    lines = [(x, k) for x, k in zip(d["head"]["plan"], d["head"]["plan_lucks"], strict=True)]
    for title in {"Who gets whom out (every match they've met)", "Who to bowl at whom"} & set(ideas):
        lines += list(zip(ideas[title]["lines"], ideas[title]["lucks"], strict=True))
    b, w, seen = two.batting[two.batting.did_bat], two.bowling[two.bowling.balls > 0], 0
    for text, mark in lines:
        x = re.search(r"^(.+?):?(?:\*\*)? has got (.+?) out (never|once|twice|\d+ times) in (\d+) meetings? \(usual (\d+\.\d)\)", text)
        if not x:
            assert mark is None and "has got" not in text, text
            continue
        seen += 1
        bowler, batter = re.sub(r"^(?:Your |\*\*Watch out for |\*\*Your weapon: )", "", x.group(1)).strip("*: "), x.group(2)
        if batter == "them":                      # ("W Sundar at Y Dalal: has got them out twice…")
            bowler, batter = bowler.split(" at ")
        met = b[b.player == batter].merge(w[w.player == bowler][["match_id", "innings_no"]], on=["match_id", "innings_no"])
        assert int(x.group(4)) == len(met), text
        assert x.group(3) == often(int((met.out & (met.bowler == bowler) & (met.how_out != "run out")).sum())), text
        assert mark["state"] in ("real", "luck", "early") and (mark["state"] == "early") == (len(met) < 8), (text, mark)
    assert seen >= 3, lines


@pytest.mark.parametrize("team", ["Gujarat Titans", "", "Australia"])
def test_a_team_named_alone_opens_its_own_next_match(two, team):
    """Found on 23 December: "?mine=England" opened the side playing next in the schedule instead. A team named without a competition: its own next
    match, or its latest game."""
    team = team or two.matches[two.matches.section == "Ranji Trophy"].home.iloc[0]
    d = PP.page(two, dict(mine=team), ["India", team], ["India"], [])
    m = two.matches[(two.matches.home == team) | (two.matches.away == team)].sort_values("date").iloc[-1]
    assert (d["mine"], d["section"]) == (team, "Internationals" if m.section in ("Tests", "ODIs", "T20Is") else m.section)
    assert d["opp"] == (m.away if m.home == team else m.home)


@pytest.mark.parametrize("sec,fmt", [("Internationals", "Tests"), ("Internationals", "ODIs"), ("Internationals", "T20Is"),
                                     ("Indian Premier League", ""), ("T20 Blast", ""), ("Ranji Trophy", "")])
def test_the_match_plan_tab_is_first_and_every_part_is_there(career, sec, fmt):
    m = career.matches[career.matches.section == (fmt or sec)].sort_values("date")
    me, opp = m.home.iloc[-1], m.away.iloc[-1]
    d = PP.page(career, dict(section=sec, format=fmt, mine=me, opp=opp), [me], [me], [])
    assert d["tabs"][0] == d["tab"] == "Match plan"
    b = d["body"]
    assert b["missing"] == {}, b["missing"]
    for k in ("toss", "scores", "key_batters", "their_totals", "venue_avg", "best_worst", "prove", "h2h_short", "ideas", "suggested"):
        assert b.get(k) is not None, k
    for k in ("toss", "venue_avg", "their_totals"):
        assert set(b[k]["venues"]) >= {"Home", "Away", "Neutral"}
    # no fielding anywhere on the new site
    import json
    text = json.dumps(b)
    assert "ct/st" not in text and "catches" not in text.lower()
    # the parts that used to sit above the tabs are still worked out for it (nothing lost)
    for k in ("form", "predicted", "aim", "plan", "reach"):
        assert k in d["head"]
    # without your team: their side of the plan still shows, yours says to pick your team
    d = PP.page(career, dict(section=sec, format=fmt, mine="—", opp=opp), [me], [me], [])
    assert d["body"]["missing"] == {}
    assert "Pick your team" in d["body"]["toss"]["none"]


def test_a_weak_spot_is_never_the_tail_anywhere(career):
    """15 December, the owner ("weakest spot 7th, seriously? so low; 1-6th; make this logic everywhere it is used"): a
    weak stand is one of the 1st to 6th wickets, in the engine and so in every place that names one: About them's
    chart, the game plan, your own weak spots in the match plan."""
    from ccstats import preview as PV
    from server import matchplanpage as MPP
    for sec in career.matches.section.unique():
        ids, m = _sec(career, sec)
        for team in sorted(set(m.home) | set(m.away)):
            ws = PV.weak_spot(career, ids, team)
            assert ws.empty or ws.wicket.max() <= 6, (sec, team)
            other = m[(m.home == team) | (m.away == team)]
            opp = next((t for t in set(other.home) | set(other.away) if t != team), None)
            if opp is None:
                continue
            lines = PV.game_plan(career, ids, team, opp) + MPP.weak_spots(career, ids, team)
            for line in lines:
                for n in re.findall(r"(\d+)(?:st|nd|rd|th) wicket(?: stand|\.)", line):   # a weak stand named
                    assert int(n) <= 6, line
    d = PP.page(career, dict(section="Internationals", format="Tests", mine="South Africa", opp="Australia", tab="About them"),
                ["South Africa"], ["South Africa"], [])
    rows = d["body"]["weak_spot"]["rows"] if d["body"].get("weak_spot") else []
    assert all(int(r["label"].split()[0][:-2]) <= 6 for r in rows)


def test_how_the_plan_went_judges_the_plan_made_before_the_match(career):
    """15 December: after a match, the match plan as it would have looked before it (from the competition's earlier
    games only) against what happened; on the match page for your teams and in the Inbox."""
    from ccstats import aim as AIM
    from ccstats import depth as DP
    from server import matchpage
    fits = {}
    fit_for = lambda n: fits.setdefault(n, AIM.model(career, n))   # noqa: E731
    seen = 0
    for sec in ("ODIs", "Indian Premier League", "Tests"):
        ids, m = _sec(career, sec)
        r = m.sort_values("date").iloc[-1]
        pv = MP.plan_review(career, r.match_id, r.home, fit_for)
        if pv is None:
            continue
        seen += 1
        before = m[m.date < r.date]
        # the plan is the one made before: the same calls as worked out from the earlier games alone
        t = MP.toss(career, list(before.match_id), r.home, r.away)[pv["venue"]]
        toss = next(p for p in pv["points"] if p["what"] == "Toss")
        assert toss["said"].startswith("Too early" if t["early"] else {"bat": "Bat first", "bowl": "Bowl first", "either": "Either"}[t["call"]])
        first = career.innings[(career.innings.match_id == r.match_id) & (career.innings.innings_no == 1)].runs.iloc[0]
        for p in pv["points"]:
            assert p["mark"] in ("✓", "✗", "·")
            if p["what"] in ("Score to make", "Total to keep them to"):
                assert f"made {first}." in p["went"]
        assert pv["judged"] == sum(p["mark"] != "·" for p in pv["points"])
        assert pv["hits"] == sum(p["mark"] == "✓" for p in pv["points"])
        page = matchpage.page(career, r.match_id, [r.home], {})
        assert [x["team"] for x in page["plans"]] == [r.home]
        assert matchpage.page(career, r.match_id, ["Nobody"], {})["plans"] == []
    assert seen >= 2
    # never before a side's first game here, nor for a side not in the match
    m = career.matches.sort_values("date")
    assert MP.plan_review(career, m.match_id.iloc[0], m.home.iloc[0]) is None
    assert MP.plan_review(career, m.match_id.iloc[-1], "Nobody") is None
    msgs = [x for x in DP.inbox(career, "India", fit_for=fit_for) if x["kind"] == "plan"]
    assert msgs and all(x["match"] and x["title"].startswith("How the plan went v ") for x in msgs)
    # the message says which calls worked and which didn't (18 December), as the match's review marks them
    for x in msgs:
        pv = MP.plan_review(career, x["match"], "India", fit_for)
        bad = [p["what"] for p in pv["points"] if p["mark"] == "✗"]
        good = [p["what"] for p in pv["points"] if p["mark"] == "✓"]
        assert ("Didn't work: " in x["body"]) == bool(bad) and ("Worked: " in x["body"]) == bool(good)
        for w in set(bad):
            n = bad.count(w)
            assert (f"{w} ×{n}" if n > 1 else w) in x["body"].split("Didn't work: ")[1].split(".")[0]
        assert x["body"].startswith(pv["line"])


def test_selection_alert_before_the_next_series(career):
    """15 December: before your next series (your schedule, or the rest of one under way), an Inbox message with the
    suggested XI, in and out against your last XI, the openers and new ball, and their batters to get early."""
    from server import matchplanpage as MPP
    from ccstats import fixtures as FX
    up = FX.upcoming(career, [], ("India",))
    msgs = MPP.selection_messages(career, [], "India")
    if up.empty:
        assert msgs == []
        return
    (x,) = msgs
    assert x["kind"] == "selection" and x["title"].startswith("Before ") and x["team"] == "India"
    sec = "ODIs" if up.iloc[0]["format"] == "ODI" else x["section"]
    ids, m = _sec(career, sec)
    xi = MP.suggested_xi(career, ids, "India")
    assert "Suggested XI: " + ", ".join(r["player"] for r in xi["xi"]) + "." in x["body"]
    last = m[(m.home == "India") | (m.away == "India")].sort_values(["date", "match_id"]).match_id.iloc[-1]
    played = set(career.batting[(career.batting.match_id == last) & (career.batting.team == "India")].player)
    for p in sorted(played - {r["player"] for r in xi["xi"]}):
        assert p in x["body"].split("out ")[1]
    # the same message keeps its id from one look to the next (read and removed stay so)
    assert MPP.selection_messages(career, [], "India")[0]["id"] == x["id"]


def test_season_projections_are_your_players_on_pace(career):
    """15 December: My team → Season projections, your players' runs and wickets with the matches still to come (Leaders' on-pace
    figures, your side only), only while the season is under way (or the schedule has more of it: 23 December)."""
    from ccstats import extras as E
    from server import myteam
    for sec in career.matches.section.unique():
        m = career.matches[career.matches.section == sec]
        team = m.home.value_counts().index[0]
        b = myteam.section_block(career, team, sec, {}, [])
        assert "projections" not in b["missing"], b["missing"]
        info = E.season_in_progress(career, sec)
        if info is None:
            assert b["projections"] is None
            continue
        pace = E.on_pace(career, sec)
        pace = pace[pace.team == team]
        want = [(r.player, r.what, int(r.projected)) for w in ("runs", "wickets") for r in pace[pace.what == w].head(5).itertuples()]
        if not want:
            assert b["projections"] is None
            continue
        assert [(r["player"], r["what"], r["projected"]) for r in b["projections"]["rows"]] == want
        assert "if it's as many as last season" in b["projections"]["left"]


def test_sides_with_little_cricket_never_break_the_plan_or_the_squad(career):
    """Found on the owner's save (16 December): "How the plan went" failed when the other side had nobody who had batted
    there yet (an empty table without its columns), and the Squad tab's innings by innings failed when some players
    had a best innings and others not (a missing one held as NaN). The whole kind: every side in every competition, the
    plan, the review of every match and the Squad tables, nothing missing."""
    from server import teampage as TPG
    empty = MP.batters(career, [], "Nobody")
    assert list(empty.columns) == MP.BAT_COLS and list(MP.bowlers(career, [], "Nobody").columns) == MP.BOWL_COLS
    k = MP.key_players(career, [], "Nobody")
    assert k["key"].empty and list(k["key"].player) == []
    for sec in career.matches.section.unique():
        ids, m = _sec(career, sec)
        for team in sorted(set(m.home) | set(m.away)):
            t = TPG.squad_tab(career, sec, "All seasons", team, "all")
            assert not t["missing"], (sec, team, t["missing"])
        for r in m.sort_values("date").itertuples():
            for side in (r.home, r.away):
                MP.plan_review(career, r.match_id, side)     # never fails, whatever the sides have played


def _fits(career):
    from ccstats import aim as AIM
    fits = {}
    return lambda n: fits.setdefault(n, AIM.model(career, n))


def test_every_call_that_failed_says_how_to_do_better_and_judges_fairly(career):
    """The owner, 18 December: "make it like I can click and find which plans worked and which failed and how can I
    improve it". Every review of every side in every competition: a call that failed (their batters, the score, the
    total, the players who had to prove themselves) always carries a tip, and no other call does (but the toss when
    the side went against the plan and lost: next time, the plan's call). The whole kind of
    the unfair judgement found on the owner's save (a two-innings batter judged failed for one big innings even when
    the other was a duck, and never got unless both innings were): every batter is judged on the whole match against
    the bar for each innings, and a low score not out is never a failure."""
    fit_for = _fits(career)
    tipped = {"Score to make", "Total to keep them to", "Their key batters", "Their weakest batters", "Had to prove themselves"}
    seen = {"✗": 0, "multi": 0}
    for sec in career.matches.section.unique():
        ids, m = _sec(career, sec)
        for r in m.sort_values("date").tail(12).itertuples():
            for side in (r.home, r.away):
                pv = MP.plan_review(career, r.match_id, side, fit_for)
                if not pv:
                    continue
                kind = MP.KIND.get(r.format, "t20")
                bar = MP.EARLY[kind]
                b = career.batting[(career.batting.match_id == r.match_id) & career.batting.did_bat]
                for p in pv["points"]:
                    if p["mark"] == "✗" and p["what"] in tipped:
                        assert p["tip"], p
                        seen["✗"] += 1
                    if p["mark"] != "✗":     # the one other tip: the toss went against the plan and the game was lost
                        assert not p["tip"] or (p["what"] == "Toss" and "not as the plan said" in p["went"]
                                                and pv["result"] == "lost"), p
                    if p["what"] in ("Their key batters", "Their weakest batters") and p["mark"] != "·":
                        name = p["said"][len("Get "):-len(" early.")]
                        x = b[b.player == name]
                        n, runs = len(x), int(x.runs.sum())
                        want = "✓" if x.out.all() and runs < bar * n else "✗" if runs >= 2 * bar * n else "·"
                        assert p["mark"] == want, (p, list(x.runs), list(x.out))
                        seen["multi"] += n > 1
                    if p["what"] == "Had to prove themselves" and p["mark"] == "✗":
                        x = b[b.player == p["said"].rstrip(".")]
                        assert x.empty or bool((x.out & (x.runs < bar)).any()), p    # never for low scores not out
    assert seen["✗"] and seen["multi"]


def test_how_your_plans_have_gone_counts_every_call_of_the_last_games(career):
    """The Opponent preview's "How your plans have gone": the side's last five games here, newest first, each game's
    calls as its review marks them; the record by kind is the sum of those; the things to change are one tip per kind
    that failed, the kinds failing most first, each naming its game."""
    fit_for = _fits(career)
    seen = 0
    for sec in career.matches.section.unique():
        ids, m = _sec(career, sec)
        team = m.home.value_counts().index[0]
        r = MP.plans_record(career, ids, team, fit_for)
        if r is None:
            continue
        seen += 1
        mine = m[((m.home == team) | (m.away == team)) & (m.result_type != "no result")].sort_values(["date", "match_id"])
        assert 0 < len(r["games"]) <= MP.PLAN_RECORD_GAMES
        assert [g["match_id"] for g in r["games"]] == [x for x in mine.match_id.iloc[::-1].head(MP.PLAN_RECORD_GAMES)
                                                       if (MP.plan_review(career, x, team, fit_for) or {}).get("judged")]
        count = {}
        for g in r["games"]:
            pv = MP.plan_review(career, g["match_id"], team, fit_for)
            assert (g["hits"], g["judged"]) == (pv["hits"], pv["judged"])
            assert g["worked"] == [p["what"] for p in pv["points"] if p["mark"] == "✓"]
            assert g["failed"] == [p["what"] for p in pv["points"] if p["mark"] == "✗"]
            for p in pv["points"]:
                if p["what"] in MP.PLAN_KINDS and p["mark"] != "·":
                    count.setdefault(p["what"], [0, 0])[p["mark"] == "✗"] += 1
        assert {k["what"]: [k["worked"], k["failed"]] for k in r["kinds"]} == count
        assert [k["what"] for k in r["kinds"]] == [k for k in MP.PLAN_KINDS if k in count]
        kinds = [t["what"] for t in r["tips"]]
        assert len(kinds) == len(set(kinds)) <= MP.PLAN_TIPS
        order = {k["what"]: k["worked"] - k["failed"] for k in r["kinds"]}
        assert [order[k] for k in kinds] == sorted(order[k] for k in kinds)
        for t in r["tips"]:
            assert t["tip"] and t["when"].startswith("v ") and count[t["what"]][1] > 0
        for w in r["weakest"]:
            assert count[w["what"]][1] > count[w["what"]][0]
            assert (w["failed"], w["of"], w["advice"]) == (count[w["what"]][1], sum(count[w["what"]]), MP.PLAN_ADVICE[w["what"]])
    assert seen
    assert MP.plans_record(career, [], "Nobody") is None
    assert set(MP.PLAN_ADVICE) == set(MP.PLAN_KINDS)    # every kind of call has its advice


def test_the_preview_shows_how_your_plans_have_gone_for_your_side_only(career):
    """Opponent preview → Match plan: "How your plans have gone" is the record of the side picked as yours, in one
    format; none without a side of yours or with formats combined."""
    from server import matchplanpage as MPP
    from server.cache import aim_fits
    ids, m = _sec(career, "ODIs")
    me = m.home.value_counts().index[0]
    opp = next(t for t in m.away.value_counts().index if t != me)
    out = MPP.match_plan(career, ids, me, opp, "", None, None)
    assert out["plans_record"] == MP.plans_record(career, ids, me, aim_fits(career))
    assert out["plans_record"] and out["plans_record"]["games"]
    assert MPP.match_plan(career, ids, "", opp, "", None, None)["plans_record"] is None
    both = list(career.matches[career.matches.section.isin(["ODIs", "Tests"])].match_id)
    assert MPP.match_plan(career, both, me, opp, "", None, None)["plans_record"] is None


def test_a_look_back_at_a_plan_knows_nothing_of_what_came_after():
    """25 December (deep check 13): "had to prove themselves" in a past match was judged on today's series marks and today's jobs, so it named other players than the
    plan had (in 7 of 12 matches looked back at). The plan of every past match is the same from the career as its cards up to that day make it."""
    from ccstats.loader import Career
    import longcareer as LC
    c = Career.build("Whole", [(n, t.encode()) for n, t in LC.generate(seasons=1)])
    m = c.matches.sort_values(["date", "match_id"])
    m = m[(m.section == m.section.value_counts().index[0]) & (m.result_type != "no result")]
    n = 0
    for r in m.iloc[[len(m) // 3, len(m) // 2, 2 * len(m) // 3]].itertuples():
        keep = set(c.matches.source[c.matches.date <= r.date])
        then = Career.build("Then", [], c.fixes, existing={s: t for s, t in c.texts.items() if s in keep})
        for team in (r.home, r.away):
            a = MP._plan_review(c, r.match_id, team)
            assert a == MP._plan_review(then, r.match_id, team), (r.section, r.date, team)
            n += a is not None
    assert n >= 4

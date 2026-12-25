"""Every scorecard checks itself (your pick of 14 November): besides the sums (runs and extras to the total, bowlers'
overs and wickets, dismissals), the fall of wickets (numbered in order, never going down, never above the total) and the
result against the scores (a win by wickets, an innings win, a tie). Each check is shown catching a broken card."""

import copy

import pytest

from pathlib import Path

from ccstats.parser import Innings, Match, parse_result, parse_scorecard, validate_match

# every test scorecard (the odd ones too: declarations, rain, super overs, odd names), not the two junk files
HERE = Path(__file__).parent
FILES = sorted(f for d in HERE.glob("fixtures*") if d.is_dir() for f in d.glob("*.txt"))


@pytest.fixture(scope="module")
def cards():
    out = []
    for f in FILES:
        try:
            m = parse_scorecard(f.read_text(errors="replace"), f.name)
        except Exception:  # noqa: BLE001 - the junk files on purpose
            continue
        if m.innings:
            out.append(m)
    return out


def _find(cards, test):
    m = next((m for m in cards if test(m)), None)
    if m is None:
        pytest.skip("no scorecard of that kind in the test set")
    return copy.deepcopy(m)


def test_every_test_scorecard_is_clean(cards):
    assert {m.source: validate_match(m) for m in cards if validate_match(m)} == {}


def test_fall_of_wickets_out_of_order_is_caught(cards):
    m = _find(cards, lambda m: any(len(i.fow) >= 3 for i in m.innings))
    inn = next(i for i in m.innings if len(i.fow) >= 3)
    inn.fow[0], inn.fow[1] = (inn.fow[1][0], inn.fow[0][1]), (inn.fow[0][0], inn.fow[1][1])   # numbered 2, 1, 3...
    assert any("not numbered 1, 2, 3" in p for p in validate_match(m))


def test_fall_of_wickets_going_down_is_caught(cards):
    m = _find(cards, lambda m: any(len(i.fow) >= 2 and i.fow[1][1] > i.fow[0][1] for i in m.innings))
    inn = next(i for i in m.innings if len(i.fow) >= 2 and i.fow[1][1] > i.fow[0][1])
    inn.fow[1] = (inn.fow[1][0], inn.fow[0][1] - 1)
    assert any("goes down" in p for p in validate_match(m))


def test_a_wicket_above_the_total_is_caught(cards):
    m = _find(cards, lambda m: any(i.fow for i in m.innings))
    inn = next(i for i in m.innings if i.fow)
    inn.fow[-1] = (inn.fow[-1][0], inn.total + 1)
    assert any("above the innings total" in p for p in validate_match(m))


def test_a_wicket_margin_the_chase_doesnt_give_is_caught(cards):
    m = _find(cards, lambda m: m.result_type == "win" and m.margin_wickets is not None and m.innings
              and m.innings[-1].team == m.winner and "dls" not in m.result.lower())
    m.margin_wickets = (m.margin_wickets % 9) + 1 if m.margin_wickets != 10 - m.innings[-1].wickets else (10 - m.innings[-1].wickets) % 10 + 1
    if m.margin_wickets == 10 - m.innings[-1].wickets:
        m.margin_wickets = 10 - m.innings[-1].wickets - 1
    assert any("lost" in p and "in the chase" in p for p in validate_match(m))


def test_wickets_win_by_the_side_batting_first_is_caught(cards):
    m = _find(cards, lambda m: m.result_type == "win" and m.margin_wickets is not None and len(m.innings) >= 2
              and m.innings[-1].team == m.winner)
    m.winner = m.innings[0].team if m.innings[0].team != m.winner else m.innings[-2].team
    assert any("batted last" in p for p in validate_match(m))


def test_innings_win_margin_is_checked():
    """No innings win among the test scorecards, so one made by hand: 300 against 100 and 120 is an innings and 80."""
    def card(margin):
        m = Match("hand-made", "hand-made", team1="Kent", team2="Essex", result=f"Kent won by an innings and {margin} runs")
        m.innings = [Innings("Kent", 1, 1, total=300), Innings("Essex", 2, 1, total=100), Innings("Essex", 3, 2, total=120)]
        # the result line read the way the site reads every card (setting the margin by hand once hid that innings
        # wins lost their margin when read)
        r = parse_result(m.result, ["Kent", "Essex"])
        m.result_type, m.winner, m.margin_runs, m.innings_win = r["result_type"], r["winner"], r["margin_runs"], r["innings_win"]
        assert (m.margin_runs, m.innings_win) == (margin, True)
        return [p for p in validate_match(m) if "won by an innings" in p]
    assert card(80) == []
    assert card(87) == ["Kent won by an innings and 87 runs but the totals differ by 80"]


def test_an_innings_win_keeps_its_margin_when_read():
    """A real card with its result line made an innings win: the margin is read, and shown in words."""
    src = Path(__file__).parent / "fixtures" / "19_aug_2026-eng_v_pak_1st_tst.txt"
    text = src.read_text(errors="replace")
    m0 = parse_scorecard(text, src.name)
    m = parse_scorecard(text.replace(m0.result, "England won by an innings and 1 run"), src.name)
    assert (m.winner, m.margin_runs, m.innings_win) == ("England", 1, True)
    assert parse_result("India won by an innings and 102 runs", ["India", "Kent"])["margin_runs"] == 102


def test_a_tie_with_different_scores_is_caught(cards):
    m = _find(cards, lambda m: m.result_type == "win" and len(m.innings) == 2 and "super" not in m.result.lower()
              and "dls" not in m.result.lower())
    m.result_type, m.result, m.winner = "tie", "Match tied", ""
    assert any("is a tie but the scores" in p for p in validate_match(m))


def test_a_rain_revised_chase_is_not_a_problem(cards):
    """One innings each, won by wickets below the other side's total: a target the rain revised, never flagged."""
    m = _find(cards, lambda m: m.result_type == "win" and m.margin_wickets is not None and len(m.innings) == 2
              and m.innings[-1].team == m.winner)
    m.innings[-1].total = m.innings[0].total - 5
    assert not any("don't pass" in p for p in validate_match(m))


# ------------------------------------------------------------------ impossible values (your pick of 14 November)
def _bat_card(cards):
    return _find(cards, lambda m: any(b.did_bat and b.balls > 0 for i in m.innings for b in i.batting))


def test_more_than_six_a_ball_is_caught(cards):
    m = _bat_card(cards)
    b = next(b for i in m.innings for b in i.batting if b.did_bat and b.balls > 0)
    b.runs = 6 * b.balls + 1
    assert any("more than 6 a ball" in p for p in validate_match(m))


def test_a_figure_below_zero_and_eleven_wickets_are_caught(cards):
    m = _bat_card(cards)
    m.innings[0].byes = -1
    assert any("below 0" in p for p in validate_match(m))
    m = _bat_card(cards)
    m.innings[0].wickets = 11
    assert any("11 wickets in one innings" in p for p in validate_match(m))


def test_maidens_and_dot_balls_past_the_balls_are_caught(cards):
    m = _find(cards, lambda m: any(w.maidens is not None for i in m.innings for w in i.bowling))
    w = next(w for i in m.innings for w in i.bowling if w.maidens is not None)
    w.maidens = w.balls // 6 + 1
    assert any("more maidens than overs" in p for p in validate_match(m))
    m = _find(cards, lambda m: any(w.dots is not None for i in m.innings for w in i.bowling))
    w = next(w for i in m.innings for w in i.bowling if w.dots is not None)
    w.dots = w.balls + 1
    assert any("more dot balls than balls" in p for p in validate_match(m))


@pytest.mark.parametrize("fmt,limit", [("T20", 24), ("ODI", 60), ("The Hundred", 20)])
def test_a_bowler_past_the_formats_limit_is_caught(cards, fmt, limit):
    from ccstats.loader import QUOTA
    m = _find(cards, lambda m: any(i.bowling for i in m.innings))
    for i in m.innings:   # every bowler within the limit first (a T20 card's 24 balls are past The Hundred's 20)
        for x in i.bowling:
            x.balls = min(x.balls, limit)
    w = next(w for i in m.innings for w in i.bowling)
    w.balls = limit
    assert not any("past the limit" in p for p in validate_match(m, QUOTA[fmt]))
    w.balls = limit + 1
    assert any(f"past the limit of {limit}" in p for p in validate_match(m, QUOTA[fmt]))


def test_the_checked_mark_on_each_match():
    """A clean scorecard shows "checked ✓" on its page and in the match finder; one whose sums don't add up shows
    which ones instead (and the finder marks it)."""
    import pandas as pd

    from ccstats.loader import Career
    from serverkit import FIXTURES
    from server import matchpage as MP
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES[:6]])
    mid = c.matches.match_id.iloc[0]
    d = MP.page(c, mid, [], {})
    assert d["checked"]["ok"] is True and d["checked"]["problems"] == [] and len(d["checked"]["checks"]) >= 6
    assert all(x["checked"] for x in MP.finder(c, "All sections")["matches"])
    c.problems = pd.DataFrame([dict(match_id=mid, source="x", problem="England innings 1: batting runs + extras do not add up to the total")])
    d = MP.page(c, mid, [], {})
    assert d["checked"]["ok"] is False and "do not add up" in d["checked"]["problems"][0]
    marks = {x["id"]: x["checked"] for x in MP.finder(c, "All sections")["matches"]}
    assert marks[mid] is False and sum(not v for v in marks.values()) == 1


def test_the_server_writes_its_problems_to_its_log(tmp_path, capsys):
    """Every problem the site notices also goes to the server's log (server.log beside the careers, and the console),
    so a check after a run can read it; the log is moved aside past its size limit, never growing for ever."""
    from server import problems as PR
    p = PR.Problems(tmp_path / "problems.json")
    p.add("part", "/api/team?team=X", "Couldn't be worked out (KeyError: 'X')", "Traceback...\nline 2", "My career")
    log = (tmp_path / "server.log").read_text(encoding="utf-8")
    assert "ERROR part | /api/team?team=X | Couldn't be worked out (KeyError: 'X') | career: My career" in log
    assert "    Traceback..." in log and "    line 2" in log
    assert "ERROR part | /api/team?team=X" in capsys.readouterr().err
    (tmp_path / "server.log").write_text("x" * (PR.LOG_MAX + 1), encoding="utf-8")
    p.add("request", "/api/x", "boom")
    assert (tmp_path / "server.log.1").exists() and "boom" in (tmp_path / "server.log").read_text(encoding="utf-8")


def test_an_innings_win_is_listed_as_one_never_as_a_win_by_runs():
    """With its margin now read, an innings win goes in the records' "Innings wins" and never in "Biggest wins by
    runs" (an innings and 102 runs isn't a 102-run win)."""
    from ccstats.loader import Career
    from ccstats.records import records
    from serverkit import FIXTURES
    c = Career.build("Innings win", [(f.name, f.read_bytes()) for f in FIXTURES])
    m = c.matches
    k = m[(m.result_type == "win") & m.margin_runs.notna()].index[0]
    m.loc[k, ["innings_win", "margin_runs"]] = [True, 999]
    rec = records(c, m.match_id)
    biggest = rec["Biggest wins by runs"]
    assert not biggest.astype(str).apply(lambda col: col.str.contains("999")).any().any()
    assert rec["Innings wins"].astype(str).apply(lambda col: col.str.contains("999")).any().any()


def test_a_wrong_margin_in_a_two_innings_match_is_caught_never_read_as_the_rain_rule(cards):
    """Found by the deep test's planted mistakes on the owner's cards: a two-innings match has no rain rule, so a
    margin by runs (or by an innings and runs) its totals don't give is a mistake on the card, listed as a problem; a
    one-innings game keeps it as a rain-rule result, said so."""
    from ccstats.parser import _check_margin
    m = _find(cards, lambda m: len(m.innings) > 2 and m.result_type == "win" and m.margin_runs is not None
              and not m.innings_win)
    assert validate_match(m) == [] and not m.margin_note
    for innings_win in (False, True):
        x = copy.deepcopy(m)
        if innings_win:   # the same card read as an innings win: the loser's two innings against the winner's one
            winner = x.winner
            x.innings = [i for i in x.innings if i.team != winner][:2] + [i for i in x.innings if i.team == winner][:1]
            agg_w = sum(i.total for i in x.innings if i.team == winner)
            agg_l = sum(i.total for i in x.innings if i.team != winner)
            x.innings_win, x.margin_runs = True, agg_w - agg_l
            assert not any("totals differ" in p or "more in all" in p for p in validate_match(x))     # right as it stands
        x.margin_runs += 30
        x.margin_note = ""
        _check_margin(x)
        assert not x.margin_note, "a two-innings match never gets a rain-rule margin"
        # (by the totals themselves: the side with fewer runs is never "ahead by -12", 25 December)
        assert any("but the totals differ by" in p or p.endswith(" more in all") or " more in all" in p for p in validate_match(x)), innings_win
    one = _find(cards, lambda m: len(m.innings) == 2 and m.result_type == "win" and m.margin_runs is not None)
    one.margin_runs += 30
    one.margin_note = ""
    _check_margin(one)
    assert one.margin_note.startswith("Rain-affected")


def test_the_check_after_new_matches_says_where_a_page_differs():
    # (9 December) a difference found by the check is noted with the first place it differs, so its cause can be found
    from server.quickcheck import first_difference, same_text
    a = same_text({"bat": {"form": {"best": "176 off 224", "rows": [1, 2]}}, "name": "X"})
    assert first_difference(a, a) == ""
    b = same_text({"bat": {"form": {"best": "175 off 224", "rows": [1, 2]}}, "name": "X"})
    assert first_difference(a, b) == '/bat/form/best: "176 off 224" (quick) v "175 off 224" (full redo)'
    c = same_text({"bat": {"form": {"best": "176 off 224", "rows": [1, 2, 3]}}, "name": "X"})
    assert first_difference(a, c) == "/bat/form/rows (length): 2 (quick) v 3 (full redo)"
    assert first_difference(a, same_text({"name": "X"})).startswith('/bat: {"form"')


def test_who_played_is_checked(cards):
    """25 December (deep check 20): a card that had lost one name in an innings was counted without a word: the player
    simply hadn't played. Eleven names in every innings, the same eleven when a side bats again, and nobody bowls who
    isn't one of them."""
    whole = _find(cards, lambda m: len(m.innings) == 4 and all(len(i.batting) == 11 for i in m.innings))
    assert validate_match(whole) == []
    m = copy.deepcopy(whole)
    lost = next(i for i in m.innings if not all(b.did_bat for b in i.batting))
    lost.batting.remove(next(b for b in lost.batting if not b.did_bat))
    assert any("10 players are named, not 11" in p for p in validate_match(m))
    m = copy.deepcopy(whole)
    again = next(i for i in m.innings if i.team_innings == 2)
    again.batting[0].player = "Z Nobody"
    assert any("not the same eleven" in p and "Z Nobody" in p for p in validate_match(m))
    m = copy.deepcopy(whole)
    m.innings[0].bowling[0].player = "Z Nobody"
    assert any("Z Nobody bowled but isn't in" in p for p in validate_match(m))


def test_what_no_card_of_the_game_ever_shows_is_caught(cards):
    """25 December (deep check 32, the owner's cards with one thing wrong each): these were counted without a word. None of the owner's 13,591
    innings breaks any of the rules they break."""
    def bad(change, want, which=lambda m: len(m.innings) == 2 and m.result_type == "win" and m.innings[1].wickets < 9 and all(w.dots is not None for i in m.innings for w in i.bowling)):
        m = copy.deepcopy(_find(cards, which))
        assert validate_match(m) == []
        change(m)
        assert any(want in p for p in validate_match(m)), (want, validate_match(m))
    at = lambda m: next(b for b in m.innings[1].batting if b.did_bat and b.balls > 8)      # noqa: E731
    bad(lambda m: setattr(at(m), "balls", at(m).balls + 60), "balls, more than the")
    bad(lambda m: [setattr(b, "balls", max(b.runs // 6 + 1, b.fours + b.sixes, b.balls - 12)) for b in m.innings[1].batting if b.did_bat], "faced only")
    bad(lambda m: m.innings[1].bowling.clear(), "no bowler is named")
    bad(lambda m: m.innings[1].batting.sort(key=lambda b: b.did_bat), "listed above one who did")
    bad(lambda m: [setattr(b, "not_out", True) for b in m.innings[1].batting if b.did_bat], "are not out at the end")
    bad(lambda m: setattr(max(m.innings[1].bowling, key=lambda w: w.balls - w.runs - w.wickets), "dots", 0), "balls weren't dots",
        lambda m: any(w.dots is not None and w.balls > w.runs + i.byes + i.leg_byes + w.wickets for i in m.innings[1:2] for w in i.bowling))
    bad(lambda m: setattr(m.innings[1], "team", "Atlantis"), "an innings is headed Atlantis")
    caught = lambda m: next(b for i in m.innings for b in i.batting if b.how_out == "caught" and b.fielder != b.bowler)      # noqa: E731
    bad(lambda m: [setattr(caught(m), "fielder_resolved", False), setattr(next(b for i in m.innings for b in i.batting if b.how_out == "caught" and not b.fielder_resolved), "fielder", "McDoneld")], "is nobody in")
    bad(lambda m: setattr(caught(m), "bowler", ""), "names no bowler")

    def boundaries_gone(m):
        b = max((b for i in m.innings for b in i.batting if b.did_bat), key=lambda b: (b.runs - 3 * b.balls + b.fours * 3 + b.sixes * 3, b.fours))
        b.fours, b.sixes, b.balls = 0, 0, b.runs // 6 + 1
    bad(boundaries_gone, "runs without boundaries off")


def _t20_text():
    for f in FILES:
        t = f.read_text(encoding="utf-8", errors="replace")
        try:
            m = parse_scorecard(t, f.name)
        except Exception:      # noqa: BLE001
            continue
        if len(m.innings) == 2 and m.result_type == "win" and len(m.innings[0].batting) == 11 and validate_match(m) == [] and len(m.team1) > 5 and len(m.team2) > 5:
            return t, m
    raise AssertionError("no such card")


def test_letters_nobody_can_see_change_nothing():
    """A nought byte or a zero-width space inside "England" made a side of its own of it, with eleven new players."""
    text, whole = _t20_text()
    lines = text.split("\n")
    hurt = "\n".join(x[:3] + c + x[3:] if x.strip() else x for x, c in zip(lines, ["\x00", "\u200b", "\u202e", "\ufeff", "\xad", "\x1f"] * len(lines)))
    assert hurt != text
    m = parse_scorecard(hurt, whole.source)
    assert (m.match_id, m.team1, m.team2, m.innings, m.result, validate_match(m)) == (whole.match_id, whole.team1, whole.team2, whole.innings, whole.result, [])


def test_a_side_spelt_two_ways_on_one_card_is_one_side():
    """25 December: "Welsh aolves" over one innings was a side of its own; its eleven players then split every real Welsh Wolves player in two, on
    every other card. The spelling most of the card has is the one used, everywhere on it, and the card says so."""
    text, whole = _t20_text()
    loser = whole.team2 if whole.winner == whole.team1 else whole.team1
    for side in (whole.winner, loser):
        wrong = side[:3] + "#" + side[4:]
        for nth in range(text.count(side)):                 # (each place it's printed, one at a time)
            at = -1
            for _ in range(nth + 1):
                at = text.index(side, at + 1)
            m = parse_scorecard(text[:at] + wrong + text[at + len(side):], whole.source)
            named = {m.team1, m.team2} | {i.team for i in m.innings} | {i.bowling_team for i in m.innings}
            assert named in ({whole.team1, whole.team2}, {wrong, whole.team1, whole.team2} - {side}), (side, nth, named)
            assert m.winner in named and any("printed" in x and wrong in x for x in m.corrections), (side, nth)
            if wrong in named:                              # (only when it's one against one: the career's other cards settle it)
                assert m.either and set(m.either) == {side, wrong}
            assert not [p for p in validate_match(m) if "headed" in p or "neither side" in p]


def test_a_missing_line_at_the_top_is_said():
    text, whole = _t20_text()
    lines = text.split("\n")
    head = [i for i, x in enumerate(lines) if x.strip() and not x.startswith("*")]
    gone = lambda k: parse_scorecard("\n".join(x for i, x in enumerate(lines) if i != head[k]), whole.source)      # noqa: E731
    assert any("two sides is missing" in p for p in validate_match(gone(0)))
    assert any("competition and the date is missing" in p for p in validate_match(gone(1)))
    rule = next(i for i, x in enumerate(lines) if x.startswith("Extras")) - 1
    assert lines[rule].startswith("---")
    moved = lines[: rule - 1] + [lines[rule], lines[rule - 1]] + lines[rule + 1:]          # (a batter's line below the one that closes the batting)
    assert any("below the line that closes the batting" in p for p in validate_match(parse_scorecard("\n".join(moved), whole.source)))
    first = next(k for k, i in enumerate(head) if "nnings" in lines[i])
    assert any("a line not understood" in p for p in validate_match(gone(first)))


@pytest.mark.parametrize("name, right", [("I Broad", True), ("R van der Merwe", True), ("H ur-Rehman", True), ("S v'ensburg", True), ("L P'n-White", True), ("S Khan (2)", True), ("R Céspedes", True), ("Kohli", True),
                                         ("I Broa#", False), ("e Topley", False), ("T S arkar", False), ("V N\ufffd\ufffdgidi", False), ("K\u540dapoor", False), ("M 3ates", False), ("", False)])
def test_what_can_be_a_players_name(name, right):
    """25 December (deep check 20): a damaged card with "I Broa#" on it was counted, a new player and all, without a word."""
    from ccstats.parser import a_name
    assert a_name(name) is right


def test_a_damaged_name_is_said_and_never_the_one_that_stays(cards):
    """A damaged "N�gidi" on one card, joined by itself with the whole name on another, used to give its spelling to both."""
    from ccstats import lookalike as LA
    m = _find(cards, lambda m: m.innings and m.innings[0].batting)
    m.innings[0].batting[0].player = "V N\ufffdgidi"
    assert any("isn't how the game prints a name" in p for p in validate_match(m))
    import pandas as pd
    d = pd.DataFrame([dict(player=p, team="Kerala", match_id=i, date=pd.Timestamp(f"2028-01-{i:02d}"), format="List A", runs=10, innings=1, wickets=0) for i, p in ((1, "V Ngidi"), (2, "V N\ufffdgidi"), (3, "V N\ufffdgidi"))])
    got = LA.pairs(d)
    assert got[["other", "keep"]].values.tolist() == [["V N\ufffdgidi", "V Ngidi"]]


@pytest.mark.parametrize("said, whole", [("won by 9 wickets", True), ("won by 1 wicket", True), ("won by 1 run", True), ("won by 14 runs (DLS)", True), ("won by an innings and 1 run", True), ("won by an innings and 24 runs", True),
                                         ("won on higher run-rate", True), ("won on more wickets left", True),
                                         ("won", False), ("won by", False), ("won by 9", False), ("won by 9 wick", False), ("won by 9 wicket", False), ("won by an innings and 24", False), ("won by an innings and 24 r", False)])
def test_a_result_cut_off_half_way_is_said(cards, said, whole):
    """A file cut short in its last lines ("Lancashire won by 9 wick") was counted as a win with half a margin, or none, without a word."""
    m = _find(cards, lambda m: m.result_type == "win" and not m.result_line)
    m.result = f"{m.winner} {said}"
    assert any("isn't whole" in p for p in validate_match(m)) is not whole


def test_nothing_in_the_code_is_named_twice():
    """25 December: a new pattern was given the name of one that was there already, and every drawn match was read as having no result. Nothing at the top of a file is named twice."""
    import ast
    from collections import Counter
    twice = []
    for f in [*(HERE.parent / "ccstats").glob("*.py"), *(HERE.parent / "server").glob("*.py"), *(HERE.parent / "tools" / "deepcheck").glob("*.py")]:
        n = Counter()
        for x in ast.parse(f.read_text(encoding="utf-8")).body:
            n.update([q.id for q in x.targets if isinstance(q, ast.Name)] if isinstance(x, ast.Assign) else [x.name] if isinstance(x, (ast.FunctionDef, ast.ClassDef)) else [])
        twice += [f"{f.name}: {k}" for k, v in n.items() if v > 1 and k != "_"]
    assert twice == []

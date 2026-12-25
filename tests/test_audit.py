"""End-to-end audit.

1. Round trip: every scorecard is rebuilt, line by line, from what the parser
   understood and compared with the original file.  Every name, dismissal,
   run, ball, four, six, extra, total, over, maiden/dot, economy, fall of
   wicket, result and man of the match has to come back exactly.
2. Results: every margin ("won by 7 wickets", "by 80 runs") must follow from
   the innings totals.
3. Hand-checked players: figures worked out by hand from the files.
"""

import re
from pathlib import Path

import pytest

from ccstats.loader import Career
from ccstats.parser import Match, parse_scorecard, validate_match
from ccstats.stats import Scope, player_tables

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def overs(balls):
    return f"{balls // 6}" if balls % 6 == 0 else f"{balls // 6}.{balls % 6}"


def cell(v):
    return str(v) if v else "-"


def rebuild(m: Match) -> list[str]:
    """Write the scorecard back out from the parsed data."""
    d = m.date
    title = m.title
    lines = [f"{m.team1} v {m.team2}", f"{title} - {d.day} {MONTHS[d.month - 1]} {d.year}"]
    for inn in sorted(m.innings, key=lambda i: i.listed):  # file order, not batting order
        lines.append(f"{inn.team} - {'1st' if inn.team_innings == 1 else '2nd'} Innings R B 4s 6s")
        for b in inn.batting:
            if b.did_bat or b.how_out not in ("dnb",):
                lines.append(f"{b.player} {b.dismissal} {b.runs} {b.balls} {cell(b.fours)} {cell(b.sixes)}")
            else:
                lines.append(b.player)
        parts = [f"{k}{v}" for k, v in (("nb", inn.no_balls), ("w", inn.wides), ("b", inn.byes), ("lb", inn.leg_byes)) if v]
        lines.append(f"Extras: ({','.join(parts)}) {inn.extras}" if parts else f"Extras: {inn.extras}")
        wk = "all out" if inn.all_out else f"{inn.wickets} wkts"
        unit = f"{inn.balls} balls" if inn.counted_in_balls else f"{overs(inn.balls)} overs"
        lines.append(f"TOTAL: ({wk}, {unit}) {inn.total}")
        first = "B" if inn.counted_in_balls else "O"
        second = "D" if any(w.dots is not None for w in inn.bowling) else "M"
        lines.append(f"{first} {second} R W Econ")
        for w in inn.bowling:
            # economy is compared separately (see _econ_ok): the game's own printed figure
            # is sometimes cut and sometimes rounded; The Hundred shows runs per 5 balls
            econ = f"ECON:{w.runs / w.balls * (5 if inn.counted_in_balls else 6):.6f}"
            amount = w.balls if inn.counted_in_balls else overs(w.balls)
            lines.append(f"{w.player} {amount} {w.dots if second == 'D' else w.maidens} {w.runs} {w.wickets} {econ}")
        lines.append("Fall of Wickets:")
        fow = [f"{wk}-{sc}" for wk, sc in inn.fow]
        for i in range(0, len(fow), 5):
            lines.append(" ".join(fow[i:i + 5]))
    lines.append(m.result)
    lines.append(f"Man of the match: {m.player_of_match}")
    return lines


def original(path: Path) -> list[str]:
    out = []
    for line in path.read_text().splitlines():
        s = re.sub(r"\s+", " ", line).strip()
        if not s or set(s) <= set("*- "):
            continue
        out.append(s)
    return out


def _econ_ok(mine: str, theirs: str) -> bool:
    """Same line apart from the printed economy, which may differ from the exact value by up to 0.01."""
    if " ECON:" not in mine:
        return mine == theirs
    a, b = mine.rsplit(" ", 1), theirs.rsplit(" ", 1)
    try:
        return a[0] == b[0] and abs(float(a[1][5:]) - float(b[1])) <= 0.0101
    except ValueError:
        return False


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_every_line_of_every_scorecard_is_understood(path):
    m = parse_scorecard(path.read_text(), path.name)
    mine, theirs = rebuild(m), original(path)
    assert len(mine) == len(theirs)
    bad = [(x, y) for x, y in zip(mine, theirs) if not _econ_ok(x, y)]
    assert bad == []


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_result_margins_follow_from_the_scores(path):
    m = parse_scorecard(path.read_text(), path.name)
    if m.result_type != "win" or (m.margin_runs is None and m.margin_wickets is None):
        return
    agg = {}
    for inn in m.innings:
        agg[inn.team] = agg.get(inn.team, 0) + inn.total
    loser = m.team2 if m.winner == m.team1 else m.team1
    last = m.innings[-1]
    if m.margin_wickets is not None:
        assert last.team == m.winner  # won by wickets = won batting last
        assert m.margin_wickets == 10 - last.wickets
        assert agg[m.winner] > agg[loser]
    elif m.margin_note.startswith("Rain-affected"):
        # the rain rule decided it: the side batting second had its innings cut (fewer overs per bowler than a full
        # innings allows, or it stopped short of its balls without being bowled out); the printed margin stands
        chase = m.innings[-1]
        per_bowler = 60 if max(i.balls for i in m.innings) > 120 else 24  # 10 overs in a one-day game, 4 in a T20
        cut = max(b.balls for b in chase.bowling) < per_bowler or not chase.all_out
        assert chase.team == loser and cut
        assert m.margin_runs > 0
    else:
        assert agg[m.winner] - agg[loser] == m.margin_runs


@pytest.fixture(scope="module")
def career():
    return Career.build("audit", [(p.name, p.read_bytes()) for p in FIXTURES])


def test_hand_checked_test_batter(career):
    # J Bethell in the three England v Pakistan Tests: 3 & 119, 28 & dnb, 96 & 8*
    bat, _, _, _ = player_tables(career, Scope(sections=["Tests"]))
    b = bat.set_index("player").loc["J Bethell"]
    assert (b.matches, b.innings, b.not_outs, b.runs, b.balls, b.hundreds, b.fifties, b.fours, b.sixes) == \
        (3, 5, 1, 254, 401, 1, 1, 29, 1)
    assert b.high_score_text == "119" and b.average == 63.5 and round(b.strike_rate, 2) == 63.34


def test_hand_checked_test_bowler(career):
    # J Archer: 8-1-19-3, 11.3-1-22-1, 24-6-73-6, 12-0-41-1, 9-1-47-2, 18.5-4-48-2
    _, bowl, _, _ = player_tables(career, Scope(sections=["Tests"]))
    w = bowl.set_index("player").loc["J Archer"]
    assert (w.innings, w.balls, w.runs, w.wickets, w.maidens, w.best, w.best_match, w.hauls, w.five_fors) == \
        (6, 500, 250, 15, 13, "6/73", "7/114", 1, 1)
    assert round(w.average, 2) == 16.67 and round(w.economy, 2) == 3.0 and round(w.strike_rate, 2) == 33.33


def test_hand_checked_hundred_bowler(career):
    # The Hundred counts balls: R Ahmed bowled 12 balls for 19 in Birmingham Phoenix v Welsh Fire
    _, bowl, _, _ = player_tables(career, Scope(sections=["The Hundred"]))
    w = bowl.set_index("player").loc["R Ahmed"]
    assert (w.balls, w.runs, w.wickets, w.dots) == (12, 19, 0, 3)


def test_hand_checked_team_record(career):
    m = career.matches
    eng = m[(m.section == "Tests") & ((m.home == "England") | (m.away == "England"))]
    assert len(eng) == 3 and (eng.winner == "England").all()
    assert eng.series_id.nunique() == 1  # one 3-match series, England won 3-0


def test_follow_on_is_put_in_batting_order():
    """3rd Test: England 347, Pakistan 123 and (following on) 282, England 59/6 won by 4 wickets.
    The file lists England's second innings before Pakistan's."""
    path = Path(__file__).parent / "fixtures" / "9_sep_2026-eng_v_pak_3rd_tst.txt"
    m = parse_scorecard(path.read_text(), path.name)
    assert [(i.team, i.total) for i in m.innings] == [("England", 347), ("Pakistan", 123), ("Pakistan", 282), ("England", 59)]
    assert m.innings[2].follow_on and [i.number for i in m.innings] == [1, 2, 3, 4]


def test_follow_on_chase_is_not_a_declaration(career):
    inn = career.innings.merge(career.matches[["match_id", "source"]])
    chase = inn[(inn.source == "9_sep_2026-eng_v_pak_3rd_tst.txt") & (inn.team == "England") & (inn.team_innings == 2)].iloc[0]
    assert chase.innings_no == 4 and not chase.declared


def _drawn_follow_on(england_second: str = "55") -> str:
    """The 3rd Test made into a draw: Pakistan follow on and declare at 282/9 (M Abbas doesn't bat), and England's
    second innings ends 55/6 (J Archer 2*), short of the 59 they needed; with "59" England's 59/6 stays as printed."""
    t = (Path(__file__).parent / "fixtures" / "9_sep_2026-eng_v_pak_3rd_tst.txt").read_text()
    swaps = [("M Abbas         c Brook b Archer          0    5    -   -", "M Abbas         "),
             ("TOTAL: (all out, 84.5 overs)              282", "TOTAL: (9 wkts, 84.5 overs)               282"),
             ("J Archer        18.5   4     48     2     2.55", "J Archer        18.5   4     48     1     2.55"),
             ("6-173  7-217  8-217  9-281  10-282", "6-173  7-217  8-217  9-281  "),
             ("England won by 4 wickets", "Match drawn")]
    if england_second == "55":
        swaps += [("J Archer        not out                   6    5    1   -",
                   "J Archer        not out                   2    3    -   -"),
                  ("TOTAL: (6 wkts, 18.2 overs)               59", "TOTAL: (6 wkts, 18.2 overs)               55"),
                  ("N Ali           2      0     10     1     5.00", "N Ali           2      0     6      1     3.00")]
    for a, b in swaps:
        assert t.count(a) == 1, a
        t = t.replace(a, b)
    return t


def test_a_drawn_follow_on_where_the_side_following_on_declared_is_put_in_batting_order():
    """England 347, Pakistan 123 and 282/9, England 55/6, drawn. Printed in team order, Pakistan would have batted
    last 405 against 402 and won, so they can't have: they followed on and declared, and England batted last and
    finished 4 short of the 59 they needed (found by the deep check, 19 December: eight such games on the owner's save
    were kept in the printed order, so the declaration and the fourth innings went to the wrong side)."""
    m = parse_scorecard(_drawn_follow_on(), "9_sep_2026-eng_v_pak_3rd_tst.txt")
    assert m.result_type == "draw" and not validate_match(m)
    assert [(i.team, i.total) for i in m.innings] == [("England", 347), ("Pakistan", 123), ("Pakistan", 282), ("England", 55)]
    assert m.innings[2].follow_on and [i.number for i in m.innings] == [1, 2, 3, 4]
    c = Career.build("drawn follow-on", [("9_sep_2026-eng_v_pak_3rd_tst.txt", _drawn_follow_on().encode())])
    inn = c.innings.sort_values("innings_no")
    assert list(zip(inn.team, inn.declared)) == [("England", False), ("Pakistan", False), ("Pakistan", True), ("England", False)]
    from ccstats import teamplay as TP
    fo = TP.follow_on_and_declarations(c, list(c.matches.match_id)).set_index("situation")
    assert fo.loc["Enforced the follow-on", "times"] == 1 and fo.loc["Made to follow on", "times"] == 1
    assert fo.loc["Declared in the 3rd innings", "times"] == 1 and "Declared in the 4th innings" not in fo.index


def test_a_follow_on_in_a_drawn_final_settled_on_run_rate_is_put_in_batting_order():
    """The same draw as a final the game gives to somebody ("England won on higher run-rate", found in the made-up careers of 25 December, and one final of the owner's is settled that way): read as
    a win without a margin, it had kept the printed order, so the third innings, the chase and the declaration were the wrong side's."""
    card = _drawn_follow_on().replace("Match drawn", "England won on higher run-rate")
    m = parse_scorecard(card, "9_sep_2026-eng_v_pak_3rd_tst.txt")
    assert m.result_type == "win" and m.margin_runs is None and m.margin_wickets is None
    assert [(i.team, i.total) for i in m.innings] == [("England", 347), ("Pakistan", 123), ("Pakistan", 282), ("England", 55)] and m.innings[2].follow_on
    m = parse_scorecard(_drawn_follow_on("59").replace("Match drawn", "England won on higher run-rate"), "9_sep_2026-eng_v_pak_3rd_tst.txt")
    assert [(i.team, i.total) for i in m.innings] == [("England", 347), ("Pakistan", 123), ("England", 59), ("Pakistan", 282)]


def test_a_drawn_game_the_printed_order_explains_stays_as_printed():
    """The same draw with England 59/6: printed in team order Pakistan batted last and fell 2 short, which fits; with
    England last they'd have passed Pakistan, which doesn't. So nothing is moved."""
    m = parse_scorecard(_drawn_follow_on("59"), "9_sep_2026-eng_v_pak_3rd_tst.txt")
    assert [(i.team, i.total) for i in m.innings] == [("England", 347), ("Pakistan", 123), ("England", 59), ("Pakistan", 282)]
    assert not any(i.follow_on for i in m.innings)


ALL_CARDS = list({f.name: f for d in sorted(Path(__file__).parent.glob("fixtures*")) if d.is_dir()
                  for f in sorted(d.glob("*.txt"))}.values())


def _fits(innings, m) -> bool | None:
    """Written apart from the parser: whether four innings in this order fit the result. The side batting last chases
    the other side's runs: a win by wickets is the side batting last getting there, a win by runs is the side batting
    last bowled out short by the margin, a draw is the side batting last not bowled out and not past the other side, a
    tie is bowled out level."""
    last = innings[-1]
    mine = sum(i.total for i in innings if i.team == last.team)
    theirs = sum(i.total for i in innings if i.team != last.team)
    out = last.all_out or last.wickets >= 10 or (
        bool(last.batting) and sum(b.how_out in ("not out", "dnb") for b in last.batting) < 2)
    if m.result_type == "win" and m.margin_wickets is not None:
        return m.winner == last.team and mine > theirs
    if m.result_type == "win" and m.margin_runs is not None and not m.margin_note:
        return m.winner != last.team and out and theirs - mine == m.margin_runs
    if m.result_type == "draw" or m.result_type == "win" and " won on " in f" {m.result} ":          # (a drawn final given to one of them)
        return not out and mine <= theirs
    if m.result_type == "tie":
        return out and mine == theirs
    return None


def test_every_four_innings_game_on_every_test_card_is_kept_in_an_order_that_fits_its_result():
    """The whole kind (deep check, 19 December): every four-innings game in every test folder, in the order the site
    keeps, fits its result. The deep check runs the same on the owner's saves (tools/deepcheck/recount.py)."""
    seen, bad = 0, []
    made = [("drawn follow-on", _drawn_follow_on()), ("drawn, as printed", _drawn_follow_on("59"))]
    for name, text in made + [(f.name, f.read_text(errors="replace")) for f in ALL_CARDS]:
        try:
            m = parse_scorecard(text, name)
        except Exception:  # noqa: BLE001  (the broken-card folders are checked elsewhere)
            continue
        if len(m.innings) == 4:
            seen += 1
            if _fits(m.innings, m) is False:
                bad.append(name)
    assert seen >= 5 and not bad, bad


def test_a_rain_affected_margin_is_kept_as_printed():
    # 377 v 200 all out, "India won by 127 runs": England's chase was cut to 40 overs (no bowler has more than 8),
    # so the margin is by the rain rule (DLS) and is the official one
    path = Path(__file__).parent / "fixtures" / "16_jul_2026-eng_v_ind_2nd_odi.txt"
    m = parse_scorecard(path.read_text(), path.name)
    assert m.result == "India won by 127 runs"  # what the game printed
    assert m.margin_runs == 127
    assert m.margin_note.startswith("Rain-affected") and "177" in m.margin_note  # 377 - 200
    assert max(b.balls for b in m.innings[1].bowling) == 48  # 8 overs: a 40-over innings


def test_results_shown_on_the_site_say_when_the_rain_rule_decided_the_margin(career):
    row = career.matches.set_index("source").loc["16_jul_2026-eng_v_ind_2nd_odi.txt"]
    assert row.result == "India won by 127 runs (DLS)" and row.margin_runs == 127
    plain = career.matches[career.matches.margin_note == ""]
    assert not plain.result.str.contains("DLS").any()

"""Deep test (o): the checks tested themselves. A small mistake is put into the site's own working-out, one at a
time; the tests are run; at least one must fail (the mistake is "caught"). Any mistake no test notices shows a blind
spot, and a check is added for it. Every file is put back exactly as it was after each one (and on any stop).
python mutants.py [only these numbers, e.g. 3,7]"""
import subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
TESTS = ["tests/test_frozen.py", "tests/test_new_figures.py", "tests/test_tournament.py", "tests/test_competition_rules.py",
         "tests/test_stats.py", "tests/test_same_number.py", "tests/test_self_checks.py", "tests/test_winprob.py",
         "tests/test_review_fixes.py", "tests/test_two_countries.py", "tests/test_analysis.py", "tests/test_tables.py"]
MUTANTS = [
    ("batting average over one more dismissal", "ccstats/stats.py",
     'b["average"] = np.where(b.outs > 0, b.runs / b.outs.replace(0, np.nan), np.nan)',
     'b["average"] = np.where(b.outs > 0, b.runs / (b.outs.replace(0, np.nan) + 1), np.nan)'),
    ("strike rate per 10 balls", "ccstats/stats.py",
     'b["strike_rate"] = np.where(b.balls > 0, b.runs / b.balls.replace(0, np.nan) * 100, np.nan)',
     'b["strike_rate"] = np.where(b.balls > 0, b.runs / b.balls.replace(0, np.nan) * 10, np.nan)'),
    ("economy per five balls", "ccstats/stats.py", 'w["economy"] = w.runs / w.balls * 6', 'w["economy"] = w.runs / w.balls * 5'),
    ("bowling average one run too many", "ccstats/stats.py",
     'w["average"] = np.where(w.wickets > 0, w.runs / w.wickets.replace(0, np.nan), np.nan)',
     'w["average"] = np.where(w.wickets > 0, (w.runs + 1) / w.wickets.replace(0, np.nan), np.nan)'),
    ("a four worth three", "ccstats/stats.py", "bdry=4 * batted.fours + 6 * batted.sixes", "bdry=3 * batted.fours + 6 * batted.sixes"),
    ("boundary balls % counting fours only", "ccstats/stats.py", 'b["boundaries"] = b.fours + b.sixes', 'b["boundaries"] = b.fours'),
    ("balls per dismissal over one more", "ccstats/stats.py",
     'b["balls_per_out"] = np.where(b.outs > 0, b.balls / b.outs.replace(0, np.nan), np.nan)',
     'b["balls_per_out"] = np.where(b.outs > 0, b.balls / (b.outs.replace(0, np.nan) + 1), np.nan)'),
    ("three points for a win", "ccstats/tables.py", "dict(win=2, tie=1, nr=1, draw=0)", "dict(win=3, tie=1, nr=1, draw=0)"),
    ("a stand one run too long", "ccstats/partnerships.py", "score - bounds[k], bounds[k], score,", "score - bounds[k] + 1, bounds[k], score,"),
    ("one ball fewer to spare", "ccstats/teamplay.py", "spare = QUOTA[r.format] - int(balls)", "spare = QUOTA[r.format] - int(balls) - 1"),
    ("a failure is under 11", "ccstats/patterns.py", "FAIL_UNDER = 10 ", "FAIL_UNDER = 11 "),
    ("the halves split one game late", "ccstats/patterns.py", 'out[(mid, team)] = "early" if i < len(x) - h else "late"',
     'out[(mid, team)] = "early" if i <= len(x) - h else "late"'),
    ("a blank win chance filled from the point after", "ccstats/winprob.py", ".reset_index(drop=True).ffill().bfill()",
     ".reset_index(drop=True).bfill().ffill()"),
    ("a played final not the end of an edition", "ccstats/fixtures.py", 'over = bool((ed_all.stage == "Final").any()) or (',
     "over = False or ("),
    ("a super-over win not a win in the table", "ccstats/tables.py",
     "won = int((mine.winner == team).sum() + (so & (mine.tiebreak_winner == team)).sum())", "won = int((mine.winner == team).sum())"),
    ("a two-innings margin read as the rain rule", "ccstats/parser.py", "if len(match.innings) > 2 or match.innings_win:",
     "if match.innings_win:"),
    ("two countries: the most-played country not kept", "ccstats/checks.py",
     "keep = sorted(games.index, key=lambda h: (-games[h], h))[0]", "keep = sorted(games.index, key=lambda h: (games[h], h))[0]"),
    ("the tournament's batting sorted by fewest runs", "ccstats/tournament.py",
     'return d.sort_values(["runs", "average", "player"], ascending=[False, False, True], na_position="last").reset_index(drop=True)\n\n\ndef bowling(',
     'return d.sort_values(["runs", "average", "player"], ascending=[True, False, True], na_position="last").reset_index(drop=True)\n\n\ndef bowling('),
]
only = {int(x) for x in sys.argv[1].split(",")} if len(sys.argv) > 1 else None
caught, missed = [], []
for i, (what, f, old, new) in enumerate(MUTANTS, 1):
    if only and i not in only:
        continue
    path = ROOT / f
    text = path.read_text()
    if text.count(old) != 1:
        print(f"{i:2}. {what}: the line wasn't found once in {f}: skipped", flush=True); missed.append(f"{what} (not found)"); continue
    try:
        path.write_text(text.replace(old, new))
        t = time.time()
        r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *TESTS], cwd=ROOT,
                           capture_output=True, text=True, timeout=3000)
        failed = r.returncode != 0
        first = next((l for l in r.stdout.splitlines() if l.startswith("FAILED") or l.startswith("ERROR")), "")
        print(f"{i:2}. {what}: {'caught' if failed else 'NOT CAUGHT'} in {time.time() - t:.0f}s {first[:150]}", flush=True)
        (caught if failed else missed).append(what)
    finally:
        path.write_text(text)
print(f"DONE: {len(caught)} caught, {len(missed)} not caught: {missed}")

"""Deep test step 6a: every unusual match on the owner's save, each kind with its card's own lines beside what the match
page says, for reading by hand; and the rules every one of them must keep, checked on all of them.
python -I deep6a.py <save folder>"""
import sys, pickle, re
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
import pandas as pd
c = pickle.load(open(Path(sys.argv[1]) / "career.pickle", "rb")); c.count_fielding = False
from server import matchpage as MP
m, inn, bat = c.matches, c.innings, c.batting
cards = Path(sys.argv[1]) / "Scorecards"
probs = []

def card_lines(mid):
    src = m.set_index("match_id").source[mid]
    t = (cards / src).read_text(errors="replace").splitlines()
    keep = [l.strip() for l in t if re.match(r"\s*(TOTAL|Extras)", l) or re.search(r"\bwon\b|tied|drawn|abandon|no result|Super Over|follow", l, re.I)]
    return src, keep

# the kinds, each found from the career itself
order = inn.sort_values(["match_id", "innings_no"])
follow = set()
for mid, g in order.groupby("match_id"):
    teams = list(g.team)
    if len(teams) >= 3 and teams[1] == teams[2]:
        follow.add(mid)
kinds = {
    "tie settled by a super over": m[(m.result_type == "tie") & (m.super_over != "")],
    "tie, no super over": m[(m.result_type == "tie") & (m.super_over == "")],
    "no result": m[m.result_type == "no result"],
    "rain (limited overs)": m[m.rain.astype(bool) & (m.result_type != "no result")],
    "follow-on": m[m.match_id.isin(follow)],
    "declaration": m[m.match_id.isin(inn[inn.declared.astype(bool)].match_id)],
    "innings win": m[m.innings_win.astype(bool)],
    "final": m[m.stage == "Final"],
    "retired hurt": m[m.match_id.isin(bat[bat.how_out == "retired hurt"].match_id)],
    "out, how not printed": m[m.match_id.isin(bat[bat.how_out == "out, how not printed"].match_id)],
}
for k, g in kinds.items():
    print(f"\n==== {k}: {len(g)} matches")
    for r in g.sort_values("date").itertuples():
        d = MP.page(c, r.match_id, [], {})
        # rules for every one: the page's result is the match's; each card's total is the innings table's
        if d["result"] != r.result and not d["result"].startswith(r.result):
            probs.append(f"{k}: {r.source}: page result {d['result']!r} v {r.result!r}")
        for cd in d["match"]["cards"]:
            row = inn[(inn.match_id == r.match_id) & (inn.innings_no == cd["innings_no"])]
            if len(row) and (int(row.runs.iloc[0]), int(row.wickets.iloc[0])) != (cd["runs"], cd["wickets"]):
                probs.append(f"{k}: {r.source}: innings {cd['innings_no']} {cd['runs']}/{cd['wickets']} v {row.runs.iloc[0]}/{row.wickets.iloc[0]}")
    for r in g.sort_values("date").head(3).itertuples():   # three of each to read by hand
        src, lines = card_lines(r.match_id)
        d = MP.page(c, r.match_id, [], {})
        print(f"-- {src}\n   card: " + " | ".join(lines[-8:]))
        print("   page: " + d["result"] + " | " + " | ".join(f"{x['team']} {x['runs']}/{x['wickets']} ({x['overs']} ov{', dec' if x['declared'] else ''})" for x in d["match"]["cards"])
              + (f" | rain" if d.get("rain") else "") + (f" | PoM {d['player_of_match']}" if d.get("player_of_match") else ""))
# retired hurt is never out; "out, how not printed" is out
rh = bat[bat.how_out == "retired hurt"]
if rh.out.any(): probs.append(f"retired hurt counted out: {rh[rh.out].player.tolist()[:5]}")
nh = bat[bat.how_out == "out, how not printed"]
if not nh.out.all(): probs.append("an 'out, how not printed' not counted out")
print("\n==== out, how not printed (every one):")
for r in nh.itertuples():
    src = m.set_index("match_id").source[r.match_id]
    line = next((l.strip() for l in (cards / src).read_text(errors="replace").splitlines() if l.strip().startswith(r.player.split(' (')[0])), "?")
    print(f"   {src}: {r.player} {r.runs} ({r.balls}) | card: {line}")
print(f"\nPROBLEMS: {len(probs)}"); print("\n".join(probs[:50]))

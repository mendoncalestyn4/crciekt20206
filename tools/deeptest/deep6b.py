"""Deep test step 6b: every record book on the Records page, every competition, against a fresh count from the
scorecards' own lines (worked here, separately from the site's code): the top five of each table must be the same
figures. python -I deep6b.py <save folder>"""
import sys, pickle, re
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
import pandas as pd
c = pickle.load(open(Path(sys.argv[1]) / "career.pickle", "rb")); c.count_fielding = False
from server import leaderspage as LP
from ccstats import partnerships as PS
m, inn, bat, bowl = c.matches, c.innings, c.batting, c.bowling
probs, checked = [], 0

def nums(s):
    """the figures a record cell starts with: '740/9' -> (740,), '9/52 (13.3)' -> (9, 52), '603 runs' -> (603,)"""
    s = str(s)
    if re.match(r"^\d+/\d+", s) and "(" in s or re.match(r"^\d+/\d+$", s) and "/" in s and int(s.split("/")[0]) <= 20:
        a, b = re.match(r"^(\d+)/(\d+)", s).groups(); return (int(a), int(b))
    mm = re.match(r"^(?:inns & )?(\d+)", s)
    return (int(mm.group(1)),) if mm else ()

for sec in sorted(set(m.section)):
    ids = set(m[m.section == sec].match_id)
    I, B, W = inn[inn.match_id.isin(ids)], bat[bat.match_id.isin(ids) & bat.did_bat], bowl[bowl.match_id.isin(ids)]
    M = m[m.match_id.isin(ids)]
    season = M.set_index("match_id").season.astype(str)
    want = {
        "Highest team totals": sorted(((int(r),) for r in I.runs), reverse=True),
        "Lowest completed totals": sorted((int(r),) for r in I[I.all_out.astype(bool)].runs),
        "Highest individual scores": sorted(((int(r),) for r in B.runs), reverse=True),
        "Most sixes in an innings": sorted(((int(r),) for r in B.sixes), reverse=True),
        "Most runs in a season": sorted(((int(r),) for r in B.assign(s=B.match_id.map(season)).groupby(["player", "s"]).runs.sum()), reverse=True),
        "Most wickets in a season": sorted(((int(r),) for r in W.assign(s=W.match_id.map(season)).groupby(["player", "s"]).wickets.sum()), reverse=True),
        "Best bowling in an innings": sorted(((int(w), int(r)) for w, r in zip(W.wickets, W.runs)), key=lambda x: (-x[0], x[1])),
        "Best bowling in a match": sorted(((int(w), int(r)) for w, r in W.groupby(["player", "match_id"])[["wickets", "runs"]].sum().itertuples(index=False)),
                                          key=lambda x: (-x[0], x[1])),
        "Biggest wins by runs": sorted(((int(r),) for r in M[M.margin_runs.notna() & ~M.innings_win.astype(bool)].margin_runs), reverse=True),
        "Innings wins": sorted(((int(r),) for r in M[M.innings_win.astype(bool)].margin_runs.dropna()), reverse=True),
        "Highest partnerships": sorted(((int(r),) for r in PS.stands(c, pd.Index(list(ids))).runs), reverse=True),
    }
    d = LP.records_page(c, {"section": sec}, [])
    for g in d["groups"]:
        for t in g["tables"]:
            title = t.get("title")
            if title not in want:
                continue
            got = [nums(r[t["cols"].index("Record")]) for r in t["rows"]][:5]
            exp = [x for x in want[title] if x][:len(got)]
            # a record table may leave out games the rain shortened or knock-outs it explains: report, read by hand
            if got != exp:
                probs.append(f"{sec} · {title}: page {got} v count {exp}")
            checked += 1
print(f"{checked} record tables checked in {len(set(m.section))} competitions; {len(probs)} differ")
print("\n".join(probs[:80]))

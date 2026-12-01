"""Deep test step 6c: Player stories · Fastest to, every competition and milestone, against a fresh count: walk each
player's innings (bowling: innings bowled; Tests and first-class: every match played) in date order, adding up, and
note where the milestone is passed. python -I deep6c.py <save folder>"""
import sys, pickle, re
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
c = pickle.load(open(Path(sys.argv[1]) / "career.pickle", "rb")); c.count_fielding = False
from server import storiespage as SP
m, bat, bowl = c.matches, c.batting, c.bowling
date = m.set_index("match_id").date
probs, checked = [], 0
for sec in sorted(set(m.section)):
    d = SP.stories_page(c, {"tab": "Fastest to", "section": sec}, [])
    if not d.get("fast"):
        continue
    ids = set(m[m.section == sec].match_id)
    matches_unit = "matches" in d.get("fast_note", "")
    for grp in d["fast"]:
        what, ms = re.match(r"Fastest to ([\d,]+) (runs|wickets)", grp["title"]).group(2, 1)
        ms = int(ms.replace(",", ""))
        rows = grp["table"]["rows"]
        for r in rows:
            player, took = r[1], int(str(r[3]).split()[0])
            if what == "runs":
                mine = bat[bat.match_id.isin(ids) & (bat.player == player)]
                per = mine.groupby("match_id").runs.sum() if matches_unit else None
                seq = mine[mine.did_bat].assign(d=lambda x: x.match_id.map(date)).sort_values(["d", "match_id", "innings_no"])
            else:
                mine = bowl[bowl.match_id.isin(ids) & (bowl.player == player)]
                per = mine.groupby("match_id").wickets.sum() if matches_unit else None
                seq = mine[mine.balls > 0].assign(d=lambda x: x.match_id.map(date)).sort_values(["d", "match_id", "innings_no"])
            if matches_unit:   # every match they played, batted or bowled in it or not
                played = bat[bat.match_id.isin(ids) & (bat.player == player)].match_id.unique()
                played = sorted(played, key=lambda x: (date[x], x))
                vals = [int(per.get(x, 0)) for x in played]
            else:
                vals = list(seq["runs" if what == "runs" else "wickets"].astype(int))
            run, n = 0, None
            for i, v in enumerate(vals):
                run += v
                if run >= ms:
                    n = i + 1; break
            if n != took:
                probs.append(f"{sec} · fastest to {ms} {what}: {player} page {took}, count {n}")
            checked += 1
print(f"{checked} players' milestones checked; {len(probs)} differ"); print("\n".join(probs[:60]))

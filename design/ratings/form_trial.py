# form arrows: how often an arrow shows by luck alone, and whether it says anything about the next innings
import load, numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
c = load.career()
from ccstats.players import innings, spells
rng = np.random.default_rng(1)
for sec in ["Tests", "ODIs", "T20Is", "Syed Mushtaq Ali Trophy", "Ranji Trophy"]:
    ids = c.matches[c.matches.section == sec].match_id
    inn = innings(c, ids).sort_values(["date", "innings_no"])
    A = dict(up=0, down=0, flat=0); S = dict(up=0, down=0, flat=0); nxt = {k: [] for k in A}
    for p, g in inn.groupby("player"):
        if len(g) < 12 or g.position.median() > 7: continue
        r, o = g.runs.to_numpy(float), g.out.to_numpy(float)
        for i in range(10, len(r) - 1, 3):
            own = r[:i].sum() / max(o[:i].sum(), 1); rec = r[i-5:i].sum() / max(o[i-5:i].sum(), 1)
            k = "up" if rec > own * 1.25 else "down" if rec < own * .75 else "flat"
            A[k] += 1; nxt[k].append((r[i:i+5].mean(), r[:i].mean()))
            sh = rng.permutation(i); rec = r[sh[:5]].sum() / max(o[sh[:5]].sum(), 1)
            S["up" if rec > own * 1.25 else "down" if rec < own * .75 else "flat"] += 1
    n = sum(A.values())
    print(f"{sec}: arrows now up {A['up']/n:.0%} down {A['down']/n:.0%} flat {A['flat']/n:.0%} | same innings shuffled: up {S['up']/n:.0%} down {S['down']/n:.0%} flat {S['flat']/n:.0%} | the next five innings against their own usual: " +
          ", ".join(f"{k} {np.mean([a for a, b in v]) / np.mean([b for a, b in v]) * 100 - 100:+.0f}%" for k, v in nxt.items()))
    sp = spells(c, ids).sort_values(["date", "innings_no"]); A = dict(up=0, down=0, flat=0); nxt = {k: [] for k in A}
    for p, g in sp.groupby("player"):
        if len(g) < 12: continue
        r = g.wickets.to_numpy(float)
        for i in range(10, len(r) - 1, 3):
            own, rec = r[:i].mean(), r[i-5:i].mean()
            k = "up" if rec > own * 1.25 else "down" if rec < own * .75 else "flat"
            A[k] += 1; nxt[k].append((r[i:i+5].mean(), own))
    n = sum(A.values()); print(f"   bowlers: up {A['up']/n:.0%} down {A['down']/n:.0%} | next five: " + ", ".join(f"{k} {np.mean([a for a, b in v]) / np.mean([b for a, b in v]) * 100 - 100:+.0f}%" for k, v in nxt.items()))

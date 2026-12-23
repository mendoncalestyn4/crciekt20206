import json, numpy as np, pandas as pd
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
from ccstats.analysis import entry_scores
m=career.matches.set_index("match_id"); b=career.batting[career.batting.did_bat.astype(bool)].copy(); b["section"]=b.match_id.map(m.section); T=b[b.section=="Tests"]
q=T[T.position.between(3,7)].merge(entry_scores(career),on=["match_id","innings_no","position"],how="left"); d=json.load(open(OUT+"ex.json")); out=[]
for lo,hi in ((0,49),(50,99),(100,149),(150,9999)):
    x=q[q.came_in_score.between(lo,hi)]; y=x[x.position<=5]; out.append([lo,hi,round(float(x.runs.sum()/x.out.sum()),1),round(float(y.runs.sum()/y.out.sum()),1)])
d["zones"]=out
tot=career.innings.set_index(["match_id","innings_no"]).runs
for r in d["gates"]["Tests"]: r["tt"]=int(tot.get((r["id"],r["i"]),0))
json.dump(d,open(OUT+"ex.json","w")); print(out)

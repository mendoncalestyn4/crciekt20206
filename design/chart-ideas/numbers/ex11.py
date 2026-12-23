import json, numpy as np, pandas as pd
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
m=career.matches.set_index("match_id"); rd=lambda v,n=1: round(float(v),n); ex={}
# 40 fair: every batter against the usual Test batter in the same place in the order (so a no. 11 isn't marked down for being a no. 11), every bowler against the usual Test bowler
mm=m[(m.section=="Tests")&(((m.home=="England")&(m.away=="India"))|((m.home=="India")&(m.away=="England")))].index
b=career.batting[career.batting.did_bat.astype(bool)&career.batting.match_id.isin(mm)].copy(); w=career.bowling[career.bowling.match_id.isin(mm)&(career.bowling.balls>0)].copy()
al=career.batting[career.batting.did_bat.astype(bool)&career.batting.match_id.isin(m[m.section=="Tests"].index)]; aw=career.bowling[career.bowling.match_id.isin(m[m.section=="Tests"].index)]
b["e"]=b.position.map(al.groupby("position").runs.mean()); b["v"]=b.runs-b.e; rpw=aw.runs.sum()/aw.wickets.sum(); w["v"]=w.wickets*rpw-w.runs
g=b.groupby(["team","player"]).agg(v=("v","sum"),r=("runs","sum"),n=("runs","size"),p=("position","median")).reset_index(); ex["bat"]=[[q.team,q.player,rd(q.v),int(q.r),int(q.n),int(q.p)] for q in g.itertuples()]
h=w.groupby(["team","player"]).agg(v=("v","sum"),k=("wickets","sum"),n=("runs","size"),r=("runs","sum")).reset_index(); ex["bowl"]=[[q.team,q.player,rd(q.v),int(q.k),int(q.n),int(q.r)] for q in h.itertuples()]; ex["rpw"]=rd(rpw)
json.dump(ex,open(OUT+"ex11.json","w")); print(rpw, g.groupby("team").v.sum().to_dict(), h.groupby("team").v.sum().to_dict()); print(g.sort_values("v").tail(6).to_string()); print(g.sort_values("v").head(5).to_string()); print(h.sort_values("v").tail(5).to_string()); print(h.sort_values("v").head(5).to_string())
import collections; e2=json.load(open(OUT+"ex2.json")); print(collections.Counter(tuple(sorted(s[3:5])) for s in e2["stands"] if s[0]==2).most_common(6))

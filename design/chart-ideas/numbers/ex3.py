import json, numpy as np, pandas as pd
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
m=career.matches.set_index("match_id"); rd=lambda v,n=1: None if v is None or not np.isfinite(float(v)) else round(float(v),n)
x=career.innings.copy(); x["section"]=x.match_id.map(m.section); x=x[x.section=="Tests"]; x["host"]=x.match_id.map(m.home); x["nt"]=x.match_id.map(m.neutral)
z=x[~x.nt.astype(bool)].groupby(["host","innings_no"]).agg(r=("runs","sum"),k=("wickets","sum"),n=("runs","size")); wear=[[k[0],int(k[1]),rd(r.r/max(r.k,1)),int(r.n)] for k,r in z.iterrows()]
allw=[[int(k),rd(r.r/max(r.k,1)),int(r.n)] for k,r in x.groupby("innings_no").agg(r=("runs","sum"),k=("wickets","sum"),n=("runs","size")).iterrows()]
d=json.load(open(OUT+"ex2.json")); d["wear"]=wear; d["wear_all"]=allw; json.dump(d,open(OUT+"ex2.json","w")); print(len(wear),allw,wear[:8])

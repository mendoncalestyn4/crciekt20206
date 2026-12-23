import json, numpy as np, pandas as pd
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
from ccstats import partnerships as PA
m=career.matches.set_index("match_id"); ex={}; rd=lambda v,n=2: None if v is None or not np.isfinite(float(v)) else round(float(v),n); INT=["Tests","ODIs","T20Is"]
# 35 stand by stand in every format, and the pair who had most of each
for s in INT:
    ids=list(m[(m.section==s)&(m.season=="2038")].index); ps=PA.stands(career,ids); en=ps[ps.team=="England"]
    u={int(r.wicket):rd(r.average,1) for r in PA.by_wicket(ps).itertuples()}; q={int(r.wicket):rd(r.average,1) for r in PA.by_wicket(en).itertuples()}; out=[]
    for k in range(1,11):
        x=en[(en.wicket==k)&(en.batter1!="")&(en.batter2!="")].copy()
        if x.empty: out.append([k,q.get(k),u.get(k),0,None,0,0,0]); continue
        x["pair"]=[tuple(sorted(p)) for p in zip(x.batter1,x.batter2)]; g=x.groupby("pair").runs.agg(["sum","size","max"]).sort_values("sum",ascending=False).iloc[0]; p=x.groupby("pair").runs.sum().idxmax()
        out.append([k,q.get(k),u.get(k),int((en.wicket==k).sum()),list(p),int(g["sum"]),int(g["size"]),int(g["max"])])
    ex[f"stand_{s}"]=out
# 50 England home and away against each side, every format
TW=sorted(m[m.section=="Tests"].home.unique())
for s in INT:
    x=m[(m.section==s)&~m.neutral.astype(bool)&(m.result_type!="no result")]; o={}
    for t in TW:
        if t=="England": continue
        h=x[(x.home=="England")&(x.away==t)]; a=x[(x.away=="England")&(x.home==t)]; f=lambda y:[int((y.winner=="England").sum()),int(((y.winner!="England")&(y.winner!="")).sum()),int((y.winner=="").sum())]; o[t]=dict(h=f(h),a=f(a))
    ex[f"eng_{s}"]=o
json.dump(ex,open(OUT+"ex10.json","w")); print(ex)

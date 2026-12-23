import json, numpy as np, pandas as pd
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
from ccstats import playerdeep as PD
from ccstats.analysis import entry_scores
m=career.matches.set_index("match_id"); ex={}; rd=lambda v,n=2: None if v is None or not np.isfinite(float(v)) else round(float(v),n)
b=career.batting[career.batting.did_bat.astype(bool)].copy()
for c in ("section","season","winner"): b[c]=b.match_id.map(m[c])
b["d"]=b.match_id.map(m.date).dt.strftime("%Y-%m-%d"); INT=["Tests","ODIs","T20Is"]
# 22 share of runs in fours and sixes, every batter with enough runs, each format
for s,least in (("Tests",1000),("ODIs",1000),("T20Is",600)):
    g=b[b.section==s].groupby("player").agg(t=("team","last"),r=("runs","sum"),f4=("fours","sum"),f6=("sixes","sum"),b=("balls","sum")); g=g[g.r>=least]
    ex[f"hit_{s}"]=sorted([[p,q.t,int(q.r),rd(400*q.f4/q.r,1),rd(600*q.f6/q.r,1),rd(100*q.r/q.b,1)] for p,q in g.iterrows()],key=lambda v:-(v[3]+v[4]))
# 28 what the side finished on after they came in
e=entry_scores(career); med=career.fow.assign(section=career.fow.match_id.map(m.section)).groupby(["section","wicket"]).score.median(); tot=career.innings.set_index(["match_id","innings_no"]).runs; tot=tot[~tot.index.duplicated()]
for s in INT:
    q=b[(b.section==s)&b.position.between(3,7)].merge(e,on=["match_id","innings_no","position"],how="left"); q=q[q.came_in_score.notna()&(q.came_in_wickets>0)]
    u=q.came_in_wickets.map(lambda k,s=s: med.get((s,int(k)),np.nan)); q["z"]=np.where(q.came_in_score<.6*u,"trouble",np.where(q.came_in_score>1.4*u,"top","level")); q["tot"]=[tot.get(k,np.nan) for k in zip(q.match_id,q.innings_no)]
    f=lambda x:{k:dict(n=len(v),at=rd(v.came_in_score.mean(),0),dn=rd(v.came_in_wickets.mean(),1),tot=rd(v.tot.mean(),0),runs=rd(v.runs.mean(),1),win=rd(100*(v.winner==v.team).mean(),0)) for k,v in x.groupby("z")}
    ex[f"after_{s}"]=dict(gates=f(q[q.player=="M Gates"]),usual=f(q[q.position.between(3,5)]))
# 30 every format: impact a match and the place among everybody in the match
for s in INT:
    ids=list(m[m.section==s].index); im=PD.match_impact(career,ids); im=im.assign(rk=im.groupby("match_id").impact.rank(ascending=False,method="min")); q=im[im.player=="M Gates"].assign(season=lambda d:d.match_id.map(m.season)).sort_values("date")
    top=im[im.player.isin(b[(b.section==s)&(b.position<=5)].groupby("player").size().loc[lambda v:v>=40].index)]
    ex[f"place_{s}"]=[int(v) for v in q.rk]; ex[f"place_usual_{s}"]=[rd(100*(top.rk==1).mean(),1),rd(100*(top.rk<=3).mean(),1),rd(100*(top.rk>11).mean(),1)]
    ex[f"imp_{s}"]={str(k):[rd(v.impact.mean(),1),len(v)] for k,v in q.groupby("season")}; ex[f"imp_usual_{s}"]=rd(top.impact.mean(),1)
json.dump(ex,open(OUT+"ex8.json","w")); print({k:len(v) if hasattr(v,'__len__') else v for k,v in ex.items()}); print(ex["after_Tests"]); print(ex["place_usual_Tests"]); import collections; print(sorted(collections.Counter(ex["place_Tests"]).items()))
print([ (i+1,v) for i,v in enumerate(ex["hit_Tests"]) if v[0]=="M Gates"],[ (i+1,v) for i,v in enumerate(ex["hit_ODIs"]) if v[0]=="M Gates"],[ (i+1,v) for i,v in enumerate(ex["hit_T20Is"]) if v[0]=="M Gates"], len(ex["hit_ODIs"]), len(ex["hit_T20Is"]))

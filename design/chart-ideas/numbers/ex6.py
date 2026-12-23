import json, numpy as np, pandas as pd
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
m=career.matches.set_index("match_id"); ex={}
ids=list(m[(m.section=="T20Is")&((m.home=="India")|(m.away=="India"))].sort_values("date").index)[-10:]; ex["last10"]=[[i,str(m.date[i])[:10],m.away[i] if m.home[i]=="India" else m.home[i],"W" if m.winner[i]=="India" else "L" if m.winner[i] else "D"] for i in ids]
b=career.batting[career.batting.did_bat.astype(bool)]; w=career.bowling
bb=b[b.match_id.isin(ids)&(b.team=="India")]; ww=w[w.match_id.isin(ids)&(w.team=="India")]
g=bb.groupby("player").runs.sum().sort_values(ascending=False).head(6); ex["form_bat"]=[dict(p=p,r=int(r),i=[[int(x.runs.iloc[0]),bool(x.out.iloc[0]),int(x.balls.iloc[0])] if len(x:=bb[(bb.player==p)&(bb.match_id==i)]) else None for i in ids]) for p,r in g.items()]
g=ww.groupby("player").wickets.sum().sort_values(ascending=False).head(6); ex["form_bowl"]=[dict(p=p,k=int(r),i=[[int(x.wickets.iloc[0]),int(x.runs.iloc[0]),int(x.balls.iloc[0])] if len(x:=ww[(ww.player==p)&(ww.match_id==i)]) else None for i in ids]) for p,r in g.items()]
# 48: what the players on pace usually do in a match
T=b.merge(m[["section","season","date"]],left_on="match_id",right_index=True); T=T[T.section=="Tests"]; Wt=w.merge(m[["section","season","date"]],left_on="match_id",right_index=True); Wt=Wt[Wt.section=="Tests"]
rec=json.load(open(OUT+"records.json")); pace=rec[[k for k in rec if k.startswith("records")][0]]["pace"]["parts"]; P={}
for part,df,col in ((pace[0],T,"runs"),(pace[1],Wt,"wickets")):
    for r in part["rows"]:
        x=df[(df.player==r["player"])&(df.season>="2036")].groupby("match_id")[col].sum(); y=df[(df.player==r["player"])&(df.season<"2039")&(df.season>="2036")].groupby("match_id")[col].sum(); P[r["player"]]=dict(mean=round(float(y.mean()),2) if len(y) else None,sd=round(float(x.std()),2),n=int(len(y)),total=int(round(r["value"]/r["now"]*r["matches"])))
ex["pace"]=P
json.dump(ex,open(OUT+"ex6.json","w")); print(ex["last10"][-3:],[(q["p"],q["r"]) for q in ex["form_bat"]],[(q["p"],q["k"]) for q in ex["form_bowl"]]); print(P)

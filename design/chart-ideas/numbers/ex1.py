import json, numpy as np, pandas as pd, collections
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
from ccstats import partnerships as PA, analysis as AN
m=career.matches.set_index("match_id"); ex={}
clean=lambda v: None if v is None or (isinstance(v,float) and (np.isnan(v) or np.isinf(v))) else (v.item() if hasattr(v,'item') else v)
def add(d):
    d=d.copy()
    for c in ("date","season","section","country","neutral","winner","result_type"): d[c]=d.match_id.map(m[c])
    return d
b=add(career.batting[career.batting.did_bat.astype(bool)]); w=add(career.bowling); inn=add(career.innings)
b["d"]=b.date.dt.strftime("%Y-%m-%d"); w["d"]=w.date.dt.strftime("%Y-%m-%d"); inn["d"]=inn.date.dt.strftime("%Y-%m-%d")
INT=["Tests","ODIs","T20Is"]
T=b[b.section=="Tests"]
# ---- 21, 36: England season 2038 in each format
def side(team,season,sections):
    x=b[(b.team==team)&b.section.isin(sections)&(b.season==season)].sort_values(["date","match_id","innings_no"]); y=w[(w.team==team)&w.section.isin(sections)&(w.season==season)].sort_values(["date","match_id","innings_no"])
    bat={p:dict(runs=int(g.runs.sum()),outs=int(g.out.sum()),balls=int(g.balls.sum()),inns=[[int(r.runs),bool(r.out),r.d,r.opposition,r.section,r.match_id] for r in g.itertuples()]) for p,g in x.groupby("player")}
    bowl={p:dict(wkts=int(g.wickets.sum()),runs=int(g.runs.sum()),balls=int(g.balls.sum()),inns=[[int(r.wickets),int(r.runs),r.d,r.opposition,r.section,r.match_id] for r in g.itertuples()]) for p,g in y.groupby("player")}
    ii=inn[(inn.team==team)&inn.section.isin(sections)&(inn.season==season)]
    ids=list(dict.fromkeys(m[(m.section.isin(sections))&(m.season==season)&((m.home==team)|(m.away==team))].sort_values("date").index))
    return dict(bat=dict(sorted(bat.items(),key=lambda q:-q[1]["runs"])),bowl=dict(sorted(bowl.items(),key=lambda q:-q[1]["wkts"])),runs=int(ii.runs.sum()),games=[[i,str(m.date[i])[:10],m.section[i],m.away[i] if m.home[i]==team else m.home[i],"W" if m.winner[i]==team else "D" if not m.winner[i] else "L"] for i in ids])
ex["eng"]={s:side("England","2038",[s]) for s in INT}; ex["eng"]["all"]=side("England","2038",INT)
# ---- players: Gates and Armstrong, every Test innings with where they walked in
fow={k:g.sort_values("wicket").score.tolist() for k,g in career.fow.groupby(["match_id","innings_no"])}
def entry(r):
    p=int(r.position); 
    if p<=2: return [0,0]
    f=fow.get((r.match_id,r.innings_no),[]); return [int(f[p-3]),p-2] if len(f)>=p-2 else [None,None]
def inns_of(p,sec):
    x=b[(b.player==p)&(b.section==sec)].sort_values(["date","match_id","innings_no"]); out=[]
    for r in x.itertuples():
        e=entry(r); out.append(dict(r=int(r.runs),b=clean(r.balls),o=bool(r.out),d=r.d,v=r.opposition,s=r.season,p=int(r.position),i=int(r.innings_no),f4=int(r.fours),f6=int(r.sixes),h=str(r.how_out),bw=str(r.bowler),id=r.match_id,at=e[0],dn=e[1],w=("W" if r.winner==r.team else "D" if not r.winner else "L")))
    return out
ex["gates"]={s:inns_of("M Gates",s) for s in INT}; ex["armstrong"]={s:inns_of("M Armstrong",s) for s in INT}
# ---- 22: shares of runs in boundaries, every Tests batter with 1000+ runs
g=T.groupby("player").agg(runs=("runs","sum"),f4=("fours","sum"),f6=("sixes","sum"),balls=("balls","sum"),outs=("out","sum"),inns=("runs","size"),team=("team","last"))
q=g[g.runs>=1000]; ex["mix"]=[[p,r.team,int(r.runs),round(400*r.f4/r.runs,2),round(600*r.f6/r.runs,2),round(100*r.runs/r.balls,1),round(r.runs/max(r.outs,1),1)] for p,r in q.iterrows()]
top=T[T.position<=7]; ex["usual_mix"]=dict(f4=float(400*top.fours.sum()/top.runs.sum()),f6=float(600*top.sixes.sum()/top.runs.sum()))
allp=T; ex["usual_mix_all"]=dict(f4=float(400*allp.fours.sum()/allp.runs.sum()),f6=float(600*allp.sixes.sum()/allp.runs.sum()))
# batting depth by position, England 2038 against every team's share
t38=T[T.season=="2038"]; e=t38[t38.team=="England"]
sh=t38.groupby(["team","position"]).runs.sum().unstack(fill_value=0); sh=sh.div(sh.sum(axis=1),axis=0)*100
av=t38.groupby("position").agg(r=("runs","sum"),o=("out","sum")); ev=e.groupby("position").agg(r=("runs","sum"),o=("out","sum"),n=("runs","size"))
ex["depth"]=[dict(pos=int(p),runs=int(ev.r[p]),share=round(float(sh.loc["England",p]),2),usual=round(float(sh[p].mean()),2),avg=round(float(ev.r[p]/max(ev.o[p],1)),1),uavg=round(float(av.r[p]/max(av.o[p],1)),1),n=int(ev.n[p])) for p in range(1,12)]
json.dump(ex,open(OUT+"ex.json","w"))
print({k:(len(v) if hasattr(v,'__len__') else v) for k,v in ex.items()}); print(ex["usual_mix"],ex["usual_mix_all"]); print(ex["depth"]); print(sorted(set(str(x) for x in T.how_out))[:12], T.dismissal.value_counts().to_dict() if "dismissal" in T else "")
print([(p,v["runs"]) for p,v in list(ex["eng"]["all"]["bat"].items())[:8]],[(p,v["wkts"]) for p,v in list(ex["eng"]["all"]["bowl"].items())[:8]],ex["eng"]["all"]["runs"],len(ex["eng"]["all"]["games"]))
print([(p,v["runs"]) for p,v in list(ex["eng"]["Tests"]["bat"].items())[:6]],[(p,v["wkts"]) for p,v in list(ex["eng"]["Tests"]["bowl"].items())[:6]],ex["eng"]["Tests"]["runs"])

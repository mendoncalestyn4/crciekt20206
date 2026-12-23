import json, numpy as np, pandas as pd
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
from ccstats import players as PL, playerdeep as PD, stillplaying as SP
from ccstats.analysis import entry_scores
m=career.matches.set_index("match_id"); ex={}; rd=lambda v,n=2: None if v is None or not np.isfinite(float(v)) else round(float(v),n); INT=["Tests","ODIs","T20Is"]
b=career.batting[career.batting.did_bat.astype(bool)].copy(); w=career.bowling[career.bowling.balls>0].copy(); inn=career.innings.copy()
for d in (b,w,inn):
    for c in ("section","season","winner","home","away","neutral","date"): d[c]=d.match_id.map(m[c])
TW=sorted(m[m.section=="Tests"].home.unique()); ex["sides"]=TW
# 28 good and bad positions, each format against its own: the four quarters of every score at the fall of that wicket
e=entry_scores(career); f=career.fow.assign(section=career.fow.match_id.map(m.section))
for s in INT:
    qs=f[f.section==s].groupby("wicket").score.quantile([.25,.5,.75]).unstack(); ex[f"cuts_{s}"]={int(k):[rd(v,0) for v in r] for k,r in qs.iterrows()}
    q=b[(b.section==s)&b.position.between(3,7)].merge(e,on=["match_id","innings_no","position"],how="left"); q=q[q.came_in_score.notna()&(q.came_in_wickets>0)].copy()
    c=qs.reindex(q.came_in_wickets.astype(int)).to_numpy(); v=q.came_in_score.to_numpy(float); q["z"]=np.where(v<c[:,0],0,np.where(v<c[:,1],1,np.where(v<c[:,2],2,3)))
    def look(x):
        out={}
        for k,g in x.groupby("z"):
            i=g.runs.idxmax(); dn=int(g.came_in_wickets.mode().iloc[0]); at=g[g.came_in_wickets==dn].came_in_score.median()
            out[int(k)]=dict(n=len(g),avg=rd(g.runs.sum()/max(g.out.sum(),1),1),sr=rd(100*g.runs.sum()/g.balls.sum(),1),h=int((g.runs>=100).sum()),fi=int(((g.runs>=50)&(g.runs<100)).sum()),at=rd(at,0),dn=dn,best=[int(g.runs[i]),bool(g.out[i]),g.opposition[i],int(g.came_in_score[i]),int(g.came_in_wickets[i])],won=rd(100*(g.winner==g.team).mean(),0))
        return out
    ex[f"walk_{s}"]=dict(gates=look(q[q.player=="M Gates"]),usual=look(q))
# 49 the score batting first and who won, every format
for s in INT:
    x=m[(m.section==s)&(m.result_type!="no result")]; g=inn[(inn.section==s)&inn.batting_first.astype(bool)].sort_values("innings_no").drop_duplicates("match_id").set_index("match_id")
    ex[f"first_{s}"]=[[int(g.runs[i]),"W" if m.winner[i]==g.team[i] else "L" if m.winner[i] else "D",g.team[i]] for i in x.index if i in g.index]
# 50 home and away: every side and every format
hm=m[~m.neutral.astype(bool)&(m.result_type!="no result")]
for s in INT:
    x=hm[hm.section==s]; ex[f"ha_{s}"]={t:dict(h=[int((x[x.home==t].winner==t).sum()),int(((x[x.home==t].winner!=t)&(x[x.home==t].winner!="")).sum()),int((x[x.home==t].winner=="").sum())],a=[int((x[x.away==t].winner==t).sum()),int(((x[x.away==t].winner!=t)&(x[x.away==t].winner!="")).sum()),int((x[x.away==t].winner=="").sum())]) for t in TW}
    ids=set(x.index); y=inn[inn.match_id.isin(ids)]; yh=y[y.team==y.home]; ya=y[y.team==y.away]; ex[f"harpw_{s}"]=[rd(yh.runs.sum()/yh.wickets.sum(),1),rd(ya.runs.sum()/ya.wickets.sum(),1)]
    ex[f"hasea_{s}"]={str(k):[int((g.winner==g.home).sum()),int((g.winner==g.away).sum()),len(g)] for k,g in x.groupby("season")}
cy=hm.groupby("section"); ex["hacomp"]=[[k,int((g.winner==g.home).sum()),int((g.winner==g.away).sum()),len(g)] for k,g in cy]
g=hm[hm.section.isin(INT)&(hm.home=="England")]; v=career.matches.set_index("match_id"); ex["venuecols"]=[c for c in v.columns if "venue" in c or "ground" in c]
# 53 what wins, luck and runs above expected, every format
for s in INT:
    ids=list(m[m.section==s].index); ww=PL.what_wins(career,ids); ex[f"wins_{s}"]=[[r.measure,int(r.games),rd(r.won_pct,1)] for r in ww.itertuples()]
    lk=PL.expected_wins(career,ids); ex[f"luck_{s}"]=[[r.team,int(r.decided),int(r.won),rd(r.expected,1),rd(r.luck,1),rd(r.win_pct,1),rd(r.expected_pct,1)] for r in lk.itertuples() if r.team in TW]
    ra=PL.runs_above_expected(career,ids,20); ex[f"rae_{s}"]=[[r.player,r.team,int(r.innings),int(r.runs),rd(r.expected,0),rd(r.above,0),int(r.usual_position)] for r in ra.head(12).itertuples()]
# 55 the one each side leans on (the last two seasons, still playing), and impact a match with few matches pulled in
for s in INT:
    ids=list(m[(m.section==s)&(m.season>="2037")].index); _,g=PL.carried(career,ids,8); out=[]
    tot=inn[inn.match_id.isin(ids)].groupby(["match_id","innings_no"]).runs.first(); bb=b[b.match_id.isin(ids)].copy(); bb["tr"]=[tot.get(k,np.nan) for k in zip(bb.match_id,bb.innings_no)]
    for t in TW:
        ok=SP.playing(career,s,t); x=g[(g.team==t)&g.player.isin(ok)].head(3)
        for r in x.itertuples():
            y=bb[(bb.player==r.player)&(bb.team==t)]; good=y[y.runs>=(50 if s!="T20Is" else 30)]; bad=y[y.runs<(25 if s!="T20Is" else 15)]
            out.append([t,r.player,rd(r.share,1),int(r.innings),int(r.runs),int(r.team_runs),len(good),rd(good.tr.mean(),0),rd(100*(good.winner==t).mean(),0),len(bad),rd(bad.tr.mean(),0),rd(100*(bad.winner==t).mean(),0)])
    ex[f"lean_{s}"]=out
    al=list(m[m.section==s].index); im=PD.match_impact(career,al); g=im.groupby("player").agg(t=("team","last"),n=("impact","size"),v=("impact","mean"),r=("runs","sum"),k=("wickets","sum")).reset_index(); base=float(im.impact.mean()); g["m"]=(g.v*g.n+base*14)/(g.n+14); ex[f"imp_{s}"]=[[r.player,r.t,int(r.n),rd(r.v,0),rd(r.m,0),int(r.r),int(r.k)] for r in g.sort_values("m",ascending=False).head(12).itertuples()]; ex[f"impbase_{s}"]=rd(base,0)
json.dump(ex,open(OUT+"ex9.json","w")); print({k:len(v) if hasattr(v,'__len__') else v for k,v in ex.items()})
for s in INT: print(s,ex[f"cuts_{s}"]); print(ex[f"walk_{s}"]["gates"]); print({k:(v["avg"],v["n"]) for k,v in ex[f"walk_{s}"]["usual"].items()}); print(ex[f"wins_{s}"]); print(ex[f"luck_{s}"][:3],ex[f"luck_{s}"][-3:]); print(ex[f"lean_{s}"][:6]); print(ex[f"imp_{s}"][:4],ex[f"impbase_{s}"]); print(ex[f"ha_{s}"]["England"],ex[f"harpw_{s}"])

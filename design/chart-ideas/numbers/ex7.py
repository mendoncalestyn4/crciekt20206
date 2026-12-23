import json, numpy as np, pandas as pd
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
from ccstats import analysis as A, extras as EX, playerdeep as PD
from ccstats.analysis import entry_scores
m=career.matches.set_index("match_id"); ex={}; rd=lambda v,n=2: None if v is None or not np.isfinite(float(v)) else round(float(v),n)
def add(d):
    d=d.copy()
    for c in ("date","season","section","winner","result_type","home","away"): d[c]=d.match_id.map(m[c])
    d["d"]=d.date.dt.strftime("%Y-%m-%d"); return d
b=add(career.batting[career.batting.did_bat.astype(bool)]); w=add(career.bowling[career.bowling.balls>0]); inn=add(career.innings); INT=["Tests","ODIs","T20Is"]
# 21 everybody's runs and wickets in a season, each format: where England's stand among them, and the season before
for s in INT:
    for y in ("2037","2038"):
        x=b[(b.section==s)&(b.season==y)]; g=x.groupby("player").agg(t=("team","last"),r=("runs","sum"),n=("runs","size"),o=("out","sum"),b=("balls","sum"),h=("runs",lambda v:int((v>=100).sum())),f=("runs",lambda v:int(((v>=50)&(v<100)).sum())),hi=("runs","max")).sort_values("r",ascending=False)
        z=w[(w.section==s)&(w.season==y)]; k=z.groupby("player").agg(t=("team","last"),w=("wickets","sum"),n=("wickets","size"),r=("runs","sum"),b=("balls","sum"),f=("wickets",lambda v:int((v>=5).sum())),hi=("wickets","max")).sort_values(["w","r"],ascending=[False,True])
        ex[f"bat_{s}_{y}"]=[[p,q.t,int(q.r),int(q.n),int(q.o),int(q.b),int(q.h),int(q.f),int(q.hi)] for p,q in g.head(400).iterrows()]
        ex[f"bowl_{s}_{y}"]=[[p,q.t,int(q.w),int(q.n),int(q.r),int(q.b),int(q.f),int(q.hi)] for p,q in k.head(300).iterrows()]
# 22 where runs come from, format by format, and what goes into a hundred
def mix(x): r=x.runs.sum(); return dict(f4=rd(400*x.fours.sum()/r,1),f6=rd(600*x.sixes.sum()/r,1),runs=int(r),b=int(x.balls.sum()),n=len(x))
ex["mix"]={s:dict(gates=mix(b[(b.section==s)&(b.player=="M Gates")]),usual=mix(b[(b.section==s)&(b.position<=7)])) for s in INT}
def hundred(x):
    h=x[x.runs>=100]; r=h.runs.sum(); return dict(n=len(h),balls=rd(100*h.balls.sum()/r,1),f4=rd(100*h.fours.sum()/r,2),f6=rd(100*h.sixes.sum()/r,2)) if len(h) else None
ex["hundred"]={s:dict(gates=hundred(b[(b.section==s)&(b.player=="M Gates")]),armstrong=hundred(b[(b.section==s)&(b.player=="M Armstrong")]),usual=hundred(b[(b.section==s)&(b.position<=7)])) for s in INT}
# 25 fifties into hundreds: everybody with 25 or more
T=b[b.section=="Tests"]; g=T[T.position<=7].groupby("player").agg(t=("team","last"),f=("runs",lambda v:int((v>=50).sum())),h=("runs",lambda v:int((v>=100).sum())),s=("runs",lambda v:int((v>=20).sum())),n=("runs","size"),q=("runs",lambda v:int((v>=150).sum())))
ex["convert"]=[[p,q.t,int(q.f),int(q.h),int(q.s),int(q.n),int(q.q)] for p,q in g[g.f>=25].iterrows()]
# 28 trouble, level, on top: the score against the usual one at that wicket
e=entry_scores(career); med=career.fow.assign(section=career.fow.match_id.map(m.section)).groupby(["section","wicket"]).score.median()
for s in INT:
    q=b[(b.section==s)&b.position.between(3,7)].merge(e,on=["match_id","innings_no","position"],how="left"); q=q[q.came_in_score.notna()&(q.came_in_wickets>0)]
    u=q.came_in_wickets.map(lambda k,s=s: med.get((s,int(k)),np.nan)); q["z"]=np.where(q.came_in_score<.6*u,"trouble",np.where(q.came_in_score>1.4*u,"top","level")); q["won"]=q.winner==q.team
    f=lambda x:{k:dict(n=len(v),avg=rd(v.runs.sum()/max(v.out.sum(),1),1),h=int((v.runs>=100).sum()),fi=int((v.runs>=50).sum()),won=int(v.won.sum()),at=int(v.came_in_score.median()),dn=int(v.came_in_wickets.median()),best=[int(v.runs.max()),bool(v.loc[v.runs.idxmax(),"out"]),v.loc[v.runs.idxmax(),"opposition"],v.loc[v.runs.idxmax(),"d"],int(v.loc[v.runs.idxmax(),"came_in_score"]),int(v.loc[v.runs.idxmax(),"came_in_wickets"])]) for k,v in x.groupby("z")}
    ex[f"state_{s}"]=dict(gates=f(q[q.player=="M Gates"]),usual=f(q))
# 33, 37 every side on every measure, each format; extras by kind
for s in INT:
    ids=list(m[(m.section==s)&(m.season=="2038")].index); tt=A.team_table(career,ids,"all"); tt=tt.set_index("team") if "team" in tt.columns else tt
    ex[f"teams_{s}"]={k:{c:rd(r[c],3) for c in ("win_pct","rpw_for","rr_for","first_innings_avg","rpw_against","rr_against","wkts_per_match")} for k,r in tt.iterrows()}
    st=EX.team_style(career,ids).set_index("team"); ex[f"style_{s}"]={k:{c:rd(r[c],3) for c in st.columns} for k,r in st.iterrows()}
    ii=inn[inn.match_id.isin(ids)]; g=ii.groupby("opposition").agg(by=("byes","sum"),lb=("leg_byes","sum"),wd=("wides","sum"),nb=("no_balls","sum")); n=ii.groupby("opposition").match_id.nunique()
    ex[f"extras_{s}"]={k:dict(n=int(n[k]),by=rd(r.by/n[k],2),lb=rd(r.lb/n[k],2),wd=rd(r.wd/n[k],2),nb=rd(r.nb/n[k],2)) for k,r in g.iterrows()}
# 30 where they finished in each match by impact
tid=list(m[(m.section=="Tests")].index); im=PD.match_impact(career,tid)
if im is not None:
    im=im.assign(rk=im.groupby("match_id").impact.rank(ascending=False,method="min")); q=im[im.player=="M Gates"].assign(season=lambda d:d.match_id.map(m.season)).sort_values("date")
    ex["place"]=[[r.match_id,str(r.date)[:10],r.season,rd(r.impact,1),int(r.rk),r.away if r.home=="England" else r.home,"W" if r.winner=="England" else "D" if not r.winner else "L"] for r in q.itertuples()]
# 39 England v India in Tests: the two batting orders and attacks
mm=set(m[(m.section=="Tests")&(((m.home=="England")&(m.away=="India"))|((m.home=="India")&(m.away=="England")))].index)
x=b[b.match_id.isin(mm)]; g=x.groupby(["team","player"]).agg(r=("runs","sum"),n=("runs","size"),o=("out","sum"),b=("balls","sum"),p=("position","median"),h=("runs",lambda v:int((v>=100).sum())),hi=("runs","max"),last=("d","max")).reset_index()
ex["vsbat"]=[[q.team,q.player,int(q.r),int(q.n),int(q.o),int(q.b),rd(q.p,1),int(q.h),int(q.hi),q["last"]] for _,q in g.iterrows()]
x=w[w.match_id.isin(mm)]; g=x.groupby(["team","player"]).agg(w=("wickets","sum"),n=("wickets","size"),r=("runs","sum"),b=("balls","sum"),f=("wickets",lambda v:int((v>=5).sum())),hi=("wickets","max"),last=("d","max")).reset_index()
ex["vsbowl"]=[[q.team,q.player,int(q.w),int(q.n),int(q.r),int(q.b),int(q.f),int(q.hi),q["last"]] for _,q in g.iterrows()]
json.dump(ex,open(OUT+"ex7.json","w"))
print({k:len(v) for k,v in ex.items()}); print(ex["mix"]); print(ex["hundred"]); print(ex["state_Tests"]); print(ex["extras_Tests"]["England"]); print((ex.get("place") or [])[:3])

import json, numpy as np, pandas as pd, collections
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
from ccstats import partnerships as PA, analysis as A, extras as EX, players as PL, winprob as WP, records as RC, teamplay as TP
from ccstats.analysis import entry_scores
m=career.matches.set_index("match_id"); ex={}; rd=lambda v,n=2: None if v is None or not np.isfinite(float(v)) else round(float(v),n)
def add(d):
    d=d.copy()
    for c in ("date","season","section","country","neutral","winner","result_type","home","away"): d[c]=d.match_id.map(m[c])
    d["d"]=d.date.dt.strftime("%Y-%m-%d"); return d
b=add(career.batting[career.batting.did_bat.astype(bool)]); w=add(career.bowling); inn=add(career.innings); INT=["Tests","ODIs","T20Is"]
T=b[b.section=="Tests"]; top=T[T.position<=7]; tid=list(m[m.section=="Tests"].index)
# 23 how batters get out: the usual, whole and by the score
K=["caught","bowled","lbw","run out","stumped"]; BANDS=[(0,9),(10,24),(25,49),(50,99),(100,999)]
o=top[top.out&top.how_out.isin(K)]; ex["how_usual"]=(o.how_out.value_counts(normalize=True)*100).round(1).to_dict()
ex["how_usual_band"]=[(o[o.runs.between(lo,hi)].how_out.value_counts(normalize=True)*100).round(1).to_dict() for lo,hi in BANDS]
# 24 the usual top-order batter each season, and how careers go: the average in the nth season
g=top.groupby("season").agg(r=("runs","sum"),o=("out","sum")); ex["usual_season"]={s:rd(r.r/r.o,1) for s,r in g.iterrows()}
s=T.groupby(["player","season"]).agg(r=("runs","sum"),o=("out","sum"),n=("runs","size")).reset_index().sort_values(["player","season"]); s["k"]=s.groupby("player").cumcount()+1; tot=s.groupby("player").agg(k=("k","max"),r=("r","sum"))
long=tot[(tot.k>=8)&(tot.r>=3000)].index; z=s[s.player.isin(long)].groupby("k").agg(r=("r","sum"),o=("o","sum"),n=("player","nunique")); ex["arc"]=dict(players=len(long),rows=[[int(k),rd(r.r/r.o,1),int(r.n)] for k,r in z.iterrows()])
# 25 the chance of getting out in each ten-run stretch, for every top-seven batter
def hazard(x):
    out=[]
    for lo in list(range(0,150,10)):
        a=x[x.runs>=lo]; dead=int(((a.runs<lo+10)&a.out).sum()); past=int((a.runs>=lo+10).sum()); out.append([lo,dead,dead+past])
    return out
ex["hazard_all"]=hazard(top); ex["reach_all"]=[[k,rd(100*(top.runs>=k).mean(),1)] for k in range(0,210,10)]
# 28 where they walked in: every Tests batter 3 to 7
e=entry_scores(career); q=T[T.position.between(3,7)].merge(e,on=["match_id","innings_no","position"],how="left"); q["sb"]=pd.cut(q.came_in_score,[-1,24,49,99,149,199,299,2000],labels=False)
z=q.groupby(["came_in_wickets","sb"]).agg(r=("runs","sum"),o=("out","sum"),n=("runs","size")); ex["entry_usual"]=[[int(k[0]),int(k[1]),rd(r.r/max(r.o,1),1),int(r.n)] for k,r in z.iterrows()]
# 29 what everybody in the top five averages against each side
z=T[T.position<=5].groupby("opposition").agg(r=("runs","sum"),o=("out","sum")); ex["opp_usual"]={k:rd(r.r/r.o,1) for k,r in z.iterrows()}
# 27 the usual at each place
z=T.groupby("position").agg(r=("runs","sum"),o=("out","sum")); ex["pos_usual"]={int(k):rd(r.r/max(r.o,1),1) for k,r in z.iterrows()}
# 33, 37 every side on every measure, Tests 2038
ids=[i for i in tid if m.season[i]=="2038"]; tt=A.team_table(career,ids,"all"); ex["teams38"]={k:{c:rd(r[c],3) for c in ("win_pct","rpw_for","rr_for","first_innings_avg","rpw_against","rr_against","wkts_per_match")} for k,r in tt.iterrows()} if "team" not in tt.columns else {r.team:{c:rd(r[c],3) for c in ("win_pct","rpw_for","rr_for","first_innings_avg","rpw_against","rr_against","wkts_per_match")} for _,r in tt.iterrows()}
st=EX.team_style(career,ids); ex["style38"]={r.team:{c:rd(r[c],3) for c in st.columns if c!="team"} for _,r in st.iterrows()}
# 35 England's stands in Tests 2038, and every side's average for each wicket
ps=PA.stands(career,ids); en=ps[ps.team=="England"]; ex["stands"]=[[int(r.wicket),int(r.runs),bool(r.unbroken),r.batter1,r.batter2,str(m.date[r.match_id])[:10],r.opposition,int(r.start) if hasattr(r,'start') else None,r.match_id] for r in en.itertuples()]
bw=PA.by_wicket(ps); ex["stands_usual"]={int(r.wicket):rd(r.average,1) for r in bw.itertuples()}; ex["stands_eng"]={int(r.wicket):rd(r.average,1) for r in PA.by_wicket(en).itertuples()}
ex["stands_teams"]={t:{int(r.wicket):rd(r.average,1) for r in PA.by_wicket(x).itertuples()} for t,x in ps.groupby("team")}
# 38 England v India, Tests: every meeting, who batted first and the totals
mm=m[(m.section=="Tests")&(((m.home=="England")&(m.away=="India"))|((m.home=="India")&(m.away=="England")))].sort_values("date"); I2=inn[inn.section=="Tests"]
def tots(i): x=I2[I2.match_id==i].sort_values("innings_no"); return [[r.team,int(r.runs),int(r.wickets)] for r in x.itertuples()]
ex["engind"]=[dict(id=i,d=str(r.date)[:10],first=r.batted_first,win=r.winner,res=r.result_type,at=r.home,t=tots(i)) for i,r in mm.iterrows()]
# 38 England in every format, batting first or second (all seasons)
fs=[]
for sec in INT:
    x=m[(m.section==sec)&((m.home=="England")|(m.away=="England"))&(m.result_type!="no result")]
    for f in (True,False):
        y=x[(x.batted_first=="England")==f]; fs.append([sec,"first" if f else "second",len(y),int((y.winner=="England").sum()),int(((y.winner!="")&(y.winner!="England")).sum())])
ex["firstsecond"]=fs
# 45 every England match with the chance before it
c=WP.chances_before(career,"England"); ex["chances"]=[[str(r.date)[:10],r.section,r.opponent,rd(r.win,1),rd(r.draw,1),rd(r.lose,1),r.outcome,r.match_id] for r in c.itertuples()]
# 47 every total of 600 or more in Tests
x=I2[I2.runs>=560]; ex["bigtotals"]=[[r.d,r.team,r.opposition,int(r.runs),int(r.wickets),bool(r.declared)] for r in x.sort_values("date").itertuples()]
# 49 T20Is: the score batting first and who won
x=m[(m.section=="T20Is")&(m.winner!="")]; f=inn[(inn.section=="T20Is")&(inn.batting_first.astype(bool))].set_index("match_id"); f=f[~f.index.duplicated()]
ex["first20"]=[[int(f.runs[i]),bool(m.winner[i]==f.team[i]),f.team[i]=="England",bool(m.rain[i]) if m.rain[i]==m.rain[i] else False] for i in x.index if i in f.index]
# 52 runs a wicket in each innings by country, and every fourth-innings chase
x=inn[(inn.section=="Tests")]; z=x.groupby(["country","innings_no"]).agg(r=("runs","sum"),k=("wickets","sum"),n=("runs","size")); ex["wear"]=[[k[0],int(k[1]),rd(r.r/max(r.k,1),1),int(r.n)] for k,r in z.iterrows()]
ch=[]
for i,x in I2.groupby("match_id"):
    x=x.sort_values("innings_no")
    if len(x)==4:
        r4=x.iloc[3]; tar=int(x[x.team!=r4.team].runs.sum()-x[(x.team==r4.team)&(x.innings_no<4)].runs.sum()+1); ch.append([tar,int(r4.runs),int(r4.wickets),"W" if m.winner[i]==r4.team else "L" if m.winner[i] else "D",r4.team,str(m.country[i])])
ex["chase4"]=ch
# 55 who carries: the share in every match of the leading carriers, and how the side does with and without them
topc,g=PL.carried(career,tid); ex["carry"]=[]
wt=T.merge(inn[["match_id","innings_no","runs"]].rename(columns={"runs":"tr"}),on=["match_id","innings_no"])
for r in g.head(14).itertuples():
    x=wt[wt.player==r.player]; y=x.groupby("match_id").agg(r=("runs","sum"),t=("tr","sum"),team=("team","last"),win=("winner","last")).reset_index(); big=x[x.runs>=50]; low=x[x.runs<25]
    ex["carry"].append(dict(player=r.player,team=r.team,share=rd(r.share,2),innings=int(r.innings),runs=int(r.runs),team_runs=int(r.team_runs),big=[len(big),rd(big.tr.mean(),0)],low=[len(low),rd(low.tr.mean(),0)],match=[rd(100*q.r/max(q.t,1),1) for q in y.itertuples()]))
json.dump(ex,open(OUT+"ex2.json","w")); print({k:(len(v) if hasattr(v,'__len__') else v) for k,v in ex.items()}); print(ex["how_usual"],ex["arc"]["players"],ex["arc"]["rows"][:14]); print(ex["firstsecond"]); print(ex["teams38"]["England"],ex["style38"]["England"]); print(ex["stands"][0],ex["stands_eng"],ex["stands_usual"]); print(ex["carry"][0]["share"],ex["carry"][0]["player"],len(ex["chase4"]),ex["chances"][-1],ex["engind"][-1]); print(ex["hazard_all"]); print(ex["opp_usual"],ex["pos_usual"])

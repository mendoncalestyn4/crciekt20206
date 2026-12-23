import json
OUT="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas/data/"
from ccstats import luckgroups as LG
from server import round9 as R9
r=LG.rows(career,"Tests")["bat"]; print([c for c in r.columns if c in ('first','venue','outcome','strength','host','slot','clutch','situation')], r.strength.unique(), r.venue.unique())
J={}
for by,which in (("first","Batting first"),("venue","away"),("strength","Stronger half"),("outcome","won")):
    try:
        j=LG.judge(career,("Tests",),"M Gates","bat",by,which,None); J[by]={k:(float(v) if isinstance(v,(int,float)) or hasattr(v,'item') else v) for k,v in j.items()}
    except Exception as e: print(by,type(e).__name__,e)
print(J); d=json.load(open(OUT+"ex.json")); d["judge"]=J; json.dump(d,open(OUT+"ex.json","w"))
print({k:R9.split_mark(career,("Tests",),"M Gates","bat",k,w,None) for k,w in (("first","Batting first"),("venue","away"),("strength","Stronger half"))})

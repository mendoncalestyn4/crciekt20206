"""photos.json for one chart: python mkphotos.py n "name" "where" now1,now2 "A title" "B title" ..."""
import json, sys
n, name, where, now, *ideas = sys.argv[1:]
H="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas"
json.dump(dict(now=H+"/now", ideas=H+"/out", charts=[dict(n=int(n), name=name, where=where, now=[f"{x}.png" for x in now.split(",")], ideas=[[i.split(" ",1)[0], i.split(" ",1)[1]] for i in ideas], cap=1.25)]), open(f"{H}/p{n}.json","w"))

#!/bin/bash
# labelled photos of a second round: ph.sh NUMBER "E=Title" "F=Title" ...   (the original first)
H=/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas; n=$1; shift
python3 - "$n" "$@" <<'PY'
import json, sys
H="/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas"
n=sys.argv[1]; d=json.load(open(f"{H}/p{n}.json"))
for c in d["charts"]:
    c["ideas"]=[[*a.split("=",1), "Better idea" if len(a.split("=")[0])==1 else "New"] for a in sys.argv[2:]]
json.dump(d,open(f"{H}/q{n}.json","w"))
PY
cd $H; mkdir -p photos2; timeout 100 python3 -I /home/user/crciekt20206/design/chart-ideas/photo.py $H/q$n.json $H/photos2 $n

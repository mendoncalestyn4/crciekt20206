#!/bin/bash
# farm.sh PARTS "COMMAND" [os] [browser true/false] [minutes]: one command on several of GitHub's machines (.github/workflows/deep.yml), each with its {part} of {parts}.
# farm.sh get RUN FOLDER: what the machines of that run wrote, fetched into FOLDER/part-N/.   farm.sh how RUN: how each machine is doing.
R=repos/mendoncalestyn4/crciekt20206
case "$1" in
  get) mkdir -p "$3"; gh api "$R/actions/runs/$2/jobs?per_page=100" --jq '.jobs[] | select(.name | startswith("part")) | [.id, (.name | gsub("[^0-9]"; ""))] | @tsv' | while read -r id n; do
         mkdir -p "$3/part-$n"; gh api "$R/actions/jobs/$id/logs" > "$3/part-$n/log.txt"
         python3 -I - "$3/part-$n" <<'P'
import base64, io, sys, tarfile
from pathlib import Path
d = Path(sys.argv[1])
lines = (d / "log.txt").read_text(encoding="utf-8", errors="replace").splitlines()
text = "".join(x.split("OUT:", 1)[1] for x in lines if "Z OUT:" in x[:40])
(d / "log.txt").write_text("\n".join(x for x in lines if "Z OUT:" not in x[:40]))
if text:
    tarfile.open(fileobj=io.BytesIO(base64.b64decode(text)), mode="r:xz").extractall(d, filter="data")
P
       done; ls "$3" | wc -l;;
  how) gh api "$R/actions/runs/$2/jobs?per_page=100" --jq '.jobs[] | [.name,.status,.conclusion] | @tsv' | sort | awk '{c[$0]++; l[$0]=$0} END {for (k in l) print l[k]}' | sort -V;;
  *) before=$(gh api "$R/actions/workflows/deep.yml/runs?per_page=1" --jq '.workflow_runs[0].id // 0' 2>/dev/null)
     gh api -X POST $R/actions/workflows/deep.yml/dispatches -f ref=claude/cricket-captain-rebuild-c8v4dp -f "inputs[command]=$2" -f "inputs[parts]=$1" -f "inputs[os]=${3:-ubuntu-latest}" -F "inputs[browser]=${4:-false}" -f "inputs[minutes]=${5:-300}" || exit 1
     for _ in 1 2 3 4 5 6 7 8 9 10; do sleep 3; now=$(gh api "$R/actions/workflows/deep.yml/runs?per_page=1" --jq '.workflow_runs[0].id // 0'); [ "$now" != "$before" ] && break; done; echo "$now";;
esac

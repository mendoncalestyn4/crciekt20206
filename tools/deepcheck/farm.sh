#!/bin/bash
# farm.sh PARTS "COMMAND" [os] [browser true/false] [minutes]: one command on several of GitHub's machines (.github/workflows/deep.yml), each with its {part} of {parts}.
# farm.sh get RUN FOLDER: what the machines of that run wrote, fetched into FOLDER/part-N/.   farm.sh how RUN: how each machine is doing.
R=repos/mendoncalestyn4/crciekt20206
case "$1" in
  get) mkdir -p "$3"; gh api "$R/actions/runs/$2/artifacts?per_page=100" --jq '.artifacts[] | [.id,.name] | @tsv' | while read -r id name; do
         gh api "$R/actions/artifacts/$id/zip" > "$3/$name.zip" && mkdir -p "$3/$name" && python3 -I -m zipfile -e "$3/$name.zip" "$3/$name" && rm "$3/$name.zip"; done; ls "$3" | wc -l;;
  how) gh api "$R/actions/runs/$2/jobs?per_page=100" --jq '.jobs[] | [.name,.status,.conclusion] | @tsv' | sort | awk '{c[$0]++; l[$0]=$0} END {for (k in l) print l[k]}' | sort -V;;
  *) before=$(gh api "$R/actions/workflows/deep.yml/runs?per_page=1" --jq '.workflow_runs[0].id // 0' 2>/dev/null)
     gh api -X POST $R/actions/workflows/deep.yml/dispatches -f ref=claude/cricket-captain-rebuild-c8v4dp -f "inputs[command]=$2" -f "inputs[parts]=$1" -f "inputs[os]=${3:-ubuntu-latest}" -F "inputs[browser]=${4:-false}" -f "inputs[minutes]=${5:-300}" || exit 1
     for _ in 1 2 3 4 5 6 7 8 9 10; do sleep 3; now=$(gh api "$R/actions/workflows/deep.yml/runs?per_page=1" --jq '.workflow_runs[0].id // 0'); [ "$now" != "$before" ] && break; done; echo "$now";;
esac

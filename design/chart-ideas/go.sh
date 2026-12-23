#!/bin/bash
# draw these ideas and put them on one sheet: go.sh NAME key key ...
H=/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/ideas; n=$1; shift
cd $H; timeout 100 python3 render.py $H/out "$@" 2>&1 | grep -v "drawn"; python3 -I /home/user/crciekt20206/design/chart-ideas/sheet.py $H/sh_$n.png $(for k in "$@"; do echo $H/out/$k.png; done)

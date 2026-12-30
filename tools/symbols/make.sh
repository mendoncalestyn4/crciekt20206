#!/bin/bash
# make.sh WORKDIR : the site's symbols (Set 3, the owner's pick of 30 December) made again from the pictures and drawings: web/src/fonts/symbols.woff2.
# Needs a Python of its own with fonttools brotli potracer numpy scipy pillow (never installed with the site) as $PY, and one with playwright as $SHOOT.
cd "$(dirname "$0")"; W=$1; mkdir -p "$W"; PY=${PY:-python3}; SHOOT=${SHOOT:-python3}
$PY draw.py "$W/svg" && $SHOOT shoot.py "$W/png" "$W"/svg/*.svg || exit 1
ls pics/*.png | split -n r/2 - "$W/pics-"; ls "$W"/png/*.png | split -n r/2 - "$W/drawn-"
for k in pics-aa pics-ab drawn-aa drawn-ab; do $PY trace.py "$W/$k.json" $(cat "$W/$k") & done; wait
mkdir -p ../../web/src/fonts; $PY font.py ../../web/src/fonts/symbols.woff2 names.json "$W"/{pics-aa,pics-ab,drawn-aa,drawn-ab}.json
python3 faces.py

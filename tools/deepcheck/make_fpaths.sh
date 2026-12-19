#!/bin/sh
# Every page address of Settings → All features (web/src/features.ts) into fpaths.json, for pages.py.
set -e
cd "$(dirname "$0")/../../web"
cat > /tmp/fpaths_$$.ts <<'TS'
import { FEATURES } from "../web/src/features";
console.log(JSON.stringify([...new Set((FEATURES as any[]).map((f) => f.to))]));
TS
cp /tmp/fpaths_$$.ts src/.fpaths_tmp.ts && sed -i 's#"../web/src/features"#"./features"#' src/.fpaths_tmp.ts
npx esbuild src/.fpaths_tmp.ts --bundle --platform=node --log-level=error | node > ../tools/deepcheck/fpaths.json
rm -f src/.fpaths_tmp.ts /tmp/fpaths_$$.ts

#!/usr/bin/env bash
# One-command rebuild of the glitch_filter block evidence.
#
#   layout-plan execute -> glitch_filter.generated.gds (what klt generates)
#   refine.py           -> glitch_filter.gds          (capacitor landing and port labels)
#   klt drc             -> drc.report.json             (exits 3 on any violation)
#   klt lvs             -> lvs.report.json             (exits 3 on any mismatch)
#
# Every step runs locally and takes seconds. Exit 0 means: regenerated, DRC
# clean and LVS match. Any other exit names the failing step.
set -euo pipefail

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# klt is a Python launcher; its interpreter carries the klayout.db build that
# wrote the GDS, so refine.py runs under that same interpreter.
KLT_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
if [ -x "$KLT_PY" ]; then
  KLAYOUT_DB_PY="$KLT_PY"
else
  KLAYOUT_DB_PY=python3
fi

echo "klt: $(klt --version)"
echo "klayout.db interpreter: $KLAYOUT_DB_PY"

klt layout-plan execute layout_plan.json --format json > layout_plan.report.json
echo "layout-plan execute: exit 0 (every net routed, every netlist net mapped)"

"$KLAYOUT_DB_PY" refine.py glitch_filter.generated.gds glitch_filter.gds

klt drc --deck sky130 --pdk sky130A --top glitch_filter --format json \
  -o drc.report.json glitch_filter.gds > /dev/null
echo "klt drc: clean (drc.report.json)"

klt lvs lvs.json --format json -o lvs.report.json > /dev/null
echo "klt lvs: match (lvs.report.json)"

klt stats --geometry-digest --format json glitch_filter.gds \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print("geometry digest:", d["geometry_digest"], "bbox_um:", d["bbox_um"])'

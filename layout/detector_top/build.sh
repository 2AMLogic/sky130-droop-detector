#!/usr/bin/env bash
# One-command rebuild of the detector_top assembly evidence.
#
#   klt gen-compose  -> composed.generated.gds  (what klt generates: placement + routing)
#   refine.py        -> ../detector_top.gds     (label set reduced to the eight ports)
#   klt drc          -> drc.report.json          (exits 3 on any violation)
#   klt lvs          -> lvs.report.json          (exits 3 on any mismatch)
#   klt stats/cells  -> stats.report.json, cells.report.json
#   klt economy      -> economy.report.json (plan-view utilization and whitespace)
#   replay           -> klt drc/lvs --check <report> --rerun
#
# Needs klt on PATH and a discoverable sky130A install (klt pdk list). Every
# step runs locally and takes well under a minute. Exit 0 means: regenerated,
# every net routed, DRC clean, LVS match and both reports replay. Any other
# exit names the failing step.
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

klt gen-compose compose.json --format json > compose.report.json
echo "klt gen-compose: exit 0 (every net routed, every leg landed on its block)"

"$KLAYOUT_DB_PY" refine.py composed.generated.gds ../detector_top.gds

klt drc --deck sky130 --pdk sky130A --top detector_top --format json \
  -o drc.report.json ../detector_top.gds > /dev/null
echo "klt drc: clean (drc.report.json)"

klt lvs lvs.json --format json -o lvs.report.json > /dev/null
echo "klt lvs: match (lvs.report.json)"

# klt stats/cells record the path as given, so run them from the repository
# root to cite the stream the way the DRC report does (layout/detector_top.gds).
( cd ../.. && klt stats --geometry-digest --format json layout/detector_top.gds \
    > layout/detector_top/stats.report.json )
( cd ../.. && klt cells --format json layout/detector_top.gds \
    > layout/detector_top/cells.report.json )
( cd ../.. && klt economy --top detector_top --format json layout/detector_top.gds \
    > layout/detector_top/economy.report.json )
python3 -c 'import json,sys; d=json.load(open("stats.report.json")); print("geometry digest:", d["geometry_digest"], "bbox_um:", d["bbox_um"])'

klt drc --check drc.report.json --rerun
klt lvs --check lvs.report.json --rerun

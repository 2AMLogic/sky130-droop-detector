#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
source ../klt-python.sh
"$KLAYOUT_DB_PY" generate.py
klt drc threshold_ref.gds --deck sky130 --pdk sky130A --top threshold_ref \
    --format json -o drc.report.json >/dev/null
klt lvs lvs.json --format json -o lvs.report.json >/dev/null
klt drc --check drc.report.json --rerun
klt lvs --check lvs.report.json --rerun

#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
python_bin=$(head -n 1 "$(command -v klt)")
python_bin=${python_bin#\#!}
if [[ ! -x "$python_bin" ]]; then
    python_bin=python3
fi
"$python_bin" generate.py
klt drc threshold_ref.gds --deck sky130 --pdk sky130A --top threshold_ref \
    --format json -o drc.report.json >/dev/null
klt lvs lvs.json --format json -o lvs.report.json >/dev/null
klt drc --check drc.report.json --rerun
klt lvs --check lvs.report.json --rerun

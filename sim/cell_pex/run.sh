#!/usr/bin/env bash
# Usage: run.sh {screen|nominal|filter|comparator} OUTPUT_DIR [SCREEN_JSON]
# screen submits the comparator schematic PVT box to the batch fleet.
# comparator reads its verified corners; nominal runs only the two tt taps.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
KLT="$(realpath "$(command -v "$KLT")")"
export KLT SIM_NGSPICE_THREADS PDK_ROOT="$root" PDK="$variant"
PDK_PIN="$(realpath "$pin")"
export PDK_PIN MODEL_LIBRARY="$lib"
exec python3 -I "$here/bench.py" "$@"

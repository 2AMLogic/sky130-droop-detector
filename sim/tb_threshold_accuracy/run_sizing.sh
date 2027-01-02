#!/usr/bin/env bash
# DR-008 sizing screen at one corner: code-00 trip and idle current of 16 combinations of
# comparator XM8 length and threshold_ref XR2 length (gen_sizing.py), in one ngspice run.
# DC only, reference + comparator + filter, without the flag logic. A screen for choosing a
# size, not evidence for a spec row: run.sh and sim/tb_iq are those benches.
# Env: PROC (default tt), TEMP_C (default 27), VSUP (default 3.3), RECORD (default stdout),
#      PDK_ROOT, KLT, PDK_PIN as in run.sh; NEGCTL_DROP=<key> removes that result (must exit 3).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
PROC="${PROC:-tt}"; TEMP_C="${TEMP_C:-27}"; VSUP="${VSUP:-3.3}"
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
net="$sim/../design/detector_top.spice"
sim_workdir
python3 -I "$here/gen_sizing.py" "$net" "$lib" "$PROC" "$TEMP_C" "$VSUP" > "$work/tb.spice"
[ -z "${NEGCTL_DROP:-}" ] || sed -i "/RESULT $NEGCTL_DROP =/d" "$work/tb.spice"
reference_run "$work/tb.spice" "$work/ngspice.log"
# The expected pairs are listed here, not read back from the deck, so a result the deck
# never asks for is missing rather than unnoticed.
pairs=()
for r in 36 35 34 33; do for m in 0p5 0p7 0p8 1; do pairs+=("m${m}_r$r"); done; done
require_results "$work/ngspice.log" "${pairs[@]/#/iq_}" "${pairs[@]/#/trip_}"
pdk_model_files "$PROC" "$work/files"
{
  echo "label: SIMULATED (not measured); testbench sim/tb_threshold_accuracy/run_sizing.sh + gen_sizing.py; corner $PROC, $TEMP_C C, detector supply $VSUP V; code 00; sizing screen, no row verdict"
  echo "stimulus: monitored rail = IDEAL DC SOURCE; current at 1.8 V; trip = filter output at half the supply on a 1.84 -> 1.60 V sweep, 0.5 mV steps"
  pdk_record_header netlist_sha256 "$net" design/detector_top.spice
  echo "results (XM8 and XR2 lengths in um; reference + comparator + filter):"
  for k in "${pairs[@]}"; do
    m="${k%_r*}"; m="${m#m}"
    printf '  XM8 L=%s XR2 L=%s: idle %.3f uA; trip %.5f V\n' "${m/p/.}" "${k#*_r}" "$(get "iq_$k")" "$(get "trip_$k")"
  done
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"

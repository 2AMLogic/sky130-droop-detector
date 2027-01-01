#!/usr/bin/env bash
# DR-008 sizing screen at one corner: code-00 trip and idle current of 16 combinations of
# comparator XM8 length and threshold_ref XR2 length (gen_sizing.py), in one ngspice run.
# DC only, reference + comparator + filter, without the flag logic. A screen for choosing a
# size, not evidence for a spec row: run.sh and sim/tb_iq are those benches.
# Env: PROC (default tt), TEMP_C (default 27), VSUP (default 3.3), RECORD (default stdout),
#      PDK_ROOT, KLT, PDK_PIN as in run.sh.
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
ngspice_run "$work/tb.spice" "$work/ngspice.log"
mapfile -t keys < <(sed -n 's/^echo "RESULT \([a-z0-9_]*\) = .*/\1/p' "$work/tb.spice")
require_results "$work/ngspice.log" "${keys[@]}"
pdk_model_files "$PROC" "$work/files"
{
  echo "label: SIMULATED (not measured); testbench sim/tb_threshold_accuracy/run_sizing.sh + gen_sizing.py; corner $PROC, $TEMP_C C, detector supply $VSUP V; code 00; sizing screen, no row verdict"
  echo "stimulus: monitored rail = IDEAL DC SOURCE; current at 1.8 V; trip = filter output at half the supply on a 1.84 -> 1.60 V sweep, 0.5 mV steps"
  pdk_record_header netlist_sha256 "$net" design/detector_top.spice
  echo "results (XM8 and XR2 lengths in um; reference + comparator + filter):"
  for key in "${keys[@]}"; do
    [[ $key == iq_* ]] || continue
    k="${key#iq_}"; m="${k%_r*}"; m="${m#m}"
    printf '  XM8 L=%s XR2 L=%s: idle %.3f uA; trip %.5f V\n' "${m/p/.}" "${k#*_r}" "$(get "$key")" "$(get "trip_$k")"
  done
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"

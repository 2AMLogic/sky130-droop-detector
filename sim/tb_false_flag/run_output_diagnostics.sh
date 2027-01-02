#!/usr/bin/env bash
# Reproduce W5 up-step or netlist-derived W1 output peaks from DR-004.
# Env: PROC / TEMP_C / VSUP (tt / 27 / 3.3), LOAD_FF (100 or 0), SEED
# (optional positive ngspice seed), PDK_ROOT, KLT. Results go to stdout.
set -euo pipefail
case "${1:-}" in
  w5) windows=(w5_env_up w5_ideal_up) ;;
  w1) windows=(net_w1) ;;
  *) echo "Usage: $0 w5|w1" >&2; exit 2 ;;
esac
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
PROC="${PROC:-tt}"; TEMP_C="${TEMP_C:-27}"; VSUP="${VSUP:-3.3}"
LOAD_FF="${LOAD_FF:-100}"
SEED="${SEED:-}"
[[ "$LOAD_FF" == 100 || "$LOAD_FF" == 0 ]] || { echo "FAIL: LOAD_FF must be 100 or 0" >&2; exit 2; }
[[ -z "$SEED" || "$SEED" =~ ^[1-9][0-9]*$ ]] || { echo "FAIL: SEED must be a positive integer" >&2; exit 2; }

# shellcheck source=sim/lib/pdk_pin.sh
. "$sim/lib/pdk_pin.sh"
# shellcheck source=sim/lib/ngspice_run.sh
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
sim_workdir
net="$sim/../design/detector_top.spice"
ldo="$sim/tb_rail_model_check/ldo_3v3in_1v8out.spice"
provenance=(netlist_sha256 "$net" design/detector_top.spice
            driver_sha256 "$here/run_output_diagnostics.sh" sim/tb_false_flag/run_output_diagnostics.sh)
if [[ "$1" == w5 ]]; then
  template="$work/envelope.spice"
  python3 -I "$here/gen_envelope_ff.py" "$template" --w5-sticky >/dev/null
  provenance+=(generator_sha256 "$here/gen_envelope_ff.py" sim/tb_false_flag/gen_envelope_ff.py
               rail_envelope_sha256 "$sim/rail_envelope/rail_envelope.py" sim/rail_envelope/rail_envelope.py)
else
  template="$here/tb_false_flag_netlist.spice"
  provenance+=(testbench_sha256 "$template" sim/tb_false_flag/tb_false_flag_netlist.spice
               ldo_netlist_sha256 "$ldo" sim/tb_rail_model_check/ldo_3v3in_1v8out.spice)
fi

sed "s#__PDK_LIB__#$lib#;s#__NETLIST__#$net#;s#__LDO__#$ldo#;s#__PROC__#$PROC#;s#__TEMP__#$TEMP_C#;s#__VSUP__#$VSUP#" "$template" |
  awk -v load="$LOAD_FF" '
    /^\.control$/ && load {
      for (i = 0; i < 4; i++) {
        printf "Cload_live%d l%d 0 %sf\n", i, i, load
        printf "Cload_sticky%d st%d 0 %sf\n", i, i, load
      }
    }
    { print }
  ' > "$work/deck.spice"
reference_prepare "$work/deck.spice"
sim_thread_cap "$work/deck.spice"
log="$work/ngspice.log"
# Mismatch parameters are evaluated at deck load, before its .control runs.
{
  if [[ -n "$SEED" ]]; then printf 'setseed %s\n' "$SEED"; fi
  printf 'source deck.spice\nquit\n'
} | (cd "$work" && ngspice -n -p) >"$log" 2>&1 || ngspice_log_fail "ngspice exited non-zero; log:" "$log"
SIM_NGSPICE_THREADS_USED="$SIM_NGSPICE_THREADS"

keys=()
for window in "${windows[@]}"; do
  keys+=("${window}_vmin" "${window}_vmax")
  for output in live sticky; do
    for level in 0 1 2 3; do keys+=("${window}_${output}_l${level}"); done
  done
done
reference_check "$work/deck.spice" "$log"
require_results "$log" "${keys[@]}"
pdk_model_files "$PROC" "$work/files"
{
  printf 'label: SIMULATED (not measured); %s output diagnostic; corner %s, %s C, detector supply %s V\n' "$1" "$PROC" "$TEMP_C" "$VSUP"
  printf 'testbench: sim/tb_false_flag/run_output_diagnostics.sh %s\n' "$1"
  printf 'load: %s fF to ground per live and sticky output\n' "$LOAD_FF"
  printf 'seed: %s\n' "${SEED:-not set}"
  pdk_record_header "${provenance[@]}"
  printf '\nresults (V):\n'
  for key in "${keys[@]}"; do printf '  %s = %s\n' "$key" "$(result_of "$log" "$key")"; done
} > "$work/record"
cat "$work/record"

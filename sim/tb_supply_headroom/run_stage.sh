#!/usr/bin/env bash
# Isolate flag_f -> live on the level-00, no-sag supply-headroom fixture.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
. "$sim/lib/levels.sh"
pdk_pin_resolve
levels_load
sim_workdir

net="$sim/../design/detector_top.spice"
read -r _ threshold s0 s1 <<<"${lv_rows[0]}"
overdrive="$(awk -v v="$threshold" 'BEGIN{printf "%.4f", v-0.1}')"
keys=()
for supply in 3.30 2.97; do
  key="${supply/./p}"
  cat >> "$work/cases" <<EOF
alter Vs0 dc = $s0
alter Vs1 dc = $s1
alter Vdd pulse = [ $supply $supply 90n 10n 10n 100n 1u ]
alter Vrail pulse = [ 1.8 $overdrive 100n 1n 1n 60n 1u ]
tran 0.05n 300n
meas tran fl find v(xdut.flag_f) at=85n
meas tran fh find v(xdut.flag_f) at=160n
meas tran vl find v(live) at=85n
meas tran vh find v(live) at=160n
let fmid = (fl+fh)/2
let vmid = (vl+vh)/2
meas tran tf when v(xdut.flag_f)=\$&fmid rise=1 from=95n
meas tran tv when v(live)=\$&vmid rise=1 from=95n
let stage_ns = (tv-tf)*1e9
let total_ns = (tv-101n)*1e9
echo "RESULT ${key}_stage = \$&stage_ns"
echo "RESULT ${key}_total = \$&total_ns"
echo "RESULT ${key}_voh = \$&vh"
EOF
  keys+=("${key}_stage" "${key}_total" "${key}_voh")
done
detector_cases_run "$net" "$work/cases" tt 27 'fl|fh|vl|vh|tf|tv' "${keys[@]}"
pdk_model_files tt "$work/files"
{
  echo "label: SIMULATED, tt / 27 C, code 00, no supply sag, 100 fF on live."
  echo "stimulus: tb_supply_headroom droop fixture, 1.8 V to $overdrive V, 1 ns edge, full overdrive at 101 ns."
  echo "timing: rising 50% of each node's 85-to-160 ns swing; stage = flag_f to live; total = full overdrive to live."
  pdk_record_header netlist_sha256 "$net" design/detector_top.spice \
    testbench_sha256 "$here/run_stage.sh" sim/tb_supply_headroom/run_stage.sh \
    fixture_sha256 "$sim/lib/detector_top_cases.spice" sim/lib/detector_top_cases.spice
  for supply in 3.30 2.97; do
    key="${supply/./p}"
    awk -v v="$(get "${key}_voh")" 'BEGIN{exit !(v>=1.44 && v<=1.95)}' || exit 3
    echo "  $supply V: stage $(get "${key}_stage") ns, total $(get "${key}_total") ns, VOH $(get "${key}_voh") V"
  done
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"

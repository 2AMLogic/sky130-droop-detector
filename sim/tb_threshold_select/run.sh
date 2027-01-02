#!/usr/bin/env bash
# tb_threshold_select: static trip level per select code of design/threshold_ref.spice.
# Single corner (tt, 27 C), local ngspice. Fails closed on a missing/mismatched
# PDK pin, a missing result, or non-monotonic levels. Writes a SIMULATED record.
# Env: PDK_ROOT (optional, passed to klt), KLT (default: klt), RECORD (output path),
#      PDK_PIN (pin file, default sim/pdk.json; overridden for negative controls).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
net="$sim/../design/threshold_ref.spice"
[ -r "$net" ] || { echo "FAIL: netlist unreadable: $net" >&2; exit 2; }
sim_workdir
sed "s#__PDK_LIB__#$lib#;s#__NETLIST__#$net#" "$here/tb_threshold_select.spice" > "$work/tb.spice"
reference_run "$work/tb.spice" "$work/ngspice.log"

require_results "$work/ngspice.log" vref_v iq_ua vtrip_l0 vtrip_l1 vtrip_l2 vtrip_l3
awk -v a="$(get vtrip_l0)" -v b="$(get vtrip_l1)" -v c="$(get vtrip_l2)" -v d="$(get vtrip_l3)" \
  'BEGIN{exit !(a>b && b>c && c>d)}' || { echo "FAIL: levels not strictly decreasing with select code" >&2; exit 3; }

# Model files the netlist pulls in: the lib itself plus the tt-section includes.
pdk_model_files tt "$work/files"
rec="${RECORD:-/dev/stdout}"
. "$sim/lib/levels.sh"
levels_load
nom=("${lv_v[@]}")
{
  echo "label: SIMULATED (not measured); testbench sim/tb_threshold_select/tb_threshold_select.spice; corner tt, 27 C, detector supply 3.3 V"
  echo "stimulus: monitored rail = IDEAL SOURCE (DC sweep); comparator = ideal behavioural source (no offset), so vtrip is the selected tap voltage"
  pdk_record_header netlist_sha256 "$net" design/threshold_ref.spice
  echo "results:"
  echo "  vref_v = $(get vref_v)"
  echo "  iq_ua (whole threshold_ref, code 00, 3.3 V, op) = $(get iq_ua)"
  echo "  target band: +/-27 mV (+/-1.5% of 1.8 V); fallback band: +/-54 mV (+/-3%); no verdict for spec row 5 is made here (single corner, ideal comparator)"
  for i in 0 1 2 3; do
    v="$(get vtrip_l$i)"
    awk -v i="$i" -v v="$v" -v n="${nom[$i]}" 'BEGIN{dm=(v-n)*1e3; printf "  vtrip_l%d = %.5f V; nominal %.3f V; delta %+.2f mV = %+.3f %% of 1.8 V\n", i, v, n, dm, dm/18}'
  done
} > "$work/record"
cat "$work/record" > "$rec"

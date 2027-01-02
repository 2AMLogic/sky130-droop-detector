#!/usr/bin/env bash
# One tt / TEMP_C (default 27) / VSUP (default 3.3) corner. Run the pre-biased collapse and the cold
# power-up separately so the collapse resolves a 5 ns edge and start-up
# begins at the actual 0 V operating point. Both use the loaded code-00 DUT.
# NEGCTL_DROP=<result key> removes one measurement before validation.
# NEGCTL_PIN_GAIN=<gain> scales both start-up flag voltages by an ideal source behind the loaded
# pins (1.5 overdrives a high flag and leaves a low one low), so the 1.95 V ceiling must fail.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
VSUP="${VSUP-3.3}"
TEMP_C="${TEMP_C-27}"
if [[ ! $VSUP =~ ^([0-9]+([.][0-9]*)?|[.][0-9]+)$ || $VSUP != *[1-9]* ]]; then
  echo "FAIL: VSUP must be a positive decimal voltage" >&2
  exit 3
fi
if [[ ! $TEMP_C =~ ^-?[0-9]+([.][0-9]+)?$ ]]; then
  echo "FAIL: TEMP_C must be a decimal temperature in degrees C" >&2
  exit 3
fi
if [[ -n ${NEGCTL_PIN_GAIN:-} && ! $NEGCTL_PIN_GAIN =~ ^[0-9]+([.][0-9]+)?$ ]]; then
  echo "FAIL: NEGCTL_PIN_GAIN must be a decimal gain" >&2
  exit 3
fi
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
net="$sim/../design/detector_top.spice"
sim_workdir
for leg in loaded startup; do
  sed "s#__PDK_LIB__#$lib#;s#__NETLIST__#$net#;s#__VSUP__#$VSUP#g;s#__TEMP__#$TEMP_C#" \
    "$here/tb_$leg.spice" > "$work/$leg.spice"
  if [[ $leg == startup && -n ${NEGCTL_PIN_GAIN:-} ]]; then
    sed -i "s/^\(Xdut .*\) live sticky detector_top$/\1 pin_live pin_sticky detector_top\nElive live 0 pin_live 0 $NEGCTL_PIN_GAIN\nEsticky sticky 0 pin_sticky 0 $NEGCTL_PIN_GAIN/;s/^Cl live /Cl pin_live /;s/^Cs sticky /Cs pin_sticky /" "$work/$leg.spice"
    grep -q '^Elive ' "$work/$leg.spice" || { echo "FAIL: NEGCTL_PIN_GAIN did not apply" >&2; exit 3; }
  fi
  if [[ $leg == startup ]]; then
    ngspice_run "$work/$leg.spice" "$work/$leg.log"
  else
    reference_run "$work/$leg.spice" "$work/$leg.log"
  fi
  if grep -Eiq 'measure.*failed|simulation\s+interrupted|tran simulation\(s\) aborted' "$work/$leg.log"; then
    ngspice_log_fail "incomplete $leg analysis" "$work/$leg.log"
  fi
  if [[ -n ${NEGCTL_DROP:-} ]]; then
    sed -i "/^RESULT ${NEGCTL_DROP} = /d" "$work/$leg.log"
  fi
done
loaded="$work/loaded.log"
for node in vref vth; do
  require_results "$loaded" "${node}_base" "${node}_min_mv" "${node}_max_mv" "${node}_end_mv"
done
require_results "$loaded" rail_before rail_after
require_results "$RESULT_LOG" cold_ref ready_ref ready_ref_max ready_tap settled_ref settled_tap \
  ramp_live_min up_live_max latched_min cleared_max live_peak sticky_peak
pdk_model_files tt "$work/files"
verdict=pass
# Compare power-up to the independently pre-biased DUT at the same rail.
# The reference must stay within +/-5 % of that value before the rail is enabled and within 1 mV (a
# fixture settling tolerance) after it. The output limits come from row 10: VOH, VOL, and the
# 1.95 V ceiling on both pins from the first supply ramp to the end of the run.
awk -v before="$(result_of "$loaded" rail_before)" -v after="$(result_of "$loaded" rail_after)" \
    -v ref="$(result_of "$loaded" vref_base)" -v tap="$(result_of "$loaded" vth_base)" \
    -v cold="$(get cold_ref)" -v ready="$(get ready_ref)" -v top="$(get ready_ref_max)" -v bias="$(get ready_tap)" \
    -v onref="$(get settled_ref)" -v ontap="$(get settled_tap)" \
    -v ramp="$(get ramp_live_min)" -v idle="$(get up_live_max)" \
    -v held="$(get latched_min)" -v cleared="$(get cleared_max)" \
    -v lpk="$(get live_peak)" -v spk="$(get sticky_peak)" 'BEGIN {
      valid = (before >= 1.7999 && before <= 1.8001 && after >= 0.8999 && after <= 0.9001)
      started = (cold < 0.001 && ready > 0.95*ref && top < 1.05*ref && bias > 1.62 && onref > ref-0.001 && onref < ref+0.001 && ontap > tap-0.001 && ontap < tap+0.001)
      exit !(valid && started && ramp >= 1.44 && idle <= 0.36 && held >= 1.44 && cleared <= 0.36 && lpk <= 1.95 && spk <= 1.95)
    }' || verdict=fail
{
  echo "label: SIMULATED (not measured); sim/tb_ref_droop/tb_loaded.spice + tb_startup.spice; tt, $TEMP_C C, detector supply $VSUP V; code 00"
  echo "stimulus: behavioural envelope, 1 kohm rail load, 100 fF on each flag, real detector_top"
  pdk_record_header netlist_sha256 "$net" design/detector_top.spice
  echo "collapse: rail $(result_of "$loaded" rail_before) -> $(result_of "$loaded" rail_after) V over 5 ns; excursion relative to 19 ns, from 20 ns through 2 us"
  for node in vref vth; do
    echo "  $node: initial $(result_of "$loaded" "${node}_base") V; min $(result_of "$loaded" "${node}_min_mv") mV; max $(result_of "$loaded" "${node}_max_mv") mV; final $(result_of "$loaded" "${node}_end_mv") mV"
  done
  echo "cold start: detector supply ramps over 1-6 us; monitored rail ramps 0 -> 1.8 V over 20-22 us; clear pulsed at 24-25.1 us"
  echo "  vref cold max $(get cold_ref) V; biased before enable: vref min $(get ready_ref) V, max $(get ready_ref_max) V (within 5 % of the pre-biased fixture required), vth min $(get ready_tap) V"
  echo "  after enable: vref $(get settled_ref) V, vth $(get settled_tap) V (within 1 mV of the independently pre-biased fixture required)"
  echo "  live min while rail rises to 1.62 V: $(get ramp_live_min) V; max once rail is up: $(get up_live_max) V"
  echo "  sticky min before clear: $(get latched_min) V; max after clear: $(get cleared_max) V"
  echo "  pin peaks, 0-28 us: live $(get live_peak) V, sticky $(get sticky_peak) V (1.95 V ceiling)"
  [[ -z ${NEGCTL_PIN_GAIN:-} ]] || echo "  NEGATIVE CONTROL: both start-up pins scaled by $NEGCTL_PIN_GAIN"
  echo "stimulus, cold-start and row 10 checks: $verdict"
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"
[[ $verdict == pass ]] || exit 4

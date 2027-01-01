#!/usr/bin/env bash
# Code-00 static trip of design/detector_top.spice with the npn process factors moved (DR-008).
# The tt/ss/ff/sf/fs sections all include parameters_res_nom.spice, which holds the two factors
# that set the npn saturation current and gain (sw_func_rdn, sw_func_pw_rs) at nominal, so those
# sections do not exercise the npn stack. This runs one FET corner three times: the factors at
# nominal, at the PDK's low-resistor values and at its high-resistor values. Only the npn factors move:
# resistors stay nominal. A sensitivity screen, not a row 5 verdict.
# Method: DC sweep of an ideal monitored rail, 1.84 -> 1.60 V in 0.5 mV steps; trip = the
# glitch-filter output crossing half the supply. Three short ngspice runs, one at a time.
# Env: PROC (default tt), TEMP_C (default 27), VSUP (default 3.3), RECORD (default stdout),
#      PDK_ROOT, KLT, PDK_PIN as in run.sh; NEGCTL_DROP=trip removes the result (must exit 3).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
PROC="${PROC:-tt}"; TEMP_C="${TEMP_C:-27}"; VSUP="${VSUP:-3.3}"
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
net="$sim/../design/detector_top.spice"
sim_workdir
: > "$work/rows"
# <label> <sw_func_rdn> <sw_func_pw_rs>; pw_rs is 3816 ohm/sq nominal, 2800 low, 4850 high, and
# sw_rdn is 120 nominal, 108 low, 132 high (continuous/parameters_res_{nom,low,high}.spice at corner_factor 1).
for row in "nominal 1 1" "low 0.9 {2800/3816}" "high 1.1 {4850/3816}"; do
  read -r label rdn pw <<<"$row"
  cat > "$work/$label.spice" <<DECK
* npn sensitivity of the code-00 trip
.lib "$lib" $PROC
.param sw_func_rdn=$rdn sw_func_pw_rs=$pw
.include "$net"
.temp $TEMP_C
Vdd vdd33 0 $VSUP
Vrail rail 0 1.84
Xdut rail 0 0 0 vdd33 0 live sticky detector_top
.control
dc Vrail 1.84 1.60 -0.0005
let half = $VSUP/2
meas dc trip when v(xdut.flag_f)=\$&half cross=1
meas dc tap find v(xdut.vth) at=1.8
echo "RESULT trip = \$&trip"
echo "RESULT tap = \$&tap"
quit
.endc
.end
DECK
  [ -z "${NEGCTL_DROP:-}" ] || sed -i "/RESULT $NEGCTL_DROP =/d" "$work/$label.spice"
  ngspice_run "$work/$label.spice" "$work/$label.log"
  require_results "$work/$label.log" trip tap
  echo "$label $rdn $pw $(result_of "$work/$label.log" trip) $(result_of "$work/$label.log" tap)" >> "$work/rows"
done
pdk_model_files "$PROC" "$work/files"
{
  echo "label: SIMULATED (not measured); testbench sim/tb_threshold_accuracy/run_npn.sh; corner $PROC, $TEMP_C C, detector supply $VSUP V; code 00; npn factors overridden"
  echo "stimulus: monitored rail = IDEAL DC SWEEP 1.84 -> 1.60 V, 0.5 mV steps; trip = filter output at half the supply"
  pdk_record_header netlist_sha256 "$net" design/detector_top.spice
  echo "results (row 5 target band 1.701 to 1.755 V; window edge 1.764 V; no row verdict):"
  awk '$1 == "nominal" {base = $4}
    {printf "  npn %-7s sw_func_rdn=%s sw_func_pw_rs=%s: trip %.5f V; tap %.5f V; %+.2f mV from nominal; %.2f mV above 1.701 V; %.2f mV below 1.755 V\n", $1, $2, $3, $4, $5, ($4-base)*1e3, ($4-1.701)*1e3, (1.755-$4)*1e3}' "$work/rows"
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"

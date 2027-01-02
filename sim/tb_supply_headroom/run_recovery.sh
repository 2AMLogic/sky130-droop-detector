#!/usr/bin/env bash
# In-range supply recovery (PR #403 review, DR-008): with the monitored rail held at 1.764 V, the
# lower edge of the +/-2 % window for a healthy rail, a detector-supply sag that stays inside
# 2.97-3.63 V must not flag. When the supply recovers, the reference tap overshoots its settled
# value; if the overshoot reaches the trip, `live` pulses and `sticky` latches a false flag.
# Code 00 (the highest tap) in design/detector_top.spice, one corner, one local ngspice process.
# Stimulus: rail = IDEAL DC SOURCE with 1 kohm to ground; supply VSUP falls by SAG at 90-100 ns
# and recovers over 10 ns after HOLD_NS at the low supply; CLR held high to 40 ns; 100 fF on each
# flag; simulated to 4 us, or to 3 us after the recovery starts if that is later. Run a short and a
# long hold: after 100 ns the bias nodes have not settled to the low supply, so the charge from the
# falling edge still cancels part of the rising one. A longer hold exposes the full overshoot (DR-008).
# The sag shape is an ASSUMPTION (the spec fixes none); #402 owns the waveform decision.
# Exits 4 after writing the record when a flag leaves 0.36 V (VOL) after 85 ns, 2 on bad input, 3 on
# an incomplete run.
# Env: VSUP (default 3.3), SAG (default 0.3), HOLD_NS (default 100; whole ns, 1 to 20000), RAIL_V (default 1.764), TEMP_C (default 27), PROC
#      (default tt), RECORD (default stdout), NETLIST (another detector_top netlist, for a matched
#      baseline), PDK_ROOT, KLT, PDK_PIN as in run.sh; NEGCTL_DROP=<key> removes a result (exit 3).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
VSUP="${VSUP-3.3}"; SAG="${SAG-0.3}"; HOLD_NS="${HOLD_NS-100}"; RAIL_V="${RAIL_V-1.764}"; TEMP_C="${TEMP_C-27}"; PROC="${PROC-tt}"
decimal='([0-9]+([.][0-9]+)?|[.][0-9]+)'
for name in VSUP SAG RAIL_V; do
  [[ ${!name} =~ ^$decimal$ ]] || { echo "FAIL: $name '${!name}' is not a decimal voltage" >&2; exit 2; }
done
[[ $TEMP_C =~ ^[+-]?$decimal$ ]] || { echo "FAIL: TEMP_C '$TEMP_C' is not a signed decimal" >&2; exit 2; }
[[ $HOLD_NS =~ ^[1-9][0-9]{0,4}$ && $HOLD_NS -le 20000 ]] \
  || { echo "FAIL: HOLD_NS '$HOLD_NS' is not a whole number of ns from 1 to 20000" >&2; exit 2; }
t_rise=$((100 + HOLD_NS)); t_back=$((t_rise + 10))
t_stop=$((t_rise + 3000 > 4000 ? t_rise + 3000 : 4000)); stop_us="$(awk -v t="$t_stop" 'BEGIN {print t / 1000}')"
# Also allow the correlated low/high resistor and capacitor sections for #402.
[[ $PROC =~ ^(tt|(ss|ff|sf|fs)(_(ll|hh))?)$ ]] || { echo "FAIL: invalid recovery PROC '$PROC'" >&2; exit 2; }
vlow="$(awk -v v="$VSUP" -v s="$SAG" 'BEGIN {printf "%.4f", v - s}')"
awk -v v="$VSUP" -v l="$vlow" 'BEGIN {exit !(l >= 2.97 && v <= 3.63)}' \
  || { echo "FAIL: supply $vlow to $VSUP V leaves 2.97-3.63 V; this bench is for in-range sags" >&2; exit 2; }
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
net="${NETLIST:-$sim/../design/detector_top.spice}"
[ -r "$net" ] || { echo "FAIL: netlist unreadable: $net" >&2; exit 2; }
sim_workdir
cat > "$work/tb.spice" <<DECK
* supply recovery with the monitored rail at the lower edge of its window
.lib "$lib" $PROC
.include "$net"
.temp $TEMP_C
Vdd vdd33 0 PWL(0 $VSUP 90n $VSUP 100n $vlow ${t_rise}n $vlow ${t_back}n $VSUP)
Vrail rail 0 $RAIL_V
Rrail rail 0 1k
Vclr clr 0 PWL(0 $VSUP 40n $VSUP 41n 0)
Xdut rail 0 0 clr vdd33 0 live sticky detector_top
Cl live 0 100f
Cs sticky 0 100f
.control
tran 0.1n ${t_stop}n 0 0.2n
meas tran tap_before find v(xdut.vth) at=85n
meas tran tap_peak max v(xdut.vth) from=${t_rise}n to=${t_stop}n
meas tran tap_end find v(xdut.vth) at=${t_stop}n
meas tran live_before find v(live) at=85n
meas tran sticky_before find v(sticky) at=85n
meas tran live_max max v(live) from=85n to=${t_stop}n
meas tran sticky_max max v(sticky) from=85n to=${t_stop}n
meas tran sticky_end find v(sticky) at=${t_stop}n
echo "RESULT tap_before = \$&tap_before"
echo "RESULT tap_peak = \$&tap_peak"
echo "RESULT tap_end = \$&tap_end"
echo "RESULT live_before = \$&live_before"
echo "RESULT sticky_before = \$&sticky_before"
echo "RESULT live_max = \$&live_max"
echo "RESULT sticky_max = \$&sticky_max"
echo "RESULT sticky_end = \$&sticky_end"
quit
.endc
.end
DECK
[ -z "${NEGCTL_DROP:-}" ] || sed -i "/RESULT $NEGCTL_DROP =/d" "$work/tb.spice"
reference_run "$work/tb.spice" "$work/ngspice.log" "$net"
if grep -Eiq 'measure.*failed|tran simulation\(s\) aborted' "$work/ngspice.log"; then
  ngspice_log_fail "incomplete recovery analysis" "$work/ngspice.log"
fi
require_results "$work/ngspice.log" tap_before tap_peak tap_end live_before sticky_before live_max sticky_max sticky_end
verdict="$(awk -v a="$(get live_max)" -v b="$(get sticky_max)" -v c="$(get live_before)" -v d="$(get sticky_before)" \
  'BEGIN {print (c > 0.36 || d > 0.36) ? "NOT IDLE BEFORE THE SAG" : (a > 0.36 || b > 0.36) ? "FALSE FLAG" : "QUIET"}')"
pdk_model_files "$PROC" "$work/files"
{
  echo "label: SIMULATED (not measured); testbench sim/tb_supply_headroom/run_recovery.sh; corner $PROC, $TEMP_C C; code 00; one corner"
  echo "stimulus: monitored rail = IDEAL DC SOURCE at $RAIL_V V, 1 kohm to ground; detector supply $VSUP V sagging to $vlow V at 90-100 ns and recovering at $t_rise-$t_back ns (ASSUMED shape); 100 fF on each flag"
  pdk_record_header netlist_sha256 "$net" "$([ -n "${NETLIST:-}" ] && echo "NETLIST override (matched baseline)" || echo design/detector_top.spice)"
  echo "results (each flag must stay at or below 0.36 V from 85 ns to $stop_us us):"
  printf '  tap: %.5f V before the sag; peak %.5f V from %d ns (%+.2f mV); %.5f V at %s us\n' "$(get tap_before)" "$(get tap_peak)" "$t_rise" \
    "$(awk -v p="$(get tap_peak)" -v b="$(get tap_before)" 'BEGIN {print (p - b) * 1e3}')" "$(get tap_end)" "$stop_us"
  printf '  live: %.6f V before, %.6f V peak; sticky: %.6f V before, %.6f V peak, %.6f V at %s us\n' "$(get live_before)" "$(get live_max)" \
    "$(get sticky_before)" "$(get sticky_max)" "$(get sticky_end)" "$stop_us"
  echo "verdict: $verdict"
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"
[ "$verdict" = QUIET ] || { echo "FAIL: $verdict" >&2; exit 4; }

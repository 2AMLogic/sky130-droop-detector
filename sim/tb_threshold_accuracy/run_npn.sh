#!/usr/bin/env bash
# Code-00 static trip and idle current of design/detector_top.spice with the npn process
# factors moved (DR-008). The tt/ss/ff/sf/fs sections all include parameters_res_nom.spice,
# which holds the two factors that set the npn saturation current and gain (sw_func_rdn,
# sw_func_pw_rs) at nominal, so those sections do not exercise the npn stack. This runs each
# corner three times: the factors at nominal, at the PDK's low-resistor values and at its
# high-resistor values. Only the npn factors move: resistors stay nominal. A sensitivity
# screen, not a row 5 or row 11 verdict.
# Method: DC sweep of an ideal monitored rail, 1.84 -> 1.60 V in 0.5 mV steps; trip = the
# glitch-filter output crossing half the supply. Idle current is at a 1.8 V rail, from a second
# reference + comparator + filter on its own supply, without the flag logic (which has a latch
# and so no unique DC state; sim/tb_iq measures the whole detector).
# Usage: run_npn.sh [grid <record> [<N>]]
#   no arguments: the one corner in the environment, one ngspice at a time
#   grid: tt ss ff sf fs x -40/27/125 C x 2.97/3.3/3.63 V into <record>, N runs at once
#         (default 1). 135 runs: for a batch-fleet shard, never a dispatch worker
# Env: PROC (default tt), TEMP_C (default 27), VSUP (default 3.3), RECORD (default stdout),
#      PDK_ROOT, KLT, PDK_PIN as in run.sh; NEGCTL_DROP=<key> removes a result (must exit 3).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
procs="${PROC:-tt}"; temps="${TEMP_C:-27}"; supplies="${VSUP:-3.3}"; width=1
if [ "$#" -gt 0 ]; then
  [ "$1" = grid ] && [ -n "${2:-}" ] && [[ ${3:-1} =~ ^[1-9][0-9]*$ ]] && [ "$#" -le 3 ] \
    || { echo "usage: run_npn.sh [grid <record> [<N>]]" >&2; exit 2; }
  procs="tt ss ff sf fs"; temps="-40 27 125"; supplies="2.97 3.3 3.63"; RECORD="$2"; width="${3:-1}"
else  # the loops below split on blanks, so each of these must be exactly one value
  [[ $procs =~ ^(tt|ss|ff|sf|fs)$ ]] || { echo "FAIL: PROC '$procs' is not one of tt, ss, ff, sf, fs" >&2; exit 2; }
  [[ $temps =~ ^[+-]?([0-9]+([.][0-9]+)?|[.][0-9]+)$ ]] || { echo "FAIL: TEMP_C '$temps' is not one signed decimal" >&2; exit 2; }
  [[ $supplies =~ ^([0-9]+([.][0-9]+)?|[.][0-9]+)$ && $supplies == *[1-9]* ]] \
    || { echo "FAIL: VSUP '$supplies' is not one positive decimal voltage" >&2; exit 2; }
fi
expected=3; [ "$#" -eq 0 ] || expected=135  # runs: one corner or the 45, three npn rows each
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
net="$sim/../design/detector_top.spice"
sim_workdir
run_one() {  # <tag> <proc> <temp> <supply> <sw_func_rdn> <sw_func_pw_rs>
  cat > "$work/$1.spice" <<DECK
* npn sensitivity of the code-00 trip and idle current
.lib "$lib" $2
.param sw_func_rdn=$5 sw_func_pw_rs=$6
.include "$net"
.temp $3
Vdd vdd33 0 $4
Viq viq 0 $4
Vrail rail 0 1.84
Xdut rail 0 0 0 vdd33 0 live sticky detector_top
Xref 0 0 viq 0 vref vth threshold_ref
Xcmp rail vth viq 0 flag_c comparator
Xfil flag_c viq 0 flag_f glitch_filter
.control
dc Vrail 1.84 1.60 -0.0005
let half = $4/2
let iq = -i(Viq)*1e6
meas dc trip when v(xdut.flag_f)=\$&half cross=1
meas dc tap find v(xdut.vth) at=1.8
meas dc idle find iq at=1.8
meas dc flag find v(flag_f) at=1.8
echo "RESULT trip = \$&trip"
echo "RESULT tap = \$&tap"
echo "RESULT idle = \$&idle"
echo "RESULT flag = \$&flag"
quit
.endc
.end
DECK
  [ -z "${NEGCTL_DROP:-}" ] || sed -i "/RESULT $NEGCTL_DROP =/d" "$work/$1.spice"
  reference_run "$work/$1.spice" "$work/$1.log"
  require_results "$work/$1.log" trip tap idle flag
}
# <label> <sw_func_rdn> <sw_func_pw_rs>; pw_rs is 3816 ohm/sq nominal, 2800 low, 4850 high, and
# sw_rdn is 120 nominal, 108 low, 132 high (continuous/parameters_res_{nom,low,high}.spice at corner_factor 1).
points=()
for p in $procs; do for t in $temps; do for v in $supplies; do
  for row in "nominal 1 1" "low 0.9 {2800/3816}" "high 1.1 {4850/3816}"; do points+=("$p $t $v $row"); done
done; done; done
for i in "${!points[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "$width" ]; do wait -n || true; done
  read -r p t v _ rdn pw <<<"${points[i]}"
  { run_one "$i" "$p" "$t" "$v" "$rdn" "$pw" && : > "$work/$i.ok"; } &
done
wait
: > "$work/rows"
for i in "${!points[@]}"; do
  [ -e "$work/$i.ok" ] || { echo "FAIL: no complete result at ${points[i]}" >&2; exit 3; }
  echo "${points[i]} $(for k in trip tap idle flag; do result_of "$work/$i.log" "$k"; done | tr '\n' ' ')" >> "$work/rows"
done
[ "$(grep -c . "$work/rows")" -eq "$expected" ] \
  || { echo "FAIL: $(grep -c . "$work/rows") results, expected $expected" >&2; exit 3; }
for p in $procs; do pdk_model_files "$p" "$work/section"; cat "$work/section"; done | awk '!seen[$0]++' > "$work/files"
SIM_NGSPICE_THREADS_USED="$SIM_NGSPICE_THREADS"  # ngspice_run set it in the subshells above
{
  echo "label: SIMULATED (not measured); testbench sim/tb_threshold_accuracy/run_npn.sh; process $procs; temperature $temps C; detector supply $supplies V; code 00; npn factors overridden"
  echo "stimulus: monitored rail = IDEAL DC SWEEP 1.84 -> 1.60 V, 0.5 mV steps; trip = filter output at half the supply; idle current at a 1.8 V rail, reference + comparator + filter without the flag logic"
  pdk_record_header netlist_sha256 "$net" design/detector_top.spice
  echo "results (row 5 target band 1.701 to 1.755 V; window edge 1.764 V; row 11 limit 50 uA; no row verdict):"
  awk '$4 == "nominal" {base = $7}
    {printf "  %s %4s C %s V npn %-7s: trip %.5f V (%+.2f mV from nominal npn%s); tap %.5f V; idle %.3f uA%s%s\n", $1, $2, $3, $4, $7, ($7-base)*1e3, ($7 < 1.701 || $7 > 1.755) ? "; OUTSIDE 1.701 to 1.755 V" : "", $8, $9, ($9 >= 50) ? "; NOT UNDER 50 uA" : "", ($10 > 0.2*$3) ? "; FLAG NOT IDLE, current not valid" : ""
     n++; if ($7 < 1.701 || $7 > 1.755) band++; if ($9 >= 50) over++
     if (n == 1 || $7 < lo) {lo = $7; lat = $1 " " $2 " C " $3 " V npn " $4}
     if (n == 1 || $7 > hi) {hi = $7; hat = $1 " " $2 " C " $3 " V npn " $4}
     if (n == 1 || $9 > iq) {iq = $9; iat = $1 " " $2 " C " $3 " V npn " $4}}
    END {printf "summary: %d runs; lowest trip %.5f V (%s); highest trip %.5f V (%s); highest idle %.3f uA (%s); %d outside the trip band; %d not under 50 uA\n", n, lo, lat, hi, hat, iq, iat, band, over}' "$work/rows"
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"

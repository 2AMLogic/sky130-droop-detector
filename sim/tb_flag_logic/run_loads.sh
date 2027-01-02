#!/usr/bin/env bash
# Pin-load sensitivity of the compensated divider (PR #370 review).
# The block probe measures both pins through set/hold/clear, including the
# first 5 ns after the assertion edge. The separate detector probe uses the
# row 6 envelope rail (all codes and starts at nominal supply; code 00 from
# 1.8 V at the supply endpoints) and a row 7 10 ns droop.
# Both pins see the same load to ground; there is no DC receiver leakage.
# This is a targeted local characterization, not a PVT or mismatch grade.
# Env: PDK_ROOT, PDK_PIN, KLT, RECORD, TMPDIR; exit 3 for incomplete measurements
# or a level/capture regression at the existing 100 fF assumption at TT /
# 27 C / 2.97 or 3.30 V. Supply-endpoint timing and high-supply detector
# results are reported even if a valid flag edge is absent.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
. "$sim/lib/levels.sh"
pdk_pin_resolve
levels_load
sim_workdir
lnet="$sim/../design/flag_logic.spice"
tnet="$sim/../design/detector_top.spice"
loads=(100 125 150 160 170 180 200 250 500 1000)

# Generate a block deck with a 1 us assertion followed by a held sticky and
# an independent clear. Each load gets a fresh transient/operating point.
block_probe() {
  local process="$1" temp="$2" supply="$3" load pin sample key result
  local log="$work/block-$process-$temp-$supply.log"
  local keys=()
  cat > "$work/block.sp" <<DECK
* pin-load block probe
.lib "$lib" $process
.include "$lnet"
.temp $temp
.option reltol=1e-4
Vdd vdd33 0 $supply
Vli live_in 0 pwl(0 0 100n 0 100.2n $supply 1100n $supply 1100.2n 0)
Vclr clr 0 pwl(0 $supply 20n $supply 20.2n 0 1400n 0 1400.2n $supply)
Xdut live_in clr vdd33 0 live sticky flag_logic
Cl1 live 0 100f
Cl2 sticky 0 100f
.control
DECK
  for load in "${loads[@]}"; do
    cat >> "$work/block.sp" <<DECK
alter Cl1 = ${load}f
alter Cl2 = ${load}f
tran 0.05n 1800n
DECK
    for pin in live sticky; do
      for sample in 105 120 200 1100; do
        key="${load}_${pin}_${sample}"
        cat >> "$work/block.sp" <<DECK
meas tran value find v($pin) at=${sample}n
echo "RESULT $key = \$&value"
DECK
        keys+=("$key")
      done
      local off=1100
      [ "$pin" = live ] || off=1400
      cat >> "$work/block.sp" <<DECK
meas tran hi min v($pin) from=105n to=${off}n
meas tran lo max v($pin) from=$((off+5))n to=1800n
meas tran pk max v($pin)
meas tran tr when v($pin)=1.44 rise=1 from=100n
let reach_ns = (tr - 100n)*1e9
echo "RESULT ${load}_${pin}_hi = \$&hi"
echo "RESULT ${load}_${pin}_lo = \$&lo"
echo "RESULT ${load}_${pin}_pk = \$&pk"
echo "RESULT ${load}_${pin}_reach = \$&reach_ns"
DECK
      keys+=("${load}_${pin}_hi" "${load}_${pin}_lo" "${load}_${pin}_pk" "${load}_${pin}_reach")
    done
    echo 'destroy $curplot' >> "$work/block.sp"
  done
  printf 'quit\n.endc\n.end\n' >> "$work/block.sp"
  NGSPICE_CTX="block $process / $temp C / $supply V" ngspice_run "$work/block.sp" "$log"
  require_results "$log" "${keys[@]}"
  for load in "${loads[@]}"; do
    for pin in live sticky; do
      printf '%s %s %s %s %s' "$process" "$temp" "$supply" "$load" "$pin" >> "$work/block-results"
      for key in 105 120 200 1100 hi lo pk reach; do
        result="$(get "${load}_${pin}_$key")"
        printf ' %s' "$result" >> "$work/block-results"
      done
      printf '\n' >> "$work/block-results"
    done
  done
}

# The assembled probe uses the same stimulus and latency measurement as
# tb_latency, plus the two pin loads and startup clear used by run_levels.
# The 10 ns case is code 00 from 1.8 V (rail width at the nominal threshold).
detector_probe() {
  local supply="$1" load lv name threshold s0 s1 start drop key
  local log="$work/top-$supply.log"
  local keys=()
  local cases=("${lv_rows[0]}") starts=(1.800)
  if [ "$supply" = 3.30 ]; then
    cases=("${lv_rows[@]}")
    starts=(1.764 1.800 1.836)
  fi
  cat > "$work/top.sp" <<DECK
* detector pin-load probe
.lib "$lib" tt
.include "$tnet"
.temp 27
.option reltol=1e-4
Vdd vdd33 0 $supply
Vrail rail 0 1.8
Rrail rail 0 1k
Vs0 s0 0 0
Vs1 s1 0 0
Vclr clr 0 pwl(0 $supply 20n $supply 20.2n 0 200n 0 200.2n $supply)
Xdut rail s0 s1 clr vdd33 0 live sticky detector_top
Cl1 live 0 100f
Cl2 sticky 0 100f
.control
DECK
  for load in "${loads[@]}"; do
    cat >> "$work/top.sp" <<DECK
alter Cl1 = ${load}f
alter Cl2 = ${load}f
DECK
    for lv in "${cases[@]}"; do
      read -r name threshold s0 s1 <<<"$lv"
      drop="$(awk -v v="$threshold" 'BEGIN{printf "%.4f", v-0.1}')"
      for start in "${starts[@]}"; do
        key="${load}_${name}_${start/./p}"
        cat >> "$work/top.sp" <<DECK
alter Vs0 dc = $s0
alter Vs1 dc = $s1
alter Vrail pulse = [ $start $drop 100n 1n 1n 60n 1u ]
tran 0.05n 180n
meas tran voh find v(live) at=160n
meas tran vol find v(live) at=90n
meas tran filtered_low find v(xdut.flag_f) at=90n
let edge = 0
let lat = 0
let tl = 0
if vol <= 0.36 and voh > vol+0.36
  let half = (voh+vol)/2
  meas tran tl when v(live)=\$&half rise=1 from=95n
  if tl > 95n
    let lat = (tl-101n)*1e9
    let edge = 1
  end
end
echo "RESULT ${key}_lat = \$&lat"
echo "RESULT ${key}_edge = \$&edge"
echo "RESULT ${key}_vol = \$&vol"
echo "RESULT ${key}_voh = \$&voh"
echo "RESULT ${key}_flag_f = \$&filtered_low"
destroy \$curplot
DECK
        keys+=("${key}_lat" "${key}_edge" "${key}_vol" "${key}_voh" "${key}_flag_f")
      done
    done
    read -r _ threshold s0 s1 <<<"${lv_rows[0]}"
    drop="$(awk -v v="$threshold" 'BEGIN{printf "%.4f", v-0.1}')"
    # The rail spends 10 ns below the nominal threshold: two 1 ns
    # transitions contribute 2*(0.1/(1.8 - drop)) ns to that width.
    local hold
    hold="$(awk -v v="$drop" 'BEGIN{printf "%.9f", 10-2*0.1/(1.8-v)}')"
    cat >> "$work/top.sp" <<DECK
alter Vs0 dc = $s0
alter Vs1 dc = $s1
alter Vrail pulse = [ 1.8 $drop 100n 1n 1n ${hold}n 1u ]
tran 0.05n 250n
meas tran pk max v(live) from=95n to=150n
meas tran held min v(sticky) from=125n to=199n
meas tran cleared max v(sticky) from=205n to=250n
meas tran vlmax max v(live)
meas tran vsmax max v(sticky)
echo "RESULT ${load}_capture = \$&pk"
echo "RESULT ${load}_held = \$&held"
echo "RESULT ${load}_cleared = \$&cleared"
echo "RESULT ${load}_live_max = \$&vlmax"
echo "RESULT ${load}_sticky_max = \$&vsmax"
destroy \$curplot
DECK
    keys+=("${load}_capture" "${load}_held" "${load}_cleared" "${load}_live_max" "${load}_sticky_max")
  done
  printf 'quit\n.endc\n.end\n' >> "$work/top.sp"
  NGSPICE_CTX="detector tt / 27 C / $supply V" reference_run "$work/top.sp" "$log"
  require_results "$log" "${keys[@]}"
  for load in "${loads[@]}"; do
    for lv in "${cases[@]}"; do
      read -r name _ <<<"$lv"
      for start in "${starts[@]}"; do
        key="${load}_${name}_${start/./p}"
        local edge
        edge="$(get "${key}_edge")"
        printf '%s %s %s %s %s %s %s %s\n' "$supply" "$load" "$name" "$start" "$(get "${key}_lat")" "$(get "${key}_vol")" "$(get "${key}_voh")" "$(get "${key}_flag_f")" |
          awk -v edge="$edge" '{if (!edge) $5="NA"; print}' >> "$work/latency-results"
      done
    done
    printf '%s %s %s %s %s %s %s\n' "$supply" "$load" "$(get "${load}_capture")" "$(get "${load}_held")" "$(get "${load}_cleared")" "$(get "${load}_live_max")" "$(get "${load}_sticky_max")" >> "$work/capture-results"
  done
}

for supply in 2.97 3.30 3.63; do
  block_probe tt 27 "$supply"
  detector_probe "$supply"
done
# Representative bounding points from the 100 fF PVT static/peak screen.
# These probe the heavy-load sensitivity only at the selected conditions.
block_probe ss 125 2.97
block_probe sf 125 2.97
block_probe fs -40 3.63

for process in tt ss sf fs; do
  pdk_model_files "$process" "$work/files-$process"
done
sort -u "$work"/files-* > "$work/files"
{
  echo "label: SIMULATED (not measured); pin-load sensitivity; schematic only; identical purely capacitive load per pin (no receiver leakage)."
  echo "block: ideal 0.2 ns edges; set at 100 ns, release live at 1100 ns, clear sticky at 1400 ns; 0.05 ns tran step, reltol=1e-4."
  echo "block columns: high samples at +5/+20/+100/+1000 ns from set start; minimum high from +5 ns until release/clear, maximum low from +5 ns after release/clear through end, maximum pin voltage, time from set start to 1.44 V."
  echo "block diagnostic: both pin high minima >= 1.44 V, low maxima <= 0.36 V, peaks <= 1.95 V. The +5 ns window quantifies fast valid levels; spec row 10 has no independent 5 ns setup-time bound."
  echo "detector: tt / 27 C; four codes x three row 6 starts at 3.30 V, code 00 from 1.8 V at 2.97 and 3.63 V; 1 ns linear fall to threshold - 100 mV, 60 ns hold, 1 kohm envelope load. t=0 at 101 ns; latency to 50% of the 90 to 160 ns live swing. NA indicates no valid low-to-high swing (initial output above VOL, swing <= 0.36 V, or missing rising crossing); flag_f at 90 ns helps identify upstream assertion."
  echo "capture: code 00, 1.8 V start, 10 ns below 1.728 V; live peak to 150 ns, sticky held minimum (125-199 ns), cleared maximum (205-250 ns), both pin maxima. CLR high at startup and again at 200 ns."
  pdk_record_header netlist_sha256 "$lnet" design/flag_logic.spice netlist_sha256 "$tnet" design/detector_top.spice testbench_sha256 "$here/run_loads.sh" sim/tb_flag_logic/run_loads.sh
  echo
  echo "block results (V except reach_ns):"
  echo "process temp_C supply_V load_fF pin V_5ns V_20ns V_100ns V_1000ns min_high max_low max_pin reach_ns fast_levels"
  awk '{print $0, ($10 >= 1.44 && $11 <= 0.36 && $12 <= 1.95 ? "pass" : "FAIL")}' "$work/block-results"
  echo
  echo "detector latency results (latency in ns):"
  echo "supply_V load_fF code rail_start_V latency_ns V_live_90ns V_live_160ns V_flag_f_90ns"
  cat "$work/latency-results"
  echo
  echo "capture results (V):"
  echo "supply_V load_fF live_peak sticky_held sticky_cleared live_max sticky_max capture_levels"
  awk '{print $0, ($3 >= 1.44 && $4 >= 1.44 && $5 <= 0.36 && $6 <= 1.95 && $7 <= 1.95 ? "pass" : "FAIL")}' "$work/capture-results"
  echo
  echo "latency summary over the stated cases at each supply and load:"
  echo "supply_V load_fF worst_latency_ns min_live_160ns row6_target"
  awk '
    { k = $1 " " $2 }
    !(k in worst) { order[++n] = k; worst[k] = $5; low[k] = $7 }
    $5 == "NA" { invalid[k] = 1 }
    $5 != "NA" && $5 > worst[k] { worst[k] = $5 }
    $7 < low[k] { low[k] = $7 }
    END {
      for (i=1; i<=n; i++) {
        k=order[i]
        if (invalid[k]) print k, "NA", low[k], "FAIL (no valid swing)"
        else print k, worst[k], low[k], (worst[k]<5 ? "pass" : "FAIL")
      }
    }
  ' "$work/latency-results"
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"
# Preserve the ratified 100 fF point as a regression; heavier failures are
# characterization results. Row 6 at minimum supply is already a carried miss.
awk '$4 == 100 && ($10 < 1.44 || $11 > 0.36 || $12 > 1.95) {bad=1} END {exit bad}' "$work/block-results" || exit 3
awk '$2 == 100 && $1 != 3.63 && ($3 < 1.44 || $4 < 1.44 || $5 > 0.36 || $6 > 1.95 || $7 > 1.95) {bad=1} END {exit bad}' "$work/capture-results" || exit 3
awk '$2 == 100 && $1 == 3.30 && ($5 == "NA" || $5 >= 5 || $6 > 0.36 || $7 < 1.44) {bad=1} END {exit bad}' "$work/latency-results" || exit 3

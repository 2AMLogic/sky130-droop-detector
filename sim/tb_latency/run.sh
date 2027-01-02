#!/usr/bin/env bash
# tb_latency: spec row 6, detection latency at 100 mV overdrive of design/detector_top.spice.
# Single corner (default tt, 27 C, 3.3 V), one local ngspice process playing 4 levels x 3 start points
# (behavioural-envelope rail, 1 ns edges) plus the ideal step alongside. Fails closed on a
# missing/mismatched PDK pin, an ngspice failure, a failed .meas, or a missing result key.
# Writes a SIMULATED record. Latency verdicts are reported, never used to relax the row.
# Stimulus: monitored rail = BEHAVIOURAL ENVELOPE (assumption, spec "Rail model" form 2): a source
# falling from the start point to (threshold - 100 mV) with a 1 ns linear edge, held 60 ns, then
# returning; loaded by 1 kohm as in tb_rail_model_check/gen_envelope.py. An ideal step (1 ps edge)
# is run alongside as the additional case only. t = 0 is the instant the stimulus reaches
# threshold - 100 mV (full overdrive). Output flag = `live` (after comparator + glitch filter +
# flag logic), load 100 fF (assumption).
# Deck: the DUT fixture is the shared template sim/lib/detector_top_cases.spice (tb_latency,
# tb_min_width and tb_supply_headroom use the same one); this driver generates the cases into
# its .control block at __CASES__.
# Env: PROC (tt/ss/ff/sf/fs), TEMP_C (signed decimal), VSUP (detector supply in volts),
#      NETLIST (optional matched comparison), PDK_ROOT (optional, passed to klt), KLT (default: klt), RECORD (output path),
#      PDK_PIN (pin file, default sim/pdk.json; overridden for negative controls),
#      NEGCTL_DROP_KEY (negative control: delete this result key from the log before the check).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
PROC="${PROC-tt}"
TEMP_C="${TEMP_C-27}"
VSUP="${VSUP-3.3}"
if [[ ! $VSUP =~ ^([0-9]+([.][0-9]*)?|[.][0-9]+)$ || $VSUP != *[1-9]* ]]; then
  echo "FAIL: VSUP must be a positive decimal voltage (for example, 3.63)" >&2
  exit 3
fi
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
sim_validate_corner "$PROC" "$TEMP_C"
pdk_pin_resolve
net="${NETLIST:-$sim/../design/detector_top.spice}"
display=design/detector_top.spice
if [[ -n ${NETLIST:-} ]]; then display="NETLIST override (matched comparison)"; fi
[ -r "$net" ] || { echo "FAIL: netlist unreadable: $net" >&2; exit 2; }
sim_workdir

# Levels: name nominal-trip select-s0 select-s1 (row 4, sim/lib/levels.json); starts: row 6 start points.
. "$sim/lib/levels.sh"
levels_load
LEVELS=("${lv_rows[@]}")
STARTS=("lo 1.764" "nom 1.8" "hi 1.836")
keys=()
echo "alter Vdd dc = $VSUP" > "$work/cases.ctl"
# case NAME START LEVEL S0 S1 EDGE_SPICE T0_SECONDS
case_text() {
  local name="$1" s="$2" l="$3" s0="$4" s1="$5" edge="$6" t0="$7" d
  d="$(awk -v l="$l" 'BEGIN{printf "%.4f", l-0.1}')"
  [[ $s0 == 0 ]] || s0=$VSUP
  [[ $s1 == 0 ]] || s1=$VSUP
  cat >> "$work/cases.ctl" <<EOF
alter Vs0 dc = $s0
alter Vs1 dc = $s1
alter Vrail pulse = [ $s $d 100n $edge $edge 60n 1u ]
tran 0.05n 300n
meas tran voh find v(live) at=160n
meas tran vol find v(live) at=90n
if (vol le 0.36) & (voh ge 1.44)
let half = (voh+vol)/2
meas tran tl when v(live)=\$&half rise=1 from=95n
let lat = (tl-$t0)*1e9
echo "RESULT ${name}_lat_ns = \$&lat"
end
echo "RESULT ${name}_voh = \$&voh"
echo "RESULT ${name}_vol = \$&vol"
EOF
  keys+=("${name}_voh" "${name}_vol")
}
for lv in "${LEVELS[@]}"; do read -r ln lnom s0 s1 <<<"$lv"
  for st in "${STARTS[@]}"; do read -r sn sv <<<"$st"
    case_text "r6_${ln}_${sn}" "$sv" "$lnom" "$s0" "$s1" 1n 1.01e-7
  done
  case_text "ideal_${ln}" 1.8 "$lnom" "$s0" "$s1" 1p 1.00001e-7
done

detector_cases_run "$net" "$work/cases.ctl" "$PROC" "$TEMP_C" 'tl|voh|vol' "${keys[@]}"

# A pre-asserted flag (old high-supply baseline) has no latency. Preserve the
# other cases, and require a finite crossing whenever a real swing exists.
latency_available() {
  local key=$1 voh vol
  voh=$(get "${key}_voh")
  vol=$(get "${key}_vol")
  if awk -v hi="$voh" -v lo="$vol" 'BEGIN {exit !(lo <= 0.36 && hi >= 1.44)}'; then
    require_results "$RESULT_LOG" "${key}_lat_ns"
    return 0
  fi
  printf '  %s: latency unavailable; voh %.3f V; vol %.4f V\n' "$key" "$voh" "$vol"
  return 1
}

graded=()
incomplete=0
pdk_model_files "$PROC" "$work/files"
rec="${RECORD:-/dev/stdout}"
{
  echo "label: SIMULATED (not measured); testbench sim/tb_latency/run.sh + sim/lib/detector_top_cases.spice; corner $PROC, $TEMP_C C, detector supply $VSUP V (single corner; no PVT sweep)"
  echo "stimulus: monitored rail = BEHAVIOURAL ENVELOPE (assumption, spec 'Rail model' form 2), 1 ns linear fall to threshold - 100 mV, 60 ns hold, 1 kohm load; ideal step (1 ps edge) from 1.8 V shown as the additional case only"
  echo "measure: t=0 is the instant the stimulus reaches threshold - 100 mV (full overdrive), not the threshold crossing; latency = t=0 to detector_top.live at 50% of its swing (swing = live at 90 ns to live at 160 ns, end of hold); comparator + glitch filter + flag logic included; 100 fF load (assumption); a negative latency means live asserted before full overdrive (rail crossed the threshold earlier on the edge)"
  pdk_record_header netlist_sha256 "$net" "$display"
  echo "results (latency in ns; voh/vol = live high/low level in V):"
  for lv in "${LEVELS[@]}"; do read -r ln lnom _ <<<"$lv"
    for st in "${STARTS[@]}"; do read -r sn sv <<<"$st"
      key="r6_${ln}_${sn}"
      if latency_available "$key"; then
        latency=$(get "${key}_lat_ns")
        graded+=("$latency")
        printf '  r6 %s (%.3f V) start %s (%.3f V): latency = %.3f ns; voh %.3f V; vol %.4f V\n' "$ln" "$lnom" "$sn" "$sv" \
          "$latency" "$(get "${key}_voh")" "$(get "${key}_vol")"
      else
        incomplete=1
      fi
    done
    if latency_available "ideal_${ln}"; then
      printf '  ideal step %s (%.3f V) start nom (1.800 V): latency = %.3f ns [additional case only]\n' "$ln" "$lnom" "$(get ideal_${ln}_lat_ns)"
    else
      incomplete=1
    fi
  done
  if (( incomplete )); then
    echo "Incomplete: at least one stimulus did not produce a valid low-to-high flag transition."
  fi
  if (( ${#graded[@]} == ${#LEVELS[@]} * ${#STARTS[@]} )); then
    worst="$(printf '%s\n' "${graded[@]}" | sort -g | tail -n1)"
    echo "worst envelope-rail latency over 4 levels x 3 starts = $worst ns"
    awk -v w="$worst" 'BEGIN{
      printf "tier at this single corner: %s\n", (w<1)?"stretch (< 1 ns) met": (w<5)?"target (< 5 ns) met; stretch (< 1 ns) not met": (w<20)?"fallback (< 20 ns) met; target (< 5 ns) NOT met":"fallback (< 20 ns) NOT met";
      print "no verdict for the row over the PVT box is made here (single corner); #34/#35 own the corner campaigns"}'
  fi
} > "$work/record"
cat "$work/record" > "$rec"
(( ! incomplete )) || exit 4

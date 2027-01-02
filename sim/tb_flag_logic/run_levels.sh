#!/usr/bin/env bash
# Flag output-level regressions the sequence check and the 45-point screen do not reach
# (PR #370 review). Local ngspice, six single runs, 0.01 ns step, 100 fF on each output.
#   capture: detector_top, tt / 27 C / 2.97 V, one 10 ns droop below 1.728 V: live >= 1.44 V.
#   held:    same fixture, two 30 ns droops 500 ns apart, no CLR between them: the set
#            sticky stays >= 1.44 V through the second.
#   close:   same fixture, the second droop 100 ns after the first: the set sticky stays
#            >= 1.44 V from 199 ns on and live still reaches 1.44 V.
#   train:   same fixture, 40 droops of 10 ns (at 1.728 V) every 30 ns: the peak of live in
#            every 30 ns event window >= 1.44 V.
#   cycles:  20 set/clear cycles at 100 ns spacing; sticky must hold high after each
#            droop has ended, then stay low after each clear.
#   burst:   flag_logic, fs / 125 C / 3.63 V, 100 live_in pulses (10 ns every 20 ns) then
#            CLR: no output above 1.95 V.
# Env: PDK_ROOT (optional), KLT (default klt), RECORD (output path, default stdout),
#      PDK_PIN. Exit 0 pass; 2 pin; 3 bench failure or a bound violated.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
lnet="$sim/../design/flag_logic.spice"; tnet="$sim/../design/detector_top.spice"
sim_workdir

top() { # <name> <rail source> <tstop> <measure lines> [CLR source]
  cat > "$work/$1.sp" <<DECK
* $1
.lib "$lib" tt
.include "$tnet"
.temp 27
.option reltol=1e-4
Vdd vdd33 0 2.97
Vrail rail 0 $2
Rrail rail 0 1k
Vs0 s0 0 0
Vs1 s1 0 0
Vclr clr 0 ${5:-pwl(0 2.97 20n 2.97 20.2n 0)}
Xdut rail s0 s1 clr vdd33 0 live sticky detector_top
Cl1 live 0 100f
Cl2 sticky 0 100f
.control
tran 0.01n $3
$4
quit
.endc
.end
DECK
  reference_run "$work/$1.sp" "$work/$1.log"
}
top capture "pwl(0 1.8 100n 1.8 101n 1.628 109.837209n 1.628 110.837209n 1.8)" 150n \
  'meas tran pk max v(live)
echo "RESULT live_peak = $&pk"'
require_results "$work/capture.log" live_peak
top held "pwl(0 1.8 100n 1.8 101n 1.628 130n 1.628 131n 1.8 600n 1.8 601n 1.628 630n 1.628 631n 1.8)" 700n \
  'meas tran lo min v(sticky) from=590n to=700n
echo "RESULT sticky_held_min = $&lo"'
require_results "$work/held.log" sticky_held_min

top close "pwl(0 1.8 100n 1.8 101n 1.628 130n 1.628 131n 1.8 200n 1.8 201n 1.628 230n 1.628 231n 1.8)" 300n \
  'meas tran lo min v(sticky) from=199n to=300n
meas tran pk max v(live) from=199n to=300n
echo "RESULT sticky_close_min = $&lo"
echo "RESULT live_close_peak = $&pk"'
require_results "$work/close.log" sticky_close_min live_close_peak
meas=; train_keys=()
for i in $(seq 1 40); do
  from=$((100 + 30 * (i - 1)))
  meas+="meas tran p$i max v(live) from=${from}n to=$((from + 30))n
echo \"RESULT train_peak_$i = \$&p$i\"
"
  train_keys+=("train_peak_$i")
done
top train "PULSE(1.8 1.628 100n 1n 1n 8.8372093n 30n 40)" 1302n "$meas"
require_results "$work/train.log" "${train_keys[@]}"
train_min="$(for k in "${train_keys[@]}"; do result_of "$work/train.log" "$k"; echo; done | grep . | sort -g | sed -n 1p)"
# Measure a held plateau and a cleared plateau on *each* event. A stale latch or
# a single overshooting edge cannot satisfy both bounds.
meas=
cycle_keys=()
for i in $(seq 1 20); do
  start=$((100 * i))
  meas+="meas tran hi$i min v(sticky) from=$((start+35))n to=$((start+55)).0n
meas tran lo$i max v(sticky) from=$((start+75))n to=$((start+99))n
echo \"RESULT high_$i = \$&hi$i\"
echo \"RESULT low_$i = \$&lo$i\"
"
  cycle_keys+=("high_$i" "low_$i")
done
top cycles "PULSE(1.8 1.628 100n 1n 1n 28.8372093n 100n 20)" 2100n "$meas" \
  "PULSE(0 2.97 55n 0.2n 0.2n 10n 100n 21)"
require_results "$work/cycles.log" "${cycle_keys[@]}"
read -r cycle_high cycle_low < <(awk '
  /^RESULT high_1 / {high = $4}
  /^RESULT low_1 /  {low = $4}
  /^RESULT high_/ && $4 < high {high = $4}
  /^RESULT low_/  && $4 > low  {low = $4}
  END {print high, low}
' "$work/cycles.log")
cat > "$work/burst.sp" <<DECK
* burst then clear
.lib "$lib" fs
.include "$lnet"
.temp 125
Vdd vdd33 0 3.63
Vli live_in 0 pulse(0 3.63 200n 0.2n 0.2n 10n 20n 100)
Vclr clr 0 pwl(0 3.63 20n 3.63 20.2n 0 2280n 0 2280.2n 3.63)
Xdut live_in clr vdd33 0 live sticky flag_logic
Cl1 live 0 100f
Cl2 sticky 0 100f
.control
tran 0.01n 2290n
meas tran a max v(live)
meas tran b max v(sticky)
echo "RESULT burst_live_max = $&a"
echo "RESULT burst_sticky_max = $&b"
quit
.endc
.end
DECK
ngspice_run "$work/burst.sp" "$work/burst.log"
require_results "$work/burst.log" burst_live_max burst_sticky_max

live_peak="$(result_of "$work/capture.log" live_peak)"
held="$(result_of "$work/held.log" sticky_held_min)"
cs="$(result_of "$work/close.log" sticky_close_min)"; cl="$(result_of "$work/close.log" live_close_peak)"
bl="$(result_of "$work/burst.log" burst_live_max)"; bs="$(result_of "$work/burst.log" burst_sticky_max)"
verdict=pass
awk -v a="$live_peak" -v b="$held" -v c="$bl" -v d="$bs" -v e="$cs" -v f="$cl" -v g="$train_min" \
  'BEGIN{exit !(a>=1.44 && b>=1.44 && c<=1.95 && d<=1.95 && e>=1.44 && f>=1.44 && g>=1.44)}' || verdict=FAIL
awk -v hi="$cycle_high" -v lo="$cycle_low" 'BEGIN{exit !(hi>=1.44 && lo<=0.36)}' || verdict=FAIL

{ pdk_model_files tt "$work/files"; pdk_model_files fs "$work/files_fs"; cat "$work/files_fs" >> "$work/files"; sort -u -o "$work/files" "$work/files"; }
{
  echo "label: SIMULATED (not measured); testbench sim/tb_flag_logic/run_levels.sh; corners as stated per result; 100 fF per output (ASSUMPTION, spec row 10); rail = BEHAVIOURAL ENVELOPE"
  pdk_record_header netlist_sha256 "$lnet" design/flag_logic.spice netlist_sha256 "$tnet" design/detector_top.spice testbench_sha256 "$here/run_levels.sh" sim/tb_flag_logic/run_levels.sh
  echo "results:"
  echo "  capture (tt / 27 C / 2.97 V): live peak $live_peak V (>= 1.44 V)"
  echo "  held (tt / 27 C / 2.97 V): sticky minimum over the second droop $held V (>= 1.44 V)"
  echo "  close (tt / 27 C / 2.97 V): second droop 100 ns after the first: sticky minimum $cs V, live peak $cl V (>= 1.44 V)"
  echo "  train (tt / 27 C / 2.97 V): 40 droops every 30 ns: lowest per-event live peak $train_min V (>= 1.44 V)"
  echo "  cycles (tt / 27 C / 2.97 V): 20 independently cleared droops: lowest held sticky $cycle_high V (>= 1.44 V), highest cleared sticky $cycle_low V (<= 0.36 V)"
  echo "  burst (fs / 125 C / 3.63 V): maximum live $bl V, sticky $bs V (<= 1.95 V)"
  echo "  verdict: $verdict"
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"
[ "$verdict" = pass ] || exit 3

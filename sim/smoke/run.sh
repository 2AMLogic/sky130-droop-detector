#!/usr/bin/env bash
# Smoke run: verify the PDK revision pin, run one ngspice bench, write a record.
# Fails closed: any missing/unreadable SOURCES or sha mismatch exits non-zero.
# Env: PDK_ROOT (optional, passed to klt), KLT (default: klt), RECORD (output path).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"

# smoke_results <log> <scratch>: the first assignment of each required key (exact
# key, optional horizontal whitespace, '=') must be one complete measurement, so a
# malformed one fails the bench instead of reaching the record (the require_results
# number grammar, anchored to the whole line; the native targ=/trig= timing suffix
# is allowed on the delay lines). A later well-formed duplicate never stands in
# for a malformed first line, and bytes stay in a scratch file rather than a shell
# variable so embedded NULs are rejected instead of stripped. Prints the three
# original lines, in key order, for the record's results section.
smoke_results() {
  local log="$1" cand="$2" k pattern
  local number='[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?'
  for k in "RESULT id_nfet_ua" tphl tplh; do
    LC_ALL=C grep -a -m1 -E "^${k}[[:blank:]]*=" "$log" > "$cand" \
      || ngspice_log_fail "missing or invalid '$k' result in ngspice log" "$log"
    pattern="$k *= *$number"
    case $k in tphl|tplh) pattern="$pattern( +targ= +$number +trig= +$number)?";; esac
    LC_ALL=C grep -aExq "$pattern" "$cand" \
      || ngspice_log_fail "missing or invalid '$k' result in ngspice log" "$log"
    cat "$cand"
  done
}

pdk_pin_resolve
sim_workdir
sed "s#__PDK_LIB__#$lib#" "$here/smoke.spice" > "$work/smoke.spice"
ngspice_run "$work/smoke.spice" "$work/ngspice.log"
smoke_results "$work/ngspice.log" "$work/cand" > "$work/results"

# Model files the netlist pulls in: the lib itself plus the tt-section includes.
pdk_model_files tt "$work/files"
rec="${RECORD:-/dev/stdout}"
{
  echo "label: SIMULATED (not measured); testbench sim/smoke/smoke.spice; corner tt, 27 C, 1.8 V"
  pdk_record_header netlist_sha256 "$here/smoke.spice" sim/smoke/smoke.spice
  echo "results:"
  sed 's/^/  /' "$work/results"
} > "$work/record"
cat "$work/record" > "$rec"

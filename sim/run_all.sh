#!/usr/bin/env bash
# Cold-start entry point for the testbenches declared in sim/inventory.json (T1 item 9),
# one bench at a time. The bench list is the inventory's `testbenches`, with sim/smoke
# first so its fast PDK/ngspice check fails before the longer benches start; an
# inventory that is missing, malformed, empty, holds more than one JSON value, or lists
# a path containing a control character (a newline would split one entry into two
# benches) stops the run before any bench is dispatched (exit 2).
# One exception to direct dispatch (#372): when both row 10 paths are listed,
# sim/tb_flag_logic runs once, inside verification/flag_logic, which fails if it fails.
# A nonempty TRACE_DIR keeps the direct launch too, so the traces land there.
# Each bench is a single local ngspice process, except tb_rail_model_check, whose 4-point
# netlist-form grid goes to the Spot batch fleet through `klt sim --batch-set`
# (KLT_SIM_BACKEND=batch; never run locally).
# Needs: the pinned PDK (sim/pdk.json "install"), ngspice, klt, jq, python3. Optional env:
# PDK_ROOT (passed to every bench), KLT (default klt).
# Records are NOT written: RECORD is forced to /dev/null so a reproduction run never
# touches the append-only sim/*/records/. Fails on the first bench that exits non-zero.
# Corner / Monte Carlo campaigns are separate (#34, #35); each bench here is one corner.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$here/.."
export RECORD=/dev/null
inv="$here/inventory.json"
[ -r "$inv" ] || { echo "FAIL: testbench inventory unreadable: $inv" >&2; exit 2; }
raw="$(jq -er -s '
  (select(length == 1) | .[0].testbenches
    | select(type == "array" and length > 0
             and all(type == "string" and length > 0 and (test("[[:cntrl:]]") | not)))) as $tb
  | ($tb | map(select(. == "sim/smoke/run.sh")))
    + ($tb | map(select(. != "sim/smoke/run.sh")))
  | .[]
' "$inv")" || { echo "FAIL: could not parse testbenches from $inv" >&2; exit 2; }
mapfile -t benches <<<"$raw"
# The row 10 verification driver runs the positive row 10 bench itself (then its negative
# controls), so launching that bench directly as well would only repeat its transients.
positive=sim/tb_flag_logic/run.sh
wrapper=verification/flag_logic/run.sh
listed() { local b; for b in "${benches[@]}"; do [ "$b" != "$1" ] || return 0; done; return 1; }
nest=
if [ -z "${TRACE_DIR:-}" ] && listed "$positive" && listed "$wrapper"; then nest=1; fi
direct=0 nested=0
for b in "${benches[@]}"; do
  if [ -n "$nest" ] && [ "$b" = "$positive" ]; then
    echo "== ${b%/run.sh}: not launched directly; runs nested in ${wrapper%/run.sh}" >&2
    nested=$((nested + 1))
    continue
  fi
  echo "== ${b%/run.sh}" >&2
  if [ -n "$nest" ] && [ "$b" = "$wrapper" ]; then echo "   (includes nested $positive)" >&2; fi
  "$root/$b" >/dev/null || { echo "FAIL: $b exited $?" >&2; exit 1; }
  direct=$((direct + 1))
done
echo "all ${#benches[@]} benches ran ($direct launched directly, $nested nested)" >&2

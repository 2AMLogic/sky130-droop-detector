#!/usr/bin/env bash
# tb_iq: quiescent detector-supply current of design/detector_top.spice (spec row 11), one
# copy per select code, monitored rail at RAIL_V (default 1.8 V), flag idle. ONE corner per invocation
# (default tt / 27 C / 3.3 V, local ngspice); PROC / TEMP_C / VSUP select another corner;
# RAIL_V sets the monitored rail in decimal volts without unit suffixes.
# Fails closed on a missing/mismatched PDK pin, a missing result key, or a live or
# sticky flag exceeding 0.36 V in the averaging window. Writes a SIMULATED record.
# Env: PDK_ROOT, KLT (default klt), RECORD (output path, default stdout),
#      PDK_PIN (pin file, default sim/pdk.json; negative control),
#      NEGCTL_DROP=<key> (negative control: delete that RESULT line from the bench),
#      PROC (default tt), TEMP_C (default 27), VSUP (default 3.3), RAIL_V (default 1.8).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
bench=tb_iq
PROC="${PROC:-tt}"; TEMP_C="${TEMP_C:-27}"; VSUP="${VSUP:-3.3}"
# Render one simulator-precision value in both the SPICE source and the record.
RAIL_V="$(python3 -I - "${RAIL_V-1.8}" <<'PY'
from decimal import Decimal, InvalidOperation
import math
import re
import sys

text = sys.argv[1]
error = "FAIL: RAIL_V must be a finite decimal voltage without unit suffixes"
if not re.fullmatch(r"[+-]?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE][+-]?[0-9]+)?", text):
    sys.exit(error)
try:
    voltage = Decimal(text)
except InvalidOperation:
    sys.exit(error)
value = float(voltage)
if not math.isfinite(value) or (value == 0 and not voltage.is_zero()):
    sys.exit(error)
print(str(value).removesuffix(".0"))
PY
)" || exit 3
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
net="$sim/../design/detector_top.spice"
[ -r "$net" ] || { echo "FAIL: netlist unreadable: $net" >&2; exit 2; }
sim_workdir
sed "s#__PDK_LIB__#$lib#;s#__NETLIST__#$net#;s#__PROC__#$PROC#;s#__TEMP__#$TEMP_C#;s#__VSUP__#$VSUP#;s#__RAIL_V__#$RAIL_V#" \
  "$here/$bench.spice" > "$work/tb.spice"
if [ -n "${NEGCTL_DROP:-}" ]; then sed -i "/RESULT $NEGCTL_DROP =/d" "$work/tb.spice"; fi
reference_run "$work/tb.spice" "$work/ngspice.log"

require_results "$work/ngspice.log" iq_l0_ua iq_l1_ua iq_l2_ua iq_l3_ua \
  idle_max_l0 idle_max_l1 idle_max_l2 idle_max_l3 \
  sticky_max_l0 sticky_max_l1 sticky_max_l2 sticky_max_l3
for i in 0 1 2 3; do
  awk -v v="$(get idle_max_l$i)" 'BEGIN{exit (v > 0.36)}' || { echo "FAIL: live flag not idle (VOL > 0.36 V) in the averaging window, level $i" >&2; exit 3; }
  awk -v v="$(get sticky_max_l$i)" 'BEGIN{exit (v > 0.36)}' || { echo "FAIL: sticky flag not idle (VOL > 0.36 V) in the averaging window, level $i" >&2; exit 3; }
done

pdk_model_files "$PROC" "$work/files"
rec="${RECORD:-/dev/stdout}"
{
  echo "label: SIMULATED (not measured); testbench sim/$bench/$bench.spice; corner $PROC, $TEMP_C C, detector supply $VSUP V; one corner"
  echo "stimulus: monitored rail = IDEAL DC SOURCE at $RAIL_V V; CLR pulsed once at 1-5 us to clear power-up sticky state; current = mean of -i(Vdd) over 20-40 us; both flags <= 0.36 V throughout that window for every code"
  pdk_record_header netlist_sha256 "$net" design/detector_top.spice
  echo "results:"
  echo "  spec row 11 bands: fallback < 100 uA; target < 50 uA; stretch < 20 uA. Row needs every corner; this record is one corner and makes no row verdict"
  for i in 0 1 2 3; do
    v="$(get iq_l${i}_ua)"
    awk -v i="$i" -v v="$v" 'BEGIN{b=(v<20)?"inside stretch band":(v<50)?"inside target band":(v<100)?"inside fallback band only":"OUTSIDE fallback band"; printf "  iq_code%d = %.3f uA; %s\n", i, v, b}'
  done
} > "$work/record"
cat "$work/record" > "$rec"

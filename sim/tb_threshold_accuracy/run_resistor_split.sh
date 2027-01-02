#!/usr/bin/env bash
# Which part of a resistor corner moves vref (DR-008 "Resistor corners")? One operating point of
# design/detector_top.spice, code 00, rail 1.8 V, for each of five cases at one FET corner:
# nominal; the PDK's low then high res_xhigh_po sheet line alone; its low and high npn lines
# (sw_rdn, sw_pw_rs) alone. Each case copies parameters_res_nom.spice into scratch and replaces
# only the named lines with those of parameters_res_{low,high}.spice. Capacitors, FETs and the other
# resistors stay nominal, so this splits the shift; run.sh at PROC=ss_ll etc. gives the whole corner.
# A `.param` after the section does not move the sheet value, hence the copied file.
# Reports the two-junction voltage v(vd), the XR8 drop, and the output mirror XM23 against XM21.
# Runs the five single operating points one after another, one local ngspice thread.
# Env: PROC (tt|ss|ff|sf|fs, default ss), TEMP_C (default 125), VSUP (default 2.97), RECORD (default
#      stdout), PDK_ROOT, KLT, PDK_PIN as in run.sh; NEGCTL_DROP=<key> removes a result (exit 3).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
sim="$here/.."
PROC="${PROC:-ss}"; TEMP_C="${TEMP_C:-125}"; VSUP="${VSUP:-2.97}"
[[ $PROC =~ ^(tt|ss|ff|sf|fs)$ ]] || { echo "FAIL: PROC '$PROC' is not one of tt, ss, ff, sf, fs" >&2; exit 2; }
. "$sim/lib/pdk_pin.sh"
. "$sim/lib/ngspice_run.sh"
pdk_pin_resolve
net="$sim/../design/detector_top.spice"
sim_workdir
pdk_model_files "$PROC" "$work/files"
sheet=sw_sky130_fd_pr__res_xhigh_po_rs; npn="sw_rdn sw_pw_rs"
keys=(vref tap vd id21 id23 vds23 vdsat23)
cases=("nominal nom" "sheet_low low $sheet" "sheet_high high $sheet" "npn_low low $npn" "npn_high high $npn")
fet=msky130_fd_pr__pfet_g5v0d10v5
for c in "${cases[@]}"; do
  read -r tag side params <<<"$c"
  python3 -I - "$lib" "$PROC" "$side" "$work/res_$tag.spice" $params > "$work/models_$tag.spice" <<'PY' || exit 3
"""Print the section body with absolute includes and parameters_res_nom.spice swapped for a copy."""
from pathlib import Path
import re
import sys

lib, proc, side, copy = Path(sys.argv[1]), *sys.argv[2:5]
nominal = lib.parent / "continuous/parameters_res_nom.spice"
text = nominal.read_text()
for name in sys.argv[5:]:
    line = re.compile(rf"^\.param {name} = .*$", re.M)
    moved = line.findall(nominal.with_name(f"parameters_res_{side}.spice").read_text())
    if len(moved) != 1 or len(line.findall(text)) != 1 or moved[0] in text:
        sys.exit(f"FAIL: {name} is not one line that differs between the nom and {side} resistor files")
    text = line.sub(lambda _: moved[0], text)
Path(copy).write_text(text)
body = re.search(rf"^\.lib {proc}\n(.*?)^\.endl", lib.read_text(), re.M | re.S)[1]
body, swapped = re.subn(r"^\.include continuous/parameters_res_nom\.spice$", f".include {copy}", body, flags=re.M)
if swapped != 1:
    sys.exit(f"FAIL: section {proc} does not include the nominal resistor file exactly once")
print(re.sub(r"^\.include (?!/)(\S+)", rf".include {lib.parent}/\1", body, flags=re.M), end="")
PY
  {
    echo "* vref split, $tag"; cat "$work/models_$tag.spice"
    cat <<DECK
.include "$net"
.temp $TEMP_C
Vdd vdd33 0 $VSUP
Vrail rail 0 1.8
Xdut rail 0 0 0 vdd33 0 live sticky detector_top
.control
op
let vref = v(xdut.vref)
let tap = v(xdut.vth)
let vd = v(xdut.xref.vd)
let id21 = @m.xdut.xref.xm21.${fet}[id]*1e6
let id23 = @m.xdut.xref.xm23.${fet}[id]*1e6
let vds23 = @m.xdut.xref.xm23.${fet}[vds]
let vdsat23 = @m.xdut.xref.xm23.${fet}[vdsat]
DECK
    for k in "${keys[@]}"; do [ "$k" = "${NEGCTL_DROP:-}" ] || echo "echo \"RESULT $k = \$&$k\""; done
    printf 'quit\n.endc\n.end\n'
  } > "$work/$tag.spice"
  NGSPICE_CTX="($tag)" reference_run "$work/$tag.spice" "$work/$tag.log"
  require_results "$work/$tag.log" "${keys[@]}"
  { echo "$tag"; for k in "${keys[@]}"; do get "$k"; done; } | tr '\n' ' ' >> "$work/rows"; echo >> "$work/rows"
done
printf '%s\n' "$(dirname "$lib")"/continuous/parameters_res_{low,high}.spice >> "$work/files"
{
  echo "label: SIMULATED (not measured); testbench sim/tb_threshold_accuracy/run_resistor_split.sh; FET corner $PROC, $TEMP_C C, detector supply $VSUP V; code 00; resistor lines substituted one group at a time"
  echo "stimulus: monitored rail = IDEAL DC SOURCE at 1.8 V; one operating point per case; capacitors and all other resistor lines nominal; no trip is measured"
  pdk_record_header netlist_sha256 "$net" design/detector_top.spice
  echo "results (XR8 drop = vref - v(vd); mV changes are from the nominal case; no row verdict):"
  awk 'NR == 1 {r = $2; t = $3; d = $4}
    {printf "  %-10s: vref %.5f V (%+.2f mV); two junctions %.5f V (%+.2f mV); XR8 drop %.5f V (%+.2f mV); tap %.5f V (%+.2f mV); XM23 %.4f uA = %.4f x 10 x XM21, |VDS| %.4f V, vdsat %.4f V\n",
      $1, $2, ($2-r)*1e3, $4, ($4-d)*1e3, $2-$4, ($2-$4-r+d)*1e3, $3, ($3-t)*1e3, $6, $6/$5/10, $7, $8}' "$work/rows"
} > "$work/record"
cat "$work/record" > "${RECORD:-/dev/stdout}"

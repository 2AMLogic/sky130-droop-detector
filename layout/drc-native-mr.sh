#!/usr/bin/env bash
# Usage: layout/drc-native-mr.sh <block>
# Run the installed PDK's sky130A_mr.drc with FEOL, BEOL and off-grid groups
# enabled over layout/<block>/<block>.gds, using standalone KLayout, and
# publish layout/<block>/drc.native.report.json. Exit 0, 3 or 4 is the native
# verdict (clean / violations / coverage_unknown) and the report is published.
# Any other failure (missing deck, missing klayout, path-scrub failure) exits
# non-zero and leaves a previously committed report untouched.
# glitch_filter keeps its own runner (sky130A.lydrc): glitch_filter/drc-native.sh.
set -euo pipefail

block="${1:?usage: drc-native-mr.sh <block>}"
case "$block" in comparator|flag_logic) ;; *) echo "unsupported block: $block" >&2; exit 2 ;; esac

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$block"

KLT_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
if [ ! -x "$KLT_PY" ]; then
  KLT_PY=python3
fi

# Resolve the installed deck; klt only records it as $PDK_ROOT/... in the report.
deck=$(find "${PDK_ROOT:-$HOME/.ciel}" -path '*/sky130A/libs.tech/klayout/drc/sky130A_mr.drc' 2>/dev/null | sort | tail -n1 || true)
[ -n "$deck" ] && [ -f "$deck" ] || { echo "sky130A_mr.drc not found under ${PDK_ROOT:-$HOME/.ciel}" >&2; exit 5; }

tmp_report=$(mktemp .drc.native.XXXXXXXX)
trap 'rm -f -- "$tmp_report"' EXIT
rc=0
klt drc --engine klayout --pdk sky130A --deck-file "$deck" \
  --deck-var feol=true --deck-var beol=true --deck-var offgrid=true \
  --deck-var "top_cell=$block" --top "$block" --format json \
  -o "$tmp_report" "$block.gds" > /dev/null || rc=$?
case "$rc" in 0|3|4) ;; *) exit "$rc" ;; esac

"$KLT_PY" - "$tmp_report" <<'PY'
import json
import sys
from pathlib import Path

from klayout_tools.env_provenance import find_absolute_path_fields

path = sys.argv[1]
with open(path) as handle:
    report = json.load(handle)
environment = report["environment"]
binary = Path(environment["klayout_binary"])
environment["klayout_binary"] = f"<KLAYOUT_BIN_DIR>/{binary.name}"
remaining = find_absolute_path_fields(report)
if remaining:
    raise SystemExit(f"absolute host path(s) still in {path}: {remaining}")
with open(path, "w") as handle:
    handle.write(json.dumps(report, indent=2) + "\n")
PY
mv -- "$tmp_report" drc.native.report.json

echo "$(klt --version): drc --engine klayout --pdk sky130A (sky130A_mr.drc feol/beol/offgrid) -> exit $rc"
exit "$rc"

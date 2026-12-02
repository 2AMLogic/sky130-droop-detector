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
case "$block" in comparator|flag_logic|threshold_ref) ;; *) echo "unsupported block: $block" >&2; exit 2 ;; esac

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$block"

KLT_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
if [ ! -x "$KLT_PY" ]; then
  KLT_PY=python3
fi

# Ask the same resolver used for DRC provenance which variant is active.
pdk_args=(--pdk sky130A)
if [[ -n "${PDK_ROOT:-}" ]]; then
  pdk_args+=(--pdk-root "$PDK_ROOT")
fi
pdk=$(klt pdk find "${pdk_args[@]}" --format json) || exit 5
# Read the resolver JSON with the Python stdlib (the guard prerequisites are
# Bash, Git and Python only; jq is not one of them).
pdk_root=$("$KLT_PY" -c 'import json, sys; print(json.load(sys.stdin)["root"])' <<<"$pdk") || exit 5
klayout_dir=$("$KLT_PY" -c 'import json, sys; print(json.load(sys.stdin)["assets"]["klayout"])' <<<"$pdk") || { echo "sky130A has no KLayout assets" >&2; exit 5; }
deck="$klayout_dir/drc/sky130A_mr.drc"
[[ -f "$deck" && -r "$deck" ]] || { echo "missing or unreadable deck: $deck" >&2; exit 5; }

tmp_report=$(mktemp .drc.native.XXXXXXXX)
trap 'rm -f -- "$tmp_report"' EXIT
rc=0
klt drc --engine klayout "${pdk_args[@]}" --deck-file "$deck" \
  --deck-var feol=true --deck-var beol=true --deck-var offgrid=true \
  --deck-var "top_cell=$block" --top "$block" --format json \
  -o "$tmp_report" "$block.gds" > /dev/null || rc=$?
case "$rc" in 0|3|4) ;; *) exit "$rc" ;; esac

"$KLT_PY" - "$tmp_report" "$deck" "$pdk_root" <<'PY'
import json
import sys
from pathlib import Path

from klayout_tools.env_provenance import find_absolute_path_fields

path, deck, pdk_root = sys.argv[1:]
with open(path) as handle:
    report = json.load(handle)
environment = report["environment"]
binary = Path(environment["klayout_binary"])
environment["klayout_binary"] = f"<KLAYOUT_BIN_DIR>/{binary.name}"
# klt leaves the absolute deck path when the active symlink points outside the root.
if report["deck"] == deck:
    report["deck"] = f"$PDK_ROOT/{Path(deck).relative_to(pdk_root).as_posix()}"
remaining = find_absolute_path_fields(report)
if remaining:
    raise SystemExit(f"absolute host path(s) still in {path}: {remaining}")
with open(path, "w") as handle:
    handle.write(json.dumps(report, indent=2) + "\n")
PY
mv -- "$tmp_report" drc.native.report.json

echo "$(klt --version): drc --engine klayout --pdk sky130A (sky130A_mr.drc feol/beol/offgrid) -> exit $rc"
exit "$rc"

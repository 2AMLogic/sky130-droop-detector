#!/usr/bin/env bash
# Usage: layout/drc-native-mr.sh <block>
# Run the installed PDK's sky130A_mr.drc with FEOL, BEOL and off-grid groups
# enabled over the block GDS (layout/detector_top.gds for the assembly), and
# publish layout/<block>/drc.native.report.json. Exit 0, 3 or 4 is the native
# verdict (clean / violations / coverage_unknown) and the report is published.
# Any other failure (missing deck, missing klayout, path-scrub failure) exits
# non-zero and leaves a previously committed report untouched.
# glitch_filter's documented entry point (glitch_filter/drc-native.sh) execs
# this runner, so both commands regenerate the same canonical block report.
set -euo pipefail

block="${1:?usage: drc-native-mr.sh <block>}"
case "$block" in
  comparator|flag_logic|glitch_filter|threshold_ref) gds="$block.gds" ;;
  detector_top) gds="../detector_top.gds" ;;
  *) echo "unsupported block: $block" >&2; exit 2 ;;
esac

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$script_dir/$block"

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
  -o "$tmp_report" "$gds" > /dev/null || rc=$?
case "$rc" in 0|3|4) ;; *) exit "$rc" ;; esac

"$KLT_PY" "$script_dir/scrub_native_drc_report.py" \
  --deck "$deck" --pdk-root "$pdk_root" -- "$tmp_report"
mv -- "$tmp_report" drc.native.report.json

echo "$(klt --version): drc --engine klayout --pdk sky130A (sky130A_mr.drc feol/beol/offgrid) -> exit $rc"
exit "$rc"

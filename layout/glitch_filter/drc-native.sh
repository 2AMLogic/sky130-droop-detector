#!/usr/bin/env bash
# Run the installed sky130A.lydrc using standalone KLayout. build.sh only
# needs a discoverable sky130A/libs.tech directory for its curated check.
# Publish the path-checked report and return the native verdict (0, 3 or 4).
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$script_dir"

KLT_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
if [ ! -x "$KLT_PY" ]; then
  KLT_PY=python3
fi

tmp_report=$(mktemp .drc.native.XXXXXXXX)
trap 'rm -f -- "$tmp_report"' EXIT
rc=0
klt drc --engine klayout --pdk sky130A --top glitch_filter --format json \
  -o "$tmp_report" glitch_filter.gds > /dev/null || rc=$?
case "$rc" in 0|3|4) ;; *) exit "$rc" ;; esac

"$KLT_PY" "$script_dir/../scrub_native_drc_report.py" -- "$tmp_report"
mv -- "$tmp_report" drc.native.report.json

echo "$(klt --version): drc --engine klayout --pdk sky130A (sky130A.lydrc) -> exit $rc"
exit "$rc"

#!/usr/bin/env bash
# Run the installed sky130A.lydrc using standalone KLayout. build.sh only
# needs a discoverable sky130A/libs.tech directory for its curated check.
# Publish the path-checked report and return the native verdict (0, 3 or 4).
set -euo pipefail

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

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

echo "$(klt --version): drc --engine klayout --pdk sky130A (sky130A.lydrc) -> exit $rc"
exit "$rc"

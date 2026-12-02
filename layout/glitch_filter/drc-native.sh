#!/usr/bin/env bash
# Re-run the PDK's own sky130A.lydrc deck on glitch_filter.gds. Needs the
# sky130A install (klt resolves it) and a standalone `klayout` on PATH, so it
# is separate from build.sh (which needs neither). Writes
# drc.native.report.json and prints the exit code klt returned:
# 0 = clean, 3 = violations. On klt 0.9.3.dev6644 the measurement is exit 3
# with one m3.3ab (README.md, "PDK-native deck").
#
# klt records the PATH-resolved klayout binary as an absolute path, which
# `klt env-provenance lint-envelope` flags in a committed envelope; the
# documented remedy (env-provenance.md, "Redacting a foreign payload:
# scrub_payload") is applied here so the file passes the lint.
set -uo pipefail

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

KLT_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
if [ ! -x "$KLT_PY" ]; then
  KLT_PY=python3
fi

rc=0
klt drc --engine klayout --pdk sky130A --top glitch_filter --format json \
  -o drc.native.report.json glitch_filter.gds > /dev/null || rc=$?

"$KLT_PY" - drc.native.report.json <<'PY'
import json
import sys

from klayout_tools.env_provenance import find_absolute_path_fields, scrub_payload

path = sys.argv[1]
with open(path) as handle:
    report = json.load(handle)
clean = scrub_payload(report, [("/usr/bin", "<KLAYOUT_BIN_DIR>")])
remaining = find_absolute_path_fields(clean)
if remaining:
    raise SystemExit(f"absolute host path(s) still in {path}: {remaining}")
with open(path, "w") as handle:
    handle.write(json.dumps(clean, indent=2) + "\n")
PY

echo "klt $(klt --version): drc --engine klayout --pdk sky130A (sky130A.lydrc) -> exit $rc"
exit "$rc"

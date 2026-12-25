#!/usr/bin/env bash
# Re-run the out-of-the-box `klt layout-plan execute` probe recorded in
# REPROBE.md: the same six devices as layout_plan.json, declared with only
# their array shape (one row, default 0 um spacing, no tap/guard-ring groups,
# no explicit flavour). Writes the response to layout_plan.reprobe.report.json
# (regenerated on each run, git-ignored, not committed; REPROBE.md is the
# record) and prints the exit code klt returned. The exit code is the measurement:
# 3 = placed, but some nets unrouted / unmapped on the running klt.
set -euo pipefail

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

tmp_report=$(mktemp .layout_plan.reprobe.XXXXXXXX)
trap 'rm -f -- "$tmp_report"' EXIT
rc=0
klt layout-plan execute layout_plan.reprobe.json --format json \
  > "$tmp_report" || rc=$?
case "$rc" in 0|3) ;; *) exit "$rc" ;; esac
python3 - "$tmp_report" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
print("unrouted_nets:", r["unrouted_nets"])
print("unmapped_netlist_nets:", r["unmapped_netlist_nets"])
for entry in r["unrouted_reasons"]:
    print(f"  {entry['net']}: {entry['reason']}")
PY
mv -- "$tmp_report" layout_plan.reprobe.report.json
echo "$(klt --version): layout-plan execute layout_plan.reprobe.json -> exit $rc"
exit "$rc"

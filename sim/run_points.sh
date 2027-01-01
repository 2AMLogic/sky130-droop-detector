#!/usr/bin/env bash
# Benches at chosen detector supplies, one after another, for a batch-fleet shard. The bench
# drivers take their corner from the environment and a repo-script shard takes arguments, so
# this maps one to the other and adds nothing:
#   sim/run_points.sh <outdir> <runner> <VSUP> [<runner> <VSUP>]...
#   <runner>  a bench listed in sim/inventory.json "testbenches"; any other path, or an
#             incomplete pair, exits 2 before anything runs
#   <VSUP>    detector supply in volts, handed to the bench unchanged (the bench validates it)
#   <outdir>  must not exist yet; point NN (two digits, argument order) gets <outdir>/NN/
#             with point ("<runner> <VSUP>"), record.txt (what the bench wrote to RECORD;
#             absent when it wrote none), stderr.txt and exit (the bench's exit status)
# Every point runs even when an earlier one fails closed, so a miss comes back beside the
# rest. Exits 0 when every bench exited 0, else 1. PDK_ROOT and the other bench variables
# pass through unchanged.
# The benches are single-threaded, so a supply grid packs into one shard per netlist, not
# one instance per point (2am infra/aws/repo-script-submit.py; never a local loop on a
# dispatch worker):
#   repo-script-submit.py --source-dir . --script sim/run_points.sh --image-profile sim \
#     --needs pdk:sky130A --needs tool:ngspice --needs tool:klt --output sim/points \
#     --wait-for-capacity 600 \
#     --shard "sim/points sim/tb_iq/run.sh 2.97 sim/tb_iq/run.sh 3.3 sim/tb_iq/run.sh 3.63"
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
if [ "$#" -lt 3 ] || [ $(( ($# - 1) % 2 )) -ne 0 ]; then
  echo "usage: sim/run_points.sh <outdir> <runner> <VSUP> [<runner> <VSUP>]..." >&2; exit 2
fi
dest="$1"; shift
points=("$@")
for ((i = 0; i < ${#points[@]}; i += 2)); do
  jq -e --arg r "${points[i]}" '.testbenches | index($r) != null' "$here/inventory.json" >/dev/null 2>&1 \
    || { echo "FAIL: ${points[i]} is not a bench in sim/inventory.json" >&2; exit 2; }
done
[ ! -e "$dest" ] && mkdir -p "$dest" && out="$(cd "$dest" && pwd)" \
  || { echo "FAIL: $dest exists or cannot be created" >&2; exit 2; }
failed=0
for ((i = 0; i < ${#points[@]}; i += 2)); do
  runner="${points[i]}" vsup="${points[i + 1]}"
  dir="$out/$(printf '%02d' $((i / 2)))"
  mkdir "$dir" || exit 2
  echo "$runner $vsup" > "$dir/point"
  echo "== $runner at $vsup V" >&2
  rc=0
  VSUP="$vsup" RECORD="$dir/record.txt" "$here/../$runner" 2> "$dir/stderr.txt" || rc=$?
  echo "$rc" > "$dir/exit"
  cat "$dir/stderr.txt" >&2
  [ "$rc" -eq 0 ] || failed=1
done
exit "$failed"

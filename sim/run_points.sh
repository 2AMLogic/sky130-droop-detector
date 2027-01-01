#!/usr/bin/env bash
# Benches at chosen detector supplies and temperatures, for a batch-fleet shard. The bench
# drivers take their corner from the environment and a repo-script shard takes arguments, so
# this maps one to the other and adds nothing:
#   sim/run_points.sh [-j <N>] <outdir> <runner> <point> [<runner> <point>]...
#   -j <N>    run up to N points at once (default 1); N is the shard instance's business,
#             never a dispatch worker's
#   <runner>  a bench listed in sim/inventory.json "testbenches"; any other path, or an
#             incomplete pair, exits 2 before anything runs
#   <point>   <VSUP>[@<TEMP_C>]: detector supply in volts and, optionally, temperature in
#             degrees C, handed to the bench unchanged (the bench validates them). A
#             temperature for a runner that does not read TEMP_C exits 2 before anything runs
#   <outdir>  must not exist yet; point NN (two digits, argument order) gets <outdir>/NN/
#             with point ("<runner> <point>"), record.txt (what the bench wrote to RECORD;
#             absent when it wrote none), stderr.txt and exit (the bench's exit status)
# Every point runs even when an earlier one fails closed, so a miss comes back beside the
# rest. Exits 0 when every bench exited 0, else 1. PDK_ROOT and the other bench variables
# pass through unchanged.
# The benches are single-threaded, so a grid packs into one shard per netlist, not one
# instance per point (2am infra/aws/repo-script-submit.py; never a local loop on a
# dispatch worker):
#   repo-script-submit.py --source-dir . --script sim/run_points.sh --image-profile sim \
#     --needs pdk:sky130A --needs tool:ngspice --needs tool:klt --output sim/points \
#     --wait-for-capacity 600 \
#     --shard "-j 12 sim/points sim/tb_iq/run.sh 2.97 sim/tb_iq/run.sh 3.3@125"
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
usage() { echo "usage: sim/run_points.sh [-j <N>] <outdir> <runner> <VSUP>[@<TEMP_C>] [<runner> <VSUP>[@<TEMP_C>]]..." >&2; exit 2; }
width=1
if [ "${1:-}" = -j ]; then
  [[ ${2:-} =~ ^[1-9][0-9]*$ ]] || usage
  width="$2"; shift 2
fi
[ "$#" -ge 3 ] && [ $(( ($# - 1) % 2 )) -eq 0 ] || usage
dest="$1"; shift
points=("$@")
for ((i = 0; i < ${#points[@]}; i += 2)); do
  jq -e --arg r "${points[i]}" '.testbenches | index($r) != null' "$here/inventory.json" >/dev/null 2>&1 \
    || { echo "FAIL: ${points[i]} is not a bench in sim/inventory.json" >&2; exit 2; }
  if [[ ${points[i + 1]} == *@* ]] && ! grep -q TEMP_C "$here/../${points[i]}"; then
    echo "FAIL: ${points[i]} takes no TEMP_C; cannot run it at ${points[i + 1]}" >&2; exit 2
  fi
done
[ ! -e "$dest" ] && mkdir -p "$dest" && out="$(cd "$dest" && pwd)" \
  || { echo "FAIL: $dest exists or cannot be created" >&2; exit 2; }
run_point() {  # <dir> <runner> <point>
  local rc=0 vars=("VSUP=${3%%@*}" "RECORD=$1/record.txt")
  [[ $3 != *@* ]] || vars+=("TEMP_C=${3#*@}")
  env "${vars[@]}" "$here/../$2" 2> "$1/stderr.txt" || rc=$?
  echo "$rc" > "$1/exit"
}
dirs=()
for ((i = 0; i < ${#points[@]}; i += 2)); do
  dir="$out/$(printf '%02d' $((i / 2)))"
  mkdir "$dir" || exit 2
  dirs+=("$dir")
  echo "${points[i]} ${points[i + 1]}" > "$dir/point"
  while [ "$(jobs -rp | wc -l)" -ge "$width" ]; do wait -n; done
  run_point "$dir" "${points[i]}" "${points[i + 1]}" &
done
wait
failed=0
for dir in "${dirs[@]}"; do
  echo "== $(cat "$dir/point"): exit $(cat "$dir/exit" 2>/dev/null || echo missing)" >&2
  cat "$dir/stderr.txt" >&2
  [ "$(cat "$dir/exit" 2>/dev/null)" = 0 ] || failed=1
done
exit "$failed"

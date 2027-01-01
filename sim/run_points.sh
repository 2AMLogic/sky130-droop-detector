#!/usr/bin/env bash
# Benches at chosen detector supplies and temperatures, for a batch-fleet shard. The bench
# drivers take their corner from the environment and a repo-script shard takes arguments, so
# this maps one to the other and adds nothing:
#   sim/run_points.sh [-j <N>] <outdir> <runner> <point> [<runner> <point>]...
#   -j <N>    run up to N points at once (default 1); N is the shard instance's business,
#             never a dispatch worker's
#   <runner>  a bench listed in sim/inventory.json "testbenches"; any other path, or an
#             incomplete pair, exits 2 before anything runs
#   <point>   <VSUP>[@<TEMP_C>[@<PROC>]]: detector supply in volts and, optionally,
#             temperature in degrees C and process corner, handed to the bench unchanged. The
#             corner must be spelled as the model lib spells it (tt ss ff sf fs, lower case):
#             ngspice also accepts SS, but the record would then lose its model hashes, so
#             any other spelling exits 2 before anything runs. The supply must be a positive
#             plain decimal and the temperature a signed one (-40, not m40: ngspice warns and
#             simulates 27 C instead). Or the word "default", which sets none of them and is the
#             only point a fixed bench accepts. What each bench reads is listed in reads()
#             below; a value the bench would ignore exits 2 before anything runs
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
usage() { echo "usage: sim/run_points.sh [-j <N>] <outdir> <runner> <VSUP>[@<TEMP_C>[@<PROC>]]|default [<runner> <point>]..." >&2; exit 2; }
reads() {  # <runner>: the point variables its deck uses. An unlisted bench is a fixed one.
  case "$1" in
    sim/tb_false_flag/run.sh|sim/tb_iq/run.sh|sim/tb_threshold_accuracy/run.sh) echo "VSUP TEMP_C PROC" ;;
    sim/tb_ref_droop/run_loaded.sh) echo "VSUP TEMP_C" ;;
    sim/tb_latency/run.sh|sim/tb_ref_droop/run.sh) echo "VSUP" ;;
  esac
}
width=1
if [ "${1:-}" = -j ]; then
  [[ ${2:-} =~ ^[1-9][0-9]*$ ]] || usage
  width="$2"; shift 2
fi
[ "$#" -ge 3 ] && [ $(( ($# - 1) % 2 )) -eq 0 ] || usage
dest="$1"; shift
points=("$@")
decimal='([0-9]+([.][0-9]+)?|[.][0-9]+)'
vsups=(); temps=(); procs=()  # the fields as checked here; run_point gets these, not a second parse
for ((i = 0; i < ${#points[@]}; i += 2)); do
  n=$((i / 2)); point="${points[i + 1]}"
  jq -e --arg r "${points[i]}" '.testbenches | index($r) != null' "$here/inventory.json" >/dev/null 2>&1 \
    || { echo "FAIL: ${points[i]} is not a bench in sim/inventory.json" >&2; exit 2; }
  # `read` below stops at a newline, so anything after one would go unchecked and unused.
  [[ $point != *[[:cntrl:]]* ]] \
    || { printf 'FAIL: control character in point %q\n' "$point" >&2; exit 2; }
  vsups[n]=''; temps[n]=''; procs[n]=''
  [ "$point" != default ] || continue
  case "$point" in
    *@*@*@*|@*|*@|*@@*) usage ;;
    *@*@*) wants="VSUP TEMP_C PROC" ;;
    *@*) wants="VSUP TEMP_C" ;;
    *) wants=VSUP ;;
  esac
  IFS=@ read -r vsup temp proc <<< "$point"
  [[ $vsup =~ ^$decimal$ && $vsup =~ [1-9] ]] \
    || { echo "FAIL: supply '$vsup' in $point is not a positive decimal voltage" >&2; exit 2; }
  [[ $wants == VSUP || $temp =~ ^[+-]?$decimal$ ]] \
    || { echo "FAIL: temperature '$temp' in $point is not a signed decimal" >&2; exit 2; }
  if [[ $wants == *PROC ]]; then
    case "$proc" in
      tt|ss|ff|sf|fs) ;;
      *) echo "FAIL: unknown process corner in $point; use tt, ss, ff, sf or fs" >&2; exit 2 ;;
    esac
  fi
  for want in $wants; do
    [[ " $(reads "${points[i]}") " == *" $want "* ]] \
      || { echo "FAIL: ${points[i]} takes no $want; cannot run it at $point" >&2; exit 2; }
  done
  vsups[n]="$vsup"; temps[n]="$temp"; procs[n]="$proc"
done
[ ! -e "$dest" ] && mkdir -p "$dest" && out="$(cd "$dest" && pwd)" \
  || { echo "FAIL: $dest exists or cannot be created" >&2; exit 2; }
run_point() {  # <dir> <runner> <vsup> <temp> <proc>; an empty field is left unset
  local rc=0 vars=("RECORD=$1/record.txt")
  [ -z "$3" ] || vars+=("VSUP=$3")
  [ -z "$4" ] || vars+=("TEMP_C=$4")
  [ -z "$5" ] || vars+=("PROC=$5")
  env -u VSUP -u TEMP_C -u PROC "${vars[@]}" "$here/../$2" 2> "$1/stderr.txt" || rc=$?
  echo "$rc" > "$1/exit"
}
dirs=()
for ((i = 0; i < ${#points[@]}; i += 2)); do
  dir="$out/$(printf '%02d' $((i / 2)))"
  mkdir "$dir" || exit 2
  dirs+=("$dir")
  echo "${points[i]} ${points[i + 1]}" > "$dir/point"
  while [ "$(jobs -rp | wc -l)" -ge "$width" ]; do wait -n; done
  run_point "$dir" "${points[i]}" "${vsups[i / 2]}" "${temps[i / 2]}" "${procs[i / 2]}" &
done
wait
failed=0
for dir in "${dirs[@]}"; do
  echo "== $(cat "$dir/point"): exit $(cat "$dir/exit" 2>/dev/null || echo missing)" >&2
  cat "$dir/stderr.txt" >&2
  [ "$(cat "$dir/exit" 2>/dev/null)" = 0 ] || failed=1
done
exit "$failed"

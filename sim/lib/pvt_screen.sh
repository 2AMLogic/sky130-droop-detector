# Shared driver of the two block-level PVT screens. Source it; do not execute it.
# The caller sets `block` (filter | flag) and `sim` (the sim/ directory).
# The 45-point grid runs on the Spot batch fleet (--batch-set), and so does the flag
# bench's one-point negative control, one more member of the same set: NOTHING runs
# on the submitting host, whose load from other sweeps starved a local control past
# its budget, and NOTHING falls back to a local grid (a failed submit exits 4).
# Env: PDK_ROOT (optional), KLT (default klt), RECORD (output path, default stdout),
#      PDK_PIN (pin file), KEEP (dir to keep requests and reports in; must be empty),
#      CAPACITY (batch.capacity of every fleet job: spot, the default, or on-demand,
#      which the fleet does not hold to its Spot vCPU budget and bills at list rate;
#      the record states what the workers ran on).
# Exit: 0 pass; 2 pin / generation; 4 evidence incomplete; 6 control not detected;
#       7 a point is outside a bound. The record is written for 0, 7 and for a
#       complete set of reports with a point that has no result (4).
. "$sim/lib/pdk_pin.sh"
pdk_pin_resolve
screen="$sim/lib/pvt_screen.py"
if [ -n "${KEEP:-}" ]; then
  work="$KEEP"; mkdir -p -- "$work"
  [ -z "$(ls -A "$work")" ] || { echo "FAIL: KEEP dir is not empty: $work" >&2; exit 2; }
else
  work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
fi
work="$(cd "$work" && pwd)"
python3 -I "$screen" gen "$block" "$work/req" > "$work/members" || exit 2
mapfile -t members < "$work/members"
requests=()
for m in "${members[@]}"; do requests+=("$work/req/$m"); done
if [ "$block" = flag ]; then
  python3 -I "$screen" control "$work/control" || exit 2
  requests+=("$work/control/control.request.json")
fi
rc=0
(cd "$work" && "${KLT:-klt}" sim --batch-set "${requests[@]}" --backend batch --max-in-flight 2 --max-concurrent-jobs 2 \
  --capacity-retries 3 --wait-for-capacity 600 -o "$work/out" --format json \
  > "$work/set.json" 2> "$work/stderr.log") || rc=$?
grc=0
python3 -I "$screen" report "$block" "$work" > "$work/record" || grc=$?
if [ "$grc" != 0 ] && [ "$grc" != 7 ]; then
  tail -n 30 "$work/stderr.log" >&2
  echo "klt sim --batch-set exit $rc" >&2
  [ -s "$work/record" ] || exit "$grc"
fi
cat "$work/record" > "${RECORD:-/dev/stdout}"
exit "$grc"

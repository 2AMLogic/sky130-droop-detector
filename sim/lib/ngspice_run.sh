# Shared ngspice run / result-check helpers for the sim/*/run.sh bench drivers. Source it;
# do not execute it. Fail-closed: every failure prints "FAIL: ..." to stderr plus the last
# 40 lines of the offending log, and exits 3 (bench problems; 2 is reserved for pin / PDK
# problems, see pdk_pin.sh).
# Optional: set NGSPICE_CTX (e.g. "at tap 0.9") to append context to the FAIL messages.
#
# Host-concurrency policy for local ngspice lives here and nowhere else: ngspice_run forces
# SIM_NGSPICE_THREADS into every deck it runs, so all twelve local benches get the same cap
# without each one restating it. Change the one line below when the host policy changes.
#
# Which knob actually works (measured, not assumed — ngspice-47p1, this worker class,
# sampling /proc/<pid>/status Threads across a detector_top transient; see PR for #85):
#   * in-deck `.control` `set num_threads=N`  -> EFFECTIVE, and wins over everything else,
#     because the deck's .control block is sourced last, after every init file.
#   * `OMP_NUM_THREADS=N` in the environment   -> NO EFFECT AT ALL. ngspice calls
#     omp_set_num_threads() from the `num_threads` variable at circuit setup, which
#     overrides the OpenMP environment ICV. Measured: env 8 + no deck setting -> 1 thread;
#     deck 8 + env 1 -> 8 threads. Do not add an OMP_NUM_THREADS export to a bench; it is
#     a knob that reads as policy and does nothing.
#   * `ngspice -D num_threads=N` on the command line -> NO EFFECT; the init files that load
#     afterwards overwrite it, and -n does not suppress ngspice's own scripts/spinit.
#   * `scripts/spinit` (shipped with the ngspice build) sets num_threads=8 here, and an
#     unversioned host `~/.spiceinit` (or a ./.spiceinit in the cwd) overrides that. So a
#     deck that sets nothing does NOT run single-threaded — it runs at whatever this host's
#     init files happen to say, which is not versioned with the evidence it produces.
#     Forcing the value in-deck is what makes a sim/ record reproducible off this host.

# SIM_NGSPICE_THREADS: OpenMP threads per local ngspice process, for every bench. One.
# Justification: this worker class shares 8 cores with up to a dozen concurrent sweeps, so
# the host rule is to keep core use modest; and single-threaded is the only setting under
# which the BSIM4 device load is order-deterministic, which is what lets an appended sim/
# record be reproduced rather than merely re-run. Benches that want more cores belong on
# the batch fleet via `klt sim` (sim/tb_rail_model_check, sim/tb_threshold_mc), not here.
SIM_NGSPICE_THREADS=1

# sim_workdir: create the scratch dir $work (removed on exit) in the caller's scope.
sim_workdir() { work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT; }

# ngspice_log_fail <message> <log>: print FAIL: <message> and the log tail, exit 3.
ngspice_log_fail() { echo "FAIL: $1" >&2; tail -40 "$2" >&2; exit 3; }

# sim_thread_cap <deck>: rewrite <deck> in place so its .control block sets the repo thread
# policy and nothing else does. Drops any `set num_threads=` the deck already carries, then
# inserts SIM_NGSPICE_THREADS as the first line of the first .control block. Idempotent.
# Fail-closed: a deck with no .control block cannot carry the policy at all, so exit 3
# rather than let it inherit the host's init files.
sim_thread_cap() {
  grep -q '^\.control' "$1" \
    || { echo "FAIL: deck has no .control block, so the repo ngspice thread cap cannot be applied${NGSPICE_CTX:+ $NGSPICE_CTX}: $1" >&2; exit 3; }
  awk -v n="$SIM_NGSPICE_THREADS" '
    /^[[:space:]]*set[[:space:]]+num_threads[[:space:]]*=/ { next }
    { print }
    !done && /^\.control/ { print "set num_threads=" n; done = 1 }
  ' "$1" > "$1.capped" && mv "$1.capped" "$1"
}

# ngspice_run <deck> <log>: one batch ngspice run; sets RESULT_LOG=<log> for get, and
# SIM_NGSPICE_THREADS_USED for pdk_record_header (see pdk_pin.sh). The deck is
# thread-capped first, so the policy above applies whether or not the bench's
# own template mentions threads. Decks are generated into the caller's $work, so the
# in-place rewrite only ever touches scratch.
ngspice_run() {
  RESULT_LOG="$2"
  sim_thread_cap "$1"
  # Mark that a local run happened and at which cap, for the record header.
  # pdk_pin.sh reads a variable this file sets; every bench that calls
  # pdk_record_header sources this file first, and the assignment survives all the
  # call forms the benches use (plain, NGSPICE_CTX assignment prefix, wrapper fn).
  SIM_NGSPICE_THREADS_USED="$SIM_NGSPICE_THREADS"
  # A blank .temp draws no warning at all: ngspice simulates 0 C and exits 0.
  ! grep -Eq '^\.temp[[:space:]]*$' "$1" \
    || { echo "FAIL: deck has a blank .temp, which ngspice runs at 0 C${NGSPICE_CTX:+ $NGSPICE_CTX}" >&2; exit 3; }
  ngspice -b -o "$2" "$1" >/dev/null 2>&1 \
    || ngspice_log_fail "ngspice exited non-zero${NGSPICE_CTX:+ $NGSPICE_CTX}; log:" "$2"
  # A malformed .temp is only a warning: ngspice then simulates 27 C and still exits 0.
  ! grep -aq 'Could not set temperature' "$2" \
    || ngspice_log_fail "ngspice ignored the deck temperature${NGSPICE_CTX:+ $NGSPICE_CTX}; log:" "$2"
}

# require_results <log> <key>...: the first result for each key must be a complete
# signed or unsigned decimal, optionally in scientific notation. Trailing whitespace
# (including the CR in CRLF logs) is rejected so the recorded value is numeric verbatim.
require_results() {
  local log="$1" k number='[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?'
  shift
  for k in "$@"; do
    result_of "$log" "$k" | LC_ALL=C grep -aExq "$number" \
      || ngspice_log_fail "missing or invalid '$k' result${NGSPICE_CTX:+ $NGSPICE_CTX} in ngspice log" "$log"
  done
}

# result_of <log> <key>: stop at the first "RESULT <key> =" prefix. Emit the value
# only when a literal space follows the equals sign.
result_of() {
  awk -v label="RESULT $2 =" '
    index($0, label) == 1 {
      if (substr($0, length(label) + 1, 1) == " ") print substr($0, length(label) + 2)
      exit
    }
  ' "$1"
}

# get <key>: result_of on the log of the last ngspice_run.
get() { result_of "$RESULT_LOG" "$1"; }

# Validate the two corner fields before substituting them into a deck. Keep
# the section spelling identical to pdk_model_files and sim/run_points.sh.
sim_validate_corner() {
  [[ $1 =~ ^(tt|ss|ff|sf|fs)$ ]] || { echo "FAIL: PROC '$1' is not one of tt, ss, ff, sf, fs" >&2; exit 2; }
  [[ $2 =~ ^[+-]?([0-9]+([.][0-9]+)?|[.][0-9]+)$ ]] || { echo "FAIL: TEMP_C '$2' is not a signed decimal" >&2; exit 2; }
}

# detector_cases_run <netlist> <cases> <process> <temp> <meas> <key>...: render, run and validate the
# shared DUT fixture sim/lib/detector_top_cases.spice for tb_latency, tb_min_width and
# tb_supply_headroom. <cases> is the driver's own .control snippet, inserted at
# __CASES__; $lib (pdk_pin_resolve) and <netlist> fill the placeholders. The deck and
# log are $work/tb.spice and $work/ngspice.log; RESULT_LOG stays set for get. After the
# run, in order: NEGCTL_DROP_KEY deletes its nominated result line; a failed .meas named
# in the <meas> alternation fails with the whole log; require_results checks <key>....
# Needs $sim, $lib and $work.
detector_cases_run() {
  local net="$1" cases="$2" proc="$3" temp="$4" meas="$5"; shift 5
  sed -e "s#__PDK_LIB__#$lib#;s#__NETLIST__#$net#;s#__PROC__#$proc#;s#__TEMP__#$temp#" \
    -e "/^__CASES__\$/{r $cases" -e "d}" \
    "$sim/lib/detector_top_cases.spice" > "$work/tb.spice"
  reference_run "$work/tb.spice" "$work/ngspice.log" "$net"
  if [ -n "${NEGCTL_DROP_KEY:-}" ]; then sed -i "/^RESULT ${NEGCTL_DROP_KEY} = /d" "$work/ngspice.log"; fi
  if grep -Eqi "(^| )($meas) +.*failed|measure.*failed" "$work/ngspice.log"; then
    echo "FAIL: a .meas failed (no crossing found); log:" >&2; cat "$work/ngspice.log" >&2; exit 3; fi
  require_results "$work/ngspice.log" "$@"
}

# Use for every pre-biased detector_top / threshold_ref fixture. Pass the
# netlist as argument 3 of reference_run for comparisons to the pre-npn DUT.
reference_prepare() {
  python3 -I "$sim/lib/reference.py" prepare "$@" || exit 3
}
reference_check() {
  python3 -I "$sim/lib/reference.py" check "$1" "$2" > "$2.vref" || exit 3
}
reference_run() {
  local seed=()
  if [[ -n ${3:-} ]] && ! grep -qi '^XQ1 vd vd vm ' "$3"; then seed=(--no-npn); fi
  reference_prepare "$1" "${seed[@]}"
  ngspice_run "$1" "$2"
  local drop="${NEGCTL_DROP:-${NEGCTL_DROP_KEY:-}}"
  if [[ $drop =~ ^(vref|vsup|live|sticky)_x[[:alnum:]]+_[0-9]+$ ]]; then
    sed -i "/^RESULT $drop = /d" "$2"
  fi
  reference_check "$1" "$2"
}

# Shared PDK-pin gate for the sim/*/run.sh bench drivers. Source it; do not execute it.
# The driver must already have set `sim` (the sim/ directory). It is fail-closed:
# every failure prints "FAIL: ..." to stderr and exits 2 (pin / PDK problems).
# Env: PDK_ROOT (optional, passed to klt), KLT (default: klt),
#      PDK_PIN (pin file, default $sim/pdk.json; overridden for negative controls).

# pdk_pin_resolve: read the pin, resolve the PDK with klt, check the SOURCES first
# line against the pin and the model lib is readable. Sets (unexported, caller scope):
# pin variant want KLT found root src got lib.
pdk_pin_resolve() {
  pin="${PDK_PIN:-$sim/pdk.json}"
  variant="$(jq -er .variant "$pin")"
  want="$(jq -er .sources_line "$pin")"
  KLT="${KLT:-klt}"

  found="$($KLT pdk find --pdk "$variant" ${PDK_ROOT:+--pdk-root "$PDK_ROOT"} 2>&1)" || {
    echo "FAIL: klt pdk find could not resolve $variant (PDK_ROOT=${PDK_ROOT:-unset}); pin is: $want" >&2
    echo "$found" >&2; exit 2; }
  root="$(sed -n 's/^root: //p' <<<"$found")"
  src="$root/$variant/SOURCES"
  [ -n "$root" ] && [ -s "$src" ] || { echo "FAIL: SOURCES missing or empty at '$src'; pin is: $want" >&2; exit 2; }
  got="$(head -n1 "$src")"
  [ "$got" = "$want" ] || { echo "FAIL: PDK revision mismatch; pin is '$want', found '$got' in $src" >&2; exit 2; }

  lib="$root/$variant/libs.tech/combined/sky130.lib.spice"
  [ -r "$lib" ] || { echo "FAIL: model lib unreadable: $lib" >&2; exit 2; }
}

# pdk_model_files <process-section> <outfile>: the model files the netlist pulls in:
# the lib itself plus the includes of the given section (tt, ss, ...). Needs $lib.
# Fail-closed: ngspice matches section names case-insensitively and this collector does not,
# so a name that is not spelled as the lib spells it exits 2 instead of hashing the lib alone.
pdk_model_files() {
  local cdir includes; cdir="$(dirname "$lib")"
  includes="$(awk -v s="$1" '$1 == ".lib" && $2 == s {on = 1} $1 == ".endl" {on = 0} on && $1 == ".include" {print $2}' "$lib")"
  [ -n "$includes" ] || { echo "FAIL: no model includes for process section '$1' in $lib (section names are case-sensitive here)" >&2; exit 2; }
  { echo "$lib"; sed "s#^#$cdir/#" <<<"$includes"; } > "$2"
}

# pdk_record_header [<key> <path> <display>]...: print the provenance block of a record:
# the local version stamp (and full banner for a local run), thread count, klt and
# pdk_sources, one "<key>: <sha256 of path>  <display>" line per
# triple (netlists, checkers; in the given order), then model_files_sha256 with the hash of
# every model file listed in $work/files. Fail-closed: an unreadable model file or an
# unreadable triple path exits 2, so a record never carries an incomplete hash list.
# Needs $KLT, $got, $root and $work/files (pdk_pin_resolve + pdk_model_files).
pdk_record_header() {
  local banner stamp='' version='(^|[[:space:]])(ngspice-[0-9]+([.][0-9]+)*)([[:space:]:]|$)'
  banner=$(ngspice --version 2>&1) || banner=
  if [[ $banner =~ $version ]]; then stamp=${BASH_REMATCH[2]}; fi
  if [[ -n ${SIM_NGSPICE_THREADS_USED:-} ]]; then
    if [[ -z ${stamp:-} ]]; then
      echo "FAIL: could not determine the local ngspice version" >&2
      exit 2
    fi
    printf 'ngspice: %s\nngspice_version_banner:\n' "$stamp"
    sed 's/^/  /' <<< "$banner"
  elif [[ -n ${stamp:-} ]]; then
    printf 'ngspice: %s\n' "$stamp"
  fi
  # ngspice_threads: the thread policy ngspice_run actually applied to the deck, so a
  # record states it instead of leaving the reader to resolve the commit and read
  # ngspice_run.sh. Coupling: SIM_NGSPICE_THREADS_USED is set by sim/lib/ngspice_run.sh;
  # every caller of this function sources that file first. It is unset exactly when no
  # local ngspice ran (e.g. a klt sim --batch-set bench), so say so rather than imply a
  # count that did no work — such a record's backend: line says where it ran.
  echo "ngspice_threads: ${SIM_NGSPICE_THREADS_USED:-none (no local ngspice run; see backend:)}"
  echo "klt: $($KLT --version)"
  echo "pdk_sources: $got"
  while [ "$#" -ge 3 ]; do
    [ -r "$2" ] || { echo "FAIL: unreadable $3" >&2; exit 2; }
    echo "$1: $(sha256sum "$2" | cut -d' ' -f1)  $3"
    shift 3
  done
  if compgen -G "$work/*.log.vref" > /dev/null; then
    echo "initial operating points:"
    cat "$work"/*.log.vref
  fi
  echo "model_files_sha256:"
  local f
  while read -r f; do [ -r "$f" ] || { echo "FAIL: unreadable model file $f" >&2; exit 2; }
    printf '  %s  %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "${f#"$root"/}"; done < "$work/files"
}

"""Check tracked local simulation records against the ngspice major in the toolchain pin."""

import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
VERSION = r"ngspice-([0-9]+)(?:\.[0-9]+)*"
FALSE_FLAG_VERDICT = "verdict (this corner, graded cases only): "

# These append-only records predate DR-004 and document historical runs.
HISTORICAL_46 = {
    "sim/smoke/records/2026-10-17-smoke-tt.txt",
    "sim/tb_comparator/records/2026-10-27-tb_comparator-tt.txt",
    "sim/tb_false_flag/records/2026-11-05-negctl-forced-flag.txt",
    "sim/tb_false_flag/records/2026-11-05-tb_false_flag-tt.txt",
    "sim/tb_filter/records/2026-11-05-tb_filter-tt.txt",
    "sim/tb_flag_logic/records/2026-11-05-tb_flag_logic-tt.txt",
    "sim/tb_iq/records/2026-11-05-tb_iq-tt.txt",
    "sim/tb_latency/records/2026-11-05-tb_latency-tt.txt",
    "sim/tb_min_width/records/2026-11-05-tb_min_width-tt.txt",
    "sim/tb_ref_droop/records/2026-10-23-tb_ref_droop-tt.txt",
    "sim/tb_supply_headroom/records/2026-11-05-tb_supply_headroom-tt.txt",
    "sim/tb_threshold_accuracy/records/2026-11-05-tb_threshold_accuracy-tt.txt",
    "sim/tb_threshold_select/records/2026-10-23-tb_threshold_select-tt.txt",
}


def record_problem(path, data, pin, failures):
    record = data.decode().replace("\r\n", "\n")
    failure = failures.get(path)
    expected = "46" if path in HISTORICAL_46 else pin
    if failure is not None:
        expected = failure["ngspice"]
    stamps = re.findall(r"^ngspice:[ \t]*(.*)$", record, re.M)
    stamp = re.fullmatch(VERSION, stamps[0]) if len(stamps) == 1 else None
    if stamp is None or stamp[1] != expected:
        return f"need one ngspice major {expected} stamp, got {stamps!r}"
    if failure is not None or "ngspice_version_banner:" in record:
        banner = re.search(r"^ngspice_version_banner:\n((?:  [^\n]*\n)+)", record, re.M)
        if (
            banner is None
            or len(re.findall(r"^  \S", banner[1], re.M)) < 2
            or not re.search(r"(?<!\S)" + re.escape(stamp[0]) + r"(?=\s|:|$)", banner[1])
        ):
            return f"multiline ngspice banner must agree with {stamp[0]}"
    if failure is not None:
        if not failure["failure"].strip() or failure["failure"] not in record.splitlines():
            return "missing the registered failing result"
        if path.startswith("sim/tb_false_flag/"):
            grades = [line for line in record.splitlines() if line.startswith(FALSE_FLAG_VERDICT)]
            if grades != [FALSE_FLAG_VERDICT + "FLAGS ASSERTED"]:
                return "false-flag bench must report FLAGS ASSERTED in the graded cases"
        if hashlib.sha256(data).hexdigest() != failure["sha256"]:
            return "record differs from the registered off-pin failure"
    return None


def check_dispositions():
    path = "sim/tb_false_flag/records/diagnostic.txt"
    header = b"ngspice: ngspice-42\nngspice_version_banner:\n  ** ngspice-42\n  ** test build\n"
    failing_line = FALSE_FLAG_VERDICT + "FLAGS ASSERTED"
    passing_line = FALSE_FLAG_VERDICT + "zero flags"
    failed = header + failing_line.encode() + b"\n"
    passed = header + passing_line.encode() + b"\n"
    failures = {path: {
        "ngspice": "42",
        "sha256": hashlib.sha256(failed).hexdigest(),
        "failure": failing_line,
    }}
    for name, candidate, data, accepted in (
        ("archived failure", path, failed, True),
        ("modified archive", path, failed + b"another result\n", False),
        ("pass at the archived path", path, passed, False),
        ("unregistered off-pin failure", "new.txt", failed, False),
        ("off-pin pass", "new.txt", passed, False),
        ("on-pin pass", "new.txt", passed.replace(b"ngspice-42", b"ngspice-47"), True),
    ):
        problem = record_problem(candidate, data, "47", failures)
        if (problem is None) != accepted:
            sys.exit(f"{name}: unexpected archive guard result {problem!r}")

    # Even a registered digest cannot stand in for the executing build's banner.
    for data in (failed.replace(header, b"ngspice: ngspice-42\n"),
                 failed.replace(b"** ngspice-42", b"** ngspice-47")):
        failures[path]["sha256"] = hashlib.sha256(data).hexdigest()
        if record_problem(path, data, "47", failures) is None:
            sys.exit("accepted an off-pin failure without a matching version banner")

    failures[path].update(failure=passing_line, sha256=hashlib.sha256(passed).hexdigest())
    if record_problem(path, passed, "47", failures) is None:
        sys.exit("accepted a zero-flags verdict as an archived failure")


def main():
    check_dispositions()
    pin = json.loads((ROOT / "sim/toolchain.json").read_text())["ngspice"]
    if not isinstance(pin, str) or not re.fullmatch(r"[0-9]+", pin):
        sys.exit("sim/toolchain.json must pin an ngspice major as a string of digits")

    failures = json.loads((ROOT / "sim/off-pin-failures.json").read_text())
    historical = HISTORICAL_46 | failures.keys()
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", ":(glob)sim/*/records/**/*.txt"],
        cwd=ROOT, text=True,
    ).rstrip("\0").split("\0")
    problems = []
    checked = set()
    for path in filter(None, paths):
        data = (ROOT / path).read_bytes()
        # The rail-model batch header stamps the submitter, and Monte Carlo
        # collects worker versions. The worker report supplies the version
        # for grading in both cases. A failure before simulation may
        # also have neither an engine stamp nor model provenance.
        if re.search(rb"^(?:backend: klt sim --batch-set\b|batch job ids:)", data, re.M):
            continue
        local_header = re.search(rb"^(?:ngspice:|label: SIMULATED \(not measured\)|model_files_sha256:)", data, re.M)
        if not local_header and path not in historical:
            continue

        checked.add(path)
        problem = record_problem(path, data, pin, failures)
        if problem:
            problems.append(f"{path}: {problem}")

    if not checked - historical:
        problems.append("no current-major local record was checked")
    for path in sorted(historical - checked):
        problems.append(f"{path}: missing historical local record")
    if problems:
        sys.exit("\n".join(problems))
    print(f"ok: checked {len(checked)} local ngspice stamps against the pin and historical majors")


if __name__ == "__main__":
    main()

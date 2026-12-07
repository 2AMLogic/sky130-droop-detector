"""Check tracked local simulation records against the ngspice major in the toolchain pin."""

import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
VERSION = r"ngspice-([0-9]+)(?:\.[0-9]+)*"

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


def main():
    pin = json.loads((ROOT / "sim/toolchain.json").read_text())["ngspice"]
    if not isinstance(pin, str) or not re.fullmatch(r"[0-9]+", pin):
        sys.exit("sim/toolchain.json must pin an ngspice major as a string of digits")

    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", ":(glob)sim/*/records/**/*.txt"],
        cwd=ROOT, text=True,
    ).rstrip("\0").split("\0")
    problems = []
    checked = set()
    for path in filter(None, paths):
        record = (ROOT / path).read_text()
        stamps = re.findall(r"^ngspice:[ \t]*(.*)$", record, re.M)
        # The rail-model batch header stamps the submitter, and Monte Carlo
        # collects worker versions. The worker report supplies the version
        # for grading in both cases. A failure before simulation may
        # also have neither an engine stamp nor model provenance.
        if re.search(r"^(?:backend: klt sim --batch-set\b|batch job ids:)", record, re.M):
            continue
        has_provenance = re.search(r"^(?:label: SIMULATED \(not measured\)|model_files_sha256:)", record, re.M)
        if not stamps and not has_provenance and path not in HISTORICAL_46:
            continue

        checked.add(path)
        expected = "46" if path in HISTORICAL_46 else pin
        stamp = re.fullmatch(VERSION, stamps[0]) if len(stamps) == 1 else None
        if stamp is None or stamp[1] != expected:
            problems.append(f"{path}: need one ngspice major {expected} stamp, got {stamps!r}")
            continue
        banner = re.search(r"^ngspice_version_banner:\n((?:  [^\n]*\n)+)", record, re.M)
        if "ngspice_version_banner:" in record and (
            banner is None
            or len(re.findall(r"^  \S", banner[1], re.M)) < 2
            or not re.search(r"(?<!\S)" + re.escape(stamp[0]) + r"(?=\s|:|$)", banner[1])
        ):
            problems.append(f"{path}: multiline ngspice banner must agree with {stamp[0]}")

    if checked == HISTORICAL_46:
        problems.append("no current-major local record was checked")
    for path in sorted(HISTORICAL_46 - checked):
        problems.append(f"{path}: missing historical local record")
    if problems:
        sys.exit("\n".join(problems))
    print(f"ok: checked {len(checked)} local ngspice stamps against the pin and historical majors")


if __name__ == "__main__":
    main()

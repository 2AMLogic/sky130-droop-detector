"""PDK-free: the newest committed verification/flag_logic record still describes the
committed circuit and checker, and shows that the sequence check can fail.

The newest records/<YYYY-MM-DD>-flag_logic-tt[-rN].txt in the git index (by date, then by
revision N; no suffix is revision 1) must carry the sha256
of the committed design/flag_logic.spice (part A), design/detector_top.spice (part B,
which has its own inline flag_logic) and verification/flag_logic/check.py, and one
"caught" line with a check.py FAIL for each broken sequence on each part. It does not
re-run the simulation; older records are history and are not checked. An optional
argument supplies a scratch root with file contents for the same tracked inputs."""
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

repo = Path(__file__).resolve().parent.parent
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else repo

RECORDS = "verification/flag_logic/records"
INPUTS = (
    ("netlist_sha256", "design/flag_logic.spice"),
    ("netlist_sha256", "design/detector_top.spice"),
    ("checker_sha256", "verification/flag_logic/check.py"),
)
MODES = ("clr-ignored", "sticky-follows-live", "clr-dominant")

index = subprocess.check_output(["git", "ls-files", "-z", "--", RECORDS], cwd=repo)
name = re.compile(re.escape(RECORDS) + r"/(\d{4}-\d{2}-\d{2})-flag_logic-tt(?:-r([1-9]\d*))?\.txt")
records = sorted((m for m in map(name.fullmatch, map(os.fsdecode, index.split(b"\0"))) if m),
                 key=lambda m: (m[1], int(m[2] or 1)))
if not records:
    sys.exit(f"no tracked {RECORDS}/<date>-flag_logic-tt[-rN].txt found")
newest = records[-1][0]
lines = (root / newest).read_text().splitlines()

errors = []
for key, rel in INPUTS:
    current = hashlib.sha256((root / rel).read_bytes()).hexdigest()
    if lines.count(f"{key}: {current}  {rel}") != 1:
        errors.append(f"{key} does not match {rel} (current {current})")
for part in "ab":
    for mode in MODES:
        want = f"negative control part {part}, broken sequence '{mode}': caught: check.py: FAIL ("
        if not any(line.startswith(want) for line in lines):
            errors.append(f"no caught negative control for part {part}, '{mode}'")
if errors:
    sys.exit(f"stale or incomplete flag_logic record {newest}:\n  " + "\n  ".join(errors)
             + f"\nre-run: RECORD={RECORDS}/<date>-flag_logic-tt.txt verification/flag_logic/run.sh"
               " (keep the older records)")
print(f"flag_logic record fresh: {newest}")

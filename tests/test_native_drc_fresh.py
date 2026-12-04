"""PDK-free: every tracked block GDS and the detector_top assembly have a native report
whose recorded input hash (provenance.input.content_hash) is the sha256 of the
committed GDS and whose top cell names the block. Detects a missing report or
a report left behind by a regenerated GDS. It does not re-run the deck."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

repo = Path(__file__).resolve().parent.parent
# An optional scratch root supplies file contents for the same tracked inputs.
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else repo
index = subprocess.check_output(
    ["git", "ls-files", "-z", "--", ":(glob)layout/*/*.gds"], cwd=repo
)
tracked = (Path(os.fsdecode(p)) for p in index.split(b"\0") if p)
gds_files = [root / p for p in tracked if p.stem == p.parent.name]
errors = []
if not gds_files:
    sys.exit("no tracked layout/<block>/<block>.gds found")
gds_files.append(root / "layout/detector_top.gds")
for gds in gds_files:
    block = gds.stem
    rel = gds.relative_to(root)
    report = root / "layout" / block / "drc.native.report.json"
    if not gds.is_file():
        errors.append(f"{rel}: missing GDS")
        continue
    if not report.is_file():
        errors.append(f"{rel}: missing {report.relative_to(root)}")
        continue
    data = json.loads(report.read_text())
    want = "sha256:" + hashlib.sha256(gds.read_bytes()).hexdigest()
    got = data.get("provenance", {}).get("input", {}).get("content_hash")
    if got != want:
        errors.append(f"{rel}: native report input hash {got} != GDS {want}")
    if data.get("top") != block:
        errors.append(f"{rel}: native report top {data.get('top')!r} != {block!r}")
if errors:
    sys.exit("stale or missing native DRC evidence:\n  " + "\n  ".join(errors))
print(f"native DRC reports fresh for {len(gds_files)} GDS file(s)")

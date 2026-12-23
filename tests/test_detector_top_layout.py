"""Check that detector_top's curated DRC and LVS reports pass for the committed GDS."""

import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
gds = root / "layout/detector_top.gds"
try:
    content_hash = "sha256:" + hashlib.sha256(gds.read_bytes()).hexdigest()
except OSError as exc:
    sys.exit(str(exc))

reports = {
    "drc.report.json": {
        "provenance.input.content_hash": content_hash,
        "status": "clean",
        "violation_count": 0,
    },
    "lvs.report.json": {
        "provenance.input.content_hash": content_hash,
        "status": "match",
        "error_count": 0,
        "counts.pins.matched": 8,
    },
}
errors = []
for name, fields in reports.items():
    path = root / "layout/detector_top" / name
    try:
        report = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        errors.append(f"{name}: {exc}")
        continue
    for field, expected in fields.items():
        value = report
        try:
            for key in field.split("."):
                value = value[key]
        except (KeyError, TypeError):
            errors.append(f"{name}: missing {field}")
            continue
        # JSON false compares equal to zero in Python, but is not a count.
        if type(value) is not type(expected) or value != expected:
            errors.append(f"{name}: {field} is {value!r}, expected {expected!r}")

if errors:
    sys.exit("\n".join(errors))
print("detector_top curated reports match the GDS: DRC clean, LVS match with 8 pins")

"""Check that detector_top's curated DRC and LVS reports describe the committed GDS, that
the DRC is clean, and that the LVS verdict is one the repository has on record.

Both reports must name the committed GDS (provenance.input.content_hash). The DRC report
must be `clean` with zero violations. The LVS report must be `match` with zero errors and
eight matched pins, or exactly the mismatch recorded in LVS_EXCEPTION: the layout still
draws the comparator input pair XM3/XM4 at W=4 while design/detector_top.spice says W=16
(#337), and the redraw is not done. The exception is dated and bound to the sha256 of the
committed GDS and of that netlist, so it stops applying as soon as either changes, and it
holds the expected status and error findings, so no other defect can hide behind it: the
two width errors are the pair itself, and the pin-anchoring and net-pairing errors are the
comparer failing around them. It does not re-run the deck. Fails closed: a report that is
neither a clean match nor that exact mismatch, a truncated mismatch list, and an exception
still declared after LVS matches again (set LVS_EXCEPTION to None) are all failures. An
optional argument supplies a scratch root with file contents for the same tracked inputs."""
import hashlib
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
gds = root / "layout/detector_top.gds"
netlist = root / "design/detector_top.spice"
try:
    content_hash = "sha256:" + hashlib.sha256(gds.read_bytes()).hexdigest()
    netlist_sha256 = hashlib.sha256(netlist.read_bytes()).hexdigest()
except OSError as exc:
    sys.exit(str(exc))

LVS_MATCH = {
    "status": "match",
    "error_count": 0,
    "counts.pins.matched": 8,
}

LVS_EXCEPTION = {
    "date": "2026-12-24",
    "gds_sha256": "db4e5437b3cb501a601d64083af23930eadee439f7dc6a31f949e2c519cda900",
    "netlist_sha256": "e033d5e328828c3dd36831f21ddd251ecb49392d649f43e9c887ec1a2d07a3bd",
    "status": "mismatch",
    "error_count": 8,
    "category_error_counts": {
        "device.property": 2,
        "hints.rejected": 2,
        "topology": 4,
    },
    "errors": [
        ("device.property", "nfet__hvi", "CMP_3", "w_um", 4.0, 16.0, None),
        ("device.property", "nfet__hvi", "CMP_4", "w_um", 4.0, 16.0, None),
        ("hints.rejected", None, None, None, None, None, "GND"),
        ("hints.rejected", None, None, None, None, None, "VMON"),
        ("topology", None, None, None, None, None, "CMP_D1"),
        ("topology", None, None, None, None, None, "CMP_O1"),
        ("topology", None, None, None, None, None, "CMP_TL"),
        ("topology", None, None, None, None, None, "VTH"),
    ],
}

reports = {
    "drc.report.json": {
        "provenance.input.content_hash": content_hash,
        "status": "clean",
        "violation_count": 0,
    },
    "lvs.report.json": {
        "provenance.input.content_hash": content_hash,
    },
}


def value(obj, *keys):
    for key in keys:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def differs(report, expected, name):
    """Every field of report that is missing or differs from expected, one line each."""
    lines = []
    for field, want in expected.items():
        got = report
        try:
            for key in field.split("."):
                got = got[key]
        except (KeyError, TypeError):
            lines.append(f"{name}: missing {field}")
            continue
        # JSON false compares equal to zero in Python, but is not a count.
        if type(got) is not type(want) or got != want:
            lines.append(f"{name}: {field} is {got!r}, expected {want!r}")
    return lines


def finding(entry):
    """The parts of a mismatches[] entry that name the finding, in the order
    LVS_EXCEPTION["errors"] lists them: category, device class, reference device,
    parameter, layout value, reference value, reference net. Anonymous layout names and
    net ids are left out because KLayout renumbers them between runs."""
    return (value(entry, "category"), value(entry, "device", "class"),
            value(entry, "device", "reference"), value(entry, "property", "name"),
            value(entry, "property", "layout"), value(entry, "property", "reference"),
            value(entry, "net", "reference"))


errors = []
lvs = None
for name, fields in reports.items():
    path = root / "layout/detector_top" / name
    try:
        report = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        errors.append(f"{name}: {exc}")
        continue
    if name == "lvs.report.json":
        lvs = report
    errors += differs(report, fields, name)

if lvs is not None:
    name = "lvs.report.json"
    match = differs(lvs, LVS_MATCH, name)
    if not match:
        if LVS_EXCEPTION is not None:
            errors.append(f"{name} matches, but LVS_EXCEPTION "
                          f"({LVS_EXCEPTION['date']}) is still declared; remove it")
    elif LVS_EXCEPTION is None:
        errors += match
    else:
        ex = LVS_EXCEPTION
        if content_hash != "sha256:" + ex["gds_sha256"]:
            errors.append(f"LVS_EXCEPTION ({ex['date']}) was granted for another GDS "
                          f"({ex['gds_sha256']}); the committed one is {content_hash}")
        if netlist_sha256 != ex["netlist_sha256"]:
            errors.append(f"LVS_EXCEPTION ({ex['date']}) was granted for another netlist "
                          f"({ex['netlist_sha256']}); the committed one is {netlist_sha256}")
        try:
            dated = len(ex["date"]) == 10 and date.fromisoformat(ex["date"]) is not None
        except (TypeError, ValueError):
            dated = False
        if not dated:
            errors.append(f"LVS_EXCEPTION date {ex['date']!r} is not YYYY-MM-DD")
        errors += differs(lvs, {
            "status": ex["status"],
            "error_count": ex["error_count"],
            "category_error_counts": ex["category_error_counts"],
            "counts.pins.matched": LVS_MATCH["counts.pins.matched"],
            "environment.reference_sha256": ex["netlist_sha256"],
            "mismatches_omitted": False,
        }, name)
        entries = lvs.get("mismatches") if isinstance(lvs, dict) else None
        if not isinstance(entries, list):
            errors.append(f"{name}: mismatches is not a list")
            entries = []
        found = Counter(finding(e) for e in entries if value(e, "severity") == "error")
        expected = Counter(tuple(e) for e in ex["errors"])
        for extra in found - expected:
            errors.append(f"{name}: error finding not covered by LVS_EXCEPTION: {extra}")
        for missing in expected - found:
            errors.append(f"{name}: LVS_EXCEPTION expects an error finding that is "
                          f"absent: {missing}")

if errors:
    sys.exit("\n".join(errors))
if LVS_EXCEPTION is None:
    print("detector_top curated reports match the GDS: DRC clean, LVS match with 8 pins")
else:
    print(f"detector_top curated reports match the GDS: DRC clean, LVS "
          f"{LVS_EXCEPTION['status']} with {LVS_EXCEPTION['error_count']} errors under the "
          f"dated exception ({LVS_EXCEPTION['date']})")

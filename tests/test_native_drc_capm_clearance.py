"""PDK-free: the native sky130A_mr.drc reports of glitch_filter and detector_top
record no capm.2b_a marker (#280). Each report must come from that deck with
feol, beol and offgrid enabled, name its own top, and be bound by input hash to
the committed GDS. It does not re-run the deck."""
import hashlib
import json
import sys
from pathlib import Path

repo = Path(__file__).resolve().parent.parent
# An optional scratch root supplies file contents for the same tracked inputs.
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else repo
errors = []
for block, gds in (
    ("glitch_filter", "layout/glitch_filter/glitch_filter.gds"),
    ("detector_top", "layout/detector_top.gds"),
):
    report_path = root / "layout" / block / "drc.native.report.json"
    try:
        report = json.loads(report_path.read_bytes())
    except (OSError, ValueError) as exc:
        errors.append(f"{block}: {exc}")
        continue
    provenance = report.get("provenance", {})
    want = "sha256:" + hashlib.sha256((root / gds).read_bytes()).hexdigest()
    got = provenance.get("input", {}).get("content_hash")
    if got != want:
        errors.append(f"{block}: native report input hash {got} != GDS {want}")
    deck = provenance.get("deck", {})
    if deck.get("name") != "sky130A_mr.drc":
        errors.append(f"{block}: native deck {deck.get('name')!r} is not sky130A_mr.drc")
    for option in ("feol", "beol", "offgrid"):
        value = deck.get("options", {}).get(option)
        if value != "true":
            errors.append(f"{block}: deck option {option} is {value!r}, expected 'true'")
    if report.get("top") != block:
        errors.append(f"{block}: native report top {report.get('top')!r} != {block!r}")
    markers = [v for v in report.get("violations", []) if v.get("rule") == "capm.2b_a"]
    if markers:
        errors.append(f"{block}: {len(markers)} capm.2b_a marker(s): {markers[0].get('bbox')}")
if errors:
    sys.exit("capm.2b_a evidence stale or failing:\n  " + "\n  ".join(errors))
print("native sky130A_mr.drc reports record no capm.2b_a marker for glitch_filter and detector_top")

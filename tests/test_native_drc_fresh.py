"""PDK-free: every layout/<block>/ GDS has a committed drc.native.report.json
whose recorded input hash (provenance.input.content_hash) is the sha256 of the
committed GDS and whose top cell names the block. Detects a missing report or
a report left behind by a regenerated GDS. It does not re-run the deck."""
import hashlib, json, pathlib, sys

root = pathlib.Path(__file__).resolve().parent.parent
if len(sys.argv) > 1:
    root = pathlib.Path(sys.argv[1]).resolve()
errors = []
gds_files = sorted((root / "layout").glob("*/*.gds"))
if not gds_files:
    sys.exit("no layout/*/*.gds found")
for gds in gds_files:
    block = gds.parent.name
    rel = gds.relative_to(root)
    report = gds.parent / "drc.native.report.json"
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

"""PDK-free: every tracked layout/<block>/lvs.report.json still describes the committed
schematic netlist it was compared against.

The detector_top guard binds its reports to the GDS (provenance.input.content_hash), but
nothing bound the schematic side: a regenerated design/<block>.spice that leaves the GDS
untouched keeps `status: match` in a report whose environment.reference_sha256 now names a
superseded netlist, and CI stays green. This guard requires that hash to be the sha256 of
the committed netlist the sibling lvs.json names (reference.netlist, relative to the block
directory) and that the report's own repo-scoped reference.path names the same file. Both
paths are resolved strictly, as the filesystem would open them, and lvs.json and the
resolved netlist must be in the git index. It does not re-run the deck. Fails closed: zero
discovered reports, a report without reference_sha256 or a repo-scoped reference.path, and
a missing, untracked or unreadable lvs.json or netlist are all failures.

A divergence the project has chosen to carry is recorded in ALLOWANCES, dated and keyed
to the block and both hashes. It applies only while all three still match, so the next
netlist edit fails again, and an allowance that matches no divergence (after LVS is
re-run) fails until it is removed. An optional argument supplies a scratch root with file
contents for the same tracked inputs."""
import hashlib
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

repo = Path(__file__).resolve().parent.parent
root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else repo

# 2026-12-26: #366 replaced the flag logic's level limiter in the schematic (26 devices
# against the 25 the block layout draws) and detector_top inlines that block. Both layouts
# are redrawn under #368; until then each report above still describes the netlist it was
# compared with, which is what these entries bind.
ALLOWANCES = (
    {"block": "flag_logic", "date": "2026-12-26",
     "recorded": "a60ec817721baf6310383ce8991b2ce1641ae8b75f5797b59d5c54fbb7f9cb26",
     "current": "23af072f722a43f573a530c501e814f08e0d4ab50ea18bbc7cf22b321f90e2c7",
     "reason": "independent compensated output dividers (#366); layout/flag_logic redraw is #368"},
    {"block": "threshold_ref", "date": "2026-12-29",
     "recorded": "3bbe5a2a57c66dbb302962cb5b3333e9763e82909de62def545ed515ac6217ab",
     "current": "0fadd650d95f51e0a18f1773582db93b3e3218cce22457148a934d0e2351e0ab",
     "reason": "#90 replaces the resistor-fed core with a cascoded beta multiplier; redraw threshold_ref"},
    {"block": "detector_top", "date": "2026-12-29",
     "recorded": "e033d5e328828c3dd36831f21ddd251ecb49392d649f43e9c887ec1a2d07a3bd",
     "current": "922087270aa04c788084d489d8217e0bae78abf19c75fc06a417282db9b04a57",
     "reason": "rebuild after the #368 flag_logic redraw and the compensated threshold_ref redraw for #90"},
)
FIELDS = ("block", "recorded", "current", "date", "reason")


def field(obj, *keys):
    for key in keys:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def resolve(path):
    """The file that opening path would reach; raises if it cannot be opened."""
    path.stat()  # rejects "file/..", which resolve() alone can accept
    return path.resolve(strict=True)


def shape_error(entry):
    if not isinstance(entry, dict):
        return f"allowance {entry!r} is not an object"
    blank = [k for k in FIELDS if not (isinstance(entry.get(k), str) and entry[k].strip())]
    if blank:
        return f"allowance for {entry.get('block')!r}: missing {', '.join(blank)}"
    if len(entry["date"]) == 10:
        try:
            date.fromisoformat(entry["date"])
            return None
        except ValueError:
            pass
    return f"allowance for {entry['block']}: date {entry['date']!r} is not YYYY-MM-DD"


index = subprocess.check_output(["git", "ls-files", "-z"], cwd=repo)
tracked = {os.fsdecode(p) for p in index.split(b"\0") if p}
reports = sorted(p for p in tracked
                 if len(Path(p).parts) == 3 and Path(p).match("layout/*/lvs.report.json"))
if not reports:
    sys.exit("no tracked layout/<block>/lvs.report.json found")

errors = []
divergences = []
for rel in reports:
    block = Path(rel).parent.name
    try:
        report = json.loads((root / rel).read_bytes())
    except (OSError, ValueError) as exc:
        errors.append(f"{rel}: {exc}")
        continue
    recorded = field(report, "environment", "reference_sha256")
    if not (isinstance(recorded, str) and recorded):
        errors.append(f"{rel}: missing environment.reference_sha256")
        continue
    request_rel = f"layout/{block}/lvs.json"
    if request_rel not in tracked:
        errors.append(f"{rel}: {request_rel} is not tracked by git")
        continue
    try:
        request = json.loads((root / request_rel).read_bytes())
        netlist_rel = request["reference"]["netlist"]
        if not (isinstance(netlist_rel, str) and netlist_rel):
            raise KeyError("reference.netlist")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append(f"{rel}: lvs.json does not name a reference netlist ({exc})")
        continue
    try:
        netlist = resolve(root / "layout" / block / netlist_rel)
    except (OSError, ValueError) as exc:
        errors.append(f"{rel}: {block}: cannot resolve reference.netlist {netlist_rel!r}: {exc}")
        continue
    if not netlist.is_relative_to(root):
        errors.append(f"{rel}: reference.netlist {netlist_rel!r} leaves the repository")
        continue
    netlist_name = netlist.relative_to(root).as_posix()
    if netlist_name not in tracked:
        errors.append(f"{rel}: {block}: netlist {netlist_name} is not tracked by git")
        continue
    try:
        current = hashlib.sha256(netlist.read_bytes()).hexdigest()
    except OSError as exc:
        errors.append(f"{rel}: cannot read netlist {netlist_name}: {exc.strerror}")
        continue
    scope = field(report, "reference", "scope")
    named = field(report, "reference", "path")
    if not (scope == "repo" and isinstance(named, str) and named):
        errors.append(f"{rel}: {block}: reference must be a repo-scoped, nonempty path, "
                      f"got scope {scope!r} and path {named!r}")
        continue
    try:
        same = resolve(root / named) == netlist
    except (OSError, ValueError) as exc:
        errors.append(f"{rel}: {block}: cannot resolve reference.path {named!r}: {exc}")
        continue
    if not same:
        errors.append(f"{rel}: {block}: reference.path names {named}, not the netlist "
                      f"lvs.json names ({netlist_name})")
        continue
    if recorded != current:
        divergences.append((rel, block, recorded, current, netlist_name))

used = set()
for rel, block, recorded, current, netlist in divergences:
    key = (block, recorded, current)
    hits = [i for i, a in enumerate(ALLOWANCES)
            if isinstance(a, dict) and (a.get("block"), a.get("recorded"), a.get("current")) == key]
    if len(hits) == 1:
        used.update(hits)
        continue
    if hits:
        errors.append(f"{rel}: {len(hits)} allowances match one divergence; keep one")
        continue
    errors.append(
        f"{rel}: {block} layout is stale with respect to the schematic\n"
        f"    block: {block}\n"
        f"    recorded reference_sha256: {recorded}\n"
        f"    current netlist sha256:     {current}  ({netlist})\n"
        f"    re-run LVS for {block}, or record the divergence in ALLOWANCES in "
        f"tests/test_lvs_reference_fresh.py"
    )
for i, entry in enumerate(ALLOWANCES):
    problem = shape_error(entry)
    if problem:
        errors.append(problem)
    elif i not in used:
        errors.append(f"allowance for {entry['block']} ({entry['date']}) matches no "
                      f"divergence; remove it")

if errors:
    sys.exit("stale or unbound LVS evidence:\n  " + "\n  ".join(errors))
print(f"LVS reference fresh for {len(reports)} report(s): "
      f"{len(reports) - len(divergences)} match the committed netlist, "
      f"{len(used)} under a dated allowance")

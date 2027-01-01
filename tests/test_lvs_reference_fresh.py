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

# 2027-01-01: #90 replaces the threshold reference's resistor-fed bias core with a
# cascoded beta multiplier (DR-007, DR-008) and lengthens XM8 of the comparator; detector_top
# inlines both blocks. All three layouts are redrawn under #399; until then each report above still describes the netlist it was compared with
# (the #368 redraw re-ran detector_top on b3d8fd32...), which is what these entries bind.
ALLOWANCES = (
    {"block": "threshold_ref", "date": "2027-01-01",
     "recorded": "3bbe5a2a57c66dbb302962cb5b3333e9763e82909de62def545ed515ac6217ab",
     "current": "4d47a03066db45a95309f72ae0453817c93b4bf40cfe80b73a929cbf283fbd0e",
     "reason": "#90 replaces the resistor-fed core with a cascoded beta multiplier; the redraw is #399"},
    {"block": "detector_top", "date": "2027-01-01",
     "recorded": "b3d8fd32ac82057fb3ba2b307d1f9461a1604fa72862c2c8191f04cc2fe0b61e",
     "current": "5a7ecc64d928c30a9474eca5061f529d9145e931f1d6b0027be54bdd08d25734",
     "reason": "inlines the #90 threshold_ref and comparator; rebuilt after both redraws (#399)"},
    {"block": "comparator", "date": "2027-01-01",
     "recorded": "50c84800b32948af7b5cee0f0fd3c4b693478053a4d0b92063d437bdbd5a1bfd",
     "current": "29bb92aa487bc479e7ae7fd67a851e7f8961a1980282bf7c996539d803550ebe",
     "reason": "#90 lengthens XM8 from 0.5 to 0.8 um to cut idle current (DR-008); the redraw is #399"},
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

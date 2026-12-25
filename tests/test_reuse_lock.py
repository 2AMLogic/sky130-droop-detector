"""PDK-free: every reuse.lock.json in_tree entry cites a `decision` file that exists in this
repository. A missing, empty, absolute or out-of-tree path is refused, so is a ledger with
no in_tree list. The negative controls run first, on throwaway ledgers, then the committed
one. It checks the path only, not what the record says."""
import json
import pathlib
import sys
import tempfile

root = pathlib.Path(__file__).resolve().parent.parent


def errors(lock, base):
    entries = lock.get("in_tree")
    if not isinstance(entries, list):
        return ["no in_tree list"]
    out = []
    for i, entry in enumerate(entries):
        name = entry.get("block", f"in_tree[{i}]")
        decision = entry.get("decision")
        if not isinstance(decision, str) or not decision:
            out.append(f"{name}: no decision path")
            continue
        path = (base / decision).resolve()
        if not path.is_relative_to(base.resolve()) or pathlib.Path(decision).is_absolute():
            out.append(f"{name}: decision path leaves the repository: {decision}")
        elif not path.is_file():
            out.append(f"{name}: decision path does not exist: {decision}")
    return out


with tempfile.TemporaryDirectory() as tmp:
    base = pathlib.Path(tmp, "repo")
    base.mkdir()
    (base / "record.md").write_text("x\n")
    pathlib.Path(tmp, "outside.md").write_text("x\n")
    if errors({"in_tree": [{"block": "b", "decision": "record.md"}]}, base):
        sys.exit("control failed: an existing decision path was refused")
    for bad in ("missing.md", "", None, ".", "../outside.md", str(base / "record.md")):
        if not errors({"in_tree": [{"block": "b", "decision": bad}]}, base):
            sys.exit(f"negative control failed: decision {bad!r} was accepted")
    if not errors({}, base):
        sys.exit("negative control failed: a ledger with no in_tree list was accepted")

found = errors(json.loads((root / "reuse.lock.json").read_text()), root)
if found:
    sys.exit("reuse.lock.json check failed:\n  " + "\n  ".join(found))
print("reuse.lock.json: every in_tree decision path exists")

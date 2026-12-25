"""PDK-free: every tracked .sh under sim/ and verification/ passes `bash -n`, every tracked
.py there compiles, and every tracked .sh / .py under tests/ is declared in attest/item10.json.

The sim/ and verification/ scripts are discovered from the git index and parsed here, not
listed one per file in attest/item10.json (#307): a script added there is syntax-checked by
construction, with no inventory entry and no evidence regeneration. A guard under tests/ is
still refused until it has a checks[] row, which is what makes it part of the attestation.
layout/ is outside these pathspecs on purpose (layout/README.md)."""
import json
import os
import pathlib
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parent.parent
out = subprocess.check_output(
    ["git", "ls-files", "-z", "--", "sim", "verification", "tests"], cwd=root)
tracked = [p for p in map(os.fsdecode, out.split(b"\0")) if p.endswith((".sh", ".py"))]
scripts = [p for p in tracked if not p.startswith("tests/")]
guards = [p for p in tracked if p.startswith("tests/")]
if not scripts:
    sys.exit("no tracked .sh / .py under sim/ or verification/")
if not guards:
    sys.exit("no tracked .sh / .py under tests/")

errors = []
for rel in scripts:
    if rel.endswith(".sh"):
        proc = subprocess.run(["bash", "-n", rel], check=False, cwd=root, capture_output=True,
                              text=True, errors="replace")
        if proc.returncode != 0:
            errors.append(f"{rel}: bash -n exited {proc.returncode}\n{proc.stderr.strip()}")
    else:
        try:
            compile((root / rel).read_bytes(), rel, "exec", dont_inherit=True)
        except SyntaxError as e:
            errors.append(f"{rel}:{e.lineno}: does not compile: {e.msg}" if e.lineno
                          else f"{rel}: does not compile: {e.msg}")
        except (OSError, ValueError) as e:
            errors.append(f"{rel}: does not compile: {e}")

covered = {a for c in json.loads((root / "attest/item10.json").read_text())["checks"] for a in c["argv"]}
errors += [f"{rel}: not covered by attest/item10.json" for rel in guards if rel not in covered]
if errors:
    sys.exit("item-10 coverage failed:\n  " + "\n  ".join(errors))
n_sh = sum(rel.endswith(".sh") for rel in scripts)
print(f"item-10 coverage: {len(scripts)} tracked scripts under sim/ and verification/ parse "
      f"({n_sh} with bash -n, {len(scripts) - n_sh} compiled); "
      f"{len(guards)} guards under tests/ declared in attest/item10.json")

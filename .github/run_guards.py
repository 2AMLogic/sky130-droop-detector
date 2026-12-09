"""Run every tracked PDK-free guard under tests/ -- the one execution path shared by
.github/workflows/signoff.yml and package.json's check:ci.

The guards are discovered from the git index, never listed by hand, so a guard added
under tests/ runs in CI and locally with no per-file edit to either (it still needs a
checks[] entry in attest/item10.json; the inventory-coverage guard among them fails
until it has one). Each path is passed literally to `python -I`. Fail-closed: an empty
guard list is an error, and every guard runs before a non-zero status is returned if
any failed. On GitHub Actions each guard's output is folded into a log group and a
failure is raised as an ::error:: annotation; elsewhere the failures are plain lines on
stderr. Needs only git and the stdlib."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUARDS = ":(glob)tests/**/*.py"
ON_GITHUB = os.environ.get("GITHUB_ACTIONS") == "true"


def emit(line: str) -> None:
    print(line, flush=True)


def report(message: str) -> None:
    if ON_GITHUB:
        emit(f"::error::{message}")
    else:
        print(message, file=sys.stderr, flush=True)


def discover() -> list[str]:
    proc = subprocess.run(
        ["git", "ls-files", "-z", "--", GUARDS],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        report("git ls-files failed")
        raise SystemExit(1)
    return [os.fsdecode(p) for p in proc.stdout.split(b"\0") if p]


def main() -> int:
    guards = discover()
    if not guards:
        report("no tracked tests/**/*.py guards found")
        return 1
    failed = 0
    for guard in guards:
        if ON_GITHUB:
            emit(f"::group::{guard}")
        run = subprocess.run([sys.executable, "-I", guard], cwd=ROOT, check=False)
        if run.returncode != 0:
            failed += 1
            report(f"{guard} failed")
        if ON_GITHUB:
            emit("::endgroup::")
    if failed and not ON_GITHUB:
        report("a tests/ guard failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

"""Compare the pins exposed by standalone block GDS files with their schematics."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def subckt_pins(netlist: Path, block: str) -> list[str]:
    text = re.sub(r"\r?\n[ \t]*\+", " ", netlist.read_text().lower())
    headers = [
        tokens[2:]
        for line in text.splitlines()
        if (tokens := line.split())[:2] == [".subckt", block.lower()]
    ]
    if len(headers) != 1 or not headers[0]:
        raise ValueError(f"expected one .subckt {block} with pins in {netlist}")
    return sorted(headers[0])


def discover_blocks() -> list[tuple[str, Path]]:
    proc = subprocess.run(
        ["git", "ls-files", "-z", "--", ":(glob)layout/*/*.gds"],
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode(errors="replace").strip()
        raise SystemExit(f"git ls-files failed (rc={proc.returncode}): {err}")
    paths = [Path(os.fsdecode(p)) for p in proc.stdout.split(b"\0") if p]
    if not paths:
        raise SystemExit("No tracked layout/*/*.gds files found")
    return [(p.stem, ROOT / p) for p in paths]


def check_block(block: str, gds: Path) -> str | None:
    if not gds.is_file():
        return f"{block}: missing GDS {os.path.relpath(gds, ROOT)}"
    schematic = ROOT / "design" / f"{block}.spice"
    if not schematic.is_file():
        return f"{block}: missing schematic {os.path.relpath(schematic, ROOT)}"
    try:
        expected = subckt_pins(schematic, block)
        with tempfile.TemporaryDirectory() as tmp:
            extracted = Path(tmp) / f"{block}.spice"
            subprocess.run(
                [
                    "klt",
                    "extract",
                    str(gds),
                    "--deck",
                    "sky130",
                    "--top",
                    block,
                    "--top-cell-pins",
                    "-o",
                    str(extracted),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            actual = subckt_pins(extracted, block)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        return f"{block}: {exc}"
    if actual != expected:
        return f"{block}: pin mismatch: schematic {expected}, GDS {actual}"
    print(f"{block}: pins match schematic ({' '.join(actual)})")
    return None


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "blocks",
        nargs="*",
        help="Block names to check (default: all tracked layout/*/*.gds)",
    )
    args = parser.parse_args(argv)
    targets = (
        [(b, ROOT / "layout" / b / f"{b}.gds") for b in args.blocks]
        if args.blocks
        else discover_blocks()
    )
    failures = [err for block, gds in targets if (err := check_block(block, gds))]
    if failures:
        print("FAIL:\n  " + "\n  ".join(failures), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

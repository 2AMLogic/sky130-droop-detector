"""Compare the pins exposed by the standalone comparator GDS with its schematic."""

import re
import subprocess
import tempfile
from pathlib import Path


def comparator_pins(netlist: Path) -> list[str]:
    text = re.sub(r"\n[ \t]*\+", " ", netlist.read_text().lower())
    headers = [
        tokens[2:]
        for line in text.splitlines()
        if (tokens := line.split())[:2] == [".subckt", "comparator"]
    ]
    if len(headers) != 1 or not headers[0]:
        raise SystemExit(f"Expected one .subckt comparator with pins in {netlist}")
    return sorted(headers[0])


def main() -> None:
    block = Path(__file__).resolve().parent
    expected = comparator_pins(block.parents[1] / "design" / "comparator.spice")
    with tempfile.TemporaryDirectory() as tmp:
        extracted = Path(tmp) / "comparator.spice"
        subprocess.run(
            [
                "klt",
                "extract",
                block / "comparator.gds",
                "--deck",
                "sky130",
                "--top",
                "comparator",
                "--top-cell-pins",
                "-o",
                extracted,
            ],
            check=True,
        )
        actual = comparator_pins(extracted)
    if actual != expected:
        raise SystemExit(f"Comparator pin mismatch: schematic {expected}, GDS {actual}")
    print(f"Comparator pins match the schematic: {' '.join(actual)}")


if __name__ == "__main__":
    main()

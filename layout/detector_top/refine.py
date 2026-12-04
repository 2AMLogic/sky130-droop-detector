#!/usr/bin/env python3
"""Reduce the composed top cell's label set to the eight schematic ports.

``klt gen-compose`` labels every routed ``connectivity[]`` net after its
``net`` field so a parent composition can address the net by name.  At the
top of the hierarchy those three inter-block labels (``vth``, ``flag``,
``flag_f``) would be promoted to ``detector_top`` ports by ``klt extract
--top-cell-pins``, which only looks at labels drawn in the top cell.  This
script rewrites the top cell's label set so it is exactly the ``.subckt
detector_top`` port list of ``design/detector_top.spice``:

* a top-level label whose text is one of the eight ports is kept, on the
  layer and at the position ``klt gen-compose`` chose (``vdd33`` and ``gnd``
  are the router's own labels on the supply trunks; the six signal ports
  come from ``pins[]`` and sit on the block pin they name);
* every other top-level label (the router's inter-block net names) is
  dropped, so the block's visible interface is its port list and nothing
  else.  Labels inside the instanced blocks are untouched.

Run with klt's own Python (the interpreter named on the ``#!`` line of the
``klt`` launcher) so the same ``klayout.db`` build that wrote the GDS
rewrites it:

    KLT_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
    "$KLT_PY" refine.py composed.generated.gds ../detector_top.gds

Exit status is 0 on success, 1 on any precondition failure.
"""

from __future__ import annotations

import sys

import klayout.db as db

CELL = "detector_top"
#: the ``.subckt detector_top`` port list of ``design/detector_top.spice``
PORTS = {
    "vmon": "vmon",
    "s0": "s0",
    "s1": "s1",
    "clr": "clr",
    "vdd33": "vdd33",
    "gnd": "gnd",
    "live": "live",
    "sticky": "sticky",
}


def refine(src: str, dst: str) -> dict[str, int]:
    layout = db.Layout()
    layout.read(src)
    tops = list(layout.top_cells())
    if len(tops) != 1 or tops[0].name != CELL:
        names = sorted(cell.name for cell in tops)
        raise SystemExit(f"expected one top cell named {CELL!r}, found {names}")
    top = tops[0]

    kept: dict[str, int] = {}
    dropped: list[str] = []
    for layer_index in layout.layer_indexes():
        shapes = top.shapes(layer_index)
        labels = []
        for shape in shapes.each():
            if shape.is_text():
                text = shape.text
                labels.append((text.dup(), text.string))
        if not labels:
            continue
        # Erasing shifts the container, so re-find the first remaining text
        # shape on every pass instead of trusting a stale iterator.
        for _ in labels:
            for shape in shapes.each():
                if shape.is_text():
                    shapes.erase(shape)
                    break
        for text, name in labels:
            port = PORTS.get(name)
            if port is None:
                dropped.append(name)
                continue
            if port in kept:
                raise SystemExit(f"top cell carries more than one '{port}' label")
            kept[port] = kept.get(port, 0) + 1
            text.string = port
            shapes.insert(text)

    missing = sorted(set(PORTS) - set(kept))
    if missing:
        raise SystemExit(f"no top-level label found for port(s) {missing}")
    # Same write options klt's own generators use (klayout_tools._layout
    # .write_layout): no wall-clock timestamps, no PCell context records, so
    # the refined stream is byte-reproducible like the generated one.
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    options.write_context_info = False
    layout.write(dst, options)
    return {"kept": kept, "dropped": dropped}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip().split("\n\n")[0], file=sys.stderr)
        print(f"usage: {argv[0]} <composed.generated.gds> <detector_top.gds>", file=sys.stderr)
        return 1
    summary = refine(argv[1], argv[2])
    print(
        "refine: kept port labels "
        + ", ".join(sorted(summary["kept"]))
        + f"; dropped {len(summary['dropped'])} router net label(s)"
        + f" ({', '.join(summary['dropped'])}) -> {argv[2]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

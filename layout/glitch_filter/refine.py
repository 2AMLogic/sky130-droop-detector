#!/usr/bin/env python3
"""Refine the capacitor landing and port labels of the generated block.

``klt layout-plan execute`` writes one top-level label per net using the
netlist digest's upper-cased net spelling (``FLAG_IN``), and also labels the
router's internal nodes (``RC``, ``RCB``).  This script rewrites the top cell's
label set so it is exactly the ``.subckt glitch_filter`` port list of
``design/glitch_filter.spice``:

* the four port labels are renamed to the subckt's own spelling
  (``flag_in``, ``vdd33``, ``gnd``, ``flag_f``) on the layer/position the
  router already chose;
* every other top-level label (the router's internal-node names) is dropped,
  so the block's visible interface is its port list and nothing else.

The C0_BOT via pad extends 0.245 um past the left edge of the generated
met3 bottom plate. Extend that edge to enclose the pad (sky130 m3.3ab).
The 9 x 9 um capacitor marker on 89/44 sets the extracted area and perimeter.
Run with klt's own Python (the interpreter named on the ``#!`` line of the
``klt`` launcher) so
the same ``klayout.db`` build that wrote the GDS rewrites it:

    KLT_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
    "$KLT_PY" refine.py glitch_filter.generated.gds glitch_filter.gds

Exit status is 0 on success, 1 on any precondition failure.
"""

from __future__ import annotations

import sys

import klayout.db as db

CELL = "glitch_filter"
#: digest spelling (upper-cased net name) -> subckt port spelling
PORTS = {
    "FLAG_IN": "flag_in",
    "VDD33": "vdd33",
    "GND": "gnd",
    "FLAG_F": "flag_f",
}


def extend_bottom_plate(layout: db.Layout) -> None:
    core = layout.cell("c1_0__core")
    if core is None:
        raise SystemExit("missing capacitor core c1_0__core")
    plates = list(core.shapes(layout.layer(70, 20)).each())
    expected = db.DBox(0, 0, 10, 10)
    if len(plates) != 1 or not plates[0].is_box() or plates[0].dbox != expected:
        raise SystemExit("expected a single 10 x 10 um met3 bottom plate at the core origin")
    plate = plates[0].dbox
    plate.left = -0.245  # outer edge of the router's 0.49 um C0_BOT pad
    plates[0].dbox = plate


def refine(src: str, dst: str) -> dict[str, int]:
    layout = db.Layout()
    layout.read(src)
    tops = list(layout.top_cells())
    if len(tops) != 1 or tops[0].name != CELL:
        names = sorted(cell.name for cell in tops)
        raise SystemExit(f"expected one top cell named {CELL!r}, found {names}")
    top = tops[0]
    extend_bottom_plate(layout)

    renamed: dict[str, int] = {}
    dropped = 0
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
                dropped += 1
                continue
            renamed[name] = renamed.get(name, 0) + 1
            text.string = port
            shapes.insert(text)

    missing = sorted(set(PORTS) - set(renamed))
    if missing:
        raise SystemExit(f"no top-level label found for port(s) {missing}")
    # Same write options klt's own generators use (klayout_tools._layout
    # .write_layout): no wall-clock timestamps, no PCell context records, so
    # the refined stream is byte-reproducible like the generated one.
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    options.write_context_info = False
    layout.write(dst, options)
    return {"renamed": renamed, "dropped": dropped}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip().split("\n\n")[0], file=sys.stderr)
        print(f"usage: {argv[0]} <generated.gds> <refined.gds>", file=sys.stderr)
        return 1
    summary = refine(argv[1], argv[2])
    print(
        "refine: extended met3 bottom plate by 0.245 um; renamed "
        + ", ".join(f"{k}->{PORTS[k]}" for k in sorted(summary["renamed"]))
        + f"; dropped {summary['dropped']} internal-node label(s) -> {argv[2]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

#!/usr/bin/env python3
"""Refine the capacitor landings and port labels of the generated block.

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

It also fits the two capacitor landings the generator cannot express:

* The C0_BOT via pad extends 0.245 um past the left edge of the generated
  met3 bottom plate.  Extend that edge to enclose the pad (sky130 m3.3ab).
* The router drops its C0_TOP via ladder on the generator's top-plate escape
  pad.  The ladder's met3 pad sits 0.825 um from the plate the foundry deck
  derives ((capm and met3) sized by 0.14 um), inside the 1.2 um keep-out that
  deck keeps around it (sky130A_mr.drc capm.2b_a).  Lift the ladder, the
  escape stub it lands on and the route ends meeting it by
  ``TOP_ESCAPE_LIFT_UM``, then check the deck's rule on the result.

The 9 x 9 um capacitor marker on 89/44 still sets the extracted area and
perimeter.
Run with klt's own Python (the interpreter named on the ``#!`` line of the
``klt`` launcher) so the same ``klayout.db`` build that wrote the GDS rewrites
it:

    KLT_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
    "$KLT_PY" refine.py glitch_filter.generated.gds glitch_filter.gds

Exit status is 0 on success, 1 on any precondition failure.
"""

from __future__ import annotations

import sys

import klayout.db as db

CELL = "glitch_filter"
CAPACITOR_CORE = "c1_0__core"
#: digest spelling (upper-cased net name) -> subckt port spelling
PORTS = {
    "FLAG_IN": "flag_in",
    "VDD33": "vdd33",
    "GND": "gnd",
    "FLAG_F": "flag_f",
}

MET3 = (70, 20)
CAPM = (89, 44)
MET4 = (71, 20)
#: sky130A_mr.drc capm.2b_a: the plate is (capm and met3) sized by this
#: margin, and met3 outside it keeps this distance (both um).
PLATE_MARGIN_UM = 0.14
PLATE_CLEARANCE_UM = 1.2
#: How far the C0_TOP via ladder is lifted; its met3 pad then sits 1.325 um
#: from the plate.
TOP_ESCAPE_LIFT_UM = 0.5


def extend_bottom_plate(layout: db.Layout) -> None:
    core = layout.cell(CAPACITOR_CORE)
    if core is None:
        raise SystemExit(f"missing capacitor core {CAPACITOR_CORE}")
    plates = list(core.shapes(layout.layer(*MET3)).each())
    expected = db.DBox(0, 0, 10, 10)
    if len(plates) != 1 or not plates[0].is_box() or plates[0].dbox != expected:
        raise SystemExit("expected a single 10 x 10 um met3 bottom plate at the core origin")
    plate = plates[0].dbox
    plate.left = -0.245  # outer edge of the router's 0.49 um C0_BOT pad
    plates[0].dbox = plate


def plate_spacing_violations(layout: db.Layout, top: db.Cell) -> db.EdgePairs:
    """The sky130A_mr.drc capm.2b_a check, transcribed: edge pairs closer than
    PLATE_CLEARANCE_UM (Euclidian) between met3 outside the capacitor plate
    and the plate itself."""
    met3 = db.Region(top.begin_shapes_rec(layout.layer(*MET3)))
    capm = db.Region(top.begin_shapes_rec(layout.layer(*CAPM)))
    plate = (capm & met3).sized(round(PLATE_MARGIN_UM / layout.dbu))
    outside = met3.not_interacting(plate)
    return outside.separation_check(
        plate, round(PLATE_CLEARANCE_UM / layout.dbu), False, db.Region.Euclidian
    )


def lift_top_escape(layout: db.Layout, top: db.Cell) -> None:
    """Lift the router's C0_TOP via ladder off the bottom plate's keep-out.

    In the capacitor core, the topmost met4 box is the generator's top-plate
    escape pad and the box ending at its lower edge is the escape stub.  In the
    top cell, every shape centred on the escape pad belongs to the via ladder
    the router dropped there; it moves with the pad.  A route that ends on the
    ladder ends at the old pad position, so its end follows the pad too.
    """
    core = layout.cell(CAPACITOR_CORE)
    if core is None:
        raise SystemExit(f"missing capacitor core {CAPACITOR_CORE}")
    lift = round(TOP_ESCAPE_LIFT_UM / layout.dbu)
    escape = core.shapes(layout.layer(*MET4))
    boxes = [shape.bbox() for shape in escape.each()]
    pad = max(boxes, key=lambda box: box.top)
    stubs = [
        box
        for box in boxes
        if box.bottom < pad.bottom <= box.top and box.left <= pad.center().x <= box.right
    ]
    if boxes.count(pad) != 1 or len(stubs) != 1:
        raise SystemExit(f"expected one met4 escape pad and one stub in {CAPACITOR_CORE}")
    for shape in escape.each():
        box = shape.bbox()
        if box == pad:
            shape.transform(db.Trans(0, False, 0, lift))
        elif box == stubs[0]:
            shape.box = db.Box(box.left, box.bottom, box.right, box.top + lift)

    port = pad.center()
    column = (port.x - pad.width() // 2, port.x + pad.width() // 2)

    def lifted(points):
        return [
            db.Point(p.x, p.y + lift) if column[0] <= p.x <= column[1] and p.y == port.y else p
            for p in points
        ]

    lifted_layers = set()
    for layer_index in layout.layer_indexes():
        for shape in top.shapes(layer_index).each():
            if shape.is_text():
                continue
            if shape.bbox().center() == port:
                shape.transform(db.Trans(0, False, 0, lift))
                lifted_layers.add(layer_index)
            elif shape.is_polygon():
                polygon = shape.polygon
                hull = lifted(polygon.each_point_hull())
                if hull != list(polygon.each_point_hull()):
                    moved = db.Polygon(hull)
                    for i in range(polygon.holes()):
                        moved.insert_hole(lifted(polygon.each_point_hole(i)))
                    shape.polygon = moved
            elif shape.is_path():
                path = shape.path
                points = lifted(path.each_point())
                if points != list(path.each_point()):
                    shape.path = db.Path(points, path.width)
    ladder = {layout.layer(*MET3), layout.layer(*MET4), layout.layer(67, 20)}
    if not ladder <= lifted_layers:
        raise SystemExit("no via ladder found on the C0_TOP escape pad")


def refine(src: str, dst: str) -> dict[str, int]:
    layout = db.Layout()
    layout.read(src)
    tops = list(layout.top_cells())
    if len(tops) != 1 or tops[0].name != CELL:
        names = sorted(cell.name for cell in tops)
        raise SystemExit(f"expected one top cell named {CELL!r}, found {names}")
    top = tops[0]
    extend_bottom_plate(layout)
    lift_top_escape(layout, top)
    spacing = plate_spacing_violations(layout, top)
    if not spacing.is_empty():
        raise SystemExit(
            f"met3 still inside the {PLATE_CLEARANCE_UM} um capacitor-plate keep-out: "
            + "; ".join(str(pair) for pair in spacing.each())
        )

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
        "refine: extended met3 bottom plate by 0.245 um; lifted C0_TOP via ladder by "
        f"{TOP_ESCAPE_LIFT_UM} um; renamed "
        + ", ".join(f"{k}->{PORTS[k]}" for k in sorted(summary["renamed"]))
        + f"; dropped {summary['dropped']} internal-node label(s) -> {argv[2]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

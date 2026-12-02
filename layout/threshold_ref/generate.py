"""Generate the SKY130 threshold_ref block from design/threshold_ref.spice.

All drawing coordinates are integer nanometres. Run with klt on PATH and
its Python interpreter (or another Python with klayout.db installed).
"""

import argparse
import json
import re
import subprocess
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path

from klayout import db

HERE = Path(__file__).resolve().parent
SCHEMATIC = HERE.parents[1] / "design/threshold_ref.spice"
RES = "sky130_fd_pr__res_xhigh_po_1p41"
FETS = {f"sky130_fd_pr__{kind}_g5v0d10v5": kind for kind in ("nfet", "pfet")}
LAYERS = {
    "poly": (66, 20),
    "res": (66, 13),
    "psdm": (94, 20),
    "urpm": (79, 20),
    "npc": (95, 20),
    "dummy": (83, 20),
    "licon": (66, 44),
    "li1": (67, 20),
    "mcon": (67, 44),
    "m1": (68, 20),
    "pin": (68, 5),
    "via": (68, 44),
    "m2": (69, 20),
}


@dataclass(frozen=True)
class Device:
    name: str
    nets: tuple[str, ...]
    model: str
    length: float  # micrometres, as in xschem's primitive subcircuit calls
    width: float
    copies: int


def schematic(path):
    """Read the flat xschem subcircuit, including continuation-line parameters."""
    source = re.sub(r"\n\s*\+\s*", " ", path.read_text())
    body = re.search(
        r"^\.subckt threshold_ref ([^\n]+)\n(.*?)^\.ends\b",
        source,
        re.MULTILINE | re.DOTALL,
    )
    if not body:
        raise ValueError(f"missing threshold_ref in {path}")
    devices = []
    for line in body[2].splitlines():
        fields = line.split()
        if not fields or fields[0].startswith("*"):
            continue
        i = next(i for i, token in enumerate(fields) if "=" in token)
        name, model = fields[0], fields[i - 1]
        nets = tuple(fields[1 : i - 1])
        params = dict(token.lower().split("=", 1) for token in fields[i:])
        if model not in {RES, *FETS} or len(nets) != (3 if model == RES else 4):
            raise ValueError(
                f"{name}: unsupported primitive or terminals: {fields[:i]}"
            )
        # xschem emits both m and mult for the same multiplicity.
        copies = int(params["m"])
        if int(params["mult"]) != copies or copies < 1 or int(params.get("nf", 1)) != 1:
            raise ValueError(f"{name}: unsupported multiplicity or finger count")
        length = float(params["l"])
        width = float(params.get("w", 1.41) if model == RES else params["w"])
        if model == RES and (width != 1.41 or copies != 1 or nets[-1] != "gnd"):
            raise ValueError(f"{name}: expected a single 1.41 µm p-substrate resistor")
        devices.append(Device(name, nets, model, length, width, copies))
    return body[1].split(), devices


def on_grid(um):
    return 5 * round(um * 1000 / 5)


def resistor_edges(length):
    bottom = -5 * (length // 10)
    return bottom, bottom + length


def ladder_plan(legs):
    """Interleave equal-pitch columns, then reflect every assignment about x=0."""
    # Use a quarter of XR2 as the full unit. Split the nearest drawable total
    # between opposite columns. Only one tip per leg can differ by one grid.
    unit = on_grid(legs["XR2"].length / 4)
    if unit < 500:
        raise ValueError("ladder unit is smaller than 0.5 µm")
    pairs = []
    for leg in legs.values():
        length = on_grid(leg.length)
        half, extra = divmod(length // 5, 2)
        count, trim = divmod(half * 5, unit)
        fingers = [unit] * count
        if trim and trim < 500 and fingers:
            fingers[-1] += trim
        elif trim:
            fingers.append(trim)
        if not fingers or min(fingers) < 500:
            raise ValueError(f"{leg.name}: trim finger below 0.5 µm")
        for i, size in enumerate(fingers):
            other = size + (5 * extra if i == len(fingers) - 1 else 0)
            pairs.append(((i + 0.5) / len(fingers), leg.name, size, other))
    pairs.sort()
    left = [(name, size) for _, name, size, _ in pairs]
    right = [(name, size) for _, name, _, size in reversed(pairs)]
    return [(None, unit), *left, *right, (None, unit)]


class Layout:
    def __init__(self, tmp):
        self.tmp = tmp
        self.ly = db.Layout()
        self.ly.dbu = 0.001
        self.top = self.ly.create_cell("threshold_ref")
        self.layers = {key: self.ly.layer(*pair) for key, pair in LAYERS.items()}
        self.connections = defaultdict(list)

    def pcell(self, kind, name, **params):
        path = self.tmp / f"{name}.gds"
        args = [
            "klt",
            "gen",
            kind,
            "--pdk",
            "sky130A",
            "--cell-name",
            name,
            "--params",
            json.dumps(params),
            "--format",
            "json",
            "-o",
            str(path),
        ]
        report = json.loads(subprocess.check_output(args, text=True))
        src = db.Layout()
        src.read(str(path))
        cell = self.ly.create_cell(name)
        cell.copy_tree(src.top_cell())
        ports = {
            p["name"]: db.Point(on_grid(p["x_um"]), on_grid(p["y_um"]))
            for p in report["ports"]
        }
        return cell, ports

    @staticmethod
    def place(parent, child, x, y):
        parent.insert(db.CellInstArray(child.cell_index(), db.Trans(x, y)))

    def box(self, cell, layer, x0, y0, x1, y1):
        cell.shapes(self.layers[layer]).insert(db.Box(x0, y0, x1, y1))

    def resistor(self, length, dummy=False):
        """One vertical precision strip with two slotted licon cuts per head."""
        name = f"tr_{'dummy' if dummy else 'res'}_{length}"
        if cell := self.ly.cell(name):
            return cell
        cell = self.ly.create_cell(name)
        bottom, top = resistor_edges(length)
        for layer, margin in (("poly", 0), ("psdm", 125), ("urpm", 200), ("npc", 95)):
            self.box(
                cell,
                layer,
                -705 - margin,
                bottom - 2080 - margin,
                705 + margin,
                top + 2080 + margin,
            )
        self.box(cell, "res", -705, bottom, 705, top)
        if dummy:
            self.box(cell, "dummy", -705, bottom, 705, top)
        for edge, side in ((bottom, -1), (top, 1)):
            for x in (-355, 355):
                self.box(cell, "licon", x - 95, edge, x + 95, edge + side * 2000)
            self.box(cell, "li1", -705, edge - side * 80, 705, edge + side * 2080)
        return cell

    def ladder(self, legs, cursor):
        plan = ladder_plan(legs)
        pitch = 2800
        array = self.ly.create_cell("tr_ladder")
        columns = defaultdict(list)
        for i, (name, size) in enumerate(plan):
            x = (2 * i - len(plan) + 1) * pitch // 2
            self.place(array, self.resistor(size, dummy=name is None), x, 0)
            columns[name].append((x, size))
        inner = array.bbox().enlarged(1000)
        ring, ports = self.pcell(
            "guard_ring",
            "tr_ladder_ring",
            inner_width_um=inner.width() / 1000,
            inner_height_um=2 * max(abs(inner.bottom), inner.top) / 1000,
            contacts_per_side_ns=inner.width() // 2000,
            contacts_per_side_ew=inner.height() // 2000,
            add_well=False,
        )
        shift = -ring.bbox().center()
        self.place(array, ring, shift.x, shift.y)
        dx, dy = cursor - array.bbox().left, -array.bbox().bottom
        self.place(self.top, array, dx, dy)
        for port in ("TAP_W", "TAP_E"):
            self.connections["gnd"].append(ports[port] + shift + db.Vector(dx, dy))
        for leg in legs.values():
            fingers = columns[leg.name]
            nets = [
                leg.nets[0],
                *(f"{leg.name}_{i}" for i in range(1, len(fingers))),
                leg.nets[1],
            ]
            for i, (x, size) in enumerate(fingers):
                self.resistor_pins(x + dx, dy, size, nets[i], nets[i + 1])
        for x, size in columns[None]:
            self.resistor_pins(x + dx, dy, size, "gnd", "gnd")

    def resistor_pins(self, x, y, length, bottom, top):
        # Opposite x offsets provide independent met2 drops past both heads.
        low, high = resistor_edges(length)
        self.connections[bottom].append(db.Point(x - 355, y + low - 1000))
        self.connections[top].append(db.Point(x + 355, y + high + 1000))

    def mos_arrays(self, devices):
        cursor = 0

        def grouping(d):
            return (d.model, d.width, d.length, d.nets[3])

        for i, (spec, group) in enumerate(
            groupby(sorted(devices, key=grouping), grouping)
        ):
            model, width, length, bulk = spec
            flavor = FETS[model]
            if flavor == "nfet" and bulk != "gnd":
                raise ValueError("isolated NMOS bodies require a separate layout")
            units = [d for d in group for _ in range(d.copies)]
            cell, ports = self.pcell(
                "mos_array",
                f"tr_mos_{i}",
                flavor=flavor,
                voltage_flavor="hvi",
                w_um=width,
                l_um=length,
                rows=1,
                cols=len(units),
                dummy=0,
                gate_contact=True,
                add_guard_ring=True,
            )
            dx, dy = cursor - cell.bbox().left, -cell.bbox().bottom
            self.place(self.top, cell, dx, dy)
            for j, d in enumerate(units):
                for pin, net in zip(("D", "G", "S"), d.nets):
                    self.connections[net].append(
                        ports[f"U{j}_{pin}"] + db.Vector(dx, dy)
                    )
            for pin in ("TAP_W", "TAP_E"):
                self.connections[bulk].append(ports[pin] + db.Vector(dx, dy))
            cursor += cell.bbox().width() + 2500
        return cursor

    def route(self, ports):
        """A horizontal met1 track per net, reached vertically from LI on met2."""
        for i, (net, points) in enumerate(self.connections.items()):
            y = -(1000 + i * 650)
            left = min(p.x for p in points) - 200
            right = max(p.x for p in points) + 200
            self.box(self.top, "m1", left, y - 180, right, y + 180)
            if net in ports:
                self.top.shapes(self.layers["pin"]).insert(db.Text(net, left + 200, y))
            for p in points:
                x = p.x
                self.box(self.top, "mcon", x - 85, p.y - 85, x + 85, p.y + 85)
                self.box(self.top, "m1", x - 160, p.y - 160, x + 160, p.y + 160)
                self.box(self.top, "m2", x - 150, y - 160, x + 150, p.y + 160)
                for cy in (y, p.y):
                    self.box(self.top, "via", x - 75, cy - 75, x + 75, cy + 75)

    def build(self, ports, devices, output):
        resistors = {d.name: d for d in devices if d.model == RES}
        bias = resistors.pop("XR1")
        cursor = self.mos_arrays([d for d in devices if d.model in FETS])
        length = on_grid(bias.length)
        cell = self.resistor(length)
        dx, dy = cursor - cell.bbox().left, -cell.bbox().bottom
        self.place(self.top, cell, dx, dy)
        self.resistor_pins(dx, dy, length, *bias.nets[:2])
        self.ladder(resistors, cursor + cell.bbox().width() + 2500)
        self.route(ports)
        options = db.SaveLayoutOptions()
        options.gds2_write_timestamps = False
        self.ly.write(str(output), options)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schematic", type=Path, default=SCHEMATIC)
    parser.add_argument("--output", type=Path, default=HERE / "threshold_ref.gds")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        Layout(Path(tmp)).build(*schematic(args.schematic), args.output)

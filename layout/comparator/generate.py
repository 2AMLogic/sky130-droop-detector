#!/usr/bin/env python3
"""Generate layout/comparator/comparator.gds (sky130A) via klt gen + klayout.db.

Analog comparator block matching design/comparator.spice:
    .subckt comparator vmon vth vdd33 gnd flag

Sub-blocks (all generated via `klt gen` with sky130A thick-oxide `hvi` markers
and full tap guard rings, then placed and routed deterministically):
  - xm12_tail : 1:6 centroid-symmetric NMOS current mirror (XM1 center, 3x XM2
                each side, flanking dummies D0/D1 tied to gnd, p-tap ring)
  - xm34_diff : 2x2 common-centroid NMOS differential input pair (XM3/XM4,
                flanking dummies D0..D3 tied to gnd, p-tap ring)
  - xm56_load : 2x2 common-centroid PMOS active-mirror load (XM5/XM6,
                flanking dummies D0..D3 tied to vdd33, n-well + n-tap ring)
  - xm79_pbuf : stage-1/stage-2 output inverter PMOS (XM7, XM9, n-well ring)
  - xm8_nbuf  : stage-1 output inverter NMOS (XM8, p-tap ring)
  - xm10_nbuf : stage-2 output inverter NMOS (XM10, p-tap ring)
  - xr1_bias  : 15x40 um series-folded xhigh poly bias resistor (XR1, L=600 um)

Floorplan (south to north):
  1. SUB_BOT   : 4-track met1 local bus for xm34_diff row-0 exits (vth, vmon, d1, o1)
  2. NMOS row  : xm12_tail | xm34_diff (+ jumper lane) | xm8_nbuf | xm10_nbuf
  3. MAIN bus  : 10 horizontal met1 tracks (vdd33, d1, o1, vth, vmon, n2, flag, nb, tl, gnd)
                 with vertical met2 trunks from every subcell pin; 5 port labels on met1.pin
  4. PMOS row  : xm56_load (+ jumper lane) | xm79_pbuf
  5. SUB_TOP   : 2-track met1 local bus for xm56_load row-1 drain exits (d1, o1)
  6. RES block : xr1_bias (R0_A=nb drops down left of PMOS; R14_B=vdd33 drops down right)

All input-pair, mirror, buffer, and resistor dimensions are parameterized in
DEFAULT_SIZING (and overridable via CLI flags) so future schematic resizes
(e.g. #167/#168) regenerate cleanly without rewriting placement or routing.

Usage (from repo root, using klt's Python or any Python with klayout + klt on PATH):
    "$(head -1 "$(command -v klt)" | cut -c3-)" layout/comparator/generate.py
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from klayout import db

# ----------------------------------------------------------------- sky130 layers
LAYERS: dict[str, tuple[int, int]] = {
    "li1": (67, 20),
    "mcon": (67, 44),
    "met1": (68, 20),
    "via1": (68, 44),
    "met2": (69, 20),
    "met1_pin": (68, 5),
}

# ------------------------------------------------------------- DRC-safe geometry (nm)
GRID_NM = 5
MCON_SIZE = 170  # mcon.width.1 = 0.17 um
VIA1_SIZE = 150  # via.width.1 = 0.15 um
PAD_SIZE = 320  # 0.32x0.32 um: 85 nm via1 encl all 4 sides, area 0.1024 > 0.083 um^2
M1_SIG_W = 340  # main-channel signal track width (encloses via1 pad cleanly)
M1_PWR_W = 600  # main-channel power rail width (vdd33, gnd)
M1_SUB_W = 340  # local sub-channel track width
M1_DUMMY_W = 240  # local met1 dummy tie strap width
M2_WIRE_W = (
    160  # vertical met2 trunk width (>= 140 nm; leaves >= 220 nm to adjacent pads)
)
M2_PWR_W = 320  # wider met2 trunk for guard-ring power taps & resistor ends
TRACK_PITCH = 640  # center-to-center spacing for signal met1 tracks (gap >= 300 nm)
PWR_TRACK_EXTRA = 200  # extra pitch padding next to wider power rails
JUMPER_PITCH = 600  # center-to-center spacing for vertical met2 sub-channel jumpers
BLOCK_GAP_X = 2000  # horizontal separation between subcells (>= 1.27 um nwell.space.1)
CHAN_MARGIN_Y = 1200  # vertical margin between subcell bbox and nearest met1 track
RES_GAP_Y = 2400  # vertical clearance between SUB_TOP and xr1_bias (well-to-resistor)

# Channel track order (bottom to top)
MAIN_NETS = [
    "gnd",
    "tl",
    "nb",
    "vth",
    "vmon",
    "d1",
    "o1",
    "n2",
    "flag",
    "vdd33",
]
PORTS = ("vmon", "vth", "vdd33", "gnd", "flag")
POWER_NETS = {"vdd33", "gnd"}


@dataclass(frozen=True)
class ComparatorSizing:
    """Parameterized device dimensions mirroring design/comparator.spice."""

    # XM3 / XM4 NMOS differential input pair (2x2 common-centroid cross-quad)
    diff_w_um: float = 4.0
    diff_l_um: float = 0.5
    diff_splits: int = 2

    # XM5 / XM6 PMOS active-mirror load (2x2 common-centroid cross-quad)
    load_w_um: float = 2.0
    load_l_um: float = 0.5
    load_splits: int = 2

    # XM1 / XM2 1:6 NMOS tail current mirror (centroid-symmetric 1 + mult row)
    tail_w_um: float = 2.0
    tail_l_um: float = 1.0
    tail_mult: int = 6

    # XM7 / XM9 output inverter PMOS
    inv_p_w_um: float = 4.0
    inv_p_l_um: float = 0.5

    # XM8 (stage 1) and XM10 (stage 2) output inverter NMOS
    inv1_n_w_um: float = 0.5
    inv1_n_l_um: float = 0.5
    inv2_n_w_um: float = 2.0
    inv2_n_l_um: float = 0.5

    # XR1 xhigh poly bias resistor (series-folded into res_segments x res_l_um/res_segments)
    res_l_um: float = 600.0
    res_w_um: float = 1.41
    res_segments: int = 15

    pdk: str = "sky130A"


def snap(val_nm: float) -> int:
    """Snap nanometer coordinate to sky130 5 nm manufacturing grid."""
    return round(val_nm / GRID_NM) * GRID_NM


def um_to_nm(val_um: float) -> int:
    """Convert micrometer value from klt gen report to snapped nanometers."""
    return snap(val_um * 1000.0)


@dataclass
class GeneratedBlock:
    name: str
    gds_path: Path
    bbox_nm: tuple[int, int, int, int]  # x0, y0, x1, y1
    ports_nm: dict[str, tuple[int, int]]  # port name -> (x_nm, y_nm)


def run_klt_gen(
    tmpdir: Path,
    generator: str,
    cell_name: str,
    params: dict[str, Any],
    pdk: str,
) -> GeneratedBlock:
    """Invoke `klt gen` and return the generated GDS path, bbox, and port coords."""
    gds_path = tmpdir / f"{cell_name}.gds"
    cmd = [
        "klt",
        "gen",
        generator,
        "--pdk",
        pdk,
        "--cell-name",
        cell_name,
        "-o",
        str(gds_path),
        "--format",
        "json",
        "--params",
        json.dumps(params, sort_keys=True),
    ]
    res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    report = json.loads(res.stdout)
    b = report["bbox_um"]
    bbox_nm = (
        um_to_nm(b["x0"]),
        um_to_nm(b["y0"]),
        um_to_nm(b["x1"]),
        um_to_nm(b["y1"]),
    )
    ports_nm = {
        p["name"]: (um_to_nm(p["x_um"]), um_to_nm(p["y_um"])) for p in report["ports"]
    }
    return GeneratedBlock(
        name=cell_name, gds_path=gds_path, bbox_nm=bbox_nm, ports_nm=ports_nm
    )


class ComparatorBuilder:
    """Place and route the klt-generated comparator subcells into one top GDS."""

    def __init__(self, sizing: ComparatorSizing) -> None:
        self.s = sizing
        self.ly = db.Layout()
        self.ly.dbu = 0.001
        self.top = self.ly.create_cell("comparator")
        self.li = {k: self.ly.layer(*v) for k, v in LAYERS.items()}
        self.placed: dict[
            str, tuple[GeneratedBlock, int, int]
        ] = {}  # name -> (blk, dx, dy)

    # ------------------------------------------------------------ shape primitives
    def box(self, layer: str, x0: int, y0: int, x1: int, y1: int) -> None:
        lx0, lx1 = sorted((snap(x0), snap(x1)))
        ly0, ly1 = sorted((snap(y0), snap(y1)))
        self.top.shapes(self.li[layer]).insert(db.Box(lx0, ly0, lx1, ly1))

    def centered_box(self, layer: str, cx: int, cy: int, w: int, h: int) -> None:
        hw = snap(w / 2)
        hh = snap(h / 2)
        self.box(layer, cx - hw, cy - hh, cx + hw, cy + hh)

    def mcon_pad(self, cx: int, cy: int) -> None:
        """Drop mcon (li1->met1) with DRC-safe met1 landing pad."""
        cx, cy = snap(cx), snap(cy)
        self.centered_box("mcon", cx, cy, MCON_SIZE, MCON_SIZE)
        self.centered_box("met1", cx, cy, PAD_SIZE, PAD_SIZE)

    def via1_pad(
        self, cx: int, cy: int, with_m1: bool = True, with_m2: bool = True
    ) -> None:
        """Drop via1 (met1->met2) with symmetric 85 nm enclosure on met1 & met2."""
        cx, cy = snap(cx), snap(cy)
        self.centered_box("via1", cx, cy, VIA1_SIZE, VIA1_SIZE)
        if with_m1:
            self.centered_box("met1", cx, cy, PAD_SIZE, PAD_SIZE)
        if with_m2:
            self.centered_box("met2", cx, cy, PAD_SIZE, PAD_SIZE)

    def li1_to_m2_via(self, cx: int, cy: int) -> None:
        """Stacked mcon + via1 from subcell li1 port up to met2."""
        self.mcon_pad(cx, cy)
        self.via1_pad(cx, cy, with_m1=True, with_m2=True)

    def v_m2(self, x: int, y0: int, y1: int, width: int = M2_WIRE_W) -> None:
        """Draw a vertical met2 segment centered at x from y0 to y1."""
        x = snap(x)
        hw = snap(width / 2)
        self.box("met2", x - hw, y0, x + hw, y1)

    def h_m1(self, y: int, x0: int, x1: int, width: int = M1_SIG_W) -> None:
        """Draw a horizontal met1 segment centered at y from x0 to x1."""
        y = snap(y)
        hh = snap(width / 2)
        self.box("met1", x0, y - hh, x1, y + hh)

    def label(self, text: str, cx: int, cy: int) -> None:
        self.top.shapes(self.li["met1_pin"]).insert(db.Text(text, snap(cx), snap(cy)))

    # ----------------------------------------------------------- subcell helpers
    def import_and_place(self, blk: GeneratedBlock, dx: int, dy: int) -> None:
        dx, dy = snap(dx), snap(dy)
        sub = db.Layout()
        sub.read(str(blk.gds_path))
        sub_top = sub.top_cell()
        dst_cell = self.ly.create_cell(blk.name)
        dst_cell.copy_tree(sub_top)
        self.top.insert(db.CellInstArray(dst_cell.cell_index(), db.Trans(dx, dy)))
        self.placed[blk.name] = (blk, dx, dy)

    def port(self, blk_name: str, port_name: str) -> tuple[int, int]:
        blk, dx, dy = self.placed[blk_name]
        px, py = blk.ports_nm[port_name]
        return (px + dx, py + dy)

    def placed_bbox(self, blk_name: str) -> tuple[int, int, int, int]:
        blk, dx, dy = self.placed[blk_name]
        x0, y0, x1, y1 = blk.bbox_nm
        return (x0 + dx, y0 + dy, x1 + dx, y1 + dy)

    def tie_dummy_unit(self, blk_name: str, dummy_idx: int) -> tuple[int, int]:
        """Connect D<idx> S, D, G locally on met1 and return its (x_G, y_G) tap point."""
        sx, sy = self.port(blk_name, f"D{dummy_idx}_S")
        dx, dy = self.port(blk_name, f"D{dummy_idx}_D")
        gx, gy = self.port(blk_name, f"D{dummy_idx}_G")
        assert sy == dy, f"Dummy {dummy_idx} S/D y mismatch: {sy} != {dy}"
        self.mcon_pad(sx, sy)
        self.mcon_pad(dx, dy)
        self.mcon_pad(gx, gy)
        # Horizontal met1 bar joining S and D, vertical met1 stem up to G
        self.h_m1(
            sy,
            min(sx, dx) - PAD_SIZE // 2,
            max(sx, dx) + PAD_SIZE // 2,
            width=M1_DUMMY_W,
        )
        hw = snap(M1_DUMMY_W / 2)
        self.box("met1", gx - hw, min(sy, gy), gx + hw, max(sy, gy))
        self.via1_pad(gx, gy, with_m1=True, with_m2=True)
        return (gx, gy)

    def route_pin_to_track(
        self,
        px: int,
        py: int,
        track_y: int,
        wire_w: int = M2_WIRE_W,
        drop_li1_via: bool = True,
    ) -> None:
        """Connect a li1 port (or already-via'd met2 node) vertically to a met1 track."""
        if drop_li1_via:
            self.li1_to_m2_via(px, py)
        self.via1_pad(px, track_y, with_m1=True, with_m2=True)
        self.v_m2(px, min(py, track_y), max(py, track_y), width=wire_w)

    # ------------------------------------------------------------ full assembly
    def build(self, out_path: Path) -> None:
        s = self.s
        if s.diff_splits < 2 or s.diff_splits % 2 != 0:
            raise ValueError(
                "diff_splits must be an even integer >= 2 for 2-row common-centroid"
            )
        if s.load_splits < 2 or s.load_splits % 2 != 0:
            raise ValueError(
                "load_splits must be an even integer >= 2 for 2-row common-centroid"
            )
        if s.tail_mult < 2 or s.tail_mult % 2 != 0:
            raise ValueError(
                "tail_mult must be an even integer >= 2 for centroid symmetry"
            )

        diff_unit_w = round(s.diff_w_um / s.diff_splits, 4)
        load_unit_w = round(s.load_w_um / s.load_splits, 4)
        res_seg_l = round(s.res_l_um / s.res_segments, 4)

        with tempfile.TemporaryDirectory(prefix="klt_comp_") as td:
            tmpdir = Path(td)
            tail_blk = run_klt_gen(
                tmpdir,
                "mos_array",
                "xm12_tail",
                {
                    "w_um": s.tail_w_um,
                    "l_um": s.tail_l_um,
                    "rows": 1,
                    "cols": 1 + s.tail_mult,
                    "topology": "array",
                    "dummy": 1,
                    "dummy_ports": True,
                    "flavor": "nfet",
                    "voltage_flavor": "hvi",
                    "gate_contact": True,
                    "add_guard_ring": True,
                },
                s.pdk,
            )
            diff_blk = run_klt_gen(
                tmpdir,
                "mos_array",
                "xm34_diff",
                {
                    "w_um": diff_unit_w,
                    "l_um": s.diff_l_um,
                    "rows": 2,
                    "cols": s.diff_splits,
                    "topology": "common_centroid",
                    "dummy": 1,
                    "dummy_ports": True,
                    "flavor": "nfet",
                    "voltage_flavor": "hvi",
                    "gate_contact": True,
                    "add_guard_ring": True,
                },
                s.pdk,
            )
            load_blk = run_klt_gen(
                tmpdir,
                "mos_array",
                "xm56_load",
                {
                    "w_um": load_unit_w,
                    "l_um": s.load_l_um,
                    "rows": 2,
                    "cols": s.load_splits,
                    "topology": "common_centroid",
                    "dummy": 1,
                    "dummy_ports": True,
                    "flavor": "pfet",
                    "voltage_flavor": "hvi",
                    "gate_contact": True,
                    "add_guard_ring": True,
                },
                s.pdk,
            )
            pbuf_blk = run_klt_gen(
                tmpdir,
                "mos_array",
                "xm79_pbuf",
                {
                    "w_um": s.inv_p_w_um,
                    "l_um": s.inv_p_l_um,
                    "rows": 1,
                    "cols": 2,
                    "topology": "array",
                    "dummy": 0,
                    "flavor": "pfet",
                    "voltage_flavor": "hvi",
                    "gate_contact": True,
                    "add_guard_ring": True,
                },
                s.pdk,
            )
            n1_blk = run_klt_gen(
                tmpdir,
                "mos_array",
                "xm8_nbuf",
                {
                    "w_um": s.inv1_n_w_um,
                    "l_um": s.inv1_n_l_um,
                    "rows": 1,
                    "cols": 1,
                    "topology": "array",
                    "dummy": 0,
                    "flavor": "nfet",
                    "voltage_flavor": "hvi",
                    "gate_contact": True,
                    "add_guard_ring": True,
                },
                s.pdk,
            )
            n2_blk = run_klt_gen(
                tmpdir,
                "mos_array",
                "xm10_nbuf",
                {
                    "w_um": s.inv2_n_w_um,
                    "l_um": s.inv2_n_l_um,
                    "rows": 1,
                    "cols": 1,
                    "topology": "array",
                    "dummy": 0,
                    "flavor": "nfet",
                    "voltage_flavor": "hvi",
                    "gate_contact": True,
                    "add_guard_ring": True,
                },
                s.pdk,
            )
            res_blk = run_klt_gen(
                tmpdir,
                "res_array",
                "xr1_bias",
                {
                    "length_um": res_seg_l,
                    "width_um": s.res_w_um,
                    "num": s.res_segments,
                    "rows": s.res_segments,
                    "series": True,
                    "dummy": 0,
                    "flavor": "xhigh",
                },
                s.pdk,
            )

            # ------------------------------------------------- floorplan coordinates
            def blk_w(b: GeneratedBlock) -> int:
                return b.bbox_nm[2] - b.bbox_nm[0]

            def blk_h(b: GeneratedBlock) -> int:
                return b.bbox_nm[3] - b.bbox_nm[1]

            # 1. Bottom sub-channel (4 met1 tracks for xm34_diff row 0: vth, vmon, d1, o1)
            bot_sub_nets = ["vth", "vmon", "d1", "o1"]
            bot_sub_y: dict[str, int] = {}
            cur_y = 0
            for net in bot_sub_nets:
                bot_sub_y[net] = snap(cur_y)
                cur_y += TRACK_PITCH
            nmos_row_y0 = snap(cur_y - TRACK_PITCH + CHAN_MARGIN_Y)

            # 2. NMOS row (bottom-aligned to nmos_row_y0? Top-aligned to main channel is cleaner!)
            nmos_max_h = max(
                blk_h(tail_blk), blk_h(diff_blk), blk_h(n1_blk), blk_h(n2_blk)
            )
            nmos_row_y1 = snap(nmos_row_y0 + nmos_max_h)

            # Horizontal layout (provably zero met2 overlap between top & bottom rows):
            #   - PMOS row (xm56_load + top jumper lane + xm79_pbuf) sits on the LEFT,
            #     directly above xm12_tail. PMOS only taps top tracks (d1..vdd33), while
            #     xm12_tail only taps bottom tracks (gnd..nb), separated by vth/vmon!
            #   - xm34_diff + bot jumper lane + xm8_nbuf + xm10_nbuf sit to the RIGHT
            #     of max(xm12_tail, xm79_pbuf), so their trunks never share x with PMOS!
            top_sub_nets = ["d1", "o1"]
            jumper_lane_top_w = (len(top_sub_nets) + 1) * JUMPER_PITCH + 800
            jumper_lane_bot_w = (len(bot_sub_nets) + 1) * JUMPER_PITCH + 800

            # Place xm12_tail at x = 0 on NMOS row
            tail_dx = snap(0 - tail_blk.bbox_nm[0])
            tail_dy = snap(nmos_row_y1 - tail_blk.bbox_nm[3])  # top-aligned to channel
            self.import_and_place(tail_blk, tail_dx, tail_dy)
            _, _, tail_x1, _ = self.placed_bbox("xm12_tail")

            # Main routing channel (10 horizontal met1 tracks)
            main_y: dict[str, int] = {}
            cur_y = snap(nmos_row_y1 + CHAN_MARGIN_Y)
            for i, net in enumerate(MAIN_NETS):
                if i > 0:
                    prev_net = MAIN_NETS[i - 1]
                    extra = (
                        PWR_TRACK_EXTRA
                        if (net in POWER_NETS or prev_net in POWER_NETS)
                        else 0
                    )
                    cur_y = snap(cur_y + TRACK_PITCH + extra)
                main_y[net] = cur_y
            pmos_row_y0 = snap(cur_y + CHAN_MARGIN_Y)

            # Place PMOS row (xm56_load + xm79_pbuf) on the left over xm12_tail
            load_x0_target = 0
            load_dx = snap(load_x0_target - load_blk.bbox_nm[0])
            load_dy = snap(
                pmos_row_y0 - load_blk.bbox_nm[1]
            )  # bottom-aligned to channel
            self.import_and_place(load_blk, load_dx, load_dy)
            load_x0, _, load_x1, load_y1 = self.placed_bbox("xm56_load")

            top_jumper_x: dict[str, int] = {}
            jx = snap(load_x1 + 700)
            for net in top_sub_nets:
                top_jumper_x[net] = jx
                jx += JUMPER_PITCH

            pbuf_x0_target = snap(load_x1 + jumper_lane_top_w)
            pbuf_dx = snap(pbuf_x0_target - pbuf_blk.bbox_nm[0])
            pbuf_dy = snap(pmos_row_y0 - pbuf_blk.bbox_nm[1])
            self.import_and_place(pbuf_blk, pbuf_dx, pbuf_dy)
            _, _, pbuf_x1, pbuf_y1 = self.placed_bbox("xm79_pbuf")
            pmos_row_y1 = max(load_y1, pbuf_y1)

            # Place xm34_diff, xm8_nbuf, xm10_nbuf to the right of BOTH xm12_tail and xm79_pbuf
            cur_x = snap(max(tail_x1, pbuf_x1) + BLOCK_GAP_X)
            diff_dx = snap(cur_x - diff_blk.bbox_nm[0])
            diff_dy = snap(
                nmos_row_y0 - diff_blk.bbox_nm[1]
            )  # bottom-aligned to SUB_BOT
            self.import_and_place(diff_blk, diff_dx, diff_dy)
            diff_x0, _, diff_x1, _ = self.placed_bbox("xm34_diff")
            cur_x = diff_x1 + jumper_lane_bot_w

            # Reserve 4 vertical met2 jumper x positions between xm34_diff and xm8_nbuf
            bot_jumper_x: dict[str, int] = {}
            jx = snap(diff_x1 + 700)
            for net in bot_sub_nets:
                bot_jumper_x[net] = jx
                jx += JUMPER_PITCH

            n1_dx = snap(cur_x - n1_blk.bbox_nm[0])
            n1_dy = snap(nmos_row_y1 - n1_blk.bbox_nm[3])
            self.import_and_place(n1_blk, n1_dx, n1_dy)
            cur_x += blk_w(n1_blk) + BLOCK_GAP_X

            n2_dx = snap(cur_x - n2_blk.bbox_nm[0])
            n2_dy = snap(nmos_row_y1 - n2_blk.bbox_nm[3])
            self.import_and_place(n2_blk, n2_dx, n2_dy)
            nmos_row_x1 = snap(cur_x + blk_w(n2_blk))

            # 5. Top sub-channel (2 met1 tracks for xm56_load row-1 drains: d1, o1)
            top_sub_y: dict[str, int] = {}
            cur_y = snap(pmos_row_y1 + CHAN_MARGIN_Y)
            for net in top_sub_nets:
                top_sub_y[net] = snap(cur_y)
                cur_y += TRACK_PITCH
            res_y0 = snap(cur_y - TRACK_PITCH + RES_GAP_Y)

            # 6. Bias resistor XR1 centered horizontally over the active core
            core_w = max(nmos_row_x1, pbuf_x1)
            res_x0_target = snap(max(0, (core_w - blk_w(res_blk)) / 2))
            res_dx = snap(res_x0_target - res_blk.bbox_nm[0])
            res_dy = snap(res_y0 - res_blk.bbox_nm[1])
            self.import_and_place(res_blk, res_dx, res_dy)
            res_x0, _, res_x1, _ = self.placed_bbox("xr1_bias")

            # Route XR1 R0_A (nb) down a dedicated left trunk outside xm56_load/xm12_tail
            # and R<last>_B (vdd33) straight down to the top vdd33 rail (clear of PMOS row).
            r_port_a = "R0_A"
            r_port_b = f"R{s.res_segments - 1}_B"
            ra_x, ra_y = self.port("xr1_bias", r_port_a)
            rb_x, rb_y = self.port("xr1_bias", r_port_b)

            ra_drop_x = snap(min(0, res_x0) - 1000)
            rb_drop_x = rb_x
            if rb_x <= (pbuf_x1 + 800) or abs(rb_x - ra_drop_x) < 1000:
                rb_drop_x = snap(max(pbuf_x1, res_x1, nmos_row_x1) + 1000)

            chan_x0 = snap(min(0, res_x0, ra_drop_x - 400))
            chan_x1 = snap(max(nmos_row_x1, pbuf_x1, res_x1, rb_drop_x + 400))

            # ------------------------------------------------- draw main met1 bus
            for net in MAIN_NETS:
                w = M1_PWR_W if net in POWER_NETS else M1_SIG_W
                self.h_m1(main_y[net], chan_x0, chan_x1, width=w)
                # Label every main track on met1.pin (lvs.json declares the 5 top ports)
                lbl_x = snap((chan_x0 + chan_x1) / 2)
                self.label(net, lbl_x, main_y[net])

            # ------------------------------------------------- draw SUB_BOT tracks + jumpers
            bot_sub_x0 = snap(diff_x0)
            bot_sub_x1 = snap(max(bot_jumper_x.values()) + 400)
            for net in bot_sub_nets:
                self.h_m1(bot_sub_y[net], bot_sub_x0, bot_sub_x1, width=M1_SUB_W)
                jx = bot_jumper_x[net]
                self.via1_pad(jx, bot_sub_y[net], with_m1=True, with_m2=True)
                self.via1_pad(jx, main_y[net], with_m1=True, with_m2=True)
                self.v_m2(jx, bot_sub_y[net], main_y[net], width=M2_WIRE_W)

            # ------------------------------------------------- draw SUB_TOP tracks + jumpers
            top_sub_x0 = snap(load_x0)
            top_sub_x1 = snap(max(top_jumper_x.values()) + 400)
            for net in top_sub_nets:
                self.h_m1(top_sub_y[net], top_sub_x0, top_sub_x1, width=M1_SUB_W)
                jx = top_jumper_x[net]
                self.via1_pad(jx, top_sub_y[net], with_m1=True, with_m2=True)
                self.via1_pad(jx, main_y[net], with_m1=True, with_m2=True)
                self.v_m2(jx, main_y[net], top_sub_y[net], width=M2_WIRE_W)

            # ------------------------------------------------- route xm12_tail (1:6 mirror)
            mid_idx = s.tail_mult // 2
            for i in range(1 + s.tail_mult):
                sx, sy = self.port("xm12_tail", f"U{i}_S")
                gx, gy = self.port("xm12_tail", f"U{i}_G")
                dx, dy = self.port("xm12_tail", f"U{i}_D")
                self.route_pin_to_track(sx, sy, main_y["gnd"])
                self.route_pin_to_track(gx, gy, main_y["nb"])
                d_net = "nb" if i == mid_idx else "tl"
                self.route_pin_to_track(dx, dy, main_y[d_net])
            for d_idx in range(2):
                tx, ty = self.tie_dummy_unit("xm12_tail", d_idx)
                self.route_pin_to_track(tx, ty, main_y["gnd"], drop_li1_via=False)
            for tap_name in ("TAP_W", "TAP_E"):
                tx, ty = self.port("xm12_tail", tap_name)
                self.route_pin_to_track(tx, ty, main_y["gnd"], wire_w=M2_PWR_W)

            # ------------------------------------------------- route xm34_diff (2x2 CC pair)
            # Determine row 0 (lower y) vs row 1 (upper y) dynamically from port coords.
            n_diff_units = 2 * s.diff_splits
            diff_y_vals = sorted(
                {self.port("xm34_diff", f"U{i}_S")[1] for i in range(n_diff_units)}
            )
            assert len(diff_y_vals) == 2
            _diff_row0_y, diff_row1_y = diff_y_vals

            # In mos_array common_centroid, pairs (U0,U1), (U4,U5)... -> XM3 (vth/d1)
            # and (U2,U3), (U6,U7)... -> XM4 (vmon/o1).
            diff_s_xs: dict[int, list[int]] = {}
            for i in range(n_diff_units):
                is_xm3 = ((i // 2) % 2) == 0
                g_net = "vth" if is_xm3 else "vmon"
                d_net = "d1" if is_xm3 else "o1"
                sx, sy = self.port("xm34_diff", f"U{i}_S")
                gx, gy = self.port("xm34_diff", f"U{i}_G")
                dx, dy = self.port("xm34_diff", f"U{i}_D")

                # Sources (all tl): group by x so row 0 + row 1 share one met2 vertical bar
                self.li1_to_m2_via(sx, sy)
                diff_s_xs.setdefault(sx, []).append(sy)

                if sy == diff_row1_y:
                    # Top row exits NORTH straight to main channel
                    self.route_pin_to_track(gx, gy, main_y[g_net])
                    self.route_pin_to_track(dx, dy, main_y[d_net])
                else:
                    # Bottom row exits SOUTH to SUB_BOT
                    self.route_pin_to_track(gx, gy, bot_sub_y[g_net])
                    self.route_pin_to_track(dx, dy, bot_sub_y[d_net])

            for sx, ys in sorted(diff_s_xs.items()):
                self.via1_pad(sx, main_y["tl"], with_m1=True, with_m2=True)
                self.v_m2(sx, min(ys), main_y["tl"], width=M2_WIRE_W)

            # Tie xm34_diff dummies (D0..D3): group by dummy gate x so row 0 & row 1 share 1 trunk
            diff_dummy_xs: dict[int, list[int]] = {}
            for d_idx in range(4):
                tx, ty = self.tie_dummy_unit("xm34_diff", d_idx)
                diff_dummy_xs.setdefault(tx, []).append(ty)
            for tx, ys in sorted(diff_dummy_xs.items()):
                self.via1_pad(tx, main_y["gnd"], with_m1=True, with_m2=True)
                self.v_m2(tx, min(ys), main_y["gnd"], width=M2_WIRE_W)
            for tap_name in ("TAP_W", "TAP_E"):
                tx, ty = self.port("xm34_diff", tap_name)
                self.route_pin_to_track(tx, ty, main_y["gnd"], wire_w=M2_PWR_W)

            # ------------------------------------------------- route xm56_load (2x2 CC PMOS)
            n_load_units = 2 * s.load_splits
            load_y_vals = sorted(
                {self.port("xm56_load", f"U{i}_S")[1] for i in range(n_load_units)}
            )
            assert len(load_y_vals) == 2
            load_row0_y, _load_row1_y = load_y_vals

            load_s_xs: dict[int, list[int]] = {}
            load_g_xs: dict[int, list[int]] = {}
            for i in range(n_load_units):
                is_xm5 = ((i // 2) % 2) == 0
                d_net = "d1" if is_xm5 else "o1"
                sx, sy = self.port("xm56_load", f"U{i}_S")
                gx, gy = self.port("xm56_load", f"U{i}_G")
                dx, dy = self.port("xm56_load", f"U{i}_D")

                # All sources = vdd33, all gates = d1 -> share vertical met2 bars per column
                self.li1_to_m2_via(sx, sy)
                load_s_xs.setdefault(sx, []).append(sy)
                self.li1_to_m2_via(gx, gy)
                load_g_xs.setdefault(gx, []).append(gy)

                if sy == load_row0_y:
                    # Row 0 (facing main channel) drains exit SOUTH to main channel
                    self.route_pin_to_track(dx, dy, main_y[d_net])
                else:
                    # Row 1 (away from main channel) drains exit NORTH to SUB_TOP
                    self.route_pin_to_track(dx, dy, top_sub_y[d_net])

            for sx, ys in sorted(load_s_xs.items()):
                self.via1_pad(sx, main_y["vdd33"], with_m1=True, with_m2=True)
                self.v_m2(sx, main_y["vdd33"], max(ys), width=M2_WIRE_W)
            for gx, ys in sorted(load_g_xs.items()):
                self.via1_pad(gx, main_y["d1"], with_m1=True, with_m2=True)
                self.v_m2(gx, main_y["d1"], max(ys), width=M2_WIRE_W)

            # Tie xm56_load dummies (D0..D3) to vdd33
            load_dummy_xs: dict[int, list[int]] = {}
            for d_idx in range(4):
                tx, ty = self.tie_dummy_unit("xm56_load", d_idx)
                load_dummy_xs.setdefault(tx, []).append(ty)
            for tx, ys in sorted(load_dummy_xs.items()):
                self.via1_pad(tx, main_y["vdd33"], with_m1=True, with_m2=True)
                self.v_m2(tx, main_y["vdd33"], max(ys), width=M2_WIRE_W)
            for tap_name in ("TAP_W", "TAP_E"):
                tx, ty = self.port("xm56_load", tap_name)
                self.route_pin_to_track(tx, ty, main_y["vdd33"], wire_w=M2_PWR_W)

            # ------------------------------------------------- route xm79_pbuf (XM7, XM9)
            pbuf_map = [
                (0, "vdd33", "o1", "n2"),  # XM7: S=vdd33, G=o1, D=n2
                (1, "vdd33", "n2", "flag"),  # XM9: S=vdd33, G=n2, D=flag
            ]
            for idx, s_net, g_net, d_net in pbuf_map:
                self.route_pin_to_track(
                    *self.port("xm79_pbuf", f"U{idx}_S"), main_y[s_net]
                )
                self.route_pin_to_track(
                    *self.port("xm79_pbuf", f"U{idx}_G"), main_y[g_net]
                )
                self.route_pin_to_track(
                    *self.port("xm79_pbuf", f"U{idx}_D"), main_y[d_net]
                )
            for tap_name in ("TAP_W", "TAP_E"):
                tx, ty = self.port("xm79_pbuf", tap_name)
                self.route_pin_to_track(tx, ty, main_y["vdd33"], wire_w=M2_PWR_W)

            # ------------------------------------------------- route xm8_nbuf (XM8)
            self.route_pin_to_track(*self.port("xm8_nbuf", "U0_S"), main_y["gnd"])
            self.route_pin_to_track(*self.port("xm8_nbuf", "U0_G"), main_y["o1"])
            self.route_pin_to_track(*self.port("xm8_nbuf", "U0_D"), main_y["n2"])
            for tap_name in ("TAP_W", "TAP_E"):
                tx, ty = self.port("xm8_nbuf", tap_name)
                self.route_pin_to_track(tx, ty, main_y["gnd"], wire_w=M2_PWR_W)

            # ------------------------------------------------- route xm10_nbuf (XM10)
            self.route_pin_to_track(*self.port("xm10_nbuf", "U0_S"), main_y["gnd"])
            self.route_pin_to_track(*self.port("xm10_nbuf", "U0_G"), main_y["n2"])
            self.route_pin_to_track(*self.port("xm10_nbuf", "U0_D"), main_y["flag"])
            for tap_name in ("TAP_W", "TAP_E"):
                tx, ty = self.port("xm10_nbuf", tap_name)
                self.route_pin_to_track(tx, ty, main_y["gnd"], wire_w=M2_PWR_W)

            # ------------------------------------------------- route xr1_bias (XR1)
            # R0_A -> nb, R<last>_B -> vdd33
            self.mcon_pad(ra_x, ra_y)
            if ra_drop_x != ra_x:
                self.h_m1(
                    ra_y,
                    min(ra_x, ra_drop_x) - PAD_SIZE // 2,
                    max(ra_x, ra_drop_x) + PAD_SIZE // 2,
                    width=M1_SIG_W,
                )
            self.via1_pad(ra_drop_x, ra_y, with_m1=True, with_m2=True)
            self.route_pin_to_track(
                ra_drop_x, ra_y, main_y["nb"], wire_w=M2_PWR_W, drop_li1_via=False
            )

            self.mcon_pad(rb_x, rb_y)
            if rb_drop_x != rb_x:
                self.h_m1(
                    rb_y,
                    min(rb_x, rb_drop_x) - PAD_SIZE // 2,
                    max(rb_x, rb_drop_x) + PAD_SIZE // 2,
                    width=M1_SIG_W,
                )
            self.via1_pad(rb_drop_x, rb_y, with_m1=True, with_m2=True)
            self.route_pin_to_track(
                rb_drop_x, rb_y, main_y["vdd33"], wire_w=M2_PWR_W, drop_li1_via=False
            )

        out_path.parent.mkdir(parents=True, exist_ok=True)
        save_opts = db.SaveLayoutOptions()
        save_opts.gds2_write_timestamps = False
        self.ly.write(str(out_path), save_opts)


def parse_args() -> tuple[ComparatorSizing, Path]:
    default_out = Path(__file__).resolve().parent / "comparator.gds"
    ap = argparse.ArgumentParser(description="Generate comparator.gds for sky130A.")
    ap.add_argument(
        "-o", "--out", type=Path, default=default_out, help="Output GDS path"
    )
    ap.add_argument("--diff-w", type=float, default=ComparatorSizing.diff_w_um)
    ap.add_argument("--diff-l", type=float, default=ComparatorSizing.diff_l_um)
    ap.add_argument("--diff-splits", type=int, default=ComparatorSizing.diff_splits)
    ap.add_argument("--load-w", type=float, default=ComparatorSizing.load_w_um)
    ap.add_argument("--load-l", type=float, default=ComparatorSizing.load_l_um)
    ap.add_argument("--load-splits", type=int, default=ComparatorSizing.load_splits)
    ap.add_argument("--tail-w", type=float, default=ComparatorSizing.tail_w_um)
    ap.add_argument("--tail-l", type=float, default=ComparatorSizing.tail_l_um)
    ap.add_argument("--tail-mult", type=int, default=ComparatorSizing.tail_mult)
    ap.add_argument("--res-l", type=float, default=ComparatorSizing.res_l_um)
    ap.add_argument("--res-w", type=float, default=ComparatorSizing.res_w_um)
    ap.add_argument("--res-segments", type=int, default=ComparatorSizing.res_segments)
    args = ap.parse_args()
    sizing = ComparatorSizing(
        diff_w_um=args.diff_w,
        diff_l_um=args.diff_l,
        diff_splits=args.diff_splits,
        load_w_um=args.load_w,
        load_l_um=args.load_l,
        load_splits=args.load_splits,
        tail_w_um=args.tail_w,
        tail_l_um=args.tail_l,
        tail_mult=args.tail_mult,
        res_l_um=args.res_l,
        res_w_um=args.res_w,
        res_segments=args.res_segments,
    )
    return sizing, args.out


def main() -> None:
    sizing, out_path = parse_args()
    ComparatorBuilder(sizing).build(out_path)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()

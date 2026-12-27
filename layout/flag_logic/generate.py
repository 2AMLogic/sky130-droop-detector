#!/usr/bin/env python3
"""Generate layout/flag_logic/flag_logic.gds (sky130A) with klayout.db.

Two device rows around a met1/met2 routing channel (one met1 track per net,
met2 stubs from every pin to its track):

    top row     p-channel 5 V devices (one vdd33 n-well) and the eight MIM
                cap units, n-well taps/rail on top
    channel     one horizontal met1 track per net (only block ports labelled)
    bottom row  n-channel 5 V devices and the four xhigh-poly resistors,
                p-tap/gnd rail below

Sizing comes from design/flag_logic.spice; the device table below mirrors it
(tests/test_flag_logic_layout.py cross-checks the two).  Every schematic
capacitor is `MF=2 m=2`, which is one multiplier (the symbol's `m` is an
alias of `MF`), so each is drawn as two unit caps in parallel.  Wide devices
carry a column of contacted taps between them so no diffusion is further than
15 um from a tap (the PDK latch-up rule magic's drc(full) checks).  Run with
any Python that has the `klayout` module (e.g. the interpreter `klt` ships
with):

    python layout/flag_logic/generate.py [out.gds]
"""
import sys
from pathlib import Path

import klayout.db as db

# --------------------------------------------------------------- layers
LAYERS = {
    "nwell": (64, 20), "diff": (65, 20), "tap": (65, 44), "poly": (66, 20),
    "licon": (66, 44), "li1": (67, 20), "mcon": (67, 44), "met1": (68, 20),
    "via1": (68, 44), "met2": (69, 20), "via2": (69, 44), "met3": (70, 20),
    "via3": (70, 44), "met4": (71, 20), "nsdm": (93, 44), "psdm": (94, 20),
    "npc": (95, 20), "hvi": (75, 20), "polyres": (66, 13), "urpm": (79, 20),
    "capm": (89, 44), "met1_label": (68, 5),
}

# ------------------------------------------------------------ netlist table
# name: (kind, W_um, drain net, gate net, source net)   (L = 0.5 everywhere)
NFETS = {
    "XM6": (4, "sb", "live_in", "gnd"), "XM8": (1, "rb", "clr", "gnd"),
    "XM11": (2, "q", "sb", "n_q"), "XM12": (2, "n_q", "qb", "gnd"),
    "XM15": (2, "qb", "rb", "n_qb"), "XM16": (2, "n_qb", "q", "gnd"),
    "XM18": (4, "qn", "q", "gnd"), "XM20": (20, "drv_l", "sb", "gnd"),
    "XM22": (20, "drv_s", "qn", "gnd"),
}
PFETS = {  # body/source vdd33
    "XM5": (8, "sb", "live_in"), "XM7": (2, "rb", "clr"),
    "XM9": (2, "q", "sb"), "XM10": (2, "q", "qb"),
    "XM13": (2, "qb", "rb"), "XM14": (2, "qb", "q"),
    "XM17": (8, "qn", "q"), "XM19": (48, "drv_l", "sb"), "XM21": (48, "drv_s", "qn"),
}
RES = {"XR1": (100.0, "live", "drv_l"), "XR2": (103.0, "gnd", "live"),
       "XR3": (100.0, "sticky", "drv_s"), "XR4": (103.0, "gnd", "sticky")}
CAP = {"XC1": (18.8, "drv_l", "live"), "XC2": (18.0, "live", "gnd"),
       "XC3": (18.8, "drv_s", "sticky"), "XC4": (18.0, "sticky", "gnd")}  # (side, top plate, bottom plate)
CAP_UNITS = 2   # m=2 per schematic capacitor: two unit caps in parallel

NET_ORDER = ["gnd", "live", "sticky", "drv_l", "drv_s", "n_q", "n_qb", "sb",
             "rb", "q", "qb", "live_in", "clr", "qn", "vdd33"]
PORTS = {"live_in", "clr", "vdd33", "gnd", "live", "sticky"}

# ------------------------------------------------------------- geometry (nm)
TRACK_PITCH = 600
TRACK_W = 340
DEV_PITCH = 3000
RES_W = 1410
RES_RUNS = 4
M2W = 280
TAP_DEPTHS_P = (12000, 24000, 36000)   # n-taps beside the 48 um drivers
TAP_DEPTH_N = (10000,)                # p-taps beside the 20 um drivers


class Gen:
    def __init__(self):
        self.ly = db.Layout()
        self.ly.dbu = 0.001
        self.top = self.ly.create_cell("flag_logic")
        self.li = {k: self.ly.layer(*v) for k, v in LAYERS.items()}
        self.pins = []   # dicts: net, x, y, kind ('m1' pad | 'm2' pad | 'rail')

    def box(self, layer, x0, y0, x1, y1, tr=None):
        b = db.Box(x0, y0, x1, y1)
        if tr is not None:
            b = b.transformed(tr)
        self.top.shapes(self.li[layer]).insert(b)

    def label(self, layer, text, x, y):
        self.top.shapes(self.li[layer]).insert(db.Text(text, x, y))

    # ------------------------------------------------------------ MOSFET
    def mos(self, kind, w_um, x0, y_base, flip, d_net, g_net, s_net,
            s_rail):
        """One g5v0d10v5 finger.  Local frame: diff x 0..1340, y 0..W, poly
        gate x 420..920, pins on the +y side.  `flip` mirrors y (top row);
        `s_rail` merges the source li1 into the rail-side tap strip."""
        W = int(round(w_um * 1000))
        tr = db.Trans(0, bool(flip), x0, y_base)
        b = lambda layer, *a: self.box(layer, *a, tr=tr)
        imp = "nsdm" if kind == "n" else "psdm"
        b("diff", 0, 0, 1340, W)
        b(imp, -125, -125, 1465, W + 125)
        gc = W + 1100
        b("poly", 420, -150, 920, gc + 250)
        b("licon", 585, gc - 85, 755, gc + 85)
        b("npc", 485, gc - 185, 855, gc + 185)
        b("li1", 460, gc - 210, 880, gc + 210)
        b("mcon", 585, gc - 85, 755, gc + 85)
        b("met1", 470, gc - 200, 870, gc + 200)
        n = (W - 240 - 170) // 340 + 1
        for k in range(n):
            y = 120 + 340 * k
            b("licon", 125, y, 295, y + 170)
            b("licon", 1045, y, 1215, y + 170)
        # source column
        if s_rail:
            b("li1", 0, -700, 420, W)
        else:
            b("li1", 0, 0, 420, W + 550)
            b("mcon", 125, W + 255, 295, W + 425)
            b("met1", 10, W + 140, 410, W + 540)
        # drain column
        b("li1", 920, 0, 1340, W + 550)
        b("mcon", 1045, W + 255, 1215, W + 425)
        b("met1", 930, W + 140, 1330, W + 540)

        def world(x, y):
            p = tr.trans(db.Point(x, y))
            return p.x, p.y
        pins = [(d_net, 1130, W + 340), (g_net, 670, gc)]
        if not s_rail:
            pins.append((s_net, 210, W + 340))
        for net, lx, ly in pins:
            wx, wy = world(lx, ly)
            self.pins.append(dict(net=net, x=wx, y=wy, kind="m1"))

    # ---------------------------------------------------------- well taps
    def tap_strip(self, xa, xb, y_base, flip, kind, rail_ext_to):
        """Tap diff + li1 + met1 rail on the rail side of a device group.
        Returns the rail's centre y."""
        # Leave 0.39 µm between the lower MV diffusion and its substrate tap.
        tap_base = y_base - 100 if kind == "n" else y_base
        tr = db.Trans(0, bool(flip), 0, tap_base)
        b = lambda layer, *a: self.box(layer, *a, tr=tr)
        imp = "psdm" if kind == "n" else "nsdm"   # n-fet row gets p taps
        b("tap", xa, -700, xb, -290)
        b(imp, xa - 125, -825, xb + 125, -165)
        b("li1", xa, -700, xb, -290)
        x = xa + 125
        while x + 170 <= xb - 125:
            b("licon", x, -580, x + 170, -410)
            b("mcon", x, -580, x + 170, -410)
            x += 380
        rail_x0 = min(xa, rail_ext_to) if rail_ext_to is not None else xa
        rail_x1 = xb if rail_ext_to is None or rail_ext_to < xb else rail_ext_to + 150
        b("met1", rail_x0, -705, rail_x1, -285)
        p0 = tr.trans(db.Point(0, -495))
        return p0.y

    def tap_column(self, tx, tap_ys, rail_y, kind):
        """Contacted taps on one li1 strip between two wide devices of a row,
        from the device depths in `tap_ys` (world y) to the row rail."""
        imp = "nsdm" if kind == "p" else "psdm"   # p-fet row gets n taps
        for ty in tap_ys:
            self.box("tap", tx - 205, ty - 205, tx + 205, ty + 205)
            self.box(imp, tx - 330, ty - 330, tx + 330, ty + 330)
            self.box("licon", tx - 85, ty - 85, tx + 85, ty + 85)
        lo = min([rail_y] + [y - 205 for y in tap_ys])
        hi = max([rail_y] + [y + 205 for y in tap_ys])
        self.box("li1", tx - 205, lo, tx + 205, hi)

    # ----------------------------------------------------------- resistor
    def resistor(self, l_um, x0, y_top, net_a, net_b):
        """Serpentine xhigh poly resistor, even run count, both heads on the
        +y (channel) side; y_top = y of the head tops."""
        n = RES_RUNS
        gap = 1320  # 0.92 µm between the 0.20 µm URPM surrounds
        w = RES_W
        L = int(round(l_um * 1000))
        h = (L - (n - 1) * gap) // n
        assert n * h + (n - 1) * gap == L, "serpentine length not on grid"
        hh = 2080  # 2 µm licon slots plus 80 nm outer poly enclosure
        y1 = y_top - hh            # body top / head bottom
        y0 = y1 - h                # body bottom
        pitch = w + gap
        body = db.Region()
        for i in range(n):
            xi = x0 + i * pitch
            body.insert(db.Box(xi, y0, xi + w, y1))
            if i < n - 1:
                xn = x0 + (i + 1) * pitch
                if i % 2 == 0:     # bottom link
                    body.insert(db.Box(xi, y0, xn + w, y0 + w))
                else:              # top link
                    body.insert(db.Box(xi, y1 - w, xn + w, y1))
        body.merge()
        tgt = self.top.shapes(self.li["poly"])
        tgt.insert(body)
        self.top.shapes(self.li["polyres"]).insert(body)
        heads = (x0, x0 + (n - 1) * pitch)
        all_poly = body.dup()
        for xi in heads:
            head = db.Box(xi, y1, xi + w, y_top)
            tgt.insert(head)
            all_poly.insert(head)
        all_poly.merge()
        for layer, enclosure in (("urpm", 200), ("psdm", 125), ("npc", 95)):
            self.top.shapes(self.li[layer]).insert(all_poly.sized(enclosure))
        for xi, net in zip(heads, (net_a, net_b)):
            cx, cy = xi + w // 2, y1 + 1000
            # Two 0.19 × 2.00 µm precision-resistor slots at 0.52 µm spacing.
            for dx in (-355, 355):
                self.box("licon", cx + dx - 95, y1, cx + dx + 95, y1 + 2000)
            self.box("li1", xi, y1 - 80, xi + w, y_top)
            self.box("mcon", cx - 85, cy - 85, cx + 85, cy + 85)
            self.box("met1", cx - 200, cy - 200, cx + 200, cy + 200)
            self.pins.append(dict(net=net, x=cx, y=cy, kind="m1"))
        return (x0, y0, x0 + (n - 1) * pitch + w, y_top)

    # ----------------------------------------------------------- MIM cap
    def mimcap(self, side_um, x0, y0, net_top, net_bot):
        """Square met3/capm MIM cap unit.  capm lower-left at (x0, y0); both
        terminals come out on met2 pads below the cap (channel side)."""
        s = int(round(side_um * 1000))
        self.box("met3", x0 - 140, y0 - 140, x0 + s + 140, y0 + s + 140)
        self.box("capm", x0, y0, x0 + s, y0 + s)
        # bottom-plate tab + via2 + met2 pad
        self.box("met3", x0 - 140, y0 - 2500, x0 + 700, y0)
        bx, by = x0 + 280, y0 - 2250
        self.box("via2", bx - 100, by - 100, bx + 100, by + 100)
        self.box("met2", bx - 200, by - 200, bx + 200, by + 200)
        self.pins.append(dict(net=net_bot, x=bx, y=by, kind="m2"))
        # top plate: via3 array on capm, met4 plate, strap, island, via2, pad
        for i in range(4):
            for j in range(4):
                cx, cy = x0 + 2500 + 3000 * i, y0 + 2500 + 3000 * j
                self.box("via3", cx - 100, cy - 100, cx + 100, cy + 100)
        self.box("met4", x0 + 2300, y0 + 2300, x0 + 11700, y0 + 11700)
        ix, iy = x0 + 2650, y0 - 2250
        self.box("met4", ix - 350, iy - 350, ix + 350, y0 + 2300)
        self.box("via3", ix - 100, iy - 100, ix + 100, iy + 100)
        self.box("met3", ix - 450, iy - 450, ix + 450, iy + 450)
        self.box("via2", ix - 100, iy - 100, ix + 100, iy + 100)
        self.box("met2", ix - 200, iy - 200, ix + 200, iy + 200)
        self.pins.append(dict(net=net_top, x=ix, y=iy, kind="m2"))
        return (x0 - 140, y0 - 2500, x0 + s + 140, y0 + s + 140)


def build(out, top_x_shift=0):
    g = Gen()
    # ---- channel geometry
    n_tr = len(NET_ORDER)
    ch_h = (n_tr + 1) * TRACK_PITCH
    track_y = {net: TRACK_PITCH * (i + 1) for i, net in enumerate(NET_ORDER)}

    # ---- bottom row: n-fets, then resistors
    x_left = 4000                       # left margin for rail stubs
    nf_x0 = x_left
    nf_wn = int(max(v[0] for v in NFETS.values()) * 1000)
    # The tallest gate head ends 0.3 µm below the first channel track.
    nf_base = -(nf_wn + 1600)
    x = nf_x0
    dev_x = {}
    for name, (w, d, gate, s) in NFETS.items():
        dev_x[name] = x
        g.mos("n", w, x, nf_base, False, d, gate, s, s == "gnd")
        x += DEV_PITCH
    nf_x1 = x - DEV_PITCH + 1340
    rail_gnd = g.tap_strip(nf_x0 - 300, nf_x1 + 300, nf_base, False, "n",
                           x_left - 2500)
    gnd_stub_x = x_left - 2200
    g.tap_column(dev_x["XM20"] + (1340 + DEV_PITCH) // 2,
                 [nf_base + d for d in TAP_DEPTH_N], rail_gnd, "n")
    g.box("hvi", nf_x0 - 700, nf_base - 1600, nf_x1 + 700, nf_base + nf_wn + 1000)
    # resistors to the right of the NFETs
    rx = nf_x1 + 3000
    y_top_res = -400
    res_w = (RES_RUNS - 1) * (RES_W + 1320) + RES_W
    for name, (l, na, nb) in RES.items():
        g.resistor(l, rx, y_top_res, na, nb)
        rx += res_w + 1500

    # ---- top row
    y_ch_top = ch_h
    wn = int(max(v[0] for v in PFETS.values()) * 1000)
    base = y_ch_top + 500 + wn + 1700
    ax0 = x_left + 800 + top_x_shift
    x = ax0
    pf_x = {}
    for name, (wm, d, gate) in PFETS.items():
        pf_x[name] = x
        g.mos("p", wm, x, base, True, d, gate, "vdd33", True)
        x += DEV_PITCH
    ax1 = x - DEV_PITCH + 1340
    rail_vdd = g.tap_strip(ax0 - 300, ax1 + 300, base, True, "p", x_left - 1400)
    vdd_stub_x = x_left - 1100
    g.tap_column(pf_x["XM19"] + (1340 + DEV_PITCH) // 2,
                 [base - d for d in TAP_DEPTHS_P], rail_vdd, "p")
    g.box("nwell", ax0 - 700, base - wn - 600, ax1 + 700, base + 1100)
    g.box("hvi", ax0 - 1000, base - wn - 1900, ax1 + 1000, base + 1500)

    # cap array: one column per schematic capacitor, CAP_UNITS rows high,
    # lower unit of each column on the channel side
    cap_x0 = ax1 + 5000
    cap_y0 = y_ch_top + 500 + 2500 + 400
    cap_s = int(max(v[0] for v in CAP.values()) * 1000)
    cap_pitch_x = cap_s + 140 + 1200 + 280
    cap_pitch_y = cap_s + 140 + 2700 + 1200 + 400
    cx = cap_x0
    for name, (side, top, bot) in CAP.items():
        for k in range(CAP_UNITS):
            g.mimcap(side, cx, cap_y0 + k * cap_pitch_y, top, bot)
        cx += cap_pitch_x

    # ---- rail stubs: pseudo pins on rails
    def rail_pin(net, x, y):
        g.pins.append(dict(net=net, x=x, y=y, kind="rail"))
    rail_pin("gnd", gnd_stub_x, rail_gnd)
    rail_pin("vdd33", vdd_stub_x, rail_vdd)

    # ---- route
    by_net = {}
    for p in g.pins:
        by_net.setdefault(p["net"], []).append(p)
    # A met2 stub runs from its pin to its net track.  Two stubs short only if
    # they overlap in x and in y, so pins of different nets may share an x
    # when the lower stub ends below the upper one's track.  Stubs of one net
    # must coincide exactly, or their via1s sit closer than the rule allows.
    wid = lambda p: 400 if p["kind"] == "m2" else M2W
    ps_sorted = sorted(g.pins, key=lambda p: p["x"])
    far = 550   # the widest pair of stubs: (400 + 400) // 2 + 150
    for i, a in enumerate(ps_sorted):
        ya = sorted((a["y"], track_y[a["net"]]))
        for b in ps_sorted[i + 1:]:
            if b["x"] - a["x"] >= far:
                break
            if b["x"] - a["x"] < (wid(a) + wid(b)) // 2 + 150:
                if a["net"] == b["net"]:
                    if b["x"] != a["x"]:
                        raise ValueError(f"stub x conflict: {a['net']} at {a['x']} vs {b['x']}")
                    continue
                yb = sorted((b["y"], track_y[b["net"]]))
                if max(ya) + 160 > min(yb) - 160 and max(yb) + 160 > min(ya) - 160:
                    raise ValueError(f"stub x conflict: {a['net']} at {a['x']} vs {b['net']} at {b['x']}")
    for net, ps in by_net.items():
        ty = track_y[net]
        xa = min(p["x"] for p in ps) - 150
        xb = max(p["x"] for p in ps) + 150
        g.box("met1", xa, ty - TRACK_W // 2, xb, ty + TRACK_W // 2)
        if net in PORTS:
            g.label("met1_label", net, xa + 200, ty)
        for p in ps:
            x, y = p["x"], p["y"]
            lo, hi = sorted((y, ty))
            width = wid(p)
            g.box("met2", x - width // 2, lo - 160, x + width // 2, hi + 160)
            g.box("via1", x - 75, ty - 75, x + 75, ty + 75)
            if p["kind"] in ("m1", "rail"):
                g.box("via1", x - 75, y - 75, x + 75, y + 75)
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    g.ly.write(str(out), options)
    return g


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("flag_logic.gds")
    for shift in range(0, 3000, 10):
        try:
            build(out, shift)
            break
        except ValueError:
            continue
    else:
        raise SystemExit("no conflict-free top-row shift")
    print(f"wrote {out}")

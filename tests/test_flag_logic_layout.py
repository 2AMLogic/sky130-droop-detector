"""PDK-free guard for layout/flag_logic (issue #211).

1. The committed DRC/LVS reports must say clean / match, with the PMOS bodies verified
   (body_verification) against the block's one well net and power_connectivity not a
   mismatch.
2. The device table in layout/flag_logic/generate.py must agree with
   design/flag_logic.spice (device count, per-MOSFET W and drain/gate/source nets,
   resistor L and nets, cap W/L, unit count and nets), so a netlist edit cannot leave the
   generator silently stale.
Exit 0 = pass.
"""
import json
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent.parent
lay = root / "layout" / "flag_logic"
fails = []

drc = json.loads((lay / "drc.report.json").read_text())
if drc.get("status") != "clean":
    fails.append(f"drc status {drc.get('status')!r}")
lvs = json.loads((lay / "lvs.report.json").read_text())
if lvs.get("status") != "match":
    fails.append(f"lvs status {lvs.get('status')!r}")
if lvs.get("power_connectivity", {}).get("status") == "mismatch":
    fails.append("power_connectivity mismatch")
if lvs.get("body_verification", {}).get("status") != "verified":
    fails.append("PMOS body nets not verified")

# Every PMOS body is the vdd33 well, which is the external supply pin (no internal
# well net any more), so the report must show vdd33 as a pin on both sides.
well_nets = {(net["layout"], net["reference"].lower(), net["pin"])
             for net in lvs["net_correspondence"] if net["reference"]}
if ("vdd33", "vdd33", True) not in well_nets:
    fails.append("missing external vdd33 well-net correspondence")
if any(net["reference"].lower() == "vlim" for net in lvs["net_correspondence"]):
    fails.append("retired vlim well net still in the LVS report")

spice_bytes = (root / "design" / "flag_logic.spice").read_bytes()
spice = spice_bytes.decode().replace("\n+", " ")
cards = {m.group(1): m.group(0) for m in re.finditer(r"^(X\w+) .*$", spice, re.M)}
src = (lay / "generate.py").read_text()


def param(card, key):
    return float(re.search(rf"\b{key}=([0-9.]+)", card).group(1))


def nodes(card):
    return re.match(r"X\w+ +(\S+) +(\S+) +(\S+)", card).groups()


# name: (W, drain, gate, source) for the n-channel row, (W, drain, gate) for the
# p-channel row, whose source and body are the one vdd33 well.
table = {}
for m in re.finditer(r'"(XM\d+)": \((\d+), "(\w+)", "(\w+)"(?:, "(\w+)")?\)', src):
    table[m.group(1)] = (float(m.group(2)), m.group(3), m.group(4),
                         m.group(5) or "vdd33")
for name, (w, d, g, s) in table.items():
    if name not in cards:
        fails.append(f"{name}: not in netlist")
        continue
    if param(cards[name], "W") != w:
        fails.append(f"{name}: generator W={w} vs netlist")
    if nodes(cards[name]) != (d, g, s):
        fails.append(f"{name}: generator nets {(d, g, s)} vs netlist {nodes(cards[name])}")
for name, card in cards.items():
    if name.startswith("XM") and name not in table:
        fails.append(f"{name} missing from generator table")
for m in re.finditer(r'"(XR\d)": \(([0-9.]+), "(\w+)", "(\w+)"\)', src):
    name, l, a, b = m.groups()
    if param(cards[name], "L") != float(l):
        fails.append(f"{name}: L mismatch")
    if nodes(cards[name])[:2] != (a, b):
        fails.append(f"{name}: generator nets {(a, b)} vs netlist {nodes(cards[name])[:2]}")
units = int(re.search(r"^CAP_UNITS = (\d+)", src, re.M).group(1))
for m in re.finditer(r'"(XC\d)": \(([0-9.]+), "(\w+)", "(\w+)"\)', src):
    name, side, top, bot = m.groups()
    c = cards[name]
    if param(c, "W") != float(side) or param(c, "L") != float(side):
        fails.append(f"{name}: W/L mismatch")
    if nodes(c)[:2] != (top, bot):
        fails.append(f"{name}: generator nets {(top, bot)} vs netlist {nodes(c)[:2]}")
    if param(c, "m") != units or param(c, "MF") != units:
        fails.append(f"{name}: generator draws {units} unit cap(s) vs netlist m")
if len(cards) != 26:
    fails.append(f"netlist has {len(cards)} devices, expected 26")

if fails:
    print("FAIL:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("flag_logic layout guard OK")

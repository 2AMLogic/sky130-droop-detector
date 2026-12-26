"""PDK-free guard for layout/flag_logic (issue #211).

1. The committed DRC/LVS reports must say clean / match, with the distinct vlim and
   vdd33 PMOS bodies verified (body_verification) and power_connectivity not a mismatch.
2. The device table in layout/flag_logic/generate.py must agree with
   design/flag_logic.spice (device count, per-MOSFET W, resistor L, cap W/L), so a
   netlist edit cannot leave the generator silently stale.
Exit 0 = pass.

TABLE_ALLOWANCE carries a known divergence of check 2 the way test_lvs_reference_fresh.py
carries a stale LVS reference: dated and bound to the sha256 of the committed netlist and
generator, so it stops applying at the next edit of either and fails once the table agrees again. Check 1 is
not touched by it. 2026-12-26: #366 replaced the level limiter in the schematic (37 devices
against the 25 the generator draws); layout/flag_logic is redrawn under #368.
"""
import hashlib
import json
import pathlib
import re
import sys

root = pathlib.Path(__file__).resolve().parent.parent
lay = root / "layout" / "flag_logic"
fails = []

TABLE_ALLOWANCE = {
    "netlist_sha256": "729503b654edaa87d7d29317f3083cd8136304016a3829f9c8e74c80c7661405",
    "generator_sha256": "981e6f903f29017f87cc72acac0d894929db0b9830651859ad7c5d95d56e4773",
    "date": "2026-12-26",
    "reason": "regulated ratiometric output-level limiter (#366); layout/flag_logic redraw is #368",
}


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

well_nets = {(net["layout"], net["reference"].lower(), net["pin"])
             for net in lvs["net_correspondence"] if net["reference"]}
if not {("vlim", "vlim", False), ("vdd33", "vdd33", True)} <= well_nets:
    fails.append("missing internal vlim or external vdd33 well-net correspondence")

spice_bytes = (root / "design" / "flag_logic.spice").read_bytes()
spice = spice_bytes.decode().replace("\n+", " ")
cards = {m.group(1): m.group(0) for m in re.finditer(r"^(X\w+) .*$", spice, re.M)}
src_bytes = (lay / "generate.py").read_bytes()
src = src_bytes.decode()
# Bound to the netlist AND the generator: an edit to either restores the full table check.
carried = (TABLE_ALLOWANCE["netlist_sha256"] == hashlib.sha256(spice_bytes).hexdigest()
           and TABLE_ALLOWANCE["generator_sha256"] == hashlib.sha256(src_bytes).hexdigest())

def param(card, key):
    return float(re.search(rf"\b{key}=([0-9.]+)", card).group(1))

table = {}
for m in re.finditer(r'"(XM\d+)": \((\d+), "(\w+)", "(\w+)"(?:, "(\w+)")?\)', src):
    table[m.group(1)] = float(m.group(2))
if carried:
    print("flag_logic generator table stale under the dated allowance (%s): %s" % (TABLE_ALLOWANCE["date"], TABLE_ALLOWANCE["reason"]))
else:
    for name, w in table.items():
        if name not in cards or param(cards[name], "W") != w:
            fails.append(f"{name}: generator W={w} vs netlist")
    for name, card in cards.items():
        if name.startswith("XM") and name not in table:
            fails.append(f"{name} missing from generator table")
    for name, l in re.findall(r'"(XR\d)": \(([0-9.]+),', src):
        if param(cards[name], "L") != float(l):
            fails.append(f"{name}: L mismatch")
    for name, side in re.findall(r'"(XC\d)": \(([0-9.]+),', src):
        c = cards[name]
        if param(c, "W") != float(side) or param(c, "L") != float(side):
            fails.append(f"{name}: W/L mismatch")
    if len(cards) != 25:
        fails.append(f"netlist has {len(cards)} devices, expected 25")

if not carried:
    fails.append("TABLE_ALLOWANCE matches no divergence; remove it")

if fails:
    print("FAIL:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("flag_logic layout guard OK")

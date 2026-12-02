"""PDK-free guard for layout/flag_logic (issue #211).

1. The committed DRC/LVS reports must say clean / match, with the distinct vlim and
   vdd33 PMOS bodies verified (body_verification) and power_connectivity not a mismatch.
2. The device table in layout/flag_logic/generate.py must agree with
   design/flag_logic.spice (device count, per-MOSFET W, resistor L, cap W/L), so a
   netlist edit cannot leave the generator silently stale.
3. With --extract-ports, compare the standalone GDS ports with the schematic
   using klt extract and the default SKY130 label purposes.
Exit 0 = pass.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import tempfile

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

well_nets = {(net["layout"], net["reference"].lower(), net["pin"])
             for net in lvs["net_correspondence"] if net["reference"]}
if not {("vlim", "vlim", False), ("vdd33", "vdd33", True)} <= well_nets:
    fails.append("missing internal vlim or external vdd33 well-net correspondence")

spice = (root / "design" / "flag_logic.spice").read_text().replace("\n+", " ")


def block_ports(text):
    lines = re.sub(r"\n[ \t]*\+", " ", text.lower()).splitlines()
    headers = [tokens[2:] for line in lines
               if (tokens := line.split())[:2] == [".subckt", "flag_logic"]]
    if len(headers) != 1 or not headers[0]:
        raise ValueError("expected one .subckt flag_logic with ports")
    return sorted(headers[0])


def check_extracted_ports():
    expected = block_ports(spice)
    with tempfile.TemporaryDirectory() as tmp:
        extracted = pathlib.Path(tmp) / "flag_logic.spice"
        subprocess.run(
            ["klt", "extract", lay / "flag_logic.gds", "--deck", "sky130",
             "--top", "flag_logic", "--top-cell-pins", "-o", extracted],
            check=True, stdout=subprocess.DEVNULL,
        )
        actual = block_ports(extracted.read_text())
    if actual != expected:
        fails.append(f"standalone pins: GDS {actual}, schematic {expected}")


cards = {m.group(1): m.group(0) for m in re.finditer(r"^(X\w+) .*$", spice, re.M)}
src = (lay / "generate.py").read_text()

def param(card, key):
    return float(re.search(rf"\b{key}=([0-9.]+)", card).group(1))

table = {}
for m in re.finditer(r'"(XM\d+)": \((\d+), "(\w+)", "(\w+)"(?:, "(\w+)")?\)', src):
    table[m.group(1)] = float(m.group(2))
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

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract-ports", action="store_true")
    if parser.parse_args().extract_ports:
        check_extracted_ports()

if fails:
    print("FAIL:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("flag_logic layout guard OK")

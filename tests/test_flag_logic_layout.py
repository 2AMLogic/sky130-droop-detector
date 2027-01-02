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
import ast
import json
import pathlib
import re
import struct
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
PREFIXES = {"NFETS": "XM", "PFETS": "XM", "RES": "XR", "CAP": "XC"}


def param(card, key):
    return float(re.search(rf"\b{key}=([0-9.]+)", card).group(1))


def nodes(card):
    return re.match(r"X\w+ +(\S+) +(\S+) +(\S+)", card).groups()


def generator_tables(source):
    """Read the top-level device literals without running the generator.

    The literals are what the generator draws only if nothing changes them later, so
    each name may appear once as a plain assignment and otherwise only be read: tables
    through .items() or .values() calls, CAP_UNITS by name.
    """
    required = PREFIXES.keys() | {"CAP_UNITS"}
    tree = ast.parse(source)
    tables, allowed = {}, set()
    for stmt in tree.body:
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
            continue
        target = stmt.targets[0]
        if not isinstance(target, ast.Name) or target.id not in required - tables.keys():
            continue
        try:
            tables[target.id] = ast.literal_eval(stmt.value)
        except (ValueError, TypeError):
            raise ValueError(f"{target.id} must be a literal") from None
        allowed.add(target)
    for node in ast.walk(tree):
        # The call itself is required: a bare CAP.items still reaches CAP as __self__.
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("items", "values") and isinstance(node.func.value, ast.Name)):
            allowed.add(node.func.value)
        elif isinstance(node, ast.Name) and node.id == "CAP_UNITS" and isinstance(node.ctx, ast.Load):
            allowed.add(node)
    # Any other mention may write, alias or shadow a table, whatever its syntax: names,
    # arguments, imports, definitions, global statements, or a globals() key.
    for node in ast.walk(tree):
        if node in allowed:
            continue
        for _, value in ast.iter_fields(node):
            for item in value if isinstance(value, list) else [value]:
                if isinstance(item, str) and item in required:
                    line = getattr(node, "lineno", "?")
                    raise ValueError(f"line {line}: {item} may only be assigned once, then read")
    missing = required - tables.keys()
    if missing:
        raise ValueError(f"missing {', '.join(sorted(missing))}")
    return tables


generator = (lay / "generate.py").read_text()
try:
    tables = generator_tables(generator)
except ValueError as exc:
    sys.exit(f"generate.py: {exc}")

# Edits that change what is drawn but leave the literals alone must be refused (PR #406).
for edit in (
    'CAP.update({"XC5": (18.0, "live", "gnd")})',
    'CAP |= {"XC1": (18.0, "drv_l", "live")}',
    'CAP["XC1"] = (18.0, "drv_l", "live")',
    'del CAP["XC1"]',
    'CAP = {}',
    'if True:\n    CAP = {}',
    'alias = CAP',
    'CAP.items.__self__.update({"XC5": (18.0, "live", "gnd")})',
    'CAP.values.__self__.update({"XC1": (18.0, "drv_l", "live")})',
    'read = CAP.items',
    'globals()["CAP"] = {}',
    'def shrink():\n    global CAP',
    'CAP_UNITS += 1',
):
    try:
        generator_tables(f"{generator}\n{edit}\n")
    except ValueError:
        continue
    fails.append(f"generator table check accepts {edit!r}")

units = tables["CAP_UNITS"]
if type(units) is not int:
    sys.exit("generate.py: CAP_UNITS must be an integer")

# Count each device in the same pass that checks its dimensions and terminals.
seen = set()
for key, prefix in PREFIXES.items():
    if not isinstance(tables[key], dict):
        sys.exit(f"generate.py: {key} must be a dictionary")
    for name, row in tables[key].items():
        if name not in cards or not name.startswith(prefix):
            fails.append(f"{name}: not in netlist with prefix {prefix}")
            continue
        if name in seen:
            fails.append(f"{name}: duplicate generator device")
            continue
        seen.add(name)
        if not isinstance(row, tuple) or not row or type(row[0]) not in (int, float):
            fails.append(f"{name}: invalid generator entry {row!r}")
            continue
        size, nets = row[0], row[1:]
        card = cards[name]
        if key == "PFETS":
            nets += ("vdd33",)  # PMOS sources share the well supply.

        expected_nets = nodes(card) if prefix == "XM" else nodes(card)[:2]
        if nets != expected_nets:
            fails.append(f"{name}: generator nets {nets} vs netlist {expected_nets}")
        if prefix == "XM" and param(card, "W") != size:
            fails.append(f"{name}: generator W={size} vs netlist")
        if prefix == "XR" and param(card, "L") != size:
            fails.append(f"{name}: L mismatch")
        if prefix == "XC":
            if param(card, "W") != size or param(card, "L") != size:
                fails.append(f"{name}: W/L mismatch")
            if param(card, "m") != units or param(card, "MF") != units:
                fails.append(f"{name}: generator draws {units} unit cap(s) vs netlist m/MF")
for name in sorted(cards.keys() - seen):
    fails.append(f"{name} missing from generator table")


def polyres_shapes(path):
    """Point lists (dbu = 1 nm) of every polyres (66/13) boundary in the GDS."""
    data, pos, layer, dtype, shapes = path.read_bytes(), 0, None, None, []
    while pos + 4 <= len(data):
        size, rec = struct.unpack(">HH", data[pos:pos + 4])
        if size < 4:
            break
        body = data[pos + 4:pos + size]
        if rec == 0x0D02:      # LAYER
            layer = struct.unpack(">h", body)[0]
        elif rec == 0x0E02:    # DATATYPE
            dtype = struct.unpack(">h", body)[0]
        elif rec == 0x1003 and (layer, dtype) == (66, 13):    # XY
            xy = struct.unpack(f">{len(body) // 4}i", body)
            shapes.append(list(zip(xy[::2], xy[1::2])))
        elif rec == 0x1100:    # ENDEL
            layer = dtype = None
        pos += size
    return shapes


# Each resistor body must be one straight rectangle of the netlist length: a
# folded body extracts short by one width per fold in Magic (PR #379).
bodies = []
for pts in polyres_shapes(lay / "flag_logic.gds"):
    xs, ys = {x for x, _ in pts}, {y for _, y in pts}
    if len(pts) != 5 or len(xs) != 2 or len(ys) != 2:
        fails.append("resistor body is not a straight rectangle")
        continue
    bodies.append(max(max(xs) - min(xs), max(ys) - min(ys)))
lengths = sorted(round(param(c, "L") * 1000) for n, c in cards.items() if n.startswith("XR"))
if sorted(bodies) != lengths:
    fails.append(f"GDS resistor body lengths {sorted(bodies)} nm vs netlist {lengths} nm")

if len(cards) != 26:
    fails.append(f"netlist has {len(cards)} devices, expected 26")

if fails:
    print("FAIL:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("flag_logic layout guard OK")

# flag_logic layout (sky130A)

Block layout of `design/flag_logic.spice` (`subckt flag_logic`, ports `live_in clr vdd33 gnd live sticky`),
issue #211, part of #30. Layout evidence is from `klt drc` / `klt lvs`; nothing here is a simulated figure.

**Stale since 2026-12-26.** The schematic's level limiter was replaced in #366 (43 devices
against the 25 drawn here, `design/flag_logic.spice` `729503b6…`); the reports below still
describe the netlist they were compared with (`a60ec817…`), and `tests/test_flag_logic_layout.py`
and `tests/test_lvs_reference_fresh.py` carry that divergence as dated, hash-bound allowances.
The redraw is #368.

## Files

| File | What |
| --- | --- |
| `generate.py` | scripted `klayout.db` generator (provenance of the GDS) |
| `flag_logic.gds` | generated GDS, top cell `flag_logic` |
| `drc.report.json` | `klt drc` report, `status: clean` |
| `lvs.json` | `klt lvs` request (inline extraction vs `design/flag_logic.spice`) |
| `lvs.report.json` | `klt lvs` report, `status: match` |

## Reproduce

Run from the repository root. `generate.py` only needs the `klayout` Python module; `klt`'s own interpreter has it
(`uvx --with klayout python layout/flag_logic/generate.py` also works).

```sh
source layout/klt-python.sh
"$KLAYOUT_DB_PY" layout/flag_logic/generate.py
klt stats layout/flag_logic/flag_logic.gds --geometry-digest
python3 -I layout/check_ports.py flag_logic
klt drc layout/flag_logic/flag_logic.gds --deck sky130 --pdk sky130A --top flag_logic \
    --format json -o layout/flag_logic/drc.report.json
klt lvs layout/flag_logic/lvs.json --format json -o layout/flag_logic/lvs.report.json
klt drc --check layout/flag_logic/drc.report.json --rerun
klt lvs --check layout/flag_logic/lvs.report.json --rerun
```

Regeneration with KLayout Python 0.30.13 reproduces the GDS byte for byte.
The geometry digest is `sha256:7d5004213a1a89d86d8af9bb772150600bacf7256563b7c80261f5937e4b3215`.
The reports use klt `0.9.3.dev6644+gf2aba876c11e` and SKY130A open_pdks `f6eeac7d`.

## Structure

- Two device rows around a routing channel: p-channel row on top, n-channel row (plus the resistors) below.
  The 17 channel nets use met1 tracks and met2 stubs. Only the six schematic ports carry met1 pin labels.
  The standalone port check runs `klt extract --top-cell-pins` and compares the SPICE header with the schematic.
- Two separate n-wells with their own n-tap rails: `vdd33` (XM5, XM7, XM9, XM10, XM13, XM14, XM17) and
  `vlim` (XM19, XM21, whose body is tied to `vlim`). A contacted tap midway between the two 24 µm output drivers connects to their rail.
  Its `li1.net` text (67/23) names `vlim` for LVS. Standalone extraction gives this internal node
  an anonymous name. The n-channel row has a `gnd` substrate tap 0.39 µm from active.
- All MOSFETs are single-finger `g5v0d10v5` devices (`hvi` marked) at the netlist W/L, unshared diffusion.
- `XR1`/`XR2` are serpentine xhigh-poly 1.41 µm resistors (12 and 24 runs) with a 1.32 µm fold gap
  and two 0.19 × 2.00 µm licon slots per head. Standalone extraction measures 600 and 1200 µm respectively.
- `XC1` is a 14 × 14 µm met3/`capm` MIM cap; top plate (`vlim`) leaves through met4/via3/met3/via2, bottom plate (`gnd`) on met3.

## Results (klt, sky130 curated deck)

- DRC: `clean`, 0 violations.
- LVS: `match`, 25/25 devices, 17/17 nets, 6/6 pins; `body_verification: verified` (distinct `vlim` vs `vdd33` PMOS bodies);
  `power_connectivity` is `unchecked` (subckt-call reference, power pins take part in the ordinary compare).
  Resistor L/W and MIM area are compared via `options.compare_parameters`; resistor `R` and cap `C` are
  reference placeholders (klt has no sheet data) and are not verified.

## Installed PDK checks

The SKY130A KLayout FEOL, BEOL and off-grid checks produced zero markers.
Magic 8.3.683 also returned zero rule groups in `drc(full)`. To repeat both checks
from the repository root, set `PDK_ROOT` to the directory containing `sky130A/`.

```sh
klayout -b -r "$PDK_ROOT/sky130A/libs.tech/klayout/drc/sky130A_mr.drc" \
    -rd input=layout/flag_logic/flag_logic.gds -rd top_cell=flag_logic \
    -rd feol=true -rd beol=true -rd offgrid=true -rd report=/tmp/flag_logic-drc.lyrdb
python3 -c 'import xml.etree.ElementTree as E; print(len(E.parse("/tmp/flag_logic-drc.lyrdb").getroot().find("items")), "markers")'

magic -dnull -noconsole -rcfile "$PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc" <<'TCL'
gds read layout/flag_logic/flag_logic.gds
load flag_logic
select top cell
drc style drc(full)
drc on
drc check
drc catchup
puts "[llength [drc listall why]] rule groups"
quit -noprompt
TCL
```

## Not done / caveats

- No parasitic extraction or post-layout simulation. The area is large (141.68 × 89.97 µm bounding box) because the two poly resistors are
  1800 µm of 1.41 µm poly; spec row 12 area deferral is untouched.
- Resistor/cap values are verified by geometry only (L, W, area), not by extracted R/C.

## klayout-tools gaps filed

- 2AMLogic/klayout-tools#8605: no folded poly resistor generator.
- 2AMLogic/klayout-tools#8606: no placement/routing path for small mixed blocks of unlike devices with several well domains.

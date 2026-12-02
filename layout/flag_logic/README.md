# flag_logic layout (sky130A)

Block layout of `design/flag_logic.spice` (`subckt flag_logic`, ports `live_in clr vdd33 gnd live sticky`),
issue #211, part of #30. Layout evidence is from `klt drc` / `klt lvs`; nothing here is a simulated figure.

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
"$(head -1 "$(command -v klt)" | cut -c3-)" layout/flag_logic/generate.py
klt stats layout/flag_logic/flag_logic.gds --geometry-digest
klt drc layout/flag_logic/flag_logic.gds --deck sky130 --pdk sky130A --top flag_logic \
    --format json -o layout/flag_logic/drc.report.json
klt lvs layout/flag_logic/lvs.json --format json -o layout/flag_logic/lvs.report.json
klt drc --check layout/flag_logic/drc.report.json --rerun
klt lvs --check layout/flag_logic/lvs.report.json --rerun
```

Geometry digest of the committed GDS (klt 0.9.3.dev6621, sky130A open_pdks f6eeac7d):
`sha256:5f5c45fd2d3da28f74e615702771bfa9e631777f89745bbeec161b7c0ac04e82`.

## Structure

- Two device rows around a routing channel: p-channel row on top, n-channel row (plus the resistors) below.
  One met1 track per net in the channel (17 nets, labelled with netlist names), met2 stubs from every pin.
- Two separate n-wells with their own n-tap rails: `vdd33` (XM5, XM7, XM9, XM10, XM13, XM14, XM17) and
  `vlim` (XM19, XM21, whose body is tied to `vlim`). The n-channel row sits on p-substrate with a `gnd` p-tap rail.
- All MOSFETs are single-finger `g5v0d10v5` devices (`hvi` marked) at the netlist W/L, unshared diffusion.
- `XR1`/`XR2` are serpentine xhigh-poly 1.41 µm resistors (12 and 24 runs) sized so area/W equals the netlist L (600/1200 µm).
- `XC1` is a 14 × 14 µm met3/`capm` MIM cap; top plate (`vlim`) leaves through met4/via3/met3/via2, bottom plate (`gnd`) on met3.

## Results (klt, sky130 curated deck)

- DRC: `clean`, 0 violations.
- LVS: `match`, 25/25 devices, 17/17 nets, 6/6 pins; `body_verification: verified` (distinct `vlim` vs `vdd33` PMOS bodies);
  `power_connectivity` is `unchecked` (subckt-call reference, power pins take part in the ordinary compare).
  Resistor L/W and MIM area are compared via `options.compare_parameters`; resistor `R` and cap `C` are
  reference placeholders (klt has no sheet data) and are not verified.

## Not done / caveats

- No parasitic extraction or post-layout simulation. The area is large (~109 × 89 µm) because the two poly resistors are
  1800 µm of 1.41 µm poly; spec row 12 area deferral is untouched.
- Resistor/cap values are verified by geometry only (L, W, area), not by extracted R/C.

## klayout-tools gaps filed

- 2AMLogic/klayout-tools#8605: no folded poly resistor generator.
- 2AMLogic/klayout-tools#8606: no placement/routing path for small mixed blocks of unlike devices with several well domains.

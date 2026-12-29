# flag_logic layout (sky130A)

Block layout of `design/flag_logic.spice` (`subckt flag_logic`, ports `live_in clr vdd33 gnd live sticky`),
issue #211, part of #30, redrawn for the compensated flag output dividers in #368 (the schematic
change #370 merged). Layout evidence is from `klt drc` / `klt lvs`; nothing here is a simulated figure.

## Files

| File | What |
| --- | --- |
| `generate.py` | scripted `klayout.db` generator (provenance of the GDS) |
| `flag_logic.gds` | generated GDS, top cell `flag_logic` |
| `drc.report.json` | `klt drc` report, `status: clean` |
| `drc.native.report.json` | native `sky130A_mr.drc` report, zero markers, `coverage_unknown` |
| `lvs.json` | `klt lvs` request (inline extraction vs `design/flag_logic.spice`) |
| `lvs.report.json` | `klt lvs` report, `status: match` |

## Reproduce

Run from the repository root with the producer pinned in
[`detector_top/README.md`](../detector_top/README.md#reproduce) active (klt `0.9.3.dev7177+g8ee58cfe8783`,
KLayout Python `0.30.13`). `generate.py` only needs the `klayout` module; `klt`'s own interpreter has it
(`uvx --with klayout python layout/flag_logic/generate.py` also works).

```sh
source layout/klt-python.sh
"$KLAYOUT_DB_PY" layout/flag_logic/generate.py
klt stats layout/flag_logic/flag_logic.gds --geometry-digest
python3 -I layout/check_ports.py flag_logic
klt drc layout/flag_logic/flag_logic.gds --deck sky130 --pdk sky130A --top flag_logic \
    --format json -o layout/flag_logic/drc.report.json
klt lvs layout/flag_logic/lvs.json --format json -o layout/flag_logic/lvs.report.json
layout/drc-native-mr.sh flag_logic
klt drc --check layout/flag_logic/drc.report.json --rerun
klt lvs --check layout/flag_logic/lvs.report.json --rerun
```

Regeneration with KLayout Python 0.30.13 and 0.30.14 reproduces the GDS byte for byte.
The geometry digest is `sha256:445d48a2e3f5fa1d1bd1ee359afba6674bfd7d69ca2f0a9b041a4d29490b1b0f`
and the stream's SHA-256 is `ff535ca2408e2166e8700d03ebef1cc21e223ffe67ebc831e4a5fa916215b92d`.
The reports use klt `0.9.3.dev7177+g8ee58cfe8783` and SKY130A open_pdks `f6eeac7d`; the native report
was run with that klt on standalone KLayout 0.30.12. The reports are bound to the committed netlist
`design/flag_logic.spice` (`23af072f…`).

## Structure

- Two device rows around a routing channel: p-channel row and MIM capacitors on top, n-channel row and the
  resistors below the `gnd` rail. The 15 channel nets use met1 tracks and met2 stubs. Only the six schematic ports carry met1
  pin labels. The standalone port check runs `klt extract --top-cell-pins` and compares the SPICE header with
  the schematic.
- One n-well with its own n-tap rail: `vdd33`, the body and source of all nine p-channel devices (XM5, XM7,
  XM9, XM10, XM13, XM14, XM17 and the two 48 µm output drivers XM19, XM21). The driver pair no longer has a
  separate `vlim` well: the schematic ties their body and source to `vdd33`, so the `li1.net` label the
  previous layout carried is gone. A contacted n-tap column between the two drivers, at depths of 12, 24 and
  36 µm, keeps every point of their diffusion within 15 µm of a tap (the PDK latch-up rule magic's
  `drc(full)` checks); the n-channel row has its `gnd` substrate tap 0.39 µm from active and a contacted
  p-tap column between the two 20 µm drivers XM20 and XM22.
- All MOSFETs are single-finger `g5v0d10v5` devices (`hvi` marked) at the netlist W/L, unshared diffusion.
- `XR1`–`XR4` are straight xhigh-poly 1.41 µm resistors (100, 103, 100 and 103 µm), stacked below the `gnd`
  rail at 2.73 µm pitch with two 0.19 × 2.00 µm licon slots per head. They are deliberately not folded: on a
  serpentine, KLayout counts the folds and Magic 8.3.683 drops one width of length per fold (95.77 and
  98.77 µm on the four-run layout first proposed in PR #379), so no serpentine length satisfies both LVS
  flows. The left heads are staggered by 0.6 µm so that each met2 riser has its own x.
- `XC1`–`XC4` are `m=2` on the schematic (the symbol's `m` repeats `MF`), so each is two unit caps in
  parallel: `XC1`/`XC3` two 18.8 × 18.8 µm plates, `XC2`/`XC4` two 18 × 18 µm plates, eight units in a
  two-row, four-column array. Top plate leaves through met4/via3/met3/via2, bottom plate on met3; the
  upper row's met2 stubs pass under the lower row's plates.
- A stub from a bottom-row pin and one from a top-row pin may share an x when the lower stub ends below
  the upper one's track; `generate.py` searches the top-row shift for a conflict-free placement (90 nm on
  this netlist).

## Results (klt, sky130 curated deck)

- DRC: `clean`, 0 violations over the 100 rules the deck models (53 skipped on absent layers).
- LVS: `match`, 0 errors, 30/30 devices (18 MOSFETs, 4 resistors, 8 capacitor units), 15/15 nets, 6/6 pins;
  `body_verification: verified` (18 inspected, every p-channel body on `vdd33`); `power_connectivity` is
  `unchecked` (subckt-call reference, power pins take part in the ordinary compare).
  Resistor L/W and MIM area are compared via `options.compare_parameters`; resistor `R` and cap `C` are
  reference placeholders (klt has no sheet data) and are not verified. The eight `mismatches[]` entries are
  all `severity: warning` disclosures of those limits.
- Native `sky130A_mr.drc` (FEOL, BEOL, off-grid): zero markers, status `coverage_unknown`.

## Installed PDK checks

Magic 8.3.683 returned zero rule groups in `drc(full)`, which includes the latch-up tap-distance rules
(`LU.2`, `LU.3`). The full `sky130A.lydrc` gives 8 `m3.3ab` and 8 `m4.5ab`, one per MIM unit: the same
per-capacitor finding the previous one-capacitor layout produced (1 + 1), not committed. To repeat the
checks from the repository root, set `PDK_ROOT` to the directory containing `sky130A/`.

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

Magic device extraction with Netgen (`sky130A_setup.tcl`) matches `design/flag_logic.spice` uniquely with no
property errors. To repeat it, load the GDS as above, then `select top cell`, `port makeall`, `extract all`,
`ext2spice lvs`, `ext2spice -o extracted.spice`, and compare with `netgen -batch lvs`.

## Not done / caveats

- No parasitic extraction or post-layout simulation. The bounding box is 116.47 × 94.89 µm (x −1.84 … 114.63,
  y −33.585 … 61.3), against 141.68 × 89.97 µm before the redraw; spec row 12 area deferral is untouched.
- Resistor/cap values are verified by geometry only (L, W, area), not by extracted R/C.

## klayout-tools gaps filed

- 2AMLogic/klayout-tools#8605: no folded poly resistor generator.
- 2AMLogic/klayout-tools#8606: no placement/routing path for small mixed blocks of unlike devices with several well domains.

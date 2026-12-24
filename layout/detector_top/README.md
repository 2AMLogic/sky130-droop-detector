# detector_top layout (sky130A)

Top-level assembly of the four verified block layouts into `detector_top`, the cell
`design/detector_top.spice` describes (`.subckt detector_top vmon s0 s1 clr vdd33 gnd live
sticky`), issue #214, the last layout deliverable of #30. Layout evidence is from
`klt drc` / `klt lvs` / `klt extract`; nothing here is a simulated figure. The stream sits
at `layout/detector_top.gds` (not in this directory) because the shared block check
discovers `layout/*/*.gds` and would otherwise read the assembly as a block.

## Files

| File | What |
| --- | --- |
| `compose.json` | the `klt gen-compose` request: the four existing cells, their placement, connectivity, routing planes and waypoints, and the six signal-port labels (provenance of the GDS) |
| `build.sh` | Rebuilds the assembly, records stats, cells and economy, and replays curated DRC and LVS. It stops at `klt lvs` (exit 3) while the comparator's input pair is W=4 in layout and W=16 in the netlist. |
| `refine.py` | drops the router's three inter-block net labels so the top cell's label set is exactly the eight ports (run under klt's own Python) |
| `compose.report.json` | `klt gen-compose` response: per-block placement, derived ports (with the `flag_in` landing search), per-net routes |
| `lvs.json` / `lvs.report.json` | `klt lvs` request (inline extraction vs `design/detector_top.spice`) and report, `status: mismatch` since the 2026-12-24 re-run (see Results) |
| `drc.report.json` | `klt drc --deck sky130 --pdk sky130A --top detector_top`, `status: clean` |
| `drc.native.report.json` | Native `sky130A_mr.drc` run on the same GDS: zero markers, status `coverage_unknown`. |
| `measure_area.py` | Remeasures the DR-003 table from the GDS. Pass `--check` to check the table and stats report. |
| `economy.report.json` | Plan-view utilization, whitespace and edge margins from `klt economy`. |
| `stats.report.json` / `cells.report.json` | `klt stats --geometry-digest` and `klt cells` on the committed stream (bounding box, digest, cell hierarchy) |

`composed.generated.gds` (what `klt gen-compose` writes before `refine.py`) is regenerated
and git-ignored.

## Reproduce

Use sky130A from open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
In an active Python virtual environment, install the producer used for this assembly.
This revision fixes strict LVS replay when KLayout renumbers anonymous devices.
[LVS replay fix](https://github.com/2AMLogic/klayout-tools/pull/8739)

```sh
python -m pip install 'klayout==0.30.13' \
    'klayout-tools @ git+https://github.com/2AMLogic/klayout-tools@8ee58cfe8783dd9ee7ce420bf71eff6dc13d6575'
```

Run the rebuild and checks from the repository root with that environment active.

```sh
layout/detector_top/build.sh
python3 -I layout/detector_top/measure_area.py --check  # requires klayout.db
python3 -I layout/check_ports.py                     # the four blocks, unchanged
python3 -I layout/test_refine.py                     # both refiners on synthetic streams
klt extract layout/detector_top.gds --deck sky130 --top detector_top --top-cell-pins \
    -o /tmp/detector_top-extracted.spice             # eight pins, see below
```

Until the comparator input pair is redrawn, `build.sh` stops at its `klt lvs` step
(exit 3, a mismatch). The committed `lvs.report.json` is that step run on its own from
the repository root with the same environment:
`klt lvs layout/detector_top/lvs.json --format json -o layout/detector_top/lvs.report.json`.

The committed GDS reproduced byte for byte in a separate checkout on that toolchain.
The compose and curated DRC reports also record local PDK installation metadata.
Geometry digest
(`klt stats --geometry-digest`):
`sha256:ae7eb8c5c478c55bad6b501db207faf4de9e53782773b564bb71d4b6ba986a1b`;
SHA-256 of the stream: `db4e5437b3cb501a601d64083af23930eadee439f7dc6a31f949e2c519cda900`.
Bounding box x 1.35 … 196.44 µm, y 0 … 144.57 µm (195.09 × 144.57 µm); see
[DR-003](../../spec/decision-records/DR-003-detector-area.md) for the spec row 12 figure.

## What is drawn

One instance of each block, placed by `klt gen-compose` under its schematic name
(`placed_cell_name`), hierarchy intact (54 cells):

| block | placed at (µm) | footprint (µm) |
| --- | --- | --- |
| `threshold_ref` | (4, 0) | 114.21 × 51.59 |
| `glitch_filter` | (4, 54.6), above the reference | 44.745 × 16.435 |
| `comparator` | (4, 72.5), above the filter | 47.76 × 72.04 |
| `flag_logic` | (54.76, 54.6), right of the column | 141.68 × 89.97 |

Ports are read from each block's own pin labels (`ports_from_labels`), so no coordinate is
hand-declared except three in `flag_logic`, whose pin labels sit 0.05 µm off the centre of
the via1 the block already draws under them: declaring those ports at the cut centres keeps
the router's cut coincident with the block's instead of merging into a 0.2 µm via. `vref`
stays inside `threshold_ref` and unconnected at the top, as in the schematic.

Routing (`klt gen-compose` connectivity, one plane per net):

| net | plane | width | route (µm, composed frame) | length |
| --- | --- | --- | --- | --- |
| `vth` `Xref.vth → Xcmp.vth` | met3 | 0.30 | exits the reference left, runs outside the blocks at x = 1.5, enters the comparator at y = 88.14 | 106.5 |
| `flag` `Xcmp.flag → Xfilt.flag_in` | met3 | 0.30 | leaves the comparator's pin column east at y = 91.34, drops at x = 29.2 into the filter | 42.2 |
| `flag_f` `Xfilt.flag_f → Xlogic.live_in` | met3 | 0.30 | through the 3 µm channel between the column and `flag_logic` at x = 52.9 | 63.9 |
| `vdd33` (4 pins) | met3 | 0.50 | spanning tree: comparator → filter, filter → reference, comparator → flag_logic (in from above `logic.vdd33`, clearing the `gnd` ladder) | 144.3 |
| `gnd` (4 pins) | met3's neighbour met4 | 0.50 | comparator → filter, filter → reference (outside the blocks at x = 2), comparator → flag_logic | 146.1 |

Every leg ends in a via ladder down to the pin's own metal (li1 → met1 → met2 → met3, one
more hop for met4). The comparator's five pins share one column within 6 µm, and the routes
to `flag_logic` cross in any single-plane solution, so the two supplies are split across
met3 and met4 and each leg carries explicit waypoints; `compose.report.json` records every
leg `routed` and `landed_on_block: true`.

`flag_in` is the one port routed with the landing search (`access`, #2927): its label sits
under the filter's own `rc` met1 track, and a ladder centred on the label merges with it
(see "Upstream `klayout-tools` references"). The search lands the ladder 0.46 µm below the
label, where the met1 pad clears the track.

Labels: `refine.py` removes the router's `vth`, `flag` and `flag_f` labels, which
`klt extract --top-cell-pins` would otherwise promote to top-level ports. What remains is
the port list and nothing else: `vmon`, `s0`, `s1`, `clr`, `live`, `sticky` on the block pin
they name (met1 pin labels), `vdd33` and `gnd` on their trunks (the router's met3/met4 pin
labels). `klt extract` reads `.SUBCKT detector_top clr gnd live s0 s1 sticky vdd33 vmon`:
eight pins, the schematic's port set.

## Results (klt, sky130 curated deck)

- **DRC**: `clean`, 0 violations over the 100 rules the deck models (53 skipped on absent
  layers). `klt drc --check drc.report.json --rerun` exits 0 (`match`).
  The deck reads the high-voltage marker for one DRC rule, `nwell.enclosed.hvi.1`.
  Other checks inside hvi use general-case thresholds.
  [T1 item 3](../../README.md#t1-evidence) cites this report and lists its coverage limits.
- **LVS**: `mismatch`, 8 errors, against the committed `design/detector_top.spice`
  (re-run 2026-12-24 with the producer above); 64/66 devices, 33/39 nets, 8/8 pins;
  `body_verification: verified` (54 inspected, 0 findings); `power_connectivity:
  unchecked`, the `subckt-call` form's recorded reason (its power pins take part in the
  ordinary compare). `klt lvs --check lvs.report.json --rerun` exits 0 and prints
  `status: match`, which there means the rerun reproduces the recorded `mismatch`.
  Two errors are the comparator input pair that this netlist inlines: `CMP_3`/`CMP_4`
  (`XM3`/`XM4`) are drawn at `W=4` in `layout/comparator` and the netlist says `W=16`
  (#167). The other six follow from it: the anchored pins `GND` and `VMON` and the
  nets `CMP_TL`, `CMP_D1`, `CMP_O1` and `VTH` could not be paired around the
  mismatched devices. T1 items 4 and 11 grade `unmet` on this report until the pair
  is redrawn (#344); `tests/test_detector_top_layout.py` carries the mismatch as a
  dated exception bound to the GDS and netlist hashes.
  The request is the union of the four blocks' strictness: `anchor_top_level_pins`,
  `strict_top_level_pin_count`, `combine_devices`, `compare_mos_flavour`, resistor L/W and
  MIM A/P compared at a 0.04 % tolerance, plus `flatten_reference` because the schematic
  nests four subcircuits and `klt extract` is flat. Nothing is ignored, waived or hinted.
  The 23 `mismatches[]` entries are the 8 errors and the same 15 `severity: warning`
  disclosures the block reports carry: the reference's five circuits flattened into one,
  three threshold-reference resistor lengths within tolerance (largest 2 nm), placeholder
  R and C values, base-class notes and the eight anchored pins.
- **Native DRC.** From the repository root, `layout/drc-native-mr.sh detector_top`
  runs the installed `sky130A_mr.drc` with FEOL, BEOL and off-grid checks under
  standalone KLayout 0.30.12. It exits 4 (`coverage_unknown`) and records zero
  markers. The pre-fix stream from `9b1d50e` (SHA-256 `2c5b9f21…`) under the
  same command recorded one `capm.2b_a` capacitor spacing marker in
  `glitch_filter`, 0.825 µm against the deck's 1.2 µm minimum; that block's
  `refine.py` now lifts the via ladder clear of the plate (#280). The
  `coverage_unknown` status is the deck's: klt cannot establish which native
  rules executed, so the zero describes only this deck with these options.
  Replay with
  `klt drc --check layout/detector_top/drc.native.report.json --rerun` returns
  `match` (exit 0) for that verdict.

## Not done / caveats

- The eight ports are labels on the block pins and supply trunks, not pad-ring or die-edge
  terminals; no pad frame is in scope.
- No parasitic extraction or post-layout simulation (#36 owns PEX); the inter-block
  routing's RC is unmodelled here.
- DR-003 measures the first assembly's drawn extents. Legal placement requires
  additional checks for spacing to neighbours, guard rings and keepouts.

## `klayout-tools` gaps filed

- The stats report omits the raw input hash and producer versions. [klayout-tools#8844](https://github.com/2AMLogic/klayout-tools/issues/8844)
- The original router accepted a via ladder whose intermediate pad shorted to another
  net inside the port's own block. The pinned producer rejects that landing. The
  assembly's explicit `access` search places the pad clear of the filter's `rc` track.
  [Routing reproducer](https://github.com/2AMLogic/klayout-tools/issues/8716)

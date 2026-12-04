# `glitch_filter` layout

Layout of `design/glitch_filter.spice` (`.subckt glitch_filter flag_in vdd33 gnd
flag_f`): the six-device RC glitch filter, generated and routed by
`klt layout-plan execute`, with real bulk ties, a label set that is exactly
the subckt's port list, and committed DRC / LVS reports.

**Status (2026-12-02):** `klt drc --deck sky130` (curated deck) `clean`;
`klt lvs` `match` with MOS flavour, resistor L/W and capacitor A/P compared
and all four bodies verified; `klt drc --check --rerun` and
`klt lvs --check --rerun` both exit 0. The PDK's own `sky130A.lydrc` reports
zero markers on the refined GDS. Its status is `coverage_unknown` (exit 4).
Generated with `klt`
`0.9.3.dev6644+gf2aba876c11e` (`klayout.db` 0.30.13) on `sky130A` open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; every figure below is
**extracted** from the GDS with `klt extract --deck sky130` (nominal deck
values), not simulated or measured.

## Files

| file | what it is |
| --- | --- |
| `layout_plan.json` | the `klt.layout_plan.request/1` that places and routes the block (`REPROBE.md` explains every hand-set field) |
| `build.sh` | Executes the plan, refines the capacitor landing and labels, and records curated DRC and strict LVS. Exit 0 means DRC clean and LVS match. |
| `refine.py` | Extends the met3 bottom plate to enclose the via pad and sets the top-level labels to the four subckt ports. |
| `glitch_filter.gds` | Top cell `glitch_filter`, 17 cells, dbu 1 nm, SHA-256 `3116bb0b2a3b79f6c0b92837e061362405f52c8e85d66261483546bd7ec4b598` |
| `layout_plan.report.json` | `klt layout-plan execute` response: resolved params, offsets, routed nets, derivation notices |
| `drc.report.json` | `klt drc --deck sky130 --pdk sky130A --top glitch_filter --format json` report |
| `lvs.json` / `lvs.report.json` | `klt lvs` request and report against `design/glitch_filter.spice` |
| `drc-native.sh` / `drc.native.report.json` | the PDK-native `sky130A.lydrc` run (extra evidence, needs the PDK install and a standalone `klayout`) |
| `layout_plan.reprobe.json` / `.reprobe.report.json` / `reprobe.sh` / `REPROBE.md` | the out-of-the-box re-probe issue #210 asked for, with its record |

`glitch_filter.generated.gds` (klt's output before `refine.py`) and
`reprobe.generated.gds` are regenerated and git-ignored.

## Build and verify

```sh
layout/glitch_filter/build.sh        # klt with its Python and a discoverable sky130A
layout/glitch_filter/reprobe.sh      # the re-probe; exit 3 is the measurement
klt drc --check layout/glitch_filter/drc.report.json --rerun
klt lvs --check layout/glitch_filter/lvs.report.json --rerun
python3 -I layout/check_ports.py glitch_filter  # GDS ports match the schematic
python3 -I layout/test_refine.py                 # refine.py on synthetic streams (needs klayout.db)
```

For the layout plan and curated DRC, the pinned klt recognises a PDK root
containing `sky130A/libs.tech/`. The directory can be empty. Run this from
the repository root to reproduce the GDS without installing the PDK decks.

```sh
pdk_root=$(mktemp -d)
mkdir -p "$pdk_root/sky130A/libs.tech"
PDK_ROOT="$pdk_root" layout/glitch_filter/build.sh
```

Two consecutive builds with the recorded tools and the same PDK installation
produced identical GDS, plan, curated DRC and LVS report bytes. The minimal
directory reproduced the GDS and LVS report bytes too. Its plan reports a
null PDK version, and curated DRC records the selected PDK source and install
metadata. Even with the same open_pdks revision, `provenance.pdk.install.synced`
can differ between hosts. Compare the GDS geometry digest
(`sha256:c9ce7f8a189c0e0ed0f047ae5c8a05d973adbd9a024e416ba412c91d3a4e6092`)
and replay the reports to verify the verdicts.

## What is drawn

Bounding box (-0.245, -0.425) to (44.5, 16.01) um, 44.7 x 16.4 um; the
capacitor's 10.245 x 10 um bottom plate sets the height, the tie-ring row sits
above it. Row 1 left to right: `c1`, `r1`, `p1`, `n2`, `p3`, `n4` at 3 um
spacing; row 2: `vdd_ring`, `gnd_ring`.

| netlist device | group / generator | drawn as | extracted |
| --- | --- | --- | --- |
| `XR1 rc flag_in gnd res_xhigh_po_1p41 L=3` | `r1` `res_array`, flavour `xhigh` derived from `RES_XHIGH_PO` | W 1.41 um x L 3.0 um | `res_xhigh_po`, L 3.0, W 1.41, 4255 ohm (deck nominal), A on `rc`, B on `flag_in`, W on `gnd` |
| `XC1 rc gnd cap_mim_m3_1 W=9 L=9` | `c1` `cap_array`, `plate_w_um`/`plate_h_um` 9.0 (hand-set, #8615) | 9 x 9 um top plate over met3 | `sky130_fd_pr__model__cap_mim`, A 81 um², P 36 um, 168.84 fF (deck nominal), bottom plate on `rc`, top on `gnd` |
| `XM1 rcb rc vdd33 vdd33 pfet_g5v0d10v5 W=2 L=0.5` | `p1` `mos_array` 1x1, `voltage_flavor: hvi` (hand-set, #8614), `add_guard_ring: true` | W 2.0 x L 0.5 um in its own n-well ring | `pfet` (hvi), L 0.5, W 2.0, S `vdd33`, D `rcb`, G `rc`, B `vdd33` |
| `XM2 rcb rc gnd gnd nfet_g5v0d10v5 W=1 L=0.5` | `n2` `mos_array` 1x1, `voltage_flavor: hvi` | W 1.0 x L 0.5 um in the substrate | `nfet` (hvi), S `gnd`, D `rcb`, G `rc`, B `gnd` |
| `XM3 flag_f rcb vdd33 vdd33 pfet_g5v0d10v5 W=2 L=0.5` | `p3`, as `p1` | | S `vdd33`, D `flag_f`, G `rcb`, B `vdd33` |
| `XM4 flag_f rcb gnd gnd nfet_g5v0d10v5 W=1 L=0.5` | `n4`, as `n2` | | S `gnd`, D `flag_f`, G `rcb`, B `gnd` |

Bulk ties (sky130 arrays draw no taps of their own, klayout-tools #5546):
each pfet group's own guard ring contacts its n-well and is routed to
`vdd33` through its `TAP_N` port; `vdd_ring` is a `guard_ring` on `vdd33`
(well tie); `gnd_ring` is a `guard_ring` on `gnd` with `add_well: false`
(substrate tie), which is what puts the nfet bodies and the resistor's `W`
terminal on `gnd` rather than the deck's synthesized `vsubs`. `klt lvs`
inspects all four bodies against the schematic nets: `verified`, 0 findings.

Routing: li1/met1 backbone with the router's automatic plane climb; the
`vdd33` label lands on met2 (69/5), `gnd` and `flag_f` on met1 (68/5),
`flag_in` on li1 (67/5). Route lengths (plan report): `flag_f` 7.6 um,
`rc` 40.6 um, `rcb` 24.7 um, `vdd33` 53.9 um, `gnd` 97.2 um.

Labels: `refine.py` renames the four port labels klt writes in the digest's
upper-cased spelling and removes the two internal-node labels (`RC`, `RCB`),
so `klt lvs` sees pins 4 / 4 / 4 and no `layout_only_pins`. `klt diff` between
the generated and refined streams shows top-level text changes on 67/5, 68/5
and 69/5, and one met3 rectangle (70/20) in `c1_0__core`.

## Evidence of record

### DRC, curated deck (`drc.report.json`)

```sh
klt drc --deck sky130 --pdk sky130A --top glitch_filter --format json -o drc.report.json glitch_filter.gds
```

`status: "clean"`, `violation_count: 0`, 100 rules checked on 21 layers
(`coverage.rules_checked`; 53 rules skipped because their layers are absent
from the stream, `coverage.rules_skipped`). No waivers file. `klt drc
--check drc.report.json --rerun` exits 0 (`status: match`) from the repo root
and from this directory.

### LVS (`lvs.report.json`)

```sh
klt lvs lvs.json --format json -o lvs.report.json
```

Reference: `design/glitch_filter.spice`, `form: "subckt-call"`, `deck:
"sky130"`, top `glitch_filter`. Options, all of which make the compare
stricter than the default: `compare_mos_flavour` (layout MOS are
`nfet__hvi` / `pfet__hvi`, the schematic's `*_g5v0d10v5`), `compare_parameters`
(`res_xhigh_po` L/W, `sky130_fd_pr__model__cap_mim` A/P; MOS L/W are compared
by default), `anchor_top_level_pins` (the four port names are asserted to be
the same node on both sides). Nothing is ignored, waived or reconciled
(`ignore_mos_bulk` is false; no `hints`).

Result: `status: "match"`, `error_count: 0`; nets 6 / 6 matched, devices
6 / 6 matched, pins 4 / 4 matched; `body_verification.status: "verified"`
(4 inspected, 0 findings); `power_connectivity.status: "unchecked"`, with
the recorded reason that a `subckt-call` reference carries its own power
pins, which take part in the ordinary compare (the check exists for the
signal-only `gate-level-verilog` form). The 9 `mismatches[]` entries are all
`severity: "warning"` disclosures: 1 `device.geometry_not_compared` (the
resistor's secondary A/P), 2 `device.parameter_excluded` (R and C values,
which the `subckt-call` reference carries as placeholders), 2
`device.placeholder_value`, 3 `topology` (base `nfet`/`pfet`/`pnp` classes
hold no devices once flavour is compared) and 1
`topology.top_level_pins_anchored`. `klt lvs --check lvs.report.json
--rerun` exits 0 (`mode: "rerun"`, `drift: []`).

The committed netlist is the schematic's:
`klt netlist design/glitch_filter.sch -o design/glitch_filter.spice --block
--check --pdk sky130A --rcfile design/xschemrc` reports `status: match`.

### PDK-native deck (`drc.native.report.json`)

```sh
layout/glitch_filter/drc-native.sh      # klt drc --engine klayout --pdk sky130A
```

This check requires an installed `sky130A.lydrc` and standalone KLayout.
The router centres its 0.49 um via pad on the left edge of the capacitor's
`C0_BOT` plate. On the original GDS, the exposed half-pad produced one
`m3.3ab` marker (exit 3). In `c1_0__core`, `refine.py` extends the left edge
of the met3 rectangle from 0 to −0.245 um to enclose the pad. The 9 x 9 um
marker on 89/44 still defines the extracted 81 um² area and 36 um perimeter.

On the refined GDS the same deck reports **zero markers**. klt returns
`coverage_unknown` (exit 4) because it cannot establish which native rules
executed. The report records standalone KLayout 0.30.12 and Python module
0.30.13. Replay with `klt drc --check drc.native.report.json --rerun`
returns `match` (exit 0). Native deck logs include runtime-dependent timing
and memory use.

The PDK's `sky130.lvs` runset (`klt lvs --engine klayout-runset`, with
`convert_subckts=true` and `scale=true`) recognises the layout's devices as
`*_g5v0d10v5`, `res_xhigh_po_1p41` and the 81 um² capacitor, but does not
convert the reference's `sky130_fd_pr__cap_mim_m3_1` call, so it reports the
capacitor unmatched; it is not used as evidence.

## Upstream `klayout-tools` references

| issue | state after this work |
| --- | --- |
| [#8597](https://github.com/2AMLogic/klayout-tools/issues/8597) resistor flavour substitution | closed earlier; confirmed resolved on this `klt` (comment) |
| [#8596](https://github.com/2AMLogic/klayout-tools/issues/8596) block leaves nets unrouted by default | closed earlier; updated with this `klt`'s out-of-the-box and routed results (comment) |
| [#8613](https://github.com/2AMLogic/klayout-tools/issues/8613) `rows[].spacing_um` defaults to 0 um | filed |
| [#8614](https://github.com/2AMLogic/klayout-tools/issues/8614) `voltage_flavor` not derived for `*_g5v0d10v5` | filed |
| [#8615](https://github.com/2AMLogic/klayout-tools/issues/8615) `cap_array` gets no netlist-derived plate size | filed |
| [#8616](https://github.com/2AMLogic/klayout-tools/issues/8616) `C0_BOT` via-drop pad vs native `m3.3ab`; curated deck lacks wide-metal spacing | filed |
| [#8617](https://github.com/2AMLogic/klayout-tools/issues/8617) upper-cased port labels, internal-net labels, `pins[].labelled` | filed |

## Notes for the next step

- Drawn source/drain areas are larger than the schematic's `AD`/`AS`
  (`pfet` 0.84 um² / 4.84 um per side vs 0.58 / 4.58; `nfet` 0.42 um² / 2.84
  um vs 0.29 / 2.58). LVS compares them as secondary parameters only; the
  post-layout (PEX) re-verification owns the electrical effect.
- The block is a stand-alone cell: its taps and rings are its own, and
  `detector_top` (a later child of #30) decides what it reuses when
  assembling the four blocks.

# comparator layout (sky130A)

**This layout predates the committed schematic.** #90 lengthened `XM8` from L = 0.5 to 1.0 µm
([DR-008](../../spec/decision-records/DR-008-threshold-reference-output-branch.md)); the GDS and the
LVS report here describe `comparator.spice` `50c84800…`, with `XM8` at 0.5 µm. #399 redraws it.

Block layout of `design/comparator.spice` (`subckt comparator`, ports `vmon vth vdd33 gnd flag`),
issue #213, part of #30. Layout evidence is from `klt drc` / `klt lvs` / `klt extract`; nothing here is a simulated figure.

## Files

| File | What |
| --- | --- |
| `generate.py` | parameterized `klt gen` + `klayout.db` generator (provenance of the GDS) |
| `comparator.gds` | generated GDS, top cell `comparator` |
| `drc.report.json` | `klt drc` report (`--deck sky130 --pdk sky130A --top comparator`), `status: clean` |
| `lvs.json` | `klt lvs` request (inline extraction vs `design/comparator.spice`) |
| `lvs.report.json` | `klt lvs` report, `status: match` (regenerated 2026-12-24 with the pair at W=16; see Results) |
| `extract.report.json` | `klt extract` census (`--deck sky130 --top comparator --no-netlist`), `status: extracted`; source of the extract-hygiene counts (Results) |

## Reproduce

Run from the repository root. `generate.py` invokes `klt gen` on `PATH` and uses the `klayout` Python module
(`klt`'s own interpreter provides it; `uvx --with klayout python layout/comparator/generate.py` also works when `klt` is on `PATH`).

```sh
source layout/klt-python.sh
"$KLAYOUT_DB_PY" layout/comparator/generate.py
klt stats layout/comparator/comparator.gds --geometry-digest
python3 -I layout/check_ports.py comparator
klt drc layout/comparator/comparator.gds --deck sky130 --pdk sky130A --top comparator \
    --format json -o layout/comparator/drc.report.json
klt lvs layout/comparator/lvs.json --format json -o layout/comparator/lvs.report.json
klt extract layout/comparator/comparator.gds --deck sky130 --top comparator --no-netlist \
    --format json > layout/comparator/extract.report.json
klt drc --check layout/comparator/drc.report.json --rerun
klt lvs --check layout/comparator/lvs.report.json --rerun
klt extract --check layout/comparator/extract.report.json --rerun
```

The extract report is taken from stdout because `--no-netlist` (which keeps a `comparator.spice` out of the tree) refuses
`-o`. Leave `--pdk` off it: with `--pdk`, `--check --rerun` reports `drifted` on an unchanged report
(2AMLogic/klayout-tools#10892).

Geometry digest of the committed GDS (`klt 0.9.3.dev6657+g1383e8136faf`, `sky130A` open_pdks `f6eeac7d`):
`sha256:bd92bc3d0225ca18f88aaf591db770085621ee08c30661f40ff4514050c43b81` (bbox `47.76 x 84.04 µm`).

## Structure & Matching

Every active sub-block is generated via `klt gen` with sky130A thick-oxide `hvi` markers (`voltage_flavor: "hvi"`,
extracting as `g5v0d10v5`) and full substrate/n-well tap guard rings (`add_guard_ring: true`):

- **NMOS differential input pair (`XM3`/`XM4`, `W=16 L=0.5`, matching `design/comparator.spice`; redrawn
  from W=4 in #344)** — `xm34_diff`: `klt gen mos_array` 2×2 common-centroid
  cross-quad (`unit W=8.0 L=0.5`, `splits=2`) with 4 flanking dummy units (`D0`–`D3`) tied (`S`/`D`/`G`) to `gnd` and a
  full p-tap guard ring tied to `gnd`.
- **PMOS active-mirror load (`XM5`/`XM6`, `W=2 L=0.5`)** — `xm56_load`: `klt gen mos_array` 2×2 common-centroid
  cross-quad (`unit W=1.0 L=0.5`, `splits=2`) with 4 flanking dummy units (`D0`–`D3`) tied (`S`/`D`/`G`) to `vdd33` and
  a full n-well + n-tap guard ring tied to `vdd33`.
- **1:6 NMOS tail current mirror (`XM1`/`XM2`, `W=2 L=1`, `m=1`/`m=6`)** — `xm12_tail`: `klt gen mos_array` 1×7
  centroid-symmetric row (`D0 | XM2×3 | XM1 | XM2×3 | D1`) with 2 flanking dummy units tied to `gnd` and a full p-tap
  guard ring tied to `gnd`.
- **Output inverter stages (`XM7`–`XM10`)** — `xm79_pbuf` (`XM7`/`XM9` PMOS `W=4 L=0.5` in `vdd33` n-well + n-tap ring),
  `xm8_nbuf` (`XM8` NMOS `W=0.5 L=0.5` with p-tap ring), and `xm10_nbuf` (`XM10` NMOS `W=2 L=0.5` with p-tap ring).
- **Bias resistor (`XR1`, `sky130_fd_pr__res_xhigh_po_1p41`, `L=600`)** — `xr1_bias`: `klt gen res_array`
  (`flavor: "xhigh"`, 15 series-folded 40 µm × 1.41 µm segments, `series: true`), combined in LVS via
  `options.combine_devices: true`.
- **Routing** uses ten horizontal `met1` tracks in the central channel. Only the five block ports (`vmon`, `vth`,
  `vdd33`, `gnd`, `flag`) carry `met1.pin` labels. The other tracks route the internal nets `tl`, `nb`, `d1`, `o1`,
  and `n2`. Vertical `met2` trunks connect the subcell pins, and local `met1` sub-channels (`SUB_BOT` below
  `xm34_diff`, `SUB_TOP` above `xm56_load`) serve the opposite-side cross-quad rows.

### Parameterized Sizing (#167 / #168 Readiness)

All device dimensions (`--diff-w`, `--diff-l`, `--diff-splits`, `--load-w`, `--load-l`, `--load-splits`, `--tail-w`,
`--tail-l`, `--tail-mult`, `--res-l`, `--res-w`, `--res-segments`) are parameterized in `ComparatorSizing` and exposed
as CLI flags on `generate.py`. Placement and routing are derived dynamically from `klt gen` bboxes and ports so resizing
`XM3`/`XM4` or mirror ratios regenerates cleanly without manual coordinate edits. The defaults mirror
`design/comparator.spice` (`diff_w_um` is 16.0 since #344), so a bare run regenerates the committed stream.

## Results (`klt`, `sky130` curated deck)

- **DRC**: `clean`, 0 violations across all 69 active rules (`klt drc --check layout/comparator/drc.report.json --rerun`
  exits 0).
- **LVS**: `match`, 0 errors, 11/11 devices (6 `nfet__hvi`, 4 `pfet__hvi`, 1 `res_xhigh_po`), 10/10 nets, 5/5 pins
  (`vmon`, `vth`, `vdd33`, `gnd`, `flag`), against the committed `design/comparator.spice` (regenerated
  2026-12-24 with klt `0.9.3.dev6657+g1383e8136faf`, KLayout 0.30.13, the report's recorded
  producer, after the pair was redrawn at W=16). The 7 `mismatches[]` entries are all
  `severity: warning` disclosures: the resistor's secondary A and P parameters, `R` excluded
  from the compare and its placeholder value, three base-class notes and the five anchored pins.
  `compare_mos_flavour: true`, `combine_devices: true`,
  `body_verification: verified`, `power_connectivity: unchecked` (subckt-call reference carries explicit `vdd33`/`gnd`
  pins that participate in the ordinary compare); `klt lvs --check layout/comparator/lvs.report.json --rerun`
  exits 0 (`match`).
- **Extract hygiene** (`extract.report.json`, from `klt extract layout/comparator/comparator.gds --deck sky130 --top
  comparator --no-netlist --format json` with klt `0.10.11.dev996+gb83f9a0a2bd5`, KLayout 0.30.14, a newer klt than the
  LVS report's; `klt extract --check layout/comparator/extract.report.json --rerun` exits 0 (`match`)): 10 dummy MOSFETs
  cleanly dropped via the deck's dummy marker (`dummy_devices_dropped`, the 4 + 4 + 2 flanking units of `xm34_diff`,
  `xm56_load` and `xm12_tail`), 0 unbiased PMOS bodies (`unbiased_pmos_body_nets` is empty), 0 single-terminal nets
  (`single_terminal_nets` is empty), 0 dead metal shapes (`dead_metal_summary`: 0 `clusters`, 0 `shapes`). The report's one
  `warnings[]` entry is the same layer 95/20 `ignored_layers` disclosure `lvs.report.json` carries. These four counts are
  not in `lvs.report.json`; `klt extract` is their producer.

## Not done / caveats

- No parasitic extraction or post-layout simulation.
- Curated `sky130` DRC deck only (same deck as sibling block layouts; `hvi` medium-voltage DRC rules beyond
  `nwell.enclosed.hvi.1` are noted in `drc.report.json`'s `voltage_domain_warnings`).
- Resistor value is verified by geometry (`L=600`, `W=1.41`) via `options.compare_parameters`; `R` is a subckt-call
  reference placeholder and is not compared.
- Spec row 12 area deferral and T1 item 2 manifest signoff remain out of scope.

## `klayout-tools` gaps filed

- `2AMLogic/klayout-tools#8609`: `gen diff_pair` lacks `dummy` / `dummy_ports` parameters (unlike `mos_array` and
  `bjt_array`), so cross-quads needing flanking dummy columns must use `mos_array` instead of `diff_pair`.
- `2AMLogic/klayout-tools#8610`: `gen diff_pair` with `strap_splits=true` rejects unit widths `w_um < 2.35` on sky130,
  preventing in-cell split strapping for `W=2 µm` / `W=1 µm` cross-quad unit devices.

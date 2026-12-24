# comparator layout (sky130A)

Block layout of `design/comparator.spice` (`subckt comparator`, ports `vmon vth vdd33 gnd flag`),
issue #213, part of #30. Layout evidence is from `klt drc` / `klt lvs`; nothing here is a simulated figure.

## Files

| File | What |
| --- | --- |
| `generate.py` | parameterized `klt gen` + `klayout.db` generator (provenance of the GDS) |
| `comparator.gds` | generated GDS, top cell `comparator` |
| `drc.report.json` | `klt drc` report (`--deck sky130 --pdk sky130A --top comparator`), `status: clean` |
| `lvs.json` | `klt lvs` request (inline extraction vs `design/comparator.spice`) |
| `lvs.report.json` | `klt lvs` report, `status: mismatch` against the committed netlist (re-run 2026-12-24; see Results) |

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
klt drc --check layout/comparator/drc.report.json --rerun
klt lvs --check layout/comparator/lvs.report.json --rerun
```

Geometry digest of the committed GDS (`klt 0.9.3.dev6657+g1383e8136faf`, `sky130A` open_pdks `f6eeac7d`):
`sha256:218f2e5619d139436b628936f54731bee84262ad5a2a13635d450621e2d78561` (bbox `47.76 x 72.04 µm`).

## Structure & Matching

Every active sub-block is generated via `klt gen` with sky130A thick-oxide `hvi` markers (`voltage_flavor: "hvi"`,
extracting as `g5v0d10v5`) and full substrate/n-well tap guard rings (`add_guard_ring: true`):

- **NMOS differential input pair (`XM3`/`XM4`, drawn `W=4 L=0.5`; `design/comparator.spice` has said
  `W=16` since #167 and the layout has not been redrawn)** — `xm34_diff`: `klt gen mos_array` 2×2 common-centroid
  cross-quad (`unit W=2.0 L=0.5`, `splits=2`) with 4 flanking dummy units (`D0`–`D3`) tied (`S`/`D`/`G`) to `gnd` and a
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
`XM3`/`XM4` or mirror ratios regenerates cleanly without manual coordinate edits.

## Results (`klt`, `sky130` curated deck)

- **DRC**: `clean`, 0 violations across all 69 active rules (`klt drc --check layout/comparator/drc.report.json --rerun`
  exits 0).
- **LVS**: `mismatch`, 8 errors, against the committed `design/comparator.spice` (re-run
  2026-12-24 with klt `0.9.3.dev6657+g1383e8136faf`, KLayout 0.30.13, the report's recorded
  producer). Of the 11 devices (6 `nfet__hvi`, 4 `pfet__hvi`, 1 `res_xhigh_po`), 9 matched;
  4/10 nets and 5/5 pins (`vmon`, `vth`, `vdd33`, `gnd`, `flag`) matched. Two errors are
  the input pair: `XM3`/`XM4` are drawn at `W=4` and the netlist says `W=16` (#167).
  The other six follow from it: the anchored pins `GND`, `VMON` and `VTH` and the
  nets `TL`, `D1` and `O1` could not be paired around the mismatched devices.
  `compare_mos_flavour: true`, `combine_devices: true`,
  `body_verification: verified`, `power_connectivity: unchecked` (subckt-call reference carries explicit `vdd33`/`gnd`
  pins that participate in the ordinary compare); `klt lvs --check layout/comparator/lvs.report.json --rerun`
  exits 0 and prints `status: match`, which there means the rerun reproduces the recorded `mismatch`.
- **Extract hygiene**: 10 dummy MOSFETs cleanly dropped via the deck's dummy marker, 0 unbiased PMOS bodies, 0
  single-terminal nets, 0 dead metal shapes.

## Not done / caveats

- No parasitic extraction or post-layout simulation.
- The input pair is not redrawn at the netlist's `W=16` (#167), so LVS reports `mismatch`
  and T1 item 4 is `unmet` until it is (#344). `generate.py --diff-w 16` is the flag for it.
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

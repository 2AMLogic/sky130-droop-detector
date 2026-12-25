# `klt layout-plan execute` re-probe: `glitch_filter` (2026-12-02)

Factual record of what `klt layout-plan execute` does out of the box on
`design/glitch_filter.spice` (six devices, four ports), run before any
hand-drawing, as issue #210 asks. Measured on this host's `klt`
`0.9.3.dev6644+gf2aba876c11e` (git `f2aba876c11efb178efe32077232cee248a1c164`,
`klayout.db` 0.30.13) against `sky130A` (open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`). Re-run it with `./reprobe.sh`
(seconds; exit 3 is the expected measurement).

## 1. Out-of-the-box plan (`layout_plan.reprobe.json`)

The six netlist devices as six one-unit groups in one row, declaring only
their array shape: no `spacing_um`, no `voltage_flavor`/`flavor`, no tap or
guard-ring groups, no `routing` key.

| | |
| --- | --- |
| exit code | **3** (placed; some nets unrouted) |
| `unrouted_nets` | `FLAG_F`, `RCB` (partial: 3 of 4 pins), `VDD33` |
| `unrouted_reasons` | `FLAG_F`, `RCB`: "vertical jog needs a channel >= width 0.17um but the gap between blocks is only 0um"; `VDD33`: the backbone "reaches the pin from behind" on `p1.U0_S` (klayout-tools #1895) |
| `unmapped_netlist_nets` | none |
| port labels written | `FLAG_F`, `FLAG_IN`, `GND`, `VDD33` (digest spelling, upper-cased) |
| derived for me | `r1`: `params.flavor='xhigh'` from `RES_XHIGH_PO`; `p1`/`p3`: `flavor='pfet'`, `n2`/`n4`: `flavor='nfet'`; all four MOS groups `gate_contact=true` |
| warnings (23) | 4x "generator 'mos_array' reported no tap/ring port, so the declared devices' body net 'VDD33'/'GND' is left untied"; 10x "placed 0.00um from block ..., closer than ... drc_hints.min_spacing_um of 0.40um" |

Against the Curator's preliminary note (taken on `0.9.3.dev6621+gb9b25fa3ac62`):
the `RES_XHIGH_PO` flavour derivation is confirmed (`2AMLogic/klayout-tools#8597`
symptom gone), `GND` routes and the body-tie warning is as described,
and the plan still exits 3 with the same root cause (0 um intra-row spacing).
The set of victims moved between builds: `RC` now routes and `VDD33` does not.

The re-probe GDS also shows two device-generation gaps.

- the four MOS groups carry no `hvi` marker, although the netlist names
  `sky130_fd_pr__*_g5v0d10v5`: the digest class is `PFET`/`NFET`, and
  `execute` derives `flavor` from it but never `voltage_flavor`. `klt lvs`
  with `options.compare_mos_flavour: true` on that GDS reports 26 errors,
  among them "device class could not be mapped to a counterpart:
  'PFET__HVI'" / `'NFET__HVI'`; the plan's own `warnings[]` are silent;
- `c1` is drawn 5 x 5 um (25 um²) for a `W=9 L=9` capacitor because
  `cap_array` gets no netlist-derived sizing.

For each run below, the reference was `design/glitch_filter.spice` and the
layout was `reprobe.generated.gds`. To repeat, set `layout.file` in a copy
of `lvs.json` alongside the original and select the indicated options.

| LVS options | Status | Errors |
| --- | --- | ---: |
| Omit `options` (defaults) | `mismatch` | 17 |
| Only `compare_mos_flavour: true` | `mismatch` | 26 |
| All options in `lvs.json` | `mismatch` | 31 |

The routed upstream mixed-block fixture has a different result. Removing
the four `voltage_flavor` settings there gives a default LVS `match` against
its own netlist and 18 errors with `compare_mos_flavour` enabled.
[Upstream fixture and reproducer](https://github.com/2AMLogic/klayout-tools/issues/8614)

Both are filed upstream as generic tool gaps with standalone reproducers:
`2AMLogic/klayout-tools#8614` (`voltage_flavor` not derived) and
`2AMLogic/klayout-tools#8615` (`cap_array` gets no netlist-derived plate
size). The 0 um spacing default is #8613; see `README.md`, "Upstream
`klayout-tools` references", for the full list.

## 2. Plan that routes (`layout_plan.json`)

Same six groups, plus what the plan author has to know to add by hand:

- `voltage_flavor: "hvi"` on the four `mos_array` groups;
- `add_guard_ring: true` on the two pfet groups, so their wells tie to the
  routed `VDD33` through the ring's `TAP_*` port (klayout-tools #5546/#6912);
- a `guard_ring` group with `net: "VDD33"` and one with `net: "GND"` plus
  `add_well: false` (a substrate tie; with the default well every tap is a
  well tie and the nfet bodies and the resistor's `W` terminal stay on the
  deck's synthesized `vsubs`);
- `plate_w_um`/`plate_h_um: 9.0` on `c1` (the netlist's `W=9 L=9`);
- row `c1, r1, p1, n2, p3, n4` at `spacing_um: 3.0` (capacitor before
  resistor; the tie rings in a second row).

Result: exit **0**, `unrouted_nets: []`, `unmapped_netlist_nets: []`, all
five nets `routed`, the four port labels written, nine `warnings[]`, every
one a derivation notice. From there `build.sh` refines the capacitor landing
and port labels (`refine.py`) and records DRC and LVS (`README.md`).

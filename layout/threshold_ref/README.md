# Threshold reference layout

`threshold_ref.gds` implements the six-port `threshold_ref` subcircuit from before schematic issue #90
(netlist SHA-256 `3bbe5a2a…`, recorded in `lvs.report.json`). The bias resistor and diode-connected NMOS pair
produce `vref`. Two select inverters and six transmission gates connect one
of four ladder taps to `vth`. Only the block ports `s0 s1 vdd33 gnd vref vth`
carry pin labels, on met1. The NMOS substrate rings connect to `gnd` and
the PMOS n-well ring connects to `vdd33`.

The #399 redraw must include the new bias and npn branches and all 12
`cap_mim_m3_1` plates of the [r9 reference](../../spec/decision-records/DR-008-threshold-reference-output-branch.md#decision).
`XC1` has four 22 × 22 µm plates from `vref` to `gnd`, and `XC2` has six
22 × 22 µm plates from `pbias` to `vdd33`. `XC3` is 7 × 7 µm from `ns` to
`vdd33` and `XC4` is 22 × 22 µm from `vth` to `gnd`. Keep the bottom plates
of `XC2` and `XC3` on `vdd33` so plate-to-substrate capacitance does not load
the bias nodes. The combined drawn plate area is 5373 µm² before spacing,
routing and enclosure. The existing GDS and area record exclude these devices.

## Regenerate and verify

To reproduce the recorded layout, run the following from the repository root
at `34d2a9e` with `klt` on PATH and sky130A installed. This rebuilds the GDS,
records the curated DRC and LVS reports, and replays both. The recorded toolchain is klayout-tools
`0.9.3.dev6657+g1383e8136faf`, KLayout Python `0.30.13`, and open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.

```sh
layout/threshold_ref/build.sh
```

An activated virtual environment can use the following toolchain installation.

```sh
python -m pip install 'klayout==0.30.13' \
  'klayout-tools @ git+https://github.com/2AMLogic/klayout-tools.git@1383e8136faffb1930211075c5971dc852f79125'
```

`generate.py` reads the schematic ports, device models, dimensions, nets and
MOS multiplicities on each run. It uses `klt gen mos_array` for the 5 V
transistors and `klt gen guard_ring` for the ladder. Device ports and bounding
boxes determine the met2 drops and met1 tracks. To try a revised schematic
without overwriting the block, use `generate.py --schematic PATH --output PATH`
with the same Python environment.

## Ladder matching for spec row 5

The ladder has 20 active, identically oriented xhigh-poly fingers on 2.80 µm
column pitch. Every leg occupies interdigitated pairs of columns equidistant
from the array center. The 23.520 µm full unit is shared by XR2 and XR6.
Shorter pairs implement the remaining lengths. All fingers use the same
1.41 µm width and two slotted licon contacts per head. A full-size dummy at
each end has both heads tied to ground. A continuous contacted p-substrate
guard ring encloses the array and connects to ground on both sides.

| Leg | Terminals | Series fingers (µm) | Schematic L (µm) | Drawn L (µm) |
| --- | --- | --- | ---: | ---: |
| XR1, separate bias strip | vref – vdd33 | 27 | 27 | 27 |
| XR2 | t0 – vref | 3 × 23.520 + 23.515 | 94.073 | 94.075 |
| XR3 | t1 – t0 | 2.560 + 2.565 | 5.123 | 5.125 |
| XR4 | t2 – t1 | 3.840 + 3.845 | 7.685 | 7.685 |
| XR5 | t3 – t2 | 3.840 + 3.845 | 7.685 | 7.685 |
| XR6 | gnd – t3 | 8 × 23.520 + 18.635 + 18.640 | 225.433 | 225.435 |

Each leg's total is rounded once to the 5 nm manufacturing grid. When a pair
has an odd number of grid steps in total, one finger is 5 nm longer. The
mirror checks below allow that one-grid tip difference on both axes.
The ring check examines the closed tap diffusion independently.
Tracing the extracted series chain from `vref` to `gnd` gives 4, 2, 2, 2,
and 10 fingers between consecutive tap nodes. Weighting the extracted
finger centers by length gives a maximum horizontal spread of 18 nm
between the five leg centroids.

```sh
cd layout/threshold_ref
for axis in x y; do
  klt array-check threshold_ref.gds --cell tr_ladder --mirror-axis "$axis" \
    --at 0 --layers '[[66,13],[66,20],[66,44],[79,20],[83,20]]' --tolerance 0.003
done
klt ring-check threshold_ref.gds --cells tr_ladder_ring --layers '[[65,44]]'
klt stats threshold_ref.gds --geometry-digest
klt drc --check drc.report.json --rerun
klt lvs --check lvs.report.json --rerun
```

## Recorded results

- **Geometry.** The extracted bounding box is 114.210 × 51.590 µm. A second
  generation produced identical GDS bytes. The geometry digest is
  `sha256:dc41cf352ef6c805f153cce36b57801c7cdc401e629d9c54b901322e840c18d7`.
- **DRC.** The curated `sky130` deck checked 69 applicable rules and reported
  zero violations. An additional run with `--engine klayout --pdk sky130A`
  returned zero markers and `coverage_unknown` with standalone KLayout 0.30.12.
  The committed report records the curated result.
- **LVS.** Inline extraction matched 24 devices, 15 nets, and six named pins.
  The request checks MOS flavour, consolidates series fingers, and compares
  resistor L and W with a 0.04% relative tolerance. The largest drawn length
  difference is 2 nm. LVS verified the 18 MOS bodies. For a subcircuit-call
  reference, power pins participate in the ordinary net comparison and the
  separate `power_connectivity` field reads `unchecked`.
- **Electrical scope.** The schematic subcircuit calls carry no independent
  resistance value in this LVS flow. Additional series contacts contribute
  end resistance and parasitics. Their effect on tap voltages requires
  post-layout simulation.

The block uses nearest-grid geometry and top-level pin anchoring for a
replayable LVS result. An earlier comparison using internal net hints exposed
a replay defect, reproduced independently with three resistors.
[klayout-tools issue 8670](https://github.com/2AMLogic/klayout-tools/issues/8670)

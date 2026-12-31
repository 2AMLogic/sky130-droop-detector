# Isolated cell parasitics, 2026-12-29

**SIMULATED** with ngspice 47, klt 0.10.14, KLayout 0.30.14 and sky130A
open_pdks `f6eeac7d`. The input cells from `main` at `34d2a9e` have the same
GDS and schematic hashes at `6e621b9`. Both PEX reports record
`body_bias.status = biased`, zero unbiased devices and empty unbiased-net
lists. Extraction uses the nominal sky130 lumped RC deck with all nets
selected for lateral coupling, a floating AC substrate with the deck's 1 TΩ
DC reference, and the drawn top-cell ports. The scope is the two isolated cells.

## Comparator delay

**SIMULATED** with `sim/cell_pex/run.sh nominal`, tt / 27 °C / 3.30 V. The
monitored rail falls from 1.8 V to tap minus 100 mV in 1 ns, drives 1 kΩ
and holds for 60 ns. Delay is from full overdrive to the half-supply
crossing on the 5 fF comparator flag. [PEX report](comparator-tt.json)

| Tap | Schematic ns | Devices only ns | Extracted ns | Δ ns | Δ % | Row 6 target slack left, ns | Fallback slack left, ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1.728 V | 1.392 | 1.474 | 3.150 | +1.758 | +126.29 | −0.402 | 14.598 |
| 1.584 V | 1.798 | 1.923 | 3.845 | +2.047 | +113.85 | −0.691 | 14.309 |

The schematic column uses klt's flattened PDK resistor wrapper. Running the
original schematic with the same nominal stimulus gave 1.396 and 1.804 ns,
respectively, within one 0.01 ns transient step of the flattened results.

The spec budgets the complete chain. At this nominal corner, `tb_latency`
recorded a worst envelope latency of 3.6441 ns over four taps and three rail
starts with detector netlist SHA-256 `b3d8fd32…`, leaving 1.3559 ns to
the 5 ns target and 16.3559 ns to the 20 ns fallback. The last two columns
subtract the isolated-cell increment from those slacks. A top-level PEX
simulation would be needed to determine the routed detector's latency.
[Matching tb_latency record](../../../tb_latency/records/2026-12-26-tb_latency-tt-r5.txt)

The device-only leg includes finger splitting, diffusion geometry and the 15
series resistor segments. Adding wiring to those devices accounts for 1.676
and 1.922 ns respectively. The mirror reference drain `d1` (extracted
`\$7`, 17.602 fF) and the first-stage output `o1` (`\$8`, 16.505 fF)
carry the two largest internal shunt capacitances. Omitting just those two
capacitors in the same nominal bench gives 1.821 and 2.309 ns. Their combined
effect is 1.329 and 1.536 ns, about 79% and 80% of the device-only-to-RC shift.
[Capacitance diagnostic](comparator-drain-caps.json)

## Filter rejection

**SIMULATED** with `sim/cell_pex/run.sh filter`, using the filter-only part A
pulse stimulus. Each interval is (widest rejected, narrowest passed] on the
0.01 ns grid. The output must reach half the detector supply to pass.
Percentages are for the lower and upper endpoints respectively. The width
margin uses the upper endpoint, giving a conservative comparison with
row 7 as required by row 9. [PEX report](glitch-filter.json)

| Process / °C / V | Schematic ns | Devices only ns | Extracted ns | Δ both ends, ns | Δ lower / upper, % | Margin to 2 / 10 / 50 ns |
|---|---|---|---|---:|---:|---|
| tt / 27 / 3.30 | (0.59, 0.60] | (0.59, 0.60] | (0.65, 0.66] | +0.06 | +10.17 / +10.00 | 1.34 / 9.34 / 49.34 ns |
| fs / 125 / 2.97 | (0.70, 0.71] | (0.71, 0.72] | (0.82, 0.83] | +0.12 | +17.14 / +16.90 | 1.17 / 9.17 / 49.17 ns |

The schematic brackets reproduce the [45-point filter screen](../../../tb_filter/records/2026-12-26-tb_filter-pvt-screen.txt).
The drawn filter's `rc` node (`\$4`) has 8.755 fF of shunt capacitance and
a 294 Ω star leg to the MIM top plate. Its inverter output `rcb` (`\$2`)
has 3.227 fF and a 345 Ω leg to the next inverter. The largest series leg,
1.450 kΩ, connects the MIM bottom plate to the ground hub.

Dropping only the two internal shunt capacitors narrows each full-RC
bracket by 0.07 ns, to (0.58, 0.59] ns at tt and (0.75, 0.76] ns at fs.
That accounts for more than half of the 0.12 ns increase at fs. Shorting
the ground-net star resistors in a separate run widens the tt bracket by
0.04 ns and leaves the fs bracket unchanged at this resolution.
[Internal capacitance diagnostic](filter-internal-caps.json) ·
[Ground resistance diagnostic](filter-ground.json)

## Comparator fleet screen

The batch dry run expanded the schematic request to 45 PVT units per tap.
A live submission with `--wait-for-capacity 600` stopped during input upload
with `batch_launch_credentials` because the submit profile was unavailable
in this session. The comparator worst-corner selection and the resulting
PEX comparison are pending fleet measurements. The [bench instructions](../../README.md)
give the screen and comparison commands.

## Harness checks

The bench refused a missing PDK pin, a different SOURCES revision, a
mismatched model-library hash and a commit inconsistent with the SOURCES
line. Removing a measurement or a corner from either cell's report also
failed, as did duplicating a corner. A synthetic screen exercised distinct
per-tap maxima, tied maxima and missing worker receipts.

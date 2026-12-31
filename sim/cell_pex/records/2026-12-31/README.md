# Isolated cell parasitics, 2026-12-31: comparator corner comparison

**SIMULATED** with ngspice 47, klt 0.10.14 (submit host and local runs; the
fleet workers ran klt 0.10.9), and sky130A open_pdks `f6eeac7d`. This record
adds the comparator fleet screen and worst-corner comparison that were pending
in the [2026-12-29 record](../2026-12-29/README.md). That record's tt and filter
results stand: both GDS files, both cell netlists and `detector_top.spice` have
unchanged SHA-256 values.

| Input | SHA-256 prefix |
|---|---|
| `layout/comparator/comparator.gds` | `a700fa28` |
| `design/comparator.spice` | `50c84800` |
| `layout/glitch_filter/glitch_filter.gds` | `dd3c72d1` |
| `design/glitch_filter.spice` | `e806a4af` |

Both cells' PEX reports record `body_bias.status = biased`, zero unbiased
devices and no unbiased nets.

## Comparator schematic screen

**SIMULATED** with `sim/cell_pex/run.sh screen`: schematic netlist, 1 kΩ rail
envelope, 5 process × 3 temperature × 3 supply at each tap. Batch jobs
`klt-sim-2ba9c165f676` (1.728 V) and `klt-sim-25dc71397ac5` (1.584 V).
[All 90 delays and worker receipts](comparator-screen.json)

| Tap | Fastest corner, ns | Slowest corner, ns |
|---|---|---|
| 1.728 V | 0.987 (sf / −40 °C / 3.63 V) | 1.940 (fs / 125 °C / 2.97 V) |
| 1.584 V | 1.341 (sf / −40 °C / 3.63 V) | 2.472 (fs / 125 °C / 2.97 V) |

## Schematic against extracted, every row

**SIMULATED.** Comparator rows: `sim/cell_pex/run.sh comparator`
([report](comparator-selected.json)). Filter rows: `sim/cell_pex/run.sh filter`
([2026-12-29 report](../2026-12-29/glitch-filter.json)), pulse-width bracket
(widest rejected, narrowest passed] on a 0.01 ns grid. Corners are process /
°C / V.

| Cell, measure | Corner | Schematic ns | Extracted ns | Δ ns | Δ % | Margin left, ns |
|---|---|---|---|---|---|---|
| Comparator delay, 1.728 V | tt / 27 / 3.30 | 1.392 | 3.150 | +1.758 | +126.3 | −0.402 target, 14.598 fallback |
| Comparator delay, 1.584 V | tt / 27 / 3.30 | 1.798 | 3.845 | +2.047 | +113.9 | −0.691 target, 14.309 fallback |
| Comparator delay, 1.728 V | fs / 125 / 2.97 | 1.935 | 4.020 | +2.085 | +107.8 | −0.729 target, 14.271 fallback |
| Comparator delay, 1.584 V | fs / 125 / 2.97 | 2.465 | 5.051 | +2.586 | +104.9 | −1.230 target, 13.770 fallback |
| Filter reject width | tt / 27 / 3.30 | (0.59, 0.60] | (0.65, 0.66] | +0.06 | +10.2 / +10.0 | 1.34 stretch, 9.34 target, 49.34 fallback |
| Filter reject width | fs / 125 / 2.97 | (0.70, 0.71] | (0.82, 0.83] | +0.12 | +17.1 / +16.9 | 1.17 stretch, 9.17 target, 49.17 fallback |

Filter margins are the row 7 widths (2 / 10 / 50 ns) minus the extracted upper
end, as row 9 requires reject width below the row 7 width.

Comparator margins are the row 6 end-to-end slack (5 ns target, 20 ns
fallback, against 3.6441 ns in
[`tb_latency` tt-r5](../../../tb_latency/records/2026-12-26-tb_latency-tt-r5.txt))
minus the isolated-cell increment. The spec has no per-cell delay budget.
The only matching latency record is at tt, so the fs rows set a hot-corner
increment against nominal-corner slack. They are not a hot-corner latency.
A negative value means the cell's added delay exceeds the tt target slack; a
top-level PEX simulation is needed to determine the routed detector's latency.

## Largest contributors

Every row moves by at least 10%.

**Comparator.** Internal shunt capacitance on the mirror reference drain `d1`
(extracted `\$7`, 17.602 fF) and the first-stage output `o1` (`\$8`,
16.505 fF). **SIMULATED** with both capacitors dropped, same bench
([report](comparator-drain-caps.json)):

| Corner | Tap | Extracted ns | Without the two C ns | Share of the devices-only → RC shift |
|---|---|---:|---:|---:|
| tt / 27 / 3.30 | 1.728 V | 3.150 | 1.821 | 79% |
| tt / 27 / 3.30 | 1.584 V | 3.845 | 2.309 | 80% |
| fs / 125 / 2.97 | 1.728 V | 4.020 | 2.433 | 79% |
| fs / 125 / 2.97 | 1.584 V | 5.051 | 3.111 | 80% |

**Filter.** Shunt capacitance on `rc` (`\$4`, 8.755 fF) and `rcb` (`\$2`,
3.227 fF). Dropping both narrows each full-RC bracket by 0.07 ns. Details are
in the [2026-12-29 record](../2026-12-29/README.md#filter-rejection).

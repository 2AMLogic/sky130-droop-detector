# design

- `threshold_ref.sch` — threshold reference and four-level tap network with a
  2-bit select (`s1 s0`: 00 → 4%, 01 → 6%, 10 → 9%, 11 → 12% below 1.8 V,
  i.e. 1.728 / 1.692 / 1.638 / 1.584 V). Generated from the 3.3 V detector
  supply through the self-biased beta multiplier adopted in DR-007 and DR-008. M19 and
  the eight parallel M20 devices develop a gate-source voltage difference
  across R1. R7 sets the cascode gate voltage. M22/M26 close the bias loop,
  and the 10× M23/M24 branch drives R8 in series with two diode-connected npn
  devices Q1/Q2, in parallel with the tap ladder. R8's drop rises with temperature
  and offsets the fall of the two base-emitter voltages ([DR-008](../spec/decision-records/DR-008-threshold-reference-output-branch.md)).
  C1 bypasses `vref` to ground with four parallel 22 × 22 µm MIM plates.
  C2 couples `pbias` to the supply through six more plates of the same size.
  C3 couples `ns` to the supply (7 × 7 µm). C4 holds `vth` to ground (22 × 22 µm).
  At cold start, low `vref` turns on M25, feeding the NMOS bias node from
  `pbias`. The rising reference turns M25 off. XR2–XR6 set the tap ratios
  and the transmission gates select the output. All devices use the
  detector supply domain. The prior core and its measured supply term are
  documented in [DR-007](../spec/decision-records/DR-007-threshold-reference-supply-sensitivity.md)
  and the [baseline error budget](row5-error-budget.md).
- `threshold_ref.spice` — committed `klt netlist --block` output. Staleness
  check: `klt netlist design/threshold_ref.sch -o design/threshold_ref.spice
  --block --check --pdk sky130A --rcfile <PDK>/libs.tech/xschem/xschemrc`
  must report `match`.

- `comparator.sch` — continuous-time comparator on the 3.3 V detector supply
  (DR-001 (c)): a resistor-biased NMOS differential pair (`g5v0d10v5`) with a
  PMOS mirror load and two inverter stages. Inputs `vmon` (monitored 1.8 V
  rail) and `vth` (the selected `threshold_ref` tap) go to transistor gates
  only, so no device supply pin connects to the monitored rail and no sense
  network is needed. `flag` is high (from `vdd33`) while `vmon < vth`; the
  glitch filter (#27) is its only load. Pins: `vmon vth vdd33 gnd flag`.
  Resized for spec row 6 at the 2.97 V supply corner (#77, 2026-11-14): tail
  `M2` `mult` 4 -> 6, PMOS mirror `M5`/`M6` W 4 -> 2, second-stage inverter
  `M7`/`M8` W 8/1 -> 4/0.5 (ratio held, so its trip point and therefore the
  comparator's input offset barely move), output inverter `M9`/`M10` W 8/4 ->
  4/2; the bias leg `R1`/`M1` is unchanged. The input pair `M3`/`M4` then
  went from W=4 to W=16 at L=0.5 for row 5 mismatch (#167, 2026-12-23): at
  the fixed tail current the wider pair halves each input device's threshold
  mismatch, and the fleet-measured code-00 σ fell 30 % (SIMULATED, tt_mm /
  27 C / 3.3 V, 300 draws). It also made the comparator about 0.5 ns slower,
  so the 2.97 V latency that the row 6 sizing had brought under 5 ns is
  5.75-5.78 ns again. See *Row 6 sizing* below for the measurements behind
  the earlier changes and
  `sim/tb_threshold_mc/records/2026-12-23-sizing/README.md` for this one.
- **`M8` is L = 1.0 µm since #90** (it was 0.5). With the rail at 1.8 V and code 00 selected, `o1`
  idles well above ground (1.247 V at ff, 125 °C, 3.63 V in the PR #403 review), so `M8` conducts
  against `M7` all the time. The longer `M8` cuts that current. At ss, 125 °C, 3.30 V,
  it increases the [worst detection latency](#latency-loaded-collapse-and-start-up)
  from 4.6648 to 5.3310 ns with the rest of the circuit fixed. See
  [DR-008](../spec/decision-records/DR-008-threshold-reference-output-branch.md).
- `comparator.spice` — committed `klt netlist --block` output, same staleness
  command as above with `comparator` in place of `threshold_ref`.

- `glitch_filter.sch` — row 9 filter on the 3.3 V detector supply: a poly-resistor
  / MIM-capacitor low-pass (about 4 kohm, about 170 fF) followed by two
  inverters, so a `flag` pulse shorter than the RC trip time never reaches
  the output. Pins: `flag_in vdd33 gnd flag_f`. **Design intent (hand
  estimate, tt / 27 C / 3.3 V):** reject width about 0.7 ns and added delay
  about 0.7 ns (RC to the inverter threshold), both far below the row 7
  width (target 10 ns), so no row 7 droop is hidden; the delay comes out of
  the row 6 (< 5 ns) budget alongside the comparator and output-stage
  delay. Neither figure is graded; `sim/tb_filter` (row 9) and
  `sim/tb_latency` (row 6) own that, over all corners. The reject width is
  now screened over the 45-point corner box (SIMULATED, ideal pulses, not
  row 9 evidence for the detector;
  `sim/tb_filter/records/2026-12-26-tb_filter-pvt-screen.txt`): in (0.510,
  0.520] ns (sf, -40 C, 3.3 V) to (0.700, 0.710] ns (fs, 125 C, 2.97 V),
  below 10 ns at every point, and (0.590, 0.600] ns at tt / 27 C / 3.3 V.
  The delay is still unsimulated over PVT.
- `flag_logic.sch` implements the set-dominant latch and the 1.8 V-class
  `live` and `sticky` outputs. Each full-swing CMOS driver feeds its own
  compensated divider. Matched-type poly resistors set the DC level, and MIM
  capacitors in parallel with the resistors set the edge amplitude into the
  assumed 100 fF load. The two output pins are the divider taps. The old
  shared `vlim` supply and the replica followers have been removed.
  Pins are `live_in clr vdd33 gnd live sticky`. [DR-006](../spec/decision-records/DR-006-flag-output-level-limiter.md)
- **Capacitive load window (simulated).** Budget 100 fF total added
  capacitance per pin pending a declared receiver and extraction. At
  TT / 27 °C / 2.97 V the largest tested load meeting both pin level
  bounds from 5 ns after set/release and throughout the held state is
  180 fF (also at SS and SF / 125 °C / 2.97 V); 200 fF fails that
  fast diagnostic and 250 fF misses the
  level-00 10 ns live capture. At 3.30 V the largest tested load meeting
  the diagnostic, 10 ns level-00 capture and row 6 latency across all
  codes and starts is 500 fF (worst latency 3.6742 ns). A joint
  full-supply maximum remains open. On the netlist these loads were
  measured on, row 6 missed its target at 2.97 V and code 00 was
  falsely asserted at 3.63 V (#83); the compensated reference (#90,
  below) changes both, and the load window has not been re-measured on it.
  The compensation ratio must be co-designed with the declared total
  capacitive load; wiring, pad and receiver parasitics and receiver
  leakage require extracted verification (#36; the layout exists since #368).
  [Load sweep](../sim/tb_flag_logic/records/2026-12-26-divider/loads.txt)
- **Simulated pin levels.** At TT / 27 °C / 3.63 V the static high is
  **1.8418 V** on both pins. Across all 45 process, temperature and supply
  combinations the static high spans **1.5065–1.8420 V**, the largest static
  low is **3.91 µV** and the largest transient peak is **1.8631 V**. These
  results come from local runs of the block-level screen decks at 100 fF per
  pin. Issue [#373](https://github.com/2AMLogic/sky130-droop-detector/issues/373)
  tracks the outstanding Batch receipt after a failed submit preflight.
  [45-point record](../sim/tb_flag_logic/records/2026-12-26-divider/pvt.txt)
- **Row 11 current budget.** Charge **0.000039–0.013293 µA** of block idle
  current over those 45 points. Both asserted dividers together draw up to
  24.258 µA. In the assembled detector at TT / 27 °C, the worst idle code
  (00) draws 45.097 µA at 3.30 V and 46.984 µA at 3.32 V. The latter
  leaves 3.016 µA to the 50 µA target. [3.32 V detector record](../sim/tb_iq/records/2026-12-26-tb_iq-tt-3p32-r5.txt)
- **Row 6 timing.** At TT / 27 °C / 2.97 V, code 00, the output stage
  contributes 0.5302 ns to a 5.4637 ns full-overdrive-to-`live` latency.
  The end-to-end result misses the 5 ns target. The corresponding 3.30 V
  figures are 0.4769 ns and 3.1923 ns. The layout was redrawn for these dividers in #368.
  These are pre-#90 figures; the section below has the compensated reference's.
  [Stage-delay record](../sim/tb_supply_headroom/records/2026-12-26-tb_supply_headroom-stage-r5.txt)
- `detector_top.sch` — wires `threshold_ref`, `comparator`, `glitch_filter` and
  `flag_logic`. Pins: `vmon s0 s1 clr vdd33 gnd live sticky`. `vmon` goes
  only to the comparator's gate; `threshold_ref`'s `vref` output is unused at
  the top. `s1 s0` encoding as above.
- `*.sym` — symbols the top schematic instantiates; `xschemrc` puts this
  directory on xschem's symbol path (and sources the PDK's own rc).
- `glitch_filter.spice`, `flag_logic.spice`, `detector_top.spice` — committed
  `klt netlist --block` output (the top netlist includes the sub-blocks).

Staleness check for every schematic (replaces the `--rcfile <PDK>/...` form
above, which cannot resolve the top's sub-symbols): `klt netlist
design/<name>.sch -o design/<name>.spice --block --check --pdk sky130A
--rcfile design/xschemrc` must report `match`. The T1 item 1 inventory is
`attest/item1.json` (evidence `evidence/item1.json`).

Filter and flag-logic benches: `sim/tb_filter`, `sim/tb_flag_logic`,
`verification/flag_logic` (see `sim/README.md`). Benches that instantiate
`detector_top.spice` are committed for spec rows 2, 5, 6, 7, 8, 9, 10 and 11:
`sim/tb_supply_headroom`, `sim/tb_threshold_accuracy`, `sim/tb_threshold_mc`,
`sim/tb_latency`, `sim/tb_min_width`, `sim/tb_false_flag`, `sim/tb_filter`,
`sim/tb_flag_logic`, `sim/tb_iq` and `verification/flag_logic`. Each has at
least one committed record, simulated at corner tt, 27 C, except
`sim/tb_threshold_mc`, whose mismatch Monte Carlo record spans process
{tt, ss, ff, sf, fs}_mm + mc at 27 C and predates the 2026-11-14 sizing, so
for the current netlist it is superseded pending #35's Monte Carlo campaign
(see "Records superseded by this sizing" below). See the repo README for scope.

## Compensated threshold reference (#90)

The **committed detector is r9**. SHA-256 prefixes are `2152e70a…` for
`detector_top.spice`, `e4dec616…` for `threshold_ref.spice` and `29bb92aa…` for
`comparator.spice`. Only the sizes of `XC1`–`XC4` changed from r7. The npn stack,
ladder and comparator `XM8` L = 1.0 µm are unchanged. See
[DR-008](../spec/decision-records/DR-008-threshold-reference-output-branch.md#decision)
for the recovery and start-up trade.

All results here are **SIMULATED** with ngspice-47, one thread per run, open_pdks
`f6eeac7`. The `-r9-local` records are individual runs on 2027-01-02. The
[batch driver](../sim/run_campaign.py) includes the new recovery and cold-start
points. The full r9 campaign has not run. The `before` records use `main`
(`b3d8fd32…`).

### Recovery and start-up on r9

At ff and fs, 125 °C, a 5 µs hold at 3.30 V after a fall from 3.63 V caused
r7 to latch a false flag on the healthy 1.764 V rail. At ff, `main` passed.
With the r9 capacitors the two tap peaks above the pre-sag voltage fell to
1.93 and 2.11 mV. Both pins stayed below 0.36 V. The
[matched comparisons and deeper sags](../spec/decision-records/DR-008-threshold-reference-output-branch.md#supply-recovery)
use code 00 and 10 ns supply edges. #402 still owns the waveform and wider coverage.

The r8 candidate held `pbias` with eight plates. At ss, −40 °C, 2.97 V
its [minimum reference voltage](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-ss-m40c-vsup2p97-r8-local.txt)
at 16–19 µs was 1.76493 V, below 95% of 1.86482 V. With six plates
[r9 reached 1.84979 V](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-ss-m40c-vsup2p97-r9-local.txt)
and passed the bias, enable, clear and pin checks. At
[ss, 125 °C, 3.30 V](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-ss-125c-vsup3p3-r9-local.txt)
r9 also passed. The loaded collapse there produced 0.225 mV of reference
dip and 1.601 mV of tap dip.

### Trips, false flags and idle current

On **r9** at tt, 27 °C, the highest trip moves 11.45 mV across the three
supply points, compared with 143.02 mV on `main`. The false-flag column
counts graded cases only.

| Supply | Code 00 trip | False flags | Code 00 idle current |
|---|---|---|---|
| 2.97 V | [1.72451 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-vsup2p97-r9-local.txt) | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-vsup2p97-r9-local.txt) | [23.663 µA](../sim/tb_iq/records/2027-01-02-tb_iq-tt-vsup2p97-r9-local.txt) |
| 3.30 V | [1.73043 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-vsup3p3-r9-local.txt) | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-vsup3p3-r9-local.txt) | [26.463 µA](../sim/tb_iq/records/2027-01-02-tb_iq-tt-vsup3p3-r9-local.txt) |
| 3.63 V | [1.73596 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-vsup3p63-r9-local.txt) | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-vsup3p63-r9-local.txt) | [30.495 µA](../sim/tb_iq/records/2027-01-02-tb_iq-tt-vsup3p63-r9-local.txt) |

At ss, 125 °C, 3.30 V [all eight references started at 1.87 V and the graded cases stayed quiet](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-ss-125c-vsup3p3-r9-local.txt).
At ff, 125 °C, 3.63 V, [code 00 draws 44.019 µA](../sim/tb_iq/records/2027-01-02-tb_iq-ff-125c-vsup3p63-r9-local.txt).

The following **r7** table is the [fleet baseline](../sim/fleet-receipts/2027-01-02-recovery-hold.md#r7-campaign)
(`detector_top.spice` `b201f549…`, `threshold_ref.spice` `fbc442c4…`).
The capacitors carry no DC current. Transient results, including the slow
trip ramp, must be checked separately on r9.

All four codes, nominal npn factors, no mismatch. Worst error is signed
and selected by magnitude across all four trips. Current is at a 1.8 V rail
with both flags idle. Each link gives the bench, stimulus and per-copy reference voltages.

| Process, temperature | Supply | Code 00 trip | Worst error | Graded flags | Idle current in µA, codes 00 / 01 / 10 / 11 |
|---|---|---|---|---|---|
| tt, −40 °C | 2.97 V | [1.71737 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-m40c-vsup2p97-r7.txt) | -10.63 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-m40c-vsup2p97-r7.txt) | [20.911 / 20.864 / 20.793 / 20.718](../sim/tb_iq/records/2027-01-02-tb_iq-tt-m40c-vsup2p97-r7.txt) |
| tt, −40 °C | 3.30 V | [1.72306 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-m40c-vsup3p3-r7.txt) | -4.94 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-m40c-vsup3p3-r7.txt) | [23.433 / 23.376 / 23.295 / 23.208](../sim/tb_iq/records/2027-01-02-tb_iq-tt-m40c-vsup3p3-r7.txt) |
| tt, −40 °C | 3.63 V | [1.72825 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-m40c-vsup3p63-r7.txt) | +0.25 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-m40c-vsup3p63-r7.txt) | [25.977 / 25.897 / 25.804 / 25.706](../sim/tb_iq/records/2027-01-02-tb_iq-tt-m40c-vsup3p63-r7.txt) |
| tt, 27 °C | 2.97 V | [1.72451 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-vsup2p97-r7.txt) | -3.51 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-vsup2p97-r7.txt) | [23.663 / 23.481 / 23.361 / 23.275](../sim/tb_iq/records/2027-01-02-tb_iq-tt-vsup2p97-r7.txt) |
| tt, 27 °C | 3.30 V | [1.73043 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-vsup3p3-r7.txt) | +2.43 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-vsup3p3-r7.txt) | [26.463 / 26.036 / 25.880 / 25.778](../sim/tb_iq/records/2027-01-02-tb_iq-tt-vsup3p3-r7.txt) |
| tt, 27 °C | 3.63 V | [1.73596 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-vsup3p63-r7.txt) | +7.96 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-vsup3p63-r7.txt) | [30.495 / 28.633 / 28.410 / 28.291](../sim/tb_iq/records/2027-01-02-tb_iq-tt-vsup3p63-r7.txt) |
| tt, 125 °C | 2.97 V | [1.71995 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-125c-vsup2p97-r7.txt) | -8.05 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-125c-vsup2p97-r7.txt) | [28.909 / 28.244 / 27.730 / 27.395](../sim/tb_iq/records/2027-01-02-tb_iq-tt-125c-vsup2p97-r7.txt) |
| tt, 125 °C | 3.30 V | [1.72631 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-125c-vsup3p3-r7.txt) | -1.69 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-125c-vsup3p3-r7.txt) | [32.387 / 31.003 / 30.349 / 29.963](../sim/tb_iq/records/2027-01-02-tb_iq-tt-125c-vsup3p3-r7.txt) |
| tt, 125 °C | 3.63 V | [1.73246 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-125c-vsup3p63-r7.txt) | +4.46 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-125c-vsup3p63-r7.txt) | [37.809 / 33.938 / 33.008 / 32.554](../sim/tb_iq/records/2027-01-02-tb_iq-tt-125c-vsup3p63-r7.txt) |
| ss, 125 °C | 2.97 V | [1.71350 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-ss-125c-vsup2p97-r7.txt) | -14.50 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-ss-125c-vsup2p97-r7.txt) | [27.353 / 27.031 / 26.771 / 26.606](../sim/tb_iq/records/2027-01-02-tb_iq-ss-125c-vsup2p97-r7.txt) |
| ss, 125 °C | 3.30 V | [1.71985 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-ss-125c-vsup3p3-r7.txt) | -8.15 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-ss-125c-vsup3p3-r7.txt) | [30.172 / 29.632 / 29.308 / 29.115](../sim/tb_iq/records/2027-01-02-tb_iq-ss-125c-vsup3p3-r7.txt) |
| ss, 125 °C | 3.63 V | [1.72588 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-ss-125c-vsup3p63-r7.txt) | -2.12 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-ss-125c-vsup3p63-r7.txt) | [33.670 / 32.292 / 31.864 / 31.637](../sim/tb_iq/records/2027-01-02-tb_iq-ss-125c-vsup3p63-r7.txt) |
| ff, 125 °C | 3.63 V | [1.73951 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-ff-125c-vsup3p63-r7.txt) | +11.51 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-ff-125c-vsup3p63-r7.txt) | [44.019 / 36.452 / 34.716 / 33.948](../sim/tb_iq/records/2027-01-02-tb_iq-ff-125c-vsup3p63-r7.txt) |
| sf, 125 °C | 3.63 V | [1.72517 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-sf-125c-vsup3p63-r7.txt) | -2.83 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-sf-125c-vsup3p63-r7.txt) | [39.357 / 37.045 / 35.856 / 35.065](../sim/tb_iq/records/2027-01-02-tb_iq-sf-125c-vsup3p63-r7.txt) |
| fs, 125 °C | 3.63 V | [1.74135 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-fs-125c-vsup3p63-r7.txt) | +13.35 mV | [zero](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-fs-125c-vsup3p63-r7.txt) | [37.929 / 32.092 / 31.421 / 31.259](../sim/tb_iq/records/2027-01-02-tb_iq-fs-125c-vsup3p63-r7.txt) |

The largest absolute error was 14.50 mV against ±27 mV. The highest idle
current was 44.019 µA against < 50 µA. At tt, 27 °C the code-00 trip
moves 11.45 mV over supply, down from 143.02 mV on `main`.

At tt, 27 °C the idle current is below `main` at every code where `main` is idle: 23.663 / 23.481 / 23.361 / 23.275 µA against
[33.500 / 33.260 / 33.037 / 32.892 µA](../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup2p97.txt) at 2.97 V, and 26.463 / 26.036 / 25.880 /
25.778 µA against [45.097 / 42.450 / 41.667 / 41.330 µA](../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup3p3.txt) at 3.3 V. At 3.63 V
`main` [is not idle](../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup3p63-flag-not-idle.txt).

The [ss, 125 °C, 3.30 V r5 W1 record](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p3-r5-local.txt)
is **invalid**. The [replay](../sim/tb_false_flag/records/2027-01-02-w1-op-ss-125c-vsup3p3-r5-local.txt)
found `vref` at 4.21217 V and `live` high from time zero. With the npn
nodes seeded, the same circuit stayed quiet. The [r7 run](../sim/tb_false_flag/records/2027-01-02-tb_false_flag-ss-125c-vsup3p3-r7.txt)
reports 1.870 V for every reference in both fixtures and no graded flags.
The LDO-derived W1 minimum (1.7515 V) is below the window. The separate
in-window envelope tests also stayed quiet.

### Sensitivity to npn factors

`run_npn.sh` sweeps code 00 in 0.5 mV steps. The current screen includes the
reference, comparator and filter. The full-detector current check below adds flag logic.

| Point | Trip, low / high factors | Idle current in µA, low / high factors |
|---|---|---|
| ss, 125 °C, 2.97 V | [1.70175 / 1.72375 V](../sim/tb_threshold_accuracy/records/2027-01-02-npn-ss-125c-vsup2p97-r6-local.txt) | 27.220 / 27.516 |
| sf, −40 °C, 2.97 V | [1.70475 / 1.71875 V](../sim/tb_threshold_accuracy/records/2027-01-02-npn-sf-m40c-vsup2p97-r6-local.txt) | 21.906 / 22.009 |
| ff, 125 °C, 3.63 V | [1.72775 / 1.74975 V](../sim/tb_threshold_accuracy/records/2027-01-02-npn-ff-125c-vsup3p63-r6-local.txt) | 40.348 / 48.187 |
| fs, 125 °C, 3.63 V | [1.72975 / 1.75126 V](../sim/tb_threshold_accuracy/records/2027-01-02-npn-fs-125c-vsup3p63-r6-local.txt) | 35.018 / 41.462 |

In this npn-only screen, 0.75 mV remains above 1.701 V at ss, 125 °C, 2.97 V with low factors.
**With the resistors moved as well, the full detector leaves the ±27 mV band**, before mismatch:

| Section, 125 °C | Trip, codes 00 / 01 / 10 / 11 | Error |
|---|---|---|
| `ss_ll`, 2.97 V | [1.69979 / 1.66432 / 1.61117 / 1.55801 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-ss_ll-125c-vsup2p97-r6-local.txt) | **−28.21 / −27.68** / −26.83 / −25.99 mV |
| `fs_hh`, 3.63 V | [1.75266 / 1.71622 / 1.66162 / 1.60702 V](../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-fs_hh-125c-vsup3p63-r6-local.txt) | +24.66 / +24.22 / +23.62 / +23.02 mV |

These sections are outside the spec's five-section box.
[DR-008](../spec/decision-records/DR-008-threshold-reference-output-branch.md#the-operator-trigger-is-dr-007-clause-5-unchanged)
says how the miss is carried. The [resistor split](../sim/tb_threshold_accuracy/records/2027-01-02-resistor-split-ss-125c-vsup2p97-r6-local.txt)
shows why low resistors do not offset low npn factors.
At ff, 125 °C, 3.63 V with high factors, [the complete detector](../sim/tb_iq/records/2027-01-02-tb_iq-ff-125c-vsup3p63-npn-high-r6-local.txt)
draws 48.194 µA at code 00, leaving 1.806 µA at this point.
The 45-point sensitivity grid, the other resistor and npn sections (#34) and mismatch
(#35, #166) are still open. Also open under #34: ss, ff, sf and fs at −40 and 27 °C, ff, sf and fs
below 3.63 V, and the remaining latency and cold-start points.

### Latency, loaded collapse and start-up

`tb_latency` grades the worst of four codes × three starting voltages
on the behavioural envelope. Row 6 times from full 100 mV overdrive on
the 1 ns falling edge to 50% of the `live` swing, including the filter.
The four ideal steps are additional cases. `tb_ref_droop/run_loaded.sh` measures the dips
during a 1.8 → 0.9 V collapse with the comparator attached. Its separate
cold-start fixture ramps the detector supply from zero without solver hints.

The **r9** results below use all 12 envelope cases per corner. Both
slow-hot misses remain open under #90. At 3.30 V r9 is 0.2692 ns slower
than `main`. See also the [loaded start-up results](#recovery-and-start-up-on-r9).

| Supply | r9, tt, 27 °C | r9, ss, 125 °C | ss cases ≥ 5 ns |
|---|---|---|---|
| 2.97 V | [4.2368 ns](../sim/tb_latency/records/2027-01-02-tb_latency-tt-vsup2p97-r9-local.txt) | [5.4454 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup2p97-r9-local.txt) | 11/12 |
| 3.30 V | [3.94 ns](../sim/tb_latency/records/2027-01-02-tb_latency-tt-vsup3p3-r9-local.txt) | [5.0581 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p3-r9-local.txt) | 3/12 |
| 3.63 V | [3.717 ns](../sim/tb_latency/records/2027-01-02-tb_latency-tt-vsup3p63-r9-local.txt) | [4.7594 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p63-r9-local.txt) | 0/12 |

The following tables compare r7 with the earlier designs.

| Supply at tt, 27 °C | Latency | Latency on `main` | `vref` / `vth` dip | Dip on `main` | Larger cold-start pin peak |
|---|---|---|---|---|---|
| 2.97 V | [4.2786 ns](../sim/tb_latency/records/2027-01-02-tb_latency-tt-vsup2p97-r7.txt) | [5.5077 ns](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup2p97.txt) | [0.429 / 5.425 mV](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-vsup2p97-r7.txt) | [1.552 / 24.462 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup2p97.txt) | 1.50671 V |
| 3.30 V | [3.9792 ns](../sim/tb_latency/records/2027-01-02-tb_latency-tt-vsup3p3-r7.txt) | [3.6441 ns](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p3.txt) | [0.463 / 5.473 mV](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-vsup3p3-r7.txt) | [1.511 / 24.681 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup3p3.txt) | 1.67428 V |
| 3.63 V | [3.7544 ns](../sim/tb_latency/records/2027-01-02-tb_latency-tt-vsup3p63-r7.txt) | [pre-asserted](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p63.txt) | [0.490 / 5.612 mV](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-vsup3p63-r7.txt) | [1.288 / 22.146 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup3p63.txt) | 1.84185 V |

At tt, 27 °C the worst latency improved by 1.23 ns at 2.97 V and rose by
0.34 ns at 3.30 V compared with `main`. All three r7 points meet 5 ns.
The reference and tap dips are smaller than on `main` at all three supplies. `XC4` cuts the
tap dip from [26.451 mV on r6](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-vsup2p97-r6-local.txt) to 5.425 mV at 2.97 V. #34 needs a row 3
excursion criterion before grading the collapse.
All nine tt cold starts passed the bias, enable, clear and 1.95 V ceiling checks.
The additional loaded records are linked by supply below.

| Temperature | 2.97 V | 3.30 V | 3.63 V |
|---|---|---|---|
| −40 °C | [pass](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-m40c-vsup2p97-r7.txt) | [pass](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-m40c-vsup3p3-r7.txt) | [pass](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-m40c-vsup3p63-r7.txt) |
| 125 °C | [pass](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-125c-vsup2p97-r7.txt) | [pass](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-125c-vsup3p3-r7.txt) | [pass](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-125c-vsup3p63-r7.txt) |

**At ss, 125 °C, row 6 misses the < 5 ns target at 2.97 and 3.30 V.**
The worst r7 case each time is code 11. All 12 envelope
cases at each supply have valid transitions and fall below 20 ns.

| Supply | `main` | r6 | r7 | r7 cases ≥ 5 ns | r7 idle current, code 00 |
|---|---|---|---|---|---|
| 2.97 V | [14.0082 ns](../sim/tb_latency/records/2027-01-02-tb_latency-before-ss-125c-vsup2p97-local.txt) | [5.7431 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup2p97-r6-local.txt) | [5.5102 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup2p97-r7.txt) | 11/12 | 27.353 µA |
| 3.30 V | [4.7889 ns](../sim/tb_latency/records/2027-01-02-tb_latency-before-ss-125c-vsup3p3-local.txt) | [5.3310 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p3-r6-local.txt) | [5.1182 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p3-r7.txt) | 4/12 | 30.172 µA |
| 3.63 V | [pre-asserted](../sim/tb_latency/records/2027-01-02-tb_latency-before-ss-125c-vsup3p63-local.txt) | [5.0232 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p63-r6-local.txt) | [4.8173 ns](../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p63-r7.txt) | 0/12 | 33.670 µA |

At 3.30 V, code 11 exceeds 5 ns from all three starts and code 10 from one.
On r6, changing only `XM8` back to 0.5 µm gives [4.6648 ns](../sim/tb_latency/records/2027-01-02-tb_latency-xm8-0p5-ss-125c-vsup3p3-local.txt)
with `XR2` still at 33 µm. This isolates a 0.6662 ns cost for the longer
pull-down. The difference against `main`, which also has a different
reference, is 0.5421 ns on r6 and 0.3293 ns on r7. At 3.63 V, `main` starts high for code 00 from
1.764 and 1.800 V, so it has no 12-case result. #90 keeps the sizing
trade open. #34 owns the full grid.

The [ss, 125 °C, 3.30 V loaded run](../sim/tb_ref_droop/records/2027-01-02-tb_loaded-ss-125c-vsup3p3-r7.txt)
passed cold start. During collapse, `vref` dipped 0.527 mV and `vth`
dipped 6.142 mV.

The [recovery comparison](../spec/decision-records/DR-008-threshold-reference-output-branch.md#supply-recovery)
shows that the uncapped r5 circuit (`5a7ecc64…`) latched after a 0.33 V
in-range sag at all three reviewed points. With C1 both pins stay quiet
there after a 100 ns hold. **r7 latched after a longer hold**, including at
[tt, 27 °C, rail 1.770 V](../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p6-sag600m-hold5000n-rail1p77-r7-local.txt), on a 0.60 V sag
from 3.60 V held for 5 µs, and at ff and fs, 125 °C, on a 0.66 V sag from 3.63 V held for 1 µs. The 0.33 V regression on r7 is described above.
In the [r7 headroom test](../sim/tb_supply_headroom/records/2027-01-02-tb_supply_headroom-tt-r7.txt),
a 0.1 V sag from 2.97 V produces 4.073–4.408 ns latency with VOH 1.441 V.
At 2.67 V all four codes miss the assertion threshold. Both low points are
outside row 2. #402 owns the waveform and broader coverage.

### Earlier #90 sizings

The `-r4` records name `ea4bafaa…`, the uncapped circuit with `M8` at 0.8 µm. With a 0.1 V supply sag from 2.97 V it
took [5.113–5.212 ns](../sim/tb_supply_headroom/records/2027-01-01-tb_supply_headroom-tt-r4.txt), over 5 ns (`main`
7.622–9.713 ns), with a 1.441 V high level against the 1.44 V floor.

The `-r3` records name `36eea8d5…`, the same npn stack before the comparator change. On it the PR #403
review measured 59.589 µA at ff and 52.804 µA at sf, both at 125 °C, 3.63 V.

Every figure in the rest of this section is **SIMULATED** on an earlier sizing, process corner
**tt** unless a row or bullet names another, ngspice-47 (one
thread), open_pdks `f6eeac7`, run on the batch fleet on 2027-01-01 unless the record's name ends in `-local`
([receipt](../sim/fleet-receipts/2027-01-01-temperature-grid.md)). Each paragraph
names its testbench; supply and temperature are in each row. "After" is
`detector_top.spice` `5fb1374d…`, the MOS-stack sizing that DR-008 has since replaced;
"before" is `b3d8fd32…`, the netlist on `main`. An earlier #90 sizing
(`92208727…`, the 2027-01-01 records without `-r2`) held the supply term but
moved its code-00 tap by 663 mV from −40 to 125 °C and flagged a healthy rail when
warm; it is superseded. No process-corner or Monte Carlo verdict is made:
#34, #35 and #166 own those.

### Row 5: static trip over temperature and supply (`sim/tb_threshold_accuracy`)

Code 00, nominal 1.728 V, window edge 1.764 V:

| temperature | supply | after | vs 1.728 V | before |
|---|---|---|---|---|
| −40 °C | 2.97 V | [1.70864 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup2p97-r2.txt) | -19.36 mV | [1.71478 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-m40c-vsup2p97-r2.txt) |
| −40 °C | 3.30 V | [1.71699 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup3p3-r2.txt) | -11.01 mV | [1.78327 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-m40c-vsup3p3-r2.txt) |
| −40 °C | 3.63 V | [1.72420 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup3p63-r2.txt) | -3.80 mV | [1.84301 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-m40c-vsup3p63-r2.txt) |
| 27 °C | 2.97 V | [1.72087 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup2p97-r2.txt) | -7.13 mV | [1.66489 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-vsup2p97-r2.txt) |
| 27 °C | 3.30 V | [1.72756 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p3-r2.txt) | -0.44 mV | [1.74043 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-vsup3p3-r2.txt) |
| 27 °C | 3.63 V | [1.73344 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p63-r2.txt) | +5.44 mV | [1.80791 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-vsup3p63-r2.txt) |
| 125 °C | 2.97 V | [1.72941 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup2p97-r2.txt) | +1.41 mV | [1.59862 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-125c-vsup2p97-r2.txt) |
| 125 °C | 3.30 V | [1.73645 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup3p3-r2.txt) | +8.45 mV | [1.68271 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-125c-vsup3p3-r2.txt) |
| 125 °C | 3.63 V | [1.74273 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup3p63-r2.txt) | +14.73 mV | [1.75975 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-125c-vsup3p63-r2.txt) |

Code 00 moves **34.09 mV** over the whole table, against 244.39 mV
before, and 12.57 mV over supply alone at 27 °C. The largest error of any code is
-19.36 mV (code 00, −40 °C, 2.97 V); all four codes are inside ±27 mV at all nine points.
The highest code-00 trip is 21.27 mV below the window edge. This is the tt
corner before any process or mismatch term, so it is not a row 5 verdict.

### Row 8: false flags over temperature and supply (`sim/tb_false_flag`)

Graded cases (W1–W5 on the envelope rail, W5 as an ideal step, the
netlist-derived settled level), all four codes:

| temperature | supply | after | before |
|---|---|---|---|
| −40 °C | 2.97 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup2p97-r2.txt) | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-m40c-vsup2p97-r2.txt) |
| −40 °C | 3.30 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup3p3-r2.txt) | [**flags asserted**](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-m40c-vsup3p3-r2.txt) |
| −40 °C | 3.63 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup3p63-r2.txt) | [**flags asserted**](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-m40c-vsup3p63-r2.txt) |
| 27 °C | 2.97 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup2p97-r2.txt) | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-vsup2p97-r2.txt) |
| 27 °C | 3.30 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p3-r2.txt) | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-vsup3p3-r2.txt) |
| 27 °C | 3.63 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p63-r2.txt) | [**flags asserted**](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-vsup3p63-r2.txt) |
| 125 °C | 2.97 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup2p97-r2.txt) | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-125c-vsup2p97-r2.txt) |
| 125 °C | 3.30 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup3p3-r2.txt) | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-125c-vsup3p3-r2.txt) |
| 125 °C | 3.63 V | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup3p63-r2.txt) | [zero flags](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-125c-vsup3p63-r2.txt) |

At ss, 125 °C, 3.3 V the netlist-derived W1 level, which the bench grades, also leaves the window (it
reaches 1.7515 V). Only the envelope W1 and W4 cases show an in-window false flag there.

The netlist-derived load-step excursion is reported, not graded: the LDO model
itself takes the rail to 1.5901 / 1.6061 / 1.6185 V at 2.97 / 3.3 / 3.63 V
(27 °C), outside the ±2 % window, so a flag there is not a false flag.


### Open misses on this sizing

Both occurred on `5fb1374d…`. The r6 results above cover both points on the full
detector with the original limits.

- **Row 8 at ss, 125 °C, 3.3 V: code 00 flags a healthy rail.** The slow corner raises the two
  gate-source voltages that set `vref`, and here the tap reaches the 1.764 V window edge.
  The full detector trips at
  [1.77867 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ss-125c-vsup3p3-local.txt), 14.67 mV
  inside the healthy window, and all four codes are 46.79 to 50.67 mV high. The PR #403 review
  measured `main` at 1.72156 V there and saw no graded flag; those `main` runs are not committed
  records. On this netlist [`tb_false_flag`](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p3-r2.txt) exits 4: a graded case asserts.
- **Row 11 at tt, 125 °C, 3.63 V: code 00 draws
  [56.421 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup3p63-local.txt)** against the < 50 µA target, flags idle (codes 01 / 10 / 11:
  44.828 / 41.651 / 40.050 µA). `main` draws
  [84.326 µA](../sim/tb_iq/records/2027-01-01-tb_iq-before-tt-125c-vsup3p63-r2.txt) there. The excess over the other codes is
  specific to code 00, whose trip is the closest to the 1.8 V rail. At ss, 125 °C, 3.63 V codes 00 and
  01 draw [82.959 and 50.518 µA](../sim/tb_iq/records/2027-01-01-tb_iq-ss-125c-vsup3p63-r2.txt). The bench exits 0 because it
  grades idleness, not the limit.

### Rows 6, 7, 9 and 10, and supply sag, at 27 °C

Row 6 latency (`sim/tb_latency`), worst of 12 envelope-rail cases:

| supply | after | before |
|---|---|---|
| 2.97 V | [4.039 ns](../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup2p97-r2.txt) | [5.508 ns](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup2p97.txt) |
| 3.30 V | [3.785 ns](../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p3-r2.txt) | [3.644 ns](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p3.txt) |
| 3.63 V | [3.597 ns](../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p63-r2.txt) | [no worst case](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p63.txt): `live` is already high before the droop in 3 of 12 cases |

At 3.3 V the worst case is 0.141 ns longer than on `main`. The trips are lower there, so the
bench's fixed droop depth gives less overdrive.

- **Supply sag** ([`sim/tb_supply_headroom`](../sim/tb_supply_headroom/records/2027-01-01-tb_supply_headroom-tt-r2.txt)): 3.696–4.011 ns at a static
  2.97 V and 4.434–4.567 ns with a 0.1 V sag. The
  [matching record of `b3d8fd32…`](../sim/tb_supply_headroom/records/2026-12-26-tb_supply_headroom-tt-r5.txt)
  reads 5.464–5.495 and 7.622–9.713 ns. With a 0.3 V sag, to 2.67 V and below row 2's range, all
  four codes still miss: `live` now rises, but only to 1.340 V, under the 1.44 V VOH floor. On
  `main` it does not rise at all.
- **Minimum width** ([`sim/tb_min_width`](../sim/tb_min_width/records/2027-01-01-tb_min_width-tt-r2.txt)): 10 and 50 ns droops flag at all four
  codes; the 2 ns stretch width does not.
- **Filter** ([`sim/tb_filter`](../sim/tb_filter/records/2027-01-01-tb_filter-tt-r2.txt)): reject width 0.590–0.600 ns, as before.
- **Flag logic** ([`sim/tb_flag_logic`](../sim/tb_flag_logic/records/2027-01-01-tb_flag_logic-tt-r2.txt)): both sequence checks pass.
- **Reference alone** (`sim/tb_ref_droop` at [2.97 V](../sim/tb_ref_droop/records/2027-01-01-tb_ref_droop-tt-vsup2p97-r2.txt) and
  [3.63 V](../sim/tb_ref_droop/records/2027-01-01-tb_ref_droop-tt-vsup3p63-r2.txt), [`sim/tb_threshold_select`](../sim/tb_threshold_select/records/2027-01-01-tb_threshold_select-tt-r2.txt)): `vref` is
  2.12579 V at 3.3 V and moves −5.559 / +5.146 mV at 2.97 / 3.63 V (`main`: 191.74 mV in total). It
  draws 9.907 µA at 3.3 V, against 6.836 µA in the superseded sizing.

### Row 11: idle current, rail at 1.8 V (`sim/tb_iq`)

| temperature | supply | codes 00 / 01 / 10 / 11, after | code 00, before |
|---|---|---|---|
| −40 °C | 2.97 V | [22.028 / 21.953 / 21.867 / 21.787 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-m40c-vsup2p97-r2.txt) | [30.670 µA](../sim/tb_iq/records/2027-01-01-tb_iq-before-tt-m40c-vsup2p97-r2.txt) |
| −40 °C | 3.30 V | [24.658 / 24.547 / 24.442 / 24.348 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-m40c-vsup3p3-r2.txt) | [71.756 µA](../sim/tb_iq/records/2027-01-01-tb_iq-before-tt-m40c-vsup3p3-r2.txt) |
| −40 °C | 3.63 V | [27.370 / 27.151 / 27.020 / 26.912 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-m40c-vsup3p63-r2.txt) | code 00 not idle |
| 27 °C | 2.97 V | [27.045 / 26.380 / 25.942 / 25.711 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup2p97-r2.txt) | [33.500 µA](../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup2p97.txt) |
| 27 °C | 3.30 V | [30.494 / 29.238 / 28.628 / 28.336 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup3p3-r2.txt) | [45.097 µA](../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup3p3.txt) |
| 27 °C | 3.63 V | [35.923 / 32.245 / 31.347 / 30.974 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup3p63-r2.txt) | code 00 not idle |
| 125 °C | 2.97 V | [39.051 / 36.884 / 35.159 / 34.008 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup2p97-r2.txt) | [38.771 µA](../sim/tb_iq/records/2027-01-01-tb_iq-before-tt-125c-vsup2p97-r2.txt) |
| 125 °C | 3.30 V | [45.122 / 40.572 / 38.348 / 36.999 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup3p3-r2.txt) | [49.486 µA](../sim/tb_iq/records/2027-01-01-tb_iq-before-tt-125c-vsup3p3-r2.txt) |
| 125 °C | 3.63 V | [**56.421** / 44.828 / 41.651 / 40.050 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup3p63-r2.txt) | [84.326 µA](../sim/tb_iq/records/2027-01-01-tb_iq-before-tt-125c-vsup3p63-r2.txt) |

All four codes are below 50 µA at eight of the nine points. Code 00 draws less than `main` wherever
both idle **except at 125 °C, 2.97 V**, where it draws 0.280 µA more. DR-007 clause 3 allows no
increase at a matched point, so that is a miss too.

### Rows 3 and 10: loaded collapse and cold start (`sim/tb_ref_droop/run_loaded.sh`)

Code 00, rail 1.8 → 0.9 V in 5 ns. Dips are from the value before the collapse. `live` is the
minimum while the rail rises from cold, then the maximum once it is up.

| temperature | supply | `vref` dip | `vth` dip | `live` rising / up | `vref` / `vth` dip, before |
|---|---|---|---|---|---|
| −40 °C | 2.97 V | [3.238 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-m40c-vsup2p97-r2.txt) | 24.916 mV | 1.507 V / 0.126 mV | no record |
| −40 °C | 3.30 V | [3.5 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-m40c-vsup3p3-r2.txt) | 21.976 mV | 1.674 V / 0.147 mV | no record |
| −40 °C | 3.63 V | [3.775 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-m40c-vsup3p63-r2.txt) | 22.238 mV | 1.842 V / 0.167 mV | no record |
| 27 °C | 2.97 V | [3.283 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup2p97-r2.txt) | 26.194 mV | 1.507 V / 0.135 mV | 1.552 / 24.462 mV |
| 27 °C | 3.30 V | [3.521 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p3-r2.txt) | 24.426 mV | 1.674 V / 0.156 mV | 1.511 / 24.681 mV |
| 27 °C | 3.63 V | [3.765 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p63-r2.txt) | 24.685 mV | 1.842 V / 0.177 mV | 1.288 / 22.146 mV |
| 125 °C | 2.97 V | [3.625 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-125c-vsup2p97-r2.txt) | 27.915 mV | 1.507 V / 0.141 mV | no record |
| 125 °C | 3.30 V | [3.869 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-125c-vsup3p3-r2.txt) | 27.177 mV | 1.674 V / 0.163 mV | no record |
| 125 °C | 3.63 V | [4.081 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-125c-vsup3p63-r2.txt) | 27.22 mV | 1.842 V / 0.185 mV | no record |

The bench applies no limit to these excursions, so they characterize row 3 and do not pass it.
The core starts from a cold supply and `live` is high while the rail rises at all nine points, as
row 10 requires. In the collapse `vref` dips two to three times as far as on `main` at 27 °C; the
`vth` dip differs by less than 2.6 mV either way. The 27 °C baselines are the `2027-01-01-tb_loaded-before-*` records.

Single-run probe, **not a committed bench record**: when the isolated reference's supply falls
from 2.97 to 2.67 V in 10 ns, `vref` dips 108 mV, against 106 mV for the `main` core and 190 mV for
the superseded sizing. [#402](https://github.com/2AMLogic/sky130-droop-detector/issues/402) owns the
committed supply-transient case.

## Row 6 sizing at the 2.97 V supply corner (#77, 2026-11-14)

Every figure here is **SIMULATED**, single corner **tt / 27 C**, ngspice-47,
`klt 0.9.2.dev1022`, open_pdks `f6eeac7`. No corner or Monte Carlo verdict is
made; #34 and #35 own those campaigns. The named testbench and supply are given
for each figure.

### What the 2.97 V latency miss actually was

Measured against the pre-resize netlist (`sim/tb_supply_headroom` stimulus,
l0, latency defined as in spec row 6), splitting "less overdrive" from
"weaker bias" by driving each independently:

| supply | rail driven to | effective overdrive | `live` latency | comparator `flag` |
|---|---|---|---|---|
| 3.30 V | 1.628 V (bench) | 100.3 mV | 4.128 ns | 2.217 ns |
| 3.30 V | 1.70112 V | 27.4 mV | 6.121 ns | 4.214 ns |
| 2.97 V | 1.55536 V | 100.0 mV | 4.976 ns | 2.827 ns |
| 2.97 V | 1.628 V (bench) | 27.4 mV | 7.351 ns | 5.206 ns |

`threshold_ref`'s tap moves with the detector supply (`vth` 1.72852 V at 3.3 V
-> 1.65536 V at 2.97 V, -73.2 mV, about 0.24 V/V), while the bench's droop
target is fixed at *nominal* threshold - 100 mV. So at 2.97 V the stimulus
delivers 27.4 mV of real overdrive, not the 100 mV spec row 6 names as its
binding condition. Of the 3.223 ns lost between the first and last rows,
**1.993 ns (62 %) is the shrunken overdrive, 0.848 ns (26 %) is the
comparator's own supply-dependent bias, and 0.382 ns (12 %) is the
interaction.** The reference's supply coefficient, not comparator speed, is
the larger term; it is row 5 / #76 work and is out of scope here.

### The four non-asserting cases are not a level-limiter failure

At a 2.97 V supply sagging 0.3 V to 2.67 V the comparator output never moves
(`flag` max **19.6 uV**), while `vlim` holds at **1.45631 V**, above the
1.44 V VOH floor. The reason is the same reference drift: at 2.67 V the taps
have fallen to 1.57748 V (l0) and 1.46443 V (l3), while the bench drives the
rail only to 1.628 V and 1.484 V respectively — **the rail never crosses the
threshold, so not asserting is correct behaviour for the reference the
comparator is given.** Resizing the comparator or the limiter cannot change
this, and this sizing does not: still 4 of 32 cases, the same four.

### Where the 7.351 ns went (pre-resize, 2.97 V, l0)

| stage | cumulative | share |
|---|---|---|
| first stage to `o1` 50 % | 3.484 ns | 47 % |
| comparator inverter chain to `flag` | 5.206 ns | 23 % |
| glitch filter to `flag_f` | 6.109 ns | 12 % |
| `flag_logic` to `live` | 7.351 ns | 17 % |

The first stage dominated because `o1` is an RC node that must traverse about
1.29 V of the dead zone the 145 mV standing input imposes on it, with only the
small current imbalance a 27 mV overdrive produces. Shrinking the second-stage
inverter **at a fixed W_p/W_n ratio** cuts that node's capacitance without
moving its trip point (and so without moving the comparator's offset), and also
removes the crowbar current it drew with `o1` sitting mid-rail. Raising the
tail buys the rest — measured, with a negative control, in *How the tail
multiplier reaches ngspice* below. The glitch filter is row 9's and was not
touched.

### Sizings tried (spec row 6 target < 5 ns; spec row 11 target < 50 uA)

Latency is `sim/tb_supply_headroom`'s 2.97 V static-supply case at all four
levels; Iq is code 00/01/10/11 at 3.3 V. The committed and chosen rows are from
the committed records named below; the two intermediate rows are from a
single-corner exploration harness, **not** from a committed bench record.

| comparator tail | 2.97 V latency l0..l3 (ns) | 3.3 V worst (ns) | Iq code 00/01/10/11 (uA) | row 6 < 5 ns? | Iq <= 2026-11-05 at every code? |
|---|---|---|---|---|---|
| committed 2026-11-05 (old sizing) | 7.351 / 7.756 / 7.489 / 7.543 | 4.959 | 51.592 / 39.364 / 38.066 / 37.713 | no | baseline |
| `mult`=4, rest as chosen (harness) | 5.342 / 5.385 / 5.428 / 5.459 | 3.624 | 43.599 / 38.761 / 37.938 / 37.665 | **no** | **yes** |
| `mult`=5, rest as chosen (harness) | 4.940 / 4.978 / 5.012 / 5.034 | 3.349 | 45.454 / 41.249 / 40.477 / 40.211 | no (l2, l3) | no |
| **`mult`=6 — chosen** | **4.668 / 4.696 / 4.725 / 4.742** | **3.191** | **47.576 / 43.767 / 43.023 / 42.757** | **yes** | **no (codes 01/10/11)** |

Also tried and rejected: widening the input pair `M3`/`M4` to W=12 made it
*worse* (7.970 ns at 2.97 V l0) — the added capacitance on `o1` and `d1`
outweighs the extra gm. Narrowing only the mirror (`M5`/`M6` W=2) at the old
stage-2 sizing was latency-neutral.

**No sizing in this space satisfies both halves of the criterion.** The chosen
row trades about +4.4 to +5.0 uA at the three non-binding codes for -4.0 uA at
code 00, which is the only code that was over the row 11 target: all four codes
are now inside `< 50 uA`, where before code 00 sat at 51.592 uA. The `mult`=4
row is the alternative that holds every code at or below the 2026-11-05 figures
and misses row 6 at 2.97 V by 0.34 to 0.46 ns.

### How the tail multiplier reaches ngspice (and the control that proves it)

`M2`'s `mult` is the one attribute in this design whose path from schematic to
simulated device is not obvious by eye, so it is recorded here. Reviewing this
by grepping an instance's **first** line will show the multiplier missing and
the tail looking 1:1 with the bias leg — it is not.

`klt netlist` emits a device instance's parameters wrapped onto a `+`
continuation line, and the multiplier lands there, as **both** forms:

```
XM2 tl nb gnd gnd sky130_fd_pr__nfet_g5v0d10v5 L=1 W=2 nf=1 ad=0.58 ... sd=0
+ mult=6 m=6
```

Of the two, **`m=` is the one that acts**: it is ngspice's own subcircuit
multiplier on the `X` instance. The vendor `mult=` is inert for these devices —
`sky130_fd_pr__{n,p}fet_g5v0d10v5` declares `.param ... mult = 1` but never
passes it to the inner MOSFET (no `m = {mult}` on the `m...` line), so a
netlist carrying only `mult=N` would simulate a 1x device. Both forms are
present in every netlist here, so the schematic, the netlist and the simulated
circuit agree; `klt netlist --check` reports `match`, which for this attribute
is correct. Consequences to keep in mind: grep an instance's first line only,
or diff with a `^XM` anchor, and a multiplier change is invisible (the header
line is byte-identical before and after); and the inert `mult=` must not be
read as the acting one. Filed upstream as a generic tool-surface gap
(2AMLogic/klayout-tools#5687).

**Negative control** (SIMULATED, tt / 27 C, ngspice-47, `klt 0.9.2.dev1024`,
open_pdks `f6eeac7`; exploration harness — the chosen sizing with only
`XM2`'s `m=` forced to 1, **not** a committed bench record, and its
`netlist_sha256` therefore does not match `design/detector_top.spice`):

| `XM2` multiplier | 2.97 V latency l0..l3 (ns) | Iq code 00/01/10/11 (uA) |
|---|---|---|
| `mult=6 m=1` (multiplier defeated) | 10.564 / 10.685 / 10.821 / 10.927 | 44.321 / 32.258 / 30.622 / 30.156 |
| `mult=6 m=6` (committed) | 4.668 / 4.696 / 4.725 / 4.742 | 47.576 / 43.767 / 43.023 / 42.757 |

Defeating the multiplier alone costs **5.9 to 6.2 ns** of latency and removes
**11.5 uA** at code 01, so the 6x tail is load-bearing for row 6 and is the
source of the row 11 rise at the three non-binding codes. The converse
control confirms which form acts: `mult=1 m=6` reproduces the committed Iq at
all four codes exactly (47.576 / 43.767 / 43.023 / 42.757 uA), so the vendor
attribute contributes nothing and `m=` does the work.

This also separates the two halves of the Iq change, at a fixed 2.97 V /
3.3 V stimulus:

| step | code 00 | code 01 | code 10 | code 11 |
|---|---|---|---|---|
| 2026-11-05 sizing, tail `m=4` | 51.592 | 39.364 | 38.066 | 37.713 |
| + mirror / stage-2 / output resize (tail still `m=4`) | 43.599 | 38.761 | 37.938 | 37.665 |
| + tail `m=4` -> `m=6` (chosen) | 47.576 | 43.767 | 43.023 | 42.757 |

The resizing takes **-7.99 uA** at code 00 and almost nothing (-0.6 to -0.05 uA)
at the others — the second-stage crowbar it removes is largest at the highest
tap. The tail step then adds **+3.98 to +5.09 uA** at every code. That is the
trade the chosen row makes, and why code 00 falls while 01/10/11 rise.

The `mult`=4 harness row above was re-derived independently on 2026-11-14 at
this sizing: **5.342 / 5.382 / 5.426 / 5.455 ns** and Iq **43.599 / 38.761 /
37.938 / 37.665 uA** — the Iq figures reproduce exactly and the latencies to
within 4 ps of the row as tabulated.

### The 3.63 V supply corner

Spec row 2 names 3.63 V and no committed record covered it, so
`sim/tb_supply_headroom` gained `SUPPLIES_OVERRIDE` / `LEVELS_OVERRIDE` (the
graded default set is unchanged; the record's case total is now computed from
the sets actually run). Record:
`sim/tb_supply_headroom/records/2026-11-14-tb_supply_headroom-tt-3p63V-probe.txt`.

- **Row 10 holds.** Highest output anywhere at 3.63 V, l3 droop: `sticky`
  **1.81181 V** (this sizing) vs **1.80169 V** (pre-resize) — +10 mV, against
  the 1.95 V ceiling, so 138 mV of margin. `live` max 1.80794 V, `voh`
  1.68894 V, latency 2.605 ns. The limiter-loading change does not approach the
  ceiling.
- **A pre-existing row 5 / row 8 problem is exposed at 3.63 V, and is not
  this issue's.** `vth` at code 00 rises to **1.79409 V** at a 3.63 V supply,
  inside the LDO +-2 % window (1.764-1.836 V), so the code-00 trip point sits
  **above** the nominal 1.8 V rail: 1.80929 V with this sizing, **1.81561 V
  before it**. Both assert `live` continuously with the rail at nominal, which
  is why the l0 case of the 3.63 V probe exits 3 (its latency `.meas` finds no
  rising edge — the bench failing closed, correctly). This sizing improves it
  by 6.3 mV and cannot fix it: the cause is `threshold_ref`'s supply
  coefficient. Filed as #83.

### Input-pair sizing for row 5 mismatch (#167, 2026-12-23)

Every figure here is **SIMULATED**. The fleet record is tt_mm / 27 C / 3.3 V,
code 00, 300 mismatch draws from seed 20261105 on the batch fleet. The local
records are single corner tt / 27 C with ngspice-47. The
[sizing record](../sim/tb_threshold_mc/records/2026-12-23-sizing/README.md)
includes the per-device variance split that motivated the wider pair.

The row 5 error budget (`row5-error-budget.md` §8) requires device mismatch to
shrink by at least 27 % before any untrimmed route to ±27 mV at 3σ can close.
The input pair carried 48 % of the code-00 trip variance and the ladder 4 %,
so the pair was widened: `M3`/`M4` W 4 -> 16 at L=0.5, 12 um² of gate area,
every other device unchanged. The fleet simulated the same `detector_top.spice`
committed on 2026-12-23 (SHA-256 `e033d5e3…`). The centred 3σ of 24.711 mV
belongs to that detector. The r6 detector (`711d3396…`) has a different
reference and comparator. Its mismatch campaign remains open under #35 and
#166, including the [`XR8` and npn contributions](../spec/decision-records/DR-008-threshold-reference-output-branch.md#what-this-does-not-settle).

| code 00, tt_mm, 27 C, 3.3 V | pair 4/0.5 um | pair 16/0.5 um |
|---|---|---|
| σ (mV) | 11.784 | 8.237 (−30.1 %) |
| 3σ, mean centered (mV) | 35.352 | 24.711 (fits ±27 mV by 2.289 mV) |
| signed mean error (mV) | +13.616 | +12.593 |
| upper 3σ excursion untrimmed (mV) | +48.968 | +37.304 (10.304 mV over) |

**The cost is row 6 at the 2.97 V supply.** The wider pair loads `d1` and
`o1` with four times the drain area and runs at a lower overdrive for the same
tail current, which is the mechanism behind the W=12 rejection tabulated
above. Comparator-only latency rose 0.885 -> 1.396 ns at the 1.728 V tap.
Whole detector, `tb_supply_headroom`, 2.97 V, l0..l3: **4.668 / 4.696 / 4.725 /
4.742 -> 5.754 / 5.762 / 5.780 / 5.784 ns**, so the row 6 sizing above no
longer holds its target at that supply. At 3.3 V the row 6 target still holds
(`tb_latency` worst 3.191 -> 3.869 ns, ideal step 3.542 -> 4.241 ns). The
other rows did not change tier: Iq 46.738 / 44.091 / 43.309 / 42.971 uA at
codes 00/01/10/11, all under 50 uA; 10 and 50 ns droops still assert at every
level and the 2 ns stretch, which only l0 reached before, is now reached by
none; `tb_false_flag` still reports zero flags. The 2 ns change is a
consequence of the same slower first stage and is reported, not graded.

The resize did not touch the layout: `layout/comparator` and `layout/detector_top`
kept the 4 um pair, and their LVS reports, re-run against this netlist on
2026-12-24 (#342), recorded `mismatch` with 8 errors each. The pair was redrawn
at W=16 the same day (#344). Both LVS reports then recorded `match` with
0 errors against that netlist. The r6 layout redraw remains open under #399.

### Records superseded by this sizing

`sim/` is append-only. A record usually carries the hash of the netlist it
simulated, under `netlist_sha256`, or under a `*_netlist_sha256` sibling key
when the bare key cannot name the netlist unambiguously
(`tb_rail_model_check` records the vendored `sky130-ldo` netlist as
`ldo_netlist_sha256`). The test is one-way:
a hash that no longer matches the committed netlist it names (e.g.
`design/detector_top.spice`) is self-evidently superseded, but a match
proves nothing more and cannot rank two records of one bench — both
`tb_rail_model_check` records carry the same matching `ldo_netlist_sha256`,
so take the newest; README's Reproduce table cites its 2026-11-15 record.
Three committed records predate hash emission for their bench and carry
none: `sim/smoke/records/2026-10-17-smoke-tt.txt`,
`sim/smoke/records/2026-11-15-smoke-tt.txt` (recorded by the ngspice
thread-policy change before its runner declared its netlist) and
`verification/flag_logic/records/2026-11-05-flag_logic-tt.txt`. The last is
historical: it predates this sizing, and
`verification/flag_logic/records/2026-12-25-flag_logic-tt.txt` (with hashes,
negative controls included) supersedes it;
`tests/test_flag_logic_record_fresh.py` fails when the newest record of that
check no longer matches its netlists or checker. Smoke's hashless pair ranks
by date, the only basis it has; README cites the newer 2026-12-07 record,
which carries a matching `netlist_sha256`. Since 2026-11-15 their runners
declare their netlists, so later records carry hashes. Re-run at this
sizing on 2026-11-14: `tb_supply_headroom`, `tb_latency`, `tb_iq`,
`tb_comparator`, `tb_min_width`, `tb_filter`, `tb_flag_logic`,
`tb_false_flag`, `tb_threshold_accuracy`. **Not** re-run:
`sim/tb_threshold_mc` (36 `klt sim` requests to the batch fleet; Monte Carlo
is out of scope here and belongs to #35), and `tb_ref_droop` /
`tb_threshold_select`, which exercise `threshold_ref.spice` only and are
unaffected.

Re-run on 2026-12-23 at the input-pair sizing above (`detector_top.spice`
`e033d5e3…`): `tb_supply_headroom`, `tb_latency`, `tb_iq`, `tb_comparator`,
`tb_min_width`, `tb_filter`, `tb_flag_logic`, `tb_false_flag` and
`tb_threshold_accuracy`, each under `records/2026-12-23-<bench>-tt.txt`. The
2026-11-14 records of those nine benches name `c6307eb1…` and are superseded
for the detector. The code-00 mismatch before and after is the fleet record
`sim/tb_threshold_mc/records/2026-12-23-fleet-comparison/README.md`; the
full corner campaign (`tb_threshold_mc`, 216 groups) is #166's and has not
been re-run on this netlist.

Re-run on 2027-01-01 at the compensated reference as sized by DR-008
(`detector_top.spice` `5fb1374d…`, `threshold_ref.spice` `476bcad3…`), on the batch
fleet, each under `records/2027-01-01-…-r2.txt`: `tb_threshold_accuracy` and
`tb_false_flag` at −40 / 27 / 125 °C and 2.97 / 3.3 / 3.63 V, `tb_latency` at the three
supplies, and `tb_supply_headroom`, `tb_min_width`, `tb_filter`, `tb_flag_logic`,
`tb_ref_droop` and `tb_threshold_select` at their default corner. `tb_iq` and the loaded
`tb_ref_droop` fixture cover the same nine points, and three benches the ss / 125 °C misses.
`verification/flag_logic` has a 2027-01-01 single-corner record from the dispatch host.
Earlier records of those benches name `b3d8fd32…` or `3bbe5a2a…` and are
superseded for the detector. `tb_comparator` exercises `comparator.spice`
only and is unaffected. **Not** re-run: `tb_threshold_mc` (#35, #166) and
`tb_rail_model_check`, which simulates the `sky130-ldo` netlist and no
detector netlist.

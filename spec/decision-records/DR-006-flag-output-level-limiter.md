# DR-006 — Independent compensated voltage dividers for the flag outputs

**Proposed, 2026-12-26, issue #366.** Ratification follows DR-001’s operator
merge procedure. This decision changes the schematic implementation of
`flag_logic`. Row 10 requires VOH ≥ 1.44 V, VOL ≤ 0.36 V and a maximum pin
voltage of 1.95 V at the assumed 100 fF load. All results here are pre-layout
simulations with the pinned SKY130A models.

## Decision

Give each pin a full-swing CMOS driver followed by a compensated divider.
The set-dominant latch still runs from the detector supply. A high `live_in`
sets it, a subsequent active-high clear resets it, and `live` follows the
filtered condition independently of the latch. [Schematic](../../design/flag_logic.sch)

| Component | Implementation | Function |
|---|---|---|
| Full-swing drivers | M19/M20 for `live`, M21/M22 for `sticky`, W = 48/20 µm, L = 0.5 µm | Drive the upper divider terminals from `vdd33` or ground. M17/M18 drive the sticky inverter gates at W = 8/4 µm. |
| DC dividers | R1/R2 and R3/R4, xhigh poly, W = 1.41 µm, L = 100/103 µm | The pin-high fraction is approximately 103/203. When the driver goes low both ends of the resistor pair return to ground. |
| Edge compensation | Across each upper resistor, two 18.8 × 18.8 µm MIM units. Across each lower resistor, two 18 × 18 µm units. | On an edge the pin follows the fraction `Cupper / (Cupper + Clower + Cload)`. The extra upper area compensates for the external pin capacitance. |

Each transition draws charge from its own driver. Repeated clears therefore
need no recovery interval for a shared bias rail. Once a pulse ends, each
pin relaxes to its own resistive divider voltage. This design uses 18 MOS
instances, four resistor instances and four capacitor instances.

**Interface assumption.** The receiver is a capacitive CMOS input. The output
resistance is about 75 kΩ at TT / 27 °C, inferred from the 3.30 V static
high-state current and the divider ratio. With approximately 2.7 pF of
divider compensation, recovery from a capacitive-division error takes
roughly 200 ns. Added external capacitance lowers the initial high and
raises the initial low on release; a DC load also shifts the settled high.

The schematic load budget for characterization across the 45-point box is
**100 fF total per pin** (spec assumption). This includes the receiver and
any capacitance added by its interconnect, pad and extracted layout beyond
the schematic model. The capacitive division ratio must be co-designed with
the declared load. Extra capacitance within a single-corner passing sweep is
insufficient to establish an extracted or mismatch-qualified allowance.
Receiver leakage also needs checking when the consumer is declared (#368).

## Pin-load sensitivity

[The dedicated load bench](../../sim/tb_flag_logic/run_loads.sh) drives both
pins with equal, purely capacitive external loads of 100–1000 fF. The
block probe holds set for 1 µs, then holds sticky and clears it separately.
It checks both pins for VOH ≥ 1.44 V from 5 ns after set until release or
clear, VOL ≤ 0.36 V from 5 ns after release or clear, and peak ≤ 1.95 V
throughout. The 5 ns window is a diagnostic of fast valid pin levels.
Row 10 has no independent 5 ns setup-time bound. The detector probe uses
the row 6 envelope stimulus and the level-00 10 ns rail droop.

At TT / 27 °C / 2.97 V the slower/lower of the two pins gives the following
simulated high levels (time relative to the filtered input set edge).

| Load per pin | +5 ns | +20 ns | +100 ns | +1000 ns | Later pin reaches VOH |
|---:|---:|---:|---:|---:|---:|
| 100 fF | 1.4866 V | 1.4879 V | 1.4938 V | 1.5065 V | 1.56 ns |
| 180 fF | 1.4469 V | 1.4509 V | 1.4678 V | 1.5061 V | 1.84 ns |
| 200 fF | 1.4374 V | 1.4419 V | 1.4615 V | 1.5059 V | 13.67 ns |
| 250 fF | 1.4139 V | 1.4199 V | 1.4458 V | 1.5056 V | 79.52 ns |
| 500 fF | 1.3075 V | 1.3193 V | 1.3716 V | 1.5033 V | 272.71 ns |
| 1000 fF | 1.1363 V | 1.1555 V | 1.2422 V | 1.4958 V | 488.61 ns |

The largest tested TT minimum-supply load satisfying the fast level
diagnostic on both pins is 180 fF; the next tested load, 200 fF, fails it.
The SS / 125 °C and SF / 125 °C probes at 2.97 V have the same tested
passing limit. At TT / 27 °C / 3.30 V, TT / 27 °C / 3.63 V and
FS / −40 °C / 3.63 V the largest tested block passing load is 500 fF;
1000 fF fails the diagnostic. These six spot conditions characterize the
load sensitivity. The lowest demonstrated fast-level load limit among
them is 180 fF.
At 200 fF the 10 ns level-00 droop still reaches 1.4544 V on live; by
250 fF the live peak is only 1.4309 V and the held sticky minimum is
1.4196 V. The slow resistive recovery can hide a pin-level failure even
when the 50% crossing used for latency is prompt.

At TT / 27 °C / 3.30 V, 500 fF per pin is the largest tested load passing
the block diagnostic, the level-00 10 ns capture and the <5 ns row 6
latency target across the four codes and three start points. The worst
latency at 500 fF is 3.6742 ns, the 10 ns live peak is 1.4733 V and the
held sticky minimum is 1.4672 V. At 1000 fF, the worst 50% crossing is
still 3.7025 ns, but the 10 ns live peak is only 1.2845 V.

There is **no demonstrated maximum load meeting both row 6 and row 10
across the rated supply box**. The detector already misses the row 6
target at 100 fF and 2.97 V (5.466 ns for code 00 from 1.8 V in this
load probe). At 3.63 V the level-00 flag is already
asserted before the droop (at 90 ns, flag_f = 3.63 V and live = 1.84184 V
at 100 fF), consistent with the existing threshold
reference/comparator issue [#83](https://github.com/2AMLogic/sky130-droop-detector/issues/83)
and [#90](https://github.com/2AMLogic/sky130-droop-detector/issues/90).
The [base probe](../../sim/tb_flag_logic/records/2026-12-26-divider/high-supply-baseline.md)
reproduces this upstream assertion. A false initial high precludes grading
a valid rising-edge latency at that supply.

[Load sweep record](../../sim/tb_flag_logic/records/2026-12-26-divider/loads.txt)

## Why the limiter changed

The original diode string and follower produced a 1.2315–1.9921 V static
rail. Sixteen of 45 process, temperature and supply combinations violated
a pin bound. The first regulated divider fixed those static levels but let a
load burst drive the feedback loop upward. The next clear could push the
pin above its ceiling. [Original screen](../../sim/tb_flag_logic/records/2026-12-26-tb_flag_logic-pvt-screen.txt)

Closing the loop on an unloaded replica and giving each output its own
reservoir eliminated that load feedback. It also made sustained output
current depend on the separately biased followers. On reviewed head
`0c8a133`, the maximum `sticky` voltage on events 1, 3 and 5 was 1.46696,
1.42485 and 1.39819 V at TT / 27 °C / 2.97 V. The latch remained set.
The same revision drew 51.724 µA at idle at 3.32 V, code 00. Raising the
continuous follower current would spend more of the row 11 budget. The
compensated dividers remove the followers, sinks, replica and compensation
loop. [Review and reproduction fixture](https://github.com/2AMLogic/sky130-droop-detector/pull/370)

## Electrical evidence

- **Levels across PVT.** Independent local execution of the production static,
  dynamic and divider-bypass decks covered all 45 points at 100 fF per pin.
  The static high spanned 1.5065–1.8420 V and reached 1.8418 V on both pins
  at TT / 27 °C / 3.63 V. The worst static low was 3.91 µV and the highest
  switching peak was 1.8631 V. The bypass exceeded 1.95 V, and the nominal
  dynamic maxima agreed with the standalone sequence. The Batch submission
  returned `batch_launch_credentials` before any worker started. The canonical
  retry with KLT 0.10.12 and the runner's 600 s capacity wait was refused at
  submission preflight because the provisioner was unavailable (zero jobs).
  Issue [#373](https://github.com/2AMLogic/sky130-droop-detector/issues/373) was
  opened for the canonical submission on a provisioned submit host. On
  2026-12-27 that screen ran there as seven Spot jobs on `main` `b46e98a`,
  each worker verifying the pinned model library and the submitted netlist:
  all 45 points graded within bounds, with the static high spanning
  1.5065–1.8420 V, the worst static low at 3.91 µV and the highest switching
  peak at 1.8631 V, every point row equal to the local result; the bypass
  control reached 3.3201 V (detected) and the nominal dynamic maxima agreed
  with the standalone sequence. A first submission that lost `dyn_3p63` to
  `batch_no_capacity` is kept as an explicitly incomplete 30-point record.
  [Point-by-point local results](../../sim/tb_flag_logic/records/2026-12-26-divider/pvt.txt) · [Failed Batch retry record](../../sim/tb_flag_logic/records/2026-12-26-divider/batch-retry.md) · [Canonical fleet record](../../sim/tb_flag_logic/records/2026-12-27-tb_flag_logic-pvt-screen.txt) · [Retained receipts and worker reports](../../sim/tb_flag_logic/records/2026-12-27-tb_flag_logic-pvt-screen-fleet/README.md) · [Incomplete first submission](../../sim/tb_flag_logic/records/2026-12-27-tb_flag_logic-pvt-screen-partial.txt)
- **Device mismatch.** The final circuit was simulated in the pinned
  `tt_mm` section at 27 °C with independent per-instance mismatch and
  100 seeded samples at each supply endpoint. All 200 draws stayed within
  the pin bounds. The minimum high measured from 8 ns after the set edge
  was 1.48618 V at 2.97 V. The highest transient peak was 1.87207 V at
  3.63 V. The sample standard deviations of settled `live` / `sticky` were
  3.89 / 3.44 mV at 2.97 V and 4.42 / 5.01 mV at 3.63 V. These finite
  samples characterize the schematic at the two stated operating points.
  [Mismatch results](../../sim/tb_flag_logic/records/2026-12-26-divider/mismatch.txt) · [Deck, model scope and reproduction](../../sim/tb_flag_logic/records/2026-12-26-divider/README.md)
- **Repeated events.** The assembled detector was driven through 20 level-00
  droops spaced 100 ns apart at TT / 27 °C / 2.97 V. During the held interval
  after each recovery, the lowest `sticky` was 1.4965 V. After each clear,
  the highest was 0.01564 V. Across the existing 40-droop train the lowest
  per-event `live` peak was 1.50472 V. The burst-then-clear case peaked at
  1.86021 V on `sticky` at FS / 125 °C / 3.63 V. All six regressions passed.
  [Level regressions](../../sim/tb_flag_logic/records/2026-12-26-tb_flag_logic-levels-r4.txt)
- **Row 6.** On the level-00, steady-supply headroom bench, the stage delay
  from `flag_f` to `live` uses each node's rising 50% crossing between its own
  85 ns and 160 ns levels. At 3.30 V, stage and end-to-end delays were 0.4769
  and 3.1923 ns. At 2.97 V they were 0.5302 and 5.4637 ns. The latter exceeds
  the 5 ns target by 0.4637 ns. The base and reviewed stage delays at 2.97 V
  were 0.8192 and 0.9465 ns. The four 2.97 V cases with an additional
  assumed 0.30 V sag still miss detection. [Stage-delay probe](../../sim/tb_supply_headroom/records/2026-12-26-tb_supply_headroom-stage-r5.txt) · [Assembled headroom cases](../../sim/tb_supply_headroom/records/2026-12-26-tb_supply_headroom-tt-r5.txt)
- **Row 11.** The final block contributes 0.000039–0.013293 µA in the idle
  window across the 45 points. At nominal conditions, set, hold and idle
  draw 22.023, 11.012 and 0.0000695 µA respectively. Both flags high draw up
  to 24.258 µA across the box. At TT / 27 °C the assembled detector's four
  idle currents (codes 00 through 11) are 45.097 / 42.450 / 41.667 / 41.330 µA
  at 3.30 V and 46.984 / 43.093 / 42.216 / 41.857 µA at 3.32 V. At the
  latter supply the base drew 48.646 µA on code 00 and the reviewed circuit
  51.724 µA. Row 11 still needs whole-detector evidence at the other corners.
  [3.30 V](../../sim/tb_iq/records/2026-12-26-tb_iq-tt-r5.txt) · [3.32 V](../../sim/tb_iq/records/2026-12-26-tb_iq-tt-3p32-r5.txt)

## Physical verification

Since 2026-12-27 (#368) the flag layout and the assembled GDS carry this
26-device implementation: both LVS reports `match` the committed netlists
(`design/flag_logic.spice` `23af072f…`, `design/detector_top.spice`
`b3d8fd32…`), the dated allowances are gone from the guards, and the
assembly's row 12 figure is re-measured in
[DR-003](DR-003-detector-area.md). Extracted (post-layout) verification of
the divider levels against this layout remains open. [Flag layout status](../../layout/flag_logic/README.md) · [Assembly status](../../layout/detector_top/README.md)

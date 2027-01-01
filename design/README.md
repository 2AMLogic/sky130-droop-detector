# design

- `threshold_ref.sch` — threshold reference and four-level tap network with a
  2-bit select (`s1 s0`: 00 → 4%, 01 → 6%, 10 → 9%, 11 → 12% below 1.8 V,
  i.e. 1.728 / 1.692 / 1.638 / 1.584 V). Generated from the 3.3 V detector
  supply through the self-biased beta multiplier adopted in DR-007 and DR-008. M19 and
  the four parallel M20 devices develop a gate-source voltage difference
  across R1. R7 sets the cascode gate voltage. M22/M26 close the bias loop,
  and the 14× M23/M24 branch drives R8 in series with the diode stack M1/M2, in
  parallel with the tap ladder. R8's drop rises with temperature and offsets the
  stack's fall ([DR-008](../spec/decision-records/DR-008-threshold-reference-output-branch.md)).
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
  These are pre-#90 figures; with the compensated reference the 2.97 V
  end-to-end latency is 3.883 ns (below).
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

Every figure here is **SIMULATED**, single corner **tt / 27 °C**, ngspice-47
(one thread), open_pdks `f6eeac7`, run on the batch fleet on 2027-01-01
([receipt](../sim/fleet-receipts/2027-01-01-supply-grid.md)). Each paragraph
names its testbench; the supply is in each row. "Before" is
`detector_top.spice` `b3d8fd32…`, "after" is `92208727…`. The before
latency and collapse figures are same-day fleet runs; the before trip and
idle-current figures are the 2026-12-28 records of that netlist. No process,
temperature or Monte Carlo verdict is made: #34, #35 and #166 own those, and
DR-007 has no temperature evidence.

### Row 5: static trip (`sim/tb_threshold_accuracy`)

| supply | code 00 | code 01 | code 10 | code 11 | code 00 vs 1.728 V | code 00 before |
|---|---|---|---|---|---|---|
| 2.97 V | [1.71074 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup2p97.txt) | 1.67501 V | 1.62153 V | 1.56805 V | −17.26 mV | [1.66489 V](../sim/tb_threshold_accuracy/records/2026-12-28-tb_threshold_accuracy-tt-vsup2p97.txt) |
| 3.30 V | [1.72406 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p3.txt) | 1.68810 V | 1.63426 V | 1.58043 V | −3.94 mV | [1.74043 V](../sim/tb_threshold_accuracy/records/2026-12-28-tb_threshold_accuracy-tt-vsup3p3.txt) |
| 3.63 V | [1.73596 V](../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p63.txt) | 1.69979 V | 1.64563 V | 1.59148 V | +7.96 mV | [1.80791 V](../sim/tb_threshold_accuracy/records/2026-12-28-tb_threshold_accuracy-tt-vsup3p63.txt) |

Code 00 moves **25.22 mV** across row 2's box (+0.0382 V/V), against 143.02 mV
before. All four codes are inside ±27 mV of nominal at all three supplies;
the largest error is −17.26 mV (code 00, 2.97 V), which leaves 9.74 mV to the
band edge at this one corner before any process, temperature or mismatch term.
Code 00 sits 53.26 / 39.94 / 28.04 mV below the 1.764 V window edge.

The isolated reference (`sim/tb_ref_droop`, ideal comparator) puts `vref` at
2.36677 V at 3.3 V and moves it −15.36 mV at 2.97 V and +14.03 mV at 3.63 V:
29.38 mV across the box, against 191.74 mV. The code-00 tap reads 1.70109 /
1.71221 / 1.72236 V, a 21.27 mV swing against 138.73 mV. The ladder is
unchanged, so the tap sits 15.79 mV under nominal at 3.3 V; the full-chain
residual (trip minus tap, +9.65 / +11.85 / +13.60 mV) brings the trip to the
figures above and contributes the other 3.95 mV of swing.
[2.97 V](../sim/tb_ref_droop/records/2027-01-01-tb_ref_droop-tt-vsup2p97.txt) ·
[3.63 V](../sim/tb_ref_droop/records/2027-01-01-tb_ref_droop-tt-vsup3p63.txt)

### Row 8: false flags (`sim/tb_false_flag`)

Zero flags in every graded case (W1–W5 on the envelope rail, W5 as an ideal
step, the netlist-derived settled level) at all four codes and all three
supplies. Before, codes 00 and 01 tripped inside the window at 3.63 V
([2026-12-10 record](../sim/tb_false_flag/records/2026-12-10-tb_false_flag-tt-3p63V.txt)).
The netlist-derived load-step excursion, which takes the rail to 1.6185 V and
is reported rather than graded, flags at codes 00, 01 and 10 at every supply
and not at code 11.
[2.97 V](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup2p97.txt) ·
[3.3 V](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p3.txt) ·
[3.63 V](../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p63.txt)

### Row 6: latency (`sim/tb_latency`, worst of 4 levels × 3 starts)

| supply | after | before |
|---|---|---|
| 2.97 V | [4.191 ns](../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup2p97.txt) | [5.508 ns](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup2p97.txt) |
| 3.30 V | [3.831 ns](../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p3.txt) | [3.644 ns](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p3.txt) |
| 3.63 V | [3.570 ns](../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p63.txt) | [incomplete](../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p63.txt) |

The 2.97 V corner now meets the < 5 ns target in this bench. At 3.3 V the
worst case is **0.187 ns slower**: the bench drives the rail to the nominal
threshold minus 100 mV, and the trip at that supply is 16.37 mV lower than
before, so the real overdrive is smaller (the mechanism measured under *What
the 2.97 V latency miss actually was* below; it is not re-measured here).
Before, at 3.63 V, code 00 from the 1.764 V and 1.8 V starts and code 01 from
1.764 V were already asserted and have no latency; the nine cases that do
span 2.203–3.058 ns, so the after figure there is slower for the same reason.

### Row 11: idle current (`sim/tb_iq`, rail 1.8 V, both flags idle)

| supply | code 00 | code 01 | code 10 | code 11 | before, codes 00 / 01 / 10 / 11 |
|---|---|---|---|---|---|
| 2.97 V | [23.759 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup2p97.txt) | 23.239 µA | 22.858 µA | 22.649 µA | [33.500 / 33.260 / 33.037 / 32.892 µA](../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup2p97.txt) |
| 3.30 V | [27.194 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup3p3.txt) | 26.107 µA | 25.534 µA | 25.252 µA | [45.097 / 42.450 / 41.667 / 41.330 µA](../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup3p3.txt) |
| 3.63 V | [33.696 µA](../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup3p63.txt) | 29.215 µA | 28.262 µA | 27.877 µA | [no idle baseline: code 00 asserted](../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup3p63-flag-not-idle.txt) |

Every code at every supply is under 50 µA with the flags idle at 1.8 V, and
lower than before wherever both designs are idle. The reference alone draws
6.836 µA at 3.3 V, code 00
([`tb_threshold_select`](../sim/tb_threshold_select/records/2027-01-01-tb_threshold_select-tt.txt)).

### Row 3: rail collapse on the loaded detector (`sim/tb_ref_droop/run_loaded.sh`)

The monitored rail falls 1.8 → 0.9 V in 5 ns with the real comparator, filter
and output loads connected, code 00. Excursions are the most negative value
from 20 ns to 2 µs relative to 19 ns; both nodes are back within 0.001 mV at
2 µs in every run.

| supply | `vref` after | `vref` before | `vth` after | `vth` before |
|---|---|---|---|---|
| 2.97 V | [−5.669 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup2p97.txt) | [−1.552 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup2p97.txt) | −25.834 mV | −24.462 mV |
| 3.30 V | [−6.181 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p3.txt) | [−1.511 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup3p3.txt) | −24.422 mV | −24.681 mV |
| 3.63 V | [−6.641 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p63.txt) | [−1.288 mV](../sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup3p63.txt) | −24.796 mV | −22.146 mV |

`vref` moves 3.7 to 5.2 times further than before, and `vth` within 2.65 mV
of before: the selected tap dips about 25 mV in both designs. No limit is
set and row 3 is not declared met from these figures.

### Start-up and row 10 (same bench, cold leg)

Both rails start at 0 V with no initial condition and the supply ramps over
1–6 µs. At 2.97 / 3.3 / 3.63 V `vref` reaches 2.35141 / 2.36677 / 2.38080 V
and `vth` 1.70110 / 1.71220 / 1.72236 V, each within 1 mV of the pre-biased
fixture. `live` holds at or above 1.507 / 1.674 / 1.842 V while the rail
rises to 1.62 V and is at most 0.18 mV once the rail is up; `sticky`
stays set until the clear pulse and is at most 3 µV after it. With the output
mirror `XM23` switched off the same bench exits 4
([negative controls](../sim/tb_ref_droop/records/2026-12-29-loaded-negative-tt-vsup3p3.txt)).

### Supply sag: improved at 0.1 V, still missed at 0.3 V (`sim/tb_supply_headroom`)

At a static 2.97 V supply the four levels now flag in 3.883–4.166 ns
(5.943–5.973 ns in the 2026-12-26 record). With the supply sagging 0.1 V they
flag in 5.109–5.283 ns (8.082–10.171 ns before), still over the 5 ns target.
With a 0.3 V sag the four droop cases still do not assert: 4 of 32, the same
four as before.
[Record](../sim/tb_supply_headroom/records/2027-01-01-tb_supply_headroom-tt.txt)

That last miss is no longer the static reference drift described under *The
four non-asserting cases* below. Single-run exploration probes, **not
committed bench records**, show the detector tripping at 1.69570 V at a
static 2.67 V supply, above the 1.628 V the bench drives the rail to, while
during the bench's 10 ns sag edge `vref` falls about 190 mV (104 mV in the old
core) and the tap sits near 1.58 V until the supply returns. The compensation
removes the DC supply term, not the response to a fast supply edge.
[#402](https://github.com/2AMLogic/sky130-droop-detector/issues/402) carries
the probe figures and asks for a committed supply-transient case.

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
code 00, 300 mismatch draws from seed 20261105 on the batch fleet; the local
records are single corner tt / 27 C with ngspice-47. The full comparison,
including the per-device variance split that selected the pair over the
ladder, is `sim/tb_threshold_mc/records/2026-12-23-sizing/README.md`.

The row 5 error budget (`row5-error-budget.md` §8) requires device mismatch to
shrink by at least 27 % before any untrimmed route to ±27 mV at 3σ can close.
The input pair carried 48 % of the code-00 trip variance and the ladder 4 %,
so the pair was widened: `M3`/`M4` W 4 -> 16 at L=0.5, 12 um² of gate area,
every other device unchanged. The committed `detector_top.spice` is the
netlist the fleet measured.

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
at W=16 the same day (#344); both LVS reports now record `match` with 0 errors
against this netlist, and T1 items 4 and 11 grade `met`.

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

Re-run on 2027-01-01 at the compensated reference (`detector_top.spice`
`92208727…`, `threshold_ref.spice` `0fadd650…`), on the batch fleet:
`tb_threshold_accuracy`, `tb_false_flag`, `tb_iq`, `tb_latency` and the loaded
`tb_ref_droop/run_loaded.sh` at 2.97 / 3.3 / 3.63 V, `tb_ref_droop` at 2.97 and
3.63 V, and `tb_threshold_select`, `tb_supply_headroom`, `tb_min_width`,
`tb_filter` and `tb_flag_logic` at their default corner, each under
`records/2027-01-01-…`; `verification/flag_logic` has its 2026-12-29 record.
Earlier records of those benches name `b3d8fd32…` or `3bbe5a2a…` and are
superseded for the detector. `tb_comparator` exercises `comparator.spice`
only and is unaffected. **Not** re-run: `tb_threshold_mc` (#35, #166) and
`tb_rail_model_check`, which simulates the `sky130-ldo` netlist and no
detector netlist.

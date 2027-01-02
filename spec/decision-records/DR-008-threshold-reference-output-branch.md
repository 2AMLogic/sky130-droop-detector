# DR-008: the compensated reference's output branch must hold temperature and process as well as supply

- **Status**: **proposed** — becomes ratified when the operator merges the PR carrying it
  (the ratify-by-merge path of DR-001).
- **Date**: 2027-01-01
- **Author**: Doctor agent, resolving the reviews of PR #403 (issue #90).
- **Amends**: [DR-007](DR-007-threshold-reference-supply-sensitivity.md) clause 2, in three
  places: "feeding the existing tap ladder unchanged", the evidence line "Do not resize the
  ladder", and `vref` = 2·V_GS(I), which becomes two base-emitter voltages plus a resistor drop.
  The adopted bias core (cascoded beta multiplier, untrimmed, in-tree), the clause 3
  constraint set and the clause 5 operator trigger all stand, **as written there**. **No fallback,
  target or stretch number changes, and no row is relaxed.**

## Context

DR-007 clause 2 takes `vref` = 2·V_GS(I) and leaves temperature behaviour open.
In the first sizing (`threshold_ref.spice` `0fadd650…`), the W = 1 µm stack barely
conducted and `vref` followed the core current in exploratory simulations.
The [second sizing](../../design/README.md#earlier-90-sizings) (`476bcad3…`)
used wider nfets and a short `XR8`. That reduced temperature drift at tt, but
both MOS threshold voltages still contribute to the process spread.

## Decision

1. **Replace the two diode-connected nfets with two diode-connected `npn_05v5_W1p00L1p00`**
   (`XQ1`, `XQ2`), and put `XR8` in series above them. This removes the two MOS threshold
   terms. The rising voltage drop across `XR8` offsets the fall of the two
   base-emitter voltages with temperature.

   The loaded detector with the npn branch (r6) clears two failures of the
   [second MOS sizing](https://github.com/2AMLogic/sky130-droop-detector/blob/4ac5f1006541cf2d947247bce98523fb2ad1a13c/design/detector_top.spice).
   That makes it a candidate for the full corner and mismatch campaigns.
   These code-00 results are **SIMULATED** at 125 °C with nominal resistor and
   npn factors, before mismatch. The hashes identify `detector_top.spice`.

   | Full detector check | Second MOS sizing (`5fb1374d…`) | npn trial, r6 (`711d3396…`) |
   |---|---|---|
   | Trip at ss, 3.30 V | [1.77867 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ss-125c-vsup3p3-local.txt) | [1.71985 V](../../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-ss-125c-vsup3p3-r6-local.txt) |
   | Idle current at tt, 3.63 V, rail at 1.8 V | [56.421 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup3p63-r2.txt) | [37.809 µA](../../sim/tb_iq/records/2027-01-02-tb_iq-tt-125c-vsup3p63-r6-local.txt) |

   At ss the trip moves out of the healthy window (1.764–1.836 V) and into the
   1.701–1.755 V target band. At the same point, the [loaded detector](../../sim/tb_ref_droop/records/2027-01-02-tb_loaded-ss-125c-vsup3p3-r6-local.txt)
   starts from zero supply and reaches the same 1.870 V reference as the
   pre-biased fixture. At tt the idle current falls below 50 µA.
   The comparison includes the core, ladder, comparator and bypass changes
   below. It cannot isolate the effect of the npn devices.

2. **Resize the core and ladder around that stack.** The topology of the core does not change.

   | Device | `476bcad3…` | now | Why |
   |---|---|---|---|
   | `XQ1`, `XQ2` (were `XM1`, `XM2`) | nfet W = 8, L = 3, ×2 | `npn_05v5_W1p00L1p00`, ×1 | no MOS threshold voltage in `vref` |
   | `XR8` | L = 8 | L = 87 | its rising drop balances two base-emitter voltages |
   | `XM19` / `XM20` | W = 2, ×1 / ×4 | W = 8, ×1 / ×8 | closer to weak inversion, so the core current depends less on process |
   | `XR1` | L = 58.2 | L = 70 | sets the core current for the new ratio |
   | `XM23`, `XM24` | ×14 | ×10 | less reference current, for row 11 |
   | `XM25` | L = 3 | L = 12 | `vref` is lower, and a longer start-up device leaks less at 125 °C, 3.63 V |
   | `XR2` | L = 58.8 | L = 33 | centres the code-00 trip after the comparator change in clause 3 |
   | `XR3`–`XR6` | L = 5.123 / 7.685 / 7.685 / 225.433 | ×1.5 | the same ratios between levels, at less ladder current |

   DR-007 rejected a ladder resize **as a cure for supply drift**. That finding stands: the
   ladder moves here to re-centre the taps and save current, not to compensate anything.
3. **Lengthen the comparator's second-stage pull-down `XM8` from L = 0.5 to 1.0 µm.** At a 1.8 V rail
   `o1` idles well above ground, so `XM8` conducts against `XM7` continuously. The PR #403 review
   measured 26.879 µA through `XM7` at ff, 125 °C, 3.63 V, of 59.589 µA in total (reviewer run, not a
   committed record). A weaker `XM8` cuts that current. It also lowers the trip, which `XR2` restores.
   An intermediate 0.8 µm drew 53.959 µA at the high npn factors and latched a false flag on
   supply recovery (both below).

   **The row 11 current saving costs a row 6 regression.** At ss, 125 °C, 3.30 V, the
   [worst latency](#cold-start-collapse-and-latency) rises from 4.7889 ns on `main` to
   **5.3310 ns on r6**, 5.1182 ns on r7 and **5.0581 ns on r9**. All miss the 5 ns target.
   Holding the r6 reference and ladder fixed and
   changing only `XM8` back to 0.5 µm gives 4.6648 ns. Retain 1.0 µm for this sizing
   given the hot current results below. #90 keeps the speed and current trade open for
   the next sizing. #34 must grade both on the full grid. Neither target changes.
4. **Bypass `vref` to ground with `XC1`, four parallel 22 × 22 µm SKY130
   `cap_mim_m3_1` devices (r9).** A fast supply edge couples into the high-impedance
   reference. The extra capacitance reduces the resulting tap excursion without
   changing the DC tap ratios. In the pinned nominal model
   (`parameters_cap_nom.spice`, `models_capacitors.spice`), the area term is
   4 × 2 fF/µm² × (22.15 µm)², about 3.93 pF. The drawn plates total 1936 µm².
   Earlier versions r6 and r7 used two plates, about 1.96 pF.

5. **Hold the bias core and tap through supply recovery with `XC2`–`XC4`.**
   On the recovery edge, parasitic capacitance to ground holds `pcas` and `pbias`
   back while `vdd33` rises. That overdrives the core pfets. `XM23` mirrors the excess
   current into `vref`. Longer holds expose the overshoot because less charge from the
   falling edge remains to cancel it.

   | Device | Nets | r7 | Adopted r9 | Purpose |
   |---|---|---|---|---|
   | `XC2` | `pbias` to `vdd33` | two 22 × 22 µm | six 22 × 22 µm | make the mirror gates follow the supply |
   | `XC3` | `ns` to `vdd33` | 5 × 5 µm | 7 × 7 µm | feed charge into the source of `XM20` as `pcas` loses charge |
   | `XC4` | `vth` to `gnd` | 10 × 10 µm | 22 × 22 µm | absorb the fast coupling through the comparator and tap switches |

   **Recovery sets a lower bound on the bypass, and cold start limits it.**
   With six plates in total, r7 latched a false flag even after a 0.33 V sag from
   3.63 V held for 5 µs at ff and fs, 125 °C. At ff, `main` stayed quiet.
   Longer or deeper sags also exposed failures at tt and in the correlated
   sections ([recovery records](#supply-recovery)). Increasing `XC3` alone risks
   overcompensation on the falling edge, as the [sweep](../../sim/fleet-receipts/2027-01-02-recovery-hold.md) showed.

   The [r8 trial](../../sim/tb_ref_droop/records/2027-01-02-tb_loaded-ss-m40c-vsup2p97-r8-local.txt)
   used the r9 sizes except for eight plates on `pbias`. It charged too slowly
   at ss, −40 °C, 2.97 V. Reducing just `XC2` to six raises the minimum `vref`
   over 16–19 µs from 1.76493 V to [1.84979 V](../../sim/tb_ref_droop/records/2027-01-02-tb_loaded-ss-m40c-vsup2p97-r9-local.txt).
   The independently biased value is 1.86482 V in both runs. The original ±5% band,
   enable timing, clear test and pin limits all hold on r9. Its 12 reference plates
   occupy 5373 µm² before enclosure and routing, up from 2061 µm² on r7.

## Evidence

All results are **SIMULATED** with ngspice-47, one thread per simulation,
open_pdks `f6eeac7`. The [design notes](../../design/README.md#compensated-threshold-reference-90)
distinguish the local r9 records (`detector_top.spice` `2152e70a…`, `threshold_ref.spice`
`e4dec616…`) from the earlier fleet results on r7 (`b201f549…`, `fbc442c4…`).
The r8 cold-start trial used `9b3862ed…`. The r6 records below (`711d3396…`,
`6092ab23…`) ran locally. All four use `comparator.spice` `29bb92aa…`.
The r5 circuit (`5a7ecc64…`) lacks `XC1`. The r4 circuit (`ea4bafaa…`) also
has a shorter `XM8` (0.8 µm). The two uncollected shards in the
[earlier receipt](../../sim/fleet-receipts/2027-01-01-temperature-grid.md)
lack the operating-point checks below and are excluded. Re-run those points
with the checks before using any fleet results.

### Static sizing and current

- **Idle current (row 11)**, code 00, 125 °C, 3.63 V, rail 1.8 V, flags idle:

  | process, npn factors | `XM8` 0.5 (`36eea8d5…`, reviewer runs) | 0.8 (`ea4bafaa…`) | **1.0 (r6)** |
  |---|---|---|---|
  | ff, nominal | **59.589 µA** | [48.452 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-ff-125c-vsup3p63-r4-local.txt) | [44.019 µA](../../sim/tb_iq/records/2027-01-02-tb_iq-ff-125c-vsup3p63-r6-local.txt) |
  | sf, nominal | **52.804 µA** | [42.189 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-sf-125c-vsup3p63-r4-local.txt) | [39.357 µA](../../sim/tb_iq/records/2027-01-02-tb_iq-sf-125c-vsup3p63-r6-local.txt) |
  | ff, **high** | not run | [**53.959 µA**](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ff-125c-vsup3p63-r4-local.txt) | [48.187 µA](../../sim/tb_threshold_accuracy/records/2027-01-02-npn-ff-125c-vsup3p63-r6-local.txt) |

  The high factors bind because they raise the tap, so the trip sits closer to the 1.8 V rail and the
  comparator conducts more. The high-factor screen (`run_npn.sh`) omits flag logic.
  With the same overrides, [the full r6 detector](../../sim/tb_iq/records/2027-01-02-tb_iq-ff-125c-vsup3p63-npn-high-r6-local.txt)
  draws 48.194 µA with both flags idle. This leaves 1.806 µA at that point before mismatch.
- **How the sizes were chosen.** `sim/tb_threshold_accuracy/run_sizing.sh` runs 16 combinations of
  `XM8` and `XR2` at one corner. With `XR2` at 33, going from 0.8 to 1.0 moves the trip from 1.74275 to 1.73975 V at
  [ff, 125 °C, 3.63 V](../../sim/tb_threshold_accuracy/records/2027-01-01-sizing-ff-125c-vsup3p63-r4-local.txt) and from 1.71375 to 1.71275 V at
  [sf, −40 °C, 2.97 V](../../sim/tb_threshold_accuracy/records/2027-01-01-sizing-sf-m40c-vsup2p97-r4-local.txt), a low-trip point in the
  earlier sweep. At ff the tap stays at 1.72991 V, so the trip minus tap **narrows**
  from 12.84 to 9.84 mV. The margin from trip to the healthy rail at 1.764 V
  **grows** from 21.25 to 24.25 mV. This change alone does little to the recovery overshoot.
  The sizing screen uses a coarser sweep than the full-detector trip bench.
- **Reference sizing.** The [earlier DC sweep excerpt](../../sim/fleet-receipts/2027-01-01-dr008-reference-sweep-excerpt.txt)
  reports trips of 1.710 to 1.742 V over 45 points with `XM8` at 0.5 and `XR2` at 35.26.
  Its deck was lost, so it supplies historical context only.
- **Final screening.** With nominal npn factors, all four codes lie inside ±27 mV at
  the 15 points tabulated in the design notes. With `XR2` at 33 the code-00
  npn sensitivity runs extend from [1.70175 V](../../sim/tb_threshold_accuracy/records/2027-01-02-npn-ss-125c-vsup2p97-r6-local.txt)
  (ss, 125 °C, 2.97 V, low factors) to [1.75126 V](../../sim/tb_threshold_accuracy/records/2027-01-02-npn-fs-125c-vsup3p63-r6-local.txt)
  (fs, 125 °C, 3.63 V, high factors). In this screen, which moves **only the npn factors**,
  0.75 mV remains at the low end and 3.74 mV at the high end. The 45-point sensitivity grid is
  still open under #34.
- **Correlated resistor and npn sections miss the band.** With the full detector in the PDK's
  `ss_ll` section (125 °C, 2.97 V), [code 00 trips at 1.69979 V](../../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-ss_ll-125c-vsup2p97-r6-local.txt)
  (−28.21 mV) and code 01 at 1.66432 V (−27.68 mV). **Both are outside ±27 mV before mismatch**;
  codes 10 and 11 are at −26.83 and −25.99 mV. At the opposite end, `fs_hh` at 125 °C, 3.63 V,
  [code 00 trips at 1.75266 V](../../sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-fs_hh-125c-vsup3p63-r6-local.txt) (+24.66 mV), in band.
  Code 00 therefore spans 52.87 mV of the 54 mV band between these two points alone.
- **Row 5 is a projected miss with the older mismatch spread.** The [2026-12-23 sizing record](../../sim/tb_threshold_mc/records/2026-12-23-sizing/README.md)
  gives a centred code-00 spread of 24.711 mV at 3σ for `e033d5e3…` (tt_mm, 27 °C,
  3.3 V). If that spread carried over to r6, adding it to the largest absolute
  error in the 15-point screen (14.50 mV at ss, 125 °C, 2.97 V) would give
  about 39 mV against 27 mV. The new reference changes the mismatch sources.
  #35 and #166 own the mismatch verdict on the new reference. Row 8 is also at risk.

### Operating point at ss, 125 °C, 3.3 V

The [r5 W1 flag record](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p3-r5-local.txt)
is **invalid**. In a [paired replay on r5](../../sim/tb_false_flag/records/2027-01-02-w1-op-ss-125c-vsup3p3-r5-local.txt)
ngspice started code 00 with `live` already high, `vd` at −2.07 × 10⁹ V,
`vm` at −6.90 × 10⁸ V and `vref` at 4.21217 V on a 3.3 V supply.
Seeding the two npn nodes at 1.2 and 0.6 V gave `vref` 1.870 V, tap
1.71642 V and a W1 `live` peak of 4.75 nV on the same circuit.

Biased benches use those solver hints and check each copy's initial `vref`
before grading. It must lie between 1.674 V and that copy's supply. Every tap is
below `vref`, so under 1.674 V even the code-00 tap is below row 5's fallback band
(1.728 V − 54 mV), and a quiet flag or a low current says nothing. The bad replay exits 3.
So does a [reference with its output branch open](../../sim/tb_supply_headroom/records/2027-01-02-negctl-open-reference-tt-vsup3p3-r6-local.txt),
which starts at 21 µV. Cold starts still start at zero supply without hints. The [r7 run](../../sim/tb_false_flag/records/2027-01-02-tb_false_flag-ss-125c-vsup3p3-r7.txt)
has 1.870 V on all four references in both fixtures and zero graded flags.
The LDO-derived W1 minimum of 1.7515 V is below the healthy window.
The separate in-window envelope cases are also quiet.

A valid reference alone cannot establish a valid operating point. At fs, 125 °C,
3.63 V, [omitting the flag hints](../../sim/tb_supply_headroom/records/2027-01-02-negctl-sticky-fs-125c-vsup3p63-r6-local.txt)
gave 1.88902 V on `vref` and **565.747 V** on `sticky`. The check exited 3 and
preserved the previous record. [Restoring the hints](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag660m-r6-local.txt)
gave the same reference value and 49 nV on both pins. The new latency and
recovery runs seed both pins at 0 V and record each initial voltage.
The hints do not force a state. For example, `sticky` may
start high with clear inactive, and row 6 times only `live`. Initial flag
voltages outside −1 µV (ground tolerance) to 1.95 V (row 10) invalidate the
run before grading. The earlier r6 records checked only the reference at start.

### Supply recovery

With the rail at 1.764 V, code 00, the detector supply drops from 3.63 V
to 3.30 V for 5 µs and recovers in 10 ns. Both pins must stay at or below
0.36 V from 85 ns through 8.1 µs. The table shows the peak tap excursion
above the pre-sag level at 125 °C. On r7 the sticky pin stayed high at
1.842 V after the tap settled at both corners.

| Corner | `main` | r7 | r9 |
|---|---|---|---|
| ff | [quiet, +15.89 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p63-sag330m-hold5000n-main-local.txt) | [latches, +24.54 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p63-sag330m-hold5000n-r7-local.txt) | [quiet, +1.93 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p63-sag330m-hold5000n-r9-local.txt) |
| fs | [already high, +8.01 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag330m-hold5000n-main-local.txt) | [latches, +26.39 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag330m-hold5000n-r7-local.txt) | [quiet, +2.11 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag330m-hold5000n-r9-local.txt) |

The deeper sags also stayed quiet on r9. At tt, 27 °C and a 1.770 V rail,
a 3.60 → 3.00 → 3.60 V pulse held for 5 µs gave [quiet, +4.96 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p6-sag600m-hold5000n-rail1p77-r9-local.txt).
The following 3.63 → 2.97 → 3.63 V pulses used a 1.764 V rail at 125 °C.

| Corner | r9, 1 µs | r9, 5 µs |
|---|---|---|
| ff | [quiet, +2.89 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p63-sag660m-hold1000n-r9-local.txt) | [quiet, +4.19 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p63-sag660m-hold5000n-r9-local.txt) |
| fs | [quiet, +3.61 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag660m-hold1000n-r9-local.txt) | [quiet, +5.70 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag660m-hold5000n-r9-local.txt) |
| ff_ll | [quiet, +4.36 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff_ll-125c-vsup3p63-sag660m-hold1000n-r9-local.txt) | [quiet, +7.75 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff_ll-125c-vsup3p63-sag660m-hold5000n-r9-local.txt) |
| fs_hh | [quiet, +3.02 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs_hh-125c-vsup3p63-sag660m-hold1000n-r9-local.txt) | [quiet, +2.33 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs_hh-125c-vsup3p63-sag660m-hold5000n-r9-local.txt) |

These measurements cover the listed waveforms. #402 tracks broader recovery
qualification. The following historical comparison uses a shorter hold.

`sim/tb_supply_headroom/run_recovery.sh` holds the rail at the healthy lower
edge (1.764 V), code 00. The detector supply falls over 90–100 ns and
recovers over 200–210 ns. Both flag pins must stay at or below 0.36 V
from 85 ns to 4 µs. Each entry gives the tap overshoot relative to its
pre-sag value. All three 0.33 V pulses keep both rails in range.

| Point | `main` (`b3d8fd32…`), 0.33 V | r5, 0.33 V | r6, 0.33 V | r6, 0.30 V |
|---|---|---|---|---|
| tt, 27 °C, 3.30 V | [quiet, +16.65 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-before-tt-vsup3p3-sag330m-r6-local.txt) | [latches, +36.53 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag330m-r5-local.txt) | [quiet, +8.35 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag330m-r6-local.txt) | [quiet, +7.79 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag300m-r6-local.txt) |
| ff, 125 °C, 3.30 V | [quiet, +15.73 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-before-ff-125c-vsup3p3-sag330m-r6-local.txt) | [latches, +38.71 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p3-sag330m-r5-local.txt) | [quiet, +9.23 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p3-sag330m-r6-local.txt) | [quiet, +8.55 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p3-sag300m-r6-local.txt) |
| tt, 27 °C, 3.63 V | already above rail | [latches, +36.53 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p63-sag330m-r5-local.txt) | [quiet, +8.31 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p63-sag330m-r6-local.txt) | [quiet, +7.75 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p63-sag300m-r6-local.txt) |

At tt, 27 °C, 3.3 V the [0.30 V pulse on r5](../../sim/tb_supply_headroom/records/2027-01-01-recovery-tt-vsup3p3-r5-local.txt)
was only narrowly quiet (+33.62 mV). Increasing the sag to 0.33 V latched
a false flag there and at the two other points. The [0.30 V pulse on r4](../../sim/tb_supply_headroom/records/2027-01-01-recovery-tt-vsup3p3-r4-local.txt)
latched even at tt, 27 °C, 3.3 V (+33.63 mV). The r6 MIM capacitor removes
both regressions against `main` on the tested pulses. At 3.63 V the
[`main` trip](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-vsup3p63-r2.txt)
was already 1.80791 V. The pulse shape is an assumption pending #402.

**On r6 the largest in-range sag latches a false flag at `fs_hh`.** At 125 °C,
with a healthy 1.764 V rail, the supply falls from 3.63 to 2.97 V and recovers.
The tap rises from 1.74403 V to 1.75648 V. The static trip at the monitored
rail is 1.75266 V, only 11.34 mV below the healthy lower edge.
Both outputs rise and `sticky` remains at 1.84181 V at 4 µs. The same section
is [quiet at a 0.33 V sag](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs_hh-125c-vsup3p63-sag330m-r6-local.txt)
(+7.88 mV).

| Section at 125 °C | 0.66 V sag from 3.63 V | Tap overshoot |
|---|---|---|
| ff | [quiet](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p63-sag660m-r6-local.txt) | +14.82 mV |
| fs | [quiet](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag660m-r6-local.txt) | +15.86 mV |
| `ff_ll` | [quiet](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff_ll-125c-vsup3p63-sag660m-r6-local.txt) | +19.06 mV |
| `fs_hh` | [**false flag**](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs_hh-125c-vsup3p63-sag660m-r6-local.txt) | +12.45 mV |

The two correlated sections are outside the five named process corners.
`ff_ll` includes the low capacitor model (about 1.73 pF for the two r6 plates)
alongside low resistors and npn factors. This comparison does not isolate
capacitance. #402 owns the waveform decision, the false flag and wider coverage.

<!-- hold-time:begin -->
**The 100 ns hold hid a false flag on r6.** The original short pulses started to recover after 100 ns at the low
supply. The bias nodes have not settled by then, so the charge from the falling edge still cancels part of the
rising one. After 1 µs that cancellation is gone. The bench now takes the hold time as `HOLD_NS`. Run a short
and a long hold at every point.

Code 00, flags graded from 85 ns to the end of the run. Overshoot is relative to the tap before the sag.

| Point, monitored rail | Sag | Hold | `main` | r6 | r7 |
|---|---|---|---|---|---|
| tt, 27 °C, 3.30 V, 1.764 V | 0.33 V | 0.1 µs | not run | not run | [quiet, +1.23 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag330m-hold100n-r7.txt) |
| tt, 27 °C, 3.30 V, 1.764 V | 0.33 V | 1 µs | [quiet, +16.65 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-before-tt-vsup3p3-sag330m-hold1000n-r7.txt) | [**latches**, +60.91 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag330m-hold1000n-r6.txt) | [quiet, +16.93 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag330m-hold1000n-r7.txt) |
| tt, 27 °C, 3.30 V, 1.764 V | 0.33 V | 5 µs | [quiet, +16.65 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-before-tt-vsup3p3-sag330m-hold5000n-r7.txt) | [**latches**, +70.47 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag330m-hold5000n-r6.txt) | [quiet, +24.94 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag330m-hold5000n-r7.txt) |
| tt, 27 °C, 3.30 V, 1.780 V | 0.30 V | 0.1 µs | not run | not run | [quiet, +1.21 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag300m-hold100n-rail1p78-r7.txt) |
| tt, 27 °C, 3.30 V, 1.780 V | 0.30 V | 1 µs | [quiet, +15.67 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-before-tt-vsup3p3-sag300m-hold1000n-rail1p78-r7.txt) | [**latches**, +55.56 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag300m-hold1000n-rail1p78-r6.txt) | [quiet, +15.49 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p3-sag300m-hold1000n-rail1p78-r7.txt) |
| tt, 27 °C, 3.63 V, 1.764 V | 0.33 V | 0.1 µs | not run | not run | [quiet, +1.22 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p63-sag330m-hold100n-r7.txt) |
| tt, 27 °C, 3.63 V, 1.764 V | 0.33 V | 1 µs | not run | not run | [quiet, +16.56 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p63-sag330m-hold1000n-r7.txt) |
| tt, 27 °C, 3.63 V, 1.764 V | 0.33 V | 5 µs | not run | not run | [quiet, +24.30 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p63-sag330m-hold5000n-r7.txt) |
| tt, 27 °C, 3.60 V, 1.770 V | 0.60 V | 0.1 µs | flagged before the sag (reviewer run) | not run | [quiet, +0.98 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p6-sag600m-hold100n-rail1p77-r7-local.txt) |
| tt, 27 °C, 3.60 V, 1.770 V | 0.60 V | 5 µs | flagged before the sag (reviewer run) | not run | [**latches**, +43.84 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-tt-vsup3p6-sag600m-hold5000n-rail1p77-r7-local.txt) |
| ff, 125 °C, 3.30 V, 1.764 V | 0.33 V | 0.1 µs | not run | not run | [quiet, +1.69 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p3-sag330m-hold100n-r7.txt) |
| ff, 125 °C, 3.30 V, 1.764 V | 0.33 V | 1 µs | [quiet, +15.73 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-before-ff-125c-vsup3p3-sag330m-hold1000n-r7.txt) | [**latches**, +62.51 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p3-sag330m-hold1000n-r6.txt) | [quiet, +17.61 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p3-sag330m-hold1000n-r7.txt) |
| ff, 125 °C, 3.30 V, 1.764 V | 0.33 V | 5 µs | [quiet, +15.73 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-before-ff-125c-vsup3p3-sag330m-hold5000n-r7.txt) | [**latches**, +71.35 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p3-sag330m-hold5000n-r6.txt) | [quiet, +25.11 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p3-sag330m-hold5000n-r7.txt) |
| ss, −40 °C, 3.30 V, 1.764 V | 0.33 V | 5 µs | [flagged before the sag, +17.63 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-before-ss-m40c-vsup3p3-sag330m-hold5000n-r7.txt) | [**latches**, +69.98 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ss-m40c-vsup3p3-sag330m-hold5000n-r6.txt) | [quiet, +24.84 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ss-m40c-vsup3p3-sag330m-hold5000n-r7.txt) |
| ss, 125 °C, 3.30 V, 1.764 V | 0.33 V | 5 µs | not run | not run | [quiet, +26.18 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ss-125c-vsup3p3-sag330m-hold5000n-r7.txt) |
| sf, 125 °C, 3.30 V, 1.764 V | 0.33 V | 5 µs | not run | not run | [quiet, +23.60 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-sf-125c-vsup3p3-sag330m-hold5000n-r7.txt) |
| ff, 125 °C, 3.63 V, 1.764 V | 0.66 V | 0.1 µs | not run | not run | [quiet, +2.28 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p63-sag660m-hold100n-r7.txt) |
| ff, 125 °C, 3.63 V, 1.764 V | 0.66 V | 1 µs | not run | not run | [**latches**, +33.33 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff-125c-vsup3p63-sag660m-hold1000n-r7.txt) |
| fs, 125 °C, 3.63 V, 1.764 V | 0.66 V | 0.1 µs | not run | not run | [quiet, +2.72 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag660m-hold100n-r7.txt) |
| fs, 125 °C, 3.63 V, 1.764 V | 0.66 V | 1 µs | not run | not run | [**latches**, +36.31 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs-125c-vsup3p63-sag660m-hold1000n-r7.txt) |
| `ff_ll`, 125 °C, 3.63 V, 1.764 V | 0.66 V | 0.1 µs | not run | not run | [quiet, +3.43 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff_ll-125c-vsup3p63-sag660m-hold100n-r7.txt) |
| `ff_ll`, 125 °C, 3.63 V, 1.764 V | 0.66 V | 1 µs | not run | not run | [**latches**, +42.29 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-ff_ll-125c-vsup3p63-sag660m-hold1000n-r7.txt) |
| `fs_hh`, 125 °C, 3.63 V, 1.764 V | 0.33 V | 0.1 µs | not run | not run | [quiet, +1.39 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs_hh-125c-vsup3p63-sag330m-hold100n-r7.txt) |
| `fs_hh`, 125 °C, 3.63 V, 1.764 V | 0.33 V | 1 µs | not run | not run | [**latches**, +14.22 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs_hh-125c-vsup3p63-sag330m-hold1000n-r7.txt) |
| `fs_hh`, 125 °C, 3.63 V, 1.764 V | 0.66 V | 0.1 µs | not run | not run | [quiet, +2.13 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs_hh-125c-vsup3p63-sag660m-hold100n-r7.txt) |
| `fs_hh`, 125 °C, 3.63 V, 1.764 V | 0.66 V | 1 µs | not run | not run | [**latches**, +28.09 mV](../../sim/tb_supply_headroom/records/2027-01-02-recovery-fs_hh-125c-vsup3p63-sag660m-hold1000n-r7.txt) |

The [sizing sweep](../../sim/fleet-receipts/2027-01-02-recovery-hold.md) covers the `XC1`, `XC2` and `XC3`
combinations. The waveform is still an assumption under #402.

<!-- hold-time:end -->

### Cold start, collapse and latency

See the [r9 loaded measurements](../../design/README.md#recovery-and-start-up-on-r9)
and [latency comparison](../../design/README.md#latency-loaded-collapse-and-start-up). The following r7 data document
the earlier sizing. Row 6 times from full 100 mV overdrive on a 1 ns
falling edge to 50% of the `live` swing, including filter delay. The worst
case covers four codes × three rail starts. The ideal steps are separate.
At tt, 27 °C across 2.97 / 3.30 / 3.63 V, the worst envelope latency is
4.2786 ns. At 3.30 V it is 0.34 ns slower than `main`.

**At ss, 125 °C, 2.97 and 3.30 V miss the row 6 target inside the
[specified corner box](../target-spec.md#pvt-corner-box).**

| Supply | `main` | r6 | r7 | r7 cases ≥ 5 ns |
|---|---|---|---|---|
| 2.97 V | [14.0082 ns](../../sim/tb_latency/records/2027-01-02-tb_latency-before-ss-125c-vsup2p97-local.txt) | [5.7431 ns](../../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup2p97-r6-local.txt) | [5.5102 ns](../../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup2p97-r7.txt) | 11/12 |
| 3.30 V | [4.7889 ns](../../sim/tb_latency/records/2027-01-02-tb_latency-before-ss-125c-vsup3p3-local.txt) | [5.3310 ns](../../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p3-r6-local.txt) | [5.1182 ns](../../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p3-r7.txt) | 4/12 |
| 3.63 V | [already high for two starts](../../sim/tb_latency/records/2027-01-02-tb_latency-before-ss-125c-vsup3p63-local.txt) | [5.0232 ns](../../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p63-r6-local.txt) | [4.8173 ns](../../sim/tb_latency/records/2027-01-02-tb_latency-ss-125c-vsup3p63-r7.txt) | 0/12 |

On r7 at 3.30 V code 11 misses from all three starts and code 10 from one. On r6, the
[`XM8` comparison](../../sim/tb_latency/records/2027-01-02-tb_latency-xm8-0p5-ss-125c-vsup3p3-local.txt)
(`e6f30892…`, `XR2` unchanged at 33 µm) isolates a 0.6662 ns penalty.
The difference from `main` is 0.5421 ns because the reference also changed.
All 36 r7 cases meet the 20 ns fallback. This decision leaves row 6
open at its < 5 ns target.

At tt, 27 °C the largest loaded `vref` dip is [0.490 mV](../../sim/tb_ref_droop/records/2027-01-02-tb_loaded-tt-vsup3p63-r7.txt), down from
[8.2 mV on r5](../../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p63-r5.txt).
The tap dips by up to 5.612 mV. At [ss, 125 °C, 3.30 V](../../sim/tb_ref_droop/records/2027-01-02-tb_loaded-ss-125c-vsup3p3-r7.txt)
the corresponding dips are 0.527 and 6.142 mV. Cold-start pin peaks stay
below 1.95 V. Before grading row 3, #34 must obtain an operator-approved
excursion criterion using the loaded comparisons (DR-007 clause 3).

The [r7 sag latency bench](../../sim/tb_supply_headroom/records/2027-01-02-tb_supply_headroom-tt-r7.txt)
also goes below the specified supply range. With a 0.1 V sag from
2.97 V all four levels assert in 4.073–4.408 ns. VOH is 1.441 V,
only 1 mV above the floor. At 2.67 V all four miss the 1.44 V
assertion threshold (VOH 1.340 V). Sag alone stays quiet.

## The operator trigger is DR-007 clause 5, unchanged

Clause 5 sends the trade between rows 5, 2 and 11 to the operator if a **cascoded**, untrimmed,
in-tree compensated core cannot bring the code-00 trip inside ±27 mV across 2.97–3.63 V without
exceeding 50 µA. This core is such a core. It is **not pulled and not
cleared**, and **the same core on r6 has a recorded miss** at `ss_ll`, 125 °C, 2.97 V (above). The trigger asks
whether the core *cannot* hold the band, and one sizing at one point does not show that:

- #90's own criterion, tt / 27 °C at the three supplies, is met before mismatch: code 00 is −3.49 to +7.96 mV.
- `ss_ll` is outside the five sections in the [spec's corner box](../target-spec.md#pvt-corner-box). It is
  not a graded row 5 failure and changes no row, but it is a credible process state that the five sections
  cannot represent, so it is not waived.
- Re-centring alone cannot clear it with margin. It would leave at most 0.57 mV at each of the two
  points above, with nothing for mismatch. The spread itself has to shrink. One untried lever is the output
  mirror's headroom (see "Resistor corners").
- The merge of this PR supplies the circuit for #34's correlated-section runs.
  Use that merge as the #90 prerequisite for starting those runs. #90 stays open
  with the miss while #34 collects the evidence. If a resized core still cannot hold
  them and < 50 µA together, clause 5 fires and #90 files the operator decision. No agent widens the band.

The `XM8` L = 0.8 miss at the high npn factors was a miss of that sizing: at 1.0 the same point is under
50 µA with the trip in band, before mismatch. What remains under #90 is listed in
[`design/README.md`](../../design/README.md#compensated-threshold-reference-90). If a sizing that holds the trip
cannot hold 50 µA, #90 files the trade with `loom-daemon operator-decision apply`, as clause 5 says.

## What this does not settle

- **Mismatch and the full PVT campaigns** (#34, #35, #166). Include the entire output
  branch in the r9 mismatch analysis. At a 1.8 V rail, compare the drop across
  `XR8` (`vref − vd`) and the sum of the two base-emitter voltages (`vd`) with
  their nominal values on each draw. This separates their contributions to
  the reference shift. Revisit clause 1 if the branch leaves too little margin
  for row 5. A single draw cannot establish 3σ.
- **npn process spread.** All five FET sections include `parameters_res_nom.spice`, which holds the
  npn saturation-current and gain factors (`sw_func_rdn`, `sw_func_pw_rs`) at nominal. **So no
  tt / ss / ff / sf / fs run exercises the npn stack.** With those two factors at the PDK's low and high
  values, the code-00 trip at ss, 125 °C, 3.3 V moves by
  [−11.50 and +10.50 mV](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ss-125c-vsup3p3-r4-local.txt)
  (r4, `run_npn.sh`, 1.71075 to 1.73275 V, inside 1.701 to 1.755 V). At ff, 125 °C, 3.63 V the same shift
  reaches [1.74975 V](../../sim/tb_threshold_accuracy/records/2027-01-02-npn-ff-125c-vsup3p63-r6-local.txt), 5.25 mV inside the upper edge before any mismatch.
  The review's `ff_hh` trip, with `XM8` at 0.8, was 1.75440 V. #34 owns the
  corner campaign and must include sections that move them (`ll`, `hh` and their FET
  combinations); `mc` moves `sw_rdn` by a sigma of only 0.025 on 120 and does not replace them.
- **Resistor corners.** The `ss`, `ff`, `sf` and `fs` sections use nominal resistors, so none of them
  tests this. An earlier draft argued that the `XR8` drop cancels sheet-resistance spread to first
  order, which would leave about +11 mV from the two V_BE. **Simulation refutes that.**
  [`run_resistor_split.sh`](../../sim/tb_threshold_accuracy/records/2027-01-02-resistor-split-ss-125c-vsup2p97-r6-local.txt) moves the PDK resistor
  lines one group at a time (ss, 125 °C, 2.97 V, code 00, rail 1.8 V):

  | Lines moved | two junctions | `XR8` drop | `vref` | tap |
  |---|---|---|---|---|
  | high-resistance poly sheet, low (−15 %) | +10.55 mV | **−11.25 mV** | **−0.70 mV** | −0.68 mV |
  | the same sheet, high (+15 %) | −9.07 mV | +9.64 mV | +0.57 mV | +0.55 mV |
  | npn factors, low | −15.65 mV | +2.86 mV | −12.79 mV | −11.74 mV |
  | npn factors, high | +13.72 mV | −2.50 mV | +11.22 mV | +10.30 mV |

  The drop does not hold, mainly because the output mirror `XM23` is not saturated here: its |V_DS| is 0.139 V
  against a V_dsat of 0.162 V. Less sheet resistance raises the current and V_dsat (0.174 V) but leaves |V_DS|
  at 0.141 V, so `XM23` carries a smaller multiple of the `XM21` current (0.858 of the drawn ×10, from 0.870).
  Low resistors therefore do **not** offset the low-npn shift, and the two add at `ss_ll`. Whether more mirror
  headroom (for example a longer `XR7`) narrows the spread is untested. #34 owns the resistor sections.
- **Fast supply edges** (#402, waveform and wider matrix) and the **layout** (#399, which must draw this netlist, including
  two npn devices that no block in `layout/` uses yet, the longer comparator `XM8` and all 12 MIM plates of the r9 reference).
- **Area** (row 12). Include capacitor enclosures and routing as well as the larger ladder, core pair and `XM8`.

## Alternatives considered

- **Keep the MOS stack and re-centre it.** On `5fb1374d…`, the simulated code-00 trip
  is [1.70864 V at tt, −40 °C, 2.97 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup2p97-r2.txt)
  and 1.77867 V at the ss point in clause 1. A constant offset cannot fit
  these two points, 70.03 mV apart, into the 54 mV target band.
- **Widen the MOS stack without a series resistor.** The branch would lose
  the rising drop across `XR8` that offsets the fall of V_GS with temperature.
- **A substrate pnp stack remains open.** The [sky130-bandgap survey](https://github.com/2AMLogic/sky130-bandgap/blob/f89f9d9019fda32ddfeb82f1a2be380a989e042f/spec/topology-survey.md)
  describes grounded-collector pnp devices for a bandgap. The earlier sweep
  excerpt covers only MOS and npn variants. No matched detector records
  establish which bipolar stack has less spread. A comparison would need
  both decks, the same load and corners, and records identifying the netlists
  and models.
- **A full bandgap with an amplifier** — not tried; it would cost current that row 11 does not have
  to spare.

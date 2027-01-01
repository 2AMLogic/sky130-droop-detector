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

DR-007 clause 2 takes `vref` = 2·V_GS(I) and states that it holds no temperature evidence. Two
sizings of that stack failed review of PR #403:

| sizing | what failed (SIMULATED) |
|---|---|
| first (`threshold_ref.spice` `0fadd650…`) | the W = 1 µm stack barely conducted, so `vref` followed the core current: the code-00 tap moved from 1.368 V at −40 °C to 2.031 V at 125 °C (tt, 3.3 V) and flagged a healthy rail from 50 °C |
| second (`476bcad3…`: a wide MOS stack and a short `XR8`) | flat over temperature at tt, but at ss, 125 °C, 3.3 V the full detector tripped at [1.77867 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ss-125c-vsup3p3-local.txt), inside the healthy window, where `main` does not flag; code 00 drew [56.421 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup3p63-r2.txt) at tt, 125 °C, 3.63 V |

The second failure comes from the stack itself. Two MOS gate-source voltages carry two threshold
voltages, and nothing in the branch cancels their process spread.

## Decision

1. **Replace the two diode-connected nfets with two diode-connected `npn_05v5_W1p00L1p00`**
   (`XQ1`, `XQ2`), and put `XR8` in series above them. The stack then carries no MOS threshold
   voltage. Its fall with temperature is offset by the
   drop of the core current in `XR8`, which rises.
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
   committed record). A weaker `XM8` cuts that current. It also lowers the trip, which `XR2` restores,
   and slows the asserting edge. An intermediate 0.8 µm was reviewed and rejected: it drew 53.959 µA at the
   high npn factors and latched a false flag on a supply recovery (both below).

## Evidence

Everything is **SIMULATED**.
[`design/README.md`](../../design/README.md#compensated-threshold-reference-90) lists the records
and says which netlist each one names.

The committed netlist is `detector_top.spice` `5a7ecc64…` (`threshold_ref.spice` `4d47a030…`,
`comparator.spice` `29bb92aa…`, `XM8` L = 1.0). Its records carry `-r5` in their names (`-local`: one
local run; otherwise the fleet, [receipt](../../sim/fleet-receipts/2027-01-01-temperature-grid.md)). The
`-r4` records name `ea4bafaa…`, which differs only in `XM8` L = 0.8.

- **Idle current (row 11)**, code 00, 125 °C, 3.63 V, rail 1.8 V, flags idle:

  | process, npn factors | `XM8` 0.5 (`36eea8d5…`, reviewer runs) | 0.8 (`ea4bafaa…`) | **1.0 (committed)** |
  |---|---|---|---|
  | ff, nominal | **59.589 µA** | [48.452 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-ff-125c-vsup3p63-r4-local.txt) | [44.019 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-ff-125c-vsup3p63-r5-local.txt) |
  | sf, nominal | **52.804 µA** | [42.189 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-sf-125c-vsup3p63-r4-local.txt) | [39.357 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-sf-125c-vsup3p63-r5-local.txt) |
  | ff, **high** | not run | [**53.959 µA**](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ff-125c-vsup3p63-r4-local.txt) | [48.187 µA](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ff-125c-vsup3p63-r5-local.txt) |

  The high factors bind because they raise the tap, so the trip sits closer to the 1.8 V rail and the
  comparator conducts more. That run (`run_npn.sh`) omits the flag logic; with it, the PR #403 review
  measured 53.966 µA at 0.8 and 48.194 µA at 1.0 (reviewer runs). The margin there is 1.8 µA.
- **How the sizes were chosen.** `sim/tb_threshold_accuracy/run_sizing.sh` runs 16 combinations of
  `XM8` and `XR2` at one corner. With `XR2` at 33, going from 0.8 to 1.0 moves the trip from 1.74275 to 1.73975 V at
  [ff, 125 °C, 3.63 V](../../sim/tb_threshold_accuracy/records/2027-01-01-sizing-ff-125c-vsup3p63-r4-local.txt) and from 1.71375 to 1.71275 V at
  [sf, −40 °C, 2.97 V](../../sim/tb_threshold_accuracy/records/2027-01-01-sizing-sf-m40c-vsup2p97-r4-local.txt), the lowest-trip corner of the
  earlier sweep. Both ends were then run with the npn factors moved: the trip spans
  [1.70475 V](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-sf-m40c-vsup2p97-r5-local.txt) (sf, low) to
  [1.74975 V](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ff-125c-vsup3p63-r5-local.txt) (ff, high), inside 1.701 to 1.755 V by 3.75 and
  5.25 mV. `XR2` therefore stays at 33. The 45-corner grid of this screen is **pending**.
- **Row 8 at ss, 125 °C, 3.3 V: a graded flag, open and not explained.** In the netlist-derived W1 case code 00
  [asserts](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p3-r5-local.txt) on the committed netlist; with `XM8` at 0.8 it [did not](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p3-r4.txt).
  The LDO model takes the rail to 1.7515 V there, below the healthy window but 31.65 mV above the static trip of
  1.71985 V, so the static trip does not account for it. Every envelope case stays quiet. This point failed review on an
  earlier sizing too, so the 1.0 µm size is **not shown to be adequate** until it is understood.
- **Supply recovery with both rails in range: a false flag, fixed at tt, 27 °C, 3.3 V and open at two other points.**
  `sim/tb_supply_headroom/run_recovery.sh` holds the monitored rail at 1.764 V, code 00, and lowers the supply by
  0.3 V for about 100 ns. When the supply recovers, the edge lifts the tap above its settled value, and if it
  reaches the trip, `sticky` latches. The pulse shape is an assumption.

  | point | netlist | tap overshoot | result |
  |---|---|---|---|
  | tt, 27 °C, 3.3 V | `main` (`b3d8fd32…`) | +15.25 mV | [quiet](../../sim/tb_supply_headroom/records/2027-01-01-recovery-before-tt-vsup3p3-local.txt) |
  | tt, 27 °C, 3.3 V | `XM8` 0.8 | +33.63 mV | [**latches**](../../sim/tb_supply_headroom/records/2027-01-01-recovery-tt-vsup3p3-r4-local.txt) |
  | tt, 27 °C, 3.3 V | committed | +33.62 mV | [quiet](../../sim/tb_supply_headroom/records/2027-01-01-recovery-tt-vsup3p3-r5-local.txt) |
  | tt, 125 °C, 3.3 V | committed | +36.17 mV | [quiet](../../sim/tb_supply_headroom/records/2027-01-01-recovery-tt-125c-vsup3p3-r5-local.txt) |
  | tt, 27 °C, 3.63 V | committed | +33.63 mV | [**latches**](../../sim/tb_supply_headroom/records/2027-01-01-recovery-tt-vsup3p63-r5-local.txt) |
  | ff, 125 °C, 3.3 V | committed | +35.52 mV | [**latches**](../../sim/tb_supply_headroom/records/2027-01-01-recovery-ff-125c-vsup3p3-r5-local.txt) |
  | ff, 125 °C, 3.3 V | `main` | +14.42 mV | [quiet](../../sim/tb_supply_headroom/records/2027-01-01-recovery-before-ff-125c-vsup3p3-local.txt) |

  **The ff point is a regression from `main` that this record does not fix.** `main` cannot pass the 3.63 V point:
  its static trip there, 1.80791 V, is already above the rail. `XM8` = 1.0 only widens the gap between tap and
  trip; the overshoot is unchanged, because the edge couples into the high-impedance `vref` node. In a scratch
  probe at the ff point (not a committed record), an ideal 2 pF from `vref` to ground cut the overshoot to
  8.40 mV and no flag rose. A real device of that size, its start-up and its area are unchecked. #402 owns the
  waveform and the fix, and these points belong in its matrix.
- **Reference sizing.** The [excerpt of the earlier DC sweep](../../sim/fleet-receipts/2027-01-01-dr008-reference-sweep-excerpt.txt)
  holds the 45 corner, temperature and supply points of the chosen npn variant: trips of 1.710 to
  1.742 V with `XM8` at 0.5 and `XR2` at 35.26. Its deck was not kept, so it has no hashes and is **not a
  bench record**. The pnp and isolated-tap figures under *Alternatives considered* have no committed record.
- **Static trip (row 5), false flags (row 8) and idle current (row 11)**, full detector, npn factors nominal:

  | process, temperature | supply | code-00 trip (vs 1.728 V) | worst code | graded false flags | idle current, codes 00 / 01 / 10 / 11 |
  |---|---|---|---|---|---|
  | tt, −40 °C | 2.97 V | [1.71737 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup2p97-r5.txt) (-10.63 mV) | -10.63 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup2p97-r5.txt) | [20.911 / 20.864 / 20.793 / 20.718 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-m40c-vsup2p97-r5.txt) |
  | tt, −40 °C | 3.30 V | [1.72306 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup3p3-r5.txt) (-4.94 mV) | -4.94 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup3p3-r5.txt) | [23.433 / 23.376 / 23.295 / 23.208 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-m40c-vsup3p3-r5.txt) |
  | tt, −40 °C | 3.63 V | [1.72825 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup3p63-r5.txt) (+0.25 mV) | +0.25 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup3p63-r5.txt) | [25.977 / 25.897 / 25.804 / 25.706 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-m40c-vsup3p63-r5.txt) |
  | tt, 27 °C | 2.97 V | [1.72451 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup2p97-r5.txt) (-3.49 mV) | -3.51 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup2p97-r5.txt) | [23.663 / 23.481 / 23.361 / 23.275 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup2p97-r5.txt) |
  | tt, 27 °C | 3.30 V | [1.73043 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p3-r5.txt) (+2.43 mV) | +2.43 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p3-r5.txt) | [26.463 / 26.036 / 25.880 / 25.778 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup3p3-r5.txt) |
  | tt, 27 °C | 3.63 V | [1.73596 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p63-r5.txt) (+7.96 mV) | +7.96 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p63-r5.txt) | [30.495 / 28.633 / 28.410 / 28.291 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup3p63-r5.txt) |
  | tt, 125 °C | 2.97 V | [1.71995 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup2p97-r5.txt) (-8.05 mV) | -8.05 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup2p97-r5.txt) | [28.909 / 28.244 / 27.730 / 27.395 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup2p97-r5.txt) |
  | tt, 125 °C | 3.30 V | [1.72631 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup3p3-r5.txt) (-1.69 mV) | -1.69 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup3p3-r5.txt) | [32.387 / 31.003 / 30.349 / 29.963 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup3p3-r5.txt) |
  | tt, 125 °C | 3.63 V | [1.73246 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup3p63-r5.txt) (+4.46 mV) | +4.46 mV | [zero flags](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup3p63-r5.txt) | [37.809 / 33.938 / 33.008 / 32.554 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup3p63-r5.txt) |
  | ss, 125 °C | 2.97 V | **pending** | **pending** | **pending** | **pending** |
  | ss, 125 °C | 3.30 V | [1.71985 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ss-125c-vsup3p3-r5-local.txt) (-8.15 mV) | -8.15 mV | [**FLAGS ASSERTED**](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p3-r5-local.txt) | **pending** |
  | ss, 125 °C | 3.63 V | **pending** | **pending** | **pending** | **pending** |
  | ff, 125 °C | 3.63 V | **pending** | **pending** | **pending** | [44.019 / 36.452 / 34.716 / 33.948 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-ff-125c-vsup3p63-r5-local.txt) |
  | sf, 125 °C | 3.63 V | **pending** | **pending** | **pending** | [39.357 / 37.045 / 35.856 / 35.065 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-sf-125c-vsup3p63-r5-local.txt) |
  | fs, 125 °C | 3.63 V | **pending** | **pending** | **pending** | **pending** |

  The largest trip error of any code in this table is 10.63 mV, against ±27 mV, and its highest current is
  44.019 µA, against < 50 µA. **Pending, no complete set on this netlist** (their shard launched but was not collected, see the receipt): ss, 125 °C at 2.97 V; ss, 125 °C at 3.30 V; ss, 125 °C at 3.63 V; ff, 125 °C at 3.63 V; sf, 125 °C at 3.63 V; fs, 125 °C at 3.63 V. No mismatch run exists on this netlist.
  **Projection:** the last measured code-00 mismatch was 24.711 mV at 3σ (tt_mm, an earlier netlist). If it carries over,
  about 2 mV of the ±27 mV is left for every systematic term, and the spread above exceeds that, so row 5 would miss
  and a healthy rail at 1.764 V could flag (row 8). #35 and #166 own the verdict.
- **Latency (row 6), loaded collapse (row 3) and cold start (row 10)** at tt, 27 °C:

  | supply | worst latency (limit < 5 ns) | latency, `main` | `vref` / `vth` dip | dip, `main` | cold start: pin peaks (limit 1.95 V) |
  |---|---|---|---|---|---|
  | 2.97 V | [4.4481 ns](../../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup2p97-r5.txt) | [5.5077 ns](../../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup2p97.txt) | [7.124 / 26.67 mV](../../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup2p97-r5.txt) | 1.552 / 24.462 mV | pass: 1.50671 V |
  | 3.30 V | [4.1332 ns](../../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p3-r5.txt) | [3.6441 ns](../../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p3.txt) | [7.71 / 24.698 mV](../../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p3-r5.txt) | 1.511 / 24.681 mV | pass: 1.67427 V |
  | 3.63 V | [3.9049 ns](../../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p63-r5.txt) | [no worst case](../../sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p63.txt) | [8.2 / 24.67 mV](../../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p63-r5.txt) | 1.288 / 22.146 mV | pass: 1.84184 V |

  Latency is under 5 ns at all three supplies; at 3.3 V it is 0.49 ns slower than `main`. The collapse is **characterized, not
  graded**: no limit for the `vref` and `vth` excursions has been justified, and `vref` dips more than on `main` and than on the
  MOS stack (3.283 mV at 2.97 V). **Row 3 stays open** until a record sets an acceptance criterion (DR-007 clause 3). Both flag pins
  stay under the 1.95 V ceiling at start-up.
- **Supply sag**, `XM8` at 0.8 (`ea4bafaa…`): a 0.1 V sag from 2.97 V gave [5.113 to 5.212 ns](../../sim/tb_supply_headroom/records/2027-01-01-tb_supply_headroom-tt-r4.txt), over 5 ns,
  with a 1.441 V high level against the 1.44 V floor (`main` 7.622 to 9.713 ns). The committed 1.0 µm is slower at a static 2.97 V by 0.18 ns, so expect it to be worse here too; that run is pending. #402 owns the supply-transient case.

## The operator trigger is DR-007 clause 5, unchanged

Clause 5 sends the trade between rows 5, 2 and 11 to the operator if a **cascoded**, untrimmed,
in-tree compensated core cannot bring the code-00 trip inside ±27 mV across 2.97–3.63 V without
exceeding 50 µA. This core is such a core. It is **not pulled and not
cleared**. The `XM8` L = 0.8 miss at the high npn factors was a miss of that sizing: at 1.0 the same point is under
50 µA with the trip in band, before mismatch. What remains under #90 is listed in
[`design/README.md`](../../design/README.md#compensated-threshold-reference-90). If a sizing that holds the trip
cannot hold 50 µA, #90 files the trade with `loom-daemon operator-decision apply`, as clause 5 says.

## What this does not settle

- **Mismatch and the full PVT campaigns** (#34, #35, #166). The stack is two unit npn devices, and
  their mismatch has not been simulated here. The stack is adopted before that data because the MOS
  stack it replaces already fails at ss without mismatch. Adoption claims no row 5 result: if #35 finds
  the npn mismatch too large, this clause is what it reopens.
- **npn process spread.** All five FET sections include `parameters_res_nom.spice`, which holds the
  npn saturation-current and gain factors (`sw_func_rdn`, `sw_func_pw_rs`) at nominal. **So no
  tt / ss / ff / sf / fs run exercises the npn stack.** With those two factors at the PDK's low and high
  values, the code-00 trip at ss, 125 °C, 3.3 V moves by
  [−11.50 and +10.50 mV](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ss-125c-vsup3p3-r4-local.txt)
  (`run_npn.sh`; 1.71075 to 1.73275 V, inside 1.701 to 1.755 V). At ff, 125 °C, 3.63 V the same shift
  reaches [1.74975 V](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ff-125c-vsup3p63-r5-local.txt), 5.25 mV inside the upper edge before any mismatch.
  The review's `ff_hh` trip, with `XM8` at 0.8, was 1.75440 V. #34 owns the
  corner campaign and must include sections that move them (`ll`, `hh` and their FET
  combinations); `mc` moves `sw_rdn` by a sigma of only 0.025 on 120 and does not replace them.
- **Resistor corners.** The `ss`, `ff`, `sf` and `fs` sections use nominal resistors. `vref` now
  includes a resistor drop set by a ratio of like resistors (`XR8` to `XR1`), which should cancel
  sheet-resistance spread to first order; that is an argument, not a result.
  The stack current itself still scales as 1/R, so each V_BE moves by V_T·ln(R ratio): for the PDK's −15 % sheet
  corner, about +11 mV over two junctions at 125 °C (hand estimate from the PR #403 EE review), before any
  correlated npn shift. #34 owns the resistor sections.
- **Fast supply edges** (#402, including the two recovery points above that latch) and the **layout** (#399, which must draw this netlist, including
  two npn devices that no block in `layout/` uses yet, and the longer comparator `XM8`).
- **Area** (row 12). The ladder, the nfet pair of the core and `XM8` are larger.

## Alternatives considered

- **Keep the MOS stack and re-centre it** — rejected on the matched records above. In isolated-tap
  probes of `476bcad3…` (the reference alone, not committed bench records) the code-00 tap spread
  82 mV from ss to ff at 27 °C. That figure is about the tap of that sizing only.
- **Widen the MOS stack without a series resistor** — rejected on probes: the falling V_GS term
  moves `vref` by about 80 mV from −40 to 125 °C.
- **A substrate pnp stack** — in the earlier isolated-reference sweep (fleet group
  `rs-20270101T201657Z-39b27386-2c198d1df8018d8369c862e4002bc2cc`, not committed records) its best
  tap span over the 45 corner, temperature and supply points was 86 mV, against 57 mV for the npn
  stack.
- **A full bandgap with an amplifier** — not tried; it would cost current that row 11 does not have
  to spare.

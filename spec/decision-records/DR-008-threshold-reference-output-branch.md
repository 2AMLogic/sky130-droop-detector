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
3. **Lengthen the comparator's second-stage pull-down `XM8` from L = 0.5 to 0.8 µm.** At a 1.8 V rail
   `o1` idles well above ground, so `XM8` conducts against `XM7` continuously. The PR #403 review
   measured 26.879 µA through `XM7` at ff, 125 °C, 3.63 V, of 59.589 µA in total (reviewer run, not a
   committed record). A weaker `XM8` cuts that current. It also lowers the trip, which `XR2` restores,
   and slows the asserting edge.

## Evidence

Everything is **SIMULATED**.
[`design/README.md`](../../design/README.md#compensated-threshold-reference-90) lists the records
and says which netlist each one names.

The committed netlist is `detector_top.spice` `ea4bafaa…` (`threshold_ref.spice` `4d47a030…`,
`comparator.spice` `e1cbe65b…`). Its records carry `-r4` in their names (`-local`: one local
run; otherwise the fleet, [receipt](../../sim/fleet-receipts/2027-01-01-temperature-grid.md)).
[`design/README.md`](../../design/README.md#compensated-threshold-reference-90) tabulates them and names
the points that have none.

- **Idle current (row 11)**, 125 °C, 3.63 V, rail 1.8 V, both flags idle, codes 00 / 01 / 10 / 11:

  | process | before clause 3 (`36eea8d5…`, reviewer runs) | committed netlist |
  |---|---|---|
  | ff | **59.589** / 46.270 / 42.029 / 39.608 µA | [48.452 / 38.155 / 35.728 / 34.656 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-ff-125c-vsup3p63-r4-local.txt) |
  | sf | **52.804** / 48.581 / 45.440 / 43.110 µA | [42.189 / 38.980 / 37.321 / 36.213 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-sf-125c-vsup3p63-r4-local.txt) |

  Those records have the npn factors at nominal, which every FET section fixes. **With the PDK's high
  npn factors, ff at 125 °C, 3.63 V draws [53.959 µA](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ff-125c-vsup3p63-r4-local.txt) at code 00, 3.96 µA over the
  limit** (low factors: 43.518 µA; `run_npn.sh`, without the flag logic, whose nominal run is within
  0.01 µA of `tb_iq`). The high factors raise the tap by 10.26 mV, so the trip sits closer to the
  1.8 V rail and the comparator conducts more. The PR #403 review measured 51.075 µA in the PDK's `ff_hh` section and 48.007 µA
  in `ff_ll` (reviewer runs, not committed records), so the binding case is the **high** one.
  **Row 11 stays open, with a miss recorded outside the five named process sections.**
- **How the sizes were chosen.** `sim/tb_threshold_accuracy/run_sizing.sh` runs 16 combinations of
  `XM8` and `XR2` at one corner. At [ff, 125 °C, 3.63 V](../../sim/tb_threshold_accuracy/records/2027-01-01-sizing-ff-125c-vsup3p63-r4-local.txt)
  the old pair (0.5 / 36) draws 59.582 µA and trips at 1.74025 V; the chosen pair (0.8 / 33) draws
  48.445 µA and trips at 1.74275 V. At [sf, −40 °C, 2.97 V](../../sim/tb_threshold_accuracy/records/2027-01-01-sizing-sf-m40c-vsup2p97-r4-local.txt),
  the lowest-trip corner of the earlier sweep, the chosen pair trips at 1.71375 V, so these two points
  sit 12.75 and 12.25 mV inside the 1.701 to 1.755 V band. `XM8` L = 1.0 would save another 4.4 µA there, but in a one-run
  latency probe (tt, 27 °C, 2.97 V, `XR2` = 36, not a committed record) it was 0.18 ns slower than 0.8.
- **Reference sizing.** The [excerpt of the earlier DC sweep](../../sim/fleet-receipts/2027-01-01-dr008-reference-sweep-excerpt.txt)
  holds the 45 corner, temperature and supply points of the chosen npn variant: trips of 1.710 to
  1.742 V with `XM8` at 0.5 and `XR2` at 35.26. Its deck was not kept, so it has no hashes and is **not a
  bench record**. The pnp and isolated-tap figures under *Alternatives considered* have no committed record.
- **Static trip (row 5)**, full detector, 125 °C. At ss, 3.3 V, the corner that failed review, code 00 trips at
  [1.72231 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ss-125c-vsup3p3-r4.txt), 41.69 mV below the window edge. At ss it is
  [1.71576 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ss-125c-vsup2p97-r4.txt) at 2.97 V and [1.72850 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ss-125c-vsup3p63-r4.txt)
  at 3.63 V; at 3.63 V it is [1.74284 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ff-125c-vsup3p63-r4.txt) at ff,
  [1.72838 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-sf-125c-vsup3p63-r4.txt) at sf and [1.74406 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-fs-125c-vsup3p63-r4.txt)
  at fs. The largest error of any code is 16.06 mV. No mismatch run exists on this netlist.
  **Projection:** the last measured code-00 mismatch was 24.711 mV at 3σ (tt_mm, an earlier netlist).
  If it carries over, about 2 mV of the ±27 mV is left for every systematic term, and the
  corner spread alone exceeds that, so row 5 would miss at both edges. #35 and #166 own the verdict.
- **False flags (row 8)**: zero graded flags at ss, 125 °C, at [2.97](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup2p97-r4.txt),
  [3.3](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p3-r4.txt) and [3.63 V](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p63-r4.txt), and at
  125 °C, 3.63 V at [ff](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-ff-125c-vsup3p63-r4.txt), [sf](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-sf-125c-vsup3p63-r4.txt) and
  [fs](../../sim/tb_false_flag/records/2027-01-01-tb_false_flag-fs-125c-vsup3p63-r4.txt). The previous sizing flagged at the 3.3 V point.
- **Latency (row 6)** at tt, 27 °C, 2.97 V: worst of 12 cases
  [4.2705 ns](../../sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup2p97-r4-local.txt) against < 5 ns.
  The review measured 4.0285 ns before clause 3. With a 0.1 V supply sag from 2.97 V it is
  [5.113 to 5.212 ns](../../sim/tb_supply_headroom/records/2027-01-01-tb_supply_headroom-tt-r4.txt), over 5 ns, where `5fb1374d…` gave
  4.434 to 4.567 ns and `main` 7.622 to 9.713 ns. #402 owns the supply-transient case.
- **Loaded collapse (row 3): characterized, not graded.** `run_loaded.sh` applies no limit to the
  excursions of `vref` and `vth`, because none has been justified; row 5's static band is a
  different test. At tt, 27 °C, 2.97 V `vref` dips
  [7.121 mV and `vth` 26.654 mV](../../sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup2p97-r4-local.txt). On `5fb1374d…` the same bench gave 3.283 and 26.194 mV,
  and on `main` 1.552 and 24.462 mV, so the npn stack holds `vref` less well during the edge. **Row 3 stays open** until a record sets an acceptance criterion
  (DR-007 clause 3).
- **Cold start and pin levels (row 10)**, same run: the core starts from a cold supply and both pins peak at
  1.50671 V. The bench now fails above the 1.95 V ceiling and on a pre-enable `vref` more than 5 % from the
  pre-biased value in either direction. Other supplies and temperatures are **pending**.

## The operator trigger is DR-007 clause 5, unchanged

Clause 5 sends the trade between rows 5, 2 and 11 to the operator if a **cascoded**, untrimmed,
in-tree compensated core cannot bring the code-00 trip inside ±27 mV across 2.97–3.63 V without
exceeding 50 µA. This core is such a core. It is **not pulled and not cleared**. With
clause 3, ff and sf at 125 °C, 3.63 V are under 50 µA at nominal npn factors, and ff is over it at the
high ones. That shows this sizing fails there, not that no sizing can pass: `XM8` L = 1.0 draws 4.4 µA
less than 0.8 at ff with nominal factors, and has not been run with the high ones. What remains under
#90 is a sizing that covers them, and rows 5, 8 and 11 on the full detector over the grid. If a sizing that holds the trip still cannot hold 50 µA, #90
files the trade with `loom-daemon operator-decision apply`, as clause 5 says.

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
  reaches [1.75325 V](../../sim/tb_threshold_accuracy/records/2027-01-01-npn-ff-125c-vsup3p63-r4-local.txt), 1.75 mV inside the upper edge before any mismatch,
  and the idle current exceeds row 11. The review's `ff_hh` trip was 1.75440 V. #34 owns the
  corner campaign and must include sections that move them (`ll`, `hh` and their FET
  combinations); `mc` moves `sw_rdn` by a sigma of only 0.025 on 120 and does not replace them.
- **Resistor corners.** The `ss`, `ff`, `sf` and `fs` sections use nominal resistors. `vref` now
  includes a resistor drop set by a ratio of like resistors (`XR8` to `XR1`), which should cancel
  sheet-resistance spread to first order; that is an argument, not a result.
- **Fast supply edges** (#402) and the **layout** (#399, which must draw this netlist, including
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

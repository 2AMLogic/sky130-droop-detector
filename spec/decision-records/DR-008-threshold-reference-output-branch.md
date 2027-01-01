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
   | `XR2` | L = 58.8 | L = 36 | centres the taps on `vref` ≈ 1.88 V |
   | `XR3`–`XR6` | L = 5.123 / 7.685 / 7.685 / 225.433 | ×1.5 | the same ratios between levels, at less ladder current |

   DR-007 rejected a ladder resize **as a cure for supply drift**. That finding stands: the
   ladder moves here to re-centre the taps and save current, not to compensate anything.

## Evidence

Everything is **SIMULATED**.
[`design/README.md`](../../design/README.md#compensated-threshold-reference-90) lists the records
and says which netlist each one names.

- **Static trip (row 5) and false flags (row 8).** **Pending.** No trip or false-flag bench has run
  on this netlist over the tt temperature and supply grid.
- **Process, full detector.** **Pending.** The sizing came from a DC sweep of the reference and
  comparator (fleet group `rs-20270101T205749Z-b85d87a450b4866bd00a46e1ecd3e2e0`, **not committed
  bench records**). Its chosen variant kept the code-00 trip between 1.710 and 1.743 V over tt / ss
  / ff / sf / fs, −40 / 27 / 125 °C and 2.97 / 3.3 / 3.63 V. The committed netlist differs from that
  variant only in `XR2` (36 against 35.26) and rounded ladder lengths, which should lower the trip
  by about 3 mV. These are deterministic corners: no mismatch or Monte Carlo run exists on this
  netlist, so **row 5 stays open** until #35.
- **The case that failed review** (ss, 125 °C, 3.3 V), one local run per bench: code 00 trips at
  [1.71736 V](../../sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-ss-125c-vsup3p3-r3-local.txt),
  46.64 mV below the window edge, and draws
  [32.361 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-ss-125c-vsup3p3-r3-local.txt) idle. The matched
  `tb_false_flag` run is **pending**.
- **Idle current (row 11).** **Pending** on the grid. On the full detector code 00 draws [45.650 µA](../../sim/tb_iq/records/2027-01-01-tb_iq-tt-125c-vsup3p63-r3-local.txt) at tt, 125 °C, 3.63 V, one local bench run. In the sweep the chosen variant drew 46.8 µA
  at tt, 125 °C, 3.63 V and 33.6 µA at tt, 125 °C, 2.97 V. It **exceeded 50 µA at ff (61.4 µA) and
  sf (53.4 µA), 125 °C, 3.63 V**, mostly in the comparator.
- **Loaded collapse (row 3): characterized, not graded.** `sim/tb_ref_droop/run_loaded.sh` checks
  the stimulus, the start-up and the flags, and records the excursions of `vref` and `vth`. It
  applies no limit to them, because none has been justified; row 5's static band is a different
  test. The records so far are on `476bcad3…`, where the largest tap dip is 27.915 mV at tt, 125 °C,
  2.97 V; this netlist has none yet. **Row 3 stays open** until a record sets an acceptance
  criterion (DR-007 clause 3).
- **Cold start (row 10).** **Pending** on this netlist. The start-up device is four times longer and
  `vref` is lower, so the old records do not carry over.

## The operator trigger is DR-007 clause 5, unchanged

Clause 5 sends the trade between rows 5, 2 and 11 to the operator if a **cascoded**, untrimmed,
in-tree compensated core cannot bring the code-00 trip inside ±27 mV across 2.97–3.63 V without
exceeding 50 µA. This core is such a core. It is **not pulled and not cleared**. The sweep suggests
that the trip holds at all five corners while ff and sf still exceed 50 µA at 125 °C, 3.63 V. What
remains under #90 is to run rows 5, 8 and 11 on the full detector at those corners and then to try
lower comparator and reference current. If a sizing that holds the trip still cannot hold 50 µA, #90
files the trade with `loom-daemon operator-decision apply`, as clause 5 says.

## What this does not settle

- **Mismatch and the full PVT campaigns** (#34, #35, #166). The stack is two unit npn devices, and
  their mismatch has not been simulated here.
- **Resistor corners.** The `ss`, `ff`, `sf` and `fs` sections use nominal resistors. `vref` now
  includes a resistor drop set by a ratio of like resistors (`XR8` to `XR1`), which should cancel
  sheet-resistance spread to first order; that is an argument, not a result.
- **Fast supply edges** (#402) and the **layout** (#399, which must draw this netlist, including
  two npn devices that no block in `layout/` uses yet).
- **Area** (row 12). The ladder and the nfet pair of the core are larger.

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

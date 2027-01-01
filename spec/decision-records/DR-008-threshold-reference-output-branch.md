# DR-008: the compensated reference's output branch must hold temperature as well as supply

- **Status**: **proposed** — becomes ratified when the operator merges the PR carrying it
  (the ratify-by-merge path of DR-001).
- **Date**: 2027-01-01
- **Author**: Doctor agent, resolving the review of PR #403 (issue #90).
- **Amends**: [DR-007](DR-007-threshold-reference-supply-sensitivity.md) clause 2, in two
  places: "feeding the existing tap ladder unchanged" and the evidence line "Do not resize the
  ladder". The adopted topology (cascoded beta multiplier, untrimmed, in-tree), the clause 3
  constraint set and the clause 5 operator trigger all stand. **No fallback, target or stretch
  number changes, and no row is relaxed.**

## Context

DR-007 clause 2 takes `vref` = 2·V_GS(I) and states that it holds no temperature evidence. The
first implementation (`design/threshold_ref.spice` `0fadd650…`) met the supply box at 27 °C but
did not behave as that equation. Its W = 1 µm stack `XM1`/`XM2` took about 14 % of the
output-branch current at 27 °C and essentially none at −40 °C. The ladder took the rest, so
`vref` was the core current times the ladder resistance, and that current rises with
temperature. The review of PR #403 found the code-00 tap moving from 1.368 V at −40 °C to
2.031 V at 125 °C (3.3 V supply, tt), which asserts `live` on a healthy 1.8 V rail from 50 °C.
Row 8 forbids that across PVT. The resistor-fed core on `main` moves 106 mV over the same
range, in the opposite direction.

## Decision

1. **Size the output branch so the diode stack conducts at every temperature, and balance its
   falling V_GS with a resistor drop that rises.**

   | Device | Was | Now | Why |
   |---|---|---|---|
   | `XM1`, `XM2` | W = 1, L = 3, ×1 | W = 8, L = 3, ×2 | the stack, not the ladder, sets `vref` |
   | `XR8` | absent | `res_xhigh_po_1p41`, L = 8, in series above `XM1` | its drop rises with the core current and offsets the stack's fall |
   | `XM23`, `XM24` | ×9 | ×14 | keeps the stack conducting at −40 °C, where the core current is lowest |
   | `XR2` | L = 94.073 | L = 58.8 | see clause 2 |

   The core (`XM19`–`XM22`, `XM26`, `XR1`, `XR7`) and the start-up device `XM25` are unchanged.

2. **Shorten `XR2`, and only `XR2`.** The balance point of clause 1 falls near
   `vref` = 2.13 V instead of 2.37 V. Holding 2.37 V would need more resistor drop, which brings the
   rising temperature term back. The four taps therefore need a larger fraction of `vref`.
   `XR3`–`XR6` keep their lengths, so the ratios between the four levels stay as row 4 set them.
   DR-007 rejected a ladder resize **as a cure for supply drift**. That finding stands: the
   ladder is moved here to re-centre the taps, not to compensate anything.

## Evidence

The committed records are tabulated in
[`design/README.md`](../../design/README.md#compensated-threshold-reference-90): static trip and
false flags at −40 / 27 / 125 °C and 2.97 / 3.3 / 3.63 V, with the `main` netlist as baseline. All
are **SIMULATED** at process corner **tt**. Code 00 trips between 1.70864 and 1.74273 V over
those nine points, every code is within ±27 mV, and no graded case flags. That section also
lists the benches that still have no record on this netlist, row 11 among them: the wider
output branch draws more current, so clause 3's idle-current limit is open until it is measured.

Single-run sizing probes, **SIMULATED**, tt, 3.3 V, ngspice-47, `threshold_ref` alone, **not
committed bench records**:

| Code-00 tap | −40 °C | 27 °C | 125 °C |
|---|---|---|---|
| `main` (`3bbe5a2a…`) | 1.7737 V | 1.7285 V | 1.6681 V |
| first implementation (`0fadd650…`) | 1.3678 V | 1.7122 V | 2.0308 V |
| this record (`476bcad3…`) | 1.7075 V | 1.7157 V | 1.7216 V |

## What this does not settle

- **Process.** `vref` still rests on two threshold voltages and no trim. The same probes put the
  code-00 tap at 1.743 / 1.757 / 1.767 V at ss and 1.672 / 1.675 / 1.676 V at ff (−40 / 27 /
  125 °C, 3.3 V). The 27 °C ss-to-ff spread is 82 mV, against 87 mV for `main`, so this change neither
  causes nor cures it. At ss the tap is at or near the 1.764 V window edge, before the
  comparator's offset. `main` is there too (1.818 V at ss / −40 °C, 1.772 V at ss / 27 °C).
  Rows 5 and 8 over process belong to #34 and #35. If they fail there, the remedy is DR-007's
  deferred bandgap or an operator decision, not a wider band.
- **Fast supply edges** (#402) and the **layout** (#399, which must draw this netlist).

## Alternatives considered

- **Widen the stack only** — rejected on probes: with no series resistor the falling V_GS term
  dominates (about 80 mV of `vref` fall from −40 to 125 °C at ×14, W = 8, ×2).
- **Hold `vref` at 2.37 V and leave the ladder alone** — rejected on probes: every sizing tried
  near that voltage moved `vref` by more than 100 mV over temperature.
- **Supersede the topology** (bandgap) — not needed for the temperature term at tt; see *Process*.

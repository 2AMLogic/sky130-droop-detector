# DR-006: flag output levels — a regulated ratiometric limiter in place of the threshold-voltage string

- **Status**: **proposed**. Becomes ratified when the operator merges the PR
  carrying it (the ratify-by-merge path of DR-001).
- **Date**: 2026-12-26
- **Author**: Builder agent, implementing issue #366.
- **Changes**: how `flag_logic` sets the outputs' high level. It changes no
  spec row and no line of [DR-001](DR-001-target-spec-ratification.md): the
  *Output* bounds of row 10 (VOH ≥ 1.44 V, VOL ≤ 0.36 V, no output above
  1.95 V) and the detector-supply decision stand as ratified.

## Context

Every figure below is **SIMULATED**, not measured, with its corner and
testbench named. Block-level records are `design/flag_logic.spice` alone with
ideal sources; they are not row 10 evidence for the assembled detector.

The limiter that DR-001's design used set `vlim` from a resistor-fed string of
three diode-connected `nfet_g5v0d10v5` and an NMOS source follower:
`vlim = 3·Vgs(string) − Vgs(follower)`, about two threshold voltages of a 5 V
NFET. The 45-point screen of #354
(`sim/tb_flag_logic/records/2026-12-26-tb_flag_logic-pvt-screen.txt`) found
`vlim` between **1.2315 V** (sf, 125 C, 2.97 V) and **1.9921 V** (fs, −40 C,
3.63 V), 0.76 V against a 0.51 V window, with 16 points outside a bound.

What the 0.76 V is, read from that record:

| Term | Size | How it was read |
|---|---|---|
| Temperature | 0.317 V | tt at 3.3 V, −40 → 125 C: 1.7692 → 1.4523 V (2.07 mV/K, two thresholds) |
| Process | 0.303 V | sf against fs at 27 C and 3.3 V: 1.4724 against 1.7752 V. In this PDK's corner files `sf` is the *fast* NFET (`vth0` −45 mV) and `fs` the slow one, and the `delvto` of `nfet_g5v0d10v5` multiplies the shift by 2.5 at L = 0.5 µm |
| Detector supply | 0.10–0.30 V | tt at 27 C, 2.97 → 3.63 V: 0.1403 V; fs at −40 C: 0.302 V |

**Resizing inside that topology cannot close it.** The temperature term alone
(0.317 V) leaves 0.19 V of the window for process, supply and the output
stage's transient peak, and the three add to at least 0.25 V at any device
size. The general level `α·vdd + (1 − α)·3·Vth − Vgs` has its smallest
worst-case spread at α = 1/3: 0.22 V from the supply plus one threshold's
worth (0.31 V) from process and temperature, 0.53 V before any peak. That is
analysis on the measured terms above, not a simulated sizing sweep; no
resized variant was committed.

The alternative the detector offers is the detector supply itself, whose
window is ratified at 2.97–3.63 V: a level proportional to `vdd33` moves by
exactly its ±10 %, 0.34 V for a level centred in the window, and nothing else
in the block depends on it. `threshold_ref` is Vth-based and uncompensated
(`design/row5-error-budget.md`); a bandgap would be a new analogue block with
no trim in this flow. The ratiometric reference is the simplest level that
fits, and it needs a loop: a bare divider followed by the follower would add
one threshold voltage back.

## Decision

`vlim = vdd33 / 2` (ratio 0.503), set by a resistive divider and forced by a
loop around the existing follower. Netlist `design/flag_logic.spice`
(`klt netlist` of `design/flag_logic.sch`, staleness check `match`):

| Element | Devices | Role |
|---|---|---|
| Divider | `R1` (vdd33 → `vg`, L = 1150 µm), `R2` (`vg` → gnd, L = 1165 µm), xhigh poly 1.41 µm wide | `vg = 0.503·vdd33`; two same-type same-width resistors, so the ratio does not depend on the sheet resistance or its −1470 ppm/K |
| Amplifier | `M1`, `M2` NMOS pair 20/1 µm (gates `vlim`, `vg`), tail resistor `R3` (L = 850 µm), PMOS mirror `M23`, `M24` 20/1 µm | output `vcl` rises when `vg` > `vlim`; about 0.6 µA, gain about 90 |
| Follower | `M4` 40/0.5 µm, drain `vdd33`, gate `vcl`, source `vlim`; sink `M3` 0.5/20 µm, gate `vg` (was `R2`) | charges the reservoir and supplies the output stages; `M3`'s current follows `vg`, about 0.8 µA at tt |
| Reservoir | `C1`, `C3`, two 20 × 20 µm MIM units, 1.6 pF | supplies the output edges; 4× the old `C1` |
| Compensation | `C2`, `C4`, two 20 × 20 µm MIM units, 1.6 pF, at `vcl` | dominant pole of the loop |
| Output inverters | `M19`/`M21` W 24 → 8, `M20`/`M22` W 4 → 2 (L = 0.5 µm) | see *Why the output PMOS is 8 µm* |

The latch, the input inverter and the `qn` inverter are unchanged. The block
is 31 devices (was 25) and draws 0.5–0.8 µA more.

### Why the output PMOS is 8 µm wide

The transient peak above the static level is the falling edge's own: the
turning-off PMOS returns its channel charge to its drain, the output pin, in
proportion to W. Measured in the screen's dynamic deck at tt / 27 C / 3.3 V
(exploration probes, not committed records), maximum output over the static
level: +0.168 V at W = 24, +0.10 V at 12, +0.070 V at 8. Over the 45-point
box the ceiling margin is then 0.035 V (fs, 125 C, 3.63 V). The price is the
row 6 output-stage delay, re-measured below.

### Why the reservoir is 1.6 pF

Two things scale as 1/C1: the droop when both outputs rise (the 100 fF loads
charge from `vlim`) and the bump the *other* output sees when one falls. At
0.39 pF they were about 0.4 V and 0.095 V; at 1.6 pF, 0.18 V and 0.023 V (tt / 27 C / 3.3 V,
the screen's dynamic deck). The
recovery of the droop is set by `M4`, whose current rises exponentially with
its `Vgs`, and stays near a nanosecond up to about 2 pF. Four 20 µm units
rather than one 40 µm square so that the layout redraw (#368) can use one cap
cell.

### Loop dynamics (SIMULATED; a 5 µs supply ramp, then ±0.3 V supply steps
in 10 ns; probe deck, not a committed record)

| Corner | Start-up to 90 % of `vdd33/2` | Undershoot, −0.3 V step | Overshoot, +0.3 V step |
|---|---|---|---|
| tt / 27 C / 3.63 V | 2.2 µs | 0.001 V (1 %) | 0.013 V (7 %) |
| fs / −40 C / 2.97 V | 6.8 µs | 0.012 V (8 %) | 0.011 V (7 %) |

The loop slews at the pair's tail current into the compensation capacitor,
0.37 V/µs, which is what the start-up time is. The spec's *Output* text has
the consumer mask the flags while the monitored rail ramps, so nothing rides
on the first microseconds; it is recorded here as a known property, and it is
longer than the old limiter's 0.5 µs. With one compensation unit (0.8 pF) the
start-up halves and the cold-corner undershoot grows to 31 %; the second unit
was kept.

## Evidence

- **45-point screen**, `sim/tb_flag_logic/run_screen.sh`, batch fleet, record
  `sim/tb_flag_logic/records/2026-12-26-tb_flag_logic-pvt-screen-after-366.txt`:
  45 of 45 points within 1.44 V / 0.36 V / 1.95 V; static `vlim` 1.4892 V
  (fs, −40 C, 2.97 V) to 1.8320 V (ff, 125 C, 3.63 V); maximum output 1.5306 V
  to 1.9146 V (fs, 125 C, 3.63 V); supply current 1.712 µA (fs, −40 C,
  2.97 V) to 3.302 µA (ff, −40 C, 3.63 V), the same in set, hold, clear and
  idle; the limiter-bypass control exceeds the ceiling (3.3418 V), and the
  tt / 27 C / 3.3 V point agrees with the single-corner record below. A
  first submission the same hour returned 30 of 45 points (`dyn_3p30`:
  `batch_no_capacity` after the 600 s capacity wait) and is not kept.
- **Single corner**, tt / 27 C / 3.3 V, local ngspice-47:
  `sim/tb_flag_logic/records/2026-12-26-tb_flag_logic-tt.txt` (sequence check
  A and B pass, outputs −0.088 .. 1.729 V) and
  `verification/flag_logic/records/2026-12-26-flag_logic-tt.txt`.
- **Row 6 output-stage delay**, re-measured as the issue asks: the l0 droop
  case of `sim/tb_supply_headroom` with the glitch filter's output timed too
  (`live` and `flag_f` at 50 % of their swings; exploration deck over the
  same fixture, not a committed record). Whole-detector latencies are the
  committed records named below.

| Supply, tt / 27 C | Before (`W` = 24) | After (`W` = 8) |
|---|---|---|
| 3.3 V: filter output → `live` | 0.704 ns | 0.741 ns |
| 2.97 V: filter output → `live` | 0.820 ns | 1.007 ns |
| 3.3 V: whole detector, l0 (`tb_supply_headroom`) | 3.418 ns | 3.460 ns |
| 2.97 V: whole detector, l0 (`tb_supply_headroom`) | 5.754 ns | 5.943 ns |
| 3.3 V: worst of `tb_latency` (4 levels × 3 starts) | 3.869 ns | 3.911 ns |

At 3.3 V the row 6 target (< 5 ns) still holds. At 2.97 V the detector was
already at 5.75 ns after #167 and is now 0.19 ns slower; that miss is #167's
and this record does not claim it.

- **Row 7**, `sim/tb_min_width/records/2026-12-26-tb_min_width-tt.txt`: 10 ns
  and 50 ns droops assert at every level and `live` reaches VOH; the 2 ns
  stretch is reached by none, as before.
- **Row 11**, `sim/tb_iq/records/2026-12-26-tb_iq-tt.txt`: 47.437 / 44.790 /
  44.008 / 43.670 µA at codes 00 / 01 / 10 / 11 (were 46.738 / 44.091 /
  43.309 / 42.971), all inside the < 50 µA target at this corner. The flag
  logic's share, from the screen, is stated in `design/README.md`; the
  one-corner record makes no row verdict.
- Re-run on this netlist under `records/2026-12-26-<bench>-tt.txt`:
  `tb_supply_headroom`, `tb_latency`, `tb_iq`, `tb_min_width`, `tb_false_flag`,
  `tb_filter`, `tb_threshold_accuracy`, `tb_flag_logic`, and
  `verification/flag_logic`.

## Consequences

- **Layout.** `layout/flag_logic` still draws the old limiter and
  `layout/detector_top` assembles it. The divergence is carried as dated,
  hash-bound allowances in `tests/test_lvs_reference_fresh.py` and
  `tests/test_flag_logic_layout.py`, the pattern #342 used for the comparator
  input pair; the redraw is #368.
- **Area.** About 3.2 mm of poly (was 1.8 mm) and 1600 µm² of MIM (was
  196 µm²) in this block. No bound exists (DR-003 records the detector's
  figure); the DR-003 number moves when #368 rebuilds the assembly.
- **Margins.** About 0.05 V to the 1.44 V floor (fs, -40 C, 2.97 V) and
  0.035 V to the 1.95 V ceiling (fs, 125 C, 3.63 V). That is the price of a
  ratiometric level on a ±10 % supply: 0.34 V of the 0.51 V window is the
  supply's own span and up to 0.09 V the output stage's peak. A consumer
  that needs more should narrow the detector supply, not this block.
- **Start-up.** `vlim` takes 2–7 µs to reach its level after `vdd33` is up
  (above); the flags are masked at start-up by the spec's *Output* text.

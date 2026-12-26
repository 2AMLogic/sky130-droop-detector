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
| Amplifier | `M1`, `M2` NMOS pair 20/1 µm (gates `vrep`, `vg`), tail resistor `R3` (L = 850 µm), PMOS mirror `M23`, `M24` 20/1 µm | output `vcl` rises when `vg` > `vrep`; about 0.6 µA, gain about 90 |
| Follower | `M4` 40/0.5 µm × 4 (mult), drain `vdd33`, gate `vcl`, source `vlim`; sink `M3` 1.75/20 µm, gate `vg` (was `R2`) | charges the reservoir and supplies the `live` output stage |
| Replica | `M25` 10/0.5 µm (gate `vcl`); sink `M26`, `M29`–`M31`, four 0.5/20 µm in series (gate `vg`), node `vrep` | what the loop senses; carries no output load. About the follower's current density at about 1/14 of its current |
| Reservoir | `C1`, `C3`, each four 20 × 20 µm MIM units (MF = 4), 6.4 pF at `vlim` | supplies the `live` output edges |
| Sticky rail | `M27` 10/0.5 µm (as `M25`, gate `vcl`); sink `M28`, `M32`–`M34` (as the replica sink); reservoir `C5`, `C6` (as `C1`, `C3`, 6.4 pF), node `vlims` | supplies `M21` only, so `live` edges cannot discharge the held `sticky` level |
| Compensation | `C2`, `C4`, two 20 × 20 µm MIM units, 1.6 pF, at `vcl` | dominant pole of the loop |
| Output inverters | `M19`/`M21` W 24 → 8, `M20`/`M22` W 4 → 2 (L = 0.5 µm); `M21` from `vlims` | see *Why the output PMOS is 8 µm* |

The latch, the input inverter and the `qn` inverter are unchanged. The block
is 43 devices (was 25).

### Why the loop senses a replica and the reservoir is 6.4 pF

The first revision of this change closed the loop on `vlim` itself with a
1.6 pF reservoir. Review of PR #370 found two failures the 45-point screen's
sequences do not reach (SIMULATED, 100 fF per output):

- Under repeated output transitions the loop raised `vcl` to hold `vlim`
  against the switching load. When the load stopped, `vcl` stayed high (it
  slews at about 0.37 V/µs) and the follower, with a sink below 1 µA, left
  `vlim` high: 1.924 V, and `sticky` peaked at 1.992 V on the next CLR (fs,
  125 C, 3.63 V). With the replica the loop never sees the load, so `vcl`
  does not move with it.
- One 10 ns droop at 2.97 V gave a `live` peak of 1.401 V, and a second
  droop pulled the set `sticky` to 1.409 V (tt, 27 C). The replica alone
  does not change this; charge sharing does. 3.2 pF gave 1.437 V, 6.4 pF
  gives 1.484 V and 1.452 V.

The regression is `sim/tb_flag_logic/run_levels.sh`, record
`sim/tb_flag_logic/records/2026-12-26-tb_flag_logic-levels.txt`: 1.484 V,
1.452 V and a burst-then-clear maximum of 1.838 V; the first revision's
netlists fail all three (1.401, 1.409, 1.992 V).

A later review of PR #370 found that one shared reservoir still let `live`
discharge the held `sticky`: a second droop 100 ns after the first pulled it
to 1.428 V (tt, 27 C, 2.97 V), because the follower recharges over hundreds of
nanoseconds. `sticky` therefore has its own follower and reservoir (`vlims`).
The `close` case of `run_levels.sh` covers it: `sticky` stays at or above
1.470 V and the second `live` peak is 1.495 V
(`...tb_flag_logic-levels-r2.txt`: capture 1.511 V, held 1.483 V, burst
maximum 1.897 V, verdict pass). `live` still shares `vlim` with nothing but
its own edges, so its level under sustained toggling still sags (below).

The cost of the replica is that `vlim` sags under a sustained load instead of
being regulated back: down to 1.675 V from 1.831 V during a 2 µs burst of
10 ns pulses every 20 ns (fs, 125 C, 3.63 V; measured with both outputs on
`vlim`, not re-measured since the split). Continuous toggling at minimum
supply is not screened and would sit below the figures above.

### Repeated droops: the `live` follower carries more current

Review of PR #370 found that `live` lost its high level under repeated droops:
with the follower biased at about 0.5 µA, the output edges pulled `vlim` down
until the follower's `Vgs` had risen enough to supply them. SIMULATED:
`detector_top`, tt / 27 C / 2.97 V, level 00, 100 fF per output, 40 droops of
10 ns every 30 ns; lowest per-droop peak of `live`, floor 1.44 V. The previous
netlist fell to 1.429 V by the 10th droop (probe decks).

The fix runs the `live` follower at about 3.5 times the sink current, four
times as wide, and pays for it by running the replica and the `sticky` branch
at a quarter of the previous current. The lowest peak is now **1.469 V**
(`...tb_flag_logic-levels-r3.txt`, `train` case of `run_levels.sh`, the
regression added for this).

Rejected, from probes on copies of the netlist: a larger reservoir only delays
the sag (four times the size still reached 1.436 V by the 40th droop), and
wider sinks on all three branches passed ten droops by 10 mV but raised the
idle current past the room under row 11.

The margin is 29 mV, at one corner and one droop period. Other periods, PVT
corners and continuous toggling are not simulated.

### Replica matching (follower pair estimated by hand; no mismatch run)

Only `vrep` is regulated. `vlim` and `vlims` track it as well as `M4` / `M27`
and their sinks match `M25` and its sink.

- `M4` is 16 times the width of `M25` while `M3` carries about 14 times the
  current of the replica sink, so the two followers run at close to, not
  exactly, the same current density.
- In the pinned PDK (`libs.tech/combined`, section `tt_mm`), the active
  per-instance mismatch term of `nfet_g5v0d10v5` is in `delvto`, with
  coefficient 8.2e-3 V·µm (`continuous/models_global.spice`) over
  `sqrt(W·L·mult)`. That is 0.92 mV for `M4` (80 µm²) and 3.67 mV for `M25`
  or `M27` (5 µm²), so **3.8 mV (1σ) of threshold difference** between `M4`
  and `M25`, and **5.2 mV** between `M27` and `M25`.
- This is the followers' threshold term only. The output-level σ also depends
  on the sinks, the amplifier and the divider and needs circuit-level
  evaluation.

A `monte_carlo` run on the pinned model is still needed before ratification.

### Why the output PMOS is 8 µm wide

The transient peak above the static level is the falling edge's own: the
turning-off PMOS returns its channel charge to its drain, the output pin, in
proportion to W. Measured in the screen's dynamic deck at tt / 27 C / 3.3 V
(exploration probes, not committed records), maximum output over the static
level: +0.168 V at W = 24, +0.10 V at 12, +0.070 V at 8. Over the 45-point
box the ceiling margin is then 0.035 V (fs, 125 C, 3.63 V). The price is the
row 6 output-stage delay, re-measured below.

### Loop dynamics (previous netlist, not re-simulated; SIMULATED; `flag_logic` alone, outputs idle, a 5 µs
supply ramp, then ∓0.3 V supply steps in 10 ns; probe deck, not a committed
record)

| Corner | `vlim` reaches 90 % of `vdd33/2`, after the ramp ends | Under/overshoot on the steps |
|---|---|---|
| tt / 27 C / 3.63 V | 4.4 µs | none seen |
| fs / −40 C / 2.97 V | 9.4 µs | none seen |

Start-up is the loop slewing the compensation capacitor. The spec's *Output*
text has the consumer mask the flags while the monitored rail ramps; it is
recorded here as a known property, and it is much longer than the old
limiter's 0.5 µs.

## Evidence

All simulated. **The 45-point screen has not been completed on this
netlist**: fleet submissions on 2026-12-26 ran out of Spot capacity or session
time and produced no record. The record `...pvt-screen-after-366.txt` (45 of
45) is of the first revision and is not evidence for this netlist. This
decision should not be ratified until the screen has run.

- **Level regressions**, including 40 repeated droops:
  `...tb_flag_logic-levels-r3.txt` (pass; lowest repeated-droop `live` peak
  1.469 V, burst maximum 1.887 V).
- **Sequence check**, tt / 27 C / 3.3 V: `...tb_flag_logic-tt-r4.txt` (pass,
  maximum output 1.711 V).
- **Row 6**: whole detector, l0, 3.420 ns at 3.3 V and 5.883 ns at 2.97 V
  (`tb_supply_headroom` `-r4`); worst of `tb_latency` 3.871 ns (`-r4`). The
  2.97 V miss of the < 5 ns target is #167's and remains.
- **Row 11**, `tb_iq` `-r4`: 49.754 / 47.107 / 46.324 / 45.987 µA at codes
  00 / 01 / 10 / 11, inside < 50 µA at this corner with **0.25 µA to spare**.
  Other corners are not measured, and row 11 needs every corner.
- Also re-run: `tb_min_width` (`-r4`).
- Not re-run on this netlist: the start-up and loop step probes, and the
  filter-output → `live` delay probe.

## Consequences

- **Layout.** `layout/flag_logic` still draws the old limiter and
  `layout/detector_top` assembles it. The divergence is carried as dated,
  hash-bound allowances in `tests/test_lvs_reference_fresh.py` and
  `tests/test_flag_logic_layout.py`, the pattern #342 used for the comparator
  input pair; the redraw is #368.
- **Area.** About 3.2 mm of poly (was 1.8 mm) and 7200 µm² of MIM (was
  196 µm²) in this block. No bound exists (DR-003 records the detector's
  figure); the DR-003 number moves when #368 rebuilds the assembly.
- **Margins.** Not established over PVT for this netlist (see *Evidence*), and
  the idle current is 0.25 µA under row 11 at the one corner measured. A
  ratiometric level on a ±10 % supply spends 0.34 V of the 0.51 V window on
  the supply's own span. The output-level mismatch σ is not evaluated
  (*Replica matching*).
- **Start-up.** `vlim` took 4–10 µs to reach its level after `vdd33` is up
  on the previous netlist (above); the flags are masked at start-up by the spec's *Output* text.

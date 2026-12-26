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
| Follower | `M4` 40/0.5 µm, drain `vdd33`, gate `vcl`, source `vlim`; sink `M3` 0.5/20 µm, gate `vg` (was `R2`) | charges the reservoir and supplies the output stages; `M3`'s current follows `vg`, about 0.8 µA at tt |
| Replica | `M25` 40/0.5 µm (as `M4`, gate `vcl`), sink `M26` 0.5/20 µm (as `M3`), node `vrep` | what the loop senses; carries no output load |
| Reservoir | `C1`, `C3`, each four 20 × 20 µm MIM units (MF = 4), 6.4 pF at `vlim` | supplies the `live` output edges |
| Sticky rail | `M27` 40/0.5 µm (as `M4`, gate `vcl`), sink `M28` 0.5/20 µm (as `M3`), reservoir `C5`, `C6` (as `C1`, `C3`, 6.4 pF), node `vlims` | supplies `M21` only, so `live` edges cannot discharge the held `sticky` level |
| Compensation | `C2`, `C4`, two 20 × 20 µm MIM units, 1.6 pF, at `vcl` | dominant pole of the loop |
| Output inverters | `M19`/`M21` W 24 → 8, `M20`/`M22` W 4 → 2 (L = 0.5 µm); `M21` from `vlims` | see *Why the output PMOS is 8 µm* |

The latch, the input inverter and the `qn` inverter are unchanged. The block
is 37 devices (was 25).

### Why the loop senses a replica and the reservoir is 6.4 pF

The first revision of this change closed the loop on `vlim` itself with a
1.6 pF reservoir. Review of PR #370 found two failures the 45-point screen's
sequences do not reach (SIMULATED, 100 fF per output):

- Under repeated output transitions the loop raised `vcl` to hold `vlim`
  against the switching load. When the load stopped, `vcl` stayed high (it
  slews at about 0.37 V/µs) and the follower, with a sink below 1 µA, left
  `vlim` high: 1.924 V, and `sticky` peaked at 1.992 V on the next CLR (fs,
  125 C, 3.63 V). With `M25` / `M26` the loop never sees the load, so `vcl`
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

### Repeated droops: `live` loses its high level (open, not fixed)

Found in review of PR #370 and reproduced. SIMULATED: `detector_top`, tt /
27 C / 2.97 V, level 00, 100 fF per output, 10 ns droops to 1.628 V every
30 ns, 0.01 ns step; probe decks on copies of the netlist, not committed
records. Peak of `live` per droop, floor 1.44 V:

| Netlist | 1st | 6th | 10th | 20th | 40th |
|---|---|---|---|---|---|
| this one | 1.511 V | **1.437 V** | **1.429 V** | not run | not run |
| follower sinks `M3` / `M26` / `M28` W 0.5 → 1 | 1.511 V | 1.453 V | 1.450 V | not run | not run |
| `vlim` reservoir × 2 | 1.525 V | 1.471 V | 1.446 V | not run | not run |
| `vlim` reservoir × 4 | 1.532 V | 1.502 V | 1.481 V | 1.448 V | **1.436 V** |

The base of this branch holds 1.554 V at the 10th droop (reviewer's figure,
not re-run). The follower is biased at about 0.5 µA and the repeated output
edges draw several µA on average, so `vlim` falls until the follower's `Vgs`
has risen enough to supply them. A larger reservoir delays that and does not
prevent it. The wider sinks pass ten droops by 10 mV, were not run longer, and
raise the idle current by an estimated 1.5 µA against about 1.0 µA of room
under row 11's 50 µA. None of these is applied. `run_levels.sh` has no
repeated-droop case yet. This record should not be ratified with the failure
open.

### Replica matching (follower pair estimated by hand; no mismatch run)

Only `vrep` is regulated. `vlim` and `vlims` track it as well as `M4` / `M27`
match `M25`, and `M3` / `M28` match `M26`.

- At tt / 27 C / 2.97 V, idle, `M4` runs at 0.52 µA with `Vgs − vth` =
  −0.238 V (weak inversion) and `M3` with `Vgs − vth` = +0.699 V (strong
  inversion). SIMULATED: one local operating point of `design/flag_logic.spice`
  alone, probe deck, not a committed record.
- In the pinned PDK (`libs.tech/combined`, section `tt_mm`), the active
  per-instance mismatch term of `nfet_g5v0d10v5` is in `delvto`, with
  coefficient 8.2e-3 V·µm (`continuous/models_global.spice`) over
  `sqrt(W·L·mult)`. For a 40 / 0.5 µm follower that is 1.83 mV per device, so
  **2.59 mV (1σ) of threshold difference** between `M4` and `M25`, and likewise
  `M27`. An earlier revision of this record quoted 41 mV from a `voff` term of
  the legacy model, which the pinned section does not use; that figure and the
  0.7–1.2σ comparison drawn from it are withdrawn.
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

### Loop dynamics (SIMULATED; `flag_logic` alone, outputs idle, a 5 µs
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
netlist**: the fleet submission of 2026-12-26 waited for Spot capacity past
the session limit and produced no record. A second submission the same day,
of the netlist with the separate sticky rail, was still refused
(`batch_no_capacity`) after about 17 minutes and was stopped, again with no
record. The record
`...pvt-screen-after-366.txt` (45 of 45) is of the first revision, without
`M25` / `M26` and with 1.6 pF, and is not evidence for this netlist. This
decision should not be ratified until the screen has run.

- **Level**, tt / 27 C / 3.63 V, `flag_logic` alone, idle: `vlim` 1.8267 V
  (the start-up probe above, not a committed record); the ideal half-supply
  value is 1.815 V.
- **Level regressions**: `...tb_flag_logic-levels-r2.txt` (above).
- **Sequence check**, tt / 27 C / 3.3 V: `...tb_flag_logic-tt-r3.txt` (pass,
  maximum output 1.711 V).
- **Row 6**, re-measured: filter output → `live` 0.708 ns at 3.3 V and
  0.955 ns at 2.97 V (0.704 / 0.820 ns before #366; probe deck, tt / 27 C,
  l0, not a committed record). Whole detector, l0: 3.416 / 5.877 ns
  (`tb_supply_headroom` `-r3`); worst of `tb_latency` 3.867 ns (`-r3`). The 2.97 V
  miss of the < 5 ns target is #167's and remains.
- **Row 11**, `tb_iq` `-r3`: 49.008 / 46.361 / 45.578 / 45.241 µA at codes
  00 / 01 / 10 / 11, inside < 50 µA at this corner with 1.0 µA to spare (the sticky rail's sink adds about 0.8 µA).
- Also re-run: `tb_min_width` (`-r3`).

## Consequences

- **Layout.** `layout/flag_logic` still draws the old limiter and
  `layout/detector_top` assembles it. The divergence is carried as dated,
  hash-bound allowances in `tests/test_lvs_reference_fresh.py` and
  `tests/test_flag_logic_layout.py`, the pattern #342 used for the comparator
  input pair; the redraw is #368.
- **Area.** About 3.2 mm of poly (was 1.8 mm) and 7200 µm² of MIM (was
  196 µm²) in this block. No bound exists (DR-003 records the detector's
  figure); the DR-003 number moves when #368 rebuilds the assembly.
- **Margins.** Not established over PVT for this netlist (see *Evidence*). A
  ratiometric level on a ±10 % supply spends 0.34 V of the 0.51 V window on
  the supply's own span. The output-level mismatch σ is not evaluated
  (*Replica matching*).
- **Start-up.** `vlim` takes 4–10 µs to reach its level after `vdd33` is up
  (above); the flags are masked at start-up by the spec's *Output* text.

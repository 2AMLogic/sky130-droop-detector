# DR-007: the threshold reference needs supply compensation to meet row 5

- **Status**: **proposed** — becomes ratified when the operator merges the PR carrying it
  (the ratify-by-merge path of DR-001).
- **Date**: 2026-11-14. Detector baseline re-measured 2026-12-28 after the DR-006 flag-output change.
- **Number**: filed and reviewed as DR-003; renumbered because DR-003 (detector area), DR-004
  and DR-005 landed on main first, and renumbered again from DR-006 when main took that number
  for the flag output level limiter. Review comments and `sim/` records that say "DR-003" or
  "DR-006" about the threshold reference mean this record.
- **Author**: Builder agent, implementing issue #83.
- **Amends**: [DR-001](DR-001-target-spec-ratification.md) §(b) and
  `spec/target-spec.md` row 5's immunity floor (wording only; no simulated figure enters that
  file, per its header). It also closes the item
  [DR-002](DR-002-threshold-accuracy-statistical-form.md) left open under *"Noted, not part
  of this change"* ("the committed `threshold_ref` currently tracks the supply (≈0.31 V/V)
  … is not addressed here"). **No fallback, target or stretch number is changed.**
- **Implemented by**: #90 (the reference revision). This DR decides *what* to build; it
  builds nothing. A closed #83 does **not** mean the detector has stopped flagging at a
  nominal rail.

## Context

Row 3 permits the threshold reference to be "generated in-tree from the detector supply
rail (not ratioed to it)", and charges "its residual supply sensitivity … to the row 5
error budget". Row 2 names the supply corners 2.97 / 3.3 / 3.63 V. The static-trip
baseline cited in #83 was at 3.3 V. The December 10 W1 simulation already showed
code 00 asserting inside the healthy window at 3.63 V on an earlier detector netlist
(`sim/tb_false_flag/records/2026-12-10-tb_false_flag-tt-3p63V.txt`, tt / 27 °C).

This DR compares static trip voltages at all three supplies on the detector with
DR-006's compensated flag-output dividers. It uses the change in trip voltage to
decide whether row 3's architecture can meet row 5 untrimmed or needs supply compensation.

## Evidence

The trip and idle-current tables use the December 28 runs on `design/detector_top.spice`
at commit `5c51cd8f`, SHA-256 `b3d8fd32ac82057fb3ba2b307d1f9461a1604fa72862c2c8191f04cc2fe0b61e`.
The December 25–26 supply sweeps on `e033d5e3…` predate the output dividers.
The isolated reference measurements still apply to `design/threshold_ref.spice`
(`3bbe5a2a…`). All three benches use ngspice-47 and the explicitly selected open_pdks
revision `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
Results are **SIMULATED**, untrimmed, at **tt / 27 °C**. Issue #35 owns the
statistical row 5 verdict under DR-002.

### Trip point vs detector supply — `sim/tb_threshold_accuracy`

Real reference + comparator + filter + flag logic. All three supply points used a
20 µs hold at 1.9 V followed by a 1 mV/µs sweep to 1.45 V on one netlist and toolchain.
Each linked record gives all four trips at the external `live` pin's 0.9 V crossing,
downstream of the output divider.

At 3.3 V the code-00 trip was **1.74737 V** on pre-resize netlist `0fca89f6…`
with both ngspice-46 (`2026-11-05-tb_threshold_accuracy-tt.txt`) and ngspice-47
(`2026-11-14-tb_threshold_accuracy-tt-vsup3p3.txt`). The ngspice-47 record for
the #84 resize, `2026-11-14-tb_threshold_accuracy-tt.txt`, gives **1.74137 V**
on `c6307eb1…`, a decrease of **6.00 mV**. The later netlist with the widened
comparator input pair (`e033d5e3…`) gives **1.74043 V**.

| `VSUP` | code-00 trip | vs nominal 1.728 V | row 5 band | code-00 vs the 1.764 V window edge |
|---|---|---|---|---|
| 2.97 V | [1.66489 V](../../sim/tb_threshold_accuracy/records/2026-12-28-tb_threshold_accuracy-tt-vsup2p97.txt) | −63.11 mV (−3.506 %) | **OUTSIDE fallback** | +99.11 mV below |
| 3.30 V | [1.74043 V](../../sim/tb_threshold_accuracy/records/2026-12-28-tb_threshold_accuracy-tt-vsup3p3.txt) | +12.43 mV (+0.691 %) | inside target | +23.57 mV below |
| 3.63 V | [1.80791 V](../../sim/tb_threshold_accuracy/records/2026-12-28-tb_threshold_accuracy-tt-vsup3p63.txt) | **+79.91 mV (+4.439 %)** | **OUTSIDE fallback** | **43.91 mV inside the window** |

- **Two different quantities are quoted below; do not conflate them.** *Total one-sided
  error* at a corner is the trip minus the specified 1.728 V (+79.91 mV = +4.44 % of 1.8 V
  at 3.63 V). *Incremental supply drift* is the trip minus the same netlist's own 3.3 V trip
  (1.80791 − 1.74043 = +67.48 mV = +3.75 % of 1.8 V at 3.63 V). The remaining +12.43 mV
  (+0.69 %) is already present at the nominal 3.3 V supply and is not supply drift.
- **Total code-00 swing across row 2's box: 143.02 mV, i.e. +0.2167 V/V.** That is
  **2.65×** row 5's entire ±27 mV target band (54 mV peak-to-peak) and **1.32×** its
  ±54 mV fallback band (108 mV peak-to-peak) — from the supply term **alone**, at one
  corner, before any process, temperature or mismatch contribution.
- The defect is **two-sided**, not a single bad corner. At 3.63 V all four levels sit
  outside the fallback band (+79.91 / +78.21 / +75.78 / +73.36 mV); at 2.97 V **all four**
  are outside it too (−63.11 / −61.87 / −59.91 / −57.93 mV). **No level is inside the
  ±27 mV target band at either end of the box.**

### Reference and tap vs detector supply — `sim/tb_ref_droop`

Ideal comparator, so this isolates the reference from the comparator. Two records in
`sim/tb_ref_droop/records/` (`2026-12-25-tb_ref_droop-tt-vsup{2p97,3p63}.txt`):

| `vdd33` | `vref` | `vth` (code 00) |
|---|---|---|
| 2.97 V | 2.28821 V | 1.65536 V |
| 3.30 V | 2.38932 V | 1.72852 V |
| 3.63 V | 2.47994 V | 1.79409 V |

- `vref` moves **+191.74 mV (+0.2905 V/V)**; the code-00 tap **+138.73 mV (+0.2102 V/V)**.
- **The bias core accounts for the isolated tap's supply drift.** The divider ratio
  `vth`/`vref` is constant to about 1.1e-5 across the box (0.723430 to 0.723441, at the
  precision limit of the 5-decimal records), so `XR2`–`XR6` and the select mux contribute
  about 0.03 mV at most. **Do not resize the ladder.**
- **Decomposition of the 143.02 mV trip swing**: 138.73 mV (97.0 %) is the reference and
  4.29 mV (3.0 %) is the **full-chain residual** (trip minus tap), which grows
  +9.53 → +11.91 → +13.82 mV across the box. The residual can include comparator offset,
  reference-to-comparator loading, tap-to-input interaction and
  filter/flag-logic threshold shift. The comparator alone, on the current `comparator.spice`
  (`50c84800…`) at 3.3 V, reads **+11.84 mV** input-referred offset at the 1.728 V tap
  (`sim/tb_comparator/records/2026-12-23-tb_comparator-tt.txt`), which accounts for essentially
  all of the +11.91 mV residual at 3.3 V. What is not measured is that offset **across row 2's
  box** (`tb_comparator` takes no `VSUP`), so attributing the +9.53 → +13.82 mV trend to the
  comparator remains a hypothesis, left to #77's subsystem; it is small enough not to change
  this decision.
- **The monitored-rail stimulus exercises the isolated reference fixture.** The rail
  drives the ideal comparator expression, which has no feedback path to the reference
  or tap. To qualify row 3, apply the 1.8 → 0.9 V collapse to the loaded detector
  and measure both nodes with the real comparator connected (clause 3).

### The row 8 violation, as committed evidence

The 3.63 V sweep reports `NO MARGIN: would flag inside the LDO window`. **Two** of the
four levels trip inside the LDO ±2 % window (1.764–1.836 V), code 00 at 1.80791 V and
code 01 at 1.77021 V. Row 8 requires **zero** flags for any excursion inside that window,
and waveform W1 is exactly "static rail anywhere in 1.764–1.836 V".

With the rail held at 1.8 V and the detector supplied at 3.63 V, the code-00
`live` pin exceeded the 0.36 V idle limit during the 2–20 µs check. The runner
exited 3 before reporting any trip. [1.8 V hold transcript](../../sim/tb_threshold_accuracy/records/2026-12-28-tb_threshold_accuracy-tt-vsup3p63-flag-not-idle.txt)
The row 8 verdict uses the full `sim/tb_false_flag` bench, which #90 reruns.

### The cost at the low corner is missed detection, not false flagging

At 2.97 V the shallowest level trips at 1.66489 V, compared with 1.74043 V at 3.3 V.
Droops in the 75.54 mV band between those two voltages are **not
flagged** at the 4 % level. The supply term costs false flags at one end of row 2's box and
detection at the other.

## Decision

1. **Row 3's architecture, as built, cannot meet row 5 over row 2's supply box, untrimmed.**
   The supply term alone is 2.65× the target band and 1.32× the fallback band at a single
   nominal corner. There is no process, temperature or mismatch allocation that makes
   143.02 mV fit inside 54 mV. This is a **design conclusion, not a spec problem**: row 3
   anticipated a *residual* sensitivity charged to row 5, and +0.22 V/V at the trip point
   is not residual.

2. **The reference needs supply compensation. The adopted topology is a self-biased
   constant-g_m (beta-multiplier) current reference with a cascoded mirror**, feeding the
   existing tap ladder unchanged.

   *Why the present core fails, from its own netlist*: `XR1` (`res_xhigh_po_1p41`, L = 27)
   sets the core current as roughly (`vdd33` − 2·V_GS)/R, so the current is proportional to
   the supply to first order, and `vref` = 2·V_GS(I) then moves with it through the diode
   stack `XM1`/`XM2`. There is **no supply-rejection term anywhere in the cell** — the
   measured +0.2905 V/V is the topology working as drawn. Sizing does affect the figure:
   to first order the line gain is r/(R + r), where R is `XR1` and r is the incremental
   resistance of the diode stack (in parallel with the ladder), and both depend on size.

   *Why a beta-multiplier is the in-tree answer*: it sets the core current from a **ratio**
   of like quantities (a resistor and the W/L ratio of two matched nfets) with no `vdd33`
   term to first order, so the residual sensitivity becomes the mirror's output conductance
   rather than a divider ratio — and cascoding the mirror is the standard, untrimmed,
   in-tree way to push that residual down. It remains "generated in-tree from the detector
   supply rail (not ratioed to it)" exactly as row 3 requires: it is still powered from
   `vdd33`, it simply stops tracking it.

   **This topology choice is reasoning from the measured decomposition above plus the
   constraint set below. It is NOT simulated — no beta-multiplier has been netlisted or
   run in this repo.** #90 measures it and may refute it; if it does, #90 supersedes this
   clause with its own DR rather than quietly substituting a different cell.

   *What the topology does not, by itself, settle* (open for #90; none of it is decided
   here): (i) the present core's line gain has two terms — `XR1` and the diode stack's
   incremental resistance — so this DR does **not** establish that no sizing of the
   present cell could meet row 5; (ii) cascoding
   reduces line sensitivity at a headroom cost, and the absolute trip still depends on
   device and resistor variation; (iii) `vref` remains 2·V_GS(I), and V_GS has a threshold
   tempco of order −1 to −2 mV/K per device, which a beta-multiplier does not remove.
   **This DR contains no temperature evidence** (every record is tt / 27 °C), so row 5 over
   −40 to 125 °C is neither addressed nor claimed here.

3. **The constraint set #90 must hold** (this is the operative part of the decision):
   - **Untrimmed** — row 5 and DR-002 clause 3. A trim is a different architecture needing
     a superseding DR; it is not a route to meeting this row.
   - **In-tree, powered from the detector supply**, no sibling `consumes` edge (row 3). An
     external reference pin is row 3's *stretch* and needs an operator decision.
   - **Operational over 2.97–3.63 V** (row 2) using 5 V-class devices where the 3.3 V
     domain needs them. The cascode stack height competes with the `g5v0d10v5` V_GS at the
     2.97 V corner; headroom there is the first thing to check, not the last.
   - **Row 11 requires < 50 µA with the flag idle at a 1.8 V monitored rail.**
     At 3.63 V supply, code 00 asserts at that operating point and the bench exits 3
     before reporting current. Raising the rail to 1.9 V idles the flags and gives
     50.209–53.669 µA across the four codes. The table gives code-00 results on
     the same detector as the trip sweep. Each successful run checks both flags
     on all four codes throughout the 20–40 µs current averaging window.

     | `VDD` | monitored rail 1.8 V (row 11) | monitored rail 1.9 V (diagnostic) |
     |---|---|---|
     | 2.97 V | [33.500 µA](../../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup2p97.txt) | [33.428 µA](../../sim/tb_iq/records/2026-12-28-tb_iq-tt-rail1p9-vsup2p97.txt) |
     | 3.30 V | [45.097 µA](../../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup3p3.txt) | [42.581 µA](../../sim/tb_iq/records/2026-12-28-tb_iq-tt-rail1p9-vsup3p3.txt) |
     | 3.63 V | [Unmeasured (code 00 asserted)](../../sim/tb_iq/records/2026-12-28-tb_iq-tt-vsup3p63-flag-not-idle.txt) | [53.669 µA](../../sim/tb_iq/records/2026-12-28-tb_iq-tt-rail1p9-vsup3p63.txt) |

     At 3.30 V supply and 1.8 V rail the rerun reproduces all four currents in
     `2026-12-26-tb_iq-tt-r5.txt`. The code-00 no-increase limit at that point
     is **45.097 µA**. At 3.63 V the asserted flag leaves no idle
     baseline at the specified 1.8 V rail. #90 must demonstrate **< 50 µA at 1.8 V
     for every code and supply corner**. Require current no higher than the baseline
     where both designs reach idle at the same monitored rail, detector supply,
     process, temperature and select code.
   - **Verify monitored-rail rejection on the loaded detector.** Apply the 1.8 → 0.9 V
     collapse to the connected detector and record the excursions at both `vref` and
     `vth`. Use equivalent loaded fixtures for the existing and compensated designs
     before declaring row 3 met or setting a numerical preservation limit.
   - **Start-up must be explicit.** A self-biased cell has a stable zero-current state; it
     needs a start-up device and a testbench case that proves the core comes up from a cold
     rail. The detector must also still satisfy the row 10 enable statement (live flag high
     while the rail ramps, masked by the consumer).
   - **Re-run and commit rows 5, 6, 8 and 11** at all three supply corners — not 3.3 V
     alone. That is the mistake this DR exists to correct.

4. **Row 5's immunity floor binds across the full PVT corner box.** The three supply
   measurements in this record quantify the error at tt / 27 °C. The other process and temperature
   combinations must satisfy the same floor.
   The floor requires the shallowest level to sit ≥ 2 % + accuracy below nominal. The
   measured code-00 **total one-sided error** at 3.63 V is **+4.44 %** of 1.8 V (+79.91 mV
   against the specified 1.728 V). Of that, the incremental supply drift against the 3.3 V
   trip is **3.75 %** (+67.48 mV); the other 0.69 % (+12.43 mV) is present at nominal
   supply. **Holding the measured code-00 total error fixed**, the estimated nominal
   placement to reach the 1.764 V edge is **6.44 % below 1.8 V** (2 % + 4.44 %).
   Error varies with the tap, from +79.91 mV at code 00 to +73.36 mV at code 11.
   The measured trips at 3.63 V establish which settings violate immunity directly.
   The required 4 % and 6 % settings trip inside the window (1.80791 and 1.77021 V).
   The 9 % and 12 % settings clear it (1.71378 and 1.65736 V). Meeting row 8 at the
   required shallow settings calls for reducing the supply term in clause 2.

5. **No operator decision is triggered *by this DR*.** Implementation Guidance on #83
   routes a "row 5 is unmeetable untrimmed or the band must widen" conclusion to the
   operator rather than to a DR. That is **not** this conclusion: what is established is
   that the *present* core cannot meet row 5 (clause 1). That row 5 is reachable untrimmed,
   within the ratified rows, by replacing the bias core is a **hypothesis for #90 to
   test**, not a result — it is unsimulated, and #90 must show it, including cold start-up,
   headroom at the 2.97 V corner and quiescent current against clause 3. A design change is
   #90's. The
   condition that *would* trigger an operator decision is named here so #90 does not have
   to improvise one: **if a cascoded, untrimmed, in-tree compensated core cannot bring the
   code-00 trip inside ±27 mV across 2.97–3.63 V without exceeding row 11's < 50 µA**, then
   the trade between rows 5, 2 and 11 is the operator's, and #90 files it with
   `loom-daemon operator-decision apply` instead of relaxing a row.

## Alternatives considered

- **Resize the tap ladder** — rejected on measurement: `vth`/`vref` is already
  supply-independent to about 1.1e-5, so there is nothing to win. The ladder is not the defect.
- **Resize `XR1` or the `XM1`/`XM2` stack** — not adopted, on design judgement rather than
  measurement. Resizing can lower the line gain r/(R + r), but the trip swing must fall by
  at least 2.65× (143.02 → 54 mV) with nothing left for any other error term. The cell has no
  loop or cascode that rejects the supply, so the whole reduction has to come from the R : r
  ratio. Raising R lowers the core current, which also raises r and so gives part of the
  gain back; it also moves `vref`, and with it headroom at 2.97 V and the tap placement. No
  resized cell has been simulated: this record does **not** show that resizing cannot work.
  If #90 finds a sizing that holds clause 3, it supersedes clause 2.
- **Trim the reference** — rejected: row 5 is explicitly untrimmed and DR-002 clause 3
  makes a trimmed design a superseding-DR matter, not a route to a pass.
- **Move the levels deeper than row 4's 4 / 6 / 9 / 12 %** — rejected: it retunes ratified
  row 4 levels to mask a reference defect. At tt / 27 °C, the two shallowest settings
  already trip inside the healthy window at 3.63 V (clause 4). If it is ever the answer it is a spec
  change via DR plus an operator decision, never a quiet retune.
- **External reference pin** — rejected here: row 3's stretch, and the spec says it needs
  an operator decision.
- **Widen row 5's band to fit the measurement** — rejected: agents do not relax the
  ratified spec to make results pass.
- **A bandgap reference** — deferred because of its area and quiescent current cost.
  The diagnostic 1.9 V rail probe at 3.63 V supply already draws over 50 µA. Each trip target is
  a fraction of the fixed 1.8 V nominal, so absolute reference voltage error propagates
  through the selected tap ratio into the trip error.
  A bandgap remains a candidate for a superseding DR if the beta-multiplier's residual
  PSRR is insufficient at the 2.97 V headroom corner.

## Carried failure: recorded, not accepted

The market-key review of this PR at `204bb2fd` recommended operator escalation over
false flags on a healthy rail. The static simulations show **row 5 accuracy violations**
at both ends of the supply box and a **row 8 immunity violation** at 3.63 V, where
codes 00 and 01 trip inside the healthy window.

**Row 11's specified idle condition was unachieved at 3.63 V supply and 1.8 V rail.**
Code 00 asserts, so the idle current at that operating point is unmeasured. The
50.209–53.669 µA range is a diagnostic measurement at a 1.9 V rail (clause 3).
Issue #90 owns the correction and must rerun rows 5, 6, 8 and 11 at all three
supplies, including the < 50 µA check with the flags idle at 1.8 V for every code.
The operator-decision trigger in clause 5 stands.

## Not relaxed

No fallback, target or stretch value moves. Row 5's immunity floor is **tightened in
reading** — it now explicitly binds at every process, temperature and supply combination
in the PVT box — and nothing in row 2, 3, 4, 5, 8 or 11 is weakened. The
measured figures are recorded as failing the rows they fail.

## Consequences

- #90 has a proposed topology hypothesis and a constraint set, and is no longer blocked on
  an undecided architecture. The topology stays unsimulated until #90 shows it.
- #76 (row 5 error budget) gains the supply-sensitivity term as committed evidence at all
  three corners, in the `2026-12-28` set this DR cites. #92, which already merged,
  apportioned its budget from earlier-netlist figures — whether it needs a correction pass
  is #76's call. This DR does not assemble the budget.
- #35 keeps the statistical row 5 verdict (3σ, N ≥ 300 per corner, DR-002). Three static
  operating points cannot and do not produce one.
- The `tb_threshold_accuracy` sweep window is now wide enough to span the levels across the
  whole supply box (1.9 → 1.45 V at 1 mV/µs, both ends parameterised). The former
  1.8 → 1.55 V window could not measure code 11 at 2.97 V or code 00 at 3.63 V at all. Any
  future corner campaign (#34) must check that its window still spans the levels at the
  corner it runs; the bench fails closed (exit 3) when it does not.
- `tb_ref_droop` covers both ends of row 2's box with a single deck. The December 25
  result sections reproduce at both the 2.97 V and 3.63 V perturbed supplies.
- `tb_threshold_accuracy` checks the live flag during a constant-voltage hold
  before measuring any crossings. Its immunity line still reports a code-00 trip
  above the 1.764 V edge as `NO MARGIN: would flag inside the LDO window`.
  #90 uses W1 in `sim/tb_false_flag` for the row 8 verdict.

## Noted, not part of this change

- The full-chain residual accounts for about 3.0 % of the trip-point swing. The separate
  comparator contribution across the supply box remains a question for #77's subsystem.
- In `sim/tb_supply_headroom/records/2026-12-23-tb_supply_headroom-tt.txt`, all four
  codes assert at a steady 2.97 V with 5.754–5.784 ns latency. All four miss when a
  further 0.30 V sag takes the supply to 2.67 V. Reference drift reducing comparator
  overdrive is a possible contributor. The static-trip sweep ends at 2.97 V, and the
  sag also changes comparator headroom. These runs leave the cause of the dynamic
  misses open.
- Toolchain: the cited records ran ngspice-47, the `sim/toolchain.json` pin
  ([DR-004](DR-004-ngspice-toolchain-pin.md)). The December 25 runs used
  `klt 0.10.12.dev16` and the December 28 runs used `klt 0.9.2.dev111+g978f7464fae1`
  for PDK discovery. Signoff verification uses the separate klt 0.8.0 pin.

# sky130-droop-detector

A fast supply-droop detector on
[SkyWater sky130](https://github.com/google/skywater-pdk), the 130 nm open
PDK — it watches a regulated rail and raises a digital flag within
nanoseconds when the rail falls below a programmed threshold — designed by
AI agents driving [klayout-tools](https://github.com/2AMLogic/klayout-tools)
and the open-source xschem + ngspice flow.

**The specification is ratified (PR #8). All five schematic blocks have netlists
and single-corner simulations. The assembled layout carries the `flag_logic`
redrawn for the compensated flag output dividers merged in PR #370
([#368](https://github.com/2AMLogic/sky130-droop-detector/issues/368)) and
predates the compensated threshold reference
([#90](https://github.com/2AMLogic/sky130-droop-detector/issues/90)): its LVS
report matches the pre-#90 netlists, not the committed `threshold_ref` and
`detector_top`, until the redraw in
[#399](https://github.com/2AMLogic/sky130-droop-detector/issues/399). The
curated `sky130` DRC deck reports zero violations for the committed layout.
The native `sky130A_mr.drc` deck reports zero markers with status
`coverage_unknown`.** The [native report](layout/detector_top/drc.native.report.json)
records the deck SHA-256 `caf4a6b08cb12f78d6bb2d120737424c786b3bae8d6489234b9b269e91107bfc`.
The full PVT corner sweep (#34) and post-layout verification (#36) are
pending. `design/` carries the
xschem schematic and the committed `klt netlist --block` output for
`threshold_ref`, `comparator`, `glitch_filter`, `flag_logic` and the
`detector_top` that instantiates them. Each of spec rows 1-11 has a committed
testbench with at least one record, every one **simulated** at corner tt,
27 C — the [Reproduce](#reproduce) table below names each runner and its
record path. Spec row 5 (threshold accuracy) also has a committed mismatch
Monte Carlo campaign, **simulated** over process {tt, ss, ff, sf, fs}_mm + mc
at 27 C with N = 300 draws per section, and it does **not** meet its ±27 mV
target there: `sim/tb_threshold_mc/records/2026-11-06/record.txt` reads
`klt yield status: fail` with `sigma_target_met=false` on every one of its 24
keys. That record predates the 2026-11-14 sizing — its recorded netlist hash
no longer matches `design/detector_top.spice` — so for the current netlist it
is superseded pending #35's Monte Carlo campaign (see `design/README.md`,
"Records superseded by this sizing").
[`ROADMAP.md`](ROADMAP.md) states what comes later and what is not planned,
and points to the signoff record for status. Every figure here is simulated,
never measured, with its corner and testbench named in its record.

**Built agent-native.** Every specification, decision record, testbench, and
line of documentation here is produced by AI agents working from a ratified
spec and an append-only evidence trail — not human-authored work that agents
merely assisted with. Verification is the product: every claim traces to a
recorded result under PVT corners. Where the agents hit friction with the
open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction is
filed as a public issue against the tool itself, so the fix benefits everyone
using sky130, not just this repo.

## Why this block, on this PDK

The sibling [sky130-ldo](https://github.com/2AMLogic/sky130-ldo) regulates a
1.8 V rail, and its spec bounds how far that rail may move under a load step.
A droop detector is the companion that *observes* the rail: when a load
transient, a supply glitch or a regulator fault pulls the rail below a safe
level, it tells the digital side fast enough to act — stall a clock, hold a
state machine, or log the event.

It is a good canary because its hard requirement is **speed under the very
condition it detects**. The detector must decide in nanoseconds while the
rail it is watching, and possibly the rail it is running from, is
collapsing. That makes the reference, the comparator and their supply
connections the whole design, and it exercises transient simulation against
a realistic rail model rather than a DC operating point.

## Scope

- **In scope**: the threshold reference (or its interface), a
  continuous-time or fast-clocked comparator, a small threshold-select
  network, a glitch filter and sticky flag, and the testbench rail model
  built from `sky130-ldo`'s ratified output behaviour.
- **Not in scope**: the regulator. The monitored rail comes from
  `sky130-ldo`; this repo specifies its interface to that rail and stops.
- **A different block from the POR in `sky130-temp-por`.** A POR resolves a
  slow power-up and brown-out with a hysteretic trip; this detector resolves
  nanosecond-scale excursions on a rail that is already up. Same family of
  circuits, different block; the spec says so by name.

## Target specification (ratified — see [`spec/target-spec.md`](spec/target-spec.md), issue #2)

All rows are *targets*, not results. The source of truth is
[`spec/target-spec.md`](spec/target-spec.md) with
[`DR-001`](spec/decision-records/DR-001-target-spec-ratification.md); this
table must match it. The monitored rail is the `sky130-ldo` output (1.8 V
nominal, ±2% regulation window, 0–50 mA, per that repo's ratified spec at
`aaaae71`).

| Parameter | Fallback | Target | Stretch |
|---|---|---|---|
| Monitored rail | 1.8 V (`sky130-ldo` output) | 1.8 V | any rail 1.6–1.95 V |
| Detector supply | 3.3 V LDO input rail | 3.3 V LDO input rail | — |
| Threshold reference | generated in-tree | generated in-tree, no sibling `consumes` edge | external pin (operator decision) |
| Threshold settings | 1 fixed level, ≥ 5% below nominal | 4 levels, at 4 / 6 / 9 / 12% below nominal | 8 levels, programmable |
| Threshold accuracy over PVT | ±3% of nominal | ±1.5% of nominal | ±0.75% |
| Detection latency (100 mV overdrive) | < 20 ns | < 5 ns | < 1 ns |
| Minimum detected droop width | 50 ns | 10 ns | 2 ns |
| False-flag immunity | no flag for excursions inside the LDO's ±2% window | same, across PVT and noise | — |
| Glitch filter | rejects comparator pulses shorter than a designed width | same; must pass the minimum-width droop, delay counted in latency | — |
| Output | sticky digital flag + clear | same, plus a live (non-sticky) flag | — |
| Quiescent current | < 100 µA | < 50 µA | < 20 µA |
| Area | unspecified | unspecified | — |
| Signoff | DRC + LVS clean | DRC + LVS clean, post-layout re-verified | — |

Row 12 has no area budget. The bounding box of all non-text layout geometry,
including routes and process markers, measures 169.88 × 156.54 µm
(26,593.02 µm²). This is a lower bound for placement. Integrators must
allow for spacing to adjacent geometry, guard rings and keepouts.
[DR-003 boundary and clearance](spec/decision-records/DR-003-detector-area.md)

Maturity ladder: spec ratified → schematic simulated across PVT against
the rail model → layout DRC/LVS-clean → post-layout re-verification →
shuttle seat → measured silicon. **Current position: spec ratified; each of
spec rows 1-11 simulated at corner tt, 27 C with a committed record (the
batch records behind rows 1 and 5 ran worker ngspice 46 or an unrecorded
version; see DR-004), and the full PVT corner sweep still pending.** Rows 1, 2, 6, 7, 8, 9 and 10 are driven by
the behavioural rail envelope; rows 3, 4, 5 and 11 use an ideal source by
design — a static trip point or a quiescent-current bias — and every record
names its own stimulus. The one multi-section
campaign committed so far is row 5's mismatch Monte Carlo
(`sim/tb_threshold_mc/records/2026-11-06/record.txt`, simulated, process
{tt, ss, ff, sf, fs}_mm + mc at 27 C), in which row 5 does not meet its
±27 mV target. That failure stands at its pre-resize provenance. Issue #35
tracks the qualifying Monte Carlo campaign for the current design.

## Tool flow

- **Design and simulation**: xschem + ngspice, sky130 corner models,
  transient benches driven by a rail model derived from `sky130-ldo`.
- **Glitch filter and flag logic**: a handful of cells, simulated in
  ngspice; if it grows beyond that, cocotb + Icarus and Yosys/OpenROAD.
- **Layout, DRC, LVS**: klayout-tools (`klt`).

## Reproduce

Needs Python 3, `ngspice`, `jq` and [`klt`](https://github.com/2AMLogic/klayout-tools)
(pinned in `sim/toolchain.json` and `.github/klt-version`), plus the sky130A
PDK at the revision pinned in `sim/pdk.json`:

```
pip install ciel==2.6.1
ciel enable --pdk-family sky130 -l sky130_fd_pr f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7
```

The `ciel` install line is quoted from `2AMLogic/sky130-comparator#178`. Every
runner refuses to simulate if the installed PDK's `SOURCES` differs from the
pin, and writes a record (ngspice version, PDK sha, simulated results) to
`$RECORD` (stdout by default). Committed records are append-only evidence;
reproduce into a scratch path, never over a committed record.

| Bench | Command | Committed record |
|---|---|---|
| `sim/smoke` | `RECORD=/tmp/smoke.txt sim/smoke/run.sh` | `sim/smoke/records/2026-12-07-smoke-tt.txt` |
| `sim/tb_threshold_select` | `RECORD=/tmp/ts.txt sim/tb_threshold_select/run.sh` | `sim/tb_threshold_select/records/2027-01-02-tb_threshold_select-tt-r6-local.txt` |
| `sim/tb_ref_droop` | `RECORD=/tmp/rd.txt sim/tb_ref_droop/run.sh` | `sim/tb_ref_droop/records/2027-01-02-tb_ref_droop-tt-vsup2p97-r6-local.txt` |
| `sim/tb_rail_model_check` (batch fleet) | `RECORD=/tmp/rm.txt sim/tb_rail_model_check/run.sh` | `sim/tb_rail_model_check/records/2026-11-15-rail-model-tt.txt` |
| `sim/tb_comparator` | `RECORD=/tmp/tb_comparator.txt sim/tb_comparator/run.sh` | `sim/tb_comparator/records/2026-12-23-tb_comparator-tt.txt` |
| `sim/tb_false_flag` | `RECORD=/tmp/tb_false_flag.txt sim/tb_false_flag/run.sh` | `sim/tb_false_flag/records/2027-01-02-tb_false_flag-tt-vsup3p3-r6-local.txt` |
| `sim/tb_filter` | `RECORD=/tmp/tb_filter.txt sim/tb_filter/run.sh` | `sim/tb_filter/records/2027-01-02-tb_filter-tt-r6-local.txt` |
| `sim/tb_flag_logic` | `RECORD=/tmp/tb_flag_logic.txt sim/tb_flag_logic/run.sh` | `sim/tb_flag_logic/records/2027-01-02-tb_flag_logic-tt-r6-local.txt` |
| `sim/tb_iq` | `RECORD=/tmp/tb_iq.txt sim/tb_iq/run.sh` | `sim/tb_iq/records/2027-01-02-tb_iq-tt-vsup3p3-r6-local.txt` |
| `sim/tb_latency` | `RECORD=/tmp/tb_latency.txt sim/tb_latency/run.sh` | `sim/tb_latency/records/2027-01-02-tb_latency-tt-vsup3p3-r6-local.txt` |
| `sim/tb_min_width` | `RECORD=/tmp/tb_min_width.txt sim/tb_min_width/run.sh` | `sim/tb_min_width/records/2027-01-02-tb_min_width-tt-r6-local.txt` |
| `sim/tb_supply_headroom` | `RECORD=/tmp/tb_supply_headroom.txt sim/tb_supply_headroom/run.sh` | `sim/tb_supply_headroom/records/2027-01-02-tb_supply_headroom-tt-r6-local.txt` |
| `sim/tb_threshold_accuracy` | `RECORD=/tmp/tb_threshold_accuracy.txt sim/tb_threshold_accuracy/run.sh` | `sim/tb_threshold_accuracy/records/2027-01-02-tb_threshold_accuracy-tt-vsup3p3-r6-local.txt` |
| `sim/tb_threshold_mc` (batch fleet) | `RECORD_DIR=/tmp/tmc sim/tb_threshold_mc/run.sh` | `sim/tb_threshold_mc/records/2026-11-06/record.txt` (historical threshold-accuracy failure on the pre-resize detector) |
| `verification/flag_logic` | `RECORD=/tmp/fl.txt verification/flag_logic/run.sh` | `verification/flag_logic/records/2027-01-02-flag_logic-tt-r6.txt` |

**The committed detector is r7** (`detector_top.spice` SHA-256 `b201f549…`). It is the r6 detector
(`711d3396…`) plus three MIM capacitors that keep a slow supply sag from latching a false flag.
Records name the netlist they simulated, and the `-r6` ones describe r6.
[DR-008](spec/decision-records/DR-008-threshold-reference-output-branch.md)
adds an npn stack, a longer comparator pull-down and MIM capacitors in the reference.
The [corner results](design/README.md#compensated-threshold-reference-90) are
**SIMULATED** with ngspice-47 and open_pdks `f6eeac7`. At tt, 27 °C across
2.97 / 3.3 / 3.63 V, code 00 trips at 1.72451 / 1.73043 / 1.73596 V.
All four codes were quiet in the graded false-flag tests. Worst latency from full
100 mV overdrive to 50% of the live flag swing was 4.4464 ns. Cold start
passed at all three supplies.

**Row 6 misses its 5 ns target at ss, 125 °C.** The [worst envelope
latencies](design/README.md#latency-loaded-collapse-and-start-up) are 5.7431,
5.3310 and 5.0232 ns at 2.97, 3.30 and 3.63 V respectively. At 3.30 V,
`main` took 4.7889 ns. The longer comparator pull-down saves idle current
at the cost of speed. #90 keeps the sizing trade open and #34 owns the
full corner sweep.

With the monitored rail held at 1.764 V, a 0.33 V supply dip latched
`sticky` on the previous sizing (`-r5`) at tt / 27 °C / 3.3 and 3.63 V
and ff / 125 °C / 3.3 V. With the capacitor, both flags stayed below
0.36 V in all three [recovery tests](spec/decision-records/DR-008-threshold-reference-output-branch.md#supply-recovery),
which held the low supply for only 100 ns. **After a 1 µs hold r6 latched a false flag at tt, 27 °C**, and `main`
did not. r7 stays quiet at that point (+16.93 mV of tap overshoot, **SIMULATED**). **r7 still latches
on a 0.66 V sag from 3.63 V held for 1 µs** at ff and fs, 125 °C. Its cold start, loaded collapse and false-flag
grid are not recorded yet, and the latency figures above are r6.
At 125 °C in the PDK's `fs_hh` section, a 0.66 V sag from 3.63 V
**still latches a false flag**. This section lies outside the five named
process corners. #402 owns the supply waveform and its qualification.

The [old ss / 125 °C / 3.3 V W1 record](sim/tb_false_flag/records/2027-01-01-tb_false_flag-ss-125c-vsup3p3-r5-local.txt)
is **invalid**. The solver started code 00 at `vref` = 4.212 V on a 3.3 V supply.
The [rerun](sim/tb_false_flag/records/2027-01-02-tb_false_flag-ss-125c-vsup3p3-r6-local.txt)
starts each copy at 1.87 V and reports zero graded flags. The runners now
seed the npn nodes and both output pins for biased starts and reject
out-of-range initial references and flag voltages.
The simulated supply ramp starts at zero without a seed.

The [earlier fleet runs](sim/fleet-receipts/2027-01-01-temperature-grid.md)
cover superseded sizings. The comparator-only record above predates the
change to `XM8`. The smoke and rail-model records use no detector netlist.

The single-corner records dated 2026-12-23 were taken at the 16 um
comparator input pair (issue #167) and predate #90. The historical
`sim/tb_threshold_accuracy/records/2026-12-23-tb_threshold_accuracy-tt.txt`
uses a 1.8 → 1.55 V sweep. The November 6 Monte Carlo run predates
both resizes. The `2027-01-02-flag_logic-tt-r6` record was taken on the current netlists
and includes the negative controls; the historical
`verification/flag_logic/records/2026-11-05-flag_logic-tt.txt` predates both
resizes. The code-00 mismatch
before and after that sizing is the fleet record
`sim/tb_threshold_mc/records/2026-12-23-fleet-comparison/README.md`. Issue #35
tracks the threshold-accuracy campaign on the revised netlist.

`sim/rail_envelope` is a Python module used by the benches, with no runner of its own.
`sim/tb_threshold_mc/run.sh` likewise submits its 36 requests to the batch fleet.
`sim/tb_rail_model_check/run.sh` is different in kind: its netlist-form grid
is four `klt sim --batch-set` requests that run on the Spot batch fleet, never
as local `ngspice` loops, so it needs batch-fleet access. Its behavioural
envelope is a single local unit.

Negative controls (each is expected to exit non-zero; their records are
committed alongside the passing ones):

- `PDK_PIN=<pin file>` points `tb_ref_droop` and `tb_threshold_select` at a
  pin whose `sources_line` is wrong
  (`records/2026-10-23-negctl-wrong-sources-line.txt` in each bench).
- `smoke`: empty, missing-root and tampered `SOURCES`, and a failed `.meas`
  (`sim/smoke/records/*negctl*`, each header names the scratch edit made).
- `ENVELOPE_NEGCTL_MV=<mV>` pushes the rail-model W5 spike out of bound
  (`sim/tb_rail_model_check/records/2026-10-23-negctl-envelope-out-of-bound.txt`);
  `records/2026-10-23-negctl-tampered-pin.txt` covers a tampered LDO source pin.

`npm run check:ci` runs every tracked guard under `tests/`: each `.py` there is
a standalone, stdlib-only, PDK-free check, and the list comes from the git
index (`git ls-files`), so a new guard runs in CI and here without a
per-file edit; both call the same runner, `.github/run_guards.py`.
`npm run check:all` runs them and then the smoke bench with `RECORD=/dev/null`;
`npm test` is the same as `check:all`.

## Repo layout

```
spec/          target spec + decision records
design/        schematics / netlists (xschem)
sim/           testbenches + PVT corner results (ngspice)
verification/  rail-model and flag-logic checks
layout/        GDS + DRC/LVS reports (klayout-tools driven)
measurements/  silicon characterization (empty until tape-out)
```

## T1 evidence

The block's evidence-tier state is graded by `klt signoff`, not hand-read.
The block manifest is
[`manifests/sky130-droop-detector.json`](manifests/sky130-droop-detector.json)
and the committed verdict of record is
[`manifests/sky130-droop-detector.signoff.json`](manifests/sky130-droop-detector.signoff.json).
The committed record grades **6 of 11 T1 items `met`**. The overall tier is
still `null`.

| T1 item | Grade | Input | Committed evidence |
| --- | --- | --- | --- |
| 1 · Design sources | `met` | [Source inventory](attest/item1.json) | [Item 1](evidence/item1.json) |
| 2 · Layout | `met` | [Detector GDS](layout/detector_top.gds) | [Item 2](evidence/item2.json) |
| 3 · DRC clean | `met` | [Detector GDS](layout/detector_top.gds) | [Top-level DRC report](layout/detector_top/drc.report.json) |
| 4 · LVS clean | `met`, on a superseded reference (below) | [LVS request](layout/detector_top/lvs.json) against the pre-#90 netlist `b3d8fd32…`, not the committed [item 1 netlist](design/detector_top.spice) | [Top-level LVS report](layout/detector_top/lvs.report.json) |
| 10 · Repository hygiene | `met` | [Hygiene inventory](attest/item10.json) | [Item 10](evidence/item10.json) |
| 11 · Power delivery (structural) | `met`, same caveat for its LVS half | [Supply ERC request](verification/erc_supply.json) and the [LVS request](layout/detector_top/lvs.json) | [Supply ERC report](verification/erc_supply.report.json) and the [top-level LVS report](layout/detector_top/lvs.report.json) |

Item 3's `clean` was measured inside one deck, so the claim states what that
deck did and did not check. The report's input is the committed GDS, the same
hash items 2, 4 and 11 cite. Replaying it with
`klt drc --check layout/detector_top/drc.report.json --rerun` on the producer
toolchain pinned in the
[layout results](layout/detector_top/README.md#reproduce) returns `match`
(exit 0). The deck is `sky130`, content hash
`sha256:a12234d5571813c9f89b3dc0ff8d2a42600ea72276c29cef92b4985e4ab0f20b`.
It evaluated 100 rules and found no violations. The gaps are in the report's
`coverage` block, and the signoff record repeats these three lists verbatim
under item 3's `citation.coverage`.

- `layers_in_stream_without_rules` (6): `67/5`, `68/5`, `69/5`,
  `70/5`, `71/5`, `83/20`. The first five carry only labels in this stream
  (`li1.label` and `met1.label` to `met4.label` in the PDK's
  `sky130A.lyp`). `83/20` carries 42 boxes and is the curated deck's own
  extraction-only dummy-device marker, which no DRC rule reads.
- `rules_skipped` (53): `areaid_re.ongrid.1`, `capm2.enclosing.via4.1`,
  `capm2.separation.via4.1`, `capm2.space.1`, `capm2.width.1`,
  `dnwell.angle.1`, `dnwell.ongrid.1`, `hvntm.angle.1`, `hvntm.ongrid.1`,
  `hvtp.angle.1`, `hvtp.ongrid.1`, `hvtr.angle.1`, `hvtr.ongrid.1`,
  `lvtn.angle.1`, `lvtn.ongrid.1`, `met4.enclosing.capm2.1`,
  `met4.enclosing.via4.1`, `met5.angle.1`, `met5.area.1`,
  `met5.enclosing.via4.1`, `met5.holes_area.1`, `met5.ongrid.1`,
  `met5.space.1`, `met5.width.1`, `mf.angle.1`, `mf.ongrid.1`,
  `ncm.angle.1`, `ncm.ongrid.1`, `nsm.angle.1`, `nsm.ongrid.1`,
  `pad.angle.1`, `pad.ongrid.1`, `pwbm.angle.1`, `pwbm.ongrid.1`,
  `pwde.angle.1`, `pwde.ongrid.1`, `pwell_rs.angle.1`, `pwell_rs.ongrid.1`,
  `rpm.angle.1`, `rpm.ongrid.1`, `rpm.width.1`, `tunm.angle.1`,
  `tunm.ongrid.1`, `uhvi.angle.1`, `uhvi.ongrid.1`, `vhvi.angle.1`,
  `vhvi.ongrid.1`, `via4.angle.1`, `via4.ongrid.1`, `via4.space.1`,
  `via4.width.1`, `vpp.angle.1`, `vpp.ongrid.1`. Each reads a layer the
  stream does not draw. The report records each as `inapplicable` with reason
  `no_applicable_geometry`, so the run is an unconditional `clean`, not
  `clean_partial`.
- `deck_scope` (23): `cap2m`, `capm`, `ct`, `difftap`, `li`, `licon`, `m1`,
  `m2`, `m3`, `m4`, `m5`, `npc`, `nsdm`, `nwell`, `poly`, `psdm`, `rpm`,
  `urpm`, `via`, `via2`, `via3`, `via4`, `x`. These are the rule-id families
  the deck's rules claim to implement.

The deck also lists 348 `unmodeled_rules`, foundry rule ids it does not
transcribe, and a note that it does not check implant enclosure of diffusion
and tap. It has no latch-up or ESD rule. One unmodeled rule is `capm.2b_a`.
The PDK's own `sky130A_mr.drc` deck flagged it once in `glitch_filter` on the
pre-fix stream; the fix
([#280](https://github.com/2AMLogic/sky130-droop-detector/issues/280)) lifts
the via ladder clear of the plate, and the
[native report](layout/detector_top/drc.native.report.json) now records zero
markers. That native run is not a complete signoff either: the report marks
coverage unknown (`unmeasured_rule_execution`) because the native engine did
not measure per-rule execution. It also warns `deck_globals_not_supplied`
(`seal`, `thr`); here that is benign, because an unsupplied `$seal` falls to
`SEAL = true` and `$thr` only sets the thread count.

The curated report carries one voltage-domain warning. The stream draws `hvi`
(`75/20`), and beyond `nwell.enclosed.hvi.1` no rule applies an hvi-specific
threshold, so geometry inside the marker is checked against general-case
limits.

The CI grader (the [pinned](.github/klt-version) klt) passes item 3 on
`status: clean` alone. It reports the three lists and whether the GDS still
hashes to the report's input, and refuses on neither.
`tests/test_detector_top_layout.py` is the check that fails CI when a report
no longer matches the committed GDS, or when the LVS report is neither `match`
nor a mismatch its dated exception names.

On the committed stream, KLayout 0.30.13 matched all 67 devices, 37 nets and
8 pins, with zero errors.
The comparator input pair `XM3`/`XM4` is drawn at the netlist's W=16:
[#337](https://github.com/2AMLogic/sky130-droop-detector/pull/337) widened it in
`design/comparator.spice` and left the layout out of scope, #342 recorded the
resulting LVS `mismatch`, and [#344](https://github.com/2AMLogic/sky130-droop-detector/issues/344)
redrew `layout/comparator/comparator.gds` and rerouted the assembly to it. The
request checks MOS flavour and poly-resistor length and width. The report
lists 15 warnings, each explained in the
[layout results](layout/detector_top/README.md#results-klt-sky130-curated-deck).
The standalone [comparator LVS report](layout/comparator/lvs.report.json) also
records `match`. The comparator report was regenerated on 2026-12-24 and the
top-level report on 2026-12-27, after #368 redrew `flag_logic` for the
compensated flag output dividers and rerouted the assembly to it.

**Items 4 and 11 are not demonstrated for the committed netlist.** #90
replaced the `threshold_ref` bias core (24 → 35 instances) and did not redraw
the layout. The top-level report's `reference_sha256` is `b3d8fd32…`, the
pre-#90 `detector_top.spice`; the committed one is `b201f549…`. The
[`threshold_ref` report](layout/threshold_ref/lvs.report.json) likewise names
`3bbe5a2a…` against the committed `fbc442c4…`, and the
`comparator` report `50c84800…` against `29bb92aa…` (`XM8` lengthened). The pinned grader (klt 0.8.0)
passes item 4 on `status: match` and the GDS hash and does not compare the
reference, so the record still reads `met`. On the pre-capacitor
manifest, klt 0.10.19.dev160 graded items 4 and 11 `unmet`, `stale_evidence` (`reference_drift`).
`tests/test_lvs_reference_fresh.py` does compare the hashes and passes only
under three allowances dated 2027-01-01, each bound to the recorded and the
current hash. The `glitch_filter` and `flag_logic` reports name
the netlists committed beside them.
[#399](https://github.com/2AMLogic/sky130-droop-detector/issues/399) redraws
`threshold_ref` and `comparator`, rebuilds the assembly and removes the allowances; the
device and net counts above describe the pre-#90 netlist until then.

The analog `subckt-call` reference includes `vdd33` and `gnd` in the ordinary
LVS comparison, so the separate power-pin check reports
`power_connectivity.status` as `unchecked`. A `mismatch` there fails item 4.
For item 11, the ERC report finds one island each for `vdd33` and `gnd` and
zero findings on the well and substrate ties (the `vdd33` n-well assertion
covers the assembly's seven disjoint n-well regions).
Both reports identify the same assembled GDS, regenerated for the redrawn flag logic.

Item 9 grades `unmet`. Its [inventory](sim/inventory.json) still declares
ngspice 46, and the [attestation](evidence/item9.json) omits the executing
engine version. For the DR-007 bench changes, the file hashes come from the
`.fresh` envelope in pinned klt 0.8.0's item 9 `--check --format json` report.
The report lists `bash sim/run_all.sh` in `skipped_checks` and carries its
historical exit status: **no cold start has completed on the #90 netlist.**
One was attempted on 2027-01-01 with the pinned klt. `smoke` passed, then
`tb_rail_model_check`'s batch-fleet grid was refused capacity
(`batch_no_capacity`; one of its four netlist-form points finished) until klt
0.8.0's fixed 1800 s command limit ended the run as `cold_start … (timeout)`,
before any detector bench started. The individual detector benches, including the zero-supply transient,
do not exercise the complete inventory. The `-r6` update also carries the
historical local-only result and refreshes the runner hashes.
[Issue #272](https://github.com/2AMLogic/sky130-droop-detector/issues/272)
tracks a cold start with ngspice 47 and worker provenance.

CI re-attests items 9 and 10 with `--check` and compares a fresh signoff
record byte for byte with the committed verdict. To regenerate the record,
use the [CI grader pin](.github/klt-version).

```
uvx --from "klayout-tools==$(cat .github/klt-version)" klt signoff --manifest manifests/sky130-droop-detector.json --format json > manifests/sky130-droop-detector.signoff.json
```

(`klt signoff` exits 3 when any item is unmet; that is a valid run.)

## License

Apache License 2.0 — see [LICENSE](LICENSE).

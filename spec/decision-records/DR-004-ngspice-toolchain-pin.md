# DR-004: ngspice toolchain pin re-anchored to 47

- **Status**: **proposed** — becomes ratified when the operator merges the PR carrying it
  (the ratify-by-merge path of DR-001).
- **Date**: 2026-11-15
- **Author**: Builder agent, implementing issue #87.
- **Amends**: [DR-001](DR-001-target-spec-ratification.md) for simulator
  provenance and [DR-002, decision 2](DR-002-threshold-accuracy-statistical-form.md)
  for row 5. Each negative control must fail the DR-002 3σ grade for the band
  being claimed (±54 mV fallback, ±27 mV target, ±13.5 mV stretch). The
  [paired-draw test](#row-5-negative-control-grade) checks the upward trip
  shift against the full width of that band.

## Context

At `dde826a`, [the toolchain pin](../../sim/toolchain.json) still said 46.
Of the twelve **local ngspice** benches investigated in #87, nine already
had ngspice-47 records from `1dadde4`. The other three were `smoke`,
`tb_ref_droop` and `tb_threshold_select`. The batch rail-model and Monte
Carlo benches are outside that count.

### What moved

Issue #87 compares the November 5 ngspice-46 records with ngspice-47p1
reruns of the pre-resize design. Its rerun figures are reported in the issue.
The November 14 ngspice-47 records come from `1dadde4`, which also resized
the comparator and flag logic. The stages that changed are the comparator
tail (multiplier 4 to 6), the comparator mirror XM5/XM6 (W 4 to 2 µm), the
comparator second-stage and output inverters XM7–XM10 (widths halved), the
flag-logic input inverter and output inverters (widths doubled) and the
flag-logic `vlim` reservoir XC1 (10 × 10 to 14 × 14 µm). The comparator
input pair, the bias leg, the `threshold_ref` devices, the limiter string and
the glitch-filter netlist (header comments only) did not change. The
[sizing account](https://github.com/2AMLogic/sky130-droop-detector/commit/1dadde4f79d7822e69bdb1b76b239c168421448a)
is in the commit message. The four pairs below have different
`design/detector_top.spice` hashes (`0fca89f6…` and `c6307eb1…`).
The 47p1 column gives historical context only. The rerun outputs were never
archived, and the two committed columns span the resize, so the table
cannot establish how much of any change came from ngspice. The two
whole-detector runs likewise cannot apportion the 2 ns filter-pulse result
or the latency improvement among the circuit changes listed above. The three
same-circuit comparisons in decision 3 are the archived evidence for the
version change.
[Original run report](https://github.com/2AMLogic/sky130-droop-detector/issues/87)

SIMULATED at tt / 27 °C, with 3.3 V detector supply except for the indicated
2.97 V headroom case. Each pair of record links names the testbench and its
stimulus.

| Testbench and quantity | Nov 5 record, ngspice-46 | #87 rerun, ngspice-47p1 (issue report) | Nov 14 record, ngspice-47 (resized design) | Committed records |
|---|---:|---:|---:|---|
| `tb_false_flag`, W1 settled rail, graded case (V) | 1.7955..1.7995 | 1.8004..1.8006 | 1.8004..1.8006 | [Nov 5](../../sim/tb_false_flag/records/2026-11-05-tb_false_flag-tt.txt) / [Nov 14](../../sim/tb_false_flag/records/2026-11-14-tb_false_flag-tt.txt) |
| `tb_false_flag`, reported load-step excursion (V) | 1.6061..1.9262 | 1.6074..1.9273 | 1.6074..1.9273 | [Nov 5](../../sim/tb_false_flag/records/2026-11-05-tb_false_flag-tt.txt) / [Nov 14](../../sim/tb_false_flag/records/2026-11-14-tb_false_flag-tt.txt) |
| `tb_latency`, row 6 level 2 high start / worst envelope latency (ns), 100 mV overdrive through the full flag path including the filter, tt / 27 °C / 3.3 V | 4.811 / 4.9594 | 4.810 / 4.9593 | 3.102 / 3.1906 | [Nov 5](../../sim/tb_latency/records/2026-11-05-tb_latency-tt.txt) / [Nov 14](../../sim/tb_latency/records/2026-11-14-tb_latency-tt.txt) |
| `tb_supply_headroom`, level 1 live maximum at 2.97 V, zero sag (V) | 1.6158 | 1.6159 | 1.6447 | [Nov 5](../../sim/tb_supply_headroom/records/2026-11-05-tb_supply_headroom-tt.txt) / [Nov 14](../../sim/tb_supply_headroom/records/2026-11-14-tb_supply_headroom-tt.txt) |
| `tb_filter`, level 0 post-droop maximum (V) | 7.1589E-10 | 7.15889E-10 | −4.12708E-08 | [Nov 5](../../sim/tb_filter/records/2026-11-05-tb_filter-tt.txt) / [Nov 14](../../sim/tb_filter/records/2026-11-14-tb_filter-tt.txt) |
| `tb_filter`, level 0 peak on `live` during a 2 ns droop (V) | 2.00465E-09 (unflagged) | Unreported | 1.48258 (flagged) | [Nov 5](../../sim/tb_filter/records/2026-11-05-tb_filter-tt.txt) / [Nov 14](../../sim/tb_filter/records/2026-11-14-tb_filter-tt.txt) |

All three post-droop maxima are numerical zero at this scale (under 100 nV
in magnitude against a 0.36 V VOL limit). At tt / 27 °C / 3.3 V with a
100 fF load, the level-0 peak on the 2 ns pulse cleared the 1.44 V VOH
minimum by 42.58 mV. Levels 1–3 stayed below VOH. Row 7 requires the live
flag to assert at every level and corner. At the same corner and load,
the dedicated rail-to-live bench tested 2, 10 and 50 ns at 100 mV overdrive.
Level 0 reached the 1.44 V live-output high threshold at all three widths.
For levels 1–3, the 2 ns pulses missed that threshold, and 10 ns was the
shortest tested width to reach it. The all-level 2 ns stretch remains unmet
at this corner.
[Row 7 width sweep](../../sim/tb_min_width/records/2026-11-14-tb_min_width-tt.txt)

Both committed filter records flag the graded 10 ns and 50 ns droops at every level.
In the November 14 standalone filter sweep at this corner, a 0.590 ns pulse
was rejected and a 0.600 ns pulse passed. That sweep drives the filter at
the comparator output. Qualifying end-to-end rejection of a droop at the
monitored rail requires checking both live and sticky versus pulse width,
overdrive and corner.
The 3.1906 ns latency is the worst case at tt / 27 °C / 3.3 V in this bench.
The resized `tb_iq` simulation at the same corner and a 1.8 V DC rail
recorded 42.757–47.576 µA across the four codes, with code 00 drawing the
most. [November 14 idle-current record](../../sim/tb_iq/records/2026-11-14-tb_iq-tt.txt)
Qualifying the row 6 target of < 5 ns requires #34 to report the maximum
rail-to-flag latency across the PVT box and identify its binding corner.
Report minimum detected rail pulse width and detector idle
current at the same conditions. At the rail input, report both the longest
rejected pulse and the shortest detected pulse versus overdrive and corner.

## Decision

1. **Pin ngspice 47.** The `ngspice` field in `sim/toolchain.json` is the
   authoritative simulator major for local records and for every simulation
   used to support a current pass. The item 9 attestation records exit 0 for
   `bash sim/run_all.sh` and copies ngspice 46 from the inventory. The
   [runner](../../sim/run_all.sh) discards the bench records, so the executing
   simulator version is unknown.
   CI checks the committed bench files and carries forward that local-only
   exit status. The signoff manifest omits this attestation, and item 9
   grades `unmet` (`no_evidence`). Issue #272 tracks a fresh cold start
   with local engine provenance and worker reports for the four batch
   rail-model cases. Item 9 is re-cited after the inventory, attestation
   and signoff are updated together at 47.
   [Item 9 inventory](../../sim/inventory.json), [attested evidence](../../evidence/item9.json)
   and [cold-start follow-up](https://github.com/2AMLogic/sky130-droop-detector/issues/272)
2. **Keep the executing simulator's version banner.** The 47p1 build prints
   `ngspice-47`. That short stamp identifies the reported major. A new local
   run also stores the full output of `ngspice --version` in the indented
   `ngspice_version_banner:` block of the same bench record. To credit a pass,
   inspect the block for the executing build's reported version and build
   details, and check its major against the short stamp and the pin. The local
   driver exits before emitting a record if it cannot read the simulator version.
   A record with only the stamp can support a historical major-version comparison.
   For a batch run, use the executing worker's report as described in decision 4.
   [Record header implementation](../../sim/lib/pdk_pin.sh)
3. **Complete the three missing local records.** This PR appends the November
   15 records for [tb_ref_droop](../../sim/tb_ref_droop/records/2026-11-15-tb_ref_droop-tt.txt)
   and [tb_threshold_select](../../sim/tb_threshold_select/records/2026-11-15-tb_threshold_select-tt.txt).
   The [smoke record](../../sim/smoke/records/2026-11-15-smoke-tt.txt) came
   from `402f298` on main. All three stamp `ngspice-47`, and their
   `results:` sections match their respective ngspice-46 predecessors byte for
   byte. All three retain only the short simulator stamp and serve as historical
   major-version comparisons. The two reference records also predate the
   `ngspice_threads:` header added in `402f298`. The smoke record includes it.
   The December 7
   [reference-droop](../../sim/tb_ref_droop/records/2026-12-07-tb_ref_droop-tt.txt)
   and [threshold-select](../../sim/tb_threshold_select/records/2026-12-07-tb_threshold_select-tt.txt)
   reruns store the full ngspice-47 banner and reproduce both result sections
   byte for byte. Only header comments changed in `design/threshold_ref.spice`
   since the October runs. The circuit and pinned models are the same at
   tt / 27 °C. The [row 5 error budget](../../design/row5-error-budget.md)
   now derives the supply term from the December reference record, whose
   netlist hash matches the current source.
   [Earlier reference-droop record](../../sim/tb_ref_droop/records/2026-10-23-tb_ref_droop-tt.txt)
   and [earlier threshold-select record](../../sim/tb_threshold_select/records/2026-10-23-tb_threshold_select-tt.txt)
4. **Grade with the engine that ran the deck.** Every simulation-based pass
   claimed as current requires the pinned models and exactly ngspice major 47.
   This applies to earlier passes too, with no grandfathered simulation
   evidence. The signoff report credits 6 of 11 T1 items. They cover design
   sources (1), assembled layout (2), DRC clean within the evaluated deck
   coverage (3), top-level LVS match (4), repository hygiene (10) and
   structural power delivery (11). The supply ERC and LVS reports identify
   the same assembled GDS. [Tier report](../../manifests/sky130-droop-detector.signoff.json)
   and [DRC coverage and skipped rules](../../README.md#t1-evidence)

   Reviewers enforce the exact-major rule when accepting a simulation as
   evidence. For local records use decision 2. The drivers allow diagnostic
   runs on other majors. The CI signoff job runs the
   [local record guard](../../tests/test_record_ngspice_pin.py), which checks
   archived local stamps against the pin and preserves the named historical
   ngspice-46 records. To archive a new off-pin failure, save the complete
   driver record under a new dated filename in the bench's `records/`
   directory. In the [off-pin failure register](../../sim/off-pin-failures.json),
   enter its repository-relative path, executing ngspice major, SHA-256 of
   the original file, and the exact result line that shows the failure.
   Review the failed criterion and the full simulator banner against the record.
   Stage both files and run `python3 -I tests/test_record_ngspice_pin.py`.
   The exception covers only those bytes at that path. A registered record
   is historical failure evidence only. Every current pass still requires
   the pinned major and models. CI also checks the committed attestations and tier report.
   For a batch job the header identifies the submitting host. Set the
   top-level `"engine_version": "47"` in each qualifying `klt sim` request.
   For the four rail cases in #272 and each PVT case in #34, record the case,
   job ID, executing engine, major and worker banner together. Archive each
   worker report with its case entry.
   The cold-start runner discards bench output. For a rail job in #272,
   use its submitted request and job ID to recover the report and emit a
   candidate case entry for review. Run these commands for each of the four jobs.
   The jq expression pre-filters worker identity and the version token.
   Inspect the full banner separately.

   ```sh
   klt sim "$request" --backend batch --attach "$job_id" --format json > "$job_id.report.json" &&
   jq -ce --arg point "$point" --arg job "$job_id" '
     .environment | select(.remote.job_id == $job and .engine_host == "worker")
     | select(.engine == "ngspice" and .engine_version == "47" and .engine_build.probe == "ok")
     | .engine_build.version_banner as $banner
     | select($banner | strings | test("\\bngspice-47\\b.*[[:space:]]+[^[:space:]]"; "m"))
     | {point: $point, job_id: .remote.job_id, engine_host, engine, engine_version, version_banner: $banner}
   ' "$job_id.report.json"
   ```

   Before crediting a pass, inspect `environment.engine_build.version_banner`
   in the saved worker report. It must contain the complete version block.
   A null, abbreviated or truncated banner leaves the case unqualified, even
   if the job succeeded and the worker reported major 47. Verify the worker's
   [pinned sky130A models](../../sim/pdk.json) from its PDK revision for
   runner-installed models or the file hashes for staged inputs.

   Preserve every failure with its original provenance. A current pass requires
   the full row and detection of every required negative control. To reverse
   a failure on the same design, also rerun the failing case on-pin and show
   it passes, or identify and demonstrate a specific defect that invalidates
   the original result. Match its stimulus, corner, level and seed or
   statistical sample as applicable. A passing draw with a different seed
   leaves the original failure open. For a revised design, identify the
   revision and qualify the full row on that revision.
   [Full PVT campaign](https://github.com/2AMLogic/sky130-droop-detector/issues/34) and
   [klt sim request and worker-report fields](https://github.com/2AMLogic/klayout-tools/blob/c0f284c530e45adb9905e512d5aa385d705e390a/docs/cli/sim.md)

   **Spec row 1's rail-interface prerequisite remains unverified.** The
   November 15 `tb_rail_model_check` simulation (tt, 27 °C, 3.3 V) reported
   four ungraded LDO netlist cases for the 1↔50 mA step. At 0.33 µF,
   peak excursion reached 193.01 mV at 0 Ω ESR and 177.27 mV at 500 mΩ
   ESR, both above the 150 mV limit. All four cases exceeded the 20 µs
   limit for recovery to ±1%, with times from 96.7 to 612.5 µs. The record
   lists four job IDs and the submitter's `ngspice-47` banner. It omits the
   executing workers' versions. A successful item 9 cold start establishes
   that the benches ran. Row 1 requires qualifying evidence that the rail
   model meets the interface bounds before a detector row can rely on it.
   [Rail-model record](../../sim/tb_rail_model_check/records/2026-11-15-rail-model-tt.txt)
   and [upstream load-transient qualification](https://github.com/2AMLogic/sky130-ldo/issues/345).
   The detector inherits the 150 mV and 20 µs limits from `sky130-ldo`.
   Their competitiveness is an upstream LDO question. This block checks
   whether its rail model meets the [inherited interface limits](../target-spec.md#interface-to-the-monitored-rail-from-sky130-ldo).

   The exact-major pin scopes to ngspice only. The klt build is not pinned by
   this rule. `sim/toolchain.json` pins klt 0.8.0, and the December reference
   records stamp the local 0.9.2 development build. A record
   may be produced by another klt build. The `klt yield` figures that grade
   row 5, however, are admissible only from the pinned klt 0.8.0, and the
   record states which build computed them.

   klayout-tools 0.8.0 is the release used for signoff. The November 6 Monte
   Carlo record identifies a 0.9.2 development build of the klt submission
   client, ngspice 46 on the worker, and klt 0.8.0 for yield analysis.
   [Signoff pin](../../.github/klt-version)
   and [Monte Carlo record](../../sim/tb_threshold_mc/records/2026-11-06/record.txt)

### Row 5 negative-control grade

Shortening XR2, the resistor from `vref` to the top ladder tap, should raise
each selected tap voltage. The detector should therefore trip at a **higher**
rail voltage on the same falling sweep. The historical control shortened XR2
from 94.073 to 88 µm, for an expected tap shift of about +30 mV at nominal
conditions. That estimate alone cannot size the control for all three bands.

For a claim of ±B, size the control to raise the full-detector trip by more
than 2B. A compliant baseline mean can be as low as −B relative to its
setting, so a shift of exactly 2B could still leave the control on the +B
boundary. To cover that worst case, design for **>108 mV for fallback,
>54 mV for target and >27 mV for stretch**. Before collecting qualifying draws, select and
record the XR2 length for the claimed band using loaded detector sweeps at
the required levels and corners. Keep that length fixed for the campaign.
Only the ±1.5% target supports the competitive accuracy comparison. The
±3% fallback is a separate qualification grade. [Market review](https://github.com/2AMLogic/sky130-droop-detector/pull/98#issuecomment-7569817886)

Match the unperturbed detector's select code, supply, temperature, process section and
variation mode. Each `*_mm` baseline needs its own section with
`vary=mismatch`. Each `mc` baseline needs a perturbed `mc`, `vary=both`
control. The generator and its CI test currently pair all 36 `mc` groups with
`tt_mm`, `vary=mismatch` controls, which changes the sampled population.
Those 36 groups are ineligible for qualification with the existing pairing.
Update the generator and its test in #35 to use the selected length and
matched variation modes before launching the campaign.
[Ladder netlist](../../design/threshold_ref.spice),
[request generator](../../sim/tb_threshold_mc/gen_requests.py),
[request test](../../tests/test_threshold_mc_requests.py) and
[qualification campaign](https://github.com/2AMLogic/sky130-droop-detector/issues/35)

Before the run, fix the seed and draw count (N ≥ 300) for each group. Use
the same random draws in both decks. Pair by sample index and retain both
trip voltages and the worker-reported seeds. For each pair the effective
seeds must match for every enabled variation source. Missing, duplicated,
unconverged or unmatchable draws leave the group unqualified.
For each pair compute `dᵢ = Vtrip(control, i) − Vtrip(baseline, i)`
in mV. With `s_d` the sample standard deviation of the N differences, the
one-sided 95% lower confidence bound on their mean is
`L = mean(d) − t(0.95, N−1) × s_d / √N`, using the 95th percentile of
Student's t distribution with N−1 degrees of freedom.

Report N, the mean shift, `s_d`, L and the control's DR-002 untrimmed 3σ grade
for each group, against the band being claimed: ±54 mV for a fallback claim,
±27 mV for target, ±13.5 mV for stretch. A control that fails ±27 mV but passes
±54 mV does not count as detected under a fallback claim. Detection requires
**both L > 2B and a control that fails the claimed DR-002 grade**.
Equality or a smaller lower bound leaves the control undetected. The
November 6 level-0 `mc` yield report gives 10/300 control draws inside the
band and marks yield degradation detected. It reports no signed trip shift.
Issue #35 must extend the reducer, `sim/tb_threshold_mc/build_yield.py`, to
emit the signed shift and its lower bound and to check L against the claimed
band's full width before crediting a run.
[Archived yield report](../../sim/tb_threshold_mc/records/2026-11-06/klt-yield.json)

## Not relaxed

The committed same-circuit 46/47 pairs for `smoke`, `tb_ref_droop` and
`tb_threshold_select` have byte-identical `results:` sections. The broader
claim that all twelve local benches exited zero with the same verdict comes
from #87's unarchived 47p1 reruns on the pre-resize design. The November 5
and 14 records show that both W1 rail ranges lie inside the 1.764..1.836 V
normal window, both false-flag runs report zero flags in the graded cases,
and both worst envelope latencies meet the row 6 target of < 5 ns at this
corner. Those records span the resize.

**Row 5 (threshold accuracy) remains a design FAIL.** All 24 level/section
combinations failed the untrimmed ±27 mV, 3σ target in the November 6
`tb_threshold_mc` simulation (pre-resize detector, worker engine 46, 27 °C,
3.3 V, seed 20261105). The 20 mismatch-only cases had σ of 12.21–13.28 mV.
Even a perfectly centered trip point needs σ ≤ 9 mV. The four `mc` cases
requested both process and mismatch variation yet gave σ of only
4.52–4.71 mV. All four also failed the trip-accuracy grade. The error budget
uses the larger mismatch-only σ because the two families disagree about the
effect of enabling additional variation. In #35, probe per-device σ with the
requested `vary` modes to determine which variation actually reaches the
devices. [Row 5 error budget, §4](../../design/row5-error-budget.md#4-contributors-b-c-d--process-corner-mismatch-systematic)

All 24 row 5 cases reached DR-002's minimum of 300 converged draws. In 14 cases
the yield-fraction confidence interval missed the requested precision. At all
four levels of `ss_mm`, `sf_mm` and `fs_mm`, the baseline mean already lay
outside ±27 mV. Those twelve cases reported
`neg_control=not_detected`. [November 6 record](../../sim/tb_threshold_mc/records/2026-11-06/record.txt)

The resize in `1dadde4` kept the `threshold_ref` devices, comparator input
pair XM3/XM4 and bias leg XR1/XM1, and narrowed the XM5/XM6 mirror from
4 to 2 µm per device. At tt / 27 °C / 3.3 V the level-0 trip error fell
from +19.37 to +13.37 mV. Those two tt runs give no revised `fs_mm` result.
[Pre-resize trip](../../sim/tb_threshold_accuracy/records/2026-11-05-tb_threshold_accuracy-tt.txt)
and [resized trip](../../sim/tb_threshold_accuracy/records/2026-11-14-tb_threshold_accuracy-tt.txt).
Issue #166 covers mismatch, process spread and detector-supply
compensation, including the 3.63 V corner. Once the revision lands, #35 must
qualify it on-pin under DR-002 and apply the paired-draw test at every corner.
[Row 5 design revision](https://github.com/2AMLogic/sky130-droop-detector/issues/166),
[qualifying Monte Carlo campaign](https://github.com/2AMLogic/sky130-droop-detector/issues/35)
and [row 5 grading criteria](DR-002-threshold-accuracy-statistical-form.md)

**Row 8 fails at a required corner.** At `tt`, 27 °C and 3.63 V, the
December 10 stock `tb_false_flag` run recorded live peaks at or above
0.36 V in 11 of 12 graded envelope cases, spanning W1–W5. Only static W1
at 1.836 V kept live below the limit. The bench measured sticky across the
full envelope run, with levels 0 and 1 above the limit.

In the same run, the resized detector asserted both level-0 outputs during
the graded 10–95 µs interval, after clear and before the load step. With
ngspice 47 and the pinned sky130A models, the netlist-derived rail stayed
at 1.79750–1.79999 V, inside the 1.764–1.836 V window.
Live and sticky each peaked at 1.69708 V
against the 0.36 V false-flag limit. A repeat with 100 fF to ground on
each of the eight outputs gave the same rail range and level-0 peaks.
The complete stock driver exited 4. Issue #83 tracks the high-supply
design problem and #34 covers the remaining W1–W5 grid.
[December 10 stock record](../../sim/tb_false_flag/records/2026-12-10-tb_false_flag-tt-3p63V.txt),
[December 13 loaded W1 record](../../sim/tb_false_flag/records/2026-12-13-tb_false_flag-w1-tt-3p63V-100ff.txt)
and [high-supply design issue](https://github.com/2AMLogic/sky130-droop-detector/issues/83)

**Row 10 output ceiling.** In the December 10 unloaded envelope run at
`tt`, 27 °C and 3.63 V, the 1 ns-edge and 1 ps-edge W5 up-steps drove
live to 2.067 and 2.090 V, respectively, above the 1.95 V ceiling. The
December 12 repeat applied 100 fF to ground on every live and sticky
output. Both loaded up-steps stayed within the ceiling across the four
select codes during the W5 measurement windows.

| W5 up-step | Loaded peak live (V) | Loaded peak sticky (V) |
|---|---:|---:|
| 1 ns edges | 1.80635 | 1.80088 |
| 1 ps edges | 1.80161 | 1.80039 |

The rail stayed between 1.800 and 1.836 V in both windows. Level 0 still
exceeded the 0.36 V false-flag limit. Full PVT qualification for the
loaded interface remains open under #34.
[December 12 W5 ceiling record](../../sim/tb_false_flag/records/2026-12-12-tb_false_flag-w5-tt-3p63V.txt)

At `tt`, 27 °C and 3.3 V, the committed W1 run on the resized detector
recorded a settled netlist-derived rail of 1.8004–1.8006 V.
Level-0 live and sticky each peaked at 9.332 × 10⁻¹⁰ V. The row 8 process
grid uses `tt`, `ff`, `ss`, `fs` and `sf`. The spec adds the mismatch sections
for row 5.
[November 14 W1 record](../../sim/tb_false_flag/records/2026-11-14-tb_false_flag-tt.txt),
[corner definitions](../target-spec.md#pvt-corner-box) and
[W1–W5 qualification](https://github.com/2AMLogic/sky130-droop-detector/issues/34)

The December 4 record captures a separate run of the resized detector at the
additional `fs_mm` corner, 27 °C and 3.3 V, with ngspice 47 and the pinned models.
All twelve graded envelope cases flagged against the 0.36 V limit. Nine had a
maximum live output of 1.796 V across the four levels. W3 reached 2.101 V,
the ideal W5 up-step reached 2.118 V and the envelope W5 up-step reached
2.175 V, the overall maximum. These are simulated output excursions at the
additional `fs_mm` corner, and they exceed the 1.95 V output ceiling in
[the interface spec](../target-spec.md#output-rows-10-and-the-consumer-interface)
by 151, 168 and 225 mV respectively. The generated envelope deck has four
detector instances with unloaded outputs. Over the envelope run, sticky
levels 0 and 1 reached 1.796 V and 1.889 V respectively. Levels 2 and 3
stayed below the 0.36 V false-flag limit.

A separate December 12 simulation at `fs_mm`, 27 °C and 3.3 V applied
100 fF per output and set the ngspice random seed to 42 before loading the
deck. Across all select codes, both W5 up-step windows reached a maximum
of 1.77392 V on live and 1.78640 V on sticky. Both values are below the
1.95 V ceiling. This one mismatch realization provides two loaded
diagnostic cases. It cannot recover the December 4 draw.
[December 12 loaded mismatch record](../../sim/tb_false_flag/records/2026-12-12-tb_false_flag-w5-fs_mm-3p3V.txt)

Reproduce the W1 and W5 output measurements from the repository root with
ngspice 47 on `PATH` and the pinned sky130A models installed.

```sh
VSUP=3.63 sim/tb_false_flag/run_output_diagnostics.sh w1
VSUP=3.63 sim/tb_false_flag/run_output_diagnostics.sh w5
VSUP=3.63 LOAD_FF=0 sim/tb_false_flag/run_output_diagnostics.sh w5
PROC=fs_mm SEED=42 sim/tb_false_flag/run_output_diagnostics.sh w5
```

The driver defaults to 27 °C, `tt`, 3.3 V and 100 fF to ground on each
of the eight outputs. W1 reports the 10–95 µs interval of the netlist-derived
testbench. W5 runs the full behavioural envelope and reports live and sticky
maxima for each code in both up-step windows. Sticky can retain an assertion
from an earlier stimulus. The driver sets the optional seed before sourcing
the deck and prints the simulator banner and model hashes with each result.

On December 4, the driver launched the netlist-derived stimulus in a
separate ngspice process. During the graded W1 interval the rail stayed
at 1.8101–1.8215 V, inside the 1.764–1.836 V window. Level-0 live and sticky each reached
1.770 V. Levels 1–3 stayed below the limit. The later out-of-window load
step is ungraded. The driver exited 4 for flags in graded cases. Neither
process recorded a seed. Each result describes only its observed realization,
and the two draws cannot be replayed or assumed to match.
[Archived December 4 bench record](../../sim/tb_false_flag/records/2026-12-04-tb_false_flag-fs_mm.txt),
[bench driver](../../sim/tb_false_flag/run.sh) and
[original simulation report](https://github.com/2AMLogic/sky130-droop-detector/pull/98#issuecomment-7408232479)

A seeded netlist-derived W1 run at `fs_mm` remains outstanding. The
major-version decision rests on the twelve local bench stamps and the
three same-circuit comparisons in decision 3. Row 8 retains its failing
grade. The pin decision is independent of mismatch frequency at `fs_mm`.

The pre-resize ngspice-46 Monte Carlo record independently shows a level-0
`fs_mm` mean comparator trip of 1.8329 V, 104.9 mV above the 1.728 V setting
and outside the ±54 mV fallback. The 1.800 V nominal rail lies below that
mean. The interval from the window floor to the mean spans 68.9 mV of the
72 mV regulation window. That interval comes from the internal comparator's
DC trip distribution. The transient run above directly observes the external
flags. [November 6 Monte Carlo record](../../sim/tb_threshold_mc/records/2026-11-06/record.txt)

The earlier #83 probe held the rail at 1.800 V and reported a level-0 live
output of 1.69708 V before and after the resize. The December 10 W1 run
above independently reproduces the assertion on the resized detector.
The November 14 high-supply headroom probe exercised level 3 with a behavioural rail.
[Issue #83 probe](https://github.com/2AMLogic/sky130-droop-detector/issues/83)
and [level-3 record](../../sim/tb_supply_headroom/records/2026-11-14-tb_supply_headroom-tt-3p63V-probe.txt)

In the `tb_ref_droop` simulation at tt / 27 °C, a detector supply step
from 3.30 to 2.97 V lowered the level-0 threshold tap (`vth`) from 1.72852
to 1.65536 V, a drop of 73.16 mV over the 330 mV step (0.222 V/V).
The reference node (`vref`) fell 101.115 mV on that step (0.306 V/V).
The row 5 error budget uses each tap's voltage
shift (−73.16 mV at level 0) as its supply term.
[Reference-droop record](../../sim/tb_ref_droop/records/2026-12-07-tb_ref_droop-tt.txt)

The [error budget](../../design/row5-error-budget.md#5-combined-budget-and-the-binding-case)
combines the process/mismatch box with those tap shifts. Its §5 table
puts the lower edge at −180.59, −177.53, −173.08 and −168.27 mV for levels
0–3 at `sf_mm`, 2.97 V. At the opposite supply limit, extending the measured
tap slope linearly to 3.63 V projects the level-0 `fs_mm` upper 3σ edge at
1.94339 V. That figure is an extrapolation, not a measurement; #83's direct
probe reads +65.57 mV against the extrapolated +73.16 mV. Both supply-edge estimates combine separate simulations. A
qualifying statistical result requires a full-detector run at that supply.

Both December ngspice-47 runs use an ideal comparator. At tt / 27 °C with
the detector supply at 2.97 V, the reference-droop bench gives tap errors of
−72.64 to −67.16 mV relative to nominal across the four settings. All four
fall outside both the ±27 mV target and the ±54 mV fallback band. The
reference bench holds asserted select bits at 3.30 V for codes 01–11. The
detector Monte Carlo deck would drive those bits at the applied 2.97 V.
Code 00 holds both bits at ground in either fixture. Both reference records
explicitly withhold a statistical row 5 verdict.
[Reference-droop record](../../sim/tb_ref_droop/records/2026-12-07-tb_ref_droop-tt.txt)

For scale, TI specifies ±2% falling-threshold accuracy for the 1.8 V
TLV840 (±36 mV). The simulated threshold-tap errors at this corner are
1.87–2.02 times that limit in magnitude.
[TLV840 electrical characteristics](https://www.ti.com/lit/ds/symlink/tlv840.pdf)

## Rejected alternatives

- **Pin `47p1`.** The banner and the local record headers identify version 47.
- **Use the banner to infer a patch suffix.** Even the full banner of the
  47p1 build reports `ngspice-47`.
- **Keep the pin at 46 and have `run.sh` select the installed ngspice 46 binary.** At the time of #87 the worker selected 47p1 on `PATH`, and nine local benches already had records at 47.
- **Re-run all twelve local benches.** Nine already have records at 47 and
  the other three now have dated records at that version.
- **Accept any major ≥ 47 as evidence for a pass.** The October 29, 2026
  operator ruling sets a major-version floor for the fleet. The `gf180-ldo`
  runner admits known majors ≥ 46 after its model-bin checks reproduced on
  42 and 47. For this detector the three archived same-circuit comparisons
  agree at tt. They cover smoke and the reference taps only. Cross-major
  agreement on full-detector timing, immunity and statistical accuracy
  remains unverified. Using 47 for every qualifying pass holds the simulator
  major constant when comparing design revisions across those benches.
  Local drivers can still run diagnostics on a later major and record its banner.
  [Fleet ruling recorded in `gf180-ldo` DR-0043](https://github.com/2AMLogic/gf180-ldo/blob/dd46a607efb88d9f268833da4de2e9d2b78cc0f8/spec/decision-records/DR-0043-ngspice-pin-is-a-major-version-floor-not-an-exact-version.md)

# Work Log

Chronological record of merged PRs and closed issues, maintained by the Guide
triage role. Newest first.

## Archives

- [2026-10](work_log/WORK_LOG_2026-10.md)

## Entries

### 2026-12-18

- **PR #327**: Bump Repo Skills 0.26.1 -> 0.29.20

### 2026-12-16

- **PR #326**: chore(loom): resync installed Loom to v0.20.144
- **PR #325**: chore(loom): resync installed Loom to v0.20.136
- **Issue #100** (closed): sim/toolchain.json's klayout_tools_note describes a host klt (0.7.1.dev1765) that is three dev-series behind the one records now stamp
- **Issue #295** (closed): DR-004's row 8 W1 counterexample cites a PR comment, not a committed sim/ record

### 2026-12-15

- **PR #98**: spec: re-anchor the local ngspice pin to 47 and document its simulation evidence
- **Issue #274** (closed): Point the README bench table to the ngspice 47 reference records after #98
- **Issue #87** (closed): sim/toolchain.json pins ngspice 46 but the host runs 47p1, and four benches' numbers move

### 2026-12-13

- **PR #323**: chore(loom): resync installed Loom to v0.20.125

### 2026-12-09

- **PR #311**: refactor: route signoff CI and check:ci through one guard runner
- **Issue #309** (closed): Share one PDK-free guard runner between signoff and npm

### 2026-12-08

- **PR #321**: chore(loom): resync installed Loom to v0.20.112

### 2026-12-07

- **PR #320**: chore(loom): resync installed Loom to v0.20.108
- **PR #316**: refactor: discover item-10 script syntax checks from the git index
- **Issue #307** (closed): Drop the 25 per-file syntax entries in attest/item10.json: let tests/test_item10_coverage.py discover and run them from the git index
- **PR #319**: refactor: share the klt-interpreter lookup in layout/klt-python.sh
- **Issue #304** (closed): Dedupe the klt-interpreter lookup copied into four layout scripts and six doc recipes: three spellings, and the documented one has no fallback
- **PR #318**: refactor: share the detector case-deck runner across three benches
- **Issue #313** (closed): Share the detector case-deck runner across the three dynamic benches
- **PR #315**: refactor(smoke): validate smoke results with the shared require_results
- **Issue #306** (closed): Replace smoke_results in sim/smoke/run.sh with the shared require_results: the last hand-rolled result validator, a verbatim copy of the number grammar
- **PR #317**: refactor: generate W2 and W3 from one rail-envelope schedule
- **Issue #312** (closed): Share the W2 ripple and W3 noise schedule between the rail-model and false-flag benches
- **PR #314**: chore(loom): resync installed Loom to v0.20.103
- **Issue #303** (closed): Remove the dangling worktree:return script from package.json: Loom retired its target on 2026-11-01 and nothing calls it
- **Issue #163** (closed): Remove ROADMAP.md status sections: a stale hand-kept copy of the signoff manifest and work plan
- **PR #305**: chore: drop the dangling worktree:return script from package.json

### 2026-12-06

- **PR #302**: docs: trim ROADMAP.md to direction plus status pointers

### 2026-12-05

- **PR #298**: chore(loom): resync installed Loom to v0.20.92
- **Issue #280** (closed): glitch_filter layout: clear the native-deck capm.2b_a (met3 bottom plate to met3 spacing) marker
- **PR #292**: fix(layout): lift the glitch_filter via ladder clear of capm.2b_a
- **Issue #256** (closed): DR-003 cites #210 for threshold_ref, and spec/README.md's record index still omits DR-002
- **PR #278**: docs: cite #212 for threshold_ref in the DR-003 footprint table
- **PR #289**: chore(loom): resync installed Loom to v0.20.87

### 2026-12-04

- **Issue #31** (closed): T1 item 3 (DRC clean): klt drc on the detector GDS with coverage disclosed
- **PR #291**: feat(signoff): cite the top-level curated DRC clean for T1 item 3
- **Issue #293** (closed): README T1 evidence table omits item 11 and says 5 of 11 met; the signoff record grades 6 of 11
- **PR #294**: docs: align the T1 evidence table and layout caveats with signoff
- **Issue #285** (closed): Share the GDS port-label rewrite between the two layout refiners
- **PR #290**: refactor(layout): share the port-label rewrite between refiners
- **Issue #33** (closed): T1 item 11 (power delivery): klt erc supply spec for the 3.3 V detector supply
- **PR #286**: feat(signoff): verify detector supply islands and bulk ties
- **Issue #281** (closed): Complete the README status paragraph with curated DRC and pending verification
- **PR #287**: docs: add the DRC deck result and pending verification to the README
- **Issue #257** (closed): Guard detector_top curated DRC and LVS reports against the committed GDS
- **PR #284**: test: verify detector_top DRC and LVS evidence against the GDS
- **Issue #32** (closed): T1 item 4 (LVS clean): klt lvs of the detector GDS vs the top netlist
- **PR #283**: feat(signoff): cite the top-level LVS match for T1 item 4
- **Issue #30** (closed): T1 item 2 (layout): generated detector layout with area recorded
- **Issue #214** (closed): Layout 5/5 (detector_top): top assembly, DRC/LVS check, row 12 area DR and T1 item 2 signoff
- **PR #255**: feat: assemble detector_top from the four verified blocks

### 2026-12-03

- **Issue #265** (closed): Consolidate duplicate runner harnesses and boilerplate in tests/test_native_drc_inputs.py
- **PR #266**: refactor: share native DRC runner fixtures and rejection checks

### 2026-12-02

- **Issue #258** (closed): Share the native DRC report path check between the two runners
- **PR #259**: refactor(layout): share native DRC report path check between runners
- **Issue #252** (closed): Validate threshold voltages in jq and remove the shell character check
- **PR #254**: fix: refuse a non-numeric or unparseable threshold table in levels_load
- **Issue #244** (closed): Reject malformed ngspice measurements before writing the smoke record
- **PR #248**: fix: reject malformed smoke measurements before they reach the record
- **Issue #245** (closed): Simplify layout/comparator/generate.py: remove unused via1_pad flags and deduplicate repeated generation/routing blocks
- **PR #250**: refactor: dedupe comparator generator, drop dead via1_pad flags
- **Issue #247** (closed): Simplify layout/flag_logic/generate.py: remove dead code and deduplicate PMOS well-group placement
- **PR #249**: refactor(flag_logic): drop dead code and share PMOS well-group placement
- **Issue #230** (closed): Commit native-PDK DRC evidence for every block layout, not just glitch_filter
- **PR #232**: Add native-deck DRC reports and freshness guard for block layouts
- **Issue #237** (closed): Validate the entire numeric RESULT value in sim/lib/ngspice_run.sh
- **PR #241**: fix: validate the first complete ngspice result before recording
- **Issue #238** (closed): Document the shared port check in layout/glitch_filter/README.md
- **PR #240**: docs: add port-check command to glitch-filter README
- **Issue #212** (closed): Layout 3/5 (threshold_ref): commit DRC/LVS-clean reference, matched tap ladder and mux GDS
- **PR #239**: feat: add verified threshold reference layout and matched tap ladder
- **PR #236**: refactor: consolidate GDS port checks into layout/check_ports.py
- **Issue #234** (closed): Dedupe standalone GDS port-extraction checks into one layout/check_ports.py
- **PR #235**: fix: validate tb_flag_logic results with shared require_results
- **Issue #221** (closed): Remove hand-rolled result check in tb_flag_logic: use require_results from ngspice_run.sh
- **PR #216**: feat(layout): DRC/LVS-clean flag_logic block layout
- **Issue #211** (closed): Layout 2/5 (flag_logic): commit DRC/LVS-clean flag_logic GDS
- **PR #226**: docs: index the comparator layout and its signoff results
- **PR #220**: feat: add klt-generated glitch_filter layout with DRC/LVS evidence
- **Issue #224** (closed): layout/README.md per-block index omits the already-landed comparator block
- **Issue #210** (closed): Layout 1/5 (glitch_filter): re-probe layout-plan execute and commit DRC/LVS-clean GDS
- **PR #218**: feat(layout): add DRC/LVS-clean sky130A comparator block layout
- **Issue #213** (closed): Layout 4/5 (comparator): commit DRC/LVS-clean comparator GDS

### 2026-12-01

- **PR #205**: refactor(sim): share one detector_top case deck across three benches
- **Issue #204** (closed): Remove the per-bench copies of the detector_top case deck: the tb_latency, tb_min_width and tb_supply_headroom decks are byte-identical

### 2026-11-30

- **PR #202**: perf: compute fixture populations once per group, not per draw
- **Issue #187** (closed): Generate each Monte Carlo fixture population once per group
- **Issue #190** (closed): Resync strands .loom/pricing.json: the landing allowlist omits it
- **Issue #188** (closed): create-pr.sh exits 126 on the workers: installed Loom 0.19.1306 passes a 138 KB config tier as one jq argument
- **PR #198**: chore(loom): resync installed Loom to v0.20.59

### 2026-11-29

- **PR #196**: test: consolidate Part B runner harnesses in threshold MC guard
- **Issue #195** (closed): Consolidate duplicate Part B runner harnesses in tests/test_threshold_mc_collect.py
- **PR #194**: chore: resync installed Loom surfaces

### 2026-11-26

- **Issue #169** (closed): Grade threshold Monte Carlo separately at each detector supply and temperature
- **PR #179**: feat: grade tb_threshold_mc across supply and temperature corners
- **PR #182**: fix: resolve tb_threshold_mc's KEEP directory before its batch submit
- **Issue #180** (closed): Resolve a relative KEEP directory before starting the threshold Monte Carlo batch
- **Issue #175** (closed): WORK_PLAN.md no longer shows that a held issue is held, now that the region is a verbatim renderer capture
- **Issue #173** (closed): Regenerate the WORK_PLAN.md marker region from the Guide renderer
- **PR #174**: docs: replace WORK_PLAN marker region with verbatim Guide render
- **PR #171**: refactor: derive sim/run_all.sh bench list from sim/inventory.json
- **Issue #170** (closed): Dedupe sim/run_all.sh bench list: read sim/inventory.json instead of hardcoding all 14 benches

### 2026-11-24

- **PR #161**: fix: NUL-split sim/ enumeration and fail loudly on unreadable paths in thread-policy guard
- **Issue #160** (closed): Thread-policy guard silently skips sim/ files with spaces or non-ASCII names (same ls-files defect as #158)
- **PR #159**: fix: read item-10 tracked-file list NUL-delimited from git ls-files -z
- **Issue #158** (closed): Item-10 inventory coverage misses an unlisted Unicode guard filename
- **PR #156**: chore: discover tests/ guards via git ls-files in CI and npm scripts
- **Issue #155** (closed): Dedupe hardcoded tests/*.py guard lists across signoff.yml, package.json and READMEs

### 2026-11-23

- **Issue #81** (closed): Wire up or drop tests/test_item10_coverage.py: an inventory-completeness guard no runner executes
- **Issue #29** (closed): T1 item 9 (testbenches shipped): the eight planned row benches, inventory and --attest 9
- **PR #153**: feat(sim): attest T1 item 9 - testbench inventory, cold-start envelope, CI gate
- **Issue #91** (closed): Remove the redundant 'Validate committed JSON parses' step from signoff.yml: the next step already fails on every case it guards
- **PR #152**: ci: fold committed-JSON parse check into the klt signoff step
- **PR #150**: ci: wire thread-policy and record-header guard tests into signoff workflow and npm scripts
- **Issue #149** (closed): Wire up tests/test_thread_policy.py and tests/test_record_header_threads.py: guards no runner executes

### 2026-11-18

- **PR #143**: ci: add merge_group trigger to the signoff workflow
- **Issue #142** (closed): Merge queue: add the merge_group trigger to the required-check workflow(s)

### 2026-11-17

- **PR #138**: chore(loom): resync installed Loom to v0.19.1306
- **PR #135**: ci: print the item-10 drift remedy in the signoff re-attest step
- **PR #132**: docs: name tests/ in the item-10 coverage-guard comment in signoff.yml
- **Issue #133** (closed): signoff.yml: the item-10 re-attest step reports drift without naming the regeneration command
- **Issue #127** (closed): signoff.yml step comment still says the item-10 coverage guard covers only sim/ and verification/

### 2026-11-16

- **PR #125**: chore(loom): resync installed Loom to v0.19.1302
- **PR #129**: fix: keep results: key in flag_logic wrapper record; narrow README sibling-key gloss
- **PR #126**: guard: sweep tests/ for unlisted scripts in the item-10 coverage check
- **PR #120**: tests: guard the record header's ngspice_threads coupling to ngspice_run
- **PR #111**: fix: state record supersession as one-way; emit hashes for smoke and flag_logic wrapper
- **Issue #123** (closed): Nothing keeps a tests/*.py file in attest/item10.json, so a tests/ guard can go dead in CI without turning red
- **Issue #116** (closed): Wrapper record: inherited provenance block runs into the [AB] sequence-check lines; narrow design/README's sibling-key gloss
- **Issue #114** (closed): No guard keeps pdk_record_header's ngspice_threads: field (or its cross-file coupling) from silently regressing
- **Issue #106** (closed): Narrow design/README.md's supersession rule: it is a one-way hash test, and two benches emit no hash at all
- **PR #118**: fix: enumerate depth-0 scripts in item-10 coverage guard
- **Issue #110** (closed): Item-10 coverage guard: `sim/**/*.sh` misses a script placed directly in sim/ or verification/

### 2026-11-15

- **PR #121**: test: fail closed on an added row, column or ragged row in the row-5 budget guard
- **Issue #119** (closed): check_row5_budget.py does not notice an ADDED level row or corner column in row5-error-budget.md
- **PR #115**: ci: re-derive the row-5 error-budget note from its committed records in CI
- **PR #113**: sim: record the ngspice thread policy in the record header
- **PR #108**: attest: cover sim/lib/*.sh helpers in item 10 and widen the inventory guard
- **PR #105**: docs: repoint Reproduce table to the 2026-11-14 resize records
- **PR #82**: docs: refresh README status prose to the five netlisted blocks and 11 row benches
- **Issue #112** (closed): README Reproduce table cites tb_rail_model_check's 2026-10-23 record, not the newer 2026-11-15 one
- **Issue #104** (closed): No CI guard re-derives design/row5-error-budget.md's tables from the committed records
- **Issue #107** (closed): sim records do not state the ngspice thread count they were produced with
- **Issue #99** (closed): README Reproduce table cites nine records superseded by the 2026-11-14 resizing
- **Issue #97** (closed): Attest item 10: sim/lib/*.sh escape both the inventory and the new coverage guard
- **Issue #78** (closed): README and design/README.md still describe the block as before the comparator, filter and flags landed
- **PR #103**: fix: swap tb_rail_model_check's hand-rolled record header for pdk_record_header
- **PR #102**: docs: quote row5 budget contributor (a) as the pure 3.3 to 2.97 V supply delta, not the record's vs-nominal field
- **PR #101**: refactor: one committed table for the ratified row 4 threshold levels
- **PR #96**: ci: run the item-10 inventory-coverage guard in the signoff workflow
- **PR #88**: sim: move the ngspice thread count into sim/lib/ngspice_run.sh and force it per run
- **Issue #94** (closed): row5-error-budget.md: contributor (a) is quoted against nominal, not against the 3.3 V trip point, double-counting the ladder's tt offset by up to 0.52 mV
- **Issue #86** (closed): Finish the record-header consolidation: tb_rail_model_check hand-rolls pdk_record_header and records one wrapper hash instead of 14 model-file hashes
- **Issue #85** (closed): Dedupe the ngspice thread-count knob: one host-concurrency policy in sim/lib, not 13 scattered settings
- **Issue #80** (closed): Wire tests/test_item10_coverage.py into CI: the attest-inventory completeness guard never runs
- **Issue #79** (closed): Dedupe the ratified four-level threshold table copied into 12 sites across the sim benches

### 2026-11-14

- **PR #92**: docs: apportion the row 5 trip-point error by contributor from committed records
- **Issue #76** (closed): Row 5 error budget: split the threshold trip-point error by contributor from the committed records
- **PR #84**: fix: resize comparator and flag_logic output path to meet row 6 at 2.97 V
- **Issue #77** (closed): Comparator path misses the row 6 latency target at a 2.97 V detector supply
- **PR #75**: docs: roadmap as of 2026-11-13

### 2026-11-13

- **PR #73**: Bump Repo Skills 0.25.10 -> 0.26.1

### 2026-11-07

- **PR #72**: feat: run threshold-MC negative control in every mismatch section
- **PR #71**: Bump Repo Skills 0.25.1 -> 0.25.10

### 2026-11-06

- **PR #70**: refactor: share ngspice run and result-check helpers across sim bench drivers
- **PR #69**: fix: fail closed on unreadable netlist/checker paths in pdk_record_header
- **PR #67**: refactor: share the record-provenance header across 12 sim drivers
- **PR #64**: refactor: use shared PDK-pin helper in rail-model and threshold-MC drivers
- **PR #62**: refactor: share PDK-pin gate across sim bench drivers
- **PR #60**: feat: check all bench runners and scripts in item-10 inventory and README table
- **PR #58**: feat: add threshold Monte Carlo bench with first batch record (row 5 not met)
- **Issue #68** (closed): pdk_record_header comment claims unreadable netlist paths exit 2, but they do not
- **Issue #66** (closed): Share the ngspice run / result-key check / get() helpers across 11 sim run.sh drivers
- **Issue #65** (closed): Share the record-provenance header block across 12 sim run.sh drivers
- **Issue #63** (closed): Dedupe PDK pin-check preamble copied into 14 sim run.sh scripts
- **Issue #61** (closed): Move tb_rail_model_check and tb_threshold_mc onto sim/lib/pdk_pin.sh
- **Issue #59** (closed): Extend the item-10 hygiene inventory and README reproduce table to all 14 benches
- **Issue #21** (closed): Consolidate duplicated PDK-pin/ngspice boilerplate across sim bench run.sh drivers

### 2026-11-05

- **PR #57**: refactor: share rail-envelope waveform code between the envelope generators
- **PR #56**: chore: untrack stray ngspice bsim4v5.out and ignore it
- **PR #53**: feat: add latency, min-width and supply-headroom benches for detector top
- **PR #52**: feat: add threshold-accuracy, false-flag and Iq benches for detector_top
- **PR #51**: feat: add glitch-filter and flag-logic benches with sequence checker
- **PR #50**: feat: add glitch filter, flag logic and detector top design sources
- **PR #42**: feat: add continuous-time comparator schematic, netlist and nominal-corner bench
- **Issue #55** (closed): Dedupe rail-envelope waveform code shared by gen_envelope.py and gen_envelope_ff.py
- **Issue #54** (closed): Remove stray ngspice output sim/tb_false_flag/bsim4v5.out
- **Issue #40** (closed): T1 item 9 (testbenches c): tb_filter and tb_flag_logic (rows 9, 10)
- **Issue #39** (closed): T1 item 9 (testbenches b): tb_threshold_accuracy, tb_false_flag, tb_iq (rows 5, 8, 11)
- **Issue #38** (closed): T1 item 9 (testbenches a): tb_supply_headroom, tb_latency, tb_min_width (rows 2, 6, 7)
- **Issue #27** (closed): T1 item 1 (design sources): glitch filter, sticky/live flags and detector top netlist + attest 1
- **Issue #26** (closed): T1 item 1 (design sources): comparator schematic and netlist on the 3.3 V detector supply

### 2026-11-04

- **PR #46**: docs: mark target spec and DR-001 ratified by PR #8
- **Issue #45** (closed): T1 status: correct spec/target-spec.md and DR-001 headers — ratified 2026-10-20 by the merge of PR #8, still read "proposed"

### 2026-11-01

- **PR #49**: Bump Repo Skills 0.24.7 -> 0.25.1

### 2026-10-27

- **PR #41**: feat: attest T1 item 10 (repo hygiene) and document bench reproduction
- **Issue #28** (closed): T1 item 10 (repo hygiene): README reproduction for every bench, PDK-free checks in CI, --attest 10

### 2026-10-24

- **PR #24**: refactor(sim): generate rail-model point inputs from one template
- **Issue #23** (closed): Simplify: generate the four netlist-form request/wrapper files in run.sh instead of committing copies

### 2026-10-23

- **PR #20**: feat(sim): add rail-model check bench (envelope bounds + LDO netlist form)
- **PR #19**: feat: add threshold reference schematic with select and ref-droop benches
- **Issue #17** (closed): Rail model bench: netlist-derived LDO rail and behavioural envelope, checked against the interface rows (sim/tb_rail_model_check)
- **Issue #18** (closed): Threshold reference and 4-level tap network: first schematic with tb_ref_droop and tb_threshold_select at tt

### 2026-10-21

- **PR #15**: Bump Repo Skills 0.24.3 -> 0.24.7

### 2026-10-20

- **PR #8**: docs: propose droop-detector target spec, DR-001 and reuse ledger
- **PR #11**: feat(ci): run ngspice smoke from check:ci, check:all and test
- **PR #6**: ci: grade T1 tier state with klt signoff against a committed verdict of record
- **PR #13**: fix(sim): check each smoke result key separately
- **Issue #2** (closed): Draft and ratify the target spec
- **Issue #9** (closed): Demonstrate signoff CI gate going red on a stale verdict record
- **Issue #10** (closed): Wire check:ci to sim/smoke/run.sh instead of placeholder exit 0
- **Issue #5** (closed): T1 item 10: add CI and a klt signoff block manifest as the verdict of record
- **Issue #12** (closed): Fix vacuous tphl/tplh check in sim/smoke/run.sh (fail-open despite fail-closed claim)

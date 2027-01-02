# sim

Testbenches and PVT corner results (ngspice). Results here are append-only
evidence.

- `pdk.json` — pinned PDK revision (open_pdks commit).
- `toolchain.json` — ngspice / xschem / klayout-tools versions.
- `lib/pdk_pin.sh` — shared PDK-pin gate (`pdk_pin_resolve`, `pdk_model_files`)
  sourced by the bench drivers; exits 2 on any pin or PDK failure.
- `lib/ngspice_run.sh` — shared ngspice run / result-check helpers (`sim_workdir`,
  `ngspice_run`, `sim_thread_cap`, `require_results`, `result_of`, `get`; and
  `detector_cases_run`, which renders, runs and validates the shared
  `lib/detector_top_cases.spice` for the three dynamic benches). It is also
  the single source of the local-ngspice thread policy: `SIM_NGSPICE_THREADS` (one
  thread), which `ngspice_run` forces into every deck it runs. No bench sets a thread
  count of its own — `tests/test_thread_policy.py` fails if one does, and that check
  runs as part of the T1 item 10 attestation. The header of the file records which
  ngspice knob is actually honoured (the in-deck one; `OMP_NUM_THREADS` has no effect).
  The `klt sim` benches are not covered: the batch fleet owns their concurrency.
- `lib/reference.py` instruments the rendered, pre-biased detector and reference
  fixtures through `reference_run` in `lib/ngspice_run.sh`. It adds `.nodeset`
  guesses of 1.2 V at `vd` and 0.6 V at `vm` for each npn stack, plus 0 V
  at each detector's `live` and `sticky` pins. Each `op`, `dc` and `tran`
  reports the first sample of each copy's `vref`, supply and both flags
  where present, including after `alter`. A missing, duplicate, non-finite
  or out-of-range result exits 3 before replacing the record. A flag must
  lie between −1 µV (solver tolerance at ground) and 1.95 V (row 10).
  A high latch can be valid at start. Each bench still grades its own
  measurement window. The reference range is 1.674 V to that supply. Every
  tap is below `vref`, so under 1.674 V (the code-00 trip less row 5's 54 mV fallback band, from
  `levels.json`) no threshold can be right and a quiet flag or low current means nothing.
  `NEGCTL_DROP=vref_x0_1 sim/tb_iq/run.sh` exercises the missing-result path.
  The cold power-up in `tb_startup.spice` begins at 0 V without a nodeset.
  The #35 batch requests seed the same nodes and measure the reference
  and both flag extrema through the DC sweep for every draw and control.
  The collector applies the same bounds before grading yield.
- `lib/levels.json` + `lib/levels.sh` — the ratified four-level threshold table
  (spec/target-spec.md row 4: 4/6/9/12 % below nominal) as the single committed
  source of truth; `levels.sh` (`levels_load`) hands the bench drivers the
  `LEVELS` / trip-point shapes they use, Python helpers `json.load` the table
  by path. The trip points change only through a decision record.
- `lib/detector_top_cases.spice` — the shared case deck (DUT fixture) of
  `design/detector_top.spice` for the three dynamic benches `tb_latency`,
  `tb_min_width` and `tb_supply_headroom` (spec rows 6, 7, 2). It is a
  template: each driver hands `detector_cases_run` (`lib/ngspice_run.sh`) its own
  cases, measurement names and result keys, and that one helper fills in the pinned
  model lib and the netlist, inserts the cases into the `.control` block at
  `__CASES__`, runs the deck and validates the log. No bench keeps a copy of the
  fixture or of that block, so a change to either is one edit, not three.
- `run_points.sh` — benches at chosen corners for a batch-fleet shard:
  `sim/run_points.sh [-j <N>] <outdir> <runner> <point>...`, where a point is
  `<VSUP>[@<TEMP_C>[@<PROC>]]` or `default`. It runs each bench listed in
  `inventory.json`, up to `N` at once (default 1; more only on a shard instance),
  and returns every point's record, stderr and exit status under `<outdir>/NN/`.
  It refuses a supply, temperature or process corner the bench does not read, so a
  fixed bench such as `tb_threshold_select` accepts only `default`. The supply must be a
  positive decimal and the temperature a signed one: ngspice only warns about `m40` and
  simulates 27 °C, so `lib/ngspice_run.sh` also fails any bench whose log shows that
  warning. A failing point
  does not stop the rest; the script exits 1 if any bench failed. The benches are
  single-threaded, so a grid packs into one shard per netlist; the header gives the
  submit command. PDK-free guard: `tests/test_run_points.py`.
- [`run_campaign.py`](run_campaign.py) — DR-008 regression groups for the batch fleet.
  The `recovery` group includes 0.33 V sags from 3.63 V at ff and fs, 125 °C,
  with 100 ns, 1 µs and 5 µs holds, plus the deeper sags and flag-logic checks.
  The `timing` group includes the loaded cold start at ss, −40 °C, 2.97 V.
  The `static` group covers trips, current and latency. Each shard writes
  `campout/NN/{point,record.txt,stderr.txt,exit}` in the source tree and fails
  if any bench exits nonzero or leaves no record. Submit from a clean commit with
  the same `repo-script-submit.py` as for `run_points.sh`.

  ```sh
  repo-script-submit.py --source-dir . --script sim/run_campaign.py --output campout \
    --image-profile sim --needs pdk:sky130A --needs tool:ngspice --needs tool:klt \
    --wait-for-capacity 600 --shard "recovery -j 12" --shard "static -j 12" --shard "timing -j 12"
  ```
- `fleet-receipts/` — one dated note per batch-fleet run that produced committed
  records: job ids, the trees and netlist hashes simulated, each point's exit
  status and the record it became.
- `smoke/` — one-command check that the pinned PDK and toolchain run:
  `sim/smoke/run.sh`. It fails closed on a missing or mismatched PDK
  revision. Smoke is tt / 27 C / 1.8 V by design; PVT corners belong to the
  spec benches, not here. Records and negative-control output are in
  `smoke/records/`. `package.json`'s `check:all` and `test` run the tracked
  PDK-free guards under `tests/`, then `sim/smoke/run.sh` with
  `RECORD=/dev/null`, so routine checks never touch `smoke/records/`;
  `check:ci` runs only those guards.
- `tb_rail_model_check/` — the rail model checked before any detector row
  relies on it (target-spec row 1): `sim/tb_rail_model_check/run.sh`. It
  asserts the behavioural envelope (W1–W5, the LDO-compliant transient, the
  row 6/7 fast-edge droops) and reports, without grading, the `sky130-ldo`
  netlist at its pinned commit under the four C_out/ESR corner points. The
  four points are `klt sim --batch-set` requests and run on the batch fleet.
  tt / 27 C / 3.3 V only; not part of `npm test`. Records and negative
  controls are in `tb_rail_model_check/records/`.
- `tb_threshold_select/` — static trip level per 2-bit select code of
  `design/threshold_ref.spice` against an ideal comparator and an ideal
  monitored-rail source: `sim/tb_threshold_select/run.sh`.
- `tb_ref_droop/` — isolated reference and tap shift as the detector supply
  moves from 3.3 V to `VSUP` (positive decimal volts, default 2.97, upper corner
  3.63). The 1.8 → 0.9 V rail collapse drives only the ideal comparator in
  this fixture. For row 3, `sim/tb_ref_droop/run_loaded.sh` applies the same collapse
  to code 00 of the full detector at `VSUP` (default 3.3 V), `TEMP_C` (default 27)
  and `PROC` (default tt). At the same corner a separate run starts the
  supply from zero, ramps the monitored rail and clears the sticky flag.
  Use `NEGCTL_DROP=vref_min_mv` or `NEGCTL_DROP=ramp_live_min` to exercise
  missing measurements in either transient. The start-up leg also holds both pins under the 1.95 V
  ceiling for the whole run; `NEGCTL_PIN_GAIN=1.5` overdrives them and must fail it (exit 4). Select highs follow the detector supply, and the record names the
  perturbed corner. `NEGCTL_DROP=vtrip_l1_supply` checks rejection of a missing
  result. Run `sim/tb_ref_droop/run.sh`. Both benches are tt / 27 C by default, fail closed on the PDK
  pin (`PDK_PIN` points a negative control at a different pin file), write the
  record to `$RECORD` (stdout by default) and are not wired into
  `package.json` checks because they write records. Records, including the
  wrong-`sources_line` negative controls, are in each bench's `records/`.
- `tb_threshold_accuracy/run_npn.sh` — code-00 trip and idle current at one corner with the npn
  process factors at nominal, low and high, which the FET corner sections leave at nominal (DR-008).
  `run_npn.sh grid <record> [<N>]` covers tt / ss / ff / sf / fs at three temperatures and three
  supplies in one record (135 runs, a fleet shard). `NEGCTL_DROP=idle` must exit 3. `PROC`, `TEMP_C`
  and `VSUP` must each be one valid value, or it exits 2 and leaves the record alone.
  `run_sizing.sh` (deck from `gen_sizing.py`) screens comparator `XM8` against `XR2` at one corner
  and fails unless all 16 pairs return a current and a trip. `run_resistor_split.sh` takes one
  operating point per case to split the `vref` shift of a resistor corner into its sheet and npn
  parts (DR-008). The bench itself accepts the PDK's correlated sections, such as `PROC=ss_ll`. PDK-free guard:
  `tests/test_reference_bench_runners.py`.
- `tb_comparator/` — nominal-corner (tt / 27 C / 3.3 V) latency at 100 mV
  overdrive, input-referred offset and idle supply current of
  `design/comparator.spice` at the 1.728 V and 1.584 V taps, ideal rail source,
  comparator only: `sim/tb_comparator/run.sh`. Same PDK-pin fail-closed
  behaviour and `PDK_PIN` negative control as the benches above; records in
  `tb_comparator/records/`. Not wired into `package.json` checks.
- [Cell PEX comparisons](cell_pex/README.md) cover the isolated comparator
  and glitch filter. The local runner compares schematic, device-only and
  routed RC netlists. A separate fleet run screens the comparator taps.
- `tb_threshold_mc/` — spec row 5 statistical bench: static trip point of
  `design/detector_top.spice` at all four select codes, mismatch Monte Carlo
  (N = 300 per group, fixed recorded seed) over `tt/ss/ff/sf/fs_mm` plus the
  `mc` process section, graded per (select code, section, temperature, detector
  supply) across the ratified PVT box (-40 / 27 / 125 C, 2.97 / 3.3 / 3.63 V):
  216 groups, ideal slowly-swept rail. The trip is the first rising crossing of
  the internal comparator output `xdut.flag` at half the applied supply.
  Thirty-six `klt sim` requests (one per code, kind and supply) run on the batch
  fleet via `--batch-set` (never a local grid; a failed submit exits 4), graded
  by `klt yield` (3-sigma lower bound, each group at its level nominal
  +/-27 mV, every group with the ladder-offset negative control of its own
  section at the same code, temperature and supply). `sim/tb_threshold_mc/run.sh`
  reuses a passing report from a `KEEP` directory when both the report and its
  inputs (request, generated deck, included netlist) match their recorded hashes. It uses the
  pinned `klayout-tools[yield]==0.8.0` through `uvx`. Records in
  `tb_threshold_mc/records/`; the committed one (2026-11-06) predates this
  matrix and covers 27 C / 3.3 V only. Not wired into `package.json` checks;
  its PDK-free guards are `tests/test_threshold_mc_requests.py` and
  `tests/test_threshold_mc_collect.py`.
- `tb_latency/`, `tb_min_width/`, `tb_supply_headroom/` — the dynamic benches of
  `design/detector_top.spice` (spec rows 6, 7, 2) against the behavioural-envelope
  rail (1 ns edges, 1 kohm load; an assumption, not a measurement), tt / 27 C /
  3.3 V by default, one local ngspice process per invocation.
  `sim/tb_latency/run.sh` (100 mV overdrive, 4 levels x 3 start points plus the
  ideal step alongside, t = 0 at full overdrive, `live` at 50% of swing).
  `VSUP` selects both the detector supply and select-high voltage. The
  latency and loaded collapse runners accept `PROC` (tt, ss, ff, sf, fs)
  and `TEMP_C` (signed decimal °C). A missing low-to-high swing leaves
  that latency unavailable and the runner exits 4. A valid latency above
  the target is recorded as a miss with exit 0.

  To reproduce the ss, 125 °C latency comparison, run
  `PROC=ss TEMP_C=125 VSUP=3.3 sim/tb_latency/run.sh`. Use `VSUP=2.97`
  or `VSUP=3.63` for the other supplies. For the baseline, write
  `git show 6988a26a:design/detector_top.spice` to a scratch file and pass
  its absolute path as `NETLIST`. For the 3.3 V sizing check use a scratch
  copy of r6 with only `L=1.0` changed to `L=0.5` on the `XM8 n2 o1` line
  (SHA-256 prefix `e6f30892`). The record hashes the selected netlist.

  `sim/tb_supply_headroom/run_recovery.sh` holds the monitored rail at 1.764 V (code 00) while the
  detector supply sags and recovers inside 2.97-3.63 V: neither flag may leave 0.36 V to the end of the run. It
  exits 4, after writing the record, when one does (PR #403 review, DR-008). `VSUP`, `SAG`, `HOLD_NS`, `RAIL_V`,
  `TEMP_C` and `PROC` move the point, and `NETLIST` selects a matched baseline netlist.
  Compare `HOLD_NS=100`, `1000` and `5000`. A short hold can mask a false flag
  because the falling edge cancels part of the recovery overshoot. For example,
  the following runs distinguish r7 from r9 at ff and fs, 125 °C, and check the
  slow-cold start that rejected the r8 candidate.

  ```sh
  PROC=ff TEMP_C=125 VSUP=3.63 SAG=0.33 HOLD_NS=5000 sim/tb_supply_headroom/run_recovery.sh
  PROC=fs TEMP_C=125 VSUP=3.63 SAG=0.33 HOLD_NS=5000 sim/tb_supply_headroom/run_recovery.sh
  PROC=ss TEMP_C=-40 VSUP=2.97 sim/tb_ref_droop/run_loaded.sh
  ```

  For a recovery comparison, write `git show 91962e9c:design/detector_top.spice`
  to a scratch file and pass its absolute path as `NETLIST` (r7, exit 4 in
  both examples). Use `6988a26a` for the pre-change baseline. It has no npn
  stack and gets only the flag nodesets. At tt, 27 °C, r7 also latches with
  `VSUP=3.60 SAG=0.60 RAIL_V=1.770 HOLD_NS=5000`. Recovery accepts the ss,
  ff, sf and fs sections with `_hh` or `_ll` suffixes. For instance, r7 latches
  with `PROC=fs_hh TEMP_C=125 VSUP=3.63 SAG=0.66 HOLD_NS=1000`.
  Set `NEGCTL_DROP=sticky_xdut_1`
  to check rejection of a missing initial pin sample (exit 3).
  The other two drivers are
  `sim/tb_min_width/run.sh` (2 / 10 / 50 ns droops, every level, `live` must
  reach VOH), `sim/tb_supply_headroom/run.sh` (detector supply 3.3 / 2.97 V and
  2.97 V sagging by an assumed 0.1 / 0.3 V, droop must flag, sag alone must not).
  Same PDK-pin fail-closed behaviour and `PDK_PIN` negative control as the
  benches above, plus `NEGCTL_DROP_KEY=<result key>` for the missing-result
  control. `tb_supply_headroom` also takes `SUPPLIES_OVERRIDE` and
  `LEVELS_OVERRIDE` (one `"name ..."` entry per line) to probe an operating
  point the default set does not cover -- the 3.63 V supply corner of row 2,
  say. Unset, the graded default is the 4 supplies x 4 levels x 2 modes = 32
  cases; the record's case total is computed from the sets actually run, so an
  override run is self-describing and cannot be read as the graded one. A row
  the design misses is reported in the record, not relaxed; corner campaigns
  are #34/#35. Records and negative controls in each `records/`. Not wired
  into `package.json` checks.
- `tb_threshold_accuracy/` — static trip point per select code of
  `design/detector_top.spice` (real reference, comparator, filter, flag logic) on
  a slow ideal-source ramp, spec row 5 corner-grid half:
  `sim/tb_threshold_accuracy/run.sh`. One corner per run (default tt / 27 C /
  3.3 V; `PROC`, `TEMP_C`, `VSUP` select another so the #34 campaign can drive it).
  The rail holds `RAMP_START` for 20 µs, with live flags checked from 2 to 20 µs.
  It then sweeps to `RAMP_END` at 1 mV/µs. Set endpoint overrides in decimal volts
  without unit suffixes. Scientific notation is accepted. The default 1.9 → 1.45 V
  window spans all levels at the three nominal-process supply points in
  [DR-007](../spec/decision-records/DR-007-threshold-reference-supply-sensitivity.md).
  Start above the highest trip and end below the lowest trip at the chosen corner.
  A non-idle flag during the hold or a missing trip fails closed (exit 3).
  To check a narrow window at the upper supply corner, use
  `VSUP=3.63 RAMP_START=1.82 RAMP_END=1.64 ./sim/tb_threshold_accuracy/run.sh`.
  It measures all four trips and reports `NO MARGIN`. Records and negative
  controls are in `tb_threshold_accuracy/records/`. The Monte Carlo bench is
  `tb_threshold_mc` (#35).

- `tb_false_flag/` — spec row 8: W1–W5 applied to the detector at all four levels,
  zero live/sticky flags required: `sim/tb_false_flag/run.sh`. W1–W5 come from the
  behavioural-envelope rail (W5 also as an ideal step, additional case); the
  netlist-derived `sky130-ldo` rail grades the settled W1 level and reports the
  load-step excursion. Negative controls: wrong PDK pin, missing result key and
  `NEGCTL_MV=60` (a forced flag). Two sequential local ngspice runs, about 3 min.
- `tb_iq/` — spec row 11: detector supply current per select code with the flag
  idle: `sim/tb_iq/run.sh`. One corner per run (same `PROC`/`TEMP_C`/`VSUP`
  variables; `RAIL_V` defaults to the row 11 operating point of 1.8 V).
  Set `RAIL_V` in decimal volts without unit suffixes. Scientific notation
  accepts an ASCII sign in the exponent, as in `18e-1`. Invalid inputs exit 3
  before simulation. Both flags must stay at or below 0.36 V throughout the
  20–40 µs averaging window for all four codes. Records and negative controls
  are in `tb_iq/records/`.
  The three benches above fail closed on the PDK pin (`PDK_PIN`) and on a missing
  result key (`NEGCTL_DROP=<key>`), write the record to `$RECORD` and are not wired
  into `package.json` checks because they write records.
- `tb_filter/` — spec row 9: `design/glitch_filter.spice` alone with a pulse-width
  sweep (reject-width bracket at 0.01 ns resolution; 5 / 10 / 50 ns pulses must pass), then
  `design/detector_top.spice` at all four levels with behavioural-envelope rail droops of
  50 / 10 / 2 ns (live flag must assert for 50 and 10 ns; 2 ns, the row 7 stretch, is
  reported only): `sim/tb_filter/run.sh`. About 4 minutes. tt / 27 C / 3.3 V, fails closed
  on the PDK pin (`PDK_PIN` negative control); records in `tb_filter/records/`.
- `tb_flag_logic/` — spec row 10: `design/flag_logic.spice` alone (set, hold, clear, CLR while
  the condition persists) and `detector_top` under rail-model droops, graded by
  `verification/flag_logic/check.py`: `sim/tb_flag_logic/run.sh`. Cold start: CLR
  asserted for the first 20-30 ns, latch power-up state not assumed. Same pin
  fail-closed behaviour; records in `tb_flag_logic/records/`.
  The cold start (`run_all.sh`) runs this bench once, nested in
  `verification/flag_logic/run.sh`, when `inventory.json` lists both. It also launches
  it directly if only this bench is listed or `TRACE_DIR` is set (to keep the traces).
  `sim/tb_flag_logic/run_levels.sh` probes repeated assertions and clears.
  `sim/tb_flag_logic/run_loads.sh` sweeps equal capacitive pin loads at selected
  block corners and exercises row 6 timing and a level-00 10 ns capture on
  the assembled schematic at TT / 27 C (all four codes and three starts at
  3.30 V, code 00 from 1.8 V at the two supply endpoints). Its 5 ns
  level window is a load-sensitivity diagnostic; the full PVT and extracted
  campaigns remain separate. These probes run explicitly and write to
  `$RECORD` (stdout by default).
- `tb_filter/run_screen.sh`, `tb_flag_logic/run_screen.sh` — block-level PVT screens of
  the glitch filter and the flag logic over the 45-point detector-supply corner box
  (`lib/pvt_screen.py`, `lib/pvt_screen.sh`): reject-width bracket per point; static
  pin VOH / VOL / supply current and maximum output per point, with a
  limiter-bypass negative control. Ideal sources, no rail model: not row 9 / 10
  evidence for the detector. The grids run on the batch fleet (`klt sim --batch-set`,
  KLT 0.10.0 or later, Spot by default). `CAPACITY=on-demand` requires KLT
  0.10.11 or later and buys jobs at list rate. The record gives the workers'
  model-library hash checked against `pdk.json` and hashes the design copies
  at submission. The original December 26 records give the submitting client's
  hash; the `records/*-pvt-screen-worker-models.txt` files beside them give each
  job's worker hash, read from its fleet report, and match it to the pin.
  A missing or inconclusive result exits 4 and leaves the usable rows in the record.
  If a split job loses a shard, the surviving worker receipts identify which
  corners can still be graded. Older receipts omit that mapping, so a partial
  member with those receipts has no verifiable corners.
  An undetected negative control exits 6. A completed screen with a bound
  or nominal agreement failure exits 7. Records are `records/*-pvt-screen.txt`.
  Set `KEEP` to retain the staged inputs, submission metadata and batch reports.
  To regrade in that directory, run
  `python3 -I sim/lib/pvt_screen.py report <filter|flag> <KEEP-directory>`
  from the repository root. These benches need the fleet and run outside
  `inventory.json`.

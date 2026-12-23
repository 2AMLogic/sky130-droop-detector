# Code-00 fleet comparison for issue 167, 2026-12-23

**SIMULATED, pre-layout.** On the Spot batch fleet, widening comparator M3/M4 from 4 µm to 16 µm at L = 0.5 µm lowers the code-00 trip-point mismatch spread at tt_mm, 3.3 V, 27 °C from σ = 11.784 mV to σ = 8.237 mV, a 30.1% reduction against the same netlist and the same 300 seeds. Centered 3σ falls from 35.352 mV, which does not fit the ±27 mV row 5 target, to 24.711 mV, which fits with 2.289 mV to spare. The signed nominal error stays at +12.593 mV, so both geometries still fail row 5 untrimmed and centering remains a separate measurement. The `klt yield` negative control is detected for both sample sets.

## Inputs

The requests come from [prepare-fleet.sh](../2026-11-26-sizing/prepare-fleet.sh) at `ceb5c04941596cdfb305d5173aa0dc3ce8f65967`, run in a detached worktree of that commit on a host with the `batch-runner-submit` profile. The generator and design are read from `01db265c5e98353700f710f94d0a96373d569086`. The script verified both nominal hashes and that each control differs from its own nominal copy only by XR2 L = 94.073 → 88 µm. `design/detector_top.spice` is byte-identical between `01db265` and main `96f3740`, so the baseline is the current main detector.

| Fleet input | SHA-256 |
| --- | --- |
| Baseline nominal, main pair 4/0.5 µm | `c6307eb13bb46c8c3d150dbf57605ec9716e35da9f6c8b69191695a79740ee93` |
| Baseline XR2 control | `d20d7e8561ea1c00a9b4fe306ba37e36cd3767efc3ed7d97683255cce20030d4` |
| Width-only trial nominal, pair 16/0.5 µm | `e033d5e328828c3dd36831f21ddd251ecb49392d649f43e9c887ec1a2d07a3bd` |
| Width-only trial XR2 control | `221749e7910aadf072c2df5c48411cba49c47e9173e589ae55e02bec50893fd6` |
| Testbench `tb_l0_mm.spice` | `bea6617166a1b4a26f78a4c522bb89f7bd6dea5f4058bf4eb5406dd37549b918` |
| Testbench `tb_l0_ctl.spice` | `3e64bc4854f140d9c928b895e39dbb74aef9c9e6a02e3ca13bad06dd2b854f43` |

Each request runs tt_mm mismatch only, code 00, 27 °C, detector supply 3.3 V, seed 20261105, 300 draws, and the original DC sweep of the monitored rail from 1.978 V to 1.478 V in 0.5 mV steps. The trip is the rail voltage where `xdut.flag` rises through 1.65 V. The rail is an ideal source, so these are static trip points, not droop responses.

## Worker identity

All 32 shard jobs in the four reports ran the same engine and models. `analyze.py` fails if any shard differs.

| Item | Value |
| --- | --- |
| Engine | ngspice-47, `/usr/local/bin/ngspice`, binary SHA-256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`, built 2026-12-07 |
| Threads | 1 per worker, runner-written `set num_threads=1` |
| Model library | combined `sky130.lib.spice`, SHA-256 `48de7c677e2c6e7d09b2559279de9f818be71010a4aa933d728eb4db3b133c84`, worker and client hashes match |
| PDK | sky130A, sources stamp `4ca10280ae9f293aa1ff69f0060a52e0026929111bda881503717469b429ce67`, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` |
| Instances | 28 shards on c7i.4xlarge (Xeon Platinum 8488C), 4 on m6i.4xlarge (Xeon Platinum 8375C), 25 to 50 s per shard |
| Client and runner | klt 0.10.11.dev670+ge2af956e0845, runner klt 0.10.0, compatibility match |

Each worker verified the executed netlist closure against the staged hashes above. The model library hash equals the one in the November 26 sensitivity record.

## Results

Every request produced 300 converged, finite `vtrip` values with pass status and engine exit code 0. The sample indices 0 to 299 and the per-draw `seed`, `process_seed` and `mismatch_seed` are identical across the four reports. σ is the Bessel-corrected sample standard deviation. The signed error is the mean minus 1.728 V.

| SIMULATED tt_mm, 27 °C, 3.3 V, code 00 | Mean (V) | Signed error (mV) | σ (mV) | 3σ (mV) | Centered 3σ within 27 mV | Margin (mV) | σ minus November 6 (mV) |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| Baseline nominal | 1.741616 | +13.616 | 11.784 | 35.352 | No | −8.352 | −0.480 (−3.9%) |
| Baseline XR2 control | 1.772371 | +44.371 | 11.795 | 35.385 | No | −8.385 | −0.469 (−3.8%) |
| Width-only trial nominal | 1.740593 | +12.593 | 8.237 | 24.711 | Yes | +2.289 | −4.027 (−32.8%) |
| Width-only trial XR2 control | 1.771358 | +43.358 | 8.246 | 24.738 | Yes | +2.262 | −4.018 (−32.8%) |

### `klt yield` grading

`klt yield` 0.8.0 (the pinned `run.sh` version, because the host klt has no native yield extension) graded the two-measurement sample document [samples.json](samples.json) against [limits.json](limits.json): `vtrip` 1.701 to 1.755 V, `target_sigma` 3, `min_converged_samples` 300. Each nominal set is graded against its own XR2 control. Full output: [klt-yield.txt](klt-yield.txt), [klt-yield.json](klt-yield.json).

| Measurement | Empirical yield | Cpk | σ to spec | Negative control | Status |
| --- | ---: | ---: | ---: | --- | --- |
| `vtrip_l0_baseline_tt_mm` | 0.8433 [0.7972, 0.8826] | 0.379 | 1.136, lower bound 0.991 | Detected, control yield 0.0733 | fail |
| `vtrip_l0_wide_tt_mm` | 0.9767 [0.9525, 0.9906] | 0.583 | 1.749, lower bound 1.569 | Detected, control yield 0.0333 | fail |

Both fail because the mean sits above the centre of the band and the upper limit is the near one. Converged N is 300 of 300 for both. The control moves the trip up by about 31 mV, well outside the band, and its Clopper-Pearson interval does not overlap the nominal one.

### Spread comparison

- The width-only trial's nominal σ is 3.547 mV below the baseline's, a ratio of 0.699 and a variance ratio of 0.489.
- The baseline is 0.480 mV below the November 6 fleet value of 12.264 mV. That run used another netlist (`0fca89f6…`) and ngspice 46, and its signed error was +19.57 mV against +13.616 mV here, so the two are not same-seed pairs.
- The width-only trial is 4.027 mV below the November 6 value.
- The fleet σ is 1.0% below the local first-order prediction for each geometry: 11.784 against 11.913 mV on main, and 8.237 against 8.318 mV for the trial.

Because the seeds are the same, the two nominal sets pair up draw by draw. The paired trial-minus-baseline difference has mean −1.023 mV, sample σ 4.476 mV, range −14.840 to +10.400 mV, and the two trip voltages correlate at 0.962. The mean agrees with the −0.94 mV nominal DC shift in the November 26 record. The per-draw values are in [draws.csv](draws.csv).

## Fleet receipts

The four requests were submitted as 32 shard jobs of at most 38 units. The fleet refused most launches with `batch_no_capacity` for the first hour: its status showed 9 standing launch reservations totalling 288 vCPU against the 224 vCPU shared budget, with one instance running. Four shards exhausted the 900 s capacity wait and its three retries and were never launched: `klt-sim-66d3b884cb8a` and `klt-sim-5138d097e9ad` (baseline) and `klt-sim-e6890445aa39` and `klt-sim-3bfbfbf2a9f8` (trial). Re-running the same `--batch-set` command with `--resume` harvested the finished shards and launched the remaining 75 or 38 units as `klt-sim-7e49a3880b47`, `klt-sim-77c406fb6bbe`, `klt-sim-617218acf060` and `klt-sim-aabe658d12bd`. First submission was 17:55 UTC and the last shard completed 20:23 UTC. The job ids, instance types, elapsed times and report hashes are in [fleet.json](fleet.json).

The two variants were queued at the same time, the trial 28 minutes after the baseline, so that both waited for capacity in parallel. Each variant used the README command unchanged.

## Reproduction

From a checkout of `ceb5c04`, run the fleet comparison commands in the [November 26 record](../2026-11-26-sizing/README.md#fleet-comparison-for-issue-167). Then, in this directory, run `python3 analyze.py` followed by `klt yield samples.json --limits limits.json`. `analyze.py` reads the four reports under `reports/`, repeats every check above, and rewrites `draws.csv`, `samples.json`, `limits.json` and `fleet.json`.

## Scope

This record covers one corner, one code and mismatch-only variation at 300 draws. It does not grade the other codes, the process corners or the PVT box, and it does not center the trip point. Production sizing belongs to issue 167; the trial geometry stays out of `design/`.

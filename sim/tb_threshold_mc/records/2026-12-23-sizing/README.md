# Input-pair sizing decision, 2026-12-23

**SIMULATED, pre-layout.** The supported sizing is the comparator input pair alone: `M3` and `M4` go from W/L = 4/0.5 µm to 16/0.5 µm in `design/comparator.sch`. The reference and ladder (`design/threshold_ref.sch`), the reference topology and every other device are unchanged. The committed `design/detector_top.spice` hashes to `e033d5e328828c3dd36831f21ddd251ecb49392d649f43e9c887ec1a2d07a3bd`, which is byte for byte the netlist the fleet measured as the width-only trial on 2026-12-23 ([fleet comparison](../2026-12-23-fleet-comparison/README.md)). That record is the fleet evidence for this geometry; no second fleet run was made.

The sizing meets the centered mismatch target at code 00, tt_mm, 27 °C, 3.3 V: σ falls from 11.784 mV to 8.237 mV, a 30.1 % reduction, and 3σ from 35.352 mV to 24.711 mV, inside ±27 mV. It costs speed. At the 2.97 V detector supply the detection latency rises from 4.668–4.742 ns to 5.754–5.784 ns at the four levels, so this sizing re-opens the row 6 target (< 5 ns) that #77 closed at that supply. Row 5 is still not met untrimmed because the mean sits above center. Both facts are recorded below; neither changes the spec.

## What changed

| Device | Old (µm) | New (µm) | Added gate area (µm²) | Drain area per device, `ad` (µm²) |
| --- | --- | --- | ---: | ---: |
| `M3` (input, `vth`) | W=4, L=0.5 | W=16, L=0.5 | 6 | 1.16 -> 4.64 |
| `M4` (input, `vmon`) | W=4, L=0.5 | W=16, L=0.5 | 6 | 1.16 -> 4.64 |
| Total | | | 12 | |

`design/comparator.spice` and `design/detector_top.spice` are the committed `klt netlist --block` output. `klt netlist design/<name>.sch -o design/<name>.spice --block --check --pdk sky130A --rcfile design/xschemrc` reports `match` for all five netlists with xschem 3.4.7. A fresh export differs from the committed bytes only in the `** sch_path:` and `** sym_path:` provenance comments, which carry the checkout path of the earlier export; they were left as committed so the top netlist stays byte-identical to the fleet-measured trial. `design/comparator.spice` hashes to `50c84800b32948af7b5cee0f0fd3c4b693478053a4d0b92063d437bdbd5a1bfd` and `design/comparator.sch` to `51462a934f7be1e4bd84e07d330b11065e3ac77f143cf61a0dbf5c19dbf46a97`.

The change is the [November 26 trial patch](../2026-11-26-sizing/input-pair.patch), applied unchanged. The generator on main (`sim/tb_threshold_mc/gen_requests.py`, 36 requests after #169) still derives its negative control from this netlist: the XR2 copy differs from the nominal only at line 33, `L=94.073` -> `L=88`, and hashes to `221749e7910aadf072c2df5c48411cba49c47e9173e589ae55e02bec50893fd6`, the control the fleet detected.

## Baseline and reduction

Fleet, seed 20261105, 300 converged draws per request, tt_mm mismatch only, code 00, 27 °C, 3.3 V. Full detail, per-draw values and job receipts are in the [fleet comparison](../2026-12-23-fleet-comparison/README.md).

| SIMULATED | Netlist | Mean (V) | Signed error (mV) | σ (mV) | 3σ (mV) |
| --- | --- | ---: | ---: | ---: | ---: |
| Pre-sizing, main | `c6307eb1…` | 1.741616 | +13.616 | 11.784 | 35.352 |
| This sizing | `e033d5e3…` | 1.740593 | +12.593 | 8.237 | 24.711 |
| Historical, 2026-11-06 record | `0fca89f6…` | 1.7476 | +19.57 | 12.264 | 36.79 |

- σ reduction against the pre-sizing run: 3.547 mV, **30.1 %** (ratio 0.699, variance ratio 0.489).
- σ reduction against the historical code-00 value: 4.027 mV, **32.8 %**. The pre-sizing run is itself 0.480 mV (3.9 %) below the historical value; that value came from another netlist and ngspice 46 and is not a same-seed pair, so only the pre-sizing comparison is like for like.
- Remaining 3σ gap, mean centered: 24.711 − 27 = **−2.289 mV**, so the centered spread fits with 2.289 mV to spare. Before: 35.352 − 27 = +8.352 mV over.
- Remaining gap untrimmed: the upper excursion is +12.593 + 24.711 = +37.304 mV against +27 mV, **10.304 mV over** (was 21.968 mV over). The signed mean error moves by −1.023 mV and is reported apart from the spread; none of the reduction above comes from it.
- The local first-order prediction was 8.318 mV ([November 26](../2026-11-26-sizing/README.md)); the fleet measured 8.237 mV, 1.0 % lower.

This clears the error budget's floor for any untrimmed route to row 5: `design/row5-error-budget.md` §8 requires device mismatch to shrink by at least 27 %. It clears it at one corner and one code. The `klt yield` grade of both sample sets still fails `target_sigma` 3 because the mean is off center (σ-to-spec 1.136 -> 1.749), with both XR2 controls detected.

## Why the input pair and not the ladder

The [November 26 record](../2026-11-26-sizing/README.md) splits the code-00 trip variance by device group on the pre-sizing netlist. The input pair carries 48.4 %, the ladder 3.6 % and the remaining devices 48.0 %. Widening the ladder at the same sheet resistance costs 1520 µm² and predicts 11.748 mV, a 1.4 % reduction. Widening the input pair at fixed length costs 12 µm² and halves each input device's threshold mismatch, predicting 8.318 mV. Only the second was worth a fleet run. Two longer-channel input-pair trials (8/1 and 16/2 µm) predicted 9.9 and 9.8 mV because the operating point moved and the load mirror's share grew; they were not run.

The same calculation was repeated on the committed netlists on 2026-12-23 with the record's `sensitivity.py`: all 84 terms reproduce the recorded `baseline_mV` and `pair_16x0.5_mV` columns exactly, giving 11.913 mV on `c6307eb1…` and 8.318 mV on `e033d5e3…`.

## Checks on the revised detector

Ladder loading and the four selected taps are unchanged because `threshold_ref` is unchanged. Records are dated 2026-12-23, ngspice-47, one thread, open_pdks `f6eeac7`.

| SIMULATED tt, 27 °C, 3.3 V | Code 00 | Code 01 | Code 10 | Code 11 | Record |
| --- | ---: | ---: | ---: | ---: | --- |
| Selected tap (`tb_threshold_select`, `3bbe5a2a…`) | 1.72852 | 1.69229 | 1.63810 | 1.58386 | [select](../../../tb_threshold_select/records/2026-12-23-tb_threshold_select-tt.txt) |
| Trip on main, pair 4/0.5 µm (`tb_threshold_accuracy`) | 1.74137 | 1.70507 | 1.65073 | 1.59640 | [2026-11-14](../../../tb_threshold_accuracy/records/2026-11-14-tb_threshold_accuracy-tt.txt) |
| Trip, this sizing (`tb_threshold_accuracy`, `e033d5e3…`) | 1.74043 | 1.70412 | 1.64976 | 1.59542 | [2026-12-23](../../../tb_threshold_accuracy/records/2026-12-23-tb_threshold_accuracy-tt.txt) |
| Change in trip (mV) | −0.94 | −0.95 | −0.97 | −0.98 | |

Levels stay strictly decreasing with the select code. The code-00 trip sits +23.57 mV below the 1.764 V window edge at this corner (was +22.63 mV). The −0.94 mV nominal shift agrees with the −1.023 mV fleet mean shift.

## Cost at the other rows

Single corner tt / 27 °C, same benches as the 2026-11-14 records on main. Latency is t = 0 at full overdrive to `live` at 50 % of its swing.

| SIMULATED | Main, pair 4/0.5 µm | This sizing | Row |
| --- | --- | --- | --- |
| `tb_latency`, 3.3 V, worst envelope-rail latency | 3.1906 ns | 3.8694 ns (+0.679) | 6 target < 5 ns: met |
| `tb_latency`, 3.3 V, ideal step, worst | 3.542 ns | 4.241 ns | additional case: met |
| `tb_supply_headroom`, 3.3 V, l0–l3 | 2.769 / 2.931 / 3.059 / 3.159 ns | 3.418 / 3.605 / 3.744 / 3.852 ns | asserts |
| `tb_supply_headroom`, 2.97 V, l0–l3 | 4.668 / 4.696 / 4.725 / 4.742 ns | **5.754 / 5.762 / 5.780 / 5.784 ns** | asserts; **row 6 target missed by 0.754–0.784 ns** |
| `tb_supply_headroom`, 2.97 V sagging 0.1 V, l0–l3 | 8.014 / 7.094 / 6.976 / 6.308 ns | 9.987 / 8.889 / 8.725 / 7.895 ns | asserts |
| `tb_supply_headroom`, 2.97 V sagging 0.3 V | 4 of 32 cases do not assert | the same 4 of 32 | unchanged (#83) |
| `tb_comparator`, latency at 1.728 / 1.584 V taps | 0.885 / 1.266 ns | 1.396 / 1.804 ns | not graded |
| `tb_comparator`, input-referred offset | +12.79 / +12.55 mV | +11.84 / +11.59 mV | not graded |
| `tb_iq`, code 00 / 01 / 10 / 11 | 47.576 / 43.767 / 43.023 / 42.757 µA | 46.738 / 44.091 / 43.309 / 42.971 µA | 11 target < 50 µA: met at all four |
| `tb_min_width`, 10 / 50 ns droops | assert at all four levels | assert at all four levels | 7 target: met |
| `tb_min_width`, 2 ns droop | asserts at l0 only | does not assert at any level | 7 stretch: not met, as before |
| `tb_filter`, 50 / 10 ns droops | flag at all four levels | flag at all four levels | 9: as before |
| `tb_filter`, 2 ns droop | flags at l0 only | does not flag at any level | stretch, reported only |
| `tb_flag_logic` | sequence checks ok, sticky max 1.790 V | sequence checks ok, sticky max 1.791 V | 10: as before, bound 1.95 V |
| `tb_false_flag` | zero flags | zero flags | 8: as before |

Records: [latency](../../../tb_latency/records/2026-12-23-tb_latency-tt.txt), [supply headroom](../../../tb_supply_headroom/records/2026-12-23-tb_supply_headroom-tt.txt), [comparator](../../../tb_comparator/records/2026-12-23-tb_comparator-tt.txt), [iq](../../../tb_iq/records/2026-12-23-tb_iq-tt.txt), [min width](../../../tb_min_width/records/2026-12-23-tb_min_width-tt.txt), [filter](../../../tb_filter/records/2026-12-23-tb_filter-tt.txt), [flag logic](../../../tb_flag_logic/records/2026-12-23-tb_flag_logic-tt.txt), [false flag](../../../tb_false_flag/records/2026-12-23-tb_false_flag-tt.txt). All carry `netlist_sha256 e033d5e3…` for the detector (the comparator bench names `50c84800…`). The 2026-11-14 records name `c6307eb1…` and are superseded for the detector by the hash rule in `design/README.md`.

**The row 6 cost is the finding of this record.** The wider pair adds gate and drain capacitance to `d1` and `o1` and lowers the pair's overdrive at the fixed tail current, so the comparator alone is 0.51–0.54 ns slower at its two taps. That is inside the 5 ns target at 3.3 V and outside it at 2.97 V, where the margin was 0.26–0.33 ns. `design/README.md` recorded the same mechanism when a W=12 pair was rejected at the #77 sizing. The latency trade was not part of the November 26 prediction, which compared trip variance only.

The next sizing step for row 6 is to fold `M3`/`M4` into parallel fingers at the same W·L, which keeps the Pelgrom term and should cut the drain junction area on `d1` and `o1`, then re-measure both σ on the fleet and the 2.97 V latency. That is a candidate, not a measurement. If instead σ must fall further, the November 26 record names a matched-area increase of the mirror `M5`/`M6` as the next mismatch experiment.

## Status

- Row 5 mismatch at code 00, tt_mm, 27 °C, 3.3 V: target met centered (σ ≤ 9 mV). Untrimmed and over the corner box it is not graded here; #166 owns the integrated campaign and #168 the sf/fs spread.
- Row 6 at the 2.97 V supply: re-opened by this sizing at tt / 27 °C (5.75–5.78 ns against < 5 ns). Met at 3.3 V.
- Layout: `layout/comparator` and `layout/detector_top` still draw the 4 µm pair. Their LVS reports name `b3931a77…` and `c6307eb1…` and are superseded for the comparator; no layout was re-run or re-graded here, per the issue's scope.

## Provenance

Fleet evidence: PR #335 record of 2026-12-23 (ngspice-47 workers, model library `48de7c67…`). Local records: ngspice-47, `klt 0.10.11.dev670+ge2af956e0845`, xschem 3.4.7 for the netlist check, open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`, model library SHA-256 `48de7c677e2c6e7d09b2559279de9f818be71010a4aa933d728eb4db3b133c84`. The trip-point and current records drive the rail from an ideal source (static trip points, not droop responses); the latency, filter and false-flag records use the behavioural envelope rail, an assumption and not a measurement.

# DR-004: ngspice toolchain pin re-anchored to 47

- **Status**: **proposed** — becomes ratified when the operator merges the PR carrying it
  (the ratify-by-merge path of DR-001).
- **Date**: 2026-11-15
- **Author**: Builder agent, implementing issue #87.
- **Amends**: [DR-001](DR-001-target-spec-ratification.md), in its toolchain
  provenance parenthetical. DR-001 and DR-002 continue to define the bounds,
  thresholds and pass criteria.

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
the comparator and flag logic. The four pairs below have different
`design/detector_top.spice` hashes (`0fca89f6…` and `c6307eb1…`).
Only the issue comparison addresses simulator drift on the earlier design.
[Original run report](https://github.com/2AMLogic/sky130-droop-detector/issues/87)

SIMULATED at tt / 27 °C, with 3.3 V detector supply except for the indicated
2.97 V headroom case. Each pair of record links names the testbench and its
stimulus.

| Testbench and quantity | Nov 5 record, ngspice-46 | #87 rerun, ngspice-47p1 (issue report) | Nov 14 record, ngspice-47 (resized design) | Committed records |
|---|---:|---:|---:|---|
| `tb_false_flag`, W1 settled rail, graded case (V) | 1.7955..1.7995 | 1.8004..1.8006 | 1.8004..1.8006 | [Nov 5](../../sim/tb_false_flag/records/2026-11-05-tb_false_flag-tt.txt) / [Nov 14](../../sim/tb_false_flag/records/2026-11-14-tb_false_flag-tt.txt) |
| `tb_false_flag`, reported load-step excursion (V) | 1.6061..1.9262 | 1.6074..1.9273 | 1.6074..1.9273 | [Nov 5](../../sim/tb_false_flag/records/2026-11-05-tb_false_flag-tt.txt) / [Nov 14](../../sim/tb_false_flag/records/2026-11-14-tb_false_flag-tt.txt) |
| `tb_latency`, row 6 level 2 high start / worst envelope latency (ns) | 4.811 / 4.9594 | 4.810 / 4.9593 | 3.102 / 3.1906 | [Nov 5](../../sim/tb_latency/records/2026-11-05-tb_latency-tt.txt) / [Nov 14](../../sim/tb_latency/records/2026-11-14-tb_latency-tt.txt) |
| `tb_supply_headroom`, level 1 live maximum at 2.97 V, zero sag (V) | 1.6158 | 1.6159 | 1.6447 | [Nov 5](../../sim/tb_supply_headroom/records/2026-11-05-tb_supply_headroom-tt.txt) / [Nov 14](../../sim/tb_supply_headroom/records/2026-11-14-tb_supply_headroom-tt.txt) |
| `tb_filter`, level 0 post-droop maximum (V) | 7.1589E-10 | 7.15889E-10 | −4.12708E-08 | [Nov 5](../../sim/tb_filter/records/2026-11-05-tb_filter-tt.txt) / [Nov 14](../../sim/tb_filter/records/2026-11-14-tb_filter-tt.txt) |

The filter rerun agrees with the earlier value at the earlier record's
printed precision. Its post-resize result has a different sign. Both
committed filter records flag 10 ns and 50 ns droops at every level. The
reported 2 ns stretch case at level 0 changed after the resize.

## Decision

1. **Pin ngspice 47.** The `ngspice` field in `sim/toolchain.json` records the
   simulator version reported for these local runs. The item 9 inventory
   still declares ngspice 46. Its attestation copies that declaration and
   records a successful testbench cold start. CI's `--check` carries forward
   that local-only result. Issue #272 tracks the fresh cold start, including
   its four batch rail-model cases, needed to attest item 9 at 47.
   [Item 9 inventory](../../sim/inventory.json), [attested evidence](../../evidence/item9.json)
   and [cold-start follow-up](https://github.com/2AMLogic/sky130-droop-detector/issues/272)
2. **Use the version in the banner.** The 47p1 build prints `ngspice-47`.
   The `pdk_record_header` function extracts `ngspice-[0-9.]*` from
   `ngspice --version`, so the version component of the record stamp is
   `47`. Patch-level build identity and solver configuration cannot be
   recovered from that stamp. [Record header implementation](../../sim/lib/pdk_pin.sh)
3. **Complete the three missing local records.** This PR appends the November
   15 records for [tb_ref_droop](../../sim/tb_ref_droop/records/2026-11-15-tb_ref_droop-tt.txt)
   and [tb_threshold_select](../../sim/tb_threshold_select/records/2026-11-15-tb_threshold_select-tt.txt).
   The [smoke record](../../sim/smoke/records/2026-11-15-smoke-tt.txt) came
   from `402f298` on main. All three stamp `ngspice-47`, and their
   `results:` sections match their respective ngspice-46 predecessors byte for
   byte. For the two reference benches, only header comments changed in
   `design/threshold_ref.spice` between runs. The netlist hashes differ, but
   both simulator versions used the same circuit and pinned models at tt / 27 °C.
   [Earlier reference-droop record](../../sim/tb_ref_droop/records/2026-10-23-tb_ref_droop-tt.txt)
   and [earlier threshold-select record](../../sim/tb_threshold_select/records/2026-10-23-tb_threshold_select-tt.txt)
4. **Grade with the engine that ran the deck.** Every graded row requires
   the PDK and ngspice 47 specified in the target spec's PVT corner box.
   For a local simulation the record header captures the executing ngspice.
   For a batch job the same header captures ngspice on the submitting host.
   The November 15 rail-model record stamps `ngspice-47` in its header. Its
   four netlist cases list batch job IDs and omit the worker engine version.
   The bench reports those four results without grading them.
   [Rail-model record](../../sim/tb_rail_model_check/records/2026-11-15-rail-model-tt.txt)

   A batch grade needs worker reports identifying engine 47 and the pinned
   models for all cases used in the grade. If the engine is 46 or unknown,
   retain the result at its recorded provenance. The full PVT grade and the
   resized detector's row 5 grade remain pending qualifying runs under
   [the corner campaign](https://github.com/2AMLogic/sky130-droop-detector/issues/34)
   and [the Monte Carlo campaign](https://github.com/2AMLogic/sky130-droop-detector/issues/35).

   klayout-tools 0.8.0 is the release used for signoff. The November 6 Monte
   Carlo record identifies a 0.9.2 development build of the klt submission
   client, ngspice 46 on the worker, and klt 0.8.0 for yield analysis.
   [Signoff pin](../../.github/klt-version)
   and [Monte Carlo record](../../sim/tb_threshold_mc/records/2026-11-06/record.txt)

## Not relaxed

Issue #87 reports that all twelve local benches exited zero and that the
simulator comparison flipped no graded verdict. Both committed W1 rail
ranges lie inside the 1.764..1.836 V normal window, and both records report
zero flags in the graded cases. Both worst envelope latencies meet the
row 6 target of < 5 ns at this corner.

**Row 5 (threshold accuracy).** In the November 6 batch Monte Carlo simulation
of the pre-resize detector, all 24 level/section combinations failed the
untrimmed ±27 mV, 3σ target (engine 46, 27 °C, 3.3 V, 300 draws per
combination, seed 20261105). Issue #35 tracks the Monte Carlo campaign needed
to grade the resized detector under DR-002.
[November 6 record](../../sim/tb_threshold_mc/records/2026-11-06/record.txt),
[row 5 grading criteria](DR-002-threshold-accuracy-statistical-form.md),
and [campaign for the resized detector](https://github.com/2AMLogic/sky130-droop-detector/issues/35)

The two appended ngspice-47 runs use an ideal comparator. At tt / 27 °C with
the detector supply at 2.97 V, the reference-droop bench gives tap errors of
−72.64 to −67.16 mV relative to nominal across the four settings. All four
fall outside both the ±27 mV target and the ±54 mV fallback band. This
single-corner observation isolates the reference's supply sensitivity. Both
reference records explicitly withhold a statistical row 5 verdict.
[Reference-droop record](../../sim/tb_ref_droop/records/2026-11-15-tb_ref_droop-tt.txt)

## Rejected alternatives

- **Pin `47p1`.** The banner and the local record headers identify version 47.
- **Widen the banner capture.** The banner itself omits the patch suffix.
- **Select ngspice-46 in the bench drivers.** That would reproduce an older
  environment while the nine existing records already identify version 47.
- **Re-run all twelve local benches.** Nine already have records at 47 and
  the other three now have dated records at that version.
- **Treat 47 as a minimum supported version.** A floor answers which future
  simulators a runner may accept. This field identifies the version associated
  with the cited measurements. The sibling project adopted a floor for its
  runner's admission check. [gf180-ldo DR-0043](https://github.com/2AMLogic/gf180-ldo/blob/dd46a607efb88d9f268833da4de2e9d2b78cc0f8/spec/decision-records/DR-0043-ngspice-pin-is-a-major-version-floor-not-an-exact-version.md)

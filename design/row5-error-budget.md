# Row 5 error budget: the threshold trip-point error by contributor

**What this note is.** A reading of the *already committed* records under `sim/`
that splits the threshold trip-point error into named contributors, states which
contributors no committed record measures, and shows the arithmetic for how far
each would have to shrink for the combined error to fit spec row 5's **±27 mV at
3σ, untrimmed** ([`spec/target-spec.md`](../spec/target-spec.md) row 5,
[DR-002](../spec/decision-records/DR-002-threshold-accuracy-statistical-form.md)).

**What this note is not.** It is not a verdict on row 5 — `klt yield` already
records that (`status: fail`, every section). It does not propose a fix, a trim,
a schematic change, or any change to a ratified number. It runs no simulation:
every figure below is quoted out of a committed record. The consequences belong
in a decision record, in #35, or in #83/#90 — not here.

**Every figure in this note is SIMULATED, not measured**, and is quoted with its
corner and its testbench. Signs are kept throughout: the terms partially cancel
in some combinations, and summing magnitudes would misreport which case binds.

## 1. Provenance of this snapshot

This budget combines **historical pre-resize detector results** with a
December 7 ngspice-47 rerun of the reference-droop bench.

| Record | Date | Netlist it measures | `netlist_sha256` |
|---|---|---|---|
| `sim/tb_threshold_mc/records/2026-11-06/record.txt` | 2026-11-06 | `design/detector_top.spice` | `0fca89f6…d7d95f` |
| `sim/tb_threshold_accuracy/records/2026-11-05-tb_threshold_accuracy-tt.txt` | 2026-11-05 | `design/detector_top.spice` | `0fca89f6…d7d95f` |
| `sim/tb_ref_droop/records/2026-12-07-tb_ref_droop-tt.txt` | 2026-12-07 | `design/threshold_ref.spice` | `3bbe5a2a…617ab` |

The two detector records match the pre-resize `design/detector_top.spice`
at `2c5fdfc`. The December reference record matches the current
`design/threshold_ref.spice`, and its result section reproduces the October 23
and November 15 records byte for byte. The combined budget describes the
pre-resize detector. A budget for the resized detector needs fresh
full-detector static trip and Monte Carlo results.

## 2. Decomposition convention

The four contributors named in the acceptance criteria are **not independent as
recorded**. A corner mean measured against *nominal* already contains the `tt`
systematic offset, so adding a raw corner shift to a raw systematic offset
double-counts ≈ +19 mV. The same class of error exists at smaller scale: a
supply shift stated against *nominal* already contains the reference-and-ladder
`tt` offset, so quoting the record's `delta … vs nominal` form as `(a)` would
double-count up to 0.52 mV (§3, §6). This note therefore uses:

```
(d) systematic   = mean(tt_mm) − nominal                 [tt offset of the whole detector]
(b) process corner = mean(corner) − mean(tt_mm)          [pure process spread, tt removed]
(c) mismatch     = ±3 × sd(that corner)                  [the only term that is a sigma]
(a) supply       = Δvtrip between the two detector-supply points being summed
                   (a difference of two supply points, not a shift against nominal)
```

With this convention, `(d) + (b) + (c)` reconstructs the record's own raw
`(mean(corner) − nominal) + 3·sd` **exactly** at all 24 level/corner sections
(verified by re-deriving both forms from the record text). The ±27 mV band is
two-sided, so a combination's **upper** edge is `(d)+(b)+(a)+3σ` and its
**lower** edge is `(d)+(b)+(a)−3σ`; the binding case is whichever edge has the
largest magnitude.

`(b)` and `(d)` are systematic shifts, not random variables. Only `(c)` is a
sigma, so the four terms are **not** combined by root-sum-square — they are
summed signed.

## 3. Contributor (a) — detector-supply sensitivity

SIMULATED; testbench `sim/tb_ref_droop`; corner **tt, 27 °C**; stimulus ideal
sources. Record `sim/tb_ref_droop/records/2026-12-07-tb_ref_droop-tt.txt`.
The bench steps detector supply from 3.3 to 2.97 V and reports the selected
tap voltage `vth` with an ideal comparator. At both supplies, asserted select
bits stay at 3.30 V for codes 01–11. The full-detector Monte Carlo deck drives
asserted bits at the applied supply, so they would be 2.97 V at the low-supply
point. Code 00 holds both bits at ground in both fixtures.
[Reference deck](../sim/tb_ref_droop/tb_ref_droop.spice) and
[Monte Carlo deck](../sim/tb_threshold_mc/tb_threshold_mc.spice)

| level | Δvtrip, 3.3 → 2.97 V | as % of 1.8 V | implied slope |
|---|---|---|---|
| l0 (1.728 V) | **−73.16 mV** | −4.064 % | +221.7 mV/V |
| l1 (1.692 V) | −71.62 mV | −3.979 % | +217.0 mV/V |
| l2 (1.638 V) | −69.33 mV | −3.852 % | +210.1 mV/V |
| l3 (1.584 V) | −67.03 mV | −3.724 % | +203.1 mV/V |

The record's `delta` field reads −72.64 / −71.32 / −69.24 / −67.16 mV against
nominal (l0–l3). That difference includes the reference-and-ladder tt offset
(§6), which contributor (d) already carries. Subtracting the two raw tap
voltages, `vtrip @2.97 V − vtrip @3.3 V`, avoids double-counting up to 0.52 mV.

On the same step the reference node `vref` falls 101.115 mV from 2.38932 V,
giving the ≈ 0.306 V/V reference sensitivity cited as ≈ 0.31 V/V in DR-002.
The level-0 threshold tap `vth` falls 73.16 mV, giving the ≈ 0.222 V/V tap
sensitivity used for the level-0 supply term.

When the monitored rail drops from 1.8 to 0.9 V, the bench reports a
`vref` shift of −0.00352585 mV DC and −0.004 mV during a 5 ns edge. In this
fixture, the rail drives only an ideal comparator with no feedback to the
reference or tap. Monitored-rail coupling through the connected comparator
remains unmeasured in the full detector and is omitted from the budget.

## 4. Contributors (b), (c), (d) — process corner, mismatch, systematic

SIMULATED; testbench `sim/tb_threshold_mc`; corner box process
`{tt,ss,ff,sf,fs}_mm` (`vary=mismatch`) + `mc` (`vary=both`), **27 °C, detector
supply 3.3 V**; seed `20261105`, N = 300 per section; record
`sim/tb_threshold_mc/records/2026-11-06/record.txt`. All values mV.

| level | (d) systematic @ tt | (b) `ss` | (b) `ff` | (b) `sf` | (b) `fs` | (b) `mc` |
|---|---|---|---|---|---|---|
| l0 | **+19.57** | +40.18 | −40.87 | −87.37 | **+85.34** | −0.38 |
| l1 | +19.21 | +39.35 | −39.97 | −85.44 | +83.55 | −0.36 |
| l2 | +18.72 | +38.07 | −38.55 | −82.63 | +80.97 | −0.25 |
| l3 | +18.34 | +36.72 | −37.21 | −79.96 | +78.28 | −0.24 |

| level | (c) `tt` | (c) `ss` | (c) `ff` | (c) `sf` | (c) `fs` | (c) `mc` |
|---|---|---|---|---|---|---|
| l0 | ±36.79 | ±37.81 | ±36.64 | ±39.63 | ±37.31 | ±14.12 |
| l1 | ±36.63 | ±37.73 | ±36.67 | ±39.69 | ±37.31 | ±13.98 |
| l2 | ±36.64 | ±37.68 | ±36.76 | ±39.83 | ±37.42 | ±13.78 |
| l3 | ±36.80 | ±37.91 | ±36.73 | ±39.62 | ±37.45 | ±13.57 |

Contributor (d) is independently corroborated by a second bench: SIMULATED,
`sim/tb_threshold_accuracy`, **tt, 27 °C, 3.3 V, one corner, no Monte Carlo**,
record `…/2026-11-05-tb_threshold_accuracy-tt.txt`, a 1 mV/µs DC ramp on the
real `design/detector_top.spice`. It reads **+19.37 / +19.03 / +18.63 /
+18.25 mV** at l0–l3, agreeing with the Monte Carlo means above to within
0.2 mV. Two independent testbenches on the same netlist, agreeing.

### A caveat on (c): the `mc` section disagrees with the `*_mm` sections

`mc` runs `vary=both` (global process **and** mismatch,
`sim/tb_threshold_mc/gen_requests.py:41`) yet its `sd` is 4.52–4.71 mV against
12.21–13.28 mV in the mismatch-only `*_mm` sections — a **superset of variation
sources producing 2.6× less spread**. One of the two families is not varying what
its name implies. Nothing in the committed record resolves which, so this note
quotes the **larger `*_mm` figure** as the mismatch term (the conservative
reading) and flags the inconsistency. Settling it needs a klt-side check that the
requested `vary` mode actually reaches the devices for a `mc` process section —
a `sim/tb_threshold_mc` re-run with a per-device sigma sanity probe, which is
#35's campaign, not this note.

## 5. Combined budget and the binding case

Signed sum per level/corner, both band edges, at the two detector supplies for
which a measurement exists. **Superposition is an assumption here**: (a) was
measured on `design/threshold_ref.spice` alone at tt with an ideal comparator
and the fixed select bias in §3. Terms (b)–(d) came from
`design/detector_top.spice` at 3.3 V. The 2.97 V columns combine those
simulations. Full-detector process and mismatch results at 2.97 V are due
in #35.

Level l0 (the row-8-critical level), all values mV:

| corner | (d) | (b) | (c) | edge lo @3.3 V | edge hi @3.3 V | edge lo @2.97 V | edge hi @2.97 V | worst / 27 mV |
|---|---|---|---|---|---|---|---|---|
| `tt_mm` | +19.57 | +0.00 | ±36.79 | −17.22 | +56.37 | −90.38 | −16.79 | 3.35× |
| `ss_mm` | +19.57 | +40.18 | ±37.81 | +21.95 | +97.56 | −51.21 | +24.40 | 3.61× |
| `ff_mm` | +19.57 | −40.87 | ±36.64 | −57.94 | +15.34 | −131.10 | −57.82 | 4.86× |
| `sf_mm` | +19.57 | −87.37 | ±39.63 | −107.43 | −28.16 | **−180.59** | −101.32 | **6.69×** |
| `fs_mm` | +19.57 | +85.34 | ±37.31 | +67.61 | **+142.23** | −5.55 | +69.07 | 5.27× |
| `mc` | +19.57 | −0.38 | ±14.12 | +5.08 | +33.31 | −68.08 | −39.85 | 2.52× |

The other three levels track l0 closely and are all over the band; worst-case
magnitude per level, over the two tabulated supplies (2.97 and 3.3 V):

| level | binding case | worst edge | vs ±27 mV |
|---|---|---|---|
| l0 | `sf_mm`, 2.97 V, lower edge | −180.59 mV | 6.69× |
| l1 | `sf_mm`, 2.97 V, lower edge | −177.53 mV | 6.58× |
| l2 | `sf_mm`, 2.97 V, lower edge | −173.08 mV | 6.41× |
| l3 | `sf_mm`, 2.97 V, lower edge | −168.27 mV | 6.23× |

Two readings worth stating explicitly:

- **At 2.97 and 3.3 V, the largest magnitude is the low edge at `sf_mm`.**
  The process and low-supply terms are both negative. Row 2 also requires
  3.63 V. Extending the level-0 tap slope of +0.222 V/V to that supply adds
  +73.16 mV to the +142.23 mV `fs_mm` upper 3σ edge at 3.3 V. The projected
  trip is 1.728 V + 0.21539 V = **1.94339 V**, above the 1.836 V window
  ceiling. This is an extrapolation, not a measurement (§7): #83's direct
  probe reads +65.57 mV against the extrapolated +73.16 mV, and is itself not
  a committed record. Section 7 gives the extrapolation for all four levels.
- **The +19.6 mV systematic offset currently helps the binding case.** It is
  positive and the binding edge is negative, so removing (d) in isolation makes
  the binding case *worse* (see §8). Any fix aimed at (d) alone must be argued
  against the low-side edge, not the tt offset.

## 6. Residual between the reference tap and the full-detector trip

At tt / 27 °C / 3.3 V, `tb_ref_droop` reads the unloaded DC tap with an ideal
comparator. `tb_threshold_accuracy` records the rail voltage when the external
`live` flag crosses 0.9 V during a downward ramp. The table subtracts the tap
error from the full-detector trip error, both relative to nominal.

| level | reference + ladder (`tb_ref_droop`) | full detector (`tb_threshold_accuracy`) | trip residual |
|---|---|---|---|
| l0 | +0.52 mV | +19.37 mV | +18.85 mV |
| l1 | +0.30 mV | +19.03 mV | +18.73 mV |
| l2 | +0.09 mV | +18.63 mV | +18.54 mV |
| l3 | −0.13 mV | +18.25 mV | +18.38 mV |

The residual can include tap loading, comparator input offset and effects of
the downstream filter and flag logic. Isolating input offset requires probing
the differential input voltage at the comparator output transition. The
mismatch contribution also remains unpartitioned (§7).

For code 00 in the supply-step fixture, the ratio `vth`/`vref` is 0.723436 at
3.3 V and 0.723432 at 2.97 V. The unloaded tap voltage follows the reference
voltage at those two points.

## 7. What no committed record measures

| Unmeasured contribution | Evidence it is absent | Bench that would measure it |
|---|---|---|
| **Temperature**, −40 °C and 125 °C | In the November 14 inventory (`ca44d68`), 16 of the 38 text records under `sim/*/records/` stated a temperature. All 16 reported 27 °C. | `sim/tb_threshold_accuracy` corner grid (#34) and a `sim/tb_threshold_mc` re-run over the temperature axis of the PVT box (#35) |
| **Full-detector static trip and mismatch distributions at 3.63 V** | The committed [level-3 headroom probe](../sim/tb_supply_headroom/records/2026-11-14-tb_supply_headroom-tt-3p63V-probe.txt) tests transient assertion and quiet behaviour at `tt`, 27 °C. The static trip records cover 3.3 V and the mismatch campaign uses 3.3 V only. | `tb_threshold_accuracy` at 3.63 V (#83) and `tb_threshold_mc` at that supply (#35) |
| **Split of mismatch (c) between reference/ladder and comparator input pair** | `tb_threshold_mc` varies `design/detector_top.spice` as a whole; sections are per level/corner and `source_corners` is `[]`, so there is no per-subcircuit attribution | a mismatch MC partitioned by subcircuit (reference/ladder vs `design/comparator.sch` input pair), e.g. per-block `vary` sections in `sim/tb_threshold_mc` |
| **The comparator's supply-dependent input offset** | `tb_ref_droop` uses an ideal comparator. `tb_threshold_accuracy` measures the external flag crossing at 3.3 V, and `tb_supply_headroom` measures transient latency and assertion. | Probe the differential voltage at the comparator inputs at the comparator output transition across the supply corners. A full-detector trip sweep (#83) would separately measure the external flag response. |
| **Monitored-rail coupling through the comparator** | The monitored rail in `tb_ref_droop` drives an ideal comparator with no feedback to the tap. | Monitor the tap during a rail step with the real comparator connected and the detector supply held fixed. |
| **Process/mismatch box at 2.97 and 3.63 V** | The [November 6 Monte Carlo record](../sim/tb_threshold_mc/records/2026-11-06/record.txt) covers 3.3 V only, at 27 °C. | The [request generator](../sim/tb_threshold_mc/gen_requests.py) includes 2.97, 3.30 and 3.63 V. Simulation results at the two outer supplies are still due in #35. |

**The largest trip error may occur at 3.63 V.** Increasing the detector
supply raises the tap voltage, and the `fs_mm` upper edge is already positive
at 3.3 V. The table projects their combined effect by extending the
two-point tap slopes from the fixed-select fixture in §3 to 3.63 V.

| level | (a) @ 3.63 V, extrapolated | `fs_mm` upper edge | vs ±27 mV |
|---|---|---|---|
| l0 | +73.16 mV | +215.39 mV | 7.98× |
| l1 | +71.62 mV | +211.69 mV | 7.84× |
| l2 | +69.33 mV | +206.44 mV | 7.65× |
| l3 | +67.03 mV | +201.10 mV | 7.45× |

**These four rows are an extrapolation from a single measured two-point slope,
not a measurement.** Treat them as a reason to run the bench, nothing more.
#83 reports a direct 3.63 V probe of `vth` (code 00 = 1.79409 V, i.e. +65.57 mV
on the 3.3 V value — slightly sub-linear against the +73.16 mV above), and that
probe reproduces this note's 2.97 V and 3.3 V tap voltages exactly; but it is a
figure in an issue body, **not a committed record**, so it is cited here as
corroboration only. Committing it is #83's acceptance criterion.

## 8. Reduction needed to fit ±27 mV at 3σ

Section 5 projects the worst case in its table at **level l0, `sf_mm`,
detector supply 2.97 V, lower edge −180.59 mV**. The sum combines the
pre-resize detector's −107.43 mV lower 3σ edge at 3.3 V with the −73.16 mV
typical-corner tap shift from the ideal-comparator bench (§3). If that sum
predicts the full-detector edge, then against a −27 mV bound, **153.59 mV
must come out**. The sum omits the comparator's supply-dependent offset and
assumes the 3.3 V mismatch spread also applies at 2.97 V.

At 3.63 V, §7 projects an upper edge of +215.39 mV at l0, or 188.39 mV
above the upper bound. Establishing which corner sets the redesign target
requires full-detector Monte Carlo trip distributions at both 2.97 V and
3.63 V across the required levels, process sections and temperatures (#35).

One contributor eliminated entirely at a time:

| remove entirely | remaining edge | fits ±27 mV? |
|---|---|---|
| (a) supply, −73.16 | −107.43 mV | no, over by 80.43 mV |
| (b) corner, −87.37 | −93.22 mV | no, over by 66.22 mV |
| (c) mismatch, ±39.63 | −140.95 mV | no, over by 113.95 mV |
| (d) systematic, +19.57 | **−200.16 mV** | no — **worse by 19.57 mV** |

The (a) row's remaining edge is unchanged by the §3 correction: deleting the
whole term also deletes the reference-and-ladder tt offset the old figure
wrongly carried, so −107.43 mV / 80.43 mV hold before and after.

And at the worst *upper* edge (l0, `fs_mm`, 3.3 V, **+142.23 mV**, 115.23 mV to
remove):

| remove entirely | remaining edge | fits ±27 mV? |
|---|---|---|
| (b) corner, +85.34 | +56.88 mV | no, over by 29.88 mV |
| (c) mismatch, ±37.31 | +104.92 mV | no, over by 77.92 mV |
| (d) systematic, +19.57 | +122.65 mV | no, over by 95.65 mV |

**No single contributor can be eliminated to meet the row, at either edge.** A
uniform scaling of all terms needs `k = 27 / 180.59 = 0.150` — **every
contributor cut by 85 %** (`k = 27 / 142.23 = 0.190`, an 81 % cut, for the upper
edge alone).

There is also a floor below which no amount of work on (a) and (b) helps.
Suppose the reference were made perfectly supply-independent and the design
perfectly process-independent, so `(a) = (b) = 0`. What remains at tt is
`(d) + (c) = +19.57 ± 36.79 mV`, i.e. a −17.22 … +56.37 mV band — still
**2.09×** the row. Stronger still: **the mismatch term alone busts the row.**
`(c)` at `tt_mm`/l0 is ±36.79 mV against a ±27 mV bound — **1.36× over with
every other contributor set to zero.** Any route to row 5 untrimmed must shrink
device mismatch by at least 27 %; no combination of supply, process and
systematic fixes can substitute for it.

**That is the conclusion of this note.** It reports the gap; it does not close
it. Row 5's ±27 mV, its 3σ form, N ≥ 300, and its untrimmed status are ratified
(row 5, DR-002) and are not relaxed here. The consequences — a trim (which
DR-002 §3 says needs a superseding decision record), a reference topology with a
supply-rejection term (#83 decides, #90 implements), a larger comparator input
pair, or an operator decision to move the band — belong in a decision record or
in those issues.

## 9. Reading the record's two validity flags correctly

The November 6 record reports separate checks on sample count, yield precision
and negative-control detection.

- **`sample_size=insufficient` (14 of 24 sections) is not a DR-002 shortfall.**
  DR-002 §1 requires N ≥ 300 per corner, and the sibling `klt-yield.json`'s
  `converged_n` reads `verdict: sufficient` (300 / 300) in **all 24** sections.
  The
  `insufficient` flag is klt's *yield-confidence-interval tightness* check
  against a requested `target_ci_halfwidth: 0.01`. In the 14 flagged sections
  N = 300 resolves the yield *fraction* only to `observed_ci_halfwidth`
  0.0134–0.0532, and `required_n` to tighten that runs 381–8016 (e.g.
  `vtrip_l0_tt_mm`: ±0.0528 observed, `required_n: 7910`). The campaign is
  adequately sampled for the 3σ bound DR-002 grades; it is under-sampled only
  for a tight *yield-fraction* estimate, which row 5 does not ask for.
- **Historical yield comparison.** At each level the November 6 run used
  that level's shortened-XR2 `tt_mm` mismatch control for all six baseline
  sections. The `ss_mm`, `sf_mm` and `fs_mm` baselines already had yields
  of 0.000–0.013 against control yields of 0.033–0.057. All twelve comparisons
  reported `neg_control=not_detected`. The twelve `tt_mm`, `ff_mm` and `mc`
  comparisons reported yield degradation. The record gives no paired
  lower confidence bound for the trip shift, so all 24 groups lack control
  credit. To qualify a group, #35 needs a paired control from the same level,
  supply, temperature, process section and variation mode. The control must
  fail the claimed 3σ grade and clear the paired-shift threshold in the
  [DR-004 grading rule](../spec/decision-records/DR-004-ngspice-toolchain-pin.md#row-5-negative-control-grade).

All 24 sections also read `normality.verdict: consistent` (Anderson–Darling),
which is what makes quoting a 3σ bound from `sd` legitimate at all.

One wording note for anyone citing the record: it carries **one**
`klt yield status: fail` header line plus **24** per-section lines reading
`status=fail`. `grep -c 'klt yield status'` returns 1, not 24; quote the
per-section `status=fail` when citing "all 24 sections". `klt-yield.json`
confirms `measurement_count: 24`, `sample_count: 7200` (24 × 300).

## 10. Related work

- **#35** — runs the row 5 campaign; parked on a row-5 design/spec decision. This
  note is the numeric input that decision needs. #35 stays parked; nothing here
  changes that.
- **#34** — the corner grid that would add the temperature axis of §7.
- **#83** — the 3.63 V supply corner and the decision on whether a reference
  "generated from the detector supply" can meet row 5 untrimmed. §3 and §7 are
  its direct inputs.
- **#77 / PR #84** — revises the comparator and regenerates
  `design/detector_top.spice`. Re-evaluate the full-detector systematic trip
  error (d) against the revised netlist.
- **#167** — the input-pair sizing this note's conclusion calls for. Widening
  comparator `M3`/`M4` from 4 to 16 um at L = 0.5 um cut the code-00 mismatch
  σ at `tt_mm`, 27 °C, 3.3 V from 11.784 to 8.237 mV (−30.1 %, SIMULATED on
  the batch fleet, seed 20261105, 300 draws), clearing the 27 % floor of §8
  at that one corner. The ladder was left alone: it carries 3.6 % of the trip
  variance. Record: `sim/tb_threshold_mc/records/2026-12-23-sizing/README.md`.
  The tables above still derive from the 2026-11-06 record and are unchanged.

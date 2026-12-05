# DR-003: detector area — closing the row 12 deferral with the layout-derived figure

- **Status**: **proposed** — becomes ratified when the operator merges the PR carrying it
  (the ratify-by-merge path of DR-001).
- **Date**: 2026-12-02
- **Author**: Builder agent, per #214 (part of #30, the layout epic).
- **Closes**: the deferral that [DR-001](DR-001-target-spec-ratification.md) records for
  `spec/target-spec.md` row 12 (Area). **No number is changed and no bound is set.**

## Context

Row 12 of the ratified table reads, in full: Area — fallback *not specified here*, target
*not specified here*, binding conditions **"Deferred: no number until a floorplan exists;
DR-001 records the deferral"**. DR-001's *Open questions* section repeats it: "**Area.**
Deferred: no number until a floorplan exists. Not silently dropped; it is a row with the
deferral recorded."

The floorplan now exists. `layout/detector_top.gds` assembles the four per-block layouts
that #210–#213 verified, places them in two rows, and routes the three inter-block signals
and the two supplies; its curated-deck DRC is `clean` and its LVS `match` against
`design/detector_top.spice` (#214). That is the event the deferral was waiting for, so this
record supplies the number.

## Decision

Row 12 records the axis-aligned bounding rectangle of the layout before parasitic
extraction. Its width times height includes the space between blocks and the outer routes.

| Quantity | Layout measurement |
| --- | --- |
| Definition | DR-003 v1. Measure recursive geometry in `detector_top` on all layers and datatypes, including markers. Exclude text. Use integer DBU (0.001 µm). |
| Bounding box (µm) | x 1.350 … 196.440, y 0.000 … 144.570 |
| Width × height | 195.09 µm × 144.57 µm |
| **Row 12 bounding-box area** | **28,204.16 µm²** |
| Drawn area, summed over instances and layers (`total.area_um2`) | 32,676.14 µm² |
| Drawn area, merged within each layer (`total.merged_area_um2`) | 32,146.43 µm² |
| Drawn area / bounding-box area (`total.density`) | 1.159 |
| Stream SHA-256 (`layout/detector_top.gds`) | `db4e5437b3cb501a601d64083af23930eadee439f7dc6a31f949e2c519cda900` |

The bounding box corresponds to `bbox_um` in `layout/detector_top/stats.report.json`.
The drawn-area readings sum the physical area of each shape at each placement.
The raw sum counts overlaps even on the same layer. The merged sum unions shapes
on each layer first. Both add overlapping layers separately, so both can exceed
the area of the bounding rectangle.

**Placement clearance.** The left edge is a met3 route, the right edge is the
resistor implant marker (urpm), and the upper edge is the high-voltage marker
(hvi). The nwell ends 0.40 µm inside that upper edge. The rectangle gives a
lower bound for integration. The integrator must determine legal spacing to
adjacent geometry, guard rings and keepouts, then verify the placed assembly.
A comparison with another detector would require a macro footprint measured
with the same boundary and clearance conventions.
The curated DRC deck models only one hvi-dependent rule. The native
`sky130A_mr.drc` deck (SHA-256
`caf4a6b08cb12f78d6bb2d120737424c786b3bae8d6489234b9b269e91107bfc`)
reports zero markers on this stream with status `coverage_unknown`. The
report ran on standalone KLayout 0.30.12 and records `klayout_version_mismatch`
against the 0.30.13 that built the stream. It also warns
`deck_globals_not_supplied` (`seal`, `thr`), which is benign here: an unsupplied
`$seal` falls to `SEAL = true` and `$thr` only sets the thread count.
Issue #280 cleared its previous capacitor-spacing marker in `glitch_filter`.
[Curated DRC](../../layout/detector_top/drc.report.json) · [Native DRC](../../layout/detector_top/drc.native.report.json)

The compose report gives the following placed block footprints.
[Placement report](../../layout/detector_top/compose.report.json)

| Block | Footprint (µm) | Bounding-box area (µm²) |
| --- | --- | ---: |
| `threshold_ref` (#212) | 114.21 × 51.59 | 5,892.09 |
| `glitch_filter` (#210) | 44.745 × 16.435 | 735.38 |
| `comparator` (#213) | 47.76 × 72.04 | 3,440.63 |
| `flag_logic` (#211) | 141.68 × 89.97 | 12,746.95 |
| Sum of the four footprints | | 22,815.06 |

The final rectangle exceeds the sum of those four footprints by 5,389.10 µm².
Of this difference, 383.11 µm² lies west of the compose placement extent
(x = 4 µm) because routing reaches x = 1.35 µm. The difference includes
space inside the placement and beside those routes.

For an efficiency comparison on the same stream, `klt economy` unions drawn
shapes across layers in plan view. It reports 32.1% utilization and 67.9%
whitespace. Its grid identifies a 24.095 µm sparsely covered band along the
bottom. Row 12 uses the whole bounding rectangle, including that band.
[Economy report](../../layout/detector_top/economy.report.json)

## What this record does not do

- **It sets no pass/fail area bound.** Row 12's fallback and target cells stay *not
  specified here*. An area budget would be a new decision with its own rationale (consumer,
  cost target), and this record does not pre-judge it. The figure is a datum, not a limit.
- **It edits no spec row.** `spec/target-spec.md` row 12 keeps its ratified text; per
  `spec/README.md`, "a ratified row is never edited to match a result". This record is
  where the figure lives, and it supersedes only the deferral note, not the row.
- **It relaxes nothing.** No fallback, target or stretch value anywhere moves.
- **It makes no claim about the area being good.** The assembly is the first floorplan, not
  an optimised one: `flag_logic` alone is 45 % of the bounding box because its two poly
  resistors are 1800 µm of 1.41 µm poly (`layout/flag_logic/README.md`), the comparator
  carries a 600 µm bias resistor, and the threshold reference a 367 µm resistor ladder.

## Reproduction and provenance

Run `python3 -I layout/detector_top/measure_area.py --check` with the KLayout
Python module installed. It remeasures the committed stream, compares the
statistics to the report and checks the definition, displayed values and SHA-256
in the table above. CI runs this test after installing its pinned klt package.

The producer was klt `0.9.3.dev7177+g8ee58cfe8783` with KLayout Python
`0.30.13`. The assembly used open_pdks `f6eeac7d` (sky130A). The geometry
digest in the stats report is `sha256:ae7eb8c5c478c55bad6b501db207faf4de9e53782773b564bb71d4b6ba986a1b`.
T1 item 2 records the build command and the byte hash from an independent
regeneration. A future floorplan supersedes this record with a new decision.
[Stats report](../../layout/detector_top/stats.report.json) · [Item 2 evidence](../../evidence/item2.json)

The stats report lacks its own input-hash and tool-version envelope. The area
check binds its measurements to the cited GDS. The upstream report includes a
single-rectangle reproducer. [klayout-tools#8844](https://github.com/2AMLogic/klayout-tools/issues/8844)

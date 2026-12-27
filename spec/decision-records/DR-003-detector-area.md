# DR-003: detector area — closing the row 12 deferral with the layout-derived figure

- **Status**: **proposed** — becomes ratified when the operator merges the PR carrying it
  (the ratify-by-merge path of DR-001).
- **Date**: 2026-12-02
- **Author**: Builder agent, per #214 (part of #30, the layout epic).
- **Closes**: the deferral that [DR-001](DR-001-target-spec-ratification.md) records for
  `spec/target-spec.md` row 12 (Area). **No number is changed and no bound is set.**
- **Revised**: 2026-12-27, re-measured on the stream that redraws `flag_logic` for the
  compensated flag output dividers (#368); previously 2026-12-24 on the stream that
  redraws the comparator input pair at W=16 (#344). The decision is unchanged; see
  [Revisions](#revisions).

## Context

Row 12 of the ratified table reads, in full: Area — fallback *not specified here*, target
*not specified here*, binding conditions **"Deferred: no number until a floorplan exists;
DR-001 records the deferral"**. DR-001's *Open questions* section repeats it: "**Area.**
Deferred: no number until a floorplan exists. Not silently dropped; it is a row with the
deferral recorded."

The floorplan now exists. `layout/detector_top.gds` assembles the four per-block layouts
that #210–#213 verified, with `flag_logic` redrawn for the compensated dividers in #368, places them in two rows, and routes the three inter-block signals
and the two supplies; its curated-deck DRC is `clean` and its LVS `match` against
`design/detector_top.spice` (#214). That is the event the deferral was waiting for, so this
record supplies the number.

## Decision

Row 12 records the axis-aligned bounding rectangle of the layout before parasitic
extraction. Its width times height includes the space between blocks and the outer routes.

| Quantity | Layout measurement |
| --- | --- |
| Definition | DR-003 v1. Measure recursive geometry in `detector_top` on all layers and datatypes, including markers. Exclude text. Use integer DBU (0.001 µm). |
| Bounding box (µm) | x 1.350 … 171.230, y 0.000 … 156.540 |
| Width × height | 169.88 µm × 156.54 µm |
| **Row 12 bounding-box area** | **26,593.02 µm²** |
| Drawn area, summed over instances and layers (`total.area_um2`) | 30,818.16 µm² |
| Drawn area, merged within each layer (`total.merged_area_um2`) | 30,254.96 µm² |
| Drawn area / bounding-box area (`total.density`) | 1.159 |
| Stream SHA-256 (`layout/detector_top.gds`) | `f07a4a9f2c20cdf463cf517aaffc45d9b653990d15d8f079ce502b25c5ef84ce` |

The bounding box corresponds to `bbox_um` in `layout/detector_top/stats.report.json`.
The drawn-area readings sum the physical area of each shape at each placement.
The raw sum counts overlaps even on the same layer. The merged sum unions shapes
on each layer first. Both add overlapping layers separately, so both can exceed
the area of the bounding rectangle.

**Placement clearance.** The left edge is a met3 route, the right edge is the
met3 enclosure of the rightmost MIM capacitor units in `flag_logic`, and the upper
edge is the comparator's bias resistor in three implant markers (urpm, psdm and
nsdm). The highest high-voltage marker (hvi) ends 7.06 µm inside that upper
edge, and the highest nwell ends 7.46 µm inside it. The rectangle gives a
lower bound for integration. The integrator must determine legal spacing to
adjacent geometry, guard rings and keepouts, then verify the placed assembly.
A comparison with another detector would require a macro footprint measured
with the same boundary and clearance conventions.
The curated DRC deck models only one hvi-dependent rule. The native
`sky130A_mr.drc` deck (SHA-256
`caf4a6b08cb12f78d6bb2d120737424c786b3bae8d6489234b9b269e91107bfc`)
reports zero markers on this stream with status `coverage_unknown`. The
report was re-run on the revised stream with standalone KLayout 0.30.12 and
records `klayout_version_mismatch` against the 0.30.13 that built the stream.
It also warns `deck_globals_not_supplied` (`seal`, `thr`), which is benign
here: an unsupplied `$seal` falls to `SEAL = true` and `$thr` only sets the
thread count.
Issue #280 cleared its previous capacitor-spacing marker in `glitch_filter`.
[Curated DRC](../../layout/detector_top/drc.report.json) · [Native DRC](../../layout/detector_top/drc.native.report.json)

The compose report gives the following placed block footprints.
[Placement report](../../layout/detector_top/compose.report.json)

| Block | Footprint (µm) | Bounding-box area (µm²) |
| --- | --- | ---: |
| `threshold_ref` (#212) | 114.21 × 51.59 | 5,892.09 |
| `glitch_filter` (#210) | 44.745 × 16.435 | 735.38 |
| `comparator` (#213) | 47.76 × 84.04 | 4,013.75 |
| `flag_logic` (#211, #368) | 116.47 × 94.89 | 11,051.26 |
| Sum of the four footprints | | 21,692.48 |
| Bounding-box area less placed footprints | | 4,900.53 |

The sum and difference use the unrounded dimensions. The difference includes
space inside the placement and beside the routes. Of that area, 414.83 µm² lies
west of the compose placement extent (x = 4 µm) because routing reaches x = 1.35 µm.

For an efficiency comparison on the same stream, `klt economy` unions drawn
shapes across layers in plan view. It reports 40.0% utilization and 60.0%
whitespace, and its dead-margin walk finds no band: all four margins measure
0 µm. Row 12 uses the whole bounding rectangle.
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
  an optimised one: `flag_logic` alone is 42 % of the bounding box because its eight MIM
  capacitor units run four columns along its top row and its four poly resistors are
  406 µm of straight 1.41 µm poly, stacked below its ground rail, (`layout/flag_logic/README.md`), the comparator carries a
  600 µm bias resistor, and the threshold reference a 367 µm resistor ladder.

## Reproduction and provenance

Run `python3 -I layout/detector_top/measure_area.py --check` with the KLayout
Python module installed. It remeasures the committed stream, compares the
statistics to the report and checks the definition, displayed values and SHA-256
in the measurement table. It also checks the footprint sum and difference, plan-view
percentages and assembly README route lengths against the compose and economy reports.
CI runs this test after installing its pinned klt package.

The producer was klt `0.9.3.dev7177+g8ee58cfe8783` with KLayout Python
`0.30.13`. The assembly used open_pdks `f6eeac7d` (sky130A). The geometry
digest in the stats report is `sha256:5f02bfcd4dd91917b4fa841546693f534a5db2a91ff613b50a49ca6b37a841ab`.
T1 item 2 records the build command and the byte hash from an independent
regeneration. A future floorplan supersedes this record with a new decision.
[Stats report](../../layout/detector_top/stats.report.json) · [Item 2 evidence](../../evidence/item2.json)

The stats report lacks its own input-hash and tool-version envelope. The area
check binds its measurements to the cited GDS. The upstream report includes a
single-rectangle reproducer. [klayout-tools#8844](https://github.com/2AMLogic/klayout-tools/issues/8844)

## Revisions

- **2026-12-24 (#344).** Re-measured after `layout/comparator` redrew its input
  pair `XM3`/`XM4` at W=16, the width `design/comparator.spice` has carried since
  #167. The block grew from 47.76 × 72.04 µm to 47.76 × 84.04 µm. The placement
  of all four blocks is unchanged; only the assembly's comparator-side routing
  waypoints moved, with the block's pins. The bounding box grew in height from
  144.57 µm to 156.54 µm, so the row 12 figure moved from 28,204.16 µm² to
  30,539.39 µm² (+8.3 %), and the upper edge changed from the `flag_logic` hvi
  marker to the comparator's resistor implants. The definition, the boundary
  conventions and the absence of a bound are unchanged.
- **2026-12-27 (#368).** Re-measured after `layout/flag_logic` was redrawn for the
  compensated flag output dividers #370 merged (four 100/103 µm poly resistors and
  four two-unit MIM capacitors replace the diode-string limiter's 1800 µm of poly and
  its one 14 µm capacitor, and the two output drivers doubled to W=48). The block
  changed from 141.68 × 89.97 µm to 116.47 × 94.89 µm. The placement of all four blocks
  is unchanged; the three `flag_logic` pin positions and the waypoints that name them
  moved with the block's new channel. The four resistors are drawn straight below the
  block's ground rail so that KLayout and Magic both extract the schematic length. The bounding box narrowed from 195.09 µm to
  169.88 µm, so the row 12 figure moved from 30,539.39 µm² to 26,593.02 µm² (−12.9 %),
  and the right edge changed from the `flag_logic` resistor implant marker to its
  rightmost MIM capacitor plate. The definition, the boundary conventions and the
  absence of a bound are unchanged.

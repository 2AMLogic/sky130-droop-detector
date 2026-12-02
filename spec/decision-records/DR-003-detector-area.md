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

Record the **layout-derived bounding-box area** of `detector_top` as the row 12 figure.
Every value below is **extracted** from the committed stream with `klt stats
--geometry-digest` (`layout/detector_top/stats.report.json`), not simulated or measured:

| Quantity | Value | Source |
| --- | --- | --- |
| Top-cell bounding box | x 1.35 … 196.44 µm, y 0 … 144.57 µm | `klt stats` on `layout/detector_top.gds` |
| Width × height | **195.09 µm × 144.57 µm** | same |
| Area (width × height) | **28,204.16 µm²** (0.0282 mm²) | same, multiplied |
| Artifact | `layout/detector_top.gds`, SHA-256 `2c5b9f21e1298f3da286cf2686702dda7d3770ec17b2ff90223353e12540d7f1` | `git`/`sha256sum`; pinned by T1 item 2 (`evidence/item2.json`) |
| Geometry digest | `sha256:b784a6642b4768a0724699d64a09a2055dcf227cae3d8115acd742d057b3bf2b` | `klt stats --geometry-digest` |
| Toolchain | klt `0.9.3.dev6991+g417c8a5bc30f`, KLayout `0.30.13`, open_pdks `f6eeac7d` (`sky130A`) | `provenance` of `layout/detector_top/drc.report.json` |

The figure is the top cell's bounding box, which is what a floorplan consumes. It is not
silicon area: it contains the inter-block routing channels and the margin the two routes
that pass outside the block footprints need. For reference, also extracted
(`layout/detector_top/compose.report.json`, placed footprints):

| Block | Footprint (µm) | Bounding-box area (µm²) |
| --- | --- | ---: |
| `threshold_ref` (#210) | 114.21 × 51.59 | 5,892.09 |
| `glitch_filter` (#210) | 44.745 × 16.435 | 735.38 |
| `comparator` (#213) | 47.76 × 72.04 | 3,440.63 |
| `flag_logic` (#211) | 141.68 × 89.97 | 12,746.95 |
| Sum of the four footprints | | 22,815.06 |
| `detector_top` bounding box | 195.09 × 144.57 | 28,204.16 |
| Channels and margin | | 5,389.10 (19.1 %) |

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

## Consequences

- Row 12's deferral is closed: a figure exists, with its artifact path, hash and toolchain
  cited, and the committed `klt stats` output re-derives it.
- T1 item 2 (Layout) is attested against the same stream (`evidence/item2.json`, #214), so
  the area figure and the layout attestation cannot drift apart without failing the
  signoff grader.
- If the assembly is re-floorplanned, this record is superseded by a new one; it is not
  edited. The committed `layout/detector_top/stats.report.json` is the evidence of record
  for this figure.

## Status notes

No `klayout-tools` gap was met while measuring (documents and `klt stats` only). The
composition gap met while producing the artifact is filed as
[2AMLogic/klayout-tools#8716](https://github.com/2AMLogic/klayout-tools/issues/8716) and
linked from `layout/README.md`.

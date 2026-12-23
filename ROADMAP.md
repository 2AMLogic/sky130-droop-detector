# Roadmap

A fast supply-droop detector on SkyWater sky130, the companion to `sky130-ldo`.
This file is the project's direction, kept by hand: what comes later and what
is not planned. It does not track status.

## Where to read status

Status lives in three sources, each kept current on its own:

- **Which T1 items are met**: the
  [signoff manifest](manifests/sky130-droop-detector.signoff.json), the
  `klt signoff` verdict of record. CI re-derives it from the block manifest
  and byte-compares on every change.
- **What is being worked on**: [`WORK_PLAN.md`](WORK_PLAN.md), the
  Guide-generated backlog snapshot; it may lag live labels until its next
  docs PR merges.
- **The gap to T1**: [issue #3](https://github.com/2AMLogic/sky130-droop-detector/issues/3),
  the T1 tracker.

## Later

- **Adopt `sky130-comparator` or record why not** (`reuse.lock.json`,
  `status: evaluate`). Question first: is it simulation-validated, and does a
  1.8 V core-device stage fit the 3.3 V domain (DR-001 (c))?
- **Row 12, area.** Deferred by DR-001 until a floorplan exists.
- **Tool pin.** CI grades with klt 0.8.0; recent records used 0.9.x development
  clients. Question first: which release carries what the benches rely on?
- **Item 8 report (#37)** after items 5 to 7; stretch rows after the targets.

## Not planned

- A regulator (`sky130-ldo`) or a power-on reset (`sky130-temp-por`).
- A trimmed threshold, a different detector supply, or an external reference
  pin: each needs a superseding decision record first. No ratified row is
  relaxed to make a result pass.

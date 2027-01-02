# spec

- [`target-spec.md`](target-spec.md) — the target specification (every row:
  target, fallback, stretch, binding conditions, planned testbench) and the
  `sky130-ldo` interface rows it binds to.
- [`decision-records/`](decision-records/) — append-only decision records.
  [`DR-001`](decision-records/DR-001-target-spec-ratification.md) ratifies
  the table. [`DR-002`](decision-records/DR-002-threshold-accuracy-statistical-form.md)
  records the statistical form of row 5. [`DR-003`](decision-records/DR-003-detector-area.md) closes the
  row 12 (Area) deferral with the layout-derived bounding-box figure.
  [`DR-005`](decision-records/DR-005-sky130-comparator-reuse.md) declines
  reuse of `sky130-comparator`.
  [`DR-006`](decision-records/DR-006-flag-output-level-limiter.md) replaces the flag
  outputs' threshold-voltage limiter with independent compensated dividers (#366).
  [`DR-007`](decision-records/DR-007-threshold-reference-supply-sensitivity.md) adopts a
  supply-compensated threshold reference, and
  [`DR-008`](decision-records/DR-008-threshold-reference-output-branch.md) amends its output
  branch to an npn stack with a series resistor, resizes the ladder and comparator
  and adds four MIM capacitors (12 plates) to the reference (#90).
  The r7 circuit latched false flags on supply recovery, including after a
  0.33 V sag at ff and fs, 125 °C. The revised r9 capacitors keep those
  [simulated cases](decision-records/DR-008-threshold-reference-output-branch.md#supply-recovery)
  quiet. The recovery waveform and wider coverage remain open under #402.
  The longer comparator pull-down reduces idle current but misses the row 6
  latency target at ss, 125 °C. Full PVT and mismatch coverage remains open.

Spec changes go through a new decision record; a ratified row is never
edited to match a result.

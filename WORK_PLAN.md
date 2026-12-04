# Work Plan

The Guide generates the backlog snapshot below from GitHub labels. See
[ROADMAP.md](ROADMAP.md) for project direction.

<!-- guide:plan-body:start -->
_Generated: 2026-12-04T07:09:29Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#278**: docs: cite #212 for threshold_ref in the DR-003 footprint table *(held: champion ratification hold)*
- **#282**: chore(loom): resync installed Loom to v0.20.86 *(held: champion merge-risk hold)*

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#83**: Threshold reference drifts into the LDO ±2% window at a 3.63 V detector supply, so the detector flags continuously at a nominal rail

## Important

`loom:important`; taken before unlabelled work.

- **#31**: T1 item 3 (DRC clean): klt drc on the detector GDS with coverage disclosed
- **#35**: T1 item 6 (Monte Carlo): tb_threshold_mc klt yield campaign on threshold accuracy (row 5) *(held)*
- **#87**: sim/toolchain.json pins ngspice 46 but the host runs 47p1, and four benches' numbers move
- **#90**: Compensate the threshold reference's supply term so code 00 stays below the 1.764 V window edge at 3.63 V *(held)*
- **#166**: Row 5 design revision: cut mismatch ≥27%, reduce corner spread, add supply compensation (fix the design, not the spec) *(held)*
- **#167**: Reduce trip-point mismatch through ladder and comparator input-pair sizing *(held)*
- **#168**: Measure and reduce the systematic sf/fs trip-point spread *(held)*
- **#177**: Collect the code-00 baseline and input-pair trial on a batch submit host *(held)*
- **#280**: glitch_filter layout: clear the native-deck capm.2b_a (met3 bottom plate to met3 spacing) marker

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

- **#31**: T1 item 3 (DRC clean): klt drc on the detector GDS with coverage disclosed
- **#280**: glitch_filter layout: clear the native-deck capm.2b_a (met3 bottom plate to met3 spacing) marker
- **#285**: Share the GDS port-label rewrite between the two layout refiners

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

- **#83**: Threshold reference drifts into the LDO ±2% window at a 3.63 V detector supply, so the detector flags continuously at a nominal rail — open PR #93 (held)
- **#87**: sim/toolchain.json pins ngspice 46 but the host runs 47p1, and four benches' numbers move — open PR #98 (approved)

## In Progress

Issues currently being built (`loom:building`).

- **#256**: DR-003 cites #210 for threshold_ref, and spec/README.md's record index still omits DR-002

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#98**: spec: re-anchor the local ngspice pin to 47 and document its simulation evidence — closes #87
- **#192**: chore(loom): resync to 0.20.44 and land the pricing.json rate card
- **#278**: docs: cite #212 for threshold_ref in the DR-003 footprint table — closes #256 *(held: champion ratification hold)*
- **#282**: chore(loom): resync installed Loom to v0.20.86 *(held: champion merge-risk hold)*

## Proposed

Issues carrying `loom:curated`.

- **#31**: T1 item 3 (DRC clean): klt drc on the detector GDS with coverage disclosed *(curated)*
- **#35**: T1 item 6 (Monte Carlo): tb_threshold_mc klt yield campaign on threshold accuracy (row 5) *(curated)* *(held)*
- **#83**: Threshold reference drifts into the LDO ±2% window at a 3.63 V detector supply, so the detector flags continuously at a nominal rail *(curated)*
- **#87**: sim/toolchain.json pins ngspice 46 but the host runs 47p1, and four benches' numbers move *(curated)*
- **#167**: Reduce trip-point mismatch through ladder and comparator input-pair sizing *(curated)* *(held)*
- **#168**: Measure and reduce the systematic sf/fs trip-point spread *(curated)* *(held)*
- **#256**: DR-003 cites #210 for threshold_ref, and spec/README.md's record index still omits DR-002 *(curated)*
- **#272**: Re-attest the item 9 cold start with the ngspice 47 pin *(curated)* *(held)*
- **#280**: glitch_filter layout: clear the native-deck capm.2b_a (met3 bottom plate to met3 spacing) marker *(curated)*

## Proposed (Architect / Hermit)

- **#163**: Remove ROADMAP.md status sections: a stale hand-kept copy of the signoff manifest and work plan *(hermit)* *(held)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 2 |
| Very important | 1 |
| Important | 9 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 3 |
| In Progress (`loom:building`) | 1 |
| Held, no other bucket | 10 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 4 |
| Curated | 9 |
| Architect / Hermit proposals | 1 |
| Active epics | 0 |
<!-- guide:plan-body:end -->

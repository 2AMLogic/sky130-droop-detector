# Work Plan

Roadmap generated from GitHub label state by the Guide triage role. Only the
region between the markers is machine-generated and overwritten each time.

<!-- guide:plan-body:start -->
_Generated: 2026-12-02T08:53:18Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#217**: chore(loom): resync installed Loom to v0.20.70 *(held: champion merge-risk hold)*

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#83**: Threshold reference drifts into the LDO ±2% window at a 3.63 V detector supply, so the detector flags continuously at a nominal rail

## Important

`loom:important`; taken before unlabelled work.

- **#30**: T1 item 2 (layout): generated detector layout with area recorded *(held)*
- **#35**: T1 item 6 (Monte Carlo): tb_threshold_mc klt yield campaign on threshold accuracy (row 5) *(held)*
- **#87**: sim/toolchain.json pins ngspice 46 but the host runs 47p1, and four benches' numbers move
- **#90**: Compensate the threshold reference's supply term so code 00 stays below the 1.764 V window edge at 3.63 V *(held)*
- **#166**: Row 5 design revision: cut mismatch ≥27%, reduce corner spread, add supply compensation (fix the design, not the spec) *(held)*
- **#167**: Reduce trip-point mismatch through ladder and comparator input-pair sizing *(held)*
- **#168**: Measure and reduce the systematic sf/fs trip-point spread *(held)*
- **#177**: Collect the code-00 baseline and input-pair trial on a batch submit host *(held)*
- **#210**: Layout 1/5 (glitch_filter): re-probe layout-plan execute and commit DRC/LVS-clean GDS
- **#211**: Layout 2/5 (flag_logic): commit DRC/LVS-clean flag_logic GDS
- **#212**: Layout 3/5 (threshold_ref): commit DRC/LVS-clean reference, matched tap ladder and mux GDS

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

- **#212**: Layout 3/5 (threshold_ref): commit DRC/LVS-clean reference, matched tap ladder and mux GDS

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

- **#83**: Threshold reference drifts into the LDO ±2% window at a 3.63 V detector supply, so the detector flags continuously at a nominal rail — open PR #93 (held)
- **#87**: sim/toolchain.json pins ngspice 46 but the host runs 47p1, and four benches' numbers move — open PR #98 (approved)

## In Progress

Issues currently being built (`loom:building`).

- **#210**: Layout 1/5 (glitch_filter): re-probe layout-plan execute and commit DRC/LVS-clean GDS
- **#211**: Layout 2/5 (flag_logic): commit DRC/LVS-clean flag_logic GDS
- **#219**: Remove the duplicate trip-point key list in tb_ref_droop

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

- **#216**: feat(layout): DRC/LVS-clean flag_logic block layout
- **#220**: feat: add klt-generated glitch_filter layout with DRC/LVS evidence

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#98**: spec: re-anchor the local ngspice pin to 47 and document its simulation evidence — closes #87
- **#192**: chore(loom): resync to 0.20.44 and land the pricing.json rate card
- **#217**: chore(loom): resync installed Loom to v0.20.70 *(held: champion merge-risk hold)*

## Proposed

Issues carrying `loom:curated`.

- **#35**: T1 item 6 (Monte Carlo): tb_threshold_mc klt yield campaign on threshold accuracy (row 5) *(curated)* *(held)*
- **#83**: Threshold reference drifts into the LDO ±2% window at a 3.63 V detector supply, so the detector flags continuously at a nominal rail *(curated)*
- **#87**: sim/toolchain.json pins ngspice 46 but the host runs 47p1, and four benches' numbers move *(curated)*
- **#167**: Reduce trip-point mismatch through ladder and comparator input-pair sizing *(curated)* *(held)*
- **#168**: Measure and reduce the systematic sf/fs trip-point spread *(curated)* *(held)*
- **#210**: Layout 1/5 (glitch_filter): re-probe layout-plan execute and commit DRC/LVS-clean GDS *(curated)*
- **#211**: Layout 2/5 (flag_logic): commit DRC/LVS-clean flag_logic GDS *(curated)*
- **#212**: Layout 3/5 (threshold_ref): commit DRC/LVS-clean reference, matched tap ladder and mux GDS *(curated)*

## Proposed (Architect / Hermit)

- **#163**: Remove ROADMAP.md status sections: a stale hand-kept copy of the signoff manifest and work plan *(hermit)* *(held)*
- **#221**: Remove hand-rolled result check in tb_flag_logic: use require_results from ngspice_run.sh *(hermit)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 1 |
| Very important | 1 |
| Important | 11 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 1 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 9 |
| PRs awaiting review | 2 |
| Approved PRs awaiting merge | 3 |
| Curated | 8 |
| Architect / Hermit proposals | 2 |
| Active epics | 0 |
<!-- guide:plan-body:end -->

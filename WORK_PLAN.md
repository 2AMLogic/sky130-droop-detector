# Work Plan

The Guide generates the backlog snapshot below from GitHub labels. See
[ROADMAP.md](ROADMAP.md) for project direction.

<!-- guide:plan-body:start -->
_Generated: 2026-12-30T00:14:16Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#90**: Compensate the threshold reference's supply term so code 00 stays below the 1.764 V window edge at 3.63 V *(held)*

## Important

`loom:important`; taken before unlabelled work.

- **#34**: T1 item 5 (corner verification): klt sim over the PVT corner box for rows 2-11 *(held)*
- **#35**: T1 item 6 (Monte Carlo): tb_threshold_mc klt yield campaign on threshold accuracy (row 5) *(held)*
- **#36**: T1 item 7 (post-layout): klt pex re-run of rows 5-8 *(held)*
- **#166**: Row 5 design revision: cut mismatch ≥27%, reduce corner spread, add supply compensation (fix the design, not the spec) *(held)*
- **#168**: Measure and reduce the systematic sf/fs trip-point spread *(held)*
- **#272**: Re-attest the item 9 cold start with the ngspice 47 pin *(held)*

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

_None._

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides), and PRs marked `*(draft: not queued)*` are drafts the Champion queue skips.

_None._

## Proposed

Issues carrying `loom:curated`.

- **#34**: T1 item 5 (corner verification): klt sim over the PVT corner box for rows 2-11 *(curated)* *(held)*
- **#35**: T1 item 6 (Monte Carlo): tb_threshold_mc klt yield campaign on threshold accuracy (row 5) *(curated)* *(held)*
- **#90**: Compensate the threshold reference's supply term so code 00 stays below the 1.764 V window edge at 3.63 V *(curated)* *(held)*
- **#228**: Re-attest the filter sweep fix on a batch submit host *(curated)* *(held)*
- **#272**: Re-attest the item 9 cold start with the ngspice 47 pin *(curated)* *(held)*
- **#387**: Extract the comparator and glitch filter layouts and compare them with the schematics *(curated)* *(held)*

## Proposed (Architect / Hermit)

- **#369**: Remove the unused start_live_max measurement from the false-flag envelope *(hermit)* *(held)*
- **#372**: Avoid running the row 10 transients twice in the item 9 cold start *(hermit)* *(held)*
- **#382**: Remove unused Pwl.level() from the shared rail envelope *(hermit)*
- **#386**: Use STARTS for the row 6 worst latency instead of repeating lo nom hi *(hermit)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 1 |
| Important | 6 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 0 |
| Held, no other bucket | 3 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 0 |
| Curated | 6 |
| Architect / Hermit proposals | 4 |
| Active epics | 0 |
<!-- guide:plan-body:end -->

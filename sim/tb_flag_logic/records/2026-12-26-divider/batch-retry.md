# Canonical PVT screen submission retry, 2026-12-26

Reviewed PR head: `1f48d3ce6f725d390efe2e3d9c58e0405980528d`.

- KLT submission client: 0.10.12 (isolated released package).
- PDK: open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
- Model library SHA-256: `48de7c677e2c6e7d09b2559279de9f818be71010a4aa933d728eb4db3b133c84`.
- Submitted netlist SHA-256: `23af072f722a43f573a530c501e814f08e0d4ab50ea18bbc7cf22b321f90e2c7`.
- Generator SHA-256: `31a38b544eb633e31111a8c7e0e309f8141c9fb29e062dbf016877a1aad40404`.

Command from the PR checkout with the released client on PATH:

```sh
KEEP=/path/to/empty-directory RECORD=/path/to/record.txt sim/tb_flag_logic/run_screen.sh
```

The runner used Spot capacity and its normal `--wait-for-capacity 600`,
`--capacity-retries 3`, two-member concurrency settings. It generated
seven requests (three static, three dynamic, one bypass) and refused
all seven during preflight. The client exited 1; the screen exited 4.
The client error was `batch_set_preflight_failed`, with the following
message for each request:

```text
backend 'batch' requires 2am's batch-fleet-provision.sh -- set request.batch.provision_script_path or the $KLT_BATCH_PROVISION_SCRIPT environment variable (see docs/cli/sim.md's 'Batch backend')
```

There were zero job IDs and zero worker-graded points. There was no
configured provisioner in this session and no AWS CLI or submit-profile
configuration. The screen previously failed with `batch_launch_credentials`.
No local grid was launched following this retry. The earlier independent
local 45-point characterization remains in [pvt.txt](pvt.txt).

[Issue #373](https://github.com/2AMLogic/sky130-droop-detector/issues/373)
tracks the canonical retry and retention of the worker receipt from a
provisioned submit host.

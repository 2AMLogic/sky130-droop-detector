# Canonical PVT screen on the batch fleet, 2026-12-27

**SIMULATED, block-level screen, complete.** This directory is the retained
`KEEP` work directory of the canonical `sim/tb_flag_logic/run_screen.sh`
submission for the final DR-006 flag dividers, run from `main` `b46e98a` on a
host with the `batch-runner-submit` profile (issue #373). All seven members
launched as Spot jobs and returned worker receipts; the graded record
[../2026-12-27-tb_flag_logic-pvt-screen.txt](../2026-12-27-tb_flag_logic-pvt-screen.txt)
reads `screen result: every point has a result and is within bounds` (45 of
45 points, bypass control detected, nominal agreement agreed). `record` here
is the same text as `pvt_screen.py` wrote it. It is still a screen with ideal
sources, not spec row 10 evidence for the assembled detector.

Every one of the 45 point rows equals the independent local characterization
[../2026-12-26-divider/pvt.txt](../2026-12-26-divider/pvt.txt) to the printed
digits, and the two submissions agree wherever both have a point. A first
submission the same night lost `dyn_3p63` to `batch_no_capacity`; it is kept
as an explicitly incomplete 30-point record in
[../2026-12-27-tb_flag_logic-pvt-screen-partial/](../2026-12-27-tb_flag_logic-pvt-screen-partial/).

## Inputs

| Item | Value |
| --- | --- |
| Commit tested | `b46e98abc73d0f0719a2f614863676a9fadb1991` (`origin/main`, the merge of #370) |
| `design/flag_logic.spice` (submitted copy) | `23af072f722a43f573a530c501e814f08e0d4ab50ea18bbc7cf22b321f90e2c7` |
| Generator `sim/lib/pvt_screen.py` | `31a38b544eb633e31111a8c7e0e309f8141c9fb29e062dbf016877a1aad40404` |
| Bypass control copy (`control/flag_logic.spice`) | `3f31ea904895add6d5ac1728060f5494ba32f775a3115f5679fffb12982d79c2` |
| Nominal agreement reference | `2026-12-26-tb_flag_logic-tt-r5.txt`, live 1.68352 V / sticky 1.68427 V (named in `submission.json`) |
| Client | klt 0.10.14.dev18+g5014065f81ae; `--backend batch --max-in-flight 2 --max-concurrent-jobs 2 --capacity-retries 3 --wait-for-capacity 600`; Spot |
| Submit host | EC2 crew worker declaring `cloud-profile:batch-runner-submit`, with `KLT_BATCH_PROVISION_SCRIPT` set and a working `batch-runner-submit` AWS profile |
| PDK | open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; model library `48de7c677e2c6e7d09b2559279de9f818be71010a4aa933d728eb4db3b133c84`, hashed at submission and by every worker |
| Wall clock | 2026-12-27T00:55:34Z (start) to 2026-12-27T01:24Z (`klt sim --batch-set` exit 0) |

Command, from the repository root:

```sh
KEEP=/path/to/empty-directory RECORD=/path/to/record.txt sim/tb_flag_logic/run_screen.sh
```

## Members and worker provenance

Every job ran on a Spot `m6i.4xlarge` (Xeon Platinum 8375C) with ngspice-47
(binary SHA-256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`),
runner klt 0.10.0 (compatibility match), PDK stamp
`4ca10280ae9f293aa1ff69f0060a52e0026929111bda881503717469b429ce67`, 8 ngspice
processes of one thread each, and the pinned model library (comparison
`match`). Each worker verified its executed netlist closure against the
staged hashes above (`netlist_closure_verified_by: worker` in every report).

| Member | Job ID | Capacity retries | Launched (UTC) | Terminal (UTC) | Report |
| --- | --- | ---: | --- | --- | --- |
| `dyn_2p97` | `klt-sim-29e3b6752d99` | 0 | 00:56:36 | 00:57:40 | 15 corners, all pass |
| `dyn_3p30` | `klt-sim-ee4e21443c58` | 0 | 00:57:14 | 00:58:19 | 15 corners, all pass |
| `dyn_3p63` | `klt-sim-90b8e688a608` | 0 | 00:59:05 | 00:59:38 | 15 corners, all pass |
| `static_2p97` | `klt-sim-1ed825156665` | 0 | 00:59:27 | 01:00:00 | 15 corners, all pass |
| `static_3p30` | `klt-sim-1e3282e80332` | 0 | 01:00:36 | 01:01:09 | 15 corners, all pass |
| `static_3p63` | `klt-sim-3d4b1cde7aef` | 0 | 01:01:40 | 01:02:12 | 15 corners, all pass |
| `control` | `klt-sim-e3214dfe95ba` | 2 | 01:23:30 | 01:24:02 | 1 corner, pass |

`control` waited through two refused submissions (`klt-sim-665ab1ed6f3d`,
`klt-sim-3e6ad4a3d689`, both listed in `set.json`) while the shared Spot vCPU
budget stood at 0 vCPU remaining; neither ever received an instance, and both
were read back as `pending` and cancelled with `klt sim --cancel <job id>` at
about 01:25Z, as the set's own notice directs (the provisioner has no
`cancel-queued`, klayout-tools#10053).

## Files

Two kinds of file were moved, unedited, so that the committed tree passes the
repo guards:

- `reports/<member>.report.json` are the worker reports, moved from
  `out/<member>/report.json` (the thread-policy guard exempts frozen worker
  reports only under `reports/`).
- `stderr.txt` is the driver's `klt sim` `stderr.log` (the repo ignores
  `*.log`); it holds the capacity-wait narrative, one line per refused launch.

Everything else is as the driver left it: `members` (the request list),
`submission.json` (hashes at submission and the nominal agreement
reference), `req/` (six decks and requests plus the submitted netlist copy),
`control/` (the bypass netlist copy, its deck and request), `set.json` (the
aggregate batch-set envelope, `status: pass`), `batch-exit` (0),
`out/set-manifest.json`, `out/<member>/batch-receipt.json` and
`out/<member>/batch-run-history.json`, and `record`.

## Regrade

`pvt_screen.py` reads each member report from `out/<member>/report.json`.
To rebuild that layout in a scratch copy and regrade it, from the repository
root:

```sh
d=sim/tb_flag_logic/records/2026-12-27-tb_flag_logic-pvt-screen-fleet
work=$(mktemp -d) && cp -r "$d/." "$work/"
for m in dyn_2p97 dyn_3p30 dyn_3p63 static_2p97 static_3p30 static_3p63 control; do
  mkdir -p "$work/out/$m" && cp "$d/reports/$m.report.json" "$work/out/$m/report.json"
done
python3 -I sim/lib/pvt_screen.py report flag "$work" > "$work/record.regrade"
diff "$d/record" "$work/record.regrade" && echo regrade reproduces the record
```

The regrade exits 0; on 2026-12-27 it reproduced `record` byte for byte.

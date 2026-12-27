# Canonical PVT screen submission, attempt 1 (incomplete), 2026-12-27

**SIMULATED, block-level screen, INCOMPLETE.** This directory is the retained
`KEEP` work directory of the first canonical `sim/tb_flag_logic/run_screen.sh`
submission for the final DR-006 flag dividers, run from `main` `b46e98a` on a
host with the `batch-runner-submit` profile (issue #373). Six of the seven
members returned worker receipts. `dyn_3p63` was accepted by the job store but
never launched: each of its four submissions was refused `batch_no_capacity`
for the whole 600 s capacity wait, because the shared Spot vCPU budget stayed
at 0 vCPU remaining (96 vCPU running under 128 vCPU of launch reservations
older than 46 h). All fifteen 3.63 V points are therefore missing, and this
is **not a passing screen**. The graded record is
[../2026-12-27-tb_flag_logic-pvt-screen-partial.txt](../2026-12-27-tb_flag_logic-pvt-screen-partial.txt);
`record` here is the same text as `pvt_screen.py` wrote it. The completed
screen is [../2026-12-27-tb_flag_logic-pvt-screen-fleet/](../2026-12-27-tb_flag_logic-pvt-screen-fleet/).

The 30 graded points agree with the independent local characterization
[../2026-12-26-divider/pvt.txt](../2026-12-26-divider/pvt.txt) to the five
printed digits, the bypass control was detected (3.3201 V > 1.95 V) and the
nominal dynamic maxima agree with `2026-12-26-tb_flag_logic-tt-r5.txt`.

## Inputs

| Item | Value |
| --- | --- |
| Commit tested | `b46e98abc73d0f0719a2f614863676a9fadb1991` (`origin/main`, the merge of #370) |
| `design/flag_logic.spice` (submitted copy) | `23af072f722a43f573a530c501e814f08e0d4ab50ea18bbc7cf22b321f90e2c7` |
| Generator `sim/lib/pvt_screen.py` | `31a38b544eb633e31111a8c7e0e309f8141c9fb29e062dbf016877a1aad40404` |
| Bypass control copy (`control/flag_logic.spice`) | `3f31ea904895add6d5ac1728060f5494ba32f775a3115f5679fffb12982d79c2` |
| Client | klt 0.10.14.dev18+g5014065f81ae; `--backend batch --max-in-flight 2 --max-concurrent-jobs 2 --capacity-retries 3 --wait-for-capacity 600`; Spot |
| Submit host | EC2 crew worker declaring `cloud-profile:batch-runner-submit`, with `KLT_BATCH_PROVISION_SCRIPT` set and a working `batch-runner-submit` AWS profile |
| PDK | open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`; model library `48de7c677e2c6e7d09b2559279de9f818be71010a4aa933d728eb4db3b133c84`, hashed at submission and by every worker |
| Wall clock | 2026-12-26T23:55:01Z (start) to 2026-12-27T00:53Z (`klt sim --batch-set` exit 4) |

Command, from the repository root:

```sh
KEEP=/path/to/empty-directory RECORD=/path/to/record.txt sim/tb_flag_logic/run_screen.sh
```

## Members

Every launched job ran on Spot `c7i.4xlarge` / `m6i.4xlarge` workers with
ngspice-47 (binary SHA-256 `b53a1e335ff21d2f323fcc433dc74e6d3f28f8e1004ed3525c8511c3cf784c9e`),
runner klt 0.10.0 (compatibility match), PDK stamp
`4ca10280ae9f293aa1ff69f0060a52e0026929111bda881503717469b429ce67`, 8 ngspice
processes of one thread each. Each worker verified its executed netlist
closure against the staged hashes above.

| Member | Job ID | Instance | Capacity retries | Launched (UTC) | Terminal (UTC) | Report |
| --- | --- | --- | ---: | --- | --- | --- |
| `dyn_2p97` | `klt-sim-0f44ab77e548` | c7i.4xlarge | 1 | 00:10:13 | 00:10:46 | 15 corners, all pass |
| `dyn_3p30` | `klt-sim-317fdb57fa6d` | m6i.4xlarge | 3 | 00:35:36 | 00:36:08 | 15 corners, all pass |
| `dyn_3p63` | none | — | 3 | never | `not_launched` | none |
| `static_2p97` | `klt-sim-fe28d79d1b43` | m6i.4xlarge | 0 | 00:37:06 | 00:38:09 | 15 corners, all pass |
| `static_3p30` | `klt-sim-f223bd7f1953` | m6i.4xlarge | 0 | 00:39:04 | 00:39:36 | 15 corners, all pass |
| `static_3p63` | `klt-sim-ffa1ae89fcce` | m6i.4xlarge | 0 | 00:40:30 | 00:41:03 | 15 corners, all pass |
| `control` | `klt-sim-48b46e8ff1c5` | m6i.4xlarge | 0 | 00:42:46 | 00:43:19 | 1 corner, pass |

`dyn_3p63` went through `klt-sim-7af92b1736d3`, `klt-sim-3e835032463b`,
`klt-sim-799b797e9812` and `klt-sim-299902a83d5b`; the earlier pending
submissions of `dyn_2p97` (`klt-sim-26c456c1b224`) and `dyn_3p30`
(`klt-sim-2e7bb48a2354`, `klt-sim-6aa70ba7a33e`, `klt-sim-c0d2c37cc8dc`)
are listed in `set.json`. None of those eight jobs ever received an
instance; all eight were read back as `pending` and then cancelled with
`klt sim --cancel <job id>` at about 00:57Z, as the set's own notice directs
(the provisioner has no `cancel-queued`, klayout-tools#10053).

## Files

The directory was renamed from its run-time name
`2026-12-27-tb_flag_logic-pvt-screen-fleet` (the absolute paths in `set.json`,
`out/set-manifest.json` and `stderr.txt` still say so), and two kinds of file
were moved, unedited, so that the committed tree passes the repo guards:

- `reports/<member>.report.json` are the worker reports, moved from
  `out/<member>/report.json` (the thread-policy guard exempts frozen worker
  reports only under `reports/`).
- `stderr.txt` is the driver's `klt sim` `stderr.log` (the repo ignores
  `*.log`); it holds the capacity-wait narrative, one line per refused launch.

Everything else is as the driver left it: `members` (the request list),
`submission.json` (hashes at submission and the nominal agreement
reference), `req/` (six decks and requests plus the submitted netlist copy),
`control/` (the bypass netlist copy, its deck and request), `set.json` (the
aggregate batch-set envelope), `batch-exit` (4), `out/set-manifest.json`,
`out/<member>/batch-receipt.json` and `out/<member>/batch-run-history.json`,
and `record`.

## Regrade

`pvt_screen.py` reads each member report from `out/<member>/report.json`.
To rebuild that layout in a scratch copy and regrade it, from the repository
root:

```sh
d=sim/tb_flag_logic/records/2026-12-27-tb_flag_logic-pvt-screen-partial
work=$(mktemp -d) && cp -r "$d/." "$work/"
for m in dyn_2p97 dyn_3p30 static_2p97 static_3p30 static_3p63 control; do
  mkdir -p "$work/out/$m" && cp "$d/reports/$m.report.json" "$work/out/$m/report.json"
done
python3 -I sim/lib/pvt_screen.py report flag "$work" > "$work/record.regrade"
diff "$d/record" "$work/record.regrade" && echo regrade reproduces the record
```

The regrade exits 4 and prints `screen result: incomplete evidence`; on
2026-12-27 it reproduced `record` byte for byte.

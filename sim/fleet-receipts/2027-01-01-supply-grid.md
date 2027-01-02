# Fleet receipt: DR-007 supply grid, 2027-01-01 (#90)

Every record named here is **SIMULATED**, corner tt / 27 C, at the detector supply in its
row. The benches ran on the Spot batch fleet, not on a dispatch worker: three `repo-script`
jobs (2am `infra/aws/repo-script-submit.py`, image profile `sim`, `--needs pdk:sky130A
tool:ngspice tool:klt`, `--wait-for-capacity 600`), each running `sim/run_points.sh` over its
points one after another on one instance. Each record's own header gives the engine
(ngspice-47, one thread), the klt build on the image (0.10.9), the PDK revision
(open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`, checked against `sim/pdk.json` by the
bench) and the SHA-256 of the netlist it simulated.

| job | tree | netlist | instance | image | wall | exit |
|---|---|---|---|---|---|---|
| `rs-20270101T181539Z-a426dc55-42213b90c013666c7e4a635fe45e07e5-s00` (compensated reference, supply grid) | `a426dc55b2a7` | `design/detector_top.spice` `92208727…`, `design/threshold_ref.spice` `0fadd650…` | m6i.4xlarge | `ami-00f5f0a43cd344b55` | 851 s | 0 |
| `rs-20270101T181749Z-a426dc55-b97b694d36978ff44b17b3aa10328e07-s00` (compensated reference, default-corner benches) | `a426dc55b2a7` | `design/detector_top.spice` `92208727…`, `design/threshold_ref.spice` `0fadd650…` | m6i.4xlarge | `ami-00f5f0a43cd344b55` | 293 s | 0 |
| `rs-20270101T181542Z-dd458455-de0409391b3f18c008cde0d1e41f34f4-s00` (pre-change baseline) | `dd458455d5af` (scratch, see below) | `design/detector_top.spice` `b3d8fd32…` (the netlist on `main` at `80c04d3`) | m6i.4xlarge | `ami-00f5f0a43cd344b55` | 212 s | 1 |

`a426dc55b2a7` is a commit of this branch. The baseline tree `dd458455d5af` is that commit
with `design/detector_top.spice` replaced by the pre-change netlist and nothing else; it was
built only to run the matched baseline and is not part of any branch. Its records are the
`-before-` files and carry the `b3d8fd32…` hash in their own headers. The baseline job exits
1 because two of its points fail closed, as the table shows.

## Points

| bench | supply | bench exit | record |
|---|---|---|---|
| `sim/tb_threshold_accuracy/run.sh` | 2.97 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup2p97.txt` |
| `sim/tb_threshold_accuracy/run.sh` | 3.3 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p3.txt` |
| `sim/tb_threshold_accuracy/run.sh` | 3.63 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p63.txt` |
| `sim/tb_false_flag/run.sh` | 2.97 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup2p97.txt` |
| `sim/tb_false_flag/run.sh` | 3.3 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p3.txt` |
| `sim/tb_false_flag/run.sh` | 3.63 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p63.txt` |
| `sim/tb_iq/run.sh` | 2.97 V | 0 | `sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup2p97.txt` |
| `sim/tb_iq/run.sh` | 3.3 V | 0 | `sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup3p3.txt` |
| `sim/tb_iq/run.sh` | 3.63 V | 0 | `sim/tb_iq/records/2027-01-01-tb_iq-tt-vsup3p63.txt` |
| `sim/tb_latency/run.sh` | 2.97 V | 0 | `sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup2p97.txt` |
| `sim/tb_latency/run.sh` | 3.3 V | 0 | `sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p3.txt` |
| `sim/tb_latency/run.sh` | 3.63 V | 0 | `sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p63.txt` |
| `sim/tb_ref_droop/run_loaded.sh` | 2.97 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup2p97.txt` |
| `sim/tb_ref_droop/run_loaded.sh` | 3.3 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p3.txt` |
| `sim/tb_ref_droop/run_loaded.sh` | 3.63 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_loaded-tt-vsup3p63.txt` |
| `sim/tb_ref_droop/run.sh` | 2.97 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_ref_droop-tt-vsup2p97.txt` |
| `sim/tb_ref_droop/run.sh` | 3.63 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_ref_droop-tt-vsup3p63.txt` |
| `sim/tb_threshold_select/run.sh` | bench default (3.3 V; the bench takes no supply variable) | 0 | `sim/tb_threshold_select/records/2027-01-01-tb_threshold_select-tt.txt` |
| `sim/tb_supply_headroom/run.sh` | bench default (3.3 V; the bench takes no supply variable) | 0 | `sim/tb_supply_headroom/records/2027-01-01-tb_supply_headroom-tt.txt` |
| `sim/tb_min_width/run.sh` | bench default (3.3 V; the bench takes no supply variable) | 0 | `sim/tb_min_width/records/2027-01-01-tb_min_width-tt.txt` |
| `sim/tb_filter/run.sh` | bench default (3.3 V; the bench takes no supply variable) | 0 | `sim/tb_filter/records/2027-01-01-tb_filter-tt.txt` |
| `sim/tb_flag_logic/run.sh` | bench default (3.3 V; the bench takes no supply variable) | 0 | `sim/tb_flag_logic/records/2027-01-01-tb_flag_logic-tt.txt` |
| `sim/tb_latency/run.sh` (baseline) | 2.97 V | 0 | `sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup2p97.txt` |
| `sim/tb_latency/run.sh` (baseline) | 3.3 V | 0 | `sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p3.txt` |
| `sim/tb_latency/run.sh` (baseline) | 3.63 V | 4 | `sim/tb_latency/records/2027-01-01-tb_latency-before-tt-vsup3p63.txt` |
| `sim/tb_ref_droop/run_loaded.sh` (baseline) | 2.97 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup2p97.txt` |
| `sim/tb_ref_droop/run_loaded.sh` (baseline) | 3.3 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup3p3.txt` |
| `sim/tb_ref_droop/run_loaded.sh` (baseline) | 3.63 V | 4 | `sim/tb_ref_droop/records/2027-01-01-tb_loaded-before-tt-vsup3p63.txt` |

The two baseline points that exit 4 are the pre-change detector at 3.63 V, where code 00 is
asserted with the rail at 1.8 V: `tb_latency` reports the cases that have no low-to-high
transition as unavailable, and the loaded bench's row 10 check fails because `live` never
deasserts. Both wrote their records before exiting.

An earlier submission of the same grid as 21 one-point jobs was withdrawn before any
instance started (each job's `status.json` records `cancelled`); no record comes from it.

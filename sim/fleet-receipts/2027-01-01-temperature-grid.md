# Fleet receipt: reference temperature and supply grid, 2027-01-01 (#90, DR-008)

Every record named here is **SIMULATED**, process corner tt unless its name or row says otherwise,
at the temperature and detector supply in its row. The benches ran on the Spot batch fleet, not on a dispatch worker: `repo-script`
jobs (2am `infra/aws/repo-script-submit.py`, image profile `sim`, `--needs pdk:sky130A
tool:ngspice tool:klt`, `--wait-for-capacity 600`), each running `sim/run_points.sh -j 14` on
one instance. Each record's header gives the engine (ngspice-47, one thread), the klt build on
the image, the PDK revision (checked against `sim/pdk.json` by the bench) and the SHA-256 of the
netlist it simulated.

| job | tree | netlist | instance | wall | exit |
|---|---|---|---|---|---|
| `rs-20270101T193328Z-0e08f296-19f013ccbf010acfa4b2f3f5be964152-s00` (resized reference: row 5 and row 8) | `0e08f2961e2c` | `design/detector_top.spice` `5fb1374d…`, `design/threshold_ref.spice` `476bcad3…` | c7i.4xlarge, `ami-00f5f0a43cd344b55` | 216 s | 0 |
| `rs-20270101T193328Z-177a2901-0911b92fee3a76d32a64ee243c57af06-s00` (pre-change baseline) | `177a29018e5b` (scratch, see below) | `design/detector_top.spice` `b3d8fd32…` (the netlist on `main`) | c7i.4xlarge, `ami-00f5f0a43cd344b55` | 193 s | 1 |

The first tree is a commit of this branch. The baseline tree is that commit with
`design/detector_top.spice` replaced by the one on `main` and nothing else; it was built only to
run the matched baseline and is not part of any branch. Its records are the `-before-` files.
The launcher warned that the `sim` image is stale against its checkout's pin digest and launched
anyway (its default).

**Collected later.** Shard `rs-20270101T193328Z-0e08f296-19f013ccbf010acfa4b2f3f5be964152-s02`
(resized reference: row 6 and the default-corner benches; same tree and netlists as `-s00`,
c7i.4xlarge, 87 s, exit 0) finished after this receipt was first written. Its ten points are at the
end of the table.

**Resubmitted.** Shard `-s01` of that group never launched. Its points ran as
`rs-20270101T201853Z-6dc3c51d-ff2a7cfdd257ee1019edb3c66d318ca7-s00` (tree `6dc3c51d89af`, same
netlists, c7i.4xlarge, 186 s, exit 1): `tb_iq` and `run_loaded.sh` at −40 / 27 / 125 °C and 2.97 /
3.3 / 3.63 V, all exit 0, and at **ss**, 125 °C: `tb_threshold_accuracy` 3.3 V (0), `tb_false_flag`
3.3 V (**4**, a graded case flags, which fails the shard) and `tb_iq` 3.63 V (0). Each record is
`sim/<bench>/records/2027-01-01-<bench>-<proc>[-<temp>]-vsup<v>-r2.txt` (`tb_loaded` for
`run_loaded.sh`).

**Not run.** The matching baseline points (`main` at ss, 125 °C, and the loaded fixture at −40 and
125 °C), group `rs-20270101T201856Z-47e7d9ba-3dc153d606d1b9fdc5b3573b6fb927ef`, never launched.

**Submitted for the npn stack, not launched when this was written** (`detector_top.spice`
`36eea8d5…`, tree `194eebe55a4b`; the fleet was at its shared vCPU limit). No figure in this
receipt comes from them. Collect a group that did run with `repo-script-submit.py --collect <group>`.

| group | points |
|---|---|
| `rs-20270101T210400Z-194eebe5-7579df497ed33e1b53f12f28b2d15d4e` | tt grid: `tb_threshold_accuracy`, `tb_false_flag` |
| `rs-20270101T210400Z-194eebe5-ce776531ed61ce40cde1429f3eca8835` | tt grid: `tb_iq`, `run_loaded.sh`; ss at 125 °C: trip, false flags, current at three supplies |
| `rs-20270101T210400Z-194eebe5-6b3be3b91fa349952812ebd501c993ea` | `tb_latency` at three supplies, the fixed benches, ff / sf / fs at 125 °C, 3.63 V |
| `rs-20270101T210400Z-194eebe5-18c90c90b47b46398fed054dcdc96454` | `tb_threshold_accuracy` at ss / ff / sf / fs |
| `rs-20270101T210425Z-addb9751-b78a42d5620d26397e11ea218b4dbc3b` | `main` (`b3d8fd32…`, tree `addb97517da2`) at ss, 125 °C, and its loaded fixture at −40 and 125 °C |

**Superseded and resubmitted.** DR-008 clause 3 changed the netlist again (`detector_top.spice`
`ea4bafaa…`) before any group above launched, so a group in that table that runs later describes
`36eea8d5…`, not the committed netlist. Two groups for `ea4bafaa…` were submitted with
`--wait-for-capacity 600`. Neither had launched when this was written, and no figure comes from them:

| group | tree | points |
|---|---|---|
| `rs-20270101T215617Z-3ff839a7-983617097707c628005c47a0980a0d63` | `3ff839a79374` | `-s00`: trip, false flags, current, latency and `run_loaded.sh` at tt, 27 °C and three supplies; trip, false flags and current at ff / sf / fs / ss, 125 °C, 3.63 V and ss, 125 °C, 3.3 V. `-s01`: the same trip, false-flag, current and loaded points at −40 and 125 °C, and the fixed benches |
| `rs-20270101T214854Z-65f8e893f54e566366add0da15b4d909` | none (tarball) | the `run_sizing.sh` combinations at 45 corners, each with the npn factors nominal, low and high. Its high gain factor is 4800/3816, not the PDK's 4850/3816, so its high points are approximate |

**Neither of those two groups launched** (checked at 22:27 UTC: no status for any shard; their
launchers had exited with the session that submitted them). Four groups replace them, all for
`ea4bafaa…`, submitted 22:28 to 22:35 UTC with `--wait-for-capacity 600`:

| group | tree | points | state |
|---|---|---|---|
| `rs-20270101T222827Z-2afe9079-bdd2b1271dd50ec3d16636be2e88a971` | `2afe90793abb` | trip, false flags, current, latency and `run_loaded.sh` at tt, 27 °C, three supplies | **refused**: the shared vCPU limit (1024) stayed full for the whole 600 s wait; no figure comes from it; resubmitted below |
| `rs-20270101T222827Z-2afe9079-b906e131ab442992a505cc9a3d56c8f2` | `2afe90793abb` | trip, false flags, current and `run_loaded.sh` at tt, −40 and 125 °C, three supplies | **refused**: the shared vCPU limit (1024) stayed full for the whole 600 s wait; no figure comes from it; resubmitted below |
| `rs-20270101T222827Z-2afe9079-49ee30c9fbacfcea16147d9b89d930ce` | `2afe90793abb` | trip, false flags and current at ss, 125 °C, three supplies and at ff / sf / fs, 125 °C, 3.63 V; the fixed benches | done: 185 s on a c7i.4xlarge, all 24 points exit 0; the `-r4` records without `-local` |
| `rs-20270101T223533Z-d776f527-fd00d2ea4021673657063bf21fb57b57` | `d776f527cdc4` | `run_npn.sh grid`: trip and current at 45 corners, npn factors nominal, low and high | **refused**: the shared vCPU limit (1024) stayed full for the whole 600 s wait; no figure comes from it |

Resubmitted from the same tree, **not launched when this was written**, and no figure comes from them.
Collect with `repo-script-submit.py --collect <group> --image-profile sim --wait 0 --allow-partial`; a shard
with state `unknown` never launched and has to be submitted again.

| group | points |
|---|---|
| `rs-20270101T224731Z-2afe9079-24cbdd4b9d280926e2fe2b90d2b33b77` | the tt, 27 °C shard |
| `rs-20270101T224515Z-2afe9079-01df47230a52b93a8c0154a71a906a53` | the tt, −40 and 125 °C shard |

**Resized again after review (`XM8` L = 1.0, `detector_top.spice` `5a7ecc64…`).** Of the two groups above, the
tt, 27 °C one never launched. The tt, −40 and 125 °C one finished later (198 s on a c7i.4xlarge, all 24 points exit 0),
but it simulated the superseded `ea4bafaa…`, so its records are not committed and no figure comes from it. These groups are for `5a7ecc64…`,
submitted from 23:09 UTC with `--wait-for-capacity 600`; their records are named `-r5`:

| group | tree | points | state |
|---|---|---|---|
| `rs-20270101T230903Z-9c308f5f-e97887621baf16ec3c0542fa09b92576` | `9c308f5f` | trip, false flags, current, latency and `run_loaded.sh` at tt, 27 °C, three supplies | done: 171 s on a c7i.4xlarge, all 15 points exit 0 |
| `rs-20270101T230903Z-9c308f5f-c54b03cafd59a7ca70e9da7e5cd71ac7` | `9c308f5f` | trip, false flags, current and `run_loaded.sh` at tt, −40 and 125 °C, three supplies | **refused** after the full 600 s wait; resubmitted |
| `rs-20270101T230903Z-9c308f5f-565a7b68c89a1166ed2d459257af162b` | `9c308f5f` | trip, false flags and current at ss, 125 °C, three supplies and ff / sf / fs, 125 °C, 3.63 V; the fixed benches | **refused** after the full 600 s wait; resubmitted |
| `rs-20270101T230903Z-9c308f5f-2579369abb41918b0dca3aab65b4e391` | `9c308f5f` | `run_npn.sh grid` | **refused** at launch; resubmitted |
| `rs-20270101T232027Z-90ef6e50-0b7f4aba20d26065d1f9a2f23c1132ec` | `90ef6e50` | the tt, −40 and 125 °C points again | done: 199 s on a c7i.4xlarge, all 24 points exit 0 |
| `rs-20270101T232104Z-90ef6e50-10bdd42dde6dc22525d460127dd451c3` | `90ef6e50` | the hot corners and fixed benches again | launched about 23:32 UTC, **not collected when this was written**; no figure comes from it |
| `rs-20270101T232159Z-90ef6e50-62723cd16f99230595b1a9499369f40a` | `90ef6e50` | `run_npn.sh grid` again | launched about 23:32 UTC, **not collected when this was written**; no figure comes from it |

Collect with `repo-script-submit.py --collect <group> --image-profile sim --wait 0 --allow-partial`.

## Points

| bench | temperature | supply | bench exit | record |
|---|---|---|---|---|
| `sim/tb_false_flag/run.sh` | −40 °C | 2.97 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup2p97-r2.txt` |
| `sim/tb_false_flag/run.sh` | −40 °C | 3.3 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup3p3-r2.txt` |
| `sim/tb_false_flag/run.sh` | −40 °C | 3.63 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-m40c-vsup3p63-r2.txt` |
| `sim/tb_false_flag/run.sh` | 27 °C | 2.97 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup2p97-r2.txt` |
| `sim/tb_false_flag/run.sh` | 27 °C | 3.3 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p3-r2.txt` |
| `sim/tb_false_flag/run.sh` | 27 °C | 3.63 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-vsup3p63-r2.txt` |
| `sim/tb_false_flag/run.sh` | 125 °C | 2.97 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup2p97-r2.txt` |
| `sim/tb_false_flag/run.sh` | 125 °C | 3.3 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup3p3-r2.txt` |
| `sim/tb_false_flag/run.sh` | 125 °C | 3.63 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-tt-125c-vsup3p63-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | −40 °C | 2.97 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup2p97-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | −40 °C | 3.3 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup3p3-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | −40 °C | 3.63 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-m40c-vsup3p63-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | 27 °C | 2.97 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup2p97-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | 27 °C | 3.3 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p3-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | 27 °C | 3.63 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-vsup3p63-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | 125 °C | 2.97 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup2p97-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | 125 °C | 3.3 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup3p3-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` | 125 °C | 3.63 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-tt-125c-vsup3p63-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | −40 °C | 2.97 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-m40c-vsup2p97-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | −40 °C | 3.3 V | 4 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-m40c-vsup3p3-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | −40 °C | 3.63 V | 4 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-m40c-vsup3p63-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | 27 °C | 2.97 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-vsup2p97-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | 27 °C | 3.3 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-vsup3p3-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | 27 °C | 3.63 V | 4 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-vsup3p63-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | 125 °C | 2.97 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-125c-vsup2p97-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | 125 °C | 3.3 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-125c-vsup3p3-r2.txt` |
| `sim/tb_false_flag/run.sh` (baseline) | 125 °C | 3.63 V | 0 | `sim/tb_false_flag/records/2027-01-01-tb_false_flag-before-tt-125c-vsup3p63-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | −40 °C | 2.97 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-m40c-vsup2p97-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | −40 °C | 3.3 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-m40c-vsup3p3-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | −40 °C | 3.63 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-m40c-vsup3p63-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | 27 °C | 2.97 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-vsup2p97-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | 27 °C | 3.3 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-vsup3p3-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | 27 °C | 3.63 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-vsup3p63-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | 125 °C | 2.97 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-125c-vsup2p97-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | 125 °C | 3.3 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-125c-vsup3p3-r2.txt` |
| `sim/tb_threshold_accuracy/run.sh` (baseline) | 125 °C | 3.63 V | 0 | `sim/tb_threshold_accuracy/records/2027-01-01-tb_threshold_accuracy-before-tt-125c-vsup3p63-r2.txt` |
| `sim/tb_iq/run.sh` (baseline) | −40 °C | 2.97 V | 0 | `sim/tb_iq/records/2027-01-01-tb_iq-before-tt-m40c-vsup2p97-r2.txt` |
| `sim/tb_iq/run.sh` (baseline) | −40 °C | 3.3 V | 0 | `sim/tb_iq/records/2027-01-01-tb_iq-before-tt-m40c-vsup3p3-r2.txt` |
| `sim/tb_iq/run.sh` (baseline) | −40 °C | 3.63 V | 3 | none: live flag not idle (VOL > 0.36 V) in the averaging window, level 0 |
| `sim/tb_iq/run.sh` (baseline) | 125 °C | 2.97 V | 0 | `sim/tb_iq/records/2027-01-01-tb_iq-before-tt-125c-vsup2p97-r2.txt` |
| `sim/tb_iq/run.sh` (baseline) | 125 °C | 3.3 V | 0 | `sim/tb_iq/records/2027-01-01-tb_iq-before-tt-125c-vsup3p3-r2.txt` |
| `sim/tb_iq/run.sh` (baseline) | 125 °C | 3.63 V | 0 | `sim/tb_iq/records/2027-01-01-tb_iq-before-tt-125c-vsup3p63-r2.txt` |
| `sim/tb_latency/run.sh` | 27 °C | 2.97 V | 0 | `sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup2p97-r2.txt` |
| `sim/tb_latency/run.sh` | 27 °C | 3.3 V | 0 | `sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p3-r2.txt` |
| `sim/tb_latency/run.sh` | 27 °C | 3.63 V | 0 | `sim/tb_latency/records/2027-01-01-tb_latency-tt-vsup3p63-r2.txt` |
| `sim/tb_supply_headroom/run.sh` | 27 °C | fixed by the bench | 0 | `sim/tb_supply_headroom/records/2027-01-01-tb_supply_headroom-tt-r2.txt` |
| `sim/tb_min_width/run.sh` | 27 °C | 3.3 V (fixed) | 0 | `sim/tb_min_width/records/2027-01-01-tb_min_width-tt-r2.txt` |
| `sim/tb_filter/run.sh` | 27 °C | 3.3 V (fixed) | 0 | `sim/tb_filter/records/2027-01-01-tb_filter-tt-r2.txt` |
| `sim/tb_flag_logic/run.sh` | 27 °C | 3.3 V (fixed) | 0 | `sim/tb_flag_logic/records/2027-01-01-tb_flag_logic-tt-r2.txt` |
| `sim/tb_ref_droop/run.sh` | 27 °C | 2.97 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_ref_droop-tt-vsup2p97-r2.txt` |
| `sim/tb_ref_droop/run.sh` | 27 °C | 3.63 V | 0 | `sim/tb_ref_droop/records/2027-01-01-tb_ref_droop-tt-vsup3p63-r2.txt` |
| `sim/tb_threshold_select/run.sh` | 27 °C | 3.3 V (fixed) | 0 | `sim/tb_threshold_select/records/2027-01-01-tb_threshold_select-tt-r2.txt` |

The 4 points with a non-zero exit are all the baseline. `tb_false_flag` exits 4 after writing its
record because a graded case flags; `tb_iq` exits 3 without a record because code 00 is not idle at
a 1.8 V rail.

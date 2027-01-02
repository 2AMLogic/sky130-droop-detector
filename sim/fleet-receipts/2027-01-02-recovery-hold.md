# Fleet receipt: supply-recovery hold time and capacitor sizing, 2027-01-02 (#90, DR-008 clause 5)

Every figure here is **SIMULATED** with ngspice-47 (one thread per run) and open_pdks `f6eeac7`.
The sweep ran `sim/tb_supply_headroom/run_recovery.sh` on the Spot batch fleet as `repo-script` job
`rs-20270102T025306Z-586fb5f3e94cb07148c9b7873e34b516-s00` (m6i.4xlarge, `ami-04c35181d1241a5fa`, 293 s, exit 0).
The input was a tarball of tree `c6ede626` with the `HOLD_NS` version of that bench and a scratch driver. The
driver replaced the one `XC1` line of `design/detector_top.spice` with each combination below.

Code 00, monitored rail at 1.764 V. Each entry is the peak of the tap above its value before the sag, in mV.
**Bold** marks a run that exited 4 (a flag left 0.36 V). C1 and C2 are counts of 22 × 22 µm plates (`vref` to
`gnd`, and `pbias` to `vdd33`). C3 is the side of one square plate from `ns` to `vdd33`.

| Detector | tt, 27 °C, 3.30 V, 0.33 V sag, 100 ns hold | same, 1 µs | same, 5 µs | ff, 125 °C, 3.30 V, 0.33 V, 5 µs | ss, −40 °C, 3.30 V, 0.33 V, 5 µs | fs, 125 °C, 3.63 V, 0.66 V, 5 µs | `fs_hh`, 125 °C, 3.63 V, 0.66 V, 1 µs |
|---|---|---|---|---|---|---|---|
| `main` (`b3d8fd32…`) | +16.65 | +16.65 | +16.65 | +15.73 | **+17.63** | **+15.59** | **+16.00** |
| r6 (`711d3396…`): C1 2, no C2 or C3 | +8.35 | **+60.91** | **+70.47** | **+71.35** | **+69.98** | **+147.83** | **+114.19** |
| C1 2, C2 2, C3 none | +2.57 | +30.85 | **+45.03** | **+45.98** | +44.34 | **+93.81** | **+52.85** |
| C1 2, C2 4, C3 none | +4.29 | +18.20 | +36.08 | **+35.30** | +36.90 | **+68.60** | **+29.15** |
| C1 4, C2 2, C3 none | +12.37 | +18.91 | +33.36 | **+34.03** | +33.61 | **+69.05** | **+29.76** |
| C1 4, C2 4, C3 none | +15.23 | +11.63 | +32.33 | +31.56 | +33.13 | **+58.40** | **+17.43** |
| C1 2, C2 0, C3 5 µm | +4.84 | **+36.16** | **+41.59** | **+41.40** | +41.92 | **+89.45** | **+66.28** |
| C1 2, C2 0, C3 7 µm | +20.10 | +35.22 | +36.92 | +36.09 | +37.81 | **+67.62** | **+68.93** |
| C1 2, C2 0, C3 9 µm | **+48.98** | **+44.60** | +37.08 | +36.24 | +37.96 | **+67.93** | **+98.17** |
| C1 2, C2 0, C3 11 µm | **+94.67** | **+55.49** | **+37.21** | **+36.38** | **+38.09** | **+68.20** | **+130.54** |
| C1 2, C2 0, C3 13 µm | **+158.75** | **+67.10** | **+37.33** | **+36.49** | **+38.20** | **+68.42** | **+164.38** |
| C1 2, C2 2, C3 5 µm | +12.89 | +23.65 | +36.59 | +35.77 | +37.49 | **+66.80** | **+37.55** |
| C1 2, C2 2, C3 7 µm | +25.82 | +34.22 | +36.75 | +35.93 | +37.65 | **+67.10** | **+68.45** |
| C1 2, C2 2, C3 9 µm | +42.21 | **+47.79** | +36.91 | +36.08 | +37.81 | **+67.39** | **+106.51** |
| C1 2, C2 2, C3 11 µm | **+61.42** | **+64.76** | **+37.05** | **+36.22** | **+37.95** | **+67.64** | **+153.08** |
| C1 2, C2 2, C3 13 µm | **+82.54** | **+83.59** | **+37.17** | **+36.33** | **+38.07** | **+67.85** | **+206.21** |
| C1 4, C2 2, C3 9 µm | +37.04 | **+45.15** | +33.12 | +32.27 | +34.07 | **+59.90** | **+101.19** |
| C1 4, C2 2, C3 12 µm | **+53.63** | **+74.81** | **+33.30** | **+32.45** | **+34.29** | **+60.23** | **+176.51** |
| C1 4, C2 0, C3 9 µm | +40.56 | **+43.84** | +33.17 | +32.33 | +34.11 | **+60.12** | **+99.59** |

- Two C2 plates alone halve the 1 µs overshoot but still latch after a 5 µs hold.
- C3 alone at 7 µm passes the 0.33 V points, but its response rises quickly with its size. At 9 µm and above it
  over-compensates: the falling edge then leaves the reference high, and short holds latch.
- With two C2 plates, 5 µm gives the smallest 100 ns and 1 µs peaks of the C3 sizes tried.
- After a 5 µs hold about 37 mV remains for every C3 size. It is the fast coupling of the edge into the
  high-impedance tap, which neither C2 nor C3 can reach. No variant in this sweep has the tap capacitor `XC4`.
- No variant passes either 0.66 V sag point. `main` is already flagged before the sag at both (#402).

The `main` and r6 records at 3.30 V are committed in `sim/tb_supply_headroom/records/` with `hold1000n` or
`hold5000n` in the name. The variant records are not committed. Their netlists were scratch copies.

## r7 campaign

`detector_top.spice` `b201f549…` (r7) is two `XC1` plates, two `XC2` plates, a 5 µm `XC3` and a 10 µm `XC4`. Three
single-shard groups were submitted at 02:58 UTC and launched at about 03:10 UTC. All three are collected, and the
`-r7` records in `sim/*/records/` are their output, unedited. In the third group (c7i.4xlarge, 323 s) all 32 benches
exited 0. To collect a group again, use `repo-script-submit.py --collect <group> --image-profile sim --wait 0`.

| group | points |
|---|---|
| `rs-20270102T025841Z-c08de7eb240b04cd48a87e76b535cbfc` | recovery: 0.33 V sag at tt 27 °C 3.30 and 3.63 V and ff 125 °C 3.30 V, each at 100 ns, 1 µs and 5 µs; rail 1.780 V with 0.30 V at 100 ns and 1 µs; 0.66 V from 3.63 V at ff, fs, `ff_ll` and `fs_hh`, 125 °C, and 0.33 V at `fs_hh`, at 100 ns and 1 µs; 0.33 V from 3.30 V after 5 µs at ss −40 °C, ss 125 °C and sf 125 °C; matched `main` and r6 points. `tb_latency` at tt 27 °C and ss 125 °C, three supplies. `verification/flag_logic` |
| `rs-20270102T025843Z-9069add061d18097aa2d8a5def6aa530` | `tb_threshold_accuracy` and `tb_iq` at the 15 points of the design-notes table |
| `rs-20270102T025846Z-79f8377cd8aea87abea617c6b20b52fc` | `tb_false_flag` at the same 15 points; `run_loaded.sh` at nine tt points and ss 125 °C 3.30 V; the fixed benches; `tb_ref_droop` at 2.97 and 3.63 V |

## Second sweep: larger plates clear the long-hold false flag

Job `rs-20270102T040743Z-4dcbc24fb305b86a7a93e15650dddaef-s00` (m6i.4xlarge, 239 s, exit 0) ran
`run_recovery.sh` on tree `819aae55` with the four capacitor lines of `design/detector_top.spice` replaced. C4 is the
side of one square plate from `vth` to `gnd`. Entries are tap overshoot in mV at code 00, and **bold** marks a latched flag
(exit 4). The rail is 1.770 V in the first column and 1.764 V elsewhere.

| C1, C2, C3, C4 | tt, 3.60 V, 0.60 V sag, 5 µs | tt, 3.63 V, 0.66 V, 5 µs | fs, 125 °C, 3.63 V, 0.66 V, 5 µs | same, 1 µs | ff, 125 °C, 3.63 V, 0.66 V, 5 µs | `fs_hh`, 125 °C, 3.63 V, 0.66 V, 1 µs | tt, 3.30 V, 0.33 V, 100 ns | fs, 125 °C, 3.63 V, 0.66 V, 100 ns |
|---|---|---|---|---|---|---|---|---|
| 2, 2, 5 µm, 22 µm | **+37.97** | **+41.62** | **+45.78** | **+29.01** | **+42.12** | **+21.86** | +0.86 | +1.87 |
| 2, 4, 6 µm, 22 µm | +18.88 | +20.69 | **+23.33** | +12.69 | +20.70 | +9.15 | +0.29 | +1.40 |
| 4, 2, 5 µm, 22 µm | +29.02 | **+31.78** | **+34.96** | +18.52 | **+32.10** | **+13.30** | +0.38 | +0.81 |
| 4, 4, 4 µm, 22 µm | +28.20 | **+30.83** | **+33.49** | +13.96 | **+31.41** | +9.86 | +0.15 | +0.11 |
| 4, 4, 5 µm, 10 µm | +24.98 | +27.39 | **+28.83** | +13.25 | **+26.50** | +9.40 | +4.50 | +4.85 |
| 4, 4, 5 µm, 2 × 22 µm | +19.54 | +21.36 | **+23.42** | +9.27 | +21.56 | +6.40 | +0.07 | +0.14 |
| 4, 4, 6 µm, 22 µm | +14.39 | +15.78 | +17.85 | +8.39 | +15.70 | +5.91 | +0.14 | +0.83 |
| 4, 8, 5 µm, 15 µm | +14.63 | +15.95 | +17.56 | +5.77 | +16.22 | +3.95 | +0.00 | -0.01 |
| 4, 8, 6 µm, 2 × 22 µm | +7.78 | +8.52 | +9.58 | +3.34 | +8.40 | +2.40 | +0.02 | +0.31 |
| 4, 8, 7 µm, 22 µm (**r8 candidate**) | +4.58 | +4.99 | +4.11 | +2.69 | +3.84 | +3.29 | +0.45 | +1.72 |
| 6, 2, 5 µm, 22 µm | +23.25 | +25.45 | **+27.94** | +12.53 | **+25.64** | +8.69 | +0.17 | +0.32 |
| 6, 4, 6 µm, 15 µm | +12.12 | +13.29 | +15.04 | +6.40 | +13.16 | +4.46 | +2.85 | +4.00 |
| 6, 4, 6 µm, 22 µm | +11.48 | +12.59 | +14.23 | +5.87 | +12.44 | +4.08 | +0.07 | +0.52 |
| 6, 8, 5 µm, 2 × 22 µm | +10.43 | +11.36 | +12.45 | +3.27 | +11.48 | +2.14 | -0.05 | -0.12 |

On r7 the first column is **+43.84**. These runs are exploratory: the variant records and netlists are not committed.
Shard `s01` holds 14 more sizings. 11 of them are quiet at all eight points. Its lowest worst overshoot is +7.85 mV (`c1_6-c2_8-c3_6-c4_22x2`).
Shard `s02`, with the last 14, had not run when this was written.

**r8 candidate, not adopted yet.** Four `XC1` plates, eight `XC2` plates, a 7 µm `XC3` and a 22 µm `XC4` give the lowest
worst overshoot of these 14 sizings. Recovery is the only thing tested. More capacitance on `vref` and `pbias` can slow
start-up, so it needs the full campaign first. To build it, set `MF=4` on `C1`, `MF=8` on `C2`, `W=7 L=7` on `C3` and
`W=22 L=22` on `C4` in `design/threshold_ref.sch`, then regenerate both netlists. They must hash to `9b3862ed…`
(`detector_top.spice`) and `592fc662…` (`threshold_ref.spice`), or the records below do not apply.

Three groups were staged on that netlist at 04:19 UTC. **At 04:29 UTC none had launched**: the fleet's vCPU budget was full.
Try `--collect` first. If a group never ran, submit it again with the [driver](2027-01-02-r8-campaign-driver.txt), copied to
`sim/campaign.sh` in a tarball of the r8 tree (`--script sim/campaign.sh --output campout`, one of `recovery`, `static` or
`timing` as the `--shard`). It writes records named `-r8` and a `campout/summary.txt` with each exit status.

| group | points |
|---|---|
| `rs-20270102T041920Z-a6db0964a0a8fd5d7807b2c243dfa1b3` | recovery: the r7 matrix, plus tt 3.60 V / 0.60 V and 3.63 V / 0.66 V, and 0.66 V at ff, fs, ss, sf, `ff_ll` and `fs_hh`, each at 100 ns, 1 µs and 5 µs; `verification/flag_logic` |
| `rs-20270102T041920Z-d975cb56cb8596a465145937669acdea` | `tb_threshold_accuracy` and `tb_iq` at 15 points; `tb_latency` at tt 27 °C and ss 125 °C, three supplies |
| `rs-20270102T041920Z-547a9dd712a77c4b651ce94ffbffb516` | `tb_false_flag` at 15 points; `run_loaded.sh` at nine tt points and ss 125 °C 3.30 V; the fixed benches |

## Follow-up on the r8 candidate

The [local cold-start check](../tb_ref_droop/records/2027-01-02-tb_loaded-ss-m40c-vsup2p97-r8-local.txt)
rejected r8 at ss, −40 °C, 2.97 V. The r8 groups and scratch driver above
describe that earlier trial. Use the [r9 campaign driver](../run_campaign.py)
for the revised netlist. It adds this cold corner and the 0.33 V recovery
pulses from 3.63 V at ff and fs, 125 °C. The [r9 results](../../design/README.md#recovery-and-start-up-on-r9)
come from local single-corner checks. None is attributed to the staged r8 groups.

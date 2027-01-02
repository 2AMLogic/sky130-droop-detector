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

## r7 campaign: launched, not collected when this was written

`detector_top.spice` `b201f549…` (r7) is two `XC1` plates, two `XC2` plates, a 5 µm `XC3` and a 10 µm `XC4`. Three
single-shard groups were submitted at 02:58 UTC and launched at about 03:10 UTC. No figure comes from them. Collect
each with `repo-script-submit.py --collect <group> --image-profile sim --wait 0 --allow-partial`. The records are
in `campout/`, already named for `sim/*/records/`, and `campout/summary.txt` gives each exit status.

| group | points |
|---|---|
| `rs-20270102T025841Z-c08de7eb240b04cd48a87e76b535cbfc` | recovery: 0.33 V sag at tt 27 °C 3.30 and 3.63 V and ff 125 °C 3.30 V, each at 100 ns, 1 µs and 5 µs; rail 1.780 V with 0.30 V at 100 ns and 1 µs; 0.66 V from 3.63 V at ff, fs, `ff_ll` and `fs_hh`, 125 °C, and 0.33 V at `fs_hh`, at 100 ns and 1 µs; 0.33 V from 3.30 V after 5 µs at ss −40 °C, ss 125 °C and sf 125 °C; matched `main` and r6 points. `tb_latency` at tt 27 °C and ss 125 °C, three supplies. `verification/flag_logic` |
| `rs-20270102T025843Z-9069add061d18097aa2d8a5def6aa530` | `tb_threshold_accuracy` and `tb_iq` at the 15 points of the design-notes table |
| `rs-20270102T025846Z-79f8377cd8aea87abea617c6b20b52fc` | `tb_false_flag` at the same 15 points; `run_loaded.sh` at nine tt points and ss 125 °C 3.30 V; the fixed benches; `tb_ref_droop` at 2.97 and 3.63 V |

# Compensated flag dividers, 2026-12-26

All results are schematic-level simulations. Both output pins carry the
specified 100 fF assumption. The block netlist SHA-256 is
`23af072f722a43f573a530c501e814f08e0d4ab50ea18bbc7cf22b321f90e2c7`.

## PVT characterization

[pvt.txt](pvt.txt) gives the voltage and current bounds for five processes,
three temperatures and three supplies. [pvt.csv](pvt.csv) retains every
static and dynamic pin measurement. Voltages are in volts. The
`ivdd_*` columns are signed ngspice source currents in amperes, so a
negative value means the detector draws current. The bypass control has
both upper divider arms shorted and is reported separately in the text.

The canonical Batch invocation is `sim/tb_flag_logic/run_screen.sh`.
This session's submission returned `batch_launch_credentials` before launch.
The local results came from seven explicit KLT 0.10.12 invocations using
the same generated decks and measurement cards. Each report identifies
the simulator binary, model library, circuit and deck. All 91 simulations
(45 static, 45 dynamic and one bypass) completed. The record includes the
seven report hashes.

To reproduce the inputs from the repository root, set `PDK_ROOT` to the
pinned SKY130A installation and generate the requests in an empty directory.

```bash
work=$(mktemp -d)
python3 -I sim/lib/pvt_screen.py gen flag "$work" sim/pdk.json \
  "$PDK_ROOT/sky130A/libs.tech/combined/sky130.lib.spice" "$(klt --version)" > "$work/members"
```

For the independent characterization each staged request was run explicitly
with `--backend local` and `options.threads_per_worker=1`. For example, the
minimum-supply static run was:

```bash
cd "$work"
jq '.options.threads_per_worker = 1' req/static_2p97.request.json > req/static_2p97.request.single.json
klt sim req/static_2p97.request.single.json --pdk-root "$PDK_ROOT" --backend local \
  --format json -o static_2p97 > static_2p97.json
```

Use the six entries in `req/` and the entry in `control/` listed in
`members`. The settled high states are `live_set`, `sticky_set` and
`sticky_hold`. Compare each pin's final 200 ns mean to the preceding 200 ns
mean in every state, and take each pin's maximum over both decks.
`pvt_screen.py` applies the same voltage, settling, bypass and nominal
agreement checks to the fleet measurements.

## Circuit-level mismatch

The transient drives both flags high at 20 ns, releases the live input at
1020 ns and clears sticky at 1100 ns. Measurements cover the edge, held
high, settled high and cleared low on both pins. The request selects
`tt_mm`, 27 °C, 2.97 and 3.63 V, 100 samples per supply and seed 20261226.
All devices, including both RC dividers, are present in every draw. KLT
reports active MOS and poly-resistor mismatch for this section. Its report
does not independently certify the capacitor family's mismatch activity.
The pinned MIM model includes an area-scaled `AGAUSS` term controlled by
`MC_MM_SWITCH`.

From the repository root, run:

```bash
dir=sim/tb_flag_logic/records/2026-12-26-divider
work=$(mktemp -d)
cp design/flag_logic.spice "$dir/mismatch.spice" "$dir/mismatch.request.json" "$work/"
cd "$work"
klt sim mismatch.request.json --pdk-root "$PDK_ROOT" --backend local \
  --format json -o runs > report.json
```

[mismatch.csv](mismatch.csv) retains the KLT sample index, seeds and eight pin
voltages per draw. [mismatch.txt](mismatch.txt) gives their extrema, means,
sample standard deviations and number outside the electrical bounds.

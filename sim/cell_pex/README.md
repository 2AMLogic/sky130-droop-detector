# Comparator and glitch-filter PEX benches

The comparator bench measures delay at the two outer threshold taps. The filter
bench measures the widest rejected and narrowest passed input pulses. Each
comparison runs the same stimulus on the schematic, the layout devices alone
and the layout devices with nominal wiring RC. The [dated results](records/2026-12-31/README.md)
give the margins and identify the internal nets that contribute to the shift.

Run from the repository root with ngspice 47, klt 0.10.14, and the sky130A
installation pinned by `sim/pdk.json`. Choose fresh output directories.

```sh
sim/cell_pex/run.sh nominal runs/comparator-tt
sim/cell_pex/run.sh filter runs/filter
```

The complete comparator run first submits one 45-point schematic request per tap
to the batch fleet. Use a submit host with the fleet provisioner configured for
klt and the `batch-runner-submit` profile. The client waits up to 600 seconds for
capacity. The screen records every delay, the worker receipts and input hashes.
The comparison selects the slowest schematic corner separately for each tap,
including ties, and runs each selected point and tt locally.

```sh
sim/cell_pex/run.sh screen runs/comparator-screen
sim/cell_pex/run.sh comparator runs/comparator-selected runs/comparator-screen/screen.json
```

Each output directory retains the generated decks, simulator requests and
reports. For PEX runs, `pex.json` is the full klt response, `comparison.json` is
the compact record and `table.md` gives delays or widths and margins. Repeating
`--parasitic-variant` selects klt's named RC removals for a diagnostic run.

The comparator rail starts at 1.8 V, drives a 1 kΩ load, falls in 1 ns to
100 mV below the tap and holds for 60 ns. Delay runs from full overdrive to
the flag's rising crossing of half the detector supply into 5 fF. The filter
uses the pulse deck from `sim/lib/pvt_screen.py`, with 50 ps edges, 40 ns
spacing between pulse starts, a 5 fF output load and a half-supply pass
threshold. The bracket endpoints must be adjacent on the 0.01 ns width grid.

The extractor binds the ordered top-cell pins and includes lateral coupling
on all nets. The pinned PDK defines the fixed-width schematic resistor as a
wrapper around the extracted resistor model with W = 1.41 µm. The runner
adds that exact PDK definition to a scratch copy of the schematic and asks
`klt pex --flatten-schematic` to inline it. Both legs then use the same leaf
model. The device-only leg separates drawn device geometry and instance
decomposition from the incremental wiring RC.

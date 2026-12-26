# High-supply baseline, 2026-12-26

SIMULATED (schematic). The base of PR #370 was
`61acad61424ab6a7f031794c0c96796bcf7fef65`. Its
`design/detector_top.spice` SHA-256 was
`e033d5e328828c3dd36831f21ddd251ecb49392d649f43e9c887ec1a2d07a3bd`.

Using ngspice 47, one thread, the pinned SKY130A models (open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`), TT / 27 °C,
3.63 V detector supply and 100 fF per output, the code-00 detector on the
base branch was already asserted at 90 ns, before the rail droop starts
at 100 ns.

| Node at 90 ns | Voltage (V) |
|---|---:|
| Vth | 1.79409 |
| flag_f | 3.63000 |
| live | 1.69708 |
| sticky | 1.69708 |

This is the known high-supply false-assertion condition tracked by
[#83](https://github.com/2AMLogic/sky130-droop-detector/issues/83) and
[#90](https://github.com/2AMLogic/sky130-droop-detector/issues/90).
The pin-load bench reports an unavailable row 6 rising-edge measurement
when the flag is already asserted at its pre-event sample.

To reproduce, export the base netlist from the named commit and include
it in a scratch deck with the pinned `tt` library. Use the following
body and measure the nodes at 90 ns.

```spice
.temp 27
.option reltol=1e-4
Vdd vdd33 0 3.63
Vrail rail 0 PULSE(1.8 1.628 100n 1n 1n 60n 1u)
Rrail rail 0 1k
Vs0 s0 0 0
Vs1 s1 0 0
Vclr clr 0 pwl(0 3.63 20n 3.63 20.2n 0 200n 0 200.2n 3.63)
Xdut rail s0 s1 clr vdd33 0 live sticky detector_top
Cl1 live 0 100f
Cl2 sticky 0 100f
.control
set num_threads=1
tran 0.05n 180n
meas tran threshold find v(xdut.vth) at=90n
meas tran filter_before find v(xdut.flag_f) at=90n
meas tran live_before find v(live) at=90n
meas tran sticky_before find v(sticky) at=90n
quit
.endc
.end
```

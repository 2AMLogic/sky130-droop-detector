# DR-005: decline `sky130-comparator` for the detector

- **Status**: **proposed**. Becomes ratified when the operator merges the PR
  carrying it (the ratify-by-merge path of DR-001).
- **Date**: 2026-12-25
- **Author**: Builder agent, implementing issue #355.
- **Closes**: the open item of [DR-001](DR-001-target-spec-ratification.md) (c)
  on the `sky130-comparator` candidate. It changes no spec row and no line of
  DR-001.

## Context

`reuse.lock.json` carried `2AMLogic/sky130-comparator` as `evaluate`: DR-001 (c)
asked to adopt it, or record why not, once it was simulation-validated. The
detector has since drawn and assembled its own continuous-time comparator
([`layout/comparator/`](../../layout/comparator/README.md), part of
`detector_top`).

All sibling facts below were read at
[`2AMLogic/sky130-comparator@a93e2826050100ded7cd44f65db6c08b219f66f4`](https://github.com/2AMLogic/sky130-comparator/tree/a93e2826050100ded7cd44f65db6c08b219f66f4)
(`S:` paths below are files at that commit). Nothing of the sibling was re-run
here. Its **targets** are ratified bounds; its measured figures are **its
simulated results**, not silicon.

## 1. The sibling's state

A static preamplifier followed by a clocked StrongARM-class latch, on
`nfet_01v8`/`pfet_01v8`, with ports `VDD GND CLK VINP VINN OUTP OUTN`
(`S:spec/consumers.md`,
`S:sim/comparator-decision/testbench/comparator_core.spice`).

| Sibling spec row | Target (bound) | Status at that commit | Simulation records |
|---|---|---|---|
| Offset sigma | ≤ 15 mV, 3σ | ratified, its DR-002 | schematic and extracted |
| Input-referred noise | ≤ 1.0 mV rms | ratified, its DR-002; compliance basis re-opened and re-closed by its DR-006 | schematic and extracted |
| Decision time vs. overdrive | ≤ 1.5 ns at 50 mV | ratified, its DR-005 | schematic and extracted |
| Kickback | ≤ 5 mV into 1 kΩ | ratified, its DR-002 | schematic and extracted |
| Supply / power | ≤ 750 µW average | ratified, its DR-015 | schematic and extracted |

Bounds and status: `S:README.md`, *Target specification*. Records:
`S:sim/characterization-report.md`, which indexes the files under
`S:sim/comparator-decision/records/`. So all five rows are ratified and have
simulation records, at the sibling's own conditions. This is further than
DR-001 (c) saw on 2026-10-20, when the supply row was DRAFT. **The reason to
decline is fit, not maturity.**

## 2. Fit for the detector's front end

The detector figures in this table are its **targets**
([`target-spec.md`](../target-spec.md)) unless marked simulated.

| Item | Sibling (at `a93e2826`) | Detector's own row | Fit |
|---|---|---|---|
| Clocking | `CLK` required; one reset then evaluate per decision (`S:spec/consumers.md`). Power graded at 100 MHz (`S:spec/decision-records/DR-015-supply-power-at-100mhz.md`) | No row for a clock, and no clock port: the output rows (10) and `detector_top` have none. Rows 6 and 7 bound latency (< 5 ns) and droop width (10 ns) | No. A clock source would be a new requirement |
| Supply | 1.8 V ±10 %, 1.8 V core devices (`S:README.md`, Supply / power) | Row 2: 3.3 V LDO input, 2.97–3.63 V; the monitored 1.8 V rail was rejected as the supply (DR-001 (a)) | No. It needs a new 1.8 V sub-domain independent of the monitored rail, plus level shifting |
| Input range | No input common-mode or input-range row (`S:README.md`). Benches bias both inputs about 0.9 V (`VCM = VDD / 2`, `S:sim/comparator-decision/_shared.py`) | No input-range row by that name. Rows 1 and 4 put the compared voltages near the trip points, 1.584–1.728 V, with a rail of 1.764–1.836 V before a droop | Unknown. Nothing shows the sibling working near these voltages |
| Latency | Decision time from evaluate start at +50 mV, **simulated**: 0.3475–0.5375 ns schematic, 0.5125–0.7575 ns extracted, over seven PVT points (`S:sim/characterization-report.md` §3) | Row 6: < 5 ns from full 100 mV overdrive to the flag, filter delay included | Not comparable as figures; see below |
| Supply current | See below | Row 11: < 50 µA for the whole detector, all levels enabled, flag idle, every corner | No |

**Latency.** The two quantities differ in overdrive, start event and signal
path. The sibling's figure starts at a clock edge and excludes the wait for
that edge, the filter and the flag logic. A clocked front end adds up to about
one clock period of wait, so < 5 ns needs a clock above 200 MHz (DR-001 (c)).
The sibling records no power figure above 100 MHz (DR-015 there). A droop
shorter than the period can also fall between two samples. At 100 MHz the
period equals the row 7 target width of 10 ns, and the 2 ns stretch would need
500 MHz or more. These statements about a clocked front end are design
reasoning, not simulation.

**Supply current.** Sibling figures, all **simulated** at a 1.8 V-class supply,
not at 3.3 V:

- Average power at 100 MHz, 50 % evaluate duty, +10 mV about 0.9 V, 10 fF per
  output, extracted netlist: 297.12 µW at `tt`/27 °C, 1.8 V, and 463.32 µW
  worst case at `ss`/−40 °C, 1.98 V (`S:sim/characterization-report.md` §5).
  Divided by the supply this is about 165 µA and 234 µA (arithmetic of this
  record).
- With the clock held in reset: about 51–55 µA over three corners
  (`S:sim/characterization-report.md` §5, *What else has been measured*,
  from its DR-004 probe). The reset-screen records listed there give a worst
  supply current of 42–68 µA schematic and 49–67 µA extracted over five
  corners.

A 1.8 V sub-domain fed linearly from the 3.3 V rail would draw at least the
same current from it (reasoning of this record). At 100 MHz the sibling alone
is several times row 11. Stopped in reset, where it decides nothing, its
42–68 µA would still take most or all of that budget.

For scale, the detector with its own comparator draws 42.97–46.74 µA,
**simulated** at one corner only (`tt`, 27 °C, 3.3 V,
[`tb_iq` record](../../sim/tb_iq/records/2026-12-23-tb_iq-tt.txt)). Its
latency is 2.81–3.87 ns, **simulated** at the same single corner
([`tb_latency` record](../../sim/tb_latency/records/2026-12-23-tb_latency-tt.txt)),
and 5.75–5.78 ns at a 2.97 V supply, **simulated**, which misses the row 6
target
([sizing note](../../sim/tb_threshold_mc/records/2026-12-23-sizing/README.md)).
**This record does not claim the detector's own comparator meets rows 6 or 11
over PVT.** A shortfall there does not by itself make the sibling fit.

## 3. Any other role

DR-001 (c) named one other possible role, a "regenerative second stage". The
sibling is not a bare regenerative stage: it is a complete preamplifier and
clocked latch, with a reset phase. Behind the continuous-time comparator it
would need the same clock, would add the same wait and current, and would sit
in the same 1.8 V domain. **The ratified spec contains no clocked secondary
check, or any other role that takes a clocked comparator.** No such role is
created here.

## Decision

**Decline.** Do not adopt `sky130-comparator`, as a front end or as a second
stage. The `reuse.lock.json` entry moves from `evaluate` to `kept`, and its
`decision` points here. The detector's comparator and layout are unchanged.
The comparator topology work of #90 is not decided here.

**What would reopen it.** A decision record that supersedes DR-001 (c) to
admit a clocked stage in the detector, naming its clock source and its role,
together with evidence at a named sibling commit (or a detector simulation of
that commit) that it:

1. runs from a supply the detector can provide independently of the monitored
   rail;
2. resolves correctly at input common-mode voltages near the row 4 trip points,
   over PVT;
3. meets rows 6 and 7 at the chosen clock; and
4. fits, with the rest of the detector, inside row 11.

A sibling release without a clock and in the 3.3 V device class would be a
different block, and would also justify a new evaluation.

## Alternatives considered

- **Adopt by pinned reference as a second stage.** Rejected: §3.
- **Add a 1.8 V sub-domain to host it.** Rejected: it adds a supply the
  detector does not have and does not remove the clock or the current.
- **Leave it at `evaluate`.** Rejected: the condition DR-001 (c) set
  (simulation validation) is met, so the question can be answered.

## Consequences

- The detector keeps a second comparator design in the fleet, for the reasons
  above.
- `tests/test_reuse_lock.py` now fails if a `reuse.lock.json` entry cites a
  `decision` file that does not exist.
- No finding here bears on the LDO, and no klayout-tools gap was met.

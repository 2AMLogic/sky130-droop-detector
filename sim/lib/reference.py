"""Seed and validate the biased SKY130 reference in the local ngspice fixtures.

Only the top-level instance cards in our rendered decks are considered. Each
op, tran or dc command solves a fresh operating point, including after alter.
Check the first sample of *that* analysis, not an independent op run. Keep
cold-start fixtures on the ordinary, unseeded ngspice path.
"""
import json
import math
from pathlib import Path
import re
import sys

# vref feeds the top of the tap ladder, so every tap lies below it. Under this value even
# the code-00 tap is below row 5's +/-54 mV fallback band: such a reference, dead or
# mis-started, cannot place a threshold, and its quiet flags and low current mean nothing.
FALLBACK_BAND_V = 0.054
VREF_MIN = round(max(level["v"] for level in json.loads(
    Path(__file__).with_name("levels.json").read_text())["levels"]) - FALLBACK_BAND_V, 6)


def biased(low, high, supply):
    """True when vref stays from VREF_MIN to a finite supply (False for any NaN)."""
    return math.isfinite(supply) and VREF_MIN <= low <= high <= supply


def prepare(deck, seed):
    probes = {}
    lines = []
    analysis = 0
    for line in deck.read_text().splitlines():
        fields = line.lower().split()
        if fields and fields[0].startswith("x"):
            name = fields[0]
            if fields[-1] == "detector_top":
                # vmon s0 s1 clr vdd33 gnd live sticky
                probes[name] = (name + ".xref", name + ".vref", fields[5])
            elif re.fullmatch(r"threshold_ref(_xr2_\d+)?", fields[-1]):
                # s0 s1 vdd33 gnd vref vth
                probes[name] = (name, fields[5], fields[3])
        if fields == [".control"] and seed:
            for path, _, _ in probes.values():
                lines.append(f".nodeset v({path}.vd)=1.2 v({path}.vm)=0.6")
        lines.append(line)
        if fields and fields[0] in ("op", "dc", "tran"):
            analysis += 1
            for name, (_, ref, supply) in probes.items():
                for key, node in (("vref", ref), ("vsup", supply)):
                    label = f"{key}_{name}_{analysis}"
                    lines += [f"let {label} = v({node})[0]",
                              f'echo "RESULT {label} = $&{label}"']
    if not probes or not analysis:
        sys.exit("FAIL: no reference or analysis in biased detector fixture")
    deck.write_text("\n".join(lines) + "\n")


def check(deck, log):
    expected = re.findall(r"^let vref_(\w+)_([0-9]+) =", deck.read_text(), re.M)
    values = {}
    for line in log.read_text(errors="replace").splitlines():
        match = re.fullmatch(r"RESULT ((?:vref|vsup)_\w+_\d+) = (.*)", line)
        if match:
            key, value = match.groups()
            if key in values:
                sys.exit(f"FAIL: duplicate {key} in {log.name}")
            try:
                values[key] = float(value)
            except ValueError:
                sys.exit(f"FAIL: invalid {key} in {log.name}")
    if not expected:
        sys.exit("FAIL: no vref probes in biased detector fixture")
    for name, index in expected:
        suffix = f"_{name}_{index}"
        ref = values.get("vref" + suffix, math.nan)
        supply = values.get("vsup" + suffix, math.nan)
        if not biased(ref, ref, supply):
            sys.exit(f"FAIL: {log.name} {name} analysis {index}: invalid vref {ref} V "
                     f"(expected {VREF_MIN} V to VSUP {supply} V)")
        print(f"  {log.stem} {name} analysis {index}: vref {ref:g} V, VSUP {supply:g} V")


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare(Path(sys.argv[2]), "--unseeded" not in sys.argv)
    else:
        check(Path(sys.argv[2]), Path(sys.argv[3]))

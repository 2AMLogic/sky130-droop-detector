"""Seed and validate the biased SKY130 reference and detector flag pins.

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
# A grounded pin can have a small negative solver residual. Allow one ngspice
# voltage tolerance at ground. The upper bound is the row 10 output ceiling.
FLAG_MIN = -1e-6
FLAG_MAX = 1.95


def bias_ranges(supply):
    """Bounds for both local operating points and batch DC sweeps."""
    return {"vref": (VREF_MIN, supply), "live": (FLAG_MIN, FLAG_MAX),
            "sticky": (FLAG_MIN, FLAG_MAX)}


def instances(lines):
    """Map each instance to its reference path and actual fixture nodes."""
    probes = {}
    for line in lines:
        fields = line.lower().split()
        if not fields or not fields[0].startswith("x"):
            continue
        name = fields[0]
        if fields[-1] == "detector_top":
            # vmon s0 s1 clr vdd33 gnd live sticky
            probes[name] = (name + ".xref", dict(vref=name + ".vref", vsup=fields[5],
                                                live=fields[7], sticky=fields[8]))
        elif re.fullmatch(r"threshold_ref(_xr2_\d+)?", fields[-1]):
            # s0 s1 vdd33 gnd vref vth
            probes[name] = (name, dict(vref=fields[5], vsup=fields[3]))
    return probes


def prepare(deck, seed, *, seed_npn=True):
    source = deck.read_text().splitlines()
    probes = instances(source)
    lines = []
    analysis = 0
    for line in source:
        fields = line.lower().split()
        if seed and fields == [".control"]:
            for path, nodes in probes.values():
                if seed_npn:
                    lines.append(f".nodeset v({path}.vd)=1.2 v({path}.vm)=0.6")
                if "live" in nodes:
                    lines.append(f".nodeset v({nodes['live']})=0 v({nodes['sticky']})=0")
        lines.append(line)
        if fields and fields[0] in ("op", "dc", "tran"):
            analysis += 1
            for name, (_, nodes) in probes.items():
                for key, node in nodes.items():
                    label = f"{key}_{name}_{analysis}"
                    lines += [f"let {label} = v({node})[0]",
                              f'echo "RESULT {label} = $&{label}"']
    if not probes or not analysis:
        sys.exit("FAIL: no reference or analysis in biased detector fixture")
    deck.write_text("\n".join(lines) + "\n")


def check(deck, log):
    source = deck.read_text()
    probes = instances(source.splitlines())
    expected = re.findall(r"^let vref_(\w+)_([0-9]+) =", source, re.M)
    values = {}
    for line in log.read_text(errors="replace").splitlines():
        match = re.fullmatch(r"RESULT ((?:vref|vsup|live|sticky)_x\w+_\d+) = (.*)", line)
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
        supply = values.get("vsup" + suffix, math.nan)
        _, nodes = probes[name]
        for key, (low, high) in bias_ranges(supply).items():
            if key not in nodes:
                continue
            value = values.get(key + suffix, math.nan)
            if not math.isfinite(high) or not low <= value <= high:
                rail = "VSUP " if key == "vref" else ""
                sys.exit(f"FAIL: {log.name} {name} analysis {index}: invalid {key} {value} V "
                         f"(expected {low:g} V to {rail}{high:g} V)")
        point = ", ".join(f"{'VSUP' if key == 'vsup' else key} {values[key + suffix]:g} V"
                          for key in nodes)
        print(f"  {log.stem} {name} analysis {index}: {point}")


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare(Path(sys.argv[2]), "--unseeded" not in sys.argv, seed_npn="--no-npn" not in sys.argv)
    else:
        check(Path(sys.argv[2]), Path(sys.argv[3]))

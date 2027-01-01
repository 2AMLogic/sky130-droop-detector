"""Write the DC deck behind DR-008's XM8 / XR2 choice: gen_sizing.py <netlist> <lib> <proc> <temp> <vsup>.

Every combination of comparator XM8 length and threshold_ref XR2 length is cut from the
committed detector_top.spice by changing that one length, so the rest of the circuit is the
committed one. Each XR2 gets one reference; the comparators on it share its tap (gate loads
only). Prints the deck; run_sizing.sh runs it."""
import re
import sys
from pathlib import Path

XM8 = (0.5, 0.7, 0.8, 1.0)
XR2 = (36, 35, 34, 33)


def variant(net, block, device, length):
    text = re.search(rf"^\.subckt {block} .*?^\.ends$", net, re.S | re.M)[0]
    text, n = re.subn(rf"^({device} .*? L=)[\d.]+ ", rf"\g<1>{length:g} ", text, flags=re.M)
    if n != 1:
        sys.exit(f"{device} not found once in {block}")
    return text.replace(f".subckt {block} ", f".subckt {block}_{device}_{tag(length)} ", 1)


def tag(length):
    return f"{length:g}".replace(".", "p")


def main(netlist, lib, proc, temp, vsup):
    net = Path(netlist).read_text()
    deck = ["* DR-008 sizing: comparator XM8 length against threshold_ref XR2 length, code 00",
            f'.lib "{lib}" {proc}', f'.include "{netlist}"', f".temp {temp}", "Vrail rail 0 1.8"]
    deck += [variant(net, "comparator", "XM8", a) for a in XM8]
    deck += [variant(net, "threshold_ref", "XR2", b) for b in XR2]
    points = []
    for b in map(tag, XR2):
        deck += [f"Vr{b} vr{b} 0 {vsup}", f"Xref{b} 0 0 vr{b} 0 vref{b} vth{b} threshold_ref_XR2_{b}"]
        for a in map(tag, XM8):
            k = f"m{a}_r{b}"
            points.append((k, b))
            deck += [f"V{k} v{k} 0 {vsup}", f"Xc{k} rail vth{b} v{k} 0 f{k} comparator_XM8_{a}",
                     f"Xg{k} f{k} v{k} 0 ff{k} glitch_filter"]
    deck += [".control", "op"]
    for k, b in points:
        deck += [f"let i{k} = -(i(V{k})+i(Vr{b}))*1e6", f'echo "RESULT iq_{k} = $&i{k}"']
    deck += ["dc Vrail 1.84 1.60 -0.0005", f"let half = {vsup}/2"]
    for k, _ in points:
        deck += [f"meas dc t{k} when v(ff{k})=$&half cross=1", f'echo "RESULT trip_{k} = $&t{k}"']
    print("\n".join(deck + ["quit", ".endc", ".end"]))


if __name__ == "__main__":
    main(*sys.argv[1:])

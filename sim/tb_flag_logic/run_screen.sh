#!/usr/bin/env bash
# Block-level PVT screen of design/flag_logic.spice (spec row 10): static vlim / VOH /
# VOL / supply current and maximum output at each of the 45 points of the
# detector-supply corner box, plus the limiter-bypass negative control.
# Ideal sources; a screen, not evidence for the assembled detector.
# Details: sim/lib/pvt_screen.py and sim/lib/pvt_screen.sh.
set -euo pipefail
sim="$(cd "$(dirname "$0")/.." && pwd)"
block=flag
. "$sim/lib/pvt_screen.sh"

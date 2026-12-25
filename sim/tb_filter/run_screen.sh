#!/usr/bin/env bash
# Block-level PVT screen of design/glitch_filter.spice (spec row 9): pulse-width sweep
# -> reject-width bracket at each of the 45 points of the detector-supply corner box.
# Ideal sources; a screen, not evidence for the assembled detector.
# Details: sim/lib/pvt_screen.py and sim/lib/pvt_screen.sh.
set -euo pipefail
sim="$(cd "$(dirname "$0")/.." && pwd)"
block=filter
. "$sim/lib/pvt_screen.sh"

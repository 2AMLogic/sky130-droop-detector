#!/usr/bin/env bash
# Run the installed sky130A_mr.drc with FEOL, BEOL and off-grid checks enabled
# over glitch_filter.gds and publish drc.native.report.json, the block's native
# evidence of record. The deck, options and publication belong to the shared
# runner, so this entry point and `layout/drc-native-mr.sh glitch_filter`
# regenerate the same report. Return the native verdict (0, 3 or 4).
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$script_dir/../drc-native-mr.sh" glitch_filter

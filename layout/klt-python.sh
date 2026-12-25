# Shared klt-interpreter lookup for the layout scripts and their documented recipes.
# Source it; do not execute it. Sets (unexported, caller scope):
#   KLAYOUT_DB_PY  klt's own Python: the interpreter on the klt launcher's `#!` line,
#                  which carries the klayout.db build that wrote a stream, so the same
#                  build rewrites it (layout/README.md, "refine.py").
# A `#!` line that names no executable (`#!/usr/bin/env python3`, as a uvx or pipx
# launcher writes) falls back to python3. With no klt on PATH the lookup fails, which
# aborts a `set -euo pipefail` caller before it touches a stream or a report.

KLAYOUT_DB_PY="$(head -n1 "$(command -v klt)" | sed 's/^#!//')"
if [ ! -x "$KLAYOUT_DB_PY" ]; then
  KLAYOUT_DB_PY=python3
fi

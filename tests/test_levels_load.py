"""PDK-free guard: levels_load fails closed on a malformed or non-numeric threshold table.

sim/lib/levels.sh hands nine bench drivers the ratified row 4 trip points from
sim/lib/levels.json (lv_rows, lv_v). Until issue #252 the reader took jq's rows
through a process substitution, which hid jq's exit status, and checked each
formatted voltage with a shell character class ([!0-9.]), which admits
"1..728". So a table whose first voltage was the JSON string "1..728" loaded as
`l0 1..728 0 0`, and a table with a lone "{" appended after it loaded four good
rows beside jq's parse error: both returned success. The reader now requires
one table with four rows. It checks that code, v, s0 and s1 are finite numbers
and that the three voltages are nonnegative before passing rows to the driver.

The real sim/lib/levels.sh is sourced by a `bash -euo pipefail` child that
points $sim at a scratch copy of the table, so the production reader is what
gets exercised and the repo's table is never modified. Each case prints its
rows and then REACHED; a refusal must exit 2 with a FAIL: diagnostic and
produce no output at all, so the caller cannot proceed on a partial table.
The committed table must come back as exactly the four rows and trip points
the drivers already consume, in select order. Needs bash and jq. No PDK, no klt.
"""

import json
import math
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HELPER = ROOT / "sim/lib/levels.sh"
TABLE = ROOT / "sim/lib/levels.json"
COMMITTED = TABLE.read_text(encoding="utf-8")

if shutil.which("jq") is None:
    sys.exit("levels_load reads the table with jq: none found on PATH")

DRIVER = r"""
set -euo pipefail
. "$LEVELS_SH"
levels_load
printf 'ROW %s\n' "${lv_rows[@]}"
printf 'V %s\n' "${lv_v[@]}"
echo REACHED
"""

# The driver interface: one "l<code> <v> <s0> <s1>" row per level and the four
# nominal trip points, both in select order 0..3.
ROWS = ("l0 1.728 0 0", "l1 1.692 3.3 0", "l2 1.638 0 3.3", "l3 1.584 3.3 3.3")
VOLTS = ("1.728", "1.692", "1.638", "1.584")
MISSING = object()


def load(text):
    """Run levels_load on a scratch table holding `text` (None: no table at all)."""
    with tempfile.TemporaryDirectory() as tmp:
        if text is not None:
            lib = pathlib.Path(tmp, "lib")
            lib.mkdir()
            lib.joinpath("levels.json").write_text(text, encoding="utf-8")
        env = dict(os.environ, sim=tmp, LEVELS_SH=str(HELPER))
        return subprocess.run(
            ["bash", "-c", DRIVER],
            cwd=tmp,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )


def field(run, tag):
    return [line[len(tag) + 1:] for line in run.stdout.splitlines()
            if line.startswith(tag + " ")]


def table(**first_row):
    """The committed table with the first level's fields replaced or dropped (MISSING)."""
    data = json.loads(COMMITTED)
    for key, value in first_row.items():
        if value is MISSING:
            del data["levels"][0][key]
        else:
            data["levels"][0][key] = value
    return json.dumps(data)


class LevelsLoadTest(unittest.TestCase):
    def assert_loaded(self, text):
        run = load(text)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(field(run, "ROW"), list(ROWS))
        self.assertEqual(field(run, "V"), list(VOLTS))
        self.assertEqual(run.stdout.splitlines()[-1], "REACHED")

    def assert_refused(self, text):
        run = load(text)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertIn("FAIL:", run.stderr)
        self.assertEqual(run.stdout, "")

    def test_committed_table_loads_in_select_order(self):
        self.assert_loaded(COMMITTED)

    def test_unreadable_table_is_refused(self):
        self.assert_refused(None)

    def test_string_voltage_is_refused(self):
        # The issue's first fixture: jq's interpolation of a JSON string printed
        # "1..728", which passed the [!0-9.] character check.
        self.assert_refused(table(v="1..728"))

    def test_trailing_garbage_after_a_complete_table_is_refused(self):
        # The issue's second fixture: jq printed the four rows, then a parse error
        # that the process substitution swallowed.
        self.assert_refused(COMMITTED + "{")

    def test_exactly_one_table_is_required(self):
        self.assert_refused("")
        self.assert_refused(COMMITTED + COMMITTED)
        # jq can recover from a field error in one input and succeed on the next.
        for key in ("code", "v", "s0", "s1"):
            with self.subTest(field=key):
                self.assert_refused(table(**{key: "bad"}) + "\n" + COMMITTED)

        rows = json.loads(COMMITTED)["levels"]
        first = json.dumps({"levels": rows[:2]})
        second = json.dumps({"levels": rows[2:]})
        self.assert_refused(first + "\n" + second)

    def test_levels_must_be_an_array(self):
        rows = json.loads(COMMITTED)["levels"]
        self.assert_refused(json.dumps({"levels": {row["code"]: row for row in rows}}))

    def test_voltages_must_be_nonnegative(self):
        for key in ("v", "s0", "s1"):
            with self.subTest(field=key):
                self.assert_refused(table(**{key: -0.1}))

    def test_row_count_requirement_is_retained(self):
        data = json.loads(COMMITTED)
        for rows in (data["levels"][:3], data["levels"] + [data["levels"][0]]):
            with self.subTest(rows=len(rows)):
                data["levels"] = rows
                self.assert_refused(json.dumps(data))

    def test_fields_must_be_finite_numbers(self):
        bad_values = (
            ("string", "3.3"),
            ("bool", True),
            ("null", None),
            ("missing", MISSING),
            # json.dumps emits these as bare literals, which jq accepts as numbers.
            ("NaN", math.nan),
            ("Infinity", math.inf),
            ("-Infinity", -math.inf),
        )
        for key in ("code", "v", "s0", "s1"):
            for label, bad in bad_values:
                with self.subTest(field=key, value=label):
                    self.assert_refused(table(**{key: bad}))


if __name__ == "__main__":
    unittest.main(verbosity=2)

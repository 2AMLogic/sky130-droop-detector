"""Exercise the bench driver's validate-then-record sequence without ngspice or a PDK."""

import subprocess
import tempfile
import unittest
from pathlib import Path

HELPER = Path(__file__).resolve().parents[1] / "sim/lib/ngspice_run.sh"
DRIVER = """
set -euo pipefail
source "$1"
RESULT_LOG=ngspice.log
NGSPICE_CTX="(test bench)"
require_results "$RESULT_LOG" reference vmin
get vmin > record
"""


class RequireResultsTest(unittest.TestCase):
    def check_record(self, lines, expected=None):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp, "ngspice.log")
            log.write_bytes(("RESULT reference = 1\n" + lines).encode())
            record = Path(tmp, "record")
            record.write_bytes(b"previous record\n")
            run = subprocess.run(
                ["bash", "-c", DRIVER, "bench", HELPER],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if expected is None:
                self.assertEqual(run.returncode, 3, run.stderr)
                self.assertIn("FAIL:", run.stderr)
                self.assertIn("vmin", run.stderr)
                self.assertIn("(test bench)", run.stderr)
                self.assertEqual(record.read_bytes(), b"previous record\n")
            else:
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(record.read_bytes(), (expected + "\n").encode())

    def test_complete_numbers_are_recorded_verbatim(self):
        for value in ("0", "-1.5", "+2", ".5", "3.", "1e-9", "-4.2E+3", "1.234567e-09"):
            with self.subTest(value=value):
                self.check_record(f"RESULT vmin = {value}\n", value)

    def test_malformed_values_preserve_existing_record(self):
        for value in (
            "-nan",
            "nan",
            "inf",
            "1.2oops",
            "1.2e",
            ".",
            "--1",
            "",
            "1 V",
            "1 ",
            "1\t",
            "1\r",
            "1\0",
        ):
            with self.subTest(value=value):
                self.check_record(f"RESULT vmin = {value}\n")

    def test_first_matching_line_decides(self):
        for suffix in (" bad", "", "\r", "\t2", "2"):
            with self.subTest(suffix=suffix):
                self.check_record(f"RESULT vmin ={suffix}\nRESULT vmin = 2\n")
        # More than a pipe buffer of duplicates must not break extraction under pipefail.
        self.check_record("RESULT vmin = 2\n" + "RESULT vmin = bad\n" * 8192, "2")

    def test_key_prefix(self):
        self.check_record("RESULT vmin_live = 7\n")
        self.check_record("RESULT vmin_live = 7\nRESULT vmin = 2\n", "2")


if __name__ == "__main__":
    unittest.main()

"""Exercise the reference, accuracy and idle-current runners without a PDK.

Check rendered timing and voltages, and rejection of invalid inputs, incomplete
results and non-idle flags. The simulator double only emits keys present in the deck.
"""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS_RECORD = "previous record\n"

NGSPICE = r"""#!/usr/bin/env python3
import os
from pathlib import Path
import re
import sys

if sys.argv[1:] == ["--version"]:
    print("ngspice-47 (test)")
    sys.exit(0)

deck = Path(sys.argv[4]).read_text()
Path(os.environ["TEST_DECK"]).write_text(deck)
with Path(sys.argv[3]).open("w") as log:
    for key in re.findall(r'^echo "RESULT (\w+) = ', deck, re.MULTILINE):
        value = 0
        if key.startswith("vtrip_l"):
            value = (1.81, 1.77, 1.71, 1.66)[int(key.split("_")[1][1:])]
        if key == os.environ.get("FLAG_KEY"):
            value = os.environ["FLAG_V"]
        print(f"RESULT {key} = {value}", file=log)
"""

KLT = """#!/bin/sh
case "$1" in
  pdk) printf 'root: %s\\n' "$PDK_ROOT" ;;
  --version) echo 'klt 0.8.0 (test)' ;;
  *) exit 2 ;;
esac
"""


class ReferenceBenchTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        scratch = Path(temporary.name)
        pin = json.loads((ROOT / "sim/pdk.json").read_text())
        pdk = scratch / pin["variant"]
        lib = pdk / "libs.tech/combined/sky130.lib.spice"
        lib.parent.mkdir(parents=True)
        lib.write_text("* test library\n")
        (pdk / "SOURCES").write_text(pin["sources_line"] + "\n")
        for name, script in (("ngspice", NGSPICE), ("klt", KLT)):
            tool = scratch / name
            tool.write_text(script)
            tool.chmod(0o755)
        self.deck = scratch / "deck.spice"
        self.record = scratch / "record.txt"
        self.env = {
            "PATH": f"{scratch}:{os.environ['PATH']}",
            "PDK_ROOT": str(scratch),
            "RECORD": str(self.record),
            "TEST_DECK": str(self.deck),
        }

    def run_bench(self, bench, **overrides):
        self.record.write_text(PREVIOUS_RECORD)
        return subprocess.run(
            ["bash", str(ROOT / "sim" / bench / "run.sh")],
            env={**self.env, **overrides}, text=True, capture_output=True, timeout=10,
        )

    def assert_rejected(self, result, message):
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertEqual(self.record.read_text(), PREVIOUS_RECORD)

    def test_accuracy_holds_above_trip_before_narrow_sweep(self):
        result = self.run_bench("tb_threshold_accuracy",
                                VSUP="3.63", RAMP_START="182e-2", RAMP_END="1.6400")
        self.assertEqual(result.returncode, 0, result.stderr)
        deck = self.deck.read_text()
        self.assertIn("PWL(0 1.82 20u 1.82 200u 1.64)", deck)
        self.assertIn("tran 50n 200u\n", deck)
        for code in range(4):
            self.assertIn(f"idle_max_l{code} max v(l{code}) from=2u to=20u", deck)
            self.assertIn(f"when v(l{code})=0.9 rise=1 td=20u", deck)
        record = self.record.read_text()
        self.assertIn("hold at 1.82 V for 20 us", record)
        self.assertIn("ramp to 1.64 V over 180 us (1 mV/us", record)
        self.assertIn("NO MARGIN", record)

    def test_accuracy_rejects_ambiguous_or_non_descending_endpoints(self):
        for start, end in (("1.82", "1.8199m"), ("1.82V", "1.64"),
                           ("", "1.64"), ("1.82", ""), ("1.82", "NaN"),
                           ("1.82", "1,64"), ("1e309", "1.64"), ("1.64", "1.64"),
                           ("1.82000000000000001", "1.82"), ("1.64", "1.82")):
            with self.subTest(start=start, end=end):
                result = self.run_bench("tb_threshold_accuracy", VSUP="3.63",
                                        RAMP_START=start, RAMP_END=end)
                self.assert_rejected(result, "RAMP_")
                self.assertFalse(self.deck.exists())

    def test_idle_limit_is_inclusive_for_each_flag_check(self):
        for bench, key in (("tb_threshold_accuracy", "idle_max_l0"),
                           ("tb_iq", "idle_max_l0"), ("tb_iq", "sticky_max_l0")):
            with self.subTest(bench=bench, key=key):
                result = self.run_bench(bench, FLAG_KEY=key, FLAG_V="0.36")
                self.assertEqual(result.returncode, 0, result.stderr)
                result = self.run_bench(bench, FLAG_KEY=key, FLAG_V="0.36001")
                self.assert_rejected(result, "VOL > 0.36 V")

    def test_current_uses_the_same_parsed_voltage_in_deck_and_record(self):
        for overrides, expected in (({}, "1.8"), ({"RAIL_V": "18e-1"}, "1.8"),
                                    ({"RAIL_V": "1.9"}, "1.9")):
            with self.subTest(overrides=overrides):
                result = self.run_bench("tb_iq", **overrides)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"Vrail rail 0 {expected}\n", self.deck.read_text())
                self.assertIn(f"IDEAL DC SOURCE at {expected} V;", self.record.read_text())

    def test_current_rejects_invalid_voltage_before_simulating(self):
        for rail in ("18e−1", "1.8m", "1.8 V", "1,8", "", "NaN", "inf", "1e309", "1e-999"):
            with self.subTest(rail=rail):
                result = self.run_bench("tb_iq", VSUP="3.63", RAIL_V=rail)
                self.assert_rejected(result, "RAIL_V must be a finite decimal voltage")
                self.assertFalse(self.deck.exists())

    def test_current_rejects_a_high_or_missing_sticky_result_at_each_code(self):
        for code in range(4):
            key = f"sticky_max_l{code}"
            with self.subTest(code=code):
                result = self.run_bench("tb_iq", FLAG_KEY=key, FLAG_V="1.69708")
                self.assert_rejected(result, f"in the averaging window, level {code}")
                self.assertIn("sticky flag not idle", result.stderr)
                self.assertIn(f"{key} max v(st{code}) from=20u to=40u", self.deck.read_text())
                result = self.run_bench("tb_iq", NEGCTL_DROP=key)
                self.assert_rejected(result, f"missing or invalid '{key}'")

    def test_reference_rejects_malformed_supply_before_simulating(self):
        for supply in ("3,63", "3.63V", "0", "-3.63", ""):
            with self.subTest(supply=supply):
                result = self.run_bench("tb_ref_droop", VSUP=supply)
                self.assert_rejected(result, "VSUP must be a positive decimal voltage")
                self.assertFalse(self.deck.exists())

    def test_reference_requires_middle_taps_in_both_perturbations(self):
        result = self.run_bench("tb_ref_droop", VSUP="3.63")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("alter Vdd dc = 3.63", self.deck.read_text())
        for tag in ("rail", "supply"):
            for code in (1, 2):
                key = f"vtrip_l{code}_{tag}"
                with self.subTest(key=key):
                    result = self.run_bench("tb_ref_droop", VSUP="3.63", NEGCTL_DROP=key)
                    self.assert_rejected(result, f"missing or invalid '{key}'")


if __name__ == "__main__":
    unittest.main()

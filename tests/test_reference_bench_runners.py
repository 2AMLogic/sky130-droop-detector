"""Exercise the reference, accuracy and idle-current runners and DR-007/008 evidence without a PDK.

Check rendered timing and voltages, and rejection of invalid inputs, incomplete
results and non-idle flags. The simulator double only emits keys present in the deck.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS_RECORD = "previous record\n"

NGSPICE = r"""#!/usr/bin/env python3
import json
import os
from pathlib import Path
import re
import sys

if sys.argv[1:] == ["--version"]:
    print("ngspice-47 (test)")
    sys.exit(0)

deck = Path(sys.argv[4]).read_text()
values = json.loads(os.environ.get("TEST_VALUES", "{}"))
deck = deck.replace("foreach node vref vth\n", "")
for node in ("vref", "vth"):
    deck += "".join(f'\necho "RESULT {node}_{k} = 0"' for k in ("base", "min_mv", "max_mv", "end_mv") if "{$node}_base" in deck)
Path(os.environ["TEST_DECK"]).write_text(deck)
if Path(sys.argv[4]).stem == "loaded":
    Path(os.environ["TEST_DECK"]).with_suffix(".loaded").write_text(deck)
for copy in re.findall(r"^\.include (\S*/res_\w+\.spice)$", deck, re.MULTILINE):
    Path(os.environ["TEST_MODELS"]).write_text(Path(copy).read_text())
with Path(sys.argv[3]).open("w") as log:
    for temp in re.findall(r"^\.temp (\S+)", deck, re.MULTILINE):
        if not re.fullmatch(r"[+-]?[\d.]+", temp):  # as ngspice-47 does, before exiting 0
            print(f"Warning: Could not set temperature to {temp}", file=log)
    for key in re.findall(r'^echo "RESULT (\w+) = ', deck, re.MULTILINE):
        if key.startswith("vsup_"):
            value = 3.3
        elif key.startswith("vref_x"):
            value = 1.88
        else:
            value = values.get(key, 0)
        if key == os.environ.get("BAD_REF") and Path(sys.argv[3]).stem == os.environ.get("BAD_LEG"):
            if "BAD_VALUE" not in os.environ:
                continue
            value = os.environ["BAD_VALUE"]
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
        lib.write_text("".join(f".lib {s}\n.include test_model.spice\n.endl {s}\n"
                               for s in ("tt", "ss", "fs_hh", "ff_ll")))
        (lib.parent / "test_model.spice").write_text("* test model\n")
        (pdk / "SOURCES").write_text(pin["sources_line"] + "\n")
        for name, script in (("ngspice", NGSPICE), ("klt", KLT)):
            tool = scratch / name
            tool.write_text(script)
            tool.chmod(0o755)
        self.deck = scratch / "deck.spice"
        self.record = scratch / "record.txt"
        self.models = scratch / "models.spice"
        self.env = {
            "PATH": f"{scratch}:{os.environ['PATH']}",
            "PDK_ROOT": str(scratch),
            "RECORD": str(self.record),
            "TEST_DECK": str(self.deck),
            "TEST_MODELS": str(self.models),
        }

    def run_bench(self, bench, script="run.sh", **overrides):
        self.record.write_text(PREVIOUS_RECORD)
        return subprocess.run(
            ["bash", str(ROOT / "sim" / bench / script)],
            env={**self.env, **overrides}, text=True, capture_output=True, timeout=10,
        )

    def assert_rejected(self, result, message):
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertEqual(self.record.read_text(), PREVIOUS_RECORD)

    def test_biased_fixtures_seed_and_record_each_reference(self):
        for bench in ("tb_false_flag", "tb_iq", "tb_threshold_accuracy"):
            with self.subTest(bench=bench):
                result = self.run_bench(bench)
                self.assertEqual(result.returncode, 0, result.stderr)
                deck = self.deck.read_text()
                for i in range(4):
                    self.assertIn(f".nodeset v(x{i}.xref.vd)=1.2 v(x{i}.xref.vm)=0.6", deck)
                    self.assertIn(f"let vref_x{i}_1 = v(x{i}.vref)[0]", deck)
                    self.assertIn(f"let vsup_x{i}_1 = v(vd{i})[0]", deck)
                    self.assertIn(f".nodeset v(l{i})=0 v(st{i})=0", deck)
                    self.assertIn(f"let live_x{i}_1 = v(l{i})[0]", deck)
                    self.assertIn(f"let sticky_x{i}_1 = v(st{i})[0]", deck)
                    legs = ("env", "net") if bench == "tb_false_flag" else ("ngspice",)
                    for leg in legs:
                        self.assertIn(f"{leg} x{i} analysis 1: vref 1.88 V, VSUP 3.3 V", self.record.read_text())

    def test_quiet_flags_do_not_excuse_invalid_reference(self):
        for bench, leg, copy, value in (
                ("tb_false_flag", "net", "x0", "4.212"),
                ("tb_false_flag", "env", "x1", "-0.01"),
                ("tb_threshold_accuracy", "ngspice", "x2", "nan"),
                ("tb_iq", "ngspice", "x3", None)):
            with self.subTest(bench=bench, leg=leg, copy=copy):
                args = {} if value is None else {"BAD_VALUE": value}
                result = self.run_bench(bench, BAD_REF=f"vref_{copy}_1", BAD_LEG=leg, **args)
                self.assert_rejected(result, f"{leg}.log {copy} analysis 1: invalid vref")

        self.assert_rejected(self.run_bench("tb_iq", NEGCTL_DROP="vref_x0_1"), "invalid vref")

    def test_physical_reference_does_not_excuse_impossible_flag_starts(self):
        for bench, script, leg, copy in (
                ("tb_supply_headroom", "run_recovery.sh", "ngspice", "xdut"),
                ("tb_false_flag", "run.sh", "net", "x2"),
                ("tb_iq", "run.sh", "ngspice", "x3")):
            for pin in ("live", "sticky"):
                for value in ("565.7", "-565.7", "1.9501", "nan", None):
                    with self.subTest(bench=bench, pin=pin, value=value):
                        args = {} if value is None else {"BAD_VALUE": value}
                        result = self.run_bench(bench, script, BAD_REF=f"{pin}_{copy}_1", BAD_LEG=leg, **args)
                        self.assert_rejected(result, f"{leg}.log {copy} analysis 1: invalid {pin}")
        # The DC sanity check permits an asserted latch. The bench separately
        # grades the event window after clear.
        result = self.run_bench("tb_iq", TEST_VALUES='{"live_x0_1": -1e-6, "sticky_x0_1": 1.95}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("live -1e-06 V, sticky 1.95 V", self.record.read_text())

    def test_dead_reference_cannot_earn_a_quiet_or_low_current_record(self):
        """PR #403: with the output branch open, vref sat at 21 uV and two benches still passed."""
        quiet = json.dumps({"tap_before": 1.725, "tap_peak": 1.759, "tap_end": 1.725})
        for bench, script, leg, copies in (
                ("tb_iq", "run.sh", "ngspice", ("x0", "x1", "x2", "x3")),
                ("tb_threshold_accuracy", "run.sh", "ngspice", ("x0", "x3")),
                ("tb_false_flag", "run.sh", "env", ("x2",)), ("tb_false_flag", "run.sh", "net", ("x1",)),
                ("tb_supply_headroom", "run_recovery.sh", "ngspice", ("xdut",))):
            for copy in copies:
                args = {"BAD_REF": f"vref_{copy}_1", "BAD_LEG": leg, "TEST_VALUES": quiet}
                for value in ("0", "2.102e-05", "1.6739"):
                    with self.subTest(bench=bench, script=script, copy=copy, value=value):
                        result = self.run_bench(bench, script, BAD_VALUE=value, **args)
                        self.assert_rejected(result, f"{leg}.log {copy} analysis 1: invalid vref")
                        self.assertIn("expected 1.674 V to VSUP 3.3 V", result.stderr)
                with self.subTest(bench=bench, script=script, copy=copy, value="limit"):
                    result = self.run_bench(bench, script, BAD_VALUE="1.674", **args)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_resistor_split_moves_only_the_named_lines(self):
        lib = Path(self.env["PDK_ROOT"]) / json.loads((ROOT / "sim/pdk.json").read_text())["variant"] \
            / "libs.tech/combined/sky130.lib.spice"
        lib.write_text(".lib ss\n.include continuous/parameters_res_nom.spice\n"
                       ".include test_model.spice\n.endl ss\n")
        files = {side: lib.parent / f"continuous/parameters_res_{side}.spice" for side in ("nom", "low", "high")}
        files["nom"].parent.mkdir()
        for side, path in files.items():
            path.write_text("".join(f".param {name} = {side}_{name}\n" for name in
                                    ("sw_sky130_fd_pr__res_xhigh_po_rs", "sw_rdn", "sw_pw_rs", "sw_other")))
        bench, script = "tb_threshold_accuracy", "run_resistor_split.sh"
        values = {"vref": 1.865, "tap": 1.712, "vd": 1.196, "id21": 1, "id23": 9, "vds23": 0.14, "vdsat23": 0.16}
        values = json.dumps(values)
        result = self.run_bench(bench, script, TEST_VALUES=values)
        self.assertEqual(result.returncode, 0, result.stderr)
        record = self.record.read_text()
        for case in ("nominal", "sheet_low", "sheet_high", "npn_low", "npn_high"):
            self.assertRegex(record, rf"(?m)^  {case} *: vref 1\.86500 V \(\+0\.00 mV\)")
        for side, path in files.items():  # the substituted files are hashed beside the nominal one
            self.assertIn(hashlib.sha256(path.read_bytes()).hexdigest(), record)
        # The last deck is npn_high: both npn lines move, the sheet and everything else stay nominal.
        self.assertIn(f".include {lib.parent}/test_model.spice\n", self.deck.read_text())
        self.assertEqual(self.models.read_text().split("\n")[:4],
                         [".param sw_sky130_fd_pr__res_xhigh_po_rs = nom_sw_sky130_fd_pr__res_xhigh_po_rs",
                          ".param sw_rdn = high_sw_rdn", ".param sw_pw_rs = high_sw_pw_rs",
                          ".param sw_other = nom_sw_other"])
        for key in json.loads(values):
            self.assert_rejected(self.run_bench(bench, script, TEST_VALUES=values, NEGCTL_DROP=key),
                                 f"missing or invalid '{key}'")
        files["low"].write_text(files["nom"].read_text())  # a case that moves nothing is not a case
        self.assert_rejected(self.run_bench(bench, script, TEST_VALUES=values), "is not one line that differs")

    def test_screen_rejects_bad_operating_point_on_second_copy_or_analysis(self):
        for script, leg, key in (("run_npn.sh", "1", "vref_xref_1"), ("run_sizing.sh", "ngspice", "vref_xref33_2")):
            with self.subTest(script=script):
                result = self.run_bench("tb_threshold_accuracy", script, BAD_REF=key, BAD_LEG=leg, BAD_VALUE="4")
                self.assert_rejected(result, "invalid vref")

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

    def test_a_temperature_ngspice_ignores_is_not_recorded(self):
        """A bench run directly, without run_points.sh, must not record a corner it did not run."""
        for bench, script in (("tb_iq", "run.sh"), ("tb_threshold_accuracy", "run.sh"),
                              ("tb_threshold_accuracy", "run_sizing.sh")):
            with self.subTest(bench=bench, script=script):
                self.assertEqual(self.run_bench(bench, script, TEMP_C="-40").returncode, 0)
                self.assert_rejected(self.run_bench(bench, script, TEMP_C="m40"), "ignored the deck temperature")
                self.assert_rejected(self.run_bench(bench, script, TEMP_C=" "), "blank .temp")

    def test_sizing_requires_a_current_and_a_trip_for_every_pair(self):
        """A dropped echo must fail, not print the pair with a zero (PR #403 review)."""
        bench, script = "tb_threshold_accuracy", "run_sizing.sh"
        result = self.run_bench(bench, script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(re.findall(r"^  XM8 L=.* idle .* trip ", self.record.read_text(), re.M)), 16)
        for key in ("iq_m0p8_r33", "trip_m0p8_r33", "iq_m0p5_r36", "trip_m1_r34"):
            with self.subTest(key=key):
                self.assert_rejected(self.run_bench(bench, script, NEGCTL_DROP=key),
                                     f"missing or invalid '{key}'")

    def test_npn_screen_requires_every_result_and_marks_a_limit_miss(self):
        bench, script = "tb_threshold_accuracy", "run_npn.sh"
        passing = {"trip": 1.73, "tap": 1.72, "idle": 48, "flag": 0}
        for moved, marks in (({}, ()), ({"idle": 50}, ("NOT UNDER 50 uA",)),
                             ({"trip": 1.7551}, ("OUTSIDE 1.701 to 1.755 V",)), ({"flag": 3.3}, ("FLAG NOT IDLE",))):
            with self.subTest(moved=moved):
                result = self.run_bench(bench, script, TEST_VALUES=json.dumps({**passing, **moved}))
                self.assertEqual(result.returncode, 0, result.stderr)
                rows = re.findall(r"^  tt .*", self.record.read_text(), re.M)
                self.assertEqual(len(rows), 3)
                for mark in ("NOT UNDER 50 uA", "OUTSIDE 1.701 to 1.755 V", "FLAG NOT IDLE"):
                    self.assertEqual(all(mark in row for row in rows), mark in marks, mark)
        for key in passing:
            with self.subTest(key=key):
                self.assert_rejected(self.run_bench(bench, script, NEGCTL_DROP=key), f"missing or invalid '{key}'")

    def test_npn_screen_refuses_anything_but_one_value_per_scalar(self):
        """TEMP_C=' ' made no points, skipped every check and replaced the record with 0 runs (PR #403 review)."""
        for name, values in (("TEMP_C", (" ", "27 125", "m40", "27\n")), ("VSUP", (" ", "2.97 3.3", "0", "-3.3", "3p3")),
                             ("PROC", (" ", "tt ff", "FF", "tt\n"))):
            for value in values:
                with self.subTest(name=name, value=value):
                    self.deck.unlink(missing_ok=True)
                    result = self.run_bench("tb_threshold_accuracy", "run_npn.sh", **{name: value})
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn(f"FAIL: {name} ", result.stderr)
                    self.assertEqual(self.record.read_text(), PREVIOUS_RECORD)
                    self.assertFalse(self.deck.exists())

    def test_recovery_grades_both_flags_and_refuses_an_out_of_range_sag(self):
        """PR #403: a tap overshoot on supply recovery latched a false flag with both rails in range."""
        bench, script = "tb_supply_headroom", "run_recovery.sh"
        quiet = {"tap_before": 1.725, "tap_peak": 1.759, "tap_end": 1.725}
        for moved, status, verdict in (({}, 0, "QUIET"), ({"live_max": 0.37}, 4, "FALSE FLAG"),
                                       ({"sticky_max": 1.67}, 4, "FALSE FLAG"),
                                       ({"sticky_before": 1.67}, 4, "NOT IDLE BEFORE THE SAG")):
            with self.subTest(moved=moved):
                result = self.run_bench(bench, script, TEST_VALUES=json.dumps({**quiet, **moved}))
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertIn(f"verdict: {verdict}\n", self.record.read_text())
        self.assertIn("PWL(0 3.3 90n 3.3 100n 3.0000 200n 3.0000 210n 3.3)", self.deck.read_text())
        self.assertIn("tran 0.1n 4000n 0 0.2n\n", self.deck.read_text())
        # A longer hold moves the recovery edge, the overshoot window and the stop time with it.
        for hold, rise, back, stop in ((1000, 1100, 1110, 4100), (5000, 5100, 5110, 8100)):
            with self.subTest(hold=hold):
                result = self.run_bench(bench, script, HOLD_NS=str(hold), TEST_VALUES=json.dumps(quiet))
                self.assertEqual(result.returncode, 0, result.stderr)
                deck = self.deck.read_text()
                self.assertIn(f"PWL(0 3.3 90n 3.3 100n 3.0000 {rise}n 3.0000 {back}n 3.3)", deck)
                self.assertIn(f"tran 0.1n {stop}n 0 0.2n\n", deck)
                self.assertIn(f"tap_peak max v(xdut.vth) from={rise}n to={stop}n\n", deck)
                for flag in ("live", "sticky"):
                    self.assertIn(f"{flag}_max max v({flag}) from=85n to={stop}n\n", deck)
                self.assertIn(f"recovering at {rise}-{back} ns", self.record.read_text())
        for key in ("tap_peak", "live_max", "sticky_max", "sticky_end"):
            self.assert_rejected(self.run_bench(bench, script, NEGCTL_DROP=key), f"missing or invalid '{key}'")
        for env in ({"VSUP": "2.97"}, {"VSUP": "3.7"}, {"SAG": " "}, {"TEMP_C": " "}, {"PROC": "FF"}, {"RAIL_V": ""},
                    {"HOLD_NS": ""}, {"HOLD_NS": "0"}, {"HOLD_NS": "1e3"}, {"HOLD_NS": "20001"}):
            with self.subTest(env=env):
                result = self.run_bench(bench, script, **env)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(self.record.read_text(), PREVIOUS_RECORD)

    def test_recovery_accepts_correlated_process_sections(self):
        for section in ("fs_hh", "ff_ll"):
            result = self.run_bench("tb_supply_headroom", "run_recovery.sh", PROC=section,
                                    VSUP="3.63", TEMP_C="125", SAG="0.66")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f'sky130.lib.spice" {section}\n', self.deck.read_text())
            self.assertIn(f"corner {section}, 125 C", self.record.read_text())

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

    # A start-up that passes every check of run_loaded.sh; each test below moves one value.
    STARTUP = {"rail_before": 1.8, "rail_after": 0.9, "vref_base": 1.88, "vth_base": 1.72,
               "ready_ref": 1.88, "ready_ref_max": 1.88, "ready_tap": 1.72, "settled_ref": 1.88,
               "settled_tap": 1.72, "ramp_live_min": 1.5, "latched_min": 1.5,
               "live_peak": 1.95, "sticky_peak": 1.95}

    def run_startup(self, moved=None, **overrides):
        return self.run_bench("tb_ref_droop", "run_loaded.sh",
                              TEST_VALUES=json.dumps({**self.STARTUP, **(moved or {})}), **overrides)

    def test_loaded_and_cold_legs_use_the_same_requested_corner(self):
        result = self.run_startup(PROC="ss", TEMP_C="125")
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in (self.deck.with_suffix(".loaded"), self.deck):
            self.assertIn('sky130.lib.spice" ss\n', path.read_text())
            self.assertIn(".temp 125\n", path.read_text())
        self.assertIn("ss, 125 C", self.record.read_text())
        self.assertNotIn(".nodeset", self.deck.read_text())
        self.assertIn(".nodeset v(live)=0 v(sticky)=0", self.deck.with_suffix(".loaded").read_text())
        result = self.run_startup(PROC="SS")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(self.record.read_text(), PREVIOUS_RECORD)

    def test_startup_bounds_pin_peaks_and_both_sides_of_readiness(self):
        result = self.run_startup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("row 10 checks: pass", self.record.read_text())
        self.assertNotIn("\n.nodeset", self.deck.read_text())  # start from zero without help
        for key, value in (("live_peak", 1.951), ("sticky_peak", 1.951),
                           ("ready_ref_max", 1.88 * 1.051), ("ready_ref", 1.88 * 0.949)):
            with self.subTest(key=key):
                result = self.run_startup({key: value})
                self.assertEqual(result.returncode, 4, result.stderr)
                self.assertIn("row 10 checks: fail", self.record.read_text())
                self.assert_rejected(self.run_startup(NEGCTL_DROP=key), f"missing or invalid '{key}'")

    def test_startup_pin_gain_control_scales_both_pins_behind_their_loads(self):
        self.assertEqual(self.run_startup().returncode, 0)
        self.assertIn(" live sticky detector_top\n", self.deck.read_text())
        self.assertEqual(self.run_startup(NEGCTL_PIN_GAIN="1.5").returncode, 0)
        deck = self.deck.read_text()
        for line in (" pin_live pin_sticky detector_top", "Elive live 0 pin_live 0 1.5",
                     "Esticky sticky 0 pin_sticky 0 1.5", "Cl pin_live 0 100f", "Cs pin_sticky 0 100f"):
            self.assertIn(line + "\n", deck)
        self.assert_rejected(self.run_startup(NEGCTL_PIN_GAIN="1.5x"), "NEGCTL_PIN_GAIN")


class DecisionBaselineTest(unittest.TestCase):
    def setUp(self):
        self.dr = ROOT / "spec/decision-records/DR-007-threshold-reference-supply-sensitivity.md"
        self.decision = self.dr.read_text()
        # The redesign in #90 will still be compared to this DR-006 detector.
        nominal = (ROOT / "sim/tb_iq/records/2026-12-26-tb_iq-tt-r5.txt").read_text()
        self.pin, = re.findall(r"^netlist_sha256: ([0-9a-f]{64})  design/detector_top\.spice$", nominal, re.M)
        self.assertIn(f"SHA-256 `{self.pin}`", self.decision)

    def table_rows(self, bench):
        rows = {}
        for line in self.decision.splitlines():
            if line.lstrip().startswith("|") and f"(../../sim/{bench}/records/" in line:
                supply_cell, *cells = [c.strip() for c in line.strip().strip("|").split("|")]
                supply = format(float(supply_cell.removesuffix(" V")), "g")
                self.assertNotIn(supply, rows)
                rows[supply] = cells
        self.assertEqual(set(rows), {"2.97", "3.3", "3.63"})
        return rows

    def read_citation(self, cell, bench, supply):
        link = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", cell)
        self.assertIsNotNone(link, cell)
        label, path = link.groups()
        record = (self.dr.parent / path).read_text()
        self.assertIn(f"netlist_sha256: {self.pin}  design/detector_top.spice", record.splitlines(), path)
        self.assertIn(f"sim/{bench}/{bench}.spice; corner tt, 27 C, detector supply {supply} V", record, path)
        return label, record

    def test_trip_sweep_and_nominal_rail_hold(self):
        bench = "tb_threshold_accuracy"
        for supply, cells in self.table_rows(bench).items():
            with self.subTest(supply=supply):
                trip, record = self.read_citation(cells[0], bench, supply)
                self.assertIn("hold at 1.9 V", record)
                self.assertIn(f"  vtrip_l0 = {trip};", record)
        hold, = re.findall(r"\[1\.8 V hold transcript\]\([^)]+\)", self.decision)
        _, record = self.read_citation(hold, bench, "3.63")
        self.assertIn("RAMP_START=1.8", record)
        self.assertIn("FAIL: live flag not idle (VOL > 0.36 V) before the ramp, level 0", record.splitlines())
        self.assertIn("exit: 3", record.splitlines())

    def test_idle_current_at_specified_and_diagnostic_rails(self):
        for supply, cells in self.table_rows("tb_iq").items():
            self.assertEqual(len(cells), 2)
            for rail, cell in zip(("1.8", "1.9"), cells):
                with self.subTest(supply=supply, rail=rail):
                    label, record = self.read_citation(cell, "tb_iq", supply)
                    if (supply, rail) == ("3.63", "1.8"):
                        self.assertIn("Unmeasured", label)
                        self.assertIn("RAIL_V=1.8", record)
                        self.assertIn("FAIL: live flag not idle (VOL > 0.36 V) in the averaging window, level 0",
                                      record.splitlines())
                        self.assertIn("exit: 3", record.splitlines())
                        self.assertNotIn("iq_code0 =", record)
                    else:
                        self.assertIn(f"IDEAL DC SOURCE at {rail} V;", record)
                        self.assertIn(f"  iq_code0 = {label.replace('µA', 'uA')};", record)


class OutputBranchDecisionTest(unittest.TestCase):
    def test_dr008_trial_compares_matched_detector_records(self):
        dr = ROOT / "spec/decision-records/DR-008-threshold-reference-output-branch.md"
        clause = dr.read_text().split("## Decision\n", 1)[1].split("\n2. ", 1)[0]
        header, _, trip, current = [line for line in clause.splitlines() if line.lstrip().startswith("|")]
        # These are the two historical detector sizings, even after another resize.
        pins = re.findall(r"([0-9a-f]{8})…", header)
        self.assertEqual(pins, ["5fb1374d", "711d3396"])
        for row, bench, key, process, supply in (
            (trip, "tb_threshold_accuracy", "vtrip_l0", "ss", 3.30),
            (current, "tb_iq", "iq_code0", "tt", 3.63),
        ):
            with self.subTest(bench=bench):
                self.assertIn(f"{process}, {supply:.2f} V", row)
                corner = f"{process}, 125 C, detector supply {supply:g} V"
                links = re.findall(rf"\[([^\]]+)\]\((\.\./\.\./sim/{bench}/records/[^)]+)\)", row)
                self.assertEqual(len(links), 2)
                conditions = []
                for pin, (value, path) in zip(pins, links):
                    record = (dr.parent / path).read_text()
                    self.assertRegex(record, rf"(?m)^netlist_sha256: {pin}[0-9a-f]{{56}}  "
                                             r"design/detector_top\.spice$")
                    self.assertIn(f"sim/{bench}/{bench}.spice; corner {corner};", record)
                    self.assertIn(f"  {key} = {value.replace('µA', 'uA')};", record)
                    stimulus, = re.findall(r"^stimulus: (.+)$", record, re.M)
                    models, = re.findall(r"model_files_sha256:\n(.+?)\nresults:", record, re.S)
                    conditions.append((stimulus, models))
                self.assertEqual(conditions[0], conditions[1])


class CommittedNetlistTest(unittest.TestCase):
    """The regression records must describe the circuit being reviewed."""

    def records(self, bench):
        current = hashlib.sha256((ROOT / "design/detector_top.spice").read_bytes()).hexdigest()
        records = [p.read_text() for p in (ROOT / "sim" / bench / "records").glob("*.txt")]
        return [r for r in records if f"netlist_sha256: {current}  design/detector_top.spice" in r]

    def test_slow_hot_latency_covers_all_starts_and_checks_both_pins(self):
        records = self.records("tb_latency")
        for supply in ("2.97", "3.3", "3.63"):
            with self.subTest(supply=supply):
                corner = f"corner ss, 125 C, detector supply {supply} V"
                found = [r for r in records if corner in r]
                self.assertTrue(found, f"missing latency record at {corner}")
                for record in found:
                    self.assertIn("/parameters_fet_ss.spice", record)
                    points = re.findall(r"xdut analysis (\d+): .*?, live (\S+) V, sticky (\S+) V", record)
                    self.assertEqual([int(i) for i, _, _ in points], list(range(1, 17)))
                    for _, live, sticky in points:
                        self.assertTrue(all(-1e-6 <= float(pin) <= 1.95 for pin in (live, sticky)))
                    rows = re.findall(r"^  r6 l(\d) .*? start (\w+) .*? latency = (\S+) ns", record, re.M)
                    self.assertEqual([(code, start) for code, start, _ in rows],
                                     [(code, start) for code in "0123" for start in ("lo", "nom", "hi")])
                    self.assertEqual(record.count("  ideal step l"), 4)
                    worst, = re.findall(r"^worst envelope-rail latency .* = (\S+) ns", record, re.M)
                    self.assertAlmostEqual(float(worst), max(float(row[2]) for row in rows), delta=0.00051)
                    verdict = "met" if float(worst) < 5 else "NOT met"
                    self.assertIn(f"target (< 5 ns) {verdict}", record)

    def test_healthy_rail_stays_quiet_on_in_range_recovery(self):
        """Short, 1 us and settled holds: the 100 ns hold alone hid a false flag at tt (PR #403)."""
        records = self.records("tb_supply_headroom")
        cases = [
            ("tt", 27, "3.3", "2.9700", "1.764"),
            ("ff", 125, "3.3", "2.9700", "1.764"),
            ("tt", 27, "3.63", "3.3000", "1.764"),
            ("tt", 27, "3.60", "3.0000", "1.770"),
        ]
        cases += [(p, 125, "3.63", "3.3000", "1.764") for p in ("ff", "fs", "fs_hh")]
        cases += [(p, 125, "3.63", "2.9700", "1.764") for p in ("ff", "fs", "ff_ll", "fs_hh")]
        points = [(*case, hold) for case in cases for hold in (100, 1000, 5000)]
        points += [("tt", 27, "3.3", "3.0000", "1.780", hold) for hold in (100, 1000)]
        for proc, temp, supply, low, rail, hold in points:
            with self.subTest(process=proc, temp=temp, supply=supply, low=low, rail=rail, hold=hold):
                found = [r for r in records if f"corner {proc}, {temp} C; code 00" in r
                         and f"IDEAL DC SOURCE at {rail} V" in r and f"supply {supply} V sagging to {low} V" in r
                         and f"recovering at {100 + hold}-{110 + hold} ns" in r]
                self.assertTrue(found, "missing recovery record")
                for record in found:
                    self.assertIn("verdict: QUIET", record.splitlines())
                    self.assertIn("xdut analysis 1: vref", record)

    def test_slow_cold_reference_is_ready_before_rail_enable(self):
        """The larger r8 bias bypass missed the 16–19 us readiness window."""
        records = [r for r in self.records("tb_ref_droop")
                   if "tb_startup.spice; ss, -40 C, detector supply 2.97 V; code 00" in r]
        self.assertTrue(records, "missing ss/-40 C/2.97 V loaded cold start")
        for record in records:
            self.assertIn("stimulus, cold-start and row 10 checks: pass", record.splitlines())
            biased, = re.findall(r"  vref: initial (\S+) V", record)
            (low, high), = re.findall(r"biased before enable: vref min (\S+) V, max (\S+) V", record)
            self.assertGreater(float(low), 0.95 * float(biased))
            self.assertLess(float(high), 1.05 * float(biased))

    def test_slow_hot_w1_has_valid_references_and_no_graded_flag(self):
        found = [r for r in self.records("tb_false_flag")
                 if "corner ss, 125 C, detector supply 3.3 V;" in r
                 and "negative-control push (mV below the window on W4): 0" in r.splitlines()]
        self.assertTrue(found, "missing ss/125 C/3.3 V false-flag record")
        for record in found:
            self.assertIn("verdict (this corner, graded cases only): zero flags", record.splitlines())
            for leg in ("env", "net"):
                for code in range(4):
                    prefix = f"  {leg} x{code} analysis 1: vref "
                    ref, = [line.removeprefix(prefix).split()[0] for line in record.splitlines()
                            if line.startswith(prefix)]
                    self.assertTrue(0 <= float(ref) <= 3.3)

    def test_row_11_regression_corners_are_recorded_on_the_committed_netlist(self):
        records = self.records("tb_iq")
        for process in ("ff", "sf"):
            with self.subTest(process=process):
                corner = f"corner {process}, 125 C, detector supply 3.63 V;"
                found = [r for r in records if corner in r and "IDEAL DC SOURCE at 1.8 V;" in r]
                self.assertTrue(found, f"no current tb_iq record at {corner}")
                for record in found:
                    currents = [float(v) for v in re.findall(r"iq_code\d = ([\d.]+) uA", record)]
                    self.assertEqual(len(currents), 4)
                    self.assertLess(max(currents), 50)


if __name__ == "__main__":
    unittest.main()

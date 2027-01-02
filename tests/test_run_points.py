"""Check sim/run_points.sh, the bench-at-a-supply shard entry point, with a stub bench and
no PDK (#90).

The scratch tree holds the real run_points.sh and an inventory naming stub benches. The
wrapper must hand each point's VSUP, RECORD and (when given) TEMP_C and PROC to the bench, keep every point's record,
stderr and exit status, run the points after a failing one, fail the shard when any bench
failed, and refuse an unlisted runner, a supply or temperature the runner does not read or
an incomplete pair before anything runs. `-j` changes how many run at once, nothing else.
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
# Stubs stand in for real benches: run_points.sh names what each bench reads.
LISTED = "sim/tb_ref_droop/run.sh"  # reads VSUP only
THERMAL = "sim/tb_latency/run.sh"  # reads VSUP, TEMP_C and PROC
FIXED = "sim/tb_threshold_select/run.sh"  # reads none of them
UNLISTED = "sim/tb_other/run.sh"

# Fails closed (after writing its record) at the supply STUB_FAIL_AT names.
BENCH = """#!/usr/bin/env bash
echo "supply ${VSUP:-default}" > "$RECORD"
echo "${VSUP:-default}" >> "$(dirname "$0")/ran"
if [ -n "${STUB_FAIL_AT:-}" ] && [ "$STUB_FAIL_AT" = "${VSUP:-}" ]; then echo "FAIL: stub miss" >&2; exit 4; fi
"""

THERMAL_BENCH = """#!/usr/bin/env bash
echo "supply $VSUP temperature ${TEMP_C:-default} process ${PROC:-default}" > "$RECORD"
"""


class RunPointsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tree = Path(temporary.name)
        for path in (LISTED, FIXED, UNLISTED):
            bench = self.tree / path
            bench.parent.mkdir(parents=True)
            bench.write_text(BENCH)
            bench.chmod(0o755)
        thermal = self.tree / THERMAL
        thermal.parent.mkdir(parents=True)
        thermal.write_text(THERMAL_BENCH)
        thermal.chmod(0o755)
        shutil.copy(ROOT / "sim/run_points.sh", self.tree / "sim/run_points.sh")
        (self.tree / "sim/inventory.json").write_text(json.dumps({"testbenches": [LISTED, THERMAL, FIXED]}))

    def points(self, *args, fail_at=None, env=None):
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", **(env or {})}
        if fail_at is not None:
            env["STUB_FAIL_AT"] = fail_at
        return subprocess.run(["bash", "sim/run_points.sh", *args], cwd=self.tree, env=env,
                              capture_output=True, text=True, check=False)

    def read(self, point, name):
        return (self.tree / "out" / point / name).read_text()

    def ran(self, bench=LISTED):
        log = self.tree / Path(bench).parent / "ran"
        return log.read_text().split() if log.exists() else []

    def test_each_point_returns_its_record_and_a_zero_status(self):
        run = self.points("out", LISTED, "2.97", LISTED, "3.63")
        self.assertEqual(run.returncode, 0, run.stderr)
        for point, supply in (("00", "2.97"), ("01", "3.63")):
            self.assertEqual(self.read(point, "point"), f"{LISTED} {supply}\n")
            self.assertEqual(self.read(point, "record.txt"), f"supply {supply}\n")
            self.assertEqual(self.read(point, "exit"), "0\n")
            self.assertEqual(self.read(point, "stderr.txt"), "")
        self.assertEqual(self.ran(), ["2.97", "3.63"])

    def test_a_failing_bench_fails_the_shard_and_the_later_points_still_run(self):
        run = self.points("out", LISTED, "2.97", LISTED, "3.3", LISTED, "3.63", fail_at="3.3")
        self.assertEqual(run.returncode, 1)
        self.assertEqual([self.read(p, "exit") for p in ("00", "01", "02")], ["0\n", "4\n", "0\n"])
        self.assertEqual(self.read("01", "stderr.txt"), "FAIL: stub miss\n")
        self.assertEqual(self.read("01", "record.txt"), "supply 3.3\n")
        self.assertIn("FAIL: stub miss", run.stderr)
        self.assertEqual(self.ran(), ["2.97", "3.3", "3.63"])

    def test_a_point_carries_its_temperature_to_a_bench_that_reads_one(self):
        run = self.points("out", THERMAL, "2.97@-40", THERMAL, "3.3")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.read("00", "point"), f"{THERMAL} 2.97@-40\n")
        self.assertEqual(self.read("00", "record.txt"), "supply 2.97 temperature -40 process default\n")
        self.assertEqual(self.read("01", "record.txt"), "supply 3.3 temperature default process default\n")

    def test_a_point_carries_its_process_corner_and_a_bench_without_one_is_refused(self):
        run = self.points("out", THERMAL, "3.3@125@ss")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.read("00", "record.txt"), "supply 3.3 temperature 125 process ss\n")
        run = self.points("out2", LISTED, "3.3@125@ss")
        self.assertEqual(run.returncode, 2)
        self.assertIn(f"{LISTED} takes no TEMP_C", run.stderr)
        for malformed in ("3.3@", "@125", "3.3@@ss", "3.3@125@ss@x"):
            self.assertEqual(self.points("out2", THERMAL, malformed).returncode, 2, malformed)
        self.assertFalse((self.tree / "out2").exists())

    def test_a_process_corner_the_model_lib_does_not_spell_that_way_is_refused(self):
        """ngspice accepts SS, but the record would then hash only the top-level model lib."""
        for corner in ("SS", "Ss", "tT", "slow", "ss "):
            run = self.points("out", LISTED, "3.3", THERMAL, f"3.3@125@{corner}")
            self.assertEqual(run.returncode, 2, corner)
            self.assertIn("unknown process corner", run.stderr)
            self.assertEqual(self.ran(), [])
            self.assertFalse((self.tree / "out").exists())

    def test_a_malformed_temperature_or_supply_is_refused_before_anything_runs(self):
        """ngspice only warns about `.temp m40`, simulates 27 C and exits 0 (PR #403 review)."""
        for point, message in (("3.63@m40@ff", "temperature 'm40'"), ("3.3@125C", "temperature '125C'"),
                               ("3.3@-", "temperature '-'"), ("3.3@1e2", "temperature '1e2'"),
                               ("3p3@27", "supply '3p3'"), ("3.3V", "supply '3.3V'"), ("-3.3", "supply '-3.3'"),
                               ("0.0", "supply '0.0'"), ("3,3", "supply '3,3'"), ("3.3 ", "supply '3.3 '")):
            with self.subTest(point=point):
                run = self.points("out", LISTED, "3.3", THERMAL, point)
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertIn(message, run.stderr)
                self.assertEqual(self.ran(), [])
                self.assertFalse((self.tree / "out").exists())
        run = self.points("out", THERMAL, "3.63@-40@ff", THERMAL, "3@+27.5")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.read("00", "record.txt"), "supply 3.63 temperature -40 process ff\n")
        self.assertEqual(self.read("01", "record.txt"), "supply 3 temperature +27.5 process default\n")

    def test_a_control_character_in_a_point_is_refused_before_anything_runs(self):
        """`read` stops at a newline: "3.63@125\\n@ff" passed the ff check and ran tt (PR #403 review)."""
        for point in ("3.63@125\n@ff", "3.63@125@ff\n", "3.3\n", "3.3\n@125", "default\n", "3.3@\t125", "3.3\r"):
            with self.subTest(point=point):
                run = self.points("out", LISTED, "3.3", THERMAL, point)
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertIn("control character", run.stderr)
                self.assertEqual(self.ran(), [])
                self.assertFalse((self.tree / "out").exists())

    def test_a_record_cannot_hash_a_section_the_model_lib_does_not_name(self):
        """A bench run directly (no run_points.sh) must fail closed on the same spelling."""
        lib = self.tree / "sky130.lib.spice"
        lib.write_text(".lib tt\n.include a/tt.spice\n.endl tt\n.lib ss\n.include a/ss.spice\n.include b.spice\n.endl ss\n")
        files = self.tree / "files"
        for section, status, includes in (("ss", 0, ["a/ss.spice", "b.spice"]), ("tt", 0, ["a/tt.spice"]),
                                          ("SS", 2, None), ("s", 2, None)):
            files.unlink(missing_ok=True)
            run = subprocess.run(
                ["bash", "-euo", "pipefail", "-c",
                 f'. "{ROOT}/sim/lib/pdk_pin.sh"; lib="$1"; pdk_model_files "$2" "$3"', "bash",
                 str(lib), section, str(files)], capture_output=True, text=True, check=False)
            self.assertEqual(run.returncode, status, run.stderr)
            if includes is None:
                self.assertIn("no model includes", run.stderr)
                self.assertFalse(files.exists())
            else:
                self.assertEqual(files.read_text().split(), [str(lib), *(f"{self.tree}/{name}" for name in includes)])

    def test_a_temperature_the_bench_would_ignore_is_refused(self):
        run = self.points("out", LISTED, "3.3", LISTED, "3.3@125")
        self.assertEqual(run.returncode, 2)
        self.assertIn(f"{LISTED} takes no TEMP_C", run.stderr)
        self.assertEqual(self.ran(), [])

    def test_a_supply_a_fixed_bench_would_ignore_is_refused(self):
        for point in ("2.97", "3.3", "3.3@27"):
            run = self.points("out", LISTED, "3.3", FIXED, point)
            self.assertEqual(run.returncode, 2, point)
            self.assertIn(f"{FIXED} takes no VSUP; cannot run it at {point}", run.stderr)
            self.assertEqual(self.ran() + self.ran(FIXED), [])
            self.assertFalse((self.tree / "out").exists())

    def test_a_default_point_sets_no_corner(self):
        run = self.points("out", FIXED, "default", env={"VSUP": "2.97", "TEMP_C": "125"})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(self.read("00", "point"), f"{FIXED} default\n")
        self.assertEqual(self.read("00", "record.txt"), "supply default\n")

    def test_every_listed_capability_matches_the_bench_it_names(self):
        """The list must agree with what each real bench substitutes into its deck."""
        for runner in json.loads((ROOT / "sim/inventory.json").read_text())["testbenches"]:
            run = subprocess.run(
                ["bash", "-c", f'source <(sed -n "/^reads()/,/^}}/p" "{ROOT}/sim/run_points.sh"); reads {runner}'],
                capture_output=True, text=True, check=True)
            text = (ROOT / runner).read_text()
            used = [name for name in ("VSUP", "TEMP_C", "PROC") if f"${name}" in text]
            self.assertEqual(run.stdout.split(), used, runner)

    def test_parallel_points_keep_their_own_record_and_status(self):
        supplies = ["2.97", "3.3", "3.63", "3.1", "3.2"]
        args = [arg for supply in supplies for arg in (LISTED, supply)]
        run = self.points("-j", "3", "out", *args, fail_at="3.3")
        self.assertEqual(run.returncode, 1)
        for i, supply in enumerate(supplies):
            self.assertEqual(self.read(f"{i:02d}", "record.txt"), f"supply {supply}\n")
            self.assertEqual(self.read(f"{i:02d}", "exit"), "4\n" if supply == "3.3" else "0\n")
        self.assertEqual(sorted(self.ran()), sorted(supplies))

    def test_an_unlisted_runner_is_refused_before_anything_runs(self):
        run = self.points("out", LISTED, "3.3", UNLISTED, "3.3")
        self.assertEqual(run.returncode, 2)
        self.assertIn(f"{UNLISTED} is not a bench in sim/inventory.json", run.stderr)
        self.assertEqual(self.ran() + self.ran(UNLISTED), [])
        self.assertFalse((self.tree / "out").exists())

    def test_an_incomplete_pair_is_a_usage_error(self):
        for args in ((), ("out",), ("out", LISTED), ("out", LISTED, "3.3", LISTED),
                     ("-j", "0", "out", LISTED, "3.3"), ("-j",)):
            run = self.points(*args)
            self.assertEqual(run.returncode, 2, args)
            self.assertIn("usage:", run.stderr)
        self.assertEqual(self.ran(), [])

    def test_an_existing_output_directory_is_refused(self):
        (self.tree / "out").mkdir()
        run = self.points("out", LISTED, "3.3")
        self.assertEqual(run.returncode, 2)
        self.assertIn("exists or cannot be created", run.stderr)
        self.assertEqual(self.ran(), [])


class CampaignTest(unittest.TestCase):
    """Exercise the DR-008 fleet entry point against stand-in bench executables."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tree = Path(temporary.name)
        runners = json.loads((ROOT / "sim/inventory.json").read_text())["testbenches"]
        for runner in runners + ["sim/tb_supply_headroom/run_recovery.sh"]:
            path = self.tree / runner
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("""#!/bin/sh
[ -z "$NETLIST" ] || exit 2
[ "$SKIP" != "${0##*/}" ] || exit 0
echo "${0##*/} $PROC $TEMP_C $VSUP $SAG $RAIL_V $HOLD_NS" > "$RECORD"
if [ "$FAIL_AT" = "$PROC/$HOLD_NS" ]; then exit 4; fi
""")
            path.chmod(0o755)
        shutil.copy(ROOT / "sim/run_campaign.py", self.tree / "sim")
        self.out = self.tree / "campout"

    def campaign(self, group, **env):
        return subprocess.run([sys.executable, "-I", "sim/run_campaign.py", group, "-j", "3"],
                              cwd=self.tree, capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin", "NETLIST": "wrong.spice", **env})

    def test_recovery_covers_both_hot_corners_even_after_a_miss(self):
        run = self.campaign("recovery", FAIL_AT="ff/5000")
        self.assertEqual(run.returncode, 1, run.stderr)
        records = {p.read_text().strip(): (p.parent / "exit").read_text().strip()
                   for p in self.out.glob("*/record.txt")}
        for proc in ("ff", "fs"):
            for hold in (100, 1000, 5000):
                for sag in ("0.33", "0.66"):
                    key = f"run_recovery.sh {proc} 125 3.63 {sag} 1.764 {hold}"
                    self.assertEqual(records[key], "4" if (proc, hold) == ("ff", 5000) else "0")
        self.assertEqual(records["run_recovery.sh tt 27 3.60 0.60 1.770 5000"], "0")
        self.assertEqual(len(records), 48)

    def test_timing_includes_slow_cold_start_at_minimum_supply(self):
        run = self.campaign("timing")
        self.assertEqual(run.returncode, 0, run.stderr)
        loaded = [p.read_text().strip() for p in self.out.glob("*/record.txt")
                  if p.read_text().startswith("run_loaded.sh ")]
        self.assertEqual(len(loaded), 11)
        self.assertIn("run_loaded.sh ss -40 2.97", loaded)
        self.assertIn("run_loaded.sh ss 125 3.3", loaded)

    def test_zero_exit_without_record_fails_the_shard(self):
        run = self.campaign("static", SKIP="run.sh")
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(len(list(self.out.glob("*/exit"))), 36)


if __name__ == "__main__":
    unittest.main()

"""Check sim/run_points.sh, the bench-at-a-supply shard entry point, with a stub bench and
no PDK (#90).

The scratch tree holds the real run_points.sh and an inventory naming one stub bench. The
wrapper must hand each point's VSUP, RECORD and (when given) TEMP_C to the bench, keep every point's record,
stderr and exit status, run the points after a failing one, fail the shard when any bench
failed, and refuse an unlisted runner, a temperature the runner does not read or an
incomplete pair before anything runs. `-j` changes how many run at once, nothing else.
"""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LISTED = "sim/tb_stub/run.sh"
THERMAL = "sim/tb_thermal/run.sh"
UNLISTED = "sim/tb_other/run.sh"

# Fails closed (after writing its record) at the supply STUB_FAIL_AT names.
BENCH = """#!/usr/bin/env bash
echo "supply $VSUP" > "$RECORD"
echo "$VSUP" >> "$(dirname "$0")/ran"
if [ "${STUB_FAIL_AT:-}" = "$VSUP" ]; then echo "FAIL: stub miss" >&2; exit 4; fi
"""

THERMAL_BENCH = """#!/usr/bin/env bash
echo "supply $VSUP temperature ${TEMP_C:-default}" > "$RECORD"
"""


class RunPointsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tree = Path(temporary.name)
        for path in (LISTED, UNLISTED):
            bench = self.tree / path
            bench.parent.mkdir(parents=True)
            bench.write_text(BENCH)
            bench.chmod(0o755)
        thermal = self.tree / THERMAL
        thermal.parent.mkdir(parents=True)
        thermal.write_text(THERMAL_BENCH)
        thermal.chmod(0o755)
        shutil.copy(ROOT / "sim/run_points.sh", self.tree / "sim/run_points.sh")
        (self.tree / "sim/inventory.json").write_text(json.dumps({"testbenches": [LISTED, THERMAL]}))

    def points(self, *args, fail_at=None):
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin"}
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
        self.assertEqual(self.read("00", "record.txt"), "supply 2.97 temperature -40\n")
        self.assertEqual(self.read("01", "record.txt"), "supply 3.3 temperature default\n")

    def test_a_temperature_the_bench_would_ignore_is_refused(self):
        run = self.points("out", LISTED, "3.3", LISTED, "3.3@125")
        self.assertEqual(run.returncode, 2)
        self.assertIn(f"{LISTED} takes no TEMP_C", run.stderr)
        self.assertEqual(self.ran(), [])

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


if __name__ == "__main__":
    unittest.main()

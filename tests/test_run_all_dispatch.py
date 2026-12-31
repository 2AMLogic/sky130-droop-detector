"""Check which benches sim/run_all.sh launches, with stub benches and no PDK (#372).

The scratch tree holds the real run_all.sh, inventory.json and verification/flag_logic
wrapper; every other bench and the sequence checker are stubs that log their calls. The
row 10 positive bench must run exactly once, its six broken-sequence controls must still
run, and a failure in either must fail the cold start.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SMOKE = "sim/smoke/run.sh"
POSITIVE = "sim/tb_flag_logic/run.sh"
WRAPPER = "verification/flag_logic/run.sh"
SHIPPED = json.loads((ROOT / "sim/inventory.json").read_text())["testbenches"]

# One fixed stub for every bench: it works out which bench it is from the path it was
# launched as, so an inventory entry is never pasted into code. Log fields are
# tab-separated (run_all.sh rejects control characters in bench paths).
BENCH = """#!/usr/bin/env python3
import os, sys
name = os.path.relpath(os.path.realpath(sys.argv[0]), os.path.realpath(os.environ["TREE"]))
record = os.environ["RECORD"]
with open(os.environ["CALLS"], "a") as log:
    print("bench", name, record, sep="\\t", file=log)
if os.environ["FAIL_BENCH"] == name:
    sys.exit(3)
traces = os.environ["TRACE_DIR"]
if name == "sim/tb_flag_logic/run.sh" and traces:
    os.makedirs(traces, exist_ok=True)
    for part in "ab":
        open(os.path.join(traces, "trace_%s.txt" % part), "w").close()
    with open(record, "w") as out:
        out.write("ngspice: stub\\nresults:\\n")
"""

CHECKER = """import os, sys
with open(os.environ["CALLS"], "a") as log:
    print("control", sys.argv[-1], sep="\\t", file=log)
print("stub verdict")
sys.exit(0 if os.environ["UNCAUGHT"] else 1)
"""


class RunAllDispatchTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tree = Path(temporary.name)
        self.stub(SHIPPED)
        for path in ("sim/run_all.sh", WRAPPER):
            shutil.copy(ROOT / path, self.tree / path)
        self.write("verification/flag_logic/check.py", CHECKER)

    def inside(self, path):
        """The destination of a fixture file; refuses one outside the scratch tree."""
        root = self.tree.resolve()
        target = (root / path).resolve()
        if Path(path).is_absolute() or not target.is_relative_to(root):
            raise ValueError(f"fixture path leaves the scratch tree: {path!r}")
        return target

    def stub(self, benches):
        for path in benches:
            self.inside(path)  # reject the whole list before writing any of it
        for path in benches:
            self.write(path, BENCH)

    def write(self, path, text):
        target = self.inside(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        target.chmod(0o755)

    def run_all(self, benches=SHIPPED, inventory=None, **env):
        if inventory is None:
            inventory = json.dumps({"testbenches": benches})
        self.write("sim/inventory.json", inventory)
        calls = self.tree / "calls"
        calls.write_text("")
        result = subprocess.run(
            ["bash", str(self.tree / "sim/run_all.sh")],
            env={"PATH": os.environ["PATH"], "CALLS": str(calls),
                 "TREE": str(self.tree),
                 "FAIL_BENCH": "", "UNCAUGHT": "", "TRACE_DIR": "", **env},
            text=True, capture_output=True, timeout=60,
        )
        lines = [line.split("\t") for line in calls.read_text().splitlines()]
        ran = [line[1] for line in lines if line[0] == "bench"]
        records = [line[2] for line in lines if line[0] == "bench"]
        controls = sum(line[0] == "control" for line in lines)
        return result, ran, records, controls

    def test_shipped_inventory_runs_each_bench_once(self):
        result, ran, records, controls = self.run_all()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(ran[0], SMOKE)
        # Inventory order is kept; the positive bench runs where its wrapper does.
        rest = [path for path in SHIPPED if path != SMOKE]
        first, second = rest.index(POSITIVE), rest.index(WRAPPER)
        rest[first], rest[second] = WRAPPER, POSITIVE
        rest.remove(WRAPPER)
        self.assertEqual(ran[1:], rest)
        self.assertEqual(sorted(ran + [WRAPPER]), sorted(SHIPPED))
        self.assertEqual(controls, 6)
        for path, record in zip(ran, records):
            if path == POSITIVE:  # the wrapper's scratch record
                self.assertFalse(Path(record).is_relative_to(self.tree), record)
                self.assertNotEqual(record, "/dev/null")
            else:
                self.assertEqual(record, "/dev/null", path)
        self.assertIn(f"{POSITIVE.removesuffix('/run.sh')}: not launched directly", result.stderr)
        self.assertIn(f"includes nested {POSITIVE}", result.stderr)
        total = len(SHIPPED)
        self.assertIn(f"all {total} benches ran ({total - 1} launched directly, 1 nested)",
                      result.stderr)

    def test_bench_path_with_shell_characters_stays_data(self):
        bench = "sim/extra bench $(exit 9) 'q'/run.sh"
        self.stub([bench])
        result, ran, records, _ = self.run_all([SMOKE, bench])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(ran, [SMOKE, bench])
        self.assertEqual(records, ["/dev/null", "/dev/null"])

    def test_fixture_refuses_to_write_outside_the_scratch_tree(self):
        with tempfile.TemporaryDirectory() as other:
            victim = Path(other) / "run.sh"
            victim.write_text("keep")
            for path in (str(victim), os.path.relpath(victim, self.tree.resolve())):
                with self.subTest(path=path):
                    with self.assertRaises(ValueError):
                        self.stub(["sim/early/run.sh", path])
                    self.assertEqual(victim.read_text(), "keep")
                    self.assertFalse((self.tree / "sim/early").exists())

    def test_positive_bench_failure_stops_the_run(self):
        result, ran, _, controls = self.run_all(FAIL_BENCH=POSITIVE)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(ran.count(POSITIVE), 1)
        self.assertEqual(ran[-1], POSITIVE)
        self.assertEqual(controls, 0)
        self.assertIn(f"FAIL: {WRAPPER} exited", result.stderr)

    def test_uncaught_control_stops_the_run(self):
        result, ran, _, controls = self.run_all(UNCAUGHT="1")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(ran[-1], POSITIVE)
        self.assertEqual(controls, 1)

    def test_one_row10_path_alone_is_launched_directly(self):
        for path, expected_controls in ((POSITIVE, 0), (WRAPPER, 6)):
            with self.subTest(path=path):
                result, ran, _, controls = self.run_all([path])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(ran, [POSITIVE])
                self.assertEqual(controls, expected_controls)
                self.assertIn("all 1 benches ran (1 launched directly, 0 nested)",
                              result.stderr)

    def test_trace_dir_keeps_the_direct_launch(self):
        traces = self.tree / "traces"
        result, ran, _, controls = self.run_all(TRACE_DIR=str(traces))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(ran.count(POSITIVE), 2)
        self.assertEqual(controls, 6)
        self.assertTrue((traces / "trace_a.txt").is_file())
        self.assertTrue((traces / "trace_b.txt").is_file())

    def test_malformed_inventory_launches_nothing(self):
        good = json.dumps({"testbenches": SHIPPED})
        for inventory in ("", "{", "{}", '{"testbenches": []}', '{"testbenches": [1]}',
                          '{"testbenches": ["a\\nb"]}', good + good):
            with self.subTest(inventory=inventory[:40]):
                result, ran, _, _ = self.run_all(inventory=inventory)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(ran, [])


if __name__ == "__main__":
    unittest.main()

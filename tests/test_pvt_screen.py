#!/usr/bin/env python3
"""Run the PVT drivers against stand-in KLT reports without a PDK or a fleet."""

import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STAMP = "open_pdks test-pin"
BINARY_HASH = "a" * 64
LIB = Path("sky130A/libs.tech/combined/sky130.lib.spice")
MODEL = b"* pinned test library\n"
MODEL_HASH = hashlib.sha256(MODEL).hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data))


def measurements(request, name):
    result = []
    for card in request["measurements"]:
        measure = card["name"]
        if measure.startswith("pk"):
            value = 0.0 if int(measure[2:]) < 50 else 2.0
        elif measure.startswith("ivdd"):
            value = -1.6e-6
        elif measure.startswith("max_"):
            value = 3.391 if name == "control" else {"max_live": 1.68352, "max_sticky": 1.68427}[measure]
        else:
            high = measure.replace("_prev_", "_") in {"live_set", "sticky_set", "sticky_hold"}
            value = 1.64 if high else 0.0
        result.append({"name": measure, "value": value})
    return result


def fake_klt(args):
    case = os.environ["SCREEN_CASE"]
    if args == ["--version"]:
        print(os.environ.get("SCREEN_KLT_VERSION", "klt 0.10.11"))
        return 0
    if args[:2] == ["pdk", "find"]:
        print(f"root: {os.environ['PDK_ROOT']}")
        return 0
    assert args[:2] == ["sim", "--batch-set"], args
    paths = args[2:args.index("--backend")]
    outdir = Path(args[args.index("-o") + 1])
    entries = []
    for path in map(Path, paths):
        req = json.loads(path.read_text())
        name = path.name.removesuffix(".request.json")
        supply, = req["corners"]["supply_v"]["Vdd"]
        corners = [
            {"process": p, "temperature_c": t, "supply_v": {"Vdd": supply},
             "corner_id": f"{p}_{t}_{supply}", "status": "pass",
             "measurements": measurements(req, name)}
            for p in req["corners"]["process"] for t in req["corners"]["temperature_c"]
        ]
        if case == "sticky_drift" and name == "static_2p97":
            for m in corners[0]["measurements"]:
                if m["name"] == "sticky_prev_hold":
                    m["value"] -= 0.02
        remote = {"job_id": f"job-{name}", "runner_models_lib_sha256": MODEL_HASH}
        aggregate_binary = BINARY_HASH
        status = "pass"
        if name == "pulse_2p97":
            affected = next(c for c in corners if c["process"] == "ss" and c["temperature_c"] == 125)
            if case == "missing":
                corners.remove(affected)
            if case in ("inconclusive", "not_checked"):
                affected["status"] = status = case
            if case == "missing_measurement":
                affected["measurements"].pop()
            if case == "missing_report":
                continue
            if case == "mismatch":
                remote.update(runner_models_lib_sha256="b" * 64,
                              models_lib_comparison={"status": "mismatch"})
            if case.startswith("split_"):
                remote["worker_environment"] = {
                    "capture": "ok", "simulator": {"binary_sha256": BINARY_HASH,
                                                   "version_banner": "** ngspice-47 : Circuit level simulation program"}}
                remote["corner_ids"] = [c["corner_id"] for c in corners if c != affected]
                other = dict(remote, job_id="job-second-shard", corner_ids=[affected["corner_id"]])
                if case in ("split_missing", "split_lost", "split_legacy_lost"):
                    other = None
                    aggregate_binary = None
                    status = "error"
                    if case == "split_lost":
                        affected.update(status="error", diagnostics=[{"code": "lost_shard"}], measurements=[])
                    elif case == "split_legacy_lost":
                        del remote["corner_ids"]
                elif case == "split_mismatch":
                    other["runner_models_lib_sha256"] = "b" * 64
                elif case == "split_no_capture":
                    other["worker_environment"] = {"capture": "unavailable"}
                    aggregate_binary = None
                elif case == "split_wrong_engine":
                    other["worker_environment"] = {"capture": "ok", "simulator": {
                        "version_banner": "ngspice-46", "binary_sha256": "d" * 64}}
                    aggregate_binary = None
                elif case == "split_legacy":
                    del remote["corner_ids"], other["corner_ids"]
                remote = {"fleet": [remote, other]}
        if name == "control":
            if case == "control_missing_hash":
                del remote["runner_models_lib_sha256"]
            if case == "control_undetected":
                for result in corners[0]["measurements"]:
                    if result["name"].startswith("max_"):
                        result["value"] = 1.8
        env = {"engine_version": "47", "engine_build": {"binary_sha256": aggregate_binary},
               "client_engine_build": {"binary_sha256": "c" * 64},
               "models_lib_sha256": MODEL_HASH, "remote": remote}
        directory = outdir / (path.stem if case == "legacy_layout" else name)
        directory.mkdir(parents=True)
        report = directory / "report.json"
        dump(report, {"environment": env, "status": status, "corners": corners})
        entries.append({"request": str(path), "report": str(report), "status": status,
                        "exit_code": 0 if status == "pass" else 4})
    print(json.dumps({"requests": entries}))
    return 4 if case in ("missing_report", "batch_exit_only") or any(e["exit_code"] for e in entries) else 0


class ScreenTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        pdk = self.root / "pdk"
        (pdk / LIB).parent.mkdir(parents=True)
        (pdk / LIB).write_bytes(MODEL)
        (pdk / "sky130A/SOURCES").write_text(STAMP + "\n")
        pin = self.root / "pin.json"
        dump(pin, {"variant": "sky130A", "sources_line": STAMP, "models_lib_sha256": MODEL_HASH})
        klt = self.root / "klt"
        shutil.copyfile(__file__, klt)
        klt.chmod(0o700)
        self.env = dict(os.environ, PDK_ROOT=str(pdk), PDK_PIN=str(pin), KLT=str(klt),
                        CAPACITY="on-demand")

    def run_screen(self, case, status, block="filter"):
        bench = "tb_filter" if block == "filter" else "tb_flag_logic"
        self.keep = self.root / case
        self.record = self.root / f"{case}.txt"
        run = subprocess.run([ROOT / "sim" / bench / "run_screen.sh"], text=True,
                             capture_output=True, env=dict(self.env, SCREEN_CASE=case,
                                                           KEEP=str(self.keep), RECORD=str(self.record)))
        self.assertEqual(run.returncode, status, run.stderr + run.stdout)
        return self.record.read_text() if self.record.exists() else run.stderr

    def test_legacy_paths_include_control(self):
        text = self.run_screen("legacy_layout", 0, "flag")
        self.assertIn("results (45 of 45 points)", text)
        self.assertIn("maximum output 3.3910 V > 1.95 V, bypass detected", text)
        self.assertIn(f"models_lib_sha256 (verified workers): {MODEL_HASH}", text)

    def test_flag_nominal_reference_is_the_submitted_part_a(self):
        self.run_screen("nominal_reference", 0, "flag")
        meta = json.loads((self.keep / "submission.json").read_text())
        ref = meta["flag_reference"]
        record = (ROOT / ref["record"]).read_text()
        self.assertIn(f"netlist_sha256: {meta['netlist_sha256']}  design/flag_logic.spice", record)
        measured = re.search(r"output extremes A: live \S+ \.\. (\S+) V; sticky \S+ \.\. (\S+) V", record)
        self.assertEqual((ref["live"], ref["sticky"]), tuple(map(float, measured.groups())))

    def test_sticky_must_settle_independently(self):
        record = self.run_screen("sticky_drift", 7, "flag")
        self.assertIn("output not settled", record)

    def test_regrade_older_vlim_measurements(self):
        self.run_screen("older_limiter", 0, "flag")
        path = self.keep / "submission.json"
        meta = json.loads(path.read_text())
        del meta["flag_reference"]
        old_record = ROOT / "sim/tb_flag_logic/records/2026-12-26-tb_flag_logic-tt-r4.txt"
        meta["netlist_sha256"] = re.search(r"^netlist_sha256: (\w+) ", old_record.read_text(), re.M)[1]
        dump(path, meta)
        for path in (self.keep / "out").glob("*/report.json"):
            report = json.loads(path.read_text())
            for unit in report["corners"]:
                by_name = {m["name"]: m for m in unit["measurements"]}
                if "live_prev_set" in by_name:
                    unit["measurements"] = [m for m in by_name.values() if "_prev_" not in m["name"]]
                    for state in ("set", "hold", "clear", "idle"):
                        for prefix in ("vlim_", "vlimprev_"):
                            unit["measurements"].append({"name": prefix + state, "value": 1.64})
                elif path.parent.name == "dyn_3p30":
                    by_name["max_live"]["value"] = 1.70426
                    by_name["max_sticky"]["value"] = 1.68111
            dump(path, report)
        run = subprocess.run([sys.executable, "-I", ROOT / "sim/lib/pvt_screen.py",
                              "report", "flag", self.keep], text=True, capture_output=True, check=True)
        self.assertIn("vlim V: 1.6400", run.stdout)
        self.assertIn(old_record.name, run.stdout)

    def test_filter_brackets_in_screen_and_cell_pex(self):
        from unittest.mock import patch
        with patch.object(sys, "path", [str(ROOT), *sys.path]):
            from sim.cell_pex import bench

        self.run_screen("brackets", 0)
        path = self.keep / "out/pulse_2p97/report.json"
        report = json.loads(path.read_text())
        corner = next(c for c in report["corners"] if c["corner_id"] == "fs_125_2.97")
        point = ("fs", 125, 2.97)
        cards = json.loads((self.keep / "req/pulse_2p97.request.json").read_text())["measurements"]

        def regrade(first_pass, status, late_reject=None):
            half = point[2] / 2
            for m, width in zip(corner["measurements"], bench.pvt.WIDTHS):
                reject = width < first_pass or width == late_reject
                m.update(status="pass", value=math.nextafter(half, 0) if reject else half)
            dump(path, report)
            run = subprocess.run([sys.executable, "-I", ROOT / "sim/lib/pvt_screen.py",
                                  "report", "filter", self.keep], text=True, capture_output=True)
            self.assertEqual(run.returncode, status, run.stderr + run.stdout)
            return run.stdout

        def pex():
            return bench.measurements([corner], cards, "glitch_filter", "pulse", [point], None)[point]

        self.assertIn("fs  125 C 2.97 V: reject width in (0.590, 0.600] ns", regrade(0.60, 0))
        self.assertEqual(pex(), {"rejected_ns": 0.59, "passed_ns": 0.60})
        for first, late, status, reason in [
            (3.10, None, 0, "reject width in (3.000, 3.100] ns; below 10 ns: yes"),
            (10.0, None, 7, "reject width in (5.000, 10.000] ns; below 10 ns: NO"),
            (0.60, 50.0, 7, "FAIL, not monotone (rejects 50.00 ns, passes 0.60 ns)"),
            (0.10, None, 7, "FAIL, no pulse rejected"),
            (math.inf, None, 7, "FAIL, no pulse passed"),
        ]:
            with self.subTest(first=first, late=late):
                self.assertIn("fs  125 C 2.97 V: " + reason, regrade(first, status, late))
                with self.assertRaisesRegex(ValueError, r"no monotonic 0\.01 ns reject/pass bracket"):
                    pex()

    def test_partial_corner_reasons(self):
        cases = {"missing": "missing corner", "inconclusive": "inconclusive",
                 "not_checked": "not_checked", "missing_measurement": "missing or invalid measurement"}
        for case, reason in cases.items():
            with self.subTest(case=case):
                text = self.run_screen(case, 4)
                self.assertIn("results (44 of 45 points)", text)
                self.assertIn(f"ss  125 C 2.97 V: FAIL, no result (pulse_2p97: {reason}", text)
                self.assertIn("screen result: incomplete evidence", text)

    def test_missing_member_preserves_other_supplies(self):
        text = self.run_screen("missing_report", 4)
        self.assertIn("results (30 of 45 points)", text)
        self.assertIn("pulse_2p97: no report path in batch set", text)

    def test_partial_split_keeps_only_corners_with_verified_worker_receipts(self):
        reasons = {"split_missing": "no verified split-job receipt", "split_lost": "error, lost_shard",
                   "split_mismatch": "job-second-shard: worker model-library hash",
                   "split_no_capture": "job-second-shard: missing worker simulator capture",
                   "split_wrong_engine": "job-second-shard: worker ngspice 46"}
        for case, reason in reasons.items():
            with self.subTest(case=case):
                text = self.run_screen(case, 4)
                self.assertIn("results (44 of 45 points)", text)
                self.assertEqual(text.count("FAIL, no result"), 1)
                self.assertIn(f"ss  125 C 2.97 V: FAIL, no result (pulse_2p97: {reason}", text)
                self.assertIn("pulse_2p97: job-pulse_2p97\n", text)
                self.assertIn(f"worker binary sha256 {BINARY_HASH};", text)
                self.assertIn("screen result: incomplete evidence", text)

    def test_legacy_split_without_corner_ids(self):
        text = self.run_screen("split_legacy", 0)
        self.assertIn("results (45 of 45 points)", text)
        text = self.run_screen("split_legacy_lost", 4)
        self.assertIn("results (30 of 45 points)", text)
        self.assertEqual(text.count("FAIL, no result"), 15)

    def test_mismatch_and_missing_worker_hash(self):
        for case, job in [("mismatch", "job-pulse_2p97"), ("control_missing_hash", "job-control")]:
            with self.subTest(case=case):
                block = "flag" if case == "control_missing_hash" else "filter"
                text = self.run_screen(case, 4, block)
                self.assertIn(f"{job}: worker model-library hash", text)
                self.assertIn("screen result: incomplete evidence", text)

    def test_batch_exit_cannot_report_pass(self):
        text = self.run_screen("batch_exit_only", 4)
        self.assertIn("results (45 of 45 points)", text)
        self.assertIn("evidence problem: klt sim --batch-set exited 4", text)

    def test_control_must_detect_bypass(self):
        text = self.run_screen("control_undetected", 6, "flag")
        self.assertIn("results (45 of 45 points)", text)
        self.assertIn("maximum output 1.8000 V <= 1.95 V, bypass not detected", text)

    def test_old_client_refused_before_dispatch(self):
        self.env["SCREEN_KLT_VERSION"] = "klt 0.9.2.dev111+g978f7464fae1"
        text = self.run_screen("old_client", 2)
        self.assertIn("KLT 0.10.0 or newer is required", text)
        self.assertFalse((self.keep / "set.json").exists())

    def test_capacity_support_before_dispatch(self):
        for version in ("0.10.0", "0.10.10"):
            with self.subTest(version=version):
                self.env["SCREEN_KLT_VERSION"] = f"klt {version}"
                text = self.run_screen(f"unsupported_{version}", 2)
                self.assertIn("KLT 0.10.11 or newer", text)
                self.assertFalse((self.keep / "set.json").exists())
        self.env.update(CAPACITY="spot", SCREEN_KLT_VERSION="klt 0.10.0")
        self.assertIn("results (45 of 45 points)", self.run_screen("spot", 0))

    def test_regrade_uses_submission_hashes(self):
        text = self.run_screen("legacy_layout", 0, "flag")
        original, control = (self.keep / directory / "flag_logic.spice"
                             for directory in ("req", "control"))
        self.assertIn(hashlib.sha256(original.read_bytes()).hexdigest(), text)
        self.assertIn(hashlib.sha256(control.read_bytes()).hexdigest(), text)
        report = self.root / "sim/lib/pvt_screen.py"
        report.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "sim/lib/pvt_screen.py", report)
        source = self.root / "design/flag_logic.spice"
        source.parent.mkdir()
        source.write_text("* a different design at collection time\n")
        retained = self.keep.rename(self.root / "retained")
        run = subprocess.run([sys.executable, "-I", report, "report", "flag", retained],
                             text=True, capture_output=True, check=True,
                             env=dict(os.environ, KLT="missing-klt", CAPACITY="spot"))
        self.assertEqual(run.stdout, text)


if __name__ == "__main__":
    if os.environ.get("SCREEN_CASE"):
        sys.exit(fake_klt(sys.argv[1:]))
    unittest.main()

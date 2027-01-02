"""PDK-free guard for detector_cases_run (sim/lib/ngspice_run.sh), the one case-deck
runner of tb_latency, tb_min_width and tb_supply_headroom.

Guards the deduplication of #313. Since #204 the three dynamic benches render the same
DUT fixture, sim/lib/detector_top_cases.spice, run it and validate its log, and that
block lived in each driver: a fixture marker or a failure-handling change was a
three-way hand edit with nothing checking that the copies agreed. detector_cases_run
now owns the block and each driver passes its own cases, measurement names and result
keys.

Each real driver is run with ngspice and klt stubbed on PATH (stubs first, so a host
tool cannot answer) and a fake PDK root laid out the way pdk_pin_resolve expects, so
the production render -> run -> validate -> record path is what gets exercised; the
committed threshold table is read through the real jq, as tests/test_levels_load.py
does. Per bench:
  normal run       exit 0; the deck handed to ngspice is the fixture with the model
                   lib and netlist filled in and the driver's own cases at __CASES__;
                   the record is written from the results;
  NEGCTL_DROP_KEY  exit 3 naming the dropped key; the record is left untouched;
  failed .meas     a failed measurement named in that bench's own list exits 3 with
                   the .meas diagnostic and the whole log;
  other name       a failed measurement outside that bench's list (but inside another
                   bench's) is not a .meas failure.
Needs bash and jq. No PDK, no real ngspice, no klt needed.
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PIN = ROOT / "sim/pdk.json"
PREVIOUS = b"previous record\n"
MEAS_FAIL = "FAIL: a .meas failed (no crossing found); log:"
PLACEHOLDER = re.compile(r"__[A-Z]+__")

# Per bench: the missing-result control key, the measurement names whose failed .meas
# must fail the bench, the RESULT line its own cases carry, and the prefix of its
# record's result lines.
BENCHES = {
    "tb_latency": ("r6_l0_nom_lat_ns", ("tl", "voh", "vol"),
                   'echo "RESULT r6_l0_lo_lat_ns = $&lat"', "  r6 "),
    "tb_min_width": ("r7_l0_w10_lmax", ("wid", "lmax", "vol"),
                     'echo "RESULT r7_l0_w2_wid_ns = $&wid_ns"', "  r7 "),
    "tb_supply_headroom": ("r2_v3p30_l0_droop_lmax", ("tl", "voh", "vol", "lmax"),
                           'echo "RESULT r2_v3p30_l0_droop_lmax = $&lmax"', "  supply "),
}
ALL_MEAS = sorted({name for _, names, _, _ in BENCHES.values() for name in names})

NGSPICE_STUB = r"""#!/usr/bin/env python3
# Test double for tests/test_detector_cases_run.py: the batch form (-b -o <log>
# <deck>) copies the deck to $DCR_CAPTURE and writes one numeric RESULT line per key
# the deck echoes instead of simulating, plus the failed measurement $DCR_FAIL names,
# if any. The record header also calls --version.
import os, re, sys
if sys.argv[1] == "--version":
    print("ngspice-47.1 (stub for tests/test_detector_cases_run.py)")
    sys.exit(0)
log, deck = sys.argv[3], sys.argv[4]
text = open(deck).read()
if os.environ.get("DCR_CAPTURE"):
    open(os.environ["DCR_CAPTURE"], "w").write(text)
with open(log, "w") as out:
    for key in re.findall(r'^echo "RESULT (\S+) = \$&\S+"', text, re.M):
        if os.environ.get("DCR_PREASSERT") and key.startswith("r6_l0_lo_"):
            if key.endswith("_lat_ns"):
                continue  # ngspice skips the crossing when live is already high
            if key.endswith("_vol"):
                out.write(f"RESULT {key} = 1.6\n")
                continue
        width = re.search(r"_w(\d+)_wid_ns$", key)
        if width:
            out.write(f"RESULT {key} = {width.group(1)}\n")
            continue
        if key.startswith(("vref_", "vsup_")):
            out.write(f"RESULT {key} = {1.88 if key.startswith('vref_') else 3.3}\n")
            continue
        for suffix, value in (("_vol", "0.0001"), ("_lmax", "1.65"), ("_lat_ns", "2.5"), ("_voh", "1.6")):
            if key.endswith(suffix):
                out.write(f"RESULT {key} = {value}\n")
                break
        else:
            sys.exit(f"stub has no value for {key}")
    if os.environ.get("DCR_FAIL"):
        out.write(f" meas tran {os.environ['DCR_FAIL']} find v(live) failed!\n")
"""

KLT_STUB = """\
#!/bin/sh
# Test double for tests/test_detector_cases_run.py: pdk_pin_resolve takes the PDK root
# from `pdk find`; pdk_record_header needs `--version` to succeed.
case "$1" in
  --version) echo "klt 0.8.0 (stub for tests/test_detector_cases_run.py)" ;;
  pdk) echo "root: $DCR_FAKE_PDK_ROOT" ;;
  *) exit 2 ;;
esac
"""

if shutil.which("jq") is None:
    sys.exit("the bench drivers read the pin and the threshold table with jq: "
             "none found on PATH")


def executable_tmpdir():
    """Use the checkout for fixture executables when the default tempdir is noexec."""
    for base in (tempfile.gettempdir(), ROOT):
        if not os.statvfs(base).f_flag & os.ST_NOEXEC:
            return tempfile.TemporaryDirectory(dir=base, prefix=".detector-cases-run-")
    raise RuntimeError("Fixture needs an executable tempdir or checkout")


def run_bench(tmp, bench, drop=None, fail=None, record=PREVIOUS, supply=None, preassert=False):
    """Run the real sim/<bench>/run.sh over the stub ngspice. Returns (proc, record
    path, captured deck, fake model lib)."""
    pin = json.loads(PIN.read_text(encoding="utf-8"))
    bin_dir = tmp / "bin"
    bin_dir.mkdir()
    env = {k: v for k, v in os.environ.items()
           if k not in ("PDK_ROOT", "KLT", "PDK_PIN", "RECORD", "NEGCTL_DROP_KEY",
                        "SUPPLIES_OVERRIDE", "LEVELS_OVERRIDE", "VSUP", "DCR_PREASSERT")}
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    for name, body in (("ngspice", NGSPICE_STUB), ("klt", KLT_STUB)):
        stub = bin_dir / name
        stub.write_text(body, encoding="utf-8")
        stub.chmod(0o755)
        resolved = shutil.which(name, path=env["PATH"])
        if resolved != str(stub):
            raise RuntimeError(f"Expected {name} to resolve to fixture {stub}, got {resolved!r}")
    pdk_root = tmp / "pdk"
    lib_dir = pdk_root / pin["variant"] / "libs.tech" / "combined"
    lib_dir.mkdir(parents=True)
    (pdk_root / pin["variant"] / "SOURCES").write_text(pin["sources_line"] + "\n", encoding="utf-8")
    lib = lib_dir / "sky130.lib.spice"
    lib.write_text("".join(f".lib {s}\n.include fake_model.spice\n.endl {s}\n" for s in ("tt", "ss", "ff", "sf", "fs")), encoding="utf-8")
    (lib_dir / "fake_model.spice").write_text("* fake model\n", encoding="utf-8")
    capture, record_path = tmp / "deck.spice", tmp / "record.txt"
    if record is not None:
        record_path.write_bytes(record)
    env.update(RECORD=str(record_path), DCR_FAKE_PDK_ROOT=str(pdk_root), DCR_CAPTURE=str(capture))
    if preassert:
        env["DCR_PREASSERT"] = "1"
    if supply is not None:
        env["VSUP"] = supply
    if drop:
        env["NEGCTL_DROP_KEY"] = drop
    if fail:
        env["DCR_FAIL"] = fail
    proc = subprocess.run(["bash", str(ROOT / "sim" / bench / "run.sh")], cwd=tmp, env=env,
                          capture_output=True, text=True, timeout=120, check=False)
    return proc, record_path, capture, lib


class DetectorCasesRunTest(unittest.TestCase):
    def test_normal_run_renders_the_fixture_and_records(self):
        for bench, (_, _, own, result_line) in BENCHES.items():
            with self.subTest(bench=bench), executable_tmpdir() as tmp:
                proc, record, deck, lib = run_bench(pathlib.Path(tmp), bench)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(proc.stderr, "")
                text = deck.read_text(encoding="utf-8")
                lines = text.splitlines()
                # $net is "$sim/../design/detector_top.spice" with $sim = "$here/..", unnormalised.
                netlist = ROOT / "sim" / bench / ".." / ".." / "design" / "detector_top.spice"
                missing = [line for line in (f'.lib "{lib}" tt', f'.include "{netlist}"', own)
                           if line not in lines]
                self.assertEqual(missing, [], "the deck handed to ngspice is not the fixture")
                unfilled = [line for line in lines
                            if not line.startswith("*") and PLACEHOLDER.search(line)]
                self.assertEqual(unfilled, [], "a fixture placeholder survived rendering")
                self.assertIn(".nodeset v(xdut.xref.vd)=1.2 v(xdut.xref.vm)=0.6", lines)
                self.assertEqual(text.count("let vref_xdut_"), text.count("\ntran "))
                written = record.read_bytes()
                self.assertTrue(written.startswith(
                    f"label: SIMULATED (not measured); testbench sim/{bench}/run.sh "
                    "+ sim/lib/detector_top_cases.spice;".encode()), written)
                self.assertIn(("\n" + result_line).encode(), written)

    def test_latency_selects_follow_detector_supply(self):
        with executable_tmpdir() as tmp:
            proc, record, deck, _ = run_bench(pathlib.Path(tmp), "tb_latency", supply="2.97")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            lines = deck.read_text().splitlines()
            self.assertIn("alter Vdd dc = 2.97", lines)
            for source in ("Vs0", "Vs1"):
                values = [line.split()[-1] for line in lines if line.startswith(f"alter {source} dc = ")]
                self.assertEqual(values.count("2.97"), 8)
                self.assertEqual(values.count("0"), 8)
            self.assertIn("detector supply 2.97 V", record.read_text())

    def test_latency_preasserted_case_preserves_other_measurements(self):
        with executable_tmpdir() as tmp:
            proc, record, _, _ = run_bench(pathlib.Path(tmp), "tb_latency", preassert=True)
            self.assertEqual(proc.returncode, 4, proc.stderr)
            text = record.read_text()
            self.assertIn("r6_l0_lo: latency unavailable", text)
            self.assertEqual(text.count("  r6 l"), 11)
            self.assertNotIn("tier at this single corner", text)

    def test_negctl_drop_key_fails_closed_and_keeps_the_record(self):
        for bench, (key, _, _, _) in BENCHES.items():
            with self.subTest(bench=bench), executable_tmpdir() as tmp:
                proc, record, _, _ = run_bench(pathlib.Path(tmp), bench, drop=key)
                self.assertEqual(proc.returncode, 3, proc.stderr)
                self.assertEqual(proc.stderr.splitlines()[0],
                                 f"FAIL: missing or invalid '{key}' result in ngspice log")
                self.assertEqual(record.read_bytes(), PREVIOUS)

    def test_failed_measurement_in_the_bench_list_dumps_the_log(self):
        for bench, (_, names, _, _) in BENCHES.items():
            for name in names:
                with self.subTest(bench=bench, meas=name), executable_tmpdir() as tmp:
                    proc, record, _, _ = run_bench(pathlib.Path(tmp), bench, fail=name)
                    self.assertEqual(proc.returncode, 3, proc.stderr)
                    lines = proc.stderr.splitlines()
                    self.assertEqual(lines[0], MEAS_FAIL)
                    self.assertIn(f" meas tran {name} find v(live) failed!", lines)
                    self.assertEqual(record.read_bytes(), PREVIOUS)

    def test_failed_measurement_outside_the_bench_list_passes(self):
        for bench, (_, names, _, _) in BENCHES.items():
            name = next(n for n in ALL_MEAS if n not in names)
            with self.subTest(bench=bench, meas=name), executable_tmpdir() as tmp:
                proc, record, _, _ = run_bench(pathlib.Path(tmp), bench, fail=name)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertNotEqual(record.read_bytes(), PREVIOUS)


if __name__ == "__main__":
    unittest.main()

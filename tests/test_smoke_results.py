"""Exercise the smoke driver's validate-then-record path end to end, without ngspice or a PDK.

sim/smoke/run.sh validates three RESULT lines in the ngspice log with the shared
require_results (sim/lib/ngspice_run.sh) and copies the validated values into
its record. The deck echoes every measurement as `RESULT <key> = <value>`
(sim/smoke/smoke.spice), the one line grammar every other bench uses, so the
number grammar, first-line-wins and lookalike-key rules are
tests/test_require_results.py's. What is smoke's own, and checked here: the
results section is written from exactly the three validated values in key order,
a missing or malformed key exits 3 naming the key and leaves the record
destination absent or as it was, and the native `.meas` printout that still
shares the log neither stands in for a RESULT line nor reaches the record.

The real sim/smoke/run.sh is run with ngspice, klt and jq stubbed on PATH
(stubs first, so a host tool cannot answer) and a fake PDK root laid out the
way pdk_pin_resolve expects, so the production validation and record-writing
path is what gets exercised, including the RECORD destination on failure.
No PDK, no real ngspice, no klt, no jq needed.

Fixtures: the results section of the committed smoke record is the positive
fixture and must come back byte for byte; the negative cases start from it and
omit a key or corrupt its value.
"""

import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DRIVER = ROOT / "sim/smoke/run.sh"
PIN = ROOT / "sim/pdk.json"
COMMITTED = ROOT / "sim/smoke/records/2026-12-07-smoke-tt.txt"
RESULTS = b"results:\n"
KEYS = ("id_nfet_ua", "tphl", "tplh")
NATIVE = {
    "tphl": b"tphl                =  4.83433e-11 targ=  1.09834e-09 trig=  1.05000e-09\n",
    "tplh": b"tplh                =  5.75619e-11 targ=  6.20756e-09 trig=  6.15000e-09\n",
}
PREVIOUS = b"previous record\n"
MALFORMED = ("-nan", "1.2oops", "", "1\x002", "1 V", "1\r")

NGSPICE_STUB = """\
#!/bin/sh
# Test double for tests/test_smoke_results.py: the batch form copies the fixture
# log to the -o target instead of simulating. The header also calls --version.
case "$1" in
  --version) echo "ngspice-47.1 (stub for tests/test_smoke_results.py)" ;;
  -b) [ "$2" = -o ] || exit 2; cat "$SMOKE_FIXTURE_LOG" > "$3" ;;
  *) exit 2 ;;
esac
"""

KLT_STUB = """\
#!/bin/sh
# Test double for tests/test_smoke_results.py: pdk_pin_resolve takes the PDK root
# from `pdk find`; pdk_record_header needs `--version` to succeed.
case "$1" in
  --version) echo "klt 0.8.0 (stub for tests/test_smoke_results.py)" ;;
  pdk) echo "root: $SMOKE_FAKE_PDK_ROOT" ;;
  *) exit 2 ;;
esac
"""

JQ_STUB = """\
#!/bin/sh
# Test double for tests/test_smoke_results.py: pdk_pin_resolve reads .variant and
# .sources_line from the real pin with `jq -er <key> <file>`. Answer the same two
# lookups, so the fake PDK is checked against the committed pin.
exec python3 -I -c 'import json, sys; print(json.load(open(sys.argv[-1]))[sys.argv[-2].lstrip(".")])' "$@"
"""


def committed_results():
    """The committed record's results section, from `results:` to end of file."""
    _, sep, section = COMMITTED.read_bytes().partition(RESULTS)
    assert sep, f"{COMMITTED} has no results section"
    return sep + section


def committed_by_key():
    """The committed record's RESULT lines keyed by their key, exactly as they
    stood in the ngspice log (the record's two-space indent removed)."""
    by_key = {}
    for line in committed_results().splitlines(keepends=True)[1:]:
        key = next(k for k in KEYS if line.startswith(b"  RESULT " + k.encode() + b" ="))
        by_key[key] = line[2:]
    assert set(by_key) == set(KEYS), "committed fixture must carry all three keys"
    return by_key


def log_from(by_key, order=KEYS):
    """A fixture log: the given lines in the given order."""
    return b"".join(by_key[k] for k in order if k in by_key)


def section(by_key):
    """The results section the driver must write for these lines."""
    return RESULTS + b"".join(b"  " + by_key[k] for k in KEYS)


def result_line(key, value):
    """A fixture log line as the deck's `echo "RESULT <key> = $&<key>"` prints it."""
    return f"RESULT {key} = {value}\n".encode()


def executable_tmpdir():
    """Use the checkout for fixture executables when the default tempdir is noexec."""
    for base in (tempfile.gettempdir(), ROOT):
        if not os.statvfs(base).f_flag & os.ST_NOEXEC:
            return tempfile.TemporaryDirectory(dir=base, prefix=".smoke-results-")
    raise RuntimeError("Smoke fixture needs an executable tempdir or checkout")


def run_smoke(tmp, log, record=None):
    """Run the real sim/smoke/run.sh over a fixture log. Returns (proc, record path)."""
    pin = json.loads(PIN.read_text(encoding="utf-8"))
    bin_dir = tmp / "bin"
    bin_dir.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in ("PDK_ROOT", "KLT", "PDK_PIN", "RECORD")}
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    for name, body in (("ngspice", NGSPICE_STUB), ("klt", KLT_STUB), ("jq", JQ_STUB)):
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
    (lib_dir / "sky130.lib.spice").write_text(
        ".lib tt\n.include fake_model.spice\n.endl tt\n", encoding="utf-8")
    (lib_dir / "fake_model.spice").write_text("* fake model\n", encoding="utf-8")
    fixture = tmp / "fixture.log"
    fixture.write_bytes(log)
    record_path = tmp / "record.txt"
    if record is not None:
        record_path.write_bytes(record)
    env["RECORD"] = str(record_path)
    env["SMOKE_FIXTURE_LOG"] = str(fixture)
    env["SMOKE_FAKE_PDK_ROOT"] = str(pdk_root)
    proc = subprocess.run(["bash", str(DRIVER)], cwd=tmp, env=env, capture_output=True,
                          text=True, timeout=60, check=False)
    return proc, record_path


class SmokeResultsTest(unittest.TestCase):
    def check_recorded(self, log, expected):
        with executable_tmpdir() as tmp:
            proc, record = run_smoke(pathlib.Path(tmp), log)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            _, sep, written = record.read_bytes().partition(RESULTS)
            self.assertEqual(sep, RESULTS, "record has no results: section")
            self.assertEqual(sep + written, expected)

    def check_rejected(self, log, key, record=PREVIOUS):
        with executable_tmpdir() as tmp:
            proc, record_path = run_smoke(pathlib.Path(tmp), log, record)
            self.assertEqual(proc.returncode, 3, proc.stderr)
            fail = [line for line in proc.stderr.splitlines() if line.startswith("FAIL:")]
            self.assertEqual(len(fail), 1, proc.stderr)
            self.assertIn(f"'{key}'", fail[0])
            if record is None:
                self.assertFalse(record_path.exists())
            else:
                self.assertEqual(record_path.read_bytes(), record)

    def test_committed_results_reproduce_byte_for_byte(self):
        by_key = committed_by_key()
        self.check_recorded(log_from(by_key), committed_results())
        # The section is in key order whatever order the log prints them in.
        self.check_recorded(log_from(by_key, order=reversed(KEYS)), committed_results())

    def test_native_meas_printout_neither_stands_in_nor_is_recorded(self):
        by_key = committed_by_key()
        # ngspice's own `.meas` printout for a delay is not a RESULT line: with the
        # echo missing, it does not satisfy the key.
        for key, native in NATIVE.items():
            with self.subTest(key=key, standing_in=True):
                self.check_rejected(log_from({**by_key, key: native}), key)
        # Ahead of or after the echo, ahead of or after the other keys, it is ignored.
        tphl, tplh, id_nfet = by_key["tphl"], by_key["tplh"], by_key["id_nfet_ua"]
        for where, log in (
            ("before", b"".join(NATIVE.values()) + log_from(by_key)),
            ("after", log_from(by_key) + b"".join(NATIVE.values())),
            ("interleaved", NATIVE["tphl"] + tphl + NATIVE["tplh"] + tplh + id_nfet),
        ):
            with self.subTest(native=where):
                self.check_recorded(log, committed_results())

    def test_missing_or_malformed_key_fails_closed(self):
        by_key = committed_by_key()
        for key in KEYS:
            others = {k: v for k, v in by_key.items() if k != key}
            with self.subTest(key=key, line="omitted"):
                self.check_rejected(log_from(others), key)
            for value in MALFORMED:
                with self.subTest(key=key, value=value):
                    self.check_rejected(log_from({**others, key: result_line(key, value)}), key)

    def test_rejected_log_leaves_no_record_behind(self):
        by_key = committed_by_key()
        for key in KEYS:
            with self.subTest(key=key):
                malformed = {**by_key, key: result_line(key, "-nan")}
                self.check_rejected(log_from(malformed), key, record=None)


if __name__ == "__main__":
    unittest.main()

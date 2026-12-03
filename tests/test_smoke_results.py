"""Exercise the smoke driver's validate-then-record path end to end, without ngspice or a PDK.

sim/smoke/run.sh checks three measurement lines in the ngspice log and copies
them into its record. Until issue #244 the check was an unanchored prefix match
(`^<key> *= *[0-9.eE+-]+`), so `-nan` and `1.2oops` passed, and the results
section came from a second, broader grep that copied every `RESULT` / `tphl` /
`tplh` line -- a malformed duplicate, or a similarly named key, even when the
first check had passed. The driver now validates the first line of each key
against the complete number grammar require_results uses (anchored to the whole
line; the native targ=/trig= timing suffix is allowed on the delay lines) and
builds the results section from exactly those three validated lines.

The real sim/smoke/run.sh is run with ngspice, klt and jq stubbed on PATH
(stubs first, so a host tool cannot answer) and a fake PDK root laid out the
way pdk_pin_resolve expects, so the production validation and record-writing
path is what gets exercised, including the RECORD destination on failure.
No PDK, no real ngspice, no klt, no jq needed.

Fixtures: the results section of sim/smoke/records/2026-11-15-smoke-tt.txt is
the positive fixture and must come back byte for byte; the negative cases start
from it and omit a key or corrupt its value.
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
COMMITTED = ROOT / "sim/smoke/records/2026-11-15-smoke-tt.txt"
RESULTS = b"results:\n"
RESULT_KEY = "RESULT id_nfet_ua"
KEYS = (RESULT_KEY, "tphl", "tplh")
PREVIOUS = b"previous record\n"
MALFORMED = ("-nan", "1.2oops", "1.2e", "", " ", "1\x002", "1\x00")

NGSPICE_STUB = """\
#!/bin/sh
# Test double for tests/test_smoke_results.py: the batch form copies the fixture
# log to the -o target instead of simulating; --version must satisfy
# pdk_record_header's `ngspice-[0-9.]*` grep.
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
    """The committed measurement lines keyed by their required key, exactly as they
    stood in the ngspice log (the record's two-space indent removed)."""
    by_key = {}
    for line in committed_results().splitlines(keepends=True)[1:]:
        key = next(k for k in KEYS if line.startswith(b"  " + k.encode() + b" "))
        by_key[key] = line[2:]
    assert set(by_key) == set(KEYS), "committed fixture must carry all three keys"
    return by_key


def log_from(by_key, order=KEYS):
    """A fixture log: the given lines in the given order."""
    return b"".join(by_key[k] for k in order if k in by_key)


def section(by_key):
    """The results section the driver must write for these lines."""
    return RESULTS + b"".join(b"  " + by_key[k] for k in KEYS)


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
    (lib_dir / "sky130.lib.spice").write_text("* fake model lib\n", encoding="utf-8")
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

    def test_complete_numbers_are_recorded_verbatim(self):
        by_key = committed_by_key()
        for key in KEYS:
            lines = [f"{key} = {value}\n" for value in
                     ("0", "-1.5", "+2", ".5", "3.", "1e-9", "-4.2E+3", "1.234567e-09")]
            if key != RESULT_KEY:
                lines += [f"{key}   =   4.8e-11 targ= 1.0e-09 trig= 9.5e-10\n", f"{key} = 4.8e-11\n"]
            for line in lines:
                with self.subTest(key=key, line=line.rstrip("\n")):
                    changed = {**by_key, key: line.encode()}
                    self.check_recorded(log_from(changed), section(changed))

    def test_missing_or_malformed_key_fails_closed(self):
        by_key = committed_by_key()
        for key in KEYS:
            others = {k: v for k, v in by_key.items() if k != key}
            with self.subTest(key=key, line="omitted"):
                self.check_rejected(log_from(others), key)
            lines = [f"{key} = {value}\n" for value in MALFORMED]
            if key != RESULT_KEY:
                lines += [f"{key} = {value} targ= 1.0e-09 trig= 9.5e-10\n" for value in MALFORMED]
                lines += [f"{key} = 4.8e-11{suffix}\n" for suffix in
                          (" targ= 1.0e-09", " targ= 1.0e-09 trig=", " targ= abc trig= 1.0e-09",
                           " targ= 1\x002 trig= 1.0e-09")]
            for line in lines:
                with self.subTest(key=key, line=line.rstrip("\n")):
                    self.check_rejected(log_from({**others, key: line.encode()}), key)

    def test_rejected_log_leaves_no_record_behind(self):
        by_key = committed_by_key()
        for key in KEYS:
            with self.subTest(key=key):
                self.check_rejected(log_from({**by_key, key: f"{key} = -nan\n".encode()}), key, record=None)

    def test_first_measurement_decides(self):
        by_key = committed_by_key()
        for key in KEYS:
            good, bad = by_key[key], f"{key} = -nan\n".encode()
            # A malformed duplicate after a valid first line never reaches the record.
            with self.subTest(key=key, order="valid first"):
                self.check_recorded(log_from({**by_key, key: good + bad}), section(by_key))
            # A well-formed duplicate never stands in for a malformed first line,
            # including when horizontal whitespace (tab/spaces) precedes '=' or a NUL is embedded.
            for label, first in (
                ("space-eq malformed", bad),
                ("tab-eq malformed", f"{key}\t= -nan\n".encode()),
                ("mixed-blank-eq malformed", f"{key} \t= -nan\n".encode()),
                ("no-space-eq malformed", f"{key}=-nan\n".encode()),
                ("tab-eq numeric", f"{key}\t= 4.8e-11\n".encode()),
                ("nul-embedded", f"{key} = 1\x002\n".encode()),
            ):
                with self.subTest(key=key, order=label):
                    self.check_rejected(log_from({**by_key, key: first + good}), key)

    def test_similar_keys_are_neither_accepted_nor_recorded(self):
        by_key = committed_by_key()
        # A similarly named key does not satisfy a missing one ...
        for key, lookalike in ((RESULT_KEY, "RESULT id_nfet_ua_live = 7\n"),
                               ("tphl", "tphl_slow = 4.8e-11 targ= 1.0e-09 trig= 9.5e-10\n"),
                               ("tplh", "xtplh = 4.8e-11\n")):
            with self.subTest(key=key, lookalike=lookalike.rstrip("\n")):
                others = {k: v for k, v in by_key.items() if k != key}
                self.check_rejected(log_from({**others, key: lookalike.encode()}), key)
        # ... and never reaches the record next to the real ones, before or after them.
        extras = b"RESULT id_nfet_ua_live = 7\nRESULT other = 1\ntphl_slow = -nan\nxtplh = 1\n"
        real = log_from(by_key)
        for where, log in (("before", extras + real), ("after", real + extras)):
            with self.subTest(extras=where):
                self.check_recorded(log, committed_results())


if __name__ == "__main__":
    unittest.main()

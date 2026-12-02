"""PDK-free regression tests for native DRC deck and layout selection."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent


def executable_tmpdir():
    """A temporary directory on a filesystem that is not mounted noexec."""
    for base in (None, ROOT):
        if base is None:
            candidate = Path(tempfile.gettempdir())
        else:
            candidate = base
        if not os.statvfs(candidate).f_flag & os.ST_NOEXEC:
            return tempfile.TemporaryDirectory(dir=candidate, prefix=".drc-inputs-")
    raise unittest.SkipTest("no executable temporary directory available")


class NativeDrcInputs(unittest.TestCase):
    def test_generated_layouts_do_not_affect_freshness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", root], check=True)
            guard = root / "tests/test_native_drc_fresh.py"
            guard.parent.mkdir()
            shutil.copy(ROOT / "tests" / guard.name, guard)
            for block in ("comparator", "glitch_filter"):
                directory = Path("layout") / block
                (root / directory).mkdir(parents=True)
                for name in (f"{block}.gds", "drc.native.report.json"):
                    shutil.copy(ROOT / directory / name, root / directory / name)
            subprocess.run(["git", "add", "layout"], cwd=root, check=True)
            glitch = root / "layout/glitch_filter"
            for name in ("glitch_filter.generated.gds", "reprobe.generated.gds"):
                (glitch / name).write_bytes(b"intermediate")
            cmd = [sys.executable, "-I", guard]
            subprocess.run(cmd, check=True)

            report = glitch / "drc.native.report.json"
            report.unlink()
            missing = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(missing.returncode, 1)
            self.assertIn("missing layout/glitch_filter/drc.native.report.json", missing.stderr)
            shutil.copy(root / "layout/comparator/drc.native.report.json", report)
            swapped = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(swapped.returncode, 1)
            self.assertIn("native report input hash", swapped.stderr)

    def test_runner_uses_symlinked_active_deck(self):
        with executable_tmpdir() as tmp:
            root = Path(tmp)
            pdk = root / "pdk"
            variant = root / "installed/sky130A"
            deck = Path("libs.tech/klayout/drc/sky130A_mr.drc")
            for directory, contents in ((variant, "active"), (pdk / "archive/sky130A", "archive")):
                (directory / deck).parent.mkdir(parents=True)
                (directory / deck).write_text(contents)
            (pdk / "sky130A").symlink_to(variant, target_is_directory=True)

            # Stand in for klt discovery and capture the actual file handed to DRC.
            klt = root / "klt"
            klt.write_text(f"#!{sys.executable}\n" + """
import json, os, sys
from pathlib import Path
if sys.argv[1:3] == ["pdk", "find"]:
    root = os.environ["PDK_ROOT"]
    print(json.dumps({"root": root, "assets": {"klayout": root + "/sky130A/libs.tech/klayout"}}))
elif sys.argv[1] == "drc":
    deck = Path(sys.argv[sys.argv.index("--deck-file") + 1])
    Path("selected-deck").write_text(deck.read_text())
    sys.exit(1)
""")
            klt.chmod(0o755)
            runner = root / "drc-native-mr.sh"
            shutil.copy(ROOT / "layout" / runner.name, runner)
            # jq is not a guard prerequisite: a jq that always fails proves the
            # runner does not need it.
            jq = root / "jq"
            jq.write_text("#!/bin/sh\nexit 127\n")
            jq.chmod(0o755)
            block = root / "comparator"
            block.mkdir()
            env = dict(os.environ, PDK_ROOT=str(pdk), PATH=f"{root}:{os.environ['PATH']}")
            result = subprocess.run(["bash", runner, "comparator"], env=env)
            self.assertEqual(result.returncode, 1)
            self.assertEqual((block / "selected-deck").read_text(), "active")

            (variant / deck).unlink()
            (block / "selected-deck").unlink()
            missing = subprocess.run(["bash", runner, "comparator"], env=env, capture_output=True)
            self.assertEqual(missing.returncode, 5)
            self.assertFalse((block / "selected-deck").exists())


if __name__ == "__main__":
    unittest.main()

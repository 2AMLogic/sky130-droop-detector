"""PDK-free regression tests for native DRC deck, layout selection, and path scrubbing."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRUB_SCRIPT = ROOT / "layout" / "scrub_native_drc_report.py"
MR_BLOCKS = ("comparator", "flag_logic", "threshold_ref")


def install_stub_env_provenance(pkg_root: Path) -> None:
    """Install a stdlib-only stand-in for klayout_tools.env_provenance."""
    pkg = pkg_root / "klayout_tools"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "env_provenance.py").write_text(
        """def _walk(obj, prefix=""):
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield from _walk(value, f"{prefix}.{key}" if prefix else key)
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            yield from _walk(value, f"{prefix}.{idx}" if prefix else str(idx))
    elif isinstance(obj, str):
        yield prefix, obj


def find_absolute_path_fields(payload):
    return [
        {"field": field, "match": text}
        for field, text in _walk(payload)
        if text.startswith("/")
    ]
"""
    )


def write_stub_klt(path: Path) -> None:
    """Write a stub klt CLI driven by environment variables."""
    path.write_text(
        f"#!{sys.executable}\n"
        + """
import json
import os
from pathlib import Path
import shutil
import sys

if sys.argv[1:2] == ["--version"]:
    print("klt 0.0-stub")
elif sys.argv[1:3] == ["pdk", "find"]:
    print(
        json.dumps(
            {
                "root": os.environ["PDK_ROOT"],
                "assets": {"klayout": os.environ["STUB_KLAYOUT_DIR"]},
            }
        )
    )
elif sys.argv[1:2] == ["drc"]:
    out = Path(sys.argv[sys.argv.index("-o") + 1])
    shutil.copy(os.environ["STUB_REPORT_SRC"], out)
    sys.exit(int(os.environ.get("STUB_DRC_RC", "4")))
else:
    sys.exit(f"unexpected klt args: {sys.argv[1:]}")
"""
    )
    path.chmod(0o755)


def setup_runner_workspace(root: Path) -> tuple[Path, Path, Path, Path]:
    """Copy both runners and the shared scrubber into a temp workspace."""
    pkg_root = root / "stub_pkg"
    install_stub_env_provenance(pkg_root)
    write_stub_klt(root / "klt")

    layout_dir = root / "layout"
    layout_dir.mkdir()
    shutil.copy(SCRUB_SCRIPT, layout_dir / SCRUB_SCRIPT.name)
    mr_runner = layout_dir / "drc-native-mr.sh"
    shutil.copy(ROOT / "layout" / "drc-native-mr.sh", mr_runner)
    glitch_dir = layout_dir / "glitch_filter"
    glitch_dir.mkdir()
    glitch_runner = glitch_dir / "drc-native.sh"
    shutil.copy(ROOT / "layout" / "glitch_filter" / "drc-native.sh", glitch_runner)
    for block in MR_BLOCKS:
        (layout_dir / block).mkdir()
    return layout_dir, mr_runner, glitch_runner, pkg_root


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

    def test_shared_report_path_scrub_replays_committed_reports(self):
        self.assertTrue(SCRUB_SCRIPT.is_file(), f"missing shared script: {SCRUB_SCRIPT}")
        with executable_tmpdir() as tmp:
            root = Path(tmp)
            layout_dir, mr_runner, glitch_runner, pkg_root = setup_runner_workspace(root)
            pdk = root / "pdk"

            # Glitch-filter runner: restores absolute klayout_binary and matches committed bytes.
            gf_committed = ROOT / "layout/glitch_filter/drc.native.report.json"
            gf_bytes = gf_committed.read_bytes()
            gf_data = json.loads(gf_bytes)
            gf_data["environment"]["klayout_binary"] = "/opt/klayout/bin/klayout"
            gf_src = root / "gf_raw.json"
            gf_src.write_text(json.dumps(gf_data, indent=2) + "\n")

            env = dict(
                os.environ,
                PATH=f"{root}:{os.environ['PATH']}",
                PYTHONPATH=str(pkg_root),
                STUB_REPORT_SRC=str(gf_src),
                STUB_DRC_RC="4",
            )
            res = subprocess.run(
                ["bash", glitch_runner],
                check=False,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 4, res.stderr)
            self.assertEqual((layout_dir / "glitch_filter/drc.native.report.json").read_bytes(), gf_bytes)

            # MR runner: restores absolute klayout_binary and absolute deck path for all three blocks.
            for block in MR_BLOCKS:
                committed = ROOT / "layout" / block / "drc.native.report.json"
                committed_bytes = committed.read_bytes()
                data = json.loads(committed_bytes)
                data["environment"]["klayout_binary"] = "/opt/klayout/bin/klayout"
                deck_field = data["deck"]
                self.assertTrue(deck_field.startswith("$PDK_ROOT/"), deck_field)
                rel_deck = Path(deck_field.removeprefix("$PDK_ROOT/"))
                deck_abs = pdk / rel_deck
                deck_abs.parent.mkdir(parents=True, exist_ok=True)
                deck_abs.write_text("# stub deck\n")
                data["deck"] = str(deck_abs)

                src = root / f"{block}_raw.json"
                src.write_text(json.dumps(data, indent=2) + "\n")
                block_env = dict(
                    env,
                    PDK_ROOT=str(pdk),
                    STUB_KLAYOUT_DIR=str(deck_abs.parent.parent),
                    STUB_REPORT_SRC=str(src),
                )
                res = subprocess.run(
                    ["bash", mr_runner, block],
                    check=False,
                    env=block_env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 4, f"{block}: {res.stderr}")
                self.assertEqual(
                    (layout_dir / block / "drc.native.report.json").read_bytes(),
                    committed_bytes,
                    f"{block}: scrubbed report bytes differed from committed report",
                )

    def test_shared_report_path_scrub_rejects_unrelated_absolute_paths(self):
        self.assertTrue(SCRUB_SCRIPT.is_file(), f"missing shared script: {SCRUB_SCRIPT}")
        sentinel = b'{"sentinel": true}\n'
        with executable_tmpdir() as tmp:
            root = Path(tmp)
            layout_dir, mr_runner, glitch_runner, pkg_root = setup_runner_workspace(root)
            pdk = root / "pdk"
            base_env = dict(
                os.environ,
                PATH=f"{root}:{os.environ['PATH']}",
                PYTHONPATH=str(pkg_root),
                STUB_DRC_RC="4",
            )

            # glitch_filter rejects an unrelated absolute path and leaves prior report intact.
            gf_target = layout_dir / "glitch_filter/drc.native.report.json"
            gf_target.write_bytes(sentinel)
            gf_data = json.loads((ROOT / "layout/glitch_filter/drc.native.report.json").read_text())
            gf_data["environment"]["klayout_binary"] = "/opt/klayout/bin/klayout"
            gf_data["file"]["path"] = "/home/tester/work/leak.gds"
            gf_src = root / "gf_leak.json"
            gf_src.write_text(json.dumps(gf_data, indent=2) + "\n")
            res = subprocess.run(
                ["bash", glitch_runner],
                check=False,
                env=dict(base_env, STUB_REPORT_SRC=str(gf_src)),
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("absolute host path(s)", res.stderr)
            self.assertEqual(gf_target.read_bytes(), sentinel)
            self.assertEqual(list((layout_dir / "glitch_filter").glob(".drc.native.*")), [])

            # glitch_filter also rejects an absolute deck path (only MR runner normalizes deck).
            gf_deck_data = json.loads((ROOT / "layout/glitch_filter/drc.native.report.json").read_text())
            gf_deck_data["deck"] = "/opt/pdk/sky130A/libs.tech/klayout/drc/sky130A.lydrc"
            gf_deck_src = root / "gf_abs_deck.json"
            gf_deck_src.write_text(json.dumps(gf_deck_data, indent=2) + "\n")
            res = subprocess.run(
                ["bash", glitch_runner],
                check=False,
                env=dict(base_env, STUB_REPORT_SRC=str(gf_deck_src)),
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("absolute host path(s)", res.stderr)
            self.assertEqual(gf_target.read_bytes(), sentinel)

            # MR blocks reject an unrelated absolute path and leave prior report intact.
            for block in MR_BLOCKS:
                target = layout_dir / block / "drc.native.report.json"
                target.write_bytes(sentinel)
                data = json.loads((ROOT / "layout" / block / "drc.native.report.json").read_text())
                rel_deck = Path(data["deck"].removeprefix("$PDK_ROOT/"))
                deck_abs = pdk / rel_deck
                deck_abs.parent.mkdir(parents=True, exist_ok=True)
                deck_abs.write_text("# stub deck\n")
                data["environment"]["klayout_binary"] = "/opt/klayout/bin/klayout"
                data["deck"] = str(deck_abs)
                data["file"]["path"] = "/home/tester/work/leak.gds"

                src = root / f"{block}_leak.json"
                src.write_text(json.dumps(data, indent=2) + "\n")
                block_env = dict(
                    base_env,
                    PDK_ROOT=str(pdk),
                    STUB_KLAYOUT_DIR=str(deck_abs.parent.parent),
                    STUB_REPORT_SRC=str(src),
                )
                res = subprocess.run(
                    ["bash", mr_runner, block],
                    check=False,
                    env=block_env,
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(res.returncode, 0, block)
                self.assertIn("absolute host path(s)", res.stderr)
                self.assertEqual(target.read_bytes(), sentinel)
                self.assertEqual(list((layout_dir / block).glob(".drc.native.*")), [])

            # MR runner rejects an absolute deck path that does not match the selected deck.
            comp_target = layout_dir / "comparator/drc.native.report.json"
            comp_data = json.loads((ROOT / "layout/comparator/drc.native.report.json").read_text())
            rel_deck = Path(comp_data["deck"].removeprefix("$PDK_ROOT/"))
            deck_abs = pdk / rel_deck
            comp_data["deck"] = "/other/pdk/sky130A_mr.drc"
            comp_src = root / "comparator_wrong_deck.json"
            comp_src.write_text(json.dumps(comp_data, indent=2) + "\n")
            res = subprocess.run(
                ["bash", mr_runner, "comparator"],
                check=False,
                env=dict(
                    base_env,
                    PDK_ROOT=str(pdk),
                    STUB_KLAYOUT_DIR=str(deck_abs.parent.parent),
                    STUB_REPORT_SRC=str(comp_src),
                ),
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("absolute host path(s)", res.stderr)
            self.assertEqual(comp_target.read_bytes(), sentinel)

    def test_scrub_script_requires_deck_and_pdk_root_together(self):
        self.assertTrue(SCRUB_SCRIPT.is_file(), f"missing shared script: {SCRUB_SCRIPT}")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg_root = root / "stub_pkg"
            install_stub_env_provenance(pkg_root)
            report = root / "report.json"
            report.write_text("{}\n")
            env = dict(os.environ, PYTHONPATH=str(pkg_root))
            for extra in (["--deck", "/a/b"], ["--pdk-root", "/a"]):
                res = subprocess.run(
                    [sys.executable, str(SCRUB_SCRIPT), *extra, "--", str(report)],
                    check=False,
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 2, f"{extra}: {res.stderr}")
                self.assertIn("--deck and --pdk-root", res.stderr)

    def test_both_runners_delegate_to_shared_scrub_script(self):
        with executable_tmpdir() as tmp:
            root = Path(tmp)
            write_stub_klt(root / "klt")
            layout_dir = root / "layout"
            layout_dir.mkdir()
            mr_runner = layout_dir / "drc-native-mr.sh"
            shutil.copy(ROOT / "layout" / "drc-native-mr.sh", mr_runner)
            glitch_dir = layout_dir / "glitch_filter"
            glitch_dir.mkdir()
            glitch_runner = glitch_dir / "drc-native.sh"
            shutil.copy(ROOT / "layout" / "glitch_filter" / "drc-native.sh", glitch_runner)
            (layout_dir / "comparator").mkdir()

            marker = root / "scrub-calls.jsonl"
            (layout_dir / SCRUB_SCRIPT.name).write_text(
                f"import json, sys\n"
                f"with open({str(marker)!r}, 'a', encoding='utf-8') as f:\n"
                f"    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
            )

            pdk = root / "pdk"
            deck_abs = pdk / "sky130A/libs.tech/klayout/drc/sky130A_mr.drc"
            deck_abs.parent.mkdir(parents=True)
            deck_abs.write_text("# stub deck\n")
            src = root / "dummy.json"
            src.write_text("{}\n")
            env = dict(
                os.environ,
                PATH=f"{root}:{os.environ['PATH']}",
                PDK_ROOT=str(pdk),
                STUB_KLAYOUT_DIR=str(deck_abs.parent.parent),
                STUB_REPORT_SRC=str(src),
                STUB_DRC_RC="0",
            )

            res_gf = subprocess.run(
                ["bash", glitch_runner], check=False, env=env, capture_output=True, text=True
            )
            self.assertEqual(res_gf.returncode, 0, res_gf.stderr)
            res_mr = subprocess.run(
                ["bash", mr_runner, "comparator"],
                check=False,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(res_mr.returncode, 0, res_mr.stderr)

            self.assertTrue(marker.is_file(), "runners did not invoke scrub_native_drc_report.py")
            calls = [json.loads(line) for line in marker.read_text().splitlines()]
            self.assertEqual(len(calls), 2, calls)
            self.assertNotIn("--deck", calls[0])
            self.assertIn("--deck", calls[1])
            self.assertIn(str(deck_abs), calls[1])
            self.assertIn("--pdk-root", calls[1])
            self.assertIn(str(pdk), calls[1])


if __name__ == "__main__":
    unittest.main()

"""PDK-free regression tests for native DRC deck, layout selection, and path scrubbing."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRUB_SCRIPT = ROOT / "layout" / "scrub_native_drc_report.py"
KLT_PY_HELPER = ROOT / "layout" / "klt-python.sh"
MR_BLOCKS = ("comparator", "flag_logic", "glitch_filter", "threshold_ref", "detector_top")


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


def write_stub_klt(path: Path, shebang: str = f"#!{sys.executable}") -> None:
    """Write a stub klt CLI driven by environment variables.

    ``shebang`` is the launcher's first line, the one the klt-interpreter
    lookup reads: a direct path by default, ``#!/usr/bin/env python3`` for a
    uvx/pipx-style launcher that names no interpreter path.
    """
    path.write_text(
        f"{shebang}\n"
        + """
import json
import os
import shutil
import sys

if sys.argv[1:2] == ["--version"]:
    print("klt 0.0-stub")
elif sys.argv[1:3] == ["pdk", "find"]:
    root = os.environ["PDK_ROOT"]
    klayout = os.environ.get("STUB_KLAYOUT_DIR", f"{root}/sky130A/libs.tech/klayout")
    print(json.dumps({"root": root, "assets": {"klayout": klayout}}))
elif sys.argv[1:2] == ["drc"]:
    if capture := os.environ.get("STUB_CAPTURE_DECK"):
        shutil.copyfile(sys.argv[sys.argv.index("--deck-file") + 1], capture)
    if args_log := os.environ.get("STUB_CAPTURE_ARGS"):
        with open(args_log, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
    if src := os.environ.get("STUB_REPORT_SRC"):
        shutil.copyfile(src, sys.argv[sys.argv.index("-o") + 1])
    sys.exit(int(os.environ.get("STUB_DRC_RC", "4")))
else:
    sys.exit(f"unexpected klt args: {sys.argv[1:]}")
"""
    )
    path.chmod(0o755)


def setup_runner_workspace(root: Path) -> tuple[Path, Path, Path, dict[str, str]]:
    """Copy both runners, the scrubber and the interpreter helper, pointed at the workspace stubs."""
    pkg_root = root / "stub_pkg"
    install_stub_env_provenance(pkg_root)
    write_stub_klt(root / "klt")

    layout_dir = root / "layout"
    layout_dir.mkdir()
    shutil.copy(SCRUB_SCRIPT, layout_dir / SCRUB_SCRIPT.name)
    shutil.copy(KLT_PY_HELPER, layout_dir / KLT_PY_HELPER.name)
    mr_runner = layout_dir / "drc-native-mr.sh"
    shutil.copy(ROOT / "layout" / "drc-native-mr.sh", mr_runner)
    for block in MR_BLOCKS:
        (layout_dir / block).mkdir()
    glitch_runner = layout_dir / "glitch_filter" / "drc-native.sh"
    shutil.copy(ROOT / "layout" / "glitch_filter" / "drc-native.sh", glitch_runner)
    env = {key: value for key, value in os.environ.items() if not key.startswith("STUB_")}
    env.update(PATH=f"{root}:{env['PATH']}", PYTHONPATH=str(pkg_root))
    return layout_dir, mr_runner, glitch_runner, env


def stage_mr_deck(pdk: Path, deck_field: str) -> tuple[Path, dict[str, str]]:
    deck = pdk / Path(deck_field).relative_to("$PDK_ROOT")
    deck.parent.mkdir(parents=True, exist_ok=True)
    deck.write_text("# stub deck\n")
    return deck, {"PDK_ROOT": str(pdk), "STUB_KLAYOUT_DIR": str(deck.parent.parent)}


def unscrubbed_committed_report(block: str, pdk: Path):
    """A committed MR report as klt wrote it before the scrub.

    ``klayout_binary`` is restored; the ``$PDK_ROOT``-relative deck is staged
    under ``pdk`` and restored to that absolute path. Returns the committed
    bytes, the raw report, the staged deck and the environment resolving it.
    """
    committed = (ROOT / "layout" / block / "drc.native.report.json").read_bytes()
    data = json.loads(committed)
    data["environment"]["klayout_binary"] = "/opt/klayout/bin/klayout"
    deck_field = data["deck"]
    if not deck_field.startswith("$PDK_ROOT/"):
        raise AssertionError(f"{block}: committed deck {deck_field!r} is not $PDK_ROOT-relative")
    deck_abs, mr_env = stage_mr_deck(pdk, deck_field)
    data["deck"] = str(deck_abs)
    return committed, data, deck_abs, mr_env


def option(argv: list[str], flag: str) -> str:
    return argv[argv.index(flag) + 1]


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


def env_without_klt() -> dict[str, str]:
    """The environment with every PATH entry that offers an executable ``klt`` removed."""
    kept = [
        entry
        for entry in os.environ["PATH"].split(os.pathsep)
        if not os.access(os.path.join(entry or ".", "klt"), os.X_OK)
    ]
    path = os.pathsep.join(kept)
    lookup_tools = all(shutil.which(tool, path=path) for tool in ("head", "sed"))
    if shutil.which("klt", path=path) or not lookup_tools:
        raise unittest.SkipTest("cannot build a PATH without klt on this host")
    return dict(os.environ, PATH=path)


def tree_state(root: Path) -> dict[str, tuple[int, int]]:
    """Size and mtime of every file under ``root``, keyed by relative path."""
    return {
        str(path.relative_to(root)): (path.stat().st_size, path.stat().st_mtime_ns)
        for path in root.rglob("*")
        if path.is_file()
    }


class NativeDrcInputs(unittest.TestCase):
    def test_capm_clearance_guard_checks_rule_counts_and_deck_top(self):
        blocks = ("glitch_filter", "detector_top")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for block in blocks:
                directory = Path("layout") / block
                (root / directory).mkdir(parents=True)
                gds = (Path("layout") if block == "detector_top" else directory) / f"{block}.gds"
                shutil.copy(ROOT / gds, root / gds)
                report = directory / "drc.native.report.json"
                shutil.copy(ROOT / report, root / report)
            cmd = [sys.executable, "-I", ROOT / "tests/test_native_drc_capm_clearance.py", root]
            subprocess.run(cmd, check=True)
            for block in blocks:
                path = root / "layout" / block / "drc.native.report.json"
                original = path.read_bytes()
                report = json.loads(original)
                truncated = dict(report, rule_counts={"capm.2b_a": 1}, violation_count=1,
                                 violations_truncated=True, violations=[])
                missing_counts = report.copy()
                del missing_counts["rule_counts"]
                wrong_top = json.loads(original)
                wrong_top["provenance"]["deck"]["options"]["top_cell"] = "flag_logic"
                for case, data, detail in (
                    ("truncated", truncated, "1 capm.2b_a"),
                    ("missing counts", missing_counts, "rule_counts"),
                    ("invalid counts", dict(report, rule_counts={"capm.2b_a": False}), "rule_counts"),
                    ("wrong deck top", wrong_top, "top_cell"),
                ):
                    with self.subTest(block=block, case=case):
                        path.write_text(json.dumps(data))
                        result = subprocess.run(cmd, capture_output=True, text=True)
                        self.assertEqual(result.returncode, 1)
                        self.assertIn(f"{block}:", result.stderr)
                        self.assertIn(detail, result.stderr)
                path.write_bytes(original)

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
            top_gds = Path("layout/detector_top.gds")
            top_report = Path("layout/detector_top/drc.native.report.json")
            (root / top_report.parent).mkdir()
            shutil.copy(ROOT / top_gds, root / top_gds)
            shutil.copy(ROOT / top_report, root / top_report)
            subprocess.run(["git", "add", "layout"], cwd=root, check=True)
            glitch = root / "layout/glitch_filter"
            for name in ("glitch_filter.generated.gds", "reprobe.generated.gds"):
                (glitch / name).write_bytes(b"intermediate")
            cmd = [sys.executable, "-I", guard]
            subprocess.run(cmd, check=True)

            (root / top_report).unlink()
            missing = subprocess.run(cmd, capture_output=True, text=True)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn(f"missing {top_report}", missing.stderr)
            shutil.copy(ROOT / top_report, root / top_report)

            report = glitch / "drc.native.report.json"
            report.unlink()
            missing = subprocess.run(cmd, check=False, capture_output=True, text=True)
            self.assertEqual(missing.returncode, 1)
            self.assertIn("missing layout/glitch_filter/drc.native.report.json", missing.stderr)
            shutil.copy(root / "layout/comparator/drc.native.report.json", report)
            swapped = subprocess.run(cmd, check=False, capture_output=True, text=True)
            self.assertEqual(swapped.returncode, 1)
            self.assertIn("native report input hash", swapped.stderr)

    def test_runner_uses_symlinked_active_deck(self):
        with executable_tmpdir() as tmp:
            root = Path(tmp)
            _, mr_runner, _, env = setup_runner_workspace(root)
            pdk = root / "pdk"
            variant = root / "installed/sky130A"
            deck = Path("libs.tech/klayout/drc/sky130A_mr.drc")
            for directory, contents in ((variant, "active"), (pdk / "archive/sky130A", "archive")):
                (directory / deck).parent.mkdir(parents=True)
                (directory / deck).write_text(contents)
            (pdk / "sky130A").symlink_to(variant, target_is_directory=True)

            # jq is not a guard prerequisite: a jq that always fails proves the
            # runner does not need it.
            jq = root / "jq"
            jq.write_text("#!/bin/sh\nexit 127\n")
            jq.chmod(0o755)
            capture = root / "selected-deck"
            env.update(PDK_ROOT=str(pdk), STUB_CAPTURE_DECK=str(capture), STUB_DRC_RC="1")
            cmd = ["bash", mr_runner, "comparator"]
            result = subprocess.run(cmd, check=False, env=env)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(capture.read_text(), "active")

            (variant / deck).unlink()
            capture.unlink()
            missing = subprocess.run(cmd, check=False, env=env, capture_output=True)
            self.assertEqual(missing.returncode, 5)
            self.assertFalse(capture.exists())

    def test_shared_report_path_scrub_replays_committed_reports(self):
        self.assertTrue(SCRUB_SCRIPT.is_file(), f"missing shared script: {SCRUB_SCRIPT}")
        with executable_tmpdir() as tmp:
            root = Path(tmp)
            layout_dir, mr_runner, _, env = setup_runner_workspace(root)
            pdk = root / "pdk"

            # Restore the absolute paths of each block's committed report and
            # replay it: the scrub must give back the committed bytes.
            for block in MR_BLOCKS:
                with self.subTest(block=block):
                    committed_bytes, data, _, mr_env = unscrubbed_committed_report(block, pdk)

                    src = root / f"{block}_raw.json"
                    src.write_text(json.dumps(data, indent=2) + "\n")
                    res = subprocess.run(
                        ["bash", mr_runner, block],
                        check=False,
                        env=dict(env, **mr_env, STUB_REPORT_SRC=str(src)),
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(res.returncode, 4, f"{block}: {res.stderr}")
                    self.assertEqual(
                        (layout_dir / block / "drc.native.report.json").read_bytes(),
                        committed_bytes,
                        f"{block}: scrubbed report bytes differed from committed report",
                    )

    def test_glitch_filter_entry_point_runs_the_shared_mr_deck(self):
        with executable_tmpdir() as tmp:
            root = Path(tmp)
            layout_dir, mr_runner, glitch_runner, env = setup_runner_workspace(root)
            pdk = root / "pdk"
            committed_bytes, data, deck_abs, mr_env = unscrubbed_committed_report(
                "glitch_filter", pdk
            )
            src = root / "gf_raw.json"
            src.write_text(json.dumps(data, indent=2) + "\n")
            args_log = root / "klt-args.jsonl"
            env = dict(env, **mr_env, STUB_REPORT_SRC=str(src), STUB_CAPTURE_ARGS=str(args_log))

            for cmd in (["bash", glitch_runner], ["bash", mr_runner, "glitch_filter"]):
                res = subprocess.run(cmd, check=False, env=env, capture_output=True, text=True)
                self.assertEqual(res.returncode, 4, res.stderr)
                self.assertEqual(
                    (layout_dir / "glitch_filter/drc.native.report.json").read_bytes(),
                    committed_bytes,
                )
            calls = [json.loads(line) for line in args_log.read_text().splitlines()]
            self.assertEqual(len(calls), 2, calls)
            for call in calls:
                self.assertEqual(Path(call["cwd"]), layout_dir / "glitch_filter")
                argv = call["argv"]
                self.assertEqual(argv[0], "drc")
                self.assertEqual(option(argv, "--deck-file"), str(deck_abs))
                deck_vars = [argv[i + 1] for i, a in enumerate(argv) if a == "--deck-var"]
                self.assertEqual(
                    deck_vars,
                    ["feol=true", "beol=true", "offgrid=true", "top_cell=glitch_filter"],
                )
                self.assertEqual(option(argv, "--top"), "glitch_filter")
                self.assertEqual(argv[-1], "glitch_filter.gds")

    def test_shared_report_path_scrub_rejects_unrelated_absolute_paths(self):
        self.assertTrue(SCRUB_SCRIPT.is_file(), f"missing shared script: {SCRUB_SCRIPT}")
        sentinel = b'{"sentinel": true}\n'

        def assert_runner_rejects(cmd, env, target, leaked_path):
            target.write_bytes(sentinel)
            res = subprocess.run(cmd, check=False, env=env, capture_output=True, text=True)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("absolute host path(s)", res.stderr)
            self.assertIn(leaked_path, res.stderr)
            self.assertEqual(target.read_bytes(), sentinel)
            self.assertEqual(list(target.parent.glob(".drc.native.*")), [])

        with executable_tmpdir() as tmp:
            root = Path(tmp)
            layout_dir, mr_runner, glitch_runner, base_env = setup_runner_workspace(root)
            src = root / "raw.json"
            base_env.update(STUB_REPORT_SRC=str(src), STUB_DRC_RC="4")

            # glitch_filter through its documented entry point, comparator
            # through the shared runner: both take the same rejection path.
            for block, cmd in (
                ("glitch_filter", ["bash", glitch_runner]),
                ("comparator", ["bash", mr_runner, "comparator"]),
            ):
                target = layout_dir / block / "drc.native.report.json"
                committed, data, _, mr_env = unscrubbed_committed_report(block, root / "pdk")
                env = dict(base_env, **mr_env)

                with self.subTest(block=block, field="file.path"):
                    data["file"]["path"] = "/home/tester/work/leak.gds"
                    src.write_text(json.dumps(data))
                    assert_runner_rejects(cmd, env, target, data["file"]["path"])

                with self.subTest(block=block, field="deck"):
                    data = json.loads(committed)
                    data["deck"] = "/other/pdk/sky130A_mr.drc"
                    src.write_text(json.dumps(data))
                    assert_runner_rejects(cmd, env, target, data["deck"])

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
            layout_dir, mr_runner, glitch_runner, env = setup_runner_workspace(root)

            marker = root / "scrub-calls.jsonl"
            (layout_dir / SCRUB_SCRIPT.name).write_text(
                "import json, sys\n"
                f"with open({str(marker)!r}, 'a', encoding='utf-8') as f:\n"
                f"    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
            )

            pdk = root / "pdk"
            deck_abs, mr_env = stage_mr_deck(
                pdk, "$PDK_ROOT/sky130A/libs.tech/klayout/drc/sky130A_mr.drc"
            )
            src = root / "dummy.json"
            src.write_text("{}\n")
            env.update(mr_env, STUB_REPORT_SRC=str(src), STUB_DRC_RC="0")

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
            # The glitch_filter entry point delegates to the shared MR runner,
            # so both normalise the deck the same way.
            for call in calls:
                self.assertIn("--deck", call)
                self.assertIn(str(deck_abs), call)
                self.assertIn("--pdk-root", call)
                self.assertIn(str(pdk), call)

    def test_klt_interpreter_helper_resolves_klt_python_or_falls_back(self):
        """One lookup behind KLAYOUT_DB_PY: klt's own interpreter when its
        launcher names one, python3 when its ``#!`` names none, and no klt on
        PATH aborts the sourcing script at the lookup."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            layout_dir, _, _, env = setup_runner_workspace(root)
            probe = [
                "bash", "-euo", "pipefail", "-c",
                'source "$1"; printf "%s" "$KLAYOUT_DB_PY"', "bash",
                str(layout_dir / KLT_PY_HELPER.name),
            ]

            direct = subprocess.run(probe, env=env, capture_output=True, text=True)
            self.assertEqual(direct.returncode, 0, direct.stderr)
            self.assertEqual(direct.stdout, sys.executable)

            write_stub_klt(root / "klt", shebang="#!/usr/bin/env python3")
            env_shebang = subprocess.run(probe, env=env, capture_output=True, text=True)
            self.assertEqual(env_shebang.returncode, 0, env_shebang.stderr)
            self.assertEqual(env_shebang.stdout, "python3")

            missing = subprocess.run(
                probe, env=dict(env, PATH=env_without_klt()["PATH"]), capture_output=True, text=True
            )
            self.assertEqual(missing.returncode, 1, missing.stderr)
            self.assertEqual(missing.stdout, "")

    def test_runner_falls_back_to_python3_under_an_env_shebang_klt(self):
        """A klt launcher installed by uvx or pipx starts with
        ``#!/usr/bin/env python3``, which names no interpreter path: the runner
        then runs its klayout.db steps under python3 from PATH."""
        with executable_tmpdir() as tmp:
            root = Path(tmp)
            layout_dir, mr_runner, _, env = setup_runner_workspace(root)
            write_stub_klt(root / "klt", shebang="#!/usr/bin/env python3")
            # python3 first on PATH: a shim that logs every invocation before
            # running the real interpreter.
            log = root / "python3-calls.log"
            shim = root / "python3"
            shim.write_text(
                "#!/bin/sh\n"
                f'echo "$*" >> {shlex.quote(str(log))}\n'
                f'exec {shlex.quote(sys.executable)} "$@"\n'
            )
            shim.chmod(0o755)

            pdk = root / "pdk"
            committed, data, _, mr_env = unscrubbed_committed_report("comparator", pdk)
            src = root / "comparator_raw.json"
            src.write_text(json.dumps(data, indent=2) + "\n")
            res = subprocess.run(
                ["bash", mr_runner, "comparator"],
                check=False,
                env=dict(env, **mr_env, STUB_REPORT_SRC=str(src)),
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 4, res.stderr)
            self.assertEqual(
                (layout_dir / "comparator" / "drc.native.report.json").read_bytes(),
                committed,
            )
            self.assertIn(f"{layout_dir / SCRUB_SCRIPT.name} --deck", log.read_text())

    def test_layout_scripts_abort_at_the_klt_lookup_without_klt(self):
        """No klt on PATH: every script that resolves klt's interpreter exits 1
        at the lookup, before it reads a stream or touches a report."""
        env = env_without_klt()
        # A scratch copy: a lookup that stopped aborting would let a build
        # script redirect into its own reports, which must not be the
        # repository's.
        with tempfile.TemporaryDirectory() as tmp:
            layout = Path(tmp) / "layout"
            shutil.copytree(ROOT / "layout", layout)
            before = tree_state(layout)
            for script, args in (
                ("drc-native-mr.sh", ["comparator"]),
                ("threshold_ref/build.sh", []),
                ("glitch_filter/build.sh", []),
                ("detector_top/build.sh", []),
            ):
                with self.subTest(script=script):
                    res = subprocess.run(
                        ["bash", str(layout / script), *args],
                        check=False,
                        env=env,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(res.returncode, 1, res.stderr)
            self.assertEqual(tree_state(layout), before)


if __name__ == "__main__":
    unittest.main()

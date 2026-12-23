#!/usr/bin/env python3
"""Exercise the block refiners and the port-label rewrite they share.

PDK-free: needs an interpreter that carries ``klayout.db`` (klt's own
Python, or the pinned ``klt`` install in CI). For ``detector_top`` and
``glitch_filter`` it writes synthetic streams (every port, the router's
internal labels, a labelled child cell, labels spread over three layers)
and runs ``refine.py`` the way ``build.sh`` does:

* all ports present: exit 0, the documented summary line, a top-level
  label set that is exactly the port list, the child label and the
  geometry preserved, zero stream timestamps, and the same bytes on a
  second run;
* the first port twice (on its own layer, and on another layer):
  ``detector_top`` rejects the duplicate and writes nothing;
  ``glitch_filter`` keeps both labels and counts two renames;
* two different detector ports duplicated: the diagnostic names the
  first port encountered twice;
* the last port missing: both reject with their missing-port diagnostic
  and write nothing;
* a missing via3 cut at the glitch_filter escape pad: the refiner rejects
  the incomplete ladder and writes nothing.

It then reads the two committed streams of record and requires each top
cell's label set to be exactly its port list, which the rewrite maps to
itself in place. Exit 0 = pass.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import klayout.db as db

LAYOUT = Path(__file__).resolve().parent

sys.path.insert(0, str(LAYOUT))
import port_labels  # noqa: E402

#: the routers label ports on several layers; the synthetic labels are spread over these
LABEL_LAYERS = [(67, 5), (68, 5), (69, 5)]
CHILD, CORE, PLATE = "pin_child", "c1_0__core", (70, 20)
BLOCKS = {
    "detector_top": {
        "dir": LAYOUT / "detector_top",
        "committed": LAYOUT / "detector_top.gds",
        "internal": ["vth", "flag", "flag_f"],
        "summary": "refine: kept port labels {kept}; "
        "dropped {n} router net label(s) ({dropped}) -> {dst}",
    },
    "glitch_filter": {
        "dir": LAYOUT / "glitch_filter",
        "committed": LAYOUT / "glitch_filter" / "glitch_filter.gds",
        "internal": ["RC", "RCB"],
        "summary": "refine: extended met3 bottom plate by 0.245 um; "
        "lifted C0_TOP via ladder by 0.5 um; renamed {renamed}; "
        "dropped {n} internal-node label(s) -> {dst}",
    },
}


def load_refiner(block: str):
    script = BLOCKS[block]["dir"] / "refine.py"
    spec = importlib.util.spec_from_file_location(f"refine_{block}", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_options() -> db.SaveLayoutOptions:
    options = db.SaveLayoutOptions()
    options.gds2_write_timestamps = False
    options.write_context_info = False
    return options


def texts_for(module, block: str, case: str) -> list[tuple[str, int]]:
    """(string, LABEL_LAYERS index) of the top cell's labels for a case."""
    ports, internal = list(module.PORTS), BLOCKS[block]["internal"]
    if case == "multiple_duplicates":
        return [(name, 0) for name in ("vmon", "s0", "s0", "vmon", *ports[2:])]
    texts = [(name, i % len(LABEL_LAYERS)) for i, name in enumerate(ports + internal)]
    if case == "duplicate_same_layer":
        texts.append((ports[0], texts[0][1]))
    elif case == "duplicate_other_layer":
        texts.append((ports[0], 1))
    elif case == "missing":
        texts.pop(len(ports) - 1)
    return texts


def traversal_order(texts: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """``texts`` in the order the rewrite visits them: layer by layer."""
    return sorted(texts, key=lambda text: text[1])


def write_input(path: Path, cell: str, texts: list[tuple[str, int]], *, missing_via3: bool) -> None:
    """Write a stream whose top cell carries ``texts``, two boxes and a labelled child cell."""
    layout = db.Layout()
    layout.dbu = 0.001
    for layer in LABEL_LAYERS:
        layout.layer(*layer)
    top = layout.create_cell(cell)
    child = layout.create_cell(CHILD)
    child.shapes(layout.layer(67, 5)).insert(db.Text("inside", db.Trans(500, 500)))
    top.insert(db.CellInstArray(child.cell_index(), db.Trans()))
    top.shapes(layout.layer(68, 20)).insert(db.Box(0, 0, 20000, 20000))
    top.shapes(layout.layer(*LABEL_LAYERS[1])).insert(db.Box(0, 10000, 5000, 10500))
    if cell == "glitch_filter":
        core = layout.create_cell(CORE)
        core.shapes(layout.layer(*PLATE)).insert(db.Box(0, 0, 10000, 10000))
        core.shapes(layout.layer(89, 44)).insert(db.Box(500, 500, 9500, 9500))
        met4 = layout.layer(71, 20)
        core.shapes(met4).insert(db.Box(4790, 5210, 5210, 10500))  # escape stub
        core.shapes(met4).insert(db.Box(4790, 10500, 5210, 10920))  # escape pad
        for layer in ((67, 20), PLATE, (71, 20)):
            top.shapes(layout.layer(*layer)).insert(db.Box(4755, 10465, 5245, 10955))
        if not missing_via3:
            top.shapes(layout.layer(70, 44)).insert(db.Box(4900, 10610, 5100, 10810))
        top.insert(db.CellInstArray(core.cell_index(), db.Trans()))
    for i, (string, layer) in enumerate(texts):
        text = db.Text(string, db.Trans(1000 * (i + 1), 15000))
        top.shapes(layout.layer(*LABEL_LAYERS[layer])).insert(text)
    layout.write(str(path), write_options())


def read_labels(layout: db.Layout, cell: str) -> list[tuple]:
    """(layer, string, x, y) of every text shape the cell itself carries, sorted."""
    top = layout.cell(cell)
    found = []
    for index in layout.layer_indexes():
        info = layout.get_info(index)
        for shape in top.shapes(index).each():
            if shape.is_text():
                text = shape.text
                found.append(((info.layer, info.datatype), text.string, text.x, text.y))
    return sorted(found)


def boxes(layout: db.Layout, cell: str, layer: tuple[int, int]) -> list[db.Box]:
    shapes = layout.cell(cell).shapes(layout.layer(*layer))
    return [s.box for s in shapes.each() if s.is_box()]


def expected_summary(module, block: str) -> str:
    ports = module.PORTS
    walked = traversal_order(texts_for(module, block, "valid"))
    dropped = [name for name, _ in walked if name not in ports]
    return BLOCKS[block]["summary"].format(
        kept=", ".join(sorted(ports)),
        renamed=", ".join(f"{k}->{ports[k]}" for k in sorted(ports)),
        n=len(dropped),
        dropped=", ".join(dropped),
        dst="out.gds",
    )


def main() -> int:
    failures: list[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    refiners = {block: load_refiner(block) for block in BLOCKS}

    with tempfile.TemporaryDirectory(prefix="test-refine-") as tmp:
        work = Path(tmp)

        def run(block: str, case: str) -> subprocess.CompletedProcess:
            """Write the case's stream and run refine.py on it the way build.sh does."""
            case_dir = work / f"{block}-{case}"
            case_dir.mkdir(exist_ok=True)
            module = refiners[block]
            write_input(
                case_dir / "in.generated.gds",
                module.CELL,
                texts_for(module, block, case),
                missing_via3=(case == "missing_via3"),
            )
            script = str(BLOCKS[block]["dir"] / "refine.py")
            return subprocess.run(
                [sys.executable, script, "in.generated.gds", "out.gds"],
                cwd=case_dir,
                capture_output=True,
                text=True,
                check=False,
            )

        def output(block: str, case: str) -> Path:
            return work / f"{block}-{case}" / "out.gds"

        def in_process(block: str, case: str) -> tuple[dict, bytes]:
            """refine() called directly on the case's input: its summary and output bytes."""
            src = output(block, case).with_name("in.generated.gds")
            dst = output(block, case).with_name("inprocess.gds")
            return refiners[block].refine(str(src), str(dst)), dst.read_bytes()

        for block, module in refiners.items():
            ports, cell = module.PORTS, module.CELL
            first, last = next(iter(ports)), list(ports)[-1]
            dropped = [
                name
                for name, _ in traversal_order(texts_for(module, block, "valid"))
                if name not in ports
            ]

            proc = run(block, "valid")
            dst = output(block, "valid")
            check(
                (proc.returncode, proc.stderr) == (0, ""),
                f"{block} valid: exit {proc.returncode}, stderr {proc.stderr!r}",
            )
            check(
                proc.stdout == expected_summary(module, block) + "\n",
                f"{block} valid: summary {proc.stdout!r}",
            )
            data = dst.read_bytes()
            layout = db.Layout()
            layout.read(str(dst))
            tops = [c.name for c in layout.top_cells()]
            labels = read_labels(layout, cell)
            want = sorted(
                (LABEL_LAYERS[layer], ports[name], 1000 * (i + 1), 15000)
                for i, (name, layer) in enumerate(texts_for(module, block, "valid"))
                if name in ports
            )
            check(tops == [cell], f"{block} valid: top cells {tops}")
            check(labels == want, f"{block} valid: top-level labels {labels}")
            check(
                read_labels(layout, CHILD) == [((67, 5), "inside", 500, 500)],
                f"{block} valid: child label not preserved",
            )
            check(
                boxes(layout, cell, (68, 20)) == [db.Box(0, 0, 20000, 20000)],
                f"{block} valid: met1 box moved",
            )
            check(
                boxes(layout, cell, LABEL_LAYERS[1]) == [db.Box(0, 10000, 5000, 10500)],
                f"{block} valid: box among the labels moved",
            )
            check(
                data[6:34] == b"\x00\x1c\x01\x02" + bytes(24),
                f"{block} valid: the stream carries timestamps",
            )
            dst.write_bytes(b"existing output must be replaced")
            repeat = run(block, "valid")
            check(
                repeat.returncode == 0,
                f"{block} second run: exit {repeat.returncode}, stderr {repeat.stderr!r}",
            )
            check(dst.is_file() and dst.read_bytes() == data, f"{block} second run: output differs")
            with patch.object(
                port_labels, "rewrite_port_labels", wraps=port_labels.rewrite_port_labels
            ) as rewrite:
                summary, again = in_process(block, "valid")
            check(
                rewrite.call_count == 1,
                f"{block}: expected one shared rewrite, got {rewrite.call_count}",
            )
            if block == "detector_top":
                want_summary = {"kept": {n: 1 for n in ports}, "dropped": dropped}
            else:
                want_summary = {"renamed": {n: 1 for n in ports}, "dropped": len(dropped)}
                check(
                    boxes(layout, CORE, PLATE) == [db.Box(-245, 0, 10000, 10000)],
                    f"{block} valid: bottom plate not extended",
                )
                check(
                    boxes(layout, cell, (70, 44)) == [db.Box(4900, 11110, 5100, 11310)],
                    f"{block} valid: via3 cut did not follow the lifted pad",
                )
                missing_cut = run(block, "missing_via3")
                check(
                    missing_cut.returncode == 1 and "70/44" in missing_cut.stderr
                    and not output(block, "missing_via3").exists(),
                    f"{block} missing via3: exit {missing_cut.returncode}, stderr {missing_cut.stderr!r}",
                )
            check(summary == want_summary, f"{block} valid: in-process summary {summary!r}")
            check(again == data, f"{block} valid: in-process run differs from the command line")

            duplicate_cases = {"duplicate_same_layer": first, "duplicate_other_layer": first}
            if block == "detector_top":
                duplicate_cases["multiple_duplicates"] = "s0"
            for case, repeated in duplicate_cases.items():
                proc = run(block, case)
                dst = output(block, case)
                if block == "detector_top":
                    check(
                        proc.returncode == 1 and not dst.exists(),
                        f"{block} {case}: exit {proc.returncode}, output written: {dst.exists()}",
                    )
                    check(
                        proc.stderr == f"top cell carries more than one '{repeated}' label\n",
                        f"{block} {case}: stderr {proc.stderr!r}",
                    )
                    check(proc.stdout == "", f"{block} {case}: stdout {proc.stdout!r}")
                    continue
                check(
                    (proc.returncode, proc.stderr) == (0, ""),
                    f"{block} {case}: exit {proc.returncode}, stderr {proc.stderr!r}",
                )
                check(
                    proc.stdout == expected_summary(module, block) + "\n",
                    f"{block} {case}: summary {proc.stdout!r}",
                )
                layout = db.Layout()
                layout.read(str(dst))
                labels = read_labels(layout, cell)
                check(
                    sum(label[1] == ports[first] for label in labels) == 2
                    and len(labels) == len(ports) + 1,
                    f"{block} {case}: labels {labels}",
                )
                summary, _ = in_process(block, case)
                counts = {n: 1 for n in ports}
                counts[first] = 2
                check(
                    summary == {"renamed": counts, "dropped": len(dropped)},
                    f"{block} {case}: in-process summary {summary!r}",
                )

            proc = run(block, "missing")
            dst = output(block, "missing")
            check(
                proc.returncode == 1 and not dst.exists(),
                f"{block} missing: exit {proc.returncode}, output written: {dst.exists()}",
            )
            check(
                proc.stderr == f"no top-level label found for port(s) {[last]!r}\n",
                f"{block} missing: stderr {proc.stderr!r}",
            )
            check(proc.stdout == "", f"{block} missing: stdout {proc.stdout!r}")

            layout = db.Layout()
            layout.read(str(BLOCKS[block]["committed"]))
            tops = [c.name for c in layout.top_cells()]
            before = read_labels(layout, cell)
            counts, removed, _ = port_labels.rewrite_port_labels(
                layout, layout.cell(cell), {n: n for n in ports.values()}
            )
            check(tops == [cell], f"{block} committed: top cells {tops}")
            check(
                counts == {n: 1 for n in ports.values()} and not removed,
                f"{block} committed: labels {counts!r}, dropped {removed!r}",
            )
            check(
                read_labels(layout, cell) == before,
                f"{block} committed: the rewrite moved a label",
            )

    if failures:
        print("FAIL:\n  " + "\n  ".join(failures))
        return 1
    print(
        "refiners OK: detector_top and glitch_filter reduce their labels to the port list; "
        "duplicate and missing labels behave as documented; "
        "the committed streams carry exactly their ports"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

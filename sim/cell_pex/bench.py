"""Measure comparator envelope delay and glitch-filter pulse rejection for klt pex."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SIM = HERE.parent
ROOT = SIM.parent
sys.path.insert(0, str(SIM / "lib"))
import pvt_screen as pvt

TT = pvt.REF_POINT
FILTER_CORNERS = [TT, ("fs", 125, 2.97)]
LEVELS = json.loads((SIM / "lib/levels.json").read_text())
TAPS = {lv["label"]: lv["v"] for lv in (LEVELS["levels"][0], LEVELS["levels"][-1])}
PINS = {"comparator": "vmon vth vdd33 gnd flag", "glitch_filter": "flag_in vdd33 gnd flag_f"}
ENGINE = json.loads((SIM / "toolchain.json").read_text())["ngspice"]
KLT = os.environ.get("KLT", "klt")


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def corner_id(point):
    p, t, v = point
    return f"{p}/{v:.3f}V/{t}C"


def schematic(cell):
    return ROOT / "design" / (cell + ".spice")


def gds(cell):
    return ROOT / "layout" / cell / (cell + ".gds")


def resistor_library():
    return Path(os.environ["MODEL_LIBRARY"]).parent / "rescap/sky130_fd_pr__model__res.model.spice"


def pinned_models():
    pin = read(Path(os.environ["PDK_PIN"]))
    library = Path(os.environ["MODEL_LIBRARY"])
    check(pin["pdk"] == "sky130" and pin["variant"] == "sky130A" and
          pin["sources_line"] == "open_pdks " + pin["open_pdks_commit"] and
          digest(library) == pin["models_lib_sha256"], "missing or mismatched sky130A pin")
    return {"pdk_sources": pin["sources_line"],
            "pdk_stamp_sha256": hashlib.sha256(pin["sources_line"].encode()).hexdigest(),
            "models_lib_sha256": pin["models_lib_sha256"],
            "ngspice": ENGINE}


def comparator_deck(tap):
    vth = TAPS[tap]
    text = f"""* Comparator delay at tap {vth} V, row 6 behavioural-envelope stimulus
.include "comparator.spice"
Vdd vdd33 0 3.3
Vth vth 0 {vth}
Vrail rail 0 pulse({LEVELS['nominal_v']} {vth - 0.1:.3f} 100n 1n 1n 60n 1u)
Rrail rail 0 1k
Xdut rail vth vdd33 0 flag comparator
Cl flag 0 5f
Bhalf sense 0 v=v(flag)-v(vdd33)/2
"""
    return text, "0.01n 161n", [pvt.meas("cross", "WHEN v(sense)=0 RISE=1 TD=100n", "s"),
                                 pvt.meas("idle", "FIND v(sense) AT=99n"),
                                 pvt.meas("asserted", "FIND v(sense) AT=160n")]


def prepare_request(work, cell, netlist, tap, point):
    """Stage an isolated bench with its DUT so relative includes also work off-host."""
    grid = point is None
    check(not grid or cell == "comparator" and netlist == schematic(cell), "invalid grid DUT")
    p, t, v = point or TT
    if cell == "comparator":
        deck, tran, cards = comparator_deck(tap)
    else:
        deck, tran, cards = pvt.deck("filter", "pulse", v)
    work.mkdir(parents=True)
    shutil.copyfile(netlist, work / (cell + ".spice"))
    (work / "bench.spice").write_text(deck)
    req = pvt.request("bench", tran, cards, pvt.PROCS if grid else [p], pvt.TEMPS if grid else [t], v)
    req["corners"]["supply_v"]["Vdd"] = pvt.SUPPLIES if grid else [v]
    if grid:
        # 45 comparator transients fit a single default fleet job.
        req["options"]["timeout_s"] = 75
        req["options"]["require_pdk_match"] = True
        req["models"]["pdk_expect"] = {"stamp_sha256": pinned_models()["pdk_stamp_sha256"]}
    else:
        del req["batch"]
        req["options"]["threads_per_worker"] = int(os.environ["SIM_NGSPICE_THREADS"])
    write(work / "request.json", req)
    return cards


def run_sim(work, cell, netlist, tap, point=None):
    """One isolated local PVT point, or the complete schematic box on the batch fleet."""
    cards = prepare_request(work, cell, netlist, tap, point)
    grid = point is None
    pin = pinned_models()
    backend = "batch" if grid else "local"
    args = [KLT, "sim", "request.json", "--backend", backend, "-o", "out", "--format", "json"]
    if grid:
        args += ["--wait-for-capacity", "600"]
    with (work / "report.json").open("w") as out:
        subprocess.run(args, cwd=work, stdout=out, check=True)
    report = read(work / "report.json")
    env = report["environment"]
    check(report["status"] == "pass" and env["backend"]["resolved"] == backend, "simulation incomplete")
    check(env["models_lib_sha256"] == pin["models_lib_sha256"] and env["engine_version"] == ENGINE,
          "wrong model library or executing ngspice version")
    inputs = {digest(netlist), digest(work / "bench.spice")}
    check(inputs <= {e["sha256"] for e in env["netlist_closure"]}, "netlist closure mismatch")
    jobs, coverage = batch_receipts(env, pin, inputs) if grid else ([], None)
    expected = pvt.POINTS if grid else [point]
    return measurements(report["corners"], cards, cell, tap, expected, coverage), jobs


def batch_receipts(env, pin, inputs):
    workers, coverage, problems = pvt.verified_jobs(env, pin)
    check(workers and not problems, f"unverified fleet receipts: {problems}")
    jobs = []
    for job, binary in workers:
        pdk = job["worker_environment"]["pdk"]
        check(pdk["variant"] == "sky130A" and pdk["stamp_sha256"] == pin["pdk_stamp_sha256"]
              and pdk["stamp_text"].splitlines()[0] == pin["pdk_sources"],
              "worker PDK source revision mismatch")
        check(inputs <= {e["sha256"] for e in job["runner_netlist_closure"]}, "worker netlist closure mismatch")
        check(job["runner_klt_version"], "missing worker klt version")
        jobs.append({"job_id": job["job_id"], "ngspice_sha256": binary,
                     "klt": job["runner_klt_version"], "pdk_stamp": pdk["stamp_sha256"],
                     "models_lib_sha256": job["runner_models_lib_sha256"]})
    return jobs, coverage


def measurements(corners, cards, cell, tap, expected, coverage):
    results = {}
    for corner in corners:
        key = (corner["process"], corner["temperature_c"], corner["supply_v"]["Vdd"])
        check(key not in results and corner["status"] == "pass", f"duplicate or failed corner {key}")
        check(coverage is None or coverage.get(corner["corner_id"], "missing") is None,
              f"missing worker receipt for {key}")
        vals = {m["name"]: m["value"] for m in corner["measurements"] if m["status"] == "pass"}
        check(len(vals) == len(corner["measurements"]) and vals.keys() == {m["name"] for m in cards}
              and all(map(finite, vals.values())),
            f"missing, failed or nonfinite measurement at {key}")
        if cell == "comparator":
            check(vals["idle"] < 0 < vals["asserted"] and 100e-9 <= vals["cross"] < 161e-9,
                  f"no valid rising flag at {key}")
            results[key] = {f"delay_{tap}_ns": vals["cross"] * 1e9 - 101}
        else:
            v = key[2]
            low = [w for i, w in enumerate(pvt.WIDTHS) if vals[f"pk{i}"] < v / 2]
            high = [w for i, w in enumerate(pvt.WIDTHS) if vals[f"pk{i}"] >= v / 2]
            check(low and high and math.isclose(min(high) - max(low), 0.01, abs_tol=1e-10),
                  f"no monotonic 0.01 ns reject/pass bracket at {key}")
            results[key] = {"rejected_ns": max(low), "passed_ns": min(high)}
    check(results.keys() == set(expected), "incomplete PVT point set")
    return results


def run_screen(work):
    stamp = {"label": "SIMULATED", "testbench": "sim/cell_pex/bench.py comparator_deck",
             "klt": subprocess.check_output([KLT, "--version"], text=True).strip(),
             **pinned_models(), "schematic_sha256": digest(schematic("comparator")),
             "taps": {}}
    for tap in TAPS:
        values, jobs = run_sim(work / tap, "comparator", schematic("comparator"), tap)
        stamp["taps"][tap] = {"jobs": jobs, "deck_sha256": digest(work / tap / "bench.spice"),
                              "report_sha256": digest(work / tap / "report.json"), "delay_ns": {
            corner_id(pt): measures[f"delay_{tap}_ns"] for pt, measures in values.items()}}
    write(work / "screen.json", stamp)


def comparisons(mode, screen=None):
    if mode == "filter":
        return [("pulse", pt) for pt in FILTER_CORNERS]
    cases = [(tap, TT) for tap in TAPS]
    if mode == "comparator":
        record = read(screen)
        pin = pinned_models()
        check(record["schematic_sha256"] == digest(schematic("comparator")) and
              all(record[k] == v for k, v in pin.items()), "screen provenance mismatch")
        for tap in TAPS:
            data = record["taps"][tap]
            deck_hash = hashlib.sha256(comparator_deck(tap)[0].encode()).hexdigest()
            check(data["deck_sha256"] == deck_hash, f"screen stimulus mismatch for {tap}")
            delays = data["delay_ns"]
            check(data["jobs"] and all(job["job_id"] and job["klt"] and
                                       re.fullmatch(r"[a-f0-9]{64}", job["ngspice_sha256"]) and
                                       job["pdk_stamp"] == pin["pdk_stamp_sha256"] and
                                       job["models_lib_sha256"] == pin["models_lib_sha256"]
                                       for job in data["jobs"]), "missing or unpinned fleet receipt")
            check(delays.keys() == {corner_id(pt) for pt in pvt.POINTS} and
                  all(map(finite, delays.values())), f"incomplete {tap} screen")
            worst = max(delays.values())
            cases.extend((tap, pt) for pt in pvt.POINTS
                         if delays[corner_id(pt)] == worst and pt != TT)
    return cases


def measure(cell, cases, netlist):
    header = re.findall(rf"^\.subckt\s+{cell}\s+([^\n]+)", netlist.read_text(), re.I | re.M)
    check([row.lower().split() for row in header] == [PINS[cell].split()], "DUT pin order mismatch")
    corners = {}
    for i, (tap, raw_point) in enumerate(cases):
        point = tuple(raw_point)
        work = Path(os.environ["KLT_PEX_ARTIFACTS_DIR"]) / f"run-{i}"
        values, _ = run_sim(work, cell, netlist, tap, point)
        corners.setdefault(corner_id(point), []).extend(
            {"name": key, "value": val, "status": "pass"} for key, val in values[point].items())
    print(json.dumps({"corners": [{"corner_id": key, "measurements": values}
                                  for key, values in corners.items()]}))


def latency_reference():
    """Match the row 6 baseline to the detector netlist in this checkout."""
    top_hash = digest(schematic("detector_top"))
    for path in sorted((SIM / "tb_latency/records").glob("*-tb_latency-tt*.txt"), reverse=True):
        lines = path.read_text().splitlines()
        if f"netlist_sha256: {top_hash}  design/detector_top.spice" in lines:
            for line in lines:
                m = re.fullmatch(r"worst envelope-rail latency over 4 levels x 3 starts = (\S+) ns", line)
                if m and finite(float(m[1])):
                    return {"record": str(path.relative_to(ROOT)), "record_sha256": digest(path),
                            "detector_top_sha256": top_hash, "worst_ns": float(m[1])}
    raise ValueError("no matching tt tb_latency envelope record for the current detector_top")


def comparison_table(record):
    """Use row 7 bracket upper ends and the row 6 whole-chain slack."""
    baseline = record.get("row6_reference")
    rows = ["| Corner (process/supply/temperature) | Measure | Schematic ns | Extracted ns | Δ ns | Δ % | Margin left, ns |",
            "|---|---|---:|---:|---:|---:|---|"]
    for row in record["delta"]:
        measure = row["measurement"]
        ref, ext = row["schematic_value"], row["extracted_value"]
        change = ext - ref
        if baseline:
            key = next(tap for tap in TAPS if measure == f"delay_{tap}_ns")
            label = f"Delay at {TAPS[key]:.3f} V"
            slack = [limit - baseline["worst_ns"] - change for limit in (5, 20)]
            margin = f"{slack[0]:.3f} target, {slack[1]:.3f} fallback"
        else:
            label = "Widest rejected" if measure == "rejected_ns" else "Narrowest passed"
            margin = "See upper end" if measure == "rejected_ns" else ", ".join(
                f"{width - ext:.2f} {tier}" for width, tier in [(2, "stretch"), (10, "target"), (50, "fallback")])
        rows.append(f"| {row['corner_id']} | {label} | {ref:.3f} | {ext:.3f} | {change:+.3f} | "
                    f"{row['delta_pct']:+.2f} | {margin} |")
    return "\n".join(rows)


def run_pex(mode, work, screen=None, variants=()):
    cell = "glitch_filter" if mode == "filter" else "comparator"
    cases = comparisons(mode, screen)
    # Let klt flatten the PDK's fixed-width wrapper down to the same leaf called
    # by the extractor. The comparison then retains klt's model mismatch checks.
    wrapper = "sky130_fd_pr__res_xhigh_po_1p41"
    blocks = re.findall(rf"^\.subckt {wrapper}\b.*?^\.ends {wrapper}$", resistor_library().read_text(), re.M | re.S)
    check(len(blocks) == 1, "PDK resistor wrapper not found")
    reference = work / "schematic-with-wrapper.spice"
    reference.write_text(schematic(cell).read_text() + "\n" + blocks[0] + "\n")
    command = shlex.join([sys.executable, "-I", str(HERE / "bench.py"), "measure", cell, json.dumps(cases)])
    args = [KLT, "pex", str(gds(cell)), "--deck", "sky130", "--pdk", os.environ["PDK"], "--top", cell,
            "--top-cell-pins", "--pins", ",".join(PINS[cell].split()), "--critical-net-all",
            "--reference-netlist", str(reference), "--flatten-schematic", "--device-only-leg",
            "--measure-command", command, "--backend", "local", "--outdir", str(work / "pex"),
            "-o", str(work / "extracted.spice"), "--format", "json"]
    for variant in variants:
        args += ["--parasitic-variant", variant]
    with (work / "pex.json").open("w") as out:
        subprocess.run(args, cwd=work, stdout=out, check=True)
    record_pex(work, mode, cases, cell, screen)


def record_pex(work, mode, cases, cell, screen):
    layout = gds(cell)
    reference = work / "schematic-with-wrapper.spice"
    report = read(work / "pex.json")
    check(report["status"] == "pass" and report["provenance"]["input"]["content_hash"] == "sha256:" + digest(layout)
          and report["reference_netlist_sha256"] == "sha256:" + digest(reference)
          and report["extraction"]["netlist_sha256"] == digest(work / "extracted.spice"), "PEX provenance mismatch")
    expected = {(corner_id(pt), name) for tap, pt in cases for name in
                (["rejected_ns", "passed_ns"] if mode == "filter" else [f"delay_{tap}_ns"])}
    check({(row["corner_id"], row["spec_row"]) for row in report["delta"]} == expected and
          len(expected) == len(report["delta"]) and
          all(row["status"] == row["device_only_status"] == "pass" and all(finite(row[k]) for k in
              ["schematic_value", "extracted_value", "device_only_value"]) for row in report["delta"]),
          "incomplete PEX comparison")
    record = {"label": "SIMULATED", "testbench": f"sim/cell_pex/run.sh {mode}", **pinned_models(),
              "layout": str(layout.relative_to(ROOT)), "schematic": str(schematic(cell).relative_to(ROOT)),
              "schematic_sha256": digest(schematic(cell)), "pdk_wrapper_file_sha256": digest(resistor_library()),
              "reference_netlist_sha256": report["reference_netlist_sha256"], "provenance": report["provenance"],
              "body_bias": report["body_bias"], "extraction_sha256": report["extraction"]["netlist_sha256"],
              "flattened_schematic_sha256": report["schematic_flatten"]["netlist_sha256"],
              "device_only_sha256": digest(work / "extracted.device-only.spice"),
              "instance_params_not_carried": report["instance_params_not_carried"],
              "model_mismatch": report["model_mismatch"], "delta": report["delta"]}
    if "parasitic_variant" in report["extraction"]:
        record["parasitic_variant"] = report["extraction"]["parasitic_variant"]
    if screen:
        record["screen_sha256"] = digest(screen)
    if cell == "comparator":
        record["row6_reference"] = latency_reference()
    write(work / "comparison.json", record)
    table = comparison_table(record)
    if record.get("parasitic_variant"):
        table = "Attribution diagnostic with " + ", ".join(record["parasitic_variant"]) + ".\n\n" + table
    (work / "table.md").write_text(f"SIMULATED with {record['testbench']}, ngspice {ENGINE}, "
                                   f"klt {report['provenance']['klt_version']}.\n\n{table}\n")


def main():
    if sys.argv[1:2] == ["measure"]:  # klt pex callback
        _, _, cell, cases, netlist = sys.argv
        measure(cell, json.loads(cases), Path(netlist))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["screen", "nominal", "filter", "comparator"])
    parser.add_argument("output", type=Path, help="new run directory")
    parser.add_argument("screen", type=Path, nargs="?", help="screen.json from the verified batch run")
    parser.add_argument("--parasitic-variant", action="append", default=[], help="klt PEX attribution diagnostic")
    args = parser.parse_args()
    if (args.mode == "comparator") != (args.screen is not None):
        parser.error("the comparator comparison requires a screen.json argument")
    if args.mode == "screen" and args.parasitic_variant:
        parser.error("the schematic screen has no extracted parasitics")
    pinned_models()
    work = args.output.resolve()
    work.mkdir(parents=True, exist_ok=False)
    if args.mode == "screen":
        run_screen(work)
    else:
        run_pex(args.mode, work, args.screen, args.parasitic_variant)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"cell_pex: FAIL: {error}")

#!/usr/bin/env python3
"""DR-008 batch-fleet shards. Each bench writes its own record, including on a miss."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SUPPLIES = ("2.97", "3.3", "3.63")
TYPICAL = [("tt", t, v) for t in ("-40", "27", "125") for v in SUPPLIES]
GRID = TYPICAL + [("ss", "125", v) for v in SUPPLIES] + [
    (p, "125", "3.63") for p in ("ff", "sf", "fs")]


def recovery():
    # Hold long enough for falling-edge charge to stop masking the recovery transient.
    for hold in ("100", "1000", "5000"):
        for proc, temp, supply, sag, rail in (
            ("tt", "27", "3.3", "0.33", "1.764"),
            ("ff", "125", "3.3", "0.33", "1.764"),
            ("tt", "27", "3.63", "0.33", "1.764"),
            ("tt", "27", "3.60", "0.60", "1.770"),
            ("tt", "27", "3.63", "0.66", "1.764"),
        ):
            yield proc, temp, supply, sag, rail, hold
        for proc in ("ff", "fs", "fs_hh"):
            yield proc, "125", "3.63", "0.33", "1.764", hold
        for proc in ("ff", "fs", "ss", "sf", "ff_ll", "fs_hh"):
            yield proc, "125", "3.63", "0.66", "1.764", hold
    for hold in ("100", "1000"):
        yield "tt", "27", "3.3", "0.30", "1.780", hold
    for proc, temp in (("ss", "-40"), ("ss", "125"), ("sf", "125")):
        yield proc, temp, "3.3", "0.33", "1.764", "5000"


def points(group):
    if group == "recovery":
        for p, t, v, sag, rail, hold in recovery():
            yield "sim/tb_supply_headroom/run_recovery.sh", dict(
                PROC=p, TEMP_C=t, VSUP=v, SAG=sag, RAIL_V=rail, HOLD_NS=hold)
        yield "verification/flag_logic/run.sh", {}
    elif group == "static":
        for p, t, v in GRID:
            for bench in ("tb_threshold_accuracy", "tb_iq"):
                yield f"sim/{bench}/run.sh", dict(PROC=p, TEMP_C=t, VSUP=v)
            if (p, t) in (("tt", "27"), ("ss", "125")):
                yield "sim/tb_latency/run.sh", dict(PROC=p, TEMP_C=t, VSUP=v)
    elif group == "timing":
        for p, t, v in GRID:
            yield "sim/tb_false_flag/run.sh", dict(PROC=p, TEMP_C=t, VSUP=v)
        for p, t, v in TYPICAL + [("ss", "125", "3.3"), ("ss", "-40", "2.97")]:
            yield "sim/tb_ref_droop/run_loaded.sh", dict(PROC=p, TEMP_C=t, VSUP=v)
        for bench in ("tb_supply_headroom", "tb_min_width", "tb_filter", "tb_flag_logic", "tb_threshold_select"):
            yield f"sim/{bench}/run.sh", {}
        for v in ("2.97", "3.63"):
            yield "sim/tb_ref_droop/run.sh", dict(VSUP=v)


def run_point(directory, runner, corner):
    directory.mkdir()
    env = os.environ.copy()
    for key in ("NETLIST", "PROC", "TEMP_C", "VSUP", "SAG", "RAIL_V", "HOLD_NS"):
        env.pop(key, None)
    record = directory / "record.txt"
    description = " ".join([runner] + [f"{k}={v}" for k, v in corner.items()])
    (directory / "point").write_text(description + "\n")
    with (directory / "stderr.txt").open("w") as log:
        result = subprocess.run([ROOT / runner], cwd=directory, stderr=log,
                                env=dict(env, RECORD=str(record), **corner))
    (directory / "exit").write_text(f"{result.returncode}\n")
    return result.returncode == 0 and record.is_file() and record.stat().st_size > 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=("static", "timing", "recovery"))
    parser.add_argument("-j", type=int, default=1, help="parallel benches on the shard")
    args = parser.parse_args()
    out = ROOT / "campout"
    out.mkdir()
    with ThreadPoolExecutor(max_workers=args.j) as pool:
        jobs = [pool.submit(run_point, out / f"{i:02}", runner, corner)
                for i, (runner, corner) in enumerate(points(args.group))]
    raise SystemExit(0 if jobs and all(job.result() for job in jobs) else 1)

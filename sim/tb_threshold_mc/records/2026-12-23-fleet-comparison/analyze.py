#!/usr/bin/env python3
"""Check the four fleet reports of the issue-167 sizing comparison and build the `klt yield` inputs.
usage: analyze.py [--records DIR]
Writes draws.csv, samples.json, limits.json and fleet.json next to this file and prints the checks and statistics.
Fails closed (exit 3) on a missing/short/non-finite/mismatched sample or a worker identity that differs."""
import csv, hashlib, json, math, pathlib, statistics, sys

N = 300
LEVEL = 1.728      # sim/lib/levels.json code 00; the signed error is relative to it
BAND = 0.027       # spec row 5 target, +/-1.5 % of 1.8 V
NOV6_SD_MV = 12.264
ORDER = ("baseline/l0_mm", "baseline/l0_ctl", "wide/l0_mm", "wide/l0_ctl")
TOP = {"baseline/l0_mm": "c6307eb13bb46c8c3d150dbf57605ec9716e35da9f6c8b69191695a79740ee93",
       "baseline/l0_ctl": "d20d7e8561ea1c00a9b4fe306ba37e36cd3767efc3ed7d97683255cce20030d4",
       "wide/l0_mm": "e033d5e328828c3dd36831f21ddd251ecb49392d649f43e9c887ec1a2d07a3bd",
       "wide/l0_ctl": "221749e7910aadf072c2df5c48411cba49c47e9173e589ae55e02bec50893fd6"}
NAME = {"baseline": "vtrip_l0_baseline_tt_mm", "wide": "vtrip_l0_wide_tt_mm"}

def load(path):
    if not path.is_file():
        sys.exit(f"FAIL: missing report {path}")
    return json.loads(path.read_text())

def draws(rep, name):
    if rep["status"] != "pass" or rep["corner_count"] != N or rep["errored"] or rep["failed"] or rep["inconclusive"]:
        sys.exit(f"FAIL: {name}: status {rep['status']}, {rep['passed']} passed, {rep['errored']} errored, "
                 f"{rep['failed']} failed, {rep['inconclusive']} inconclusive")
    out = {}
    for c in rep["corners"]:
        mc, m = c["monte_carlo"], c["measurements"][0]
        v = m["value"]
        if (m["name"] != "vtrip" or c["status"] != "pass" or m["status"] != "pass" or c["process"] != "tt_mm"
                or c["temperature_c"] != 27 or c["supply_v"] != {"Vdd": 3.3} or c["engine_exit_code"] != 0
                or c["engine_killed_by_signal"] is not None or not isinstance(v, (int, float)) or not math.isfinite(v)
                or mc["sample_index"] in out):
            sys.exit(f"FAIL: {name}: unusable draw {c['corner_id']}")
        out[mc["sample_index"]] = (v, mc["seed"], mc["process_seed"], mc["mismatch_seed"], c["corner_id"])
    if sorted(out) != list(range(N)):
        sys.exit(f"FAIL: {name}: need sample indices 0..{N - 1}, got {len(out)} draws")
    return [out[i] for i in range(N)]

def fleet(rep, name):
    """One identity per shard job, and the shard facts worth keeping."""
    closure = sorted(e["sha256"] for e in rep["environment"]["netlist_closure"])
    members = rep["environment"]["remote"]["fleet"]
    if TOP[name] not in closure:
        sys.exit(f"FAIL: {name}: top netlist {TOP[name][:12]} not in the executed closure {closure}")
    if len(members) != 8 or sorted(rep["environment"]["remote"]["job_ids"]) != sorted(m["job_id"] for m in members):
        sys.exit(f"FAIL: {name}: expected 8 shard jobs, got {len(members)}")
    ids, shards = set(), []
    for m in members:
        we, sim, pdk = m["worker_environment"], m["worker_environment"]["simulator"], m["worker_environment"]["pdk"]
        if m["state"] != "done" or m["exit_code"] != "0" or we["capture"] != "ok" or sim["version_probe"] != "ok":
            sys.exit(f"FAIL: {name}: shard {m['job_id']} did not finish cleanly")
        if sorted(e["sha256"] for e in m["runner_netlist_closure"]) != closure or m["netlist_closure_verified_by"] != "worker":
            sys.exit(f"FAIL: {name}: shard {m['job_id']} ran another closure")
        ids.add((sim["selected_path"], sim["binary_sha256"], " ".join(sim["version_banner"].split()),
                 m["runner_models_lib_sha256"], m["models_lib_comparison"]["status"], pdk["stamp_scheme"],
                 pdk["stamp_sha256"], " ".join(pdk["stamp_text"].split()), we["threads_per_worker"],
                 we["ngspice_init"]["sha256"], m["runner_klt_version"], m["runner_compatibility"], m["concurrency"]))
        cw = m.get("capacity_wait") or {}
        shards.append({"job_id": m["job_id"], "instance_type": m["instance_type"], "cpu_model": we["cpu_model"],
                       "elapsed_seconds": m["elapsed_seconds"], "resumed": bool(m.get("resumed")),
                       "capacity_wait_s": round(cw["waited_s"], 1) if cw else None, "capacity_attempts": cw.get("attempts")})
    return ids, {"top_sha256": TOP[name], "closure": closure, "shards": shards}

def stats(vals):
    m, s = statistics.fmean(vals), statistics.stdev(vals)
    return m, (m - LEVEL) * 1e3, s * 1e3, 3 * s * 1e3

here = pathlib.Path(__file__).resolve().parent
if sys.argv[1:] and (len(sys.argv) != 3 or sys.argv[1] != "--records"):
    sys.exit(__doc__)
rec = pathlib.Path(sys.argv[2]) if len(sys.argv) == 3 else here
data, ident, report, sha = {}, set(), {}, {}
for name in ORDER:
    rep = load(rec / "reports" / f"{name}.report.json")
    data[name], (ids, report[name]) = draws(rep, name), fleet(rep, name)
    ident |= ids
    sha[name] = hashlib.sha256((rec / "reports" / f"{name}.report.json").read_bytes()).hexdigest()
if len(ident) != 1:
    sys.exit(f"FAIL: worker identities differ across the four reports: {len(ident)} distinct")
if any(len({data[n][i][1:4] for n in ORDER}) != 1 or len({data[n][i][4] for n in ORDER}) != 1 for i in range(N)):
    sys.exit("FAIL: per-draw seeds or corner ids differ across the four reports")

with (here / "draws.csv").open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["sample_index", "corner_id", "seed", "process_seed", "mismatch_seed", *[f"vtrip_{n.replace('/', '_')}" for n in ORDER]])
    for i in range(N):
        b = data[ORDER[0]][i]
        w.writerow([i, b[4], b[1], b[2], b[3], *[data[n][i][0] for n in ORDER]])

for name in ORDER:
    m, err, sd, s3 = stats([r[0] for r in data[name]])
    print(f"{name}: n={N} mean={m:.6f} V signed_error={err:+.3f} mV sigma={sd:.3f} mV 3sigma={s3:.3f} mV "
          f"centered_3sigma_in_27mV={s3 <= 27} margin={27 - s3:+.3f} mV vs_nov6={sd - NOV6_SD_MV:+.3f} mV ({sd / NOV6_SD_MV - 1:+.1%})")
b, t = [r[0] for r in data["baseline/l0_mm"]], [r[0] for r in data["wide/l0_mm"]]
d = [y - x for x, y in zip(b, t)]
_, _, sb, _ = stats(b)
_, _, st, _ = stats(t)
print(f"paired wide-baseline: mean={statistics.fmean(d) * 1e3:+.3f} mV sd={statistics.stdev(d) * 1e3:.3f} mV "
      f"min={min(d) * 1e3:+.3f} max={max(d) * 1e3:+.3f} mV correlation={statistics.correlation(b, t):.3f} "
      f"sigma_ratio={st / sb:.3f} variance_ratio={st * st / (sb * sb):.3f}")

(here / "samples.json").write_text(json.dumps({"measurements": [
    {"name": NAME[v], "unit": "V", "samples": [r[0] for r in data[f"{v}/l0_mm"]],
     "negative_control": {"samples": [r[0] for r in data[f"{v}/l0_ctl"]],
                         "description": "ladder segment XR2 L=88 (was 94.073), tt_mm mismatch MC, same seed/N"}}
    for v in ("baseline", "wide")]}) + "\n")
(here / "limits.json").write_text(json.dumps({"confidence": 0.95, "measurements": {
    NAME[v]: {"min": round(LEVEL - BAND, 6), "max": round(LEVEL + BAND, 6), "target_sigma": 3,
              "min_converged_samples": N, "spec_row": "5"} for v in ("baseline", "wide")}}, indent=1) + "\n")
w0 = sorted(ident)[0]
worker = {"ngspice_binary": w0[0], "ngspice_binary_sha256": w0[1], "ngspice_version_banner": w0[2],
          "models_lib_sha256": w0[3], "models_lib_comparison": w0[4], "pdk_stamp_scheme": w0[5], "pdk_stamp_sha256": w0[6],
          "pdk_stamp_text": w0[7], "threads_per_worker": w0[8], "ngspice_init_sha256": w0[9], "runner_klt_version": w0[10],
          "runner_compatibility": w0[11], "concurrency": w0[12]}
(here / "fleet.json").write_text(json.dumps({"worker": worker, "reports": {
    n: {"report_sha256": sha[n], **report[n]} for n in ORDER}}, indent=1) + "\n")
print("worker:", json.dumps(worker))
for n in ORDER:
    print(f"{n}: report_sha256={sha[n]} job_ids={' '.join(s['job_id'] for s in report[n]['shards'])}")

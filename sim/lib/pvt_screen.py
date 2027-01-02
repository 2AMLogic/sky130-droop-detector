#!/usr/bin/env python3
"""Block-level PVT screen of the glitch filter (spec row 9) and the flag logic (spec row 10)
over the 45-point detector-supply corner box. Driven by sim/tb_filter/run_screen.sh and
sim/tb_flag_logic/run_screen.sh.

  pvt_screen.py gen <filter|flag> <dir> <pdk-pin> <model-library> <klt-version>
  pvt_screen.py report <filter|flag> <dir>   grade a retained submission and print the record

One request per deck and supply (stimulus levels and the pass threshold follow the
supply, which klt cannot derive from the supply axis), each over 5 process x 3 temperature.
The flag screen's control is one more request of the same batch set, so nothing runs
on the submitting host. Ideal sources, no rail model: neither block has a monitored-rail input.

report exit: 0 every point within bounds; 4 evidence incomplete; 6 negative control not
detected; 7 complete evidence with a point outside a bound or a tt/27/3.3 disagreement."""
import hashlib
import itertools
import json
import math
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROCS = ["tt", "ss", "ff", "sf", "fs"]
TEMPS = [-40, 27, 125]
SUPPLIES = [2.97, 3.3, 3.63]
POINTS = [(p, t, v) for p in PROCS for t in TEMPS for v in SUPPLIES]
REF_POINT = ("tt", 27, 3.3)

# filter: pulse widths in ns, 0.01 ns steps to 3 ns, 0.1 ns to 5 ns, then 10 and 50 ns
WIDTHS = [i / 100 for i in range(10, 301)] + [i / 10 for i in range(31, 51)] + [10.0, 50.0]
SPACING = 40  # ns between pulse starts, as in tb_filter part A
# flag: state name -> end of the state in ns; each state is read over its last WIN ns
STATES = {"set": 2100, "hold": 4100, "clear": 6100, "idle": 8100}
WIN = 200
DRIFT_V = 0.005  # pin movement between adjacent averaging windows
VOH, VOL, VMAX = 1.44, 0.36, 1.95
REF_BRACKET, TOL_NS = (0.590, 0.600), 0.010
TOL_V = 0.010


def flag_reference(digest):
    """Select the nominal block-only sequence measured on the submitted circuit."""
    records = ROOT / "sim/tb_flag_logic/records"
    for path in sorted(records.glob("*-tb_flag_logic-tt*.txt"), reverse=True):
        text = path.read_text()
        if f"netlist_sha256: {digest}  design/flag_logic.spice" not in text.splitlines():
            continue
        match = re.search(r"^  output extremes A: live \S+ \.\. (\S+) V; sticky \S+ \.\. (\S+) V$", text, re.M)
        if match:
            return {"record": str(path.relative_to(ROOT)),
                    "live": float(match[1]), "sticky": float(match[2])}
    return None


# per-unit budget, about ten times what the batch workers need (measured, 8 workers on a
# 16-vCPU instance: pulse 22-24 s and static 4 s per unit; the same decks took 212 s and
# 34 s on the loaded dispatch host, which runs nothing here). 230 s keeps all 15 units of
# a request in one job under the fleet's whole-job ceiling (15 x 230 s + 120 s < 3600 s).
TIMEOUT_S = 230
NETLIST = {"filter": "glitch_filter.spice", "flag": "flag_logic.spice"}
DECKS = {"filter": ["pulse"], "flag": ["dyn", "static"]}
# purchase model of the fleet instances, batch.capacity in every request. Spot by
# default. on-demand is outside the fleet's Spot vCPU budget and is billed at list
# rate, so it is taken only when the caller sets CAPACITY=on-demand.
CAPACITY = os.environ.get("CAPACITY", "spot")
MODEL_LIB = "libs.tech/combined/sky130.lib.spice"


def die(msg, code=4):
    print("pvt_screen: FAIL: " + msg, file=sys.stderr)
    sys.exit(code)


def pwl(intervals, high, edge):
    """PWL text, 0 V outside the (start, end) ns intervals, widths at 50 %."""
    pts = ["0 0"]
    for a, b in intervals:
        pts.append("%.4fn 0 %.4fn %s %.4fn %s %.4fn 0" % (a, a + edge, high, b, high, b + edge))
    return " ".join(pts)


def meas(name, what, unit="V"):
    return {"name": name, "unit": unit, "spice": ".meas tran %s %s" % (name, what)}


def deck(block, kind, v):
    """(deck text, tran args, measurements) for one deck kind at supply v."""
    head = "* pvt screen: %s %s, supply %s V (circuit body for klt sim)\n" % (block, kind, v)
    head += '.include "%s"\nVdd vdd33 0 %s\n' % (NETLIST[block], v)
    if block == "filter":
        starts = [50 + SPACING * i for i in range(len(WIDTHS))]
        body = "Vin in 0 pwl(%s)\nXdut in vdd33 0 out glitch_filter\nCl out 0 5f\n" % pwl(
            [(t, t + w) for t, w in zip(starts, WIDTHS)], v, 0.05)
        cards = [meas("pk%d" % i, "MAX v(out) from=%.4fn to=%.4fn" % (t - 1, t + w + 30))
                 for i, (t, w) in enumerate(zip(starts, WIDTHS))]
        return head + body, "0.02n %dn" % (starts[-1] + 90), cards
    if kind == "dyn":  # the tb_flag_logic part A sequence, levels following the supply
        live = [(50, 80), (150, 300), (380, 385)]
        clr = [(0, 20), (110, 130), (170, 200), (330, 350)]
        cards = [meas("max_%s" % n, "MAX v(%s) from=0 to=450n" % n) for n in ("live", "sticky")]
        tran = "0.02n 450n"
    else:  # long holds: set, hold, clear, idle
        live = [(100, STATES["set"])]
        clr = [(0, 20), (STATES["hold"], STATES["clear"])]
        cards = []
        for s, end in STATES.items():
            last = "from=%dn to=%dn" % (end - WIN, end)
            prev = "from=%dn to=%dn" % (end - 2 * WIN, end - WIN)
            for pin in ("live", "sticky"):
                cards += [meas(f"{pin}_{s}", f"AVG v({pin}) {last}"),
                          meas(f"{pin}_prev_{s}", f"AVG v({pin}) {prev}")]
            cards.append(meas("ivdd_" + s, "AVG i(vdd) " + last, "A"))
        end = STATES["idle"]
        cards += [meas("max_%s" % n, "MAX v(%s) from=0 to=%dn" % (n, end)) for n in ("live", "sticky")]
        tran = "1n %dn" % end
    body = "Vli live_in 0 pwl(%s)\nVclr clr 0 pwl(%s)\n" % (pwl(live, v, 0.2), pwl(clr, v, 0.2))
    body += "Xdut live_in clr vdd33 0 live sticky flag_logic\nCl1 live 0 100f\nCl2 sticky 0 100f\n"
    return head + body, tran, cards


def filter_bracket(peaks, supply):
    """Return the widest rejection and narrowest pass in ns, or None for either missing edge."""
    threshold = supply / 2
    rejected = passed = None
    for i, width in enumerate(WIDTHS):
        if peaks[f"pk{i}"] < threshold:
            rejected = width
        elif passed is None:
            # Keep scanning for a later rejection that would make the sweep nonmonotone.
            passed = width
    return rejected, passed


def member(kind, v):
    return "%s_%s" % (kind, ("%.2f" % v).replace(".", "p"))


def request(name, tran, cards, procs, temps, v):
    return {"netlist": name + ".spice",
            "models": {"pdk": "sky130A", "lib": MODEL_LIB},
            "corners": {"process": procs, "temperature_c": temps, "supply_v": {"Vdd": [v]}},
            "analysis": {"kind": "tran", "args": tran},
            "measurements": cards,
            "options": {"timeout_s": TIMEOUT_S},
            "batch": {"job_ceiling_check": "split", "capacity": CAPACITY}}


def write(work, name, text, req):
    (work / (name + ".spice")).write_text(text)
    (work / (name + ".request.json")).write_text(json.dumps(req, indent=1))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_object(path):
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def screen_members(block):
    for kind in DECKS[block]:
        for supply in SUPPLIES:
            yield member(kind, supply), kind, supply, PROCS, TEMPS
    if block == "flag":
        proc, temp, supply = REF_POINT
        yield "control", "static", supply, [proc], [temp]


def gen(block, work, pin_path, model_lib, klt_version):
    if CAPACITY not in ("spot", "on-demand"):
        die(f"CAPACITY must be spot or on-demand, got {CAPACITY!r}", 2)
    version = re.match(r"klt (\d+)\.(\d+)\.(\d+)", klt_version)
    release = tuple(map(int, version.groups())) if version else ()
    if release < (0, 10, 0):
        die("KLT 0.10.0 or newer is required for batch worker model-library hashes", 2)
    if CAPACITY == "on-demand" and release < (0, 10, 11):
        die("KLT 0.10.11 or newer is required for CAPACITY=on-demand", 2)
    pin = read_object(pin_path)
    model_hash = sha256(model_lib.read_bytes())
    if model_hash != pin.get("models_lib_sha256"):
        die(f"model library {model_lib} hashes to {model_hash}, expected {pin.get('models_lib_sha256')}", 2)

    src = (ROOT / "design" / NETLIST[block]).read_bytes()
    req_dir = work / "req"
    req_dir.mkdir(parents=True, exist_ok=True)
    (req_dir / NETLIST[block]).write_bytes(src)
    submission = {
        "block": block,
        "capacity": CAPACITY,
        "klt_version": klt_version,
        "ngspice": read_object(ROOT / "sim/toolchain.json")["ngspice"],
        "pdk_sources": pin["sources_line"],
        "models_lib_sha256": model_hash,
        "netlist_sha256": sha256(src),
        "generator_sha256": sha256(pathlib.Path(__file__).read_bytes()),
    }
    if block == "flag":
        submission["flag_reference"] = flag_reference(submission["netlist_sha256"])
    for name, kind, supply, procs, temps in screen_members(block):
        directory = req_dir
        if name == "control":
            if src.count(b"\n.ends") != 1:
                die("flag netlist does not have exactly one .ends", 2)
            directory = work / "control"
            directory.mkdir()
            bypass = src.replace(b"\n.ends", b"\nVbypass drv_l live 0\nVbypass_s drv_s sticky 0\n.ends")
            (directory / NETLIST[block]).write_bytes(bypass)
            submission["control_netlist_sha256"] = sha256(bypass)
        text, tran, cards = deck(block, kind, supply)
        write(directory, name, text, request(name, tran, cards, procs, temps, supply))
        print(directory.relative_to(work) / (name + ".request.json"))
    (work / "submission.json").write_text(json.dumps(submission, indent=2) + "\n")


def values(corner, expected_names):
    """Return the complete measurement set, or a reason to withhold the point."""
    status = corner.get("status", "unknown status")
    diagnostics = sorted({d["code"] for d in corner.get("diagnostics") or []
                          if isinstance(d, dict) and isinstance(d.get("code"), str)})
    if status not in ("pass", "fail") or "timeout" in diagnostics:
        return None, ", ".join([status, *diagnostics])
    got = {m["name"]: m.get("value") for m in corner.get("measurements") or []
           if isinstance(m, dict) and isinstance(m.get("name"), str)}
    for name in expected_names:
        value = got.get(name)
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
            return None, f"missing or invalid measurement {name}"
    return got, ""


def batch_members(work):
    found, problems = {}, []
    try:
        exit_code = int((work / "batch-exit").read_text())
        if exit_code:
            problems.append(f"klt sim --batch-set exited {exit_code}")
    except (OSError, ValueError):
        problems.append("batch client exit status is unavailable")
    try:
        entries = read_object(work / "set.json")["requests"]
        if not isinstance(entries, list):
            raise ValueError("expected a requests array")
    except (OSError, ValueError, KeyError) as exc:
        return found, problems + [f"could not read batch set: {exc}"]
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("request"), str):
            problems.append("malformed batch member")
            continue
        name = pathlib.Path(entry["request"]).name
        if name in found:
            problems.append(f"duplicate batch member {name}")
            found[name] = {}
        else:
            found[name] = entry
    return found, problems


def member_report(work, entry):
    path = entry.get("report")
    if not isinstance(path, str) or not path:
        error = entry.get("error") or {}
        reason = (error.get("code") or error.get("message")) if isinstance(error, dict) else None
        raise ValueError(reason or "no report path in batch set")
    output = (work / "out").resolve()
    path = pathlib.Path(path)
    # KLT can record absolute paths. A retained copy has the same out/ tree
    # under its new root, while the request path still names the original root.
    original_output = pathlib.Path(entry["request"]).parent.parent / "out"
    if path.is_absolute() and path.is_relative_to(original_output):
        path = output / path.relative_to(original_output)
    path = (work / path).resolve()
    if not path.is_relative_to(output):
        raise ValueError("member report is outside the batch output directory")
    try:
        return read_object(path)
    except OSError as exc:
        raise ValueError(f"member report unavailable: {exc.strerror}") from exc


def verified_binary(job, submission, version, binary):
    if not isinstance(job, dict) or not isinstance(job.get("job_id"), str) or not job["job_id"]:
        raise ValueError("worker job id is missing")
    job_id = job["job_id"]
    digest = job.get("runner_models_lib_sha256")
    comparison = job.get("models_lib_comparison") or {}
    if not isinstance(comparison, dict):
        raise ValueError(f"{job_id}: malformed worker model-library comparison")
    if digest != submission["models_lib_sha256"] or comparison.get("status") == "mismatch":
        raise ValueError(f"{job_id}: worker model-library hash {digest or 'missing'}; "
                         f"expected {submission['models_lib_sha256']} (comparison {comparison.get('status', 'unreported')})")
    if version != submission["ngspice"]:
        raise ValueError(f"{job_id}: worker ngspice {version} differs from pinned {submission['ngspice']}")
    if not isinstance(binary, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", binary):
        raise ValueError(f"{job_id}: worker ngspice binary hash is missing or invalid")
    return binary.lower()


def shard_binary(job, submission, version, aggregate, single):
    worker = job.get("worker_environment")
    simulator = worker.get("simulator") if isinstance(worker, dict) and worker.get("capture") == "ok" else None
    if not isinstance(simulator, dict):
        raise ValueError(f"{job.get('job_id') or 'split job'}: missing worker simulator capture")
    binary = simulator.get("binary_sha256")
    banner = simulator.get("version_banner")
    match = re.search(r"\bngspice-([\w.]+)", banner) if isinstance(banner, str) else None
    if match:
        version = match[1]
    elif not single and binary != aggregate:
        # KLT's member version is the last non-null shard version. It can
        # identify a shard without a banner only when the binary is shared
        # by the fleet, or when there is only one surviving receipt.
        version = None
    return verified_binary(job, submission, version, binary)


def verified_jobs(env, submission):
    """Return verified jobs and digests, per-corner receipt errors, and member errors."""
    if not isinstance(env, dict) or not isinstance(env.get("remote"), dict):
        raise ValueError("worker environment is missing or malformed")
    remote = env["remote"]
    version = env.get("engine_version")
    build = env.get("engine_build")
    aggregate = build.get("binary_sha256") if isinstance(build, dict) else None
    if "fleet" not in remote:
        return [(remote, verified_binary(remote, submission, version, aggregate))], None, []

    fleet = remote["fleet"]
    if not isinstance(fleet, list) or not fleet:
        raise ValueError("split-job receipts are missing or malformed")
    workers, coverage, problems = [], {}, []
    legacy = all(isinstance(job, dict) and "corner_ids" not in job for job in fleet)
    single = sum(job is not None for job in fleet) == 1
    for job in fleet:
        if not isinstance(job, dict):
            problems.append("missing or malformed worker receipt for a split job")
            continue
        ids = job.get("corner_ids", [])
        if not isinstance(ids, list) or not all(isinstance(cid, str) and cid for cid in ids):
            problems.append(f"{job.get('job_id') or 'split job'}: malformed corner_ids")
            continue
        reason = None
        try:
            digest = shard_binary(job, submission, version, aggregate, single)
            workers.append((job, digest))
        except ValueError as exc:
            reason = str(exc)
            problems.append(reason)
        for cid in ids:
            if cid in coverage:
                coverage[cid] = f"multiple split-job receipts for {cid}"
                problems.append(coverage[cid])
            else:
                coverage[cid] = reason
    # Older KLT reports omit corner_ids. A wholly verified fleet covers the
    # whole member. A partial fleet can vouch only for its named corners.
    return workers, None if legacy and not problems else coverage, problems


def collect(block, work, submission):
    """Collect usable measurements and keep a reason for every missing point."""
    if submission["block"] != block:
        raise ValueError("submission is for a different screen")
    entries, problems = batch_members(work)
    data, why, envs, jobs, fleet, binaries = {}, {}, [], [], [], set()
    for name, kind, supply, procs, temps in screen_members(block):
        keys = {p: (name if name == "control" else kind,) + p
                for p in itertools.product(procs, temps, [supply])}
        entry = entries.get(name + ".request.json", {})
        try:
            rep = member_report(work, entry)
            env = rep.get("environment") or {}
            workers, coverage, receipt_errors = verified_jobs(env, submission)
            corners = rep["corners"]
            if not isinstance(corners, list):
                raise ValueError("expected a corners array")
        except (ValueError, KeyError) as exc:
            why.update({key: f"{name}: {exc}" for key in keys.values()})
            continue
        if workers:
            envs.append(env)
            jobs.append((name, [job["job_id"] for job, _ in workers]))
            fleet.extend(job for job, _ in workers)
            binaries.update(binary for _, binary in workers)
        problems.extend(f"{name}: {error}" for error in receipt_errors)
        if entry.get("exit_code", 0) or rep.get("status") in {"error", "inconclusive", "not_checked"}:
            problems.append(f"{name}: batch member status {rep.get('status', entry.get('status', 'unknown'))}")
        expected_names = [card["name"] for card in deck(block, kind, supply)[2]]
        if block == "flag" and kind == "static" and "flag_reference" not in submission:
            # Retained pre-divider runs measured settling on the physical vlim rail.
            expected_names = [n for n in expected_names if "_prev_" not in n]
            expected_names += [probe + s for s in STATES for probe in ("vlim_", "vlimprev_")]
        found = set()
        for corner in corners:
            try:
                key = keys[(corner["process"], corner["temperature_c"], corner["supply_v"]["Vdd"])]
            except (KeyError, TypeError):
                problems.append(f"{name}: unexpected corner in member report")
                continue
            if key in found:
                data.pop(key, None)
                why[key] = f"{name}: duplicate corner"
                continue
            found.add(key)
            got, reason = values(corner, expected_names)
            if got is not None and coverage is not None:
                reason = coverage.get(corner.get("corner_id"), "no verified split-job receipt for corner")
                if reason:
                    got = None
            if got is None:
                why[key] = f"{name}: {reason}"
            else:
                data[key] = got
        why.update({key: f"{name}: missing corner in member report" for key in keys.values() if key not in found})
    if len(binaries) > 1:
        problems.append("worker ngspice binary hashes disagree")
    return data, why, header(block, submission, envs, jobs, fleet, binaries), problems


def header(block, submission, envs, jobs, fleet, binaries):

    def worker(key):  # a field of a job's worker_environment
        return lambda b: (b.get("worker_environment") or {}).get(key)

    def seen(get, blocks=fleet):  # every value of a per-job field, or not reported
        return ", ".join(sorted({str(get(b)) for b in blocks if get(b) is not None})) or "not reported"

    remotes = [(e.get("remote") or {}) for e in envs]
    engine = f"ngspice-{submission['ngspice']}" if envs else "not verified"
    lines = [
        "ngspice: %s (batch worker report; engine_version); worker binary sha256 %s; worker cpu: %s" % (
            engine, ", ".join(sorted(binaries)) or "not verified", seen(worker("cpu_model"))),
        "klt: %s (submitting client); batch runner klt: %s; runner compatibility: %s" % (
            submission["klt_version"],
            seen(lambda b: b.get("runner_klt_version")), seen(lambda b: b.get("runner_compatibility"), remotes)),
        "worker pool: %s ngspice processes per job, %s thread(s) per process (runner thread pin, ngspice_init sha256 %s)" % (
            seen(lambda b: b.get("worker_max_workers")), seen(worker("threads_per_worker")),
            seen(lambda b: ((b.get("worker_environment") or {}).get("ngspice_init") or {}).get("sha256"))),
        "batch capacity: %s (batch.capacity in every request); observed on the workers: capacity %s, lifecycle %s, spot %s; instance types %s" % (
            submission["capacity"], seen(lambda b: b.get("capacity")), seen(lambda b: b.get("lifecycle")),
            seen(lambda b: b.get("spot")), seen(lambda b: b.get("instance_type"))),
        "pdk_sources_local: %s" % submission["pdk_sources"],
        "worker_pdk_stamp_sha256: %s" % seen(lambda b: ((b.get("worker_environment") or {}).get("pdk") or {}).get("stamp_sha256")),
        "models_lib_sha256 (verified workers): %s" % seen(lambda b: b["runner_models_lib_sha256"]),
        "netlist_sha256 (submitted copy): %s  design/%s" % (submission["netlist_sha256"], NETLIST[block]),
        "generator_sha256: %s  sim/lib/pvt_screen.py" % submission["generator_sha256"],
    ]
    if block == "flag":
        lines.append("control_netlist_sha256 (submitted bypass copy): " + submission["control_netlist_sha256"])
    return lines + ["batch job ids:"] + ["  %s: %s" % (n, " ".join(i)) for n, i in jobs]


def tag(p):
    return "%-2s %4d C %.2f V" % p


def report_filter(work):
    data, why, provenance, problems = collect("filter", work, read_object(work / "submission.json"))
    rows, failures, hi_of = [], [], {}
    for p in POINTS:
        got = data.get(("pulse",) + p)
        if got is None:
            rows.append("  %s: FAIL, no result (%s)" % (tag(p), why[("pulse",) + p]))
            continue
        lo, hi = filter_bracket(got, p[2])
        fault = None
        if lo is None:
            fault = "no pulse rejected"
        elif hi is None:
            fault = "no pulse passed"
        elif lo > hi:
            fault = "not monotone (rejects %.2f ns, passes %.2f ns)" % (lo, hi)
        if fault:
            rows.append("  %s: FAIL, %s" % (tag(p), fault))
            failures.append(tag(p))
            continue
        hi_of[p] = (lo, hi)
        ok = hi < 10
        if not ok:
            failures.append(tag(p))
        rows.append("  %s: reject width in (%.3f, %.3f] ns; below 10 ns: %s" % (tag(p), lo, hi, "yes" if ok else "NO"))
    agree = "no result"
    if REF_POINT in hi_of:
        lo, hi = hi_of[REF_POINT]
        ok = abs(lo - REF_BRACKET[0]) <= TOL_NS + 1e-9 and abs(hi - REF_BRACKET[1]) <= TOL_NS + 1e-9
        agree = "(%.3f, %.3f] ns vs record (%.3f, %.3f] ns, tolerance %.3f ns per edge: %s" % (
            (lo, hi) + REF_BRACKET + (TOL_NS, "agrees" if ok else "DISAGREES"))
        if not ok:
            failures.append("agreement check")
    out = [
        "label: SIMULATED (not measured); BLOCK-LEVEL SCREEN, not spec row 9 evidence for the detector and not part of the full-grid evidence (#34); testbench sim/tb_filter/run_screen.sh",
        "corner box: process %s x temperature %s C x detector supply %s V = %d points" % (
            "/".join(PROCS), "/".join(map(str, TEMPS)), "/".join(map(str, SUPPLIES)), len(POINTS)),
        "stimulus: design/glitch_filter.spice alone; IDEAL SOURCES, no rail model; pulses 0 -> supply, 0.05 ns edges, width at 50 %%, %d ns apart; widths 0.10..3.00 ns in 0.01 ns, 3.1..5.0 ns in 0.1 ns, 10 and 50 ns; 5 fF on the output; pass = output peak >= supply/2" % SPACING,
    ] + provenance + ["results (%d of %d points):" % (len(data), len(POINTS))] + rows
    if hi_of:
        fast = min(hi_of, key=lambda p: hi_of[p][1])
        slow = max(hi_of, key=lambda p: hi_of[p][1])
        for name, p in (("fastest (narrowest reject width)", fast), ("slowest (widest reject width)", slow)):
            out.append("%s: %s, (%.3f, %.3f] ns, below 10 ns: %s" % ((name, tag(p)) + hi_of[p] + ("yes" if hi_of[p][1] < 10 else "NO",)))
    out.append("agreement at tt 27 C 3.30 V with sim/tb_filter/records/2026-12-23-tb_filter-tt.txt: " + agree)
    return out, failures, problems, bool(why), False


def report_flag(work):
    submission = read_object(work / "submission.json")
    data, why, provenance, problems = collect("flag", work, submission)
    ref = submission.get("flag_reference") or flag_reference(submission["netlist_sha256"])
    if ref is None:
        problems.append("no matching nominal part A record; run sim/tb_flag_logic/run.sh on this netlist")
    return grade_flag(data, why, provenance, problems, ref, legacy="flag_reference" not in submission)


def grade_flag(data, why, provenance, problems, ref, legacy=False):
    """Grade measured voltages and currents after verifying their provenance."""
    rows, failures, seen = [], [], {}
    for p in POINTS:
        dyn, st = data.get(("dyn",) + p), data.get(("static",) + p)
        if dyn is None or st is None:
            reasons = [why[key] for key in (("dyn",) + p, ("static",) + p) if key in why]
            rows.append("  %s: FAIL, no result (%s)" % (tag(p), "; ".join(reasons)))
            continue
        if legacy:
            settling = [st["vlim_" + s] - st["vlimprev_" + s] for s in STATES]
        else:
            settling = [st[f"{pin}_{s}"] - st[f"{pin}_prev_{s}"]
                        for pin in ("live", "sticky") for s in STATES]
        r = {
            "voh_live": st["live_set"],
            "voh_sticky": min(st["sticky_set"], st["sticky_hold"]),
            "vol_live": max(st["live_" + s] for s in ("hold", "clear", "idle")),
            "vol_sticky": max(st["sticky_" + s] for s in ("clear", "idle")),
            "max_live": max(dyn["max_live"], st["max_live"]),
            "max_sticky": max(dyn["max_sticky"], st["max_sticky"]),
            "idd": {s: -st["ivdd_" + s] * 1e6 for s in STATES},
            "drift": max(map(abs, settling)),
            "dyn_max": (dyn["max_live"], dyn["max_sticky"]),
        }
        rail_range = ""
        if legacy:
            rail = [st["vlim_" + s] for s in STATES]
            r["vlim"] = (min(rail), max(rail))
            rail_range = "vlim %.4f..%.4f; " % r["vlim"]
        seen[p] = r
        bad = []
        if min(r["voh_live"], r["voh_sticky"]) < VOH:
            bad.append("VOH < %.2f V" % VOH)
        if max(r["vol_live"], r["vol_sticky"]) > VOL:
            bad.append("VOL > %.2f V" % VOL)
        if max(r["max_live"], r["max_sticky"]) > VMAX:
            bad.append("maximum > %.2f V" % VMAX)
        if r["drift"] > DRIFT_V:
            bad.append("output not settled (%.4f V)" % r["drift"])
        if bad:
            failures.append(tag(p))
        rows.append("  %s: %sVOH live %.4f sticky %.4f; VOL live %.2e sticky %.2e; max live %.4f sticky %.4f V; Idd set/hold/clear/idle %.5g/%.5g/%.5g/%.5g uA; %s" % (
            (tag(p), rail_range, r["voh_live"], r["voh_sticky"], r["vol_live"], r["vol_sticky"],
             r["max_live"], r["max_sticky"]) + tuple(r["idd"][s] for s in STATES) +
            ("within bounds" if not bad else "FAIL: " + ", ".join(bad),)))

    summary = []
    if seen:
        def span(label, f, fmt="%.4f"):
            lo, hi = min(seen, key=lambda p: f(seen[p], min)), max(seen, key=lambda p: f(seen[p], max))
            summary.append(("  %s: " + fmt + " (%s) .. " + fmt + " (%s)") % (
                label, f(seen[lo], min), tag(lo), f(seen[hi], max), tag(hi)))
        if legacy:
            span("vlim V", lambda r, m: m(r["vlim"]))
        span("VOH V (bound >= 1.44)", lambda r, m: m(r["voh_live"], r["voh_sticky"]))
        span("VOL V (bound <= 0.36)", lambda r, m: m(r["vol_live"], r["vol_sticky"]), "%.2e")
        span("maximum output V (bound <= 1.95)", lambda r, m: m(r["max_live"], r["max_sticky"]))
        span("supply current uA, all states", lambda r, m: m(r["idd"].values()), "%.6g")
        span("supply current uA, idle", lambda r, m: r["idd"]["idle"], "%.6g")

    agree = "no result"
    if REF_POINT in seen and ref is not None:
        got = dict(zip(("live", "sticky"), seen[REF_POINT]["dyn_max"]))
        ok = all(abs(got[n] - ref[n]) <= TOL_V for n in got)
        agree = "transient maxima live %.5f / sticky %.5f V vs record %.5f / %.5f V, tolerance %.3f V: %s" % (
            got["live"], got["sticky"], ref["live"], ref["sticky"], TOL_V, "agrees" if ok else "DISAGREES")
        if not ok:
            failures.append("agreement check")

    control_key = ("control",) + REF_POINT
    control = "negative control: limiter bypassed in a scratch netlist, tt 27 C 3.30 V: "
    control_failed = False
    if control_key in data:
        ctl_max = max(data[control_key]["max_live"], data[control_key]["max_sticky"])
        control_failed = ctl_max <= VMAX
        control += f"maximum output {ctl_max:.4f} V "
        control += f"<= {VMAX:.2f} V, bypass not detected" if control_failed else f"> {VMAX:.2f} V, bypass detected"
    else:
        control += f"FAIL, no result ({why[control_key]})"
    settle_note = ("The vlim rail must settle across consecutive windows in every state."
                   if legacy else "Both divider taps must settle across consecutive windows in every state.")
    out = [
        "label: SIMULATED (not measured); BLOCK-LEVEL SCREEN, not spec row 10 evidence for the detector and not part of the full-grid evidence (#34); testbench sim/tb_flag_logic/run_screen.sh",
        "corner box: process %s x temperature %s C x detector supply %s V = %d points" % (
            "/".join(PROCS), "/".join(map(str, TEMPS)), "/".join(map(str, SUPPLIES)), len(POINTS)),
        "stimulus: design/flag_logic.spice alone; IDEAL SOURCES, no rail model; live_in / clr 0 -> supply, 0.2 ns edges; 100 fF on live and sticky (ASSUMPTION, spec row 10)",
        "static conditions (tran, 1 ns max step, each value the mean of the last %d ns of a state about 2 us long): set = live_in high, clr low (live and sticky high: VOH); hold = live_in low, clr low (sticky held high; live VOL); clear = live_in low, clr high (VOL); idle = live_in low, clr low after clear (VOL). %s Idd is the whole block's current from vdd33, outputs loaded capacitively only." % (WIN, settle_note),
        "maximum output: transient maximum over the static run and over a separate 450 ns run of the tb_flag_logic part A sequence (0.02 ns step); reported separately from static VOH",
    ] + provenance + ["results (%d of %d points):" % (len(seen), len(POINTS))] + rows + \
        ["range over %d points with results:" % len(seen)] + summary + [
        control,
        ("agreement at tt 27 C 3.30 V with " + ref["record"] + ": " + agree
         if ref else "agreement at tt 27 C 3.30 V: matching nominal record unavailable")]
    return out, failures, problems, bool(why), control_failed


def main():
    a = sys.argv[1:]
    if len(a) == 6 and a[0] == "gen" and a[1] in NETLIST:
        try:
            gen(a[1], pathlib.Path(a[2]), pathlib.Path(a[3]), pathlib.Path(a[4]), a[5])
        except (OSError, KeyError, ValueError) as exc:
            die(str(exc), 2)
    elif len(a) == 3 and a[0] == "report" and a[1] in NETLIST:
        grade = report_filter if a[1] == "filter" else report_flag
        try:
            out, failures, problems, missing, control_failed = grade(pathlib.Path(a[2]))
        except (OSError, KeyError, ValueError) as exc:
            die(f"could not grade retained submission: {exc}")
        out.extend(f"evidence problem: {problem}" for problem in dict.fromkeys(problems))
        incomplete = missing or bool(problems)
        outcomes = []
        if incomplete:
            outcomes.append("incomplete evidence")
        if control_failed:
            outcomes.append("negative control not detected")
        if failures:
            outcomes.append("bound or agreement failures: " + ", ".join(failures))
        out.append("screen result: " + ("; ".join(outcomes) or "every point has a result and is within bounds"))
        print("\n".join(out))
        sys.exit(4 if incomplete else 6 if control_failed else 7 if failures else 0)
    else:
        die("usage: see module docstring", 2)


if __name__ == "__main__":
    main()

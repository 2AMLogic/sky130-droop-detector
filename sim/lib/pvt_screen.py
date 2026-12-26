#!/usr/bin/env python3
"""Block-level PVT screen of the glitch filter (spec row 9) and the flag logic (spec row 10)
over the 45-point detector-supply corner box. Driven by sim/tb_filter/run_screen.sh and
sim/tb_flag_logic/run_screen.sh.

  pvt_screen.py gen     <filter|flag> <dir>   write the klt sim requests and decks into <dir>
  pvt_screen.py control <dir>                 write the flag limiter-bypass control into <dir>
  pvt_screen.py report  <filter|flag> <dir>   grade <dir>/out/*/report.json, print the record

One request per deck and supply (stimulus levels and the pass threshold follow the
supply, which klt cannot derive from the supply axis), each over 5 process x 3 temperature.
The flag screen's control is one more request of the same batch set, so nothing runs
on the submitting host. Ideal sources, no rail model: neither block has a monitored-rail input.

report exit: 0 every point within bounds; 4 evidence incomplete; 6 negative control not
detected; 7 complete evidence with a point outside a bound or a tt/27/3.3 disagreement."""
import hashlib
import json
import os
import pathlib
import subprocess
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
DRIFT_V = 0.005  # vlim change between the last two windows above this = not settled
VOH, VOL, VMAX = 1.44, 0.36, 1.95
# 2026-12-23 records at tt / 27 C / 3.3 V, and the agreement tolerances
REF_BRACKET, TOL_NS = (0.590, 0.600), 0.010
REF_MAX, TOL_V = {"live": 1.77237, "sticky": 1.80542}, 0.010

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
            cards += [meas("vlim_" + s, "AVG v(xdut.vlim) " + last),
                      meas("vlimprev_" + s, "AVG v(xdut.vlim) from=%dn to=%dn" % (end - 2 * WIN, end - WIN)),
                      meas("live_" + s, "AVG v(live) " + last),
                      meas("sticky_" + s, "AVG v(sticky) " + last),
                      meas("ivdd_" + s, "AVG i(vdd) " + last, "A")]
        end = STATES["idle"]
        cards += [meas("max_%s" % n, "MAX v(%s) from=0 to=%dn" % (n, end)) for n in ("live", "sticky")]
        tran = "1n %dn" % end
    body = "Vli live_in 0 pwl(%s)\nVclr clr 0 pwl(%s)\n" % (pwl(live, v, 0.2), pwl(clr, v, 0.2))
    body += "Xdut live_in clr vdd33 0 live sticky flag_logic\nCl1 live 0 100f\nCl2 sticky 0 100f\n"
    return head + body, tran, cards


def member(kind, v):
    return "%s_%s" % (kind, ("%.2f" % v).replace(".", "p"))


def request(name, tran, cards, procs, temps, v):
    return {"netlist": name + ".spice",
            "models": {"pdk": "sky130A", "lib": "libs.tech/combined/sky130.lib.spice"},
            "corners": {"process": procs, "temperature_c": temps, "supply_v": {"Vdd": [v]}},
            "analysis": {"kind": "tran", "args": tran},
            "measurements": cards,
            "options": {"timeout_s": TIMEOUT_S},
            "batch": {"job_ceiling_check": "split", "capacity": CAPACITY}}


def write(work, name, text, req):
    (work / (name + ".spice")).write_text(text)
    (work / (name + ".request.json")).write_text(json.dumps(req, indent=1))


def netlist_text(block):
    return (ROOT / "design" / NETLIST[block]).read_text()


def gen(block, work):
    work.mkdir(parents=True, exist_ok=True)
    (work / NETLIST[block]).write_text(netlist_text(block))
    for kind in DECKS[block]:
        for v in SUPPLIES:
            name = member(kind, v)
            text, tran, cards = deck(block, kind, v)
            write(work, name, text, request(name, tran, cards, PROCS, TEMPS, v))
            print(name + ".request.json")


def control(work):
    """Scratch netlist with the limiter bypassed (vlim shorted to vdd33), one point."""
    work.mkdir(parents=True, exist_ok=True)
    src = netlist_text("flag")
    if src.count("\n.ends") != 1:
        die("flag netlist does not have exactly one .ends", 2)
    (work / NETLIST["flag"]).write_text(src.replace("\n.ends", "\nVbypass vdd33 vlim 0\n.ends"))
    text, tran, cards = deck("flag", "static", 3.3)
    write(work, "control", text, request("control", tran, cards, ["tt"], [27], 3.3))


def values(corner):
    """{name: value}, or None when the corner did not produce every measurement."""
    got = {m["name"]: m["value"] for m in corner["measurements"]}
    bad = any(d.get("code") == "timeout" for d in corner.get("diagnostics", []))
    if corner["status"] == "error" or bad or any(x is None for x in got.values()):
        return None
    return got


def jobs_of(env):
    """Per-job blocks of one report's environment.remote: [remote] for one job, else
    the launched members of its fleet[] (a split request keeps no per-job field at the
    top level; None slots are lost shards)."""
    remote = env.get("remote") or {}
    if isinstance(remote.get("fleet"), list):
        return [r for r in remote["fleet"] if r]
    return [remote]


def collect(block, work, extra=()):
    """Points of every screen member, and the provenance of every job; the named extra
    members (the control) contribute provenance only."""
    data, envs, jobs, fleet, why = {}, [], [], [], {}
    reports = {member(kind, v): (kind, v) for kind in DECKS[block] for v in SUPPLIES}
    reports.update({name: (None, None) for name in extra})
    for name, (kind, v) in reports.items():
        path = work / "out" / name / "report.json"
        if not path.is_file():
            die("no report for %s (%s)" % (name, path))
        rep = json.loads(path.read_text())
        env = rep["environment"]
        envs.append(env)
        remote = env.get("remote") or {}
        blocks = jobs_of(env)
        ids = [i for i in (remote.get("job_ids") or [remote.get("job_id")]) if i] \
            or [b["job_id"] for b in blocks if b.get("job_id")]
        if not ids:
            die("%s carries no batch job id" % name)
        jobs.append((name, ids))
        fleet.extend(blocks)
        if kind is None:
            continue
        for c in rep["corners"]:
            key = (kind, c["process"], c["temperature_c"], c["supply_v"]["Vdd"])
            if key in data or c["supply_v"]["Vdd"] != v:
                die("duplicated or misfiled point %s in %s" % (key, name))
            data[key] = values(c)
            if data[key] is None:
                why[key] = "; ".join(sorted({d["code"] for d in c.get("diagnostics", [])})) or c["status"]
    want = {(k,) + p for k in DECKS[block] for p in POINTS}
    if set(data) != want:
        die("points missing or unexpected: %s" % sorted(want ^ set(data))[:6])
    return data, envs, jobs, fleet, why


def one(envs, key):
    seen = {str(e.get(key)) for e in envs}
    if len(seen) != 1 or "None" in seen:
        die("reports disagree on or lack %s: %s" % (key, sorted(seen)))
    return seen.pop()


def header(block, envs, jobs, fleet):
    pin = json.loads((ROOT / "sim/toolchain.json").read_text())["ngspice"]
    engine = one(envs, "engine_version")
    if engine != pin:
        die("worker ngspice %s is not the pinned %s" % (engine, pin))
    pdk = json.loads((ROOT / "sim/pdk.json").read_text())

    def worker(key):  # a field of a job's worker_environment
        return lambda b: (b.get("worker_environment") or {}).get(key)

    def seen(get, blocks=fleet):  # every value of a per-job field, or not reported
        return ", ".join(sorted({str(get(b)) for b in blocks if get(b) is not None})) or "not reported"

    binaries = {(e.get("engine_build") or {}).get("binary_sha256") for e in envs}
    if len(binaries) != 1 or None in binaries:
        die("reports disagree on or lack the worker ngspice binary: %s" % sorted(map(str, binaries)))
    remotes = [(e.get("remote") or {}) for e in envs]
    lines = [
        "ngspice: ngspice-%s (batch worker report; engine_version); worker binary sha256 %s; worker cpu: %s" % (
            engine, binaries.pop(), seen(worker("cpu_model"))),
        "klt: %s (submitting client); batch runner klt: %s; runner compatibility: %s" % (
            subprocess.check_output([os.environ.get("KLT", "klt"), "--version"], text=True).strip(),
            seen(lambda b: b.get("runner_klt_version")), seen(lambda b: b.get("runner_compatibility"), remotes)),
        "worker pool: %s ngspice processes per job, %s thread(s) per process (runner thread pin, ngspice_init sha256 %s)" % (
            seen(lambda b: b.get("worker_max_workers")), seen(worker("threads_per_worker")),
            seen(lambda b: ((b.get("worker_environment") or {}).get("ngspice_init") or {}).get("sha256"))),
        "batch capacity: %s (batch.capacity in every request); observed on the workers: capacity %s, lifecycle %s, spot %s; instance types %s" % (
            CAPACITY, seen(lambda b: b.get("capacity")), seen(lambda b: b.get("lifecycle")),
            seen(lambda b: b.get("spot")), seen(lambda b: b.get("instance_type"))),
        "pdk_sources_local: %s" % pdk["sources_line"],
        "worker_pdk_stamp_sha256: %s" % seen(lambda b: ((b.get("worker_environment") or {}).get("pdk") or {}).get("stamp_sha256")),
        "models_lib_sha256 (as run): %s" % one(envs, "models_lib_sha256"),
        "netlist_sha256: %s  design/%s" % (hashlib.sha256(netlist_text(block).encode()).hexdigest(), NETLIST[block]),
        "generator_sha256: %s  sim/lib/pvt_screen.py" % hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
        "batch job ids:",
    ]
    return lines + ["  %s: %s" % (n, " ".join(i)) for n, i in jobs]


def tag(p):
    return "%-2s %4d C %.2f V" % p


def report_filter(work):
    data, envs, jobs, fleet, why = collect("filter", work)
    rows, failures, hi_of, incomplete = [], [], {}, False
    for p in POINTS:
        got = data[("pulse",) + p]
        if got is None:
            rows.append("  %s: FAIL, no result (%s)" % (tag(p), why[("pulse",) + p]))
            incomplete = True
            continue
        rej = [w for i, w in enumerate(WIDTHS) if got["pk%d" % i] < p[2] / 2]
        pas = [w for i, w in enumerate(WIDTHS) if got["pk%d" % i] >= p[2] / 2]
        if not rej or not pas or max(rej) > min(pas):
            fault = "no pulse rejected" if not rej else "no pulse passed" if not pas else \
                "not monotone (rejects %.2f ns, passes %.2f ns)" % (max(rej), min(pas))
            rows.append("  %s: FAIL, %s" % (tag(p), fault))
            failures.append(tag(p))
            continue
        lo, hi = max(rej), min(pas)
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
    ] + header("filter", envs, jobs, fleet) + ["results (%d of %d points):" % (len(rows), len(POINTS))] + rows
    if hi_of:
        fast = min(hi_of, key=lambda p: hi_of[p][1])
        slow = max(hi_of, key=lambda p: hi_of[p][1])
        for name, p in (("fastest (narrowest reject width)", fast), ("slowest (widest reject width)", slow)):
            out.append("%s: %s, (%.3f, %.3f] ns, below 10 ns: %s" % ((name, tag(p)) + hi_of[p] + ("yes" if hi_of[p][1] < 10 else "NO",)))
    out.append("agreement at tt 27 C 3.30 V with sim/tb_filter/records/2026-12-23-tb_filter-tt.txt: " + agree)
    return out, failures, incomplete


def report_flag(work):
    data, envs, jobs, fleet, why = collect("flag", work, ["control"])
    rows, failures, seen, incomplete = [], [], {}, False
    for p in POINTS:
        dyn, st = data[("dyn",) + p], data[("static",) + p]
        if dyn is None or st is None:
            rows.append("  %s: FAIL, no result (%s)" % (tag(p), why.get(("dyn",) + p) or why.get(("static",) + p)))
            incomplete = True
            continue
        r = {
            "vlim_lo": min(st["vlim_" + s] for s in STATES),
            "vlim_hi": max(st["vlim_" + s] for s in STATES),
            "voh_live": st["live_set"],
            "voh_sticky": min(st["sticky_set"], st["sticky_hold"]),
            "vol_live": max(st["live_" + s] for s in ("hold", "clear", "idle")),
            "vol_sticky": max(st["sticky_" + s] for s in ("clear", "idle")),
            "max_live": max(dyn["max_live"], st["max_live"]),
            "max_sticky": max(dyn["max_sticky"], st["max_sticky"]),
            "idd": {s: -st["ivdd_" + s] * 1e6 for s in STATES},
            "drift": max(abs(st["vlim_" + s] - st["vlimprev_" + s]) for s in STATES),
            "dyn_max": (dyn["max_live"], dyn["max_sticky"]),
        }
        seen[p] = r
        bad = []
        if min(r["voh_live"], r["voh_sticky"]) < VOH:
            bad.append("VOH < %.2f V" % VOH)
        if max(r["vol_live"], r["vol_sticky"]) > VOL:
            bad.append("VOL > %.2f V" % VOL)
        if max(r["max_live"], r["max_sticky"]) > VMAX:
            bad.append("maximum > %.2f V" % VMAX)
        if r["drift"] > DRIFT_V:
            bad.append("vlim not settled (%.4f V)" % r["drift"])
        if bad:
            failures.append(tag(p))
        rows.append("  %s: vlim %.4f..%.4f; VOH live %.4f sticky %.4f; VOL live %.2e sticky %.2e; max live %.4f sticky %.4f V; Idd set/hold/clear/idle %.3f/%.3f/%.3f/%.3f uA; %s" % (
            (tag(p), r["vlim_lo"], r["vlim_hi"], r["voh_live"], r["voh_sticky"], r["vol_live"], r["vol_sticky"],
             r["max_live"], r["max_sticky"]) + tuple(r["idd"][s] for s in STATES) +
            ("within bounds" if not bad else "FAIL: " + ", ".join(bad),)))

    summary = []
    if seen:
        def span(label, f, fmt="%.4f"):
            lo, hi = min(seen, key=lambda p: f(seen[p], min)), max(seen, key=lambda p: f(seen[p], max))
            summary.append(("  %s: " + fmt + " (%s) .. " + fmt + " (%s)") % (
                label, f(seen[lo], min), tag(lo), f(seen[hi], max), tag(hi)))
        span("vlim V", lambda r, m: m(r["vlim_lo"], r["vlim_hi"]))
        span("VOH V (bound >= 1.44)", lambda r, m: m(r["voh_live"], r["voh_sticky"]))
        span("VOL V (bound <= 0.36)", lambda r, m: m(r["vol_live"], r["vol_sticky"]), "%.2e")
        span("maximum output V (bound <= 1.95)", lambda r, m: m(r["max_live"], r["max_sticky"]))
        span("supply current uA, all states", lambda r, m: m(r["idd"].values()), "%.3f")
        span("supply current uA, idle", lambda r, m: r["idd"]["idle"], "%.3f")

    agree = "no result"
    if REF_POINT in seen:
        got = dict(zip(("live", "sticky"), seen[REF_POINT]["dyn_max"]))
        ok = all(abs(got[n] - REF_MAX[n]) <= TOL_V for n in got)
        agree = "transient maxima live %.5f / sticky %.5f V vs record %.5f / %.5f V, tolerance %.3f V: %s" % (
            got["live"], got["sticky"], REF_MAX["live"], REF_MAX["sticky"], TOL_V, "agrees" if ok else "DISAGREES")
        if not ok:
            failures.append("agreement check")

    ctl = json.loads((work / "out" / "control" / "report.json").read_text())
    got = values(ctl["corners"][0])
    if got is None:
        die("negative control produced no result", 6)
    ctl_max = max(got["max_live"], got["max_sticky"])
    if ctl_max <= VMAX:
        die("negative control not detected: maximum %.4f V <= %.2f V" % (ctl_max, VMAX), 6)
    out = [
        "label: SIMULATED (not measured); BLOCK-LEVEL SCREEN, not spec row 10 evidence for the detector and not part of the full-grid evidence (#34); testbench sim/tb_flag_logic/run_screen.sh",
        "corner box: process %s x temperature %s C x detector supply %s V = %d points" % (
            "/".join(PROCS), "/".join(map(str, TEMPS)), "/".join(map(str, SUPPLIES)), len(POINTS)),
        "stimulus: design/flag_logic.spice alone; IDEAL SOURCES, no rail model; live_in / clr 0 -> supply, 0.2 ns edges; 100 fF on live and sticky (ASSUMPTION, spec row 10)",
        "static conditions (tran, 1 ns max step, each value the mean of the last %d ns of a state about 2 us long): set = live_in high, clr low (live and sticky high: VOH); hold = live_in low, clr low (sticky held high; live VOL); clear = live_in low, clr high (VOL); idle = live_in low, clr low after clear (VOL). vlim is the range over the four states. Idd is the whole block's current from vdd33, outputs loaded capacitively only." % WIN,
        "maximum output: transient maximum over the static run and over a separate 450 ns run of the tb_flag_logic part A sequence (0.02 ns step); reported separately from static VOH",
    ] + header("flag", envs, jobs, fleet) + ["results (%d of %d points):" % (len(rows), len(POINTS))] + rows + \
        ["range over %d points with results:" % len(seen)] + summary + [
        "negative control: limiter bypassed (vdd33 shorted to vlim in a scratch netlist), tt 27 C 3.30 V, one batch job of the same set (control, above): maximum output %.4f V > %.2f V -> the 1.95 V check fails, as required" % (ctl_max, VMAX),
        "agreement at tt 27 C 3.30 V with sim/tb_flag_logic/records/2026-12-23-tb_flag_logic-tt.txt: " + agree]
    return out, failures, incomplete


def main():
    a = sys.argv[1:]
    if CAPACITY not in ("spot", "on-demand"):
        die("CAPACITY must be spot or on-demand, got %r" % CAPACITY, 2)
    if len(a) == 3 and a[0] == "gen" and a[1] in NETLIST:
        gen(a[1], pathlib.Path(a[2]))
    elif len(a) == 2 and a[0] == "control":
        control(pathlib.Path(a[1]))
    elif len(a) == 3 and a[0] == "report" and a[1] in NETLIST:
        out, failures, incomplete = (report_filter if a[1] == "filter" else report_flag)(pathlib.Path(a[2]))
        out.append("screen result: " + ("every point has a result and is within bounds" if not failures and not incomplete
                   else "FAILURES: %s%s" % (", ".join(failures), " (and points without a result)" if incomplete else "")))
        print("\n".join(out))
        sys.exit(4 if incomplete else 7 if failures else 0)
    else:
        die("usage: see module docstring", 2)


if __name__ == "__main__":
    main()

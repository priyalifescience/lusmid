"""P51 scale and formats check (Stage 4). Everything here is FICTIONAL test data; a passing run is a self-check
result, not a certification.

Builds good packages of 10^4, 10^5 and 10^6 rows in a temp folder (builders in tests/helpers_p51.py, on top of the
test helpers) and runs `lusmid validate` on each, one child process per run, recording the wall time of the
validate call and the peak memory of the process:

  matrix       for each size and each table format (CSV, Parquet): the Level 1 package at Level 1, the Level 2
               public_reference package at Level 2, and the Level 3 package at Levels 1, 2 and 3 (the same data
               table at each level, so the cost of each level shows)
  multi        a Level 1 package with three related data tables (one CSV, two Parquet, two foreign keys)
  parquet_only the Level 3 package with every table in Parquet (data table and code list), at Levels 1, 2 and 3
  paths        the Level 3 Parquet package and the Level 2 CSV package copied to a path with spaces and non-ASCII
               (Prüf daten/ünïcødé 数据/...), also with a non-ASCII package folder name
  determinism  the same input run twice from two different absolute paths (same folder name) and once more in the
               first path after its report was written: report_content_sha256 must be equal; any difference in the
               reports is listed by key

Peak memory is the peak private commit of the child process (Windows PeakPagefileUsage; ru_maxrss elsewhere), so
it includes the Python interpreter and the imported libraries (about 0.1 GB, "baseline" in the results).

Run: python scripts/scale_check.py [--sizes 10000,100000,1000000] [--keep]
Results: build/SCALE_RESULTS.md (written by hand from the json) and build/scale_results.json.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

ODD_PARENT = os.path.join("Prüf daten", "ünïcødé 数据")


def peak_memory():
    """Peak private memory of this process in bytes."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (k, ctypes.c_size_t) for k in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                               "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                               "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        k32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
        return int(pmc.PeakPagefileUsage)
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


# ---- child processes -------------------------------------------------------------------------------------------

def child_build(kind, fmt, n, folder):
    import helpers_p51 as hp
    t = time.perf_counter()
    b = {"l1": hp.make_l1, "multi": hp.make_multi, "l2": hp.make_l2, "l3": hp.make_l3}[kind](folder, n, fmt)
    qms = getattr(b, "qms_index", None) if not isinstance(b, dict) else None
    return {"build_s": round(time.perf_counter() - t, 2), "qms": qms, "peak_mb": round(peak_memory() / 2 ** 20)}


def child_validate(folder, level, qms, out):
    from lusmid.cli import validate
    from lusmid import checks  # noqa: F401  (imports outside the timed call)
    base = peak_memory()
    t = time.perf_counter()
    rep, code = validate(folder, level=level, quiet=True, qms_index=qms or None, out=out or None)
    wall = time.perf_counter() - t
    by = {}
    for c in rep["checks"]:
        by.setdefault(c["status"], []).append(c["id"])
    l3 = rep.get("level3") if isinstance(rep.get("level3"), dict) else {}
    return {"validate_s": round(wall, 2), "peak_mb": round(peak_memory() / 2 ** 20), "baseline_mb":
            round(base / 2 ** 20), "exit": code, "level_confirmed": rep["level_confirmed"],
            "level3_would_confirm": l3.get("would_confirm"), "fail": by.get("fail", []), "warn": by.get("warn", []),
            "internal": [c["id"] for c in rep["checks"] if str(c.get("reason", "")).startswith("internal")],
            "report_content_sha256": rep["report_content_sha256"]}


def child_init(fmt, n, folder):
    """`lusmid init` on one data file of n rows (the Level 1 table)."""
    import helpers_p51 as hp
    from lusmid.init import init
    os.makedirs(folder, exist_ok=True)
    src = os.path.join(folder, f"batches.{fmt}")
    with open(src, "wb") as f:
        f.write(hp.l1_data(n, fmt))
    base = peak_memory()
    t = time.perf_counter()
    out, notes = init(src, os.path.join(folder, "draft"), "fictional-batches")
    return {"init_s": round(time.perf_counter() - t, 2), "peak_mb": round(peak_memory() / 2 ** 20),
            "baseline_mb": round(base / 2 ** 20), "notes": len(notes)}


def conformance_runs(conf):
    """[(run id, folder, options)] for every fixture run of the four conformance suites under `conf`."""
    out = []
    for sub, key in (("", "fixtures"), ("level2", "fixtures"), ("level3", "fixtures"), ("level3c", "runs")):
        d = os.path.join(conf, sub) if sub else conf
        with open(os.path.join(d, "expected.json"), encoding="utf-8") as f:
            exp = json.load(f)
        for e in exp[key]:
            rel = e.get("development") or f"fixtures/{e['fixture']}"
            opts = {k: (os.path.join(d, *v.split("/")) if k in ("qms_index", "previous", "custody_env") else v)
                    for k, v in (e.get("options") or {}).items()}
            out.append((f"{sub or 'level1'}/{e.get('run') or e['fixture']}", os.path.join(d, *rel.split("/")), opts))
    return out


def child_sweep(conf):
    """report_content_sha256 of every conformance run, in this process (its own hash seed)."""
    from lusmid.cli import validate
    out = {}
    for rid, folder, opts in conformance_runs(conf):
        rep, code = validate(folder, quiet=True, **opts)
        out[rid] = [rep["report_content_sha256"], code]
    return {"runs": out}


def run_child(*args, timeout=7200, hashseed=None):
    """Run this script as a child; returns its json result or {'error': ...}."""
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), PYTHONIOENCODING="utf-8")
    if hashseed is not None:
        env["PYTHONHASHSEED"] = str(hashseed)
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", json.dumps(args)], capture_output=True,
                       timeout=timeout, env=env, encoding="utf-8", errors="replace")
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("{")]
    if p.returncode != 0 or not lines:
        return {"error": f"child exit {p.returncode}: {(p.stderr or p.stdout)[-1500:]}"}
    return json.loads(lines[-1])


# ---- the checks --------------------------------------------------------------------------------------------------

def build(base, kind, fmt, n, name="pkg"):
    folder = os.path.join(base, f"{kind}_{fmt}_{n}", name)
    os.makedirs(os.path.dirname(folder), exist_ok=True)
    r = run_child("build", kind, fmt, n, folder)
    r["folder"] = folder
    return r


def validate(folder, level, qms=None, out=None):
    return run_child("validate", folder, level, qms, out)


def log(*a):
    print(*a, flush=True)


def copy_package(folder, qms, dest):
    """Copy a package (and its QMS index and meta file beside it) to dest; returns the new qms path."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copytree(folder, dest)
    if not qms:
        return None
    new = os.path.join(os.path.dirname(dest), os.path.basename(dest) + "_qms_index.csv")
    shutil.copyfile(qms, new)
    meta = os.path.splitext(qms)[0] + ".meta.json"
    if os.path.isfile(meta):
        shutil.copyfile(meta, os.path.splitext(new)[0] + ".meta.json")
    return new


def report_diff(a, b, prefix=""):
    """Keys (dotted) whose values differ between two report dicts."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += report_diff(a.get(k), b.get(k), f"{prefix}{k}.")
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += report_diff(x, y, f"{prefix}{i}.")
        return out
    return [] if a == b else [prefix.rstrip(".")]


def load_report(out):
    with open(os.path.join(out, "conformance_report.json"), encoding="utf-8") as f:
        return json.load(f)


EXPECTED_VOLATILE = {"run_at_utc", "report_sha256", "validator.sha256", "validator.dependencies"}


def determinism(base, kind, fmt, n, level):
    """Same input, two absolute paths (same folder name), plus a rerun in place after the report was written, plus
    a copy whose folder name differs. Returns a result dict."""
    b = build(base, kind, fmt, n)
    if "error" in b:
        return {"error": b["error"]}
    a_dir, qms = b["folder"], b.get("qms")
    b_dir = os.path.join(base, ODD_PARENT, "second copy", "pkg")
    b_qms = copy_package(a_dir, qms, b_dir)
    c_dir = os.path.join(base, ODD_PARENT, "ünïcødé 数据 pkg")
    c_qms = copy_package(a_dir, qms, c_dir)
    outs = {k: os.path.join(base, "reports", f"{kind}_{fmt}_{k}") for k in ("a", "b", "a_again", "renamed")}
    runs = {"a": validate(a_dir, level, qms, outs["a"]),
            "b": validate(b_dir, level, b_qms, outs["b"])}
    # rerun in place with the report written into the package root (spec 5.2 default), then once more
    runs["a_in_root_1"] = validate(a_dir, level, qms, a_dir)
    runs["a_again"] = validate(a_dir, level, qms, outs["a_again"])
    runs["renamed"] = validate(c_dir, level, c_qms, outs["renamed"])
    res = {"kind": kind, "fmt": fmt, "rows": n, "level": level, "paths": {"a": a_dir[len(base):],
                                                                           "b": b_dir[len(base):],
                                                                           "renamed": c_dir[len(base):]}}
    errors = {k: v["error"] for k, v in runs.items() if "error" in v}
    if errors:
        res["error"] = errors
        return res
    h = {k: v["report_content_sha256"] for k, v in runs.items()}
    res["content_sha256"] = h
    reps = {k: load_report(outs[k]) for k in ("a", "b", "a_again", "renamed")}
    res["same_path_twice_equal"] = h["a"] == h["a_again"] == h["a_in_root_1"]
    res["two_paths_equal"] = h["a"] == h["b"]
    res["diff_two_paths"] = [k for k in report_diff(reps["a"], reps["b"]) if k not in EXPECTED_VOLATILE]
    res["diff_same_path"] = [k for k in report_diff(reps["a"], reps["a_again"]) if k not in EXPECTED_VOLATILE]
    res["diff_renamed"] = [k for k in report_diff(reps["a"], reps["renamed"]) if k not in EXPECTED_VOLATILE]
    res["exit"] = {k: v["exit"] for k, v in runs.items()}
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", default="10000,100000,1000000")
    ap.add_argument("--small", type=int, default=9600, help="rows for the parquet_only, multi, paths and "
                                                            "determinism runs")
    ap.add_argument("--only", default="matrix,init,multi,parquet_only,paths,determinism,hashseed")
    ap.add_argument("--keep", action="store_true", help="keep the temp folder")
    ap.add_argument("--json", default=os.path.join(ROOT, "build", "scale_results.json"))
    ap.add_argument("--child", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.child:
        args = json.loads(a.child)
        fn = {"build": child_build, "validate": child_validate, "sweep": child_sweep, "init": child_init}[args[0]]
        print(json.dumps(fn(*args[1:])))
        return 0
    sizes = [int(s) for s in a.sizes.split(",") if s]
    only = set(a.only.split(","))
    # a temp folder whose own path has a space, so every run also crosses one
    base = tempfile.mkdtemp(prefix="lusmid p51 scale ")
    t0 = time.time()
    res = {"suite": "LUSMID P51 scale and formats (FICTIONAL packages; self-check results, not certifications)",
           "python": sys.version.split()[0], "platform": sys.platform, "cpu_count": os.cpu_count(),
           "memory_measure": "peak private commit of the validate child process (MB), interpreter included",
           "matrix": [], "multi": [], "parquet_only": [], "paths": [], "determinism": [], "hashseed": [], "init": []}

    def record(section, entry):
        res[section].append(entry)
        log(json.dumps(entry))

    def row(kind, fmt, n, level, b, v):
        e = {"package": kind, "format": fmt, "rows": n, "level": level, "build_s": b.get("build_s")}
        e.update({k: v.get(k) for k in ("validate_s", "peak_mb", "baseline_mb", "exit", "level_confirmed",
                                         "level3_would_confirm", "fail", "warn", "internal", "error")
                  if v.get(k) is not None})
        return e

    try:
        if "matrix" in only:
            for n in sizes:
                for fmt in ("csv", "parquet"):
                    for kind, levels in (("l1", ["1"]), ("l2", ["2"]), ("l3", ["1", "2", "3"])):
                        b = build(base, kind, fmt, n)
                        if "error" in b:
                            record("matrix", {"package": kind, "format": fmt, "rows": n, "error": b["error"]})
                            continue
                        for lv in levels:
                            record("matrix", row(kind, fmt, n, lv, b, validate(b["folder"], lv, b.get("qms"))))
                        shutil.rmtree(os.path.dirname(b["folder"]), ignore_errors=True)
        if "init" in only:
            for n in sizes:
                for fmt in ("csv", "parquet"):
                    folder = os.path.join(base, f"init_{fmt}_{n}")
                    r = run_child("init", fmt, n, folder)
                    record("init", dict({"format": fmt, "rows": n}, **r))
                    shutil.rmtree(folder, ignore_errors=True)
        if "multi" in only:
            for n in sorted({a.small} | {s for s in sizes if s <= 100000}):
                for fmt in ("csv", "parquet", "mixed"):
                    b = build(base, "multi", fmt, n)
                    v = validate(b["folder"], "1") if "error" not in b else b
                    record("multi", row("multi", fmt, n, "1", b, v))
        if "parquet_only" in only:
            b = build(base, "l3", "parquet", a.small)
            for lv in ("1", "2", "3"):
                v = validate(b["folder"], lv, b.get("qms")) if "error" not in b else b
                record("parquet_only", row("l3", "parquet", a.small, lv, b, v))
        if "paths" in only:
            for kind, fmt, lv in (("l3", "parquet", "3"), ("l2", "csv", "2"), ("multi", "mixed", "1")):
                b = build(base, kind, fmt, a.small)
                for name in ("pkg", "ünïcødé 数据 pkg"):
                    dest = os.path.join(base, ODD_PARENT, f"{kind} {fmt}", name)
                    q = copy_package(b["folder"], b.get("qms"), dest)
                    v = validate(dest, lv, q)
                    e = row(kind, fmt, a.small, lv, b, v)
                    e["path"] = dest[len(base):]
                    record("paths", e)
        if "determinism" in only:
            for kind, fmt, lv in (("l1", "parquet", "1"), ("l2", "csv", "2"), ("l3", "parquet", "3"),
                                  ("l3", "csv", "3")):
                record("determinism", determinism(os.path.join(base, f"det_{kind}_{fmt}"), kind, fmt, a.small, lv))
        if "hashseed" in only:
            # every conformance run (good and broken packages, every level) in two processes with different hash
            # seeds, the second on a copy of the conformance tree under the non-ASCII path
            conf = os.path.join(ROOT, "conformance")
            copy = os.path.join(base, ODD_PARENT, "conformance")
            shutil.copytree(conf, copy)
            r1 = run_child("sweep", conf, hashseed=1)
            r2 = run_child("sweep", copy, hashseed=2)
            if "error" in r1 or "error" in r2:
                record("hashseed", {"error": r1.get("error") or r2.get("error")})
            else:
                differ = sorted(k for k in r1["runs"] if r1["runs"][k] != r2["runs"].get(k))
                record("hashseed", {"runs": len(r1["runs"]), "hash_seeds": [1, 2], "differ": differ,
                                    "exit_codes": {str(c): sum(1 for v in r1["runs"].values() if v[1] == c)
                                                   for c in sorted({v[1] for v in r1["runs"].values()})}})
    finally:
        res["seconds"] = round(time.time() - t0, 1)
        if a.json:
            with open(a.json, "w", encoding="utf-8", newline="\n") as f:
                json.dump(res, f, indent=1, ensure_ascii=False)
                f.write("\n")
        if not a.keep:
            shutil.rmtree(base, ignore_errors=True)
        else:
            log(f"kept {base}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

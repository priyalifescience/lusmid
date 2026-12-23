"""Assemble the self-hosted LUSMID checker in checker/site/lusmid-check/.
Usage (from the repository root): python checker/build_site.py
Before the first build: in checker/, run `npm install` and `node cache_pyodide.mjs`, and download the wheels listed in
wheels.txt into checker/wheels/ (see checker/README.md). Everything is served from your own site: no CDN, no outside calls."""
import hashlib, io, json, os, shutil, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "site", "lusmid-check")
PYO = os.path.join(HERE, "node_modules", "pyodide")
LUSMID = os.path.abspath(os.path.join(HERE, ".."))
NEED = ["jsonschema", "pyyaml", "micropip", "packaging", "pyarrow"]
CORE = ["pyodide.js", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json", "pyodide.mjs"]

shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(os.path.join(OUT, "py"))
os.makedirs(os.path.join(OUT, "wheels"))

# 1. Pyodide core + the packages we need (with their dependencies), from the npm package cache
lock = json.load(open(os.path.join(PYO, "pyodide-lock.json"), encoding="utf-8"))
norm = lambda s: s.lower().replace("_", "-")
pk = {norm(k): v for k, v in lock["packages"].items()}
seen, todo = set(), list(NEED)
while todo:
    n = norm(todo.pop())
    if n in seen:
        continue
    seen.add(n)
    todo += pk[n]["depends"]
for f in CORE:
    shutil.copy2(os.path.join(PYO, f), os.path.join(OUT, "py", f))
missing = []
for n in sorted(seen):
    fn = pk[n]["file_name"]
    src = os.path.join(PYO, fn)
    if not os.path.exists(src):
        missing.append(fn)
        continue
    data = open(src, "rb").read()
    if hashlib.sha256(data).hexdigest() != pk[n]["sha256"]:
        sys.exit(f"hash mismatch: {fn}")
    open(os.path.join(OUT, "py", fn), "wb").write(data)
if missing:
    sys.exit("missing package files (run `node cache_pyodide.mjs` in checker/ once to cache them): " + ", ".join(missing))

# 2. pure-Python wheels for the catalogue (DCAT SHACL) check
want = dict(l.split()[::-1] for l in open(os.path.join(HERE, "wheels.txt"), encoding="utf-8") if l.strip() and not l.startswith("#"))
wheels = sorted(want)
for w in wheels:
    p = os.path.join(HERE, "wheels", w)
    if not os.path.exists(p):
        sys.exit(f"missing wheel {w}: download the wheels listed in wheels.txt into checker/wheels/ (see checker/README.md)")
    if hashlib.sha256(open(p, "rb").read()).hexdigest() != want[w]:
        sys.exit(f"hash mismatch: {w}")
    shutil.copy2(os.path.join(HERE, "wheels", w), os.path.join(OUT, "wheels", w))

# 3. LUSMID source (code + data only) and the fictional example
def zipdir(root, arc_root, keep):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for d, dirs, fs in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x != "__pycache__")
            for f in sorted(fs):
                p = os.path.join(d, f)
                if keep(p):
                    z.write(p, arc_root + "/" + os.path.relpath(p, root).replace(os.sep, "/"))
    return buf.getvalue()

src = zipdir(os.path.join(LUSMID, "src", "lusmid"), "lusmid", lambda p: not p.endswith((".pyc",)))
ex = zipdir(os.path.join(LUSMID, "examples", "fictional_tablet_plant"), "fictional_tablet_plant", lambda p: True)
sh = hashlib.sha256(src).hexdigest()[:12]
open(os.path.join(OUT, f"lusmid_src.{sh}.zip"), "wb").write(src)
open(os.path.join(OUT, "example_tablet_plant.zip"), "wb").write(ex)
shutil.copy2(os.path.join(LUSMID, "examples", "fictional_tablet_plant_qms_index.csv"), os.path.join(OUT, "example_qms_index.csv"))
shutil.copy2(os.path.join(LUSMID, "examples", "fictional_tablet_plant_qms_index.meta.json"), os.path.join(OUT, "example_qms_index.meta.json"))

sys.path.insert(0, os.path.join(LUSMID, "src"))
import lusmid  # noqa: E402

manifest = {"version": lusmid.__version__, "lusmid_zip": f"lusmid_src.{sh}.zip", "example_zip": "example_tablet_plant.zip", "example_qms": "example_qms_index.csv", "example_qms_meta": "example_qms_index.meta.json", "example_qms_export": "example_qms_export.csv",
            "wheels": wheels, "pyodide": lock["info"]}
json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8"), indent=1)

# 4. page files; build stamp = hash of the page code + LUSMID source, used to bust caches
h = hashlib.sha256(src)
# review tools: fictional sample files and the Level 1 conformance cases for the qualification kit
TOOL_SAMPLES = {
    "reconcile": {"inputs": {"before": ["batches_before_migration.csv"], "after": ["batches_after_migration.csv"]},
                  "options": {"key": ["Batch"]}},
    "audit_review": {"inputs": {"trail": ["cds_audit_trail_export.csv"]}, "options": {"result_fields": "Result, Assay, Peak area"}},
    "testdata": {"inputs": {"train": ["train.csv"], "test": ["test.csv"]},
                 "options": {"key": ["Batch"], "group": "Product", "label": "Risk label", "generated": "Synthetic"}},
    "exchange": {"inputs": {"files": ["deviations.csv", "test_results.csv"]},
                 "options": {"mode": "make", "sender": "CDMO B (fictional)", "receiver": "Sponsor A (fictional)",
                             "agreement": "QA-AGR-0012", "purpose": "Monthly deviation and results exchange",
                             "record_type": "deviation", "key": "Deviation ID", "prepared_by": "U-201"}},
    "qualify": {"inputs": {}, "options": {"site": "Fictional Pharma Ltd", "risk": "medium"}},
}
shutil.rmtree(os.path.join(OUT, "samples"), ignore_errors=True)
for mod, spec in TOOL_SAMPLES.items():
    for files in spec["inputs"].values():
        for f in files:
            os.makedirs(os.path.join(OUT, "samples", mod), exist_ok=True)
            shutil.copy2(os.path.join(HERE, "src", "tool_samples", mod, f), os.path.join(OUT, "samples", mod, f))
manifest["tool_samples"] = TOOL_SAMPLES
cbuf = io.BytesIO()
with zipfile.ZipFile(cbuf, "w", zipfile.ZIP_DEFLATED) as z:
    croot = os.path.join(LUSMID, "conformance")
    for d, dirs, fs in os.walk(croot):
        rel = os.path.relpath(d, croot).replace(os.sep, "/")
        if rel.split("/")[0] in ("level2", "level3", "level3c", "use_gate"):
            continue
        dirs.sort()
        for f in sorted(fs):
            if "conformance_report" in f:
                continue
            p = os.path.join(d, f)
            z.write(p, "conformance/" + os.path.relpath(p, croot).replace(os.sep, "/"))
csha = hashlib.sha256(cbuf.getvalue()).hexdigest()[:12]
for old in [x for x in os.listdir(OUT) if x.startswith("conformance_l1.")]:
    os.remove(os.path.join(OUT, old))
open(os.path.join(OUT, f"conformance_l1.{csha}.zip"), "wb").write(cbuf.getvalue())
manifest["conformance_zip"] = f"conformance_l1.{csha}.zip"

for f in ("index.html", "app.css", "app.js", "worker.js", "example_qms_export.csv"):
    shutil.copy2(os.path.join(HERE, "src", f), os.path.join(OUT, f))
    h.update(open(os.path.join(OUT, f), "rb").read())
build = h.hexdigest()[:12]
manifest["build"] = build
json.dump(manifest, open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8"), indent=1)
idx = os.path.join(OUT, "index.html")
t = open(idx, encoding="utf-8").read()
for f in ("app.css", "app.js"):
    t = t.replace(f'"{f}"', f'"{f}?v={build}"')
open(idx, "w", encoding="utf-8").write(t)


# 5. third-party notice: every bundled wheel with its licence from METADATA, plus Pyodide itself
rows = ["LUSMID checker: third-party software bundled on this page", "",
        f"Pyodide {lock['info'].get('version', '')} (Python {lock['info'].get('python', '')} for WebAssembly), MPL-2.0, https://pyodide.org", ""]
for d in ("py", "wheels"):
    for w in sorted(os.listdir(os.path.join(OUT, d))):
        if not w.endswith(".whl"):
            continue
        with zipfile.ZipFile(os.path.join(OUT, d, w)) as z:
            meta = next(n for n in z.namelist() if n.endswith(".dist-info/METADATA"))
            m = z.read(meta).decode("utf-8", "replace").split("\n\n")[0]
        get = lambda k: next((l.split(":", 1)[1].strip() for l in m.splitlines() if l.lower().startswith(k.lower() + ":")), "")
        lic = get("License-Expression") or get("License")
        if not lic or len(lic) > 80:
            lic = "; ".join(l.split("::")[-1].strip() for l in m.splitlines() if l.startswith("Classifier: License ::")) or (lic[:80] + "...")
        rows.append(f"{get('Name')} {get('Version')}: {lic}  {get('Home-page') or ''}".rstrip())
rows += ["", "LUSMID itself: see https://github.com/priyalifescience/lusmid (LICENSE, NOTICE, THIRD_PARTY_NOTICES.md)."]
open(os.path.join(OUT, "THIRD_PARTY.txt"), "w", encoding="utf-8").write("\n".join(rows) + "\n")
print("\n".join(rows))

tot = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
print(f"built {OUT}: {sum(len(fs) for _, _, fs in os.walk(OUT))} files, {tot/1e6:.1f} MB; packages {len(seen)}")

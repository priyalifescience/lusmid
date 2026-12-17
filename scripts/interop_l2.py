"""P27 outside tools test, Level 2: do common outside tools read the Level 2 files the way the spec intends?

No LUSMID code is used to read or check the files. Each part uses the outside tool directly:

1. dcat.jsonld (public packages): rdflib JSON-LD parser, offline; counts, checksum, licence, media type,
   lusmid:packageHash; an independent pySHACL run against the vendored DCAT-AP 3.0.1 shapes (5.8.3).
2. odcs.yaml (internal/restricted packages): PyYAML + jsonschema against the vendored ODCS v3.2.0 JSON Schema;
   the official `datacontract` CLI (`lint`) and the official ODCS pydantic model (round trip) when available (5.8.2).
3. provenance.json: a small mapping in this file turns it into PROV-O RDF; rdflib loads it; the mapping is read
   back and compared with the original; the `prov` package reads the RDF and the raw file (9.2).
4. quality.json: claims mapped to dqv:QualityMeasurement in rdflib; DQV gaps listed (10.5 R10-04, R5-28).
5. dictionary.csv, exclusions.csv, evidence/retention_inputs.csv: pandas and DuckDB, rows and columns.
6. Stage 1 table loads rerun through scripts/interop_check.py (pandas, DuckDB, HF datasets, mlcroissant,
   Frictionless).

Offline. `datacontract-cli` pins python-dateutil<3 through botocore and would downgrade the project venv, so it is
looked for in the current environment first and then in the venv named by LUSMID_DATACONTRACT_VENV (a separate,
throwaway venv). Neither found = that part is skipped and recorded.

Output: build/INTEROP_RESULTS.md (Stage 1 table, then a Level 2 section) and build/interop_results.json
(key "level2").

    .venv/Scripts/python scripts/interop_l2.py [--out build]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"
EXAMPLES = ["airmid_cso_pharma_exports", "fictional_tablet_plant"]
VENDOR = ROOT / "src" / "lusmid" / "data" / "schemas" / "vendor"  # vendored outside files only, not lusmid code
LUS = "https://w3id.org/lusmid/terms/0.1/"

LOADS, NOTES, FAILS, SKIP = "loads", "loads with notes", "fails", "skipped"

# Column lists named by the spec (R5-31, R9-05, 6.9 / L2-11).
VIEW_COLUMNS = {
    "dictionary.csv": ["table", "field", "position", "title", "description", "type", "format", "unit", "currency",
                       "constraints", "categories", "missing_meaning", "vocabulary", "origin", "alcoa_role",
                       "subgroup", "personal"],
    "exclusions.csv": ["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at",
                       "retained_in", "table"],
    "evidence/retention_inputs.csv": ["batch_id", "expiry_date", "qp_certification_date", "last_trial_end_date",
                                      "note"],
}


def has(mod):
    return importlib.util.find_spec(mod) is not None


def ver(dist):
    try:
        from importlib.metadata import version
        return version(dist)
    except Exception:  # noqa: BLE001
        return "not installed"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def item(test, package, file, tool, result, notes=None, counts=None, evidence=None):
    return {"test": test, "package": package, "file": file, "tool": tool, "result": result,
            "notes": notes or [], "counts": counts or {}, "evidence": evidence or []}


def package_hashes(pkg: Path):
    """lusmid:packageHash as written in each view, plus datapackage.json's lusmid.package_hash."""
    out = {}
    dp = json.loads((pkg / "datapackage.json").read_text(encoding="utf-8"))
    out["datapackage.json lusmid.package_hash"] = dp.get("lusmid", {}).get("package_hash")
    for name in ("croissant.json", "dcat.jsonld"):
        if (pkg / name).exists():
            out[name] = json.loads((pkg / name).read_text(encoding="utf-8")).get("lusmid:packageHash")
    if (pkg / "odcs.yaml").exists():
        import yaml
        d = yaml.safe_load((pkg / "odcs.yaml").read_text(encoding="utf-8"))
        out["odcs.yaml"] = next((c.get("value") for c in d.get("customProperties", [])
                                 if c.get("property") == "lusmid:packageHash"), None)
    return out


# =============================================================== 1. DCAT
def remote_contexts(x, out):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ("@context", "@import"):
                for c in (v if isinstance(v, list) else [v]):
                    if isinstance(c, str):
                        out.append(c)
                    else:
                        remote_contexts(c, out)
            else:
                remote_contexts(v, out)
    elif isinstance(x, list):
        for v in x:
            remote_contexts(v, out)
    return out


def test_dcat(pkg: Path):
    path = pkg / "dcat.jsonld"
    if not path.exists():
        return []
    import rdflib
    from rdflib.namespace import DCAT, DCTERMS, RDF, XSD
    SPDX = rdflib.Namespace("http://spdx.org/rdf/terms#")
    L = rdflib.Namespace(LUS)
    doc = json.loads(path.read_text(encoding="utf-8"))
    notes, ev = [], []
    remote = remote_contexts(doc, [])
    if remote:  # recorded, never fetched
        return [item("1 DCAT JSON-LD", pkg.name, "dcat.jsonld", f"rdflib {ver('rdflib')}", FAILS,
                     [f"@context given by URL ({remote[0]}): needs network, not fetched"])]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        g = rdflib.Graph().parse(data=json.dumps(doc), format="json-ld")
    datasets = list(g.subjects(RDF.type, DCAT.Dataset))
    dists = list(g.subjects(RDF.type, DCAT.Distribution))
    dp = json.loads((pkg / "datapackage.json").read_text(encoding="utf-8"))
    by_path = {r.get("path"): r for r in dp["resources"]}
    counts = {"triples": len(g), "dcat:Dataset": len(datasets), "dcat:Distribution": len(dists),
              "dqv:QualityMeasurement": len(list(g.subjects(RDF.type, rdflib.URIRef("http://www.w3.org/ns/dqv#QualityMeasurement"))))}
    ok = len(datasets) == 1 and len(dists) >= 1
    if not ok:
        notes.append(f"expected 1 Dataset and >=1 Distribution, got {len(datasets)} / {len(dists)}")
    for d in dists:
        lp = g.value(d, L.path)
        rel = str(lp) if lp is not None else None
        f = pkg / rel if rel else None
        # checksum
        cks = g.value(d, SPDX.checksum)
        alg = g.value(cks, SPDX.algorithm) if cks is not None else None
        val = g.value(cks, SPDX.checksumValue) if cks is not None else None
        if alg != SPDX.checksumAlgorithm_sha256:
            ok = False
            notes.append(f"{rel}: spdx:algorithm is {alg}, expected spdx:checksumAlgorithm_sha256")
        if val is None or val.datatype != XSD.hexBinary:
            ok = False
            notes.append(f"{rel}: spdx:checksumValue missing or not xsd:hexBinary")
        elif f is not None and f.exists():
            real = sha256_file(f)
            declared = str(by_path.get(rel, {}).get("hash", "")).removeprefix("sha256:")
            ev.append(f"{rel}: checksumValue {str(val)[:12]}..., file {real[:12]}..., datapackage {declared[:12]}...")
            if str(val).lower() != real or declared != real:
                ok = False
                notes.append(f"{rel}: checksum differs from the file or the datapackage hash")
        bs = g.value(d, DCAT.byteSize)
        if f is not None and f.exists() and bs is not None:
            if int(bs.toPython()) != f.stat().st_size:
                ok = False
                notes.append(f"{rel}: dcat:byteSize {bs} but file has {f.stat().st_size} bytes")
            elif bs.datatype != XSD.nonNegativeInteger:
                notes.append(f"{rel}: dcat:byteSize datatype {bs.datatype}")
        # licence on the Distribution, not the Dataset (R5-27)
        lic = list(g.objects(d, DCTERMS.license))
        if len(lic) != 1:
            ok = False
            notes.append(f"{rel}: {len(lic)} dct:license on the Distribution, expected 1")
        else:
            ev.append(f"{rel}: dct:license <{lic[0]}>")
            if str(lic[0]).startswith("https://spdx.org/licenses/") and str(lic[0]).endswith(".html"):
                notes.append(f"{rel}: dct:license is the SPDX HTML page <{lic[0]}>, not the SPDX licence IRI "
                             f"<http://spdx.org/licenses/{str(lic[0]).rsplit('/', 1)[-1][:-5]}> nor the EU licence "
                             "table IRI; an outside catalogue matching licences by IRI will not recognise it "
                             "(no vendored shape tests the IRI)")
        for ds in datasets:
            if list(g.objects(ds, DCTERMS.license)):
                notes.append("dct:license also on the Dataset (R5-27 places it on Distributions)")
        mt = g.value(d, DCAT.mediaType)
        if mt is None:
            notes.append(f"{rel}: no dcat:mediaType")
        else:
            ev.append(f"{rel}: dcat:mediaType <{mt}>")
            if str(mt).startswith("https://www.iana.org/assignments/media-types/"):
                notes.append(f"{rel}: dcat:mediaType uses the https:// form <{mt}>; DCAT-AP examples and EU "
                             "catalogues use http://www.iana.org/assignments/media-types/... (from memory, not "
                             "checked offline); an IRI match across catalogues would miss it")
        if g.value(d, DCAT.accessURL) is None:
            ok = False
            notes.append(f"{rel}: no dcat:accessURL (mandatory in DCAT-AP 3.0.1)")
    # lusmid:packageHash triple (R5-14)
    ph = [str(o) for s in datasets for o in g.objects(s, L.packageHash)]
    hashes = package_hashes(pkg)
    counts["lusmid:packageHash triples"] = len(ph)
    if len(ph) != 1:
        ok = False
        notes.append(f"{len(ph)} lusmid:packageHash triples on the Dataset, expected 1")
    elif len({v for v in hashes.values() if v}) != 1 or ph[0] not in hashes.values():
        ok = False
        notes.append(f"lusmid:packageHash differs between views: {hashes}")
    else:
        ev.append(f"lusmid:packageHash {ph[0][:12]}... is the same in {', '.join(k for k, v in hashes.items() if v)}")
    # access rights and conformsTo (R5-26)
    for ds in datasets:
        ar = g.value(ds, DCTERMS.accessRights)
        if ar is None or not str(ar).startswith("http://publications.europa.eu/resource/authority/access-right/"):
            ok = False
            notes.append(f"dct:accessRights {ar} not from the EU Access Rights table")
        ct = [str(o) for o in g.objects(ds, DCTERMS.conformsTo)]
        if not any(c.startswith("https://w3id.org/lusmid/spec/") for c in ct):
            ok = False
            notes.append("Dataset dct:conformsTo lacks the LUSMID spec IRI")
    result = FAILS if not ok else (NOTES if notes else LOADS)
    out = [item("1 DCAT JSON-LD", pkg.name, "dcat.jsonld", f"rdflib {ver('rdflib')}", result, notes, counts, ev)]
    out.append(shacl_independent(pkg, g))
    return out


def shacl_independent(pkg: Path, data):
    """pySHACL directly on the vendored SEMIC files; RDFS inference on (lusmid's P1-CAT-01 runs with none)."""
    if not has("pyshacl"):
        return item("1b DCAT-AP SHACL", pkg.name, "dcat.jsonld", "pySHACL", SKIP, ["pyshacl not installed"])
    import pyshacl
    import rdflib
    SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    base = VENDOR / "dcat-ap-3.0.1"
    ont = rdflib.Graph()
    for f in sorted((base / "imports").iterdir()):
        fmt = "xml" if f.suffix in (".rdf", ".xml") else "turtle"
        ont.parse(f, format=fmt)
    sets = {"mandatory (shapes.ttl)": ["shapes.ttl"], "range (range.ttl)": ["range.ttl"],
            "recommended (shapes_recommended.ttl)": ["shapes_recommended.ttl"]}
    counts, notes, bad = {}, [], False

    def label_of(dg, node):
        if isinstance(node, rdflib.URIRef):
            return f"<{node}>"
        types = sorted(str(t).rsplit("/", 1)[-1].replace("#", ":") for t in dg.objects(node, rdflib.RDF.type))
        parent = sorted({str(p).rsplit("/", 1)[-1].replace("#", ":") for _, p in dg.subject_predicates(node)})
        return f"[{', '.join(types) or 'node'} under {', '.join(parent) or '?'}]"

    seen, own = set(), set(data.subjects())
    for label, files in sets.items():
        sg = rdflib.Graph()
        for f in files:
            sg.parse(base / "shacl" / f, format="turtle")
        # "none" is how the SEMIC shapes are meant to run; "rdfs" adds the subclass/subproperty closure
        for inference in ("none", "rdfs"):
            dg = rdflib.Graph()
            dg += data  # own copy, validated in place, so result focus nodes can be looked up in it
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                conforms, res, _ = pyshacl.validate(dg, shacl_graph=sg, ont_graph=ont, inference=inference,
                                                    allow_warnings=True, abort_on_first=False, meta_shacl=False,
                                                    do_owl_imports=False, inplace=True)
            by_sev = {}
            for r in res.subjects(rdflib.RDF.type, SH.ValidationResult):
                if res.value(r, SH.focusNode) not in own:  # pySHACL mixes the vocabulary graphs into the data;
                    continue                                 # results on their own nodes are not about this file
                sev = str(res.value(r, SH.resultSeverity)).rsplit("#", 1)[-1]
                by_sev[sev] = by_sev.get(sev, 0) + 1
                path = str(res.value(r, SH.resultPath)).rsplit("/", 1)[-1].replace("#", ":")
                comp = str(res.value(r, SH.sourceConstraintComponent)).rsplit("#", 1)[-1]
                key = (label, sev, label_of(dg, res.value(r, SH.focusNode)), path, comp)
                if key in seen:
                    continue
                seen.add(key)
                msg = f"{label}, inference {inference}: {sev} on {key[2]} {path} ({comp})"
                if sev == "Violation" and "recommended" not in label:
                    if inference == "none":
                        bad = True
                    elif path == "format" and comp == "MaxCountConstraintComponent":
                        msg += (": dcat:mediaType is rdfs:subPropertyOf dct:format in the vendored dcat2.ttl, so "
                                "RDFS inference gives a Distribution with both dct:format and dcat:mediaType two "
                                "dct:format values; any DCAT-AP Distribution giving both trips this, not a LUSMID "
                                "generator error")
                notes.insert(0, msg) if sev == "Violation" else notes.append(msg)
            counts[f"{label} / inference {inference}"] = by_sev or "conforms"
    result = FAILS if bad else (NOTES if notes else LOADS)
    return item("1b DCAT-AP SHACL", pkg.name, "dcat.jsonld", f"pySHACL {ver('pyshacl')}", result, notes[:20], counts,
                ["vendored SEMIC shapes.ttl, range.ttl, shapes_recommended.ttl + the 9 vendored vocabulary imports, "
                 "run by pySHACL directly (no LUSMID code); without inference (SEMIC's mode) and with RDFS inference"])


# =============================================================== 2. ODCS
def test_odcs(pkg: Path):
    path = pkg / "odcs.yaml"
    if not path.exists():
        return []
    import jsonschema
    import yaml
    out = []
    schema = json.loads((VENDOR / "odcs-json-schema-v3.2.0.json").read_text(encoding="utf-8"))
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    cls = jsonschema.validators.validator_for(schema)
    errs = sorted(cls(schema, format_checker=cls.FORMAT_CHECKER).iter_errors(doc), key=lambda e: list(e.path))
    notes, ev = [], [f"validator {cls.__name__} (schema $schema {schema.get('$schema')})"]
    # YAML implicit typing: a date/time scalar left unquoted becomes a Python date, which JSON tools differ on.
    implicit = []

    def walk(x, p):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(v, f"{p}/{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{p}/{i}")
        elif isinstance(x, (dt.date, dt.datetime)):
            implicit.append(p)
    walk(doc, "")
    if implicit:
        notes.append(f"{len(implicit)} unquoted YAML date/time scalars (read as dates, not strings): {implicit[:5]}")
    schemas = doc.get("schema", [])
    props = sum(len(s.get("properties", [])) for s in schemas)
    rules = [q for s in schemas for q in s.get("quality", [])] + \
            [q for s in schemas for p in s.get("properties", []) for q in p.get("quality", [])] + doc.get("quality", [])
    claims = json.loads((pkg / "quality.json").read_text(encoding="utf-8")).get("claims", []) \
        if (pkg / "quality.json").exists() else []
    cps = []

    def cp(x):
        if isinstance(x, dict):
            for c in x.get("customProperties", []) or []:
                cps.append(c)
            for v in x.values():
                cp(v)
        elif isinstance(x, list):
            for v in x:
                cp(v)
    cp(doc)
    counts = {"schema objects": len(schemas), "properties": props, "quality rules": len(rules),
              "quality.json claims": len(claims), "servers": len(doc.get("servers", [])),
              "customProperties": len(cps), "customProperties vendor lusmid": sum(c.get("vendor") == "lusmid" for c in cps)}
    if len(rules) != len(claims):
        notes.append(f"{len(rules)} ODCS quality rules for {len(claims)} quality.json claims")
    rtypes = sorted({q.get("type", "(none)") for q in rules})
    if rtypes == ["text"]:
        notes.append("every quality rule is `type: text` (human-readable); ODCS 3.2.0 `type: library` metrics "
                     "(nullValues, duplicateValues, invalidValues) would let a contract tool run them")
    secret = [s.get("id") for s in doc.get("servers", [])
              for k in s if k.lower() in {"password", "user", "username", "token", "secret", "host", "port"}]
    if secret:
        notes.append(f"servers carry connection keys: {secret}")
    ph = package_hashes(pkg)
    if len({v for v in ph.values() if v}) != 1:
        notes.append(f"lusmid:packageHash differs between views: {ph}")
    else:
        ev.append(f"customProperties lusmid:packageHash {ph['odcs.yaml'][:12]}... equals the other views")
    for e in errs[:10]:
        notes.insert(0, f"schema error at /{'/'.join(map(str, e.path))}: {e.message[:200]}")
    result = FAILS if errs else (NOTES if notes else LOADS)
    out.append(item("2 ODCS schema", pkg.name, "odcs.yaml",
                    f"PyYAML {ver('PyYAML')} + jsonschema {ver('jsonschema')} (vendored ODCS v3.2.0)",
                    result, notes, counts, ev))
    out.append(datacontract_cli(pkg))
    return out


def datacontract_env():
    """(datacontract exe, python exe, where) or None. Never installs anything."""
    exe = shutil.which("datacontract")
    if has("datacontract") and exe:
        return exe, sys.executable, "current environment"
    venv = os.environ.get("LUSMID_DATACONTRACT_VENV")
    if venv:
        scripts = Path(venv) / ("Scripts" if os.name == "nt" else "bin")
        exe = scripts / ("datacontract.exe" if os.name == "nt" else "datacontract")
        py = scripts / ("python.exe" if os.name == "nt" else "python")
        if exe.exists() and py.exists():
            return str(exe), str(py), "separate venv (LUSMID_DATACONTRACT_VENV)"
    return None


ROUNDTRIP = r"""
import sys, json, yaml
from open_data_contract_standard.model import OpenDataContractStandard as M
src = open(sys.argv[1], encoding="utf-8").read()
m = M.from_string(src)
a, b = yaml.safe_load(src), yaml.safe_load(m.to_yaml())
diffs = []
def d(x, y, p):
    if type(x) is not type(y): diffs.append(p + " type"); return
    if isinstance(x, dict):
        for k in set(x) | set(y):
            if k not in x or k not in y: diffs.append(p + "/" + str(k) + (" dropped" if k in x else " added"))
            else: d(x[k], y[k], p + "/" + str(k))
    elif isinstance(x, list):
        if len(x) != len(y): diffs.append(p + " length"); return
        for i, (u, v) in enumerate(zip(x, y)): d(u, v, p + "/" + str(i))
    elif x != y: diffs.append(p + " value")
d(a, b, "")
from importlib.metadata import version
print(json.dumps({"diffs": diffs, "odcs_model": version("open-data-contract-standard"),
                  "cli": version("datacontract-cli")}))
"""


def datacontract_cli(pkg: Path):
    env = datacontract_env()
    if env is None:
        return item("2b ODCS datacontract-cli", pkg.name, "odcs.yaml", "datacontract-cli", SKIP,
                    ["not installed in this environment and LUSMID_DATACONTRACT_VENV not set. `pip install "
                     "datacontract-cli` (1.2.12) would downgrade python-dateutil 4.0.0 -> 2.9.0.post0 in the project "
                     "venv (botocore pins <3), so it is kept out of .venv"])
    exe, py, where = env
    path = str(pkg / "odcs.yaml")
    notes, ev, counts = [], [f"run from the {where}"], {}
    envv = dict(os.environ, NO_COLOR="1", COLUMNS="200")
    # offline: the vendored schema is given and reference inlining (the only fetching step) is off
    lint = subprocess.run([exe, "lint", path, "--json-schema", str(VENDOR / "odcs-json-schema-v3.2.0.json"),
                           "--no-inline-references", "--all-errors"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=envv, timeout=300)
    lint2 = subprocess.run([exe, "lint", path, "--no-inline-references", "--all-errors"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=envv, timeout=300)
    counts["lint exit (vendored schema)"] = lint.returncode
    counts["lint exit (bundled schema)"] = lint2.returncode
    tail = [ln.strip() for ln in (lint.stdout + lint.stderr).splitlines() if ln.strip()][-1:]
    ev += [f"datacontract lint: {t}" for t in tail]
    rt = subprocess.run([py, "-I", "-c", ROUNDTRIP, path], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=300)
    tool = "datacontract-cli"
    ok = lint.returncode == 0 and lint2.returncode == 0
    if not ok:
        notes.append("lint output: " + " | ".join((lint.stdout + lint2.stdout).splitlines()[-12:]))
    try:
        r = json.loads(rt.stdout.strip().splitlines()[-1])
        tool = f"datacontract-cli {r['cli']} + open-data-contract-standard {r['odcs_model']}"
        counts["round-trip differences"] = len(r["diffs"])
        if r["diffs"]:
            notes.append(f"ODCS model round trip changes: {r['diffs'][:10]}")
        else:
            ev.append("official ODCS pydantic model: load + dump gives the same YAML data; every customProperty "
                      "(vendor lusmid) kept (R5-24)")
    except Exception:  # noqa: BLE001
        notes.append("ODCS model round trip did not run: " + (rt.stderr.strip().splitlines() or ["?"])[-1][:300])
        ok = False
    notes.append("`datacontract test` not run: servers name systems of record without connection details by "
                 "design (R5-22), and the quality rules are `type: text`")
    return item("2b ODCS datacontract-cli", pkg.name, "odcs.yaml", tool,
                FAILS if not ok else NOTES if len(notes) > 1 else LOADS, notes, counts, ev)


# =============================================================== 3. PROV-O
PROV_NS = "http://www.w3.org/ns/prov#"
MAPPED_ACT = {"id", "started_at", "ended_at", "agents", "used", "generated", "code"}
NO_PROV_TERM = set()  # filled while mapping: JSON keys that needed a lusmid: term


def jlit(v):
    import rdflib
    return rdflib.Literal(json.dumps(v, ensure_ascii=False, sort_keys=True),
                          datatype=rdflib.URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#JSON"))


def prov_to_rdf(prov: dict, base: str):
    """provenance.json -> PROV-O graph. PROV-O terms carry the structure; every other key is kept as an rdf:JSON
    literal under a lusmid: term (listed in NO_PROV_TERM) so the mapping can be read back without loss."""
    import rdflib
    from rdflib.namespace import RDF, XSD
    P = rdflib.Namespace(PROV_NS)
    L = rdflib.Namespace(LUS)
    g = rdflib.Graph()
    g.bind("prov", P)
    g.bind("lusmid", L)
    ent = lambda name: rdflib.URIRef(base + "entity/" + quote(name, safe=""))  # noqa: E731
    agent_iri = lambda aid: rdflib.URIRef(base + "agent/" + quote(aid, safe=""))  # noqa: E731
    docnode = rdflib.URIRef(base + "provenance")
    g.add((docnode, RDF.type, P.Bundle))
    for k, v in prov.items():
        if k not in ("activities",):
            g.add((docnode, L[k], jlit(v)))
            NO_PROV_TERM.add(k)
    for i, a in enumerate(prov.get("activities", [])):
        A = rdflib.URIRef(base + "activity/" + quote(a["id"], safe=""))
        g.add((A, RDF.type, P.Activity))
        g.add((A, L.listIndex, rdflib.Literal(i)))
        g.add((A, L.activityId, rdflib.Literal(a["id"])))
        if "started_at" in a:
            g.add((A, P.startedAtTime, rdflib.Literal(a["started_at"], datatype=XSD.dateTime)))
        if "ended_at" in a:
            g.add((A, P.endedAtTime, rdflib.Literal(a["ended_at"], datatype=XSD.dateTime)))
        for k, v in a.items():
            if k not in MAPPED_ACT:
                g.add((A, L[k], jlit(v)))
                NO_PROV_TERM.add(f"activity.{k}")
        plan = None
        if "code" in a:
            plan = rdflib.URIRef(base + "plan/" + quote(a["id"], safe=""))
            g.add((plan, RDF.type, P.Plan))
            g.add((plan, RDF.type, P.Entity))
            g.add((plan, L.code, jlit(a["code"])))
            NO_PROV_TERM.add("activity.code.* (on a prov:Plan)")
        for j, ag in enumerate(a.get("agents", [])):
            Ag = agent_iri(ag["id"])
            g.add((Ag, RDF.type, P.Agent))
            g.add((Ag, L.agentId, rdflib.Literal(ag["id"])))
            kind = ag.get("kind")
            if kind == "system":
                g.add((Ag, RDF.type, P.SoftwareAgent))
            elif kind == "individual":
                g.add((Ag, RDF.type, P.Person))
            g.add((A, P.wasAssociatedWith, Ag))
            q = rdflib.BNode()
            g.add((A, P.qualifiedAssociation, q))
            g.add((q, RDF.type, P.Association))
            g.add((q, P.agent, Ag))
            g.add((q, L.listIndex, rdflib.Literal(j)))
            if plan is not None:
                g.add((q, P.hadPlan, plan))
            if "role" in ag:
                role = rdflib.URIRef(base + "role/" + quote(ag["role"], safe=""))
                g.add((role, RDF.type, P.Role))
                g.add((role, L.roleName, rdflib.Literal(ag["role"])))
                g.add((q, P.hadRole, role))
            g.add((q, L.agentKind, rdflib.Literal(kind)) if kind is not None else (q, L.agentKind, jlit(None)))
            for k, v in ag.items():
                if k not in ("id", "kind", "role"):
                    g.add((q, L[k], jlit(v)))
                    NO_PROV_TERM.add(f"agent.{k}")
        for j, u in enumerate(a.get("used", [])):
            name = u if isinstance(u, str) else u["entity"]
            E = ent(name)
            g.add((E, RDF.type, P.Entity))
            g.add((E, L.entityName, rdflib.Literal(name)))
            g.add((A, P.used, E))
            q = rdflib.BNode()
            g.add((A, P.qualifiedUsage, q))
            g.add((q, RDF.type, P.Usage))
            g.add((q, P.entity, E))
            g.add((q, L.listIndex, rdflib.Literal(j)))
            if isinstance(u, str):
                g.add((q, L.bareString, rdflib.Literal(True)))
                continue
            for k, v in u.items():
                if k != "entity":
                    g.add((q, L[k], jlit(v)))
                    NO_PROV_TERM.add(f"used.{k}")
        for j, o in enumerate(a.get("generated", [])):
            name = o if isinstance(o, str) else o["entity"]
            E = ent(name)
            g.add((E, RDF.type, P.Entity))
            g.add((E, L.entityName, rdflib.Literal(name)))
            g.add((E, P.wasGeneratedBy, A))
            q = rdflib.BNode()
            g.add((E, P.qualifiedGeneration, q))
            g.add((q, RDF.type, P.Generation))
            g.add((q, P.activity, A))
            g.add((q, L.listIndex, rdflib.Literal(j)))
            if isinstance(o, str):
                g.add((q, L.bareString, rdflib.Literal(True)))
                continue
            for k, v in o.items():
                if k != "entity":
                    g.add((q, L[k], jlit(v)))
                    NO_PROV_TERM.add(f"generated.{k}")
    # source verification is an activity in PROV terms: who checked, when
    sv = prov.get("source_verification")
    if isinstance(sv, dict):
        S = rdflib.URIRef(base + "activity/source_verification")
        g.add((S, RDF.type, P.Activity))
        if sv.get("verifier"):
            Ag = agent_iri(sv["verifier"])
            g.add((Ag, RDF.type, P.Agent))
            g.add((Ag, RDF.type, P.Person))
            g.add((Ag, L.agentId, rdflib.Literal(sv["verifier"])))
            g.add((S, P.wasAssociatedWith, Ag))
        if sv.get("verified_at"):
            g.add((S, P.endedAtTime, rdflib.Literal(sv["verified_at"], datatype=XSD.dateTime)))
    return g


def rdf_to_prov(g, base: str):
    """Read the mapping back into provenance.json form (inverse of prov_to_rdf)."""
    import rdflib
    from rdflib.namespace import RDF
    P = rdflib.Namespace(PROV_NS)
    L = rdflib.Namespace(LUS)
    J = rdflib.URIRef("http://www.w3.org/1999/02/22-rdf-syntax-ns#JSON")

    def extras(node, skip=()):
        out = {}
        for p, o in g.predicate_objects(node):
            if isinstance(o, rdflib.Literal) and o.datatype == J and str(p).startswith(LUS):
                k = str(p)[len(LUS):]
                if k not in skip:
                    out[k] = json.loads(str(o))
        return out

    idx = lambda n: int(g.value(n, L.listIndex))  # noqa: E731
    doc = extras(rdflib.URIRef(base + "provenance"))
    acts = []
    for A in g.subjects(RDF.type, P.Activity):
        if g.value(A, L.activityId) is None:
            continue
        a = {"id": str(g.value(A, L.activityId))}
        for t, k in ((P.startedAtTime, "started_at"), (P.endedAtTime, "ended_at")):
            if g.value(A, t) is not None:
                a[k] = str(g.value(A, t))
        a.update(extras(A))
        plan = g.value(rdflib.URIRef(base + "plan/" + quote(a["id"], safe="")), L.code)
        if plan is not None:
            a["code"] = json.loads(str(plan))
        ags = []
        for q in g.objects(A, P.qualifiedAssociation):
            ag = {"id": str(g.value(g.value(q, P.agent), L.agentId))}
            kind = g.value(q, L.agentKind)
            if kind is not None and kind.datatype != J:
                ag["kind"] = str(kind)
            role = g.value(q, P.hadRole)
            if role is not None:
                ag["role"] = str(g.value(role, L.roleName))
            ag.update(extras(q))
            ags.append((idx(q), ag))
        if ags:
            a["agents"] = [x for _, x in sorted(ags, key=lambda t: t[0])]
        used = []
        for q in g.objects(A, P.qualifiedUsage):
            name = str(g.value(g.value(q, P.entity), L.entityName))
            used.append((idx(q), name if g.value(q, L.bareString) else {"entity": name, **extras(q)}))
        if used or (A, P.used, None) in g:
            a["used"] = [x for _, x in sorted(used, key=lambda t: t[0])]
        gen = []
        for q in g.subjects(P.activity, A):
            if (q, RDF.type, P.Generation) not in g:
                continue
            E = next(g.subjects(P.qualifiedGeneration, q))
            name = str(g.value(E, L.entityName))
            gen.append((idx(q), name if g.value(q, L.bareString) else {"entity": name, **extras(q)}))
        if gen:
            a["generated"] = [x for _, x in sorted(gen, key=lambda t: t[0])]
        acts.append((idx(A), a))
    doc["activities"] = [x for _, x in sorted(acts, key=lambda t: t[0])]
    return doc


def test_prov(pkg: Path):
    path = pkg / "provenance.json"
    if not path.exists():
        return []
    import rdflib
    from rdflib.compare import isomorphic
    from rdflib.namespace import RDF
    P = rdflib.Namespace(PROV_NS)
    prov = json.loads(path.read_text(encoding="utf-8"))
    base = f"urn:lusmid:example:{pkg.name}:"
    NO_PROV_TERM.clear()
    g = prov_to_rdf(prov, base)
    ttl = g.serialize(format="turtle")
    g2 = rdflib.Graph().parse(data=ttl, format="turtle")
    iso = isomorphic(g, g2)
    back = rdf_to_prov(g2, base)
    lossless = back == prov
    counts = {
        "triples": len(g2),
        "prov:Activity": len(set(g2.subjects(RDF.type, P.Activity))),
        "prov:Entity": len(set(g2.subjects(RDF.type, P.Entity)) - set(g2.subjects(RDF.type, P.Plan))),
        "prov:Plan": len(set(g2.subjects(RDF.type, P.Plan))),
        "prov:Agent": len(set(g2.subjects(RDF.type, P.Agent))),
        "prov:used": len(list(g2.triples((None, P.used, None)))),
        "prov:wasGeneratedBy": len(list(g2.triples((None, P.wasGeneratedBy, None)))),
        "prov:wasAssociatedWith": len(list(g2.triples((None, P.wasAssociatedWith, None)))),
    }
    # chain: entities used by one activity and generated by another (same name), and sha256 agreement
    gen_sha, chain, sha_bad = {}, 0, []
    for a in prov.get("activities", []):
        for o in a.get("generated", []):
            if isinstance(o, dict) and o.get("sha256"):
                gen_sha[o["entity"]] = o["sha256"]
    for a in prov.get("activities", []):
        for u in a.get("used", []):
            if isinstance(u, dict) and u.get("entity") in gen_sha:
                chain += 1
                if u.get("sha256") != gen_sha[u["entity"]]:
                    sha_bad.append(u["entity"])
    counts["used entities generated by an earlier activity"] = chain
    # each table resource is an Entity generated by an Activity (9.2)
    dp = json.loads((pkg / "datapackage.json").read_text(encoding="utf-8"))
    tables = [r["path"] for r in dp["resources"] if isinstance(r.get("schema"), dict)]
    ungenerated = [t for t in tables if (rdflib.URIRef(base + "entity/" + quote(t, safe="")), P.wasGeneratedBy, None) not in g2]
    notes, ev = [], []
    ev.append(f"rdflib turtle round trip isomorphic: {iso}; read back equals provenance.json: {lossless}")
    if not iso or not lossless:
        notes.append("mapping is not lossless")
    if ungenerated:
        notes.append(f"table resources with no generating activity: {ungenerated}")
    if sha_bad:
        notes.append(f"used sha256 differs from the generating activity's sha256: {sha_bad}")
    notes.append("PROV-O carries the graph (activities, start/end times, agents with roles, used/generated "
                 "entities, plans). These keys have no PROV-O term and need lusmid: terms: "
                 + ", ".join(sorted(NO_PROV_TERM)))
    notes.append("entity, activity and agent names are local strings; PROV-O needs IRIs, so a base IRI had to be "
                 f"invented ({base}); provenance.json declares none and has no JSON-LD @context")
    notes.append("list order of activities, agents, used and generated is not part of PROV-O; kept here only "
                 "through a lusmid:listIndex term (P17-7 uses list order as a fallback)")
    ok = iso and lossless and not ungenerated and not sha_bad
    out = [item("3 PROV-O mapping", pkg.name, "provenance.json", f"rdflib {ver('rdflib')} (mapping in this script)",
                NOTES if ok else FAILS, notes, counts, ev)]
    out.append(prov_package(pkg, path, ttl))
    return out


def prov_package(pkg: Path, path: Path, ttl: str):
    if not has("prov"):
        return item("3b prov package", pkg.name, "provenance.json", "prov", SKIP, ["prov not installed"])
    from prov.model import ProvActivity, ProvAgent, ProvDocument, ProvEntity, ProvGeneration, ProvUsage
    notes, ev, counts = [], [], {}
    # (a) the file as it is, read as PROV-JSON
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            d = ProvDocument.deserialize(content=path.read_text(encoding="utf-8"), format="json")
        n = len(d.get_records())
        counts["records from provenance.json read as PROV-JSON"] = n
        notes.append(f"provenance.json read directly as PROV-JSON gives {n} PROV records: it is shaped on "
                     "PROV-O but is not PROV-JSON (keys `activities`, `used`, `generated` are not PROV-JSON "
                     "sections)")
    except Exception as e:  # noqa: BLE001
        counts["records from provenance.json read as PROV-JSON"] = "error"
        notes.append(f"provenance.json read directly as PROV-JSON fails: {type(e).__name__}: "
                     f"{str(e).splitlines()[0][:200] if str(e) else ''}")
    # (b) the PROV-O mapping of part 3
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            d = ProvDocument.deserialize(content=ttl, format="rdf", rdf_format="turtle")
        recs = d.get_records()
        for cls, k in ((ProvActivity, "activities"), (ProvEntity, "entities"), (ProvAgent, "agents"),
                       (ProvUsage, "usages"), (ProvGeneration, "generations")):
            counts[f"prov package {k}"] = sum(isinstance(r, cls) for r in recs)
        provn = d.get_provn()
        pj = d.serialize(format="json")
        ev.append(f"PROV-O mapping read by prov {ver('prov')}: {len(recs)} records; written out again as PROV-N "
                  f"({len(provn.splitlines())} lines) and PROV-JSON ({len(pj)} bytes)")
        ev.append("the mapping gives each use, generation and association in both PROV-O forms (prov:used and "
                  "prov:qualifiedUsage, etc.); the prov package keeps them as separate records, so its usage and "
                  "generation counts are twice the link counts, and its entity count includes the prov:Plan nodes")
        acts = counts.get("prov package activities")
        expected = len(json.loads(path.read_text(encoding="utf-8")).get("activities", [])) + \
            (1 if "source_verification" in json.loads(path.read_text(encoding="utf-8")) else 0)
        if acts != expected:
            notes.append(f"prov package read {acts} activities, expected {expected}")
        result = NOTES
    except Exception as e:  # noqa: BLE001
        notes.append(f"prov cannot read the PROV-O mapping: {type(e).__name__}: {str(e)[:300]}")
        result = FAILS
    return item("3b prov package", pkg.name, "provenance.json", f"prov {ver('prov')}", result, notes, counts, ev)


# =============================================================== 4. DQV
DQV_FIELDS = {"id": "IRI of the dqv:QualityMeasurement", "result": "dqv:value",
              "measure": "dqv:isMeasurementOf (a dqv:Metric)", "sub_dimension": "dqv:inDimension (dqv:Dimension)",
              "dimension": "dqv:inCategory (dqv:Category)", "scope": "dqv:computedOn",
              "checked_at": "prov:generatedAtTime", "tool": "prov:wasGeneratedBy / prov:wasAssociatedWith",
              "tool_version": "prov:wasGeneratedBy / prov:wasAssociatedWith (folded into the agent)",
              "checked_by_role": "prov:qualifiedAssociation / prov:hadRole"}


def test_dqv(pkg: Path):
    path = pkg / "quality.json"
    if not path.exists():
        return []
    import rdflib
    from rdflib.namespace import DCAT, RDF, XSD
    Q = rdflib.Namespace("http://www.w3.org/ns/dqv#")
    P = rdflib.Namespace(PROV_NS)
    L = rdflib.Namespace(LUS)
    CSVW = rdflib.Namespace("http://www.w3.org/ns/csvw#")
    qd = json.loads(path.read_text(encoding="utf-8"))
    base = f"urn:lusmid:example:{pkg.name}:"
    g = rdflib.Graph()
    gaps = {}
    for c in qd.get("claims", []):
        M = rdflib.URIRef(base + "quality/" + quote(c["id"], safe=""))
        g.add((M, RDF.type, Q.QualityMeasurement))
        metric = rdflib.URIRef(base + "metric/" + quote(str(c.get("measure")), safe=""))
        g.add((metric, RDF.type, Q.Metric))
        g.add((M, Q.isMeasurementOf, metric))
        cat = rdflib.URIRef(base + "dimension/" + str(c.get("dimension")))
        g.add((cat, RDF.type, Q.Category))
        if c.get("sub_dimension"):
            dim = rdflib.URIRef(base + "dimension/" + c["dimension"] + "/" + c["sub_dimension"])
            g.add((dim, RDF.type, Q.Dimension))
            g.add((dim, Q.inCategory, cat))
            g.add((metric, Q.inDimension, dim))
        else:
            gaps.setdefault("dimension without sub_dimension (DQV Metric needs a dqv:Dimension)", []).append(c["id"])
        res = c.get("result")
        if isinstance(res, (int, float)) and not isinstance(res, bool):
            g.add((M, Q.value, rdflib.Literal(float(res), datatype=XSD.double)))
            g.add((metric, Q.expectedDataType, XSD.double))
        else:
            g.add((M, Q.value, rdflib.Literal(json.dumps(res))))
            gaps.setdefault("non-numeric result", []).append(c["id"])
        sc = c.get("scope", {})
        table = rdflib.URIRef(base + "table/" + quote(str(sc.get("table")), safe=""))
        g.add((table, RDF.type, DCAT.Distribution))
        if sc.get("field"):
            col = rdflib.URIRef(str(table) + "#" + quote(sc["field"], safe=""))
            g.add((col, RDF.type, CSVW.Column))  # DQV has no column level; csvw:Column is a W3C class for it
            g.add((col, L.inTable, table))
            g.add((M, Q.computedOn, col))
            gaps.setdefault("field-level scope (DQV computedOn has no column class; csvw:Column used)", []).append(c["id"])
        else:
            g.add((M, Q.computedOn, table))
        for k in ("subgroup", "split"):
            if sc.get(k):
                g.add((M, L[k], rdflib.Literal(sc[k])))
                gaps.setdefault(f"scope.{k} (no DQV term)", []).append(c["id"])
        if c.get("checked_at"):
            g.add((M, P.generatedAtTime, rdflib.Literal(c["checked_at"], datatype=XSD.dateTime)))
        act = rdflib.BNode()
        g.add((M, P.wasGeneratedBy, act))
        g.add((act, RDF.type, P.Activity))
        if c.get("tool"):
            tool = rdflib.URIRef(base + "tool/" + quote(f"{c['tool']}@{c.get('tool_version', '')}", safe=""))
            g.add((tool, RDF.type, P.SoftwareAgent))
            g.add((act, P.wasAssociatedWith, tool))
        if c.get("checked_by_role"):
            q = rdflib.BNode()
            g.add((act, P.qualifiedAssociation, q))
            g.add((q, RDF.type, P.Association))
            role = rdflib.URIRef(base + "role/" + quote(c["checked_by_role"], safe=""))
            g.add((q, P.hadRole, role))
            gaps.setdefault("checked_by_role is a role without an agent (prov:Association needs prov:agent)",
                            []).append(c["id"])
        for k in c:
            if k not in DQV_FIELDS:
                g.add((M, L[k], rdflib.Literal(json.dumps(c[k], ensure_ascii=False))))
                gaps.setdefault(f"{k} (no DQV term)", []).append(c["id"])
    g2 = rdflib.Graph().parse(data=g.serialize(format="turtle"), format="turtle")
    counts = {"claims": len(qd.get("claims", [])),
              "dqv:QualityMeasurement": len(set(g2.subjects(RDF.type, Q.QualityMeasurement))),
              "dqv:Metric": len(set(g2.subjects(RDF.type, Q.Metric))),
              "dqv:Dimension": len(set(g2.subjects(RDF.type, Q.Dimension))),
              "dqv:Category": len(set(g2.subjects(RDF.type, Q.Category))),
              "dqv:value": len(list(g2.triples((None, Q.value, None))))}
    notes = [f"{k}: {len(v)} claims" for k, v in sorted(gaps.items())]
    ev = []
    ok = counts["dqv:QualityMeasurement"] == counts["claims"] == counts["dqv:value"]
    # what the generated DCAT view already exports (R5-28)
    if (pkg / "dcat.jsonld").exists():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            d = rdflib.Graph().parse(pkg / "dcat.jsonld", format="json-ld")
        ms = set(d.subjects(RDF.type, Q.QualityMeasurement))
        vals = {}
        for m in ms:
            cid = str(d.value(m, L.claimId))
            vals[cid] = float(d.value(m, Q.value).toPython())
        want = {c["id"]: float(c["result"]) for c in qd["claims"] if isinstance(c.get("result"), (int, float))}
        ev.append(f"dcat.jsonld exports {len(ms)} dqv:QualityMeasurement; values equal quality.json: {vals == want}")
        if vals != want:
            ok = False
            notes.append(f"dcat.jsonld DQV values differ from quality.json: {vals} vs {want}")
        dropped = set()
        props = {str(p)[len(LUS):] for m in ms for p in d.predicates(m) if str(p).startswith(LUS)}
        carried = {"claimId": "id", "dimension": "dimension", "target": "target", "methodRef": "method_ref",
                   "field": "scope"}
        for c in qd["claims"]:
            for k in c:
                if k in ("id", "result", "measure", "scope", "checked_at", "dimension"):
                    continue
                if k not in {carried.get(p) for p in props}:
                    dropped.add(k)
        metrics = {d.value(m, Q.isMeasurementOf) for m in ms}
        no_dim = [m for m in metrics if d.value(m, Q.inDimension) is None]
        notes.append("dcat.jsonld DQV export (R5-28) leaves out: " + ", ".join(sorted(dropped)))
        if no_dim:
            notes.append(f"dcat.jsonld: {len(no_dim)} dqv:Metric nodes have no dqv:inDimension; the EMA DQF "
                         "dimension is a plain literal lusmid:dimension on the measurement")
    return [item("4 DQV mapping", pkg.name, "quality.json", f"rdflib {ver('rdflib')} (mapping in this script)",
                 NOTES if ok and notes else LOADS if ok else FAILS, notes, counts, ev)]


# =============================================================== 5. CSV views
def test_views(pkg: Path):
    out = []
    for rel, cols in VIEW_COLUMNS.items():
        path = pkg / rel
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        header, n = rows[0], len(rows) - 1
        truth_notes = [] if header == cols else [f"header {header} differs from the spec list {cols}"]
        if rel == "dictionary.csv":  # one row per field of every table resource, in descriptor order
            dp = json.loads((pkg / "datapackage.json").read_text(encoding="utf-8"))
            want = [(r["name"], f["name"]) for r in dp["resources"] if isinstance(r.get("schema"), dict)
                    for f in r["schema"]["fields"]]
            got = [(r[0], r[1]) for r in rows[1:]]
            if got != want:
                truth_notes.append(f"dictionary rows {len(got)} do not list the {len(want)} descriptor fields in order")
        elif rel == "exclusions.csv":
            xfer = json.loads((pkg / "provenance.json").read_text(encoding="utf-8")).get("transfer", {})
            pk = sum(r[1] == "package" for r in rows[1:])
            if xfer.get("excluded_count") != pk:
                truth_notes.append(f"{pk} package-scope rows but transfer.excluded_count = {xfer.get('excluded_count')}")
        # pandas, as a user would
        import pandas as pd
        notes, ok = list(truth_notes), not truth_notes
        try:
            df = pd.read_csv(path)
            df_s = pd.read_csv(path, dtype=str, keep_default_na=False)
            if list(df.columns) != header or len(df) != n:
                ok = False
                notes.append(f"pandas default: {len(df)} rows, columns {list(df.columns)}")
            if list(df_s.columns) != header or len(df_s) != n:
                ok = False
                notes.append("pandas dtype=str: shape differs")
            empty = [c for c in df.columns if df[c].isna().all()]
            counts = {"rows": len(df), "expected rows": n, "columns": len(df.columns), "all-empty columns": len(empty)}
        except Exception as e:  # noqa: BLE001
            ok, counts = False, {}
            notes.append(f"pandas: {type(e).__name__}: {e}")
        out.append(item("5 CSV views", pkg.name, rel, f"pandas {ver('pandas')}",
                        LOADS if ok and not notes else NOTES if ok else FAILS, notes, counts))
        # DuckDB, auto-detection as a user would, then with header=true
        import duckdb
        notes, ok = list(truth_notes), not truth_notes
        p = str(path).replace("\\", "/")
        con = duckdb.connect()
        try:
            rel_auto = con.sql(f"SELECT * FROM read_csv_auto('{p}')")
            n_auto = con.sql(f"SELECT count(*) FROM read_csv_auto('{p}')").fetchall()[0][0]
            cols_auto = rel_auto.columns
            types_auto = [str(t) for t in rel_auto.types]
            rel_h = con.sql(f"SELECT * FROM read_csv('{p}', header=true)")
            n_h = con.sql(f"SELECT count(*) FROM read_csv('{p}', header=true)").fetchall()[0][0]
            counts = {"rows (auto)": n_auto, "rows (header=true)": n_h, "expected rows": n,
                      "columns (auto)": len(cols_auto)}
            if list(cols_auto) != header or n_auto != n:
                ok = False
                notes.append(f"read_csv_auto: {n_auto} rows, columns {list(cols_auto)[:4]}... "
                             f"(header not detected)" if list(cols_auto) != header else
                             f"read_csv_auto: {n_auto} rows, expected {n}")
            if list(rel_h.columns) != header or n_h != n:
                notes.append("read_csv(header=true): shape differs")
            else:
                if not ok:
                    notes.append("read_csv(header=true) gives the right shape")
            typed = {c: t for c, t in zip(cols_auto, types_auto) if t != "VARCHAR"}
            if typed:
                counts["typed columns (auto)"] = typed
        except Exception as e:  # noqa: BLE001
            ok, counts = False, {}
            notes.append(f"duckdb: {type(e).__name__}: {str(e)[:200]}")
        finally:
            con.close()
        out.append(item("5 CSV views", pkg.name, rel, f"duckdb {ver('duckdb')}",
                        LOADS if ok and not notes else NOTES if (ok or any("header=true) gives" in x for x in notes))
                        else FAILS, notes, counts))
    return out


# =============================================================== 6. Stage 1 rerun + report
def stage1(out_dir: Path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import interop_check
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        items, cells, fl = interop_check.run(out_dir)
    return items, cells, fl


def versions():
    v = {d: ver(d) for d in ("rdflib", "pyshacl", "jsonschema", "PyYAML", "prov", "pandas", "duckdb", "datasets",
                             "mlcroissant", "frictionless", "pyarrow")}
    env = datacontract_env()
    if env:
        try:
            r = subprocess.run([env[0], "--version"], capture_output=True, text=True, timeout=120)
            v["datacontract-cli"] = r.stdout.strip() + f" ({env[2]})"
        except Exception:  # noqa: BLE001
            v["datacontract-cli"] = "found, version unknown"
    else:
        v["datacontract-cli"] = "not available"
    return v


def run_level2():
    res = []
    for name in EXAMPLES:
        pkg = EX / name
        res += test_dcat(pkg)
        res += test_odcs(pkg)
        res += test_prov(pkg)
        res += test_dqv(pkg)
        res += test_views(pkg)
    return sorted(res, key=lambda r: (r["test"].split(" ")[0], r["package"]))


def write_level2_md(md: Path, res, vers, stage1_cells):
    import interop_check
    L = ["", "---", "", "# P27 outside tools test, Level 2 files", "",
         "Generated by `scripts/interop_l2.py`, offline. Each Level 2 file is read by an outside tool directly "
         "(no LUSMID code). Result: **loads** (read as the spec intends), **loads with notes** (read, with gaps "
         "listed), **fails** (rejected or read wrongly), **skipped** (tool not available). PROV-O and DQV have no "
         "reader of their own for LUSMID JSON, so a small mapping in the script does the conversion and rdflib loads "
         "the result.", "",
         "Tool versions: " + ", ".join(f"{k} {v}" for k, v in vers.items()), "",
         "| # | Test | Package | File | Tool | Result | Main point |",
         "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(res, 1):
        main = r["notes"][0] if r["notes"] else r["evidence"][0] if r["evidence"] else \
            "; ".join(f"{k} = {v}" for k, v in r["counts"].items() if not isinstance(v, dict))
        main = main.replace("|", "/")
        L.append(f"| {i} | {r['test']} | {r['package']} | {r['file']} | {r['tool']} | {r['result']} | {main[:220]} |")
    L += ["", "## Details", ""]
    for i, r in enumerate(res, 1):
        L.append(f"**{i}. {r['test']}, {r['package']}, `{r['file']}`** ({r['tool']}): {r['result']}")
        if r["counts"]:
            L.append("- counts: " + "; ".join(f"{k} = {v}" for k, v in r["counts"].items()))
        for e in r["evidence"]:
            L.append(f"- evidence: {e}")
        for n in r["notes"]:
            L.append(f"- note: {n}")
        L.append("")
    L += ["## Not tested", "",
          "- OpenLineage (9.6, R9-06 MAY): neither example emits OpenLineage RunEvents, and no OpenLineage tool is on "
          "the install list allowed for this run. Nothing to read.",
          "- `datacontract test`: needs a server with connection details; LUSMID servers name the system of record "
          "only (R5-22).",
          "- DCAT-AP MDR vocabulary shapes (mdr-vocabularies.shape.ttl) are not vendored (build/spec_issues_P20.md), "
          "so licence, media-type and file-type IRIs are not checked against the EU tables.", "",
          "## Stage 1 table loads, rerun", "",
          "The Stage 1 table above was regenerated in the same run (item 6). Verdicts: " +
          "; ".join(f"{t} / {p}: {interop_check.verdict(c)}" for (t, p), c in sorted(stage1_cells.items())) + "."]
    with md.open("a", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def run(out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    s1_items, s1_cells, s1_fl = stage1(out_dir)  # writes INTEROP_RESULTS.md + interop_results.json (Stage 1)
    res = run_level2()
    vers = versions()
    write_level2_md(out_dir / "INTEROP_RESULTS.md", res, vers, s1_cells)
    jp = out_dir / "interop_results.json"
    data = json.loads(jp.read_text(encoding="utf-8"))
    data["level2"] = {"versions": vers, "results": res}
    jp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    return res, s1_items, s1_cells


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "build"))
    a = ap.parse_args(argv)
    res, _, cells = run(Path(a.out))
    for r in res:
        print(f"{r['test']:24} {r['package']:28} {r['file']:30} {r['result']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

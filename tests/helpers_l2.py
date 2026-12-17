"""Good Level 2 test packages (Stage 2, P16). FICTIONAL data only: no real company, site, person or system.

Two builders:

  make_public(folder, mutate=None, after=None)            -> Built(root, None)
  make_gmp(folder, mutate=None, after=None, release=True)  -> Built(root, qms_index_path)

Both packages claim Level 2 and pass Level 1. `Built` unpacks as (root, qms_index) and also carries .desc,
.meta_path (qms_index.meta.json beside the index) and .draft.

Hooks:
  mutate(draft)        before anything is written. draft.desc (descriptor), draft.files {rel: bytes} (data,
                       card, CSV evidence), draft.docs {rel: JSON object} (provenance.json, quality.json,
                       evidence/*.json), draft.qms (list of QMS index rows, dicts), draft.meta (qms_index.meta.json
                       dict; None = no meta file), draft.release (True/False). Hashes inside provenance.json were
                       computed from the unmutated files: change a data file and its chain breaks, on purpose.
  after(built)         after build, release and QMS files are written; tamper with sealed files here.

Per-part extensions: a builder of part P1x may add tests/helpers_l2_p1x.py defining extend_gmp(draft) and/or
extend_public(draft). They run (in part order) before `mutate`, so the good package can grow without two
builders editing this file. See build/STAGE2_DESIGN.md. The P18, P20 and P23 extensions were folded into this file
in P26 (claim evidence form, the dcat/odcs view entries and DCAT inputs, the redaction-quality claim), so the good
packages are complete without any extension file.

Unmutated packages are built once per test session and copied (copytree), so they are cheap.
"""
import copy
import csv
import hashlib
import importlib
import io
import json
import os
import shutil
import tempfile

from lusmid import __version__
from lusmid.build import build, write_descriptor

PROFILE = "https://w3id.org/lusmid/profiles/0.1/datapackage.json"
SPEC = "https://w3id.org/lusmid/spec/0.1"
BASELINE = "xw-2026.12-a22draft2025-07"
REFS_SCHEMA = "https://w3id.org/lusmid/schemas/0.1/refs.schema.json"
S = "https://w3id.org/lusmid/schemas/0.1/"
CREATED_AT = "2026-12-09T09:00:00+00:00"
RETRIEVED = "2026-12-09T08:00:00+00:00"
QA = "U-5KD20M"           # fictional QA person (attests pointers, approves)
ENGINEER = "U-3HX8TA"     # fictional data engineer (runs the extraction)
VERIFIER = "U-9MW4RC"     # fictional second person, independent of the extraction (R9-04a)
EXT_PARTS = ("p17", "p18", "p19", "p20", "p21", "p22", "p23", "p24", "p25", "p26", "p27", "p28", "p29")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def csv_bytes(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def json_bytes(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def list_hash(entries):
    """control_totals.after (build decision, spec_issues_P16): sha256 of the UTF-8 text of sorted
    '<sha256>  <path>\\n' lines."""
    text = "".join(sorted(f"{h}  {p}\n" for p, h in entries))
    return sha(text.encode("utf-8"))


def fld(name, typ, desc, origin="raw", **kw):
    d = {"name": name, "type": typ, "description": desc, "lusmid:origin": origin}
    if typ == "boolean":
        d["trueValues"], d["falseValues"] = ["true"], ["false"]
    d.update(kw)
    return d


def derived(name, typ, desc, activity, **kw):
    return fld(name, typ, desc, origin="derived", **{"lusmid:derivedBy": activity}, **kw)


def table(name, path, fields, key, desc, extra=None, role="data"):
    sch = {"fields": fields, "primaryKey": key, "missingValues": [""]}
    sch.update(extra or {})
    return {"name": name, "path": path, "type": "table", "format": "csv", "mediatype": "text/csv",
            "encoding": "utf-8", "lusmid:role": role, "description": desc, "schema": sch}


def view(name, path, mediatype, desc):
    """A generated view listed up front so it keeps its media type (build.seal would list it as application/json,
    which P1-FMT-01 warns on; spec_issues_P20.md P20-1). Folded from P20."""
    return {"name": name, "path": path, "lusmid:role": "view", "mediatype": mediatype, "description": desc}


def evidence(name, path, desc, mediatype="application/json"):
    return {"name": name, "path": path, "lusmid:role": "evidence", "mediatype": mediatype, "description": desc}


def card(pretty, licence, tags, body):
    fm = ["---", f'pretty_name: "{pretty}"', f"license: {licence}", "tags: [" + ", ".join(tags) + "]",
          f"lusmid_spec: {SPEC}", 'lusmid_level_claimed: "2"', "lusmid_author_role: data_owner",
          "lusmid_reviewer_role: qa_reviewer", "lusmid_review_date: 2026-12-09", "---", ""]
    return ("\n".join(fm) + body).encode("utf-8")


# ---- quality claims, computed in plain Python (definitions in build/STAGE2_DESIGN.md) -------------------

def _measure(kind, values, allowed=None, parse=None):
    present = [v for v in values if v != ""]
    if kind == "completeness":
        return len(present) / len(values) if values else 1.0
    if not present:
        return 1.0
    if kind == "uniqueness":
        return len(set(present)) / len(present)
    if kind == "type_conformance":
        ok = 0
        for v in present:
            try:
                parse(v)
                ok += 1
            except ValueError:
                pass
        return ok / len(present)
    if kind == "code_validity":
        return sum(1 for v in present if v in allowed) / len(present)
    raise ValueError(kind)


# R10-01: evidence is a path or pointer; the form of the spec's own example (10.6). Folded from P18.
EVIDENCE_RECOMPUTED = "conformance_report.json#P1-QUA-02"

SUBDIM = {"completeness": ("extensiveness", "completeness"), "uniqueness": ("coherence", "uniqueness"),
          "type_conformance": ("coherence", "conformance"), "code_validity": ("coherence", "conformance")}


def claim(cid, table_name, field, kind, result, target, tolerance=0.0005):
    dim, sub = SUBDIM[kind]
    return {"id": cid, "dimension": dim, "sub_dimension": sub, "scope": {"table": table_name, "field": field},
            "measure": kind, "method_ref": f"lusmid-validate:{kind}", "result": round(result, 4), "target": target,
            "tolerance": tolerance, "evidence": EVIDENCE_RECOMPUTED,
            "checked_at": "2026-12-08T16:00:00+00:00", "checked_by_role": "data_engineer",
            "tool": "lusmid-validate", "tool_version": __version__}


def retained_hash_list(retained_in, raw, id_col=0):
    """Hash list of a retained raw set (P28, spec_issues_P28_frame.md P28F-7): one row per record of the raw CSV
    with the set's retained_in, the record ID and the sha256 of the record's line as retained."""
    rows = []
    for line in raw.decode("utf-8").splitlines()[1:]:
        if line:
            rows.append([retained_in, next(csv.reader([line]))[id_col], sha(line.encode("utf-8"))])
    return csv_bytes(["retained_in", "record_id", "record_sha256"], rows)


def _col(header, rows, name):
    i = header.index(name)
    return [r[i] for r in rows]


# ---- shared plumbing ---------------------------------------------------------------------------------------

class Draft:
    def __init__(self, kind):
        self.kind = kind
        self.desc = None
        self.files = {}
        self.docs = {}
        self.qms = []
        self.meta = None
        self.release = False
        self.notes = {}  # free-form values tests may want (row counts, hashes of intermediates)


class Built(tuple):
    """(root, qms_index); also .desc, .meta_path, .draft."""
    def __new__(cls, root, qms_index, desc=None, meta_path=None, draft=None):
        t = super().__new__(cls, (root, qms_index))
        t.root, t.qms_index, t.desc, t.meta_path, t.draft = root, qms_index, desc, meta_path, draft
        return t


def _extend(draft):
    for part in EXT_PARTS:
        try:
            mod = importlib.import_module(f"helpers_l2_{part}")
        except ModuleNotFoundError as e:
            if e.name != f"helpers_l2_{part}":
                raise
            continue
        fn = getattr(mod, f"extend_{draft.kind}", None)
        if fn:
            fn(draft)


def _write_files(root, draft):
    for rel, b in draft.files.items():
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b)
    for rel, obj in draft.docs.items():
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(json_bytes(obj))
    write_descriptor(root, draft.desc)


QMS_HEADER = ["ref_id", "system", "document_id", "version", "status", "effective_from", "effective_to", "approved_at",
              "sha256", "bound_sha256"]


def write_qms(path, rows):
    with open(path, "wb") as f:
        f.write(csv_bytes(QMS_HEADER, [[str(r.get(k, "")) for k in QMS_HEADER] for r in rows]))


def qms_row(p, **kw):
    r = {k: p.get(k, "") for k in QMS_HEADER}
    r["status"] = "effective"
    r.update(kw)
    return r


_TEMPLATES = {}


def _from_template(kind, folder, maker, **kw):
    """Copy a session-cached build of the unmutated package (paths inside are relative, so a copy is valid)."""
    if kind not in _TEMPLATES:
        base = tempfile.mkdtemp(prefix=f"lusmid_l2_{kind}_")
        _TEMPLATES[kind] = maker(os.path.join(base, "pkg"), _cache=False, **kw)
    t = _TEMPLATES[kind]
    folder = str(folder)
    if os.path.exists(folder) and os.listdir(folder):
        raise ValueError(f"{folder} is not empty")
    if os.path.exists(folder):
        os.rmdir(folder)
    shutil.copytree(t.root, folder)
    qms = meta = None
    if t.qms_index:
        qms = os.path.join(os.path.dirname(folder), os.path.basename(folder) + "_qms_index.csv")
        shutil.copyfile(t.qms_index, qms)
        if t.meta_path:
            meta = os.path.splitext(qms)[0] + ".meta.json"
            shutil.copyfile(t.meta_path, meta)
    return Built(folder, qms, copy.deepcopy(t.desc), meta, t.draft)


# ---- public_reference package ----------------------------------------------------------------------------

PUBLIC_BODY = """# Fictional monthly exports (LUSMID Level 2 test package, public_reference)

**Everything in this package is fictional.** The statistics office, the destinations (XA, XB) and every number
were written for the LUSMID self-check tests. No real organisation or person is described.

## Motivation

Test input for the Level 2 checks of the LUSMID self-check tool on a public reference package.

## Composition

One row is one month and one fictional destination: six rows, January to March 2026, two destinations. The value
is in thousands of euro; a derived column gives millions of euro. Every record is synthetic. No personal data.

## Collection

Retrieved by a fictional collector service from a fictional open-data table (provenance.json). One duplicated
row in the retrieved file was removed and is listed in exclusions.csv.

## Preprocessing/cleaning/labelling

One duplicate row removed; one derived column (value in millions of euro). Both are provenance activities.

## Uses

Software tests of the self-check tool.

### Known biases

Six hand-written rows; no real trade pattern is shown.

Not for:
- any real trade or economic statement
- training or testing a model

## Distribution

Public, CC BY 4.0. Nothing in it came from a real source.

## Maintenance

Maintained with the test suite (tests/helpers_l2.py); changes follow the code history.
"""


def _public_draft():
    d = Draft("public")
    header = ["row_id", "period", "destination_code", "value_eur_thousand", "value_eur_million", "is_synthetic"]
    base = [("EXP-0001", "2026-01", "XA", "1250.5"), ("EXP-0002", "2026-01", "XB", "830.0"),
            ("EXP-0003", "2026-02", "XA", "1311.2"), ("EXP-0004", "2026-02", "XB", "790.4"),
            ("EXP-0005", "2026-03", "XA", "1402.9"), ("EXP-0006", "2026-03", "XB", "812.6")]
    rows = [[i, p, c, v, f"{float(v) / 1000:.4f}", "true"] for i, p, c, v in base]
    raw_header = header[:4]
    raw_rows = [r[:4] for r in rows]
    raw_rows.insert(6, ["EXP-0007", "2026-03", "XB", "812.6"])  # duplicate of EXP-0006 in the source file
    raw = csv_bytes(raw_header, raw_rows)
    data = csv_bytes(header, rows)
    d.files["data/exports.csv"] = data
    d.files["README.md"] = card("Fictional monthly exports (LUSMID L2 test)", "cc-by-4.0", ["tabular", "synthetic"],
                                PUBLIC_BODY)
    excl = csv_bytes(["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at",
                      "retained_in", "table"],
                     [["EXP-0007", "package", "DUPLICATE_ROW", "Exact duplicate of EXP-0006 in the retrieved file",
                       ENGINEER, "2026-12-08T11:00:00+00:00", "sha256:" + sha(raw), "exports"]])
    d.files["exclusions.csv"] = excl
    d.files["evidence/retained_records.csv"] = retained_hash_list("sha256:" + sha(raw), raw)
    d.notes.update(raw_sha=sha(raw), raw_rows=len(raw_rows), rows=len(rows))
    d.docs["evidence/refs.json"] = {"$schema": REFS_SCHEMA, "refs": [
        {"ref_id": "ref-pub-log-01", "kind": "audit_trail_export", "system": "collector:LOG-01",
         "document_id": "COLLECT-LOG-2026-12-08", "version": "1", "retrieved_at": RETRIEVED,
         "attested_by": ENGINEER}]}
    commit = "3f2a9c1d0b7e4a5f6c8d9e0a1b2c3d4e5f6a7b8c"
    d.docs["provenance.json"] = {
        "$schema": S + "provenance.schema.json",
        "activities": [
            {"id": "act-retrieve-01", "activity_type": "retrieval", "run_id": "run-2026-12-08-01",
             "started_at": "2026-12-08T10:00:00+00:00", "ended_at": "2026-12-08T10:02:10+00:00",
             "code": {"repo_commit": commit}, "parameters": {"table": "FX-EXPORTS", "months": "2026-01..2026-03"},
             "agents": [{"id": "svc-collector-01", "kind": "system", "role": "collector"}],
             "used": [{"entity": "src-fictional-stats-table", "source_system_id": "opendata:FICTIONAL-STATS-01",
                       "extraction_method": "report_export", "original_medium": "electronic",
                       "record_status": "derived_extract", "row_count": len(raw_rows)}],
             "generated": [{"entity": "raw/exports_raw.csv", "sha256": sha(raw), "row_count": len(raw_rows)}]},
            {"id": "act-derive-01", "activity_type": "derivation", "run_id": "run-2026-12-08-02",
             "started_at": "2026-12-08T10:05:00+00:00", "ended_at": "2026-12-08T10:05:03+00:00",
             "code": {"repo_commit": commit}, "parameters": {"dedupe_on": ["period", "destination_code"],
                                                             "divide_by": 1000},
             "agents": [{"id": "svc-collector-01", "kind": "system", "role": "collector"}],
             "used": [{"entity": "raw/exports_raw.csv", "sha256": sha(raw)}],
             "generated": [{"entity": "data/exports.csv", "sha256": sha(data), "row_count": len(rows)}]}],
        "transfer": {"method": "report_export", "source_count": len(raw_rows), "package_count": len(rows),
                     "excluded_count": 1,
                     "control_totals": {"before": sha(raw), "after": list_hash([("data/exports.csv", sha(data))]),
                                        "kind": "sha256"},
                     "audit_trail_ref": "ref-pub-log-01"}}
    t = "exports"
    vals = {h: _col(header, rows, h) for h in header}
    d.docs["quality.json"] = {"$schema": S + "quality.schema.json", "claims": [
        claim("q-pub-01", t, "value_eur_thousand", "completeness", _measure("completeness", vals["value_eur_thousand"]),
              1.0),
        claim("q-pub-02", t, "row_id", "uniqueness", _measure("uniqueness", vals["row_id"]), 1.0),
        claim("q-pub-03", t, "value_eur_thousand", "type_conformance",
              _measure("type_conformance", vals["value_eur_thousand"], parse=float), 1.0),
        claim("q-pub-04", t, "destination_code", "code_validity",
              _measure("code_validity", vals["destination_code"], allowed={"XA", "XB"}), 1.0)]}
    fields = [
        fld("row_id", "string", "Row identifier"),
        fld("period", "yearmonth", "Reference month"),
        fld("destination_code", "string", "Fictional destination code", categories=["XA", "XB"]),
        fld("value_eur_thousand", "number", "Export value, thousand euro", **{"lusmid:unit": "{thousand_EUR}"}),
        derived("value_eur_million", "number", "Export value, million euro", "act-derive-01",
                **{"lusmid:unit": "{million_EUR}"}),
        fld("is_synthetic", "boolean", "Always true: every record is fictional (R6-34)"),
    ]
    res = [table("exports", "data/exports.csv", fields, ["row_id"], "Fictional monthly exports, one row per month "
                                                                      "and destination"),
           evidence("refs", "evidence/refs.json", "Pointers used in this package (fictional)"),
           evidence("provenance", "provenance.json", "Provenance of every resource (clause 9)"),
           evidence("quality", "quality.json", "Quality claims (clause 10)"),
           evidence("exclusions", "exclusions.csv", "Excluded records (R9-05)", "text/csv"),
           evidence("retained_records", "evidence/retained_records.csv",
                    "Hash list of the retained raw set (R9-05)", "text/csv"),
           {"name": "readme", "path": "README.md", "lusmid:role": "card", "mediatype": "text/markdown"},
           view("dcat", "dcat.jsonld", "application/ld+json", "DCAT-AP 3.0.1 view generated by lusmid build (5.8.3)")]
    res[0]["lusmid:synthetic"] = True
    d.desc = {
        "$schema": PROFILE,
        "name": "lusmid-l2-test-fictional-exports",
        "title": "Fictional monthly exports (LUSMID Level 2 test package)",
        "description": "Fictional public_reference package for the LUSMID Level 2 self-check tests. Synthetic.",
        "homepage": "https://example.org/lusmid-tests/fictional-exports",
        "contributors": [{"title": "LUSMID test suite (fictional publisher)", "roles": ["creator"]}],
        "lusmid": {
            "spec": SPEC, "level_claimed": "2", "profiles": ["lusmid:public-reference/0.1"],
            "record_class": "public_reference", "access": "public", "personal_data": "none",
            "licences": [{"name": "CC-BY-4.0"}], "dataset_version": "1.0.0+data.2026-12-08", "frozen": True,
            "regulatory_baseline": BASELINE, "created_at": CREATED_AT, "synthetic_example": True,
            "external_anchor": {"kind": "doi_record", "doi": "10.0000/lusmid-test.fictional-exports.v1",
                                "uri": "https://example.org/lusmid-tests/doi/fictional-exports-v1"},
        },
        "resources": res,
        # DCAT-AP inputs for dcat.jsonld (build-defined block, spec_issues_P20.md P20-3). Folded from P20.
        "keywords": ["fictional", "exports", "lusmid test"],
        "lusmid:dcat": {
            "theme": [{"code": "ECON", "label": "Economy and finance"}],
            "spatial": [{"iri": "https://example.org/lusmid-tests/place/fictional-region-x",
                         "bbox": "POLYGON((0 0, 1 0, 1 1, 0 1, 0 0))", "centroid": "POINT(0.5 0.5)"}],
            "temporal": {"start": "2026-01-01", "end": "2026-03-31"},
            "publisher_type": "NonProfitOrganisation",
            "contact_point": {"name": "LUSMID test suite contact (fictional)",
                              "url": "https://example.org/lusmid-tests/contact"},
            "availability": "STABLE",
            "licence_types": {"CC-BY-4.0": "Attribution"},
        },
    }
    return d


def make_public(folder, mutate=None, after=None, _cache=True):
    """Good public_reference package claiming Level 2. Returns Built(root, None)."""
    folder = str(folder)
    if _cache and mutate is None and after is None:
        return _from_template("public", folder, make_public)
    d = _public_draft()
    _extend(d)
    if mutate:
        mutate(d)
    os.makedirs(folder, exist_ok=True)
    _write_files(folder, d)
    build(folder, strict=True)
    with open(os.path.join(folder, "datapackage.json"), encoding="utf-8") as f:
        desc = json.load(f)
    b = Built(folder, None, desc, None, d)
    if after:
        after(b)
    return b


# ---- gmp_record package (gmp-record + qc-results + batch-process) ---------------------------------------

# Pseudonymisation (fictional): source-system user IDs -> pseudonyms. The map itself stays in the (fictional) QMS.
PSEUDO = {"LIMSUSR-0042": "U-7Q2K9P", "LIMSUSR-0017": "U-4TR7JS", "MESUSR-0105": "U-2PL6QE",
          "MESUSR-0211": "U-8ZN1VB", "QMSUSR-0007": QA, "QMSUSR-0033": "U-6WB3NF"}
SRC = {v: k for k, v in PSEUDO.items()}
SYSTEMS = {"lims": "lims:LIMS-01", "mes": "mes:MES-01", "qms": "eqms:QMS-01", "hist": "historian:HIST-01"}

QC_HEADER = ["result_id", "sample_id", "batch_id", "test_method_id", "test_method_version", "spec_id",
             "specification_version", "limit_min", "limit_high", "result_value", "unit", "within_limits", "analyst",
             "analyst_role", "instrument_id", "processing_method_version", "raw_data_ref", "oos_flag", "oot_flag",
             "result_status", "investigation_ref", "recorded_at", "review_status", "reviewed_by", "reviewed_at",
             "is_synthetic"]
BATCH_HEADER = ["record_id", "batch_id", "product_id", "material_id", "line_id", "equipment_id", "recipe_id",
                "recipe_version", "unit_procedure_id", "operation_id", "phase_id", "phase_start", "phase_end",
                "parameter_tag", "setpoint", "actual_value", "unit", "operator", "operator_role", "recorded_at",
                "review_status", "reviewed_by", "reviewed_at", "approved_by", "approved_at", "signature_meaning",
                "is_synthetic"]
TS_HEADER = ["point_id", "sequence", "tag_id", "ts", "value", "unit", "hist_quality", "batch_id", "equipment_id",
             "is_synthetic"]
DEV_HEADER = ["deviation_id", "batch_id", "opened_at", "category", "description", "redaction_status", "raised_by",
              "raised_by_role", "closed_at", "review_status", "reviewed_by", "reviewed_at", "is_synthetic"]
ACTOR_COLS = {"analyst", "reviewed_by", "operator", "approved_by", "raised_by"}


def _qc_rows():
    a1, a2, rv = "U-7Q2K9P", "U-4TR7JS", "U-6WB3NF"
    out = []
    n = 0
    for b, day in (("FX-L2-B001", 3), ("FX-L2-B002", 5)):
        for code, val, lo, hi in (("ASSAY", "99.1", "95.0", "105.0"), ("DISS30", "91.4", "80.0", ""),
                                  ("WATER", "1.8", "", "3.0")):
            n += 1
            t = f"2026-11-{day + 1:02d}T{8 + n % 6:02d}:15:00+00:00"
            out.append([f"QCR-{n:04d}", f"SMP-{b[-4:]}-{code}", b, f"TM-{code}", "2.1.0", f"SPEC-FX-A-{code}", "4.0.0", lo, hi,
                        val, "%", "", a1 if n % 2 else a2, "qc_analyst", "INS-HPLC-01" if code != "WATER" else
                        "INS-KF-01", "PM-3.1", f"cds:CDS-01/RUN-{2600 + n}", "false", "false", "reportable", "", t,
                        "approved", rv, t.replace(":15:00", ":45:00")])
    # an invalidated assay (laboratory error, investigated) and its reportable retest: R6-21 keeps both
    t = "2026-11-06T13:10:00+00:00"
    out.insert(3, ["QCR-0099", "SMP-B002-ASSAY", "FX-L2-B002", "TM-ASSAY", "2.1.0", "SPEC-FX-A-ASSAY", "4.0.0", "95.0",
                   "105.0", "91.2", "%", "", a2, "qc_analyst", "INS-HPLC-01", "PM-3.1", "cds:CDS-01/RUN-2699", "true",
                   "false", "invalidated", "ref-inv-01", t, "approved", rv, "2026-11-06T16:00:00+00:00"])
    for r in out:  # derived field (act-derive-01)
        v, lo, hi = float(r[9]), r[7], r[8]
        r[11] = "true" if (lo == "" or v >= float(lo)) and (hi == "" or v <= float(hi)) else "false"
        r.append("true")
    return out


def _batch_rows():
    out = []
    n = 0
    for b, day in (("FX-L2-B001", 2), ("FX-L2-B002", 4)):
        for up, op, ph, eq, tag, sp, act, h in (("UP-GRAN", "OP-GRAN-01", "PH-WET-MIX", "EQ-GRAN-01", "TT-101", "25.0",
                                                 "25.4", 8),
                                                ("UP-DRY", "OP-DRY-01", "PH-DRY", "EQ-DRY-01", "TT-201", "60.0", "59.6",
                                                 11)):
            n += 1
            s, e = f"2026-11-{day:02d}T{h:02d}:00:00+00:00", f"2026-11-{day:02d}T{h + 2:02d}:30:00+00:00"
            rec = f"2026-11-{day:02d}T{h + 2:02d}:40:00+00:00"
            out.append([f"BR-{n:04d}", b, "PRD-FX-A", "MAT-FX-API-01", "LINE-1", eq, "RCP-FX-A", "3.2.0", up, op, ph, s, e,
                        tag, sp, act, "Cel", "U-2PL6QE" if n % 2 else "U-8ZN1VB", "operator", rec, "approved",
                        "U-6WB3NF", f"2026-11-{day:02d}T{h + 3:02d}:00:00+00:00", QA,
                        f"2026-11-{day:02d}T{h + 4:02d}:00:00+00:00", "approved", "true"])
    return out


def _ts_rows(with_duplicate):
    out = []
    seq = 0
    for i in range(6):
        for tag, base in (("TT-201", 60.0), ("TT-202", 41.0)):
            seq += 1
            t = f"2026-11-02T11:{i:02d}:00+00:00"
            out.append([f"TS-{seq:06d}", str(seq), tag, t, f"{base + (i % 3) * 0.2 - 0.2:.1f}", "Cel", "good",
                        "FX-L2-B001", "EQ-DRY-01", "true"])
            if with_duplicate and seq == 7:
                seq += 1
                dup = list(out[-1])
                dup[0], dup[1] = f"TS-{seq:06d}", str(seq)
                out.append(dup)
            elif not with_duplicate and seq == 7:
                seq += 1  # TS-000008 (the duplicate) was removed; ids and sequence numbers keep their source values
    return out


def _dev_rows(redacted):
    who = "[PSEUDONYM U-2PL6QE]" if redacted else "MESUSR-0105"
    return [["DEV-2026-101", "FX-L2-B001", "2026-11-02T12:05:00+00:00", "equipment",
             f"Dryer inlet temperature alarm acknowledged 12 minutes late by {who}; batch held for review.",
             "pseudonymised" if redacted else "", "U-2PL6QE", "operator", "2026-11-09T10:00:00+00:00", "approved",
             QA, "2026-11-09T10:30:00+00:00", "true"],
            ["DEV-2026-102", "FX-L2-B002", "2026-11-04T15:20:00+00:00", "documentation",
             "Label reconciliation differed by two labels; the recount matched the issued quantity.",
             "not_needed" if redacted else "", "U-8ZN1VB", "operator", "", "reviewed", "U-6WB3NF",
             "2026-11-05T09:00:00+00:00", "true"]]


def _to_source_ids(header, rows):
    """Undo the pseudonymisation for the (fictional) pre-pseudonymisation extracts."""
    idx = [i for i, h in enumerate(header) if h in ACTOR_COLS]
    out = []
    for r in rows:
        r = list(r)
        for i in idx:
            r[i] = SRC.get(r[i], r[i])
        out.append(r)
    return out


GMP_BODY = """# Fictional tablet plant, Level 2 test package (gmp_record, qc-results, batch-process)

**Everything in this package is fictional.** The plant, products, systems (LIMS-01, MES-01, QMS-01, HIST-01),
the pseudonymous people (IDs such as U-7Q2K9P) and every number were written for the LUSMID self-check tests. It
shows the format of a Level 2 `gmp_record` package. It can never be GMP evidence.

## Motivation

Test input for the Level 2 checks of the LUSMID self-check tool. The fictional QA scope decision places the package
in GMP scope so that every gmp-record item can be tested.

## Composition

Four tables and one code list. `qc_results`: one row per release test result (7 rows, two batches), including one
invalidated assay kept with its investigation pointer and its reportable retest. `batch_records`: one row per
phase parameter (4 rows). `process_timeseries`: historian values in long form (12 rows, two temperature tags).
`deviations`: one row per deviation (2 rows); the free-text description is pseudonymised and each row carries a
redaction status. Actor IDs are pseudonyms; the identity map stays in the fictional QMS.

## Collection

Extracted from the fictional systems of record through validated interfaces (provenance.json). One duplicated
historian point was removed and is listed in exclusions.csv. A second person compared a sample with the source.

## Preprocessing/cleaning/labelling

Derivation of `within_limits`, pseudonymisation of actor IDs and of names in free text
(evidence/preprocessing.json), and removal of one duplicate historian point.

## Uses

Software tests of the self-check tool.

### Known biases

A handful of hand-written rows; no real process variation is shown.

Not for:
- any real GMP decision, such as batch release
- training, tuning or testing a real model

## Distribution

Restricted. Residency IE; no external LLM use. Nothing in it came from a real site.

## Maintenance

Maintained with the test suite (tests/helpers_l2.py); changes follow the code history.
"""


def _refs_gmp(doc_sha):
    def p(ref_id, kind, system, doc, version="1", **kw):
        d = {"ref_id": ref_id, "kind": kind, "system": system, "document_id": doc, "version": version}
        d.update(kw)
        d.update(retrieved_at=RETRIEVED, attested_by=QA)
        return d
    q = SYSTEMS["qms"]
    refs = [
        p("ref-scope-01", "approval", q, "QA-SCOPE-0101", approved_at="2026-10-01T10:00:00+00:00",
          sha256=doc_sha("scope")),
        p("ref-crit-01", "approval", q, "QA-CRIT-0101", approved_at="2026-10-01T11:00:00+00:00",
          sha256=doc_sha("criticality")),
        p("ref-risk-01", "approval", q, "QA-RISK-0101", approved_at="2026-10-01T11:30:00+00:00",
          sha256=doc_sha("risk")),
        p("ref-val-lims-01", "validation_report", q, "VAL-LIMS-0002", "2"),
        p("ref-val-mes-01", "validation_report", q, "VAL-MES-0001", "3"),
        p("ref-val-qms-01", "validation_report", q, "VAL-QMS-0001", "4"),
        p("ref-val-hist-01", "validation_report", q, "VAL-HIST-0001", "2"),
        p("ref-val-hist-auto-01", "validation_report", q, "VAL-HIST-0003", "1"),
        p("ref-cc-etl-01", "change_control", q, "CC-2026-0412", "1"),
        p("ref-sop-extract-01", "sop", q, "SOP-DATA-0007", "2", effective_from="2026-01-01"),
        p("ref-idmap-01", "verification_record", q, "IDMAP-PSEUDO-0001", "12"),
        p("ref-xfer-at-01", "audit_trail_export", q, "ATX-XFER-2026-12-08", "1"),
        p("ref-sdv-01", "verification_record", q, "SDV-2026-12-08", "1"),
        p("ref-inv-01", "deviation", q, "INV-2026-0311", "1"),
        p("ref-atr-xfer-01", "verification_record", q, "ATR-XFER-2026-12-08", "1"),
    ]
    for key, sysid in SYSTEMS.items():
        up = key.upper()
        refs += [p(f"ref-sop-atr-{key}", "sop", q, f"SOP-ATR-{up}", "3", effective_from="2026-01-01"),
                 p(f"ref-atr-routine-{key}", "verification_record", q, f"ATR-ROUTINE-{up}-2026-11", "1"),
                 p(f"ref-at-copy-{key}", "audit_trail_export", q, f"ATX-COPY-{up}", "1")]
    return refs


def _gmp_draft():
    d = Draft("gmp")
    d.release = True

    def doc_sha(name):
        return sha(f"FICTIONAL QMS record '{name}' for the LUSMID Level 2 test package".encode())

    # final (packaged) tables
    qc, batch, ts, dev = _qc_rows(), _batch_rows(), _ts_rows(False), _dev_rows(True)
    codelist = csv_bytes(["code", "label", "final", "version"],
                         [["entered", "Entered, not reviewed", "false", "2026.1.0"],
                          ["reviewed", "Second-person reviewed", "true", "2026.1.0"],
                          ["approved", "Approved with e-signature", "true", "2026.1.0"]])
    files = {
        "data/qc_results.csv": csv_bytes(QC_HEADER, qc),
        "data/batch_records.csv": csv_bytes(BATCH_HEADER, batch),
        "data/process_timeseries.csv": csv_bytes(TS_HEADER, ts),
        "data/deviations.csv": csv_bytes(DEV_HEADER, dev),
        "codelists/review_status.csv": codelist,
    }
    # intermediates (never packaged): extract -> derive -> pseudonymise; historian extract has the duplicate
    qc_hdr_x = [h for h in QC_HEADER if h != "within_limits"]
    wl = QC_HEADER.index("within_limits")
    x_qc = csv_bytes(qc_hdr_x, _to_source_ids(qc_hdr_x, [r[:wl] + r[wl + 1:] for r in qc]))
    x_qc_d = csv_bytes(QC_HEADER, _to_source_ids(QC_HEADER, qc))
    x_batch = csv_bytes(BATCH_HEADER, _to_source_ids(BATCH_HEADER, batch))
    ts_dup = _ts_rows(True)
    x_ts = csv_bytes(TS_HEADER, ts_dup)
    x_dev = csv_bytes(DEV_HEADER, _to_source_ids(DEV_HEADER, _dev_rows(False)))
    H = {k: sha(v) for k, v in files.items()}
    d.notes.update(extract_ts_sha=sha(x_ts), ts_extract_rows=len(ts_dup))

    excl = csv_bytes(["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at",
                      "retained_in", "table"],
                     [["TS-000008", "package", "DUPLICATE_POINT",
                       "Historian returned TS-000007 twice; rule DUP-01 of the approved exclusion rule set",
                       ENGINEER, "2026-12-08T09:20:00+00:00", "sha256:" + sha(x_ts), "process_timeseries"]])
    files["exclusions.csv"] = excl
    files["evidence/retained_records.csv"] = retained_hash_list("sha256:" + sha(x_ts), x_ts)
    files["evidence/retention_inputs.csv"] = csv_bytes(
        ["batch_id", "expiry_date", "qp_certification_date", "last_trial_end_date", "note"],
        [["FX-L2-B001", "2028-10-31", "2026-11-20", "", "fictional"],
         ["FX-L2-B002", "2028-11-30", "2026-11-24", "", "fictional"]])
    files["README.md"] = card("Fictional tablet plant (LUSMID L2 test)", "other", ["tabular", "synthetic"],
                              GMP_BODY)
    d.files = files

    refs = _refs_gmp(doc_sha)
    d.docs["evidence/refs.json"] = {"$schema": REFS_SCHEMA, "refs": refs}

    code = {"repo_commit": "9c41e7a2b5d8f0c3e6a9b2d5f8c1e4a7b0d3f6a9", "change_control_ref": "ref-cc-etl-01"}
    etl = [{"id": "S-ETL001", "kind": "system", "role": "extraction_service"},
           {"id": ENGINEER, "kind": "individual", "role": "data_engineer"}]

    def src(key, entity, rows):
        return {"entity": entity, "source_system_id": SYSTEMS[key], "validated_state_ref": f"ref-val-{key}-01",
                "extraction_method": "validated_interface", "original_medium": "electronic",
                "record_status": "derived_extract", "row_count": rows}

    def act(aid, atype, start, end, params, used, generated, run):
        return {"id": aid, "activity_type": atype, "run_id": run, "started_at": start, "ended_at": end,
                "code": dict(code), "parameters": params, "agents": copy.deepcopy(etl), "used": used,
                "generated": generated, "sop_refs": ["ref-sop-extract-01"]}

    data_paths = ["data/qc_results.csv", "data/batch_records.csv", "data/process_timeseries.csv",
                  "data/deviations.csv"]
    package_count = len(qc) + len(batch) + len(ts) + len(dev)
    d.docs["provenance.json"] = {
        "$schema": S + "provenance.schema.json",
        "activities": [
            act("act-extract-01", "extraction", "2026-12-08T08:00:00+00:00", "2026-12-08T08:14:09+00:00",
                {"window_start": "2026-11-01", "window_end": "2026-11-30", "batches": ["FX-L2-B001", "FX-L2-B002"]},
                [src("lims", "src-lims-results", len(qc)), src("mes", "src-mes-batch", len(batch)),
                 src("hist", "src-hist-dryer", len(ts_dup)), src("qms", "src-qms-deviations", len(dev)),
                 src("qms", "src-qms-codelists", 3)],
                [{"entity": "extract/qc_results.csv", "sha256": sha(x_qc), "row_count": len(qc)},
                 {"entity": "extract/batch_records.csv", "sha256": sha(x_batch), "row_count": len(batch)},
                 {"entity": "extract/process_timeseries.csv", "sha256": sha(x_ts), "row_count": len(ts_dup)},
                 {"entity": "extract/deviations.csv", "sha256": sha(x_dev), "row_count": len(dev)},
                 {"entity": "codelists/review_status.csv", "sha256": H["codelists/review_status.csv"],
                  "row_count": 3}], "run-2026-12-08-01"),
            act("act-curate-01", "curation", "2026-12-08T09:20:00+00:00", "2026-12-08T09:20:02+00:00",
                {"rule_set": "DUP-01", "key": ["tag_id", "ts"]},
                [{"entity": "extract/process_timeseries.csv", "sha256": sha(x_ts)}],
                [{"entity": "data/process_timeseries.csv", "sha256": H["data/process_timeseries.csv"],
                  "row_count": len(ts)}], "run-2026-12-08-02"),
            act("act-derive-01", "derivation", "2026-12-08T09:30:00+00:00", "2026-12-08T09:30:01+00:00",
                {"field": "within_limits", "rule": "limit_min <= result_value <= limit_high, empty limit = open"},
                [{"entity": "extract/qc_results.csv", "sha256": sha(x_qc)}],
                [{"entity": "extract/qc_results_derived.csv", "sha256": sha(x_qc_d), "row_count": len(qc)}],
                "run-2026-12-08-03"),
            act("act-pseudonymise-01", "pseudonymisation", "2026-12-08T09:40:00+00:00", "2026-12-08T09:40:05+00:00",
                {"identity_map_version": "12", "actor_fields": sorted(ACTOR_COLS),
                 "free_text_fields": ["deviations.description"]},
                [{"entity": "extract/qc_results_derived.csv", "sha256": sha(x_qc_d)},
                 {"entity": "extract/batch_records.csv", "sha256": sha(x_batch)},
                 {"entity": "extract/deviations.csv", "sha256": sha(x_dev)},
                 {"entity": "identity-map", "identity_map_ref": "ref-idmap-01"}],
                [{"entity": p, "sha256": H[p], "row_count": n}
                 for p, n in (("data/qc_results.csv", len(qc)), ("data/batch_records.csv", len(batch)),
                              ("data/deviations.csv", len(dev)))], "run-2026-12-08-04"),
        ],
        "transfer": {"method": "validated_interface", "source_count": package_count + 1,
                     "package_count": package_count, "excluded_count": 1,
                     "control_totals": {"before": sha(x_qc + x_batch + x_ts + x_dev),
                                        "after": list_hash([(p, H[p]) for p in data_paths]), "kind": "sha256"},
                     "audit_trail_ref": "ref-xfer-at-01"},
        "source_verification": {
            "sample_size": 6, "selection": "two records per source system, highest criticality first "
                                           "(criticality decision ref-crit-01)",
            "fields": ["result_value", "unit", "recorded_at", "analyst", "batch_id"], "differences": 0,
            "verifier": VERIFIER, "verified_at": "2026-12-08T14:00:00+00:00", "record_ref": "ref-sdv-01"},
    }

    qv = {h: _col(QC_HEADER, qc, h) for h in QC_HEADER}
    t = "qc_results"
    d.docs["quality.json"] = {"$schema": S + "quality.schema.json", "claims": [
        claim("q-qc-01", t, "result_value", "completeness", _measure("completeness", qv["result_value"]), 1.0),
        claim("q-qc-02", t, "result_id", "uniqueness", _measure("uniqueness", qv["result_id"]), 1.0),
        claim("q-qc-03", t, "result_value", "type_conformance",
              _measure("type_conformance", qv["result_value"], parse=float), 1.0),
        claim("q-qc-04", t, "review_status", "code_validity",
              _measure("code_validity", qv["review_status"], allowed={"entered", "reviewed", "approved"}), 1.0),
        claim("q-qc-05", t, "investigation_ref", "completeness", _measure("completeness", qv["investigation_ref"]),
              "sparse by design: only non-reportable results carry an investigation"),
        # R13-06 redaction-quality claim, checked by P2-TXT-01 (spec_issues_P23.md P23-13). Folded from P23. Not a
        # recomputable lusmid-validate measure, so P1-QUA-02 only validates it.
        {"id": "q-dev-redact-01", "dimension": "reliability", "sub_dimension": "accuracy",
         "scope": {"table": "deviations", "field": "description"},
         "measure": "false_redaction_rate",
         "method_ref": "second-person review of every redacted description against the source record (fictional)",
         "result": 0.0, "target": "no equipment or material name lost (false-redaction rate 0 on the verified sample)",
         "evidence": "ref-sdv-01", "checked_at": "2026-12-08T15:30:00+00:00", "checked_by_role": "qa_reviewer"},
    ]}
    d.docs["evidence/audit_trail_refs.json"] = {"$schema": S + "audit_trail_refs.schema.json", "systems": [
        {"source_system_id": sysid, "review_procedure_ref": f"ref-sop-atr-{key}",
         "routine_review": {"refs": [f"ref-atr-routine-{key}"], "scope": "per batch",
                            "statement": "records reviewed under the routine audit-trail review before final status"},
         "extraction_review": {"ref": "ref-atr-xfer-01", "reviewer": VERIFIER,
                               "reviewed_at": "2026-12-08T15:00:00+00:00",
                               "window_start": "2026-12-08T08:00:00+00:00",
                               "window_end": "2026-12-08T09:41:00+00:00"},
         "electronic_copy": {"obtainable": True, "ref": f"ref-at-copy-{key}"}}
        for key, sysid in SYSTEMS.items()]}
    d.docs["evidence/retention.json"] = {"$schema": S + "retention.schema.json", "entries": [
        {"retention_class": "batch_record_commercial", "product_type": "commercial",
         "basis": "Chapter 4 consultation draft s.4.77 (draft value): longer of expiry + 1 year and QP "
                  "certification + 5 years",
         "retain_until": "2031-11-24", "read_only": True, "location_class": "eqms_read_only_archive",
         "last_restore_test": "2026-11-02"}]}
    d.docs["evidence/preprocessing.json"] = {"$schema": S + "preprocessing.schema.json",
                                             "specified_at": "2026-12-01T10:00:00+00:00",
                                             "rationale": "Actor IDs and names in free text are pseudonymised before "
                                                          "packaging (R13-05, R13-06).",
                                             "steps": [
        {"id": "step-pseudonymise-01", "kind": "pseudonymisation", "parameters": {"identity_map_version": "12"},
         "code_hash": "9c41e7a2b5d8f0c3e6a9b2d5f8c1e4a7b0d3f6a9", "activity": "act-pseudonymise-01",
         "fields": [f"{tb}.{c}" for tb, cols in (("qc_results", ("analyst", "reviewed_by")),
                                                  ("batch_records", ("operator", "reviewed_by", "approved_by")),
                                                  ("deviations", ("raised_by", "reviewed_by"))) for c in cols]},
        {"id": "step-redact-01", "kind": "redaction", "parameters": {"pattern_set": "source-user-ids-v2",
                                                                     "replacement": "[PSEUDONYM <id>]"},
         "code_hash": "9c41e7a2b5d8f0c3e6a9b2d5f8c1e4a7b0d3f6a9", "activity": "act-pseudonymise-01",
         "fields": ["deviations.description"]}]}

    # ---- descriptor
    actor_d = "Pseudonymous ID of the person (fictional)"
    pseudo = {"lusmid:origin": "derived", "lusmid:derivedBy": "act-pseudonymise-01"}
    syn = fld("is_synthetic", "boolean", "Always true: every record is fictional (R6-34)")
    rs = fld("review_status", "string", "Review state (site code list)",
             **{"lusmid:vocabulary": "codelists/review_status.csv"})
    fk_rs = {"fields": ["review_status"], "reference": {"resource": "review_status", "fields": ["code"]}}

    def gmp(sor):
        return {"lusmid:recordStatus": "derived_extract", "lusmid:originalMedium": "electronic",
                "lusmid:systemOfRecord": {"ref_id": sor}, "lusmid:manualEntry": True, "lusmid:reviewState": "all_final"}

    def actor(name, desc=actor_d):
        return fld(name, "string", desc, **pseudo)

    qc_fields = [
        fld("result_id", "string", "Result identifier"), fld("sample_id", "string", "Sample identifier"),
        fld("batch_id", "string", "Batch tested"), fld("test_method_id", "string", "Test method"),
        fld("test_method_version", "string", "Test method version"),
        fld("spec_id", "string", "Specification identifier"),
        fld("specification_version", "string", "Specification version"),
        fld("limit_min", "number", "Lower limit; empty when one-sided", **{"lusmid:unit": "%"}),
        fld("limit_high", "number", "Upper limit; empty when one-sided", **{"lusmid:unit": "%"}),
        fld("result_value", "number", "Reported result", **{"lusmid:unit": "%", "lusmid:criticality": "critical"}),
        fld("unit", "string", "Unit of the result (UCUM)"),
        derived("within_limits", "boolean", "Result within its limits", "act-derive-01"),
        actor("analyst"), fld("analyst_role", "string", "Role of the analyst"),
        fld("instrument_id", "string", "Instrument used"),
        fld("processing_method_version", "string", "Processing method version (R6-22)"),
        fld("raw_data_ref", "string", "Raw-data location in the chromatography data system"),
        fld("oos_flag", "boolean", "Out of specification"), fld("oot_flag", "boolean", "Out of trend"),
        fld("result_status", "string", "Result status (R6-20)",
            categories=["reportable", "invalidated", "under_investigation"]),
        fld("investigation_ref", "string", "Pointer (ref_id) to the investigation; empty when reportable"),
        fld("recorded_at", "datetime", "When the result was entered"), rs, actor("reviewed_by"),
        fld("reviewed_at", "datetime", "When the result was reviewed"), syn]
    qc_extra = gmp("ref-val-lims-01")
    qc_extra.update({
        "lusmid:profileTable": "qc_results",
        "lusmid:profileMap": {"specification_id": "spec_id", "limit_low": "limit_min", "result": "result_value"},
        "lusmid:alcoaMap": {"record_id": "result_id", "actor": "analyst", "actor_role": "analyst_role",
                            "recorded_at": "recorded_at", "source_system_id": {"constant": SYSTEMS["lims"]},
                            "instrument_or_equipment_id": "instrument_id", "batch_or_material_id": "batch_id",
                            "review_status": "review_status", "reviewed_by": "reviewed_by",
                            "reviewed_at": "reviewed_at"},
        "foreignKeys": [fk_rs]})

    batch_fields = [
        fld("record_id", "string", "Record identifier"), fld("batch_id", "string", "Batch"),
        fld("product_id", "string", "Product"), fld("material_id", "string", "Material"),
        fld("line_id", "string", "Line"), fld("equipment_id", "string", "Equipment"),
        fld("recipe_id", "string", "Master recipe"), fld("recipe_version", "string", "Master recipe version"),
        fld("unit_procedure_id", "string", "Unit procedure"), fld("operation_id", "string", "Operation"),
        fld("phase_id", "string", "Phase"), fld("phase_start", "datetime", "Phase start"),
        fld("phase_end", "datetime", "Phase end"), fld("parameter_tag", "string", "Parameter tag"),
        fld("setpoint", "number", "Setpoint", **{"lusmid:unit": "Cel"}),
        fld("actual_value", "number", "Actual value", **{"lusmid:unit": "Cel", "lusmid:criticality": "critical"}),
        fld("unit", "string", "Unit (UCUM)"), actor("operator"), fld("operator_role", "string", "Role of the operator"),
        fld("recorded_at", "datetime", "When the record was completed"), rs, actor("reviewed_by"),
        fld("reviewed_at", "datetime", "When the record was reviewed"), actor("approved_by", "Pseudonymous signer ID"),
        fld("approved_at", "datetime", "When the record was e-signed"),
        fld("signature_meaning", "string", "Meaning of the e-signature"), syn]
    batch_extra = gmp("ref-val-mes-01")
    batch_extra.update({
        "lusmid:profileTable": "batch",
        "lusmid:profileMap": {"site_id": {"constant": "SITE-FX-01"}, "area_id": {"constant": "AREA-OSD-2"},
                              "line_or_unit_id": "line_id", "procedure_id": "recipe_id",
                              "procedure_version": "recipe_version"},
        "lusmid:alcoaMap": {"record_id": "record_id", "actor": "operator", "actor_role": "operator_role",
                            "recorded_at": "recorded_at", "source_system_id": {"constant": SYSTEMS["mes"]},
                            "instrument_or_equipment_id": "equipment_id", "batch_or_material_id": "batch_id",
                            "review_status": "review_status", "reviewed_by": "reviewed_by",
                            "reviewed_at": "reviewed_at", "approved_by": "approved_by", "approved_at": "approved_at",
                            "signature_meaning": "signature_meaning"},
        "foreignKeys": [fk_rs]})

    ts_fields = [
        fld("point_id", "string", "Historian point identifier"),
        fld("sequence", "integer", "Historian sequence number", **{"lusmid:unit": "{count}"}),
        fld("tag_id", "string", "Tag"), fld("ts", "datetime", "Time of the value"),
        fld("value", "number", "Recorded value", **{"lusmid:unit": "Cel"}), fld("unit", "string", "Unit (UCUM)"),
        fld("hist_quality", "string", "Historian quality flag", categories=["good", "uncertain", "bad"]),
        fld("batch_id", "string", "Batch"), fld("equipment_id", "string", "Equipment"), syn]
    ts_extra = {"lusmid:recordStatus": "derived_extract", "lusmid:originalMedium": "electronic",
                "lusmid:systemOfRecord": {"ref_id": "ref-val-hist-01"}, "lusmid:manualEntry": False,
                "lusmid:profileTable": "time_series", "lusmid:retrievalMode": "recorded",
                "lusmid:timeSeries": {"sampling_interval": "PT1M", "compression": "none", "deadband": "0.1 Cel",
                                      "interpolation": "none", "time_zone": "UTC",
                                      "historian_id": SYSTEMS["hist"]},
                "lusmid:sequenceFields": ["sequence"],
                "lusmid:profileMap": {"timestamp": "ts", "quality_flag": "hist_quality"},
                "lusmid:alcoaMap": {"record_id": "point_id",
                                    "actor": {"constant": "S-HIST01", "actor_kind": "system",
                                              "evidence": {"ref_id": "ref-val-hist-auto-01"}},
                                    "actor_role": {"constant": "historian_service_account"},
                                    "recorded_at": "ts", "source_system_id": {"constant": SYSTEMS["hist"]},
                                    "instrument_or_equipment_id": "equipment_id",
                                    "batch_or_material_id": "batch_id"}}

    dev_fields = [
        fld("deviation_id", "string", "Deviation identifier"), fld("batch_id", "string", "Batch concerned"),
        fld("opened_at", "datetime", "When the deviation was opened"),
        fld("category", "string", "Deviation category", categories=["equipment", "process", "documentation"]),
        fld("description", "string", "Free-text description, pseudonymised (R13-06)", **pseudo),
        fld("redaction_status", "string", "Per-record redaction status (R13-06)",
            categories=["pseudonymised", "redacted", "not_needed"]),
        actor("raised_by"), fld("raised_by_role", "string", "Role of the person who raised it"),
        fld("closed_at", "datetime", "When closed; empty while open"), rs, actor("reviewed_by"),
        fld("reviewed_at", "datetime", "When reviewed"), syn]
    dev_extra = gmp("ref-val-qms-01")
    dev_extra.update({
        "lusmid:alcoaMap": {"record_id": "deviation_id", "actor": "raised_by", "actor_role": "raised_by_role",
                            "recorded_at": "opened_at", "source_system_id": {"constant": SYSTEMS["qms"]},
                            "batch_or_material_id": "batch_id", "review_status": "review_status",
                            "reviewed_by": "reviewed_by", "reviewed_at": "reviewed_at"},
        "foreignKeys": [fk_rs]})

    res = [
        table("qc_results", "data/qc_results.csv", qc_fields, ["result_id"],
              "Fictional release test results, one row per result", qc_extra),
        table("batch_records", "data/batch_records.csv", batch_fields, ["record_id"],
              "Fictional batch records, one row per phase parameter", batch_extra),
        table("process_timeseries", "data/process_timeseries.csv", ts_fields, ["point_id"],
              "Fictional historian values in long form", ts_extra),
        table("deviations", "data/deviations.csv", dev_fields, ["deviation_id"],
              "Fictional deviations, one row per deviation", dev_extra),
        table("review_status", "codelists/review_status.csv",
              [fld("code", "string", "Review status code"), fld("label", "string", "Label"),
               fld("final", "boolean", "Final review status"), fld("version", "string", "Code list version")],
              ["code"], "Code list of review states", role="codelist"),
    ]
    for r in res:
        r["lusmid:synthetic"] = True
    res += [evidence("refs", "evidence/refs.json", "QMS pointers used in this package (fictional)"),
            evidence("provenance", "provenance.json", "Provenance of every resource (clause 9)"),
            evidence("quality", "quality.json", "Quality claims (clause 10)"),
            evidence("exclusions", "exclusions.csv", "Excluded records (R9-05)", "text/csv"),
            evidence("retained_records", "evidence/retained_records.csv",
                     "Hash list of the retained raw set (R9-05)", "text/csv"),
            evidence("audit_trail_refs", "evidence/audit_trail_refs.json", "Audit-trail linkage (R6-11)"),
            evidence("retention", "evidence/retention.json", "Retention (R6-15)"),
            evidence("retention_inputs", "evidence/retention_inputs.csv", "Per-batch retention inputs (R6-15)",
                     "text/csv"),
            evidence("preprocessing", "evidence/preprocessing.json", "Pre-processing steps (R13-06)"),
            {"name": "readme", "path": "README.md", "lusmid:role": "card", "mediatype": "text/markdown"},
            view("odcs", "odcs.yaml", "application/yaml", "ODCS v3.2.0 data contract generated by lusmid build (5.8.2)")]
    d.desc = {
        "$schema": PROFILE,
        "name": "lusmid-l2-test-fictional-tablet-plant",
        "title": "Fictional tablet plant: QC, batch, historian and deviation records (LUSMID Level 2 test)",
        "description": "FICTIONAL gmp_record package for the LUSMID Level 2 self-check tests. Every record is "
                       "synthetic; it can never be GMP evidence.",
        "homepage": "https://example.org/lusmid-tests/fictional-tablet-plant-l2",
        "contributors": [{"title": "LUSMID test suite (fictional publisher)", "roles": ["creator"]}],
        "lusmid": {
            "spec": SPEC, "level_claimed": "2",
            "profiles": ["lusmid:gmp-record/0.1", "lusmid:qc-results/0.1", "lusmid:batch-process/0.1"],
            "record_class": "gmp_record", "access": "restricted", "personal_data": "pseudonymised",
            "licences": [{"name": "LicenseRef-lusmidtests-restricted",
                          "path": "https://example.org/lusmid-tests/terms/restricted"}],
            "dataset_version": "1.0.0+data.2026-12-08", "frozen": True, "regulatory_baseline": BASELINE,
            "created_at": CREATED_AT, "residency": ["IE"], "external_llm_allowed": False,
            "actor_id_pattern": "^(U|S)-[A-Z0-9]{6}$", "identity_map_ref": {"ref_id": "ref-idmap-01"},
            "synthetic_example": True,
            "governance": {
                "gmp_scope_decision": {"decision": "in_gmp",
                                       "approval": {"ref_id": "ref-scope-01", "sha256": doc_sha("scope")}},
                "data_criticality": {"class": "high", "rationale": "Feeds release-relevant QC and batch review "
                                                                   "(fictional)",
                                     "pointer": {"ref_id": "ref-crit-01", "sha256": doc_sha("criticality")}},
                "data_risk": {"class": "medium", "rationale": "Validated interfaces; second-person source "
                                                             "verification (fictional)",
                              "pointer": {"ref_id": "ref-risk-01", "sha256": doc_sha("risk")}},
                "data_owner": {"role": "qc_data_owner", "id": "U-6WB3NF"},
                "process_sme": {"role": "process_sme", "id": "U-2PL6QE"},
                "qa_approver": {"role": "qa_approver", "id": QA},
                "regulated_user": {"name": "Fictional Tablet Company (test entity, not real)"},
            },
        },
        "resources": res,
    }

    # QMS index export (outside the package) and its companion meta file (R13-10, R13-10a)
    d.qms = [qms_row(p, effective_from=p.get("effective_from") or "2026-01-01") for p in refs]
    export_if = {"ref_id": "ref-qms-export-if-01", "kind": "validation_report", "system": SYSTEMS["qms"],
                 "document_id": "VAL-QMS-EXPORT-0002", "version": "1", "retrieved_at": RETRIEVED, "attested_by": QA}
    d.qms.append(qms_row(export_if, effective_from="2026-01-01"))
    d.meta = {"$schema": S + "qms_index_meta.schema.json", "source_system": SYSTEMS["qms"],
              "exported_at": "2026-12-09T08:30:00+00:00", "exported_by": QA, "export_interface_ref": export_if}
    d.notes.update(package_count=package_count, release_doc_sha=doc_sha("package release"))
    return d


def _release(root, qms_path, draft, desc):
    """R6-14 b, R5-38: pre-release report, then release_ref.json bound to the package hash and the report."""
    from lusmid.cli import validate
    from lusmid.tables import clear_cache
    validate(root, out=root, quiet=True, qms_index=qms_path)
    clear_cache()
    with open(os.path.join(root, "conformance_report.json"), encoding="utf-8") as f:
        report_sha = json.load(f)["report_content_sha256"]  # owner decision 3 (M3)
    ph = desc["lusmid"]["package_hash"]
    ptr = {"ref_id": "ref-release-01", "kind": "package_release", "system": SYSTEMS["qms"],
           "document_id": "REL-PKG-2026-0007", "version": "1", "approved_at": "2026-12-09T10:00:00+00:00",
           "sha256": draft.notes["release_doc_sha"], "bound_sha256": ph, "retrieved_at": "2026-12-09T10:05:00+00:00",
           "attested_by": QA}
    with open(os.path.join(root, "release_ref.json"), "wb") as f:
        f.write(json_bytes({"$schema": S + "release_ref.schema.json", "pointer": ptr, "report_content_sha256": report_sha}))
    draft.qms.append(qms_row(ptr, bound_sha256=f"{ph};{report_sha}"))
    write_qms(qms_path, draft.qms)


def make_gmp(folder, mutate=None, after=None, release=True, _cache=True):
    """Good gmp_record package (gmp-record + qc-results + batch-process) claiming Level 2, with qms_index.csv and
    qms_index.meta.json written beside the folder (<folder>_qms_index.csv / .meta.json). Returns
    Built(root, qms_index_path). release=False skips the pre-release report and release_ref.json."""
    folder = str(folder)
    if _cache and mutate is None and after is None and release:
        return _from_template("gmp", folder, make_gmp)
    d = _gmp_draft()
    d.release = release
    _extend(d)
    if mutate:
        mutate(d)
    os.makedirs(folder, exist_ok=True)
    _write_files(folder, d)
    qms = os.path.join(os.path.dirname(folder), os.path.basename(folder) + "_qms_index.csv")
    write_qms(qms, d.qms)
    meta = None
    if d.meta is not None:
        meta = os.path.splitext(qms)[0] + ".meta.json"
        with open(meta, "wb") as f:
            f.write(json_bytes(d.meta))
    build(folder, strict=True)
    with open(os.path.join(folder, "datapackage.json"), encoding="utf-8") as f:
        desc = json.load(f)
    if d.release:
        _release(folder, qms, d, desc)
    b = Built(folder, qms, desc, meta, d)
    if after:
        after(b)
    return b

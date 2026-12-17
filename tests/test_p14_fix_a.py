"""P14 fixes, reviewer A (tables, values, package) and C-2 (table detection). FICTIONAL data only.

Each test reproduces a finding of the independent review; it failed before the fix."""
import copy
import json

import pyarrow as pa
import pyarrow.parquet as pq

from helpers import CSV, sha, write_package
from lusmid import schemas
from lusmid.cli import validate


def run(tmp_path, mutate=None):
    write_package(str(tmp_path), mutate)
    rep, _ = validate(str(tmp_path), quiet=True)
    return {c["id"]: c for c in rep["checks"]}


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def fld(desc, name, res=0):
    return next(f for f in desc["resources"][res]["schema"]["fields"] if f["name"] == name)


def put(desc, files, path, b, **res):
    """Add or replace a file; list it as a resource when res is given (bytes and hash filled in)."""
    files[path] = b
    if res:
        r = dict(res, path=path, bytes=len(b), hash="sha256:" + sha(b))
        desc["resources"] = [x for x in desc["resources"] if x.get("path") != path] + [r]


def set_main(desc, files, text):
    b = text.encode()
    files["data/batches.csv"] = b
    desc["resources"][0].update(bytes=len(b), hash="sha256:" + sha(b))


def pq_bytes(table):
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink)
    return sink.getvalue().to_pybytes()


HEAD = "batch_id,product_code,started_at,yield_pct,tablet_count,passed\r\n"


# ---- A-1 missingValues objects ---------------------------------------------------------------

def test_a1_missing_values_object_form(tmp_path):
    def m(desc, files):
        desc["resources"][0]["schema"]["missingValues"] = [{"value": "", "label": "not recorded"}]
        set_main(desc, files, HEAD + "FX-1,PRD-A,2027-01-04T08:00:00+00:00,,1,true\r\n")
    c = run(tmp_path, m)
    assert c["P1-DP-01"]["status"] == "pass", c["P1-DP-01"]
    assert c["P1-DP-02"]["status"] == "pass", c["P1-DP-02"]


def test_a1_table_level_placeholder_object_form_fails_val01(tmp_path):
    def m(desc, files):
        desc["resources"][0]["schema"]["missingValues"] = [{"value": "NA", "label": "not available"}]
    c = run(tmp_path, m)
    assert c["P1-VAL-01"]["status"] == "fail" and "NA" in msgs(c["P1-VAL-01"])


# ---- A-2 key names a field that does not exist -------------------------------------------------

def test_a2_primary_key_unknown_field(tmp_path):
    c = run(tmp_path, lambda d, f: d["resources"][0]["schema"].__setitem__("primaryKey", ["no_such_field"]))
    assert c["P1-DP-02"]["status"] == "fail" and "no_such_field" in msgs(c["P1-DP-02"])


# ---- A-3 enum by logical value ------------------------------------------------------------------

def test_a3_number_enum_matches_by_value(tmp_path):
    def m(desc, files):
        fld(desc, "yield_pct")["constraints"] = {"enum": [97.5, 96.1, 91]}  # CSV holds 91.0
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "pass", c["P1-DP-02"]


def test_a3_enum_still_catches_other_values(tmp_path):
    def m(desc, files):
        fld(desc, "yield_pct")["constraints"] = {"enum": [97.5, 96.1]}
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "fail" and "91.0" in msgs(c["P1-DP-02"])


def test_a3_integer_categories_match_by_value(tmp_path):
    def m(desc, files):
        fld(desc, "tablet_count")["categories"] = [120000, 118500, {"value": 110200, "label": "low"}]
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "pass", c["P1-DP-02"]


# ---- A-4 foreign keys by logical value ----------------------------------------------------------

def test_a4_foreign_key_number_matches_by_value(tmp_path):
    def m(desc, files):
        put(desc, files, "data/yields.csv", b"y\r\n97.5\r\n96.1\r\n91\r\n", name="yields", type="table",
            format="csv", mediatype="text/csv", encoding="utf-8", **{"lusmid:role": "data"},
            schema={"fields": [{"name": "y", "type": "number", "description": "allowed yield",
                                "lusmid:unit": "%"}], "primaryKey": ["y"], "missingValues": [""]})
        desc["resources"][0]["schema"]["foreignKeys"] = [
            {"fields": ["yield_pct"], "reference": {"resource": "yields", "fields": ["y"]}}]
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "pass", c["P1-DP-02"]


# ---- A-5 CSV dialect ---------------------------------------------------------------------------

def test_a5_header_false_with_schema_by_path(tmp_path):
    def m(desc, files):
        body = CSV.split("\r\n", 1)[1]
        set_main(desc, files, body)
        r = desc["resources"][0]
        files["batches.schema.json"] = json.dumps(r["schema"]).encode()
        r["schema"] = "batches.schema.json"
        r["dialect"] = {"header": False}
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "pass", c["P1-DP-02"]


def test_a5_escape_and_comment_chars(tmp_path):
    def m(desc, files):
        set_main(desc, files, "# fictional test file\r\n" + HEAD +
                 "FX-1,PRD\\,A,2027-01-04T08:00:00+00:00,97.5,1,true\r\n")
        desc["resources"][0]["dialect"] = {"escapeChar": "\\", "doubleQuote": False, "commentChar": "#"}
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "pass", c["P1-DP-02"]


# ---- A-6 JSON key order ----------------------------------------------------------------------

def test_a6_json_table_key_order_does_not_matter(tmp_path):
    def m(desc, files):
        rows = [{"tag": "a", "note_id": "N-1"}, {"note_id": "N-2", "tag": "b"}]
        put(desc, files, "data/notes.json", json.dumps(rows).encode(), name="notes", type="table",
            format="json", mediatype="application/json", **{"lusmid:role": "data"},
            schema={"fields": [{"name": "note_id", "type": "string", "description": "note"},
                               {"name": "tag", "type": "string", "description": "tag"}],
                    "primaryKey": ["note_id"], "missingValues": [""]})
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "pass", c["P1-DP-02"]


# ---- A-7 row numbers ---------------------------------------------------------------------------

def test_a7_parquet_row_numbers_count_data_rows(tmp_path):
    def m(desc, files):
        t = pa.table({
            "batch_id": ["FX-1", "FX-1"], "product_code": ["PRD-A", "PRD-B"],
            "started_at": pa.array([1798790400000000, 1798876800000000], pa.timestamp("us", tz="UTC")),
            "yield_pct": [97.5, 96.0], "tablet_count": pa.array([1, 2], pa.int64()), "passed": [True, False]})
        b = pq_bytes(t)
        del files["data/batches.csv"]
        files["data/batches.parquet"] = b
        r = desc["resources"][0]
        r.update(path="data/batches.parquet", format="parquet", mediatype="application/vnd.apache.parquet",
                 bytes=len(b), hash="sha256:" + sha(b))
        r.pop("encoding", None)
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "fail" and "rows 1 and 2" in msgs(c["P1-DP-02"]), c["P1-DP-02"]


# ---- A-11 5.2 names only at their 5.2 locations ------------------------------------------------

def test_a11_table_named_labels_json_and_codelist_readme(tmp_path):
    def m(desc, files):
        put(desc, files, "data/labels.json", json.dumps([{"label_id": "L-1"}]).encode(), name="labels",
            type="table", format="json", mediatype="application/json", **{"lusmid:role": "data"},
            schema={"fields": [{"name": "label_id", "type": "string", "description": "label"}],
                    "primaryKey": ["label_id"], "missingValues": [""]})
        files["codelists/README.md"] = b"Notes about the code lists.\n"
    c = run(tmp_path, m)
    assert "data/labels.json" not in msgs(c["P1-LAY-01"]), c["P1-LAY-01"]
    assert "codelists/README.md" not in msgs(c["P1-LAY-01"]), c["P1-LAY-01"]
    assert "codelists/README.md" not in msgs(c["P1-CODE-01"]), c["P1-CODE-01"]


def test_a11_evidence_name_at_root_still_fails(tmp_path):
    def m(desc, files):
        files["labels.json"] = b"{}"
    c = run(tmp_path, m)
    assert c["P1-LAY-01"]["status"] == "fail" and "evidence/labels.json" in msgs(c["P1-LAY-01"])


# ---- A-12 mixed offsets in a string field -------------------------------------------------------

def test_a12_string_field_mixing_offsets(tmp_path):
    def m(desc, files):
        fld(desc, "started_at")["type"] = "string"
        set_main(desc, files, HEAD + "FX-1,PRD-A,2027-01-04T08:00:00+00:00,97.5,1,true\r\n"
                                     "FX-2,PRD-A,2027-01-05T08:00:00,97.5,1,true\r\n")
    c = run(tmp_path, m)
    assert c["P1-TIME-01"]["status"] == "fail" and "2027-01-05T08:00:00" in msgs(c["P1-TIME-01"])


# ---- A-13 ISO 4217 ---------------------------------------------------------------------------

def _currency(code):
    def m(desc, files):
        f = fld(desc, "yield_pct")
        f.pop("lusmid:unit")
        f["lusmid:currency"] = code
    return m


def test_a13_currency_codes(tmp_path):
    assert run(tmp_path / "a", _currency("XYZ"))["P1-UNIT-01"]["status"] == "fail"
    assert run(tmp_path / "b", _currency("EUR"))["P1-UNIT-01"]["status"] == "pass"
    assert run(tmp_path / "c", _currency("IEP"))["P1-UNIT-01"]["status"] == "warn"


# ---- A-15 nested text values --------------------------------------------------------------------

def test_a15_nested_strings_are_checked(tmp_path):
    def m(desc, files):
        rows = [{"note_id": "N-1", "tags": ["ok", "x\u0007"]}, {"note_id": "N-2", "tags": {"k": "é"}}]
        put(desc, files, "data/notes.json", json.dumps(rows).encode(), name="notes", type="table",
            format="json", mediatype="application/json", **{"lusmid:role": "data"},
            schema={"fields": [{"name": "note_id", "type": "string", "description": "note"},
                               {"name": "tags", "type": "any", "description": "tags"}],
                    "primaryKey": ["note_id"], "missingValues": [""]})
    c = run(tmp_path, m)
    m4 = msgs(c["P1-VAL-04"])
    assert c["P1-VAL-04"]["status"] == "fail" and "U+0007" in m4 and "NFC" in m4, c["P1-VAL-04"]


# ---- A-18 formats ------------------------------------------------------------------------------

def test_a18a_licenseref_terms_file_without_extension(tmp_path):
    def m(desc, files):
        files["LICENSE"] = b"Fictional terms for tests.\n"
        desc["lusmid"]["licences"] = [{"name": "LicenseRef-Fictional-terms", "path": "LICENSE"}]
    c = run(tmp_path, m)
    assert c["P1-FMT-01"]["status"] == "pass", c["P1-FMT-01"]
    assert c["P1-LIC-01"]["status"] == "pass", c["P1-LIC-01"]


def test_a18b_pdf_under_data_fails_whatever_its_role(tmp_path):
    def m(desc, files):
        put(desc, files, "data/scan.pdf", b"%PDF-1.4 fictional\n", name="scan", mediatype="application/pdf",
            **{"lusmid:role": "payload"})
    c = run(tmp_path, m)
    assert c["P1-FMT-01"]["status"] == "fail", c["P1-FMT-01"]
    assert any(f.get("where") == "data/scan.pdf" for f in c["P1-FMT-01"]["findings"])


# ---- A-19 SPDX case ----------------------------------------------------------------------------

def test_a19_spdx_wrong_case_is_a_warning(tmp_path):
    c = run(tmp_path, lambda d, f: d["lusmid"].__setitem__("licences", [{"name": "cc-by-4.0"}]))
    assert c["P1-LIC-01"]["status"] == "warn" and "CC-BY-4.0" in msgs(c["P1-LIC-01"])


# ---- C-2 tables without type 'table' -------------------------------------------------------------

def test_c2_table_without_type_is_still_checked(tmp_path):
    def m(desc, files):
        desc["resources"][0].pop("type")
        set_main(desc, files, HEAD + "FX-1,PRD-A,2027-01-04T08:00:00+00:00,97%,1,true\r\n")
    c = run(tmp_path, m)
    assert c["P1-DP-02"]["status"] == "fail" and "97%" in msgs(c["P1-DP-02"])


# ---- R4-10 schema: gmp_record n/a entries carry a QMS pointer -------------------------------------

def test_r4_10_gmp_not_applicable_needs_pointer():
    import os
    root = os.path.join(os.path.dirname(__file__), "..", "conformance", "fixtures", "good", "datapackage.json")
    with open(root, encoding="utf-8") as f:
        desc = json.load(f)
    entry = {"item": "P1-UNIT-01", "justification": "fictional", "decided_by": "U-AAAAAA",
             "decided_at": "2027-01-10T09:00:00+00:00"}
    d1 = copy.deepcopy(desc)
    d1["lusmid"]["not_applicable"] = [entry]
    assert any("pointer" in m for _, m in schemas.errors(schemas.PROFILE_IRI, d1))
    d2 = copy.deepcopy(desc)
    research = copy.deepcopy(d2)
    research["lusmid"]["record_class"] = "research"
    research["lusmid"]["not_applicable"] = [entry]
    assert not any("pointer" in m for _, m in schemas.errors(schemas.PROFILE_IRI, research))

"""CODE01-A: the code changes CC-01 to CC-16, CC-30, CC-33 to CC-35 and CC-38 to CC-40 owed by the LUSMID 0.1
consultation text (pharma_ai_data_standard/v01/CODE_CHANGES.md).

FICTIONAL data only: every package is a copy of a shipped conformance fixture (conformance/fixtures/good,
conformance/level2/fixtures/good_gmp, good_public) edited in a temp folder, or a small descriptor built here.
"""
import csv
import hashlib
import io
import json
import os
import shutil
import sys

import pytest

import lusmid
from lusmid import init as lusmid_init
from lusmid import level2, rules, schemas
from lusmid.build import build
from lusmid.canonical import canonical_bytes, loads_ijson
from lusmid.cli import main, validate, validate_main
from lusmid.hashing import canonical_hash, hash_form
from lusmid.package import Package, load
from lusmid.registry import REGISTRY
from lusmid.report import LEVEL_CHECKS, content_sha256

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = {"l1": os.path.join(ROOT, "conformance", "fixtures", "good"),
       "gmp": os.path.join(ROOT, "conformance", "level2", "fixtures", "good_gmp"),
       "pub": os.path.join(ROOT, "conformance", "level2", "fixtures", "good_public")}
QMS1 = os.path.join(ROOT, "conformance", "qms_index.csv")
QMS2 = os.path.join(ROOT, "conformance", "level2", "qms_index.csv")
DATA = os.path.join(ROOT, "src", "lusmid", "data")
VECTORS = os.path.join(ROOT, "tests", "vectors")


def copy(tmp_path, fix, name="pkg"):
    return shutil.copytree(FIX[fix], str(tmp_path / name))


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def jsave(p, d):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)


def dp(p):
    return jload(os.path.join(p, "datapackage.json"))


def save_dp(p, d):
    jsave(os.path.join(p, "datapackage.json"), d)


def run(p, **kw):
    rep, code = validate(p, quiet=True, **kw)
    return rep, code, {c["id"]: c for c in rep["checks"]}


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def edit_json(p, rel, fn):
    path = os.path.join(p, *rel.split("/"))
    d = jload(path)
    fn(d)
    jsave(path, d)


# ---- CC-01, CC-03: text version and profile IRI ------------------------------------------------------------------

def test_cc01_text_version_is_the_01_draft(tmp_path):
    assert lusmid.SPEC_TEXT_VERSION == "0.1-draft"
    rep, _, _ = run(copy(tmp_path, "l1"), qms_index=QMS1)
    assert rep["specification"]["text_version"] == "0.1-draft"
    rel = jload(os.path.join(FIX["gmp"], "conformance_report.json"))
    assert rel["specification"]["text_version"] == "0.1-draft"  # the committed pre-release report was rebuilt


def test_cc03_profile_iri_is_one_value_everywhere():
    prof = jload(os.path.join(DATA, "schemas", "datapackage.json"))
    assert lusmid.PROFILE_SCHEMA_IRI == schemas.PROFILE_IRI == lusmid_init.PROFILE == prof["$id"]
    assert lusmid.PROFILE_SCHEMA_IRI == "https://w3id.org/lusmid/profiles/0.1/datapackage.json"


# ---- CC-02: no folder or file names in report_content_sha256 ----------------------------------------------------

def test_cc02_same_package_in_two_folders_same_content_hash(tmp_path):
    a = copy(tmp_path / "x", "gmp", "first_folder")
    b = copy(tmp_path / "y", "gmp", "a_quite_different_name")
    ra, _, _ = run(a, qms_index=QMS2)
    rb, _, _ = run(b, qms_index=QMS2)
    assert ra["package"]["root_name"] != rb["package"]["root_name"]
    assert ra["report_content_sha256"] == rb["report_content_sha256"]
    assert ra["report_sha256"] != rb["report_sha256"]  # the full report still names the folder


def test_cc02_qms_index_file_name_left_out(tmp_path):
    p = copy(tmp_path, "gmp")
    other = tmp_path / "site_export_2026.csv"
    shutil.copyfile(QMS2, other)
    shutil.copyfile(os.path.join(os.path.dirname(QMS2), "qms_index.meta.json"), tmp_path / "site_export_2026.meta.json")
    ra, _, _ = run(p, qms_index=QMS2)
    rb, _, _ = run(p, qms_index=str(other))
    assert ra["qms_index"]["file"] != rb["qms_index"]["file"]
    assert ra["report_content_sha256"] == rb["report_content_sha256"]


def test_cc02_previous_folder_name_left_out_of_hash_and_notes(tmp_path):
    shared = None
    for i, name in enumerate(("prevfolderalpha", "prevfolderbeta_backup")):
        base = tmp_path / f"run{i}"
        prev = copy(base, "pub", name)
        cur = copy(base, "pub", "current")
        d = dp(cur)
        d["lusmid"]["dataset_version"] = "1.0.1"
        d["lusmid"]["created_at"] = "2026-12-10T09:00:00+00:00"
        save_dp(cur, d)
        build(cur)
        rep, _, c = run(cur, previous=prev)
        assert rep["options"]["previous"] == name
        text = json.dumps([rep["level_notes"], rep["checks"]])
        assert name not in text  # CC-02: notes and reasons point to options.previous, never the folder name
        h = rep["report_content_sha256"]
        assert shared is None or shared == h
        shared = h


def test_cc02_content_hash_drops_only_the_listed_names():
    rep = {"a": 1, "run_at_utc": "x", "package": {"root_name": "f1", "name": "n"},
           "options": {"previous": "p", "previous_found": {"used": "u"}, "custody_env": "c", "strict": False},
           "qms_index": {"file": "f", "meta_file": "m", "sha256": "s"},
           "set": {"development": {"root_name": "d", "name": "dn"}, "sealed_test": {"root_name": "t"},
                   "custody_env": True}}
    other = json.loads(json.dumps(rep))
    other["package"]["root_name"] = "f2"
    other["options"].update(previous="q", previous_found=None, custody_env="z")
    other["qms_index"].update(file="g", meta_file="n")
    other["set"]["development"]["root_name"] = "e"
    other["set"]["sealed_test"]["root_name"] = "u"
    assert content_sha256(rep) == content_sha256(other)
    other["package"]["name"] = "changed"
    assert content_sha256(rep) != content_sha256(other)


# ---- CC-04: report keys of R15-08 --------------------------------------------------------------------------------

def test_cc04_level_override_records_the_package_claim(tmp_path):
    p = copy(tmp_path, "pub")
    rep, _, _ = run(p, level="1")
    assert rep["options"]["level_source"] == "command line"
    assert rep["options"]["package_level_claimed"] == "2"
    rep2, _, _ = run(p)
    assert "package_level_claimed" not in rep2["options"]


def _drop(path):
    def hook(rep):
        d = rep
        for k in path[:-1]:
            d = d[k]
        d.pop(path[-1])
    return hook


@pytest.mark.parametrize("path", [
    ("level_notes",), ("level3",), ("external_anchor",), ("specification", "text_version"),
    ("options", "level_source"), ("options", "allow_network"), ("options", "verify_release"),
    ("options", "previous"), ("options", "previous_found"), ("package", "root_name"), ("package", "name"),
    ("package", "dataset_version"), ("package", "record_class"), ("package", "access"),
])
def test_cc04_report_without_a_required_key_fails_rpt01(tmp_path, path):
    p = copy(tmp_path, "l1")
    _, _, c = run(p, qms_index=QMS1, report_hook=_drop(path))
    assert c["P1-RPT-01"]["status"] == "fail", path


def test_cc04_findings_shape_and_set_block(tmp_path):
    p = copy(tmp_path, "l1")

    def bad_finding(rep):
        rep["checks"][0]["findings"] = [{"severity": "X", "message": "m"}]
    _, _, c = run(p, qms_index=QMS1, report_hook=bad_finding)
    assert c["P1-RPT-01"]["status"] == "fail"
    # a 3+C claim's report carries the set block (R15-08); without it the draft fails
    _, _, c = run(p, qms_index=QMS1, level="3+C", report_hook=_drop(("set",)))
    assert c["P1-RPT-01"]["status"] == "fail"
    _, _, c = run(p, qms_index=QMS1)
    assert c["P1-RPT-01"]["status"] == "pass"


# ---- CC-05: I-JSON -----------------------------------------------------------------------------------------------

def test_cc05_loads_ijson_rules():
    assert loads_ijson('{"a": 1, "b": "\\ud83d\\ude00"}')[1] == []  # an escaped pair is one character
    _, p = loads_ijson('{"a": 1, "a": 2}')
    assert p == ["member name 'a' appears twice in one object"]
    _, p = loads_ijson('{"x": NaN, "y": Infinity, "z": 1e400}')
    assert "NaN is not a JSON number" in p and "Infinity is not a JSON number" in p
    assert any("1e400" in m for m in p)
    _, p = loads_ijson('{"k": "a\\ufdd0b", "\\uffff": 1}')
    assert any("U+FDD0" in m for m in p) and any("member name" in m for m in p)
    _, p = loads_ijson('{"n": ' + "9" * 400 + "}")
    assert any("beyond the range" in m for m in p)


def _write_raw_descriptor(p, text):
    with open(os.path.join(p, "datapackage.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def test_cc05_duplicate_member_name_in_descriptor_fails_hash_checks(tmp_path):
    p = copy(tmp_path, "pub")
    raw = open(os.path.join(p, "datapackage.json"), encoding="utf-8").read()
    raw = raw.replace('"name": ', '"name": "dup-first", "name": ', 1)
    _write_raw_descriptor(p, raw)
    pkg = load(p)
    assert pkg.descriptor is not None and pkg.descriptor_error == ""  # parses: not a descriptor-parse error
    with pytest.raises(ValueError, match="R5-01a"):
        canonical_hash(pkg.descriptor)
    rep, code, c = run(p)
    for cid in ("P1-HASH-01", "P1-VIEW-01"):
        assert c[cid]["status"] == "fail" and "appears twice" in msgs(c[cid]), cid
    assert rep["package"]["canonical_hash"] is None and code != 3


def test_cc05_duplicate_member_name_fails_odcs01(tmp_path):
    p = copy(tmp_path, "gmp")
    raw = open(os.path.join(p, "datapackage.json"), encoding="utf-8").read()
    _write_raw_descriptor(p, raw.replace('"name": ', '"name": "dup-first", "name": ', 1))
    _, _, c = run(p, qms_index=QMS2)
    for cid in ("P1-HASH-01", "P1-VIEW-01", "P1-ODCS-01"):
        assert c[cid]["status"] == "fail" and "appears twice" in msgs(c[cid]), cid


def test_cc05_noncharacter_in_descriptor_fails(tmp_path):
    p = copy(tmp_path, "l1")
    d = dp(p)
    d["title"] = "Fictional ﷐ title"
    save_dp(p, d)
    d["lusmid"]["dataset_version"] = "1.0.0\uffff"  # echoed in the report, which is I-JSON itself (R15-08)
    save_dp(p, d)
    rep, _, c = run(p, qms_index=QMS1)
    assert c["P1-HASH-01"]["status"] == "fail" and "noncharacter" in msgs(c["P1-HASH-01"])
    assert rep["package"]["dataset_version"] == "1.0.0\\uffff"
    assert loads_ijson(json.dumps(rep))[1] == []


def test_cc05_evidence_json_with_duplicate_or_nan_is_not_read(tmp_path):
    p = copy(tmp_path, "pub")
    path = os.path.join(p, "evidence", "refs.json")
    raw = open(path, encoding="utf-8").read()
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(raw.replace('"refs": [', '"refs": [], "refs": [', 1))
    data, probs = level2.read_json(load(p), "evidence/refs.json")
    assert data is None and "R5-01a" in probs[0] and "appears twice" in probs[0]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(raw.replace('"refs": [', '"x": NaN, "refs": [', 1))
    data, probs = level2.read_json(load(p), "evidence/refs.json")
    assert data is None and "NaN is not a JSON number" in probs[0]


def test_cc05_refs_json_is_ijson_checked_at_level_1(tmp_path):
    p = copy(tmp_path, "l1")
    path = os.path.join(p, "evidence", "refs.json")
    raw = open(path, encoding="utf-8").read()
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(raw.replace('"refs": [', '"refs": [], "refs": [', 1))
    build(p)
    _, _, c = run(p, qms_index=QMS1)
    assert c["P2-REC-01"]["status"] == "fail" and "R5-01a" in msgs(c["P2-REC-01"])


def test_cc02_previous_folder_name_not_in_p3_bnd01():
    from types import SimpleNamespace
    from lusmid.checks.l3_model import _previous_version
    from lusmid.registry import NotRun
    _, _, label = _previous_version(SimpleNamespace(previous=FIX["pub"], previous_name="good_public"))
    assert "good_public" not in label
    with pytest.raises(NotRun) as e:
        _previous_version(SimpleNamespace(previous=VECTORS, previous_name="vectors"))
    assert "vectors" not in str(e.value) and "datapackage.json not found" in str(e.value)


def test_cc04_descriptor_error_is_required_when_it_applies(tmp_path):
    (tmp_path / "empty").mkdir()
    p = str(tmp_path / "empty")
    _, _, c = run(p)
    assert c["P1-RPT-01"]["status"] == "pass", c["P1-RPT-01"]
    _, _, c = run(p, report_hook=_drop(("descriptor_error",)))
    assert c["P1-RPT-01"]["status"] == "fail" and "descriptor_error" in msgs(c["P1-RPT-01"])


# ---- CC-06: unique names and paths -------------------------------------------------------------------------------

def test_cc06_duplicate_resource_name_fails_hash01(tmp_path):
    p = copy(tmp_path, "l1")
    d = dp(p)
    d["resources"][1]["name"] = d["resources"][0]["name"]
    save_dp(p, d)
    _, _, c = run(p, qms_index=QMS1)
    assert c["P1-HASH-01"]["status"] == "fail" and "is used twice" in msgs(c["P1-HASH-01"])


def test_cc06_duplicate_resource_path_fails_hash01(tmp_path):
    p = copy(tmp_path, "l1")
    d = dp(p)
    extra = dict(d["resources"][0], name="another_name")
    d["resources"].append(extra)
    save_dp(p, d)
    _, _, c = run(p, qms_index=QMS1)
    assert c["P1-HASH-01"]["status"] == "fail" and "resource paths are unique" in msgs(c["P1-HASH-01"])


# ---- CC-07: canonical and sealed hash test vectors ---------------------------------------------------------------

VECTOR_NAMES = sorted(f[:-len(".expected.json")] for f in os.listdir(VECTORS) if f.endswith(".expected.json"))


def test_cc07_vectors_present():
    assert {"canonical_basic", "canonical_numbers_unicode", "sealed_hash"} <= set(VECTOR_NAMES)


@pytest.mark.parametrize("name", VECTOR_NAMES)
def test_cc07_vector(name):
    meta = jload(os.path.join(VECTORS, f"{name}.expected.json"))
    d = jload(os.path.join(VECTORS, meta["input"]))
    with open(os.path.join(VECTORS, meta["canonical"]), "rb") as f:
        want_bytes = f.read()
    assert hashlib.sha256(want_bytes).hexdigest() == meta["sha256"]
    if meta["kind"] == "canonical_hash":
        assert canonical_bytes(hash_form(d)) == want_bytes
        assert canonical_hash(d) == meta["sha256"]
    else:
        from lusmid import level3c
        pkg = Package(root=VECTORS)
        pkg.descriptor = d
        assert level3c.sealed_hash(pkg) == meta["sha256"]


def test_cc07_vector_matches_plain_json_for_ascii_input():
    # cross-check without the implementation: for ASCII keys, strings and integers RFC 8785 equals sorted compact JSON
    d = {"b": [3, 2, {"y": "z", "x": True}], "a": None, "c": "text"}
    assert canonical_bytes(d) == json.dumps(d, sort_keys=True, separators=(",", ":")).encode()


# ---- CC-08: pointer kind run_record ------------------------------------------------------------------------------

def _set_transfer_kind(p, kind):
    def fn(d):
        for ptr in d["refs"]:
            if ptr["ref_id"] == jload(os.path.join(p, "provenance.json"))["transfer"]["audit_trail_ref"]:
                ptr["kind"] = kind
    edit_json(p, "evidence/refs.json", fn)
    build(p)


def test_cc08_run_record_accepted_for_public_reference_transfer(tmp_path):
    p = copy(tmp_path, "pub")
    _set_transfer_kind(p, "run_record")
    _, _, c = run(p)
    assert c["P1-XFR-01"]["status"] == "pass", c["P1-XFR-01"]
    assert c["P1-REF-01"]["status"] in ("pass", "warn", "advisory")


def test_cc08_run_record_fails_for_gmp_record_transfer(tmp_path):
    p = copy(tmp_path, "gmp")
    _set_transfer_kind(p, "run_record")
    _, _, c = run(p, qms_index=QMS2)
    assert c["P1-XFR-01"]["status"] == "fail" and "run_record for a public_reference" in msgs(c["P1-XFR-01"])


def test_cc08_airmid_example_uses_run_record():
    refs = jload(os.path.join(ROOT, "examples", "airmid_cso_pharma_exports", "evidence", "refs.json"))
    assert [p["kind"] for p in refs["refs"]] == ["run_record"]


# ---- CC-09, CC-11: pointer object keys ---------------------------------------------------------------------------

POINTER = {"ref_id": "r1", "kind": "sop", "system": "eqms:QMS-01", "document_id": "SOP-1", "version": "1",
           "retrieved_at": "2026-12-09T08:00:00Z", "attested_by": "U-5KD20M"}


def refs_errors(**kw):
    p = dict(POINTER, **kw)
    return schemas.errors(schemas.REFS_IRI, {"$schema": "https://w3id.org/lusmid/schemas/0.1/refs.schema.json",
                                             "refs": [p]})


def test_cc09_code_version_and_attested_declared():
    assert refs_errors(code_version="2.1.0", attested=True) == []
    assert refs_errors(code_version=3)
    assert refs_errors(attested="yes")


def test_cc09_non_boolean_attested_fails_ref01_and_alias_is_gone(tmp_path):
    p = copy(tmp_path, "pub")
    edit_json(p, "evidence/refs.json", lambda d: d["refs"][0].update(attested="yes"))
    build(p)
    _, _, c = run(p)
    assert c["P1-REF-01"]["status"] == "fail"
    p2 = copy(tmp_path, "pub", "alias")
    edit_json(p2, "evidence/refs.json", lambda d: d["refs"][0].update(attestation={"by": "U-5KD20M"}))
    build(p2)
    rep, _, _ = run(p2)
    st = {x["ref_id"]: x["status"] for x in rep["pointers"]}
    assert st["ref-pub-log-01"] == "format-only"  # an `attestation` object no longer makes a pointer attested


def test_cc11_package_release_pointer_needs_approved_at():
    base = dict(kind="package_release", sha256="a" * 64, bound_sha256="b" * 64)
    assert any("approved_at" in m for _, m in refs_errors(**base))
    assert refs_errors(**base, approved_at="2026-12-09T10:00:00Z") == []


# ---- CC-10, CC-15, CC-33: profile ----------------------------------------------------------------------------------

def _dp01(p, **kw):
    _, _, c = run(p, **kw)
    return c["P1-DP-01"]


def test_cc10_declared_keys_checked(tmp_path):
    cases = [
        (lambda d: d["lusmid"].__setitem__("synthetic_data_status", "maybe"), "synthetic_data_status"),
        (lambda d: d["resources"][0]["schema"]["fields"][0].__setitem__("lusmid:missingRetireBy", "next year"),
         "missingRetireBy"),
        (lambda d: d["resources"][0]["schema"]["fields"][0].__setitem__("lusmid:missingMeaning", 5),
         "missingMeaning"),
        (lambda d: d["resources"][0].__setitem__("lusmid:payloadStandard", {"id": "x", "version": "1"}),
         "payloadStandard"),
    ]
    for i, (fn, key) in enumerate(cases):
        p = copy(tmp_path, "pub", f"c{i}")
        d = dp(p)
        assert isinstance(d["resources"][0].get("schema"), dict)
        fn(d)
        save_dp(p, d)
        c = _dp01(p)
        assert c["status"] == "fail", key
    p = copy(tmp_path, "pub", "ok")
    d = dp(p)
    d["lusmid"]["synthetic_data_status"] = "none"
    d["resources"][0]["schema"]["fields"][0]["lusmid:missingMeaning"] = "fictional meaning"
    save_dp(p, d)
    assert _dp01(p)["status"] == "pass"


def test_cc15_offsets_and_deadband_only(tmp_path):
    from lusmid.checks.l2_profiles import OFFSET
    assert OFFSET.search("2026-12-09T10:00:00Z") and OFFSET.search("2026-12-09T10:00:00+01:00")
    assert OFFSET.search("2026-12-09T10:00:00-05:30")
    assert not OFFSET.search("2026-12-09T10:00:00+0100")  # the text names Z, +hh:mm and -hh:mm only (R6-23)
    p = copy(tmp_path, "gmp")
    d = dp(p)
    r = next(r for r in d["resources"] if r.get("name") == "process_timeseries")
    r["schema"]["lusmid:timeSeries"].pop("compression")
    save_dp(p, d)
    _, _, c = run(p, qms_index=QMS2)
    assert c["P1-DP-01"]["status"] == "pass", c["P1-DP-01"]
    assert c["P4-BAT-01"]["status"] == "pass", c["P4-BAT-01"]
    r["schema"]["lusmid:timeSeries"].pop("deadband")
    save_dp(p, d)
    _, _, c = run(p, qms_index=QMS2)
    assert c["P1-DP-01"]["status"] == "fail" and c["P4-BAT-01"]["status"] == "fail"


def test_cc33_live_copy_may_omit_bytes_and_hash(tmp_path):
    p = copy(tmp_path, "l1")
    d = dp(p)
    d["lusmid"]["frozen"] = False
    d["lusmid"].pop("package_hash", None)
    data = next(r for r in d["resources"] if r.get("lusmid:role") == "data")
    data.pop("bytes")
    data.pop("hash")
    save_dp(p, d)
    _, _, c = run(p, qms_index=QMS1)
    assert c["P1-DP-01"]["status"] == "pass", c["P1-DP-01"]
    assert c["P1-HASH-01"]["status"] == "pass", c["P1-HASH-01"]
    d["lusmid"]["frozen"] = True
    save_dp(p, d)
    _, _, c = run(p, qms_index=QMS1)
    assert c["P1-DP-01"]["status"] == "fail" and "bytes" in msgs(c["P1-DP-01"])


# ---- CC-12, CC-13, CC-14, CC-16 ----------------------------------------------------------------------------------

def test_cc12_retained_records_location(tmp_path):
    from lusmid.checks.p1_package import lay_01
    p = copy(tmp_path, "pub")
    shutil.copyfile(os.path.join(p, "evidence", "retained_records.csv"), os.path.join(p, "retained_records.csv"))
    out = lay_01(load(p), None)
    assert any(f.where == "retained_records.csv" and "evidence/retained_records.csv" in f.message for f in out)
    assert not lay_01(load(FIX["pub"]), None)


def test_cc13_pointer_uses_scans_table_schemas_given_by_path(tmp_path):
    from lusmid.checks.l2_pointers import pointer_uses
    root = tmp_path / "pkg"
    (root / "schemas").mkdir(parents=True)
    jsave(str(root / "schemas" / "t.json"), {"fields": [{"name": "a", "type": "string"}],
                                             "lusmid:systemOfRecord": {"ref_id": "ref-sor-path"}})
    pkg = Package(root=str(root), descriptor={"lusmid": {}, "resources": [
        {"name": "t", "path": "data/t.csv", "lusmid:role": "data", "type": "table", "schema": "schemas/t.json"}]})
    uses = pointer_uses(pkg)
    assert ("ref-sor-path", "schemas/t.json.lusmid:systemOfRecord") in [(r, w) for r, _, w in uses]


@pytest.mark.parametrize("raw, needle", [
    ('"lusmid:packageHash": "0", "lusmid:packageHash": ', "appears twice"),
    ('"x": NaN, "lusmid:packageHash": ', "NaN is not a JSON number"),
    ('"x": "\\udc00", "lusmid:packageHash": ', "lone surrogate"),
])
def test_r501a_json_view_is_ijson(raw, needle):
    from lusmid.hashing import embedded_hash
    good = '{"lusmid:packageHash": "abc"}'
    assert embedded_hash("croissant.json", good.encode()) == ("abc", "")
    h, err = embedded_hash("croissant.json", good.replace('"lusmid:packageHash": ', raw).encode())
    assert h is None and needle in err and "R5-01a" in err


@pytest.mark.parametrize("raw, needle", [
    ('{"fields": [], "fields": [{"name": "a", "type": "string"}]}', "appears twice"),
    ('{"fields": [{"name": "a", "type": "string", "title": "\\udc00"}]}', "lone surrogate"),
])
def test_r501a_table_schema_by_path_is_ijson(tmp_path, raw, needle):
    p = copy(tmp_path, "l1")
    d = dp(p)
    res = next(r for r in d["resources"] if isinstance(r.get("schema"), dict))
    res["schema"] = "schemas/t.json"
    jsave(os.path.join(p, "datapackage.json"), d)
    os.makedirs(os.path.join(p, "schemas"), exist_ok=True)
    with open(os.path.join(p, "schemas", "t.json"), "w", encoding="utf-8") as f:
        f.write(raw)
    _, _, c = run(p, qms_index=QMS1)
    assert c["P1-DP-01"]["status"] == "fail" and needle in msgs(c["P1-DP-01"])


def test_cc14_pending_card_gives_one_error(tmp_path):
    p = copy(tmp_path, "l1")
    path = os.path.join(p, "README.md")
    text = open(path, encoding="utf-8").read()
    head, rest = text.split("\n---", 1)
    lines = [ln for ln in head.split("\n") if not ln.startswith(("lusmid_author_role", "lusmid_reviewer_role",
                                                                  "lusmid_review_date"))]
    lines += ["lusmid_author_role:", "lusmid_reviewer_role: \"\"", "lusmid_review_status: pending"]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n---" + rest)
    build(p)
    _, _, c = run(p, qms_index=QMS1)
    card = c["P1-CARD-01"]
    assert card["status"] == "fail" and len(card["findings"]) == 1
    assert card["findings"][0]["message"].startswith("card review pending")


def test_cc16_allow_list_has_only_phrases_with_a_lint_term():
    d = jload(os.path.join(DATA, "lint_terms.json"))
    allow = d["allow"]["en"]
    for gone in ("approval record", "SME approval", "validated interface", "verified copy"):
        assert gone not in allow
    for phrase in allow:
        hits, _ = rules.lint(phrase.replace("_", " ") if phrase == "approved_at" else phrase)
        assert rules.lint(phrase)[1] == [phrase], phrase  # every listed phrase exempts a term it contains
    assert rules.lint("SME approval of the validated interface; a verified copy") == ([], [])


# ---- CC-30: pinned vocabularies ----------------------------------------------------------------------------------

def test_cc30_vocabulary_files_match_their_pins():
    src = jload(os.path.join(DATA, "vocab", "SOURCES.json"))
    assert set(src["files"]) == {"ucum-essence.xml", "eu_licence.rdf"}
    # every stored file is pinned, and the SIX lists (no right to copy them) are not stored
    assert set(os.listdir(os.path.join(DATA, "vocab"))) == set(src["files"]) | {"SOURCES.json"}
    assert set(src["not_stored"]["files"]) == {"iso4217_list_one.xml", "iso4217_list_three.xml"}
    for name, e in src["files"].items():
        with open(os.path.join(DATA, "vocab", name), "rb") as f:
            assert hashlib.sha256(f.read()).hexdigest() == e["sha256"], name
    vend = jload(os.path.join(DATA, "schemas", "vendor", "SOURCES.json"))
    mdr = next(s["files"] for s in vend["additional"] if "dcat-ap-3.0.1/shacl/mdr-vocabularies.shape.ttl"
               in s.get("files", {}))["dcat-ap-3.0.1/shacl/mdr-vocabularies.shape.ttl"]
    with open(os.path.join(DATA, "schemas", "vendor", "dcat-ap-3.0.1", "shacl", "mdr-vocabularies.shape.ttl"),
              "rb") as f:
        assert hashlib.sha256(f.read()).hexdigest() == mdr["sha256"]


def test_cc30_iso4217_derived_from_the_pinned_lists():
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import pin_vocabularies
    assert pin_vocabularies.main(["--check"]) == 0
    iso = jload(os.path.join(DATA, "iso4217.json"))
    assert "XAD" in iso["active"] and "EUR" in iso["active"]  # XAD was missing from the offline list
    assert "IEP" in iso["withdrawn"] and "DEM" in iso["withdrawn"] and not set(iso["active"]) & set(iso["withdrawn"])
    src = jload(os.path.join(DATA, "vocab", "SOURCES.json"))
    for key, name in (("list_one", "iso4217_list_one.xml"), ("list_three", "iso4217_list_three.xml")):
        assert iso[key] == {k: src["not_stored"]["files"][name][k] for k in ("url", "published", "sha256")}


def test_cc30_changed_currency_list_is_noticed(tmp_path, monkeypatch, capsys):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import pin_vocabularies
    changed = tmp_path / "iso4217.json"
    with open(pin_vocabularies.ISO, "rb") as f:
        changed.write_bytes(f.read().replace(b'"EUR"', b'"EUX"'))
    monkeypatch.setattr(pin_vocabularies, "DATA", str(tmp_path))
    assert pin_vocabularies.main(["--check"]) == 1
    assert "iso4217.json" in capsys.readouterr().out


def test_third_party_notices_name_every_stored_file():
    with open(os.path.join(ROOT, "THIRD_PARTY_NOTICES.md"), encoding="utf-8") as f:
        notices = f.read()
    vendor = os.path.join(DATA, "schemas", "vendor")
    imports = os.path.join(vendor, "dcat-ap-3.0.1", "imports")
    names = os.listdir(os.path.join(DATA, "vocab")) + os.listdir(imports) + [
        n for n in os.listdir(vendor) if n.endswith(".json") and ".lusmid-patched." not in n]
    for name in names:
        assert name in notices, name


def test_cc30_currency_checked_against_pinned_list(tmp_path):
    from lusmid.checks import p1_tables
    p1_tables._iso4217.cache_clear()
    active, withdrawn = p1_tables._iso4217()
    assert "XAD" in active and "IEP" in withdrawn and "ABC" not in active | withdrawn


def test_cc30_eu_licence_iris_exist_in_the_pinned_table():
    from lusmid.views_l2 import EU_LICENCES
    rdf = open(os.path.join(DATA, "vocab", "eu_licence.rdf"), encoding="utf-8").read()
    for code in EU_LICENCES.values():
        assert f'rdf:about="http://publications.europa.eu/resource/authority/licence/{code}"' in rdf, code


def test_cc30_ucum_essence_is_the_v22_file():
    head = open(os.path.join(DATA, "vocab", "ucum-essence.xml"), encoding="ascii").read(400)
    assert 'version="2.2"' in head and 'revision-date="2024-06-17"' in head


# ---- CC-34: P2-ALC-04 and P2-ALC-05 subjects --------------------------------------------------------------------

def test_cc34_na_entries_fail_when_the_subject_exists(tmp_path):
    p = copy(tmp_path, "gmp")
    d = dp(p)
    ptr = {"ref_id": d["lusmid"]["governance"]["gmp_scope_decision"]["approval"]["ref_id"]}
    d["lusmid"]["not_applicable"] = [
        {"item": cid, "justification": "fictional test", "decided_by": "U-5KD20M",
         "decided_at": "2026-12-10T09:00:00Z", "pointer": ptr} for cid in ("P2-ALC-04", "P2-ALC-05")]
    save_dp(p, d)
    build(p)
    _, _, c = run(p, qms_index=QMS2)
    for cid in ("P2-ALC-04", "P2-ALC-05"):
        assert c[cid]["status"] == "fail" and "subject exists" in msgs(c[cid]), cid


def test_cc34_absent_subject_is_nothing_to_check():
    from lusmid.checks.l2_gmp_alcoa import _alc04_applies, _alc05_applies
    pkg = Package(root=FIX["gmp"], descriptor={"lusmid": {"record_class": "gmp_record"}, "resources": [
        {"name": "t", "path": "data/t.csv", "lusmid:role": "data", "type": "table",
         "schema": {"fields": [{"name": "result_id", "type": "string"}],
                    "lusmid:alcoaMap": {"actor": "analyst"}}}]})
    ok4, why4 = _alc04_applies(pkg)
    ok5, why5 = _alc05_applies(pkg)
    assert not ok4 and "review workflow" in why4
    assert not ok5 and "actor_kind = system" in why5
    good = load(FIX["gmp"])
    assert _alc04_applies(good)[0] and _alc05_applies(good)[0]


# ---- CC-35: usage errors exit 3 ----------------------------------------------------------------------------------

def test_cc35_unknown_option_and_missing_folder_exit_3(capsys):
    for argv, entry in ((["validate", FIX["l1"], "--bogus"], main), (["validate"], main),
                        ([FIX["l1"], "--bogus"], validate_main), ([], validate_main)):
        with pytest.raises(SystemExit) as e:
            entry(argv)
        assert e.value.code == 3, argv
    assert "usage:" in capsys.readouterr().err


# ---- CC-38: --level 3 needs dataset_role ---------------------------------------------------------------------------

def test_cc38_level_3_on_the_command_line_needs_dataset_role(tmp_path):
    p = copy(tmp_path, "pub")
    assert "dataset_role" not in dp(p)["lusmid"]
    _, _, c = run(p, level="3")
    assert c["P1-DP-01"]["status"] == "fail" and "dataset_role" in msgs(c["P1-DP-01"])
    _, _, c = run(p)
    assert c["P1-DP-01"]["status"] == "pass"


# ---- CC-39: Level 1 check list -----------------------------------------------------------------------------------

def test_cc39_level_1_lists_the_28_checks():
    from lusmid.cli import _load_checks
    _load_checks()
    assert len(LEVEL_CHECKS[1]) == 28
    assert LEVEL_CHECKS[1] == {cid for cid, c in REGISTRY.items() if c.level == 1}


def test_cc39_missing_level_1_check_blocks_level_1(tmp_path, monkeypatch):
    from lusmid.cli import _load_checks
    _load_checks()
    p = copy(tmp_path, "l1")
    rep, code, _ = run(p, qms_index=QMS1)
    assert rep["level_confirmed"] == 1 and code == 0
    monkeypatch.delitem(REGISTRY, "P1-CODE-01")
    rep, code, _ = run(p, qms_index=QMS1)
    assert rep["level_confirmed"] == 0 and code == 2
    assert any("P1-CODE-01" in n and "Level 1" in n for n in rep["level_notes"])


# ---- CC-40: Level 1 without a QMS index --------------------------------------------------------------------------

def test_cc40_gmp_level_1_without_qms_index(tmp_path):
    p = copy(tmp_path, "l1")
    assert dp(p)["lusmid"]["record_class"] == "gmp_record"
    rep, code, c = run(p)
    assert c["P2-REC-01"]["status"] == "warn" and "no QMS index given" in msgs(c["P2-REC-01"])
    assert rep["level_confirmed"] == 1 and code == 0
    st = {x["ref_id"]: x["status"] for x in rep["pointers"]}
    sd = dp(p)["lusmid"]["governance"]["gmp_scope_decision"]["approval"]["ref_id"]
    assert st[sd] == "format-only"
    rep, code, c = run(p, strict=True)
    assert c["P2-REC-01"]["status"] == "warn" and rep["level_confirmed"] == 0 and code == 2


def test_cc40_other_rules_still_fail_without_index(tmp_path):
    p = copy(tmp_path, "l1")
    d = dp(p)
    t = next(r for r in d["resources"] if isinstance(r.get("schema"), dict) and "lusmid:recordStatus" in r["schema"])
    t["schema"].pop("lusmid:recordStatus")
    save_dp(p, d)
    build(p)
    _, _, c = run(p)
    assert c["P2-REC-01"]["status"] == "fail" and "recordStatus" in msgs(c["P2-REC-01"])


def test_cc40_level_2_claim_still_capped_without_index(tmp_path):
    p = copy(tmp_path, "gmp")
    rep, code, c = run(p)
    assert c["P2-REC-01"]["status"] == "warn"
    assert rep["level_confirmed"] == 1 and code == 1
    assert any(n.startswith("Level 2 (QMS evidence not resolved)") for n in rep["level_notes"])

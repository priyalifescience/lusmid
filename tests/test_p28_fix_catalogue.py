"""P28 fixes for P1-CAT-01, P1-ODCS-02, P1-REF-01, P1-REF-03, P1-SNAP-01, P2-ANC-01, P4-QC-01 and the view
generators (build/spec_issues_P28_catalogue.md). Each test failed before the fix. FICTIONAL data only."""
import copy
import hashlib
import json
import os

import pytest
import yaml

from helpers_l2 import make_gmp, make_public
from lusmid import views_l2
from lusmid.checks import l2_catalogue, l2_pointers
from lusmid.cli import validate
from lusmid.package import load

SECRET = "s3cr3t-Value-99"
QC = "data/qc_results.csv"


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def result(b, cid, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, out=None, **kw)
    return by_id(rep)[cid]


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def fails(c, *words):
    assert c["status"] == "fail", c
    for w in words:
        assert w in msgs(c), msgs(c)


def edit_file(rel, fn, kind="json"):
    def after(b):
        p = os.path.join(b.root, rel)
        with open(p, encoding="utf-8") as f:
            d = json.load(f) if kind == "json" else yaml.safe_load(f)
        fn(d)
        with open(p, "w", encoding="utf-8") as f:
            if kind == "json":
                json.dump(d, f, indent=2)
            else:
                yaml.safe_dump(d, f, sort_keys=False, allow_unicode=True)
    return after


def edited(maker, folder, fn, **kw):
    b = maker(folder, **kw)
    fn(b)
    return b


@pytest.fixture(scope="module")
def public(tmp_path_factory):
    return make_public(tmp_path_factory.mktemp("pub") / "p")


@pytest.fixture(scope="module")
def gmp(tmp_path_factory):
    return make_gmp(tmp_path_factory.mktemp("gmp") / "g")


def copy_of(b, tmp_path):
    """A writable copy of a module-scoped package (same qms index)."""
    import shutil

    class B:
        pass
    c = B()
    c.root = str(tmp_path / "copy")
    shutil.copytree(b.root, c.root)
    c.qms_index = b.qms_index
    return c


# ---- 1. DCAT-AP shapes patch: sh:shape -> sh:node -------------------------------------------------------------

def test_patched_shapes_copy_is_the_patch_of_the_unchanged_original():
    shacl = os.path.join(l2_catalogue.VENDOR, l2_catalogue.DCAT_DIR, "shacl")
    with open(os.path.join(shacl, "shapes.ttl"), "rb") as f:
        raw = f.read()
    with open(os.path.join(shacl, "shapes.lusmid-patched.ttl"), "rb") as f:
        patched = f.read()
    src = l2_catalogue._sources()
    assert hashlib.sha256(raw).hexdigest() == src["dcat-ap-3.0.1/shacl/shapes.ttl"][0]  # vendored byte for byte
    assert hashlib.sha256(patched).hexdigest() == src["dcat-ap-3.0.1/shacl/shapes.lusmid-patched.ttl"][0]
    assert l2_catalogue.patch_shapes(raw) == patched
    body = b"\n".join(x for x in patched.split(b"\n") if not x.startswith(b"#"))
    assert raw.count(b"sh:shape ") == 5 and body.count(b"sh:shape ") == 0
    assert body.count(l2_catalogue.SHAPE_LINK_FIX) == raw.count(l2_catalogue.SHAPE_LINK_FIX) + 5
    assert hashlib.sha256(raw).hexdigest().encode() in patched  # the header names the original
    with pytest.raises(l2_catalogue.VendorError):
        l2_catalogue.patch_shapes(raw.replace(l2_catalogue.SHAPE_LINK_BUG, b"", 1))


@pytest.mark.parametrize("label,fn", [
    ("issued not a date", lambda d: d.__setitem__("dct:issued", {"@value": "2026-13-45", "@type": "xsd:date"})),
    ("issued untyped", lambda d: d.__setitem__("dct:issued", {"@value": "last week"})),
    ("year typed as date", lambda d: d.__setitem__("dct:issued", {"@value": "2026", "@type": "xsd:date"})),
    ("period start", lambda d: d["dct:temporal"].__setitem__("dcat:startDate", {"@value": "2026-03",
                                                                                 "@type": "xsd:date"})),
])
def test_invalid_dates_fail_the_date_shape(tmp_path, public, label, fn):
    b = copy_of(public, tmp_path)
    edit_file("dcat.jsonld", fn)(b)
    c = result(b, "P1-CAT-01")
    fails(c, "sh:node", "xsd:gYearMonth")
    assert all(f["severity"] == "E" for f in c["findings"] if "sh:node" in f["message"])


# ---- 2. date literals typed by form ----------------------------------------------------------------------------

@pytest.mark.parametrize("value,dtype", [("2026", "xsd:gYear"), ("2026-03", "xsd:gYearMonth"),
                                         ("2026-03-31", "xsd:date"), ("2026-03-31T10:00:00+00:00", "xsd:dateTime"),
                                         ("2026-03-31T10:00:00.5Z", "xsd:dateTime"), ("Q1 2026", None)])
def test_date_literal_by_form(value, dtype):
    lit = views_l2._date_literal(value)
    assert lit["@value"] == value and lit.get("@type") == dtype


def test_year_and_month_periods_pass_after_the_patch(tmp_path):
    def m(d):
        d.desc["lusmid:dcat"]["temporal"] = {"start": "2026", "end": "2026-03"}
    b = make_public(tmp_path / "p", mutate=m)
    with open(os.path.join(b.root, "dcat.jsonld"), encoding="utf-8") as f:
        t = json.load(f)["dct:temporal"]
    assert t["dcat:startDate"]["@type"] == "xsd:gYear" and t["dcat:endDate"]["@type"] == "xsd:gYearMonth"
    c = result(b, "P1-CAT-01")
    assert c["status"] == "pass" and not c.get("findings"), c


# ---- 3. R5-27 per Distribution ---------------------------------------------------------------------------------

def _dist(d):
    return d["dcat:distribution"][0]


R527 = [
    ("own schema", lambda d: _dist(d)["dct:conformsTo"][0].__setitem__("@id", "https://example.org/other/schema"),
     "does not point to its own Table Schema"),
    ("licence", lambda d: _dist(d)["dct:license"].__setitem__("@id", "http://spdx.org/licenses/MIT"),
     "but the resource's licence CC-BY-4.0"),
    ("two per table", lambda d: d["dcat:distribution"].append(dict(_dist(d), **{"@id": _dist(d)["@id"] + "-b"})),
     "has 2 Distributions"),
    ("no table", lambda d: _dist(d).update({"lusmid:path": "data/none.csv", "dct:title": "none"}),
     "names no table of the package"),
]


@pytest.mark.parametrize("label,fn,text", R527, ids=[x[0] for x in R527])
def test_r5_27_each_distribution_is_its_table(tmp_path, public, label, fn, text):
    b = copy_of(public, tmp_path)
    edit_file("dcat.jsonld", fn)(b)
    fails(result(b, "P1-CAT-01"), text, "R5-27")


# ---- 4. credential scanner -------------------------------------------------------------------------------------

@pytest.mark.parametrize("key,value", [
    ("db_password", SECRET), ("PGPASSWORD", SECRET), ("aws_secret_access_key", SECRET), ("secret_key", SECRET),
    ("x-api-key", SECRET), ("storage_account_key", SECRET), ("apiSecretKey", SECRET), ("clientSecret", SECRET),
    ("description", "https://bucket.s3.amazonaws.com/f.csv?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential="
                    "AKIDEXAMPLE%2F20261209&X-Amz-Signature=" + "ab" * 32),
    ("description", "Authorization: Basic dXNlcjpwYXNzd29yZA=="), ("description", "Authorization: Bearer " + SECRET),
    ("description", "glpat-" + "x1" * 12), ("description", "AIza" + "Sy" * 17 + "A"),
    ("description", "dapi" + "0f" * 16), ("description", "https://acct.blob.core.windows.net/c?sv=2024&sig=" + SECRET),
    ("description", "https://api.example.org/x?token=" + SECRET),
    ("description", "Server=db;Password=" + SECRET),
])
def test_credentials_are_found(key, value):
    hits = l2_catalogue.credential_hits({key: value})
    assert hits, (key, value)
    assert SECRET not in json.dumps(hits)


@pytest.mark.parametrize("key,value", [
    ("auth", "kerberos"), ("authorization", "none"), ("token", "see vault"), ("sas", "disabled"),
    ("password", "${DB_PASSWORD}"), ("api_key", "<from the site key vault>"), ("auth_method", "password"),
    ("description", "uses Bearer authentication through the site SSO"), ("token", None), ("sas", False),
    ("description", "https://api.example.org/x?token=${TOKEN}"), ("location", "https://lims.example.org/api"),
])
def test_no_false_alarm_on_non_secret_values(key, value):
    assert l2_catalogue.credential_hits({key: value}) == []


def test_odcs_02_uses_the_scanner_on_servers(tmp_path, gmp):
    b = copy_of(gmp, tmp_path)
    edit_file("odcs.yaml", lambda d: d["servers"][0]["customProperties"].append(
        {"property": "lusmid:dbPassword", "value": SECRET, "vendor": "lusmid"}), "yaml")(b)
    c = result(b, "P1-ODCS-02")
    fails(c, "credential key 'dbPassword'", "R5-22")
    assert SECRET not in json.dumps(c)


# ---- 5. the same scanner for lakehouse catalogs and pointer uris -----------------------------------------------

UUID = "6f1c2a7e-0b4d-4c1e-9a55-3d2f8e7b1c90"


def _anchor(catalog):
    def m(d):
        d.desc["lusmid"]["lakehouse_anchors"] = [{"resource": "process_timeseries", "format": "iceberg",
                                                  "table_uuid": UUID, "snapshot_id": "7340001", "catalog": catalog,
                                                  "retrieved_at": "2026-12-08T09:00:00+00:00"}]
    return m


@pytest.mark.parametrize("catalog,kind", [("https://catalog.example.org/v1?token=" + SECRET, "credential parameter"),
                                          ("https://svc:" + SECRET + "@catalog.example.org/", "user:password@")])
def test_snap_01_catalog_credentials(tmp_path, catalog, kind):
    b = make_gmp(tmp_path / "g", mutate=_anchor(catalog), release=False)
    c = result(b, "P1-SNAP-01")
    fails(c, kind, "R5-35")
    assert SECRET not in json.dumps(c)


@pytest.mark.parametrize("uri,kind", [("https://qms.example.org/doc/7?sig=" + SECRET, "credential parameter"),
                                      ("https://u:" + SECRET + "@qms.example.org/doc/7", "user:password@")])
def test_ref_01_pointer_uri_credentials(tmp_path, uri, kind):
    def m(d):
        next(p for p in d.docs["evidence/refs.json"]["refs"] if p["ref_id"] == "ref-cc-etl-01")["uri"] = uri
    c = result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-01")
    fails(c, kind, "5.7")


# ---- 6. 'Not for' items as their own constraints; the LLM constraint text -------------------------------------

def _ctx(d):
    return d["context"]["constraints"]


NOT_FOR = [
    ("opposite statement", lambda d: _ctx(d)[0].__setitem__(
        "constraint", "Suitable for any real GMP decision, such as batch release"), "'Not for' item: any real GMP"),
    ("inside a sentence", lambda d: _ctx(d)[0].__setitem__(
        "constraint", "It is fine to use for any real GMP decision, such as batch release"), "one constraint per item"),
    ("llm permissive text", lambda d: _ctx(d)[3].__setitem__(
        "constraint", "External LLM processing is allowed for these data"), "does not state that external LLM"),
    ("llm double negative", lambda d: _ctx(d)[3].__setitem__(
        "constraint", "External LLM processing is not prohibited"), "does not state that external LLM"),
]


@pytest.mark.parametrize("label,fn,text", NOT_FOR, ids=[x[0] for x in NOT_FOR])
def test_odcs_02_context_rules(tmp_path, gmp, label, fn, text):
    b = copy_of(gmp, tmp_path)
    edit_file("odcs.yaml", fn, "yaml")(b)
    fails(result(b, "P1-ODCS-02"), text, "R5-23")


@pytest.mark.parametrize("text,ok", [
    ("No external LLM processing: do not send these data to an AI service outside the company's control "
     "(lusmid.external_llm_allowed = false)", True),
    ("Never send these data to an external LLM", True), ("External LLM use is prohibited", True),
    ("External LLM processing is allowed", False), ("Use any LLM you like", False),
])
def test_llm_text_rule(text, ok):
    assert l2_catalogue.llm_text_prohibits(text) is ok


# ---- 13. external_llm_allowed true: nothing permissive in constraints; ANC wording ------------------------------

def test_llm_true_writes_no_permissive_constraint(tmp_path):
    b = make_gmp(tmp_path / "g", mutate=lambda d: d.desc["lusmid"].__setitem__("external_llm_allowed", True),
                 release=False)
    with open(os.path.join(b.root, "odcs.yaml"), encoding="utf-8") as f:
        d = yaml.safe_load(f)
    for c in d["context"]["constraints"]:
        assert "allowed" not in c["constraint"].lower() or "not allowed" in c["constraint"].lower(), c
        assert all(p["property"] != "lusmid:externalLlmAllowed" for p in c.get("customProperties") or [])
    assert {"property": "lusmid:externalLlmAllowed", "value": True, "vendor": "lusmid"} in d["customProperties"]
    c = result(b, "P1-ODCS-02")
    assert c["status"] == "pass" and not c.get("findings"), c
    # a constraint stating the true value is permissive text in negative guidance: it fails
    edit_file("odcs.yaml", lambda d: _ctx(d).append({"constraint": "External LLM processing is allowed",
                                                     "customProperties": [{"property": "lusmid:externalLlmAllowed",
                                                                           "value": True, "vendor": "lusmid"}]}),
              "yaml")(b)
    fails(result(b, "P1-ODCS-02"), "constraints hold negative guidance only")


def test_anc_01_wording_for_a_package_that_is_not_public(tmp_path):
    def m(d):
        d.desc["lusmid"].update(record_class="research", access="internal", residency=["IE"],
                                external_llm_allowed=False)
        d.desc["lusmid"].pop("external_anchor", None)
    b = make_public(tmp_path / "r", mutate=m)

    class Opts:
        level_notes, verify_release, qms_index = [], False, None
    out = l2_pointers.anc_01(load(b.root), Opts())
    assert out and out[0].severity == "A" and "unanchored" in out[0].message
    assert "public package" not in out[0].message and "R5-38" in out[0].message


# ---- 8, 9. P4-QC-01: unlisted pointers on any row; exclusions of QC records only -------------------------------

def _qc_cell(result_id, col, val):
    def m(d):
        import csv
        import io
        from helpers_l2 import csv_bytes
        rows = list(csv.reader(io.StringIO(d.files[QC].decode("utf-8"))))
        h = rows[0]
        for r in rows[1:]:
            if r[h.index("result_id")] == result_id:
                r[h.index(col)] = val
        d.files[QC] = csv_bytes(h, rows[1:])
    return m


def test_qc_01_unlisted_pointer_on_a_reportable_row(tmp_path):
    c = result(make_gmp(tmp_path / "g", mutate=_qc_cell("QCR-0001", "investigation_ref", "ref-inv-404"),
                        release=False), "P4-QC-01")
    fails(c, "ref-inv-404", "R5-13")


def _exclusion(row):
    def m(d):
        d.files["exclusions.csv"] = d.files["exclusions.csv"] + (",".join(row) + "\n").encode("utf-8")
    return m


def test_qc_01_ignores_invalid_readings_of_other_tables(tmp_path):
    row = ["TS-000099", "package", "INVALID_READING", "Historian flagged the point invalid (sensor fault)",
           "U-3HX8TA", "2026-12-08T09:21:00+00:00", "sha256:" + "b" * 64, "process_timeseries"]
    c = result(make_gmp(tmp_path / "g", mutate=_exclusion(row), release=False), "P4-QC-01")
    assert c["status"] == "pass" and not c.get("findings"), c


def test_qc_01_exclusion_table_column_decides(tmp_path):
    def m(d):  # the `table` column (owner decision 4a) names the QC table
        text = d.files["exclusions.csv"].decode("utf-8").splitlines()
        text.append("X-1,package,INVALIDATED_RESULT,Result invalidated after investigation,U-3HX8TA,"
                    "2026-12-08T09:21:00+00:00,sha256:" + "c" * 64 + ",qc_results")
        d.files["exclusions.csv"] = ("\n".join(text) + "\n").encode("utf-8")
    fails(result(make_gmp(tmp_path / "g", mutate=m, release=False), "P4-QC-01"), "X-1", "R6-21")


# ---- 11. sop pointers in gmp_record packages need effective_to --------------------------------------------------

def _sops(d):
    return [p for p in d.docs["evidence/refs.json"]["refs"] if p["kind"] == "sop"]


def test_ref_01_sop_pointer_without_effective_to_is_in_force(tmp_path):
    """Owner decision 2 (9 Dec 2026, K3): an absent or empty effective_to means in force at retrieved_at."""
    def m(d):
        _sops(d)[0]["effective_to"] = ""
    c = result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-01")
    assert c["status"] == "pass" and not c.get("findings"), c


def test_ref_01_sop_pointer_without_effective_from_fails(tmp_path):
    def m(d):
        _sops(d)[0].pop("effective_from")
    c = result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-01")
    fails(c, "no effective_from", "5.7")


def test_ref_01_sop_pointer_end_before_start_fails(tmp_path):
    def m(d):
        _sops(d)[0]["effective_to"] = "2025-12-31"
    c = result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-01")
    fails(c, "is before effective_from", "5.7")


def test_ref_03_open_end_covers_only_up_to_retrieved_at(tmp_path):
    def m(d):
        for p in _sops(d):
            p["retrieved_at"] = "2026-01-01T00:00:00+00:00"
    c = result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-03")
    fails(c, "in force only up to retrieved_at", "owner decision 2")


def test_ref_01_sop_pointers_with_both_dates_pass(tmp_path):
    def m(d):
        for p in _sops(d):
            p["effective_to"] = "2027-12-31"
    c = result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-01")
    assert c["status"] == "pass" and not c.get("findings"), c


# ---- 12. P1-REF-03 checks every cited document -----------------------------------------------------------------

def _qrow(d, rid):
    return next(r for r in d.qms if r["ref_id"] == rid)


@pytest.mark.parametrize("rid,kind", [("ref-cc-etl-01", "change_control"), ("ref-val-lims-01", "validation_report")])
def test_ref_03_cited_document_superseded_at_activity_start(tmp_path, rid, kind):
    def m(d):
        _qrow(d, rid).update(status="superseded", effective_to="2026-12-01")
    c = result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-03")
    fails(c, rid, kind, "superseded", "P1-REF-03")


def test_ref_03_cited_document_superseded_later_passes(tmp_path):
    def m(d):
        _qrow(d, "ref-cc-etl-01").update(status="superseded", effective_to="2026-12-31")
    c = result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-03")
    assert c["status"] == "pass" and not c.get("findings"), c


def test_ref_03_pointer_effective_to_before_start(tmp_path):
    def m(d):
        next(p for p in d.docs["evidence/refs.json"]["refs"] if p["ref_id"] == "ref-cc-etl-01")["effective_to"] = \
            "2026-11-30"
    fails(result(make_gmp(tmp_path / "g", mutate=m, release=False), "P1-REF-03"), "ref-cc-etl-01",
          "after effective_to 2026-11-30")


# ---- 14-16. generator exports ----------------------------------------------------------------------------------

def test_dcat_licence_iris():
    assert views_l2.dcat_licence_iri("CC-BY-4.0", {}) == \
        "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"
    assert views_l2.dcat_licence_iri("MIT", {}) == "http://spdx.org/licenses/MIT"
    assert views_l2.dcat_licence_iri("LicenseRef-fx-terms", {"LicenseRef-fx-terms": {"path": "TERMS.md"}}) == \
        "TERMS.md"


def test_dcat_view_licence_and_dqv(public):
    with open(os.path.join(public.root, "dcat.jsonld"), encoding="utf-8") as f:
        d = json.load(f)
    lic = _dist(d)["dct:license"]
    assert not lic["@id"].endswith(".html") and lic["dct:identifier"] == "CC-BY-4.0"
    for m in d["dqv:hasQualityMeasurement"]:
        dim = m["dqv:isMeasurementOf"]["dqv:inDimension"]
        assert dim["@type"] == "dqv:Dimension" and dim["@id"].startswith("https://w3id.org/lusmid/terms/")
        assert dim["dqv:inCategory"]["skos:prefLabel"] == m["lusmid:dimension"]
        assert m["lusmid:tolerance"]["@type"] == "xsd:double" and m["lusmid:evidence"]


def test_odcs_library_metrics(gmp):
    with open(os.path.join(gmp.root, "odcs.yaml"), encoding="utf-8") as f:
        d = yaml.safe_load(f)
    lib, text = [], []
    for o in d["schema"]:
        for p in o["properties"]:
            lib += [(p["name"], q) for q in p.get("quality") or []]
        text += o.get("quality") or []
    metrics = {q["metric"] for _, q in lib}
    assert metrics == {"missingValues", "duplicateValues", "invalidValues"}
    for _, q in lib:
        assert q["type"] == "library" and q["unit"] == "percent" and "mustBeLessOrEqualTo" in q
        assert any(cp["property"] == "lusmid:claimId" for cp in q["customProperties"])
    assert all(q["type"] == "text" for q in text) and text
    codes = next(q for _, q in lib if q["metric"] == "invalidValues")["arguments"]["validValues"]
    assert codes == ["entered", "reviewed", "approved"]
    c = result(gmp, "P1-ODCS-01")  # the vendored ODCS v3.2.0 schema validates the library rules
    assert c["status"] == "pass" and not c.get("findings"), c
    v = l2_catalogue.odcs_validator()
    bad = copy.deepcopy(d)
    for o in bad["schema"]:
        for p in o["properties"]:
            for q in p.get("quality") or []:
                q["metric"] = "notAMetric"
    assert not list(v.iter_errors(d)) and list(v.iter_errors(bad))  # the schema really checks library rules

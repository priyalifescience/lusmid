"""P23: GMP record checks P2-GOV-01, P2-GOV-02, P2-AUD-01, P2-RET-01, P2-HYB-01, P2-SDV-01, P2-TXT-01, P2-REL-01
(spec 4.5, 6.6 to 6.9, R6-05b, R9-04a, R13-06). FICTIONAL data only: every package is built by tests/helpers_l2.py
(the former tests/helpers_l2_p23.py extension, the redaction-quality claim, was folded into it in P26)."""
import csv
import io
import hashlib
import json
import os

import pytest

from helpers_l2 import ENGINEER, QA, csv_bytes, json_bytes, make_gmp, make_public, qms_row, write_qms
from lusmid import report
from lusmid.cli import validate

P23 = ("P2-GOV-01", "P2-GOV-02", "P2-AUD-01", "P2-RET-01", "P2-HYB-01", "P2-SDV-01", "P2-TXT-01", "P2-REL-01")
RETR = "2026-12-09T08:00:00+00:00"


def run(b, qms=True, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index if qms else None, **kw)
    return {c["id"]: c for c in rep["checks"]}


def gmp(tmp_path, mutate, **kw):
    return run(make_gmp(tmp_path / "pkg", mutate=mutate, release=False), **kw)


def fails(c, cid, rule, status="fail"):
    assert c[cid]["status"] == status, c[cid]
    assert any(rule in f["message"] for f in c[cid].get("findings", [])), c[cid].get("findings")


def passes(c, cid):
    assert c[cid]["status"] == "pass" and not c[cid].get("findings"), c[cid]


def gov(d):
    return d.desc["lusmid"]["governance"]


def schema(d, name):
    return next(r for r in d.desc["resources"] if r["name"] == name)["schema"]


def field(d, table, name):
    return next(f for f in schema(d, table)["fields"] if f["name"] == name)


def ref(d, rid):
    return next(p for p in d.docs["evidence/refs.json"]["refs"] if p["ref_id"] == rid)


def add_ref(d, rid, kind, doc):
    p = {"ref_id": rid, "kind": kind, "system": "eqms:QMS-01", "document_id": doc, "version": "1",
         "retrieved_at": RETR, "attested_by": QA}
    d.docs["evidence/refs.json"]["refs"].append(p)
    d.qms.append(qms_row(p, effective_from="2026-01-01"))


def edit_csv(d, rel, fn):
    rows = list(csv.reader(io.StringIO(d.files[rel].decode("utf-8"))))
    header, body = rows[0], rows[1:]
    fn(header, body)
    d.files[rel] = csv_bytes(header, body)


def set_cell(d, rel, row, col, value):
    def fn(h, b):
        b[row][h.index(col)] = value
    edit_csv(d, rel, fn)


def prov(d):
    return d.docs["provenance.json"]


def aud(d, i=0):
    return d.docs["evidence/audit_trail_refs.json"]["systems"][i]


def ret(d):
    return d.docs["evidence/retention.json"]["entries"][0]


# ---- good packages --------------------------------------------------------------------------------------------

def test_good_gmp_package_passes(tmp_path):
    b = make_gmp(tmp_path / "g")
    c = run(b)
    for cid in P23:
        if cid != "P2-REL-01":
            passes(c, cid)
    for cid in ("P2-GOV-02", "P2-HYB-01"):
        assert "nothing to check" in c[cid]["reason"]
    assert c["P2-REL-01"]["status"] == "not-run" and c["P2-REL-01"]["reason"].startswith(report.PRE_RELEASE)
    passes(run(b, verify_release=True), "P2-REL-01")


def test_public_package_is_out_of_scope(tmp_path):
    c = run(make_public(tmp_path / "p"))
    for cid in P23:
        assert c[cid]["status"] == "not-run" and "public_reference" in c[cid]["reason"], c[cid]


# ---- P2-GOV-01 ------------------------------------------------------------------------------------------------

def test_gov01_block_missing(tmp_path):
    c = gmp(tmp_path, lambda d: d.desc["lusmid"].pop("governance"))
    fails(c, "P2-GOV-01", "lusmid.governance is missing (R6-10)")


@pytest.mark.parametrize("key", ["data_criticality", "data_risk", "data_owner", "process_sme", "qa_approver",
                                 "regulated_user"])
def test_gov01_member_missing(tmp_path, key):
    fails(gmp(tmp_path, lambda d: gov(d).pop(key)), "P2-GOV-01", f"{key} ")


@pytest.mark.parametrize("key", ["data_criticality", "data_risk"])
@pytest.mark.parametrize("part,rule", [("class", "has no class (R6-10)"), ("rationale", "has no rationale (R6-10)"),
                                       ("pointer", "pointer: no pointer given (R6-10)")])
def test_gov01_each_class_has_rationale_and_pointer(tmp_path, key, part, rule):
    fails(gmp(tmp_path, lambda d: gov(d)[key].pop(part)), "P2-GOV-01", f"{key} {rule}")


def test_gov01_pointer_listed_in_refs(tmp_path):
    c = gmp(tmp_path, lambda d: gov(d)["data_risk"].__setitem__("pointer", {"ref_id": "ref-risk-99"}))
    fails(c, "P2-GOV-01", "'ref-risk-99' is not listed in evidence/refs.json (R6-10, R5-13)")


def test_gov01_role_and_individual_id(tmp_path):
    fails(gmp(tmp_path, lambda d: gov(d)["data_owner"].pop("role")), "P2-GOV-01", "data_owner is missing or has no role")
    c = gmp(tmp_path / "b", lambda d: gov(d)["qa_approver"].__setitem__("id", "QA"))
    fails(c, "P2-GOV-01", "qa_approver id 'QA' is not an individual ID")


def test_gov01_supplier(tmp_path):
    def sup(qa_ref):
        return lambda d: gov(d).__setitem__("supplier", {"legal_entity": "Fictional Data Supplier (test entity)",
                                                         "quality_agreement": {"ref_id": qa_ref}})
    fails(gmp(tmp_path, sup("ref-qa-agreement-99")), "P2-GOV-01", "supplier quality_agreement: pointer")

    def listed(d):
        add_ref(d, "ref-qa-agreement-01", "approval", "QAG-SUPPLIER-0001")
        sup("ref-qa-agreement-01")(d)
    passes(gmp(tmp_path / "b", listed), "P2-GOV-01")


def test_gov01_criticality_pointer_carries_sha256(tmp_path):
    def m(d):
        gov(d)["data_criticality"]["pointer"].pop("sha256")
        ref(d, "ref-crit-01").pop("sha256")
    fails(gmp(tmp_path, m), "P2-GOV-01", "data_criticality pointer carries no sha256 of the QMS master (R6-13 b")

    def only_in_refs(d):  # the sha256 may be carried by refs.json alone
        gov(d)["data_criticality"]["pointer"].pop("sha256")
    passes(gmp(tmp_path / "b", only_in_refs), "P2-GOV-01")


def test_gov01_scope_sha256_must_agree(tmp_path):
    c = gmp(tmp_path, lambda d: gov(d)["gmp_scope_decision"]["approval"].__setitem__("sha256", "0" * 64))
    fails(c, "P2-GOV-01", "gmp_scope_decision approval: sha256 in the descriptor differs from evidence/refs.json")


@pytest.mark.parametrize("rid", ["ref-scope-01", "ref-crit-01"])
def test_gov01_pointers_resolve(tmp_path, rid):
    def m(d):
        next(r for r in d.qms if r["ref_id"] == rid)["status"] = "superseded"
    fails(gmp(tmp_path, m), "P2-GOV-01", "does not resolve")

    def other_master(d):
        next(r for r in d.qms if r["ref_id"] == rid)["sha256"] = "1" * 64
    fails(gmp(tmp_path / "b", other_master), "P2-GOV-01", "sha256 differs")


def test_gov01_scope_pointer_kind(tmp_path):
    c = gmp(tmp_path, lambda d: ref(d, "ref-scope-01").__setitem__("kind", "sop"))
    fails(c, "P2-GOV-01", "expected approval (R6-10)")


def test_gov01_without_qms_index_is_not_run(tmp_path):
    c = run(make_gmp(tmp_path / "g"), qms=False)
    assert c["P2-GOV-01"]["status"] == "not-run" and "QMS index" in c["P2-GOV-01"]["reason"]


# ---- P2-GOV-02 ------------------------------------------------------------------------------------------------

def _outside(d, rationale=True):
    gov(d)["gmp_scope_decision"]["decision"] = "outside_gmp"
    if rationale:
        gov(d)["scope_rationale"] = ("Used only to tune a fictional dashboard; must not support batch release or QP "
                                     "certification")


def test_gov02_outside_gmp_complete(tmp_path):
    c = gmp(tmp_path, _outside)
    passes(c, "P2-GOV-02")
    assert c["P2-REL-01"]["status"] == "not-run" and "in_gmp" in c["P2-REL-01"]["reason"]  # scoped out


def test_gov02_rationale_missing(tmp_path):
    fails(gmp(tmp_path, lambda d: _outside(d, rationale=False)), "P2-GOV-02", "scope_rationale is missing",
          status="warn")


def test_gov02_card_not_for_names_a_gmp_decision(tmp_path):
    def m(d):
        _outside(d)
        d.files["README.md"] = d.files["README.md"].replace(b"any real GMP decision, such as batch release",
                                                            b"weather forecasting").replace(
            b"training, tuning or testing a real model", b"marketing material")
    fails(gmp(tmp_path, m), "P2-GOV-02", "names a GMP decision", status="warn")

    def no_list(b):  # the build refuses a card without a Not for list, so the sealed card is edited afterwards
        p = os.path.join(b.root, "README.md")
        with open(p, "rb") as f:
            text = f.read()
        with open(p, "wb") as f:
            f.write(text.replace(b"Not for:", b"Also:"))
    c = run(make_gmp(tmp_path / "b" / "pkg", mutate=_outside, after=no_list, release=False))
    fails(c, "P2-GOV-02", "no Not for list", status="warn")


# ---- P2-AUD-01 ------------------------------------------------------------------------------------------------

def test_aud01_title_states_what_is_not_checked(tmp_path):
    c = run(make_gmp(tmp_path / "g"))
    assert "R6-12" in c["P2-AUD-01"]["title"] and "not checked" in c["P2-AUD-01"]["title"]


def test_aud01_file_missing(tmp_path):
    def m(d):
        d.docs.pop("evidence/audit_trail_refs.json")
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "audit_trail_refs"]
    fails(gmp(tmp_path, m), "P2-AUD-01", "evidence/audit_trail_refs.json not found (R6-11)")


def test_aud01_each_source_system_has_an_entry(tmp_path):
    def m(d):
        d.docs["evidence/audit_trail_refs.json"]["systems"].pop(3)  # historian
    fails(gmp(tmp_path, m), "P2-AUD-01", "source system 'historian:HIST-01' has no entry")

    def dup(d):
        d.docs["evidence/audit_trail_refs.json"]["systems"].append(dict(aud(d)))
    fails(gmp(tmp_path / "b", dup), "P2-AUD-01", "listed more than once (R6-11)")


@pytest.mark.parametrize("value,rule", [("ref-sop-atr-none", "a) audit-trail review procedure: pointer 'ref-sop-atr-none' "
                                                             "is not listed"),
                                        ("ref-atr-routine-lims", "expected sop (R6-11 a)")])
def test_aud01_a_review_procedure(tmp_path, value, rule):
    fails(gmp(tmp_path, lambda d: aud(d).__setitem__("review_procedure_ref", value)), "P2-AUD-01", rule)


def test_aud01_b_routine_review(tmp_path):
    c = gmp(tmp_path, lambda d: aud(d)["routine_review"].__setitem__("refs", ["ref-atr-routine-none"]))
    fails(c, "P2-AUD-01", "b) routine review: pointer 'ref-atr-routine-none' is not listed")
    c = gmp(tmp_path / "b", lambda d: aud(d)["routine_review"].__setitem__("refs", []))
    fails(c, "P2-AUD-01", "b) no evidence of the routine audit-trail and data review")


@pytest.mark.parametrize("key,value,rule", [
    ("reviewer", "QA", "c) extraction reviewer 'QA' is not an individual ID"),
    ("ref", "ref-atr-xfer-99", "c) extraction review: pointer 'ref-atr-xfer-99' is not listed"),
    ("window_start", "2026-12-08T08:05:00+00:00", "does not cover extraction activity 'act-extract-01'"),
    ("reviewed_at", "2026-12-08T09:00:00+00:00", "dated before the end of the reviewed window (R6-11 c)"),
])
def test_aud01_c_extraction_review(tmp_path, key, value, rule):
    fails(gmp(tmp_path, lambda d: aud(d)["extraction_review"].__setitem__(key, value)), "P2-AUD-01", rule)


def test_aud01_d_electronic_copy(tmp_path):
    c = gmp(tmp_path, lambda d: aud(d)["electronic_copy"].__setitem__("obtainable", False))
    fails(c, "P2-AUD-01", "d) no confirmation that a complete, searchable and sortable electronic copy")
    c = gmp(tmp_path / "b", lambda d: aud(d)["electronic_copy"].__setitem__("ref", "ref-at-copy-none"))
    fails(c, "P2-AUD-01", "d) electronic copy: pointer 'ref-at-copy-none' is not listed")


# ---- P2-RET-01 ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("product", ["atmp", "blood_plasma"])
def test_ret01_special_products_need_special_class(tmp_path, product):
    c = gmp(tmp_path, lambda d: ret(d).__setitem__("product_type", product))
    fails(c, "P2-RET-01", f"product_type {product} requires retention class batch_record_special or site_defined")

    def special(d):  # P28: retain_until >= latest per-batch input date (2028-11-30) + site_period
        ret(d).update(product_type=product, retention_class="batch_record_special", site_period="P30Y",
                      legal_basis="Fictional product-specific rule (test only)", retain_until="2058-11-30")
    passes(gmp(tmp_path / "b", special), "P2-RET-01")


def test_ret01_class_fits_product_type(tmp_path):
    c = gmp(tmp_path, lambda d: ret(d).__setitem__("retention_class", "batch_record_imp"))
    fails(c, "P2-RET-01", "retention class batch_record_imp does not fit product_type 'commercial'")


def test_ret01_retain_until_not_before_class_minimum(tmp_path):
    c = gmp(tmp_path, lambda d: ret(d).__setitem__("retain_until", "2031-11-23"))
    fails(c, "P2-RET-01", "retain_until 2031-11-23 is earlier than 2031-11-24")
    passes(gmp(tmp_path / "b", lambda d: ret(d).__setitem__("retain_until", "2035-01-01")), "P2-RET-01")


def test_ret01_maximum_over_all_batches(tmp_path):
    # a later QP certification for batch 2 moves the class minimum past the stated retain_until
    c = gmp(tmp_path, lambda d: set_cell(d, "evidence/retention_inputs.csv", 1, "qp_certification_date", "2027-01-15"))
    fails(c, "P2-RET-01", "earlier than 2032-01-15")


def test_ret01_imp_preset(tmp_path):
    def imp(until):
        def m(d):
            ret(d).update(retention_class="batch_record_imp", product_type="imp", retain_until=until)
            for i in (0, 1):
                set_cell(d, "evidence/retention_inputs.csv", i, "last_trial_end_date", "2027-06-30")
        return m
    fails(gmp(tmp_path, imp("2031-11-24")), "P2-RET-01", "earlier than 2032-06-30")
    passes(gmp(tmp_path / "b", imp("2032-06-30")), "P2-RET-01")

    def no_trial(d):
        ret(d).update(retention_class="batch_record_imp", product_type="imp")
    fails(gmp(tmp_path / "c", no_trial), "P2-RET-01", "has no last_trial_end_date")


def test_ret01_read_only(tmp_path):
    fails(gmp(tmp_path, lambda d: ret(d).__setitem__("read_only", False)), "P2-RET-01", "read_only must be true")


def test_ret01_restore_test_date(tmp_path):
    fails(gmp(tmp_path, lambda d: ret(d).pop("last_restore_test")), "P2-RET-01", "no valid last_restore_test date")
    c = gmp(tmp_path / "b", lambda d: ret(d).__setitem__("last_restore_test", "2026-12-10"))
    fails(c, "P2-RET-01", "after the package creation time")


def test_ret01_preset_labelled_draft(tmp_path):
    c = gmp(tmp_path, lambda d: ret(d).__setitem__("basis", "Chapter 4 s.4.77"))
    fails(c, "P2-RET-01", "does not label the preset as a draft value (R6-16)")


def test_ret01_inputs(tmp_path):
    def m(d):
        d.files.pop("evidence/retention_inputs.csv")
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "retention_inputs"]
    fails(gmp(tmp_path, m), "P2-RET-01", "evidence/retention_inputs.csv not found")
    c = gmp(tmp_path / "b", lambda d: edit_csv(d, "evidence/retention_inputs.csv", lambda h, b: b.pop(1)))
    fails(c, "P2-RET-01", "batch 'FX-L2-B002' in the package has no row")

    def blank(d):
        for col in ("expiry_date", "qp_certification_date"):
            set_cell(d, "evidence/retention_inputs.csv", 0, col, "")
    fails(gmp(tmp_path / "c", blank), "P2-RET-01", "has neither expiry_date nor qp_certification_date")
    c = gmp(tmp_path / "d", lambda d: set_cell(d, "evidence/retention_inputs.csv", 0, "expiry_date", "2028-13-01"))
    fails(c, "P2-RET-01", "is not an RFC 3339 full-date")


def test_ret01_ai_test_evidence_covers_batch_records(tmp_path):
    def m(d):
        d.docs["evidence/retention.json"]["entries"].append(
            {"retention_class": "ai_test_evidence", "product_type": "commercial", "basis": "LUSMID proposal",
             "retain_until": "2030-01-01", "read_only": True, "location_class": "eqms_read_only_archive",
             "last_restore_test": "2026-11-02"})
    fails(gmp(tmp_path, m), "P2-RET-01", "ai_test_evidence retain_until 2030-01-01 is earlier than the batch-record")


# ---- P2-HYB-01 ------------------------------------------------------------------------------------------------

def _hybrid(d, method="manual_transcription"):
    """deviations become a hybrid record (fictional paper deviation forms transcribed into the QMS)."""
    add_ref(d, "ref-capture-01", "capture_procedure", "SOP-CAPTURE-0003")
    add_ref(d, "ref-verif-01", "verification_record", "VER-DEV-TRANSCRIPTION-2026-11")
    add_ref(d, "ref-tcp-01", "true_copy_procedure", "SOP-TRUECOPY-0002")
    s = schema(d, "deviations")
    s.update({"lusmid:originalMedium": "hybrid", "lusmid:captureProcedure": {"ref_id": "ref-capture-01"},
              "lusmid:verificationRecord": {"ref_id": "ref-verif-01"}})
    src = next(u for u in prov(d)["activities"][0]["used"] if u["entity"] == "src-qms-deviations")
    src.update(extraction_method=method, original_medium="hybrid")


def test_hyb01_good_hybrid_table(tmp_path):
    passes(gmp(tmp_path, _hybrid), "P2-HYB-01")


def test_hyb01_record_status_derived_extract(tmp_path):
    def m(d):
        _hybrid(d)
        schema(d, "deviations")["lusmid:recordStatus"] = "original"
    fails(gmp(tmp_path, m), "P2-HYB-01", "record status must be derived_extract, not 'original' (R6-05b)")


@pytest.mark.parametrize("key,kind", [("lusmid:captureProcedure", "capture_procedure"),
                                      ("lusmid:verificationRecord", "verification_record")])
def test_hyb01_pointers(tmp_path, key, kind):
    def gone(d):
        _hybrid(d)
        schema(d, "deviations").pop(key)
    fails(gmp(tmp_path, gone), "P2-HYB-01", f"({key}): no pointer given (R6-05b)")

    def wrong(d):
        _hybrid(d)
        schema(d, "deviations")[key] = {"ref_id": "ref-sop-extract-01"}
    fails(gmp(tmp_path / "b", wrong), "P2-HYB-01", f"expected {kind} (R6-05b)")


def test_hyb01_provenance_names_capture_method(tmp_path):
    fails(gmp(tmp_path, lambda d: _hybrid(d, "validated_interface")), "P2-HYB-01",
          "provenance names no capture method")


def test_hyb01_scanned_true_copy_needs_true_copy_procedure(tmp_path):
    fails(gmp(tmp_path, lambda d: _hybrid(d, "scanned_true_copy")), "P2-HYB-01", "scanned images used as true copies")

    def with_tcp(d):
        _hybrid(d, "scanned_true_copy")
        schema(d, "deviations")["lusmid:trueCopyProcedure"] = {"ref_id": "ref-tcp-01"}
    passes(gmp(tmp_path / "b", with_tcp), "P2-HYB-01")


# ---- P2-SDV-01 ------------------------------------------------------------------------------------------------

def sv(d):
    return prov(d)["source_verification"]


def test_sdv01_record_missing(tmp_path):
    fails(gmp(tmp_path, lambda d: prov(d).pop("source_verification")), "P2-SDV-01", "has no source_verification")


@pytest.mark.parametrize("key,value,rule", [
    ("sample_size", 0, "sample_size must be a positive integer (R9-04a)"),
    ("sample_size", 999, "sample_size 999 is larger than the 25 records"),
    ("selection", "", "selection basis"),
    ("fields", [], "fields compared are missing (R9-04a)"),
    ("fields", ["result_value", "potency_label"], "compared field 'potency_label' is not a field"),
    ("differences", None, "the result (differences"),
    ("verifier", "QA team", "verifier 'QA team' is not an individual ID"),
    ("verifier", ENGINEER, "is an agent of the extraction; the person must be independent"),
    ("verifier", "S-ETL001", "is an agent of the extraction"),
    ("record_ref", "ref-sdv-99", "pointer 'ref-sdv-99' is not listed"),
    ("record_ref", "ref-sop-extract-01", "expected verification_record (R9-04a)"),
])
def test_sdv01_rules(tmp_path, key, value, rule):
    def m(d):
        if value is None:
            sv(d).pop(key)
        else:
            sv(d)[key] = value
    fails(gmp(tmp_path, m), "P2-SDV-01", rule)


def test_sdv01_table_qualified_fields(tmp_path):
    c = gmp(tmp_path, lambda d: sv(d).__setitem__("fields", ["qc_results.result_value", "batch_records.actual_value"]))
    passes(c, "P2-SDV-01")


# ---- P2-TXT-01 ------------------------------------------------------------------------------------------------

def _pre(d):
    return d.docs["evidence/preprocessing.json"]


def _redact_step(d):
    return next(s for s in _pre(d)["steps"] if s["kind"] == "redaction")


def test_txt01_free_text_needs_redaction_status_column(tmp_path):
    def m(d):
        edit_csv(d, "data/deviations.csv", lambda h, b: [r.pop(h.index("redaction_status")) for r in b] +
                 [h.remove("redaction_status")])
        s = schema(d, "deviations")
        s["fields"] = [f for f in s["fields"] if f["name"] != "redaction_status"]
    fails(gmp(tmp_path, m), "P2-TXT-01", "free-text field 'description' has no per-record redaction_status column")


def test_txt01_every_record_has_a_status(tmp_path):
    c = gmp(tmp_path, lambda d: set_cell(d, "data/deviations.csv", 1, "redaction_status", ""))
    fails(c, "P2-TXT-01", "row 3: free text in 'description' has no redaction_status (R13-06)")


def test_txt01_redaction_step_listed(tmp_path):
    def gone(d):
        _pre(d)["steps"] = [s for s in _pre(d)["steps"] if s["kind"] != "redaction"]
    fails(gmp(tmp_path, gone), "P2-TXT-01", "redaction of free-text field deviations.description is not a step")
    c = gmp(tmp_path / "b", lambda d: _redact_step(d).__setitem__("fields", ["deviations.category"]))
    fails(c, "P2-TXT-01", "is not a step in evidence/preprocessing.json (R13-06)")

    def missing(d):
        d.docs.pop("evidence/preprocessing.json")
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "preprocessing"]
    fails(gmp(tmp_path / "c", missing), "P2-TXT-01", "evidence/preprocessing.json not found (R13-06)")


def test_txt01_step_has_parameters_and_known_activity(tmp_path):
    fails(gmp(tmp_path, lambda d: _redact_step(d).__setitem__("parameters", {})), "P2-TXT-01",
          "records no parameters (R13-06)")
    fails(gmp(tmp_path / "b", lambda d: _redact_step(d).__setitem__("activity", "act-redact-99")), "P2-TXT-01",
          "names activity 'act-redact-99', which provenance.json does not list")
    fails(gmp(tmp_path / "c", lambda d: _redact_step(d).pop("code_hash")), "P2-TXT-01", "code_hash")


def test_txt01_redaction_quality_claim(tmp_path):
    def m(d):
        q = d.docs["quality.json"]
        q["claims"] = [cl for cl in q["claims"] if "redact" not in cl["measure"]]
    fails(gmp(tmp_path, m), "P2-TXT-01", "quality.json has no redaction-quality claim")


def test_txt01_free_text_detection(tmp_path):
    def comment(d):  # a new free-text column in a table without redaction_status
        edit_csv(d, "data/qc_results.csv", lambda h, b: [h.append("result_comment")] +
                 [r.append("Peak shape acceptable after column flush" if i == 0 else "") for i, r in enumerate(b)])
        schema(d, "qc_results")["fields"].append({"name": "result_comment", "type": "string",
                                                  "description": "Free comment on the result", "lusmid:origin": "raw"})
    fails(gmp(tmp_path, comment), "P2-TXT-01", "free-text field 'result_comment' has no per-record redaction_status")

    def opted_out(d):
        comment(d)
        field(d, "qc_results", "result_comment")["lusmid:freeText"] = False
    passes(gmp(tmp_path / "b", opted_out), "P2-TXT-01")

    def declared(d):
        field(d, "qc_results", "raw_data_ref")["lusmid:freeText"] = True
    fails(gmp(tmp_path / "c", declared), "P2-TXT-01", "free-text field 'raw_data_ref'")

    def none_left(d):
        field(d, "deviations", "description")["lusmid:freeText"] = False
    c = gmp(tmp_path / "d", none_left)
    assert c["P2-TXT-01"]["status"] == "pass" and "nothing to check" in c["P2-TXT-01"]["reason"]


# ---- P2-REL-01 ------------------------------------------------------------------------------------------------

def test_rel01_pre_release_run(tmp_path):
    c = run(make_gmp(tmp_path / "g"))
    assert c["P2-REL-01"]["status"] == "not-run" and c["P2-REL-01"]["reason"].startswith("pre-release")


def test_rel01_without_qms_index_blocks(tmp_path):
    c = run(make_gmp(tmp_path / "g"), qms=False, verify_release=True)
    r = c["P2-REL-01"]
    assert r["status"] == "not-run" and not r["reason"].startswith("pre-release") and "QMS index" in r["reason"]


def test_rel01_release_ref_missing(tmp_path):
    c = run(make_gmp(tmp_path / "g", release=False), verify_release=True)
    fails(c, "P2-REL-01", "release_ref.json not found: the QA release record must be recorded there (R6-14 b)")


def _edit_release(fn):
    def after(b):
        p = os.path.join(b.root, "release_ref.json")
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        fn(data, b)
        with open(p, "wb") as f:
            f.write(json_bytes(data))
    return after


@pytest.mark.parametrize("fn,rule", [
    (lambda d, b: d["pointer"].__setitem__("bound_sha256", "0" * 64),
     "bound_sha256 does not equal lusmid.package_hash (R6-14 b"),
    (lambda d, b: d.__setitem__("report_sha256", "a" * 64),
     "report_sha256 does not match the pre-release conformance_report.json"),
    (lambda d, b: d["pointer"].__setitem__("kind", "approval"), "not package_release (R6-14 b)"),
    (lambda d, b: d["pointer"].__setitem__("document_id", "REL-PKG-2026-0099"), "release pointer does not resolve"),
])
def test_rel01_release_record(tmp_path, fn, rule):
    c = run(make_gmp(tmp_path / "g", after=_edit_release(fn)), verify_release=True)
    fails(c, "P2-REL-01", rule)


def test_rel01_qms_record_cites_the_report(tmp_path):
    def after(b):
        rows = b.draft.qms
        rel = next(r for r in rows if r["ref_id"] == "ref-release-01")
        rel["bound_sha256"] = rel["bound_sha256"].split(";")[0]
        write_qms(b.qms_index, rows)
    c = run(make_gmp(tmp_path / "g", after=after), verify_release=True)
    fails(c, "P2-REL-01", "the QMS release record does not cite the content hash of the pre-release report")


def test_rel01_report_file_changed(tmp_path):
    """Owner decision 3 (M3): the release binds the report's content, so a layout-only change (a trailing newline)
    still matches; a plain file sha256, when release_ref.json also cites one, must match the file."""
    def after(b):
        with open(os.path.join(b.root, "conformance_report.json"), "ab") as f:
            f.write(b"\n")
    c = run(make_gmp(tmp_path / "g", after=after), verify_release=True)
    assert c["P2-REL-01"]["status"] == "pass", c["P2-REL-01"]

    def plain(b):
        p = os.path.join(b.root, "conformance_report.json")
        with open(p, "rb") as f:
            file_sha = hashlib.sha256(f.read()).hexdigest()
        rp = os.path.join(b.root, "release_ref.json")
        with open(rp, encoding="utf-8") as f:
            rel = json.load(f)
        rel["report_sha256"] = file_sha
        with open(rp, "wb") as f:
            f.write(json_bytes(rel))
        with open(p, "ab") as f:
            f.write(b"\n")
    c = run(make_gmp(tmp_path / "h", after=plain), verify_release=True)
    fails(c, "P2-REL-01", "does not match the pre-release conformance_report.json")


def test_rel01_qms_status_withdrawn(tmp_path):
    def after(b):
        rows = b.draft.qms
        next(r for r in rows if r["ref_id"] == "ref-release-01")["status"] = "withdrawn"
        write_qms(b.qms_index, rows)
    fails(run(make_gmp(tmp_path / "g", after=after), verify_release=True), "P2-REL-01", "QMS record status")

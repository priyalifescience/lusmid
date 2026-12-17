"""P46: module C checks P3C-CHG-01 (change triggers, R6-49, R6-19), P3C-RET-01 (retention of test evidence, R6-15)
and P3C-SUP-01 (supplier evidence, R6-50). Decisions: build/spec_issues_P46.md.

FICTIONAL data only: every package set is built by tests/helpers_l3c.py (+ helpers_l3c_p46.py). The good sets are
module-scoped and validated in full once; failure variants are made with mutate_dev / mutate_test and checked by
running the one check (registry.run_check) with the options a 3+C custody run uses, for speed.
"""
import csv
import json
import os

import pytest

from helpers_l2 import csv_bytes
from helpers_l3c import make_set
from helpers_l3c_p46 import MODEL_REF, PHYS_STORE_REF
from lusmid import level3c
from lusmid.cli import _load_checks
from lusmid.package import load
from lusmid.registry import REGISTRY, run_check

CHG, RET, SUP = "P3C-CHG-01", "P3C-RET-01", "P3C-SUP-01"
CT, RETENTION, CUSTODY, SUPPLIER = (level3c.CHANGE_TRIGGERS, level3c.RETENTION, level3c.CUSTODY,
                                    level3c.SUPPLIER_EVIDENCE)
IU = "evidence/intended_use.json"
SPLITS = "evidence/splits.csv"
DEFAULT = object()


# ---- helpers -----------------------------------------------------------------------------------------------------

class Opts:
    def __init__(self, qms_index, custody_env):
        self.level, self.level_claimed = 3, "3+C"
        self.qms_index, self.custody_env = qms_index, custody_env


def run(b, cid, custody=True, qms=DEFAULT):
    """CheckResult of one P3C check on the development package, as in a 3+C (custody) run."""
    _load_checks()
    opts = Opts(b.qms_index if qms is DEFAULT else qms, os.path.abspath(b.test_root) if custody else None)
    return run_check(REGISTRY[cid], load(b.dev_root), opts)


def msgs(res, sev=None):
    return [f.message for f in res.findings if sev is None or f.severity == sev]


def assert_fails(res, *parts):
    assert res.status == "fail", (res.status, msgs(res))
    text = " | ".join(msgs(res, "E"))
    for p in parts:
        assert p in text, (p, text)


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def read(root, rel):
    with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as f:
        return json.load(f)


def qms_variant(b, tmp_path, drop=(), edit=None):
    """A copy of the set's QMS index without the rows `drop`; edit(row) may change a row."""
    with open(b.qms_index, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        header, rows = r.fieldnames, list(r)
    rows = [row for row in rows if row["ref_id"] not in drop]
    for row in rows:
        if edit:
            edit(row)
    path = os.path.join(tmp_path, "qms_variant.csv")
    with open(path, "wb") as f:
        f.write(csv_bytes(header, [[row[h] for h in header] for row in rows]))
    return path


def variant(tmp_path, supplier=False, mutate_dev=None, mutate_test=None):
    return make_set(tmp_path / "set", supplier=supplier, mutate_dev=mutate_dev, mutate_test=mutate_test)


def edit_doc(rel, fn):
    """A mutate_dev hook that edits a development-package JSON document (module C draft or file on disk)."""
    def m(s):
        doc = s.dev.docs[rel] if rel in s.dev.docs else read(s.dev.root, rel)
        fn(doc)
        s.dev.docs[rel] = doc
    return m


def drop_dev(rel):
    def m(s):
        s.dev.docs.pop(rel, None)
        s.dev.resources[:] = [r for r in s.dev.resources if r.get("path") != rel]
        if os.path.isfile(os.path.join(s.dev.root, *rel.split("/"))):
            s.dev.remove.append(rel)
    return m


def physical_ids(member, split=None):
    """Fill physical_object_id ('PO-<record id>') in a member's splits.csv, for one split or all rows."""
    with open(os.path.join(member.root, "evidence", "splits.csv"), encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        header = next(r)
        body = list(r)
    i, j = header.index("physical_object_id"), header.index("split")
    for row in body:
        if split is None or row[j] == split:
            row[i] = f"PO-{row[0]}"
    member.files[SPLITS] = csv_bytes(header, body)
    return [row[i] for row in body if row[i]]


def sealed_retention(s, sets):
    """Give the sealed test package a retention.json with an ai_test_evidence entry holding `sets`."""
    s.test.docs[RETENTION] = {"$schema": "https://w3id.org/lusmid/schemas/0.1/retention.schema.json", "entries": [{
        "retention_class": "ai_test_evidence", "product_type": "other", "basis": "LUSMID proposal (fictional)",
        "retain_until": "2036-12-31", "read_only": True, "location_class": "validated_custody_repository",
        "last_restore_test": "2026-11-30", "restore_test_interval_days": 365, "physical_test_object_sets": sets}]}
    s.test.resources.append({"name": "retention", "path": RETENTION, "lusmid:role": "evidence",
                             "mediatype": "application/json", "description": "Retention (R6-15; fictional)"})


# ---- good sets -----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def good(tmp_path_factory):
    return make_set(tmp_path_factory.mktemp("p46") / "set")


@pytest.fixture(scope="module")
def good_sup(tmp_path_factory):
    return make_set(tmp_path_factory.mktemp("p46s") / "set", supplier=True)


@pytest.fixture(scope="module")
def custody_run(good):
    return good.validate()


def test_good_set_passes_in_the_custody_run(custody_run):
    by = by_id(custody_run[0])
    for cid in (CHG, RET):
        assert by[cid]["status"] == "pass" and "findings" not in by[cid], by[cid]
    # in-house model: SUP-01 is out of scope (scoping, R6-50), never blocking
    assert by[SUP]["status"] == "not-run" and "R6-50" in by[SUP]["reason"]


def test_supplier_set_passes_sup01(good_sup):
    rep, _ = good_sup.validate()
    by = by_id(rep)
    for cid in (CHG, RET, SUP):
        assert by[cid]["status"] == "pass" and "findings" not in by[cid], by[cid]


def test_claim_3_does_not_run_module_c(good):
    rep, _ = good.validate(custody=False, level="3")
    by = by_id(rep)
    for cid in (CHG, RET, SUP):
        assert by[cid]["status"] == "not-run" and "outside claimed level 3" in by[cid]["reason"]


def test_without_custody_chg_and_ret_pass(good):
    """CHG-01 and RET-01 are decided from the development package. No physical object is used and no set is
    declared, so RET-01 has nothing left for the custody run and does not warn (P48-6, P49-B11)."""
    rep, _ = good.validate(custody=False)
    by = by_id(rep)
    assert by[CHG]["status"] == "pass"
    ret = by[RET]
    assert ret["status"] == "pass" and "findings" not in ret, ret


# ---- P3C-CHG-01 ----------------------------------------------------------------------------------------------------

def test_chg_format_only_without_qms_index(good):
    res = run(good, CHG, qms=None)
    assert res.status == "warn" and msgs(res, "E") == []
    w = " ".join(msgs(res, "W"))
    assert "format only" in w and "ref-retest-sop-01" in w and MODEL_REF in w and "R6-49" in w


def test_chg_file_missing(tmp_path):
    assert_fails(run(variant(tmp_path, mutate_dev=drop_dev(CT)), CHG), "change_triggers.json not found", "R6-49")


def test_chg_no_trigger(tmp_path):
    b = variant(tmp_path, mutate_dev=edit_doc(CT, lambda d: d.update(triggers=[])))
    assert_fails(run(b, CHG), "lists no trigger", "R6-49")


def test_chg_procedure_not_listed(tmp_path):
    def m(d):
        d["triggers"][0]["procedure_ref"] = "ref-no-such-sop"
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG),
                 "'ref-no-such-sop'", "not listed in evidence/refs.json", "R6-49")


def test_chg_procedure_wrong_kind(tmp_path):
    def m(d):
        d["triggers"][2]["procedure_ref"] = "ref-baseline-01"  # a validation report, not the retest SOP
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG), "trg-03", "expected sop")


def test_chg_procedure_unresolved_in_qms(good, tmp_path):
    res = run(good, CHG, qms=qms_variant(good, tmp_path, drop={"ref-retest-sop-01"}))
    assert_fails(res, "'ref-retest-sop-01'", "does not resolve", "not in the QMS index")
    assert len(msgs(res, "E")) == 1  # six triggers share the SOP: reported once


def test_chg_preprocessing_hash_differs(tmp_path):
    def m(d):
        d["configuration_hashes"]["preprocessing"]["sha256"] = "0" * 64
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG),
                 "configuration_hashes.preprocessing", "changed since the configuration hash was recorded")


@pytest.mark.parametrize("path,why", [("evidence/no_such_file.json", "is not a file of the package"),
                                      ("../full/evidence/split.json", "is not a path inside the package")])
def test_chg_dataset_path_not_in_package(tmp_path, path, why):
    def m(d):
        d["configuration_hashes"]["dataset"]["path"] = path
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG), "configuration_hashes.dataset", why)


def test_chg_model_not_bound(tmp_path):
    def m(d):
        d["configuration_hashes"]["model"]["model_version"] = "2.0.0"
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG),
                 "FX-DISS-RISK 2.0.0", "binds no such model", "R6-37")


def test_chg_model_hash_without_pointer_warns(tmp_path):
    """P46-2: no pointer carries the model sha256: not checkable offline, a W, never a silent pass."""
    def m(d):
        d["configuration_hashes"]["model"]["sha256"] = "a" * 64
    res = run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG)
    assert res.status == "warn" and msgs(res, "E") == []
    assert "cannot be compared offline" in msgs(res, "W")[0]


def test_chg_model_pointer_mismatch(good, tmp_path):
    def edit(row):
        if row["ref_id"] == MODEL_REF:
            row["sha256"] = "b" * 64
    assert_fails(run(good, CHG, qms=qms_variant(good, tmp_path, edit=edit)),
                 "model artefact pointer", "does not match its QMS record")


def test_chg_missing_category_warns(tmp_path):
    def m(d):
        d["triggers"] = [t for t in d["triggers"] if t["category"] not in ("equipment", "labelling_procedure")]
    res = run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG)
    assert res.status == "warn" and msgs(res, "E") == []
    w = msgs(res, "W")
    assert len(w) == 2 and any("equipment or physical_input" in x for x in w) \
        and any("labelling_procedure" in x for x in w)


def test_chg_physical_input_covers_the_equipment_item(tmp_path):
    def m(d):
        for t in d["triggers"]:
            if t["category"] == "equipment":
                t.update(category="physical_input", subject="fictional camera lighting set-up")
    assert run(variant(tmp_path, mutate_dev=edit_doc(CT, m)), CHG).status == "pass"


# ---- P3C-RET-01 ----------------------------------------------------------------------------------------------------

def test_ret_no_ai_test_evidence_entry(tmp_path):
    def m(d):
        d["entries"][0]["retention_class"] = "process_validation_raw"
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(RETENTION, m)), RET),
                 "no entry of retention_class ai_test_evidence")


def test_ret_schema_problem(tmp_path):
    def m(d):
        del d["entries"][0]["location_class"]
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(RETENTION, m)), RET), "location_class", "R6-15")


def test_ret_read_only_false(tmp_path):
    def m(d):
        d["entries"][0]["read_only"] = False
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(RETENTION, m)), RET), "read_only is False")


def test_ret_interval_missing(tmp_path):
    def m(d):
        del d["entries"][0]["restore_test_interval_days"]
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(RETENTION, m)), RET),
                 "restore_test_interval_days is missing")


def test_ret_restore_test_overdue(tmp_path):
    def m(d):
        d["entries"][0].update(last_restore_test="2026-06-30", restore_test_interval_days=90)
    assert_fails(run(variant(tmp_path, mutate_dev=edit_doc(RETENTION, m)), RET),
                 "due by 2026-09-28", "created on 2026-12-08", "overdue")


def test_ret_restore_test_after_reference_date_warns(tmp_path):
    def m(d):
        d["entries"][0]["last_restore_test"] = "2026-12-20"
    res = run(variant(tmp_path, mutate_dev=edit_doc(RETENTION, m)), RET)
    assert res.status == "warn" and "later than the package's creation date 2026-12-08" in msgs(res, "W")[0]


def test_ret_reference_date_unreadable(good):
    pkg = load(good.dev_root)
    pkg.descriptor["lusmid"]["created_at"] = "2026-12-08"  # no time and offset
    _load_checks()
    res = run_check(REGISTRY[RET], pkg, Opts(good.qms_index, os.path.abspath(good.test_root)))
    assert_fails(res, "lusmid.created_at", "reference date")


def test_ret_custody_missing(tmp_path):
    assert_fails(run(variant(tmp_path, mutate_dev=drop_dev(CUSTODY)), RET), "custody.json not found")


def test_ret_custody_pointer_without_retain_until(tmp_path):
    def m(d):
        del d["acl"]["retain_until"]
        d["change_log"]["retain_until"] = "2030-01-01"
    res = run(variant(tmp_path, mutate_dev=edit_doc(CUSTODY, m)), RET)
    assert_fails(res, "custody acl pointer ref-custody-acl-01: retain_until is missing",
                 "custody change_log pointer", "earlier than the test evidence's retain_until 2036-12-31")


def test_ret_physical_sets_checked_in_custody_run(tmp_path):
    def mt(s):
        ids = physical_ids(s.test, "test")
        sealed_retention(s, [{"location_ref": PHYS_STORE_REF, "ids": ids, "retain_until": "2036-12-31"}])
    res = run(variant(tmp_path, mutate_test=mt), RET)
    assert res.status == "pass", msgs(res)


def test_ret_physical_sets_missing(tmp_path):
    def mt(s):
        physical_ids(s.test, "test")
    res = run(variant(tmp_path, mutate_test=mt), RET)
    assert_fails(res, "sealed test package", "16 physical test objects", "no ai_test_evidence entry")
    assert "PO-" not in " ".join(msgs(res))  # test IDs never reach the development package's report


def test_ret_physical_set_incomplete_and_short(tmp_path):
    def mt(s):
        ids = physical_ids(s.test, "test")
        sealed_retention(s, [{"location_ref": PHYS_STORE_REF, "ids": ids[:10], "retain_until": "2030-01-01"},
                             {"location_ref": "ref-no-such-store", "ids": [], "retain_until": "2036-12-31"}])
    res = run(variant(tmp_path, mutate_test=mt), RET)
    assert_fails(res, "6 of the 16 physical test objects", "earlier than the entry's retain_until",
                 "lists no IDs", "'ref-no-such-store'")
    assert "PO-" not in " ".join(msgs(res))


def test_ret_physical_ids_without_custody_not_run(tmp_path):
    def md(s):
        physical_ids(s.dev)
    res = run(variant(tmp_path, mutate_dev=md), RET, custody=False)
    assert res.status == "not-run" and "R15-05" in res.reason and "physical_object_id" in res.reason


def test_ret_error_without_custody_is_reported_not_hidden(tmp_path):
    def md(s):
        physical_ids(s.dev)
        doc = s.dev.docs[RETENTION]
        doc["entries"][0]["read_only"] = False
    assert_fails(run(variant(tmp_path, mutate_dev=md), RET, custody=False), "read_only is False")


# ---- P3C-SUP-01 ----------------------------------------------------------------------------------------------------

def test_sup_file_missing(tmp_path):
    res = run(variant(tmp_path, supplier=True, mutate_dev=drop_dev(SUPPLIER)), SUP)
    assert_fails(res, "supplier_evidence.json not found", "regulated_user false", "R6-50")


def test_sup_required_when_supplier_not_declared(tmp_path):
    def m(s):
        iu = read(s.dev.root, IU)
        iu.pop("model_supplier")
        s.dev.docs[IU] = iu
    assert_fails(run(variant(tmp_path, mutate_dev=m), SUP), "supplier_evidence.json not found",
                 "does not declare model_supplier.regulated_user")


def test_sup_incomplete(tmp_path):
    b = variant(tmp_path, supplier=True, mutate_dev=edit_doc(SUPPLIER, lambda d: d.pop("data_exit_strategy_ref")))
    assert_fails(run(b, SUP), "data_exit_strategy_ref", "R6-50")


def test_sup_pointer_not_listed(tmp_path):
    def m(d):
        d["test_documentation_ref"] = "ref-no-such-doc"
    assert_fails(run(variant(tmp_path, supplier=True, mutate_dev=edit_doc(SUPPLIER, m)), SUP),
                 "test_documentation_ref 'ref-no-such-doc'", "not listed")


def test_sup_pointer_unresolved(good_sup, tmp_path):
    res = run(good_sup, SUP, qms=qms_variant(good_sup, tmp_path, drop={"ref-sup-exit-01"}))
    assert_fails(res, "data_exit_strategy_ref 'ref-sup-exit-01'", "does not resolve")


def test_sup_format_only_without_qms_index(good_sup):
    res = run(good_sup, SUP, qms=None)
    assert res.status == "warn" and msgs(res, "E") == []
    w = msgs(res, "W")[0]
    assert "format only" in w and "ref-sup-train-doc-01" in w and "R6-50" in w


@pytest.mark.parametrize("value,part", [("2026-12-09", "after the package's creation date 2026-12-08"),
                                        ("2026-02-30", "not a real date")])
def test_sup_review_date(tmp_path, value, part):
    def m(d):
        d["review_date"] = value
    assert_fails(run(variant(tmp_path, supplier=True, mutate_dev=edit_doc(SUPPLIER, m)), SUP), "review_date", part)


def test_sup_supplier_name_differs_warns(tmp_path):
    def m(d):
        d["supplier"] = "Another fictional supplier"
    res = run(variant(tmp_path, supplier=True, mutate_dev=edit_doc(SUPPLIER, m)), SUP)
    assert res.status == "warn" and "names the supplier" in msgs(res, "W")[0]

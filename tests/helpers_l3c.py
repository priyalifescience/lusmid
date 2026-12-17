"""Good module C package set (Stage 4, P42). FICTIONAL data only: no real company, site, person, product or model.

  make_set(folder, criticality="critical", supplier=False, mutate=None, mutate_dev=None, mutate_test=None,
           after=None) -> SetBuilt

The fictional critical use (BUILD_PLAN_STAGE4 decision 1): the fictional dissolution-risk model FX-DISS-RISK 1.0.0
decides which low-risk fictional tablet batches may skip the dissolution test (direct impact on product quality:
critical). Human in the loop is not declared. In-house model (intended_use model_supplier.regulated_user true);
supplier=True declares a fictional outside supplier and adds evidence/supplier_evidence.json.

How the set is made (build/STAGE4_DESIGN.md section 8):
  1. the make_l3 package (research, criticality as given, hitl False) gets the critical use, model_supplier and the
     module C pointers, then `lusmid seal` splits it into <folder>/dev (development) and <folder>/test (sealed);
  2. module C files are added: to the sealed test package the test-run outputs evidence/test_usage_log.csv and
     evidence/predictions.parquet (left out of the sealed hash); to the development package custody.json (ID lists
     bound by access_log pointers with sha256), test_plan_ref.json (bound to the sealed hash, one acceptance
     criterion per subgroup, a baseline), change_triggers.json (configuration hashes matching the files),
     retention.json (class ai_test_evidence), a copy of test_usage_log.csv and, with supplier=True,
     supplier_evidence.json; both members are rebuilt with lusmid.build;
  3. a QMS index <folder>/set_qms_index.csv (+ .meta.json) lists every pointer and binds the decision files
     (intended_use.json, labels.json, custody.json, test_plan_ref.json) to their masters.

Hooks:
  mutate(d)       the full make_l3 draft (helpers_l3 Draft) before sealing (no stage cache then)
  mutate_dev(s)   / mutate_test(s): the SetDraft before the module C files are written: s.dev / s.test are Member
                  objects (files {rel: bytes}, docs {rel: JSON}, resources [resource dicts added when their path is
                  not listed], remove [paths deleted and unlisted], desc = the member's descriptor dict); s.qms
                  (empty = computed from the written files), s.meta, s.notes
  after(b)        after build and QMS files are written
Extension modules (no need to edit this file): tests/helpers_l3c_p44.py, _p45.py, _p46.py may define
  extend_full(d)  run on the full make_l3 draft before `mutate` (part of the cached stage, keep it additive)
  extend_l3c(s)   run on the SetDraft before mutate_dev / mutate_test

Timeline (2026, UTC, adds to helpers_l3): 10-11 normalisation = seal activity time; 10-14 supplier review;
10-15 test plan approved (binds the sealed hash); 10-16 custody attestation; 10-20 acceptance test (usage log and
test_events.csv); 11-30 restore test.
"""
import copy
import io
import json
import os
import shutil
import tempfile

from helpers_l2 import S, csv_bytes, json_bytes, qms_row, sha, write_qms
from helpers_l3 import (COMMIT, DATASET_VERSION, ENGINEER, MODEL_ID, MODEL_VERSION, QMS_SYSTEM, RETRIEVED, TABLE,
                        make_l3)
from lusmid import level3c
from lusmid.build import build, write_descriptor
from lusmid.package import load
from lusmid.seal import seal_set

L3C_EXT_PARTS = ("p44", "p45", "p46")
TESTER = "U-7TC41K"        # fictional test operator in the custody repository
QA_CUSTODY = "U-9QA52R"    # fictional QA person: attests no copies, has test access
DATA_SCIENTIST = "U-2DS63M"  # fictional model developer (training and tuning)
TEST_ACCESS_IDS = [TESTER, QA_CUSTODY]
DEV_IDS = [ENGINEER, DATA_SCIENTIST]
SUPPLIER_NAME = "FX Model Works (fictional supplier)"
PLAN_APPROVED = "2026-10-15T09:00:00+00:00"
FIRST_USE = "2026-10-20T10:00:00+00:00"
RETAIN_UNTIL = "2036-12-31"
THRESHOLD = 0.5
USAGE_HEADER = ["used_at", "purpose", "model_id", "model_version", "user_id", "run_ref", "outcome", "deviation_ref"]
CRITICAL_USE = {
    "context_of_use": "Decide which fictional low-risk tablet batches may skip the dissolution test (fictional use)",
    "question_of_interest": "Is a fictional batch low enough in dissolution risk to skip the dissolution test?",
    "decision_supported": "Skip or run the dissolution test for a fictional batch; the model's decision is applied "
                          "without a person reviewing each batch (direct impact on product quality: critical)",
}


def _ptr(rid, kind, doc, **kw):
    p = {"ref_id": rid, "kind": kind, "system": QMS_SYSTEM, "document_id": doc, "version": "1",
         "retrieved_at": RETRIEVED, "attested_by": ENGINEER}
    p.update(kw)
    return p


def module_c_refs(supplier):
    """The module C pointers (fictional), added to evidence/refs.json of the full package before sealing."""
    refs = [
        _ptr("ref-custody-acl-01", "access_control_list", "FX-CUST-ACL-01"),  # CODE01-B CC-26
        _ptr("ref-custody-access-log-01", "access_log", "FX-CUST-ACCESS-LOG"),
        _ptr("ref-custody-change-log-01", "audit_trail_export", "FX-CUST-CHANGE-LOG"),
        _ptr("ref-access-test-ids-01", "access_log", "FX-CUST-ACCESS-EXPORT-TEST",
             sha256=level3c.id_list_sha256(TEST_ACCESS_IDS)),
        _ptr("ref-access-dev-ids-01", "access_log", "FX-DEV-ACCESS-EXPORT",
             sha256=level3c.id_list_sha256(DEV_IDS)),
        _ptr("ref-custody-master-01", "approval", "FX-CUST-ATTEST-0002", approved_at="2026-10-16T09:00:00+00:00",
             sha256=sha(b"fictional custody attestation FX-CUST-ATTEST-0002 v1")),
        _ptr("ref-test-plan-01", "test_plan", "FX-TP-DISS-0001", approved_at=PLAN_APPROVED,
             sha256=sha(b"fictional test plan FX-TP-DISS-0001 v1")),
        _ptr("ref-accept-product-01", "approval", "FX-AC-PRODUCT-01", approved_at="2026-10-14T15:00:00+00:00",
             sha256=sha(b"fictional acceptance criteria per product FX-AC-PRODUCT-01")),
        _ptr("ref-accept-line-01", "approval", "FX-AC-LINE-01", approved_at="2026-10-14T15:00:00+00:00",
             sha256=sha(b"fictional acceptance criteria per line FX-AC-LINE-01")),
        _ptr("ref-baseline-01", "validation_report", "FX-BASELINE-MANUAL-01"),
        _ptr("ref-attribution-01", "verification_record", "FX-SHAP-REPORT-01"),
        _ptr("ref-retest-sop-01", "sop", "FX-SOP-RETEST-01"),
    ]
    if supplier:
        refs += [
            _ptr("ref-sup-train-doc-01", "verification_record", "FX-SUP-TRAIN-DOC"),
            _ptr("ref-sup-tune-doc-01", "verification_record", "FX-SUP-TUNE-DOC"),
            _ptr("ref-sup-test-doc-01", "verification_record", "FX-SUP-TEST-DOC"),
            _ptr("ref-sup-access-terms-01", "approval", "FX-SUP-CONTRACT-ACCESS", approved_at="2026-09-01T09:00:00+00:00",
                 sha256=sha(b"fictional supplier contract evidence-access terms")),
            _ptr("ref-sup-exit-01", "approval", "FX-SUP-CONTRACT-EXIT", approved_at="2026-09-01T09:00:00+00:00",
                 sha256=sha(b"fictional supplier contract data exit strategy")),
        ]
    return refs


class Member:
    """One member's additions before writing: files {rel: bytes}, docs {rel: JSON}, resources [dicts] (listed when
    their path is not yet in the descriptor), remove [paths deleted and unlisted], desc (the member's descriptor)."""

    def __init__(self, root):
        self.root = root
        with open(os.path.join(root, "datapackage.json"), encoding="utf-8") as f:
            self.desc = json.load(f)
        self.files, self.docs, self.resources, self.remove = {}, {}, [], []

    def file_sha(self, rel):
        """sha256 of a file as it will be written (draft bytes or docs first, else the sealed file on disk)."""
        if rel in self.files:
            return sha(self.files[rel])
        if rel in self.docs:
            return sha(json_bytes(self.docs[rel]))
        with open(os.path.join(self.root, *rel.split("/")), "rb") as f:
            return sha(f.read())


class SetDraft:
    def __init__(self, dev_root, test_root):
        self.dev, self.test = Member(dev_root), Member(test_root)
        self.qms, self.meta, self.notes = [], None, {}


class SetBuilt:
    """dev_root, test_root, qms_index (path), meta_path, full_root, sealed_hash, draft (the SetDraft)."""

    def __init__(self, dev_root, test_root, qms_index, meta_path, full_root, sealed_hash, draft):
        self.dev_root, self.test_root, self.qms_index, self.meta_path = dev_root, test_root, qms_index, meta_path
        self.full_root, self.sealed_hash, self.draft = full_root, sealed_hash, draft

    def validate(self, custody=True, **kw):
        """lusmid validate on the development package (claim 3+C from the package), with --custody-env when
        `custody`, and this set's QMS index. Returns (report, exit code)."""
        from lusmid.cli import validate
        kw.setdefault("quiet", True)
        kw.setdefault("qms_index", self.qms_index)
        return validate(self.dev_root, custody_env=(self.test_root if custody else None), **kw)


def _ext(name):
    import importlib
    out = []
    for part in L3C_EXT_PARTS:
        try:
            mod = importlib.import_module(f"helpers_l3c_{part}")
        except ModuleNotFoundError as e:
            if e.name != f"helpers_l3c_{part}":
                raise
            continue
        fn = getattr(mod, name, None)
        if fn:
            out.append(fn)
    return out


def _full_mutation(supplier, user_mutate):
    def m(d):
        iu = d.docs["evidence/intended_use.json"]
        iu.update(CRITICAL_USE)
        iu["model_supplier"] = ({"regulated_user": False, "supplier": SUPPLIER_NAME} if supplier
                                else {"regulated_user": True})
        d.docs["evidence/refs.json"]["refs"].extend(module_c_refs(supplier))
        for fn in _ext("extend_full"):
            fn(d)
        if user_mutate:
            user_mutate(d)
    return m


# ---- module C files ------------------------------------------------------------------------------------------

def _usage_csv(rows):
    return csv_bytes(USAGE_HEADER, [[r.get(h, "") for h in USAGE_HEADER] for r in rows])


def prediction_rows(test_rows):
    """One fictional prediction per test record: risk score from API moisture and hardness, decision against the
    threshold; low confidence -> undecided (R6-47)."""
    out = []
    for r in test_rows:
        score = round(min(0.99, max(0.01, (r["api_moisture"] - 1.2) / 1.6 + (r["tablet_hardness"] - 95.0) / 60.0)), 4)
        conf = round(0.5 + abs(score - THRESHOLD), 4)
        decision = ("undecided" if conf < 0.55 else
                    ("run_dissolution_test" if score >= THRESHOLD else "skip_dissolution_test"))
        out.append({"record_id": r["batch_id"], "model_id": MODEL_ID, "model_version": MODEL_VERSION,
                    "prediction": score,
                    "confidence": conf, "threshold": THRESHOLD, "decision": decision,
                    "attribution_ref": "ref-attribution-01"})
    return out


PRED_COLUMNS = ["record_id", "model_id", "model_version", "prediction", "confidence", "threshold", "decision",
                "attribution_ref"]


def predictions_parquet(rows, columns=None):
    import pyarrow as pa
    import pyarrow.parquet as pq
    cols = columns or PRED_COLUMNS
    extra = [c for r in rows for c in r if c not in cols]
    cols = cols + sorted(set(extra), key=extra.index)
    types = {"prediction": pa.float64(), "confidence": pa.float64(), "threshold": pa.float64()}
    t = pa.table({c: pa.array([r.get(c) for r in rows], type=types.get(c, pa.string())) for c in cols})
    buf = io.BytesIO()
    pq.write_table(t, buf, compression="NONE")
    return buf.getvalue()


def _evidence(name, path, desc, mediatype="application/json"):
    return {"name": name, "path": path, "lusmid:role": "evidence", "mediatype": mediatype, "description": desc}


def _module_c(s, supplier):
    n = s.notes
    usage = [{"used_at": FIRST_USE, "purpose": "acceptance_test", "model_id": MODEL_ID, "model_version": MODEL_VERSION,
              "user_id": TESTER, "run_ref": "FX-RUN-AT-0001", "outcome": "pass", "deviation_ref": ""}]
    n["usage_rows"] = usage
    preds = prediction_rows([r for r in n["rows"] if r["split"] == "test"])
    n["prediction_rows"] = preds
    # sealed test package: test-run outputs (left out of the sealed hash)
    s.test.files[level3c.TEST_USAGE_LOG] = _usage_csv(usage)
    s.test.files[level3c.PREDICTIONS] = predictions_parquet(preds)
    s.test.resources += [
        _evidence("test_usage_log", level3c.TEST_USAGE_LOG, "Test-split usage log exported from the controlled "
                  "repository (R6-45; fictional)", "text/csv"),
        _evidence("predictions", level3c.PREDICTIONS, "Predictions on every test record (R6-47; fictional)",
                  "application/vnd.apache.parquet")]
    # development package: the set's module C evidence
    s.dev.files[level3c.TEST_USAGE_LOG] = _usage_csv(usage)
    s.dev.docs[level3c.CUSTODY] = {
        "$schema": S + "custody.schema.json",
        "repository_location_class": "validated_custody_repository",
        "acl": {"ref_id": "ref-custody-acl-01", "retain_until": RETAIN_UNTIL},
        "access_log": {"ref_id": "ref-custody-access-log-01", "retain_until": RETAIN_UNTIL},
        "change_log": {"ref_id": "ref-custody-change-log-01", "retain_until": RETAIN_UNTIL},
        "no_copies_attestation": {"attested_by": QA_CUSTODY, "attested_at": "2026-10-16T09:00:00+00:00",
                                  "statement": "No copy of the fictional test data exists outside the repository"},
        "test_access_ids": {"ids": list(TEST_ACCESS_IDS), "export_ref": "ref-access-test-ids-01"},
        "development_ids": {"ids": list(DEV_IDS), "export_ref": "ref-access-dev-ids-01"},
        "overlaps": [],
        "master": {"ref_id": "ref-custody-master-01"}}
    s.dev.docs[level3c.TEST_PLAN_REF] = {
        "$schema": S + "test_plan_ref.schema.json",
        "test_plan_ref": "ref-test-plan-01", "approved_at": PLAN_APPROVED,
        "sealed_test_package_hash": n["sealed_hash"],
        "models_under_test": [{"model_id": MODEL_ID, "model_version": MODEL_VERSION}],  # CODE01-B CC-25
        "metrics": [{"name": "sensitivity", "definition": "share of at-risk batches whose dissolution test is run"},
                    {"name": "skip_rate", "definition": "share of batches whose dissolution test is skipped"}],
        "calculation_method": "Confusion matrix of the decision against the verified label diss_at_risk, per subgroup "
                              "value; undecided counts as run (fictional)",
        "acceptance_criteria": [{"subgroup": "product", "criterion_ref": "ref-accept-product-01"},
                                {"subgroup": "line", "criterion_ref": "ref-accept-line-01"}],
        "baseline": {"performance": "Fictional current process: every batch is tested (sensitivity 1.0, skip rate 0)",
                     "data_ref": "ref-baseline-01"},
        "master": {"ref_id": "ref-test-plan-01"}}
    s.dev.docs[level3c.CHANGE_TRIGGERS] = {
        "$schema": S + "change_triggers.schema.json",
        "triggers": [
            {"id": "trg-01", "category": "source_system", "subject": "fictional batch simulator FX-SIM 3",
             "procedure_ref": "ref-retest-sop-01"},
            {"id": "trg-02", "category": "input_source", "subject": f"table {TABLE}", "procedure_ref": "ref-retest-sop-01"},
            {"id": "trg-03", "category": "equipment", "subject": "fictional hardness tester HT-2",
             "procedure_ref": "ref-retest-sop-01"},
            {"id": "trg-04", "category": "preprocessing_code", "subject": f"commit {COMMIT[:12]}",
             "procedure_ref": "ref-retest-sop-01"},
            {"id": "trg-05", "category": "labelling_procedure", "subject": "FX-SOP-LAB-01",
             "procedure_ref": "ref-retest-sop-01"},
            {"id": "trg-06", "category": "dataset_version", "subject": DATASET_VERSION,
             "procedure_ref": "ref-retest-sop-01"}],
        "configuration_hashes": {
            "model": {"model_id": MODEL_ID, "model_version": MODEL_VERSION,
                      "sha256": sha(b"fictional model artefact FX-DISS-RISK 1.0.0")},
            "preprocessing": {"path": "evidence/preprocessing.json",
                              "sha256": s.dev.file_sha("evidence/preprocessing.json")},
            "dataset": {"path": "evidence/split.json", "sha256": s.dev.file_sha("evidence/split.json")}}}
    s.dev.docs[level3c.RETENTION] = {
        "$schema": S + "retention.schema.json",
        "entries": [{"retention_class": "ai_test_evidence", "product_type": "other",
                     "basis": "LUSMID proposal, not a regulatory rule: until the latest retain_until of any batch "
                              "released with the tested model version, then the site rule (fictional)",
                     "retain_until": RETAIN_UNTIL, "read_only": True,
                     "location_class": "validated_custody_repository", "last_restore_test": "2026-11-30",
                     "restore_test_interval_days": 365}]}
    s.dev.resources += [
        _evidence("custody", level3c.CUSTODY, "Custody of the sealed test package (R6-44; fictional)"),
        _evidence("test_usage_log", level3c.TEST_USAGE_LOG, "Copy of the custody repository's usage log (R6-45)",
                  "text/csv"),
        _evidence("test_plan_ref", level3c.TEST_PLAN_REF, "Approved test plan bound to the sealed hash (R6-46)"),
        _evidence("change_triggers", level3c.CHANGE_TRIGGERS, "Change triggers and configuration hashes (R6-49)"),
        _evidence("retention", level3c.RETENTION, "Retention of the test evidence, class ai_test_evidence (R6-15)")]
    if supplier:
        s.dev.docs[level3c.SUPPLIER_EVIDENCE] = {
            "$schema": S + "supplier_evidence.schema.json", "supplier": SUPPLIER_NAME,
            "training_documentation_ref": "ref-sup-train-doc-01", "tuning_documentation_ref": "ref-sup-tune-doc-01",
            "test_documentation_ref": "ref-sup-test-doc-01", "review_date": "2026-10-14", "reviewed_by": QA_CUSTODY,
            "evidence_access_terms_ref": "ref-sup-access-terms-01", "data_exit_strategy_ref": "ref-sup-exit-01"}
        s.dev.resources.append(_evidence("supplier_evidence", level3c.SUPPLIER_EVIDENCE,
                                         "Supplier evidence (R6-50; fictional supplier)"))


def _apply(m):
    """Write a member's draft files, update its descriptor and rebuild it."""
    for rel in m.remove:
        p = os.path.join(m.root, *rel.split("/"))
        if os.path.isfile(p):
            os.remove(p)
    for rel, b in m.files.items():
        p = os.path.join(m.root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b)
    for rel, obj in m.docs.items():
        p = os.path.join(m.root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(json_bytes(obj))
    res = [r for r in m.desc.get("resources") or [] if not (isinstance(r, dict) and r.get("path") in m.remove)]
    listed = {r.get("path") for r in res if isinstance(r, dict)}
    at = next((i for i, r in enumerate(res) if isinstance(r, dict) and r.get("lusmid:role") in ("card", "view")),
              len(res))
    res[at:at] = [r for r in m.resources if r.get("path") not in listed]
    m.desc["resources"] = res
    write_descriptor(m.root, m.desc)
    build(m.root, strict=True)


BOUND = {"ref-iu-master-01": "evidence/intended_use.json", "ref-lab-master-01": "evidence/labels.json",
         "ref-custody-master-01": level3c.CUSTODY, "ref-test-plan-01": level3c.TEST_PLAN_REF}


def _qms_rows(s):
    """QMS rows for every pointer of the development package's refs.json; decision-file masters bind the files'
    sha256 in both members (R6-13)."""
    with open(os.path.join(s.dev.root, "evidence", "refs.json"), encoding="utf-8") as f:
        refs = json.load(f).get("refs") or []
    rows = []
    for p in refs:
        kw = {"effective_from": "2026-01-01", "approved_at": p.get("approved_at", "2026-01-01T09:00:00+00:00"),
              "sha256": p.get("sha256", sha(p["document_id"].encode()))}
        rel = BOUND.get(p["ref_id"])
        if rel:
            bound = []
            for root in (s.dev.root, s.test.root):
                fp = os.path.join(root, *rel.split("/"))
                if os.path.isfile(fp):
                    with open(fp, "rb") as f:
                        h = sha(f.read())
                    if h not in bound:
                        bound.append(h)
            kw["bound_sha256"] = ";".join(bound)
        rows.append(qms_row(p, **kw))
    return rows


# ---- stage cache (full package + seal) ---------------------------------------------------------------------

_STAGE = {}


def _stage(criticality, supplier, mutate):
    """(folder with full/, dev/, test/ after `lusmid seal`, make_l3 draft notes). Cached per (criticality,
    supplier) when no `mutate` is given."""
    key = (criticality, supplier)
    if mutate is None and key in _STAGE:
        return _STAGE[key]
    base = tempfile.mkdtemp(prefix="lusmid_l3c_")
    full = make_l3(os.path.join(base, "full"), criticality=criticality, hitl=False,
                   mutate=_full_mutation(supplier, mutate))
    seal_set(full.root, os.path.join(base, "dev"), os.path.join(base, "test"))
    out = (base, full.draft.notes)
    if mutate is None:
        _STAGE[key] = out
    return out


def make_set(folder, criticality="critical", supplier=False, mutate=None, mutate_dev=None, mutate_test=None,
             after=None):
    """Good FICTIONAL module C package set in `folder` (dev/, test/, full/, set_qms_index.csv). See module doc."""
    folder = str(folder)
    if os.path.exists(folder) and os.listdir(folder):
        raise ValueError(f"{folder} is not empty")
    base, notes = _stage(criticality, supplier, mutate)
    os.makedirs(folder, exist_ok=True)
    for part in ("full", "dev", "test"):
        shutil.copytree(os.path.join(base, part), os.path.join(folder, part))
    dev_root, test_root = os.path.join(folder, "dev"), os.path.join(folder, "test")
    s = SetDraft(dev_root, test_root)
    s.notes.update(rows=copy.deepcopy(notes["rows"]), refs=copy.deepcopy(notes["refs"]),
                   sealed_hash=level3c.sealed_hash(load(test_root)),
                   split_sha=sha(open(os.path.join(dev_root, "evidence", "split.json"), "rb").read()),
                   test_ids=[r["batch_id"] for r in notes["rows"] if r["split"] == "test"],
                   supplier=supplier, criticality=criticality)
    _module_c(s, supplier)
    for fn in _ext("extend_l3c"):
        fn(s)
    if mutate_test:
        mutate_test(s)
    if mutate_dev:
        mutate_dev(s)
    _apply(s.test)
    _apply(s.dev)
    rows = s.qms if s.qms else _qms_rows(s)
    s.qms = rows
    qms = os.path.join(folder, "set_qms_index.csv")
    write_qms(qms, rows)
    meta = s.meta if s.meta is not None else {
        "$schema": S + "qms_index_meta.schema.json", "source_system": QMS_SYSTEM,
        "exported_at": "2026-12-08T08:00:00+00:00", "exported_by": ENGINEER, "export_interface_ref": "ref-gen-log-01"}
    meta_path = None
    if meta is not False:
        meta_path = os.path.splitext(qms)[0] + ".meta.json"
        with open(meta_path, "wb") as f:
            f.write(json_bytes(meta))
    b = SetBuilt(dev_root, test_root, qms, meta_path, os.path.join(folder, "full"), s.notes["sealed_hash"], s)
    if after:
        after(b)
    return b

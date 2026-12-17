"""Module C worked example (Stage 4, P47): the fictional tablet plant with a fictional CRITICAL AI use, sealed into a
package set. FICTIONAL: no real company, site, person, product, model or QMS record.

  make_set(out, review=None) -> dict      writes <out>/dev, <out>/test, <out>/set_qms_index.csv (+ .meta.json) and
                                          <out>/README.md

The fictional critical use (build/BUILD_PLAN_STAGE4.md decision 1): the fictional dissolution-risk model FX-DISS-RISK
1.0.0 decides which low-risk fictional tablet batches may skip the dissolution test. The decision is applied without
a person reviewing each batch (direct impact on product quality: critical). The model is built in-house, so
intended_use.json declares model_supplier.regulated_user true and P3C-SUP-01 is out of scope.

How the set is made (no test helper is imported; the steps mirror what a site would do):
  1. the fictional plant package of scripts/make_examples.py (make_fictional, Level 3) is built in a temporary
     folder; the committed example folder is never touched;
  2. it becomes a separate, derived package for the critical use (build/spec_issues_P47.md P47-1): only the
     per-batch model table dissolution_model_features stays (with the code lists and the Level 2 and 3 evidence);
     the GMP source tables stay in the plant package and are named in provenance.json as
     '<plant package name>:<path>'; intended_use.json becomes critical (new criticality, risk and master pointers,
     no human-in-the-loop log, model_supplier.regulated_user true); refs.json gets the module C pointers;
     retention.json gets an ai_test_evidence entry with the physical test-object sets; the transfer block counts
     the derived table; the extraction parameter that named the last batch is reworded (P47-3);
  3. `lusmid seal` (lusmid.seal.seal_set) splits it into <out>/dev (development) and <out>/test (sealed test);
  4. the test-run outputs go into the sealed test package (evidence/test_usage_log.csv and
     evidence/predictions.parquet, both left out of the sealed hash); the development package gets custody.json,
     test_plan_ref.json (bound to the sealed hash), change_triggers.json, a byte-identical copy of the usage log,
     and seal itself leaves the test batches' rows out of its retention inputs (P47-2); both members are rebuilt;
  5. a QMS index for the set (the plant's rows plus the module C pointers; decision files bound by sha256).

Timeline (2026-12-08 UTC unless said; the plant's own timeline is in scripts/example_l3.py): 11:10 normalisation =
the seal time; 12:00-14:00 training; 14:20 acceptance criteria signed off; 14:30 test plan signed off (binds the
sealed hash); 14:40 custody attestation; 15:00 acceptance test run (usage log = test_events.csv); 2026-11-30 last
restore test of the custody repository; 2026-12-09 09:00 package created.

Check it:
  lusmid validate examples/fictional_tablet_plant_set/dev --custody-env examples/fictional_tablet_plant_set/test
      --qms-index examples/fictional_tablet_plant_set/set_qms_index.csv --no-report

Run: python scripts/example_l3c.py [--out DIR] [--unreviewed]   (scripts/make_examples.py runs it as its last step)
"""
import argparse
import csv
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (os.path.join(ROOT, "src"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import make_examples as mx  # noqa: E402
from example_l3 import COMMIT, DATASET_VERSION, MODEL_ID, MODEL_VERSION, TABLE  # noqa: E402
from lusmid import level3c  # noqa: E402
from lusmid.build import build, write_descriptor  # noqa: E402
from lusmid.package import load  # noqa: E402
from lusmid.seal import seal_set  # noqa: E402

SET_FOLDER = "fictional_tablet_plant_set"
PLANT_NAME = "lusmid-example-fictional-tablet-plant"
NAME = "lusmid-example-fictional-tablet-plant-critical-use"
TITLE = "Fictional tablet plant, fictional critical AI use: model features (LUSMID module C example)"
QMS_NAME = "set_qms_index.csv"
MODEL_PATH = f"data/{TABLE}.csv"
# resources of the plant package that the derived critical-use package leaves in the plant package
LEFT_IN_PLANT = ("data/batch_records.csv", "data/batch_phase_parameters.csv", "data/process_timeseries.csv",
                 "data/qc_results.csv", "data/deviations.csv", "codelists/qc_tests.csv", "exclusions.csv",
                 "evidence/retained_records.csv", "evidence/hitl_log.parquet")

# fictional people (pseudonymous IDs, actor_id_pattern ^(U|S)-[A-Z0-9]{6}$)
QA = mx.QA                  # fictional QA person: attests pointers, has test access, attests "no copies"
ENGINEER = mx.ENGINEER      # fictional data engineer (extraction, development)
TESTER = "U-7TC41K"         # fictional test operator in the custody repository
DATA_SCIENTIST = "U-2DS63M"  # fictional model developer (training and tuning)
TEST_ACCESS_IDS = [TESTER, QA]
DEV_IDS = [ENGINEER, DATA_SCIENTIST]

CRITERIA_SIGNED = "2026-12-08T14:20:00+00:00"
PLAN_SIGNED = "2026-12-08T14:30:00+00:00"
CUSTODY_ATTESTED = "2026-12-08T14:40:00+00:00"
FIRST_USE = "2026-12-08T15:00:00+00:00"  # = the acceptance-test row of example_l3's evidence/test_events.csv
RETAIN_UNTIL = "2036-12-31"  # not before the batch-record retain_until (P2-RET-01)
LAST_RESTORE_TEST = "2026-11-30"
THRESHOLD = 0.5
RUN_REF = "FX-RUN-AT-0001"
MODEL_ARTEFACT_SHA = mx.sha(f"fictional model artefact {MODEL_ID} {MODEL_VERSION}".encode())

CRITICAL_USE = {
    "context_of_use": "Decide which fictional low-risk tablet batches of the fictional plant may skip the "
                      "dissolution test at release (fictional use)",
    "question_of_interest": "Is a fictional batch low enough in dissolution risk to skip the dissolution test?",
    "decision_supported": "Skip or run the dissolution test for a fictional batch; the model's decision is applied "
                          "without a person reviewing each batch (direct impact on product quality: critical)",
}
USAGE_HEADER = ["used_at", "purpose", "model_id", "model_version", "user_id", "run_ref", "outcome", "deviation_ref"]
PRED_COLUMNS = ["record_id", "model_id", "model_version", "prediction", "confidence", "threshold", "decision",
                "attribution_ref"]


def ptr(ref_id, kind, doc, version="1", **kw):
    """A fictional QMS pointer in the form of make_examples.fictional_refs."""
    d = {"ref_id": ref_id, "kind": kind, "system": mx.SYSTEMS["qms"], "document_id": doc, "version": version}
    d.update(kw)
    d.update(retrieved_at="2026-12-09T08:00:00+00:00", attested_by=QA)
    return d


def set_refs():
    """The pointers the critical use and module C add to evidence/refs.json (all fictional)."""
    ds = mx.doc_sha
    return [
        ptr("ref-ai-crit-02", "approval", "QA-AI-CRIT-0002", approved_at="2026-11-30T14:00:00+00:00",
            sha256=ds("ai criticality, critical use")),
        ptr("ref-ai-risk-02", "approval", "QA-AI-RISK-0002", approved_at="2026-11-30T15:00:00+00:00",
            sha256=ds("ai risk, critical use")),
        ptr("ref-iu-master-02", "approval", "AI-IU-0008", approved_at="2026-12-01T09:00:00+00:00",
            sha256=ds("intended use, critical use")),
        ptr("ref-custody-acl-01", "access_control_list", "CUST-ACL-0001"),  # CODE01-B CC-26
        ptr("ref-custody-access-log-01", "access_log", "CUST-ACCESS-LOG"),
        ptr("ref-custody-change-log-01", "audit_trail_export", "CUST-CHANGE-LOG"),
        ptr("ref-access-test-ids-01", "access_log", "CUST-ACCESS-EXPORT-TEST",
            sha256=level3c.id_list_sha256(TEST_ACCESS_IDS)),
        ptr("ref-access-dev-ids-01", "access_log", "DEV-ACCESS-EXPORT", sha256=level3c.id_list_sha256(DEV_IDS)),
        ptr("ref-custody-master-01", "approval", "CUST-ATTEST-0002", approved_at=CUSTODY_ATTESTED,
            sha256=ds("custody attestation")),
        ptr("ref-test-plan-01", "test_plan", "TP-DISS-0001", approved_at=PLAN_SIGNED, sha256=ds("test plan")),
        ptr("ref-accept-product-01", "approval", "AC-DISS-PRODUCT-01", approved_at=CRITERIA_SIGNED,
            sha256=ds("acceptance criteria per product")),
        ptr("ref-accept-line-01", "approval", "AC-DISS-LINE-01", approved_at=CRITERIA_SIGNED,
            sha256=ds("acceptance criteria per line")),
        ptr("ref-baseline-01", "validation_report", "VAL-DISS-BASELINE-01"),
        ptr("ref-attribution-01", "verification_record", "ATTR-DISS-RUN-0001"),
        ptr("ref-retest-sop-01", "sop", "SOP-AI-RETEST-0001", "1", effective_from="2026-01-01"),
        ptr("ref-model-artefact-01", "verification_record", "MDL-FX-DISS-RISK-1.0.0", sha256=MODEL_ARTEFACT_SHA),
        ptr("ref-retained-samples-01", "verification_record", "RSS-STORE-0001"),
        ptr("ref-val-lusmid-01", "validation_report", "VAL-LUSMID-0001"),  # the seal tool's code version (P47-5)
    ]


# ---- small file helpers --------------------------------------------------------------------------------------

def _p(root, rel):
    return os.path.join(root, *rel.split("/"))


def read_bytes(root, rel):
    with open(_p(root, rel), "rb") as fh:
        return fh.read()


def read_json(root, rel):
    with open(_p(root, rel), encoding="utf-8") as fh:
        return json.load(fh)


def read_csv(root, rel):
    with open(_p(root, rel), encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    return rows[0], rows[1:]


def write_json(root, rel, obj):
    mx.write(_p(root, rel), mx.json_bytes(obj))


def evidence_resource(name, path, desc, mediatype="application/json"):
    return {"name": name, "path": path, "lusmid:role": "evidence", "mediatype": mediatype, "description": desc}


# ---- the card ------------------------------------------------------------------------------------------------

SET_CARD = """# Fictional tablet plant, fictional critical AI use: model features (LUSMID module C example)

{note}

**Everything in this package is fictional.** The plant, the products, the people (pseudonymous IDs such as U-7TC41K
are invented), the systems, the QMS records the pointers name, the model FX-DISS-RISK and every number were generated
by seeded scripts (`scripts/make_examples.py` and `scripts/example_l3c.py`) for the LUSMID self-check tool. It can
never be GMP evidence and no real decision may rest on it.

**Review status (R11-02).** This card was drafted with AI assistance on 10 December 2026. It reuses parts of the
card of the fictional tablet plant example and adds the critical use and the package set. {status}

## Motivation

To show what a LUSMID package set for a critical AI use looks like (module C, Level 3+C), and to test the
self-check tool on it. The fictional AI use (`evidence/intended_use.json`, critical): the fictional dissolution-risk
model FX-DISS-RISK 1.0.0 decides which low-risk fictional batches may skip the dissolution test at release. Its
decision is applied without a person reviewing each batch, so it has a direct impact on product quality. The model
is built in-house: the regulated user is its own supplier.

This package is one member of a set made by `lusmid seal`. The development package (role `development`) holds the
training and tuning batches and the module C records; the sealed test package (role `test`) holds the test batches,
the test-run log and the predictions, and stays in the fictional custody repository. Both members carry this card.

## Composition

One table, `dissolution_model_features`: one row per fictional tablet batch with four process and release features,
a normalised feature, the dissolution-risk label and the label's verification batch. Of 60 fictional batches
(January to April 2026, two products, two lines), 36 are training and 8 tuning batches (development package) and 16
are test batches (sealed test package), stratified by product and line (`evidence/splits.csv`). Two code lists. The
GMP source records the rows are derived from (batch records, phase parameters, historian values, QC results and
deviations) stay in the fictional tablet plant example package and are named in `provenance.json`. Every record is
synthetic.

## Collection

Generated by seeded scripts, not collected from any system. The package describes the fictional path a real one
would take: extraction from fictional LIMS, MES, QMS and historian systems through validated interfaces, the model
features derived per batch, the split, and then `lusmid seal`, which split the package into the two members and
recorded itself as a provenance activity in each.

## Preprocessing/cleaning/labelling

The per-batch features are derived from the plant's records, the split comes next, and one normalisation is fitted
on the training split after the split (`evidence/preprocessing.json`). Labels: a batch is "at risk" when its
dissolution result is below 87 %, from the fictional release test, verified by a second person
(`evidence/labels.json`).

Module C records (development package): `evidence/set.json` (written by the seal; the development package carries
no test manifest), `evidence/custody.json` (who may reach the test data, bound to access-log exports),
`evidence/test_plan_ref.json` (the test plan, bound to the sealed test package), `evidence/change_triggers.json`
(what makes the model be tested again), the `ai_test_evidence` retention entry, and a copy of the test-run usage
log. Sealed test package: the usage log of the test run, `evidence/predictions.parquet` (one prediction per test
batch, with the model's `model_id` and `model_version`) and the physical test-object sets of the retention entry
(the retained tablets of the test batches).

## Uses

Learning the LUSMID module C format, testing tools that read LUSMID package sets, and showing how a site could
keep the test data of a critical AI use apart from development. Level 3 and 3+C are provisional in LUSMID 0.1: the
self-check gives advice only and never confirms more than Level 2.

### Known biases

The numbers come from uniform random ranges, so they show none of the drift, seasonality or correlations of a real
plant. The dissolution-risk label is not related to the features in any real way, so no model can learn anything
from them, and the predictions in the sealed package come from a made-up formula. Product B has fewer batches than
product A (20 against 40).

Not for:
- any real GMP decision, such as batch release or skipping a release test
- training, tuning or testing a real model, or as test evidence for one (Annex 22 draft s.5.6)
- showing that any real custody repository or test plan is adequate

## Distribution

Each member is marked `restricted`, with residency IE and no external LLM use, to show the format of a GMP exchange
package (R4-08). Because nothing in it is real, the example files themselves are published under CC0 1.0.

## Maintenance

Maintained with the LUSMID tool by Priya Life Science. The set is regenerated by `scripts/make_examples.py`, never
edited by hand. Report errors to Priya Life Science at info@priyalifescience.com or through priyalifescience.com.
"""


# The owner approved this card on 15 December 2026 (a separate review from that of the plant card).
SET_REVIEW_DATE = "2026-12-15"


def set_card_status(review):
    if not review or not all(review.get(k) for k in ("author_role", "reviewer_role", "review_date")):
        return "A person must review and\nedit it before it is used; until then treat every sentence as a draft."
    return f"A person ({review['reviewer_role']})\nreviewed it on {review['review_date']}."


def set_card_note(review):
    if not review or not all(review.get(k) for k in ("author_role", "reviewer_role", "review_date")):
        return ("<!-- Draft written with AI assistance on 10 December 2026. Before release a person reviews and edits "
                "it, then fills lusmid_author_role, lusmid_reviewer_role and lusmid_review_date (R11-02, R11-03). -->")
    return ("<!-- Drafted with AI assistance on 10 December 2026; reviewed by a person "
            f"({review['reviewer_role']}) on {review['review_date']} (R11-02, R11-03). -->")


# ---- step 2: the derived package with the critical use ----------------------------------------------------------

def _plant_entity(path):
    return f"{PLANT_NAME}:{path}"


def _critical_full(full, review):
    """Turn the temporary copy of the plant package into the separate critical-use package (still role full)."""
    # intended use: critical, in-house model, no human in the loop
    iu = read_json(full, "evidence/intended_use.json")
    iu.update(CRITICAL_USE)
    iu["criticality"] = "critical"
    iu["criticality_ref"] = "ref-ai-crit-02"
    iu["risk_assessment_ref"] = "ref-ai-risk-02"
    iu["human_in_the_loop"] = {"declared": False,
                               "description": "No person reviews each skip decision; the fictional QC unit monitors "
                                              "the model's output under SOP-HITL-0001",
                               "operator_monitoring_ref": "ref-hitl-sop-01"}
    iu["model_supplier"] = {"regulated_user": True}
    iu["master"] = {"ref_id": "ref-iu-master-02"}
    write_json(full, "evidence/intended_use.json", iu)

    refs = read_json(full, "evidence/refs.json")
    refs["refs"].extend(set_refs())
    write_json(full, "evidence/refs.json", refs)

    # only the model table stays (P47-1); the source tables are the plant package's
    for rel in LEFT_IN_PLANT:
        os.remove(_p(full, rel))
    desc = read_json(full, "datapackage.json")
    desc["resources"] = [r for r in desc["resources"] if r.get("path") not in LEFT_IN_PLANT]
    for r in desc["resources"]:
        if r.get("path") == MODEL_PATH:
            r["schema"]["foreignKeys"] = [fk for fk in r["schema"]["foreignKeys"]
                                          if fk["reference"]["resource"] != "batch_records"]
    desc["lusmid"]["profiles"] = ["lusmid:gmp-record/0.1"]

    prov = read_json(full, "provenance.json")
    for a in prov["activities"]:
        if a["id"] == "act-extract-01" and "batches" in a.get("parameters", {}):
            a["parameters"]["batches"] = "all 60 batches of the window"  # named the last (test) batch, P47-3
        for item in a.get("used", []) + a.get("generated", []):
            if isinstance(item, dict) and item.get("entity") in LEFT_IN_PLANT:
                item["entity"] = _plant_entity(item["entity"])
    model_sha = mx.sha(read_bytes(full, MODEL_PATH))
    n_rows = len(read_csv(full, MODEL_PATH)[1])
    sv = prov["source_verification"]  # the derived package compares its own fields (P2-SDV-01)
    sv["fields"] = ["water_pct", "dry_temp_actual", "gran_temp_actual", "yield_pct", "diss_at_risk", "batch_id"]
    sv["selection"] = "ten batches, the model features and the label first (criticality decision ref-crit-01)"
    t = prov["transfer"]
    t["source_count"], t["package_count"], t["excluded_count"] = n_rows, n_rows, 0
    t["control_totals"]["after"] = mx.list_hash([(MODEL_PATH, model_sha)])
    write_json(full, "provenance.json", prov)

    q = read_json(full, "quality.json")
    template = q["claims"][0]
    claim = dict(template, id="q-feat-01", scope={"table": TABLE, "field": "water_pct"})
    q["claims"] = [claim]
    write_json(full, "quality.json", q)

    pre = read_json(full, "evidence/preprocessing.json")
    pre["steps"] = [s for s in pre["steps"] if all(f.startswith(TABLE + ".") for f in s.get("fields", []))]
    write_json(full, "evidence/preprocessing.json", pre)

    # retention: the ai_test_evidence entry; its physical sets name test batches (the seal keeps them sealed)
    head, rows = read_csv(full, "evidence/splits.csv")
    test_batches = sorted(r[head.index("record_id")] for r in rows if r[head.index("split")] == "test")
    ret = read_json(full, "evidence/retention.json")
    ret["entries"].append({
        "retention_class": level3c.AI_TEST_EVIDENCE, "product_type": "commercial",
        "basis": "LUSMID draft proposal, not a regulatory rule: until the latest retain_until of any batch released "
                 "with the tested model version, then the site rule (fictional)",
        "retain_until": RETAIN_UNTIL, "read_only": True, "location_class": "validated_custody_repository",
        "last_restore_test": LAST_RESTORE_TEST, "restore_test_interval_days": 365,
        "physical_test_object_sets": [{"location_ref": "ref-retained-samples-01", "ids": test_batches,
                                       "retain_until": RETAIN_UNTIL}]})
    write_json(full, "evidence/retention.json", ret)

    desc["name"] = NAME
    desc["title"] = TITLE
    desc["description"] = ("FICTIONAL gmp_record example package for the LUSMID self-check tool: per-batch model "
                           "features derived from the fictional tablet plant example, for a fictional critical AI "
                           "use; the input of `lusmid seal` (module C). Every record is synthetic; it can never be "
                           "GMP evidence.")
    desc["homepage"] = "https://priyalifescience.com/lusmid/examples/fictional-tablet-plant-set"
    desc["lusmid"].pop("package_hash", None)
    write_descriptor(full, desc)
    card = (mx.front_matter("Fictional tablet plant, critical AI use (LUSMID module C example)", "cc0-1.0",
                            ["tabular", "synthetic", "gmp-format-example", "module-c"], review, level="3")
            + SET_CARD.format(note=set_card_note(review), status=set_card_status(review)))
    mx.write(_p(full, "README.md"), card)
    build(full, strict=True)
    return test_batches


# ---- step 4: module C files ------------------------------------------------------------------------------------

def _prediction_rows(sealed_root):
    """One made-up prediction per test batch: a risk score from water content and dryer temperature, the decision
    against the threshold, undecided when the confidence is low (R6-47)."""
    out = []
    th, trows = read_csv(sealed_root, MODEL_PATH)
    for r in trows:
        water, dry = float(r[th.index("water_pct")]), float(r[th.index("dry_temp_actual")])
        score = round(min(0.99, max(0.01, (water - 0.8) / 2.0 + (dry - 60.0) / 10.0)), 4)
        conf = round(0.5 + abs(score - THRESHOLD), 4)
        decision = ("undecided" if conf < 0.55 else
                    ("run_dissolution_test" if score >= THRESHOLD else "skip_dissolution_test"))
        out.append({"record_id": r[th.index("batch_id")], "model_id": MODEL_ID, "model_version": MODEL_VERSION,
                    "prediction": score,
                    "confidence": conf, "threshold": THRESHOLD, "decision": decision,
                    "attribution_ref": "ref-attribution-01"})
    return out


def _predictions_parquet(rows):
    import pyarrow as pa
    import pyarrow.parquet as pq
    types = {"prediction": pa.float64(), "confidence": pa.float64(), "threshold": pa.float64()}
    t = pa.table({c: pa.array([r.get(c) for r in rows], type=types.get(c, pa.string())) for c in PRED_COLUMNS})
    buf = io.BytesIO()
    pq.write_table(t, buf, compression="NONE")
    return buf.getvalue()


def _usage_log():
    row = {"used_at": FIRST_USE, "purpose": "acceptance_test", "model_id": MODEL_ID, "model_version": MODEL_VERSION,
           "user_id": TESTER, "run_ref": RUN_REF, "outcome": "pass", "deviation_ref": ""}
    return mx.csv_bytes(USAGE_HEADER, [[row[h] for h in USAGE_HEADER]])


def _apply(root, files, docs, resources):
    """Write a member's new files, list the new resources (before the card and views) and rebuild it."""
    for rel, b in files.items():
        mx.write(_p(root, rel), b)
    for rel, obj in docs.items():
        write_json(root, rel, obj)
    desc = read_json(root, "datapackage.json")
    res = desc["resources"]
    listed = {r.get("path") for r in res if isinstance(r, dict)}
    at = next((i for i, r in enumerate(res) if isinstance(r, dict) and r.get("lusmid:role") in ("card", "view")),
              len(res))
    res[at:at] = [r for r in resources if r["path"] not in listed]
    write_descriptor(root, desc)
    build(root, strict=True)


def _module_c(dev, test, sealed_hash, test_batches):
    usage = _usage_log()
    _apply(test, {level3c.TEST_USAGE_LOG: usage, level3c.PREDICTIONS: _predictions_parquet(_prediction_rows(test))},
           {}, [evidence_resource("test_usage_log", level3c.TEST_USAGE_LOG,
                                  "Usage log of the test split, exported from the fictional custody repository "
                                  "(R6-45)", "text/csv"),
                evidence_resource("predictions", level3c.PREDICTIONS,
                                  "Predictions of the fictional acceptance-test run on every test batch (R6-47)",
                                  "application/vnd.apache.parquet")])
    docs = {
        level3c.CUSTODY: {
            "$schema": mx.S + "custody.schema.json",
            "repository_location_class": "validated_custody_repository",
            "acl": {"ref_id": "ref-custody-acl-01", "retain_until": RETAIN_UNTIL},
            "access_log": {"ref_id": "ref-custody-access-log-01", "retain_until": RETAIN_UNTIL},
            "change_log": {"ref_id": "ref-custody-change-log-01", "retain_until": RETAIN_UNTIL},
            "no_copies_attestation": {"attested_by": QA, "attested_at": CUSTODY_ATTESTED,
                                      "statement": "No copy of the fictional test data exists outside the custody "
                                                   "repository"},
            "test_access_ids": {"ids": list(TEST_ACCESS_IDS), "export_ref": "ref-access-test-ids-01"},
            "development_ids": {"ids": list(DEV_IDS), "export_ref": "ref-access-dev-ids-01"},
            "overlaps": [],
            "master": {"ref_id": "ref-custody-master-01"}},
        level3c.TEST_PLAN_REF: {
            "$schema": mx.S + "test_plan_ref.schema.json",
            "test_plan_ref": "ref-test-plan-01", "approved_at": PLAN_SIGNED,
            "sealed_test_package_hash": sealed_hash,
            "models_under_test": [{"model_id": MODEL_ID, "model_version": MODEL_VERSION}],  # CODE01-B CC-25
            "metrics": [{"name": "sensitivity", "definition": "share of at-risk test batches whose dissolution test "
                                                              "the model keeps (run or undecided)"},
                        {"name": "skip_rate", "definition": "share of test batches whose dissolution test the model "
                                                            "skips"}],
            "calculation_method": "Confusion matrix of the model's decision against the verified label "
                                  "diss_at_risk, per subgroup value; undecided counts as run (fictional)",
            "acceptance_criteria": [{"subgroup": "product", "criterion_ref": "ref-accept-product-01"},
                                    {"subgroup": "line", "criterion_ref": "ref-accept-line-01"}],
            "baseline": {"performance": "Fictional current process: every batch is tested (sensitivity 1.0, skip "
                                        "rate 0)", "data_ref": "ref-baseline-01"},
            "master": {"ref_id": "ref-test-plan-01"}},
        level3c.CHANGE_TRIGGERS: {
            "$schema": mx.S + "change_triggers.schema.json",
            "triggers": [
                {"id": "trg-01", "category": "source_system", "subject": "fictional LIMS-01, MES-01 and QMS-01",
                 "procedure_ref": "ref-retest-sop-01"},
                {"id": "trg-02", "category": "input_source", "subject": f"table {TABLE} and the plant tables it is "
                                                                        "derived from",
                 "procedure_ref": "ref-retest-sop-01"},
                {"id": "trg-03", "category": "equipment", "subject": "fictional dissolution baths and dryer "
                                                                     "temperature probes",
                 "procedure_ref": "ref-retest-sop-01"},
                {"id": "trg-04", "category": "physical_input", "subject": "fictional API material lots",
                 "procedure_ref": "ref-retest-sop-01"},
                {"id": "trg-05", "category": "preprocessing_code", "subject": f"commit {COMMIT[:12]}",
                 "procedure_ref": "ref-retest-sop-01"},
                {"id": "trg-06", "category": "labelling_procedure", "subject": "SOP-LAB-0002",
                 "procedure_ref": "ref-retest-sop-01"},
                {"id": "trg-07", "category": "dataset_version", "subject": DATASET_VERSION,
                 "procedure_ref": "ref-retest-sop-01"}],
            "configuration_hashes": {
                "model": {"model_id": MODEL_ID, "model_version": MODEL_VERSION, "sha256": MODEL_ARTEFACT_SHA},
                "preprocessing": {"path": "evidence/preprocessing.json",
                                  "sha256": mx.sha(read_bytes(dev, "evidence/preprocessing.json"))},
                "dataset": {"path": "evidence/split.json", "sha256": mx.sha(read_bytes(dev, "evidence/split.json"))}}},
    }
    _apply(dev, {level3c.TEST_USAGE_LOG: usage}, docs,
           [evidence_resource("custody", level3c.CUSTODY, "Custody of the sealed test package (R6-44; fictional)"),
            evidence_resource("test_usage_log", level3c.TEST_USAGE_LOG,
                              "Copy of the custody repository's usage log of the test split (R6-45)", "text/csv"),
            evidence_resource("test_plan_ref", level3c.TEST_PLAN_REF,
                              "Signed-off test plan bound to the sealed test package (R6-46; fictional)"),
            evidence_resource("change_triggers", level3c.CHANGE_TRIGGERS,
                              "Change triggers and configuration hashes (R6-49; fictional)")])


# ---- step 5: the set's QMS index --------------------------------------------------------------------------------

BOUND = {"ref-iu-master-02": "evidence/intended_use.json", "ref-lab-master-01": "evidence/labels.json",
         "ref-custody-master-01": level3c.CUSTODY, "ref-test-plan-01": level3c.TEST_PLAN_REF}


def _qms(plant_qms, dev, out):
    with open(plant_qms, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for p in set_refs():
        r = {k: str(p.get(k, "")) for k in mx.QMS_HEADER}
        r["status"] = "effective"
        r["effective_from"] = p.get("effective_from") or "2026-01-01"
        rows.append(r)
    for r in rows:
        rel = BOUND.get(r["ref_id"])
        if rel:
            r["bound_sha256"] = mx.sha(read_bytes(dev, rel))
    path = os.path.join(out, QMS_NAME)
    mx.write_qms(path, rows)
    meta = {"$schema": mx.S + "qms_index_meta.schema.json", "source_system": mx.SYSTEMS["qms"],
            "exported_at": "2026-12-09T08:30:00+00:00", "exported_by": QA, "export_interface_ref": mx.EXPORT_IF}
    mx.write(os.path.splitext(path)[0] + ".meta.json", mx.json_bytes(meta))
    return path


SET_README = """# Fictional tablet plant package set (LUSMID module C example)

**Everything here is fictional.** The plant, the products, the people, the systems, the QMS records and the model
FX-DISS-RISK are invented, and every number was generated by a seeded script. Nothing here can be GMP evidence.

Made by `scripts/example_l3c.py` (run by `scripts/make_examples.py`). Never edit these folders by hand: change the
script and run it again. The package cards in `dev/` and `test/` were drafted with AI assistance. Their
front matter says which role reviewed them and when (R11-02).

## What it shows

A fictional **critical** AI use built on the fictional tablet plant (`../fictional_tablet_plant/`): the fictional
model FX-DISS-RISK 1.0.0 decides which low-risk batches may skip the dissolution test, and the decision is applied
without a person reviewing each batch. A critical use needs module C (LUSMID 4.7): the test data is sealed away
from development. The set is a separate package derived from the plant: it holds the per-batch model features (one
row per batch) and names the plant's GMP source tables in its provenance. The plant example itself keeps its
non-critical use and is not changed.

| Folder or file | What it is |
|---|---|
| `dev/` | The **development package** (`dataset_role` development, claims 3+C): the 36 training and 8 tuning batches, and the module C records: `evidence/set.json` (written by `lusmid seal`), `custody.json`, `test_plan_ref.json`, `change_triggers.json`, the `ai_test_evidence` retention entry and a copy of the test-run usage log. It names no test batch. |
| `test/` | The **sealed test package** (`dataset_role` test): the 16 test batches, the authoritative usage log of the acceptance-test run and `evidence/predictions.parquet` (one prediction per test batch). Its sealed hash is bound in `dev/evidence/set.json` and `dev/evidence/test_plan_ref.json`. |
| `set_qms_index.csv` | The fictional site's QMS index for the set (with `set_qms_index.meta.json`, its export record): every pointer of both members, the decision files bound by sha256. |

## Check it (the custody run)

```sh
lusmid validate examples/fictional_tablet_plant_set/dev --custody-env examples/fictional_tablet_plant_set/test --qms-index examples/fictional_tablet_plant_set/set_qms_index.csv --no-report
```

`--custody-env` names the sealed test package and declares that the run takes place inside the custody environment
(R4-19): both members are checked in one run, and P3C-SEP-01 compares the development rows with the sealed test
rows there (the development package carries no test manifest, so P3-LEAK-01 is not-run there and does not block).
The self-check then gives `level3.would_confirm` true for the claim 3+C and exits 0. This is advice only: Level 3
and 3+C are provisional in LUSMID 0.1 (R4-17), so `level_confirmed` stays 2. Without `--custody-env`, the checks that need the sealed test package are not run and 3+C is not advised.

This is a self-check of the format, not a certification of anything. Nothing here is published.
"""


def make_set(out, review=None):
    """Build the package set into `out` (removed first). Returns {dev, test, qms_index, meta, sealed_hash}."""
    out = os.path.abspath(out)
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    tmp = tempfile.mkdtemp(prefix="lusmid_p47_")
    try:
        full = os.path.join(tmp, "plant")
        mx.make_fictional(full, review)
        plant_qms = full + "_qms_index.csv"
        test_batches = _critical_full(full, review)
        dev, test = os.path.join(out, "dev"), os.path.join(out, "test")
        seal_set(full, dev, test, code_ref="ref-val-lusmid-01")  # the seal activity's code pointer (P47-5)
        sealed_hash = level3c.sealed_hash(load(test))
        _module_c(dev, test, sealed_hash, test_batches)
        qms = _qms(plant_qms, dev, out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    mx.write(os.path.join(out, "README.md"), SET_README)
    return {"dev": dev, "test": test, "qms_index": qms, "meta": os.path.splitext(qms)[0] + ".meta.json",
            "sealed_hash": sealed_hash}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "examples", SET_FOLDER))
    ap.add_argument("--unreviewed", action="store_true", help="build the cards with empty review fields")
    a = ap.parse_args(argv)
    r = make_set(a.out, None if a.unreviewed else dict(mx.OWNER_REVIEW, review_date=SET_REVIEW_DATE))
    print(f"package set written to {a.out} (sealed hash {r['sealed_hash'][:12]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

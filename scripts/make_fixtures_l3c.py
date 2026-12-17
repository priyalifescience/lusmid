"""Level 3+C (module C) conformance fixtures (P48, R4-17, R4-19, R15-13): a good package set and one broken copy per
P3C check. Everything is FICTIONAL: no real company, site, person, product or model.

  conformance/level3c/fixtures/good/dev/            development package of the good set (dataset_role development,
                                                    claim 3+C, in-house model: P3C-SUP-01 out of scope)
  conformance/level3c/fixtures/good/test/           its sealed test package (dataset_role test) with the test-run
                                                    outputs evidence/test_usage_log.csv and evidence/predictions.parquet
  conformance/level3c/fixtures/good_supplier/       the same set with a fictional outside model supplier and
                                                    evidence/supplier_evidence.json (P3C-SUP-01 in scope, passes)
  conformance/level3c/fixtures/<CHECK-ID>/dev|test  a copy of a good set with one rule of <CHECK-ID> broken
  conformance/level3c/qms/<fixture>_qms_index.csv   each set's fictional QMS index (+ .meta.json)
  conformance/level3c/expected.json                 what each run must give, with its run options

Each run is `lusmid validate <fixture>/dev --custody-env <fixture>/test --qms-index qms/<fixture>_qms_index.csv`
(claim 3+C from the package). The good set is also run without --custody-env: the checks that need the sealed test
package are then not-run (R4-19, R15-05) and 3+C never would-confirm.

The good set re-derives the test helper's good set (tests/helpers_l3c.make_set with the P45 and P46 extensions,
criticality critical) without importing from tests/: the fictional critical use of model FX-DISS-RISK 1.0.0
(decide which fictional low-risk tablet batches skip the dissolution test), a full Level 3 package sealed with
`lusmid seal`, then the module C files. tests/test_p48_conformance_l3c.py compares the two.

Run:  python scripts/make_fixtures_l3c.py            write the fixtures, then verify them
      python scripts/make_fixtures_l3c.py --check    rebuild in a temp folder, verify, and compare byte for byte
"""
import copy
import csv
import hashlib
import io
import json
import os
import shutil
import statistics
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.append(os.path.join(ROOT, "scripts"))
import gate_docs  # noqa: E402

from lusmid import __version__, level3c  # noqa: E402
from lusmid.build import build, write_descriptor  # noqa: E402
from lusmid.package import load  # noqa: E402
from lusmid.seal import seal_set  # noqa: E402

SUITE_VERSION = "0.1.0-draft"
OUT = os.path.join(ROOT, "conformance", "level3c")

# ---- plumbing (re-derived from tests/helpers_l2.py) ---------------------------------------------------------------

PROFILE = "https://w3id.org/lusmid/profiles/0.1/datapackage.json"
SPEC = "https://w3id.org/lusmid/spec/0.1"
BASELINE = "xw-2026.12-a22draft2025-07"
S = "https://w3id.org/lusmid/schemas/0.1/"
REFS_SCHEMA = S + "refs.schema.json"
QMS_HEADER = ["ref_id", "system", "document_id", "version", "status", "effective_from", "effective_to", "approved_at",
              "sha256", "bound_sha256"]
EVIDENCE_RECOMPUTED = "conformance_report.json#P1-QUA-02"
SUBDIM = {"completeness": ("extensiveness", "completeness"), "uniqueness": ("coherence", "uniqueness"),
          "code_validity": ("coherence", "conformance")}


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
    """sha256 of the UTF-8 text of sorted '<sha256>  <path>\\n' lines (control totals, split.json dataset_hash)."""
    return sha("".join(sorted(f"{h}  {p}\n" for p, h in entries)).encode("utf-8"))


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
    return {"name": name, "path": path, "lusmid:role": "view", "mediatype": mediatype, "description": desc}


def evidence(name, path, desc, mediatype="application/json"):
    return {"name": name, "path": path, "lusmid:role": "evidence", "mediatype": mediatype, "description": desc}


def measure(kind, values, allowed=None):
    present = [v for v in values if v != ""]
    if kind == "completeness":
        return len(present) / len(values) if values else 1.0
    if not present:
        return 1.0
    if kind == "uniqueness":
        return len(set(present)) / len(present)
    return sum(1 for v in present if v in allowed) / len(present)  # code_validity


def claim(cid, table_name, field, kind, result, target, tolerance=0.0005):
    dim, sub = SUBDIM[kind]
    return {"id": cid, "dimension": dim, "sub_dimension": sub, "scope": {"table": table_name, "field": field},
            "measure": kind, "method_ref": f"lusmid-validate:{kind}", "result": round(result, 4), "target": target,
            "tolerance": tolerance, "evidence": EVIDENCE_RECOMPUTED,
            "checked_at": "2026-12-08T16:00:00+00:00", "checked_by_role": "data_engineer",
            "tool": "lusmid-validate", "tool_version": __version__}


def write_qms(path, rows):
    with open(path, "wb") as f:
        f.write(csv_bytes(QMS_HEADER, [[str(r.get(k, "")) for k in QMS_HEADER] for r in rows]))


def qms_row(p, **kw):
    r = {k: p.get(k, "") for k in QMS_HEADER}
    r["status"] = "effective"
    r.update(kw)
    return r


def write_files(root, files, docs, desc):
    for rel, b in files.items():
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(b)
    for rel, obj in docs.items():
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(json_bytes(obj))
    write_descriptor(root, desc)


# ---- the full Level 3 package before sealing (re-derived from tests/helpers_l3.py, critical, no HITL) -------------

DATASET_VERSION = "1.0.0+data.2026-10-11"
MODEL_ID, MODEL_VERSION = "FX-DISS-RISK", "1.0.0"
COMMIT = "7c1e2d3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"
SME = "U-6RB31N"          # fictional SME who approves the intended use
LABELLER = "U-8DK47V"     # fictional QC analyst
LABELLER2 = "U-2WF95H"    # fictional second analyst (test labels labelled twice)
VERIFIER = "U-5MN62C"     # fictional verifier, not a labeller
ENGINEER = "U-3HX8TA"     # fictional data engineer
QMS_SYSTEM = "eqms:FX-QMS-01"
RETRIEVED = "2026-12-08T08:00:00+00:00"
TABLE = "batch_features"
FEATURES = ["granulation_temp", "dryer_inlet_temp", "tablet_hardness", "api_moisture"]
HEADER = ["batch_id", "product_id", "line_id", "granulation_temp", "dryer_inlet_temp", "tablet_hardness",
          "api_moisture", "granulation_temp_z", "diss_at_risk", "label_batch_id", "review_status", "is_synthetic"]

BODY = """# Fictional tablet batch features for a dissolution-risk model (LUSMID Level 3 test package)

**Everything in this package is fictional.** The tablet plant, the products (FX-P1, FX-P2), the lines, the people
(pseudonymous IDs) and the model FX-DISS-RISK were written for the LUSMID self-check tests. No real organisation,
person, product or model is described.

## Motivation

Test input for the Level 3 checks of the LUSMID self-check tool. The fictional use: order the QC review queue so a
reviewer looks first at batches whose dissolution may fail. A person makes every decision.

## Composition

One row is one fictional tablet batch: 48 rows, two products and two lines, four process features, one derived
feature, a dissolution-risk label and its verification batch. Every record is synthetic. No personal data.

## Collection

Generated by a fictional simulator (provenance.json), then split by batch into train, tune and test before any
aggregate normalisation (evidence/split.json).

## Preprocessing/cleaning/labelling

One normalisation step (z-score of granulation temperature, fitted on train only), specified before the split in
evidence/preprocessing.json. Labels come from fictional dissolution results and are verified by a second analyst
(evidence/labels.json).

## Uses

Software tests of the self-check tool.

### Known biases

Forty-eight hand-made rows with an even product and line mix; no real process variation is shown. Rare high API
moisture appears in four batches only.

Not for:
- any real batch decision
- training or testing a real model

## Distribution

Public, CC BY 4.0. Nothing in it came from a real source.

## Maintenance

Maintained with the test suite (tests/helpers_l3.py); changes follow the code history.
"""


def _card():
    fm = ["---", 'pretty_name: "Fictional tablet batch features (LUSMID L3 test)"', "license: cc-by-4.0",
          "tags: [tabular, synthetic]", f"lusmid_spec: {SPEC}", 'lusmid_level_claimed: "3"',
          "lusmid_author_role: data_owner", "lusmid_reviewer_role: qa_reviewer", "lusmid_review_date: 2026-12-08",
          "---", ""]
    return ("\n".join(fm) + BODY).encode("utf-8")


def _rows():
    """48 batches: products FX-P1/FX-P2 x lines L1/L2, 12 each; k 0-5 train, 6-7 tune, 8-11 test. No RNG."""
    rows, n = [], 0
    for p_i, prod in enumerate(("FX-P1", "FX-P2")):
        for l_i, line in enumerate(("L1", "L2")):
            for k in range(12):
                n += 1
                gt = 55.0 + p_i * 2 + l_i + (k % 5) * 0.8
                dt_ = 70.0 + l_i * 3 + (k % 4) * 1.1
                hard = 95.0 + p_i * 10 + (k % 6) * 2.5
                moist = 1.2 + (k % 7) * 0.15 + (1.3 if k == 11 else 0.0)
                split = "train" if k < 6 else ("tune" if k < 8 else "test")
                rows.append({"batch_id": f"FX-B-{n:04d}", "product_id": prod, "line_id": line,
                             "granulation_temp": round(gt, 2), "dryer_inlet_temp": round(dt_, 2),
                             "tablet_hardness": round(hard, 2), "api_moisture": round(moist, 2),
                             "diss_at_risk": moist > 2.0 or hard > 115.0, "k": k, "split": split,
                             "label_batch_id": "LB-TEST-01" if split == "test" else "LB-DEV-01"})
    return rows


def _fmt(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def _ptr(rid, kind, doc, **kw):
    p = {"ref_id": rid, "kind": kind, "system": QMS_SYSTEM, "document_id": doc, "version": "1",
         "retrieved_at": RETRIEVED, "attested_by": ENGINEER}
    p.update(kw)
    return p


def _l3_full(criticality="critical"):
    """(files, docs, desc, rows) of the full Level 3 package (dataset_role full, research, no HITL)."""
    files, docs = {}, {}
    rows = _rows()
    train = [r for r in rows if r["split"] == "train"]
    mu = statistics.mean(r["granulation_temp"] for r in train)
    sd = statistics.pstdev(r["granulation_temp"] for r in train)
    for r in rows:
        r["granulation_temp_z"] = round((r["granulation_temp"] - mu) / sd, 4)
        r["review_status"] = "approved"
        r["is_synthetic"] = True
    data_rows = [[_fmt(r[h]) for h in HEADER] for r in rows]
    raw_header = [h for h in HEADER if h != "granulation_temp_z"]
    raw = csv_bytes(raw_header, [[_fmt(r[h]) for h in raw_header] for r in rows])
    data = csv_bytes(HEADER, data_rows)
    path = f"data/{TABLE}.csv"
    files[path] = data
    codelist = csv_bytes(["code", "label", "final", "version"],
                         [["entered", "Entered, not reviewed", "false", "2026.1.0"],
                          ["reviewed", "Second-person reviewed", "true", "2026.1.0"],
                          ["approved", "Approved", "true", "2026.1.0"]])
    files["codelists/review_status.csv"] = codelist
    files["README.md"] = _card()

    refs = [
        _ptr("ref-gen-log-01", "audit_trail_export", "FX-SIM-LOG-2026-10-06"),
        _ptr("ref-iu-master-01", "approval", "FX-IU-0007", approved_at="2026-10-05T10:00:00+00:00",
             sha256=sha(b"fictional intended-use approval record FX-IU-0007 v1")),
        _ptr("ref-lab-master-01", "approval", "FX-LAB-0003", approved_at="2026-10-08T16:00:00+00:00",
             sha256=sha(b"fictional label approval record FX-LAB-0003 v1")),
        _ptr("ref-qa-scope-01", "approval", "FX-QA-SCOPE-0011", approved_at="2026-10-02T09:00:00+00:00",
             sha256=sha(b"fictional QA scope decision FX-QA-SCOPE-0011")),
        _ptr("ref-risk-01", "approval", "FX-RA-0021", approved_at="2026-10-02T11:00:00+00:00",
             sha256=sha(b"fictional risk assessment FX-RA-0021")),
        _ptr("ref-sme-memo-01", "approval", "FX-SME-MEMO-0004", approved_at="2026-10-04T15:00:00+00:00",
             sha256=sha(b"fictional SME memo FX-SME-MEMO-0004")),
        _ptr("ref-label-sop-01", "sop", "FX-SOP-LAB-01"),
        _ptr("ref-labeller-qual-01", "verification_record", "FX-TRN-QC-2026"),
        _ptr("ref-syn-just-01", "approval", "FX-SYN-JUST-0001", approved_at="2026-10-01T09:00:00+00:00",
             sha256=sha(b"fictional synthetic-data justification FX-SYN-JUST-0001")),
        _ptr("ref-hitl-sop-01", "sop", "FX-SOP-HITL-01"),
        _ptr("ref-diss-method-01", "validation_report", "FX-VAL-DISS-01"),
    ]
    docs["evidence/refs.json"] = {"$schema": REFS_SCHEMA, "refs": refs}

    docs["evidence/intended_use.json"] = {
        "$schema": S + "intended_use.schema.json",
        "context_of_use": "Order the QC review queue of fictional tablet batches; a QC reviewer decides every batch",
        "question_of_interest": "Which batches may fail dissolution and should be reviewed first?",
        "decision_supported": "Review order only; release and rejection stay with the QC reviewer",
        "criticality": criticality, "criticality_ref": "ref-qa-scope-01", "risk_assessment_ref": "ref-risk-01",
        # CODE01-B CC-20: the dissolution-risk model, a frozen gradient-boosting model (ml_classical, static) that
        # decides (R6-25, Table 6.13.1-A)
        "model_components": [{"model_family": "ml_classical", "model_class": "static_deterministic",
                              "role": "decision"}],
        "sample_space": {"common": ["API moisture 1.2 to 2.1 %", "tablet hardness 95 to 120 N"],
                         "rare": ["API moisture above 2.5 %"],
                         "limitations": ["two products and two lines only"],
                         "erroneous_or_biased": ["hardness tester drift above 2 N"]},
        "subgroups": [
            {"id": "product", "definition": "Fictional product code", "min_test_n": 6,
             "rationale_ref": "ref-sme-memo-01"},
            {"id": "line", "definition": "Fictional compression line", "min_test_n": 6,
             "rationale_ref": "ref-sme-memo-01"}],
        "human_in_the_loop": {"declared": False,
                              "description": "A QC reviewer sees the model's flag and decides every batch",
                              "operator_monitoring_ref": "ref-hitl-sop-01"},
        "input_features": list(FEATURES),
        "sme_approver": SME, "approved_at": "2026-10-05T10:00:00+00:00",
        "master": {"ref_id": "ref-iu-master-01"},
    }
    docs["evidence/labels.json"] = {
        "$schema": S + "labels.schema.json",
        "procedure_ref": "ref-label-sop-01", "labeller_qualification_ref": "ref-labeller-qual-01",
        "labels": [{
            "field": f"{TABLE}.diss_at_risk", "batch_field": f"{TABLE}.label_batch_id",
            "verification_method": "lab_test",
            "batches": [
                {"id": "LB-DEV-01", "labellers": [LABELLER], "verifiers": [VERIFIER],
                 "verified_at": "2026-10-08T12:00:00+00:00", "equipment_ref": "ref-diss-method-01"},
                {"id": "LB-TEST-01", "labellers": [LABELLER, LABELLER2], "verifiers": [VERIFIER],
                 "verified_at": "2026-10-08T15:00:00+00:00", "equipment_ref": "ref-diss-method-01",
                 "agreement": {"statistic": "cohen_kappa", "value": 0.92, "raters": 2}}]}],
        "master": {"ref_id": "ref-lab-master-01"},
    }
    splits_csv = csv_bytes(["record_id", "split", "split_unit_id", "physical_object_id", "reason", "table"],
                           [[r["batch_id"], r["split"], r["batch_id"], "", "", TABLE] for r in rows])
    files["evidence/splits.csv"] = splits_csv
    docs["evidence/split.json"] = {
        "$schema": S + "split.schema.json", "method": "split_before_training", "split_unit": "batch",
        "split_at": "2026-10-10T09:00:00+00:00", "seed": 20261010, "code_hash": COMMIT[:12],
        "selection_rationale": "Stratified by product and line so every combination is in each split; one record "
                               "is one batch, so no batch is in two splits",
        "dataset_hash": list_hash([(path, sha(data))]), "tables": [TABLE]}
    docs["evidence/preprocessing.json"] = {
        "$schema": S + "preprocessing.schema.json", "specified_at": "2026-10-09T14:00:00+00:00",
        "rationale": "Granulation temperature is centred on the training data so the model sees the same scale as in "
                     "routine use; parameters are fitted on train only",
        "steps": [{"id": "pre-01", "kind": "normalisation", "parameters": {"method": "z-score", "fitted_on": "train",
                                                                          "mean": round(mu, 6), "sd": round(sd, 6)},
                   "code_hash": COMMIT[:12], "activity": "act-normalise-01",
                   "fields": [f"{TABLE}.granulation_temp_z"]}]}
    sim = {"id": "svc-sim-01", "kind": "system", "role": "generator"}
    splitter = {"id": "svc-split-01", "kind": "system", "role": "splitter"}
    docs["provenance.json"] = {
        "$schema": S + "provenance.schema.json",
        "activities": [
            {"id": "act-generate-01", "activity_type": "other", "run_id": "run-2026-10-06-01",
             "started_at": "2026-10-06T09:00:00+00:00", "ended_at": "2026-10-06T09:04:00+00:00",
             "code": {"repo_commit": COMMIT}, "parameters": {"batches": len(rows), "products": 2, "lines": 2},
             "agents": [sim],
             "used": [{"entity": "fx-simulator-config-v3", "source_system_id": "sim:FX-SIM-03",
                       "extraction_method": "report_export", "original_medium": "electronic",
                       "record_status": "derived_extract", "row_count": len(rows)}],
             "generated": [{"entity": "raw/batch_features_raw.csv", "sha256": sha(raw), "row_count": len(rows)},
                           {"entity": "codelists/review_status.csv", "sha256": sha(codelist), "row_count": 3}],
             "synthetic": {"generator": "fictional deterministic batch simulator FX-SIM 3",
                           "justification_ref": "ref-syn-just-01", "generative_ai": False,
                           "content": "records_and_labels"}},
            {"id": "act-split-01", "activity_type": "other", "run_id": "run-2026-10-10-01",
             "started_at": "2026-10-10T09:00:00+00:00", "ended_at": "2026-10-10T09:00:05+00:00",
             "code": {"repo_commit": COMMIT}, "parameters": {"seed": 20261010, "unit": "batch"},
             "agents": [dict(splitter)],
             "used": [{"entity": "raw/batch_features_raw.csv", "sha256": sha(raw)}],
             "generated": [{"entity": "evidence/splits.csv", "sha256": sha(splits_csv), "row_count": len(rows)}]},
            {"id": "act-normalise-01", "activity_type": "derivation", "run_id": "run-2026-10-11-01",
             "started_at": "2026-10-11T09:00:00+00:00", "ended_at": "2026-10-11T09:00:02+00:00",
             "code": {"repo_commit": COMMIT}, "parameters": {"method": "z-score", "fitted_on": "train"},
             "agents": [dict(splitter)],
             "used": [{"entity": "raw/batch_features_raw.csv", "sha256": sha(raw)},
                      {"entity": "evidence/splits.csv", "sha256": sha(splits_csv)}],
             "generated": [{"entity": path, "sha256": sha(data), "row_count": len(rows)}]}],
        "transfer": {"method": "file_copy", "source_count": len(rows), "package_count": len(rows),
                     "excluded_count": 0,
                     "control_totals": {"before": sha(raw), "after": list_hash([(path, sha(data))]), "kind": "sha256"},
                     "audit_trail_ref": "ref-gen-log-01"}}

    col = {h: [r[i] for r in data_rows] for i, h in enumerate(HEADER)}
    splits = ("train", "tune", "test")
    by_sub = [{"subgroup": sg, "value": v, "split": s,
               "n": sum(1 for r in rows if r[c] == v and r["split"] == s)}
              for sg, c in (("product", "product_id"), ("line", "line_id"))
              for v in sorted({r[c] for r in rows}) for s in splits]
    docs["quality.json"] = {
        "$schema": S + "quality.schema.json",
        "claims": [
            claim("q-l3-01", TABLE, "batch_id", "uniqueness", measure("uniqueness", col["batch_id"]), 1.0),
            claim("q-l3-02", TABLE, "tablet_hardness", "completeness",
                  measure("completeness", col["tablet_hardness"]), 1.0),
            claim("q-l3-03", TABLE, "product_id", "code_validity",
                  measure("code_validity", col["product_id"], allowed={"FX-P1", "FX-P2"}), 1.0)],
        "coverage": {
            "by_split": {s: sum(1 for r in rows if r["split"] == s) for s in splits}, "by_subgroup": by_sub,
            "rare_variations": [{"variation": "API moisture above 2.5 %",
                                 "n_by_split": {s: sum(1 for r in rows if r["split"] == s and r["api_moisture"] > 2.5)
                                                for s in splits}}],
            "class_balance": [{"field": f"{TABLE}.diss_at_risk", "split": s,
                               "counts": {"true": sum(1 for r in rows if r["split"] == s and r["diss_at_risk"]),
                                          "false": sum(1 for r in rows if r["split"] == s and not r["diss_at_risk"])}}
                              for s in splits],
            "sample_size_rationale": "Each product and each line has 8 test batches against the SME target of 6 "
                                     "(FX-SME-MEMO-0004); the fictional set is small by design",
            "rationale_ref": "ref-sme-memo-01"}}
    feats = []
    for f in FEATURES:
        xs = [r[f] for r in train]
        lo, hi = min(xs), max(xs)
        step = (hi - lo) / 4 or 1.0
        edges = [round(lo + i * step, 4) for i in range(5)]
        counts = [sum(1 for x in xs if edges[i] <= x < edges[i + 1] or (i == 3 and x == edges[4])) for i in range(4)]
        feats.append({"feature": f, "field": f"{TABLE}.{f}", "kind": "numeric",
                      "distribution": {"n": len(xs), "bins": edges, "counts": counts,
                                       "mean": round(statistics.mean(xs), 4), "sd": round(statistics.pstdev(xs), 4),
                                       "min": lo, "max": hi},
                      "drift_metrics": [{"metric": "psi", "threshold": 0.2}]})
    docs["evidence/monitoring_baseline.json"] = {
        "$schema": S + "monitoring_baseline.schema.json", "method": "4-bin histogram on train; PSI per feature",
        "computed_at": "2026-10-11T10:00:00+00:00", "computed_from_splits": ["train"], "features": feats}
    files["evidence/model_bindings.csv"] = csv_bytes(
        ["model_id", "model_version", "dataset_version", "package_hash", "splits_used", "training_started_at",
         "training_ended_at", "bound_at"],
        [[MODEL_ID, MODEL_VERSION, DATASET_VERSION, "self", "train;tune", "2026-10-12T09:00:00+00:00",
          "2026-10-12T15:00:00+00:00", "2026-10-12T15:10:00+00:00"]])
    files["evidence/test_events.csv"] = csv_bytes(
        ["used_at", "model_id", "model_version", "purpose"],
        [["2026-10-20T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"]])

    fields = [
        fld("batch_id", "string", "Fictional batch identifier"),
        fld("product_id", "string", "Fictional product code", categories=["FX-P1", "FX-P2"],
            **{"lusmid:subgroup": "product"}),
        fld("line_id", "string", "Fictional compression line", categories=["L1", "L2"],
            **{"lusmid:subgroup": "line"}),
        fld("granulation_temp", "number", "Granulation temperature", **{"lusmid:unit": "Cel"}),
        fld("dryer_inlet_temp", "number", "Dryer inlet air temperature", **{"lusmid:unit": "Cel"}),
        fld("tablet_hardness", "number", "Mean tablet hardness", **{"lusmid:unit": "N"}),
        fld("api_moisture", "number", "API moisture content", **{"lusmid:unit": "%"}),
        derived("granulation_temp_z", "number", "Granulation temperature, z-score fitted on train",
                "act-normalise-01", **{"lusmid:unit": "1"}),
        fld("diss_at_risk", "boolean", "Label: dissolution at risk (from fictional dissolution results)"),
        fld("label_batch_id", "string", "Verification batch of the label (evidence/labels.json)"),
        fld("review_status", "string", "Review state (code list codelists/review_status.csv, R6-06a)",
            **{"lusmid:vocabulary": "codelists/review_status.csv"}),
        fld("is_synthetic", "boolean", "Always true: every record is fictional (R6-34)"),
    ]
    fk_rs = {"fields": ["review_status"], "reference": {"resource": "review_status", "fields": ["code"]}}
    res = [table(TABLE, path, fields, ["batch_id"], "Fictional tablet batches, one row per batch",
                 extra={"foreignKeys": [fk_rs]}),
           table("review_status", "codelists/review_status.csv",
                 [fld("code", "string", "Review state code"), fld("label", "string", "Meaning"),
                  fld("final", "boolean", "True when the state is final (R6-06a)"),
                  fld("version", "string", "Code list version")],
                 ["code"], "Code list of review states", role="codelist"),
           evidence("refs", "evidence/refs.json", "Pointers used in this package (fictional)"),
           evidence("provenance", "provenance.json", "Provenance of every resource (clause 9)"),
           evidence("quality", "quality.json", "Quality claims and coverage (clause 10, R6-30)"),
           evidence("intended_use", "evidence/intended_use.json", "Intended use (R6-25)"),
           evidence("split", "evidence/split.json", "Split design (R6-28)"),
           evidence("splits", "evidence/splits.csv", "Split assignment per record (R6-27)", "text/csv"),
           evidence("labels", "evidence/labels.json", "Label procedure and verification (R6-33)"),
           evidence("preprocessing", "evidence/preprocessing.json", "Pre-specified pre-processing (R6-35)"),
           evidence("monitoring_baseline", "evidence/monitoring_baseline.json", "Drift baseline (R6-36)"),
           evidence("model_bindings", "evidence/model_bindings.csv", "Model bindings (R6-37)", "text/csv"),
           evidence("test_events", "evidence/test_events.csv", "Test-split uses (R6-45a)", "text/csv"),
           {"name": "readme", "path": "README.md", "lusmid:role": "card", "mediatype": "text/markdown"},
           view("dcat", "dcat.jsonld", "application/ld+json", "DCAT-AP 3.0.1 view generated by lusmid build (5.8.3)")]
    res[0]["lusmid:synthetic"] = True
    desc = {
        "$schema": PROFILE,
        "name": "lusmid-l3-test-fictional-dissolution-risk",
        "title": "Fictional tablet batch features for a dissolution-risk model (LUSMID Level 3 test package)",
        "description": "Fictional research package for the LUSMID Level 3 self-check tests. Synthetic.",
        "homepage": "https://example.org/lusmid-tests/fictional-dissolution-risk",
        "contributors": [{"title": "LUSMID test suite (fictional publisher)", "roles": ["creator"]}],
        "lusmid": {
            "spec": SPEC, "level_claimed": "3", "profiles": [], "record_class": "research",
            "access": "public", "personal_data": "none", "licences": [{"name": "CC-BY-4.0"}],
            "dataset_version": DATASET_VERSION, "frozen": True, "regulatory_baseline": BASELINE,
            "created_at": "2026-12-08T09:00:00+00:00", "synthetic_example": True, "dataset_role": "full",
            "external_anchor": {"kind": "doi_record", "doi": "10.0000/lusmid-test.fictional-diss-risk.v1",
                                "uri": "https://example.org/lusmid-tests/doi/fictional-diss-risk-v1"},
        },
        "resources": res,
        "keywords": ["fictional", "tablet", "dissolution", "lusmid test"],
        "lusmid:dcat": {
            "theme": [{"code": "HEAL", "label": "Health"}],
            "spatial": [{"iri": "https://example.org/lusmid-tests/place/fictional-region-x",
                         "bbox": "POLYGON((0 0, 1 0, 1 1, 0 1, 0 0))", "centroid": "POINT(0.5 0.5)"}],
            "temporal": {"start": "2026-10-06", "end": "2026-10-11"},
            "publisher_type": "NonProfitOrganisation",
            "contact_point": {"name": "LUSMID test suite contact (fictional)",
                              "url": "https://example.org/lusmid-tests/contact"},
            "availability": "STABLE",
            "licence_types": {"CC-BY-4.0": "Attribution"},
        },
    }
    return files, docs, desc, rows


# ---- module C (re-derived from tests/helpers_l3c.py with the P45 and P46 extensions) ------------------------------

TESTER = "U-7TC41K"          # fictional test operator in the custody repository
QA_CUSTODY = "U-9QA52R"      # fictional QA person: attests no copies, has test access
DATA_SCIENTIST = "U-2DS63M"  # fictional model developer (training and tuning)
TEST_ACCESS_IDS = [TESTER, QA_CUSTODY]
DEV_IDS = [ENGINEER, DATA_SCIENTIST]
SUPPLIER_NAME = "FX Model Works (fictional supplier)"
PLAN_APPROVED = "2026-10-15T09:00:00+00:00"
FIRST_USE = "2026-10-20T10:00:00+00:00"
RETAIN_UNTIL = "2036-12-31"
THRESHOLD = 0.5
USAGE_HEADER = ["used_at", "purpose", "model_id", "model_version", "user_id", "run_ref", "outcome", "deviation_ref"]
PRED_COLUMNS = ["record_id", "model_id", "model_version", "prediction", "confidence", "threshold", "decision",
                "attribution_ref"]
MODEL_SHA = sha(f"fictional model artefact {MODEL_ID} {MODEL_VERSION}".encode())
CRITICAL_USE = {
    "context_of_use": "Decide which fictional low-risk tablet batches may skip the dissolution test (fictional use)",
    "question_of_interest": "Is a fictional batch low enough in dissolution risk to skip the dissolution test?",
    "decision_supported": "Skip or run the dissolution test for a fictional batch; the model's decision is applied "
                          "without a person reviewing each batch (direct impact on product quality: critical)",
}


def module_c_refs(supplier):
    """Module C pointers (fictional) added to evidence/refs.json of the full package before sealing."""
    refs = [
        _ptr("ref-custody-acl-01", "access_control_list", "FX-CUST-ACL-01"),  # CODE01-B CC-26
        _ptr("ref-custody-access-log-01", "access_log", "FX-CUST-ACCESS-LOG"),
        _ptr("ref-custody-change-log-01", "audit_trail_export", "FX-CUST-CHANGE-LOG"),
        _ptr("ref-access-test-ids-01", "access_log", "FX-CUST-ACCESS-EXPORT-TEST",
             sha256=level3c.id_list_sha256(TEST_ACCESS_IDS)),
        _ptr("ref-access-dev-ids-01", "access_log", "FX-DEV-ACCESS-EXPORT", sha256=level3c.id_list_sha256(DEV_IDS)),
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
            _ptr("ref-sup-access-terms-01", "approval", "FX-SUP-CONTRACT-ACCESS",
                 approved_at="2026-09-01T09:00:00+00:00", sha256=sha(b"fictional supplier contract evidence-access terms")),
            _ptr("ref-sup-exit-01", "approval", "FX-SUP-CONTRACT-EXIT", approved_at="2026-09-01T09:00:00+00:00",
                 sha256=sha(b"fictional supplier contract data exit strategy")),
        ]
    # P45 extension: a deviation, a change control and a justification of an unused test record (unused by the good
    # set); P46 extension: the QMS record of the model artefact (its sha256 is the configuration hash of the model)
    # and a retained-sample store
    refs += [
        _ptr("ref-deviation-01", "deviation", "FX-DEV-2026-0101"),
        _ptr("ref-change-control-01", "change_control", "FX-CC-2026-0042", approved_at="2026-11-02T09:00:00+00:00",
             sha256=sha(b"fictional change control FX-CC-2026-0042 v1")),
        _ptr("ref-unused-just-01", "approval", "FX-JUST-UNUSED-01", approved_at="2026-10-19T09:00:00+00:00",
             sha256=sha(b"fictional QA justification for an unused test record FX-JUST-UNUSED-01")),
        _ptr("ref-model-artefact-01", "verification_record", "FX-MODEL-ARTEFACT-DISS-RISK-1.0.0", sha256=MODEL_SHA),
        _ptr("ref-phys-store-01", "verification_record", "FX-RETAINED-SAMPLE-STORE-01"),
    ]
    return refs


class Member:
    """One member's additions before writing: files {rel: bytes}, docs {rel: JSON}, resources (listed when their
    path is not yet in the descriptor), remove (deleted and unlisted), desc (the member's descriptor)."""

    def __init__(self, root):
        self.root = root
        with open(os.path.join(root, "datapackage.json"), encoding="utf-8") as f:
            self.desc = json.load(f)
        self.files, self.docs, self.resources, self.remove = {}, {}, [], []

    def read(self, rel):
        """Bytes of a file as it will be written (draft bytes or docs first, else the sealed file on disk)."""
        if rel in self.files:
            return self.files[rel]
        if rel in self.docs:
            return json_bytes(self.docs[rel])
        with open(os.path.join(self.root, *rel.split("/")), "rb") as f:
            return f.read()

    def file_sha(self, rel):
        return sha(self.read(rel))


class SetDraft:
    def __init__(self, dev_root, test_root):
        self.dev, self.test = Member(dev_root), Member(test_root)
        self.notes = {}


def usage_csv(rows):
    return csv_bytes(USAGE_HEADER, [[r.get(h, "") for h in USAGE_HEADER] for r in rows])


def usage_row(used_at=FIRST_USE, purpose="acceptance_test", run_ref="FX-RUN-AT-0001", outcome="pass",
              deviation_ref=""):
    return {"used_at": used_at, "purpose": purpose, "model_id": MODEL_ID, "model_version": MODEL_VERSION,
            "user_id": TESTER, "run_ref": run_ref, "outcome": outcome, "deviation_ref": deviation_ref}


def prediction_rows(test_rows):
    """One fictional prediction per test record; low confidence -> undecided (R6-47)."""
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


def predictions_parquet(rows, columns=None):
    import pyarrow as pa
    import pyarrow.parquet as pq
    cols = list(columns or PRED_COLUMNS)
    extra = [c for r in rows for c in r if c not in cols]
    cols = cols + sorted(set(extra), key=extra.index)
    types = {"prediction": pa.float64(), "confidence": pa.float64(), "threshold": pa.float64()}
    t = pa.table({c: pa.array([r.get(c) for r in rows], type=types.get(c, pa.string())) for c in cols})
    buf = io.BytesIO()
    pq.write_table(t, buf, compression="NONE")
    return buf.getvalue()


def set_usage(s, rows):
    """The authoritative log in the sealed test package and the byte-identical copy in the development package."""
    s.test.files[level3c.TEST_USAGE_LOG] = s.dev.files[level3c.TEST_USAGE_LOG] = usage_csv(rows)


def module_c(s, supplier):
    n = s.notes
    set_usage(s, [usage_row()])
    preds = prediction_rows([r for r in n["rows"] if r["split"] == "test"])
    n["prediction_rows"] = preds
    s.test.files[level3c.PREDICTIONS] = predictions_parquet(preds)
    s.test.resources += [
        evidence("test_usage_log", level3c.TEST_USAGE_LOG, "Test-split usage log exported from the controlled "
                 "repository (R6-45; fictional)", "text/csv"),
        evidence("predictions", level3c.PREDICTIONS, "Predictions on every test record (R6-47; fictional)",
                 "application/vnd.apache.parquet")]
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
    trig = [("source_system", "fictional batch simulator FX-SIM 3"), ("input_source", f"table {TABLE}"),
            ("equipment", "fictional hardness tester HT-2"), ("preprocessing_code", f"commit {COMMIT[:12]}"),
            ("labelling_procedure", "FX-SOP-LAB-01"), ("dataset_version", DATASET_VERSION)]
    s.dev.docs[level3c.CHANGE_TRIGGERS] = {
        "$schema": S + "change_triggers.schema.json",
        "triggers": [{"id": f"trg-{i:02d}", "category": c, "subject": subj, "procedure_ref": "ref-retest-sop-01"}
                     for i, (c, subj) in enumerate(trig, 1)],
        "configuration_hashes": {
            "model": {"model_id": MODEL_ID, "model_version": MODEL_VERSION, "sha256": MODEL_SHA},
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
        evidence("custody", level3c.CUSTODY, "Custody of the sealed test package (R6-44; fictional)"),
        evidence("test_usage_log", level3c.TEST_USAGE_LOG, "Copy of the custody repository's usage log (R6-45)",
                 "text/csv"),
        evidence("test_plan_ref", level3c.TEST_PLAN_REF, "Approved test plan bound to the sealed hash (R6-46)"),
        evidence("change_triggers", level3c.CHANGE_TRIGGERS, "Change triggers and configuration hashes (R6-49)"),
        evidence("retention", level3c.RETENTION, "Retention of the test evidence, class ai_test_evidence (R6-15)")]
    if supplier:
        s.dev.docs[level3c.SUPPLIER_EVIDENCE] = {
            "$schema": S + "supplier_evidence.schema.json", "supplier": SUPPLIER_NAME,
            "training_documentation_ref": "ref-sup-train-doc-01", "tuning_documentation_ref": "ref-sup-tune-doc-01",
            "test_documentation_ref": "ref-sup-test-doc-01", "review_date": "2026-10-14", "reviewed_by": QA_CUSTODY,
            "evidence_access_terms_ref": "ref-sup-access-terms-01", "data_exit_strategy_ref": "ref-sup-exit-01"}
        s.dev.resources.append(evidence("supplier_evidence", level3c.SUPPLIER_EVIDENCE,
                                        "Supplier evidence (R6-50; fictional supplier)"))


def apply(m):
    """Write a member's draft files, update its descriptor and rebuild it."""
    for rel in m.remove:
        p = os.path.join(m.root, *rel.split("/"))
        if os.path.isfile(p):
            os.remove(p)
    res = [r for r in m.desc.get("resources") or [] if not (isinstance(r, dict) and r.get("path") in m.remove)]
    listed = {r.get("path") for r in res if isinstance(r, dict)}
    at = next((i for i, r in enumerate(res) if isinstance(r, dict) and r.get("lusmid:role") in ("card", "view")),
              len(res))
    res[at:at] = [r for r in m.resources if r.get("path") not in listed]
    m.desc["resources"] = res
    write_files(m.root, m.files, m.docs, m.desc)
    build(m.root, strict=True)


BOUND = {"ref-iu-master-01": "evidence/intended_use.json", "ref-lab-master-01": "evidence/labels.json",
         "ref-custody-master-01": level3c.CUSTODY, "ref-test-plan-01": level3c.TEST_PLAN_REF}


def qms_rows(s):
    """A QMS row for every pointer of the development package's refs.json; the decision-file masters bind the
    files' sha256 in both members (R6-13)."""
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


QMS_META = {"$schema": S + "qms_index_meta.schema.json", "source_system": QMS_SYSTEM,
            "exported_at": "2026-12-08T08:00:00+00:00", "exported_by": ENGINEER, "export_interface_ref": "ref-gen-log-01"}


def stage(base, supplier):
    """Build the full Level 3 package (critical use, module C pointers) in base/full and seal it into base/dev and
    base/test with `lusmid seal`. Returns the data rows."""
    files, docs, desc, rows = _l3_full("critical")
    iu = docs["evidence/intended_use.json"]
    iu.update(CRITICAL_USE)
    iu["model_supplier"] = ({"regulated_user": False, "supplier": SUPPLIER_NAME} if supplier
                            else {"regulated_user": True})
    docs["evidence/refs.json"]["refs"].extend(module_c_refs(supplier))
    docs["evidence/use_gate.json"] = gate_docs.filled(1, gmp=True, who=SME, ref="ref-qa-scope-01")
    desc["resources"].insert(-2, evidence("use_gate", "evidence/use_gate.json", "Use gate answers (R6-52)"))
    full = os.path.join(base, "full")
    os.makedirs(full)
    write_files(full, files, docs, desc)
    build(full, strict=True)
    seal_set(full, os.path.join(base, "dev"), os.path.join(base, "test"))
    return rows


def make_set(stage_dir, rows, folder, qms_path, supplier, mutate=None):
    """A FICTIONAL package set in folder/dev and folder/test, built from the sealed stage, with its QMS index at
    qms_path (+ .meta.json). `mutate(s)` edits the SetDraft before the module C files are written."""
    for part in ("dev", "test"):
        shutil.copytree(os.path.join(stage_dir, part), os.path.join(folder, part))
    s = SetDraft(os.path.join(folder, "dev"), os.path.join(folder, "test"))
    s.notes.update(rows=copy.deepcopy(rows), sealed_hash=level3c.sealed_hash(load(s.test.root)),
                   test_ids=[r["batch_id"] for r in rows if r["split"] == "test"], supplier=supplier)
    module_c(s, supplier)
    if mutate:
        mutate(s)
    apply(s.test)
    apply(s.dev)
    write_qms(qms_path, qms_rows(s))
    with open(os.path.splitext(qms_path)[0] + ".meta.json", "wb") as f:
        f.write(json_bytes(QMS_META))
    return s


# ---- one mutation per check ---------------------------------------------------------------------------------------

def m_sep01(s):
    """The development package's descriptor names a sealed test batch ID in its description (CODE01-B CC-21: the
    development package carries no test manifest any more, so this mutation replaces the stale-manifest one)."""
    tid = s.notes["test_ids"][0]
    s.dev.desc["description"] = (s.dev.desc.get("description") or "") + f" Re-run requested for batch {tid}."


def m_cus01(s):
    s.dev.docs[level3c.CUSTODY]["no_copies_attestation"]["attested_by"] = "svc-split-01"  # a declared system account


def m_ind01(s):
    # one more ID typed into the list: it is no longer the export the access_log pointer binds by sha256
    s.dev.docs[level3c.CUSTODY]["development_ids"]["ids"].append("U-1HE27Q")


def m_log01(s):
    set_usage(s, [usage_row(), usage_row(used_at="2026-10-22T14:00:00+00:00", purpose="performance_review",
                                         run_ref="FX-RUN-PR-0001", outcome="pass")])


def m_tpl01(s):
    s.dev.docs[level3c.TEST_PLAN_REF]["sealed_test_package_hash"] = sha(b"fictional earlier sealing of the test data")


def m_tpl02(s):
    plan = s.dev.docs[level3c.TEST_PLAN_REF]
    plan["acceptance_criteria"] = [c for c in plan["acceptance_criteria"] if c["subgroup"] != "line"]


def m_prd01(s):
    s.test.files[level3c.PREDICTIONS] = predictions_parquet(s.notes["prediction_rows"][:-1])


def m_dev01(s):
    set_usage(s, [usage_row(outcome="fail")])


def m_chg01(s):
    s.dev.docs[level3c.CHANGE_TRIGGERS]["configuration_hashes"]["preprocessing"]["sha256"] = "0" * 64


def m_ret01(s):
    s.dev.docs[level3c.RETENTION]["entries"][0]["last_restore_test"] = "2025-06-30"  # + 365 days < 2026-12-08


def m_sup01(s):
    del s.dev.docs[level3c.SUPPLIER_EVIDENCE]["data_exit_strategy_ref"]


GOOD = [("good", False, "in-house model (intended_use model_supplier.regulated_user true): P3C-SUP-01 not in scope"),
        ("good_supplier", True, "fictional outside model supplier with evidence/supplier_evidence.json")]

# (check, outside supplier, what is broken, mutation)
MUTATIONS = [
    ("P3C-SEP-01", False, "the development package's descriptor names a test batch ID of the sealed test package",
     m_sep01),
    ("P3C-CUS-01", False, "the no-copies attestation is signed by a system account, not an individual", m_cus01),
    ("P3C-IND-01", False, "the development ID list has an ID typed in: it is not the export the access_log pointer "
                          "binds by sha256 (hand-entered)", m_ind01),
    ("P3C-LOG-01", False, "the custody log records a use of the test split (performance_review) that the loader "
                          "never recorded in test_events.csv (does not reconcile)", m_log01),
    ("P3C-TPL-01", False, "the test plan binds another sealed hash than the sealed test package's (dataset changed "
                          "since approval, no change-control pointer)", m_tpl01),
    ("P3C-TPL-02", False, "the line subgroup has no acceptance-criterion pointer", m_tpl02),
    ("P3C-PRD-01", False, "one test record has no prediction row and no justified unused entry", m_prd01),
    ("P3C-DEV-01", False, "the acceptance-test run failed and has no deviation pointer", m_dev01),
    ("P3C-CHG-01", False, "the recorded pre-processing configuration hash does not match the current file", m_chg01),
    ("P3C-RET-01", False, "the last restore test of the test evidence is overdue (2025-06-30 + 365 days, before the "
                          "package date 2026-12-08)", m_ret01),
    ("P3C-SUP-01", True, "outside supplier: supplier_evidence.json has no data exit strategy pointer (incomplete)",
     m_sup01),
]

# Co-failures the spec makes unavoidable: {check id: (other failing ids, other warning ids, reason)}. Keep this rare.
CO_FAILURES = {}

# Checks that need the sealed test package: not-run in a run without --custody-env (R4-19, R15-05). P3-SPL-04 runs
# on the whole set in the development package's custody run (P53-B4).
NEEDS_CUSTODY = ["P3-SPL-04", "P3C-DEV-01", "P3C-LOG-01", "P3C-PRD-01", "P3C-SEP-01", "P3C-TPL-01"]


# Checks that are not-run in every run of a development package and do not block (CODE01-B CC-22, R4-18): the
# development-versus-test comparison runs in P3C-SEP-01 of the custody run.
DEV_NOT_RUN = ["P3-LEAK-01"]


# ---- build --------------------------------------------------------------------------------------------------------

def _entry(run_id, fixture, check, broken, supplier, custody=True, fail=(), warn=(), not_run=(), status=None,
           would=False, members_pass=True, code=1, extra=None):
    opts = {"qms_index": f"qms/{fixture}_qms_index.csv"}
    if custody:
        opts["custody_env"] = f"fixtures/{fixture}/test"
    e = {"run": run_id, "fixture": fixture, "check": check, "broken": broken,
         "model_supplier": "outside supplier" if supplier else "in-house (regulated user)",
         "development": f"fixtures/{fixture}/dev", "options": opts,
         "expect_fail": sorted(fail), "expect_warn": sorted(warn),
         "expect_not_run": sorted(set(not_run) | set(DEV_NOT_RUN)),
         "expect_status": status, "level_confirmed": 2, "level3_would_confirm": would,
         "members_pass": members_pass if custody else None, "exit_code": code}
    e.update(extra or {})
    return e


def make(out=OUT):
    if os.path.exists(out):
        shutil.rmtree(out)
    fx, qd = os.path.join(out, "fixtures"), os.path.join(out, "qms")
    os.makedirs(fx)
    os.makedirs(qd)
    tmp = tempfile.mkdtemp(prefix="lusmid-l3c-stage-")
    entries = []
    try:
        stages = {}
        for supplier in (False, True):
            base = os.path.join(tmp, "supplier" if supplier else "inhouse")
            stages[supplier] = (base, stage(base, supplier))
        for name, supplier, what in GOOD:
            base, rows = stages[supplier]
            make_set(base, rows, os.path.join(fx, name), os.path.join(qd, f"{name}_qms_index.csv"), supplier)
            entries.append(_entry(name, name, None, None, supplier, would=True, code=0,
                                  extra={"note": what}))
            if not supplier:
                entries.append(_entry(f"{name}_no_custody", name, None, None, supplier, custody=False,
                                      not_run=NEEDS_CUSTODY, code=1,
                                      extra={"note": "no --custody-env: the checks that need the sealed test package "
                                                     "are not-run (R4-19, R15-05), so 3+C does not would-confirm; "
                                                     "P3C-RET-01 checks the development entry only and is not-run "
                                                     "when the development package declares physical test-object "
                                                     "sets (CODE01-B CC-27)"}))
        for cid, supplier, what, mutate in MUTATIONS:
            base, rows = stages[supplier]
            make_set(base, rows, os.path.join(fx, cid), os.path.join(qd, f"{cid}_qms_index.csv"), supplier, mutate)
            co, co_w, why = CO_FAILURES.get(cid, ([], [], None))
            e = _entry(cid, cid, cid, what, supplier, fail=[cid] + co, warn=co_w, status="fail", code=1)
            if co or co_w:
                e["allowed_co_failures"] = {"fail": co, "warn": co_w, "reason": why}
            entries.append(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    expected = {
        "suite_version": SUITE_VERSION,
        "note": "FICTIONAL Level 3+C (module C) fixtures (R4-17, R4-19). Each run validates the development package "
                "(claim 3+C) with --custody-env naming its sealed test package and --qms-index (paths relative to "
                "this file). Level 3 and 3+C are provisional in LUSMID 0.1: level_confirmed stays 2 and the report's "
                "level3 block gives the advisory result. The good sets would confirm 3+C (exit 0); each broken copy "
                "fails exactly its check and no other check (exit 1). A self-check result, not a certification.",
        "runs": entries}
    with open(os.path.join(out, "expected.json"), "wb") as f:
        f.write((json.dumps(expected, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return out


# ---- verify -------------------------------------------------------------------------------------------------------

def _not_run(c):
    reason = str(c.get("reason", ""))
    return c["status"] == "not-run" and not reason.startswith("not in scope") and "outside claimed level" not in reason


def outcome(rep, code):
    """The comparable outcome of one run: failing, warning and not-run checks (not-run for being out of scope or
    outside the claim left out), the level fields, members_pass and the exit code."""
    by = {c["id"]: c for c in rep["checks"]}
    return {"fail": sorted(k for k, c in by.items() if c["status"] == "fail"),
            "warn": sorted(k for k, c in by.items() if c["status"] == "warn"),
            "not_run": sorted(k for k, c in by.items() if _not_run(c)),
            "status": {k: c["status"] for k, c in by.items()},
            "level_confirmed": rep["level_confirmed"],
            "would_confirm": (rep.get("level3") or {}).get("would_confirm"),
            "members_pass": (rep.get("set") or {}).get("members_pass"),
            "exit_code": code}


def matches(e, o):
    return (o["fail"] == e["expect_fail"] and o["warn"] == e["expect_warn"] and o["not_run"] == e["expect_not_run"]
            and (e["check"] is None or o["status"].get(e["check"]) == e["expect_status"])
            and o["level_confirmed"] == e["level_confirmed"] and o["would_confirm"] == e["level3_would_confirm"]
            and o["members_pass"] == e["members_pass"] and o["exit_code"] == e["exit_code"])


def run(out, e):
    """(report, exit code) of one expected.json run, through lusmid.cli.validate (the function the CLI calls)."""
    from lusmid.cli import validate
    from lusmid.tables import clear_cache
    clear_cache()
    o = e["options"]
    custody = os.path.join(out, o["custody_env"]) if o.get("custody_env") else None
    return validate(os.path.join(out, e["development"]), quiet=True, qms_index=os.path.join(out, o["qms_index"]),
                    custody_env=custody)


def verify(out=OUT):
    with open(os.path.join(out, "expected.json"), encoding="utf-8") as f:
        exp = json.load(f)
    rows = []
    for e in exp["runs"]:
        o = outcome(*run(out, e))
        rows.append((e["run"], e["check"] or "-", o, matches(e, o)))
    return rows


def tree(folder):
    out = {}
    for d, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, folder).replace(os.sep, "/")] = fh.read()
    return out


def main(argv):
    diff = []
    if "--check" in argv:
        tmp = tempfile.mkdtemp(prefix="lusmid-conformance-l3c-")
        try:
            built = make(os.path.join(tmp, "level3c"))
            rows = verify(built)
            got, want = tree(built), tree(OUT)
            diff = sorted(set(got) ^ set(want)) + sorted(k for k in set(got) & set(want) if got[k] != want[k])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        rows = verify(make(OUT))
    bad = [r for r in rows if not r[3]]
    for run_id, cid, o, ok in rows:
        print(f"{'ok  ' if ok else 'MISS'} {run_id:<18} expect {cid:<11} exit {o['exit_code']} would_confirm "
              f"{o['would_confirm']} members_pass {o['members_pass']} fail: {', '.join(o['fail']) or 'none'}"
              + (f" | warn: {', '.join(o['warn'])}" if o["warn"] else "")
              + (f" | not-run: {', '.join(o['not_run'])}" if o["not_run"] else ""))
    print(f"{len(rows) - len(bad)} of {len(rows)} fixture runs as expected")
    for k in diff:
        print(f"DIFF {k}")
    if "--check" in argv:
        print(f"byte-identical rebuild: {'yes' if not diff else f'no, {len(diff)} files differ'}")
    return 1 if bad or diff else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

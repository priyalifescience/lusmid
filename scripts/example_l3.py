"""Level 3 part of the fictional tablet plant example (Stage 3, P37). FICTIONAL: no real company, person or model.

The fictional AI use (non-critical, person in the loop): rank tablet batches for QC review by the risk that
dissolution at 30 minutes comes out low, so a QC reviewer looks at them first; the reviewer decides every batch.
Model FX-DISS-RISK 1.0.0 (fictional, never trained on anything real).

make_examples.make_fictional calls, in order:
  l3 = Level3(rows)                 rows = make_examples.fictional_rows()
  l3.files                          package files to add before hashing (model table, splits, bindings, ...)
  l3.refs(p)                        extra pointers, built with make_examples' pointer helper p()
  l3.activities(act, H, etl)        extra provenance activities (feature derivation, split, normalisation)
  l3.docs()                         intended_use, split, labels, monitoring_baseline (JSON objects)
  l3.preprocessing_step()           the normalisation step for evidence/preprocessing.json
  l3.coverage()                     quality.json coverage section
  l3.resources(f, derived, table)   descriptor resources (model table + Level 3 evidence)
  l3.bound(out)                     {ref_id: bound_sha256} for the QMS index (decision files, R6-13)

Timeline (all 2026-12, UTC; extraction 08:00 and pseudonymisation 09:40 come from the Level 2 example):
  12-01 09:00 intended use approved     12-08 10:00 features derived    10:30 labels verified
  10:45 labels approved                 11:00 split                     11:10 normalisation (after the split)
  11:20 monitoring baseline             12:00-14:00 training            15:00 acceptance test
  16:00-17:15 pilot review session (HITL log, six later fictional batches)  12-09 09:00 package created
"""
import csv
import hashlib
import io
import statistics

import gate_docs

TABLE = "dissolution_model_features"
PATH = f"data/{TABLE}.csv"
HEADER = ["batch_id", "product_code", "line_id", "gran_temp_actual", "dry_temp_actual", "water_pct", "yield_pct",
          "gran_temp_z", "diss_at_risk", "label_batch_id", "review_status", "recorded_at", "is_synthetic"]
FEATURES = ["gran_temp_actual", "dry_temp_actual", "water_pct", "yield_pct"]
MODEL_ID, MODEL_VERSION = "FX-DISS-RISK", "1.0.0"
DATASET_VERSION = "0.3.0+data.2026-12-08"
RECORDED_AT = "2026-12-08T11:10:00+00:00"
RISK_BELOW = 87.0  # DISS30 below this (spec limit 80) = at risk (fictional SME choice)
ANALYST_1, ANALYST_2 = "U-7Q2K9P", "U-4TR7JS"  # fictional QC analysts (as in make_examples.ANALYSTS)
QC_REVIEWER = "U-6WB3NF"
SME = "U-0RT4HJ"  # the fictional process SME (make_examples.PROD_REVIEWER) approves the intended use
COMMIT = "4e7a1c9b2d5f8a0c3e6b9d2f5a8c1e4b7d0a3f6c"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def csv_bytes(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def doc_sha(name):
    return sha(f"FICTIONAL QMS record '{name}' for the LUSMID example package".encode())


class Level3:
    def __init__(self, rows, header_of):
        """rows: fictional_rows(); header_of: {"batches": BATCH_HEADER, "phases": PHASE_HEADER, "qc": QC_HEADER}."""
        bh, ph, qh = header_of["batches"], header_of["phases"], header_of["qc"]
        gran, dry, water, diss = {}, {}, {}, {}
        for r in rows["phases"]:
            bid, up, val = r[ph.index("batch_id")], r[ph.index("unit_procedure_id")], float(r[ph.index("actual_value")])
            (gran if up == "UP-GRAN" else dry)[bid] = val
        for r in rows["qc"]:
            bid, code, val = r[qh.index("batch_id")], r[qh.index("test_code")], float(r[qh.index("result_pct")])
            if code == "WATER":
                water[bid] = val
            elif code == "DISS30":
                diss[bid] = val
        recs = []
        for b in rows["batches"]:
            bid = b[bh.index("batch_id")]
            recs.append({"batch_id": bid, "product_code": b[bh.index("product_code")], "line_id": b[bh.index("line_id")],
                         "gran_temp_actual": gran[bid], "dry_temp_actual": dry[bid], "water_pct": water[bid],
                         "yield_pct": float(b[bh.index("yield_pct")]), "diss": diss[bid],
                         "diss_at_risk": diss[bid] < RISK_BELOW})
        # stratified split by (product, line): PRD-B groups 6/1/3, PRD-A groups 12/3/5 -> 36 / 8 / 16
        groups = {}
        for r in recs:
            groups.setdefault((r["product_code"], r["line_id"]), []).append(r)
        for (prod, _line), g in groups.items():
            n_train, n_tune = (6, 1) if prod == "PRD-B" else (12, 3)
            for k, r in enumerate(g):
                r["split"] = "train" if k < n_train else ("tune" if k < n_train + n_tune else "test")
                r["label_batch_id"] = "LB-TEST-01" if r["split"] == "test" else "LB-DEV-01"
        train = [r["gran_temp_actual"] for r in recs if r["split"] == "train"]
        self.mu, self.sd = statistics.mean(train), statistics.pstdev(train)
        for r in recs:
            r["gran_temp_z"] = round((r["gran_temp_actual"] - self.mu) / self.sd, 4)
        self.recs = recs
        raw_header = [h for h in HEADER if h != "gran_temp_z"]
        self.raw = csv_bytes(raw_header, [[self._cell(r, h) for h in raw_header] for r in recs])
        self.data = csv_bytes(HEADER, [[self._cell(r, h) for h in HEADER] for r in recs])
        self.splits = csv_bytes(["record_id", "split", "split_unit_id", "physical_object_id", "reason", "table"],
                                [[r["batch_id"], r["split"], r["batch_id"], r["batch_id"], "", TABLE] for r in recs])
        self.files = {
            PATH: self.data,
            "evidence/splits.csv": self.splits,
            "evidence/model_bindings.csv": csv_bytes(
                ["model_id", "model_version", "dataset_version", "package_hash", "splits_used", "training_started_at",
                 "training_ended_at", "bound_at"],
                [[MODEL_ID, MODEL_VERSION, DATASET_VERSION, "self", "train;tune", "2026-12-08T12:00:00+00:00",
                  "2026-12-08T14:00:00+00:00", "2026-12-08T14:10:00+00:00"]]),
            "evidence/test_events.csv": csv_bytes(
                ["used_at", "model_id", "model_version", "purpose"],
                [["2026-12-08T15:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"]]),
            "evidence/hitl_log.parquet": self._hitl(),
        }

    @staticmethod
    def _cell(r, h):
        if h == "review_status":
            return "approved"
        if h == "recorded_at":
            return RECORDED_AT
        if h == "is_synthetic":
            return "true"
        v = r[h]
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, float):
            return f"{v:.4f}" if h == "gran_temp_z" else f"{v:.1f}"
        return str(v)

    @staticmethod
    def _hitl():
        import pyarrow as pa
        import pyarrow.parquet as pq
        rows = []
        for i in range(6):
            flagged = i in (0, 2, 5)
            changed = i == 3
            rows.append({"event_id": f"HITL-{i + 1:03d}", "record_id": f"FX-B{61 + i:04d}",
                         "ai_output": "at_risk" if flagged else "not_at_risk",
                         "human_decision": "review_first" if (flagged or changed) else "routine_review",
                         "human_change": "moved up: water content near the upper limit" if changed else "",
                         "reviewer": QC_REVIEWER, "decided_at": f"2026-12-08T{16 + (i * 15) // 60:02d}:"
                                                               f"{(i * 15) % 60:02d}:00+00:00"})
        cols = ["event_id", "record_id", "ai_output", "human_decision", "human_change", "reviewer", "decided_at"]
        t = pa.table({c: pa.array([r[c] for r in rows], type=pa.string()) for c in cols})
        buf = io.BytesIO()
        pq.write_table(t, buf, compression="NONE")
        return buf.getvalue()

    # ---- pointers -------------------------------------------------------------------------------------------
    def refs(self, p):
        return [
            p("ref-ai-crit-01", "approval", "QA-AI-CRIT-0001", approved_at="2026-11-30T10:00:00+00:00",
              sha256=doc_sha("ai criticality")),
            p("ref-ai-risk-01", "approval", "QA-AI-RISK-0001", approved_at="2026-11-30T11:00:00+00:00",
              sha256=doc_sha("ai risk")),
            p("ref-iu-master-01", "approval", "AI-IU-0007", approved_at="2026-12-01T09:00:00+00:00",
              sha256=doc_sha("intended use")),
            p("ref-lab-master-01", "approval", "AI-LAB-0003", approved_at="2026-12-08T10:45:00+00:00",
              sha256=doc_sha("labels")),
            p("ref-sme-memo-01", "approval", "SME-MEMO-0004", approved_at="2026-11-28T15:00:00+00:00",
              sha256=doc_sha("sme memo")),
            p("ref-label-sop-01", "sop", "SOP-LAB-0002", "1", effective_from="2026-01-01"),
            p("ref-labeller-qual-01", "verification_record", "TRN-QC-2026", "1"),
            p("ref-syn-just-01", "approval", "SYN-JUST-0001", approved_at="2026-11-20T09:00:00+00:00",
              sha256=doc_sha("synthetic justification")),
            p("ref-hitl-sop-01", "sop", "SOP-HITL-0001", "1", effective_from="2026-01-01"),
            p("ref-diss-method-01", "validation_report", "VAL-DISS-0001", "2"),
            p("ref-val-etl-01", "validation_report", "VAL-ETL-0003", "1"),
            p("ref-excl-rules-01", "approval", "EXCL-RULES-0001", approved_at="2026-01-05T09:00:00+00:00",
              sha256=doc_sha("exclusion rule set")),
            p("ref-gmp-assess-01", "approval", "QA-AI-GMP-0001", approved_at="2026-12-01T09:00:00+00:00",
              sha256=doc_sha("use gate gmp assessment")),
            p("ref-dpia-01", "approval", "DPO-DPIA-0001", approved_at="2026-12-01T09:00:00+00:00",
              sha256=doc_sha("use gate dpia")),
            p("ref-ai-act-01", "approval", "LEG-AIACT-0001", approved_at="2026-12-01T09:00:00+00:00",
              sha256=doc_sha("use gate ai act")),
        ]

    # ---- provenance -------------------------------------------------------------------------------------------
    def activities(self, act, H):
        syn = {"generator": "seeded script scripts/make_examples.py (fictional plant generator)",
               "justification_ref": "ref-syn-just-01", "generative_ai": False, "content": "records_and_labels"}
        feat = act("act-features-01", "derivation", "2026-12-08T10:00:00+00:00", "2026-12-08T10:00:03+00:00",
                   {"features": FEATURES, "label": f"diss_at_risk = DISS30 result_pct < {RISK_BELOW}",
                    "one_row_per": "batch"},
                   [{"entity": p, "sha256": H[p]} for p in ("data/batch_records.csv", "data/batch_phase_parameters.csv",
                                                             "data/qc_results.csv")],
                   [{"entity": "extract/model_features.csv", "sha256": sha(self.raw), "row_count": len(self.recs)}],
                   "run-2026-12-08-05")
        split = act("act-split-01", "other", "2026-12-08T11:00:00+00:00", "2026-12-08T11:00:01+00:00",
                    {"unit": "batch", "seed": 20261208, "stratified_by": ["product_code", "line_id"]},
                    [{"entity": "extract/model_features.csv", "sha256": sha(self.raw)}],
                    [{"entity": "evidence/splits.csv", "sha256": sha(self.splits), "row_count": len(self.recs)}],
                    "run-2026-12-08-06")
        norm = act("act-normalise-01", "derivation", "2026-12-08T11:10:00+00:00", "2026-12-08T11:10:01+00:00",
                   {"method": "z-score", "fitted_on": "train", "field": "gran_temp_z"},
                   [{"entity": "extract/model_features.csv", "sha256": sha(self.raw)},
                    {"entity": "evidence/splits.csv", "sha256": sha(self.splits)}],
                   [{"entity": PATH, "sha256": sha(self.data), "row_count": len(self.recs)}], "run-2026-12-08-07")
        norm["synthetic"] = dict(syn)
        feat["synthetic"] = dict(syn)
        return [feat, split, norm]

    # ---- JSON evidence ----------------------------------------------------------------------------------------
    def docs(self, S):
        recs = self.recs
        train = [r for r in recs if r["split"] == "train"]
        feats = []
        for f in FEATURES:
            xs = [r[f] for r in train]
            lo, hi = min(xs), max(xs)
            step = (hi - lo) / 4 or 1.0
            edges = [round(lo + i * step, 4) for i in range(5)]
            # left-closed bins against the written edges (the last bin closed): a value on an edge goes up, as an
            # outside tool counts it (P39 found int((x - lo) / step) put 25.4 below the 25.4 edge)
            counts = [sum(1 for x in xs if edges[i] <= x < edges[i + 1] or (i == 3 and x == edges[4]))
                      for i in range(4)]
            feats.append({"feature": f, "field": f"{TABLE}.{f}", "kind": "numeric",
                          "distribution": {"n": len(xs), "bins": edges,
                                           "counts": counts, "mean": round(statistics.mean(xs), 4),
                                           "sd": round(statistics.pstdev(xs), 4), "min": lo, "max": hi},
                          "drift_metrics": [{"metric": "psi", "threshold": 0.2}]})
        return {
            "evidence/intended_use.json": {
                "$schema": S + "intended_use.schema.json",
                "context_of_use": "Order the QC batch-review queue of the fictional tablet plant; a QC reviewer "
                                  "reviews and decides every batch",
                "question_of_interest": "Which batches may show low dissolution at 30 minutes and should be "
                                        "reviewed first?",
                "decision_supported": "Review order only; batch disposition stays with the QC reviewer and QA",
                "criticality": "non_critical", "criticality_ref": "ref-ai-crit-01",
                "risk_assessment_ref": "ref-ai-risk-01",
                # CODE01-B CC-20: a frozen gradient-boosting model (ml_classical, static) in a decision role
                "model_components": [{"model_family": "ml_classical", "model_class": "static_deterministic",
                                      "role": "decision"}],
                "sample_space": {"common": ["water content 0.8 to 2.6 %", "dryer inlet 59 to 61 Cel"],
                                 "rare": ["water content above 3.0 %"],
                                 "limitations": ["two products and two lines; January to April 2026 only"],
                                 "erroneous_or_biased": ["a dryer temperature probe out of calibration"]},
                "subgroups": [
                    {"id": "product", "definition": "Product code (codelists/products.csv)", "min_test_n": 6,
                     "rationale_ref": "ref-sme-memo-01"},
                    {"id": "line", "definition": "Line identifier", "min_test_n": 6,
                     "rationale_ref": "ref-sme-memo-01"}],
                "human_in_the_loop": {"declared": True,
                                      "description": "The QC reviewer sees the flag next to the batch and decides "
                                                     "the review order and the outcome",
                                      "operator_monitoring_ref": "ref-hitl-sop-01"},
                "input_features": list(FEATURES),
                "sme_approver": SME, "approved_at": "2026-12-01T09:00:00+00:00",
                "master": {"ref_id": "ref-iu-master-01"}},
            "evidence/use_gate.json": gate_docs.filled(
                1, gmp=True, who=SME, ref="ref-gmp-assess-01", ai_act_ref="ref-ai-act-01",
                privacy={"lawful_basis": "legal_obligation", "special_category": False, "decision_about_person": "none",
                         "dpia": {"status": "not_required", "ref_id": "ref-dpia-01"}}),
            "evidence/split.json": {
                "$schema": S + "split.schema.json", "method": "split_before_training", "split_unit": "batch",
                "split_at": "2026-12-08T11:00:00+00:00", "seed": 20261208, "code_hash": COMMIT[:12],
                "selection_rationale": "Stratified by product and line so every combination is in each split; one "
                                       "record is one batch, so no batch is in two splits",
                "dataset_hash": sha(f"{sha(self.data)}  {PATH}\n".encode("utf-8")), "tables": [TABLE]},
            "evidence/labels.json": {
                "$schema": S + "labels.schema.json", "procedure_ref": "ref-label-sop-01",
                "labeller_qualification_ref": "ref-labeller-qual-01",
                "labels": [{"field": f"{TABLE}.diss_at_risk", "batch_field": f"{TABLE}.label_batch_id",
                            "verification_method": "lab_test",
                            "batches": [
                                {"id": "LB-DEV-01", "labellers": [ANALYST_1], "verifiers": [QC_REVIEWER],
                                 "verified_at": "2026-12-08T10:30:00+00:00", "equipment_ref": "ref-diss-method-01"},
                                {"id": "LB-TEST-01", "labellers": [ANALYST_1, ANALYST_2], "verifiers": [QC_REVIEWER],
                                 "verified_at": "2026-12-08T10:40:00+00:00", "equipment_ref": "ref-diss-method-01",
                                 "agreement": {"statistic": "cohen_kappa", "value": 0.94, "raters": 2}}]}],
                "master": {"ref_id": "ref-lab-master-01"}},
            "evidence/monitoring_baseline.json": {
                "$schema": S + "monitoring_baseline.schema.json",
                "method": "4-bin histogram per feature on train; population stability index",
                "computed_at": "2026-12-08T11:20:00+00:00", "computed_from_splits": ["train"], "features": feats},
        }

    def preprocessing_step(self):
        return {"id": "step-normalise-01", "kind": "normalisation",
                "parameters": {"method": "z-score", "fitted_on": "train", "mean": round(self.mu, 6),
                               "sd": round(self.sd, 6)},
                "code_hash": COMMIT, "activity": "act-normalise-01", "fields": [f"{TABLE}.gran_temp_z"]}

    def coverage(self):
        recs = self.recs
        splits = ("train", "tune", "test")
        by_sub = []
        for sg, col in (("product", "product_code"), ("line", "line_id")):
            for v in sorted({r[col] for r in recs}):
                for s in splits:
                    by_sub.append({"subgroup": sg, "value": v, "split": s,
                                   "n": sum(1 for r in recs if r[col] == v and r["split"] == s)})
        return {
            "by_split": {s: sum(1 for r in recs if r["split"] == s) for s in splits},
            "by_subgroup": by_sub,
            "rare_variations": [{"variation": "water content above 3.0 %",
                                 "n_by_split": {s: sum(1 for r in recs if r["split"] == s and r["water_pct"] > 3.0)
                                                for s in splits},
                                 "note": "one batch (FX-B0042) in the whole set; too rare to train or test on"}],
            "class_balance": [{"field": f"{TABLE}.diss_at_risk", "split": s,
                               "counts": {"true": sum(1 for r in recs if r["split"] == s and r["diss_at_risk"]),
                                          "false": sum(1 for r in recs if r["split"] == s and not r["diss_at_risk"])}}
                              for s in splits],
            "sample_size_rationale": "Each product and each line has at least 6 test batches, the SME target in "
                                     "SME-MEMO-0004; the fictional set is small by design",
            "rationale_ref": "ref-sme-memo-01"}

    # ---- descriptor -------------------------------------------------------------------------------------------
    def resources(self, f, derived, table, evidence, systems):
        feat = {"lusmid:origin": "derived", "lusmid:derivedBy": "act-features-01"}
        fields = [
            f("batch_id", "string", "Batch identifier (batch_records.batch_id)"),
            f("product_code", "string", "Product code", **{"lusmid:vocabulary": "codelists/products.csv",
                                                           "lusmid:subgroup": "product"}),
            f("line_id", "string", "Line identifier", **{"lusmid:subgroup": "line"}),
            derived("gran_temp_actual", "number", "Wet-mix temperature at the end of the phase", "act-features-01",
                    **{"lusmid:unit": "Cel"}),
            derived("dry_temp_actual", "number", "Dryer inlet temperature at the end of the phase", "act-features-01",
                    **{"lusmid:unit": "Cel"}),
            derived("water_pct", "number", "Water content release result", "act-features-01",
                    **{"lusmid:unit": "%"}),
            derived("yield_pct", "number", "Batch yield", "act-features-01", **{"lusmid:unit": "%"}),
            derived("gran_temp_z", "number", "Wet-mix temperature, z-score fitted on train", "act-normalise-01",
                    **{"lusmid:unit": "1"}),
            derived("diss_at_risk", "boolean", f"Label: DISS30 result below {RISK_BELOW} % (fictional SME choice)",
                    "act-features-01"),
            derived("label_batch_id", "string", "Label verification batch (evidence/labels.json)", "act-features-01"),
            f("review_status", "string", "Review state of the source batch record",
              **{"lusmid:vocabulary": "codelists/review_status.csv", **feat}),
            derived("recorded_at", "datetime", "When the feature row was written", "act-normalise-01"),
            f("is_synthetic", "boolean", "Always true: every record is fictional (R6-34)"),
        ]
        extra = {"lusmid:recordStatus": "derived_extract", "lusmid:originalMedium": "electronic",
                 "lusmid:systemOfRecord": {"ref_id": "ref-val-mes-01"}, "lusmid:manualEntry": False,
                 "lusmid:reviewState": "all_final",
                 "lusmid:alcoaMap": {"record_id": "batch_id",
                                     "actor": {"constant": "S-ETL001", "actor_kind": "system",
                                               "evidence": {"ref_id": "ref-val-etl-01"}},
                                     "actor_role": {"constant": "feature_pipeline"},
                                     "recorded_at": "recorded_at", "source_system_id": {"constant": systems["mes"]},
                                     "batch_or_material_id": "batch_id", "review_status": "review_status"},
                 "foreignKeys": [{"fields": ["batch_id"], "reference": {"resource": "batch_records",
                                                                        "fields": ["batch_id"]}},
                                 {"fields": ["product_code"], "reference": {"resource": "products", "fields": ["code"]}},
                                 {"fields": ["review_status"], "reference": {"resource": "review_status",
                                                                             "fields": ["code"]}}]}
        t = table(TABLE, PATH, fields, ["batch_id"], "Fictional per-batch model features and label for the "
                                                     "dissolution-risk use (Level 3)", extra)
        t["lusmid:synthetic"] = True
        ev = [evidence("intended_use", "evidence/intended_use.json", "Intended use of the fictional model (R6-25)"),
              evidence("use_gate", "evidence/use_gate.json", "Use gate: connections, data protection, EU and US GMP texts, EU AI Act (R6-52)"),
              evidence("split", "evidence/split.json", "Split design (R6-28)"),
              evidence("splits", "evidence/splits.csv", "Split assignment per record (R6-27)", "text/csv"),
              evidence("labels", "evidence/labels.json", "Label procedure and verification (R6-33)"),
              evidence("monitoring_baseline", "evidence/monitoring_baseline.json", "Drift baseline (R6-36)"),
              evidence("model_bindings", "evidence/model_bindings.csv", "Model bindings (R6-37)", "text/csv"),
              evidence("test_events", "evidence/test_events.csv", "Uses of the test split (R6-45a)", "text/csv"),
              evidence("hitl_log", "evidence/hitl_log.parquet", "Human-in-the-loop log of the pilot review (R6-38)",
                       "application/vnd.apache.parquet")]
        return t, ev

    def bound(self, root):
        import os
        out = {}
        for rid, rel in (("ref-iu-master-01", "evidence/intended_use.json"),
                         ("ref-lab-master-01", "evidence/labels.json")):  # exclusions: rule-based (R9-05a)
            with open(os.path.join(root, *rel.split("/")), "rb") as fh:
                out[rid] = sha(fh.read())
        return out

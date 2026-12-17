"""P45: module C checks P3C-LOG-01, P3C-TPL-01, P3C-TPL-02, P3C-PRD-01, P3C-DEV-01 (spec 4.7; R6-45 to R6-48,
R6-18). Decisions: build/spec_issues_P45.md. FICTIONAL data only: every package set is built by tests/helpers_l3c.py
with the P45 extension tests/helpers_l3c_p45.py (three extra fictional pointers).

One module-scoped good set; each variant is built once (make_set with mutate_dev / mutate_test) and validated in a
custody run unless the test says otherwise.
"""
import pytest

from helpers_l3c import FIRST_USE, PRED_COLUMNS, make_set
from helpers_l3c_p45 import (CHANGE_CONTROL_REF, DEVIATION_REF, UNUSED_JUSTIFICATION_REF, change_test_data,
                             drop_output, edit_csv_file, plan, predictions, set_log, set_plan, set_predictions,
                             usage_bytes, usage_row)
from lusmid import level3c
from lusmid.checks.l3c_test import DATASET_CHANGED

LOG01, TPL01, TPL02, PRD01, DEV01 = "P3C-LOG-01", "P3C-TPL-01", "P3C-TPL-02", "P3C-PRD-01", "P3C-DEV-01"
P45 = (LOG01, TPL01, TPL02, PRD01, DEV01)
NEEDS_SEALED = (LOG01, TPL01, PRD01, DEV01)
LOG, PLAN, PRED = level3c.TEST_USAGE_LOG, level3c.TEST_PLAN_REF, level3c.PREDICTIONS


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    """run(name, custody=True, qms=True, level=None, **make_set kw) -> {check id: result}. Each name is built once
    (make_set kw are used on the first call only) and each (name, custody, qms, level) is validated once."""
    cache = {}

    def go(name, custody=True, qms=True, level=None, **kw):
        key = (name, custody, qms, level)
        if key not in cache:
            built = cache.get(name)
            if built is None:
                built = cache[name] = make_set(tmp_path_factory.mktemp(name) / "set", **kw)
            vkw = {} if qms else {"qms_index": None}
            if level:
                vkw["level"] = level
            rep, _ = built.validate(custody=custody, **vkw)
            cache[key] = by_id(rep)
        return cache[key]
    return go


def msgs(c, sev="E"):
    return [f["message"] for f in c.get("findings", []) if f["severity"] == sev]


def fails(c, rule, *texts):
    assert c["status"] == "fail", c
    found = msgs(c)
    for t in texts:
        assert any(t in m and rule in m for m in found), (t, found)


# ---- the good set ----------------------------------------------------------------------------------------------

def test_good_set_passes_in_a_custody_run(run):
    c = run("good")
    for cid in P45:
        assert c[cid]["status"] == "pass", c[cid]


def test_without_custody_env_sealed_checks_are_not_run(run):
    """R15-05 / R4-19: the authoritative log, the sealed hash and the predictions are in the sealed test package."""
    c = run("good", custody=False)
    for cid in NEEDS_SEALED:
        assert c[cid]["status"] == "not-run" and "R15-05" in c[cid]["reason"], c[cid]
    assert c[TPL02]["status"] == "pass", c[TPL02]  # decided from the development package alone


def test_claim_not_3c_is_not_run(run):
    """A claim of 3 never runs module C checks (registry claim filter), even in a custody run."""
    c = run("good", level="3")
    for cid in P45:
        assert c[cid]["status"] == "not-run" and "outside claimed level 3" in c[cid]["reason"], c[cid]


def test_without_qms_index_pointers_are_format_only(run):
    """No --qms-index: the plan's pointers are reported format-only (W), never a silent pass."""
    c = run("good", qms=False)
    for cid in (TPL01, TPL02):
        assert c[cid]["status"] == "warn", c[cid]
        w = msgs(c[cid], "W")
        assert w and "format only" in w[0] and "R6-46" in w[0], w
    assert "'ref-test-plan-01'" in msgs(c[TPL01], "W")[0]
    assert "'ref-accept-line-01'" in msgs(c[TPL02], "W")[0] and "'ref-baseline-01'" in msgs(c[TPL02], "W")[0]
    for cid in (LOG01, PRD01, DEV01):  # nothing to resolve on the good set
        assert c[cid]["status"] == "pass", c[cid]


def test_dataset_changed_message_is_the_spec_text():
    assert DATASET_CHANGED == "dataset changed since approval: change-control reference required"


# ---- P3C-LOG-01 (R6-45) -----------------------------------------------------------------------------------------

def _log_copy_differs(s):
    from helpers_l3c import QA_CUSTODY
    s.dev.files[LOG] = usage_bytes([usage_row(user_id=QA_CUSTODY)])


def test_log01_development_copy_must_be_byte_identical(run):
    fails(run("log_copy", mutate_dev=_log_copy_differs)[LOG01], "R6-45", "not a byte-identical copy")


def _log_out_of_order(s):
    set_log(s, [usage_row(), usage_row(used_at="2026-10-19T10:00:00+00:00", purpose="exploration")])


def test_log01_not_chronological(run):
    fails(run("log_order", mutate_test=_log_out_of_order)[LOG01], "R6-45", "not in chronological order")


def test_log01_one_row_per_run(run):
    fails(run("log_order", mutate_test=_log_out_of_order)[LOG01], "R6-45",
          "run_ref 'FX-RUN-AT-0001' appears in rows 2 and 3")


def test_log01_log_row_without_loader_event(run):
    fails(run("log_order", mutate_test=_log_out_of_order)[LOG01], "R6-45",
          "purpose exploration) has no matching loader event")


def _log_bad_time(s):
    set_log(s, [usage_row(used_at="20/10/2026 10:00")])


def test_log01_unreadable_used_at(run):
    fails(run("log_time", mutate_test=_log_bad_time)[LOG01], "R6-45", "'20/10/2026 10:00' is not an RFC 3339")


def _log_versions(s):
    rows = predictions(s)
    rows[0]["model_version"] = "0.9.0"
    set_predictions(s, rows)

    def add(h, b):
        r = list(b[0])
        r[h.index("model_version")] = "1.1.0"
        b.append(r)
    edit_csv_file(s.dev, "evidence/model_bindings.csv", add)


def test_log01_prediction_model_version_not_in_log(run):
    c = run("log_versions", mutate_test=_log_versions)[LOG01]
    fails(c, "R6-45", "predictions of model FX-DISS-RISK version 0.9.0, which the usage log does not record")


def _log_versions_no_plan_models(s):
    _log_versions(s)
    p = plan(s)
    del p["models_under_test"]
    set_plan(s, p)


def test_log01_bound_model_version_not_in_log(run):
    """CODE01-B CC-25: the bindings count only when the test plan names no model under test (R6-45)."""
    c = run("log_versions_no_plan", mutate_test=_log_versions_no_plan_models)[LOG01]
    fails(c, "R6-45", "binds model FX-DISS-RISK version 1.1.0, which the usage log does not record")


def _extra_loader_event(s):
    edit_csv_file(s.dev, level3c.TEST_EVENTS, lambda h, b: b.append(
        ["2026-10-22T10:00:00+00:00", "FX-DISS-RISK", "1.0.0", "acceptance_test"]))


def test_log01_loader_event_without_log_row(run):
    c = run("log_events", mutate_dev=_extra_loader_event)[LOG01]
    fails(c, "R6-45", "has no matching row in the usage log")


def test_log01_acceptance_counts_differ(run):
    c = run("log_events", mutate_dev=_extra_loader_event)[LOG01]
    fails(c, "R6-45", "1 acceptance-test row(s) but the loader's evidence/test_events.csv has 2")


def _no_outputs(s):
    drop_output(s.test, LOG)
    drop_output(s.test, PRED)


def test_log01_authoritative_log_missing(run):
    c = run("no_outputs", mutate_test=_no_outputs)
    fails(c[LOG01], "R6-45", f"the sealed test package's {LOG} is needed", "not found")


# ---- P3C-TPL-01 (R6-46, R6-18) ------------------------------------------------------------------------------

def test_tpl01_dataset_changed_since_approval(run):
    """R6-18: a sealed test row changed after the plan was approved; the exact spec message, blocked."""
    c = run("data_changed", mutate_test=change_test_data)[TPL01]
    assert c["status"] == "fail", c
    assert DATASET_CHANGED in msgs(c)  # exactly the spec row's message
    fails(c, "R6-18", "blocked until a change-control pointer is recorded")


def _cc(ref):
    def m(s):
        doc = plan(s)
        doc["change_control_ref"] = ref
        set_plan(s, doc)
    return m


def test_tpl01_change_control_releases_the_block(run):
    """R6-18 decision (P45-1): a resolved change-control pointer releases the block; reported as W."""
    c = run("data_changed_cc", mutate_test=change_test_data, mutate_dev=_cc(CHANGE_CONTROL_REF))[TPL01]
    assert c["status"] == "warn", c
    w = msgs(c, "W")
    assert any(m.startswith("dataset changed since approval") and f"{CHANGE_CONTROL_REF!r} is recorded" in m
               and "R6-18" in m for m in w), w


def test_tpl01_unresolved_change_control_keeps_the_block(run):
    c = run("data_changed_bad_cc", mutate_test=change_test_data, mutate_dev=_cc(DEVIATION_REF))[TPL01]
    assert DATASET_CHANGED in msgs(c)
    fails(c, "R6-46", f"change_control_ref {DEVIATION_REF!r} does not resolve", "expected change_control")


def _bad_plan(s):
    doc = plan(s)
    doc["test_plan_ref"] = "ref-baseline-01"  # a validation_report, not a test_plan
    doc["change_control_ref"] = "ref-not-listed-01"
    doc["acceptance_criteria"] = [{"subgroup": "product", "criterion_ref": "ref-not-listed-02"}]
    doc["baseline"] = {"performance": "fictional manual process", "data_ref": "ref-not-listed-03"}
    set_plan(s, doc)


def test_tpl01_test_plan_pointer_must_resolve(run):
    c = run("bad_plan", mutate_dev=_bad_plan)[TPL01]
    fails(c, "R6-46", "test_plan_ref 'ref-baseline-01' does not resolve", "expected test_plan")
    assert DATASET_CHANGED not in msgs(c)  # the bound hash itself still matches


def test_tpl01_recorded_change_control_must_be_listed(run):
    fails(run("bad_plan", mutate_dev=_bad_plan)[TPL01], "R5-13",
          "change_control_ref 'ref-not-listed-01' is not listed")


def _no_plan(s):
    s.dev.docs.pop(PLAN)
    drop_output(s.dev, PLAN)


def test_tpl01_and_tpl02_need_the_plan_file(run):
    c = run("no_plan", mutate_dev=_no_plan)
    for cid in (TPL01, TPL02):
        fails(c[cid], "R6-46", f"{PLAN} not found")


# ---- P3C-TPL-02 (R6-46) -----------------------------------------------------------------------------------------

def test_tpl02_subgroup_without_acceptance_criterion(run):
    fails(run("bad_plan", mutate_dev=_bad_plan)[TPL02], "R6-46", "subgroup 'line' (intended_use.json) has no")


def test_tpl02_acceptance_criterion_must_resolve(run):
    fails(run("bad_plan", mutate_dev=_bad_plan)[TPL02], "R5-13",
          "acceptance criterion of subgroup 'product' 'ref-not-listed-02' is not listed")


def test_tpl02_baseline_data_ref_must_resolve(run):
    fails(run("bad_plan", mutate_dev=_bad_plan)[TPL02], "R5-13", "baseline data_ref 'ref-not-listed-03'")


def _late_plan(s):
    doc = plan(s)
    doc["approved_at"] = FIRST_USE  # not earlier than the acceptance test
    doc["baseline"] = {"not_applicable": True, "justification_ref": "ref-not-listed-04"}
    set_plan(s, doc)


def test_tpl02_approval_not_before_first_use(run):
    fails(run("late_plan", mutate_dev=_late_plan)[TPL02], "R6-46",
          "which is not earlier than the first usage entry in evidence/test_usage_log.csv")


def test_tpl02_baseline_na_needs_resolved_justification(run):
    fails(run("late_plan", mutate_dev=_late_plan)[TPL02], "R5-13",
          "baseline not_applicable justification_ref 'ref-not-listed-04' is not listed")


def _early_use(s):
    set_log(s, [usage_row(used_at="2026-10-14T08:00:00+00:00", purpose="exploration", run_ref="FX-RUN-EX-0001"),
                usage_row()])


def test_tpl02_first_use_of_any_purpose_counts(run):
    """The first usage entry of any purpose (here an exploration run before the plan approval) counts."""
    fails(run("early_use", mutate_test=_early_use)[TPL02], "R6-46",
          "first usage entry in evidence/test_usage_log.csv (2026-10-14T08:00:00+00:00)")


def _na_baseline(s):
    doc = plan(s)
    doc["baseline"] = {"not_applicable": True, "justification_ref": UNUSED_JUSTIFICATION_REF}
    set_plan(s, doc)


def test_tpl02_baseline_na_with_justification_passes(run):
    c = run("na_baseline", mutate_dev=_na_baseline)
    assert c[TPL02]["status"] == "pass", c[TPL02]
    assert c[TPL01]["status"] == "pass", c[TPL01]


# ---- P3C-PRD-01 (R6-47) ---------------------------------------------------------------------------------------

def _bad_preds(s):
    rows = predictions(s)
    rows.pop(0)
    rows[0]["confidence"] = None
    rows[1]["attribution_ref"] = None
    rows[2]["attribution_ref"] = "ref-not-listed-05"
    rows[3].update(decision="unused", justification_ref=None)
    rows.append(dict(rows[5]))
    extra = dict(rows[6])
    extra["record_id"] = "FX-B-0001"  # a train record of the development package
    rows.append(extra)
    set_predictions(s, rows)


def test_prd01_test_record_without_prediction(run):
    c = run("bad_preds", mutate_test=_bad_preds)[PRD01]
    fails(c, "R6-47", "have no prediction row of model FX-DISS-RISK version 1.0.0", "no justified unused entry")


def test_prd01_prediction_for_a_record_that_is_not_a_test_record(run):
    c = run("bad_preds", mutate_test=_bad_preds)[PRD01]
    fails(c, "R6-47", "its record_id is not a test record")
    assert "FX-B-0001" not in " ".join(msgs(c))  # positions only in the development package's report (P49-B10)


def test_prd01_confidence_must_be_present(run):
    fails(run("bad_preds", mutate_test=_bad_preds)[PRD01], "R6-47", "confidence empty")


def test_prd01_attribution_ref_must_be_present(run):
    fails(run("bad_preds", mutate_test=_bad_preds)[PRD01], "R6-47", "attribution_ref is empty")


def test_prd01_attribution_ref_must_be_listed(run):
    fails(run("bad_preds", mutate_test=_bad_preds)[PRD01], "R5-13", "'ref-not-listed-05' is not listed")


def test_prd01_unused_without_justification(run):
    fails(run("bad_preds", mutate_test=_bad_preds)[PRD01], "R6-47", "marked unused but has no justification_ref")


def test_prd01_duplicate_prediction(run):
    fails(run("bad_preds", mutate_test=_bad_preds)[PRD01], "R6-47", "give the same test record")


def _no_threshold(s):
    rows = [{k: v for k, v in r.items() if k != "threshold"} for r in predictions(s)]
    set_predictions(s, rows, columns=[c for c in PRED_COLUMNS if c != "threshold"])


def test_prd01_threshold_column_required(run):
    fails(run("no_threshold", mutate_test=_no_threshold)[PRD01], "6.14.5 R6-47", "lacks required columns ['threshold']")


def test_prd01_predictions_missing(run):
    fails(run("no_outputs", mutate_test=_no_outputs)[PRD01], "R6-47", f"the sealed test package's {PRED} is needed")


def _justified(s):
    set_log(s, [usage_row(outcome="fail", deviation_ref=DEVIATION_REF)])
    rows = predictions(s)
    rows[0].update(decision="unused", justification_ref=UNUSED_JUSTIFICATION_REF, prediction=None, confidence=None,
                   attribution_ref=None)
    rows[1]["deviation_ref"] = DEVIATION_REF
    set_predictions(s, rows)


def test_prd01_and_dev01_pass_with_justified_unused_and_deviation(run):
    c = run("justified", mutate_test=_justified)
    for cid in (LOG01, PRD01, DEV01):
        assert c[cid]["status"] == "pass", c[cid]


# ---- P3C-DEV-01 (R6-48) ---------------------------------------------------------------------------------------

def test_dev01_format_only_without_qms_index(run):
    c = run("justified", qms=False, mutate_test=_justified)[DEV01]
    assert c["status"] == "warn", c
    w = msgs(c, "W")
    assert w and "format only" in w[0] and "R6-48" in w[0]
    assert f"{DEVIATION_REF!r}" in w[0] and f"{UNUSED_JUSTIFICATION_REF!r}" in w[0]


def _bad_dev(s):
    set_log(s, [usage_row(outcome="fail"),
                usage_row(used_at="2026-10-21T10:00:00+00:00", run_ref="FX-RUN-AT-0002", outcome="failed"),
                usage_row(used_at="2026-10-22T10:00:00+00:00", run_ref="FX-RUN-AT-0003", outcome="fail",
                          deviation_ref=CHANGE_CONTROL_REF)])
    rows = predictions(s)
    rows[0].update(decision="unused", justification_ref="ref-not-listed-06")
    rows[1]["deviation_ref"] = "ref-not-listed-07"
    set_predictions(s, rows)


def test_dev01_failed_run_without_deviation(run):
    fails(run("bad_dev", mutate_test=_bad_dev)[DEV01], "R6-48",
          "test run 'FX-RUN-AT-0001' failed but has no deviation_ref")


def test_dev01_unknown_outcome(run):
    fails(run("bad_dev", mutate_test=_bad_dev)[DEV01], "R6-48", "outcome 'failed' is not pass or fail")


def test_dev01_deviation_pointer_of_wrong_kind(run):
    fails(run("bad_dev", mutate_test=_bad_dev)[DEV01], "R6-48",
          f"deviation_ref of test run 'FX-RUN-AT-0003' {CHANGE_CONTROL_REF!r} does not resolve", "expected deviation")


def test_dev01_unused_justification_must_resolve(run):
    fails(run("bad_dev", mutate_test=_bad_dev)[DEV01], "R5-13",
          "justification_ref of the unused test record", "'ref-not-listed-06' is not listed")


def test_dev01_record_deviation_must_resolve(run):
    fails(run("bad_dev", mutate_test=_bad_dev)[DEV01], "R5-13", "'ref-not-listed-07' is not listed")


def test_dev01_unused_without_justification(run):
    fails(run("bad_preds", mutate_test=_bad_preds)[DEV01], "R6-48", "left unused without a justification_ref")


def test_dev01_needs_the_test_run_outputs(run):
    c = run("no_outputs", mutate_test=_no_outputs)[DEV01]
    fails(c, "R6-48", f"the sealed test package's {LOG} is needed", f"the sealed test package's {PRED} is needed")

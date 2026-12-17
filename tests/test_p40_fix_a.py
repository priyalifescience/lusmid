"""P40 fix set A: regression tests for review findings A1-A9, C2/C3 and C8 in level3.py, registry.py,
checks/l3_use.py and checks/l3_data.py (build/spec_issues_P40_A.md). FICTIONAL data only."""
import os

import pytest

from helpers_l2 import csv_bytes, write_qms
from helpers_l3 import MODEL_ID, MODEL_VERSION, TABLE, make_l3
from lusmid import level3, package
from lusmid.cli import validate

EVENTS = "evidence/test_events.csv"
IU = "evidence/intended_use.json"
PRE = "evidence/preprocessing.json"
OWNED = ("P3-INT-01", "P3-INT-02", "P3-INT-03", "P3-SUB-01", "P3-SYN-01", "P3-SYN-02", "P3-SYN-03", "P3-PRE-01",
         "P3-COV-01")


def report(b, index=True):
    rep, code = validate(b.root, quiet=True, qms_index=b.qms_index if index else None)
    return {c["id"]: c for c in rep["checks"]}, code


def msgs(c):
    return [f["message"] for f in c.get("findings", [])]


def has(c, *needles):
    return any(all(n in m for n in needles) for m in msgs(c))


def events(rows):
    def m(d):
        d.files[EVENTS] = csv_bytes(["used_at", "model_id", "model_version", "purpose"], rows)
    return m


# ---- A1: only acceptance-test rows count as the first acceptance-test use --------------------------------------

def test_a1_non_acceptance_use_is_not_the_first_test_use(tmp_path):
    """A data review on 10-04 (before the approval 10-05 and the pre-specification 10-09) is not an acceptance
    test; the acceptance test on 10-20 is the first test use (R6-25, R6-35, R6-45a)."""
    b = make_l3(tmp_path / "pkg", mutate=events([
        ["2026-10-04T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "data_review"],
        ["2026-10-20T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"]]))
    by, _ = report(b)
    assert by["P3-INT-02"]["status"] == "pass", by["P3-INT-02"]
    assert by["P3-PRE-01"]["status"] == "pass", by["P3-PRE-01"]
    t, src = level3.first_test_use(package.load(b.root))
    assert src == EVENTS and t.isoformat() == "2026-10-20T10:00:00+00:00"


def test_a1_acceptance_use_before_approval_still_fails(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events([
        ["2026-10-04T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"]]))
    by, _ = report(b)
    assert by["P3-INT-02"]["status"] == "fail" and has(by["P3-INT-02"], "first acceptance-test use")


# ---- A2: an unreadable time of an acceptance-test row fails INT-02 and PRE-01 ----------------------------------

def test_a2_unparseable_acceptance_time_fails(tmp_path):
    """The real first use (10-01, before the approval) is written without an offset: it must not be skipped."""
    b = make_l3(tmp_path / "pkg", mutate=events([
        ["2026-10-01T10:00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"],
        ["2026-10-20T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"]]))
    by, _ = report(b)
    for cid in ("P3-INT-02", "P3-PRE-01"):
        assert by[cid]["status"] == "fail", by[cid]
        assert has(by[cid], "data row 1", "2026-10-01T10:00:00", "first test use cannot be shown", "R6-45a"), \
            msgs(by[cid])


def test_a2_unparseable_time_of_other_use_is_ignored(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events([
        ["yesterday", MODEL_ID, MODEL_VERSION, "data_review"],
        ["2026-10-20T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"]]))
    by, _ = report(b)
    assert by["P3-INT-02"]["status"] == "pass" and by["P3-PRE-01"]["status"] == "pass"


def test_a2_only_unparseable_times_fail_not_not_run(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events([
        ["2026-10-21 10:00", MODEL_ID, MODEL_VERSION, "acceptance_test"]]))
    by, _ = report(b)
    assert by["P3-INT-02"]["status"] == "fail" and has(by["P3-INT-02"], "cannot be shown")
    assert by["P3-PRE-01"]["status"] == "fail" and has(by["P3-PRE-01"], "cannot be shown")


# ---- A3 / C2: a critical package cannot mark an in-scope Level 3 check n/a (R4-09) -----------------------------

def _na(item):
    return {"item": item, "justification": "fictional: we would rather not", "decided_by": "U-3HX8TA",
            "decided_at": "2026-12-08T09:00:00+00:00"}


NA_CHECKS = ("P3-COV-01", "P3-PRE-01", "P3-SYN-03", "P3-INT-02", "P3-SUB-01", "P3-MON-01", "P3-HIT-01",
             "P3-USE-01", "P3-INT-03")


def test_a3_critical_na_fails_r4_09(tmp_path):
    def mut(d):
        d.desc["lusmid"]["not_applicable"] = [_na(c) for c in NA_CHECKS]
    by, _ = report(make_l3(tmp_path / "pkg", criticality="critical", mutate=mut))
    for cid in NA_CHECKS:
        assert by[cid]["status"] == "fail", (cid, by[cid])
        assert has(by[cid], "R4-09", "critical"), (cid, msgs(by[cid]))


def test_a3_unknown_criticality_counts_as_critical(tmp_path):
    def mut(d):
        d.docs[IU].pop("criticality")
        d.desc["lusmid"]["not_applicable"] = [_na("P3-COV-01")]
    by, _ = report(make_l3(tmp_path / "pkg", mutate=mut))
    assert by["P3-COV-01"]["status"] == "fail" and has(by["P3-COV-01"], "R4-09")


def test_a3_non_critical_na_still_allowed(tmp_path):
    def mut(d):
        d.desc["lusmid"]["not_applicable"] = [_na(c) for c in NA_CHECKS]
    by, _ = report(make_l3(tmp_path / "pkg", mutate=mut))
    for cid in NA_CHECKS:
        assert by[cid]["status"] == "n/a-justified", (cid, by[cid])


def test_a3_critical_syn02_keeps_its_applies_rule(tmp_path):
    """P3-SYN-02 covers gmp_record tables only: for a research package the subject is absent, n/a stays allowed."""
    def mut(d):
        d.desc["lusmid"]["not_applicable"] = [_na("P3-SYN-02")]
    by, _ = report(make_l3(tmp_path / "pkg", criticality="critical", mutate=mut))
    assert by["P3-SYN-02"]["status"] == "n/a-justified", by["P3-SYN-02"]


def test_a3_out_of_role_check_stays_out_of_scope(tmp_path):
    def mut(d):
        d.desc["lusmid"]["not_applicable"] = [_na("P3-MON-01")]
    by, _ = report(make_l3(tmp_path / "pkg", role="development", criticality="critical", mutate=mut))
    assert by["P3-MON-01"]["status"] == "not-run" and "R4-18" in by["P3-MON-01"]["reason"]


# ---- A4 / C3: non-list JSON values give a fail, never an internal error ----------------------------------------

def _set(doc, keys, val):
    def m(d):
        x = d.docs[doc]
        for k in keys[:-1]:
            x = x[k]
        x[keys[-1]] = val
    return m


NONLIST = [
    ("iu_subgroups", _set(IU, ["subgroups"], 1), "P3-INT-01"),
    ("iu_input_features", _set(IU, ["input_features"], 3), "P3-INT-01"),
    ("iu_rare", _set(IU, ["sample_space", "rare"], 5), "P3-INT-01"),
    ("labels_labels", _set("evidence/labels.json", ["labels"], 7), None),
    ("pre_steps", _set(PRE, ["steps"], 3), "P3-PRE-01"),
    ("cov_by_subgroup", _set("quality.json", ["coverage", "by_subgroup"], 5), "P3-COV-01"),
    ("cov_class_balance", _set("quality.json", ["coverage", "class_balance"], True), "P3-COV-01"),
    ("cov_rare_variations", _set("quality.json", ["coverage", "rare_variations"], "x"), "P3-COV-01"),
    ("pre_steps_items", _set(PRE, ["steps"], [3, "x"]), None),
]


@pytest.mark.parametrize("name,mut,cid", NONLIST, ids=[n[0] for n in NONLIST])
def test_a4_nonlist_json_no_internal_error(tmp_path, name, mut, cid):
    by, code = report(make_l3(tmp_path / "pkg", mutate=mut))
    crashed = [(c, by[c]["reason"]) for c in OWNED + ("P3-MON-01",) if by[c].get("reason", "").startswith(
        "internal error")]
    assert crashed == []
    if cid:
        assert by[cid]["status"] == "fail", by[cid]


def test_a4_readers_tolerate_nonlist(tmp_path):
    def mut(d):
        d.docs[IU]["subgroups"] = 1
        d.docs[IU]["input_features"] = "granulation_temp"
    pkg = package.load(make_l3(tmp_path / "pkg", mutate=mut).root)
    assert level3.subgroups(pkg) == [] and level3.input_features(pkg) == []


# ---- A5: outside gmp_record in_gmp, an unresolved master is left to P1-REF-01 ----------------------------------

def test_a5_unresolved_master_outside_in_gmp(tmp_path):
    def drop(b):
        write_qms(b.qms_index, [r for r in b.draft.qms if r["ref_id"] != "ref-iu-master-01"])
    b = make_l3(tmp_path / "pkg", after=drop)
    by, _ = report(b)
    assert by["P3-INT-01"]["status"] == "pass", by["P3-INT-01"]
    by2, _ = report(b, index=False)
    assert by2["P3-INT-01"]["status"] == "pass", by2["P3-INT-01"]


def test_a5_mismatched_master_still_fails(tmp_path):
    def bad(b):
        rows = [dict(r) for r in b.draft.qms]
        for r in rows:
            if r["ref_id"] == "ref-iu-master-01":
                r["version"] = "99"
        write_qms(b.qms_index, rows)
    by, _ = report(make_l3(tmp_path / "pkg", after=bad))
    assert by["P3-INT-01"]["status"] == "fail" and has(by["P3-INT-01"], "does not resolve", "R4-16")


# ---- A6: an empty subgroup cell in a reported split is an error -------------------------------------------------

def _blank_product(d):
    path = f"data/{TABLE}.csv"
    lines = d.files[path].decode("utf-8").splitlines(keepends=True)
    cells = lines[9].split(",")
    assert cells[1] == "FX-P1", cells
    cells[1] = ""
    lines[9] = ",".join(cells)
    d.files[path] = "".join(lines).encode("utf-8")
    for e in d.docs["quality.json"]["coverage"]["by_subgroup"]:
        if e["subgroup"] == "product" and e["value"] == "FX-P1" and e["split"] == "test":
            e["n"] -= 1


def test_a6_empty_subgroup_cell_fails_coverage(tmp_path):
    by, _ = report(make_l3(tmp_path / "pkg", mutate=_blank_product))
    c = by["P3-COV-01"]
    assert c["status"] == "fail", c
    assert has(c, "1 record", "empty", "'product'", "R6-26", "R6-30"), msgs(c)


# ---- A7: the step's activity must be on the lineage of its table ------------------------------------------------

def _side_activity(d, aid="act-report-01"):
    acts = d.docs["provenance.json"]["activities"]
    acts.append({"id": aid, "activity_type": "other", "run_id": "run-2026-10-11-09",
                 "started_at": "2026-10-11T10:00:00+00:00", "ended_at": "2026-10-11T10:00:01+00:00",
                 "code": dict(acts[-1]["code"]), "agents": [{"id": "svc-split-01", "kind": "system",
                                                            "role": "splitter"}],
                 "generated": [{"entity": "reports/fictional_summary.txt"}]})


def test_a7_step_activity_off_lineage_fails(tmp_path):
    def mut(d):
        _side_activity(d)
        d.docs[PRE]["steps"][0]["activity"] = "act-report-01"
    c = report(make_l3(tmp_path / "pkg", mutate=mut))[0]["P3-PRE-01"]
    assert c["status"] == "fail" and has(c, "act-report-01", "lineage", "R6-35"), c


def test_a7_step_without_fields_uses_split_tables(tmp_path):
    def mut(d):
        d.docs[PRE]["steps"][0].pop("fields")
    c = report(make_l3(tmp_path / "pkg", mutate=mut))[0]["P3-PRE-01"]
    assert not has(c, "lineage"), c

    def mut2(d):
        mut(d)
        _side_activity(d)
        d.docs[PRE]["steps"][0]["activity"] = "act-report-01"
    c = report(make_l3(tmp_path / "pkg2", mutate=mut2))[0]["P3-PRE-01"]
    assert c["status"] == "fail" and has(c, "act-report-01", "lineage"), c


# ---- A8: splits.csv without a table column ----------------------------------------------------------------------

def _second_table(d, in_split):
    import copy
    r0 = d.desc["resources"][0]
    r1 = copy.deepcopy(r0)
    r1["name"], r1["path"] = TABLE + "_copy", f"data/{TABLE}_copy.csv"
    r1.pop("lusmid:synthetic", None)
    d.desc["resources"].insert(1, r1)
    d.files[r1["path"]] = d.files[r0["path"]]
    if in_split:
        d.docs["evidence/split.json"]["tables"] = [TABLE, r1["name"]]


def _no_table_column(d):
    lines = d.files["evidence/splits.csv"].decode("utf-8").splitlines()
    d.files["evidence/splits.csv"] = ("\r\n".join(",".join(x.split(",")[:-1]) for x in lines) + "\r\n").encode()


def _unjustified(d):
    for a in d.docs["provenance.json"]["activities"]:
        if isinstance(a.get("synthetic"), dict):
            a["synthetic"].pop("justification_ref", None)


@pytest.mark.parametrize("in_split", [False, True], ids=["one_split_table", "two_split_tables"])
def test_a8_no_table_column_places_records(tmp_path, in_split):
    def mut(d):
        _second_table(d, in_split)
        _no_table_column(d)
        _unjustified(d)
    b = make_l3(tmp_path / "pkg", mutate=mut)
    if not in_split:
        so = level3.split_of(package.load(b.root))
        assert so[(TABLE, "FX-B-0001")] in level3.SPLIT_NAMES
    c = report(b)[0]["P3-SYN-01"]
    assert c["status"] == "fail" and has(c, "in the test split", TABLE), c


# ---- A9: a test-plan pointer without approved_at and no QMS index is not-run -----------------------------------

def _plan_no_time(d):
    for p in d.docs["evidence/refs.json"]["refs"]:
        if p.get("kind") == "test_plan":
            p.pop("approved_at", None)
            return
    d.docs["evidence/refs.json"]["refs"].append(
        {"ref_id": "ref-test-plan-09", "kind": "test_plan", "system": "eqms:FX-QMS-01",
         "document_id": "FX-TP-0009", "version": "1", "retrieved_at": "2026-12-08T08:00:00+00:00",
         "attested_by": "U-3HX8TA"})


def test_a9_plan_without_time_no_index_not_run(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=_plan_no_time)
    c = report(b, index=False)[0]["P3-INT-02"]
    assert c["status"] == "not-run" and "QMS index" in c["reason"] and "R15-05" in c["reason"], c


def test_a9_plan_without_time_other_failure_still_fails(tmp_path):
    def mut(d):
        _plan_no_time(d)
        events([["2026-10-04T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"]])(d)
    c = report(make_l3(tmp_path / "pkg", mutate=mut), index=False)[0]["P3-INT-02"]
    assert c["status"] == "fail" and has(c, "first acceptance-test use"), c


# ---- C8: an unreadable hitl_log.parquet does not put the local path into the report -----------------------------

def test_c8_hitl_error_has_no_absolute_path(tmp_path):
    def mut(d):
        d.files["evidence/hitl_log.parquet"] = b"PAR1 this is not a fictional parquet file PAR1"
    b = make_l3(tmp_path / "pkg", mutate=mut)
    pkg = package.load(b.root)
    _, _, probs = level3.hitl_log(pkg)
    assert probs and level3.HITL_LOG in probs[0]
    root = os.path.abspath(b.root)
    for p in probs:
        assert root not in p and root.replace("\\", "/") not in p and str(tmp_path) not in p, p
    c = report(b)[0]["P3-HIT-01"]
    assert c["status"] == "fail"
    assert not any(str(tmp_path) in m or str(tmp_path).replace("\\", "/") in m for m in msgs(c)), msgs(c)

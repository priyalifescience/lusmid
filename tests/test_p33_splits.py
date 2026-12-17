"""P33: split checks P3-SPL-01 to P3-SPL-05 (spec 4.6; R6-27, R6-28, R6-29, R6-31, R6-06a, R4-16, R5-13).
FICTIONAL data only: every package is built by tests/helpers_l3.py."""
import csv
import io
import json

import pytest

from helpers_l2 import csv_bytes, fld, table
from helpers_l3 import MODEL_ID, MODEL_VERSION, TABLE, make_l3
from lusmid.cli import validate

DATA = f"data/{TABLE}.csv"
SPLITS = "evidence/splits.csv"
SPLIT = "evidence/split.json"
IU = "evidence/intended_use.json"
P33 = ("P3-SPL-01", "P3-SPL-02", "P3-SPL-03", "P3-SPL-04", "P3-SPL-05")


def run(b, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, **kw)
    return {c["id"]: c for c in rep["checks"]}


def build(tmp_path, mutate=None, **kw):
    return run(make_l3(tmp_path / "pkg", mutate=mutate, **kw))


def edit_csv(d, rel, fn):
    rows = list(csv.reader(io.StringIO(d.files[rel].decode("utf-8"))))
    header, body = rows[0], rows[1:]
    fn(header, body)
    d.files[rel] = csv_bytes(header, body)


def set_where(d, rel, key_col, key, col, value):
    def fn(h, b):
        for r in b:
            if r[h.index(key_col)] == key:
                r[h.index(col)] = value
    edit_csv(d, rel, fn)


def schema(d):
    return next(r for r in d.desc["resources"] if r["name"] == TABLE)["schema"]


def drop_column(d, name):
    def fn(h, b):
        i = h.index(name)
        h.pop(i)
        for r in b:
            r.pop(i)
    edit_csv(d, DATA, fn)
    s = schema(d)
    s["fields"] = [f for f in s["fields"] if f["name"] != name]
    s["foreignKeys"] = [fk for fk in s.get("foreignKeys", []) if name not in fk["fields"]]
    if not s["foreignKeys"]:
        s.pop("foreignKeys")


def ids(d, split):
    return [r["batch_id"] for r in d.notes["rows"] if r["split"] == split]


def fails(c, cid, rule, status="fail", text=None):
    assert c[cid]["status"] == status, c[cid]
    msgs = [f["message"] for f in c[cid].get("findings", [])]
    assert any(rule in m and (text is None or text in m) for m in msgs), msgs


def test_good_package_passes(tmp_path):
    c = build(tmp_path)
    for cid in P33:
        assert c[cid]["status"] == "pass", c[cid]


@pytest.mark.parametrize("role", ["development", "test"])
def test_good_package_passes_by_role(tmp_path, role):
    c = build(tmp_path, role=role)
    for cid in ("P3-SPL-01", "P3-SPL-02", "P3-SPL-03"):
        assert c[cid]["status"] == "pass", c[cid]


# ---- P3-SPL-01 (R6-27) -----------------------------------------------------------------------------------------

def test_spl01_missing_splits_csv(tmp_path):
    def mut(d):
        d.files.pop(SPLITS)
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "splits"]
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="not found")


def test_spl01_record_not_in_package(tmp_path):
    def mut(d):
        edit_csv(d, SPLITS, lambda h, b: b.append(["FX-B-9999", "train", "FX-B-9999", "", "", TABLE]))
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="present in the package")


def test_spl01_record_listed_twice(tmp_path):
    def mut(d):
        edit_csv(d, SPLITS, lambda h, b: b.append(list(b[0])))
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="more than once")


def test_spl01_record_missing(tmp_path):
    def mut(d):
        edit_csv(d, SPLITS, lambda h, b: b.pop(0))
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="not in splits.csv")


def test_spl01_bad_split_value(tmp_path):
    def mut(d):
        set_where(d, SPLITS, "record_id", "FX-B-0001", "split", "validation")
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="'validation'")


def test_spl01_unused_needs_reason(tmp_path):
    def mut(d):
        set_where(d, SPLITS, "record_id", "FX-B-0001", "split", "unused")
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="without a reason")


def _exclusions(d, scope):
    d.files["exclusions.csv"] = csv_bytes(
        ["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at", "retained_in",
         "table"],
        [["FX-B-0001", scope, "TEST_ONLY", "Fictional split-level exclusion", "U-6RB31N",
          "2026-10-10T08:00:00+00:00", "ref-gen-log-01", TABLE]])
    d.desc["resources"].insert(-2, {"name": "exclusions", "path": "exclusions.csv", "lusmid:role": "evidence",
                                    "mediatype": "text/csv", "description": "Excluded records (R9-05)"})


def _exclude(d):
    set_where(d, SPLITS, "record_id", "FX-B-0001", "split", "excluded")
    set_where(d, SPLITS, "record_id", "FX-B-0001", "reason", "fictional instrument fault")


def test_spl01_excluded_needs_exclusions_row(tmp_path):
    fails(build(tmp_path, _exclude), "P3-SPL-01", "R6-27", text="exclusion_scope = split")


def test_spl01_excluded_with_analysis_scope_fails(tmp_path):
    def mut(d):
        _exclude(d)
        _exclusions(d, "analysis")
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="exclusion_scope = split")


def test_spl01_excluded_with_split_exclusion_passes(tmp_path):
    def mut(d):
        _exclude(d)
        _exclusions(d, "split")
    assert build(tmp_path, mut)["P3-SPL-01"]["status"] == "pass"


def _second_table(d):
    d.files["data/line_checks.csv"] = csv_bytes(["check_id", "line_id", "is_synthetic"],
                                                [["FX-LC-01", "L1", "true"], ["FX-LC-02", "L2", "true"]])
    d.desc["resources"].insert(1, table("line_checks", "data/line_checks.csv",
                                        [fld("check_id", "string", "Fictional line check"),
                                         fld("line_id", "string", "Fictional line"),
                                         fld("is_synthetic", "boolean", "Always true")],
                                        ["check_id"], "Fictional line checks (not split)"))


def test_spl01_table_column_required_with_several_tables(tmp_path):
    def mut(d):
        _second_table(d)
        edit_csv(d, SPLITS, lambda h, b: [h.pop()] + [r.pop() for r in b])
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="more than one data table")


def test_spl01_table_column_optional_with_one_table(tmp_path):
    def mut(d):
        edit_csv(d, SPLITS, lambda h, b: [h.pop()] + [r.pop() for r in b])
    assert build(tmp_path, mut)["P3-SPL-01"]["status"] == "pass"


def test_spl01_record_of_unsplit_table(tmp_path):
    def mut(d):
        _second_table(d)
        edit_csv(d, SPLITS, lambda h, b: b.append(["FX-LC-01", "train", "FX-LC-01", "", "", "line_checks"]))
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="does not list in tables")


def test_spl01_split_json_names_unknown_table(tmp_path):
    def mut(d):
        d.docs[SPLIT]["tables"].append("no_such_table")
    fails(build(tmp_path, mut), "P3-SPL-01", "R6-27", text="no_such_table")


# ---- P3-SPL-02 (R6-28) -----------------------------------------------------------------------------------------

def test_spl02_split_unit_overlap(tmp_path):
    def mut(d):
        set_where(d, SPLITS, "record_id", ids(d, "test")[0], "split_unit_id", ids(d, "train")[0])
    fails(build(tmp_path, mut), "P3-SPL-02", "R6-28", text="split_unit_id")


def test_spl02_physical_object_overlap(tmp_path):
    def mut(d):
        set_where(d, SPLITS, "record_id", ids(d, "test")[0], "physical_object_id", "FX-TRAY-07")
        set_where(d, SPLITS, "record_id", ids(d, "tune")[0], "physical_object_id", "FX-TRAY-07")
    fails(build(tmp_path, mut), "P3-SPL-02", "R6-28", text="physical_object_id 'FX-TRAY-07' is in tune and test")


def test_spl02_record_id_overlap(tmp_path):
    def mut(d):
        rid = ids(d, "train")[0]
        edit_csv(d, SPLITS, lambda h, b: b.append([rid, "test", "FX-UNIT-X", "", "", TABLE]))
    fails(build(tmp_path, mut), "P3-SPL-02", "R6-28", text="record_id")


def test_spl02_justified_overlap_passes(tmp_path):
    def mut(d):
        set_where(d, SPLITS, "record_id", ids(d, "test")[0], "physical_object_id", "FX-TRAY-07")
        set_where(d, SPLITS, "record_id", ids(d, "tune")[0], "physical_object_id", "FX-TRAY-07")
        d.docs[SPLIT]["overlaps"] = [{"kind": "physical_object_id", "id": "FX-TRAY-07",
                                      "justification_ref": "ref-sme-memo-01"}]
    assert build(tmp_path, mut)["P3-SPL-02"]["status"] == "pass"


def test_spl02_overlap_justification_not_listed(tmp_path):
    def mut(d):
        set_where(d, SPLITS, "record_id", ids(d, "test")[0], "physical_object_id", "FX-TRAY-07")
        set_where(d, SPLITS, "record_id", ids(d, "tune")[0], "physical_object_id", "FX-TRAY-07")
        d.docs[SPLIT]["overlaps"] = [{"kind": "physical_object_id", "id": "FX-TRAY-07",
                                      "justification_ref": "ref-not-listed-01"}]
    fails(build(tmp_path, mut), "P3-SPL-02", "R5-13", text="ref-not-listed-01")


def test_spl02_empty_split_unit(tmp_path):
    def mut(d):
        set_where(d, SPLITS, "record_id", ids(d, "test")[0], "split_unit_id", "")
    fails(build(tmp_path, mut), "P3-SPL-02", "R6-28", text="split_unit_id is empty")


# ---- P3-SPL-03 (R6-28, R6-29) ----------------------------------------------------------------------------------

def test_spl03_missing_split_json(tmp_path):
    def mut(d):
        d.docs.pop(SPLIT)
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "split"]
    fails(build(tmp_path, mut), "P3-SPL-03", "R6-28", text="not found")


def test_spl03_split_after_training_start(tmp_path):
    def mut(d):
        d.docs[SPLIT]["split_at"] = "2026-10-12T10:00:00+00:00"
    fails(build(tmp_path, mut), "P3-SPL-03", "R6-28", text="training_started_at")


def test_spl03_split_equal_to_training_start_fails(tmp_path):
    def mut(d):
        d.docs[SPLIT]["split_at"] = "2026-10-12T09:00:00+00:00"
        d.docs["provenance.json"]["activities"][2]["started_at"] = "2026-10-12T09:00:00+00:00"
        d.docs["provenance.json"]["activities"][2]["ended_at"] = "2026-10-12T09:00:02+00:00"
    fails(build(tmp_path, mut), "P3-SPL-03", "R6-28", text="not earlier than")


def test_spl03_split_after_normalisation(tmp_path):
    def mut(d):
        d.docs[SPLIT]["split_at"] = "2026-10-11T12:00:00+00:00"
    c = build(tmp_path, mut)
    fails(c, "P3-SPL-03", "R6-29", text="act-normalise-01")


def test_spl03_normalisation_activity_unknown(tmp_path):
    def mut(d):
        d.docs["evidence/preprocessing.json"]["steps"][0]["activity"] = "act-missing-01"
    fails(build(tmp_path, mut), "P3-SPL-03", "R6-29", text="cannot be shown")


def test_spl03_missing_preprocessing(tmp_path):
    def mut(d):
        d.docs.pop("evidence/preprocessing.json")
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "preprocessing"]
    fails(build(tmp_path, mut), "P3-SPL-03", "R6-29", text="not found")


def test_spl03_missing_model_bindings(tmp_path):
    def mut(d):
        d.files.pop("evidence/model_bindings.csv")
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "model_bindings"]
    fails(build(tmp_path, mut), "P3-SPL-03", "R6-28", text="not found")


def _captured_after(d, test_time="2026-10-14T08:00:00+00:00", field=True):
    sp = d.docs[SPLIT]
    sp["method"] = "captured_after_training"
    sp["model_id"], sp["model_version"] = MODEL_ID, MODEL_VERSION
    if not field:
        return
    test = set(ids(d, "test"))

    def fn(h, b):
        h.append("captured_at")
        for r in b:
            r.append(test_time if r[0] in test else "2026-10-06T09:00:00+00:00")
    edit_csv(d, DATA, fn)
    schema(d)["fields"].append(fld("captured_at", "datetime", "When the fictional record was captured",
                                   **{"lusmid:alcoa": "recorded_at"}))


def test_spl03_captured_after_training_passes(tmp_path):
    assert build(tmp_path, _captured_after)["P3-SPL-03"]["status"] == "pass"


def test_spl03_captured_before_training_end(tmp_path):
    fails(build(tmp_path, lambda d: _captured_after(d, "2026-10-12T14:00:00+00:00")), "P3-SPL-03", "R6-28",
          text="not after the latest training_ended_at")


def test_spl03_captured_after_training_no_creation_time(tmp_path):
    fails(build(tmp_path, lambda d: _captured_after(d, field=False)), "P3-SPL-03", "R6-28", text="cannot be shown")


def test_spl03_captured_after_training_unbound_model(tmp_path):
    def mut(d):
        _captured_after(d)
        d.docs[SPLIT]["model_version"] = "9.9.9"
    fails(build(tmp_path, mut), "P3-SPL-03", "R6-28", text="no readable training_ended_at")


# ---- P3-SPL-04 (R6-31, R4-16) ----------------------------------------------------------------------------------

def _min_n(n):
    def mut(d):
        d.docs[IU]["subgroups"][0]["min_test_n"] = n
    return mut


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_spl04_under_size(tmp_path, crit, status):
    fails(build(tmp_path, _min_n(9), criticality=crit), "P3-SPL-04", "R6-31", status,
          text="has 8 test records, below min_test_n 9")


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_spl04_empty_subgroup(tmp_path, crit, status):
    def mut(d):
        set_where(d, DATA, "batch_id", ids(d, "train")[0], "product_id", "FX-P3")
    fails(build(tmp_path, mut, criticality=crit), "P3-SPL-04", "R6-31", status, text="FX-P3 has no test records")


def test_spl04_justification_covers(tmp_path):
    def mut(d):
        _min_n(9)(d)
        d.docs[IU]["subgroups"][0]["justification_ref"] = "ref-sme-memo-01"
    assert build(tmp_path, mut, criticality="critical")["P3-SPL-04"]["status"] == "pass"


def test_spl04_justification_not_listed(tmp_path):
    def mut(d):
        d.docs[IU]["subgroups"][0]["justification_ref"] = "ref-not-listed-01"
    fails(build(tmp_path, mut), "P3-SPL-04", "R5-13")


def test_spl04_subgroup_without_column(tmp_path):
    def mut(d):
        d.docs[IU]["subgroups"].append({"id": "shift", "definition": "Fictional shift", "min_test_n": 2,
                                        "rationale_ref": "ref-sme-memo-01"})
    fails(build(tmp_path, mut, criticality="critical"), "P3-SPL-04", "R6-31", text="'shift'")


def test_spl04_missing_intended_use(tmp_path):
    def mut(d):
        d.docs.pop(IU)
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "intended_use"]
    fails(build(tmp_path, mut), "P3-SPL-04", "R6-31", text="not found")


# ---- P3-SPL-05 (R6-06a, R4-16) ---------------------------------------------------------------------------------

def _entered(d):
    for rid in ids(d, "test")[:2]:
        set_where(d, DATA, "batch_id", rid, "review_status", "entered")
    schema(d)["lusmid:reviewState"] = "includes_not_final"


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_spl05_not_final(tmp_path, crit, status):
    fails(build(tmp_path, _entered, criticality=crit), "P3-SPL-05", "R6-06a", status,
          text="2 test records")


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_spl05_empty_review_status(tmp_path, crit, status):
    def mut(d):
        set_where(d, DATA, "batch_id", ids(d, "test")[0], "review_status", "")
    fails(build(tmp_path, mut, criticality=crit), "P3-SPL-05", "R6-06a", status, text="(empty)")


def test_spl05_not_final_train_record_is_not_this_check(tmp_path):
    def mut(d):
        set_where(d, DATA, "batch_id", ids(d, "train")[0], "review_status", "entered")
    assert build(tmp_path, mut, criticality="critical")["P3-SPL-05"]["status"] == "pass"


def test_spl05_justification_covers(tmp_path):
    def mut(d):
        _entered(d)
        d.docs[SPLIT]["review_justification_ref"] = "ref-sme-memo-01"
    assert build(tmp_path, mut, criticality="critical")["P3-SPL-05"]["status"] == "pass"


def test_spl05_justification_not_listed(tmp_path):
    def mut(d):
        _entered(d)
        d.docs[SPLIT]["review_justification_ref"] = "ref-not-listed-01"
    fails(build(tmp_path, mut), "P3-SPL-05", "R5-13")


@pytest.mark.parametrize("crit", ["critical", "non_critical"])
def test_spl05_no_review_field(tmp_path, crit):
    """P40-B5: no review workflow declared (no review column, no reviewState): R6-06a does not apply."""
    c = build(tmp_path, lambda d: drop_column(d, "review_status"), criticality=crit)["P3-SPL-05"]
    assert c["status"] == "pass" and "no review workflow" in json.dumps(c), c


def test_spl05_no_review_field_all_final_passes(tmp_path):
    def mut(d):
        drop_column(d, "review_status")
        schema(d)["lusmid:reviewState"] = "all_final"
    assert build(tmp_path, mut, criticality="critical")["P3-SPL-05"]["status"] == "pass"


def test_spl05_no_code_list(tmp_path):
    def mut(d):
        s = schema(d)
        s.pop("foreignKeys")
        next(f for f in s["fields"] if f["name"] == "review_status").pop("lusmid:vocabulary")
    fails(build(tmp_path, mut, criticality="critical"), "P3-SPL-05", "R6-06a", text="code list")


def test_spl05_alcoa_mapped_column(tmp_path):
    """The review-status column is found by the alcoaMap review_status role first (R6-06a)."""
    def mut(d):
        def fn(h, b):
            h.append("qc_state")
            for r in b:
                r.append("entered" if r[0] == ids(d, "test")[0] else "approved")
        edit_csv(d, DATA, fn)
        s = schema(d)
        s["fields"].append(fld("qc_state", "string", "Fictional QC review state",
                               **{"lusmid:vocabulary": "codelists/review_status.csv"}))
        s["lusmid:alcoaMap"] = {"review_status": "qc_state"}
    fails(build(tmp_path, mut, criticality="critical"), "P3-SPL-05", "R6-06a", text="1 test records")


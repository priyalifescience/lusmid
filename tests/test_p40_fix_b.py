"""P40 fix B: review findings B1-B8 on src/lusmid/checks/l3_splits.py (P3-SPL-01 to -05, P3-LEAK-01, P3-LAB-01).
Decisions: build/spec_issues_P40_B.md. FICTIONAL data only: every package is built by tests/helpers_l3.py."""
import csv
import datetime as dt
import io

import pytest

from helpers_l2 import csv_bytes, fld
from helpers_l3 import FEATURES, TABLE, make_l3
from lusmid import package
from lusmid.checks import l3_splits
from lusmid.checks.l3_splits import feature_hash, normalise_value, record_hashes
from lusmid.cli import validate

DATA = f"data/{TABLE}.csv"
SPLITS = "evidence/splits.csv"
IU = "evidence/intended_use.json"
UTC = dt.timezone.utc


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


def schema(d):
    return next(r for r in d.desc["resources"] if r["name"] == TABLE)["schema"]


def msgs(c):
    return [f["message"] for f in c.get("findings", [])]


def has(c, *parts):
    return any(all(p in m for p in parts) for m in msgs(c))


# ---- B1: a native Parquet timestamp is a readable creation time ------------------------------------------------

def _to_parquet(created, extra_features=False):
    """Data table as Parquet with a native timestamp column `recorded_at` (lusmid:alcoa = recorded_at);
    split.json method captured_after_training for the bound model (training ended 2026-10-12T15:00Z)."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    def mut(d):
        rows = d.notes["rows"]
        num = ["granulation_temp", "dryer_inlet_temp", "tablet_hardness", "api_moisture", "granulation_temp_z"]
        cols = {"batch_id": pa.array([r["batch_id"] for r in rows], pa.string()),
                "product_id": pa.array([r["product_id"] for r in rows], pa.string()),
                "line_id": pa.array([r["line_id"] for r in rows], pa.string())}
        cols.update({n: pa.array([r[n] for r in rows], pa.float64()) for n in num})
        cols.update({
            "diss_at_risk": pa.array([r["diss_at_risk"] for r in rows], pa.bool_()),
            "label_batch_id": pa.array([r["label_batch_id"] for r in rows], pa.string()),
            "review_status": pa.array([r["review_status"] for r in rows], pa.string()),
            "is_synthetic": pa.array([True for _ in rows], pa.bool_())})
        tz = created.tzinfo is not None
        cols["recorded_at"] = pa.array([created for _ in rows], pa.timestamp("us", tz="UTC" if tz else None))
        buf = io.BytesIO()
        pq.write_table(pa.table(cols), buf)
        del d.files[DATA]
        d.files[f"data/{TABLE}.parquet"] = buf.getvalue()
        res = d.desc["resources"][0]
        res.update(path=f"data/{TABLE}.parquet", format="parquet", mediatype="application/vnd.apache.parquet")
        res.pop("encoding", None)
        res["schema"]["fields"].append(fld("recorded_at", "datetime", "Record creation time",
                                           **{"lusmid:alcoa": "recorded_at"}))
        sp = d.docs["evidence/split.json"]
        sp["method"] = "captured_after_training"
        sp["model_id"], sp["model_version"] = "FX-DISS-RISK", "1.0.0"
        if extra_features:
            d.docs[IU]["input_features"] = list(FEATURES) + ["diss_at_risk", "recorded_at"]
    return mut


def test_b1_parquet_timestamp_after_training_passes(tmp_path):
    c = build(tmp_path, _to_parquet(dt.datetime(2026, 11, 1, 10, 0, tzinfo=UTC)), criticality="critical")
    assert c["P3-SPL-03"]["status"] == "pass", c["P3-SPL-03"]


def test_b1_parquet_timestamp_before_training_fails(tmp_path):
    c = build(tmp_path, _to_parquet(dt.datetime(2026, 10, 1, 10, 0, tzinfo=UTC)))["P3-SPL-03"]
    assert c["status"] == "fail" and has(c, "not after the latest training_ended_at", "R6-28"), c


def test_b1_parquet_naive_timestamp_is_not_readable(tmp_path):
    c = build(tmp_path, _to_parquet(dt.datetime(2026, 11, 1, 10, 0)))["P3-SPL-03"]
    assert c["status"] == "fail" and has(c, "no readable creation time"), c


# ---- B2: dataset_role development holds train and tune only; test holds the test split --------------------------

def _restore(split):
    """The role helpers list the other splits as unused (R4-18); put them back as `split`."""
    def mut(d):
        def fn(h, b):
            for r in b:
                if r[h.index("split")] == "unused":
                    r[h.index("split")] = split
                    r[h.index("reason")] = ""
        edit_csv(d, SPLITS, fn)
    return mut


def test_b2_development_with_test_rows_fails(tmp_path):
    c = build(tmp_path, _restore("test"), role="development")["P3-SPL-01"]
    assert c["status"] == "fail" and has(c, "16 records", "development", "R4-18"), c


def test_b2_test_package_with_train_tune_rows_warns(tmp_path):
    c = build(tmp_path, _restore("train"), role="test")["P3-SPL-01"]
    assert c["status"] == "warn" and has(c, "32 records", "train or tune", "R4-18"), c


def test_b2_development_without_test_rows_passes(tmp_path):
    def mut(d):
        def fn(h, b):
            for r in b:
                if r[h.index("split")] == "test":
                    r[h.index("split")] = "unused"
                    r[h.index("reason")] = "held out in the sealed test package"
        edit_csv(d, SPLITS, fn)
    assert build(tmp_path, mut, role="development")["P3-SPL-01"]["status"] == "pass"


def test_b2_test_package_with_test_rows_only_passes(tmp_path):
    def mut(d):
        def fn(h, b):
            for r in b:
                if r[h.index("split")] in ("train", "tune"):
                    r[h.index("split")] = "unused"
                    r[h.index("reason")] = "development records, kept for traceability"
        edit_csv(d, SPLITS, fn)
    assert build(tmp_path, mut, role="test")["P3-SPL-01"]["status"] == "pass"


# ---- B3: a list-form lusmid:subgroup marker counts in P3-SPL-04 ------------------------------------------------

def _list_marker(min_test_n=None):
    def mut(d):
        for f in schema(d)["fields"]:
            if f["name"] == "product_id":
                f["lusmid:subgroup"] = ["product"]
        if min_test_n is not None:
            for sg in d.docs[IU]["subgroups"]:
                if sg["id"] == "product":
                    sg["min_test_n"] = min_test_n
    return mut


def test_b3_list_marker_counted(tmp_path):
    assert build(tmp_path, _list_marker(), criticality="critical")["P3-SPL-04"]["status"] == "pass"


def test_b3_list_marker_counts_below_minimum(tmp_path):
    c = build(tmp_path, _list_marker(10), criticality="critical")["P3-SPL-04"]
    assert c["status"] == "fail" and has(c, "subgroup product value FX-P1 has 8 test records", "below min_test_n 10"), c


# ---- B4: aggregate normalisation detected by fitted_on, aggregate flag or a widened kind list --------------------

@pytest.mark.parametrize("step,aggregate", [
    ({"kind": "z-score"}, True),
    ({"kind": "zscore"}, True),
    ({"kind": "min-max"}, True),
    ({"kind": "MinMax scaling"}, True),
    ({"kind": "PCA"}, True),
    ({"kind": "whitening"}, True),
    ({"kind": "mean centring"}, True),
    ({"kind": "centering"}, True),
    ({"kind": "standardization"}, True),
    ({"kind": "imputation", "parameters": {"method": "median"}}, True),
    ({"kind": "mean imputation"}, True),
    ({"kind": "imputation", "parameters": {"method": "constant", "value": 0}}, False),
    ({"kind": "binning"}, True),
    ({"kind": "discretisation", "parameters": {"edges": [0, 1, 2]}}, False),
    ({"kind": "feature_transform", "parameters": {"fitted_on": "train"}}, True),
    ({"kind": "feature_transform", "parameters": {"aggregate": True}}, True),
    ({"kind": "feature_transform", "parameters": {"aggregate": False}}, False),
    ({"kind": "unit_conversion"}, False),
    ({"kind": "log_transform"}, False),
])
def test_b4_is_aggregate(step, aggregate):
    assert l3_splits._is_aggregate(step) is aggregate


def _step_before_split(kind, parameters):
    def mut(d):
        st = d.docs["evidence/preprocessing.json"]["steps"][0]
        st["kind"], st["parameters"] = kind, parameters
        for a in d.docs["provenance.json"]["activities"]:
            if a["id"] == "act-normalise-01":
                a["started_at"], a["ended_at"] = "2026-10-09T15:00:00+00:00", "2026-10-09T15:00:02+00:00"
                # P53-B2: provenance activities on the lineage are judged too, so the activity says what the step does
                a["parameters"] = dict(parameters, method=kind)
    return mut


@pytest.mark.parametrize("kind,parameters", [("z-score", {"mean": 1.0, "sd": 1.0}),
                                             ("feature_transform", {"fitted_on": "all"})])
def test_b4_aggregate_step_before_split_fails(tmp_path, kind, parameters):
    c = build(tmp_path, _step_before_split(kind, parameters))["P3-SPL-03"]
    assert c["status"] == "fail" and has(c, "before split_at", "R6-29"), c


def test_b4_non_aggregate_step_before_split_passes(tmp_path):
    c = build(tmp_path, _step_before_split("unit_conversion", {"from": "degF", "to": "Cel"}))["P3-SPL-03"]
    assert c["status"] == "pass", c


# ---- B5: no review workflow declared -> nothing to check (R6-06a "where the source has a review workflow") -------

def _drop_review(d):
    def fn(h, b):
        j = h.index("review_status")
        h.pop(j)
        for r in b:
            r.pop(j)
    edit_csv(d, DATA, fn)
    s = schema(d)
    s["fields"] = [f for f in s["fields"] if f["name"] != "review_status"]
    s.pop("foreignKeys", None)


def test_b5_no_review_workflow_passes(tmp_path):
    c = build(tmp_path, _drop_review, criticality="critical")["P3-SPL-05"]
    assert c["status"] == "pass" and "no review workflow declared" in c.get("reason", "") and "R6-06a" in c["reason"], c


def test_b5_declared_workflow_without_status_still_fails(tmp_path):
    def mut(d):
        _drop_review(d)
        schema(d)["lusmid:reviewState"] = "includes_not_final"
    c = build(tmp_path, mut, criticality="critical")["P3-SPL-05"]
    assert c["status"] == "fail" and has(c, "no review-status field"), c


# ---- B6: the normalised feature hash does not depend on the file format ----------------------------------------

BOOL_YN = {"type": "boolean", "trueValues": ["Y"], "falseValues": ["N"]}


def test_b6_boolean_csv_true_values_equal_native():
    assert normalise_value("Y", False, BOOL_YN) == normalise_value(True, False) == "true"
    assert normalise_value("N", False, BOOL_YN) == normalise_value(False, True) == "false"


def test_b6_datetime_canonical_utc():
    f = {"type": "datetime"}
    native = dt.datetime(2026, 10, 1, 10, 0, tzinfo=UTC)
    want = "2026-10-01T10:00:00Z"
    assert normalise_value(native, False) == want
    assert normalise_value("2026-10-01T10:00:00Z", False, f) == want
    assert normalise_value("2026-10-01T10:00:00+00:00", False, f) == want
    assert normalise_value("2026-10-01T12:00:00+02:00", False, f) == want
    assert normalise_value(dt.datetime(2026, 10, 1, 10, 0), False) == "2026-10-01T10:00:00"  # naive kept as ISO


def test_b6_date_and_numbers():
    assert normalise_value(dt.date(2026, 10, 1), False) == normalise_value("2026-10-01", False, {"type": "date"})
    assert normalise_value("-0", True) == normalise_value("0", True) == normalise_value(-0.0, False) == "0.0"
    assert normalise_value("-0.0", True, {"type": "number"}) == "0.0"
    assert (normalise_value(1, True) == normalise_value(1.0, False) == normalise_value("1.0", True, {"type": "number"})
            == normalise_value("1", True, {"type": "integer"}) == "1.0")
    assert normalise_value(1.23456789, True) == "1.23457"
    assert normalise_value("55.0", True) == normalise_value(55, True) == "55.0"  # P34 form kept
    assert normalise_value("  Ab C ", False, {"type": "string"}) == "ab c"


def _csv_typed(d):
    """CSV with diss_at_risk as Y/N (trueValues) and recorded_at text at +02:00, the same instants as the Parquet
    copy; both extra columns are input features."""
    def fn(h, b):
        h.append("recorded_at")
        j = h.index("diss_at_risk")
        for r in b:
            r[j] = "Y" if r[j] == "true" else "N"
            r.append("2026-11-01T12:00:00+02:00")
    edit_csv(d, DATA, fn)
    for f in schema(d)["fields"]:
        if f["name"] == "diss_at_risk":
            f["trueValues"], f["falseValues"] = ["Y"], ["N"]
    schema(d)["fields"].append(fld("recorded_at", "datetime", "Record creation time",
                                   **{"lusmid:alcoa": "recorded_at"}))
    d.docs[IU]["input_features"] = list(FEATURES) + ["diss_at_risk", "recorded_at"]


def test_b6_csv_and_parquet_hash_alike(tmp_path):
    feats = list(FEATURES) + ["diss_at_risk", "recorded_at"]
    a = make_l3(tmp_path / "csv", mutate=_csv_typed)
    b = make_l3(tmp_path / "pq", mutate=_to_parquet(dt.datetime(2026, 11, 1, 10, 0, tzinfo=UTC), True))
    ha, _ = record_hashes(package.load(a.root), feats)
    hb, _ = record_hashes(package.load(b.root), feats)
    assert len(ha) == 48 and ha == hb
    # a producer hashing native values gets the same hash
    r = a.draft.notes["rows"][0]
    native = [normalise_value(r[f], True) for f in FEATURES]
    native += [normalise_value(r["diss_at_risk"], False), normalise_value(dt.datetime(2026, 11, 1, 10, tzinfo=UTC), False)]
    assert ha[(TABLE, r["batch_id"])] == feature_hash(native)


def test_b6_good_package_manifest_still_matches(tmp_path):
    """The helper's manifest (normalise_value(float, True)) still equals the check's hashes of the CSV test rows."""
    b = make_l3(tmp_path / "pkg", role="development")
    hashes, _ = record_hashes(package.load(b.root), FEATURES)
    tests = {r["batch_id"] for r in b.draft.notes["rows"] if r["split"] == "test"}
    want = {feature_hash([normalise_value(r[f], True) for f in FEATURES])
            for r in b.draft.notes["rows"] if r["split"] == "test"}
    assert {h for (t, rid), h in hashes.items() if rid in tests} == want


# ---- B7: an unreadable record key is reported, not passed silently ---------------------------------------------

def _composite_key(d):
    schema(d)["primaryKey"] = ["batch_id", "product_id"]


def test_b7_unreadable_record_key_reported(tmp_path):
    c = build(tmp_path, _composite_key, criticality="critical")
    for cid in ("P3-SPL-04", "P3-SPL-05", "P3-LAB-01"):
        assert c[cid]["status"] == "fail" and has(c[cid], "record key", "lusmid_record_id"), (cid, c[cid])
    assert c["P3-LEAK-01"]["status"] == "warn" and has(c["P3-LEAK-01"], "record key"), c["P3-LEAK-01"]


def test_b7_non_critical_reports_warning(tmp_path):
    c = build(tmp_path, _composite_key)
    for cid in ("P3-SPL-04", "P3-SPL-05", "P3-LAB-01"):
        assert c[cid]["status"] == "warn" and has(c[cid], "record key"), (cid, c[cid])


# ---- B8: LEAK-01 warns when nothing was compared ---------------------------------------------------------------

def _all(split):
    def mut(d):
        def fn(h, b):
            for r in b:
                r[h.index("split")] = split
        edit_csv(d, SPLITS, fn)
    return mut


@pytest.mark.parametrize("role,split", [("test", "train"), ("full", "train"), ("full", "test")])
def test_b8_nothing_to_compare_warns(tmp_path, role, split):
    """A full package needs both sides; a test package warns only with no test records (its comparison with
    train/tune runs in the development package against the test manifest, R4-18)."""
    c = build(tmp_path, _all(split), role=role)["P3-LEAK-01"]
    assert c["status"] == "warn" and has(c, "nothing to compare", "R6-32"), c


def test_b8_good_test_package_does_not_warn(tmp_path):
    assert build(tmp_path, role="test")["P3-LEAK-01"]["status"] == "pass"


def test_b8_good_full_package_still_passes(tmp_path):
    assert build(tmp_path)["P3-LEAK-01"]["status"] == "pass"

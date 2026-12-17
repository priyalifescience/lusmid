"""P34: P3-LEAK-01 (R6-32, R4-18) and P3-LAB-01 (R6-33, R4-16, R5-13) (spec 4.6).
FICTIONAL data only: every package is built by tests/helpers_l3.py."""
import csv
import io

import pytest

from helpers_l2 import csv_bytes
from helpers_l3 import FEATURES, LABELLER, LABELLER2, TABLE, make_l3
from lusmid.checks.l3_splits import feature_hash, normalise_value
from lusmid.cli import validate

DATA = f"data/{TABLE}.csv"
LABELS = "evidence/labels.json"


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


def set_where(d, key, col, value):
    def fn(h, b):
        for r in b:
            if r[h.index("batch_id")] == key:
                r[h.index(col)] = value
    edit_csv(d, DATA, fn)


def ids(d, split):
    return [r["batch_id"] for r in d.notes["rows"] if r["split"] == split]


def fails(c, cid, rule, status="fail", text=None):
    assert c[cid]["status"] == status, c[cid]
    msgs = [f["message"] for f in c[cid].get("findings", [])]
    assert any(rule in m and (text is None or text in m) for m in msgs), msgs


def copy_features(d, src, dst, tweak=None):
    """Give record `dst` the input-feature values of record `src` (optionally changed by `tweak`)."""
    def fn(h, b):
        row = {r[h.index("batch_id")]: r for r in b}
        for f in FEATURES:
            v = row[src][h.index(f)]
            row[dst][h.index(f)] = tweak(f, v) if tweak else v
    edit_csv(d, DATA, fn)


# ---- normalised feature hash -----------------------------------------------------------------------------------

def test_normalise_value():
    assert normalise_value("55.0", True) == normalise_value(55, True) == "55.0"
    assert normalise_value(1.23456789, True) == "1.23457"
    assert normalise_value("  Ab C ", False) == "ab c"
    assert normalise_value(None, True) == ""
    assert normalise_value("x", True) == "x"
    assert normalise_value(True, False) == "true"
    assert feature_hash(["1.0", "a"]) != feature_hash(["1.0a", ""])


# ---- P3-LEAK-01 (R6-32) ----------------------------------------------------------------------------------------

def test_leak01_good_package_passes(tmp_path):
    assert build(tmp_path)["P3-LEAK-01"]["status"] == "pass"


def test_leak01_near_duplicate_rows(tmp_path):
    def mut(d):
        copy_features(d, ids(d, "train")[0], ids(d, "test")[0])
    c = build(tmp_path, mut)
    fails(c, "P3-LEAK-01", "R6-32", "warn", text="near-duplicate")
    msg = c["P3-LEAK-01"]["findings"][0]["message"]
    assert "FX-B-0009" in msg and "train FX-B-0001" in msg


def test_leak01_near_duplicate_after_normalisation(tmp_path):
    """Numbers equal to 6 significant digits are the same feature value (STAGE3_DESIGN 6)."""
    def mut(d):
        copy_features(d, ids(d, "tune")[0], ids(d, "test")[0], lambda f, v: f"  {float(v) + 1e-7} ")
    fails(build(tmp_path, mut), "P3-LEAK-01", "R6-32", "warn", text="tune FX-B-0007")


def test_leak01_never_an_error(tmp_path):
    def mut(d):
        copy_features(d, ids(d, "train")[0], ids(d, "test")[0])
    c = build(tmp_path, mut, criticality="critical")
    assert c["P3-LEAK-01"]["status"] == "warn"


def test_leak01_images_not_run_warning(tmp_path):
    def mut(d):
        d.files["images/fx_tablet_0001.png"] = b"\x89PNG\r\n\x1a\nfictional-bytes"
        d.desc["resources"].insert(-2, {"name": "tablet_image", "path": "images/fx_tablet_0001.png",
                                        "lusmid:role": "payload", "mediatype": "image/png",
                                        "description": "Fictional tablet image"})
    fails(build(tmp_path, mut), "P3-LEAK-01", "R6-32", "warn",
          text="perceptual-hash comparison not run: no imaging library")


def test_leak01_development_not_run_and_not_blocking(tmp_path):
    """CODE01-B CC-21, CC-22 (R4-18): no test manifest; the comparison runs in the custody run, and the not-run
    does not stop the Level 3 advisory."""
    b = make_l3(tmp_path / "pkg", role="development")
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    c = {x["id"]: x for x in rep["checks"]}["P3-LEAK-01"]
    assert c["status"] == "not-run" and c["reason"].startswith("development package") and "R4-18" in c["reason"]
    assert rep["level3"]["checks_pass"] is True and rep["level3"]["would_confirm"] is True


def test_leak01_out_of_scope_for_monitoring(tmp_path):
    """P53-B5: only a monitoring package without a test split or a train/tune pair keeps LEAK-01 out of scope."""
    def baseline_only(d):
        edit_csv(d, "evidence/splits.csv", lambda h, rows: rows.__setitem__(
            slice(None), [r for r in rows if r[h.index("split")] == "train"]))
    c = build(tmp_path, baseline_only, role="monitoring")["P3-LEAK-01"]
    assert c["status"] == "not-run" and "R4-18" in c["reason"]


# ---- P3-LAB-01 (R6-33, R4-16, R5-13) ---------------------------------------------------------------------------

def lab(d):
    return d.docs[LABELS]["labels"][0]


def batch(d, bid):
    return next(b for b in lab(d)["batches"] if b["id"] == bid)


def test_lab01_good_package_passes(tmp_path):
    assert build(tmp_path, criticality="critical")["P3-LAB-01"]["status"] == "pass"


def test_lab01_missing_labels(tmp_path):
    def mut(d):
        d.docs.pop(LABELS)
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "labels"]
    fails(build(tmp_path, mut), "P3-LAB-01", "R6-33", text="not found")


@pytest.mark.parametrize("key", ["procedure_ref", "labeller_qualification_ref"])
def test_lab01_refs_listed(tmp_path, key):
    def mut(d):
        d.docs[LABELS][key] = "ref-not-listed-01"
    fails(build(tmp_path, mut), "P3-LAB-01", "R5-13", text=key)


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_lab01_verifier_is_labeller(tmp_path, crit, status):
    def mut(d):
        batch(d, "LB-TEST-01")["verifiers"] = [LABELLER2]
    fails(build(tmp_path, mut, criticality=crit), "P3-LAB-01", "R6-33", status,
          text="no verifier who is not a labeller")


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_lab01_no_verifier(tmp_path, crit, status):
    def mut(d):
        batch(d, "LB-TEST-01")["verifiers"] = []
    fails(build(tmp_path, mut, criticality=crit), "P3-LAB-01", "R6-33", status, text="LB-TEST-01")


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_lab01_agreement_missing(tmp_path, crit, status):
    def mut(d):
        batch(d, "LB-TEST-01").pop("agreement")
    fails(build(tmp_path, mut, criticality=crit), "P3-LAB-01", "R6-33", status, text="agreement statistic")


def test_lab01_dev_batch_is_not_checked(tmp_path):
    """Only test labels are checked: a train/tune batch whose verifier is its labeller is not a P3-LAB-01 finding."""
    def mut(d):
        batch(d, "LB-DEV-01")["verifiers"] = [LABELLER]
    assert build(tmp_path, mut, criticality="critical")["P3-LAB-01"]["status"] == "pass"


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_lab01_test_record_unknown_batch(tmp_path, crit, status):
    def mut(d):
        set_where(d, ids(d, "test")[0], "label_batch_id", "LB-UNKNOWN-09")
    fails(build(tmp_path, mut, criticality=crit), "P3-LAB-01", "R6-33", status, text="LB-UNKNOWN-09")


def test_lab01_test_record_without_batch(tmp_path):
    def mut(d):
        set_where(d, ids(d, "test")[0], "label_batch_id", "")
    fails(build(tmp_path, mut, criticality="critical"), "P3-LAB-01", "R6-33", text="no label verification batch")


@pytest.mark.parametrize("key,value", [("field", f"{TABLE}.no_such_label"), ("batch_field", "no_table.batch")])
def test_lab01_field_names_exist(tmp_path, key, value):
    def mut(d):
        lab(d)[key] = value
    fails(build(tmp_path, mut, criticality="critical"), "P3-LAB-01", "R6-33", text=value)


def test_lab01_other_justified_needs_justification(tmp_path):
    def mut(d):
        lab(d)["verification_method"] = "other_justified"
    fails(build(tmp_path, mut, criticality="critical"), "P3-LAB-01", "R6-33", text="other_justified")


def test_lab01_other_justified_unlisted(tmp_path):
    def mut(d):
        lab(d)["verification_method"] = "other_justified"
        lab(d)["justification_ref"] = "ref-not-listed-01"
    fails(build(tmp_path, mut), "P3-LAB-01", "R5-13", text="ref-not-listed-01")


def test_lab01_other_justified_listed_passes(tmp_path):
    def mut(d):
        lab(d)["verification_method"] = "other_justified"
        lab(d)["justification_ref"] = "ref-sme-memo-01"
    assert build(tmp_path, mut, criticality="critical")["P3-LAB-01"]["status"] == "pass"


@pytest.mark.parametrize("crit,status", [("critical", "fail"), ("non_critical", "warn")])
def test_lab01_no_verification_method(tmp_path, crit, status):
    def mut(d):
        lab(d).pop("verification_method")
    fails(build(tmp_path, mut, criticality=crit), "P3-LAB-01", "R6-33", status, text="verification_method")


def test_lab01_equipment_ref_listed(tmp_path):
    def mut(d):
        batch(d, "LB-TEST-01")["equipment_ref"] = "ref-not-listed-01"
    fails(build(tmp_path, mut), "P3-LAB-01", "R5-13", text="equipment_ref")

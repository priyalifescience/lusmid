"""P40 fixer C: regression tests for review findings C1, C3 (P3-MON-01 part), C4, C5, C6 and C7.
See build/spec_issues_P40_C.md. FICTIONAL data only."""
import pytest

from helpers_l2 import csv_bytes
from helpers_l3 import MODEL_ID, MODEL_VERSION, make_l3
from lusmid import level2
from lusmid.checks import l2_gmp_records
from lusmid.cli import validate
from lusmid.report import LEVEL3_NO_C


def run(b, cid, qms=True, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=(b.qms_index if qms else None), **kw)
    return {c["id"]: c for c in rep["checks"]}[cid]


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def iu(d):
    return d.docs["evidence/intended_use.json"]


def labels(d):
    return d.docs["evidence/labels.json"]


def mb(d):
    return d.docs["evidence/monitoring_baseline.json"]


def drop(d, rel, name):
    d.files.pop(rel, None)
    d.docs.pop(rel, None)
    d.desc["resources"][:] = [r for r in d.desc["resources"] if r["name"] != name]


# ---- C1: P2-REL-01 in a release-verification run of a Level 3 / 3+C claim (R6-14 b, R4-03, R4-17) ----------

class _Pkg:
    descriptor = {"name": "fx-fictional"}
    lusmid = {"dataset_version": "1.0.0"}
    record_class = "gmp_record"


class _Opts:
    def __init__(self, level):
        self.level = level


def _pre_report(confirmed, claim, would, crit):
    return {"package": {"canonical_hash": "a" * 64, "record_class": "gmp_record", "name": "fx-fictional",
                        "dataset_version": "1.0.0"},
            "level_claimed": claim, "level_confirmed": confirmed,
            "level3": {"provisional": True, "status": "advisory", "checks_pass": would, "would_confirm": would,
                       "criticality": crit}}


@pytest.mark.parametrize("claim,would,crit", [
    ("3", False, "critical"),        # R4-03 cap: Level 2 holds, Level 3 capped
    ("3+C", False, "critical"),      # module C not implemented
    ("3+C", False, "non_critical"),  # module C not implemented
    ("3", False, "non_critical"),    # one P3 check failed; Level 2 holds
    ("3", True, "non_critical"),     # would confirm
])
def test_c1_rel01_level3_claim_needs_only_level2_in_pre_release_report(monkeypatch, claim, would, crit):
    rep = _pre_report(2, claim, would, crit)
    monkeypatch.setattr(level2, "read_json", lambda pkg, rel, iri=None: (rep, []))
    assert l2_gmp_records._report_problems(_Pkg(), _Opts(3), "a" * 64) == []


def test_c1_rel01_report_below_level2_still_fails(monkeypatch):
    rep = _pre_report(1, "3", False, "non_critical")
    monkeypatch.setattr(level2, "read_json", lambda pkg, rel, iri=None: (rep, []))
    f = l2_gmp_records._report_problems(_Pkg(), _Opts(3), "a" * 64)
    assert len(f) == 1 and "confirms level 1, less than the level 2" in f[0].message and "R6-14 b" in f[0].message


# ---- C3: non-list JSON where P3-MON-01 expects a list (schema fail, not an internal error) ------------------

@pytest.mark.parametrize("key,value", [("features", 5), ("computed_from_splits", 7), ("features", {"a": 1}),
                                       ("computed_from_splits", "train")])
def test_c3_mon01_non_list_values_fail_cleanly(tmp_path, key, value):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: mb(d).__setitem__(key, value))
    c = run(b, "P3-MON-01")
    assert c["status"] == "fail", c
    assert "internal error" not in c.get("reason", "")
    assert "R6-36" in msgs(c)


def test_c3_mon01_non_dict_feature_items_fail_cleanly(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: mb(d)["features"].append(5))
    c = run(b, "P3-MON-01")
    assert c["status"] == "fail", c
    assert "internal error" not in c.get("reason", "")


# ---- C4: test_events.csv with first_acceptance_test_at instead of used_at (R6-45a, P31-15) ------------------

def events(header, *rows):
    def m(d):
        d.files["evidence/test_events.csv"] = csv_bytes(header, [list(r) for r in rows])
    return m


FAT = ["first_acceptance_test_at", "model_id", "model_version", "purpose"]


def test_c4_use01_first_acceptance_test_at_passes(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events(FAT, ("2026-10-20T10:00:00+00:00", MODEL_ID, MODEL_VERSION,
                                                      "acceptance_test")))
    c = run(b, "P3-USE-01")
    assert c["status"] == "pass", c


def test_c4_use01_first_acceptance_test_at_still_counts_uses(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events(
        FAT, ("2026-10-20T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test"),
        ("2026-11-20T10:00:00+00:00", MODEL_ID, "1.1.0", "acceptance_test")))
    c = run(b, "P3-USE-01")
    assert c["status"] == "warn", c
    assert "2 acceptance-test uses" in msgs(c) and "R6-45a" in msgs(c)


def test_c4_use01_no_time_column_fails(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events(["model_id", "model_version", "purpose"],
                                                (MODEL_ID, MODEL_VERSION, "acceptance_test")))
    c = run(b, "P3-USE-01")
    assert c["status"] == "fail", c
    assert "used_at" in msgs(c) and "first_acceptance_test_at" in msgs(c) and "R6-45a" in msgs(c)


def test_c4_use01_missing_purpose_fails(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events(["used_at", "model_id", "model_version"],
                                                ("2026-10-20T10:00:00+00:00", MODEL_ID, MODEL_VERSION)))
    c = run(b, "P3-USE-01")
    assert c["status"] == "fail", c
    assert "purpose" in msgs(c)


# ---- C5: dataset_role monitoring needs no labels.json for P3-DEC-01 (R4-18) ---------------------------------

def test_c5_dec01_monitoring_role_without_labels_passes(tmp_path):
    b = make_l3(tmp_path / "pkg", role="monitoring",
                mutate=lambda d: drop(d, "evidence/labels.json", "labels"))
    c = run(b, "P3-DEC-01")
    assert c["status"] == "pass", c


def test_c5_dec01_monitoring_role_with_labels_still_binds_them(tmp_path):
    b = make_l3(tmp_path / "pkg", role="monitoring", mutate=lambda d: labels(d).pop("master"))
    c = run(b, "P3-DEC-01")
    assert c["status"] == "fail", c
    assert "evidence/labels.json cites no master" in msgs(c)


def test_c5_dec01_full_role_still_needs_labels(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: drop(d, "evidence/labels.json", "labels"))
    c = run(b, "P3-DEC-01")
    assert c["status"] == "fail", c
    assert "not found" in msgs(c)


# ---- C6: critical package, QMS-pointer masters, no --qms-index: not-run (R15-05; revises P36-10) -----------

PUBLISHED = {"uri": "https://example.org/lusmid-tests/decisions/fx-iu-0007-v1", "document_id": "FX-IU-0007",
             "version": "1", "sha256": "cd" * 32}


def test_c6_dec01_critical_without_index_not_run(tmp_path):
    c = run(make_l3(tmp_path / "pkg", criticality="critical"), "P3-DEC-01", qms=False)
    assert c["status"] == "not-run", c
    assert "missing input" in c["reason"] and "QMS index" in c["reason"] and "R15-05" in c["reason"]


def test_c6_dec01_unknown_criticality_counts_as_critical(tmp_path):
    c = run(make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).pop("criticality")), "P3-DEC-01", qms=False)
    assert c["status"] == "not-run", c
    assert "R15-05" in c["reason"]


def test_c6_dec01_critical_without_index_other_fail_wins(tmp_path):
    b = make_l3(tmp_path / "pkg", criticality="critical", mutate=lambda d: labels(d).pop("master"))
    c = run(b, "P3-DEC-01", qms=False)
    assert c["status"] == "fail", c
    assert "evidence/labels.json cites no master" in msgs(c)


def test_c6_dec01_critical_published_masters_keep_warning(tmp_path):
    def m(d):
        iu(d)["master"] = dict(PUBLISHED)
        labels(d)["master"] = dict(PUBLISHED, document_id="FX-LAB-0003")
    c = run(make_l3(tmp_path / "pkg", criticality="critical", mutate=m), "P3-DEC-01", qms=False)
    assert c["status"] == "warn", c
    assert "R15-03" in msgs(c)


def test_c6_dec01_non_critical_without_index_still_warns(tmp_path):
    c = run(make_l3(tmp_path / "pkg", criticality="non_critical"), "P3-DEC-01", qms=False)
    assert c["status"] == "warn", c
    assert "cannot be verified offline" in msgs(c)


# ---- C7: a 3+C claim carries the R4-06a statement while module C is not built -----------------------------

@pytest.fixture(scope="module")
def good3(tmp_path_factory):
    return make_l3(tmp_path_factory.mktemp("p40c") / "pkg")


@pytest.mark.parametrize("claim", ["3", "3+C"])
def test_c7_level3_claims_state_test_split_not_independent(good3, claim):
    rep, _ = validate(good3.root, quiet=True, qms_index=good3.qms_index, level=claim)
    assert LEVEL3_NO_C in rep["statements"], rep["statements"]
    assert rep["level_confirmed"] <= 2


def test_c7_level2_claim_has_no_level3_statement(good3):
    rep, _ = validate(good3.root, quiet=True, qms_index=good3.qms_index, level="2")
    assert LEVEL3_NO_C not in rep["statements"]

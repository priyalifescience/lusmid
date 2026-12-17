"""P38: Level 3 conformance fixtures (R4-17, R15-13). conformance/level3 holds one good package per dataset role
(development, test, monitoring, full), the fictional gmp_record example, and one broken copy per Level 3 check that
fails (or warns on) only that check. Level 3 is provisional in LUSMID 0.1: every run
confirms at most Level 2 and the level3 block gives the advisory result. Built by scripts/make_fixtures_l3.py."""
import json
import os
import sys

import pytest

from lusmid.cli import _load_checks, validate
from lusmid.registry import REGISTRY
from lusmid.report import LEVEL3_PROVISIONAL, LEVEL_CHECKS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L3 = os.path.join(ROOT, "conformance", "level3")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_fixtures_l3  # noqa: E402

with open(os.path.join(L3, "expected.json"), encoding="utf-8") as _f:
    EXPECTED = json.load(_f)
BROKEN = [e for e in EXPECTED["fixtures"] if e.get("check")]
GOOD = [e for e in EXPECTED["fixtures"] if not e.get("check")]
W_CHECKS = {"P3-LEAK-01", "P3-USE-01"}  # severity W in the clause 4.5 table
CRITICAL_BASE = {"P3-INT-03", "P3-SPL-04", "P3-SPL-05", "P3-LAB-01"}  # R4-16 rows broken in a critical package


def test_every_level_3_check_has_one_fixture():
    _load_checks()
    covered = sorted(e["check"] for e in BROKEN)
    level3 = sorted(cid for cid, c in REGISTRY.items() if c.level == 3 and not cid.startswith("P3C-"))  # module C: P48
    assert covered == sorted(LEVEL_CHECKS[3]) == level3
    assert len(covered) == len(set(covered)) == 23
    assert sorted(m[0] for m in make_fixtures_l3.MUTATIONS) == covered


def test_one_good_package_per_role():
    assert sorted(e["fixture"] for e in GOOD) == ["good_development", "good_full", "good_g5_batch_record_review",
                                                  "good_g5_supplier_data", "good_gmp", "good_monitoring",
                                                  "good_test"]


@pytest.fixture(scope="module")
def results():
    rows = make_fixtures_l3.verify(L3)
    return {r[0]: r for r in rows}


@pytest.fixture(scope="module")
def reports():
    return {e["fixture"]: make_fixtures_l3.run(L3, e) for e in EXPECTED["fixtures"]}


@pytest.mark.parametrize("e", GOOD, ids=lambda e: e["fixture"])
def test_good_packages_would_confirm_level_3(results, reports, e):
    fixture, _, fails, warns, would, ok = results[e["fixture"]]
    g5 = fixture.startswith("good_g5_")  # Annex G.5 critical uses: module C is needed to would-confirm (R4-03)
    assert ok and fails == [] and warns == [] and would is (not g5), (fixture, fails, warns, would)
    rep = reports[e["fixture"]]
    assert rep["level_confirmed"] == 2  # R4-17: Level 3 is never reported as confirmed in 0.1
    blk = rep["level3"]
    assert blk["provisional"] is True and blk["status"] == "advisory" and blk["checks_pass"] is True
    assert LEVEL3_PROVISIONAL in rep["statements"]


def test_roles_scope_the_checks(reports):
    """R4-18: a monitoring package holds a baseline, not a test split; a test package carries no model training."""
    status = {f: {c["id"]: c["status"] for c in reports[f]["checks"]} for f in ("good_monitoring", "good_full")}
    assert all(status["good_full"][cid] in ("pass", "advisory", "n/a-justified") for cid in LEVEL_CHECKS[3])
    assert status["good_monitoring"]["P3-MON-01"] == "pass"
    for cid in ("P3-SPL-01", "P3-SPL-02", "P3-SPL-03", "P3-LEAK-01", "P3-PRE-01", "P3-COV-01"):
        # P53-B5: good_monitoring's splits.csv holds a test split, so it is checked as full and these run and pass
        assert status["good_monitoring"][cid] == "pass", cid
    for f in ("good_development", "good_test", "good_monitoring"):
        assert reports[f]["level3"]["dataset_role"] == f.split("_", 1)[1]


@pytest.mark.parametrize("e", BROKEN, ids=lambda e: e["check"])
def test_broken_fixture_fails_only_its_check(results, reports, e):
    fixture, cid, fails, warns, would, ok = results[e["fixture"]]
    co = e.get("allowed_co_failures") or {}
    if cid in W_CHECKS:
        assert warns == [cid] and fails == [], (cid, fails, warns)
        assert would is True  # a warning does not stop Level 3
    else:
        assert cid in fails and set(fails) <= {cid, *co.get("fail", [])}, (cid, fails)
        assert set(warns) <= set(co.get("warn", [])), (cid, warns)
        assert would is False
    assert ok and reports[fixture]["level_confirmed"] == 2, (cid, fails, warns)


def test_critical_rows_are_broken_in_a_critical_package(reports):
    for cid in CRITICAL_BASE:
        assert reports[cid]["level3"]["criticality"] == "critical", cid
    for e in BROKEN:
        if e["check"] not in CRITICAL_BASE and e["check"] != "P3-SYN-02":
            assert reports[e["fixture"]]["level3"]["criticality"] == "non_critical", e["check"]


def test_co_failures_are_rare_and_explained():
    allowed = [e for e in BROKEN if e.get("allowed_co_failures")]
    assert len(allowed) <= 2
    for e in allowed:
        co = e["allowed_co_failures"]
        assert co["reason"] and (co["fail"] or co["warn"])
        assert sorted([e["check"]] + co["fail"]) == e["expect_fail"] and sorted(co["warn"]) == e["expect_warn"]


def test_run_options_are_recorded_and_present():
    for e in EXPECTED["fixtures"]:
        assert os.path.isfile(os.path.join(L3, "fixtures", e["fixture"], "datapackage.json"))
        assert os.path.isfile(os.path.join(L3, e["options"]["qms_index"])), e["fixture"]


def test_dec_01_needs_the_qms_index():
    """Without --qms-index the masters cannot be verified offline: P3-DEC-01 never passes (a warning in this
    non-critical package)."""
    e = next(e for e in BROKEN if e["check"] == "P3-DEC-01")
    rep, _ = validate(os.path.join(L3, "fixtures", e["fixture"]), quiet=True)
    by = {c["id"]: c for c in rep["checks"]}
    assert by["P3-DEC-01"]["status"] == "warn" and "--qms-index" in by["P3-DEC-01"]["findings"][0]["message"]


def _tree(folder):
    out = {}
    for d, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, folder).replace(os.sep, "/")] = fh.read()
    return out


def test_fixtures_regenerate_byte_identical(tmp_path):
    make_fixtures_l3.make(str(tmp_path / "level3"))
    got, want = _tree(tmp_path / "level3"), _tree(L3)
    assert sorted(got) == sorted(want)
    assert [k for k in got if got[k] != want[k]] == []

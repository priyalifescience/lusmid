"""P48: Level 3+C (module C) conformance fixtures (R4-17, R4-19, R15-13). conformance/level3c holds a good package set
(development package + sealed test package + QMS index; in-house model), the same set with a fictional outside
supplier, and one broken copy per P3C check that fails only that check. Every run goes through the CLI:
`lusmid validate <fixture>/dev --custody-env <fixture>/test --qms-index qms/<fixture>_qms_index.csv`, and its exit
code is checked. Level 3 and 3+C are provisional in LUSMID 0.1: level_confirmed stays 2, the level3 block gives the
advisory result, exit 0 when it would confirm. Built by scripts/make_fixtures_l3c.py. FICTIONAL data only."""
import json
import os
import sys

import pytest

from lusmid.cli import _load_checks, main
from lusmid.registry import REGISTRY
from lusmid.report import LEVEL_CHECKS, MODULE_C_CHECKS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L3C = os.path.join(ROOT, "conformance", "level3c")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_fixtures_l3c  # noqa: E402

with open(os.path.join(L3C, "expected.json"), encoding="utf-8") as _f:
    EXPECTED = json.load(_f)
RUNS = EXPECTED["runs"]
BROKEN = [e for e in RUNS if e.get("check")]
GOOD = [e for e in RUNS if not e.get("check") and e["options"].get("custody_env")]
NO_CUSTODY = [e for e in RUNS if not e["options"].get("custody_env")]


def _cli(e, out_dir):
    """Run one expected.json entry through the CLI (lusmid validate ...). Returns (exit code, report dict)."""
    o = e["options"]
    argv = ["validate", os.path.join(L3C, e["development"]), "--qms-index", os.path.join(L3C, o["qms_index"]),
            "--out", str(out_dir), "--quiet"]
    if o.get("custody_env"):
        argv += ["--custody-env", os.path.join(L3C, o["custody_env"])]
    code = main(argv)
    with open(os.path.join(out_dir, "conformance_report.json"), encoding="utf-8") as f:
        return code, json.load(f)


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    """{run id: (outcome, report)} for every run, each through the CLI with its report written to a temp folder."""
    out = {}
    for e in RUNS:
        code, rep = _cli(e, tmp_path_factory.mktemp(e["run"].replace("+", "_")))
        out[e["run"]] = (make_fixtures_l3c.outcome(rep, code), rep)
    return out


def test_every_p3c_check_has_one_fixture():
    _load_checks()
    covered = sorted(e["check"] for e in BROKEN)
    p3c = sorted(cid for cid in REGISTRY if cid.startswith("P3C-"))
    assert covered == sorted(MODULE_C_CHECKS) == p3c
    assert len(covered) == len(set(covered)) == 11
    assert sorted(m[0] for m in make_fixtures_l3c.MUTATIONS) == covered
    assert set(MODULE_C_CHECKS) <= set(LEVEL_CHECKS["3+C"])
    assert all(REGISTRY[cid].level == 3 for cid in covered)


def test_fixture_layout():
    assert sorted(e["fixture"] for e in GOOD) == ["good", "good_supplier"]
    assert [e["fixture"] for e in NO_CUSTODY] == ["good"]
    for e in RUNS:
        dev = os.path.join(L3C, e["development"])
        assert os.path.isfile(os.path.join(dev, "datapackage.json")), e["run"]
        assert os.path.isfile(os.path.join(L3C, e["options"]["qms_index"])), e["run"]
        if e["options"].get("custody_env"):
            assert os.path.isfile(os.path.join(L3C, e["options"]["custody_env"], "datapackage.json")), e["run"]
        with open(os.path.join(dev, "datapackage.json"), encoding="utf-8") as f:
            lus = json.load(f)["lusmid"]
        assert lus["level_claimed"] == "3+C" and lus["dataset_role"] == "development"
        assert lus["synthetic_example"] is True  # FICTIONAL


@pytest.mark.parametrize("e", RUNS, ids=lambda e: e["run"])
def test_run_matches_expected(results, e):
    o, _ = results[e["run"]]
    assert make_fixtures_l3c.matches(e, o), (e["run"], o["fail"], o["warn"], o["not_run"], o["exit_code"])


@pytest.mark.parametrize("e", GOOD, ids=lambda e: e["run"])
def test_good_sets_would_confirm_3c(results, e):
    o, rep = results[e["run"]]
    assert o["fail"] == o["warn"] == [] and o["exit_code"] == 0
    assert o["not_run"] == make_fixtures_l3c.DEV_NOT_RUN  # CODE01-B CC-22: P3-LEAK-01, non-blocking (R4-18)
    assert rep["level_confirmed"] == 2 and rep["level_claimed"] == "3+C"  # R4-17: advisory only
    blk = rep["level3"]
    assert blk["provisional"] is True and blk["would_confirm"] is True and blk["criticality"] == "critical"
    assert blk["module_c"] == {"present": True, "custody_env": True, "members_pass": True}
    assert rep["set"]["binding_problems"] == [] and rep["set"]["sealed_test"]["dataset_role"] == "test"
    for cid in MODULE_C_CHECKS:
        want = "not-run" if (cid == "P3C-SUP-01" and e["fixture"] == "good") else "pass"
        assert o["status"][cid] == want, (cid, o["status"][cid])


def test_supplier_check_scoped_by_the_declaration(results):
    """R6-50: P3C-SUP-01 is out of scope for an in-house model and passes for the outside-supplier set."""
    good = {c["id"]: c for c in results["good"][1]["checks"]}["P3C-SUP-01"]
    assert good["status"] == "not-run" and good["reason"].startswith("not in scope")
    assert results["good_supplier"][0]["status"]["P3C-SUP-01"] == "pass"
    e = next(e for e in BROKEN if e["check"] == "P3C-SUP-01")
    assert e["fixture"] == "P3C-SUP-01" and e["model_supplier"] == "outside supplier"


def test_without_custody_env_the_sealed_checks_do_not_run(results):
    """R4-19, R15-05: without --custody-env the checks that need the sealed test package are not-run, so 3+C never
    would-confirm (exit 1). The development-only checks still run."""
    o, rep = results["good_no_custody"]
    assert o["not_run"] == sorted(make_fixtures_l3c.NEEDS_CUSTODY + make_fixtures_l3c.DEV_NOT_RUN) and o["fail"] == []
    assert o["would_confirm"] is False and o["exit_code"] == 1
    assert rep["level3"]["module_c"]["custody_env"] is False
    for cid in set(MODULE_C_CHECKS) - set(make_fixtures_l3c.NEEDS_CUSTODY) - {"P3C-SUP-01", "P3C-RET-01"}:
        assert o["status"][cid] == "pass", cid
    ret = {c["id"]: c for c in rep["checks"]}["P3C-RET-01"]
    assert ret["status"] == "pass"  # CODE01-B CC-27: not-run only when the development package declares physical sets


@pytest.mark.parametrize("e", BROKEN, ids=lambda e: e["check"])
def test_broken_copy_fails_only_its_check(results, e):
    o, rep = results[e["run"]]
    co = e.get("allowed_co_failures") or {}
    cid = e["check"]
    assert o["status"][cid] == "fail"
    assert cid in o["fail"] and set(o["fail"]) <= {cid, *co.get("fail", [])}, (cid, o["fail"])
    assert set(o["warn"]) <= set(co.get("warn", [])) and o["not_run"] == ["P3-LEAK-01"], (cid, o["warn"], o["not_run"])
    assert o["would_confirm"] is False and o["exit_code"] == 1 and rep["level_confirmed"] == 2
    assert o["members_pass"] is True  # the sealed member and the set binding stay good: only the one rule breaks
    assert all(f["severity"] == "E" for f in {c["id"]: c for c in rep["checks"]}[cid]["findings"])


def test_tpl_01_gives_the_spec_message(results):
    c = {c["id"]: c for c in results["P3C-TPL-01"][1]["checks"]}["P3C-TPL-01"]
    assert c["findings"][0]["message"] == "dataset changed since approval: change-control reference required"


def test_co_failures_are_rare_and_explained():
    allowed = [e for e in BROKEN if e.get("allowed_co_failures")]
    assert len(allowed) <= 1
    for e in allowed:
        co = e["allowed_co_failures"]
        assert co["reason"] and (co["fail"] or co["warn"])
        assert sorted([e["check"]] + co["fail"]) == e["expect_fail"] and sorted(co["warn"]) == e["expect_warn"]


def test_good_set_equals_the_test_helpers_set(tmp_path):
    """The generator re-derives tests/helpers_l3c.make_set (with the P45/P46 extensions) without importing from
    tests/: the good sets and their QMS indexes are byte-identical to the helper's. If this fails after a change to
    the test helpers, port the change into scripts/make_fixtures_l3c.py and regenerate."""
    import helpers_l3c
    for name, supplier in (("good", False), ("good_supplier", True)):
        b = helpers_l3c.make_set(tmp_path / name, supplier=supplier)
        for part, root in (("dev", b.dev_root), ("test", b.test_root)):
            got, want = make_fixtures_l3c.tree(root), make_fixtures_l3c.tree(os.path.join(L3C, "fixtures", name, part))
            assert sorted(got) == sorted(want), (name, part)
            assert [k for k in got if got[k] != want[k]] == [], (name, part)
        with open(b.qms_index, "rb") as f1, open(os.path.join(L3C, "qms", f"{name}_qms_index.csv"), "rb") as f2:
            assert f1.read() == f2.read(), name


def test_generator_does_not_import_from_tests():
    with open(os.path.join(ROOT, "scripts", "make_fixtures_l3c.py"), encoding="utf-8") as f:
        src = f.read()
    assert "import helpers" not in src and "from helpers" not in src and '"tests"' not in src


def test_fixtures_regenerate_byte_identical(tmp_path):
    make_fixtures_l3c.make(str(tmp_path / "level3c"))
    got, want = make_fixtures_l3c.tree(tmp_path / "level3c"), make_fixtures_l3c.tree(L3C)
    assert sorted(got) == sorted(want)
    assert [k for k in got if got[k] != want[k]] == []

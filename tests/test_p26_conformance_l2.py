"""P26: Level 2 conformance fixtures (R15-13). conformance/level2 holds a good gmp_record and a good public_reference
package that confirm Level 2, and one broken copy per Level 2 check that fails (or, for a W check, warns on) only
that check. Built by scripts/make_fixtures_l2.py."""
import json
import os
import sys

import pytest

from lusmid.cli import _load_checks, validate
from lusmid.registry import REGISTRY
from lusmid.report import LEVEL_CHECKS, content_sha256

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L2 = os.path.join(ROOT, "conformance", "level2")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_fixtures_l2  # noqa: E402

with open(os.path.join(L2, "expected.json"), encoding="utf-8") as _f:
    EXPECTED = json.load(_f)
BROKEN = [e for e in EXPECTED["fixtures"] if e.get("check")]
W_CHECKS = {"P2-MAN-01", "P2-GOV-02"}  # severity W in the clause 4.5 table


def test_every_level_2_check_has_one_fixture():
    _load_checks()
    covered = sorted(e["check"] for e in BROKEN)
    level2 = sorted(cid for cid, c in REGISTRY.items() if c.level == 2)
    assert covered == sorted(LEVEL_CHECKS[2]) == level2
    assert len(covered) == len(set(covered)) == 34
    assert sorted(m[0] for m in make_fixtures_l2.MUTATIONS) == covered


@pytest.fixture(scope="module")
def results():
    rows = make_fixtures_l2.verify(L2)
    return {(r[0], r[1], json.dumps(e.get("options", {}), sort_keys=True)): r
            for r, e in zip(rows, EXPECTED["fixtures"])}


def _row(results, e):
    return results[(e["fixture"], e["check"] or "-", json.dumps(e.get("options", {}), sort_keys=True))]


def _good_id(e):
    return f"{e['fixture']}-{'verify-release' if e['options'].get('verify_release') else 'run'}"


@pytest.mark.parametrize("e", [e for e in EXPECTED["fixtures"] if not e.get("check")], ids=_good_id)
def test_good_packages_confirm_level_2(results, e):
    fixture, _, fails, warns, level, ok = _row(results, e)
    assert ok and fails == [] and warns == [] and level == 2, (fixture, fails, warns, level)


def test_good_gmp_release_and_anchor():
    """Release-verification run: P2-REL-01 passes and the package hash is anchored (resolved); the pre-release run
    reports P2-REL-01 not-run 'pre-release' and still confirms Level 2 (R6-14)."""
    good = os.path.join(L2, "fixtures", "good_gmp")
    qms = os.path.join(L2, "qms_index.csv")
    rep, _ = validate(good, quiet=True, qms_index=qms, verify_release=True)
    by = {c["id"]: c for c in rep["checks"]}
    assert by["P2-REL-01"]["status"] == "pass" and rep["external_anchor"]["status"] == "anchored (resolved)"
    rep, _ = validate(good, quiet=True, qms_index=qms)
    by = {c["id"]: c for c in rep["checks"]}
    assert by["P2-REL-01"]["status"] == "not-run" and by["P2-REL-01"]["reason"].startswith("pre-release")
    assert rep["level_confirmed"] == 2
    with open(os.path.join(good, "release_ref.json"), encoding="utf-8") as f:
        rel = json.load(f)
    with open(os.path.join(good, "conformance_report.json"), encoding="utf-8") as f:
        rep = json.load(f)
    assert rel["report_content_sha256"] == rep["report_content_sha256"] == content_sha256(rep)  # decision 3


@pytest.mark.parametrize("e", BROKEN, ids=lambda e: e["check"])
def test_broken_fixture_fails_only_its_check(results, e):
    fixture, cid, fails, warns, level, ok = _row(results, e)
    co = (e.get("allowed_co_failures") or {}).get("checks", [])
    if cid in W_CHECKS:
        assert warns == [cid] and fails == [], (cid, fails, warns)
    else:
        assert cid in fails and set(fails) <= {cid, *co} and warns == [], (cid, fails, warns)
    # a password in the contract (P1-ODCS-02) also fails the Level 1 check P1-SEC-02, so no level is left
    assert ok and level == (0 if "P1-SEC-02" in co else 1), (cid, fails, warns, level)


def test_co_failures_are_rare_and_explained():
    allowed = [e for e in BROKEN if e.get("allowed_co_failures")]
    assert len(allowed) <= 3
    for e in allowed:
        assert e["allowed_co_failures"]["reason"] and e["allowed_co_failures"]["checks"]
        assert sorted([e["check"]] + e["allowed_co_failures"]["checks"]) == e["expect_fail"]


def test_run_options_are_recorded_and_present():
    for e in EXPECTED["fixtures"]:
        o = e.get("options", {})
        assert os.path.isfile(os.path.join(L2, "fixtures", e["fixture"], "datapackage.json"))
        if o.get("qms_index"):
            assert os.path.isfile(os.path.join(L2, o["qms_index"])), e["fixture"]
        if o.get("previous"):
            assert os.path.isfile(os.path.join(L2, o["previous"], "datapackage.json")), e["fixture"]
    by = {e["check"]: e["options"] for e in BROKEN}
    assert by["P2-REL-01"].get("verify_release") and by["P2-ANC-01"].get("verify_release")
    assert by["P1-VER-01"].get("previous")
    assert not by["P1-CAT-01"].get("qms_index") and not by["P1-VER-01"].get("qms_index")  # public: no --qms-index
    assert by["P2-MAN-01"].get("strict") and by["P2-GOV-02"].get("strict")


def test_previous_version_is_not_found_by_other_fixtures():
    """P1-VER-01 finds an earlier frozen version with the same name next to a package (R14-05); the previous
    version lives in level2/previous/, so only the VER-01 fixture (given --previous) is compared with it."""
    names = set()
    for name in os.listdir(os.path.join(L2, "fixtures")):
        with open(os.path.join(L2, "fixtures", name, "datapackage.json"), encoding="utf-8") as f:
            d = json.load(f)
        names.add((d["name"], d["lusmid"]["created_at"]))
    assert len({n for n, _ in names}) == len(names)  # one created_at per package name: no fixture is "earlier"


def _tree(folder):
    out = {}
    for d, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, folder).replace(os.sep, "/")] = fh.read()
    return out


def test_fixtures_regenerate_byte_identical(tmp_path):
    make_fixtures_l2.make(str(tmp_path / "level2"))
    got, want = _tree(tmp_path / "level2"), _tree(L2)
    assert sorted(got) == sorted(want)
    assert [k for k in got if got[k] != want[k]] == []

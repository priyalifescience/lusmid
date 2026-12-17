"""P31: the Level 3 frame (R4-17 provisional, R4-03 cap, R4-18 roles, R4-11 / R4-16 not-applicable rules).

The 21 P3 checks are built in P32-P36. Here they are stand-ins registered for the test only, so the frame is
tested on its own: a stub passes unless the test makes it fail.
"""
import json
import os

import pytest

from helpers_l3 import TABLE, make_l3
from lusmid import level3, schemas
from lusmid.cli import validate
from lusmid.package import load
from lusmid.registry import REGISTRY, Check, Finding
from lusmid.report import (EXIT_CONFIRMED, EXIT_DOWNGRADED, LEVEL3_CAP_CRITICAL, LEVEL3_PROVISIONAL, LEVEL_CHECKS,
                           exit_code)
from lusmid.scoping import ROLE_SCOPE

P3 = sorted(LEVEL_CHECKS[3])
FAIL = set()


def _stub(cid):
    def f(pkg, opts):
        return [Finding("E", "stub failure", "test")] if cid in FAIL else []
    return f


@pytest.fixture
def stubs(monkeypatch):
    """Register a stand-in for every P3 check that is not registered yet."""
    FAIL.clear()
    for cid in P3:
        if cid not in REGISTRY:
            monkeypatch.setitem(REGISTRY, cid, Check(cid, f"stand-in for {cid}", 3, _stub(cid)))
    yield
    FAIL.clear()


def run(b, **kw):
    rep, code = validate(b.root, quiet=True, qms_index=b.qms_index, **kw)
    return rep, code, {c["id"]: c for c in rep["checks"]}


def test_good_package_passes_levels_1_and_2_without_warnings(tmp_path):
    rep, _, by = run(make_l3(tmp_path / "pkg"))
    bad = {k: v["status"] for k, v in by.items() if v["status"] in ("fail", "warn") and k.startswith(("P1", "P2"))}
    assert bad == {}
    assert rep["level_confirmed"] == 2


def test_l3_schemas_validate_the_good_files(tmp_path):
    b = make_l3(tmp_path / "pkg")
    for rel, iri in ((level3.INTENDED_USE, schemas.INTENDED_USE_IRI), (level3.SPLIT, schemas.SPLIT_IRI),
                     (level3.LABELS, schemas.LABELS_IRI), (level3.MONITORING_BASELINE, schemas.MONITORING_BASELINE_IRI),
                     ("quality.json", schemas.QUALITY_IRI), ("provenance.json", schemas.PROVENANCE_IRI)):
        with open(os.path.join(b.root, *rel.split("/")), encoding="utf-8") as f:
            assert schemas.errors(iri, json.load(f)) == [], rel


def test_without_p3_checks_level3_is_not_confirmed(tmp_path):
    rep, code, _ = run(make_l3(tmp_path / "pkg"))
    if all(c in REGISTRY for c in P3):
        pytest.skip("all P3 checks are registered; covered by test_provisional_pass")
    assert rep["level3"]["would_confirm"] is False
    assert any("Level 3 checks are not implemented" in n for n in rep["level_notes"])
    assert code == EXIT_DOWNGRADED


def test_provisional_pass(tmp_path, stubs):
    """R4-17: every P3 check passes -> level_confirmed stays 2, level3 would confirm, exit 0, statement added."""
    rep, code, _ = run(make_l3(tmp_path / "pkg"))
    assert rep["level_confirmed"] == 2
    l3 = rep["level3"]
    assert l3["provisional"] is True and l3["status"] == "advisory"
    assert l3["checks_pass"] is True and l3["would_confirm"] is True
    assert LEVEL3_PROVISIONAL in rep["statements"]
    assert code == EXIT_CONFIRMED
    assert schemas.errors(schemas.REPORT_IRI, rep) == []


def test_p3_failure_blocks_level3_advisory(tmp_path, stubs):
    FAIL.add("P3-COV-01")
    rep, code, by = run(make_l3(tmp_path / "pkg"))
    if REGISTRY["P3-COV-01"].title.startswith("stand-in"):
        assert by["P3-COV-01"]["status"] == "fail"
    else:
        pytest.skip("real P3-COV-01 registered")
    assert rep["level3"]["would_confirm"] is False and rep["level_confirmed"] == 2
    assert code == EXIT_DOWNGRADED


def test_critical_without_module_c_is_capped(tmp_path, stubs):
    """R4-03: criticality critical and a plain Level 3 claim (module C absent) -> capped at 2 with the reason."""
    rep, code, _ = run(make_l3(tmp_path / "pkg", criticality="critical"))
    assert rep["level3"]["checks_pass"] is True
    assert rep["level3"]["would_confirm"] is False
    assert LEVEL3_CAP_CRITICAL in rep["level_notes"]
    assert code == EXIT_DOWNGRADED


def test_level2_claim_runs_no_p3_check(tmp_path, stubs):
    rep, code, by = run(make_l3(tmp_path / "pkg"), level="2")
    assert rep["level3"] is None
    assert all(by[c]["status"] == "not-run" for c in P3)
    assert LEVEL3_PROVISIONAL not in rep["statements"]
    assert code == EXIT_CONFIRMED


@pytest.mark.parametrize("role", ["development", "test", "monitoring", "full"])
def test_role_table(tmp_path, stubs, role):
    """R4-18: a check outside the role is not-run (out of scope) and never blocks."""
    b = make_l3(tmp_path / "pkg", role=role)
    rep, code, by = run(b)
    # P53-B5: the good package holds train, tune and test rows, so a monitoring package is checked as full
    scope = level3.scope_role(load(b.root))
    assert scope == ("full" if role == "monitoring" else role)
    for cid in P3:
        want = scope in ROLE_SCOPE[cid]
        if cid == "P3-HIT-01":
            want = True  # human in the loop is declared in the good package
        if cid == "P3-LEAK-01" and scope == "development":
            want = False  # CODE01-B CC-22: not-run, non-blocking; compared in the custody run (R4-18)
        assert (by[cid]["status"] != "not-run") == want, (cid, role, by[cid])
        if not want:
            assert "R4-18" in by[cid]["reason"]
    assert rep["level3"]["would_confirm"] is True


def test_role_table_matches_spec():
    rows = {
        frozenset(ROLE_SCOPE[c]) for c in ("P3-INT-01", "P3-INT-02", "P3-INT-03", "P3-SUB-01", "P3-SYN-01",
                                           "P3-SYN-02", "P3-SYN-03", "P3-BND-01", "P3-DEC-01")}
    assert rows == {frozenset({"development", "test", "monitoring", "full"})}
    assert ROLE_SCOPE["P3-SPL-04"] == ROLE_SCOPE["P3-LAB-01"] == ROLE_SCOPE["P3-USE-01"] == {"test", "full"}
    assert ROLE_SCOPE["P3-MON-01"] == {"monitoring", "full"}
    assert ROLE_SCOPE["P3-LEAK-01"] == {"development", "test", "full"}
    assert set(ROLE_SCOPE) == set(P3)


def test_hit01_out_of_scope_without_hitl(tmp_path, stubs):
    rep, _, by = run(make_l3(tmp_path / "pkg", hitl=False))
    assert by["P3-HIT-01"]["status"] == "not-run" and "human in the loop" in by["P3-HIT-01"]["reason"]
    assert rep["level3"]["would_confirm"] is True


def test_p3_checks_run_for_public_reference(tmp_path, stubs):
    """4.3 profile table and R4-05: P3 checks apply to public_reference and research at Level 3."""
    def mut(d):
        d.desc["lusmid"]["record_class"] = "public_reference"
        d.desc["lusmid"]["profiles"] = ["lusmid:public-reference/0.1"]
    rep, _, by = run(make_l3(tmp_path / "pkg", mutate=mut))
    assert all(by[c]["status"] != "not-run" for c in P3)
    from lusmid.report import PUBLIC_REFERENCE_L3
    assert PUBLIC_REFERENCE_L3 in rep["statements"]


def _na(item):
    return {"item": item, "justification": "fictional test justification", "decided_by": "U-6RB31N",
            "decided_at": "2026-12-08T09:00:00+00:00"}


@pytest.mark.parametrize("cid", ["P3-INT-01", "P3-SPL-01", "P3-SPL-02"])
def test_r4_11_critical_never_na(tmp_path, stubs, cid):
    def mut(d):
        d.desc["lusmid"]["not_applicable"] = [_na(cid)]
    rep, _, by = run(make_l3(tmp_path / "pkg", criticality="critical", mutate=mut))
    assert by[cid]["status"] == "fail" and "R4-11" in by[cid]["findings"][0]["message"]


def test_r4_16_non_critical_any_p3_na(tmp_path, stubs):
    """R4-16: non_critical -> any P3 item except P3-INT-01 (CODE01-B CC-17, R4-11) may be marked not applicable,
    including checks whose subject exists."""
    def mut(d):
        d.desc["lusmid"]["not_applicable"] = [_na("P3-INT-01"), _na("P3-SPL-01"), _na("P3-SPL-04")]
    rep, _, by = run(make_l3(tmp_path / "pkg", mutate=mut))
    assert by["P3-INT-01"]["status"] == "fail" and "R4-11" in by["P3-INT-01"]["findings"][0]["message"]
    assert by["P3-SPL-01"]["status"] == "n/a-justified"
    assert by["P3-SPL-04"]["status"] == "n/a-justified"


def test_missing_intended_use_counts_as_critical(tmp_path):
    """spec_issues_P31.md P31-3: without a readable criticality the stricter reading applies."""
    b = make_l3(tmp_path / "pkg", mutate=lambda d: d.docs.pop("evidence/intended_use.json"))
    from lusmid import package
    pkg = package.load(b.root)
    assert level3.criticality(pkg) is None and level3.is_critical(pkg) and level3.crit_sev(pkg) == "E"


@pytest.mark.parametrize("crit,sev", [("non_critical", "W"), ("critical", "E")])
def test_crit_sev(tmp_path, crit, sev):
    """R4-16: P3-LAB-01, P3-SPL-04 and P3-SPL-05 report W when non_critical, E when critical."""
    from lusmid import package
    pkg = package.load(make_l3(tmp_path / "pkg", criticality=crit).root)
    assert level3.criticality(pkg) == crit and level3.crit_sev(pkg) == sev


def test_level3_requires_dataset_role(tmp_path):
    """R4-18 MUST at Level 3: the profile requires lusmid.dataset_role when level_claimed is 3 or 3+C."""
    b = make_l3(tmp_path / "pkg", mutate=lambda d: d.desc["lusmid"].pop("dataset_role"))
    rep, _, by = run(b)
    assert by["P1-DP-01"]["status"] == "fail"
    assert any("dataset_role" in f["message"] for f in by["P1-DP-01"]["findings"])


def test_exit_code_level3():
    assert exit_code(3, 2, {"would_confirm": True}) == EXIT_CONFIRMED
    assert exit_code(3, 2, {"would_confirm": False}) == EXIT_DOWNGRADED
    assert exit_code(3, 2, None) == EXIT_DOWNGRADED
    assert exit_code(2, 2, None) == EXIT_CONFIRMED


def test_report_schema_caps_level_confirmed():
    rep = {"level_confirmed": 3}
    errs = schemas.errors(schemas.REPORT_IRI, rep)
    assert any("level_confirmed" in p for p, _ in errs)


def test_readers(tmp_path):
    from lusmid import package
    b = make_l3(tmp_path / "pkg")
    pkg = package.load(b.root)
    assert level3.dataset_role(pkg) == "full" and level3.hitl_declared(pkg)
    assert [s["id"] for s in level3.subgroups(pkg)] == ["product", "line"]
    assert level3.input_features(pkg) == ["granulation_temp", "dryer_inlet_temp", "tablet_hardness", "api_moisture"]
    t, src = level3.first_test_use(pkg)
    assert src == level3.TEST_EVENTS and t.isoformat() == "2026-10-20T10:00:00+00:00"
    so = level3.split_of(pkg)
    assert len(so) == 48 and sum(1 for v in so.values() if v == "test") == 16
    assert len(level3.records_in_split(pkg, "train")) == 24
    assert level3.record_ids(pkg)[TABLE][0] == "FX-B-0001"
    rows, header, probs = level3.hitl_log(pkg)
    assert probs == [] and len(rows) == 6
    for reader in (level3.splits_rows, level3.model_bindings, level3.test_events):
        assert reader(pkg)[2] == []


def test_first_test_use_not_run(tmp_path):
    from lusmid import package
    from lusmid.registry import NotRun
    b = make_l3(tmp_path / "pkg", mutate=lambda d: d.files.pop("evidence/test_events.csv") and
                d.desc["resources"].__setitem__(slice(None), [r for r in d.desc["resources"]
                                                              if r["name"] != "test_events"]))
    with pytest.raises(NotRun):
        level3.first_test_use(package.load(b.root))


def test_hitl_log_missing_column(tmp_path):
    from helpers_l3 import hitl_parquet, hitl_rows
    from lusmid import package
    rows = [{k: v for k, v in r.items()} for r in hitl_rows()]

    def mut(d):
        import io
        import pyarrow as pa
        import pyarrow.parquet as pq
        t = pa.table({"event_id": pa.array([r["event_id"] for r in rows])})
        buf = io.BytesIO()
        pq.write_table(t, buf)
        d.files["evidence/hitl_log.parquet"] = buf.getvalue()
    b = make_l3(tmp_path / "pkg", mutate=mut)
    _, _, probs = level3.hitl_log(package.load(b.root))
    assert probs and "lacks required columns" in probs[0]
    assert hitl_parquet  # imported helper stays usable


@pytest.mark.parametrize("would,ok", [(True, True), (False, True)])
def test_rel01_accepts_level3_block(tmp_path, would, ok):
    """A Level 3 release binds a report that confirms Level 2 (R4-17: level_confirmed is at most 2). P40-C1: the
    level3 advice does not decide P2-REL-01, whether or not it would confirm (a critical use never would-confirm
    without module C, R4-03); the release run's own P3 checks judge Level 3 again."""
    import types
    from lusmid import package
    from lusmid.checks.l2_gmp_records import _report_problems
    from lusmid.hashing import canonical_hash
    b = make_l3(tmp_path / "pkg")
    pkg = package.load(b.root)
    canon = canonical_hash(pkg.descriptor)
    rep = {"package": {"canonical_hash": canon, "record_class": "research"}, "level_confirmed": 2,
           "level3": {"would_confirm": would}}
    with open(os.path.join(b.root, "conformance_report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f)
    pkg = package.load(b.root)
    out = _report_problems(pkg, types.SimpleNamespace(level=3), canon)
    assert (out == []) == ok, [x.message for x in out]


def test_check_may_report_not_applicable(tmp_path, stubs, monkeypatch):
    """registry.NotApplicable: a check whose row names its own n/a case (P3-SYN-02 fictional example)."""
    from lusmid.registry import NotApplicable

    def f(pkg, opts):
        raise NotApplicable("declared fictional example (lusmid.synthetic_example = true, R6-34a)")
    monkeypatch.setitem(REGISTRY, "P3-SYN-02", Check("P3-SYN-02", "stand-in", 3, f))
    rep, _, by = run(make_l3(tmp_path / "pkg"))
    assert by["P3-SYN-02"]["status"] == "n/a-justified" and "fictional" in by["P3-SYN-02"]["reason"]
    assert rep["level3"]["would_confirm"] is True

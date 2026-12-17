"""P42: the module C frame (Level 3+C): schemas, level3c readers, the package-set custody run (R4-19), 3+C level
logic (R4-03 lifted with module C, R4-17 advice, R4-06a), scoping of the P3C checks, not-applicable rule.

The 11 P3C checks are built in P44-P46. Here they are stand-ins registered for the test only (as test_p31_frame did
for P3): a stub passes unless the test makes it fail; P3C-SEP-01's stub needs the sealed test package
(level3c.sealed_package), so it is not-run outside a custody run. FICTIONAL data only.
"""
import json
import os

import pytest

from helpers_l3 import make_l3
from helpers_l3c import DEV_IDS, TEST_ACCESS_IDS, make_set
from lusmid import level3c, report, schemas, scoping
from lusmid.cli import main, validate
from lusmid.package import load
from lusmid.registry import REGISTRY, Check, Finding, NotRun
from lusmid.report import (EXIT_CONFIRMED, EXIT_DOWNGRADED, LEVEL3_CAP_CRITICAL, LEVEL3_NO_C, LEVEL3_PROVISIONAL,
                           LEVEL_CHECKS, MODULE_C_CHECKS, SET_FROM_DEVELOPMENT, SET_NEEDS_CUSTODY)

P3C = list(MODULE_C_CHECKS)
FAIL = set()
NEEDS_SEALED = {"P3C-SEP-01"}


def _stub(cid):
    def f(pkg, opts):
        if cid in NEEDS_SEALED:
            level3c.sealed_package(opts)  # raises NotRun outside a custody run
        return [Finding("E", "stub failure", "test")] if cid in FAIL else []
    return f


@pytest.fixture(scope="module")
def stubs():
    """Stand-ins for every P3C check that is not registered yet (removed again after the module)."""
    from lusmid.cli import _load_checks
    _load_checks()
    added = [cid for cid in P3C if cid not in REGISTRY]
    for cid in added:
        REGISTRY[cid] = Check(cid, f"stand-in for {cid}", 3, _stub(cid))
    FAIL.clear()
    yield added
    for cid in added:
        REGISTRY.pop(cid, None)
    FAIL.clear()


@pytest.fixture
def fail():
    FAIL.clear()
    yield FAIL
    FAIL.clear()


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    return make_set(tmp_path_factory.mktemp("p42") / "set")


@pytest.fixture(scope="module")
def good_supplier(tmp_path_factory):
    return make_set(tmp_path_factory.mktemp("p42s") / "set", supplier=True)


@pytest.fixture(scope="module")
def custody_run(good, stubs):
    return good.validate()


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def _read(root, rel):
    with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as f:
        return json.load(f)


# ---- schemas -------------------------------------------------------------------------------------------------

def test_module_c_schemas_validate_the_good_files(good, good_supplier):
    for rel, iri in ((level3c.SET, schemas.SET_IRI), (level3c.CUSTODY, schemas.CUSTODY_IRI),
                     (level3c.TEST_PLAN_REF, schemas.TEST_PLAN_REF_IRI),
                     (level3c.CHANGE_TRIGGERS, schemas.CHANGE_TRIGGERS_IRI), (level3c.RETENTION, schemas.RETENTION_IRI),
                     (level3c.SPLIT, schemas.SPLIT_IRI), ("evidence/intended_use.json", schemas.INTENDED_USE_IRI)):
        assert schemas.errors(iri, _read(good.dev_root, rel)) == [], rel
    assert schemas.errors(schemas.SUPPLIER_EVIDENCE_IRI,
                          _read(good_supplier.dev_root, level3c.SUPPLIER_EVIDENCE)) == []
    assert set(schemas.LEVEL3C_SCHEMAS.values()) == {schemas.SET_IRI, schemas.CUSTODY_IRI, schemas.TEST_PLAN_REF_IRI,
                                                     schemas.CHANGE_TRIGGERS_IRI, schemas.SUPPLIER_EVIDENCE_IRI}


@pytest.mark.parametrize("iri,doc,where", [
    (schemas.SET_IRI, {"$schema": schemas.SET_IRI, "development_package": {"name": "x"},
                       "sealed_test_package": {"name": "y", "canonical_hash": "ABC"}, "split_json_sha256": "0" * 64},
     "canonical_hash"),
    (schemas.CUSTODY_IRI, {"$schema": schemas.CUSTODY_IRI}, "repository_location_class"),
    (schemas.TEST_PLAN_REF_IRI, {"$schema": schemas.TEST_PLAN_REF_IRI}, "sealed_test_package_hash"),
    (schemas.CHANGE_TRIGGERS_IRI, {"$schema": schemas.CHANGE_TRIGGERS_IRI, "triggers": [],
                                   "configuration_hashes": {}}, "triggers"),
    (schemas.SUPPLIER_EVIDENCE_IRI, {"$schema": schemas.SUPPLIER_EVIDENCE_IRI, "supplier": "x"}, "review_date"),
])
def test_module_c_schemas_reject_bad_files(iri, doc, where):
    errs = schemas.errors(iri, doc)
    assert errs and any(where in p or where in m for p, m in errs), errs


def test_csv_columns_for_module_c_tables():
    cols = schemas.csv_columns()
    assert cols[level3c.TEST_USAGE_LOG]["columns"] == ["used_at", "purpose", "model_id", "model_version", "user_id",
                                                       "run_ref"]
    assert cols[level3c.PREDICTIONS]["columns"] == ["record_id", "model_id", "model_version", "prediction",
                                                    "confidence", "threshold", "decision", "attribution_ref"]


def test_retention_and_intended_use_schema_additions():
    ret = {"$schema": schemas.RETENTION_IRI, "entries": [{
        "retention_class": "ai_test_evidence", "product_type": "other", "basis": "LUSMID proposal",
        "retain_until": "2036-12-31", "read_only": True, "location_class": "x", "last_restore_test": "2026-11-30",
        "restore_test_interval_days": 0, "physical_test_object_sets": [{"location_ref": "r", "ids": ["a"]}]}]}
    msgs = " | ".join(m for _, m in schemas.errors(schemas.RETENTION_IRI, ret))
    assert "retain_until" in msgs and "minimum" in msgs


# ---- readers -------------------------------------------------------------------------------------------------

def test_readers_on_the_good_set(good):
    dev, test = load(good.dev_root), load(good.test_root)
    info, probs = level3c.set_info(dev)
    assert probs == [] and info["sealed_test_package"]["canonical_hash"] == level3c.sealed_hash(test) \
        == good.sealed_hash
    assert info["split_json_sha256"] == level3c.split_json_sha256(dev) == level3c.split_json_sha256(test)
    for reader in (level3c.custody, level3c.test_plan_ref, level3c.change_triggers):
        data, probs = reader(dev)
        assert isinstance(data, dict) and probs == [], reader.__name__
    assert level3c.supplier_evidence(dev)[0] is None  # in-house model
    rows, header, probs = level3c.usage_log(dev)
    assert probs == [] and len(rows) == 1 and rows[0]["purpose"] == "acceptance_test"
    assert level3c.usage_log(test)[0] == rows  # the development copy equals the authoritative export
    preds, header, probs = level3c.predictions(test)
    assert probs == [] and len(preds) == 16 and set(header) >= set(schemas.csv_columns()[level3c.PREDICTIONS]["columns"])
    assert {p["record_id"] for p in preds} == {rid for _t, rid in level3c.test_records(test)}
    assert level3c.predictions(dev)[0] is None  # test record IDs never reach the development package
    entries, probs = level3c.retention_entries(dev)
    assert probs == [] and len(entries) == 1 and entries[0]["read_only"] is True
    assert not dev.exists(level3c.TEST_MANIFEST)  # CODE01-B CC-21: no test manifest in the development package
    assert level3c.test_events(dev)[2] == []
    assert level3c.supplier_is_regulated_user(dev) is True
    assert level3c.set_binding_problems(dev, test) == []


def test_id_list_sha256_is_the_export_form(good):
    import hashlib
    assert level3c.id_list_sha256(["U-AAAAAA", "U-BBBBBB"]) == \
        hashlib.sha256(b"U-AAAAAA\nU-BBBBBB\n").hexdigest()
    refs = {r["ref_id"]: r for r in _read(good.dev_root, "evidence/refs.json")["refs"]}
    cus = _read(good.dev_root, level3c.CUSTODY)
    assert refs[cus["test_access_ids"]["export_ref"]]["sha256"] == level3c.id_list_sha256(TEST_ACCESS_IDS)
    assert refs[cus["development_ids"]["export_ref"]]["kind"] == "access_log"
    assert refs[cus["development_ids"]["export_ref"]]["sha256"] == level3c.id_list_sha256(DEV_IDS)


def test_sealed_hash_leaves_out_test_run_outputs(good):
    test = load(good.test_root)
    from lusmid.hashing import canonical_hash
    assert level3c.sealed_hash(test) != canonical_hash(test.descriptor)  # outputs are listed in the descriptor
    desc = dict(test.descriptor)
    desc["resources"] = [r for r in desc["resources"] if r["path"] not in level3c.TEST_RUN_OUTPUTS]
    assert level3c.sealed_hash(test) == canonical_hash(desc)
    desc2 = json.loads(json.dumps(test.descriptor))
    desc2["resources"][0]["hash"] = "sha256:" + "0" * 64  # a test row changed: the sealed hash changes
    test.descriptor = desc2
    assert level3c.sealed_hash(test) != good.sealed_hash


def test_sealed_package_not_run_without_custody_env():
    class O:
        custody_env = None
    with pytest.raises(NotRun, match="R15-05"):
        level3c.sealed_package(O())


def test_module_c_present(good, tmp_path):
    dev, test = load(good.dev_root), load(good.test_root)
    assert level3c.module_c_present(dev) and level3c.module_c_present(test)
    assert not level3c.module_c_present(dev, "3")
    full = load(make_l3(tmp_path / "full", criticality="critical").root)
    assert not level3c.module_c_present(full, "3+C")


# ---- levels ---------------------------------------------------------------------------------------------------

def test_level_checks_3c():
    assert LEVEL_CHECKS["3+C"] == LEVEL_CHECKS[3] | frozenset(P3C)
    assert len(P3C) == 11 and len(LEVEL_CHECKS["3+C"]) == 34
    assert all(c.startswith("P3C-") for c in P3C)


def test_custody_run_would_confirm(good, custody_run):
    """R4-19 + R4-03 lifted + R4-17: both members pass in one custody run -> would_confirm 3+C, level_confirmed 2."""
    rep, code = custody_run
    l3 = rep["level3"]
    assert rep["level_claimed"] == "3+C" and rep["level_confirmed"] == 2
    assert l3["checks_pass"] is True and l3["would_confirm"] is True, l3
    assert l3["module_c"] == {"present": True, "custody_env": True, "members_pass": True}
    assert LEVEL3_CAP_CRITICAL not in rep["level_notes"] and l3["criticality"] == "critical"
    assert LEVEL3_PROVISIONAL in rep["statements"] and LEVEL3_NO_C not in rep["statements"]
    assert code == EXIT_CONFIRMED
    assert schemas.errors(schemas.REPORT_IRI, rep) == []
    assert rep["options"]["custody_env"] == "test"


def test_custody_run_set_block_names_both_members(good, custody_run):
    rep, _ = custody_run
    st = rep["set"]
    dev, test = load(good.dev_root), load(good.test_root)
    from lusmid.hashing import canonical_hash
    assert st["development"]["name"] == dev.descriptor["name"]
    assert st["development"]["canonical_hash"] == canonical_hash(dev.descriptor)
    assert st["sealed_test"]["name"] == test.descriptor["name"]
    assert st["sealed_test"]["canonical_hash"] == canonical_hash(test.descriptor)
    assert st["sealed_test"]["sealed_hash"] == good.sealed_hash == st["set_json"]["sealed_test_canonical_hash"]
    assert st["sealed_test"]["checks_pass"] is True and st["sealed_test"]["not_passing"] == []
    assert st["sealed_test"]["dataset_role"] == "test"
    assert st["binding_problems"] == [] and st["members_pass"] is True


def test_p3c_checks_ran_in_the_custody_run(custody_run, stubs):
    rep, _ = custody_run
    by = by_id(rep)
    ran = [c for c in P3C if c != "P3C-SUP-01"]
    assert all(by[c]["status"] == "pass" for c in ran), {c: by[c]["status"] for c in ran}
    # in-house model (model_supplier.regulated_user true): P3C-SUP-01 is out of scope (R6-50), never blocking
    assert by["P3C-SUP-01"]["status"] == "not-run" and "R6-50" in by["P3C-SUP-01"]["reason"]


def test_supplier_set_runs_sup01(good_supplier, stubs):
    rep, code = good_supplier.validate()
    assert by_id(rep)["P3C-SUP-01"]["status"] == "pass"
    assert rep["level3"]["would_confirm"] is True and code == EXIT_CONFIRMED


def test_without_custody_env_3c_is_not_confirmed(good, stubs):
    """R4-19 / plan decision 2: no --custody-env -> checks that need the sealed package are not-run (R15-05) and a
    3+C claim never would-confirm."""
    rep, code = good.validate(custody=False)
    by = by_id(rep)
    if "P3C-SEP-01" in stubs:
        assert by["P3C-SEP-01"]["status"] == "not-run" and "R15-05" in by["P3C-SEP-01"]["reason"]
    assert rep["level3"]["would_confirm"] is False
    assert rep["level3"]["module_c"]["custody_env"] is False
    assert SET_NEEDS_CUSTODY in rep["level_notes"] or rep["level3"]["checks_pass"] is False
    assert rep["set"]["sealed_test"] is None and rep["set"]["custody_env"] is False
    assert "custody_env" not in rep["options"]
    assert code == EXIT_DOWNGRADED


def test_p3c_failure_blocks_3c(good, stubs, fail, tmp_path):
    if "P3C-CHG-01" in stubs:
        fail.add("P3C-CHG-01")
        rep, code = good.validate()
    else:
        # The real P3C-CHG-01 is registered (P46): break the preprocessing hash it compares (P46-11).
        def mut(s):
            s.dev.docs[level3c.CHANGE_TRIGGERS]["configuration_hashes"]["preprocessing"]["sha256"] = "0" * 64
        rep, code = make_set(tmp_path / "set", mutate_dev=mut).validate()
    assert by_id(rep)["P3C-CHG-01"]["status"] == "fail"
    assert rep["level3"]["checks_pass"] is False and rep["level3"]["would_confirm"] is False
    assert code == EXIT_DOWNGRADED


def test_sealed_member_failure_blocks_the_set(tmp_path, stubs):
    """Both members must pass (R4-19): a sealed test package whose data file changed fails P1-HASH-01 there."""
    def after(b):
        p = os.path.join(b.test_root, "data", "batch_features.csv")
        with open(p, "ab") as f:
            f.write(b"")
        data = open(p, "rb").read().replace(b"FX-P1", b"FX-P2", 1)
        with open(p, "wb") as f:
            f.write(data)
    b = make_set(tmp_path / "set", after=after)
    rep, code = b.validate()
    st = rep["set"]
    assert st["sealed_test"]["checks_pass"] is False and st["members_pass"] is False
    assert any(x["id"] == "P1-HASH-01" for x in st["sealed_test"]["not_passing"])
    assert rep["level3"]["would_confirm"] is False and rep["level3"]["module_c"]["members_pass"] is False
    assert code == EXIT_DOWNGRADED


def test_set_binding_mismatch_blocks_the_set(tmp_path, stubs):
    def mut(s):
        info = _read(s.dev.root, level3c.SET)
        info["sealed_test_package"]["canonical_hash"] = "0" * 64
        s.dev.docs[level3c.SET] = info
    b = make_set(tmp_path / "set", mutate_dev=mut)
    rep, code = b.validate()
    probs = rep["set"]["binding_problems"]
    assert probs and "sealed test package hash" in probs[0] and "R4-19" in probs[0]
    assert rep["set"]["members_pass"] is False and rep["level3"]["would_confirm"] is False
    assert code == EXIT_DOWNGRADED


def test_binding_problems_cover_split_json_and_roles(good, tmp_path):
    dev = load(good.dev_root)
    full = load(make_l3(tmp_path / "full").root)
    probs = level3c.set_binding_problems(dev, full)
    assert any("not a sealed test package" in p for p in probs)
    probs = level3c.set_binding_problems(full, None)
    assert any("not a development package" in p for p in probs) and any("set.json not found" in p for p in probs)


def test_critical_3c_without_module_c_is_capped(tmp_path, stubs):
    """R4-03: a full critical package claiming 3+C has no module C: capped at 2, R4-06a statement, set note."""
    rep, code = validate(make_l3(tmp_path / "pkg", criticality="critical").root, quiet=True, level="3+C",
                         qms_index=os.path.join(tmp_path, "pkg_qms_index.csv"))
    assert LEVEL3_CAP_CRITICAL in rep["level_notes"] and SET_FROM_DEVELOPMENT in rep["level_notes"]
    assert LEVEL3_NO_C in rep["statements"]
    assert rep["level3"]["would_confirm"] is False and rep["level3"]["module_c"]["present"] is False
    assert all(c["status"] == "not-run" and "R4-19" in c["reason"] for c in rep["checks"] if c["id"] in P3C)
    assert rep["set"]["set_json"] is None
    assert code == EXIT_DOWNGRADED


def test_development_member_claiming_3_is_capped(good, stubs):
    """A plain Level 3 claim never checks module C: P3C outside the claim, R4-03 cap, R4-06a statement, no set."""
    rep, code = good.validate(custody=False, level="3")
    by = by_id(rep)
    assert all(by[c]["status"] == "not-run" and "outside claimed level 3" in by[c]["reason"] for c in P3C)
    assert LEVEL3_CAP_CRITICAL in rep["level_notes"] and LEVEL3_NO_C in rep["statements"]
    assert "set" not in rep and "module_c" not in rep["level3"]
    assert code == EXIT_DOWNGRADED


def test_development_member_without_set_json_has_no_module_c(tmp_path, stubs):
    def mut(s):
        s.dev.remove.append(level3c.SET)
    b = make_set(tmp_path / "set", mutate_dev=mut)
    rep, _ = b.validate()
    assert rep["level3"]["module_c"]["present"] is False
    assert LEVEL3_CAP_CRITICAL in rep["level_notes"] and LEVEL3_NO_C in rep["statements"]
    assert rep["level3"]["would_confirm"] is False


def test_sealed_member_alone_never_would_confirm(good, stubs):
    rep, code = validate(good.test_root, quiet=True, qms_index=good.qms_index)
    assert rep["level3"]["checks_pass"] is True and rep["level3"]["would_confirm"] is False
    assert SET_FROM_DEVELOPMENT in rep["level_notes"]
    assert LEVEL3_NO_C not in rep["statements"]  # a sealed test package is a set member (R4-06a)
    by = by_id(rep)
    assert all(by[c]["status"] == "not-run" and "R4-19" in by[c]["reason"] for c in P3C)
    assert code == EXIT_DOWNGRADED


def test_level2_and_level3_reports_keep_their_shape(tmp_path, stubs):
    b = make_l3(tmp_path / "pkg")
    for lvl in ("2", "3"):
        rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, level=lvl)
        assert "set" not in rep and "custody_env" not in rep["options"]
        assert rep["level3"] is None or "module_c" not in rep["level3"]
        assert all(c["status"] == "not-run" and "outside claimed level" in c["reason"]
                   for c in rep["checks"] if c["id"] in P3C)


def test_not_implemented_note_when_p3c_checks_missing(good, monkeypatch):
    from lusmid.cli import _load_checks
    _load_checks()
    for cid in P3C:
        monkeypatch.delitem(REGISTRY, cid, raising=False)
    rep, code = good.validate()
    assert any("Level 3+C checks are not implemented yet" in n for n in rep["level_notes"])
    assert rep["level3"]["checks_pass"] is False and rep["level3"]["would_confirm"] is False


# ---- scoping and not-applicable ---------------------------------------------------------------------------

def test_scoping_of_p3c(good, good_supplier, tmp_path):
    dev, test = load(good.dev_root), load(good.test_root)
    for cid in P3C:
        ok, why = scoping.in_scope(cid, 3, test)
        assert not ok and "R4-19" in why
        ok, why = scoping.in_scope(cid, 3, dev)
        assert ok == (cid != "P3C-SUP-01"), (cid, why)
    ok, why = scoping.in_scope("P3C-SUP-01", 3, dev)
    assert "regulated user" in why and "R6-50" in why
    assert scoping.in_scope("P3C-SUP-01", 3, load(good_supplier.dev_root)) == (True, "")


def test_sup01_in_scope_when_supplier_not_declared(tmp_path):
    def mut(s):
        iu = _read(s.dev.root, "evidence/intended_use.json")
        iu.pop("model_supplier")
        s.dev.docs["evidence/intended_use.json"] = iu
    b = make_set(tmp_path / "set", mutate_dev=mut)
    dev = load(b.dev_root)
    assert level3c.supplier_is_regulated_user(dev) is None
    assert scoping.in_scope("P3C-SUP-01", 3, dev) == (True, "")


def test_public_reference_never_declares_module_c(tmp_path, stubs):
    def mut(d):
        d.desc["lusmid"]["record_class"] = "public_reference"
        d.desc["lusmid"]["profiles"] = ["lusmid:public-reference/0.1"]
        d.desc["lusmid"]["dataset_role"] = "development"
    b = make_l3(tmp_path / "pkg", mutate=mut)
    ok, why = scoping.in_scope("P3C-CUS-01", 3, load(b.root))
    assert not ok and "R4-07" in why
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, level="3+C")
    assert report.PUBLIC_REFERENCE_NO_C in rep["level_notes"] and rep["level3"]["would_confirm"] is False


def test_p3c_not_applicable_entry_fails(tmp_path, stubs):
    """R4-09: once a P3C check is in scope (3+C claim, development package) its subject exists."""
    def mut(s):
        s.dev.desc["lusmid"]["not_applicable"] = [{
            "item": "P3C-CHG-01", "justification": "fictional", "decided_by": "U-6RB31N",
            "decided_at": "2026-12-08T09:00:00+00:00"}]
    b = make_set(tmp_path / "set", mutate_dev=mut)
    rep, _ = b.validate(custody=False)
    c = by_id(rep)["P3C-CHG-01"]
    assert c["status"] == "fail" and "R4-09" in c["findings"][0]["message"]


# ---- command line ----------------------------------------------------------------------------------------------

def test_cli_custody_env(good, stubs, capsys):
    code = main(["validate", good.dev_root, "--custody-env", good.test_root, "--qms-index", good.qms_index,
                 "--no-report"])
    out = capsys.readouterr().out
    assert code == EXIT_CONFIRMED
    assert "package set (R4-19)" in out and "Level 3+C (provisional, advisory): would confirm" in out


def test_cli_custody_env_must_be_a_folder(good, tmp_path):
    assert main(["validate", good.dev_root, "--custody-env", str(tmp_path / "nope"), "--quiet",
                 "--no-report"]) == 3

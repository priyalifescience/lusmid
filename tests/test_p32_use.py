"""P32: Level 3 intended-use and subgroup checks P3-INT-01, P3-INT-02, P3-INT-03, P3-SUB-01 (spec 4.6; R6-25,
R6-26, R4-16, R6-13 b, R5-13). FICTIONAL data only. Each rule of each row has a mutated copy that fails with a
message naming the rule. P3-INT-03 is a fail-safe error since CODE01-B CC-20 (R6-25a, R6-25b)."""
import pytest

from helpers_l2 import sha, write_qms
from helpers_l3 import TABLE, make_l3
from lusmid.cli import validate

IU = "evidence/intended_use.json"
SCOPE = {"decision": "in_gmp", "approval": {"ref_id": "ref-qa-scope-01"}}


def result(b, cid, index=True):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index if index else None)
    return {c["id"]: c for c in rep["checks"]}[cid]


def msgs(c):
    return [f["message"] for f in c.get("findings", [])]


def status(b, cid, want, *needles, index=True):
    """The check has status `want` and (if needles are given) one finding contains every needle."""
    c = result(b, cid, index)
    assert c["status"] == want, c
    if needles:
        assert any(all(n in m for n in needles) for m in msgs(c)), msgs(c)
    return c


def fails(b, cid, *needles, index=True):
    return status(b, cid, "fail", *needles, index=index)


def passes(b, cid, index=True):
    c = result(b, cid, index)
    assert c["status"] == "pass" and not c.get("findings"), c
    return c


def iu(d):
    return d.docs[IU]


def ref(d, rid):
    return next(p for p in d.docs["evidence/refs.json"]["refs"] if p["ref_id"] == rid)


def add_ref(d, rid, kind, **kw):
    p = {"ref_id": rid, "kind": kind, "system": "eqms:FX-QMS-01", "document_id": rid.upper(), "version": "1",
         "retrieved_at": "2026-12-08T08:00:00+00:00", "attested_by": "U-3HX8TA"}
    p.update(kw)
    d.docs["evidence/refs.json"]["refs"].append(p)


def fields(d):
    return d.desc["resources"][0]["schema"]["fields"]


def field(d, name):
    return next(f for f in fields(d) if f["name"] == name)


def qms_set(rid, **kw):
    """after-hook: change the QMS index row of `rid`."""
    def after(b):
        rows = b.draft.qms
        for r in rows:
            if r["ref_id"] == rid:
                r.update(kw)
        write_qms(b.qms_index, rows)
    return after


def gmp_in(d):
    d.desc["lusmid"]["record_class"] = "gmp_record"
    d.desc["lusmid"]["governance"] = {"gmp_scope_decision": dict(SCOPE)}


PUBLISHED = {"uri": "https://example.org/lusmid-tests/decisions/fx-iu-0007-v1", "document_id": "FX-IU-0007",
             "version": "1", "sha256": sha(b"fictional published intended-use decision FX-IU-0007 v1")}


# ---- good package -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cid", ["P3-INT-01", "P3-INT-02", "P3-INT-03", "P3-SUB-01"])
def test_good_package_passes(tmp_path, cid):
    passes(make_l3(tmp_path / "pkg"), cid)


@pytest.mark.parametrize("role", ["development", "test", "monitoring"])
def test_good_package_passes_every_role(tmp_path, role):
    b = make_l3(tmp_path / "pkg", role=role)
    for cid in ("P3-INT-01", "P3-INT-02", "P3-INT-03", "P3-SUB-01"):
        passes(b, cid)


# ---- P3-INT-01 ----------------------------------------------------------------------------------------------

def test_int01_missing_file(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: d.docs.pop(IU))
    fails(b, "P3-INT-01", "not found", "R6-25")


@pytest.mark.parametrize("key,value", [("criticality", "medium"), ("model_components", [])])
def test_int01_allowed_values(tmp_path, key, value):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).__setitem__(key, value))
    fails(b, "P3-INT-01", key, "R6-25")


def test_int01_schema_required_field(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).pop("question_of_interest"))
    fails(b, "P3-INT-01", "question_of_interest", "R6-25")


def test_int01_sme_approver_system_account(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).__setitem__("sme_approver", "svc-sim-01"))
    fails(b, "P3-INT-01", "sme_approver", "system account", "R6-25")


def test_int01_sme_approver_pattern(tmp_path):
    def mut(d):
        d.desc["lusmid"]["actor_id_pattern"] = "^U-[A-Z0-9]{6}$"
        iu(d)["sme_approver"] = "QA-TEAM-1"
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-INT-01", "actor_id_pattern", "R6-25")


def test_int01_sme_approver_empty(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).__setitem__("sme_approver", "   "))
    fails(b, "P3-INT-01", "sme_approver", "empty", "R6-25")


def test_int01_approved_at_not_real(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).__setitem__("approved_at", "2026-02-30T10:00:00+00:00"))
    fails(b, "P3-INT-01", "approved_at", "R6-25")


@pytest.mark.parametrize("key", ["criticality_ref", "risk_assessment_ref"])
def test_int01_decision_pointers_listed(tmp_path, key):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).__setitem__(key, "ref-not-listed-01"))
    fails(b, "P3-INT-01", key, "ref-not-listed-01", "R5-13")


def test_int01_no_master(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).pop("master"))
    fails(b, "P3-INT-01", "master", "R6-25")


def test_int01_master_not_listed(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).__setitem__("master", {"ref_id": "ref-iu-master-99"}))
    fails(b, "P3-INT-01", "master.ref_id", "R5-13")


def test_int01_master_mismatch_with_index(tmp_path):
    """R4-16 'otherwise a QMS pointer': with an index given, the pointer must resolve; a hash mismatch fails."""
    b = make_l3(tmp_path / "pkg", after=qms_set("ref-iu-master-01", sha256="0" * 64))
    fails(b, "P3-INT-01", "ref-iu-master-01", "does not resolve", "R4-16")


def test_int01_master_without_index_is_fine_outside_gmp(tmp_path):
    passes(make_l3(tmp_path / "pkg"), "P3-INT-01", index=False)


def test_int01_published_master_outside_gmp(tmp_path):
    """R4-16: for a record_class other than gmp_record the master may be a published hash-bound record."""
    b = make_l3(tmp_path / "pkg", criticality="critical", mutate=lambda d: iu(d).__setitem__("master", dict(PUBLISHED)))
    passes(b, "P3-INT-01")


@pytest.mark.parametrize("drop", ["uri", "document_id", "version", "sha256"])
def test_int01_published_master_incomplete(tmp_path, drop):
    def mut(d):
        m = dict(PUBLISHED)
        if drop == "sha256":
            m["sha256"] = "abc123"
        else:
            m.pop(drop)
        iu(d)["master"] = m
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-INT-01", "published master", f"no {drop}", "R4-16")


def test_int01_gmp_in_gmp_resolved_pointer_passes(tmp_path):
    passes(make_l3(tmp_path / "pkg", mutate=gmp_in), "P3-INT-01")


def test_int01_gmp_in_gmp_needs_pointer_not_published(tmp_path):
    def mut(d):
        gmp_in(d)
        iu(d)["master"] = dict(PUBLISHED)
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-INT-01", "in_gmp", "R4-16")


def test_int01_gmp_in_gmp_pointer_needs_sha256(tmp_path):
    def mut(d):
        gmp_in(d)
        ref(d, "ref-iu-master-01").pop("sha256")
        ref(d, "ref-iu-master-01")["kind"] = "sop"  # an approval pointer must carry sha256 (refs schema)
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-INT-01", "sha256", "R6-13")


def test_int01_gmp_in_gmp_sha_mismatch(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=gmp_in, after=qms_set("ref-iu-master-01", sha256="1" * 64))
    fails(b, "P3-INT-01", "does not resolve", "R4-16")


def test_int01_gmp_in_gmp_without_index_not_run(tmp_path):
    c = status(make_l3(tmp_path / "pkg", mutate=gmp_in), "P3-INT-01", "not-run", index=False)
    assert "QMS index" in c["reason"] and "R4-16" in c["reason"]


def test_int01_gmp_in_gmp_without_index_other_failure_still_fails(tmp_path):
    def mut(d):
        gmp_in(d)
        iu(d)["approved_at"] = "2026-13-01T10:00:00+00:00"
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-INT-01", "approved_at", index=False)


# ---- P3-INT-02 ----------------------------------------------------------------------------------------------

def _events(used_at):
    from helpers_l2 import csv_bytes
    return csv_bytes(["used_at", "model_id", "model_version", "purpose"],
                     [[used_at, "FX-DISS-RISK", "1.0.0", "acceptance_test"]])


def test_int02_approval_after_first_test_use(tmp_path):
    b = make_l3(tmp_path / "pkg",
                mutate=lambda d: d.files.__setitem__("evidence/test_events.csv", _events("2026-10-04T10:00:00+00:00")))
    fails(b, "P3-INT-02", "first acceptance-test use", "R6-25")


def test_int02_equal_times_fail(tmp_path):
    b = make_l3(tmp_path / "pkg",
                mutate=lambda d: d.files.__setitem__("evidence/test_events.csv", _events("2026-10-05T10:00:00+00:00")))
    fails(b, "P3-INT-02", "not earlier than", "R6-25")


def test_int02_test_plan_approved_before_intended_use(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: add_ref(d, "ref-test-plan-01", "test_plan",
                                                           approved_at="2026-10-04T09:00:00+00:00"))
    fails(b, "P3-INT-02", "test-plan approval", "R6-25")


def test_int02_test_plan_approved_later_passes(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: add_ref(d, "ref-test-plan-01", "test_plan",
                                                           approved_at="2026-10-15T09:00:00+00:00"))
    passes(b, "P3-INT-02")


def test_int02_test_plan_time_unknown(tmp_path):
    """P40-A9: with no approval time on the pointer and no QMS index, the time is a missing input: not-run
    (R15-05). With the index (row without a time) the check fails."""
    b = make_l3(tmp_path / "pkg", mutate=lambda d: add_ref(d, "ref-test-plan-01", "test_plan"))
    rep, _ = validate(b.root, quiet=True)
    c = next(x for x in rep["checks"] if x["id"] == "P3-INT-02")
    assert c["status"] == "not-run" and "R15-05" in c["reason"], c


def test_int02_test_plan_time_from_qms_index(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: add_ref(d, "ref-test-plan-01", "test_plan"),
                after=qms_set("ref-test-plan-01", approved_at="2026-10-03T09:00:00+00:00"))
    fails(b, "P3-INT-02", "QMS index row ref-test-plan-01", "R6-25")


def test_int02_not_run_without_test_use(tmp_path):
    def mut(d):
        d.files.pop("evidence/test_events.csv")
        d.desc["resources"] = [r for r in d.desc["resources"] if r["name"] != "test_events"]
    c = status(make_l3(tmp_path / "pkg", mutate=mut), "P3-INT-02", "not-run")
    assert "R6-45a" in c["reason"]


def test_int02_missing_intended_use_fails(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: d.docs.pop(IU)), "P3-INT-02", "R6-25")


# ---- P3-INT-03 ----------------------------------------------------------------------------------------------

def _dynamic(d):
    iu(d)["model_components"][0]["model_class"] = "dynamic"


def test_int03_error_names_the_draft(tmp_path):
    c = fails(make_l3(tmp_path / "pkg", criticality="critical", mutate=_dynamic), "P3-INT-03",
              "the July 2025 Annex 22 draft", "xw-2026.12-a22draft2025-07", "R6-25a")
    assert all(f["severity"] == "E" for f in c["findings"])
    assert not any(w in m.lower() for m in msgs(c) for w in ("certified", "compliant", "approved"))


@pytest.mark.parametrize("pointer", ["ref-qa-scope-01", "ref-qa-scope-99"])
def test_int03_not_cleared_by_scope_pointer(tmp_path, pointer):
    """R6-25b: no pointer clears a decision component that is not static_deterministic."""
    def mut(d):
        _dynamic(d)
        iu(d)["annex22_scope_ref"] = pointer
    b = make_l3(tmp_path / "pkg", criticality="critical", mutate=mut)
    fails(b, "P3-INT-03", "No pointer", "R6-25b")
    fails(b, "P3-INT-03", "No pointer", "R6-25b", index=False)


def test_int03_without_a_declared_baseline_uses_the_default(tmp_path):
    def mut(d):
        _dynamic(d)
        d.desc["lusmid"].pop("regulatory_baseline")
    fails(make_l3(tmp_path / "pkg", criticality="critical", mutate=mut), "P3-INT-03", "xw-2026.12-a22draft2025-07")


@pytest.mark.parametrize("crit,fam,mc", [("non_critical", "generative_llm", "generative"),
                                         ("critical", "ml_classical", "static_deterministic")])
def test_int03_passes(tmp_path, crit, fam, mc):
    comp = {"model_family": fam, "model_class": mc, "role": "decision"}
    b = make_l3(tmp_path / "pkg", criticality=crit, mutate=lambda d: iu(d).__setitem__("model_components", [comp]))
    passes(b, "P3-INT-03")


# ---- P3-SUB-01 ----------------------------------------------------------------------------------------------

def test_sub01_subgroup_without_column(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: field(d, "line_id").pop("lusmid:subgroup"))
    fails(b, "P3-SUB-01", "'line'", TABLE, "R6-26")


def test_sub01_undeclared_marking_warns(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: field(d, "label_batch_id").__setitem__("lusmid:subgroup", "lot"))
    status(b, "P3-SUB-01", "warn", "'lot'", "does not declare", "R6-26")


def test_sub01_marked_twice_warns(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: field(d, "label_batch_id").__setitem__("lusmid:subgroup", "line"))
    status(b, "P3-SUB-01", "warn", "several columns", "R6-26")


def test_sub01_missing_intended_use(tmp_path):
    fails(make_l3(tmp_path / "pkg", mutate=lambda d: d.docs.pop(IU)), "P3-SUB-01", "R6-26")


def test_sub01_new_subgroup_needs_column(tmp_path):
    def mut(d):
        iu(d)["subgroups"].append({"id": "dryer", "definition": "Fictional dryer", "min_test_n": 2,
                                   "rationale_ref": "ref-sme-memo-01"})
    fails(make_l3(tmp_path / "pkg", mutate=mut), "P3-SUB-01", "'dryer'", "R6-26")

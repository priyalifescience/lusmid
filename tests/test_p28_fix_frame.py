"""P28 fixes to the Level 2 frame, provenance and quality checks (review A items 1-9, review B items 11-12).
FICTIONAL data only. Each test fails on the code before P28 and passes after. Decisions: build/spec_issues_P28_frame.md.
"""
import types

import pytest

from helpers_l2 import csv_bytes, make_gmp, make_public, sha
from lusmid import level2, registry, report, scoping
from lusmid.cli import validate
from lusmid.registry import CheckResult

ENGINEER = "U-3HX8TA"
NA_BASE = {"justification": "we chose not to run it", "decided_by": ENGINEER, "decided_at": "2026-12-09T09:00:00+00:00"}


def run(b, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, **kw)
    return rep


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def msgs(c):
    return [f["message"] for f in c.get("findings", [])]


def fails(b, cid, *needles, rep=None):
    c = by_id(rep or run(b))[cid]
    assert c["status"] == "fail", c
    assert any(all(n in m for n in needles) for m in msgs(c)), msgs(c)
    return c


def passes(b, cid):
    c = by_id(run(b))[cid]
    assert c["status"] == "pass" and not c.get("findings"), c
    return c


def pub(tmp_path, fn=None, name="p"):
    return make_public(tmp_path / name, mutate=fn) if fn else make_public(tmp_path / name)


def gmp(tmp_path, fn=None, name="g"):
    return make_gmp(tmp_path / name, mutate=fn, release=False) if fn else make_gmp(tmp_path / name)


def transfer(d):
    return d.docs["provenance.json"]["transfer"]


def claim(d, cid):
    return next(c for c in d.docs["quality.json"]["claims"] if c["id"] == cid)


def ref(d, rid):
    return next(r for r in d.docs["evidence/refs.json"]["refs"] if r["ref_id"] == rid)


def set_excl_cell(d, col, value):
    rows = [r.split(",") for r in d.files["exclusions.csv"].decode("utf-8").splitlines()]
    rows[1][rows[0].index(col)] = value
    d.files["exclusions.csv"] = csv_bytes(rows[0], rows[1:])


# ---- good packages stay good -----------------------------------------------------------------------------

@pytest.mark.parametrize("maker", [pub, gmp])
def test_good_packages_pass_the_fixed_checks(tmp_path, maker):
    rep = run(maker(tmp_path))
    for cid in ("P1-PRV-01", "P1-LIN-01", "P1-XFR-01", "P1-EXC-01", "P1-QUA-01", "P1-QUA-02"):
        c = by_id(rep)[cid]
        assert c["status"] == "pass" and not c.get("findings"), c


# ---- 1. R4-09: a check whose subject always exists at Level 2 cannot be marked not applicable ---------------

@pytest.mark.parametrize("cid", ["P1-PRV-01", "P1-LIN-01", "P1-XFR-01", "P1-QUA-01", "P1-QUA-02", "P1-DIC-01",
                                 "P1-VER-01", "P1-REF-01", "P1-CAT-01"])
def test_r4_09_mandatory_subject_not_applicable_fails(tmp_path, cid):
    b = pub(tmp_path, lambda d: d.desc["lusmid"].__setitem__("not_applicable", [dict(NA_BASE, item=cid)]))
    c = fails(b, cid, "subject always exists", "R4-09")
    assert c["status"] != "n/a-justified"


def test_r4_09_gmp_mandatory_subject_with_pointer_still_fails(tmp_path):
    def m(d):
        ptr = ref(d, "ref-scope-01")
        d.desc["lusmid"]["not_applicable"] = [dict(NA_BASE, item=i, pointer=ptr) for i in ("P2-SDV-01", "P1-LIN-02")]
    rep = run(gmp(tmp_path, m))
    for cid in ("P2-SDV-01", "P1-LIN-02"):
        fails(None, cid, "subject always exists", "R4-09", rep=rep)


def test_r4_09_mandatory_set_is_level2_only():
    # P53-A2 added the Level 1 half: five Level 1 checks whose subject always exists
    level1 = {"P1-LAY-01", "P1-FMT-01", "P1-ROLE-01", "P1-CRS-01", "P1-CRS-02"}
    assert set(registry.MANDATORY_SUBJECT) <= set(report.LEVEL_CHECKS[2]) | level1
    assert not set(registry.MANDATORY_SUBJECT) & registry.NEVER_NA


# ---- 2. R15-10a: the cap does not depend on P1-REF-01 having run -------------------------------------------

def test_r15_10a_backstop_function():
    ok = [CheckResult("P1-REF-01", "pass", "x", 2)]
    assert report.qms_evidence_cap("gmp_record", ok, 2) == (None, "")
    for st in ("not-run", "n/a-justified"):
        cap, note = report.qms_evidence_cap("gmp_record", [CheckResult("P1-REF-01", st, "x", 2)], 2)
        assert cap == 1 and "QMS evidence not resolved" in note and "R15-10a" in note
    assert report.qms_evidence_cap("gmp_record", [], 2)[0] == 1  # absent
    assert report.qms_evidence_cap("public_reference", [], 2) == (None, "")
    assert report.qms_evidence_cap("gmp_record", [], 1) == (None, "")


def test_r15_10a_cap_applies_when_ref01_is_bypassed(tmp_path, monkeypatch):
    """Even if the R4-09 gate were lifted, an n/a-justified P1-REF-01 caps a gmp_record package at Level 1."""
    monkeypatch.delitem(registry.MANDATORY_SUBJECT, "P1-REF-01")

    def m(d):
        d.desc["lusmid"]["not_applicable"] = [dict(NA_BASE, item="P1-REF-01", pointer=ref(d, "ref-scope-01"))]
    rep = run(gmp(tmp_path, m))
    assert by_id(rep)["P1-REF-01"]["status"] == "n/a-justified"
    assert rep["level_confirmed"] == 1
    assert not [c["id"] for c in rep["checks"] if c["status"] == "fail"]  # the cap, not a failing check, holds it
    assert any("QMS evidence not resolved" in n and "P1-REF-01 is n/a-justified" in n for n in rep["level_notes"])


# ---- 3. XFR-01: counts are JSON integers ----------------------------------------------------------------------

def test_xfr_float_counts_fail(tmp_path):
    def m(d):
        t = transfer(d)
        for k in ("source_count", "package_count", "excluded_count"):
            t[k] = float(t[k])
    b = pub(tmp_path, m)
    rep = run(b)
    fails(None, "P1-XFR-01", "counts are JSON integers", "R9-04", rep=rep)
    fails(None, "P1-PRV-01", "is not of type 'integer'", rep=rep)


def test_xfr_float_counts_still_reconciled(tmp_path):
    def m(d):
        transfer(d)["source_count"] = 999.0
    fails(pub(tmp_path, m), "P1-XFR-01", "source_count 999 != package_count", "R9-04")


def test_xfr_fractional_count_fails(tmp_path):
    fails(pub(tmp_path, lambda d: transfer(d).__setitem__("package_count", 6.5)), "P1-XFR-01", "not a whole count",
          "R9-04")


def test_reader_rejects_integral_float():
    assert level2.schema_errors(level2.schemas.PROVENANCE_IRI, {"$schema": "x", "activities": [],
                                                                "transfer": {"source_count": 3.0}})
    errs = [m for _p, m in level2.schema_errors(level2.schemas.PROVENANCE_IRI,
                                                {"transfer": {"source_count": 3.0}})]
    assert any("3.0 is not of type 'integer'" in m for m in errs)


# ---- 4. XFR-01: the transfer verification covers every data table ---------------------------------------------

def test_xfr_empty_resources_fails(tmp_path):
    def m(d):
        t = transfer(d)
        t["resources"], t["package_count"], t["source_count"], t["excluded_count"] = [], 0, 1, 1
        t["control_totals"]["after"] = sha(b"")  # the list hash over no files
    fails(pub(tmp_path, m), "P1-XFR-01", "leaves out the data table data/exports.csv", "R9-04")


def test_xfr_partial_resources_fails_gmp(tmp_path):
    fails(gmp(tmp_path, lambda d: transfer(d).__setitem__("resources", ["data/qc_results.csv"])), "P1-XFR-01",
          "leaves out the data table", "R9-04")


def test_xfr_duplicate_resource_fails(tmp_path):
    fails(pub(tmp_path, lambda d: transfer(d).__setitem__("resources", ["data/exports.csv", "data/exports.csv"])),
          "P1-XFR-01", "more than once", "R9-04")


def test_xfr_full_resources_list_passes(tmp_path):
    passes(pub(tmp_path, lambda d: transfer(d).__setitem__("resources", ["data/exports.csv"])), "P1-XFR-01")


# ---- 5. QUA-02 recomputes every claim of the four measures; QUA-01 needs claims ---------------------------------

def test_qua02_other_method_ref_is_still_recomputed(tmp_path):
    def m(d):
        for c in d.docs["quality.json"]["claims"]:
            c["method_ref"] = "sop:DQ-07/" + c["measure"]
            c["result"] = 0.42
    fails(pub(tmp_path, m), "P1-QUA-02", "q-pub-01", "recomputed 1.0000", "R10-02")


def test_qua02_measure_text_and_sub_dimension_are_read(tmp_path):
    def m(d):
        claim(d, "q-pub-01").update(method_ref="site-rule:DQ-1", measure="Completeness rate", result=0.5)
        claim(d, "q-pub-02").update(method_ref="site-rule:DQ-2", measure="distinct share", result=0.5)
    rep = run(pub(tmp_path, m))
    fails(None, "P1-QUA-02", "q-pub-01", "completeness", rep=rep)
    fails(None, "P1-QUA-02", "q-pub-02", "uniqueness", rep=rep)


def test_qua02_recomputed_claim_without_tolerance_fails(tmp_path):
    def m(d):
        c = claim(d, "q-pub-01")
        c["method_ref"] = "site-rule:DQ-1"
        for k in ("tolerance", "tool", "tool_version"):
            c.pop(k)
    fails(pub(tmp_path, m), "P1-QUA-02", "no valid tolerance", "R10-02")


def test_qua02_table_scope_is_recomputed(tmp_path):
    def blank(d):
        d.files["data/exports.csv"] = d.files["data/exports.csv"].replace(b",1250.5,", b",,", 1)
        claim(d, "q-pub-01")["scope"] = {"table": "exports"}
    # 6 rows x 6 fields, one blank cell: 35/36
    fails(pub(tmp_path, blank, "a"), "P1-QUA-02", "table exports", "recomputed 0.9722", "R10-02")
    passes(pub(tmp_path, lambda d: claim(d, "q-pub-02").__setitem__("scope", {"table": "exports"}), "b"), "P1-QUA-02")


def test_qua01_no_claims_fails(tmp_path):
    fails(pub(tmp_path, lambda d: d.docs["quality.json"].__setitem__("claims", [])), "P1-QUA-01", "no quality claims",
          "L2-4")


# ---- 6. impossible timestamps fail ------------------------------------------------------------------------------

@pytest.mark.parametrize("s,ok", [("2026-02-28T10:00:00+00:00", True), ("2024-02-29T23:59:60Z", True),
                                  ("2026-02-30T10:00:00+00:00", False), ("2026-12-08T99:99:99+00:00", False),
                                  ("2026-13-01T10:00:00+00:00", False), ("2026-12-08T10:00:00+25:00", False),
                                  ("2026-12-08T10:00:00", False), ("2026-12-08T10:00:00+00:00\n", False)])
def test_parse_datetime_is_strict(s, ok):
    assert (level2.parse_datetime(s) is not None) is ok


def test_prv_impossible_activity_times_fail(tmp_path):
    def m(d):
        a = d.docs["provenance.json"]["activities"][0]
        a["started_at"], a["ended_at"] = "2026-02-30T10:00:00+00:00", "2026-12-08T99:99:99+00:00"
    c = fails(pub(tmp_path, m), "P1-PRV-01", "2026-02-30", "R9-01")
    assert any("99:99:99" in x for x in msgs(c))


def test_qua_impossible_checked_at_fails(tmp_path):
    fails(pub(tmp_path, lambda d: claim(d, "q-pub-01").__setitem__("checked_at", "2026-13-45T16:00:00+00:00")),
          "P1-QUA-01", "2026-13-45", "R10-01")


def test_exc_impossible_decided_at_fails(tmp_path):
    fails(pub(tmp_path, lambda d: set_excl_cell(d, "decided_at", "2026-02-30T11:00:00+00:00")), "P1-EXC-01",
          "decided_at", "R9-05")


# ---- 7. EXC-01: package-scope rows resolve in the retained raw set ---------------------------------------------

def test_exc_any_id_not_in_hash_list_fails(tmp_path):
    fails(pub(tmp_path, lambda d: set_excl_cell(d, "record_id", "ANY-ID-AT-ALL")), "P1-EXC-01",
          "'ANY-ID-AT-ALL' is not in the hash list", "R9-05")


def test_exc_no_raw_set_and_no_hash_list_fails(tmp_path):
    def m(d):
        del d.files["evidence/retained_records.csv"]
        d.desc["resources"] = [r for r in d.desc["resources"] if r.get("path") != "evidence/retained_records.csv"]
    fails(pub(tmp_path, m), "P1-EXC-01", "cannot be resolved", "no hash list", "R9-05")


def test_exc_hash_list_must_cover_the_raw_set(tmp_path):
    def m(d):
        lines = d.files["evidence/retained_records.csv"].decode("utf-8").splitlines()
        d.files["evidence/retained_records.csv"] = ("\r\n".join(lines[:-2] + [lines[-1]]) + "\r\n").encode()
    fails(pub(tmp_path, m), "P1-EXC-01", "the hash list lists 6 records", "7 rows", "R9-05")


def test_exc_hash_list_bad_hash_fails(tmp_path):
    def m(d):
        d.files["evidence/retained_records.csv"] += f"sha256:{'0' * 64},EXP-9999,not-a-hash\r\n".encode()
    fails(pub(tmp_path, m), "P1-EXC-01", "record_sha256 'not-a-hash'", "R9-05")


def test_exc_gmp_resolves_by_hash_list(tmp_path):
    passes(gmp(tmp_path), "P1-EXC-01")
    fails(gmp(tmp_path, lambda d: set_excl_cell(d, "record_id", "TS-000099"), "b"), "P1-EXC-01",
          "'TS-000099' is not in the hash list", "R9-05")


# ---- 8. decided_by fullmatches actor_id_pattern -------------------------------------------------------------------

def test_exc_decided_by_must_fullmatch_pattern(tmp_path):
    def m(d):
        d.desc["lusmid"]["actor_id_pattern"] = "(U|S)-[A-Z0-9]{6}"  # no anchors: match() would accept a prefix
        set_excl_cell(d, "decided_by", f"{ENGINEER} jane.doe@example.com")
    fails(gmp(tmp_path, m), "P1-EXC-01", "does not match lusmid.actor_id_pattern", "R9-05")


# ---- 9. transfer audit-trail pointer kind; LIN-02 code version ------------------------------------------------------

def test_xfr_audit_trail_ref_kind(tmp_path):
    fails(pub(tmp_path, lambda d: ref(d, "ref-pub-log-01").__setitem__("kind", "sop")), "P1-XFR-01",
          "must be of kind audit_trail_export", "R9-04")


def test_lin02_pointer_code_version_must_match(tmp_path):
    fails(gmp(tmp_path, lambda d: ref(d, "ref-cc-etl-01").__setitem__("code_version", "0badc0de"), "a"),
          "P1-LIN-02", "names code version '0badc0de'", "R9-01")
    passes(gmp(tmp_path, lambda d: ref(d, "ref-cc-etl-01").__setitem__("code_version", "9c41e7a"), "b"), "P1-LIN-02")


# ---- 11. resolve(): QMS status is not a resolution condition (R15-10) ------------------------------------------

def test_closed_change_control_still_resolves(tmp_path):
    def m(d):
        next(r for r in d.qms if r["ref_id"] == "ref-cc-etl-01")["status"] = "closed"
    rep = run(gmp(tmp_path, m))
    assert by_id(rep)["P1-REF-01"]["status"] == "pass", by_id(rep)["P1-REF-01"]
    assert not any("QMS evidence not resolved" in n for n in rep["level_notes"])


def test_rec01_keeps_its_in_force_rule(tmp_path):
    def m(d):
        next(r for r in d.qms if r["ref_id"] == "ref-scope-01")["status"] = "closed"
    fails(gmp(tmp_path, m), "P2-REC-01", "QMS record status is 'closed'")


# ---- 12. P4 checks apply to any record class that declares the profile ------------------------------------------

def P(rc, profiles=()):
    return types.SimpleNamespace(record_class=rc, access="internal", profiles=list(profiles), lusmid={})


@pytest.mark.parametrize("cid,pkg,ok", [
    ("P4-QC-01", P("research", ["lusmid:qc-results/0.1"]), True),
    ("P4-QC-02", P("research", ["lusmid:qc-results/0.1"]), True),
    ("P4-BAT-01", P("research", ["lusmid:batch-process/0.1"]), True),
    ("P4-BAT-01", P("research", ["lusmid:qc-results/0.1"]), False),
    ("P4-QC-01", P(None, ["lusmid:qc-results/0.1"]), True),
    ("P2-GOV-01", P("research", ["lusmid:qc-results/0.1"]), False),   # P2 stays gmp_record only (R4-05)
    ("P4-QC-01", P("public_reference", ["lusmid:qc-results/0.1"]), False),  # 4.3 public_reference list
])
def test_p4_scoping_follows_the_profile(cid, pkg, ok):
    got, why = scoping.in_scope(cid, 2, pkg)
    assert got is ok and (ok or why)


# ---- report package block: descriptor name and dataset_version (for P2-REL-01) ----------------------------------

def test_report_names_package_and_dataset_version(tmp_path):
    b = gmp(tmp_path, lambda d: d.desc["lusmid"].__setitem__("dataset_version", "1.2.0"))
    rep = run(b)
    assert rep["package"]["name"] == b.desc["name"]
    assert rep["package"]["dataset_version"] == "1.2.0"
    from lusmid import schemas
    assert schemas.errors(schemas.REPORT_IRI, rep) == []

"""P14 fixes from review C: claimed level, not-run, exit codes, n/a rules, GMP items, report pointers and HTML.
FICTIONAL data only."""
import json

from helpers import write_package
from lusmid.cli import main, validate
from test_p09_card_gmp import GMP_CSV, gmp, msgs, qms


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def go(folder, mutate=None, qms_path=None, **kw):
    write_package(str(folder), mutate)
    rep, code = validate(str(folder), quiet=True, qms_index=qms_path, **kw)
    return by_id(rep), code, rep


def chain(*ms):
    def m(desc, files):
        for f in ms:
            f(desc, files)
    return m


# ---- C1 claimed level from the package -------------------------------------------------------

def test_claim_read_from_package_and_downgraded(tmp_path):
    _, code, rep = go(tmp_path, lambda d, f: d["lusmid"].__setitem__("level_claimed", "2"))
    # A Level 1 package claiming 2: confirmed 1, exit 1 (Stage 2: either the Level 2 checks fail on it, or,
    # while they are not built yet, a note says Level 2 cannot be confirmed).
    assert rep["level_claimed"] == "2" and rep["level_confirmed"] == 1 and code == 1


def test_cli_level_overrides_and_is_noted(tmp_path):
    _, code, rep = go(tmp_path, lambda d, f: d["lusmid"].__setitem__("level_claimed", "2"), level="1")
    assert rep["level_claimed"] == "1" and code == 0
    assert rep["options"]["level_source"] == "command line"
    assert any("instead of the package's" in n for n in rep["level_notes"])


def test_claim_3c_is_reported_as_string(tmp_path):
    # P31: dataset_role is required at Level 3 (R4-18, spec_issues_P31.md P31-2)
    _, code, rep = go(tmp_path, lambda d, f: d["lusmid"].update(level_claimed="3+C", dataset_role="full"))
    assert rep["level_claimed"] == "3+C" and code == 1
    assert by_id(rep)["P1-RPT-01"]["status"] == "pass"


# ---- C3 / C4 not-run and exit codes ----------------------------------------------------------

def test_missing_qms_index_file_is_usage_error(tmp_path):
    write_package(str(tmp_path / "pkg"), gmp())
    assert main(["validate", str(tmp_path / "pkg"), "--quiet", "--no-report",
                 "--qms-index", str(tmp_path / "nope.csv")]) == 3


def test_rec01_without_index_warns_and_level_1_holds(tmp_path):
    # CC-40 (owner decision 11 Dec 2026): was not-run (blocking); now W, so Level 1 is confirmed without an index
    c, code, rep = go(tmp_path / "pkg", gmp())
    assert c["P2-REC-01"]["status"] == "warn" and rep["level_confirmed"] == 1 and code == 0


def test_internal_error_exits_3(tmp_path, monkeypatch):
    from lusmid import registry

    def boom(pkg, opts):
        raise RuntimeError("boom")
    monkeypatch.setattr(registry.REGISTRY["P1-UNIT-01"], "func", boom)
    c, code, _ = go(tmp_path)
    assert c["P1-UNIT-01"]["status"] == "not-run" and "boom" in c["P1-UNIT-01"]["reason"] and code == 3


def test_non_utf8_qms_index_is_a_finding_not_a_crash(tmp_path):
    p = tmp_path / "qms_index.csv"
    p.write_bytes(open(qms(tmp_path), "rb").read().replace(b"eqms:QMS-01", "eqms:QMS-\xe9".encode("latin-1")))
    c, code, _ = go(tmp_path / "pkg", gmp(), qms_path=str(p))
    assert c["P2-REC-01"]["status"] == "fail" and "UTF-8" in msgs(c["P2-REC-01"]) and code == 2


# ---- n/a design (R4-09, R4-10) ---------------------------------------------------------------

def na(item, pointer=True):
    e = {"item": item, "justification": "x", "decided_by": "U-AAAAAA", "decided_at": "2027-01-10"}
    if pointer:
        e["pointer"] = {"ref_id": "ref-scope-01"}
    return e


def test_absent_subject_is_pass_with_reason(tmp_path):
    c, _, _ = go(tmp_path)
    assert c["P1-CRS-03"]["status"] == "pass" and c["P1-CRS-03"]["reason"].startswith("nothing to check")


def test_na_for_existing_subject_fails(tmp_path):
    c, _, _ = go(tmp_path, lambda d, f: d["lusmid"].__setitem__("not_applicable", [na("P1-UNIT-01", False)]))
    assert c["P1-UNIT-01"]["status"] == "fail" and "R4-09" in msgs(c["P1-UNIT-01"])


def test_gmp_na_needs_pointer(tmp_path):
    m = chain(gmp(), lambda d, f: d["lusmid"].__setitem__("not_applicable", [na("P1-CRS-03", False)]))
    c, _, _ = go(tmp_path / "a", m, qms(tmp_path))
    assert c["P1-CRS-03"]["status"] == "fail" and "R4-10" in msgs(c["P1-CRS-03"])
    m = chain(gmp(), lambda d, f: d["lusmid"].__setitem__("not_applicable", [na("P1-CRS-03", True)]))
    c, _, _ = go(tmp_path / "b", m, qms(tmp_path))
    assert c["P1-CRS-03"]["status"] == "n/a-justified"  # P53-A2: P1-FMT-01 always has a subject


def test_gmp_pii_na_with_actor_columns_fails(tmp_path):
    m = chain(gmp(), lambda d, f: d["lusmid"].__setitem__("not_applicable", [na("P2-PII-01")]))
    c, _, _ = go(tmp_path / "pkg", m, qms(tmp_path))
    assert c["P2-PII-01"]["status"] == "fail"


# ---- C2 table without type ------------------------------------------------------------------

def test_gmp_table_without_type_is_still_checked(tmp_path):
    def m(d, f):
        gmp()(d, f)
        d["resources"][0].pop("type", None)
        d["resources"][0]["schema"].pop("lusmid:recordStatus")
    c, _, _ = go(tmp_path / "pkg", m, qms(tmp_path))
    assert c["P2-REC-01"]["status"] == "fail" and "recordStatus" in msgs(c["P2-REC-01"])


# ---- C6 / C8 actor columns ------------------------------------------------------------------

def test_integer_actor_column_checked(tmp_path):
    csv = GMP_CSV.replace("U-7Q2K9P", "1001").replace("U-5KD20M", "1002")

    def m(d, f):
        gmp(csv=csv)(d, f)
        for fl in d["resources"][0]["schema"]["fields"]:
            if fl["name"] == "analyst":
                fl["type"] = "integer"
    c, _, _ = go(tmp_path / "pkg", m, qms(tmp_path))
    assert c["P2-PII-01"]["status"] == "fail" and "'1001'" in msgs(c["P2-PII-01"])


def test_actor_id_and_by_user_columns_detected(tmp_path):
    from lusmid.checks.p2_gmp_l1 import is_actor_name
    for n in ("analyst_id", "operator_id", "tested_by_user", "verified_by", "user_name", "raised_by"):
        assert is_actor_name(n), n
    for n in ("batch_id", "recorded_at", "operator_count", "line_id", "comment", "status"):
        assert not is_actor_name(n), n
    csv = GMP_CSV.replace("analyst", "analyst_id").replace("U-5KD20M", "jane.doe@example.com")

    def m(d, f):
        gmp(csv=csv)(d, f)
        for fl in d["resources"][0]["schema"]["fields"]:
            if fl["name"] == "analyst":
                fl["name"] = "analyst_id"
    c, _, _ = go(tmp_path / "pkg", m, qms(tmp_path))
    m_ = msgs(c["P2-PII-01"])
    assert c["P2-PII-01"]["status"] == "fail" and "e-mail" in m_


# ---- C7 redaction_status --------------------------------------------------------------------

def test_redaction_status_column_forces_derived_extract(tmp_path):
    csv = GMP_CSV.replace(",comment\r\n", ",comment,redaction_status\r\n").replace(",ok\r\n", ",ok,redacted\r\n")

    def m(d, f):
        gmp(csv=csv, status="original")(d, f)
        d["resources"][0]["schema"]["fields"].append(
            {"name": "redaction_status", "type": "string", "description": "R13-06 status"})
    c, _, _ = go(tmp_path / "pkg", m, qms(tmp_path))
    assert c["P2-PII-02"]["status"] == "fail" and "redaction_status" in msgs(c["P2-PII-02"])


# ---- C10-C14 QMS index ----------------------------------------------------------------------

def test_blank_or_unknown_qms_status_fails(tmp_path):
    for i, st in enumerate(("", "in_review")):
        c, _, _ = go(tmp_path / f"p{i}", gmp(), qms(tmp_path, status=st))
        assert c["P2-REC-01"]["status"] == "fail" and "QMS record status" in msgs(c["P2-REC-01"])


def test_duplicate_ref_id_fails(tmp_path):
    p = qms(tmp_path)
    lines = open(p, encoding="utf-8").read().splitlines()
    open(p, "w", encoding="utf-8").write("\n".join(lines + [lines[1].replace("effective", "superseded")]) + "\n")
    c, _, _ = go(tmp_path / "pkg", gmp(), p)
    assert c["P2-REC-01"]["status"] == "fail" and "more than once" in msgs(c["P2-REC-01"])


def test_uppercase_sha_in_index_resolves(tmp_path):
    from test_p09_card_gmp import APPROVAL_SHA
    c, code, _ = go(tmp_path / "pkg", gmp(), qms(tmp_path, sha_value=" " + APPROVAL_SHA.upper()))
    assert c["P2-REC-01"]["status"] == "pass", c["P2-REC-01"]


def test_header_only_index_with_wrong_columns(tmp_path):
    p = tmp_path / "q.csv"
    p.write_text("id,doc\n", encoding="utf-8")
    c, _, _ = go(tmp_path / "pkg", gmp(), str(p))
    assert "lacks columns" in msgs(c["P2-REC-01"])
    p.write_text("ref_id,system,document_id,version,status,sha256\n", encoding="utf-8")
    c, _, _ = go(tmp_path / "pkg2", gmp(), str(p))
    assert "effective_from" in msgs(c["P2-REC-01"])


def test_true_copy_pointer_must_resolve(tmp_path):
    def m(d, f):
        gmp(status="true_copy")(d, f)
        d["resources"][0]["schema"]["lusmid:trueCopyProcedure"] = {"ref_id": "ref-nowhere"}
    c, _, _ = go(tmp_path / "pkg", m, qms(tmp_path))
    assert c["P2-REC-01"]["status"] == "fail" and "ref-nowhere" in msgs(c["P2-REC-01"])


# ---- C15 / C16 report ------------------------------------------------------------------------

def test_report_lists_pointers_and_qms_index(tmp_path):
    _, code, rep = go(tmp_path / "pkg", gmp(), qms(tmp_path))
    assert code == 0
    st = {p["ref_id"]: p["status"] for p in rep["pointers"]}
    assert st == {"ref-scope-01": "resolved", "ref-mes-01": "format-only"}
    assert rep["qms_index"]["sha256"] and len(rep["qms_index"]["sha256"]) == 64
    assert "qms_index.meta.json" in rep["qms_index"]["meta_note"]


def test_html_rendering_written(tmp_path):
    write_package(str(tmp_path))
    assert main(["validate", str(tmp_path), "--quiet"]) == 0
    h = (tmp_path / "conformance_report.html").read_text(encoding="utf-8")
    from lusmid.report import DISCLAIMER
    import html
    assert html.escape(DISCLAIMER) in h and "<script" not in h.lower()


def test_public_reference_statement_only_from_level_2(tmp_path):
    def pr(level):
        def m(d, f):
            d["lusmid"]["record_class"] = "public_reference"
            d["lusmid"]["level_claimed"] = level
        return m
    _, _, rep = go(tmp_path / "a", pr("1"))
    assert rep["statements"] == []
    _, _, rep = go(tmp_path / "b", pr("2"))
    assert "not GMP records" in " ".join(rep["statements"])
    assert json.dumps(rep).count("certified") == 0

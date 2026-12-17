"""P28: fixes to the GMP Level 2 checks P2-ALC-01..05, P2-GOV-01, P2-AUD-01, P2-RET-01, P2-HYB-01, P2-SDV-01,
P2-TXT-01 and P2-REL-01 after the independent review (build/spec_issues_P28_gmp.md). One test per finding; each
failed before the fix. FICTIONAL data only: every package is built by tests/helpers_l2.py."""
import csv
import io
import json
import os

from helpers_l2 import ENGINEER, csv_bytes, json_bytes, make_gmp, write_qms
from lusmid.cli import validate
from lusmid.report import content_sha256

QC, DEV = "data/qc_results.csv", "data/deviations.csv"


def run(b, qms=True, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index if qms else None, **kw)
    return {c["id"]: c for c in rep["checks"]}


def gmp(tmp_path, mutate, **kw):
    return run(make_gmp(tmp_path / "pkg", mutate=mutate, release=False), **kw)


def fails(c, cid, rule, status="fail"):
    assert c[cid]["status"] == status, c[cid]
    assert any(rule in f["message"] for f in c[cid].get("findings", [])), c[cid].get("findings")


def passes(c, cid):
    assert c[cid]["status"] == "pass" and not c[cid].get("findings"), c[cid]


def schema(d, name):
    return next(r for r in d.desc["resources"] if r["name"] == name)["schema"]


def amap(d, name):
    return schema(d, name)["lusmid:alcoaMap"]


def field(d, table, name):
    return next(f for f in schema(d, table)["fields"] if f["name"] == name)


def edit_csv(d, rel, fn):
    rows = list(csv.reader(io.StringIO(d.files[rel].decode("utf-8"))))
    header, body = rows[0], rows[1:]
    fn(header, body)
    d.files[rel] = csv_bytes(header, body)


def set_cell(d, rel, row, col, value):
    def fn(h, b):
        b[row][h.index(col)] = value
    edit_csv(d, rel, fn)


def prov(d):
    return d.docs["provenance.json"]


def source(d, entity):
    return next(u for u in prov(d)["activities"][0]["used"] if u["entity"] == entity)


def disclose(d, text):
    d.files["README.md"] = d.files["README.md"].replace(b"Actor IDs are pseudonyms;",
                                                        text.encode() + b" Actor IDs are pseudonyms;")


# ---- 1. P2-ALC-03: time roles mapped as constants -------------------------------------------------------------

def test_alc03_time_constants_are_checked(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "deviations").__setitem__("recorded_at", {"constant": "2026-11-01T00:00:00"}))
    fails(c, "P2-ALC-03", "recorded_at constant '2026-11-01T00:00:00' is not an RFC 3339 date-time with offset")
    c = gmp(tmp_path / "b", lambda d: amap(d, "deviations").__setitem__(
        "recorded_at", {"constant": "2027-06-01T00:00:00+00:00"}))
    fails(c, "P2-ALC-03", "recorded_at constant 2027-06-01T00:00:00+00:00 is later than lusmid.created_at")
    c = gmp(tmp_path / "c", lambda d: amap(d, "deviations").__setitem__("reviewed_at", {"constant": "yesterday"}))
    fails(c, "P2-ALC-03", "reviewed_at constant 'yesterday' is not an RFC 3339")
    c = gmp(tmp_path / "d", lambda d: amap(d, "deviations").__setitem__(
        "recorded_at", {"constant": "2026-11-01T00:00:00+00:00"}))
    passes(c, "P2-ALC-03")


# ---- 2. P2-ALC-04: review_status constant ---------------------------------------------------------------------

def test_alc04_review_status_constant_uses_the_code_list(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "qc_results").__setitem__("review_status", {"constant": "entered"}))
    fails(c, "P2-ALC-04", "not 'includes_not_final' (R6-06a)")
    passes(gmp(tmp_path / "b", lambda d: amap(d, "qc_results").__setitem__("review_status", {"constant": "approved"})),
           "P2-ALC-04")


# ---- 3. P2-ALC-05 / P2-ALC-02: declared system accounts used without actor_kind -------------------------------

def test_alc05_constant_naming_a_system_agent_is_a_system_actor(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "qc_results").__setitem__("actor", {"constant": "S-ETL001"}))
    fails(c, "P2-ALC-05", "has no actor_kind = system; it is treated as a system actor")
    fails(c, "P2-ALC-05", "system actor (actor) evidence: no pointer given (R6-08)")
    fails(c, "P2-ALC-05", "manual-entry indicator (lusmid:manualEntry = true) (R6-08)")
    fails(c, "P2-ALC-02", "constant 'S-ETL001' names a system account the package declares")


def test_alc05_column_value_naming_a_system_agent(tmp_path):
    c = gmp(tmp_path, lambda d: set_cell(d, QC, 0, "analyst", "S-ETL001"))
    fails(c, "P2-ALC-05", "1 record(s) name the system account(s) 'S-ETL001'")
    fails(c, "P2-ALC-05", "in a table with a manual-entry indicator")
    fails(c, "P2-ALC-02", "'S-ETL001' is a system account the package declares")


# ---- 4. P2-ALC-01: record_id constant -------------------------------------------------------------------------

def test_alc01_record_id_is_never_a_constant(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "deviations").__setitem__("record_id", {"constant": "DEV"}))
    fails(c, "P2-ALC-01", "role record_id maps to a constant")


# ---- 5. P2-ALC-02: shared accounts ----------------------------------------------------------------------------

def _shared_qc(d, decision="ref-risk-01", card=True):
    f = field(d, "qc_results", "analyst")
    f["lusmid:attribution"] = "shared_account"
    if decision:
        f["lusmid:attributionDecision"] = {"ref_id": decision}
    if card:
        disclose(d, "`qc_results.analyst` holds the shared account LIMS-BENCH-1 for two results.")
    set_cell(d, QC, 0, "analyst", "LIMS-BENCH-1")
    set_cell(d, QC, 1, "analyst", "LIMS-BENCH-1")


def test_alc02_shared_account_accepted(tmp_path):
    passes(gmp(tmp_path, _shared_qc), "P2-ALC-02")


def test_alc02_shared_account_role_only_value_still_fails(tmp_path):
    def m(d):
        _shared_qc(d)
        set_cell(d, QC, 2, "analyst", "QA")
        set_cell(d, QC, 3, "analyst", "Operator")
    c = gmp(tmp_path, m)
    fails(c, "P2-ALC-02", "actor value 'QA' names a role or group, not an individual (R6-07)")
    fails(c, "P2-ALC-02", "actor value 'Operator' names a role or group")


def test_alc02_shared_account_decision_must_resolve(tmp_path):
    def m(d):
        _shared_qc(d)
        next(r for r in d.qms if r["ref_id"] == "ref-risk-01")["status"] = "withdrawn"
    c = gmp(tmp_path, m)
    fails(c, "P2-ALC-02", "'ref-risk-01' does not resolve in the QMS index")
    fails(c, "P2-ALC-02", "is a shared or generic account")
    # without --qms-index the decision is checked for form only
    passes(gmp(tmp_path / "b", m, qms=False), "P2-ALC-02")


def test_alc02_shared_account_disclosed_in_composition(tmp_path):
    c = gmp(tmp_path, lambda d: _shared_qc(d, card=False))
    fails(c, "P2-ALC-02", "the card's Composition section does not disclose them (name the shared or generic account")


# ---- 6. P2-SDV-01, P2-AUD-01 c): system IDs are not individuals ------------------------------------------------

def test_sdv01_verifier_is_not_a_system_account(tmp_path):
    c = gmp(tmp_path, lambda d: prov(d)["source_verification"].__setitem__("verifier", "S-HIST01"))
    fails(c, "P2-SDV-01", "verifier 'S-HIST01' is a system account the package declares")


def test_sdv01_string_agents_count_as_extraction_agents(tmp_path):
    def m(d):
        prov(d)["activities"][0]["agents"] = ["S-ETL001", ENGINEER]
        prov(d)["source_verification"]["verifier"] = ENGINEER
    fails(gmp(tmp_path, m), "P2-SDV-01", "is an agent of the extraction")


def test_aud01_extraction_reviewer_is_not_a_system_account(tmp_path):
    def m(d):
        for e in d.docs["evidence/audit_trail_refs.json"]["systems"]:
            e["extraction_review"]["reviewer"] = "S-ETL001"
    fails(gmp(tmp_path, m), "P2-AUD-01", "c) extraction reviewer 'S-ETL001' is a system account")


# ---- 7. P2-ALC-04: second-person review -----------------------------------------------------------------------

def test_alc04_reviewer_is_not_the_actor(tmp_path):
    def m(d):
        edit_csv(d, QC, lambda h, b: b[0].__setitem__(h.index("reviewed_by"), b[0][h.index("analyst")]))
    fails(gmp(tmp_path, m), "P2-ALC-04", "row 2 (record QCR-0001): reviewed_by")
    fails(gmp(tmp_path / "b", m), "P2-ALC-04", "is the actor of the record; the review is by a second person")


# ---- 8. P2-HYB-01: paper or hybrid originals recorded in provenance --------------------------------------------

def test_hyb01_applies_when_provenance_records_paper(tmp_path):
    def m(d):
        source(d, "src-lims-results").update(original_medium="paper", extraction_method="manual_transcription")
    c = gmp(tmp_path, m)
    fails(c, "P2-HYB-01", "provenance records source 'src-lims-results' feeding this table with original medium paper")
    fails(c, "P2-HYB-01", "capture procedure (lusmid:captureProcedure): no pointer given (R6-05b)")
    # only the table of that source system is affected
    assert all(f["where"] == QC for f in c["P2-HYB-01"]["findings"]), c["P2-HYB-01"]["findings"]


def test_hyb01_manual_transcription_without_stated_medium(tmp_path):
    def m(d):
        src = source(d, "src-lims-results")
        src["extraction_method"] = "manual_transcription"
        src.pop("original_medium")
    fails(gmp(tmp_path, m), "P2-HYB-01", "original medium not stated and extraction method 'manual_transcription'")

    def electronic(d):  # transcription from an electronic original stays with P2-MAN-01 (spec_issues_P28_gmp)
        source(d, "src-lims-results")["extraction_method"] = "manual_transcription"
    c = gmp(tmp_path / "b", electronic)
    assert c["P2-HYB-01"]["status"] == "pass" and "nothing to check" in c["P2-HYB-01"]["reason"]


# ---- 9. P2-RET-01: site_period ---------------------------------------------------------------------------------

def _special(until, period="P30Y"):
    def m(d):
        d.docs["evidence/retention.json"]["entries"] = [{
            "retention_class": "batch_record_special", "product_type": "atmp", "basis": "site rule (fictional)",
            "site_period": period, "legal_basis": "Fictional product-specific rule (test only)",
            "retain_until": until, "read_only": True, "location_class": "eqms_read_only_archive",
            "last_restore_test": "2026-11-02"}]
    return m


def test_ret01_site_period_is_applied(tmp_path):
    fails(gmp(tmp_path, _special("2028-12-01")), "P2-RET-01",
          "retain_until 2028-12-01 is earlier than 2058-11-30")
    passes(gmp(tmp_path / "b", _special("2058-11-30")), "P2-RET-01")
    fails(gmp(tmp_path / "c", _special("2058-11-30", "thirty years")), "P2-RET-01",
          "site_period 'thirty years' is not an ISO 8601 duration")
    fails(gmp(tmp_path / "d", _special("2038-11-29", "P10Y")), "P2-RET-01", "earlier than 2038-11-30")


# ---- 10. P2-RET-01: commercial preset without QP certification date -------------------------------------------

def test_ret01_missing_qp_certification_date_warns(tmp_path):
    def m(d):
        for i in (0, 1):
            set_cell(d, "evidence/retention_inputs.csv", i, "qp_certification_date", "")
        d.docs["evidence/retention.json"]["entries"][0]["retain_until"] = "2029-11-30"
    c = gmp(tmp_path, m)
    fails(c, "P2-RET-01", "has no qp_certification_date", status="warn")
    assert all(f["severity"] == "W" for f in c["P2-RET-01"]["findings"])


# ---- 11. P2-REL-01: the bound pre-release report -----------------------------------------------------------------

def _rebind_report(edit):
    """Edit the pre-release report, then bind release_ref.json and the QMS release record to the edited file."""
    def after(b):
        p = os.path.join(b.root, "conformance_report.json")
        with open(p, encoding="utf-8") as f:
            rep = json.load(f)
        edit(rep)
        rep["report_content_sha256"] = sha = content_sha256(rep)  # the release binds the content hash (decision 3)
        data = json_bytes(rep)
        with open(p, "wb") as f:
            f.write(data)
        rp = os.path.join(b.root, "release_ref.json")
        with open(rp, encoding="utf-8") as f:
            rel = json.load(f)
        rel["report_content_sha256"] = sha
        with open(rp, "wb") as f:
            f.write(json_bytes(rel))
        row = next(r for r in b.draft.qms if r["ref_id"] == "ref-release-01")
        row["bound_sha256"] = row["bound_sha256"].split(";")[0] + ";" + sha
        write_qms(b.qms_index, b.draft.qms)
    return after


def test_rel01_report_is_for_this_package(tmp_path):
    c = run(make_gmp(tmp_path / "g", after=_rebind_report(
        lambda r: r["package"].__setitem__("canonical_hash", "0" * 64))), verify_release=True)
    fails(c, "P2-REL-01", "the release record cites a report on another package or version")


def test_rel01_report_confirms_the_released_level(tmp_path):
    c = run(make_gmp(tmp_path / "g", after=_rebind_report(lambda r: r.__setitem__("level_confirmed", 1))),
            verify_release=True)
    fails(c, "P2-REL-01", "the pre-release report confirms level 1, less than the level 2 being released")


def test_rel01_report_must_be_in_the_folder(tmp_path):
    def after(b):
        os.remove(os.path.join(b.root, "conformance_report.json"))
    c = run(make_gmp(tmp_path / "g", after=after), verify_release=True)
    fails(c, "P2-REL-01", "is not in the package folder")


# ---- 12. P2-TXT-01: redaction_status values ----------------------------------------------------------------------

def test_txt01_redaction_status_values(tmp_path):
    def m(d):
        field(d, "deviations", "redaction_status")["categories"].append("pending")
        set_cell(d, DEV, 1, "redaction_status", "pending")
    fails(gmp(tmp_path, m), "P2-TXT-01", "row 3: redaction_status 'pending' does not say the free text was "
                                         "pseudonymised before packaging")
    c = gmp(tmp_path / "b", lambda d: set_cell(d, DEV, 0, "redaction_status", "not_redacted"))
    fails(c, "P2-TXT-01", "redaction_status 'not_redacted'")


# ---- 13. P2-GOV-01: scope decision before work starts ----------------------------------------------------------

def test_gov01_scope_decision_before_work_starts(tmp_path):
    def late_qms(d):
        row = next(r for r in d.qms if r["ref_id"] == "ref-scope-01")
        row.update(effective_from="2027-01-01", approved_at="2027-01-01T10:00:00+00:00")
    c = gmp(tmp_path, late_qms)
    fails(c, "P2-GOV-01", "QMS index effective_from 2027-01-01 is later than the start of the first provenance "
                          "activity (2026-12-08T08:00:00+00:00)")
    fails(c, "P2-GOV-01", "QMS index approved_at 2027-01-01T10:00:00+00:00 is later")

    def late_ref(d):
        next(p for p in d.docs["evidence/refs.json"]["refs"] if p["ref_id"] == "ref-scope-01")["approved_at"] = \
            "2026-12-08T09:00:00+00:00"
    fails(gmp(tmp_path / "b", late_ref, qms=False), "P2-GOV-01", "approved_at in evidence/refs.json")


# ---- 14. P2-REL-01: release not before package creation --------------------------------------------------------

def test_rel01_release_not_before_creation(tmp_path):
    def after(b):
        p = os.path.join(b.root, "release_ref.json")
        with open(p, encoding="utf-8") as f:
            rel = json.load(f)
        rel["pointer"]["approved_at"] = "2020-01-01T00:00:00+00:00"
        with open(p, "wb") as f:
            f.write(json_bytes(rel))
    c = run(make_gmp(tmp_path / "g", after=after), verify_release=True)
    fails(c, "P2-REL-01", "approved_at 2020-01-01T00:00:00+00:00 is earlier than lusmid.created_at")

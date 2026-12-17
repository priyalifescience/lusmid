"""P22: ALCOA+ role mapping checks P2-ALC-01 to P2-ALC-05 and P2-MAN-01 (spec 4.5, 6.5, R7-04a, R13-05).
FICTIONAL data only: every package is built by tests/helpers_l2.py."""
import csv
import io

import pytest

from helpers_l2 import csv_bytes, make_gmp, make_public
from lusmid.cli import validate

P22 = ("P2-ALC-01", "P2-ALC-02", "P2-ALC-03", "P2-ALC-04", "P2-ALC-05", "P2-MAN-01")


def run(b, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index, **kw)
    return {c["id"]: c for c in rep["checks"]}


def gmp(tmp_path, mutate):
    return run(make_gmp(tmp_path / "pkg", mutate=mutate, release=False))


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


TABLE_OF = {"QCR": "qc_results", "DEV": "deviations", "BR": "batch_records", "TS": "process_timeseries"}


def add_exclusion(d, record_id, scope="analysis"):
    table = TABLE_OF[record_id.split("-")[0]]  # exclusions.csv names the record's table (owner decision 4a)
    edit_csv(d, "exclusions.csv", lambda h, b: b.append(
        [record_id, scope, "TEST_ONLY", "Fictional exclusion for a test", "U-3HX8TA", "2026-12-08T09:30:00+00:00",
         "ref-sdv-01", table]))


def fails(c, cid, rule, status="fail"):
    assert c[cid]["status"] == status, c[cid]
    assert any(rule in f["message"] for f in c[cid].get("findings", [])), c[cid].get("findings")


def passes(c, cid):
    assert c[cid]["status"] == "pass" and not c[cid].get("findings"), c[cid]


QC, BATCH, TS, DEV = "data/qc_results.csv", "data/batch_records.csv", "data/process_timeseries.csv", \
    "data/deviations.csv"


# ---- good packages --------------------------------------------------------------------------------------------

def test_good_gmp_package_passes(tmp_path):
    c = run(make_gmp(tmp_path / "g"))
    for cid in P22:
        passes(c, cid)
    assert "nothing to check" in c["P2-MAN-01"]["reason"]  # no manual transcription in the good package


def test_public_package_is_out_of_scope(tmp_path):
    c = run(make_public(tmp_path / "p"))
    for cid in P22:
        assert c[cid]["status"] == "not-run" and "public_reference" in c[cid]["reason"], c[cid]


# ---- P2-ALC-01 ------------------------------------------------------------------------------------------------

def test_alc01_no_map(tmp_path):
    fails(gmp(tmp_path, lambda d: schema(d, "qc_results").pop("lusmid:alcoaMap")), "P2-ALC-01", "no lusmid:alcoaMap (R6-06)")


@pytest.mark.parametrize("role", ["record_id", "actor", "actor_role", "recorded_at", "source_system_id"])
def test_alc01_mandatory_role_missing(tmp_path, role):
    c = gmp(tmp_path, lambda d: amap(d, "deviations").pop(role))
    fails(c, "P2-ALC-01", f"mandatory role {role} is not mapped")


def test_alc01_role_maps_to_missing_column(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "qc_results").__setitem__("recorded_at", "entered_at"))
    fails(c, "P2-ALC-01", "which the table does not have (R6-06)")


def test_alc01_instrument_required_in_profile_tables(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "qc_results").pop("instrument_or_equipment_id"))
    fails(c, "P2-ALC-01", "mandatory role instrument_or_equipment_id is not mapped")


def test_alc01_batch_role_required_when_records_relate_to_a_batch(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "qc_results").pop("batch_or_material_id"))
    fails(c, "P2-ALC-01", "batch_or_material_id is not mapped (R6-06)")


def test_alc01_record_status_needs_role_or_table_key(tmp_path):
    c = gmp(tmp_path, lambda d: schema(d, "deviations").pop("lusmid:recordStatus"))
    fails(c, "P2-ALC-01", "mandatory role record_status is neither mapped")

    def as_role(d):  # carried as a role constant instead of the table key: fine for P2-ALC-01
        schema(d, "deviations").pop("lusmid:recordStatus")
        amap(d, "deviations")["record_status"] = {"constant": "derived_extract"}
    passes(gmp(tmp_path / "b", as_role), "P2-ALC-01")


def test_alc01_empty_constant(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "qc_results").__setitem__("source_system_id", {"constant": ""}))
    fails(c, "P2-ALC-01", "empty constant (R6-06)")


@pytest.mark.parametrize("col,role", [("analyst", "actor"), ("recorded_at", "recorded_at")])
def test_alc01_null_actor_or_time_unless_excluded(tmp_path, col, role):
    c = gmp(tmp_path, lambda d: set_cell(d, QC, 0, col, ""))
    fails(c, "P2-ALC-01", f"role {role} ({col}) is empty and the record is not listed in exclusions.csv")

    def excluded(d):
        set_cell(d, QC, 0, col, "")
        add_exclusion(d, "QCR-0001")
    passes(gmp(tmp_path / "b", excluded), "P2-ALC-01")


def test_alc01_null_source_column(tmp_path):
    def m(d):
        edit_csv(d, DEV, lambda h, b: [h.append("src_system")] + [r.append("eqms:QMS-01") for r in b])
        schema(d, "deviations")["fields"].append({"name": "src_system", "type": "string", "description": "Source",
                                                  "lusmid:origin": "raw"})
        amap(d, "deviations")["source_system_id"] = "src_system"
        set_cell(d, DEV, 1, "src_system", "")
    fails(gmp(tmp_path, m), "P2-ALC-01", "role source_system_id (src_system) is empty")


# ---- P2-ALC-02 ------------------------------------------------------------------------------------------------

def test_alc02_pattern_mismatch(tmp_path):
    c = gmp(tmp_path, lambda d: set_cell(d, QC, 1, "analyst", "LIMSUSR-0042"))
    fails(c, "P2-ALC-02", "does not match actor_id_pattern (R6-07)")


def _loose(d):
    d.desc["lusmid"]["actor_id_pattern"] = "^[A-Za-z0-9_-]+$"


@pytest.mark.parametrize("value", ["QA", "Operator", "Lab", "QA-TEAM-2"])
def test_alc02_role_only_value_fails_even_with_a_loose_pattern(tmp_path, value):
    def m(d):
        _loose(d)
        set_cell(d, BATCH, 0, "operator", value)
    fails(gmp(tmp_path, m), "P2-ALC-02", "names a role or group, not an individual (R6-07)")


def test_alc02_actor_equal_to_its_role_value(tmp_path):
    def m(d):
        _loose(d)
        set_cell(d, QC, 0, "analyst", "LEAD7")
        set_cell(d, QC, 0, "analyst_role", "LEAD7")
    fails(gmp(tmp_path, m), "P2-ALC-02", "names a role or group")


def test_alc02_actor_role_must_be_separate(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "qc_results").__setitem__("actor_role", "analyst"))
    fails(c, "P2-ALC-02", "map to the same column 'analyst'; the role must be separate (R6-07)")
    c = gmp(tmp_path / "b", lambda d: amap(d, "qc_results").pop("actor_role"))
    fails(c, "P2-ALC-02", "actor_role is not mapped")


def test_alc02_reviewer_and_signer_roles_checked(tmp_path):
    c = gmp(tmp_path, lambda d: set_cell(d, BATCH, 2, "approved_by", "QMSUSR-0007"))
    fails(c, "P2-ALC-02", "'QMSUSR-0007' does not match actor_id_pattern")


def test_alc02_missing_pattern(tmp_path):
    c = gmp(tmp_path, lambda d: d.desc["lusmid"].pop("actor_id_pattern"))
    fails(c, "P2-ALC-02", "actor_id_pattern is missing (R6-07)")


def test_alc02_system_constant_must_match_pattern(tmp_path):
    def m(d):
        amap(d, "process_timeseries")["actor"]["constant"] = "HIST-SERVICE"
    fails(gmp(tmp_path, m), "P2-ALC-02", "constant 'HIST-SERVICE' does not match actor_id_pattern")


def test_alc02_private_mode_ids_only_when_internal(tmp_path):
    c = gmp(tmp_path, lambda d: d.desc["lusmid"].__setitem__("personal_data", "personal"))
    fails(c, "P2-ALC-02", "allowed only in private mode, access internal")

    def internal(d):
        d.desc["lusmid"].update(personal_data="personal", access="internal")
    fails(gmp(tmp_path / "b", internal), "P2-ALC-02", "must be marked with lusmid:personal (R13-05)")

    def marked(d):
        internal(d)
        for table, cols in (("qc_results", ("analyst", "reviewed_by")),
                            ("batch_records", ("operator", "reviewed_by", "approved_by")),
                            ("deviations", ("raised_by", "reviewed_by"))):
            for col in cols:
                field(d, table, col)["lusmid:personal"] = "https://w3id.org/dpv/pd#Identifying"
    passes(gmp(tmp_path / "c", marked), "P2-ALC-02")


def _shared(d):
    _loose(d)
    field(d, "deviations", "raised_by")["lusmid:attribution"] = "shared_account"
    set_cell(d, DEV, 0, "raised_by", "MES-SHIFT-A")


def disclose_shared(d):
    """R6-08: shared-account records are disclosed in the card's Composition section (P28)."""
    d.files["README.md"] = d.files["README.md"].replace(
        b"Actor IDs are pseudonyms;", b"`deviations.raised_by` holds one shared account (MES-SHIFT-A). Actor IDs are "
                                      b"pseudonyms;")


def test_alc02_shared_account_needs_exclusion_or_qa_decision(tmp_path):
    fails(gmp(tmp_path, _shared), "P2-ALC-02", "shared or generic account")

    def excluded(d):
        _shared(d)
        disclose_shared(d)
        add_exclusion(d, "DEV-2026-101")
        add_exclusion(d, "DEV-2026-102")
    passes(gmp(tmp_path / "b", excluded), "P2-ALC-02")

    def accepted(d):
        _shared(d)
        disclose_shared(d)
        field(d, "deviations", "raised_by")["lusmid:attributionDecision"] = {"ref_id": "ref-risk-01"}
    passes(gmp(tmp_path / "c", accepted), "P2-ALC-02")


# ---- P2-ALC-03 ------------------------------------------------------------------------------------------------

def test_alc03_recorded_at_without_offset(tmp_path):
    c = gmp(tmp_path, lambda d: set_cell(d, QC, 2, "recorded_at", "2026-11-04T09:15:00"))
    fails(c, "P2-ALC-03", "is not an RFC 3339 date-time with offset (R6-09")


def test_alc03_review_time_without_offset(tmp_path):
    c = gmp(tmp_path, lambda d: set_cell(d, BATCH, 0, "approved_at", "2026-11-02T12:00:00"))
    fails(c, "P2-ALC-03", "approved_at '2026-11-02T12:00:00' is not an RFC 3339 date-time with offset")


def test_alc03_recorded_after_package_creation(tmp_path):
    c = gmp(tmp_path, lambda d: set_cell(d, DEV, 1, "opened_at", "2026-12-09T09:00:01+00:00"))
    fails(c, "P2-ALC-03", "is later than lusmid.created_at")
    # an offset that puts the same instant before creation is fine
    c = gmp(tmp_path / "b", lambda d: set_cell(d, DEV, 1, "opened_at", "2026-12-09T09:30:00+01:00"))
    passes(c, "P2-ALC-03")


def _swap_sequence(d):
    def fn(h, b):
        i = h.index("sequence")
        b[2][i], b[3][i] = b[3][i], b[2][i]
    edit_csv(d, TS, fn)


def test_alc03_sequence_not_monotonic(tmp_path):
    fails(gmp(tmp_path, _swap_sequence), "P2-ALC-03", "declared sequence fields are monotonic (R6-09)")


def test_alc03_sequence_field_not_a_column(tmp_path):
    c = gmp(tmp_path, lambda d: schema(d, "process_timeseries").__setitem__("lusmid:sequenceFields", ["seq_no"]))
    fails(c, "P2-ALC-03", "declared sequence field 'seq_no' is not a column")


def test_alc03_tz_ambiguous_rows_are_listed_and_left_out(tmp_path):
    def m(d):
        _swap_sequence(d)  # row 4 (TS-000004, sequence 3) now follows sequence 4
        edit_csv(d, TS, lambda h, b: [h.append("tz_ambiguous")] +
                 [r.append("true" if i == 3 else "false") for i, r in enumerate(b)])
        schema(d, "process_timeseries")["fields"].append(
            {"name": "tz_ambiguous", "type": "boolean", "description": "Ambiguous local hour (R7-04a)",
             "lusmid:origin": "derived", "lusmid:derivedBy": "act-curate-01", "trueValues": ["true"],
             "falseValues": ["false"]})
    c = gmp(tmp_path, m)
    assert c["P2-ALC-03"]["status"] == "advisory", c["P2-ALC-03"]
    (f,) = c["P2-ALC-03"]["findings"]
    assert "tz_ambiguous" in f["message"] and "TS-000004" in f["message"] and "R7-04a" in f["message"]


def _local_source(d, origin_of_recorded="derived"):
    """qc_results gains the raw source local time (R7-04a); recorded_at becomes the derived RFC 3339 field."""
    edit_csv(d, QC, lambda h, b: [h.append("recorded_local")] +
             [r.append(r[h.index("recorded_at")][:19].replace("T", " ")) for r in b])
    schema(d, "qc_results")["fields"].append(
        {"name": "recorded_local", "type": "string", "description": "Source local time (LIMS export, no offset)",
         "lusmid:origin": "raw", "lusmid:timezoneAssumed": "Europe/Dublin"})
    if origin_of_recorded == "derived":
        field(d, "qc_results", "recorded_at").update({"lusmid:origin": "derived", "lusmid:derivedBy": "act-derive-01"})


def test_alc03_recorded_at_must_not_map_the_raw_local_field(tmp_path):
    def m(d):
        _local_source(d)
        amap(d, "qc_results")["recorded_at"] = "recorded_local"
    fails(gmp(tmp_path, m), "P2-ALC-03", "maps to the raw local-time field 'recorded_local'")


def test_alc03_r704a_needs_recorded_at_source(tmp_path):
    fails(gmp(tmp_path, _local_source), "P2-ALC-03", "recorded_at_source is not mapped (R7-04a)")

    def mapped(d):
        _local_source(d)
        amap(d, "qc_results")["recorded_at_source"] = "recorded_local"
    passes(gmp(tmp_path / "b", mapped), "P2-ALC-03")

    def wrong(d):
        _local_source(d)
        amap(d, "qc_results")["recorded_at_source"] = "reviewed_at"
    fails(gmp(tmp_path / "c", wrong), "P2-ALC-03", "recorded_at_source maps to 'reviewed_at'")


# ---- P2-ALC-04 ------------------------------------------------------------------------------------------------

def test_alc04_review_status_must_be_mapped(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "qc_results").pop("review_status"))
    fails(c, "P2-ALC-04", "review_status role is not mapped (R6-06a)")


def test_alc04_captured_review_roles_must_be_mapped(tmp_path):
    c = gmp(tmp_path, lambda d: amap(d, "deviations").pop("reviewed_at"))
    fails(c, "P2-ALC-04", "column 'reviewed_at' holds a review role but is not mapped to it (R6-06a)")


def test_alc04_esignature_roles_together(tmp_path):
    def m(d):
        amap(d, "batch_records").pop("signature_meaning")
    fails(gmp(tmp_path, m), "P2-ALC-04", "e-signature roles incomplete: signature_meaning")


@pytest.mark.parametrize("value", ["entered", "", "pending"])
def test_alc04_non_final_records_need_includes_not_final(tmp_path, value):
    c = gmp(tmp_path, lambda d: set_cell(d, QC, 4, "review_status", value))
    fails(c, "P2-ALC-04", "not 'includes_not_final' (R6-06a)")

    def declared(d):
        set_cell(d, QC, 4, "review_status", value)
        schema(d, "qc_results")["lusmid:reviewState"] = "includes_not_final"
    passes(gmp(tmp_path / "b", declared), "P2-ALC-04")


def test_alc04_final_needs_a_code_list_final_column(tmp_path):
    def m(d):
        edit_csv(d, "codelists/review_status.csv", lambda h, b: [h.pop(2)] + [r.pop(2) for r in b])
    fails(gmp(tmp_path, m), "P2-ALC-04", "has no 'code' and 'final' columns (R6-06a)")

    def no_list(d):
        f = field(d, "deviations", "review_status")
        f.pop("lusmid:vocabulary")
        schema(d, "deviations").pop("foreignKeys")
    fails(gmp(tmp_path / "b", no_list), "P2-ALC-04", "cannot tell which review states are final")


def test_alc04_foreign_key_finds_the_code_list(tmp_path):
    passes(gmp(tmp_path, lambda d: field(d, "batch_records", "review_status").pop("lusmid:vocabulary")), "P2-ALC-04")


# ---- P2-ALC-05 ------------------------------------------------------------------------------------------------

def _ts_actor(d):
    return amap(d, "process_timeseries")["actor"]


@pytest.mark.parametrize("evidence,rule", [
    (None, "no pointer given (R6-08)"),
    ({"ref_id": "ref-cc-etl-01"}, "is of kind 'change_control', expected validation_report or sop (R6-08)"),
    ({"ref_id": "ref-not-listed"}, "is not listed in evidence/refs.json (R6-08"),
])
def test_alc05_system_actor_needs_evidence(tmp_path, evidence, rule):
    def m(d):
        if evidence is None:
            _ts_actor(d).pop("evidence")
        else:
            _ts_actor(d)["evidence"] = evidence
    fails(gmp(tmp_path, m), "P2-ALC-05", rule)


def test_alc05_sop_evidence_is_accepted(tmp_path):
    passes(gmp(tmp_path, lambda d: _ts_actor(d).__setitem__("evidence", {"ref_id": "ref-sop-extract-01"})),
           "P2-ALC-05")


def test_alc05_no_system_actor_with_manual_entry(tmp_path):
    c = gmp(tmp_path, lambda d: schema(d, "process_timeseries").__setitem__("lusmid:manualEntry", True))
    fails(c, "P2-ALC-05", "manual-entry indicator (lusmid:manualEntry = true) (R6-08)")


def test_alc05_no_system_actor_for_shared_accounts(tmp_path):
    c = gmp(tmp_path, lambda d: field(d, "process_timeseries", "equipment_id").__setitem__(
        "lusmid:attribution", "shared_account"))
    fails(c, "P2-ALC-05", "must not be mapped to a system actor (R6-08)")


# ---- P2-MAN-01 ------------------------------------------------------------------------------------------------

def _manual(d):
    """The deviations source becomes a manual transcription (fictional). Provenance does not tie a source to one
    output, so every output of the extraction activity counts as fed by it (spec_issues_P22)."""
    src = next(u for u in d.docs["provenance.json"]["activities"][0]["used"] if u["entity"] == "src-qms-deviations")
    src["extraction_method"] = "manual_transcription"


def test_man01_manual_transcription_into_critical_field_warns(tmp_path):
    c = gmp(tmp_path, _manual)
    fails(c, "P2-MAN-01", "no second-person verification pointer", status="warn")
    assert all(f["severity"] == "W" for f in c["P2-MAN-01"]["findings"])
    assert {f["where"] for f in c["P2-MAN-01"]["findings"]} == {"data/qc_results.csv#result_value",
                                                                "data/batch_records.csv#actual_value"}


def test_man01_verification_pointer_clears_the_warning(tmp_path):
    def m(d):
        _manual(d)
        schema(d, "qc_results")["lusmid:verificationRecord"] = {"ref_id": "ref-sdv-01"}
        field(d, "batch_records", "actual_value")["lusmid:verificationRecord"] = {"ref_id": "ref-sdv-01"}
    passes(gmp(tmp_path, m), "P2-MAN-01")


def test_man01_pointer_of_wrong_kind_warns(tmp_path):
    def m(d):
        _manual(d)
        for t in ("qc_results", "batch_records"):
            schema(d, t)["lusmid:verificationRecord"] = {"ref_id": "ref-sop-extract-01"}
    fails(gmp(tmp_path, m), "P2-MAN-01", "expected verification_record (P2-MAN-01)", status="warn")

"""P17: Level 2 provenance checks P1-PRV-01, P1-LIN-01, P1-LIN-02, P1-XFR-01, P1-EXC-01 (spec 4.5, clause 9).
FICTIONAL data only. Each rule of each 4.5 row has a mutated copy that fails with a message naming the rule."""
import csv
import io

import pytest

from helpers_l2 import csv_bytes, make_gmp, make_public, sha
from lusmid.cli import validate

CHECKS = ("P1-PRV-01", "P1-LIN-01", "P1-LIN-02", "P1-XFR-01", "P1-EXC-01")
EXCL_HEADER = ["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at",
               "retained_in", "table"]
ENGINEER = "U-3HX8TA"


def result(b, cid):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    return {c["id"]: c for c in rep["checks"]}[cid]


def msgs(c):
    return [f["message"] for f in c.get("findings", [])]


def fails(b, cid, *needles):
    """The check fails and one finding contains every needle."""
    c = result(b, cid)
    assert c["status"] == "fail", c
    assert any(all(n in m for n in needles) for m in msgs(c)), msgs(c)
    return c


def passes(b, cid):
    c = result(b, cid)
    assert c["status"] == "pass" and not c.get("findings"), c
    return c


def prov(d):
    return d.docs["provenance.json"]


def act(d, i):
    return prov(d)["activities"][i]


def excl(d):
    rows = list(csv.reader(io.StringIO(d.files["exclusions.csv"].decode("utf-8"))))
    return rows[0], rows[1:]


def set_excl(d, rows, header=EXCL_HEADER):
    d.files["exclusions.csv"] = csv_bytes(header, rows)


def add_excl(d, row):
    h, rows = excl(d)
    set_excl(d, rows + [row], h)


def field(d, table, name):
    r = next(r for r in d.desc["resources"] if r["name"] == table)
    return next(f for f in r["schema"]["fields"] if f["name"] == name)


def drop_resource(d, path):
    d.desc["resources"] = [r for r in d.desc["resources"] if r.get("path") != path]


def pub(tmp_path, fn=None, name="p"):
    return make_public(tmp_path / name, mutate=fn) if fn else make_public(tmp_path / name)


def gmp(tmp_path, fn=None, name="g"):
    return make_gmp(tmp_path / name, mutate=fn, release=False) if fn else make_gmp(tmp_path / name)


# ---- good packages ----------------------------------------------------------------------------------------

def test_good_gmp_passes_all_five(tmp_path):
    b = gmp(tmp_path)
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    got = {c["id"]: c for c in rep["checks"]}
    for cid in CHECKS:
        assert got[cid]["status"] == "pass" and not got[cid].get("findings"), got[cid]


def test_good_public_passes_and_lin02_out_of_scope(tmp_path):
    b = pub(tmp_path)
    rep, _ = validate(b.root, quiet=True)
    got = {c["id"]: c for c in rep["checks"]}
    for cid in ("P1-PRV-01", "P1-LIN-01", "P1-XFR-01", "P1-EXC-01"):
        assert got[cid]["status"] == "pass" and not got[cid].get("findings"), got[cid]
    assert got["P1-LIN-02"]["status"] == "not-run" and "not in scope" in got["P1-LIN-02"]["reason"]


# ---- P1-PRV-01 (R9-01) ------------------------------------------------------------------------------------

def test_prv_missing_file(tmp_path):
    def m(d):
        del d.docs["provenance.json"]
        drop_resource(d, "provenance.json")
    fails(pub(tmp_path, m), "P1-PRV-01", "provenance.json not found", "R9-01")


def test_prv_schema_error(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 1).pop("agents")), "P1-PRV-01", "agents", "R9-01")


def test_prv_resource_without_generating_activity(tmp_path):
    def m(d):
        act(d, 1)["generated"][0]["entity"] = "data/elsewhere.csv"
    fails(pub(tmp_path, m), "P1-PRV-01", "data/exports.csv has no generating activity", "R9-01")


def test_prv_codelist_needs_generating_activity(tmp_path):
    def m(d):
        act(d, 0)["generated"] = [g for g in act(d, 0)["generated"] if g["entity"] != "codelists/review_status.csv"]
    fails(gmp(tmp_path, m), "P1-PRV-01", "codelists/review_status.csv has no generating activity", "R9-01")


def test_prv_end_before_start(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 1).__setitem__("ended_at", "2026-12-08T10:04:00+00:00")), "P1-PRV-01",
          "ends", "before it starts", "R9-01")


def test_prv_duplicate_activity_id(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 1).__setitem__("id", "act-retrieve-01")), "P1-PRV-01",
          "more than once", "R9-01")


def test_prv_lineage_reaches_no_source_system(tmp_path):
    def m(d):
        act(d, 0)["used"] = [{"entity": "manual-upload", "identity_map_ref": "ref-pub-log-01"}]
    fails(pub(tmp_path, m), "P1-PRV-01", "reach no source entity with a source_system_id", "R9-01")


def test_prv_gmp_source_needs_validated_state_ref(tmp_path):
    fails(gmp(tmp_path, lambda d: act(d, 0)["used"][0].pop("validated_state_ref")), "P1-PRV-01",
          "src-lims-results", "validated_state_ref", "R9-01")


def test_prv_validated_state_ref_must_be_listed(tmp_path):
    def m(d):
        act(d, 0)["used"][0]["validated_state_ref"] = "ref-val-nowhere"
    fails(pub(tmp_path, m), "P1-PRV-01", "ref-val-nowhere", "R5-13")


# ---- P1-LIN-01 (R9-02, R9-03) -----------------------------------------------------------------------------

def test_lin01_field_without_origin(tmp_path):
    fails(pub(tmp_path, lambda d: field(d, "exports", "row_id").pop("lusmid:origin")), "P1-LIN-01",
          "'row_id'", "R9-02")


def test_lin01_codelist_field_without_origin(tmp_path):
    def m(d):
        r = next(r for r in d.desc["resources"] if r["name"] == "review_status")
        r["schema"]["fields"][1].pop("lusmid:origin")
    fails(gmp(tmp_path, m), "P1-LIN-01", "'label'", "R9-02")


def test_lin01_derived_without_derived_by(tmp_path):
    fails(pub(tmp_path, lambda d: field(d, "exports", "value_eur_million").pop("lusmid:derivedBy")), "P1-LIN-01",
          "untraced derived field", "R9-02")


def test_lin01_derived_by_unknown_activity(tmp_path):
    def m(d):
        field(d, "exports", "value_eur_million")["lusmid:derivedBy"] = "act-nowhere"
    fails(pub(tmp_path, m), "P1-LIN-01", "act-nowhere", "not in provenance.json", "R9-02")


def test_lin01_activity_without_parameters(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 1).pop("parameters")), "P1-LIN-01", "lacks parameters", "R9-02")


def test_lin01_activity_without_code_reference(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 1).__setitem__("code", {"script_id": "derive.py"})), "P1-LIN-01",
          "code reference", "R9-02")


def test_lin01_activity_without_run_time(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 1).pop("run_id")), "P1-LIN-01", "run time", "R9-02")


def test_lin01_derived_activity_not_on_lineage(tmp_path):
    def m(d):
        field(d, "qc_results", "within_limits")["lusmid:derivedBy"] = "act-curate-01"
    fails(gmp(tmp_path, m), "P1-LIN-01", "within_limits", "not on the lineage of data/qc_results.csv", "R9-02")


def test_lin01_data_changed_after_provenance(tmp_path):
    def m(d):
        d.files["data/exports.csv"] = d.files["data/exports.csv"].replace(b"1250.5", b"1250.6")
    fails(pub(tmp_path, m), "P1-LIN-01", "data/exports.csv", "does not reach the descriptor", "R9-03")


def test_lin01_gmp_data_changed_after_provenance(tmp_path):
    def m(d):
        d.files["data/deviations.csv"] = d.files["data/deviations.csv"].replace(b"two labels", b"three labels")
    fails(gmp(tmp_path, m), "P1-LIN-01", "data/deviations.csv", "does not reach the descriptor", "R9-03")


def test_lin01_input_hash_matches_no_output(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 1)["used"][0].__setitem__("sha256", "0" * 64)), "P1-LIN-01",
          "matches no output", "R9-03")


def test_lin01_input_produced_later(tmp_path):
    def m(d):
        act(d, 1)["started_at"], act(d, 1)["ended_at"] = "2026-12-08T10:01:00+00:00", "2026-12-08T10:01:03+00:00"
    fails(pub(tmp_path, m), "P1-LIN-01", "ends after this one starts", "R9-03")


def test_lin01_intermediate_without_hash(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 0).__setitem__("generated", ["raw/exports_raw.csv"])), "P1-LIN-01",
          "carries no sha256", "R9-03")


def test_lin01_input_neither_source_nor_internal(tmp_path):
    fails(pub(tmp_path, lambda d: act(d, 1)["used"].append({"entity": "lookup-table"})), "P1-LIN-01",
          "'lookup-table'", "neither a sha256", "R9-03")


def test_lin01_bare_string_package_path_takes_descriptor_hash(tmp_path):
    passes(pub(tmp_path, lambda d: act(d, 1).__setitem__("generated", ["data/exports.csv"])), "P1-LIN-01")


# ---- P1-LIN-02 (R9-01, gmp_record) ------------------------------------------------------------------------

def test_lin02_bare_commit_hash(tmp_path):
    fails(gmp(tmp_path, lambda d: act(d, 2)["code"].pop("change_control_ref")), "P1-LIN-02",
          "act-derive-01", "bare commit hash", "R9-01")


def test_lin02_script_id_without_pointer(tmp_path):
    def m(d):
        act(d, 1)["code"] = {"script_id": "curate.py", "script_version": "1.4.0"}
    fails(gmp(tmp_path, m), "P1-LIN-02", "act-curate-01", "without a change_control or validation_report", "R9-01")


def test_lin02_pointer_not_listed(tmp_path):
    fails(gmp(tmp_path, lambda d: act(d, 0)["code"].__setitem__("change_control_ref", "ref-cc-missing")),
          "P1-LIN-02", "ref-cc-missing", "not listed", "R9-01")


def test_lin02_pointer_of_wrong_kind(tmp_path):
    fails(gmp(tmp_path, lambda d: act(d, 0)["code"].__setitem__("change_control_ref", "ref-sop-extract-01")),
          "P1-LIN-02", "kind 'sop'", "R9-01")


def test_lin02_validation_report_pointer_accepted(tmp_path):
    def m(d):
        c = act(d, 3)["code"]
        c.pop("change_control_ref")
        c["validation_report_ref"] = "ref-val-lims-01"
    passes(gmp(tmp_path, m), "P1-LIN-02")


# ---- P1-XFR-01 (R9-04) ------------------------------------------------------------------------------------

def test_xfr_no_transfer(tmp_path):
    fails(pub(tmp_path, lambda d: prov(d).pop("transfer")), "P1-XFR-01", "no transfer record", "R9-04")


def test_xfr_missing_field(tmp_path):
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].pop("method")), "P1-XFR-01", "no method", "R9-04")


def test_xfr_package_count_wrong(tmp_path):
    def m(d):
        t = prov(d)["transfer"]
        t["package_count"], t["source_count"] = 7, 8
    fails(pub(tmp_path, m), "P1-XFR-01", "package_count 7 differs from the 6 data rows", "R9-04")


def test_xfr_gmp_package_count_wrong(tmp_path):
    def m(d):
        t = prov(d)["transfer"]
        t["package_count"] += 1
        t["source_count"] += 1
    fails(gmp(tmp_path, m), "P1-XFR-01", "package_count", "differs from the 25 data rows", "R9-04")


def test_xfr_source_count_wrong(tmp_path):
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("source_count", 8)), "P1-XFR-01",
          "source_count 8 != package_count 6 + 1", "R9-04")


def test_xfr_excluded_count_wrong(tmp_path):
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("excluded_count", 2)), "P1-XFR-01",
          "excluded_count 2", "R9-04")


def test_xfr_new_package_exclusion_breaks_reconciliation(tmp_path):
    def m(d):
        add_excl(d, ["EXP-0008", "package", "DUPLICATE_ROW", "Second duplicate", ENGINEER,
                     "2026-12-08T11:05:00+00:00", "sha256:" + d.notes["raw_sha"]])
    fails(pub(tmp_path, m), "P1-XFR-01", "source_count 7 != package_count 6 + 2", "R9-04")


def test_xfr_split_and_analysis_rows_do_not_count(tmp_path):
    def m(d):
        add_excl(d, ["EXP-0001", "split", "HOLD_OUT", "Kept out of the tune split", ENGINEER,
                     "2026-12-08T11:05:00+00:00", "ref-pub-log-01", "exports"])
        add_excl(d, ["EXP-0002", "analysis", "OUTLIER", "Left out of the trend analysis", ENGINEER,
                     "2026-12-08T11:06:00+00:00", "ref-pub-log-01", "exports"])
    b = pub(tmp_path, m)
    passes(b, "P1-XFR-01")
    passes(b, "P1-EXC-01")


def test_xfr_after_checksum_wrong(tmp_path):
    fails(pub(tmp_path, lambda d: prov(d)["transfer"]["control_totals"].__setitem__("after", "a" * 64)),
          "P1-XFR-01", "control_totals.after", "R9-04")


def test_xfr_after_checksum_wrong_when_data_changed(tmp_path):
    def m(d):
        d.files["data/exports.csv"] = d.files["data/exports.csv"].replace(b"830.0", b"830.1")
    fails(pub(tmp_path, m), "P1-XFR-01", "control_totals.after", "R9-04")


def test_xfr_before_not_a_sha256(tmp_path):
    fails(pub(tmp_path, lambda d: prov(d)["transfer"]["control_totals"].__setitem__("before", "n/a")),
          "P1-XFR-01", "control_totals.before", "R9-04")


def test_xfr_row_count_totals(tmp_path):
    ok = {"before": 7, "after": 6, "kind": "row_count"}
    passes(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("control_totals", dict(ok)), "a"), "P1-XFR-01")
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("control_totals", dict(ok, after=5)), "b"),
          "P1-XFR-01", "control_totals.after 5", "R9-04")
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("control_totals", dict(ok, before=9)), "c"),
          "P1-XFR-01", "control_totals.before 9", "R9-04")


def test_xfr_sum_totals(tmp_path):
    ok = {"before": 7210.2, "after": 6397.6, "kind": "sum", "field": "exports.value_eur_thousand"}
    passes(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("control_totals", dict(ok)), "a"), "P1-XFR-01")
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("control_totals", dict(ok, after=6397.7)), "b"),
          "P1-XFR-01", "differs from the sum", "R9-04")
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("control_totals", dict(ok, field="nowhere")), "c"),
          "P1-XFR-01", "<table>.<field>", "R9-04")


def test_xfr_audit_trail_ref_not_listed(tmp_path):
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("audit_trail_ref", "ref-xfer-missing")),
          "P1-XFR-01", "ref-xfer-missing", "R9-04")


def test_xfr_unknown_resource(tmp_path):
    fails(pub(tmp_path, lambda d: prov(d)["transfer"].__setitem__("resources", ["data/missing.csv"])),
          "P1-XFR-01", "data/missing.csv", "R9-04")


# ---- P1-EXC-01 (R9-05) ------------------------------------------------------------------------------------

def test_exc_missing_column(tmp_path):
    def m(d):
        h, rows = excl(d)
        set_excl(d, [r[:-2] + r[-1:] for r in rows], h[:-2] + h[-1:])
    fails(pub(tmp_path, m), "P1-EXC-01", "retained_in", "R9-05")


def test_exc_missing_table_column(tmp_path):
    """Owner decision 4a (9 Dec 2026, H3): exclusions.csv names the table of each record."""
    def m(d):
        h, rows = excl(d)
        set_excl(d, [r[:-1] for r in rows], h[:-1])
    fails(pub(tmp_path, m), "P1-EXC-01", "table", "R9-05")


def test_exc_unknown_table(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][-1] = "no_such_table"
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "'no_such_table' is not the name of a data or file-set-index table",
          "owner decision 4a")


def test_exc_presence_is_checked_within_the_named_table(tmp_path):
    """TS-000007 is in process_timeseries; an analysis exclusion naming another table does not find it there."""
    def m(d):
        h, rows = excl(d)
        rows.append(["TS-000007", "analysis", "OUTLIER", "Excluded from the model fit (fictional)", ENGINEER,
                     "2026-12-08T09:25:00+00:00", rows[0][6], "qc_results"])
        set_excl(d, rows, h)
    fails(gmp(tmp_path, m), "P1-EXC-01", "'TS-000007' has scope analysis but is not a record in the package",
          "table 'qc_results'")


def test_exc_incomplete_row(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][3] = ""
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "incomplete", "justification", "R9-05")


def test_exc_scope_missing(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][1] = ""
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "exclusion_scope", "R9-05")


def test_exc_scope_invalid(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][1] = "train"
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "'train'", "R9-05")


def test_exc_decided_at_without_offset(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][5] = "2026-12-08 11:00"
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "decided_at", "R9-05")


def test_exc_decided_by_system_agent(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][4] = "svc-collector-01"
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "system agent", "R9-05")


def test_exc_gmp_decided_by_not_an_individual_id(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][4] = "data_engineer"
        set_excl(d, rows, h)
    fails(gmp(tmp_path, m), "P1-EXC-01", "actor_id_pattern", "R9-05")


def test_exc_retained_in_neither_pointer_nor_hash(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][6] = "the archive"
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "neither a ref_id", "R9-05")


def test_exc_retained_in_bad_hash(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][6] = "sha256:1234"
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "64 hex", "R9-05")


def test_exc_retained_hash_not_in_provenance(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][6] = "sha256:" + "b" * 64
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "does not resolve in a retained raw set", "R9-05")


def test_exc_retained_hash_is_a_package_resource(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][6] = "sha256:" + sha(d.files["data/exports.csv"])
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "a resource of the package", "R9-05")


def test_exc_retained_in_pointer_resolves_only_by_hash_list(tmp_path):
    # P28F-7: a pointer names a raw set outside the package; only the hash list can resolve the record
    def m(d):
        h, rows = excl(d)
        rows[0][6] = "ref-pub-log-01"
        set_excl(d, rows, h)
    fails(pub(tmp_path, m, "a"), "P1-EXC-01", "'EXP-0007' is not in the hash list", "ref-pub-log-01", "R9-05")

    def listed(d):
        m(d)
        d.files["evidence/retained_records.csv"] += f"ref-pub-log-01,EXP-0007,{'a' * 64}\r\n".encode()
    passes(pub(tmp_path, listed, "b"), "P1-EXC-01")


def test_exc_gmp_retained_in_unknown_pointer(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][6] = "ref-raw-archive-99"
        set_excl(d, rows, h)
    fails(gmp(tmp_path, m), "P1-EXC-01", "ref-raw-archive-99", "R9-05")


def _with_raw_file(d, record_id):
    """Ship the retained raw set in the folder (unlisted) so that the record resolves by ID."""
    rows = list(csv.reader(io.StringIO(d.files["data/exports.csv"].decode("utf-8"))))
    raw = [r[:4] for r in rows]
    raw.insert(7, ["EXP-0007", "2026-03", "XB", "812.6"])
    b = csv_bytes(raw[0], raw[1:])
    assert sha(b) == d.notes["raw_sha"]
    d.files["raw/exports_raw.csv"] = b
    h, ex = excl(d)
    ex[0][0] = record_id
    set_excl(d, ex, h)


def test_exc_package_row_resolves_by_id_in_shipped_raw_set(tmp_path):
    passes(pub(tmp_path, lambda d: _with_raw_file(d, "EXP-0007"), "a"), "P1-EXC-01")
    fails(pub(tmp_path, lambda d: _with_raw_file(d, "EXP-0077"), "b"), "P1-EXC-01",
          "'EXP-0077' is not in the retained raw set", "R9-05")


def test_exc_package_row_still_in_package(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][0] = "EXP-0006"
        set_excl(d, rows, h)
    fails(pub(tmp_path, m), "P1-EXC-01", "'EXP-0006' has scope package but is still in the package", "R9-05")


def test_exc_gmp_package_row_still_in_package(tmp_path):
    def m(d):
        h, rows = excl(d)
        rows[0][0] = "TS-000007"
        set_excl(d, rows, h)
    fails(gmp(tmp_path, m), "P1-EXC-01", "'TS-000007'", "still in the package", "R9-05")


def test_exc_package_row_twice(tmp_path):
    def m(d):
        h, rows = excl(d)
        set_excl(d, rows + [list(rows[0])], h)
    fails(pub(tmp_path, m), "P1-EXC-01", "more than once", "R9-05")


@pytest.mark.parametrize("scope", ["split", "analysis"])
def test_exc_split_or_analysis_row_needs_record_in_package(tmp_path, scope):
    def m(d):
        add_excl(d, ["EXP-0099", scope, "HOLD_OUT", "Not used", ENGINEER, "2026-12-08T11:05:00+00:00",
                     "ref-pub-log-01", "exports"])
    fails(pub(tmp_path, m), "P1-EXC-01", "'EXP-0099'", f"scope {scope}", "not a record in the package", "R9-05")


def test_exc_gmp_split_row_present_record(tmp_path):
    def m(d):
        add_excl(d, ["QCR-0099", "analysis", "INVALIDATED", "Invalidated result kept but left out of the trend",
                     ENGINEER, "2026-12-08T11:05:00+00:00", "ref-inv-01", "qc_results"])
    passes(gmp(tmp_path, m), "P1-EXC-01")


def test_exc_file_missing_but_transfer_shows_exclusions(tmp_path):
    def m(d):
        del d.files["exclusions.csv"]
        drop_resource(d, "exclusions.csv")
    fails(pub(tmp_path, m), "P1-EXC-01", "exclusions.csv not found", "1 excluded", "R9-05")


def test_exc_nothing_excluded_nothing_to_check(tmp_path):
    def m(d):
        del d.files["exclusions.csv"]
        drop_resource(d, "exclusions.csv")
        t = prov(d)["transfer"]
        t["source_count"], t["excluded_count"] = 6, 0
    b = pub(tmp_path, m)
    c = passes(b, "P1-EXC-01")
    assert "nothing to check" in c.get("reason", "")
    passes(b, "P1-XFR-01")

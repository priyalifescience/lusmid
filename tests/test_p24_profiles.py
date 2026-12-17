"""P24: use-case profile checks P4-QC-01, P4-QC-02 (qc-results, R6-20 to R6-22) and P4-BAT-01 (batch-process,
R6-23, R6-24). FICTIONAL data only."""
import csv
import io

import pytest

from helpers_l2 import csv_bytes, make_gmp, make_public
from lusmid.checks.l2_profiles import BATCH_FIELDS, QC_FIELDS, TS_FIELDS
from lusmid.cli import validate


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def run(b, cid):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    return by_id(rep)[cid]


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def assert_fails(c, rule, *words):
    assert c["status"] == "fail", c
    m = msgs(c)
    assert rule in m, m
    for w in words:
        assert w in m, m


def gmp_with(tmp_path, m):
    return make_gmp(tmp_path / "g", mutate=m, release=False)


def schema(d, name):
    return next(r for r in d.desc["resources"] if r["name"] == name)["schema"]


def field(d, name, col):
    return next(f for f in schema(d, name)["fields"] if f["name"] == col)


def edit_csv(d, rel, fn):
    rows = list(csv.reader(io.StringIO(d.files[rel].decode("utf-8"))))
    header, body = rows[0], rows[1:]
    fn(header, body)
    d.files[rel] = csv_bytes(header, body)


def set_cell(d, rel, match_col, match_val, col, val):
    def fn(h, rows):
        for r in rows:
            if r[h.index(match_col)] == match_val:
                r[h.index(col)] = val
    edit_csv(d, rel, fn)


def rename_field(d, table, old, new):
    """Rename a column in the schema and the CSV file (and any profileMap / alcoaMap entry naming it)."""
    s = schema(d, table)
    field(d, table, old)["name"] = new
    for key in ("lusmid:profileMap", "lusmid:alcoaMap"):
        for k, v in list((s.get(key) or {}).items()):
            if v == old:
                s[key][k] = new
    if s.get("primaryKey") == [old]:
        s["primaryKey"] = [new]
    path = next(r for r in d.desc["resources"] if r["name"] == table)["path"]
    edit_csv(d, path, lambda h, rows: h.__setitem__(h.index(old), new))


def drop_profile_field(d, table, pf):
    """Make profile field `pf` neither present nor mapped."""
    s = schema(d, table)
    pm = s.get("lusmid:profileMap") or {}
    if pf in pm:
        del pm[pf]
        return
    rename_field(d, table, pf, pf + "_unmapped")
    if pf == "analyst":  # the ALCOA+ actor role is the other source of the analyst (STAGE2_DESIGN 5)
        s["lusmid:alcoaMap"]["actor"] = {"constant": "S-LIMS01", "actor_kind": "system"}


@pytest.fixture
def gmp(tmp_path):
    return make_gmp(tmp_path / "gmp")


# ---- good packages ---------------------------------------------------------------------------------------

def test_good_gmp_passes_p24_checks(gmp):
    rep, _ = validate(gmp.root, quiet=True, qms_index=gmp.qms_index)
    for cid in ("P4-QC-01", "P4-QC-02", "P4-BAT-01"):
        c = by_id(rep)[cid]
        assert c["status"] == "pass" and not c.get("findings"), c


def test_public_package_is_out_of_scope(tmp_path):
    rep, _ = validate(make_public(tmp_path / "p").root, quiet=True)
    for cid in ("P4-QC-01", "P4-QC-02", "P4-BAT-01"):
        c = by_id(rep)[cid]
        assert c["status"] == "not-run" and "public_reference" in c["reason"]


def test_profiles_scoped_by_declared_profile(tmp_path):
    def m(d):
        d.desc["lusmid"]["profiles"] = ["lusmid:gmp-record/0.1"]
    rep, _ = validate(gmp_with(tmp_path, m).root, quiet=True)
    for cid in ("P4-QC-01", "P4-QC-02", "P4-BAT-01"):
        c = by_id(rep)[cid]
        assert c["status"] == "not-run" and "profile" in c["reason"], c


# ---- P4-QC-01 (R6-21) ------------------------------------------------------------------------------------

QC = "data/qc_results.csv"


def test_qc01_invalidated_without_investigation_pointer(tmp_path):
    b = gmp_with(tmp_path, lambda d: set_cell(d, QC, "result_id", "QCR-0099", "investigation_ref", ""))
    assert_fails(run(b, "P4-QC-01"), "R6-21", "row 5")


def test_qc01_investigation_pointer_not_listed(tmp_path):
    b = gmp_with(tmp_path, lambda d: set_cell(d, QC, "result_id", "QCR-0099", "investigation_ref", "ref-inv-77"))
    assert_fails(run(b, "P4-QC-01"), "R6-21", "ref-inv-77")


def test_qc01_invalidated_result_removed_from_package(tmp_path):
    def m(d):
        edit_csv(d, "exclusions.csv", lambda h, rows: rows.append(
            ["QCR-0098", "package", "INVALIDATED_RESULT", "Assay result invalidated after laboratory investigation",
             "U-3HX8TA", "2026-12-08T09:25:00+00:00", "sha256:" + "a" * 64]))
    assert_fails(run(gmp_with(tmp_path, m), "P4-QC-01"), "R6-21", "QCR-0098")


def test_qc01_invalidated_kept_for_analysis_only_passes(tmp_path):
    def m(d):  # scope analysis: the record stays in the package
        edit_csv(d, "exclusions.csv", lambda h, rows: rows.append(
            ["QCR-0099", "analysis", "INVALIDATED_RESULT", "Invalidated result left out of trend analysis",
             "U-3HX8TA", "2026-12-08T09:25:00+00:00", ""]))
    c = run(gmp_with(tmp_path, m), "P4-QC-01")
    assert c["status"] == "pass", c


def test_qc01_status_not_identifiable(tmp_path):
    def m(d):
        schema(d, "qc_results")["lusmid:profileMap"]["result_status"] = "status_x"
    assert_fails(run(gmp_with(tmp_path, m), "P4-QC-01"), "R6-21", "result_status")


def test_qc_without_profile_table(tmp_path):
    b = gmp_with(tmp_path, lambda d: schema(d, "qc_results").pop("lusmid:profileTable"))
    c = run(b, "P4-QC-01")
    assert c["status"] == "pass" and "nothing to check" in c["reason"]
    assert_fails(run(b, "P4-QC-02"), "R6-20", "qc_results")


# ---- P4-QC-02 (R6-20, R6-22) -----------------------------------------------------------------------------

@pytest.mark.parametrize("pf", QC_FIELDS)
def test_qc02_each_r6_20_field_required(tmp_path, pf):
    c = run(gmp_with(tmp_path, lambda d: drop_profile_field(d, "qc_results", pf)), "P4-QC-02")
    assert_fails(c, "R6-20", f"maps {pf} ")


def test_qc02_analyst_from_alcoa_actor(tmp_path):
    def m(d):
        rename_field(d, "qc_results", "analyst", "analyst_pid")  # alcoaMap actor follows the rename
    c = run(gmp_with(tmp_path, m), "P4-QC-02")
    assert c["status"] == "pass", c


def test_qc02_constant_mapping_counts(tmp_path):
    def m(d):
        drop_profile_field(d, "qc_results", "unit")
        schema(d, "qc_results")["lusmid:profileMap"]["unit"] = {"constant": "%"}
    assert run(gmp_with(tmp_path, m), "P4-QC-02")["status"] == "pass"


def test_qc02_map_to_missing_column(tmp_path):
    def m(d):
        schema(d, "qc_results")["lusmid:profileMap"]["result"] = "result_val"
    assert_fails(run(gmp_with(tmp_path, m), "P4-QC-02"), "R6-20", "result_val")


def test_qc02_result_status_value(tmp_path):
    b = gmp_with(tmp_path, lambda d: set_cell(d, QC, "result_id", "QCR-0001", "result_status", "void"))
    assert_fails(run(b, "P4-QC-02"), "R6-20", "void")


def test_qc02_under_investigation_needs_investigation_ref(tmp_path):
    b = gmp_with(tmp_path, lambda d: set_cell(d, QC, "result_id", "QCR-0001", "result_status",
                                              "under_investigation"))
    assert_fails(run(b, "P4-QC-02"), "R6-20", "investigation_ref")


def test_qc02_processing_method_version_per_result_warns(tmp_path):
    b = gmp_with(tmp_path, lambda d: set_cell(d, QC, "result_id", "QCR-0002", "processing_method_version", ""))
    c = run(b, "P4-QC-02")
    assert c["status"] == "warn" and "R6-22" in msgs(c), c


# ---- P4-BAT-01 (R6-23, R6-24) ----------------------------------------------------------------------------

BR = "data/batch_records.csv"


@pytest.mark.parametrize("pf", BATCH_FIELDS)
def test_bat01_each_batch_field_required(tmp_path, pf):
    c = run(gmp_with(tmp_path, lambda d: drop_profile_field(d, "batch_records", pf)), "P4-BAT-01")
    assert_fails(c, "R6-23", f"maps {pf} ")


def test_bat01_no_batch_table(tmp_path):
    b = gmp_with(tmp_path, lambda d: schema(d, "batch_records").pop("lusmid:profileTable"))
    assert_fails(run(b, "P4-BAT-01"), "R6-23", "batch")


def test_bat01_phase_times_need_offset(tmp_path):
    b = gmp_with(tmp_path, lambda d: set_cell(d, BR, "record_id", "BR-0001", "phase_end", "2026-11-02T10:30:00"))
    assert_fails(run(b, "P4-BAT-01"), "R6-23", "phase_end")


@pytest.mark.parametrize("pf", TS_FIELDS)
def test_bat01_time_series_long_form(tmp_path, pf):
    c = run(gmp_with(tmp_path, lambda d: drop_profile_field(d, "process_timeseries", pf)), "P4-BAT-01")
    assert_fails(c, "R6-24", f"maps {pf}")


def test_bat01_timestamp_needs_offset(tmp_path):
    b = gmp_with(tmp_path, lambda d: set_cell(d, "data/process_timeseries.csv", "point_id", "TS-000001", "ts",
                                              "2026-11-02T11:00:00"))
    assert_fails(run(b, "P4-BAT-01"), "R6-24", "timestamp")


def ts_decl(d):
    return schema(d, "process_timeseries")["lusmid:timeSeries"]


@pytest.mark.parametrize("key", ["sampling_interval", "interpolation", "time_zone", "historian_id"])
def test_bat01_time_series_declarations(tmp_path, key):
    assert_fails(run(gmp_with(tmp_path, lambda d: ts_decl(d).pop(key)), "P4-BAT-01"), "R6-24", key)


def test_bat01_compression_or_deadband(tmp_path):
    def neither(d):
        ts_decl(d).pop("deadband")
        ts_decl(d)["compression"] = ""
    assert_fails(run(gmp_with(tmp_path, neither), "P4-BAT-01"), "R6-24", "deadband")
    tmp2 = tmp_path / "x"
    tmp2.mkdir()

    def deadband_only(d):
        ts_decl(d)["compression"] = ""
    assert run(gmp_with(tmp2, deadband_only), "P4-BAT-01")["status"] == "pass"


def test_bat01_no_time_series_declaration(tmp_path):
    b = gmp_with(tmp_path, lambda d: schema(d, "process_timeseries").pop("lusmid:timeSeries"))
    assert_fails(run(b, "P4-BAT-01"), "R6-24", "lusmid:timeSeries")


def test_bat01_retrieval_mode_required(tmp_path):
    b = gmp_with(tmp_path, lambda d: schema(d, "process_timeseries").pop("lusmid:retrievalMode"))
    assert_fails(run(b, "P4-BAT-01"), "R6-24", "lusmid:retrievalMode")


def test_bat01_only_recorded_values_are_raw(tmp_path):
    b = gmp_with(tmp_path, lambda d: schema(d, "process_timeseries").__setitem__("lusmid:retrievalMode",
                                                                                  "interpolated"))
    assert_fails(run(b, "P4-BAT-01"), "R6-24", "raw")


def _interpolated(activity):
    def m(d):
        schema(d, "process_timeseries")["lusmid:retrievalMode"] = "aggregated:avg:PT5M"
        f = field(d, "process_timeseries", "value")
        f["lusmid:origin"], f["lusmid:derivedBy"] = "derived", activity
    return m


def test_bat01_derived_retrieval_with_activity_passes(tmp_path):
    assert run(gmp_with(tmp_path, _interpolated("act-curate-01")), "P4-BAT-01")["status"] == "pass"


def test_bat01_derived_retrieval_needs_activity(tmp_path):
    assert_fails(run(gmp_with(tmp_path, _interpolated("act-retrieve-99")), "P4-BAT-01"), "R6-24", "act-retrieve-99")


def test_bat01_retrieval_activity_needs_parameters(tmp_path):
    def m(d):
        _interpolated("act-curate-01")(d)
        d.docs["provenance.json"]["activities"][1]["parameters"] = {}
    assert_fails(run(gmp_with(tmp_path, m), "P4-BAT-01"), "R6-24", "parameters")


def test_bat01_mixed_modes_need_value_kind(tmp_path):
    def m(d):
        field(d, "process_timeseries", "value")["lusmid:retrievalMode"] = "interpolated"
    c = run(gmp_with(tmp_path, m), "P4-BAT-01")
    assert_fails(c, "R6-24", "value_kind")


def _value_kind(values):
    def m(d):
        s = schema(d, "process_timeseries")
        s["fields"].insert(5, {"name": "value_kind", "type": "string", "description": "Retrieval mode of the value",
                               "lusmid:origin": "raw"})

        def fn(h, rows):
            h.insert(5, "value_kind")
            for i, r in enumerate(rows):
                r.insert(5, values(i))
        edit_csv(d, "data/process_timeseries.csv", fn)
    return m


def test_bat01_value_kind_all_recorded_passes(tmp_path):
    assert run(gmp_with(tmp_path, _value_kind(lambda i: "recorded")), "P4-BAT-01")["status"] == "pass"


def test_bat01_value_kind_values_are_modes(tmp_path):
    c = run(gmp_with(tmp_path, _value_kind(lambda i: "interp" if i == 3 else "recorded")), "P4-BAT-01")
    assert_fails(c, "R6-24", "value_kind")


def test_bat01_value_kind_mixed_with_raw_origin_fails(tmp_path):
    c = run(gmp_with(tmp_path, _value_kind(lambda i: "interpolated" if i == 3 else "recorded")), "P4-BAT-01")
    assert_fails(c, "R6-24", "raw")

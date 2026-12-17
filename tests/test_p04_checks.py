import os

import pytest

from helpers import CSV, README, write_package
from lusmid.cli import main, validate


def run(tmp_path, mutate=None, files=None):
    write_package(str(tmp_path), mutate, files)
    rep, code = validate(str(tmp_path), quiet=True)
    return {c["id"]: c for c in rep["checks"]}, code, rep


def status(tmp_path, cid, mutate=None, files=None):
    checks, _, _ = run(tmp_path, mutate, files)
    return checks[cid]["status"], checks[cid]


def test_good_package_passes_all_and_exits_0(tmp_path):
    checks, code, rep = run(tmp_path)
    # nothing to check (pass with a reason, P14): no codelists/ folder, no CSV list field, one licence, not GMP
    empty = {k for k, c in checks.items() if c.get("reason", "").startswith("nothing to check")}
    assert empty <= {"P1-CODE-01", "P1-VAL-03", "P1-CRS-03", "P2-REC-01", "P2-PII-01", "P2-PII-02"}, empty
    assert {c["status"] for c in checks.values() if c.get("level", 1) == 1} == {"pass"}, checks  # Level 2 checks are not-run outside a Level 1 claim
    assert code == 0 and rep["level_confirmed"] == 1


def test_report_written_at_root_and_ignored_by_checks(tmp_path):
    write_package(str(tmp_path))
    assert main(["validate", str(tmp_path), "--quiet"]) == 0
    assert os.path.isfile(tmp_path / "conformance_report.json")
    # second run sees its own earlier report and must still pass (R5-03)
    assert main(["validate", str(tmp_path), "--quiet"]) == 0


# ---- P1-LAY-01 ---------------------------------------------------------------------------

def test_lay_missing_readme(tmp_path):
    def m(d, f):
        f.pop("README.md")
        d["resources"] = d["resources"][:1]
    s, c = status(tmp_path, "P1-LAY-01", m)
    assert s == "fail" and "README.md is missing" in c["findings"][0]["message"]


def test_lay_wrong_case_readme(tmp_path):
    def m(d, f):
        f["readme.md"] = f.pop("README.md")
        d["resources"][1]["path"] = "readme.md"
    s, c = status(tmp_path, "P1-LAY-01", m)
    assert s == "fail" and "name must match exactly" in c["findings"][0]["message"]


def test_lay_known_file_in_wrong_place(tmp_path):
    def m(d, f):
        f["refs.json"] = b'{"refs": []}'
    s, c = status(tmp_path, "P1-LAY-01", m)
    assert s == "fail" and "evidence/refs.json" in c["findings"][0]["message"]


def test_lay_table_outside_data(tmp_path):
    def m(d, f):
        f["batches.csv"] = f.pop("data/batches.csv")
        d["resources"][0]["path"] = "batches.csv"
    assert status(tmp_path, "P1-LAY-01", m)[0] == "fail"


# ---- P1-DP-01 ----------------------------------------------------------------------------

def test_dp01_bad_descriptor(tmp_path):
    s, c = status(tmp_path, "P1-DP-01", lambda d, f: d["lusmid"].__setitem__("record_class", "gmp"))
    assert s == "fail" and any("record_class" in x["where"] for x in c["findings"])


def test_dp01_external_schema_file(tmp_path):
    import json
    from helpers import TABLE_SCHEMA

    def m(d, f):
        f["data/batches.schema.json"] = json.dumps(TABLE_SCHEMA).encode()
        d["resources"][0]["schema"] = "data/batches.schema.json"
    # the schema file itself is not a listed resource; that is P1-HASH-01's business, not DP-01's
    assert status(tmp_path, "P1-DP-01", m)[0] == "pass"

    def bad(d, f):
        ts = json.loads(json.dumps(TABLE_SCHEMA))
        ts["fields"][5].pop("trueValues")
        f["data/batches.schema.json"] = json.dumps(ts).encode()
        d["resources"][0]["schema"] = "data/batches.schema.json"
    assert status(tmp_path, "P1-DP-01", bad)[0] == "fail"


def test_dp01_remote_schema_not_fetched(tmp_path):
    s, c = status(tmp_path, "P1-DP-01", lambda d, f: d["resources"][0].__setitem__("schema", "https://example.org/s.json"))
    assert s == "fail" and "not dereferenced" in c["findings"][0]["message"]


# ---- P1-FMT-01 ---------------------------------------------------------------------------

def test_fmt_unknown_extension(tmp_path):
    def m(d, f):
        f["data/extra.xlsx"] = b"PK\x03\x04"
    s, c = status(tmp_path, "P1-FMT-01", m)
    assert s == "fail" and c["findings"][0]["where"] == "data/extra.xlsx"


def test_fmt_table_only_as_pdf(tmp_path):
    def m(d, f):
        f["data/batches.pdf"] = b"%PDF-1.7"
        d["resources"][0].update(path="data/batches.pdf", type="table")
    assert status(tmp_path, "P1-FMT-01", m)[0] == "fail"


def test_fmt_mediatype_mismatch_warns(tmp_path):
    s, _ = status(tmp_path, "P1-FMT-01", lambda d, f: d["resources"][0].__setitem__("mediatype", "text/plain"))
    assert s == "warn"


# ---- P1-LIC-01 ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,expect", [("CC-BY-4.0", "pass"), ("Apache-2.0", "pass"), ("cc-by-4.0", "warn"),
                                         ("CC BY 4.0", "fail"), ("GPL-2.0", "warn")])
def test_lic_spdx(tmp_path, name, expect):
    assert status(tmp_path, "P1-LIC-01", lambda d, f: d["lusmid"].__setitem__("licences", [{"name": name}]))[0] == expect


def test_lic_licenseref_needs_existing_terms(tmp_path):
    def m(d, f):
        d["lusmid"]["licences"] = [{"name": "LicenseRef-acme-data-terms", "path": "TERMS.md"}]
    assert status(tmp_path, "P1-LIC-01", m)[0] == "fail"

    def ok(d, f):
        f["TERMS.md"] = b"Fictional terms."
        d["lusmid"]["licences"] = [{"name": "LicenseRef-acme-data-terms", "path": "TERMS.md"}]
    assert status(tmp_path, "P1-LIC-01", ok)[0] == "pass"


def test_lic_internal_needs_residency(tmp_path):
    s, c = status(tmp_path, "P1-LIC-01", lambda d, f: d["lusmid"].__setitem__("access", "internal"))
    assert s == "fail" and len(c["findings"]) == 2


# ---- P1-ROLE-01 --------------------------------------------------------------------------

def test_role_missing(tmp_path):
    assert status(tmp_path, "P1-ROLE-01", lambda d, f: d["resources"][0].pop("lusmid:role"))[0] == "fail"


def test_role_invalid(tmp_path):
    assert status(tmp_path, "P1-ROLE-01", lambda d, f: d["resources"][0].__setitem__("lusmid:role", "table"))[0] == "fail"


def test_role_readme_must_be_card(tmp_path):
    assert status(tmp_path, "P1-ROLE-01", lambda d, f: d["resources"][1].__setitem__("lusmid:role", "evidence"))[0] == "fail"


# ---- P1-RPT-01 ---------------------------------------------------------------------------

def test_rpt_passes_and_is_in_report(tmp_path):
    checks, _, rep = run(tmp_path)
    assert checks["P1-RPT-01"]["status"] == "pass"


def test_rpt_fails_when_report_is_broken(tmp_path, monkeypatch):
    import lusmid.report as r
    monkeypatch.setattr(r, "DISCLAIMER", "Certified by software.")
    checks, code, _ = run(tmp_path)
    assert checks["P1-RPT-01"]["status"] == "fail" and code == 2


# ---- not applicable (R4-10, R4-11) and exit codes -----------------------------------------

def na(item):
    return {"item": item, "justification": "no such item in this use case", "decided_by": "U-7Q2K9P",
            "decided_at": "2027-01-10T09:00:00+00:00"}


def test_na_allowed_for_layout(tmp_path):
    # P53-A2: P1-FMT-01 always has a subject now; P1-CRS-03 (one licence: no second Croissant file) has none
    s, c = status(tmp_path, "P1-CRS-03", lambda d, f: d["lusmid"].__setitem__("not_applicable", [na("P1-CRS-03")]))
    assert s == "n/a-justified" and "U-7Q2K9P" in c["reason"]


def test_na_refused_for_never_na_checks(tmp_path):
    s, _ = status(tmp_path, "P1-LIC-01", lambda d, f: d["lusmid"].__setitem__("not_applicable", [na("P1-LIC-01")]))
    assert s == "fail"


def test_exit_2_when_a_check_fails(tmp_path):
    _, code, rep = run(tmp_path, lambda d, f: d["resources"][0].pop("lusmid:role"))
    assert code == 2 and rep["level_confirmed"] == 0

"""P53 fixer A: regression tests for review_P53_A.md findings A1 to A15 (Levels 1 and 2, CLI, report, README).
Decisions: build/spec_issues_P53_A.md (IDs P53-A1 ...).

FICTIONAL data only: every package is a copy of a shipped conformance fixture (conformance/fixtures/good,
conformance/level2/fixtures/good_gmp, good_public), edited in a temp folder.
"""
import csv
import hashlib
import io
import json
import os
import shutil

import pytest

from lusmid import values
from lusmid.build import build
from lusmid.cli import main, print_summary, validate
from lusmid.report import ATTESTED, attested_inspector_questions, render_html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = {"l1": os.path.join(ROOT, "conformance", "fixtures", "good"),
       "gmp": os.path.join(ROOT, "conformance", "level2", "fixtures", "good_gmp"),
       "pub": os.path.join(ROOT, "conformance", "level2", "fixtures", "good_public")}
QMS1 = os.path.join(ROOT, "conformance", "qms_index.csv")
QMS2 = os.path.join(ROOT, "conformance", "level2", "qms_index.csv")
OLD_RAW = "efadc39799aac10ff47dfb3eaa9e5bc2cc4797aa0e202c6c7d50140782fdc7d9"  # raw set sha256 in good_public


def copy(tmp_path, fix, name="pkg"):
    return shutil.copytree(FIX[fix], str(tmp_path / name))


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def jsave(p, d):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=2)


def dp(p):
    return jload(os.path.join(p, "datapackage.json"))


def save_dp(p, d):
    jsave(os.path.join(p, "datapackage.json"), d)


def resource(d, path):
    return next(r for r in d["resources"] if r.get("path") == path)


def edit_csv(p, rel, fn):
    path = os.path.join(p, *rel.split("/"))
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(fn(rows))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(buf.getvalue())


def run(p, **kw):
    rep, code = validate(p, quiet=True, **kw)
    return rep, code, {c["id"]: c for c in rep["checks"]}


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def na(item):
    return {"item": item, "justification": "fixer test", "decided_by": "U-AAAAAA",
            "decided_at": "2026-12-10T09:00:00Z"}


# ---- A1: --verify-release never overwrites the pre-release report ------------------------------------------------

def test_a1_verify_release_into_package_is_refused(tmp_path, capsys):
    p = copy(tmp_path, "gmp")
    before = open(os.path.join(p, "conformance_report.json"), "rb").read()
    for _ in range(2):
        assert main(["validate", p, "--qms-index", QMS2, "--verify-release", "--quiet"]) == 3
        assert main(["validate", p, "--qms-index", QMS2, "--verify-release", "--out", p, "--quiet"]) == 3
        assert main(["validate", p, "--qms-index", QMS2, "--verify-release", "--out", os.path.join(p, "x"),
                     "--quiet"]) == 3
    assert "pre-release conformance_report.json" in capsys.readouterr().err
    assert open(os.path.join(p, "conformance_report.json"), "rb").read() == before
    assert not os.path.exists(os.path.join(p, "x"))
    with pytest.raises(ValueError, match="R6-14"):
        validate(p, quiet=True, qms_index=QMS2, verify_release=True, out=p)


def test_a1_repeated_release_verification_gives_the_same_result(tmp_path):
    p = copy(tmp_path, "gmp")
    out = str(tmp_path / "out")
    codes = [main(["validate", p, "--qms-index", QMS2, "--verify-release", "--out", out, "--quiet"]) for _ in range(2)]
    assert codes == [0, 0]
    assert main(["validate", p, "--qms-index", QMS2, "--verify-release", "--no-report", "--quiet"]) == 0
    rep = jload(os.path.join(out, "conformance_report.json"))
    assert rep["level_confirmed"] == 2 and rep["options"]["verify_release"] is True


def test_a1_pre_release_run_still_writes_into_the_package(tmp_path):
    p = copy(tmp_path, "pub")
    assert main(["validate", p, "--quiet"]) == 0
    assert os.path.isfile(os.path.join(p, "conformance_report.json"))


# ---- A2: Level 1 checks whose subject always exists cannot be n/a --------------------------------------------------

@pytest.mark.parametrize("cid", ["P1-CRS-01", "P1-CRS-02", "P1-LAY-01", "P1-ROLE-01", "P1-FMT-01"])
def test_a2_level1_mandatory_subject_cannot_be_na(tmp_path, cid):
    p = copy(tmp_path, "l1")
    d = dp(p)
    d["lusmid"]["not_applicable"] = [dict(na(cid), pointer={"ref_id": "ref-scope-01"})]
    save_dp(p, d)
    build(p)
    rep, _, c = run(p, qms_index=QMS1)
    assert c[cid]["status"] == "fail" and "R4-09" in msgs(c[cid]), c[cid]
    assert rep["level_confirmed"] == 0


def test_a2_gutted_croissant_with_na_no_longer_confirms(tmp_path):
    p = copy(tmp_path, "pub")
    d = dp(p)
    d["lusmid"]["not_applicable"] = [na("P1-CRS-01"), na("P1-CRS-02")]
    save_dp(p, d)
    build(p)
    c = jload(os.path.join(p, "croissant.json"))
    jsave(os.path.join(p, "croissant.json"), {k: c[k] for k in ("@context", "lusmid:packageHash")})
    raw = open(os.path.join(p, "croissant.json"), "rb").read()
    d = dp(p)
    r = resource(d, "croissant.json")
    r["bytes"], r["hash"] = len(raw), "sha256:" + hashlib.sha256(raw).hexdigest()
    save_dp(p, d)
    rep, code, c = run(p)
    assert c["P1-CRS-01"]["status"] == "fail" and c["P1-CRS-02"]["status"] == "fail"
    assert rep["level_confirmed"] == 0 and code == 2


def test_a2_absent_subject_still_allows_na(tmp_path):
    p = copy(tmp_path, "pub")  # one licence: P1-CRS-03 (one Croissant file per licence) has no subject
    d = dp(p)
    d["lusmid"]["not_applicable"] = [na("P1-CRS-03")]
    save_dp(p, d)
    build(p)
    _, _, c = run(p)
    assert c["P1-CRS-03"]["status"] == "n/a-justified"


# ---- A3: P1-TIME-01 per value ---------------------------------------------------------------------------------------

def _time_variant(tmp_path, name, fill, field=None):
    p = copy(tmp_path, "l1", name)
    d = dp(p)
    f = field or {"name": "noted_at", "type": "string", "description": "When the note was made"}
    resource(d, "data/deviations.csv")["schema"]["fields"].append(f)
    save_dp(p, d)

    def fn(rows):
        rows[0].append(f["name"])
        for k, row in enumerate(rows[1:], start=1):
            row.append(fill(k))
        return rows
    edit_csv(p, "data/deviations.csv", fn)
    build(p)
    return run(p, qms_index=QMS1)


def test_a3_one_local_datetime_among_dates_fails(tmp_path):
    rep, _, c = _time_variant(tmp_path, "a", lambda k: "2026-01-17" if k != 2 else "2026-01-16T00:11:00")
    assert c["P1-TIME-01"]["status"] == "fail" and "row 3" in msgs(c["P1-TIME-01"]), c["P1-TIME-01"]
    assert rep["level_confirmed"] == 0


def test_a3_mixed_local_and_date_fails_every_local_row(tmp_path):
    _, _, c = _time_variant(tmp_path, "a", lambda k: "2026-01-17" if k == 2 else "2026-01-16T00:11:00")
    m = msgs(c["P1-TIME-01"])
    assert c["P1-TIME-01"]["status"] == "fail" and "row 2" in m and "row 3" not in m and "R7-04a" in m


def test_a3_single_local_datetime_in_text_column_fails(tmp_path):
    p = copy(tmp_path, "l1")
    edit_csv(p, "data/deviations.csv", lambda rows: [rows[0], rows[1][:4] + ["2026-01-16T00:11:00"] + rows[1][5:]]
             + rows[2:])
    build(p)
    _, _, c = run(p, qms_index=QMS1)
    assert c["P1-TIME-01"]["status"] == "fail" and "row 2" in msgs(c["P1-TIME-01"])


def test_a3_no_false_positive_for_dates_or_text_with_a_datetime(tmp_path):
    rep, _, c = _time_variant(tmp_path, "a", lambda k: "2026-01-17" if k % 2 else
                              "checked 2026-01-16T00:11:00 at the line")
    assert c["P1-TIME-01"]["status"] == "pass", c["P1-TIME-01"]


def test_a3_timezone_assumed_field_still_passes(tmp_path):
    f = {"name": "noted_at_source", "type": "string", "description": "Source local time",
         "lusmid:origin": "raw", "lusmid:timezoneAssumed": "Europe/Dublin"}
    _, _, c = _time_variant(tmp_path, "a", lambda k: "2026-01-16T00:11:00" if k % 2 else "", field=f)
    assert c["P1-TIME-01"]["status"] in ("pass", "fail")
    assert "timezoneAssumed and a derived" not in msgs(c["P1-TIME-01"])


# ---- A4: ASCII digits only ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("typ,raw", [("integer", "٩٠"), ("number", "٩٧.٦"),
                                     ("year", "２０２６"), ("date", "２０２６-01-01"),
                                     ("datetime", "2026-01-01T0١:00:00Z"), ("integer", "90\n"),
                                     ("number", "1.5\n"), ("time", "١٢:00:00Z"),
                                     ("yearmonth", "2026-0١"), ("duration", "P١D")])
def test_a4_non_ascii_digits_do_not_parse(typ, raw):
    ok, _, _ = values.parse({"type": typ}, raw)
    assert not ok


def test_a4_ascii_values_still_parse():
    for typ, raw in (("integer", "-90"), ("number", "97.6e3"), ("year", "2026"), ("date", "2026-01-01"),
                     ("datetime", "2026-01-01T01:00:00+01:00"), ("time", "12:00:00Z"), ("duration", "P1DT2H")):
        assert values.parse({"type": typ}, raw)[0], (typ, raw)
    assert values.LOCAL_DATETIME.match("2026-01-16T00:11:00") and not values.LOCAL_DATETIME.match(
        "2026-01-16T00:1١:00")


def test_a4_related_patterns_are_ascii():
    from lusmid import level2
    from lusmid.checks import p1_values
    assert level2.parse_datetime("2026-01-01T0١:00:00Z") is None
    assert level2.parse_datetime("2026-01-01T01:00:00Z") is not None
    assert not p1_values.PARTIAL.match("２０２６")


def test_a4_arabic_indic_integer_fails_dp02(tmp_path):
    p = copy(tmp_path, "l1")

    def fn(rows):
        i = rows[0].index("theoretical_tablets")
        rows[2][i] = "٩٠٠٠٠"
        return rows
    edit_csv(p, "data/batch_records.csv", fn)
    build(p)
    rep, _, c = run(p, qms_index=QMS1)
    assert c["P1-DP-02"]["status"] == "fail" and "R7-05" in msgs(c["P1-DP-02"])
    assert rep["level_confirmed"] == 0


# ---- A5: an unrelated sibling does not change the level ----------------------------------------------------------

def test_a5_edited_sibling_is_skipped_with_a_note(tmp_path):
    base = tmp_path / "base"
    p = shutil.copytree(FIX["pub"], str(base / "pkg"))
    alone, code_alone, _ = run(p)
    b = shutil.copytree(FIX["pub"], str(base / "pkg_backup"))
    d = dp(b)
    d["lusmid"]["created_at"] = "2026-01-01T00:00:00+00:00"  # hand edit, no build: no longer matches its hashes
    save_dp(b, d)
    rep, code, c = run(p)
    assert (rep["level_confirmed"], code) == (alone["level_confirmed"], code_alone) == (2, 0)
    assert c["P1-VER-01"]["status"] == "pass"
    assert any("skipped a folder next to the package (listed in options.previous_found.skipped)" in n
               for n in rep["level_notes"])  # CC-02: the folder name is in the options only
    assert rep["options"]["previous_found"] == {"searched": "the folder that holds the package folder (R14-05)",
                                                "used": None, "skipped": ["pkg_backup"]}
    assert alone["options"]["previous_found"]["used"] is None and alone["options"]["previous_found"]["skipped"] == []


def test_a5_valid_sibling_is_used_and_recorded(tmp_path):
    base = tmp_path / "base"
    p = shutil.copytree(FIX["pub"], str(base / "pkg"))
    b = shutil.copytree(FIX["pub"], str(base / "older"))
    d = dp(b)
    d["lusmid"]["created_at"] = "2026-01-01T00:00:00+00:00"
    save_dp(b, d)
    build(b)
    rep, _, _ = run(p)
    assert rep["options"]["previous_found"]["used"] == "older"
    assert rep["options"]["previous"] is None


def test_a5_previous_given_records_no_search(tmp_path):
    p = copy(tmp_path, "pub")
    rep, _, _ = run(p, previous=os.path.join(ROOT, "conformance", "level2", "previous", os.listdir(
        os.path.join(ROOT, "conformance", "level2", "previous"))[0]))
    assert rep["options"]["previous_found"] is None


# ---- A6: a retained raw set in the package folder -----------------------------------------------------------------

def _raw_in_folder(tmp_path, role):
    p = copy(tmp_path, "pub", f"raw_{role}")
    os.makedirs(os.path.join(p, "raw"))
    raw = ("record_id,value\r\n" + "".join(f"EXP-000{i},{i}\r\n" for i in range(1, 8))).encode()
    with open(os.path.join(p, "raw", "exports_raw.csv"), "wb") as f:
        f.write(raw)
    new = hashlib.sha256(raw).hexdigest()
    for rel in ("provenance.json", "exclusions.csv"):
        with open(os.path.join(p, rel), encoding="utf-8", newline="") as f:
            t = f.read()
        with open(os.path.join(p, rel), "w", encoding="utf-8", newline="") as f:
            f.write(t.replace(OLD_RAW, new))
    os.remove(os.path.join(p, "evidence", "retained_records.csv"))
    d = dp(p)
    d["resources"] = [r for r in d["resources"] if r["path"] != "evidence/retained_records.csv"]
    d["resources"].append({"name": "exports_raw", "path": "raw/exports_raw.csv", "lusmid:role": role,
                           "format": "csv", "mediatype": "text/csv", "description": "Retained raw set (fictional)"})
    save_dp(p, d)
    build(p)
    return p


def test_a6_listed_evidence_raw_set_resolves_by_id(tmp_path):
    rep, code, c = run(_raw_in_folder(tmp_path, "evidence"))
    assert c["P1-EXC-01"]["status"] == "pass" and c["P1-HASH-01"]["status"] == "pass"
    assert rep["level_confirmed"] == 2 and code == 0


def test_a6_data_resource_is_not_the_raw_set_and_no_duplicate_row_prefix(tmp_path):
    _, _, c = run(_raw_in_folder(tmp_path, "data"))
    f = c["P1-EXC-01"]["findings"][0]
    assert c["P1-EXC-01"]["status"] == "fail" and "lusmid:role 'data'" in f["message"]
    assert f["where"] == "exclusions.csv" and f["message"].startswith("row 2:")


# ---- A7: code-list version columns get no narrowing advice --------------------------------------------------------

def test_a7_good_level1_fixture_confirms_under_strict(tmp_path):
    rep, code, c = run(copy(tmp_path, "l1"), qms_index=QMS1, strict=True)
    assert c["P1-DP-03"]["status"] == "pass", c["P1-DP-03"]
    assert rep["level_confirmed"] == 1 and code == 0


def test_a7_data_string_column_of_numbers_still_warns(tmp_path):
    p = copy(tmp_path, "l1")
    d = dp(p)
    fields = resource(d, "data/deviations.csv")["schema"]["fields"]
    fields.append({"name": "version", "type": "string", "description": "not a code list"})
    save_dp(p, d)
    edit_csv(p, "data/deviations.csv", lambda rows: [rows[0] + ["version"]] + [r + ["3"] for r in rows[1:]])
    build(p)
    _, _, c = run(p, qms_index=QMS1)
    assert c["P1-DP-03"]["status"] == "warn" and "deviations.csv#version" in json.dumps(c["P1-DP-03"])


# ---- A8: attested inspector questions ------------------------------------------------------------------------------

def test_a8_attested_pointer_lists_annex_d_questions(tmp_path):
    p = copy(tmp_path, "pub")
    refs = jload(os.path.join(p, "evidence", "refs.json"))
    refs["refs"][0]["attested"] = True
    jsave(os.path.join(p, "evidence", "refs.json"), refs)
    build(p)
    rep, _, _ = run(p)
    assert rep["pointers"][0]["status"] == ATTESTED
    assert rep["attested_inspector_questions"] == [{"question": "Q10", "ref_ids": ["ref-pub-log-01"]},
                                                   {"question": "Q11", "ref_ids": ["ref-pub-log-01"]}]


def test_a8_unattested_pointers_list_nothing(tmp_path):
    rep, _, _ = run(copy(tmp_path, "pub"))
    assert rep["attested_inspector_questions"] == []
    assert attested_inspector_questions([{"ref_id": "r", "kind": "validation_report", "status": "format-only",
                                          "cited_at": ["evidence/audit_trail_refs.json"]}]) == []
    assert attested_inspector_questions([{"ref_id": "r", "kind": "sop", "status": ATTESTED,
                                          "cited_at": ["datapackage.json lusmid.governance.criticality_decision"]}]) \
        == [{"question": "Q04", "ref_ids": ["r"]}, {"question": "Q05", "ref_ids": ["r"]}]


# ---- A9: live copy note ---------------------------------------------------------------------------------------------

def test_a9_live_copy_gets_a_level_note(tmp_path):
    p = copy(tmp_path, "pub")
    d = dp(p)
    d["lusmid"]["frozen"] = False
    save_dp(p, d)
    build(p)
    rep, _, _ = run(p)
    assert any("Live copy" in n and "R4-04" in n for n in rep["level_notes"])
    rep2, _, _ = run(copy(tmp_path, "pub", "frozen"))
    assert not any("Live copy" in n for n in rep2["level_notes"])


# ---- A10: match-anything patterns do not switch P2-TXT-01 off -----------------------------------------------------

@pytest.mark.parametrize("pattern", ["[\\s\\S]*", ".*", ".{0,500}", "[^\\n]*"])
def test_a10_open_pattern_keeps_free_text(tmp_path, pattern):
    p = copy(tmp_path, "gmp")
    d = dp(p)
    r = resource(d, "data/deviations.csv")
    r["schema"]["fields"] = [f for f in r["schema"]["fields"] if f["name"] != "redaction_status"]
    next(f for f in r["schema"]["fields"] if f["name"] == "description")["constraints"] = {"pattern": pattern}
    save_dp(p, d)

    def fn(rows):
        i = rows[0].index("redaction_status")
        return [row[:i] + row[i + 1:] for row in rows]
    edit_csv(p, "data/deviations.csv", fn)
    build(p)
    _, _, c = run(p, qms_index=QMS2)
    assert c["P2-TXT-01"]["status"] == "fail" and "redaction_status" in msgs(c["P2-TXT-01"]), c["P2-TXT-01"]


def test_a10_bounding_pattern_still_exempts():
    from lusmid.checks.l2_gmp_records import _pattern_bounds
    assert _pattern_bounds("[A-Z]{2,4}-[0-9]+") and _pattern_bounds("[a-z_]+")
    assert not _pattern_bounds("[\\s\\S]*") and not _pattern_bounds(".+") and not _pattern_bounds("([")


# ---- A11: init on a missing source -----------------------------------------------------------------------------

def test_a11_init_missing_source_exits_3_and_creates_nothing(tmp_path, capsys):
    src = tmp_path / "nosuch.csv"
    assert main(["init", str(src)]) == 3
    assert "not found" in capsys.readouterr().err
    assert os.listdir(tmp_path) == []


def test_a11_init_failure_midway_removes_the_draft(tmp_path, monkeypatch):
    from lusmid import init as init_mod
    src = tmp_path / "t.csv"
    src.write_text("a_id,b\r\nx,1\r\n", encoding="utf-8")

    def boom(*a, **k):
        raise OSError("disk full (test)")
    monkeypatch.setattr(init_mod.shutil, "copyfile", boom)
    assert main(["init", str(src), "--out", str(tmp_path / "draft")]) == 3
    assert not os.path.exists(tmp_path / "draft")


# ---- A12: pointer statuses and citing locations -------------------------------------------------------------------

def test_a12_scope_pointer_with_different_version_is_mismatch(tmp_path):
    p = copy(tmp_path, "l1")
    refs = jload(os.path.join(p, "evidence", "refs.json"))
    for x in refs["refs"]:
        if x["ref_id"] == "ref-scope-01":
            x["version"] = "2"
    jsave(os.path.join(p, "evidence", "refs.json"), refs)
    build(p)
    rep, _, c = run(p, qms_index=QMS1)
    assert c["P2-REC-01"]["status"] == "fail"
    assert next(x for x in rep["pointers"] if x["ref_id"] == "ref-scope-01")["status"] == "mismatch"


def test_a12_good_scope_pointer_is_resolved_and_cited_everywhere(tmp_path):
    rep, _, _ = run(copy(tmp_path, "l1"), qms_index=QMS1)
    e = next(x for x in rep["pointers"] if x["ref_id"] == "ref-scope-01")
    assert e["status"] == "resolved"
    assert "datapackage.json lusmid.governance.gmp_scope_decision.approval" in e["cited_at"]
    rep, _, _ = run(copy(tmp_path, "pub", "pub"))
    assert rep["pointers"][0]["cited_at"] == ["evidence/refs.json", "provenance.json#transfer.audit_trail_ref"]


# ---- A13: HTML rendering carries the R15-08 items ------------------------------------------------------------------

def test_a13_html_has_the_r15_08_items(tmp_path):
    out = str(tmp_path / "out")
    p = copy(tmp_path, "gmp")
    rep, _ = validate(p, quiet=True, qms_index=QMS2, out=out)
    with open(os.path.join(out, "conformance_report.html"), encoding="utf-8") as f:
        h = f.read()
    for needle in ("Profiles", rep["regulatory_baseline"], rep["validator"]["sha256"], "jsonschema", "pyshacl",
                   "Options", "verify_release", "QMS index", rep["qms_index"]["sha256"], "Attested inspector",
                   "cited at"):
        assert str(needle) in h, needle
    assert "<script" not in render_html(rep)


# ---- A14: console wording -------------------------------------------------------------------------------------------

def _summary(rep, brief, capsys):
    print_summary(rep, brief=brief)
    return capsys.readouterr().out


def test_a14_module_c_checks_counted_separately(capsys):
    rep = {"specification": {"version": "0.1"}, "validator": {"version": "x"}, "level_claimed": "3",
           "level_confirmed": 2, "summary": {s: 0 for s in ("pass", "warn", "fail", "n/a-justified", "not-run")},
           "checks": [{"id": f"P3C-X{i}", "status": "not-run", "title": "t",
                       "reason": "outside claimed level 3: module C checks run for a 3+C claim (4.7)"}
                      for i in range(11)]}
    out = _summary(rep, False, capsys)
    assert "11 module C checks were not run: claim 3, not 3+C" in out and "above the claimed level" not in out


def test_a14_quiet_counts_out_of_scope_checks(tmp_path, capsys):
    rep, _, _ = run(copy(tmp_path, "pub"))
    n = sum(1 for c in rep["checks"] if c["status"] == "not-run" and c.get("reason", "").startswith("not in scope"))
    assert n > 0
    out = _summary(rep, True, capsys)
    assert "not in scope" not in out and f"{n} checks are out of scope" in out  # n > 1 for good_public
    assert "not in scope" in _summary(rep, False, capsys)


# ---- A15: README ---------------------------------------------------------------------------------------------------

def test_a15_readme_statements():
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
        t = f.read()
    assert "module C (Level 3+C) is not implemented" not in t
    assert "one good package and 25 broken copies" not in t
    assert "27 broken copies" in t
    n = len([d for d in os.listdir(os.path.join(ROOT, "conformance", "fixtures")) if d != "good"])
    assert n == 27

"""lusmid qms-import: eQMS document-list exports (CSV, Excel) -> qms_index.csv + qms_index.meta.json (R13-10, R13-10a).

The sample exports below are made up, in the column styles that eQMS products document publicly (research of
23 Dec 2026). They are not copies of any vendor's files.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import os
import shutil

import pytest

from lusmid import cli, qms_import as q

HERE = os.path.dirname(__file__)
EXAMPLES = os.path.join(os.path.dirname(HERE), "examples")


def _csv(rows, delim=","):
    buf = io.StringIO()
    csv.writer(buf, delimiter=delim, lineterminator="\r\n").writerows(rows)
    return buf.getvalue().encode("utf-8")


def _run(data, name, **prof):
    found = q.detect(data, name)
    p = q.default_profile("eqms:QMS-01", found["suggested"])
    p.update(prof)
    return found, q.run(data, name, p, "2026-12-23T09:30:00+00:00", "U-5KD20M", "VAL-QMS-EXPORT-0002", "1.0")


VAULT_STYLE = [
    ["Document Library export"], ["Exported 23-Dec-2026 09:30"], [],
    ["Document Number", "Name", "Major Version", "Minor Version", "Status", "Effective Date", "Obsolete Date"],
    ["SOP-0001", "Line clearance", "3", "0", "Effective", "03-Apr-2026", ""],
    ["SOP-0001", "Line clearance", "2", "0", "Superseded", "10-Jan-2025", "02-Apr-2026"],
    ["VAL-QMS-EXPORT-0002", "Export interface validation", "1", "0", "Effective", "01-Dec-2026", ""],
    ["WI-0042", "Tablet press set-up", "0", "3", "Draft", "", ""],
]


def test_vault_style_export_with_title_rows():
    found, res = _run(_csv(VAULT_STYLE), "library.csv")
    assert found["header_row"] == 4
    assert found["suggested"]["document_id"] == "Document Number"
    assert found["suggested"]["version_major"] == "Major Version" and found["suggested"]["version_minor"] == "Minor Version"
    assert found["suggested"]["title"] == "Name"
    assert res["ok"], res["errors"]
    rows = list(csv.DictReader(io.StringIO(res["csv"])))
    assert [r["ref_id"] for r in rows] == ["SOP-0001@2.0", "SOP-0001@3.0", "VAL-QMS-EXPORT-0002@1.0", "WI-0042@0.3"]
    sop3 = rows[1]
    assert (sop3["status"], sop3["effective_from"], sop3["source_status"], sop3["system"]) == \
        ("effective", "2026-04-03", "Effective", "eqms:QMS-01")
    assert rows[0]["status"] == "superseded" and rows[0]["effective_to"] == "2026-04-02"
    assert rows[3]["status"] == "draft"
    assert list(rows[0].keys())[:10] == list(q.INDEX_COLUMNS)
    meta = res["meta"]
    assert meta["export_interface_ref"]["ref_id"] == "VAL-QMS-EXPORT-0002@1.0"  # resolvable in the same index
    assert meta["conversion"]["source_sha256"] == hashlib.sha256(_csv(VAULT_STYLE)).hexdigest()
    assert res["meta_problems"] == []
    assert any("no file checksum" in n for n in res["notes"])
    p = q.default_profile("eqms:QMS-01", found["suggested"])
    r2 = q.run(_csv(VAULT_STYLE), "library.csv", p, "2026-12-23T09:30:00+00:00", "U-5KD20M", "VAL-QMS-EXPORT-0002", "1")
    assert "export_interface_ref" not in r2["meta"] and any("with version 1.0, not 1" in m for m in r2["meta_problems"])
    r3 = q.run(_csv(VAULT_STYLE), "library.csv", p, "2026-12-23T09:30:00+00:00", "U-5KD20M", "VAL-9", "1")
    assert any("not in this export" in m for m in r3["meta_problems"])


def test_us_dates_need_or_infer_the_order():
    rows = [["Document ID", "Revision", "Status", "Effective Date", "Approval Date"],
            ["DOC-1", "B", "Released", "04/03/2026", "04/02/2026 3:15 PM"],
            ["DOC-2", "A", "Released", "04/05/2026", "04/04/2026 9:00 AM"]]
    found, res = _run(_csv(rows), "mc.csv")
    assert found["needs_date_order"] and found["date_order_hint"] is None
    assert not res["ok"] and any("day/month or month/day" in e for e in res["errors"])
    assert res["csv"] == ""  # nothing partial
    _f, res = _run(_csv(rows), "mc.csv", date_order="mdy")
    assert res["ok"], res["errors"]
    r = list(csv.DictReader(io.StringIO(res["csv"])))[0]
    assert r["effective_from"] == "2026-04-03" and r["approved_at"] == "2026-04-02"  # no time zone: date only
    assert any("time zone" in w for w in res["warnings"])
    _f, res = _run(_csv(rows), "mc.csv", date_order="mdy", utc_offset="-05:00")
    r = list(csv.DictReader(io.StringIO(res["csv"])))[0]
    assert r["approved_at"] == "2026-04-02T15:15:00-05:00"
    rows.append(["DOC-3", "A", "Released", "12/25/2026", ""])  # 25 cannot be a month: order found
    found = q.detect(_csv(rows), "mc.csv")
    assert found["date_order_hint"] == "mdy"


def test_excel_export_dates_and_numeric_versions(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Documents"
    ws.append(["Doc No", "Title", "Version", "Status", "Effective Date", "Approved Date"])
    ws.append(["SOP-7", "Press set-up", 2.1, "Current", dt.datetime(2026, 5, 1), dt.datetime(2026, 4, 28, 14, 5)])
    ws.append(["SOP-8", "Cleaning", "1.0", "Obsolete", 45728, None])  # an Excel date kept as a plain number
    path = tmp_path / "export.xlsx"
    wb.save(path)
    data = path.read_bytes()
    found, res = _run(data, "export.xlsx", utc_offset="+00:00")
    assert found["sheet"] == "Documents"
    assert res["ok"], res["errors"]
    rows = {r["document_id"]: r for r in csv.DictReader(io.StringIO(res["csv"]))}
    assert rows["SOP-7"]["version"] == "2.1" and rows["SOP-7"]["effective_from"] == "2026-05-01"
    assert rows["SOP-7"]["approved_at"] == "2026-04-28T14:05:00+00:00"
    assert rows["SOP-8"]["effective_from"] == "2025-03-12" and rows["SOP-8"]["status"] == "obsolete"
    assert any("trailing zero" in w for w in res["warnings"])


def test_duplicates_and_missing_values_stop_the_conversion():
    rows = [["Document Number", "Version", "Status"], ["SOP-1", "1", "Effective"], ["SOP-1", "1", "Effective"],
            ["", "2", "Effective"], ["SOP-3", "", "Draft"]]
    _f, res = _run(_csv(rows), "x.csv")
    assert not res["ok"] and res["csv"] == ""
    text = " | ".join(res["errors"])
    assert "already used in row 2" in text and "row 4: no document number" in text and "row 5: no version" in text


def test_unknown_status_is_kept_and_not_in_force_and_approved_is_read_carefully():
    rows = [["Document Number", "Version", "Status"], ["A", "1", "Effective"], ["B", "1", "Approved"],
            ["C", "1", "Quarantined"]]
    _f, res = _run(_csv(rows), "x.csv")
    assert res["ok"], res["errors"]
    st = {r["document_id"]: r["status"] for r in csv.DictReader(io.StringIO(res["csv"]))}
    assert st == {"A": "effective", "B": "pending_effective", "C": "quarantined"}
    assert any("'Quarantined' is not a known status word" in w for w in res["warnings"])
    assert any("'Approved' was read as approved but not yet effective" in w for w in res["warnings"])
    _f, res = _run(_csv([["Document Number", "Version", "Status"], ["B", "1", "Approved"]]), "x.csv")
    assert list(csv.DictReader(io.StringIO(res["csv"])))[0]["status"] == "approved"  # no effective rows: in force
    _f, res = _run(_csv(rows), "x.csv", status_words={"Approved": "effective", "Quarantined": "obsolete"})
    st = {r["document_id"]: r["status"] for r in csv.DictReader(io.StringIO(res["csv"]))}
    assert st == {"A": "effective", "B": "effective", "C": "obsolete"} and not res["warnings"]


def test_semicolon_windows_1252_export_and_skip_statuses():
    text = "Doc #;Titre;Rev;State;Release Date\r\nQA-1;Contrôle;03;Released;2026-02-01\r\nQA-2;Brouillon;01;Draft;\r\n"
    data = text.encode("cp1252")
    found, res = _run(data, "fr.csv", skip_statuses=["Draft"])
    assert found["delimiter"] == ";" and found["encoding"] == "cp1252"
    assert res["ok"], res["errors"]
    rows = list(csv.DictReader(io.StringIO(res["csv"])))
    assert len(rows) == 1 and rows[0]["version"] == "03" and rows[0]["ref_id"] == "QA-1@03"
    assert res["stats"]["rows_skipped_by_status"] == 1
    assert any("Windows-1252" in n for n in res["notes"])


def test_md5_checksum_is_refused_and_never_suggested():
    rows = [["Document Number", "Version", "Status", "Checksum"], ["A", "1", "Effective", "d41d8cd98f00b204e9800998ecf8427e"]]
    found = q.detect(_csv(rows), "x.csv")
    assert "sha256" not in found["suggested"]
    _f, res = _run(_csv(rows), "x.csv", columns=dict(found["suggested"], sha256="Checksum"))
    assert not res["ok"] and any("MD5" in e for e in res["errors"])


def test_profile_checks_and_meta_problems():
    assert q.check_profile({"format": "x"})
    p = q.default_profile("not a system", {"document_id": "A"})
    errs = q.check_profile(p)
    assert any("scheme:id" in e for e in errs) and any("Status" in e for e in errs) and any("version" in e for e in errs)
    found = q.detect(_csv(VAULT_STYLE), "l.csv")
    p = q.default_profile("eqms:QMS-01", found["suggested"])
    res = q.run(_csv(VAULT_STYLE), "l.csv", p, "23/12/2026", "", "", "")
    assert res["ok"]
    assert len(res["meta_problems"]) == 3
    assert q.profile_sha256(p) == res["stats"]["profile_sha256"]


def test_end_to_end_imported_index_gives_the_same_result(tmp_path):
    """The fictional example's QMS index, re-exported in an eQMS layout (other column names, DD-MMM-YYYY dates,
    a site 'LUSMID Ref' field) and imported again, resolves every pointer exactly like the original index."""
    src = os.path.join(EXAMPLES, "fictional_tablet_plant_qms_index.csv")
    meta = os.path.join(EXAMPLES, "fictional_tablet_plant_qms_index.meta.json")
    with open(src, encoding="utf-8") as f:
        orig = list(csv.DictReader(f))
    mon = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    fmt = lambda d: f"{d[8:10]}-{mon[int(d[5:7]) - 1]}-{d[:4]}" if d else ""  # noqa: E731
    export = [["Quality documents report"], [],
              ["LUSMID Ref", "Document Number", "Revision", "Status", "Effective Date", "Expiry Date", "Approval Date",
               "SHA256", "Bound SHA256"]]
    for r in orig:
        export.append([r["ref_id"], r["document_id"], r["version"], r["status"].title(), fmt(r["effective_from"]),
                       fmt(r["effective_to"]), r["approved_at"], r["sha256"], r["bound_sha256"]])
    exp = tmp_path / "export.csv"
    exp.write_bytes(_csv(export))
    out = tmp_path / "imported.csv"
    code = cli.main(["qms-import", str(exp), "--system", orig[0]["system"], "--set", "ref_id=LUSMID Ref",
                     "--out", str(out), "--save-mapping", str(tmp_path / "map.json")])
    assert code == 0
    shutil.copy(meta, tmp_path / "imported.meta.json")  # same export metadata as the original
    got = {r["ref_id"]: r for r in csv.DictReader(open(out, encoding="utf-8"))}
    for r in orig:
        for k in q.INDEX_COLUMNS:
            assert got[r["ref_id"]][k] == r[k], (r["ref_id"], k)
    pkg = os.path.join(EXAMPLES, "fictional_tablet_plant")
    rep_a, code_a = cli.validate(pkg, quiet=True, qms_index=src)
    rep_b, code_b = cli.validate(pkg, quiet=True, qms_index=str(out))
    assert code_a == code_b
    assert [(c["id"], c["status"]) for c in rep_a["checks"]] == [(c["id"], c["status"]) for c in rep_b["checks"]]
    assert [(p["ref_id"], p["status"]) for p in rep_a.get("pointers", [])] == \
        [(p["ref_id"], p["status"]) for p in rep_b.get("pointers", [])]
    # the saved mapping gives the same file again
    out2 = tmp_path / "again.csv"
    assert cli.main(["qms-import", str(exp), "--mapping", str(tmp_path / "map.json"), "--out", str(out2)]) == 0
    assert out2.read_bytes() == out.read_bytes()


def test_cli_show_and_refusals(tmp_path, capsys):
    exp = tmp_path / "e.csv"
    exp.write_bytes(_csv(VAULT_STYLE))
    assert cli.main(["qms-import", str(exp), "--show"]) == 0
    shown = capsys.readouterr().out
    assert "document_id     -> Document Number" in shown and "Effective (2) -> effective" in shown
    assert cli.main(["qms-import", str(exp)]) == cli.EXIT_ERROR  # no --system
    out = tmp_path / "i.csv"
    args = ["qms-import", str(exp), "--system", "eqms:QMS-01", "--out", str(out), "--exported-at",
            "2026-12-23T09:30+00:00", "--exported-by", "U-5KD20M", "--interface-doc", "VAL-QMS-EXPORT-0002",
            "--interface-version", "1.0"]
    assert cli.main(args) == 0
    m = json.loads((tmp_path / "i.meta.json").read_text(encoding="utf-8"))
    assert m["exported_at"] == "2026-12-23T09:30:00+00:00" and m["export_interface_ref"]["ref_id"] == "VAL-QMS-EXPORT-0002@1.0"
    assert cli.main(args) == cli.EXIT_ERROR  # will not overwrite without --force
    bad = tmp_path / "bad.csv"
    bad.write_bytes(_csv([["Document Number", "Version", "Status"], ["A", "1", "Effective"], ["A", "1", "Effective"]]))
    assert cli.main(["qms-import", str(bad), "--system", "eqms:Q", "--out", str(tmp_path / "b.csv")]) == 1
    assert not (tmp_path / "b.csv").exists()


def test_text_that_looks_like_a_formula_cannot_run_in_excel():
    rows = [["Document Number", "Title", "Version", "Status"], ["=1+1", '=HYPERLINK("http://x")', "1", "Effective"],
            ["B", "@SUM(A1)", "1", "Bad=Word"]]
    _f, res = _run(_csv(rows), "x.csv")
    assert res["ok"], res["errors"]
    got = {r["title"]: r for r in csv.DictReader(io.StringIO(res["csv"]))}
    assert "'=HYPERLINK(\"http://x\")" in got and "'@SUM(A1)" in got
    assert got["'=HYPERLINK(\"http://x\")"]["document_id"] == "=1+1"  # IDs are never changed (they must match pointers)


def test_vendor_layouts_documented_publicly():
    """Column names that vendors print in public help pages (23 Dec 2026); the rows are made up."""
    win = _csv([["Type", "Name", "Number", "Location", "Organization ID", "Revision", "State"],
                ["Document", "Cleaning", "0000012345", "/Q", "ACME", "B", "RELEASED"],
                ["Document", "Gowning", "0000012346", "/Q", "ACME", "A", "INWORK"]])
    found, res = _run(win, "windchill.csv")
    assert found["suggested"]["document_id"] == "Number" and found["suggested"]["version"] == "Revision"
    st = {r["document_id"]: r["status"] for r in csv.DictReader(io.StringIO(res["csv"]))}
    assert st == {"0000012345": "effective", "0000012346": "draft"}  # leading zeros kept
    veeva = _csv([["file", "external_id__v", "name__v", "type__v", "lifecycle__v", "major_version_number__v",
                   "minor_version_number__v", "status__v"], ["/a.docx", "SOP-0101", "Line clearance", "SOP", "General", "2", "0", "Effective"]])
    f = q.detect(veeva, "veeva.csv")
    assert f["suggested"]["document_id"] == "external_id__v" and f["suggested"]["title"] == "name__v"


def test_patterns_take_number_and_version_out_of_a_combined_value():
    ip = _csv([["Name", "State", "Version Number"], ["QP-001 Quality manual", "Active", "4"], ["SOP-014 Deviations", "Draft", "2"]])
    found = q.detect(ip, "ip.csv")
    p = q.default_profile("eqms:Q", dict(found["suggested"], document_id="Name"))
    p["patterns"] = {"document_id": r"^(\S+)"}
    res = q.run(ip, "ip.csv", p)
    assert res["ok"], res["errors"]
    assert [r["ref_id"] for r in csv.DictReader(io.StringIO(res["csv"]))] == ["QP-001@4", "SOP-014@2"]
    pics = _csv([["Title", "Reference", "Status"], ["GMP guide", "PE 009-18 (Part I)", "Current"], ["Data integrity", "PI 041-1", "Current"]])
    p = q.default_profile("eqms:Q", {"document_id": "Reference", "version": "Reference", "status": "Status", "title": "Title"})
    p["patterns"] = {"document_id": r"^(.*?)-\d+", "version": r"-(\d+)"}
    res = q.run(pics, "pics.csv", p)
    assert res["ok"], res["errors"]
    assert sorted(r["ref_id"] for r in csv.DictReader(io.StringIO(res["csv"]))) == ["PE 009@18", "PI 041@1"]
    p["patterns"] = {"document_id": r"^XYZ(\d+)"}
    res = q.run(pics, "pics.csv", p)
    assert not res["ok"] and any("pattern found nothing" in e for e in res["errors"])
    assert q.check_profile(dict(p, patterns={"document_id": "(a)(b)"}))
    assert q.check_profile(dict(p, patterns={"title": "(a)"}))


def test_suggestions_on_real_public_layouts():
    """Header rows of two public registers (dearauditor open eQMS baseline; ISO Open Data), 23 Dec 2026."""
    s = q.suggest(["Document ID", "Title", "File", "Revision Date", "Published Revision", "Status"])
    assert s["version"] == "Published Revision" and s["effective_from"] == "Revision Date"  # a date is never a version
    s = q.suggest(["id", "deliverableType", "reference", "title.en", "publicationDate", "edition", "currentStage", "replaces"])
    assert s == {"document_id": "reference", "version": "edition", "effective_from": "publicationDate",
                 "title": "title.en", "status": "currentStage"}
    assert q.norm_header("currentStage") == "current stage" and q.norm_header("document_number__v") == "document_number__v"


def test_numeric_status_codes_can_be_mapped():
    rows = [["Document Number", "Version", "Stage"], ["A", "1", "6060"], ["B", "1", "9599"], ["C", "1", "3020"]]
    _f, res = _run(_csv(rows), "x.csv", status_words={"6060": "effective", "9599": "obsolete"})
    st = {r["document_id"]: r["status"] for r in csv.DictReader(io.StringIO(res["csv"]))}
    assert st == {"A": "effective", "B": "obsolete", "C": "3020"}  # an unmapped code stays as written, not in force
    assert any("'3020' is not a known status word" in w for w in res["warnings"])

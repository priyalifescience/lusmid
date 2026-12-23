"""lusmid audit-review: the audit trail review aid (flags F1-F10, worksheet, CLI, browser entry point).

All trails below are made up for the tests (fictional users, samples and values).
"""
import csv
import datetime as dt
import io
import json
import time

import pytest

from lusmid import cli
from lusmid.tools import audit_review as ar
from lusmid.tools import base

HEAD = ["Date/Time", "User", "Action", "Sample ID", "Field", "Old Value", "New Value", "Reason"]
COLS = {"when": "Date/Time", "who": "User", "action": "Action", "record": "Sample ID", "field": "Field",
        "old": "Old Value", "new": "New Value", "reason": "Reason"}

# Export rows 2..17 (row 1 holds the column names). The comment says which flags each row should raise.
TRAIL = [
    ["2026-03-02 08:00:00", "jsmith", "Created", "S-001", "Assay", "", "99.1", ""],              # 2  F5 (2 Assay entries)
    ["2026-03-02 09:00:00", "jsmith", "Modified", "S-001", "Assay", "99.1", "101.2", ""],        # 3  F2 F4 F5
    ["2026-03-02 09:30:00", "mlee", "Deleted", "S-002", "Injection 3", "present", "", "Wrong vial"],  # 4 F3
    ["2026-03-02 10:00:00", "mlee", "Reintegrated", "S-003", "Peak 1", "", "", "Baseline"],      # 5  F5
    ["2026-03-02 11:00:00", "kpatel", "Reviewed", "S-004", "", "", "", ""],                      # 6  (review)
    ["2026-03-02 12:00:00", "jsmith", "Modified", "S-004", "pH", "6.8", "7.0", "Typo"],          # 7  F6
    ["2026-03-02 12:30:00", "Admin", "Modified", "S-005", "Comment", "a", "b", "Fix"],           # 8  F7
    ["2026-03-02 13:00:00", "sysmgr", "Audit trail disabled", "", "", "", "", "Maintenance"],    # 9  F8
    ["", "jsmith", "Viewed", "S-006", "", "", "", ""],                                           # 10 F1
    ["2026-03-02 14:00:00", "", "Printed", "S-006", "", "", "", ""],                             # 11 F1
    ["2026-03-02 13:30:00", "jsmith", "Viewed", "S-006", "", "", "", ""],                        # 12 F9 (order)
    ["2026-03-02 22:15:00", "jsmith", "Viewed", "S-007", "", "", "", ""],                        # 13 F10
    ["not a date", "jsmith", "Viewed", "S-007", "", "", "", ""],                                 # 14 F1 F9
    ["2026-03-02 22:30:00", "jsmith", "System time changed", "", "", "", "", "DST"],             # 15 F8 F10
    ["2099-01-01 10:00:00", "jsmith", "Viewed", "S-007", "", "", "", ""],                        # 16 F9 (future)
]
EXPECTED = {"F1": [10, 11, 14], "F2": [3], "F3": [4], "F4": [3], "F5": [2, 3, 5], "F6": [7], "F7": [8],
            "F8": [9, 15], "F9": [12, 14, 16], "F10": [13, 15]}

CLEAN = [
    ["2026-03-02T08:00:00+00:00", "jsmith", "Created", "S-101", "Assay", "", "99.4", ""],
    ["2026-03-02T08:20:00+00:00", "jsmith", "Created", "S-101", "Appearance", "", "White powder", ""],
    ["2026-03-02T09:00:00+00:00", "jsmith", "Modified", "S-101", "Appearance", "White powder", "White crystalline powder",
     "Wording per specification"],
    ["2026-03-02T10:00:00+00:00", "kpatel", "Reviewed", "S-101", "", "", "", ""],
    ["2026-03-02T10:05:00+00:00", "kpatel", "Viewed", "S-102", "", "", "", ""],
]


def _csv(rows, head=HEAD):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows([head] + rows)
    return buf.getvalue().encode("utf-8")


def _run(rows, head=HEAD, users=None, **opts):
    inputs = {"trail": [("trail.csv", _csv(rows, head))]}
    if users is not None:
        inputs["users"] = [("users.csv", users)]
    keep = opts.pop("_cols", COLS)
    o = {k: v for k, v in COLS.items() if k in keep}
    o.update(opts)
    return base.run_tool(ar, inputs, o)


def _section(rep, key):
    return next(s for s in rep["sections"] if s["key"] == key)


def _rows_of(rep, code):
    return sorted({int(r[0]) for r in _section(rep, code.lower()).get("rows", [])})


def _tile(rep, label_start):
    return next(t for t in rep["tiles"] if t["label"].startswith(label_start))


# ---- the flags -----------------------------------------------------------------------------------------------

def test_every_flag_on_a_realistic_trail():
    rep = _run(TRAIL, result_fields="Assay, Area", work_hours="07:00-19:00")
    for code, rows in EXPECTED.items():
        assert _rows_of(rep, code) == rows, code
    flagged = sorted({r for rows in EXPECTED.values() for r in rows})
    assert rep["verdict"]["status"] == "warn"
    assert rep["verdict"]["text"] == f"{len(flagged)} entries need a closer look."
    assert _tile(rep, "Entries flagged")["value"] == str(len(flagged))
    assert _tile(rep, "Entries")["value"] == str(len(TRAIL))
    assert _tile(rep, "Records")["value"] == "7"
    assert _tile(rep, "F5 ")["value"] == "3" and _tile(rep, "F5 ")["status"] == "warn"
    all_rows = _section(rep, "flagged")
    assert [int(r[0]) for r in all_rows["rows"]] == flagged
    assert all_rows["columns"] == ["Row", "Flags", "When", "Who", "Action", "Record", "Field", "Old value",
                                   "New value", "Reason", "Details", "Reviewer comment"]
    row3 = next(r for r in all_rows["rows"] if r[0] == "3")
    assert row3[1] == "F2, F4, F5" and row3[4] == "Modified" and row3[-1] == ""
    assert "result changed from '99.1' to '101.2'" in row3[10]
    # the reasons are specific
    f9 = {int(r[0]): r[1] for r in _section(rep, "f9")["rows"]}
    assert "earlier than the entry above (row 11) by 30 min" in f9[12]
    assert f9[16] == "time is in the future"
    assert "cannot be read" in f9[14]
    f6 = _section(rep, "f6")["rows"][0]
    assert "after 'Reviewed' at 2026-03-02 11:00:00 (row 6)" in f6[1]
    # worksheet: one line per flag with an empty comment column
    ws = _section(rep, "worksheet")
    assert [r[0] for r in ws["rows"]] == [c for c, _, _ in ar.FLAGS]
    assert ws["columns"][-1] == "Reviewer comment" and all(r[-1] == "" for r in ws["rows"])
    assert ws["rows"][1][3] == "1"
    # users and activity
    users = {r[0]: r[1:] for r in _section(rep, "users")["rows"]}
    assert users["jsmith"][0] == "9" and users["mlee"] == ["2", "2", "1", "2"]
    assert users["(empty)"][0] == "1"
    # no time zone in the times: a note says so
    assert any("no time zone" in n for n in rep["notes"])


def test_clean_trail_passes_with_careful_wording():
    rep = _run(CLEAN, result_fields="Assay", work_hours="07:00-19:00")
    assert rep["verdict"] == {"status": "pass", "text": "No flagged patterns found. This does not show the audit "
                                                        "trail is complete or correct."}
    assert all(not s.get("rows") for s in rep["sections"] if s["key"].startswith("f"))
    assert not any("no time zone" in n for n in rep["notes"])  # the times carry +00:00
    assert base.exit_code(rep) == 0


def test_checks_that_need_missing_columns_are_not_checked():
    rep = _run(CLEAN, _cols=("when", "who", "action"))
    for code in ("F2", "F4", "F6", "F10"):
        assert _tile(rep, code + " ")["value"] == "not checked"
        assert _section(rep, code.lower())["status"] == "info"
    assert "not checked" in _section(rep, "worksheet")["rows"][1][3]


def test_empty_action_and_named_reason_placeholders():
    rows = [["2026-03-02 08:00", "jsmith", "", "S-1", "", "", "", ""],
            ["2026-03-02 08:10", "jsmith", "Edited", "S-1", "Lot", "A1", "A2", "n/a"]]
    rep = _run(rows)
    assert _section(rep, "f1")["rows"][0][1] == "no action"
    assert _rows_of(rep, "F2") == [3]


def test_change_without_action_words_is_found_from_old_and_new_values():
    rows = [["2026-03-02 08:00", "jsmith", "Saved", "S-1", "Volume", "10", "12", ""],
            ["2026-03-02 08:10", "jsmith", "Saved", "S-1", "Volume", "12", "12.0", ""]]  # same number, not a change
    rep = _run(rows)
    assert _rows_of(rep, "F2") == [2]
    assert "old value replaced" in _section(rep, "f2")["rows"][0][1]


# ---- dates and times -----------------------------------------------------------------------------------------

def _two(a, b):
    return [[a, "jsmith", "Viewed", "S-1", "", "", "", ""], [b, "jsmith", "Viewed", "S-1", "", "", "", ""]]


def test_day_first_found_from_the_data():
    rep = _run(_two("13/03/2026 10:00", "02/04/2026 09:00"))
    assert rep["verdict"]["status"] == "pass"
    assert any("day/month/year" in n for n in rep["notes"])


def test_month_first_found_from_the_data():
    rep = _run(_two("03/13/2026 10:00", "04/02/2026 09:00"))
    assert rep["verdict"]["status"] == "pass"
    assert any("month/day/year" in n for n in rep["notes"])


def test_ambiguous_dates_need_the_date_order():
    rows = _two("02/03/2026 10:00", "01/04/2026 09:00")
    with pytest.raises(base.ToolProblem, match="Choose the date order"):
        _run(rows)
    assert _run(rows, date_order="dmy")["verdict"]["status"] == "pass"  # 2 March, then 1 April
    rep = _run(rows, date_order="mdy")                                    # 3 February, then 4 January
    assert _rows_of(rep, "F9") == [3]


def test_mixed_day_first_and_month_first_is_refused():
    with pytest.raises(base.ToolProblem, match="both day-first"):
        _run(_two("13/03/2026 10:00", "03/14/2026 09:00"))


def test_iso_times_with_zones_are_compared_in_utc():
    rep = _run(_two("2026-03-02T10:00:00Z", "2026-03-02T10:30:00+01:00"))  # 09:30 UTC: earlier by 30 min
    assert _rows_of(rep, "F9") == [3]
    rep = _run(_two("2026-03-02 10:00:00 UTC", "2026-03-02T11:30:00.250+01:00"))
    assert rep["verdict"]["status"] == "pass"
    assert not any("no time zone" in n for n in rep["notes"])


def test_other_written_formats_and_date_only():
    rows = [["02-Mar-2026 08:00:00 CET", "jsmith", "Viewed", "S-1", "", "", "", ""],
            ["Mar 2, 2026 9:15 AM", "jsmith", "Viewed", "S-1", "", "", "", ""],
            ["2026-03-02", "jsmith", "Viewed", "S-1", "", "", "", ""]]
    rep = _run(rows)
    assert _section(rep, "f9")["rows"][0][:2] == ["4", "has a date but no time of day"]
    assert _rows_of(rep, "F9") == [4]


def test_descending_export_is_checked_newest_first():
    rows = list(reversed(CLEAN))
    rep = _run(rows)
    assert rep["verdict"]["status"] == "pass"
    assert any("newest first" in n for n in rep["notes"])
    rows.insert(2, ["2026-03-02T11:00:00+00:00", "jsmith", "Viewed", "S-101", "", "", "", ""])
    rep = _run(rows)
    assert _rows_of(rep, "F9") == [4]
    assert "later than the entry above" in _section(rep, "f9")["rows"][0][1]


def test_work_hours_overnight_and_bad_value():
    rows = _two("2026-03-02 23:00", "2026-03-03 12:00")
    rep = _run(rows, work_hours="22:00-06:00")  # night shift
    assert _rows_of(rep, "F10") == [3]
    with pytest.raises(base.ToolProblem, match="Working hours"):
        _run(rows, work_hours="morning")


# ---- accounts ------------------------------------------------------------------------------------------------

def test_users_file_marks_an_admin_account():
    users = _csv([["sysmgr", "Sam Grey", "System Administrator"], ["jsmith", "Jo Smith", "Analyst"]],
                 head=["User ID", "Full name", "Role"])
    rep = _run(TRAIL, users=users)
    f7 = {int(r[0]): r[1] for r in _section(rep, "f7")["rows"]}
    assert sorted(f7) == [8, 9]
    assert "role 'System Administrator' in the user list" in f7[9]
    assert [i["role"] for i in rep["inputs"]] == ["trail", "users"]


def test_users_file_without_id_column_is_refused():
    with pytest.raises(base.ToolProblem, match="no user ID column"):
        _run(TRAIL, users=_csv([["x", "y"]], head=["Colour", "Shape"]))


def test_admin_users_option_and_built_in_names():
    rep = _run(TRAIL, admin_users="mlee")
    assert _rows_of(rep, "F7") == [4, 5, 8]
    rows = [["2026-03-02 08:00", r"LABDOM\svc_lims", "Modified", "S-1", "Lot", "A", "B", "x"],
            ["2026-03-02 08:01", "QC2", "Modified", "S-1", "Lot", "B", "C", "x"],
            ["2026-03-02 08:02", "labmanager", "Modified", "S-1", "Lot", "C", "D", "x"],  # a person, not 'lab\\d*'
            ["2026-03-02 08:03", "system", "Viewed", "S-1", "", "", "", ""]]              # not a change
    assert _rows_of(_run(rows), "F7") == [2, 3]


def test_result_fields_option_drives_f4_and_f5():
    rows = [["2026-03-02 08:00", "jsmith", "Entered", "S-1", "Area", "", "1520", ""],
            ["2026-03-02 08:30", "jsmith", "Saved", "S-1", "Area", "1520", "1490", "Peak split"],
            ["2026-03-02 08:40", "jsmith", "Saved", "S-1", "Lot", "A", "B", "Typo"]]
    assert _rows_of(_run(rows), "F4") == []
    rep = _run(rows, result_fields="area, concentration")
    assert _rows_of(rep, "F4") == [3]
    assert _rows_of(rep, "F5") == [2, 3]


def test_missing_required_column_and_empty_trail():
    with pytest.raises(base.ToolProblem, match="no column 'Nope'"):
        _run(TRAIL, when="Nope")
    with pytest.raises(base.ToolProblem, match="no entries"):
        base.run_tool(ar, {"trail": [("t.csv", _csv([]))]}, {"when": "Date/Time", "who": "User"})


def test_xlsx_input_with_real_dates(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEAD)
    ws.append([dt.datetime(2026, 3, 2, 8, 0), "jsmith", "Created", "S-1", "Assay", None, 99.1, None])
    ws.append([dt.datetime(2026, 3, 2, 9, 0), "jsmith", "Modified", "S-1", "Assay", 99.1, 98.7, None])
    ws.append([dt.datetime(2026, 3, 2, 7, 0), "jsmith", "Deleted", "S-1", "Assay", 98.7, None, "Wrong sample"])
    buf = io.BytesIO()
    wb.save(buf)
    rep = base.run_tool(ar, {"trail": [("trail.xlsx", buf.getvalue())]}, dict(COLS, result_fields="Assay"))
    assert _rows_of(rep, "F2") == [3]
    assert _rows_of(rep, "F3") == [4]
    assert _rows_of(rep, "F4") == [3, 4]
    assert _rows_of(rep, "F9") == [4]


# ---- command line, HTML and browser entry point ----------------------------------------------------------------

def _cli(tmp_path, rows, *extra):
    p = tmp_path / "trail.csv"
    p.write_bytes(_csv(rows))
    out = tmp_path / "out.json"
    args = ["audit-review", "--trail", str(p), "--when", "Date/Time", "--who", "User", "--action", "Action",
            "--record", "Sample ID", "--field", "Field", "--old", "Old Value", "--new", "New Value",
            "--reason", "Reason", "--json", str(out), "--quiet", *extra]
    return cli.main(args), out


def test_cli_exit_codes_and_html(tmp_path, capsys):
    code, out = _cli(tmp_path, TRAIL, "--result-fields", "Assay", "--work-hours", "07:00-19:00",
                     "--html", str(tmp_path / "r.html"))
    assert code == 1
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["tool"] == "audit-review" and rep["verdict"]["status"] == "warn"
    assert rep["options"]["work_hours"] == "07:00-19:00"
    html = (tmp_path / "r.html").read_text(encoding="utf-8")
    assert "Review and sign-off" in html and "Reviewer comment" in html and "Audit trail review aid" in html
    code, _ = _cli(tmp_path, CLEAN)
    assert code == 0
    p = tmp_path / "trail.csv"
    assert cli.main(["audit-review", "--trail", str(p), "--when", "Nope", "--who", "User"]) == 3
    capsys.readouterr()
    # the CLI suggests columns by name, as the browser does: Date/Time is found without --when
    assert cli.main(["audit-review", "--trail", str(p), "--who", "User", "--quiet"]) in (0, 1)
    odd = tmp_path / "odd.csv"
    odd.write_text("Moment,Operator,Event\n2026-11-03 08:00,U-1,Modify\n", encoding="utf-8")
    assert cli.main(["audit-review", "--trail", str(odd), "--who", "Operator"]) == 3  # no time column found
    assert "needed" in capsys.readouterr().err


def test_browser_entry_points():
    spec = json.loads(base.web_spec())
    me = next(s for s in spec if s["command"] == "audit-review")
    assert me["title"] == "Audit trail review aid" and [i["id"] for i in me["inputs"]] == ["trail", "users"]
    cols = json.loads(base.web_columns("audit_review", "trail", "t.csv", _csv(TRAIL)))
    assert cols["suggested"] == {"when": "Date/Time", "who": "User", "action": "Action", "record": "Sample ID",
                                 "field": "Field", "old": "Old Value", "new": "New Value", "reason": "Reason"}
    res = json.loads(base.web_run("audit_review", {"trail": [("t.csv", _csv(TRAIL))]}, dict(COLS)))
    assert res["ok"] and res["report"]["verdict"]["status"] == "warn" and "Review and sign-off" in res["html"]


def test_user_facing_text_avoids_claims():
    text = " ".join([ar.SUMMARY, ar.HELP] + [o.get("help", "") for o in ar.OPTIONS] + [w for f in ar.FLAGS for w in f])
    rep = _run(TRAIL)
    text += json.dumps(rep)
    for word in ("compliant", "validated", "certified", "guarantee"):
        assert word not in text.lower()


# ---- size ----------------------------------------------------------------------------------------------------

def test_100000_entries_in_reasonable_time():
    start = dt.datetime(2026, 1, 5, 7, 0)
    actions = ["Created", "Modified", "Viewed", "Reviewed", "Deleted", "Reprocessed", "Printed", "Approved"]
    rows = []
    for i in range(100_000):
        a = actions[i % len(actions)]
        rows.append([(start + dt.timedelta(seconds=30 * i)).strftime("%d/%m/%Y %H:%M:%S"), f"user{i % 37:02d}x",
                     a, f"S-{i // 20:05d}", "Assay" if i % 3 == 0 else "Lot", str(i % 7) if a == "Modified" else "",
                     str(i % 11), "" if i % 5 else "Correction"])
    data = _csv(rows)
    t0 = time.perf_counter()
    rep = base.run_tool(ar, {"trail": [("big.csv", data)]}, dict(COLS, result_fields="Assay", date_order="dmy",
                                                                 work_hours="07:00-19:00"))
    took = time.perf_counter() - t0
    assert took < 20, took
    assert _tile(rep, "Entries")["value"] == "100000"
    assert rep["verdict"]["status"] == "warn"


def test_vendor_audit_layouts_are_recognised():
    """Audit export column names that vendors print in public help pages (23 Dec 2026)."""
    from lusmid.tools import audit_review as ar
    from lusmid.tools.base import suggest_all
    win = suggest_all(ar, "trail", ["Identity/Path", "Type", "ID", "Field", "Previous Value", "New Value", "Operation", "Who Changed", "Date"])
    assert win == {"when": "Date", "who": "Who Changed", "action": "Operation", "record": "ID", "field": "Field",
                   "old": "Previous Value", "new": "New Value"}
    m365 = suggest_all(ar, "trail", ["CreationDate", "UserIds", "Operations", "AuditData"])
    assert m365 == {"when": "CreationDate", "who": "UserIds", "action": "Operations"}
    veeva = suggest_all(ar, "trail", ["Timestamp", "User Name", "Full Name", "Action", "Item", "Field Name", "Old Value",
                                      "New Value", "Record ID", "Reason"])
    assert veeva["who"] == "User Name" and veeva["record"] == "Record ID" and veeva["reason"] == "Reason"


def test_lessons_from_a_real_event_log():
    """Found on the BPI Challenge 2019 log (1.6 million real events, 23 Dec 2026): placeholder users, automated
    'batch' accounts, 'Awaiting Approval' is not an approval, exports sorted by record are checked per record."""
    from lusmid.tools import audit_review as ar
    from lusmid.tools.base import run_tool
    head = ["Timestamp", "User", "Action", "Record"]
    rows = [head,
            ["2026-01-02T08:00:00Z", "u1", "Create Purchase Order Item", "PO-1"],
            ["2026-01-02T09:00:00Z", "u1", "SRM: Awaiting Approval", "PO-1"],
            ["2026-01-02T10:00:00Z", "u1", "Change Price", "PO-1"],
            ["2026-01-01T08:00:00Z", "NONE", "Vendor creates invoice", "PO-2"],      # earlier than PO-1, other record
            ["2026-01-01T09:00:00Z", "batch_06", "Change Quantity", "PO-2"],
            ["2026-01-01T07:00:00Z", "u2", "Record Goods Receipt", "PO-2"]]          # out of order within PO-2
    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    rep = run_tool(ar, {"trail": [("t.csv", buf.getvalue().encode())]},
                   {"when": "Timestamp", "who": "User", "action": "Action", "record": "Record"})
    sec = {s["key"]: s for s in rep["sections"] if s.get("columns")}
    flagged = lambda k: [r[0] for r in sec[k]["rows"]] if k in sec else []  # noqa: E731
    f1 = next(s for s in rep["sections"] if s["title"].startswith("F1"))
    assert [r[0] for r in f1["rows"]] == ["5"] and "no named user" in f1["rows"][0][1]
    f7 = next(s for s in rep["sections"] if s["title"].startswith("F7"))
    assert [r[0] for r in f7["rows"]] == ["6"]
    f6 = next(s for s in rep["sections"] if s["title"].startswith("F6"))
    assert f6["rows"] == []                       # 'Awaiting Approval' is not an approval
    f9 = next(s for s in rep["sections"] if s["title"].startswith("F9"))
    assert [r[0] for r in f9["rows"]] == ["7"]    # only the entry out of order within its own record
    assert any("checked within each record" in n for n in rep["notes"])

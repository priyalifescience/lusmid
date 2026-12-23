"""lusmid reconcile (Data move check): before/after exports of a data transfer, migration or archive.

All data below are made up (fictional batches and results).
"""
import csv
import io
import json
import os
import time

import pytest

from lusmid import cli
from lusmid.tools import base, reconcile as rc

HEAD = ["Batch", "Product", "Assay %", "Released", "Reviewer"]
DATA = [
    ["B-1001", "Tablet A", "99.5", "2026-03-01", "U-01"],
    ["B-1002", "Tablet A", "100.1", "2026-03-04", "U-02"],
    ["B-1003", "Capsule C", "98.7", "2026-03-09", "U-01"],
    ["B-1004", "Capsule C", "101.0", "2026-03-12", "U-03"],
]


def _csv(head, rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows([head] + rows)
    return buf.getvalue().encode("utf-8")


def _run(before, after, **opts):
    return base.run_tool(rc, {"before": [("before.csv", before)], "after": [("after.csv", after)]}, opts)


def _tiles(rep):
    return {t["label"]: t["value"] for t in rep["tiles"]}


def _sec(rep, title):
    return next(s for s in rep["sections"] if s["title"] == title)


def test_metadata_and_cli_wiring():
    assert rc.COMMAND == "reconcile" and rc.TITLE == "Data move check"
    assert [i["id"] for i in rc.INPUTS] == ["before", "after"]
    assert [o["id"] for o in rc.OPTIONS] == ["key", "ignore", "renames", "compare"]
    spec = json.loads(base.web_spec())
    assert any(s["command"] == "reconcile" for s in spec)
    assert base.suggest_all(rc, "before", HEAD) == {"key": ["Batch"]}


def test_identical_exports_pass_also_reordered():
    b = _csv(HEAD, DATA)
    rep = _run(b, b, key="Batch")
    assert rep["verdict"]["status"] == "pass"
    t = _tiles(rep)
    assert (t["Rows before"], t["Rows after"], t["Records missing after the move"], t["Records added"],
            t["Records changed"], t["Columns lost"], t["Columns added"], t["Columns now empty"]) == \
        ("4", "4", "0", "0", "0", "0", "0", "0")
    fp = _sec(rep, "Dataset fingerprint")["rows"]
    assert fp[0][3] == fp[1][3]
    # rows reversed and columns in another order: still a pass, with an order note
    order = [4, 2, 0, 3, 1]
    shuffled = _csv([HEAD[i] for i in order], [[r[i] for i in order] for r in reversed(DATA)])
    rep2 = _run(b, shuffled, key="Batch")
    assert rep2["verdict"]["status"] == "pass", rep2["verdict"]
    assert "row order differs" in rep2["verdict"]["text"]
    assert "different order" in _sec(rep2, "Order")["text"]
    assert any("columns are in a different order" in n for n in rep2["notes"])
    assert _sec(rep2, "Dataset fingerprint")["rows"][1][3] == fp[0][3]  # same set of rows, same fingerprint
    assert _run(b, shuffled)["verdict"]["status"] == "pass"  # also without a key


def test_missing_added_and_changed_records():
    after = [list(r) for r in DATA]
    after[0][2] = "99.6"                                # B-1001 assay changed
    after[2][4] = "U-09"                                # B-1003 reviewer changed
    after[2][3] = "2026-03-10"                          # ... and date changed
    del after[1]                                        # B-1002 lost
    after.append(["B-1005", "Tablet A", "99.9", "2026-03-15", "U-02"])
    after.append(["B-1006", "Tablet A", "99.8", "2026-03-16", "U-02"])
    rep = _run(_csv(HEAD, DATA), _csv(HEAD, after), key="Batch")
    assert rep["verdict"]["status"] == "fail"
    assert "1 record missing, 2 records added, 2 records changed" in rep["verdict"]["text"]
    t = _tiles(rep)
    assert (t["Records missing after the move"], t["Records added"], t["Records changed"]) == ("1", "2", "2")
    assert _sec(rep, "Records missing after the move")["rows"] == [["B-1002", "2", ""]]
    assert [r[0] for r in _sec(rep, "Records added")["rows"]] == ["B-1005", "B-1006"]
    ch = _sec(rep, "Changed values")
    assert ch["rows_total"] == 3
    assert ch["rows"] == [["B-1001", "Assay %", "99.5", "99.6"],
                          ["B-1003", "Released", "2026-03-09", "2026-03-10"],
                          ["B-1003", "Reviewer", "U-01", "U-09"]]
    per = {r[0]: r[1] for r in _sec(rep, "Changes per column")["rows"]}
    assert per == {"Assay %": "1", "Released": "1", "Reviewer": "1"}
    fp = _sec(rep, "Dataset fingerprint")["rows"]
    assert fp[0][3] != fp[1][3]
    html = base.render_html(rep)
    assert "Review and sign-off" in html and "Reviewed by (name)" in html and "B-1002" in html
    text = base.render_text(rep)
    assert "FAIL" in text and "Changed values" in text


def test_column_lost_added_renamed_and_now_empty():
    head = ["Batch", "Product", "Assay %", "Released", "Reviewer"]
    after_head = ["Batch", "Product name", "Assay %", "Released", "Site"]  # Reviewer lost, Site added, renamed Product
    after = [[r[0], r[1], r[2], r[3], "IE-1"] for r in DATA]
    rep = _run(_csv(head, DATA), _csv(after_head, after), key="Batch")
    t = _tiles(rep)
    assert (t["Columns lost"], t["Columns added"]) == ("2", "2")  # Product and Reviewer lost; Product name, Site added
    assert rep["verdict"]["status"] == "fail" and "2 columns lost" in rep["verdict"]["text"]
    cols = {(r[0], r[1]) for r in _sec(rep, "Columns")["rows"]}
    assert {("Product", "lost"), ("Reviewer", "lost"), ("Product name", "added"), ("Site", "added")} <= cols
    rep = _run(_csv(head, DATA), _csv(after_head, after), key="Batch", renames="Product=Product name")
    t = _tiles(rep)
    assert (t["Columns lost"], t["Columns added"], t["Records changed"]) == ("1", "1", "0")
    assert ("Product", "renamed") in {(r[0], r[1]) for r in _sec(rep, "Columns")["rows"]}
    rep = _run(_csv(head, DATA), _csv(after_head, after), key="Batch", renames="Product=Product name",
               ignore="Reviewer,Site")
    assert rep["verdict"]["status"] == "pass", rep["verdict"]
    assert "left out" in rep["verdict"]["text"] and "renamed" in rep["verdict"]["text"]
    # only an added column: warn
    plus = _csv(HEAD + ["Site"], [r + ["IE-1"] for r in DATA])
    rep = _run(_csv(HEAD, DATA), plus, key="Batch")
    assert rep["verdict"]["status"] == "warn" and "Site" in rep["verdict"]["text"]
    # a column emptied by the move (audit trail field dropped)
    emptied = _csv(HEAD, [r[:4] + [""] for r in DATA])
    rep = _run(_csv(HEAD, DATA), emptied, key="Batch")
    assert _tiles(rep)["Columns now empty"] == "1"
    assert rep["verdict"]["status"] == "fail" and "1 column now empty" in rep["verdict"]["text"]
    row = next(r for r in _sec(rep, "Columns")["rows"] if r[1] == "now empty")
    assert row[0] == "Reviewer" and "4 rows" in row[2]


def test_renamed_key_and_bad_renames():
    after = _csv(["Lot"] + HEAD[1:], DATA)
    rep = _run(_csv(HEAD, DATA), after, key="Batch", renames="Batch=Lot")
    assert rep["verdict"]["status"] == "pass"
    for bad in ("Batch", "Batch=Nope", "Nope=Lot", "Batch=Lot; Batch=Lot"):
        with pytest.raises(base.ToolProblem):
            _run(_csv(HEAD, DATA), after, key="Batch", renames=bad)
    with pytest.raises(base.ToolProblem, match="not in the after file"):
        _run(_csv(HEAD, DATA), after, key="Batch")


def test_ignore_columns():
    head = HEAD + ["Exported at"]
    b = _csv(head, [r + ["2026-12-01T09:00"] for r in DATA])
    a = _csv(head, [r + ["2026-12-20T15:30"] for r in DATA])
    assert _run(b, a, key="Batch")["verdict"]["status"] == "fail"
    rep = _run(b, a, key="Batch", ignore="Exported at")
    assert rep["verdict"]["status"] == "pass"
    assert any("Left out of the comparison: Exported at" in n for n in rep["notes"])
    assert _sec(rep, "Dataset fingerprint")["rows"][0][3] == _sec(rep, "Dataset fingerprint")["rows"][1][3]
    # an ignored column that exists only in the after file
    rep = _run(_csv(HEAD, DATA), a, key="Batch", ignore="Exported at")
    assert rep["verdict"]["status"] == "pass"
    with pytest.raises(base.ToolProblem, match="either file"):
        _run(b, a, key="Batch", ignore="Nope")
    with pytest.raises(base.ToolProblem, match="both the key"):
        _run(b, a, key="Batch", ignore="Batch")


def test_values_mode():
    after = [list(r) for r in DATA]
    after[3][2] = "101"        # 101.0 -> 101
    after[0][2] = "9.95e1"     # 99.5 -> 9.95e1
    a = _csv(HEAD, after)
    exact = _run(_csv(HEAD, DATA), a, key="Batch")
    assert exact["verdict"]["status"] == "fail" and _tiles(exact)["Records changed"] == "2"
    assert any("same number written differently" in n for n in exact["notes"])
    vals = _run(_csv(HEAD, DATA), a, key="Batch", compare="values")
    assert vals["verdict"]["status"] == "pass", vals["verdict"]
    assert any("2 cells differ only in how a number is written" in n for n in vals["notes"])
    assert _sec(vals, "Dataset fingerprint")["rows"][0][3] == _sec(vals, "Dataset fingerprint")["rows"][1][3]
    # leading zeros, decimal commas and real differences stay differences
    for b_val, a_val in (("007", "7"), ("1,0", "1"), ("0.1", "0.10000000000000001"), ("2026-03-01", "01/03/2026")):
        bb = _csv(["ID", "V"], [["X1", b_val]])
        aa = _csv(["ID", "V"], [["X1", a_val]])
        assert _run(bb, aa, key="ID", compare="values")["verdict"]["status"] == "fail", (b_val, a_val)
    assert rc.number_key("1.0") == rc.number_key("1") == rc.number_key("1e0") == rc.number_key("+1.000")
    assert rc.number_key("1e3") == rc.number_key("1000")
    assert rc.number_key("-0.0") == rc.number_key("0")
    assert rc.number_key("1.00000000000000000000000000001") != rc.number_key("1")  # no rounding
    assert rc.number_key("ABC") == "ABC"
    assert rc.number_key("1e3") == "1000" and rc.number_key("99.50") == "99.5" and rc.number_key("1.5E-3") == "0.0015"
    assert rc.number_key("1e60") == rc.number_key("1" + "0" * 60) == "1e60"
    for v in ("99.5", "-12", "0.001", "1000", "R-1001", "2026-03-01"):
        assert rc.number_key(v) == v  # canonical text is kept as it is
    # without a key: rows equal only as numbers match in values mode
    bb = _csv(HEAD, DATA)
    aa = _csv(HEAD, [r[:2] + [r[2].replace("101.0", "101")] + r[3:] for r in DATA])
    assert _run(bb, aa)["verdict"]["status"] == "fail"
    nk = _run(bb, aa, compare="values")
    assert nk["verdict"]["status"] == "pass" and any("differ only in how a number is written" in n for n in nk["notes"])


def test_values_mode_matches_key_written_as_number():
    b = _csv(["Sample", "Result"], [["1001", "5.0"], ["1002", "6.0"]])
    a = _csv(["Sample", "Result"], [["1001.0", "5"], ["1002.0", "6"]])
    assert _run(b, a, key="Sample")["verdict"]["status"] == "fail"
    assert _run(b, a, key="Sample", compare="values")["verdict"]["status"] == "pass"


def test_no_key_multiset():
    b = _csv(HEAD, DATA + [DATA[0]])                 # one row twice
    a = _csv(HEAD, [DATA[2], DATA[0], DATA[3], DATA[1], DATA[0]])
    rep = _run(b, a)
    assert rep["verdict"]["status"] == "pass" and "row order differs" in rep["verdict"]["text"]
    assert _tiles(rep)["Records changed"] == "-"
    a2 = _csv(HEAD, [DATA[2], DATA[0], DATA[3], ["B-1002", "Tablet A", "100.2", "2026-03-04", "U-02"]])
    rep = _run(b, a2)
    assert rep["verdict"]["status"] == "fail"
    t = _tiles(rep)
    assert (t["Rows missing after the move"], t["Rows added"]) == ("2", "1")
    miss = _sec(rep, "Rows missing after the move")
    assert miss["columns"] == ["Data row before"] + HEAD
    assert sorted(r[0] for r in miss["rows"]) == ["2", "5"]  # B-1002 (changed) and the second copy of B-1001
    assert _sec(rep, "Rows added")["rows"] == [["4", "B-1002", "Tablet A", "100.2", "2026-03-04", "U-02"]]


def test_duplicate_keys():
    b = _csv(HEAD, DATA + [["B-1004", "Capsule C", "101.0", "2026-03-12", "U-04"]])
    rep = _run(b, b, key="Batch")
    assert rep["verdict"]["status"] == "pass"
    dup = _sec(rep, "Duplicate keys")
    assert dup["status"] == "warn" and dup["rows"] == [["B-1004", "2", "2"]]
    assert any("used more than once" in n for n in rep["notes"])
    # after the move one of the two B-1004 rows is gone: a missing row, flagged as a duplicate-key row
    rep = _run(b, _csv(HEAD, DATA), key="Batch")
    assert rep["verdict"]["status"] == "fail"
    assert _tiles(rep)["Records missing after the move"] == "1"
    assert _sec(rep, "Records missing after the move")["rows"] == [["B-1004", "5", "key used more than once; whole rows compared"]]
    # a record duplicated by the move
    rep = _run(_csv(HEAD, DATA), _csv(HEAD, DATA + [DATA[0]]), key="Batch")
    assert rep["verdict"]["status"] == "fail" and _tiles(rep)["Records added"] == "1"
    assert _sec(rep, "Duplicate keys")["rows"] == [["B-1001", "1", "2"]]
    # a key that does not name records stops the check
    with pytest.raises(base.ToolProblem, match="does not name each record"):
        _run(_csv(HEAD, DATA), _csv(HEAD, DATA), key="Product")
    with pytest.raises(base.ToolProblem, match="empty in every row"):
        _run(_csv(["ID", "V"], [["", "1"]]), _csv(["ID", "V"], [["", "1"]]), key="ID")
    # two key columns together
    assert _run(_csv(HEAD, DATA), _csv(HEAD, DATA), key="Product,Batch")["verdict"]["status"] == "pass"


def test_csv_and_xlsx_give_the_same_result(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    import datetime as dt
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEAD)
    for r in DATA:
        ws.append([r[0], r[1], float(r[2]), dt.datetime.strptime(r[3], "%Y-%m-%d"), r[4]])
    p = tmp_path / "after.xlsx"
    wb.save(p)
    x = p.read_bytes()
    from_csv = base.run_tool(rc, {"before": [("b.csv", _csv(HEAD, DATA))], "after": [("a.csv", _csv(HEAD, DATA))]},
                             {"key": "Batch", "compare": "values"})
    from_xlsx = base.run_tool(rc, {"before": [("b.csv", _csv(HEAD, DATA))], "after": [("a.xlsx", x)]},
                              {"key": "Batch", "compare": "values"})
    assert from_xlsx["verdict"]["status"] == from_csv["verdict"]["status"] == "pass"
    assert from_xlsx["tiles"] == from_csv["tiles"]
    assert _sec(from_xlsx, "Dataset fingerprint")["rows"][1][3] == _sec(from_csv, "Dataset fingerprint")["rows"][1][3]
    # exact mode shows the number written differently (101.0 in the CSV, 101 from Excel)
    exact = base.run_tool(rc, {"before": [("b.csv", _csv(HEAD, DATA))], "after": [("a.xlsx", x)]}, {"key": "Batch"})
    assert exact["verdict"]["status"] == "fail"
    assert _sec(exact, "Changed values")["rows"] == [["B-1004", "Assay %", "101.0", "101"]]


def test_cli_exit_codes(tmp_path, capsys):
    p1, p2, p3 = tmp_path / "before.csv", tmp_path / "after.csv", tmp_path / "after_bad.csv"
    p1.write_bytes(_csv(HEAD, DATA))
    p2.write_bytes(_csv(HEAD, list(reversed(DATA))))
    p3.write_bytes(_csv(HEAD, DATA[:3]))
    out = tmp_path / "rep.json"
    html = tmp_path / "rep.html"
    assert cli.main(["reconcile", "--before", str(p1), "--after", str(p2), "--key", "Batch", "--json", str(out)]) == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["tool"] == "reconcile" and rep["verdict"]["status"] == "pass"
    assert [i["role"] for i in rep["inputs"]] == ["before", "after"]
    assert cli.main(["reconcile", "--before", str(p1), "--after", str(p3), "--key", "Batch", "--json", str(out),
                     "--html", str(html)]) == 1
    assert json.loads(out.read_text(encoding="utf-8"))["verdict"]["status"] == "fail"
    assert "Review and sign-off" in html.read_text(encoding="utf-8")
    assert cli.main(["reconcile", "--before", str(p1), "--after", str(p2), "--key", "Lot number"]) == 3
    assert "no column 'Lot number'" in capsys.readouterr().err
    assert cli.main(["reconcile", "--before", str(p1), "--after", str(p3), "--compare", "values", "--quiet"]) == 1


def test_user_text_has_no_forbidden_words():
    rep = _run(_csv(HEAD, DATA), _csv(HEAD, DATA[1:] + [["B-9", "X", "1", "2026-01-01", "U"]]), key="Batch")
    blob = json.dumps(rep).lower() + json.dumps(base.web_spec()).lower() + rc.HELP.lower()
    for w in ("compliant", "validated", "certified", "guarantee"):
        assert w not in blob, w


def test_performance_100k_rows():
    head = ["Record ID"] + [f"Field {j}" for j in range(29)]
    rows = [[f"R{i:07d}"] + [f"{(i * 31 + j) % 9973}.{j}" for j in range(29)] for i in range(100_000)]
    after = [list(r) for r in rows]
    after[500][7] = "changed"
    del after[99_000]
    b, a = _csv(head, rows), _csv(head, after)
    t0 = time.perf_counter()
    rep = _run(b, a, key="Record ID", compare="values")
    took = time.perf_counter() - t0
    assert took < 20, took
    t = _tiles(rep)
    assert (t["Rows before"], t["Records missing after the move"], t["Records changed"]) == ("100000", "1", "1")

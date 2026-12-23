"""lusmid testdata: AI test data check. All data below is made up (fictional batches, products and results)."""
import csv
import io
import json
import math
import os
import time

import pytest

from lusmid import cli
from lusmid.tools import base, testdata as td

HEAD = ["Batch", "Product", "Strength", "Assay", "Result", "Sample date"]


def _csv(rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(rows)
    return buf.getvalue().encode("utf-8")


def _rows(prefix, n, product="Tabletin", start_day=1, month=1, result=None):
    out = []
    for i in range(n):
        day = (start_day + i) % 28 + 1
        out.append([f"{prefix}{i:05d}", product, "10 mg", f"{98 + (i % 30) / 10:.1f}",
                    result or ("Pass" if i % 10 else "Fail"), f"2026-{month:02d}-{day:02d}"])
    return out


def _run(train, test, validation=None, **opts):
    inputs = {"train": [("train.csv", _csv([HEAD] + train))], "test": [("test.csv", _csv([HEAD] + test))]}
    if validation is not None:
        inputs["validation"] = [("validation.csv", _csv([HEAD] + validation))]
    return base.run_tool(td, inputs, opts)


def _sec(rep, key):
    return next((s for s in rep["sections"] if s["key"] == key), None)


def _tile(rep, label):
    return next(t for t in rep["tiles"] if t["label"] == label)


# ---- statistics ---------------------------------------------------------------------------------------------

def test_min_rows_hand_calculated():
    assert td.min_rows(0.9, 0.05, 1.960) == 139          # 1.96^2 * 0.09 / 0.0025 = 138.3
    assert td.min_rows(0.9, 0.05, 1.645) == 98           # 97.4
    assert td.min_rows(0.9, 0.05, 2.576) == 239          # 238.9
    assert td.min_rows(0.5, 0.05, 1.960) == 385          # 384.2
    assert td.min_rows(0.95, 0.02, 1.960) == 457         # 456.2


def test_wilson_half_width_sanity():
    z = 1.96
    hw = td.wilson_half_width(0.9, 139, z)
    assert 0.045 < hw < 0.052                            # close to the 0.05 margin the size was planned for
    assert td.wilson_half_width(0.9, 1000, z) < td.wilson_half_width(0.9, 100, z)
    assert td.wilson_half_width(0.9, 0, z) is None
    # very large n: the Wilson half-width approaches the normal one
    assert math.isclose(td.wilson_half_width(0.9, 10 ** 7, z), z * math.sqrt(0.09 / 10 ** 7), rel_tol=1e-3)


# ---- verdicts -----------------------------------------------------------------------------------------------

def test_clean_split_passes():
    train = _rows("TR", 400)
    test = _rows("TE", 200, start_day=0, month=6)
    rep = _run(train, test, key="Batch", group="Product", label="Result", date="Sample date")
    assert rep["verdict"]["status"] == "pass", rep["verdict"]
    assert "does not prove independence" in rep["verdict"]["text"]
    assert _tile(rep, "Rows shared training-test")["value"] == "0"
    assert _tile(rep, "IDs shared with test")["value"] == "0"
    assert _tile(rep, "Smallest subgroup vs minimum")["value"] == "200 / 139"
    assert base.exit_code(rep) == 0
    for word in ("compliant", "validated", "certified", "guarantee", "proves"):
        assert word not in json.dumps(rep).lower()


def test_row_overlap_fails_with_right_rows():
    train = _rows("TR", 300)
    test = _rows("TE", 200, month=6)
    test[4] = list(train[10])
    test[150] = list(train[20])
    rep = _run(train, test)
    assert rep["verdict"]["status"] == "fail"
    assert "2 test rows also in the training data" in rep["verdict"]["text"]
    sec = _sec(rep, "rows_train_test")
    assert sec["status"] == "fail" and sec["rows_total"] == 2
    assert sec["rows"][0][:2] == ["5", "11"] and sec["rows"][1][:2] == ["151", "21"]
    assert sec["rows"][0][2].startswith("TR00010 | Tabletin")
    assert _tile(rep, "Rows shared training-test")["value"] == "2"


def test_spaces_are_trimmed_before_comparing():
    train = _rows("TR", 50)
    test = _rows("TE", 150, month=6)
    test[0] = [" " + c + " " for c in train[3]]
    assert _run(train, test)["verdict"]["status"] == "fail"


def test_entity_overlap_fails():
    train = _rows("TR", 300)
    test = _rows("TE", 200, month=6)
    test[7][0] = "TR00042"          # same batch, different measurements: not an exact row copy
    test[7][3] = "77.7"
    rep = _run(train, test, key="Batch")
    assert _sec(rep, "rows_train_test") is None
    assert rep["verdict"]["status"] == "fail"
    shared = _sec(rep, "ids_shared")
    assert shared["rows"][0][:3] == ["Batch", "TR00042", "Training and test"]
    assert _tile(rep, "IDs shared with test")["value"] == "1"


def test_combined_key_checked():
    train = _rows("TR", 200)
    test = _rows("TE", 200, month=6)
    rep = _run(train, test, key="Batch,Product")
    ids = _sec(rep, "ids_overlap")
    labels = [r[0] for r in ids["rows"]]
    assert "Batch + Product" in labels
    prod = [r for r in ids["rows"] if r[0] == "Product"][0]
    assert prod[3] == "FAIL"        # every key column is checked on its own too
    assert rep["verdict"]["status"] == "fail"


def test_ignore_column_still_detects_copies():
    # Decision: left-out columns are not compared, so rows that differ only there are still the same row.
    head = HEAD + ["Split"]
    train = [r + ["train"] for r in _rows("TR", 200)]
    test = [r + ["test"] for r in _rows("TE", 200, month=6)]
    test[0] = train[5][:-1] + ["test"]
    mk = lambda rows, n: [(n, _csv([head] + rows))]
    inputs = {"train": mk(train, "train.csv"), "test": mk(test, "test.csv")}
    assert base.run_tool(td, inputs, {})["verdict"]["status"] == "pass"
    rep = base.run_tool(td, inputs, {"ignore": "Split"})
    assert rep["verdict"]["status"] == "fail"
    assert _sec(rep, "rows_train_test")["rows_total"] == 1


def test_label_shift_and_unseen_labels():
    train = _rows("TR", 300, result="Pass")
    for r in train[:30]:
        r[4] = "Fail"
    test = _rows("TE", 200, month=6, result="Pass")
    for r in test[:80]:
        r[4] = "Fail"
    test[100][4] = "OOS"
    rep = _run(train, test, label="Result")
    sec = _sec(rep, "labels")
    assert sec["status"] == "warn"
    assert any("never in training: OOS" in i for i in sec["items"])
    assert any("'Fail'" in i and "+0.300" in i for i in sec["items"])
    fail_row = [r for r in sec["rows"] if r[0] == "Fail"][0]
    assert fail_row[1:5] == ["30", "0.100", "80", "0.400"]
    assert rep["verdict"]["status"] == "warn"


def test_subgroup_minimum_and_missing_groups():
    train = _rows("TR", 300) + _rows("TS", 100, product="Capsulex") + _rows("TT", 50, product="Syrupa")
    test = _rows("TE", 200, month=6) + _rows("TF", 40, product="Capsulex", month=6)
    rep = _run(train, test, group="Product")
    sec = _sec(rep, "subgroup_sizes")
    assert sec["status"] == "warn"
    caps = [r for r in sec["rows"] if r[0] == "Capsulex"][0]
    assert caps[1] == "40" and caps[3] == "139" and caps[5] == "Below minimum (short by 99)"
    assert caps[4] == f"{td.wilson_half_width(0.9, 40, 1.96):.3f}"
    assert any("Syrupa" in i for i in sec["items"])
    assert _tile(rep, "Smallest subgroup vs minimum")["value"] == "40 / 139"
    rep99 = _run(train, test, group="Product", confidence="99", expected="0.95", margin="0.02")
    caps = [r for r in _sec(rep99, "subgroup_sizes")["rows"] if r[0] == "Capsulex"][0]
    assert caps[3] == str(math.ceil(2.576 ** 2 * 0.95 * 0.05 / 0.02 ** 2))


def test_small_test_set_warns_without_group():
    rep = _run(_rows("TR", 300), _rows("TE", 50, month=6))
    assert rep["verdict"]["status"] == "warn"
    assert _tile(rep, "Test rows vs minimum")["value"] == "50 / 139"


def test_generated_flag():
    head = HEAD + ["Synthetic"]
    train = [r + ["no"] for r in _rows("TR", 200)]
    test = [r + [("Yes" if i < 3 else "augmented" if i == 3 else "0")] for i, r in enumerate(_rows("TE", 200, month=6))]
    inputs = {"train": [("a.csv", _csv([head] + train))], "test": [("b.csv", _csv([head] + test))]}
    rep = base.run_tool(td, inputs, {"generated": "Synthetic"})
    assert _tile(rep, "Generated rows in test")["value"] == "4"
    assert _sec(rep, "generated_rows")["status"] == "warn"
    assert rep["verdict"]["status"] == "warn"


def test_time_split_warns_and_reports_ranges():
    train = _rows("TR", 200, month=3)
    test = _rows("TE", 200, month=6)
    test[0][5] = "2026-02-01"
    test[1][5] = "15/03/2026"
    rep = _run(train, test, date="Sample date")
    sec = _sec(rep, "time_split")
    assert sec["status"] == "warn"
    assert "day first" in sec["text"]
    assert any(i.startswith("2 test rows are dated before") and "random split" in i for i in sec["items"])
    tr = [r for r in sec["rows"] if r[0] == "Training"][0]
    assert tr[1] == "2026-03-01" and tr[2] == "2026-03-28"


def test_time_split_unclear_dates_reported():
    train = _rows("TR", 200, month=3)
    test = _rows("TE", 200, month=6)
    test[0][5] = "03/04/2026"
    test[1][5] = "not recorded"
    rep = _run(train, test, date="Sample date")
    bad = _sec(rep, "dates_unread")
    assert bad["rows_total"] == 2
    assert bad["rows"][0][:3] == ["Test", "1", "03/04/2026"]


def test_validation_set_paths():
    train = _rows("TR", 300)
    val = _rows("VA", 150, month=4)
    test = _rows("TE", 200, month=6)
    rep = _run(train, test, val, key="Batch")
    assert rep["verdict"]["status"] == "pass" and "or validation" in rep["verdict"]["text"]
    assert _tile(rep, "Rows: validation")["value"] == "150"
    # train-validation overlap is reported for review but does not fail
    val2 = [list(r) for r in val]
    val2[0] = list(train[0])
    rep = _run(train, test, val2, key="Batch")
    assert rep["verdict"]["status"] == "pass"
    assert _sec(rep, "rows_train_validation")["status"] == "info"
    # validation-test overlap fails, rows and IDs
    test2 = [list(r) for r in test]
    test2[9] = list(val[2])
    rep = _run(train, test2, val, key="Batch")
    assert rep["verdict"]["status"] == "fail"
    assert "test rows also in the validation data" in rep["verdict"]["text"]
    assert _sec(rep, "rows_validation_test")["rows"][0][:2] == ["10", "3"]
    assert any(r[1] == "Validation and test" and r[3] == "FAIL" for r in _sec(rep, "ids_overlap")["rows"])


def test_column_differences_warn():
    train = _rows("TR", 300)
    test = _rows("TE", 200, month=6)
    inputs = {"train": [("a.csv", _csv([HEAD + ["Operator"]] + [r + ["OP1"] for r in train]))],
              "test": [("b.csv", _csv([HEAD] + test))]}
    rep = base.run_tool(td, inputs, {})
    sec = _sec(rep, "columns")
    assert sec["status"] == "warn" and "In training but not in test: Operator" in sec["items"]
    assert rep["verdict"]["status"] == "warn"
    # rows still compared on the shared columns
    test[0] = list(train[0])
    inputs["test"] = [("b.csv", _csv([HEAD] + test))]
    assert base.run_tool(td, inputs, {})["verdict"]["status"] == "fail"


def test_repeats_inside_test_are_info():
    test = _rows("TE", 200, month=6)
    test[1] = list(test[0])
    rep = _run(_rows("TR", 300), test)
    sec = _sec(rep, "rows_test_repeats")
    assert sec["status"] == "info" and sec["rows"][0][0] == "1, 2"
    assert rep["verdict"]["status"] == "pass"


def test_unknown_column_is_a_usage_problem():
    with pytest.raises(base.ToolProblem):
        _run(_rows("TR", 10), _rows("TE", 10), key="Lot")


def test_xlsx_input():
    openpyxl = pytest.importorskip("openpyxl")

    def book(rows):
        wb = openpyxl.Workbook()
        ws = wb.active
        for r in rows:
            ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    train = _rows("TR", 200)
    test = _rows("TE", 200, month=6)
    test[3] = list(train[3])
    rep = base.run_tool(td, {"train": [("train.xlsx", book([HEAD] + train))],
                             "test": [("test.xlsx", book([HEAD] + test))]}, {"key": "Batch"})
    assert rep["verdict"]["status"] == "fail"
    assert _sec(rep, "rows_train_test")["rows"][0][:2] == ["4", "4"]


# ---- command line and HTML ----------------------------------------------------------------------------------

def test_cli_exit_codes(tmp_path):
    a, b, c = tmp_path / "train.csv", tmp_path / "test.csv", tmp_path / "bad_test.csv"
    train, test = _rows("TR", 300), _rows("TE", 200, month=6)
    a.write_bytes(_csv([HEAD] + train))
    b.write_bytes(_csv([HEAD] + test))
    test[0] = list(train[0])
    c.write_bytes(_csv([HEAD] + test))
    out = tmp_path / "r.json"
    assert cli.main(["testdata", "--train", str(a), "--test", str(b), "--key", "Batch", "--group", "Product",
                     "--json", str(out), "--quiet"]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["verdict"]["status"] == "pass"
    assert cli.main(["testdata", "--train", str(a), "--test", str(c), "--key", "Batch", "--group", "Product",
                     "--json", str(out), "--quiet"]) == 1
    assert json.loads(out.read_text(encoding="utf-8"))["verdict"]["status"] == "fail"
    assert cli.main(["testdata", "--train", str(a), "--test", str(b), "--key", "NoSuchColumn", "--quiet"]) == 3
    assert cli.main(["testdata", "--train", str(a), "--test", str(tmp_path / "missing.csv"), "--quiet"]) == 3
    assert cli.main(["testdata", "--train", str(a), "--test", str(b), "--margin", "0.9", "--quiet"]) == 3


def test_html_has_sign_off_block():
    test = _rows("TE", 200, month=6)
    test[0] = _rows("TR", 1)[0]
    rep = _run(_rows("TR", 300), test, key="Batch")
    page = base.render_html(rep)
    assert "Review and sign-off" in page and "Reviewed by (name)" in page
    assert "AI test data check" in page and "<script" not in page.lower()


def test_web_spec_lists_tool():
    spec = json.loads(base.web_spec())
    me = [s for s in spec if s["command"] == "testdata"][0]
    assert [i["id"] for i in me["inputs"]] == ["train", "test", "validation"]
    sug = base.suggest_all(td, "test", HEAD + ["Synthetic"])
    assert sug["key"] == ["Batch"] and sug["group"] == "Product" and sug["label"] == "Result"
    assert sug["date"] == "Sample date" and sug["generated"] == "Synthetic"


# ---- performance --------------------------------------------------------------------------------------------

def test_performance_100k_rows():
    train = _rows("TR", 100_000)
    test = _rows("TE", 100_000, month=6)
    for i in range(0, 100_000, 7):
        test[i][1] = "Capsulex"
    t0 = time.perf_counter()
    rep = _run(train, test, key="Batch", group="Product", label="Result", date="Sample date")
    took = time.perf_counter() - t0
    assert rep["verdict"]["status"] == "pass"
    assert took < 20, took

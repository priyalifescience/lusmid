"""P51 scale and formats, fast subset (scripts/scale_check.py runs 10^4 to 10^6 rows; results in
build/SCALE_RESULTS.md). Small packages (10^3 to 10^4 rows) built in tmp_path by tests/helpers_p51.py:
Parquet-only packages at Levels 1 to 3, several data tables, paths with spaces and non-ASCII, the same report
content hash from two paths and two hash seeds, and one regression test per P51 fix. FICTIONAL data only; a
self-check result, not a certification."""
import json
import os
import shutil
import subprocess
import sys
import tracemalloc

import pytest

import helpers_p51 as hp
from lusmid import level2, tables
from lusmid.checks import p1_tables
from lusmid.cli import validate
from lusmid.package import load

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ODD = os.path.join("Prüf daten", "ünïcødé 数据")


def statuses(rep):
    by = {}
    for c in rep["checks"]:
        by.setdefault(c["status"], []).append(c["id"])
    return by


def clean(rep):
    by = statuses(rep)
    return not by.get("fail") and not by.get("warn")


def table_formats(folder):
    pkg = load(folder)
    return sorted({str(r.get("path")).rsplit(".", 1)[-1] for r in pkg.resources if tables.is_table(r)})


@pytest.fixture(scope="module")
def l3_parquet(tmp_path_factory):
    return hp.make_l3(str(tmp_path_factory.mktemp("l3pq") / "pkg"), 960, "parquet")


# ---- Parquet-only packages ---------------------------------------------------------------------------------------

def test_parquet_only_level_1(tmp_path):
    hp.make_l1(str(tmp_path / "pkg"), 2000, "parquet")
    assert table_formats(str(tmp_path / "pkg")) == ["parquet"]
    rep, code = validate(str(tmp_path / "pkg"), quiet=True)
    assert code == 0 and rep["level_confirmed"] == 1 and clean(rep), statuses(rep)


def test_parquet_only_level_2(tmp_path):
    hp.make_l2(str(tmp_path / "pkg"), 2000, "parquet")
    assert table_formats(str(tmp_path / "pkg")) == ["parquet"]
    rep, code = validate(str(tmp_path / "pkg"), quiet=True)
    assert code == 0 and rep["level_confirmed"] == 2 and clean(rep), statuses(rep)


@pytest.mark.parametrize("level", ["1", "2", "3"])
def test_parquet_only_level_3_package_at_each_level(l3_parquet, level):
    assert table_formats(l3_parquet.root) == ["parquet"]  # data table and code list
    rep, code = validate(l3_parquet.root, level=level, quiet=True, qms_index=l3_parquet.qms_index)
    assert code == 0 and clean(rep), statuses(rep)
    assert rep["level_confirmed"] == min(int(level), 2)  # R4-17: Level 3 is advisory in 0.1
    if level == "3":
        assert rep["level3"]["would_confirm"] is True


# ---- several data tables -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fmt", ["csv", "parquet", "mixed"])
def test_several_data_tables(tmp_path, fmt):
    hp.make_multi(str(tmp_path / "pkg"), 1500, fmt)
    pkg = load(str(tmp_path / "pkg"))
    assert sum(1 for r in pkg.resources if tables.is_table(r)) == 3
    rep, code = validate(str(tmp_path / "pkg"), quiet=True)
    assert code == 0 and rep["level_confirmed"] == 1 and clean(rep), statuses(rep)


def _rewrite_qc(folder, change):
    """Change data/qc_results.csv of a multi-table package and fix its bytes and hash in the descriptor."""
    p = os.path.join(folder, "data", "qc_results.csv")
    with open(p, encoding="utf-8", newline="") as f:
        text = f.read()
    text = change(text)
    b = text.encode("utf-8")
    with open(p, "wb") as f:
        f.write(b)
    dp = os.path.join(folder, "datapackage.json")
    with open(dp, encoding="utf-8") as f:
        desc = json.load(f)
    r = next(r for r in desc["resources"] if r["name"] == "qc_results")
    r["bytes"], r["hash"] = len(b), "sha256:" + hp.h1.sha(b)
    with open(dp, "w", encoding="utf-8") as f:
        json.dump(desc, f, indent=2, ensure_ascii=False)


def test_dp_02_keeps_foreign_key_columns_only(tmp_path):
    """P51 fix (p1_tables.dp_02): parsed columns are dropped after each table unless a foreign key reads them. The
    foreign keys between tables and the primary keys of every table are still checked."""
    folder = str(tmp_path / "pkg")
    hp.make_multi(folder, 1000, "csv")
    assert p1_tables._fk_columns(load(folder)) == {("qc_results", "batch_id"), ("batches", "batch_id"),
                                                   ("qc_results", "test_code"), ("test_codes", "code")}
    _rewrite_qc(folder, lambda t: t.replace("QC-0000002,FX-0000008,", "QC-0000002,FX-9999999,", 1)
                .replace("QC-0000003,", "QC-0000001,", 1))
    rep, code = validate(folder, quiet=True)
    dp02 = next(c for c in rep["checks"] if c["id"] == "P1-DP-02")
    msgs = " | ".join(f["message"] for f in dp02["findings"])
    assert dp02["status"] == "fail" and "['FX-9999999'] not found in batches ['batch_id']" in msgs, msgs
    assert "primary key ['result_id'] repeats ['QC-0000001']" in msgs, msgs


def test_fk_columns_falls_back_on_odd_field_lists():
    class Pkg:
        resources = [{"name": "a", "path": "a.csv", "type": "table",
                      "schema": {"fields": [], "foreignKeys": [{"fields": [["x"]], "reference": {"fields": ["y"]}}]}}]
    assert p1_tables._fk_columns(Pkg()) is None  # keep every column, as before P51


# ---- paths with spaces and non-ASCII; determinism --------------------------------------------------------------------

def _copy(built, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copytree(built.root, dest)
    q = os.path.join(os.path.dirname(dest), os.path.basename(dest) + "_qms_index.csv")
    shutil.copyfile(built.qms_index, q)
    shutil.copyfile(built.meta_path, os.path.splitext(q)[0] + ".meta.json")
    return q


def test_non_ascii_and_space_paths_same_content_hash(tmp_path, l3_parquet):
    a, _ = validate(l3_parquet.root, quiet=True, qms_index=l3_parquet.qms_index)
    dest = str(tmp_path / ODD / "pkg")
    b, code = validate(dest, quiet=True, qms_index=_copy(l3_parquet, dest), out=dest)
    assert code == 0 and clean(b) and b["level3"]["would_confirm"] is True
    assert b["report_content_sha256"] == a["report_content_sha256"]
    assert os.path.isfile(os.path.join(dest, "conformance_report.json"))
    # a folder with another name: only the names the report records differ (package.root_name, the QMS index file)
    dest2 = str(tmp_path / ODD / "ünïcødé 数据 pkg")
    c, code = validate(dest2, quiet=True, qms_index=_copy(l3_parquet, dest2))
    assert code == 0 and c["package"]["root_name"] == "ünïcødé 数据 pkg"
    def strip(rep):
        rep = json.loads(json.dumps(rep))
        rep["package"].pop("root_name")
        for k in ("file", "meta_file"):
            rep["qms_index"].pop(k)
        for k in ("run_at_utc", "report_sha256", "report_content_sha256"):
            rep.pop(k)
        return rep
    assert strip(a) == strip(c)


def _cli(folder, qms, out, seed):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), PYTHONHASHSEED=str(seed), PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, "-m", "lusmid.cli", "validate", folder, "--qms-index", qms, "--out", out,
                        "--quiet"], env=env, capture_output=True)
    with open(os.path.join(out, "conformance_report.json"), encoding="utf-8") as f:
        return p.returncode, json.load(f)


def test_determinism_two_paths_two_hash_seeds(tmp_path, l3_parquet):
    """The same input from two absolute paths, in two processes with different hash seeds: the same
    report_content_sha256 (the report also equals the in-process run)."""
    dest = str(tmp_path / ODD / "second copy" / "pkg")
    q = _copy(l3_parquet, dest)
    c1, r1 = _cli(l3_parquet.root, l3_parquet.qms_index, str(tmp_path / "out1"), 1)
    c2, r2 = _cli(dest, q, str(tmp_path / "out 2 ü"), 2)
    assert c1 == c2 == 0
    assert r1["report_content_sha256"] == r2["report_content_sha256"]
    assert r1["report_sha256"] != r2["report_sha256"] or r1["run_at_utc"] == r2["run_at_utc"]


# ---- P51 fix: CSV tables and evidence CSV files are streamed ---------------------------------------------------------

def _transient(fn):
    tracemalloc.start()
    try:
        out = fn()
        cur, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return out, peak - cur


def test_csv_tables_are_streamed(tmp_path):
    """P51 fix (tables._read_csv, level2.read_csv): reading a CSV no longer holds the bytes, the text and a
    4-bytes-per-character StringIO copy next to the rows (about 6x the file size, now under 1x)."""
    folder = str(tmp_path / "pkg")
    hp.make_l1(folder, 10000, "csv")
    pkg = load(folder)
    full = pkg.path("data/batches.csv")
    size = os.path.getsize(full)
    tables.clear_cache()
    t, extra = _transient(lambda: tables.read(pkg, pkg.resources[0]))
    assert len(t.rows) == 10000 and not t.error and extra < size, (extra, size)
    (rows, header, problems), extra = _transient(lambda: level2.read_csv(None, full))
    assert len(rows) == 10000 and header[0] == "batch_id" and not problems and extra < size, (extra, size)


def test_streamed_csv_reads_as_before(tmp_path):
    """BOM, CRLF, a quoted line break and a quoted comma read the same; invalid UTF-8 keeps its message with the
    absolute byte position (the file is re-read whole for the message)."""
    text = "﻿a,b\r\n1,\"x\r\ny\"\r\n2,\"p,q\"\r\n"
    p = tmp_path / "t.csv"
    p.write_bytes(text.encode("utf-8"))
    t = tables._read_csv(str(p), {})
    assert t.header == ["a", "b"] and t.rows == [["1", "x\r\ny"], ["2", "p,q"]]
    rows, header, problems = level2.read_csv(None, str(p))
    assert header == ["a", "b"] and rows == [{"a": "1", "b": "x\r\ny"}, {"a": "2", "b": "p,q"}] and not problems
    bad = ("a,b\r\n" + "1,x\r\n" * 5000).encode("utf-8") + b"\xff,z\r\n"
    p.write_bytes(bad)
    pos = len(bad) - 5
    with pytest.raises(UnicodeDecodeError) as e:
        tables._read_csv(str(p), {})
    assert f"position {pos}" in str(e.value)
    rows, _, problems = level2.read_csv(None, str(p))
    assert rows is None and f"position {pos}" in problems[0], problems

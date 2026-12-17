"""P39: outside tools read the Level 3 files the way the spec intends, and their own numbers agree with the
package (scripts/interop_l3.py). Offline; no LUSMID code reads the files inside the script. The Stage 1 and Stage 2
tool runs are covered by test_p13_interop.py and test_p27_interop_l2.py."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

pytest.importorskip("mlcroissant")
pytest.importorskip("duckdb")
pytest.importorskip("pyarrow")
import interop_l3  # noqa: E402


@pytest.fixture(scope="module")
def res():
    return interop_l3.run_level3()


def _pick(res, test, package, file_part, tool=None):
    return [r for r in res if r["test"].startswith(test) and r["package"].startswith(package)
            and file_part in r["file"] and (tool is None or r["tool"].startswith(tool))]


def test_every_tool_reads_every_level_3_file(res):
    bad = [(r["test"], r["package"], r["file"], r["tool"], r["notes"]) for r in res if r["result"] == interop_l3.FAILS]
    assert bad == []


@pytest.mark.parametrize("pkg", ["fictional_tablet_plant", "good_full"])
def test_split_counts_agree_across_tools(res, pkg):
    pandas_ = _pick(res, "1 ", pkg, "evidence/splits.csv", "pandas")[0]["counts"]
    mlc = _pick(res, "2 ", pkg, "croissant.json", "mlcroissant")[0]["counts"]
    duck = _pick(res, "1 ", pkg, "split tables", "duckdb")[0]["counts"]
    assert pandas_["per split"] == mlc["per split"] == pandas_["coverage.by_split"]
    assert all(v["joined"] == v["table rows"] and v["splits rows not in table"] == 0 for v in duck.values())


def test_croissant_view_declares_the_splits(res):
    """CODE01-B CC-19 (R5-20c, closes P39-1): mlcroissant reads the splits from the package's own view."""
    rows = _pick(res, "2 ", "", "croissant.json")
    assert len(rows) == 2
    for r in rows:
        assert r["result"] == interop_l3.LOADS and r["notes"] == [] and r["counts"]["cr:Split values"] == 3


@pytest.mark.parametrize("pkg", ["fictional_tablet_plant", "good_full"])
def test_recomputed_numbers_match(res, pkg):
    for part in ("normalisation", "monitoring_baseline.json", "coverage.by_subgroup"):
        r = _pick(res, "5 ", pkg, part)[0]
        assert r["result"] == interop_l3.LOADS, (part, r["notes"])
    mb = _pick(res, "5 ", pkg, "monitoring_baseline.json")[0]["counts"]
    assert mb["features"] == mb["match n/mean/SD/min/max/histogram"] == 4


def test_leak_count_agrees_with_the_check(res):
    """pandas finds no test row equal to a train row in the good packages and exactly one in the P3-LEAK-01 fixture,
    where the check warns."""
    leak = {r["package"]: r["counts"]["test rows with the features of a train row"]
            for r in res if r["file"].startswith("test rows equal")}
    assert leak["fictional_tablet_plant"] == 0 and leak["good_full (conformance)"] == 0
    assert leak["P3-LEAK-01 (conformance)"] == 1


def test_hitl_log_has_what_r6_38_names(res):
    for pkg in ("fictional_tablet_plant", "good_full"):
        r = _pick(res, "4 ", pkg, "hitl_log.parquet", "pyarrow")[0]
        assert r["result"] == interop_l3.LOADS and r["counts"]["rows"] == 6
        for col in interop_l3.HITL_NEEDS.values():
            assert col in r["counts"]["columns"]


def test_json_evidence_validates_with_jsonschema(res):
    rows = [r for r in res if r["test"].startswith("6 ")]
    assert len(rows) == 10 and all(r["counts"]["errors"] == 0 for r in rows)

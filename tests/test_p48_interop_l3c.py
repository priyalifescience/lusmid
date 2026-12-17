"""P48: outside tools (pandas, DuckDB, pyarrow, jsonschema, Frictionless, hashlib) read the module C files of the
Level 3+C conformance fixtures the way the spec intends, and their own numbers agree with the package and with the
self-check (scripts/interop_l3c.py). Offline; no LUSMID code reads the files inside the script. FICTIONAL data."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

pytest.importorskip("duckdb")
pytest.importorskip("pyarrow")
pytest.importorskip("frictionless")
import interop_l3c  # noqa: E402


@pytest.fixture(scope="module")
def res():
    return interop_l3c.run_l3c()


def _pick(res, test, package, file_part, tool=None):
    return [r for r in res if r["test"].startswith(test) and r["package"].startswith(package)
            and file_part in r["file"] and (tool is None or r["tool"].startswith(tool))]


def test_no_outside_tool_fails(res):
    bad = [(r["test"], r["package"], r["file"], r["tool"], r["notes"]) for r in res if r["result"] == interop_l3c.FAILS]
    assert bad == []


def test_only_the_recorded_frictionless_limitation(res):
    """Frictionless cannot measure a Parquet file's bytes (P13/P39 limitation): the sealed package loads with that
    note only; everything else loads clean."""
    notes = [r for r in res if r["result"] == interop_l3c.NOTES]
    assert len(notes) == 1 and notes[0]["file"].startswith("test/datapackage.json")
    assert all("tool limitation" in n and "predictions" in n for n in notes[0]["notes"])


@pytest.mark.parametrize("pkg", ["good (", "good_supplier"])
def test_predictions_cover_every_test_record(res, pkg):
    pa_ = _pick(res, "1 ", pkg, "predictions.parquet (sealed)", "pyarrow")[0]["counts"]
    pd_ = _pick(res, "1 ", pkg, "predictions.parquet (sealed)", "pandas")[0]["counts"]
    duck = _pick(res, "1 ", pkg, "x sealed splits.csv", "duckdb")[0]
    assert pa_["rows"] == pd_["rows"] == duck["counts"]["rows"] == duck["counts"]["test records"] == 16
    assert pa_["columns"][:len(interop_l3c.PRED_COLS)] == interop_l3c.PRED_COLS and all(v == 0 for v in pa_["nulls"].values())
    assert pd_["decided rows following the threshold"] == pd_["decided rows"]
    assert "undecided" in pd_["decision counts"]  # R6-47: the undecided outcome is used
    assert duck["notes"] == []


@pytest.mark.parametrize("pkg", ["good (", "good_supplier"])
def test_usage_log_copies_and_reconciliation(res, pkg):
    for r in _pick(res, "2 ", pkg, "evidence/test_usage_log.csv", "duckdb"):
        assert "TIMESTAMP" in r["counts"]["column types (auto)"]["used_at"]
    rec = _pick(res, "2 ", pkg, "EXCEPT ALL")[0]
    assert rec["result"] == interop_l3c.LOADS and rec["counts"]["copies byte-identical"] is True


@pytest.mark.parametrize("pkg", ["good (", "good_supplier"])
def test_separation_recomputed_by_outside_code(res, pkg):
    """CODE01-B CC-21: no test manifest in the development package; outside code recomputes the sealed test-row
    hashes and finds none of them among the development rows."""
    r = _pick(res, "3 ", pkg, "recomputed from the sealed test rows")[0]
    assert r["result"] == interop_l3c.LOADS
    assert r["counts"]["sealed test rows"] == 16 and r["counts"]["development rows"] == 32
    assert r["counts"]["development rows with a sealed test-row hash"] == 0
    assert r["counts"]["test manifest in the development package"] is False


@pytest.mark.parametrize("pkg", ["good (", "good_supplier"])
def test_sealed_hash_recomputed_by_outside_code(res, pkg):
    """P42-2: an outside tool recomputes the sealed hash from the sealed descriptor and gets the value set.json and
    the test plan bind."""
    r = _pick(res, "5 ", pkg, "sealed hash recomputed")[0]
    assert r["result"] == interop_l3c.LOADS and r["notes"] == []


def test_json_evidence_validates_with_jsonschema(res):
    rows = [r for r in res if r["test"].startswith("4 ")]
    files = {(r["package"], r["file"]) for r in rows}
    assert ("good_supplier (conformance)", "evidence/supplier_evidence.json (dev)") in files
    assert len(rows) == 15 and all(r["counts"]["errors"] == 0 for r in rows)


def test_outside_rules_agree_with_every_broken_fixture(res):
    """Each P3C rule, recomputed by outside code, finds nothing in the good set and the broken rule in that check's
    fixture: the outside count agrees with the check's failure."""
    rows = {r["package"].split(" ")[0]: r for r in res if r["test"].startswith("7 ")}
    assert sorted(rows) == sorted(interop_l3c.CHECKS)
    for cid, r in rows.items():
        assert r["result"] == interop_l3c.LOADS, (cid, r["notes"])
        assert r["counts"]["good set problems"] == 0 and r["counts"]["broken copy problems"] >= 1, cid

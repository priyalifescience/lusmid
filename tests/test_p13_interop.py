"""P13: the examples load in common outside tools (skipped if the `interop` extra is missing)."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NEEDED = ["pandas", "duckdb", "datasets", "mlcroissant", "frictionless"]
missing = [m for m in NEEDED if importlib.util.find_spec(m) is None]
pytestmark = pytest.mark.skipif(bool(missing), reason=f"interop extra not installed: {missing}")


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    sys.path.insert(0, str(ROOT / "scripts"))
    import interop_check
    items, cells, fl = interop_check.run(tmp_path_factory.mktemp("interop"))
    return items, cells, fl


def test_every_tool_loads_every_table_with_right_shape(results):
    items, _, _ = results
    assert items
    bad = [(i["tool"], i["table"], i.get("error")) for i in items
           if not i["loads"] or not i["rows_ok"] or not i["columns_ok"]]
    assert not bad


@pytest.mark.parametrize("tool", ["pandas+hints", "duckdb+hints", "mlcroissant", "frictionless"])
def test_descriptor_aware_loading_gets_every_type(results, tool):
    items, _, _ = results
    mism = [(i["table"], m) for i in items if i["tool"] == tool for m in i["type_mismatches"]]
    assert not mism


def test_frictionless_accepts_both_examples(results):
    _, _, fl = results
    assert all(r["valid"] for r in fl.values()), fl
    # the one known Frictionless limitation: Parquet bytes/hash are not measured (P39); the file itself loads
    lim = [m for r in fl.values() for m in r.get("tool_limitations", [])]
    assert all("hitl_log" in m for m in lim)
    assert not lim or any("re-read without bytes/hash: valid, 6 rows" in m for m in lim)


def test_yearmonth_croissant_is_a_date():
    import json
    c = json.loads((ROOT / "examples/airmid_cso_pharma_exports/croissant.json").read_text(encoding="utf-8"))
    month = next(f for f in c["recordSet"][0]["field"] if f["name"] == "month")
    assert month["dataType"] == "sc:Date" and month["source"]["format"] == "%Y-%m"

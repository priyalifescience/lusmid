"""P27: outside tools read the Level 2 files of the two examples (skips parts whose tool is missing).

No LUSMID code reads the files here: scripts/interop_l2.py uses rdflib, pySHACL, PyYAML, jsonschema, prov,
pandas, DuckDB and (when LUSMID_DATACONTRACT_VENV or the current env has it) datacontract-cli directly.
"""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("duckdb")  # part of the [interop] extra; the shared fixture loads the CSV views with it

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

pytestmark = pytest.mark.skipif(importlib.util.find_spec("rdflib") is None, reason="rdflib not installed")

AIRMID, FICT = "airmid_cso_pharma_exports", "fictional_tablet_plant"


def _has(m):
    return importlib.util.find_spec(m) is not None


@pytest.fixture(scope="module")
def l2():
    import interop_l2
    return interop_l2


@pytest.fixture(scope="module")
def results(l2):
    return l2.run_level2()


def pick(results, test, package, tool_prefix=None):
    out = [r for r in results if r["test"] == test and r["package"] == package
           and (tool_prefix is None or r["tool"].startswith(tool_prefix))]
    assert out, (test, package, tool_prefix)
    return out[0]


# ---------------------------------------------------------------- 1 DCAT
def test_dcat_reads_offline_one_dataset_one_distribution(results):
    r = pick(results, "1 DCAT JSON-LD", AIRMID)
    assert r["result"] != "fails", r["notes"]
    assert r["counts"]["dcat:Dataset"] == 1 and r["counts"]["dcat:Distribution"] == 1
    assert r["counts"]["lusmid:packageHash triples"] == 1
    assert r["counts"]["dqv:QualityMeasurement"] == 6


def test_dcat_checksum_equals_file_and_descriptor(results):
    r = pick(results, "1 DCAT JSON-LD", AIRMID)
    ev = [e for e in r["evidence"] if "checksumValue" in e]
    assert ev and not any("checksum differs" in n for n in r["notes"])


def test_dcat_context_is_inline(l2):
    doc = json.loads((ROOT / "examples" / AIRMID / "dcat.jsonld").read_text(encoding="utf-8"))
    assert l2.remote_contexts(doc, []) == []


@pytest.mark.skipif(not _has("pyshacl"), reason="pyshacl not installed")
def test_dcat_ap_mandatory_and_range_shapes_conform_without_inference(results):
    r = pick(results, "1b DCAT-AP SHACL", AIRMID)
    assert r["result"] != "fails", r["notes"]
    assert r["counts"]["mandatory (shapes.ttl) / inference none"] == "conforms"
    assert r["counts"]["range (range.ttl) / inference none"] == "conforms"


def test_restricted_example_has_no_dcat_and_public_has_no_odcs(results):
    # 5.8.2 / 5.8.3: ODCS for internal/restricted, DCAT for public packages
    assert not [r for r in results if r["test"].startswith("1") and r["package"] == FICT]
    assert not [r for r in results if r["test"].startswith("2") and r["package"] == AIRMID]


# ---------------------------------------------------------------- 2 ODCS
def test_odcs_valid_against_vendored_schema(results):
    r = pick(results, "2 ODCS schema", FICT)
    assert r["result"] != "fails", r["notes"]
    assert not [n for n in r["notes"] if n.startswith("schema error")]
    assert r["counts"]["quality rules"] == r["counts"]["quality.json claims"] == 13
    assert r["counts"]["customProperties"] == r["counts"]["customProperties vendor lusmid"]


def test_datacontract_cli_lint_and_round_trip(results, l2):
    if l2.datacontract_env() is None:
        pytest.skip("datacontract-cli not in this env and LUSMID_DATACONTRACT_VENV not set")
    r = pick(results, "2b ODCS datacontract-cli", FICT)
    assert r["counts"]["lint exit (vendored schema)"] == 0
    assert r["counts"]["lint exit (bundled schema)"] == 0
    assert r["counts"]["round-trip differences"] == 0


# ---------------------------------------------------------------- 3 PROV-O
@pytest.mark.parametrize("pkg,acts", [(AIRMID, 2), (FICT, 8)])
def test_prov_mapping_is_lossless_and_counts(results, pkg, acts):
    r = pick(results, "3 PROV-O mapping", pkg)
    assert r["result"] != "fails", r["notes"]
    assert "isomorphic: True; read back equals provenance.json: True" in r["evidence"][0]
    assert r["counts"]["prov:Activity"] == acts  # fictional: 4 + source verification + 3 Level 3 (P37)
    assert r["counts"]["prov:used"] >= 1 and r["counts"]["prov:wasGeneratedBy"] >= 1


def test_prov_mapping_handles_spec_example_shapes(l2):
    """9.2 example: bare-string `generated`, `script_id: null`, an agent without a role."""
    import rdflib
    from rdflib.compare import isomorphic
    prov = json.loads((ROOT / "examples" / FICT / "provenance.json").read_text(encoding="utf-8"))
    p = copy.deepcopy(prov)
    a = p["activities"][0]
    a["generated"] = ["data/qc_results.parquet"] + a["generated"][1:]
    a["code"]["script_id"] = None
    a["agents"] = [{"id": "svc-etl-01", "kind": "system"}]
    base = "urn:test:"
    g = l2.prov_to_rdf(p, base)
    g2 = rdflib.Graph().parse(data=g.serialize(format="turtle"), format="turtle")
    assert isomorphic(g, g2)
    assert l2.rdf_to_prov(g2, base) == p


@pytest.mark.skipif(not _has("prov"), reason="prov package not installed")
@pytest.mark.parametrize("pkg", [AIRMID, FICT])
def test_prov_package_reads_the_mapping(results, pkg):
    r = pick(results, "3b prov package", pkg)
    assert r["result"] != "fails", r["notes"]
    assert r["counts"]["prov package activities"] >= 2


@pytest.mark.skipif(not _has("prov"), reason="prov package not installed")
def test_raw_provenance_json_is_not_prov_json(results):
    # finding, not a requirement: 9.2 says "shaped on PROV-O", the file is not PROV-JSON
    r = pick(results, "3b prov package", FICT)
    assert any("PROV-JSON" in n for n in r["notes"])


# ---------------------------------------------------------------- 4 DQV
@pytest.mark.parametrize("pkg", [AIRMID, FICT])
def test_dqv_one_measurement_per_claim(results, pkg):
    r = pick(results, "4 DQV mapping", pkg)
    assert r["result"] != "fails", r["notes"]
    assert r["counts"]["dqv:QualityMeasurement"] == r["counts"]["claims"] == r["counts"]["dqv:value"]


def test_dcat_dqv_values_equal_quality_json(results):
    r = pick(results, "4 DQV mapping", AIRMID)
    assert any("values equal quality.json: True" in e for e in r["evidence"])


# ---------------------------------------------------------------- 5 CSV views
@pytest.mark.parametrize("tool", ["pandas", "duckdb"])
def test_csv_views_load_with_right_shape(results, tool):
    if not _has(tool):
        pytest.skip(f"{tool} not installed")
    rows = [r for r in results if r["test"] == "5 CSV views" and r["tool"].startswith(tool)]
    files = {(r["package"], r["file"]) for r in rows}
    assert files == {(AIRMID, "dictionary.csv"), (FICT, "dictionary.csv"), (FICT, "exclusions.csv"),
                     (FICT, "evidence/retention_inputs.csv")}
    assert all(r["result"] == "loads" for r in rows), [(r["file"], r["notes"]) for r in rows]

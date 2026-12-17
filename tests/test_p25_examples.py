"""P25: both example packages at Level 2.

With test review values (as test_p11 does): the fictional gmp_record example confirms Level 2 with --qms-index (no
fail, no blocking not-run; P2-REL-01 is the non-blocking pre-release not-run), and the Airmid public_reference example
confirms Level 2 in its public-reference subset (spec 4.3). The committed examples carry the owner's review of
9 December 2026 and confirm Level 2. Built with --unreviewed (the AI-drafted cards wait for a person, R11-02) both
stop at P1-CARD-01 and nothing else.
"""
import json
import os
import shutil
import sys

import pytest

from lusmid import report, scoping
from lusmid.cli import validate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "examples")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_examples  # noqa: E402

AIRMID_CSV = os.path.join(EX, "airmid_cso_pharma_exports", "data", "cso_pharma_exports.csv")
FICT = os.path.join(EX, "fictional_tablet_plant")
FICT_QMS = os.path.join(EX, "fictional_tablet_plant_qms_index.csv")
AIRMID = os.path.join(EX, "airmid_cso_pharma_exports")
AIRMID_RELEASE = "../airmid/dist/v1"  # read only
REVIEW = {"author_role": "editor", "reviewer_role": "test_reviewer", "review_date": "2026-12-09"}
L2 = report.LEVEL_CHECKS[2]
OK = ("pass", "warn", "advisory")


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def out_of_scope(c):
    return c["status"] == "not-run" and str(c.get("reason", "")).startswith("not in scope")


@pytest.fixture(scope="module")
def reviewed(tmp_path_factory):
    out = tmp_path_factory.mktemp("ex25")
    make_examples.make_fictional(str(out / "fictional_tablet_plant"), REVIEW)
    make_examples.make_airmid(str(out / "airmid_cso_pharma_exports"), AIRMID_CSV, REVIEW)
    return out


@pytest.fixture(scope="module")
def fict_rep(reviewed):
    return validate(str(reviewed / "fictional_tablet_plant"), quiet=True,
                    qms_index=str(reviewed / "fictional_tablet_plant_qms_index.csv"))


@pytest.fixture(scope="module")
def airmid_rep(reviewed):
    return validate(str(reviewed / "airmid_cso_pharma_exports"), quiet=True)


# ---- fictional tablet plant -----------------------------------------------------------------------------------

def test_fictional_confirms_level_2_with_qms_index(fict_rep):
    rep, code = fict_rep
    checks = by_id(rep)
    # P37: the example claims Level 3; Level 3 is provisional (R4-17), so level_confirmed is 2 and the level3 block
    # carries the advisory result
    assert code == 0 and rep["level_claimed"] == "3" and rep["level_confirmed"] == 2, rep["level_notes"]
    l3 = rep["level3"]
    assert l3["would_confirm"] is True and l3["status"] == "advisory" and l3["criticality"] == "non_critical"
    assert report.LEVEL3_PROVISIONAL in rep["statements"] and report.LEVEL3_NO_C in rep["statements"]
    for k in report.LEVEL_CHECKS[3]:
        assert checks[k]["status"] in ("pass", "advisory", "n/a-justified"), (k, checks[k])
    assert checks["P3-SYN-02"]["status"] == "n/a-justified"  # declared fictional example (R6-34a)
    assert checks["P3-SYN-01"]["status"] == "advisory"  # synthetic train/tune records are reported
    assert L2 <= set(checks)
    assert not [k for k, c in checks.items() if c["status"] == "fail"]
    rel = checks["P2-REL-01"]
    assert rel["status"] == "not-run" and rel["reason"].startswith(report.PRE_RELEASE)
    assert report.NOT_RELEASED in rep["level_notes"]
    blocking = [k for k in L2 if checks[k]["status"] not in OK and not out_of_scope(checks[k]) and k != "P2-REL-01"]
    assert not blocking, {k: checks[k] for k in blocking}
    # only P1-CAT-01 is out of scope (access restricted); every GMP and profile check ran
    assert [k for k in L2 if out_of_scope(checks[k])] == ["P1-CAT-01"]
    for k in ("P2-ALC-01", "P2-ALC-04", "P2-ALC-05", "P2-GOV-01", "P2-AUD-01", "P2-RET-01", "P2-SDV-01", "P2-TXT-01",
              "P4-QC-01", "P4-QC-02", "P4-BAT-01", "P1-ODCS-01", "P1-ODCS-02", "P1-REF-02", "P1-REF-03",
              "P1-LIN-02", "P1-QUA-02", "P1-XFR-01", "P1-EXC-01"):
        assert checks[k]["status"] == "pass" and not checks[k].get("findings"), (k, checks[k])
    assert checks["P2-ANC-01"]["status"] == "advisory"  # unanchored: pre-release, no release_ref.json


def test_fictional_needs_the_qms_index(reviewed):
    rep, _ = validate(str(reviewed / "fictional_tablet_plant"), quiet=True)
    assert rep["level_confirmed"] < 2
    nr = {k for k, c in by_id(rep).items() if c["status"] == "not-run" and not out_of_scope(c)
          and not str(c.get("reason", "")).startswith(report.PRE_RELEASE)}
    assert "P1-REF-02" in nr


def test_fictional_release_step_on_a_copy(reviewed, tmp_path):
    """release_ref.json is written only after a QA release; the committed example stays pre-release. On a copy,
    release_fictional() writes the pre-release report and release_ref.json; --verify-release then passes P2-REL-01."""
    root = tmp_path / "fictional_tablet_plant"
    shutil.copytree(reviewed / "fictional_tablet_plant", root)
    qms = tmp_path / "fictional_tablet_plant_qms_index.csv"
    shutil.copyfile(reviewed / "fictional_tablet_plant_qms_index.csv", qms)
    shutil.copyfile(reviewed / "fictional_tablet_plant_qms_index.meta.json",
                    tmp_path / "fictional_tablet_plant_qms_index.meta.json")
    ptr = make_examples.release_fictional(str(root), str(qms))
    assert ptr["kind"] == "package_release"
    rep, code = validate(str(root), quiet=True, qms_index=str(qms), verify_release=True)
    checks = by_id(rep)
    assert checks["P2-REL-01"]["status"] == "pass", checks["P2-REL-01"]
    assert checks["P2-ANC-01"]["status"] == "pass"
    assert code == 0 and rep["level_confirmed"] == 2
    assert not os.path.exists(os.path.join(FICT, "release_ref.json"))


def test_fictional_level_2_files_present():
    for rel in ("provenance.json", "quality.json", "exclusions.csv", "dictionary.csv", "odcs.yaml",
                "evidence/refs.json", "evidence/audit_trail_refs.json", "evidence/retention.json",
                "evidence/retention_inputs.csv", "evidence/preprocessing.json"):
        assert os.path.isfile(os.path.join(FICT, *rel.split("/"))), rel
    assert not os.path.exists(os.path.join(FICT, "dcat.jsonld"))
    assert os.path.isfile(os.path.join(EX, "fictional_tablet_plant_qms_index.meta.json"))
    d = json.load(open(os.path.join(FICT, "datapackage.json"), encoding="utf-8"))
    lb = d["lusmid"]
    assert lb["level_claimed"] == "3" and lb["access"] == "restricted" and lb["synthetic_example"] is True
    assert lb["dataset_role"] == "full"
    for rel in ("evidence/intended_use.json", "evidence/split.json", "evidence/splits.csv", "evidence/labels.json",
                "evidence/monitoring_baseline.json", "evidence/model_bindings.csv", "evidence/test_events.csv",
                "evidence/hitl_log.parquet", "data/dissolution_model_features.csv"):
        assert os.path.isfile(os.path.join(FICT, *rel.split("/"))), rel
    assert lb["profiles"] == ["lusmid:gmp-record/0.1", "lusmid:qc-results/0.1", "lusmid:batch-process/0.1"]
    kinds = {r["schema"].get("lusmid:profileTable") for r in d["resources"] if r.get("lusmid:role") == "data"}
    assert {"qc_results", "batch", "time_series"} <= kinds


def test_every_fictional_pointer_is_in_the_qms_index():
    refs = json.load(open(os.path.join(FICT, "evidence", "refs.json"), encoding="utf-8"))["refs"]
    import csv
    index = {r["ref_id"]: r for r in csv.DictReader(open(FICT_QMS, encoding="utf-8", newline=""))}
    for p in refs:
        row = index[p["ref_id"]]
        assert (row["system"], row["document_id"], row["version"]) == (p["system"], p["document_id"], p["version"])
        assert row["status"] == "effective"
    meta = json.load(open(os.path.join(EX, "fictional_tablet_plant_qms_index.meta.json"), encoding="utf-8"))
    assert meta["export_interface_ref"]["ref_id"] in index


# ---- Airmid (public_reference) --------------------------------------------------------------------------------

def test_airmid_confirms_level_2_in_its_public_subset(airmid_rep):
    rep, code = airmid_rep
    checks = by_id(rep)
    assert code == 0 and rep["level_claimed"] == "2" and rep["level_confirmed"] == 2, rep["level_notes"]
    for k in scoping.PUBLIC_REFERENCE_L2:
        assert checks[k]["status"] in OK, (k, checks[k])
    for k in L2 - scoping.PUBLIC_REFERENCE_L2:
        assert out_of_scope(checks[k]), (k, checks[k])
    assert report.PUBLIC_REFERENCE_L2 in rep["statements"]  # R4-06
    # left unanchored on purpose: the Zenodo concept DOI archives the collector software, not the data
    anc = checks["P2-ANC-01"]
    assert anc["status"] == "advisory" and "unanchored" in anc["findings"][0]["message"]
    # owner 9 Dec 2026 gave the two DCAT-AP recommended values (publisher type, availability): no warning left
    assert checks["P1-CAT-01"]["status"] == "pass" and not checks["P1-CAT-01"].get("findings"), checks["P1-CAT-01"]
    for k in ("P1-PRV-01", "P1-LIN-01", "P1-XFR-01", "P1-EXC-01", "P1-QUA-01", "P1-QUA-02", "P1-DIC-01", "P1-REF-01"):
        assert checks[k]["status"] == "pass" and not checks[k].get("findings"), (k, checks[k])


def test_airmid_provenance_is_what_the_release_records():
    prov = json.load(open(os.path.join(AIRMID, "provenance.json"), encoding="utf-8"))
    retrieve, copy_ = prov["activities"]
    assert retrieve["generated"][0]["sha256"] == make_examples.AIRMID_CSV_SHA
    assert copy_["used"][0]["sha256"] == make_examples.AIRMID_CSV_SHA
    assert retrieve["started_at"] == retrieve["ended_at"] == make_examples.AIRMID["retrieved"]
    assert "not recorded in the Airmid v1 release" in retrieve["run_id"]
    assert prov["transfer"]["source_count"] == prov["transfer"]["package_count"] == 6811
    text = "".join(open(os.path.join(d, n), encoding="utf-8").read()
                   for d, _, ns in os.walk(AIRMID) for n in ns if not n.endswith(".csv"))
    assert "23336432" not in text  # the software DOI is never cited as the data's source or anchor
    d = json.load(open(os.path.join(AIRMID, "datapackage.json"), encoding="utf-8"))
    assert "external_anchor" not in d["lusmid"]
    cat_path = os.path.join(AIRMID_RELEASE, "catalog.json")
    if not os.path.isfile(cat_path):
        pytest.skip("Airmid v1 release folder not available")
    import hashlib
    raw = open(cat_path, "rb").read()
    assert hashlib.sha256(raw).hexdigest() == make_examples.AIRMID_CATALOG_SHA
    cat = json.loads(raw)
    ds = next(x for x in cat["datasets"] if x["key"] == "cso_pharma_exports")
    assert ds["retrieved"] == make_examples.AIRMID["retrieved"]
    assert ds["records"] == make_examples.AIRMID["records"]
    assert ds["source_endpoint"] == make_examples.AIRMID["endpoint"]
    assert cat["release"] == make_examples.AIRMID["catalog_release"]
    assert cat["generator"] == make_examples.AIRMID["generator"]
    assert any(fl["sha256"] == make_examples.AIRMID_CSV_SHA for fl in ds["files"])


# ---- committed state: cards reviewed by the owner; unreviewed build stops at the card ------------------------

@pytest.mark.parametrize("name,qms", [("fictional_tablet_plant", FICT_QMS), ("airmid_cso_pharma_exports", None)])
def test_committed_examples_confirm_level_2(name, qms):
    rep, code = validate(os.path.join(EX, name), quiet=True, qms_index=qms)
    checks = by_id(rep)
    assert not [k for k, c in checks.items() if c["status"] == "fail"]
    assert code == 0 and rep["level_confirmed"] == 2, rep["level_notes"]


@pytest.fixture(scope="module")
def unreviewed(tmp_path_factory):
    out = tmp_path_factory.mktemp("unreviewed")
    make_examples.main(["--out", str(out), "--airmid-csv", AIRMID_CSV, "--unreviewed"])
    return out


@pytest.mark.parametrize("name", ["fictional_tablet_plant", "airmid_cso_pharma_exports"])
def test_unreviewed_examples_stop_at_the_card_only(unreviewed, name):
    qms = str(unreviewed / "fictional_tablet_plant_qms_index.csv") if name == "fictional_tablet_plant" else None
    rep, code = validate(str(unreviewed / name), quiet=True, qms_index=qms)
    checks = by_id(rep)
    assert [k for k, c in checks.items() if c["status"] == "fail"] == ["P1-CARD-01"]
    msgs = [f["message"] for f in checks["P1-CARD-01"]["findings"]]
    assert len(msgs) == 3 and all("front matter" in m for m in msgs)
    for field in ("lusmid_author_role", "lusmid_reviewer_role", "lusmid_review_date"):
        assert any(field in m for m in msgs), field
    blocking = [k for k, c in checks.items() if c["status"] == "not-run" and not out_of_scope(c)
                and not str(c.get("reason", "")).startswith(report.PRE_RELEASE)
                and "outside claimed level" not in str(c.get("reason", ""))]
    assert not blocking, blocking
    assert code == 2 and rep["level_confirmed"] == 0

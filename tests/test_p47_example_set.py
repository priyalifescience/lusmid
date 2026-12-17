"""P47: the fictional module C package set (examples/fictional_tablet_plant_set, scripts/example_l3c.py).

The committed set would-confirm 3+C in a custody run with its QMS index (advice only: level_confirmed stays 2,
R4-17) and exits 0; without --custody-env the checks that need the sealed test package are not run and 3+C is not
advised. The development member names no test record anywhere (raw byte scan of every file). Building the set twice
gives byte-identical trees equal to the committed one, the seal binding holds (set.json, test_plan_ref.json and the
sealed test package agree), and the plant example keeps its non-critical use. Everything is FICTIONAL.
"""
import json
import os
import re
import sys

import pytest

from lusmid import level3c, report
from lusmid.cli import validate
from lusmid.package import load
from lusmid.tables import clear_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "examples")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import example_l3c  # noqa: E402
import make_examples  # noqa: E402

SET = os.path.join(EX, example_l3c.SET_FOLDER)
DEV, TEST = os.path.join(SET, "dev"), os.path.join(SET, "test")
QMS = os.path.join(SET, example_l3c.QMS_NAME)
NEEDS_SEALED = ("P3C-SEP-01", "P3C-LOG-01", "P3C-TPL-01", "P3C-PRD-01", "P3C-DEV-01")
WORDS = re.compile(r"\b(certified|compliant|approved)\b", re.I)


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def tree(root):
    """{relative path: bytes} of every file under root."""
    out = {}
    for d, _dirs, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root).replace(os.sep, "/")] = fh.read()
    return out


def sealed_test_ids():
    with open(os.path.join(TEST, "evidence", "splits.csv"), encoding="utf-8") as fh:
        rows = [ln.split(",") for ln in fh.read().splitlines()[1:] if ln]
    return sorted(r[0] for r in rows if r[1] == "test")


@pytest.fixture(scope="module")
def custody_run():
    clear_cache()
    return validate(DEV, custody_env=TEST, quiet=True, qms_index=QMS)


@pytest.fixture(scope="module")
def plain_run():
    clear_cache()
    return validate(DEV, quiet=True, qms_index=QMS)


# ---- the custody run -------------------------------------------------------------------------------------------

def test_set_would_confirm_3c_in_a_custody_run(custody_run):
    rep, code = custody_run
    checks = by_id(rep)
    assert code == 0, rep["level_notes"]
    assert rep["level_claimed"] == "3+C" and rep["level_confirmed"] == 2  # advice only while provisional (R4-17)
    l3 = rep["level3"]
    assert l3["would_confirm"] is True and l3["checks_pass"] is True and l3["provisional"] is True
    assert l3["criticality"] == "critical" and l3["dataset_role"] == "development"
    assert l3["module_c"] == {"present": True, "custody_env": True, "members_pass": True}
    assert rep["set"]["members_pass"] is True and rep["set"]["binding_problems"] == []
    assert not [k for k, c in checks.items() if c["status"] in ("fail", "warn")]
    for cid in sorted(report.MODULE_C_CHECKS):
        if cid == "P3C-SUP-01":  # in-house model: model_supplier.regulated_user true (P42-8)
            assert checks[cid]["status"] == "not-run" and checks[cid]["reason"].startswith("not in scope")
        else:
            assert checks[cid]["status"] == "pass", (cid, checks[cid])


def test_without_custody_env_the_sealed_checks_do_not_run(plain_run):
    rep, code = plain_run
    checks = by_id(rep)
    for cid in NEEDS_SEALED:
        assert checks[cid]["status"] == "not-run" and "--custody-env" in checks[cid]["reason"], cid
    # the physical test-object sets live in the sealed package (P46-8)
    assert checks["P3C-RET-01"]["status"] == "not-run"
    assert rep["level3"]["would_confirm"] is False and code != 0
    assert rep["level_confirmed"] == 2
    # what needs only the development package still runs and passes
    for cid in ("P3C-CUS-01", "P3C-IND-01", "P3C-TPL-02", "P3C-CHG-01"):
        assert checks[cid]["status"] == "pass", (cid, checks[cid])


# ---- separation and binding ------------------------------------------------------------------------------------

def test_dev_member_names_no_test_id():
    ids = sealed_test_ids()
    assert len(ids) == 16
    rx = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, ids)) + r")(?![\w-])")
    hits = {rel: sorted(set(rx.findall(b.decode("latin-1")))) for rel, b in tree(DEV).items()}
    assert {rel: h for rel, h in hits.items() if h} == {}
    assert not os.path.exists(os.path.join(DEV, *level3c.PREDICTIONS.split("/")))
    # the sealed package does hold them (data rows, splits, predictions, physical test-object sets)
    test_tree = tree(TEST)
    for rel in ("data/dissolution_model_features.csv", "evidence/splits.csv", "evidence/retention.json"):
        assert all(i.encode() in test_tree[rel] for i in ids), rel


def test_seal_binding_holds():
    sealed_hash = level3c.sealed_hash(load(TEST))
    with open(os.path.join(DEV, "evidence", "set.json"), encoding="utf-8") as fh:
        s = json.load(fh)
    with open(os.path.join(DEV, "evidence", "test_plan_ref.json"), encoding="utf-8") as fh:
        plan = json.load(fh)
    assert s["sealed_test_package"]["canonical_hash"] == sealed_hash == plan["sealed_test_package_hash"]
    assert s["sealed_test_package"]["test_records"] == 16
    with open(os.path.join(DEV, "evidence", "split.json"), "rb") as a, \
            open(os.path.join(TEST, "evidence", "split.json"), "rb") as b:
        assert a.read() == b.read()
    with open(os.path.join(DEV, *level3c.TEST_USAGE_LOG.split("/")), "rb") as a, \
            open(os.path.join(TEST, *level3c.TEST_USAGE_LOG.split("/")), "rb") as b:
        assert a.read() == b.read()  # byte-identical copy of the authoritative log (P42-3)


# ---- reproducibility -------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def rebuilt(tmp_path_factory):
    base = tmp_path_factory.mktemp("p47")
    a, b = str(base / "a"), str(base / "b")
    example_l3c.make_set(a, dict(make_examples.OWNER_REVIEW, review_date=example_l3c.SET_REVIEW_DATE))
    example_l3c.make_set(b, dict(make_examples.OWNER_REVIEW, review_date=example_l3c.SET_REVIEW_DATE))
    return tree(a), tree(b)


def test_make_set_is_byte_reproducible_and_matches_the_committed_set(rebuilt):
    a, b = rebuilt
    assert sorted(a) == sorted(b)
    assert [k for k in a if a[k] != b[k]] == []
    committed = tree(SET)
    assert sorted(a) == sorted(committed)
    assert [k for k in a if a[k] != committed[k]] == [], "run scripts/make_examples.py to refresh the set"


# ---- fictional, separate from the plant example, plain wording --------------------------------------------------

def test_the_plant_example_keeps_its_non_critical_use():
    with open(os.path.join(EX, "fictional_tablet_plant", "evidence", "intended_use.json"), encoding="utf-8") as fh:
        plant = json.load(fh)
    with open(os.path.join(DEV, "evidence", "intended_use.json"), encoding="utf-8") as fh:
        crit = json.load(fh)
    assert plant["criticality"] == "non_critical" and "model_supplier" not in plant
    assert crit["criticality"] == "critical" and crit["model_supplier"] == {"regulated_user": True}
    names = {json.load(open(os.path.join(p, "datapackage.json"), encoding="utf-8"))["name"]
             for p in (os.path.join(EX, "fictional_tablet_plant"), DEV, TEST)}
    assert len(names) == 3


@pytest.mark.parametrize("rel", ["README.md", "dev/README.md", "test/README.md"])
def test_texts_say_fictional_ai_drafted_and_avoid_claim_words(rel):
    with open(os.path.join(SET, *rel.split("/")), encoding="utf-8") as fh:
        text = fh.read()
    low = text.lower()
    assert "fictional" in low and "ai assistance" in low and "review" in low
    assert not WORDS.search(text.split("---", 2)[-1] if text.startswith("---") else text)
    if rel != "README.md":
        desc = json.load(open(os.path.join(SET, rel.split("/")[0], "datapackage.json"), encoding="utf-8"))
        assert "FICTIONAL" in desc["description"] and "fictional" in desc["title"].lower()

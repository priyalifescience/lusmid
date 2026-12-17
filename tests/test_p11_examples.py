"""P11: the two example packages. Rebuilt from scripts/make_examples.py into a temp folder and checked."""
import csv
import hashlib
import json
import logging
import os
import sys

import pytest

from lusmid.cli import validate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = os.path.join(ROOT, "examples")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_examples  # noqa: E402

logging.getLogger("absl").setLevel(logging.ERROR)
AIRMID_CSV = os.path.join(EX, "airmid_cso_pharma_exports", "data", "cso_pharma_exports.csv")
REVIEW = {"author_role": "editor", "reviewer_role": "test_reviewer", "review_date": "2026-12-09"}


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def tree(folder):
    out = {}
    for d, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, folder).replace(os.sep, "/")] = open(p, "rb").read()
    return out


@pytest.fixture(scope="module")
def reviewed(tmp_path_factory):
    out = tmp_path_factory.mktemp("ex")
    make_examples.make_fictional(str(out / "fictional_tablet_plant"), REVIEW)
    make_examples.make_airmid(str(out / "airmid_cso_pharma_exports"), AIRMID_CSV, REVIEW)
    return out


def test_both_examples_pass_level_1_once_the_card_is_reviewed(reviewed):
    rep, code = validate(str(reviewed / "fictional_tablet_plant"), quiet=True,
                         qms_index=str(reviewed / "fictional_tablet_plant_qms_index.csv"))
    bad = {k: v for k, v in by_id(rep).items() if v.get("level", 1) == 1 and v["status"] not in ("pass", "warn", "n/a-justified", "advisory")}
    assert code == 0 and not bad, bad
    assert by_id(rep)["P2-REC-01"]["status"] == "pass" and by_id(rep)["P2-PII-01"]["status"] == "pass"
    rep, code = validate(str(reviewed / "airmid_cso_pharma_exports"), quiet=True)
    bad = {k: v for k, v in by_id(rep).items() if v.get("level", 1) == 1 and v["status"] not in ("pass", "n/a-justified", "advisory")}
    assert code == 0 and not bad, bad


def test_committed_examples_carry_the_owner_review():
    for name, qms in (("fictional_tablet_plant", os.path.join(EX, "fictional_tablet_plant_qms_index.csv")),
                      ("airmid_cso_pharma_exports", None)):
        rep, code = validate(os.path.join(EX, name), quiet=True, qms_index=qms)
        assert by_id(rep)["P1-CARD-01"]["status"] == "pass", name
        card = open(os.path.join(EX, name, "README.md"), encoding="utf-8").read()
        assert 'lusmid_reviewer_role: "Data editor, Priya Life Science"' in card
        assert "info@priyalifescience.com" in card


def test_committed_examples_equal_script_output(tmp_path):
    make_examples.main(["--out", str(tmp_path), "--airmid-csv", AIRMID_CSV])
    for name in ("fictional_tablet_plant", "airmid_cso_pharma_exports"):
        got, want = tree(tmp_path / name), tree(os.path.join(EX, name))
        want = {k: v for k, v in want.items() if not k.startswith("conformance_report")}
        assert got.keys() == want.keys(), name
        diff = [k for k in got if got[k] != want[k]]
        assert not diff, (name, diff)
    assert (tmp_path / "fictional_tablet_plant_qms_index.csv").read_bytes() == \
        open(os.path.join(EX, "fictional_tablet_plant_qms_index.csv"), "rb").read()


def test_airmid_file_is_the_release_file_unchanged():
    assert hashlib.sha256(open(AIRMID_CSV, "rb").read()).hexdigest() == make_examples.AIRMID_CSV_SHA


def test_fictional_example_is_labelled_fictional_everywhere():
    base = os.path.join(EX, "fictional_tablet_plant")
    d = json.load(open(os.path.join(base, "datapackage.json"), encoding="utf-8"))
    assert d["lusmid"]["synthetic_example"] is True and "FICTIONAL" in d["description"]
    card = open(os.path.join(base, "README.md"), encoding="utf-8").read()
    assert "Everything in this package is fictional" in card and "never be GMP evidence" in card
    for r in d["resources"]:
        if r.get("type") == "table":
            assert r.get("lusmid:synthetic") is True, r["name"]
        if r["path"].startswith("data/"):
            rows = list(csv.DictReader(open(os.path.join(base, r["path"]), encoding="utf-8", newline="")))
            assert rows and all(x["is_synthetic"] == "true" for x in rows), r["path"]
    cro = json.load(open(os.path.join(base, "croissant.json"), encoding="utf-8"))
    assert cro["rai:hasSyntheticData"] is True and cro["lusmid:syntheticExample"] is True


def test_mlcroissant_loads_both_examples():
    mlc = pytest.importorskip("mlcroissant")
    ds = mlc.Dataset(jsonld=os.path.join(EX, "fictional_tablet_plant", "croissant.json"))
    assert len(list(ds.records("qc_results"))) == 180
    ds = mlc.Dataset(jsonld=os.path.join(EX, "airmid_cso_pharma_exports", "croissant.json"))
    rows = list(ds.records("cso_pharma_exports"))
    assert len(rows) == 6811

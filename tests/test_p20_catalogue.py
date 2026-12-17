"""P20: P1-CAT-01 (dcat.jsonld, DCAT-AP 3.0.1), P1-ODCS-01, P1-ODCS-02 (odcs.yaml, ODCS v3.2.0) and the view
generators in lusmid.views_l2 (5.8.2, 5.8.3). FICTIONAL data only."""
import hashlib
import json
import os

import pytest
import yaml

from helpers import write_package
from helpers_l2 import make_gmp, make_public
from lusmid import views_l2
from lusmid.build import build
from lusmid.checks import l2_catalogue
from lusmid.cli import validate
from lusmid.hashing import canonical_hash, embedded_hash
from lusmid.package import load


def edited(maker, folder, fn):
    """A cached copy of a good package, then `fn(built)` edits files on disk (same effect as after=, faster)."""
    b = maker(folder)
    fn(b)
    return b


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def result(b, cid):
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    return by_id(rep)[cid]


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


# ---- good packages and generators -----------------------------------------------------------------------------

@pytest.mark.parametrize("maker,cid", [(make_public, "P1-CAT-01"), (make_gmp, "P1-ODCS-01"),
                                       (make_gmp, "P1-ODCS-02")])
def test_good_packages_pass(tmp_path, maker, cid):
    c = result(maker(tmp_path / "p"), cid)
    assert c["status"] == "pass" and not c.get("findings"), c


@pytest.mark.parametrize("maker,cid,why", [(make_gmp, "P1-CAT-01", "access is public"),
                                           (make_public, "P1-ODCS-01", "public_reference"),
                                           (make_public, "P1-ODCS-02", "public_reference")])
def test_out_of_scope_is_not_run(tmp_path, maker, cid, why):
    c = result(maker(tmp_path / "p"), cid)
    assert c["status"] == "not-run" and why in c["reason"]


@pytest.mark.parametrize("maker,view,other", [(make_public, "dcat.jsonld", "odcs.yaml"),
                                              (make_gmp, "odcs.yaml", "dcat.jsonld")])
def test_build_writes_the_view_for_the_access_with_the_hash(tmp_path, maker, view, other):
    b = maker(tmp_path / "p")
    assert os.path.isfile(os.path.join(b.root, view)) and not os.path.exists(os.path.join(b.root, other))
    pkg = load(b.root)
    with open(pkg.path(view), "rb") as f:
        data = f.read()
    h, err = embedded_hash(view, data)
    assert err == "" and h == canonical_hash(pkg.descriptor) == pkg.lusmid["package_hash"]  # R5-14
    gen = views_l2.generators(pkg.descriptor)[view]
    assert gen(pkg, pkg.descriptor, h) == data  # deterministic: regenerates byte for byte


def test_views_only_from_level2():
    assert views_l2.view_for({"lusmid": {"level_claimed": "1", "access": "public"}}) is None
    assert views_l2.view_for({"lusmid": {"level_claimed": "2", "access": "internal"}}) == "odcs.yaml"
    assert views_l2.view_for({"lusmid": {"level_claimed": "3", "access": "restricted"}}) == "odcs.yaml"
    assert views_l2.view_for({"lusmid": {"level_claimed": "2", "access": "public"}}) == "dcat.jsonld"


def test_level1_package_gets_no_level2_view(tmp_path):
    write_package(str(tmp_path))
    build(str(tmp_path))
    assert not os.path.exists(tmp_path / "dcat.jsonld") and not os.path.exists(tmp_path / "odcs.yaml")


def test_internal_package_gets_odcs_and_passes(tmp_path):
    b = make_gmp(tmp_path / "g", mutate=lambda d: d.desc["lusmid"].__setitem__("access", "internal"))
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    for cid in ("P1-ODCS-01", "P1-ODCS-02"):
        assert by_id(rep)[cid]["status"] == "pass", by_id(rep)[cid]


def test_public_view_content(tmp_path):
    b = make_public(tmp_path / "p")
    with open(os.path.join(b.root, "dcat.jsonld"), encoding="utf-8") as f:
        d = json.load(f)
    assert d["@type"] == "dcat:Dataset" and "dct:license" not in d  # R5-27
    assert d["dct:accessRights"]["@id"].endswith("/access-right/PUBLIC")  # R5-26
    assert [x["@id"] for x in d["dct:conformsTo"]] == ["https://w3id.org/lusmid/spec/0.1"]
    dist = d["dcat:distribution"][0]
    # spec 8.7: EU licence authority URI in DCAT, SPDX ID alongside (P28, spec_issues_P28_catalogue P28C-13)
    assert dist["dct:license"]["@id"] == "http://publications.europa.eu/resource/authority/licence/CC_BY_4_0"
    assert dist["dct:license"]["dct:identifier"] == "CC-BY-4.0"
    assert dist["dct:conformsTo"][0]["@id"].endswith("datapackage.json#/resources/0/schema")
    assert {m["lusmid:claimId"] for m in d["dqv:hasQualityMeasurement"]} == {"q-pub-01", "q-pub-02", "q-pub-03",
                                                                             "q-pub-04"}  # R5-28


def test_gmp_view_content(tmp_path):
    b = make_gmp(tmp_path / "g")
    with open(os.path.join(b.root, "odcs.yaml"), encoding="utf-8") as f:
        d = yaml.safe_load(f)
    assert (d["apiVersion"], d["kind"]) == ("v3.2.0", "DataContract")
    assert [s["server"] for s in d["servers"]] == ["lims:LIMS-01", "mes:MES-01", "historian:HIST-01", "eqms:QMS-01"]
    assert [o["name"] for o in d["schema"]] == ["qc_results", "batch_records", "process_timeseries", "deviations",
                                                "review_status"]
    cons = [c["constraint"] for c in d["context"]["constraints"]]
    assert "Not for: any real GMP decision, such as batch release" in cons
    assert any("IE" in c for c in cons) and any(c.startswith("No external LLM") for c in cons)
    assert {m["username"] for m in d["team"]["members"]} == {"U-6WB3NF", "U-2PL6QE", "U-5KD20M"}


# ---- P1-CAT-01 failures -------------------------------------------------------------------------------------

def edit_json(rel, fn):
    def after(b):
        p = os.path.join(b.root, rel)
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        fn(d)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
    return after


def _dist(d):
    return d["dcat:distribution"][0]


CAT_BREAKS = [
    ("mandatory title", lambda d: d.pop("dct:title"), "fail", "mandatory/range shape", "dct:title is missing"),
    ("mandatory accessURL", lambda d: _dist(d).pop("dcat:accessURL"), "fail", "mandatory/range shape",
     "dcat:accessURL is missing"),
    ("range class", lambda d: _dist(d)["dct:license"].pop("@type"), "fail", "mandatory/range shape",
     "value is not a dct:LicenseDocument"),
    ("max count", lambda d: d.__setitem__("dcat:version", ["1", "2"]), "fail", "mandatory/range shape",
     "dcat:version has more values than allowed"),
    ("recommended keyword", lambda d: d.pop("dcat:keyword"), "warn", "recommended shape", "dcat:keyword is missing"),
    ("conformsTo spec", lambda d: d.__setitem__("dct:conformsTo", []), "fail", "R5-26", "LUSMID spec IRI"),
    ("access rights", lambda d: d["dct:accessRights"].__setitem__(
        "@id", "http://publications.europa.eu/resource/authority/access-right/NON_PUBLIC"), "fail", "R5-26",
     "lusmid.access public needs"),
    ("access rights table", lambda d: d["dct:accessRights"].__setitem__("@id", "https://example.org/open"),
     "fail", "R5-26", "not from the EU access-rights table"),
    ("no access rights", lambda d: d.pop("dct:accessRights"), "fail", "R5-26", "no dct:accessRights"),
    ("licence on dataset", lambda d: d.__setitem__("dct:license", _dist(d)["dct:license"]), "fail", "R5-27",
     "Dataset carries dct:license"),
    ("distribution without licence", lambda d: _dist(d).pop("dct:license"), "fail", "R5-27", "has no dct:license"),
    ("distribution without schema", lambda d: _dist(d).pop("dct:conformsTo"), "fail", "R5-27",
     "no dct:conformsTo pointing to its Table Schema"),
    ("no distribution", lambda d: d.pop("dcat:distribution"), "fail", "R5-27", "no dcat:distribution"),
    ("remote context", lambda d: d.__setitem__("@context", "https://example.org/context.jsonld"), "fail", "R15-03",
     "context by URL"),
]


@pytest.mark.parametrize("label,fn,status,rule,text", CAT_BREAKS, ids=[x[0] for x in CAT_BREAKS])
def test_cat_01_breaks(tmp_path, label, fn, status, rule, text):
    b = edited(make_public, tmp_path / "p", edit_json("dcat.jsonld", fn))
    c = result(b, "P1-CAT-01")
    assert c["status"] == status and text in msgs(c) and rule in msgs(c), c


def test_cat_01_missing_or_broken_file(tmp_path):
    b = edited(make_public, tmp_path / "p", lambda b: os.remove(os.path.join(b.root, "dcat.jsonld")))
    c = result(b, "P1-CAT-01")
    assert c["status"] == "fail" and "dcat.jsonld not found" in msgs(c) and "L2-6" in msgs(c)

    def junk(b):
        with open(os.path.join(b.root, "dcat.jsonld"), "w", encoding="utf-8") as f:
            f.write("{not json")
    c = result(edited(make_public, tmp_path / "q", junk), "P1-CAT-01")
    assert c["status"] == "fail" and "not valid UTF-8 JSON" in msgs(c)


def test_missing_dcat_inputs_warn(tmp_path):
    """Without the lusmid:dcat block the view still validates on the mandatory shapes; recommended ones warn."""
    b = make_public(tmp_path / "p", mutate=lambda d: (d.desc.pop("lusmid:dcat"), d.desc.pop("keywords")))
    c = result(b, "P1-CAT-01")
    assert c["status"] == "warn" and all(f["severity"] == "W" for f in c["findings"])
    assert "dcat:theme is missing" in msgs(c) and "dct:temporal is missing" in msgs(c)


@pytest.fixture
def broken_vendor(monkeypatch):
    real = l2_catalogue._sources()
    fake = dict(real)
    fake["dcat-ap-3.0.1/shacl/shapes.ttl"] = ("0" * 64, real["dcat-ap-3.0.1/shacl/shapes.ttl"][1])
    fake[l2_catalogue.ODCS_SCHEMA] = ("0" * 64, real[l2_catalogue.ODCS_SCHEMA][1])
    for f in (l2_catalogue.vendor_bytes, l2_catalogue.dcat_shapes, l2_catalogue.odcs_validator):
        f.cache_clear()
    monkeypatch.setattr(l2_catalogue, "_sources", lambda: fake)
    yield
    monkeypatch.undo()
    for f in (l2_catalogue.vendor_bytes, l2_catalogue.dcat_shapes, l2_catalogue.odcs_validator):
        f.cache_clear()


def test_vendored_files_are_hash_checked(tmp_path, broken_vendor):
    c = result(make_public(tmp_path / "p"), "P1-CAT-01")
    assert c["status"] == "not-run" and "does not match its sha256" in c["reason"]
    c = result(make_gmp(tmp_path / "g"), "P1-ODCS-01")
    assert c["status"] == "not-run" and "does not match its sha256" in c["reason"]


def test_vendored_hashes_match_sources():
    here = l2_catalogue.VENDOR
    for rel, (sha, url) in l2_catalogue._sources().items():
        with open(os.path.join(here, *rel.split("/")), "rb") as f:
            assert hashlib.sha256(f.read()).hexdigest() == sha, rel
        assert url.startswith("https://") or url.startswith("http://"), rel


# ---- P1-ODCS-01 failures ------------------------------------------------------------------------------------

def edit_yaml(fn):
    def after(b):
        p = os.path.join(b.root, "odcs.yaml")
        with open(p, encoding="utf-8") as f:
            d = yaml.safe_load(f)
        fn(d)
        with open(p, "w", encoding="utf-8") as f:
            yaml.safe_dump(d, f, sort_keys=False, allow_unicode=True)
    return after


def _top_cp(d, prop):
    return next(x for x in d["customProperties"] if x["property"] == prop)


ODCS1_BREAKS = [
    ("schema extra key", lambda d: d.__setitem__("notAnOdcsKey", 1), "ODCS v3.2.0 JSON Schema"),
    ("schema server type", lambda d: d["servers"][0].__setitem__("type", "mainframe"), "ODCS v3.2.0 JSON Schema"),
    ("api version", lambda d: d.__setitem__("apiVersion", "v3.1.0"), "R5-21"),
    ("kind", lambda d: d.__setitem__("kind", "DataProduct"), "R5-21"),
    ("vendor", lambda d: _top_cp(d, "lusmid:spec").__setitem__("vendor", "acme"), "R5-24"),
    ("vendor missing", lambda d: d["schema"][0]["properties"][0]["customProperties"][0].pop("vendor"), "R5-24"),
    ("hash", lambda d: _top_cp(d, "lusmid:packageHash").__setitem__("value", "0" * 64), "R5-14"),
    ("no hash", lambda d: d["customProperties"].remove(_top_cp(d, "lusmid:packageHash")), "R5-14"),
    ("table missing", lambda d: d["schema"].pop(1), "R5-21"),
    ("property order", lambda d: d["schema"][0]["properties"].reverse(), "R5-21"),
    ("quality rule", lambda d: d["schema"][0].pop("quality"), "R5-21"),
    ("team", lambda d: d["team"]["members"].pop(0), "R5-21"),
]


@pytest.mark.parametrize("label,fn,rule", ODCS1_BREAKS, ids=[x[0] for x in ODCS1_BREAKS])
def test_odcs_01_breaks(tmp_path, label, fn, rule):
    b = edited(make_gmp, tmp_path / "g", edit_yaml(fn))
    c = result(b, "P1-ODCS-01")
    assert c["status"] == "fail" and rule in msgs(c), c


def test_odcs_missing_or_broken_file(tmp_path):
    b = edited(make_gmp, tmp_path / "g", lambda b: os.remove(os.path.join(b.root, "odcs.yaml")))
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    for cid in ("P1-ODCS-01", "P1-ODCS-02"):
        c = by_id(rep)[cid]
        assert c["status"] == "fail" and "odcs.yaml not found" in msgs(c)

    def junk(b):
        with open(os.path.join(b.root, "odcs.yaml"), "w", encoding="utf-8") as f:
            f.write("- a list\n- not a contract\n")
    c = result(edited(make_gmp, tmp_path / "h", junk), "P1-ODCS-01")
    assert c["status"] == "fail" and "YAML mapping" in msgs(c)


# ---- P1-ODCS-02 failures ------------------------------------------------------------------------------------

SECRET = "s3cr3t-Value-99"


def _ctx(d):
    return d["context"]["constraints"]


ODCS2_BREAKS = [
    ("user:password in URI", lambda d: d["servers"][0].__setitem__("location", f"https://svc:{SECRET}@lims.example.org/"),
     "user:password@ in a URI", "R5-22"),
    ("password key", lambda d: d["servers"][0]["customProperties"].append(
        {"property": "password", "value": SECRET}), "credential key 'password'", "R5-22"),
    ("token parameter", lambda d: d["servers"][1].__setitem__("description", f"see https://x.example.org/?token={SECRET}"),
     "credential parameter", "R5-22"),
    ("bearer token", lambda d: d["servers"][1].__setitem__("description", f"Bearer {SECRET}{SECRET}"),
     "bearer token", "R5-22"),
    ("private key", lambda d: d["servers"][2].__setitem__("description", "-----BEGIN RSA PRIVATE KEY-----"),
     "private key", "R5-22"),
    ("system of record missing", lambda d: d["servers"].pop(0), "do not name the system of record lims:LIMS-01",
     "R5-22"),
    ("no servers", lambda d: d.pop("servers"), "has no servers", "R5-22"),
    ("not-for item", lambda d: _ctx(d).pop(0), "'Not for' item: any real GMP decision", "R5-23"),
    ("residency", lambda d: _ctx(d)[2]["customProperties"][0].__setitem__("value", ["DE"]), "residency IE",
     "R5-23"),
    ("residency text", lambda d: _ctx(d)[2].__setitem__("constraint", "Process and store only in the EU"),
     "residency IE", "R5-23"),
    ("external llm", lambda d: _ctx(d)[3]["customProperties"][0].__setitem__("value", True),
     "external_llm_allowed = false", "R5-23"),
    ("no instructions", lambda d: d["context"].pop("instructions"), "intended use", "R5-23"),
    ("no context", lambda d: d.pop("context"), "no context block", "R5-23"),
]


@pytest.mark.parametrize("label,fn,text,rule", ODCS2_BREAKS, ids=[x[0] for x in ODCS2_BREAKS])
def test_odcs_02_breaks(tmp_path, label, fn, text, rule):
    b = edited(make_gmp, tmp_path / "g", edit_yaml(fn))
    c = result(b, "P1-ODCS-02")
    assert c["status"] == "fail" and text in msgs(c) and rule in msgs(c), c
    assert SECRET not in json.dumps(c)  # the secret is never echoed


def test_odcs_02_undeclared_residency_and_llm(tmp_path):
    def drop(d):
        d.desc["lusmid"].pop("residency")
        d.desc["lusmid"].pop("external_llm_allowed")
    c = result(make_gmp(tmp_path / "g", mutate=drop), "P1-ODCS-02")
    assert c["status"] == "fail" and "lusmid.residency is not declared" in msgs(c)
    assert "lusmid.external_llm_allowed is not declared" in msgs(c) and "R13-08" in msgs(c)


@pytest.mark.parametrize("value,hit", [
    ("postgres://reader:pw@db.example.org/x", True), ("https://db.example.org/x", False),
    ("Server=x;AccountKey=abc", True), ("AKIAABCDEFGHIJKLMNOP", True), ("ghp_" + "a" * 30, True),
    ("plain description of the LIMS", False), ("eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.sig", True),
])
def test_credential_patterns(value, hit):
    assert bool(l2_catalogue.credential_hits({"description": value})) is hit

"""P08: croissant.json generation and checks P1-CRS-01 to P1-CRS-03. FICTIONAL data only."""
import json
import logging
import os

import pytest

from helpers import CSV, sha, write_package
from lusmid import croissant, hashing
from lusmid.build import build
from lusmid.cli import main, validate

logging.getLogger("absl").setLevel(logging.ERROR)


def checks(folder):
    rep, code = validate(str(folder), quiet=True)
    return {c["id"]: c for c in rep["checks"]}, code


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save_json(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)


def edit_croissant(folder, fn, path="croissant.json"):
    """Edit the croissant file and keep its descriptor bytes/hash in step (so only the CRS checks see it)."""
    p = os.path.join(folder, path)
    d = load_json(p)
    fn(d)
    save_json(p, d)
    b = open(p, "rb").read()
    desc = load_json(os.path.join(folder, "datapackage.json"))
    r = next(r for r in desc["resources"] if r["path"] == path)
    r["bytes"], r["hash"] = len(b), "sha256:" + sha(b)
    save_json(os.path.join(folder, "datapackage.json"), desc)


# ---- generation ----

def test_good_package_croissant_checks_pass(tmp_path):
    write_package(str(tmp_path))
    c, code = checks(tmp_path)
    for cid in ("P1-CRS-01", "P1-CRS-02", "P1-VIEW-01", "P1-HASH-01"):
        assert c[cid]["status"] == "pass", c[cid]
    assert c["P1-CRS-03"]["status"] in ("pass", "n/a-justified")  # one licence: nothing to split
    assert code == 0


def test_generated_fields(tmp_path):
    write_package(str(tmp_path))
    d = load_json(tmp_path / "croissant.json")
    assert d["conformsTo"][:2] == [croissant.CROISSANT_11, croissant.RAI_10]
    assert d["license"] == "https://spdx.org/licenses/CC-BY-4.0.html"
    assert d["rai:dataLimitations"] == "any real batch decision; training or testing a model"
    assert "Three hand-written rows" in d["rai:dataBiases"]
    assert "Known biases" not in d["rai:dataUseCases"] and "Not for" not in d["rai:dataUseCases"]
    assert d["rai:hasSyntheticData"] is True and d["lusmid:syntheticDataStatus"] == "includes_test"
    assert d["lusmid:packageHash"] == hashing.canonical_hash(load_json(tmp_path / "datapackage.json"))
    rs = d["recordSet"][0]
    assert rs["key"] == {"@id": "batches/batch_id"}
    units = {f["name"]: f.get("lusmid:unit") for f in rs["field"]}
    assert units["yield_pct"] == "%"


def test_mlcroissant_loads_records(tmp_path):
    mlc = pytest.importorskip("mlcroissant")
    write_package(str(tmp_path))
    ds = mlc.Dataset(jsonld=str(tmp_path / "croissant.json"))
    rows = list(ds.records("batches"))
    assert len(rows) == 3 and rows[0]["batches/batch_id"] == b"FX-0001"
    assert rows[2]["batches/passed"] is False or rows[2]["batches/passed"] == False  # noqa: E712


def test_build_command_frozen_package_reproduces(tmp_path):
    def m(desc, files):
        desc["lusmid"]["frozen"] = True
    write_package(str(tmp_path), m, croissant=False)
    assert main(["build", str(tmp_path)]) == 0
    first = (tmp_path / "datapackage.json").read_bytes(), (tmp_path / "croissant.json").read_bytes()
    assert main(["build", str(tmp_path)]) == 0
    assert first == ((tmp_path / "datapackage.json").read_bytes(), (tmp_path / "croissant.json").read_bytes())
    c, code = checks(tmp_path)
    assert code == 0, {k: v for k, v in c.items() if v["status"] not in ("pass", "n/a-justified")}


def test_build_strict_lists_what_to_fill(tmp_path, capsys):
    def m(desc, files):
        del desc["homepage"]
        files["README.md"] = files["README.md"].replace(b"### Known biases and gaps", b"### Other notes")
    write_package(str(tmp_path), m, croissant=False)
    assert main(["build", str(tmp_path)]) != 0
    err = capsys.readouterr().err
    assert "homepage" in err and "rai:dataBiases" in err


# ---- P1-CRS-01 ----

def test_crs01_missing_file(tmp_path):
    write_package(str(tmp_path), croissant=False)
    c, _ = checks(tmp_path)
    assert c["P1-CRS-01"]["status"] == "fail" and "lusmid build" in msgs(c["P1-CRS-01"])


def test_crs01_remote_context_and_missing_required(tmp_path):
    write_package(str(tmp_path))

    def bad(d):
        d["@context"] = "https://mlcommons.org/croissant/context.jsonld"
        del d["creator"]
    edit_croissant(str(tmp_path), bad)
    m = msgs(checks(tmp_path)[0]["P1-CRS-01"])
    assert "inline" in m and "creator" in m


def test_crs01_wrong_sha_and_unknown_column(tmp_path):
    write_package(str(tmp_path))

    def bad(d):
        d["distribution"][0]["sha256"] = "0" * 64
        d["recordSet"][0]["field"][1]["source"]["extract"]["column"] = "no_such_column"
    edit_croissant(str(tmp_path), bad)
    m = msgs(checks(tmp_path)[0]["P1-CRS-01"])
    assert "sha256 differs" in m and "no_such_column" in m


def test_crs01_empty_table_yields_no_records(tmp_path):
    def m(desc, files):
        b = CSV.split("\r\n")[0].encode() + b"\r\n"
        files["data/batches.csv"] = b
        desc["resources"][0]["bytes"], desc["resources"][0]["hash"] = len(b), "sha256:" + sha(b)
    write_package(str(tmp_path), m)
    c = checks(tmp_path)[0]["P1-CRS-01"]
    assert c["status"] == "fail" and "no records" in msgs(c)


def test_crs01_stale_croissant_fails_view01(tmp_path):
    write_package(str(tmp_path))
    desc = load_json(tmp_path / "datapackage.json")
    desc["description"] = "Changed after build"
    save_json(tmp_path / "datapackage.json", desc)
    c = checks(tmp_path)[0]
    assert c["P1-VIEW-01"]["status"] == "fail" and "drift" in msgs(c["P1-VIEW-01"])


# ---- P1-CRS-02 ----

def test_crs02_conforms_to_and_rai(tmp_path):
    write_package(str(tmp_path))

    def bad(d):
        d["conformsTo"] = [croissant.CROISSANT_11]
        d["rai:dataBiases"] = ""
        d["rai:hasSyntheticData"] = False
    edit_croissant(str(tmp_path), bad)
    m = msgs(checks(tmp_path)[0]["P1-CRS-02"])
    assert "RAI/1.0" in m and "lusmid/spec/0.1" in m and "rai:dataBiases" in m and "disagree" in m


def test_crs02_sd_version_must_not_be_lusmid(tmp_path):
    write_package(str(tmp_path))
    edit_croissant(str(tmp_path), lambda d: d.update({"sdVersion": "0.1"}))
    assert checks(tmp_path)[0]["P1-CRS-02"]["status"] == "fail"


# ---- P1-CRS-03 ----

def _two_licences(split_ok=True):
    def m(desc, files):
        lb = desc["lusmid"]
        lb["licences"] = [{"name": "CC-BY-4.0"}, {"name": "CC0-1.0"}]
        b = b"code,label,version\r\nPRD-A,Product A,1\r\n"
        files["data/products.csv"] = b
        desc["resources"][0]["licenses"] = [{"name": "CC-BY-4.0"}]
        desc["resources"].append({
            "name": "products", "path": "data/products.csv", "type": "table", "format": "csv",
            "mediatype": "text/csv", "encoding": "utf-8", "bytes": len(b), "hash": "sha256:" + sha(b),
            "lusmid:role": "data", "licenses": [{"name": "CC0-1.0" if split_ok else "CC-BY-4.0"}],
            "schema": {"fields": [{"name": "code", "type": "string", "description": "Code"},
                                  {"name": "label", "type": "string", "description": "Label"},
                                  {"name": "version", "type": "string", "description": "Version"}],
                       "primaryKey": ["code"], "missingValues": [""]}})
    return m


def test_crs03_one_file_per_licence(tmp_path):
    write_package(str(tmp_path), _two_licences())
    assert sorted(f for f in os.listdir(tmp_path) if f.startswith("croissant")) == \
        ["croissant.cc-by-4-0.json", "croissant.cc0-1-0.json"]
    c, _ = checks(tmp_path)
    for cid in ("P1-CRS-01", "P1-CRS-02", "P1-CRS-03"):
        assert c[cid]["status"] == "pass", c[cid]
    d = load_json(tmp_path / "croissant.cc0-1-0.json")
    assert [x["contentUrl"] for x in d["distribution"]] == ["data/products.csv"]


def test_crs03_resource_in_wrong_file_fails(tmp_path):
    write_package(str(tmp_path), _two_licences())

    def bad(d):
        d["distribution"].append({"@type": "cr:FileObject", "@id": "x", "name": "x", "contentUrl": "data/batches.csv",
                                  "encodingFormat": "text/csv", "sha256": "0" * 64})
    edit_croissant(str(tmp_path), bad, "croissant.cc0-1-0.json")
    c = checks(tmp_path)[0]["P1-CRS-03"]
    assert c["status"] == "fail" and "not 'CC0-1.0'" in msgs(c)


def test_crs03_single_croissant_with_two_licences_fails(tmp_path):
    write_package(str(tmp_path), _two_licences())
    (tmp_path / "croissant.json").write_bytes(b"{}")
    c = checks(tmp_path)[0]["P1-CRS-03"]
    assert c["status"] == "fail" and "no single croissant.json" in msgs(c)


def test_crs03_table_without_resource_licence(tmp_path):
    def m(desc, files):
        _two_licences()(desc, files)
        del desc["resources"][0]["licenses"]
    write_package(str(tmp_path), m)
    c = checks(tmp_path)[0]["P1-CRS-03"]
    assert c["status"] == "fail" and "resource-level" in msgs(c)

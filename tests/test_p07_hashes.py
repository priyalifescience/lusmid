"""P07: P1-HASH-01 and P1-VIEW-01, canonical hash and `seal`. FICTIONAL data only."""
import json
import os

import pyarrow as pa
import pyarrow.parquet as pq

from helpers import sha, write_package
from lusmid import hashing
from lusmid.build import seal
from lusmid.cli import validate


def checks(folder):
    rep, _ = validate(str(folder), quiet=True)
    return {c["id"]: c for c in rep["checks"]}, rep


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def desc_of(folder):
    with open(os.path.join(folder, "datapackage.json"), encoding="utf-8") as f:
        return json.load(f)


def frozen(desc, files):
    desc["lusmid"]["frozen"] = True
    desc["lusmid"]["package_hash"] = hashing.canonical_hash(desc)


# ---- canonical hash ----

def test_canonical_hash_ignores_package_hash_and_view_hashes():
    d = {"name": "x", "lusmid": {"package_hash": "a" * 64},
         "resources": [{"path": "SHA256SUMS", "lusmid:role": "view", "bytes": 1, "hash": "sha256:" + "b" * 64},
                       {"path": "data/x.csv", "lusmid:role": "data", "bytes": 2, "hash": "sha256:" + "c" * 64}]}
    h = hashing.canonical_hash(d)
    d["lusmid"]["package_hash"] = "f" * 64
    d["resources"][0]["bytes"] = 99
    assert hashing.canonical_hash(d) == h
    d["resources"][1]["bytes"] = 3
    assert hashing.canonical_hash(d) != h


def test_canonical_hash_independent_of_key_order_and_whitespace(tmp_path):
    write_package(str(tmp_path))
    d = desc_of(tmp_path)
    shuffled = json.loads(json.dumps(d, sort_keys=True))
    assert hashing.canonical_hash(d) == hashing.canonical_hash(shuffled)


# ---- P1-HASH-01 ----

def test_hash01_good_live_and_frozen(tmp_path):
    write_package(str(tmp_path / "live"))
    assert checks(tmp_path / "live")[0]["P1-HASH-01"]["status"] == "pass"
    write_package(str(tmp_path / "frozen"), frozen)
    c, rep = checks(tmp_path / "frozen")
    assert c["P1-HASH-01"]["status"] == "pass", c["P1-HASH-01"]
    assert rep["package"]["canonical_hash"] == desc_of(tmp_path / "frozen")["lusmid"]["package_hash"]


def test_hash01_edited_file_fails(tmp_path):
    write_package(str(tmp_path))
    with open(tmp_path / "data" / "batches.csv", "ab") as f:
        f.write(b"FX-0009,PRD-A,2027-01-07T08:00:00+00:00,90.0,1,true\r\n")
    c = checks(tmp_path)[0]["P1-HASH-01"]
    assert c["status"] == "fail" and "bytes" in msgs(c) and "sha256" in msgs(c)


def test_hash01_same_size_edit_fails(tmp_path):
    write_package(str(tmp_path))
    p = tmp_path / "data" / "batches.csv"
    p.write_bytes(p.read_bytes().replace(b"97.5", b"97.6"))
    c = checks(tmp_path)[0]["P1-HASH-01"]
    assert c["status"] == "fail" and "sha256" in msgs(c) and "bytes" not in msgs(c)


def test_hash01_unlisted_file_fails(tmp_path):
    write_package(str(tmp_path))
    (tmp_path / "data" / "extra.csv").write_bytes(b"a\r\n1\r\n")
    (tmp_path / "evidence").mkdir()
    (tmp_path / "evidence" / "note.txt").write_bytes(b"x")
    c = checks(tmp_path)[0]["P1-HASH-01"]
    assert c["status"] == "fail" and "data/extra.csv" in json.dumps(c) and "evidence/note.txt" in json.dumps(c)


def test_hash01_validator_outputs_are_not_unlisted(tmp_path):
    write_package(str(tmp_path))
    (tmp_path / "conformance_report.json").write_bytes(b"{}")
    (tmp_path / "badge.svg").write_bytes(b"<svg/>")
    assert checks(tmp_path)[0]["P1-HASH-01"]["status"] == "pass"


def test_hash01_frozen_without_or_wrong_package_hash(tmp_path):
    def wrong(desc, files):
        desc["lusmid"]["frozen"] = True
        desc["lusmid"]["package_hash"] = "0" * 64
    write_package(str(tmp_path / "a"), wrong)
    c = checks(tmp_path / "a")[0]["P1-HASH-01"]
    assert c["status"] == "fail" and "differs from the canonical hash" in msgs(c)

    def edited_after_seal(desc, files):
        frozen(desc, files)
        desc["title"] = "Changed after sealing"
    write_package(str(tmp_path / "b"), edited_after_seal)
    assert checks(tmp_path / "b")[0]["P1-HASH-01"]["status"] == "fail"


def test_hash01_missing_listed_file(tmp_path):
    write_package(str(tmp_path))
    os.remove(tmp_path / "data" / "batches.csv")
    c = checks(tmp_path)[0]["P1-HASH-01"]
    assert c["status"] == "fail" and "does not exist" in msgs(c)


def _fileset(extra_unindexed=False, bad_hash=False):
    def m(desc, files):
        imgs = {"images/a.png": b"\x89PNG fictional a", "images/b.png": b"\x89PNG fictional b"}
        files.update(imgs)
        rows = [{"path": p, "bytes": len(b), "sha256": ("0" * 64 if bad_hash and p.endswith("b.png") else sha(b)),
                 "record_id": p[-5]} for p, b in imgs.items()]
        sink = pa.BufferOutputStream()
        pq.write_table(pa.Table.from_pylist(rows), sink)
        idx = sink.getvalue().to_pybytes()
        files["data/images_index.parquet"] = idx
        if extra_unindexed:
            files["images/c.png"] = b"\x89PNG not indexed"
        desc["resources"].append({
            "name": "images-index", "path": "data/images_index.parquet", "type": "table", "format": "parquet",
            "mediatype": "application/vnd.apache.parquet", "bytes": len(idx), "hash": "sha256:" + sha(idx),
            "lusmid:role": "fileset-index",
            "schema": {"fields": [{"name": "path", "type": "string", "description": "Image path"},
                                  {"name": "bytes", "type": "integer", "description": "Size", "lusmid:unit": "By"},
                                  {"name": "sha256", "type": "string", "description": "Image sha256"},
                                  {"name": "record_id", "type": "string", "description": "Fictional record"}],
                       "primaryKey": ["path"], "missingValues": [""]}})
    return m


def test_hash01_fileset_index(tmp_path):
    write_package(str(tmp_path / "ok"), _fileset())
    c = checks(tmp_path / "ok")[0]["P1-HASH-01"]
    assert c["status"] == "pass", c
    write_package(str(tmp_path / "extra"), _fileset(extra_unindexed=True))
    c = checks(tmp_path / "extra")[0]["P1-HASH-01"]
    assert c["status"] == "fail" and "images/c.png" in json.dumps(c)
    write_package(str(tmp_path / "bad"), _fileset(bad_hash=True))
    c = checks(tmp_path / "bad")[0]["P1-HASH-01"]
    assert c["status"] == "fail" and "FileSet index" in msgs(c)


# ---- seal and P1-VIEW-01 ----

def _with_views(desc, files):
    for name in ("SHA256SUMS", "dictionary.csv"):
        desc["resources"].append({"name": name.lower().replace(".", "-"), "path": name, "lusmid:role": "view",
                                  "bytes": 0, "hash": "sha256:" + "0" * 64})
        files[name] = b""


def test_seal_writes_views_and_hash_reproduces(tmp_path):
    write_package(str(tmp_path), _with_views)
    h1 = seal(str(tmp_path))
    first = (tmp_path / "datapackage.json").read_bytes(), (tmp_path / "SHA256SUMS").read_bytes()
    h2 = seal(str(tmp_path))
    assert h1 == h2 and first == ((tmp_path / "datapackage.json").read_bytes(), (tmp_path / "SHA256SUMS").read_bytes())
    c, _ = checks(tmp_path)
    assert c["P1-VIEW-01"]["status"] == "pass", c["P1-VIEW-01"]
    assert c["P1-HASH-01"]["status"] == "pass", c["P1-HASH-01"]
    assert b"data/batches.csv" in first[1]
    assert (tmp_path / "dictionary.csv").read_bytes().startswith(b"table,field,position,title,description")


def test_view01_text_view_drift_fails(tmp_path):
    write_package(str(tmp_path), _with_views)
    seal(str(tmp_path))
    d = desc_of(tmp_path)
    fld = d["resources"][0]["schema"]["fields"][3]
    fld["description"] = "Batch yield, changed after the views were made"
    with open(tmp_path / "datapackage.json", "w", encoding="utf-8") as f:
        json.dump(d, f)
    c = checks(tmp_path)[0]
    assert c["P1-VIEW-01"]["status"] == "fail" and "dictionary.csv" in json.dumps(c["P1-VIEW-01"])


def _json_view(hash_value):
    def m(desc, files):
        desc["resources"].append({"name": "crosswalk", "path": "crosswalk.json", "lusmid:role": "view",
                                  "mediatype": "application/json", "bytes": 0, "hash": "sha256:" + "0" * 64})
        h = hashing.canonical_hash(desc) if hash_value == "right" else hash_value
        b = json.dumps({"lusmid:packageHash": h, "rows": []}).encode() if h else b'{"rows": []}'
        files["crosswalk.json"] = b
        desc["resources"][-1]["bytes"] = len(b)
        desc["resources"][-1]["hash"] = "sha256:" + sha(b)
    return m


def test_view01_json_view_hash(tmp_path):
    write_package(str(tmp_path / "a"), _json_view("right"), croissant=False)
    assert checks(tmp_path / "a")[0]["P1-VIEW-01"]["status"] == "pass"
    write_package(str(tmp_path / "b"), _json_view("1" * 64), croissant=False)
    c = checks(tmp_path / "b")[0]["P1-VIEW-01"]
    assert c["status"] == "fail" and "drift" in msgs(c)
    write_package(str(tmp_path / "c"), _json_view(None), croissant=False)
    c = checks(tmp_path / "c")[0]["P1-VIEW-01"]
    assert c["status"] == "fail" and "lusmid:packageHash" in msgs(c)


def test_view01_view_listed_with_wrong_role(tmp_path):
    def m(desc, files):
        _json_view("right")(desc, files)
        desc["resources"][-1]["lusmid:role"] = "data"
    write_package(str(tmp_path), m)
    c = checks(tmp_path)[0]["P1-VIEW-01"]
    assert c["status"] == "fail" and "role" in msgs(c)


def test_view01_unknown_text_view_warns(tmp_path):
    def m(desc, files):
        b = b"notes\n"
        files["views/notes.txt"] = b
        desc["resources"].append({"name": "notes", "path": "views/notes.txt", "lusmid:role": "view",
                                  "mediatype": "text/plain", "bytes": len(b), "hash": "sha256:" + sha(b)})
    write_package(str(tmp_path), m)
    assert checks(tmp_path)[0]["P1-VIEW-01"]["status"] == "warn"

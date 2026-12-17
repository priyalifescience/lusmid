"""P14 fixes, reviewer B: hashes, Croissant, card, lint. FICTIONAL data only."""
import json
import os

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from helpers import README, sha, write_package
from lusmid import cards, croissant, rules
from lusmid.canonical import canonical_bytes
from lusmid.cli import validate
from lusmid.croissant import BuildError


def checks(folder):
    rep, _ = validate(str(folder), quiet=True)
    return {c["id"]: c for c in rep["checks"]}


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def with_readme(text):
    def m(desc, files):
        files["README.md"] = text.encode()
        r = next(r for r in desc["resources"] if r["path"] == "README.md")
        r["bytes"], r["hash"] = len(files["README.md"]), "sha256:" + sha(files["README.md"])
    return m


def rehash(desc, files, path):
    r = next(r for r in desc["resources"] if r["path"] == path)
    r["bytes"], r["hash"] = len(files[path]), "sha256:" + sha(files[path])


# ---- B1, B12: card sections -------------------------------------------------------------------

def test_b1_code_fence_does_not_shift_sections(tmp_path):
    text = README.replace("Test input for the LUSMID self-check tool.\n",
                          "Test input for the LUSMID self-check tool.\n\n```text\na\nb\nc\nd\ne\nf\n```\n")
    _, body, _ = rules.split_card(text)
    secs = cards.sections(body)
    assert secs["uses"].startswith("Software tests")
    assert "```text" in secs["motivation"]
    write_package(str(tmp_path), with_readme(text))
    assert checks(tmp_path)["P1-CARD-01"]["status"] == "pass"


def test_b12a_setext_heading():
    body = "## Motivation\n\nx\n\nMaintenance\n-----------\n\nKept with the code.\n"
    assert cards.sections(body)["maintenance"] == "Kept with the code."


def test_b12b_heading_only_in_comment_does_not_count():
    body = "## Motivation\n\nx\n\n<!--\n## Maintenance\nquestion\n-->\n"
    assert "maintenance" not in cards.sections(body)


def test_b12c_not_for_subheading():
    assert cards.not_for_items("Tests.\n\n### Not for\n\n- real batches\n- models\n") == ["real batches", "models"]


# ---- B11: front matter that cannot be read ------------------------------------------------------

def test_b11_impossible_date(tmp_path):
    text = README.replace("lusmid_review_date: 2027-01-10", "lusmid_review_date: 2026-02-30")
    write_package(str(tmp_path), with_readme(text))
    c = checks(tmp_path)
    assert c["P1-CARD-01"]["status"] == "fail" and "cannot be read" in msgs(c["P1-CARD-01"])
    assert "internal error" not in msgs(c["P1-CARD-01"])
    assert c["P1-LNT-01"]["status"] == "pass", c["P1-LNT-01"]


# ---- B9, B10: lint -------------------------------------------------------------------------------

def test_b9_underscore_emphasis_is_found():
    hits, _ = rules.lint("Data is _certified_ and *GMP-compliant*.")
    found = {h[2] for h in hits}
    assert "certified" in found and "compliant" in found


def test_b9_letters_still_bound_words():
    hits, _ = rules.lint("uncertifiedness")
    assert not hits


def test_b10_unused_allow_phrase_is_no_exemption(tmp_path):
    hits, used = rules.lint("Each batch has an approval record.")
    assert not hits and not used
    text = README.replace("None.\n", "None. Each batch has an approval record.\n")
    write_package(str(tmp_path), with_readme(text))
    assert checks(tmp_path)["P1-LNT-01"]["status"] == "pass"


# ---- B13: RFC 8785 large integers ---------------------------------------------------------------

def test_b13_large_integers_as_doubles():
    assert canonical_bytes({"a": 9007199254740993}) == b'{"a":9007199254740992}'
    assert canonical_bytes({"a": 10 ** 21}) == b'{"a":1e+21}'
    assert canonical_bytes({"a": 2 ** 53 - 1}) == b'{"a":9007199254740991}'
    assert canonical_bytes({"a": -(10 ** 21)}) == b'{"a":-1e+21}'


# ---- B2, B14: P1-HASH-01 -------------------------------------------------------------------------

def test_b2_live_copy_may_omit_hashes(tmp_path):
    def m(desc, files):
        for r in desc["resources"]:
            r.pop("bytes", None)
            r.pop("hash", None)
    write_package(str(tmp_path), m, croissant=False)
    assert checks(tmp_path)["P1-HASH-01"]["status"] == "pass"


def test_b2_present_hash_still_checked_in_live_copy(tmp_path):
    def m(desc, files):
        desc["resources"][0].pop("bytes")
        desc["resources"][0]["hash"] = "sha256:" + "0" * 64
    write_package(str(tmp_path), m, croissant=False)
    assert checks(tmp_path)["P1-HASH-01"]["status"] == "fail"


def test_b2_frozen_still_needs_hashes(tmp_path):
    def m(desc, files):
        desc["lusmid"]["frozen"] = True
        desc["resources"][0].pop("hash")
    write_package(str(tmp_path), m, croissant=False)
    assert "hash is missing" in msgs(checks(tmp_path)["P1-HASH-01"])


def test_b14a_path_outside_package(tmp_path):
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")

    def m(desc, files):
        desc["resources"].append({"name": "outside", "path": "../outside.json", "lusmid:role": "evidence",
                                  "bytes": 2, "hash": "sha256:" + sha(b"{}")})
    write_package(str(tmp_path / "pkg"), m, croissant=False)
    c = checks(tmp_path / "pkg")["P1-HASH-01"]
    assert c["status"] == "fail" and "leaves the package folder" in msgs(c)


def test_b14b_same_file_listed_twice(tmp_path):
    def m(desc, files):
        r = dict(desc["resources"][1])
        r["name"] = "readme-again"
        desc["resources"].append(r)
    write_package(str(tmp_path), m, croissant=False)
    c = checks(tmp_path)["P1-HASH-01"]
    assert c["status"] == "fail" and "listed twice" in msgs(c)


def test_b14c_upper_case_hex_accepted(tmp_path):
    def m(desc, files):
        r = desc["resources"][0]
        r["hash"] = "sha256:" + r["hash"][7:].upper()
    write_package(str(tmp_path), m, croissant=False)
    assert checks(tmp_path)["P1-HASH-01"]["status"] == "pass"


# ---- B3, B4: FileSets ----------------------------------------------------------------------------

def _fileset(index_paths=None, csv_index=False, extra=None):
    def m(desc, files):
        imgs = {"images/a.png": b"\x89PNG fictional a"}
        imgs.update(extra or {})
        files.update(imgs)
        rows = [{"path": p, "bytes": len(files[p]), "sha256": sha(files[p]), "record_id": str(i)}
                for i, p in enumerate(index_paths or list(imgs))]
        if csv_index:
            idx = ("path,bytes,sha256,record_id\r\n" + "".join(
                f"{r['path']},{r['bytes']},{r['sha256']},{r['record_id']}\r\n" for r in rows)).encode()
            path, fmt, mt = "data/images_index.csv", "csv", "text/csv"
        else:
            sink = pa.BufferOutputStream()
            pq.write_table(pa.Table.from_pylist(rows), sink)
            idx = sink.getvalue().to_pybytes()
            path, fmt, mt = "data/images_index.parquet", "parquet", "application/vnd.apache.parquet"
        files[path] = idx
        desc["resources"].append({
            "name": "images-index", "path": path, "type": "table", "format": fmt, "mediatype": mt,
            "bytes": len(idx), "hash": "sha256:" + sha(idx), "lusmid:role": "fileset-index",
            "schema": {"fields": [{"name": "path", "type": "string", "description": "Image path"},
                                  {"name": "bytes", "type": "integer", "description": "Size", "lusmid:unit": "By"},
                                  {"name": "sha256", "type": "string", "description": "Image sha256"},
                                  {"name": "record_id", "type": "string", "description": "Fictional record"}],
                       "primaryKey": ["path"], "missingValues": [""]}})
    return m


def test_b3_index_entry_under_data_does_not_exempt_the_folder(tmp_path):
    extra = {"data/a.png": b"\x89PNG in data", "data/unlisted.csv": b"x\r\n1\r\n"}
    write_package(str(tmp_path), _fileset(index_paths=["images/a.png", "data/a.png"], extra=extra))
    c = checks(tmp_path)["P1-HASH-01"]
    assert c["status"] == "fail" and "data/unlisted.csv" in json.dumps(c)
    assert "data/a.png" not in json.dumps(c)  # the exact indexed path stays exempt


def test_b4_csv_fileset_index_fails(tmp_path):
    write_package(str(tmp_path), _fileset(csv_index=True))
    c = checks(tmp_path)["P1-HASH-01"]
    assert c["status"] == "fail" and "Parquet" in msgs(c)


def test_b4_fileset_missing_from_croissant(tmp_path):
    write_package(str(tmp_path), _fileset())
    assert checks(tmp_path)["P1-CRS-01"]["status"] == "pass"
    edit_croissant(tmp_path, lambda d: d.__setitem__(
        "distribution", [x for x in d["distribution"] if x["@type"] != "cr:FileSet"]))
    c = checks(tmp_path)["P1-CRS-01"]
    assert c["status"] == "fail" and "cr:FileSet" in msgs(c)


# ---- B5, B16: P1-CRS-01 / 02 ----------------------------------------------------------------------

def edit_croissant(folder, fn, path="croissant.json"):
    p = os.path.join(folder, path)
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    fn(d)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)
    b = open(p, "rb").read()
    dp = os.path.join(folder, "datapackage.json")
    with open(dp, encoding="utf-8") as f:
        desc = json.load(f)
    r = next(r for r in desc["resources"] if r["path"] == path)
    r["bytes"], r["hash"] = len(b), "sha256:" + sha(b)
    with open(dp, "w", encoding="utf-8") as f:
        json.dump(desc, f, indent=2)


def _fo(d):
    return next(x for x in d["distribution"] if x["@type"] == "cr:FileObject")


def test_b5_url_content_mapped_by_name(tmp_path):
    write_package(str(tmp_path))
    edit_croissant(tmp_path, lambda d: _fo(d).__setitem__("contentUrl", "https://internal.example/" + _fo(d)["name"]))
    assert checks(tmp_path)["P1-CRS-01"]["status"] == "pass"


def test_b5_url_that_cannot_be_mapped_fails(tmp_path):
    write_package(str(tmp_path))

    def f(d):
        _fo(d)["contentUrl"] = "https://example.org/x.csv"
        _fo(d)["name"] = "x.csv"
    edit_croissant(tmp_path, f)
    c = checks(tmp_path)["P1-CRS-01"]
    assert c["status"] == "fail" and "cannot be mapped" in msgs(c)


def test_b5_field_without_column_fails(tmp_path):
    write_package(str(tmp_path))

    def f(d):
        for fld in d["recordSet"][0]["field"]:
            fld["source"]["extract"] = {"fileProperty": "fullpath"}
    edit_croissant(tmp_path, f)
    c = checks(tmp_path)["P1-CRS-01"]
    assert c["status"] == "fail" and "extract.column" in msgs(c)


def test_b5_unmapped_descriptor_field_fails(tmp_path):
    write_package(str(tmp_path))
    edit_croissant(tmp_path, lambda d: d["recordSet"][0]["field"].pop())
    c = checks(tmp_path)["P1-CRS-01"]
    assert c["status"] == "fail" and "not mapped" in msgs(c)


def test_b16_rai_list_of_empty_strings_fails(tmp_path):
    write_package(str(tmp_path))
    edit_croissant(tmp_path, lambda d: d.__setitem__("rai:dataBiases", [""]))
    c = checks(tmp_path)["P1-CRS-02"]
    assert c["status"] == "fail" and "rai:dataBiases" in msgs(c)


# ---- B6: strict build needs created_at --------------------------------------------------------

def test_b6_strict_build_needs_created_at(tmp_path):
    from lusmid.package import load
    desc = write_package(str(tmp_path), croissant=False)
    desc["lusmid"].pop("created_at")
    with pytest.raises(BuildError, match="created_at"):
        croissant.generate(load(str(tmp_path)), desc, "0" * 64, strict=True)


# ---- B7: resource-level licences --------------------------------------------------------------

def test_b7_resource_licence_counts():
    desc = {"lusmid": {"licences": [{"name": "CC0-1.0"}]},
            "resources": [{"name": "t", "path": "data/t.csv", "type": "table",
                           "licenses": [{"name": "CC-BY-NC-4.0"}]},
                          {"name": "u", "path": "data/u.csv", "type": "table"}]}
    files = croissant.croissant_files(desc)
    assert set(files.values()) == {"CC0-1.0", "CC-BY-NC-4.0"}
    assert croissant.effective_licence(desc["resources"][0], desc) == "CC-BY-NC-4.0"
    assert croissant.effective_licence(desc["resources"][1], desc) == "CC0-1.0"


def test_b7_crs03_applies_when_a_table_has_its_own_licence(tmp_path):
    def m(desc, files):
        desc["resources"][0]["licenses"] = [{"name": "CC-BY-NC-4.0"}]
    write_package(str(tmp_path), m)
    c = checks(tmp_path)["P1-CRS-03"]
    assert c["status"] != "n/a-justified"


# ---- B15: full IRI hash key -------------------------------------------------------------------

def test_b15_full_iri_hash_accepted():
    from lusmid import hashing
    d = {"@context": {"lusmid": "https://w3id.org/lusmid/terms/"},
         "https://w3id.org/lusmid/terms/packageHash": "abc"}
    assert hashing.embedded_hash("croissant.json", json.dumps(d).encode()) == ("abc", "")
    d = {"@context": {"lm": "https://w3id.org/lusmid/terms/", "lusmid": "https://w3id.org/lusmid/terms/"},
         "lm:packageHash": "def"}
    assert hashing.embedded_hash("croissant.json", json.dumps(d).encode()) == ("def", "")

"""P43: `lusmid seal` (R6-43, R4-19): a full Level 3 package -> development package + sealed test package bound to one
split.json hash. FICTIONAL data only (the helpers_l3 package)."""
import csv
import io
import json
import os

import pytest

from helpers_l3 import make_l3
from lusmid import level3, level3c
from lusmid.checks.l3_splits import record_hashes
from lusmid.cli import main, validate
from lusmid.hashing import canonical_hash
from lusmid.package import load
from lusmid.seal import SealError, _filter_csv, _filter_parquet, seal_set


@pytest.fixture(scope="module")
def full(tmp_path_factory):
    return make_l3(tmp_path_factory.mktemp("p43") / "full", criticality="critical")


@pytest.fixture(scope="module")
def sealed(full, tmp_path_factory):
    base = tmp_path_factory.mktemp("p43s")
    res = seal_set(full.root, str(base / "dev"), str(base / "test"))
    return res


def _test_ids(root):
    rows, _, _ = level3.splits_rows(load(root))
    return {r["record_id"] for r in rows if r["split"] == "test"}, {r["record_id"] for r in rows}


def _files(root):
    out = {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root).replace(os.sep, "/")] = open(p, "rb").read()
    return out


def _read(root, rel):
    with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as f:
        return json.load(f)


def test_seal_summary(full, sealed):
    test_ids, _ = _test_ids(full.root)
    assert sealed["test_records"] == len(test_ids) == 16
    assert sealed["sealed_hash"] == level3c.sealed_hash(load(sealed["test"]))
    assert sealed["development_canonical_hash"] == canonical_hash(load(sealed["development"]).descriptor)
    assert sealed["split_json_sha256"] == level3c.split_json_sha256(load(full.root))


@pytest.mark.parametrize("member", ["development", "test"])
def test_members_pass_levels_1_to_3(full, sealed, member):
    rep, _ = validate(sealed[member], quiet=True, qms_index=full.qms_index, level="3")
    bad = [(c["id"], c["status"]) for c in rep["checks"] if c["status"] in ("fail", "warn")
           or (c["status"] == "not-run" and not str(c.get("reason", "")).startswith(("not in scope", "outside")))]
    if member == "development":  # P53-B4: P3-SPL-04 runs on the whole set, only in a custody run
        assert ("P3-SPL-04", "not-run") in bad
        bad.remove(("P3-SPL-04", "not-run"))
        bad.remove(("P3-LEAK-01", "not-run"))  # CODE01-B CC-22: not-run, non-blocking (R4-18)
        assert bad == [], bad
        return
    assert bad == [] and rep["level3"]["checks_pass"] is True, bad


def test_descriptors(full, sealed):
    src = load(full.root).descriptor
    dev, test = load(sealed["development"]).descriptor, load(sealed["test"]).descriptor
    assert dev["name"] == src["name"] + "-development" and test["name"] == src["name"] + "-sealed-test"
    assert dev["lusmid"]["dataset_role"] == "development" and test["lusmid"]["dataset_role"] == "test"
    assert dev["lusmid"]["level_claimed"] == test["lusmid"]["level_claimed"] == "3+C"
    assert dev["lusmid"]["dataset_version"] == test["lusmid"]["dataset_version"] == src["lusmid"]["dataset_version"]
    paths = {r["path"] for r in dev["resources"]}
    assert level3c.SET in paths and level3c.TEST_MANIFEST not in paths  # CODE01-B CC-21
    tpaths = {r["path"] for r in test["resources"]}
    assert level3c.SET not in tpaths and level3c.TEST_MANIFEST not in tpaths
    for root in (sealed["development"], sealed["test"]):
        with open(os.path.join(root, "README.md"), encoding="utf-8") as f:
            assert "lusmid_level_claimed: 3+C" in f.read().replace('"', "")


def test_no_test_record_ids_in_the_development_package(full, sealed):
    test_ids, all_ids = _test_ids(full.root)
    for rel, data in _files(sealed["development"]).items():
        hits = [t for t in test_ids if t.encode() in data]
        assert hits == [], (rel, hits)
    dev_ids, _ = _test_ids(sealed["development"])
    assert dev_ids == set()
    test_split_ids, test_all = _test_ids(sealed["test"])
    assert test_split_ids == test_all == test_ids


def test_rows_split_between_members(full, sealed):
    name = level3.split_table_names(load(full.root))[0]
    def rows(root):
        p = load(root)
        r = next(r for r in p.descriptor["resources"] if r.get("name") == name)
        with open(p.path(r["path"]), encoding="utf-8", newline="") as f:
            return list(csv.reader(f))
    a, d, t = rows(full.root), rows(sealed["development"]), rows(sealed["test"])
    assert a[0] == d[0] == t[0]
    assert sorted(d[1:] + t[1:]) == sorted(a[1:]) and len(t) - 1 == 16


def test_no_test_manifest_and_no_test_hash_in_the_development_package(full, sealed):
    """CODE01-B CC-21 (R6-43): the seal writes no test manifest, and no file of the development package carries a
    feature hash of a test record."""
    src = load(full.root)
    test_ids, _ = _test_ids(full.root)
    hashes, _ = record_hashes(src, level3.input_features(src))
    secret = {h for (t, rid), h in hashes.items() if rid in test_ids}
    assert len(secret) == 16
    files = _files(sealed["development"])
    assert level3c.TEST_MANIFEST not in files
    for rel, data in files.items():
        assert not [h for h in secret if h.encode() in data], rel


def test_set_json(full, sealed):
    info = _read(sealed["development"], level3c.SET)
    test = load(sealed["test"])
    assert info["development_package"]["name"] == load(sealed["development"]).descriptor["name"]
    assert info["sealed_test_package"]["name"] == test.descriptor["name"]
    assert info["sealed_test_package"]["canonical_hash"] == level3c.sealed_hash(test) == sealed["sealed_hash"]
    assert info["sealed_test_package"]["test_records"] == 16
    assert info["split_json_sha256"] == sealed["split_json_sha256"]
    assert info["sealed_with"].startswith("lusmid seal ")


def test_split_json_identical_in_both_members(full, sealed):
    a = _files(full.root)[level3.SPLIT]
    assert _files(sealed["development"])[level3.SPLIT] == _files(sealed["test"])[level3.SPLIT] == a
    assert level3c.set_binding_problems(load(sealed["development"]), load(sealed["test"])) == []


def test_provenance_seal_activity(sealed):
    for member, root in (("development", sealed["development"]), ("test", sealed["test"])):
        prov = _read(root, level2_rel("PROVENANCE"))
        acts = [a for a in prov["activities"] if a.get("id") == f"act-lusmid-seal-{member}"]
        assert len(acts) == 1 and acts[0]["code"]["script_id"] == "lusmid seal", member


def test_physical_test_object_sets_stay_with_the_sealed_package(tmp_path):
    """R6-15 + R6-43: physical test object IDs name test records, so the development package's retention.json drops
    physical_test_object_sets; the sealed test package keeps them."""
    from helpers_l2 import evidence
    rel = level2_rel("RETENTION")

    def mut(d):
        d.docs[rel] = {
            "$schema": "https://w3id.org/lusmid/schemas/0.1/retention.schema.json",
            "entries": [{"retention_class": "ai_test_evidence", "product_type": "other",
                         "basis": "LUSMID proposal (fictional)", "retain_until": "2036-12-31", "read_only": True,
                         "location_class": "validated_custody_repository", "last_restore_test": "2026-11-30",
                         "restore_test_interval_days": 365,
                         "physical_test_object_sets": [{"location_ref": "ref-gen-log-01", "ids": ["FX-B-0009"],
                                                        "retain_until": "2036-12-31"}]}]}
        d.desc["resources"].insert(-2, evidence("retention", rel, "Retention (R6-15; fictional)"))
    b = make_l3(tmp_path / "full", criticality="critical", mutate=mut)
    seal_set(b.root, str(tmp_path / "d"), str(tmp_path / "t"))
    dev, test = _read(str(tmp_path / "d"), rel), _read(str(tmp_path / "t"), rel)
    assert all("physical_test_object_sets" not in e for e in dev["entries"])
    assert test["entries"][0]["physical_test_object_sets"][0]["ids"] == ["FX-B-0009"]
    assert b"FX-B-0009" not in open(os.path.join(tmp_path, "d", *rel.split("/")), "rb").read()


def level2_rel(name):
    from lusmid import level2
    return getattr(level2, name)


def test_seal_is_deterministic(full, sealed, tmp_path):
    res = seal_set(full.root, str(tmp_path / "d2"), str(tmp_path / "t2"))
    assert res["sealed_hash"] == sealed["sealed_hash"]
    assert res["development_canonical_hash"] == sealed["development_canonical_hash"]
    assert _files(res["development"]) == _files(sealed["development"])
    assert _files(res["test"]) == _files(sealed["test"])


def test_sealed_hash_unchanged_by_test_run_outputs(tmp_path):
    from helpers_l3c import make_set
    b = make_set(tmp_path / "set")
    test = load(b.test_root)
    paths = {r["path"] for r in test.descriptor["resources"]}
    assert set(level3c.TEST_RUN_OUTPUTS) <= paths  # the helper added the test-run outputs after sealing
    assert level3c.sealed_hash(test) == b.sealed_hash == _read(b.dev_root, level3c.SET)["sealed_test_package"][
        "canonical_hash"]
    assert canonical_hash(test.descriptor) != b.sealed_hash


# ---- refusals ---------------------------------------------------------------------------------------------------

def test_refuses_a_member(sealed, tmp_path):
    with pytest.raises(SealError, match="dataset_role is 'development'"):
        seal_set(sealed["development"], str(tmp_path / "d"), str(tmp_path / "t"))
    with pytest.raises(SealError, match="dataset_role is 'test'"):
        seal_set(sealed["test"], str(tmp_path / "d"), str(tmp_path / "t"))
    assert not (tmp_path / "d").exists() and not (tmp_path / "t").exists()


def test_refuses_existing_set_json(full, tmp_path):
    import shutil
    src = tmp_path / "full"
    shutil.copytree(full.root, src)
    (src / "evidence" / "set.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SealError, match="already carries evidence/set.json"):
        seal_set(str(src), str(tmp_path / "d"), str(tmp_path / "t"))


def test_refuses_non_empty_or_shared_output(full, tmp_path):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "x.txt").write_text("x", encoding="utf-8")
    with pytest.raises(SealError, match="not empty"):
        seal_set(full.root, str(tmp_path / "d"), str(tmp_path / "t"))
    with pytest.raises(SealError, match="three different folders"):
        seal_set(full.root, str(tmp_path / "o"), str(tmp_path / "o"))
    with pytest.raises(SealError, match="inside the package"):
        seal_set(full.root, os.path.join(full.root, "dev_out"), str(tmp_path / "t"))
    assert (tmp_path / "d" / "x.txt").exists() and not (tmp_path / "t").exists()


def test_refuses_without_split_json(full, tmp_path):
    import shutil
    src = tmp_path / "full"
    shutil.copytree(full.root, src)
    os.remove(os.path.join(src, *level3.SPLIT.split("/")))
    with pytest.raises(SealError, match="split.json not found"):
        seal_set(str(src), str(tmp_path / "d"), str(tmp_path / "t"))


# ---- byte-preserving filters -----------------------------------------------------------------------------------

def test_filter_csv_keeps_bytes_and_quoted_newlines():
    raw = '﻿id,note\r\nA,"line one\r\nline two"\r\nB,plain\r\nC,"say ""hi"""\r\n'.encode("utf-8")
    out = _filter_csv(raw, {0, 2})
    assert out == '﻿id,note\r\nA,"line one\r\nline two"\r\nC,"say ""hi"""\r\n'.encode("utf-8")
    assert _filter_csv(b"id\nA\nB", {1}) == b"id\nB"  # the last record keeps its (missing) line end
    assert _filter_csv(b"id\nA\nB", {0}) == b"id\nA\n"


def test_filter_parquet_keeps_rows_and_compression(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq
    p = tmp_path / "t.parquet"
    pq.write_table(pa.table({"batch_id": ["FX-1", "FX-2", "FX-3"], "v": [1.0, 2.0, 3.0]}), p, compression="zstd")
    out = _filter_parquet(str(p), {0, 2})
    t = pq.read_table(io.BytesIO(out))
    assert t.column("batch_id").to_pylist() == ["FX-1", "FX-3"] and t.schema == pq.read_table(p).schema
    assert pq.ParquetFile(io.BytesIO(out)).metadata.row_group(0).column(0).compression == "ZSTD"
    assert _filter_parquet(str(p), {0, 2}) == out


# ---- command line -----------------------------------------------------------------------------------------------

def test_cli_seal(full, sealed, tmp_path, capsys):
    code = main(["seal", full.root, "--dev-out", str(tmp_path / "d"), "--test-out", str(tmp_path / "t")])
    out = capsys.readouterr().out
    assert code == 0 and sealed["sealed_hash"] in out and "controlled repository" in out
    assert _files(str(tmp_path / "d")) == _files(sealed["development"])


def test_cli_seal_refusal_exit_3(sealed, tmp_path, capsys):
    code = main(["seal", sealed["test"], "--dev-out", str(tmp_path / "d"), "--test-out", str(tmp_path / "t")])
    cap = capsys.readouterr()
    assert code == 3 and "cannot seal" in cap.err + cap.out
    assert not (tmp_path / "d").exists() and not (tmp_path / "t").exists()

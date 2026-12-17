"""P49 fixer A: review findings on `lusmid seal` (R6-43, R4-19) and P3C-SEP-01 / P3C-IND-01 (module C custody and
separation), and the known issues P47-2, P47-4, P47-5, P44-1. Decisions: build/spec_issues_P49_A.md.
FICTIONAL data only: every package and set is built by tests/helpers_l3.py and tests/helpers_l3c.py."""
import codecs
import csv
import io
import json
import os
import zipfile

import pytest

from helpers_l2 import S, csv_bytes, evidence, fld, list_hash, sha
from helpers_l3 import ENGINEER, QMS_SYSTEM, RETRIEVED, hitl_parquet, hitl_rows, make_l3
from helpers_l3c import make_set
from helpers_l3c_p44 import DATA, read_csv, rebind, row_of, run, sealed_ids, write_csv
from lusmid import level2, level3, level3c
from lusmid.cli import main, validate
from lusmid.package import load
from lusmid.seal import SealError, seal_set

INDEX = "data/images_index.parquet"
TEST_IDS_FULL = ["FX-B-0009", "FX-B-0010", "FX-B-0011", "FX-B-0012", "FX-B-0021", "FX-B-0022"]


def msgs(res):
    return [f.message for f in res.findings]


def failed(res, *texts, sev="E"):
    hits = [f for f in res.findings if f.severity == sev and all(t in f.message for t in texts)]
    assert hits, (res.status, msgs(res))
    return hits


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


def _seal_activity(root, member):
    prov = _read(root, level2.PROVENANCE)
    return next(a for a in prov["activities"] if a.get("id") == f"act-lusmid-seal-{member}")


def _not_passing(rep):
    return [(c["id"], c["status"]) for c in rep["checks"] if c["status"] in ("fail", "warn")
            or (c["status"] == "not-run" and not str(c.get("reason", "")).startswith(("not in scope", "outside")))]


def _parquet(rows):
    import pyarrow as pa
    import pyarrow.parquet as pq
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows), buf)
    return buf.getvalue()


def _parquet_rows(data_or_path):
    import pyarrow.parquet as pq
    src = io.BytesIO(data_or_path) if isinstance(data_or_path, bytes) else data_or_path
    return pq.read_table(src).to_pylist()


# ---- R1-1: FileSet files of test records (seal splits the index; SEP-01 finds them) ----------------------------

def add_images(d):
    """Full draft: one fictional image per batch, named '<batch_id>_top.png', in a FileSet index (R5-37)."""
    ids = [f"FX-B-{i:04d}" for i in range(1, 49)]
    imgs = {f"images/{i}_top.png": b"\x89PNG fictional image of " + i.encode() for i in ids}
    d.files.update(imgs)
    idx = _parquet([{"path": p, "batch_id": p.split("/")[1][:9], "bytes": len(b), "sha256": sha(b)}
                    for p, b in imgs.items()])  # batch_id: record metadata (R5-37; CODE01-B CC-23)
    d.files[INDEX] = idx
    res = d.desc["resources"]
    at = next((i for i, r in enumerate(res) if r.get("lusmid:role") in ("card", "view")), len(res))
    res.insert(at, {
        "name": "images-index", "path": INDEX, "type": "table", "format": "parquet",
        "mediatype": "application/vnd.apache.parquet", "lusmid:role": "fileset-index",
        "description": "Top-view images of the fictional batches",
        "schema": {"fields": [fld("path", "string", "Image path"),
                              fld("batch_id", "string", "Fictional batch"),
                              fld("bytes", "integer", "Size", **{"lusmid:unit": "By"}),
                              fld("sha256", "string", "Image sha256")],
                   "primaryKey": ["path"], "missingValues": [""]}})
    d.docs["provenance.json"]["activities"][0]["generated"].append(
        {"entity": INDEX, "sha256": sha(idx), "row_count": len(ids)})


@pytest.fixture(scope="module")
def image_set(tmp_path_factory):
    return make_set(tmp_path_factory.mktemp("p49img") / "set", mutate=add_images)


def test_id_token_pattern_treats_underscore_as_a_separator():
    rx = level3c.id_token_pattern(["FX-B-0009"])
    assert rx.findall("images/FX-B-0009_top.png") == ["FX-B-0009"]
    assert rx.findall("images/FX-B-0009.png and FX-B-0009/x") == ["FX-B-0009", "FX-B-0009"]
    assert rx.findall("FX-B-00091 FX-B-0009-2 AFX-B-0009 x-FX-B-0009") == []
    assert level3c.id_token_pattern(["FX-B-0009"], ignore_case=True).findall("fx-b-0009_top") == ["fx-b-0009"]


def test_seal_withholds_the_files_of_test_records(image_set):
    b = image_set
    test_ids = set(b.draft.notes["test_ids"])
    dev_imgs = sorted(os.listdir(os.path.join(b.dev_root, "images")))
    assert len(dev_imgs) == 32 and not [f for f in dev_imgs if f[:9] in test_ids]
    dev_rows = _parquet_rows(os.path.join(b.dev_root, *INDEX.split("/")))
    assert len(dev_rows) == 32 and not [r for r in dev_rows if r["path"].split("/")[1][:9] in test_ids]
    assert len(_parquet_rows(os.path.join(b.test_root, *INDEX.split("/")))) == 48  # the sealed package keeps all
    assert _seal_activity(b.dev_root, "development")["parameters"]["withheld_from_development"] == {
        INDEX: 16, "fileset files": 16}
    for rel, data in _files(b.dev_root).items():
        assert not [t for t in test_ids if t.encode() in data], rel


def test_image_set_passes_a_custody_run(image_set):
    rep, code = image_set.validate()
    bad = [x for x in _not_passing(rep) if x[0] != "P3-LEAK-01"]  # W: no perceptual-hash library (R6-32)
    assert bad == [] and rep["level3"]["would_confirm"] is True and code == 0, bad


def test_sep01_finds_test_record_files_in_the_development_package(tmp_path):
    def mut(s):
        rows = _parquet_rows(os.path.join(s.dev.root, *INDEX.split("/")))
        t1, t2 = sealed_ids(s)[0], sealed_ids(s)[1]
        a = open(os.path.join(s.test.root, "images", f"{t1}_top.png"), "rb").read()
        c = open(os.path.join(s.test.root, "images", f"{t2}_top.png"), "rb").read()
        s.dev.files[f"images/{t1}_top.png"] = a  # its own name
        s.dev.files["images/reference_view_a.png"] = c  # renamed: only the bytes give it away
        rows += [{"path": f"images/{t1}_top.png", "batch_id": t1, "bytes": len(a), "sha256": sha(a)},
                 {"path": "images/reference_view_a.png", "batch_id": "", "bytes": len(c), "sha256": sha(c)}]
        s.dev.files[INDEX] = _parquet(rows)
    b = make_set(tmp_path / "set", mutate=add_images, mutate_dev=mut)
    t1 = b.draft.notes["test_ids"][0]
    res, _ = run(b, "P3C-SEP-01")
    f = failed(res, f"FileSet index {INDEX} has 1 row for files of test records")
    assert f[0].where == INDEX
    failed(res, "1 file of the development package has a")
    failed(res, "2 development files with the same bytes (sha256)", "images/reference_view_a.png")
    assert not [m for m in msgs(res) if t1 in m]  # CODE01-B CC-24: no test record ID in a finding


# ---- R1-2: test rows in a data table that split.json does not name ---------------------------------------------

def test_sep01_hashes_data_tables_split_json_does_not_name(tmp_path):
    def mut(s):
        h, _rows = read_csv(s.dev, DATA)
        row = list(row_of(s.test, DATA, sealed_ids(s)[3]))
        row[h.index("batch_id")] = "REF-001"
        write_csv(s.dev, "data/reference_batches.csv", h, [row])
        src = next(r for r in s.dev.desc["resources"] if r.get("path") == DATA)
        new = {k: v for k, v in src.items() if k not in ("bytes", "hash", "sha256")}
        new.update(name="reference_batches", path="data/reference_batches.csv", description="Reference batches")
        s.dev.resources.append(new)
    b = make_set(tmp_path / "set", mutate_dev=mut)
    assert _read(b.dev_root, level3.SPLIT)["tables"] == ["batch_features"]
    res, _ = run(b, "P3C-SEP-01")
    f = failed(res, "data table 'reference_batches', which split.json does not name, has 1 row", "REF-001",
               "in any table and under any record ID")
    assert f[0].where == "data/reference_batches.csv"


def test_sep01_message_for_identical_features_under_another_id(tmp_path):
    """P44-1 kept: R6-43 forbids test rows in the development package whatever their ID (no justification)."""
    def mut(s):
        h, rows = read_csv(s.dev, DATA)
        src = list(row_of(s.test, DATA, sealed_ids(s)[0]))
        for f in ("granulation_temp", "dryer_inlet_temp", "tablet_hardness", "api_moisture"):
            rows[0][h.index(f)] = src[h.index(f)]
        write_csv(s.dev, DATA, h, rows)
    res, _ = run(make_set(tmp_path / "set", mutate_dev=mut), "P3C-SEP-01")
    failed(res, "1 development row with the same normalised feature values", "whatever record ID they carry",
           "no justification can lift this")


# ---- R1-3 + not-proven items: every listed file is searched, never silently ------------------------------------

def test_sep01_searches_every_listed_file(tmp_path):
    def mut(s):
        ids = sealed_ids(s)
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w") as z:
            z.writestr("xl/sharedStrings.xml", f"<sst><si><t>{ids[5]}</t></si></sst>")
        files = {
            "evidence/notes.html": (f"<p>reviewed test batch {ids[0]}</p>".encode(), "text/html"),
            "evidence/notes.jsonl": (json.dumps({"record_id": ids[1]}).encode() + b"\n", "application/x-ndjson"),
            "evidence/notes_utf16.txt": (f"batch {ids[2]} re-tested".encode("utf-16"), "text/plain"),
            "evidence/notes_lower.md": (f"batch {ids[3].lower()} re-tested".encode(), "text/markdown"),
            "evidence/review.json": (json.dumps({"reviewed": {"physical_test_object_sets": [ids[4]]}}).encode(),
                                     "application/json"),
            "evidence/sheet.xlsx": (zbuf.getvalue(), "application/vnd.openxmlformats-officedocument."
                                                     "spreadsheetml.sheet"),
            "evidence/notes_utf16le.txt": (codecs.encode(f"batch {ids[6]}", "utf-16-le"), "text/plain"),
            "evidence/blob.bin": (b"\x00\x01\x02\x03 fictional binary", "application/octet-stream"),
        }
        for k, (rel, (data, mt)) in enumerate(sorted(files.items())):
            s.dev.files[rel] = data
            s.dev.resources.append({"name": f"extra-{k}", "path": rel, "lusmid:role": "evidence",
                                    "mediatype": mt, "description": "review notes (fictional)"})
    b = make_set(tmp_path / "set", mutate_dev=mut)
    ids = b.draft.notes["test_ids"]
    res, _ = run(b, "P3C-SEP-01")
    for rel, i in (("evidence/notes.html", 0), ("evidence/notes.jsonl", 1), ("evidence/notes_utf16.txt", 2),
                   ("evidence/notes_lower.md", 3), ("evidence/review.json", 4), ("evidence/sheet.xlsx", 5),
                   ("evidence/notes_utf16le.txt", 6)):
        f = failed(res, f"{rel} names 1 test record ID of the sealed test package (IDs not shown")
        assert f[0].where == rel and not any(ids[i] in m for m in msgs(res))
    f = failed(res, "evidence/blob.bin is not a text, JSON, Parquet or ZIP format", "raw bytes only", sev="W")
    assert f[0].where == "evidence/blob.bin"


def test_sep01_still_skips_physical_sets_only_in_retention_json_text_search(tmp_path):
    """retention.json's physical_test_object_sets are reported once by their own rule, not again by the search."""
    def mut(s):
        s.dev.docs[level3c.RETENTION]["entries"][0]["physical_test_object_sets"] = [
            {"location_ref": "ref-custody-acl-01", "ids": [sealed_ids(s)[0]], "retain_until": "2036-12-31"}]
    res, _ = run(make_set(tmp_path / "set", mutate_dev=mut), "P3C-SEP-01")
    assert len(res.findings) == 1 and "physical_test_object_sets" in res.findings[0].message, msgs(res)


# ---- R1-4, P47-2, P47-5: hitl_log / retention_inputs rows of test records; the seal's code pointer -------------

def _gmp_full(folder, code_ref_kind="validation_report"):
    def mut(d):
        rows = hitl_rows()
        for r, tid in zip(rows, TEST_IDS_FULL[:3]):
            r["record_id"] = tid  # human review of three test batches during the acceptance test (fictional)
        d.files["evidence/hitl_log.parquet"] = hitl_parquet(rows)
        # per-batch retention inputs (R6-15) for every batch, test batches included (P47-2)
        d.files[level2.RETENTION_INPUTS] = csv_bytes(
            ["batch_id", "expiry_date", "qp_certification_date", "last_trial_end_date", "note"],
            [[f"FX-B-{i:04d}", "2028-10-31", "2026-10-20", "", "fictional"] for i in range(1, 49)])
        d.docs[level2.RETENTION] = {"$schema": S + "retention.schema.json", "entries": [
            {"retention_class": "batch_record_commercial", "product_type": "commercial",
             "basis": "Chapter 4 consultation draft s.4.77 (draft value): longer of expiry + 1 year and QP "
                      "certification + 5 years (fictional)",
             "retain_until": "2031-10-20", "read_only": True, "location_class": "eqms_read_only_archive",
             "last_restore_test": "2026-10-01"}]}
        d.desc["resources"].insert(-2, evidence("retention", level2.RETENTION, "Retention (R6-15; fictional)"))
        d.desc["resources"].insert(-2, evidence("retention_inputs", level2.RETENTION_INPUTS,
                                                "Per-batch retention inputs (R6-15; fictional)", "text/csv"))
        d.docs["evidence/refs.json"]["refs"].append(
            {"ref_id": "ref-val-lusmid-01", "kind": code_ref_kind, "system": QMS_SYSTEM,
             "document_id": "FX-VAL-LUSMID-01", "version": "1", "retrieved_at": RETRIEVED, "attested_by": ENGINEER})
    return make_l3(folder, record_class="gmp_record", hitl=True, criticality="critical", mutate=mut)


@pytest.fixture(scope="module")
def gmp(tmp_path_factory):
    base = tmp_path_factory.mktemp("p49gmp")
    full = _gmp_full(str(base / "full"))
    res = seal_set(full.root, str(base / "dev"), str(base / "test"), code_ref="ref-val-lusmid-01")
    return full, res


def test_seal_filters_hitl_and_retention_inputs_rows_of_test_records(gmp):
    full, res = gmp
    test_ids = {r["record_id"] for r in csv.DictReader(open(os.path.join(res["test"], *level3.SPLITS.split("/")),
                                                            encoding="utf-8"))}
    dev_hitl = _parquet_rows(os.path.join(res["development"], *level3.HITL_LOG.split("/")))
    assert len(dev_hitl) == 3 and not {r["record_id"] for r in dev_hitl} & test_ids
    assert len(_parquet_rows(os.path.join(res["test"], *level3.HITL_LOG.split("/")))) == 6
    ri = level2.RETENTION_INPUTS
    dev_ri = {r["batch_id"] for r in csv.DictReader(open(os.path.join(res["development"], *ri.split("/")),
                                                         encoding="utf-8"))}
    test_ri = {r["batch_id"] for r in csv.DictReader(open(os.path.join(res["test"], *ri.split("/")),
                                                          encoding="utf-8"))}
    assert dev_ri and not dev_ri & test_ids and test_ids <= test_ri
    assert res["withheld_from_development"] == {level3.HITL_LOG: 3, ri: 16}
    assert _seal_activity(res["development"], "development")["parameters"]["withheld_from_development"] == \
        res["withheld_from_development"]
    for rel, data in _files(res["development"]).items():
        assert not [t for t in test_ids if t.encode() in data], rel


def test_filtered_members_keep_their_lineage_and_retention(gmp):
    full, res = gmp
    for member in ("development", "test"):
        rep, _ = validate(res[member], quiet=True, qms_index=full.qms_index, level="3")
        by = {c["id"]: c for c in rep["checks"]}
        for cid in ("P1-LIN-01", "P1-XFR-01", "P1-HASH-01", "P3-HIT-01"):
            assert by[cid]["status"] == "pass", (member, by[cid])
        ret = [f["message"] for f in by["P2-RET-01"].get("findings", [])]
        assert not [m for m in ret if "retention_inputs" in m or "maximum" in m], (member, ret)
        lin2 = [f["message"] for f in by["P1-LIN-02"].get("findings", [])]
        assert not [m for m in lin2 if "act-lusmid-seal" in m], (member, lin2)


def test_seal_code_ref_is_written_into_the_seal_activity(gmp):
    _full, res = gmp
    assert res["warnings"] == []
    for member, root in (("development", res["development"]), ("test", res["test"])):
        code = _seal_activity(root, member)["code"]
        assert code == {"script_id": "lusmid seal", "script_version": code["script_version"],
                        "validation_report_ref": "ref-val-lusmid-01"}


def test_seal_without_code_ref_warns_for_gmp_record(gmp, tmp_path):
    full, _ = gmp
    res = seal_set(full.root, str(tmp_path / "d"), str(tmp_path / "t"))
    assert any("--code-ref" in w and "P1-LIN-02" in w for w in res["warnings"])
    rep, _ = validate(res["development"], quiet=True, qms_index=full.qms_index, level="2")
    lin2 = next(c for c in rep["checks"] if c["id"] == "P1-LIN-02")
    assert any("act-lusmid-seal-development" in f["message"] for f in lin2["findings"])


@pytest.mark.parametrize("ref,text", [("ref-nope-01", "is not listed in evidence/refs.json"),
                                      ("ref-gen-log-01", "change_control or validation_report is required")])
def test_seal_refuses_a_bad_code_ref(gmp, tmp_path, ref, text):
    full, _ = gmp
    with pytest.raises(SealError, match=text):
        seal_set(full.root, str(tmp_path / "d"), str(tmp_path / "t"), code_ref=ref)
    assert not (tmp_path / "d").exists() and not (tmp_path / "t").exists()


def test_cli_seal_code_ref(gmp, tmp_path, capsys):
    full, res = gmp
    code = main(["seal", full.root, "--dev-out", str(tmp_path / "d"), "--test-out", str(tmp_path / "t"),
                 "--code-ref", "ref-val-lusmid-01"])
    out = capsys.readouterr().out
    assert code == 0 and "withheld from the development package: evidence/hitl_log.parquet (3)" in out
    assert _files(str(tmp_path / "d")) == _files(res["development"])


# ---- R1-5: nested output folders -------------------------------------------------------------------------------

@pytest.mark.parametrize("nest", ["test_in_dev", "dev_in_test"])
def test_seal_refuses_nested_output_folders(gmp, tmp_path, nest):
    full, _ = gmp
    outer, inner = str(tmp_path / "o"), str(tmp_path / "o" / "sealed")
    dev, test = (outer, inner) if nest == "test_in_dev" else (inner, outer)
    with pytest.raises(SealError, match="may not lie inside each other"):
        seal_set(full.root, dev, test)
    assert not os.path.exists(outer)


# ---- P47-4: transfer recount with a data table that is not split -----------------------------------------------

def test_seal_recounts_transfer_over_every_data_table(tmp_path):
    lines = b"line_id,line_name\r\nL1,Fictional line one\r\nL2,Fictional line two\r\n"

    def mut(d):
        d.files["data/lines.csv"] = lines
        res = d.desc["resources"]
        at = next(i for i, r in enumerate(res) if r.get("path") == "data/batch_features.csv") + 1
        res.insert(at, {"name": "lines", "path": "data/lines.csv", "type": "table", "format": "csv",
                        "mediatype": "text/csv", "lusmid:role": "data", "description": "Fictional lines",
                        "schema": {"fields": [fld("line_id", "string", "Line"), fld("line_name", "string", "Name")],
                                   "primaryKey": ["line_id"], "missingValues": [""]}})
        prov = d.docs["provenance.json"]
        prov["activities"][0]["generated"].append({"entity": "data/lines.csv", "sha256": sha(lines), "row_count": 2})
        t = prov["transfer"]
        t["source_count"] += 2
        t["package_count"] += 2
        data = d.files["data/batch_features.csv"]
        t["control_totals"]["after"] = list_hash([("data/batch_features.csv", sha(data)), ("data/lines.csv",
                                                                                            sha(lines))])
    full = make_l3(tmp_path / "full", criticality="critical", mutate=mut)
    assert "transfer" in _read(full.root, level2.PROVENANCE) and \
        "resources" not in _read(full.root, level2.PROVENANCE)["transfer"]
    assert level3.split_table_names(load(full.root)) == ["batch_features"]
    rep, _ = validate(full.root, quiet=True, qms_index=full.qms_index, level="2")
    assert next(c for c in rep["checks"] if c["id"] == "P1-XFR-01")["status"] == "pass"
    res = seal_set(full.root, str(tmp_path / "d"), str(tmp_path / "t"))
    for member, n in (("development", 32 + 2), ("test", 16 + 2)):
        assert _read(res[member], level2.PROVENANCE)["transfer"]["package_count"] == n
        rep, _ = validate(res[member], quiet=True, qms_index=full.qms_index, level="2")
        xfr = next(c for c in rep["checks"] if c["id"] == "P1-XFR-01")
        assert xfr["status"] == "pass", (member, xfr)


# ---- R1-7: set binding compares dataset_version ----------------------------------------------------------------

def test_set_binding_compares_dataset_version(tmp_path):
    def mut(s):
        s.dev.desc["lusmid"]["dataset_version"] = "7.0.0"
    b = make_set(tmp_path / "set", mutate_dev=mut)
    res, _ = run(b, "P3C-SEP-01")
    failed(res, "the development package has dataset_version '7.0.0' and the sealed test package")
    probs = level3c.set_binding_problems(load(b.dev_root), None)
    assert any("dataset_version" in p and "'7.0.0'" in p for p in probs), probs


def test_set_binding_compares_set_json_dataset_version(tmp_path):
    def mut(s):
        info = json.load(open(os.path.join(s.dev.root, *level3c.SET.split("/")), encoding="utf-8"))
        info["sealed_test_package"]["dataset_version"] = "0.9.0"
        s.dev.docs[level3c.SET] = info
    res, _ = run(make_set(tmp_path / "set", mutate_dev=mut), "P3C-SEP-01")
    failed(res, "evidence/set.json lists the sealed test package's dataset_version '0.9.0'")


# ---- not proven: IND-01 empty lists; a sealed test package alone claiming 3+C ---------------------------------

@pytest.mark.parametrize("key", ["test_access_ids", "development_ids"])
def test_ind01_empty_id_list_fails(tmp_path, key):
    def mut(s):
        rebind(s, key, [], "ref-empty-export-01")
    res, _ = run(make_set(tmp_path / "set", mutate_dev=mut), "P3C-IND-01")
    f = failed(res, f"({key}.ids) is empty", "R6-44")
    assert f[0].where == f"{level3c.CUSTODY}#{key}"


def test_sealed_test_package_alone_never_would_confirm(tmp_path):
    """A sealed test package checked alone with its 3+C claim: module C counts as present (it is a member of a
    set), so the R4-06a statement (test split distributed with the development data) is not made, but 3+C is never
    would-confirmed from it: the claim is checked from the development package (R4-19)."""
    from lusmid.report import LEVEL3_NO_C
    b = make_set(tmp_path / "set")
    rep, _ = validate(b.test_root, quiet=True, qms_index=b.qms_index)
    assert rep["level_claimed"] == "3+C" and rep["level3"]["would_confirm"] is False
    assert "development package" in rep["level3"]["reason"] and "R4-19" in rep["level3"]["reason"]
    assert LEVEL3_NO_C not in rep["statements"]

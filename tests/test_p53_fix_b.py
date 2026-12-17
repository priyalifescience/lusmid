"""P53 fixer B: regression tests for the second independent review of the Level 3 and module C checks
(build/review_P53_B.md, findings B1 to B9). Decisions: build/spec_issues_P53_B.md (IDs P53-B1 ...).

FICTIONAL data only: every package is a copy of a committed conformance fixture (conformance/level3/fixtures/good_full,
good_development; conformance/level3c/fixtures/good), changed on disk and rebuilt, or sealed with lusmid.seal.
Each variant is checked by running the one check (registry.run_check) with the options of a Level 3 or 3+C run.
"""
import csv
import hashlib
import io
import json
import os
import shutil

import pytest

from lusmid import level2, level3, level3c, scoping, tables
from lusmid.build import build
from lusmid.cli import _load_checks
from lusmid.package import load
from lusmid.registry import REGISTRY, run_check
from lusmid.seal import seal_set

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L3 = os.path.join(ROOT, "conformance", "level3")
L3C = os.path.join(ROOT, "conformance", "level3c")
FULL = os.path.join(L3, "fixtures", "good_full")
FULL_Q = os.path.join(L3, "qms", "good_full_qms_index.csv")
DEVPKG = os.path.join(L3, "fixtures", "good_development")
DEVPKG_Q = os.path.join(L3, "qms", "good_development_qms_index.csv")
SET = os.path.join(L3C, "fixtures", "good")
SET_Q = os.path.join(L3C, "qms", "good_qms_index.csv")
DATA = "data/batch_features.csv"


# ---- helpers -----------------------------------------------------------------------------------------------------

class Opts:
    def __init__(self, level=3, claim="3", qms_index=None, custody_env=None):
        self.level, self.level_claimed = level, claim
        self.qms_index, self.custody_env = qms_index, custody_env


def sha(b):
    return hashlib.sha256(b).hexdigest()


def file_sha(root, rel):
    with open(os.path.join(root, *rel.split("/")), "rb") as f:
        return sha(f.read())


def check(root, cid, qms=None, custody=None, claim="3"):
    _load_checks()
    tables.clear_cache()
    return run_check(REGISTRY[cid], load(root), Opts(claim=claim, qms_index=qms, custody_env=custody))


def msgs(res, sev=None):
    return [f.message for f in res.findings if sev is None or f.severity == sev]


def has(res, sev, *parts):
    return any(all(p in m for p in parts) for m in msgs(res, sev))


def copy_pkg(src, dst):
    shutil.copytree(src, dst)
    return str(dst)


def copy_qms(src, dst, edit=None):
    """Copy a QMS index (+ .meta.json); `edit(header, rows)` may change the rows."""
    with open(src, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    if edit:
        edit(rows[0], rows[1:])
    with open(dst, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    shutil.copyfile(os.path.splitext(src)[0] + ".meta.json", os.path.splitext(str(dst))[0] + ".meta.json")
    return str(dst)


def rebind(header, rows, ref_id, sha256):
    for r in rows:
        if r[0] == ref_id:
            r[header.index("bound_sha256")] = sha256


def edit_json(root, rel, fn):
    p = os.path.join(root, *rel.split("/"))
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    fn(d)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=2)
        f.write("\n")


def edit_csv(root, rel, fn):
    p = os.path.join(root, *rel.split("/"))
    with open(p, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]
    fn(header, body)
    with open(p, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([header] + body)


def fix_data_hash(root, rel=DATA):
    """After a data edit: the provenance outputs, control total and split.json dataset_hash follow the new file, so
    only the rule under test breaks."""
    new = file_sha(root, rel)
    lst = sha(f"{new}  {rel}\n".encode())

    def prov(d):
        for a in d["activities"]:
            for g in a.get("generated", []):
                if isinstance(g, dict) and g.get("entity") == rel:
                    g["sha256"] = new
        d["transfer"]["control_totals"]["after"] = lst
    edit_json(root, "provenance.json", prov)
    return lst


def copy_set(tmp_path):
    dev, test = str(tmp_path / "set" / "dev"), str(tmp_path / "set" / "test")
    shutil.copytree(os.path.join(SET, "dev"), dev)
    shutil.copytree(os.path.join(SET, "test"), test)
    return dev, test


# ---- B3: test_plan_ref.json and custody.json are GMP-decision files bound to their QMS masters -------------------

def test_b3_good_set_binds_plan_and_custody(tmp_path):
    dev, test = copy_set(tmp_path)
    res = check(dev, "P3-DEC-01", qms=SET_Q, custody=test, claim="3+C")
    assert res.status == "pass", msgs(res)


@pytest.mark.parametrize("rel,ref,edit", [
    (level3c.TEST_PLAN_REF, "ref-test-plan-01",
     lambda d: d.update(calculation_method="Confusion matrix; undecided counts as skipped (edited after approval)")),
    (level3c.CUSTODY, "ref-custody-master-01",
     lambda d: d["no_copies_attestation"].update(statement="Two copies exist on a shared drive (edited)")),
])
def test_b3_decision_file_edited_after_binding_fails(tmp_path, rel, ref, edit):
    dev, test = copy_set(tmp_path)
    edit_json(dev, rel, edit)
    build(dev, strict=False)
    res = check(dev, "P3-DEC-01", qms=SET_Q, custody=test, claim="3+C")
    assert res.status == "fail"
    assert has(res, "E", f"the QMS record {ref!r} does not cite this {rel}", "changed after binding")


def test_b3_repointed_plan_fails_even_with_set_json_rewritten(tmp_path):
    """r04: the plan is pointed at another sealed hash and set.json follows; the QMS record still binds the old
    plan, so DEC-01 fails."""
    dev, test = copy_set(tmp_path)
    edit_json(dev, level3c.TEST_PLAN_REF, lambda d: d.update(sealed_test_package_hash="ab" * 32))
    edit_json(dev, level3c.SET, lambda d: d["sealed_test_package"].update(canonical_hash="ab" * 32))
    build(dev, strict=False)
    res = check(dev, "P3-DEC-01", qms=SET_Q, custody=test, claim="3+C")
    assert has(res, "E", "'ref-test-plan-01' does not cite this evidence/test_plan_ref.json")


# ---- B2: an aggregate normalisation recorded only in provenance -------------------------------------------------

def _prov_only_zscore(root, started):
    scaled, scaled_sha = "raw/batch_features_scaled.csv", "ab" * 32

    def f(p):
        acts = p["activities"]
        acts.insert(1, {
            "id": "act-zscore-all-00", "activity_type": "derivation", "run_id": "run-fx-zscore-00",
            "started_at": started, "ended_at": started,
            "code": {"repo_commit": "7c1e2d3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"},
            "parameters": {"method": "z-score", "fitted_on": "all records"},
            "agents": [{"id": "svc-split-01", "kind": "system", "role": "splitter"}],
            "used": [{"entity": "raw/batch_features_raw.csv", "sha256": acts[0]["generated"][0]["sha256"]}],
            "generated": [{"entity": scaled, "sha256": scaled_sha, "row_count": 48}]})
        for a in acts:
            if a["id"] == "act-normalise-01":
                a["used"][0] = {"entity": scaled, "sha256": scaled_sha}
    edit_json(root, "provenance.json", f)
    build(root, strict=False)


def test_b2_provenance_aggregate_before_split_fails(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")
    _prov_only_zscore(root, "2026-10-09T08:00:00+00:00")  # split_at is 2026-10-10T09:00:00+00:00
    res = check(root, "P3-SPL-03", qms=FULL_Q)
    assert res.status == "fail"
    assert has(res, "E", "provenance activity 'act-zscore-all-00'", "before split_at")


def test_b2_provenance_aggregate_after_split_passes(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")
    _prov_only_zscore(root, "2026-10-10T10:00:00+00:00")
    res = check(root, "P3-SPL-03", qms=FULL_Q)
    assert res.status == "pass", msgs(res)


def test_b2_aggregate_off_the_lineage_is_not_judged(tmp_path):
    """An aggregate activity whose output never reaches a split table is not on the lineage."""
    root = copy_pkg(FULL, tmp_path / "pkg")

    def f(p):
        p["activities"].append({
            "id": "act-other-zscore", "activity_type": "derivation", "run_id": "run-fx-other",
            "started_at": "2026-10-01T08:00:00+00:00", "ended_at": "2026-10-01T08:00:01+00:00",
            "code": {"repo_commit": "7c1e2d3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"},
            "parameters": {"method": "z-score"}, "agents": [{"id": "svc-split-01", "kind": "system"}],
            "used": [{"entity": "elsewhere/a.csv", "sha256": "cd" * 32}],
            "generated": [{"entity": "elsewhere/b.csv", "sha256": "ef" * 32}]})
    edit_json(root, "provenance.json", f)
    build(root, strict=False)
    assert check(root, "P3-SPL-03", qms=FULL_Q).status == "pass"


# ---- B4: sealing cannot hide a subgroup value without test records ----------------------------------------------

def _train_only_product(root):
    """FX-B-0001 (train) gets product FX-P3, a value no test batch has."""
    def data(h, rows):
        assert rows[0][0] == "FX-B-0001"
        rows[0][h.index("product_id")] = "FX-P3"
    edit_csv(root, DATA, data)
    lst = fix_data_hash(root)
    edit_json(root, level3.SPLIT, lambda d: d.update(dataset_hash=lst))

    def desc(d):
        for r in d["resources"]:
            s = r.get("schema")
            for f in (s.get("fields", []) if isinstance(s, dict) else []):
                if f.get("name") == "product_id":
                    f["categories"] = ["FX-P1", "FX-P2", "FX-P3"]
    edit_json(root, "datapackage.json", desc)
    build(root, strict=False)


@pytest.fixture(scope="module")
def sealed_train_only(tmp_path_factory):
    base = tmp_path_factory.mktemp("p53b4")
    full = copy_pkg(FULL, base / "full")
    _train_only_product(full)
    dev, test = str(base / "dev"), str(base / "test")
    seal_set(full, dev, test)
    return full, dev, test


def test_b4_full_package_reports_the_empty_value(sealed_train_only):
    full, _, _ = sealed_train_only
    res = check(full, "P3-SPL-04", qms=FULL_Q)
    assert has(res, "W", "subgroup product value FX-P3 has no test records")  # non_critical: W (R4-16)


def test_b4_set_run_reports_the_empty_value(sealed_train_only):
    _, dev, test = sealed_train_only
    res = check(dev, "P3-SPL-04", qms=FULL_Q, custody=test, claim="3+C")
    assert res.status == "warn"
    assert has(res, "W", "subgroup product value FX-P3 has no test records in the package set")


def test_b4_development_member_without_custody_is_not_run(sealed_train_only):
    _, dev, _ = sealed_train_only
    res = check(dev, "P3-SPL-04", qms=FULL_Q, claim="3+C")
    assert res.status == "not-run" and not res.out_of_scope and "--custody-env" in res.reason


def test_b4_scope_only_for_a_development_member_of_a_set(tmp_path):
    dev = copy_pkg(DEVPKG, tmp_path / "dev")  # dataset_role development, no set.json
    assert scoping.in_scope("P3-SPL-04", 3, load(dev))[0] is False


def test_b4_good_set_passes_spl04_on_the_whole(tmp_path):
    dev, test = copy_set(tmp_path)
    res = check(dev, "P3-SPL-04", qms=SET_Q, custody=test, claim="3+C")
    assert res.status == "pass", msgs(res)


# ---- B5: the monitoring role cannot switch off the split checks for split data ---------------------------------

def _unit_overlap(root):
    def f(h, rows):
        t = next(r for r in rows if r[h.index("split")] == "test")
        tr = next(r for r in rows if r[h.index("split")] == "train")
        tr[h.index("split_unit_id")] = t[h.index("split_unit_id")]
    edit_csv(root, level3.SPLITS, f)
    new = file_sha(root, level3.SPLITS)

    def prov(d):
        for a in d["activities"]:
            for k in ("generated", "used"):
                for g in a.get(k, []):
                    if isinstance(g, dict) and g.get("entity") == level3.SPLITS:
                        g["sha256"] = new
    edit_json(root, "provenance.json", prov)


def test_b5_monitoring_with_test_rows_keeps_the_split_checks(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")
    _unit_overlap(root)
    edit_json(root, "datapackage.json", lambda d: d["lusmid"].update(dataset_role="monitoring"))
    build(root, strict=False)
    pkg = load(root)
    assert level3.dataset_role(pkg) == "monitoring" and level3.scope_role(pkg) == "full"
    res = check(root, "P3-SPL-02", qms=FULL_Q)
    assert res.status == "fail" and has(res, "E", "is in train and test")


@pytest.mark.parametrize("keep,role", [({"train"}, "monitoring"), ({"train", "tune"}, "development"),
                                       ({"train", "test"}, "full")])
def test_b5_scope_role_follows_what_the_package_holds(tmp_path, keep, role):
    root = copy_pkg(FULL, tmp_path / "pkg")
    edit_json(root, "datapackage.json", lambda d: d["lusmid"].update(dataset_role="monitoring"))
    edit_csv(root, level3.SPLITS, lambda h, rows: rows.__setitem__(
        slice(None), [r for r in rows if r[h.index("split")] in keep]))
    assert level3.scope_role(load(root)) == role


def test_b5_baseline_only_monitoring_keeps_its_scope(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")
    edit_json(root, "datapackage.json", lambda d: d["lusmid"].update(dataset_role="monitoring"))
    edit_csv(root, level3.SPLITS, lambda h, rows: rows.__setitem__(
        slice(None), [r for r in rows if r[h.index("split")] == "train"]))
    res = check(root, "P3-SPL-02", qms=FULL_Q)
    assert res.status == "not-run" and res.out_of_scope


# ---- B8: a second column marked with the same subgroup does not count records twice -----------------------------

def _min_test_n(root, qms_dst, n):
    def iu(d):
        d["criticality"] = "critical"
        for s in d["subgroups"]:
            if s["id"] == "product":
                s["min_test_n"] = n
    edit_json(root, level3.INTENDED_USE, iu)
    new = file_sha(root, level3.INTENDED_USE)
    return copy_qms(FULL_Q, qms_dst, lambda h, rows: rebind(h, rows, "ref-iu-master-01", new))


def _dup_product_column(root):
    def data(h, rows):
        i = h.index("product_id")
        h.insert(i + 1, "product_code")
        for r in rows:
            r.insert(i + 1, r[i])
    edit_csv(root, DATA, data)
    lst = fix_data_hash(root)
    edit_json(root, level3.SPLIT, lambda d: d.update(dataset_hash=lst))

    def desc(d):
        for r in d["resources"]:
            s = r.get("schema")
            if isinstance(s, dict) and any(f.get("name") == "product_id" for f in s.get("fields", [])):
                j = [f.get("name") for f in s["fields"]].index("product_id")
                f2 = dict(s["fields"][j], name="product_code", description="Copy of the fictional product code")
                s["fields"].insert(j + 1, f2)
    edit_json(root, "datapackage.json", desc)


@pytest.mark.parametrize("dup", [False, True])
def test_b8_spl04_counts_each_record_once(tmp_path, dup):
    root = copy_pkg(FULL, tmp_path / "pkg")
    q = _min_test_n(root, tmp_path / "q.csv", 12)  # each product has 8 test batches
    if dup:
        _dup_product_column(root)
    build(root, strict=False)
    res = check(root, "P3-SPL-04", qms=q)
    assert res.status == "fail"
    assert has(res, "E", "subgroup product value FX-P1 has 8 test records, below min_test_n 12")


# ---- B1: split.json dataset_hash is recomputed; set members are bound by the hashes recorded at seal time --------

def test_b1_full_package_dataset_hash_is_recomputed(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")
    assert check(root, "P3-SPL-02", qms=FULL_Q).status == "pass"
    edit_json(root, level3.SPLIT, lambda d: d.update(dataset_hash="0" * 64))
    build(root, strict=False)
    res = check(root, "P3-SPL-02", qms=FULL_Q)
    assert res.status == "fail" and has(res, "E", "split.json dataset_hash 000000000000... does not match")


def test_b1_data_changed_after_split_fails_spl02(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")
    edit_csv(root, DATA, lambda h, rows: rows[0].__setitem__(h.index("tablet_hardness"), "97.5"))
    fix_data_hash(root)
    build(root, strict=False)
    assert has(check(root, "P3-SPL-02", qms=FULL_Q), "E", "dataset_hash", "does not match the split tables")


def test_b1_seal_records_the_split_tables(tmp_path):
    dev, test = copy_set(tmp_path)
    with open(os.path.join(dev, *level3c.SET.split("/")), encoding="utf-8") as f:
        st = json.load(f)["split_tables"]
    sp, _ = level3.split(load(dev))
    assert level3.list_hash([(e["path"], e["sha256"]) for e in st["full"]]) == sp["dataset_hash"]
    assert {e["path"]: e["sha256"] for e in st["development"]} == dict(level3.split_table_files(load(dev)))
    assert {e["path"]: e["sha256"] for e in st["sealed_test"]} == dict(level3.split_table_files(load(test)))
    assert level3c.split_tables_problems(load(dev), load(test), json.load(
        open(os.path.join(dev, *level3c.SET.split("/")), encoding="utf-8"))) == []
    assert check(dev, "P3C-SEP-01", qms=SET_Q, custody=test, claim="3+C").status == "pass"


def _change_train_value(dev):
    edit_csv(dev, DATA, lambda h, rows: rows[0].__setitem__(h.index("tablet_hardness"), "97.5"))
    fix_data_hash(dev)


def test_b1_development_data_changed_after_sealing_fails_the_set(tmp_path):
    """r13: one train value changed in the development member; provenance follows. SEP-01 now fails."""
    dev, test = copy_set(tmp_path)
    _change_train_value(dev)
    build(dev, strict=False)
    res = check(dev, "P3C-SEP-01", qms=SET_Q, custody=test, claim="3+C")
    assert res.status == "fail"
    assert has(res, "E", f"the development member's split table file {DATA}", "changed after sealing")


def test_b1_rewriting_set_json_does_not_hide_the_change(tmp_path):
    """set.json is in the development package; the sealed test package's seal activity (bound by the sealed hash)
    still holds the sealed development hashes."""
    dev, test = copy_set(tmp_path)
    _change_train_value(dev)
    new = file_sha(dev, DATA)

    def s(d):
        for e in d["split_tables"]["development"]:
            if e["path"] == DATA:
                e["sha256"] = new
    edit_json(dev, level3c.SET, s)
    build(dev, strict=False)
    res = check(dev, "P3C-SEP-01", qms=SET_Q, custody=test, claim="3+C")
    assert res.status == "fail"
    assert has(res, "E", "differs from the development split tables recorded in the sealed test package")


def test_b1_set_json_without_split_tables_fails(tmp_path):
    dev, test = copy_set(tmp_path)
    edit_json(dev, level3c.SET, lambda d: d.pop("split_tables"))
    build(dev, strict=False)
    res = check(dev, "P3C-SEP-01", qms=SET_Q, custody=test, claim="3+C")
    assert res.status == "fail" and has(res, "E", "records no split_tables")


def test_b1_members_of_a_set_are_not_recomputed_against_dataset_hash(tmp_path):
    """The members' split tables were filtered by the seal; their own SPL-02 does not compare them with
    dataset_hash (the set run does, through set.json)."""
    dev, test = copy_set(tmp_path)
    assert check(dev, "P3-SPL-02", qms=SET_Q, custody=test, claim="3+C").status == "pass"
    assert check(test, "P3-SPL-02", qms=SET_Q).status == "pass"


# ---- B6: P3-INT-02 uses the QMS approval time of the intended-use master ----------------------------------------

LATE = "2026-10-25T10:00:00+00:00"  # after the first acceptance-test use 2026-10-20T10:00:00+00:00


def test_b6_qms_row_approval_after_first_use_fails(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")
    assert check(root, "P3-INT-02", qms=FULL_Q).status == "pass"

    def late(h, rows):
        for r in rows:
            if r[0] == "ref-iu-master-01":
                r[h.index("approved_at")] = LATE
    q = copy_qms(FULL_Q, tmp_path / "q.csv", late)
    res = check(root, "P3-INT-02", qms=q)
    assert res.status == "fail"
    assert has(res, "E", f"approved at {LATE} (QMS index row ref-iu-master-01)", "first acceptance-test use")


def test_b6_pointer_approval_after_first_use_fails(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")

    def f(d):
        for p in d["refs"]:
            if p["ref_id"] == "ref-iu-master-01":
                p["approved_at"] = LATE
    edit_json(root, "evidence/refs.json", f)
    build(root, strict=False)
    res = check(root, "P3-INT-02")  # no QMS index: the pointer's time still counts
    assert has(res, "E", f"approved at {LATE} (evidence/refs.json#ref-iu-master-01)")


def test_b6_unreadable_qms_time_fails(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")

    def bad(h, rows):
        for r in rows:
            if r[0] == "ref-iu-master-01":
                r[h.index("approved_at")] = "yesterday"
    q = copy_qms(FULL_Q, tmp_path / "q.csv", bad)
    assert has(check(root, "P3-INT-02", qms=q), "E", "'yesterday' (QMS index row ref-iu-master-01)")


# ---- B9: test_events.csv needs model_version; the CSV cache key includes the columns key ------------------------

@pytest.mark.parametrize("drop,missing", [({"model_version"}, "['model_version']"),
                                          ({"model_version", "model_id"}, "['model_id', 'model_version']")])
def test_b9_use01_requires_r6_45a_columns(tmp_path, drop, missing):
    root = copy_pkg(FULL, tmp_path / "pkg")

    def f(h, rows):
        keep = [i for i, c in enumerate(h) if c not in drop]
        rows[:] = [[r[i] for i in keep] for r in rows]
        h[:] = [h[i] for i in keep]
    edit_csv(root, level3.TEST_EVENTS, f)
    build(root, strict=False)
    res = check(root, "P3-USE-01", qms=FULL_Q)
    assert res.status == "fail" and has(res, "E", f"lacks columns {missing}")


def test_b9_read_csv_cache_depends_on_the_columns_key(tmp_path):
    root = copy_pkg(FULL, tmp_path / "pkg")
    edit_csv(root, level3.TEST_EVENTS, lambda h, rows: (h.remove("model_version"), [r.pop(2) for r in rows]))
    pkg = load(root)
    _, _, keyed = level2.read_csv(pkg, level3.TEST_EVENTS, level3.TEST_EVENTS)
    _, _, plain = level2.read_csv(pkg, level3.TEST_EVENTS)
    assert any("lacks required columns ['model_version']" in p for p in keyed) and plain == []
    pkg2 = load(root)  # the other order gives the same answers
    assert level2.read_csv(pkg2, level3.TEST_EVENTS)[2] == []
    assert level2.read_csv(pkg2, level3.TEST_EVENTS, level3.TEST_EVENTS)[2] == keyed

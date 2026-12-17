"""P36: Level 3 checks P3-MON-01 (R6-36), P3-BND-01 (R6-37), P3-HIT-01 (R6-38), P3-DEC-01 (R6-13, R4-16, R9-05a)
and P3-USE-01 (R6-45a). FICTIONAL data only."""
import pytest

from helpers_l2 import csv_bytes, sha, write_qms
from helpers_l3 import DATASET_VERSION, MODEL_ID, MODEL_VERSION, TABLE, hitl_parquet, hitl_rows, make_l3
from lusmid.cli import validate

BIND_HEADER = ["model_id", "model_version", "dataset_version", "package_hash", "splits_used", "training_started_at",
               "training_ended_at", "bound_at"]
GOOD_BIND = [MODEL_ID, MODEL_VERSION, DATASET_VERSION, "self", "train;tune", "2026-10-12T09:00:00+00:00",
             "2026-10-12T15:00:00+00:00", "2026-10-12T15:10:00+00:00"]
HEX = "ab" * 32


def run(b, cid, qms=True, **kw):
    rep, _ = validate(b.root, quiet=True, qms_index=(b.qms_index if qms else None), **kw)
    return {c["id"]: c for c in rep["checks"]}[cid]


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def assert_status(c, status, rule=None):
    assert c["status"] == status, c
    if rule:
        assert rule in msgs(c), msgs(c)


def drop(d, rel, name):
    d.files.pop(rel, None)
    d.docs.pop(rel, None)
    d.desc["resources"][:] = [r for r in d.desc["resources"] if r["name"] != name]


def res(d, name):
    return next(r for r in d.desc["resources"] if r["name"] == name)


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    b = make_l3(tmp_path_factory.mktemp("p36") / "pkg")
    rep, _ = validate(b.root, quiet=True, qms_index=b.qms_index)
    return {c["id"]: c for c in rep["checks"]}


@pytest.mark.parametrize("cid", ["P3-MON-01", "P3-BND-01", "P3-HIT-01", "P3-DEC-01", "P3-USE-01"])
def test_good_package_passes(good, cid):
    assert good[cid]["status"] == "pass", good[cid]


# ---- P3-MON-01 (R6-36) -------------------------------------------------------------------------------------

def mb(d):
    return d.docs["evidence/monitoring_baseline.json"]


def test_mon01_missing_file(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: drop(d, "evidence/monitoring_baseline.json",
                                                         "monitoring_baseline"))
    assert_status(run(b, "P3-MON-01"), "fail", "R6-36")
    assert "not found" in msgs(run(b, "P3-MON-01"))


def test_mon01_schema_invalid(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: mb(d).pop("method"))
    assert_status(run(b, "P3-MON-01"), "fail", "R6-36")


def test_mon01_feature_without_baseline(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: mb(d)["features"].pop())
    c = run(b, "P3-MON-01")
    assert_status(c, "fail", "R6-36")
    assert "'api_moisture' of the intended use has no baseline entry" in msgs(c)


def test_mon01_duplicate_entry(tmp_path):
    def m(d):
        mb(d)["features"].append(dict(mb(d)["features"][0]))
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-MON-01")
    assert_status(c, "fail", "R6-36")
    assert "2 baseline entries" in msgs(c)


def test_mon01_extra_entry_warns(tmp_path):
    def m(d):
        e = dict(mb(d)["features"][0])
        e.update(feature="granulation_temp_z", field=f"{TABLE}.granulation_temp_z")
        mb(d)["features"].append(e)
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-MON-01")
    assert_status(c, "warn", "R6-36")


@pytest.mark.parametrize("field,text", [(f"{TABLE}.no_such_column", "has no column"),
                                        ("other_table.api_moisture", "is not a data table")])
def test_mon01_field_does_not_exist(tmp_path, field, text):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: mb(d)["features"][3].__setitem__("field", field))
    c = run(b, "P3-MON-01")
    assert_status(c, "fail", "R6-36")
    assert text in msgs(c)


def test_mon01_split_not_in_splits_csv(tmp_path):
    def m(d):
        rows = d.notes["rows"]
        d.files["evidence/splits.csv"] = csv_bytes(
            ["record_id", "split", "split_unit_id", "physical_object_id", "reason", "table"],
            [[r["batch_id"], "train" if r["split"] == "tune" else r["split"], r["batch_id"], "", "", TABLE]
             for r in rows])
        mb(d)["computed_from_splits"] = ["train", "tune"]
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-MON-01")
    assert_status(c, "fail", "R6-36")
    assert "'tune'" in msgs(c)


def test_mon01_out_of_scope_for_development(tmp_path):
    c = run(make_l3(tmp_path / "pkg", role="development"), "P3-MON-01")
    assert c["status"] == "not-run" and "R4-18" in c["reason"]


def test_mon01_runs_for_monitoring_role(tmp_path):
    assert run(make_l3(tmp_path / "pkg", role="monitoring"), "P3-MON-01")["status"] == "pass"


# ---- P3-BND-01 (R6-37) -------------------------------------------------------------------------------------

def bindings(*rows, header=BIND_HEADER):
    def m(d):
        d.files["evidence/model_bindings.csv"] = csv_bytes(header, [list(r) for r in rows])
    return m


def row(**kw):
    r = dict(zip(BIND_HEADER, GOOD_BIND))
    r.update(kw)
    return [r[h] for h in BIND_HEADER]


def bnd(tmp_path, *rows, **kw):
    return run(make_l3(tmp_path / "pkg", mutate=bindings(*rows)), "P3-BND-01", **kw)


def test_bnd01_missing_file(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: drop(d, "evidence/model_bindings.csv", "model_bindings"))
    assert_status(run(b, "P3-BND-01"), "fail", "R6-37")


def test_bnd01_missing_column(tmp_path):
    hdr = [h for h in BIND_HEADER if h != "bound_at"]
    b = make_l3(tmp_path / "pkg", mutate=bindings(GOOD_BIND[:-1], header=hdr))
    c = run(b, "P3-BND-01")
    assert_status(c, "fail", "R6-37")
    assert "bound_at" in msgs(c)


def test_bnd01_header_only_is_no_binding(tmp_path):
    c = bnd(tmp_path)
    assert_status(c, "fail", "R6-37")
    assert "no binding" in msgs(c)


def test_bnd01_self_with_other_version(tmp_path):
    c = bnd(tmp_path, row(dataset_version="0.9.0+data.2026-09-01"))
    assert_status(c, "fail", "R6-37")
    assert "'self'" in msgs(c)


def test_bnd01_hash_for_own_version(tmp_path):
    c = bnd(tmp_path, row(package_hash=HEX))
    assert_status(c, "fail", "R6-37")
    assert "own version" in msgs(c)


def test_bnd01_hash_of_other_version_passes_without_previous(tmp_path):
    c = bnd(tmp_path, row(), row(model_version="0.9.0", dataset_version="0.9.0+data.2026-09-01", package_hash=HEX))
    assert c["status"] == "pass", c


@pytest.mark.parametrize("value", ["", "sha256:" + HEX, HEX.upper(), "latest"])
def test_bnd01_bad_package_hash(tmp_path, value):
    c = bnd(tmp_path, row(package_hash=value, dataset_version="0.9.0+data.2026-09-01"))
    assert_status(c, "fail", "R6-37")


def test_bnd01_dataset_version_not_semver(tmp_path):
    c = bnd(tmp_path, row(dataset_version="v-latest", package_hash=HEX))
    assert_status(c, "fail", "R6-37")
    assert "semantic version" in msgs(c)


def test_bnd01_empty_model_id(tmp_path):
    c = bnd(tmp_path, row(model_id=""))
    assert_status(c, "fail", "R6-37")
    assert "model_id is empty" in msgs(c)


def anchors(*extra_rows):
    def m(d):
        d.desc["lusmid"]["lakehouse_anchors"] = [
            {"resource": TABLE, "format": "delta", "table_uuid": "5f1c2a3b-0d4e-4f60-8a7b-9c0d1e2f3a4b",
             "version": "1", "catalog": "fictional-unity:plant.hist", "retrieved_at": "2026-12-08T08:15:00+00:00"}]
        bindings(*extra_rows)(d)
    return m


def test_bnd01_anchor_names_lakehouse_anchor(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=anchors(row(package_hash=f"anchor:{TABLE}", dataset_version="0.9.0")))
    assert run(b, "P3-BND-01")["status"] == "pass"


def test_bnd01_anchor_unknown(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=anchors(row(package_hash="anchor:no_such_table", dataset_version="0.9.0")))
    c = run(b, "P3-BND-01")
    assert_status(c, "fail", "R6-37")
    assert "lakehouse_anchors" in msgs(c)


@pytest.fixture(scope="module")
def previous(tmp_path_factory):
    """A previous frozen version (0.9.0) of the fictional package, as given with --previous."""
    def m(d):
        d.desc["lusmid"]["dataset_version"] = "0.9.0+data.2026-09-01"
        d.desc["lusmid"]["created_at"] = "2026-09-01T09:00:00+00:00"
    from lusmid import versions
    b = make_l3(tmp_path_factory.mktemp("prev") / "prev", mutate=m)
    return b.root, versions.snapshot(b.root)["meta"]["canonical_hash"]


def test_bnd01_previous_hash_matches(tmp_path, previous):
    root, canon = previous
    c = bnd(tmp_path, row(), row(model_version="0.9.0", dataset_version="0.9.0+data.2026-09-01",
                                 package_hash=canon), previous=root)
    assert c["status"] == "pass", c


def test_bnd01_previous_hash_differs(tmp_path, previous):
    root, _ = previous
    c = bnd(tmp_path, row(), row(model_version="0.9.0", dataset_version="0.9.0+data.2026-09-01",
                                 package_hash=HEX), previous=root)
    assert_status(c, "fail", "R6-37")
    assert "--previous" in msgs(c)


@pytest.mark.parametrize("col,value", [("training_started_at", "2026-10-12 09:00"),
                                       ("training_ended_at", "2026-02-30T09:00:00+00:00"),
                                       ("bound_at", "2026-10-12T15:10:00")])
def test_bnd01_time_not_rfc3339(tmp_path, col, value):
    c = bnd(tmp_path, row(**{col: value}))
    assert_status(c, "fail", "R6-37")
    assert col in msgs(c)


@pytest.mark.parametrize("kw,text", [
    ({"training_started_at": "2026-10-12T16:00:00+00:00"}, "after training_ended_at"),
    ({"bound_at": "2026-10-12T14:00:00+00:00"}, "before training_ended_at")])
def test_bnd01_times_out_of_order(tmp_path, kw, text):
    c = bnd(tmp_path, row(**kw))
    assert_status(c, "fail", "R6-37")
    assert text in msgs(c)


@pytest.mark.parametrize("value", ["", "train;validation", "all"])
def test_bnd01_bad_splits_used(tmp_path, value):
    assert_status(bnd(tmp_path, row(splits_used=value)), "fail", "R6-37")


def test_bnd01_test_in_training_warns(tmp_path):
    c = bnd(tmp_path, row(splits_used="train;tune;test"))
    assert_status(c, "warn", "R6-37")
    assert "test data were used in training" in msgs(c)


# ---- P3-HIT-01 (R6-38) -------------------------------------------------------------------------------------

def hitl(**change):
    def m(d):
        rows = hitl_rows()
        rows[1].update(change)
        d.files["evidence/hitl_log.parquet"] = hitl_parquet(rows)
    return m


def test_hit01_out_of_scope_without_hitl(tmp_path):
    c = run(make_l3(tmp_path / "pkg", hitl=False), "P3-HIT-01")
    assert c["status"] == "not-run" and "human in the loop" in c["reason"]


def test_hit01_missing_log(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: drop(d, "evidence/hitl_log.parquet", "hitl_log"))
    c = run(b, "P3-HIT-01")
    assert_status(c, "fail", "R6-38")
    assert "not found" in msgs(c)


def test_hit01_unreadable_log(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: d.files.__setitem__("evidence/hitl_log.parquet", b"not parquet"))
    c = run(b, "P3-HIT-01")
    assert_status(c, "fail", "R6-38")
    assert "cannot be read as Parquet" in msgs(c)


def test_hit01_missing_column(tmp_path):
    def m(d):
        import io
        import pyarrow as pa
        import pyarrow.parquet as pq
        rows = hitl_rows()
        t = pa.table({c: pa.array([r[c] for r in rows]) for c in ("event_id", "record_id", "ai_output",
                                                                  "human_decision", "decided_at")})
        buf = io.BytesIO()
        pq.write_table(t, buf)
        d.files["evidence/hitl_log.parquet"] = buf.getvalue()
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-HIT-01")
    assert_status(c, "fail", "R6-38")
    assert "reviewer" in msgs(c)


@pytest.mark.parametrize("change,text", [
    ({"ai_output": ""}, "AI output"),
    ({"ai_output": None}, "AI output"),
    ({"human_decision": "  "}, "human decision"),
    ({"reviewer": ""}, "reviewer is empty"),
    ({"reviewer": "svc-sim-01"}, "system ID"),
    ({"decided_at": "2026-11-05"}, "decided_at"),
    ({"decided_at": "2026-11-31T10:00:00+00:00"}, "decided_at")])
def test_hit01_row_incomplete(tmp_path, change, text):
    c = run(make_l3(tmp_path / "pkg", mutate=hitl(**change)), "P3-HIT-01")
    assert_status(c, "fail", "R6-38")
    assert text in msgs(c) and "HITL-002" in c["findings"][0]["where"]


def test_hit01_reviewer_not_matching_actor_pattern(tmp_path):
    def m(d):
        d.desc["lusmid"]["actor_id_pattern"] = "^U-[A-Z0-9]{6}$"
        hitl(reviewer="qc reviewer 4")(d)
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-HIT-01")
    assert_status(c, "fail", "R6-38")
    assert "actor_id_pattern" in msgs(c)


def test_hit01_runs_for_any_role(tmp_path):
    assert run(make_l3(tmp_path / "pkg", role="development"), "P3-HIT-01")["status"] == "pass"


# ---- P3-DEC-01 (R6-13, R4-16, R9-05a) -----------------------------------------------------------------------

def iu(d):
    return d.docs["evidence/intended_use.json"]


def labels(d):
    return d.docs["evidence/labels.json"]


def refs(d):
    return d.docs["evidence/refs.json"]["refs"]


def rewrite_qms(rid, **kw):
    """after-hook: change the QMS index row of `rid` (a later state of the QMS than the package)."""
    def a(b):
        rows = [dict(r) for r in b.draft.qms]
        next(r for r in rows if r["ref_id"] == rid).update(kw)
        write_qms(b.qms_index, rows)
    return a


def gmp_in_gmp(d):
    d.desc["lusmid"]["record_class"] = "gmp_record"
    d.desc["lusmid"]["governance"] = {"gmp_scope_decision": {"decision": "in_gmp",
                                                             "approval": {"ref_id": "ref-qa-scope-01"}}}


PUBLISHED = {"uri": "https://example.org/lusmid-tests/decisions/fx-iu-0007-v1", "document_id": "FX-IU-0007",
             "version": "1", "sha256": "cd" * 32}


def test_dec01_file_changed_after_binding(tmp_path):
    """The QMS record binds an earlier intended_use.json: the file's own sha256 is not in bound_sha256."""
    old = sha(b"fictional earlier intended_use.json")
    b = make_l3(tmp_path / "pkg", after=rewrite_qms("ref-iu-master-01", bound_sha256=old))
    c = run(b, "P3-DEC-01")
    assert_status(c, "fail", "R6-13 a")
    assert "evidence/intended_use.json" in msgs(c) and "changed after binding" in msgs(c)


def test_dec01_master_sha_does_not_match(tmp_path):
    b = make_l3(tmp_path / "pkg", after=rewrite_qms("ref-lab-master-01", sha256="ef" * 32))
    c = run(b, "P3-DEC-01")
    assert_status(c, "fail", "R6-13")
    assert "does not resolve" in msgs(c) and "sha256" in msgs(c)


def test_dec01_master_not_in_qms_index(tmp_path):
    def a(b):
        write_qms(b.qms_index, [r for r in b.draft.qms if r["ref_id"] != "ref-lab-master-01"])
    c = run(make_l3(tmp_path / "pkg", after=a), "P3-DEC-01")
    assert_status(c, "fail", "R6-13")


def test_dec01_master_not_listed(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: labels(d).__setitem__("master", {"ref_id": "ref-unlisted-01"}))
    c = run(b, "P3-DEC-01")
    assert_status(c, "fail", "R5-13")


def test_dec01_master_pointer_without_sha(tmp_path):
    def m(d):
        next(p for p in refs(d) if p["ref_id"] == "ref-iu-master-01").pop("sha256")
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-DEC-01")
    assert_status(c, "fail", "R6-13 b")


def test_dec01_missing_master(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: labels(d).pop("master"))
    c = run(b, "P3-DEC-01")
    assert_status(c, "fail", "R6-13 b")
    assert "evidence/labels.json cites no master" in msgs(c)


def test_dec01_missing_decision_file(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: drop(d, "evidence/labels.json", "labels"))
    c = run(b, "P3-DEC-01")
    assert_status(c, "fail", "R6-13")
    assert "not found" in msgs(c)


def test_dec01_published_master_research_warns(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).__setitem__("master", dict(PUBLISHED)))
    c = run(b, "P3-DEC-01")
    assert_status(c, "warn", "R15-03")
    assert "R4-16" in msgs(c) and "FX-IU-0007" in msgs(c)


def test_dec01_published_master_bad_hash(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: iu(d).__setitem__("master", dict(PUBLISHED, sha256="abc")))
    assert_status(run(b, "P3-DEC-01"), "fail", "R4-16")


def test_dec01_published_master_gmp_in_gmp_fails(tmp_path):
    def m(d):
        gmp_in_gmp(d)
        iu(d)["master"] = dict(PUBLISHED)
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-DEC-01")
    assert_status(c, "fail", "R4-16")
    assert "QMS master pointer" in msgs(c)


def test_dec01_no_qms_index_research_warns(tmp_path):
    c = run(make_l3(tmp_path / "pkg"), "P3-DEC-01", qms=False)
    assert_status(c, "warn", "R6-13")
    assert "cannot be verified offline" in msgs(c)


def test_dec01_no_qms_index_gmp_in_gmp_not_run(tmp_path):
    c = run(make_l3(tmp_path / "pkg", mutate=gmp_in_gmp), "P3-DEC-01", qms=False)
    assert c["status"] == "not-run", c
    assert "no QMS index" in c["reason"] and "R6-13" in c["reason"]


def test_dec01_gmp_in_gmp_with_index_passes(tmp_path):
    assert run(make_l3(tmp_path / "pkg", mutate=gmp_in_gmp), "P3-DEC-01")["status"] == "pass"


EXCL_HEADER = ["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at",
               "retained_in", "table"]


def exclusions(master):
    """exclusions.csv (one analysis exclusion) whose resource cites `master` (None: no lusmid:master)."""
    def m(d):
        refs(d).append({"ref_id": "ref-excl-rules-01", "kind": "approval", "system": "eqms:FX-QMS-01",
                        "document_id": "FX-EXCL-RULES-0002", "version": "1",
                        "retrieved_at": "2026-12-08T08:00:00+00:00", "attested_by": "U-3HX8TA",
                        "approved_at": "2026-10-03T09:00:00+00:00",
                        "sha256": sha(b"fictional exclusion rule set FX-EXCL-RULES-0002")})
        d.files["exclusions.csv"] = csv_bytes(EXCL_HEADER, [
            ["FX-B-0012", "analysis", "R-HARD-DRIFT", "hardness tester drift above 2 N (rule R-HARD-DRIFT)",
             "U-8DK47V", "2026-10-09T10:00:00+00:00", "ref-gen-log-01", TABLE]])
        r = {"name": "exclusions", "path": "exclusions.csv", "lusmid:role": "evidence", "mediatype": "text/csv",
             "description": "Exclusions (R9-05)"}
        if master is not None:
            r["lusmid:master"] = master
        d.desc["resources"].insert(-2, r)
    return m


def test_dec01_exclusions_rule_based_needs_only_the_rule_set(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=exclusions({"ref_id": "ref-excl-rules-01", "rule_based": True}))
    c = run(b, "P3-DEC-01")
    assert c["status"] == "pass", c


def test_dec01_exclusions_rule_based_master_must_resolve(tmp_path):
    def a(b):
        write_qms(b.qms_index, [r for r in b.draft.qms if r["ref_id"] != "ref-excl-rules-01"])
    b = make_l3(tmp_path / "pkg", mutate=exclusions({"ref_id": "ref-excl-rules-01", "rule_based": True}), after=a)
    c = run(b, "P3-DEC-01")
    assert_status(c, "fail", "R6-13")
    assert "exclusions.csv master 'ref-excl-rules-01' does not resolve" in msgs(c)


def test_dec01_exclusions_not_rule_based_must_be_bound(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=exclusions({"ref_id": "ref-excl-rules-01"}))
    c = run(b, "P3-DEC-01")
    assert_status(c, "fail", "R6-13 a")
    assert "exclusions.csv" in msgs(c)


def test_dec01_exclusions_without_master(tmp_path):
    c = run(make_l3(tmp_path / "pkg", mutate=exclusions(None)), "P3-DEC-01")
    assert_status(c, "fail", "R6-13 b")
    assert "lusmid:master" in msgs(c)


# ---- P3-USE-01 (R6-45a) ------------------------------------------------------------------------------------

def events(*rows):
    def m(d):
        d.files["evidence/test_events.csv"] = csv_bytes(["used_at", "model_id", "model_version", "purpose"],
                                                        [list(r) for r in rows])
    return m


FIRST = ("2026-10-20T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "acceptance_test")


def test_use01_second_acceptance_test_warns(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events(FIRST, ("2026-11-20T10:00:00+00:00", MODEL_ID, "1.1.0",
                                                         "acceptance_test")))
    c = run(b, "P3-USE-01")
    assert_status(c, "warn", "R6-45a")
    assert MODEL_ID in msgs(c) and "2 acceptance-test uses" in msgs(c) and "1.0.0, 1.1.0" in msgs(c)


def test_use01_other_models_and_purposes_do_not_count(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=events(
        FIRST, ("2026-11-20T10:00:00+00:00", "FX-OTHER-MODEL", "1.0.0", "acceptance_test"),
        ("2026-11-21T10:00:00+00:00", MODEL_ID, MODEL_VERSION, "post_incident_review")))
    assert run(b, "P3-USE-01")["status"] == "pass"


def test_use01_no_test_use_file_not_run(tmp_path):
    b = make_l3(tmp_path / "pkg", mutate=lambda d: drop(d, "evidence/test_events.csv", "test_events"))
    c = run(b, "P3-USE-01")
    assert c["status"] == "not-run" and "R6-45a" in c["reason"]


def test_use01_events_without_purpose_column(tmp_path):
    def m(d):
        d.files["evidence/test_events.csv"] = csv_bytes(["used_at", "model_id", "model_version"],
                                                        [list(FIRST[:3])])
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-USE-01")
    assert_status(c, "fail", "R6-45a")


def test_use01_module_c_usage_log_counts(tmp_path):
    def m(d):
        d.files["evidence/test_usage_log.csv"] = csv_bytes(
            ["used_at", "model_id", "model_version", "purpose"],
            [list(FIRST), ["2026-11-02T10:00:00+00:00", MODEL_ID, "1.0.1", "acceptance_test"]])
        d.desc["resources"].insert(-2, {"name": "test_usage_log", "path": "evidence/test_usage_log.csv",
                                        "lusmid:role": "evidence", "mediatype": "text/csv",
                                        "description": "Test-split usage log (module C, 6.14)"})
    c = run(make_l3(tmp_path / "pkg", mutate=m), "P3-USE-01")
    assert_status(c, "warn", "R6-45a")
    assert "evidence/test_usage_log.csv" in c["findings"][0]["where"]


# P53-B5: the good package holds a test split, so a monitoring package is checked as full (USE-01 in scope)
@pytest.mark.parametrize("role,want", [("development", False), ("monitoring", True), ("test", True)])
def test_use01_scope(tmp_path, role, want):
    c = run(make_l3(tmp_path / "pkg", role=role), "P3-USE-01")
    assert (c["status"] != "not-run") == want, c

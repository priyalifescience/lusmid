"""P44: module C custody and separation checks P3C-SEP-01, P3C-CUS-01, P3C-IND-01 (spec 4.7; R6-43, R6-44, R4-19,
R6-13; Annex 22 draft s.6.5). FICTIONAL data only: every package set is built by tests/helpers_l3c.py; the variants
change the development package (mutate_dev), the sealed test package (mutate_test) or the QMS index (after).

Most negative tests run one check through the registry with the options of a custody run (helpers_l3c_p44.run);
the good set is also run through `lusmid validate` with and without --custody-env and without a QMS index."""
import json
import os

import pytest

from helpers_l3c import DATA_SCIENTIST, DEV_IDS, QA_CUSTODY, TEST_ACCESS_IDS, make_set
from helpers_l3c_p44 import (DATA, JUSTIFICATION, P44, PAIRING, SPLITS, add_dev_refs, change_qms, custody, dev_ids,
                             dev_refs, drop_qms, overlap_refs, read_csv, rebind, row_of, run, sealed_ids, write_csv)
from lusmid import level3c
from lusmid.checks import l3c_custody

FEATURES = ["granulation_temp", "dryer_inlet_temp", "tablet_hardness", "api_moisture"]


@pytest.fixture(scope="module")
def good(tmp_path_factory):
    return make_set(tmp_path_factory.mktemp("p44") / "set")


@pytest.fixture(scope="module")
def custody_run(good):
    return good.validate()


@pytest.fixture
def variant(tmp_path):
    n = [0]

    def make(**kw):
        n[0] += 1
        return make_set(tmp_path / f"set{n[0]}", **kw)
    return make


def by_id(rep):
    return {c["id"]: c for c in rep["checks"]}


def msgs(res):
    return [f.message for f in res.findings]


def failed(res, *texts, rule="R6-43"):
    """res failed with an E finding that names `rule` and contains every text."""
    assert res.status == "fail", (res.status, res.reason, msgs(res))
    hits = [f for f in res.findings if f.severity == "E" and rule in f.message and all(t in f.message for t in texts)]
    assert hits, msgs(res)
    return hits


def warned(res, *texts, rule):
    assert res.status == "warn", (res.status, msgs(res))
    assert all(f.severity == "W" for f in res.findings), msgs(res)
    assert any(rule in m and all(t in m for t in texts) for m in msgs(res)), msgs(res)


def _read(root, rel):
    with open(os.path.join(root, *rel.split("/")), encoding="utf-8") as f:
        return json.load(f)


# ---- the good set ---------------------------------------------------------------------------------------------

def test_good_set_passes_in_a_custody_run(custody_run):
    rep, _ = custody_run
    by = by_id(rep)
    for cid in P44:
        assert by[cid]["status"] == "pass" and "findings" not in by[cid], by[cid]


@pytest.mark.parametrize("cid", P44)
def test_good_set_passes_each_check(good, cid):
    res, _ = run(good, cid)
    assert res.status == "pass" and res.findings == [], msgs(res)


def test_cus01_reports_every_custody_status(custody_run):
    """Spec row: custody pointers are reported as resolved, format-only or attested (a level note)."""
    rep, _ = custody_run
    note = next(n for n in rep["level_notes"] if n.startswith("P3C-CUS-01"))
    for part in ("acl ref-custody-acl-01 (resolved)", "access_log ref-custody-access-log-01 (resolved)",
                 "change_log ref-custody-change-log-01 (resolved)", "master ref-custody-master-01 (resolved)",
                 f"attested by {QA_CUSTODY} at 2026-10-16T09:00:00+00:00", "R6-44"):
        assert part in note, note


def test_without_custody_env_sep01_not_run_others_run(good):
    """R4-19 / R15-05: SEP-01 needs the sealed test package; CUS-01 and IND-01 are decided from the development
    package alone."""
    rep, _ = good.validate(custody=False)
    by = by_id(rep)
    assert by["P3C-SEP-01"]["status"] == "not-run" and "R15-05" in by["P3C-SEP-01"]["reason"]
    assert by["P3C-CUS-01"]["status"] == "pass" and by["P3C-IND-01"]["status"] == "pass"


def test_without_qms_index_pointers_are_format_only(good):
    """No QMS index: the pointers cannot be checked, reported format-only with a warning, never a silent pass."""
    rep, _ = good.validate(qms_index=None)
    by = by_id(rep)
    for cid in ("P3C-CUS-01", "P3C-IND-01"):
        c = by[cid]
        assert c["status"] == "warn", c
        assert all(f["severity"] == "W" and "format-only" in f["message"] and "R6-44" in f["message"]
                   for f in c["findings"]), c
    assert "ref-access-test-ids-01 (format-only)" in by["P3C-IND-01"]["findings"][0]["message"]
    assert by["P3C-SEP-01"]["status"] == "pass"  # the hash comparison needs no QMS index
    note = next(n for n in rep["level_notes"] if n.startswith("P3C-CUS-01"))
    assert "acl ref-custody-acl-01 (format-only)" in note


@pytest.mark.parametrize("claim", ["3", "2"])
def test_claim_other_than_3c_does_not_run_them(good, claim):
    rep, _ = good.validate(custody=False, level=claim)
    by = by_id(rep)
    for cid in P44:
        assert by[cid]["status"] == "not-run" and f"outside claimed level {claim}" in by[cid]["reason"], by[cid]


# ---- P3C-SEP-01 -------------------------------------------------------------------------------------------------

def test_sep01_not_run_without_custody(good):
    res, _ = run(good, "P3C-SEP-01", custody=False)
    assert res.status == "not-run" and "R15-05" in res.reason and "--custody-env" in res.reason


def _test_row(s, i=0):
    return list(row_of(s.test, DATA, sealed_ids(s)[i]))


def test_sep01_development_table_holds_a_test_row(variant):
    def mut(s):
        h, rows = read_csv(s.dev, DATA)
        write_csv(s.dev, DATA, h, rows + [_test_row(s)])
    b = variant(mutate_dev=mut)
    res, _ = run(b, "P3C-SEP-01")
    f = failed(res, "split tables hold 1 test record of", "row")
    assert not any(t in m for t in b.draft.notes["test_ids"] for m in msgs(res))  # CODE01-B CC-24
    assert f[0].where == DATA


def test_sep01_development_splits_lists_a_test_record(variant):
    def mut(s):
        h, rows = read_csv(s.dev, SPLITS)
        tid = sealed_ids(s)[0]
        row = dict(zip(h, [""] * len(h)), record_id=tid, split="test", split_unit_id=tid, table="batch_features")
        write_csv(s.dev, SPLITS, h, rows + [[row[c] for c in h]])
    b = variant(mutate_dev=mut)
    res, _ = run(b, "P3C-SEP-01")
    failed(res, "1 row with split test")
    failed(res, f"{SPLITS} of the development package names test records")
    assert not any(t in m for t in b.draft.notes["test_ids"] for m in msgs(res))  # CODE01-B CC-24
    failed(res, "1 split_unit_id value of test records", rule="R6-28")


def test_sep01_split_unit_of_a_test_record_in_development(variant):
    def mut(s):
        h, rows = read_csv(s.dev, SPLITS)
        rows[0][h.index("split_unit_id")] = sealed_ids(s)[1]
        write_csv(s.dev, SPLITS, h, rows)
    res, _ = run(variant(mutate_dev=mut), "P3C-SEP-01")
    failed(res, "uses 1 split_unit_id value of", rule="R6-28")
    assert len(res.findings) == 1, msgs(res)


def test_sep01_test_features_under_another_record_id(variant):
    """A development row with the same normalised feature values as a sealed test row fails (hash comparison)."""
    def mut(s):
        h, rows = read_csv(s.dev, DATA)
        src = _test_row(s)
        target = dev_ids(s)[0]
        for r in rows:
            if r[h.index("batch_id")] == target:
                for f in FEATURES:
                    r[h.index(f)] = src[h.index(f)]
        write_csv(s.dev, DATA, h, rows)
    b = variant(mutate_dev=mut)
    res, _ = run(b, "P3C-SEP-01")
    f = failed(res, "1 development row with the same normalised feature values", "whatever record ID they carry")
    # P53-B1: the changed development rows also differ from the split table hashes recorded at seal time
    others = [x.message for x in res.findings if x is not f[0]]
    assert f[0].where == DATA and len(others) == 1 and "changed after sealing" in others[0], others


def test_sep01_a_test_manifest_in_the_development_package_fails(variant):
    """CODE01-B CC-21 (R6-43): the development package carries no test manifest."""
    def mut(s):
        write_csv(s.dev, level3c.TEST_MANIFEST, ["feature_hash"], [["0" * 64]])
        s.dev.resources.append({"name": "test_manifest_hashes", "path": level3c.TEST_MANIFEST,
                                "lusmid:role": "evidence", "mediatype": "text/csv",
                                "description": "Old test manifest (fictional)"})
    res, _ = run(variant(mutate_dev=mut), "P3C-SEP-01")
    f = failed(res, "carries a test manifest")
    assert f[0].where == level3c.TEST_MANIFEST


def test_sep01_test_id_named_in_an_evidence_file(variant):
    def mut(s):
        custody(s)["no_copies_attestation"]["statement"] = f"Batch {sealed_ids(s)[2]} was re-tested (fictional)"
    b = variant(mutate_dev=mut)
    res, _ = run(b, "P3C-SEP-01")
    f = failed(res, f"{level3c.CUSTODY} names 1 test record ID of", "IDs not shown")
    assert b.draft.notes["test_ids"][2] not in " ".join(msgs(res))  # CODE01-B CC-24 (R15-07a)
    assert f[0].where == level3c.CUSTODY and len(res.findings) == 1


def test_sep01_exclusions_name_a_test_record(variant):
    def mut(s):
        h = ["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at",
             "retained_in", "table"]
        write_csv(s.dev, "exclusions.csv", h, [[sealed_ids(s)[0], "record", "OOS", "fictional", DATA_SCIENTIST,
                                                "2026-10-10T09:00:00+00:00", "", "batch_features"]])
        s.dev.resources.append({"name": "exclusions", "path": "exclusions.csv", "lusmid:role": "evidence",
                                "mediatype": "text/csv", "description": "Exclusions (fictional)"})
    res, _ = run(variant(mutate_dev=mut), "P3C-SEP-01")
    f = failed(res, "exclusions.csv names test records of the sealed test package in 1 row")
    assert len(res.findings) == 1, msgs(res)  # not reported again by the text search


def test_sep01_hitl_log_names_a_test_record(variant):
    from helpers_l3 import hitl_parquet, hitl_rows

    def mut(s):
        rows = hitl_rows()
        rows[0]["record_id"] = sealed_ids(s)[5]
        s.dev.files["evidence/hitl_log.parquet"] = hitl_parquet(rows)
        s.dev.resources.append({"name": "hitl_log", "path": "evidence/hitl_log.parquet", "lusmid:role": "evidence",
                                "mediatype": "application/vnd.apache.parquet", "description": "fictional"})
    b = variant(mutate_dev=mut)
    res, _ = run(b, "P3C-SEP-01")
    failed(res, "evidence/hitl_log.parquet names test records of the sealed test package in 1 row")
    assert b.draft.notes["test_ids"][5] not in " ".join(msgs(res))  # CODE01-B CC-24
    assert len(res.findings) == 1, msgs(res)


def test_sep01_physical_test_object_sets_in_development(variant):
    def mut(s):
        s.dev.docs[level3c.RETENTION]["entries"][0]["physical_test_object_sets"] = [
            {"location_ref": "ref-custody-acl-01", "ids": ["FX-TAB-SET-01"], "retain_until": "2036-12-31"}]
    res, _ = run(variant(mutate_dev=mut), "P3C-SEP-01")
    failed(res, "physical_test_object_sets", "sealed test package")


def test_sep01_predictions_in_development(variant):
    def mut(s):
        s.dev.files[level3c.PREDICTIONS] = s.test.files[level3c.PREDICTIONS]
        s.dev.resources.append({"name": "predictions", "path": level3c.PREDICTIONS, "lusmid:role": "evidence",
                                "mediatype": "application/vnd.apache.parquet", "description": "fictional"})
    res, _ = run(variant(mutate_dev=mut), "P3C-SEP-01")
    failed(res, f"{level3c.PREDICTIONS} is in the development package")
    assert len(res.findings) == 1, msgs(res)


def test_sep01_set_binding_problem(variant):
    """Both members are bound to the same split.json hash (R6-43): set.json naming another hash fails."""
    def mut(s):
        info = _read(s.dev.root, level3c.SET)
        info["split_json_sha256"] = "0" * 64
        s.dev.docs[level3c.SET] = info
    res, _ = run(variant(mutate_dev=mut), "P3C-SEP-01")
    f = failed(res, "split_json_sha256", rule="R4-19")
    assert f[0].where == level3c.SET


def test_sep01_record_in_both_members(variant):
    """A development record copied into the sealed test package: found in both members (and the sealed hash in
    set.json no longer matches)."""
    def mut(s):
        h, rows = read_csv(s.test, DATA)
        write_csv(s.test, DATA, h, rows + [list(row_of(s.dev, DATA, dev_ids(s)[0]))])
        sh, srows = read_csv(s.test, SPLITS)
        row = dict(zip(sh, [""] * len(sh)), record_id=dev_ids(s)[0], split="train", split_unit_id=dev_ids(s)[0],
                   table="batch_features")
        write_csv(s.test, SPLITS, sh, srows + [[row[c] for c in sh]])
    b = variant(mutate_test=mut)
    res, _ = run(b, "P3C-SEP-01")
    failed(res, "1 record in the split tables of both members")
    failed(res, "sealed test package hash", rule="R4-19")


# ---- P3C-CUS-01 -------------------------------------------------------------------------------------------------

def test_cus01_custody_missing(variant):
    def mut(s):
        s.dev.docs.pop(level3c.CUSTODY)
        s.dev.resources = [r for r in s.dev.resources if r["path"] != level3c.CUSTODY]
    b = variant(mutate_dev=mut)
    res, _ = run(b, "P3C-CUS-01")
    failed(res, f"{level3c.CUSTODY} not found", "3+C", rule="R6-44")
    res, _ = run(b, "P3C-IND-01")
    failed(res, f"{level3c.CUSTODY} not found", rule="R6-44")


def test_cus01_schema_and_date(variant):
    def mut(s):
        custody(s)["no_copies_attestation"]["attested_at"] = "2026-10-16"
        custody(s).pop("repository_location_class")
    res, _ = run(variant(mutate_dev=mut), "P3C-CUS-01")
    failed(res, "repository_location_class", rule="R6-44")
    failed(res, "attested_at '2026-10-16' is not a real RFC 3339 date-time", rule="R6-44")


@pytest.mark.parametrize("who,text", [("svc-lusmid-seal", "system account"), ("", "is empty")])
def test_cus01_attester_not_an_individual(variant, who, text):
    def mut(s):
        custody(s)["no_copies_attestation"]["attested_by"] = who
    res, _ = run(variant(mutate_dev=mut), "P3C-CUS-01")
    failed(res, "no_copies_attestation attested_by", text, rule="R6-44")


def test_cus01_attester_system_account_message(variant):
    def mut(s):
        custody(s)["no_copies_attestation"]["attested_by"] = "svc-lusmid-seal"
    res, _ = run(variant(mutate_dev=mut), "P3C-CUS-01")
    failed(res, "'svc-lusmid-seal' is a system account", "individual", rule="R6-44")


def test_cus01_pointer_not_listed(variant):
    def mut(s):
        custody(s)["acl"]["ref_id"] = "ref-custody-acl-99"
    res, _ = run(variant(mutate_dev=mut), "P3C-CUS-01")
    f = failed(res, "custody acl", "'ref-custody-acl-99' is not listed", "R5-13", rule="R6-44")
    assert f[0].where == f"{level3c.CUSTODY}#acl"


def test_cus01_pointer_unresolved(variant):
    res, _ = run(variant(after=drop_qms("ref-custody-change-log-01")), "P3C-CUS-01")
    failed(res, "custody change_log", "does not resolve", "not in the QMS index", rule="R6-44")


def test_cus01_pointer_mismatch(variant):
    res, _ = run(variant(after=change_qms("ref-custody-master-01", document_id="FX-CUST-ATTEST-0003")),
                 "P3C-CUS-01")
    failed(res, "custody master", "does not match", rule="R6-44")


def test_cus01_attested_pointer_without_index(variant):
    def mut(s):
        p = next(p for p in dev_refs(s)["refs"] if p["ref_id"] == "ref-custody-acl-01")
        p["attested"] = True
    res, o = run(variant(mutate_dev=mut), "P3C-CUS-01", qms=False)
    warned(res, "acl ref-custody-acl-01 (attested)", "access_log ref-custody-access-log-01 (format-only)",
           rule="R6-44")
    assert any("acl ref-custody-acl-01 (attested)" in n for n in o.level_notes)


def test_cus01_published_master(variant, monkeypatch):
    """A published master record (no QMS pointer) is format-only outside in_gmp; for in_gmp it fails (R6-13)."""
    def mut(s):
        custody(s)["master"] = {"uri": "https://example.org/fictional/FX-CUST-ATTEST-0002",
                                "document_id": "FX-CUST-ATTEST-0002", "version": "1", "sha256": "a" * 64}
    b = variant(mutate_dev=mut)
    res, _ = run(b, "P3C-CUS-01")
    warned(res, "master FX-CUST-ATTEST-0002 (format-only)", rule="R6-44")
    monkeypatch.setattr(l3c_custody, "_gmp_in_scope", lambda pkg: True)
    res, _ = run(b, "P3C-CUS-01")
    failed(res, "custody master must be a QMS pointer", rule="R6-13")


# ---- P3C-IND-01 -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("export_ref,text", [
    ("ref-nope-01", "is not listed in evidence/refs.json, so the list counts as hand-entered"),
    ("ref-custody-acl-01", "is of kind 'access_control_list', not access_log"),
    ("ref-custody-access-log-01", "carries no sha256"),
])
def test_ind01_list_not_bound_to_an_export(variant, export_ref, text):
    def mut(s):
        custody(s)["test_access_ids"]["export_ref"] = export_ref
    res, _ = run(variant(mutate_dev=mut), "P3C-IND-01")
    f = failed(res, "test-access ID list", text, rule="R6-44")
    assert f[0].where == f"{level3c.CUSTODY}#test_access_ids"


def test_ind01_edited_list_fails(variant):
    def mut(s):
        custody(s)["development_ids"]["ids"].append("U-0ZZ00Z")
    res, _ = run(variant(mutate_dev=mut), "P3C-IND-01")
    failed(res, "training/tuning ID list (3 IDs) does not match the access-log export", "hand-entered or edited",
           rule="R6-44")


def test_ind01_list_order_matters(variant):
    """The export hash is over the IDs in the listed order (P42-6): a re-ordered list is not the export."""
    def mut(s):
        custody(s)["test_access_ids"]["ids"] = list(reversed(TEST_ACCESS_IDS))
    res, _ = run(variant(mutate_dev=mut), "P3C-IND-01")
    failed(res, "test-access ID list", "hand-entered or edited", rule="R6-44")


def test_ind01_export_pointer_unresolved(variant):
    res, _ = run(variant(after=drop_qms("ref-access-dev-ids-01")), "P3C-IND-01")
    failed(res, "training/tuning ID list export", "does not resolve", rule="R6-44")


def _overlap(s, entry=True, justification_kind="approval"):
    rebind(s, "test_access_ids", TEST_ACCESS_IDS + [DATA_SCIENTIST], "ref-access-test-ids-02")
    if entry:
        add_dev_refs(s, overlap_refs(justification_kind))
        custody(s)["overlaps"] = [{"id": DATA_SCIENTIST, "pairing_ref": PAIRING, "justification_ref": JUSTIFICATION}]


def test_ind01_overlap_without_entry(variant):
    res, _ = run(variant(mutate_dev=lambda s: _overlap(s, entry=False)), "P3C-IND-01")
    f = failed(res, f"ID {DATA_SCIENTIST} is in both", "four-eyes pairing record", "QA-approved justification",
               rule="Annex 22 draft s.6.5")
    assert "R6-44" in f[0].message


def test_ind01_overlap_with_pairing_and_justification_passes(variant):
    b = variant(mutate_dev=_overlap)
    res, _ = run(b, "P3C-IND-01")
    assert res.status == "pass", msgs(res)
    res, _ = run(b, "P3C-IND-01", qms=False)
    warned(res, f"overlap {DATA_SCIENTIST} pairing_ref {PAIRING} (format-only)", rule="R6-44")


def test_ind01_overlap_justification_not_qa_approved(variant):
    res, _ = run(variant(mutate_dev=lambda s: _overlap(s, justification_kind="verification_record")), "P3C-IND-01")
    failed(res, "justification_ref", "expected approval", rule="Annex 22 draft s.6.5")


def test_ind01_overlap_refs_not_listed(variant):
    def mut(s):
        _overlap(s, entry=False)
        custody(s)["overlaps"] = [{"id": DATA_SCIENTIST, "pairing_ref": "ref-pair-99", "justification_ref":
                                   "ref-just-99"}]
    res, _ = run(variant(mutate_dev=mut), "P3C-IND-01")
    failed(res, "pairing_ref", "'ref-pair-99' is not listed", rule="R5-13")
    failed(res, "justification_ref", "'ref-just-99' is not listed", rule="R5-13")


def test_ind01_stale_overlap_entry_warns(variant):
    def mut(s):
        add_dev_refs(s, overlap_refs())
        custody(s)["overlaps"] = [{"id": DEV_IDS[0], "pairing_ref": PAIRING, "justification_ref": JUSTIFICATION}]
    res, _ = run(variant(mutate_dev=mut), "P3C-IND-01")
    warned(res, "not in both lists", DEV_IDS[0], rule="R6-44")
